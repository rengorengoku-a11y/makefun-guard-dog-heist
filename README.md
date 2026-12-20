# The guard dog holds the ladder and waves while the raccoon empties the counter into a sack — 18 snacks, 9 evidence clues, 1 very proud accomplice

[![make.fun · u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)
[![rank](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/rengorengoku-a11y/makefun-guard-dog-heist/rank.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)
[![reward](https://make.fun/badge/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a/rengorengoku-a11y/makefun-guard-dog-heist/reward.svg)](https://make.fun/bounty/u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-world-s-worst-guard-dog-the-snack-heist-525e4e1a)

An entry for the make.fun bounty **"World's Worst Guard Dog: The Snack
Heist"** — one original, completely wordless comedy picture.

## The picture

Midnight in the kitchen. A big golden guard dog in a navy cap with a gold
star badge stands on his hind legs, radiating dopey pride: buck teeth,
lolling tongue, blush cheeks, hearts floating off him, one paw waving
cheerfully at the viewer and the other gripping the ladder steady. On the
counter above him, a tiny masked raccoon with heavy-lidded, thoroughly
pleased eyes hoists a cookie in triumph with one paw and drags an
overflowing sack of loot with the other. A flashlight left on the floor
heroically spotlights the thief. Around them: a tipped cookie jar, cake,
popcorn, chips bags, donuts, cheese, cupcakes and a sausage chain — plus
the evidence trail of spilled milk, a banana peel, crumbs and paw prints.

There is no text, lettering, signage or speech bubble anywhere in the
image; the clock has hands and dots only, and every badge is a plain star.

## How it is made

`main.py` is a small pure-Python rasterizer (standard library only — no
PIL, no image assets, no binary files in this repo). It draws the scene
from ~40 shape primitives (scanline-span ellipses, polygons, rounded
rects, capsule strokes, alpha-blended beam, stars, hearts, sparkles) at
2x resolution, box-downsamples to 1024x1024 for anti-aliased edges, adds
a fine deterministic grain so surfaces are rich rather than flat, and
encodes the PNG with `zlib`/`struct`. The render is fully deterministic
(seeded randomness only).

## Requirement map

| Requirement | Where it is satisfied |
| --- | --- |
| Program writes one image to `/output/entry.png` | `main()` writes `$MAKEFUN_OUTPUT_DIR/entry.png`, default `/output/entry.png` |
| Whole PNG or JPEG, at most 1 MiB, 1024x1024 | PNG encoder in `write_png()`; read-back asserts signature, 1024x1024, and size <= 1,048,576 bytes |
| Overly friendly, clueless guard dog helping | Navy guard cap + star badge, waving paw, other paw holding the ladder, flashlight spotlighting the thief |
| Tiny sneaky animal raiding snacks from a kitchen counter | Masked raccoon on the counter dragging a sack overflowing with snacks, cookie hoisted in triumph |
| Dog radiates dopey pride; thief pleased with itself | Buck-tooth grin, tongue, blush, floating hearts vs. half-lidded smug grin with one tooth |
| Completely wordless | No text-drawing code exists; clock, badges and packaging are pure shapes |
| Original characters, reads at a glance | Both characters drawn from primitives in one bold, thumbnail-readable staging |

## Verification

Run in a clean directory:

```sh
MAKEFUN_OUTPUT_DIR=/tmp/heist-out python3 main.py
# entry.png: 1024x1024, 725246 bytes -> /tmp/heist-out/entry.png
```

The program itself re-reads the file and asserts the PNG signature, the
1024x1024 dimensions and the 1 MiB cap before exiting. The rendered image
was also viewed directly to confirm the dog, raccoon, counter, ladder and
snack haul all read clearly and the faces are expressive.

## License

MIT — see `LICENSE`.
