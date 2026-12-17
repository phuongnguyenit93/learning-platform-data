# Designing Safe Shutdown and Timeouts

An automation script must not only **run successfully**; it must also know **how to stop when the user presses Ctrl+C, when CI cancels the job, when the system sends an exit request signal, or when work exceeds its time limit**. Skipping this phase can leave behind temporary files, partially written records, unfinished child processes, resource locks, or a reported success even though the task never completed.

On Unix-like systems, Bash can receive **signals** and register handling commands with `trap`. For tasks needing a wait limit, GNU `timeout` or a dedicated supervisor can request a **soft stop** first and then a **forced stop** on expiry. In PowerShell, `Wait-Job -Timeout`, `Stop-Job`, and process APIs provide related capabilities, yet **a wait timeout does not automatically mean cancellation**, and Windows's signal model differs from POSIX.

The lesson **"Designing Safe Shutdown and Timeouts"** belongs to the **Signals and Cleanup** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit status, processes, and PowerShell to build workflows that are **controlled, time-bounded, observable, and reduce data-corruption risks**.

> **Scope:** Bash examples favor Linux/Unix-like environments, with separate notes for macOS, WSL, and Windows. Examples operate strictly on processes created by the example itself, never using system-wide stop commands or killing by program name. Soft stop is a **cooperative** mechanism with no absolute guarantee if a process hangs in the kernel, receives `SIGKILL`, the host dies, the disk fails, or an external application does not support cancellation.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **cancellation request**, **soft stop**, **forced stop**, **timeout**, and **cleanup**.
- Explain `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGQUIT`, `SIGKILL`, and `SIGSTOP` at a level appropriate for shell scripts.
- Use `trap` to handle signals and `EXIT`, save the original exit code, and clean up safely.
- Understand why `SIGKILL`, crashes, or power loss prevent a script from self-cleaning via `trap`.
- Track child PIDs accurately with `$!`/`wait`; avoid confusing PIDs with job IDs, process groups, or pipelines.
- Design **grace periods**, deadlines, and escalation policies strictly for processes you own.
- Understand GNU coreutils' `timeout -s TERM -k DURATION DURATION command` and related return codes.
- Distinguish whole-workflow deadlines from timeouts on a single connection, command, or I/O step.
- Create and delete temp files safely using `mktemp`/`trap`, avoiding accidental deletion and keeping output consistent.
- Write results to a temp file and rename under appropriate conditions, distinguishing **atomic visibility** from **durability**.
- Design retries/backoff/idempotency without duplicating side effects after cancellation.
- Compare Bash signals with PowerShell jobs, process waiting, and Windows process termination.
- Build Bash/PowerShell examples with timeouts and controlled-stop tests.

## 2. Stop Contract: Simply Ending the Process Is Not Enough

A system can stop under several situations:

| Situation | Condition | Decision Required |
| --- | --- | --- |
| Normal completion | Task processed sufficient data | Save output, clean up, return 0 |
| User presses Ctrl+C | Terminal sends interrupt mechanism | Stop accepting new work, bounded cleanup |
| CI/orchestrator requests stop | Usually sends signal/cancellation per policy | Respect grace period, report clear status |
| One step exceeds time limit | Local deadline expires | Cancel or kill that step; distinguish timeout from other errors |
| Child process fails | Nonzero exit status | Collect status, clean resources, fail clearly |
| Disk full/permission denied | I/O error | Avoid publishing partial output |
| Process forcefully killed | Cleanup does not run in killed process | Require recovery on next startup |

For administrative scripts, establish from the outset:

1. **Who requests the stop?** User, system, supervisor, or parent script?
2. **Which resources does the script own?** Temp files, sockets, locks, child PIDs, job objects.
3. **When must new work stop being accepted?**
4. **How long at most is an in-flight task allowed to finish?**
5. **After that limit, is forced stopping allowed, and on which exact target?**
6. **How is status returned so the caller/CI knows why it stopped?**
7. **Can the next run recover from or detect incomplete output?**

No single `trap` or `timeout` command answers all seven questions.

## 3. Diagram: Soft Stop First, Then Escalate Intervention

~~~mermaid
flowchart TD
    A["Workflow running"] --> B{"Stop request / deadline?"}
    B -->|No| C["Continue work"]
    C --> A
    B -->|Yes| D["Stop spawning new tasks"]
    D --> E["Send gentle cancel request to owned tasks"]
    E --> F["Grant bounded grace period"]
    F --> G{"Completed and waited/reaped?"}
    G -->|Yes| H["Clean up and save status"]
    G -->|No| I{"Policy permits forcing?"}
    I -->|Yes| J["Force exact managed PID/process tree"]
    I -->|No| K["Report unstopped resources, hand off to supervisor"]
    J --> H
    K --> H
    H --> L["Return clear exit code/result info"]
~~~

**Key takeaway:** Grace periods and escalation must have **finite deadlines**. A "soft stop" must never wait forever by accident, yet neither should it jump immediately to forced action if work needs to flush data or roll back cleanly.

## 4. What Is a Signal on Unix-like Systems?

A signal is an asynchronous OS notification mechanism sent to a process—for example, on user interrupt, parent termination request, or error.

In Bash, common names are:

| Signal | Common Number on Linux | Practical Meaning |
| --- | ---: | --- |
| `SIGINT` / `INT` | 2 | Interrupt request; usually terminal Ctrl+C |
| `SIGTERM` / `TERM` | 15 | Termination request that can be caught and handled |
| `SIGHUP` / `HUP` | 1 | Hangup; app may use for reload/stop per contract |
| `SIGQUIT` / `QUIT` | 3 | Quit; default behavior may produce core dump |
| `SIGKILL` / `KILL` | 9 | OS forced termination; cannot be caught/ignored |
| `SIGSTOP` / `STOP` | 19 | OS pauses execution; cannot be caught/ignored |
| `SIGCONT` / `CONT` | 18 | Resumes a stopped process |
| `SIGCHLD` / `CHLD` | 17 | Notifies child state changed |

**Do not rely on signal numbers in the Linux column across every Unix.** Some signal numbers vary by OS/architecture; `kill -l` or target-system docs are the runtime source of truth. In educational code, prefer **names** like `TERM` and `INT`.

### Signals vs. Exit Status

- **Signal:** a request/notification sent to a process.
- **Exit status:** the number received by the caller/supervisor after the process ends.
- Shells commonly display signal-killed processes as codes greater than 128 (often `128 + signal_number`), yet **do not assume every program always follows `128+N`**.
- A script can explicitly call `exit 143` without ever receiving `SIGTERM`; looking at code 143 alone does not prove the cause.

## 5. Who Receives Ctrl+C?

When a user presses Ctrl+C in a Unix-like terminal, the terminal driver usually sends `SIGINT` to the **foreground process group**, not simply to Bash alone.

Example running a foreground command:

~~~bash
sleep 30
~~~

Ctrl+C can interrupt `sleep` while the shell continues (or handles it per script mode, traps, and job control).

With:

~~~bash
sleep 30 | cat
~~~

there is a **pipeline** of multiple processes; the interrupt event can involve the entire process group. Thus, a shell script blindly sending an extra `kill -INT child_pid` after Ctrl+C may send a **duplicate** signal to a child that already received INT from the terminal.

### Background Tasks Differ from Foreground Tasks

~~~bash
sleep 2 &
pid=$!

wait "$pid"
~~~

`$!` holds the PID associated with the most recent background job in Bash per shell rules. For a single command like `sleep`, that is normally the child PID to track. For complex pipelines/background groups, never naively assume one PID represents **all** processes.

## 6. `trap` in Bash: Registering Actions When Receiving Signals

Syntax:

~~~bash
trap 'printf "Received TERM\n" >&2' TERM
~~~

When Bash handles a `SIGTERM` covered by this trap, it executes the action instead of performing the signal's exact default behavior.

To unregister and restore default behavior:

~~~bash
trap - TERM
~~~

To ignore a signal (when permitted and appropriate):

~~~bash
trap '' HUP
~~~

**Do not use `trap '' TERM` to "protect" a script from being stopped in automation**: this can prevent the supervisor from stopping the task and force escalation to `SIGKILL`.

### `EXIT` Is Not an OS Signal

