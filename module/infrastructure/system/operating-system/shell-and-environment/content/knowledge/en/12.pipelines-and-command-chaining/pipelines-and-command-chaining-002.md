# Byte or Text Pipelines vs. Object Pipelines

## 1. Two Pipelines That Look Similar Yet Pass Different Data

Consider two ways of chaining commands:

```bash
printf 'alpha\nbeta\ngamma\n' | grep -F beta | wc -l
```

```powershell
1, 2, 3 | Where-Object { $_ -gt 1 } | ForEach-Object { $_ * 10 }
```

In Bash, the `|` operator connects **stdout of the left program** to **stdin of the right program** through an OS pipe. The pipe transfers **bytes**; `grep`, `wc`, and many Unix tools interpret those bytes as lines of text according to their own rules.

In PowerShell, `|` between cmdlets usually passes **.NET objects** through an *object pipeline*. `Where-Object` can access properties or compare values directly without parsing text into columns. However, when PowerShell reads stdout from a native program or sends objects to an executable, it must **convert between structured data and text/bytes**.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Understanding this difference helps you master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and processes, while writing safe, testable Bash and PowerShell scripts.

After this lesson, you will be able to:

- Explain Unix byte pipelines and PowerShell object pipelines at the right abstraction layer.
- Identify when data is bytes, text lines, strings, objects, or error records.
- Design pipelines to filter, select fields, transform, and export data properly.
- Distinguish `stdin/stdout/stderr` from PowerShell's logical streams.
- Check Bash pipeline exit codes and native/PowerShell command status appropriately.
- Use JSON/CSV to pass structure across process boundaries instead of parsing screen formatting.
- Avoid encoding, newline, and buffering errors, breaking filenames, and misusing `Format-Table` output as data.

## 2. "Bytes", "Text", and "Objects" Are Three Distinct Layers

| Data layer | Example | Built-in field names / data types? |
|---|---|---|
| **Byte stream** | `0x41 0x00 0x42 0x0A` on stdout | No; just raw bytes |
| **Text** | `name,age\nLan,25\n` after UTF-8 decoding | Has characters/lines, but column meaning depends on parser |
| **Object** | `[pscustomobject]@{ Name='Lan'; Age=25 }` | Has runtime-managed properties and types |

A byte stream can hold UTF-8 text, a PNG image, a ZIP archive, binary data, or a custom protocol. **The pipe does not decide that the content is text.**

A text string can represent CSV/JSON, yet it does not become an object merely because it is printed with braces or commas. A **parser** that understands that format is required.

An object can be displayed by PowerShell as a table, but **the table is only presentation**. The columns the user sees are not necessarily the text format that the preceding cmdlet sent through the pipeline.

```mermaid
flowchart LR
    A["Bash/Unix: stdout bytes"] --> B["OS pipe"]
    B --> C["Tool reads stdin and parses bytes"]
    D["PowerShell: .NET objects"] --> E["Object pipeline"]
    E --> F["Cmdlet filters properties / transforms"]
    C --> G["Text / bytes written out"]
    F --> H["Objects forwarded"]
    H --> I["When writing files or calling native: conversion / serialization"]
```

**Guiding question:** at each boundary, is data transferred as **bytes**, **strings**, or **objects**? Who determines encoding, format, column names, and error handling?

## 3. A Bash Pipeline Connects File Descriptors

Typical Unix model:

```text
producer.stdout (FD 1)
        |
        v
     OS pipe
        |
        v
consumer.stdin (FD 0)

producer.stderr (FD 2) ──> separate stderr destination
```

```bash
printf 'red\nblue\ngreen\n' | grep -F blue
```

`printf` produces bytes representing three lines; `grep` reads stdin and looks for lines containing the literal string `blue`. Bash does not create an object with a `Color` property; all understanding of "a line" or "a word" belongs to the tool.

A pipeline can have multiple components:

```bash
printf 'error\nok\nerror\n' | grep -F error | wc -l
```

The result is usually `2` because `grep` filters two lines and `wc -l` counts two newline characters in its input. `wc -l` counts LFs, **not necessarily text records** if the final line has no LF.

Non-text byte example:

```bash
printf 'A\0B\n' | od -An -tx1
```

The hex output normally includes `41 00 42 0a`. The `00` byte passes through the pipe intact; how a receiving tool handles NUL is another question. `printf` uses a fixed format string, and `od` simply displays bytes.

### Pipes do not store type semantics

If program A writes JSON, the pipe does not tell B "this is JSON". B must know the format, decode it, and parse it. If B assumes space-separated text while A writes CSV with quoted fields, parsing will fail even though every byte was transferred accurately.

## 4. Text Tools in Bash Impose Their Own Rules on Lines, Fields, and Locale

Command-line utilities commonly process text:

