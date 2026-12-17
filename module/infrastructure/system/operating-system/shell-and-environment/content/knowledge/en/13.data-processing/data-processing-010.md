# Distinguishing Output Data from Display-Only Formatting

A command may print a very neat table in the terminal, yet that table is not necessarily **structured output data** that the next command should parse. For example, PowerShell can print `Name` and `Length` columns for file objects; Bash can print sizes like `1.5K` via `ls -lh`. If you feed lines that have been column-aligned, colorized, or abbreviated as data to another program, results can break whenever terminal width, display language, filenames, or tool versions change.

In the **Data Processing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson distinguishes **data produced by a program** from **presentation meant for human eyes**. This knowledge is essential for mastering shells, quoting, paths, environment variables, pipelines, standard streams, exit codes, and differences between Bash and PowerShell. The goal is designing automation steps with clear inputs and outputs that never depend accidentally on terminal UI.

After this lesson, you can:

- Distinguish **objects**, **data values**, **byte/text streams**, **display tables**, **logs**, and **exit codes**.
- Explain why `Format-Table`, `Format-List`, and `Out-String` in PowerShell should not appear before data-processing steps.
- Know when to use `Select-Object`, `Where-Object`, `Export-Csv`, and `ConvertTo-Json`.
- Recognize why “human-readable” Unix CLI outputs such as `ls -l`, `df -h`, column-aligned tables, or ANSI colors are not stable data interfaces.
- Use JSON, CSV, or explicitly delimited protocols to communicate between programs.
- Separate stdout/stderr properly, check exit codes, and avoid turning progress messages into data.
- Verify actual outputs with a consuming program and exercises in Bash/PowerShell.

## 1. A Program Can Have Multiple Output Layers

When speaking of “a command's output”, clarify **which layer** you mean:

| Layer | Example | Meaning |
| --- | --- | --- |
| **Internal data values** | Objects with `Name`, `Bytes`, `Status` | Information managed by the program |
| **Shell pipeline output** | PowerShell objects or bytes from a Unix program | What the next program actually receives |
| **Display representation** | Tables with headers, column widths, colors, `…` truncation | Presentation formatted for humans |
| **Interchange format** | JSON, CSV, a schema-backed protocol | Encoding of data for the receiver to parse |
| **Diagnostic messages** | `INFO: loaded 20 files`, warnings | Operator information, not necessarily data |
| **Execution status** | Exit code `0` or non-zero | Whether the command succeeded or failed per its contract |

These layers are not interchangeable. A table that looks like CSV can still be a space-padded display table; a JSON string is also merely a textual representation of a data structure that needs a parser matching the schema.

```mermaid
flowchart TD
    A[Internal data or objects] --> B[Transform, filter, aggregate]
    B --> C{Recipient}
    C -->|Human| D[Format for screen]
    C -->|Another program| E[JSON CSV or data protocol]
    C -->|External process| F[Stdin stdout per CLI contract]
    B --> G[Logs and error status]
    G --> H[stderr or diagnostic channel]
```

Practical principle: **operate on structured data as long as possible; format for display only at the very last step**.

## 2. Visual Example: Same Data, Two Representations

Suppose you have two files:

| Name | Size in bytes | Status |
| --- | ---: | --- |
| Báo cáo cuối kỳ.txt | 1536 | ok |
| draft.txt | 47 | pending |

A human-friendly table might display:

```text
Tên                    Kích thước  Trạng thái
---------------------  ----------  ----------
Báo cáo cuối kỳ.txt       1.5 KiB  ok
draft.txt                    47 B  pending
```

However, to **filter files larger than 1000 bytes**, a program needs the numeric values `1536` and `47`, not the display strings `1.5 KiB` and `47 B`. If you read the table by splitting on spaces, `Báo cáo cuối kỳ.txt` would also break across wrong columns.

Machine-oriented data can use JSON:

```json
{
  "schema_version": 1,
  "files": [
    {"name": "Báo cáo cuối kỳ.txt", "bytes": 1536, "status": "ok"},
    {"name": "draft.txt", "bytes": 47, "status": "pending"}
  ]
}
```

Here JSON preserves `bytes` as a **number**, filenames as **strings**, and status as a clearly defined field. Two representations serve two distinct purposes: a table for quick reading, JSON for data interchange.

## 3. PowerShell Prefers Object Streams Before Display

PowerShell has a key characteristic: pipelines between cmdlets typically pass **.NET objects**, not just text lines printed to a screen.

