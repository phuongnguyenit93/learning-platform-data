# Testing Interruption, Timeouts, and Cleanup

## 1. Why Can a Script That Runs Fine Still Fail When Interrupted?

An automation script can run properly from start to finish in a normal execution yet leave behind temporary files, locks, child processes, or incomplete state if the user presses `Ctrl+C`, the system sends a stop signal, or the job exceeds its deadline. Testing only the happy path misses an important class of bugs: **lifecycle bugs**.

Consider a data transformation job:

```text
Create temporary directory
  → download input
  → process
  → write temporary file
  → publish result
  → delete temporary resources
```

If the job is stopped right before publishing, the right behavior is usually **not to publish partial results** and **to release the resources owned by the job** within the capabilities of the operating system. If the process is forcefully terminated, cleanup handlers might not run: the system needs a recovery mechanism for leftover resources.

The lesson **"Testing Interruption, Timeouts, and Cleanup"** belongs to the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It connects knowledge of Bash, PowerShell, paths, quoting, stdin/stdout/stderr, pipelines, exit codes, signals, process control, and automation with how to test failures safely and reproducibly.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **completed work**, **error**, **requested cancellation**, **timeout**, and **forced termination**.
2. Explain why `SIGINT`, `SIGTERM`, and `SIGKILL` do not have the same impact on traps/cleanup.
3. Write a clear contract covering deadlines, grace periods, resource ownership, and exit status.
4. Test cleanup when a command succeeds, returns nonzero, receives a stop request, or times out.
5. Use Bash `trap`, `wait`, `mktemp -d`, and version-dependent timeout mechanisms.
6. Understand PowerShell `try/finally`, `Wait-Job -Timeout`, `Stop-Job`, and .NET `Process.WaitForExit`.
7. Avoid leaving behind child processes, handles, file locks, and temporary directories when canceling a job.
8. Distinguish a timeout that only stops **waiting** from a timeout that actually **cancels the running work**.
9. Design safe test injection using test processes created by the test itself, without sending signals to arbitrary PIDs.
10. Verify traces, exit codes, output, and post-conditions without leaking sensitive data.

## 3. Five States to Test Independently

| Scenario | Trigger | Expected Outcome |
|---|---|---|
| Success | Work finishes on its own | Valid result, resources cleaned up |
| Application error | A step returns nonzero/exception | No false success, no partial publish, cleanup runs |
| Soft cancellation | User/job runner requests stop | Stop accepting new work, clean up resources as possible |
| Timeout | Deadline/timeout timer expires | Cancel/stop per policy, distinct status code, cleanup |
| Forced stop | `SIGKILL`, task kill, crash, power loss | Do not rely on handlers; recover orphans via an out-of-process mechanism |

**A test suite that only checks exit codes is not enough.** You also need to verify persisted results, leftover resources, remaining child processes, and behavior on re-runs.

## 4. Lifecycle of a Job with Temporary Resources

```mermaid
flowchart TD
  A["Prepare: choose owner and temp root"] --> B["Create private workspace"]
  B --> C["Register cleanup"]
  C --> D["Execute and monitor deadline"]
  D --> E{"Outcome"}
  E -->|"Success"| F["Validate & publish"]
  E -->|"Error/interrupt/timeout"| G["Do not publish partial result"]
  F --> H["Stop/wait children if any"]
  G --> H
  H --> I["Close handles, remove owned resources"]
  I --> J["Verify and report status"]
  E -->|"Killed/crashed"| K["Out-of-process orphan reaper"]
```

In real code, cleanup steps may happen in a different order depending on dependencies: stop the producer before closing the input stream, wait for the child before deleting a file it is using, release the lock after writing completes. **The diagram describes the contract**, not a substitute for OS-specific rules.

## 5. One Signal Does Not Mean One Termination State

On Unix/POSIX systems, common signals include:

| Signal | Common Meaning | Can Be Handled by a Trap? |
|---|---|---|
| `SIGINT` | Terminal interrupt, usually tied to `Ctrl+C` | Yes, with context limitations |
| `SIGTERM` | Handleable stop request | Yes |
| `SIGHUP` | Session/terminal hangup, meaning varies by environment | Usually yes |
| `SIGKILL` | Immediate forced termination | **No** |
| `SIGSTOP` | Forced pause/stop | **No** |

A signal can be sent to a **process** or a **process group**. In an interactive terminal, `Ctrl+C` is typically sent by the terminal driver to the foreground process group, not just a single PID. In CI/containers, signal delivery also depends on the runner, PID 1, shell wrappers, sessions, and init processes.

Do not assume a `trap INT` always executes the instant the user presses `Ctrl+C`: when Bash is waiting on a foreground external command, trap handling may be delayed, and the child may also receive the signal.

## 6. "Graceful Shutdown" Differs from "Force Kill"

A cooperative shutdown flow usually includes:

1. Sending a cancellation request or soft signal (`TERM`, cancellation token, or corresponding API).
2. Stopping acceptance of new work.
3. Letting in-flight operations stop at a safe point.
4. Waiting for child processes/handles to release within a **bounded grace period**.
5. After the grace period expires, if policy permits, using a force-stop mechanism **scoped accurately to owned resources**.
6. Recording status, cleaning up leftovers, and having an out-of-process recovery mechanism.

Do not default to `kill -9` as the first step: it skips the target process's cleanup. At the same time, do not wait indefinitely for a child that ignores TERM. **Graceful first, conditional force-stop after** is a useful model once ownership and deadlines are clear.

## 7. Timeout Has Multiple Different Meanings

A call saying "10-second timeout" can refer to any of these limits:

- **Connect timeout:** time limit to establish a connection.
- **Read/inactivity timeout:** time limit waiting for data between reads.
- **Operation timeout:** total time limit for a single step.
- **Job deadline:** point in time by which the entire workflow must finish, including cleanup or not depending on the contract.
- **Grace timeout:** time spent waiting for a child to stop after a cancel request.
- **Queue timeout:** time spent waiting before execution starts.

For example, a request that connects quickly but streams its body very slowly may not violate a connect timeout. A `Wait-Process` wrapper timing out does not guarantee the child has stopped.

**You must specify when measurement starts, who is responsible for stopping, and the behavior after expiration.**

## 8. Deadline, Duration, and Monotonic Clock

A duration check should not depend on system clock jumps caused by NTP, daylight saving time, or an operator changing the time.

- **Duration:** a relative time span, such as waiting at most 5 seconds for a child.
- **Deadline:** a point in time when work is due; if passed across components, clock and timezone must be consistently defined.
- **Monotonic clock:** suitable for measuring elapsed durations inside a process/runtime.
- **Wall clock:** suitable for logging UTC timestamps, and should not be used naively as a duration timer if it can jump.

For cross-platform programs, use the runtime's timeout APIs that measure intervals according to API semantics rather than subtracting formatted time strings manually. In tests, leave safe headroom for scheduler jitter; do not assert "exact 1000 ms".

## 9. How Far Does a Timeout Count Time?

A timeout contract must define:

```text
start = time when child is launched?
or time when task is enqueued?

end = when stop request is sent?
or when child has exited?
or when cleanup finished?
or when output is validated/published?
```

If a job deadline is 30 seconds but cleanup can take 10 seconds, you need a clear time budget: limits for **main execution**, **stop wait time**, and **cleanup**. Otherwise, a "30-second timeout" can actually hold resources for more than 30 seconds.

When a hard deadline from an orchestrator applies, in-process cleanup cannot be guaranteed to finish. The design must tolerate being killed and provide orphan recovery.

## 10. Cleanup Is a Process That Can Fail

Cleanup operations can fail because:

- A file is still open by a child process.
- Filesystem permissions/ACLs changed.
- The process died before the handler ran.
- A directory contains files not created by the job.
- A network mount disconnected.
- Storage is full or metadata is corrupted.
- An earlier cleanup step removed information needed by a later step.
- A secondary timeout interrupted the handler mid-way.

Therefore, tests must report **cleanup status** separately from **main task status**. A job that failed and whose cleanup also failed should not be reported as a success. Conversely, you should not lose the original error information when a secondary cleanup error occurs.

## 11. Every Resource Must Have an Owner

Before writing traps/`finally`, build a table:

| Resource | Who Creates It? | Who Has Authority to Stop/Clean It? | Completion Condition |
|---|---|---|---|
| Temp workspace | Current job | The job itself, or an authorized reaper | Files closed, directory removed |
| Child process | Parent holding handle/PID | Parent per policy | Exit confirmed and reaped |
| TCP connection | Runtime/network client | Connection owner | Closed/disposed |
| File lock | Job holding handle | Lock owner | Handle closed, lock released |
| Output staging | Job creating temporary version | Job + authorized publisher | Published or discarded |
| CI artifact | Runner/upload service | System per retention | Clear checksum/status |
| Persistent output | Service/product owner | Do not delete arbitrarily in cleanup | Has commit/rollback contract |

**Do not delete a path just because its name looks like `tmp-*`.** When ownership is uncertain, cleanup should stop or report an error instead of widening the deletion scope.

## 12. What Resources Must Be Verified After a Test?

Each case should check at least:

1. Exit code/exception or cancellation reason.
2. Duration within an acceptable range, not hanging indefinitely.
3. Whether output was committed; no partial content present.
4. Whether temporary files and directories owned by the test are gone or retained as expected.
5. No unexpected child processes still running.
6. Handles/locks released.
7. No secrets/sensitive inputs leaked to stdout/stderr/logs.
8. Safe to re-run without stale locks or overwriting old data.

Post-condition verification must be performed **from a separate observer process** when checking whether a child truly died, because a killed process cannot verify its own cleanup.

## 13. Interruption Testing Is Scoped Fault Injection

Fault injection deliberately introduces an error at a chosen point to verify handling:

```text
after temp creation
before child start
during child execution
after child exit, before output validation
during publish
during cleanup
```

Each location produces different orphan states. Good tests have **bounded resources**, **private directories**, **processes created by the test**, and never send signals to services or PIDs outside the test case.

Do not use `killall`, broad-pattern `pkill -f`, or delete shared workspaces to "test cleanup". The labs below primarily simulate or interrupt a child created by the test itself.

## 14. Build a State Matrix Before Writing Tests

| Scenario | Primary Error | Signal/Trigger | Publish? | Expected Cleanup |
|---|---|---|---|---|
| Normal | None | None | Yes, after validation | Yes |
| Invalid input | Validation error | None | No | Yes |
| Child nonzero | Tool failure | None | No | Yes |
| Cancel request | Cancellation | TERM/INT per environment | No if uncommitted | Best effort |
| Operation timeout | Timeout | Monitor sends cancel/stop | No if uncommitted | Best effort + orphan check |
| Grace period expired | Uncooperative child | Scoped force-stop | No | External recovery may be needed |
| Parent crash | Undetectable in-process | Crash/KILL | Must not be assumed | External reaper |
| Canceled after publish | Must distinguish commit point | Late cancel arrives | Already committed, do not delete blindly | Clean staging only |
| Cleanup failure | Secondary failure | Permissions/open handle | Per commit point | Report failure, reaper per policy |

