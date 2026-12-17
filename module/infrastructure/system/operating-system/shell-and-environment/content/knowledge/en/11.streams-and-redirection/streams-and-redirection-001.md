# stdin, stdout, stderr, and Exit Codes

## 1. Four Concepts to Distinguish

When running a command, a program can **receive input data**, **output results**, **write error messages**, and **report completion status**. These four needs are related, yet they are not the same kind of information:

- **stdin** (*standard input*): the standard input stream, typically received from a keyboard, file, or pipeline.
- **stdout** (*standard output*): the standard output stream, typically intended for result data.
- **stderr** (*standard error*): the standard error stream, typically intended for error or diagnostic messages.
- **Exit code** (*exit status/exit code*): the status returned by a program when it finishes, **not a line of text automatically written to stdout or stderr**.

This lesson belongs to the **Streams and Redirection** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Understanding streams and exit codes connects shell fundamentals, paths, quoting, environment variables, pipelines, process control, and writing Bash/PowerShell scripts capable of checking results, handling errors, and automating safely.

For example, consider a log-filtering tool: it may read text from stdin, print matching lines to stdout, write access errors to stderr, and return a non-zero code if it cannot complete the job. On an interactive terminal, stdout and stderr may appear in the same place; that **does not mean they are the same stream**.

```mermaid
flowchart LR
    IN["Keyboard, file, or pipeline"] -->|"stdin / FD 0"| P["Program"]
    P -->|"stdout / FD 1"| OUT["Terminal, file, or pipeline"]
    P -->|"stderr / FD 2"| ERR["Terminal or error log"]
    P -.->|"exit code"| SH["Calling shell checks status"]
```

For Bash/Unix, the diagram above depicts the three standard *file descriptors*. PowerShell has additional internal message streams and an object pipeline model, which will be distinguished later.

## 2. File Descriptors 0, 1, 2: Mutable Targets

| FD | Name | Direction Relative to Program | Common Target or Source |
| --- | --- | --- | --- |
| 0 | stdin | Read | Terminal, file, pipe |
| 1 | stdout | Write | Terminal, file, pipe |
| 2 | stderr | Write | Terminal, file, or log collector |

A **file descriptor (FD)** is a reference to an open resource/stream, not always a file on disk. The shell can change where these FDs point when running a command without modifying the program's code.

A useful operational convention:

1. Results that a downstream program must read → stdout.
2. Error messages, warnings, and diagnostics → stderr.
3. Success/failure or special outcomes → exit code according to the program's interface.

Not every program follows this convention strictly. Some commands use stderr for progress, and not every non-zero code indicates a system error. Always consult the documentation of the actual tool.

## 3. Bash: Printing Results, Printing Errors, and Observing Exit Codes

The `printf` builtin writes to stdout by default:

```bash
printf 'DATA: %s\n' 'ready'
```

To redirect the message to stderr:

```bash
printf 'ERROR: khong co dau vao\n' >&2
```

Here `>&2` redirects stdout of **this printf command** to whatever target FD 2 currently points to. It does not change the string content; it changes **which channel is written to**.

Example of a child Bash process emitting separate data, errors, and exit code:

```bash
bash -c 'printf "DATA\n"; printf "DIAGNOSTIC\n" >&2; exit 7'
status=$?
printf 'Exit code: %s\n' "$status"
```

The child command prints `DATA` via stdout, `DIAGNOSTIC` via stderr, and exits with code `7`. The parent shell reads the status via `$?` immediately after the command completes. Depending on buffering and how the terminal collects both streams, **the display order between stdout and stderr is not always guaranteed**, even when statements are written sequentially.

Do not use the question "is there a red line on the screen?" to decide whether a command failed. Some tools print warnings yet return code 0; some programs exit with an error without printing any message.

## 4. Reading stdin in Bash

### 4.1. Reading One Line

