# NUL-Delimited Data

A file-listing program often prints one filename per line. This is readable, yet **not reliable enough for passing lists of paths between programs**: on Unix-like filesystems, filenames can contain spaces, tabs, and even newline characters. If data is delimited by newlines, a filename containing a newline can be misinterpreted as **two distinct names**.

The **NUL character** (byte value `0x00`) is a crucial solution when handling filename lists on Unix-like systems. Tools such as `find -print0` and `xargs -0` use the NUL byte to terminate each record. Because NUL cannot appear inside a valid Unix filename, name boundaries are preserved even when names contain whitespace, tabs, newlines, or shell special characters.

This lesson belongs to the **Data Processing** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to understand NUL-delimited data and how it combines with shell quoting, variables, pipes, and exit codes; to apply `find -print0`, `xargs -0`, `read -d ''`, and compatible tools; and to recognize limitations when moving to PowerShell, CMD, or CI environments for safe, verifiable automation.

## 1. What Is NUL? Not the Word “NULL” and Not a Newline

NUL is a control character with value **0** in ASCII, and byte `00` in UTF-8. When we say **NUL-delimited data**, we mean a sequence of **byte-oriented records** separated or terminated by byte `0x00`.

Example of two records `A` and `B`:

```text
Descriptive text view:  A  [NUL]  B  [NUL]
Hex byte view:          41  00     42  00
```

The `[NUL]` notation in the example is purely **illustrative**, not four or five literal characters in the stream. Similarly, `\0` is **notation representing** NUL in some languages/tools; a literal string made of a backslash and digit `0` does not automatically become byte `0x00`.

Comparing delimiters:

| Symbol | Common byte value | Role |
| --- | --- | --- |
| NUL | `0x00` | Terminates filename records or binary records under an agreed protocol. |
| LF (newline) | `0x0A` | Line terminator on Unix-like systems; allowed inside Unix filenames. |
| CR | `0x0D` | Carriage return; typically paired with LF as CRLF in Windows text. |
| Tab | `0x09` | Column whitespace; allowed inside Unix filenames. |
| Space | `0x20` | Causes errors easily if the shell performs unintended word splitting. |

In Bash/Linux, you can inspect **actual bytes** with the following command without creating files:

```bash
printf 'A\0B\0' | od -An -tx1
```

Hex output shows two `00` bytes:

```text
 41 00 42 00
```

Use `od` rather than looking only at the screen because many terminals **do not display** NUL characters. Never conclude a stream lacks NUL merely because no delimiter is visible on the terminal.

### 1.1. Why Is NUL Suitable for Unix Filenames?

At the standard Unix/POSIX pathname layer, a **filename component** cannot contain:

- The NUL byte (`0x00`), because pathname strings in traditional APIs are NUL-terminated.
- The slash `/`, because it separates path components.

Depending on filesystem and permissions, filenames **can contain** spaces, tabs, newlines, quotes, `*`, `?`, leading hyphens, and other non-NUL bytes. Because NUL is forbidden inside names, it serves as an unambiguous delimiter for **Unix pathnames**.

**Do not overgeneralize** that NUL is a suitable delimiter for arbitrary data. If a data field is allowed to contain byte `0x00`, a NUL-delimited protocol cannot distinguish data bytes from delimiters by itself. In such cases, use length-prefixed records, escaping, or a different data structure.

## 2. Why Are Newline-Delimited Filename Lists Error-Prone?

Suppose a directory contains three files:

```text
normal.txt
name with spaces.txt
line
break.txt
```

It looks like **four lines**, yet `line` and `break.txt` could be **one filename** containing a newline character in the middle.

A command like:

```bash
find . -type f -print
```

typically prints each pathname in newline-terminated text format. When inputs contain pathnames with newlines, **you cannot reliably determine filename boundaries merely by splitting on lines**.

Even if names have no newlines, the following is also unsafe:

```bash
# DO NOT USE to iterate over arbitrary filenames
for file in $(find . -type f -print); do
  printf 'Found: %s\n' "$file"
done
```

Reasons:

