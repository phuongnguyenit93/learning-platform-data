# Exit Code Validation: Safely Checking Exit Codes When Invoking OS Commands

> **Chapter:** OS command injection  
> **Lesson:** Exit code validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax. Topics connect SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses.

## Learning Objectives

After studying this lesson, you can:

1. Explain what an **exit code** is and distinguish process execution status from **business outcome**.
2. Identify branches requiring handling: failed to launch, normal exit, error code exit, signal/kill termination, timeout, malformed output, and partial side effects.
3. Apply exit-code validation against the **exact executable's contract**, never assuming every non-zero code means the same kind of error.
4. Invoke processes using a **separate executable and argument list**, never putting external data into shell strings; also prevent **argument/option injection**.
5. Write proper handling patterns in Python `subprocess`, Node.js `child_process`, Java `ProcessBuilder`, and shell scripts.
6. Classify errors for logging, monitoring, and API responses without leaking `stderr`, paths, secrets, or sensitive contents.
7. Design unit/integration tests proving safe behavior across changing exit codes, signals, timeouts, outputs, and resource permissions.

## 1. What Is an Exit Code?

When the operating system spawns a process, that program can **terminate and report status** back to the parent process. Status is typically represented as an **exit code**.

By common convention across many Unix/Linux tools:

- `0`: the tool reports successful completion according to **the tool's own definition**.
- Non-zero code: another status; it might mean "not found," "invalid input," "system error," "unauthorized," "differences found," or "operation failed."
- A process terminating via a **signal** is a separate case; programming language APIs may represent it differently from normal exit codes.

However, **an exit code is not general proof that business logic succeeded, data was fully written, or the action was authorized**. It is solely a signal from the child program; its meaning must be checked against the contract of the exact executable, version, and invocation mode.

For example, `grep` commonly specifies:

| `grep` Status | Common Exit Code | Meaning for a Search API |
|---|---:|---|
| Matching line found | `0` | Results exist |
| No matching line found | `1` | No results; can be a normal business outcome |
| Error encountered | Typically `2` or documented error code | Technical error requiring handling |

This example applies to common `grep` implementations; **do not use `grep`'s code table to infer status codes for `git`, `curl`, compilers, or internal scripts**.

## 2. What Is Exit Code Validation?

**Exit code validation** means the application **waits for the process's final result**, reads the termination status, compares it against the **permitted status set for the operation**, and then decides to:

- Return a genuinely successful result.
- Return a normal business status such as "not found."
- Report a controlled technical error.
- Halt the processing pipeline and skip dependent steps.
- Record logs, operational metrics, or trigger alerts appropriately.
- If the operation has side effects, **verify final state** or perform recovery/reconciliation as needed.

Conceptually:

```text
Authenticated request / validated data
                  |
                  v
   Select fixed/bounded executable + argv
                  |
                  v
         Launch subprocess
                  |
        +---------+----------+
        |                    |
        v                    v
   Spawn failed         Spawn succeeded
        |                    |
        v                    v
  Technical error       Wait for process
                             |
                 +-----------+------------+
                 |           |            |
                 v           v            v
              Timeout     Signaled     Normal exit
                 |           |            |
                 v           v            v
             Controlled  Controlled   Check exit code
               error       error             |
                                  +----------+----------+
                                  |          |          |
                                  v          v          v
                               Success   No match    Failure
                                  |          |          |
                                  +----------+----------+
                                             |
                                             v
                                 Verify output/side effects
                                 before returning API result
```

Checking the exit code must be one step inside a **safe process-control workflow**, not an isolated `if (returncode == 0)` line.

## 3. Direct Relationship to OS Command Injection

**OS command injection** occurs when untrusted data enters a command string that a **shell or command interpreter** reads as syntax rather than strictly as data.

Unsafe Python example:

```python
import subprocess

def search_unsafe(term):
    command = "grep " + term + " /srv/app/catalog.txt"
    return subprocess.run(command, shell=True)
```

`shell=True` lets the shell interpret **the entire** `command` string. If `term` contains shell syntax, the sender can alter the meaning of the executed program.

A developer might add:

```python
completed = subprocess.run(command, shell=True)
if completed.returncode != 0:
    raise RuntimeError("Command failed")
```

Checking the exit code here **does not fix the injection bug**. Once the shell has executed unintended syntax, the exit code may reflect the last command, a wrapper, or attacker-controlled behavior. Unintended actions may have already happened **before** the process returned a status.

**Principle:**

1. First, **eliminate the need to invoke a shell** if a direct library API exists.
2. If a process must be created, use an **executable selected in trusted code + separate argument list**, never building a shell command string from input.
3. Control **option and path semantics** of the executable.
4. Only then **validate the exit code** and actual results against the contract.
5. Restrict process/DB/file/network privileges to limit impact if bugs remain.

Exit code validation is part of **consequence control and correctness**, not a substitute for sink-level injection prevention.

## 4. Four Questions Before Trusting an Exit Code

Before writing `returncode == 0`, answer:

1. **Which program returned this code?** Is it the intended executable, path, and version? Is there a wrapper or intermediate shell?
2. **What does the code mean?** Does `0` confirm the required action occurred or merely that the command ran? Is `1` "no match" or an error?
3. **Has the process truly terminated?** Did you call `wait`/`communicate`/`close`, or just see the process spawn? Was it timed out/signaled?
4. **Have business postconditions been verified?** Valid data, file existence, matching checksum, proper object permissions, no partial updates?

