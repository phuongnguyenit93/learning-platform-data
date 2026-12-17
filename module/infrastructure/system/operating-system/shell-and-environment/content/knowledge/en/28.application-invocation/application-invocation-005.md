# Capturing `stdout`, `stderr`, and Exit Codes

## 1. What Must an Application Collect When Invoking Another Program?

Suppose a service runs a configuration checker, a build system invokes a compiler, or a desktop application launches a data converter. The invoked program may **print results to `stdout`**, **write diagnostic messages to `stderr`**, and **return a termination status**. If the calling application only reads a line printed on screen, it can miss errors, hang on full buffers, misdecode text, or declare success before the child process has even finished.

Example of a child process's output:

```text
stdout: {"files":12,"invalid":0}
stderr: warning: using fallback cache
exit:   0
```

Another result:

```text
stdout: {"files":9}
stderr: error: could not read three files
exit:   4
```

In the second example, having JSON on `stdout` **does not prove** the task succeeded: the data may be a **partial result**. Conversely, having a `warning` line on `stderr` in the first example **does not automatically prove** failure. **The target program's exit-code contract** and business rules determine how to interpret the outcome.

This lesson belongs to the **Application Invocation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; writing scripts, controlling processes, configuring `PATH`, and distinguishing Bash from PowerShell for safe, testable automation. This lesson focuses on **the application calling external programs** (*parent/caller*), not merely interactive terminal use.

### 1.1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **`stdout`**, **`stderr`**, **`stdin`**, **exit status**, and **failure to launch a process**.
- Explain why `stdout` and `stderr` must be read **concurrently** when both are redirected to pipes.
- Design a return contract covering data, diagnostics, exit code, and timeout/cancellation status.
- Use appropriate spawn/process APIs instead of unnecessarily concatenating shell command strings.
- Capture output as **explicitly encoded text** or **raw bytes** for binary data.
- Know when to use `run`/`communicate` for bounded capture versus **streaming** with resource limits.
- Understand POSIX vs. Windows differences in argument passing, status codes, signals, and child cleanup.
- Write examples in Python, .NET, Node.js, and PowerShell; diagnose common bugs involving deadlocks, `stdin`/EOF, and timeouts.
- Test thoroughly across success, failure, large output, heavy `stderr`, spawn failures, and canceled processes.

### 1.2. Five Questions to Ask When Using an External Process

| Question | What Must Be Determined |
| --- | --- |
| **What runs?** | Executable path, version, arguments, and whether an intermediate shell is used |
| **Where does input come from?** | Environment, current working directory, files, and `stdin` |
| **Where does output go?** | `stdout`/`stderr` inherited, redirected to files, piped into memory, or streamed to a consumer |
| **When does it finish?** | Exit status, timeout, cancellation, child/grandchild cleanup, and resource handling |
| **Did it succeed?** | Contract-defined exit code, possible incomplete output, data parsing/validation |

There is no universal rule like "red text means error" or "empty `stderr` means success" across all CLIs. An executable can write progress to `stderr`, return a nonzero code for "not found", or return `0` while producing a file that violates the schema—always read the specific contract.

## 2. Parent–Child Process Model and the Three Standard Streams

When an application calls an external program, the OS normally creates a **child process** with **standard input (`stdin`)**, **standard output (`stdout`)**, and **standard error (`stderr`)**. Each process can inherit existing streams or have the parent attach them to pipes, files, or special devices.

```mermaid
flowchart LR
    A["Calling app / parent"] -->|"spawn + argv + cwd + env"| P["Child process"]
    A -->|"stdin: input data"| P
    P -->|"stdout: results"| O["stdout pipe → parent reads"]
    P -->|"stderr: diagnostics"| E["stderr pipe → parent reads"]
    P -->|"termination status"| W["wait / exit status"]
    O --> A
    E --> A
    W --> A
```

### 2.1. `stdout` Is a Byte Stream, Not Automatically a "JSON String"

At the OS level, `stdout` is a **byte channel**. The target application may:

- Write newline-delimited text.
- Write serialized JSON/CSV.
- Write binary content like images or compressed archives.
- Write partial records without trailing newlines.
- Write nothing at all.

The caller must know the **output protocol** defined by the executable. If the caller arbitrarily decodes using a default encoding, splits lines, and parses JSON, it can corrupt data even when the target program succeeded.

### 2.2. `stderr` Is a Diagnostic Channel, Not Exit Status

`stderr` is commonly used for warnings, errors, progress, or diagnostics, yet **the channel name does not define severity**. A CLI may print a progress notice to `stderr` with exit code `0`. Another program may print `ERROR` to `stdout` and still return `0`.

To know whether an error occurred, combine the **exit-code contract** with output validation. Keeping `stdout` separate from `stderr` is especially helpful when `stdout` carries machine-parsed data while `stderr` carries human-readable logs.

### 2.3. `stdin` Is the Remaining Channel Not to Forget

If the child process reads `stdin` waiting for data or **EOF**, the parent must:

- Write data in the expected format and encoding.
- **Close the write end** or signal EOF when done.
- Avoid keeping `stdin` open indefinitely so the child can finish.
- Avoid sending sensitive input over unprotected channels.

Reading output while neglecting `stdin` can also make a program "hang", even with no infinite loop.

### 2.4. Exit Status Is a Distinct Event from Output

Exit status does not appear inside `stdout`/`stderr` unless the program explicitly prints it as data. The parent normally must **wait/join** the process via an API to learn that it finished and read its status code.

Systems typically distinguish:

1. Could not create process because file is missing, permission denied, or path is invalid.
2. Process launched successfully yet **exited with a nonzero code**.
3. Process was terminated due to timeout, cancellation, or signal.
4. Process returned `0` yet **output fails schema validation**.

Do not collapse all four scenarios into a single error string if the application needs reliable retries or accurate root-cause reporting.

## 3. `stdout` and `stderr` Are Buffered: Why Can the Parent Get Stuck?

When redirected to pipes, data passes through **finite-capacity buffers** managed by the OS/runtime. Actual capacity and buffering behavior vary across OSes and are not always line-by-line.

### 3.1. Classic Circular Wait Causing Deadlock

A flawed approach:

```text
Parent:
    Start child, redirect stdout and stderr
    WaitForExit()
    Read stdout to end
    Read stderr to end

Child:
    Write lots of data to stderr
    stderr pipe fills → Write blocks
    Cannot exit

Parent waits for child exit; child waits for parent to read stderr → deadlock.
```

Even "read all of `stdout`, then read all of `stderr`, then wait" can deadlock: the child waits for the parent to read `stderr` while the parent waits for EOF on `stdout`.

### 3.2. Right Rule: Consume Both Streams Concurrently

**When redirecting both `stdout` and `stderr` into independent pipes, the parent must ensure both are consumed concurrently** while the process may still be running.

Common approaches:

- Use a **high-level API** that handles this for you (e.g. Python `subprocess.run()`/`Popen.communicate()`).
- Read `stdout` and `stderr` **asynchronously/in parallel** using two tasks/threads.
- Use an event loop or I/O multiplexer supported by the platform.
- Redirect one or both streams to suitable files/devices so pipes do not sit unread.

You do not necessarily have to spawn two manual threads in every language; what matters is that **the API used drains both sources concurrently**.

### 3.3. Order of Waiting and Reading: Never Wait Before Draining

When using low-level APIs like `Process.WaitForExit()` or `waitpid()`, do not think merely swapping two wait lines suffices. Design the **I/O model** first:

1. Start reading `stdout` and `stderr`.
2. Bound sizes and process output.
3. Ensure `stdin` is sent and closed per contract.
4. Wait for process exit and wait for output draining/copying to finish.

Never call `ReadToEnd()` on one stream while ignoring the other if the child can produce substantial output.

### 3.4. Child Buffers Differ from OS Pipe Buffers

Some runtimes switch **buffering mode** depending on whether `stdout` is a terminal or a pipe. A program might flush line-by-line interactively, yet buffer output in large blocks when invoked via an API.

**Do not assume a missing line means the child stopped working.** If a protocol needs real-time streaming, the target program must expose an unbuffered/flush mode or be modified to flush.

### 3.5. Merging Both Streams Avoids One Deadlock at the Cost of Information

Merging `stderr` into `stdout` (where the API allows) leaves only **one pipe** to read, yet you lose the ability to tell whether a byte came from `stdout` or `stderr` unless the target program tags its records.

Do not merge streams merely for convenience if the caller parses `stdout` as JSON/CSV. A single warning line from `stderr` can break the JSON parser. Choose based on **the data contract and observability needs**, not just to get a command running.

## 4. Can You Infer Chronological Order from `stdout` and `stderr`?

**There is no guaranteed strict total order** across two independent pipes. A child may write to `stdout` and then immediately to `stderr`, yet runtimes buffer differently; the OS and parent readers can receive chunks in a different order.

Example:

```text
Child logical events:
  event A → Write stdout
  event B → Write stderr

Parent observations:
  stderr chunk B arrived
  stdout chunk A arrived
```

That does not prove the child executed B before A. When reliable ordering is needed:

- Attach **timestamps and sequence numbers** at event creation in the target program.
- Or emit metadata-tagged logs/data onto **one defined channel**.
- Distinguish **event time**, **write time**, and **parent read time**.

### 4.1. Line-Based APIs Lose Chunk Details

When using `ReadLine()`, `data` events, or `for line in ...`, the system can coalesce multiple writes into one line or split on newlines. There is no guarantee that "one child `Write` = one parent reader event".

When parsing binary protocols or length-prefixed data, **never use arbitrary line parsers**. Process bytes and frames per the actual protocol rules.

### 4.2. Machine-Readable Log Design

For unified ordering:

```json
{"sequence":1,"stream":"info","event":"started"}
{"sequence":2,"stream":"warning","event":"cache_missing"}
{"sequence":3,"stream":"info","event":"completed"}
```

This is a **hypothetical structured log protocol**—the OS does not convert `stdout`/`stderr` to JSON automatically. When reconstructing order and severity matters, define schemas/sequences in the producer or logging collector.

## 5. Exit Codes: From OS Process to Business Contract

A process typically yields a status code upon termination. Many tools follow **0 = success**, **nonzero = non-success condition**. However, exact meanings of nonzero codes are tool-defined: e.g. "no matches", "differences found", "syntax error", or "I/O failure" may use distinct codes.

