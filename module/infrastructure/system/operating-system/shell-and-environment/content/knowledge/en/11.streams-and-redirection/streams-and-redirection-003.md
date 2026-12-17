# Reading from Files, Overwriting Files, and Appending

A command like `cat < input.txt > output.txt` may look simple, yet changing a single symbol alters data on disk: `>` **creates or overwrites**, while `>>` **appends**. Mistakenly using `>` on a log file holding history can wipe out old contents the moment the shell prepares to run the program. Confusing the output stream with the error stream can let you record normal results while missing error messages.

In the **Streams and Redirection** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson covers sending data **from a file into stdin**, writing **stdout to a file by overwriting**, and **appending** results to an existing file. It places these operations in the context of mastering shells, paths, quoting, environment variables, pipelines, exit codes, and safe scripting. The primary focus is Bash/POSIX `sh`, with comparisons to PowerShell and CMD so you do not misapply syntax across platforms.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the three standard streams **stdin**, **stdout**, **stderr** and file descriptor numbers `0`, `1`, `2` in Unix shells.
- Use `<`, `>`, `>>`, `2>`, `2>>` to read, overwrite, and append on the right stream in Bash/POSIX `sh`.
- Explain **who opens the file**, **when the file gets truncated**, and why a command that prints nothing can still erase old content.
- Use quoting to protect paths with spaces and read files line by line without corrupting contents during `read` processing.
- Distinguish writing stdout from writing stderr; understand `2>&1` and redirection **order**.
- Use `noclobber` along with a write-to-new-file workflow to reduce accidental overwrite risk.
- Choose corresponding syntax in PowerShell (`Get-Content`, `Set-Content`, `Add-Content`) and CMD (`type`, `>`, `>>`) when needed.
- Check input files, exit codes, line endings, encoding, and concurrent-append scenarios.

## 2. The Three Standard Streams Model of a Process

When started normally in a terminal, a program usually has these streams:

| Stream | Unix Number | Perspective from Program | Used For |
| --- | --- | --- | --- |
| **stdin** — standard input | `0` | Program **reads** | Input entered from keyboard, file, or pipeline |
| **stdout** — standard output | `1` | Program **writes** | Normal results, processed data |
| **stderr** — standard error | `2` | Program **writes** | Errors, diagnostics, warnings depending on program |

Basic diagram:

```text
                    Data-processing process
      stdin (0) ───────────────►│
      read from file / terminal │
                                ├────────────► stdout (1)
                                │              normal results
                                └────────────► stderr (2)
                                               error messages
```

Without explicit redirection, stdin typically comes from the terminal, and stdout/stderr typically go to the terminal. The shell can **swap the endpoints** of these streams with files, pipes, or other targets without requiring the program itself to know filenames.

Example:

```bash
printf 'Normal information\n'
printf 'Sample error message\n' >&2
```

The first command writes to **stdout**; the `>&2` syntax in the second command causes `printf` to write to **stderr**. When both go to the terminal, you may see two lines in the same window, yet they remain **two distinct streams**.

**Important:** file descriptors `0/1/2` and the `2>&1` notation below belong to Unix-style shell rules. PowerShell has its own *output streams* system with objects and stream numbers, while CMD has its own redirection mechanism. They share similarities, yet are not identical at the byte/encoding level.

## 3. Syntax Reference Table in Bash/POSIX `sh`

| Syntax | Meaning | Can Modify Target File? |
| --- | --- | --- |
| `command < input.txt` | Takes **stdin** from `input.txt` | Reads input file only |
| `command 0< input.txt` | Equivalent, explicitly stating fd `0` | Reads input file only |
| `command > output.txt` | Writes **stdout** to file, **overwriting/truncating** if it exists | **Yes** |
| `command 1> output.txt` | Same as `>` but explicitly specifying fd `1` | **Yes** |
| `command >> output.txt` | **Appends stdout** to the end of the file | **Yes** |
| `command 1>> output.txt` | Same as `>>` but explicitly specifying fd `1` | **Yes** |
| `command 2> errors.log` | Overwrites **stderr** into file | **Yes** |
| `command 2>> errors.log` | Appends **stderr** to file | **Yes** |
| `command > all.log 2>&1` | Redirects stdout to file, then points stderr to follow stdout | **Yes** |
| `command < in.txt > out.txt` | Reads stdin from one file, writes stdout to another | **Yes**, on the output file |

These symbols are processed by the shell **before running the target program** in the normal case. They are not regular arguments received by the program in `argv`.

Example:

```bash
# Use -- argument to specify a file path for a utility supporting --
cat -- 'input file.txt'

# Use redirection: the file is opened by the shell as cat's stdin
cat < 'input file.txt'
```