| Tool | Typical input interpretation | Pitfalls |
|---|---|---|
| `grep` | Finds lines matching literal/regex | Regex patterns differ from literal strings; NULs may trigger binary behavior |
| `sed` | Processes lines and text-editing expressions | Delimiters, escapes, and newlines carry special meaning |
| `awk` | Splits records and fields using `RS`/`FS` rules | Not a full CSV parser by default |
| `cut` | Splits bytes/characters/fields by option | Simple delimiters do not understand CSV quoting rules |
| `sort` | Sorts lines using locale/option rules | Ordering can differ across machines |
| `wc -l` | Counts LFs | Final line without LF may not be counted as expected |
| `head`/`tail` | Selects head/tail by lines or bytes | Output is not guaranteed to be complete records |

Try with data containing whitespace:

```bash
printf 'Lan 25\nMinh 30\n' | awk '{ print $1 }'
```

Expected output:

```text
Lan
Minh
```

Here `awk` uses whitespace field splitting, not because a Bash pipe has a `Name` column concept. If a person's name contains spaces or the data is proper CSV, splitting on `$1` may no longer work.

For CSV data, prefer a real CSV parser. Do not write `cut -d, -f2` and assume it will correctly handle a field containing a comma inside double quotes.

### Bytes and locale

`LC_ALL`, `LANG`, and encoding can affect comparison, character classification, and sort order of text tools. If raw byte comparison is intended, some tasks intentionally use the C locale; however, do not change the session-wide locale just to "fix" Unicode data. Clarify whether the input is raw bytes or Unicode text requiring language rules.

## 5. PowerShell Passes Objects Between Cmdlets

PowerShell pipelines are designed to transmit typed values. Example:

```powershell
1, 2, 3, 4 |
    Where-Object { $_ -gt 2 } |
    ForEach-Object { $_ * 10 }
```

Expected output:

```text
30
40
```

`Where-Object` tests numeric values directly. `ForEach-Object` receives forwarded values without parsing text strings from a previous tool's stdout.

With objects that have properties:

```powershell
$people = @(
    [pscustomobject]@{ Name = 'Lan'; Age = 25; Team = 'A' }
    [pscustomobject]@{ Name = 'Minh'; Age = 30; Team = 'B' }
    [pscustomobject]@{ Name = 'An'; Age = 22; Team = 'A' }
)

$people |
    Where-Object { $_.Team -eq 'A' } |
    Select-Object Name, Age
```

`Where-Object` accesses the `Team` property; `Select-Object` creates objects with the selected properties rather than emitting a "text table" for the next command to split into columns.

You can inspect the data type:

```powershell
$people | ForEach-Object {
    '{0}: {1}' -f $_.Name, $_.GetType().FullName
}
```

`$_` (alias `$PSItem`) is the current object inside the pipeline script block. Do not assume it still references the last object outside the `Where-Object`/`ForEach-Object` block.

## 6. Reading Properties Rather Than Parsing Printed Screen Columns

In PowerShell, a cmdlet often emits objects with more properties than the columns shown by the terminal. Example:

```powershell
Get-Process |
    Select-Object -First 3 Name, Id
```

The command displays two columns, yet the pipeline before `Select-Object` holds process objects. You can use properties directly:

```powershell
Get-Process |
    Where-Object { $_.Id -gt 0 } |
    Select-Object -First 3 Name, Id, ProcessName
```

The output depends on the machine; no need to expect specific process names. To inspect properties or methods:

```powershell
Get-Process | Select-Object -First 1 | Get-Member
```

`Get-Member` shows the types and members visible to PowerShell. Note that some computed properties can be expensive, unavailable on every platform, or require different access rights.

### `Select-Object` and `Format-Table` are not equivalent

```powershell
$people | Select-Object Name, Age
$people | Format-Table Name, Age
```

The first forwards **objects with `Name` and `Age` properties**. The second emits **display formatting** metadata intended for PowerShell's formatting system.

Do not put `Format-Table` in the middle of a pipeline if later commands need to access the original properties:

```powershell
# Keep objects for filtering and processing stages:
$people |
    Where-Object { $_.Age -ge 25 } |
    Sort-Object Age |
    Select-Object Name, Age

# Format only at the end when the goal is display:
$people | Sort-Object Age | Format-Table Name, Age
```

**Rule:** filter, select fields, and compute on **objects**; format only when actually preparing output for human reading.

## 7. Object Pipelines Can Carry Mixed Data Types

A PowerShell pipeline does not require every element to have the same type:

```powershell
$mixed = @(1, 'two', [datetime]'2026-01-01')
$mixed |
    ForEach-Object {
        $_.GetType().Name
    }
```

Expected types are roughly `Int32`, `String`, `DateTime` in sequence. This is flexible, yet error-prone if downstream assumes every item has an `Age` property or supports `-gt` identically.

In structured tasks, define a **schema** and validate data. For example, objects from `Import-Csv` typically have string properties because CSV does not natively store numeric, Boolean, or DateTime types:

```powershell
$record = [pscustomobject]@{ Name = 'Lan'; Age = '25' }
[int]$record.Age
```

