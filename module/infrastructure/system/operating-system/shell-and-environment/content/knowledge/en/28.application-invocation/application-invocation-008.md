# Timeouts and Child Process Cancellation

An application invokes an external program to compress data, run tests, or convert images. Normally the command finishes in seconds; on another day it hangs waiting on the network, locks the CI pipeline, burns CPU, or keeps running even after a user clicks **Cancel**. If the application merely launches the process and waits unboundedly, the system can hang operationally. If it only cancels the task at the application layer without managing the child process, the external program can become a **stray leftover process**.

Within the **Application Invocation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains how to enforce **timeouts/deadlines**, propagate **cancellation** requests, terminate **child processes**, reclaim pipes/resources, and return accurate statuses. The topic connects runtime and shell fundamentals: execution environments, argument lists, `stdin`/`stdout`/`stderr`, pipelines, exit codes, and differences among Bash, PowerShell, and CMD on Windows.

After this lesson, you will be able to:

- Distinguish **timeout**, **deadline**, **cancellation**, **termination**, and **force kill**.
- Design the lifecycle `spawn → monitor → wait → cancel → terminate → reap/cleanup`.
- Understand why canceling a wait **does not necessarily** stop the process, and why stopping the parent process **does not guarantee** stopping the entire process tree.
- Configure per-tool limits and an **overall time budget** for multi-step workflows.
- Capture `stdout`/`stderr` without filling pipes, hanging on EOF, or losing exit codes.
- Write controlled examples in Python, Bash, PowerShell, and Windows tools.
- Handle uncooperative processes, Unix signals, Windows permissions, grandchild subprocesses, CI timeouts, and safe cleanup.

> Process-termination commands in this lesson target **only test processes spawned by the example itself**, or are shown descriptively. Never apply arbitrary PIDs, process name patterns, or `kill`/`taskkill` commands on shared machines.

## 1. The Practical Problem: An Invocation May Never Return

Applications commonly invoke external programs for tasks such as:

- Build/test: compilers, test runners, or package managers.
- File processing: converters, compressors, image processors.
- Infrastructure integration: cloud CLIs, network checks, backup tools.
- Automation: Bash/PowerShell/CMD scripts launched from IDEs, schedulers, or CI.

Tools can stop making progress due to **waiting on `stdin`**, waiting on another child, pipe deadlocks, unresponsive I/O, resource locks, network failures, infinite loops, or internal bugs. Some tools are genuinely working correctly yet **take longer than expected**. Therefore, an explicit contract is needed:

| Question | Example Contract Answer |
| --- | --- |
| How long to wait? | Max 15 seconds for one test command, 60 seconds for the whole task |
| When does counting start? | Before spawn, or right once spawn succeeds |
| When time expires? | Mark `TIMEOUT` and request stop |
| How long for cleanup? | Dedicated grace period, e.g. 2 seconds |
| If still running? | Force terminate processes owned by the application |
| Children/grandchildren? | Choose appropriate isolation and group/job containment |
| Already-emitted data? | Define whether partial output is accepted |
| Errors and statuses? | Distinguish timeout, cancel, nonzero exit code, and spawn failure |

These numbers **are only examples**. Proper timeouts depend on SLOs, input size, platform, and task nature; no single threshold fits every tool.

## 2. Definitions: Timeout Differs from Deadline

A **timeout** is the maximum duration for a single operation, e.g., `timeout=10s` starting at the call. A **deadline** is the final point in time by which an operation or entire workflow must finish.

Suppose a task needs three steps:

```text
Total budget: 30 seconds
|
|-- Step A finishes after 12 seconds
|-- Step B finishes after 9 seconds
|-- Step C has at most 9 seconds left
|
deadline
```

If every step resets to 30 seconds, total elapsed time could reach 90 seconds. With a **shared deadline**, each step receives at most `min(step timeout, remaining workflow time)`.

For measuring durations within a process, prefer a **monotonic clock** (such as `time.monotonic()` in Python) rather than wall-clock time that NTP or users can shift. If deadlines cross multiple hosts, define a proper clock-sync/remaining-time protocol instead of blindly passing machine A's monotonic timestamp to machine B.

## 3. Cancellation Is a Request, Not a Final Outcome

**Cancellation** typically begins as a request from a user, signal, API, or orchestrator. A cooperative task can observe the request, stop accepting new work, finish in-flight safe units, and free resources.

**Termination** is the act of bringing the process to an end. **Force kill** is a stronger measure that may skip application cleanup handlers depending on OS and API.

A sound sequence:

```mermaid
flowchart TD
    A["Spawn process"] --> B["Monitor progress / wait"]
    B -->|Finishes before deadline| C["Read exit status and output"]
    B -->|User cancel or timeout| D["Send appropriate stop request"]
    D --> E{"Exited within grace period?"}
    E -->|Yes| F["Reap/wait and clean up"]
    E -->|No| G["Force terminate owned process"]
    G --> F
    F --> H["Return CANCELLED/TIMED_OUT status"]
```

Never equate **"sent a stop request"** with **"the process has actually exited"**. To be sure, observe process state, await exit, and address any surviving child processes.

## 4. Four Termination Reasons to Distinguish

| Outcome | Meaning | Always an Application Bug? |
| --- | --- | --- |
| `COMPLETED` | Process exited before timeout with a contract-success code | No |
| `EXIT_NONZERO` | Process exited on its own with a non-success exit code | Usually handled as error, though some CLIs use nonzero codes for business states |
| `TIMED_OUT` | Operation exceeded the allowed budget | Does not prove the tool deadlocked |
| `CANCELLED` | User/system requested cancellation before completion | Can be a normal occurrence |
| `START_FAILED` | Failed to create process (missing file, no permission, invalid `argv`...) | Yes |
| `TERMINATION_FAILED` | Could not confirm process stopped after stop/force-terminate | Needs alerting and manual cleanup per runbook |

Names like `COMPLETED` and `TIMED_OUT` are **illustrative application states**, not universal shell exit codes. When a tool returns `124` or `137`, check **the specific wrapper's convention** rather than assuming the whole system shares one rule.

## 5. Child Process Lifetimes and Cleanup Ownership

In the standard model, the app calls a process-creation API; the OS assigns a PID/handle; the child runs independently and may spawn further grandchildren:

```text
parent app (holds child handle)
    |
    +-- child process (spawned)
          |
          +-- grandchild 1
          +-- grandchild 2
```

The calling application must manage **the processes it created**: track handles/PIDs, collect exit status, and release handles and streams. On Unix, the parent normally must `wait`/reap finished children to prevent zombies. On Windows, process handles must be closed once unneeded to prevent kernel resource leaks.

**PIDs are not permanent unique identifiers.** The OS can reuse a PID after a process exits. Avoid "writing a PID to a file and killing that PID the next day", especially on shared hosts. Use process handles, creation-time checks, or **application-owned** group/job mechanisms where appropriate.

## 6. Natural Exit, Cancel Request, and Force Kill Have Different Effects

When a program exits normally, it usually has a chance to flush output, close files, delete temporary resources, and return an exit code. Upon receiving a **cooperative stop signal**, it can run cleanup if designed to do so. When **force-terminated**, many application-level cleanup steps do not run.

Consequences of forced termination can include:

- Partially written files, incomplete JSON/CSV.
- Leftover temporary files and lock files.
- Unfinished database transactions or tools requiring recovery.
- Grandchild workers still running and holding file handles/pipes open.
- External API calls already sent with side effects that killing cannot roll back.

