# Reading Line by Line Without Unintended Data Modification

When reading a configuration or log file with a shell loop, you usually want to **process each line's content exactly as stored**. Yet a seemingly harmless snippet like `while read line; do echo $line; done` can strip leading/trailing spaces, interpret backslashes, split lines into multiple arguments, expand `*` into filenames, and append extra newlines on output. For configuration files, spaces, backslashes, and record boundaries are sometimes **meaningful data**, not cosmetic formatting.

This lesson belongs to the **Conditions and Loops** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. You will learn how to write line-by-line loops in Bash/POSIX `sh`, understand precisely which parts still change, distinguish text processing from byte preservation, and apply corresponding principles in PowerShell, CMD, pipelines, and CI/CD automation. Examples use demo files, are testable, and favor methods that **do not alter the original data**.

> **Core rule:** For newline-delimited text in Bash, start with `while IFS= read -r line || [ -n "$line" ]; do ...; done < "$file"`. If you need to **preserve every byte**, do not assume a line-reading loop is a faithful byte copy: it consumes line terminators, cannot store NUL in Bash variables, and can alter output if written back improperly.

## 1. What Levels of "Not Modifying Data" Exist?

Before choosing syntax, answer **which parts must remain intact**:

| Requirement | Example | Typically suitable technique |
| --- | --- | --- |
| Do not lose leading/trailing whitespace per line | `"  name  "` | `IFS= read -r` in Bash/POSIX |
| Do not interpret backslashes | `C:\logs\app.txt` | `read -r` |
| Do not split into words or re-glob | `*.csv`, `hello world` | Quote `"$line"` where used |
| Do not drop a final line lacking LF | File ends right after `DONE` | Check remaining content when `read` returns non-zero |
| Preserve LF vs. CRLF distinction | `\n` vs. `\r\n` | Identify line endings; avoid automatic normalization |
| Preserve trailing newline at end of file | Presence/absence of final LF byte | Distinguish successful `read` from EOF with leftover data |
| Preserve every byte, including NUL | Binary files | Byte-stream copy or byte-processing APIs |
| Preserve CSV/JSON record structure | CSV field containing newline | Format-aware parser |

A "read line by line" requirement normally means **extracting content between newline markers**. Line reading inherently **consumes the delimiter**. Consequently, **the contents of `line` are not identical to the entire raw byte sequence of the original physical line**. You must decide whether terminators need to be reconstructed on output.

### 1.1. Example of Files That Look Alike Yet Differ in Bytes

```text
File A (with trailing LF):      hello\n
File B (no trailing LF):        hello
File C (CRLF):                  hello\r\n
File D (two trailing LFs):      hello\n\n
```

A loop reading and writing `printf '%s\n' "$line"` can produce output **identical to File A** from File B, because it always appends an LF after the content. Likewise, if your code strips trailing CRs, File C turns into LF format. Such transformations may be right during **intentional normalization**, yet wrong when the requirement is **data preservation**.

## 2. Why `while read line; do echo $line; done` Is Dangerous

Consider this example that **should not be used** on uncontrolled data:

```bash
# INTENTIONALLY WRONG example for analysis; do not apply to real data.
while read line; do
  echo $line
done < ./input.txt
```

There are at least four distinct risks:

1. `read` without `-r` can process `\` as an escape character.
2. `read` without `IFS=` can split or trim leading/trailing whitespace according to `IFS` rules.
3. Unquoted `$line` can undergo **word splitting** and **pathname expansion** when placed in command arguments.
4. `echo` behaves differently across shells for `-n` or backslashes, and usually appends a newline.

Suppose the file contains the text:

```text
␠␠one␠␠two␠␠
C:\temp\report.txt
*.log
-n hello
```

In this illustration, each `␠` symbol represents **one literal space** (including the two trailing spaces); the symbol itself is not part of the original data.

The faulty snippet above can produce output different from the original data: lost spaces, lost backslashes, listing filenames instead of literal `*.log`, or treating `-n` as an option to `echo`.

**Do not fix four bugs by changing only one word.** Combine proper reading with proper variable usage.

## 3. The Bash/POSIX `IFS= read -r` Pattern

Foundational pattern:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '%s\n' "$line"
done < ./input.txt
```

In Bash, you can use `[[ -n "$line" ]]` instead of `[ -n "$line" ]`, though `[ ... ]` above works portably in POSIX `sh`.

| Component | Role | If omitted |
| --- | --- | --- |
| `IFS=` | Sets empty `IFS` **for the `read` command itself** | Edge whitespace can be trimmed |
| `read -r` | Does not treat backslash as an escape | `\` can be lost or alter line joining |
| `line` | Variable holding the content of the current read | Reading into multiple variables can trigger field splitting |
| `\|\| [ -n "$line" ]` | Accepts a final line with content but no LF | The final line can be dropped |
| `done < ./input.txt` | Opens file as loop stdin | Using a pipe alters variable scope and error codes |
| `printf '%s\n' "$line"` | Outputs one data argument with fixed format | `echo $line` can alter data |

### 3.1. `IFS=` Does Not Mean Clearing `IFS` for the Whole Script

`IFS= read -r line` sets `IFS` in the **environment of that single `read` invocation** so it does not split fields on whitespace. It does not require permanently mutating global `IFS` via `IFS=''`.

If another part of the script uses `IFS` to split data on a specific delimiter, unguarded changes to global `IFS` can affect later commands. Keeping the line-reading setting **local** is therefore easier to test.

### 3.2. Why `-r` Is Always Needed When Content Is Data

Without `-r`, backslashes in text can be interpreted by `read` to escape the next character; a backslash before a newline can also cause **line continuation**, merging two physical lines into one read.

Example Windows path:

```text
C:\data\reports\2026
```

To keep backslashes literally as data, use:

```sh
IFS= read -r line
```

When you actually **want** `read` to interpret backslashes as syntax, that is a different parser mode and must be stated in the data contract. Do not let defaults decide silently.

## 4. Use `printf` Instead of `echo` to Keep Content as Data

Predictable output in Bash and POSIX shells:

```sh
printf '%s\n' "$line"
```

The format string `'%s\n'` is a constant, while `"$line"` is data. It does not turn `$line`'s content into a `printf` format string, even if the line contains `%s`, `\n`, or starts with `-n`.

Avoid writing:

```sh
# INTENTIONALLY WRONG: data is used as the format string.
printf "$line"
```

If `line` contains `%s` or `\`, the content can be interpreted as format specifiers by `printf`, altering the output.

Comparison:

```bash
line='-n \t %s *.log'

# Use data as a single argument:
printf '%s\n' "$line"