Casting can fail if the input is `'twenty-five'`, empty, or malformed. Object pipelines preserve properties, but **do not replace validation**.

Another subtlety: PowerShell normally **enumerates (unrolls)** an array when it is written to the pipeline. If you need to pass a whole array as **one object**, consider `Write-Output -NoEnumerate`, the unary comma, or the target parameter contract. "Object pipeline" does not mean an entire array is always treated as a single object.

## 8. Text Lines and Objects Differ at the Parse Boundary

CSV text lines:

```text
Name,Age
Lan,25
Minh,30
```

PowerShell does not automatically know `Age` is a numeric field from raw text alone. Using a CSV parser turns the text into objects with properties:

```powershell
$csv = @'
Name,Age
Lan,25
Minh,30
'@

$csv |
    ConvertFrom-Csv |
    Where-Object { [int]$_.Age -ge 26 } |
    Select-Object Name, Age
```

Expected output keeps `Minh`'s record. `ConvertFrom-Csv` reads CSV text and produces objects; `Age` remains a string until cast in the condition. For CSV files with specific encodings, read with encoding-aware tools and use `Import-Csv` when processing files.

In Bash, a standard CSV reader must handle quoting, delimiters, and embedded newlines inside fields. A byte pipeline can still transport **raw CSV intact**, but extracting columns requires a format-aware parser; a simple `awk -F,` is unsafe for arbitrary valid CSV.

## 9. Spotting the Boundary from Native Executable to PowerShell

When running a native executable in PowerShell, its stdout does not magically become arbitrary structured objects. PowerShell typically **decodes text output and emits string lines** into the pipeline.

Assuming Python is installed as `python`:

```powershell
python -c 'print("one"); print("two")' |
    ForEach-Object { "Line=<$($_)>" }
```

The items `ForEach-Object` receives are typically strings corresponding to lines `one` and `two`. This is a **conversion step** from native program stdout to PowerShell string objects, not Python sending a .NET `Line` object.

A type-checking example:

```powershell
python -c 'print("alpha")' |
    ForEach-Object { $_.GetType().FullName }
```

The output is normally `System.String`.

**Do not use this example to claim PowerShell preserves raw bytes**, because string creation already involves encoding and newline handling. Native stdout/stderr behavior, argument passing, and redirection vary across PowerShell versions; when exact results matter, record the version and test in your deployment environment.

## 10. The Reverse Boundary: PowerShell Objects to Native Programs

Consider:

```powershell
$people = @(
    [pscustomobject]@{ Name = 'Lan'; Age = 25 }
    [pscustomobject]@{ Name = 'Minh'; Age = 30 }
)
```

If you simply pipe these objects straight into a native program's stdin, that program **does not automatically receive an array of PSCustomObject with Name/Age properties**. Crossing the native boundary requires PowerShell to turn objects into text/bytes per shell and process rules.

If the native program expects CSV, you need **explicit serialization**:

```powershell
$csv = $people | ConvertTo-Csv -NoTypeInformation
$csv
```

If the native program expects JSON:

```powershell
$json = $people | ConvertTo-Json -Depth 5
$json
```

When sending this text to another program, confirm encoding, newlines, and the receiver's protocol. `ConvertTo-Csv` returns CSV lines; `ConvertTo-Json` produces a JSON string. Do not use `Format-Table | Out-String` as a data exchange format just because tables look readable.

**Note:** sending data to native stdin differs from passing **argv**. An argument containing a JSON string can hit command-line length limits, face quoting rules, and be exposed in process listings. For large payloads, prefer stdin, files, or an appropriate protocol and check the exit code.

## 11. Bash Byte Streams Do Not Necessarily Have Line Boundaries

Unix pipes have no "one write equals one line" concept at the application API layer:

```bash
printf 'ab'
printf 'cd\n'
```

If two commands write to the same stdout in that order, a reader may see `abcd` followed by LF; yet one `read` from the pipe is not required to match one `write` from the sender. The receiving program must **determine message boundaries itself**: LF, NUL, length prefix, or format parser.

A pure text example:

```bash
printf 'first\nsecond' | wc -l
```

`wc -l` typically returns `1` even though a human sees two pieces of text; `second` lacks a trailing LF. Hence, "a line of text" to a human is not always synonymous with "an LF-terminated record".

### Command substitution is not a binary pipe

```bash
captured="$(printf 'A\n\n')"
printf '%s' "$captured" | od -An -tx1
```

Bash strips trailing consecutive LFs from command substitution output. Bash variables also **cannot hold NUL bytes** intact. If you need lossless byte transfer, keep using pipes, file descriptors, files, or byte APIs—do not arbitrarily store stdout in a variable and expect exact bytes to survive.

## 12. Tricky Data Boundaries: NUL, Filenames, and Unicode

