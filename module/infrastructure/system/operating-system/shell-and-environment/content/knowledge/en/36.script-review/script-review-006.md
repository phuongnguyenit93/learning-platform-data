# Reviewing Process Lifecycle and Interrupt Handling

## 1. Why must a script review examine startup, runtime, and shutdown?

A shell script is not merely a list of sequentially executed commands. It can spawn child processes, run background jobs, open pipes, hold file descriptors, create temporary files, receive signals, and be cancelled mid-flight by users, the operating system, CI runners, or service orchestrators. A script that "runs cleanly" in normal trials can still leave orphaned processes, produce incomplete output, return the wrong exit code, or hang on stop requests.

For instance, a mock backup job might print `DONE` while compression is still running in the background; a cancelled task might leave behind `result.partial`; or a wrapper using `cmd | tee log` might let CI see only `tee`'s exit code. These bugs rarely appear on the "happy path" yet cause real damage in production.

The lesson **"Reviewing Process Lifecycle and Interrupt Handling"** belongs to the **Script Review** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Per the module's goals, learners apply shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, PATH, and Bash-vs-PowerShell differences to automate work **safely and testably**.

**After this lesson, you can:**

1. Accurately describe parent/child processes, PIDs, process groups, sessions, foreground jobs, and background jobs.
2. Review startup, success, failure, interruption, timeout, closed stdin/stdout, and supervisor-driven shutdown paths.
3. Distinguish `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGPIPE`, and uncatchable signals like `SIGKILL` on Unix.
4. Inspect `trap` setup, exit-status preservation, waiting for children with `wait`, temporary file management, and bounded cleanup.
5. Spot bugs where wrappers drop signal forwarding, background jobs are never reaped, timeouts kill only the parent, or pipelines mask errors.
6. Compare termination mechanisms across POSIX sh/Bash, PowerShell, CMD, and the Windows process/job model.
7. Write safe tests simulating cancellation and failure inside an isolated workspace, evaluating both final state and side effects.

> **Scope:** Examples use demo processes, dummy files, and learner-owned workspaces; never send signals to system PIDs, stop real services, or delete out-of-scope data. Signals and process APIs depend on OS/runtime: test on the target platform rather than guessing from command names.

## 2. Process lifecycle: not a straight line of "run → done"

A program may be created yet not ready, waiting on stdin, suspended, asked to terminate, or exited while still waiting for its parent to collect exit status. Lifecycle must be described by **state and ownership**.

```mermaid
flowchart TD
    A["Prepare config / permissions / input"] --> B["Spawn or exec"]
    B --> C["Process initialization"]
    C --> D["Running / waiting I/O"]
    D --> E{"Event"}
    E -->|"Completed"| F["Exit + status"]
    E -->|"Error"| G["Fail + diagnostics"]
    E -->|"Interrupt / timeout"| H["Cancellation / shutdown"]
    H --> I["Stop accepting new work"]
    I --> J["Notify child / stop tasks"]
    J --> K["Bounded wait / cleanup"]
    F --> L["Parent wait / collect status"]
    G --> L
    K --> L
    L --> M["Postconditions + report"]
```

This diagram is **logical**: not every OS uses kernel state names literally matching these labels. Linux also has runnable, interruptible sleep, stopped, and zombie states; Windows has different thread/process states and API lifecycles.

### 2.1. Key milestones to review

| Milestone | Inspection question | Useful evidence |
|---|---|---|
| Pre-spawn | Are CLI, env, cwd, PATH, and permissions valid? | Filtered preflight log |
| Post-spawn | Is there a PID/handle? Is the child ready or just created? | Readiness check, process handle |
| Running | Are stdin/out/err drained? Is there a time bound? | Health/status, bounded logs |
| Normal exit | Is exit status propagated properly? | `wait`/process ExitCode |
| Interrupted | Does the child know it must stop? | Signal/cancellation test |
| Post-interrupt | Do temp files, locks, or child processes linger? | Postcondition + child tracking |
| Forced shutdown | Is there a recovery plan when cleanup cannot run? | Restart/recovery test |

### 2.2. "Process exists" does not mean "service ready"

`kill -0 PID` on Unix or checking an unexited process object provides limited liveness/permission information; it **does not prove** the application is ready for requests. Readiness must be a verified condition: bound socket, healthy API response, valid output artifact, or protocol-defined ready signal.

### 2.3. "Parent exited" does not mean "all children exited"

A shell can exit while children keep running or get reparented. If a wrapper launches a background task without waiting, CI can mark the job green before output finishes. Reviews must ask **who owns each child and who is responsible for waiting, stopping, and collecting status**.

### 2.4. Design unhappy paths from the start

Cover at least: completion, command failure, child failure, input EOF, early stdout consumer close, Ctrl+C, TERM from CI/supervisor, timeout, permission denied, and forced shutdown. Not every program must handle every signal, yet each requires a **documented contract and limits**.

## 3. How do process, job, process group, and session differ?

On Unix, a **process** is an execution unit with a PID; a **parent process** spawns children; a **process group** groups processes so terminals and signal APIs can target them together; a **session** relates to job control and controlling terminals. A shell **job** is shell-managed and may be a multi-process pipeline, not identical to a single PID.

### 3.1. Identifiers that must not be confused

| Identifier | Typical meaning | Warning |
|---|---|---|
| PID | One process | Can be reused after the process exits |
| PPID | Parent process ID | Changes when parent exits/reparenting occurs |
| PGID | Process group ID (Unix) | One group can hold multiple processes |
| SID | Session ID (Unix) | Not an application user session |
| Job ID, e.g. `%1` | Shell job-control identifier | Not an OS-global PID |
| Process handle (Windows) | Reference to a process object | Has its own lifetime/handle closing rules |
| Windows Job Object | Kernel-managed process group | Not equivalent to a Unix shell job |

### 3.2. Foreground and background jobs

```sh
# Example with a safe demo script in an isolated workspace.
sh ./demo-worker.sh            # foreground
sh ./demo-worker.sh &          # background in current shell
child_pid=$!
wait "$child_pid"              # wait for specific child
```

`$!` typically yields the PID of the most recently launched asynchronous job. For a **backgrounded pipeline**, PID/job semantics differ and do not automatically represent every child in the pipeline. `wait PID` works only on children/jobs managed by the shell, not arbitrary system PIDs.

### 3.3. PID reuse and the risk of signaling the wrong process

A PID is merely a number, not permanent ownership. After a process exits, the OS can assign that PID to a completely different process. Scripts should never save a PID to a file and blindly run `kill -9 "$(cat pidfile)"` in a later run. For long-lived process management, use process handles, PID paired with start time/identity, supervisors, or designed lock/ownership mechanisms.

### 3.4. Observing the process tree without altering the system

```sh
# Observation command; fields/options vary across Linux/BSD:
ps -o pid,ppid,pgid,sid,stat,command -p "$child_pid"
```

On Linux you can inspect via `ps` or `/proc`; on macOS/BSD flags differ. Never assume a `Z` (zombie) or `T` (stopped) state means the app is actively working; interpret states according to the OS.

## 4. Contract for reviewing process lifecycle

Before reading source code, ask the script owner to answer:

- **Who launches it?** User terminal, cron, CI, systemd, Kubernetes, Task Scheduler, SSH, container entrypoint?
- **Who may stop it?** Ctrl+C, parent, supervisor, timeout watchdog, admin, OS shutdown?
- **Does the script spawn children?** Max count? How is each awaited? Are there grandchildren?
- **Success criteria?** Exit 0 only, or also output, file, network state, and integrity checks?
- **Graceful shutdown:** On stop request, does it stop accepting new work, flush/checkpoint, and release resources?
- **Stop deadline:** If a child ignores shutdown, who escalates? Is there a bounded timeout?
- **Incomplete data:** `.partial` markers, atomic publish, idempotency, or recovery?
- **Error reporting:** Are stdout/stderr/exit codes and logs clear without leaking secrets?

### 4.1. Example contract for a batch job

```text
Job: synthetic-report-generator
Input: CSV fixture in a fresh test workspace
Run mode: noninteractive, one job at a time
Children: one worker process spawned by the script
Normal completion: worker exit 0 + valid output schema
Worker failure: wrapper exits nonzero + report not published
Cancellation: stop work, request child exit,
              bounded wait, keep partial artifact isolated
Forced kill: recovery on next run, not relying on trap
Scope: no impact on processes/files outside workspace
```

These clauses are an **illustrative design**, not kernel-enforced guarantees. Reviews must demand tests verifying each clause.

### 4.2. Define outcome precedence

If a child exits 2 just as the wrapper receives TERM, should the wrapper report success, failure, or canceled? The contract must define **precedence**. A common rule: record cancellation explicitly while keeping the worker's diagnostic error on the error channel, never defaulting either to exit 0.

### 4.3. Do not confuse a stop request with stop completion

Sending a signal or calling a cancellation API is only a **request**. The process may still be running, slow to handle, or blocked. Proof of completion means the process has exited, status was collected, post-run resources were checked, and no owned children remain.

## 5. Reviewing process creation and replacement: exec, source, background, and pipeline

A shell line can run in the current process, spawn a child process, or replace the shell outright. Reviews cannot just count statements in source.

### 5.1. `exec` replaces the current shell with the executable

```sh
#!/bin/sh
set -eu
config=$1
exec /usr/local/bin/report-worker --config "$config"
```

If `exec` succeeds, the shell's process image is replaced by `report-worker`. The PID normally stays the same and the supervisor observes the worker directly. **Note:** once `exec` succeeds, subsequent shell commands and the wrapper's `EXIT` trap **never get a chance to run**. Do not use this pattern if the shell has mandatory post-processing cleanup.

`exec` fits a simple container entrypoint well when the worker manages its own graceful shutdown and needs no shell-side cleanup.

### 5.2. Foreground worker and exit code forwarding

```sh
./report-worker --input "$input"
status=$?
printf 'worker exit=%s\n' "$status" >&2
exit "$status"
```

The shell launches the executable and waits for it; the wrapper stays alive to record status or run post-checks. If a signal reaches **only the shell PID** without reaching the worker, forwarding/cancellation is needed. Ctrl+C from a controlling terminal normally hits the foreground process group, whereas supervisors often signal a single PID.

### 5.3. Dot/source does not spawn an independent child

```sh
. ./library.sh
```