For instance, a download tool can exit `0` even when an HTTP server returned an unexpected application status if HTTP-error failure flags were omitted. A sync tool might report success with warnings needing attention or only complete one stage. Custom tools can use completely different exit codes.

**Never build security rules on the assumption that "every exit 0 means authorized."** Permissions must be checked **before** the command runs, and any side effects must be verified per use case.

## 5. Distinguishing Process Outcomes

| Situation | Typical Manifestation | Handling |
|---|---|---|
| Executable not found | Spawn exception, e.g., `FileNotFoundError` | Configuration/deployment error; never treat as no-match |
| Lacks permission to run executable | OS exception, e.g., `PermissionError` | Permission error; check principal, never auto-run as admin |
| Process runs and returns `0` | Normal exit | Mark success only when contract and postconditions hold |
| Process runs and returns no-match code | E.g., `grep` returns `1` | Normal business result if endpoint permits it |
| Process returns error code | Code outside valid set | Fail closed; do not run dependent steps |
| Process signaled/killed | Separate termination status | Never infer success; partial side effects may exist |
| Timeout | Exceeded time budget | Terminate process, clean up, report controlled error |
| Returns `0` yet output violates contract | Invalid JSON, missing file, hash mismatch | Business/verification failure |
| Returns non-zero after partial write | Command failed mid-way | Inspect/roll back/reconcile side effects |
| Shell pipeline/wrapper | Code of shell or final step | Must check wrapper semantics; avoid trusting single code for all steps |

In Python `subprocess` on POSIX systems, a **negative** `returncode` usually indicates the child was terminated by the corresponding signal. On other platforms, encoding differs; never assume all negative numbers denote signals on Windows.

In Node.js, termination events can provide `code` and `signal` separately; when a process is killed by a signal, `code` may be `null`. When spawning fails, the `error` event must also be handled.

## 6. Not Every Non-Zero Code Is a Server Error

A common flawed policy:

```python
if result.returncode != 0:
    return {"error": "Search failed"}, 500
```

For a search feature using `grep`, **not found** is a valid outcome. Treating `1` as a system error makes the endpoint return `500` for every zero-hit query; this can trigger pointless retries and skew operational metrics.

Conversely, accepting both `0` and `1` for a program with a different contract is also wrong.

Maintain a **per-tool status table**:

| Tool/Task | Illustrative Valid Statuses | Meaning |
|---|---|---|
| `grep` | `0`, `1` | Match / no match; other errors per implementation |
| `git diff --quiet` | `0`, `1` | No differences / differences exist; other errors handled separately |
| Compiler | Typically `0` | Compiled per tool; verify artifacts and warnings per policy |
| Backup tool | Per specific docs/version | May distinguish success, partial, warning, error |
| Internal CLI | Team-defined versioned contract | May have enum for success/no-op/invalid/config/system failure |

These are **illustrative examples**, not status tables replacing tool documentation. Especially for internal scripts, publish exit-code meanings in the script's interface docs and test them accordingly.

## 7. Python: subprocess.run and Exit Code Validation

### 7.1. Safer Pattern for String Searching

Suppose an API needs to return a boolean indicating whether a string appears in a **fixed, read-authorized** data file. Whenever possible, use Python libraries to read and search strings without invoking `grep`. When using a Linux-installed CLI is mandatory, an example is:

```python
import subprocess

CATALOG = "/srv/app/catalog.txt"

class SearchFailure(Exception):
    pass

def catalog_contains(term: str) -> bool:
    if not isinstance(term, str) or not (1 <= len(term) <= 100):
        raise ValueError("Invalid search term")
    if "\x00" in term:
        raise ValueError("NUL is not allowed")

    argv = [
        "/usr/bin/grep",
        "-F",
        "-q",
        "-e", term,
        "--",
        CATALOG
    ]

    try:
        result = subprocess.run(
            argv,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise SearchFailure("Search timed out") from exc
    except OSError as exc:
        raise SearchFailure("Search process could not start") from exc

    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False

    raise SearchFailure("Search tool failed")
```

**Distinct protection layers:**

- `argv` is an **argument list**: input is not concatenated into a shell command.
- `shell=False` avoids the shell syntax interpretation layer.
- `/usr/bin/grep` is a specific executable, never taking a program name from clients.
- `-F` searches literal strings instead of regexes.
- `-e` lets the keyword be passed as a pattern **even if starting with `-`**, preventing option interpretation.
- `--` marks end of options before the filename (supported by GNU/BSD grep in respective environments).
- Target file is a server-selected path; callers do not control the file path.
- `timeout` prevents indefinite waiting in the example; `stdin/stdout/stderr` need no data so they are detached from requests.
- Codes `0`/`1` map to exactly two business states; any other code, including abnormal termination, is an error.
- Never return raw `stderr` or raw error code numbers to clients as security data.

**Subtle `grep -q` note:** some implementations like GNU grep can exit `0` immediately upon seeing a match **even if read errors occur elsewhere in the file**. Thus the example fits **"was the string found?"** on a managed file, **but is not a full-file integrity check**. If business logic needs certainty the entire file read cleanly, use file-reading APIs checking I/O errors or a tool/mode with a different contract.

On Windows, `/usr/bin/grep` and these signal codes do not apply; use APIs or executables verified in that environment.

### 7.2. Why Is `check=False` Intentional Here?

