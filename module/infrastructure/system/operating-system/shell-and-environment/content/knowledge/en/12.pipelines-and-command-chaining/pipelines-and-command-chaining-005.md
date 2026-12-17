# Separating Stderr from Data Passed in a Pipeline

## 1. Why Does a Pipeline Need a Clean Data Channel?

A pipeline lets one program produce data and another process it without saving intermediate results to a file. However, **output data** and **diagnostic messages** serve different purposes. If they get mixed together, a downstream filter or parser may treat a warning as data, producing wrong results or invalid formatting.

For example, a CSV exporter tool needs to produce:

```text
name,count
alpha,2
beta,5
```

If the tool also prints `WARNING: cache not ready` to the same stream, the CSV reader may treat that as a malformed record. That is why many command-line tools follow this convention:

- **stdout**: primary data, suitable for passing to another program.
- **stderr**: errors, warnings, status, or diagnostic information.
- **exit code**: signals success/failure per the program's contract; not inside stdout or stderr content.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to use shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes properly, while distinguishing Bash from PowerShell for safe, testable automation.

> **Core principle:** Reserve stdout for data that the next step will read; route stderr separately and **check exit codes independently**. Separating streams protects the data interface—it does not automatically guarantee the command succeeded.

## 2. Which Streams Does a Pipe Connect?

In Bash/Unix, every normal process has three standard file descriptors:

| FD | Name | Role |
| --- | --- | --- |
| `0` | stdin | Stream the program reads input from |
| `1` | stdout | Stream the program writes result data to |
| `2` | stderr | Stream the program writes errors and diagnostics to |

A simple pipeline:

```bash
printf 'alpha\nbeta\n' | grep 'alpha'
```

The shell connects **stdout (FD 1)** of `printf` to **stdin (FD 0)** of `grep`. Stderr (FD 2) of `printf` by default still points to the destination inherited by the process, usually the terminal or a log collector.

```mermaid
flowchart LR
    P["producer"] -->|"stdout (1) → stdin (0)"| F["filter"]
    P -->|"stderr (2)"| D["Terminal / diagnostic log"]
    F -->|"stdout (1)"| O["Filtered data"]
    F -->|"stderr (2)"| D
```

The arrows describe *stream* connections. Whether a program executed successfully is observed via each stage's **exit status**, not inferred solely from a line appearing on stdout.

### 2.1. Illustrating with a self-contained producer

The following Bash example requires no existing files or project tools:

```bash
bash -c '
    printf "row:alpha\nrow:beta\n"
    printf "WARN: skipping cache\n" >&2
' | grep '^row:'
```

`row:alpha` and `row:beta` reach `grep` because they are on stdout. The warning `WARN: skipping cache` goes through stderr and normally still appears on the terminal, **without passing through `grep`**.

This does not mean stderr is lost. It travels a separate path, letting operators see messages without altering the filter's input data.

## 3. Ways to Route stdout/stderr in Bash

| Pipeline configuration | Meaning |
| --- | --- |
| Default: join two commands with a pipe symbol | Connects only producer's stdout to consumer's stdin |
| Place `2> errors.log` on producer | Writes producer's stderr to a file; sends only stdout to consumer |
| Place `2>> errors.log` on producer | Appends stderr to a file; stdout still goes to consumer |
| `producer > data.log 2> errors.log` | Saves both streams to separate files; creates no pipeline |
| Place `2>&1` on producer before the pipe | Merges producer's stderr with stdout into the same pipeline |
| Use Bash's combined-pipe operator | Also sends both stderr and stdout of producer to consumer |

In the table, `producer` and `consumer` are **placeholders** for real programs or functions, not built-in commands. `2>` and `>` can create or **truncate existing files**. Only use log filenames in a test directory or files permitted for writing.

### 3.1. Recommended pattern: redirect stderr to a separate file

```bash
bash -c '
    printf "item:1\nitem:2\n"
    printf "WARN: demo\n" >&2
' 2> 'producer-errors.log' | grep '^item:'
```

After running:

- `grep` receives exactly two lines `item:1` and `item:2` from stdout.
- `producer-errors.log` receives `WARN: demo` from stderr.
- **grep's** stderr is not captured into that log by the `2>` on the producer; if `grep` emits an error, its stderr still goes to its own destination per context.

