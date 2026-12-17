# Reading stdout, stderr, and Exit Codes Together

You run a command in the terminal, see data appear, and assume it succeeded. Yet CI marks the job failed. Another program prints a warning line to **stderr** yet returns **exit code 0**. A pipeline produces an output file, even though an upstream stage generating the data failed; the final program still ran cleanly so the whole pipeline exited 0. Looking at only **one** of the three signals—stdout, stderr, or exit code—can lead to wrong conclusions and downstream actions on incomplete data.

The lesson **"Reading stdout, stderr, and Exit Codes Together"** belongs to the **Troubleshooting** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module equips you with knowledge of shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, process management, PATH, and Bash–PowerShell differences. This lesson connects those concepts into an evidence-based error-handling workflow applicable to personal terminals, shell scripts, CI, SSH, and programs spawning child processes.

> **Core principle:** Evaluate a command execution by the **triple** `(stdout, stderr, exit status)` **together with its context** (command/arguments, shell, timestamp, process, timeout, signals, and data state). The three signals do not replace one another; there is no universal rule saying "non-empty stderr means failure" or "non-empty stdout means success".

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish a process's stdout, stderr, and exit status.
- Understand the difference between file descriptors 1, 2, and `$?` in Bash.
- Distinguish a program producing **data**, emitting **warnings**, and succeeding per **application contract**.
- Explain why a program can write to both stdout and stderr yet exit 0.
- Analyze the effects of `>`, `2>`, `2>&1`, `|`, `&>`, and redirection ordering.
- Understand how stdout and stderr can become time-interleaved during log collection.
- Know how to capture an exit code **immediately after the target command** without debugging commands overwriting it.
- Use `PIPESTATUS` and `pipefail` when a pipeline stage fails.
- Understand the limits of `set -e`, `ERR` traps, and `|| true`.
- Distinguish command failures from shell, SSH client, or CI runner failures.
- Understand how Bash, POSIX `sh`, CMD, and PowerShell report execution status differently.
- Grasp `$?`, `$LASTEXITCODE`, and PowerShell error streams in their proper contexts.
- Know Python `subprocess.run`/`CompletedProcess`, `CalledProcessError`, and Node `child_process`.
- Recognize `timeout`, signal termination, `SIGPIPE`, `SIGKILL`, and OOM symptoms in logs.
- Understand how buffering, ANSI escapes, CRLF, encoding, and TTY affect reading output.
- Avoid using regex matching the word "error" as the sole indicator of failure.
- Keep stdout clean for data, stderr for diagnostics, and exit status for machine decisions.
- Design safe logging that avoids leaking passwords/tokens while debugging.
- Classify failures through worked examples and checklists.

## 2. Observational model of a process

A typical Unix-like process has standard file descriptors:

~~~text
fd 0 -> stdin   (standard input stream)
fd 1 -> stdout  (standard output data stream)
fd 2 -> stderr  (standard diagnostic/error stream by convention)
~~~

When the process exits, its parent/shell receives a **termination status**. The shell translates that result into an exit status usable for deciding next steps.

~~~mermaid
flowchart LR
    A["Shell / parent process"] --> B["Launch command"]
    B --> C["Process"]
    C --> D["stdout fd 1: data"]
    C --> E["stderr fd 2: diagnostics"]
    C --> F["Termination: exit or signal"]
    D --> G["Logs / downstream consumer"]
    E --> G
    F --> H["Exit status / wait result"]
    G --> I["Interpret together"]
    H --> I
~~~

Three independent yet complementary signals:

| Signal | Answers the question | Insufficient on its own to conclude |
| --- | --- | --- |
| **stdout** | What standard data did the command emit? | Non-empty stdout does not prove command success |
| **stderr** | What diagnostics/warnings did the command report? | Non-empty stderr does not prove failure |
| **exit status** | What completion contract status did the command signal? | Nonzero is not always a fatal fault; 0 does not prove valid data |
| **Context** | What contract do command/tool/version/input/timeout define? | Without context, all three signals can be misread |

### What not to conflate

`stdout` and `stderr` are **streams**, whereas the exit code is **termination metadata**, not a line printed to the terminal. Hence a program may print nothing yet report failure, or emit numerous warnings while completing cleanly.

## 3. Building an example with all three components

Bash:

~~~bash
bash -c '
  printf "DATA: result=42\n"
  printf "WARN: cached data was used\n" >&2
  exit 0
'
printf 'exit status=%s\n' "$?"
~~~

Logical outcome:

- Stdout: `DATA: result=42`.
- Stderr: `WARN: cached data was used`.
- Exit status: `0`.

**There is no contradiction here.** A program can specify that falling back to cached data still counts as completion while emitting a warning about the degraded condition.

### What if `exit 0` changes to `exit 7`?

Now the command writes the exact same two lines yet exits with status 7. A downstream parser inspecting only `result=42` will never know the application signaled failure unless it reads the exit status.

### Failure with zero output

~~~bash
bash -c 'exit 9'
printf 'status=%s\n' "$?"
~~~

Nothing goes to stdout or stderr, yet the process exits 9. Absence of error output is not evidence of success.

## 4. Exit codes carry meaning per the command's contract

On Unix-like systems by convention:

- `0`: program reports successful completion.
- `nonzero`: program reports a non-zero condition the caller must interpret.
- **There is no universal table assigning identical meanings to numeric codes across all commands.**

For instance, `grep` typically distinguishes:

| Exit status | Typical `grep` meaning |
| --- | --- |
| `0` | At least one line matched |
| `1` | No lines matched (normally not an operational fault) |
| `2` | Processing error (in GNU grep, errors are typically 2; some implementations differ) |

For a query asking "does this pattern exist?", status 1 simply answers **"no"**, not necessarily an infrastructure failure.

Other tools define their own contracts: `diff` commonly returns 1 when files differ; test runners exit nonzero on failing tests; `curl` assigns distinct numeric codes to transfer errors. **Always check the manual for the exact tool and version.**

### Common programming mistake

~~~bash
grep -q 'READY' ./status.txt
echo "all good"
~~~

Without checking `grep`'s status, the script prints "all good" even when the pattern is missing or the file cannot be read. Branch cleanly on meaningful status codes instead.

## 5. Seeing stdout and stderr together on screen does not mean they are separated

Terminals normally render both stdout and stderr in the same window:

~~~bash
bash -c 'printf "one\n"; printf "two\n" >&2'
~~~

You see two consecutive lines with no visual clue which came from fd 1 versus fd 2.

### Separating via redirection

~~~bash
bash -c 'printf "one\n"; printf "two\n" >&2' \
  >stdout.txt 2>stderr.txt
~~~

After execution:

- `stdout.txt` receives bytes written to fd 1.
- `stderr.txt` receives bytes written to fd 2.
- File redirection creates/truncates files per shell semantics.
- The command's exit code must be captured **immediately**, before running commands that read those files.

### Avoid losing status while debugging

Wrong:

~~~bash
some-command >stdout.txt 2>stderr.txt
cat stderr.txt
echo "status: $?"
~~~

`$?` here holds the exit status of `cat`, **not** `some-command`.

Right:

~~~bash
some-command >stdout.txt 2>stderr.txt
status=$?
cat stderr.txt
printf 'original status=%s\n' "$status"
~~~

This snippet illustrates capture; it does not yet handle `set -e` or protect secrets inside those files. In automated pipelines, prefer `if` blocks or helpers suited to your error-handling mode.

## 6. File descriptors and redirection syntax in Bash

Common forms:

| Bash syntax | Meaning |
| --- | --- |
| `command >out` | Redirect stdout (fd 1) to file, overwriting/truncating per policy |
| `command >>out` | Append stdout to file |
| `command 2>err` | Redirect stderr (fd 2) to file |
| `command 2>>err` | Append stderr |
| `command >out 2>err` | Split the two streams into two separate files |
| `command >all 2>&1` | Point fd 2 to the same destination fd 1 already holds after redirection |
| `command &>all` | Bash shorthand redirecting both stdout and stderr; non-POSIX `sh` |
| `command 1>&2` | Send stdout to wherever stderr points at redirection time |
| `command >/dev/null` | Discard stdout while keeping stderr |
| `command >/dev/null 2>&1` | Discard both stdout and stderr |

### Keep streams separate unless merging is required

For a JSON-producing command:

~~~bash
json-tool --output json >result.json 2>diagnostics.log
~~~

This keeps JSON clean for downstream parsing while capturing diagnostics independently. Merging everything into one file lets warnings corrupt the JSON.

### Never treat `/dev/null` as a diagnostic technique

Silencing both streams makes troubleshooting nonzero exits guesswork. On Windows, PowerShell provides `$null` and CMD provides `NUL`, with their own redirection details differing from Bash/Unix.

## 7. Redirection order matters

In Bash/POSIX-like shells, redirections are normally processed **left to right**.

These two commands are **not equivalent**:

~~~bash
command >combined.log 2>&1
command 2>&1 >stdout.log
~~~

### First command

1. `>combined.log` points fd 1 to the file.
2. `2>&1` duplicates **fd 1's current target** onto fd 2.
3. Both stdout and stderr go to `combined.log`.

### Second command

1. `2>&1` points fd 2 to **fd 1's prior destination** (such as the terminal).
2. `>stdout.log` then redirects fd 1 to the file.
3. Stderr continues going to the terminal while stdout goes to the file.

~~~mermaid
flowchart TD
    A["command >file 2>&1"] --> B["fd 1 -> file"]
    B --> C["fd 2 -> same file"]
    D["command 2>&1 >file"] --> E["fd 2 -> old stdout"]
    E --> F["fd 1 -> file"]
~~~

This is a classic reason developers assume they "redirected stderr" yet never find warnings inside the log file.

## 8. Default pipelines usually reflect only the final command

In Bash/POSIX-like shells, a pipeline:

~~~bash
producer | transformer | consumer
~~~

connects **the previous command's stdout** to **the next command's stdin**. By default, the pipeline's exit status is that of the **last command**.