### 5.1. Do Not Redefine Exit Codes by Output Color

| Observation | Can You Conclude Immediately? |
| --- | --- |
| Non-empty `stdout` | Does not prove success |
| Non-empty `stderr` | Does not prove failure |
| No text at all | Does not prove success |
| Exit code `0` | Only proves the process reported success per **its own contract** |
| Nonzero exit code | Must check each code's convention to distinguish errors from business outcomes |
| API throws on spawn | **No child process ran** to yield a normal exit code |

A search tool might return code `1` for **no matches**, distinct from code `2` for **I/O error**. Treating every nonzero code as "system broken" produces wrong messages; ignoring every nonzero code lets missing data silently advance down a pipeline.

### 5.2. Difference Between Exit Code and Signal on POSIX

On POSIX systems, the OS distinguishes **normal process exit** from termination by a **signal**. Wait APIs may return a composite status structure requiring decoding (such as `WIFEXITED`, `WEXITSTATUS`, and `WIFSIGNALED` macros in C/POSIX).

In Bash, `$?` can display a shell-convention number when a child is signaled; many shells report values above 128 in that case, though exact representations and mappings are not a unified application error standard across all shells/APIs.

**Do not blindly label every status 137 as "the application intentionally returned exit code 137"** without checking whether it called `exit(137)` or died by signal and was mapped by a wrapper/shell.

### 5.3. Windows Has a Different Termination Model

On Windows, processes have exit codes per the Windows API model. Some programs use system status values while other executables define custom codes. There is no guarantee that large or negative codes observed through an API match POSIX meanings.

Never apply Unix `SIGTERM`, `SIGKILL`, or `128 + signal` formulas to every Windows case; Windows has termination APIs, console control events, and process-type-specific behaviors.

### 5.4. Spawn Errors and Exit Codes Are Two Separate Categories

Suppose an app tries to run `/opt/tools/report-tool` when the file does not exist:

```text
kind: spawn_error
reason: executable_not_found
exit_code: absent
stdout: absent
stderr: absent
```

This is an **application-defined model**, not JSON returned by the OS. Avoid turning every spawn error into exit code 127, because 127 can be a **shell** convention when the shell ran yet could not find the inner command. Direct executable calls via an API can fail **before any child exists**.

### 5.5. Separate Statuses for Timeouts and Cancellation

When a deadline expires:

```text
kind: timeout
elapsed: > configured limit
exit_code: may be unavailable at detection time
partial_stdout: possible
partial_stderr: possible
```

The parent may decide to cancel/kill and wait for the child. The post-kill process status may yield a number, yet at the business level the caller must remember **the reason it stopped was timeout**, rather than confusing it with a self-reported application error.

Similarly, if a user clicks Cancel, represent `cancelled` distinctly so it is not reported as an unexpected "tool failed" error.

## 6. Direct Executable Invocation vs. Through a Shell

**Direct executable invocation** means the parent passes the program path and arguments via a process API without asking a shell to interpret `|`, `&&`, `>`, or syntax variables. **Shell invocation** means the parent starts a shell such as `/bin/sh -c`, `cmd.exe /c`, or `pwsh -Command`, and the shell parses the command string.

### 6.1. Passing Arguments as a List

Conceptual example:

```text
Executable: /usr/bin/convert-tool
Arguments:  ["--input", "/data/A & B.csv", "--format", "json"]
```

When the API supports an argument list, a path containing spaces/`&` is passed as **an argument value** without turning into a shell script fragment.

**Note:** on Windows, the underlying process creation API represents arguments as a command-line string which the target application parses per its own rules. A runtime's argument-list API quotes appropriately for common executables, yet **cannot guarantee every native program with a custom parser follows the same rules**.

### 6.2. When a Shell Is Used, Data Can Become Syntax

Unix example:

```text
sh -c 'convert-tool --input "/data/A & B.csv" --format json'
```

This is a **shell command string**. If the application concatenates untrusted text into it, quotes, semicolons, ampersands, redirects, or command substitutions can alter the command. Use `shell=True`/`cmd /c` only when **shell features are genuinely required** and the command is constructed safely for that specific shell.

### 6.3. Why `> output.log` Has No Effect as an Argument

When invoking an executable directly with arguments:

```text
["--input", "data.csv", ">", "output.log"]
```

the API does not ask a shell to process `>` redirection. The target program may receive `>` and `output.log` as ordinary parameters. To write `stdout` to a file, **configure redirection on the process API** instead of stuffing `>` into the argument list.

### 6.4. `PATH` and Working Directory Are Other Inputs

If the executable is not an absolute path, how the runtime/OS locates it depends on `PATH` and platform. The child's working directory alters how relative files and project configs are resolved.

For deterministic CI runs:

- Pick a trusted executable/path, ideally version-pinned.
- Set an explicit working directory.
- Pass arguments as a list.
- Specify or constrain only the needed environment.
- Never rely on developer shell profiles or aliases unless contracted.

### 6.5. Scripts and Executables on Windows

`.exe` files are executables normally launched directly by process APIs. `.bat`/`.cmd` files are **batch scripts interpreted by CMD**; some Windows APIs/runtimes automatically invoke the command processor when asked to run a batch file. Batch quoting rules differ from C-style `argv` executables.

Therefore, **never treat `shell=False` as proof that an arbitrary batch file avoids CMD parsing**. When untrusted data must enter a batch script, examine how the runtime/Windows executes it and design safe parameter passing for that target.

### 6.6. Need a Shell to Pipeline Multiple Commands?

Sometimes `A | B` is genuinely required. Instead of concatenating a long shell string, the application can **spawn A and B separately, connect A's `stdout` to B's `stdin`** via process APIs.

This allows you to:

- Collect **exit codes of both A and B**.
- Separate each process's `stderr`.
- Enforce timeouts/cancellation on both.
- Reduce shell injection risk since arguments are passed directly.

In exchange, the application must manage backpressure, timely pipe closure, and multi-process cleanup. Building pipelines via APIs is not always simpler than a shell, yet it yields clearer contracts for sensitive workloads.

## 7. Text or Bytes: Encoding and Limits of Line-Based Reading

OS `stdout`/`stderr` are byte streams. When invoking a text-based executable, the parent must agree on **encoding** and invalid-byte handling.

### 7.1. UTF-8 Is a Good Choice When the Protocol Is Controlled

If the target tool commits to UTF-8:

```text
stdout bytes -> UTF-8 decoder -> JSON parser -> typed object
```

Do not pick the machine's default encoding simply because a terminal renders Vietnamese properly. When output flows through pipes, native tools, Windows consoles, or PowerShell runtimes can behave differently from direct terminal display.

### 7.2. When Encoding Is Undocumented

No heuristic guesses the right encoding for arbitrary byte sequences. You can:

- Ask the producer to emit a specific format via supported flags/settings.
- Read raw bytes and choose a decoder matching the tool/version contract.
- If permitted, use `errors="replace"` for **diagnostic logging**, while keeping raw bytes for verification.
- Reject business data if bytes fail the contracted encoding.

Never use `errors='replace'` for identifiers or digital signatures where replacing bytes alters meaning.

### 7.3. Newlines Do Not Automatically Mark Record Boundaries

A program might emit multiple JSON objects across lines (*JSON Lines*), one pretty-printed multi-line JSON object, or CSV containing embedded newlines inside quoted fields. `ReadLine()` cannot parse every format safely.

Use line-based streaming only when the producer specifies that **each line is an independent record** or message.

### 7.4. Binary Output Must Preserve Raw Bytes

If `stdout` contains images, archives, encrypted payloads, or protobufs, **never decode to a string and re-encode**. Use byte streams and binary APIs. An added newline, BOM, or replacement character can corrupt the entire file.

When saving binary output, consider redirecting/copying the stream directly to an authorized file instead of buffering everything in RAM.

### 7.5. `stderr` and `stdout` Can Use Different Encodings

Some Windows native tools use different APIs/encodings for console output vs. redirected output; tool diagnostics may not share the same encoding as machine-readable `stdout`. Do not assume "both streams are UTF-8" unless documented or verified.

If logging both, tag **stream name, encoding assumption, and decode status** in metadata instead of obscuring provenance.

## 8. Python: Capturing All Three Outcomes with `subprocess.run()`

In Python, `subprocess.run()` is the high-level API suited for **finite-duration processes with moderate expected output**. It runs an executable from an argument list, waits for exit, captures `stdout`/`stderr`, and returns a `CompletedProcess`.

### 8.1. Self-Contained Example Calling a Child Python Process

```python
import subprocess
import sys

child_program = (
    "import sys; "
    "print('RESULT=42'); "
    "print('NOTICE: optional cache unavailable', file=sys.stderr); "
    "sys.exit(0)"
)

completed = subprocess.run(
    [sys.executable, "-c", child_program],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    errors="strict",
    timeout=5,
    check=False,
)

print("Exit:", completed.returncode)
print("Stdout:", repr(completed.stdout))
print("Stderr:", repr(completed.stderr))
```

In an appropriate Python 3 environment, expected output:

```text
Exit: 0
Stdout: 'RESULT=42\n'
Stderr: 'NOTICE: optional cache unavailable\n'
```

Breakdown:

- `[sys.executable, "-c", child_program]` is an **argument list**, not a shell command string.
- `sys.executable` selects the exact Python interpreter running the parent, avoiding dependence on `python`/`python3` on `PATH`.
- `stdin=subprocess.DEVNULL` gives the child EOF immediately if it tries to read `stdin`, preventing interactive hangs.
- Separate `PIPE`s keep **`stdout` and `stderr` distinct**.
- `text=True, encoding="utf-8"` decodes bytes to `str`; because the child prints ASCII here, the example does not depend on console locale.
- `timeout=5` caps wait/communication per API; initial OS process creation may not interrupt instantaneously on every platform.
- `check=False` does not raise automatically on nonzero exits; the caller inspects `returncode`.

Note: this example spawns **a real Python child process** when executed; it writes no files, accesses no network, and uses no unverified executables.

### 8.2. Nonzero Exit Can Still Accompany `stdout`

Try changing `sys.exit(0)` in the child program to `sys.exit(7)`. The caller still receives:

```text
returncode = 7
stdout = "RESULT=42\n"
stderr = "NOTICE: ...\n"
```

