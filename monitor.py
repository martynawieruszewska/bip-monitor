"""
Monitor ogłoszeń BIP / krótkich mobilności na stronie UEP.

Raz dziennie (GitHub Actions) pobiera stronę, wyciąga tytuły ogłoszeń
z zakładki "BIP-s i krótkie mobilności", porównuje z listą z poprzedniego
uruchomienia (seen.json) i dla każdego nowego ogłoszenia zakłada Issue
w repozytorium -> GitHub wysyła mail + powiadomienie push.
"""

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URL = "https://ue.poznan.pl/studenci/inne-mozliwosci-wyjazdow-dla-studentow/"
TAB_LABEL = "bip-s i krótkie mobilności"
STATE_FILE = Path(__file__).parent / "seen.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (BIP monitor; student project)"}

# Atrybuty zakładki, które mogą wskazywać na powiązany panel z treścią
LINK_ATTRS = ("aria-controls", "data-target", "data-tab", "data-bs-target", "href")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def key_of(title: str) -> str:
    """Klucz porównania: bez dopisku o zamkniętej rekrutacji, małe litery."""
    t = norm(title).lower()
    t = re.sub(r"\s*[-–—]?\s*rekrutacja\s+zamkni[eę]ta\s*$", "", t)
    return t.strip(" -–—")


def is_closed(title: str) -> bool:
    return bool(re.search(r"rekrutacja\s+zamkni[eę]ta", title, re.I))


# ---------------------------------------------------------------- parsing

def find_tab(soup):
    """Element zakładki/przycisku z etykietą 'BIP-s i krótkie mobilności'."""
    for el in soup.find_all(["button", "a", "li", "option", "span", "div", "p"]):
        if norm(el.get_text()).lower() == TAB_LABEL:
            return el
    return None


def tab_keys(tab):
    """Zbiera identyfikatory, którymi zakładka może być powiązana z panelem."""
    ids, data = set(), {}
    node = tab
    for _ in range(3):  # sama zakładka + 2 poziomy rodziców (np. <li>)
        if node is None or node.name in ("body", "html"):
            break
        for attr, val in node.attrs.items():
            if isinstance(val, list):
                continue
            val = str(val).strip()
            if not val:
                continue
            if attr in LINK_ATTRS:
                ids.add(val.lstrip("#"))
            elif attr.startswith("data-"):
                data[attr] = val
            elif attr == "value" and node.name == "option":
                data["value"] = val
        node = node.parent
    return ids, data


def belongs_to_tab(h4, ids, data):
    for anc in h4.parents:
        if anc.name in ("body", "html"):
            break
        if anc.get("id") and anc["id"] in ids:
            return True
        for attr, val in anc.attrs.items():
            if not attr.startswith("data-") or isinstance(val, list):
                continue
            values = {v.strip() for v in str(val).split(",")}
            # ta sama nazwa atrybutu albo wartość "value" z <option>
            if attr in data and data[attr] in values:
                return True
            if "value" in data and data["value"] in values and "cat" in attr:
                return True
    return False


def extract_item(h4):
    title = norm(h4.get_text())
    # tekst ogłoszenia: najbliższy przodek, który ma treść poza samym tytułem,
    # ale nie obejmuje już innych ogłoszeń (innych <h4>)
    container, body = None, ""
    for anc in h4.parents:
        if anc.name in ("body", "html"):
            break
        if len([h for h in anc.find_all("h4") if norm(h.get_text())]) > 1:
            break
        text = norm(anc.get_text(" "))
        container, body = anc, text
        if len(text) > len(title) + 80:
            break
    while title and body.startswith(title):  # tytuł bywa powtórzony w nagłówku kafelka
        body = body[len(title):].strip()
    deadline = ""
    m = re.search(
        r"(?:deadline|till|until|do)\s*:?\s*(\d{1,2}\s*[a-ząćęłńóśźż]+\s*\d{0,4}|[A-Z][a-z]+ \d{1,2}(?:st|nd|rd|th)?)",
        body, re.I,
    )
    if m:
        deadline = m.group(0)
    links = []
    if container:
        for a in container.find_all("a", href=True):
            href = a["href"]
            if href.startswith("http") and href not in links:
                links.append(href)
    return {"title": title, "summary": body[:700], "deadline": deadline, "links": links[:5]}


def scrape():
    r = requests.get(URL, headers=HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    all_h4 = [h for h in soup.find_all("h4") if norm(h.get_text())]
    mode = "fallback: wszystkie ogłoszenia na stronie"
    selected = all_h4

    tab = find_tab(soup)
    if tab is not None:
        ids, data = tab_keys(tab)
        in_tab = [h for h in all_h4 if belongs_to_tab(h, ids, data)]
        # sanity check: zakładka nie może obejmować (prawie) wszystkiego
        if in_tab and len(in_tab) < len(all_h4):
            selected, mode = in_tab, "zakładka BIP-s i krótkie mobilności"

    items, seen_keys = [], set()
    for h in selected:
        it = extract_item(h)
        k = key_of(it["title"])
        if k and k not in seen_keys:
            seen_keys.add(k)
            items.append(it)
    return items, mode


# ---------------------------------------------------------------- GitHub

def create_issue(title, body):
    repo, token = os.getenv("GITHUB_REPOSITORY"), os.getenv("GITHUB_TOKEN")
    if not (repo and token):
        print(f"[lokalnie] Issue: {title}\n{body}\n")
        return
    r = requests.post(
        f"https://api.github.com/repos/{repo}/issues",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        json={"title": title, "body": body},
        timeout=30,
    )
    r.raise_for_status()
    print("Utworzono issue:", r.json().get("html_url"))


def issue_body(it):
    lines = [f"**{it['title']}**", ""]
    if it["deadline"]:
        lines += [f"⏰ Termin (wykryty automatycznie): {it['deadline']}", ""]
    lines += [it["summary"] + ("…" if len(it["summary"]) >= 700 else ""), ""]
    for link in it["links"]:
        lines.append(f"- {link}")
    lines += ["", f"Strona: {URL}"]
    return "\n".join(lines)


# ---------------------------------------------------------------- main

def main():
    items, mode = scrape()
    print(f"Tryb: {mode}. Znaleziono {len(items)} ogłoszeń:")
    for it in items:
        print("  -", it["title"])
    if not items:
        sys.exit("Nie znaleziono żadnych ogłoszeń - możliwa zmiana struktury strony.")

    first_run = not STATE_FILE.exists()
    state = json.loads(STATE_FILE.read_text("utf-8")) if not first_run else {"seen": {}}
    seen = state["seen"]

    if first_run:
        listing = "\n".join(f"- {it['title']}" for it in items)
        create_issue(
            "✅ Monitoring BIP uruchomiony",
            f"Od teraz dostaniesz powiadomienie o każdym nowym ogłoszeniu.\n\n"
            f"Tryb: {mode}\n\nAktualnie na stronie ({len(items)}):\n{listing}\n\n{URL}",
        )
    else:
        for it in items:
            if key_of(it["title"]) not in seen:
                prefix = "🆕 Nowe ogłoszenie" if not is_closed(it["title"]) else "🆕 Nowe (już zamknięte)"
                create_issue(f"{prefix}: {it['title']}"[:250], issue_body(it))

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for it in items:
        seen.setdefault(key_of(it["title"]), {"title": it["title"], "first_seen": now})
    state["last_check"] = now  # codzienny commit utrzymuje harmonogram aktywnym
    state["mode"] = mode
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), "utf-8")


if __name__ == "__main__":
    main()