Create test data:

```powershell
$records = @(
    [pscustomobject]@{
        Name = 'Báo cáo cuối kỳ.txt'
        Bytes = 1536
        Status = 'ok'
    }
    [pscustomobject]@{
        Name = 'draft.txt'
        Bytes = 47
        Status = 'pending'
    }
)

$records
```

In the terminal, PowerShell typically displays a table with `Name`, `Bytes`, and `Status` columns. Yet each element of `$records` **remains an object**, and `Bytes` remains a numeric value.

Verify:

```powershell
$records[0].GetType().FullName
$records[0].Bytes.GetType().FullName
$records[0].Bytes -gt 1000
```

The outputs report the PowerShell object type, the numeric type (typically `System.Int32` here), and `True`. Seeing a displayed table does not mean properties turned into space-padded text.

## 4. PowerShell Formatters Belong at the End of the Pipeline

Formatting cmdlets like `Format-Table` and `Format-List` primarily prepare **formatting instructions** for PowerShell's output system:

```powershell
$records | Format-Table Name, Bytes, Status

$records | Format-List Name, Bytes, Status
```

Both display the **same data** in different layouts. A column-aligned table or multi-line list is **presentation**, not a canonical shape for downstream analysis steps.

Proper placement:

```powershell
$records |
    Where-Object { $_.Bytes -gt 1000 } |
    Sort-Object Bytes -Descending |
    Format-Table Name, Bytes
```

Flow:

1. `Where-Object` filters on the **numeric property**.
2. `Sort-Object` sorts by numeric value.
3. `Format-Table` displays **last**.

If results must feed another processing step, **omit `Format-Table`** in between.

## 5. Pitfall: `Format-Table` Does Not Produce the Original Data Objects

Example not to use:

```powershell
# Do not put a formatter before filtering/sorting data:
$records |
    Format-Table Name, Bytes |
    Where-Object { $_.Bytes -gt 1000 }
```

After `Format-Table`, the pipeline no longer forwards file records with the original `Bytes` property. It emits **formatting descriptor objects** for PowerShell's output renderer to build a table.

Inspect this yourself:

```powershell
$records | Format-Table Name, Bytes | Get-Member
```

The observed types belong to PowerShell's formatting system, not the two `Name`/`Bytes` record objects from `$records`.

**Critical mistake:**

```powershell
# WRONG for exporting CSV data:
$records | Format-Table Name, Bytes | Export-Csv '.\bad.csv'
```

The exported file ends up containing properties of **formatting records** instead of the intended data columns. This is the classic “looks right in terminal, wrong machine data” bug.

**Correct approach:**

```powershell
$records |
    Select-Object Name, Bytes |
    Export-Csv -LiteralPath '.\files.csv' -NoTypeInformation -Encoding UTF8
```

`Select-Object` picks data properties; `Export-Csv` generates CSV representation. `Format-Table` stays out of the data path.

## 6. `Select-Object` Differs from `Format-Table`

Two commands can look similar when displayed:

```powershell
$records | Select-Object Name, Bytes
$records | Format-Table Name, Bytes
```

Yet their semantics differ:

| Command | Pipeline result | Suitable for |
| --- | --- | --- |
| `Select-Object Name, Bytes` | Objects with selected properties | Filtering, math, serialization, CSV/JSON export |
| `Format-Table Name, Bytes` | Formatting directives for table display | Final display |
| `Format-List Name, Bytes` | Formatting directives for list display | Final display |
| `Out-String` | Converts formatted output into a string | When you **intentionally** want a formatted text block |
| `ConvertTo-Json` | Builds JSON text from objects | Schema-backed structured data exchange |
| `Export-Csv` | Writes CSV content to a file | Tabular data exchange |

Proper processing example:

```powershell
$largeFiles = $records |
    Where-Object { $_.Bytes -ge 1000 } |
    Select-Object Name, Bytes

$largeFiles | ConvertTo-Json -Depth 3
```

In scripts, pick a stable data format; **terminal layout can change** without affecting logic.

## 7. `Out-String` Produces a String, Specifically a Display String

Sometimes you need to embed a table in an email or write a human-readable summary. Formatting into a string is then an intentional choice:

```powershell
$report = $records |
    Format-Table Name, Bytes -AutoSize |
    Out-String -Width 120

Write-Output $report
```

`$report` is now **column-aligned text**, no longer the `$records` object array. You can include it in a message, yet never use it as data to sum bytes or filter by `Status`.

