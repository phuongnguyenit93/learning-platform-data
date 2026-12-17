# Streaming Files Instead of Loading Everything into Memory

A log file with a few hundred lines can be read entirely into a variable or array without trouble. However, when the same program must process **tens of gigabytes of logs, CSV files with millions of records, or continuously appended data**, loading the entire content into RAM can cause excessive memory consumption, allocation slowdowns, and even termination by the operating system.

In the **Data Processing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson teaches **streaming file processing**: reading one line or one chunk at a time, processing it, and releasing what is no longer needed. The focus is on Bash/POSIX shells, command-line utilities, PowerShell, pipelines, and exit codes, to automate tasks on laptops, servers, or CI/CD **safely and verifiably**.

> **Core idea:** Streaming does not necessarily mean “zero memory usage”. It means **not holding the entire file content in memory at once**. Actual memory depends on record size, buffers, how the application processes data, and downstream steps in the pipeline.

## 1. Two Processing Models: Load All vs. Stream Incrementally

Suppose `events.log` contains millions of lines:

```text
2026-12-01 INFO  Job started
2026-12-01 ERROR Missing configuration
2026-12-01 INFO  Job finished
...
```

There are two strategies:

```text
LOAD EVERYTHING                   STREAM INCREMENTALLY

events.log                         events.log
    |                                  |
    v                                  v
[Read all into RAM]               [Read one line/chunk]
    |                                  |
    v                                  v
[Huge array/string]               [Process immediately]
    |                                  |
    v                                  v
[Process then write]              [Write/count/filter result]
                                       |
                                       v
                                  [Read next line/chunk]
```

| Criterion | Load everything | Stream incrementally |
| --- | --- | --- |
| Memory relative to file size | Usually scales with total data `N` | Can stay close to maximum line/chunk size |
| Latency to first result | Must finish reading file before processing | Can start processing as soon as data arrives |
| Ability to handle huge files | Limited by RAM and data structures | Better suited if algorithm processes incrementally |
| Repeated random access | Convenient | Harder; may require indexing or temp files |
| Simplicity for global computations | May be easier to write | May require maintaining state or multiple passes |
| Reading a continuously appended file | Unsuitable if trying to “read all” of an unbounded stream | Can use tailing tools and process progressively |

For an algorithm needing only one counter and the current line, extra memory can stay near **`O(L)`**, where `L` is the longest line length, instead of `O(N)` where `N` is total file size. With chunk-based processing of size `B`, read memory can stay near `O(B)`, **excluding any data accumulated by the application itself**.

### 1.1. Streaming Does Not Eliminate Data-Read Cost

To scan an entire file, both strategies normally still read nearly `N` bytes of data. Streaming primarily **reduces peak memory**, lets processing start earlier, and connects multiple programs via pipes.

Never claim streaming is always faster. Performance depends on filesystem behavior, buffer sizes, syscall count, algorithm, parallelism, and tool efficiency. Reading byte-by-byte across millions of tiny operations can be **slower** than reading in sensible blocks.

## 2. Unix Pipelines Are Inherently Stream-Oriented

Utilities like `grep`, `sed`, `awk`, `head`, and `wc` can read from stdin or files without requiring the shell to hold the entire dataset in a variable.

Example:

```bash
grep ' ERROR ' ./events.log | wc -l
```

Typical flow:

```text
events.log --> grep filters by line --> pipe --> wc -l counts --> terminal
```

- `grep` reads data from the file using its own buffering and emits matching lines.
- The pipe transfers data to `wc -l` without an intermediate file.
- `wc -l` counts received newline characters rather than keeping every line in RAM.
- Bash only coordinates processes and connects streams; **Bash itself does not load the entire file**.

Simple example processing a file directly without an unnecessary `cat`:

```bash
awk '/ ERROR / { count++ } END { print count+0 }' ./events.log
```

`awk` typically processes record-by-record and holds **one counter variable**. This is stateful streaming with tiny state. Conversely, if an `awk` script stores every line in an array, memory usage can again grow with file size.

### 2.1. Where Can Streaming Benefits Be Lost?

A pipeline keeps memory bounded only if **every step** keeps memory bounded. For example:

```bash
grep ' ERROR ' ./events.log | sort | uniq -c
```

`sort` must order many records. Implementations like GNU `sort` can use RAM and temporary files for external sorting, yet it is not a single-pass constant-state streaming stage like `wc -l`. For very large datasets, consider memory limits, temporary disk space, and tool options.

`uniq -c` only counts **adjacent equal lines**, so it is typically paired with `sort` to count all identical values. You cannot drop `sort` arbitrarily while preserving the same aggregation semantics on ungrouped data.

## 3. Bash: Properly Writing a Line-by-Line Read Loop

Standard pattern to read text **line-by-line** in Bash:

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'ERROR: input file not readable: %s\n' "$input_file" >&2
  exit 2
fi

while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Read: %s\n' "$line"
done < "$input_file"
```

Each component:

| Syntax | Purpose |
| --- | --- |
| `while ...; do ... done` | Process one read per iteration |
| `IFS=` | Prevent `read` from stripping leading/trailing whitespace |
| `read -r line` | Do not treat backslashes in data as escapes under default `read` rules |
| `|| [[ -n "$line" ]]` | Handle a **final line that has content but does not end with a newline** |
| `done < "$input_file"` | Redirect the file into the loop's stdin instead of loading it into a huge variable |
| `"$line"` | Keep line content as a single argument when used |

Given a file:

```text
  first line
C:\logs\file.txt
last line without newline
```

`IFS= read -r` preserves the **two leading spaces** and `\` in the path just like the source data (except the trailing newline is not stored in the variable).

### 3.1. Why Is `|| [[ -n "$line" ]]` Needed?

`read` returns non-zero when it hits EOF before a newline. If the **final line has content without a trailing newline**, the fallback clause still lets the loop process the `line` value just read.

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '<%s>\n' "$line"
done < "$input_file"
```