On POSIX-like systems, path components can contain spaces, tabs, and LF, yet **cannot contain NUL or `/`**. Therefore, processing file lists line by line via `ls | while read ...` is unsafe for arbitrary valid filenames.

Use a **NUL-delimited** mechanism if both sides support it:

```bash
find . -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'File: <%q>\n' "$path"
done
```

`find -print0` outputs filenames separated by NUL; Bash's `read -d ''` reads until NUL. `%q` displays escaped paths for debugging; do not use `eval` to re-parse filenames from log text.

A simple byte pipeline example:

```bash
printf 'A\0B\n' | od -An -tx1
```

The NUL byte passes through the pipe, yet **is unsuitable as a character inside a Bash variable**. Distinguish byte transport channels from shell-held data structures.

Unicode also deserves attention. A Vietnamese character in UTF-8 can occupy multiple bytes; PowerShell .NET strings use UTF-16 internally. When passing text across Bash ↔ PowerShell ↔ native application boundaries, align input/output encodings instead of assuming everyone shares the same byte representation.

## 13. Encoding, Newlines, and Redirection Across Systems

Real-world issues that can occur:

| Boundary | Mismatch to check | Consequence |
|---|---|---|
| Native program → PowerShell | Encoding PowerShell uses to decode stdout | Vietnamese characters turn into question marks or garbled text |
| PowerShell object → native stdin | Stringification, encoding, newline emission | Native parser receives unexpected format |
| Bash pipeline across Unix tools | Locale and line-parsing rules | Sort order, regex matching, or fields differ |
| Windows PowerShell 5.1 writing text files | Default cmdlet encoding may differ from PS 7+ | Output file uses wrong encoding for reader |
| PowerShell 7.4+ redirecting native stdout to file | Supports preserving byte streams for documented native redirection cases | Do not infer all object pipelines are byte-preserving |
| Text file with CRLF → Unix tools | CR character remains at end of line after LF removal | String comparisons or parsing fail |

**PowerShell 7.4 highlight:** when redirecting **native command** stdout directly to a file in certain contexts, PowerShell changed to preserve the native output's byte stream. That does **not** mean every cmdlet pipeline or `Out-File` call becomes binary copy. Cases requiring byte accuracy must test the exact data path and PowerShell version.

To read or write bytes explicitly in PowerShell, use .NET APIs:

```powershell
$bytes = [byte[]](65, 0, 66, 10)
[BitConverter]::ToString($bytes)
```

The hex output is normally `41-00-42-0A`. This snippet creates an in-memory byte array without opening files or depending on encoding.

### Why can changing newlines corrupt data?

Some protocols require CRLF, whereas Unix text typically uses LF. Do not blindly convert every `\r\n` to `\n`; a file may be a protocol or format with exact byte specifications. When full data preservation is needed, choose byte APIs rather than reading text and rewriting with a default encoding.

## 14. stdout, stderr, and Non-Uniform PowerShell Streams

In Bash/Unix, `|` by default connects **stdout FD 1** of the left command to **stdin FD 0** of the right command. Stderr FD 2 keeps its own destination:

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) | grep -F DATA
```

`grep` receives only `DATA` through the pipe; `WARNING` goes to the original stderr, usually the terminal. To intentionally merge stdout and stderr:

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) 2>&1 | grep -F WARNING
```

Once merged, however, the program after the pipe **no longer knows which bytes were originally stderr**. That can be a problem if stdout must remain clean CSV/JSON.

PowerShell has multiple logical streams:

| Stream | PowerShell number | Information kind |
|---|---|---|
| Success | 1 | Primary data |
| Error | 2 | Error records |
| Warning | 3 | Warnings |
| Verbose | 4 | Verbose details |
| Debug | 5 | Debug information |
| Information | 6 | Supplemental information |
| Progress | Not redirected as streams 1–6 | Progress uses a dedicated display mechanism |

`2>&1` in PowerShell **routes the Error stream into the Success stream**, not the exact same kernel-level raw file-descriptor operation Bash performs with native programs.

```powershell
& {
    Write-Output 'DATA'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1 | ForEach-Object {
    $_.GetType().Name
}
```

Commands after `2>&1` can receive both strings and `ErrorRecord` objects. Do not assume errors merged into the success stream share the same type as success records.

## 15. Bash Pipeline Exit Codes: `$?`, `PIPESTATUS`, `pipefail`

A pipeline passes bytes, yet **success/failure status is a separate logical channel**.

```bash
false | true
status=$?
printf 'Default pipeline status: %s\n' "$status"
```

In default Bash, pipeline status typically follows **the last command**. The example above may return `0` even though `false` failed.

To inspect each component's status:

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'false=%s true=%s\n' "${parts[0]}" "${parts[1]}"
```

`PIPESTATUS` is a Bash array recording each command's status in the most recently completed foreground pipeline. **Capture it immediately after the pipeline**, because the very next command—including variable assignment—can update it.

If you want the pipeline to return an error when any component fails, Bash supports `pipefail`:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Status with pipefail: %s\n' "$status"
)
```