**Test the matrix, not just a single Ctrl+C press.** The same signal arriving at different milestones can produce different outcomes.

## 15. Bash `trap EXIT` Is a Starting Point, Not an Absolute Guarantee

A Bash script can register:

```bash
trap 'printf "cleanup requested\n" >&2' EXIT
```

An `EXIT` trap normally runs when the shell exits through normal control paths, including many cases where a nonzero command causes the script to exit. However, the handler will not run after `SIGKILL`, power loss, or a kernel crash.

Distinguish clearly:

- `EXIT`: behavior when the shell process exits in handleable cases.
- `INT`/`TERM`: signals the shell can catch and decide to exit on.
- Child process: may receive a different signal or remain running after the parent.
- External supervisor: may send TERM followed by KILL after a grace interval.

A `trap EXIT` that merely prints "cleanup" does not prove files or locks were cleaned up. Tests must verify **filesystem and process post-conditions**.

## 16. Bash: Register Cleanup Immediately After Creating the Workspace

Example using only files and directories created by the script:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

root="${TMPDIR:-/tmp}"
[[ "$root" = /* && -d "$root" ]] || exit 2
workdir="$(mktemp -d "${root%/}/cancel-lab.XXXXXXXX")" || exit 2

cleanup() {
    local rc=$?
    trap - EXIT
    if ! rm -f -- "$workdir"/input.txt "$workdir"/result.part; then
        printf 'cleanup: failed to unlink known files\n' >&2
        if (( rc == 0 )); then rc=1; fi
    fi
    if ! rmdir -- "$workdir"; then
        printf 'cleanup: workspace still exists or cannot be removed\n' >&2
        if (( rc == 0 )); then rc=1; fi
    fi
    exit "$rc"
}
trap cleanup EXIT

printf 'example\n' > "$workdir/input.txt"
printf 'result\n' > "$workdir/result.part"
```

This example avoids `rm -rf` on an ambiguous path; it only unlinks **two known filenames inside a newly created directory** and then calls `rmdir` if the directory is empty. If an unexpected file appears in the workspace, `rmdir` fails rather than deleting items whose ownership the script has not confirmed.

`mktemp` behaves differently across GNU/BSD/BusyBox; only run it where the tool/template supports it. In cross-platform environments, use a filesystem API that creates temporary directories with verified semantics.

## 17. Why Cleanup Must Preserve the Original Exit Code

Suppose the main step returns code 42, but the last command in cleanup returns 0. If the script does not capture the status, some code paths can accidentally report success.

Rule in Bash:

```bash
cleanup() {
    local original_status=$?
    # Clean up per ownership policy.
    exit "$original_status"
}
trap cleanup EXIT
```

In real code, if cleanup fails while the main task succeeded, you can turn the return code into a cleanup error code. If the main task already failed, prioritize **not losing the primary error code**, while logging the cleanup issue separately.

Calling `trap - EXIT` inside the handler before `exit` prevents self-reinvocation in tricky edge cases. You must also avoid logging commands inside the handler clobbering `$?` before it is captured.

## 18. Bash: `if ! command` Inverts the Observed Status

A common but error-prone pattern:

```bash
# Example of a logic bug:
# if ! some_command; then
#     rc=$?
# fi
```

`!` negates the status: inside the `then` branch, `$?` can be 0 because the `!` operator itself just evaluated successfully, rather than holding the original status.

Correct pattern when preserving status:

```bash
if false; then
    printf 'step=example state=ok\n'
else
    rc=$?
    printf 'step=example state=failed code=%s\n' "$rc" >&2
fi
```

This is a safe demo using only the `false` builtin, modifying no data and sending no signals. When testing a real CLI, you must know its **specific error codes** before inferring a failure category.

## 19. Bash: Setting Handlers for TERM/INT

In a **standalone Bash script**, you can structure handlers as:

```bash
trap 'exit 130' INT
trap 'exit 143' TERM
trap cleanup EXIT
```

The `INT`/`TERM` handlers call `exit` so that the `EXIT` trap executes. Codes `130`/`143` follow the common `128 + signal number` convention on Unix, but they are **not a universal contract** across every tool or scheduler, and signal numbers vary across platforms.

Traps may run after a blocking foreground command finishes rather than immediately. When the shell receives a signal, the child may or may not receive it; therefore, a trap in the parent **does not automatically resolve child processes**.

To verify, run a test script under a supervisor that owns the PID, send the signal to **that exact owned child PID**, and then inspect status and resources from a separate observer process.

## 20. Bash `set -e` Does Not Replace Explicit Error Testing

`set -e` (errexit) is subject to many contextual exceptions: commands inside `if`, parts of `&&`/`||`, pipelines, and functions called in conditional contexts may not make the script exit as intuitively expected.

A test should not merely assert "`set -e` is enabled". It must make commands fail at real execution points:

```bash
do_step() {
    false
    printf 'this line may or may not be reached by context\n'
}

# Context semantics differ:
# do_step
# if do_step; then ...; fi
```

The block above is **illustrative only and does not invoke the function**. When you need a stable failure contract, check the status of each critical step with `if command; then ... else ... fi` and design functions to return explicit codes.

## 21. Bash `pipefail` and Testing Pipeline Timeouts

In Bash, a pipeline by default usually takes the exit status of its last stage. With `set -o pipefail`, the status can reflect an earlier failing stage.

```bash
set -o pipefail
false | cat
rc=$?
printf 'pipeline status=%s\n' "$rc"
```

This snippet uses only builtins/`cat`, has no sensitive inputs, and creates no files. In Bash, `rc` is expected to be nonzero. In non-Bash `#!/bin/sh`, `pipefail` may not be supported.

If you need to know what happened to **each stage**, capture Bash's `PIPESTATUS` **immediately after the pipeline**, before running `printf` or assignments that overwrite it. When a pipeline contains a child that times out, verify which stage was stopped and which stage received a broken pipe.

## 22. Timeout with GNU `timeout`: A CLI Dependency

On GNU coreutils, the `timeout` utility is commonly used:

```bash
# Illustrative only with a test child:
timeout --signal=TERM --kill-after=2s 3s sleep 30
rc=$?
printf 'timeout-wrapper status=%s\n' "$rc"
```

If the child is still running after 3 seconds, the wrapper normally sends TERM; if necessary, after an additional grace interval it can send KILL per `--kill-after`. GNU `timeout` uses **124** to indicate a timeout in normal mode, but it has distinct codes (for example wrapper errors, failure to invoke the command, being killed) and `--preserve-status` alters its behavior.

**Do not assume `timeout` is available on all macOS/BSD/BusyBox/PowerShell environments**, nor assume exit status 124 across all implementations. Version, command-line options, and child behavior must be part of the test contract.

## 23. A Timeout May Stop Only the Wrapper, Without Controlling Every Descendant

A command can spawn a process tree:

```text
timeout wrapper
  → shell script
      → worker A
      → worker B
          → helper C
```

One process receiving TERM **does not guarantee the entire tree** stops, especially with detached sessions, daemonized grandchildren, separate process groups, or tools that intentionally ignore signals.

A production-grade test must clarify:

- Who creates and owns each child.
- Which process group or session the child joins.
- Whether the supervisor can manage the whole tree, container, or job object.
- Whether a child can write files, open sockets, or send network traffic after the parent exits.
- Whether any child is still using output files during cleanup.

**Never call `kill -TERM -- -PGID` unless you have verified the process group and ownership scope**: targeting the wrong group can affect the terminal or processes outside the test.

## 24. Using the PID from `$!` to Track a Child You Created

In Bash, after a background command `command &`, `$!` normally provides the PID of the most recent background job/process per shell semantics. Example testing on **a `sleep` created by the script itself**:

```bash
sleep 2 &
child_pid=$!

if kill -TERM "$child_pid" 2>/dev/null; then
    printf 'sent TERM to owned child\n'
else
    printf 'child had already exited or is inaccessible\n'
fi

if wait "$child_pid"; then
    printf 'child exited successfully\n'
else
    rc=$?
    printf 'child exited nonzero, code=%s\n' "$rc"
fi
```

The goal is to **test the termination and reaping flow**, never passing an arbitrary user-supplied PID to `kill`. Even with a PID captured by the parent, a race exists if the child exits and the PID is reused; the safe discipline is to bound the test scope, track process lifetime, and use process handles/supervisor APIs when available.

Do not assert that every machine always returns exactly 143 from `wait`: how status reflects signals depends on the shell/platform and event ordering.

## 25. `kill -0` Is Not Proof That a Process Is "Yours"

`kill -0 PID` is often used to probe whether a process exists and can be signaled, but:

- It can report success for a process no longer doing useful work.
- It may fail to distinguish zombies or reused PIDs.
- It can fail with permission errors even though the process exists.
- It does not confirm the process has the same identity or command originally started by the job.

For shell-launched children, prefer `wait` and process ownership records from creation time. For application runtimes, use the object/handle returned by the process creation API. Do not use `pgrep` by name substring and `kill` every match as a cancellation test.

## 26. `wait` Does Not Automatically Kill a Child

In Bash, `wait PID` waits for the child to finish per shell semantics; it **does not** send TERM/KILL if it waits too long.

```bash
# Illustrative only:
# worker &
# pid=$!
# wait "$pid"
```

If you need a timeout, you must use an external mechanism such as GNU `timeout` directly around the command or a supervisor/job runtime capable of requesting stop. When a child spawns descendants, waiting on the parent PID alone does not prove its descendants have exited.

Avoid calling bare `wait` without arguments if the shell session has multiple background jobs **not belonging exclusively to the test**. Wait only on PIDs created and recorded by the test.

## 27. Interrupting Bash While It Waits for a Foreground Command

When Bash is waiting for a foreground executable to finish, Bash may defer trap execution until the command exits or is affected according to shell signal/wait rules. `Ctrl+C` from a terminal can also send INT to the entire foreground process group.

Tests must therefore specify clearly:

```text
A: send SIGTERM directly to script parent PID
B: send SIGTERM directly to child PID
C: press Ctrl+C in interactive terminal
D: cancel job via CI/orchestrator
```

These four actions are **not necessarily equivalent**. Do not use the result of A as proof that C or D cleans up in all cases.

## 28. Cleaning Up Child Processes in Ownership Order

A usually sound strategy:

1. Stop launching new tasks or children.
2. Send cancellation requests to owned running children.
3. Close/flush required input streams so children can exit.
4. Wait for children with a contract-defined time limit.
5. Force-stop within exact scope if policy permits.
6. Verify children have exited.
7. Finally clean up temporary files and locks used by the children.

Do not delete an input file before asking a child to stop if the child might still read it. Conversely, in streaming pipelines, closing input may be the exact EOF signal needed for the child to stop on its own. **The order must follow the protocol** between parent and child.

## 29. Bash: When Can a Temp Directory Be Deleted?

Suppose a child is writing `$workdir/output.part`:

```text
Parent creates private workdir
Parent starts child writing output.part
Parent receives TERM
Parent requests child stop
Parent waits for child exit
Parent removes output.part
Parent removes empty workdir
```

On POSIX, `unlink` can remove a filename even while a handle remains open; that does not mean the child stopped writing to the open inode. On Windows, deletion can fail due to file-sharing rules. In both cases, **waiting for the child to finish** and verifying output ownership prevents premature cleanup.

## 30. PowerShell Has Three Different "Wait" Models

In PowerShell, distinguish carefully among:

- **PowerShell cmdlets** running inside a runspace/pipeline with PowerShell error handling semantics.
- **Background jobs** created by `Start-Job` and managed with `Get-Job`, `Wait-Job`, `Stop-Job`, `Receive-Job`, `Remove-Job`.
- **Native processes** such as `python.exe`, `git`, or custom tools, managed via process APIs like `Start-Process -PassThru`/`System.Diagnostics.Process`.

`Wait-Job` does not wait on an arbitrary PID, and `Wait-Process` does not manage PowerShell job objects. A native executable invoked synchronously with `&` also reports status differently from a `Start-Job` running in a background session.

Before writing a timeout test, identify **which entity actually needs to be canceled** and which mechanism controls its lifecycle.

## 31. PowerShell `try/finally` Cleans Up Resources on Controlled Paths

```powershell
$owned = [System.Collections.Generic.List[string]]::new()
try {
    Write-Output 'stage=prepare'
    # Add only resources just created to $owned.
    Write-Output 'stage=execute'
}
finally {
    Write-Output 'stage=cleanup'
    # Dispose/Remove-Item -LiteralPath per ownership policy.
}
```

`finally` generally executes when control leaves `try` through normal paths, including many exceptions and `return`. However, it has **no guarantee** when the process is force-stopped, the runtime crashes, the machine shuts down, or under certain host terminations.

In PowerShell, **non-terminating errors** from a cmdlet may not transfer control to `catch`. If fail-fast behavior is needed, use `-ErrorAction Stop` per API or inspect error records/return values explicitly; wrapping in `try/catch` alone does not automatically turn every error into an exception.

## 32. Difference Between `Stop-Job` and `Wait-Job` Timing Out

`Wait-Job -Timeout N` limits **how long the cmdlet waits**, not "the job will be killed after N seconds". If the wait times out, the job may keep running and continue producing output.

```powershell
# Illustrative of semantics, not running a real job in this snippet:
# $job = Start-Job -ScriptBlock { Start-Sleep -Seconds 30 }
# $done = Wait-Job -Job $job -Timeout 1
# if ($null -eq $done) {
#     # This is a wait timeout, not a stopped job.
#     Stop-Job -Job $job
# }
```

After requesting `Stop-Job`, you still need to check state and remove/dispose the job object as appropriate for the version. For a job that spawns native child processes or escapes the runspace scope, stopping the job **does not prove every descendant has exited**.

## 33. PowerShell: `Start-Job` Sample with Cleanup Without Leaving Jobs in the Session

Example operating solely on a **new job created by the snippet itself**:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 5
    'finished'
}

try {
    $completed = Wait-Job -Job $job -Timeout 1
    if ($null -eq $completed) {
        Write-Output 'wait_timeout=true; requesting stop'
        Stop-Job -Job $job -ErrorAction Stop
    }
    else {
        Write-Output "state=$($job.State)"
    }
}
finally {
    if ($job.State -in @('Running', 'NotStarted', 'Stopping')) {
        Stop-Job -Job $job -ErrorAction SilentlyContinue
    }
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

This snippet affects only the **job object created and held in `$job`**. Never run `Get-Job | Stop-Job` in a shared session, because that can stop someone else's jobs.

`Start-Job` depends on a host/runtime that supports jobs; durations and state transitions can vary by scheduler. This tests **waiting, requesting stop, and cleaning up the job object**, not proving every native child of the job was destroyed.

## 34. PowerShell `Wait-Process -Timeout` Does Not Kill the Process

On versions/configurations that have `Wait-Process` and its `-Timeout` parameter, the meaning is normally **a limit on how long the cmdlet waits for a process to exit**.

```powershell
# Conceptual outline only with a PID obtained from a test-created process:
# Wait-Process -Id $ownedPid -Timeout 2 -ErrorAction Stop
```

On expiration, a timeout error may be raised while the process keeps running. `Wait-Process` does not replace `Stop-Process` and does not implement a grace period on its own.

Do not write tests that accept an arbitrary user-entered PID and call `Stop-Process -Id` to "clean up" a timeout case. Use the process object/handle of a **process created by the test**, verify its identity, and manage ownership. A PID can be reused after an old process dies.

## 35. `Start-Process -PassThru` Returns a Process Object Without an Automatic Timeout

`Start-Process -PassThru` can return a `System.Diagnostics.Process` object for the caller to track. `-Wait` waits for exit, but does not inherently take a custom user deadline across every host/version.

```powershell
# ILLUSTRATIVE STRUCTURE — $trustedExecutable is already verified:
# $p = Start-Process -FilePath $trustedExecutable -ArgumentList @('--safe-mode') -PassThru
# $finished = $p.WaitForExit(1500)
# if (-not $finished) { ... handle controlled cancellation ... }
```

`WaitForExit(milliseconds)` is a method on the process object that typically returns a Boolean indicating whether it exited within the wait interval. If false, **it does not cancel the child**.

When launching native programs on Windows, PowerShell 5.1 vs 7+ and process argument serialization also affect argument passing. A cleanup test should not mix quoting/argument-passing bugs into the test unless that is explicitly being measured.

## 36. .NET `Process.WaitForExit` and `Kill` Have Two Separate Responsibilities

Design pseudocode:

```text
p = StartOwnedChild()
if p.WaitForExit(operationTimeoutMs) is false:
    RequestGracefulStopIfSupported(p)
    if p.WaitForExit(graceMs) is false:
        ForceStopOwnedProcessIfAuthorized(p)
        p.WaitForExit(reapTimeoutMs)
DisposeProcessHandle(p)
```

In .NET, `Process.Kill()` targets the managed process; overloads supporting termination of the **entire process tree** depend on .NET version/OS and are not uniformly available in Windows PowerShell 5.1/.NET Framework. Test on the target runtime rather than assuming every PowerShell version shares the same overloads.

Even tree-kill APIs have races when descendants detach or new processes are spawned concurrently. Tests should determine whether the supervisor needs a Windows Job Object, Unix process group/session, container cgroup, or dedicated service manager.

## 37. Do Not Treat `CloseMainWindow` as a Universal TERM

On Windows, some GUI processes with a message loop and main window can receive a window-close request via `CloseMainWindow()`. Many console programs, services, and headless tools **have no main window** or do not treat that call as a shutdown request.

Therefore, a native process cancellation test must document the **executable's own stop protocol**:

- Console CTRL events under Windows process group constraints.
- IPC, HTTP/admin endpoint, or cancellation protocol.
- Service Control Manager/Windows service stop.
- Process termination when no graceful channel exists and policy permits.

**Do not treat `CloseMainWindow()` as equivalent to Unix `SIGTERM`** for every command-line program.

## 38. PowerShell `Stop-Process` Has Broader Effects Than `Stop-Job`

`Stop-Process -Id` or `-InputObject` requests process termination within OS/permission boundaries. It can prevent the program from **completing cleanup**, and it is not synonymous with stopping a PowerShell job object.

In a lab:

- Use only process objects created inside the same test case.
- Never use `Stop-Process -Name` with common names like `powershell`, `python`, or `node`.
- Never delete or stop production services to simulate a timeout.
- Record child IDs/handles and confirm they were actually cleaned up after the test.
- Check permissions rather than running the entire terminal as Administrator.

When a "soft" cancel is needed, prefer the application's protocol and a grace period. Force-stop is a last resort per policy.

## 39. Windows Task Scheduler/Service Timeouts Differ from In-Process PowerShell

A PowerShell job run via Task Scheduler can be stopped by the scheduler per task settings, or run under an account different from the interactive user. A Windows Service also has its own stop lifecycle.

An in-script `try/finally` is not guaranteed to run when the scheduler **forcefully terminates the process**. Therefore, testing must happen at two layers:

1. **Application level:** errors/timeouts are detected and cleaned up inside the script.
2. **Host level:** the scheduler/service performs cancellation, kill, or reboot; afterward, verify leftover resources via a supervisor/recovery job.

Do not infer from `Stop-Job` succeeding in an interactive terminal that Task Scheduler will wait identically for cleanup. Identity, working directory, filesystem ACLs, and environment can all differ.

## 40. PowerShell Pipeline Errors Differ from Native Exit Codes

In PowerShell:

- `$?` is the Boolean success status of the most recent operation under PowerShell semantics.
- `$LASTEXITCODE` is the numeric exit status of the most recent native command (or certain script invocations).
- Cmdlets can report **non-terminating errors** without throwing an exception.
- `$ErrorActionPreference` and native error variables/configs vary across PowerShell versions.

Tests should capture error codes **immediately after the command** and verify their meaning. Do not treat `$?` as a direct copy of Unix `$?`, and do not call extra cmdlets before assuming `$LASTEXITCODE` was freshly updated.

## 41. PowerShell: Prefer Explicit `Dispose` for Resources

A process can hold FileStreams, network connections, mutexes, and handles. In `finally`, clean up in dependency order:

```powershell
$stream = $null
try {
    # $stream = [System.IO.FileStream]::new(...)
    Write-Output 'task phase'
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
```

`Dispose` itself can throw an exception; if an original error is already being handled, you need a policy to record the secondary cleanup error without masking the root cause. Even after `Dispose` succeeds, a child holding the same file might still not have exited.

With PowerShell `-LiteralPath`, scripts can delete exact files containing wildcard characters without accidentally matching multiple files. Do not treat `Remove-Item -Force` as an access-rights fix for denied ACLs.

## 42. `try/finally` Is Not an Orchestrator for a Process Tree

A job can have native children, background jobs, and external workers launched by other APIs. Writing only:

```powershell
try {
    # Start some child jobs.
}
finally {
    # Remove some temp files.
}
```

leaves unclear which children stopped, which connections remain, or who holds a lock. Tests need an **ownership registry of handles/child processes**, and cleanup must stop/wait before deleting resources shared with children.

In production, consider a supervisor that understands process trees rather than juggling loose PID strings, especially when external tools daemonize or run via `cmd.exe /c`.

## 43. Windows and Unix Do Not Share the Same Stop Signal Contract

On Unix, `SIGTERM` has a common meaning; on Windows, termination APIs and console control events follow a different model. PowerShell on Linux can control native Unix processes through appropriate APIs, whereas PowerShell on Windows cannot universally apply a single POSIX signal send to every process.

Cross-platform tests should describe **logical intent** rather than assuming every OS uses the same signal:

```text
cancel_requested
grace_period_elapsed
force_stop_attempted
child_exited
cleanup_complete
```

From these logical events, an OS/runtime-specific adapter chooses the concrete API. Do not hardcode "exit 143" as the sole pass criterion for Windows tests.

## 44. Unit-Testing Cleanup Does Not Require Sending Real OS Signals

A safe way to unit-test cleanup logic is to invoke the handler directly with **fake resource owners**, simulating outcomes:

```text
FakeProcess:
    request_stop() increments counter
    wait() returns timed-out then completed
FakeFile:
    close() records invocation
    remove() throws permission error on first attempt
FakePublisher:
    never_called_before_validation
```

Verify that:

- Stop is called before removing the input file.
- Nothing is published when the operation times out.
- Cleanup executes exactly once per contract.
- The primary failure is not masked by a cleanup failure.
- Error events contain no raw credentials.

This tests **control ordering**, not OS signal delivery—it does not replace integration tests on the real OS. Combine both while restricting fault injection to lab resources.

## 45. Python `subprocess.run(timeout=...)` Tests a Direct Child

In Python, `subprocess.run` supports a `timeout` parameter for communicating with and waiting on a child. Example using the **Python interpreter itself** as the test child:

```python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(5)"],
        timeout=0.25,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
except subprocess.TimeoutExpired:
    print("PASS: direct test child exceeded deadline")
```

When `subprocess.run` times out, Python normally **kills and waits for the direct child** before re-raising `TimeoutExpired`. That is why this example does not leave a Python child sleeping for the full 5 seconds under normal conditions.

**Limitation:** a child may spawn grandchildren; `subprocess.run` does not promise to manage detached descendants/daemons. Process startup/exit may also not be interrupted instantaneously on every OS, so wall-clock timeout is not a strict millisecond-accurate deadline.

## 46. Python `Popen.communicate(timeout=...)` Differs from `subprocess.run`

With `Popen`, when `communicate(timeout=...)` raises `TimeoutExpired`, **the child is not automatically killed by `communicate` alone**. The caller must decide to stop and then reap it.

```python
import subprocess
import sys

proc = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(5)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    stdout, stderr = proc.communicate(timeout=0.25)
except subprocess.TimeoutExpired:
    proc.kill()                    # Only the direct child created by the example
    stdout, stderr = proc.communicate()  # Reap child, drain pipes

print("direct child exit =", proc.returncode)
```

`kill()` in the example is a **force-stop** for the test child; it does not test a real application's graceful TERM handling. For production tools, define a soft cancel channel and grace period before force-stop.

Calling `proc.wait()` instead of `communicate()` on a program writing large stdout/stderr to `PIPE` risks deadlock from full pipe buffers. Tests should drain/consume streams with APIs that avoid blocking the child.

## 47. Python Timeout Does Not Replace Checking Output and Exit Code

A child can exit before the deadline yet return a nonzero code or write error output:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(7)"],
    timeout=2,
    check=False,
    capture_output=True,
    text=True,
    encoding="utf-8",
)
assert result.returncode == 7
print("FAILURE CASE captured code:", result.returncode)
```

The example sets `check=False` so it can **explicitly assert code 7**; with `check=True`, Python raises `CalledProcessError` on nonzero exit. Distinguish tool failures, `TimeoutExpired`, and `OSError` when the process cannot be spawned.

Do not collapse every exception into a "timeout" status just to simplify logs: each failure requires different remediation.

## 48. Python `asyncio.wait_for` Times Out an Awaitable, Not Necessarily Background Tasks

`asyncio.wait_for(awaitable, timeout)` can cancel a task/coroutine upon expiration, but work handed off to a thread or process outside the event loop **does not automatically stop** merely because the awaitable was canceled.

```python
import asyncio

async def lab():
    try:
        await asyncio.wait_for(asyncio.sleep(5), timeout=0.25)
    except TimeoutError:
        print("async wait timeout observed")

asyncio.run(lab())
```

This exercise opens no processes or files; it demonstrates timeout/cancellation in the event loop. In real applications, `finally` blocks inside coroutines may take time to run, and an uncooperative task can delay shutdown past the deadline.

**Do not equate Future/Task cancellation with force-killing a native child.** If a coroutine launches a `subprocess`, it must manage and reap the process object explicitly.

## 49. Python `asyncio` Subprocess: Canceling the Wait May Leave the Child Running

A program may call `asyncio.create_subprocess_exec` and wait on the child with `await proc.wait()`. If you only wrap `proc.wait()` in `asyncio.wait_for`, expiration cancels **the wait**, while the child can continue running.

Write an explicit protocol:

```text
proc = async_spawn_owned_child()
try:
    await bounded_wait(proc)
except timeout:
    request_stop_or_terminate(proc)
    await bounded_grace_wait(proc)
    if still_running:
        force_stop_owned_process(proc)
    await reap_process(proc)
finally:
    close_streams_and_owned_workspace()
```

This is **pseudocode**, not runnable Python. The key point is separating the `await` timeout from process stop/wait responsibility.

On Windows, Python's `Process.terminate()` has termination semantics different from sending Unix SIGTERM; cross-platform tests must account for the OS contract.

## 50. POSIX Process Groups Help Manage Descendants, with Risks

A Python program on POSIX can use `start_new_session=True` when spawning a process so it gets a new session/process group, letting the supervisor manage an **explicitly isolated process group**.

However:

- A grandchild can deliberately create a different session/group.
- PIDs/PGIDs can be reused.
- Targeting the wrong PGID can send signals to processes outside the job.
- There is no direct portable equivalent on Windows.
- Process groups do not replace cleaning up files, sockets, or published output.

This lesson **does not provide a negative-PGID kill command for blind copy-paste**. Use a process supervisor, cgroup, or job-object API when tree-wide stopping is needed, with verified ownership and testing in an isolated environment.

## 51. Node.js `child_process.spawn`: Timeouts and AbortSignal Have Version Semantics

Node.js supports spawning children via `spawn`, `execFile`, and `exec`. Depending on the version, APIs support `timeout`/`signal` or `AbortController` in their options.

```javascript
const { spawn } = require("node:child_process");

const child = spawn(process.execPath, [
  "-e",
  "setTimeout(() => {}, 5000)"
], {
  stdio: ["ignore", "ignore", "pipe"]
});

const timer = setTimeout(() => {
  child.kill();   // Only the child created by the snippet; does not guarantee descendants
}, 250);

child.on("error", err => {
  clearTimeout(timer);
  console.error("spawn error:", err.message);
});

child.on("close", (code, signal) => {
  clearTimeout(timer);
  console.log("closed:", code, signal);
});
```

This example manages a single Node-owned child. `child.kill()`/`killSignal` semantics differ between POSIX and Windows; `close` helps observe when streams have closed after process termination.

In production, use a soft stop protocol, grace period, and final force-stop per policy; do not assume a default `kill()` guarantees all children and grandchildren have exited. Test against the exact installed Node version.

## 52. Node.js `exec` and `maxBuffer` Are Two Different Limits from Timeout

With `child_process.exec`, the command string typically runs through a shell and callbacks buffer stdout/stderr. Beyond timeout, `maxBuffer` caps the output size kept in memory; exceeding it can cause the child to be terminated per API behavior.

**Do not label buffer-exceeded failures as timeouts.** Both conditions require separate tests:

| Limit | Source of Error | What to Verify |
|---|---|---|
| `timeout` | Time limit exceeded | Child canceled/reaped per contract |
| `maxBuffer` | Output too large | Output truncation/loss and error handling |
| Process exit nonzero | Application failure | Accurate code and stdout/stderr |
| Spawn error | Failed to start process | No child leaked, cleanup still runs |
| AbortSignal | Caller-requested cancellation | Signal handled, child/streams cleaned |

Avoid `exec("... " + userInput)` just to debug timeouts easily: shell interpolation introduces command injection risk.

## 53. Java and Go: Use Explicit Timeout and Cancellation APIs

In Java, `Process.waitFor(timeout, unit)` bounds the wait; it **does not kill the process** if it returns false. Afterward, you must stop the direct process per policy, await exit, and clean up streams.

In Go, `exec.CommandContext` binds a child to a `context.Context`: when the context is canceled, the default behavior can use `Process.Kill` to stop the **direct process**. This is neither graceful shutdown for every application nor whole-tree termination.

```go
package main

import (
    "context"
    "fmt"
    "os/exec"
    "time"
)

func main() {
    ctx, cancel := context.WithTimeout(context.Background(), 250*time.Millisecond)
    defer cancel()

    // Illustrative structure only; assumes a verified executable.
    cmd := exec.CommandContext(ctx, "example-worker", "--safe")
    fmt.Printf("command=%q deadline_set=%t\n", cmd.Args, true)
    // cmd.Run() is intentionally not invoked in this example.
}
```

Do not hardcode one timeout for every workload. If an application requires soft shutdown, Go provides customization options like `cmd.Cancel`/`WaitDelay` in supported versions; pin the Go runtime/API and test against the actual target tool.

## 54. Timeout APIs Do Not Replace "Stop the Child" Across Runtimes

Summary:

| API | Timeout Stops Waiting? | Automatically Stops Direct Child? |
|---|---|---|
| GNU `timeout` | Yes | Usually sends configured signal |
| Bash `wait` | No simple portable timeout option | No |
| PowerShell `Wait-Job -Timeout` | Yes | Does **not** stop the job |
| PowerShell `Wait-Process -Timeout` | Yes | **No** |
| .NET `Process.WaitForExit(ms)` | Yes | **No** |
| Python `subprocess.run(timeout=)` | Yes | **Yes**, for the direct child per API |
| Python `Popen.communicate(timeout=)` | Yes | Does **not** auto-kill |
| Python `asyncio.wait_for` | Yes | Cancels awaitable; no guarantee for native child |
| Java `Process.waitFor(timeout, unit)` | Yes | **No** |
| Go `exec.CommandContext` | Context cancel | Stops direct child by default on context cancellation |
| Node `spawn` with timer/abort | Per caller configuration | Depends on API/options, not always descendants |

Read the table with **exact runtime versions** in mind rather than using it as a substitute for API documentation. "Stop requested" differs from "child exited", and "child exited" differs from "its resources have been cleaned up".

## 55. Testing When stdin/stdout/stderr Have Backpressure

A child can:

- Read stdin until EOF.
- Write large amounts of stdout/stderr.
- Wait for the parent to read a response.
- Keep a file descriptor open.
- Wait on a lock held by the parent.

A timeout test can deadlock itself if the parent simply calls `wait` while the child blocks waiting for pipe output to be consumed. Tests must specify the protocol:

```text
Parent writes request to stdin
Parent closes stdin when request finished
Parent consumes stdout/stderr concurrently or via communicate API
Parent waits with deadline
On timeout: request stop, drain/close, reap child
```

Sensitive data should never be printed in full to stdout/stderr just to debug a deadlock. In tests, use **fake payloads and byte counts**, and cap output size to avoid filling disks or CI logs.

## 56. Temp File and Lock Cleanup Differs from "Delete Every File Matching a Pattern"

Suppose a job uses:

```text
/tmp/worker.abcdef/job.in
/tmp/worker.abcdef/job.out.part
/tmp/worker.abcdef/lock
```

These are **illustrative** names inside a hypothetical directory created with a safe API. When interrupted:

1. Stop the child writing `job.out.part`.
2. Close file streams and release lock handles.
3. Discard partial output according to commit policy.
4. Remove entries **known to belong to this job**.
5. Remove the directory only when empty.
6. Record an orphan/recovery event if cleanup is incomplete.

Never use `rm -rf /tmp/worker.*`, because it can delete another job's or running process's workspace. Similarly, PowerShell `Remove-Item -Path "$root\*" -Recurse` can match outside the intended scope; use `-LiteralPath` and ownership records.

## 57. Post-Crash Locks Cannot Be Inferred Solely from a PID

A lock marker might record:

```text
pid=12345
start_time=...
host=worker-a
```

If the process dies, the PID can be reused. Across containers, the same PID can refer to different processes by namespace; on network filesystems, another host can use the same PID.

A reaper that checks `kill -0`/a PID file and deletes the lock can mistakenly delete the lock of an active job. You need **owner identity, generation ID/lease, timeout, and backend lock semantics**. For local processes, handle-based locks such as `flock` or Windows file sharing are preferred when suitable.

Crash tests should verify that the next run acquires the lock **through a valid protocol**, not by blindly deleting the lock file by name.

## 58. Do Not Use Timeout to Simulate Every Failure Type

Some failures cannot be reproduced solely with `sleep`:

- Permission denied during cleanup.
- Disk full.
- Network partitions and retries.
- File deleted by another actor.
- Interrupted system calls/partial writes.
- Deadlock between two locks.
- Child exiting 0 while output is missing.
- Parent killed before creating the resource registry.

Each failure mode needs **its own fault injection**; `sleep` is only useful to make an operation wait past a deadline. Design the suite around failure modes and check post-conditions.

## 59. Fixture Data and Secrets in Timeout Tests

When testing jobs that use credentials, do not put real tokens into xtrace or process arguments. Use:

- Dummy tokens matching the expected format but non-functional.
- Fake endpoints/fixtures or stubs.
- Fake files inside a private temp directory.
- Error types/status codes instead of verbatim HTTP headers.
- Log events like `cancel_reason=timeout`, `cleanup_status=ok/failed`.
- Bounded log verbosity and artifact retention.

Do not enable `bash -x` or PowerShell transcripts on a job carrying production secrets just to see where it stopped. If a leak happens even in a test, apply data handling and access policies as well.

## 60. CI Cancellation Does Not Necessarily Match a User Pressing `Ctrl+C`

In CI, a runner can:

- Send TERM to a shell wrapper.
- Directly terminate a container or runner process.
- Wait a grace period and then force-terminate.
- Cancel a job due to a platform timeout.
- Shut down an ephemeral VM once the task is marked canceled.

Pressing `Ctrl+C` in a developer terminal **does not prove** the same traps execute on the CI runner. Inspect the CI job implementation, shell selection, and OS, and test directly in a **dedicated test pipeline** with appropriate permissions.

Measure: whether the final job status accurately reports canceled/timed-out, whether children are left behind, whether staging artifacts were wrongly published, and whether the temp workspace is cleaned by runner teardown or a reaper.

## 61. CI Step Timeouts and Workflow Timeouts Are Two Different Boundaries

An automation workflow may contain:

```text
Step A: download input, deadline 20 s
Step B: run converter, deadline 2 min
Step C: validate and publish, deadline 30 s

Job overall deadline: 4 min
Runner shutdown grace: provider-defined
```

If Step B times out but Step C still runs because the status was swallowed, the pipeline might publish partial output. If the job's overall deadline hits during cleanup, the CI runner may stop before the script finishes deleting files.

Your policy should state:

1. Every critical step has a deadline and clear error propagation.
2. Publishing happens only after validation succeeds.
3. Which cleanup steps can still run when a job is canceled (platform-dependent).
4. Residual data in external storage needs an official reaper/retention rule.
5. Job retries have an idempotency contract so valid outputs are not overwritten.

## 62. Docker PID 1 and Signal Forwarding Change Test Behavior

In a Docker container, PID 1 receives signals from the runtime during container stop. If the entrypoint is a shell wrapper, the signal goes to **the shell**, and is not necessarily forwarded properly to the worker process.

```dockerfile
# Exec form usually preserves argument boundaries and PID structure cleanly:
ENTRYPOINT ["/app/worker"]
CMD ["--mode", "batch"]

# Alternative shell form:
# ENTRYPOINT /app/worker --mode batch
```

This is an illustrative excerpt, not a complete Dockerfile. Exec form alone does not make a worker handle TERM properly; the worker itself must support signal handling or cancellation. If a wrapper must run shell logic, proper signal forwarding and child reaping are required, potentially using `exec` to replace the shell at the end or a suitable init process.

**Test:** request a container stop with a graceful timeout and check whether the worker receives the request, exits within the limit, leaves no descendants or partial outputs, and does not rely on PID 1 handling default signals like an ordinary process.

## 63. Kubernetes Termination Is a Pod Contract, Not Just a Script

Kubernetes typically gives workloads a configured **termination grace period** before force-killing processes that have not stopped. Containers may receive a `preStop` hook call and termination signals per runtime/protocol rules.

In tests, pay attention to:

- `terminationGracePeriodSeconds` and how much time remains for the worker.
- `preStop` hooks consuming part of the grace period.
- Readiness/draining: stopping new requests before closing connections.
- Sidecars and multiple containers having separate lifecycles depending on orchestration/version.
- Persistent volumes/output stores versus Pod ephemeral filesystems.
- Child processes spawned by the worker needing supervision/reaping.
- Force-kills, evictions, and node crashes preventing handlers from finishing.

Do not treat deleting a test Pod as identical to "sending SIGTERM directly to a Bash script". Test in an authorized test deployment and **never affect production workloads**.

## 64. Cron, systemd, and Windows Task Scheduler Have Distinct Timeouts

- **Cron:** a cron expression mainly defines when a job starts and does not inherently provide a global script deadline. Runs can overlap if the previous run has not finished.
- **systemd:** the service manager has configurable stop, timeout, and kill modes; behavior depends on the unit configuration and PID tracking.
- **Windows Task Scheduler:** enforces execution time limits and task-stop options according to task settings, accounts, and sessions.
- **PowerShell scheduled jobs:** can differ from `Start-Job` inside an interactive console.

Tests must use **the target service manager's actual configuration** as inputs rather than assuming uniform defaults. If a job runs every minute but occasionally takes 2 minutes, design overlap protection and stale-resource handling.

In learning exercises, describe scenarios only; do not alter real service units, crontabs, or Task Scheduler jobs.

## 65. Race: Operation Completes at the Same Time the Deadline Fires

A classic flaky test:

```text
operation completes at t=1.000 s
timeout fires at t=1.000 s
result becomes success or timeout depending on scheduling
```

When completion happens right at the boundary, event arrival order can vary across runs. That is not always a bug; the contract must decide **who has authority to pick the final state**.

Design approach:

1. Use a state machine with `RUNNING`, `CANCEL_REQUESTED`, `SUCCEEDED`, `FAILED`, `TIMED_OUT`.
2. Allow only one terminal transition via proper synchronization.
3. Publish output only when state and validation allow it.
4. If cancellation arrives **after the commit point**, treat it as "completed" or "canceled after commit" per contract rather than blindly deleting valid output.
5. Run repeated boundary tests to uncover races instead of asserting an unguaranteed timing order.

## 66. State `CANCEL_REQUESTED` Does Not Equal `CANCELED`

A program may have received a cancel request yet still need to:

- Send stop to its child.
- Wait for the child to acknowledge.
- Complete a transaction rollback.
- Close sockets/files.
- Release locks.
- Report the final result to the scheduler.

Distinguish in logs:

```text
event=cancel_requested reason=deadline
event=child_stop_requested
event=child_exited status=terminated
event=cleanup_completed
event=job_final_status timed_out
```

In this example, the lines represent a **hypothetical** event schema, not real logs. Never treat a successful `Stop-Job` or `kill -TERM` call as proof that stopping and cleanup completed; the operation may only have submitted the request.

## 67. The Commit Point Governs Post-Publish Cancellation Handling

Suppose a job writes a new report:

```text
Create staging file
  → write
  → validate
  → commit/publish
  → delete staging directory
```

If canceled **before commit**, staging is normally discarded and no output is published. If canceled **after commit**, the report may already be valid; cleanup must not delete the final output just because a late signal arrived.

A retry may re-run with the same run ID. Test **idempotency**: no duplicate publishing, no unauthorized overwrites, and no confusion between files from an earlier attempt and the current attempt.

Do not run `mv`/`Move-Item` against persistent production data in exercises. Use sandbox fixtures when testing atomic publish and verify same-filesystem semantics.

## 68. Cleanup May Need Its Own Timeout and Bounded Retries

For example, a network mount might temporarily stop responding during `unlink`. If cleanup waits forever, the job holds resources and fails to report status back to the scheduler.

Good design:

- Independent timeout for **cleanup** separate from the main operation.
- Finite retry count with appropriate backoff.
- Log the error category and ownership scope without logging sensitive data.
- Never retry deleting an unverified path.
- After cleanup timeout, hand the residual resource record to an authorized reaper.
- Never assume any runtime's `finally` continues running after the process itself is killed.

Test branches for cleanup success, permission denied, transient failure, and cleanup deadline reached. Never use a shared temp directory for destructive `chmod`/ACL tests.

## 69. Deterministic Timeout Tests Need Sufficient Time Separation

A test using:

```text
child duration = 100 ms
timeout = 99 ms
assert timeout happened
```

is flaky due to scheduler variance, cold starts, VM performance, and CI load. It is better to leave a **large margin** between the simulated operation time and the timeout—for instance, a stub sleeping several times longer than the environment timeout.

Even then, no wall-clock duration is guaranteed across all runners. Combine:

- A fake clock in unit tests without `sleep`.
- Barriers/latches to inject cancellation at an exact milestone.
- Integration tests on a small set of real-process cases.
- Assertions on **final state and cleanup** rather than exact millisecond counts.
- An overall timeout on the test suite itself to prevent hanging CI.

## 70. Test Cleanup at Exact Milestones Instead of Random Sleeps

To test "interrupted after creating files", a test harness can use a **handshake/barrier**:

```text
Child:
  create private workspace
  notify parent "READY: workspace created"
  wait at test-controlled barrier
  proceed only if released

Parent:
  wait for READY with bounded timeout
  request cancel of owned child
  wait/reap with grace and fallback
  check workspace remains/absent per contract
```

This injects faults at an exact milestone rather than "sleep 0.3s and send a signal" blindly. **Pass READY via framed IPC/stdout**, not by parsing raw logs that could be spoofed by untrusted input.

If the test must simulate a force-kill, target a **separate child process** spawned by the harness—never force-kill the test runner itself.

## 71. Fake Clocks and Test Clocks Must Never Touch the System Clock

Unit tests for schedulers and deadlines should receive their clock via dependency injection:

```text
clock.now() = 0 ms
worker.start()
clock.advance(500 ms)
assert worker still running
clock.advance(500 ms)
assert cancel_requested == true
```

This is pseudocode and never modifies NTP or the system clock. Altering the OS clock to force timeouts is dangerous: it breaks certificates, logs, schedulers, and other jobs.

In real code, abstract a `Clock`/`TimeProvider` per runtime, verify monotonic time semantics, and avoid mixing wall timestamps with elapsed durations.

## 72. Testing Cleanup Under Secondary Failures

Simulation:

```text
main_task -> timeout
child_stop -> succeeds
close_stream -> succeeds
remove_temp_file -> throws PermissionDenied
release_lock -> succeeds
job_status -> timed_out + cleanup_warning
```

Tests should verify that an exception in `remove_temp_file` does not skip `release_lock` when resources are independent. A cleanup manager can **collect multiple cleanup errors**, continue remaining safe steps, and report them together.

Still, "best effort" must never delete out of scope or escalate privileges. When permission is denied, log the residual resource with a policy-filtered ID/path for an operator to handle.

## 73. Test Levels: Unit, Integration, System, and Recovery

| Layer | What It Proves Well | Limitations |
|---|---|---|
| Unit with fake clock/process | Stop/wait/cleanup order, state transitions | Does not prove OS signals |
| Component with temp files | Permissions, handles, cleanup APIs | Does not prove CI host behavior |
| Integration with test child | Timeouts, status, streams, direct PID | May not cover grandchildren |
| Container/system test | PID 1, signal forwarding, cgroup behavior | Dependent on runtime/orchestrator |
| CI cancellation drill | Runner timeout/cancel behavior | Needs dedicated test workflow and permissions |
| Recovery/orphan test | Reaper/lease after crash | Requires isolated test infrastructure |

Do not start by killing a production Pod or interrupting a live service when a fake-resource unit test can expose the logic flaw first. When OS behavior must be verified, use an **authorized, isolated, and recoverable** environment.

## 74. Structure of a Verifiable Test Case

Sample test specification:

```yaml
case: timeout_after_temp_created
environment: isolated_test_runner
resource_scope: unique_private_workspace
trigger: controlled_deadline
observable:
  - cancel_requested
  - owned_child_exited
  - no_partial_output_published
  - temp_workspace_removed_or_flagged_for_reaper
  - exit_reason_is_timeout
  - no_secret_in_logs
cleanup_policy:
  grace_period: bounded
  force_stop: only_owned_test_process
  orphan_recovery: allowed_test_namespace_only
```

This is an **illustrative template**, not an executable config for a specific framework. Each observable must be measured using APIs supported by the suite's runtime.

## 75. Practice A — Python `try/finally` Runs on Exception

Example creating no files or processes:

```python
events = []

try:
    events.append("task_started")
    raise ValueError("simulated failure")
except ValueError:
    events.append("main_failed")
finally:
    events.append("cleanup_requested")

assert events == [
    "task_started", "main_failed", "cleanup_requested"
]
print("PASS:", ",".join(events))
```

Question: if the process is force-killed inside the `try` block, is `finally` guaranteed to run? **No**. This test proves exception control-flow handling only; it does not replace crash/recovery tests.

## 76. Practice B — Python Temp Directory Cleaned Up on Error

```python
from pathlib import Path
from tempfile import TemporaryDirectory

observed_root = None
try:
    with TemporaryDirectory(prefix="timeout-lab-") as root:
        observed_root = Path(root)
        (observed_root / "data.txt").write_text(
            "fake data\n", encoding="utf-8"
        )
        raise RuntimeError("injected error")
except RuntimeError:
    print("Expected failure caught")

assert observed_root is not None
assert not observed_root.exists()
print("PASS: temporary workspace no longer exists")
```

This exercise creates a private directory using the Python standard library; the context manager cleans it up when an exception occurs under normal conditions. No network calls, secrets, or project files are modified.

If in some environment a file is still held open by a child, cleanup can fail; production tests need a policy for that error rather than only asserting a simple happy path.

## 77. Practice C — Python Timeout of a Direct Child

```python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import time; time.sleep(3)"],
        timeout=0.2,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
    )
    raise AssertionError("Expected TimeoutExpired")
except subprocess.TimeoutExpired:
    print("PASS: timeout observed for owned test child")
```

`subprocess.run` handles killing and waiting for the **direct child** per the timeout API; this exercise touches no other processes. **Do not** use this result as proof that a tool spawning daemon grandchildren is also cleaned up.

The exercise may take longer than 0.2 seconds due to scheduling/process startup; do not assert exact elapsed time.

## 78. Practice D — Python `Popen.communicate` Requires Explicit Cleanup

```python
import subprocess
import sys

p = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(3)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    p.communicate(timeout=0.2)
except subprocess.TimeoutExpired:
    p.kill()
    p.communicate()

assert p.poll() is not None
print("PASS: owned direct child reaped")
```

This exercise kills only the **direct child** spawned by `Popen`. With `communicate`, failing to call `kill()/terminate()` and `communicate()` after a timeout can leave the child running.

Production code needs a graceful cancellation protocol if the tool supports it. In this lab, force-stopping a Python `sleep` is narrow and controlled.

## 79. Practice E — Bash Capturing Exit Status After Intentional Failure

In Bash:

```bash
if false; then
  printf 'unexpected success\n'
else
  rc=$?
  printf 'expected failure: status=%s\n' "$rc"
fi
```

Expected output prints a nonzero status, usually `1`. No xtrace is enabled and no files are modified. The exercise observes the exit code of a builtin rather than interrupting a script processing real data.

Question: why should you avoid `if ! false; then rc=$?` when you need the original status? Because the `!` operator inverts the status before it is captured.

## 80. Practice F — Bash Cleanup in a Subshell Exiting Intentionally with `exit 7`

Run only on Bash with compatible `mktemp`/`rmdir`:

```bash
(
  umask 077
  workdir="$(mktemp -d "${TMPDIR:-/tmp}/exit-lab.XXXXXXXX")" || exit 2
  trap 'rmdir -- "$workdir"' EXIT
  printf 'subshell will exit nonzero on purpose\n'
  exit 7
)
rc=$?
printf 'observed subshell exit=%s\n' "$rc"
```

This creates a single private empty directory and removes **only that directory** inside the `EXIT` trap. Because the handler does not call `exit 0`, the subshell normally preserves code 7 if cleanup succeeds.

Do not wrap this snippet directly inside a parent script using `set -e` without handling the intentional nonzero exit; that case requires evaluating how `errexit` interacts with the test. Do not use `rm -rf` to "make the exercise pass".

## 81. Practice G — Bash Sending TERM Only to a Just-Created Child

```bash
sleep 3 &
pid=$!

if kill -TERM "$pid" 2>/dev/null; then
  printf 'TERM requested for owned test child\n'
fi

if wait "$pid"; then
  printf 'child completed normally\n'
else
  rc=$?
  printf 'child stopped/nonzero status=%s\n' "$rc"
fi
```

Use only the PID obtained directly from `$!` right after starting the lab's `sleep`; never use externally supplied PIDs or process name patterns.

The resulting status can vary if the child exited before the signal arrived or due to OS/shell semantics. What matters is verifying **that TERM was requested and the right child was waited on**, not always seeing the literal number 143.

## 82. Practice H — PowerShell `try/finally` After an Error

```powershell
$events = [System.Collections.Generic.List[string]]::new()
try {
    $events.Add('started')
    throw 'simulated failure'
}
catch {
    $events.Add('failed')
}
finally {
    $events.Add('cleanup')
}

if (($events -join ',') -ne 'started,failed,cleanup') {
    throw 'Unexpected control flow'
}
Write-Output 'PASS: finally executed'
```

This example creates no files or processes. It simulates a **terminating error**; it does not prove that every non-terminating error from a PowerShell cmdlet enters `catch`.

If a test invokes `Remove-Item` where a non-terminating error may occur, verify `-ErrorAction Stop` and the appropriate status-handling policy.

## 83. Practice I — PowerShell `Wait-Job -Timeout` and Lab Job Cleanup

```powershell
$ownedJob = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 4
    'complete'
}

try {
    $done = Wait-Job -Job $ownedJob -Timeout 1
    if ($null -eq $done) {
        Write-Output 'wait expired; job might still be running'
        Stop-Job -Job $ownedJob -ErrorAction Stop
    }
}
finally {
    if ($ownedJob.State -in @('Running','NotStarted','Stopping')) {
        Stop-Job -Job $ownedJob -ErrorAction SilentlyContinue
    }
    Remove-Job -Job $ownedJob -Force -ErrorAction SilentlyContinue
}
```

Operate only on `$ownedJob` created by this snippet. Do not stop all PowerShell jobs in the session. After `Wait-Job -Timeout`, explicitly **request stop** rather than assuming the job finished.

On a host that does not support background jobs, mark the test skipped with a clear reason rather than modifying the system to force it to run.

## 84. Practice J — Python Simulating a Cancellation State Machine

```python
state = "RUNNING"
events = []

def request_cancel():
    global state
    if state == "RUNNING":
        state = "CANCEL_REQUESTED"
        events.append("cancel_requested")

def finish_cleanup():
    global state
    if state == "CANCEL_REQUESTED":
        events.append("cleanup_complete")
        state = "CANCELED"

request_cancel()
assert state == "CANCEL_REQUESTED"
finish_cleanup()
assert state == "CANCELED"
assert events == ["cancel_requested", "cleanup_complete"]
print("PASS: cancellation state transitions")
```

This exercise uses no OS signals. It separates **receiving a stop request** from **completing cleanup**; in real concurrent code, synchronized/atomic state transitions are required rather than a simple global variable.

If publishing already committed before cancellation arrived, the state machine logic must reflect the commit point and avoid deleting valid output.

## 85. Practice K — Identifying Leftover Resources When the Parent Is Killed

A paper scenario:

```text
T1 create private directory D
T2 open output.part inside D
T3 spawn child C writing output.part
T4 parent receives SIGKILL
T5 external observer checks D, C and output store
```

Answers:

1. Does the parent's `EXIT` trap run? **No**.
2. Is child C guaranteed to stop on its own? **No**; depends on supervisor/process-group/runtime.
3. Is `D` guaranteed to disappear automatically? **No** if it is a persistent filesystem path.
4. Whose responsibility is post-verification? **The authorized supervisor/reaper**.
5. Should you delete every `/tmp/D*`? **No**; ownership/lease must be verified.
6. Can you report the job as "cleanup complete" just because the parent disappeared? **No**.

Do not execute `SIGKILL` against any terminal, shell, container, or arbitrary PID in this exercise.

## 86. Practice L — Testing Timeout and Cleanup Against a Contract

Given this table:

| Scenario | Exit Reason | Child State | Temp Directory | Publish |
|---|---|---|---|---|
| Success | completed | exited | removed | validated result |
| Main error | application_error | exited | removed | no |
| Soft cancel | canceled | exited after grace | removed | no |
| Timeout | timed_out | force-stopped only if needed | removed or reaper-needed | no |
| Crash/KILL | unknown until observed | verify externally | verify externally | check commit point |
| Cleanup error | previous reason + cleanup_warning | verify externally | residual flagged | according to commit |

Task: add to each row **who observes** the post-conditions and the valid **wait interval**. For the crash row, only an external process or CI orchestrator can confirm remaining resources.

Do not use a log message `"cleanup started"` as proof of `"cleanup completed"`. To PASS, verify the actual state at the filesystem/process level or via an API offering that guarantee.

## 87. Scenario 1 — Command Timed Out Yet Child Still Writes Files

A Python pipeline uses `Popen.communicate(timeout=1)`. When `TimeoutExpired` is raised, the handler only prints "timeout" and returns to the scheduler, without calling `kill/terminate` or `communicate/wait` to reap the child.

**Consequence:** the child can keep writing `output.part`, holding file handles, and producing output after the parent declared failure. A subsequent retry might reuse the temporary filename and mix data from two attempts.

**Fix:**

1. Choose an API with a clear contract, or write cancel/stop/wait explicitly inside `except TimeoutExpired`.
2. Operate only on the process object/handle of the newly created child.
3. Wait for the child to exit within the allowed limit and drain stdout/stderr properly.
4. Clean up staging **after** the child has stopped writing.
5. Use a private workspace per attempt and run an external orphan check if stopping fails.

The test PASSES only when **the child is no longer active and no partial result is published**, not merely because `TimeoutExpired` was caught.

## 88. Scenario 2 — PowerShell `Wait-Job -Timeout` Returns Before the Job Stops

A PowerShell workflow creates a background job, then runs:

```powershell
# Analysis sample:
# $done = Wait-Job -Job $job -Timeout 5
# Write-Output 'finished or timed out'
```

If `$done` is `$null`, the caller only knows **no completion occurred within the wait window**. If it proceeds to delete temp files, the job may still be reading or writing them.

**Fix:** after a wait timeout, transition to `cancel_requested`, call `Stop-Job` on that exact job object, verify state/recovery, call scoped `Remove-Job`, and clean up files once neither job nor children are using them. If the job spawns native descendants, manage them with appropriate process tooling.

Do not use `Get-Job | Remove-Job -Force` to "clean up" the session, because other jobs may belong to someone else.

## 89. Scenario 3 — SIGTERM Sent to Container, Worker Never Receives It

A Docker image runs a shell wrapper as PID 1; the worker is its child. When the orchestrator requests stop, the signal hits the wrapper, which fails to forward it to the worker. Once the grace period expires, the runtime force-kills the container; the job fails to flush or clean up as expected.

**Symptoms:** container logs only show "stop requested"; no "worker exited" event appears, staging remains on a persistent mount, and the next attempt hits a stale lock.

**Fix:**

- Identify PID 1 and the exact process tree in a test container.
- Prefer exec-form entrypoints when a shell is unnecessary.
- When a wrapper is required, forward signals and reap children reliably, or use a proper init/supervisor.
- Ensure the worker itself supports graceful shutdown where needed.
- Test stops at multiple milestones and include orphan recovery for force-kills.

Do not fix this by extending the grace timeout indefinitely: that merely hides the signal-forwarding bug.

## 90. Scenario 4 — Interrupted Right After Atomic Publish

A job validates and atomically publishes a report, then receives `SIGTERM` before deleting its staging directory. The cleanup handler uses an overly broad file list and accidentally deletes the newly published report.

**This is an ownership and commit-point design bug**, not a signal-delivery bug.

Proper design:

1. Separate temporary resources from **separately managed final outputs**.
2. After commit, remove the final output from the temporary resource registry.
3. Cleanup deletes only staging/temp items owned by the attempt.
4. Support retries via generation/attempt IDs without double-publishing or deleting valid outputs.
5. Test `SIGTERM` **before and after commit** to ensure distinct outcomes per contract.

Never write cleanup as "delete every file the task touched"; some resources change ownership upon commit.

## 91. Scenario 5 — Timeout Test Randomly Fails in CI

On a laptop, a test sleeps 500 ms in the child with a 480 ms timeout, usually timing out as expected. On faster, slower, or heavily loaded CI runners, it oscillates between success and timeout.

**Root cause:** the test asserts an unsynchronized event ordering near a tight time threshold. This is a **flaky test**, not necessarily a bug in the timeout runtime.

**Fix:**

- For unit tests, use a fake clock and fake scheduler.
- For integration tests, set the timeout far away from the simulated child duration, not tight against the boundary.
- When injecting cancellation at an exact point, use a barrier/handshake instead of a timing guess with `sleep`.
- Assert final outcome and child cleanup, not exact millisecond counts.
- Apply an outer timeout to the whole suite so CI does not hang if stop handling breaks.
- Run repeated iterations to detect races and log runtime/OS/tool versions.

A reliable test proves the **operational contract** instead of getting lucky with deadline timing.

## 92. Troubleshooting Matrix for Interruption, Timeout, and Cleanup

| Symptom | Likely Cause | Next Check |
|---|---|---|
| Pressed `Ctrl+C` but cleanup did not print | Trap not registered or signal went to another process group | Inspect trap and foreground group |
| Sending TERM to parent does not stop child | Parent does not forward/cancel child | Manage owned child handles/PIDs |
| `trap EXIT` did not run after KILL | `SIGKILL` cannot be caught | External orphan recovery |
| SIGINT trap runs late | Shell waiting on foreground child | Test exact signal path and child behavior |
| Trap reports cleanup yet files remain | Handler failed or child still holds open file | Inspect files/handles from observer |
| Shell returns 0 after command fails | Logging/cleanup overwrote `$?` | Capture primary exit code immediately |
| `if ! command` gives 0 in error branch | `!` inverted status | Use `if command; then ... else rc=$?` |
| `PIPESTATUS` only shows debug command's status | Overwritten by subsequent command | Capture immediately after pipeline |
| `set -e` does not exit | Errexit contextual exceptions | Test each call/branch explicitly |
| `pipefail` rejected | Shell does not support the option | Select proper Bash/runtime |
| GNU `timeout` returns 124 | Child expired in default mode | Check timeout reason/options |
| `timeout` command missing | BSD/macOS/BusyBox differs from GNU | Dependency/feature gate |
| `timeout --preserve-status` returns odd code | Mode changes returned status | Check tool version/contract |
| `wait PID` hangs forever | Wait has no built-in deadline | Use supervisor/time limiter |
| `kill -TERM PID` succeeds, child still runs | Signal request is not exit confirmation | Wait/reap with deadline |
| `kill -0` PASS but wrong identity | Zombie/PID reuse or cross-namespace PID collision | Process handle/ownership |
| `sleep` interrupted yet grandchild lives | Child spawned detached descendants | Supervisor/process-tree strategy |
| `kill -- -PGID` affects terminal | Wrong process group targeted | Never kill a group without verifying ownership |
| Bash deletes temp file while child uses it | Cleanup ran before stop/wait | Fix dependency order |
| File unlinked yet disk still full | POSIX handle still open | Close child/handle |
| Windows `Remove-Item` fails | Open handle/ACL/file sharing | Dispose and stop child properly |
| Workspace non-empty on `rmdir` | Extra files, child still writing | Verify ownership, do not delete blindly |
| `rm -rf` deletes data outside job | Shared temp root or miscomputed path | Delete only owned workspace |
| Lock from prior run blocks retry | Crash orphan lacks reaper | Lease/owner/stale recovery |
| PID in lock matches another process | PID reuse/namespace difference | Never infer owner from PID alone |
| Job spawns many children, waits on one | Missing child process registry | Track every handle/PID |
| PowerShell `Wait-Job -Timeout` returns null | Timeout only stopped waiting | Call `Stop-Job` on owned job |
| Executable remains after `Stop-Job` | Native descendant outside job scope | Track direct native processes |
| `Remove-Job` cleans wrong job | Used session-wide `Get-Job` | Target only test-created objects |
| `Wait-Process -Timeout` expires, PID lives | Cmdlet does not terminate | Explicit stop protocol |
| `WaitForExit(ms)` false yet process runs | Method only bounds waiting | Request stop/kill for right owner |
| `CloseMainWindow()` does nothing | Headless process/no main window | Choose tool's stop protocol |
| PowerShell `finally` skipped on force-stop | Process was terminated | External recovery |
| Non-terminating error misses `catch` | PowerShell error model | Use `-ErrorAction Stop` where appropriate |
| `$LASTEXITCODE` looks stale | No recent native invocation | Capture immediately after native call |
| Python `Popen.communicate(timeout)` leaves child | Caller forgot kill/wait | Explicit kill and communicate |
| Python `subprocess.run(timeout)` leaves grandchild | API manages direct child only | Tree supervisor if required |
| Python `asyncio.wait_for` times out, tool lives | Canceled await != canceled process | Stop/reap process separately |
| Node timer fires, process stays open | `kill` semantics/child not exited | Observe `close`/error |
| Node `exec` fails on buffer, not timeout | `maxBuffer` exceeded | Separate output-size and time failures |
| Java `Process.waitFor(timeout)` returns false | Timeout only ends waiting | Stop/await direct process |
| Go `CommandContext` kills, child tree lives | Default controls direct process only | Manage descendants explicitly |
| CI canceled yet volume staging stays | Force-stop/cleanup skipped | Orphan reaper/retention |
| CI reports "success" after timeout | Exit reason swallowed or step skipped | Propagate timeout status |
| Container gets stop, worker misses it | Shell PID 1 does not forward signals | Exec form or forwarding supervisor |
| K8s Pod killed before cleanup | Grace period expired / `preStop` used budget | Adjust shutdown budget |
| Service leaves child after restart | Unit/kill-mode/PID tracking mismatch | Test service supervisor |
| Cron jobs overlap | Interval shorter than duration | Lease/overlap control |
| Report published despite job timeout | Missing state/commit check | Validate before publish |
| Valid report deleted by cleanup | Final output treated as temp | Transfer ownership at commit |
| Timeout test fluctuates PASS/FAIL | Tight timing threshold, scheduler load | Fake clock/barrier |
| Cleanup PASS asserted from log only | Log does not prove filesystem state | Independent observer verification |
| Test suite hangs after timeout | No suite-level deadline/teardown | Outer timeout + owned cleanup |
| Child blocks on full pipe | Parent waits without draining | Communicate/concurrent reads |
| Child never sees EOF | Parent did not close stdin | Close input per protocol |
| Cleanup hits permission denied | ACL/identity mismatch | Report residual, do not blindly elevate |
| Cleanup error hides primary failure | `finally`/trap throws after main error | Preserve primary cause |
| Retry overwrites old artifact | Missing attempt/version/idempotency | Commit policy and generation ID |
| Logs expose secrets during timeout test | Full trace/debug enabled | Dummy inputs, allowlisted logs |
| Cleanup skipped after reboot | Process-level `finally` has no chance | Out-of-process recovery task |

**Fast diagnosis rule:** identify whether the failure sits in **signal delivery**, **wait timeout**, **process stopping**, **child reaping**, **filesystem cleanup**, or **publish/retry**; record exact OS/runtime and trigger source. Only after locating the layer should you add tracing appropriate for the test's permissions and data sensitivity.

## 93. 50-Point Checklist for Interruption, Timeout, and Cleanup Tests

1. **Write a terminal-state contract**: success, failure, canceled, timed_out, killed, cleanup_failed.
2. **Distinguish requesting a stop from the child having exited.**
3. **Identify the actual interpreter**: POSIX sh, Bash, PowerShell, CMD, or another runtime.
4. **Verify timeout/signal tool versions** before relying on any option.
5. **Specify the operation deadline and when measurement starts.**
6. **Specify the grace period** reserved for soft shutdown.
7. **Define an outer deadline** for the whole job/test suite.
8. **Never rely on a jumpable wall clock** to measure elapsed time.
9. **Never assert exact millisecond durations** on CI runners.
10. **Use fake clocks/unit tests** for deadline logic and state machines.
11. **Use barriers/handshakes** to inject faults at exact milestones.
12. **Run integration tests in isolation** using fake data.
13. **Never send signals to externally supplied PIDs** in labs.
14. **Never use broad `killall`/`pkill -f` patterns** to clean up children.
15. **Track process handles/PIDs from creation time**, not by searching names later.
16. **Test SIGINT, TERM, and KILL as distinct branches.**
17. **Never expect traps/`finally` to run after SIGKILL/crashes.**
18. **Register cleanup immediately after workspace creation.**
19. **Create an exclusive temporary workspace per run/attempt.**
20. **Never delete `TMPDIR` or shared temp roots.**
21. **In Bash, preserve the original exit status** before cleanup or logging.
22. **Never use `if ! command; then rc=$?` to capture the original code.**
23. **Verify `set -e` and `pipefail` in their actual control-flow context.**
24. **Capture Bash `PIPESTATUS` immediately** if stage-level status is needed.
25. **Treat GNU `timeout` as a versioned dependency** with its own exit codes.
26. **Never assume `timeout` controls all descendants in every topology.**
27. **After `kill`, wait/reap the child appropriately.**
28. **Never treat `kill -0` as proof of process ownership.**
29. **Clean up children/streams/locks before deleting shared files** when required by protocol.
30. **In PowerShell, distinguish `Stop-Job` from `Stop-Process`.**
31. **Never treat `Wait-Job -Timeout` as killing the job.**
32. **Never treat `Wait-Process -Timeout` as stopping the process.**
33. **Never treat `Process.WaitForExit(ms)` as force-stopping.**
34. **In PowerShell `finally`, close/`Dispose` handles explicitly.**
35. **Check native `$LASTEXITCODE` separately from the cmdlet error model.**
36. **In Python, distinguish `run(timeout)` from `Popen.communicate(timeout)`.**
37. **Ensure `Popen` children are terminated/killed and reaped on timeout.**
38. **Never assume `asyncio.wait_for` stops a native subprocess.**
39. **In Node/Go/Java, verify stop semantics for the exact API version.**
40. **Read/drain stdout/stderr and close stdin per protocol** to prevent deadlocks.
41. **Test CI runner cancellation and container PID 1 behavior** in a dedicated environment.
42. **Test Kubernetes/systemd/Task Scheduler against real host policies.**
43. **Never publish partial output after timeout or validation failure.**
44. **After commit, never treat final output as temp to clean up.**
45. **Design idempotent retries with attempt/generation IDs.**
46. **Verify post-condition files/locks/processes from an independent observer** when required.
47. **When cleanup fails, report residual resources to an authorized reaper.**
48. **Never delete orphans using blind globs or unverified PIDs.**
49. **Never enable full tracing with real credentials during timeout tests**; use dummy data.
50. **Mark a test PASS only when both termination reason and post-conditions match** the contract.

### Sample Report for a Measured Case

```text
case_id=term_during_child_run
shell_or_runtime=<known-version>
trigger=<owned-process-cancel>
main_state=<canceled-or-timed_out>
main_exit=<integer-or-platform-reason>
owned_child_state=<exited-confirmed>
workspace_state=<removed-or-reaper-needed>
published_artifact=<none-or-validated>
cleanup_state=<ok-or-failed>
elapsed_ms=<measured>
sensitive_values_logged=false
```

This sample is a **suggested schema**, not evidence that a test ran. Never log raw command lines or secrets to populate fields; use categorized IDs, status codes, and measurements.

## 94. Self-Check Questions and Answer Hints

1. Why is testing only the happy path insufficient for automation scripts?
2. What is the difference between `failed`, `canceled`, and `timed_out` jobs?
3. How does "soft" cancellation differ from force-kill regarding cleanup?
4. How does `SIGINT` typically originate in an interactive terminal?
5. Does `Ctrl+C` typically target a single PID or a foreground process group?
6. Can `SIGTERM` be handled by a script?
7. Why does `SIGKILL` not run `trap EXIT`?
8. Can `SIGSTOP` be caught or ignored?
9. Why does container PID 1 require separate testing?
10. When can an outer CI deadline prevent cleanup from finishing?
11. How does a connect timeout differ from an overall operation timeout?
12. Does a `Wait-Process` timeout automatically stop the process?
13. Should duration be measured with wall clock or monotonic clock when both are available?
14. Why is a test sleeping 99 ms against a 100 ms timeout prone to flakiness?
15. Which phase is the grace period intended for?
16. Why does "sent TERM" not equal "child exited"?
17. Which resources must have an assigned owner before cleanup?
18. Should you delete every file in `TMPDIR` on cancellation?
19. Why create a new private workspace for each attempt?
20. Why distinguish staging files from committed output?
21. What is Bash `trap EXIT` commonly used for?
22. Should cleanup be registered before or immediately after workspace creation succeeds?
23. Why must a cleanup handler save `$?` immediately upon entry?
24. What goes wrong with `if ! command; then rc=$?` when trying to keep the original code?
25. Does `set -e` guarantee every nonzero command stops the script?
26. What two purposes do `pipefail` and `PIPESTATUS` serve?
27. Which exit code does GNU `timeout` normally use for standard expiration?
28. Can you assume every Unix system ships GNU `timeout`?
29. Which phase does `timeout --kill-after` serve?
30. Does a timeout wrapper always stop session-detached daemon grandchildren?
31. What does Bash `$!` normally capture after `command &`?
32. Why does `kill -0 PID` not prove a process is a child of the current job?
33. Does `wait PID` send TERM if the child has not exited?
34. If a child is still writing a file, why shouldn't staging be deleted before stop/wait?
35. How does PowerShell `Wait-Job -Timeout` differ from `Stop-Job`?
36. Do `Stop-Job` and `Stop-Process` act on the same kind of target?
37. If `Process.WaitForExit(1000)` returns false, does it mean the process was killed?
38. Does PowerShell `try/finally` run when Task Scheduler force-stops the task?
39. How does `$LASTEXITCODE` differ from `$?` in PowerShell?
40. What does Python `subprocess.run(timeout)` do to its direct child on timeout?
41. Does Python `Popen.communicate(timeout)` auto-kill the child?
42. Why call `communicate()`/reap after `Popen.kill()`?
43. Does `asyncio.wait_for` automatically stop a native process?
44. Which output limit besides timeout can cause Node `exec` to fail?
45. How does Go `exec.CommandContext` manage its direct child by default?
46. Why should timeout unit tests use fake clocks/barriers when possible?
47. When `SIGTERM` arrives after the commit point, should cleanup delete the final output?
48. How can you test cleanup when cleanup itself gets permission denied?
49. Why is a log `"cleanup requested"` insufficient to prove post-conditions?
50. Describe a complete workflow to test a job timeout without affecting other processes.

**Grouped answer hints:**

- **1–5:** Jobs can leave orphans on interruption; fail = application error, cancel = requested stop, timeout = deadline expired; graceful permits cleanup, force-kill usually skips it; `Ctrl+C` normally sends `SIGINT` to the foreground process group per terminal behavior.
- **6–10:** `TERM` can be trapped; `KILL`/`STOP` cannot; PID 1/wrappers affect signal forwarding; an outer deadline can interrupt cleanup itself.
- **11–15:** Connect timeout limits connection setup only; wait timeout does not kill processes; monotonic clock suits duration; tight thresholds cause races; grace period allows soft shutdown before force-stop.
- **16–20:** Requesting a signal does not confirm exit; owners must bind files/dirs/processes/locks/streams; temp roots are shared; per-attempt workspaces prevent collisions; commit point transfers ownership from staging to output.
- **21–25:** `EXIT` trap runs on handleable shell exits; register immediately after creation; capture `$?` before logging/cleanup; `!` inverts status; `errexit` has contextual exceptions.
- **26–30:** `pipefail` changes pipeline status, `PIPESTATUS` exposes each Bash stage; GNU timeout normally returns 124; not installed on every OS; `--kill-after` handles escalation; detached descendants may survive.
- **31–35:** `$!` holds the last background PID/job; `kill -0` does not verify ownership; `wait` only waits; stop/wait children before removing shared files; `Wait-Job -Timeout` only caps waiting while `Stop-Job` requests stopping.
- **36–40:** `Stop-Job` targets jobs, `Stop-Process` targets processes; `WaitForExit` false means it did not exit in time; force-stop skips `finally`; `$LASTEXITCODE` is numeric native status while `$?` is PowerShell Boolean; Python `run(timeout)` kills and waits on direct child.
- **41–45:** `Popen.communicate` timeout does not auto-kill; reap and drain pipes; `asyncio` cancellation does not guarantee stopping native processes; Node `exec` enforces `maxBuffer`; Go `CommandContext` by default kills direct child on context cancel.
- **46–50:** Fake clock/barrier prevents flakiness; never delete committed final output; permission failure during cleanup must log residuals and proceed safely; logs cannot replace filesystem/process observers; test strictly with owned child/temp, controlled triggers, deadlines/grace, and verify exit/output/process/cleanup/retention.

## 95. Conclusion

**Testing interruption, timeouts, and cleanup must verify much more than whether a command returned.** A wait API timing out may leave a process running; sending a signal does not prove a child exited; registering a `finally` or `trap EXIT` block does not guarantee it executes after a force-kill. And a `"cleanup complete"` log line is insufficient if files, locks, or child processes remain.

With **Bash**, test `SIGINT`, `SIGTERM`, and `SIGKILL` as distinct behaviors; use `trap` with clear ownership, capture status at the right moment, wait on children, and clean up the exact owned workspace. With **PowerShell**, distinguish `Wait-Job`, `Stop-Job`, `Wait-Process`, `Stop-Process`, `try/finally`, and handle `Dispose`; never treat a wait timeout as cancellation. With **Python, Node.js, Go, Java, and .NET**, read the exact timeout/stop semantics of your runtime and verify both direct children and descendants when the application spawns trees.

A reliable test suite relies on **dummy data**, fake clocks or barriers whenever possible, and sandboxed process integration tests touching only test-created resources. Results are verified through **exit reasons, leftover resources, output state at the commit point, and safe retryability**, rather than merely checking elapsed time or reading a single log line.

By combining the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module's fundamentals on shells, paths, quoting, environment variables, streams, pipelines, exit codes, and processes, learners can build automation that **stops within the right scope, leaves no background stray work, never deletes the wrong resources, and recovers cleanly from failures** across platforms.