`-Width` controls presentation width; `-AutoSize` may buffer substantial input before computing column widths, making it unsuitable for very large or unbounded pipelines.

Treat the sequence:

```text
Objects -> Format-Table -> Out-String
```

as a **one-way exit from machine-readable data** into human-readable display text. To keep processing data, retain the original objects or reconstruct from a reliable structured protocol rather than reverse-parsing aligned tables.

## 8. `Write-Output`, `Write-Host`, and PowerShell Streams

In PowerShell, similar-looking commands route data to different channels:

```powershell
Write-Output 'data'
Write-Host 'display message'
Write-Error 'diagnostic error'
```

Typical semantics:

- `Write-Output` sends values to the **success output stream**, which flows to downstream cmdlets in a pipeline.
- `Write-Host` targets **user display**; in PowerShell 5+, it uses the information stream to interact with the host, not the standard way to return pipeline data.
- `Write-Error` emits error records on the **error stream**, rather than mixing into normal output data.

Example:

```powershell
function Get-RecordCount {
    Write-Host 'Đang thống kê...'
    Write-Output $records.Count
}

$result = Get-RecordCount
Write-Output "Số bản ghi: $result"
```

`$result` receives the numeric value emitted by `Write-Output`, without being polluted by the display message. Still, `Write-Host` **is not a hidden channel**; it can still be redirected or captured via the information stream and host.

Function design rule: **return results via the success stream; send status messages via appropriate diagnostic streams**. When a function is called from another script, this stops progress lines from becoming unexpected data elements.

## 9. Exporting JSON from PowerShell Objects

When the receiver needs structured data, convert objects to JSON:

```powershell
$payload = [pscustomobject]@{
    SchemaVersion = 1
    Files = @(
        [pscustomobject]@{
            Name = 'Báo cáo cuối kỳ.txt'
            Bytes = 1536
            Status = 'ok'
        }
        [pscustomobject]@{
            Name = 'draft.txt'
            Bytes = 47
            Status = 'pending'
        }
    )
}

$payload | ConvertTo-Json -Depth 5
```

This JSON output has explicit fields and data types. When exporting a collection, watch **whether the receiver expects an array or a single object**. Do not assume one record and multiple records automatically produce the same JSON shape without explicit array handling.

Specifically:

- `ConvertTo-Json` produces a **JSON string**, no longer live PowerShell objects.
- `-Depth` must be large enough to represent nested structures; insufficient depth can truncate nested properties unexpectedly.
- Certain .NET types like timestamps, enums, or complex objects need explicit conversion and schema rules.
- For data consumed by APIs long-term, define field names, value types, measurement units, and schema version.

**Never place `Format-Table` before `ConvertTo-Json`**. When the receiver wants data, serialize **data objects**, not formatting descriptor objects.

## 10. CSV: Rule-Based Delimiting, Not Space-Padded Tables

CSV has quoting rules when fields contain commas, quotes, or newlines. A filename like `Báo cáo, bản cuối.txt` cannot be handled accurately by naive `Split(',')`.

PowerShell can export CSV:

```powershell
$records |
    Select-Object Name, Bytes, Status |
    Export-Csv -LiteralPath '.\records.csv' -NoTypeInformation -Encoding UTF8
```

To read it back:

```powershell
$imported = Import-Csv -LiteralPath '.\records.csv'
$imported | Select-Object -First 2 Name, Bytes, Status
```

**Watch data types:** CSV stores **text fields**. After `Import-Csv`, `Bytes` is usually a string, no longer an integer by default. When calculations are needed, convert types with validation:

```powershell
$imported |
    ForEach-Object {
        [pscustomobject]@{
            Name = $_.Name
            Bytes = [long]$_.Bytes
            Status = $_.Status
        }
    } |
    Where-Object { $_.Bytes -ge 1000 }
```

CSV works well for tabular data, yet does not preserve full type semantics like self-describing JSON schemas or .NET objects. For nested data, choose another format.

## 11. Unix Tools Usually Emit Text, Not PowerShell Objects

In Bash/POSIX shells, pipelines between external programs normally transfer **stdout bytes** to **stdin**. The shell does not automatically maintain an object with `Name`, `Size`, or `Status` properties when a utility prints a table.

Examples:

```bash
ls -l
df -h
ps aux
```

These commands are convenient for administrators reading a terminal. However, layout varies by OS, command version, terminal width, locale, and configuration.

