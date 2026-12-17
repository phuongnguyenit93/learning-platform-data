# `tee` and Recording Data Across Multiple Destinations

A build command can produce hundreds of lines of output. Operators want to **both watch progress live in the terminal and save the output to a file for later inspection**. Writing `build > build.log` removes stdout from the terminal. Simply running `build` risks losing earlier lines off the scrollback buffer. The **`tee`** utility solves this by **reading one input stream and copying its contents to multiple destinations**.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It focuses on how `tee` works with **stdin, stdout, stderr, pipes, and redirection**, writing to one or more files, overwriting vs. appending, handling **pipeline exit codes**, and comparing Bash with PowerShell/CMD. The ultimate goal is building scripts and automation workflows that are **safe, observable, and verifiable**.

## 1. What Is `tee`?

On Unix-like systems, `tee` typically has the form:

```text
tee [OPTION...] [FILE...]
```

When run, `tee`:

1. **Reads from stdin** (file descriptor 0) until EOF or error.
2. **Writes the received bytes to stdout** (file descriptor 1).
3. **Writes the same data to each specified file**.
4. Returns an exit code based on read/write results and implementation rules.

With no `FILE`, `tee` normally simply passes data from stdin to stdout like a relay. With one `FILE`, it writes to stdout and the file. With multiple `FILE`s, it writes the same data to stdout and **all of those files**.

```mermaid
flowchart LR
    P["Data-producing program<br/>stdout"] -->|"pipe: stdin"| T["tee"]
    T -->|"stdout"| S["Terminal or next command"]
    T --> F1["output.log"]
    T --> F2["archive.log"]
```

**`tee` does not re-run the preceding program.** The source program is normally launched once; `tee` duplicates the **data** emitted by the source. The name evokes a T-shaped pipe fitting splitting one flow into multiple branches.

Bash/Unix-like example requiring no existing files:

```bash
printf 'first\nsecond\n' | tee ./demo.log
```

Result:

- `printf` generates two lines of text.
- The pipe `|` connects `printf`'s **stdout** to `tee`'s **stdin**.
- `tee` prints both lines to the terminal **and** creates/writes `demo.log` in the current directory.

This example **creates or overwrites `demo.log`**. Run it only in a test directory or when certain the path holds no important data.

## 2. Basic Syntax and Common Uses

| Unix-like invocation | Effect |
| --- | --- |
| `command \| tee output.log` | Displays `command`'s stdout and writes it to `output.log`. |
| `command \| tee file-a.log file-b.log` | Writes the same data to two files and stdout. |
| `command \| tee -a output.log` | **Appends** to the end of the file instead of overwriting. |
| `command \| tee output.log > /dev/null` | Writes to the file **without** displaying `tee`'s stdout copy. |
| `command 2>&1 \| tee all.log` | Merges `command`'s stderr into stdout before passing through `tee`. |
| `command 2> errors.log \| tee output.log` | Splits stderr to an error file while stdout goes through `tee`. |
| `tee file.log < input.txt` | Reads from `input.txt`, writing to terminal and `file.log` with no upstream command. |

**`tee` has no special privileges.** It can only open and write files that the running account has permission to access. If an output file already exists, standard `tee` mode can **truncate its contents**; the `-a` flag avoids overwriting by appending, though it does not guarantee concurrent writers produce non-interleaved logical records.

### 2.1. Difference between `>` and `tee`

Compare:

```bash
printf 'hello\n' > only-file.log
printf 'hello\n' | tee screen-and-file.log
```

- With `>`, **the shell** opens `only-file.log` and redirects `printf`'s stdout there; on success, nothing prints to the terminal via stdout.
- With `| tee`, the shell creates a pipe; `tee` receives `printf`'s stdout, writes to the file, **and** continues forwarding the data to its own stdout.

The redirection operator `>` and the `tee` utility **are not interchangeable in all respects**. `>` merely picks a single destination for a stream; `tee` actively **duplicates data** to multiple targets.

### 2.2. `tee` inside a pipeline