With `pipefail`, the pipeline status is the exit code of the rightmost failing command, or `0` if all succeed. The subshell `(...)` scopes the option change so it does not affect the parent shell.

**Important:** `pipefail` does not solve every business error. Some tools like `grep` use code `1` for "no matching lines", which can be a normal result. Scripts must properly distinguish **not found** from **operation error** according to each tool's contract.

## 16. PowerShell: `$?` and `$LASTEXITCODE` Are Not the Same Thing

In PowerShell:

- `$?` generally reflects the success/failure status of the last PowerShell command run.
- `$LASTEXITCODE` is the numeric exit code of a native program or relevant script execution context.
- Cmdlets with **non-terminating errors** can emit an ErrorRecord while the pipeline continues; `try/catch` does not automatically catch all such errors unless converted to terminating errors.

Example of a cmdlet that can raise an error:

```powershell
try {
    Get-Item -LiteralPath './file-khong-co-002.txt' -ErrorAction Stop |
        Out-Null
    Write-Output 'File exists.'
}
catch {
    Write-Output "File not found: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` allows `catch` to handle `Get-Item`'s error as a terminating error. For **native** programs, do not assume a non-zero exit code always becomes an exception like a cmdlet across all versions. Check `$LASTEXITCODE` immediately after a native call and consider version-appropriate native error handling mechanisms.

Example with Python when available:

```powershell
python -c 'import sys; sys.exit(7)'
$nativeStatus = $LASTEXITCODE
Write-Output "Native exit code: $nativeStatus"
```

`$LASTEXITCODE` can retain an old value after running a cmdlet, so never use it to infer an arbitrary cmdlet's status. PowerShell pipelines pass objects, yet command success/failure must still be checked explicitly.

## 17. Streaming Does Not Mean Every Stage Processes Each Item Immediately

Bash pipelines can pass data incrementally across pipe and application buffers; PowerShell pipelines also have commands that process one object at a time. Yet some steps must **collect all input** before returning results.

| Operation | Can stream incrementally? | Why |
|---|---|---|
| Bash `grep` line filtering | Usually yes | Reads and tests lines sequentially |
| Bash `sort` of full data | Usually buffers/chooses memory or temp files | Must know all items to order them |
| PowerShell `Where-Object` | Usually yes | Checks each incoming object |
| PowerShell `ForEach-Object` | Usually yes | Transforms each object |
| PowerShell `Sort-Object` | Usually accumulates input | Needs global ordering before emitting |
| PowerShell `Group-Object` | Usually accumulates input | Must collect groups |
| PowerShell `Get-Content -Raw` | Reads file content as one string | Unsuitable for streaming very large files |
| PowerShell `Measure-Object` | Emits aggregate after processing | Must compute stats across stream |

PowerShell example:

```powershell
1..100 |
    Where-Object { ($_ % 10) -eq 0 } |
    ForEach-Object { $_ / 10 }
```

`Where-Object` and `ForEach-Object` can process each number as it arrives. However:

```powershell
1..100 | Sort-Object -Descending | Select-Object -First 3
```

`Sort-Object` must examine many or all values to sort before `Select-Object` picks the first three.

**Avoid confusing pipelines with parallel execution.** A pipeline may let stages run concurrently or sequentially depending on shell/cmdlet, yet `|` itself does not mean "each stage runs on its own CPU core" or "the whole pipeline is parallel".

## 18. Side Effects and Execution Scope in Bash Pipelines

A common mistake:

```bash
count=0
printf 'one\ntwo\n' |
while IFS= read -r line; do
  ((count+=1))
done
printf 'count=%s\n' "$count"
```

In typical Bash, the loop after `|` runs in a **subshell**, so incrementing `count` does not update the parent shell variable; the output after the pipeline may be `0`.

Bash has a `lastpipe` option with conditions related to job control and version, so do not claim the last stage **always** runs in a subshell. When you want loop variables to persist in the current shell, a common Bash-specific approach is process substitution:

```bash
count=0
while IFS= read -r line; do
  ((count+=1))
done < <(printf 'one\ntwo\n')
printf 'count=%s\n' "$count"
```

Here the loop runs in the current shell and normally yields `count=2`. However, checking the exit code of a producer inside process substitution requires separate orchestration if the producing pipeline must guarantee all errors are caught. Do not treat process substitution as completely equivalent to a pipeline for error control.

### PowerShell differs in scope and object flow

PowerShell `ForEach-Object { ... }` runs under PowerShell's pipeline mechanism, not the Bash subshell model above. Still, **variable scope** and parallel execution have their own rules; `ForEach-Object -Parallel` in PowerShell 7+ has distinct isolation and coordination semantics. Do not copy a scope model between shells without testing.

## 19. Filter First, Write to File Later: PowerShell Objects, Bash Bytes

Bash example: filter lines and write text results:

```bash
printf 'INFO:start\nERROR:failed\nINFO:done\n' |
grep -F 'ERROR:' > ./errors.txt
```

This writes `errors.txt` in the working directory and can **overwrite an existing file**. Run only in a prepared test directory, never targeting filenames with data to preserve.

Equivalent **by intent** in PowerShell for structured data:

```powershell
$records = @(
    [pscustomobject]@{ Level='INFO'; Message='start' }
    [pscustomobject]@{ Level='ERROR'; Message='failed' }
    [pscustomobject]@{ Level='INFO'; Message='done' }
)

$errorsOnly = $records |
    Where-Object { $_.Level -eq 'ERROR' } |
    Select-Object Level, Message

$errorsOnly
```

The result here is **still objects**, not a file `errors.txt`. To save for another application to read, choose an interchange format:

```powershell
$errorsOnly | ConvertTo-Json -Depth 4
$errorsOnly | ConvertTo-Csv -NoTypeInformation
```

JSON and CSV are both **serialized text**. When reading back, the parser must understand types, array vs. single object, and encoding. Never assume a display-formatted table is suitable data for saving and re-parsing.

## 20. PowerShell: `Tee-Object`, `Out-File`, and `Export-Csv` Serve Different Purposes

| Approach | Primary intent | Keeps objects for next stage? |
|---|---|---|
| `... \| Tee-Object -FilePath path` | Writes formatted representation to file and forwards objects | Usually yes, downstream in pipeline |
| `... \| Out-File path` | Writes formatted text representation of output | No objects downstream |
| `... \| Export-Csv path -NoTypeInformation` | Writes object properties as CSV data | Does not emit original objects downstream |
| `... \| ConvertTo-Json -Depth N` | Converts objects to JSON string | No, downstream receives string |
| `... \| Select-Object Name, Age` | Selects/transforms object properties | Yes, still objects |

Example:

```powershell
$records = @(
    [pscustomobject]@{ Name='Lan'; Age=25 }
    [pscustomobject]@{ Name='Minh'; Age=30 }
)

$records |
    Tee-Object -Variable snapshot |
    Where-Object { $_.Age -gt 25 } |
    Select-Object Name, Age
```

`Tee-Object -Variable snapshot` both forwards objects and assigns the input to the `snapshot` variable per cmdlet behavior. This example avoids file writes while still illustrating "intermediate inspection without intentionally losing objects".

`Out-File` is typically used to save **display text**; `Export-Csv` or `ConvertTo-Json` is better suited for schema-based data. For very wide tables, `Format-Table` can truncate/elide columns when formatting for screen display, so do not use it for accurate data interchange.

## 21. Choosing a Protocol Across Bash, PowerShell, Python, or Other Apps

A system may combine Bash invoking Python, PowerShell running a native CLI, or an app reading data produced by a pipeline. Choose the boundary protocol carefully:

| Data kind | Recommended transfer | Must control |
|---|---|---|
| Single short value | Argv or environment variable when appropriate | Quoting, length, secrets, parser options |
| Simple line-oriented text | stdout/stdin with LF or CRLF convention | Encoding, newlines, trailing line |
| Schema-bound records | CSV/JSON/JSON Lines or parsed format | Empty fields, types, escaped newlines |
| Arbitrary POSIX path list | NUL-delimited stream or argv API | NUL cannot appear in filenames; never split on LF |
| Binary data | Pipe, file descriptor, file, or byte API | Never decode blindly as text |
| Objects within one PowerShell pipeline | Object pipeline | Type compatibility, binding, serialization on exit |

**JSON Lines (NDJSON)** can be convenient for per-record processing since each line is a JSON value by convention, yet you must ensure newlines inside strings are properly JSON-escaped; do not just concatenate arbitrary multiline JSON strings.

### Do not let diagnostics leak into stdout

If stdout is JSON for a downstream parser, a line like `INFO: starting` prepended to it can invalidate the entire payload. With native programs, send diagnostics to stderr or another logging channel per program interface. With PowerShell cmdlets, use Warning/Verbose/Error streams instead of `Write-Output` for all messages.

## 22. Lab A: Unix Pipes Transfer Bytes, Tools Understand Lines

Run these commands in Bash in an environment with `printf`, `od`, `grep`, `wc`:

```bash
printf 'A\0B\n' | od -An -tx1

printf 'red\nblue\nred\n' |
    grep -F red |
    wc -l

printf 'one\ntwo' | wc -l
```

Expected observations:

1. The first command outputs hex bytes including `41 00 42 0a`, proving pipes can carry NUL.
2. The second command usually prints `2` because `grep` filters two lines.
3. The last command usually prints `1` because `wc -l` counts LFs and does not automatically count a final line lacking LF.

Explain why these three results do not contradict each other: **pipes transfer bytes**, while the programs joined by the pipe interpret those bytes according to their own structures and features.