| Human-readable output | Parsing pitfalls |
| --- | --- |
| `ls -l` | Filenames with spaces/newlines, date formats, links, permissions differ across platforms |
| `df -h` | Size suffixes, unit scaling, columns or formatting vary by version |
| `ps aux` | Multi-word columns, long commands, spaces inside arguments, OS differences |
| `du -h` | Unit-suffixed values unsuitable for string sorting |
| Default `date` | Language, timezone, day/month order, and formatting depend on environment |

This does not mean **all Unix CLI stdout is display-only**. Many CLIs provide machine-readable output flags. What matters is **knowing the command's exact output contract**.

## 12. Why You Should Not Parse `ls -l` for Filenames

An error-prone approach:

```bash
# Never extract filenames by slicing columns of a display table:
ls -l | awk '{ print $9 }'
```

This fails on names containing spaces; unusual names can even contain newlines or tabs. Column count and formatting vary across `ls` variants and locales.

To iterate files in Bash directly, use **globbing or appropriate APIs**:

```bash
shopt -s nullglob

for file in ./*; do
    [[ -f $file ]] || continue
    printf 'Tệp: <%s>\n' "$file"
done
```

`nullglob` is a Bash option: when a pattern matches nothing, it expands to an empty list rather than keeping a literal `*`. Quotes around `"$file"` preserve each filename as a single argument.

When using `find` and handling names containing newlines, common `find` builds provide `-print0` to separate names by NUL bytes:

```bash
find . -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'Tệp: <%s>\n' "$file"
done
```

`-print0` is widespread in GNU/BSD `find` yet not guaranteed in every minimal POSIX tool. `read -d ''` is Bash syntax. When handling arbitrary paths, **never assume one line of text equals one filename**.

## 13. Numeric Values Differ from Rounded Display Strings

`df -h`, `du -h`, or `ls -lh` turn byte counts into strings like `1.5K` or `3.2M` for quick human estimation. Those strings change units and round values. To check whether a size exceeds 1000 bytes, compare the **numeric byte value**, not unit-suffixed strings.

| Source value | Display-only | For computation |
| ---: | --- | --- |
| `1536` | `1.5 KiB` | Number `1536` |
| `47` | `47 B` | Number `47` |

String sorting `"100 B"` and `"9 B"` yields a different order from numeric sorting `100` and `9`. In PowerShell:

```powershell
$records |
    Sort-Object Bytes -Descending |
    Select-Object Name, Bytes
```

In Unix scripts, when extracting numbers from system utilities, check whether the tool offers exact integer output or a stable API. `df -B1` in **GNU coreutils** prints 1-byte units, though this flag is not portable to all BSD/macOS `df` implementations. Choose modes supported by your actual tool rather than re-parsing human-formatted display text.

## 14. Terminal Width, Column Headers, and Colors Are Not a Schema

PowerShell can adjust table widths to the terminal window:

```powershell
$records | Format-Table Name, Bytes, Status -AutoSize
```

If the table is too wide, the renderer may truncate, wrap, or alter column layout. Scripts depending on fixed column offsets will break:

```bash
# Fragile design if display columns shift widths:
some_tool_with_pretty_table | cut -c 15-26
```

A CLI may also enable colors or progress bars when stdout is connected to a terminal (TTY), then switch to compact output when piped.

Testing in Bash:

```bash
if [[ -t 1 ]]; then
    printf 'stdout là terminal\n'
else
    printf 'stdout không phải terminal\n'
fi
```

ANSI color codes are **real bytes** when written to a pipe:

```bash
printf '\033[31mERROR\033[0m\n' | od -An -tx1
```

`1b` at the start is the ESC byte. An ANSI-capable terminal uses those bytes to color text, whereas a downstream parser receives control bytes instead of just `ERROR`.

Machine-oriented output should explicitly **disable colors and interactive progress** using flags supported by the CLI, such as `--color=never` on some GNU utilities. Do not assume every CLI supports the same flags or honors `NO_COLOR`.

## 15. Locale, Timezone, and Date/Time Formatting

Human-readable output can change under `LANG`, `LC_ALL`, PowerShell culture, timezones, decimal separators, and month names.

Unix example:

```bash
date
LC_ALL=C date
date -u +%Y-%m-%dT%H:%M:%SZ
```

The first two vary with time/environment. The last explicitly chooses UTC and a compact ISO 8601 format suited to many logging needs.

In PowerShell:

```powershell
$utcTime = (Get-Date).ToUniversalTime()
$utcTime.ToString(
    'o',
    [System.Globalization.CultureInfo]::InvariantCulture
)
```

