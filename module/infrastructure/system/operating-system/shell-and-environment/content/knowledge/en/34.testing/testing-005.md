# Testing Data with Newlines and Argument Boundaries

## 1. Why test newlines and arguments separately?

A script reads a CSV file, processes each line, and invokes another program. On the author's machine, the file has only short lines with no special whitespace; the script works. In CI, the input contains blank lines, leading/trailing spaces, CRLF, Unicode characters, and a final line without a trailing newline, and the output breaks. Worse, a path like `reports/final report.csv` gets split into two arguments because quotes were omitted.

These are two related yet distinct problem areas:

- **Data with newlines** is content transmitted via files, stdin, stdout, or a string. We must know exactly which bytes act as delimiters, what blank lines mean, and whether a final line without a trailing newline is preserved.
- **Argument boundaries** are how a command receives multiple distinct values as process arguments. A single argument can contain spaces, tabs, or newlines; those characters do not automatically create a new argument. However, a shell can accidentally split one value into multiple arguments if an expansion is unquoted.

The lesson **"Testing Data with Newlines and Argument Boundaries"** belongs to the **Testing** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module builds mastery of shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, scripts, processes, and differences between Bash and PowerShell for safe, testable automation.

After this lesson, you will be able to:

1. Distinguish byte streams, text lines, record delimiters, and process arguments.
2. Create exact fixtures for LF, CRLF, blank lines, whitespace, Unicode, and files lacking a trailing newline.
3. Write line-reading loops in POSIX `sh`/Bash that preserve spaces and the final line.
4. Use `"$@"`, Bash arrays, and argument lists to keep argument boundaries intact.
5. Understand the limits of command substitution, shell variables, NUL bytes, and line-by-line file reading.
6. Test PowerShell, CMD, and native executables with inputs containing whitespace or newlines.
7. Design test harnesses verifying argument counts, values, raw bytes, stdout/stderr, and exit status.

**Core mindset:** A command line is a structure consisting of an executable and separate arguments; a file or stream is a byte sequence with framing/splitting rules. Never infer the structure of one from how the other renders in a terminal.

## 2. Three layers to keep separate: shell text, `argv`, and byte streams

When you type a command, the shell reads **source text**, interprets quoting/expansion/redirection, and spawns a process with an executable and an argument list. Once running, stdin/stdout/stderr are byte streams or runtime-managed data channels. A newline inside an argument does not become an `argv` delimiter; a space inside a file does not automatically create a process argument.

```mermaid
flowchart TD
    A["Command text in shell"] --> B["Parsing + quoting + expansion"]
    B --> C["Executable + argv[0..n]"]
    C --> D["Process"]
    D <--> E["stdin: byte stream"]
    D --> F["stdout: byte stream"]
    D --> G["stderr: byte stream"]
    H["File: bytes + encoding + newline convention"] --> E
    F --> I["File / pipe / consumer"]
```

POSIX shell example:

```sh
report='final report.csv'
some-tool --input "$report"
```

Here the shell produces one argument valued `final report.csv` for the `--input` option and one argument for `--input` itself. Removing the quotes:

```sh
some-tool --input $report
```

causes the shell to perform **word splitting** and **pathname expansion**, splitting the filename or expanding wildcards. Exact interpretation depends on the shell; this is typical POSIX shell/Bash behavior.

### 2.1. Newlines in data are not newlines in command source

A variable value can contain newlines:

```sh
message='first line
second line'
some-tool "$message"
```

When properly quoted, the process receives **one argument** containing a newline inside. A terminal may display that argument across two lines, yet the argument count stays unchanged.

### 2.2. A process does not receive a "command string" the way you see it on screen

On POSIX, a process receives an array of arguments, each element a byte string per system conventions, NUL-terminated at the API boundary. No NUL byte can appear inside an argument. On Windows, process creation typically passes a command-line string that the target program/runtime parses back into arguments; therefore, you must test both the caller and the executable's parser.

### 2.3. Three delimiters often confused

| Delimiter | Which layer? | Example |
|---|---|---|
| Space/tab in command source | Shell parser / word splitting | Splits words when unquoted |
| LF/CRLF in files | Text / record format | Separates lines |
| NUL between filenames in a stream | Record framing | `find -print0` on Unix |

Never use `cut -d ' '` to parse a command line already processed by a shell, and never use newline-based `read` to deduce `argv` boundaries.

## 3. Define the data contract before writing tests

A test is meaningful only when it specifies how input bytes are interpreted. Before picking tools, document:

- Encoding: UTF-8, UTF-8 BOM, UTF-16, or another encoding?
- Line endings: LF, CRLF, standalone CR, or multiple formats allowed?
- Blank lines: skipped, preserved, or treated as errors?
- Whitespace: are leading/trailing spaces preserved?
- Final line: is a trailing delimiter required or is EOF accepted right after the last character?
- Record format: plain text, CSV, JSON Lines, log, or binary?
- Arguments: count, order, empty arguments, embedded newlines, and end-of-options terminator.
- Output: newline convention, encoding, stdout/stderr, and exit codes.

### 3.1. Example contract for a line-counting tool

Suppose `count-records` accepts a text file and prints the number of valid records:

```text
Encoding: UTF-8 without BOM
Line endings: LF or CRLF
Empty line: counts as one record
Whitespace: preserve; do not trim
Final newline: optional
Embedded NUL: rejected
Argument contract: exactly one input path
Success: stdout contains one decimal integer + LF, exit 0
Failure: stdout empty, diagnostic on stderr, exit nonzero
```

This is an **example contract**, not the default behavior of `wc`, `awk`, or every CLI. If blank lines should be ignored or whitespace trimmed, document and test that explicitly.

### 3.2. Do not let tests guess semantics

If a test runs `wc -l` and treats its output as "line count", you have implicitly picked the rule **count LF bytes**. A four-record file whose final record lacks an LF yields `3`. If the contract counts logical records, use a parser that handles EOF at the end of the file.

### 3.3. Distinguish empty files, empty records, and empty arguments

- **Empty file:** a stream of 0 bytes.
- **Empty record:** two consecutive delimiters forming an empty record, or a trailing empty record depending on format.
- **Empty argument:** a process receiving an argument of length 0, such as POSIX `tool ""`.

These three cases are not equivalent. A test suite needs dedicated cases for each.

## 4. LF, CRLF, CR, and final lines without a newline

### 4.1. Which bytes represent a newline?

| Convention | Bytes (hex) | Common name |
|---|---|---|
| LF | `0A` | Unix/Linux, most modern text files |
| CRLF | `0D 0A` | Common Windows text files |
| CR | `0D` | Certain legacy formats/systems |

Never open a file in an editor and assume you know its bytes. Editors may auto-normalize line endings on open or save. Use byte-inspection tools like `od` or `xxd` when available, or byte-reading APIs.

### 4.2. Example of a multi-case fixture

```sh
printf 'alpha\n\nbeta\r\ngamma' > sample.txt
```

Expected bytes:

```text
61 6c 70 68 61 0a 0a 62 65 74 61 0d 0a 67 61 6d
6d 61
```

The fixture contains `alpha` terminated by LF, an empty line, `beta` terminated by CRLF, and `gamma` ending at EOF without a final delimiter.

### 4.3. `wc -l` counts newlines, not every definition of "record"

```sh
printf 'alpha\n\nbeta\r\ngamma' > sample.txt
wc -l < sample.txt
```

On the fixture above, `wc -l` counts three LF bytes. The file holds four logical records if the contract treats a final line without a newline as a record. Do not call this a bug in `wc`: the command is faithfully counting delimiters.

### 4.4. CRLF when read by POSIX shell

POSIX `read` splits on LF newlines. If input uses CRLF, the CR byte before LF remains at the end of the variable. When comparing strings, `beta\r` does not equal `beta`. Strip CR only if the contract accepts CRLF; never trim all whitespace to hide discrepancies.

### 4.5. A final line without a trailing newline must be tested

Many valid text files omit an LF after the last line. A loop written only as:

```sh
while IFS= read -r line; do
    process "$line"
done < "$input"
```