Never parse `RESULT=42` as success when the task contract requires **exit code 0**. If the program supports partial results, tag them `partial` with an explicit handling policy.

### 8.3. `check=True` vs. Manual Exit-Code Checks

```python
import subprocess
import sys

try:
    result = subprocess.run(
        [sys.executable, "-c", "import sys; sys.exit(3)"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=5,
    )
except subprocess.CalledProcessError as exc:
    print("Child exited with:", exc.returncode)
    print("Captured stdout:", repr(exc.stdout))
    print("Captured stderr:", repr(exc.stderr))
```

- `CalledProcessError` means **the child ran and reported a failure status** under `check=True`.

- It is not synonymous with **failing to spawn**.

- `check=True` fits when the contract treats **every nonzero code** as an error. If a nonzero code is a valid business outcome, use `check=False` and handle codes explicitly.

### 8.4. Distinguishing Spawn Failures

```python
import subprocess

try:
    subprocess.run(
        ["/path/to/an/executable/that-does-not-exist"],
        check=False,
        timeout=5,
    )
except OSError as exc:
    print("Could not start the process:", type(exc).__name__)
```

On Windows, the POSIX path in this snippet is not a valid Windows executable path, yet the concept of **handling process-creation errors** still applies. In production code, distinguish `FileNotFoundError`, `PermissionError`, and other `OSError` subclasses per platform.

Never synthesize `returncode=127` for this case and pretend it came from the target executable.

### 8.5. Timeouts in `run()`

```python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        capture_output=True,
        timeout=0.5,
        check=False,
    )
except subprocess.TimeoutExpired:
    print("Timed out; result is not a successful child exit")
```

Python `subprocess.run()` kills and waits on the direct child upon timeout during communication. However, if the child spawned **grandchild processes**, do not assume the entire tree is cleaned up on every OS. Also, partial output captured before timeout may exist; never treat it as complete.

## 9. Python: `Popen.communicate()`, Streaming, and Large Output

When finer-grained process control is needed, `subprocess.Popen` exposes the process object. Yet using `Popen` **does not automatically prevent deadlocks** if you read two pipes in the wrong order.

### 9.1. `communicate()`: Feeding `stdin` and Draining Concurrently

```python
import subprocess
import sys

program = (
    "import sys; "
    "payload = sys.stdin.buffer.read(); "
    "print('BYTES_READ=', len(payload)); "
    "print('processed', file=sys.stderr)"
)

with subprocess.Popen(
    [sys.executable, "-c", program],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
) as child:
    stdout_text, stderr_text = child.communicate(
        input="Xin chào",
        timeout=5,
    )
    status = child.returncode

print("code:", status)
print("stdout:", stdout_text.strip())
print("stderr:", stderr_text.strip())
```

Here, `communicate(input=...)` writes `stdin` and closes it on time while capturing `stdout` and `stderr`. It works well when **output is expected to fit comfortably in RAM**.

### 9.2. `communicate()` Is Not an Infinite Streaming Solution

Depending on implementation, output is buffered in memory until `communicate()` returns. If a child prints gigabytes, `communicate()` alone can cause **memory pressure** or OOM. Choose one of these strategies:

- Redirect one or both streams **directly to files** if you only need to store output.
- Read both streams **concurrently** and push chunks into a sink with backpressure.
- Cap bytes/log lines retained in memory while **continuing to drain excess bytes** or actively stopping the child.
- Design a record-streaming protocol and define slow-consumer handling.

### 9.3. Large Output: Let the OS Write Two Files Instead of Piping into RAM

The example below writes only inside a **temporary directory** to files created by the code itself:

```python
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="process-demo-") as tmp:
    out_path = Path(tmp) / "stdout.bin"
    err_path = Path(tmp) / "stderr.bin"

    with out_path.open("wb") as out, err_path.open("wb") as err:
        completed = subprocess.run(
            [sys.executable, "-c",
             "import sys; sys.stdout.write('data\\n'); "
             "sys.stderr.write('notice\\n')"],
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            check=False,
            timeout=5,
        )

    print("exit:", completed.returncode)
    print("stdout bytes:", out_path.stat().st_size)
    print("stderr bytes:", err_path.stat().st_size)
```

Here, `stdout` and `stderr` are attached by the OS to two **file handles**; Python does not buffer the entire contents in memory to return them. Leaving `TemporaryDirectory` cleans up the demo files via library mechanics unless external processes hold them open.

**Do not use file redirection to bypass all resource limits:** a child can keep writing endlessly and **fill the disk**. For untrusted output, enforce quotas/max size and cancellation/cleanup policies.

### 9.4. Streaming in Python Requires Two Consumers

Pseudocode:

```text
proc = Popen(..., stdout=PIPE, stderr=PIPE)
start_reader_task(proc.stdout, sink_stdout)
start_reader_task(proc.stderr, sink_stderr)
close_or_feed_stdin()
status = wait_or_timeout(proc)
await_both_reader_tasks()
```

If using threads, handle exceptions inside each reader and ensure neither blocks forever on a full queue/sink while the parent waits. If using `asyncio.create_subprocess_exec`, use `communicate()` or tasks consuming streams concurrently with resource limits.

### 9.5. Never Call `wait()` Before Reading Two `PIPE`s

A notorious anti-pattern:

```python
# DO NOT RUN WITH CHILDREN WRITING LARGE OUTPUT:
# child = subprocess.Popen(..., stdout=PIPE, stderr=PIPE)
# child.wait()
# out = child.stdout.read()
# err = child.stderr.read()
```

Once a pipe fills, the child cannot proceed to exit. `wait()` waits for a condition the parent itself prevents. Use `communicate()` or parallel readers.

### 9.6. `Popen.communicate()` Timeouts Require Cleanup

Unlike `subprocess.run()`, when calling `Popen.communicate(timeout=...)` directly, if a timeout occurs you must **cancel/kill and finish waiting on the process**:

```python
import subprocess
import sys

with subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(60)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
) as child:
    try:
        out, err = child.communicate(timeout=0.2)
    except subprocess.TimeoutExpired:
        child.kill()
        out, err = child.communicate()
        print("timed out")
```

Calling `communicate()` again after `kill()` avoids losing already-read partial output per Python's recommended pattern. That is why you should not replace `communicate()` with unsynchronized `read()` and `wait()` calls.

If the process spawned children/grandchildren of its own, `kill()` on the **direct process** does not guarantee cleaning up all descendants on every OS.

## 10. .NET: `ProcessStartInfo` and Asynchronous Two-Pipe Reading

In .NET, `System.Diagnostics.Process` lets you launch processes with executable, argument list, working directory, environment, and redirection options. A .NET application invoking external tools must explicitly decide **`UseShellExecute`**, **`RedirectStandardOutput`**, and **`RedirectStandardError`**.

### 10.1. C# Example with Modern .NET

The snippet below illustrates C# for .NET 6+ (or a runtime supporting `WaitForExitAsync`). It requires `dotnet` to be installed and locatable on the machine; do not assume it exists in every environment.

```csharp
using System;
using System.Diagnostics;
using System.Text;
using System.Threading.Tasks;

public static class Program
{
    public static async Task<int> Main()
    {
        var start = new ProcessStartInfo
        {
            FileName = "dotnet",
            UseShellExecute = false,
            RedirectStandardInput = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
            CreateNoWindow = true
        };
        start.ArgumentList.Add("--version");

        using var process = new Process { StartInfo = start };
        if (!process.Start())
            throw new InvalidOperationException("Process did not start.");

        // Start BOTH readers before waiting for exit.
        Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
        Task<string> stderrTask = process.StandardError.ReadToEndAsync();

        await process.WaitForExitAsync();
        string stdout = await stdoutTask;
        string stderr = await stderrTask;

        Console.WriteLine($"Exit code: {process.ExitCode}");
        Console.WriteLine($"Stdout: {stdout.TrimEnd()}");
        Console.Error.WriteLine($"Stderr: {stderr.TrimEnd()}");
        return process.ExitCode;
    }
}
```

Breakdown:

1. `UseShellExecute=false` is required to redirect standard streams in .NET.
2. `ArgumentList.Add("--version")` passes one argument without concatenating a shell string.
3. `StandardOutputEncoding`/`StandardErrorEncoding` selects the .NET-side decoder; it **does not force the executable** to emit UTF-8.
4. **Both reader tasks start before `WaitForExitAsync()`**, preventing waiting while an undrained pipe stalls the process.
5. `ExitCode` is valid only once the process exits; exit codes must be interpreted per the target program's contract.

In real programs, `Start()` can throw if the executable is missing or permission is denied. Catch/record **spawn errors** separately from `ExitCode != 0`.

### 10.2. Memory Bounds of Two `ReadToEndAsync()` Calls

The example holds both outputs in `string`s, suitable for tiny output like `dotnet --version`. For compilers or chatty tools, two strings can consume huge memory.

Switch to concurrent chunked reading, direct file copying, or line events with **byte caps**. If output is unneeded, redirect to a sink/file rather than reading everything into memory.

### 10.3. Timeouts in .NET Are More Than Canceling `WaitForExitAsync()`

Conceptual handling pattern:

```csharp
using var timeout = new CancellationTokenSource(
    TimeSpan.FromSeconds(10)
);

try
{
    await process.WaitForExitAsync(timeout.Token);
}
catch (OperationCanceledException)
    when (timeout.IsCancellationRequested)
{
    if (!process.HasExited)
    {
        try { process.Kill(entireProcessTree: true); }
        catch (InvalidOperationException)
        {
            // Process may have exited during the race.
        }
    }

    await process.WaitForExitAsync();
    // Also finish/observe both stream reader tasks.
    throw new TimeoutException("Child process exceeded its deadline.");
}
```

This is an **illustrative code fragment** placed after starting the process and both readers; it requires `System.Threading` and `System.Threading.Tasks`. **Canceling the wait does not automatically kill the process**: the parent must decide how to stop it, wait for cleanup, and observe reader task errors.

`Kill(entireProcessTree: true)` exists on modern .NET runtimes yet does not guarantee every detached descendant is reaped in all scenarios/platforms; nor does killing cause the child to flush all output or finish transactions.

### 10.4. Event-Based Output Has Line-Framing Limits

.NET also offers `BeginOutputReadLine()` and `BeginErrorReadLine()` paired with `OutputDataReceived`/`ErrorDataReceived` events. This is line-oriented asynchronous reading, not a binary-frame preservation mechanism.