`subprocess.run` has a `check=True` option. When enabled, Python raises `CalledProcessError` for any non-zero exit code. Yet for `grep`, code `1` is a normal no-match state. Using `check=False` lets the application classify **both 0 and 1** and fail on other codes.

If a task has only a single valid success state (`0`), `check=True` can fit, provided:

- Catch `CalledProcessError` and do not expose exception/stderr details in responses.
- Still handle `TimeoutExpired` and `OSError` separately.
- Still verify outputs/side effects when required by contract.
- Never believe `check=True` blocks command injection.

Example:

```python
try:
    completed = subprocess.run(
        ["/usr/bin/tool", "--fixed-operation"],
        check=True,
        timeout=5,
        capture_output=True,
        text=True
    )
except subprocess.CalledProcessError:
    # Nonzero exit: investigate internally, return generic API error.
    raise ServiceError("Operation failed")
except subprocess.TimeoutExpired:
    raise ServiceError("Operation timed out")
except OSError:
    raise ServiceError("Could not start operation")
```

This assumes `/usr/bin/tool` exists and has a success contract of `0`. `capture_output=True` can accumulate output in memory; for large or untrusted output, enforce **size limits/streaming or avoid capturing**, rather than copying this verbatim for unbounded-output processes.

## 8. Argument Injection Can Still Happen Without a Shell

Bypassing the shell **does not mean the executable lacks its own parser**. Many programs read arguments starting with `-` or `--` as options, or accept expressions, regexes, paths, URLs, or file-based configs.

Semantically flawed example:

```python
subprocess.run([
    "/usr/bin/grep",
    user_term,
    "/srv/app/catalog.txt"
], shell=False)
```

Here `user_term` is an argv element, so it will not become a `;` or shell pipeline. Yet if it starts with `-`, `grep` can interpret it as an option.

The mitigation in section 7 uses `-e` before the pattern argument:

```python
[
  "/usr/bin/grep",
  "-F", "-q", "-e", user_term,
  "--", "/srv/app/catalog.txt"
]
```

However:

- Not every executable supports `--`.
- `-e` syntax applies only to tools supporting that option.
- Some CLIs treat strings starting with `@`, `=`, or other prefixes as **special response files/configs/options**.
- Untrusted inputs can be **paths** with symlinks/traversal, not only leading hyphens.
- Some CLIs invoke subcommands, scripts, or other programs based on arguments.

Therefore, **read the tool's exact argument contract**, use fixed options, business validators, controlled paths, and least privilege. Exit codes only show how the tool terminated; they **cannot catch every unintended option choice** if the CLI considered that choice valid.

## 9. Node.js: Waiting for Termination Events and Distinguishing code/signal/error

In Node.js:

- `child_process.exec(...)` typically runs a command string via a shell; inappropriate for external data concatenated into commands.
- `spawn(file, args, options)` and `execFile(file, args, ...)` can pass structured executable/argv, bypassing the shell by default in normal usage.
- `spawn` is asynchronous; creating the process object **does not mean the process succeeded**.
- Distinguish the `error` event when spawning fails from `close` when streams have closed and the process has exited.

Example with `grep` on Linux:

```javascript
const { spawn } = require("node:child_process");

function catalogContains(term) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 100 ||
      term.includes("\0")) {
    return Promise.reject(new Error("Invalid search term"));
  }

  return new Promise((resolve, reject) => {
    const child = spawn(
      "/usr/bin/grep",
      ["-F", "-q", "-e", term, "--", "/srv/app/catalog.txt"],
      {
        shell: false,
        stdio: "ignore",
        timeout: 3000
      }
    );

    child.once("error", () => {
      reject(new Error("Search process failed to start"));
    });

    child.once("close", (code, signal) => {
      if (signal !== null || code === null) {
        reject(new Error("Search process was interrupted"));
        return;
      }
      if (code === 0) {
        resolve(true);
      } else if (code === 1) {
        resolve(false);
      } else {
        reject(new Error("Search process failed"));
      }
    });
  });
}
```

The `Promise` resolves/rejects on the first settlement; Node may emit `close` after `error` in some scenarios, yet handlers must never return success if spawning failed. The example collects no output because `grep -q` only needs the found/not-found signal.

Here `timeout` triggers process termination via Node's mechanism; error paths are classified via `signal/code`, though interruption behavior cannot be assumed identical across all OSes. If a task must manage a **process tree**, where children spawn sub-processes or need complex cleanup, design dedicated cancellation and supervision.

In web APIs, handlers should map technical errors to generic messages and log controlled details; **never** return raw `Error` objects or `stderr` to clients.

## 10. Java: ProcessBuilder, waitFor, and exitValue