```bash
printf 'INFO ready\nERROR disk\nWARN retry\n' |
  tee ./raw.log |
  grep '^ERROR'
```

Terminal output after the pipeline is the **line starting with `ERROR`**, because `grep` sits after `tee`. Meanwhile, `raw.log` receives **all original data** before `grep` filters it. This is useful when preserving raw evidence while surfacing only critical events.

Moving `tee` changes what gets saved:

```bash
printf 'INFO ready\nERROR disk\nWARN retry\n' |
  grep '^ERROR' |
  tee ./errors-only.log
```

Now `errors-only.log` contains **only** the filtered line. The design question to ask is: **do you want to save data before or after processing?**

## 3. Safe Practice: Temporary Test Directories

Because `tee` creates/writes files, use a **dedicated directory** for examples. In Bash on Unix-like systems, `mktemp` is available:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'alpha\nbeta\n' | tee "$demo_dir/first.log"
  printf '%s\n' '---- file ----'
  cat -- "$demo_dir/first.log"
)
```

Meaning:

- `mktemp -d` creates a unique temporary directory instead of randomly overwriting an active file.
- Subshell `( ... )` isolates variables and shell state for the test.
- `trap ... EXIT` cleans up the test directory on normal subshell exit.
- `"$demo_dir/first.log"` is quoted to preserve pathnames with spaces.
- `cat` lets you verify what was actually written.

**Note:** `rm -rf` here is safe only because `demo_dir` was created successfully by `mktemp -d` and tightly controlled. Never run `rm -rf` on arbitrary input paths or unchecked variables; `trap` also does not run in all situations such as `SIGKILL`.

In the snippet above, `printf '%s\n' '---- file ----'` separates the **format string** from the **value to print**. This is safer to verify than passing arbitrary values as format strings:

```bash
printf '%s\n' '---- file ----'
```

When writing your own examples, prefer `printf '%s\n' "$value"` for arbitrary data instead of making data the format string.

## 4. Writing Multiple Files at Once

You do not need to run the source program multiple times to produce two logs:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'event-1\nevent-2\n' |
    tee "$demo_dir/current.log" "$demo_dir/backup.log"

  printf 'Current:\n'
  cat -- "$demo_dir/current.log"
  printf 'Backup:\n'
  cat -- "$demo_dir/backup.log"
)
```

Both files receive identical data from `tee`'s stdin. This demonstrates **copying data to multiple destinations**; it is **not a guaranteed backup system**. Both files on the same disk or account share failure modes; if one write fails, the files may diverge.

### 4.1. You can discard stdout while writing multiple files

```bash
printf 'one\ntwo\n' |
  tee first.log second.log > /dev/null
```

In this statement:

1. `tee` still reads stdin.
2. `tee` still writes `first.log` and `second.log`.
3. `tee`'s stdout is redirected to `/dev/null` by the shell, so nothing prints on the terminal.

This syntax is suitable only when creating **multiple file copies** without terminal display. If you need only **one file** and no display, `command > file` is usually cleaner.

### 4.2. When are destination files opened?

`tee` opens destination files as soon as it starts. If a name points to an existing file without `-a`, old contents may be truncated **before the source program produces useful data**.

A pipeline like:

```bash
producer | tee important.log
```

can wipe out `important.log` even if `producer` fails or prints nothing. **Never use important data filenames for experiments.** In real automation, pick clear log paths, consider versioning/rotation policies, and verify ownership before opening.

## 5. Appending with `tee -a`