~~~bash
trap 'printf "Shell is exiting\n" >&2' EXIT
~~~

`EXIT` is a **shell pseudo-signal/trap condition** that runs when the shell terminates along normal or shell-handled paths, not an OS-sent `SIGEXIT`.

### Example: Receiving Signals and Exiting Intentionally

~~~bash
on_term() {
  printf 'Requested stop via TERM\n' >&2
  exit 143
}

on_int() {
  printf 'Requested interrupt via INT\n' >&2
  exit 130
}

trap on_term TERM
trap on_int INT
~~~

Codes 143/130 are useful Linux conventions for TERM/INT (128+15, 128+2), **not a cross-platform guarantee**.

## 7. `SIGKILL` and `SIGSTOP` Cannot Be Handled by Traps

Do not write:

~~~bash
# Does not have the desired effect:
# trap 'cleanup' KILL
# trap 'cleanup' STOP
~~~

`SIGKILL` and `SIGSTOP` cannot be caught, ignored, or blocked by a process under the POSIX model. When a process gets `SIGKILL`, Bash code gets no chance to run cleanup.

Likewise, these situations:

- Power loss.
- Kernel panic.
- Host/container destroyed abruptly.
- Certain fatal crashes.
- Unresponsive filesystem or vanished storage.

can prevent cleanup from executing.

**Therefore design recoverability:** temp files with clear names/ownership, detection of incomplete runs, atomic output publishing where possible, and supervisors monitoring resources outside the process.

## 8. `EXIT` Traps and Preserving Exit Status

A common mistake:

~~~bash
trap 'rm -f -- "$tmp"' EXIT
~~~

if `tmp` is unassigned, empty, or the cleanup command errors. With `set -u`, code can even error inside the trap. If cleanup fails or calls `exit` unintentionally, the status received by the caller can be altered or diagnostics masked.

Pattern preserving the exit code and deleting **only the script-owned file**:

~~~bash
#!/usr/bin/env bash
set -u

tmp=''

cleanup() {
  local original_rc=$1

  # Prevent the EXIT trap from re-running when we explicitly exit below.
  trap - EXIT

  if [[ -n "$tmp" ]]; then
    if ! rm -f -- "$tmp"; then
      printf 'Failed to delete temp file: %s\n' "$tmp" >&2
    fi
  fi

  exit "$original_rc"
}

trap 'cleanup "$?"' EXIT

tmp=$(mktemp) || exit 1
printf 'data\n' > "$tmp" || exit 1
printf 'Processing succeeded\n'
~~~

### Analysis

1. `tmp=''` is initialized so the trap never reads an unset variable.
2. `mktemp` creates a temp filename the script owns and manages.
3. `trap 'cleanup "$?"' EXIT` uses **single quotes**, so `$?` expands when the trap runs, not at registration time.
4. `original_rc` saves the initial exit code before cleanup commands run.
5. `trap - EXIT` avoids relying on reentrancy details when calling `exit` explicitly.
6. `rm -f -- "$tmp"` quotes the path, avoiding word splitting and handling paths starting with a hyphen.
7. The script returns the **original exit code** even if deleting the temp file fails; that is **this example's policy**, not mandatory for all applications.

If a cleanup failure compromises safety/consistency, policy may require **reporting an extra failure** rather than solely keeping the original code. Decide which code takes priority and keep a way to preserve the original cause separately.

## 9. Avoid Premature Variable Expansion in Traps

Wrong:

~~~bash
# Not recommended if you want to read the final code at trap time:
# trap "echo status=$?" EXIT
~~~

Double quotes expand `$?` **immediately when registering the trap**, not when the shell terminates.

Better:

~~~bash
trap 'printf "status at exit=%s\n" "$?" >&2' EXIT
~~~

Even so, in complex traps you must **save `$?` into a variable in the first statement**; every command afterward can alter the observed exit code.

### Avoid Unclear Overlapping Traps

~~~bash
trap 'cleanup_a' EXIT
trap 'cleanup_b' EXIT
~~~

The second line **replaces** the first line's `EXIT` action in Bash rather than chaining them. If multiple cleanups are needed, create **one orchestrating function** in controlled order:

~~~bash
cleanup_all() {
  cleanup_socket
  cleanup_temp_file
  cleanup_lock
}
trap 'cleanup_all' EXIT
~~~

Function names in the example are placeholders; define them before running. Consider reverse stack order when releasing dependent resources.

## 10. Soft Stop: Cooperative Cancellation

`SIGTERM` is a **termination request**, not a guarantee the child stops immediately. An app receiving TERM can:

- Stop accepting new work.
- Mark state as "draining."
- Let in-flight tasks finish within a bounded time.
- Flush logs/buffers.
- Close connections and files.
- Return an appropriate exit code.

Example script working in small steps:

~~~bash
#!/usr/bin/env bash

stop_requested=0

on_term() {
  stop_requested=1
  printf 'Stop request received\n' >&2
}

trap on_term TERM

for item in 1 2 3 4 5; do
  if (( stop_requested )); then
    printf 'Not accepting new items\n' >&2
    break
  fi

  printf 'Processing item %s\n' "$item"
  sleep 1
done

if (( stop_requested )); then
  exit 143
fi
~~~

### Limitations of the Example

- If the trap arrives while the shell is waiting on a foreground command like `sleep`, trap handling may be deferred until the command finishes or `wait` is interrupted per Bash rules.
- Ctrl+C in a foreground process group can affect `sleep` as well.
- `stop_requested` is checked only **between items**; it does not automatically interrupt a long I/O call or hung native command.
- If strict deadlines are required, every blocking step needs its own timeout or an external supervisor.

This is **cooperative stopping at work boundaries**, not an instant kill mechanism.

## 11. How Should `SIGINT` and `SIGTERM` Be Distinguished?

A common policy:

| Signal | Scenario | Suggested Response |
| --- | --- | --- |
| `INT` | Operator interrupts task | Stop intake, clean up, return interrupt status |
| `TERM` | Supervisor/CI requests stop | Stop intake, finish within grace period |
| `HUP` | Terminal/session hangup | Per app contract: exit, reload, or controlled ignore |
| `QUIT` | Quit/debug request | Do not use as graceful cancel unless app designed for it |
| `KILL` | OS forced termination | No in-process cleanup |

Never collapse every signal into "success and exit 0." That tricks CI or supervisors into thinking the job processed full data.

Example:

~~~bash
trap 'printf "Interrupted\n" >&2; exit 130' INT
trap 'printf "Terminated\n" >&2; exit 143' TERM
~~~

When a workflow stops intentionally by operator request, some apps treat this as "cancelled" rather than "failed"; **numeric codes and business statuses** belong in the CI/app contract rather than being inferred solely from signal numbers.

## 12. `$!`, `wait`, and Child Ownership

A script launches a background child:

~~~bash
sleep 2 &
child_pid=$!

printf 'Child PID=%s\n' "$child_pid"

if wait "$child_pid"; then
  printf 'Child completed\n'
else
  rc=$?
  printf 'Child failed, rc=%s\n' "$rc" >&2
fi
~~~

`$!` helps track the **PID of a simple background command just launched by the shell**. `wait` waits for the child and gets its status per shell semantics.

### Do Not Confuse Three Identifiers

| Value | Meaning |
| --- | --- |
| `$!` | PID/job-associated PID of the most recent background job per shell |
| `$PID` in PowerShell | PID of the current PowerShell process |
| `Job.Id` in PowerShell | ID managed by the job subsystem; **not an OS PID** |

With background pipelines, process groups, or complex wrappers, **one PID does not reliably represent all descendants**. You need a clear ownership/process-tree model to stop the entire job.

### Why Must You `wait`?

- Collect exit status.
- Determine when the child actually terminates.
- Avoid the parent script exiting prematurely while work still runs.
- Support child lifecycle cleanup/monitoring per OS/shell contracts.

A backgrounded child does not automatically succeed just because the launching statement returned immediately.

## 13. Never Send Signals to Unidentified PIDs

Dangerous:

~~~bash
# Never use unverified input:
# kill -TERM "$user_supplied_pid"
~~~

The PID might not belong to the workflow or may have been **reused by the OS** after another process exited. Therefore:

1. Save the PID **immediately after creating** the child process.
2. Send signals only when the script/supervisor has clear authority and ownership.
3. Avoid using a stale PID file without additionally verifying process identity.
4. After signaling, **wait/reap** the child via an appropriate mechanism.
5. For complex jobs, use an OS supervisor/container/cgroup or pre-designed process group.

### `kill -0` Does Not Verify Identity

~~~bash
if kill -0 "$child_pid" 2> /dev/null; then
  printf 'PID may still exist and permission check succeeded\n'
fi
~~~

`kill -0` checks **existence/permission per OS rules** without sending a real signal. It **does not prove** this is still the exact saved process, does not prove it is processing input, and does not prevent PID-reuse races.

### Never Use `killall` or Broad `pkill` in Library Cleanup

Commands like:

~~~bash
# Do not run:
# pkill -f python
# killall node
~~~

can stop processes **not belonging to your job**. For safe automation, stick to PIDs/handles/jobs of the exact processes you spawned.

## 14. Process Groups and Negative Signs Before PIDs in `kill`

On Unix-like systems, a **process group** can hold multiple processes belonging to the same job. You can use a **PGID** to signal a group, yet only when that group was **intentionally established and owned**.

General syntax example:

~~~bash
# Illustrative syntax; do not run without an owned PGID:
# kill -TERM -- "-$pgid"
~~~

A **negative sign before a PGID** turns a command you thought targeted one child into one targeting the **entire process group**. If that PGID is the current terminal/session's group, you can accidentally kill your own shell or other tasks.

Therefore:

- **Never use `kill -TERM 0`** in general cleanup examples; on many Unix systems it targets the caller's process group.
- Never guess PGID from PID without checking the process-group structure.
- Never run group signals on user-supplied input.
- If descendants must be controlled, have a launcher/supervisor deliberately create a dedicated session/group and manage its lifecycle.
- On systems with cgroups/containers, leave stopping the whole workload to the supervisor instead of scripting PID scans.

## 15. Differences with Traps in Pipelines, Subshells, and `exec`

A script may run:

~~~bash
producer | consumer
~~~

so `producer`, `consumer`, and the parent shell have distinct execution contexts. A signal sent to the **parent Bash** is not guaranteed to propagate automatically to **every pipeline process**.

### `exec` Replaces the Process Image

~~~bash
#!/usr/bin/env bash
exec some-program --flag
~~~

When `exec` succeeds, Bash is replaced by the target program under the same OS process identity. **Bash is no longer running** to perform cleanup when that program exits. This can be the right design for a container entrypoint that only needs to forward signals to a single app.

However, if Bash is responsible for creating/deleting temp files or managing multiple children, careless use of `exec` eliminates the chance to run post-processing steps afterward.

### Subshells and Traps

~~~bash
(
  trap 'printf "Subshell cleanup\n" >&2' EXIT
  printf 'Work in subshell\n'
)
~~~

A trap set inside a subshell binds to that subshell's lifecycle. It does not replace the parent's trap. When using command substitution `$(...)`, background commands, or pipelines, know which context owns the resources and which trap runs.

**Rule:** Place cleanup in the exact **process/shell that created and owns the resource**, or in a supervisor able to observe the child even if it dies.

## 16. Deadline, Timeout, and Grace Period Are Three Different Concepts

- **Deadline:** absolute point in time beyond which work must not continue per contract.
- **Timeout:** maximum duration for an operation or a single wait; usually measured from operation start.
- **Grace period:** time window granted to a cooperative process to finish/clean up after a stop request before the supervisor intervenes more forcefully.

Example policy:

~~~text
T0                  T0+30s                    T0+35s
|---------------------|-------------------------|
     Work allowed      TERM / graceful stop      KILL if still running
                        <--- grace 5 seconds --->
~~~

A task with a **30-second processing timeout** and a **5-second grace period** can take more than 30 seconds total because you deliberately allow it time to stop cleanly.

### Do Not Add Timeouts While Forgetting Total Budget

Suppose a workflow makes five requests, each with a 30-second timeout and three retries. Worst-case total duration far exceeds a 60-second CI deadline. If the whole workflow has a deadline, compute the **remaining budget** before each step and do not start new work when time has run out.

### Which Clock Measures Time?

For timeouts, prefer a **monotonic clock** when APIs provide one. Wall clocks can jump due to NTP, operators, or daylight-saving adjustments. Tools like GNU `timeout` or .NET process waits use their own timing mechanisms; scripts should not compare local `date` strings for accurate deadlines.

## 17. GNU `timeout`: Time-Bounding a Command

On many Linux machines with GNU coreutils:

~~~bash
timeout 5s bash -c 'sleep 2; printf "done\n"'
~~~

The command is expected to finish within five seconds and return 0.

For work longer than the deadline:

~~~bash
timeout 1s bash -c 'sleep 20'
rc=$?

printf 'timeout/command rc=%s\n' "$rc"
~~~

GNU `timeout` sends the default `TERM` signal on expiry. It supervises the task and returns status per the tool's contract.

### Not a POSIX `sh` Builtin

`timeout` is an **external utility**, not a shell keyword. On macOS, GNU coreutils `timeout` may be absent by default; some setups name it `gtimeout`. On BusyBox or other Unix systems, options and return codes may differ. Before using it in production scripts, check the **implementation and `--help`/manual on the target environment**.

## 18. Graceful First, Forced Later: `timeout -k`

A GNU coreutils pattern:

~~~bash
timeout --signal=TERM --kill-after=5s 30s bash -c '
  printf "start\n"
  sleep 60
'

rc=$?
printf 'rc=%s\n' "$rc"
~~~

Idea:

1. Give the command up to 30 seconds before requesting stop.
2. When the deadline hits, send **SIGTERM** (or the signal given via `--signal`).
3. If after five more seconds the command still has not terminated, send **SIGKILL**.
4. The caller must **check the exit code**.

Common short form:

~~~bash
timeout -s TERM -k 5s 30s some-command
~~~

`some-command` is a placeholder; replace with a real program and explicit argv.

### Why Does `-k` Matter?

Sending TERM alone does not guarantee the process responds. An app may ignore TERM or block on hung I/O. When work requires a hard deadline, the supervisor may have to force-stop after a finite grace period.

Yet **`SIGKILL` does not run cleanup in the killed process**. Partially written data, outbound requests, or unconfirmed transactions must be handled by data/recovery design rather than expecting `trap EXIT`.

### `--foreground` Alters Supervision Behavior

GNU `timeout --foreground` can help when a command needs direct terminal input, yet alters process-group and descendant-signaling behavior. Never add it merely because an interactive command "lost keyboard input" without understanding its impact on stopping all children.

## 19. Exit Status of GNU `timeout`

Results typically defined by GNU coreutils:

| Code | Common Meaning |
| ---: | --- |
| `0` | Command succeeded if no timeout occurred and command itself returned 0 |
| `124` | Timeout occurred by default and the tool returned timeout code |
| `125` | Error in the `timeout` utility itself |
| `126` | Specified command found but cannot be executed |
| `127` | Command not found |
| `137` | Case where command or `timeout` itself received `SIGKILL`; do not infer source solely from code |
| Other code | May be command's exit status or signal-related status per tool contract |

Sample command:

~~~bash
if timeout -k 2s 10s some-command --option value; then
  printf 'Completed within deadline\n'
else
  rc=$?

  case "$rc" in
    124)
      printf 'Timed out\n' >&2
      ;;
    125)
      printf 'timeout itself encountered an error\n' >&2
      ;;
    126|127)
      printf 'Cannot run program: rc=%s\n' "$rc" >&2
      ;;
    *)
      printf 'Command failed or signaled: rc=%s\n' "$rc" >&2
      ;;
  esac

  exit "$rc"
fi
~~~

This classification **suits default GNU timeout**, not every timeout utility. If a command can return 124 on its own, checking the code alone does not prove expiry; consider supervisor telemetry/records.

### `--preserve-status` Can Mask the Timeout Code

GNU `timeout --preserve-status` changes the returned status on expiry. If your policy **relies on 124 to detect timeouts**, do not enable this option without updating classification logic and testing behavior.