Both can print the same content, yet how the program receives data differs: the first passes a **filename via argument**, while the second passes an **already-open stream via stdin**.

**Do not put a space between the fd number and the operator.** `2>errors.log` redirects stderr; `2 > errors.log` can turn `2` into a normal argument and redirect stdout instead. Placing a space after the operator before the filename is optional, e.g. `2> errors.log` and `2>errors.log`.

## 4. Reading Data from a File with `<`

Syntax:

```bash
command < input.txt
```

This instructs the shell to open `input.txt` for **reading**, then attach that file to `command`'s **stdin**. The program reads bytes from stdin according to its own rules.

Example:

```bash
cat < notes.txt
```

`cat` needs no filename argument; it reads from fd `0`, which points to `notes.txt`. If the file contains:

```text
alpha
beta
```

stdout typically shows:

```text
alpha
beta
```

You can replace `cat` with a program designed to read from stdin:

```bash
sort < names.txt
wc -l < names.txt
```

`sort` sorts the input lines according to locale rules; `wc -l` counts **newline characters**, which does not necessarily match the visible line count if the last line does not end with a newline.

### 4.1. Distinguishing `< file` from the Argument `file`

```bash
wc -l < notes.txt
wc -l notes.txt
```

Both commands can count lines, yet their typical outputs differ:

- `wc -l < notes.txt`: `wc` reads from stdin, typically printing **only the count**.
- `wc -l notes.txt`: `wc` knows the filename from the argument, so it typically prints **the count along with the filename**.

Not every program reads stdin when given no arguments. Some programs only read filenames specified by the caller, or have special syntax to enable reading stdin. Consult the specific program's documentation.

### 4.2. Quoting Paths

```bash
input_file='december report.txt'
cat < "$input_file"
```

`"$input_file"` preserves spaces in the path as **a single filename**. Do not use `cat < $input_file` when data may contain whitespace, special characters, or wildcards.

In the target position of a redirection, shells have specific expansion rules; Bash may report an **ambiguous redirect** error if the result does not resolve cleanly to one file. Quoting avoids many ambiguous cases and is the recommended style.

### 4.3. When the Input File Does Not Exist or Is Unreadable

```bash
cat < missing.txt
```

If `missing.txt` cannot be opened, the shell typically reports an error and does not execute `cat` as expected. Causes may include a missing file, insufficient permissions, a wrong relative path, or an inaccessible parent directory.

Intentional check:

```bash
input_file='notes.txt'

if [[ -r "$input_file" && -f "$input_file" ]]; then
  cat < "$input_file"
else
  printf 'Cannot read regular file: %s\n' "$input_file" >&2
fi
```

`-r`/`-f` are preliminary checks; between checking and opening the file, filesystem state can still change. Therefore, **you must still handle errors from the actual read** if the script needs high reliability. On special filesystems, a path may not be a regular file yet still be readable via stdin, such as a FIFO; requiring `-f` is a **policy of this example**, not a mandatory rule of redirection.

## 5. Reading Line by Line with a `while ... read` Loop

A common task is reading a text configuration file, processing one line at a time without losing spaces:

```bash
input_file='lines.txt'

while IFS= read -r line || [[ -n $line ]]; do
  printf 'Line content: <%s>\n' "$line"
done < "$input_file"
```

Explanation:

1. `done < "$input_file"` redirects stdin for the **entire loop**, not just a single `read` command.
2. `IFS=` prevents `read` from stripping leading/trailing whitespace via default field splitting.
3. `-r` preserves backslashes instead of treating them as escapes.
4. `|| [[ -n $line ]]` allows handling a **final line without a newline character** if that line contains data.
5. `"$line"` preserves the line's content when printed.

The snippet above uses **Bash** syntax (`[[ ... ]]`). In POSIX `sh`, use the equivalent test expression:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '<%s>\n' "$line"
done < "lines.txt"
```

With untrusted input, never turn each line into a shell command via `eval`, nor use unquoted expansion to pass whole lines to another program.

### 5.1. Why Use `<` Instead of a Pipe Here?

Compare the two Bash forms:

```bash
while IFS= read -r line; do
  printf '%s\n' "$line"
done < lines.txt
```

and:

```bash
cat lines.txt | while IFS= read -r line; do
  printf '%s\n' "$line"