# Unsuitable for preserving data intact:
# echo $line
# printf "$line"
```

### 4.1. Quote Variables When Passing to Other Programs

```bash
# One argument preserved intact:
some_tool "$line"

# Unsafe for arbitrary strings:
# some_tool $line
```

`some_tool` is an illustrative name. In Bash, `"$line"` prevents word splitting and pathname expansion of the value. It **does not automatically make data harmless to the target program**: if the program treats arguments starting with `-` as options, you must follow that tool's interface (e.g., passing `--` if supported).

### 4.2. Do Not Use `eval` on Data Lines

```bash
# INTENTIONALLY NOT RUN:
# eval "$line"
```

`eval` interprets **line content as shell code** rather than keeping it as data. For files editable by others, this can be a command injection vulnerability. Proper quoting protects argument boundaries, whereas explicitly calling `eval` instructs the shell to re-parse content as commands.

**Rule:** Reading a line **does not mean** executing that line as a command. If the file is configuration, use a config format parser; never `source`/`eval` untrusted content.

## 5. Final Line Without Newline: `read` Returns Failure Yet Still Populates Data

In Bash and POSIX shells, `read` normally returns `0` when reading a newline-terminated line, and **can return non-zero upon hitting EOF before a newline**. Even so, the target variable can **still hold the final chunk of data**.

Example of a file with two text lines where the second line **has no trailing LF**:

```text
first\n
second
```

A simple loop:

```sh
while IFS= read -r line; do
  printf '[%s]\n' "$line"
done < ./input.txt
```

may print only `[first]`, because on the iteration reading `second`, `read` returns non-zero due to the missing LF, preventing the loop body from running with the read value.

### 5.1. Common Pattern to Avoid Dropping the Final Line

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '[%s]\n' "$line"
done < ./input.txt
```

In the condition:

1. If `read` returns `0`, `[ -n "$line" ]` is not evaluated; the line is processed.
2. If `read` returns non-zero at EOF, the second part checks **remaining content in `line`**.
3. If text remains, the loop body runs one more time.
4. If no text remains, the loop stops.

This pattern is for **line-based text**. It does not automatically distinguish all I/O read errors from EOF. When critical data requires detailed I/O error detection or distinguishing a missing newline from corrupted data, use an API with explicit error reporting combined with status and source integrity checks.

### 5.2. Blank Lines and Empty Files

Case examples:

| Byte content of file | Iterations of Section 5.1 pattern | Notes |
| --- | ---: | --- |
| File with zero bytes | 0 | Immediate EOF |
| `abc\n` | 1 | One LF-terminated line |
| `abc` | 1 | Final line without LF still processed |
| `\n` | 1 | One empty line; `read` returns success |
| `abc\n\n` | 2 | Second empty line still processed |
| `abc\nxyz` | 2 | Final line without LF still processed |

**Distinguish blank lines from missing lines:** `[ -n "$line" ]` only governs **the EOF iteration lacking a newline**, not skipping all empty lines. When `read` reads a newline, the first condition succeeds even if `line` is empty.

### 5.3. Do Not Assume the Raw Loop Retains Line Endings

Inside `line`, the `\n` delimiter **has been consumed**. If you write:

```sh
printf '%s\n' "$line"
```

you are generating **a new LF**. For processing individual text records, that is usually fine. However, if the input's last line lacked an LF and output must match byte-for-byte, the output already differs.

## 6. When You Must Preserve Whether a Final LF Exists

In Bash, you can distinguish a successful `read` from EOF with leftover text and reconstruct line endings when writing back.

Example **for text files not containing NUL**:

```bash
input_file='./input.txt'
output_file='./output.txt'

# The output file will be created or overwritten.
while :; do
  if IFS= read -r line; then
    # read saw an LF: write content and LF.
    printf '%s\n' "$line"
  else
    # No LF before EOF: remaining data (if any)
    # is written WITHOUT appending an LF.
    if [[ -n "$line" ]]; then
      printf '%s' "$line"
    fi
    break
  fi
done < "$input_file" > "$output_file"
```

This example preserves **whether the final line has an LF**, provided:

- Input is line-based text representable by Bash.
- Other characters are not transformed inside the loop body.
- Reading proceeds normally without I/O errors or unexpected concurrent file edits.
- Output is written to a **different** file from the input.

**Do not use the same path** for both `input_file` and `output_file`: `> "$output_file"` can truncate the file **before the read loop starts**, destroying source data. If the goal is copying a file verbatim, a byte-copy tool such as `cp` is usually safer and simpler than a shell loop.

### 6.1. Important Limitation: Not a Binary Copy

The pattern above is not a solution for copying arbitrary bytes. Bash variables **cannot hold NUL bytes (`0x00`)**, and modern Bash versions may drop NULs when reading into a variable. Moreover, shell read loops do not provide I/O status, metadata, or consistency guarantees like a dedicated copy tool.

If the requirement is **byte-for-byte identical output**, prefer a standard byte-copy utility or byte-stream API and verify integrity as needed. Use a line loop only when you **genuinely want to process text lines**.

## 7. CRLF, LF, and Carriage Return Characters

On Unix, `read` with a newline delimiter typically strips `\n` yet leaves the `\r` byte at the end of the line content if the file has **CRLF**:

```text
Input bytes:  61 62 63 0d 0a
Text view:    a  b  c  \r \n
read result:  "abc\r"
```

Therefore, doing:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '<%s>\n' "$line"
done < ./windows.txt
```

can print a CR character before `>`, affecting string comparisons and terminal rendering. **That is not a bug in `IFS= read -r`**: it is keeping CR as data because it was only asked to strip LF.

### 7.1. Only Strip CR When CRLF Normalization Is Required

If the input contract strictly uses CRLF and you want to convert to LF, you can strip **one trailing CR** per line using Bash syntax:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  line=${line%$'\r'}
  printf '%s\n' "$line"
done < ./windows.txt
```

The `$'\r'` syntax and parameter expansion above require corresponding shell support; this specific example targets Bash. **This is an intentional transformation**, not "data preservation". If a valid record is allowed to end with a literal CR rather than a delimiter, blindly stripping it corrupts data.

In POSIX `sh`, if bulk CRLF conversion is genuinely required, use an appropriate text conversion tool and define the encoding; do not assume every shell supports Bash's `$'\r'` syntax.

### 7.2. UTF-8 BOM and Encoding

Some text files begin with a **UTF-8 BOM**, the byte sequence `EF BB BF`. Bash `read` does not interpret BOM semantics: these bytes can become **part of the first line's content**. That can cause a comparison against `"HEADER"` on the first line to fail.