By default, `tee` **overwrites** output files. With `-a` (*append*), `tee` appends data to the end of the file:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'start\n' | tee "$demo_dir/run.log"
  printf 'next\n' | tee -a "$demo_dir/run.log"

  printf 'Final contents:\n'
  cat -- "$demo_dir/run.log"
)
```

The resulting file contains `start` and `next`.

| Situation | Typical choice |
| --- | --- |
| Create a fresh log per run | `tee run-unique.log` with a per-run filename. |
| Append to an existing log | `tee -a run.log`. |
| Save to file without printing on terminal | `tee run.log > /dev/null` or direct redirection for a single target. |
| Multiple concurrent jobs | Create per-job/per-run logs, or use a concurrency-safe logging mechanism. |

**Append does not mean transactional.** If multiple processes append to the same file concurrently, large writes, multi-step writes, or unframed records can interleave or lose consistency. `tee` does not provide file locking, multi-host synchronization, or log rotation.

## 6. `tee` Receives Only the Preceding Command's Stdout by Default

In a Unix-like pipeline:

```bash
command | tee out.log
```

the pipe by default connects `command`'s **stdout** to `tee`'s **stdin**. **`command`'s stderr does not automatically appear in the log.** Try:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' | tee out.log
```

Typically both `OUT` and `ERR` appear on the terminal, yet **only `OUT`** is saved in `out.log`. `ERR` goes straight to the terminal's original stderr without entering the pipe.

Diagram:

```mermaid
flowchart LR
    P["command"] -->|"FD 1: stdout"| T["tee"]
    P -->|"FD 2: stderr"| E["Terminal stderr"]
    T --> L["out.log"]
    T -->|"stdout"| O["Terminal stdout"]
```

This is a very common reason **the terminal shows errors while the log file lacks them**.

### 6.1. Merging both stdout and stderr into one log

In Bash/POSIX shell:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 | tee all.log
```

Order of meaning:

1. The shell sets up the pipe for the left command's stdout.
2. `2>&1` makes FD 2 **duplicate FD 1's current target**, which is the pipe write end.
3. `tee` reads both merged stdout and stderr data and writes to `all.log` + stdout.

**Trade-off:** once merged, you can no longer tell from `all.log` alone whether a byte came from stdout or stderr. If both streams emit concurrently, **interleaving order** depends on scheduling and buffering. Never treat a combined log as absolute proof of chronological event order.

### 6.2. Keeping stdout and stderr in two separate files

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2> errors.log |
  tee output.log
```

Here:

- `errors.log` receives stderr; stderr no longer prints on the terminal by default.
- `output.log` receives stdout, and stdout still appears through `tee`.

If you want **stderr also both visible and saved to a file**, Bash offers *process substitution*:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' \
  2> >(tee errors.log >&2) |
  tee output.log
