# Serato Crates Auto Sync

Automatically create and update [Serato DJ](https://serato.com/dj) crates and subcrates from a folder structure.

If you organize your music in folders and subfolders by genre, this script mirrors that hierarchy into Serato crates — so you don't have to manually drag tracks into crates every time you add new music.

## How it works

```
Music/
├── Sons/
│   ├── Afro/
│   │   ├── amapiano/
│   │   │   ├── track1.flac
│   │   │   └── track2.mp3
│   │   └── ndombolo/
│   │       └── track3.flac
│   ├── Dancehall/
│   │   ├── hits/
│   │   └── riddims/
│   └── Zouk/
└── _Serato_/
    └── Subcrates/
        ├── Afro.crate                  ← all tracks from Afro/ and subfolders
        ├── Afro%%amapiano.crate        ← tracks from Afro/amapiano/
        ├── Afro%%ndombolo.crate        ← tracks from Afro/ndombolo/
        ├── Dancehall.crate
        ├── Dancehall%%hits.crate
        ├── Dancehall%%riddims.crate
        └── Zouk.crate
```

- Each folder becomes a crate
- Nested folders become subcrates (using Serato's `%%` separator)
- Parent crates contain all tracks from their subfolders (recursively)
- Existing crates are only updated if their content has changed

## Requirements

- Python 3.9+
- No external dependencies

## Usage

```bash
python3 sync_serato_crates.py <serato_dir> <music_dir> [--dry-run] [--clean]
```

| Argument | Description |
|---|---|
| `serato_dir` | Path to the directory containing `_Serato_/` (usually your Music folder) |
| `music_dir` | Path to the folder whose subfolders will become crates |
| `--dry-run` | Preview what would be created/updated/deleted without writing anything |
| `--clean` | Remove crates that no longer match a folder in `music_dir` |

### Examples

```bash
# Preview changes
python3 sync_serato_crates.py /Users/me/Music /Users/me/Music/Sons --dry-run

# Apply changes
python3 sync_serato_crates.py /Users/me/Music /Users/me/Music/Sons

# Sync and remove orphan crates
python3 sync_serato_crates.py /Users/me/Music /Users/me/Music/Sons --clean

# Preview cleanup before applying
python3 sync_serato_crates.py /Users/me/Music /Users/me/Music/Sons --clean --dry-run

# Windows
python3 sync_serato_crates.py D:\Music D:\Music\DJ_Library
```

### Output

```
  [CREATE] Disco.crate (172 tracks)
  [CREATE] Disco%%classic.crate (117 tracks)
  [UPDATE] Afro.crate (172 tracks)
  [SKIP]   Afro%%ndombolo.crate (unchanged)
  [DELETE] Old Genre.crate

Done: 50 created, 12 updated, 100 unchanged, 1 deleted
Total: 162 crates
```

## Supported audio formats

`.mp3` `.flac` `.wav` `.m4a` `.aif` `.aiff` `.ogg` `.alac` `.mp4` `.wma` `.aac`

## Important notes

- **Close Serato DJ** before running the script, then reopen it to see the changes.
- **First-time tracks**: if tracks have never been analyzed by Serato, they will appear in the crate but without metadata (BPM, key, artist…). Click **Analyze Files** in Serato to populate the metadata.
- The script is **idempotent** — running it multiple times is safe. Unchanged crates are skipped.
- The script only **creates/updates** crate files by default. Use `--clean` to also remove orphan crates whose folders no longer exist.

## How Serato crate files work

Serato stores crates as binary files in `_Serato_/Subcrates/`. Each `.crate` file contains:

1. A **version header** (`vrsn` tag) — identifies the file as a Serato crate
2. **Column definitions** (`ovct` tags) — which columns to display (song, artist, bpm, key, album, length, comment)
3. **Track entries** (`otrk`/`ptrk` tags) — file paths encoded in UTF-16 Big-Endian

Subcrate hierarchy is encoded in the filename using `%%` as a separator:
- `Afro.crate` → top-level crate
- `Afro%%amapiano.crate` → subcrate of Afro

## License

MIT