```bash
if IFS= read -r line; then
    printf 'Received: <%s>\n' "$line"
else
    printf 'Did not receive a newline-terminated line\n' >&2
fi
```

- `read -r` prevents backslashes in the data from being interpreted specially by `read`.
- `IFS=` preserves leading and trailing whitespace when reading an entire line.
- `read` can return a non-zero status if it hits EOF before a newline, **even if it has already read some characters**. Do not automatically treat every non-zero status from `read` as a disk read error.

Reading multiple lines from stdin:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf 'Line: <%s>\n' "$line"
done
```

The secondary condition `[[ -n $line ]]` handles a final line that **contains data but does not end with a newline**. This is a line-oriented text-processing example, not a binary data reader capable of preserving NUL bytes.

### 4.2. Input Files and Pipelines

Suppose `input.txt` already exists:

```bash
cat < 'input.txt'
```

The `<` operator attaches the file's contents to FD 0 of the command; here `cat` reads from stdin. If the file does not exist or cannot be read, **redirection setup can fail before the program starts**.

Passing data through a pipe:

```bash
printf 'alpha\nbeta\n' | grep 'alpha'
```

The stdout of `printf` becomes the stdin of `grep`. In Bash, a `while` loop on the receiving side of a pipeline typically runs in a subshell environment (with configuration-dependent exceptions such as `lastpipe`); variable modifications inside the loop do not necessarily persist after the pipeline.

To process lines from a file without creating a pipeline:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf '<%s>\n' "$line"
done < 'input.txt'
```

### 4.3. Here-Documents and Here-Strings

```bash
cat <<'EOF'
Literal content: $HOME
Second line
EOF
```

Because the delimiter `'EOF'` is quoted, the heredoc body does not undergo variable expansions as an unquoted form would. Bash also supports `<<<` (here-string):

```bash
read -r label <<< 'demo'
printf 'Label=%s\n' "$label"
```

Here-strings are a feature of Bash and certain other shells, **not universal POSIX sh syntax**. Choose syntax according to the shell that actually runs the script.

## 5. Redirecting stdout and stderr in Bash

| Syntax | Common Effect |
| --- | --- |
| `command > file` | Writes stdout to the file, creating a new file or **truncating** an existing one. |
| `command 1> file` | Equivalent to `>` for FD 1. |
| `command >> file` | Appends stdout to the end of the file. |
| `command 2> file` | Redirects stderr to the file, creating or truncating it. |
| `command 2>> file` | Appends stderr to the file. |
| `command < file` | Uses the file as stdin. |
| `command 1>&2` | Redirects stdout to the current target of stderr. |
| `command 2>&1` | Redirects stderr to the current target of stdout. |
| `command > file 2>&1` | Sends both stdout and stderr to the file. |
| `command &> file` | Bash-specific stream-merging form; not universal across all shells. |

**Data-loss warning:** `>` and `2>` can truncate a file before the program runs. The examples below use new filenames inside an exercise directory; do not run them on logs or important data.

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' \
    > 'stdout-demo.log' 2> 'stderr-demo.log'
```

Expected result: `stdout-demo.log` contains `OUT`, and `stderr-demo.log` contains `ERR`. To keep existing data and append new lines:

```bash
printf 'Run 1\n' > 'append-demo.log'
printf 'Run 2\n' >> 'append-demo.log'
```

### 5.1. Redirection Order Matters

The following two lines are **different**:

```bash
# Both streams go into combined.log:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > 'combined.log' 2>&1