Redirection placement matters: `2> 'producer-errors.log'` applies to the **producer command**, not automatically to every command on the right side of the pipe.

### 3.2. Saving stderr separately for each stage

```bash
bash -c 'printf "record:ok\n"; printf "WARN producer\n" >&2' \
    2> 'producer.log' |
grep '^record:' \
    2> 'filter.log'
```

In this example, if each stage logs errors, you can tell which stage produced them thanks to **two separate log files**. Meanwhile, `grep`'s stdout still prints to the terminal or can continue into a third command.

Do not send all stderr into one file and assume log lines will strictly reflect chronological order across multiple processes. Pipeline stages can run concurrently and buffer/write interleaved output.

### 3.3. Use `>>` when you want to append rather than overwrite

```bash
bash -c 'printf "new diagnostic\n" >&2' 2>> 'producer-errors.log'
```

The `2>>` operator opens the file to **append** stderr content. It suits multi-run logs in test environments, though real use requires size management and access-control policies.

Do not blindly switch `2>` to `2>>`: continuously appended logs easily accumulate stale data and mislead investigators into confusing an earlier run's error with the current one.

## 4. Why Is `2>&1` Usually Unsuitable for Data Pipelines?

In Bash, `2>&1` tells stderr to copy **stdout's current destination**. When placed on the producer before a pipe, stderr enters the data pipeline as well.

```bash
bash -c '
    printf "row:alpha\n"
    printf "ERROR: invalid row\n" >&2
' 2>&1 | grep '.'
```

Here `grep` receives both `row:alpha` and `ERROR: invalid row`. If the next step expects valid `row:...` lines or standard JSON/CSV, the error line breaks the data contract.

Comparing the two flows:

```mermaid
flowchart TD
    A["producer stdout"] --> B["consumer: data"]
    C["producer stderr"] --> D["Separate log"]
    E["producer stdout + stderr (after 2>&1)"] --> F["consumer: data mixed with diagnostics"]
```

**When does merging make sense?** When the next step's actual purpose is **analyzing all diagnostic and result text together**, such as searching a combined log for a message. In that case, document it explicitly as a *log* pipeline, not a pipeline with a clean machine-readable data contract.

### 4.1. The difference between `2>&1 > file` and `> file 2>&1`

```bash
# Both stdout and stderr go into combined.log:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' \
    > 'combined.log' 2>&1

# Only stdout goes into separate.log; stderr stays on original stdout destination:
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' \
    2>&1 > 'separate.log'
```

Redirections are applied **from left to right**. The first form changes stdout's destination to the file first, then copies that destination for stderr. The second form copies the old stdout destination for stderr first, then changes stdout to the file.

In a pipeline, remember the shell sets up pipes and redirections per stage semantics; order within the command itself still matters. **Do not treat `2>&1` as a toggle meaning "merge anywhere with identical effect".**

## 5. Keeping Stdout Clean When Using `tee`

- `tee` reads data from stdin and copies it to stdout and one or more files. It lets you see data while saving a copy, yet **does not automatically capture the producer's stderr**.

```bash
bash -c '
    printf "row:1\nrow:2\n"
    printf "WARN: test\n" >&2
' 2> 'errors.log' |
tee 'raw-data.log' |
grep '^row:'
```

Routing result:

| Source | Destination |
| --- | --- |
| Producer stdout | `tee` then `grep`; also saved into `raw-data.log` |
| Producer stderr | `errors.log` |
| Stderr of `tee` or `grep` | Inherited stderr destination, unless redirected separately |

`tee 'raw-data.log'` can **overwrite** the file. To append to a log, many `tee` builds support `-a`. In CI or long-lived systems, define log storage locations, size limits, permissions, and retention policies.

### 5.1. Capturing both data and errors into separate files

When immediate streaming is unnecessary, you can run the producer and save **two separate files**, then invoke the analysis step afterward:

```bash
bash -c '
    printf "row:1\nrow:2\n"
    printf "WARN: test\n" >&2
' > 'data.log' 2> 'diagnostic.log'

grep '^row:' < 'data.log'
```