### Concrete example

~~~bash
bash -c 'printf "partial\n"; exit 7' | cat
printf 'pipeline status=%s\n' "$?"
~~~

The producer exited 7, yet `cat` reads the input cleanly and exits 0. A script deciding success solely from pipeline `$?` misses the producer failure completely.

### Common misinterpretations

- Downstream output file has data → does not prove the producer finished cleanly.
- Final command exited 0 → does not prove every stage succeeded.
- Producer stderr contains warnings/errors → does not reveal the exact stage exit code.
- Output is empty → could be a valid empty result or a failed upstream stage.

A **pipeline contract** must specify whether an upstream stage failure fails the entire task and whether partial output is acceptable.

## 9. Bash `PIPESTATUS`: per-stage exit codes

Bash maintains the array `PIPESTATUS` holding exit statuses from the **most recently executed foreground pipeline**.

~~~bash
bash -c 'printf "partial\n"; exit 7' | cat
stages=( "${PIPESTATUS[@]}" )
printf 'producer=%s consumer=%s\n' "${stages[0]}" "${stages[1]}"
~~~

Crucial detail: copy it **immediately** after the pipeline. Running even one intervening command or standalone assignment overwrites `PIPESTATUS`.

### Need both overall pipeline status and per-stage codes?

~~~bash
set -o pipefail

producer | transformer | consumer
stages=( "${PIPESTATUS[@]}" )

printf 'stages: %s\n' "${stages[*]}"
~~~

Once copied, you can inspect individual stages or apply `pipefail` intentionally. Never read `$?` after `stages=(...)` thinking it still reflects the pipeline.

### Portability limits

`PIPESTATUS` is Bash-specific. POSIX `sh`, CMD, and PowerShell do not expose an array with the same name or semantics. Entries run left to right matching the pipeline stages.

## 10. `set -o pipefail` changes default pipeline status

In Bash:

~~~bash
set -o pipefail
bash -c 'exit 7' | cat
printf 'pipeline status=%s\n' "$?"
~~~

With `pipefail`, the pipeline status is the **nonzero status of the rightmost failing command**, or 0 if every command returned 0. It is not "the first failing status" or a sum of codes.

### Three-stage example

~~~bash
set -o pipefail
bash -c 'exit 3' | bash -c 'exit 5' | cat
printf 'status=%s\n' "$?"
~~~

In this Bash example, the pipeline returns 5 under `pipefail`, because the middle stage sits to the right of stage 1 and exited 5.

### Do not let `pipefail` override business semantics blindly

Some pipelines intentionally trigger `SIGPIPE` in a producer when a consumer closes early, as with `grep -q` or `head -n 1`. With `pipefail` enabled, verify whether an interrupted producer constitutes an actual workflow error. Choose commands and interpret stage codes per contract rather than discarding nonzero codes indiscriminately.

### Shell portability

`pipefail` exists in Bash and several modern shells, yet traditional POSIX `sh` does not guarantee it across all platforms. For portable scripts, declare the required shell or verify feature support.

## 11. `tee` can make exit status misleading

A ubiquitous logging pattern:

~~~bash
build-command 2>&1 | tee build.log
~~~

Intent: stream output to console and save a log file. However:

1. `2>&1` merges stdout and stderr before reaching `tee`.
2. Without `pipefail`, pipeline status comes from `tee`.
3. Even if `tee` succeeds, `build-command` may have failed.
4. Once merged, `build.log` loses which bytes came from stdout versus stderr.

### Logging while preserving the build command's exit status

~~~bash
set -o pipefail
build-command 2>&1 | tee build.log
status=$?
printf 'build pipeline status=%s\n' "$status"
~~~

This Bash pattern assumes `set -e` does not exit before capturing. If you must know **`build-command`'s exact exit code** in all cases, capture `PIPESTATUS` immediately instead of inferring from aggregate pipeline status (since `tee` itself can fail on disk errors).

### Detailed stage capture

~~~bash
build-command 2>&1 | tee build.log
stages=( "${PIPESTATUS[@]}" )

build_status="${stages[0]}"
tee_status="${stages[1]}"

printf 'build=%s logger=%s\n' "$build_status" "$tee_status"
~~~

If `tee_status` is nonzero, the log file may be incomplete even when the build succeeded.

## 12. Capture status immediately; never insert debugging commands first

In Bash, `$?` represents only the **most recently completed foreground pipeline/list** in the current shell context. A `printf`, `test`, bare assignment command, or `cat` immediately replaces it.

**Wrong:**

~~~bash
deploy-command
printf 'deploy finished\n'
code=$?       # captures printf's status
~~~

**Right:**

~~~bash
deploy-command
code=$?
printf 'deploy status=%s\n' "$code"
~~~

However, under `set -e`, a nonzero status in a plain command position exits **before** `code=$?` executes. Use `if` to capture safely under `set -e`:

~~~bash
if deploy-command; then
    code=0
else
    code=$?
fi

printf 'deploy status=%s\n' "$code"
~~~

### Avoid stale reused status variables

Name status variables after their command (`build_status`, `ssh_status`) and keep them tightly scoped. A generic shared `status` variable across multiple steps is easy to overwrite or misread.

## 13. `set -e` does not mean "all failures are handled automatically"

Bash `set -e`/`errexit` exits when simple commands or pipelines return nonzero in specific contexts, yet it has well-known exceptions:

- Commands inside `if`/`while` conditions.
- Commands in specific positions of `&&`/`||` lists.
- Non-final pipeline stages when `pipefail` is disabled.
- `! command` and negated constructs.
- Certain function and command-substitution contexts depending on flags.
- Tools whose nonzero exit is valid business data.

### Cautionary example

~~~bash
set -e
grep -q 'READY' ./status.txt
printf 'ready!\n'
~~~

If `grep` exits 1 because `READY` is not present yet, the shell exits immediately—even though "not ready yet" is an expected operational state rather than a crash.

### Better alternative

~~~bash
if grep -q 'READY' ./status.txt; then
    printf 'ready\n'
else
    code=$?
    if (( code == 1 )); then
        printf 'not ready yet\n'
    else
        printf 'grep error: %s\n' "$code" >&2
        exit "$code"
    fi
fi
~~~

Never substitute `set -e` or blanket `|| true` for understanding a tool's exit-code contract.

## 14. `|| true` can silently swallow real errors

You may encounter:

~~~bash
deploy-command || true
~~~

This forces the entire AND/OR list to return 0 whenever `deploy-command` fails because `true` succeeds. That may fit **an explicitly tolerated status**, yet using it unconditionally on deployments or data validation makes CI green during severe failures.

### Better approach

Dispatch explicitly by status code:

~~~bash
if optional-command; then
    printf 'optional feature available\n'
else
    code=$?
    case "$code" in
        2) printf 'optional feature unavailable (expected)\n' ;;
        *) printf 'unexpected failure: %s\n' "$code" >&2; exit "$code" ;;
    esac
fi
~~~

`2` here is an **example status defined by `optional-command`'s hypothetical contract**, not a universal convention.

### Never suppress failures based on text alone

A tool may print "not found" to stderr while returning 0, 1, or 2 depending on implementation. Enforce failure policies by exit contract rather than hiding lines containing "error" or "warning" to force a green CI check.

## 15. Exit status of subshells and command substitutions

Bash:

~~~bash
result=$(some-command)
status=$?
~~~

`status` reflects the command substitution's exit status when the assignment is a standalone command with no intervening commands. However:

~~~bash
local result=$(some-command)
~~~

inside a Bash function overwrites `$?` with the `local` builtin's exit status (0), masking a failing `some-command`. Split declaration from assignment to preserve exit status:

~~~bash
local result
if result=$(some-command); then
    printf '%s\n' "$result"
else
    code=$?
    printf 'some-command failed: %s\n' "$code" >&2
    return "$code"
fi
~~~

### Remember stderr still flows separately

`$(...)` captures **stdout**, not stderr automatically. Stderr still prints to the terminal or follows outer redirection. Do not assume `result` holds full diagnostics unless captured intentionally.

### Command substitutions and trailing newlines

Bash command substitution strips trailing newline characters from captured output, making it unsuitable for storing **exact binary bytes** or data where trailing newlines matter. Use files, pipes, or explicit byte APIs instead.

## 16. PowerShell does not use the same error model as Bash

PowerShell distinguishes multiple **engine streams** alongside native executable outputs.

Standard streams across modern PowerShell versions:

| Stream | Number | Meaning |
| --- | --- | --- |
| Success | `1` | PowerShell success output/objects |
| Error | `2` | Error records |
| Warning | `3` | Warning messages |
| Verbose | `4` | Verbose diagnostic messages |
| Debug | `5` | Debug messages |
| Information | `6` | Information records (including `Write-Host` output in modern versions) |

PowerShell's success stream normally passes **.NET objects** between cmdlets rather than raw text bytes. Formatting, serialization, and encoding apply when sending output to native processes or file redirection.

### Three concepts to keep distinct

1. **Success/Error/Warning/... streams** emitted by PowerShell cmdlets and the engine.
2. **stdout/stderr bytes** emitted by a native executable.
3. **Completion status** of a cmdlet/statement versus a native process.

Never map Bash's rule ("stderr is fd 2 and exit code is `$?`") blindly onto every PowerShell pipeline.

## 17. PowerShell `$?` and `$LASTEXITCODE`

PowerShell exposes:

- `$?`: Boolean indicating whether the **most recent PowerShell operation** succeeded under shell rules; overwritten by the very next statement.
- `$LASTEXITCODE`: numeric exit code of the **most recent native executable** (or scripted exit); it is **not reset or updated by cmdlets**.

### Native executables

~~~powershell
& git --version
$psSucceeded = $?
$nativeStatus = $LASTEXITCODE
Write-Output "native exit code: $nativeStatus"
Write-Output "PowerShell success: $psSucceeded"
~~~