done
```

In many shells and Bash modes, the loop on the right-hand side of a **pipeline** can run in a **subshell**, causing variables updated inside the loop not to persist afterward in the parent shell. With `< file` redirection, the `while` loop normally runs in the script's current context, which is convenient if you need to keep counters after the loop.

Pipeline/subshell behavior differs across shells and options like Bash's `lastpipe`; this is why you should choose syntax by goal, not merely out of habit.

## 6. Writing stdout to a File with `>`: Create or Overwrite

Syntax:

```bash
command > output.txt
```

If `output.txt` does not exist and permissions allow, the shell normally **creates a new file**. If the file already exists and opening succeeds, the shell normally **truncates the file to length 0** and then lets `command` write new stdout data.

Example:

```bash
printf 'New version\n' > report.txt
```

Afterward, if you run:

```bash
printf 'Replaced\n' > report.txt
```

the old `New version` content is gone: the file usually contains only `Replaced` and a newline. The `>` symbol is an operation that **replaces existing content**, not merely "picking a display target".

### 6.1. Overwriting Can Happen Before the Command Actually Runs

Illustrative example—**do not run on a file you want to keep**:

```bash
command-does-not-exist > output.txt
```

In Unix shells, opening `output.txt` with `>` can already **create or truncate the file**, even if the shell later discovers the program does not exist or the program produces no data.

Similarly:

```bash
printf '' > output.txt
```

This command can turn `output.txt` into an empty file even though it writes zero characters to stdout. Do not use "the command printed nothing" as a reason to assume `>` did not alter the file.

### 6.2. Writing Exact Strings While Preserving Spaces

```bash
message='End of day report'
printf '%s\n' "$message" > report.txt
```

Use `printf` with a **fixed format** rather than `printf "$message"`: if the data contains `%s`, `\`, or special characters, it should not be interpreted as a format string. `echo` differs across shells in how it handles `-n` and backslashes, so `printf` is generally more predictable for automated data writing.

### 6.3. Overwriting Differs from Partial Content Updates

`>` **does not** search for an old line and edit only that line. It opens the file stream in a mode that can truncate existing contents; whatever the program writes becomes the new file's contents.

If you need to modify a structured configuration, edit a JSON line, or replace part of a file, use an appropriate format-handling tool, write to a new file, and inspect it rather than assuming `>` supports partial edits.

## 7. Appending with `>>`: Adding Data to the End of a File

Syntax:

```bash
command >> output.txt
```

If the file does not exist, the shell normally creates it. If the file already exists, new stdout data is **appended to the end** without actively truncating existing content.

```bash
printf 'Start\n' > activity.log
printf 'Step 1: OK\n' >> activity.log
printf 'Step 2: OK\n' >> activity.log
```

Expected content:

```text
Start
Step 1: OK
Step 2: OK
```

`>>` is very useful for simple logs, adding per-run results, or saving test history. However, it has limitations.

### 7.1. Appending Does Not Automatically Add a Newline

```bash
printf 'A' > letters.txt
printf 'B' >> letters.txt
```

The result is `AB`, **not**:

```text
A
B
```

If each record must sit on its own line, **explicitly write `\n`**:

```bash
printf 'A\n' > letters.txt
printf 'B\n' >> letters.txt
```

When an existing file **does not end with a newline**, even appending a new record containing `\n` will attach it onto the end of the previous record. Maintaining file formatting is the responsibility of the application or script, not the `>>` operator.

### 7.2. Concurrent Appending Is Not a Complete Logging System

If **multiple processes** simultaneously `>>` to one file, the operating system and filesystem may provide some guarantees about append positioning for individual writes, yet **do not guarantee that every long logical record or sequence of multiple writes stays contiguous** without interleaving from other processes.

On network filesystems, behavior also depends on server, mount, and application mechanisms. For critical logs, multi-process workloads, or structured data, use a logging service, synchronization/locking mechanisms, or a format with explicit recording policies rather than relying solely on `>>`.

### 7.3. `>` and `>>` Do Not Replace `mkdir`

If the parent path does not exist:

```bash
printf 'Information\n' > logs/today.log
```

the shell may report an error because it cannot open the file. Redirection can create the **final file** when permissions allow, yet **does not automatically create parent directories**.

If you genuinely want to create the directory, make that operation explicit:

```bash
mkdir -p -- logs
printf 'Information\n' >> logs/today.log
```

Both commands above affect the filesystem; only run them inside a directory where you have verified permissions and paths.

## 8. Redirecting stderr: `2>` and `2>>`

By default, `>` and `>>` typically affect **stdout**, not stderr. For example:

```bash
{
  printf 'Normal result\n'
  printf 'Simulated error message\n' >&2
} > result.txt
```

`result.txt` receives the normal line. The error line may still appear on the terminal because fd `2` **has not** been redirected.

To split into two files:

```bash
{
  printf 'Normal result\n'
  printf 'Simulated error message\n' >&2
} > result.txt 2> errors.log
```

If you want to **append** errors:

```bash
{
  printf 'Another error message\n' >&2
} 2>> errors.log
```

When reading syntax, remember:

- `1>` or `>`: writes **stdout**.
- `2>`: writes **stderr**, potentially truncating an old error file.
- `2>>`: **appends stderr**.
- `2>&1`: points stderr to the **current target** of stdout; it **does not** mean writing to a file named `1`.

### 8.1. Merging stdout and stderr into the Same File

```bash
{
  printf 'Result\n'
  printf 'Warning\n' >&2
} > combined.log 2>&1
```

The shell executes from left to right:

1. `> combined.log`: switches stdout to `combined.log`.
2. `2>&1`: makes stderr follow the **newly set stdout target**.

Both streams go into the same file. If you reverse the order:

```bash
{
  printf 'Result\n'
  printf 'Warning\n' >&2
} 2>&1 > result.txt
```

then stderr is connected to stdout's target **before** stdout switches to `result.txt`; stderr may still appear on the terminal while only stdout writes into the file.

**Important rule:** redirections **are processed in the order written**. Never treat `> file 2>&1` and `2>&1 > file` as equivalent.

### 8.2. Avoid Opening the Same File Independently for stdout and stderr

Do not write:

```bash
# NOT RECOMMENDED
some_command > combined.log 2> combined.log
```

Two independent file opens can cause write positions and contents to collide or overwrite each other unexpectedly. If you want to merge both streams to one destination, use `> combined.log 2>&1` when supported by the shell and recognize that ordering between writes from the two streams still depends on buffering and scheduling.

## 9. How `<`, `>`, `>>` Differ from Pipelines and `tee`

| Mechanism | Example | Purpose |
| --- | --- | --- |
| **Input redirection** | `sort < input.txt` | Takes data from a file as stdin |
| **Output overwrite** | `sort < input.txt > sorted.txt` | Writes results to a file, replacing old content |
| **Output append** | `sort < input.txt >> history.txt` | Appends results to the end of a file |
| **Pipeline** | `cat input.txt | sort` | Connects stdout of previous command to stdin of next command |
| **`tee`** | `sort < input.txt | tee sorted.txt` | Prints results to stdout while also writing to a file |
| **`tee -a`** | `sort < input.txt | tee -a history.txt` | Prints while **appending** to a file |

By default, `tee` usually **overwrites** the target file, while `tee -a` appends. It is a **separate program** reading stdin and writing to multiple destinations, not a shell redirection operator.

Example:

```bash
printf 'b\na\n' | sort | tee sorted.txt
```

The output is printed in the terminal **and** written to `sorted.txt`. By contrast:

```bash
printf 'b\na\n' | sort > sorted.txt
```

only writes final stdout to the file; there is no duplicate copy of normal output in the terminal.

### 9.1. Exit Codes with Pipelines

In Bash, a normal pipeline's exit code is the status of the **last command**. If the data-processing command fails yet `tee` still succeeds, checking only `$?` after the pipeline may fail to detect the earlier error.

```bash
# Run in a subshell so parent terminal options do not change
(
  set -o pipefail
  printf 'b\na\n' | sort | tee /dev/null
)
```

`pipefail` is a feature of Bash and certain other shells, **not** a mandatory POSIX `sh` option. It gives the pipeline an error status if any component fails. In scripts requiring portability, design error catching around the target shell's actual capabilities.

Do not use a pipeline with `tee` into an important file just to "test a command" without checking whether it overwrites or appends.

## 10. Integrated Practice in a Temporary Directory

The example below demonstrates **reading from a file, overwriting, and appending** in one workflow, while creating data only inside a fresh temporary directory. Read the entire example before running:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  input="$demo_dir/input.txt"
  output="$demo_dir/output.txt"

  # Create input data.
  printf 'alpha\nbeta\n' > "$input"

  # 1. Read from file via stdin.
  printf 'Input:\n'
  cat < "$input"

  # 2. Overwrite output data with uppercase text.
  tr '[:lower:]' '[:upper:]' < "$input" > "$output"

  # 3. Append one more line.
  printf 'GAMMA\n' >> "$output"

  # 4. Inspect result.
  printf 'Output after append:\n'
  cat < "$output"
)
```