A timeout should be treated as an **indeterminate outcome for external task state**, never assumed to mean "nothing changed". For tasks with side effects, design dedicated **idempotency, transactions, or reconciliation**.

## 7. Waiting on a Process and Waiting on Output Are Separate Operations

An application may **wait for the process to exit** while simultaneously reading **`stdout`/`stderr`**. Both conditions must be watched:

- The process may still be running yet blocked waiting for the app to **read `stdout`** because a pipe is full.
- The process may have exited yet a **descendant** still holds the pipe write end open, keeping the parent from seeing EOF.
- The app awaits an output line while the child awaits `stdin` or buffers output.
- The process may exit nonzero despite emitting plausible-looking output.

Thus, `wait()` and `communicate()` APIs do not have identical contracts across runtimes. `wait` focuses on process status; `communicate` exchanges stream data and collects output in a way that prevents pipe deadlocks.

When using `stdout`/`stderr` pipes, **read concurrently** as needed, use `communicate`/async APIs, and bound memory. Never wait on a process before reading large outputs assuming every command prints very little.

## 8. Finite Pipe Buffers Can Cause Deadlocks

Scenario:

```text
parent                         child
  |                             |
  |---- spawn stdout=PIPE -----> |
  |---- wait() ------------------>|  write(stdout) continuously
  |        waits for child exit  |  pipe full, write() blocks
  |                              |
  |<----------- both waiting on each other ----------->
```

Once the `stdout` pipe fills, the child blocks inside `write`; the parent is stuck in `wait` until the child exits so nobody reads the pipe. The same applies to `stderr`.

In Python:

```python
# Discouraged if the child can emit substantial data:
# p = subprocess.Popen(argv, stdout=subprocess.PIPE)
# p.wait()
# data = p.stdout.read()
```

Solution for small, bounded output:

```python
import subprocess

result = subprocess.run(
    ["python", "--version"],
    capture_output=True,
    text=True,
    timeout=5,
    check=False,
)
print("Return code:", result.returncode)
```

This illustrates a command with typically short output; specific Python versions may print version info to `stdout` or `stderr`. **`capture_output=True` holds all output in memory**: unsuitable if the child might emit gigabytes. For large output, stream to bounded files/consumers or cap captured bytes and error when exceeded.

## 9. Reading `stdout` While Neglecting `stderr` Can Also Hang

A common bug is reading all of `stdout` while ignoring `stderr`:

```python
# Unsafe for children writing substantial stderr:
# p = subprocess.Popen(argv, stdout=PIPE, stderr=PIPE)
# output = p.stdout.read()
# errors = p.stderr.read()
```

If the child writes heavily to `stderr` before closing `stdout`, the `stderr` pipe fills and blocks the child while the parent awaits `stdout` EOF.

Sound strategies include:

1. Use **`communicate()`** to handle pipes concurrently when output is bounded.
2. Read `stdout` and `stderr` **asynchronously or via threads/event loops** if streaming is required.
3. Redirect one stream to a safe file/log and feed the other to a parser, bounding both sizes.
4. Merge `stderr=STDOUT` only if **the contract allows** logs and data on the same stream.

If `stdout` is JSONL, never merge `stderr` into it unconditionally; diagnostic lines will break the data parser.

## 10. Timeouts Do Not Replace Output Byte Limits

A process can emit hundreds of megabytes in a single second. Even with a 5-second timeout, `communicate()` collecting everything can still **exhaust RAM**.

A safer contract sets:

| Limit | Example Purpose |
| --- | --- |
| Wall-clock timeout | Avoid waiting too long on the process |
| CPU/time budget | Cap CPU consumption where platform supports |
| Maximum `stdout` bytes | Prevent output from exhausting memory |
| Maximum `stderr` bytes | Prevent unbounded logs |
| Maximum file size | Prevent tool from filling the disk |
| Maximum child/descendant count | Prevent tool from spawning runaway processes |
| Temporary directory quota | Cap tool artifacts |

These limits **are not automatically enforced by a timeout API**. Depending on OS/runtime, you need sandboxes, cgroups, Job Objects, resource limits, worker isolation, or an orchestrator.

For large-data pipelines, prefer **streaming parsers, backpressure, and output caps**; do not copy `capture_output=True` just because examples look short.

## 11. Distinguish Startup Timeout from Execution Timeout

There are at least three waiting phases:

1. **Startup:** locating executable, allocating resources, creating process, setting up I/O.
2. **Execution:** child processes input and progresses toward completion.
3. **Shutdown/cleanup:** after stop request, child flushes, closes resources, and returns status.

Some APIs accept `timeout` yet **cannot interrupt every OS-level spawn step**: process startup time may not be strictly bounded by execution timeouts. Some timeout APIs only bound **waiting**, without killing automatically.

For strict SLO systems, enforce an **overall deadline starting before spawn** and measure elapsed time. If the deadline expires before a PID/handle exists, record the state clearly. If a process appeared and keeps running, cleanup needs clear ownership to avoid orphans.

## 12. "5-Second Timeout" Does Not Mean Returning Exactly at Second 5

When the deadline arrives, the app still must:

- Schedule the timeout callback/event-loop handler.
- Send the stop/terminate request.
- Wait out the grace period or force kill.
- Drain remaining bytes from pipes.
- `wait` on the process, close handles, and delete temporary data.

Total wall-clock time can **exceed 5 seconds**. Therefore define separately:

```text
execution_budget = 5s
graceful_shutdown_budget = 2s
cleanup_budget = bounded by environment policy
overall_deadline = explicit, including spawn/cleanup if required
```

Never promise a hard real-time deadline in non-real-time language schedulers unless the environment enforces it externally. When a strict upper wall-clock cap is mandatory, use an **external process supervisor** or suitable resource policy.

## 13. Python `subprocess.run(timeout=...)`: Shortest Path for One Process

Python provides the high-level `subprocess.run` API:

```python
import subprocess
import sys

argv = [
    sys.executable, "-c",
    "import time; time.sleep(20)",
]

try:
    result = subprocess.run(
        argv,
        timeout=3,
        check=False,
        capture_output=True,
        text=True,
    )
except subprocess.TimeoutExpired:
    print("TIMED_OUT: child exceeded 3 seconds")
else:
    print("Exit status:", result.returncode)
```

This example spawns **one Python child of the current interpreter** that only sleeps for a fixed period, touching no files or other processes. Upon exceeding `timeout`, `run` kills/terminates **the direct child** and waits for it to finish before raising `TimeoutExpired` (per standard Python contract).

Important limitations:

- `run`'s `timeout` **does not guarantee all grandchild processes stopped**.
- Initial process creation may not be interrupted instantaneously by `timeout` on every platform.
- `capture_output=True` buffers `stdout`/`stderr` in RAM, fitting only bounded outputs.
- `check=False` affects only **nonzero exit codes**, never turning `TimeoutExpired` into success.
- `TimeoutExpired` is not an integer exit code emitted by the child program.

With `check=True`, Python can also raise `CalledProcessError` when the child exits nonzero. Handle **timeouts** and **child-reported errors** in separate branches.

## 14. Python: Distinguishing `TimeoutExpired`, `CalledProcessError`, and `OSError`

Example:

```python
import subprocess
import sys

argv = [sys.executable, "-c", "import sys; sys.exit(3)"]

try:
    completed = subprocess.run(
        argv,
        check=True,
        timeout=5,
        capture_output=True,
        text=True,
    )
except subprocess.TimeoutExpired as exc:
    print("TIMEOUT:", exc.timeout)
except subprocess.CalledProcessError as exc:
    print("CHILD_EXIT_NONZERO:", exc.returncode)
except OSError as exc:
    print("SPAWN_OR_IO_ERROR:", type(exc).__name__)
else:
    print("COMPLETED:", completed.returncode)
```