If the file ends immediately after a newline, the loop stops when `read` has no more data. This pattern does not invent a fake blank line at EOF.

**Note:** This reads **newline-delimited lines**, not full CSV/JSON records or binary byte blocks. An extraordinarily long single line still requires `line` to fit that entire line in memory.

### 3.2. Never Drop Quotes Around Paths

```bash
# Correct:
done < "$input_file"
```

Quoting is critical if paths contain spaces or special characters. Likewise, when passing the line variable to a program:

```bash
printf '%s\n' "$line"
```

`printf '%s\n' "$line"` is far more predictable than `echo "$line"` when data contains `-n` or backslashes, because `echo` behavior varies across shells.

## 4. Reading Line-by-Line Without Re-Printing Everything

Not every task needs to store lines. Example log counting:

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}
total=0
errors=0

if [[ ! -r "$input_file" || ! -f "$input_file" ]]; then
  printf 'ERROR: cannot read %s\n' "$input_file" >&2
  exit 2
fi

while IFS= read -r line || [[ -n "$line" ]]; do
  ((total += 1))

  case "$line" in
    *' ERROR '*) ((errors += 1)) ;;
  esac
done < "$input_file"

printf 'Total records: %d\n' "$total"
printf 'Error records: %d\n' "$errors"
```

`line` is overwritten on each iteration; the script retains only **two counters**, not an array of the whole file.

### 4.1. `set -e` Trap with Arithmetic Operators

In Bash, the arithmetic command `(( expression ))` exits successfully when the expression evaluates to **non-zero**, and fails when it evaluates to **0**. Thus:

```bash
# Be careful when combining with set -e:
# ((count++))
```

can return a non-zero exit code on the first run when `count`'s prior value is `0`. Under `set -e` in the wrong context, the script may abort unexpectedly.

Use `((count += 1))` as in the example when the variable is initialized non-negative, or use assignment `count=$((count + 1))` to avoid confusing an increment's status with an application error.

### 4.2. Line Counts Depend on the Definition of “Line”

Tools follow different rules:

- `wc -l` counts **newline characters**, so a final line without a newline can yield a count smaller than the records you visually see.
- A `read` loop with a trailing-line fallback counts that final line.
- Files with empty trailing lines, CRLF, or binary data need explicit rules.

Therefore, “line count” must follow the **data contract**, not merely a variable named `total`.

## 5. Why Can `cat file | while read` Lose Counters?

The following syntax looks reasonable:

```bash
count=0
cat ./events.log | while IFS= read -r line; do
  ((count += 1))
done

printf 'count=%s\n' "$count"
```

In standard Bash, each pipeline stage executes in **its own execution environment** (usually a subshell). Consequently, incrementing `count` happens inside the `while` stage, leaving **the parent shell's variable unchanged**. The final output can remain `0` even after reading many lines. Bash has `lastpipe` and job-control rules affecting this detail, so **never write scripts relying on an accidental configuration**.

A more predictable pattern when the file already exists:

```bash
count=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((count += 1))
done < ./events.log

printf 'count=%s\n' "$count"
```

`done < file` redirects the whole loop's stdin to the file. The `while` loop executes in the current Bash script context, so `count` remains available after the loop.

### 5.1. When the Source Is a Program Rather Than a File

Sometimes you receive data from another program:

```bash
# Illustrates streaming via pipeline, though variables modified inside while
# must not be assumed to persist in the parent shell.
grep ' ERROR ' ./events.log |
while IFS= read -r line; do
  printf 'Matched: %s\n' "$line"
done
```

This is still valid **streaming** if the goal is merely emitting results without needing loop variables after the pipeline. It does not force Bash to buffer all of `grep`'s stdout in memory.

Another Bash pattern is **process substitution**:

```bash
matched=0
while IFS= read -r line; do
  ((matched += 1))
done < <(grep ' ERROR ' ./events.log)

printf 'matched=%d\n' "$matched"
```

This keeps `matched` in the shell running the loop, **but has an important limitation**: the exit code of `grep` inside `<(...)` **does not automatically become the status** of the `while` statement. If `grep` cannot read the file, the script may print a count without noticing the upstream failure. When upstream error detection is mandatory, capture its status separately or use a `pipefail` pipeline and handle results directly.

## 6. Reading via Dedicated File Descriptors in Bash

Usually `while ... done < "$file"` suffices. When a script needs to read **multiple sources simultaneously**, you can open a dedicated file descriptor (a Bash feature):

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}

# Bash allocates a free descriptor and stores its number in fd.
if ! exec {fd}< "$input_file"; then
  printf 'ERROR: cannot open %s\n' "$input_file" >&2
  exit 2
fi

count=0
while IFS= read -r -u "$fd" line || [[ -n "$line" ]]; do
  ((count += 1))
done

exec {fd}<&-
printf 'read %d lines\n' "$count"
```

`read -u "$fd"` reads from the opened descriptor instead of default stdin. `exec {fd}<&-` closes the descriptor after use.

**Do not copy verbatim to POSIX `sh`:** dynamic `{fd}` allocation and `read -u` are Bash features. For multiple simple files, two separate `while ... done < file` loops can be easier to read than manual descriptor management.

### 6.1. Using a Descriptor Does Not Change Record Size

Even when reading through a separate descriptor, `read` still allocates a variable holding **the entire current line**. For hundreds of megabytes of data with no newlines, this is not a block-bounded memory model.

## 7. POSIX `sh`: Reading Lines Without Bash Features

If you must support `/bin/sh` (not just Bash), you can write:

```sh
#!/bin/sh

input_file=${1:-./events.log}

if [ ! -f "$input_file" ] || [ ! -r "$input_file" ]; then
  printf 'ERROR: input not readable: %s\n' "$input_file" >&2
  exit 2
fi

count=0

while IFS= read -r line || [ -n "$line" ]; do
  count=$((count + 1))
done < "$input_file"

printf 'Read records: %s\n' "$count"
```

Key points:

- `IFS= read -r` preserves significant spaces and backslashes in data.
- `[ -n "$line" ]` handles a final line missing a newline, using POSIX test syntax.
- `done < "$input_file"` avoids variable-scoping traps inside pipeline loops.
- `count=$((count + 1))` uses POSIX arithmetic expansion instead of `(( ... ))`, which is specific to Bash/Ksh.
- Avoid `[[ ... ]]`, `read -d`, `read -u`, or `PIPESTATUS` when targeting POSIX `sh`.

**Limitation:** Shell loops are often ill-suited for complex byte-level manipulation or files with substantial binary content. Line-based reading works best with valid text in the expected encoding.

## 8. Prefer Streaming Utilities Over Bash Loops When Possible

Every loop iteration in Bash incurs command-interpretation overhead. When the problem is **filtering, selecting fields, or aggregating**, compiled utilities are usually cleaner and faster.

### 8.1. `grep` Filtering Directly from a File

```bash
grep ' ERROR ' ./events.log
```

It typically streams data incrementally and prints matching lines without loading every line into a shell array. When piping:

```bash
grep ' ERROR ' ./events.log | wc -l
```

remember `grep` returns `1` when zero lines match. With `pipefail` enabled in Bash, the whole pipeline can report status `1` even though a count of `0` is normal. Understand the program's exit-code contract rather than blindly turning off `pipefail`.

### 8.2. `awk` Counting and Processing Records in One Pass

```bash
awk '/ ERROR / { error_count++ }
     END { printf "Errors: %d\n", error_count+0 }' ./events.log
```

`awk` reads each record and maintains a single counter variable. For simple field splitting:

```bash
awk '{ print $1, $2 }' ./events.log
```

At the shell layer, the program receives a fixed `awk` expression and a filename. Inside `awk`, `$1` and `$2` are **fields of the current line**, not Bash variables. `awk`'s default field splitting uses whitespace and **is insufficient to parse quoted CSV**.

### 8.3. `sed` and `cut`

```bash
# Print only lines with ERROR label:
sed -n '/ ERROR /p' ./events.log

# Extract one field from TSV data:
cut -f 2 ./metrics.tsv
```

`cut -f 2` works when data strictly uses tabs as delimiters and requires no escaping or complex record parsing. It does not recognize that a tab might reside inside a quoted field under another convention.

### 8.4. `wc -l` Does Not Hold the Whole File, Yet Counts by Specific Rules

```bash
wc -l < ./events.log
```

`wc -l` counts newline characters in the input stream. It can handle huge files in tiny memory, yet **does not necessarily count a final line missing a newline as a record**. If your contract defines records separated by newlines where the last record may lack a terminator, pick a method matching that contract rather than trusting the command name alone.

## 9. PowerShell: `Get-Content` Differs from `Get-Content -Raw`

In PowerShell, `Get-Content` can emit lines one-by-one into the pipeline, whereas `-Raw` creates one large string containing the entire file text.

```powershell
# Read and process line-by-line:
Get-Content -LiteralPath '.\events.log' |
    ForEach-Object {
        if ($_ -like '* ERROR *') {
            Write-Output $_
        }
    }

# Caution on large files: holds entire text in a single string.
$allText = Get-Content -LiteralPath '.\events.log' -Raw
```

`ForEach-Object` receives the current line object in `$_`, enabling incremental filtering or transformation. Conversely, `-Raw` typically scales RAM with the decoded text size.

Another trap is **collecting pipeline output into an array**:

```powershell
# Can consume large RAM by retaining every line:
$allLines = @(Get-Content -LiteralPath '.\events.log')

# Collect statistics more compactly:
$stats = Get-Content -LiteralPath '.\events.log' |
    Where-Object { $_ -like '* ERROR *' } |
    Measure-Object

Write-Output ("Matching lines: {0}" -f $stats.Count)
```

`Measure-Object` consumes matching lines incrementally and outputs a stats object without retaining every line. **A streaming reader does not guarantee every downstream stage keeps RAM low**: `Sort-Object`, `Group-Object`, or array assignment can still buffer all items.

### 9.1. Mind Encoding

`Get-Content` decodes bytes into characters. PowerShell 7 and Windows PowerShell 5.1 have **different encoding defaults** for files without a BOM. When a file is known to be UTF-8, specify it explicitly:

```powershell
Get-Content -LiteralPath '.\events.log' -Encoding UTF8 |
    ForEach-Object { $_ }
```

Do not treat this as universal for every file: if the file uses a different encoding, know the actual encoding to avoid data corruption.

## 10. `Get-Content -ReadCount`: Batching Reads to Balance Overhead

In PowerShell, `-ReadCount` specifies how many lines are read into a batch before passing down the pipeline. Default one-by-one streaming is intuitive but can incur substantial PowerShell pipeline invocation overhead.

```powershell
$total = 0
$errors = 0

Get-Content -LiteralPath '.\events.log' -ReadCount 500 -Encoding UTF8 |
    ForEach-Object {
        # Each batch contains lines from Get-Content.
        foreach ($line in $_) {
            $total++
            if ($line -like '* ERROR *') {
                $errors++
            }
        }
    }

Write-Output ("Total={0}; Errors={1}" -f $total, $errors)
```

`500` is only a starting example for benchmarking. Larger batches reduce pipeline overhead at the cost of higher memory use, especially when lines are very long.