When using events, ensure:

- Both streams are subscribed and started.
- Callbacks do not throw unhandled exceptions.
- Callbacks do not block too long and stall the output pipeline.
- Parent awaits events/process lifecycle properly without losing trailing output.

If output is an image/ZIP/protobuf, use **binary stream APIs**, not line events.

### 10.5. `WorkingDirectory` and `Environment`

```csharp
var start = new ProcessStartInfo
{
    FileName = "/opt/tools/report-tool",
    UseShellExecute = false,
    WorkingDirectory = "/work/project",
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
start.ArgumentList.Add("--check");
start.Environment["REPORT_MODE"] = "ci";
```

This shows illustrative Unix paths; on Windows choose valid Windows paths. `start.Environment` configures variables for **the child process created from that configuration**, without altering the system environment.

Beyond `PATH` and variables, working directory can cause the target program to read **a different config file**. Differences across machines do not stem solely from `stderr` or exit codes, but also from launch context.

## 11. Node.js: `spawn()` and `data`, `error`, `close` Events

In Node.js, `child_process.spawn()` starts a process and exposes streams so the application can read `stdout`/`stderr` via events. It suits streaming workloads when paired with proper backpressure and memory limits.

### 11.1. Example Running a Small Node Child Process

```javascript
const { spawn } = require('node:child_process');

const childCode = [
  "process.stdout.write('RESULT=42\\n');",
  "process.stderr.write('NOTICE: demo\\n');",
  "process.exitCode = 0;"
].join(' ');

const child = spawn(process.execPath, ['-e', childCode], {
  shell: false,
  windowsHide: true,
  stdio: ['ignore', 'pipe', 'pipe']
});

const stdoutChunks = [];
const stderrChunks = [];
let launchError = null;

child.stdout.on('data', chunk => stdoutChunks.push(chunk));
child.stderr.on('data', chunk => stderrChunks.push(chunk));
child.on('error', err => { launchError = err; });

child.on('close', (code, signal) => {
  if (launchError) {
    console.error('Spawn error:', launchError.message);
    return;
  }

  const stdout = Buffer.concat(stdoutChunks).toString('utf8');
  const stderr = Buffer.concat(stderrChunks).toString('utf8');
  console.log('Exit:', code, 'Signal:', signal);
  console.log('Stdout:', JSON.stringify(stdout));
  console.log('Stderr:', JSON.stringify(stderr));
});
```

Key takeaways:

- `process.execPath` selects the Node executable running the parent.
- `stdio: ['ignore', 'pipe', 'pipe']` sets `stdin` to immediate EOF and `stdout`/`stderr` to two streams.
- In the demo child, `process.exitCode = 0` lets Node finish pending writes; calling `process.exit(0)` immediately after asynchronous stream writes can truncate output.
- `data` events deliver **Buffer chunks**, not one line per chunk.
- `error` can represent failure to start the process or process-level errors.
- `close` fires once the process exits and associated stdio streams close; `code` may be `null` if terminated abnormally, with `signal` indicating the signal when applicable.

Never declare success upon receiving the first chunk. Wait for the process to finish and validate results per contract.

### 11.2. Collecting Chunk Arrays Can Still OOM

The code above uses `Buffer.concat()`, **holding all `stdout`/`stderr` in RAM**. For large output:

- Pipe to a file stream handling `error` and backpressure.
- Read/forward chunks to a bounded consumer.
- Stop the process when output exceeds a defined quota.
- Ensure all streams are consumed even when you only care about `stdout`.

Do not just swap `stdoutChunks` for continuous string concatenation; that still grows memory unboundedly.

### 11.3. `exec()` and `execFile()` vs. `spawn()`

Node.js APIs:

| API | Common Characteristics |
| --- | --- |
| `spawn()` | Returns streams; suits streaming and self-managed output caps |
| `exec()` | Runs a shell command string, buffers `stdout`/`stderr` in memory, has `maxBuffer` |
| `execFile()` | Runs an executable with args, no shell by default where supported, captures output via callback/promise |
| `fork()` | Runs a Node module/process with dedicated IPC channel, not a general shell CLI |

Never use `exec("tool " + userInput)` with untrusted data. When simply invoking an executable with arguments, `spawn()`/`execFile()` help reduce shell injection risk. Choosing between them also depends on output size and lifecycle requirements.

### 11.4. `maxBuffer` Does Not Replace an Output Strategy

With `exec()`/`execFile()`, exceeding `maxBuffer` can terminate the child and yield only partial output per API. A finite limit helps prevent unbounded memory growth, yet exceeding it must be treated as **an error/truncated state**, not complete output.

### 11.5. Handling Timeouts and Cancellation in Node.js

Node supports cancellation options/mechanisms depending on API and version. When canceling, check:

- Was the child process actually created yet?
- Have `close` fired and all output been read?
- Does `kill()` sending a signal/termination request **actually make the child exit**?
- If the tool spawns children/grandchildren, is process-group/job-object management needed?
- Should partial output be flagged?

Never treat a successful `child.kill()` API call as proof that the whole process tree exited and output files are complete.

## 12. PowerShell Calling Native Processes: Direct vs. `Start-Process`

PowerShell has two distinct operational layers: **calling native commands inside the PowerShell pipeline** and **creating processes with `Start-Process`**. How output, status, and data types behave can differ.

### 12.1. Calling Native Directly with `&`

On Windows, `whoami.exe` exists:

```powershell
& whoami.exe
$code = $LASTEXITCODE
"Exit code: $code"
```

- `&` is PowerShell's call operator.
- `$LASTEXITCODE` normally holds the exit code of the **most recently run native process**.
- Save the code immediately after the call you are checking so you do not accidentally read a leftover code from another native tool.
- If the executable cannot be found, PowerShell may report a resolution/spawn error; `$LASTEXITCODE` is not guaranteed to hold a fresh valid code for that failed call.

If `whoami.exe` does not exist on non-Windows systems, choose another trusted executable with a known contract.

### 12.2. Writing `stdout` and `stderr` to Two Files with `Start-Process`

```powershell
# Windows example: creates files in a fresh temp directory.
$directory = Join-Path ([IO.Path]::GetTempPath()) (
    'process-demo-' + [guid]::NewGuid().ToString('N')
)
[IO.Directory]::CreateDirectory($directory) | Out-Null

$stdoutFile = Join-Path $directory 'stdout.log'
$stderrFile = Join-Path $directory 'stderr.log'

$startArgs = @{
    FilePath               = 'whoami.exe'
    PassThru               = $true
    Wait                   = $true
    NoNewWindow            = $true
    RedirectStandardOutput = $stdoutFile
    RedirectStandardError  = $stderrFile
}
$process = Start-Process @startArgs

"Exit code: $($process.ExitCode)"
"Stdout file: $stdoutFile"
"Stderr file: $stderrFile"
```

This snippet **creates new files on disk**; run only in permitted environments and delete the demo files after inspecting them. It avoids mixing output via `*>` or `2>&1`.

`Start-Process` takes file paths for the two streams; it does not return **two strings in memory**. If reading files back via `Get-Content`, verify the encoding written by the executable and stored in the redirected files.

`-PassThru` returns the `Process` object, and `-Wait` waits for completion per cmdlet/runtime semantics. Afterward, `ExitCode` reports the target process's status.

This is a Windows example with `whoami.exe`. To invoke native programs on Linux/macOS from PowerShell, pick an available executable and verify which `Start-Process` options the platform/version supports.

### 12.3. `2>&1` in PowerShell Is Not Just "Two Strings"

```powershell
$items = & {
    Write-Output ([pscustomobject]@{ Id = 42 })
    Write-Error 'Demo failure'
} 2>&1
```

When `2>&1` merges the Error stream of **PowerShell cmdlets/functions** into the Success stream, the pipeline can receive both **ErrorRecord** objects and data objects. Passing `$items` straight to `ConvertTo-Json` assuming every element has `Id` can break the schema.

For **native executable `stderr`**, PowerShell's behavior when redirecting/merging varies across versions, especially between Windows PowerShell 5.1 and PowerShell 7 releases. Do not assume native `stderr` in every version becomes an `ErrorRecord` identical to `Write-Error`.

### 12.4. `$?` and `$LASTEXITCODE` Are Not Interchangeable

`$?` reflects the success state of **the most recent PowerShell call** per PowerShell semantics; `$LASTEXITCODE` reflects native/script exit codes where supported. A successful cmdlet **does not necessarily update** `$LASTEXITCODE`.

Do not write:

```powershell
& whoami.exe
Write-Output 'Finished'
$code = $LASTEXITCODE
```

and assume `$code` was captured cleanly at the call site. In real code, read `$LASTEXITCODE` **immediately after the native call**, before other commands, and handle the returned code explicitly.

### 12.5. Watch Encoding and Binary Native `stdout`

Redirecting/capturing native `stdout` in PowerShell has evolved across versions: PowerShell 7.4+ supports byte preservation in **certain direct native `stdout` file-redirection cases**, yet you cannot assume every `2>&1` or cmdlet pipeline is binary-safe.

When exact bytes must be preserved, use byte-stream APIs or redirection paths tested on your exact version. Never read images/ZIPs through `Get-Content` as text and write them back expecting unaltered bytes.



## 13. Bash/POSIX Shell: Redirection and Propagating Exit Codes

### 13.1. Separating `stdout`/`stderr` in a Bash Wrapper

Test example requiring `bash`, `mktemp`, `wc`, and Python 3:

```bash
#!/usr/bin/env bash
set -u

stdout_file="$(mktemp)"
stderr_file="$(mktemp)"
trap 'rm -f -- "$stdout_file" "$stderr_file"' EXIT

if python3 -c 'import sys; print("DATA"); print("NOTICE", file=sys.stderr)' \
    >"$stdout_file" 2>"$stderr_file"; then
    status=0
else
    status=$?
fi

printf 'exit=%s\n' "$status"
printf 'stdout bytes=%s\n' "$(wc -c <"$stdout_file")"
printf 'stderr bytes=%s\n' "$(wc -c <"$stderr_file")"
```

`>` redirects `stdout` to the first file; `2>` redirects `stderr` to the second file. `$?` is captured immediately inside the `else` branch after a failing command. Subsequent `printf` and `wc` calls must not overwrite the original status needed for reporting.