1. `$(...)` uses **command substitution**, collapsing output into a string.
2. Because it is unquoted, the shell performs **word splitting** on `IFS`: spaces, tabs, and newlines break names into multiple words.
3. After word splitting, **pathname expansion** can process `*`, `?`, `[` inside the data, generating unintended names.
4. Command substitution strips trailing newlines, discarding further record information.

Double-quoting the whole command substitution does not solve list boundaries either:

```bash
# Still NOT a valid list of pathnames
all_files="$(find . -type f -print)"
```

The result is **one string variable**, not an array of multiple filenames. If a pathname contains a newline, there is no reliable way to tell which newlines are delimiters and which belong inside a filename. Once boundaries are lost, replacing newlines with NUL **cannot accurately recover them** in the general case.

## 3. The Core Pair: `find -print0` and `xargs -0`

On many Unix-like systems, `find` provides **`-print0`** to print **each pathname followed by a NUL byte** instead of a newline; `xargs` provides **`-0`** to read arguments delimited by NUL bytes.

```bash
find . -type f -print0 | xargs -0 ...
```

The `...` is only a placeholder for a program and its arguments; it is not a complete command. Both sides must agree on the **same protocol**:

```mermaid
flowchart LR
    A["find traverses files"] -->|"pathname + 0x00"| B["Byte pipe"]
    B -->|"reads until NUL"| C["xargs -0"]
    C -->|"separate argv entries"| D["Target program"]
```

`-print0` and `-0` solve **argument boundaries**, without automatically guaranteeing that files are safe, remain present, or that the caller has permission to process them.

### 3.1. Safe Example with GNU `xargs`

Suppose `root` points to a trusted directory and you want to find files containing the literal string `ERROR`:

```bash
root=.
find "$root" -type f -name '*.log' -print0 |
  xargs -0 -r grep -Fl -- 'ERROR'
```

Explanation:

- `find "$root"` traverses from a defined directory rather than building a command from an unchecked shell string.
- `-name '*.log'` matches `.log` names; **the glob must be quoted** so `find` receives the pattern intact.
- `-print0` emits NUL-delimited pathnames.
- `xargs -0` turns each pathname into **one argument** even with spaces or newlines.
- `-r` (*no-run-if-empty*) is a **GNU xargs** option: do not invoke `grep` if there is no input. Behavior and flags can differ on BSD/macOS; check your actual `xargs`.
- `grep -F` searches literally, `-l` prints only matching filenames, `--` marks end of options if the `grep` version supports it.

**Note:** output from `grep -l` by default may return **newline-delimited filenames** again. The pipeline above is safe when **passing paths into `grep`**, yet if you intend to **pass `grep`'s filename output to another program**, you must request NUL-delimited output or use another mechanism. With GNU `grep`, `-Z` outputs NUL after each filename; distinguish `-Z` and `-z` in a later section.

Also check exit codes of `xargs` and `grep`: `grep` returns `1` when no matches are found; `xargs` may return an aggregate code distinct from the child command's code. Do not treat “no output” as proof the tool ran cleanly.

### 3.2. Using `find -exec` to Avoid Serialize/Parse Steps

When you simply need to run one program over found pathnames, you may not need the NUL protocol at all:

```bash
find "$root" -type f -name '*.log' \
  -exec grep -Fl -- 'ERROR' {} +
```

`find -exec ... {} +` builds a **real argument list** for the target command without creating a text list and re-splitting on whitespace. This syntax is often a portable, clean choice when the target program accepts multiple pathnames. Check how `find` reports errors and statuses of `grep` invocations on each system; not every exit code through `-exec` surfaces identically to invoking a single `grep`.

**When to use which approach?**

| Need | Approach |
| --- | --- |
| `find` searches then calls one program on the files | `find ... -exec program ... {} +` avoids an intermediate parser. |
| Pass pathname list over stdin to `xargs` | `find ... -print0 | xargs -0 ...`. |
| Bash needs to inspect each name in a loop | `find ... -print0 | while IFS= read -r -d '' ...`. |
| Need to store name list in Bash memory | `mapfile -d ''` (in supporting Bash) or an array, considering memory and producer errors. |
| Tool accepts only line-oriented input | Cannot be considered safe for arbitrary Unix names; use a tool/API supporting other boundaries. |

