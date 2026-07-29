#!/usr/bin/env python3
"""
ftp_file_summary.py

Interactively measures the total size (all subfolders and files) of each
subfolder inside /htdocs/IDRC_Data on an FTP server.

It lists the subfolders in a numbered menu; you pick one (or several), it
measures them, then writes/updates two self-contained HTML reports:
  - a folder-size report (one sortable row per measured subfolder, with a total)
  - a searchable/sortable report of every file over 20 MB found so far

Results accumulate in a JSON store between runs, so you can measure one large
subfolder at a time across multiple sessions and the reports keep building up.

Credentials are read from config.json (see that file before running).
"""

import argparse
import json
import os
import sys
from datetime import datetime
from ftplib import FTP, FTP_TLS, error_perm

from report_templates import SIZE_REPORT_TEMPLATE, LARGE_FILES_TEMPLATE

CONFIG_FILE = "config.json"

# Parent folder whose immediate subfolders are each measured individually.
IDRC_DATA_PARENT = "/htdocs/IDRC_Data"

# Subfolders of IDRC_DATA_PARENT that should NOT be measured as a whole.
# Instead, each of their immediate sub-folders is measured individually.
EXPAND_TO_SUBFOLDERS = {"GiSTX_data"}

# Files at or above this size (bytes) are listed in a separate report.
LARGE_FILE_THRESHOLD = 20 * 1024 * 1024  # 20 MB