This intentionally spawns a direct child exiting with code `3`, needing no admin rights. When a real child times out, retain **secret-sanitized `argv`**, configured timeout, and job ID—never log raw credentials or sensitive arguments.

Do not classify every error as `"timed out"`. For example, a missing executable raises `FileNotFoundError` (an `OSError`), distinct from a running child expiring.

## 15. `Popen.communicate(timeout)` Does Not Kill the Child Automatically

The lower-level `Popen` API allows managing long-lived processes:

```python
import subprocess
import sys

child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(20)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    out, err = child.communicate(timeout=3)
except subprocess.TimeoutExpired:
    # Kills only the direct child created by this code.
    child.kill()
    out, err = child.communicate()
    status = "TIMED_OUT"
else:
    status = "COMPLETED" if child.returncode == 0 else "EXIT_NONZERO"

print(status, child.returncode, len(out), len(err))
```

Unlike `subprocess.run`, when `Popen.communicate(timeout=...)` raises `TimeoutExpired`, **the process can still be running**. The caller must explicitly `terminate`/`kill`, then `communicate`/`wait` to clean up.

**Descendant warning:** if a grandchild holds `stdout`/`stderr` pipe write ends open, the final `communicate()` after killing the direct child **can still wait long for EOF**. For tools spawning multiple processes, design **process-group/job isolation** and group-wide cleanup instead of copying this single-process pattern mechanically.

Do not call `communicate(input=...)` repeatedly with new inputs after a timeout without understanding the API contract: partially sent data may not be safe to resend. The child's `stdin` protocol needs its own retry/close policy.

## 16. `terminate()` and `kill()` in Python Differ Across OSes

In Python `subprocess.Popen`:

| API | Typical POSIX Behavior | Typical Windows Behavior |
| --- | --- | --- |
| `p.terminate()` | Sends `SIGTERM` to direct child | Calls `TerminateProcess` on direct child |
| `p.kill()` | Sends `SIGKILL` to direct child | Same as `terminate()`, not a Unix `SIGKILL` |
| `p.wait(timeout=...)` | Waits for direct child exit; raises `TimeoutExpired` on expiry | Waits for direct child; does not auto-terminate on timeout |
| `p.communicate(timeout=...)` | Exchanges `stdin`/`stdout`/`stderr`; timeout does not auto-kill | Similar high-level semantics; does not auto-kill |

Never write code assuming `terminate()` is always a **graceful** request on every OS. On Windows, this API is usually forceful termination; for graceful shutdown, you need **an application cooperative protocol or appropriate console/window/service mechanism**.

To prefer graceful shutdown on POSIX, send `SIGTERM`, wait a grace period, and escalate to `SIGKILL` **only for your owned process group** if still running. On Windows, design accordingly with control events/IPC/Job Objects while accounting for their constraints.

## 17. Canceling a Wait Does Not Mean Canceling Execution

Some asynchronous APIs cancel only the **Future/Task representing the wait**, without terminating the OS process.

Conceptual illustration:

```text
task = wait_for_process(child)
cancel(task)
    -> wait task is canceled
    -> child may still be running
    -> stdout/stderr still need a reader
    -> handles and process lifecycle still need cleanup
```

In Python `asyncio`, `asyncio.wait_for(coro, timeout)` cancels the coroutine per `asyncio` rules, yet **you should not assume the child process was killed** unless explicit `asyncio.subprocess.Process` termination code runs.

In JavaScript, `AbortController` and `AbortSignal` work only when the called API actually **supports the signal/cancellation** and defines what to do with the child.

Separate two distinct resources: **the task/callback handle** and **the OS process**. Each needs clear ownership and cleanup.

## 18. POSIX: `SIGTERM`, `SIGINT`, and `SIGKILL`

On Linux/Unix with POSIX signals:

| Signal | Typical Purpose | Can Child Catch or Ignore? |
| --- | --- | --- |
| `SIGINT` | Terminal interrupt, e.g. Ctrl+C | Can be caught/customized per rules |
| `SIGTERM` | Polite request to terminate | Can be caught, handled, or ignored |
| `SIGKILL` | Forces kernel to terminate process | **Cannot be caught or ignored** in the process |
| `SIGCHLD` | Notifies parent of child status change | Parent can handle/`wait` per API |

**`SIGTERM` does not guarantee graceful shutdown:** a program may lack a handler, take long to clean up, or be blocked unresponsively. **`SIGKILL` is not guaranteed instantaneous either** for every kernel/I/O state, and it skips application cleanup.

On POSIX, exit status indicates signaled termination. Python `Popen.returncode` uses negative `-N` for signal `N`; in shells, signaled exit codes often look like `128+N`, yet exact mappings are not a universal contract across all wrappers.

To know **the business reason**, record **who triggered cancel/timeout, the deadline timestamp, and what was observed**, rather than relying solely on exit code numbers.

## 19. Process Groups: Why Killing Only the Direct Child May Not Suffice

Consider a launcher:

```text
Python parent
   |
   +-- shell script (child PID 1001)
          |
          +-- compiler (PID 1002)
          +-- test-runner (PID 1003)
```

Terminating only `shell script` can leave the compiler or test runner **running**, especially if the launcher did not forward signals or detached processes.

On POSIX, you can isolate the child in its **own process group/session** at spawn time, then signal **that owned group** instead of only the shell wrapper's PID.

Diagram:

```mermaid
flowchart TD
    A["Parent app"] --> B["Spawn child in new session/process group"]
    B --> C["Tool launcher"]
    C --> D["Worker 1 in group"]
    C --> E["Worker 2 in group"]
    A --> F{"Timeout/cancel?"}
    F -->|Yes| G["SIGTERM to group"]
    G --> H["Grace period"]
    H -->|Still running| I["SIGKILL to group"]
```

Yet a process can **start a new session/group itself**, invoke a service manager, or daemonize; group kills do not cover every possible descendant in all cases. When hard tree-wide guarantees are required, use sandboxes/cgroups/service supervisors or OS mechanisms guaranteeing group containment.

**Never send signals to a group/PID you are not certain belongs to your job.** These examples apply solely when the parent directly creates and owns the child/group.

## 20. Python POSIX: Preferring `SIGTERM` Before `SIGKILL` for an Owned Group

The snippet below **runs on POSIX only**, using a Python child sleeping 20 seconds:

```python
import os
import signal
import subprocess
import sys

if os.name != "posix":
    raise RuntimeError("Example requires POSIX process groups")

proc = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(20)"],
    start_new_session=True,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    out, err = proc.communicate(timeout=3)
    status = "COMPLETED" if proc.returncode == 0 else "EXIT_NONZERO"
except subprocess.TimeoutExpired:
    status = "TIMED_OUT"
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass

    try:
        out, err = proc.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = proc.communicate()

print(status, proc.returncode)
```

**Safety condition:** `start_new_session=True` places the child in a **new session**; normally its initial group ID equals the child's PID, so `killpg(proc.pid, ...)` targets **the newly created group**. Never copy `killpg(pid)` for a user-supplied PID.

This test uses only `time.sleep` and has no side effects. For real tools, add spawn/permission error handling, output caps, total cleanup time bounds, and descendant checks. If a grandchild intentionally leaves the group while holding a pipe, the final `communicate()` can still wait; **process groups are not an absolute promise to stop every process an app spawns**.

## 21. Bash: GNU Coreutils `timeout` for a Command