```

Explanation:

- `2> >(tee errors.log >&2)` routes stderr to an auxiliary `tee` process, which writes `errors.log` and re-emits on stderr.
- `| tee output.log` writes stdout to `output.log` and re-emits on stdout.
- This syntax uses a **Bash feature**, not POSIX `sh`.

**Important limitation:** the `tee` process spawned by process substitution is not necessarily waited on or checked for errors the same way normal pipeline stages are. If **complete, successful writing of both files is mandatory**, use a logger or process coordinator that checks each status and completion time rather than relying solely on a simple pipeline exit code. Do not infer the files are fully flushed just because the source command exited.

## 7. Pipeline Exit Codes: `tee` Can Mask the Source Program's Error

A critical trap in CI: **Bash by default reports the exit code of the last pipeline command**, not automatically the code of whichever component failed.

Example:

```bash
bash -c 'printf "starting\n"; exit 7' | tee result.log
printf 'Pipeline status: %s\n' "$?"
```

In **default Bash with `pipefail` off**, `tee` writes the log and returns `0`, so `Pipeline status` can be `0` **even though the source program exited `7`**. Lack of an error message on stderr also does not prove the build/test succeeded.

### 7.1. Using `set -o pipefail` in Bash

Bash provides the **`pipefail`** option so pipeline status reflects the **non-zero code of the rightmost failing command**, or `0` if every component succeeds.

```bash
(
  set -o pipefail

  if bash -c 'printf "starting\n"; exit 7' | tee result.log; then
    printf 'Pipeline succeeded\n'
  else
    status=$?
    printf 'Pipeline failed, code: %s\n' "$status"
  fi
)
```

In this example, the pipeline normally returns `7`. The `if` block handles errors cleanly even in scripts that exit on command failure. `pipefail` is a Bash and select-shell feature, **not an option in every POSIX `sh`**.

Even with `pipefail` on, if **both the source and `tee` fail**, the pipeline's exit code is just **one aggregate value per the rule above**; it cannot show all component statuses by itself.

### 7.2. Reading exact per-stage exit codes with `PIPESTATUS`

In Bash, the special array **`PIPESTATUS`** stores the exit code of each command in the **just-finished foreground pipeline**. Copy it **immediately after the pipeline**, before another command overwrites it.

```bash
(
  set +e

  bash -c 'printf "one\n"; exit 7' | tee result.log
  statuses=( "${PIPESTATUS[@]}" )

  printf 'Source: %s\n' "${statuses[0]}"
  printf 'tee: %s\n' "${statuses[1]}"
)
```

Typical result: source returns `7`, `tee` returns `0`. `statuses=( "${PIPESTATUS[@]}" )` is intentionally **right after the pipeline**; a `printf` or another assignment beforehand can overwrite the special array.

**Do not use `PIPESTATUS` in POSIX `sh`:** it is a Bash extension. If you only need one aggregate status, `pipefail` usually suffices; if you need **accurate per-stage reporting**, design orchestration and status collection carefully.

### 7.3. When `tee` fails to write a file

If `tee` cannot open a file due to **permission denied**, a missing path, or a full disk, `tee` normally reports an error and returns a **non-zero code**, though whether it continues writing to remaining destinations depends on the implementation and error type.

Illustrative example (never write to critical paths):

```bash
printf 'data\n' | tee /this/path/usually/does-not/exist/log.txt
status=$?
printf 'tee status: %s\n' "$status"
```

The path is chosen to **typically fail**; do not rely on this if your machine happens to have that directory. Even when `tee` fails, the source program may have already finished and produced data. In jobs where logging is mandatory, verify **both task success and log-write success**.

**Exit code does not prove disk durability:** application-level write success does not equate to data physically synced to disk. For durable/audit logging, use storage and verification mechanisms beyond a simple `tee` pipeline.

## 8. EOF, Broken Pipe, and Early Stopping of `tee`

`tee` reads stdin until EOF. In a normal pipeline, EOF occurs when all write ends from the source close and all buffered pipe data is read. If a child process accidentally holds a duplicate write end open, `tee` may **keep waiting** even after the main command finished.

Conversely, if a **reader** downstream of `tee` closes early, `tee` can encounter a **broken pipe** error or `SIGPIPE` signal on Unix.

Example:

```bash
yes 'EVENT' | tee events.log | head -n 1
```

**Do not run this verbatim in critical environments**: `yes` generates unbounded output, and `tee` can write substantial data to `events.log` before getting a broken pipe; results depend on scheduling, buffering, and `tee` build. The example only illustrates structure:

- `head -n 1` reads one line and closes the read end.
- `tee` tries to write to stdout with no reader left and may be killed or report an error.
- `events.log` **may contain only partial data**, not a complete log.
- Writer `yes` may also hit `SIGPIPE` afterward.

A safer test uses a finite source:

```bash
printf 'first\nsecond\nthird\n' | tee small.log | head -n 1
```

Because data volume is tiny, all data may be written before `head` closes the pipe; hence **this example is not guaranteed to trigger a broken pipe error**.

### 8.1. Are there flags for pipe errors?

Some `tee` implementations (notably GNU coreutils) provide **`-p` or `--output-error=MODE`** to control how pipe write errors are handled. Exact mode details, defaults, and signal behavior vary between GNU, BSD, and minimal container `tee` builds. **Never put these options into portable scripts without checking `tee --help` or target host docs.**

Regardless of broken-pipe handling, `tee` cannot turn an infinite stream into a complete log or guarantee every destination received all data.

## 9. Buffering, Speed, and Resources

`tee` relays data between streams, yet **does not solely determine display latency**:

- **The data producer** may buffer stdout when attached to a pipe instead of a terminal. Thus, a job that prints line-by-line interactively may appear slower in `command | tee file`.
- `tee` writes to stdout and each file. If one destination is very slow (disk, network, or downstream program), the whole pipeline can hit **backpressure** and slow down.
- If the file target grows while a source runs continuously, disk space can fill over time. Rotate/retention policies are needed.
- **Merging stderr and stdout** can alter apparent order relative to emission order at the sources.
- When downstream stops reading or a writer keeps the pipe open, the pipeline can stall; this is distinct from syntax errors.

Some tools offer flush flags or line-buffered modes; on some systems `stdbuf` exists, though it is not universal across runtimes and **does not change persistence guarantees**. Check the source program itself if real-time display is required.

### 9.1. Does `tee` convert data into text?

Unix-like `tee` normally copies **raw bytes** from stdin to stdout/files; it does not parse JSON, CSV, or logs. For binary streams, Unix `tee` transfers bytes without fabricating lines.

However, **if an upstream shell or tool transforms encodings** (such as PowerShell's object pipeline), never assume the output is a byte-for-byte copy of the source. The stream may have been decoded, formatted, or re-encoded before reaching the file.

## 10. PowerShell: `Tee-Object` Works on Object Pipelines

PowerShell has the **`Tee-Object`** cmdlet, yet a typical PowerShell pipeline transports **objects**, not merely bytes/text like a traditional Unix pipe.

PowerShell example:

```powershell
1..3 |
    Tee-Object -FilePath '.\numbers.txt' |
    Measure-Object -Sum