## 20. Timeout of One Command vs. Timeout of a Pipeline

Example:

~~~bash
timeout 5s producer | consumer
~~~

`timeout` here supervises **`producer`**; it sets no independent deadline on `consumer`. The consumer can wait longer, or another process in the pipeline can hang.

To time-bound the **entire shell pipeline**, consider wrapping it in a supervised sub-shell:

~~~bash
timeout -k 2s 10s bash -o pipefail -c '
  printf "%s\n" alpha beta gamma | wc -l
'
~~~

`bash -o pipefail -c '...'` runs the pipeline inside one shell supervised by `timeout` per its process-group setup. Verify descendant-supervision capabilities in the target environment, especially if commands daemonize or detach sessions.

### Exposing Individual Pipeline Component Errors

In Bash, `set -o pipefail` makes a pipeline reflect an internal component's failure rather than just the final element's status. However, `pipefail` neither replaces deadlines nor collects background-process results.

~~~bash
(
  set -o pipefail
  producer | consumer
)
rc=$?
~~~

Command names are placeholders. In real workflows, separate producer failures, consumer failures, and timeouts per the application contract.

## 21. API-Level Timeouts Remain Necessary

A shell hard deadline **does not replace timeouts on individual network or storage operations**.

Example with `curl` when available:

~~~bash
curl --connect-timeout 3 --max-time 10 \
  --fail --silent --show-error \
  'https://example.org/health'
~~~

- `--connect-timeout 3` bounds the connection phase per curl's contract.
- `--max-time 10` bounds one transfer operation per curl's contract.
- `--fail` turns many HTTP error responses into nonzero exit codes, with version/feature caveats.
- Inspect exit codes and distinguish HTTP responses from transport errors.

A worker may have a **3s connect timeout**, **10s request max-time**, and **60s workflow deadline**. Limits at different layers complement each other:

| Layer | Example | What Is Protected |
| --- | --- | --- |
| Connection | connect timeout | Never hang forever when unable to connect |
| Single request | max-time | Single I/O operation is bounded |
| Single command | GNU timeout | Command has a total time limit |
| Workflow | supervisor/CI deadline | Whole job, including retries/cleanup |
| Container/service | Graceful termination policy | Orchestrator can stop the workload |

Do not rely solely on outer-layer SIGKILL to replace every inner soft timeout.

## 22. `read -t` and Bash Input Wait Limits

Bash's `read` builtin has `-t` to bound waiting for **one read** in eligible contexts like terminals, pipes, or sockets:

~~~bash
if IFS= read -r -t 3 answer; then
  printf 'Received: %s\n' "$answer"
else
  rc=$?
  printf 'Failed to read input in time/EOF: rc=%s\n' "$rc" >&2
fi
~~~

**Do not treat every nonzero value as a timeout.** `read` covers cases like EOF, invalid FD, or timeout; understand Bash's codes and the actual stdin source.

Also note:

- `read -t` is a Bash feature, not guaranteed by POSIX `sh`.
- On regular files, `read -t` does not have the same waiting effect as on pipes/terminals.
- `read` may have consumed partial data before timing out.
- If preserving records with newlines/NUL bytes is required, choose the proper delimiter.

## 23. Bash `wait` When Receiving Signals

An important detail: when Bash waits on a background child using the `wait` builtin, a trapped signal can **interrupt `wait`**, returning a status greater than 128, after which the trap runs per Bash semantics.

~~~bash
sleep 20 &
child_pid=$!

trap 'printf "Stop request arrived\n" >&2' TERM

wait "$child_pid"
rc=$?

printf 'wait rc=%s\n' "$rc"
~~~

If Bash receives TERM while `wait` is waiting, `wait`'s status can represent **the `wait` command being interrupted**, not necessarily that the child finished. Therefore:

- Never assume every nonzero `wait` means the child died.
- Never clear PID tracking and forget the child right after the signal handler runs.
- Have a plan to ask the child to stop, wait/collect status, or hand ownership to a supervisor.

### Problem When `set -e` Is Enabled

If `wait "$child_pid"` returns nonzero where `errexit` applies, the script may exit before intended cleanup runs. Use `if wait ...; then ... else rc=$? ... fi` or explicit checks whenever a nonzero exit status is a valid possibility.

## 24. Example: Tracking One Child with Cooperative Stop

The minimal Bash pattern below manages **one script-created background child**. It demonstrates separating signal requests from post-`wait` status:

~~~bash
#!/usr/bin/env bash
set -u

child_pid=''
interrupted=0

on_term() {
  interrupted=143
  printf 'Parent received TERM, asking child to stop\n' >&2

  if [[ -n "$child_pid" ]]; then
    kill -TERM "$child_pid" 2> /dev/null || :
  fi
}

on_int() {
  interrupted=130
  printf 'Parent received INT\n' >&2

  if [[ -n "$child_pid" ]]; then
    kill -INT "$child_pid" 2> /dev/null || :
  fi
}

trap on_term TERM
trap on_int INT

# Child illustrates only a brief task.
bash -c 'sleep 2; printf "child done\n"' &
child_pid=$!

if wait "$child_pid"; then
  child_rc=0
else
  child_rc=$?
fi

# If wait was interrupted by a trap, the child may still exist.
if (( interrupted != 0 )); then
  printf 'Workflow requested to stop, rc=%s\n' "$interrupted" >&2
  exit "$interrupted"
fi

exit "$child_rc"
~~~

### Intentional Limitations

This example **is not yet a production supervisor**:

1. The `bash -c` child can spawn a `sleep` descendant. Sending TERM to the Bash child's PID does not guarantee all descendants stop.
2. When `wait` is interrupted by a signal, the pattern script can exit while descendants remain alive.
3. Terminal `SIGINT` may already have gone to the foreground process group, not just the parent Bash.
4. There is no hard deadline if the child ignores signals.
5. A race exists between saving the PID, signaling, and child termination.

For strict workloads, use a supervisor with explicit **process ownership/group/cgroup, deadlines, escalation, and reaping**. Never copy this code to manage complex process trees without adding those pieces.

## 25. Temp Files and Cleanup on Stop

To avoid overwriting the output file directly, a script can write to a **temp file** in the same output directory:

~~~bash
#!/usr/bin/env bash
set -u

dest='./report.txt'
dest_dir=$(dirname -- "$dest")
tmp=''