On systems with GNU coreutils `timeout`:

```bash
timeout --signal=TERM --kill-after=2s 5s sleep 20
rc=$?
printf 'Wrapper exit status: %s\n' "$rc" >&2
```

Here `sleep 20` is just a harmless test process modifying no resources. The wrapper requests termination after about 5 seconds and escalates to `SIGKILL` after a 2-second grace period if the command is still running.

Under standard GNU `timeout` behavior without `--preserve-status`, timeout typically returns **`124`**; other codes represent wrapper errors, command-start failures, or signals. Never assume a "POSIX standard" exit-code table for `timeout`: **this utility is not mandated by POSIX `sh`**, and BusyBox/macOS or other builds may lack full flag support.

In CI, inspect the real tool:

```bash
command -v timeout
timeout --help
```

If unavailable, use a runtime supervisor/API or a managed tool; never silently drop timeouts and let processes run forever.

## 22. Bash: `wait`, `$!`, and `kill` Apply Only to Your Owned Children

In Bash, `$!` after a background command gives the PID/job of the most recent background launch:

```bash
sleep 2 &
child_pid=$!

wait "$child_pid"
rc=$?
printf 'Child exit: %s\n' "$rc"
```

`wait` has no built-in timeout just because it takes a PID. This snippet only illustrates **waiting for a shell-spawned child process** and capturing its exit code; it requires no `kill`.

On Ctrl+C, whether a signal hits the foreground process group or specific processes **depends on the shell, terminal, job control, and how the launcher created processes**. Never assume `kill "$child_pid"` always stops descendants.

Avoid patterns like "`ps | grep | awk | xargs kill`" to stop jobs by **generic name**: it easily hits someone else's processes. Use handles/PIDs retained by the launcher and owned group/job mechanisms.

## 23. Graceful Shutdown Requires a Cooperative Protocol

For tools **you design**, you can support:

- `SIGTERM` on POSIX with a handler setting `stop_requested`.
- Closing `stdin` to signal **EOF** when the protocol permits.
- Sending a `{"command":"shutdown"}` message over a dedicated pipe/socket.
- Canceling in-flight application tasks via cancellation tokens.
- For servers: stop accepting new work, let active requests drain up to a limit, flush logs, and exit.

Example contract:

```text
Parent sends cancellation request
Child acknowledges within 500 ms (if responsive)
Child stops accepting new work
Child flushes and exits within grace budget
Parent force terminates if child does not exit
```

Timings here are **illustrative design choices**. If a child has no handler, `SIGTERM` on POSIX may kill it immediately by default; on Windows, `TerminateProcess` has no "please clean up gracefully" semantics.

For operations with external side effects, never auto-retry after timeout without checking **idempotency** and prior task status.

## 24. Windows: Do Not Apply the Unix Signal Model Mechanically

Windows uses its own mechanisms:

- **Process handle:** OS object used to wait on a process and perform authorized actions.
- **`TerminateProcess`:** instructs the OS to end a process; normally skips application-level cooperative shutdown handlers.
- **Console control events** such as `CTRL_C_EVENT`, `CTRL_BREAK_EVENT`: apply under specific console/process-group conditions, unlike POSIX `SIGTERM`.
- **Job Objects:** group processes and enforce limits; depending on configuration, can terminate processes in the job when the last job handle closes.
- **Service Control Manager:** mechanism to request stops for Windows Services instead of killing PIDs when cooperative shutdown is needed.

On Windows, **Python's `SIGTERM` is not a real POSIX signal**; `Popen.terminate()`/`kill()` usually terminate the process directly. Therefore, POSIX's "send TERM → wait for handler → send KILL" pattern **has no direct equivalent guarantee** on Windows.

For tools you build, create an **IPC cancellation protocol** or dedicated stop APIs (services, console apps with proper handlers). Without a cooperative protocol, forced termination must be paired with recovery logic.

## 25. PowerShell: `Start-Process` and `WaitForExit(milliseconds)`

Safe timeout test example spawning a **PowerShell child that only sleeps**:

```powershell
$exe = (Get-Process -Id $PID).Path
$child = Start-Process -FilePath $exe `
    -ArgumentList '-NoProfile -Command "Start-Sleep -Seconds 20"' `
    -PassThru -ErrorAction Stop

try {
    if ($child.WaitForExit(3000)) {
        Write-Output ("COMPLETED: exit={0}" -f $child.ExitCode)
    }
    else {
        Write-Warning 'TIMED_OUT after 3 seconds'
        try {
            if (-not $child.HasExited) {
                $child.Kill()
            }
        }
        catch [System.InvalidOperationException] {
            # Child exited between check and Kill.
        }

        if (-not $child.WaitForExit(2000)) {
            throw 'Could not confirm child exited'
        }
    }
}
finally {
    $child.Dispose()
}
```

`WaitForExit(3000)` takes **milliseconds** and returns a boolean: `True` if the direct child exited before timeout, `False` if time expired. **It does not kill the child automatically.** The `else` branch explicitly stops the process spawned by this script.

Limitations:

- This is a **direct-child demo**, not a full solution for children spawning descendants.
- `Kill()` on Windows is normally forceful. Use a separate protocol for graceful shutdown.
- If the child exits mid-check, `Kill()` can throw a race exception; real code must also handle permissions and OS errors.
- Cleanup within 2 seconds is not guaranteed; the failure branch must report the error and handle lifecycle.
- Read `ExitCode` only after confirming the process exited.

`Start-Process -PassThru` returns a `Process` object for tracking. When done, **dispose the handle**; if large `stdout`/`stderr` capture is needed, add safe stream-reading logic.

## 26. `Wait-Process -Timeout` Is Not a Kill Policy on Its Own

PowerShell offers `Wait-Process` with `-Timeout` in supported versions. However, **timing out on the wait does not mean the OS stopped the target process**.

Example:

```powershell
# Illustrative pattern only; use the PID of the child you just created.
# Wait-Process -Id $child.Id -Timeout 3
```

To enforce "stop child after 3 seconds", the application must **perform an explicit stop step**, handle races where the child exited during the check, and confirm exit status.

`Stop-Process` can also impact other users if aimed carelessly; **never run `Get-Process -Name powershell | Stop-Process`** in demos because it can kill unrelated PowerShell sessions.

Note also: `Start-Process -Wait` waits per the PowerShell version's contract and may include descendants in some environments, yet **it is not a timeout parameter and does not replace a cancellation policy**. Consult exact runtime/API docs and test when strict control is needed.

## 27. CMD: `timeout /t` Just Sleeps, Not a Child Deadline

In Windows CMD:

```bat
timeout /t 5 /nobreak >nul
```

this command **waits roughly 5 seconds** and returns; it does not monitor or cancel a running child process.

Comparing two identically named utilities:

| Tool | Purpose |
| --- | --- |
| Windows `timeout /t 5` | Pauses CMD for a duration; does not kill children |
| GNU coreutils `timeout 5s command` | Wrapper running a command with a deadline and signal policy |

Do not paste GNU's `timeout --kill-after=...` into `cmd.exe` expecting Windows to understand it. In PowerShell on Windows, `timeout` can also resolve to an external executable via `PATH` and machine setup; check `Get-Command timeout` and use explicit tool paths when reliability matters.

Pure CMD has no built-in replacement for a timeout/process-tree supervisor. When needed, use your calling language's APIs or a clearly managed supervisor tool.

## 28. Windows `taskkill`: Stop Only the Tree Owned by the Test Job

Windows includes the `taskkill` utility:

```bat
rem Syntax illustration only; NEVER substitute an arbitrary PID for <YOUR_CHILD_PID>.
rem taskkill /PID <YOUR_CHILD_PID> /T /F
```

- `/PID` selects the PID.
- `/T` asks to stop the target process and child processes identified by the tool.
- `/F` requests forceful termination.

`taskkill /T /F` **is not guaranteed to stop every descendant in every situation**: a process may have already exited, PIDs get reused, a descendant may have broken out of the observed relationship, or processes may belong to different accounts/privileges.

Specifically, **never use `/IM python.exe`, `/IM node.exe`, or generic tool names** in exercises: it can kill other users' apps or workers. A good supervisor retains **handles and IDs of processes it spawned itself**, applies OS policy when needed, and verifies exit.

## 29. Windows Job Objects and Process-Tree Ownership

Windows applications managing multiple children can use **Job Objects** to group processes and enforce limits. A commonly cited flag is `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, allowing the OS to terminate processes in the job when **the last job handle closes** under applicable conditions.

This helps manage a tool's **process tree**:

```text
Supervisor holds job handle
      |
      +-- child A in job
      |     +-- grandchild in job
      +-- child B in job

Supervisor exits / last job handle closes
      -> job policy can terminate members
```

However, Job Objects carry **platform and permission details**: assignment timing, processes already in another job, nested jobs, breakaway capabilities, un-assigned children, cleanup ordering, and OS privileges. **Never assume PowerShell `Kill()` automatically creates a Job Object.**

When strict descendant containment is needed on Windows, use a library/supervisor with proper Windows Job Object support and **test cases where the child spawns helpers or exits early**. This section does not require writing P/Invoke code or modifying system permissions.

## 30. Console Ctrl+C on Windows Is Not Equivalent to Force Kill

When a user presses Ctrl+C in a console, Windows delivers a **console control event**. Console apps can handle the event under supported conditions and shut down cooperatively.

Python on Windows supports constants like `signal.CTRL_BREAK_EVENT` for processes created with appropriate console process group flags such as `CREATE_NEW_PROCESS_GROUP`, yet this **is not guaranteed to work across all terminals, process types, or CI environments**.

Never equate:

```text
Ctrl+C == Unix SIGTERM == Windows Popen.terminate()
```

These three mechanisms differ. If a CLI requires cross-platform graceful cancellation, design **an explicit protocol, OS-specific handlers, and test on the exact terminal/runner**. For GUI apps or Windows Services, never assume console events are a viable shutdown channel.

## 31. Node.js `execFile` and Timeout Options

In Node.js, `child_process.execFile` can run an executable directly without a shell by default in supported environments. Example spawning **only a sleeping Node child**:

```javascript
const { execFile } = require("node:child_process");

execFile(
  process.execPath,
  ["-e", "setTimeout(() => {}, 20000)"],
  {
    timeout: 3000,
    killSignal: "SIGTERM",
    maxBuffer: 1024 * 1024,
  },
  (error, stdout, stderr) => {
    if (error) {
      console.error("Child failed or timed out:", {
        code: error.code,
        signal: error.signal,
        killed: error.killed,
      });
      return;
    }
    console.log("COMPLETED, stdout bytes:", Buffer.byteLength(stdout));
  },
);
```

`timeout` here is in **milliseconds**, and `maxBuffer` caps data buffered by `execFile`. On timeout, the runtime sends `killSignal` to the **direct child**; exact mechanics and callback timing differ by OS. **Never infer that the entire process tree or side effects were cleaned up.**

Passing `killSignal: "SIGTERM"` on Windows **does not produce a Linux-style POSIX signal with a `SIGTERM` handler**. When Windows programs need cooperative shutdown, design a protocol or use appropriate control events.

`execFile` suits relatively small bounded outputs. When large streams are required, `spawn` with `stdout`/`stderr` reading and proper backpressure is usually the better choice.

## 32. Node.js `spawn`: Managing Streams and Exit Events

A short Node.js pattern:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  process.execPath,
  ["-e", "console.log('done')"],
  { stdio: ["ignore", "pipe", "pipe"] },
);

child.stdout.setEncoding("utf8");
child.stderr.setEncoding("utf8");

child.stdout.on("data", (chunk) => {
  process.stdout.write(chunk);
});

child.stderr.on("data", (chunk) => {
  process.stderr.write(chunk);
});

child.on("error", (error) => {
  console.error("SPAWN/PROCESS ERROR:", error.message);
});

child.on("close", (code, signal) => {
  console.error("CLOSED:", { code, signal });
});
```

`close` signals the child finished and stdio streams closed per Node contract; `exit` fires when the process terminates and can precede stream closure. Never rely solely on `exit` to assume all output bytes were consumed.

This is an **unbounded-byte stream example**. With real data, never write large streams to `stdout` without handling backpressure, never ignore `stderr`, and never emit JSONL on the same channel as logs unless allowed by contract.

## 33. Node.js `AbortController`: Cancellation Must Be Supported by the API

In Node.js versions supporting `AbortSignal` on `spawn`, you can write:

```javascript
const { spawn } = require("node:child_process");

const controller = new AbortController();
const child = spawn(
  process.execPath,
  ["-e", "setTimeout(() => {}, 20000)"],
  {
    signal: controller.signal,
    stdio: ["ignore", "pipe", "pipe"],
  },
);

child.stdout.resume();
child.stderr.resume();

const timer = setTimeout(() => controller.abort(), 3000);
child.on("error", (err) => {
  console.error("Child error/cancellation:", err.name);
});
child.on("close", (code, signal) => {
  clearTimeout(timer);
  console.error("CLOSED:", { code, signal });
});
```

On supporting Node.js versions, aborting triggers a stop request to the **direct child** and an associated `AbortError` event. Yet **`AbortSignal` is not a cross-platform process-tree killer**. Nor does it roll back files, databases, or sent requests.

When integrating into servers/CI, link request/app signals to **real deadlines**, avoiding aborting a shared process serving unrelated requests.

## 34. `shell=True` or Calling via Shell Increases Process Count and Risk

Compare in Python:

```python
import subprocess

# Direct argv call:
subprocess.run(["python", "--version"], check=False)

# Discouraged when command contains untrusted input:
# subprocess.run("python --version", shell=True)
```

With `shell=True`, the app typically spawns an **intermediate shell**, which then spawns the actual command. A timeout may kill the **shell wrapper** without guaranteeing the underlying executable stops.

Simultaneously, concatenating user input into a command string risks **shell injection**. A filename containing `;`, `&`, `|`, quotes, or `$` can be interpreted as shell syntax instead of an intact argument.

Whenever possible, use:

- Verified **executable path**.
- Separate **argument list/`argv`**.
- API-passed **`cwd` and environment** instead of concatenating `cd ... && export ...`.
- **Process groups/jobs** if the tool spawns descendants needing management.

`shell=False` does not magically eliminate all risks: the command can still receive dangerous arguments under **the tool's own syntax**, or load untrusted files/configs.

## 35. `stdin` Can Also Make a Child Wait Forever

A child trying to read `stdin` may never finish if the parent **keeps the input pipe open** without sending data or EOF.

Example:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; print(len(sys.stdin.read()))"],
    input="",
    text=True,
    capture_output=True,
    timeout=5,
)
print(result.stdout.strip())
```

`subprocess.run(input="")` feeds `stdin` and **closes the write end** per API so the child sees EOF and exits. When using `Popen` with `stdin=PIPE`, you must **close `stdin` after sending** or use `communicate(input=...)`.

For REPLs or long-lived services, `stdin` need not close per request; instead define **message framing, cancellation, and shutdown protocols**. Never use timeouts to paper over a protocol lacking message-end markers.

## 36. `stdout` EOF Can Arrive Later Than Direct Child Exit

A parent reading `stdout` until EOF:

```text
parent reads stdout pipe
    |
    +-- child A writes and exits
          |
          +-- grandchild B inherits stdout write handle
                -> B still alive, pipe still has no EOF