# Only stdout goes into separate.log; stderr keeps the old stdout target:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > 'separate.log'
```

The shell processes redirection operators from **left to right**. `2>&1` copies the target that FD 1 points to **at the exact moment it is encountered**. It is not a rule that merges streams regardless of placement.

### 5.2. Redirecting stderr to `/dev/null`

```bash
# Syntax illustration; only use when you already know which errors may be ignored:
# some_tool 2>/dev/null
```

On Unix, `/dev/null` discards data written to it. Hiding stderr does not turn a failing command into a succeeding one; **the exit code does not change on its own**. Discarding all error messages in CI can make incidents hard to diagnose; prefer saving logs safely rather than hiding them out of habit.

## 6. Pipelines Transfer stdout, Not Automatically stderr

The command below produces **one data line** on stdout and **one diagnostic line** on stderr:

```bash
bash -c 'printf "MATCH\n"; printf "DIAGNOSTIC\n" >&2' | grep 'MATCH'
```

`grep` receives the `MATCH` line via stdin because the pipe connects from the first command's stdout. `DIAGNOSTIC` continues through stderr to the terminal or log, **without automatically becoming input to grep**.

If you intentionally want to filter stderr messages as well:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 | grep 'ERR'
```

With Bash, the `|&` operator can also merge both stderr and stdout of the left-hand stage into the pipeline:

```bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' |& grep 'ERR'
```

Once merged, the receiving stage can no longer clearly distinguish results from errors. This is suitable when searching text in a combined log, **not suitable** if the next stage only accepts JSON, CSV, or a clean list of paths.

### 6.1. `tee` Displays and Writes to a File Simultaneously

```bash
printf 'alpha\nbeta\n' | tee 'tee-demo.log'
```

`tee` reads stdin and copies it to stdout and the file `tee-demo.log`. By default it does not capture stderr from the preceding stage unless stderr was explicitly redirected into the pipe.

Examples using `tee` may create or overwrite a file; in many implementations, `tee -a` is used to append. More importantly, the fact that the log was written successfully **does not prove every pipeline stage succeeded**.

## 7. Bash Exit Codes: `$?`, `exit`, and `return`

In Bash and many Unix systems, `0` by convention usually means success; non-zero values describe failure **or a special state** defined by the program.

| Component | Meaning |
| --- | --- |
| `0` | Usually indicates success. |
| Non-zero code | May be an error or a special outcome; check the program's interface. |
| `$?` | Status of the most recently completed foreground command/pipeline in the current shell. |
| `exit N` | Terminates the script/shell with status `N`. |
| `return N` | Returns a status from a function or sourced script, in a valid context. |
| `126`, `127` | Commonly used by Bash when a command is found but not executable, or not found at all. |
| `128 + signal` | Common convention when a command is terminated by a signal, not a contract of every program. |

On Unix systems, program status passed through the operating system mechanism is typically observed within the range 0–255; do not rely on very large exit codes being preserved identically across all platforms.

### 7.1. Save `$?` **Immediately After** the Command to Check

```bash
bash -c 'exit 7'
status=$?
printf 'Previous status: %s\n' "$status"
```

The `status` variable saves code 7 from the child Bash. If `printf` runs before saving, `$?` will reflect `printf` itself:

```bash
false
printf 'Done running\n'
printf 'Status now: %s\n' "$?"
```

The last line typically prints `0`, not `1` from `false`. A common bug is logging first and then checking `$?`, inadvertently losing the original error status.

### 7.2. `grep` Illustrates Why Each Code Must Be Understood

For common `grep`:

| Code | Common Meaning |
| --- | --- |
| `0` | At least one matching line was found. |
| `1` | No matching line was found. |
| `2` | Error by GNU grep and many other grep conventions; check target environment documentation. |

"No matching line" can be a normal business outcome, not necessarily a system failure. Do not write a generic "System broken" message for every non-zero code when a program has multiple result types.

### 7.3. Do Not Rely Solely on stderr Text

A program can print a warning to stderr and exit with code 0; another program can return a non-zero code without printing anything; or it can both print stdout data and return an error code. **Message channels and status codes complement each other** rather than replacing each other.

If you need to check status without manually saving `$?`:

```bash
if grep -q -- 'ERROR' 'input.txt'; then
    printf 'Found error line\n'
else
    status=$?
    printf 'No match or error encountered, status=%s\n' "$status" >&2
fi
```