```

Walkthrough:

1. `1..3` emits three values.
2. `Tee-Object -FilePath` writes an appropriate representation of the values to `numbers.txt`.
3. At the same time, `Tee-Object` forwards the **objects** to `Measure-Object`.
4. `Measure-Object -Sum` computes the downstream sum.

`numbers.txt` is created/overwritten if permissions allow. Downstream does not re-read text from the file; `Tee-Object` **continues emitting the source objects** to subsequent PowerShell commands.

### 10.1. Appending and multiple targets in PowerShell

Append example:

```powershell
'first' | Tee-Object -FilePath '.\events.txt'
'second' | Tee-Object -FilePath '.\events.txt' -Append
```

The file typically holds both `first` and `second`. As with Unix `tee`, mind permissions, overwriting, and practicing in dedicated folders. **Default encoding details depend on PowerShell version and cmdlet**, so when controlling encoding or exchanging files with other apps, verify the version and use appropriate file-writing parameters.

Another useful feature is `-Variable`, keeping objects passed through the pipeline:

```powershell
1..3 |
    Tee-Object -Variable captured |
    Measure-Object -Sum

$captured
```

The `captured` variable retains objects passed through the cmdlet in the appropriate scope. This **does not write to a file** when only `-Variable` is used. In common PowerShell versions, `Tee-Object` has parameter sets for file and variable, yet **do not assume a single call writes multiple `-FilePath` files simultaneously** like Unix `tee file1 file2`. If multiple files are required, add explicit saving/orchestration steps and verify consistency.

### 10.2. `Tee-Object` does not replace capturing stderr and exit codes

PowerShell on Windows example, only when `cmd.exe` exists:

```powershell
& cmd.exe /d /c 'echo OUT' |
    Tee-Object -FilePath '.\out.txt'

