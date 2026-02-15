import os
import json
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import difflib
from datetime import datetime

class FilamentManager:
    def __init__(self, root):
        self.root = root
        self.root.title("Filament Profile Manager - Orca-Style Slicer Sync")
        self.root.geometry("1150x800")

        self.source_dir = tk.StringVar()
        self.target_dir = tk.StringVar()
        self.source_slicer = tk.StringVar(value="Not set")
        self.target_slicer = tk.StringVar(value="Not set")
        self.printer_model = "Elegoo Centauri Carbon"
        self.config_file = 'filament_manager_config.json'

        self.source_status = tk.StringVar(value="Not set")
        self.target_status = tk.StringVar(value="Not set")

        self.slicer_types = {
            "Orca Slicer (official)": "OrcaSlicer",
            "Elegoo Slicer": "ElegooSlicer",
            "Bambu Studio (or similar fork)": "BambuStudio",
            "Creality (branded Orca variant)": "CrealityPrint",
            "Snapmaker Orca": "SnapmakerOrca",
            "Flashforge Orca variant": "Orca-Flashforge",
            "Custom / Other": ""
        }

        self.load_or_prompt_config()
        self.create_widgets()
        self.update_sync_button_label()

    def load_or_prompt_config(self):
        loaded = False
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    self.source_dir.set(config.get('source_dir', ''))
                    self.target_dir.set(config.get('target_dir', ''))
                    self.source_slicer.set(config.get('source_slicer', 'Not set'))
                    self.target_slicer.set(config.get('target_slicer', 'Not set'))
                    if self.source_dir.get() and self.target_dir.get() and \
                       os.path.exists(self.source_dir.get()) and os.path.exists(self.target_dir.get()):
                        loaded = True
            except:
                pass

        if not loaded:
            self.setup_both_slicers()
        else:
            # Only refresh if loaded from config (existing users)
            self.refresh_profiles()

        self.update_status_labels()

    def setup_both_slicers(self):
        top = tk.Toplevel(self.root)
        top.title("Initial Setup")
        top.geometry("700x500")
        top.transient(self.root)
        top.grab_set()

        tk.Label(top, text="First-time setup: Configure your two slicer profile directories.\n\n"
                           "These are typically the 'filament' folders under each slicer's user data path "
                           "(e.g., %APPDATA%\\SlicerName\\user\\default\\filament on Windows).\n\n"
                           "Select slicer types below. Custom filament profiles will be auto-detected and counted.\n"
                           "Change the folder if needed. Press Continue when both are correct.",
                 wraplength=650, justify="left", font=("Arial", 11)).pack(pady=15)

        frame = tk.Frame(top)
        frame.pack(fill="both", expand=True, padx=20, pady=10)

        # Left slicer
        left_frame = tk.LabelFrame(frame, text="Left Slicer", padx=10, pady=10)
        left_frame.pack(side="left", fill="both", expand=True, padx=10)

        left_type = tk.StringVar(value=list(self.slicer_types.keys())[0])
        ttk.Combobox(left_frame, textvariable=left_type, values=list(self.slicer_types.keys()), state="readonly").pack(fill="x", pady=5)

        left_folder = tk.StringVar()
        tk.Entry(left_frame, textvariable=left_folder, width=50).pack(fill="x", pady=5)

        left_count = tk.StringVar(value="Checking...")
        tk.Label(left_frame, textvariable=left_count).pack(anchor="w")

        tk.Button(left_frame, text="Change Folder", command=lambda: self.change_folder(left_folder, left_count)).pack(pady=5)

        # Right slicer
        right_frame = tk.LabelFrame(frame, text="Right Slicer", padx=10, pady=10)
        right_frame.pack(side="right", fill="both", expand=True, padx=10)

        right_type = tk.StringVar(value=list(self.slicer_types.keys())[0])
        ttk.Combobox(right_frame, textvariable=right_type, values=list(self.slicer_types.keys()), state="readonly").pack(fill="x", pady=5)

        right_folder = tk.StringVar()
        tk.Entry(right_frame, textvariable=right_folder, width=50).pack(fill="x", pady=5)

        right_count = tk.StringVar(value="Checking...")
        tk.Label(right_frame, textvariable=right_count).pack(anchor="w")

        tk.Button(right_frame, text="Change Folder", command=lambda: self.change_folder(right_folder, right_count)).pack(pady=5)

        def detect_folders():
            left_appdata = self.slicer_types.get(left_type.get(), "")
            left_path = os.path.expandvars(f"%APPDATA%\\{left_appdata}\\user\\default\\filament") if left_appdata else ""
            if os.path.exists(left_path):
                left_folder.set(left_path)
                count = self.count_json_files(left_path)
                left_count.set(f"Found {count} filament profile(s)")
                if count == 0:
                    messagebox.showwarning("No Profiles", "No custom filament profiles found in auto-detected folder for left slicer.")
            else:
                left_count.set("Not found - please choose")

            right_appdata = self.slicer_types.get(right_type.get(), "")
            right_path = os.path.expandvars(f"%APPDATA%\\{right_appdata}\\user\\default\\filament") if right_appdata else ""
            if os.path.exists(right_path):
                right_folder.set(right_path)
                count = self.count_json_files(right_path)
                right_count.set(f"Found {count} filament profile(s)")
                if count == 0:
                    messagebox.showwarning("No Profiles", "No custom filament profiles found in auto-detected folder for right slicer.")
            else:
                right_count.set("Not found - please choose")

        left_type.trace('w', lambda *args: detect_folders())
        right_type.trace('w', lambda *args: detect_folders())
        detect_folders()

        def continue_setup():
            if not left_folder.get() or not right_folder.get():
                messagebox.showerror("Incomplete", "Both folders must be set.")
                return

            left_count_val = self.count_json_files(left_folder.get())
            right_count_val = self.count_json_files(right_folder.get())

            if left_count_val == 0 or right_count_val == 0:
                msg = f"Left has {left_count_val} filament profile(s)\nRight has {right_count_val} filament profile(s)\n\nContinue anyway?"
                if not messagebox.askyesno("Low Profiles", msg):
                    return

            self.source_dir.set(left_folder.get())
            self.source_slicer.set(left_type.get())
            self.target_dir.set(right_folder.get())
            self.target_slicer.set(right_type.get())

            self.save_config()
            self.update_status_labels()
            self.update_sync_button_label()
            self.refresh_profiles()  # NOW safe to call — directories are set
            top.destroy()

        tk.Button(top, text="Continue to Main Screen", command=continue_setup, width=30).pack(pady=20)

    def change_folder(self, folder_var, count_var):
        dir_path = filedialog.askdirectory(
            title="Select Filament Folder",
            initialdir=folder_var.get() or os.path.expandvars("%APPDATA%"),
            mustexist=True
        )
        if dir_path:
            count = self.count_json_files(dir_path)
            folder_var.set(dir_path)
            count_var.set(f"Found {count} filament profile(s)")
            if count == 0:
                messagebox.showwarning("No Profiles", "No filament profiles found in this folder.")

    def count_json_files(self, folder):
        if not os.path.exists(folder):
            return 0
        return sum(1 for f in os.listdir(folder) if f.lower().endswith('.json'))

    def save_config(self):
        config = {
            'source_dir': self.source_dir.get(),
            'target_dir': self.target_dir.get(),
            'source_slicer': self.source_slicer.get(),
            'target_slicer': self.target_slicer.get()
        }
        with open(self.config_file, 'w') as f:
            json.dump(config, f, indent=4)

    def update_status_labels(self):
        s = self.source_slicer.get()
        t = self.target_slicer.get()
        self.source_status.set(s)
        self.target_status.set(t)

    def update_sync_button_label(self):
        s = self.source_slicer.get()
        t = self.target_slicer.get()
        if hasattr(self, 'sync_button'):
            self.sync_button.config(text=f"Sync {s} → {t}")

    def create_widgets(self):
        tk.Label(self.root, textvariable=self.source_status, font=("Segoe UI", 12, "bold"), fg="blue").grid(row=0, column=0, columnspan=2, padx=15, pady=(15,2), sticky="w")
        tk.Entry(self.root, textvariable=self.source_dir, width=65).grid(row=1, column=0, padx=15, pady=3)
        tk.Button(self.root, text="Change", command=lambda: self.setup_directory("source")).grid(row=1, column=1, padx=8, pady=3)

        self.source_select_all_var = tk.BooleanVar(value=False)
        tk.Checkbutton(self.root, text="Select All", variable=self.source_select_all_var,
                       command=self.toggle_select_all_source).grid(row=2, column=0, columnspan=2, sticky="w", padx=15)

        tk.Label(self.root, text="Red = content differs from the other slicer", fg="red", font=("Segoe UI", 9)).grid(row=3, column=0, columnspan=2, sticky="w", padx=15)

        tk.Label(self.root, textvariable=self.target_status, font=("Segoe UI", 12, "bold"), fg="blue").grid(row=0, column=2, columnspan=2, padx=15, pady=(15,2), sticky="w")
        tk.Entry(self.root, textvariable=self.target_dir, width=65).grid(row=1, column=2, padx=15, pady=3)
        tk.Button(self.root, text="Change", command=lambda: self.setup_directory("target")).grid(row=1, column=3, padx=8, pady=3)

        self.target_select_all_var = tk.BooleanVar(value=False)
        tk.Checkbutton(self.root, text="Select All", variable=self.target_select_all_var,
                       command=self.toggle_select_all_target).grid(row=2, column=2, columnspan=2, sticky="w", padx=15)

        tk.Label(self.root, text="Red = content differs from the other slicer", fg="red", font=("Segoe UI", 9)).grid(row=3, column=2, columnspan=2, sticky="w", padx=15)

        self.source_listbox = tk.Listbox(self.root, selectmode=tk.MULTIPLE, width=70, height=24, font=("Consolas", 10))
        self.source_listbox.grid(row=4, column=0, columnspan=2, padx=15, pady=(5,5), sticky="nsew")

        self.target_listbox = tk.Listbox(self.root, selectmode=tk.MULTIPLE, width=70, height=24, font=("Consolas", 10))
        self.target_listbox.grid(row=4, column=2, columnspan=2, padx=15, pady=(5,5), sticky="nsew")

        tk.Button(self.root, text="↔ Swap Slicers", command=self.swap_dirs, width=25, font=("Segoe UI", 10)).grid(row=5, column=0, columnspan=4, pady=15, sticky="ew")

        btn_frame = tk.Frame(self.root)
        btn_frame.grid(row=6, column=0, columnspan=2, pady=20, sticky="ew")

        self.sync_button = tk.Button(btn_frame, text="Sync ... → ...", command=self.sync_profiles, width=40, font=("Segoe UI", 10))
        self.sync_button.pack(pady=8)
        self.update_sync_button_label()

        tk.Button(btn_frame, text="Show Selected Profile Variations", command=self.show_differences, width=40, font=("Segoe UI", 10)).pack(pady=8)
        tk.Button(btn_frame, text="Edit Nozzle Compatibility", command=self.add_nozzle_compatibility, width=40, font=("Segoe UI", 10)).pack(pady=8)
        tk.Button(btn_frame, text="Backup Both Profiles Folders", command=self.backup_both, width=40, font=("Segoe UI", 10)).pack(pady=8)

        self.root.columnconfigure(0, weight=1)
        self.root.columnconfigure(2, weight=1)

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

    def swap_dirs(self):
        sd, td = self.source_dir.get(), self.target_dir.get()
        ss, ts = self.source_slicer.get(), self.target_slicer.get()
        self.source_dir.set(td)
        self.target_dir.set(sd)
        self.source_slicer.set(ts)
        self.target_slicer.set(ss)
        self.save_config()
        self.update_status_labels()
        self.update_sync_button_label()
        self.refresh_profiles()

    def refresh_profiles(self):
        sd = self.source_dir.get()
        td = self.target_dir.get()

        if not sd or not td or not os.path.exists(sd) or not os.path.exists(td):
            # Only show error after setup is complete
            messagebox.showerror("Error", "One or both directories missing.")
            return

        self.source_listbox.delete(0, tk.END)
        self.target_listbox.delete(0, tk.END)

        sf = {f for f in os.listdir(sd) if f.endswith('.json')}
        tf = {f for f in os.listdir(td) if f.endswith('.json')}

        for f in sorted(sf):
            self.source_listbox.insert(tk.END, f)
            if f in tf and self.is_content_different(f, sd, td):
                self.source_listbox.itemconfig(tk.END, {'fg': 'red'})

        for f in sorted(tf):
            self.target_listbox.insert(tk.END, f)
            if f in sf and self.is_content_different(f, td, sd):
                self.target_listbox.itemconfig(tk.END, {'fg': 'red'})

        self.source_select_all_var.set(False)
        self.target_select_all_var.set(False)

    def is_content_different(self, fname, d1, d2):
        try:
            with open(os.path.join(d1, fname), 'r', encoding='utf-8') as f1, \
                 open(os.path.join(d2, fname), 'r', encoding='utf-8') as f2:
                return f1.read() != f2.read()
        except:
            return True

    def sync_profiles(self):
        sel = self.source_listbox.curselection()
        if not sel:
            messagebox.showwarning("Warning", "No profiles selected in left list.")
            return

        sd = self.source_dir.get()
        td = self.target_dir.get()
        count = 0
        for i in sel:
            f = self.source_listbox.get(i)
            shutil.copy2(os.path.join(sd, f), os.path.join(td, f))
            count += 1

        messagebox.showinfo("Sync Complete", f"Copied {count} profile(s) from {self.source_slicer.get()} to {self.target_slicer.get()}.")
        self.refresh_profiles()

    def show_differences(self):
        ssel = self.source_listbox.curselection()
        tsel = self.target_listbox.curselection()

        if len(ssel) + len(tsel) != 1:
            messagebox.showwarning("Selection", "Select exactly one profile.")
            return

        if ssel:
            profile = self.source_listbox.get(ssel[0])
            path_l = os.path.join(self.source_dir.get(), profile)
            path_r = os.path.join(self.target_dir.get(), profile)
            label_l = self.source_slicer.get()
            label_r = self.target_slicer.get()
        else:
            profile = self.target_listbox.get(tsel[0])
            path_l = os.path.join(self.target_dir.get(), profile)
            path_r = os.path.join(self.source_dir.get(), profile)
            label_l = self.target_slicer.get()
            label_r = self.source_slicer.get()

        top = tk.Toplevel(self.root)
        top.title(f"Compare: {profile}")
        top.geometry("1250x800")

        tk.Label(top, text=f"Profile: {profile}", font=("Segoe UI", 14, "bold")).pack(pady=15)

        frame = tk.Frame(top)
        frame.pack(fill="both", expand=True, padx=20, pady=10)

        left_frame = tk.Frame(frame)
        left_frame.pack(side="left", fill="both", expand=True, padx=(0,12))
        tk.Label(left_frame, text=label_l, font=("Segoe UI", 12, "bold"), bg="#e3f2fd", anchor="center").pack(fill="x")
        left_text = ScrolledText(left_frame, width=85, height=45, font=("Consolas", 10), bg="#f5faff", wrap="none")
        left_text.pack(fill="both", expand=True)

        right_frame = tk.Frame(frame)
        right_frame.pack(side="left", fill="both", expand=True)
        tk.Label(right_frame, text=label_r, font=("Segoe UI", 12, "bold"), bg="#ffebee", anchor="center").pack(fill="x")
        right_text = ScrolledText(right_frame, width=85, height=45, font=("Consolas", 10), bg="#fff5f5", wrap="none")
        right_text.pack(fill="both", expand=True)

        try:
            lines_l = open(path_l, encoding='utf-8').readlines() if os.path.exists(path_l) else ["FILE MISSING IN THIS SLICER\n"]
            lines_r = open(path_r, encoding='utf-8').readlines() if os.path.exists(path_r) else ["FILE MISSING IN THIS SLICER\n"]

            differ = difflib.Differ()
            diff = list(differ.compare(lines_l, lines_r))

            for line in diff:
                if line.startswith('  '):
                    t = line[2:]
                    left_text.insert(tk.END, t)
                    right_text.insert(tk.END, t)
                elif line.startswith('- '):
                    left_text.insert(tk.END, line[2:], 'removed')
                    right_text.insert(tk.END, '\n', 'empty')
                elif line.startswith('+ '):
                    left_text.insert(tk.END, '\n', 'empty')
                    right_text.insert(tk.END, line[2:], 'added')

            left_text.tag_config('removed', background="#ffdddd", foreground="#880000")
            right_text.tag_config('added',   background="#ddffdd", foreground="#006600")
            left_text.tag_config('empty', background="#f0f0f0")
            right_text.tag_config('empty', background="#f0f0f0")

        except Exception as e:
            msg = f"Error reading files:\n{str(e)}"
            left_text.insert(tk.END, msg)
            right_text.insert(tk.END, msg)

        tk.Button(top, text="Close", command=top.destroy, width=15).pack(pady=20)

    def add_nozzle_compatibility(self):
        sel = self.source_listbox.curselection()
        if not sel:
            messagebox.showwarning("Warning", "Select one or more profiles in the left list first.")
            return

        common_nozzles = ["0.2 nozzle", "0.4 nozzle", "0.6 nozzle", "0.8 nozzle"]
        less_common = [
            "0.15 nozzle", "0.25 nozzle", "0.3 nozzle", "0.5 nozzle",
            "1.0 nozzle", "1.2 nozzle", "1.4 nozzle", "1.75 nozzle"
        ]

        top = tk.Toplevel(self.root)
        top.title("Edit Nozzle Compatibility")
        top.geometry("420x550")

        tk.Label(top, text="Edit nozzle compatibility for selected profiles:", wraplength=380, font=("Segoe UI", 11)).pack(pady=12)

        show_less_var = tk.BooleanVar(value=False)

        check_vars = {}
        for nz in common_nozzles:
            var = tk.BooleanVar(value=False)
            check_vars[nz] = var
            tk.Checkbutton(top, text=f"{self.printer_model} {nz}", variable=var).pack(anchor="w", padx=50)

        less_frame = tk.Frame(top)
        less_frame.pack(fill="x", pady=5)

        less_checks = {}
        for nz in less_common:
            var = tk.BooleanVar(value=False)
            less_checks[nz] = var
            chk = tk.Checkbutton(less_frame, text=f"{self.printer_model} {nz}", variable=var)
            chk.pack(anchor="w", padx=50)
            chk.pack_forget()

        def toggle_less():
            if show_less_var.get():
                for chk in less_frame.winfo_children():
                    chk.pack(anchor="w", padx=50)
            else:
                for chk in less_frame.winfo_children():
                    chk.pack_forget()
            top.update_idletasks()

        tk.Checkbutton(top, text="Show less common nozzles", variable=show_less_var, command=toggle_less).pack(pady=10)

        path = self.source_dir.get()

        existing_nozzles = set()
        for i in sel:
            fname = self.source_listbox.get(i)
            fp = os.path.join(path, fname)
            try:
                with open(fp, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    comp = data.get('compatible_printers', [])
                    for entry in comp:
                        if entry.startswith(self.printer_model + " "):
                            nozzle = entry[len(self.printer_model) + 1:]
                            existing_nozzles.add(nozzle)
            except:
                pass

        for nz in common_nozzles:
            if nz in existing_nozzles:
                check_vars[nz].set(True)
        for nz in less_common:
            if nz in existing_nozzles:
                less_checks[nz].set(True)

        def apply():
            selected_common = [f"{self.printer_model} {nz}" for nz, v in check_vars.items() if v.get()]
            selected_less = [f"{self.printer_model} {nz}" for nz, v in less_checks.items() if v.get()]
            selected = selected_common + selected_less

            count = 0
            for i in sel:
                fname = self.source_listbox.get(i)
                fp = os.path.join(path, fname)
                try:
                    with open(fp, 'r+', encoding='utf-8') as f:
                        data = json.load(f)
                        current = data.get('compatible_printers', [])
                        kept = [c for c in current if not c.startswith(self.printer_model + " ")]
                        data['compatible_printers'] = kept + selected
                        f.seek(0)
                        json.dump(data, f, indent=4)
                        f.truncate()
                    count += 1
                except Exception as e:
                    messagebox.showerror("Error", f"Failed on {fname}:\n{e}", parent=top)

            messagebox.showinfo("Done", f"Updated {count} profile(s).")
            top.destroy()
            self.refresh_profiles()

        tk.Button(top, text="Apply Changes", command=apply, width=35).pack(pady=25)
        tk.Button(top, text="Cancel", command=top.destroy).pack()

    def backup_both(self):
        broot = filedialog.askdirectory(title="Select Backup Parent Folder", parent=self.root)
        if not broot:
            return

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        sd = self.source_dir.get()
        td = self.target_dir.get()

        count_total = 0

        for slicer_name, path in [(self.source_slicer.get(), sd), (self.target_slicer.get(), td)]:
            if not path or not os.path.exists(path):
                continue
            backup_sub = os.path.join(broot, f"Backup_{timestamp}_{slicer_name.replace(' ', '_')}")
            os.makedirs(backup_sub, exist_ok=True)
            count = 0
            for f in os.listdir(path):
                if f.lower().endswith('.json'):
                    shutil.copy2(os.path.join(path, f), backup_sub)
                    count += 1
            count_total += count
            messagebox.showinfo("Backup Info", f"Backed up {count} files from {slicer_name}\nto {backup_sub}")

        messagebox.showinfo("Backup Complete", f"Total profiles backed up: {count_total}")

if __name__ == "__main__":
    root = tk.Tk()
    app = FilamentManager(root)
    root.mainloop()