Illustrative output in an environment with `mktemp`, `tr`, and `cat`:

```text
Input:
alpha
beta
Output after append:
ALPHA
BETA
GAMMA
```

Explanation:

1. `mktemp -d` creates a **separate new directory**; both input and output files live only there.
2. `printf ... > "$input"` writes the initial data.
3. `cat < "$input"` reads from stdin connected to the file.
4. `tr ... < "$input" > "$output"` reads one file and writes results to **another file**, without overwriting the file being read.
5. `printf ... >> "$output"` **keeps previous lines** and appends `GAMMA`.
6. `trap ... EXIT` cleans up the temporary directory just created by the script; `(...)` isolates the trap and variables from the parent shell.

Never replace `demo_dir` with a real data directory just to test. If testing on systems lacking these utilities, use a **dedicated test directory** in a platform-appropriate way, and never run recursive deletions with uncontrolled path variables.

## 11. Dangerous Mistakes: Same File at Both Ends, and File-Open Order

### 11.1. Never Read and Overwrite the Same File via Redirection

```bash
# DANGEROUS: can lose file contents
cat < report.txt > report.txt
```

The shell can open the input file for reading, then open **that exact same file** for overwriting; the output open truncates its contents before `cat` has a chance to read. Putting `<` before `>` does not protect the data: the read descriptor still points to the same truncated file.