### Checking pipeline errors

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'Stage statuses: %s, %s\n' "${parts[0]}" "${parts[1]}"
```

Expect codes `1` and `0`. The lesson here is that stdout data, stderr data, and command status are **distinct information channels**.

## 23. Lab B: PowerShell Passing Objects and Inspecting Text Boundaries

Requires no external programs or file edits:

```powershell
$items = @(
    [pscustomobject]@{ Name='Lan'; Score=8; Passed=$true }
    [pscustomobject]@{ Name='Minh'; Score=5; Passed=$false }
    [pscustomobject]@{ Name='An'; Score=9; Passed=$true }
)

Write-Output '--- Filter on object property ---'
$passed = $items |
    Where-Object { $_.Passed -eq $true } |
    Sort-Object Score -Descending |
    Select-Object Name, Score

$passed

Write-Output '--- Inspect element types ---'
$passed | ForEach-Object { $_.GetType().FullName }

Write-Output '--- Serialize to JSON ---'
$jsonText = $passed | ConvertTo-Json -Depth 4
Write-Output $jsonText

Write-Output '--- Parse JSON back into objects ---'
$jsonText | ConvertFrom-Json |
    ForEach-Object { "{0}: {1}" -f $_.Name, $_.Score }
```

**Expected:** `Lan` and `An` pass the filter; `Sort-Object` sorts by Score; `Select-Object` keeps objects with two properties. Only upon calling `ConvertTo-Json` does data convert into JSON text. `ConvertFrom-Json` recreates objects, though types and structure may differ from source objects in complex cases; serialization does not preserve every .NET object type.

To observe the difference between *presentation* and *data*, compare:

```powershell
$passed | Select-Object Name, Score | Get-Member
$passed | Format-Table Name, Score | Get-Member
```

In the latter command, `Get-Member` sees formatting objects rather than the student records with `Name`/`Score` properties from before.

## 24. Lab C: Saving Structured Data Without Corrupting the Original

This exercise creates **one temporary file with a random name** and cleans up only the created file; it does not overwrite user config files:

```powershell
$file = Join-Path ([IO.Path]::GetTempPath()) (
    'pipeline-' + [guid]::NewGuid().ToString('N') + '.csv'
)