```

Because the OS tracks pipes by **open write-handle count**, the parent may keep waiting until B closes its handle/descriptor even though A exited. This is why `communicate()` can **block after the direct child already died**.

Fixes depending on the tool:

- Restrict handle inheritance when spawning children/grandchildren.
- Never let background daemons inherit short-lived CLI `stdout`/`stderr` unnecessarily.
- Manage sessions/process groups or Windows Job Objects properly.
- Apply separate deadlines to **stream draining** and cleanup, not only to the main process.
- If a process is found still holding the pipe, report incomplete cleanup rather than success.

**Never close the read end immediately just to "let the process finish"** without understanding consequences: the child may hit broken pipe, lose logs, or fail its final write.

## 37. Case Study: CI Tests Hanging on Full `stdout`/`stderr`

**Context:** a CI runner launches a test runner, redirects both `stdout` and `stderr` to pipes, and calls `wait` before reading logs. The test runner prints thousands of lines to `stderr` and stalls.

**Likely cause:** the child blocked on a full pipe while CI waited for child exit. Raising the timeout to 30 minutes **does not fix the deadlock**, only delays failure.

**Design fix:**

1. Use `communicate` or read `stdout`/`stderr` **concurrently**.
2. Cap log volume and avoid holding huge output in RAM.
3. Enforce an overall test-job timeout, then stop processes strictly within owned scope.
4. Once the child exits, capture the exit code and valid bounded log bytes.
5. Distinguish **test failed**, **test timed out**, **log exceeded limit**, and **infrastructure error**.

Never blindly set `stderr=STDOUT` if `stdout` carries machine-readable streams (JSONL, JUnit XML, or other protocols), as interleaved logs corrupt the payload.

## 38. Case Study: User Clicks Cancel Yet Compiler Keeps Running

**Context:** a GUI app calls `sh -c "build-tool ..."`. The user clicks Cancel; the app cancels the Future representing the call, yet the compiler keeps burning CPU.

**Cause:** Future cancellation **does not automatically terminate OS processes**. Killing only the intermediate shell can still leave the compiler running as a descendant.

**Fix direction:**

1. Skip the intermediate shell when a direct `argv` API is available.
2. Create an **isolated process group/session** on POSIX, or process ownership/Job Object on Windows when needed.
3. On Cancel, send a cooperative shutdown request if supported by the tool.
4. If unresponsive after the grace budget, force terminate **the owned managed group**.
5. Wait for exit, drain/close pipes, and return `CANCELLED`, never `COMPLETED`.

Never kill all processes named `compiler`: that can kill other users' jobs or unrelated parallel builds.

## 39. Case Study: Application Timeouts and Network Timeouts Are Two Separate Layers

**Context:** a Python app invokes a CLI that downloads data. The app sets `subprocess.run(timeout=10)`, while the CLI performs 60-second network retries.

A sound policy **allocates time budgets**:

```text
Overall deadline: 30s
  CLI connect timeout: 3s
  CLI read timeout: 8s
  Max retries: 2, with bounded backoff
  Parent process timeout: remaining budget
  Termination grace: budgeted separately
```

If parent timeout hits mid-request after sending to a server, killing the CLI **does not guarantee the server-side request was canceled**. External tasks may keep running or already finish.

Therefore you need:

- Idempotency keys or request IDs where supported by the API.
- Result status queries after timeouts.
- Bounded retries and **never auto-retrying non-idempotent operations**.
- Recording `UNKNOWN_AFTER_TIMEOUT` when external state cannot be verified.

**Process timeouts only bound client-side observation time**, not distributed transactional rollbacks.

## 40. Case Study: Windows CMD `timeout /t` Does Not Stop Work

**Context:** a script writes:

```bat
@echo off
rem The command below ONLY waits 5 seconds; it does not control child processes:
timeout /t 5 /nobreak >nul
echo After delay
```

The author mistook this for a deadline on a compiler launched elsewhere. If the compiler runs in the background, `timeout /t` only pauses CMD—it never tells the OS to stop the compiler.

**Fix:** move responsibility to an application or supervisor owning the process handle/job, such as PowerShell/.NET Process APIs, a runtime subprocess API, or a scheduler with job-level timeouts. Contracts must distinguish **delay** from **cancel/terminate**.

If `taskkill /T /F` is used as a controlled measure, target only PIDs **created by that task** with guards against PID reuse/wrong jobs. In professional systems, prefer proven OS job/process management.

## 41. Case Study: Child Exited Yet Parent Still Awaits EOF

**Context:** a shell wrapper spawns a background worker that **inherits the `stdout` pipe**, then the shell exits. The parent waits for `stdout` EOF to finish, yet EOF never comes.

The cause is **an open write handle in the worker**, not an un-exited direct child.

Solution:

1. Track **processes still holding pipe handles/descriptors**, not just the shell PID.
2. If a worker is meant to outlive the call, **do not let it inherit short-lived streams** unless designed for it.
3. For job-scoped children, manage and terminate via process group/job.
4. Put a deadline on stream draining; never wait forever for EOF.
5. Flag if logs were truncated during cleanup rather than claiming complete output.

`waitpid` or `WaitForExit` speaks only to the direct child; **it does not resolve descriptors held by descendants**.

## 42. Case Study: Force Kill Leaves Incomplete Result Files

**Context:** a converter writes directly to `result.json` and gets killed mid-write. The file now exists with partial JSON.

**Design fix for tools you control:**

1. Write to a **fresh temporary file** on the same filesystem when appropriate.
2. Validate structure and flush/close the file.
3. Only upon success, **publish via rename/replace** per target filesystem atomicity conditions.
4. On cancel/timeout, remove the temporary file during cleanup if safe; retain logs/diagnostics per policy.
5. Consumers check **exit code and published file**; never treat file existence alone as proof of success.

`rename` **is not an absolute transaction on every filesystem/network share**; test on real artifact storage. If the tool mutates databases, cloud APIs, or external files, use separate transactions/idempotency/reconciliation.

## 43. Case Study: 20 Requests Cancel One Shared Worker

**Context:** a server uses **one long-lived subprocess** serving multiple requests. Request A cancels, and code calls `process.kill()` directly.

Consequence: requests B–T also fail even though they haven't timed out.

**Design fix:** separate **request cancellation** from **worker process lifecycle**:

- Cancel individual message/request IDs if the worker's protocol supports it.
- Kill the worker only when unhealthy or unsafe to reuse, per **pool-wide policy**.
- Isolate workers per job when strong isolation is required.
- Cap concurrency, queue depth, and memory.
- Report failure to impacted requests without silently retrying non-idempotent work.

Timeouts must live at the **right abstraction layer**: user calls, jobs, processes, and whole services can all have distinct deadlines.

## 44. Race Condition: Child Exits Right as the Deadline Hits

Between these operations, races occur:

```text
T0: parent checks child.HasExited == false
T1: child exits cleanly on its own
T2: timer expires and callback calls Kill()
T3: Kill() reports process already exited
```

Never conclude the OS is unstable because `Kill()` reported "process already exited". That is a **normal race** between two concurrent events.

Solution:

1. Use proper process handles and wait APIs.
2. Define **state transitions** and which event wins when completion and cancellation collide.
3. When kill hits a race, check `HasExited`/wait instead of retrying kills by arbitrary PIDs.
4. Report `COMPLETED` only if the contract allows and **outputs passed validation**, not just because the process exited right on time.
5. Record monotonic timestamps for reconciliation instead of comparing unsynchronized wall clocks.

A simplified state machine:

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running: spawn success
    Starting --> StartFailed: spawn error
    Running --> Completed: observed exit and validated output
    Running --> Cancelling: cancellation or deadline
    Cancelling --> Stopped: confirmed exit
    Cancelling --> CleanupFailed: could not confirm
    Completed --> [*]
    StartFailed --> [*]
    Stopped --> [*]
    CleanupFailed --> [*]
```