This pattern is easy to inspect because `data.log` contains no stderr. However, the following command should only use the data **after verifying the producer completed successfully under its contract**. This example illustrates stream separation; the exit-code section below covers verifying status.

## 6. Separating Streams Does Not Mean Execution Errors Were Caught

Suppose the producer prints some valid data and then **exits with code 7**, while the downstream filter processes the received lines and exits 0:

```bash
bash -c '
    printf "row:partial\n"
    printf "ERROR: incomplete export\n" >&2
    exit 7
' 2> 'producer-errors.log' | grep '^row:'

pipeline_status=$?
printf 'Pipeline code: %s\n' "$pipeline_status"
```

In default Bash without `pipefail`, `pipeline_status` may equal **0** because the overall pipeline status normally comes from the **last** stage (here `grep` found a matching line). Yet the producer failed with code 7. Stderr was properly written to a separate file while **the failure could still be masked**.

Crucial consequence: downstream can receive partial data before the producer fails. Thus, "output data exists" or "the final filter succeeded" **does not prove the dataset is complete**.

### 6.1. Copying `PIPESTATUS` immediately after the pipeline

In Bash, the special array `PIPESTATUS` holds each stage's status from the most recent foreground pipeline:

```bash
bash -c '
    printf "row:partial\n"
    printf "ERROR: incomplete\n" >&2
    exit 7
' 2> 'producer-errors.log' | grep '^row:'
stages=( "${PIPESTATUS[@]}" )

printf 'Producer=%s; Filter=%s\n' "${stages[0]}" "${stages[1]}"
```

With this example, the expected output is **Producer=7; Filter=0**. Note:

- You must assign `stages=( "${PIPESTATUS[@]}" )` **immediately after the pipeline**. Any `printf` or other command run beforehand will overwrite the array.
- Element count depends on stage count; a two-command pipeline has two statuses. Never infer element count from log file count.
- `PIPESTATUS` is a Bash feature; do not use this exact syntax in PowerShell or minimal POSIX shells.

### 6.2. Enabling `pipefail` when overall status should reflect inner errors

```bash
(
    set -o pipefail

    bash -c 'printf "row:partial\n"; printf "ERR\n" >&2; exit 7' \
        2> 'producer-errors.log' | grep '^row:'

    pipeline_status=$?
    printf 'Pipeline code with pipefail: %s\n' "$pipeline_status"
)
```

With `pipefail`, Bash returns the status of the **rightmost stage with a non-zero code**, or 0 if all succeed. Here the code is **7**. Parentheses `( ... )` confine the option change to the test subshell rather than permanently enabling `pipefail` in the parent terminal.

**Limitation:** `pipefail` indicates that a stage failed, yet a single overall code **does not always identify every failing stage** when multiple commands return non-zero. If exact diagnostics are needed, save `PIPESTATUS`.

### 6.3. Avoiding `set -e` stealing the chance to inspect status

If a script enables `set -e` and `pipefail`, a failing pipeline in a non-exempt position can cause the script to exit **before running the inspection block**. Therefore, do not copy status-checking examples into a `set -e` script without adjusting conditional structures.

A clean approach is placing the pipeline in an `if` condition when you only need to know whether the whole pipeline succeeded:

```bash
if bash -c 'printf "row:ok\n"; exit 0' | grep '^row:'; then
    printf 'Pipeline succeeded\n' >&2
else
    printf 'Pipeline did not succeed\n' >&2
fi
```

When exact **per-stage codes** are needed, use a dedicated structure with explicit status handling, accounting for `errexit` and `pipefail` semantics in that environment. Never assume `set -e` automatically catches every error.

## 7. Redirecting Stderr for a Command Group or Function

Many workflows involve multiple consecutive operations. To redirect stderr for **an entire group**, Bash provides brace grouping:

```bash
{
    printf "row:one\n"
    printf "WARN: from group\n" >&2
    printf "row:two\n"
} 2> 'group-errors.log' | grep '^row:'
```

The `2>` redirection applies to the **entire group**; the group's stdout flows through the pipeline. `{` and `}` are Bash reserved words requiring spaces/newlines and an appropriate terminator before the closing brace.

Redirecting **outside** the group differs from placing `2>` on a single command inside the group. Similarly, you can use a function:

```bash
emit_records() {
    printf "row:a\nrow:b\n"
    printf "WARN: example\n" >&2
}

emit_records 2> 'emitter-errors.log' | grep '^row:'
```

When a function runs as a pipeline stage, Bash may execute that stage in a subshell environment; internal variable modifications are not automatically synced back to the parent shell. Distinguish this from **stream redirection**, which determines where data is written.

### 7.1. Avoiding redirecting the whole pipeline to one data file inadvertently

Compare intents:

```bash
# Log only the producer's stderr:
emit_records 2> 'producer.log' | grep '^row:'

# If you only want grep's errors, place redirection on grep:
emit_records | grep '^row:' 2> 'filter.log'
```

Both commands keep the producer's stdout feeding the filter, yet **the log files belong to two different stages**. In long pipelines, name logs after the stage so operators know where errors came from.

## 8. Designing Producers with a Clear Stdout/Stderr Contract

Separating stderr on the caller side works better when **the producing program also follows the contract**. A Bash script emitting records might look like:

```bash
#!/usr/bin/env bash

emit_data() {
    printf 'id,value\n'
    printf '101,alpha\n'
    printf '102,beta\n'
}

if ! emit_data; then
    printf 'Failed to emit data\n' >&2
    exit 1
fi

printf 'INFO: data emitted\n' >&2
```

Here, stdout is CSV data; status messages go to stderr. The script uses static data for illustration without needing external services.

**One caveat:** `if ! emit_data` inverts the command's exit code for branching. If you need to preserve `emit_data`'s specific error code, do not inspect `$?` after `!` assuming it still holds the original code. Use `if emit_data; then ... else status=$?; ... fi` when codes must be distinguished.

### 8.1. Machine-readable data should not include progress lines

Avoid:

```bash
# Anti-pattern: stdout mixed with non-data text
printf 'Connecting...\n'
printf '{"status":"ok","items":2}\n'
```

If the caller expects a single JSON document, `Connecting...` makes the output invalid JSON. Separate them:

```bash
printf 'Connecting...\n' >&2
printf '{"status":"ok","items":2}\n'
```

When emitting real JSON with arbitrary data, do not build strings by concatenation—use a proper serializer to handle escaping. Redirecting stderr separately **does not make printed JSON valid** if the JSON itself is malformed.

### 8.2. Distinguishing warnings from fatal errors

A program may print `WARN` to stderr and still exit 0. Conversely, it may fail without printing a message in time. Therefore:

- Use stderr for human or monitoring visibility into unusual conditions.
- Use the exit code (or an agreed structured result protocol) to decide success/failure.
- Do not enforce a rule "any byte on stderr ⇒ definite failure" when tools may write warnings or progress to stderr.

## 9. Watching Stderr in Real Time While Keeping Stdout Clean

In Bash, sometimes you want to **both write stderr to a file and see errors on the terminal**, while continuing to pipe stdout. You can use *process substitution* with `tee`:

```bash
# Bash-specific; run in a test directory because it can create errors.log
bash -c '
    printf "row:1\n"
    printf "WARN: test\n" >&2
' 2> >(tee -a 'errors.log' >&2) | grep '^row:'
```

In this structure:

1. Producer stdout goes straight to `grep` via a normal pipe.
2. Producer stderr goes into a stream provided by process substitution.
3. `tee` writes diagnostic lines to `errors.log` and forwards a copy to its own stderr.

**Important limitations:**

- `>(...)` is Bash (and certain shells) process substitution syntax, **not portable POSIX sh**, and cannot be used verbatim in PowerShell.
- The auxiliary `tee` process can run asynchronously relative to the main pipeline. When you must guarantee the log file is complete and check `tee`'s exit code, design explicit waiting/monitoring; do not assume `grep`'s status or main-pipeline `PIPESTATUS` fully covers the process substitution.
- Concurrent logs may interleave or appear out of order across terminal, file, and processes if buffering differs.
- Do not complicate tasks with process substitution if `producer 2> errors.log | consumer` already meets requirements.

For CI, **writing stderr to a file and uploading it as a job artifact** is usually simpler and easier to verify than multi-process logging pipelines without explicit synchronization.

## 10. PowerShell: The Error Stream Is Not the Success Stream