`ProcessBuilder` lets you supply the executable and argv as separate elements, avoiding `sh -c` or `cmd.exe /c` when unnecessary.

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class CatalogSearch {
    public static boolean contains(String term)
            throws IOException, InterruptedException {

        if (term == null || term.isEmpty() ||
            term.length() > 100 || term.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/grep",
            "-F", "-q", "-e", term,
            "--", "/srv/app/catalog.txt"
        );

        // Java 9+: unused outputs.
        builder.redirectInput(ProcessBuilder.Redirect.PIPE);
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();
        try {
            boolean finished = process.waitFor(3, TimeUnit.SECONDS);
            if (!finished) {
                process.destroyForcibly();
                process.waitFor();
                throw new IOException("Search process timed out");
            }

            int code = process.exitValue();
            if (code == 0) return true;
            if (code == 1) return false;
            throw new IOException("Search process failed");
        } catch (InterruptedException e) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw e;
        }
    }
}
```

Key points to understand:

- `builder.start()` only confirms process launch per runtime capability; it **does not** mean the tool completed its task.
- `waitFor(timeout, unit)` reports whether the process finished within the allowed time.
- Call `exitValue()` only once the process is known to have terminated, or be ready to handle `IllegalThreadStateException` if not.
- `destroyForcibly()` may not be synchronous instantaneously on every platform; the example waits afterward to reap, while production needs clear shutdown/process-tree policies.
- If the thread is interrupted, handle it and restore the interrupt flag properly.
- `Redirect.DISCARD` requires Java 9+; older versions need equivalent stream-draining strategies.
- `Redirect.PIPE` for input is default; for tools reading no stdin, **close the process's output stream** to send EOF. If a tool waits on stdin or emits large output, design communication/streaming to prevent deadlocks.
- Never put raw `term` into a shell command; all other parameters are server-defined.

When using `Runtime.exec(String)`, do not assume it parses like a Unix shell; many APIs have custom tokenizers. Using `ProcessBuilder` with an **intentional token list** is much clearer.

## 11. Shell Scripts: Capturing Exit Codes at the Right Moment

Sometimes a task is a **fixed script controlled by the development team**. Even then, a shell is a complex syntax interpreter; avoid turning raw input into script fragments or passing it straight into `sh -c`.

When a script must classify a command's outcome:

```bash
#!/usr/bin/env bash

# Illustrative example: fixed file and options, term is a parameter.
term=$1

if grep -F -q -e "$term" -- /srv/app/catalog.txt; then
    printf 'found\n'
else
    code=$?
    if [ "$code" -eq 1 ]; then
        printf 'not-found\n'
    else
        printf 'search-error\n' >&2
        exit 2
    fi
fi
```

Subtleties:

- Double quotes around `"$term"` keep the shell passing **a single argument**, preventing word splitting or globbing.
- `-e` and `--` protect `grep`'s **option parsing** in the example, not just shell parsing.
- `$?` is captured **immediately after** the failing command branch; running `echo`/`printf` before reading `$?` overwrites the code with the new command's status.
- `if grep ...; then ... else ...` distinguishes `0` from other codes without losing status `1`.
- If a script runs multiple sequential commands, explicitly define the exit code of **the entire script**.

Warning: `grep -q` has special behavior regarding read errors as noted earlier; if input integrity must be guaranteed, use a different workflow.

**Never use `|| true` as generic error handling:**

```bash
do_important_work || true
echo "success"
```

This pattern can **mask error codes** and make a wrapper return `0` even when the core operation failed. If a specific error can safely be ignored by business logic, **classify that exact code** and document the reason clearly.

## 12. Pipelines, Wrappers, and Risk of Masked Exit Codes

Suppose a shell runs:

```bash
command_a | command_b
```

In many shells, pipeline status defaults to reflecting **the last command**; hence `command_a` can fail while `command_b` returns `0`. If the application inspects only the pipeline's overall exit code, early failures get hidden.

In Bash, `set -o pipefail` makes pipelines return an error when any command in the pipeline fails, per Bash's specific rules. However:

- `pipefail` is **not** a mandatory feature of every POSIX `/bin/sh`.
- It does not automatically provide "business success" semantics.
- It does not replace checking individual steps or recovering side effects.
- `set -e` has context exceptions around `if`, pipelines, functions, and shells; never rely on it alone to prove all errors are handled.

Example:

```bash
#!/usr/bin/env bash
set -o pipefail

trusted_generator | trusted_consumer
code=$?

if [ "$code" -ne 0 ]; then
    printf 'pipeline failed\n' >&2
    exit 1
fi
```

This example fits only when **both commands are defined in trusted code**, with no untrusted input interpolated into shell text. If application code can wire streaming/pipes via direct process APIs, managing individual processes and their separate exit codes is usually easier to control.

### 12.1. Wrappers and Nested Commands

When invoking `sh -c "..."`, `cmd.exe /c "..."`, PowerShell `-Command`, a script/batch wrapper, or another launcher, the caller may only see the **wrapper's** exit code. Wrappers can forward, transform, or drop the inner process's code.

Decide:

- Which program is the **unit owning the exit code contract**?
- Does the wrapper `exit` with the exact status of the critical step?
- With multiple steps, does the final outcome confirm **every** step met requirements?
- On timeout/kill, does the wrapper leave child processes running?

**Prefer invoking the target executable directly**, passing argv and checking the status of the exact process being monitored.

## 13. Windows: Exit Codes, PowerShell, and cmd

On Windows, exit-code representation and shell status tracking differ from Unix/POSIX.

In PowerShell:

- `$LASTEXITCODE` reflects the exit code of the most recently run native program in corresponding contexts.
- `$?` represents boolean success/failure of the most recent PowerShell command; it **is not a numeric exit code** and changes on the very next command.
- `Start-Process -PassThru -Wait` returns a process object exposing `ExitCode` once finished.
- `cmd.exe /c` has `cmd`-specific mechanics and `ERRORLEVEL`; never mechanically apply Bash rules.
- Some Windows processes return 32-bit exit codes or NTSTATUS values, with signed/unsigned display varying by API.

PowerShell example illustrating immediate capture:

```powershell
# Command path and parameters are code-controlled.
& "C:\Windows\System32\where.exe" "notepad.exe"
$code = $LASTEXITCODE