**Timeout or cancel** is the stop reason; **exit code** is the child's observed outcome. Reports should preserve both rather than forcing an exit code to replace the whole context.

## 45. Designing a Tool-Calling API: What Should It Expose?

A process-invocation helper might take parameters:

```text
run_tool(
    executable: trusted absolute path,
    args: list[str],
    cwd: explicit directory,
    env: selected process environment,
    deadline: monotonic deadline,
    stdout_limit_bytes: integer,
    stderr_limit_bytes: integer,
    cancellation_token: optional,
    graceful_shutdown_budget: duration,
    cleanup_policy: direct child / group / job,
) -> Result
```

`Result` should include:

| Field | Purpose |
| --- | --- |
| `status` | `Completed`, `Timeout`, `Cancelled`, `StartFailed`, `Nonzero`, `CleanupFailed`... |
| `exit_code` | Child code when available; never fabricated if not exited |
| `elapsed_ms` | Observed measured duration |
| `stdout` / `stderr` | Data/logs per contract and limits |
| `stdout_truncated` | Whether data was truncated when hitting limits |
| `timeout_requested` | Applied budget/timeout |
| `termination_attempted` | Whether stop/force-kill was attempted |
| `cleanup_confirmed` | Whether direct child/group stop was confirmed per policy |
| `operation_id` | Non-sensitive ID for correlation/retries |

This is a **design contract**, not a built-in API across all languages. Protect logs: command lines and environments may carry secrets, so never serialize raw `argv`/`env` without redacting sensitive values.

## 46. Defining Layered Deadlines: Request, Process, and Job

Example API app invoking three tools:

```text
HTTP request deadline: 60s
    |
    +-- validate inputs: 2s
    +-- CLI A: max timeout 10s
    +-- CLI B: max timeout 20s
    +-- CLI C: timeout = min(15s, remaining request time)
    +-- child cleanup within remaining budget
```

When a client cancels the HTTP request, the app must decide whether **the job must cancel** or was handed off to an independent background queue. Never share one cancellation token without understanding job **ownership**.

If the executor queues jobs, queue wait time must also count toward **overall deadlines**, not just time after child execution begins.

If retrying:

- Never reset the full deadline on every attempt.
- Use bounded backoff and check remaining budget.
- Retry only safe/idempotent operations or ones with reconciliation.
- If insufficient time remains for spawn + run + cleanup, **fail early** instead of launching a child guaranteed not to finish.

## 47. Checklist Before Deploying Timeouts and Cancellation to CI

1. **Interpreter/executable:** verify path, version, and process creation; any intermediate shell?
2. **Arguments:** pass separate `argv`; never concatenate untrusted input into a command string.
3. **Ownership:** which processes were created by the job? Any grandchildren/daemons?
4. **Timeout:** relative timeout or overall deadline? Correct seconds/milliseconds units?
5. **Monotonic clock:** measure elapsed time with an appropriate clock unaffected by wall-clock shifts.
6. **Startup:** distinguish spawn failures from execution timeouts?
7. **Streams:** `stdin` closed/formatted properly, `stdout` and `stderr` drained concurrently?
8. **Limits:** caps on output bytes, memory, file size, and process count?
9. **Cancellation:** does user cancel propagate to the OS process or only cancel waiting?
10. **Graceful:** does the tool support cooperative shutdown protocols or signal handlers?
11. **Escalation:** after grace, what is the force-terminate policy on Windows/POSIX?
12. **Descendants:** process group, cgroup, Job Object, or supervisor tracking the whole job?
13. **Wait/cleanup:** confirmed process exited, closed pipes/handles, and reaped children?
14. **Races:** child exits right as timer fires; handles "process already exited"?
15. **Partial output:** incomplete data never mistaken for success? Atomic artifact publishing needed?
16. **Exit status:** returns child's real code when completed; timeout/cancel/start failures reported distinctly?
17. **SLO:** budget accounts for spawn, pipe draining, and cleanup inside overall time?
18. **Privileges:** never kills un-owned processes; never uses arbitrary PID lists or generic process names.
19. **External effects:** external/cloud/DB requests use idempotency keys or status reconciliation?
20. **Security:** never logs sensitive tokens/`argv` or unauthorized output.
21. **Testing:** success, nonzero, timeout, cancel, child ignoring TERM, child spawning descendants, huge `stdout`, huge `stderr`, blocking `stdin`, Windows/Unix.
22. **Runner:** does the CI job-level timeout actually stop the job/process tree per runner docs?

A script invoked under `timeout` **is not production-ready** if tested only with a 20-second `sleep`. Verify **which processes stay alive after timeout**, file/output states, and what errors callers receive.

## 48. Practice Exercises

Exercises use **children you spawn yourself in a test environment**, such as `python -c "import time; time.sleep(20)"`. Never run kills by generic process name or target PIDs outside your own job. For POSIX/Windows exercises, run only on the matching platform with proper permissions.

**Exercise 1 — Definitions.** Distinguish relative timeout from absolute deadline. Given three steps taking 12, 9, and 15 seconds, with a 30-second total deadline, how much budget remains for the final step?

**Exercise 2 — Monotonic clock.** Explain why using wall clock `datetime.now()` to measure duration can fail if system time shifts. Write pseudocode using `time.monotonic()`.

**Exercise 3 — Cancellation vs. termination.** A user clicks Cancel in a GUI. Why does canceling a Future not prove the external process exited?

**Exercise 4 — Four states.** Classify: missing executable, child exits code 2, child sleeps past budget, user requests cancel, child completes code 0. Assign statuses and error metadata.

**Exercise 5 — Graceful shutdown.** Design a sequence requesting cooperative stop, waiting a grace period, and force terminating on expiry. Why must you confirm the process exited?

**Exercise 6 — Parent/child/grandchild.** Sketch a process tree with one parent, one shell child, and two grandchildren. If you kill only the shell, what may keep running?

**Exercise 7 — Pipe deadlock.** Describe a parent calling `wait` before reading `stdout` while the child writes heavy output. Why does increasing the timeout fail to solve the root cause?

**Exercise 8 — Two streams.** Parent reads `stdout.read()` to EOF before reading `stderr`. If the child writes heavy `stderr`, what can happen? Propose a safe reading strategy.

**Exercise 9 — Output memory.** A child emits 200 MB of logs in two seconds. Why does `capture_output=True, timeout=3` fail to protect RAM?

**Exercise 10 — Python `run`.** Run `subprocess.run(timeout=3)` with a child running `sleep(20)`. Catch `TimeoutExpired` and explain whether Python cleans up the direct child.

**Exercise 11 — Python `returncode`.** Create a Python child calling `sys.exit(3)`. Compare `check=False` and `check=True`. Which raises `CalledProcessError`?