$nativeCode = $LASTEXITCODE
"Exit code of cmd.exe: $nativeCode"
```

`Tee-Object` receives the success output PowerShell puts into the pipeline. **Never assume native stderr is written to the file** without explicitly handling that stream. PowerShell stream merging can use `2>&1` in appropriate contexts, yet converting native stderr into objects and encoding details differ across versions.

If you need **byte-for-byte logging** of a binary/native program or exact preservation of stdout and stderr channels, use suitable process/stream APIs and verify on your specific PowerShell + runtime version rather than treating `Tee-Object` as an exact drop-in for Unix `tee`.

### 10.3. Result order and errors in PowerShell

PowerShell has multiple logical streams: Success (`1`), Error (`2`), Warning (`3`), Verbose (`4`), Debug (`5`), Information (`6`). `Tee-Object` in a pipeline normally receives objects sent on the **Success stream**. To track native program errors, explicitly handle stderr and check **`$LASTEXITCODE`**; for cmdlets, examine errors and exceptions using PowerShell semantics.

**`$?` is not the integer exit code of a native application.** Immediately after a native call, save `$LASTEXITCODE` before running another native command.

## 11. Windows CMD: No Standard Built-in `tee`

`cmd.exe` has `|`, `>`, `>>`, `2>`, and `2>&1`, yet **lacks a standard built-in command named `tee`** like the Unix utility. If typing `tee` in Command Prompt runs something, it is usually because `tee.exe` or a compatible tool is installed on `PATH`; verify the program's source before depending on it.

In CMD:

```bat
mytool.exe > output.log
mytool.exe >> output.log
mytool.exe > output.log 2>&1
```

These examples are valid only if `mytool.exe` exists:

- `>` creates/overwrites the file.
- `>>` appends to the file.
- `2>&1` merges stderr into stdout **in redirection order**.

However, these operators **do not automatically duplicate stdout to both file and terminal**.

On Windows, if you need simultaneous display and logging, you can:

- Run the workflow in **PowerShell with `Tee-Object`** if data fits an object/text stream.
- Choose a trusted preinstalled `tee` utility, verifying path via `where.exe tee` and CLI compatibility.
- Configure the source program to write console + log natively if it offers an official flag.

Do not assume Bash `tee` works identically in CMD, especially when running CI on a different runner or when `PATH`/`PATHEXT` changes.

## 12. Security and Log Quality

Writing data to multiple destinations improves observability, yet expands the **data-leakage surface**.

1. **Avoid logging secrets:** stdout/stderr can contain tokens, passwords, environment variables, personal info, or internal paths. `tee` copies everything it sees without redacting secrets.
2. **Restrict file permissions and locations:** logs may become readable or writable by others if directory permissions are loose. Check `umask`, file permissions, owner, and allowed paths.
3. **Beware symlinks and overwrites:** if a log path comes from untrusted input, a symlink can point elsewhere. `tee` enforces no business rules; never write to arbitrary filenames under privileged accounts.
4. **Never assume two files stay identical:** one target can run out of disk space, fail, or lose write access while another continues. Check statuses, space, and durability needs.
5. **Manage growth:** `tee -a` does not cap size, rotate, or delete old files. Long-running jobs need retention and resource monitoring.
6. **Treat logs and exit codes as independent outcomes:** the program can succeed while logging fails, or fail while logging succeeds. Both statuses matter.
7. **Prevent shell injection:** quote paths/variables like `"$log_path"`; never interpolate untrusted filenames into shell strings passed to `eval`, `sh -c`, or `cmd /c`.
8. **Do not treat logs as verified copies:** `tee` provides no signatures, immutability, durable sync verification, or audit guarantees. Use proper logging/audit systems when required.

### 12.1. When should you avoid `tee`?

If an app already supports **structured logging**, log levels, rotation, or JSON output, prefer its native feature. If transactional writes to multiple destinations with synchronization guarantees are required, `tee` is not a reliable distribution system. If a source emits binary through a PowerShell object pipeline, use proper byte handling. In constrained environments (minimal containers, CMD), verify utility presence and syntax before relying on it.

## 13. `tee` Troubleshooting Checklist

When the terminal shows output yet the file is empty, or the file has data yet CI reports false success, check in order:

1. **Did data come from stdout or stderr?** Pipes normally carry stdout; redirect stderr explicitly to log it.
2. **Is `tee` before or after the filter?** Before `grep` saves raw source; after `grep` saves only filtered lines.
3. **Was it overwritten?** `tee file.log` overwrites; `tee -a file.log` appends.
4. **Is the log path right?** CWD across terminals, IDEs, containers, and CI runners can differ.
5. **Do you have write permission and disk space?** Did `tee` print an error or exit non-zero?
6. **Where did the pipeline exit code come from?** Default Bash may report only `tee`'s code; enable `pipefail` or check `PIPESTATUS`.
7. **Did a downstream reader close early?** `tee ... | head -n 1` can trigger a broken pipe; the file may be incomplete.
8. **Is the source buffering?** Delayed display is not necessarily `tee` or a deadlock.
9. **Are native/PowerShell streams differing?** `Tee-Object` does not automatically log every PowerShell stream.
10. **Do logs expose secrets?** Never run `env`, `Get-ChildItem Env:`, or full environment dumps into public debug logs.
11. **Did you verify every component?** For critical work, never rely solely on file existence or seeing "done" on the terminal.

## 14. Self-Verification Exercises

### Exercise A — One source, two destinations

In Bash, run inside a separate temporary directory:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'alpha\nbeta\n' |
    tee "$demo_dir/one.log" "$demo_dir/two.log"

  printf 'one:\n'
  cat -- "$demo_dir/one.log"
  printf 'two:\n'
  cat -- "$demo_dir/two.log"
)
```

