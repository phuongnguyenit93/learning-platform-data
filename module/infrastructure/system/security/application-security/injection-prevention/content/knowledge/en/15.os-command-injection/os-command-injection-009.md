# Process Timeout: Limiting Execution Time to Reduce the Impact of OS Command Injection

## 1. What Is Process Timeout and What Problem Does It Solve?

**Process timeout** is the time limit a program allows a *child process* to execute or wait for completion. If the process exceeds the limit, the application must handle the expired state: request termination, reclaim resources, return a controlled error, and record events for observability.

In the **Injection Prevention** module, OS command injection occurs when untrusted data is interpreted as **operating system command syntax, shell syntax, or parameters with execution meaning**. For example, a backend invoking an image converter, document scanner, or file processor by constructing a shell command from HTTP input can grant user data control over which program executes.

**Timeouts do not prevent command injection.** If an unintended command is launched, damage can happen before the timer expires. A timeout is solely a **defense-in-depth layer**, specifically helping bound how long a process can occupy CPU, memory, file descriptors, network connections, and service worker slots.

This lesson belongs to the **OS command injection** chapter, focusing on the question: **how to set process timeouts properly, control process cancellation, and bound resources without mistaking them for injection-prevention measures?**

After this lesson, readers can:

- Distinguish **command execution time**, **end-to-end request deadline**, **I/O wait time**, and **cleanup time**.
- Use process-API timeouts in Node.js, Python, Java, and Go.
- Recognize that terminating a **direct child process** does not necessarily terminate **the entire process tree**.
- Combine timeouts with argument vectors, allowlists, least privilege, output limits, concurrency limits, and sandboxing.
- Design tests for fast commands, timed-out commands, child-spawning commands, blocked I/O, and client cancellations.

## 2. Trust Boundary of a Process Invocation

Consider a file-processing API on Linux where the backend invokes an installed command-line program to compute a checksum:

```text
HTTP request:  GET /api/documents/terms/checksum
                  |
                  v
          Validate document ID
                  |
                  v
       Map to fixed file path
                  |
                  v
     execFile("/usr/bin/sha256sum",
              ["--", fixedFilePath])
                  |
                  v
          Child process + timeout
                  |
                  v
       Check exit code / output
```

This contract gives the client no authority to pick an executable or assemble a shell string. It only accepts a **permitted document code**; the backend selects the program and path. Timeout is applied **after injection-prevention measures**, to handle cases where a legitimate command still runs too long.

Comparison:

| Component | Abuse-Prone Design | Safer Design |
| --- | --- | --- |
| Executable | Program name taken directly from request | Server-fixed/allowlisted absolute path |
| Shell | String concatenation calling `sh -c`, `cmd /c` | Shell-free API passing separate executable + argv |
| Arguments | Concatenating all data into one command | Separate arguments; validate options/paths/formats |
| Timeout | Unbounded, or HTTP timeout only | Direct timeout on child, with kill and cleanup plan |
| Output | Unbounded reading of all stdout/stderr | Byte limits, streaming, or quota-enforced sinks |
| Privileges | Service runs with high privileges, broad filesystem | Dedicated user; restricted filesystem/network/CPU/memory |
| Concurrency | Unbounded number of processes | Queues and concurrency/rate limits |
| Results | Blindly trusting all output and exit status | Verify exit code, format, size, and data permissions |

### 2.1. Timeout Is Not an Escaping Technique

The following four mechanisms solve distinct problems:

1. **Avoiding shells** prevents data from being interpreted by a shell parser as control operators.
2. **Separating the argument vector** ensures each parameter is passed to the executable as an individual element; target-program option/argument injection must still be handled.
3. **Timeouts and cancellation** limit how long an invocation can hold resources, yet cannot stop a malicious command from starting.
4. **Least privilege/sandboxing** constrains what actions a process can take, even if the command or program has bugs.

Analogously, prepared statements protect SQL syntax, whereas SQL query timeouts are an availability safeguard. You cannot replace prepared statements with SQL timeouts; the same holds for shells/OS commands.

## 3. Time Concepts to Distinguish