PowerShell has its own **message stream system** and passes **objects** between cmdlets in a pipeline. Therefore, "pipes only carry stdout" must be phrased more accurately for PowerShell: a typical cmdlet pipeline passes the **Success/Output stream (stream 1)**, whereas cmdlet errors travel on the **Error stream (stream 2)**.

Common streams:

| Number | PowerShell stream name | Example |
| --- | --- | --- |
| 1 | Success/Output | `Write-Output` |
| 2 | Error | `Write-Error` |
| 3 | Warning | `Write-Warning` |
| 4 | Verbose | `Write-Verbose` |
| 5 | Debug | `Write-Debug` |
| 6 | Information (PowerShell 5+) | `Write-Information` |

These numbers are **PowerShell stream numbers**, not definitions of extra Unix file descriptors 3–6. `Write-Host` also ties into the Information stream in modern PowerShell versions, yet its primary role remains host messaging rather than returning machine-readable data.

### 10.1. Separating the Error stream from pipelined objects

Self-contained PowerShell example:

```powershell
& {
    Write-Output 'row:alpha'
    Write-Error 'WARN: data incomplete' -ErrorAction Continue
    Write-Output 'row:beta'
} 2> 'ps-errors.log' |
    Where-Object { $_ -like 'row:*' }
```

In this example:

- The strings `row:alpha` and `row:beta` belong to the **Success stream** and reach `Where-Object`.
- The message from `Write-Error` belongs to the **Error stream** and is redirected to `ps-errors.log`.
- `Write-Error` producing a non-terminating error normally does not stop the entire script, so a separate **failure-reporting policy** is needed.

Do not conclude PowerShell always sends raw stderr bytes to a file identically to Bash. A cmdlet's Error stream can contain **`ErrorRecord` objects**; when writing to a file, PowerShell formats/converts them according to version rules.

### 10.2. Routing the Warning stream separately when needed

```powershell
& {
    Write-Output 'row:1'
    Write-Warning 'warning demo'
    Write-Error 'error demo' -ErrorAction Continue
} 2> 'ps-errors.log' 3> 'ps-warnings.log' |
    Where-Object { $_ -like 'row:*' }
```

When redirecting only `2>`, `Write-Warning` messages on stream 3 are **not** automatically captured into the error log. The example separates both warning and error streams so investigators can distinguish message severity.

PowerShell also has `4>`, `5>`, and `6>` for Verbose, Debug, and Information. The `*>` operator redirects all redirectable streams; it is **unsuitable when the Success stream must remain isolated as pipeline input data**.

### 10.3. Why does `2>&1` change the received data types?

```powershell
& {
    Write-Output 'row:1'
    Write-Error 'example error' -ErrorAction Continue
} 2>&1 |
    ForEach-Object { $_.GetType().FullName }
```

After merging the Error stream into the Success stream, downstream can receive both **data strings** and **error objects** through the pipeline. For cmdlet errors, this value can be an `ErrorRecord` or related object type depending on version/context. Hence, a downstream `ForEach-Object` or `Where-Object` must not blindly assume every item is a valid data string.

**PowerShell rule:** when a pipeline processes data records, do not merge the error stream into the success stream merely to "avoid losing messages". Redirect errors to a log, handle `-ErrorAction Stop`/`try-catch`, or return structured result objects when appropriate.

## 11. PowerShell When Invoking Native Programs

For external `.exe` programs on Windows or executables on Unix, PowerShell must interact with the **native process** stream model. Conversion between native stdout/stderr and PowerShell streams can differ by version, especially Windows PowerShell 5.1 vs. PowerShell 7+.

Illustrative pattern once a trusted native tool exists:

```powershell
# $ToolPath must be a verified executable path:
# $ToolPath = 'C:\Tools\approved-exporter.exe'
# & $ToolPath --format lines 2> 'native-errors.log' |
#     Where-Object { $_ -like 'row:*' }
# $NativeStatus = $LASTEXITCODE
```

Points to verify:

1. `2> 'native-errors.log'` keeps native stderr messages out of `Where-Object`'s input data.
2. `$LASTEXITCODE` is the exit code of the most recent native program in supported contexts; save it immediately after the command before invoking another native command.
3. PowerShell's `$?` is a **Boolean status of the last operation**, not equivalent to Bash's numeric `$?`.
4. Pipelines with multiple native programs may require monitoring each process separately; do not treat `$LASTEXITCODE` as an array equivalent to Bash `PIPESTATUS`.

**Encoding can also differ:** Windows PowerShell 5.1 has different text redirection defaults than PowerShell 7; starting in PowerShell 7.4, redirecting native stdout via `>`/`>>` changed to preserve bytes. When machine-readable data or byte-accurate logs are required, test on the exact version and invocation form in your deployment environment.

### 11.1. Never infer exit codes from red text alone

PowerShell supports **non-terminating errors**: a cmdlet can write to the Error stream and continue. When an operation truly must stop:

```powershell
try {
    $record = Get-Content -LiteralPath './input.txt' -ErrorAction Stop
    $record | Where-Object { $_ -like 'row:*' }
} catch {
    [Console]::Error.WriteLine("Could not read data: $($_.Exception.Message)")
    throw
}
```

This block can run standalone if `input.txt` exists. `-ErrorAction Stop` turns relevant cmdlet errors into terminating errors for `catch` to handle; `throw` propagates failure to the caller.

For a native program returning non-zero, `try/catch` **does not automatically replace checking `$LASTEXITCODE`** across all PowerShell versions and configurations. Handle it according to the native command's contract.

## 12. An Export Workflow That Checks Errors Before Publishing

In CI or scheduled scripts, you often need to **prevent publishing incomplete data**. Running `producer | filter > published.csv` directly can leave partial data written by the producer in the target file before it failed.

A safer workflow is to **write to a staging location**, store diagnostics separately, and verify status before promoting the content to the official destination.

### 12.1. Bash example with simulated failure

The following example is for **test scripts only**, since it calls `exit` and creates files in the working directory:

```bash
#!/usr/bin/env bash

produce_rows() {
    printf 'row:alpha\nrow:beta\n'
    printf 'ERROR: producer failed after partial output\n' >&2
    return 7
}

produce_rows 2> 'export-errors.log' |
    grep '^row:' > 'staging-rows.txt'
stages=( "${PIPESTATUS[@]}" )

if (( stages[0] != 0 || stages[1] != 0 )); then
    printf 'Not publishing staging: producer=%s, filter=%s\n' \
        "${stages[0]}" "${stages[1]}" >&2
    exit 1
fi

printf 'Both stages succeeded; staging can be verified\n' >&2
```

Here, `produce_rows` returns code 7 after emitting two lines. `grep` may return 0 because it matched lines, yet `stages[0]` remains 7. The script **does not enter the publish branch**.

This only demonstrates **keeping staging data and blocking promotion on error**, not a complete production workflow. In real deployments, place staging files in controlled directories, avoid filename collisions, restrict read/write permissions, validate format/content, clean up properly, and use a safe target-replacement strategy. Never write directly to a published file simply because the pipeline produced output.

### 12.2. Meaning of `grep` exit codes in pipelines

- `grep` returns 0 when matching lines are found.

- `grep` normally returns 1 when no matching lines are found.

- `grep` may return another code (such as 2 in many builds) on error.

In the staging example, zero matching lines is treated as an error because the workflow **requires at least one record**. In general search tasks, however, "no records" can be completely valid. Choose exit-code policies based on the **data contract**, not a blanket rule "any non-zero means system failure".

### 12.3. Paths, quoting, and log security

In real scripts, quote path variables containing spaces both as arguments and in redirections:

```bash
error_log='./logs/export errors.log'
data_log='./logs/export data.log'

# Both paths require existing parent directories and sufficient permissions:
# approved_exporter 2> "$error_log" > "$data_log"
```

Verify before saving logs:

- **Write permissions and trust level:** do not let less-trusted processes replace log files used by higher-privileged steps; inspect directory permissions and symlinks.
- **Sensitive data:** stderr of some tools may contain URLs, paths, parameters, tokens, or internal details; never upload full logs publicly by default.
- **Overwriting:** `2>` creates/truncates the file; `2>>` appends. Decide rotation and retention limits.
- **Completeness:** log writes can fail due to full disks or missing permissions. Never treat an empty log file as proof the producer had no errors.