| Usage | Behavior | Consequence |
| --- | --- | --- |
| `Get-Content path` | Emits lines individually to pipeline | Easy incremental filtering and transformation |
| `Get-Content -ReadCount 500` | Splits into 500-line batches | Balances batch size and pipeline overhead |
| `Get-Content -ReadCount 0` | Reads all lines as one batch | Unsuitable when avoiding holding large files in memory |
| `Get-Content -Raw` | One string with entire file | Requires RAM proportional to file content |
| `@(Get-Content path)` | Collects all results into an array | Collection step can consume large RAM |

There is no universally “correct” batch size. Measure with your target PowerShell version, disk type, encoding, and real data.

## 11. .NET `StreamReader` and `File.ReadLines`

When you need explicit control over file open/close timing or want to avoid pipeline object overhead, PowerShell can use .NET's `System.IO.StreamReader`.

```powershell
$inputPath = '.\events.log'

if (-not (Test-Path -LiteralPath $inputPath -PathType Leaf)) {
    throw "File not found: $inputPath"
}

$reader = [System.IO.StreamReader]::new($inputPath)
$total = 0
$errors = 0

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        $total++
        if ($line.Contains(' ERROR ')) {
            $errors++
        }
    }
}
finally {
    $reader.Dispose()
}

Write-Output ("Total={0}; Errors={1}" -f $total, $errors)
```

`ReadLine()` returns a string without its newline, or `$null` at EOF. **An empty line** returns `''`, distinct from `$null`, so this condition does not skip blank lines. `finally` releases the handle even if processing fails midway.

`StreamReader` decodes bytes into text. To specify an encoding explicitly:

```powershell
$utf8 = [System.Text.Encoding]::UTF8
$reader = [System.IO.StreamReader]::new($inputPath, $utf8)

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        if ($line.Contains(' ERROR ')) {
            Write-Output $line
        }
    }
}
finally {
    $reader.Dispose()
}
```

This emits only matching lines without retaining the whole file. Still, **if a downstream caller collects all emitted lines into an array, the memory benefit can be lost**.

### 11.1. `ReadLines` Is Lazy; `ReadAllLines` Is Eager

```powershell
$count = 0

foreach ($line in [System.IO.File]::ReadLines('.\events.log')) {
    if ($line.Contains(' ERROR ')) {
        $count++
    }
}

Write-Output ("Error count: {0}" -f $count)
```

`File.ReadLines` returns an enumerable that reads lazily as the loop iterates. Conversely, `File.ReadAllLines` constructs **a full array of all lines** before returning.

Distinguish **`foreach` over a lazy .NET enumerable** from `foreach` over an array already built with `@(Get-Content ...)`. The loop syntax looks identical, yet **whether the data source eagerly buffers** determines RAM consumption.

## 12. When Files Are Binary Data: Reading by Byte Chunks

`read` in Bash and `Get-Content` in PowerShell are convenient for **line-delimited text**. However, an archive, image, compressed file, or binary protocol can contain NUL bytes and arbitrary newlines. Reading line-by-line can force a program to buffer a massive record or **corrupt byte meanings** through text decoding.

When exact byte processing is required, use an API that reads **fixed-size chunks**. PowerShell/.NET read-only example counting bytes without altering the file:

```powershell
$path = '.\archive.bin'

$stream = [System.IO.File]::OpenRead($path)
[byte[]] $buffer = [byte[]]::new(65536)
[long] $totalBytes = 0

try {
    while (($count = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
        $totalBytes += $count
        # Only the first $count bytes of $buffer are newly read data.
    }
}
finally {
    $stream.Dispose()
}

Write-Output ("Total bytes read: {0}" -f $totalBytes)
```

Explanation:

- `buffer` has a fixed size of **65,536 bytes (64 KiB)**; it does not grow with file size.
- A single `Read` call may return **fewer bytes** than the buffer length even before EOF. Keep looping until `Read` returns `0`.
- When processing each chunk, inspect only the **first `count` bytes**; the remainder of `buffer` may contain leftover bytes from a previous read.
- If the format contains records **spanning two chunks**, retain the incomplete trailing fragment and prepend it to the next chunk.
- `finally` closes the file even if processing fails.

This byte-counting snippet mainly illustrates the streaming API. If you only want **file size**, reading metadata `(Get-Item -LiteralPath $path).Length` is usually preferable to reading the entire file.

### 12.1. Bash and the NUL Byte

Bash cannot store NUL bytes inside a shell string variable while keeping binary data intact. Avoid patterns like `data=$(cat archive.bin)` or reading binary files with `while read` and rewriting them. To copy bytes intact, use appropriate binary tools or APIs, such as `cp` when the goal is simply copying files.

When parsing a binary protocol, use a programming environment with **byte buffers** and explicit format libraries rather than forcing raw bytes into text “lines”.

## 13. Line-Based Streaming Is Valid Only When the **Data Format** Matches

A text file that looks multi-line does not guarantee **each line equals one business record**.

| Format | Can each line be processed as one record? | Notes |
| --- | --- | --- |
| Plain log: one event per line | Usually yes | Watch out for multi-line stack traces |
| JSON Lines / NDJSON | Yes, by contract each line is one JSON value | Requires a JSON parser validating each record |
| Standard CSV | **Not always** | Quoted fields can contain newlines |
| Giant JSON array | **Not simply** | One object/array can span multiple lines |
| XML | Cannot rely on newlines alone | Needs event/SAX-style parser for large files |
| Simple TSV | Yes if contract forbids tabs/newlines inside fields | Does not apply to all TSV variants |
| Binary / compressed files | No | Must use bytes/chunks and matching parsers |

### 13.1. JSON Lines: Processing One Record at a Time