The two files are created by `mktemp` in the environment's temp location. `trap ... EXIT` removes them when the shell exits through the EXIT handler; it **is not guaranteed** to run if the process is forcefully killed or the machine crashes. Enforce quotas and stale-file cleanup for large outputs.

### 13.2. Passing a Command's Status Out of a Wrapper to the Caller

```bash
#!/usr/bin/env bash

my_native_tool --check
status=$?

printf 'tool status=%s\n' "$status" >&2
exit "$status"
```

This is a **syntax pattern**; run only when `my_native_tool` actually exists and is trusted. The wrapper logs status to `stderr` and exits with the original code for the calling app. Replacing the last line with `exit 0` hides tool failures from the caller unless the wrapper intentionally defines a different status contract and handled errors internally.

### 13.3. Pipelines Do Not Automatically Report Every Process's Status

```bash
some_tool | tee output.log
status=$?
```

In default Bash, `$?` is normally the code of **the last command in the pipeline**, not necessarily `some_tool`. In Bash, `set -o pipefail` or `PIPESTATUS` can inspect statuses of multiple stages:

```bash
some_tool | tee output.log
statuses=("${PIPESTATUS[@]}")
printf 'tool=%s tee=%s\n' "${statuses[0]}" "${statuses[1]}"
```

This is illustrative code; replace `some_tool` with a real program. The `PIPESTATUS` array is a Bash feature, **not standard POSIX `sh`**. Capture it immediately after the pipeline because the next command overwrites it.

If the caller in a programming language can spawn two processes directly, wiring pipes via process APIs and recording **each process's exit code** is usually more verifiable than relying on multi-stage shell pipeline statuses.

### 13.4. Redirection Order Matters

In standard POSIX shells:

```bash
some_tool >"both.log" 2>&1
```

normally sends both `stdout` and `stderr` to `both.log`. Conversely:

```bash
some_tool 2>&1 >"stdout.log"
```

sends `stdout` to the file while `stderr` continues pointing to wherever `stdout` pointed earlier: `2>&1` copied `stdout`'s **current destination** before `stdout` was redirected to the file.

Never swap the two forms casually. If you want to **pass the literal character `>` as data** to an application, use an argument API or proper shell quoting rather than redirect operators.

### 13.5. Paths with Spaces Must Stay One Argument

```bash
input_file='/data/My Reports/input.csv'
my_native_tool --input "$input_file"
```

In Bash, quoting `"$input_file"` keeps the path as one parameter despite spaces. In Python/Node/.NET process APIs, passing an argument list avoids building risky quoted shell command strings altogether. **Never split a command line into arguments by whitespace.**

## 14. Capturing Large Output: Bounds, File Storage, and Streaming

Collecting all `stdout`/`stderr` in memory is convenient for small outputs, yet **the data path** must be designed upfront. A command printing unbounded logs can exhaust memory, fill the disk, or starve the application from serving other requests.

### 14.1. Three Common Strategies

| Strategy | When Appropriate | Risks to Handle |
| --- | --- | --- |
| **Capture in memory** | Small, bounded output needing post-exit parsing | OOM, buffer limits, text decoding |
| **Redirect to file** | Potentially large output, needs artifact storage or staged reading | Disk full, file permissions, cleanup, partial data |
| **Stream chunks/records** | Needs progress feedback or near-real-time filtering/logging | Backpressure, syncing two streams, parsers, and sink errors |

No single option is always best. An application might read small `stdout` JSON into memory while redirecting large `stderr` to a file, or vice versa.

### 14.2. Cap Memory While Continuing to Drain

A common mistake is stopping reads after 1 MiB while still waiting for the process to exit. The child may keep writing to that pipe; once full, the child blocks and the parent **deadlocks**.

Two acceptable policies:

1. **Truncate and drain:** keep only the first 1 MiB in memory, keep reading and discarding the rest, and record `truncated=true`.
2. **Fail fast:** when exceeding the quota, actively stop the child, close/collect streams, wait for cleanup, and return `output_limit_exceeded`.

Never silently return truncated `stdout` marked `complete=true`. If `stdout` is JSON, dropping even one byte renders it unparseable.

### 14.3. Backpressure Is a Protection Mechanism, Not a Random Bug

When a consumer is slower than the producer, a pipe or writable stream may temporarily stop accepting bytes. In Node.js, Python `asyncio`, or .NET streams, await readiness signals per the API instead of pushing unbounded data into memory queues.

Never run heavy CPU work or unbounded network calls synchronously inside a `data` handler on the drain path without bounded queues, backpressure, and cancellation.

### 14.4. Output Files Are Incomplete While the Process Runs

Seeing `report.json` exist on disk does not prove the tool finished writing it. The parent must wait for the process to exit, ensure streams closed/flushed, and **validate the artifact** before publishing.

For critical artifacts, write to an appropriately permissioned **temporary file**, validate/close it, and rename it using atomic mechanisms supported by the target filesystem. Whether `rename` is atomic depends on OS, filesystem, volume, and app usage; never assume every copy/move is atomic.

### 14.5. Cap `stdout` and `stderr` Independently

`stdout` holds data, whereas `stderr` can emit **millions of log lines** on failure. Never cap only `stdout` and leave `stderr` unbounded. Enforce independent quotas so you know which channel overflowed.

Example result model:

```json
{
  "exit_code": 0,
  "stdout_truncated": false,
  "stderr_truncated": true,
  "stdout_bytes_captured": 256,
  "stderr_bytes_captured": 1048576
}
```

This shows **caller-constructed metadata**, not an OS-returned structure. When `stderr` is truncated yet the child returns `0`, users still need to know diagnostic logs were incomplete.

### 14.6. Do Not Retain Secrets Indefinitely

`stdout`/`stderr` can contain tokens, user paths, queries, or sensitive business data. Capture pipelines must define **retention, masking, file permissions, log caps, and deletion**. Never dump raw `stderr` into public logs just because it is labeled "technical errors".
## 15. `stdin` and EOF: The Write Side Can Also Hang a Process

When an application sends data to a child's `stdin`, it becomes a **producer** on another pipe. If the child stops reading, the `stdin` pipe can fill up and block the parent's write. Simultaneously, the child may wait for the parent to read `stdout`/`stderr`. Therefore, avoid **writing all of `stdin` synchronously before reading `stdout`/`stderr`** if the child can produce output before consuming all input.

### 15.1. Python `run(input=...)` Example

```python
import subprocess
import sys

program = (
    "import sys; "
    "data = sys.stdin.buffer.read(); "
    "sys.stdout.write(str(len(data)) + '\\n')"
)

completed = subprocess.run(
    [sys.executable, "-c", program],
    input=b"\x00\x01\x02\x03",
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=5,
    check=False,
)

print("exit:", completed.returncode)
print("stdout raw:", completed.stdout)
print("stderr raw:", completed.stderr)
```

Because `input` is `bytes`, the child reads `stdin` via `sys.stdin.buffer.read()` and the parent receives `stdout`/`stderr` as bytes. For known small inputs, `run(input=...)` feeds `stdin` and captures outputs via API support instead of manually orchestrating three streams.

**Do not** pass both `stdin=subprocess.PIPE` and `input=...` to `subprocess.run()`: the high-level API manages the input pipe itself when `input` is given, and combining them may conflict or be rejected.

### 15.2. EOF Signals End of Input

A program calling `stdin.read()` normally returns only when it **sees EOF** (unless another framing rule applies). If the parent writes all text yet leaves the write end open, the child can wait forever.

With `Popen.communicate(input=...)`, the library manages sending input and closing the channel per API semantics. When writing directly to `process.stdin`, ensure you **flush/close** it and catch `BrokenPipeError` or equivalent I/O errors if the child closes its read end early.

### 15.3. Frame Messages Instead of Relying Solely on EOF

For long-lived processes handling multiple requests over `stdin`, define a protocol:

- One JSON object per line (*JSON Lines*), provided producer/caller escape newlines properly.
- Length-prefixed binary messages, allowing arbitrary byte payloads.
- A protocol-defined terminator sequence.
- Half-close/`stdin` close when no further requests will follow.

Without framing, the child cannot tell when one request ends. Never inject an arbitrary string like `END` into data unless the protocol includes escaping to distinguish it from user content.

### 15.4. A Child May Intentionally Take No `stdin`

Tools that need no input should be invoked with **`stdin` closed/`DEVNULL`/ignored** rather than inheriting an interactive terminal, especially in CI. That prevents them from unexpectedly hanging at a password or confirmation prompt.

Conversely, tools needing passwords **should not** be handled by embedding passwords in command-line arguments or logs. Use tool-supported auth/secret-input mechanisms with proper security policies.

### 15.5. Child Expecting Interaction Without a TTY

Some programs detect a terminal to render colored progress or prompts; when `stdin`/`stdout` are pipes, they may switch to non-interactive mode or fail. If a program strictly requires a TTY, use a purpose-built **pseudo-terminal/console integration**; ordinary pipes do not emulate a full terminal.

Never simply "send a newline" to bypass a dangerous confirmation prompt requiring user consent. Configure the tool's documented batch/non-interactive flags.

## 16. Timeouts, Cancellation, and Descendant Processes

Timeout is more than `wait(timeout)`. If the parent stops waiting while the process keeps running, it can continue burning CPU, holding file locks, writing files, or spawning child processes.

### 16.1. Three Distinct Types of Deadlines

| Limit Type | Meaning | Example |
| --- | --- | --- |
| **Startup timeout** | Max wait to launch or reach ready state | Service starts too slowly |
| **Total execution deadline** | Max time from invocation to completion | Tool runs at most 30 seconds |
| **Idle / no-progress timeout** | Too long without protocol-defined progress | Job emits no heartbeat in 60 seconds |

A process printing nothing to `stdout` is not necessarily hung: it may be doing CPU-intensive work or waiting on I/O. Never treat `stdout` silence as an idle timeout when the protocol makes no heartbeat promise.

### 16.2. Reasonable Timeout Workflow

```mermaid
flowchart TD
    A["Launch child and readers"] --> B{"Child completes before deadline?"}
    B -->|"Yes"| C["Finish draining, get exit code"]
    B -->|"No"| D["Record timeout / cancel reason"]
    D --> E["Request graceful stop if supported"]
    E --> F{"Child exited?"}
    F -->|"Yes"| G["Await readers, clean up"]
    F -->|"No, grace period expired"| H["Force terminate within owned scope"]
    H --> G
    C --> I["Validate output and build result"]
    G --> J["Return timeout/cancel with partial-output flag"]
```