`'o'` produces a .NET round-trip ISO 8601 string, reducing dependence on display culture. If the receiving protocol mandates a different format, follow that exact protocol.

Likewise, never assume `1,234.5` and `1.234,5` follow the same separator convention everywhere. **Parse according to an explicit locale or schema**, and only then compute.

## 16. Choosing CSV, TSV, JSON, JSON Lines, or NUL-Separated

| Format | Suitable use case | Warnings |
| --- | --- | --- |
| CSV | Tabular data | Fields with commas, quotes, or newlines must be escaped; data types are usually lost |
| TSV | Simple tables with tab contract | Tabs/newlines inside fields need clear handling |
| JSON | Objects, arrays, nested structures | Parser/schema/types must be agreed upon |
| JSON Lines/NDJSON | Sequential stream of records | Each line is valid JSON; embedded newlines in strings are escaped |
| NUL-separated | Unix path lists possibly containing newlines | Requires tools supporting `-print0`/NUL reading |
| Column-aligned table | Screen, human reports | Not a stable data interface |

CSV example:

```csv
name,bytes
"Báo cáo, bản cuối.txt",1536
"draft.txt",47
```

Splitting CSV with `split(',')` breaks names containing commas. Use a CSV reader following quoting rules.

JSON Lines example:

```json
{"name":"Báo cáo cuối kỳ.txt","bytes":1536}
{"name":"draft.txt","bytes":47}
```

These are **two JSON Lines records**, not one valid single JSON document with two adjacent objects. The receiver must know whether it is reading standard JSON or JSON Lines.

## 17. Data-Exporting CLIs vs. Report-Printing CLIs

A tool should distinguish its modes clearly:

- **Human-readable:** column headers, colors, rounding, explanatory prose; prioritizes readability and inspection.
- **Machine-readable:** stable fields, explicit units, defined encoding, predictable error handling; prioritizes reliable parsing.

Example of an interface you might design:

```text
data-tool report                 # print table for humans
data-tool export --format json   # emit JSON for programs
data-tool export --format csv    # emit CSV for tabular data
```

These commands illustrate CLI API design, not a pre-installed program. Real CLIs may offer `--output json`, `-o json`, or similar flags; never guess flag names without checking docs.

Machine-oriented records should have **well-defined fields** that never change when users switch UI languages, resize terminals, or toggle color output.

## 18. Practical Example: stdout for JSON, stderr for Logs

Create `emit_records.py` in a practice directory:

```python
import json
import sys

records = [
    {"name": "Báo cáo cuối kỳ.txt", "bytes": 1536, "status": "ok"},
    {"name": "draft.txt", "bytes": 47, "status": "pending"},
]

payload = {"schema_version": 1, "files": records}

# Machine-readable data goes to stdout.
sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")

# Operational messages go to stderr.
print(f"INFO: generated {len(records)} records", file=sys.stderr)
```

In Bash:

```bash
python3 ./emit_records.py > records.json 2> execution.log
status=$?
printf 'Exit code: %s\n' "$status"
```

When successful, `records.json` holds JSON, while `execution.log` holds the `INFO` message. If the program printed `INFO` to stdout, a downstream JSON parser would fail.

This establishes three clean contracts: **stdout** holds schema-backed data; **stderr** holds logs and diagnostics; **exit code** signals run status. `ensure_ascii=False` keeps Unicode readable inside JSON strings, while UTF-8 byte output must be ensured by matching stdout encoding configuration in the runtime environment.

## 19. The Receiver Parses JSON, Not Display Formatting

Create `consume_records.py`:

```python
import json
import sys

try:
    payload = json.load(sys.stdin)
    if payload.get("schema_version") != 1:
        raise ValueError("unsupported schema_version")

    files = payload["files"]
    total_bytes = sum(int(item["bytes"]) for item in files)
except (ValueError, KeyError, TypeError) as exc:
    print(f"ERROR: invalid input: {exc}", file=sys.stderr)
    sys.exit(2)

print(f"File count: {len(files)}")
print(f"Total bytes: {total_bytes}")
```

In Bash:

```bash
python3 ./emit_records.py | python3 ./consume_records.py
```

Output from the receiver:

```text
File count: 2
Total bytes: 1583
```

The producer's `INFO` message may still appear on the terminal via stderr, yet **never enters the receiver's stdin**. Conversely:

```bash
python3 ./emit_records.py 2>&1 | python3 ./consume_records.py
```