if ($code -eq 0) {
    Write-Output "found"
} elseif ($code -eq 1) {
    Write-Output "not-found"
} else {
    throw "lookup failed"
}
```

Actual exit codes of `where.exe` must be tested per Windows version and use case; never treat `1` as a universal contract for all commands.

When building Windows/.NET applications, use `ProcessStartInfo.ArgumentList` or equivalent structured argument passing instead of concatenating raw strings into `cmd.exe /c` or `powershell -Command`. Windows command-line quoting/escaping rules differ from POSIX, and individual tools parse command lines in custom ways.

**Never map Windows exit codes mechanically to HTTP status codes.** The application layer still needs business-meaningful error codes.

## 14. When stdout, stderr, and Exit Code Contradict Each Other

Normally:

- **stdout** is the data output channel.
- **stderr** is the diagnostic channel.
- **exit code** is the termination status.

Yet that is only a **convention**, not a mandatory rule enforced on all programs. Some CLIs print warnings to stderr while exiting `0`; some CLIs print error JSON to stdout while still exiting `0` per their contract.

Cases to examine:

| Exit Code | stdout/stderr | Decision |
|---|---|---|
| `0` | Output matches schema | Can succeed if postconditions hold |
| `0` | Output missing required fields | **Do not** treat as business success |
| `0` | stderr has warnings | Follow tool policy; warnings may need recording |
| Nonzero | stdout has partial data | Never treat data as complete |
| Nonzero | stderr contains paths/secrets | Never return raw to clients |
| Timeout/kill | Temporary output file exists | Verify/clean up since it may be incomplete |

An API consuming JSON from a CLI must validate **schema, format version, encoding, size, and result values** before use. If a CLI writes artifacts, verify existence, authorized name/path, size, checksum, or completion markers if business logic requires them.

### 14.1. Never Capture Unbounded Output

`subprocess.run(capture_output=True)`, `execFile` callbacks, or reading `stdout`/`stderr` into a huge string can exhaust memory if the tool emits massive data. You must:

- Bound input data, line counts/output size, and timeout.
- Stream or write to properly permissioned temporary files with quotas.
- Prevent processes from blocking on full output pipes if the parent is not reading.
- Never feed stdout from untrusted executables directly into code, HTML, or raw queries at the next step.

Status `0` cannot fix **resource exhaustion** or **injection at downstream sinks** when output is misused out of context.

## 15. Never Use Exit Codes as Authentication/Authorization Checks

A serious logic flaw is inferring from a command's result that the caller was authorized to perform the action:

```text
User requests exporting tenant B's data
                   |
                   v
      Application invokes CLI for tenant B
                   |
                   v
              CLI exits 0
                   |
                   v
     Application lets user download data
```

Even when the command succeeds, **tenant B may lie outside caller authorization**. Permissions must be verified before launching the CLI, and the process identity/service account should hold only minimal permissions on corresponding resources.

Distinguish:

1. **Authorization:** is the caller allowed to request this action/resource?
2. **Input validation:** do arguments have valid types, domains, and meaning?
3. **Injection prevention:** could data be interpreted by shell/CLI parsers as unintended syntax?
4. **Exit code validation:** with what status did the process terminate?
5. **Outcome verification:** did the right action occur on the right data and objects?

These five questions **do not substitute for one another**. An unauthorized action can still return `0`.

## 16. Exit Codes Also Do Not Replace Data Postconditions

A backup task may consist of multiple steps:

```text
Create temp file
     |
     v
Write data
     |
     v
Close/flush
     |
     v
Verify size/checksum
     |
     v
Atomically rename to final artifact
     |
     v
Mark backup successful
```

Checking only whether the file-creation command returned `0` can miss missing data, malformed files, or artifacts saved in the wrong place. A sound workflow needs **postconditions** such as:

- Artifact resides at the server-approved path.
- Not a symlink pointing to out-of-scope resources.
- Data has expected size/checksum or structure.
- Writes are considered complete only after a defined commit/rename step.
- Temporary files and partial data are cleaned up properly on failure.

For data/DB-mutating operations, transactions, idempotency keys, outbox/job-state tracking, and reconciliation may be required. Exit codes catch process errors; they are **not end-to-end integrity proof**.

## 17. Timeout and Signal Do Not Mean "Nothing Happened"

Suppose a command updated several files and then timed out. The parent receives a timeout error, yet the operation **may have already caused partial side effects**.

Questions to address:

- Was the process genuinely terminated, or are children/grandchildren still running?
- Were temporary artifacts or records modified?
- Can it be re-run **idempotently**?
- Should it roll back, compensate, or flag the job for investigation?
- If the API returns an error, will client retries create duplicate data or repeat actions?
- Can we guarantee only one worker runs the same job?

Design internal state transitions such as:

```text
QUEUED -> RUNNING -> SUCCEEDED
                 \-> FAILED
                 \-> TIMED_OUT
                 \-> NEEDS_RECONCILIATION