In systems requiring transactional consistency, timeouts also need **rollback/compensation** for partial data/side effects performed by the child. Killing a process does not automatically undo written files or server requests.

### 16.3. POSIX Process Groups and Signals

A Unix parent can manage process groups/sessions to signal related processes together. Doing so requires:

- Knowing the exact **process group ID** owned by the invocation.
- Never signaling the calling app's own process group due to bad group creation.
- Accounting for children detaching/reparenting or starting new sessions.
- Waiting on and reaping managed processes.
- Handling races where processes exited before the signal arrived.

Never run `kill -9 -<number>` on a PID read from logs or user input; it could hit **an unrelated process group**. Use verified process APIs and ownership.

### 16.4. Windows Process Trees and Job Objects

Windows provides process termination, console control events, and **Job Objects** to manage process groups with resource policies where supported. How runtimes like .NET implement `Kill(entireProcessTree:true)` varies by version/runtime/platform and does not guarantee every detached process or descendant is awaited completely.

For long-lived services requiring strict prevention of surviving child/grandchild processes after cancellation, choose dedicated process-tree management mechanisms and test on **target Windows/POSIX** systems.

### 16.5. Graceful Shutdown vs. Forced Kill

A program may handle soft shutdown signals to flush logs, close sockets, delete temp files, or finish transactions. On forced termination, those steps may not execute.

Thus a policy can be:

1. Send a valid stop request.
2. Wait for a bounded grace period.
3. Escalate if still running.
4. Drain remaining output and wait for exit status.
5. Process files/artifacts only after verifying completeness.

Never promise every tool responds gracefully to `SIGTERM` or console control events; some tools ignore them and need dedicated protocols/mechanisms.

### 16.6. Child Exited Yet Streams May Still Be Open

If a child spawns a grandchild that inherits **`stdout`/`stderr` write ends**, the parent can wait for **EOF** on the pipe longer than the direct child's lifetime because an open write handle/descriptor remains in the grandchild.

This differs from a full-pipe deadlock: the parent may have read all existing bytes yet never sees EOF. When debugging, inspect **who still holds the write end**; fixes require managing handle inheritance, process trees, or drain deadlines.

### 16.7. When the Parent Is Killed Before the Child

If the parent crashes or is killed, the child may continue running depending on OS, flags, and group/job configuration. In build/CI systems, this is why job runners and process supervisors clean up remaining processes after a job ends.

Never assume OS parent/child relationships mean "if the parent dies, children always die too".

## 17. Security When Calling External Programs

An executable invocation is an **execution boundary**: a flaw in paths, arguments, environment, config, or logging can run unintended commands or leak data.

### 17.1. Never Concatenate Untrusted Input into a Shell Command

Pattern to avoid:

```python
# Unsafe idea: never build a command this way from user input.
# subprocess.run("report-tool --input " + user_path, shell=True)
```

Here `user_path` can inject quotes, operators, or command substitution depending on the shell. With a trusted executable and proper process API:

```python
subprocess.run(
    ["/opt/tools/report-tool", "--input", user_path],
    shell=False,
    check=False,
)
```

This is a call pattern only when the path/executable **is verified**; never run if the tool does not exist. It reduces shell injection risk by avoiding dynamic shell strings, yet **does not automatically solve** path traversal, option-like strings such as `--help`, or special target-tool behaviors. For paths starting with `-`, `--` may be needed to stop option parsing if supported by the executable.

### 17.2. Executable Search and `PATH` Hijacking

An application invoking a bare name like `convert-tool` can run a **different executable than intended** if `PATH` is modified or the working directory affects lookup. When risk is high:

- Use a trusted absolute path.
- Pin version or verify binary/signer/checksum per policy.
- Never trust user-supplied paths without validation.
- Set working directory and environment deliberately.
- Avoid running with unnecessary high privileges.

Right `tool` name yet wrong binary is a **process selection** issue, distinct from `stdout`/`stderr` or output-parsing bugs.

### 17.3. Environment Can Contain Secrets

Children typically receive an environment built by the parent/launcher. Never pass all variables automatically to untrusted external tools, especially credentials, cloud tokens, or private registry URLs.

When the API allows, supply the minimal required environment, avoid logging the whole environment, and handle secret injection per system policy.

### 17.4. Arguments Can Also Leak

Command-line arguments can show up in process listings, logs, crash reports, or monitoring tools depending on OS/permissions. Never assume `--password=secret` is safer than `stdin` or a secret store merely because args are absent from `stdout`.

Never print raw arguments to logs if they may hold sensitive data. When logging diagnostics, retain option names and redact values.

### 17.5. Log Injection and Terminal Control Content

An untrusted child can print newlines, ANSI escape sequences, or strings spoofing system messages. If the parent appends raw output straight into logs/terminals, readers can be misled or terminals manipulated.

For dashboards/centralized logging, consider **escaping control characters**, capping line lengths, tagging the source process, and separating data from log metadata. Never trust text just because it appeared on `stderr`.

### 17.6. Reading Output Only Does Not Make an Invocation Harmless

Flags like `--version` or `--help` usually have minimal side effects, yet an untrusted executable can do anything once launched. A tool capable of writing/deleting files, making network requests, or running scripts can **cause side effects before exiting**.

When building tests, prefer verified runtimes/executables and child code you control. Never run a tool from an untrusted repository as administrator just to observe its `stderr` or exit code.

## 18. Designing a Structured Result for Process-Calling APIs

A `runExternalProcess()` function should not simply return a combined `stdout`/`stderr` string. Serious applications need to know **how the process ended, whether data is complete, and where output originated**.

### 18.1. Illustrative Result Model

```json
{
  "invocation": {
    "executable": "report-tool",
    "duration_ms": 415
  },
  "termination": {
    "kind": "exited",
    "exit_code": 0
  },
  "stdout": {
    "encoding": "utf-8",
    "data": "{\"rows\":12}",
    "truncated": false
  },
  "stderr": {
    "encoding": "utf-8",
    "data": "notice: cache reused",
    "truncated": false
  }
}
```

This is an **application-designed schema**, not an OS-provided structure. `duration_ms` does not prove a hard deadline, `encoding` records the decoding contract used, and `truncated` indicates whether data was capped.

### 18.2. Termination Status Should Be a Meaningful Union

For example, distinguish:

| `termination.kind` | Typical Fields Available |
| --- | --- |
| `exited` | exit code, drained `stdout`/`stderr` |
| `spawn_error` | launch error, no trustworthy child exit code |
| `timed_out` | deadline, cancel action, partial output |
| `cancelled` | cancellation reason, cleanup action |
| `output_limit_exceeded` | stream exceeding quota, retained bytes |
| `io_error` | stream read/write error, possibly incomplete output |

Never force a `spawn_error` into `exit_code=1` and lose the fact that **no child ever ran**. If an API client requires a single status code, attach a separate `reason` field.

### 18.3. Parse `stdout` After Checking Status

A sound sequence:

1. Invoke the child with trusted arguments and environment.
2. Capture both streams while enforcing timeouts/size limits.
3. Determine how the process terminated.
4. Check the exit code against the tool's contract.
5. Only then parse/validate `stdout` into business data, or classify it as partial output.
6. Log bounded/redacted `stderr`.

Not every application must reject `stdout` on nonzero exit; some tools design useful **partial data**. However, preserve labels and contracts so callers never mistake it for complete success.

### 18.4. Exit `0` Alone Is Not Enough to Trust Output

A tool returning `0` while printing JSON missing required fields, malformed numbers, or duplicate IDs can still cause **business operation failure**. Separate two verification layers:

- **Process-level success:** the tool exited per contract.
- **Domain-level success:** output satisfies schema and business rules.

You can have process-level success alongside domain-level invalidity, and should report them distinctly.

### 18.5. Retry Only When Operations Are Idempotent

A timed-out child may have **partially completed the task**, such as creating a file or sending a request. Blindly retrying can cause duplicate side effects.

Before automatically retrying:
- Determine whether the operation is idempotent or uses an idempotency key.
- Know how the previous attempt was cleaned up/rolled back.
- Distinguish transient errors from invalid input errors.
- Use bounded backoff and retry limits.
- Record attempt IDs and artifact states.

Never assume `exit_code != 0` means zero side effects occurred.

### 18.6. Parent Should Not Turn `stdout` into Decorative Logs

If `stdout` holds machine-readable JSON, a `"Starting..."` line added by a wrapper breaks the parser. In systems needing operational logs, route them to a **separate diagnostic channel** or structured logging collector, keeping `stdout` strictly compliant with its schema.

Likewise, when serializing data to files, avoid console table formatting that can alter alignment, colors, locales, or encodings unpredictably.
## 19. Practice Lab: Actively Generating `stdout`, `stderr`, and Exit Status

This section prefers **standard Python** so learners do not need to install extra system tools, edit `PATH`, or run as administrator. Each example launches a **child Python process using the parent's `sys.executable`**, writes no files, and accesses no network.

### 19.1. Practice A — Observing All Three Outcomes

```python
import subprocess
import sys

cases = {
    "success": "print('DATA')",
    "warning": (
        "import sys; print('DATA'); "
        "print('NOTICE', file=sys.stderr)"
    ),
    "failure": (
        "import sys; print('PARTIAL'); "
        "print('ERROR', file=sys.stderr); sys.exit(5)"
    ),
    "silent": "import sys; sys.exit(0)",
}

for name, child_code in cases.items():
    result = subprocess.run(
        [sys.executable, "-c", child_code],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("CASE:", name)
    print("  returncode:", result.returncode)
    print("  stdout:", repr(result.stdout))
    print("  stderr:", repr(result.stderr))
```

Note explicitly that:

- `success` has `stdout` and code `0`.
- `warning` has **non-empty `stderr`** yet still code `0`.
- `failure` has **partial `stdout`** and code `5`.
- `silent` emits zero bytes yet still returns code `0`.

**Practice takeaway:** never define `success = (stderr == "")`, nor `success = (stdout != "")`.

### 19.2. Practice B — `stderr` Large Enough to Expose Wrong Waiting

