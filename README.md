# ftp_file_summary

Interactively measures the total size (all subfolders and files) of each
subfolder inside `/htdocs/IDRC_Data` on an FTP server, and builds two
self-contained HTML reports:

- a **folder-size report** — one sortable row per measured subfolder, with a
  grand total
- a **large-files report** — every file over 20 MB found so far, searchable
  and sortable

Results are saved to a JSON file between runs, so you can measure one large
subfolder at a time across multiple sessions and the reports keep building up.

## Requirements

- Python 3 (no third-party packages needed — only the standard library)

## Setup

1. Copy the example config and fill in your FTP credentials:

   ```bash
   cp config.example.json config.json
   ```

2. Edit `config.json`:

   | Key                   | Description                                                            |
   |-----------------------|-------------------------------------------------------------------------|
   | `host`                | FTP server hostname                                                    |
   | `port`                | FTP port (default `21`)                                                |
   | `username`            | FTP username                                                            |
   | `password`            | FTP password                                                            |
   | `use_tls`             | `true` to use FTPS (`FTP_TLS`), `false` for plain FTP                   |
   | `timeout`             | Connection timeout in seconds                                          |
   | `passive_mode`        | `true` for passive mode (usually required behind NAT/firewalls)        |
   | `use_recursive_list`  | `true` to try the fast `LIST -R` listing before falling back per-folder |
   | `report_file`         | Output path for the folder-size HTML report                            |
   | `large_files_report`  | Output path for the large-files HTML report                            |
   | `data_file`           | Output path for the JSON results store                                 |

   `config.json` is git-ignored, so your credentials won't be committed.

## Running it

```bash
python3 ftp_file_summary.py
```

The script connects, lists the subfolders under `/htdocs/IDRC_Data`, and
shows a numbered menu (folders already measured show their last result
inline). At the `>` prompt, enter which folders to measure:

- `3` — a single folder
- `1,4,7` — several folders
- `2-6` — a range
- `all` — every folder
- `q` — quit

**Note:** this prompt requires an interactive terminal. Running the script
with input piped in or redirected (e.g. in a non-interactive script or CI
job) will fail with `EOFError: EOF when reading a line` as soon as it reaches
the prompt.

After each folder is measured, the JSON store and both HTML reports are
updated immediately, so progress is never lost even if you stop partway
through or the connection drops (the script automatically reconnects and
retries with a slower per-directory walk if the connection drops mid-listing).

Open `report_file` and `large_files_report` (as configured in `config.json`)
in a browser to view the results.