If `git` is not installed, command lookup throws a PowerShell error; `$LASTEXITCODE` may remain **stale from an earlier command or unset** because no native process launched. Never treat a leftover `$LASTEXITCODE` as the failed command's result.

### Cmdlets are not native processes

~~~powershell
Get-Item -LiteralPath '.\example.txt' -ErrorAction SilentlyContinue
$operationSucceeded = $?
~~~

`Get-Item` is a cmdlet; never inspect `$LASTEXITCODE` to judge whether `Get-Item` succeeded.

### Rule

Capture the right status variable for the **command kind** immediately, naming it after that command rather than reusing one variable across unrelated statements.

## 18. PowerShell terminating vs non-terminating errors

PowerShell cmdlets can raise:

- **Terminating errors**: halt the pipeline/statement and can be caught by `try/catch`.
- **Non-terminating errors**: emit an error record while letting the pipeline continue processing remaining items.

### A plain `try/catch` does not catch non-terminating errors by default

~~~powershell
try {
    Get-Item -LiteralPath '.\missing.txt'
    Write-Output 'continued'
} catch {
    Write-Error "caught: $_"
}
~~~

Many cmdlets emit a **non-terminating error** when a file is missing, so execution continues and the `catch` block never runs as beginners expect.

### Making an operation fail fast

~~~powershell
try {
    $item = Get-Item -LiteralPath '.\required.txt' -ErrorAction Stop
    Write-Output $item.FullName
} catch {
    Write-Error "Required file access failed: $($_.Exception.Message)"
    throw
}
~~~

`-ErrorAction Stop` upgrades eligible non-terminating cmdlet errors into terminating errors so `catch` handles them. Verify each cmdlet's contract; `-ErrorAction` alone does not control every external native binary.

### Do not check only `$Error.Count`

`$Error` stores a rolling session history of PowerShell error records. Historical entries in `$Error` do not prove the **just-executed command** failed. Track the specific invocation's error/status rather than using `$Error.Count -gt 0` to fail a CI job.

## 19. PowerShell redirects: streams can contain objects

PowerShell example:

~~~powershell
Get-Item -LiteralPath '.\config.json' 1> success.txt 2> errors.txt
~~~

When a cmdlet outputs success objects, PowerShell formats them to text according to formatting/encoding rules upon file redirection. The error stream writes formatted PowerShell error records, not always raw native stderr bytes.

### Redirecting all streams

~~~powershell
Some-Cmdlet *> all-streams.txt
~~~

In modern PowerShell, `*>` redirects all redirectable streams into a file. This **merges streams**, losing object structure and reliable per-stream attribution for downstream parsers.

### `2>&1` in PowerShell

~~~powershell
Some-Cmdlet 2>&1
~~~

This merges the error stream into the success stream as error-record objects. Do not assume identical semantics to Bash's raw descriptor duplication across an object pipeline.

### Native output and encoding

PowerShell versions differ in how native stdout/stderr bytes are decoded, converted, and redirected. PowerShell 7.4 introduced improvements preserving raw byte streams in certain native stdout redirection scenarios. For **binary or exact JSON output**, prefer explicit APIs/files and verify on the target PowerShell version.

## 20. PowerShell native pipelines can mask upstream exit codes

Example:

~~~powershell
& tool-a | & tool-b
~~~

How PowerShell handles native pipeline exit statuses depends on **version and pipeline termination**. `$LASTEXITCODE` typically reflects the last native executable that updated it, with no built-in array equivalent to Bash's `PIPESTATUS`.

### Reliable patterns

- Run native tools requiring individual exit checks in **separate steps** and capture immediately.
- When true streaming pipelines require every process exit status, use a process API/orchestrator awaiting **all processes** and collecting each code.
- Never assume `$LASTEXITCODE` holds the upstream producer's code.
- Where supported, write intermediate artifacts explicitly and validate each stage before continuing.
- Pin a specific PowerShell version in CI and test failure handling directly on it.

### Native failures and PowerShell preferences

`$ErrorActionPreference` governs non-terminating **PowerShell error records**, not automatically every nonzero native exit code. Newer PowerShell 7.x builds offer `$PSNativeCommandUseErrorActionPreference` to convert nonzero native exits into errors; verify availability and behavior on your target version rather than assuming every native command throws uniformly.

## 21. PowerShell `Write-Warning` does not mean failure

~~~powershell
Write-Output 'RESULT:42'
Write-Warning 'Using cached configuration'
~~~

This illustrates **success output alongside a warning message**. `Write-Warning` does not make a script exit nonzero or turn `$?` false by default.

### What should decide failure?

- Did a required cmdlet raise a terminating/non-terminating error?
- What numeric exit code did the native binary return?
- Does the application contract treat warnings as job failures?
- Does output conform to the expected schema?
- Were partial results explicitly marked as partial?

If project policy mandates "warnings as errors", enforce an **explicit intentional policy** at the application or CI layer instead of grepping raw logs for the word WARNING.

## 22. CMD `ERRORLEVEL` and status propagation

In CMD, command exit codes are commonly inspected via `ERRORLEVEL`, which comes with subtle traps.

Batch example:

~~~bat
@echo off
some-command
if errorlevel 1 (
    echo Command reported a nonzero status 1 or higher
)
~~~

`if errorlevel N` in CMD means **status >= N**, not "equals N"; moreover, not every built-in or failure path updates `ERRORLEVEL` identically. Capture at the right point and check boundaries carefully.

### `%ERRORLEVEL%` inside `(...)` blocks

~~~bat
@echo off
some-command
set "code=%ERRORLEVEL%"
echo code=%code%
~~~

Inside parenthesized batch blocks, percent variables expand at parse time, producing **stale prior values**. Never assume reading `%ERRORLEVEL%` midway through a parenthesized block reflects the immediately preceding command.

### CMD and pipes

CMD pipelines can spawn separate command-processor subshells, altering variable scope and error propagation. When every stage status must be verified, run stages separately or use a proper orchestrator instead of guessing from terminal text.

### Inside batch files, use `exit /b N`

A batch script uses `exit /b N` to return exit status N to its caller without closing an interactive CMD host window (unlike bare `exit`).

## 23. Python `subprocess.run` captures stdout, stderr, and return code cleanly

Python offers a clean API to run a child process and collect all three signals together:

~~~python
import subprocess

result = subprocess.run(
    ["python", "--version"],
    capture_output=True,
    text=True,
    check=False,
)

print("returncode:", result.returncode)
print("stdout:", repr(result.stdout))
print("stderr:", repr(result.stderr))
~~~

### Key fields on `CompletedProcess`

- `result.stdout`: decoded text from child stdout when `capture_output=True, text=True`.
- `result.stderr`: decoded text from child stderr.
- `result.returncode`: exit code, or negative signal number on POSIX when terminated by a signal per Python semantics.
- `result.args`: invoked command/arguments (caution: may contain secrets).
- `check=False`: suppresses raising `CalledProcessError` on nonzero return codes.

### Why pass an argument list?

~~~python
subprocess.run(["tool", "--config", "./Quarter 1.json"])
~~~

An argument list passes discrete arguments without shell string concatenation, avoiding quoting bugs and shell injection. You still must use a trusted tool, safe PATH, and validated inputs.

### Never log `args` blindly if they may hold secrets

Even though `CompletedProcess` retains invocation metadata, printing raw argv can leak tokens or passwords passed as flags. Prefer secure secret stores/scoped credentials and redact logs properly.

## 24. Python `check=True`: raising exceptions with full diagnostics

~~~python
import subprocess

try:
    result = subprocess.run(
        ["some-tool", "--report"],
        capture_output=True,
        text=True,
        check=True,
    )
except subprocess.CalledProcessError as exc:
    print("failed returncode:", exc.returncode)
    print("stdout:", repr(exc.stdout))
    print("stderr:", repr(exc.stderr))
else:
    print("success output:", repr(result.stdout))
~~~

`check=True` raises `CalledProcessError` whenever the child **exits with a nonzero code**, preserving status and captured streams on the exception object.

### Distinguish two failure classes

1. **Process failed to launch**: e.g., missing executable raises `FileNotFoundError` or `OSError` during spawn.
2. **Process launched and exited nonzero**: `CompletedProcess.returncode != 0`, or `CalledProcessError` under `check=True`.

Never conflate "failed to spawn" with "launched and failed inside application logic".

### Handle exception logging carefully

Captured streams may include secrets, PII, or terminal escape sequences. Redact sensitive strings per policy before logging. Also remember `check=True` does not replace output validation: a command exiting 0 can still emit invalid JSON.

## 25. Python: timeouts are orchestrator failures, not child exit codes

~~~python
import subprocess