```python
import subprocess
import sys

child_code = (
    "import sys; "
    "sys.stderr.write('E' * 200_000); "
    "sys.stdout.write('DONE\\n')"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    timeout=5,
    check=False,
)

print("exit:", result.returncode)
print("stdout bytes:", len(result.stdout))
print("stderr bytes:", len(result.stderr))
```

Around 200,000 bytes of `stderr` exceeds many common pipe buffer sizes while staying controlled. `subprocess.run()` collects both channels concurrently so the parent **does not** call `wait()` before draining `stderr`.

**Do not modify this example to call `Popen.wait()` before reading two `PIPE`s** with arbitrarily huge output: that reproduces the deadlock explained in Section 3.

### 19.3. Practice C — Timeout Differs from Exit Code

```python
import subprocess
import sys

try:
    completed = subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(3)"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=0.2,
    )
    print("exit:", completed.returncode)
except subprocess.TimeoutExpired:
    print("termination kind: timed_out")
```

From the caller's perspective, this is a **timeout**, not a normal process exit with code `1`. `run()` kills and waits on the direct child per API semantics, without promising to reap grandchildren if child code spawns them.

### 19.4. Practice D — Missing Executable

```python
import subprocess
from pathlib import Path

missing = Path.cwd() / "__definitely_missing_executable_42__"

try:
    subprocess.run(
        [str(missing)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=3,
    )
except OSError as exc:
    print("termination kind: spawn_error")
    print("exception type:", type(exc).__name__)
```

Here the path is chosen to avoid colliding with a real program. If someone happened to create an executable of that name in the current directory, the test assumption would fail; in automated tests, use an empty temporary directory owned by the test.

### 19.5. Practice E — Parsing `stdout` Only After Checking Status

```python
import json
import subprocess
import sys

child = (
    "import sys; "
    "print('{\"rows\":12}'); "
    "print('failed after write', file=sys.stderr); "
    "sys.exit(6)"
)
result = subprocess.run(
    [sys.executable, "-c", child],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=5,
    check=False,
)

if result.returncode != 0:
    print("failed process; do not accept stdout as a complete result")
else:
    data = json.loads(result.stdout)
    print("rows:", data["rows"])
```

The JSON string on `stdout` is **valid**, yet because the process returned code `6`, the caller does not accept it as a complete result. If the tool's contract defines partial results, parse them separately in the error branch and flag `partial`.

### 19.6. Practice F — `stdin` Bytes and EOF

```python
import subprocess
import sys

child = (
    "import sys; "
    "payload = sys.stdin.buffer.read(); "
    "print(len(payload))"
)

result = subprocess.run(
    [sys.executable, "-c", child],
    input=b"\x00\x01\xff",
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=5,
    check=False,
)

assert result.returncode == 0
assert result.stdout.strip() == b"3"
print("Sent exactly 3 bytes; child observed EOF")
```

The child reads **three arbitrary bytes** and exits only after seeing the EOF sent by the high-level API. If a parent opened the pipe manually and forgot to close the write end, `read()` would keep waiting despite all three bytes arriving.

### 19.7. Practice G — Test Matrix for Production Code

| Scenario | Output / Condition | Expected Caller Outcome |
| --- | --- | --- |
| Normal success | Valid `stdout`, empty `stderr`, exit `0` | `exited` + code `0` + parse success |
| Warning | Valid `stdout`, text on `stderr`, exit `0` | Do not auto-fail if contract allows |
| Failure with partial output | Partial `stdout`, `stderr` errors, nonzero code | Fail/partial per contract |
| Silent success | Both empty, exit `0` | Can still succeed |
| Failed to spawn | Missing executable or permission denied | Separate `spawn_error` |
| Large output | Heavy writes on one or both pipes | No deadlock/OOM; clear quota |
| Timeout | Child fails to exit on time | `timed_out`, managed kill/cleanup |
| Cancellation | User/job explicitly cancels | `cancelled`, never report success |
| Large input | Parent writes `stdin`, child logs concurrently | No deadlock; EOF delivered |
| Encoding error | `stdout` bytes violate expected UTF-8 | Clear decode/parse error; never alter data blindly |
| Invalid JSON schema | Process code `0` yet missing key | Domain validation failed |
| Process tree | Child spawns descendant holding pipe | Deadlines/cleanup avoid waiting forever for EOF |

When running tests, never assert only `exit_code == 0`. Assert **no hangs, outputs captured completely or flagged truncated, no leaked secrets, files cleaned up, and errors properly classified**.

### 19.8. Responsible Caller Logging

Example structured log after redacting sensitive data:

```json
{
  "operation_id": "build-42",
  "executable": "compiler",
  "duration_ms": 830,
  "termination_kind": "exited",
  "exit_code": 2,
  "stdout_bytes": 0,
  "stderr_bytes": 845,
  "stdout_truncated": false,
  "stderr_truncated": false
}
```

Never log an argument list containing tokens or unfiltered raw `stderr`. Byte count and truncation fields are far more diagnostic than a generic `failed` line.
## 20. Self-Check Exercises with Answers

### Exercise A — Three Returned Signals

**Question:** An application invokes `analyzer` and receives `stdout` `{"count":4}`, `stderr` `warning: optional cache missing`, and exit code `0`. Should the task be treated as failed solely because `stderr` is non-empty?

**Answer:** No. `stderr` is a **diagnostic channel**, not a pass/fail indicator on its own. By standard convention `0` indicates success, though the caller must still validate the JSON/schema. If the warning matters operationally, store it separately without mixing it into `stdout` JSON.

### Exercise B — Non-Empty `stdout` with Nonzero Exit Code

A child prints `{"count":4}` and exits `6`. Should the caller treat that JSON as a complete result?

**Answer:** Not by default. If the contract requires `0`, the process reported failure; `stdout` may be a **partial result**. Accept it only if the program explicitly defines partial data semantics and the caller handles it with a distinct status.

### Exercise C — Missing Executable

`subprocess.run([...])` raises `FileNotFoundError` before returning a `CompletedProcess`. Should you report `exit_code=127`?

**Answer:** Do not assign a shell code to a **spawn error**. Code 127 is common in some shells when the shell itself ran yet could not locate the inner command; direct executable calls may fail before creating any process. Report `spawn_error` with the underlying exception.

### Exercise D — Both Pipes Redirected

**Question:** Why can calling `wait()` first, then reading `stdout`, and then reading `stderr` deadlock?

**Answer:** The child may block when the **`stderr` pipe fills** while the parent waits for the child to exit. Even reading `stdout` before `stderr` can stall. Use `communicate()` or two concurrent readers before finalizing exit status.

### Exercise E — Does One `write` Equal One `read`?

A child calls `write()` three times, 10 bytes each. Is the parent guaranteed to receive three `data` events of 10 bytes each?

**Answer:** No. Pipes and runtimes can **coalesce or split chunks** depending on scheduling and buffering. Parse by byte counts, delimiters, or protocol framing—never rely on callback boundaries.

### Exercise F — Ordering of `stdout` and `stderr`

A child writes `A` to `stdout` and then `B` to `stderr`. The parent observes `B` before `A`; does that prove the child executed B before A?

**Answer:** No. Both streams have independent buffering and scheduling. If total order is required, the producer must emit **log sequences/timestamps** or use a single structured event channel.

### Exercise G — Merging `stderr` into `stdout` for JSON

**Question:** Should you use `2>&1` if `stdout` is consumed by a JSON parser?

**Answer:** No, if `stderr` can contain non-JSON text. Merging can break the schema. Keep the two streams separate, or build a structured protocol that explicitly distinguishes record types.

### Exercise H — UTF-8 Text vs. Binary

A program writes a ZIP archive to `stdout`. The parent sets `text=True`, decodes as UTF-8, and writes the string back to a ZIP file. Is data preserved?

**Answer:** No. Binary data contains invalid UTF-8 bytes and gets altered by decode/encode/newline normalization. Use **raw byte streams** and binary-safe copying.

### Exercise I — Waiting for Newline to Read a Record

A child writes a long JSON object with no newline and waits for a response from the parent. The parent calls `ReadLine()` and replies only after reading a line. Why does it hang?

**Answer:** `ReadLine()` waits for a newline or EOF; the child sent no newline and is waiting for input. Design explicit framing—mandatory newlines, length prefixes, or byte counts. Never assume every write ends with a newline.

### Exercise J — Is `communicate()` Safe for Unbounded Output?

**Answer:** No. It avoids one pipe-deadlock class when collecting two pipes, yet **accumulates output in memory**. Use files or bounded streaming with truncation or fail-fast policies for unbounded output.
### Exercise K — Input Sent Yet Child Does Not Exit

The parent wrote all data to the `stdin` pipe; the child is inside `stdin.read()` and has not exited. What may be missing?

**Answer:** The parent has not **closed `stdin` or sent EOF**. High-level APIs with `input`/`communicate()` manage EOF; with low-level APIs, close the write end after finishing per contract.

### Exercise L — Does Canceling the Wait Stop the Child?

A .NET application cancels the token passed to `WaitForExitAsync(token)` and assumes the process was killed. Is that conclusion right?

**Answer:** No. Canceling **the wait operation** does not automatically kill the process. The caller must check the process, invoke a stop/kill mechanism, wait for cleanup, and observe reader tasks. Return a separate `timed_out`/`cancelled` state.

### Exercise M — `check=True` in Python

`subprocess.run(..., check=True, capture_output=True)` sees the child return code `4`. What happens?

**Answer:** Python normally raises `subprocess.CalledProcessError`, carrying `returncode` and any captured `stdout`/`stderr`. This indicates **the child ran and exited nonzero**, distinct from `OSError` at spawn time. If code `4` is an acceptable business outcome, use `check=False` and handle it per contract.

### Exercise N — `shell=False` and the `>` Symbol

A caller passes `["tool", ">", "out.log"]` with `shell=False`. Does `>` automatically redirect output?

**Answer:** No; when the API launches a native executable directly under this model, `>` is normally just an argument passed to the tool. To send `stdout` to a file, use **the process API's `stdout` redirection**. Note that on Windows `.bat`/`.cmd` files invoke command-processor behavior; never apply this blindly to batch scripts.

### Exercise O — Unverified Executable Path

An application resolves `convert-tool` from a `PATH` altered by an untrusted process. Even with an argument list, what risk remains?