```

Do not treat timeouts as a simple `success=false` when business operations have critical side effects. For pure file reads, a controlled error may suffice; for money transfers, data deletion, or infrastructure provisioning, stronger reconciliation is required.

## 18. Avoiding Information Leakage Through Process Errors

Never return raw `stderr` or `exception.message` to public callers:

```python
# Do not do this: message may expose file paths, options, secrets.
return {
    "exitCode": result.returncode,
    "stderr": result.stderr
}, 500
```

A CLI can print:

- Filesystem paths, usernames, hostnames, environment variable names.
- Command-line parameters, access tokens, passwords, or URLs containing credentials.
- Input file contents or internal results.
- Stack traces, detailed versions, and library paths.
- Terminal control characters, newlines, or HTML content.

Response design:

```json
{
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Unable to complete operation.",
    "requestId": "srv-opaque-21c"
  }
}
```

Use server-generated `requestId`; internal logs should record **task type, exit classification, duration, command template ID, request ID**, without printing raw commands/args containing secrets.

Logs and monitoring UIs are also sinks: untrusted stderr data should be stored structurally, length-bounded, and **output encoded** when displayed. If log data is fed into an LLM/agent, treat it as untrusted data to prevent prompt injection.

## 19. API Design: Typed Outcomes Instead of Passing Raw Exit Codes

A good service does not force controllers to know that `grep` code `1` means "not found." The tool's adapter layer should translate exit codes into **business domain results**.

Example:

```text
Subprocess adapter
    |
    +-- exit 0 --> SearchResult.FOUND
    |
    +-- exit 1 --> SearchResult.NOT_FOUND
    |
    +-- other  --> SearchToolError
    |
    +-- timeout/spawn failure --> SearchToolError
```

The controller deals solely with `FOUND`, `NOT_FOUND`, or technical errors. Benefits of this approach:

- Each tool's exit-code table is reviewed in **one place**.
- No other caller accidentally treats `1` as success or `500`.
- `grep` can be swapped for a library API without changing the HTTP contract.
- Technical exceptions never leak straight into public responses.
- Unit and integration tests cleanly separate responsibilities.

### 19.1. Python: Classifying Exit Status into an Enum

```python
from enum import Enum, auto

class SearchResult(Enum):
    FOUND = auto()
    NOT_FOUND = auto()

class SearchToolError(RuntimeError):
    pass

def classify_grep_exit(code: int) -> SearchResult:
    if code == 0:
        return SearchResult.FOUND
    if code == 1:
        return SearchResult.NOT_FOUND
    raise SearchToolError("Unexpected grep exit status")
```

In production, the adapter must handle **spawn failures, timeouts, and signals** before calling `classify_grep_exit`, rather than turning them into valid positive numbers.

### 19.2. Never Create One Shared Code Table for All Executables

Do not write a global utility such as:

```python
def is_ok(code):
    return code in (0, 1)
```

That function might hold for some search commands while being wrong for data export, file write, or upload commands. Exit-code policies must be **bound to the specific tool + operation + contract version**.

## 20. Executable Paths, Environment, and Process Privileges

Even with exit-code checking, a process must not run with overly broad privileges or an uncontrolled execution environment.

Least-privilege checklist:

- **Fixed executable** or selected from a server-owned allowlist; never accept arbitrary program names from requests.
- Avoid resolving executables via untrusted `PATH`; use managed, deployment-verified paths.
- **Working directory** pre-selected with appropriate permissions; never let callers switch to sensitive file areas.
- **Minimal environment variables**; never pass all secrets or sensitive configs if the tool does not need them.
- Prevent input from selecting libraries/plugins/configs auto-loaded by the executable.
- Run processes under a low-privilege OS account with restricted filesystem, network, CPU, memory, and process count.
- Caller-derived file paths must stay within permitted bounds, addressing traversal/symlinks/TOCTOU per threat model.
- Enforce timeouts and output limits; manage child processes and cleanup.
- Never run tools as root/administrator just to bypass `Permission denied` errors.
- Control executable and dependency versions/provenance; exit code `0` from a tampered binary offers no security assurance.

A tool succeeding as root can be **far more dangerous** than one failing under restricted privileges. Rather than fixing errors by elevating privileges, identify which permissions are actually needed and adjust policies/file ownership properly.

## 21. Second-Order OS Command Injection and Background Jobs

Untrusted input can travel across multiple layers before becoming arguments or command strings:

```text
HTTP request
     |
     v
Save report name to database
     |
     v
Scheduled job reads report name back
     |
     v
Build shell command via concatenation
     |
     v
Shell interprets stored data
     |
     v
Exit code logged after harm occurred
```

Data stored in a DB **does not automatically become trustworthy**. If cron pulls a user-supplied string into a command fragment and runs `shell=True`, checking the process exit code **does not cure** second-order injection.

Fix in two directions:

1. **Change storage contract:** store schema-validated operation types/IDs and data values instead of shell script fragments.
2. **Fix sink in the job:** build executable/argv from server-controlled structures, re-validate historical data, enforce permissions, and verify exit codes/postconditions.

Never keep a fallback branch "if the new job fails, run the saved raw command," as it reopens the entire injection surface.

## 22. Testing Exit Code Validation

Tests should simulate and verify **every termination state**, rather than testing only the happy path.

### 22.1. Test Matrix

| Test Case | Expected |
|---|---|
| Tool returns `0` per contract | Succeeds when output/postconditions hold |
| Search tool returns `1` (no-match) | Business no-results outcome, does not turn into `500` |
| Tool returns out-of-contract error code | Technical error, dependent steps skipped |
| Missing executable | Handled by dedicated spawn-error path |
| Insufficient file execution permission | Controlled permission error; never retries as admin |
| Process signaled/killed | Never treated as success; cleanup runs |
| Tool exceeds timeout | Terminated/reconciled; avoids orphan processes |
| Input with spaces/quotes | Single argv element, alters no shell syntax |
| Input starting with `-` | Does not become option via proper CLI contract |
| Input with shell chars like `;` or `&` | Treated as argv data; opens no new commands |
| Regex-special input | Literal match when using `-F` or equivalent API |
| Tool exits `0` with invalid JSON schema | Result validation fails |
| Tool exits nonzero after side effect | Flagged for cleanup/reconciliation |
| Tool logs stderr with secrets or newlines | Response leaks nothing; logs bounded/structured |
| Pipeline first step fails, last succeeds | System detects per-step failures |
| Wrapper returns wrong code | Integration test catches contract mismatch |
| Different tenant requests same resource | Authorization blocks before launching process |
| Repeated request after timeout | Does not create out-of-policy duplicate side effects |
| Command on Windows environment | Tests code/signal/escaping against real runtime |
| Data reused from queue/DB | Never concatenated into shell commands in jobs |

Never run destructive test inputs on production hosts. Use dummy executables and dummy data, restricted privileges, and authorized test environments.

### 22.2. Unit Tests for Classifier

```python
import pytest

