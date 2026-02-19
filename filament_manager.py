import os
import json
import shutil
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import difflib
from datetime import datetime
import re


class FilamentManager:

    # ──────────────────────────────────────────────
    # INIT  (all attributes first, then setup calls)
    # ──────────────────────────────────────────────
    def __init__(self, root):
        self.root = root
        self.root.title("Filament Profile Manager - Orca-Style Slicer Sync")
        self.root.geometry("1150x850")

        # Core state
        self.source_dir    = tk.StringVar()
        self.target_dir    = tk.StringVar()
        self.source_slicer = tk.StringVar(value="Not set")
        self.target_slicer = tk.StringVar(value="Not set")
        self.source_status = tk.StringVar(value="Not set")
        self.target_status = tk.StringVar(value="Not set")

        self.printer_model = "Elegoo Centauri Carbon"
        self.config_file   = "filament_manager_config.json"

        self.slicer_types = {
            "Orca Slicer (official)":         "OrcaSlicer",
            "Elegoo Slicer":                  "ElegooSlicer",
            "Bambu Studio (or similar fork)": "BambuStudio",
            "Creality (branded Orca variant)":"CrealityPrint",
            "Snapmaker Orca":                 "SnapmakerOrca",
            "Flashforge Orca variant":        "Orca-Flashforge",
            "Anycubic Slicer Next":           "AnycubicSlicerNext",
            "Custom / Other":                 "",
        }

        self.source_select_all_var = tk.BooleanVar(value=False)
        self.target_select_all_var = tk.BooleanVar(value=False)

        # Internal state used by edit_compatibility
        self.current_printer = None
        self.original_state  = {}

        # Build UI first, then load config / profiles
        self.create_widgets()
        self.load_or_prompt_config()   # may open setup dialog
        self.update_sync_button_label()
        self.refresh_profiles()

    # ──────────────────────────────────────────────
    # CONFIG  load / save
    # ──────────────────────────────────────────────
    def load_or_prompt_config(self):
        loaded = False
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r") as f:
                    config = json.load(f)
                self.source_dir.set(config.get("source_dir", ""))
                self.target_dir.set(config.get("target_dir", ""))
                self.source_slicer.set(config.get("source_slicer", "Not set"))
                self.target_slicer.set(config.get("target_slicer", "Not set"))
                if (self.source_dir.get() and self.target_dir.get()
                        and os.path.exists(self.source_dir.get())
                        and os.path.exists(self.target_dir.get())):
                    loaded = True
            except Exception as e:
                print(f"Config load error: {e}")

        if not loaded:
            self.setup_both_slicers()

        self.update_status_labels()

    def save_config(self):
        config = {
            "source_dir":    self.source_dir.get(),
            "target_dir":    self.target_dir.get(),
            "source_slicer": self.source_slicer.get(),
            "target_slicer": self.target_slicer.get(),
        }
        try:
            with open(self.config_file, "w") as f:
                json.dump(config, f, indent=4)
        except Exception as e:
            messagebox.showerror("Config Error", f"Could not save config:\n{e}")

    # ──────────────────────────────────────────────
    # STATUS / LABEL HELPERS
    # ──────────────────────────────────────────────
    def update_status_labels(self):
        self.source_status.set(self.source_slicer.get())
        self.target_status.set(self.target_slicer.get())

    def update_sync_button_label(self):
        s = self.source_slicer.get()
        t = self.target_slicer.get()
        if hasattr(self, "sync_button"):
            self.sync_button.config(text=f"Sync {s} → {t}")

    # ──────────────────────────────────────────────
    # WIDGET CREATION
    # ──────────────────────────────────────────────
    def create_widgets(self):
        for i in range(7):
            self.root.rowconfigure(i, weight=1 if i == 4 else 0)
        self.root.columnconfigure(0, weight=1)
        self.root.columnconfigure(2, weight=1)

        # ── Source (left) side ──
        tk.Label(self.root, textvariable=self.source_status,
                 font=("Segoe UI", 12, "bold"), fg="blue").grid(
            row=0, column=0, columnspan=2, padx=15, pady=(15, 2), sticky="w")
        tk.Entry(self.root, textvariable=self.source_dir, width=65).grid(
            row=1, column=0, padx=15, pady=3, sticky="ew")
        tk.Button(self.root, text="Change",
                  command=lambda: self.setup_directory("source")).grid(
            row=1, column=1, padx=8, pady=3)
        tk.Checkbutton(self.root, text="Select All",
                       variable=self.source_select_all_var,
                       command=self.toggle_select_all_source).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=15)
        tk.Label(self.root, text="Red = content differs from the other slicer",
                 fg="red", font=("Segoe UI", 9)).grid(
            row=3, column=0, columnspan=2, sticky="w", padx=15)

        # ── Target (right) side ──
        tk.Label(self.root, textvariable=self.target_status,
                 font=("Segoe UI", 12, "bold"), fg="blue").grid(
            row=0, column=2, columnspan=2, padx=15, pady=(15, 2), sticky="w")
        tk.Entry(self.root, textvariable=self.target_dir, width=65).grid(
            row=1, column=2, padx=15, pady=3, sticky="ew")
        tk.Button(self.root, text="Change",
                  command=lambda: self.setup_directory("target")).grid(
            row=1, column=3, padx=8, pady=3)
        tk.Checkbutton(self.root, text="Select All",
                       variable=self.target_select_all_var,
                       command=self.toggle_select_all_target).grid(
            row=2, column=2, columnspan=2, sticky="w", padx=15)
        tk.Label(self.root, text="Red = content differs from the other slicer",
                 fg="red", font=("Segoe UI", 9)).grid(
            row=3, column=2, columnspan=2, sticky="w", padx=15)

        # ── Listboxes ──
        self.source_listbox = tk.Listbox(self.root, selectmode=tk.MULTIPLE,
                                         width=70, height=24,
                                         font=("Consolas", 10))
        self.source_listbox.grid(row=4, column=0, columnspan=2,
                                 padx=15, pady=5, sticky="nsew")

        self.target_listbox = tk.Listbox(self.root, selectmode=tk.MULTIPLE,
                                         width=70, height=24,
                                         font=("Consolas", 10))
        self.target_listbox.grid(row=4, column=2, columnspan=2,
                                 padx=15, pady=5, sticky="nsew")

        # ── Swap button ──
        tk.Button(self.root, text="↔ Swap Slicers", command=self.swap_dirs,
                  width=25, font=("Segoe UI", 10)).grid(
            row=5, column=0, columnspan=4, pady=10, sticky="ew")

        # ── Action buttons ──
        btn_frame = tk.Frame(self.root)
        btn_frame.grid(row=6, column=0, columnspan=4, pady=10, sticky="ew")

        self.sync_button = tk.Button(btn_frame, text="Sync ... → ...",
                                     command=self.sync_profiles,
                                     width=40, font=("Segoe UI", 10))
        self.sync_button.pack(pady=6, fill="x")

        tk.Button(btn_frame, text="Show Selected Profile Variations",
                  command=self.show_differences,
                  width=40, font=("Segoe UI", 10)).pack(pady=6, fill="x")
        tk.Button(btn_frame, text="Change Nozzle Compatibility",
                  command=self.edit_compatibility,
                  width=40, font=("Segoe UI", 10)).pack(pady=6, fill="x")
        tk.Button(btn_frame, text="Backup Both Profiles Folders",
                  command=self.backup_both,
                  width=40, font=("Segoe UI", 10)).pack(pady=6, fill="x")

        ttk.Separator(btn_frame, orient="horizontal").pack(fill="x", pady=6)

        share_frame = tk.Frame(btn_frame)
        share_frame.pack(fill="x")
        tk.Button(share_frame, text="📤  Export Selected Profiles",
                  command=self.export_profiles,
                  width=28, font=("Segoe UI", 10)).pack(side="left", padx=(0, 4), fill="x", expand=True)
        tk.Button(share_frame, text="📥  Import Profiles from ZIP",
                  command=self.import_profiles,
                  width=28, font=("Segoe UI", 10)).pack(side="left", padx=(4, 0), fill="x", expand=True)

    # ──────────────────────────────────────────────
    # PROFILE LIST  (refresh + colour coding)
    # ──────────────────────────────────────────────
    def refresh_profiles(self):
        """Repopulate both listboxes; colour names red where content differs."""
        self.source_listbox.delete(0, tk.END)
        self.target_listbox.delete(0, tk.END)

        src = self.source_dir.get()
        tgt = self.target_dir.get()

        src_files = self._list_json(src)
        tgt_files = self._list_json(tgt)

        all_names = sorted(set(src_files) | set(tgt_files))

        for name in all_names:
            # ── source side ──
            if name in src_files:
                self.source_listbox.insert(tk.END, name)
                idx = self.source_listbox.size() - 1
                if name in tgt_files:
                    if not self._files_equal(os.path.join(src, name),
                                             os.path.join(tgt, name)):
                        self.source_listbox.itemconfig(idx, fg="red")
                else:
                    self.source_listbox.itemconfig(idx, fg="gray")  # only in source

            # ── target side ──
            if name in tgt_files:
                self.target_listbox.insert(tk.END, name)
                idx = self.target_listbox.size() - 1
                if name in src_files:
                    if not self._files_equal(os.path.join(src, name),
                                             os.path.join(tgt, name)):
                        self.target_listbox.itemconfig(idx, fg="red")
                else:
                    self.target_listbox.itemconfig(idx, fg="gray")  # only in target

        # Reset select-all checkboxes
        self.source_select_all_var.set(False)
        self.target_select_all_var.set(False)

    def _list_json(self, folder):
        """Return a set of .json filenames in folder (empty set if invalid)."""
        if not folder or not os.path.exists(folder):
            return set()
        return {f for f in os.listdir(folder) if f.lower().endswith(".json")}

    def _files_equal(self, path_a, path_b):
        """Return True if both JSON files contain identical key/value data."""
        try:
            with open(path_a, "r", encoding="utf-8") as fa:
                a = json.load(fa)
            with open(path_b, "r", encoding="utf-8") as fb:
                b = json.load(fb)
            return a == b
        except Exception:
            return False

    # ──────────────────────────────────────────────
    # SELECT ALL TOGGLES
    # ──────────────────────────────────────────────
    def toggle_select_all_source(self):
        if self.source_select_all_var.get():
            self.source_listbox.select_set(0, tk.END)
        else:
            self.source_listbox.select_clear(0, tk.END)

    def toggle_select_all_target(self):
        if self.target_select_all_var.get():
            self.target_listbox.select_set(0, tk.END)
        else:
            self.target_listbox.select_clear(0, tk.END)

    # ──────────────────────────────────────────────
    # SWAP DIRS
    # ──────────────────────────────────────────────
    def swap_dirs(self):
        src, tgt         = self.source_dir.get(),    self.target_dir.get()
        src_sl, tgt_sl   = self.source_slicer.get(), self.target_slicer.get()
        self.source_dir.set(tgt);    self.target_dir.set(src)
        self.source_slicer.set(tgt_sl); self.target_slicer.set(src_sl)
        self.save_config()
        self.update_status_labels()
        self.update_sync_button_label()
        self.refresh_profiles()

    # ──────────────────────────────────────────────
    # SYNC  (source → target, with full compatibility remapping)
    # ──────────────────────────────────────────────
    def sync_profiles(self):
        sel = self.source_listbox.curselection()
        if not sel:
            messagebox.showwarning("Nothing selected",
                                   "Select one or more profiles in the left list to sync.")
            return
        src = self.source_dir.get()
        tgt = self.target_dir.get()
        if not src or not tgt:
            messagebox.showerror("Error", "Both source and target folders must be set.")
            return

        names = [self.source_listbox.get(i) for i in sel]

        # ── detect destination slicer style before showing any dialogs ──
        uses_info_files = self._destination_uses_info_files(tgt)
        uses_inherits   = self._destination_uses_inherits(tgt, names)

        # ── for inherits-style slicers, ask nozzle selection BEFORE confirming ──
        nozzle_selection = {}
        if uses_inherits:
            printer_nozzles  = self._get_destination_printer_nozzles(tgt)
            nozzle_selection = self._nozzle_select_dialog(printer_nozzles)
            if nozzle_selection is None:
                return   # user cancelled — nothing copied, nothing changed

        confirm = messagebox.askyesno(
            "Confirm Sync",
            f"Copy {len(names)} profile(s) from:\n  {src}\nto:\n  {tgt}\n\n"
            "Existing files in the target will be overwritten. Continue?")
        if not confirm:
            return

        # ── copy JSON files ──
        count, errors = 0, []
        for name in names:
            try:
                shutil.copy2(os.path.join(src, name), os.path.join(tgt, name))
                # do NOT copy .info from source — it contains source-slicer
                # specific base_id values. A fresh one will be generated below.
                count += 1
            except Exception as e:
                errors.append(f"{name}: {e}")

        if errors:
            messagebox.showerror("Sync Errors", "Errors during copy:\n" + "\n".join(errors))

        errored      = {e.split(":")[0] for e in errors}
        copied_names = [n for n in names if n not in errored]

        notes = []

        # ── path A: inherits-style slicer (e.g. Anycubic) ──
        if uses_inherits:

            system_bases = self._get_system_base_profiles(tgt)
            if system_bases:
                remap, unmatched = self._auto_match_inherits(tgt, copied_names, system_bases)
                if remap:
                    applied = self._apply_inherits_remap(
                        tgt, copied_names, remap, nozzle_selection)
                    if applied:
                        notes.append(f"Auto-updated 'inherits' field in {applied} profile(s).")
                if unmatched:
                    notes.append(
                        f"⚠ Could not auto-match {len(unmatched)} profile(s) to a base:\n"
                        + "\n".join(f"  • {n}" for n in unmatched)
                        + "\n\nThese profiles were copied but may not appear in the slicer. "
                          "Use 'Change Nozzle Compatibility' to fix them manually.")
            else:
                notes.append("⚠ Could not find system base profiles in the destination "
                             "slicer — 'inherits' field not updated.")

            if nozzle_selection:
                total_nozzles = sum(len(v) for v in nozzle_selection.values())
                notes.append(f"Set compatibility for {total_nozzles} nozzle size(s) "
                             f"across {len(nozzle_selection)} printer(s).")

            # always generate fresh .info sidecars for inherits-style destinations
            gen = self._generate_info_sidecars(tgt, copied_names)
            if gen:
                notes.append(f"Generated {gen} .info sidecar file(s).")

        # ── path B: compatible_printers-style slicer (OrcaSlicer, Elegoo, etc.) ──
        else:
            tgt_printers     = set(self.detect_printers(tgt))
            tgt_printers.discard("No printers detected")
            src_printer_refs = self._collect_printer_refs(tgt, copied_names)
            orphaned         = {ref for ref in src_printer_refs if ref not in tgt_printers}

            if orphaned:
                remap = self._remap_printers_dialog(orphaned, sorted(tgt_printers))
                if remap is None:
                    messagebox.showwarning(
                        "Remapping Skipped",
                        f"Synced {count} profile(s).\n\n"
                        "⚠ Printer compatibility was NOT updated. Profiles may not appear "
                        "in the destination slicer until remapped.")
                    self.refresh_profiles()
                    return
                if remap:
                    self._apply_printer_remap(tgt, copied_names, remap)
                    mapped = sum(1 for v in remap.values() if v)
                    notes.append(f"Remapped printer compatibility for {mapped} printer name(s).")
            else:
                notes.append("All printer compatibility entries matched — no remapping needed.")

        msg = f"Synced {count} profile(s) successfully."
        if notes:
            msg += "\n\n" + "\n".join(notes)
        messagebox.showinfo("Sync Complete", msg)
        self.refresh_profiles()

    # ── destination style detection ──────────────────

    def _destination_uses_info_files(self, tgt_dir):
        """Return True if the target folder already contains any .info files."""
        try:
            return any(f.lower().endswith(".info") for f in os.listdir(tgt_dir))
        except Exception:
            return False

    def _destination_uses_inherits(self, tgt_dir, filenames):
        """Return True if the destination slicer uses 'inherits'-style profiles
        (e.g. Anycubic) rather than 'compatible_printers' (OrcaSlicer/Elegoo).

        Detection order:
          1. Check the system filament folder — the most reliable signal, since
             system base profiles always use 'inherits' in Anycubic-style slicers.
          2. Check existing user files in the target folder (excluding the files
             we just copied, which came from a different slicer).
          3. Check whether .info sidecar files are present — a strong Anycubic signal.
        """
        # 1. Check system base profiles — most reliable
        sys_dir = self._find_system_filament_dir(tgt_dir)
        if sys_dir:
            try:
                for fname in os.listdir(sys_dir):
                    if not fname.lower().endswith(".json"):
                        continue
                    fp = os.path.join(sys_dir, fname)
                    try:
                        with open(fp, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        if "inherits" in data:
                            print(f"_destination_uses_inherits: inherits found in system profile {fname}")
                            return True
                    except Exception:
                        pass
                    break  # only need to check one file
            except Exception:
                pass

        # 2. Check existing user files, skipping the ones we just copied
        copied_set = set(filenames)
        try:
            for fname in os.listdir(tgt_dir):
                if not fname.lower().endswith(".json") or fname in copied_set:
                    continue
                fp = os.path.join(tgt_dir, fname)
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if "inherits" in data:
                        print(f"_destination_uses_inherits: inherits found in existing user profile {fname}")
                        return True
                except Exception:
                    pass
        except Exception:
            pass

        # 3. Presence of .info files is a strong Anycubic indicator
        if self._destination_uses_info_files(tgt_dir):
            print("_destination_uses_inherits: .info files detected, treating as inherits-style")
            return True

        print("_destination_uses_inherits: no inherits signals found, using compatible_printers path")
        return False

    # ── system base profile discovery ────────────────

    def _find_system_filament_dir(self, user_filament_dir):
        """Locate the slicer's system filament folder by walking up from the
        user filament directory and looking for system/<brand>/filament."""
        ancestor = user_filament_dir
        for _ in range(6):
            ancestor = os.path.dirname(ancestor)
            if not ancestor or ancestor == os.path.dirname(ancestor):
                break
            system_root = os.path.join(ancestor, "system")
            if os.path.isdir(system_root):
                # scan one level of brand sub-folders
                try:
                    for brand in os.listdir(system_root):
                        candidate = os.path.join(system_root, brand, "filament")
                        if os.path.isdir(candidate):
                            return candidate
                except Exception:
                    pass
        return None

    def _get_system_base_profiles(self, user_filament_dir):
        """Return sorted list of base profile names (filenames without .json)
        from the system filament folder."""
        sys_dir = self._find_system_filament_dir(user_filament_dir)
        if not sys_dir:
            print(f"_get_system_base_profiles: no system filament dir found near {user_filament_dir}")
            return []
        print(f"_get_system_base_profiles: scanning {sys_dir}")
        bases = []
        try:
            for fname in os.listdir(sys_dir):
                if fname.lower().endswith(".json") and not fname.startswith("."):
                    bases.append(fname[:-5])   # strip .json
        except Exception as e:
            print(f"_get_system_base_profiles error: {e}")
        return sorted(bases)

    # ── material type extraction ──────────────────────

    # Common material keywords in order of specificity (longer matches first)
    _MATERIALS = ["ASA+CF", "ABS+CF", "PA-CF", "PA12-CF", "PETG-CF", "PLA-CF",
                  "PLA+", "PETG+", "TPU95A", "TPU87A", "TPU", "HIPS", "PETG",
                  "PLA", "ABS", "ASA", "PC", "PA12", "PA", "PVA", "BVOH"]

    def _extract_material(self, text):
        """Extract the best-matching material keyword from a profile name or
        inherits string. Returns uppercase string or empty string."""
        if not text:
            return ""
        upper = text.upper()
        for mat in self._MATERIALS:
            if mat in upper:
                return mat
        return ""

    # ── inherits remapping ────────────────────────────

    def _get_destination_printer_nozzles(self, tgt_dir):
        """Return a dict {printer_name: [nozzle_strings]} for all printers
        detected in the destination machine folder."""
        machine_dir = self._find_machine_dir(tgt_dir)
        if not machine_dir:
            return {}
        result = {}
        try:
            for fname in os.listdir(machine_dir):
                if not fname.lower().endswith(".json"):
                    continue
                fp = os.path.join(machine_dir, fname)
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    settings_id = data.get("printer_settings_id", "")
                    if not settings_id:
                        continue
                    nozzle_match = re.search(r"\s+(\d+\.\d+)\s+[Nn]ozzle", settings_id)
                    if nozzle_match:
                        nozzle_start = nozzle_match.start()
                        printer_name = settings_id[:nozzle_start].strip().rstrip(" -").strip()
                        nozzle_str   = f"{nozzle_match.group(1)} nozzle"
                    else:
                        printer_name = settings_id.strip().rstrip(" -").strip()
                        nozzle_str   = "0.4 nozzle"
                    if printer_name:
                        result.setdefault(printer_name, [])
                        if nozzle_str not in result[printer_name]:
                            result[printer_name].append(nozzle_str)
                except Exception as e:
                    print(f"_get_destination_printer_nozzles error on {fname}: {e}")
        except Exception as e:
            print(f"_get_destination_printer_nozzles error: {e}")
        # sort nozzle lists numerically
        for printer in result:
            result[printer] = sorted(result[printer],
                                     key=lambda n: float(re.search(r"[\d.]+", n).group()))
        return result

    def _nozzle_select_dialog(self, printer_nozzles):
        """Show a compact dialog listing each detected destination printer and
        its nozzle sizes as checkboxes, all pre-ticked.

        Returns dict {printer_name: [selected_nozzle_strings]} or None if cancelled.
        """
        if not printer_nozzles:
            return {}

        top = tk.Toplevel(self.root)
        top.title("Select Nozzle Compatibility")
        top.geometry("480x420")
        top.transient(self.root)
        top.grab_set()
        top.resizable(True, True)

        tk.Label(top, text="Nozzle Compatibility",
                 font=("Segoe UI", 12, "bold")).pack(pady=(14, 2))
        tk.Label(top,
                 text="Choose which nozzle sizes these profiles will be\n"
                      "available under in the destination slicer.\n"
                      "All detected nozzles are pre-selected.",
                 font=("Segoe UI", 9), fg="gray", justify="center").pack(pady=(0, 8))

        # scrollable content
        outer = tk.Frame(top, bd=1, relief="sunken")
        outer.pack(fill="both", expand=True, padx=16, pady=(0, 4))
        canvas = tk.Canvas(outer, highlightthickness=0)
        sb     = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas)
        cw    = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(cw, width=e.width))

        check_vars = {}   # {printer: {nozzle: BooleanVar}}

        for printer in sorted(printer_nozzles):
            nozzles = printer_nozzles[printer]
            grp = tk.LabelFrame(inner, text=printer, padx=10, pady=6,
                                font=("Segoe UI", 9, "bold"))
            grp.pack(fill="x", padx=8, pady=4)
            check_vars[printer] = {}
            for nozzle in nozzles:
                var = tk.BooleanVar(value=True)
                check_vars[printer][nozzle] = var
                tk.Checkbutton(grp, text=nozzle, variable=var,
                               font=("Segoe UI", 10)).pack(anchor="w", padx=8, pady=1)

        ttk.Separator(top, orient="horizontal").pack(fill="x", padx=16, pady=6)

        result = {"value": None}   # None = cancelled, {} = confirmed (possibly empty)

        def do_confirm():
            # build selection from current checkbox state
            selection = {}
            for printer, nozzles in check_vars.items():
                chosen = [nz for nz, var in nozzles.items() if var.get()]
                if chosen:
                    selection[printer] = chosen
            result["value"] = selection
            top.destroy()

        def do_cancel():
            result["value"] = None   # explicit cancel — no changes
            top.destroy()

        # closing the window (X button) = cancel
        top.protocol("WM_DELETE_WINDOW", do_cancel)

        btn_frame = tk.Frame(top)
        btn_frame.pack(pady=4)
        tk.Button(btn_frame, text="Confirm", command=do_confirm,
                  width=18, font=("Segoe UI", 10)).pack(side="left", padx=6)
        tk.Button(btn_frame, text="Cancel", command=do_cancel,
                  width=18, font=("Segoe UI", 10)).pack(side="left", padx=6)

        top.wait_window(top)

        return result["value"]   # None if cancelled, dict if confirmed

    def _auto_match_inherits(self, tgt_dir, filenames, system_bases):
        """Automatically match each copied profile to the best system base profile.

        Matching logic (in priority order):
          1. material type  (e.g. PLA, PETG)
          2. nozzle size    (e.g. 0.4)
          3. printer name   (partial match against destination printers)

        Returns (remap_dict, unmatched_list):
          remap_dict    — {filename: best_base_name} for confident matches
          unmatched_list — filenames where no confident match was found
        """
        valid_bases  = set(system_bases)
        remap        = {}
        unmatched    = []

        # pre-detect destination printers for name-matching
        tgt_printers = [p for p in self.detect_printers(tgt_dir)
                        if p != "No printers detected"]

        for fname in filenames:
            fp = os.path.join(tgt_dir, fname)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                continue

            current_inherits = data.get("inherits", "")

            # already valid — nothing to do
            if current_inherits in valid_bases:
                continue

            # ── extract signals from the profile ──
            material = (self._extract_material(current_inherits)
                        or self._extract_material(data.get("name", ""))
                        or self._extract_material(fname))

            nozzle_match = re.search(r"(\d+\.\d+)\s*[Nn]ozzle", current_inherits)
            # default to 0.4 — by far the most common nozzle size
            nozzle = nozzle_match.group(1) if nozzle_match else "0.4"

            # ── score each system base ──
            # score: 4 = material+nozzle+printer, 3 = material+nozzle,
            #         2 = material only,           0 = no match
            best_score = -1
            best_base  = None

            for base in system_bases:
                score = 0
                base_upper = base.upper()

                if material and material.upper() in base_upper:
                    score += 2
                if nozzle and nozzle in base:
                    score += 1
                # bonus if a known destination printer name appears in base
                for printer in tgt_printers:
                    if printer.upper() in base_upper:
                        score += 1
                        break

                if score > best_score:
                    best_score = score
                    best_base  = base

            # require at least a material match (score >= 2) for confidence
            if best_base and best_score >= 2:
                remap[fname] = best_base
                print(f"auto_match: {fname} → {best_base} (score {best_score})")
            else:
                unmatched.append(fname)
                print(f"auto_match: {fname} — no confident match (best score {best_score})")

        return remap, unmatched

    def _apply_inherits_remap(self, tgt_dir, filenames, remap, nozzle_selection=None):
        """Write the new inherits value into each profile JSON and set
        compatible_printers from the nozzle_selection dict.

        remap            = {filename: new_inherits_string}
        nozzle_selection = {printer_name: [nozzle_strings]} or None (skip)
        Returns count of files updated."""
        count = 0
        for fname, new_inherits in remap.items():
            fp = os.path.join(tgt_dir, fname)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data["inherits"] = new_inherits

                # build compatible_printers from nozzle_selection
                if nozzle_selection:
                    entries = []
                    for printer, nozzles in nozzle_selection.items():
                        for nozzle in nozzles:
                            entries.append(f"{printer} {nozzle}")
                    data["compatible_printers"] = entries
                else:
                    # no selection made — remove the old source entries so the
                    # profile at least appears under the inherits base nozzle
                    data.pop("compatible_printers", None)

                with open(fp, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
                count += 1
                print(f"_apply_inherits_remap: {fname} → {new_inherits} "
                      f"({len(data.get("compatible_printers", []))} nozzle entries)")
            except Exception as e:
                print(f"_apply_inherits_remap error on {fname}: {e}")
        return count

    # ── .info sidecar generation ──────────────────────

    def _generate_info_sidecars(self, tgt_dir, filenames):
        """Generate a fresh .info sidecar for each JSON file in filenames
        that does not already have one. Returns count generated."""
        import time
        count = 0
        for fname in filenames:
            info_path = os.path.join(tgt_dir, fname.replace(".json", ".info"))
            if os.path.exists(info_path):
                continue   # already has one (copied from source)
            try:
                ts = int(time.time())
                content = (
                    f"sync_info = create\r\n"
                    f"user_id = \r\n"
                    f"setting_id = \r\n"
                    f"base_id = \r\n"
                    f"updated_time = {ts}\r\n"
                )
                with open(info_path, "w", encoding="utf-8", newline="") as f:
                    f.write(content)
                count += 1
            except Exception as e:
                print(f"_generate_info_sidecars error on {fname}: {e}")
        return count

    # ── compatible_printers helpers (OrcaSlicer / Elegoo style) ─

    def _collect_printer_refs(self, folder, filenames):
        """Return the set of all printer base-names referenced in compatible_printers
        across the given filenames (nozzle suffix stripped)."""
        refs = set()
        for fname in filenames:
            fp = os.path.join(folder, fname)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for entry in data.get("compatible_printers", []):
                    match = re.search(r"\s+\d+\.\d+\s+[Nn]ozzle", entry)
                    base = entry[:match.start()].strip() if match else entry.strip()
                    if base:
                        refs.add(base)
            except Exception as e:
                print(f"_collect_printer_refs error on {fname}: {e}")
        return refs

    def _apply_printer_remap(self, folder, filenames, remap):
        """Rewrite compatible_printers in each file using the remap dict
        {old_base_name: new_base_name}. Blank new names are left unchanged."""
        for fname in filenames:
            fp = os.path.join(folder, fname)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                old_entries = data.get("compatible_printers", [])
                new_entries = []
                for entry in old_entries:
                    match = re.search(r"\s+\d+\.\d+\s+[Nn]ozzle", entry)
                    base   = entry[:match.start()].strip() if match else entry.strip()
                    suffix = entry[match.start():] if match else ""
                    if base in remap and remap[base]:
                        new_entries.append(remap[base] + suffix)
                    else:
                        new_entries.append(entry)
                data["compatible_printers"] = new_entries
                with open(fp, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
            except Exception as e:
                print(f"_apply_printer_remap error on {fname}: {e}")

    def _remap_printers_dialog(self, orphaned_printers, dest_printers):
        """Show a mapping dialog for unrecognised source printers.
        Returns dict {old_name: new_name}, or None if the user clicks Skip."""
        top = tk.Toplevel(self.root)
        top.title("Map Printer Compatibility")
        top.geometry("700x500")
        top.transient(self.root)
        top.grab_set()
        top.resizable(True, True)

        tk.Label(top, text="Printer Compatibility Remapping",
                 font=("Segoe UI", 12, "bold")).pack(pady=(14, 2))
        tk.Label(top,
                 text="The synced profiles reference printers not found in the destination slicer.\n"
                      "Map each source printer to its equivalent in the destination, or leave\n"
                      "a row set to \"— leave unchanged —\" to keep the original entry.",
                 font=("Segoe UI", 9), fg="gray", justify="center").pack(pady=(0, 8))

        hdr = tk.Frame(top)
        hdr.pack(fill="x", padx=20)
        tk.Label(hdr, text="Source printer (not found in destination)",
                 font=("Segoe UI", 9, "bold"), width=40, anchor="w").pack(side="left")
        tk.Label(hdr, text="Map to →  destination printer",
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(side="left", padx=(8, 0))
        ttk.Separator(top, orient="horizontal").pack(fill="x", padx=20, pady=4)

        container = tk.Frame(top)
        container.pack(fill="both", expand=True, padx=20)
        canvas    = tk.Canvas(container, highlightthickness=0)
        sb        = tk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        rows_frame = tk.Frame(canvas)
        cw = canvas.create_window((0, 0), window=rows_frame, anchor="nw")
        rows_frame.bind("<Configure>",
                        lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(cw, width=e.width))

        dropdown_opts = ["— leave unchanged —"] + (dest_printers if dest_printers else [])
        combo_vars = {}

        for old_name in sorted(orphaned_printers):
            row = tk.Frame(rows_frame)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=old_name, font=("Consolas", 10), fg="red",
                     width=40, anchor="w").pack(side="left")
            var = tk.StringVar(value=dropdown_opts[0])
            combo_vars[old_name] = var
            if dest_printers:
                ttk.Combobox(row, textvariable=var, values=dropdown_opts,
                             state="normal", width=34).pack(side="left", padx=(8, 0))
            else:
                tk.Entry(row, textvariable=var, width=36,
                         font=("Segoe UI", 10)).pack(side="left", padx=(8, 0))

        ttk.Separator(top, orient="horizontal").pack(fill="x", padx=20, pady=8)
        result = {"mapping": None}

        def do_apply():
            mapping = {}
            for old, var in combo_vars.items():
                val = var.get().strip()
                mapping[old] = "" if (not val or val == "— leave unchanged —") else val
            result["mapping"] = mapping
            top.destroy()

        btn_frame = tk.Frame(top)
        btn_frame.pack(pady=6)
        tk.Button(btn_frame, text="Apply Remapping", command=do_apply,
                  width=22, font=("Segoe UI", 10)).pack(side="left", padx=6)
        tk.Button(btn_frame, text="Skip (keep originals)", command=top.destroy,
                  width=22, font=("Segoe UI", 10)).pack(side="left", padx=6)

        self.root.wait_window(top)
        return result["mapping"]

        # ──────────────────────────────────────────────
    # SHOW DIFFERENCES  (diff viewer)
    # ──────────────────────────────────────────────
    def show_differences(self):
        src_sel = self.source_listbox.curselection()
        tgt_sel = self.target_listbox.curselection()

        # Collect names from whichever side has a selection
        names = []
        if src_sel:
            names = [self.source_listbox.get(i) for i in src_sel]
        elif tgt_sel:
            names = [self.target_listbox.get(i) for i in tgt_sel]

        if not names:
            messagebox.showwarning("Nothing selected",
                                   "Select one or more profiles in either list first.")
            return

        src = self.source_dir.get()
        tgt = self.target_dir.get()

        top = tk.Toplevel(self.root)
        top.title("Profile Differences")
        top.geometry("1000x700")

        txt = ScrolledText(top, font=("Consolas", 10), wrap="none")
        txt.pack(fill="both", expand=True, padx=10, pady=10)

        txt.tag_configure("add",  foreground="green")
        txt.tag_configure("rem",  foreground="red")
        txt.tag_configure("head", foreground="blue", font=("Consolas", 10, "bold"))
        txt.tag_configure("info", foreground="gray")

        any_diff = False
        for name in names:
            sp = os.path.join(src, name)
            tp = os.path.join(tgt, name)

            txt.insert(tk.END, f"\n{'='*80}\n{name}\n{'='*80}\n", "head")

            if not os.path.exists(sp):
                txt.insert(tk.END, "  [Not present in source]\n", "info")
                continue
            if not os.path.exists(tp):
                txt.insert(tk.END, "  [Not present in target]\n", "info")
                continue

            try:
                with open(sp, "r", encoding="utf-8") as f:
                    src_lines = f.readlines()
                with open(tp, "r", encoding="utf-8") as f:
                    tgt_lines = f.readlines()
            except Exception as e:
                txt.insert(tk.END, f"  Error reading files: {e}\n", "info")
                continue

            diff = list(difflib.unified_diff(
                tgt_lines, src_lines,
                fromfile=f"target/{name}", tofile=f"source/{name}"))

            if not diff:
                txt.insert(tk.END, "  Files are identical.\n", "info")
            else:
                any_diff = True
                for line in diff:
                    if line.startswith("+") and not line.startswith("+++"):
                        txt.insert(tk.END, line, "add")
                    elif line.startswith("-") and not line.startswith("---"):
                        txt.insert(tk.END, line, "rem")
                    elif line.startswith("@@"):
                        txt.insert(tk.END, line, "head")
                    else:
                        txt.insert(tk.END, line)

        if not any_diff:
            txt.insert(tk.END, "\nAll selected profiles are identical between slicers.\n", "info")

        txt.config(state="disabled")
        tk.Button(top, text="Close", command=top.destroy).pack(pady=8)

    # ──────────────────────────────────────────────
    # BACKUP
    # ──────────────────────────────────────────────
    def backup_both(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backed_up, errors = [], []

        for label, folder in [("source", self.source_dir.get()),
                               ("target", self.target_dir.get())]:
            if not folder or not os.path.exists(folder):
                errors.append(f"{label.capitalize()} folder is not set or does not exist.")
                continue
            dest = f"{folder}_backup_{timestamp}"
            try:
                shutil.copytree(folder, dest)
                backed_up.append(dest)
            except Exception as e:
                errors.append(f"{label.capitalize()}: {e}")

        msg = ""
        if backed_up:
            msg += "Backups created:\n" + "\n".join(backed_up)
        if errors:
            msg += ("\n\n" if msg else "") + "Errors:\n" + "\n".join(errors)
        messagebox.showinfo("Backup Complete", msg or "Nothing to back up.")

    # ──────────────────────────────────────────────
    # FOLDER HELPERS
    # ──────────────────────────────────────────────
    def count_json_files(self, folder):
        if not os.path.exists(folder):
            return 0
        return sum(1 for f in os.listdir(folder) if f.lower().endswith(".json"))

    def change_folder(self, folder_var, count_var):
        dir_path = filedialog.askdirectory(
            title="Select Filament Folder",
            initialdir=folder_var.get() or os.path.expandvars("%APPDATA%"),
            mustexist=True,
        )
        if dir_path:
            count = self.count_json_files(dir_path)
            folder_var.set(dir_path)
            count_var.set(f"Found {count} filament profile(s)")
            if count == 0:
                messagebox.showwarning("No Profiles",
                                       "No filament profiles found in this folder.")

    # ──────────────────────────────────────────────
    # SETUP DIALOGS
    # ──────────────────────────────────────────────
    def setup_both_slicers(self):
        top = tk.Toplevel(self.root)
        top.title("Initial Setup")
        top.geometry("700x500")
        top.transient(self.root)
        top.grab_set()

        tk.Label(top,
                 text="First-time setup: Configure your two slicer profile directories.\n\n"
                      "These are typically the 'filament' folders under each slicer's user data path "
                      "(e.g., %APPDATA%\\SlicerName\\user\\default\\filament on Windows).\n\n"
                      "Select slicer types below. Filament profiles will be auto-detected and counted.\n"
                      "Change the folder if needed. Press Continue when both are correct.",
                 wraplength=650, justify="left", font=("Arial", 11)).pack(pady=15)

        frame = tk.Frame(top)
        frame.pack(fill="both", expand=True, padx=20, pady=10)

        left_frame  = tk.LabelFrame(frame, text="Left Slicer",  padx=10, pady=10)
        left_frame.pack(side="left",  fill="both", expand=True, padx=10)
        right_frame = tk.LabelFrame(frame, text="Right Slicer", padx=10, pady=10)
        right_frame.pack(side="right", fill="both", expand=True, padx=10)

        left_type   = tk.StringVar(value=list(self.slicer_types.keys())[0])
        left_folder = tk.StringVar()
        left_count  = tk.StringVar(value="Checking...")

        right_type   = tk.StringVar(value=list(self.slicer_types.keys())[0])
        right_folder = tk.StringVar()
        right_count  = tk.StringVar(value="Checking...")

        for frm, stype, sfolder, scount in [
            (left_frame,  left_type,  left_folder,  left_count),
            (right_frame, right_type, right_folder, right_count),
        ]:
            ttk.Combobox(frm, textvariable=stype,
                         values=list(self.slicer_types.keys()),
                         state="readonly").pack(fill="x", pady=5)
            tk.Entry(frm, textvariable=sfolder, width=50).pack(fill="x", pady=5)
            tk.Label(frm, textvariable=scount).pack(anchor="w")
            tk.Button(frm, text="Change Folder",
                      command=lambda fv=sfolder, cv=scount: self.change_folder(fv, cv)
                      ).pack(pady=5)

        def detect_folders():
            for stype, sfolder, scount in [
                (left_type,  left_folder,  left_count),
                (right_type, right_folder, right_count),
            ]:
                appdata_key = self.slicer_types.get(stype.get(), "")
                path = (os.path.expandvars(
                    f"%APPDATA%\\{appdata_key}\\user\\default\\filament")
                        if appdata_key else "")
                if path and os.path.exists(path):
                    sfolder.set(path)
                    n = self.count_json_files(path)
                    scount.set(f"Found {n} filament profile(s)")
                else:
                    sfolder.set("")
                    scount.set("Not found - please browse")

        left_type.trace("w",  lambda *a: detect_folders())
        right_type.trace("w", lambda *a: detect_folders())
        detect_folders()

        def continue_setup():
            if not left_folder.get() or not right_folder.get():
                messagebox.showerror("Incomplete", "Both folders must be set.", parent=top)
                return
            lc = self.count_json_files(left_folder.get())
            rc = self.count_json_files(right_folder.get())
            if lc == 0 or rc == 0:
                if not messagebox.askyesno(
                        "Low Profiles",
                        f"Left has {lc} profile(s)\nRight has {rc} profile(s)\n\nContinue anyway?",
                        parent=top):
                    return
            self.source_dir.set(left_folder.get())
            self.source_slicer.set(left_type.get())
            self.target_dir.set(right_folder.get())
            self.target_slicer.set(right_type.get())
            self.save_config()
            self.update_status_labels()
            self.update_sync_button_label()
            self.refresh_profiles()
            top.destroy()

        tk.Button(top, text="Continue to Main Screen",
                  command=continue_setup, width=30).pack(pady=20)
        self.root.wait_window(top)

    def setup_directory(self, which):
        top = tk.Toplevel(self.root)
        top.title(f"Change {which.capitalize()} Slicer")
        top.geometry("500x380")
        top.transient(self.root)
        top.grab_set()

        tk.Label(top, text=f"Select slicer type for your {which} directory:",
                 font=("Arial", 11)).pack(pady=15)

        current = (self.source_slicer.get() if which == "source"
                   else self.target_slicer.get())
        slicer_var = tk.StringVar(value=current or list(self.slicer_types.keys())[0])
        ttk.Combobox(top, textvariable=slicer_var,
                     values=list(self.slicer_types.keys()),
                     state="readonly", width=45).pack(pady=10)

        tk.Label(top,
                 text="Suggested filament folder path (click 'Use Current' to accept):",
                 fg="dark blue", wraplength=460, justify="left").pack(pady=5)

        folder_var = tk.StringVar()
        count_var  = tk.StringVar(value="Checking...")
        tk.Entry(top, textvariable=folder_var, width=50).pack(fill="x", pady=5)
        tk.Label(top, textvariable=count_var).pack(anchor="w", pady=3)

        def update_folder(*_):
            appdata_key = self.slicer_types.get(slicer_var.get(), "")
            path = (os.path.expandvars(
                f"%APPDATA%\\{appdata_key}\\user\\default\\filament")
                    if appdata_key else "")
            folder_var.set(path if (path and os.path.exists(path)) else "")
            n = self.count_json_files(path) if path else 0
            count_var.set(f"Found {n} filament profile(s)"
                          if n > 0 else "No profiles found - browse if needed")

        slicer_var.trace("w", update_folder)
        update_folder()

        def accept_current():
            if not folder_var.get():
                messagebox.showerror("No Folder", "No folder selected or detected.", parent=top)
                return
            n = self.count_json_files(folder_var.get())
            if n == 0:
                if not messagebox.askyesno("No profiles",
                                           "0 .json files found. Continue anyway?",
                                           parent=top):
                    return
            if which == "source":
                self.source_dir.set(folder_var.get())
                self.source_slicer.set(slicer_var.get())
            else:
                self.target_dir.set(folder_var.get())
                self.target_slicer.set(slicer_var.get())
            self.save_config()
            self.update_status_labels()
            self.update_sync_button_label()
            self.refresh_profiles()
            top.destroy()

        tk.Button(top, text="Use Current Folder", command=accept_current, width=30).pack(pady=10)
        tk.Button(top, text="Browse for Folder",
                  command=lambda: self.change_folder(folder_var, count_var), width=30).pack(pady=5)
        tk.Button(top, text="Cancel", command=top.destroy).pack(pady=5)
        self.root.wait_window(top)

    # ──────────────────────────────────────────────
    # NOZZLE COMPATIBILITY EDITOR
    # ──────────────────────────────────────────────
    def edit_compatibility(self):
        sel = self.source_listbox.curselection()
        if not sel:
            messagebox.showwarning("Warning",
                                   "Select one or more profiles in the left list first.")
            return

        num_selected = len(sel)
        top_title = "Change Nozzle Compatibility"

        top = tk.Toplevel(self.root)
        top.title(top_title)
        top.geometry("900x750")

        tk.Label(top, text="Select a printer to view/edit its nozzle compatibility",
                 font=("Segoe UI", 11, "bold")).pack(pady=(10, 2))

        profile_display = (self.source_listbox.get(sel[0])
                           if num_selected == 1
                           else f"{num_selected} profiles selected")
        tk.Label(top, text=profile_display,
                 font=("Segoe UI", 10, "italic"), fg="dark blue").pack(pady=(0, 10))

        printer_frame = tk.LabelFrame(top, text="Detected Printers", padx=10, pady=10)
        printer_frame.pack(side="left", fill="y", padx=10, pady=10)

        printers = self.detect_printers(self.source_dir.get())
        printer_list = tk.Listbox(printer_frame, height=20, width=40,
                                  font=("Consolas", 10))
        printer_list.pack(fill="both", expand=True)
        for p in printers:
            printer_list.insert(tk.END, p)

        nozzle_frame = tk.LabelFrame(top, text="Nozzles for selected printer",
                                     padx=10, pady=10)
        nozzle_frame.pack(side="right", fill="both", expand=True, padx=10, pady=10)

        common_nozzles      = ["0.2 nozzle", "0.4 nozzle", "0.6 nozzle", "0.8 nozzle"]
        less_common_nozzles = ["0.15 nozzle", "0.25 nozzle", "0.3 nozzle", "0.5 nozzle",
                               "1.0 nozzle", "1.2 nozzle", "1.4 nozzle", "1.75 nozzle"]

        nozzle_vars   = {}
        nozzle_labels = {}

        for nz in common_nozzles:
            var = tk.BooleanVar(value=False)
            nozzle_vars[nz] = var
            lbl = tk.Checkbutton(nozzle_frame, text=nz, variable=var,
                                 font=("Segoe UI", 10))
            lbl.pack(anchor="w", padx=20)
            nozzle_labels[nz] = lbl

        for nz in less_common_nozzles:
            var = tk.BooleanVar(value=False)
            nozzle_vars[nz] = var
            lbl = tk.Checkbutton(nozzle_frame, text=nz, variable=var,
                                 font=("Segoe UI", 10))
            lbl.pack(anchor="w", padx=20)
            lbl.pack_forget()
            nozzle_labels[nz] = lbl

        show_less_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            nozzle_frame, text="Show less common nozzles",
            variable=show_less_var,
            command=lambda: self.toggle_nozzle_visibility(
                nozzle_labels, less_common_nozzles, show_less_var.get())
        ).pack(pady=10)

        self.current_printer = None
        self.original_state  = {}

        def on_printer_select(event):
            selection = printer_list.curselection()
            if not selection:
                return
            printer = printer_list.get(selection[0])
            self.current_printer = printer
            current_nozzles = self.get_nozzles_for_printer(sel, printer)
            original = {}
            for nz in nozzle_vars:
                is_set = nz.lower() in current_nozzles
                nozzle_vars[nz].set(is_set)
                original[nz] = is_set
                nozzle_labels[nz].config(fg="black")
            self.original_state[printer] = original

        printer_list.bind("<<ListboxSelect>>", on_printer_select)

        def update_red(*_):
            if not self.current_printer:
                return
            orig = self.original_state.get(self.current_printer, {})
            for nz, var in nozzle_vars.items():
                nozzle_labels[nz].config(
                    fg="red" if var.get() != orig.get(nz, False) else "black")

        for var in nozzle_vars.values():
            var.trace("w", update_red)

        def save_changes():
            if not self.current_printer:
                messagebox.showwarning("No Printer", "Select a printer first.", parent=top)
                return
            selected_nozzles = [nz for nz, var in nozzle_vars.items() if var.get()]
            count = 0
            path  = self.source_dir.get()
            for i in sel:
                fname = self.source_listbox.get(i)
                fp    = os.path.join(path, fname)
                try:
                    with open(fp, "r+", encoding="utf-8") as f:
                        data    = json.load(f)
                        current = data.get("compatible_printers", [])
                        current = [c for c in current
                                   if not c.startswith(self.current_printer + " ")]
                        for nz in selected_nozzles:
                            current.append(f"{self.current_printer} {nz}")
                        data["compatible_printers"] = current
                        f.seek(0)
                        json.dump(data, f, indent=4)
                        f.truncate()
                    count += 1
                except Exception as e:
                    messagebox.showerror("Error", f"Failed on {fname}:\n{e}", parent=top)

            messagebox.showinfo(
                "Saved",
                f"Updated {count} profile(s) for printer '{self.current_printer}'.",
                parent=top)
            top.destroy()
            self.refresh_profiles()

        tk.Button(top, text="Save Changes", command=save_changes, width=30).pack(pady=20)

    def toggle_nozzle_visibility(self, labels, less, show):
        for nz in labels:
            if nz in less:
                if show:
                    labels[nz].pack(anchor="w", padx=20)
                else:
                    labels[nz].pack_forget()

    def get_nozzles_for_printer(self, sel, printer):
        path   = self.source_dir.get()
        nozzles = set()
        for i in sel:
            fname = self.source_listbox.get(i)
            fp    = os.path.join(path, fname)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for entry in data.get("compatible_printers", []):
                    if entry.startswith(printer + " "):
                        remaining = entry[len(printer):].strip()
                        match = re.search(r"(\d+\.\d+)\s*[Nn]ozzle",
                                          remaining, re.IGNORECASE)
                        if match:
                            nozzles.add(match.group(0).strip().lower())
            except Exception as e:
                print(f"Error reading {fname}: {e}")
        return nozzles

    def detect_printers(self, filament_dir):
        """Locate the machine folder relative to the given filament folder and
        return a sorted list of printer base-names found there.

        Search strategy (stops at first folder containing at least one .json):
          1. Sibling:  <filament_dir>/../machine
             Handles user/636669/filament and user/default/filament equally.
          2. Walk up 4 ancestor levels trying common sub-paths and scanning
             all user/<uid>/machine folders for unknown user IDs.
        """
        if not filament_dir:
            return ["No printers detected"]

        machine_dir = self._find_machine_dir(filament_dir)
        if not machine_dir:
            print(f"detect_printers: no machine folder found near {filament_dir}")
            return ["No printers detected"]

        print(f"detect_printers: using machine folder {machine_dir}")
        printers = set()
        for fname in os.listdir(machine_dir):
            if not fname.lower().endswith(".json"):
                continue
            try:
                with open(os.path.join(machine_dir, fname), "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                settings_id = data.get("printer_settings_id", "")
                if settings_id:
                    match = re.search(r"\s+(\d+\.\d+)\s+[Nn]ozzle", settings_id)
                    name  = settings_id[:match.start()].strip() if match else settings_id.strip()
                    name  = name.rstrip(" -").strip()
                    if name:
                        printers.add(name)
            except Exception as e:
                print(f"Error reading {fname}: {e}")
        return sorted(printers) or ["No printers detected"]

    def _find_machine_dir(self, filament_dir):
        """Return the first machine directory found near filament_dir, or None."""
        def has_json(path):
            try:
                return any(f.lower().endswith(".json") for f in os.listdir(path))
            except Exception:
                return False

        # Strategy 1: sibling — covers user/636669/filament and user/default/filament
        sibling = os.path.join(os.path.dirname(filament_dir), "machine")
        if os.path.isdir(sibling) and has_json(sibling):
            return sibling

        # Strategy 2: walk up the tree trying common patterns
        ancestor = os.path.dirname(filament_dir)
        for _ in range(4):
            ancestor = os.path.dirname(ancestor)
            if not ancestor or ancestor == os.path.dirname(ancestor):
                break

            for sub in (
                os.path.join(ancestor, "machine"),
                os.path.join(ancestor, "user", "default", "machine"),
            ):
                if os.path.isdir(sub) and has_json(sub):
                    return sub

            # scan all user/<uid>/machine for unknown user ID folders
            user_dir = os.path.join(ancestor, "user")
            if os.path.isdir(user_dir):
                try:
                    for uid in os.listdir(user_dir):
                        candidate = os.path.join(user_dir, uid, "machine")
                        if os.path.isdir(candidate) and has_json(candidate):
                            return candidate
                except Exception:
                    pass

        return None


    # ──────────────────────────────────────────────
    # EXPORT  (selected source profiles → ZIP)
    # ──────────────────────────────────────────────
    def export_profiles(self):
        sel = self.source_listbox.curselection()
        if not sel:
            messagebox.showwarning("Nothing selected",
                                   "Select one or more profiles in the left list to export.")
            return

        names = [self.source_listbox.get(i) for i in sel]
        src   = self.source_dir.get()

        # ── collect metadata from user ──
        top = tk.Toplevel(self.root)
        top.title("Export Profiles")
        top.geometry("460x320")
        top.transient(self.root)
        top.grab_set()
        top.resizable(False, False)

        tk.Label(top, text=f"Exporting {len(names)} profile(s)",
                 font=("Segoe UI", 11, "bold")).pack(pady=(15, 4))
        tk.Label(top, text="Add optional metadata so recipients know what this pack contains.",
                 font=("Segoe UI", 9), fg="gray").pack(pady=(0, 10))

        form = tk.Frame(top)
        form.pack(fill="x", padx=20)

        def labeled_entry(parent, label, row, default=""):
            tk.Label(parent, text=label, anchor="w",
                     font=("Segoe UI", 10)).grid(row=row, column=0, sticky="w", pady=4)
            var = tk.StringVar(value=default)
            tk.Entry(parent, textvariable=var, width=34,
                     font=("Segoe UI", 10)).grid(row=row, column=1, padx=(8, 0), sticky="ew")
            return var

        author_var = labeled_entry(form, "Author:",      0)
        notes_var  = labeled_entry(form, "Notes:",       1, default="e.g. PLA profiles for Bambu X1C")
        slicer_var = labeled_entry(form, "Slicer type:", 2, default=self.source_slicer.get())
        form.columnconfigure(1, weight=1)

        result = {"go": False}

        def do_export():
            result["go"] = True
            top.destroy()

        tk.Button(top, text="Choose Save Location & Export",
                  command=do_export, width=32,
                  font=("Segoe UI", 10)).pack(pady=18)
        tk.Button(top, text="Cancel", command=top.destroy).pack()
        self.root.wait_window(top)

        if not result["go"]:
            return

        # ── choose save path ──
        timestamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"filament_profiles_{timestamp}.zip"
        save_path = filedialog.asksaveasfilename(
            title="Save Profile ZIP",
            initialfile=default_name,
            defaultextension=".zip",
            filetypes=[("ZIP archive", "*.zip"), ("All files", "*.*")],
        )
        if not save_path:
            return

        # ── build ZIP ──
        manifest = {
            "exported_at":  datetime.now().isoformat(timespec="seconds"),
            "author":       author_var.get().strip(),
            "notes":        notes_var.get().strip(),
            "slicer_type":  slicer_var.get().strip(),
            "profile_count": len(names),
            "profiles":     names,
        }

        try:
            with zipfile.ZipFile(save_path, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("manifest.json", json.dumps(manifest, indent=4))
                for name in names:
                    zf.write(os.path.join(src, name), arcname=name)
            messagebox.showinfo(
                "Export Complete",
                f"Exported {len(names)} profile(s) to:\n{save_path}\n\n"
                "Share this ZIP file — recipients can import it with the\n"
                "'Import Profiles from ZIP' button.")
        except Exception as e:
            messagebox.showerror("Export Failed", f"Could not write ZIP:\n{e}")

    # ──────────────────────────────────────────────
    # IMPORT  (ZIP → target folder)
    # ──────────────────────────────────────────────
    def import_profiles(self):
        tgt = self.target_dir.get()
        if not tgt or not os.path.exists(tgt):
            messagebox.showerror("No Target Folder",
                                 "Set a valid target folder before importing.")
            return

        zip_path = filedialog.askopenfilename(
            title="Open Profile ZIP",
            filetypes=[("ZIP archive", "*.zip"), ("All files", "*.*")],
        )
        if not zip_path:
            return

        # ── validate and read ZIP ──
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                names_in_zip = zf.namelist()

                # read manifest if present
                manifest = {}
                if "manifest.json" in names_in_zip:
                    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))

                profile_names = [n for n in names_in_zip
                                 if n != "manifest.json" and n.lower().endswith(".json")]
        except zipfile.BadZipFile:
            messagebox.showerror("Invalid File", "The selected file is not a valid ZIP archive.")
            return
        except Exception as e:
            messagebox.showerror("Read Error", f"Could not read ZIP:\n{e}")
            return

        if not profile_names:
            messagebox.showwarning("Empty ZIP",
                                   "No .json profile files were found in this ZIP.")
            return

        # ── preview / selection dialog ──
        top = tk.Toplevel(self.root)
        top.title("Import Profiles")
        top.geometry("540x620")
        top.transient(self.root)
        top.grab_set()

        tk.Label(top, text="Import Profiles",
                 font=("Segoe UI", 12, "bold")).pack(pady=(14, 4))

        # manifest info panel
        info_frame = tk.LabelFrame(top, text="Pack Information", padx=10, pady=8)
        info_frame.pack(fill="x", padx=16, pady=(0, 8))

        def info_row(label, value):
            f = tk.Frame(info_frame)
            f.pack(fill="x", pady=1)
            tk.Label(f, text=f"{label}:", width=14, anchor="w",
                     font=("Segoe UI", 9, "bold")).pack(side="left")
            tk.Label(f, text=value or "—", anchor="w",
                     font=("Segoe UI", 9)).pack(side="left")

        info_row("Author",      manifest.get("author", ""))
        info_row("Slicer type", manifest.get("slicer_type", ""))
        info_row("Exported",    manifest.get("exported_at", ""))
        info_row("Notes",       manifest.get("notes", ""))

        # ── select all / none header ──
        header_frame = tk.Frame(top)
        header_frame.pack(fill="x", padx=16, pady=(4, 0))

        tk.Label(header_frame, text="Choose profiles to import:",
                 font=("Segoe UI", 10, "bold")).pack(side="left")

        select_all_var = tk.BooleanVar(value=True)

        def toggle_all():
            state = select_all_var.get()
            for var in check_vars:
                var.set(state)
            refresh_import_button()

        tk.Checkbutton(header_frame, text="Select all",
                       variable=select_all_var, command=toggle_all,
                       font=("Segoe UI", 9)).pack(side="right")

        # ── scrollable checklist ──
        list_outer = tk.Frame(top, bd=1, relief="sunken")
        list_outer.pack(fill="both", expand=True, padx=16, pady=(4, 4))

        canvas    = tk.Canvas(list_outer, highlightthickness=0)
        scrollbar = tk.Scrollbar(list_outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        check_frame = tk.Frame(canvas)
        canvas_window = canvas.create_window((0, 0), window=check_frame, anchor="nw")

        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)

        check_frame.bind("<Configure>", on_frame_configure)
        canvas.bind("<Configure>", on_canvas_configure)

        # mousewheel scrolling
        def on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", on_mousewheel)

        check_vars = []
        overwrite_count = 0

        result = {"go": False}

        # define button and refresh function BEFORE the checkbox loop
        import_btn = tk.Button(top, text=f"Import {len(profile_names)} Profile(s)",
                               width=30, font=("Segoe UI", 10))

        def refresh_import_button(*_):
            n = sum(v.get() for v in check_vars)
            import_btn.config(
                text=f"Import {n} Profile(s)" if n > 0 else "Nothing selected",
                state="normal" if n > 0 else "disabled")
            if n == len(check_vars):
                select_all_var.set(True)
            elif n == 0:
                select_all_var.set(False)

        # now build checkbox rows (refresh_import_button is defined above)
        for name in profile_names:
            var = tk.BooleanVar(value=True)
            check_vars.append(var)
            will_overwrite = os.path.exists(os.path.join(tgt, name))
            if will_overwrite:
                overwrite_count += 1
            label_text = f"{'⚠  ' if will_overwrite else '    '}{name}"
            color = "red" if will_overwrite else "black"
            cb = tk.Checkbutton(check_frame, text=label_text, variable=var,
                                font=("Consolas", 10), fg=color, anchor="w",
                                command=refresh_import_button)
            cb.pack(fill="x", padx=6, pady=1)

        if overwrite_count:
            tk.Label(top,
                     text=f"⚠  {overwrite_count} profile(s) in red already exist and will be overwritten.",
                     fg="red", font=("Segoe UI", 9), wraplength=500).pack(pady=(0, 2))

        tk.Label(top, text=f"Destination: {tgt}",
                 fg="gray", font=("Segoe UI", 9), wraplength=500).pack(pady=(0, 6))

        def do_import():
            result["go"] = True
            top.destroy()

        import_btn.config(command=do_import)
        import_btn.pack(pady=4)
        tk.Button(top, text="Cancel", command=top.destroy).pack(pady=2)

        refresh_import_button()   # set initial state

        self.root.wait_window(top)

        # unbind mousewheel after dialog closes
        canvas.unbind_all("<MouseWheel>")

        if not result["go"]:
            return

        selected_names = [name for name, var in zip(profile_names, check_vars) if var.get()]
        if not selected_names:
            return

        # ── extract selected profiles to target ──
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for name in selected_names:
                    zf.extract(name, tgt)
            messagebox.showinfo("Import Complete",
                                f"Imported {len(selected_names)} profile(s) into:\n{tgt}")
        except Exception as e:
            messagebox.showerror("Import Failed", f"Could not extract profiles:\n{e}")
            return

        self.refresh_profiles()


# ──────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app  = FilamentManager(root)
    root.mainloop()