The example requires `input.txt` to exist. The status is saved **right at the start of the else branch**. If you write `if ! grep ...`, the `!` operator inverts the status, so be careful before using `$?` to distinguish whether `grep` returned 1 or 2.

## 8. Pipeline Status: Default, `pipefail`, and `PIPESTATUS`

Under Bash's common default configuration, a pipeline's status is the status of the **last stage**:

```bash
false | true
status=$?
printf 'Default pipeline: %s\n' "$status"
```

In Bash without `pipefail` enabled, this example usually prints `0`, even though `false` upfront returned code 1. A pipeline can **hide an early-stage failure** if only the overall status is checked.

### 8.1. Enable `pipefail` When Detecting Failing Stages

```bash
(
    set -o pipefail
    false | true
    status=$?
    printf 'Pipeline with pipefail: %s\n' "$status"
)
```

With `pipefail`, Bash returns the status of the **rightmost stage with a non-zero code**, or 0 if all succeed. In the example, the status is 1.

The `( ... )` grouping uses a subshell so `pipefail` is not permanently enabled in the parent terminal. Do not mechanically apply this Bash option to every POSIX shell: support varies.

The `set -e` (*errexit*) option also does not replace intentional error checking: its behavior depends on `if`, `while`, command lists, pipelines, command substitution, and shell modes. When different codes have distinct meanings, use explicit `if` statements and handling branches.

### 8.2. Capturing Each Stage's Code

Bash provides the `PIPESTATUS` array:

```bash
true | false | true
statuses=( "${PIPESTATUS[@]}" )
printf 'Per-stage statuses: %s\n' "${statuses[*]}"
```

The expected output is `0 1 0`. You must copy the array **immediately after the pipeline** because another executed command can cause `PIPESTATUS` to be updated. `PIPESTATUS` provides finer-grained information than the overall pipeline status when you need to know which stage failed.

## 9. Bash Script: Distinguishing Match, No Match, and Read Error

A practical task is finding lines containing the string `ERROR` in a log file. Instead of only checking "is there error text?", the script can distinguish three cases: **found**, **not found**, and **execution error**.

Save as `check-log.sh`:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
    printf 'Usage: %s LOG_FILE\n' "${0##*/}" >&2
    exit 2
fi

log_file=$1
if [[ ! -f $log_file || ! -r $log_file ]]; then
    printf 'Cannot read file: %s\n' "$log_file" >&2
    exit 2
fi

if grep -n -- 'ERROR' "$log_file"; then
    printf 'Found ERROR line(s)\n' >&2
    exit 0
else
    grep_status=$?
    if (( grep_status == 1 )); then
        printf 'No matching lines\n' >&2
        exit 1
    fi
    printf 'Grep encountered an error, code=%s\n' "$grep_status" >&2
    exit "$grep_status"
fi
```

Explanation:

- `grep -n` writes **matching lines** to stdout so they can be sent to another file or pipeline.
- Search status messages are written to stderr; the exit code represents the outcome.
- The `if grep ...; then ... else ...` form preserves `grep`'s code upon entering the else branch. Do not use `!` and assume `$?` still holds `grep`'s original code.
- `grep -n -- ...` explicitly marks the remainder as data/arguments per supporting tool convention. `-f` and `-r` on the file are initial checks; permissions or file state can still change before the actual read operation.

Test with a file you own:

```bash
bash ./check-log.sh 'sample.log' > 'matches.log' 2> 'check-errors.log'
status=$?
printf 'Exit code: %s\n' "$status"
```

Note: this example **creates or overwrites** both `matches.log` and `check-errors.log`. When you do not need to save them yet, simply run `bash ./check-log.sh 'sample.log'` and read `$?` right after the call. Do not use demonstration scripts on sensitive data before confirming where logs are written.

## 10. PowerShell: Message Streams and the Object Pipeline

PowerShell organizes data and messages into **PowerShell streams**. They share similarities with the three standard OS streams, but are not just three Unix-style file descriptors:

| PowerShell Stream Number | Name | How Messages Are Produced |
| --- | --- | --- |
| 1 | Success/Output | `Write-Output`, objects returned by cmdlets |
| 2 | Error | `Write-Error`, cmdlet errors |
| 3 | Warning | `Write-Warning` |
| 4 | Verbose | `Write-Verbose` |
| 5 | Debug | `Write-Debug` |
| 6 | Information (PowerShell 5+) | `Write-Information`; `Write-Host` relates to the information stream in modern PowerShell |

Numbers 3–6 above are **PowerShell stream numbers**, which do not mean the OS attaches Unix FDs 3–6 by default. Warning/verbose/debug/information streams have their own display mechanisms and policies.

### 10.1. The Success Stream Can Carry Objects

```powershell
Get-Process |
    Select-Object -First 2 ProcessName, Id