| Concept | Example | What Must Be Understood Correctly |
| --- | --- | --- |
| **Execution timeout** | Child may run at most 2 seconds | Must take action to terminate the process, not merely return an error to the client |
| **Wait timeout** | `waitFor(2, SECONDS)` | May only return `false` on expiry; **does not kill automatically** |
| **Deadline** | Request must finish before a fixed timestamp | Can cover queuing, validation, process, post-processing, and cleanup |
| **Idle/I/O timeout** | Stop if no output received for 5 seconds | Differs from total execution timeout; a process can emit continuous output without ending |
| **Grace period** | Allow 200 ms to exit after stop signal | Must not wait indefinitely; may need force kill |
| **Cleanup timeout** | Wait briefly to reap process/delete temp files | Cleanup time must fit inside the overall budget |
| **Output limit** | Stdout/stderr capped at 16 KiB | A volume limit, **not a time limit** |
| **Concurrency limit** | Maximum 4 simultaneous tasks | A single timeout cannot stop DoS from many parallel requests |

An illustrative plan for an API with a 3-second deadline might allocate 0.3s for parsing/queuing, 1.8s for the target program, 0.4s for cleanup, and the remainder for serialization/overhead. This is only an illustrative split; real budgets depend on SLAs, input sizes, proxy layers, and program trustworthiness.

**Do not set only an HTTP timeout.** If a reverse proxy stops waiting at three seconds while the backend leaves the child running for minutes, the client sees an error while the server remains loaded. Cancellation must propagate down to **the active resource**.

## 4. Timeout Mechanics and Process Lifecycle

```mermaid
flowchart TD
    A["Receive request + authenticate"] --> B["Validate input, allowlist program"]
    B --> C["Apply quota / acquire concurrency slot"]
    C --> D["Spawn with separate argv"]
    D --> E{"Finished before deadline?"}
    E -->|"Yes"| F["Wait for exit, check output / exit code"]
    E -->|"No"| G["Request stop / kill per policy"]
    G --> H["Reap process, clean up files/sockets/slot"]
    F --> H
    H --> I["Controlled result or error"]
```

A process manager must account for these cases:

- **Process finishes normally:** check exit code, output size and contents, close file descriptors, release slot.
- **Process errors quickly:** do not confuse business errors with timeouts. Responses must not expose raw command lines, tokens, sensitive paths, or stderr.
- **Process exceeds deadline:** send stop signal, wait with a bound, force-kill per OS if needed; confirm the process was reaped and resources cleaned up.
- **Client cancels request:** policy must specify whether the task should be cancelled or moved to a managed background job. Never silently abandon children.
- **Application restarts/crashes:** processes may keep running or leave temporary files. High-risk tasks need OS-level supervision, service managers, job objects, or appropriate cgroups.
- **Child spawns descendants:** killing the parent process **does not necessarily kill children/grandchildren**; requires process-group/tree/container boundaries.

### 4.1. SIGTERM, SIGKILL, and Platform Differences

On Unix operating systems, `SIGTERM` is typically a termination request giving the program a chance to clean up. A process can catch, delay, or ignore this signal. `SIGKILL` terminates the target process in the kernel without letting it run cleanup, yet still does not automatically guarantee descendants are killed.

On Windows, signals and process groups do not share Unix semantics. Use appropriate mechanisms such as **Windows Job Objects**, process supervision, or container/runtime tree termination; never copy `killpg` verbatim to Windows.

Even on Unix, descendants can create new sessions, leave process groups, or hold resources after the parent exits. For reliable isolation, use supervisor/cgroup/container quotas and choose target programs that do not spawn uncontrolled tasks.

## 5. Node.js: Setting Timeouts with `execFile`

In Node.js, `child_process.execFile()` runs an executable directly rather than through a shell by default. This API supports options such as `timeout`, `killSignal`, and `maxBuffer`.

Suppose the backend provides an API to compute checksums for two application-managed files. Users may only choose IDs present in the registry. Illustrative environment: **Linux with `/usr/bin/sha256sum`**; this snippet will not run verbatim on every OS.

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { z } from "zod";