try:
    result = subprocess.run(
        ["some-tool", "--analyze"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
except subprocess.TimeoutExpired as exc:
    print("timed out", repr(exc.cmd))
else:
    print("returncode:", result.returncode)
~~~

When `timeout` expires, `subprocess.run` terminates the child, drains streams, and raises `TimeoutExpired`. Keep in mind:

- A timeout is an **orchestrator outcome**, not an application return code.
- Partial output may have been emitted before expiration.
- Child processes may have spawned grandchildren or left external side effects; killing the direct child does not automatically reap the whole tree.
- Process creation overhead itself may behave differently across platforms.
- Proper cleanup requires OS-appropriate process groups or job objects.

### Do not confuse timeouts with bad-input failures

Separate "the application rejected invalid input" from "the application did not finish within the time budget", as retry policies and idempotency requirements differ sharply.

## 26. Python: text encoding vs binary output

With `text=True`, Python decodes child output bytes into `str` using the configured or default encoding.

~~~python
result = subprocess.run(
    ["tool", "--binary-output"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
)

raw_stdout = result.stdout  # bytes
raw_stderr = result.stderr  # bytes
status = result.returncode
~~~

If stdout carries a **binary format**, never decode it as UTF-8 or merge stderr into it. For strict text contracts, specify encoding explicitly:

~~~python
result = subprocess.run(
    ["tool", "--json"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="strict",
    check=False,
)
~~~

### Decoding errors do not imply a nonzero exit code

A child may exit 0 while producing bytes incompatible with the caller's expected UTF-8 decoder. That reflects a **protocol/encoding mismatch**, not process execution failure. Inspect raw bytes and the tool contract instead of switching encodings blindly just to silence exceptions.

## 27. Python: avoid `shell=True` when you only need argv

Compare:

~~~python
# Pass each argument directly:
subprocess.run(["tool", "--file", user_supplied_path], check=False)
~~~

against:

~~~python
# Do NOT build shell command strings from untrusted data:
subprocess.run("tool --file " + user_supplied_path, shell=True)
~~~

In the second form, the shell interprets metacharacters, command substitutions, and redirects, letting `user_supplied_path` alter execution unexpectedly.

### When is a shell needed?

Only when genuinely using shell features (pipelines, contract globs), paired with strict OS-specific quoting and validation. For normal executables, stick to argv lists and direct process APIs.

### Multi-stage pipelines in Python

Never build ad-hoc shell strings and read only the final status. Wire individual `Popen` children together, close unused pipe ends properly, call `communicate`/`wait` to prevent deadlocks, and inspect every stage's return code.

## 28. Node.js `spawnSync`: status, signal, error, and streams

Node.js can spawn native executables directly without a shell using `spawnSync`:

~~~javascript
const { spawnSync } = require("node:child_process");

const result = spawnSync(
  process.execPath,
  ["--version"],
  { encoding: "utf8" }
);

console.log("status:", result.status);
console.log("signal:", result.signal);
console.log("spawn error:", result.error?.code ?? null);
console.log("stdout:", result.stdout);
console.log("stderr:", result.stderr);
~~~

### Properties to distinguish

- `status`: numeric exit status if the child exited normally; `null` if terminated by a signal or failed to execute.
- `signal`: termination signal name if killed by a signal and reported by the OS.
- `error`: spawn/sync error (such as command not found `ENOENT`, timeout, or `maxBuffer` exceeded).
- `stdout` and `stderr`: captured buffers or strings per `encoding`/`stdio`.

An `ENOENT` spawn failure is completely distinct from a launched child exiting 127. Inspect `error`, `signal`, and `status` together rather than collapsing everything into exit code 1.

### `maxBuffer` is a separate failure limit

APIs buffering full output in memory enforce buffer caps. Large outputs can abort buffering or terminate the child. For bulky logs, stream directly to bounded files/sinks rather than accumulating everything in RAM.

## 29. Asynchronous Node `spawn`: watch both `error` and `close`

Example:

~~~javascript
const { spawn } = require("node:child_process");

const child = spawn(process.execPath, ["--version"], {
  stdio: ["ignore", "pipe", "pipe"],
});

let stdout = "";
let stderr = "";

child.stdout.setEncoding("utf8");
child.stderr.setEncoding("utf8");

child.stdout.on("data", chunk => { stdout += chunk; });
child.stderr.on("data", chunk => { stderr += chunk; });

child.on("error", err => {
  console.error("spawn failure:", err.code);
});

child.on("close", (code, signal) => {
  console.log({ code, signal, stdout, stderr });
});
~~~

### `exit` and `close` are not identical

- `exit` fires when the child exits, even while stdio streams may still have unread buffered data.
- `close` fires once the child has terminated **and all stdio streams have closed**.
- `error` fires if spawning, killing, or messaging the child fails.
- Obtaining a `ChildProcess` object does not guarantee the child spawned cleanly.

### Caveats of the snippet

Accumulating chunks into strings suits only small, trusted text output. Large outputs require streaming with backpressure, size caps, strict encoding checks, and redaction. Also note that reading `stdout` and `stderr` asynchronously cannot guarantee exact cross-stream byte interleaving order.

## 30. PIDs, signals, and interpreting exit codes

On Unix-like systems, a process can:

- Call `exit(N)` or return cleanly from `main`.
- Receive signals such as `SIGINT`, `SIGTERM`, `SIGKILL`, or `SIGPIPE`.
- Be killed by the kernel OOM killer or a runtime supervisor.
- Crash due to faults such as segmentation faults.

Bash commonly reports signal termination as `128 + signal_number`, yet **this is not a universal lookup table to diagnose root causes from a bare integer**.

### Example: status 137

On many Linux environments, code 137 corresponds to `128 + 9`, indicating `SIGKILL`. Yet `SIGKILL` can result from:

- Memory pressure / OOM killer.
- Operator or supervisor kill.
- Container/runtime timeout or resource policy.
- CI job cancellation.
- Other external actions.

**137 alone does not prove OOM.** Confirm with cgroup/container OOM flags, kernel/runtime events, and timeline metrics rather than guessing from stdout.

### One status code does not tell the whole story

In Python `subprocess`, a POSIX process killed by signal reports a **negative** return code, whereas shells present a positive `128 + N` convention. Always interpret status codes per the exact launcher runtime API.

## 31. SSH: client/transport errors differ from remote command failures

With:

~~~bash
ssh -T user@remote.example.invalid 'some-command'
status=$?
~~~

a nonzero exit can come from the **remote command** or from the **SSH client/transport**. OpenSSH forwards the remote command's exit status when it runs and reports back, yet returns `255` for SSH client/connection errors.

| Layer | Causes | Evidence |
| --- | --- | --- |
| SSH client/transport | DNS, network, host key, authentication, channel setup | SSH client stderr, connectivity/transport logs |
| Remote shell/process | Command lookup, ACL, resource limits, runtime error | Remote stdout/stderr and exit status when available |
| Local caller script | Quoting, local redirects/PATH, retries | Caller shell status, exact argv, cwd |

**Never jump to certainty from 255 alone:** a remote application can also choose to exit 255, and an abrupt transport drop may lose the remote exit status.

### Splitting streams in non-PTY mode

~~~bash
if ssh -T user@remote.example.invalid \
    'printf "OK\n"; printf "remote warning\n" >&2' \
    >remote.stdout 2>remote.stderr
then
    ssh_status=0
else
    ssh_status=$?
fi
printf 'ssh status=%s\n' "$ssh_status"
~~~

The local stderr file can contain both **SSH-client diagnostics and remote command stderr**, so do not assume every line inside came from the remote app.

`remote.example.invalid` is a placeholder hostname. Test only in authorized environments with valid host-key and credential policies; never disable trust checks for convenience.

## 32. SSH PTYs can merge remote stdout and stderr

With:

~~~bash
ssh -tt user@remote.example.invalid \
    'printf "data\n"; printf "warning\n" >&2'
~~~

when a PTY is allocated, both remote stdout and remote stderr attach to the PTY slave and turn into one combined terminal byte stream. Local `2>ssh.err` redirection cannot un-merge streams **that were combined upstream inside the PTY**.

Consequences:

- Stdout data mixes with warnings or interactive prompts.
- Terminal echo, ANSI escapes, and CRLFs appear in output.
- JSON/CSV parsers reading stdout fail.
- Application buffering changes from non-PTY behavior.

For **machine-readable output**, prefer non-PTY SSH when a terminal is unnecessary. When a tool requires a TTY, treat its stream as terminal UI rather than raw structured data.

## 33. CI log panes do not preserve stream identity reliably

Runners capture step stdout/stderr and display them together in a web UI, sometimes attaching timestamps or stream tags per collector and sometimes not.

### Common pitfalls

- Treating a red-colored log line as command failure when it was only a non-fatal warning.
- Blaming a line containing "fatal" while a completely different process caused the step failure.
- Attributing "job failed" to the final log line when the real fault occurred earlier before cleanup.
- Confusing action/wrapper status with child process status.
- Assuming log ordering reflects exact chronological execution when multiple children buffer differently.

### Procedure

Identify the **exact failing step and process**, redacted invocation arguments, timestamp, shell/runtime, and runner state. Inspect stdout/stderr per source alongside their true exit codes.

**The last line of a CI log is rarely the root cause.** Cleanup hooks, artifact uploads, or runner summaries routinely print long after the failing command ran.

## 34. GitHub Actions: shell step exit status vs outcome

A step:

~~~yaml
- name: Build
  shell: bash
  run: |
    build-command
    printf 'step script continues\n'
~~~

depends on the runner's default shell error-handling flags. Never let a trailing `printf` mask a failed build, and never guess defaults across CI platforms.

### Explicit failure propagation

~~~yaml
- name: Build
  shell: bash
  run: |
    set -o pipefail
    if build-command >build.stdout 2>build.stderr; then
      printf 'build succeeded\n'
    else
      code=$?
      printf 'build failed: %s\n' "$code" >&2
      exit "$code"
    fi
~~~

If diagnostics must be surfaced, print only **redacted/sanitized excerpts** per policy rather than dumping entire log files that might contain secrets.

### `continue-on-error`

A step may record a failure `outcome` while its `conclusion` is marked success under `continue-on-error` semantics. Downstream steps checking failure must read the exact provider field rather than relying only on job card color.

## 35. Each CI provider defines its own wrappers and policies

- GitLab Runner may concatenate `before_script` and `script` into one shell script depending on executor.
- Jenkins `sh` offers options like `returnStatus` or `returnStdout`.
- Azure Pipelines Bash/PowerShell tasks provide configurable stderr and exit-code checks.
- CircleCI runs steps inside the configured executor/shell.
- Windows runners may use `pwsh` or CMD instead of Bash.

### Jenkins: capturing status intentionally

~~~groovy
def code = sh(script: 'some-command', returnStatus: true)
echo "command status: ${code}"
~~~

`returnStatus` returns the numeric status via the Jenkins API instead of throwing immediately on nonzero. Pay close attention to whether stdout/stderr remain merged in Jenkins console output rather than captured separately.

### Azure "fail on stderr" is not a Unix rule

A task wrapper can be configured to fail whenever stderr is non-empty, even when the underlying tool exited 0 with harmless warnings. That is a **task wrapper policy**, not a universal rule that stderr equals error. Review task settings and business goals before overriding it.

## 36. Docker: client, exec, and container-app statuses differ

~~~bash
docker exec demo-container sh -c 'printf "ok\n"'
status=$?
printf 'docker exec status=%s\n' "$status"
~~~

Failures can occur in the **Docker client/daemon**, container state, exec setup, or the target process itself. When `exec` launches cleanly, the client typically forwards the child exit status, yet a nonzero code does not prove the inner app started.

### `docker logs` does not capture every `docker exec`

`docker logs` reads the container's main process streams collected by the logging driver; it does not include streams from ad-hoc `docker exec` invocations. Capture **stdout, stderr, and status directly from the `exec` call**.

### Exit 137 still does not prove OOM

Status 137 suggests `SIGKILL` on Linux. Confirm OOM via container state, `OOMKilled` metadata, kernel/runtime events, and timestamped memory metrics.

## 37. Kubernetes: `logs`, `exec`, and container state are three distinct views

~~~bash
kubectl logs demo-pod
kubectl exec demo-pod -- some-command
~~~

- `kubectl logs` fetches logs of the container's primary process via Kubernetes/runtime.
- `kubectl exec` launches a separate process inside the container; it can fail in the client, API/RBAC layer, or command.
- Container termination reasons, restarts, and Kubernetes events describe the primary workload.
- Pods can host multiple containers; check exact namespace and container name.

When debugging **`exec`**, capture the exec invocation's streams and exit status. When debugging the **primary workload**, examine container logs, termination status, pod events, and timeline.

`kubectl exec` exiting 0 does not prove the pod's main service is healthy; a log line saying "fatal" does not guarantee the container died.

## 38. Timeouts, retries, and partial side effects

When an orchestrator hits a timeout, the command may be killed without returning an application exit code—yet it may already have caused partial side effects before termination.

~~~bash
timeout 5s some-command
status=$?
printf 'wrapper status=%s\n' "$status"
~~~

GNU `timeout` typically returns 124 on timeout (unless `--preserve-status` is passed), though exit codes vary by implementation. Never mistake the timeout wrapper's status for an application business code.

### Retrying safely

Before retrying:

- Separate deterministic validation errors from transient timeouts.
- Check whether side effects or transactions partially committed.
- Use idempotency keys / correlation IDs.
- Enforce retry limits, backoff, and rate limits.
- Record sufficient evidence without logging secrets.
- Inspect target system state before repeating sensitive operations.

**Seeing incomplete stdout never proves the operation failed to happen.**

## 39. `SIGPIPE` when a downstream reader closes early

~~~bash
producer | head -n 1
~~~

Once `head` reads its line and exits, `producer` receives `SIGPIPE`/`EPIPE` if it keeps writing. With `pipefail` enabled, the pipeline may exit nonzero depending on how `producer` handles broken pipes.

### Two conflicting intents

- If only one sample line is needed, early reader closure is expected.
- If the **entire input must be validated**, closing early hides errors lurking deeper in the stream.

Neither treat every `SIGPIPE` as critical nor dismiss every `SIGPIPE` as harmless. Match stream handling and status checks to the workflow contract.

### `head` changes pipeline behavior

`command | head -n 20` does not merely trim displayed text; it can alter the upstream command's exit code. To inspect a preview while letting the producer finish, write to a bounded, access-controlled log file and view the first lines from disk.

## 40. Buffering makes displayed order diverge from chronological order

Stdout and stderr often use different buffering modes: piped/file stdout is frequently block-buffered while stderr is unbuffered or line-buffered, flushing earlier. SSH, CI, and container collectors add their own queuing.

### Example scenario

~~~text
Program event 1 -> stdout: starting
Program event 2 -> stderr: failed to open config
Program exit   -> code 2

The log viewer may display stderr before stdout.
~~~

Never conclude event 2 occurred before event 1 solely from visual line ordering in a log pane.

### Preserving timelines properly

Emit timestamps and sequence/correlation IDs at the source alongside process/step identifiers, accounting for clock skew across hosts. If the log collector attaches stream labels, preserve them rather than flattening and guessing afterward.

## 41. ANSI escapes, carriage returns, and encodings break naive parsers

Interactive CLIs frequently print ANSI color sequences, `\r` progress overwrites, CRLFs, backspaces/control bytes, or alternate encodings.

### Consequences

- JSON parsers choke on color codes, prompts, or warnings mixed into stdout.
- `grep` fails to match visually plain text interrupted by escape bytes.
- Raw logs look multiline visually while containing `\r` overwrites in raw bytes.
- Unicode stack traces or filenames decode into mojibake.
- Binary stdout gets corrupted when read in text mode.

### Producing machine-readable output

Prefer `--no-color`, `--no-progress`, and `--format=json` flags when supported, and avoid forcing a PTY when clean data is required. Inspect raw bytes safely without dumping untrusted escape sequences directly into sensitive terminals.

## 42. Grepping logs for "error" cannot replace exit codes

A line like:

~~~text
ERROR_COUNT: 0
~~~

can be valid **stdout data**, not a failure. Conversely, a process can exit 9 without ever printing the word "error".

### Why `grep ERROR` falls short

~~~bash
some-command | grep -q ERROR
~~~

- Pipes typically carry stdout only, missing stderr unless merged.
- Default pipeline status becomes `grep`'s exit code rather than `some-command`'s.
- "ERROR" can appear inside data, benign warnings, or localized text.
- Silent failures emit zero "ERROR" text.
- Color escapes, wrapping, or encoding can break regex matches.

**Sound contract:** combine tool-documented exit codes, structured error payloads, stdout schema validation, and side-effect verification. Log text helps diagnose causes—it is not the sole source of truth for success/failure.

## 43. Partial output is not a completed artifact

A command may create an output file, write headers and partial rows, then encounter an error and exit nonzero. A downstream step checking only "does the file exist?" will publish corrupt data.

### Safer atomic publication pattern

~~~text
Generate to temp -> check producer status
                 -> validate complete output
                 -> publish atomically where supported
~~~

Conceptual Bash example in an authorized directory:

~~~bash
tmp=$(mktemp ./report.tmp.XXXXXX) || exit 1

if generate-report >"$tmp"; then
    if validate-report "$tmp"; then
        mv -- "$tmp" ./report.json
    else
        code=$?
        rm -f -- "$tmp"
        exit "$code"
    fi
else
    code=$?
    rm -f -- "$tmp"
    exit "$code"
fi
~~~

`generate-report` and `validate-report` represent application steps. Adapt cleanup, locking, concurrency, and durability to your OS and threat model; same-filesystem `mv` updates directory entries atomically yet does not replace `fsync` or crash-recovery planning.

**Non-empty stdout or a present file never proves success.** Verify exit status and validate schema/completeness before promotion.

## 44. Logging itself can alter the behavior you are observing

"Quick debug" edits sometimes distort the signal:

- Piping into `tee` masks the upstream exit code unless checked properly.
- Piping into `head` induces `SIGPIPE` in producers.
- Redirecting onto a full disk fails the logger even after business logic passed.
- Buffering huge outputs in memory exceeds `maxBuffer`/RAM caps.
- `set -x` leaks secrets or changes race timing.
- Forcing a PTY changes stream identity, echo, CRLF, and buffering.
- Inserting `printf` before saving `$?` overwrites the exit status.

### Choose strategy by objective

| Objective | Design |
| --- | --- |
| Stdout feeds a parser | Keep fd 1 clean; isolate stderr |
| Root error triage | Error records + numeric status + command context |
| High-volume logs | Streaming sinks / backpressure / size caps |
| Live view + persisted log | `tee` paired with per-stage `PIPESTATUS` |
| Cross-process timeline | Source timestamps + correlation IDs |
| Security audit | Redaction, access controls, retention, integrity |
| Binary payload | Pass byte streams untouched without text/terminal layers |

**Observability must never silently alter the exit status you are trying to measure.**

## 45. Both stdout and stderr can leak secrets

Both streams can expose passwords/tokens if accidentally printed, along with raw HTTP headers, PII, internal hostnames, stack traces, private paths, or connection strings.

### Common leak vectors

~~~bash
env | sort
set -x
curl -v ...
~~~

These are **risk examples**, not commands to run blindly in credentialed CI jobs. Automated secret-masking filters cannot catch every encoded, truncated, or split variant of a secret.

### Safe logging practices

- Use synthetic dummy secrets and test fixtures in labs.
- Log only fields needed for error triage.
- Redact `Authorization`, `Cookie`, and session tokens before emission.
- Never publish raw stdout/stderr carrying private data as public CI artifacts.
- Restrict log access permissions and retention windows.
- Never print raw argv when CLI arguments carry credentials.
- Treat captured logs as untrusted text; avoid terminal escape injection.

### Do not assume `REDACTED` means nothing leaked

Seeing a "REDACTED" marker only proves one specific filter matched one spot; never infer that all log streams across every component were sanitized.

## 46. Diagnostic workflow combining all three signals

~~~mermaid
flowchart TD
    A["Command attempted"] --> B{"Was process launched?"}
    B -->|No| C["Command lookup/permissions/spawn error"]
    B -->|Yes| D{"Completed normally?"}
    D -->|No| E["Signal, timeout, OOM, supervisor, transport"]
    D -->|Yes| F{"Exit status per tool contract?"}
    F -->|Nonzero| G["Expected status or failure?"]
    F -->|Zero| H["Validate stdout/content/side effects"]
    G --> I["Read stderr and provenance"]
    H --> I
    I --> J["Check pipeline and wrapper stage statuses"]
    J --> K["Root cause -> targeted fix -> verify"]
~~~

### Seven-step workflow

1. **Identify the invocation:** exact tool/version/redacted argv, shell, cwd, platform, and input.
2. **Confirm process launch:** did the command run, or fail before spawning?
3. **Classify termination:** normal exit, signal, timeout, OOM, transport drop, or wrapper failure.
4. **Capture status from the true process:** single command, pipeline stages, wrapper tasks, or child processes.
5. **Read stdout and stderr by source:** if PTY/collectors merged them, note the attribution limit.
6. **Verify data and side effects:** output schema, artifacts, partial outputs, and external state.
7. **Apply the business contract:** expected nonzero, benign warning, retryable vs fatal fault, or warnings-as-errors policy.

Never modify permissions, PATH, or add blind retries merely because a log line mentions "error".

## 47. Quick diagnostic matrix

| Observation | Primary hypothesis | Check next |
| --- | --- | --- |
| Stdout has data, exit 7 | Partial output / contract failure | stderr, schema, tool docs, upstream stage |
| Stderr warning, exit 0 | Non-fatal warning | Docs / warnings-as-errors policy |
| Empty output, exit 9 | Silent failure | Status contract, input/resource logs |
| Script returns 0 after error | Overwritten status | Immediate `$?` capture, `set -e`, wrapper |
| `build | tee` returns 0 despite build fault | Pipeline returns `tee` status | `PIPESTATUS`, `pipefail` |
| `grep` returns 1 | Expected no-match | Distinguish 1 from 2 |
| `diff` returns 1 | Files differ | `diff` contract |
| SSH returns 255 | SSH client fault or remote 255 | Client stderr / remote logs |
| `docker exec` nonzero | Daemon / exec setup / app | Client/daemon errors vs app status |
| Kubernetes `exec` nonzero | API / RBAC / command | K8s events, stderr, process |
| Exit 137 | `SIGKILL`-related termination | OOM flags, runner/container events |
| PowerShell cmdlet failed, `LASTEXITCODE` 0 | Stale native code | Immediate `$?`, cmdlet error record |
| Missing PowerShell `-ErrorAction Stop` | Non-terminating error kept running | Cmdlet error policy |
| CI "fail on stderr" | Wrapper policy | Task configuration |
| JSON parser fails despite exit 0 | Mixed output / encoding / schema | Raw stdout, stderr, ANSI escapes, schema |
| Log shows stderr before stdout | Buffering / collector queuing | Source-side timestamps |
| Output file exists yet incomplete | Partial write | Producer status + schema validation |
| `head` breaks pipeline | `SIGPIPE` / `EPIPE` | Pipeline stages and intentional early read |
| Timeout yet server mutated state | Partial side effects | Transactions / idempotency |
| Python `FileNotFoundError` | Never spawned | Executable PATH / permissions |
| Node `spawnSync.error` populated | Launcher/runtime failure | `error.code`, `status`, `signal` |

Use this matrix to form **hypotheses**, never as a shortcut to skip logs. One symptom can originate across multiple layers.

## 48. Scenario A: stderr contains warnings while exit status is 0

**Evidence:**

~~~text
stdout: build finished
stderr: warning: deprecated option
exit: 0
~~~

### Interpretation

The tool reported successful build completion via exit status 0 while emitting a warning. There is no contradiction, and no Unix rule restricts stderr solely to fatal errors.

### Proper decision

1. Check tool documentation: do deprecation warnings compromise the artifact?
2. Validate the generated build artifact.
3. If organization policy forbids warnings, enable the tool's explicit warnings-as-errors flag or check structured warnings.
4. If purely informational, log and track the warning without failing a status-0 step.

**Avoid:** redirecting stderr to `/dev/null` just to hide CI warnings, which blinds you to real diagnostic signals later.

## 49. Scenario B: stdout has data while command exits nonzero

**Evidence:**

~~~text
stdout: records=10
stderr: failed to read partition 3
exit: 7
~~~

### Interpretation

The command likely emitted partial progress/results before failing on partition 3. Callers must not treat `records=10` as a complete report if the contract demands all partitions.

### Handling

- Verify whether output is partial or complete.
- Validate against output schema and expected counts.
- Never publish files/reports solely because output exists.
- Propagate exit status 7 in CI if application rules mark partial failure as job failure.
- If partial outputs are explicitly permitted, tag them clearly and separate downstream handling.

**Avoid:** feeding stdout straight into a parser while discarding the nonzero status.

## 50. Scenario C: `build | tee` turns CI falsely green

**Evidence:**

~~~bash
build-tool 2>&1 | tee build.log
printf 'status=%s\n' "$?"
~~~

`build-tool` fails while `tee` succeeds and exits 0, making the overall default pipeline return 0.

### Fix when per-stage status is needed

~~~bash
build-tool 2>&1 | tee build.log
stages=( "${PIPESTATUS[@]}" )

build_status="${stages[0]}"
tee_status="${stages[1]}"

printf 'build=%s tee=%s\n' "$build_status" "$tee_status"
if (( build_status != 0 || tee_status != 0 )); then
    exit 1
fi
~~~

This illustrates pipeline error handling in Bash; if callers need the **original failure code**, choose between `exit "$build_status"` and `exit "$tee_status"` per documented precedence rather than collapsing everything to 1.

### Limitations

If output contains secrets, `tee build.log` writes another copy on disk requiring protection. Also, `2>&1` merges stdout and stderr before logging.

## 51. Scenario D: `grep -q` returning no match is expected

A health check polls for a readiness marker:

~~~bash
grep -q 'READY' status.txt
~~~

Exit status 1 typically means **no match**, whereas 2 indicates an operational error (in GNU grep). Failing the whole job on status 1 breaks an allowed "not ready yet" condition.

### Proper classification

~~~bash
if grep -q 'READY' status.txt; then
    printf 'ready\n'
else
    code=$?
    if (( code == 1 )); then
        printf 'not ready\n'
    else
        printf 'grep failed: %s\n' "$code" >&2
        exit "$code"
    fi
fi
~~~

**Never map every nonzero `grep` code to success.** An unreadable or missing file (exit 2) must still be reported as an error.

## 52. Scenario E: PowerShell `$LASTEXITCODE` holds a stale value

**Evidence:** an earlier native binary exited 3. Later `Get-Item` fails trying to read a missing file, yet `$LASTEXITCODE` remains 3.

### Explanation

`Get-Item` is a PowerShell cmdlet, not a native executable updating `$LASTEXITCODE`. Reading `$LASTEXITCODE` to judge `Get-Item` attributes an unrelated prior exit code to the wrong command.

### Handling

- For native binaries: capture `$LASTEXITCODE` right after execution and inspect error output.
- For cmdlets: use `-ErrorAction Stop` with `try/catch` for mandatory steps, or inspect immediate `$?`.
- Across mixed pipelines: inspect per-step records/statuses instead of relying on one stale variable.
- Always label **which command produced the recorded status**.

### Another pitfall

Checking `$?` after running `Write-Output` reflects `Write-Output`, not the command you intended to inspect.

## 53. Scenario F: Python failing to spawn vs child exiting 127

**Case 1:** `subprocess.run(["missing-command"])` raises `FileNotFoundError` before any child process executes.

**Case 2:** an existing executable runs and intentionally exits 127.

Distinct meanings:

- Case 1 lies in **process creation**: PATH, executable path, permissions, or OS limits.
- Case 2 lies in **application exit status**: inspect stdout/stderr and that executable's documentation.

### Proper Python handling

~~~python
import subprocess

try:
    result = subprocess.run(
        ["tool", "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
except OSError as exc:
    print("spawn failed:", type(exc).__name__)
else:
    print("exit:", result.returncode)
    print("stdout:", repr(result.stdout))
    print("stderr:", repr(result.stderr))
~~~

Print streams only when free of sensitive data; in production paths, apply strict redaction/sanitization.

## 54. Scenario G: SSH exits 255 with unclear remote output

~~~text
stdout: (empty)
stderr: ssh: connect to host ... port 22: Connection timed out
exit: 255
~~~

This points to an **SSH client/transport failure**: the remote application may never have started. Do not jump straight to debugging remote app logic when the TCP/SSH handshake never connected.

### Workflow

1. Verify target host/port and network policy with authorized tools.
2. Inspect SSH client stderr and trust/auth status.
3. Review SSH server logs if authorized.
4. Inspect remote command stdout/stderr/exit status only once transport succeeds.

**Exception:** an executed remote application can itself intentionally exit 255. Bare `255` alone does not distinguish the two without stderr context.

## 55. Scenario H: Exit 137 alone does not prove OOM

A CI container exits 137 with no stack trace. While `137` corresponds to `SIGKILL` (`128 + 9`) on Linux, **the kill source** may be OOM, job cancellation, timeout escalation, admin intervention, or runtime policy.

### Diagnosis

Inspect runner/container termination reason, `OOMKilled` metadata, kernel/runtime logs, and timestamped memory metrics.

### Retries

Never blindly loop retries on deterministic memory exhaustion, and never assume every 137 is safe to retry. For commands causing side effects, check remote state and idempotency first.

## 56. Scenario I: Valid JSON on stdout while CI marks failure

~~~text
stdout: {"success":true,"items":3}
stderr: post-processing validation failed
exit: 4
~~~

A naive JSON parser sees `"success":true` and passes, yet stdout represents **intermediate output** emitted before final post-processing validation failed.

### Verify

- Is the JSON payload partial or finalized?
- How does the app contract define exit code 4?
- Did stderr come from the primary app or a task wrapper?
- Should artifact publication gate on validation status?
- Did a downstream post-processing command report its own failure code?

**Fix:** split data generation and final validation into explicit stages with clear statuses. Consumers must never judge overall success solely from an internal JSON `"success"` field when exit code or policy mandates validation.

## 57. Scenario J: Log viewer displays stderr before stdout

An app prints "started" to stdout and then "failed" to stderr, yet the collector shows "failed" first.

### Likely cause

Stdout and stderr use different buffering policies, or the collector polls separate queues and orders lines by receipt timestamp rather than origin time.

### Improvements

- Emit timestamps and sequence IDs from the application along with process/step tags.
- Preserve per-stream tags where supported by the collector.
- Avoid merging streams early when consumers need stream distinction.
- Once origin timestamps are lost, acknowledge that exact chronological order cannot be reconstructed reliably.
- Never force a PTY or inject `head` purely to make logs "prettier", since both distort buffering and exit status.

## 58. Safe lab: collecting all three signals from a command

This Bash script uses a **harmless simulated child command** returning status 7 and writes two temporary files inside a directory you own, using no network or system data.

~~~bash
#!/usr/bin/env bash
set -u

lab_dir=$(mktemp -d) || exit 1

cleanup() {
    rm -f -- "$lab_dir/out.txt" "$lab_dir/err.txt"
    rmdir -- "$lab_dir"
}
trap cleanup EXIT

if bash -c '
    printf "result=partial\n"
    printf "warning: source B unavailable\n" >&2
    exit 7
' >"$lab_dir/out.txt" 2>"$lab_dir/err.txt"
then
    command_status=0
else
    command_status=$?
fi

printf 'command status=%s\n' "$command_status"
printf '\n=== stdout ===\n'
cat -- "$lab_dir/out.txt"
printf '\n=== stderr ===\n'
cat -- "$lab_dir/err.txt"
~~~

### Expected outcome

- The child exits **7**.
- Stdout holds `result=partial`.
- Stderr holds `warning: source B unavailable`.
- Notice the outer lab script exits 0 because the final `cat` succeeds; if CI must fail when the child fails, exit with `$command_status` explicitly after printing diagnostics.
- Uses standard Unix `mktemp`/`rm`/`rmdir`; behavior can vary under custom temp-filesystem policies.

### Try variations

Change the child exit to `0` and `3`, move the warning from stderr to stdout, and compare output text and exit status. Keep strictly dummy values with zero secrets inside temp files.

## 59. Practice exercises with answers

These exercises use synthetic scenarios or safe read-only observations. Never run remote commands against unauthorized hosts, overwrite production artifacts, or print secrets to logs. You can work through them on paper if Bash/PowerShell/Python/Node are unavailable locally.

### Exercise 1 — The essential trio

**Question:** What are the minimum three signals needed to evaluate a process run?

**Answer:** Stdout, stderr, and termination/exit status, interpreted alongside command context. No single signal on its own proves full success.

### Exercise 2 — Warning on stderr

**Scenario:** Stdout reads `done`, stderr reads `warning`, exit status is 0. Can this count as success?

**Answer:** Potentially yes under the command's contract; stderr does not automatically equal fatal failure. Verify warning policy and validate output artifacts.

### Exercise 3 — Data on stdout with exit 7

**Question:** Should you publish the output immediately?

**Answer:** No, if the contract requires status 0 / full completion. Treat it as potential partial output and validate both status and schema before publishing.

### Exercise 4 — Redirecting streams

**Task:** In Bash, write stdout to `out.txt` and stderr to `err.txt`.

**Answer:**

~~~bash
some-command >out.txt 2>err.txt
~~~

Be careful not to overwrite important existing files without permission.

### Exercise 5 — Redirection order

**Question:** Are `command >all 2>&1` and `command 2>&1 >out` equivalent?

**Answer:** No. Redirections evaluate left to right; the second form sends stderr to stdout's original target before redirecting stdout to `out`.

### Exercise 6 — `/dev/null`

**Question:** Does `command >/dev/null` silence stderr?

**Answer:** No; it discards stdout only. To silence both on Unix-like systems you would write `>/dev/null 2>&1`, though during troubleshooting discarding diagnostics hides useful clues.

### Exercise 7 — Capturing `$?`

**Scenario:** After running `build`, you run `echo done` and then read `$?`. Whose status is it?

**Answer:** `echo`'s status (typically 0). Capture `$?` immediately after `build` or wrap `build` in `if build; then ... else ... fi`.

### Exercise 8 — Exit 126/127

**Question:** What do POSIX-like shells typically indicate with codes 126 and 127?

**Answer:** 126 commonly means command found yet not executable/invocable; 127 means command not found. Applications themselves can return the same codes, so check stderr and context.

### Exercise 9 — `grep` finds no match

**Scenario:** `grep -q READY status.txt` exits 1. Is that always an infrastructure failure?

**Answer:** No. `grep` normally uses 1 for "no match found"; distinguish that from processing error codes (often 2) per tool contract.

### Exercise 10 — `diff` returns 1

**Question:** What does `diff fileA fileB` exiting 1 typically mean?

**Answer:** The two files differ. Never assume it crashed if your purpose is detecting file differences.

### Exercise 11 — `PIPESTATUS`

**Task:** In Bash, capture both stage exit codes of a two-stage pipeline right after execution.

**Answer:**

~~~bash
stage-a | stage-b
stages=( "${PIPESTATUS[@]}" )
~~~

Inspect `${stages[0]}` and `${stages[1]}` with zero intervening commands between the pipeline and the array copy.

### Exercise 12 — `pipefail`

**Question:** Does `pipefail` always return the exit code of the first failing stage?

**Answer:** No. In Bash it returns the nonzero status of the **rightmost** failing stage, or 0 if every stage succeeded.

### Exercise 13 — `tee`

**Scenario:** `build | tee build.log` exits 0 even though `build` failed. Why?

**Answer:** Default pipeline status reflects the trailing `tee` process. Use `PIPESTATUS` or `pipefail` and inspect logger failures separately.

### Exercise 14 — `head` / `SIGPIPE`

**Question:** Why does `producer | head -n 1` occasionally trigger `SIGPIPE`?

**Answer:** `head` closes its read pipe once satisfied, causing the still-writing `producer` to hit a broken pipe. Depending on workload, that can be normal or an error under `pipefail`.

### Exercise 15 — `set -e`

**Question:** Does `set -e` ensure every nonzero status is handled properly per business rules?

**Answer:** No. It exempts conditionals, `&&`/`||` chains, and non-final pipeline stages while potentially aborting on expected nonzero outcomes like `grep` no-match.

### Exercise 16 — `|| true`

**Question:** What harm can `deploy || true` cause?

**Answer:** It suppresses nonzero failure statuses from `deploy`, making CI turn green when deployment failed. Allow only explicitly expected nonzero codes per contract.

### Exercise 17 — Command substitution

**Scenario:** `local result=$(some-command)` masks an error status. Why?

**Answer:** The `local` builtin returns 0 and overwrites the substitution's exit code. Separate `local result` onto its own line before assignment and status check.

### Exercise 18 — PowerShell's two status variables

**Question:** Do `$?` and `$LASTEXITCODE` serve the same purpose?

**Answer:** No. `$?` tracks the success Boolean of the latest PowerShell operation, whereas `$LASTEXITCODE` records the numeric exit code of the last native executable and is not updated by cmdlets.

### Exercise 19 — Cmdlets and `$LASTEXITCODE`

**Scenario:** `Get-Item` fails while `$LASTEXITCODE` still reads 0 from a prior native command. Can you conclude `Get-Item` succeeded?

**Answer:** No. Check immediate `$?`, the error record, or use `-ErrorAction Stop` inside `try/catch`.

### Exercise 20 — Non-terminating errors

**Question:** Why might `try/catch` fail to catch a cmdlet error?

**Answer:** The cmdlet likely raised a non-terminating error and kept going. Pass `-ErrorAction Stop` on mandatory calls when supported.

### Exercise 21 — `Write-Warning`

**Question:** Does `Write-Warning` always make PowerShell exit nonzero?

**Answer:** No. The warning stream is independent of error/exit status; enforcing warnings-as-errors requires explicit policy logic.

### Exercise 22 — `$Error` history

**Question:** Does `$Error.Count -gt 0` prove the command just run failed?

**Answer:** No. `$Error` holds prior session error history. Evaluate records belonging specifically to the current invocation.

### Exercise 23 — CMD `if errorlevel`

**Question:** In CMD, does `if errorlevel 1` test "equals 1" or "greater than or equal to 1"?

**Answer:** `>= 1` under CMD semantics. Never treat it as strict equality with 1.

### Exercise 24 — CMD percent expansion

**Scenario:** `%ERRORLEVEL%` inside a `(...)` block prints a stale value. Why?

**Answer:** CMD expands `%VAR%` at parse time across the entire parenthesized block. Restructure control flow or capture status according to CMD's parse/evaluation rules.

### Exercise 25 — Python `CompletedProcess`

**Task:** Name the three attributes holding output and status when calling `subprocess.run(..., capture_output=True)`.

**Answer:** `result.stdout`, `result.stderr`, and `result.returncode`.

### Exercise 26 — Python spawn errors

**Scenario:** `subprocess.run(["no-such-tool"])` raises `FileNotFoundError`. Did a child process launch and return 127?

**Answer:** No. Spawn failed in the OS process-creation step, so no child ran or returned a `CompletedProcess.returncode`.

### Exercise 27 — Python `check=True`

**Question:** What does `check=True` do when the child exits nonzero?

**Answer:** Raises `subprocess.CalledProcessError` carrying the return code and any captured stdout/stderr.

### Exercise 28 — Python timeouts

**Scenario:** `subprocess.run(..., timeout=5)` raises `TimeoutExpired`. Does that mean the app exited with code 5?

**Answer:** No. Timeout comes from the orchestrator; the child may have been terminated mid-work with partial side effects.

### Exercise 29 — Python binary output

**Question:** Why is `text=True` unsuitable for binary stdout?

**Answer:** It decodes bytes as text using an encoding, corrupting or failing on arbitrary binary payloads. Capture raw bytes instead and keep diagnostics out of stdout.

### Exercise 30 — Node `spawnSync`

**Task:** Name four fields distinguishing `spawnSync` results.

**Answer:** `status` (numeric exit code), `signal` (termination signal), `error` (spawn/sync failure), and `stdout`/`stderr` (output streams).

### Exercise 31 — Node `close`

**Question:** Why is the `close` event generally safer than `exit` for reading full captured streams?

**Answer:** `close` fires only after the child exits **and** all stdio streams finish closing, whereas `exit` can arrive while streams still hold unread data.

### Exercise 32 — SSH status 255

**Question:** Does SSH exiting 255 guarantee a network failure?

**Answer:** No. OpenSSH clients emit 255 for transport/client faults, yet a remote application can also exit 255; inspect client stderr and remote context.

### Exercise 33 — SSH PTY stderr merging

**Question:** Can `ssh -tt` merge remote stdout and stderr into a single stream?

**Answer:** Yes, when the remote app writes both to the allocated PTY slave. Local redirection cannot separate original sources afterward.

### Exercise 34 — CI `continue-on-error`

**Scenario:** A GitHub Actions step had failure `outcome` yet green `conclusion`. Why?

**Answer:** `continue-on-error` was likely configured. Inspect exact provider outcome fields and the underlying command status.

### Exercise 35 — `docker logs` vs `exec`

**Question:** Does `docker logs` prove a `docker exec` child command succeeded?

**Answer:** No. Main container logging and ad-hoc `exec` processes use separate paths; capture the `exec` invocation's own streams and status.

### Exercise 36 — Kubernetes `logs` vs `exec`

**Question:** Does `kubectl exec` exiting 0 prove the pod's main workload is healthy?

**Answer:** No. `exec` runs an independent process; assess health via workload probes, pod status/events, and container logs.

### Exercise 37 — Status 137

**Scenario:** A container exits 137. Can you declare it was killed by OOM immediately?

**Answer:** No. It indicates `SIGKILL`, which requires checking `OOMKilled` flags, runtime events, memory graphs, and cancellation records.

### Exercise 38 — Log line ordering

**Question:** Why can stderr "failed" appear before stdout "started" even when the app wrote them in the opposite order?

**Answer:** Differing stream buffering, collector queues, or OS scheduling can reorder lines on screen. Add source-side timestamps and sequence IDs.

### Exercise 39 — Partial artifacts

**Scenario:** An output file exists on disk while the producing command exited 4. Should you upload the artifact immediately?

**Answer:** No, if the contract requires full completion. Verify status, schema, completeness, and publish atomically.

### Exercise 40 — Evidence checklist

**Task:** List at least seven facts needed to investigate a failing CI command.

**Answer:** Tool/version, secret-redacted exact invocation, OS/shell/cwd, whether process launched, source-attributed stdout and stderr, exit status/signal/timeout, per-stage pipeline statuses, runner/wrapper policy outcomes, input/output schema, external side effects, and timestamped events—never guessing from one log word.

## 60. Checklist: reading stdout, stderr, and exit codes together

- [ ] I distinguish stdin, stdout, stderr, and process exit status.
- [ ] I do not equate non-empty stdout with command success.
- [ ] I do not equate non-empty stderr with command failure.
- [ ] I interpret exit codes strictly according to each tool's contract.
- [ ] I distinguish exit code 0 from schema-valid and complete output.
- [ ] I recognize a command can fail silently without printing text.
- [ ] I separate warnings, expected nonzero results, and fatal failures.
- [ ] I verify `grep`/`diff` status semantics in docs rather than using one generic rule.
- [ ] I distinguish stdout (fd 1), stderr (fd 2), and stdin (fd 0).
- [ ] I know `>` and `2>` redirect separate descriptors in Bash.
- [ ] I understand why `>file 2>&1` differs from `2>&1 >file`.
- [ ] I avoid merging stdout and stderr when downstream consumers parse stdout.
- [ ] I avoid sending both streams to `/dev/null` before diagnosing an error.
- [ ] I save `$?` immediately after the command with no intervening debug commands.
- [ ] I distinguish child exit codes from wrapper or launcher exit codes.
- [ ] I verify whether a process spawned before inspecting an exit code.
- [ ] I do not mistake `tee`'s exit status for the upstream build's exit status.
- [ ] I copy Bash `PIPESTATUS` immediately after a pipeline completes.
- [ ] I know `pipefail` selects the rightmost failing stage's nonzero code.
- [ ] I do not assume `pipefail` is portable across all POSIX `sh` builds.
- [ ] I recognize `head`/early reader closure can trigger `SIGPIPE` upstream.
- [ ] I know `set -e` has context exemptions and does not replace business error logic.
- [ ] I avoid unconditional `|| true` on critical steps.
- [ ] I never let `local var=$(cmd)` mask command-substitution exit codes.
- [ ] I distinguish PowerShell success, error, warning, and information streams.
- [ ] I capture PowerShell `$?` immediately after the target operation.
- [ ] I know `$LASTEXITCODE` tracks native binaries rather than cmdlets.
- [ ] I distinguish terminating from non-terminating PowerShell errors.
- [ ] I use `-ErrorAction Stop` and `try/catch` for required cmdlet steps.
- [ ] I do not treat `$Error.Count > 0` as failure of the latest command.
- [ ] I do not expect `Write-Warning` to force a nonzero exit by default.
- [ ] I verify PowerShell version differences when relying on native stream behavior.
- [ ] I know CMD `if errorlevel N` tests `status >= N`.
- [ ] I guard against stale parse-time `%VAR%` values inside CMD blocks.
- [ ] I capture Python `stdout`, `stderr`, and `returncode` for the exact invocation.
- [ ] I separate spawn `OSError` from child `CalledProcessError`.
- [ ] I do not mistake Python `TimeoutExpired` for an application exit code.
- [ ] I avoid decoding binary stdout as text by default.
- [ ] I pass Python argv lists rather than untrusted strings into `shell=True`.
- [ ] I inspect Node `status`, `signal`, `error`, and streams separately.
- [ ] I understand Node's `close` event waits for stdio streams to finish closing.
- [ ] I enforce streaming/backpressure and memory limits for large outputs.
- [ ] I separate SSH client/transport faults from remote command failures.
- [ ] I do not treat SSH exit 255 as proof of a network outage without context.
- [ ] I know SSH PTY allocation can merge remote stdout and stderr.
- [ ] I disable PTY allocation when consuming machine-readable SSH output.
- [ ] I distinguish CI step `outcome`/`conclusion` from native exit status.
- [ ] I inspect provider wrapper policies such as fail-on-stderr.
- [ ] I identify the exact runner, shell, process, and job when reading CI logs.
- [ ] I never infer `docker exec` exit status from `docker logs`.
- [ ] I separate Kubernetes `exec`, container logs, and main workload lifecycle.
- [ ] I never conclude OOM from status 137 without runtime/memory evidence.
- [ ] I inspect signals, timeouts, and supervisor cancellation events.
- [ ] I distinguish timeout-wrapper exit codes from app return codes.
- [ ] I recognize retries can duplicate partial side effects.
- [ ] I apply idempotency, backoff, and retry budgets appropriately.
- [ ] I understand buffering and collectors can invert stdout/stderr ordering.
- [ ] I emit source-side timestamps and correlation IDs when timelines matter.
- [ ] I handle ANSI escapes, CRLF, and control bytes so parsers do not choke.
- [ ] I never treat regex matching `ERROR` as the sole failure predicate.
- [ ] I validate stdout schemas and result completeness/counts.
- [ ] I never publish an output file merely because it exists on disk.
- [ ] I enforce validation and atomic promotion around partial artifacts.
- [ ] I ensure diagnostic logging does not alter exit codes or timing behavior.
- [ ] I never dump `env`, full secrets, or raw credentialed argv into debug logs.
- [ ] I do not rely blindly on CI secret masking for every secret encoding.
- [ ] I protect captured logs with redaction, IAM access controls, and retention rules.
- [ ] I never render raw untrusted terminal escape sequences blindly.
- [ ] I classify failures across launch, termination, wrapper, application, and resource layers.
- [ ] I read stdout, stderr, and status from the exact target command, not the next statement.
- [ ] I locate the true failing step instead of reading only the bottom CI log line.
- [ ] I can justify continue/retry/fail decisions from the explicit application contract.

## 61. Takeaways

**Stdout, stderr, and exit codes are three distinct signals.** Stdout normally carries standard data, stderr carries diagnostics, and termination status encodes the completion contract reported by the process/launcher. A process can emit data and fail, emit stderr warnings and succeed with 0, or exit nonzero silently. Never judge success solely by **non-empty output**, presence of the word **ERROR**, or **non-empty stderr**. Evaluate all three together with invocation, input, tool/version, shell, cwd, and created resource state.

**Shells transform what you observe.** In Bash, `>` and `2>` split streams while `2>&1` merges them left-to-right. Pipelines default to the final command's exit status; `PIPESTATUS` and `pipefail` reveal upstream failures, especially around `tee`. Save `$?` immediately after the command; `set -e` has exceptions, `|| true` hides real failures, and `head` can send `SIGPIPE`. Validate completion, exit status, and schema before promoting partial outputs.

**PowerShell, CMD, Python, and Node each follow distinct error models.** PowerShell separates object/error/warning streams, `$?`, and `$LASTEXITCODE`, and non-terminating cmdlet errors do not trigger `try/catch` automatically. CMD uses `ERRORLEVEL` and parse-time block expansion. Python `subprocess` separates spawn errors, return codes, streams, timeouts, and signals; Node `child_process` separates `status`, `signal`, `error`, `exit`, and `close`. Never apply one runtime's status conventions blindly to another.

**CI, SSH, and containers stack multiple wrapper layers.** Nonzero exits can come from the application, shell step, SSH client, Docker/Kubernetes `exec`, runner policy, or timeout supervisor. SSH PTYs merge streams; CI log viewers merge and reorder lines due to buffering. Code 137 points to `SIGKILL` yet **does not prove OOM**. Before retrying, check partial side effects and idempotency instead of looping blindly on silent failures.

**Resilient workflow:** identify the exact invocation; confirm the process actually launched; separate normal exits, signals, and timeouts; capture stdout, stderr, and status from the **exact right source**; verify pipeline stages and wrappers; validate output schemas and side effects; and decide continue/fail/retry from the defined contract. Log cleanly, redact secrets, preserve stream identity when needed, and ensure instrumentation never alters the bug under investigation. Doing so makes shell automation diagnostics deterministic, reproducible, and safe.