Example `events.jsonl`:

```json
{"level":"INFO","message":"started"}
{"level":"ERROR","message":"connection failed"}
{"level":"INFO","message":"finished"}
```

With `jq` installed:

```bash
jq -c 'select(.level == "ERROR")' ./events.jsonl
```

`jq` reads consecutive JSON values, filters them, and prints matching objects. Note that **each individual JSON value** can still be large, so document-by-document streaming does not guarantee constant memory if one line holds a massive object.

For a **single huge JSON array**, you may need a streaming parser mode like `jq --stream` or an incremental parser in a programming language. Never split JSON by newlines assuming each line is a valid object.

### 13.2. CSV: Do Not Naively Split by Comma

CSV can contain:

```csv
id,note
1,"hello, world"
2,"first line
second line"
```

Row `2` spans **two physical lines**. The Bash pattern:

```bash
# NOT a general-purpose CSV parser:
while IFS=, read -r id note; do
  printf 'id=%s note=%s\n' "$id" "$note"
done < ./sample.csv
```

does not properly handle CSV quotes, commas inside fields, or multi-line records.

In PowerShell, use a dedicated CSV parser:

```powershell
Import-Csv -LiteralPath '.\sample.csv' |
    ForEach-Object {
        Write-Output ("id={0}; note={1}" -f $_.id, $_.note)
    }
```

`Import-Csv` understands CSV structure as supported by the cmdlet and emits objects into the pipeline. Still, verify encoding, delimiter, and behavior on complex records in the target PowerShell version. For specialized or massive CSVs, consider a streaming parser with explicit memory and record limits.

### 13.3. Unicode, CRLF, and Files Not Ending in a Newline

In Bash, `read -r` splits lines on LF (`\n`); on CRLF files, CR (`\r`) may remain **at the end of `line`**. When a file is known to be CRLF and you intentionally want to strip one trailing CR per line:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  # Strip only a single trailing CR, if present:
  line=${line%$'\r'}
  printf '%s\n' "$line"
done < ./windows-lines.txt
```

This is a **data-transformation decision**, not a mandatory step for every file. If a trailing CR is meaningful data, do not strip it automatically.

For UTF-8 files, PowerShell and .NET must decode with the appropriate encoding. If the leading bytes are a BOM, tools may handle it specially; if the file uses a different encoding from what was assumed, output can corrupt even if the streaming algorithm itself is spotless.

## 14. Continuously Appended Files: `tail -f`, `tail -F`, `-Wait`

Streaming is also useful when the source is not a file “read until EOF and exit”, but a **log actively being appended to**.

On Unix:

```bash
tail -f ./service.log
```

`tail -f` prints the trailing lines and watches for new data; it usually **keeps running** until stopped rather than terminating at EOF like standard file reads.

On systems with GNU `tail`:

```bash
tail -F ./service.log
```

`-F` follows the file by name across log rotation or file replacement; this is **not a mandatory POSIX option** on every Unix system.

In PowerShell:

```powershell
Get-Content -LiteralPath '.\service.log' -Tail 20 -Wait
```

`-Tail 20` grabs the last 20 lines, and `-Wait` continues watching for appended data when supported by the provider and PowerShell version.

**Do not run unbounded watch commands like these inside a CI job expected to finish** without explicit stop conditions, timeouts, or process coordination. For actively written files, account for file rotation, incomplete record writes by the producer, and read consistency.

## 15. Buffering and Backpressure: Why Streaming Still Has Latency

A streaming pipeline does not necessarily display output **immediately** after every character written by the producer.

```text
File -> Producer -> Buffer -> Pipe -> Consumer -> Output
                         <----- backpressure -----
```

- **Buffering:** programs may accumulate bytes or lines before flushing. When stdout goes to a pipe or file instead of a terminal, some runtimes switch buffering modes.
- **Backpressure:** if the consumer processes slowly, the pipe fills up and the producer blocks on writes; this mechanism avoids unbounded buffering inside the pipe itself.
- **Overall throughput:** is normally limited by the slowest stage when stages depend directly on each other.
- **Record buffering:** even with a bounded pipe, a program inside a stage may buffer the entire dataset in its own memory, defeating system-wide RAM bounds.

For example, `grep ... | sort ...` may print nothing until `sort` has consumed enough input to sort. That is not a pipe bug; it is an algorithmic requirement of sorting.

Buffering controls like `stdbuf` (GNU coreutils) or program-specific flush flags can reduce latency on some systems. Yet **not every tool uses stdio**, so do not assume `stdbuf` works for every program, and avoid relying on it in cross-platform scripts without verification.

## 16. Error-Controlled Bash Streaming Pattern for CI/CD

Example: a job must **count error lines and save the summary**, without publishing an incomplete output file as a confirmed result.

When only counting lines labeled ` ERROR `, avoid loading the file into an array:

```bash
#!/usr/bin/env bash
set -o pipefail

input_file=${1:-./events.log}
output_file='./error-summary.txt'
error_file='./error-summary.stderr.log'

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'ERROR: missing or unreadable input: %s\n' "$input_file" >&2
  exit 2
fi

# Each output file will be created or overwritten.
if awk '
    / ERROR / { errors++ }
    END { printf "Error records: %d\n", errors+0 }
' "$input_file" > "$output_file" 2> "$error_file"; then
  printf 'Summary saved: %s\n' "$output_file"
else
  status=$?
  printf 'ERROR: streaming job failed (status=%d)\n' "$status" >&2
  printf 'Diagnostics: %s\n' "$error_file" >&2
  exit "$status"