const execFileAsync = promisify(execFile);

const documentIdSchema = z.enum(["terms", "policy"]);

const FILE_BY_ID = {
  terms: "/srv/app/docs/terms.txt",
  policy: "/srv/app/docs/policy.txt",
} as const;

export async function checksumDocument(rawId: unknown): Promise<string> {
  const docId = documentIdSchema.parse(rawId);
  const fixedPath = FILE_BY_ID[docId];

  try {
    const { stdout } = await execFileAsync(
      "/usr/bin/sha256sum",
      ["--", fixedPath],
      {
        shell: false,
        cwd: "/srv/app",
        env: { PATH: "/usr/bin:/bin", LANG: "C" },
        timeout: 2_000,             // milliseconds
        killSignal: "SIGKILL",      // Linux/Unix: kill child directly
        maxBuffer: 16 * 1024,       // caps each buffered stream
        windowsHide: true,
      },
    );

    const match = /^([a-f0-9]{64})\s/.exec(stdout);
    if (!match) throw new Error("UNEXPECTED_PROCESS_OUTPUT");
    return match[1];
  } catch {
    // HTTP layer decides error mapping; do not leak stderr/command.
    throw new Error("PROCESS_OPERATION_FAILED");
  }
}
```

### Example Analysis

1. `documentIdSchema` accepts only two business keys; clients cannot supply executables, shell fragments, or real paths.
2. `FILE_BY_ID` is a server-managed registry; file paths never come directly from requests.
3. `execFileAsync` takes the argument array `["--", fixedPath]`. `--` follows `sha256sum` (GNU coreutils) conventions to end option parsing, preventing filenames starting with `-` from being treated as flags.
4. `shell: false` avoids the shell parsing layer. Never convert this pattern to `exec("sha256sum " + userInput)`.
5. `timeout: 2_000` sets the limit in **milliseconds**. On expiry, Node sends the chosen signal to **the direct child**.
6. `killSignal: "SIGKILL"` in the Linux example terminates the direct child immediately without waiting on an application that might ignore `SIGTERM`. The trade-off is the process cannot clean up itself; if it has side effects or descendants, dedicated management and cleanup are required.
7. `maxBuffer` bounds data buffered by `execFile`. For commands emitting large output or unbounded streams, use `spawn` with byte/backpressure controls rather than simply raising `maxBuffer`.
8. Validate output shape rather than returning raw stdout/stderr directly to callers.

**Important limitation:** `execFile`'s timeout does not prove all **grandchildren** were killed. Nor does it guarantee an end-to-end deadline if the program or runtime still waits on I/O, process cleanup, or other request stages. Complex jobs require a process supervisor and stronger termination mechanisms.

### 5.1. Error Handling and Root-Cause Identification

Commands can fail because of a missing executable, file permissions, non-zero exit codes, output exceeding `maxBuffer`, timeouts, or application shutdown. Never lump every failure into a single "timed out" metric. On the backend, safely log details like `operationName`, `requestId`, elapsed duration, `exitCode`/`signal`, error category, and bytes read. Never log sensitive data, command lines, or full stderr.

At the HTTP layer, pick response codes per contract: input validation errors are typically `400`/`422`, transient infrastructure issues may be `503`, while `504` carries gateway/proxy semantics and should not be applied mechanically to every subprocess timeout. Long-running tasks should use an async job model instead of holding HTTP requests open.

## 6. Python: `subprocess.run(timeout=...)`

Python's `subprocess.run` supports `timeout` and **does not use a shell** by default when called with an argument list. Example of the same checksum task:

```python
import subprocess

FILE_BY_ID = {
    "terms": "/srv/app/docs/terms.txt",
    "policy": "/srv/app/docs/policy.txt",
}

def checksum_document(doc_id: str) -> str:
    if doc_id not in FILE_BY_ID:
        raise ValueError("Invalid document ID")

    result = subprocess.run(
        ["/usr/bin/sha256sum", "--", FILE_BY_ID[doc_id]],
        shell=False,
        cwd="/srv/app",
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=2.0,         # seconds, not milliseconds
        check=True,
    )
    return result.stdout.split(maxsplit=1)[0]
