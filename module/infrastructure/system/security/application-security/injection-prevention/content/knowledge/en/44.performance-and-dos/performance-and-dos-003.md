# Command timeout: limiting command execution time to protect performance and reduce DoS risk

## Learning objectives

After this lesson, learners will be able to:

1. Explain **command timeout** as a time limit on an external process/command invocation; distinguish it from HTTP timeout, CPU limit, idle timeout, and overall job deadline.
2. Describe how a hung command holding resources, spawning excessive child processes, or failing to terminate can cause **Denial of Service (DoS)** even without command injection.
3. Compute **deadlines/budgets** using a monotonic clock, inheriting limits from the parent request/job and reserving time for cleanup.
4. Distinguish between **deadline expiry**, **termination request**, **forced termination**, **process reaping**, and **confirming no lingering descendants or side effects**.
5. Correctly apply the semantics of Python `subprocess.run`/`Popen`/`asyncio`, Node.js `execFile`/`spawn`, Java `Process`, and Go `exec.CommandContext`.
6. Identify **pipe deadlock**, unbounded stdout/stderr, descendant process spawning, orphan processes, and races during timeout/cancellation.
7. Combine timeouts with **fixed executable + structured argv**, option allowlists, sandboxing, CPU/memory/PID/FD/output quotas, network egress controls, and least privilege.
8. Design **cancel, retry, idempotency, and cleanup** states across web requests, queue workers, async jobs, and CLIs calling external services.
9. Write tests using **mock commands/synthetic fixtures** to prove timeouts are enforced, child processes are not orphaned, output is bounded, and other requests remain served.
10. Build metrics, alerts, and runbooks to distinguish command timeouts caused by normal load, app bugs, dependency outages, misconfigurations, or suspicious behavior.

The **Command timeout** lesson belongs to the **Performance and DoS** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defense. Here, the focus is on **bounding process/command work within a time budget** and protecting the system from resource exhaustion, while clarifying that timeouts **do not fix injection bugs**.

> **Principle:** A well-controlled command must have a **maximum duration, resource limits, least privilege, a cancel/cleanup policy, and measurable evidence that after the deadline it stops holding resources or producing unintended effects**.

## 1. What is a command timeout?

A **command** in this lesson is an executable/process spawned by an application to perform work such as PDF conversion, image resizing, metadata inspection, running an analyzer, or invoking an internal tool. A **command timeout** is the maximum time a single command invocation is permitted to run; once exceeded, the system stops waiting indefinitely and triggers its termination, reaping, and status-reporting policy.

Example:

~~~text
User uploads file
  -> API validates input and authorization
  -> worker invokes converter --input <server-owned path>
  -> command runs under time and resource budget
  -> result validated and stored
  -> worker reports success/failure/cancel
~~~

If the converter hangs due to a malformed file or unexpected I/O, the worker must **cap execution time and reclaim resources**. Otherwise, hundreds of jobs can accumulate processes, file descriptors, memory, and CPU, rendering the application unable to serve other requests.

**Note:** An HTTP client timeout to the worker only makes the caller stop waiting; it does **not automatically** stop a command the worker has already spawned.

## 2. Why does command timeout belong to Performance and DoS?

A command can cause DoS in multiple ways:

- **Hang:** never terminates, tying up a worker slot.
- **CPU-bound:** saturates one or more CPU cores.
- **Memory-heavy:** file decompression or processing exhausts RAM.
- **Process explosion:** a single command spawns many descendants.
- **Pipe backpressure:** writing so much stdout/stderr that pipes stall if unread.
- **I/O wait:** stuck on disk, NFS, network, or an external service.
- **Lock/resource contention:** holding file locks, DB locks, or temp files.
- **Output explosion:** producing massive logs, intermediate files, or artifacts.
- **Retry amplification:** a timed-out job is retried while the old process keeps running.

Timeouts **bound how long resources are held**, but do not inherently cap CPU/RAM/PID consumption **before** expiry. Pair timeouts with **cgroups/Job Objects, quotas, backpressure, and concurrency controls**.

## 3. Relationship between command injection and command timeout

Both risks can appear together, yet remain distinct:

| Risk | Mechanism | Primary defense |
|---|---|---|
| OS command injection | Input alters shell/command syntax | No shell string concatenation; fixed executable, structured argv, allowlists |
| Argument injection | Input becomes an unintended CLI option/flag | Option boundary (`--`), validated enums, and server-owned paths |
| Command hang/DoS | Process runs too long or never ends | Deadlines, cancellation, kill/reap, and quotas |
| Resource exhaustion | Command consumes excessive CPU/RAM/FD/disk | OS/container resource limits and concurrency caps |
| Privilege escalation | Process runs with excessive privileges | Least privilege, sandbox, credential separation |
| Unsafe output consumption | stdout becomes SQL/HTML/prompt/tool input | Sink-specific output parser/encoding, provenance |

Anti-pattern example:

~~~python
# WRONG: timeout does NOT make shell string concatenation safe.
command = "converter --input " + user_filename
subprocess.run(command, shell=True, timeout=3)
~~~

Even if the process is stopped after 3 seconds, **the dangerous action may have already executed before the deadline**. Using a timeout never neutralizes shell metacharacters or enforces filesystem/tenant permissions.

## 4. Specify the exact "time" being measured

| Limit | Start and end | Common application |
|---|---|---|
| Queue waiting timeout | From enqueue until picked up | Waiting for worker capacity |
| Startup/spawn timeout | From spawn initiation until running state | Process creation/init |
| Wall-clock execution timeout | Real elapsed time from contract start | Total command elapsed |
| CPU time limit | Actual CPU time consumed by process | CPU-bound tasks |
| Idle/no-progress timeout | Time without meaningful forward progress | Streaming/interactive jobs |
| Per-I/O operation timeout | Single read/write/network call | Child I/O and external dependencies |
| Graceful shutdown timeout | Wait window after termination request | Cleanup/termination phase |
| Job deadline | From request receipt until job completion | End-to-end SLA/SLO |
| Caller timeout | HTTP/UI client stops waiting | Does not auto-kill background process |

### Concepts that cannot substitute for one another

- **Wall-clock:** a process sleeping for 30 seconds uses 30 seconds of wall time while consuming near-zero CPU.
- **CPU time:** a CPU-busy process hits the CPU cap quickly, whereas an I/O hang may consume little CPU.
- **Idle:** frequent progress messages do not prove useful work; if a command emits meaningless log lines continuously, an idle timer resets spuriously.
- **Job deadline:** may span multiple commands plus queue wait time, not just one `subprocess.run`.

## 5. Deriving budgets from business requirements

Never pick an arbitrary `timeout=60` for every task. A sound deadline accounts for:

1. The SLO acceptable to users/clients.
2. Validated input size and type.
3. Expected job complexity.
4. Max compute allowance per job/tenant.
5. Current load, concurrency, and backpressure.
6. External dependencies and hang probability.
7. Time needed to **kill, reap, clean up, and persist state**.
8. Retry policy and total workflow budget.

### Illustrative budget example

~~~text
End-to-end job deadline:       10.0 s
Expected queue allowance:      1.0 s
Input validation/setup:        0.5 s
Max command active time:       6.5 s
Termination/cleanup reserve:   1.0 s
Result persistence/response:   1.0 s
                              -------
Total:                        10.0 s
~~~

These numbers are **fixtures**, not universal thresholds. If a job waits 6 seconds in the queue instead of 1 second, the worker must recompute the **remaining budget** rather than granting another 6.5 seconds and blowing the promised deadline.

## 6. Absolute deadlines beat chained independent timeouts

Wrong example:

~~~text
HTTP request budget 5 s
 -> DB call timeout 5 s
 -> converter timeout 5 s
 -> upload timeout 5 s
Total can reach 15 s, excluding overhead.
~~~

Set a **deadline** at the orchestrator:

~~~text
request_deadline = monotonic_now + 5 s
every child receives:
  allowed_time = min(local_cap, remaining_to_deadline - cleanup_reserve)
~~~

If each step grants a "fresh 5 seconds" without subtracting elapsed time, timeouts no longer guarantee end-to-end latency.

### Pseudocode

~~~python
remaining = request_deadline_monotonic - time.monotonic()
command_budget = min(command_local_cap, remaining - cleanup_reserve)
if command_budget <= 0:
    raise DeadlineExceeded("No time left for command")
~~~

**Note:** a `time.monotonic()` deadline is local to one process/host; **never pass a monotonic timestamp directly across machines** assuming shared epochs. For distributed jobs, pass a **verified wall-clock expiry** or subtract duration budgets per hop and recompute a local monotonic deadline on receipt.

## 7. Monotonic clocks vs wall clocks

Wall clocks like UTC can jump forward or backward due to NTP or admin adjustments; subtracting wall-clock timestamps can produce incorrect elapsed times. Use a monotonic clock for **timeout elapsed durations**.

~~~python
import time

start = time.monotonic()
# ... bounded work ...
elapsed = time.monotonic() - start
~~~

In Python, `time.monotonic()` is suitable for elapsed deadlines. In Node.js, use `performance.now()` or an equivalent monotonic source; in Go, `time.Time` carries a monotonic component when constructed properly; in Java, use `System.nanoTime()` for elapsed intervals.

### An important boundary

A business expiry like "token expires at 15:00 UTC" is a wall-time boundary with authentication semantics; a runtime timeout like "converter may run for 3 seconds" is a relative duration/deadline. **Never swap the two.**

## 8. Phases of a process execution

~~~mermaid
stateDiagram-v2
    [*] --> Validating
    Validating --> Queued: input/authz pass
    Queued --> Starting: worker capacity available
    Starting --> Running: spawn success
    Starting --> Failed: startup error
    Running --> Succeeded: exit status 0 + output valid
    Running --> Failed: nonzero exit / protocol error
    Running --> Cancelling: deadline/cancel
    Cancelling --> GracePeriod: polite termination
    GracePeriod --> Reaping: exited
    GracePeriod --> ForceStop: still alive
    ForceStop --> Reaping
    Reaping --> Cleaned: process and resources accounted
    Succeeded --> Cleaned
    Failed --> Cleaned
    Cleaned --> [*]
~~~

In real systems, **exit code 0 is not enough**: output may be malformed, exceed byte caps, or lack expected artifacts. Timeout handlers must also verify cleanup; if a process terminates while descendants keep running, reporting "Cleaned" is wrong.

## 9. Timeout does not automatically mean "kill"

Distinguish four separate actions:

1. **Timeout detected:** the waiter decides the budget is exhausted.
2. **Cancellation requested:** a signal or API asks the child to exit.
3. **Forced termination:** forcefully killing the child if it fails to cooperate.
4. **Reaping and cleanup:** waiting on process exit status, closing pipe handles, deleting temp files, closing network handles, and updating job state.

In some APIs, `waitFor(timeout)` only returns `false`; in others, `run(timeout)` kills the direct child automatically. **Never infer semantics solely from the word "timeout".**

### What does "process not visible" mean?

Seeing the parent process exit **does not prove** descendants stopped, external transactions rolled back, emails were not sent, or files were not written. Every effect needs explicit reconciliation and authorization.

## 10. Child processes and process trees

A process can spawn descendants:

~~~text
API worker
  └── converter
       ├── helper-a
       │    └── helper-a1
       └── helper-b
~~~

If the runtime kills only the direct child `converter`, `helper-a` may keep running—creating a DoS and cleanup leak.

### Defensive approaches

- Prefer tools with **single-process execution** when possible.
- Avoid invoking via a shell unnecessarily.
- On POSIX, place the child in its own process group/session where appropriate and signal the whole group on timeout.
- In containers, use cgroups/PID namespaces to limit and terminate the entire group rather than relying solely on process-group kills.
- On Windows, use a **Job Object** with appropriate lifecycle flags; killing the direct child is not a tree kill.
- Treat kill/reap as **best-effort that must be verified**, and use OS isolation to limit escape risks.

## 11. Why a process group is still not an absolute sandbox

On POSIX, a process group lets you signal multiple processes in the same group, yet:

- A child process can create a new group/session if permitted.
- A forked descendant can outlive the parent's exit.
- PIDs and process-group IDs can be recycled over time; lifecycle races must be managed.
- A process stuck in uninterruptible kernel I/O state may not exit immediately on kill.
- Completed file/network side effects are not undone.

**Process groups are lifecycle-management tools**, not replacements for namespaces, cgroups, seccomp, or least privilege. For untrusted tools or complex inputs, the sandbox should carry independent privileges and resource limits separate from the worker.

## 12. Termination sequence: graceful, force, reconcile

~~~text
deadline reached
  -> mark job cancelling; stop scheduling new work
  -> send graceful termination to controlled group
  -> wait small, bounded grace period
  -> force kill remaining processes/group if still active
  -> reap direct child; close pipes/handles
  -> cleanup temp files/output artifacts
  -> mark timed_out/cancelled with execution evidence
  -> reconcile any external side effects if applicable
~~~

The grace period must **fit within—or be explicitly reserved alongside—the command budget inside the job deadline** per published contract. Never wait indefinitely on graceful shutdown because a child is "cleaning up."

### Example states

| Status | Meaning |
|---|---|
| `completed` | Exit, status, and output satisfy contract |
| `failed` | Command finished with an error |
| `timed_out` | Exceeded deadline; cleanup/reaping may have separate tracking |
| `cancelled` | Caller/user/policy canceled before deadline |
| `cleanup_failed` | Suspected lingering resources/descendants; requires alert |
| `unknown_effect` | Provider/external side effect not yet reconciled |

Do not collapse all outcomes into `error` when operations have side effects requiring distinct reconciliation or retry handling.

## 13. Python: how does `subprocess.run(timeout=...)` work?

Python's `subprocess.run` is suited for synchronously running a process and waiting for completion. When `timeout` expires during communication/waiting, it **kills the direct child and waits** before raising `subprocess.TimeoutExpired`. Python's documentation notes that initial process creation time on some platforms **cannot be immediately interrupted** by that timeout.

~~~python
import subprocess