## 13. Edge Cases That Easily Confuse Results

### 13.1. Interleaved output and buffering

Stdout connected to a pipe can be buffered differently from stderr connected to a terminal. When two streams write close together, terminal display order or collected file order **does not necessarily reflect exact write-call order**.

If exact event reconstruction is needed, design a log format with timestamps/sequence IDs and clear collection rules; do not infer event ordering purely from line positions on a terminal after merging via `2>&1`.

### 13.2. Early-stopping consumer and `SIGPIPE`

In Unix pipelines, the right stage may need only a few lines before exiting, such as a filter taking the first record. If the producer keeps writing to a pipe with no reader left, it may hit a write error or be killed by `SIGPIPE`.

With `pipefail` enabled, this can make the pipeline status non-zero even though the receiver got all the data it needed. Therefore distinguish:

- Producer **failed due to bad data**.
- Producer **could not write further because consumer intentionally stopped reading**.

These two cases need different handling policies. Do not disable `pipefail` blindly; design the pipeline around the data-consumption protocol and inspect per-stage codes when needed.

### 13.3. Some tools intentionally use stderr for progress

Download, backup, or build tools may send progress bars, status updates, or warnings to stderr to keep stdout clean. Seeing data on stderr **does not equal** a non-zero exit code.

When automating:

- Prefer non-interactive or machine-readable output modes if supported by the tool.
- Consider logging stderr separately for investigation rather than mixing progress bars into JSON/CSV.
- Check documentation to understand exit codes and when warnings are acceptable.

### 13.4. Untrusted error strings are still data needing careful handling

Stderr may contain text originating from untrusted input. Separating it from stdout does not make its contents trustworthy. Never use `eval`, `bash -c`, or ad-hoc parsers to turn log strings into commands; when rendering in a UI, sanitize control characters and escape sequences properly.

## 14. Practice Exercises and Answers

### Exercise A — Does the error enter `grep`?

In Bash:

```bash
bash -c '
    printf "row:ready\n"
    printf "ERROR: demo\n" >&2
' | grep '^row:'
```

**Question:** How many lines does `grep` read, and can the user still see the error?

**Answer:** `grep` reads only one line `row:ready` from the producer's stdout. `ERROR: demo` is sent via stderr, usually still visible on the terminal or in a log collector, without becoming input data for `grep`.

### Exercise B — What does adding `2>&1` change?

```bash
bash -c '
    printf "row:ready\n"
    printf "ERROR: demo\n" >&2
' 2>&1 | grep '.'
```

**Answer:** `grep`'s input now contains **both lines**. The error line is no longer separated from data; if downstream requires only `row:...` records, this connection is inappropriate.

### Exercise C — Which stage's errors are redirected?

Consider:

```bash
bash -c 'printf "item:x\n"; printf "WARN left\n" >&2' \
    2> 'left.log' |
grep '^item:' 2> 'right.log'
```

**Answer:** stderr of the child Bash command goes into `left.log`; stderr of `grep` (if any) goes into `right.log`. Stdout of the child Bash command still pipes into `grep`. The two log files are not copies of the same error stream.

### Exercise D — Producer fails after emitting data

```bash
bash -c 'printf "row:partial\n"; exit 7' | grep '^row:'
stages=( "${PIPESTATUS[@]}" )
printf 'Left=%s Right=%s\n' "${stages[0]}" "${stages[1]}"
```

**Answer:** expected `Left=7 Right=0`. The filter matched the line yet the producer failed. In default Bash without `pipefail`, the overall pipeline code can be 0; do not publish partial data when the producer failed.

### Exercise E — Does `tee` save stderr?

```bash
bash -c '
    printf "row:1\n"
    printf "WARN: test\n" >&2
' 2> 'error.log' | tee 'rows.log'
```

**Answer:** `rows.log` contains `row:1`; `error.log` contains `WARN: test`. `tee` receives only stdout from the producer through the pipeline and does not automatically read the producer's error stream.

### Exercise F — Fixing a JSON pipeline polluted by logs

Initial code:

```bash
bash -c '
    printf "Loading...\n"
    printf "{\"ok\":true}\n"
' | cat
```