## 4. Reading Individual NUL Records in Bash

Bash supports `read -d delim` to choose the record-terminating character. With `-d ''` (**empty delimiter string**), Bash `read` reads up to **NUL**. Common form:

```bash
find "$root" -type f -print0 |
  while IFS= read -r -d '' path; do
    printf 'Path: %q\n' "$path"
  done
```

Three details must not be omitted:

1. **`IFS=`**: stops `read` from stripping or altering leading/trailing whitespace via field-splitting rules.
2. **`-r`**: preserves backslashes in paths; does not interpret backslashes as `read` escapes.
3. **`-d ''`**: stops at a NUL byte instead of newline. A record can contain newlines and still remain **one pathname string**.

`printf '%q'` is a **Bash printf** specifier that prints an escaped representation, helping distinguish names with spaces/newlines while debugging. Do not use this display text as a general data format for other programs; original boundaries remain intact inside `path`.

### 4.1. Practicing Difficult Filenames Using a Temporary Directory

The following example is for Bash on Unix-like systems with `mktemp` and `find` supporting `-print0`. It **creates test files only inside an isolated temp directory** and cleans up when the subshell exits:

```bash
(
  set -o pipefail
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  : > "$demo_dir/normal.txt"
  : > "$demo_dir/file with spaces.txt"
  : > "$demo_dir/"$'line\nbreak.txt'
  : > "$demo_dir/-leading-dash.txt"

  find "$demo_dir" -type f -print0 |
    while IFS= read -r -d '' path; do
      printf 'Found: %q\n' "$path"
    done
)
```

This snippet intentionally creates a pathname containing a **real newline** using Bash ANSI-C quoting `$'line\nbreak.txt'`. When traversed via `read -d ''`, that pathname remains **one argument/string**, never split in two.

- The `:` builtin produces no output; the `>` redirection creates an empty file.
- `mktemp -d` creates an isolated test directory; `trap` cleans up that directory when the subshell exits normally.
- `rm -rf -- "$demo_dir"` is safe here only because `demo_dir` was created by `mktemp` and confined to this example. **Never run `rm -rf` on user-supplied paths or unverified variables.**
- `set -o pipefail` makes the overall status reflect `find` failures rather than only the loop's status; active error handling is still needed if the application requires exact per-stage status.
- `trap EXIT` is not guaranteed to run on `SIGKILL`, power loss, or system crashes.

To observe the difference yourself, replace `-print0` with `-print` and read line-by-line in a **print-only** experiment. You will see the newline-containing name split wrongly; never feed such output into delete or overwrite actions.

### 4.2. EOF Is Not NUL; a Missing Trailing NUL Matters

`read -d ''` returns success when it finds the NUL delimiter. If the source ends with **a trailing data segment without a final NUL byte**, `read` may return non-zero because it hit EOF before the delimiter, even though the variable received the trailing data.

Hence the loop:

```bash
while IFS= read -r -d '' record; do
  printf '[%q]\n' "$record"
done
```

implicitly requires **every record to end with NUL**. This matches the contract of `find -print0`. If a custom protocol permits the final record to omit the delimiter, design explicit rules (and handle the EOF case separately). For data requiring integrity, a record missing its trailing NUL can be a **sign of a truncated stream**; do not silently treat it as valid.

### 4.3. A Loop Behind a Pipe May Run in a Subshell

In Bash, each pipeline component normally executes in a separate process/subshell environment (with configuration exceptions such as `lastpipe`). Therefore:

```bash
count=0

printf 'A\0B\0' |
  while IFS= read -r -d '' item; do
    count=$((count + 1))
  done

printf 'Count outside: %s\n' "$count"
```

The outer `count` normally stays `0`, because updates happened inside the loop stage of the pipeline. **This is not a NUL bug**, but variable-scope and pipeline semantics.

If you need to retain arrays/variables in the current shell, use Bash process substitution:

```bash
count=0
while IFS= read -r -d '' item; do
  count=$((count + 1))
done < <(printf 'A\0B\0')

printf 'Count: %s\n' "$count"
```