**Answer:** Running **the wrong executable**. An argument list mitigates shell injection, not binary identity/privilege verification. Use a trusted path, enforce version/policy checks, and control `PATH` and working directory.

### Exercise P — Node.js `close` vs. `data`

Why must you not treat the first `stdout` `data` chunk from Node.js `spawn()` as the final result?

**Answer:** `data` delivers only **a chunk of bytes**. Handle subsequent chunks, stream errors, and `close` to know stdio streams have closed along with the exit code or signal. For large output, enforce quotas/backpressure instead of unbounded `Buffer.concat()`.

### Exercise Q — `$LASTEXITCODE` in PowerShell

You run `whoami.exe`, then another PowerShell cmdlet, and then read `$LASTEXITCODE`. Is it guaranteed to reflect the cmdlet?

**Answer:** No. `$LASTEXITCODE` tracks native statuses and is not updated by all cmdlets. Capture it **immediately after the native call**. If the native call failed to spawn, handle the error separately rather than reading stale codes.

### Exercise R — Bash Pipeline and `tee`

In `tool | tee result.log`, `tool` returns `6` while `tee` returns `0`. Why might the caller observe status `0`?

**Answer:** In default Bash, pipeline status is the status of **the last stage**. Enable `pipefail` or capture `PIPESTATUS` immediately after the pipeline to observe each component. POSIX `sh` does not guarantee `PIPESTATUS` or `pipefail`.

### Exercise S — Output File Appeared Early

A running process creates `report.json`. The caller sees the file exists and immediately uploads it to a server. What is wrong?

**Answer:** The file may be **partially written** or incomplete before exit is known. Wait for the child, confirm streams/files finished, check exit code, and validate the schema before publishing; consider writing to a temp file and renaming via filesystem-supported atomic operations.

### Exercise T — Designing a Reliable CLI-Calling API

List at least six fields/conditions an external-process API should enforce.

**Sample Answer:** executable path/version; argument list; `cwd` and environment; `stdin`/EOF policy; separate `stdout`/`stderr` with encoding and byte counts; exit code **or** spawn/timeout/cancel error; output-truncated flags; deadlines and cleanup; output validation; redacted logging; safe retry eligibility. An API need not expose identically named fields, yet must **preserve these critical states**.

### 20.1. Self-Check with Three Assertions

After finishing the exercises, verify you understand:

1. **Having captured `stdout`/`stderr`** does not mean the child exited successfully.
2. **Child exiting with code `0`** does not guarantee `stdout` matches the schema or had no unintended side effects.
3. **Parent timing out** does not mean all child/grandchild processes and output files were cleaned up.

Internalizing these three assertions prevents most naive process-invocation design bugs.
## 21. Checklist When an Application Invokes an External Program

### 21.1. Before Launching

- **Executable selection:** is the path trusted, the right version, and free from `PATH`/alias/wrapper hijacking?
- **Direct vs. shell:** are `cmd /c`, `sh -c`, or `pwsh -Command` genuinely needed?
- **Arguments:** are parameters passed via an argument-list API instead of concatenating untrusted strings?
- **Windows batch:** if calling `.bat`/`.cmd`, have you verified the target runtime's command-processor/quoting behavior?
- **Working directory:** is `cwd` explicitly set rather than relying on the IDE/CI folder?
- **Environment:** are only needed variables passed, avoiding secret leaks and un-loaded profiles?
- **Execution privileges:** does the child run with least privilege instead of elevated rights to hide path errors?
- **Side effects:** could the tool write files, send network calls, or spawn grandchildren even when only `stdout` capture is intended?

### 21.2. When Configuring `stdin`/`stdout`/`stderr`

- **`stdin`:** inherit TTY, redirect file/pipe, pass small input, or close/`DEVNULL`?
- **EOF:** if the child reads all `stdin`, is the write end closed after sending input?
- **Two pipes:** are `stdout` and `stderr` **drained concurrently** when both are redirected?
- **No deadlock:** avoided calling `wait()` before consuming pipe output?
- **Buffering:** aware the child may flush differently between a TTY and a pipe?
- **Text/binary output:** preserving raw bytes for binary data instead of decoding and re-encoding?
- **Encoding:** decoder and invalid-byte policy defined per stream?
- **Framing:** clear whether output is line, chunk, JSON/CSV, or length-prefixed?
- **Avoid careless merging:** avoiding `2>&1` that could corrupt JSON `stdout` or lose diagnostic origin?
- **No cross-stream ordering assumptions:** aware two independent pipes offer no guaranteed total order?

### 21.3. For Large Output or Long Runs

- **Memory:** how many bytes can `communicate()`/`ReadToEndAsync()`/`Buffer.concat()` retain?
- **Quota:** independent limits on `stdout`/`stderr` and clear action when exceeded?
- **Truncation:** truncated output explicitly marked `truncated=true`, never treated as complete?
- **Backpressure:** streams/queues apply bounded flow control instead of growing endlessly?
- **File output:** write permissions, disk space, cleanup, TTL, and incomplete-file handling?
- **Timeout:** when does the deadline start; need startup, idle, and total budgets?
- **Cancellation:** does canceling `wait` actually stop the process and clean up?
- **Process tree:** could the child spawn descendants keeping pipes open or continuing after timeout?
- **Graceful stop:** soft shutdown period followed by OS-appropriate escalation?
- **Reader errors:** reader task/stream exceptions handled without dropping undrained data?

### 21.4. When Evaluating Outcomes

- **Spawn vs. exit:** spawn failure distinguished from nonzero child exit?
- **Exit status:** read after process exit and interpreted per the tool's specific contract?
- **Signal/termination:** signaled termination distinguished from normal exit codes where API allows?
- **Do not rely solely on `stderr`:** avoided treating all `stderr` text as fatal error?
- **Do not rely solely on `stdout`:** avoided treating output presence as success?
- **Partial results:** clear policy for output emitted prior to nonzero exit/timeout?
- **Schema:** `stdout` parsed/validated per contract after checking status?
- **Exit `0` is not enough:** verified output artifacts, data consistency, and business rules?
- **Retries:** verified idempotency/compensation before retrying?
- **Logs:** recorded exit code, duration, byte counts, and truncation flags while redacting secrets?

### 21.5. Distinguishing Bash, PowerShell, CMD, and Process APIs

| Environment | Key Points When Collecting Outcomes |
| --- | --- |
| Python `subprocess.run()` | `CompletedProcess.returncode`, `stdout`/`stderr`, timeout/spawn exceptions, memory capture |
| Python `Popen` | `communicate()` or parallel readers, EOF handling, and timeout/kill |
| .NET `Process` | `UseShellExecute=false`, redirect streams, start both readers before `WaitForExitAsync()`, `ExitCode` |
| Node `spawn()` | `data` chunks, `error` and `close`, backpressure, error handling |
| PowerShell `&` | Native `$LASTEXITCODE`, pipeline semantics, command resolution errors |
| PowerShell `Start-Process` | `-PassThru`, `-Wait`, `-RedirectStandardOutput`, and `-RedirectStandardError` |
| Bash wrapper | `$?` immediately after command, `PIPESTATUS`/`pipefail` for Bash pipelines |
| CMD/batch wrapper | `%ERRORLEVEL%`, `exit /b N`, delayed expansion in blocks, proper quoting |
| Windows native executable | Argument parser may differ from POSIX; batch scripts involve CMD layer |
| POSIX executable | Distinguish normal exit from signals and shell-mapped statuses |

**Never apply one shell's status table across all process APIs:** `$LASTEXITCODE` is PowerShell's mechanism, `CompletedProcess.returncode` is Python's API, and a C API on POSIX may require decoding wait statuses.

### 21.6. Decision Flow When Calling a Child Process

```mermaid
flowchart TD
    A["App needs to invoke external program"] --> B{"Executable and args trusted?"}
    B -->|"No"| C["Verify binary / constrain input"]
    B -->|"Yes"| D{"Need shell syntax?"}
    D -->|"No"| E["Spawn directly with argument list"]
    D -->|"Yes"| F["Parse shell properly / block data becoming code"]
    E --> G["Configure cwd, env, stdin, stdout, stderr"]
    F --> G
    G --> H{"Output small and bounded?"}
    H -->|"Yes"| I["Capture both streams concurrently"]
    H -->|"No"| J["Stream or file + quota/backpressure"]
    I --> K["Wait with deadline + cleanup"]
    J --> K
    K --> L{"Termination kind?"}
    L -->|"spawn/timeout/cancel/I/O error"| M["Return distinct error + partial metadata"]
    L -->|"exited"| N{"Exit code matches contract?"}
    N -->|"No"| M
    N -->|"Yes"| O["Validate schema / artifact"]
    O --> P{"Domain-level success?"}
    P -->|"Yes"| Q["Return complete result"]
    P -->|"No"| M
```

An application may choose to accept a **marked partial result** even on nonzero exit; the diagram shows the conservative default path and should be adapted to the tool's contract.

### 21.7. Sample Team Wrapper Contract

When multiple engineers collaborate on an external-process wrapper, agree on:

- **Input:** validated executable path/arguments, working directory, env allowlist, `stdin` format.
- **Output:** separate `stdout`/`stderr`, encoding/binary policy, max bytes, truncated flags.
- **Errors:** distinct states for spawn error, nonzero, timeout, cancel, I/O error, and invalid schema.
- **Timing:** startup/total deadlines, grace period, OS-appropriate process-tree cleanup.
- **Security:** no secret logging, no concatenating shell strings from input, output file permissions and retention.
- **Testing:** cases for large writes on both streams, spawn failures, `stdin` waiting on EOF, killed children, partial output, and schema-invalid `stdout`.

**Conclusion:** When an application invokes an external program, it must collect **`stdout`, `stderr`, and the exit code as three distinct signals**, while managing `stdin`, process lifecycle, and resources. `stdout` may carry machine data, `stderr` typically carries diagnostics, and exit status reflects how the process ended per its contract. Redirecting both pipes yet reading only one or waiting before draining risks deadlocks; unbounded output capture risks OOM; careless stream merging obscures origins and breaks schemas. A reliable process-invocation layer combines **argument lists, explicit `cwd`/`env`, two concurrent readers, proper encoding or raw bytes, deadlines/cleanup, categorized statuses, and data validation**. These principles let applications coordinate Bash, PowerShell, CMD, and cross-platform CLIs **safely, consistently, and testably**.
