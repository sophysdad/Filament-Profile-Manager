# Filament Profile Manager

A Windows desktop tool for syncing, sharing, and managing filament profiles across Orca-based slicers — including OrcaSlicer, Elegoo Slicer, Anycubic Slicer Next, Bambu Studio, Creality Print, Flashforge, and Snapmaker.

Built for people who use multiple slicers and want their tried-and-tested filament settings available everywhere, without manual copy-pasting or JSON editing.

---

## Features

- **Side-by-side profile browser** — view profiles from two slicers at once, with files highlighted red where content differs between them
- **One-click sync** — copy selected profiles from source to destination with automatic compatibility remapping
- **Cross-slicer compatibility** — automatically handles the difference between `compatible_printers`-style slicers (OrcaSlicer, Elegoo) and `inherits`-style slicers (Anycubic Slicer Next), including:
  - Auto-matching profiles to the correct base material in the destination slicer
  - Nozzle selection dialog showing which nozzle sizes to make the profile available under
  - Automatic `.info` sidecar generation for Anycubic Slicer Next
- **Nozzle compatibility editor** — add or remove printer/nozzle combinations from any profile without touching JSON
- **Profile diff viewer** — line-by-line comparison of profiles between slicers, with green/red highlighting
- **Export to ZIP** — bundle selected profiles into a shareable ZIP file with author name, slicer type, and notes
- **Import from ZIP** — preview ZIP contents, select which profiles to import, with overwrite warnings
- **Backup** — one-click timestamped backup of both profile folders
- **Swap slicers** — instantly flip source and target
- **Config persistence** — remembers your slicer paths between sessions

---

## Supported Slicers

Any slicer based on OrcaSlicer should work. Tested with:

| Slicer | Style |
|--------|-------|
| OrcaSlicer (official) | `compatible_printers` |
| Elegoo Slicer | `compatible_printers` |
| Anycubic Slicer Next | `inherits` |
| Bambu Studio | `compatible_printers` |
| Creality Print | `compatible_printers` |
| Flashforge (Orca variant) | `compatible_printers` |
| Snapmaker Orca | `compatible_printers` |

> **Note:** Anycubic Slicer Next uses a non-standard profile format and folder structure. This tool handles those differences automatically.

---

## Getting Started

### Option A — Run the exe (recommended)

1. Download `FilamentManager.exe` from the [latest release](../../releases/latest)
2. Double-click to run — no installation or Python required
3. On first launch, select your two slicer filament folders

### Option B — Run from source

Requires Python 3.10 or later. All dependencies are part of the Python standard library — no `pip install` needed.

```bash
python filament_manager.py
```

---

## First-Time Setup

On first launch a setup dialog will appear asking you to select two slicer profile directories. These are typically located at:

```
%APPDATA%\<SlicerName>\user\default\filament
```

For example:
```
%APPDATA%\OrcaSlicer\user\default\filament
%APPDATA%\AnycubicSlicerNext\user\636669\filament
```

> Anycubic and some other slicers use a user ID folder instead of `default`. The tool will detect this automatically.

Your folder paths are saved to `filament_manager_config.json` in the same directory as the script or exe.

---

## Syncing Profiles

1. Select one or more profiles in the **left (source)** list
2. Click **Sync →**
3. If syncing to an Anycubic-style slicer:
   - A **nozzle selection dialog** will appear — choose which nozzle sizes to make the profile available under (all detected nozzles are pre-selected)
   - The tool will auto-match the profile to the correct base material in the destination slicer
4. Confirm the copy

Profiles highlighted **red** have different content between the two slicers. Profiles in **grey** only exist on one side.

---

## Sharing Profiles

### Exporting
1. Select profiles in the left list
2. Click **Export Selected Profiles**
3. Fill in optional metadata (author, notes, slicer type)
4. Save the ZIP — share it anywhere

### Importing
1. Click **Import Profiles from ZIP**
2. Review the pack information and profile list
3. Tick/untick which profiles to import
4. Click **Import**

Profiles that would overwrite existing files are highlighted in red before you confirm.

---

## Known Limitations

- **Windows only** — profile paths are constructed using Windows `%APPDATA%` conventions
- **Anycubic nozzle matching defaults to 0.4mm** — if your source profiles don't specify a nozzle size in their `inherits` field, the tool defaults to a 0.4mm base profile. Use the nozzle selection dialog or the **Change Nozzle Compatibility** button to adjust after syncing
- **Bambu Studio cloud profiles** — profiles synced from Bambu Studio's cloud library are not user files and won't appear in the local filament folder
- **Profile inheritance chains** — deeply nested inheritance (profiles that inherit from profiles that inherit from profiles) is not currently resolved; only the immediate `inherits` field is rewritten

---

## Building from Source

To build your own exe:

```powershell
pip install pyinstaller
py -3.13 -m PyInstaller --onefile --windowed --name "FilamentManager" filament_manager.py
```

Output will be in the `dist\` folder.

---

## Contributing

Issues and pull requests are welcome. If your slicer stores profiles in an unusual location or format and the tool doesn't detect it correctly, please open an issue with:
- Your slicer name and version
- The path to your filament folder
- A sanitised example of a filament `.json` file (remove any personal settings if you like)

---

## License

MIT License — see [LICENSE](LICENSE) for details.