**Exercise 12 — `Popen.communicate`.** In the `Popen.communicate(timeout=3)` example, what happens if code catches `TimeoutExpired` and returns without `kill`/`wait`?

**Exercise 13 — API differences.** Compare `Popen.wait(timeout)`, `Popen.communicate(timeout)`, and `subprocess.run(timeout)`. Which stops the direct child automatically on expiry per contract?

**Exercise 14 — `SIGTERM`.** On POSIX, distinguish `SIGINT`, `SIGTERM`, and `SIGKILL`. Why can a signal need a grace period, and why does `SIGKILL` skip cleanup handlers?

**Exercise 15 — Process groups.** Explain the role of `start_new_session=True` and `os.killpg` in the Python POSIX pattern. Why never pass a user-supplied PGID?

**Exercise 16 — GNU `timeout`.** If GNU coreutils is present, test `timeout --signal=TERM --kill-after=2s 5s sleep 20`. Record the exit status and contrast it with `sleep` exiting normally.

**Exercise 17 — Bash `wait`.** Run `sleep 2 &`, save `$!`, and call `wait "$child_pid"`. Explain why `wait` has no built-in timeout and why you shouldn't kill all `sleep` processes by name.

**Exercise 18 — Grace protocol.** Design a JSON message `{"command":"cancel","job_id":"demo"}` for a worker you own. Define acknowledgment, log flushing, and when the parent force-terminates.

**Exercise 19 — Windows Process API.** In a test Windows PowerShell session, launch a PowerShell child running `Start-Sleep -Seconds 20`, call `WaitForExit(3000)`, then call `Kill` only on your created child if still running. Why call `Dispose()`?

**Exercise 20 — `Wait-Process`.** Explain why `Wait-Process -Timeout 3` does not replace a supervisor's terminate-and-wait logic.

**Exercise 21 — CMD `timeout`.** Compare Windows `timeout /t 5 /nobreak` with GNU coreutils `timeout 5s command`. Which only delays and which bounds a command's duration?

**Exercise 22 — `taskkill`.** Explain `/PID`, `/T`, and `/F`. Why must exercises never run `taskkill /IM python.exe /F` on multi-user machines?

**Exercise 23 — Job Objects.** Explain when `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` helps a Windows supervisor and list at least two limitations of the mechanism.

**Exercise 24 — Ctrl+C.** Compare Ctrl+C in a Windows terminal, POSIX `SIGINT`, and `Popen.terminate()` on Windows. Why can't you assume all of them are graceful?

**Exercise 25 — Node `execFile`.** Test the `execFile` example with `timeout`, `killSignal`, and `maxBuffer`. Why must output caps and timeouts be designed separately?

**Exercise 26 — Node streams.** Use `spawn` with `stdout`/`stderr`, attaching `data` and `close` listeners. How do `exit` and `close` differ regarding output collection?

**Exercise 27 — `AbortSignal`.** A Node request aborts. Explain the conditions under which `AbortSignal` affects the child and its limits when the child spawns grandchildren.

**Exercise 28 — Intermediate shell.** Compare `subprocess.run(["tool", "arg"])` with `subprocess.run("tool arg", shell=True)`. Describe the impact on process trees and shell injection risk.

**Exercise 29 — `stdin`/EOF.** Write a Python child reading `sys.stdin.read()` to EOF. Compare closing `stdin` from the parent vs. leaving the pipe open with no data.

**Exercise 30 — Grandchild holds `stdout`.** Diagram a direct child exiting while a grandchild still holds the `stdout` write descriptor. Why can `communicate()` or reading to EOF still wait?

**Exercise 31 — CI deadlock.** A test runner prints 500 MB of `stderr`; CI reads only `stdout`. Design streaming/log-limit/timeout/error policies to avoid deadlocks and OOM.

**Exercise 32 — Side effects.** A tool sends a cloud resource-creation request and times out. Why not auto-retry indefinitely? Propose idempotency keys or status checks before retrying.

**Exercise 33 — Atomic output.** A converter can be killed while writing `result.json`. Design temp-file writing, validation, publishing, and timeout handling.

**Exercise 34 — Total deadline.** A request has 30 seconds; validation takes 4 seconds and tool A takes 15 seconds. Tool B has its own 20-second timeout. Calculate remaining budget and plan shutdown/cleanup margins.

**Exercise 35 — Comprehensive design.** Specify a cross-platform `run_external_tool` taking executable path, `argv`, `cwd`, `env`, deadline, cancellation token, `stdout`/`stderr` byte caps, and cleanup policy. Build a test suite covering success, spawn failure, nonzero exit, timeout, Ctrl+C/user cancel, uncooperative children, descendants, full pipes, `stdin` awaiting EOF, race of child exiting on deadline, partial output, and CI cancellation. Never kill any PID outside test processes spawned by the suite itself.

## 49. Key Takeaways

- **Timeout is a wait duration; deadline is an overall task limit.** Multi-step workflows must pass remaining budget instead of resetting timers at each step.
- **Cancellation is a request**, never proof a process exited; termination and force kill are separate stages with different cleanup consequences.
- **Waiting for a process and reading `stdout`/`stderr` can depend on each other.** Full pipes or `stdin`/EOF waits can stall both parent and child.
- **Read both `stdout` and `stderr`**, with byte/memory caps. `capture_output` and `communicate` do not protect against infinite output or descendants holding pipes.
- **Python `subprocess.run(timeout)` cleans up the direct child on timeout**, whereas `Popen.wait(timeout)` and `Popen.communicate(timeout)` do not auto-kill the child.
- **POSIX `SIGTERM` requests stopping; `SIGKILL` forces it**, yet stopping the whole process tree requires an appropriate group/supervisor; descendants can still leave groups.
- **Windows uses process handles, `TerminateProcess`, and Job Objects**, with no one-to-one mapping from Unix `SIGTERM`/`SIGKILL`.
- **.NET/PowerShell `WaitForExit(timeout)` only waits.** On expiry, the app must explicitly issue stop requests, handle races, and confirm child exit.
- **Windows CMD `timeout /t` only pauses the shell** without bounding another process; GNU `timeout` is a wrapper with its own contract and is absent on some POSIX installs.
- **`taskkill` must target only your job's children**, never generic process names on shared hosts.
- **Node.js `execFile`, `spawn`, and `AbortSignal` have specific policies**; aborts/timeouts do not guarantee grandchildren stopped or side effects rolled back.
- **Use explicit executables and `argv`**, avoiding intermediate shells; timeouts never make untrusted command strings safe.
- **Prefer cooperative graceful protocols before force kill where supported** with an explicit grace budget; then clean up/reap/close handles per platform.
- **Never treat a file's existence or a `"done"` log as success** if the tool timed out; verify exit code, output validation, and intentional publish/rollback.
- **For external/cloud/DB calls, client timeouts do not guarantee server cancellation.** Use idempotency, operation IDs, and reconciliation.
- **Outcomes must distinguish `COMPLETED`, `EXIT_NONZERO`, `TIMED_OUT`, `CANCELLED`, `START_FAILED`, and `CLEANUP_FAILED`**; log both stop reason and observed status.
- **Production hardening requires testing failure modes**, including full pipes, descendants, unclosed `stdin`, spawn failures, large output, races, RAM caps, and cleanup timing.

Mastering **timeouts and child process cancellation** lets you call external tools without leaving UIs, backends, or CI hung indefinitely. A reliable design goes beyond setting a timer: it accounts for **who owns each process**, **which streams must be drained**, **which permissions are needed to stop work**, **what partial results may remain**, and **when sufficient evidence exists to report a task completed or canceled**.