This keeps `count` in the calling shell, yet **the producer's exit code inside process substitution does not automatically become the loop's exit code**. When the producer is `find` or a program that can fail, use a separate mechanism to track errors; do not treat this snippet as capturing all failure statuses.

## 5. Why Cannot NUL Be Stored Inside a Bash String Variable?

Bash string variables **cannot hold NUL bytes** as internal data characters the way byte streams can. Consequence:

```bash
# DO NOT USE: command substitution does not preserve NUL
all_paths=$(find "$root" -type f -print0)
```

Do not do this. Bash drops NULs and may warn about **ignored null bytes in command substitution**, losing record boundaries. Re-splitting by spaces or newlines cannot restore general pathnames.

**Important distinction:**

- Each **individual filename** contains no NUL, so it can be stored in a Bash variable such as `path`.
- A **stream of multiple NUL-delimited names** should remain in a **pipe/binary file** or be **loaded into an array of elements** when read, never stored directly in one string variable.
- A Bash array preserves **element boundaries** natively without storing NUL delimiters inside elements.

### 5.1. Using a Bash Array with `mapfile -d ''`

In Bash versions supporting `mapfile`'s delimiter option (e.g., Bash 4.4+):

```bash
mapfile -d '' -t paths < <(find "$root" -type f -print0)

printf 'So file: %s\n' "${#paths[@]}"
for path in "${paths[@]}"; do
  printf 'Path: %q\n' "$path"
done
```

`mapfile -d ''` uses NUL as the delimiter; `-t` strips the delimiter from each element. Every filename becomes **one array element** even with spaces or newlines. However:

- The array must be allocated in memory; unsuitable for millions of paths or huge datasets.
- `< <(find ...)` uses **process substitution**, which does not guarantee detecting `find` failures automatically.
- Default Bash on some older macOS systems (such as Bash 3.2) lacks these options. Check your Bash version before relying on them.

For greater portability across Bash versions, use `while IFS= read -r -d ''` and append elements to an array:

```bash
paths=()
while IFS= read -r -d '' path; do
  paths+=("$path")
done < <(find "$root" -type f -print0)
```

This is still Bash, and still has the limitation regarding observing **producer** errors through process substitution. If you only process each file and discard it, prefer **streaming** via a loop rather than holding every pathname in RAM.

## 6. Tools with NUL-Delimited Modes Are Not Always Identical

Many GNU utilities have options to work with NUL-delimited records. However, **not every BSD/macOS/BusyBox version shares the same flags**, and some flags with similar letters have different meanings.

| Tool/option | Common meaning | Notes |
| --- | --- | --- |
| `find ... -print0` | Print pathname and NUL byte. | Available on many Unix-like implementations; verify on target system. |
| `xargs -0` | Read NUL-delimited arguments. | Common on GNU/BSD, though details and companion options may differ. |
| `sort -z` | Read/write NUL-terminated records. | Common in GNU coreutils; not basic POSIX syntax. |
| `uniq -z` | Process records by NUL instead of newline. | Verify tool and version. |
| `grep -z` | Treat input as NUL-delimited records/lines. | GNU grep and some implementations; changes anchor meaning and matching unit. |
| `grep -Z` | Use NUL **after filename** in output modes displaying filenames. | **Different from** `grep -z`. |
| `tr`, `od`, `xxd` | Process/inspect bytes. | Not all filtering actions with these tools preserve NUL boundaries. |

### 6.1. `sort -z` and `uniq -z` on Real Data

Example **for environments with GNU `sort`/`uniq`**:

```bash
printf 'pear\0apple\0pear\0' |
  LC_ALL=C sort -z |
  uniq -z |
  while IFS= read -r -d '' item; do
    printf 'Item: [%s]\n' "$item"
  done
```

Output shows two records `apple` and `pear` in byte order under `LC_ALL=C`. In the pipeline, every intermediate stage before `while` must support NUL; replacing `sort -z` with line-based `sort` corrupts record boundaries from that point onward.

For filenames containing newlines, printing `Item: [%s]` to the terminal may look confusing, yet **the `item` variable still holds one intact record**. When debugging paths, use `printf '%q\n' "$item"` in Bash to distinguish literal newlines from record boundaries.

### 6.2. Distinguishing `grep -z` and `grep -Z`