```

### How to Understand `timeout` in Python

- `timeout=2.0` is specified in **seconds**. Easily confused with Node.js using milliseconds.
- On timeout, `subprocess.run` raises `subprocess.TimeoutExpired`. In standard `run` implementations, Python kills **the direct child** and waits for it to terminate before raising; detached descendants are not automatically killed.
- `check=True` raises `CalledProcessError` if the command exits non-zero; that is not a timeout.
- `capture_output=True` holds output in memory. In the checksum example, output is expected to be small and fixed. For programs with untrusted or unbounded output, **do not use unbounded capture_output**; switch to appropriate streaming/quotas.
- Process startup overhead on some platforms and cleanup can make total function duration exceed `timeout`. If strict deadlines are required, monitor the overall request and resources outside the child API.

**Never choose `shell=True` just to use timeouts.** `shell=True` adds a shell parser and raises injection risk if commands contain untrusted data.

## 7. Killing Process Trees: Child Timeout Alone Is Insufficient

Suppose a document conversion tool delegates work to helper subprocesses. The root process may exit, yet child processes keep running or hold stdout/stderr pipes open. Consequently, the API reports a timeout while CPU/memory/FDs remain consumed.

### 7.1. On Unix: Creating a Separate Session and Killing the Process Group

The example below illustrates managing **a process group on Unix/Linux**, using `sleep` as a side-effect-free test program. It is **not** a guarantee that every session-detaching descendant is killed.

```python
import os
import signal
import subprocess