`2>&1` merges stderr into the producer's stdout, feeding the `INFO` line alongside JSON into the parser and triggering an error. For machine-readable data, **never merge logs into stdout unless the receiving protocol expects it**.

`int(item["bytes"])` here aids clarity, though production APIs should strictly validate **numeric type, value bounds, and required fields** per schema rather than coercing arbitrary values to numbers.

## 20. PowerShell Receiving Native Program stdout

Pipelines between PowerShell cmdlets pass objects, whereas stdout from a **native** program like Python is normally received by PowerShell as **text**, depending on decoding rules and version.

```powershell
$jsonText = python .\emit_records.py
$producerExitCode = $LASTEXITCODE

if ($producerExitCode -ne 0) {
    throw "Producer failed with code $producerExitCode"
}

$payload = $jsonText | ConvertFrom-Json
$payload.files |
    Where-Object { $_.bytes -ge 1000 } |
    Select-Object name, bytes
```

`ConvertFrom-Json` is an **explicit decoding step** creating objects from a JSON string. PowerShell does not automatically infer schemas merely because an external tool's stdout looks like JSON.

In the reverse direction, to pass PowerShell objects to a JSON-accepting CLI, use `ConvertTo-Json` and pick the right channel (stdin, argument, or file). **Never put `Format-Table` or `Out-String` inside a machine-readable data stream.**

## 21. Checking Exit Codes When Using Pipelines

In default Bash, a pipeline's exit code usually comes from the **last stage**; a failure in the producer can be masked if the receiver succeeds.

```bash
set -o pipefail

if python3 ./emit_records.py | python3 ./consume_records.py; then
    printf 'Pipeline thành công\n'
else
    status=$?
    printf 'Pipeline lỗi, mã %s\n' "$status" >&2
fi
```

`pipefail` makes the pipeline fail if any stage fails under Bash rules. It does not by itself guarantee data matches the schema or numeric precision stayed intact.

Inspecting per-stage codes via `PIPESTATUS`:

```bash
python3 ./emit_records.py | python3 ./consume_records.py
statuses=("${PIPESTATUS[@]}")
printf 'Producer=%s Consumer=%s\n' \
    "${statuses[0]}" "${statuses[1]}"
```

Save `PIPESTATUS` **immediately after the pipeline**; running another command overwrites it.

In PowerShell:

```powershell
python .\emit_records.py
$nativeExitCode = $LASTEXITCODE
Write-Output "Native exit code: $nativeExitCode"
```

`$LASTEXITCODE` typically holds the exit code of the last native program. For PowerShell cmdlets, errors involve **error records** and `$?`; do not apply one native exit-code rule across every cmdlet.

## 22. Encoding, BOM, and Newlines Are Part of the Protocol

Even JSON/CSV require agreement on character encoding, line endings, and redirection behavior:

- **UTF-8** is common for data interchange, yet never assume every file uses UTF-8.
- **Windows PowerShell 5.1** and **PowerShell 7+** differ in encoding defaults when writing files, redirecting, and invoking native programs—especially regarding BOMs.
- Native stdout redirection in modern PowerShell versions includes changes around byte preservation compared to older versions.
- Many Unix files use LF; many Windows files use CRLF. A line reader or formatter may alter line endings.
- Seeing Vietnamese rendered properly on a terminal does not prove the bytes written to a file match the encoding expected by the receiver.

CSV export example:

```powershell
$records |
    Select-Object Name, Bytes |
    Export-Csv -LiteralPath '.\records.csv' -Encoding UTF8 -NoTypeInformation
```

Verify the exact behavior of `-Encoding UTF8` on the **target PowerShell version**, especially when BOM presence or absence is required.

On systems with `od`, inspect the leading bytes of a file:

```bash
od -An -tx1 -N 32 records.json
```

This checks for a BOM and unexpected leading bytes; never rely solely on terminal display.

## 23. Emitting Progress Without Polluting Data

A program can report progress without injecting invalid lines into data:

```bash
printf 'INFO: bắt đầu xử lý\n' >&2
printf '%s\n' '{"ok":true,"count":2}'
printf 'INFO: đã hoàn tất\n' >&2
```

Only JSON goes to stdout; both `INFO` lines go to stderr.

In PowerShell:

```powershell
function Get-ExampleData {
    Write-Verbose 'Đang tạo dữ liệu'
    [pscustomobject]@{ Name = 'report.txt'; Bytes = 1536 }
}

$result = Get-ExampleData -Verbose
$result.Bytes
```