Do not strip a BOM automatically if byte fidelity is required; if input is defined as UTF-8 with BOM and the goal is text parsing, handle the BOM **once at the start of the file** according to the chosen parser/encoding.

**Rule:** Do not conflate three distinct concerns: reading lines, decoding encoding, and normalizing line endings. Each is a separate decision and each can alter data.

## 8. Spaces, Tabs, and Whitespace-Only Lines

Consider two lines:

```text
␠␠key=value␠␠
\tkey=value\t
```

Here `␠` represents **one space**, and `\t` illustrates **one tab character**. In actual files, these are literal whitespace bytes, not the display symbols shown in the example.

If formatting whitespace is meaningful (indentation in config files, whitespace in logs, patch files), trimming whitespace can invalidate records.

Safe pattern to **inspect** content without shell splitting:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '<%s>\n' "$line"
done < ./input.txt
```

However, tabs **can be rendered by terminals as multiple columns**, making visual inspection unreliable. Use a byte-inspection tool when necessary:

```bash
od -An -tx1 ./input.txt
```

`od` here only reads the file and prints hex; it does not modify source data. If a file contains sensitive data, avoid printing full contents or hex dumps into public logs.

### 8.1. `read` into Multiple Variables Is Parsing, Not Preserving Whole Lines

```bash
# Suitable when INTENTIONALLY splitting fields; unsuitable for preserving a whole line:
IFS=: read -r user shell home
```

When multiple variables are given, `read` applies field splitting by `IFS` and assigns the remainder per shell rules. It **no longer** preserves a single intact line string. If you want to parse structured formats such as CSV, JSON, or escaped fields, use a format-specific parser instead of relying solely on `IFS`.

### 8.2. Never Use Unquoted `$line` in Command Position/Arguments

```bash
line='*.txt two words'

printf '<%s>\n' "$line"  # One single argument.
# printf '<%s>\n' $line # Can split into multiple arguments and expand globs.
```

If a line starts with `-`, even when quoted, an external program may interpret it as an option. Prefer application interfaces that accept **literal data**, use `--` when appropriate, and strictly avoid building commands by string concatenation followed by `eval`.

## 9. Loops Inside Pipelines and Lost Variables After Reading

The following syntax looks like sequential reading:

```bash
count=0

cat ./input.txt | while IFS= read -r line; do
  ((count += 1))
done

printf 'Count outside loop: %d\n' "$count"
```

In normal Bash, pipeline stages execute in **separate execution environments** (usually subshells). Incrementing `count` happens in the stage running `while`, yet **the outer shell's variable remains unchanged**. `count` outside the loop can remain `0` despite reading many lines.

There are exceptions involving `lastpipe` and Bash job control status, yet reliable scripts **should not depend on interactive/user session options**.

### 9.1. When Input Is a File, Redirect Directly into the Loop

```bash
count=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((count += 1))
done < ./input.txt

printf 'Count outside loop: %d\n' "$count"
```

`done < ./input.txt` makes `while` read the file as stdin without being the right-hand stage of a pipeline, so `count` updates in the script's active Bash context.

**Note:** Under `set -e`, `((count++))` can return failure status when the old value is 0. Using `((count += 1))` with a non-negative counter or `count=$((count + 1))` is more predictable.

### 9.2. When You Must Consume Output from Another Program

```bash
# Example streaming lines through a pipeline without needing count outside.
grep 'ERROR' ./input.txt |
while IFS= read -r line; do
  printf 'Matched: %s\n' "$line"
done
```

This still processes as a stream. However, if you need `grep`'s exit status, remember **the default status of an entire pipeline is the status of the last command**. Bash has `set -o pipefail` and `PIPESTATUS` to handle upstream stage failures; configure and read them at the right moment.

Bash also has **process substitution**:

```bash
count=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((count += 1))
done < <(grep 'ERROR' ./input.txt)

printf 'Matched lines: %d\n' "$count"
```

This pattern keeps `count` in the current shell, yet **the exit code of `grep` inside `<(...)` does not automatically become the exit code of `while`**. Hence it does not automatically solve detecting source read failures. When correctness matters, choose an invocation/status-capture pattern you can verify rather than only counting lines.

## 10. A Command Inside the Loop Can "Steal" stdin

This is a subtle bug: the `while` loop is reading from stdin, yet **a program called inside the loop body** also reads stdin, consuming data meant for the loop.

Illustrative scenario:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Current: %s\n' "$line"
  # If helper reads stdin, helper can consume subsequent lines.
  # helper "$line"
done < ./input.txt
```

An application can read its own stdin, and by default inherits file descriptor 0 pointing to the same file. If `helper` reads ahead, the next `read` iteration will no longer see the full remaining input.

### 10.1. Suppress `helper` stdin If It Needs No Input

In Unix shells, you can point `helper`'s stdin to `/dev/null`:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Current: %s\n' "$line"

  # Illustrative only for a real helper that does NOT need stdin:
  # helper "$line" < /dev/null
done < ./input.txt
```

**Do not do this if `helper` genuinely needs data from stdin.** In that case, design a separate input interface or allocate a dedicated file descriptor for the read loop.

### 10.2. Bash: Allocate a Dedicated File Descriptor for the Read Loop

```bash
#!/usr/bin/env bash

input_file=${1:-./input.txt}

# Runs in Bash environments only; requires a readable file.
exec {read_fd}< "$input_file"

while IFS= read -r -u "$read_fd" line || [[ -n "$line" ]]; do
  printf 'Line: %s\n' "$line"

  # Other programs still have an independent stdin (fd 0).
  # Only invoke trusted helpers if the task requires it.
done

exec {read_fd}<&-
```

`exec {read_fd}< "$input_file"` tells Bash to allocate a free file descriptor and store its number in `read_fd`. `read -u "$read_fd"` reads lines from that descriptor; `exec {read_fd}<&-` closes it when finished.

This is a **Bash feature**; do not assume it works in every POSIX `sh`. If the task simply reads one file and invokes no stdin-reading helpers, `done < "$input_file"` is usually simpler and clearer.

### 10.3. Control When Descriptors Are Closed

An open file descriptor can hold system resources or affect behavior when files are deleted or rotated. In long-lived scripts, close descriptors after use; in complex logic with multiple exit paths, design proper cleanup. Do not let an error inside the loop body bypass critical cleanup steps.

## 11. `if`, `break`, and `continue` Must Not Erase Data Semantics

Inside a loop, you may choose to **skip** or **transform** a record. That must be an explicit business decision, not an accidental side effect of syntax.

Example **processing non-empty lines only**:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  [ -n "$line" ] || continue
  printf '%s\n' "$line"
done < ./input.txt
```

