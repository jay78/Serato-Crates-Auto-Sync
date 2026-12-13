#!/usr/bin/env python3
"""
Auto Sync Serato crates with a folder structure.

For each folder (and subfolder) in your music directory, creates or updates
a .crate file in _Serato_/Subcrates/ containing the audio files found.

Serato crate naming convention:
  - Music/Afro              → Afro.crate
  - Music/Afro/amapiano     → Afro%%amapiano.crate
  - Music/Dancehall/lokal/hits → Dancehall%%lokal%%hits.crate

Usage:
  python3 sync_serato_crates.py <serato_dir> <music_dir> [--dry-run] [--clean]

Examples:
  python3 sync_serato_crates.py /Users/me/Music /Users/me/Music/Sons
  python3 sync_serato_crates.py /Users/me/Music /Users/me/Music/Sons --dry-run
  python3 sync_serato_crates.py /Users/me/Music /Users/me/Music/Sons --clean
"""

import argparse
import os
import struct
import sys

AUDIO_EXTENSIONS = {
    ".mp3", ".flac", ".wav", ".m4a", ".aif", ".aiff", ".ogg", ".alac",
    ".mp4", ".wma", ".aac",
}

# --- Serato binary helpers ---------------------------------------------------

def _utf16be(text: str) -> bytes:
    """Encode a string as UTF-16 Big-Endian (no BOM)."""
    return text.encode("utf-16-be")


def _tag(name: str, payload: bytes) -> bytes:
    """Build a Serato binary tag: 4-char name + uint32 length + payload."""
    return name.encode("ascii") + struct.pack(">I", len(payload)) + payload


def _build_header() -> bytes:
    """Build the vrsn header block."""
    return _tag("vrsn", _utf16be("1.0/Serato ScratchLive Crate"))


def _build_column(name: str, width: str) -> bytes:
    """Build an ovct column definition."""
    payload = _tag("tvcn", _utf16be(name)) + _tag("tvcw", _utf16be(width))
    return _tag("ovct", payload)


def _build_columns() -> bytes:
    """Build all default column definitions."""
    columns = [
        ("song", "250"),
        ("artist", "250"),
        ("bpm", "30"),
        ("key", "30"),
        ("album", "250"),
        ("length", "250"),
        ("comment", "250"),
    ]
    return b"".join(_build_column(n, w) for n, w in columns)


def _build_track(filepath: str) -> bytes:
    """Build an otrk entry for a single track.

    Paths are relative to the root of the drive containing the crate.
    e.g. 'Users/me/Music/Sons/Afro/track.flac'
    """
    rel_path = filepath.replace(os.sep, "/")
    payload = _tag("ptrk", _utf16be(rel_path))
    return _tag("otrk", payload)


def build_crate(track_paths: list[str]) -> bytes:
    """Build a complete .crate file content."""
    data = _build_header() + _build_columns()
    for path in sorted(track_paths):
        data += _build_track(path)
    return data


# --- Filesystem scanning -----------------------------------------------------

def collect_audio_recursive(directory: str) -> list[str]:
    """Return all audio files in directory and all subdirectories."""
    files = []
    for root, _dirs, filenames in os.walk(directory):
        for f in filenames:
            if f.startswith("._"):  # macOS metadata files on USB drives
                continue
            _, ext = os.path.splitext(f)
            if ext.lower() in AUDIO_EXTENSIONS:
                files.append(os.path.join(root, f))
    return files


def scan_folder_tree(base_dir: str):
    """Walk the music tree and yield (crate_name, [audio_paths]) tuples.

    For each folder, the crate contains all audio files in that folder
    and all its subfolders (recursively). This matches how Serato parent
    crates typically work.
    """
    for root, dirs, _files in os.walk(base_dir):
        if root == base_dir:
            continue

        # Build crate name from relative path: Afro/amapiano → Afro%%amapiano
        rel = os.path.relpath(root, base_dir)
        crate_name = rel.replace(os.sep, "%%")

        all_audio = collect_audio_recursive(root)
        yield crate_name, all_audio


# --- Main --------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Sync Serato DJ crates with a folder structure."
    )
    parser.add_argument(
        "serato_dir",
        help="Path to the directory containing _Serato_ (e.g. /Users/me/Music)",
    )
    parser.add_argument(
        "music_dir",
        help="Path to the music folder whose subfolders become crates (e.g. /Users/me/Music/Sons)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without writing any files",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Remove crates that no longer match a folder in music_dir",
    )
    args = parser.parse_args()

    serato_dir = os.path.join(args.serato_dir, "_Serato_", "Subcrates")
    music_dir = os.path.realpath(args.music_dir)
    library_root = os.path.realpath(args.serato_dir)
    # External libraries live at the drive root. Local ~/Music uses /.
    drive_root = library_root if os.path.ismount(library_root) else os.path.abspath(os.sep)
    if os.path.commonpath([drive_root, music_dir]) != drive_root:
        parser.error("Music must be on the same drive as the external library.")

    if not os.path.isdir(music_dir):
        print(f"Error: music directory not found: {music_dir}")
        sys.exit(1)

    serato_parent = os.path.join(args.serato_dir, "_Serato_")
    if not os.path.isdir(serato_parent):
        print(f"Error: _Serato_ directory not found in: {args.serato_dir}")
        print("Make sure Serato DJ has been run at least once.")
        sys.exit(1)

    if not args.dry_run:
        os.makedirs(serato_dir, exist_ok=True)

    crates = sorted(scan_folder_tree(music_dir), key=lambda x: x[0])
    crate_names = {name for name, _ in crates}

    created = 0
    updated = 0
    skipped = 0
    deleted = 0

    for crate_name, audio_files in crates:
        crate_filename = f"{crate_name}.crate"
        crate_path = os.path.join(serato_dir, crate_filename)
        crate_data = build_crate([os.path.relpath(path, drive_root) for path in audio_files])

        if os.path.isfile(crate_path):
            with open(crate_path, "rb") as f:
                existing = f.read()
            if existing == crate_data:
                skipped += 1
                if args.dry_run:
                    print(f"  [SKIP]   {crate_filename} (unchanged)")
                continue
            action = "UPDATE"
            updated += 1
        else:
            action = "CREATE"
            created += 1

        n_tracks = len(audio_files)
        print(f"  [{action}] {crate_filename} ({n_tracks} tracks)")

        if not args.dry_run:
            with open(crate_path, "wb") as f:
                f.write(crate_data)

    if args.clean and os.path.isdir(serato_dir):
        for filename in sorted(os.listdir(serato_dir)):
            if not filename.endswith(".crate"):
                continue
            name = filename[:-6]  # strip .crate
            if name not in crate_names:
                print(f"  [DELETE] {filename}")
                deleted += 1
                if not args.dry_run:
                    os.remove(os.path.join(serato_dir, filename))

    print()
    summary = f"Done: {created} created, {updated} updated, {skipped} unchanged"
    if args.clean:
        summary += f", {deleted} deleted"
    print(summary)
    print(f"Total: {created + updated + skipped} crates")

    if args.dry_run:
        print("\n(Dry run — no files were modified)")


if __name__ == "__main__":
    main()