def test_grep_exit_classes():
    assert classify_grep_exit(0) is SearchResult.FOUND
    assert classify_grep_exit(1) is SearchResult.NOT_FOUND

    with pytest.raises(SearchToolError):
        classify_grep_exit(2)

    with pytest.raises(SearchToolError):
        classify_grep_exit(-9)
```

This test is meaningful on POSIX platforms where negative codes represent signals; in real adapters, signals/timeouts should be classified **before** calling the classifier. Tests should also assert `check=False` is explicitly configured and all out-of-contract codes fail.

### 22.3. Mocking subprocess in Unit Tests

An adapter test can mock `subprocess.run` outcomes with `returncode=0`, `1`, `2`, `TimeoutExpired`, and `OSError`. Do not assert only boolean outputs; assert:

- `shell=False`.
- Command is a list and executable comes from trusted config.
- Keyword is a **single argv element**, never interpolated into a command string.
- Timeout, stdin, stdout, stderr fit the task.
- Logs contain no raw secrets or sensitive error details.
- Errors map accurately, never swallowing exceptions to return success.

Mocks cannot prove behavior of the real executable. Add integration tests matching production OS, tool version, and permissions.

## 23. Combined Testing of Injection and Exit Status

A good security test must verify **both before and after the process runs**:

```text
Input request
      |
      v
Validation + Authorization
      |
      v
Command builder (argv, no shell)
      |
      v
Subprocess execution
      |
      v
Exit/signal/timeout classification
      |
      v
Output/side-effect validation
      |
      v
API response + audit
```

For inputs containing shell-meaningful characters, what must be proven is not "the tool returned an error code," but that:

1. No new shell command was created.
2. Executable name, working directory, environment, and option list did not change.
3. Data passed intact in one or more **contract-defined positions**.
4. Nonzero/timeout outcomes were not masked by wrappers.
5. Errors neither leaked secrets nor ran unintended dependent steps.

A test checking only "abnormal input returns HTTP 500" can miss cases where an unintended command **actually executed and returned a nonzero exit code**. Conversely, returning `200` proves nothing about safety when a program suffers argument injection yet still exits `0`.

## 24. Case Study: Product Catalog Check Task

### Context

An application has an internal endpoint for operators to check whether a product code appears in a text catalog. The initial version runs:

```python
command = "grep " + product_code + " /srv/app/catalog.txt"
result = subprocess.run(command, shell=True)
if result.returncode == 0:
    return {"found": True}