`Write-Verbose` sends messages via the verbose stream, while the object goes via the success stream. `Write-Progress` is also strictly for progress display, **not a data record**.

Never print tokens, passwords, or entire environments into logs just for debugging. Log counts, field names, and sanitized sample data instead.

## 24. Real-World Scenario: Exporting CSV from a PowerShell Table Yields Wrong Results

**Context:** A script lists files, prints a nice two-column table on screen, and then needs to send data to an analytics team. The author tries:

```powershell
# Error-prone: Format-Table already converted items into formatting objects
Get-ChildItem -File |
    Format-Table Name, Length |
    Export-Csv -LiteralPath '.\files.csv' -NoTypeInformation
```

The issue is not CSV commas. `Format-Table` transformed the stream into formatting metadata; `Export-Csv` no longer receives the intended file objects.

**Fix:**

```powershell
Get-ChildItem -File |
    Select-Object Name, Length |
    Export-Csv -LiteralPath '.\files.csv' -Encoding UTF8 -NoTypeInformation
```

If you still want to view a table on screen:

```powershell
$files = Get-ChildItem -File | Select-Object Name, Length

# For humans:
$files | Format-Table

# For another program:
$files | Export-Csv -LiteralPath '.\files.csv' -Encoding UTF8 -NoTypeInformation
```

One set of objects serves **two purposes**, each with its own final output. Never chain “format for screen → parse back to export CSV”.

## 25. Real-World Scenario: Script Parsing Filenames from a CLI Table

**Context:** A Bash task needs to list files for renaming, yet the script parses `ls -l` with `awk` and mishandles names with spaces.

Avoid:

```bash
ls -l | awk '{ print $9 }'
```

For a specific directory, if you only need regular files directly inside it, use Bash globbing:

```bash
shopt -s nullglob

for path in ./*; do
    [[ -f $path ]] || continue
    printf 'Sẽ xử lý: <%s>\n' "$path"
done
```

Safe workflow:

1. Identify the **actual target**: files in the current directory, recursive files, or files by extension?
2. Use mechanisms that enumerate **real paths**, never parsing display tables.
3. Pass each path as **one quoted argument**.
4. Print the planned operations on test data before renaming/deleting.
5. Check exit codes for each operation; never use a display table as proof a change succeeded.

For paths containing newlines, choose an unambiguous delimiter (such as NUL-separated on supporting tools) or a programming language's directory-traversal API.

## 26. Real-World Scenario: Logs Breaking JSON in CI

**Context:** A CI job expects a command to emit **one JSON document** on stdout for a downstream step. Yet the tool also prints:

```text
INFO loading files
{"ok":true,"count":2}
```

If the receiver runs a JSON parser across **all of stdout**, it will fail because this is not a single valid JSON document.

The fix is changing the output design:

```bash
printf 'INFO loading files\n' >&2
printf '%s\n' '{"ok":true,"count":2}'
```

If the program cannot be changed, check first whether it supports a **silent/quiet flag**, a **JSON output mode**, or a **separate log-file path**. Never blindly strip lines starting with `INFO` if the program does not guarantee that formatting; a legitimate data line might start with the same text.

In CI/CD, stderr may be captured separately or merged into the UI log viewer. That is distinct from whether **the next program's stdin** receives stderr. Only use `2>&1` when you are certain the next application expects mixed streams.

## 27. Diagnostic Workflow for “Screen Looks Right, Script Fails”

Check in order:

1. **Identify shell and program:** Bash, PowerShell, Python interpreter, or another CLI? Which executable is resolved via `PATH`?
2. **Identify the actual channel:** stdout, stderr, PowerShell success stream, host display, or exit code?
3. **Objects or strings:** does the pipeline still carry typed properties, or has it passed through `Format-Table`/`Out-String`?
4. **Representation stability:** can column names, alignment, ANSI colors, abbreviated values, or locale change?
5. **Check the schema:** single JSON, JSON Lines, CSV, or TSV? Are schema version, units, and data types explicit?
6. **Check unusual filenames:** spaces, commas, double quotes, tabs, LF, leading `-`, and Unicode characters.
7. **Check encoding and newlines:** BOM, UTF-8, CRLF/LF, and Unicode handling in the consumer.
8. **Check data integrity:** was anything rounded to `1.5K`, truncated with `…`, renamed, or stripped of properties?
9. **Check execution status:** did an upstream producer fail while the final pipeline command succeeded?
10. **Test with the real receiver:** feed output into the real parser or test harness; never conclude from pretty terminal display.