fi
```

Meaning:

1. `awk` reads records and keeps one counter; memory does not grow with **total line count** because it does not store records.
2. `> "$output_file"` saves only the summary stdout, while `2> "$error_file"` captures diagnostic stderr.
3. `if ...; then ... else status=$?` preserves the processing step's exit code. Never use `if ! command; then status=$?` to grab the original code, because `!` inverts the status.
4. If the data-reading command fails, the output file may have been created or partially written. This pattern emits an explicit failure so CI does not treat that file as an approved artifact.
5. `set -o pipefail` prepares the script for pipelines; this `awk` step alone has no pipe, so the option **does not directly alter `awk`'s exit code**.

In systems requiring reliable artifact publishing, consider a **safely created temporary filename**, validate contents, and only promote to the final path after success. Never construct `output_file` from arbitrary user input without controlling location and permissions.

### 16.1. When a Pipeline Is Actually Used, Mind `pipefail`

```bash
(
  set -o pipefail

  if grep ' ERROR ' ./events.log | awk 'END { print "Completed filter" }'; then
    printf 'Pipeline reported success\n'
  else
    code=$?
    printf 'Pipeline failed with status %s\n' "$code" >&2
  fi
)
```

This pattern **illustrates exit codes**, not the best way to count errors. `grep` typically returns `1` on zero matches, so `pipefail` can mark the pipeline failed even when “zero error lines” is a normal state. For counting, a **single `awk` stage** as shown earlier is simpler.

### 16.2. Do Not Use `cat` and Command Substitution to Load Large Files

Patterns that grow memory with file size:

```bash
# Avoid on large files:
# all_text=$(cat "$input_file")
# mapfile -t all_lines < "$input_file"
# readarray -t all_lines < "$input_file"
```

`$(cat ...)` creates a huge string, and `mapfile`/`readarray` without chunking collect many lines into an array. They are syntactically valid, yet **unsuitable when trying to avoid loading entire files**.

Global-computation commands like `sort` can also consume large memory or temp files. Inspect the **entire pipeline**, not just the first command.

## 17. When Processing Filenames, Do Not Confuse “Data Lines” with “Pathnames”

If the task is **iterating over many files**, reading `ls` output line-by-line is usually unsafe. Unix filenames can contain spaces and newlines; a file with a newline in its name easily splits into fake “filename lines”.

Example to **avoid**:

```bash
# Do not use ls output as a filename protocol:
# ls ./archive | while IFS= read -r name; do ...; done
```

With Bash and `find` supporting `-print0`, use NUL bytes to delimit filenames:

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'File: %s\n' "$path"
done
```

- `-print0` emits each filename delimited by NUL rather than newline.
- Bash's `read -r -d ''` uses NUL as the delimiter.
- `"$path"` preserves filenames containing spaces, wildcards, or newlines when passed to downstream commands.
- This uses **Bash + `-print0`-capable `find`**, not pure POSIX `sh`.
- A `while` loop behind a pipe usually runs in a Bash subshell, so counters modified inside should not be assumed visible outside the loop.

**Logging note:** `printf 'File: %s\n' "$path"` prints literal newlines if a filename contains a newline; the log is human-readable text, **no longer a format that can be accurately parsed back into filenames**. When serializing paths for automated handling, continue using safe delimiters or a structured format with explicit escaping.

## 18. Cases Where Line-Based Reading Can Fail by Design

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Script runs out of RAM despite `while read` | Single line is huge or data accumulates in an array | Cap record size; switch to chunked/streaming parser |
| Bash variable vanishes after `cat file \| while` | Loop runs in a pipeline stage/subshell | Use `done < file` when reading directly from a file |
| Final line is dropped | File lacks a trailing newline | Use `read ... \|\| [[ -n "$line" ]]` |
| Leading/trailing spaces altered | Missing `IFS=` or unquoted expansion | Use `IFS= read -r` and `"$line"` |
| Backslashes altered | Missing `-r` | Use `read -r` |
| Wrong record count | `wc -l` counts newlines, not every logical record | Define record and final-line rules clearly |
| Program mis-parses CSV | Fields contain quoted commas/newlines | Use a compliant CSV parser |
| JSON parse error | File is not JSONL, or one object spans multiple lines | Use a proper streaming JSON parser |
| PowerShell still consumes high RAM | Using `-Raw`, `ReadCount 0`, `@(...)`, `Sort-Object`, or collecting results | Drop collection steps where possible; choose bounded batches |
| PowerShell corrupts characters | Encoding mismatch | Determine BOM/encoding and specify explicitly |
| Producer fails yet pipeline returns 0 | Default pipeline exit code belongs to final command | Use `pipefail` and inspect per-stage statuses |
| `head` breaks a `pipefail` pipeline | Producer hits SIGPIPE because consumer closed early | Clarify intentional early stop vs error policy |
| Reading binary loses bytes | Using text APIs on files with NUL/arbitrary bytes | Read via byte buffers and binary parsers |
| Log tailing never finishes | `tail -f` or `-Wait` waits indefinitely for new data | Add stop conditions/timeouts |
| Output stalls for a period | Buffering or consumer needs whole dataset | Inspect each stage and flush behavior |

### 18.1. Streaming Does Not Protect Against All Race Conditions

A file can be **modified, truncated, rotated, or deleted** after a script checks permissions and before or while reading. When a file is a critical data source:

- Run against snapshots or inputs with controlled lifecycles.
- Distinguish true EOF from the writer pausing briefly.
- Check I/O errors instead of merely “reading until the loop ends”.
- When integrity matters, verify trustworthy digests/metadata or checksum-backed protocols as required.
- Never treat “finished reading” as proof content did not change mid-read.

In systems needing strong data consistency, use snapshots or transactions appropriate to the data source; a plain shell loop cannot provide such consistency.

## 19. How Do You Measure Streaming Effectiveness?

Do not evaluate purely by gut feel (“feels fast”) or file size alone. When comparing reading methods:

1. Use the **exact same dataset** and business output.
2. Measure **wall time**, CPU utilization, peak memory, and I/O with suitable tools.
3. Run multiple times under equivalent conditions; filesystem page caches can make later runs faster.
4. Test files with extremely long lines, Unicode characters, blank lines, and final lines without newlines.
5. Confirm the processor actually **consumes all data**; an early-exiting command may look fast while failing requirements.
6. Set **data and resource limits** if streams can run indefinitely or records have unbounded length.

On Bash/Unix, you can start with `time` to observe elapsed time:

```bash
time awk '/ ERROR / { n++ } END { print n+0 }' ./events.log
```

`time` reports timing per the shell/tool used; it does not fully measure **peak memory**. In PowerShell:

```powershell
Measure-Command {
    Get-Content -LiteralPath '.\events.log' |
        Where-Object { $_ -like '* ERROR *' } |
        Measure-Object |
        Out-Null
}
```

`Measure-Command` measures execution duration of the block, **not peak RAM**. In CI systems, pair with platform process-monitoring tools to inspect real memory, CPU, and disk reads.

### 19.1. Streaming Is Not Always the Best Choice

Loading everything can make sense when files are small, require repeated random access, or need global computations like full sorting. Streaming shines when records are processed fairly independently, early feedback matters, or file sizes are huge/unbounded.

A useful design rule: **size in-RAM structures according to the output you need**, not the source file size. If you only need a count, keep a counter; for top 10, keep a top-10 structure; for global sorting, external-memory algorithms/temp files may be necessary.

## 20. CMD on Windows: Options and Limitations

In Command Prompt, `type` sends file contents to stdout:

```bat
type "C:\Logs\events.log"
```

Example filtering with `findstr`:

```bat
findstr /C:" ERROR " "C:\Logs\events.log"
```

These commands can stream for simple display/filtering tasks, yet **CMD has no `while IFS= read -r` equivalent to Bash**.

In batch scripts, `for /f` can read text line-by-line:

```bat
@echo off
for /f "usebackq delims=" %%L in ("C:\Logs\events.log") do (
  echo(%%L
)
```

**Important limitations:** `for /f` normally skips blank lines and strips lines starting with the `eol` comment character; in addition, it has line-length limits, encoding limitations, and variable-expansion quirks. Thus, do not view it as a parser that **preserves every line intact** or handles arbitrary large files well.

For diverse text processing on Windows, PowerShell and .NET APIs offer much clearer record, encoding, and error control. When porting a Bash script to CMD, **redesign** it instead of mechanically translating syntax.

## 21. Safe Practice Exercises and Answers

The following examples assume test data files exist at the stated paths. They **do not modify input files**; for very large files, avoid printing every line to the terminal to save time.

### Exercise A — Spot What Causes Full Loading

```bash
all_text=$(cat ./events.log)
printf 'length=%s\n' "${#all_text}"
```

**Question:** Is this streaming?

**Answer:** No. `$(cat ...)` holds the entire stdout in a shell variable; memory can scale with file size. To count errors, switch to `awk` or incremental processing.

### Exercise B — Properly Reading a Final Line Missing a Newline

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '<%s>\n' "$line"
done < ./events.log
```

**Answer:** the `|| [[ -n "$line" ]]` clause allows processing a non-empty final line missing a newline. `IFS=` preserves whitespace and `-r` preserves backslashes.

### Exercise C — Why Does the Counter Stay Unchanged After the Loop?

```bash
count=0
cat ./events.log | while IFS= read -r line; do
  ((count += 1))
done
printf 'count=%s\n' "$count"
```

**Answer:** In standard Bash, `while` is a pipeline stage running in its own environment/subshell; `count` in the parent shell may remain `0`. Use `done < ./events.log` when reading directly from a file.

### Exercise D — Counting Errors Without Building an Array

```bash
awk '/ ERROR / { n++ } END { print n+0 }' ./events.log
```

**Answer:** `awk` scans records and maintains variable `n`, without storing every line. If the file is unreadable, check the exit code rather than only the printed number.

### Exercise E — PowerShell: Distinguishing `-Raw`

```powershell
Get-Content -LiteralPath '.\events.log' |
    Where-Object { $_ -like '* ERROR *' } |
    Measure-Object
```

**Answer:** the pipeline can process incrementally and keep statistics. Adding `-Raw` causes `Get-Content` to produce one large string, changing the data unit and memory footprint.

### Exercise F — PowerShell: Lazy Enumeration

```powershell
foreach ($line in [System.IO.File]::ReadLines('.\events.log')) {
    if ($line.Contains(' ERROR ')) {
        Write-Output $line
    }
}
```

**Answer:** `ReadLines` iterates line-by-line lazily, unlike `ReadAllLines` which collects the full array first. Emitted results could still be collected if a downstream caller buffers them.

### Exercise G — Why Must Chunk Reading Use `count`?

```powershell
$count = $stream.Read($buffer, 0, $buffer.Length)
```

**Answer:** a read call can return **fewer** bytes than the buffer length; only the first `count` bytes are newly read data. The remainder of the buffer must not be treated as new data. This snippet only illustrates the semantics once `stream` and `buffer` exist.

### Exercise H — CSV File with One Record Spanning Two Lines

```csv
id,note
1,"hello"
2,"line one
line two"
```

**Answer:** counting physical lines does not equal counting CSV records. Use a CSV parser that understands quoted fields and internal newlines.

### Exercise I — Does an Actively Written File Have a Fixed EOF?

```bash
tail -f ./service.log
```

**Answer:** `tail -f` can wait indefinitely for new lines without exiting after reading existing data. A separate stop mechanism is needed if run in CI.

### Exercise J — Is the Whole Pipeline Streaming?

```bash
grep ' ERROR ' ./events.log | sort | uniq -c
```

**Answer:** data flows through the pipe, yet `sort` may need RAM or temporary files for global sorting. Inspect **every stage** before concluding peak RAM stays small.

### Exercise K — Filenames Containing Newlines

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf '%s\n' "$path"
done
```

