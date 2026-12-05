# Strategy — Draw the Cutest Puppy

## The judge's weights (in order)
1. Cute at first glance. 2. Craft. 3. Originality. 4. Fit to theme.

## Choices
- **First glance:** a front-facing golden retriever puppy filling the frame —
  oversized round eyes with double sparkles, droopy floppy ears, a small dark
  nose, blush cheeks, and a pink tongue peeking out. Big eyes + big head
  relative to the body is the classic cute trigger, so the head is the largest
  element and the eyes are the largest feature on it.
- **Craft:** a complete sunny scene, not a floating head — sky gradient, sun,
  clouds, hills, a grass mound with blades and flowers, a paw print, floating
  hearts. Warm golden/cream fur against fresh green grass and a pale blue sky
  keeps the palette cheerful and high-contrast. Every shape is antialiased.
- **Originality:** one specific moment instead of a generic puppy portrait —
  the puppy is looking up at an orange butterfly hovering by its nose, with a
  pink bow on one ear and its tail (reading as a raised paw) up. No other entry
  is likely to stage exactly this scene.
- **Fit:** the image is only the puppy and its moment — no text, no
  explanation, no meme. Cuteness is shown, not explained.

## Technical
- Pure Python standard library only (the grader has no Pillow): a hand-written
  canvas (span-filled ellipses, rotated ellipses, polygons, arcs) plus a
  hand-written PNG encoder (zlib + struct, truecolour RGB).
- Deterministic: a fixed-seed RNG drives the grass blades, so two runs produce
  byte-identical output. Runs in ~0.3 s, well inside the 60 s budget.
- Output: 1024x1024 PNG, ~57 KB, far under the 1 MiB / 1024x1024 gate.