If a source provides only human-readable output, consider using an **official API**, suitable library, or alternate export mode rather than guessing structure from screen formatting. If text parsing is unavoidable, document version/locale dependencies and add boundary-case tests.

## 28. Practice Exercises

**Exercise 1 — Data or presentation?** Given an object with `Name='Báo cáo cuối kỳ.txt'` and `Bytes=1536`. Distinguish the source value from the display string `1.5 KiB`; which value should be compared against a 1000-byte threshold?

**Exercise 2 — PowerShell object pipeline.** Create `$records` as in section 3. Try `$records | Where-Object { $_.Bytes -ge 1000 }`; inspect types with `Get-Member`.

**Exercise 3 — Formatters.** Compare `$records | Select-Object Name,Bytes | Get-Member` with `$records | Format-Table Name,Bytes | Get-Member`. Explain why one stream keeps data properties while the other serves the display system.

**Exercise 4 — Proper CSV export.** Use `Select-Object` and `Export-Csv` to export two columns. Re-import with `Import-Csv` and explain why `Bytes` must be cast back to a numeric type before summing.

**Exercise 5 — JSON.** Convert `$records` to JSON with `ConvertTo-Json`. Add a third record, inspect the output shape, and verify `Bytes` remains numeric.

**Exercise 6 — Out-String.** Build a report string via `Format-Table | Out-String`. Try parsing `Bytes` back out, and explain why that string should not replace objects.

**Exercise 7 — Filenames with spaces.** In a test directory, create a filename containing spaces. Show why `ls -l | awk '{print $9}'` is unsafe; replace it with a properly quoted Bash loop.

**Exercise 8 — Bytes and colors.** Run `printf '\033[31mERROR\033[0m\n' | od -An -tx1`. Identify the ESC byte and explain why a machine parser can fail when given ANSI escapes.

**Exercise 9 — Locale.** Compare `date`, `LC_ALL=C date`, and `date -u +%Y-%m-%dT%H:%M:%SZ` on a supporting system. State which fits a deterministic timestamp protocol best.

**Exercise 10 — JSON and stderr.** Create the two Python files `emit_records.py` and `consume_records.py`. Run the normal pipeline, then try `2>&1` on the producer. Why does one case break JSON?

**Exercise 11 — Checking exit codes.** Use `PIPESTATUS` or `pipefail` to detect when a producer fails before the consumer finishes. Distinguish “has output” from “succeeded”.

**Exercise 12 — PowerShell and native CLI.** Run Python emitting JSON, use `ConvertFrom-Json`, and filter `bytes -ge 1000`. Why does PowerShell not automatically turn native stdout into objects merely because it looks like JSON?

**Exercise 13 — Encoding.** Write a CSV file containing Vietnamese text in PowerShell. Check shell version, BOM/encoding, and explain why seeing Vietnamese rendered properly in the terminal does not prove the file has the right bytes.

**Exercise 14 — CLI design.** Design a tool with two modes: `report` and `export --format json`. Specify its data schema, stderr messages, exit codes, size units, and output verification plan.

## 29. Takeaways

- **Output data is not the same as how it looks in a terminal.** Aligned tables, colors, and rounded numbers are mainly for humans.
- **PowerShell pipelines between cmdlets typically pass objects.** Use `Where-Object`, `Select-Object`, and `Sort-Object` before formatting.
- **`Format-Table` and `Format-List` are for display**, not for preparing objects for `Export-Csv` or `ConvertTo-Json`.
- **`Out-String` produces formatted text**, discarding the original data objects.
- **In Bash, utility stdout is bytes/text**, yet `ls -l`, `df -h`, and `ps` tables are not stable machine-readable protocols by default.
- **Use JSON/CSV/JSON Lines or proper APIs**, specifying schema, encoding, data types, units, and field delimiters.
- **Keep stdout for data, stderr for diagnostics, and exit codes for status** when building CLIs with machine-readable output.
- **Check TTY detection, ANSI colors, locale, timezone, and newlines** when results vary across terminals, redirection, pipes, IDEs, and CI.
- **Never parse display tables when you can preserve objects or use a clearly contracted interchange format.**

Once you separate **output data** from **display-only formatting**, you can build reliable Bash–PowerShell pipelines that preserve data types and record boundaries and diagnose discrepancies cleanly across dev machines, terminals, containers, and automation systems.