**Answer:** `-print0` and `read -d ''` separate filenames by NUL rather than newline. However, `printf` in the example prints names as plain text, so it cannot be parsed back reliably if a name contains a newline. For machine consumers, use a format with clear delimiters/escaping.

## 22. Self-Check Questions

1. **How does streaming differ from reading everything at once?** It processes data incrementally without holding the entire file in RAM simultaneously.
2. **Can we claim streaming is always faster?** No; it primarily bounds RAM and latency, while speed depends on I/O, overhead, and algorithms.
3. **In Bash, why use `IFS= read -r`?** To preserve leading/trailing whitespace on lines and prevent `read` from treating backslashes as escapes.
4. **How is a final line without a newline handled?** Use `read -r line || [[ -n "$line" ]]` in Bash.
5. **Why can `cat file | while read` lose a counter after the loop?** The `while` loop usually runs in a pipeline stage/subshell.
6. **When reading an existing file, what is the simplest way to keep variables after the loop?** `while ...; do ...; done < "$file"`.
7. **Does `wc -l` count a final line missing a newline?** It counts newline characters, so it may omit a final line lacking a newline.
8. **Does `mapfile -t all < file` always use little RAM?** No; collecting the whole file into an array grows RAM with data size.
9. **Does a pipeline containing `sort` definitely use constant memory?** No; global sorting can require RAM and temporary files.
10. **What exit code can `grep` return when nothing matches?** Normally `1`; with `pipefail`, note that this can be a normal case.
11. **What data type does PowerShell `Get-Content -Raw` produce?** Usually one string containing the entire text of the file.
12. **What does `Get-Content -ReadCount 500` do?** Transfers data in batches of lines to balance pipeline overhead and memory.
13. **In PowerShell, is `$rows = @(Get-Content ...)` still pure streaming?** No; results are collected into an array.
14. **How does `File.ReadLines` differ from `ReadAllLines`?** `ReadLines` is lazy/incremental; `ReadAllLines` returns the full array of lines.
15. **What does `StreamReader.ReadLine()` return at EOF?** `$null`; a blank line is an empty string, not `$null`.
16. **Why use `finally` when opening files via .NET?** To release the file handle even if processing throws an exception.
17. **When reading chunks, can you treat the whole buffer as newly received data?** No; only the byte count returned by `Read` is new.
18. **Should binary files be read through Bash variables?** No; NUL bytes and encodings make string variables unsafe for binary data.
19. **Do JSONL and large JSON arrays share the same line-by-line processing?** No; JSONL typically has one JSON value per line, whereas an array is one large structure that can span multiple lines.
20. **Does CSV guarantee one record equals one physical line?** No; fields can contain quoted newlines.
21. **Does `tail -f` stop automatically at the current EOF?** No; it waits for new data until stopped.
22. **What is backpressure?** A slow consumer causes the producer to wait when buffers/pipes fill up, avoiding unbounded buffering inside the pipe.
23. **Does the existence of an output file prove a job succeeded?** No; a program may have written partial data before failing.
24. **When debugging large files, what should you inspect besides runtime?** Peak RAM, CPU, I/O, exit codes, record accuracy, and edge cases.

## 23. Implementation Checklist for Production Scripts

- [ ] Identified whether data is **line-based text, JSONL, CSV, JSON array, XML, or binary**?
- [ ] Determined maximum **line/record/chunk size** and how oversized records are handled?
- [ ] Used streaming tools like `grep`/`awk`/`sed`/`wc` instead of storing whole files in variables where possible?
- [ ] In Bash, used `IFS= read -r` and properly handled a final line missing a newline?
- [ ] Quoted paths, preserved whitespace/backslashes, and avoided unintended globbing?
- [ ] Avoided pipeline-stage variable-scoping traps in `while` loops?
- [ ] When targeting POSIX `sh`, avoided Bash-only syntax?
- [ ] In PowerShell, avoided `-Raw`, `ReadCount 0`, and `@(...)` when whole-file retention is unnecessary?
- [ ] When using `StreamReader`/`FileStream`, released handles via `finally`/`Dispose`?
- [ ] Specified encoding, BOM, CRLF, and trailing-newline policies?
- [ ] For complex CSV/JSON/XML, used language-appropriate parsers instead of manual line splitting?
- [ ] Evaluated **buffering/collecting** stages like `sort`, `Group-Object`, or large array variables?
- [ ] Considered buffering, backpressure, latency, and termination rules for unbounded streams?
- [ ] When using Bash pipelines, checked `pipefail` and tool-specific exit codes?
- [ ] Separated data stdout from error stderr when producing machine-readable output?
- [ ] Protected log files, output paths, secrets, and partial files on failure?
- [ ] Checked permissions, files changing mid-read, and consistency requirements for critical data?
- [ ] Tested with realistic data sizes, edge-case records, and exact target CI runner/container/PowerShell/Bash versions?

**Remember:** Streaming file reads handle large datasets by **reading one piece, processing it, and moving on**, instead of keeping the whole file in memory. In Bash, prefer `while IFS= read -r line ... done < "$file"` or tools like `awk`/`grep` for line-based tasks; in PowerShell, use `Get-Content` pipelines, tuned `-ReadCount`, `StreamReader`, or byte buffers matched to the format. Streaming truly saves RAM only when **the entire processing chain** avoids collecting everything, and is truly safe only when you control **encoding, record boundaries, I/O errors, exit codes, and partial outputs**.