The POSIX dot command runs contents inside the **current shell**: modifying variables, traps, cwd, and potentially calling `exit` on the caller itself. In Bash, `source` is equivalent to dot. Reviewing shell libraries requires checking for overwritten caller traps or unowned background jobs.

### 5.4. Background execution does not guarantee job success

```sh
./generate-demo.sh &
child=$!

if wait "$child"; then
    printf 'worker succeeded\n'
else
    rc=$?
    printf 'worker failed, status=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Without `wait`, the wrapper can exit prematurely. Reading `$?` right after `&` typically yields only the status of **launching the asynchronous list**, not the child's final processing result.

### 5.5. A pipeline can contain multiple processes

```sh
producer "$input" | transformer | consumer
```

In POSIX sh, pipeline exit status is normally that of the last command; earlier stage failures can be masked. Bash provides `set -o pipefail` (not portable to every POSIX sh) and `PIPESTATUS` to inspect each stage **immediately after the pipeline**. Reviews must decide which stage failures fail the job and prevent publishing output on upstream errors.

### 5.6. A subshell is not a service supervisor

```sh
( cd "$workspace" && ./demo-worker )
```

Commands inside `(...)` run in a subshell environment; variable/cwd changes there do not propagate back to the parent normally. If the group spawns grandchildren, ownership and shutdown still require review.

## 6. Reviewing process initialization: inherited environment, I/O, and readiness

A child inherits environment (per export rules), cwd, file descriptors/handles, signal dispositions, and privileges. Scripts often fail in CI despite working in the author's terminal.

### 6.1. Pre-spawn checklist

| Attribute | Common mistake | Review action |
|---|---|---|
| Executable | PATH selects different binary | Verify version/path or use absolute executable |
| CWD | Wrong relative path | Fix cwd or pass explicit workdir |
| Environment | Depends on profile/aliases | Initialize config explicitly |
| Identity | Local admin differs from CI service user | Test under target identity |
| Stdin | Child blocks forever on prompt | Use EOF/redirect or non-interactive flag |
| Stdout/stderr | Parent never drains pipes | Drain both, bound logs |
| File descriptors | Child holds parent's pipes/locks | Close unneeded handles |
| Limits | Spawns unbounded processes | Enforce concurrency/resource/timeout policy |

### 6.2. Successful spawn does not mean service ready

```sh
./demo-server --port 8081 &
server_pid=$!
```

`$!` gives the shell's asynchronous job PID, **not proof** the server bound its port, loaded config, or can serve requests. Readiness needs a protocol: health endpoint, structured readiness file with clear semantics, or structured worker message, paired with a deadline. Avoid `sleep 2` and assuming readiness.

### 6.3. Avoid deadlocks when stdout/stderr pipes fill

If a parent spawns a child redirecting both stdout and stderr to pipes yet reads only stdout, the child can block once the stderr buffer fills. In .NET, Python, or PowerShell host APIs, use `communicate`, concurrent `ReadToEndAsync`, or redirect to bounded log files. Reviews must clarify who drains and closes each stream.

### 6.4. Children should not inherit unnecessary secrets or handles

If the parent holds tokens in its environment, children may inherit them per runtime rules. Workers that do not need tokens should receive an environment allowlist and minimal file descriptors. Never dump `env` or place credentials in argv/logs.

### 6.5. PowerShell process spawning

```powershell
$process = Start-Process -FilePath $workerExe `
    -ArgumentList @('--mode', 'demo') `
    -PassThru
$process.Id
```

`Start-Process` creates a process; `-PassThru` returns a process object. The worker may not be ready yet. For complex arguments, `Start-Process -ArgumentList` has its own quoting/serialization rules; never assume every array element arrives intact at the child. Test with an argv probe or .NET `ProcessStartInfo.ArgumentList` where supported.

### 6.6. Reviewing self-daemonizing programs

A program can fork and exit its parent while the daemon keeps running. The wrapper's `$!` PID then points to the exited intermediate process, not the live daemon. Prefer **foreground mode** under a supervisor or use a proper service manager tracking PID/readiness, rather than guessing PIDs by process name searches.

## 7. Unix signals: where signals go and how processes react

Signals are the OS mechanism for asynchronous event notifications. A process can catch, ignore, or take the default action depending on signal, mask, disposition, shell/job control, and runtime.

### 7.1. Signals to review

| Signal | Common event | Checkpoints |
|---|---|---|
| `SIGINT` | Ctrl+C from terminal to foreground process group | Do parent and child receive it? Clean exit? |
| `SIGTERM` | Supervisor/CI/container stop request | Graceful shutdown and bounded wait? |
| `SIGHUP` | Terminal/session hangup or app reload request | Matches launch context contract? |
| `SIGPIPE` | Writing to a pipe whose reader closed | No false success when output is truncated? |
| `SIGCHLD` | Child state changed | Reaping/`wait` collects exit status? |
| `SIGKILL` | Forced termination | Cannot be caught, ignored, or cleaned up in-process |
| `SIGSTOP` | Forced stop/pause | Cannot be caught, ignored, or self-resumed |

Signals do not map one-to-one onto Windows console events or Windows Job Objects. Never hardcode numeric signal values when portability is required.

### 7.2. Ctrl+C signals a process group in Unix terminals

When a user presses Ctrl+C under job control, the terminal typically sends `SIGINT` to the **foreground process group**. Multiple pipeline processes can receive the signal directly. Meanwhile:

```sh
# Use only against a demo child just spawned by the test:
kill -TERM "$child_pid"
```

sends TERM to **one PID**, not automatically to all descendants. Manual Ctrl+C testing therefore does not replace testing a supervisor sending SIGTERM to the wrapper's PID.

### 7.3. Sending a signal does not mean the process has exited

```sh
kill -TERM "$child_pid"
wait "$child_pid"
```

`kill` sends a request via the API; the child may clean up, delay, or ignore it. `wait` synchronizes with the shell-managed child and collects its status. If the child is unresponsive, an unbounded `wait` hangs shutdown; timeouts and escalation are needed at the appropriate layer.

### 7.4. Exit status conventions for signal termination

Many Unix shells report a signal-terminated command's status as a number above 128 (commonly `128 + signal_number`), so 130 often indicates INT and 143 indicates TERM. This is **not an immutable mapping across every OS/launcher**. Nor does a script calling `exit 130` by convention prove the kernel actually killed it with SIGINT.

### 7.5. SIGKILL is not graceful shutdown

`SIGKILL` cannot be caught, ignored, or blocked. The process gets no chance to run EXIT traps, `finally` blocks, or flush buffers on forced kill. Reserve it strictly for supervisor-controlled escalation after a grace period, paired with external recovery. Never let scripts send `kill -9` to arbitrary PIDs or unverified pidfiles.

### 7.6. SIGPIPE and early consumer closure

If `producer | head -n 1` causes `head` to exit after one line, `producer` can hit SIGPIPE or EPIPE write errors. That can be valid termination for a bounded pipeline, or data loss if the contract demanded full output. Reviews must distinguish the two instead of blindly converting every nonzero exit into success.

## 8. Traps in POSIX sh and Bash: shutdown paths and preserving status

`trap` runs a handler on signals or shell exit under specific conditions; it is not an absolute `finally` guarantee.

### 8.1. Basic EXIT trap to record status

```sh
#!/bin/sh
on_exit() {
    rc=$?
    printf 'script exiting with status=%s\n' "$rc" >&2
}
trap 'on_exit' 0

./demo-job
```

In POSIX shells, `trap ... 0` sets the action on shell exit; Bash also supports `EXIT`. `$?` at handler entry holds the status right before the handler ran, though commands inside the handler overwrite it. Capture it into `rc` immediately.

### 8.2. Preserving the main command's exit status

```sh
#!/bin/sh
set -u

clean_exit() {
    rc=$?
    trap - 0
    printf 'cleanup called; original status=%s\n' "$rc" >&2
    exit "$rc"
}
trap 'clean_exit' 0

./demo-job
```

This pattern avoids turning a failed job into success. When real cleanup deletes files, act strictly on **temporary files with clear ownership**; if cleanup itself fails, the contract must specify which final exit status wins.

### 8.3. Signal handlers need dedicated paths

```sh
#!/bin/sh
on_int() {
    trap - INT TERM
    printf 'cancelled by interrupt\n' >&2
    exit 130
}
on_term() {
    trap - INT TERM
    printf 'termination requested\n' >&2
    exit 143
}
trap 'on_int' INT
trap 'on_term' TERM
```

Values 130/143 are **illustrative conventions**, not proof of kernel signal death. This example only reacts inside the shell and **does not yet forward** to a running child; if the wrapper owns a child, add cancellation forwarding and `wait`.

### 8.4. Trap handlers do not execute instantaneously in all situations

While a shell waits on a foreground command, handler execution can be deferred until that wait/command completes; behavior depends on the shell and signal delivery. When the `wait` builtin is interrupted by a signal, the shell can return nonzero and run the trap while the child is still running. Real testing on the target shell/version is essential.

### 8.5. When do traps NOT run?

- Process receives SIGKILL or the kernel/host loses power.
- Runtime crashes or terminates in a way preventing handler execution.
- Shell is replaced by another executable via a successful `exec`.
- Signal was already ignored when the shell started and cannot be re-trapped per shell rules.
- Certain subshell/command-substitution contexts reset or alter trap dispositions.

Hence partial outputs must have a recovery strategy instead of relying on traps always running.

### 8.6. Avoid reentrant handlers or self-trapping

A handler can receive another TERM while cleaning up. Manage state or disable traps appropriately, avoid duplicate cleanup, and avoid heavy or unpredictable operations inside signal handlers where runtimes offer no guarantees. In Bash, shell trap callbacks are not raw POSIX async-signal handlers, yet reentrancy and lifecycle bugs still warrant review.

## 9. Bash wrapper pattern: owning one child and forwarding stop requests

The example below is an **educational pattern** for a script owning **one direct child**. The worker is assumed to support SIGTERM for shutdown. The script touches no unrelated processes and never uses PID files or `kill` by process name.

### 9.1. Contents of `run-owned-worker.sh`

```bash
#!/usr/bin/env bash
set -u

worker_pid=''

request_stop() {
    local code=$1
    trap - INT TERM
    if [[ -n $worker_pid ]]; then
        # Signal only the direct child PID just launched by this wrapper.
        kill -TERM "$worker_pid" 2>/dev/null || :
    fi
    exit "$code"
}