Two flags that often confuse learners:

- **`grep -z`** (in GNU grep) switches the input/output unit from **newline-delimited lines** to **NUL-delimited records**.
- **`grep -Z`** (*null*) terminates filename output with **NUL** instead of the usual character after filenames in modes such as `-l`.

GNU example:

```bash
printf 'red\0blue\0green\0' | grep -az 'blue' | od -An -tx1
```

`-z` makes `grep` process NUL records; `-a` treats input as text in this GNU example and avoids certain binary-handling branches of `grep`. The resulting bytes may include `62 6c 75 65 00` (i.e., `blue` and the NUL byte). For general data, check version, binary mode, locale, and output requirements.

If you want to **print a list of matching filenames** whose paths may contain newlines, use a matching `-Z` mode, e.g., on GNU grep:

```bash
find "$root" -type f -name '*.log' -print0 |
  xargs -0 -r grep -FlZ -- 'ERROR'
```

In this case, `grep -lZ` writes NUL-terminated pathnames; **stdout can be piped onward to a NUL-aware consumer**. Still, `xargs` may invoke `grep` multiple times and return an aggregate code; clarify exit-code requirements when no files or no matches exist.

### 6.3. `tr '\0' '\n'` Is Suitable Only for Constrained Display

Some people convert NUL data to newlines via:

```bash
printf 'A\0B\0' | tr '\0' '\n'
```

This is helpful for **quickly viewing harmless data** when records are guaranteed to contain no newlines. However, for arbitrary Unix pathname lists, the result becomes an **ambiguous format**, because a pathname with a newline looks like multiple pathnames.

**Do not convert NUL to newline mid-pipeline and then use newlines to parse/control file operations.** Only do it when sacrificing boundary safety is acceptable or the data contract forbids internal newlines.

## 7. Binary Safety, stdout, and Pipeline Exit Codes

A NUL-delimited protocol is a **byte-oriented** protocol. Therefore, every component in the pipeline must keep data in byte form without accidentally re-encoding, splitting lines, or mixing logs.

### 7.1. Do Not Merge stderr into NUL Data stdout

The following command easily corrupts the protocol:

```bash
# DO NOT DO THIS: text stderr can become garbage bytes inside the record stream
find "$root" -type f -print0 2>&1 |
  xargs -0 -r some_program
```

If `find` writes a permission error as text on stderr, `2>&1` mixes that **non-NUL-terminated** error message into stdout carrying NUL pathnames. `xargs -0` may interpret the error text as **a filename/argument**. This is both a correctness and safety bug.

The right approach is to **keep stderr separate**:

```bash
find "$root" -type f -print0 |
  xargs -0 -r some_program
```

`some_program` is just a placeholder name to replace with a verified real program. If errors must be logged, redirect stderr to a separate file or logging channel—**never mix it into the protocol stream**.

### 7.2. Using `pipefail` to Detect Producer Failures

In Bash, the default pipeline exit code is usually the status of the **last command**. `find` can fail while the downstream loop finishes normally, masking the overall failure.

Example:

```bash
(
  set -o pipefail

  if find "$root" -type f -print0 |
     while IFS= read -r -d '' path; do
       printf 'Path: %q\n' "$path"
     done
  then
    printf 'Pipeline thanh cong\n'
  else
    status=$?
    printf 'Pipeline that bai, ma: %s\n' "$status" >&2
  fi
)
```

Splitting lines in `if ... | while ...` is valid Bash syntax: the entire pipeline is the condition of `if`. `pipefail` makes the pipeline status reflect failures on either side per Bash rules. This is an **aggregate** status and does not tell you which stage failed if multiple stages failed.

### 7.3. Avoid Confusing `xargs` Exit Codes with Target Program Exit Codes

`xargs` can batch multiple calls and map failures to its own exit codes. On GNU xargs, for instance, code `123` indicates at least one child invocation exited 1 through 125; it does **not** mean the child program itself returned `123`.

If you need exact reporting of which file failed and its individual exit code, consider:

- A NUL-aware Bash loop invoking the program once per file and capturing `$?` after each call.
- `find -exec` with implementation-defined error reporting.
- An orchestrating program with separate pathname/argument APIs collecting per-item results.