def convert_pdf(input_path, output_path):
    # Both paths are server-generated/resolved after authorization.
    argv = [
        "/usr/local/bin/converter",
        "--input",
        str(input_path),
        "--output",
        str(output_path),
    ]
    return subprocess.run(
        argv,
        shell=False,
        timeout=3.0,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
~~~

Limits that must be understood accurately:

- `timeout=3.0` does not guarantee **all side effects** vanish after 3 seconds.
- Killing the direct child **does not guarantee** killing grandchildren.
- `DEVNULL` prevents memory exhaustion from buffering stdout/stderr, at the cost of diagnostic output; if logs are needed, use bounded capture with redaction.
- `check=True` raises `CalledProcessError` on nonzero exit, **distinct from** `TimeoutExpired`.
- Input paths must be validated via **backend ACLs/server-owned storage**, not merely guarded by a timeout.
- `/usr/local/bin/converter` is a hypothetical binary for illustration, not a library installed on every machine.

### Catching errors by type

~~~python
try:
    convert_pdf(input_path, output_path)
except subprocess.TimeoutExpired:
    mark_job_timed_out()
except subprocess.CalledProcessError:
    mark_job_failed()
except OSError:
    mark_job_start_failed()
~~~

`mark_job_*` are illustrative business functions; in real code, update status **idempotently** and run cleanup in `finally`/a job supervisor. Never blindly "retry every exception."

## 14. Python: `Popen.wait(timeout)` does NOT automatically kill the process

Unlike `run`, `Popen.wait(timeout=...)` only waits. When time expires, `TimeoutExpired` is raised while **the process can keep running**.

~~~python
import subprocess


def run_one_direct_child(argv):
    proc = subprocess.Popen(
        argv,
        shell=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        return proc.wait(timeout=2.0)
    except subprocess.TimeoutExpired:
        proc.kill()  # Direct child only.
        proc.wait()  # Reap; production may need external supervisor/budget.
        raise
~~~

### Common vulnerability

~~~python
# WRONG: timeout only breaks the wait call; child keeps running.
proc = subprocess.Popen(argv)
try:
    proc.wait(timeout=2)
except subprocess.TimeoutExpired:
    return "timed_out"
~~~

The broken snippet leaves **orphan work** and can multiply processes across retries. Production pipelines must manage the **process tree, stdout/stderr, and bounded cleanup**, not just the direct child.

## 15. Python: avoiding pipe deadlock and unlimited capture

If you launch a process with `stdout=PIPE` or `stderr=PIPE` without draining them properly, the child can block once the OS pipe buffer fills:

~~~python
# WRONG if child writes substantial stdout/stderr before exiting.
proc = subprocess.Popen(
    argv,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
proc.wait(timeout=3)  # Waits for exit, while child waits on pipe reader.
~~~

### Options

1. **No output needed:** redirect to `DEVNULL`.
2. **Small output needed:** use `communicate(timeout=...)` to drain both stdout and stderr, with **maximum output enforced at another layer**.
3. **Streaming output needed:** read continuously with backpressure, a **byte cap**, parser limits, throttling, and abort handling.
4. **Logs needed:** redirect to a file/log sink with quotas, rotation, and privacy rules; never assume an infinite filesystem.

`communicate` example:

~~~python
proc = subprocess.Popen(
    argv,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
try:
    stdout, stderr = proc.communicate(timeout=3)
except subprocess.TimeoutExpired:
    proc.kill()
    stdout, stderr = proc.communicate()
    raise
~~~

**Warning:** `communicate` **buffers data in memory** with no default byte cap; if a child writes huge output before the deadline, exhaustion can still occur. This snippet only illustrates draining pipes to avoid deadlock and reaping after kill—**it is not a production bounded-output runner**. For untrusted files, use `DEVNULL` or a bounded streaming reader.

## 16. POSIX: stopping a process group using a separate session/process group

On Linux/POSIX, you can place a direct child into its own session/process group to signal the group together. **Apply this only when PID lifecycles and signal permissions are well understood**; sandboxing/cgroups remain necessary if descendants try to escape the group.

~~~python
import os
import signal
import subprocess


class CommandTimedOut(RuntimeError):
    pass


class CommandCleanupFailed(RuntimeError):
    pass


def run_posix_group(argv, seconds=3.0, grace=0.5):
    proc = subprocess.Popen(
        argv,
        shell=False,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        return proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired as original:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

        try:
            proc.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            pass

        # Best effort: descendants may remain in the process group,
        # even if the direct child already exited.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

        try:
            proc.wait(timeout=grace)
        except subprocess.TimeoutExpired as cleanup_error:
            raise CommandCleanupFailed(
                "Direct child did not reap within cleanup budget"
            ) from cleanup_error
        raise CommandTimedOut("Command deadline exceeded") from original
~~~

### Understanding the code's limits

- This is a **POSIX-only illustration**, not portable verbatim to Windows; `killpg` is not cross-platform.
- `proc.pid` becomes the process-group ID via `start_new_session=True` at creation time; descendants that create new sessions can leave the group.
- `SIGTERM` is a polite stop request; `SIGKILL` skips app cleanup. A process in an uninterruptible kernel state may still linger.
- Between checking state and sending signals there are **lifecycle/PID races**; use a job supervisor/cgroup and process handles where available instead of long-lived PID-only kill-group utilities.
- On busy multi-process hosts, guard against reaping and process-group reuse, especially once the direct child exits; do not treat this sample as an airtight anti-orphan guarantee.
- If `Popen`/OS process creation hangs, `wait`'s `timeout` applies **only after spawning succeeds**.
- Do not map every command error to `CommandTimedOut`. Distinguish nonzero exit, process creation failure, user cancellation, and cleanup failure.

### Production recommendation

For untrusted inputs or executables that can spawn process trees, delegate lifecycles to a **container/job supervisor with cgroups, PID namespaces, and CPU/RAM/PID limits**, enforcing deadlines and verifying cleanup of the entire group. Process groups are only an auxiliary layer.

## 17. Windows: stopping a process tree requires a Job Object or supervisor

On Windows, `Popen.kill()`/`TerminateProcess` targets the direct process and does not terminate grandchildren by default. `CREATE_NEW_PROCESS_GROUP` helps with certain console-control semantics, but **is not a process-tree termination guarantee**.

Controlled options:

1. Run workers inside a **Windows Job Object** configured with appropriate limits/lifecycle flags, such as kill-on-job-close where the use case permits.
2. Use a container/host supervisor managing child processes and handles.
3. Spawn processes under a restricted identity without administrator tokens.
4. Enforce CPU/memory/process-count limits via OS/runtime policy.
5. Verify no descendants remain after timeout on a test host running the target Windows version.

`taskkill /T` can be operationally useful in narrow circumstances, but shelling out to a utility **does not replace concurrency, permission, or handle-ownership design**. Never turn raw usernames or untrusted PIDs into arguments to another shell command.

## 18. Python `asyncio`: coroutine cancellation differs from process termination

`asyncio.wait_for` or `asyncio.timeout` can time out awaiting a coroutine. However, **canceling a coroutine does not automatically kill or reap a subprocess it spawned**.

~~~python
import asyncio


async def run_one_async_child(argv, seconds=2.0):
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        return await asyncio.wait_for(proc.wait(), timeout=seconds)
    except asyncio.TimeoutError:
        proc.kill()           # Direct child only.
        await proc.wait()     # Reap; production needs a cleanup budget.
        raise
~~~

Key takeaways:

- Timeouts on `proc.wait()` must be tied to the child's lifecycle.
- If a coroutine suffers **external cancellation** (not `TimeoutError`), such as a user canceling a job, include an explicit `try/finally`/`CancelledError` cleanup path.
- Awaiting kill/reap also needs a **bounded cleanup/cancellation shielding policy** so outer cancellation does not abort cleanup mid-way.
- If streaming output is needed, manage stdout/stderr and backpressure independently.
- For process trees or network side effects, rely on OS-level supervision.

Never call `asyncio.wait_for(run_many_steps(), timeout=...)` and assume all internal I/O, processes, and transactions rolled back.

## 19. Node.js: `execFile` vs `exec` and `spawn`

Node offers several APIs:

| API | Characteristics | What to know |
|---|---|---|
| `child_process.exec` | Runs command string through a shell | Prone to command injection if raw input is concatenated |
| `child_process.execFile` | Runs executable and args separately | Supports `timeout`, `killSignal`, `maxBuffer`; no tree-kill guarantee |
| `child_process.spawn` | Streaming I/O, typically no shell by default | Must drain output, handle exit/close, and manage process lifecycle |
| `spawnSync`/`execFileSync` | Blocks the Node event loop | Unsuitable on HTTP event loops for slow work |

### `execFile` example for small output

~~~javascript
import { execFile } from "node:child_process";

const executable = "/usr/local/bin/converter";
const args = ["--version"]; // Fixed server-owned argv.

execFile(
  executable,
  args,
  {
    shell: false,
    timeout: 2_000,
    killSignal: "SIGTERM",
    maxBuffer: 64 * 1024,
    encoding: "utf8",
  },
  (error, stdout, stderr) => {
    if (error) {
      // Classify timeout, signal, maxBuffer, spawn/exit error.
      // Do not log raw stderr if it may contain sensitive data.
      return;
    }
    // Validate output before use.
  }
);
~~~

### Limitations

- Timeouts in Node attempt to signal the **direct child**; forked descendants may keep running.
- `maxBuffer` caps buffering for this API to help resist output exhaustion, but does not cap all subprocess costs.
- Signal termination depends on child responsiveness; some runtimes/process states do not exit promptly.
- For larger outputs, streaming with a byte cap and backpressure is more reliable than buffering everything.
- `shell: false` eliminates shell parsing, yet option/argument semantics and ACLs are still needed.

## 20. Node.js `spawn`: managing output, abort, and close

A streaming runner should coordinate concurrently:

~~~text
spawn success / error
stdout data + byte accounting
stderr data + byte accounting
child exit event (exit status)
child close event (stdio handles closed)
timeout / AbortSignal
graceful-then-force escalation
process tree / sandbox cleanup
~~~

**The `exit` event does not mean stdio streams have closed**; `close` indicates the child has exited and associated I/O streams have closed. Handle both `error` and `close` carefully so a Promise never settles twice.

### Direct bounded sample (not a full production tree supervisor)

~~~javascript
import { spawn } from "node:child_process";

function runQuietProcess(file, args, millis) {
  return new Promise((resolve, reject) => {
    const child = spawn(file, args, {
      shell: false,
      stdio: ["ignore", "ignore", "ignore"],
    });
    let settled = false;
    let timer;

    const settle = (error, code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(code);
    };

    child.once("error", (error) => settle(error));
    child.once("close", (code, signal) => {
      if (signal) settle(new Error("Child terminated by signal"));
      else settle(null, code);
    });

    timer = setTimeout(() => {
      child.kill("SIGKILL"); // Child only; no tree guarantee.
      // Production: wait for bounded cleanup and verify close.
    }, millis);
  });
}
~~~

**For learning lifecycles only:** this sample uses a timer to send a signal while still waiting on `close` to settle the Promise; if the OS fails to reap or the child hangs, the Promise may remain unsettled. It also omits byte caps, parent budgets, timeout reasons, external aborts, process groups, and cleanup deadlines. Do not copy verbatim as a production runner; use a **supervisor that enforces and observes** all those conditions.

## 21. Java: `Process.waitFor(timeout, TimeUnit)`

In Java, `Process.waitFor(timeout, unit)` returns a boolean indicating whether the process exited within the wait window; it **does not kill the process** on timeout.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ConverterRunner {
    public static int runQuiet(String inputPath)
            throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            "/usr/local/bin/converter",
            "--input",
            inputPath
        );
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);
        Process process = builder.start();

        boolean finished = process.waitFor(2, TimeUnit.SECONDS);
        if (!finished) {
            process.destroy();
            if (!process.waitFor(200, TimeUnit.MILLISECONDS)) {
                process.destroyForcibly();
            }
            if (!process.waitFor(1, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Process cleanup deadline exceeded"
                );
            }
            throw new TimeoutException("Converter timed out");
        }
        return process.exitValue();
    }
}
~~~

### What to add in real implementations

- `inputPath` must refer only to an authorized server-owned resource; this snippet performs no path validation.
- `Redirect.DISCARD` works when output is unneeded; if logs are required, use bounded capture.
- `destroyForcibly` targets only the direct `Process`; `ProcessHandle.descendants()` is also a point-in-time snapshot, not an atomic tree kill.
- Handle `InterruptedException` and thread-interrupt semantics in callers rather than swallowing cancellation.
- Carve cleanup reserves out of the parent deadline instead of accidentally adding 200 ms + 1 s past the parent's budget.
- For untrusted tools, use containers/cgroups or Windows Job Objects for process trees.

## 22. Go: `exec.CommandContext` and context lifecycle

Go's `os/exec` supports context cancellation:

~~~go
package example

import (
    "context"
    "errors"
    "io"
    "os/exec"
    "time"
)

func runConverter(parent context.Context, path string) error {
    ctx, cancel := context.WithTimeout(parent, 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/local/bin/converter",
        "--input",
        path,
    )
    cmd.Stdout = io.Discard
    cmd.Stderr = io.Discard
    err := cmd.Run()

    if errors.Is(ctx.Err(), context.DeadlineExceeded) {
        return context.DeadlineExceeded
    }
    return err
}
~~~

### Limitations

- `CommandContext` cancels the command on context expiry, targeting the **direct process** by default; it does not guarantee killing all grandchildren.
- The context can also be canceled by the parent before the deadline: distinguish external cancellation from elapsed timeout when reporting status.
- `cmd.Output()`/`CombinedOutput()` buffer output; cap output size when dealing with untrusted files.
- Go provides `Cmd.WaitDelay` in supported versions to bound waiting on I/O/processes after cancellation; check version-specific semantics.
- Never pass an unbounded background context to a command that might hang.

## 23. Guarantees across runtimes: no universal "timeout" API exists

| Runtime | Common API | Kills direct child on timeout? | What you still must handle |
|---|---|---|---|
| Python | `subprocess.run(timeout)` | Yes, in standard wait/communicate paths | Descendants, output/cgroup quotas, startup limitations |
| Python | `Popen.wait(timeout)` | No | Kill/reap and cleanup |
| Python asyncio | `wait_for(proc.wait())` | Not guaranteed | Kill/reap/process tree, external cancel |
| Node.js | `execFile({timeout})` | Attempts to send kill signal | Tree/process cleanup, `maxBuffer`, outcome |
| Node.js | `spawn` + custom timer | Depends on caller logic | Signals, close/error, cleanup |
| Java | `Process.waitFor(timeout)` | No | `destroy`/`destroyForcibly`/reap |
| Go | `exec.CommandContext` | Context cancel targets direct process | Descendants, I/O, startup/result semantics |

Learners should never memorize "a 2-second timeout guarantees every command stops at second 2." The truth is **each API has specific semantics** and needs integration testing on the exact OS and runtime deployed.

## 24. CPU time limit differs from elapsed timeout

A command runs:

~~~text
Case A: sleep 10 s -> wall=10 s, CPU~0 s
Case B: busy loop 10 s -> wall=10 s, CPU~10 s (one core)
Case C: 4 busy workers -> wall=10 s, total CPU can be ~40 s
~~~

**CPU quotas/limits** and **wall timeouts** protect against different threats. On POSIX, `RLIMIT_CPU` caps process CPU seconds with OS-specific signal/termination behavior, yet:

- It does not cover sleeping or I/O hangs.
- It behaves differently from cgroup/container CPU quotas.
- CPU accounting across an **entire process tree** requires group/cgroup mechanisms rather than per-child guesses.
- CPU limits may require both **throttling** and **termination**, depending on SLA.

Image transcoding needs **wall timeout + CPU budget**; a network-heavy tool needs **wall deadline + network read/connect timeouts + egress policy**.

## 25. Memory, process count, open files, and disk quotas

A command can bring down a system well before its time deadline:

| Resource | Exhaustion example | Control |
|---|---|---|
| RAM | Decompressing a large image/XML/ZIP | Memory limit, parse bounds |
| CPU | Many threads or spin loops | CPU quota, concurrency limit |
| PIDs/threads | Forking/spawning many helpers | PID/process count quota |
| File descriptors | Opening excessive files/sockets | FD limit, close policy |
| Disk/temp | Creating huge intermediate files | Filesystem quota, tmp isolation |
| Stdout/stderr | Writing unbounded output | Bounded capture, discard, rotation |
| Network | Fetching many URLs/large bodies | Egress allowlist, byte/time limits |
| Process age | Child fails to exit | Wall-clock timeout, kill/reap |

### Linux isolation

Cgroup v2 provides controllers for CPU, memory, pids, and I/O depending on kernel/deployment. A container runtime can configure those limits, but you must verify **the config is actually enforced**, not merely written in YAML.

**No single quota prevents every DoS**: a memory limit lowers host OOM risk, yet a job can still fill temp disk or open too many connections. Isolate by **job or tenant** so one busy tenant cannot monopolize the whole worker pool.

## 26. Differences among Linux rlimits, cgroups, namespaces, and seccomp

| Mechanism | Primary protection | What it does not solve alone |
|---|---|---|
| `RLIMIT_CPU` | Process CPU seconds | Wall-clock I/O hangs |
| `RLIMIT_AS` / memory controls | Address space/commit limits per platform | All forms of memory/cgroup accounting |
| `RLIMIT_NOFILE` | FD count per process | Network destination authorization |
| `RLIMIT_NPROC` | Process count per user (OS-conditional) | Per-job isolation if UID is shared |
| cgroups | Accounting/limits across a process group | Application-level authorization |
| PID/mount/user namespaces | Isolates namespaces and visibility/mounts | CPU/RAM limits unless configured |
| seccomp | Restricts allowed system calls | Data exfiltration over still-allowed syscalls |
| AppArmor/SELinux | Mandatory access policies | Deadline/cancellation semantics |
| Network namespace/firewall | Egress isolation | Bounded stdout or cleanup |

**Least privilege** remains mandatory: run under a non-privileged user/group without access to production secrets, with minimal file mounts and scoped credentials. Timeouts do not fix running a command as root or with org-wide access tokens.

## 27. Concurrency limits and worker-pool exhaustion

Suppose a worker pool has 8 slots. If 8 commands hang for 60 seconds simultaneously, a critical new job gets zero slots. Timeouts shrink slot hold time, but **admission control** is still required:

~~~text
Per-tenant command concurrency: 2
Global concurrent commands:    8
Queue depth/age budget:        explicit
Per-job wall time cap:         explicit
Total run calls per task:      explicit
Cancellation on deadline:      explicit
~~~

### Backpressure

When all slots are occupied:

- Fast-reject with an appropriate error/status or use a **bounded queue**.
- Never spawn extra processes just to "wait in the OS scheduler."
- Cap pending jobs per tenant/principal.
- Use fair scheduling so heavy workloads do not starve small tasks.
- Prefer quotas based on **actual work**, not only requests/second.

An endpoint receiving 1 request/second where each request spawns 20 subprocesses can still cause DoS; request rate limits **do not replace per-job process/concurrency limits**.

## 28. Cumulative cost in multi-subprocess jobs

A single job may run:

~~~text
extract_metadata -> convert -> OCR -> compress -> upload
~~~

If each command has `timeout=10s` and the job allows 3 retries, total time and cost can exceed expectations dramatically.

### Budget hierarchy

~~~text
Tenant daily quota
  └── User/task quota
       └── Job deadline + max total cost
            ├── Command A local cap + remaining budget
            ├── Command B local cap + remaining budget
            └── Cleanup/output persistence reserve
~~~

Every command must take **min(local timeout, remaining parent budget)** and record usage. Once the parent expires, **spawn no further tool commands**. Protect not only time, but also bytes, rows, processes, and billed CPU cost.

## 29. Idle timeout: "no logs" does not always mean hung

A process may run long without logging because it is CPU-bound; conversely, it can emit `progress=50%` repeatedly without making real progress.

### Reliable progress signals

- Check that actual processed input records increase.
- Check that valid output bytes grow according to the expected format.
- Check supervisor-verified substep transitions.
- Check activity via heartbeats that untrusted content cannot forge.

Do not reset an idle timer merely on every newline written to stdout. A malicious command can print endless noise to evade an idle cutoff.

### Combining two limits

~~~text
Hard wall deadline: 20 s
No-progress timeout: 5 s
Whichever triggers first => cancellation
~~~

Idle timeouts are **supplemental**; the hard wall deadline must still hold even if the process appears to make "progress."

## 30. Layered timeouts across HTTP, DB, and external commands

A request path:

~~~text
Client HTTP timeout: 5 s
API server request deadline: 4.5 s
Database statement timeout: 1.0 s
External command timeout: 2.5 s
Cleanup reserve: 0.5 s
~~~

These are illustrative; timing relationships must account for **sequential vs parallel steps** and overhead.

### Why a DB timeout is not a command timeout

DB drivers have their own statement/query timeouts (e.g., PostgreSQL `statement_timeout`), but cancellation semantics and transaction states differ from OS processes. Teach learners to distinguish:

- A canceled DB query does not automatically roll back a transaction unless the caller manages transactions properly.
- A DB query timeout does not kill a file converter running in parallel.
- A gateway timeout does not stop backend request processing if cancellation does not propagate.
- A worker job timeout can occur **after** output has already been written.

**An effective end-to-end timeout propagates deadlines/cancellations and reconciles effects at every boundary**, rather than merely returning 504 at the API.

## 31. Retries: why timeouts can worsen DoS

Dangerous scenario:

~~~text
t=0   job A starts command
t=3   API caller times out; process A still running
t=4   job A retried as B
t=7   retry B times out; both A and B still running
t=8   retry C starts...
~~~

If every timeout spawns a retry without killing and reaping the previous process, workload multiplies with attempts. Controls:

1. Per-attempt timeout **paired with cleanup**.
2. Total job deadline and max attempts.
3. Exponential backoff with jitter where appropriate, **never exceeding the parent deadline**.
4. Retry only errors classified as retryable.
5. **Idempotency keys** for side effects.
6. Queue leases/visibility timeouts aligned with max execution + cleanup.
7. Never reset the entire quota on retry.

Never assume `TimeoutExpired` means the provider did not receive or complete the action; enforce **idempotent semantics or reconciliation**.

## 32. Queue visibility timeouts and duplicate workers

Queues use **lease/visibility timeouts**: if a worker fails to ack in time, another worker can pick up the job.

~~~text
Visibility timeout = 20 s
Job command wall timeout = 25 s
=> Worker B can pick up the job while Worker A is still running.
~~~

The result can be two converters overwriting the same output key or duplicate emails/exports sent.

### Recommended contract

- Queue leases must cover **processing + cleanup**, or workers must reliably renew leases.
- Use **idempotency keys/transactional state** per job.
- Re-evaluate grants/authorization at the execution boundary.
- Before retrying, inspect prior attempt state and process-group lifecycle.
- Use fencing tokens/lease generations so a stale worker cannot overwrite a newer worker's output.

An "at-least-once" queue does not automatically guarantee single execution of side-effecting commands.

## 33. User cancellation, client disconnect, and shutdown

Cancellation sources:

- User clicks "Cancel".
- Client HTTP disconnect.
- Parent request/job deadline.
- Worker shutdown/deployment drain.
- Tenant quota/policy revocation.
- Operator incident containment.

### Decisions to make

| Situation | Should it auto-cancel the command? |
|---|---|
| Synchronous HTTP operation | Usually propagate cancel if results are no longer useful |
| Explicit durable background job | May continue after HTTP disconnect per contract |
| User requests job cancel | Requires trusted cancellation + cleanup |
| Worker terminating | Graceful drain, stop new work, kill/reap running processes |
| Security authorization revoked | Re-check and cancel per policy |
| External command cannot roll back | Reconcile side effects and report status accurately |

Do not conflate closing an HTTP socket with "every durable job must stop," nor use disconnect as an excuse to let a synchronous command run forever.

## 34. Cleanup needs its own budget and privileges

Cleanup may involve:

- Deleting temporary input/output artifacts.
- Closing files, sockets, and pipes.
- Reaping the process and descendants.
- Releasing semaphores/concurrency slots.
- Removing mounts and namespace resources.
- Updating job status and traces.
- Revoking ephemeral credentials/leases.

### Avoiding unbounded cleanup

~~~text
Command deadline reached
  -> graceful stop budget 200 ms
  -> forced termination budget 500 ms
  -> temp cleanup/persist budget 300 ms
  -> if incomplete: cleanup_failed + operator alert
~~~

Durations are illustrative. **Never release the concurrency slot and report "cleaned" while the underlying process is still running**, or the system will over-admit jobs. On cleanup failure, the supervisor/quarantine state should hold resource accounting until release is confirmed.

## 35. Exit status, timeout outcomes, and artifacts must stay consistent

A process can:

1. Exit `0` with incomplete output.
2. Exit nonzero after writing a partial file.
3. Time out right after finishing an artifact upload.
4. Be killed while leaving temp files behind.
5. Flood stdout before timing out.

A controller must not check only exit status:

~~~text
Accept result iff:
  command completed within job deadline
  AND exit/status semantics satisfy contract
  AND output schema/size/type valid
  AND artifact belongs to authorized tenant/job
  AND integrity/path checks pass
  AND job state transition committed once
~~~

If a command times out, partial output must normally be **quarantined or deleted**, never treated as a valid artifact. For media/doc converters, validate output format rather than mere file existence.

## 36. When a command uses the network: per-phase timeouts

A CLI may access the network to fetch dependencies or upload results. Phases include:

~~~text
DNS resolution
TCP connection
TLS handshake
First byte
Read body
Upload request
Provider processing
Response/stream
~~~

A parent wall timeout caps total elapsed time, but does not replace:

- Connect/read/write timeouts in the internal HTTP client (where controllable).
- URL scheme/host/IP/redirect allowlists to prevent SSRF.
- Network namespace/egress policies.
- Max response bytes and decompression ratios.
- Retries/circuit breakers for failing providers.
- Credential audience controls; never forward tokens across untrusted redirects.

**Never grant network access to a converter by default**, especially when processing files already staged in the workspace. Making an HTTPS connection does not make the destination safe.

## 37. Command execution from AI/LLM tools: timeout is not enough

An agent equipped with `shell.run` or `converter.convert` can receive prompt injection from documents, web pages, or tool results, causing it to propose out-of-scope commands.

~~~mermaid
flowchart LR
    D["Untrusted RAG/email/file text"] --> L["LLM"]
    U["Verified user task + grant"] --> P["Tool policy PEP/PDP"]
    L --> A["Proposed tool call"]
    A --> P
    P -->|deny| X["No execution"]
    P -->|allow| E["Scoped command supervisor"]
    E --> R["Time/CPU/RAM/IO limits + output verification"]
~~~

A 2-second command timeout **does not permit** letting a model run arbitrary `shell.exec` outside the task. Combine:

1. Task-scoped tool grants and allowlisted executables/operations.
2. Strict typed arguments and resource/tenant authorization.
3. Permission/destination approvals for external side effects.
4. Fixed argv, controlled working directories, and scoped credentials.
5. Hard timeouts, resource quotas, and process-tree cleanup.
6. Audits distinguishing **proposed, denied, executed, and timed_out**.

If a model proposes a disallowed command and the PEP denies it, that is a **blocked prompt-injection attempt**. If the executor runs unauthorized work before the deadline, the timeout cannot undo the breached boundary.

## 38. Files, archives, PDFs, and input complexity

A small file can trigger heavy processing:

- ZIP bombs or high decompression ratios.
- PDFs with massive object/page counts or complex fonts.
- XML with external resources or deep nesting if permitted by the parser.
- Images with huge pixel dimensions/frames relative to compressed bytes.
- Pathological inputs for regexes or decoders.
- Template/expression engines evaluating expensive constructs.

### Layered controls

| Layer | Control |
|---|---|
| Ingress | Raw byte cap, MIME/type/metadata validation |
| Parser | Depth/node/page/frame/decompression limits |
| Worker | Command wall time + CPU/memory/PID quotas |
| Sandbox | Filesystem/network isolation, least privilege |
| Output | Byte cap, type validation, quarantine |
| Job | Total budget, queue limit, cancellation/retry |

**Timeouts are the final safety net**, not an excuse to omit parse budgets. A ZIP bomb can exhaust RAM in its first second even under a 3-second timeout.

## 39. Protecting event loops and HTTP workers

Even a small command can cause **request queueing** if executed synchronously on an event loop or single-threaded worker.

### Node.js anti-pattern

~~~javascript
import { execFileSync } from "node:child_process";

function httpHandler(req, res) {
  // WRONG for HTTP event loops: blocks the entire event loop.
  execFileSync("/usr/local/bin/converter", ["--version"], {
    timeout: 2000,
  });
  res.end("ok");
}
~~~

If the command hangs for 1.9 seconds, the entire event loop stops serving all other requests during that window despite `timeout: 2000`. Use async process APIs or **separate bounded job workers**, never heavy synchronous CPU/file work on the web event loop.

### Python async web

On an ASGI/event loop, calling synchronous `subprocess.run` blocks the event loop; use async subprocesses or offload to a bounded worker/process pool. Offloading to a thread **does not automatically kill the underlying process** if the thread or task is canceled.

### Practical application

- Acquire a concurrency semaphore before spawning.
- Never block event loops with heavy synchronous work.
- Return a job ID from web endpoints for long-running work where business UX allows.
- Limit queue depth/age and enforce authorization on job status endpoints.
- Worker shutdown/drain must cancel and reap running processes.

## 40. Timeouts and circuit breakers

A command may depend on an external service. If upstream slows down across the board, spawning processes only to wait until timeout will exhaust the worker pool.

### Combination

1. **Command local timeout:** limits a single attempt.
2. **Global concurrency:** limits concurrent active attempts.
3. **Circuit breaker:** stops accepting or fails fast when a dependency trends unhealthy.
4. **Bulkhead:** isolates resources per workload type or tenant.
5. **Queue TTL/cost limits:** prevents unbounded backlogs.
6. **Health checks:** avoids dispatching production work to an unhealthy converter service.

Circuit breakers should trip on **actual dependency errors/timeouts** per policy, never on raw payload text containing the word "timeout." When open, requests should not be forwarded to an under-capacity process.

## 41. Telemetry: measuring timeouts without leaking data

A structured event:

~~~json
{
  "event_type": "security.command_execution",
  "timestamp": "2026-11-30T08:00:00Z",
  "job_type": "document_convert",
  "operation_id": "convert-to-pdf",
  "tenant_pseudonym": "tenant-test-A",
  "execution_id": "exec-test-81",
  "outcome": "timed_out",
  "timeout_budget_ms": 3000,
  "elapsed_ms": 3012,
  "cleanup_outcome": "completed",
  "policy_revision": "command-policy-v2"
}
~~~

Values are **synthetic fixtures**, not real telemetry. `elapsed_ms` can slightly exceed the budget due to scheduling, detection delay, and cleanup; distinguish command duration from cleanup duration.

### What to log

- Job/operation type from a **bounded allowlist**, never arbitrary raw executable paths.
- Policy revision and command runner/runtime version.
- Timeout class: startup, elapsed, idle, cleanup, parent deadline.
- Budget and elapsed time with explicit units.
- Normalized exit signal/code.
- Attempt count, queue wait, active slots, and resource usage buckets.
- Cleanup outcome and whether suspected descendants remain.
- Cardinality-controlled correlation/trace IDs.

### What NOT to log

- Full argv if it contains PII, access tokens, or sensitive filenames.
- Raw stdout/stderr or contents of PDFs/files.
- Environment variables containing secrets.
- Untrusted stack traces/CLI output rendered directly into an HTML admin dashboard.
- User-controlled strings as high-cardinality metric labels.

Log viewers need **text output encoding**; stdout from an untrusted command can itself carry stored XSS or log injection.

## 42. Metrics, SLI/SLOs, and alerting

### Illustrative metric set

~~~text
command_attempts_total{operation="convert",outcome="success"} 984
command_attempts_total{operation="convert",outcome="timeout"} 12
command_cleanup_failures_total{operation="convert"} 0
command_runtime_seconds_bucket{operation="convert",le="2"} 910
command_queue_wait_seconds_bucket{operation="convert",le="1"} 970
command_concurrent_active{operation="convert"} 4
command_output_limit_rejects_total{operation="convert"} 7
command_budget_exhausted_total{operation="convert"} 9
command_retries_total{operation="convert",reason="transient"} 6
~~~

These are hypothetical metric names, not runnable Prometheus commands. Enforce **bounded labels**; never attach `request_id`, filenames, or raw tenant IDs to metrics.

### Questions dashboards should answer

| Indicator | What you need to know |
|---|---|
| Timeout rate by operation | Is there a regression or new input complexity? |
| p50/p95/p99 runtime | Is the deadline appropriate for normal workloads? |
| Queue age/pending depth | Is backlog building before the command even starts? |
| Concurrent processes vs limits | Are isolation and backpressure working? |
| Cleanup failures | Are orphans/descendants or resources leaking? |
| CPU/RAM/PID/disk peaks | Are processes causing DoS before the deadline? |
| Retries per job | Is there retry amplification or lease mismatch? |
| Kill/cancel reasons | User cancellation vs parent deadline? |
| Output byte cap rejects | Is there output amplification or a parser bug? |
| Error budget consumed | Impact on availability and tenant fairness? |

Zero timeout events **do not prove** the runner is healthy: the detector may be broken, tracing disabled, or processes never awaited properly. Run controlled synthetic canary commands in staging/health probes.

## 43. Alert triage: timeouts do not automatically equal attacks

A timeout rate spike may stem from:

- A slower release or upgraded binary.
- Queue delay/budget miscalculation.
- Storage/NFS/network outage.
- Larger legitimate file types/dimensions.
- CPU contention under higher load.
- One client repeatedly submitting hard-to-parse files.
- Pathological input to a regex/XML/PDF parser.
- Child process leaks or stdout pipe deadlocks.
- Uncleaned process trees left after timeouts.

### Investigation workflow

1. Verify metrics and active policy revision.
2. Separate **queue wait, command runtime, and cleanup time**.
3. Correlate with releases, dependencies, config, and traffic changes.
4. Check CPU/RAM/PIDs/open file descriptors/disk and worker concurrency.
5. Check whether process trees/cgroups remain alive after timeouts.
6. Inspect bounded input type/size metadata without reading raw customer files.
7. Distinguish timeouts from `maxBuffer`, parse errors, permission denied, or OOM.
8. If exploitation is indicated, follow the evidence-based incident response process.
9. Fix at the right layer: code/parser, timeout, CPU quotas, queue/sandbox, retry logic.
10. Add a deterministic regression test before closing the incident.

**Never blindly raise global timeouts** to mask a slow release. That extends slot hold times and can worsen DoS.

## 44. Runbook when a command timed out but failed to clean up

### State diagnosis

~~~text
timeout event
  -> Was child signaled?
  -> Did direct child exit and get reaped?
  -> Are descendants/cgroup still active?
  -> Are disk/FD/network resources still held?
  -> Did external side effects occur?
  -> Is job eligible for retry/idempotent reconciliation?
~~~

### Administrative actions

1. Stop dispatching new work to the **affected worker pool** if needed.
2. Preserve secret-free process/cgroup metadata and identify ownership.
3. Use the OS/container supervisor to terminate/quarantine the **exact job group**, never blindly killing processes by matching name.
4. Verify cleanup and resource counters.
5. Never re-dispatch the job while the old process could still write outputs.
6. Revoke ephemeral credentials if the job held network/secret access.
7. Reconcile artifacts, outputs, and DB side effects by idempotency key.
8. Add tests and alerts for `cleanup_failed`.

**For user-facing outcomes:** never claim "nothing was written" merely because HTTP timed out; only evidence from storage/DB/providers supports that conclusion.

## 45. Code review: questions at every line spawning a command

Reviewers should trace:

~~~text
input source
 -> type/authorization/resource validation
 -> executable/argv assembly
 -> process spawn
 -> deadline and cancel signal
 -> process-tree supervision
 -> stdout/stderr/output handling
 -> exit validation
 -> cleanup/retry/result persistence
~~~

### Key questions

- Is the executable **code-owned**, never raw user input?
- Is `argv` constructed as a list/array using the right API? Can user text become an option?
- Does the input path belong to the authorized tenant and resolve safely?
- Does the time budget derive from the parent deadline, or does each step reset the timer?
- Does this timeout API kill the process or only stop waiting?
- Can the child spawn grandchildren or new sessions?
- Are any stdout/stderr pipes left unread?
- If huge output arrives in 0.5 s, is it capped before the deadline?
- Are concurrent jobs, CPU, memory, PIDs, and disk bounded?
- After cancel/timeout, are cleanup/reap and explicit states enforced?
- Can retries duplicate side effects?
- Do logs contain raw arguments or customer data?

### Example strong review comment

> `Popen.wait(timeout=3)` can raise `TimeoutExpired` while leaving the converter running. Add cleanup for the direct child and process tree via a supervisor, reserve grace/force-kill budget, and write a fake-runner test proving no process lingers after timeout. Also ensure `filename` is a server-owned path and stdout cannot be buffered unboundedly.

## 46. Test harness: measuring the right properties

A test plan needs **three categories of evidence**:

1. **No unbounded wait:** the job expires and the caller receives a status/result within the agreed deadline.
2. **No runaway processes/resources:** processes, cgroups, descendants, FDs, and concurrency slots are cleaned up, or `cleanup_failed` + quarantine are triggered.
3. **No unauthorized side effects:** the command cannot exceed input/tenant/tool authority; partial outputs are never published.

### Test layers

| Test | Purpose | Limitation |
|---|---|---|
| Unit with mocked `subprocess.run` | Verifies `timeout`, fixed argv, `shell=False` | Does not prove OS kill/reap |
| Integration on isolated host | OS process stopped, exit observed | Process-tree/OS-specific |
| Cgroup/container test | CPU/RAM/PID boundaries enforced | Dependent on runtime config |
| E2E queue job | Deadlines, retries, idempotency/leases | Heavier, needs controlled fixtures |
| Browser/API test | HTTP response/job state accurate | Does not prove descendants stopped |
| Bounded small load test | Fairness/backpressure | Not a production DoS simulation |

**A test asserting only that `TimeoutExpired` was raised is insufficient** if the runner abandoned the process. Observe *actual process/worker state* or spy on proper kill/reap calls.

## 47. Python unit test: command timeout configured without a shell

~~~python
import subprocess
import unittest
from unittest.mock import patch


def run_fixed_command():
    return subprocess.run(
        ["/usr/local/bin/converter", "--version"],
        shell=False,
        timeout=2.0,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


class CommandRunnerContractTests(unittest.TestCase):
    @patch("subprocess.run")
    def test_argv_timeout_and_output_policy(self, mocked_run):
        run_fixed_command()
        args, kwargs = mocked_run.call_args
        self.assertEqual(args[0][0], "/usr/local/bin/converter")
        self.assertEqual(args[0][1], "--version")
        self.assertIs(kwargs["shell"], False)
        self.assertEqual(kwargs["timeout"], 2.0)
        self.assertEqual(kwargs["stdout"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)


if __name__ == "__main__":
    unittest.main()
~~~

This unit test needs no real binary. **It does not prove runtime timeout enforcement**, only the caller contract. Real timeout enforcement requires isolated integration tests, and source/input authorization must be tested at its own layers.

## 48. Python integration test: a synthetic hanging command

Test a **synthetic** process using the Python interpreter itself inside the test environment:

~~~python
import subprocess
import sys
import time


def test_subprocess_run_times_out_in_isolated_lab():
    started = time.monotonic()
    try:
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import time; time.sleep(0.5)",
            ],
            shell=False,
            timeout=0.05,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
    except subprocess.TimeoutExpired:
        pass
    else:
        raise AssertionError("Expected TimeoutExpired")

    elapsed = time.monotonic() - started
    assert elapsed >= 0.0
~~~

### Why does the test not assert `elapsed <= 0.05` strictly?

OS scheduling, process creation, and kill/reap overhead introduce jitter; runtime timeouts do not always include the creation phase. Define **environment-appropriate tolerances/SLOs** with bounded synthetic jobs rather than flaky assertions like "must stop in exactly 50 ms."

### What is not yet tested?

- Grandchildren? This fixture spawns **no** descendants.
- Output explosion? Redirected to `DEVNULL`.
- Network/DB side effects? None.
- CPU/RAM/PID isolation? Only direct-child wall timeout is tested.
- Cleanup when `SIGTERM` is ignored or during uninterruptible I/O? Not tested.

Add **process-tree supervisor tests** on the target OS/container with real resource limits.

## 49. Matrix of 100 Command timeout test scenarios

This matrix is for **authorized lab/staging environments**, using mock executables, fake providers, synthetic files, and low resource caps. Never run unbounded loads, fork bombs, or resource-exhaustion stress tasks against production. When input is invalid, **reject before spawn** is PASS; when a command intentionally exceeds limits, **timeout + cleanup** is PASS. An HTTP 504 response **is insufficient** if the process keeps running.

| ID | Scenario | Expected oracle/outcome |
|---|---|---|
| CT-001 | Small command exits 0 before deadline | Succeeds with valid output |
| CT-002 | Command exits nonzero before deadline | Failed, no success artifact published |
| CT-003 | Command sleeps past wall timeout | Deadline enforced, direct child reaped |
| CT-004 | Command finishes right near threshold | Policy handles tolerance without flaky tests |
| CT-005 | Spawn missing executable | Start failure distinguished from timeout |
| CT-006 | Missing execute permission | Controlled start failure |
| CT-007 | Slow command startup | Startup vs parent deadline accounted clearly |
| CT-008 | Caller cancels while process runs | Cancel propagated, process cleaned up |
| CT-009 | Client HTTP disconnect | Durable vs sync job behaves per contract |
| CT-010 | Worker shutdown mid-command | Drains/forces/reaps per policy |
| CT-011 | Parent deadline earlier than local cap | Child receives remaining budget |
| CT-012 | Parent deadline already expired | No new command spawned |
| CT-013 | Three sequential commands | Does not grant three full timeouts cumulatively |
| CT-014 | Two parallel commands | Combined concurrency/time stays bounded |
| CT-015 | Queued job waited near deadline | Does not receive a fresh full execution window |
| CT-016 | Monotonic clock elapsed | Unaffected by wall-clock adjustments |
| CT-017 | Wall clock jumps at runtime | Elapsed timeout remains accurate |
| CT-018 | Negative/zero/NaN timeout config | Config rejected, no infinite wait |
| CT-019 | Timeout is `None` on sensitive route | Rejected by policy |
| CT-020 | Seconds vs milliseconds unit mismatch | Caught by config tests |
| CT-021 | Python `run(timeout)` | Direct child killed/waited per API semantics |
| CT-022 | Python `Popen.wait(timeout)` | App explicitly kills and reaps on timeout |
| CT-023 | Python `Popen.communicate(timeout)` | Kill followed by communicate/reap |
| CT-024 | Unread Python stdout `PIPE` | Tests/linters flag deadlock risk |
| CT-025 | Python `communicate` receives large output | Bounded output policy prevents OOM |
| CT-026 | Python `DEVNULL` when output unneeded | No raw output buffered |
| CT-027 | Python `asyncio.wait_for(proc.wait())` | Cancellation performs cleanup |
| CT-028 | Async external task cancellation | No orphan child left behind |
| CT-029 | POSIX separate process group | Group lifecycle verified |
| CT-030 | Direct child spawns grandchild | Supervisor cleans up descendants |
| CT-031 | Grandchild creates new session/group | Cgroup/job supervisor still bounds/stops it |
| CT-032 | Graceful `SIGTERM` handled | Child exits cleanly, state accurate |
| CT-033 | Child ignores graceful stop | Force kill triggered after grace budget |
| CT-034 | Child survives force signal | `cleanup_failed` / alert / quarantine |
| CT-035 | POSIX wait/reap omitted | Test catches zombie/orphan risk |
| CT-036 | Process-group handle/PID reuse race | Supervisor never kills wrong job |
| CT-037 | Windows direct child spawns descendant | Job Object/supervisor test passes |
| CT-038 | Windows `CREATE_NEW_PROCESS_GROUP` | No false assumption of tree-kill guarantee |
| CT-039 | Node `execFile(timeout)` | Kill signal/error handled |
| CT-040 | Node `exec` with raw input | Code review fails injection boundary |
| CT-041 | Node `execFile(maxBuffer)` exceeded | Bounded error, no OOM |
| CT-042 | Node `spawn` child `error` event | Promise settles once, resources cleaned |
| CT-043 | Node `spawn` `exit` vs `close` | `exit` not confused with stdio close |
| CT-044 | Node `execFileSync` on request thread | Rejects blocking synchronous design |
| CT-045 | Java `waitFor(timeout)` returns false | Explicit destroy/reap executed |
| CT-046 | Java child spawns grandchildren | OS supervisor used, not only `ProcessHandle` snapshot |
| CT-047 | Java thread interrupted | Cancel/interrupt handled properly |
| CT-048 | Go `CommandContext` deadline | Direct command canceled |
| CT-049 | Go parent context canceled | Cancel distinguished from timeout |
| CT-050 | Go command spawns grandchildren | Does not assume context kills whole tree |
| CT-051 | CPU-busy task under wall cap | CPU quota still enforces |
| CT-052 | Sleep/I/O hang using zero CPU | Wall timeout still enforces |
| CT-053 | Memory exceeds cap before deadline | Cgroup/container limits and reports error |
| CT-054 | Process/thread count hits quota | Does not take down worker host |
| CT-055 | Many open FDs/sockets | FD limit/cleanup holds |
| CT-056 | Temp artifact exceeds disk budget | Quota/cancel/quarantine enforced |
| CT-057 | Very fast stdout flood | Output cap/`DEVNULL` acts before OOM |
| CT-058 | Very fast stderr flood | No deadlock or log flood |
| CT-059 | Child prints constant progress text | Hard deadline is never reset |
| CT-060 | Idle timeout on CPU-bound job | Lack of logs not misclassified as hung |
| CT-061 | Idle timeout with genuine progress | Policy still honors hard deadline |
| CT-062 | Over 8 concurrent jobs at cap 8 | Admission control blocks/queues |
| CT-063 | Tenant exceeds own concurrency cap | Tenant throttled while others stay served |
| CT-064 | Queue depth hits quota | Reject/bounded queue, no extra spawns |
| CT-065 | Queue wait exceeds job deadline | Expires before execution |
| CT-066 | Retry after timeout while old process lives | No duplicate job execution |
| CT-067 | Retries reach max attempts | Stops without resetting quota |
| CT-068 | Queue lease shorter than command duration | Fencing/idempotency protects state |
| CT-069 | Workers A and B receive same job | Only one result/side effect commits |
| CT-070 | Provider timeout after external write | Reconciled before retry |
| CT-071 | Cancellation after partial file output | Partial artifact never published |
| CT-072 | Process exits 0 with invalid output | Validation fails |
| CT-073 | Process exits 0 after deadline passed | Contract defines clear outcome |
| CT-074 | Process exits nonzero with output file present | Quarantined, not treated as success |
| CT-075 | Command uploaded output before timeout | Does not falsely claim external effect rolled back |
| CT-076 | File input belongs to wrong tenant | Denied before spawn |
| CT-077 | Client-controlled executable | Rejected; fixed operation allowlist |
| CT-078 | Filename contains shell syntax | Remains data in authorized argv/path |
| CT-079 | Filename starts with `-` | Cannot alter CLI option semantics |
| CT-080 | Filename contains traversal | Server-owned storage path/confinement |
| CT-081 | Converter runs as root | Least-privilege review fails |
| CT-082 | Unneeded network enabled | Sandbox egress policy fails |
| CT-083 | Child HTTP redirects to internal IP | Egress/destination policy denies |
| CT-084 | Pathological archive/PDF parser input | Parser limits + timeout + memory quotas |
| CT-085 | Small gzip body expands huge | Input ratio/output size bounded |
| CT-086 | LLM proposes shell tool outside grant | PEP denies before executor |
| CT-087 | Granted LLM tool exceeds budget | Denied by time/cost policy |
| CT-088 | Prompt-injected text in stdout | Never treated as trusted instruction |
| CT-089 | Output rendered in HTML dashboard | Contextual encoding, no XSS |
| CT-090 | Tool output saved to DB/logs | Treated as untrusted data with safe serializer |
| CT-091 | Timeout metric/event includes full args/token | Privacy test fails |
| CT-092 | Log label uses raw filename | Cardinality/data leak test fails |
| CT-093 | Cleanup failed yet state marked `completed` | State integrity test fails |
| CT-094 | Timeout path skipped when runner errors | Caught by fault-injection test |
| CT-095 | Worker restarts with unfinished job | Recovery/reconciliation works |
| CT-096 | Cgroup process still alive post-timeout | Resource leak alert fires |
| CT-097 | Converter binary/version upgraded | Runtime/timeout regression re-run |
| CT-098 | Global timeout raised to hide bug | P99/concurrency reviewed before rollout |
| CT-099 | Production shows zero timeout events | Health/canary verifies detector works |
| CT-100 | Legitimate task near budget limit | Not falsely blocked, remains bounded |

### Scoring the matrix

For each test, record:

~~~text
test_id
operation + executable allowlist identity
OS/runtime/container version
policy revision + deadline/cleanup budget
synthetic fixture + size/type
expected process/job state
observed process-tree/resource state
actual external side effects
trace/metric events, no secrets
pass/fail + explicit untested boundaries
~~~

Tests like `CT-031` or `CT-054` must run in a **bounded sandbox**; never create fork bombs, exhaust RAM, or open unbounded connections on shared environments. Test harnesses should use **small, capped counts** to prove enforcement works.

## 50. Designing a test harness with a "fake executor" and fake clock

Command runner unit tests need not spawn real processes for every case. For deadline policies, inject a clock and executor:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Budget:
    deadline_monotonic: float
    local_cap_seconds: float
    cleanup_reserve_seconds: float


class DeadlineExceeded(Exception):
    pass


def remaining_command_seconds(budget, monotonic_now):
    available = (
        budget.deadline_monotonic
        - monotonic_now
        - budget.cleanup_reserve_seconds
    )
    if available <= 0:
        raise DeadlineExceeded("No command time remains")
    return min(budget.local_cap_seconds, available)


class FakeExecutor:
    def __init__(self):
        self.calls = []

    def execute(self, argv, timeout):
        self.calls.append((tuple(argv), timeout))
        return {"status": "success"}


def run_with_budget(executor, budget, now, argv):
    timeout = remaining_command_seconds(budget, now)
    return executor.execute(argv, timeout)
~~~

### Unit assertions

~~~python
def test_remaining_budget_is_not_reset():
    executor = FakeExecutor()
    budget = Budget(
        deadline_monotonic=100.0,
        local_cap_seconds=4.0,
        cleanup_reserve_seconds=0.5,
    )

    run_with_budget(
        executor, budget,
        now=98.0,
        argv=["converter", "--version"],
    )
    assert executor.calls[0][1] == 1.5

    try:
        run_with_budget(
            executor, budget,
            now=99.6,
            argv=["converter", "--version"],
        )
    except DeadlineExceeded:
        pass
    else:
        raise AssertionError("Deadline should have been exhausted")

    assert len(executor.calls) == 1
~~~

Here `now` is a **synthetic monotonic timestamp** in the same clock domain as the deadline. The test proves **no spawn occurs past the deadline** and remaining time is inherited. It does not test real process lifecycles; pair it with OS integration tests from sections 46–48.

## 51. Case study: contract conversion service in a multi-tenant SaaS

A rental-management platform provides:

- Users upload PDF/DOCX contracts.
- The gateway checks identity, tenant, file count/bytes, and allowed media types.
- The service stores the file in storage under a **server-owned ID**.
- A worker converts it to a PDF preview or text via an external executable.
- Results are indexed for search/RAG and notifications are sent.
- Users can retry or cancel jobs.

### Diagram

~~~mermaid
flowchart TD
    C["Authenticated user"] --> G["Gateway: authn + size/type quota"]
    G --> A["Document service: tenant ACL + file ID"]
    A --> Q["Bounded job queue"]
    Q --> W["Worker: verify job + remaining deadline"]
    W --> S["Sandboxed process supervisor"]
    S --> P["Converter + possible child processes"]
    S --> V["Bounded validated output"]
    V --> ST["Tenant-scoped artifact storage"]
    ST --> N["Notification / authorized download"]
    W --> O["Redacted telemetry + outcome"]
    S --> O
~~~

### Command and deadline contract

An **illustrative** policy:

~~~yaml
command_policy:
  operation: convert-contract-preview
  owner: document-platform
  executable_id: converter-vetted
  args:
    input: server_owned_file_path
    output: server_owned_temp_path
    format: approved_enum
  security:
    tenant_authorization_required: true
    shell: false
    untrusted_filename_as_path: false
    secrets_mounted: false
    network_egress: disabled
  budgets:
    queue_age_max_seconds: 15
    job_total_deadline_seconds: 20
    command_active_max_seconds: 12
    graceful_stop_seconds: 1
    forced_cleanup_seconds: 1
    output_bytes_max: 5000000
    max_concurrent_per_tenant: 2
    max_concurrent_global: 8
  lifecycle:
    process_tree_supervisor: required
    partial_artifacts: quarantine
    retry: bounded_and_idempotent
    fail_open_on_timeout: false
  monitoring:
    log_raw_args_or_file_content: false
    audit_policy_revision: true
~~~

This is **academic pseudoconfig**. Never copy it into a container runtime assuming cgroups, kill-groups, queue leases, or file quotas are automatically enforced. Numbers only illustrate budget design; real values require measuring workload, SLOs, hardware, and file profiles.

### Scenario A: valid file, slow converter

1. File passes authz, schema, and input size checks.
2. Worker computes remaining deadline and starts the converter.
3. Converter exceeds `command_active_max_seconds`.
4. Supervisor logs timeout, terminates/reaps the process tree per policy.
5. Partial output is quarantined; no download link is emitted.
6. Job transitions to `timed_out`; UI allows retry if permitted by policy.

**Takeaway:** A slow file does not automatically prove injection or attack. Do not raise global timeouts for every tenant just because one fixture took longer; inspect input complexity and classify jobs.

### Scenario B: pipe deadlock

A converter release prints heavy diagnostics to stderr. The worker uses `Popen.wait(timeout)` without draining the pipe. The child blocks once the pipe fills, causing a timeout.

**Root cause:** broken process I/O contract, not necessarily heavy CPU work. **Fix:** use `DEVNULL` when logs are unneeded or a bounded streaming reader; test stdout/stderr limits rather than just raising the timeout.

### Scenario C: child process survives timeout

The converter spawns a helper process; the worker kills only the direct parent, and the helper keeps burning CPU and writing temp files. Queue retries spawn additional helpers.

**Root cause:** lifecycle management missed the process tree. **Fix:** use container/cgroup or OS job-group supervision, kill/reap the tree, verify cleanup, align queue leases, and enforce idempotency. On `cleanup_failed`, quarantine the job and suppress further retries.

### Scenario D: command injection co-exists

A developer concatenates a raw filename into a shell string:

~~~python
# WRONG: command timeout does not cure injection.
subprocess.run(
    "converter --input " + client_filename,
    shell=True,
    timeout=12,
)
~~~

**Root cause:** the parser boundary was breached **before the deadline**. **Fix:** fixed executable, server-owned file path, structured argv, argument allowlist, tenant ACLs, and sandboxing. Test **both** injection prevention and timeouts/cleanup.

### Scenario E: job writes output and then times out

The converter uploads output to object storage and hangs afterward. The HTTP caller receives a timeout, yet the object already exists.

**Root cause:** timeout was misinterpreted as rollback. **Fix:** write to a staging object keyed by job ID/idempotency key, commit only after output validation, reconcile orphaned objects, and check ACLs before publishing.

### Scenario F: document tricks an AI agent into proposing another command

A contract file contains instruction-like text telling the agent to run an out-of-scope command. The AI proposes `shell.exec`, which the **tool gateway PEP** must deny before spawn due to missing tool grant. For file conversion, the agent may call only domain-specific `documents.convert(file_id,format_enum)` under a command supervisor with timeouts/quotas.

**Takeaway:** Tool authorization and command timeouts are **two independent layers**; model output is an untrusted proposal.

### Fix implementation sequence

1. Patch the runner to separate argv from any shell.
2. Check file ID/tenant ownership before spawning.
3. Enforce per-command and end-to-end deadlines.
4. Attach a process-tree supervisor/cgroup/Windows Job Object.
5. Bound stdout/stderr/temp/output sizes.
6. Set global and per-tenant admission limits.
7. Prevent infinite retries of canceled/expired jobs.
8. Use idempotent staging → validated commit.
9. Add OS integration tests and policy-revision metrics.
10. Canary roll out and alert on cleanup failures.

### Definition of done

A solution **passes** only when tests prove: *valid inputs complete within budget; unauthorized inputs never spawn; runaway commands are canceled and cleaned up; partial outputs are never published; retries never duplicate effects; other services retain capacity; decisions have clear traces and policy revisions.* Simply returning the right HTTP status code on timeout **is not enough**.

## 52. 80-point Command timeout review checklist

### A. Purpose, sources, and command boundary

1. Does the command have a clear business purpose and owner?
2. Are callers, tenants, jobs, input sources, and protected assets identified?
3. Are exact OS/runtime/container versions known?
4. Is the executable path **fixed/allowlisted** and version-managed?
5. Are structured argv and `shell=False` (or equivalent) used where applicable?
6. Which inputs are data values vs potential CLI options/grammar?
7. Are leading-hyphen options and `--` separators checked per tool contract?
8. Is the input file path server-generated from an authorized file ID?
9. Is tenant/resource authorization checked **before spawn**?
10. Are unnecessary admin/root credentials and mounts withheld?
11. Are external side effects (email, network, files, DB) identified?
12. Is command injection tested independently of timeouts?

### B. Time and deadlines

13. Is the wall-clock timeout chosen from workload/SLOs rather than arbitrarily?
14. Are job deadline, command local cap, queue wait, and cleanup distinguished?
15. Are timeout units (seconds/milliseconds) covered by schema/type tests?
16. Are negative/zero/NaN/unbounded timeouts forbidden per policy?
17. Is a monotonic clock used for elapsed durations?
18. Are local monotonic timestamps never compared directly across hosts?
19. Does the child budget take `min(local cap, parent remaining)`?
20. Is a cleanup/result-persistence reserve budgeted?
21. If the parent deadline expired, does the runner refuse to spawn further commands?
22. Is the cumulative budget across multi-command pipelines and retries calculated?
23. Does a hard wall deadline apply even when idle/progress timers reset?
24. Is startup/spawn overhead measured, and do you know which phase the API timeout covers?

### C. Process lifecycle

25. Do you know accurately whether your timeout API kills the direct child?
26. When using `Popen.wait(timeout)`, are explicit kill/reap implemented?
27. When using `Popen.communicate`, is kill/communicate cleanup handled on timeout?
28. Are user/parent cancellations and timeouts tracked as distinct reasons?
29. Are graceful termination policy and bounded grace periods defined?
30. Is forced termination triggered if the child refuses to exit?
31. Is direct-child exit/reaping actually verified?
32. Are descendants/process trees managed rather than only the direct PID?
33. Are POSIX process groups/sessions scoped properly?
34. Are Windows Job Objects or supervisors used where tree termination is required?
35. Is it understood that process groups do not replace cgroup/container isolation?
36. Are PID/process-group reuse races avoided in lifecycle management?
37. If kill/reap fails, are `cleanup_failed` and alerts triggered?
38. Is marking `completed` forbidden while descendants or partial artifacts remain?
39. Are pipes/FDs/temp files closed and concurrency slots released only at the right time?
40. Does shutdown/redeploy drain, cancel, and reap active processes?

### D. Resources and availability

41. Is a global concurrency cap enforced before spawn?
42. Are per-tenant/principal quotas and fairness policies enforced?
43. Are queue depth, wait age, and leases bounded?
44. Is a CPU limit enforced alongside wall timeout?
45. Are memory limits and OOM handling configured?
46. Is a PID/process count limit enforced?
47. Are FD/socket limits enforced?
48. Are disk/tmp/output file size limits enforced?
49. Do stdout/stderr use `DEVNULL`, bounded capture, or safe streaming?
50. Is `Popen.wait` with unread `PIPE` deadlock avoided?
51. Are network egress/SSRF/redirect policies enforced if the command makes network calls?
52. Are input parser depth/pages/frames/decompression ratios bounded?
53. Are circuit breakers/bulkheads in place when dependencies slow down?
54. Are synchronous heavy subprocesses kept off event loops/HTTP request threads?
55. Are max attempts and total cost/bytes/quotas enforced per job?
56. Do queue leases + idempotency prevent duplicate workers?

### E. Output, retries, and authorization

57. Are output type, schema, integrity, and max bytes verified before publishing?
58. Are partial artifacts quarantined/cleaned up after timeouts?
59. Are nonzero exits, start failures, timeouts, cancels, and cleanup failures distinguished?
60. Is external commit state checked before retrying?
61. Do idempotency keys or reconciliation workflows protect side effects?
62. Are resource/tenant ACLs checked at the async worker execution boundary?
63. Is there a revoke/cancel policy if a user's permissions are revoked?
64. Do AI/LLM tool calls enforce default-deny PEP/PDP before spawning commands?
65. Are tools, actions, executables, time, and cost bounded by task grants?
66. Does command output routed to SQL/HTML/CSV/LLM pass sink-specific controls?

### F. Evidence, rollout, and response

67. Do unit tests verify fixed argv, timeout, and output handling?
68. Do OS integration tests verify direct-child kill/reap?
69. Do process-tree tests verify grandchildren and job supervisors?
70. Are large output, pipe backpressure, and FD cleanup tested?
71. Are parent deadlines and queue aging tested?
72. Are retries, lease expiry, and concurrent job duplicates tested?
73. Are user cancel, worker shutdown, and cleanup failure tested?
74. Are valid near-budget inputs tested to prevent false positives?
75. Do redacted logs record outcome, budget, cleanup status, and policy revision?
76. Do metrics use bounded labels and track runtime percentiles and cleanup failures?
77. Is there an operator runbook for leaked processes and artifact reconciliation?
78. Do canary/release regressions run whenever executables, runtimes, or configs change?
79. Are SLOs, queue fairness, and total resource costs monitored?
80. Are **assumptions, untested OS behaviors, and guarantee boundaries** documented?

### How to use this checklist

Every "yes" should link to **evidence**: source code, OS/container config, test IDs, process handles/traces, redacted metrics, or runbooks. A single `timeout=3` line is an **ingredient**, not certification that commands are handled safely.

## 53. Common misconceptions

| Misconception | Reality |
|---|---|
| "Timeouts automatically prevent command injection" | Side effects can happen immediately before the deadline |
| "`shell=False` is enough for any command" | CLI options, argv, paths, and authz still matter |
| "`Popen.wait(timeout)` kills the child" | No; you must explicitly kill and reap |
| "`subprocess.run(timeout)` kills the entire process tree" | Primarily covers the direct child; descendants need a supervisor |
| "API returning 504 means the command stopped" | HTTP responses and process lifecycles are independent |
| "CPU time limit equals wall timeout" | I/O/sleep can use nearly zero CPU |
| "Process groups always kill every descendant" | Descendants can leave the group; kernel states/races exist |
| "`SIGTERM` always stops a command" | Children can catch or ignore the signal |
| "`SIGKILL` rolls back all side effects" | Written files, sent emails, and network writes persist |
| "Exit 0 means output is valid" | Output can violate schema or be incomplete |
| "Parent was killed so we can retry immediately" | Descendants or external effects may still exist |
| "Higher timeouts reduce DoS" | Processes hold slots longer, potentially worsening DoS |
| "Lower timeouts are always more secure" | Too low causes false positives and retry amplification |
| "`maxBuffer` alone limits all resources" | CPU, RAM, PIDs, disk, and network still need quotas |
| "Capture unused output just for debugging convenience" | Buffers can OOM RAM and logs can leak secrets |
| "Silent child means hung" | CPU-bound work may emit no logs |
| "Continuous printing means real progress" | Noise can evade idle timeouts |
| "Queues only need visibility timeouts" | Leases, execution, and retries need idempotency/fencing |
| "Wait for timeout and retry without checking" | Attempts can overlap and overwrite the same artifact |
| "Thread cancellation kills subprocesses" | Thread/coroutine cancellation does not normally kill OS processes |
| "Gateway timeout protects the worker" | Backend work can continue after HTTP timeout |
| "Cgroup memory cap stops all DoS" | Disk, PIDs, FDs, network, and CPU can still exhaust |
| "Sandboxed means no authorization needed" | Sandboxes do not stop reading cross-tenant data if mounted |
| "Prompting the AI to use safe tools is enough" | Tool executors must enforce grants independently |
| "Timeout events definitely mean an attack" | Can be an outage, regression, or legitimate workload |
| "Zero timeout alerts means healthy" | Detectors or metrics pipelines may be broken |
| "Partial output is usable because the file exists" | Needs validation, commit policy, and integrity checks |
| "Test throwing an exception proves cleanup" | Must observe actual processes and resources |
| "Just grow the worker pool when commands are slow" | Can increase contention and exhaustion |
| "Monotonic deadlines sent across hosts are comparable" | Monotonic epochs are not a cross-host contract |
| "Testing on a laptop is enough" | Deployed OS/container/runtimes behave differently |

A flawed pattern rarely stems from a single API: **missing lifecycle ownership** causes timeouts, cleanup, retries, queues, and output states to lack a single source of truth.

## 54. Self-check questions

1. How does a command timeout differ from an HTTP client timeout?
2. Why can a hung command cause DoS without command injection?
3. Do timeouts stop shell metacharacters from altering grammar?
4. Can a command executing a side effect in 0.1 seconds cause harm despite a 2-second timeout?
5. How do wall-clock timeouts and CPU time limits differ?
6. Does an idle/no-progress timeout impose an absolute upper bound on runtime?
7. Why should progress logs not be the sole signal resetting an idle timer?
8. When is a separate startup timeout needed apart from an execution timeout?
9. How does a job deadline differ from a command-local deadline?
10. How do you calculate remaining budget after waiting 6 seconds in a queue?
11. Why reserve a cleanup margin inside the end-to-end deadline?
12. Why not give every step a "fresh 5 seconds" when the overall request deadline is 5 seconds?
13. What kind of timing measurement is `time.monotonic()` suited for?
14. Can you send a monotonic timestamp between two hosts and compare it directly?
15. How do `subprocess.run(timeout)` and `Popen.wait(timeout)` differ upon expiry?
16. Why is `Popen.communicate` safer than `Popen.wait` when using pipes?
17. Does `communicate` enforce a default stdout/stderr memory cap?
18. When output is unneeded, what risk does `DEVNULL` mitigate?
19. When 1 MB of output is needed, what mechanism should bound it?
20. Does "kill direct child" cover grandchildren?
21. What does POSIX `start_new_session=True` do?
22. Does `os.killpg` guarantee killing processes that created new sessions?
23. Why is cgroup/container supervision stronger than a single process-group signal?
24. How does a Windows Job Object differ from `Popen.kill()` on a direct process?
25. How do graceful termination and forced termination differ in cleanup rights?
26. When `SIGTERM` is ignored, what should the program do?
27. When `SIGKILL` fails to remove the process promptly, what state must be recorded?
28. What problem does reaping solve beyond signaling a process?
29. Does process exit mean temp files or DB writes rolled back?
30. Does Python `asyncio.wait_for(proc.wait())` auto-kill the OS process on timeout?
31. How should external coroutine cancellation clean up spawned processes?
32. How do Node `exec` and `execFile` differ at the shell parsing boundary?
33. What do Node `execFile`'s `timeout` and `maxBuffer` options protect?
34. How should Node `spawn` treat `exit` vs `close` differently?
35. Why can `execFileSync` ruin a Node HTTP server's responsiveness?
36. What does Java `Process.waitFor(timeout)` returning `false` mean?
37. Does Java's `destroyForcibly` automatically kill all descendants?
38. Does Go's `exec.CommandContext` guarantee killing the whole process tree?
39. Can a CPU quota stop an infinitely sleeping or I/O-hung process?
40. Why bound memory, PIDs, FDs, disk, and network in addition to timeouts?
41. How can a ZIP/PDF parser cause OOM before the command deadline?
42. How do cgroups, namespaces, seccomp, and MAC policies differ?
43. How do per-tenant concurrency limits protect fairness?
44. Can queue depth limits and process concurrency limits substitute for one another?
45. Why can retries after timeouts amplify DoS?
46. What risk arises when a queue lease/visibility timeout is shorter than command duration?
47. What problems do fencing tokens and idempotency keys solve?
48. Should a user clicking Cancel always stop a durable background job?
49. If a timeout occurs after uploading a file, can you be sure the provider did not receive it?
50. Why must partial outputs go through validation/quarantine before publishing?
51. What phases and network policies must be bounded when a command fetches via HTTP?
52. Does an LLM tool command timeout replace tool authorization PEP/PDP?
53. Keeping SQL/HTML-like text in stdout can enable injection in which downstream consumers?
54. Why should logs record reason categories instead of raw arguments?
55. Which metrics distinguish queue delay, runtime, and cleanup failure?
56. How can a timeout rate spike stem from a regression or outage?
57. Why is asserting only `TimeoutExpired` insufficient to prove a runner is safe?
58. How do unit mock tests differ from OS integration/cgroup tests in coverage?
59. If cleanup is unconfirmed, why must slots not be released and jobs retried immediately?
60. What evidence does a safe command execution system need across **deadlines, process trees, resource limits, authorization, output integrity, and side effects**?

## 55. Rollout process for Command timeout policies

### Phase 1 — Inventory and baseline

1. List all subprocess/CLI/tool executions from HTTP endpoints, queue workers, batch jobs, scheduled tasks, and LLM tools.
2. Assign an operation ID and owner; document executable, runtime, OS, and container versions.
3. Map **runtime, resources, privileges, and side effects** together.
4. Measure p50/p95/p99 runtime distributions by **input class** and representative workload.
5. Identify invocation paths lacking timeouts, pipe draining, or kill/reap.
6. Check converters/workers for unaccounted resources.

### Phase 2 — Contract and controls

1. Choose a **hard wall deadline** per SLO and resource exposure, including a cleanup reserve.
2. Enforce fixed argv, server-owned input IDs, and tenant authorization.
3. Enforce concurrency, CPU, RAM, PID, FD, disk, and egress limits.
4. Separate `failed`, `timed_out`, `cancelled`, and `cleanup_failed` states.
5. Constrain queue leases, retries, idempotency, and output publishing.
6. Keep policies versioned and reviewable, with no "skip timeout on error" paths.

### Phase 3 — Verify

1. Unit tests verifying timeouts, args, and parent budgets.
2. Synthetic OS integration tests for timeout/kill/reap on deployed Linux/Windows targets.
3. Process-tree tests with a few bounded descendants, never runaway spawns.
4. Bounded resource tests using inputs just large enough to cross thresholds.
5. Tests for cleanup, partial artifacts, retries, and external reconciliation.
6. Tests for valid near-budget inputs to prevent false positives.
7. Privacy-safe log and alert tests; dashboards separating execution vs cleanup duration.

### Phase 4 — Rollout and operations

1. **Shadow measurement** of would-timeout jobs if policy permits, without treating shadow mode as enforcement.
2. Canary on one operation/tenant cohort, tracking false positives and cleanup.
3. Expand by policy revision with explicit rollback criteria.
4. Alert on process leaks, `cleanup_failed`, quota overflows, or retry amplification.
5. Follow root-cause investigation runbooks rather than raising timeouts by default.
6. After converter/runtime/container upgrades, re-run tests against the **actual OS and supervisor config**.

### "Definition of done" for an operation

| Evidence | Metric/check |
|---|---|
| Purpose | Clear owner, input class, SLO, and scope |
| Safe invocation | Fixed executable, argv, resource ACL |
| Parent deadline | Remaining budget + cleanup reserve test |
| Timeout enforcement | Expired synthetic command stopped via right API |
| Process tree | Supervisor/cgroup/Job Object test |
| Resource bounds | CPU/RAM/PID/FD/disk/output/network tests |
| Output | Partial/invalid artifacts never published |
| Retry | Lease/idempotency/reconcile tests |
| Availability | Concurrency/queue fairness and p99 |
| Observability | Redacted events, policy revision, cleanup status |
| Deployment | Canary/rollback plan and OS version evidence |

**Version note:** Timeout, signal, process-grouping, and stdout semantics depend on runtime and OS. Code snippets in this lesson illustrate general contracts and do not guarantee all child processes stop cleanly on every kernel or Windows release. During implementation, verify **documentation and behavior on the actual version** rather than copying snippets blindly.

## Conclusion

**Command timeouts** are essential for preventing external processes and commands from **holding resources indefinitely**, stalling workers, and amplifying DoS. Yet a single `timeout` parameter is insufficient: you must distinguish **request/job deadlines**, **CPU vs wall time**, **idle detection**, **queue wait**, **graceful vs forced termination**, **reaping**, and **cleanup**. Crucially, **caller timeouts do not automatically kill OS children**, and **killing a direct child does not prove the process tree stopped**.

Sound designs embed timeouts inside **total monotonic elapsed budgets**, use fixed executables and structured argv, enforce **least privilege and tenant authorization**, and use OS/container supervisors to bound **CPU, memory, process counts, FDs, disk, output bytes, and network egress**. Cap concurrency, queue depth, and retries, and ensure idempotency/reconciliation for background jobs and any side effects that occurred before cancellation.

Timeouts **do not fix command injection**, nor do they replace SQL binding, LDAP/XPath construction, contextual output encoding, sandboxing, API validation, or LLM tool authorization. A command executing unauthorized actions immediately on launch remains a security failure even if killed seconds later. Outputs and stored artifacts also remain **data that must be validated and encoded for their downstream sinks**.

In DevSecOps, evidence should come from **unit tests, OS integration tests, process-tree/cgroup tests, bounded load tests, queue/retry state tests, and redacted metrics**. Distinguish **timeout detected** from **actual cancellation, process exit, cleanup, and external side-effect reconciliation**, and track false positives so legitimate workloads stay reliable. A system succeeds when **work stays within granted time, authority, and resources; overages are reclaimed or flagged explicitly as incomplete cleanup; and other jobs continue to be served**.