This **intentionally drops blank lines**. You cannot describe the output as "preserving every line".

Example **skipping comment lines starting immediately with `#`**:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in
    '#'*)
      continue
      ;;
  esac

  printf '%s\n' "$line"
done < ./config.txt
```

If a line contains `"  # comment"`, it does **not** match `'#'*` because of the leading whitespace. That may be right or wrong depending on the comment definition. Write parsing rules explicitly instead of accidentally trimming whitespace before checking.

### 11.1. Do Not Use `[ $line = something ]`

```bash
# Avoid, unquoted variable:
# if [ $line = yes ]; then ...; fi

# In POSIX sh, quote both data operands:
if [ "$line" = 'yes' ]; then
  printf 'yes record\n'
fi
```

If `line` is empty or contains spaces, an unquoted `[ $line = yes ]` expression can produce the wrong number of arguments; if it contains glob characters, the shell can expand filenames. Quoting ensures the test compares the **original data string**.

### 11.2. Distinguish Line Count from Selected Record Count

If you use `continue` to skip comments and blank lines, update `total` and `selected` counters intentionally:

```bash
total=0
selected=0

while IFS= read -r line || [[ -n "$line" ]]; do
  ((total += 1))

  case "$line" in
    ''|'#'*) continue ;;
  esac

  ((selected += 1))
  printf 'Record %d: %s\n' "$selected" "$line"
done < ./input.txt

printf 'Total=%d, Selected=%d\n' "$total" "$selected"
```

This is **intentional filtering**, not verbatim copying. Document the rules clearly in variable names and when passing output downstream.

## 12. `set -e`, Read Errors, and Write Errors: Do Not Let Logic Stop Silently

In Bash, `set -e` (`errexit`) has **context-based** exceptions. A command returning non-zero does not always terminate the script; and an arithmetic command returning non-zero is not necessarily a system error.

The pattern:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '%s\n' "$line"
done < "$input_file"
```

places `read` in the **loop condition**, so non-zero at EOF is normal. Do not treat `read` returning non-zero at EOF as a fatal command failure and immediately `exit`.

### 12.1. When Output Fails

For example, the output destination is unwritable, or downstream closes a pipe early. `printf` can return a write error. If the system must **not silently report success**, check write status and handle it, keeping in mind that writing to a broken pipe can raise `SIGPIPE`.

```bash
if printf '%s\n' "$line"; then
  :
else
  code=$?
  printf 'ERROR: cannot write output (status %d)\n' "$code" >&2
  exit "$code"
fi
```

In more complex programs, close/flush errors and producer status can also matter. **A loop reading until EOF does not by itself prove every byte was read and written cleanly** if device errors occur or the source changes mid-run.

### 12.2. Do Not Open the Same File as Input and Output

```bash
# INTENTIONALLY WRONG: can erase input content before reading.
# while IFS= read -r line; do
#   printf '%s\n' "$line"
# done < "$file" > "$file"
```

The shell sets up redirections before running the loop body, and `> "$file"` can truncate the file before `read` fetches the first line. To transform data safely, write to a **distinct, securely created temporary file**, verify success, and then replace per procedure—never open the same path simultaneously to read and truncate.

**Do not confuse "reading without altering data in variables" with "writing without altering the original file".** Both concerns must be controlled separately.

## 13. PowerShell: `Get-Content` Reads Lines as Strings Without Keeping Delimiters

In PowerShell, you can process text files through a pipeline:

```powershell
Get-Content -LiteralPath '.\input.txt' -Encoding UTF8 |
    ForEach-Object {
        $line = $_
        Write-Output $line
    }
```

`Get-Content` normally emits each text line as a string object; `ForEach-Object` receives the current content via `$_`. However, **line delimiters are no longer in the emitted strings**. Writing those strings back with default tools can alter line endings, encoding, or the final newline.

Do not assume PowerShell uses Bash's `IFS= read -r` syntax. In PowerShell, string variables and object pipelines follow their own rules; use cmdlets or .NET APIs matching the required fidelity.

### 13.1. `-Raw` Keeps Content as One Large String, Not a Byte-Level Copy

```powershell
# One large string holding decoded text:
$text = Get-Content -LiteralPath '.\input.txt' -Raw -Encoding UTF8
```

`-Raw` normally preserves newline characters inside the **decoded string**, yet **can consume RAM proportional to the entire file**. Decoding and writing strings back out under a different encoding can alter original bytes. Therefore, do not treat `-Raw` as a "byte-preserving method" for arbitrary files.

### 13.2. PowerShell Pipelines Can Emit Empty String Objects

```powershell
Get-Content -LiteralPath '.\input.txt' |
    ForEach-Object {
        if ($_ -eq '') {
            Write-Output '[EMPTY LINE]'
        }
        else {
            Write-Output ('[{0}]' -f $_)
        }
    }
```

This exercise **intentionally changes representation** so you can observe blank lines. It does not produce an exact copy. In PowerShell, `if ($line)` evaluates an empty string as false, which can accidentally drop blank lines. When the goal is not dropping records, do not rely on **truthiness** to test whether a line exists; explicitly distinguish `$null` from `''`.

## 14. PowerShell/.NET `StreamReader.ReadLine()`

When stricter data-type control over the read loop is needed, PowerShell can use .NET:

```powershell
$path = '.\input.txt'

$reader = [System.IO.StreamReader]::new($path)

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        # $line can be an empty string: still a valid line.
        Write-Output ('Line=[{0}]' -f $line)
    }
}
finally {
    $reader.Dispose()
}
```

- `ReadLine()` returns a line **without its terminator characters**.
- `ReadLine()` returns `$null` at EOF.
- An empty line returns `''`, distinct from `$null`, so `$null -ne (...)` does not accidentally skip blank lines.
- `finally` ensures resource disposal after completion or error inside the loop.
- `StreamReader` decodes bytes according to encoding; when a specific encoding is required, select the appropriate constructor.

### 14.1. Do Not Write with `WriteLine` If Original Newlines Must Be Preserved

```powershell
$writer = [System.IO.StreamWriter]::new('.\output.txt')

try {
    $writer.WriteLine('first')
    $writer.WriteLine('second')
}
finally {
    $writer.Dispose()
}
```

`WriteLine()` uses the writer/environment newline setting, which may **differ from the input's original delimiter**. Moreover, the example writes two sample lines only. If you read input with `ReadLine` and write with `WriteLine`, information about whether each line ended with `\r\n` or `\n` and whether the final line lacked a newline **was already lost during reading**.