can skip the trailing content when `read` returns nonzero because EOF arrived before a delimiter. The standard pattern to retain the final portion is:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    process "$line"
done < "$input"
```

The second condition processes any remaining value read before EOF. This pattern fits **line-oriented text**; it does not solve NUL bytes, binary records, or arbitrary Unicode line separators.

### 4.6. Newline in content vs. delimiter?

A log file might define every LF as a record boundary; a JSON string can hold an escaped newline as the two bytes `\` and `n`, while pretty-printed JSON has formatting LFs. Never parse structured data by splitting on newlines if newlines can appear inside fields. Use a format-appropriate parser (CSV/JSON/JSONL) and test multiline fields when supported.

## 5. Create exact fixtures with `printf`, not the Enter key

To test newlines, you must know the exact bytes written. `echo` is a poor choice for exact fixtures because option handling and escape interpretation vary across implementations. POSIX `printf` has far more deterministic formatting.

### 5.1. Fixture with LF, blank line, and final line lacking LF

```sh
printf 'first\n\nlast' > fixture-lf.txt
```

This creates three records per a line-oriented contract: `first`, an empty record, and `last` at EOF. There are exactly two LF bytes in the file.

### 5.2. CRLF fixture

```sh
printf 'first\r\nsecond\r\n' > fixture-crlf.txt
```

These are two CRLF-terminated lines with a final delimiter. When read via POSIX `read`, CR remains at the end of each value; tests should assert this per contract.

### 5.3. Fixture with spaces, tab, and newline in one argument

```sh
value='leading and trailing '
value=$(printf '%s%s' "$value" 'spaces')
value=$(printf '%s\t%s' "$value" 'first-tab')
value=$(printf '%s\n%s' "$value" 'second-line')

some-tool "$value"
```

The argument is **one single value** containing spaces, a tab, and a newline. In automated tests, generate tabs via `printf '\t'` so editors cannot convert tabs to spaces.

### 5.4. Create byte files and inspect them with `od`

```sh
printf 'A\nB\r\nC\tD' > fixture.txt
od -An -tx1 fixture.txt
```

`od` prints hex bytes so you can verify `0a`, `0d 0a`, and `09`. `od` options/formatting can vary across implementations; if a test depends on exact `od` output, pin the utility version or use your chosen byte-inspection tool.

### 5.5. Do not let fixtures depend on editor line endings

Editors, Git checkouts, or generators can rewrite line endings. Generate fixtures via byte APIs/`printf` during test setup, or manage golden files with checksums/attributes. Verify actual bytes before running parsers.

## 6. Argument boundaries in POSIX `sh` and Bash

### 6.1. Quote each variable expansion

In POSIX `sh`/Bash, when passing variables as arguments:

```sh
input='reports/final report.csv'
pattern='two words'

some-tool --input "$input" --pattern "$pattern"
```

The shell preserves each quoted expansion as one word regardless of spaces, tabs, or newlines. Omitting quotes triggers word splitting and pathname expansion.

### 6.2. Difference between `"$@"` and `"$*"`

```sh
show_args() {
    printf 'argc=%s\n' "$#"
    for arg do
        printf '<%s>\n' "$arg"
    done
}

set -- 'two words' '' 'line one
line two'
show_args "$@"
```

- `"$@"` expands **each positional parameter as a separate argument**, preserving empty arguments.
- `"$*"` joins all positional parameters into **one single argument**, separated by the first character of `IFS`.
- Unquoted `$@` undergoes word splitting/globbing again.
- Unquoted `$*` also loses argument boundaries.

When writing a wrapper that forwards all arguments, use `some-tool "$@"`, never `some-tool "$*"`.

### 6.3. Forwarding arguments inside a function

```sh
run_report() {
    # Preserve every argument passed by the caller.
    report-tool "$@"
}

run_report --input 'final report.csv' --label ''
```

Functions receive their own positional parameters. `"$@"` is the key mechanism for writing safe wrappers and testing empty arguments.

### 6.4. Bash arrays store multiple structured arguments

```bash
input='final report.csv'
label='nightly run'
args=(--input "$input" --label "$label" '')

report-tool "${args[@]}"
```

`"${args[@]}"` expands each element into one argument, including empty elements. `"${args[*]}"` creates one single word inside double quotes. Indexed arrays are a Bash feature, not POSIX `sh`; for portable `sh`, use positional parameters (`set --`) or pass arguments through a function.

### 6.5. Testing empty arguments

A command:

```sh
tool alpha "" omega
```

has **three arguments** after the program name: `alpha`, empty string, `omega` — not two. Wrappers can accidentally drop empty arguments through default expansions, unquoted expansions, or command strings. Tests must verify both count and per-argument length.

### 6.6. Spaces, tabs, and newlines inside one argument

```sh
one='two words'
two='line A
line B'
three=$(printf 'tab\tinside')

tool "$one" "$two" "$three"
```

The process receives three arguments. The newline inside `"$two"` does not split the argument; neither does the tab inside `"$three"`. Output from `printf '%s\n'` can appear as multiple lines, which is why you need an **`argv` probe** that counts and encodes each element.

## 7. Build an `argv` probe to inspect exactly what the process receives

You cannot prove arguments are intact just by printing the command line. A probe should report **argument count, byte length, and exact bytes of each argument**. That prevents an embedded newline from looking like a new argument.

### 7.1. POSIX `sh` probe

Contents of `argv-probe.sh`:

```sh
#!/bin/sh
set -eu

printf 'argc=%s\n' "$#"
index=0
for arg do
    index=$((index + 1))
    printf 'arg[%s].bytes=' "$index"
    printf '%s' "$arg" | wc -c
    printf 'arg[%s].hex=' "$index"
    printf '%s' "$arg" | od -An -tx1
done
```

Example invocation:

```sh
probe='line one
line two'
sh ./argv-probe.sh 'two words' '' "$probe"
```

Expected:

- `argc=3`.
- First argument has the bytes of `two words`.
- Second argument has length 0.
- Third argument contains an LF byte between the two lines.

Hex formatting from `od` varies by implementation and locale; in CI, normalize output or use a byte probe controlled by the test suite.

### 7.2. Do not use `echo` as a probe

`echo` interprets options or backslash escapes differently across shells and utilities. Moreover:

```sh
printf '<%s>\n' "$arg"
```

still renders an embedded newline as a visual line break. That is output rendering, not an `argv` boundary. A probe should print **each argument by index** and encode its contents.

### 7.3. Testing arguments containing wildcards

```sh
mkdir -p lab
touch lab/a.csv lab/b.csv
pattern='lab/*.csv'