**Requirement:** pass only JSON to the right stage while still reporting progress.

**Fix:**

```bash
bash -c '
    printf "Loading...\n" >&2
    printf "{\"ok\":true}\n"
' | cat
```

**Explanation:** move `Loading...` to stderr, keeping stdout strictly JSON. In real applications, use a proper JSON serializer rather than string-concatenating untrusted data.

### Exercise G — How many PowerShell streams are separated?

```powershell
& {
    Write-Output 'row:x'
    Write-Warning 'warn'
    Write-Error 'error' -ErrorAction Continue
} 2> 'errors.log' 3> 'warnings.log' |
    Where-Object { $_ -like 'row:*' }
```

**Answer:** the Success stream containing `row:x` enters `Where-Object`; the Error stream is redirected to `errors.log`; the Warning stream goes to `warnings.log`. A non-terminating error from `Write-Error` does not guarantee script termination, so a failure-handling policy is still needed when required.

### Exercise H — Why isn't checking stdout file size enough?

A report export step writes 100 lines to `staging.csv` and returns code 7. Since the file is non-empty, someone proposes moving it straight to the release folder.

**Answer:** unsafe. The data may be only the **beginning** of an incomplete report. Check the producer's and stages' exit codes, verify integrity/formatting, and only then decide to publish. A non-empty file or a successful final filter does not prove the producer succeeded.

### Exercise I — How to both view stderr and save it to a log?

A Bash user wants stdout to keep flowing to a filter, while producer warnings appear on the terminal and are saved to a file.

**Answer:** you can use Bash process substitution with `2> >(tee -a 'errors.log' >&2)` if you understand its asynchronous caveats and wait/monitor `tee`'s status properly. Without a real-time requirement, `producer 2> errors.log | consumer` followed by reading the log after the producer finishes is simpler and easier to verify.

### Exercise J — With `pipefail` on, is an error always bad data?

A consumer reads only the first few lines and intentionally closes the pipe. The producer keeps writing and receives `SIGPIPE`.

**Answer:** not necessarily bad source data; it can be a consequence of the consumer stopping reads. Verify the data-consumption protocol before concluding whether the pipeline failed a business rule or stopped early as designed. `pipefail` exposes non-zero codes, yet does not explain the **cause** by itself.

## 15. Checklist Before Using a Pipeline in CI or Scripts

| Check question | How to handle |
| --- | --- |
| What data type does downstream expect? | Define input contract: CSV, JSON, path list, or PowerShell objects. |
| Does producer print diagnostics to stdout? | Move logs/diagnostics to stderr; keep stdout clean. |
| Where is stderr going? | Leave for terminal/log collector or redirect deliberately with `2>`/`2>>`. |
| Are per-stage logs needed? | Redirect stderr on the right command, function, or group; use traceable filenames. |
| Using `2>&1` or Bash's combined-pipe operator? | Use only when downstream truly wants to read both data and diagnostics. |
| Using `tee`? | Understand it reads **tee's own stdin**, typically the producer's stdout via pipe. |
| Can producer fail after emitting partial data? | Never publish unverified results; check per-stage exit codes. |
| Could pipeline errors be missed? | In Bash, consider `pipefail` and save `PIPESTATUS` immediately after the pipeline. |
| Using PowerShell or Bash? | Distinguish PowerShell Success/Error/Warning streams, object pipelines, and native errors. |
| Are there non-terminating messages? | In PowerShell, determine when `-ErrorAction Stop`/`try-catch` is needed. |
| Routing logs through process substitution? | Design explicit waiting/monitoring for auxiliary processes; don't equate main status with `tee`'s. |
| Are logs and staging files safe? | Check paths, write permissions, sensitive data, overwrite policies, and retention. |

**Conclusion:** a reliable pipeline protects both the **data path** and the **error signal**. In Bash, a normal pipe routes the previous stage's stdout to the next stage's stdin; stderr should go to a separate diagnostic channel via `2>` or appropriate logging. In PowerShell, the Success stream carries data/objects while Error, Warning, and other streams must be managed appropriately. Regardless of shell, **separating stderr never replaces checking exit codes, per-stage status, and result completeness**. That is the foundation of safe, operable, and verifiable automation pipelines.