If exact bytes must be preserved, use a **byte stream** instead of line-oriented read/write APIs. For normalized text output, **explicitly specify** the desired encoding and newline; data transformation is then an intentional part of the task.

### 14.2. PowerShell File Error Handling

```powershell
try {
    Get-Content -LiteralPath '.\input.txt' -ErrorAction Stop |
        ForEach-Object {
            # Logic can inspect each line here.
            Write-Output $_
        }
}
catch {
    Write-Error ('Cannot read input: {0}' -f $_.Exception.Message)
    throw
}
```

`-ErrorAction Stop` turns non-terminating cmdlet errors into terminating errors so `catch` handles them. It does not automatically convert **every native program error** into an exception. For critical data, verify read status, output, and record structure rather than merely seeing the pipeline finish.

## 15. When Byte Reading Is Needed: Text Files vs. Binary Files Are Separate Tasks

Neither a Bash line-reading loop nor `StreamReader.ReadLine` can guarantee preserving these bytes:

- NUL bytes (`0x00`) in the file.
- Consumed newline delimiters.
- Invalid byte sequences under the active encoding.
- Differing newline sequences across lines if the parser normalizes them.

For binary files, use byte-level APIs or copy tools. Example that only reads and counts bytes in PowerShell/.NET:

```powershell
$stream = [System.IO.File]::OpenRead('.\input.bin')
[byte[]] $buffer = [byte[]]::new(65536)
[long] $total = 0

try {
    while (($readCount = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
        $total += $readCount
        # Only the first $readCount bytes are fresh data for this read.
    }
}
finally {
    $stream.Dispose()
}

Write-Output ('Bytes read: {0}' -f $total)
```

`buffer` has a fixed size; a single `Read` call may return **fewer** bytes than the buffer size. For multi-part data, keep reading until the API reports EOF while handling records **spanning across two chunks** if the format requires it.

In Bash, shell variables **cannot represent NUL bytes inside a string**. Do not use `$(cat file.bin)` to copy binary files. To copy bytes, use an appropriate byte-copy tool, such as `cp -- input.bin output.bin` on systems supporting `--`.

## 16. CMD `for /f` Is Not a Strictly Faithful Line Reader

In Windows Command Prompt, a common pattern:

```bat
@echo off
for /f "usebackq delims=" %%L in ("C:\Logs\input.txt") do (
    echo(%%L
)
```

`for /f` can iterate over text lines in a file, yet **does not preserve all lines by default**:

- It normally **skips blank lines**.
- It has a rule to **skip comment lines by `eol` character** (defaulting usually to `;`).
- It has limits on line length, encoding, and CMD variable expansion.
- `echo` is not an API for writing raw bytes verbatim.
- Characters like `%`, `!`, `^`, quotes, and delayed expansion can alter meaning in nested scripts.

If content must remain intact, **do not choose `for /f` as a lossless parser for arbitrary files**. On Windows, PowerShell and .NET provide far better control over lines, bytes, encoding, and error handling for complex tasks.

### 16.1. `type` Differs from `for /f`

```bat
type "C:\Logs\input.txt"
```

`type` displays file contents using CMD/console mechanics. It is not a loop that lets you process each record in a variable. Console display quality and encoding also do not prove output bytes or record data were preserved identically.

## 17. When Is a Physical Line Not a Data Record?

Reading lines accurately at the shell level is insufficient if the **data format** has different rules. For example:

| Data type | Can one LF be treated as a record boundary? | Approach |
| --- | --- | --- |
| Conventionally one-event-per-line log | Usually yes | `IFS= read -r` or line-oriented tools |
| JSON Lines (JSONL/NDJSON) | Yes, per one-JSON-value-per-line contract | JSON parser per line |
| Standard CSV | **Not always** | CSV parser aware of quotes and embedded newlines |
| Large JSON array | Not simply | Streaming JSON parser |
| XML | No | Structured/event-based XML parser |
| Unix filenames | Unsafe to use newline as delimiter | NUL-delimited or pathname list API |
| Binary files | No | Byte/chunk API |

### 17.1. CSV with Records Spanning Multiple Lines

```csv
id,comment
1,"first line
second line"
2,"single line"
```

These are **two data records** after the header per CSV rules, yet more than two physical lines. Using Bash `while read` to get "one CSV record per iteration" breaks record structure. Use a CSV parser that understands double quotes, commas, and newlines inside fields.

### 17.2. JSONL vs. Regular JSON

JSONL typically defines **one complete JSON value per line**. When the file contract holds, you can read line by line and **pass each to a JSON parser**, rather than splitting on commas or braces yourself.

A JSON document containing one multi-line array is **not** JSONL just because it has many newlines. To handle very large JSON under memory bounds, use an appropriate incremental/streaming parser.

### 17.3. Multi-Line Log Entries

A stack trace error can span many lines even though those lines are written consecutively. If the goal is processing "each log event", you need rules identifying event start/end rather than assuming every line is a separate event.

**Lesson:** a `read` loop can preserve the content of each physical line, yet it cannot infer business record structure on its own.

## 18. Filenames with Newlines: Do Not Turn Path Lists into "Text Lines"

On Unix, a filename can contain spaces, tabs, and **newlines**; however, it cannot contain NUL bytes or `/` characters inside a single path component. Therefore, the approach:

```bash
# INTENTIONALLY DISCOURAGED for parsing filenames:
# ls ./archive | while IFS= read -r filename; do
#   some_tool "$filename"
# done
```

is unsafe if filenames contain newlines, if `ls` formats output for a terminal, or if filenames are ambiguous when printed. That is a **filename-delimiting protocol problem** that `IFS= read -r` alone cannot solve.

### 18.1. Using NUL as Filename Delimiter in Bash

On systems with `find -print0` and Bash:

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'Found: %q\n' "$path"
done
```

- `find -print0` writes each pathname followed by a NUL byte.
- In Bash, `read -d ''` reads up to NUL; `-r` does not interpret backslashes.
- `"$path"` preserves each pathname as a single argument.
- `printf '%q\n'` is a **Bash-specific** mechanism to produce an escaped human-readable representation, **not a raw byte copy of the original pathname**.
- A `while` loop across a pipe may run in a subshell, so do not rely on outer counters changing.

If output must be passed onward to an automated program, keep the NUL protocol instead of converting to escaped lines unless the receiver explicitly agrees to decode that representation.

### 18.2. Paths Containing Spaces Are Not a Reason to Use `eval`

```bash
file='./reports/monthly report [final].csv'

