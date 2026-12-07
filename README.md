# Anti-bacterial doors — vertical film

A 32-second Arabic-led, 9:16 promotional edit built from the three user-supplied JPEGs.

## English-only edition

`renders/antibacterial-doors-vertical-english.mp4` is the revised version with English-only titles and captions, left-aligned typography, and no Arabic text. The photographs, original soundtrack, timing and camera moves are unchanged. Its cover is `renders/cover-english.jpg`.

Rebuild this edition with:

```sh
.venv/bin/python scripts/create_video.py --english
```

## Deliverables
- `renders/antibacterial-doors-vertical.mp4`: 1080 × 1920, 30 fps, H.264 / AAC stereo; fast-start MP4.
- `renders/cover.jpg`: cover still.

The edit uses all three original images, with dedicated views of each of the six subject areas, restrained camera moves, cross-dissolves, cyan accents, and Arabic headings. The original English text remains in the supplied artwork. No product certifications were independently verified.

The soundtrack is an original, procedurally synthesized instrumental cue using piano-like tones, soft string-like layers and transition swells. It contains no licensed commercial recordings and no voiceover.

## Rebuild

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/create_video.py
```

To export inspection stills only:

```sh
.venv/bin/python scripts/create_video.py --stills
```

Intermediate WAV audio and inspection frames are ignored under `.cache/video/`.
Fonts are Inter and Noto Sans Arabic; their SIL Open Font License files are in `assets/`.