sh ./argv-probe.sh "$pattern"
```

When quoted, the process receives literal `lab/*.csv`. Unquoted, the shell expands it into two paths. Use a dedicated test directory like the example; never create fixtures in shared folders or where real data lives.

### 7.4. NUL delimiters for observing bytes without turning NUL into an argument

```sh
printf '%s\0' 'alpha' 'two words' '' | od -An -tx1
```

This **serializes an argument list** into a byte stream for a probe to read: NUL separates elements. It does not prove an argument itself can contain NUL; NUL is solely the external framing delimiter. POSIX process arguments cannot contain embedded NUL bytes.

## 8. Reading line by line in POSIX `sh`/Bash without losing data

### 8.1. `IFS= read -r` serves two jobs

- `IFS=` stops `read` from stripping leading/trailing IFS whitespace or splitting fields on `IFS`.
- `-r` stops `read` from treating backslashes as escapes or line continuations.

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'record: <%s>\n' "$line"
done < "$input"
```

This pattern preserves leading/trailing spaces and handles a final line lacking a trailing newline. It does not handle CRLF normalization or binary data automatically.

### 8.2. Why can `read line` drop whitespace?

By default, `read` uses `IFS` to split and trim input. To preserve text content accurately:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    process "$line"
done < "$input"
```

Do not set `IFS` to a comma to "split CSV" and assume quoted fields, embedded commas, or multiline fields will parse properly. CSV has its own quoting rules; use a CSV parser.

### 8.3. Blank lines and final lines

Fixture:

```sh
printf 'A\n\nC' > input.txt
```

The loop `while IFS= read -r ... || [ -n "$line" ]` must process:

1. `A`
2. Empty string for the blank record.
3. `C` at EOF with no trailing LF.

A counter incremented on every loop iteration should yield an expected count of 3 per the line-oriented contract.

### 8.4. CRLF needs an explicit policy

If inputs allow CRLF, `line` may end with `\r`. Never strip all whitespace with `sed 's/[[:space:]]*$//'` if trailing spaces are significant. If the contract requires stripping **one CR immediately preceding LF**, normalize deliberately and also test lines ending with a lone CR.

### 8.5. `read` is not a binary reader

Shell variables cannot store NUL bytes; reading a stream containing NUL with `read` can drop or corrupt data depending on the shell. For binary payloads, use byte-capable tools/APIs (Python, .NET, native tools) instead of shell variables.

### 8.6. Avoid pipelines if you need to update a parent shell variable

In many POSIX shells, pipeline commands execute in subshells:

```sh
count=0
printf 'A\nB\n' |
while IFS= read -r line; do
    count=$((count + 1))
done
printf 'count=%s\n' "$count"
```

Outside the loop, `count` can still be `0` because the loop ran in a subshell. To retain variable updates, redirect a file into the loop as in Section 8.1 or use constructs specific to your target runtime. Bash has options affecting pipeline subshells, yet relying on non-portable behavior is best avoided.

## 9. Command substitution, here-docs, and here-strings have distinct newline rules

### 9.1. Command substitution strips trailing newlines

```sh
value=$(printf 'alpha\n\n')
printf '%s' "$value" | od -An -tx1
```

Command substitution `$(...)` strips **all consecutive trailing newlines** from the output. The captured variable does not keep the two trailing LFs from the original byte stream. Internal newlines generally remain intact.

If exact trailing newlines must be preserved, never capture the stream into a scalar via command substitution; write to a file/pipe and process the byte stream, or use a file-byte-reading API.

### 9.2. Command substitution cannot preserve NUL

POSIX shell variables cannot represent NUL. Command substitution is therefore unsuitable for capturing arbitrary binary output. If output may contain NUL, keep it in a file/pipe and use binary-safe tools.

### 9.3. Here-documents always end with a newline before the delimiter

```sh
some-tool <<'EOF'
first line

last line
EOF
```

The body is sent on stdin; the newline preceding the delimiter line is part of the input. Quoting the delimiter (`'EOF'`) prevents parameter, command, and arithmetic expansions inside the body. When unquoted, expansions occur.

### 9.4. `<<-` strips only leading tabs

POSIX `<<-EOF` strips leading **tab** characters from body lines and the delimiter to allow indentation. It does not strip spaces. Never use `<<-` when data contains meaningful leading tabs.

### 9.5. PowerShell here-strings and terminators

PowerShell here-strings start with `@'` or `@"` and end with `'@` or `"@` on their own line per syntax rules. Here-strings preserve multiline text in source, yet should not be used to prove byte-for-byte file newlines; encoding/line endings when writing still depend on the API/cmdlet. Double-quoted here-strings also evaluate variable and subexpression expansions.

### 9.6. PowerShell here-strings differ from shell here-docs

PowerShell pipelines pass objects between cmdlets; when redirecting or capturing native text, host/runtime encoding and conversion rules also apply. If tests require exact bytes, use `[System.IO.File]::WriteAllBytes` or stream APIs with byte arrays rather than inferring from how a here-string looks.

## 10. PowerShell: distinguishing object pipelines, text lines, and byte arrays

PowerShell pipelines are not simple byte pipes like POSIX shells. Cmdlets typically pass **.NET objects**; native executables communicate over stdin/stdout/stderr under process/encoding rules. When testing multiline data, clarify whether you are handling objects, strings, or byte arrays.

### 10.1. `Get-Content` returns lines by default

```powershell
$lines = Get-Content -LiteralPath $path
$text  = Get-Content -LiteralPath $path -Raw
$bytes = [System.IO.File]::ReadAllBytes($path)
```

- `Get-Content` emits lines as pipeline objects by default; delimiters are consumed when splitting lines.
- `-Raw` returns file contents as a single string (on supporting text providers), preserving embedded newlines.
- `ReadAllBytes` reads a byte array without text decoding.

To preserve exact bytes, choose `ReadAllBytes`. To obtain a Unicode string, choose an explicit encoding on read and remember that byte-to-string decoding occurred.

### 10.2. Counting lines differs from counting newline bytes

```powershell
$lines = @(Get-Content -LiteralPath $path)
"records=$($lines.Count)"
```

This counts line objects emitted by the cmdlet; it can differ from `wc -l` on files lacking a trailing delimiter, and differs from byte count. Contracts must specify **logical records** vs. **LF delimiters** rather than treating both metrics as interchangeable.

### 10.3. `-split` uses regular expressions

```powershell
$text = [System.IO.File]::ReadAllText($path)
$parts = $text -split "\r?\n"
```

`-split` takes a regex pattern, not a literal delimiter string. If a pattern comes from input, escape/validate it as intended. Separately test files with CRLF, LF, blank lines, and trailing newlines to inspect trailing empty elements. Never use `-split '\s+'` if spaces/tabs inside records must be preserved.

### 10.4. `String.Split` with explicit delimiters

To split on a literal character or string, .NET `String.Split` provides overloads taking character/string separators and options. Choose the overload deliberately, especially `StringSplitOptions.None` vs. `RemoveEmptyEntries`; the latter drops empty elements and loses blank records.

### 10.5. PowerShell array splatting passes individual arguments to commands

```powershell
$nativeArgs = @(
    '--input'
    'final report.csv'
    '--label'
    ''
    'line one' + [char]10 + 'line two'
)

& $exe @nativeArgs
$exitCode = $LASTEXITCODE
```

`@nativeArgs` is splatting: each array element is passed as a separate argument. For native executables, final command-line encoding still depends on PowerShell version, OS, and target parser. Never assume every process receives intact boundaries just because the PowerShell array holds the right values.

### 10.6. PowerShell 7.3+ and native argument passing modes

PowerShell 7.3 introduced `$PSNativeCommandArgumentPassing` with modes such as `Legacy`, `Standard`, and `Windows`. Differences affect empty arguments, embedded quotes, and Windows native executables with custom parsing conventions. Windows PowerShell 5.1 uses legacy behavior.

When supporting multiple versions, record version and mode in the test matrix; run a **native `argv` probe** on each runtime and check what the target executable actually parsed. Never rely on `Write-Output $nativeArgs` to conclude the child process received them intact.

### 10.7. Empty string, null, and missing argument differ

- `''`: empty string, a value of length 0.
- `$null`: absence of an object/string value in PowerShell semantics.
- No array element: no argument passed at all.

Native argument passing can treat null/empty per runtime rules; if a CLI must distinguish empty strings from missing options, test both explicitly and document behavior for each PowerShell version.

### 10.8. Encoding when reading and writing in PowerShell

`Get-Content`, `Set-Content`, `Out-File`, and redirection have different default encodings between Windows PowerShell 5.1 and PowerShell 7. When a contract requires UTF-8 without BOM or exact bytes, use .NET APIs with explicit encodings:

```powershell
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($path, $text, $utf8NoBom)
[System.IO.File]::WriteAllBytes($path, [byte[]](0x41, 0x0A, 0x42))
```

These two calls serve different goals: `WriteAllText` encodes a string using the chosen encoding; `WriteAllBytes` writes bytes verbatim. Never use `WriteAllText` to prove a binary file remained intact.

## 11. CMD batch: `FOR /F` does not preserve all lines

CMD batch can handle simple text lines, yet `FOR /F` typically **skips blank lines**, tokenizes on delimiters, and applies `eol` rules. It is unsuitable for testing arbitrary text or binary files.

### 11.1. How `FOR /F` tokenizes

```bat
@echo off
setlocal DisableDelayedExpansion
for /f "usebackq tokens=1,2 delims=," %%A in ("input.csv") do (
  echo first=%%A second=%%B
)
endlocal
```

This pattern works only for trivial CSV fixtures without quoted commas, embedded newlines, meaningful blank records, or whitespace preservation. Real CSV requires a CSV parser. Do not treat `FOR /F` as preserving all lines, spaces, and empty fields.

### 11.2. Blank lines and `eol`

`FOR /F` skips blank lines; by default it also treats a leading character (semicolon) as an end-of-line comment marker. `delims` and `tokens` control field splitting. This is **line/token processing**, not preserving a byte stream.

### 11.3. Delayed expansion can corrupt `!`

With `EnableDelayedExpansion`, CMD expands `!VAR!` variables while executing command blocks. Data containing exclamation marks can be altered. For arbitrary text, disable delayed expansion in data-handling contexts or use a tool with cleaner semantics.

### 11.4. Percent expansion and block parsing

Inside `( ... )` blocks, `%VAR%` is typically expanded when CMD parses the block, before commands inside execute. Reading `%ERRORLEVEL%` carelessly inside a block can return a stale value. Delayed expansion introduces its own trade-off and can corrupt `!` in data. That is another reason to avoid CMD as a general parser for arbitrary multiline content.

### 11.5. When to switch to PowerShell or a dedicated executable

When preserving blank lines, Unicode, empty arguments, embedded newlines, or CSV quoted fields, prefer PowerShell/.NET APIs or a format-specific CLI. Batch can act as a thin launcher, but should not implement complex parsing over untrusted data.

## 12. NUL bytes: critical limit of shell variables and process arguments

### 12.1. POSIX `argv` and environment cannot contain embedded NUL bytes

At the POSIX OS level, every argument and environment string is NUL-terminated. Therefore, an `argv` element or environment value **cannot contain an internal NUL byte**. It can contain spaces, tabs, LF, CR, and other encoded bytes; NUL is the special exception.

### 12.2. Files and pipes can contain NUL

```sh
printf 'A\000B\n' > binary-fixture.bin
od -An -tx1 binary-fixture.bin
```

A file can contain byte `00`. Programs reading binary via file descriptors or byte arrays preserve it; shell variables and `argv` are not valid containers for carrying raw binary payloads.

### 12.3. NUL delimiters when passing filenames

POSIX filenames can contain newlines, making newline-delimited path lists ambiguous. Tools like GNU/BSD `find` and `xargs` offer NUL-delimited modes on common implementations:

```sh
find "$lab_root/input" -type f -print0 |
    xargs -0 -n 1 printf 'path=<%s>\n'
```

**This example depends on tool implementations**, not a universal POSIX `sh`/utility guarantee. Verify `-print0` and `-0` on the exact `find`/`xargs` versions in your target environment. In Bash, NUL-delimited values can be read with `read -r -d ''`; POSIX `read` does not specify `-d`.

### 12.4. Windows native processes also have NUL limits

Windows `CreateProcess` passes a NUL-terminated command-line string at the API boundary; native child arguments are parsed from that string. You cannot pass NUL inside a command-line argument. .NET strings can hold U+0000 in memory, yet **that does not mean** it can travel across a process command line as an ordinary argument.

### 12.5. Test binary data using bytes, not the terminal

If an exercise processes binary files, tests must compare byte counts/checksums or read back byte arrays. Never print binary files to a terminal, use line-by-line `read`, or use text-mode `Get-Content` to claim data stayed intact.

## 13. Argument boundaries on Windows: caller and executable parser

### 13.1. Differs from POSIX `argv` arrays

On POSIX, process startup receives an array of separate strings. On Windows, the common process-creation API accepts one UTF-16 command-line string; the child executable or its runtime parses that string into arguments. Programs linked against the Microsoft C runtime typically follow specific quote/backslash rules, yet not every executable uses the same parser.

Therefore, a PowerShell array, .NET `ProcessStartInfo`, or wrapper does not automatically guarantee all Windows executables interpret it identically. **A probe in the target executable** reveals the final boundaries.

### 13.2. PowerShell 7.3+ native argument-passing modes

`$PSNativeCommandArgumentPassing` controls how PowerShell invokes native applications. `Legacy`, `Standard`, and `Windows` modes differ; certain legacy Windows executables receive special compatibility rules. Record the version and mode during tests instead of assuming every machine shares the same default.

### 13.3. Testing executables receiving empty arguments and embedded quotes

Sample input set:

```text
argc cases:
  ""
  "two words"
  "a\"b"
  "line one<LF>line two"
  "trailing-backslash\"
  "-looks-like-an-option"
```

This is a list of **desired logical values**, not a command line to paste literally into every shell. Construct each value with the caller's proper API, invoke the probe executable, and compare the argument count and bytes/code units received.

### 13.4. Do not use `echo args` as evidence

A probe executable should print:

- Argument count.
- Index of each argument.
- Length in bytes or code units per contract.
- Encoded contents (e.g., hex/base64) so embedded newlines cannot masquerade as delimiters.

Avoid logging all inputs in production; fixtures use synthetic values only. When testing Windows Unicode, pick explicit encoding conversions and compare code points/bytes instead of terminal fonts.

### 13.5. CMD is an extra intermediate parser

If PowerShell invokes `cmd.exe /c`, command text can pass through PowerShell parsing, then CMD, and finally the target executable's parser. Each layer has its own metacharacters and escaping. A more controllable approach is invoking the executable directly with arguments or using a process API supporting argument lists on the target runtime/version. If a CMD wrapper is mandatory, test end to end through that exact wrapper.

### 13.6. Never use `%*` as a serialization format

In batch, `%*` forwards raw command-line tail text, not a universal structured/escaped format for arbitrary arguments. If a wrapper accepts arbitrary inputs with quotes, `%`, `!`, `^`, or newlines, consider writing the wrapper in PowerShell or a dedicated binary.

## 14. Newlines in environment variables and stdin

### 14.1. Environment variables can contain newlines

On POSIX, an environment value is a byte string without NUL; it can contain LF. If quoted on expansion:

```sh
MULTILINE='first line
second line'
some-tool "$MULTILINE"
```

the process receives one argument containing a newline. If unquoted, shell word splitting on `IFS` and pathname expansion can break it.

### 14.2. Do not use environment variables to pass large files

Environments suit small, non-secret settings, not replacing files/streams for large multiline or binary payloads. Many OSes limit total `argv + environment` size; Windows also enforces command-line/environment limits per API/runtime. Exact caps depend on platform and launch mechanism.

### 14.3. Stdin is a byte stream; newlines are just the consumer's convention

```sh
printf 'first\nsecond\n' | some-tool
```

The producer writes bytes to a pipe; the consumer decides whether to read bytes, lines, or records. If the consumer reads only one line, the rest remains unconsumed. If the consumer awaits EOF to detect completion, the producer must close the pipe/stream promptly.

### 14.4. Test EOF and lack of a TTY

```sh
some-tool < fixture.txt
some-tool </dev/null
```

These two cases differ: one supplies a payload, the other closes stdin immediately. Automation should never hang waiting for user input when the contract specifies noninteractive mode. On Windows, use corresponding process redirection/stream APIs; do not assume `/dev/null` exists.

### 14.5. Interactive input and batch input are two different contracts

A tool might display prompts when stdin is a terminal yet stream-read when stdin is a pipe. Test both only if the product commits to both modes; for CI/job automation, enforce noninteractive mode and clear errors when required input is absent.

### 14.6. Do not merge stdout and stderr if stdout is machine-readable

If stdout must be JSON or a numeric count, diagnostics belong on stderr. Redirecting `2>&1` can mix log lines into the payload and break downstream parsers. Tests must verify contents and encodings of both channels separately.

## 15. CSV, JSON, and logs: newlines are not always record boundaries

### 15.1. CSV can contain newlines inside quoted fields

Valid CSV can contain multiline fields:

```csv
id,description,status
1,"first line
second line",ok
2,"single line",ok
```

Splitting the file via `while read` or `Get-Content` line by line breaks one record across multiple pieces. Use a CSV parser that understands quoted fields, delimiters, and escaped quotes.

### 15.2. JSON strings and JSON Lines differ

- **JSON document:** may be pretty-printed across many lines; one document is not one record per line.
- **JSON Lines / NDJSON:** specifies one standalone JSON value per line; newline acts as the record delimiter per format.
- **JSON string:** embedded newlines must use JSON escaping; the parser decodes them back into characters.

Never run `split '\n'` on every `.json` file blindly.

### 15.3. Log formats must specify escaping

If a log record holds a user message containing a newline, the log writer must escape/encode newlines or use another framing scheme so parsers do not mistake it for a new log entry. Tests should pass synthetic payloads containing LF, CR, and tabs and assert the parser counts the exact number of records.

### 15.4. Binary protocols must not rely on arbitrary newlines

If a payload can contain arbitrary bytes, choose explicit framing (length prefixes, escaped delimiters, or container formats) and binary parsers. Newline-delimited text applies only when the format explicitly specifies how content delimiters behave.

## 16. Mandatory fixture suite for newlines and arguments

A strong fixture suite is compact yet covers common boundary failures. Generate fixtures programmatically in test setup so checkouts cannot alter line endings.

| ID | Data | Expected |
|---|---|---|
| NL-01 | Empty file, 0 bytes | 0 records |
| NL-02 | `A\n` | 1 record per LF contract |
| NL-03 | `A` (no trailing LF) | 1 record if trailing EOF is accepted |
| NL-04 | `A\n\nB` | 3 records, including blank record |
| NL-05 | `A\r\nB\r\n` | 2 CRLF records |
| NL-06 | `A\rB` | Accept/reject per CR-only policy |
| NL-07 | Leading/trailing spaces | Preserved or trimmed per contract |
| NL-08 | Tab in record | Does not turn into another delimiter |
| NL-09 | Vietnamese UTF-8 | Decoded accurately per chosen encoding |
| NL-10 | UTF-8 BOM | Handled per BOM policy |
| NL-11 | NUL in binary fixture | Rejected or processed via byte API |
| NL-12 | CSV quoted multiline field | Single record remains intact |
| ARG-01 | No arguments | Count 0 |
| ARG-02 | Empty argument | One argument of length 0 |
| ARG-03 | Argument with space | One argument |
| ARG-04 | Argument with tab | One argument |
| ARG-05 | Argument with LF | One argument on POSIX |
| ARG-06 | Literal wildcard | No globbing when quoted |
| ARG-07 | Leading hyphen | Not misparsed as an option |
| ARG-08 | Backslash/quote | Received cleanly per child parser contract |
| ARG-09 | Unicode | Expected code points/bytes preserved |
| ARG-10 | Multiple arguments through wrapper | Count/order/values unchanged |

This is a **sample test suite**. Not every format or OS permits every input (e.g., NUL in `argv` is invalid); inapplicable cases must be marked unsupported with a clear reason, never silently skipped.

### 16.1. Text fixtures can be generated with POSIX `printf`

```sh
printf '' > empty.txt
printf 'A\n' > lf-final.txt
printf 'A' > no-final-newline.txt
printf 'A\n\nB' > blank-line.txt
printf 'A\r\nB\r\n' > crlf.txt
printf ' leading and trailing \n' > spaces.txt
printf 'Tiếng Việt\n' > unicode-utf8.txt
```

Terminal/script source encoding must ensure Vietnamese literals encode properly. In CI, prefer explicit byte sequences or runtime APIs with explicit UTF-8 and verify checksums.

### 16.2. Create a separate fixture copy per negative test

Never mutate a shared file across parallel tests. Each test should create its own directory or unique filename in the job's temporary workspace so tests do not race and results remain reproducible.

## 17. POSIX `sh` test harness example: verifying records and arguments

Assume the test workspace is provisioned and contains two project-managed scripts: `count-records.sh` and `argv-probe.sh`. This illustrates a **contract test**, not commands to run on arbitrary data folders.

### 17.1. Testing a file with a blank line and unterminated final line

```sh
#!/bin/sh
set -eu

: "${TEST_ROOT:?TEST_ROOT is required}"
: "${SCRIPT_ROOT:?SCRIPT_ROOT is required}"

fixture="$TEST_ROOT/records.txt"
printf 'A\n\nC' > "$fixture"

actual=$(sh "$SCRIPT_ROOT/count-records.sh" "$fixture")
if [ "$actual" != 3 ]; then
    printf 'FAIL: expected 3 records, got <%s>\n' "$actual" >&2
    exit 1
fi

printf 'PASS: blank line and final unterminated record\n'
```

`count-records.sh` must use a loop handling trailing EOF as in Section 8.1. Command substitution works here because the output contract is **a single integer whose trailing newline is insignificant**; if exact trailing newlines in output must be verified, read raw bytes instead of capturing into a scalar.

### 17.2. Testing argument boundaries

```sh
set -- 'two words' '' 'line one
line two' '*.csv'

if [ "$#" -ne 4 ]; then
    printf 'FAIL: caller argument count changed\n' >&2
    exit 1
fi

sh "$SCRIPT_ROOT/argv-probe.sh" "$@"
```

The probe must report four arguments, including an empty string, a newline inside the third argument, and a literal wildcard in the fourth. Graders check bytes/indices rather than eyeballing console lines.

### 17.3. Testing a wrapper preserves arguments intact

```sh
#!/bin/sh
exec sh "$SCRIPT_ROOT/argv-probe.sh" "$@"
```

The wrapper uses `exec` to replace the shell process and `"$@"` to preserve each argument. Changing it to `"$*"` or unquoted `$@` should cause the test to detect altered counts or contents.

### 17.4. Checking file bytes

```sh
printf 'A\nB\r\nC' > "$TEST_ROOT/bytes.txt"
od -An -tx1 "$TEST_ROOT/bytes.txt" > "$TEST_ROOT/bytes.hex"

# Real tests must compare against known expected bytes/checksum.
test -s "$TEST_ROOT/bytes.hex"
```

`test -s` only checks that the hex file is non-empty, not that the bytes match. This illustrates the evidence-collection step; real tests must compare against expected hex or checksums.

### 17.5. Capture status before running a logging command

```sh
if output=$(sh "$SCRIPT_ROOT/count-records.sh" "$fixture"); then
    :
else
    rc=$?
    printf 'FAIL: count-records exited %s\n' "$rc" >&2
    exit 1
fi
```

Never append `| tee` and read `tee`'s status in place of the main process.

## 18. PowerShell test harness: separating text, bytes, and native `argv`

### 18.1. Creating explicit byte fixtures

```powershell
$fixture = Join-Path $TestRoot 'mixed-newlines.txt'
[byte[]]$bytes = @(
    0x41, 0x0A,
    0x0A,
    0x42, 0x0D, 0x0A,
    0x43
)
[System.IO.File]::WriteAllBytes($fixture, $bytes)

$readBack = [System.IO.File]::ReadAllBytes($fixture)
$hex = [BitConverter]::ToString($readBack).Replace('-', '')
if ($hex -ne '410A0A420D0A43') {
    throw 'Fixture bytes differ from expected value'
}
```

This test verifies the fixture bytes were written accurately, not the business parser itself.

### 18.2. Reading text with an explicit encoding

```powershell
$text = [System.IO.File]::ReadAllText(
    $fixture,
    [System.Text.Encoding]::UTF8
)
$lineValues = $text -split "\r?\n"
```

This decodes UTF-8 into a .NET string and splits on CRLF/LF. Test trailing empty elements and final newlines per contract; do not assume `-split` and POSIX `read` share identical semantics. If UTF-8 bytes are invalid, select strict decoding or replacement fallback intentionally.

### 18.3. Writing UTF-8 without BOM

```powershell
$outputPath = Join-Path $TestRoot 'summary.txt'
$utf8NoBom = [System.Text.UTF8Encoding]::new($false, $true)
$outputText = 'allowed=3 denied=1' + [char]10
[System.IO.File]::WriteAllText($outputPath, $outputText, $utf8NoBom)
$outputBytes = [System.IO.File]::ReadAllBytes($outputPath)
```

`UTF8Encoding($false, $true)` disables BOM and throws on invalid surrogate sequences. `[char]10` produces LF across all OSes; if the contract requires native newlines, use `[Environment]::NewLine` and document the difference.

### 18.4. Inspecting native arguments via .NET `ProcessStartInfo`

In PowerShell 7 and .NET supporting `ProcessStartInfo.ArgumentList`, add individual arguments without building command strings:

```powershell
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $probeExecutable
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.ArgumentList.Add('two words')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add(('line one' + [char]10 + 'line two'))

$process = [System.Diagnostics.Process]::Start($psi)
$stdoutTask = $process.StandardOutput.ReadToEndAsync()
$stderrTask = $process.StandardError.ReadToEndAsync()
$process.WaitForExit()
$stdout = $stdoutTask.GetAwaiter().GetResult()
$stderr = $stderrTask.GetAwaiter().GetResult()
$exitCode = $process.ExitCode
```

Reading stdout/stderr asynchronously prevents deadlock if one pipe fills up. This fits small probes; production harnesses need timeouts, cancellation, and disposing processes/streams inside `finally`. `ArgumentList` belongs to modern .NET; do not copy it verbatim into Windows PowerShell 5.1/.NET Framework if the property is absent.

### 18.5. Testing native invocation via PowerShell

```powershell
$nativeArgs = @(
    'two words'
    ''
    ('line one' + [char]10 + 'line two')
)
& $probeExecutable @nativeArgs
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    throw "Argument probe failed with exit code $exitCode"
}
```

This test exercises **PowerShell native argument passing**; `ProcessStartInfo.ArgumentList` tests a different invocation path. If the product supports both callers, test both.

### 18.6. Testing PowerShell script exit codes separately

When invoking scripts in the same process via `& ./script.ps1`, exception handling and `exit` can affect the caller's control flow. When the contract specifies a process exit code, spawn a separate PowerShell process using `-NoProfile -NonInteractive -File` and read `Process.ExitCode` or the launcher's `$LASTEXITCODE` explicitly.

### 18.7. Empty arrays, empty strings, and multiline strings

```powershell
$values = @('', 'two words', ('first' + [char]10 + 'second'))
if ($values.Count -ne 3) {
    throw 'Expected three values'
}
if ($values[0].Length -ne 0) {
    throw 'First value must be an empty string'
}
```

PowerShell pipelines can unwrap/enumerate collections; when storing or returning arrays, use `@(...)` or explicit APIs so a single-element array is not mistaken for a scalar. Check counts and per-element lengths before invoking native executables.

## 19. Test matrix across shells, runtimes, and data boundaries

You do not need every test running on every OS if behavior is inapplicable, but you must specify **which cells are committed** and why.

| Cell | Runtime | Newline tests | Argument tests | Notes |
|---|---|---|---|---|
| POSIX-SH-Linux | Pinned dash/ash or `sh` | LF, CRLF, EOF, blank | spaces, empty, LF, glob | Verify exact `/bin/sh` implementation |
| Bash-Linux | Minimum + current Bash versions | POSIX set + `mapfile`/`read` | arrays, `"$@"` | Keep Bash-only tests separate |
| macOS-sh | OS `/bin/sh` | LF/CRLF/UTF-8 | path spaces, wildcards | BSD userland |
| PowerShell-Windows | PS 5.1 and/or 7.x | Raw/lines/encoding | native `argv` modes | Windows native parser |
| PowerShell-Linux | Pinned `pwsh` version | UTF-8, LF, CRLF | native `argv` | POSIX filesystem/process |
| CMD-Windows | CMD host/version | `FOR /F` limits | percent/bang/quote | Commit only explicit batch cases |
| WSL | Distro + WSL version | Linux/Windows mounts | path conversion | Two filesystem contexts |
| Container | Image digest + shell/tool versions | bytes inside mount | entrypoint/`argv` | UID, mounts, read-only policy |

### 19.1. Dimensions to include in reports

- OS release, kernel/runtime version, and architecture.
- Shell executable, version, interactive/noninteractive mode.
- Caller: CI step, wrapper script, process API, SSH, or container entrypoint.
- Input encoding/newline bytes and fixture checksum.
- Argument count, order, lengths/encoded values from probe.
- Locale, working directory, `PATH`, and relevant tool versions.
- stdout/stderr byte policy and process exit code.
- Test suite revision, timestamp, and outcome.

Never write the entire environment into reports because it may contain secrets. Store only **allowlisted non-sensitive fields**.

### 19.2. Pairwise testing does not replace boundary tests

Combinatorial suites often use pairwise testing to trim job counts, yet an embedded newline in an argument might fail only on the exact combination **PowerShell version + Windows executable parser + empty argument**. Explicitly include known sensitive combinations, not just random pairs.

### 19.3. Gating and skip policy

- Required test fails on a supported cell: block release or require reviewed exception.
- Runner outage: `INCONCLUSIVE`, never pass.
- Unsupported input (e.g., NUL in `argv`): test verifies the system rejects it cleanly, never silently skip.
- Flaky test: investigate and fix; never retry until green.
- Evidence must tie to exact commit, runner, and fixture revision.

## 20. Debugging: tracing from symptom back to the failing layer

| Symptom | Potentially failing layer | First check |
|---|---|---|
| Argument count increased | Shell word splitting / globbing | Probe `argc`, inspect quotes and `IFS` |
| Empty argument vanished | Wrapper / default expansion | `"$@"`, arrays, caller native parser |
| Argument newline prints as multiple lines | Output rendering | Encode argument bytes by index |
| Final line vanished | EOF handling | `read` loop has trailing-EOF branch |
| Blank line vanished | Reader / parser policy | `FOR /F`, `RemoveEmptyEntries`, split rules |
| Trailing CR stuck on record | CRLF parsing | Inspect `0D 0A` bytes and normalization |
| Final file newline vanished | Command substitution / write API | Trailing-newline semantics, byte comparison |
| CSV record split apart | Line splitting instead of CSV parsing | Use a CSV parser |
| Garbled Unicode | Encoding / code page / decoder | Hex bytes, strict UTF-8 decode |
| Pipeline succeeds despite tool failure | Exit status semantics | Capture producer status separately |
| Windows receives different quotes | Native `argv` parser / version | Probe target executable |
| Fails only in CI | Profile / CWD / `PATH` / TTY | Compare environment fingerprints |

### 20.1. Collect evidence in order

1. Verify input fixture bytes.
2. Verify executing shell and version.
3. Run an `argv` probe to inspect post-parser arguments.
4. Inspect stdin/stdout/stderr separately.
5. Capture the process exit code before running another command.
6. Verify postconditions and output bytes.

Never edit the parser before knowing the actual bytes and `argv`. Looking solely at rendered console text can lead you to fix the wrong layer and mask the root cause.

## 21. Testing from Python and CI: keep input bytes separate from arguments

An external test runner cleanly separates **file bytes**, **stdin bytes**, and **`argv` lists**. This is especially helpful when testing multiple shell implementations.

### 21.1. Python `subprocess` with list arguments

```python
from pathlib import Path
import subprocess

input_path = Path("fixtures") / "mixed newlines.txt"
payload = b"A\n\nB\r\nC"

result = subprocess.run(
    ["./bin/record-probe", "--input", str(input_path), ""],
    input=payload,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=False,
    timeout=5,
    check=False,
)

if result.returncode != 0:
    raise RuntimeError(f"probe failed: {result.returncode}")
```

List arguments separate each value without building a command string; `text=False` keeps stdout/stderr as raw bytes, preventing auto-decoding or newline translation. The example assumes the executable exists, the path is allowed, and the runner holds the fixture. Never use real inputs.

### 21.2. Never use `shell=True` when you only need to run an executable

`subprocess.run([...])` omits a shell by default. Enabling `shell=True` routes the command through the platform's shell parser, adding quoting and injection risks. When shell syntax is genuinely required, select an explicit interpreter and pass arguments per contract without interpolating untrusted input into command text.

### 21.3. Checking stdout/stderr as raw bytes

```python
expected_stdout = b"records=3\n"
if result.stdout != expected_stdout:
    raise AssertionError(f"stdout mismatch: {result.stdout.hex()}")

if result.stderr != b"":
    raise AssertionError("unexpected stderr on success")
```

Hex output helps debug synthetic fixtures because it never renders newlines as formatting. For real data, never dump raw bytes into exceptions or logs; record only permitted lengths, checksums, or error codes.

### 21.4. Python text mode can normalize newlines

`text=True` or `universal_newlines=True` decodes bytes into text and can apply newline translation. That is convenient for text-logic tests yet **unsuitable** when the contract is byte-for-byte. For encoding/newline tests, use bytes; for semantic text tests, enable text mode only with explicit `encoding` and `errors`.

### 21.5. Timeouts are part of the contract

Tests need finite timeouts so they do not hang if a consumer blocks waiting for newline/EOF or a producer stalls. A timeout does not automatically guarantee all descendant processes terminate across all OSes; verify process-tree cleanup via runtime APIs when workloads spawn children.

### 21.6. CI must invoke the right target shell

A CI step running Bash that calls `sh script.sh` tests `sh`; a PowerShell step calling `bash script.sh` does not prove a PowerShell implementation works. Specify **runner OS**, **step shell**, **target interpreter**, and **native executable** in every job.

### 21.7. Conceptual CI matrix example

```yaml
jobs:
  posix-contract:
    matrix:
      runner: [linux, macos]
      shell: [sh, bash]
    steps:
      - setup synthetic workspace
      - generate byte fixtures
      - invoke target shell explicitly
      - run newline and argv probes
      - compare bytes, counts and exit codes

  windows-contract:
    matrix:
      runner: [windows]
      shell: [powershell, pwsh, cmd]
    steps:
      - setup synthetic workspace
      - generate UTF-8 and CRLF fixtures
      - invoke target interpreter explicitly
      - run native argv probe
      - compare arguments, output and exit codes
```

This is a **pseudo-workflow**, not ready-to-run CI YAML syntax. Replace labels with pinned runner versions, include only shells you genuinely commit to supporting, and never mark skipped jobs as PASS.

### 21.8. Reports must store fingerprints without dumping secrets

Reports should record OS release, shell/version, architecture, fixture checksum, relevant tool versions, locale, test revision, and outcome. Never save full environments, command histories, or raw inputs in public artifacts; store only allowlisted non-sensitive fields.

## 22. Security and reliability when testing multiline data

### 22.1. Newlines can alter how logs are interpreted

If an input field contains LF, printing it raw into logs can forge extra lines or obscure record origins. With structured logging, encode fields (JSON escaping, length prefixes, or defined formats) instead of unescaped string concatenation.

### 22.2. Quoting prevents splitting, not unauthorized access

`"$path"` preserves one argument, yet does not prove the path is authorized for reading. You still need root/scope enforcement, filesystem permissions, and contract validation. Never rely on quoting as defense against path traversal or symlinks.

### 22.3. Never concatenate data into shell source

Never feed user-provided multiline data or arguments into `eval`, PowerShell `Invoke-Expression`, or `cmd /c` command strings. Use data parsers and argument arrays. Inputs with newlines can break log formats, command groups, or spawn unintended commands if parsed at the wrong layer.

### 22.4. Size and count limits

Test fixtures should bound byte size, record count, line length, and argument count. On POSIX, total `argv + environment` is subject to system caps (such as `ARG_MAX`); Windows enforces `CreateProcess` command-line limits. Do not run unbounded stress tests to probe limits on shared machines; use known boundary values on isolated runners.

### 22.5. Never use fixed temporary paths for parallel tests

Names like `/tmp/input.txt` can be overwritten or misread by another job. Create unique per-job/per-test workspaces with restricted permissions, never accept arbitrary input paths, and clean up per manifest. Never recursively delete a root without verifying ownership and path.

### 22.6. Test symlinks and races per threat model

Single-user tests can verify symlink rejection against another lab fixture. That does not prove resistance against an attacker able to swap parent directories or objects between check and open. Services handling untrusted input require secure filesystem handles/APIs, authorization, and sandboxing; shell string checks are insufficient.

### 22.7. Do not let failing tests leak fixtures

On assertion failure, print hex bytes only of **synthetic fixtures** or bounded snippets. For real data, log only length, hash, record index, and status per policy. Never dump full stdin or `argv` when they could carry credentials.

### 22.8. Separate test status from application exit status

Negative tests may expect the application to return nonzero; if it does, the test PASSES. CI must evaluate **actual behavior against expected behavior**, never treating every nonzero as a test bug or every zero as business success.

## 23. Common anti-patterns and replacements

| Anti-pattern | Potential bug | Better alternative |
|---|---|---|
| `for x in $list` | Splitting + globbing | `while read` with explicit format, or arrays |
| `for f in $(find ...)` | Paths with spaces/newlines split | NUL-delimited API/tool where supported |
| `tool $value` | Argument boundary lost | `tool "$value"` |
| Wrapper calling `tool "$*"` | Multiple args merged into one | `tool "$@"` |
| `value=$(cat file)` to keep bytes | Trailing LFs stripped; NUL dropped | File/pipe/byte API |
| `while read line` | Backslashes/whitespace altered | `while IFS= read -r line ...` |
| `cat file \| while read` updating outer counter | Subshell loses variable updates | Redirect file into loop or use suitable runtime |
| `wc -l` as logical record count | Drops final record lacking LF | Contract-compliant parser |
| `Get-Content` then byte compare | Already decoded/split by lines | `ReadAllBytes` |
| `FOR /F` parsing arbitrary CSV | Skips blanks/splits tokens | CSV parser |
| `echo "$value"` as probe | Escape/output quirks, ambiguous newlines | `printf` + byte/`argv` probe |
| `tool ... \| tee ...` taking final status | Producer failure masked | Capture producer status separately |
| `cmd /c "$input"` | Data becomes command text | Native API + argument list |
| Default `Set-Content` for golden bytes | Encoding/newline defaults vary | Explicit .NET byte/text API |

### 23.1. Never parse path lists with command substitution

```sh
# ANTI-PATTERN: filenames with whitespace/newlines get split.
for file in $(find "$root" -type f); do
    process "$file"
done
```

To iterate over POSIX filenames that may contain newlines, use NUL-delimited interfaces of supporting utilities or filesystem APIs without passing through text lists. Never capture newline-delimited output and expect loop quoting to restore lost boundaries.

### 23.2. Do not trim whitespace if the contract requires preserving it

```sh
# Can strip meaningful whitespace:
value=$(printf '%s' "$value" | sed 's/[[:space:]]*$//')
```

Normalize only when specified explicitly in the contract. Trimming line ends, stripping CR, dropping blank records, or collapsing spaces are **data transformations** requiring dedicated tests.

### 23.3. Do not make tests "pass" by stripping hard data

If code deletes blank lines, trailing spaces, empty arguments, or Unicode before comparison, tests turn green while no longer testing real inputs. Tests must keep original fixtures and verify **the exact required semantics**, never sanitizing inputs to hide bugs.

## 24. Scenario exercises with answers

### Exercise A — Does one argument with a newline become two arguments?

**Scenario:** In POSIX `sh`:

```sh
value='first line
second line'
probe "$value"
```

**Answer:** No. Quoting keeps the expansion as one argument. Its payload contains an LF byte; a terminal may display it across two lines. Use an `argv` probe to inspect count and hex bytes.

### Exercise B — What changes when quotes are omitted?

**Scenario:** `value='final report.csv'`; script calls `tool $value`.

**Answer:** The shell splits on `IFS` into two words, and pathname expansion may then expand wildcards if present. Use `tool "$value"` to keep one argument.

### Exercise C — How do `"$@"` and `"$*"` differ?

**Answer:** `"$@"` preserves each positional parameter as a separate argument, including empty strings. `"$*"` merges them all into one argument joined by the first character of `IFS`. Forwarding wrappers must use `"$@"`.

### Exercise D — Why does `wc -l` return 2 for a three-record file?

**Scenario:** Bytes are `A LF B LF C EOF`.

**Answer:** The file has two LF bytes. `wc -l` counts newline delimiters and does not count a final record lacking LF. If the contract treats trailing EOF as a record, the parser must handle that case explicitly.

### Exercise E — `while read` loop dropping the last line?

**Answer:** `read` returns nonzero when EOF arrives before a delimiter. The pattern `while IFS= read -r line || [ -n "$line" ]` processes the remaining segment. Valid for line-oriented text only, not binary.

### Exercise F — Why use both `IFS=` and `-r`?

**Answer:** `IFS=` preserves leading/trailing `IFS` whitespace; `-r` prevents backslash escaping and line continuation. Missing either alters record content. CRLF must still be handled per contract.

### Exercise G — Does `value=$(cat file)` preserve trailing newlines?

**Answer:** No. Command substitution strips all consecutive trailing newlines from output, nor can it hold NUL/binary bytes. Use files/pipes or byte APIs when fidelity matters.

### Exercise H — What does POSIX `read` produce on CRLF files?

**Answer:** `read` splits at LF; CR before LF remains at the end of the variable. If the contract accepts CRLF, strip exactly one trailing CR deliberately rather than trimming all whitespace.

### Exercise I — Are an empty file and one blank line identical?

**Answer:** No. An empty file has 0 bytes. One LF-terminated blank line has at least one `0A` byte. Record count depends on the contract; fixtures must separate both cases.

### Exercise J — Can CSV quoted fields with newlines be parsed with `while read`?

**Answer:** No, if the format allows newlines inside quoted fields. One logical CSV record can span multiple physical lines. Use a CSV parser; a line reader does not understand CSV quoting rules.

### Exercise K — How do `Get-Content` and `Get-Content -Raw` differ?

**Answer:** By default `Get-Content` emits line objects; `-Raw` returns a single string. Both apply text decoding. To compare exact bytes, use `[IO.File]::ReadAllBytes`.

### Exercise L — Does `FOR /F` preserve blank lines?

**Answer:** Not under normal semantics: `FOR /F` skips blank lines and tokenizes on delimiters. It is unsuitable for reading arbitrary text or multiline CSV; use a dedicated parser.

### Exercise M — Why doesn't `$(cat file)` preserve NUL?

**Answer:** POSIX shell variables cannot contain NUL; command substitution also strips trailing LFs. Binary data must stay in file descriptors/byte arrays handled by byte-capable tools.

### Exercise N — Which delimiter handles filenames containing newlines?

**Answer:** Newline-delimited lists are ambiguous. On Unix, NUL-delimited interfaces like `find -print0`/`xargs -0` are widely supported, though they are extensions to verify per implementation. NUL cannot appear in a POSIX filename.

### Exercise O — Are an empty argument and no argument identical?

**Answer:** No. `tool ""` passes one argument of length 0; `tool` passes zero arguments. Tests must verify both `argc` and each element's length.

### Exercise P — Why do PowerShell 7.3 native `argv` modes need separate testing?

**Answer:** PowerShell 7.3 added native argument-passing modes; empty arguments and embedded quotes can differ across `Legacy`/`Standard`/`Windows` modes and Windows PowerShell 5.1. Use a child executable probe and record runtime version/mode.

### Exercise Q — Can `shell=True` fix argument errors?

**Answer:** No. It adds a shell parser layer introducing splitting and injection risks. When merely running an executable, pass an argument list with `shell=False` (the default in Python `subprocess`). Invoke a shell only when shell syntax is genuinely needed and inputs are controlled.

### Exercise R — Why can testing stdout as a string miss bugs?

**Answer:** Text mode decodes bytes and may translate newlines. When the contract is byte-for-byte, use raw bytes, compare checksums/hex, and enforce explicit encodings. For semantic text contracts, text mode is fine when decoder settings are explicit.

### Exercise S — Does `tool | tee output` returning 0 prove `tool` succeeded?

**Answer:** No. POSIX `sh` normally returns the last stage's status; `tee` can succeed even if the producer failed. Capture the producer's status separately, or use shell `pipefail` semantics where supported alongside postcondition checks.

### Exercise T — Designing a minimal test for newlines and `argv`

**Prompt:** Specify fixtures, invocations, and expected behavior to test a file with a blank line and an unterminated final line, plus an argument with spaces and a newline.

**Reference answer:** Create the file via `printf 'A\n\nC'` inside a dedicated test workspace; under a line-oriented contract it has three records. Use `while IFS= read -r line || [ -n "$line" ]` to count the final part too. Create a variable with `value=$(printf 'line one\nline two')` and invoke the `argv` probe with `probe "$value"`; expected `argc` is 1 for that variable, with length/hex showing LF inside. Verify exit status and bytes rather than relying on terminal rendering.

## 25. Pre-release test suite checklist

### 25.1. Contracts and fixtures

- [ ] Defined encoding, LF/CRLF/CR, blank lines, and trailing newline behavior.
- [ ] Distinguished empty files, empty records, and empty arguments.
- [ ] Exact byte fixtures exist for newlines and Unicode.
- [ ] NUL/binary cases covered, documenting shell variable/`argv` limits.
- [ ] CSV/JSON/logs parsed by format, not split arbitrarily by lines.
- [ ] Fixtures generated in dedicated workspaces, independent of real files.

### 25.2. Arguments and processes

- [ ] POSIX wrappers quote expansions and use `"$@"` to forward arguments.
- [ ] Bash arrays use `"${args[@]}"` where needed.
- [ ] Tested empty arguments, spaces, tabs, newlines, wildcards, quotes, and leading hyphens.
- [ ] Native `argv` verified with an executable probe on target OS/runtime.
- [ ] Never interpolated data into `eval`, `Invoke-Expression`, or `cmd /c`.
- [ ] Captured stdout/stderr separately and verified process exit codes.
- [ ] Included timeout, EOF/no-TTY, and cancellation tests where workflows require them.

### 25.3. PowerShell/CMD and portability

- [ ] Distinguished `Get-Content`, `-Raw`, and byte APIs.
- [ ] Explicit encoding specified for PowerShell reads/writes.
- [ ] Native argument-passing mode and version recorded in test reports.
- [ ] CMD `FOR /F` not used for arbitrary multiline data.
- [ ] CI step shell distinguished from target interpreter.
- [ ] Runner OS, shell version, utility versions, and architecture recorded.

### 25.4. Evidence and release

- [ ] Outputs compared by bytes or defined semantic contracts.
- [ ] Negative tests assert expected status; test status never confused with app status.
- [ ] Pipelines do not mask producer exit status.
- [ ] Logs contain only permitted data; never dump sensitive environment/`argv`.
- [ ] Skips/inconclusive runs never counted as passes.
- [ ] Evidence tied to exact commit, runner, and fixture revision.

### 25.5. Five core principles to remember

1. **Newlines are data:** know exact bytes and formats before parsing.
2. **Arguments are separate values:** quote/splat/forward properly instead of inferring from terminal display.
3. **Text differs from bytes:** when fidelity matters, read and write byte arrays or streams.
4. **Shells differ:** POSIX `sh`, Bash, PowerShell, and CMD must be tested against their real parsers.
5. **Verify real outcomes:** counts, bytes, `argv`, stderr, exit codes, and postconditions.

**Conclusion:** Testing data with newlines and argument boundaries verifies that programs preserve data meaning across shells, processes, and streams. A strong test suite verifies both **byte-level newline behavior** and **argument-level boundaries** using reproducible fixtures on the exact interpreters and runtimes committed to by the product.

### Technical references

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — quoting, expansion, redirection, positional parameters, and here-documents.
- [GNU Bash Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html) — word splitting, pathname expansion, and quoting.
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html) — `$@`, `$*`, and positional parameters.
- [GNU Bash Manual — Bash Builtins](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html) — `read`, `mapfile`, and builtins.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell parser and native command arguments.
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — quoting/expansion in PowerShell.
- [Microsoft Learn — Get-Content](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-content) — line-oriented and raw content reading.
- [Microsoft Learn — Import-Csv](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/import-csv) — CSV parsing in PowerShell.
- [Microsoft Learn — ProcessStartInfo.ArgumentList](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist) — passing individual native arguments via .NET.
- [Python — subprocess](https://docs.python.org/3/library/subprocess.html) — `argv` lists, shell invocation, bytes/text, timeouts, and process status.
- [Python — io](https://docs.python.org/3/library/io.html) — text streams, binary streams, and encodings.
- [The Open Group — exec](https://pubs.opengroup.org/onlinepubs/9799919799/functions/exec.html) — limits and semantics of `argv`/environment strings.
- [GNU Findutils — Unusual Characters in File Names](https://www.gnu.org/software/findutils/manual/html_node/find_html/Unusual-Characters-in-File-Names.html) — handling filenames with newlines and NUL-delimited output.
- [GNU Coreutils — wc invocation](https://www.gnu.org/software/coreutils/manual/html_node/wc-invocation.html) — distinguishing line counts from newline delimiters.