# Pass literal filename as a single argument:
printf '%s\n' "$file"
```

Spaces and square brackets are protected by **argument quoting rules**, with no need to build command strings and call `eval`. Quoting matters both when receiving input paths and when passing them to subsequent tools.

## 19. Build a Small Test Suite and Inspect Bytes Instead of Guessing Visually

Test cases should include inputs likely to expose bugs:

| ID | Content | What must be preserved |
| --- | --- | --- |
| T1 | `"  alpha  \n"` | Leading and trailing spaces |
| T2 | `"C:\temp\file.txt\n"` | Backslashes |
| T3 | `"*.csv\n"` | Glob characters kept literal |
| T4 | `"-n hello\n"` | Prevent `echo` from treating as an option |
| T5 | `"\n"` | Blank line |
| T6 | `"last-without-LF"` | Final line still processed |
| T7 | `"last-with-LF\n"` | Trailing LF presence distinguished |
| T8 | `"abc\r\n"` | CRLF not silently turned into LF |
| T9 | `"100% done\n"` | Data containing `%` not treated as format string |
| T10 | Contains `0x00` | Must use byte methods, not Bash variables |

### 19.1. Create Demo Input (Without Modifying System Files)

Example running in Bash on an environment with `mktemp`, `printf`, and `cmp`:

```bash
demo_dir=$(mktemp -d) || exit 2

# Write to a NEW file inside the demo directory.
printf '  alpha  \nC:\\temp\\file.txt\n*.csv\n-n hello\n\nlast-without-LF' \
  > "$demo_dir/input.txt"

printf 'Demo input: %s\n' "$demo_dir/input.txt"
```

Inside `printf`'s **format string**:

- `\n` produces LF to separate lines.
- `\\` produces one literal backslash in the sample path.
- The final line lacks `\n` to test the missing-newline case.
- The file contains only NUL-free text, suitable for testing `read`/`printf`.

The demo directory is only created when the learner **actively runs** the snippet. Do not put real data into demo files that might be overwritten, and do not send demo logs containing sensitive info.

### 19.2. Comparing a Normal Loop with a Loop Tracking Final LF

A normal loop, good for **line processing**, though when re-printing it adds an LF to the final line:

```bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf '%s\n' "$line"
done < "$demo_dir/input.txt" > "$demo_dir/normalized.txt"
```

A loop preserving **final LF presence** for the demo text:

```bash
while :; do
  if IFS= read -r line; then
    printf '%s\n' "$line"
  else
    if [[ -n "$line" ]]; then
      printf '%s' "$line"
    fi
    break
  fi
done < "$demo_dir/input.txt" > "$demo_dir/reconstructed.txt"
```

Verify:

```bash
# GNU/BSD cmp usually supports -s for silent comparison.
if cmp -s "$demo_dir/input.txt" "$demo_dir/reconstructed.txt"; then
  printf 'Reconstructed text matches demo input bytes\n'
else
  printf 'Reconstruction differed\n' >&2
fi

if cmp -s "$demo_dir/input.txt" "$demo_dir/normalized.txt"; then
  printf 'Normalized output happened to match\n'
else
  printf 'Normalized output differs, as expected with missing final LF\n'
fi
```

This result **only demonstrates behavior on the specific demo dataset**; it does not turn a `read` loop into a general binary-copy utility. If tested on files containing NUL or if input is modified during reading, those conditions must be re-evaluated.

### 19.3. Inspect Raw Bytes Before and After Processing

```bash
od -An -tx1 "$demo_dir/input.txt"
od -An -tx1 "$demo_dir/normalized.txt"
```

The expected difference is the **trailing LF byte** of the normalized file. Using hex dumps helps distinguish spaces, tabs, CR, and LF that text terminals cannot display accurately.

**Do not use comparisons based solely on printed line counts** to verify byte fidelity. Output that looks identical in a terminal can still differ in newlines, encoding, or control characters.

## 20. Practical Problem: Process Each Record While Preserving Selected Content

Suppose you need to **filter out lines containing the literal string `" ERROR "`**, keeping all spaces and backslashes of the **selected lines**, and write them to a new output file. This is **intentional filtering**, not copying the entire file.

A Bash pattern:

```bash
#!/usr/bin/env bash

input_file=${1:-./events.log}
output_file='./selected-errors.log'

if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
  printf 'ERROR: input unavailable: %s\n' "$input_file" >&2
  exit 2
fi

# Note: output file is created or overwritten.
# Do not point output to the input file or the same file via symlink.
while IFS= read -r line || [[ -n "$line" ]]; do
  if [[ "$line" == *' ERROR '* ]]; then
    printf '%s\n' "$line"
  fi
done < "$input_file" > "$output_file"

