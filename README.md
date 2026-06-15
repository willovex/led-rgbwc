# LED Smart Strip — Home Assistant custom integration

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-FFDD00?style=for-the-badge&logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/Willovex)

Integracja dla pasków LED **LSC Smart Connect RGBWC** (5-kanałowych: R, G, B, WW, CW)
działających przez **tuya-local**. Rozwiązuje problem braku reakcji na sterowanie
jasnością i temperaturą barwową po użyciu pilota fizycznego.

---

## Powstanie projektu

Integracja powstała jako rozwiązanie konkretnego problemu z paskami LED LSC Smart Connect
RGBWC podłączonymi do Home Assistant przez `tuya-local`: po użyciu pilota fizycznego
urządzenie przełącza się na sterowanie przez DP61 (`paint_data`) i przestaje reagować na
standardowe encje jasności/temperatury barwowej (DP22/DP23). Standardowe template lights
w HA nie wystarczały (brak obsługi `hs_color`/`set_color`), a `python_script` blokuje
`import` i nie nadaje się do kodowania danych binarnych.

Ta integracja rozwiązuje problem raz na zawsze — **zawsze** koduje i wysyła sterowanie
przez DP61 (`paint_data`), niezależnie od tego, czy pilot był wcześniej użyty.

Projekt jest udostępniony w całości jako open source — możesz go zainstalować, zmodyfikować
i rozbudować zgodnie z własnymi potrzebami (np. inna liczba kanałów, inne urządzenia Tuya
korzystające z tego samego formatu DP61).

---

## Problem który rozwiązuje

Pilot fizyczny używa **DP61 (paint_data)** — po jego użyciu standardowe DPs (jasność DP22,
temperatura DP23) przestają działać. Ta integracja **zawsze wysyła przez DP61**, pomijając
problem całkowicie.

---

## Struktura encji

```
light.led_kuchnia           ← GŁÓWNA encja (nasza integracja, tej używaj)
light.led_kuchnia_fizyczna  ← Tuya sprzętowa (tylko do konfiguracji, nie steruj bezpośrednio)
text.led_kuchnia_paint_data ← DP61 (wewnętrzna, nie ruszaj)

light.led_korytarz           ← GŁÓWNA encja
light.led_korytarz_fizyczna  ← Tuya sprzętowa
text.led_korytarz_paint_data ← DP61
```

---

## Instalacja

### 1. Skopiuj pliki

Skopiuj katalog `custom_components/led_rgbwc/` z tego repozytorium do
`/config/custom_components/led_rgbwc/` na swoim Home Assistant:

```
/config/custom_components/led_rgbwc/
  __init__.py
  manifest.json
  light.py
```

### 2. Dodaj do `configuration.yaml`

```yaml
light:
  - platform: led_rgbwc
    lights:
      - name: "LED Kuchnia"
        unique_id: led_rgbwc_kuchnia
        underlying_entity: light.led_kuchnia_fizyczna
        paint_entity: text.led_kuchnia_paint_data

      - name: "LED Korytarz"
        unique_id: led_rgbwc_korytarz
        underlying_entity: light.led_korytarz_fizyczna
        paint_entity: text.led_korytarz_paint_data
```

### 3. Restart HA

Pojawią się encje `light.led_kuchnia` i `light.led_korytarz`.

---

## Możliwości

| Funkcja | Działa |
|---|---|
| Włącz / wyłącz | ✓ |
| Jasność (suwak) | ✓ |
| Temperatura barwowa 2700–6500 K | ✓ |
| Kolor RGB (koło kolorów) | ✓ |
| Automatyzacje / Google / Alexa | ✓ |

---

## Konfiguracja

| Pole | Wymagane | Opis |
|---|---|---|
| `name` | tak | Nazwa encji wyświetlana w HA |
| `unique_id` | nie | Unikalny ID (zalecane dla trwałości) |
| `underlying_entity` | tak | Entity ID Tuya (`light.*_fizyczna`) |
| `paint_entity` | tak | Entity ID DP61 (`text.*_paint_data`) |

---

## Skrypty pomocnicze (automatyzacje)

Skrypty do sterowania oboma paskami naraz lub z poziomu automatyzacji:

```yaml
# Biały tryb
service: script.led_white
data:
  entity: kuchnia        # lub: korytarz / both
  brightness: 200        # 1–255
  color_temp_k: 3500     # 2700–6500 K

# Kolor RGB
service: script.led_rgb
data:
  entity: both
  brightness: 255
  hue: 120               # 0–360  (0=czerwony, 120=zielony, 240=niebieski)
  saturation: 100        # 0–100

# Wyłącz
service: script.led_off
data:
  entity: both           # lub: kuchnia / korytarz
```

---

## Format paint_data (DP61) — szczegóły techniczne

```
Tryb BIAŁY (9 bajtów, base64 = 12 znaków):
  [0x00, 0x00, 0x00, 0x14, 0x00,
   bright_hi, bright_lo,
   temp_hi,   temp_lo]

  bright : 10–1000   (255 HA → 1000 device)
  temp   : 0–1000    (2700 K → 0,  6500 K → 1000)

Tryb KOLOR (11 bajtów, base64 = 16 znaków z "="):
  [0x00, 0x01, 0x00, 0x14, 0x00,
   H_hi, H_lo,
   S_hi, S_lo,
   V_hi, V_lo]

  H : 0–360    (stopnie, big-endian uint16)
  S : 0–1000   (nasycenie)
  V : 10–1000  (jasność)

Przykłady:
  Ciepły biały 100% : AAAAFAAD6AAA
  Zimny biały  100% : AAAAFAAD6APo
  Neutralny    100% : AAAAFAAD6AH0  (~4600 K)
  Czerwony     100% : AAEAFAAAAAPoA+g=
  Zielony      100% : AAEAFAAAeAPoA+g=
  Niebieski    100% : AAEAFAAA8APoA+g=
```

---

## Kompatybilność

- **HA:** 2025+ (testowane na 2026.5.4)
- **Urządzenia:** LSC Smart Connect RGBWC (tuya-local, protokół v3.5)
- **Zależności:** custom integration `tuya_local`

---

## Wsparcie

Jeśli ten projekt okazał się przydatny, możesz postawić mi kawę :)

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-FFDD00?style=for-the-badge&logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/Willovex)