```

In PowerShell, `Get-Process` can pass **process objects** to `Select-Object`. The text displayed in the terminal is PowerShell formatting the objects, not necessarily raw text data written by the first cmdlet.

```powershell
$processes = Get-Process | Select-Object -First 2
foreach ($process in $processes) {
    Write-Output $process.ProcessName
}
```

With PowerShell cmdlets, the pipeline typically transfers **objects**; with native applications, output typically involves bytes/text and version-dependent conversion mechanisms. Therefore, do not treat the entire PowerShell pipeline as a byte-for-byte equivalent of a Bash pipe.

### 10.2. Non-Terminating Errors

```powershell
Write-Output 'DATA'
Write-Error 'Sample error'
Write-Output 'Script may still continue'
```

- `Write-Error` typically emits a **non-terminating error record**: the message appears on the error stream, but subsequent commands can still continue.

- `throw` creates a terminating error. For cmdlets supporting common parameters, `-ErrorAction Stop` turns many non-terminating errors into terminating errors catchable with `try/catch`.

- Do not infer that "a command emitted an error message" means "the entire PowerShell script/process exited with a non-zero code". Check the context, exit code, and error handling policy.

### 10.3. Warning, Verbose, and Information Are Not Result Data

```powershell
Write-Output 'result'
Write-Warning 'Missing optional parameter'
Write-Verbose 'Diagnostic details' -Verbose
Write-Information 'Additional info' -InformationAction Continue
```

By default, verbose messages may not display unless verbose behavior is enabled; here `-Verbose` requests emitting it. `Write-Information` follows the information stream mechanism. `Write-Host` is mainly intended for host display; in modern PowerShell versions it relates to the information stream, yet it should not be used as a machine-readable data channel instead of `Write-Output`.

## 11. Stream Redirection in PowerShell

| Operator | Effect |
| --- | --- |
| `command > file` | Redirects success output to a file. |
| `command >> file` | Appends success output to a file. |
| `command 2> file` | Redirects the error stream to a file. |
| `command 3> file` | Redirects the warning stream to a file. |
| `command 4> file` | Redirects the verbose stream to a file. |
| `command 5> file` | Redirects the debug stream to a file. |
| `command 6> file` | Redirects the information stream to a file when supported. |
| `command *> file` | Redirects all redirectable PowerShell streams to a file. |
| `command 2>&1` | Merges the error stream into PowerShell's success stream. |

Example:

```powershell
Write-Output 'DATA' > 'ps-output.log'
Write-Error 'ERROR: demo' 2> 'ps-errors.log'
Write-Warning 'WARNING: demo' 3> 'ps-warning.log'
```

These commands **create or overwrite** the corresponding files if permissions allow. Use an exercise directory, and do not pick filenames of active real logs to test redirection.

To inspect an error from a cmdlet:

```powershell
Get-Item -LiteralPath './khong-ton-tai.txt' -ErrorAction Continue 2> 'ps-errors.log'
```

The command typically generates an error record if the file does not exist; message text and formatting may differ by PowerShell version and system locale.

### 11.1. `2>&1` in PowerShell Is Not Guaranteed to Produce Strings Only

```powershell
Get-Item -LiteralPath './khong-ton-tai.txt' 2>&1 |
    ForEach-Object { $_.GetType().FullName }