try {
    $rows = @(
        [pscustomobject]@{ Name='Lan'; Score=8 }
        [pscustomobject]@{ Name='Minh'; Score=5 }
    )

    $rows | Export-Csv -LiteralPath $file -NoTypeInformation -Encoding UTF8

    $loaded = Import-Csv -LiteralPath $file -Encoding UTF8

    $loaded | ForEach-Object {
        [pscustomobject]@{
            Name = $_.Name
            Score = [int]$_.Score
        }
    }
}
finally {
    if (Test-Path -LiteralPath $file) {
        Remove-Item -LiteralPath $file -Force
    }
}
```

The example illustrates two conversions:

1. `Export-Csv` converts objects to CSV text saved on disk.
2. `Import-Csv` parses CSV back into objects, yet `Score` is typically read as a string.
3. `[int]$_.Score` performs an **explicit type cast** after validating that the content can convert to a number.

`-Encoding UTF8` exists on Windows PowerShell 5.1 and PowerShell 7+, though default BOM rules for the selected encoding may differ; for systems requiring exact output bytes, verify version and communication format. This exercise does not modify persistent configs or project files.

## 25. Pipeline Type-Conversion Troubleshooting Table

| Symptom | Common error boundary | How to check |
|---|---|---|
| Bash grep fails to match though text looks right | Encoding, CRLF, regex/literal | Inspect raw bytes; use `grep -F` for literals |
| `wc -l` smaller than visual line count | Missing trailing LF | Check for `0x0A` byte |
| PowerShell `Where-Object` sees no property | Input is string, not expected object | `Get-Member` and `GetType()` |
| `Format-Table` causes downstream to lose `Name`/`Age` | Converts data to formatting records | Move `Format-Table` to the end |
| CSV import yields numbers as strings | CSV does not carry full data types | Cast + validate after `Import-Csv` |
| JSON parser errors on native stdout | Stdout mixed with logs, non-JSON output, BOM/encoding | Inspect raw stdout and separate stderr |
| Filename with LF split into parts | Using line-delimited text | NUL delimiter or argv list |
| Native output loses bytes through PowerShell | Byte → string/encoding conversion or version difference | Use byte APIs or proper native redirection |
| Bash pipeline returns 0 though producer failed | Pipeline status follows last command | Capture `PIPESTATUS` or use `pipefail` |
| PowerShell has ErrorRecord in success output | `2>&1` merges logical streams | Check types; don't treat all records as data |
| Large data consumes excessive memory | `Sort-Object`, `Get-Content -Raw`, buffering/aggregation | Use streaming or appropriate external sorting tools |
| Pipeline updates Bash variable yet outer value stays 0 | Subshell in pipeline | Understand scope; use process substitution if appropriate |
| Script works in terminal but fails in CI | Different shell/version/encoding/cwd | Record runtime, locale, paths, data types |

Diagnose in order: **what form does the initial data have → where is it parsed/formatted/serialized → who controls encoding/newlines → where do stderr and exit status go → does any stage buffer or change scope**.

## 26. Rules for Safe, Reproducible Pipeline Design

1. **Define each step's contract**: is input bytes, UTF-8 lines, JSON, CSV, or objects with specific properties/types?
2. **Do not confuse byte pipes with text parsers.** `grep`/`awk` operate on text per their own rules; OS pipes only carry bytes.
3. **In PowerShell, keep objects as long as possible** when stages are cmdlets; format for human reading only at the end.
4. **At native/file boundaries, choose explicit serialization** and define encoding, newlines, schema, and data types.
5. **Avoid parsing display text as structured data.** `Format-Table`/`Out-String` are no substitute for CSV/JSON.
6. **Separate data stdout from diagnostic stderr** if the next stage must parse output cleanly; do not mix errors into JSON/CSV without an explicit protocol.
7. **Check exit codes independently from data**: Bash `PIPESTATUS`/`pipefail`, PowerShell `$LASTEXITCODE` for native, `-ErrorAction Stop` and `try/catch` for appropriate cmdlets.
8. **Do not use shell command substitution for binary data** because it drops NULs and trailing LFs; use pipes/streams/files.
9. **Check stages that accumulate data** like `sort`/`Sort-Object` or `Get-Content -Raw` to avoid running out of memory on large inputs.
10. **Do not treat a pipeline as automatically parallel.** Concurrency, scope, buffering, and error semantics depend on the shell/cmdlet.
11. **Do not print secrets to logs** or dump the whole environment unnecessarily; pipelines and redirections can leak sensitive data into files/CI logs.
12. **Test on the exact target version and environment**: Bash vs. `sh`, Windows PowerShell 5.1 vs. PowerShell 7+, locale, UTF-8/UTF-16, and native tools.

## 27. Self-Check Questions

1. In Bash, which descriptors does `|` connect and what kind of data does it transfer?
2. How do `grep` and `wc -l` define a "line"? Does the pipe define line boundaries?
3. Why can a Unix pipe carry NUL bytes while a Bash variable cannot store them?
4. Is `Get-Process` output in PowerShell tabular text or objects? How do you verify?
5. How does `Where-Object { $_.Age -ge 25 }` differ from grepping lines containing `25`?
6. Why shouldn't `Format-Table` sit in the middle of a pipeline that continues processing properties?
7. When PowerShell runs a native executable, what object type does stdout usually become in the PowerShell pipeline?
8. Why shouldn't you pipe a `PSCustomObject` straight to a native app expecting it to understand `Name`/`Age`?
9. What is the difference between CSV/JSON serialization and display formatting?
10. Why does `Import-Csv` usually create string-valued properties even when the source data had numbers?
11. What defect can appear when UTF-8 text is read with the wrong encoding?
12. What did PowerShell 7.4 change in native stdout file redirection? Does it make every pipeline byte-preserving?
13. In Bash, does stderr pass through `|` by default? When should `2>&1` be used?
14. In PowerShell, which streams does `2>&1` merge and what object type can enter the success stream?
15. Why can `false | true` return exit code 0 in default Bash? How do you capture each component's code?
16. Does `$LASTEXITCODE` reflect the status of every PowerShell cmdlet?
17. How do `Where-Object` and `Sort-Object` differ in streaming capability?
18. Why might a variable incremented in `while read` after a Bash pipeline stay unchanged outside?
19. When passing a list of Unix filenames, why is a NUL-delimited stream safer than LF?
20. When building a pipeline for CI, what environment and schema details should be documented?

**Hints:** (1) FD 1 to FD 0, transfers bytes; (2) tools parse LF themselves; (3) pipes carry bytes but Bash string variables cannot hold NUL; (4) objects, check via `Get-Member`/`GetType()`; (5) uses properties and types rather than matching string representations; (6) creates formatting records; (7) usually strings per line after decoding; (8) serialization required; (9) machine-readable data vs. presentation text; (10) CSV does not preserve data types; (11) garbled text/mojibake; (12) preserves bytes in certain native redirect cases, not for all object pipelines; (13) no, unless intentionally redirected/merged; (14) Error into Success, can include `ErrorRecord`; (15) pipeline follows last command, use `PIPESTATUS`/`pipefail`; (16) no; (17) per-item filtering vs. accumulating to sort; (18) scope/subshell; (19) POSIX names can contain LF but not NUL; (20) shell, version, encoding, locale, input/output contracts, paths, exit codes, and diagnostics.

**Takeaway:** Unix pipes carry **bytes**, while tools can interpret them as **text lines**; PowerShell pipelines between cmdlets pass **objects**, yet going to files or native programs requires intentional **conversion**. For reliable automation, explicitly identify **which layer data is at, who parses it, where types or bytes are lost, and which channel reports errors**.