def demo_unix_process_group_timeout() -> int:
    proc = subprocess.Popen(
        ["/usr/bin/sleep", "10"],
        shell=False,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        return proc.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        try:
            # A new session leader has process-group ID equal to proc.pid.
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            # The process group may have already exited during timeout handling.
            pass

        # Reap the root process; needs a dedicated cleanup timeout in production.
        proc.wait(timeout=2.0)
        raise TimeoutError("PROCESS_DEADLINE_EXCEEDED")
```

Key points:

- `start_new_session=True` makes the child a session leader, typically creating a new process group with ID equal to the child's PID on POSIX.
- `os.killpg` signals **processes still in the group**, not just the root child.
- Children/descendants can leave the group or create new sessions; `killpg` will not reach them. Also account for race conditions where the process/group exits before signaling.
- The snippet disables stdout/stderr because it needs no output; this avoids hanging on unconsumed pipes. For real commands needing output, manage streams with byte limits.
- For multi-tenant services or less-trusted tools, **cgroup v2/containers/supervisors** or equivalent OS mechanisms are usually preferable to signaling by PID alone.

### 7.2. On Windows and Container Environments

Windows provides **Job Objects** to group processes and enforce management/resource limits. Killing a PID or calling `TerminateProcess` does not share the same semantics as POSIX process-group killing. For tightly controlled workloads, use a library/supervisor supporting tree termination and verify with integration tests on Windows.

In containers/Kubernetes, API deadlines and pod/container limits are separate layers. Configure CPU/memory/PID limits, termination grace periods, and job cleanup when pods stop; do not assume `SIGTERM` from the container runtime cleanly handles all descendants or temporary files on shared volumes.

### 7.3. Cancellation Due to Client Disconnect or Shutdown

A request may expire at a reverse proxy, be aborted by the user, or be interrupted by server shutdown. If a child is spawned inside a request handler without tying its lifecycle to cancellation, it can keep running with nobody waiting for the result.

Design must decide:

1. If the task is **synchronous and should not continue**, propagate cancellation down to the process manager and reclaim the slot.
2. If the task is **valuable to run long-term**, place it into a job queue with an ID, deadline, retry limits, and cleanup, instead of tying it to HTTP request lifetime.
3. If the task creates output files or mutates state, manage **incomplete results**: write to staging files, verify completion, and only then publish/rename under safe policies.
4. Avoid blind retries after timeouts if the operation is non-idempotent; the prior process may have completed partial side effects.

## 8. Java and Go: Two More Examples of Execution Time Limits

### 8.1. Java `ProcessBuilder` and `waitFor(timeout)`

In Java, `Process.waitFor(timeout, unit)` only **waits with a limit**; when it returns `false`, the program must actively request termination and handle force-kill if necessary.

```java
import java.util.concurrent.TimeUnit;

public final class TimedProcessExample {
    public static int runFixedCommand() throws Exception {
        Process p = new ProcessBuilder(
            "/usr/bin/sleep", "10"
        )
            .redirectOutput(ProcessBuilder.Redirect.DISCARD)
            .redirectError(ProcessBuilder.Redirect.DISCARD)
            .start();

        // Do not feed stdin to child; close pipe so child sees EOF.
        p.getOutputStream().close();

        boolean finished = p.waitFor(1, TimeUnit.SECONDS);
        if (!finished) {
            p.destroy(); // Request direct process termination.
            if (!p.waitFor(200, TimeUnit.MILLISECONDS)) {
                p.destroyForcibly();
                if (!p.waitFor(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Child did not terminate after forced kill"
                    );
                }
            }
            throw new IllegalStateException("PROCESS_DEADLINE_EXCEEDED");
        }
        return p.exitValue();
    }
}
```

The example assumes Java supports `Redirect.DISCARD` (Java 9+). It does not illustrate managing descendants via `ProcessHandle.descendants()` or OS supervisors. For managing multiple real processes, enumerating descendants is only a point-in-time snapshot and prone to races; use a platform-appropriate grouping/isolation mechanism.

### 8.2. Go `exec.CommandContext`

In Go, `exec.CommandContext` binds a child process to a `context.Context`. When the context is cancelled, the API's default configuration terminates the direct child; a separate solution is needed to manage the entire process tree.

```go
package main

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func ChecksumFixedFile() ([]byte, error) {
    ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        "/srv/app/docs/terms.txt",
    )
    output, err := cmd.Output()

    if errors.Is(ctx.Err(), context.DeadlineExceeded) {
        return nil, ctx.Err()
    }
    return output, err
}
```

`Output()` buffers stdout in memory; here it fits **only because** the checksum program on a fixed file emits predictably small output. If a program can emit large output, bound the reader or redirect output to a quota-enforced sink. Context expiry also does not necessarily kill descendants; handle process lifecycles and pipes per workload.

## 9. Timeouts Must Accompany Resource Budgets

A process can cause significant impact **before a timeout occurs**. For instance, within one second it can write gigabytes of output, open many files, consume vast memory, or spawn numerous other processes. Thus, process timeouts must be paired with independent limit types:

| Limit Type | Purpose | Suitable Implementation |
| --- | --- | --- |
| Wall-clock timeout | Limit wait/execution duration | API timeout/deadline and cancellation |
| CPU | Prevent exceeding CPU budget | OS cgroup/container quotas or equivalent |
| Memory | Bound RAM and protect whole host | Containers/cgroups/job objects; OOM handling |
| PID/process count | Prevent runaway descendant processes | PID limits/Job Objects/cgroup pids |
| stdout/stderr | Prevent unbounded buffers or logs | Byte caps, backpressure streaming, output quotas |
| Input size | Prevent huge inputs from causing long runs | Body/file quotas, format and depth contracts |
| File descriptors | Prevent I/O resource exhaustion | OS resource limits, timely handle closing |
| Network/file access | Curb unintended tool behavior | Sandboxes, path allowlists, network policies |
| Concurrency | Curb abuse via many parallel requests | Semaphores, rate limits, bounded queues |
| Retry | Prevent multiplying timeout impact | Backoff, retry budgets, idempotency policies |
| Temp storage | Prevent orphaned files and disk exhaustion | Dedicated directories, disk quotas, error cleanup |

**Concurrency limits are especially critical.** If each request has a 2-second timeout yet the API can launch thousands of children simultaneously, the service can still exhaust CPU, RAM, or file descriptors. Bound running jobs and queued jobs, with early rejection on overload.

### How Much Timeout Should Be Chosen?

There is no single right number for every command. Measure execution times on valid inputs on representative hardware and environments, accounting for P95/P99 variance, startup latency, maximum file sizes, and SLA budgets. The limit must be long enough for valid jobs yet short enough to reduce risk.

If workload duration varies widely (antivirus scanning, video processing, extraction, PDF conversion), classify by validated file size/type and pick tiered budgets, while still enforcing a **server-decided maximum limit**. Never accept raw `timeout=999999` from callers allowing arbitrary time extension.

## 10. API Design and Post-Timeout Error Handling

A production workflow should separate states:

- **VALIDATION_ERROR:** wrong input type/format, unpermitted resource name.
- **SPAWN_ERROR:** missing executable, insufficient permissions, or process creation failed.
- **NON_ZERO_EXIT:** program completed but exit code signals error.
- **PROCESS_TIMEOUT:** exceeded deadline; termination requested and cleanup must be confirmed.
- **OUTPUT_LIMIT_EXCEEDED:** stdout/stderr exceeded permitted quota.
- **CANCELLED:** caller or system cancelled task per policy.
- **RESOURCE_LIMIT:** stopped by kernel/container due to memory/CPU/PID/file quota.

Never assume every signal or killed process was definitely a timeout: a process can be terminated due to shutdown, exceeding an output cap, or system limits. Determine the cause from context/request state and actual events.

A typical API error response may simply return:

```json
{
  "error": "PROCESS_OPERATION_FAILED",
  "requestId": "req_8e12"
}
```

Server logs are structured and redacted of sensitive data, such as `operation=checksum`, `elapsedMs=2008`, `outcome=timeout`, `signal=SIGKILL`, `requestId=req_8e12`. Never log shell strings, environment secrets, tokens, private paths, or file contents unnecessarily.

For tasks with side effects, write to staging/temporary locations and publish output only after the process completes with a valid exit code, validated output, and intact write permissions. Timeouts do not automatically roll back performed actions; design transactions/compensation/idempotency per business domain.

## 11. Process Timeout Test Matrix

Execute in an isolated test environment with safe dummy commands and restricted accounts. The goal is testing **process lifecycle, resource limits, and privilege boundaries**, not just checking HTTP status codes.

| Test Case | Scenario | Expected Result |
| --- | --- | --- |
| Fast process | Checksum small file | Finishes before deadline, output validated, slot released. |
| Timed-out process | Test command like `sleep 10` with 1s timeout | Terminated per policy, timeout logged, slot not held. |
| Non-zero exit code | Fixed executable returns error | Classified as `NON_ZERO_EXIT`, not confused with timeout. |
| Missing executable | Fixed path absent in test environment | Classified as `SPAWN_ERROR`, no infinite retry loop. |
| Shell metacharacters in input | `;`, `|`, `&`, quotes in data | No shell parsing; input rejected by schema or passed as single argument. |
| Hyphen-prefixed filename | Valid value resembling option | Handled with separator/argument validation fitting target tool. |
| Client requests huge timeout | `timeout=999999` in request | Does not alter server deadline; schema rejects or ignores field. |
| Output exceeds limit | Test program emits huge stdout/stderr | Output cap stops/errors; never holds unbounded output in RAM. |
| Unclosed pipe | Descendant holds stdout open after parent exits | Supervisor/pipe deadline handles it; request does not hang indefinitely. |
| Process ignores soft signal | Test program does not exit on SIGTERM | After grace period, force kill/cleanup triggers per policy. |
| Multi-level process tree | Child spawns test helper | Group/job/container managed; no unexpected surviving descendants. |
| Descendant detaches group | Subprocess creates new session in test env | Recognizes `killpg` limits; supervisor/cgroup handles if required. |
| Client disconnect | User aborts request mid-job | Cancelled or queued per design; no orphan jobs. |
| Cancel on shutdown | Backend receives stop signal | Cleanup completes within budget without losing job tracking. |
| High concurrency | Jobs exceed concurrency limit | System bounds slots/queues and rejects on overload. |
| Staging file on timeout | Job expires while writing staging file | Incomplete result never published; file cleaned up or marked. |
| Exceeding memory/CPU quota | Test workload hits system limit | Does not destabilize host; classified accurately. |
| Windows/Linux differences | Run tests on real production platform | Proves kill/cleanup matches platform semantics. |

### Key Assertion Criteria

```text
Given:
  a valid process running longer than the permitted limit
