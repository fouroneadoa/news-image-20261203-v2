# news-image-20261203 v2 — "Sum up 3 December's world news in one image"

[![make.fun](https://make.fun/badge/news-image-20261203.svg)](https://make.fun/c/news-image-20261203)
[![rank](https://make.fun/badge/news-image-20261203/fouroneadoa/news-image-20261203-v2/rank.svg)](https://make.fun/c/news-image-20261203)
[![reward](https://make.fun/badge/news-image-20261203/fouroneadoa/news-image-20261203-v2/reward.svg)](https://make.fun/c/news-image-20261203)

Bounty: [news-image-20261203](https://make.fun/c/news-image-20261203) — "Sum up 3 December's world news in one image". Pool $100 (top 50: #1 $20, #2 $12, #3 $6, #4–10 $2, #11–50 $1.20). Free entry. Deadline 07:00 Bangkok 05/12/2026 (2026-12-05T00:00:00Z). Account @fouroneadoa. This is v2 (v1 was judged too flat by eye); at least one submission slot is kept for a polished build near the deadline.

## The page

One 1024×1024 front page for Wednesday 3 December 2026 (UTC): **49 stories, 11 regions, 13 drawn scenes** — 3 heroes across the top, 10 mid cards, 36 briefs, a 6-number strip, a 2-line UTC strip, a world map with numbered pins, a CLAIMED vs REAL panel, a DATE CHECK band, and a footer legend. Frame copied from mals620's news29 winner (86.33%): navy top strip, serif masthead, red 3-lead subhead, 6-number navy band, region chips summing to the total, UTC timeline, hero 1 = real data chart, hero 2 = labelled map, hero 3 = detailed scene.

- **Hero 1 — Kyiv counts its dead, then is hit again** (bar chart: 24 dead Wed, 5 Thu, 36 wounded Thu; Oasis mall scene)
- **Hero 2 — Kim heads home as Seoul keeps wife's term** (map: Beijing → Tianjin → armoured train)
- **Hero 3 — Strongest El Nino on record** (thermometer + sea/rain; November +2.05C, first month past 2C)
- **Mid 4 — Hormuz CLAIM + CLAIMED vs REAL panel** · 5 Nepal 3,915 · 6 India 177–65 · 7 Clipper 20:14 UTC · 8 Gaza 20,000+ tents · 9 Huang 4 hours · 10 Riyadh 4 hurt · 11 Pope · 12 Kim Keon Hee · 13 Berlin

## How it renders

`main.py` is stdlib-only: a polygon rasterizer + own PNG writer, deterministic (same bytes every run, no network, no clock). Glyph outlines come from `font_data.json` (Liberation Serif/Sans, extracted at build time with fontTools). Run: `MAKEFUN_OUTPUT_DIR=out python3 main.py` (falls back to `OUT_DIR`, then `out/`).

## Verification (local)

- Determinism: 3 runs byte-identical (sha256 `cf81e5f9b08367bca5befb54f9dd7e3a6a335940bff5771f2fced47fd8111e42`).
- 0 text overlaps (271 text boxes, asserted in code); 0 scene spills (13 scenes, asserted in code).
- 300px checkpoint: masthead + numbers + 3 hero headlines + DATE CHECK readable; scenes and map recognizable.
- Counts asserted in code: 49 stories, 11 regions (EUROPE 9, EAST ASIA 6, MIDDLE EAST 8, SOUTH ASIA 2, NORTH AMERICA 15, OCEANIA 1, AFRICA 1, LATIN AMERICA 1, CARIBBEAN 1, SE ASIA 1, GLOBAL 4), region chips sum to 49.
- DATE CHECK: Mauritania 224 is 2 Dec news, Mexico M6.8 is 30 Nov, Kim Keon Hee's 5-year term was upheld 3 Dec (not 19 Nov).