return {"found": False}
```

### Problems

- `product_code` is placed straight into a **shell string**.
- Data can be interpreted by the shell as syntax, not a search string.
- `grep` defaults to treating patterns as regexes, not literal searches.
- Inputs starting with `-` can become options.
- Every nonzero exit is treated as "not found," including file, permission, or missing-executable errors.
- No timeout and no resource limits.
- Exit code is inspected only **after** the shell string already executed.

### Improved Design

1. **Prefer eliminating the CLI** if only checking text in a file; use bounded file-reading/search libraries.
2. If calling a CLI is mandatory, use fixed executable `/usr/bin/grep` and argv list `-F`, `-q`, `-e term`, `-- fixedPath`.
3. Validate input against product code format rather than blocking arbitrary characters just to "patch the shell."
4. Run under an account with read-only access to the catalog file; no write access or out-of-scope resources.
5. Set timeouts and concurrency limits.
6. Classify `0` = found, `1` = not found, all other states = technical error.
7. Because `grep -q` can report match as soon as a line matches, add separate I/O error verification if full-file integrity is required.
8. Return JSON containing only `found` for valid results; never pass stderr/raw commands to clients.
9. Add unit tests for code classification and integration tests for option injection, signals, timeouts, missing files, and read permissions.
10. If catalogs are tenant-specific, verify tenant authorization **before** picking files/launching processes.

**Case study conclusion:** fixing command injection requires changing **how the process is launched**, while exit code validation ensures the API **does not confuse "not found" with "failed to run."** Both have distinct roles and both are required whenever a CLI remains in use.

## 25. Common Mistakes

### "We checked returncode so command injection isn't possible"

False. Shell injection occurs when data is interpreted **before** the process returns an exit code. Fix by never concatenating shell commands, using argv, and controlling options.

### "Every nonzero code is a server error"

False. Some tools define non-zero codes as business states, like no-match or differences found. Classify against each tool's contract.

### "Exit 0 means everything is definitely safe"

False. The process could have operated on an unauthorized object, emitted schema-invalid output, or caused unintended side effects. Enforce authorization and postconditions.

### "shell=False handles all argument injection"

False. The executable still parses argv as options, patterns, filenames, URLs, or subcommands. Control CLI grammar per context.

### "Just ignore stderr because it doesn't matter"

False. stderr can contain diagnostics needed for operations, yet must be handled safely. Conversely, do not treat non-empty stderr as automatic failure if the tool contract permits warnings.

### "Using check=True is enough"

`check=True` makes Python raise on nonzero; it does not map business statuses, automatically handle timeouts/spawn failures, or block injection.

### "Shell pipeline returning 0 means every step succeeded"

Not guaranteed. A shell may report only the final command's code; wrappers can also mask errors. Track individual steps and pipeline contracts.

### "Timeout means nothing happened"

False. The process may have written partial state or spawned children; design cleanup and reconciliation when tasks have side effects.

### "We can return stderr to users for debugging"

Do not. stderr can leak paths, secrets, arguments, or infrastructure details. Use public error codes and correlation IDs.

### "Running under a service account means user permissions are controlled"

False. A service account can be shared across multiple tenants; verify caller authorization for the resource before running.

## 26. Review and Implementation Checklist

- [ ] Evaluated whether a direct library API can replace the CLI.
- [ ] Executable is fixed/allowlisted; never accepts arbitrary programs from clients.
- [ ] No input concatenated into `sh -c`, `cmd.exe /c`, `powershell -Command`, or arbitrary shell strings.
- [ ] Uses argv lists and controls options/arguments per target tool syntax; uses `--`/`-e` where supported and appropriate.
- [ ] Inputs have validation for types, ranges, lengths, paths/IDs, and business permissions.
- [ ] Defined **exit-code contract for the exact executable and operation** (including version).
- [ ] Never treats all nonzero codes as "not found," nor all `0` codes as complete business success.
- [ ] Distinguishes spawn failures, timeouts, signals/kills, nonzero exits, invalid output, and partial side effects.
- [ ] Calls `wait`/`communicate`/`close` properly instead of concluding immediately upon process creation.
- [ ] Never masks errors with `|| true`, status-dropping wrappers, or uncontrolled pipelines.
- [ ] Bounds timeouts, output size, concurrency, CPU/memory, and process trees appropriately.
- [ ] Handles stdin/stdout/stderr to prevent blocking, deadlocks, memory exhaustion, or data leaks.
- [ ] Processes run under low-privilege OS accounts with server-controlled environment and working directory.
- [ ] Caller/tenant/object authorization is verified independently of exit codes.
- [ ] Critical artifacts, data, and side effects have postconditions/reconciliation.
- [ ] API never leaks raw stderr, command strings, secrets, file paths, or exceptions.
- [ ] Logs are structured, length-bounded, carry request IDs, and access-controlled; output-encoded when displayed.
- [ ] Unit tests cover `0`, no-match, error codes, spawn failures, signals, timeouts, and contradictory states.
- [ ] Integration tests run on the exact OS/tool version and privileges, testing shell/option-like inputs.
- [ ] Jobs/queues/stored configs do not create second-order command injection.
- [ ] Exit codes are never used as sole proof of authorization or end-to-end integrity.

## 27. Connections to Other Injection Classes

Exit code validation is a technique specific to **OS process management**, yet the principle of separating data/syntax and verifying outcomes appears across many sinks:

| Context | Injection Boundary | Core Mechanism | Outcome-Verification Equivalent |
|---|---|---|---|
| **OS command** | Shell syntax, CLI options | Avoid shell when unneeded; argv, allowlists | Exit/signal/timeout, output, and side effects |
| **SQL** | SQL query text and identifiers | Prepared statements, parameter binding | Row counts, transactions, data permissions |
| **NoSQL** | Filter/update/pipeline operators | Schema/DSL allowlist, server-built queries | Matching/modified counts, scope |
| **LDAP** | Filter/DN grammar | Filter arguments, DN builders | Search results, bind/auth flow |
| **XPath** | XPath/XQuery expressions | Variable binding, query templates | Node results, evaluator errors, XML permissions |
| **Template** | Compiled template source | Trusted templates, data variables | Output encoding, rendering policy |
| **XSS** | HTML/DOM/JavaScript parsers | Contextual encoding, text APIs | DOM produces no unintended behavior |
| **Prompt injection** | External content treated as instructions | Tool schemas, policies, server authorization | Validate tool actions and side effects |

Never use exit codes to replace parameterization in SQL/LDAP/XPath or output encoding in HTML. Every interpreter has distinct semantics; the common thread is **controlling input at the sink, restricting privileges, and verifying actual behavior**.

## 28. Summary

**Exit code validation** is reading and interpreting **process termination status** against the exact tool's contract to distinguish success, normal business outcomes like "not found," command failures, timeouts, and abnormal termination. It helps applications **avoid mistaking errors for valid results**, detect incomplete operations, and respond in a controlled manner.

In **OS command injection** prevention, it is a **complementary defense layer**, not a root fix. Primary defense is **never turning external data into shell syntax**, using structured executables/argv, and controlling options and OS privileges. After a command runs, still **validate exit codes, outputs, postconditions, and authorization** in context. A process returning `0` is only **a signal**, not a certificate that the entire operation was safe and authorized.
