# Crew Trash Polka — Omarchy theme

Red, black and cream trash-polka collage meets cel-shaded ink, built around the
1996 Columbus Crew hard-hat crest.

## Install

```bash
omarchy theme install https://github.com/elwoodradley/omarchy-crew-trash-polka-theme.git
```

## Backgrounds

1. `1-trash-polka.png` — cream paper, red & black brush strokes, crest centered
2. `2-red-and-black.png` — same composition on black
3. `3-slash.png` — crest left, brushed red/black X right

Cycle with `omarchy theme bg next`.

## Re-rendering

`src/gen_tp.py` draws the wallpapers (needs Python 3 + Pillow and `rsvg-convert`):

```bash
python3 src/gen_tp.py backgrounds/          # full quality (~2 min)
PREVIEW=1 python3 src/gen_tp.py /tmp/prev    # quick draft (~10 s)
```

The Columbus Crew crest is a trademark of the Columbus Crew; this is a personal fan theme.