When:
  the application enforces the deadline and cancels the job
Then:
  - API returns a controlled error status
  - direct process stops running
  - descendants are managed per isolation policy
  - stdout/stderr handles are not held open indefinitely
  - concurrency slot, temp files, and resource handles are reclaimed
  - system never returns incomplete results as success
```

For multi-level process or OS race tests, do not rely solely on mocked `execFile` unit tests. Integration tests must run on the target OS/container with a low-privilege account to verify process trees and cleanup. If the target program might hang, the test suite itself must have **test-runner-level timeouts** so the pipeline never stalls.

## 12. Common Mistakes

- **"We set a timeout so command injection isn't possible."** Timeouts limit duration, not shell/execution syntax; unintended commands can still run immediately.
- **"Setting an HTTP timeout is enough."** Reverse proxies can stop waiting, yet children keep running unless cancellation propagates.
- **"`waitFor(timeout)` kills the process automatically."** In Java, wait calls may only return `false`; the application must terminate explicitly.
- **"`subprocess.run(timeout=...)` handles the whole process tree."** It usually targets the direct child, not detached descendants.
- **"`SIGTERM` always makes a process exit on time."** Processes can ignore signals or take time cleaning up; enforce grace periods and force-kill policies.
- **"`SIGKILL` always cleans everything up cleanly."** SIGKILL prevents process self-cleanup and does not remove side effects, temp files, or detached descendants.
- **"`capture_output` doesn't affect RAM."** Unbounded output capture can exhaust memory before the timeout fires.
- **"`spawn` separates arguments so option controls aren't needed."** Target programs can still interpret arguments as flags, paths, DSLs, or scripts.
- **"A short timeout is enough to stop DoS."** Many parallel processes can exhaust huge resources in short windows.
- **"Windows and Unix kill process trees the same way."** Process groups, signals, and Job Objects differ.
- **"Retrying after a timeout is always safe."** Operations with side effects may have partially completed; design idempotency/compensation.
- **"Checking HTTP status proves cleanup succeeded."** Inspect processes, descendants, handles, resource usage, and partial data.

## 13. Implementation and Code Review Checklist

1. Have string-concatenated shell commands been eliminated, preferring in-process libraries over subprocesses where feasible?
2. Is the executable fixed/allowlisted with an absolute path, and are `PATH`, `cwd`, and `env` controlled?
3. Is client data passed via argument vector, with target-program options/paths/DSLs validated separately?
4. Is the child timeout set in **the right unit** (seconds vs. milliseconds) and within the overall request deadline budget?
5. On expiry, does code genuinely send a kill signal, enforce a grace period, and confirm the child is reaped rather than merely returning an HTTP error?
6. Are process trees/groups/Windows Job Objects/containers/cgroups managed appropriately for the platform so no descendants are orphaned?
7. Do stdout, stderr, and inputs have byte limits, backpressure, temp-file/disk quotas, and cleanup?
8. Are CPU, RAM, process counts, file descriptors, network, and filesystem bounded via permissions/OS-level resource controls?
9. Are concurrency limits, queue budgets, rate limits, client-disconnect cancellation, and shutdown cleanup implemented?
10. Are error mapping, logging/metrics, request IDs, retries/idempotency, and safe responses clearly designed?
11. Are there tests for timeouts, non-zero exits, excessive output, process trees, ignored SIGTERM, client disconnects, and resource limits on the production-equivalent environment?
12. Is timeout verified to act as **defense in depth**, not a substitute for OS command injection prevention, authorization, or least privilege?

**Core principle:** **prevent OS command injection first through shell-free design, separated argv, and executable/option controls**. Then use **process timeouts, cancellation, process-tree management, and resource budgets** to limit the blast radius of stalled or abused programs. A sound design ensures both that **untrusted input never gains execution authority** and that **child tasks never consume resources beyond their granted budget**.