```

When merging PowerShell streams, a cmdlet error may be represented as an **ErrorRecord** or related object. Do not assume it is literally byte-for-byte text from Unix stderr. With native commands, stderr handling mechanisms can also vary across PowerShell versions.

If you want to export data in a stable format, choose an appropriate converter—such as `ConvertTo-Json` or `Export-Csv` for objects—instead of relying on default screen formatting.

### 11.2. Encoding and Native Output Differences Across Versions

In **Windows PowerShell 5.1**, many text redirection operations typically create files with UTF-16LE encoding; **PowerShell 7** typically uses UTF-8 without BOM. Starting in **PowerShell 7.4**, redirecting a native command's stdout with `>`/`>>` can preserve the byte stream under a new mechanism instead of going through text representation as in some earlier versions.

Consequence: given the same command and the same visible text, **the bytes in the log file may differ**. When writing pipelines that require exact byte output or cross-platform Windows/Linux sharing, verify the PowerShell version, data source type, and encoding requirements before processing.

### 11.3. Distinction Between Writing for the Terminal and Returning Data

PowerShell encourages separating:

- **Returned objects** from a cmdlet/script via the success stream for downstream processing.
- **Errors** via the error stream and exception mechanisms.
- **Operational info** via warning, verbose, debug, or information streams.

When you only want to suppress display of a stream, PowerShell can redirect to `$null` where appropriate, such as `2>$null`. However, hiding a message does not make a failing operation succeed.

## 12. `$?` and `$LASTEXITCODE` in PowerShell

PowerShell has two easily confused automatic variables:

| Variable | Data Type / Meaning |
| --- | --- |
| `$?` | Boolean reflecting success/failure of the most recent PowerShell operation. |
| `$LASTEXITCODE` | Exit code of the **most recent native program** run in a supported context (and certain script contexts using `exit`); not automatically updated after every cmdlet. |

### 12.1. Checking Cmdlets

```powershell
Get-Item -LiteralPath './khong-ton-tai.txt' -ErrorAction SilentlyContinue
$operationSucceeded = $?
Write-Output "Succeeded? $operationSucceeded"
```

- `-ErrorAction SilentlyContinue` can hide display of non-terminating errors, yet **does not automatically turn an error into success**.

- Save `$?` immediately after the command being observed, because a subsequent successful `Write-Output` can cause the value to change.

- If a script must fail and stop clearly, handle **terminating errors** with `try/catch` and set an intentional exit code.

Example to run **inside a separate PowerShell script**, not pasted directly into an interactive session because it uses `exit`:

```powershell
try {
    $content = Get-Content -LiteralPath './input.txt' -ErrorAction Stop
    Write-Output $content
} catch {
    [Console]::Error.WriteLine("Cannot read file: $($_.Exception.Message)")
    exit 2
}
```

### 12.2. Checking Native Programs

```powershell
# Illustrative pattern; replace with a verified native program:
# & 'C:\Tools\approved-tool.exe' --version
# $nativeStatus = $LASTEXITCODE
# if ($nativeStatus -ne 0) {
#     [Console]::Error.WriteLine("Native command failed: $nativeStatus")
#     exit $nativeStatus
# }
```

Copy `$LASTEXITCODE` after the **native command** to be checked, before calling the next native command. A successful cmdlet can make `$?` true while `$LASTEXITCODE` still retains the code from the previous native command.

In some PowerShell 7.x versions, settings such as `$PSNativeCommandUseErrorActionPreference` also affect how native exit codes relate to PowerShell error records. Do not rely on this setting when compatibility with Windows PowerShell 5.1 is required unless verified on the target environment.

### 12.3. Quick Comparison with Bash

| Topic | Bash | PowerShell |
| --- | --- | --- |
| Default output data | stdout, primarily bytes/text | Success stream, often objects from cmdlets |
| Default error output | stderr / FD 2 | Error stream 2; may contain ErrorRecord |
| Warning/verbose/debug | By each application's convention, usually stdout/stderr | Dedicated streams: 3, 4, 5, and Information 6 |
| Most recent status | `$?` is a numeric code | `$?` is a Boolean |
| Most recent native exit code | `$?` right after command | `$LASTEXITCODE` |
| Standard pipeline | stdout becomes stdin | Object pipeline between cmdlets |
| Merging errors | `2>&1` copies FD 1's target | `2>&1` merges PowerShell error stream into success stream |

Do not copy `if [ "$?" -ne 0 ]` verbatim from Bash to PowerShell; the syntax and status data types differ. Choose the variable and error mechanism according to the exact type of command being run.

## 13. Common Mistakes and Diagnostic Workflow

| Symptom | Cause to Check |
| --- | --- |
| `stdout.log` contains both data and error messages | Merged using `2>&1` or both streams redirected to the same target. |
| Log file is empty yet the command failed | Only stdout was redirected; messages may be on stderr or the command printed nothing. |
| `$?` reports 0 even though the previous command failed | Another succeeding command ran before reading status. |
| Pipeline returns 0 even though an early stage failed | Bash defaults to the last stage's status; check `pipefail`. |
| Filter after pipe does not see errors | Pipe does not transfer stderr by default. |
| File loses old contents | Used `>` instead of `>>` or specified the wrong redirection target. |
| PowerShell keeps running after `Write-Error` | The error may be non-terminating; use `-ErrorAction Stop` or `throw` when appropriate. |
| `$LASTEXITCODE` still holds an old code | Just ran a PowerShell cmdlet, not a new native command. |
| Log file has different encoding across machines | Different PowerShell versions or native output handling. |
| Downstream step treats error logs as data | Merged stderr into stdout even though downstream expects clean data. |

Root-cause workflow:

1. Identify the shell/version and the **exact command** being invoked.
2. Identify where stdin comes from and where stdout and stderr point.
3. Read redirections **from left to right**; in particular, `> file 2>&1` differs from `2>&1 > file`.
4. Check the exit code **immediately after the command**; for Bash pipelines, consider `PIPESTATUS`/`pipefail` if needed.
5. In PowerShell, distinguish cmdlets, native commands, non-terminating errors, and message streams.
6. Never print tokens, passwords, or sensitive data to logs; never suppress errors or overwrite important files to hide symptoms.

## 14. Practice Exercises with Answers

### Exercise A — Which Line Goes to stdout, Which Goes to stderr?

```bash
printf 'OK\n'
printf 'WARN\n' >&2
```

**Answer:** `OK` is written to stdout, `WARN` to stderr. Both may appear together in the terminal, yet they remain two distinct streams.

### Exercise B — Does the Order of `2>&1` Make a Difference?

Suppose `some_command` writes `OUT` to stdout and `ERR` to stderr:

```bash
# Structure illustration; do not run without a real program:
# some_command > 'all.log' 2>&1
# some_command 2>&1 > 'out-only.log'
```

**Answer:** The first line writes both `OUT` and `ERR` into `all.log`; the second line writes only stdout into `out-only.log`, while stderr keeps the original stdout target. `2>&1` copies FD 1's target at the exact point it is applied.

### Exercise C — Why Did `$?` Change?

```bash
false
printf 'Done\n'
printf 'Status=%s\n' "$?"
```

**Answer:** Typically prints `Status=0` because `$?` on the final line reflects `printf` immediately before it. To capture `false`'s status, assign `status=$?` immediately after `false`.

### Exercise D — Does the Pipeline Report an Early-Stage Failure?

```bash
false | true
status=$?
printf 'Code=%s\n' "$status"
```

**Answer:** In default Bash without `pipefail` enabled, the value is usually `0` because the final `true` in the pipeline succeeds. With `pipefail` enabled, the status is `1`.

### Exercise E — Does stderr Require a Non-Zero Exit Code?

```bash
bash -c 'printf "WARNING\n" >&2; exit 0'
status=$?
printf 'Status=%s\n' "$status"
```

**Answer:** The message appears on stderr, yet the exit code is `0`. Displayed errors/warnings and completion status are two independent types of information.

### Exercise F — When Must the `PIPESTATUS` Array Be Saved?

```bash
true | false | true
statuses=( "${PIPESTATUS[@]}" )
printf '<%s>\n' "${statuses[@]}"
```

**Answer:** The array stores statuses `0`, `1`, `0`. It must be copied **immediately after the pipeline**; running `printf` before capturing may leave `PIPESTATUS` without the observed pipeline's data.

### Exercise G — PowerShell: `$?` or `$LASTEXITCODE`?

Suppose a native application returns code 5, and then the script runs a successful `Write-Output`. Which variable must be saved to get the accurate native error code?

**Answer:** Save `$LASTEXITCODE` **immediately after the native command**; it typically retains code 5 until another native command runs. `$?` is a Boolean for the most recent PowerShell operation and can become true after `Write-Output`.

### Exercise H — Does a PowerShell Error Stop the Script?

```powershell
Write-Error 'DEMO' 2> 'errors.txt'
Write-Output 'Continue'
```

**Answer:** `Write-Error` typically produces a non-terminating error, so the next statement can still run even though the error stream is redirected to a file. To stop on appropriate errors, use `throw` or `-ErrorAction Stop` and handle with `try/catch`.

### Exercise I — Last Line Without a Newline

A text file contains `last` on the final line without a newline character. Can a `while IFS= read -r line; do ...; done` loop skip that line?

**Answer:** Yes. Bash `read` can return a non-zero status when encountering EOF before a newline. When you need to process a non-empty final line as well, use the condition `read -r line || [[ -n $line ]]` in an appropriate loop.

## 15. Checklist for Using Streams and Exit Codes in Automation

| Self-Check Question | Required Action |
| --- | --- |
| Where does input come from? | Identify stdin, files via arguments, or another data source; handle EOF/empty files. |
| Is machine-readable output clean? | Print only necessary data to stdout; avoid mixing status logs into JSON/CSV formats. |
| How are errors reported? | Use stderr or appropriate PowerShell streams, not just terminal colors. |
| Is there a risk of overwriting files? | Check `>` vs `>>` and target paths; use an exercise directory when testing. |
| Is redirection order correct? | Distinguish `> file 2>&1` from `2>&1 > file`. |
| Could a pipeline hide a failure? | Check `pipefail` or `PIPESTATUS` where needed in Bash. |
| Is the exit code saved at the right time? | Save `$?` or `$LASTEXITCODE` before running additional commands that could alter observations. |
| Are cmdlet and native statuses mixed up? | In PowerShell, distinguish `$?`, error records, exceptions, and `$LASTEXITCODE`. |
| Is output consistent across versions? | Check encoding/byte preservation when saving native output in PowerShell. |
| Do logs contain sensitive info? | Avoid printing secrets and do not disable diagnostics before understanding the error cause. |

**Conclusion:** stdin, stdout, and stderr are channels for transmitting data/messages, while the exit code is a status signal. In Bash, master FDs `0/1/2`, `$?`, redirection order, `PIPESTATUS`, and `pipefail`. In PowerShell, understand the object-carrying success stream, the Error/Warning/Verbose/Debug/Information streams, and the difference between `$?` and `$LASTEXITCODE`. Keeping **data**, **diagnostics**, and **status** separate makes scripts and pipelines easier to automate, test, and run safely.