Processing many files in one `xargs` call is faster in some cases, yet diagnostic granularity can be lower than a sequential loop.

### 7.4. Large Data and Backpressure

- A pipe transfers bytes through a bounded buffer. If the consumer is slow, the producer can **block on writes**; this is backpressure, not a NUL bug.
- A `mapfile` array holds the entire list in RAM. For large directory trees, streaming is usually more appropriate.
- If downstream closes early, the producer can receive `SIGPIPE`/`EPIPE`; under `pipefail`, the pipeline can report failure even when downstream collected all needed records.
- If a child process keeps the write end of a pipe open, the consumer may **wait indefinitely for EOF**; manage descriptor lifetimes carefully.
- A filename containing a newline can produce fake lines in logs; use escaped representations when reporting, while preserving the raw pathname for file operations.

## 8. PowerShell: Object Pipelines Are Not Equivalent to NUL Streams

PowerShell has an **object** pipeline. Typically:

```powershell
Get-ChildItem -LiteralPath . -File |
    ForEach-Object {
        "Path: $($_.FullName)"
    }
```

`Get-ChildItem` passes **`FileInfo` objects** to the next command. There is no need to serialize a pathname list to text and parse it back by newline or NUL to iterate files inside a PowerShell pipeline. When calling path-accepting APIs, use **`-LiteralPath`** to avoid wildcard parsing.

If PowerShell invokes native applications producing/consuming NUL-delimited bytes, distinguish carefully:

- **PowerShell objects** are not raw Unix stdin/stdout bytes.
- PowerShell may **decode text, split into lines, reformat, or re-encode** content across commands and versions.
- Do not assume piping `native-tool | native-consumer` in PowerShell preserves all NUL bytes across all versions and configurations. PowerShell 7.4+ improved byte-stream handling in certain redirection cases, yet exact behavior must be verified for the target operation and version.
- When byte-for-byte preservation is required, prefer **byte stream** interfaces or tested process/stream APIs over passing bytes through string variables and `Write-Output`.

### 8.1. Inspecting NUL from a Byte Array in PowerShell

This example **depends on no Unix tools** and creates no files:

```powershell
$bytes = [byte[]](0x41, 0x00, 0x42, 0x00)

$text = [System.Text.Encoding]::UTF8.GetString($bytes)
$parts = $text.Split(
    [char[]]@([char]0),
    [System.StringSplitOptions]::RemoveEmptyEntries
)

$parts | ForEach-Object { "Record: [$_]" }
```

The output consists of two records `A` and `B`. The code explicitly **decodes UTF-8** and splits on the NUL character; because the payload is ASCII, decoding is valid.

**Limitation:** Unix filenames at the byte layer may contain invalid UTF-8 byte sequences. Decoding with UTF-8 replacement mode alters invalid bytes so the name is no longer byte-intact. Thus this example illustrates **NUL-delimited text of known encoding**, **not** a universal solution for arbitrary Unix pathnames regardless of encoding.

### 8.2. Reading a NUL-Delimited File as Bytes

For a small file known to be UTF-8 and NUL-delimited, you can use .NET in PowerShell:

```powershell
$bytes = [System.IO.File]::ReadAllBytes('C:\temp\records.bin')
$text = [System.Text.Encoding]::UTF8.GetString($bytes)
$records = $text.Split([char[]]@([char]0), [System.StringSplitOptions]::None)
```

The path is illustrative; the file must exist. `ReadAllBytes` loads the **entire file into RAM**, unsuitable for large datasets. Using `None` preserves empty elements if any exist; if the protocol requires a trailing NUL, **check the final byte** to distinguish an empty trailing split artifact from an actual empty record. For integrity or large streams, use a byte-oriented parser with explicit data validation rules.

**Do not** use line-based text `Get-Content` to replace a NUL parser when the goal is preserving every byte boundary.

## 9. Windows CMD Has No Bash-Equivalent NUL-Aware Pipeline

`cmd.exe` has pipes and redirection, but CMD's `FOR /F` primarily **parses text by line/token**, not as a NUL-record consumer like Bash's `read -d ''`. Therefore:

```bat
for /F "delims=" %%F in ('dir /b') do @echo %%F
```

is a line-oriented text pattern in **batch files**, **not** a general method to read NUL-delimited bytes from external programs. CMD also has its own `%VAR%`, `!VAR!`, quoting, caret, and delayed-expansion rules, making multi-layer parsing of special characters error-prone.

On Windows, if the goal is local file traversal, prefer **PowerShell object pipelines with `Get-ChildItem`** or path API libraries instead of building and splitting text lists. If consuming NUL-delimited output from a Unix utility inside WSL/Git Bash, **keep processing within `-0`-capable tooling** or transfer via tested byte-stream APIs.

Another trap: CMD's Unicode output mode (`cmd /U`) can emit **UTF-16LE**, where many ASCII characters contain `00` bytes as **part of their character encoding**. **Do not** interpret every `00` byte in UTF-16LE as a filename delimiter; know the stream's protocol and encoding before parsing.

## 10. NUL and Data Safety: Rules You Cannot Skip

NUL-delimiting solves **one class of bugs**: boundaries between records that may contain newlines. It does **not** automatically protect against all file-handling risks.

| Risk | Mitigation |
| --- | --- |
| Names with spaces, tabs, newlines | Use `-print0`, `-0`, `read -r -d ''` or `find -exec`; quote `"$path"`. |
| Names starting with `-` | Use `--` if supported by program, or explicitly prefixed paths such as `./name`. |
| Names with globs/metacharacters | Never `eval` or `sh -c` from input; pass individually quoted argv entries. |
| Stderr mixed into NUL list | Keep stderr separate; never `2>&1` into the protocol stream. |
| Producer fails yet consumer succeeds | Enable `pipefail` in Bash and collect exit codes properly. |
| List too large | Stream instead of loading everything into arrays/memory. |
| Path traversal/symlinks | Restrict permissions and search scope, validate at time of use, never treat NUL as a sandbox. |
| Filename with newline faking log lines | Print escaped form when debugging; never re-parse display logs as raw lists. |
| Data containing internal NULs | Choose a protocol with length prefixes/escaping; NUL is no longer a unique delimiter. |
| File changed mid-traversal | Handle per-operation errors and mind TOCTOU race conditions. |

### 10.1. `-print0` Does Not Prevent Command Injection When Spawning a Second Shell

The following pattern **should not be used** for file lists from untrusted sources:

```bash
# UNSAFE: child shell will re-parse data string
find "$root" -type f -print0 |
  xargs -0 -I{} sh -c 'some_program {}'
```

Names containing quotes, semicolons, `$()`, or syntax characters can be **interpreted as commands** by the child shell. The solution is calling the program directly via argv:

```bash
find "$root" -type f -print0 |
  xargs -0 -r some_program --
```

This is valid only if your `xargs` supports `-r` and `some_program` supports `--`; replace the placeholder with a real program and check its CLI documentation. `-0` preserves arguments, **without guaranteeing the executable or file content is trusted**.

If a child shell is unavoidable, pass filenames via **positional arguments**, never interpolating names into shell code. Still, for most tasks, invoking the executable directly or using `find -exec` reduces risk better.

### 10.2. Being Readable and Saveable Does Not Equal Integrity

A consumer may stop early, a pipeline may fail, or an output file may run out of space. If you need to verify a complete list, check:

- Is there a trailing NUL after every record?
- Did the producer return a success exit code?
- Did the consumer actually process every record?
- If integrity is required, are counts, checksums, or verifiable data formats used?

Unix `tee` can copy bytes from a NUL stream to a file and stdout, yet does not verify completeness or guarantee durable storage. Never route that stream through a line-oriented text tool in the middle without verifying behavior.

## 11. Diagnostic Checklist for NUL-Delimited Pipelines

If a script reports wrong filenames or loses files with spaces/newlines, check in order:

1. **Check the source:** is the producer emitting `-print`, `-print0`, or another format? Is there one `00` byte after **every** record?
2. **Inspect output hex:** use `od -An -tx1` or a reliable hex dumper; terminals normally hide NUL.
3. **Check the consumer:** are `xargs -0`, `read -d ''`, or the matching parser enabled?
4. **Check quoting:** are pathname variables used as `"$path"`/`"${paths[@]}"`?
5. **Look for command substitution:** is `$(find ... -print0)` causing Bash to drop NULs?
6. **Check stderr:** is `2>&1` mixing error messages into the data stream?
7. **Check pipeline exit codes:** is producer failure masked because only consumer status is checked?
8. **Check variable scope:** does the `while` loop run in a pipeline subshell or use process substitution?
9. **Check tool support:** do `sort -z`, `grep -z`, and `xargs -r` exist on the real machine/runner?
10. **Check encoding:** is any stage converting bytes through UTF-8/UTF-16 text or a PowerShell object pipeline?
11. **Check the final item:** was the stream truncated and missing a trailing NUL?
12. **Before modifying/deleting files:** print escaped names and inspect the exact list; never run write/delete commands on mis-split output.

## 12. Practice Exercises

### Exercise A — Identifying NUL by Byte

Run in Bash/Unix-like:

```bash
printf 'cat\0dog\0' | od -An -tx1
printf 'cat\ndog\n' | od -An -tx1
```

Point out byte `00` and byte `0a` in each command. Why can a terminal display the two commands almost identically while they **do not share the same delimiting protocol**?

### Exercise B — Reading Two NUL Records

```bash
printf 'one\0two\0' |
  while IFS= read -r -d '' value; do
    printf 'Record: [%s]\n' "$value"
  done
```

Predict the loop count and output. Try replacing `-d ''` with default `read -r` and observe why EOF/newlines alter the behavior.

### Exercise C — Filenames with Spaces and Newlines

Run the `mktemp` example from section 4.1. Observe the `%q` representation of pathnames containing spaces, newlines, and a leading hyphen. Then replace `-print0` with `-print` **in a print-only test**; explain why one filename can turn into multiple “output lines” and why that output must never drive file deletion.

### Exercise D — Distinguishing `xargs -0` from Standard `xargs`

Suppose a producer outputs three filenames: `a.txt`, `file with spaces.txt`, and `line` + newline + `break.txt`, each NUL-terminated. Describe how `xargs -0` and default `xargs` build `argv` differently. With GNU xargs, explain the benefit of `-r` when zero records arrive.

### Exercise E — Bash Variables and Process Substitution

Why does the following **fail** to preserve boundaries?

```bash
paths=$(printf 'a\0b\0')
```

Replace it with a `while IFS= read -r -d ''` loop or a `mapfile -d ''` array (on supporting Bash versions). Explain the difference between a string variable holding **one pathname** and an array holding **multiple pathnames**; note how producer exit codes behave in process substitution.

### Exercise F — GNU `sort -z`, `uniq -z`, and Hex Inspection

```bash
printf 'b\0a\0b\0' |
  LC_ALL=C sort -z |
  uniq -z |
  od -An -tx1
```

Decode the output into two NUL-terminated records `a` and `b`. If one stage drops `-z`, does the result still preserve records?

### Exercise G — CI Pipeline Broken by Merged stderr

A script uses:

```bash
find "$root" -type f -print0 2>&1 |
  xargs -0 -r some_program
```

Identify two independent issues: **text error messages corrupting the protocol** and **`find` error codes being masked**. Propose how to keep stderr separate, enable `pipefail` in Bash, and pick a reliable executable. Do not assume `some_program` exists: substitute a verified real tool before running.

### Exercise H — PowerShell and CMD

In PowerShell, explain why `Get-ChildItem | ForEach-Object` does not need NUL-delimited pathname lists. If you must read an external NUL-delimited file, how would you use byte and encoding APIs? In CMD, why can `FOR /F` not replace a NUL parser, and why does UTF-16LE output containing `00` bytes not imply NUL-delimited records?

**Expected outcome:** learners understand NUL (`0x00`) as a **safe record delimiter for Unix pathnames**, know how to maintain the protocol from producer to consumer via `-print0`/`-0`/`read -d ''`, handle quoting, variable scope, exit codes, and stderr, and distinguish the limitations of Bash strings, GNU utilities, PowerShell object pipelines, and CMD in automation.
