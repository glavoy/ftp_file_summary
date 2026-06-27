"""
HTML templates for the FTP reports.

Each template is a plain string containing {{PLACEHOLDER}} tokens that
ftp_file_summary.write_reports() fills in with str.replace(). They are kept as
plain strings (not f-strings or .format() templates) so the literal braces in
the embedded CSS/JS are left untouched.
"""

SIZE_REPORT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FTP Folder Size Report</title>
<style>
  :root {
    --bg: #0f1419;
    --panel: #161c24;
    --border: #232b36;
    --text: #e6edf3;
    --muted: #8b97a5;
    --accent: #4fa3ff;
    --accent-dim: rgba(79,163,255,0.12);
    --warn: #ff8a65;
    --row-alt: #131820;
    --mono: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 40px 20px 60px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    display: flex;
    justify-content: center;
  }
  .wrap { width: 100%; max-width: 980px; }
  h1 {
    font-size: 1.6rem;
    margin: 0 0 6px;
    font-weight: 650;
    letter-spacing: -0.01em;
  }
  .subtitle { color: var(--muted); margin-bottom: 28px; font-size: 0.95rem; }

  .summary {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    margin-bottom: 30px;
  }
  .stat {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px 18px;
  }
  .stat .label {
    color: var(--muted);
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 6px;
  }
  .stat .value {
    font-size: 1.3rem;
    font-weight: 650;
    font-family: var(--mono);
  }
  .stat .value.accent { color: var(--accent); }

  .panel {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
  }
  .panel-header {
    padding: 16px 20px;
    border-bottom: 1px solid var(--border);
    font-size: 0.85rem;
    color: var(--muted);
    font-family: var(--mono);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }

  table { width: 100%; border-collapse: collapse; font-size: 0.92rem; }
  thead th {
    text-align: left;
    padding: 12px 16px;
    color: var(--muted);
    font-weight: 600;
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    border-bottom: 1px solid var(--border);
    cursor: pointer;
    user-select: none;
    white-space: nowrap;
  }
  thead th:hover { color: var(--text); }
  thead th.sorted { color: var(--accent); }
  thead th .arrow { display: inline-block; width: 12px; opacity: 0.6; }

  tbody tr { border-bottom: 1px solid var(--border); transition: background 0.12s; }
  tbody tr:nth-child(even) { background: var(--row-alt); }
  tbody tr:hover { background: var(--accent-dim); }
  tbody td { padding: 11px 16px; vertical-align: middle; }

  .folder-cell { font-family: var(--mono); font-size: 0.86rem; color: var(--text); }
  .folder-path { color: var(--muted); }
  .folder-name { color: var(--text); font-weight: 600; }

  td.num, th.num { text-align: right; font-family: var(--mono); white-space: nowrap; }
  .size-bytes { color: var(--muted); font-size: 0.82rem; }

  .bar-cell { width: 160px; }
  .bar-track {
    height: 7px;
    background: #1d2530;
    border-radius: 4px;
    overflow: hidden;
  }
  .bar-fill {
    height: 100%;
    border-radius: 4px;
    background: linear-gradient(90deg, #4fa3ff, #7fd4ff);
  }
  .bar-fill.empty { background: #2a323d; }

  tfoot td {
    padding: 14px 16px;
    font-weight: 700;
    font-family: var(--mono);
    border-top: 2px solid var(--border);
    background: #11161d;
  }
  tfoot td.num { color: var(--accent); }

  .footer-note {
    margin-top: 22px;
    color: var(--muted);
    font-size: 0.8rem;
    text-align: center;
  }

  @media (max-width: 720px) {
    .summary { grid-template-columns: repeat(2, 1fr); }
    .bar-cell { display: none; }
  }
</style>
</head>
<body>
<div class="wrap">

  <h1>FTP Folder Size Report</h1>
  <div class="subtitle">Server: <strong>{{HOST}}</strong> &middot; Generated {{GENERATED}}</div>

  <div class="summary">
    <div class="stat">
      <div class="label">Grand Total</div>
      <div class="value accent">{{GRAND_TOTAL_H}}</div>
    </div>
    <div class="stat">
      <div class="label">Total Bytes</div>
      <div class="value">{{GRAND_TOTAL_COMMAS}}</div>
    </div>
    <div class="stat">
      <div class="label">Subfolders</div>
      <div class="value">{{SUBFOLDERS}}</div>
    </div>
    <div class="stat">
      <div class="label">Total Files</div>
      <div class="value">{{TOTAL_FILES}}</div>
    </div>
  </div>

  <div class="panel">
    <div class="panel-header">
      <span>{{PARENT}} &mdash; subfolder breakdown</span>
      <span>click a column header to sort</span>
    </div>
    <table id="report-table">
      <thead>
        <tr>
          <th data-key="folder" data-type="string">Folder <span class="arrow"></span></th>
          <th class="num" data-key="bytes" data-type="number">Size <span class="arrow"></span></th>
          <th class="num" data-key="files" data-type="number">Files <span class="arrow"></span></th>
          <th data-key="measured" data-type="string">Measured <span class="arrow"></span></th>
          <th class="bar-cell">Share</th>
        </tr>
      </thead>
      <tbody id="report-body">
        <!-- rows injected by script -->
      </tbody>
      <tfoot>
        <tr>
          <td>Total</td>
          <td class="num">{{GRAND_TOTAL_H}}</td>
          <td class="num">{{TOTAL_FILES}}</td>
          <td colspan="2"></td>
        </tr>
      </tfoot>
    </table>
  </div>

  <div class="footer-note">{{SUBFOLDERS}} subfolders measured under {{PARENT}} &middot; sizes shown as reported by the scan</div>

</div>

<script>
const data = {{DATA_JSON}};

const GRAND_TOTAL = {{GRAND_TOTAL_NUM}};
const basePath = "{{BASE_PATH}}";

function numberWithCommas(x) {
  return x.toString().replace(/\\B(?=(\\d{3})+(?!\\d))/g, ",");
}

let sortState = { key: "bytes", dir: -1 };

function render() {
  const rows = [...data];

  rows.sort((a, b) => {
    let av, bv;
    if (sortState.key === "folder") { av = a[0].toLowerCase(); bv = b[0].toLowerCase(); }
    else if (sortState.key === "bytes") { av = a[2]; bv = b[2]; }
    else if (sortState.key === "files") { av = a[3]; bv = b[3]; }
    else { av = a[4]; bv = b[4]; }
    if (av < bv) return -1 * sortState.dir;
    if (av > bv) return 1 * sortState.dir;
    return 0;
  });

  const tbody = document.getElementById("report-body");
  tbody.innerHTML = rows.map(r => {
    const [name, sizeStr, bytes, files, measured] = r;
    const pct = (bytes / GRAND_TOTAL) * 100;
    const barClass = bytes === 0 ? "bar-fill empty" : "bar-fill";
    return `<tr>
      <td class="folder-cell"><span class="folder-path">${basePath}</span><span class="folder-name">${name}</span></td>
      <td class="num">${sizeStr}<div class="size-bytes">${numberWithCommas(bytes)} B</div></td>
      <td class="num">${numberWithCommas(files)}</td>
      <td>${measured}</td>
      <td class="bar-cell"><div class="bar-track"><div class="${barClass}" style="width:${Math.max(pct, bytes>0?0.6:0)}%"></div></div></td>
    </tr>`;
  }).join("");

  document.querySelectorAll("thead th[data-key]").forEach(th => {
    th.classList.remove("sorted");
    th.querySelector(".arrow").textContent = "";
    if (th.dataset.key === sortState.key) {
      th.classList.add("sorted");
      th.querySelector(".arrow").textContent = sortState.dir === 1 ? "▲" : "▼";
    }
  });
}

document.querySelectorAll("thead th[data-key]").forEach(th => {
  th.addEventListener("click", () => {
    const key = th.dataset.key;
    if (sortState.key === key) {
      sortState.dir *= -1;
    } else {
      sortState.key = key;
      sortState.dir = key === "folder" || key === "measured" ? 1 : -1;
    }
    render();
  });
});

render();
</script>
</body>
</html>
"""


LARGE_FILES_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Large Files Report</title>
<style>
  :root {
    --bg: #0f1419;
    --panel: #161c24;
    --border: #232b36;
    --text: #e6edf3;
    --muted: #8b97a5;
    --accent: #4fa3ff;
    --accent-dim: rgba(79,163,255,0.12);
    --row-alt: #131820;
    --mono: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 40px 20px 60px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    display: flex;
    justify-content: center;
  }
  .wrap { width: 100%; max-width: 1100px; }
  h1 { font-size: 1.6rem; margin: 0 0 6px; font-weight: 650; letter-spacing: -0.01em; }
  .subtitle { color: var(--muted); margin-bottom: 28px; font-size: 0.95rem; }

  .summary {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    margin-bottom: 24px;
  }
  .stat {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px 18px;
  }
  .stat .label {
    color: var(--muted);
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 6px;
  }
  .stat .value { font-size: 1.3rem; font-weight: 650; font-family: var(--mono); }
  .stat .value.accent { color: var(--accent); }

  .controls {
    display: flex;
    gap: 10px;
    margin-bottom: 16px;
    flex-wrap: wrap;
    align-items: center;
  }
  .search-box {
    flex: 1;
    min-width: 220px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 14px;
    color: var(--text);
    font-size: 0.92rem;
    font-family: inherit;
  }
  .search-box:focus { outline: none; border-color: var(--accent); }
  .search-box::placeholder { color: var(--muted); }
  .result-count { color: var(--muted); font-size: 0.85rem; white-space: nowrap; font-family: var(--mono); }

  .size-filter {
    display: flex;
    align-items: center;
    gap: 8px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 6px 8px 6px 14px;
  }
  .size-filter label { color: var(--muted); font-size: 0.82rem; white-space: nowrap; }
  .size-filter input[type="number"] {
    width: 80px;
    background: transparent;
    border: none;
    color: var(--text);
    font-size: 0.92rem;
    font-family: inherit;
    padding: 6px 2px;
  }
  .size-filter input[type="number"]:focus { outline: none; }
  .size-filter select {
    background: #1c2430;
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    font-size: 0.82rem;
    font-family: inherit;
    padding: 6px 8px;
  }
  .size-filter select:focus { outline: none; border-color: var(--accent); }
  .clear-size-btn {
    background: none;
    border: none;
    color: var(--muted);
    cursor: pointer;
    font-size: 0.8rem;
    padding: 4px 8px;
    border-radius: 6px;
    visibility: hidden;
  }
  .clear-size-btn.visible { visibility: visible; }
  .clear-size-btn:hover { color: var(--accent); background: var(--accent-dim); }

  .panel {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
  }
  .panel-header {
    padding: 14px 20px;
    border-bottom: 1px solid var(--border);
    font-size: 0.85rem;
    color: var(--muted);
    font-family: var(--mono);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }

  .table-scroll { max-height: 70vh; overflow-y: auto; }

  table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
  thead th {
    text-align: left;
    padding: 12px 16px;
    color: var(--muted);
    font-weight: 600;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    border-bottom: 1px solid var(--border);
    cursor: pointer;
    user-select: none;
    white-space: nowrap;
    background: var(--panel);
    position: sticky;
    top: 0;
    z-index: 2;
  }
  thead th:hover { color: var(--text); }
  thead th.sorted { color: var(--accent); }
  thead th .arrow { display: inline-block; width: 12px; opacity: 0.6; }

  tbody tr { border-bottom: 1px solid var(--border); transition: background 0.1s; }
  tbody tr:nth-child(even) { background: var(--row-alt); }
  tbody tr:hover { background: var(--accent-dim); }
  tbody td { padding: 9px 16px; vertical-align: middle; }

  td.rank { color: var(--muted); font-family: var(--mono); width: 48px; }
  .filename { color: var(--text); font-weight: 600; font-family: var(--mono); font-size: 0.85rem; }
  .folder-path { color: var(--muted); font-family: var(--mono); font-size: 0.8rem; word-break: break-all; }

  td.num, th.num { text-align: right; font-family: var(--mono); white-space: nowrap; }
  .size-bytes { color: var(--muted); font-size: 0.78rem; }

  .empty-state { padding: 40px; text-align: center; color: var(--muted); }

  .footer-note { margin-top: 22px; color: var(--muted); font-size: 0.8rem; text-align: center; }

  @media (max-width: 720px) {
    .summary { grid-template-columns: repeat(2, 1fr); }
  }
</style>
</head>
<body>
<div class="wrap">

  <h1>Large Files Report</h1>
  <div class="subtitle">Files over {{THRESHOLD_H}} &middot; Server: <strong>{{HOST}}</strong> &middot; Generated {{GENERATED}}</div>

  <div class="summary">
    <div class="stat">
      <div class="label">Files Found</div>
      <div class="value accent">{{FILES_FOUND}}</div>
    </div>
    <div class="stat">
      <div class="label">Threshold</div>
      <div class="value">{{THRESHOLD_H}}</div>
    </div>
    <div class="stat">
      <div class="label">Subfolders Measured</div>
      <div class="value">{{SUBFOLDERS}}</div>
    </div>
    <div class="stat">
      <div class="label">Largest File</div>
      <div class="value">{{LARGEST_H}}</div>
    </div>
  </div>

  <div class="controls">
    <input type="text" id="search" class="search-box" placeholder="Filter by filename or folder path&hellip;">
    <div class="size-filter">
      <label for="size-min">Over</label>
      <input type="number" id="size-min" min="0" step="any" placeholder="0">
      <select id="size-unit">
        <option value="1">B</option>
        <option value="1024">KB</option>
        <option value="1048576" selected>MB</option>
        <option value="1073741824">GB</option>
      </select>
      <button id="clear-size" class="clear-size-btn">&times; clear</button>
    </div>
    <span class="result-count" id="result-count"></span>
  </div>

  <div class="panel">
    <div class="panel-header">
      <span>Files over {{THRESHOLD_H}} across {{PARENT}}</span>
      <span>click a column header to sort</span>
    </div>
    <div class="table-scroll">
      <table id="report-table">
        <thead>
          <tr>
            <th class="num" data-key="rank" data-type="number" style="width:48px;">#<span class="arrow"></span></th>
            <th data-key="filename" data-type="string">File <span class="arrow"></span></th>
            <th class="num" data-key="bytes" data-type="number">Size <span class="arrow"></span></th>
          </tr>
        </thead>
        <tbody id="report-body"></tbody>
      </table>
    </div>
  </div>

  <div class="footer-note">{{FILES_FOUND}} files over {{THRESHOLD_H}} found across {{SUBFOLDERS}} measured subfolders &middot; click any header to sort, type above to filter</div>

</div>

<script>
const ROWS = {{ROWS_JSON}};
// each row: [filename, folder, sizeStr, bytes]

let sortState = { key: "bytes", dir: -1 };
let filterText = "";
let minBytes = 0;

function numberWithCommas(x) {
  return x.toString().replace(/\\B(?=(\\d{3})+(?!\\d))/g, ",");
}

function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function getFiltered() {
  let result = ROWS.map((r, i) => [...r, i]);
  if (filterText) {
    const q = filterText.toLowerCase();
    result = result.filter(r => r[0].toLowerCase().includes(q) || r[1].toLowerCase().includes(q));
  }
  if (minBytes > 0) {
    result = result.filter(r => r[3] >= minBytes);
  }
  return result;
}

function render() {
  const filtered = getFiltered();

  filtered.sort((a, b) => {
    let av, bv;
    if (sortState.key === "filename") { av = a[0].toLowerCase(); bv = b[0].toLowerCase(); }
    else if (sortState.key === "bytes") { av = a[3]; bv = b[3]; }
    else { av = a[4]; bv = b[4]; } // original rank/order
    if (av < bv) return -1 * sortState.dir;
    if (av > bv) return 1 * sortState.dir;
    return 0;
  });

  const tbody = document.getElementById("report-body");
  const countEl = document.getElementById("result-count");
  const hasFilter = filterText || minBytes > 0;
  countEl.textContent = hasFilter
    ? `${numberWithCommas(filtered.length)} of ${numberWithCommas(ROWS.length)} files`
    : `${numberWithCommas(ROWS.length)} files`;

  if (filtered.length === 0) {
    const parts = [];
    if (filterText) parts.push(`name matching "${escapeHtml(filterText)}"`);
    if (minBytes > 0) parts.push(`size over the threshold`);
    tbody.innerHTML = `<tr><td colspan="3"><div class="empty-state">No files found${parts.length ? " — " + parts.join(" and ") : ""}</div></td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((r, displayIdx) => {
    const [filename, folder, sizeStr, bytes, origIdx] = r;
    return `<tr>
      <td class="rank num">${displayIdx + 1}</td>
      <td>
        <div class="filename">${escapeHtml(filename)}</div>
        <div class="folder-path">${escapeHtml(folder)}</div>
      </td>
      <td class="num">${sizeStr}<div class="size-bytes">${numberWithCommas(bytes)} B</div></td>
    </tr>`;
  }).join("");

  document.querySelectorAll("thead th[data-key]").forEach(th => {
    th.classList.remove("sorted");
    th.querySelector(".arrow").textContent = "";
    if (th.dataset.key === sortState.key) {
      th.classList.add("sorted");
      th.querySelector(".arrow").textContent = sortState.dir === 1 ? "▲" : "▼";
    }
  });
}

document.querySelectorAll("thead th[data-key]").forEach(th => {
  th.addEventListener("click", () => {
    const key = th.dataset.key;
    if (sortState.key === key) {
      sortState.dir *= -1;
    } else {
      sortState.key = key;
      sortState.dir = key === "filename" ? 1 : -1;
    }
    render();
  });
});

let debounceTimer;
document.getElementById("search").addEventListener("input", (e) => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    filterText = e.target.value.trim();
    render();
  }, 120);
});

function updateMinBytes() {
  const valInput = document.getElementById("size-min");
  const val = parseFloat(valInput.value);
  const unit = parseInt(document.getElementById("size-unit").value, 10);
  minBytes = (!isNaN(val) && val > 0) ? val * unit : 0;
  document.getElementById("clear-size").classList.toggle("visible", minBytes > 0);
  render();
}

let sizeDebounce;
document.getElementById("size-min").addEventListener("input", () => {
  clearTimeout(sizeDebounce);
  sizeDebounce = setTimeout(updateMinBytes, 120);
});
document.getElementById("size-unit").addEventListener("change", updateMinBytes);
document.getElementById("clear-size").addEventListener("click", () => {
  document.getElementById("size-min").value = "";
  updateMinBytes();
});

render();
</script>
</body>
</html>
"""