Similar mistake:

```bash
# DANGEROUS if input and output are the same file
sort < records.txt > records.txt
```

**Safer approach:** write to a **different new filename**, verify the results, and only then decide whether to replace the old file through a controlled procedure. For critical documents, account for backups, file permissions, encoding, filesystem characteristics, and replacement atomicity; no single rename recipe guarantees safety across every platform.

### 11.2. Redirection Order Can Determine Which File Is Affected

The following two patterns do not guarantee identical side effects if opening input fails:

```bash
# Illustration, DO NOT RUN on files to preserve
cat < missing.txt > output.txt

# Reverse open order:
cat > output.txt < missing.txt
```

The shell processes redirections **from left to right**. If input cannot be opened, the first case typically stops before opening output. In the second case, `output.txt` may already be **created or truncated** before the shell detects `missing.txt` does not exist.

Therefore, if the output file matters, **do not rely on redirection order as a primary safety mechanism**. Verify the input path and write deliberately to a new file.

### 11.3. Relative Paths Depend on Working Directory

```bash
printf 'data\n' > output.txt
```

`output.txt` will sit inside the command's **current working directory**, not necessarily next to the script. When run from CI or a service, the working directory may differ from a personal terminal.

To avoid writing in the wrong place, establish the path clearly and check:

```bash
pwd
output_file='/verified-path/output.txt'
printf 'data\n' > "$output_file"
```

The path above is **illustrative**; do not run without replacing it with a real writable path.

## 12. Reducing Overwrite Risk: `noclobber` and Writing to New Files

Bash supports `noclobber` mode (also present in many POSIX shells):

```bash
# Enable only inside a subshell and use a separate temp directory
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  printf 'Initial data\n' > "$demo_dir/result.txt"
  set -C

  # For an existing file, > is normally rejected to avoid truncation.
  if printf 'Replacement data\n' > "$demo_dir/result.txt"; then
    printf 'Warning: overwrite succeeded\n'
  else
    printf 'Blocked overwrite of existing file\n'
  fi
)
```

`set -C` / `set -o noclobber` tells the shell to avoid overwriting **existing** files using `>` redirection in the cases protected by this mode. Some shells support `>|` to **intentionally overwrite despite noclobber**:

```bash
# Syntax example, DO NOT use on important files:
printf 'Replacement content\n' >| result.txt
```

**Limitations:**

- `noclobber` **does not** replace choosing the right path or backup procedures.
- It does not turn `>>` into a "do not append" operation. Appending to an unintended file still alters data.
- Specific behavior with non-regular files, symbolic links, and multi-process situations can depend on the shell and filesystem.
- `set -C` changes the current shell's behavior; use a subshell so you **do not alter** the terminal permanently during testing.

When you want "create only if absent", `noclobber` can serve as a precautionary layer, yet a more reliable workflow still verifies targets, checks errors, and manages output data.

### 12.1. Checking Write Success Status

In a Bash script:

```bash
output_file='result.txt'

if printf 'Record\n' >> "$output_file"; then
  printf 'Appended successfully\n'
else
  status=$?
  printf 'Append failed (code %s)\n' "$status" >&2
fi
```

`if ...; then ... else ... fi` catches failures of either the command or the file-opening step. In the `else` branch, `$?` must be captured **before** calling another command. Do not write `if ! command; then status=$?` and treat that as the original error code, because `!` inverts the status.

If logs contain sensitive info, never automatically print full file contents or error messages containing secrets to the terminal or public logs.

## 13. PowerShell: Reading Files and Writing Content

PowerShell handles pipeline data as **objects**, not merely bytes. When working with text, the following cmdlets are usually clearer than copying `<`/`>` verbatim from Bash:

| Need | Bash | PowerShell |
| --- | --- | --- |
| Read text from file | `cat < input.txt` | `Get-Content -LiteralPath './input.txt'` |
| Read entire text as one string | Depends on program reading stdin | `Get-Content -LiteralPath './input.txt' -Raw` |
| Write new/overwrite text | `printf ... > output.txt` | `Set-Content -LiteralPath './output.txt' -Value '...'` |
| Append text | `printf ... >> output.txt` | `Add-Content -LiteralPath './output.txt' -Value '...'` |
| Redirect PowerShell stdout to file | `command > output.txt` | `command > './output.txt'` (via PowerShell's file-writing mechanism) |
| Append output stream | `command >> output.txt` | `command >> './output.txt'` |

PowerShell example:

```powershell
# Paths are examples only; run in a separate test directory.
$inputFile = './input.txt'
$outputFile = './output.txt'

# Read text; -Raw returns contents as a single string.
$text = Get-Content -LiteralPath $inputFile -Raw

# Overwrite output, then append one line.
Set-Content -LiteralPath $outputFile -Value $text -Encoding UTF8
Add-Content -LiteralPath $outputFile -Value 'Additional record' -Encoding UTF8

# Read back.
Get-Content -LiteralPath $outputFile
```

**Note:** this is **text** processing, not an exact byte-for-byte copy of the input file. `Set-Content`/`Add-Content` may adjust newlines/encoding depending on parameters and version. If the task is **copying an entire file including binary**, use a dedicated copy tool such as `Copy-Item`, rather than reading text and rewriting it.

### 13.1. PowerShell Does Not Use `< file` Like Bash

In PowerShell, Bash-style `<` input redirection **is not supported the same way**. To feed file contents into a PowerShell command, you normally use `Get-Content` and a pipeline:

```powershell
Get-Content -LiteralPath './input.txt' | ForEach-Object {
    "Line: $_"
}
```

Or use a cmdlet with `-Path`/`-LiteralPath` parameters accepting a path directly. If you need to pass **raw bytes** as stdin to a native program, check how your PowerShell version handles pipelines and encoding; in many cases you must use .NET stream APIs or an appropriate launcher instead of assuming `Get-Content | native.exe` matches Bash's `native.exe < file`.

### 13.2. `>` and `>>` in PowerShell Do Not Necessarily Write the Same Bytes as Bash

PowerShell has distinct streams (success, error, warning, verbose...) and **formatting/encoding** rules when writing output to files:

```powershell
'First line' > './output.txt'
'Next line' >> './output.txt'
```

These operations can overwrite and append in general concept, yet **default encodings differ across versions**:

- **Windows PowerShell 5.1**: `>` typically uses `Out-File`'s mechanism with UTF-16LE by default.
- **PowerShell 7+**: many text operations use UTF-8 without BOM by default; exact behavior depends on cmdlets and versions.
- **PowerShell 7.4+**: stdout redirection of native programs was updated to preserve byte streams better in supported scenarios.
- `Set-Content -Encoding UTF8` also does not guarantee identical output bytes between Windows PowerShell 5.1 (often with BOM) and PowerShell 7 (often without BOM).

For files exchanged between Linux and Windows, **explicitly choose encoding and inspect bytes/newlines**, especially when downstream programs require UTF-8 without BOM, CRLF, or LF.

### 13.3. Distinguishing PowerShell stdout and Error Stream

```powershell
# Success stream (1) to one file, error stream (2) to another file.
Get-Item -LiteralPath './not-found.txt' 1> './result.txt' 2> './errors.txt'
```

PowerShell output files may contain text **formatted from objects**, not bytes written straight to an OS fd by a Unix program. `2>&1` in PowerShell merges the error stream into PowerShell's success stream, yet error records may still be objects/formatted error representations depending on context.

If you only want to **discard success output** of a PowerShell command while keeping errors visible:

```powershell
Get-ChildItem -LiteralPath '.' | Out-Null
```

Never discard stderr/error streams automatically in deployment scripts: losing diagnostics makes checking exit codes and failures harder.

## 14. Windows CMD: `<`, `>`, and `>>`

In CMD, redirection operators look quite similar to Unix shells:

```bat
REM sort can read stdin redirected from a file.
sort < "input.txt"

REM type takes a filename as argument; does not read stdin if filename is missing.
REM Overwrite a file with stdout.
type "input.txt" > "output.txt"

REM Append file contents into target file.
type "input.txt" >> "history.txt"
```

`type` is an internal CMD command for displaying contents of a **named** file; `type < "input.txt"` without a filename is **invalid** in standard CMD. By contrast, `sort < "input.txt"` illustrates a Windows command that can read data redirected from a file to stdin. Not every command reads stdin when using `<`; support depends on the program.

Example writing two lines of text:

```bat
@echo off
echo First> "log.txt"
echo Next>> "log.txt"
```

`>` overwrites, `>>` appends; spaces in examples can affect data if you accidentally include trailing whitespace in `echo`'s payload. CMD also has `%VAR%` expansion, `!VAR!` delayed expansion, and `^` escaping, so **do not treat `echo` as a completely safe way to write arbitrary data** when data contains special characters like `&`, `|`, `<`, `>`, or `!`.

### 14.1. CMD stderr and Where Data Is Discarded

```bat
REM stdout to result.txt, stderr to errors.txt
some_command > "result.txt" 2> "errors.txt"

REM Append stderr
some_command 2>> "errors.txt"

REM Merge stderr to stdout's current target
some_command > "all.log" 2>&1
```

`some_command` is an illustrative placeholder: replace it with a real, documented command. Files are overwritten or appended according to the operator; **do not run on important paths** without checking first.

Where output is discarded also differs by platform:

| Platform | Common Target to Discard stdout |
| --- | --- |
| Bash/Linux/macOS | `> /dev/null` |
| CMD on Windows | `> NUL` |
| PowerShell | `| Out-Null` to discard pipeline success output |

Only discard output when there is a clear reason. If errors vanish from logs, you may miss signals that a task failed.

## 15. Diagnostic Workflow When Reading/Writing Files Behaves Unexpectedly

When output is empty, a file is overwritten, or logs miss error messages, check in order:

1. **Identify the running shell.** Bash, POSIX `sh`, PowerShell, and CMD do not handle all streams identically.
2. **Identify full paths and working directory.** Avoid accidentally writing `output.txt` in another directory.
3. **Determine which stream needs saving.** Does the command print data to stdout, stderr, or a separate PowerShell stream?
4. **Check operators and order.** `<` reads stdin, `>` overwrites stdout, `>>` appends stdout; `2>` and `2>>` target stderr on Unix/CMD.
5. **Check input and file permissions.** Does the file exist, does the parent directory exist, and does the process have read/write permissions?
6. **Check whether you are reading and writing the same file.** Avoid `sort < data > data` or similar patterns.
7. **Check newlines and encoding.** `printf` does not auto-append a newline unless the format specifies it; PowerShell has version-specific encoding policies.
8. **Check exit codes and stderr**, especially in pipelines ending with `tee`.
9. **Check concurrent writes** if multiple tasks append to the same log.
10. **Test on a separate non-critical file**, observe the result, and only then apply to real data.

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Result file lost old content | Used `>` instead of `>>` | Decide whether new write or append is needed; avoid accidental overwrites |
| File is empty even though command did not run | Shell opened/truncated file before running command | Write to a new file; handle redirection errors |
| Command shows error in terminal yet log is empty | Only redirected stdout; error is on stderr | Use `2>`/`2>>` or merge intentionally |
| Output file missing final lines | Program errored, buffering, missing newline, or write incomplete | Check exit code, stderr, and how program flushes |
| `cat < missing.txt` fails | Could not open input file | Check name, permissions, working directory |
| `printf ... > logs/app.log` fails | `logs` directory does not exist or lacks write permission | Create/verify parent directory if permitted |
| Wrong result when writing to the input itself | `>` target truncated the file being read | Use a different target file and controlled replacement workflow |
| `2>&1 > file` fails to merge both streams into file | Reversed redirection order | Use `> file 2>&1` if merging is intended |
| `>>` produces joined lines | Old or new record lacked newline | Write newline explicitly according to format |
| PowerShell output has wrong encoding | Defaults differ between Windows PowerShell 5.1 and PowerShell 7 | Specify encoding; check bytes/newlines |
| Multiple processes writing logs get interleaved | No record synchronization mechanism | Use an appropriate logger, queue, or lock |
| Pipeline looks successful yet early command failed | Pipeline's final exit status or lost stderr | Use appropriate status checks; `pipefail` when available |

## 16. Practice Exercises with Solutions

### Exercise 1 — Distinguish Three Operators

Given three statements:

```bash
cat < data.txt
printf 'A\n' > data.txt
printf 'B\n' >> data.txt
```

**Question:** Which command only reads, which can lose old content, and which appends data?

**Answer:** `cat < data.txt` only reads stdin from the file; `printf ... > data.txt` creates/truncates the file before writing; `printf ... >> data.txt` appends new data to the end of the file.

### Exercise 2 — Predict Content After Multiple Writes

Suppose you start in a **new test directory** and `result.txt` does not exist yet:

```bash
printf 'A\n' > result.txt
printf 'B\n' >> result.txt
printf 'C\n' > result.txt
```

**Question:** What is the final content?

**Answer:** Only `C` and a newline remain. The final command uses `>`, so lines `A` and `B` are replaced by the new content.

### Exercise 3 — Why Does the Error Still Appear in Terminal?

```bash
{
  printf 'ok\n'
  printf 'fail\n' >&2
} > result.txt
```

**Question:** What does `result.txt` contain? Which line may still appear on the terminal?

**Answer:** `result.txt` receives `ok`; the `fail` line is sent to stderr so it may still appear on the terminal. To save stderr separately, add `2> errors.txt`.

### Exercise 4 — Is Redirection Order Equivalent?

```bash
some_command > combined.log 2>&1
some_command 2>&1 > combined.log
```

**Question:** Do both lines always produce the same file?

**Answer:** No. The first command sends stdout to the file and then makes stderr follow stdout, so both go to `combined.log`. The second command attaches stderr to the old stdout target first and only then switches stdout to the file, so stderr may still go to the terminal.

### Exercise 5 — Should You Write Back to the Same File Being Read?

```bash
sort < names.txt > names.txt
```

**Question:** Why is this dangerous and what should you do?

**Answer:** The shell can truncate `names.txt` when opening output before `sort` finishes reading. Write to a **different** file, verify it, and only then replace the original file using a process with backups and verification if needed.

### Exercise 6 — Appending Without a Newline

```bash
printf 'alpha' > text.txt
printf 'beta\n' >> text.txt
```

**Question:** Why are there not two separate lines?

**Answer:** `>>` does not insert a newline on its own; the first command writes `alpha` without a newline, so the second creates `alphabeta\n`. To keep each record on its own line, explicitly include a newline per the format.

### Exercise 7 — Reading a File in PowerShell

**Task:** Read text from `input.txt`, overwrite `output.txt`, and then append one record. Do not use Bash's `<` operator.

**Suggested Answer:**

```powershell
$text = Get-Content -LiteralPath './input.txt' -Raw
Set-Content -LiteralPath './output.txt' -Value $text -Encoding UTF8
Add-Content -LiteralPath './output.txt' -Value 'done' -Encoding UTF8
```

This is **text** processing; newline/encoding format may change. For binary files or byte-preservation requirements, use another appropriate operation.

### Exercise 8 — Reading a Final Line Without a Newline

**Task:** Write a Bash loop that handles the final line as well when a file does not end with a newline.

**Answer:**

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Read <%s>\n' "$line"
done < input.txt
```

`read` can return a failure status upon hitting EOF when the final line lacks a newline; the length-check branch preserves a non-empty final line.

### Exercise 9 — Does `tee` Overwrite or Append?

```bash
printf 'A\n' | tee activity.log
printf 'B\n' | tee -a activity.log
```

**Question:** After both commands, what does the file usually contain? Why does the terminal also show data?

**Answer:** Usually `A` then `B`, one value per line. `tee` forwards stdin data to stdout while also writing to the file; by default it overwrites, whereas `-a` appends.

### Exercise 10 — Exit Code Diagnosis

A script has:

```bash
some_command | tee output.log
printf 'Exit code: %s\n' "$?"
```

**Question:** Why might a result of `0` not prove `some_command` succeeded?

**Answer:** In Bash without `pipefail` enabled, a pipeline's exit code is normally the code of `tee`, the last component. If `some_command` fails yet `tee` succeeds, you may read `0`. Choose a method to check each stage's exit code or enable `pipefail` inside a controlled Bash script.

## 17. Key Takeaways

- **`<` reads stdin from a file; `>` overwrites stdout to a file; `>>` appends stdout to a file.** Overwriting can empty the file the moment the shell opens it, before the command prints data.
- **`stderr` is independent of stdout:** use `2>`/`2>>` in Bash/CMD when saving errors; `> file 2>&1` merges both streams in left-to-right order.
- **Keep data safe:** quote paths, do not write output onto the input file itself, use test directories, and consider `noclobber` together with a write-to-new-file workflow.
- **`>>` does not add newlines automatically** and is not a multi-process log synchronization tool. For important data, check formatting, permissions, exit codes, and actual write errors.
- **`pipe` and `tee` differ from redirection:** pipelines connect processes, while `tee` writes a file and forwards stdout; watch their impact on exit codes and stderr data.
- **PowerShell uses an object pipeline and file-read/write cmdlets** with its own encoding rules; CMD has operators similar to Bash yet handles data and escaping differently. Never copy syntax while ignoring the actual shell.