on_exit() {
    local rc=$?
    trap - EXIT INT TERM
    if [[ -n $worker_pid ]]; then
        kill -TERM "$worker_pid" 2>/dev/null || :
        wait "$worker_pid" 2>/dev/null || :
    fi
    exit "$rc"
}

trap 'request_stop 130' INT
trap 'request_stop 143' TERM
trap 'on_exit' EXIT

if [[ $# -ne 1 ]]; then
    printf 'Usage: %s WORKER_EXECUTABLE\n' "$0" >&2
    exit 64
fi

worker=$1
if [[ ! -f $worker || ! -x $worker ]]; then
    printf 'ERROR: worker path is not executable\n' >&2
    exit 69
fi

"$worker" &
worker_pid=$!

if wait "$worker_pid"; then
    worker_pid=''
    printf 'worker finished successfully\n'
    exit 0
else
    rc=$?
    worker_pid=''
    printf 'worker failed, status=%s\n' "$rc" >&2
    exit "$rc"
fi
```

**What this pattern accomplishes:** validates path before running the worker; records child PID directly; uses `wait` to collect status on both happy and failure paths; maps TERM/INT to stop requests; preserves original status in `EXIT` and attempts to join the child. Never signals arbitrary PIDs.

**Important limitations:** this is not a full production supervisor. A signal could arrive between spawn and assigning `worker_pid`, or right after `wait` before clearing the variable; the worker could spawn grandchildren that ignore parent-PID TERM; the child could ignore TERM causing `wait` to hang without a deadline; and PIDs can be reused under complex race conditions. For stronger guarantees, use proper supervisors/OS process handles, process groups, or cgroups/Job Objects.

### 9.2. Why not `kill -TERM -$$`?

A negative PID on Unix signals a **process group**, not "all children of PID". `$$` is the shell's PID, **not necessarily its PGID**; a group can include processes outside the job's scope. Never copy-paste `kill -TERM -- -$$` or `kill 0` as generic advice: it can kill your terminal, session, or sibling jobs.

### 9.3. Waiting after a stop request is not the only option

A wrapper can:

- Forward TERM and `wait` if the child has a contracted bounded graceful shutdown.
- Delegate timeouts/escalation to an external supervisor, avoiding racy hand-rolled shell timers.
- Use isolated process groups/cgroups/Windows Job Objects when jobs spawn multiple descendants.

Pick one strategy and test end-to-end; never layer multiple components independently firing SIGKILL without knowing who owns lifecycle.

### 9.4. When the child exits from SIGINT directly

When a user hits Ctrl+C in a foreground process group, both shell and child can receive INT. Wrappers should not assume terminal signals hit only the shell and always forward INT again. Forwarding TERM inside a handler is a cancellation policy example; it may cause the child to receive two different signals. Production designs should prevent duplicate or contradictory shutdown requests.

## 10. A small POSIX sh pattern: handling exit status and demo file cleanup

POSIX sh lacks Bash arrays, `[[...]]`, `local`, and portable `wait -n`. When a script runs only one foreground external worker, a simple wrapper is often more reliable than complex signal traps.

```sh
#!/bin/sh
set -u

: "${DEMO_OUTPUT:?set DEMO_OUTPUT to a dedicated test file path}"

on_exit() {
    rc=$?
    trap - 0
    # Delete only the partial file created by this test.
    if [ -f "$DEMO_OUTPUT.partial" ]; then
        rm -f "$DEMO_OUTPUT.partial" || :
    fi
    exit "$rc"
}
trap 'on_exit' 0

if ./demo-generator > "$DEMO_OUTPUT.partial"; then
    :
else
    rc=$?
    printf 'ERROR: generator failed: %s\n' "$rc" >&2
    exit "$rc"
fi

# Local single-writer example ONLY, NOT race-safe no-overwrite protection.
mv "$DEMO_OUTPUT.partial" "$DEMO_OUTPUT" || exit 73
trap - 0
exit 0
```

**Mandatory assumptions:** `DEMO_OUTPUT` is supplied by the learner/test runner inside a fresh learner-owned workspace, no other actor swaps the path, it is not a symlink, and writing is authorized. Never run with arbitrary untrusted filenames. `mv` can overwrite destination, so applications requiring true no-overwrite/atomic publication must use proper filesystem APIs, exclusive creation, or OS no-replace rename flags.

This pattern emphasizes **cleaning up only job-owned partial files**; never use `rm -rf` on `$HOME`, cwd, or unverified arguments. On SIGKILL, `trap 0` will not run; real systems need recovery logic to detect/clean stale `.partial` files on subsequent runs.

### 10.1. Why does `set -e` not replace error handling?

POSIX/Bash `set -e` (errexit) has syntax-dependent exceptions: commands inside `if`, `while`, pipelines, and compound lists may not trigger shell exit as beginners expect. When reviewing critical commands, require `if command; then ... else rc=$? ... fi` or explicit status checks.

### 10.2. Why avoid `trap 'exit 0' TERM`?

A script catching TERM and exiting 0 tricks CI/supervisors into thinking the job succeeded despite incomplete output. Cancellation should report a distinct status and diagnostics per contract. If policy intentionally treats normal stop as success (such as a service asked to shut down cleanly after serving), tie that strictly to **service lifecycle**, never batch reports.

## 11. Waiting for children and collecting results: wait, reaping, zombies, and async state

Lifecycle reviews must clarify who awaits each child. On Unix, when a child exits, the kernel retains minimal status until the parent reaps it via the `wait` API family; an exited yet unreaped child appears as a **zombie**. A zombie is not executing work and consumes no normal CPU like a live process, yet holds a PID/process-table entry until reaped.

### 11.1. `wait` is not "wait for any arbitrary PID"

```sh
demo-worker &
pid=$!
wait "$pid"
rc=$?
```

POSIX `wait` applies to asynchronous jobs/children tracked by the current shell; it does not await an unrelated external PID. Once status is reaped, calling `wait` again does not magically replay the exit code. Scripts needing bounded waits require a proper deadline/supervisor design.

### 11.2. Waiting for multiple children while keeping the first error

```sh
worker-a &
pid_a=$!
worker-b &
pid_b=$!

rc=0
if wait "$pid_a"; then
    :
else
    rc=$?
fi
if wait "$pid_b"; then
    :
else
    second_rc=$?
    if [ "$rc" -eq 0 ]; then rc=$second_rc; fi
fi
exit "$rc"
```

Avoid bare `wait` without arguments and assuming it surfaces individual child statuses: bare `wait` waits for all tracked asynchronous jobs yet collapses results into a single return status. To report per-worker errors, record each PID/handle and join them individually.

### 11.3. Bash `wait -n` and `wait -p` are version-dependent

Modern Bash provides `wait -n` to wait for any job to finish and `wait -p VARNAME` to identify which job finished in supporting versions. POSIX sh and older Bash differ in semantics and options. If a script promises POSIX portability, never treat those extensions as portable.

### 11.4. Signals hitting the parent during `wait`

`wait` can be interrupted by a signal and return nonzero while the child **has not exited**. When catching TERM/INT, the script must forward/await cleanup explicitly rather than treating any nonzero return from `wait` as the child's final exit code. Test this exact race.

### 11.5. Zombies are not fixed by sending `kill`

A zombie is an **already terminated** process. Sending SIGKILL to a zombie does not solve the parent failing to reap its exit status. Fix the parent's `wait`/reaping logic, or use an init/supervisor when parent ownership changes.

### 11.6. When a parent dies before its child

On Unix, living children are reparented to init or an appropriate subreaper. Never assume children automatically stop when the parent exits. In containers, missing init/reaper and signal forwarding can accumulate zombies or break shutdown; use `exec`, an init wrapper, or a properly configured supervisor.

## 12. Process groups, descendant trees, and the limits of "kill parent"

When a job spawns grandchildren, terminating a direct child does not necessarily terminate the whole tree. A script may invoke a shell wrapper that spawns a worker and exits, leaving the worker holding files or ports.

### 12.1. One PID does not represent a process tree

```text
CI runner
└─ shell wrapper (PID A)
   ├─ worker (PID B)
   │  └─ helper (PID C)
   └─ logger (PID D)
```

Sending TERM to A targets only process A. There is no kernel guarantee B, C, and D receive that signal. Some supervisors signal a process group, cgroup, or container to clean up all descendants; that is **supervisor behavior**, not a property of a standalone `kill PID` call.

### 12.2. Process groups must be created and owned before signaling

If a system intends to stop an entire process group, it must create a **dedicated group for the job**, reliably record the PGID, ensure no unrelated processes belong to it, and use proper signal APIs. Never drop `kill 0` or `kill -TERM -- -$$` into shared examples: they can affect foreground shells, terminals, or unrelated jobs.

### 12.3. Subreapers and init inside containers

A container runs PID 1 inside its PID namespace; if a shell wrapper serves as PID 1 without forwarding signals or reaping orphaned children, shutdown breaks. Linux PID 1 also has special default signal-handling rules compared to regular processes. Common solutions are:

- `exec` directly into the real executable when no wrapper cleanup is needed.
- Use a lightweight init process or supervisor providing signal forwarding and reaping.
- Avoid self-daemonizing services inside containers when the supervisor tracks lifecycle.

In Kubernetes, the kubelet/runtime sends TERM to the container's main process and force-kills after the termination grace period. Hooks and signal handling must be tested against the actual entrypoint and image, rather than assuming a laptop Bash trap behaves identically.

### 12.4. Use platform-appropriate tree cleanup, not name-matching scans

Never use `pkill -f report-worker` as a default cleanup strategy: patterns can match unrelated processes. Windows provides Job Objects, process handles, and tree-termination APIs; Linux provides cgroups, process groups, and supervisor APIs. Choose scope-owned mechanisms instead of command-line string matching.

### 12.5. A living process is not necessarily making progress

A child can be stopped, blocked on I/O, waiting on a lock, or deadlocked. Tests checking only PID existence are insufficient. Add heartbeats, progress metrics, or output readiness/postconditions where progress guarantees are needed.

## 13. Timeouts and escalation: who owns the clock and stop limits?

Timeout is a **policy**, not merely wrapping a command with a word called timeout. Define:

1. **Startup timeout:** how long to wait for the child to become ready?
2. **Execution timeout:** what is the overall job deadline?
3. **Graceful shutdown period:** how much time after TERM/cancel is allowed?
4. **Forced termination:** who is allowed to escalate, and is there tree/Job Object/cgroup killing?
5. **Post-timeout recovery:** how are partial outputs, locks, and descendants handled?

### 13.1. Example phased policy

```text
Start -> wait readiness (bounded)
Run   -> operation deadline
TERM  -> stop accepting new work
Grace -> flush/checkpoint + release resources
Join  -> process exited? collect status
Force -> supervisor policy if grace exceeded
Audit -> mark canceled/timeout, no false success
```

This is a **conceptual lifecycle**. Real timeout numbers must fit the workload, SLO, and runtime; never pick a single "universal" number for every task.

### 13.2. GNU `timeout` is not POSIX portable

```sh
# Use only with demo jobs and verified GNU coreutils timeout:
timeout --signal=TERM --kill-after=2s 10s ./demo-worker
```

GNU `timeout` has specific exit codes and flags, such as 124 on timeout in many cases; `--preserve-status` alters status reporting. It is not installed by default on all macOS/BSD/BusyBox systems. When used, review tool version, signal policy, process-group behavior, and exit status—especially if the child spawns descendants.

### 13.3. Why shell `sleep 5; kill PID` is not a reliable timer

A separate timer process has races: the worker might exit and its PID get reused, the timer might outlive job completion, or it might kill only the parent while grandchildren survive. Hand-rolled watchdogs must manage exact PIDs/handles, timer cancellation, and completion synchronization. Prefer runner/supervisor/process-library timeout APIs.

### 13.4. Deadlines and cancellations can race with completion

When a job finishes right as a timeout fires, an arbitration rule is needed. Never let two handlers delete and publish output simultaneously. Use an explicit single-owner state transition: `running -> finishing -> completed` or `running -> canceling -> canceled`, checking whether output was already committed.

### 13.5. Cleanup cannot be guaranteed after forced kill

A hard timeout can terminate a process mid-write. Write reports to temporary staging files, validate, and publish via an OS-appropriate atomic/consistent operation. On rerun, recognize `.partial` files via ownership/TTL rather than relying solely on signal handlers to avoid corrupt output.

## 14. Exit status, pipelines, and post-interrupt status reporting

A script easily prints `"done"` yet returns the wrong status. Reviews must trace **status from the root process back to the caller**, covering wrappers, pipelines, background jobs, traps, and loggers.

### 14.1. Outcome scenarios to distinguish

| Scenario | Application state | What the caller needs to know |
|---|---|---|
| Worker completes, valid output | Success | `exit 0` |
| Worker returns nonzero | Failure | Preserve code or map intentionally |
| Input/permission error | Validation failure | Nonzero + diagnostic |
| Ctrl+C | Interrupted | Nonzero per contract |
| TERM from supervisor | Canceled/shutdown | Dedicated code or status |
| Timeout | Timed out | Never report false success |
| Producer fails, consumer passes | Upstream failure | Block output if required |
| Output file written yet invalid schema | Invalid | Do not publish artifact |

### 14.2. Capture status as early as possible

```sh
./worker "$input"
rc=$?
printf 'worker-status=%s\n' "$rc" >&2
exit "$rc"
```

`$?` reflects the most recently completed command/pipeline; any `printf` before saving it overwrites status. Under `set -e`, a nonzero command exits before `rc=$?`; use `if ./worker; then ... else rc=$? ... fi` instead.

### 14.3. Bash pipeline status and `PIPESTATUS`

```bash
set +e
producer | transformer | consumer
statuses=("${PIPESTATUS[@]}")
printf 'stages: %s\n' "${statuses[*]}"
```

`PIPESTATUS` captures exit codes of commands in the immediately preceding pipeline. **Capture it right away**, since even a single simple command updates this array. `pipefail` makes the pipeline exit nonzero if any stage fails per Bash rules, yet you may still need to know which stage failed.

### 14.4. `tee` succeeding does not prove producer succeeded

```sh
# Anti-pattern if producer status matters:
./worker "$input" | tee report.log
echo "pipeline done"
```

POSIX sh normally takes the last stage's status. If `tee` returns 0 while `worker` crashes, CI stays green. Redirect output to a temp file and collect `worker`'s code separately, or use Bash `pipefail` on supported runtimes, plus report schema checks.

### 14.5. Do not let an EXIT trap accidentally alter the exit code

```sh
cleanup() {
    rc=$?
    printf 'cleanup after status=%s\n' "$rc" >&2
    exit "$rc"
}
trap 'cleanup' 0
```

If cleanup fails (e.g. releasing a lock fails), the contract must state which status wins: original job failure or cleanup failure. Never silently reset status to 0, and never let a failing `rm` hide the root cause.

### 14.6. Report success only after post-checks

```text
worker exit 0
      |
validate artifact schema/checksum
      |
check owned child processes exited
      |
publish output
      |
report success
```

Exit 0 is insufficient if the report was truncated or missing data. For remote side effects, verify target-side state too.

## 15. Temporary files, locks, output, and post-interrupt cleanup

Lifecycle review does not end at PIDs. Processes also hold file descriptors, locks, sockets, temporary outputs, network requests, and unconfirmed work.

### 15.1. Clean up only job-owned resources

| Resource | What to check on interrupt | What to avoid |
|---|---|---|
| Partial file | Identifiable and recoverable? | Overwriting completed output |
| Temp file | Inside a dedicated root? | Recursive deletion of arbitrary paths |
| Lock | Kernel lock or logical lock file? | Deleting another process's lock |
| Network request | Cancellation or idempotency key? | Blindly retrying side effects |
| Child PID | Owned handle/PID? | Broad `pkill -f` by name |
| Open pipe | Reader/writer closed? | Leaving downstream blocked on EOF |
| Log | Flushed and bounded? | Dumping secrets or arbitrary argv |
| Artifact | Atomic/consistent publish? | Publishing half-written files |

### 15.2. Do not blindly delete lock files to "unlock"

A `.lock` file might hold only a path/PID, unlike a kernel lock. Deleting a file while another process holds an inode lock allows double writers: a new process creates a second lock file under the same name. Use OS-appropriate locking APIs/utilities with clear ownership and recovery policies. When using Linux/BSD `flock`, check versions, options, and descriptor lifetimes.

### 15.3. Allocate fresh temp paths rather than guessing

```sh
umask 077
temp=$(mktemp "${TMPDIR:-/tmp}/job-output.XXXXXX") || exit 73
```

`mktemp` is handy in Unix labs, though option/template support varies. Never use fixed names like `/tmp/report.tmp`, timestamps, or PIDs instead of atomic exclusive creation. Untrusted parent directories require stronger filesystem API protections.

### 15.4. Never clean up the entire cwd

A trap running `rm -rf "$PWD"` or `rm -rf "$tmpdir"` on an untrusted variable has a huge blast radius. Prefer a manifest of job-created files, verify root/owner, never touch other jobs' artifacts, and never follow directory symlinks outside policy.

### 15.5. Never publish incomplete output upon cancellation

An unflushed report can look valid at the top while missing trailing records. Track explicit output states: `.partial` → validate → committed. If interrupted before commit, the next run identifies `.partial` via TTL/ownership instead of treating it as final output.

### 15.6. Cleanup must be idempotent and recoverable

Cleanup can run twice (handler and finalizer) or zero times (SIGKILL). Therefore:

1. Re-running cleanup must not harm unrelated data.
2. Each step has clear preconditions.
3. Never rely on PIDs that might be reused.
4. Provide post-crash/forced-shutdown recovery.
5. Never hang shutdown forever just because cleanup errors out.

### 15.7. Cleanup order matters

If a child is still writing to a temp file, deleting it before the child stops creates messy states. Typical order: request stop → confirm child exited → close/drain streams → release locks → handle partial artifacts → report. Exact order depends on business rules, yet must appear in contracts and tests.

## 16. PowerShell: process invocation, exit codes, cancellation, and finally

PowerShell is both a shell and a .NET object runtime. Process management across direct native calls, `Start-Process`, .NET `Process`, and PowerShell jobs does not behave identically to POSIX `&`/`wait`.

### 16.1. Direct native executables and `$LASTEXITCODE`

```powershell
& $workerExe --input $inputPath
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Worker failed with exit code $code"
}
```

`$LASTEXITCODE` stores the latest native executable's exit code when updated properly, not a universal status for all cmdlets. `$?` indicates pipeline/command success in PowerShell with different semantics. Never read `$LASTEXITCODE` after `Get-Content` to infer whether the cmdlet succeeded.

### 16.2. `Start-Process`, `-PassThru`, and `-Wait`

```powershell
$proc = Start-Process -FilePath $workerExe `
    -ArgumentList '--mode demo' `
    -PassThru -Wait

if ($proc.ExitCode -ne 0) {
    throw "Native worker failed: $($proc.ExitCode)"
}
```

`-Wait` waits for `Start-Process` completion per cmdlet/platform rules; `-PassThru` returns a `System.Diagnostics.Process` object for querying `ExitCode`. **Do not** treat this as automatic process-tree cancellation across all versions/OSes. If the worker spawns children, check how the cmdlet/runtime handles descendants and shutdown ownership.

For native arguments with embedded quotes or empty strings, `Start-Process -ArgumentList` is not a flawless serialization mechanism on every target. Verify with an argv probe and consider .NET `ProcessStartInfo.ArgumentList` on modern runtimes.

### 16.3. `try/finally` cleans up resources while control flow runs

```powershell
$stream = [System.IO.File]::OpenRead($demoInput)
try {
    # Read and process demo file per contract.
    $count = $stream.Length
    Write-Output "bytes=$count"
}
finally {
    $stream.Dispose()
}
```

`finally` runs when leaving the block via normal execution, exceptions, or cooperative cancellation **while the runtime can still execute handlers**. It is not guaranteed on forced process kill, power loss, or abrupt host termination. Real output files still need crash recovery.

### 16.4. PowerShell jobs are not identical to native child processes

```powershell
$job = Start-Job -ScriptBlock { 'demo complete' }
try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job
    Write-Output $result
}
finally {
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

This uses the **PowerShell job model**, not a generic process-tree manager. `Wait-Job` checks job status per PowerShell, and `Receive-Job` collects output/errors via job APIs. `Remove-Job` removes the job record yet is not a safe way to terminate **arbitrary native grandchildren**. When a job fails, inspect `$job.State` and `$job.ChildJobs`/error streams rather than checking only whether `Receive-Job` returned text.

### 16.5. `Stop-Process` is not a universal graceful request

`Stop-Process` requests process termination via the corresponding .NET/OS API; it is not equivalent to sending SIGTERM to a POSIX process across all platforms, and **does not guarantee** the child's `finally` runs. Never run `Stop-Process -Name ...` in cleanup, as it can hit other users' or jobs' processes.

### 16.6. Closing a window differs from killing

On Windows, `Process.CloseMainWindow()` sends a close request to GUI apps owning a main window and message loop; console apps and headless services may lack a main window. `Process.Kill()` is forced termination, giving the app no graceful cleanup guarantee. Pick the API matching the process type and contract rather than calling both and reporting success regardless.

### 16.7. Ctrl+C in PowerShell

Ctrl+C in a terminal/console involves interaction among the terminal host, PowerShell pipeline, and native children. It does not map simply onto POSIX `SIGINT` on Windows. A PowerShell script may encounter pipeline stop/exceptions or host cancellation; `finally` handles normal cleanup, yet **testing under the exact host** (Windows Terminal, non-interactive CI, Scheduled Task, SSH) is required because forced termination bypasses cleanup.

## 17. .NET ProcessStartInfo: dedicated review of spawn, pipes, timeout, and dispose

A launcher written in PowerShell/.NET can manage children directly via process objects, bypassing some shell quoting layers while still needing control over native argv, output streams, and process trees.

### 17.1. Launcher skeleton for a small probe

```powershell
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $probeExe
$psi.UseShellExecute = $false
$psi.RedirectStandardInput = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.ArgumentList.Add('--mode')
$psi.ArgumentList.Add('demo')

$p = [System.Diagnostics.Process]::new()
$p.StartInfo = $psi
try {
    if (-not $p.Start()) { throw 'Could not start probe' }
    $p.StandardInput.Close()   # send EOF to non-interactive probe
    $stdoutTask = $p.StandardOutput.ReadToEndAsync()
    $stderrTask = $p.StandardError.ReadToEndAsync()

    if (-not $p.WaitForExit(5000)) {
        # Applies strictly to the demo probe just spawned/owned by the test.
        if (-not $p.HasExited) {
            try { $p.Kill() }
            catch [System.InvalidOperationException] { }
        }
        if (-not $p.WaitForExit(2000)) {
            throw 'Probe timeout; child did not exit'
        }
        throw 'Demo probe timed out'
    }
    $out = $stdoutTask.GetAwaiter().GetResult()
    $err = $stderrTask.GetAwaiter().GetResult()
    if ($p.ExitCode -ne 0) { throw "Probe failed: $($p.ExitCode)" }
}
finally {
    $p.Dispose()
}
```

**Intentional limitations:** this is strictly a skeleton for a **test-owned demo probe**. Upon timeout, it attempts forced termination of the **direct child** and waits briefly; this is not graceful shutdown and does not guarantee stopping grandchildren. Production code requires cancellation/force escalation, process-tree ownership, and full race/exception handling. Additionally, `ReadToEndAsync` can buffer huge outputs in memory or hang waiting on descendants keeping pipes open; production needs bounded streaming/logging and drain deadlines.

`ArgumentList` is a modern .NET API; older Windows PowerShell 5.1/.NET Framework may lack this property. If Windows PowerShell 5.1 must be supported, use a compatible launch strategy and test native quoting separately instead of copying modern .NET samples blindly.

### 17.2. Disposing a Process does not mean the process exited

`Process.Dispose()` releases **parent-side object/handle resources**, not a promise the worker was killed or reaped as intended. Reviews must verify `HasExited`/`ExitCode`, handle `WaitForExit` errors, and enforce dedicated cleanup/timeouts.

### 17.3. Pipe reads must be bounded

Reading stdout and stderr concurrently avoids pipe deadlock yet still risks unbounded RAM growth if a child prints endlessly. Combine bounded buffers, rotating/quota-limited log files, or streaming parsers. For sensitive data, log status only without dumping raw inputs or argv.

### 17.4. Race between timeout and child exiting

`WaitForExit(5000)` can return false right as the child exits; calling `Kill()` immediately afterward may fail because the process already exited. Check `HasExited`, catch the race cleanly, and rely on owned handles/objects rather than re-acquiring PIDs to kill.

### 17.5. Forced tree termination still has limits

Modern .NET offers `Process.Kill(entireProcessTree: true)` on supported platforms, though it is not available in every version/runtime and does not replace authorization or cleanup. Descendants can detach or exit before traversal. For strict containment on Windows, use **Job Objects**; on Linux, use cgroups/process groups/supervisors with explicit scope.

## 18. Windows CMD, console control events, and Job Objects

Windows does not deliver POSIX signals to native Windows processes like Unix. CMD batch scripts, PowerShell, Win32 console applications, and Windows services each follow distinct stop protocols.

### 18.1. CMD batch: `CALL`, `START`, and `EXIT /B`

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

call worker-demo.cmd
set "WORKER_RC=%ERRORLEVEL%"

if not "%WORKER_RC%"=="0" (
    1>&2 echo Worker failed
    endlocal & exit /b 1
)

echo Worker completed
endlocal & exit /b 0
```

`call` runs another batch script and returns control to the caller. Invoking another batch directly without `call` transfers control without returning as expected. `exit /b` exits the batch script/subroutine with a status code; `exit` without `/b` can close the entire CMD process.

### 18.2. CMD `start` typically detaches lifecycle

```bat
@echo off
rem Illustrative command; real command must be reviewed.
start "" /wait worker-demo.exe
echo Returned from /wait
```

`start` has quirky quoting rules: the first quoted argument can be interpreted as the **window title**, so `""` passes an empty title. `/wait` waits for the launched process per CMD and executable semantics, without automatically managing all descendants. Omitting `/wait` lets the batch script finish ahead of the worker.

### 18.3. `%ERRORLEVEL%` inside blocks has parse-time traps

In CMD, `%VAR%` inside parenthesized blocks normally expands at block parse time, not after each statement. Inspect `%ERRORLEVEL%` after `call` outside the block or use `if errorlevel N` properly. Delayed expansion `!VAR!` can alter data containing exclamation marks, so do not enable it carelessly for data parsers.

### 18.4. Ctrl+C and Ctrl+Break on Windows

Windows consoles support `CTRL_C_EVENT` and `CTRL_BREAK_EVENT` with attached console/process-group rules and console-app handlers. Never treat them as equivalent to `SIGINT`/`SIGTERM` for arbitrary Windows services. Ctrl+C in a batch script can also trigger an interactive termination confirmation prompt depending on console/host; automation must not depend on that prompt.

### 18.5. `Stop-Process`, `taskkill`, and PID scope

`taskkill /PID ...` or `Stop-Process -Id ...` can terminate a process without guaranteeing graceful application cleanup. `taskkill /T` requests child-tree termination per tool rules; it is no substitute for Job Object ownership and does not catch all detached descendants. Avoid `taskkill /F /IM name.exe` on shared machines because it matches unrelated processes.

### 18.6. What do Windows Job Objects do?

Job Objects are kernel objects managing groups of processes with termination policies, resource limits, and accounting. A system needing guaranteed tree termination creates a Job Object and assigns processes via Win32 APIs. No pure portable CMD batch snippet guarantees equivalent behavior across all Windows versions.

### 18.7. Windows Services and Scheduled Tasks

A Windows Service receives control requests from the Service Control Manager; `Stop-Service` sends a service control command requiring service support/configuration, not a generic kill. Scheduled Tasks run in a different logon/session and privilege context than the script author's terminal; `schtasks /end` tells the scheduler to stop the task per scheduler policy, affecting the process tree differently. For each environment, review the **official stop mechanism**, bounded wait, and recovery.

## 19. CI, SSH, systemd, and containers: who actually sends signals?

A script does not dictate its full lifecycle when running under an orchestrator. Parents and supervisors own deadlines, signals, restart policies, log streams, and cleanup scope.

### 19.1. CI job cancellation

When a user cancels a CI run, the runner may send a stop request, signal/control event, wait for a grace period, and force-terminate. Exact sequencing varies by CI provider, OS, and runner version. Tests must verify:

1. Does the script receive the cancellation request?
2. Do child processes exit per contract?
3. Is the final outcome marked canceled/failed instead of passed?
4. Are partial artifacts/logs handled properly?
5. Are zero job-owned processes left behind on the runner?

Never assume every CI tool sends TERM to the same PID or shares the same grace period.

### 19.2. systemd: policies may live in the unit, not the shell

On Linux, systemd manages service lifecycles with directives such as `Type=`, `ExecStart=`, `ExecStop=`, `KillMode=`, `TimeoutStopSec=`, and restart policies. If a shell wrapper runs under a service manager, review both the **unit policy** and the **entrypoint**: foreground vs daemonize, PID tracking, readiness type, and child-cleanup ownership.

Never run `systemctl stop` on a real service as a test without authorization and scope; use an isolated demo unit or test configuration.

### 19.3. Container PID 1 and stop signals

Container runtimes normally send a stop signal to the main process, wait for a grace period, and force-kill. Docker images can declare `STOPSIGNAL`; Kubernetes configures termination grace periods and lifecycle hooks. When using a shell entrypoint:

```dockerfile
# Exec form preserves argument boundaries and avoids an unnecessary shell layer:
ENTRYPOINT ["/app/worker", "--mode", "serve"]
```

This Dockerfile snippet is **illustrative**, assuming `/app/worker` exists in the image. Shell-form `ENTRYPOINT /app/worker ...` can insert an intermediate shell whose signal forwarding and exit status need review. Never assume `docker stop` equals terminal Ctrl+C.

### 19.4. Readiness, liveness, and shutdown do not replace one another

- **Readiness:** can the worker accept new work?
- **Liveness:** is the worker alive or hung and needing restart?
- **Shutdown:** has the worker stopped accepting new work, is it draining, or has it exited?

A process with a PID that is not yet ready must not receive traffic. A worker that is no longer ready for new requests yet still draining active work may be behaving properly during shutdown.

### 19.5. SSH and terminal hangup

When running remote commands via SSH, closing the terminal/connection can trigger HUP, closed stdin, or broken pipes depending on SSH server, PTY allocation, and launch method. `nohup` and `disown` are not universal production supervision mechanisms. If a job must survive SSH disconnect, hand it off to a job queue, systemd, Scheduled Task, or orchestrator with explicit ownership.

### 19.6. PowerShell remoting has its own session lifecycle

`Invoke-Command` inside a remote session differs from desktop `Start-Process`. When a PSSession closes, job/process lifetimes depend on the remoting host and launch mode. Test disconnect/cancellation using the exact remoting mechanism rather than assuming local PowerShell lifecycle behavior.

### 19.7. Resource pressure and OOM termination

Systems can terminate jobs due to memory limits/OOM, CPU quotas, or disk exhaustion; signals, exit codes, and cleanup depend on kernel/container/orchestrator behavior. During forced OOM kills, scripts get no chance to trap. Outputs must support detecting incomplete/partial state on restart.

## 20. Code review workflow by lifecycle

Instead of reading strictly top to bottom, review along **state and resource paths**. An effective approach:

1. Read the entrypoint and environment initialization.
2. Locate every spawn, job, background launch, and pipeline.
3. Diagram parent-child relationships, pipes, and readiness conditions.
4. Locate trap, cancellation, and timeout handlers.
5. Locate every `wait`, join, `Stop-Process`, and `kill` call.
6. Trace cleanup paths across success, failure, interrupt, and timeout.
7. Trace how exit status and output artifacts reach the caller.
8. Require tests in the actual deployment environment.

### 20.1. Indicators to inspect in POSIX/Bash scripts

| Code indicator | Question to ask |
|---|---|
| `command &` | Is the PID saved and `wait`ed? |
| `wait` with no arguments | Are individual child statuses needed? |
| `kill "$pid"` | Who supplied the PID, and is it still owned? |
| `pkill -f` | Could it match unrelated processes? |
| `trap ... EXIT` | Does cleanup preserve status? Are other signals handled? |
| `exec ...` | Does the shell still need post-command cleanup? |
| Pipeline feeding `tee` | Is producer failure masked? |
| `sleep N` waiting for readiness | Is there a real readiness protocol and deadline? |
| `set -e` | Are contextual errexit exceptions accounted for? |
| `kill -9` | Are grace period, ownership, and recovery present? |
| `rm -rf "$var"` | Is the path provisioned/validated? Could it be empty? |
| `nohup` or `disown` | What tracks the process after the shell exits? |

### 20.2. Indicators in PowerShell

| Indicator | Review question |
|---|---|
| `Start-Process` | Are `-PassThru`/`-Wait` and exit codes checked? |
| `& $exe ...` | Is `$LASTEXITCODE` captured immediately? |
| `Start-Job` | Are Wait/Receive/Remove lifecycles handled cleanly? |
| `Stop-Process -Name` | Risk of stopping unrelated processes? |
| `try/finally` | Is there recovery if the process is force-killed? |
| `Process.Kill()` | Are grace periods/timeouts and tree ownership handled? |
| `WaitForExit()` | Are timeouts and concurrent stream draining in place? |
| `ArgumentList` | Supported on target runtime? Native quoting tested? |
| `Get-Process` | Is liveness confused with readiness? |

### 20.3. Review questions for CMD batch scripts

Inspect `call`, `start`, `/wait`, `exit /b`, `%ERRORLEVEL%`, parenthesized blocks, and delayed expansion. Especially when batch wraps a native process, demand evidence that exit status is preserved and cancellation propagates across `CMD -> child` per contract.

### 20.4. Classifying findings by severity

| Category | Example | Suggested priority |
|---|---|---|
| Critical scope | Killing out-of-scope processes via unverified PID/name | Release blocker |
| Lifecycle correctness | Parent exits 0 while child still runs | Release blocker if job completion is required |
| Data integrity | Publishing partial output after cancellation | Release blocker |
| Reliability | Unbounded timeout, CI hangs | High |
| Observability | Failing to distinguish timed out/canceled/failed | Medium to high |
| Documentation | Missing grace period or limits | Medium |

Actual severity depends on impact and product policy. Never downgrade severity merely because a bug does not occur on the happy path.

## 21. Designing safe interrupt tests in an isolated workspace

Lifecycle testing must **actually send signals/cancellations** to a test-owned demo process, never to system processes or real data. Give each test a fresh temporary workspace, unique ID, and runner-enforced timeout.

### 21.1. Observable states

Instead of guessing process behavior from console output, a demo worker can append permitted events to a trace file strictly inside the test workspace:

```text
STARTED
READY
TERM_REQUESTED
CLEANUP_STARTED
CLEANUP_DONE
EXIT 143
```

This trace holds synthetic text with no real PIDs or secrets to expose. Real tests can add timestamps/protocol sequences, yet **never treat a log alone as proof the process exited**; the parent must still `wait`/read process `ExitCode`.

### 21.2. Positive and negative cases must stay independent

A test suite should run each case on a fresh worker:

- **SUCCESS:** worker finishes normally, exit 0, complete output.
- **ERROR:** worker returns nonzero, wrapper never turns it into 0.
- **INTERRUPT:** send INT matching launch mode, cleanup per contract.
- **TERM:** supervisor sends TERM to main process; child stops and is awaited.
- **TIMEOUT:** worker intentionally blocks; watchdog enforces limit and marks timeout.
- **FORCED:** kill escalation in isolated sandbox; recovery detects partial state.

Never reuse PIDs/files/jobs across tests; never signal "similarly named" processes via system-wide searches.

### 21.3. Event and postcondition matrix

| ID | Test event | Expectation |
|---|---|---|
| LIFE-01 | Worker exits 0 | Wrapper exits 0 + valid artifact |
| LIFE-02 | Worker exits 7 | Wrapper exits nonzero per policy |
| LIFE-03 | Child fails in pipeline | No false-success output published |
| LIFE-04 | Ctrl+C foreground group | Parent/child stop per contract |
| LIFE-05 | TERM sent only to wrapper PID | Forwarded to owned child or supervisor stops group |
| LIFE-06 | TERM to worker PID | Wrapper collects status and exits properly |
| LIFE-07 | INT during `wait` | Child is not abandoned |
| LIFE-08 | Worker ignores TERM | Bounded timeout/escalation |
| LIFE-09 | Forced kill | No false success; recovery can run |
| LIFE-10 | stdout consumer closes | No deadlock, clear status |
| LIFE-11 | stderr fills | Parent drains or process times out properly |
| LIFE-12 | stdin closed/EOF | Never blocks indefinitely on prompt |
| LIFE-13 | Two concurrent workers | Each child awaited/cleaned up independently |
| LIFE-14 | Signal between spawn and PID store | Race handled or limitation documented |
| LIFE-15 | Cleanup fails | Preserves root cause/status per contract |
| LIFE-16 | Partial output before cancel | Never published as completed |
| LIFE-17 | CI runner cancel | Zero owned processes left running |
| LIFE-18 | Container stop | PID 1/entrypoint reacts properly |
| LIFE-19 | SSH disconnect | Job session lifecycle matches expectation |
| LIFE-20 | Windows service/task stop | Native control/exit semantics hold |

Cases like CI cancel, container stop, or Windows services require an **isolated runner/test service**, never production systems. Where testing is unavailable, mark `NOT_TESTED` with owner and risk instead of substituting PASS.

### 21.4. Timeout tests need an external watchdog

If a test checks timeout using a timer running inside the very process that hung, it may never fire on a deadlock. Place an **outer timeout** in the harness/CI with a strategy to terminate the test's process group/job object. An unbounded `wait` in a test is a bug in the test framework.

### 21.5. Distinguish "signal lost" from "not graceful"

If TERM was sent yet the child stays alive, the wrapper might not be forwarding, the child might be blocked, the signal might be ignored, or the test targeted the wrong PID. Collect event traces and process topology before concluding. Never escalate straight to SIGKILL before knowing which target received the signal.

## 22. Bash harness example: sending TERM to a test-owned worker fixture

This example targets an **isolated Bash/Unix test environment** and runs only a harness-created worker, touching no system PIDs. It asserts signal handler execution, exit code, and trace—not just terminal output.

### 22.1. Fixture `fixture-worker.sh`

```bash
#!/usr/bin/env bash
set -u

if [[ $# -ne 2 ]]; then
    printf 'Usage: %s TRACE READY_MARKER\n' "$0" >&2
    exit 64
fi

trace=$1
ready=$2

on_term() {
    trap - TERM
    printf 'TERM_RECEIVED\n' >> "$trace"
    exit 143
}
trap 'on_term' TERM

printf 'STARTED\n' > "$trace"
printf 'READY\n' >> "$trace"
: > "$ready"

# Demo worker reads no real data and makes no network calls.
while :; do
    sleep 1
done
```

The signal handler returns status 143 by **fixture contract**, not kernel mandate. When Bash is waiting on `sleep`, the handler runs once the sleep resolves. This demo task creates no long-lived grandchildren or external state.

### 22.2. Harness `test-term.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${TEST_ROOT:?set TEST_ROOT to a private test workspace}"

if [[ ! -d "$TEST_ROOT" ]]; then
    printf 'ERROR: TEST_ROOT must already exist\n' >&2
    exit 73
fi

case_root=$(mktemp -d "$TEST_ROOT/term-case.XXXXXX")
trace="$case_root/trace.txt"
ready="$case_root/ready"

bash ./fixture-worker.sh "$trace" "$ready" &
pid=$!

for ((n=0; n<30; n++)); do
    if [[ -e "$ready" ]]; then break; fi
    sleep 0.1
done

if [[ ! -e "$ready" ]]; then
    printf 'FAIL: worker not ready\n' >&2
    # Escalation/cleanup managed by authorized test watchdog.
    exit 1
fi

kill -TERM "$pid"
rc=0
wait "$pid" || rc=$?

if [[ $rc -ne 143 ]]; then
    printf 'FAIL: expected 143, got %s\n' "$rc" >&2
    exit 1
fi
if ! grep -Fqx 'TERM_RECEIVED' "$trace"; then
    printf 'FAIL: missing termination trace\n' >&2
    exit 1
fi
printf 'PASS: termination observed and worker reaped\n'
```

**Execution prerequisites:** `TEST_ROOT` is a fresh private runner workspace, `fixture-worker.sh` has been reviewed, and `mktemp` plus fractional `sleep` are supported. This test risks hanging at `wait` if the fixture is altered or ignores TERM; **an outer timeout is mandatory** alongside runner-provisioned cleanup—never run blindly on a shared machine.

The sample leaves the case directory behind to inspect the trace; cleanup is owned by the runner/test manifest. If readiness fails, the harness fails immediately rather than signaling an unverified PID. In a production harness, readiness deadlines, child handles, and timeout escalation must cover all error paths before `wait`.

### 22.3. The same test can break under a different launch mode

If the worker launches via SSH, container entrypoint, or `setsid`, PIDs/groups and signal delivery change. Place this test in the `Bash + direct child + Unix` matrix cell; never treat it as proof for Kubernetes TERM, Windows Ctrl+C, or detached daemons.

### 22.4. Do not use SIGKILL to "test cleanup"

In a forced-kill test, expect **no trap event**, followed by the outer runner verifying partial-artifact/recovery handling. Requiring `CLEANUP_DONE` after SIGKILL asks for something the OS cannot guarantee.

## 23. Testing PowerShell cancellation without relying on terminal Ctrl+C

To verify a PowerShell script's cleanup logic per application contract, simulate a **cancellation token** instead of hitting Ctrl+C manually. These are two separate paths: tokens are checked cooperatively by code, whereas forced process kills bypass handlers.

### 23.1. `CancellationTokenSource` with verifiable cleanup

```powershell
param([string]$TestRoot)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($TestRoot) -or
    -not (Test-Path -LiteralPath $TestRoot -PathType Container)) {
    throw 'Provide a private test directory'
}

$trace = Join-Path -Path $TestRoot -ChildPath 'cancel-trace.txt'
$cts = [System.Threading.CancellationTokenSource]::new()
$cts.CancelAfter(300)

try {
    [System.IO.File]::WriteAllText($trace, 'STARTED')
    while (-not $cts.IsCancellationRequested) {
        Start-Sleep -Milliseconds 50
    }
    Write-Output 'CANCELLED_BY_TOKEN'
}
finally {
    # Update only the test-managed fixture trace.
    [System.IO.File]::AppendAllText(
        $trace, [Environment]::NewLine + 'FINALLY_RAN'
    )
    $cts.Dispose()
}
```

This tests **cooperative cancellation** inside a live PowerShell/.NET runtime. It does not test CMD/Windows console control events, prove native children stopped, or prove cleanup runs after `Stop-Process` or `taskkill /F`. A separate Windows test must spawn the native process properly and verify process exit, handles, and outputs.

### 23.2. Testing native children in PowerShell

When PowerShell launches a native worker, tests must:

1. Save the `Process` object/handle returned by the launch call.
2. Confirm worker readiness via protocol rather than PID existence alone.
3. Send cancellation via an API supported by the worker (do not assume Windows has SIGTERM).
4. Wait bounded time; on timeout, escalate inside the runner-owned sandbox.
5. Collect `ExitCode`, stdout/stderr, and check owned descendants/artifacts.

Never run `Get-Process -Name worker | Stop-Process` across all matching names, as it can kill other users' processes.

### 23.3. Testing across Windows PowerShell 5.1 and PowerShell 7

Record `powershell.exe` vs `pwsh.exe`, .NET Framework/Core version, native argv mode, interactive/non-interactive host, and process APIs. Code using `ProcessStartInfo.ArgumentList` on PowerShell 7 is not proof it runs on Windows PowerShell 5.1. Test both if both appear in the support matrix.

## 24. Runbook when a job refuses to stop or reports false success

When a script hangs, leaves live children, or reports success despite interruption, do not reach immediately for `kill -9` / `taskkill /F` on a live host. First determine **which processes you are authorized to touch**, launch mechanics, and available evidence.

### 24.1. Symptom classification

| Symptom | Likely cause | What to verify |
|---|---|---|
| Ctrl+C does not stop job | Signal hit wrong group; child ignores; shell waiting | PGID/foreground, traps, `wait` |
| TERM stops wrapper yet worker remains | Wrapper lacks forwarding; child detached | Parent/child topology |
| TERM forwarded yet CI still hangs | Child ignores/blocks; unbounded `wait` | Grace deadline, child state |
| Script exits 0 yet file is wrong | Upstream pipeline failed, partial output | Stage status + post-checks |
| Zombie processes appear | Parent failed to reap | `wait`/init/subreaper |
| Lock file remains | Faulty lock state/cleanup policy | Owner, kernel lock vs lock-file |
| Partial report appears after cancel | Worker still running or published early | Commit protocol and ownership |
| Missing trap log after kill | SIGKILL/forced stop or never reached handler | Signal path, runtime behavior |
| Works locally, fails in CI | Different CWD/PATH/TTY/identity | Runner config, shell/OS/version |
| Windows Ctrl+C differs from Linux | Different process/control model | Console host and native app |
| Job "stopped" yet port stays open | Descendant holds socket | Handles/process tree |
| Re-running job creates duplicate output | Restart not idempotent | Lock/transaction/commit state |

### 24.2. Safe order for collecting evidence

1. Record **job/test ID**, command entrypoint, and launch context; never dump secrets.
2. Identify OS, shell executable/version, PID, and direct child ownership.
3. Inspect topology (PPID, PGID, SID, container cgroup, or Windows Job Object if applicable).
4. Determine which signal/console event/cancellation API was sent to which target.
5. Inspect worker status, stdout/stderr, readiness, and redacted event logs.
6. Inspect temp files, locks, and outputs within the right workspace.
7. Reproduce in an **isolated demo environment** with an outer timeout.
8. Fix the right layer: launch, signal forwarding, app handler, reaping, output commit, or supervisor policy.

### 24.3. Do not replace `wait` with blind `kill -0` polling

`kill -0 "$pid"` checks permission to signal or existence at that instant. It does not return exit status, can hit permission barriers, and cannot distinguish zombie, stopped, and healthy states reliably. Use `wait` for shell-managed children or process objects/handles on Windows; poll only when a protocol requires it and always with a deadline.

### 24.4. When logs say "graceful" yet the process stays alive

A handler might print `TERM received` and then block inside `wait` or cleanup. The log proves the handler *reached that line*, not that it finished. Require a final completion event and parent/supervisor confirmation that the process exited.

### 24.5. Separate script bugs from harness bugs

Tests signaling stale PIDs, missing readiness barriers, waiting without timeouts, or invoking the wrong entrypoint produce false negatives. When unsure, spin up a minimal fixture worker with tracing, capture PID immediately at spawn, and await readiness before triggering. Never lower standards just because CI passed on a retry.

## 25. Review record template and pull-request questions

A strong review describes **the failure mode**, its impact, and tests to add—instead of merely saying "add a trap".

### 25.1. Short review note template

```text
Finding: background worker is not waited
Scenario: worker takes longer than wrapper main body
Impact: wrapper may exit 0 while work is still running
Evidence: command launched with '&', no wait for child PID
Expected contract: wrapper completes only after worker exits
Requested fix: record child handle/PID, wait, propagate status
Required tests: success, worker exit nonzero, TERM to wrapper,
                timeout and no remaining owned processes
Severity: release-blocking for batch data integrity
```

This template is strictly a **commenting format**, not a mandate that every organization apply identical severity labels. For intentionally long-running service daemons, the contract differs: a wrapper might `exec` and omit `wait`.

### 25.2. Questions reviewers should ask

- When the caller cancels the job, what receives the request first?
- When a child fails, does the wrapper exit nonzero?
- If a signal arrives between `spawn` and `pid=$!`, how is it handled?
- If the child ignores TERM, what enforces the grace timeout and forced stop?
- If the child spawns grandchildren, what has authority to stop them?
- If the stdout consumer closes early, could the pipeline publish invalid output?
- If cleanup fails, which root cause and exit status are preserved?
- If the process hits SIGKILL/OOM, how does the next run detect partial state?
- If a PID is reused, what prevents killing an unrelated process?
- Under Windows services, containers, or CI, do shutdown semantics still hold?

### 25.3. Do not force every script to add traps

A wrapper that simply `exec`s into a worker managing its own shutdown may not need traps. Conversely, a Bash script with 20 traps that fails to forward signals or wait for children is still broken. Review **ownership, state transitions, and tests**, not lines of cleanup code.

### 25.4. Do not change production policy from a single test run

If a test cannot run due to missing Windows/container runners or service permissions, mark **NOT_TESTED/INCONCLUSIVE** with an owner and plan. Never claim "supported" from a single interactive laptop run. Changes to timeouts, escalation, and service stop policies require reviewing data risk and impact.

## 26. Scenario exercises with answers

### Exercise A — Wrapper uses `exec` yet still needs cleanup

**Scenario:** A script creates a temp file, installs an EXIT trap to delete it, and runs `exec worker`.

**Answer:** If `exec` succeeds, the shell wrapper is replaced; its EXIT trap never runs after `worker` finishes. The reviewer must move cleanup ownership to `worker`, or drop `exec` and keep the wrapper to await the worker and clean up. For forced kills, recovery is still needed.

### Exercise B — Background task prints `DONE` too early

**Scenario:**

```sh
./generate-report &
echo DONE
```

**Answer:** `echo` runs immediately after launching the background job asynchronously. The parent can exit ahead of the child. Save `$!`, `wait` on that child, propagate status, and report DONE only after output/schema validation.

### Exercise C — Why can `worker | tee` report false success?

**Answer:** POSIX shell pipelines normally return the last stage's status; `tee` succeeds even if `worker` fails. Collect `worker`'s status separately or use Bash `pipefail` on supported environments, plus postcondition checks before publishing artifacts.

### Exercise D — How do terminal Ctrl+C and SIGTERM to a PID differ?

**Answer:** Unix terminals normally send SIGINT to the foreground process group on Ctrl+C, hitting both shell and child. `kill -TERM "$pid"` targets one PID. Test both **interactive interrupt** and **supervisor TERM to the wrapper**; never treat one case as proving the other.

### Exercise E — Can SIGKILL be trapped to log `"cleanup done"`?

**Answer:** No. SIGKILL cannot be caught, ignored, or blocked on Unix. Handlers/traps never run. Design partial-output/recovery handling and external supervisor cleanup instead of writing tests expecting `CLEANUP_DONE` after forced kill.

### Exercise F — Does `wait` returning nonzero always mean the child died?

**Answer:** Not always. If the shell receives a signal during `wait`, `wait` can be interrupted and return nonzero while the child is still alive. Reviewers must check cancellation forwarding to owned children and bounded join/cleanup.

### Exercise G — Should zombie processes be killed immediately?

**Answer:** A zombie has already exited and is no longer executing work; the bug is the parent failing to reap exit status. Sending SIGKILL does nothing to a zombie. Fix `wait`/reaping in the parent, or use an init/subreaper when parent ownership changes.

### Exercise H — When is a trap `rm -rf "$ROOT"` safe?

**Answer:** Never assume safety from quotes alone. If `ROOT` is empty, wrong, a shared workspace, or swapped via symlink/mount, the blast radius is huge. For exercises, delete only specific files created by the job in a fresh verified root; for production, use sandboxes/manifests and appropriate file APIs.

### Exercise I — Why avoid `sleep 5; kill "$pid"` as a generic watchdog?

**Answer:** Detached timers suffer from races, PID reuse, ignorance of whether the worker already exited, killing only the parent, or outliving job completion. Use timeout APIs/supervisors with process handle/group ownership, bounded grace, timer cancellation, and clear recovery.

### Exercise J — Is a PID file saved yesterday safe for stopping a process?

**Answer:** No. PIDs can be reused, files go stale, or another actor can modify them. Use process handles/supervisors, verify identity/start time and permissions, and never run `kill -9 "$(cat pidfile)"` unconditionally.

### Exercise K — Does an EXIT trap lose exit codes?

**Scenario:** Worker returns 7, trap runs `rm`, and the script exits 0.

**Answer:** Capture `rc=$?` **at the very start of the handler**, perform cleanup, and preserve/return status per contract. Never let `rm`, `echo`, or loggers overwrite the root cause; cleanup failures also need a reporting policy.

### Exercise L — Does PowerShell `$LASTEXITCODE` reflect all cmdlets?

**Answer:** No. It tracks native command/script exits per PowerShell semantics, not every cmdlet's status. Inspect `$?`, PowerShell errors/exceptions, and `$LASTEXITCODE` at the right moment, especially when launchers invoke native executables.

### Exercise M — Does `Stop-Process` run `finally` in a child?

**Answer:** Not guaranteed. `Stop-Process` can terminate the process without letting the child's script unwind. `finally` handles normal exception/control flows while the runtime is alive; forced termination requires external recovery and output commit protocols.

### Exercise N — Does `Start-Process -PassThru` mean the worker is ready?

**Answer:** No. A process object/ID proves process creation at some level, not that the app bound sockets or finished loading config. Use a readiness check with a deadline; `-Wait`/process exit code and startup readiness are separate concepts.

### Exercise O — Does CMD `start worker.exe` wait for the worker?

**Answer:** Not by default. `start` can launch a separate process while the batch script continues. `start "" /wait worker.exe` changes lifecycle, yet still requires checking exit status, quoting, and descendants. Avoid mistaking the first quoted executable path for a window title.

### Exercise P — Why can `%ERRORLEVEL%` inside a CMD block be stale?

**Answer:** Percent expansion in parenthesized blocks happens at block parse time, before inner commands execute. Read status may not reflect the just-finished child. Test the actual batch script, check outside the block, or use `if errorlevel` per CMD rules.

### Exercise Q — Container runs shell PID 1 and worker survives stop

**Answer:** Review Docker shell vs exec ENTRYPOINT, signal forwarding, reaping, init/supervisors, and termination grace periods. A shell PID 1 does not automatically manage descendants properly. If the wrapper needs no cleanup, consider `exec`ing the worker or exec-form ENTRYPOINT; if multiple children exist, use a suitable init/supervisor.

### Exercise R — CI gets canceled yet uploads a partial artifact

**Answer:** Jobs must never publish partial outputs as completed. Separate staging from committed artifacts; verify worker exit, schema/checksum, and cancellation state. CI reports must distinguish canceled/timeout/failed while the runner cleans up owned children.

### Exercise S — Is closing an SSH terminal like `Stop-Service`?

**Answer:** No. SSH disconnect involves HUP/PTY/stdin EOF depending on session and command mode. `Stop-Service` is the Windows Service Control Manager protocol. To survive disconnects, run under a proper orchestrator/service manager rather than relying on `nohup` alone.

### Exercise T — Review a batch workflow with one child and one output file

**Requirement:** Design minimum checks for a worker taking synthetic CSV and emitting a report; launcher runs non-interactively and may be canceled.

**Reference answer:** (1) verify input/output workspace and permissions; (2) create staging file; (3) spawn child with verified interpreter/native argv; (4) save PID/handle; (5) check readiness if applicable; (6) drain stdin/stdout/stderr appropriately; (7) wait and capture status; (8) forward TERM/cancel per OS and ownership; (9) bounded grace and supervisor escalation; (10) validate schema before publish; (11) confirm no owned children remain; (12) partial recovery after forced kill; (13) test success, nonzero, TERM, timeout, and Ctrl+C/Windows control events across support matrix; (14) never kill out-of-scope processes.

## 27. Pre-approval script review checklist

### 27.1. Initialization and ownership

- [ ] **Caller/supervisor** and actual shell/interpreter identified.
- [ ] PATH/executable, cwd, identity, environment, and permissions verified.
- [ ] Max children/grandchildren count and process ownership documented.
- [ ] No ambiguous PID/name matching used to stop processes outside the job.
- [ ] Readiness check defined if the job runs a service.
- [ ] Stdin EOF/non-interactive behavior defined for CI/cron/services.
- [ ] Every stdout/stderr pipe drained/redirected safely.

### 27.2. Completion and errors

- [ ] Both foreground and background children joined/awaited per contract.
- [ ] Child exit codes preserved or intentionally mapped.
- [ ] Upstream pipeline failures not masked by `tee`/last stage.
- [ ] Success never reported when output is missing/schema-invalid or job children remain.
- [ ] Not relying on prompts or `echo DONE` instead of exit codes and postconditions.
- [ ] `set -e`, traps, and `catch/finally` never mask original errors.
- [ ] Distinct states exist for canceled, failed, timed out, and completed.

### 27.3. Signals and cancellation

- [ ] Handling defined for INT, TERM, and HUP where applicable on Unix.
- [ ] Difference between foreground-group Ctrl+C and parent-PID TERM addressed.
- [ ] Signal handlers/cleanup not assumed to run after SIGKILL/OOM.
- [ ] Parent forwards stop requests to **owned children** when needed.
- [ ] Bounded grace period, timeout, and escalation owner defined.
- [ ] No broad-scope `kill -9`, `pkill -f`, or `taskkill /IM`.
- [ ] Interrupted `wait` and spawn/exit/cancel races addressed.
- [ ] Container PID 1, service/CI/SSH/Windows console events tested on target environments.

### 27.4. Cleanup, data integrity, and recovery

- [ ] Temp files, sockets, locks, and artifacts have clear owners.
- [ ] Cleanup never deletes another job's directory/locks or arbitrary paths.
- [ ] Partial outputs never published as completed.
- [ ] Cleanup is idempotent and cannot hang forever.
- [ ] Recovery after forced kill/crash/power loss defined.
- [ ] Post-check confirms no owned processes keep running or are safely supervisor-managed.
- [ ] No secrets/env/sensitive native argv dumped into logs.

### 27.5. Testing and evidence

- [ ] Tests cover success, child failure, interrupt, TERM, timeout, stdout close, and forced-kill recovery.
- [ ] Tests use isolated fixtures and workspaces without touching production services/processes.
- [ ] Harness enforces an **outer timeout** and does not rely on fixed sleeps for readiness.
- [ ] Test records capture exact runtime OS/shell/version/caller/fixture revision.
- [ ] Exit codes, event traces, stdout/stderr, and postconditions asserted.
- [ ] Tests executed on actual committed OS/launch contexts.
- [ ] SKIP/INCONCLUSIVE never reported as PASS.

### 27.6. Six concise principles

1. **Every process has an owner:** know what spawns it, awaits it, and may stop it.
2. **Stopping is a protocol:** stop request, grace, wait, escalation, recovery.
3. **Exit status is data:** never let wrappers, traps, or pipelines mask it.
4. **Never trust a PID forever:** account for PID reuse, process groups, and descendants.
5. **Cleanup must stay safe even when skipped:** staging, commit, recovery.
6. **Review through tests:** test cancel, timeout, failure, and postconditions on real runtimes.

**Conclusion:** Reviewing process lifecycle and interrupt handling is not just hunting for `trap` or `kill` in source. Reviewers must trace **the chain of responsibility from parent to child, from stop request to exit confirmation, and from exit code to output integrity**. A trustworthy script need not be long; it needs a clear contract, bounded blast radius, and evidence for both normal runs and mid-flight interruptions.

### Technical references

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html) — shell execution, jobs, traps, pipelines, and wait.
- [POSIX wait utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/wait.html) — semantics of wait and asynchronous lists.
- [POSIX kill utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/kill.html) — signal requests and PID/process-group operands.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — traps, job control, wait, shell startup, and pipelines.
- [GNU Bash — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html) — foreground/background jobs and process groups.
- [GNU Bash — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html) — trap, exec, wait.
- [Linux signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html) — signals and default actions.
- [Linux waitpid(2)](https://man7.org/linux/man-pages/man2/waitpid.2.html) — reaping child status.
- [Linux kill(2)](https://man7.org/linux/man-pages/man2/kill.2.html) — signal delivery by PID/process group.
- [GNU Coreutils timeout](https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html) — deadlines, signals, and exit statuses of the GNU utility.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process) — process creation, PassThru, Wait, and native arguments.
- [Microsoft Learn — Wait-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/wait-process) — waiting for processes.
- [Microsoft Learn — Stop-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/stop-process) — stopping processes and scope warnings.
- [Microsoft Learn — about_Trap](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_trap) — PowerShell script error handling vs POSIX traps.
- [Microsoft Learn — Start-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/start-job) — PowerShell background jobs.
- [Microsoft Learn — ProcessStartInfo](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo) — native process launch, I/O redirection, and arguments.
- [Microsoft Learn — Process.WaitForExit](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.waitforexit) — synchronization and timeouts.
- [Microsoft Learn — Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) — Windows process grouping and resource limits.
- [Microsoft Learn — Console Control Handlers](https://learn.microsoft.com/en-us/windows/console/console-control-handlers) — Windows console control events.
- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — CMD command processor, exit status, and batch mode.
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) — service lifecycle.
- [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html) — service process kill policies.
- [Docker — Stop container](https://docs.docker.com/reference/cli/docker/container/stop/) — stop signal and grace period.
- [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — graceful termination and termination grace.
- [Python subprocess](https://docs.python.org/3/library/subprocess.html) — process invocation, communicate, timeout, and exit codes.