cleanup() {
  local original_rc=$?
  trap - EXIT

  if [[ -n "$tmp" ]]; then
    rm -f -- "$tmp" || {
      printf 'Warning: could not delete temp %s\n' "$tmp" >&2
    }
  fi

  exit "$original_rc"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

tmp=$(mktemp "$dest_dir/.report.XXXXXXXX") || exit 1

if printf 'report completed\n' > "$tmp"; then
  :
else
  rc=$?
  printf 'Could not write temp: rc=%s\n' "$rc" >&2
  exit "$rc"
fi

# Validate further per format contract before publishing.
if mv -f -- "$tmp" "$dest"; then
  tmp=''
else
  rc=$?
  printf 'Could not publish output: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

The example creates/overwrites `report.txt` in the practice directory. **Do not run against real unbacked-up data files.**

### Why Place Temp in the Same Directory as the Destination?

When temp and destination sit on the **same filesystem**, a normal file rename can offer **atomic visibility**: readers see either the old version or the new version, never a half-written file.

However:

- `mv` semantics can vary across OSes/filesystems; across filesystems it can degrade to copy+delete, losing atomic rename.
- Atomic visibility **does not equal crash durability**. Surviving power loss may require flushing/fsyncing both the file and directory per OS/filesystem.
- With multiple writers, concurrency control is still required: a successful rename can overwrite another writer's output.
- Symlinks, ownership, ACLs, antivirus, and network filesystems can behave differently on Windows/WSL.
- If the script receives a signal in the window between `mv` and `tmp=''`, cleanup might try deleting the already-moved temp name; `rm -f` on the exact path normally will not touch the destination, yet audit carefully in complex designs.

## 26. Why Not Write Directly to the Output File?

Risky example:

~~~bash
some-producer > './report.json'
~~~

The `>` redirection can truncate/create the destination file **before the producer finishes**. If the producer fails or is killed mid-way, another program may read an incomplete JSON file.

Better design:

~~~text
Create private temp
    ↓
Producer writes to temp
    ↓
Check producer exit status
    ↓
Validate format/schema on temp
    ↓
Flush per durability requirements (if any)
    ↓
Atomic rename/publish output
    ↓
Clean remaining temp
~~~

Never "mark success" before the result is **validated and published**. When handling JSON, CSV, or backups, use a real format parser rather than checking only the filename extension.

### If the Producer Is a Pipeline

~~~bash
set -o pipefail

if producer | validator > "$tmp"; then
  :
else
  rc=$?
  printf 'Pipeline failed: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

`pipefail` prevents a failing producer from being masked by a final validator returning 0 in Bash, yet **does not itself ensure** file correctness or cleanup on SIGKILL.

## 27. Resource Ownership: Whoever Creates It Cleans It Up

An important design rule:

> **Never delete or signal a resource that the workflow cannot prove it owns.**

For instance, if creating a temp file via `mktemp`:

~~~bash
tmp=$(mktemp) || exit 1
~~~

the script should store the **exact returned path** and delete only that path, never scanning a shared directory by name pattern:

~~~bash
# Not recommended:
# rm -rf /tmp/my-job-*
~~~

Wildcards can match another workflow's files. `rm -rf` on externally controlled input also risks deleting wrong data.

Similarly, a script spawning a child process should keep that handle/PID and stop only that exact target. Never use `killall` by executable name when other sessions may be running.

### Cleanup Should Be Idempotent

A cleanup function is **idempotent** when calling it multiple times causes no unwanted effects:

~~~bash
cleanup_temp() {
  if [[ -n "${tmp:-}" ]]; then
    rm -f -- "$tmp" || :
    tmp=''
  fi
}
~~~

For other resources like locks, network sessions, or transactions, idempotency must be designed per the corresponding mechanism; adding `|| :` to ignore errors is not enough.

## 28. Locks and Stop Requests

A script may hold a lock to prevent two concurrent runs. If cancelled:

- Locks bound to a **file descriptor/process** may be reclaimed by the OS when the process dies, depending on lock type.
- Locks created via **directories/marker files** can leave remnants if the process receives SIGKILL.
- Deleting an unowned lock can allow two writers to run concurrently.

On Linux, `flock` can help manage FD/process locks; yet utilities, options, and semantics are not portable across all Unix/macOS/WSL systems.

If using `mkdir lockdir` as a primitive:

~~~bash
lock_dir='./.my-workflow.lock'

if mkdir -- "$lock_dir"; then
  printf 'Acquired lock per directory contract\n'
else
  printf 'Another workflow may hold the lock\n' >&2
fi
~~~

You need an **orphan-lock recovery mechanism**; never blindly run `rm -rf "$lock_dir"` on sight without verifying ownership. A marker lock file containing a PID **is insufficient** to prove process identity because PIDs can be reused.

## 29. Timeouts and Retries: Avoid Duplicating Side Effects

Suppose an HTTP request asks to create an invoice, yet the client times out before receiving the response. That **does not prove the server did not create the invoice**.

An unconditional retry can create duplicate records:

~~~text
Client sends object-creation request
    ↓
Server processed it
    ↓
Response lost / client timed out
    ↓
Client retries same request
    ↓
Risk of creating two objects
~~~

Good strategies:

1. Use an **idempotency key** if supported by the API.
2. Choose idempotent operations or transactional semantics.
3. Retry only errors classified as retryable.
4. Bound retry count, backoff, and total deadline.
5. Keep correlation IDs/logs for reconciliation.
6. For non-idempotent tasks, query/verify server state before retrying.

A timeout means **the caller did not receive a result within the limit**, not that **the operation definitely did not happen**.

## 30. Avoiding Zombie and Orphan Processes

On Unix-like systems:

- A **zombie process** is a child that finished, yet the parent has not collected its exit status via an appropriate wait call; it executes no more commands.
- An **orphan process** is one whose original parent exited and may be adopted by another manager process per the OS.
- A **running descendant** is a child/grandchild still working after the parent shell exits.

These states differ. Do not "kill a zombie" like a running process; the parent must **reap** the child or the process manager must handle its lifecycle.

A script launching multiple background jobs:

~~~bash
pids=()

for n in 1 2 3; do
  sleep "$n" &
  pids+=("$!")
done

failed=0

for pid in "${pids[@]}"; do
  if wait "$pid"; then
    :
  else
    rc=$?
    printf 'Child %s failed: %s\n' "$pid" "$rc" >&2
    failed=1
  fi
done

exit "$failed"
~~~

This is a small example with safe `sleep` commands. When signals can arrive during the `wait` loop, add a policy to stop all children; the snippet above illustrates only **collecting statuses on normal exit**, not a full supervisor.

## 31. Logging Stop State and Exit Codes

For diagnostics, a workflow should record:

- Start time, stop-request time, and completion time.
- Task ID, process owner, and child PIDs where valid.
- Cause: normal completion, user interrupt, supervisor TERM, deadline, native failure.
- Grace period granted and whether escalation occurred.
- Per-step statuses and final exit code.
- Whether temp files/locks were cleaned or cleanup errored.
- Which system is the authoritative source confirming output/transactions committed.

Never log full command lines if they hold secrets, tokens, or sensitive info. Apply appropriate **retention** and distinguish wall timestamps from monotonic durations.

Example Bash helper:

~~~bash
log_event() {
  local level=$1
  shift

  printf '[%s] %s\n' "$level" "$*" >&2
}

log_event INFO 'Starting verification'
log_event WARN 'Approaching deadline'
log_event ERROR 'Producer returned code 7'
~~~

Above is simple logging; production can use JSON structured logs/trace IDs, yet never print logs to stdout if stdout carries pipeline data.

## 32. PowerShell: `try/finally` and Controlled Cleanup

In PowerShell, `try { ... } finally { ... }` cleans up resources when leaving the block along execution paths supported by the engine:

~~~powershell
$tempFile = Join-Path -Path ([System.IO.Path]::GetTempPath()) -ChildPath ("demo-" + [guid]::NewGuid().ToString('N') + '.txt')

try {
    'temporary data' | Set-Content -LiteralPath $tempFile -ErrorAction Stop
    $content = Get-Content -LiteralPath $tempFile -Raw -ErrorAction Stop
    Write-Output $content
}
finally {
    if (Test-Path -LiteralPath $tempFile) {
        Remove-Item -LiteralPath $tempFile -Force -ErrorAction SilentlyContinue
    }
}
~~~

- `try` holds the main operation.
- `finally` attempts cleanup upon leaving the block.
- `-LiteralPath` avoids treating special path characters as wildcards.
- `-ErrorAction Stop` turns many cmdlet errors into terminating errors.
- Random filenames are illustrative; sensitive data needs ACLs and proper storage locations.

**Limitation:** `finally` is not guaranteed to run on forced process termination, host death, or power loss. Cleanup throwing a new exception can mask the original error; record both causes when critical.

## 33. PowerShell `Wait-Job -Timeout` Only Limits Waiting

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 20
    'finished'
}