def load_config(path):
    if not os.path.exists(path):
        sys.exit(f"ERROR: config file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def connect(cfg):
    host = cfg["host"]
    port = cfg.get("port", 21)
    timeout = cfg.get("timeout", 60)

    if cfg.get("use_tls"):
        ftp = FTP_TLS(timeout=timeout)
    else:
        ftp = FTP(timeout=timeout)

    print(f"Connecting to {host}:{port} ...")
    ftp.connect(host, port)
    ftp.login(cfg["username"], cfg["password"])

    if isinstance(ftp, FTP_TLS):
        # Secure the data connection as well.
        ftp.prot_p()

    ftp.set_pasv(cfg.get("passive_mode", True))
    print("Connected and logged in.\n")
    return ftp


class FtpSession:
    """Holds the FTP connection plus the config so it can reconnect if the
    server drops the control channel (common during very large listings)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.ftp = connect(cfg)

    def reconnect(self):
        try:
            self.ftp.close()
        except Exception:
            pass
        print("  (reconnecting after dropped connection ...)")
        self.ftp = connect(self.cfg)

    def quit(self):
        try:
            self.ftp.quit()
        except Exception:
            try:
                self.ftp.close()
            except Exception:
                pass


def list_entries(ftp, path):
    """
    Return a list of (name, type, size) tuples for the given directory.
      type is 'dir' or 'file'.
      size is an int (bytes); may be None for dirs.
    Uses MLSD when available, otherwise falls back to parsing LIST output.
    """
    entries = []

    # Preferred: MLSD gives machine-readable facts.
    try:
        for name, facts in ftp.mlsd(path):
            if name in (".", ".."):
                continue
            ftype = facts.get("type", "")
            if ftype == "dir":
                entries.append((name, "dir", None))
            elif ftype == "file":
                size = int(facts.get("size", 0)) if facts.get("size") else None
                entries.append((name, "file", size))
            # ignore cdir/pdir and other types
        return entries
    except error_perm:
        # MLSD not supported -> fall back to LIST parsing.
        pass
    except Exception:
        pass

    lines = []
    ftp.dir(path, lines.append)
    for line in lines:
        parsed = _parse_list_line(line)
        if parsed:
            entries.append(parsed)
    return entries


def _parse_list_line(line):
    """
    Parse a standard Unix-style `LIST` line, e.g.:
      drwxr-xr-x   2 user group     4096 Jan 01 12:00 folder_name
      -rw-r--r--   1 user group  1048576 Jan 01 12:00 file.txt
    Returns (name, type, size) or None.
    """
    parts = line.split(None, 8)
    if len(parts) < 9:
        return None

    perms = parts[0]
    size_str = parts[4]
    name = parts[8]

    if name in (".", ".."):
        return None

    if perms.startswith("d"):
        return (name, "dir", None)
    if perms.startswith("l"):
        # Symlink: skip to avoid loops / double counting.
        return None

    try:
        size = int(size_str)
    except ValueError:
        size = None
    return (name, "file", size)


def get_size(ftp, path):
    """Get the size of a single file via the SIZE command (binary mode)."""
    try:
        ftp.voidcmd("TYPE I")  # SIZE requires binary mode on many servers
        return ftp.size(path)
    except Exception:
        return None


def folder_size(ftp, path, large_files=None):
    """
    Recursively compute the total size in bytes of everything under `path`.
    Returns (total_bytes, file_count).

    Any file at or above LARGE_FILE_THRESHOLD is appended to `large_files`
    (if provided) as a (path, size) tuple, in traversal order.
    """
    total = 0
    files = 0

    try:
        entries = list_entries(ftp, path)
    except error_perm as e:
        print(f"  ! Cannot access {path}: {e}")
        return (0, 0)

    for name, ftype, size in entries:
        child = f"{path.rstrip('/')}/{name}"
        if ftype == "dir":
            sub_total, sub_files = folder_size(ftp, child, large_files)
            total += sub_total
            files += sub_files
        else:  # file
            if size is None:
                size = get_size(ftp, child) or 0
            total += size
            files += 1
            if large_files is not None and size >= LARGE_FILE_THRESHOLD:
                large_files.append((child, size))

    return (total, files)


def fast_index(ftp, root):
    """
    Try to list the ENTIRE tree under `root` using a single `LIST -R` command,
    which avoids one round-trip per subdirectory.

    Returns (files, ok) where:
      files = list of (full_path, size_bytes) for every file under root
      ok    = True if the listing is trustworthy

    Returns (None, False) if the server does not support recursive listing,
    so the caller can fall back to the per-directory walk.
    """
    root = root.rstrip("/") or "/"

    # Immediate children: lets us validate that recursion actually worked.
    try:
        immediate = list_entries(ftp, root)
    except error_perm:
        return None, False

    subdirs = [n for n, t, _ in immediate if t == "dir"]

    # No subdirectories -> the single listing we already have is everything.
    if not subdirs:
        files = [(f"{root}/{n}", s if s is not None else 0)
                 for n, t, s in immediate if t == "file"]
        return files, True

    # One recursive listing for the whole tree.
    lines = []
    try:
        ftp.retrlines(f"LIST -R {root}", lines.append)
    except error_perm:
        return None, False

    files = []
    headers = set()
    current = root
    for raw in lines:
        line = raw.rstrip("\r\n")
        if not line.strip():
            continue
        # A directory header looks like "/path/to/dir:" (trailing colon).
        if line.endswith(":"):
            h = line[:-1].strip()
            if h in (".", root):
                current = root
            elif h.startswith("/"):
                current = h.rstrip("/")
            elif h.startswith("./"):
                current = f"{root}/{h[2:]}".rstrip("/")
            else:
                current = f"{root}/{h}".rstrip("/")
            headers.add(current)
            continue
        parsed = _parse_list_line(line)
        if parsed and parsed[1] == "file":
            name, _, size = parsed
            files.append((f"{current}/{name}", size if size is not None else 0))

    # If none of the known subdirs showed up as a header, the server ignored
    # "-R" (it just listed the root). Don't trust it -> fall back.
    expected = {f"{root}/{d}" for d in subdirs}
    if headers.isdisjoint(expected):
        return None, False

    return files, True


MAX_RECONNECT_ATTEMPTS = 3


def _slow_walk_with_retry(session, path, large_files):
    """Run the slow per-directory walk, reconnecting and retrying the whole
    folder from scratch if the connection drops mid-walk. folder_size() can't
    resume partway through, so on failure any large_files it already appended
    for this folder are rolled back before retrying."""
    for attempt in range(1, MAX_RECONNECT_ATTEMPTS + 1):
        mark = len(large_files)
        try:
            return folder_size(session.ftp, path, large_files)
        except (EOFError, OSError) as e:
            del large_files[mark:]
            if attempt == MAX_RECONNECT_ATTEMPTS:
                raise
            print(f"  ! connection dropped during slow walk ({e}); "
                  f"reconnecting and retrying {path} "
                  f"(attempt {attempt + 1}/{MAX_RECONNECT_ATTEMPTS})")
            session.reconnect()


def measure_folder(session, path, large_files, use_recursive=True):
    """Total size of everything under `path`. Returns (total_bytes, file_count).

    Tries the fast recursive listing first. If the control connection drops
    mid-listing (large tree), reconnects and retries with the slow per-directory
    walk so the run still completes.
    """
    if use_recursive:
        try:
            files, ok = fast_index(session.ftp, path)
        except (EOFError, OSError) as e:
            print(f"  ! connection dropped during recursive listing ({e}); "
                  f"reconnecting and using slow walk")
            session.reconnect()
            return _slow_walk_with_retry(session, path, large_files)
        if ok:
            total = 0
            for fpath, size in files:
                total += size
                if size >= LARGE_FILE_THRESHOLD:
                    large_files.append((fpath, size))
            return total, len(files)
    # Fallback: slow per-directory recursion (server doesn't support -R).
    return _slow_walk_with_retry(session, path, large_files)


def path_exists(ftp, path):
    """Check whether a directory path exists by attempting to list its parent."""
    try:
        list_entries(ftp, path)
        return True
    except error_perm:
        return False


def human_readable(num_bytes):
    if num_bytes is None:
        return "N/A"
    size = float(num_bytes)
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if abs(size) < 1024.0:
            return f"{size:,.2f} {unit}"
        size /= 1024.0
    return f"{size:,.2f} EB"


def escape_html(s):
    """Escape the handful of characters that matter in HTML text/attributes."""
    return (str(s).replace("&", "&amp;")
                  .replace("<", "&lt;")
                  .replace(">", "&gt;"))


def measure_subfolder(session, name, large_files, use_recursive=True):
    """Measure a single IDRC_Data subfolder. Returns (total_bytes, file_count)."""
    parent = IDRC_DATA_PARENT.rstrip("/")
    child = f"{parent}/{name}"
    print(f"\nMeasuring {child} ...")
    total, count = measure_folder(session, child, large_files, use_recursive)
    print(f"  -> {human_readable(total)} ({count:,} files)")
    return total, count


# ---------------------------------------------------------------------------
# Persistent results store
#
# Results accumulate across runs so you can measure one subfolder at a time.
# The store maps subfolder-path -> {bytes, files, large_files, measured_at}.
# Both HTML reports are regenerated from the store after every measurement.
# ---------------------------------------------------------------------------

def load_store(path):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            print(f"  ! Could not read {path}; starting a fresh store.")
    return {}


def save_store(path, store):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(store, f, indent=2)


def write_reports(store, report_file, large_files_report, host):
    """Regenerate both self-contained HTML reports from the accumulated store."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    measured = sorted(store.items())  # by path
    parent = IDRC_DATA_PARENT.rstrip("/")
    base_path = parent + "/"

    # --- Folder size report ---
    grand_total = sum(v["bytes"] for _, v in measured)
    grand_files = sum(v["files"] for _, v in measured)

    # Each row: [name, sizeStr, bytes, files, measured]. The page prepends
    # base_path to the name, so store just the subfolder name here.
    size_rows = []
    for path, v in measured:
        name = path[len(base_path):] if path.startswith(base_path) \
            else path.rsplit("/", 1)[-1]
        size_rows.append([name, human_readable(v["bytes"]), v["bytes"],
                          v["files"], v.get("measured_at", "")])

    size_html = (SIZE_REPORT_TEMPLATE
                 .replace("{{HOST}}", escape_html(host))
                 .replace("{{GENERATED}}", now)
                 .replace("{{GRAND_TOTAL_H}}", human_readable(grand_total))
                 .replace("{{GRAND_TOTAL_COMMAS}}", f"{grand_total:,}")
                 .replace("{{GRAND_TOTAL_NUM}}", str(grand_total))
                 .replace("{{SUBFOLDERS}}", f"{len(measured):,}")
                 .replace("{{TOTAL_FILES}}", f"{grand_files:,}")
                 .replace("{{PARENT}}", escape_html(IDRC_DATA_PARENT))
                 .replace("{{BASE_PATH}}", base_path)
                 .replace("{{DATA_JSON}}", json.dumps(size_rows, ensure_ascii=False)))

    with open(report_file, "w", encoding="utf-8") as f:
        f.write(size_html)

    # --- Large files report (aggregated across all measured subfolders) ---
    threshold_h = human_readable(LARGE_FILE_THRESHOLD)
    all_large = []
    for _, v in measured:
        all_large.extend(v.get("large_files", []))

    # Each row: [filename, folder, sizeStr, bytes].
    large_rows = []
    largest = 0
    for fpath, size in all_large:
        folder, _, filename = fpath.rpartition("/")
        large_rows.append([filename, folder, human_readable(size), size])
        if size > largest:
            largest = size

    large_html = (LARGE_FILES_TEMPLATE
                  .replace("{{HOST}}", escape_html(host))
                  .replace("{{GENERATED}}", now)
                  .replace("{{THRESHOLD_H}}", threshold_h)
                  .replace("{{FILES_FOUND}}", f"{len(all_large):,}")
                  .replace("{{SUBFOLDERS}}", f"{len(measured):,}")
                  .replace("{{PARENT}}", escape_html(IDRC_DATA_PARENT))
                  .replace("{{LARGEST_H}}", human_readable(largest) if all_large else "—")
                  .replace("{{ROWS_JSON}}", json.dumps(large_rows, ensure_ascii=False)))

    with open(large_files_report, "w", encoding="utf-8") as f:
        f.write(large_html)

    print(f"Reports updated: {report_file}, {large_files_report}")


def parse_selection(raw, count):
    """
    Parse a menu selection string into a list of 0-based indices.
      "all"      -> every subfolder
      "3"        -> [2]
      "1,3,5"    -> [0, 2, 4]
      "1-4"      -> [0, 1, 2, 3]
    Combinations like "1-3, 7" are allowed. Out-of-range entries are ignored.
    Returns [] if nothing valid was entered.
    """
    raw = raw.strip().lower()
    if raw == "all":
        return list(range(count))

    indices = []
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, _, b = part.partition("-")
            if a.isdigit() and b.isdigit():
                lo, hi = int(a), int(b)
                if lo > hi:
                    lo, hi = hi, lo
                for n in range(lo, hi + 1):
                    if 1 <= n <= count:
                        indices.append(n - 1)
        elif part.isdigit():
            n = int(part)
            if 1 <= n <= count:
                indices.append(n - 1)

    # De-duplicate while preserving order.
    seen = set()
    result = []
    for i in indices:
        if i not in seen:
            seen.add(i)
            result.append(i)
    return result


def display_menu(subfolders, store):
    parent = IDRC_DATA_PARENT.rstrip("/")
    print("\n" + "=" * 60)
    print(f"Subfolders of {IDRC_DATA_PARENT}:")
    print("=" * 60)
    width = len(str(len(subfolders)))
    for i, name in enumerate(subfolders, start=1):
        path = f"{parent}/{name}"
        if path in store:
            v = store[path]
            status = f"[done: {human_readable(v['bytes'])}, {v['files']:,} files]"
        else:
            status = ""
        print(f"  {str(i).rjust(width)}. {name}  {status}")
    print("-" * 60)
    print("Enter number(s) to measure (e.g. 3 | 1,4,7 | 2-6 | all),")
    print("or 'q' to quit.")


def measure_selected(session, subfolders, selected, store, cfg, report_file,
                      large_files_report, data_file, use_recursive):
    parent = IDRC_DATA_PARENT.rstrip("/")
    for idx in selected:
        name = subfolders[idx]
        child = f"{parent}/{name}"
        large_files = []
        try:
            total, count = measure_subfolder(session, name, large_files, use_recursive)
        except (EOFError, OSError) as e:
            print(f"  ! Giving up on {child} after repeated connection drops "
                  f"({e}); leaving its previous result (if any) untouched.")
            continue
        store[child] = {
            "bytes": total,
            "files": count,
            "large_files": large_files,
            "measured_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        # Persist after each subfolder so progress is never lost.
        save_store(data_file, store)
        write_reports(store, report_file, large_files_report, cfg["host"])


def parse_args():
    parser = argparse.ArgumentParser(
        description="Measure FTP subfolder sizes and build HTML reports.")
    parser.add_argument(
        "--select",
        metavar="SELECTION",
        help="Non-interactive mode: measure this selection immediately and "
             "exit instead of showing the menu (e.g. 'all', '3', '1,4,7', "
             "'2-6'). Use this for cron/launchd/unattended runs.")
    return parser.parse_args()


def main():
    args = parse_args()
    cfg = load_config(CONFIG_FILE)
    report_file = cfg.get("report_file", "ftp_size_report.html")
    large_files_report = cfg.get("large_files_report", "ftp_large_files_report.html")
    data_file = cfg.get("data_file", "ftp_results.json")
    use_recursive = cfg.get("use_recursive_list", True)

    store = load_store(data_file)

    session = FtpSession(cfg)
    try:
        if not path_exists(session.ftp, IDRC_DATA_PARENT):
            print(f"ERROR: {IDRC_DATA_PARENT} does not exist or is inaccessible.")
            return

        parent = IDRC_DATA_PARENT.rstrip("/")
        raw_subfolders = sorted(
            name for name, ftype, _ in list_entries(session.ftp, parent)
            if ftype == "dir"
        )

        # For any folder in EXPAND_TO_SUBFOLDERS, substitute it with its own
        # immediate sub-folders so each is measured and reported individually.
        subfolders = []
        for name in raw_subfolders:
            if name in EXPAND_TO_SUBFOLDERS:
                child_path = f"{parent}/{name}"
                try:
                    sub_entries = list_entries(session.ftp, child_path)
                    sub_dirs = sorted(e[0] for e in sub_entries if e[1] == "dir")
                    for sub in sub_dirs:
                        subfolders.append(f"{name}/{sub}")
                except error_perm:
                    print(f"  ! Could not list {child_path}; treating as a single folder.")
                    subfolders.append(name)
            else:
                subfolders.append(name)

        print(f"\nFound {len(subfolders)} subfolders under {IDRC_DATA_PARENT}.")

        if args.select:
            selected = parse_selection(args.select, len(subfolders))
            if not selected:
                sys.exit(f"ERROR: --select '{args.select}' matched no subfolders.")
            measure_selected(session, subfolders, selected, store, cfg,
                              report_file, large_files_report, data_file,
                              use_recursive)
        else:
            while True:
                display_menu(subfolders, store)
                choice = input("> ").strip().lower()
                if choice in ("q", "quit", "exit"):
                    break
                if not choice:
                    continue

                selected = parse_selection(choice, len(subfolders))
                if not selected:
                    print("  ! No valid selection. Try again.")
                    continue

                measure_selected(session, subfolders, selected, store, cfg,
                                  report_file, large_files_report, data_file,
                                  use_recursive)
    finally:
        session.quit()

    print("\nDone.")


if __name__ == "__main__":
    main()