Verify there is **only one source command** `printf`, yet two files hold identical contents while the terminal also shows the output. Why is this still not an independent backup guarantee?

### Exercise B — Overwrite vs. append

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  printf 'first\n' | tee "$demo_dir/run.log"
  printf 'second\n' | tee -a "$demo_dir/run.log"
  cat -- "$demo_dir/run.log"
)
```

Predict the file contents. If you remove `-a` from the second `tee`, why does only `second` remain?

### Exercise C — Stdout, stderr, and logs

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' | tee out.log
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 | tee all.log
```

For each example, identify terminal contents, file contents, stdout source, and stderr source. Does merging streams lose source identity and chronological certainty?

### Exercise D — Which status does the pipeline report?

```bash
(
  set +e
  bash -c 'printf "finished\n"; exit 7' | tee result.log
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Producer=%s Tee=%s\n' "${statuses[0]}" "${statuses[1]}"
)
```

Why can the **producer still fail** even when the log was written successfully? Enable `set -o pipefail` in a separate subshell, retry, and inspect the pipeline exit code. Do not run extra commands between the pipeline and saving `PIPESTATUS`.

### Exercise E — `tee` before and after `grep`

```bash
printf 'INFO ready\nERROR disk\nWARN retry\n' |
  tee raw.log |
  grep '^ERROR'

printf 'INFO ready\nERROR disk\nWARN retry\n' |
  grep '^ERROR' |
  tee filtered.log
```

Predict the contents of `raw.log` and `filtered.log`. When a job fails, why is keeping data **before the filter** often more helpful?

### Exercise F — PowerShell `Tee-Object`

In PowerShell:

```powershell
1..5 |
    Tee-Object -FilePath '.\powershell-numbers.txt' |
    Measure-Object -Sum

1..5 |
    Tee-Object -Variable captured |
    Where-Object { $_ -gt 3 }

$captured
```

Explain why `Measure-Object` and `Where-Object` still receive **numeric objects**, even after data passed through `Tee-Object`. Compare with Unix `tee` moving bytes over stdin/stdout. Try `-Append` on a test file and observe the result.

### Exercise G — Operational incident: log exists yet build failed

A Bash CI step uses:

```bash
build-tool 2>&1 | tee build.log
echo 'Pipeline done'
```

If `build-tool` exits non-zero while `tee` writes the file successfully, the script may miss the failure. Propose how to use `set -o pipefail` or `PIPESTATUS` and error reporting, while accounting for `tee` failing to write or downstream closing early. Do not assume `build-tool` exists: this is a CI architecture example to replace with a real program.

**Expected learning outcome:** learners know how to use `tee` to **duplicate data to the terminal and multiple files**, choose properly between overwriting and appending, intentionally manage stdout/stderr and `tee` placement in pipelines, never overlook exit codes or log-write failures, understand the limits of PowerShell `Tee-Object` and CMD, and apply these patterns to safe, verifiable scripts and CI.
