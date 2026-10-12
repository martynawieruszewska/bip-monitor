# BIP monitor – UEP

Codziennie sprawdza zakładkę **„BIP-s i krótkie mobilności”** na stronie
[Inne możliwości wyjazdów dla studentów](https://ue.poznan.pl/studenci/inne-mozliwosci-wyjazdow-dla-studentow/)
i zakłada **Issue** w tym repozytorium, gdy pojawi się nowe ogłoszenie.
GitHub wysyła wtedy maila i powiadomienie push.

## Uruchomienie (ok. 5 minut)

1. Na GitHubie utwórz nowe repozytorium, np. `bip-monitor`. Może być prywatne.
2. Wgraj do niego wszystkie pliki z tego folderu, **razem z folderem `.github/workflows`**.
   Najprościej: *Add file → Upload files* i przeciągnij całą zawartość folderu.
   Jeśli ukryty folder `.github` się nie przeciągnie, utwórz plik ręcznie przez
   *Add file → Create new file* i wpisz nazwę `.github/workflows/bip-monitor.yml`.
3. Wejdź w zakładkę **Actions**, wybierz **BIP monitor** i kliknij **Run workflow**.
4. Po minucie w zakładce **Issues** pojawi się issue „✅ Monitoring BIP uruchomiony”
   z listą ogłoszeń, które skrypt znalazł. **Sprawdź, czy lista się zgadza.**
5. Upewnij się, że dostajesz powiadomienia: na stronie repo kliknij **Watch → All Activity**,
   a w *Settings → Notifications* na swoim koncie zaznacz Email (i opcjonalnie Mobile,
   jeśli masz aplikację GitHub na telefonie).

Od teraz skrypt uruchamia się sam codziennie około 8:00 (zimą około 7:00).

## Jak to działa

- `monitor.py` pobiera stronę, znajduje zakładkę BIP i wyciąga tytuły ogłoszeń.
- Porównuje je z `seen.json` (zapisanym w repo po każdym uruchomieniu).
- Dopisek „rekrutacja zamknięta” jest ignorowany przy porównaniu, więc zamknięcie
  naboru nie wywoła fałszywego alarmu.
- Dla każdego nowego tytułu zakłada issue z opisem, wykrytym terminem i linkami.

## Gdyby coś nie działało

- W pierwszym issue jest pole **Tryb**. Jeśli widnieje tam
  „fallback: wszystkie ogłoszenia na stronie”, skrypt nie rozpoznał granic zakładki BIP
  i monitoruje wszystkie ogłoszenia na tej stronie (BIP, szkoły letnie, umowy bilateralne).
  Powiadomienia nadal działają, tylko obejmują też inne wyjazdy.
- Jeśli workflow kończy się błędem, otwórz go w zakładce **Actions**. Log pokazuje,
  co skrypt znalazł na stronie.
- GitHub wyłącza harmonogram w repozytoriach bez aktywności przez 60 dni.
  Skrypt codziennie zapisuje datę sprawdzenia w `seen.json`, co powinno temu zapobiegać.
  Jeśli mimo to dostaniesz maila o wyłączeniu, wystarczy kliknąć *Enable workflow*.

## Test lokalny

```bash
pip install -r requirements.txt
python monitor.py   # bez tokena GitHub wypisuje powiadomienia w konsoli
```