printf 'Filtered output saved: %s\n' "$output_file"
```

Characteristics:

- Uses `IFS= read -r` to keep line content in the variable, minus the consumed LF delimiter.
- Uses `[[ "$line" == *' ERROR '* ]]` with **Bash pattern matching**: unquoted `*` acts as matching wildcards, while `' ERROR '` is the literal substring required in the line.
- Uses `printf '%s\n' "$line"` to preserve whitespace/backslashes of selected records on output, yet **each output line gets an LF**, even if the input's final line lacked an LF.
- The filter **drops non-matching lines**; this is an intentional data transformation and should be documented accurately.

### 20.1. When Exact Input File Bytes Are Needed

If the requirement is "just copy the source file to a new file, **modifying zero bytes**", the clearer way is:

```bash
# Run only when intentionally creating/overwriting the destination file.
cp -- ./input.txt ./output-copy.txt
```

`cp` is a file-level tool that does not pass bytes through Bash variables. If the file contains secrets or important metadata, still inspect file permissions, overwrite policy, and whether copying satisfies metadata requirements; "identical content bytes" **does not automatically guarantee** identical permissions/timestamps/ownership.

**Separate requirements:** "Filter records and preserve selected content literally" differs from "output file matches input file byte-for-byte". Do not use one line-reading loop to promise both.

## 21. Diagnostic Table: At Which Step Did Data Change?

When output does not match input, do not immediately blame `read`. Classify the transformation:

| Symptom | Likely cause | How to verify / fix |
| --- | --- | --- |
| Leading/trailing spaces lost | Missing `IFS=`, field splitting during `read` | Use `IFS= read -r` with one variable |
| Backslashes disappeared | Missing `-r` | Use `read -r` |
| `*.txt` turned into a file list | Unquoted `$line` | Use `"$line"` |
| `-n` string not printed as data | `echo` parsed an option | Use `printf '%s\n' "$line"` |
| `%s` or `\n` in data got interpreted | Data used as `printf` format string | Keep format fixed, pass data as argument |
| Last line dropped | `read` returned non-zero due to missing LF | `read ... \|\| [ -n "$line" ]` |
| Extra trailing LF in output | `printf '%s\n'` on a line lacking LF | Distinguish status of the final `read` |
| CR remains at end of each line | CRLF file; `read` only strips LF | Inspect bytes; strip CR only when normalization is required |
| Strange characters on first line | UTF-8 BOM or different encoding | Inspect leading bytes and encoding |
| Blank lines lost | `[ -n "$line" ]` placed in body, or CMD `for /f` | Define keep/drop rules for blank lines |
| Counter always 0 after loop | `while` ran in pipeline/subshell | Use loop redirection or another design |
| Some lines skipped | Helper inside loop consumed stdin | Use separate descriptor / suppress helper stdin where appropriate |
| I/O error seen yet output still published | Did not check read/write commands or pipeline status | Check exit statuses and do not publish partial files |
| CSV rows split wrongly | Fields contain newlines/quotes | Use a CSV parser |
| Filename with newline split apart | Using newline as pathname delimiter | Use a NUL-separated protocol |
| Binary file loses NUL bytes | Using Bash variables/line reader | Use byte APIs or copy tools |
| Source file content wiped out | `> "$file"` matches input path | Use a separate output file and safe update workflow |

### 21.1. Diagnostic Order

1. Inspect **input bytes** on a small case, not just terminal text display.
2. Identify which shell actually executes, e.g. Bash vs. POSIX `sh`; avoid Bash-only syntax in `sh`.
3. Check read syntax: `IFS=`, `-r`, variable name, and EOF condition.
4. Check variable usage syntax: quoting, `printf` format, regex/glob parsing.
5. Check whether commands inside the loop body read stdin, modify files, alter `IFS`, or exit early.
6. Check whether output underwent **newline/encoding normalization**.
7. Inspect stderr/exit codes of read/write operations and pipeline stages.
8. For critical data, compare test files with expected bytes using `cmp` or an appropriate checksum.

**Do not use checksums as a data-repair method:** checksums only detect differences against a trusted reference; they do not explain why a record changed or whether the transformation was allowed.

## 22. Practice Exercises with Answers

### Exercise A — Why Were Spaces Lost?

```bash
line='  alpha  '
printf '<%s>\n' $line
printf '<%s>\n' "$line"
```

**Answer:** the first line is unquoted so the shell can perform word splitting; edge spaces are lost. The second line keeps the string intact as one argument. Here the variable is assigned directly, before even considering `read`.

### Exercise B — Why Is Omitting `-r` Dangerous?

Input contains the line:

```text
C:\temp\logs
```

Compare `read line` with `IFS= read -r line`.

**Answer:** default `read` can interpret backslashes. `-r` requires preserving backslashes literally; `IFS=` avoids trimming edge whitespace.

### Exercise C — Final Line Without LF

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '[%s]\n' "$line"
done < ./input.txt
```

Suppose `input.txt` contains only `last`, without LF.

**Answer:** the loop still runs once with `line=last`. If `|| [ -n "$line" ]` is omitted, the line may not be processed.

### Exercise D — A File Containing Only One LF

Byte content `0a`.

**Answer:** the pattern in Exercise C runs one iteration with an empty string. It does **not** skip blank lines, because `read` saw the LF and returned success.

### Exercise E — Why Does `printf '%s\n' "$line"` Fail to Preserve EOF?

File contains `hello` without a trailing LF.

**Answer:** the fixed format `%s\n` **actively appends an LF** after the content. If the goal is preserving the trailing LF state, you must track whether `read` encountered an LF, or use byte-oriented copying when line processing is unnecessary.

### Exercise F — Is a `*.csv` Line a Glob?

```bash
line='*.csv'

printf '%s\n' "$line"
# Avoid: printf '%s\n' $line
```

**Answer:** with `"$line"`, the result is the literal string `*.csv`. Omitting quotes can expand into a list of matching files in the current directory.

### Exercise G — Format String Determined by Data

```bash
line='%s %s'
printf '%s\n' "$line"
# Avoid: printf "$line"
```

**Answer:** the first form is safe because `%s\n` is a fixed format and `line` is data. The second form treats the string inside `line` as a format string, risking unintended results.

### Exercise H — Loop Loses Counter

```bash
count=0
cat ./input.txt | while IFS= read -r line; do
  ((count += 1))
done
printf '%s\n' "$count"
```

**Answer:** the `while` loop may run in a pipeline stage/subshell, so `count` in the parent shell stays 0. If reading directly from a file, use `done < ./input.txt`.

### Exercise I — Helper Reads Away the Remainder

A `while` loop reads stdin from a file, yet the body calls a program that reads all of stdin.

**Answer:** the helper can consume subsequent lines intended for the read loop. If the helper needs no stdin, redirect the helper's stdin to `/dev/null`; if it does need stdin, design a separate channel or allocate a dedicated Bash file descriptor for the `read` loop.

### Exercise J — Is a CRLF Line Altered?

A line has bytes `61 62 63 0d 0a`, read with `IFS= read -r line`.

**Answer:** the LF delimiter is normally consumed, leaving CR at the end of `line`. Do not automatically strip CR if content must stay intact; normalize only when the data contract specifies it.

### Exercise K — PowerShell `ReadLine` Differs from Byte Reading

```powershell
$reader = [System.IO.StreamReader]::new('.\input.txt')
try {
    while ($null -ne ($line = $reader.ReadLine())) {
        Write-Output $line
    }
}
finally {
    $reader.Dispose()
}
```

**Answer:** `ReadLine` returns strings without line terminators and returns `$null` at EOF. Empty lines differ from `$null`. When writing back via `WriteLine`, line endings can change; use byte APIs when byte preservation is required.

### Exercise L — Can CMD `for /f` Preserve Every Blank Line?

```bat
for /f "usebackq delims=" %%L in ("input.txt") do echo(%%L
```

**Answer:** No. CMD `for /f` normally skips blank lines and has its own `eol`, encoding, and length rules. Do not use it as a lossless text reader for arbitrary files.

### Exercise M — CSV with Newlines Inside Fields

```csv
id,message
1,"line one
line two"
```

**Answer:** this is one data record spanning two physical lines. Even syntactically correct `read` **cannot parse CSV**. Choose a CSV parser that understands quotes and embedded newlines.

### Exercise N — NUL-Separated Filenames

```bash
find ./archive -type f -print0 |
while IFS= read -r -d '' path; do
  printf '%q\n' "$path"
done
```

**Answer:** NUL separates pathnames without confusing newlines inside filenames. `printf '%q'` only creates an escaped representation for human inspection; if output must be passed further automatically, keep the NUL protocol or an agreed structured format.