try {
    $done = Wait-Job -Job $job -Timeout 2

    if ($null -eq $done) {
        Write-Warning 'Job did not finish within wait timeout'
        Stop-Job -Job $job
        Wait-Job -Job $job | Out-Null
    }

    $result = Receive-Job -Job $job
    Write-Output $result
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
~~~

`Wait-Job -Timeout 2` limits **how long the caller waits**; it does not cancel the job itself. `Stop-Job` is a separate request; not every job type or native descendant responds immediately.

### A Job Is Not an Entire Process Tree

If a job launches an external executable, stopping the job **does not guarantee all child processes stopped cleanly**. Track their owner and lifecycle separately. `Remove-Job` removes the job from the manager, not a universal kill command.

Never run `Get-Job | Stop-Job` when jobs from other workflows share the session; manage only the exact objects you own.

## 34. PowerShell `Start-Process` and Process Timeouts

`Start-Process -PassThru` returns a `System.Diagnostics.Process` object:

~~~powershell
$pwshExe = (Get-Command -Name 'pwsh' -CommandType Application -ErrorAction Stop).Source
$process = Start-Process -FilePath $pwshExe -ArgumentList '-NoProfile', '-NonInteractive', '-Command', 'Start-Sleep -Seconds 30' -PassThru -ErrorAction Stop

try {
    $finished = $process.WaitForExit(2000)

    if (-not $finished) {
        Write-Warning 'Exceeded 2-second wait timeout'

        # Forces exact created process, not a graceful stop.
        $process.Kill()

        if (-not $process.WaitForExit(2000)) {
            throw 'Could not confirm process terminated'
        }

        throw [System.TimeoutException]::new('Native process timed out')
    }

    if ($process.ExitCode -ne 0) {
        throw "Native process failed: $($process.ExitCode)"
    }
}
finally {
    $process.Dispose()
}
~~~

`.WaitForExit(2000)` takes a timeout in **milliseconds** and returns a Boolean indicating whether it exited in time. The example runs only when `pwsh` is available.

**Warnings:**

- `.Kill()` is forceful; it does not guarantee the app gets a soft-cleanup chance.
- Killing one process does not always kill all descendants.
- `Dispose()` frees the caller's handle; it does not stop a living process.
- `Start-Process -ArgumentList` has specific quoting/argv rules; test complex arguments on the target OS/PowerShell.
- If Kill/WaitForExit errors, report that the resource is unconfirmed stopped.
- Windows PowerShell 5.1 runs on .NET Framework, so newer API overloads like `Kill(entireProcessTree)` are not guaranteed.

If the app supports a shutdown API, service stop, IPC cancel, or dedicated graceful interface, use it **before** forcing.

## 35. Windows and POSIX Differ on Signals

Windows has process termination APIs, console control events, and service control, not the POSIX signal model. Hence `Stop-Process` on Windows **is not a full translation** of Unix `kill -TERM`.

| Need | Unix-like/Bash | Windows/PowerShell |
| --- | --- | --- |
| Interactive interrupt | `SIGINT` to foreground process group | Console Ctrl+C and host-specific handling |
| Soft stop | `SIGTERM` if app supports | Service control, app cancel API, cooperative flag |
| Forced stop | `SIGKILL` | Process termination / `Stop-Process` |
| Cleanup | `trap EXIT`/signal traps | `try/finally`, disposal, cancellation |
| Job timeout | Supervisor / GNU `timeout` | `Wait-Job -Timeout` limits wait only |
| Process timeout | External supervisor | `WaitForExit(timeoutMs)` |
| Track job | Bash job/process PID | PowerShell `Job` objects |
| Track process | PID and `wait` | Process object/`ExitCode` |

**PowerShell Jobs** differ from OS **Windows Job Objects**. Windows Job Objects manage process groups and resources by separate mechanics; never assume PowerShell `Start-Job` automatically enforces the same policies.

Never use broad `Stop-Process -Name ...` for cleanup; manage only known, owned processes/PIDs.

## 36. Cooperative Cancellation with Cancellation Tokens in PowerShell/.NET

`CancellationTokenSource` is a **cooperative cancellation** mechanism, not a process-killing command:

~~~powershell
$cts = [System.Threading.CancellationTokenSource]::new()

try {
    $cts.CancelAfter([TimeSpan]::FromSeconds(2))

    foreach ($item in 1..10) {
        # Check at the boundary of each unit of work.
        $cts.Token.ThrowIfCancellationRequested()

        Write-Output "Processing $item"
        Start-Sleep -Milliseconds 300
    }
}
catch [System.OperationCanceledException] {
    Write-Warning 'Received cancellation request per deadline'
}
finally {
    $cts.Dispose()
}
~~~

When the deadline expires, the token is marked cancelled; code detects it **at the next check**. If a script is blocked inside a native executable or I/O call not observing the token, the cancellation request **does not interrupt it immediately**.

To make this mechanism useful:

1. Stop accepting new tasks.
2. Check the token at safe points.
3. Report **cancelled** instead of success if unfinished.
4. Clean/close resources within time limits.
5. Propagate status to the caller via exception/result object.

Never catch `OperationCanceledException` and quietly return a "success" outcome to CI.

## 37. Ctrl+C and `finally` Limits in PowerShell

In a PowerShell terminal, Ctrl+C usually requests stopping the current pipeline. Actual behavior depends on the **host**, running native executables, remoting, console control, and PowerShell version.

Never claim that:

- Every Ctrl+C raises an exception caught by `catch`.
- Every `finally` definitely finishes after Ctrl+C.
- `Stop-Job` always cleanly stops the process tree.
- Windows has `SIGTERM` identical to POSIX.
- `Stop-Process` always gives the app a chance to flush data.

**Design approach:** clean up along executable code paths while keeping **post-crash recovery** for stale temp files/locks/partial output.

For Windows services, use service control or the app's stop mechanism; never rely on console Ctrl+C from a terminal that does not own the service.

## 38. CI, Containers, and PID 1

In CI or container orchestrators, the manager may send a soft stop request first and then force kill after a grace period. Signal behavior, deadlines, and descendant management depend on runtime/configuration.

Common pitfalls:

- A shell wrapper at PID 1 has different responsibilities from an interactive shell; Linux handles certain signals for PID 1 under special rules.
- If the wrapper fails to forward signals, the main app may never receive stop requests.
- If the script uses `exec`, Bash is replaced by the app; Bash can no longer run post-processing like a shell supervisor after the app exits.
- Without child reaping, exited processes can leave zombies.
- When the supervisor's grace period expires, processes may be killed without trap cleanup.

### Single Main Application Model

~~~bash
#!/usr/bin/env bash

# Finish setting up environment, then hand execution to main program.
exec some-application --config '/app/config.json'
~~~

`some-application` is a placeholder; replace with a real executable in real applications.

When managing **multiple processes**, use a dedicated init/supervisor or a launcher verified for **signal forwarding, waiting/reaping, and deadline escalation**, rather than adding a few trap lines hoping all descendants stop.

**External system deadlines are a higher-priority cap**: internal Bash/PowerShell timeouts cannot force CI or an orchestrator to extend its own limit.

## 39. Stopping Mid-Workflow and Commit Points

A report-export workflow may look like:

~~~text
Fetch data → Process → Write report.tmp → Validate → Rename to report.json
~~~

If stopped:

| Stage | Strategy |
| --- | --- |
| Before fetch | Do not publish result |
| During request | Cancel via API if available; timeout does not prove server did not process |
| Computing | Do not report success when only partially finished |
| Writing temp | Never overwrite destination file; clean up temp/recover |
| After validate, before rename | Consider retrying commit per contract |
| After rename | New output is visible; may need to sync logs/checkpoints |
| After SIGKILL/power loss | Restart must detect orphan temp/locks |

### Atomic File Rename Differs from Distributed Transactions

Renaming a file on a supporting filesystem can provide **atomic visibility**, yet does not make **database + API + multiple files** commit atomically together. Multi-system workflows require transactions, outbox/sagas, idempotency, and reconciliation per business requirements.

## 40. Integrated Bash Example: Deadlines, Temp Files, and Intact Output

Sample script using GNU `timeout` to safely supervise a producer, check status, and publish output only on completion.

~~~bash
#!/usr/bin/env bash
set -u

if (( $# != 1 )); then
  printf 'Usage: %s OUTPUT_PATH\n' "$0" >&2
  exit 2
fi

output=$1
output_dir=$(dirname -- "$output")
tmp=''

cleanup() {
  local rc=$?
  trap - EXIT

  if [[ -n "$tmp" ]]; then
    rm -f -- "$tmp" || {
      printf 'Warning: could not delete %s\n' "$tmp" >&2
    }
  fi

  exit "$rc"
}

trap cleanup EXIT
trap 'printf "INT: stopping\n" >&2; exit 130' INT
trap 'printf "TERM: stopping\n" >&2; exit 143' TERM

if ! command -v timeout > /dev/null 2>&1; then
  printf 'Requires GNU timeout or a suitable supervisor\n' >&2
  exit 127
fi

# output_dir must be a chosen and controlled directory.
tmp=$(mktemp "$output_dir/.report.XXXXXXXX") || exit 1

# Simulated producer; uses zero external data.
if timeout -s TERM -k 2s 5s bash -c '
  printf "item,value\n"
  printf "A,1\n"
  sleep 1
  printf "B,2\n"
' > "$tmp"; then
  :
else
  rc=$?
  printf 'Producer failed: rc=%s\n' "$rc" >&2
  exit "$rc"
fi

if [[ ! -s "$tmp" ]]; then
  printf 'Empty output\n' >&2
  exit 3
fi

# Real apps must validate actual CSV/schema here.
if mv -f -- "$tmp" "$output"; then
  tmp=''
  printf 'Published: %s\n' "$output" >&2
else
  rc=$?
  printf 'Rename failed: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Run only inside a study directory, e.g., after saving the script:

~~~bash
bash ./safe-report.sh './report-demo.csv'
rc=$?
printf 'workflow rc=%s\n' "$rc"
~~~

**Warning:** `mv -f` can overwrite the destination file; never run against unbacked-up real data.

### What the Example Demonstrates

- Producer is supervised with GNU `timeout`'s deadline and grace period.
- Producer's exit status is checked before commit.
- Destination file is never partially overwritten directly.
- Temp file is created in the output directory, favoring same-filesystem rename.
- `EXIT` trap attempts cleanup; INT/TERM handlers return stop-indicating codes.
- Never kills by program name or unmanaged PIDs.
- Logs go to stderr, avoiding mixing with output data.

### Limits to Address in Production

- `SIGKILL`/power loss prevents traps from running.
- Only checks `-s`, lacking real CSV/schema validation.
- Rename alone does not ensure fsync/crash durability.
- Total workflow duration can exceed 5 seconds due to validation/rename/cleanup.
- Descendants that daemonize/detach process groups can escape simple supervision.
- Multiple writers, symlinks, untrusted directories, or network filesystems require extra guards.

## 41. Testing Strategy for Safe Shutdown

Testing shutdown only on the happy path is insufficient. A script can pass hundreds of times normally and then corrupt data when interrupted at just the wrong instant.

Separate test groups:

| Group | Simulated Condition | Expectation |
| --- | --- | --- |
| Normal completion | Producer finishes before deadline | Valid output, status 0, temp cleaned |
| Command failure | Producer returns nonzero status | Partial output unpublished; error code reported |
| Soft timeout | Producer exceeds deadline, gets TERM | Cancel requested; timeout status per contract |
| Uncooperative | Producer ignores TERM | Supervisor escalates after finite grace period |
| User interrupt | Ctrl+C in test terminal | No new work started; best-effort cleanup |
| Temp creation error | Unwritable test directory | Fails early; old output untouched |
| Rename/commit error | Unsuitable destination/mocked policy | Never reports success; preserves cause |
| Multiple writers | Two script runs target same destination | Clear locking/concurrency policy |
| Shutdown mid-write | Incomplete temp data exists | Main output stays consistent |
| Simulated SIGKILL/crash | Test runner kills only its own process | Never rely on traps; verify next-run recovery |

### Simulating Timeouts Without Side Effects

In a GNU timeout environment:

~~~bash
if timeout -k 1s 1s sleep 10; then
  printf 'Did not time out\n'
else
  rc=$?
  printf 'Terminated on limit/error: %s\n' "$rc" >&2
fi
~~~

With default GNU timeout, code is normally `124` on expiry; never confuse with a command returning `124` itself without additional telemetry.

### Simulating TERM with an Independent Test Shell

**Illustrative example only:**

~~~bash
bash -c '
  trap '\''printf "child received TERM\n" >&2; exit 143'\'' TERM
  while :; do sleep 1; done
' &
test_pid=$!

# Signal only the process just created:
kill -TERM "$test_pid"

if wait "$test_pid"; then
  printf 'Child status 0\n'
else
  rc=$?
  printf 'Child status %s\n' "$rc"
fi
~~~

Mind the race if the child has not yet registered its trap and the shell is waiting on `sleep`. Automated tests should use synchronization/handshakes rather than relying on a few milliseconds of `sleep`.

### Tests Must Isolate Resources

- Use a **private** sandbox directory and output file per test.
- Never signal by process name or external PIDs.
- If a test uses long deadlines, the test's supervisor must also have a timeout.
- Never simulate crashes by stopping critical machine processes.
- Tests must clean up strictly the processes/files **the test created**.
- If hard kills cannot be tested safely yet, explicitly note the testing boundary instead of claiming verified coverage.

## 42. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `trap EXIT` did not run after `kill -9` | SIGKILL cannot be caught | Require recovery/atomic output; never depend on traps |
| Ctrl+C stopped command yet shell missed expected trap | Signal hit foreground process group; different shell context | Inspect actual TTY/process group and host |
| `trap "echo $?" EXIT` prints wrong status | Variable expanded at registration time | Use single quotes; save `$?` at top of handler |
| Cleanup loses original error code | Final cleanup command or `exit` overwrote status | Save original status; define clear error-return policy |
| Logging/cleanup runs repeatedly | Overwritten/re-entrant traps or multiple cleanup sources | Single cleanup owner, idempotent, clear trap when needed |
| Sent TERM yet child did not stop | Child ignores TERM or is blocked | Finite grace period, supervisor escalation |
| Parent exits yet descendants keep running | Signaled only one wrapper PID | Intentionally manage process tree/group/cgroup |
| `kill -0 PID` returns 0 yet wrong process | PID reused or identity unverified | Hold handles and verify metadata/process identity |
| `kill -TERM -- "-$pgid"` stopped another shell | PGID did not belong to workflow's private group | Never kill uncreated/unverified groups |
| `wait` returns nonzero even though child may live | Wait interrupted by signal/trap | Explicitly inspect and manage child state |
| `timeout` missing on macOS | GNU timeout not present by default | Check tooling; use OS-appropriate supervisor/options |
| `timeout 5s cmd1 \| cmd2` does not bound whole pipeline | Supervises only one side | Supervise the entire pipeline/workload |
| `timeout` reports 124 yet command can return 124 | Timeout code is not always uniquely distinguishable | Add telemetry/non-colliding code contract |
| `--preserve-status` lost 124 | Changed GNU timeout's status policy | Understand option and update classification |
| Temp left after crash | SIGKILL/power loss skipped cleanup | Recovery and retention policies |
| Output truncated | Written directly with `> dest` before commit | Temp + validate + rename where suitable |
| Rename succeeded yet data lost on power loss | Atomic visibility is not durability | Consider fsync per filesystem/OS |
| Retries create duplicate records | Timeout does not prove server did nothing | Idempotency keys/reconciliation |
| `Wait-Job -Timeout` expired yet job still running | Timeout applies only to waiting | Actively `Stop-Job`/clean up exact job |
| `Stop-Job` did not stop native descendants | Job lifecycle differs from process tree | Manage native processes separately |
| `Start-Process` does not work with `Receive-Job` | Process object differs from PowerShell Job | Use process methods and `ExitCode` |
| PowerShell `finally` could not save after process kill | Process can no longer execute code | Design persistent recovery |
| Container does not receive TERM | Wrapper/PID 1/forwarding misconfigured | Use `exec` where suitable or init/supervisor |
| Cleanup deleted wrong file | Uncontrolled wildcard/path | Clean only created and owner-recorded resources |

## 43. Exercises with Answers

### Exercise 1 — Soft Stop vs. Forced Stop?

**Question:** How do `SIGTERM` and `SIGKILL` differ?

**Answer:** TERM is normally a stop request a process can catch/handle to clean up. KILL asks the OS to force termination and cannot be caught/ignored; `trap EXIT` gets no chance to run in the killed process.

### Exercise 2 — Exit Status and Signals

**Question:** Does exit status `143` definitely prove the process received SIGTERM?

**Answer:** No. On Linux it often follows the 128+15 convention, yet a script can call `exit 143` itself. Determining the source requires combining supervisor info, statuses, and logs.

### Exercise 3 — `EXIT` Trap

~~~bash
trap 'printf "cleanup\n" >&2' EXIT
~~~

**Question:** Does it run after `SIGKILL`?

**Answer:** No. `SIGKILL` prevents Bash from running actions inside the killed process. Recovery for leftover resources is required.

### Exercise 4 — Expanding `$?`

~~~bash
trap "echo $?" EXIT
~~~

**Question:** Why can this print an old status?

**Answer:** Because `$?` is expanded when the `trap` line executes. Use single quotes to defer, and save status first inside the handler.

### Exercise 5 — GNU Timeout with Grace Period

**Requirement:** Allow the command at most 20 seconds before TERM, plus 3 seconds before KILL if it still has not stopped.

**Answer:**

~~~bash
timeout -s TERM -k 3s 20s some-command
~~~

`some-command` is a placeholder. Follows the GNU coreutils contract; do not assume portable across all OSes.

### Exercise 6 — `timeout` Returning 124

**Question:** Can you classify 124 as timeout in every program and every `timeout` version?

**Answer:** No. Default GNU timeout uses 124 on expiry, yet the command itself might return 124, `--preserve-status` alters return behavior, and other implementations may differ.

### Exercise 7 — `wait` with a Child PID

~~~bash
sleep 1 &
pid=$!
wait "$pid"
rc=$?
~~~

**Question:** What is being tracked?

**Answer:** The shell saves the PID associated with the newly created background command and uses `wait` to wait/collect the child's status per Bash rules. If a signal interrupts `wait`, check whether the child is still running.

### Exercise 8 — `kill -0`

**Question:** Does `kill -0 1234` returning 0 prove PID 1234 is still the original child?

**Answer:** No. It mainly checks existence/permissions; PIDs can be reused. Manage identity/ownership from creation time.

### Exercise 9 — Process Groups

**Question:** Why avoid `kill -TERM 0` in general cleanup?

**Answer:** It can target the caller's process group, including processes outside the resources the script is authorized to stop. Signal only a dedicated group you created and verified.

### Exercise 10 — Temp Files and Atomic Rename

**Question:** What does writing to a temp file in the same directory and renaming accomplish?

**Answer:** On supporting filesystems, it prevents readers from seeing a half-written destination file and provides atomic visibility. It does not automatically provide crash durability, prevent concurrent writers, or create cross-system transactions.

### Exercise 11 — Retry After Timeout

**Scenario:** A client sends an invoice-creation request and times out. Should it resend immediately?

**Answer:** Not by default. The server may have created the invoice. Use idempotency keys, state checks, or suitable retry rules to avoid duplicate side effects.

### Exercise 12 — PowerShell `Wait-Job -Timeout`

**Question:** Does this command cancel the job?

~~~powershell
Wait-Job -Job $job -Timeout 5
~~~

**Answer:** No. It only bounds how long the caller waits. Decide whether to `Stop-Job` that exact job or continue per policy.

### Exercise 13 — PowerShell Process Timeout

**Requirement:** Check whether a process object `$process` exits within 2 seconds.

**Answer:**

~~~powershell
$finished = $process.WaitForExit(2000)

if (-not $finished) {
    Write-Warning 'Timeout waiting for process'
}
~~~

Do not auto-kill if the requirement asks only to **check**. If killing is needed, operate strictly on workflow-owned processes and understand it can be a forced stop.

### Exercise 14 — `Stop-Job` and `Stop-Process`

**Question:** Do the two commands act on the same object/semantics?

**Answer:** No. One acts on PowerShell jobs, the other on OS processes. Jobs are not process trees; never use a job ID as a PID.

### Exercise 15 — PowerShell `finally`

**Question:** Is it guaranteed to run after Windows forcefully terminates the process?

**Answer:** No. Once the process can no longer execute code, `finally` cannot guarantee cleanup. Persistent recovery is required.

### Exercise 16 — PID 1 in a Container

**Question:** When should `exec some-app` be used in a Bash entrypoint?

**Answer:** Suitable when the script only sets up the environment and hands off to **one main application**, needing no Bash post-processing/cleanup after the app exits. If multiple children and lifecycle management are needed, use an init/supervisor or launcher with an explicit policy.

### Exercise 17 — Result After a Signal

**Requirement:** A script is cancelled mid-way while writing a report. Should you log "SUCCESS" just because cleanup ran?

**Answer:** No. Cleanup finishes resource post-processing, not proof the report was validated and committed. Return cancelled/failed unless business work genuinely finished and can be proven.

### Exercise 18 — Choosing Deadlines

**Scenario:** CI deadline is 60 seconds; a single request can take 30 seconds, with three retries.

**Answer:** Allocate the **total time budget** and bound retries/backoff. Never let three 30-second attempts plus cleanup exceed 60 seconds hoping CI extends time. Set smaller per-operation timeouts and check remaining budget.

## 44. Shutdown and Deadline Design Checklist

- [ ] I identified the **stop cause**: normal, INT, TERM, error, deadline, or external supervisor.
- [ ] I know which process/script owns each child PID, temp file, lock, socket, and job.
- [ ] I separated **graceful cancel** from **forceful termination**.
- [ ] I know SIGKILL/SIGSTOP cannot be caught by `trap`.
- [ ] I do not treat `trap EXIT`/PowerShell `finally` as guarantees when the host dies.
- [ ] I registered traps with proper quoting and saved the original exit status before cleanup.
- [ ] I avoided overwriting multiple `EXIT` traps without a single cleanup coordinator.
- [ ] Cleanup functions touch only resources created by the workflow itself.
- [ ] I avoided `killall`/`pkill` or broad `Stop-Process -Name` inside cleanup.
- [ ] I avoided negative PGIDs/`kill 0` without creating and verifying a private process group.
- [ ] I know `kill -0` does not prove absolute process identity.
- [ ] I `wait` on tracked children and understand `wait` can be interrupted by signals.
- [ ] I set deadlines on every blocking step plus a **total time budget**.
- [ ] Grace periods are finite; escalation happens only when policy permits.
- [ ] I know the actual `timeout` implementation and its return codes.
- [ ] I do not confuse `--preserve-status`/code 124 with absolute proof of timeout.
- [ ] I do not expect `pipefail` or `set -e` to handle all signal-handler errors automatically.
- [ ] I write to a temp file and validate/commit when partial output must be avoided.
- [ ] I distinguished atomic visibility from crash durability.
- [ ] I have recovery when SIGKILL/power loss leaves temp files/locks behind.
- [ ] I use retries with idempotency rather than assuming a timeout means "the server did nothing."
- [ ] I checked versions/capabilities of GNU timeout, macOS, and WSL.
- [ ] I know PowerShell `Wait-Job -Timeout` does not stop the job itself.
- [ ] I distinguished PowerShell Jobs, Windows Job Objects, and OS Processes.
- [ ] I know `.Kill()`/`Stop-Process` can be forceful without guaranteeing cleanup.
- [ ] I avoided debug/logs that leak secrets/tokens.
- [ ] I test signals/kills solely inside a sandbox with self-created processes.
- [ ] I have tests for success, error, timeout, TERM, uncooperative child, crash/restart, and concurrent writers.

## 45. Takeaways

**Safe shutdown is a multi-step protocol**, not a single `kill` command. When a stop request arrives or a time limit expires, a workflow should **stop creating new work**, notify managed workers, grant a **bounded grace period**, monitor status, and force-stop only eligible processes if policy allows. Distinguish signals, exit codes, PIDs, process groups, per-step timeouts, and whole-workflow deadlines.

In Bash, `trap` reacts to `INT`/`TERM` and cleans up via `EXIT` on shell-handled paths, yet **`SIGKILL`, crashes, and power loss prevent cleanup from running**. `wait` collects child status, while GNU `timeout -s TERM -k ...` provides time-bounding with escalation per the GNU contract. Never blindly kill unmanaged process groups or PIDs; understand signal forwarding, process trees, and post-cancellation states.

In PowerShell, `try/finally`, `Wait-Job -Timeout`, `Stop-Job`, `Start-Process`, and `WaitForExit(timeoutMs)` address different parts of the lifecycle. **A single wait timeout does not automatically cancel**; `Stop-Job` does not automatically manage all native descendants, and `.Kill()` can be forceful without cleanup. Windows also has no exact equivalent to POSIX `SIGTERM`.

Reliability equally depends on **data consistency**: write temp, validate, publish at clear commit points, inspect error codes, make retries idempotent, and provide post-crash recovery. Good automation must answer: **what work is running, who has authority to stop it, which deadlines apply, whether results committed, what resources remain on stop, and how the next run recovers**.