### Exercise O — Same Path for Input and Output

```bash
# Do not run:
# while IFS= read -r line; do printf '%s\n' "$line"; done < file.txt > file.txt
```

**Answer:** `> file.txt` can truncate the file before the loop reads any data. Use a different output path, a safe temporary file, and a verification workflow before replacing the original file.

### Exercise P — Output Looks Clean Yet Bytes Differ

Two files both display `hello` in the terminal; File A ends with LF, File B has no LF.

**Answer:** Terminal appearance is not enough to prove identical bytes. Use a hex viewer or byte-comparison tool, and clarify whether the trailing newline is part of the requirement.

## 23. Self-Check Questions

1. **Why can `while read line` alter content?** `read` applies `IFS` and backslash rules unless proper settings are used.
2. **What does `IFS=` before `read` do?** Prevents `read` from trimming/splitting whitespace by `IFS` when reading into one variable.
3. **What does `-r` do?** Prevents interpreting backslashes as escapes in the content being read.
4. **Why must `"$line"` be quoted on use?** To preserve a single argument boundary and prevent word splitting and glob expansion.
5. **Why use `printf '%s\n' "$line"` instead of `echo $line`?** A fixed format and quoted data are predictable, even for `-n`, backslashes, and spaces.
6. **Is `printf "$line"` safe?** No; data content can be interpreted as a format string.
7. **How can a final line without LF be dropped?** `read` returns non-zero before a newline, so the `while` body does not run on the last iteration.
8. **Why add `|| [ -n "$line" ]`?** To process remaining data at EOF even without an LF.
9. **Does the pattern above skip an LF-terminated empty line?** No; `read` sees the delimiter and returns success.
10. **Does `IFS= read -r` keep the LF inside the variable?** No; the LF delimiter is consumed.
11. **Why can `printf '%s\n'` change output bytes?** It always appends an LF, even for a final line that originally lacked one.
12. **Can a `read` loop copy binary files byte-for-byte?** Not reliably; Bash cannot store NUL bytes in variables and has other limits.
13. **What value does `line` get from a CRLF file in Bash?** Typically retains the trailing CR and drops the LF delimiter.
14. **Should every trailing CR be stripped automatically?** Only when the format requires CRLF normalization; otherwise data may be lost.
15. **How can a UTF-8 BOM interfere?** It prepends extra bytes/characters to the first line compared to the expected comparison string.
16. **Why does `cat file | while ...` sometimes lose counter variables?** The `while` stage runs in a different environment/subshell than the parent shell.
17. **What is the common way to read a file while keeping variables in Bash?** `while ...; do ...; done < "$file"`.
18. **Does process substitution automatically propagate the producer's exit status?** No; source error handling must be designed separately.
19. **Can a child program inside a loop drop lines?** Yes, if it inherits and reads the same stdin.
20. **How does a dedicated file descriptor help?** It gives the `read` loop an isolated source independent of helpers' stdin.
21. **Why quote in `if [ "$line" = 'yes' ]`?** Keeps string comparison valid for blank lines, spaces, and glob characters.
22. **Does `continue` in a filtering loop "preserve all data"?** It intentionally skips certain records; the policy must be documented.
23. **What does `-ErrorAction Stop` solve in PowerShell?** Turns eligible cmdlet errors into terminating errors handled by `catch`.
24. **What does `StreamReader.ReadLine()` return at EOF?** `$null`, distinct from the empty string of a blank line.
25. **Does `WriteLine()` preserve input LF/CRLF?** Not guaranteed; the writer emits newlines per its own configuration.
26. **Why is CMD `for /f` not a lossless line parser?** It skips blank lines and has its own `eol`, length, and encoding rules.
27. **Does CSV always have one record per physical line?** No; quoted fields can contain newlines.
28. **Why should Unix filenames not be delimited by newlines?** Filenames can contain newlines; NUL is a safer delimiter when tools support it.
29. **What happens if the same file is used for `<` and `>`?** The file can be truncated before reading, losing data.
30. **When should `cp` or byte APIs replace `while read`?** When the goal is preserving every byte rather than processing text records.

## 24. Checklist Before Using Line-Reading Loops in Automation

- [ ] Distinguished requirements for **preserving line content**, **preserving newline delimiters**, and **preserving every byte**?
- [ ] Identified format: line-based plain text, CSV, JSONL, JSON array, or binary?
- [ ] Used `IFS= read -r` with exactly one variable when whitespace/backslashes must stay intact?
- [ ] Handled a final line lacking LF, if permitted by the format?
- [ ] Decided whether the **exact** trailing LF at EOF must be preserved when writing output?
- [ ] Preserved blank lines if required by the contract?
- [ ] Quoted `"$line"` wherever a single argument boundary must be maintained?
- [ ] Used fixed `printf` format strings instead of letting line content act as the format?
- [ ] Avoided `eval`, `source`, and command substitution on untrusted data?
- [ ] Checked filenames or data values starting with `-` when passing to external programs?
- [ ] Explicitly defined handling of CRLF, BOM, encoding, and control characters?
- [ ] Avoided shell variables for binary files or data containing NUL?
- [ ] Handled CSV/JSON/multi-line log record boundaries with an appropriate parser?
- [ ] Avoided the `cat file | while` trap when variables are needed outside the loop?
- [ ] Checked whether helpers inside the loop body can consume stdin?
- [ ] Distinguished `read` at EOF from I/O/device errors when business logic requires detecting them?
- [ ] Checked stdout write errors, stderr, and pipeline exit codes instead of just inspecting output?
- [ ] When writing files, ensured output **does not collide** with input, even via aliases/symlinks?
- [ ] Tested with edge spaces, backslashes, literal globs, blank lines, CRLF, and a final line without LF?
- [ ] When fidelity is required, compared **actual bytes** instead of relying on terminal display or line count?
- [ ] Tested on the exact target shell/runtime (Bash, POSIX `sh`, PowerShell, or CMD) matching CI?
- [ ] Considered read permissions, concurrent file changes, protection of sensitive data, and consistency?

**Key takeaway:** `IFS= read -r` solves the two most common causes of unintended data modification in shell loops: **whitespace trimming/splitting** and **backslash interpretation**. Combined with `"$line"`, `printf '%s\n' "$line"`, and handling a final line lacking LF, you get a reliable text-reading loop for filtering, counting, and inspecting lines. However, newline delimiters are consumed, Bash variables cannot hold NUL, and formats like CSV can have multi-line records. Therefore, when the goal is **preserving every byte**, use byte-stream tools/APIs; when the goal is **processing structured records**, use a format-aware parser. That is how automation stays both accurate and testable.
