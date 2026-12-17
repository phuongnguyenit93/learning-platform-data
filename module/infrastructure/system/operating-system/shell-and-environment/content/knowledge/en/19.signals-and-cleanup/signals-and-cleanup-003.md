# Distinguishing Sending a Signal from Ensuring a Process Has Stopped

A deployment script calls `kill -TERM 12345` and gets exit code `0`. So has the process **stopped** yet? **Not necessarily.** The `kill` command usually only confirms that the signal-sending request was accepted by the operating system at that moment. The process may need time to clean up, handle or ignore the signal on its own, be stuck waiting on I/O, have died yet remain in a *zombie* state, or have just been restarted by a service manager under a different PID.

This lesson belongs to the **Signals and Cleanup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The focus is on process control via Bash/POSIX shell, signals, exit codes, pipelines, traps, and cleanup, while also distinguishing mechanisms on PowerShell/Windows. The goal is for you to build **safe, time-bounded, verifiable** automation instead of assuming that sending a stop command equates to stopping completely.

> **Distinguish three questions:** (1) **Was the signal sent/accepted?** (2) **Has that specific process terminated?** (3) **Has the entire job or service actually stopped and released its resources?** The three answers do not necessarily appear at the same time.

## 1. A Signal Is a Request; Process State Is the Outcome

On Unix/Linux, a *signal* is an asynchronous notification mechanism sent to a process or process group. `kill` is the name of an interface to **send a signal**, which does not mean every `kill` invocation is an "instant kill" action.

```bash
kill -TERM "$pid"
```

If the command returns `0`, you typically know **the kernel accepted the request to send SIGTERM** to the chosen target at call time. You do **not** know for certain whether the application's handler finished running, resources were cleaned up, or the process has terminated.

### 1.1. Timeline to Distinguish

```text
Orchestration script            Kernel/target process
      |                                    |
      | --- kill -TERM PID --------------> |
      | <--- kill command returns 0 ------ |
      |                                    | receives/waits to handle signal
      |                                    | stops accepting new work (if implemented)
      |                                    | closes connections, flushes, cleans files
      |                                    | exits or does not exit
      | ---------------- wait/observe ---> |
      | <--- confirm exit/status --------- |
      |                                    |
      v                                    v
Decide whether to run next step      Has the work finished?
```

The interval between **sending a signal** and **process termination** can range from nearly zero to many seconds/minutes, or **never** if the program does not exit as you expect.

### 1.2. Three Levels of Confirmation

| Level | Question | Common Evidence | What Is Still Not Guaranteed |
| --- | --- | --- | --- |
| Request sent | Was the right target addressed, and did the system accept the request? | Exit code of `kill` or signal-sending API | Target has exited |
| Process terminated | Has the process instance exited? | Shell `wait` owning the child; process handle and wait API | Descendants/restarted service have all stopped |
| Service fully stopped | No longer accepting work and resources are ready? | Supervisor/service manager, health/readiness, connections, lock files, business state | Cannot be inferred from a single PID alone |

**In CI/CD:** Only start steps that delete directories, replace files, free ports, or release a new version when you have the **exact level of confirmation** that step requires. A successful SIGTERM send is not enough to assert a safe system state.

## 2. Easily Confused Process States

A Unix process can pass through several states. The labels below are a learning model; exact names in `ps` depend on the operating system:

| General State | Characteristics | Should It Be Considered "Fully Stopped"? |
| --- | --- | --- |
| Running/runnable | Executing or ready to run | No |
| Sleeping/waiting | Waiting on an event/I/O | No |
| Stopped (`SIGSTOP`, job control) | Paused, can resume via `SIGCONT` | **No**; has not exited |
| Terminating/shutting down | Received request and is cleaning up | **Not yet** |
| Zombie/defunct | Finished executing, yet parent has not collected status | Done running code, **but entry still needs reaping** |
| Reaped | Parent collected status; process entry freed | For that child instance: lifecycle is complete |

### 2.1. `SIGSTOP` Is Not Termination

```bash
kill -STOP "$pid"
```

`SIGSTOP` pauses a process via Unix mechanics; it does **not** tell it to release files or terminate. `SIGCONT` can let it resume execution:

```bash
kill -CONT "$pid"
```

Do not use `STOP` in place of `TERM` in a shutdown workflow. A stopped process can still hold connections, file descriptors, and other resources, making a service look "quiet" while not yet cleaned up.

### 2.2. Zombies Are a Special Case

When a child exits, the parent normally must call `wait` or an equivalent mechanism to collect its **exit status**. Before being reaped, the system may continue displaying the child in a zombie state (`Z` in some Linux tools).

- A zombie **no longer runs normal work**.
- A zombie may still have a PID and a process-table entry until reaped.
- Sending more `SIGKILL` to a zombie **does not fix the parent failing to collect its status**.
- The issue to fix is usually that the **parent/supervisor must reap**, not continuing to send stronger signals.

Thus, `ps` still showing a PID **does not always mean** the process is still running; conversely, a PID disappearing does not guarantee all descendants or the service have stopped.

## 3. Signals to Know Before Shutting Down

Signal names and numbers are platform-dependent; in scripts, use **meaningful names** when supported by the interface instead of memorizing a number not guaranteed across all Unix systems.

| Signal | What Is It Used For? | Can Be Caught/Ignored? | Implies Process Has Exited? |
| --- | --- | --- | --- |
| `SIGTERM` (`TERM`) | Request controlled termination | Many programs can catch or ignore it | No |
| `SIGINT` (`INT`) | Request interrupt (usually terminal Ctrl+C) | Can be handled/ignored per rules | No |
| `SIGHUP` (`HUP`) | Often linked to terminal close; some apps use for reload | Depends on program | No |
| `SIGQUIT` (`QUIT`) | Usually requests quit, may generate core dump | Depends on program | Not immediately |
| `SIGKILL` (`KILL`) | Asks kernel to force termination without letting app catch/ignore | **Cannot be caught or ignored** | Still does not prove instant termination |
| `SIGSTOP` (`STOP`) | Pause | **Cannot be caught or ignored** | No; only stopped |
| `SIGCONT` (`CONT`) | Allow resuming from stopped state | Has specific handling rules | No |
| Signal `0` | Check existence/permission to send signal; sends no real signal | Not applicable | No |

**Not every program supports SIGTERM as a graceful shutdown request.** If an application installs no handler, SIGTERM's default action on many systems is termination; if it has a handler, the app may close connections, save state, or delay. Either way, you must still verify the outcome rather than relying solely on `kill` returning `0`.

### 3.1. Why `kill -9` Is Not a "Stopped" Button

On Linux and many Unix systems, `-9` usually corresponds to `SIGKILL`:

```bash
kill -KILL "$pid"
```

SIGKILL cannot be caught by the application to run cleanup or be ignored, yet:

- The process may be in a kernel state where termination cannot finish immediately (e.g., waiting on uninterruptible I/O).
- The parent has not reaped it yet, so a zombie remains visible.
- The same PID can be **reused** later; you cannot assume a PID disappearing and reappearing is the same instance.
- Another process may be spawned by the supervisor **as a replacement**.
- Unflushed data or application-level cleanup may **never happen**.

Therefore, SIGKILL is an escalation measure when needed, **not a confirmation of stopping** nor the default choice for every task.

## 4. What Does `kill` Returning `0` Prove?

Common Bash/Linux syntax:

```bash
kill -TERM "$pid"
code=$?
printf 'Signal request status: %s\n' "$code"
```

When `code=0`, the signal-sending request was accepted according to the builtin/tool and OS behavior. If nonzero, the cause may be that the PID does not exist, insufficient permissions, invalid signal, or target-selection error.

**Important:** `code=0` **is not the exit status of the targeted process**, nor does it prove the process ran its TERM handler.

### 4.1. Beware of Time Gaps Between Commands

An orchestration pattern prone to races:

```bash
# Error-prone pattern:
if kill -0 "$pid" 2>/dev/null; then
  kill -TERM "$pid"
fi
```

Between the two calls, the process may have exited, or the PID may have vanished or been reused. Hence, pre-checking **does not grant ownership or lock the identity** of a PID.

When **you are the parent** directly launching a child, keep `$!` and use `wait` on **that exact child**. When orchestrating an external service, prefer a **service manager, process handle, or stable identification mechanism** rather than relying on disconnected PID checks.

## 5. `kill -0`: Checks Accessibility, Not "Health" or "Stopped"

`kill -0 PID` (signal 0) **does not send a terminating signal**. It checks whether the system sees the process/target and whether the caller has permission to send a signal under applicable rules.

```bash
if kill -0 "$pid" 2>/dev/null; then
  printf 'PID appears present and signalable\n'
else
  printf 'PID absent or inaccessible (needs diagnosis)\n' >&2
fi
```

Results must be read carefully:

- Returns `0`: a matching target exists and the permission check passed **at that exact moment**; does not prove the process is working, not stopped, or not a zombie.
- Returns nonzero: the PID might not exist, or you might **lack permission** on that process. Do not collapse both possibilities into "the process is dead."
- Repeated checks do not verify the **exact process instance** if the PID is reused.
- A zombie process on some systems still has an entry and can cause `kill -0` to return success.
- If a service manager continuously restarts processes, the current PID does not suffice to prove **the service is down**.

### 5.1. Why a `while kill -0` Loop Is Not Perfect Proof

```bash
# Illustrates the idea; DO NOT use as a general confirmation algorithm:
# while kill -0 "$pid" 2>/dev/null; do
#   sleep 0.2
# done
```

This loop can **wait forever** if the target becomes an unreaped zombie, can mistakenly wait on a reused PID, and if it exits due to `EPERM`, it misinterprets that as the process having stopped. It also does not prove child processes or the service have shut down.

If you have the right to call `wait` for a **child managed by your shell**, `wait` is usually the far more accurate choice. If there is no parent–child relationship, you need a confirmation mechanism from **the managing entity** and a clear deadline.

## 6. `wait`: Wait on a Shell-Managed Child Instead of Only Sending Signals

When a script launches a background program:

```bash
sleep 15 &
child_pid=$!
```

`$!` in Bash/POSIX shell is usually the PID of the most recent asynchronous job/process per shell rules. In the case of **a single simple external command** like `sleep 15 &`, that is the PID of the shell-managed child process.

Then `wait "$child_pid"` tells the shell to wait for the child to **terminate** and collect the completion status stored by the shell for that child.

### 6.1. Safe Example: Send TERM Only to a Newly Created Child

Runs entirely inside a **child Bash process**, using no externally supplied PIDs:

```bash
bash -c '
  sleep 15 &
  child_pid=$!

  printf "Started demo child PID=%s\n" "$child_pid"

  # Send TERM only to the child created on the line above.
  if kill -TERM "$child_pid"; then
    printf "TERM request accepted\n"
  else
    send_status=$?
    printf "Could not send TERM\n" >&2
  fi

  # This is where we actually wait for child termination/status collection:
  if wait "$child_pid"; then
    child_status=0
  else
    child_status=$?
  fi

  printf "Child finished; exit status=%s\n" "$child_status"
'
```

Explanation:

1. `sleep 15 &` creates a demo child. It affects no other user applications.
2. `child_pid=$!` holds the created child's PID.
3. `kill -TERM` sends the request and may return success **before** the child actually terminates.
4. `wait "$child_pid"` instructs the shell to wait for its managed child; if waiting completes normally, the child's status is returned.
5. When a child is terminated by a signal, the reported code is usually nonzero, and in many shells is **greater than 128**. Do not assume `143` is invariant across all Unix systems.

**Important:** If the `wait` command itself is **interrupted because the shell receives a trapped signal**, it may return a code greater than 128 **before the child terminates**. Therefore, in scripts with signal handlers, do not assume "`wait` returned nonzero so the child definitely exited" without handling the **interrupted wait** case.

### 6.2. `kill` Succeeded, `wait` Nonzero: Which Step Failed?

```bash
kill -TERM "$child_pid"
send_status=$?

wait "$child_pid"
child_status=$?
```

The two codes are distinct:

- `send_status` belongs to **the signal-sending command**.
- `child_status` belongs to **waiting/collecting the child's status**, or a `wait` error if the target is invalid/unwaitable or `wait` was interrupted.

A child that receives TERM and exits from the signal can return a nonzero status as the **expected shutdown outcome**, not necessarily a failed stop. Conversely, an application may catch TERM, clean up successfully, and exit `0` itself.

Thus, **"has terminated" and "exited successfully per business contract" are two separate criteria.** Define each criterion explicitly in CI jobs.

## 7. `wait` Only Waits for Children Within the Shell's Scope

A common misconception:

```bash
wait 12345
```

This command is **not** a global tool for waiting on any arbitrary PID on the system. The shell's `wait` builtin primarily works on **children/jobs managed by that shell itself**, using information the shell tracks.

If the PID belongs to:

- A service managed by systemd or launchd;
- An application opened by another terminal;
- A process created by another shell;
- A PID just fetched with `pgrep`;

then `wait "$pid"` in the current shell may return an error like "not a child of this shell" or code `127` per shell semantics. It **does not** become proof that the external process has stopped.

### 7.1. You Cannot "Adopt" Another Shell's Child Merely by Knowing Its PID

```text
Shell A ---spawn---> Child P
   |
   +-- wait(P): has mechanism to wait on its own child

Shell B ----------- knows PID P via file/log
   |
   +-- wait(P): does not own Shell A's child relationship
```

Shell B may be permitted to send signals to P, yet **permission to signal differs from the ability/authority to wait on a child**. For external services, use a service manager, an appropriate process handle, or a dedicated shutdown protocol.

### 7.2. `wait` Is Not Always a Single-Meaning Status Probe

Even within the same shell:

- The shell may have already collected the child's status before you called `wait`.
- An invalid PID/job or status no longer retained can make `wait` error out.
- `wait` can be interrupted by a **signal handler**.
- An application may spawn another subprocess and exit: waiting on the parent **does not prove every descendant has exited**.
- `wait` run with no arguments in Bash has different return-status rules than waiting on **one specific PID**.

Do not collapse those cases into a single branch meaning "once wait finishes, the whole service has stopped."

## 8. `wait`, Exit Codes, and Accurate CI Reporting

### 8.1. Do Not Equate Nonzero Return Codes with the Child Still Being Alive

Suppose a child intentionally exits with code `7`:

```bash
bash -c '
  bash -c "exit 7" &
  child_pid=$!

  if wait "$child_pid"; then
    printf "Child exited with success\n"
  else
    status=$?
    printf "Child exited or wait failed, status=%d\n" "$status"
  fi
'
```

When the child exits normally with code `7` and `wait` completes, the message shows code `7`. **The child has stopped running**, even though the status is nonzero. Thus, checking "status equals 0" only answers **whether the work succeeded**, not exclusively **whether termination occurred**.

When designing shutdown, record at least two facts:

| Fact | Meaning |
| --- | --- |
| Confirmed child instance terminated? | Requires `wait`/process handle completion or equivalent |
| Which exit code/signal? | Explains task outcome, errors, and retry policy |

A supervisor might treat exit code `143` (often seen after TERM) as an expected stop outcome, but that policy must be grounded in the **environment, runtime, and application contract**.

### 8.2. `wait` Without Arguments in Bash Is Not an Error Aggregator for All Jobs

```bash
bash -c '
  bash -c "exit 7" &
  bash -c "exit 0" &
  wait
  printf "wait-all status=%s\n" "$?"
'
```

In Bash, `wait` **with no arguments** waits for remaining waitable jobs and usually returns `0` after handling them, **not the largest error code or the OR of all children**. Therefore, "`wait` at the end of the script succeeded" **does not** prove every background job succeeded.

If you need each child's status, save individual PIDs and `wait` on **each PID**, capturing the code right after the call (and handling interrupted waits when traps are present).

### 8.3. `wait -n` Is Not Universal POSIX `sh`

Modern Bash provides `wait -n` to wait for the **next single job/child to finish** in the managed set, with version-dependent syntax. However:

- `wait -n` is not a required option across all POSIX `sh` shells.
- The return status is that of the awaited job or a shell error/interruption.
- If you need to associate a status with a specific child, use the corresponding capability of your target Bash version or track PID relationships explicitly.

In multi-child workflows, do not just call `wait -n` and discard which child just finished.

## 9. `ps`/`pgrep` Are for Observation, Not Reliable Synchronization

Tools like `ps` let you **observe** processes at one point in time:

```bash
ps -p "$pid" -o pid=,ppid=,stat=,comm=
```

The options above are common in GNU/BSD `ps`, though exact column details and support vary by OS. On Linux, `stat` can show:

- `R`: running/runnable.
- `S`: sleeping.
- `D`: uninterruptible sleep, often related to I/O waits.
- `T`: stopped/traced.
- `Z`: zombie.

A `ps` line is only a **state snapshot**, not a lock preventing the process from changing afterward.

### 9.1. Absence in `ps` Does Not Guarantee All Work Has Finished

If a process forked another child and exited, the initial PID can disappear while a descendant is still running. If a service manager restarted the service, a new PID is performing the same function. Thus, the goal "stop one PID" **differs from** "stop the service or all workers of a job."

### 9.2. PIDs Can Be Reused

The OS reuses PIDs after an old process instance finishes and is cleaned up. A script like:

```bash
# NOT recommended as a verified shutdown protocol:
# kill -TERM "$pid"
# sleep 1
# kill -0 "$pid" 2>/dev/null
```

cannot be certain the PID one second later still represents the **same process instance**. On a system with high process creation rates, delays, or race conditions, this issue genuinely matters.

**Identification solution:** retain a **handle** from child creation time, let the parent shell `wait`, use `pidfd` on Linux when supported by the app/runtime, or use the service manager's interface. Never send signals blindly to a PID read from an unprotected file/log.

## 10. PID Files, Lock Files, and Identification Failures

An application might write its PID to a file:

```text
/var/run/example.pid
12345
```

A PID file is **advisory data** for locating a target, not a permanent handle bound to a process instance.

Common issues:

- Stale file left behind after a crash.
- Process died and the PID was assigned to another application.
- File tampered with by an untrusted user.
- File path involves a symlink or improper permissions.
- An app may have multiple workers or change PID upon restart.
- Reading the file, verifying the PID, and sending a signal are multiple operations with a TOCTOU gap.

### 10.1. Never Signal Directly from Unverified PID Data

```bash
# DANGEROUS PATTERN: DO NOT use with arbitrary PID files.
# pid=$(cat ./service.pid)
# kill -KILL "$pid"
```

If the file is empty, corrupted, or the PID belongs to an unintended service or was reused, the consequence can be **targeting the wrong process**. You need identity validation, file ownership, service binding, and supervisor-provided lifecycle management.

Some solutions such as lock files with `flock` help mitigate **multiple concurrent instances**, yet **a lock does not automatically mean the process exited** or that a PID file is stable proof. Distinguish each mechanism's role.

### 10.2. Linux Provides PID and Start-Time Info, Yet Races Still Exist

On Linux, some tools/supervisors identify a process instance by combining PID with start-time information from `/proc`, or use `pidfd` when supported by the kernel/runtime. These are advanced techniques to reduce PID misidentification, yet **stitching together separate independent reads** still has races.

In everyday orchestration scripts, prefer **direct child management** or the **service manager interface** over building custom PID-matching logic.

## 11. Stopping One PID Is Not Stopping the Entire Process Tree

A program can spawn multiple children or grandchildren:

```text
Main script (PID A)
   |
   +-- worker (PID B)
         |
         +-- helper (PID C)
               |
               +-- task (PID D)
```

If the script only sends:

```bash
kill -TERM "$worker_pid"
```

the request is normally targeted at **PID B**, without automatically issuing separate SIGTERM signals to C and D. The remaining processes may:

- Continue executing work.
- Be adopted by another process when their parent exits.
- Keep holding ports, connections, file descriptors, or lock files.
- Be respawned by a process manager.

Therefore, stopping **one process instance** and stopping **a multi-process job** are two different requirements.

### 11.1. Process Group Is a Separate Concept

Unix processes have a **process group ID (PGID)**. A group can receive a signal via the appropriate interface if the caller has sufficient permissions.

On supporting systems, a **negative PID** notation in the `kill` API can specify a process group; syntax illustration only — **do not run against a live PGID**:

```bash
# ILLUSTRATION ONLY — DO NOT RUN with an unverified PGID.
# kill -TERM -- "-$pgid"
```

This command carries higher risk than signaling a single PID: **it can target multiple processes**, including your controlling shell and other jobs if you pick the wrong group.

- Do not assume PGID always equals the PID of the process you see.
- A child can create a new session/group, leaving the old group.
- Interactive shells, job control, pipelines, and `setsid` can alter grouping.
- A restarted process may no longer belong to the old group.
- Successfully signaling a group **does not prove every member has exited**.

**Safety rule:** Only manage a process group when **you created and own that dedicated group yourself**, fully understand its membership, and hold orchestration authority; do not grab a random PGID from `ps` output and send mass signals.

### 11.2. Do Not Use `pkill -f` or `killall` with Vague Strings

```bash
# DO NOT run on a shared machine just to "clean everything":
# pkill -f python
# killall node
```

Name/pattern-based commands can hit **many unrelated processes**. An executable name is insufficient proof of job ownership. If the workload is managed by systemd, Docker, or an orchestration platform, prefer that tool's interface.

## 12. Cleanup Traps in Bash: Signal Authority and Wait Responsibility

A script running in the foreground can spawn a background child to do work. When the script receives `SIGINT`/`SIGTERM` or prepares to exit, it must decide:

1. Does it own any child that needs cleanup?
2. Should that child receive TERM or has it already finished?
3. Does it need to **wait** on the child and collect status?
4. If the child does not stop, what is the timeout/escalation rule?
5. What final status should be returned to CI?

### 12.1. Sample Pattern Managing Only a Script-Created Child

The following Bash snippet manages **one demo `sleep` child**; it does not signal arbitrary PIDs or external processes:

```bash
#!/usr/bin/env bash

child_pid=''

cleanup() {
  original_status=$?

  # Prevent re-invoking the same EXIT trap if cleanup itself exits.
  trap - EXIT

  if [[ -n "$child_pid" ]]; then
    # Child may have already exited: "no such process" errors are acceptable.
    kill -TERM "$child_pid" 2>/dev/null || :

    # For the sleep demo, TERM normally causes the child to exit.
    # wait collects status if the child is still waitable by the shell.
    if wait "$child_pid"; then
      :
    else
      :
    fi
  fi

  exit "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 15 &
child_pid=$!

if wait "$child_pid"; then
  result=0
else
  result=$?
fi

# Child has already been waited on along the normal path.
child_pid=''
exit "$result"
```

In the example:

- `child_pid` is recorded right after creating the child.
- When the script exits normally, the child has already been waited on, so `cleanup` need not send TERM.
- When the shell receives INT/TERM and its trap runs, the trap calls `exit`; the EXIT trap attempts to send TERM to the tracked child and `wait`.
- `original_status=$?` is captured at the top of cleanup so the status of the command/`exit` triggering shutdown is not lost.
- `trap - EXIT` and `exit "$original_status"` prevent cleanup loops and preserve the chosen status.

**Limitation:** This pattern suits teaching with a simple child that responds to TERM. For processes that can ignore TERM or hang indefinitely, `wait` in cleanup can **hang forever**. When a hard deadline is mandatory, you must use a timed wait/monitoring mechanism at the appropriate layer rather than taking this template straight to SLA-bound production shutdowns.

### 12.2. When `wait` Is Interrupted by a Signal

An easily misunderstood Bash semantic: if the shell is waiting on a child with `wait` and receives a trapped signal, `wait` can **return early** with a status greater than 128; the trap then runs. That **does not mean the child has terminated**.

In the template above, the INT/TERM trap causes the shell to exit and hands child cleanup to the EXIT trap. If you write a trap that only logs and continues running, you must determine when to **re-call `wait` or inspect the child**. Do not treat `$?` from an interrupted `wait` as proof the child was reaped.

### 12.3. `SIGKILL` and Cleanup

`SIGKILL` **cannot be caught** to run the target process's cleanup trap. If a shell script receives SIGKILL, its EXIT trap is not guaranteed to run; on ordinary Unix systems it **will not run**.

Therefore, do not rely solely on traps to protect critical data. A safe workflow requires:

- Temp files with unique names/appropriate permissions.
- Recovery methods after crashes or forced shutdowns.
- Transactions or atomic replace when tools/filesystems support them.
- A supervisor or parent responsible for cleanup/reaping.
- Deadlines and policies for handling hung states.

Traps are a **coordination mechanism**, not a guarantee of cleanup under power loss, SIGKILL, or kernel crashes.

## 13. Avoiding Trap Pitfalls

### 13.1. A Trap Re-Signaling the Shell Itself

A trap handling TERM that calls `kill -TERM "$$"` without removing the handler or scoping the lifecycle can create loops or unexpected behavior. In Bash, `$$` is the shell's PID per specific shell semantics; in some subshells, `$$` still reflects the original shell's PID rather than the subshell's PID. **Do not** use `$$` as a universal shortcut to identify the child needing cleanup.

### 13.2. EXIT Trap Overwritten by a Library

```bash
trap 'cleanup_A' EXIT
# Later sourcing a library:
# trap 'cleanup_B' EXIT
```

A new `trap` for EXIT can replace the previous handler. Libraries must not arbitrarily hijack the caller's trap without an explicit contract. "Chaining handlers" requires handling quoting, exit status, ordering, and reentrancy—not simply concatenating two shell strings.

### 13.3. `exit` After a Log Command Loses the Error Code

```bash
# Be careful:
# failed_command
# printf 'FAILED\n' >&2
# exit $?
```

`$?` on the last line here can be the status of `printf`, no longer the code of `failed_command`. Save the status **immediately after the task**, then log and return the saved code.

### 13.4. `wait` Inside Cleanup Can Block Forever

If a child catches TERM, runs a long cleanup, or ignores the signal, a cleanup script waiting without a bound will prevent CI from finishing. Thus, systems requiring a shutdown time budget must **define a deadline** and post-deadline behavior, rather than merely writing `kill -TERM; wait` and hoping the child exits on its own.

## 14. Timeouts: Without Confirmed Stop, There Must Be an "Uncertain" State

A controlled stop workflow typically looks like:

```text
Request graceful shutdown
          |
          v
Wait within bounded duration
          |
          +--- Confirmed terminated --> Record status / clean resources
          |
          +--- Timed out -------------> Escalate per policy
                                           |
                                           v
                                   Re-verify or report FAILED/UNKNOWN
```

States that must be separated:

- **STOPPED_CONFIRMED:** Reliable evidence exists that the process instance has terminated.
- **REQUEST_ACCEPTED:** Signal-sending request succeeded, **no proof of termination yet**.
- **TIMED_OUT:** Termination was not confirmed before the deadline.
- **UNVERIFIED:** Tools lack sufficient permissions/information to confirm the target.
- **FAILED_TO_REQUEST:** Unable to send the request; inspect PID/permissions/policy.

Do not turn `TIMED_OUT` or `UNVERIFIED` into `SUCCESS` just because the log recorded "SIGTERM sent."

### 14.1. GNU `timeout` Manages Deadlines for Newly Launched Tasks

On Linux with GNU coreutils, you can time-bound **a command launched via `timeout`**:

```bash
# Illustrative example: run for up to about 10 seconds,
# send TERM on expiry and KILL after 3 seconds if still needed.
timeout --signal=TERM --kill-after=3s 10s sleep 60
```

The `timeout` program supervises the command it launches; it is **not a command to wait on an arbitrary external PID**. GNU `timeout` normally returns code `124` on timeout by default, with specific rules for `--preserve-status` and KILL situations (which may yield `137`). Do not infer results solely from one code without consulting docs for your installed version.

**Do not assume `timeout` or these GNU options exist on every POSIX `sh`, macOS, or minimal container image.** Check actual tooling and runner policies.

### 14.2. Escalation Does Not Replace Confirmation

Even when a timeout manager has sent SIGKILL, the system may still need time for the kernel to clean up the process, the parent to reap it, or the service manager to settle. When an SLA requires a **specific resource to be ready**, check the resource's state or the supervisor's API, not merely whether SIGKILL was issued.

## 15. Process Termination Does Not Mean Resources Are Ready

You waited on the child instance and know it exited. There may still be:

- Children/grandchildren continuing to hold ports or file descriptors.
- Sockets in a kernel state not yet allowing a new app to bind as expected.
- Asynchronously written data not yet durably committed.
- Temp files or lock files held by another process.
- An in-flight job/message not yet acked or rolled back.
- A new instance auto-restarted by a supervisor.

Therefore, define **business completion criteria**. For instance, before deploying a new service onto the same port, verify **the old service is no longer accepting requests and port-binding conditions are satisfied**, not merely that the old PID vanished.

### 15.1. Cleanup Should Be Idempotent

Cleanup may be called from both normal exit paths and signal handlers. A good cleanup task should **tolerate repeated calls** per its contract—for example, checking before deleting owned temp files or closing opened resources.

However, "idempotent" does not mean **ignoring every error**. When closing an essential resource fails, log and propagate the status to the orchestrator rather than putting `|| true` on every step and claiming it stopped cleanly.

## 16. Signals Are Not a Service State Synchronization Mechanism

An application may receive TERM and then:

1. Set a flag to stop accepting new requests.
2. Wait for in-flight requests.
3. Write state and close connections.
4. Wait for internal workers.
5. Exit.

If you need to know **step 2 finished** before shifting traffic elsewhere, `wait` until process exit only works if the application protocol defines exit as occurring **after step 2**. If the process can exit early while work remains in another system, you must also use a **readiness/health/quiescence protocol**.

This is a general rule across shells, supervisors, containers, CI, and distributed systems: **a signal is a state-change request; state confirmation must come from an authoritative source.**

## 17. Linux Service Managers: Prefer the Authoritative Component for Confirmation

When a service is managed by **systemd**, operators usually should not manually look up `MainPID` and send `kill` to that PID. The service manager knows the `ExecStop` configuration, `KillMode`, cgroup, related processes, and restart policy.

**Observation** commands on systems with systemd:

```bash
systemctl status example.service
systemctl show example.service -p ActiveState -p SubState -p MainPID
```

`example.service` is an illustrative name. The state-changing command below should **only be used on services you manage and are authorized to stop**:

```bash
# Has real impact: do not run unless authorized.
# systemctl stop example.service
```

### 17.1. Stop Request Outcome and Service State

Per service manager rules, `systemctl stop` by default usually **waits for the stop job to complete**, unlike a bare `kill` call. However:

- The `--no-block` option can change whether it waits for the job to finish.
- Units can have custom lifecycle configurations, cgroups, and service types.
- A service might be reactivated by a dependency or external trigger.
- Unit stop completion does not itself prove **out-of-process business transactions** committed/rolled back.
- Management permissions and observation permissions may differ.

Thus, the **service manager API** is usually more authoritative for confirming unit state, yet you must still define the **level of work confirmation required**.

### 17.2. `systemctl is-active` Does Not Check Every Postcondition

```bash
systemctl is-active example.service
```

`is-active` mainly checks the active state in the unit model; it **does not validate** that queues are empty, data is flushed, clients stopped sending requests, or traffic drained. If a deployment must guarantee those conditions, add application-level readiness/shutdown protocols.

## 18. Containers and Orchestration: Main Process Differs from Whole Workload

In a container, the PID 1 process in the namespace plays a special role. A shell wrapper or entrypoint that fails to forward TERM properly can leave the actual workload **never receiving the shutdown request**.

Entrypoint example:

```bash
#!/usr/bin/env bash
exec my-server --config ./server.conf
```

`exec` replaces the shell wrapper with the server program in the same process slot, making signal targeting to the main process clearer. `my-server` is an illustrative name.

If the wrapper must manage multiple children, a single `exec` no longer suffices; you need to design **signal forwarding, waiting/reaping, and cleanup**. An init suited for multi-process containers can handle part of the child-reaping responsibility.

### 18.1. Docker: Do Not Equate Stopping a Container with Killing a Host PID

With Docker:

```bash
# Only when authorized and intending to stop the container:
# docker stop --time 10 my-container
```

`docker stop` manages the container stop workflow according to configured signals, grace period, and forced escalation upon expiry. This is a **different management layer** than sending `kill -TERM` to a host PID.

Command to inspect state:

```bash
docker inspect --format '{{.State.Status}}' my-container
```

Reading state is only useful when the Docker CLI can reach the daemon and the container exists. A container in `exited` state does not prove **every task dispatched to external systems** has drained or completed.

### 18.2. Kubernetes: Deleting a Pod Is a Multi-Step Process

When deleting a Pod, Kubernetes may execute a grace period, `preStop` hooks, and container signaling. A successful API request or a Pod having a deletion timestamp **is not instant proof** that all processes are gone.

```bash
# Syntax illustration only; operation has real impact.
# kubectl delete pod demo-pod --namespace demo
```

In practice, rely on Pod/Deployment status and Kubernetes wait mechanisms. Even after a Pod disappears from the API, external activities like queues, committed data, or distributed locks still require separate verification mechanisms.

**Rule:** stopping a PID, stopping a container, and stopping a distributed workload are **three distinct target levels**. Each level needs success criteria matching its responsibility.

## 19. PowerShell: `Stop-Process` Differs from `Wait-Process`

On Windows, PowerShell provides `Stop-Process` to request process termination and `Wait-Process` to wait for a process to stop. These mechanisms **are not copies** of Unix POSIX signals.

| Interface | What It Does | What Remains Unproven |
| --- | --- | --- |
| `Get-Process` | Observes processes at a point in time | That the process will keep the same PID forever |
| `Stop-Process` | Requests stopping the selected process | That children, services, and resources cleaned up |
| `Wait-Process` | Waits for process per cmdlet capabilities | That the same PID cannot be reused |
| `Start-Process -PassThru` | Starts a process and returns a Process object | That all descendants are managed |
| `$p.HasExited` | Reads state of the referenced instance | That work outside the process has finished |
| `$p.WaitForExit(...)` | Waits for the instance, optionally bounded by timeout | That the entire service stopped per business contract |

`Stop-Process -Force` and `Process.Kill()` are not synonymous with "send Unix SIGKILL to the entire process tree." Windows apps may require **soft closing via UI**, Service Control Manager, or a dedicated API.

### 19.1. Observing with PowerShell

```powershell
Get-Process -Name 'notepad' -ErrorAction SilentlyContinue |
    Select-Object Id, ProcessName, HasExited
```

`notepad` is a Windows example and no matching process may be running. The output is only a **snapshot at observation time**, not an identity lock.

### 19.2. Safe Example: Stopping Only a Newly Created Demo Process

Snippet for Windows with `powershell.exe`. It spawns a child process that **simply sleeps for 15 seconds** and retains the `System.Diagnostics.Process` object to wait on the **exact instance**:

```powershell
$child = Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile', '-Command', 'Start-Sleep -Seconds 15' -PassThru

try {
    if (-not $child.HasExited) {
        try {
            # Forceful, NOT graceful shutdown.
            $child.Kill()
        }
        catch [System.InvalidOperationException] {
            if (-not $child.HasExited) {
                throw
            }
        }
    }

    $confirmed = $child.WaitForExit(5000)  # 5000 ms.
    if (-not $confirmed) {
        throw 'Demo process did not exit within the deadline'
    }

    Write-Output ("Confirmed process exit; code={0}" -f $child.ExitCode)
}
finally {
    $child.Dispose()
}
```

- `Start-Process -PassThru` retains a **Process object**, rather than reading a PID from a file/log.
- `Kill()` requests forceful termination of the demo process without promising application cleanup.
- `WaitForExit(5000)` returns a Boolean indicating whether the instance exited before the deadline.
- `ExitCode` is read only **after confirming** the process exited.
- `finally` releases the object's handle/resources; it is not a second kill command.

For real databases/servers, prefer graceful shutdown APIs or a service manager instead of copying `Kill()` from this example.

### 19.3. `Wait-Process -Id` and the Risk of Selecting a PID Too Late

```powershell
# Only use when the PID has a trusted source:
# Wait-Process -Id $pid -Timeout 10
```

`Wait-Process` supports `-Timeout` in supporting PowerShell versions. Yet looking up a process by PID **after a time gap** can still encounter an already-exited process, PID reuse, or permission errors. When launching children yourself, keeping the process handle from the start is far more reliable.

## 20. CMD: `taskkill` Sends a Request, `tasklist` Observes

Windows Command Prompt can inspect a PID:

```bat
tasklist /FI "PID eq 12345"
```

And has a state-changing command:

```bat
rem DO NOT run with an unverified real PID:
rem taskkill /PID 12345
```

`taskkill` supports `/F` (forced) and `/T` (targets process tree per tool capabilities). However, `/F` can bypass application cleanup; `/T` does not guarantee control over detached descendants or restarted workers. `tasklist` is only a snapshot and carries PID reuse risk. Windows permissions/ACLs and security policies may also deny the operation.

For Windows Services, prefer Service Control Manager, PowerShell service cmdlets, or application admin APIs instead of manually targeting a host PID.

### 20.1. `taskkill`'s `ERRORLEVEL` Is Not the Application's Exit Code

```bat
rem Syntax illustration only; do not run with an unverified PID:
rem taskkill /PID 12345
rem echo taskkill exit code=%ERRORLEVEL%
```

`%ERRORLEVEL%` after `taskkill` is the status of the **`taskkill` tool**, not the exit code of the targeted process. An orchestration tool returning success does not prove all resource postconditions have been satisfied.

## 21. Comparison Table: Unix and Windows

| Concern | Bash/Unix | PowerShell/Windows |
| --- | --- | --- |
| Request stopping a process | `kill -TERM PID` or signal API | `Stop-Process`, .NET Process API, or app API |
| Force stop | `SIGKILL` | `Stop-Process -Force`/`Process.Kill()` depending on runtime |
| Preliminary observation | `kill -0 PID`, `ps` | `Get-Process`, `HasExited` |
| Wait on self-created child | `wait "$!"` | `Process.WaitForExit(...)` or `Wait-Process` |
| Work completion code | Exit status after `wait` finishes | `ExitCode` after confirming process exit |
| Cleanup/handlers | `trap` (except uncatchable signals) | API/events/service-specific |
| Manage process tree/group | Process group, session, cgroup, supervisor | Job Object, service manager, `taskkill /T` by target |
| Avoid PID reuse | Child relationship, pidfd/handle if available | Retain Process object/handle from start |
| Confirm service stopped | Service manager and readiness/protocol | SCM/service cmdlets/app API |

**Do not map mechanically:** PowerShell runs on Linux/macOS, and Bash can run in WSL. Exact behavior depends on the OS, runtime, shell, and process manager.

## 22. Safe Stop Workflow: Define Postconditions Before `kill`

A reliable playbook should:

1. **Identify the target:** Script-created child, systemd unit, Docker container, Windows Service, or Kubernetes workload?
2. **Identify the instance:** Keep handle/PID from creation if available; never read unvalidated PIDs from arbitrary files.
3. **Verify permissions:** Who is authorized to stop it, and could it affect other jobs?
4. **Define graceful shutdown:** What TERM handling, stop API, or drain protocol does the application support?
5. **Send the request:** Record request status, timestamp, and target.
6. **Wait with a bound:** Use `wait` for children, process handles, or the service manager for services.
7. **Distinguish wait outcomes:** Child exit, timeout, insufficient permissions, wait error, or wait interrupted by trap?
8. **Verify postconditions:** Any remaining descendants, restarted workers, open ports/lock files, or unacked jobs?
9. **Escalate in a controlled manner:** Only when policy allows, and strictly targeting the verified object.
10. **Report accurately:** `STOPPED_CONFIRMED`, `REQUEST_ACCEPTED`, `TIMED_OUT`, `UNVERIFIED`, or `FAILED_TO_REQUEST`.

### 22.1. Decision Table by Target

| Target You Manage | Preferred Confirmation Mechanism | Do Not Use as Sole Evidence |
| --- | --- | --- |
| Child created by Bash script | `wait "$child_pid"` when uninterrupted and waitable | `kill` code or `kill -0` |
| Supervisor's child group | Supervisor and required job statuses | Parent PID disappearing |
| systemd unit | Unit/cgroup state and application | Self-created PID file |
| Docker container | CLI/daemon container state | Old host PID |
| Kubernetes workload | Kubernetes API and readiness/termination conditions | A single kill command |
| Windows process created by PowerShell | Process object/handle and `WaitForExit` | Point-in-time `tasklist` |
| Windows Service | SCM/service API and application | `Stop-Process` returning success |

### 22.2. "Lack Permission to Check" Differs from "Already Stopped"

If `kill -0`, `ps`, or `Get-Process` reports a permission error, you **lack the information** to conclude it stopped. A safe orchestrator should report **UNVERIFIED** and escalate to an authoritative observation mechanism, rather than treating nonzero as success.

### 22.3. Do Not Hide Uncertainty in Logs

Right after `kill -TERM`, do not print:

```text
Stopped worker successfully.
```

Instead, use distinct states:

```text
TERM request accepted for child.
Waiting for process termination...
Child exit confirmed; status=143.
```

These are **illustrative logs**, not fixed exit codes. Exceeding the deadline without confirmation must clearly report `TIMED_OUT` or `UNVERIFIED`.

## 23. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`kill` returned `0` so the process is dead" | Only proves the signal request was accepted |
| "`kill -9` means instant termination" | SIGKILL cannot be caught, yet kernel/reaping is not guaranteed instantaneous |
| "`kill -0` returning `0` means the process is healthy" | Process could be stopped, zombie, or waiting on I/O |
| "`kill -0` returning nonzero means it is dead" | Could be insufficient permissions |
| "`ps` not showing the PID means the entire workload stopped" | Descendants/restarted instances may still be running |
| "`wait PID` waits on any PID" | Shell mainly waits on children/jobs it manages |
| "`wait` nonzero means the process has not ended" | Child may exit nonzero, or wait was interrupted by a signal |
| "`wait` with no args errors if one job fails" | Bash wait-all usually does not aggregate failures across all children |
| "`SIGSTOP` lets cleanup run" | STOP only pauses |
| "Zombies need another `SIGKILL`" | Zombies need the parent to reap them |
| "`trap EXIT` runs on `SIGKILL`" | SIGKILL cannot be caught; cleanup traps are not guaranteed |
| "Stopping the parent PID stops all children" | Descendants may remain |
| "Killing a group is always safe" | Wrong PGID can hit the shell or unrelated jobs |
| "Service stop means all data is flushed" | Requires application-level postconditions |
| "`taskkill`/`Stop-Process` matches Unix `SIGTERM`" | Windows has a different termination model |
| "Timeout means the kill definitely succeeded" | Deadlines/escalations must still have state confirmation |

### 23.1. Successful Stop Yet Incomplete Business Work

An application may exit `0` after sending an asynchronous request while that request has not been processed yet. Conversely, an app may exit nonzero even after closing all local resources. Therefore, distinguish **technical exit status** from **business completion conditions**; for queues, inspect the queue itself rather than just calling `wait` on one worker.

## 24. CI Pattern: Do Not Report "Stopped" Just Because TERM Succeeded

In CI/CD, you often need to control **a process created by the job itself**. For a simple child, the model can clearly separate sending the request from waiting for completion.

The following example only launches **one demo `sleep`**; it targets no other system PIDs:

```bash
#!/usr/bin/env bash

sleep 15 &
child_pid=$!

printf 'REQUESTED_TARGET child=%s\n' "$child_pid"

if kill -TERM "$child_pid"; then
  printf 'REQUEST_ACCEPTED child=%s\n' "$child_pid"
else
  send_code=$?
  printf 'FAILED_TO_REQUEST code=%s\n' "$send_code" >&2
  # Child may have just exited on its own; continue collecting child status.
fi

if wait "$child_pid"; then
  child_code=0
else
  child_code=$?
fi

printf 'WAIT_RETURNED child=%s status=%s\n' "$child_pid" "$child_code"
```

**Limitations of this pattern:**

- On execution paths **without shell signal handlers interrupting `wait`**, `wait` on a self-created child is the appropriate wait/status-collection mechanism. If the shell has traps and `wait` is interrupted, distinguish **not yet finished waiting**.
- `WAIT_RETURNED` does not mean `child_code=0`. Signal-terminated processes usually return nonzero status.
- The script does not guarantee that **grandchildren, lock files, networks, or queues** of a real app are finished.
- There is no timeout for a child unresponsive to TERM. The `sleep` example is illustrative only; production needs deadlines.
- Do not modify this example to read arbitrary PIDs from CLI arguments and send signals without ownership verification.

### 24.1. When a Specific Deadline Is Required in CI

Instead of writing an unbounded `kill -0` loop vulnerable to PID reuse:

1. Use a **supervisor/wrapper** designed to manage processes it creates.
2. Define a `grace_period` for application cleanup.
3. Use a **deadline-bounded wait** from the runtime, service manager, or an appropriate `timeout` program.
4. On expiry, escalate only to the **exact target** per approved policy.
5. Continue confirming state or report **TIMED_OUT/UNVERIFIED**; do not treat escalation success as stop confirmation.

Deadline example when launching **a new command** with GNU `timeout`:

```bash
timeout --signal=TERM --kill-after=2s 10s \
  bash -c 'sleep 60'
```

The wrapper supervises the command it launches; it is not a way to wait on an arbitrary external PID. On systems without GNU `timeout`, use an equivalent mechanism or the environment's supervisor.

### 24.2. When a Child Must Finish Cleanup Before Deployment

A deployment scenario may require:

```text
Stop requested
    |
    v
No new work accepted ----> Existing work drained
    |                               |
    +---------------+---------------+
                    |
                    v
        Process exit confirmed
                    |
                    v
    External state checks passed
                    |
                    v
          New deployment starts
```

No single exit code from `kill` represents the entire workflow above. The system must have corresponding observable checks: application API, supervisor, job queue, lock files, readiness, or transaction outcomes.

## 25. Troubleshooting by Failure Type

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `kill -TERM` returns 0 yet `ps` still shows process | Cleanup handler running, process ignored TERM, stopped/waiting on I/O, or zombie | Inspect state; wait using authoritative mechanism and deadline |
| `kill -TERM` returns error | PID gone, insufficient permissions, wrong target | Read stderr/errno via tool; do not assume process died |
| `kill -0` always returns 0 | Target alive, zombie, PID reused, or different process | Use wait/handle/supervisor; verify identity |
| `wait PID` reports "not a child" | PID is not a child/job of this shell | Use process manager or handle from spawning process |
| `wait` nonzero right when shell gets TERM | `wait` may have been interrupted by trapped signal | Handle trap and continue verifying child |
| `wait` reports 7 | Child may have exited normally with code 7 | Separate "exited" from "business success" |
| Parent PID gone, port still occupied | Descendant/worker still alive | Inspect tree/process group model or service manager |
| After SIGKILL, `Z` remains in `ps` | Zombie not yet reaped by parent | Check parent/supervisor; do not keep killing zombie |
| CI does not finish despite TERM | Cleanup hung, child did not exit, or infinite wait | Set deadline and controlled escalation |
| Script got KILL so trap did not run | SIGKILL cannot be caught | Design crash recovery; do not rely on traps |
| Old process gone yet service still active | Auto-restarted by supervisor | Stop at service level, not just one PID |
| `taskkill` returns 0 yet service still runs | SCM restart or multiple processes | Observe service state and restart policy |
| PowerShell `Wait-Process` errors despite PID just seen | Target already exited or identity changed | Hold Process object/handle or use service API |
| Container exited yet queue still has work | External business effects unfinished | Verify queue/drain/protocol |

### 25.1. Questions to Record in Incident Reports

- Did the stop request target a **PID, process group, container, or service**?
- Where was the PID obtained? Was it a child created by the job?
- When was the request sent and what code did the tool return?
- What evidence shows the **exact instance** terminated?
- Were there traps/handlers, timeouts, cleanup logs, or interrupted signals?
- Are there descendants, restarted processes, or workers on other hosts?
- Is the specific postcondition **no PID left**, **service inactive**, **port free**, or **queue drained**?
- Did any step report success before that condition was verified?

### 25.2. Error Codes Can Vary by Context

Do not assume "every process killed by SIGTERM returns 143" or "every timeout returns 124" across all shells and systems. Values like `128+signal` or GNU `timeout` codes are **tool conventions/contracts**, not substitutes for checking docs and the real runtime.

When diagnosing a workflow with `kill`, `wait`, and `grep`:

```bash
# Capture the status of the exact command right after it:
kill -TERM "$child_pid"
send_status=$?

wait "$child_pid"
wait_status=$?
```

`send_status` and `wait_status` answer **two different questions**. If signal handlers exist, `wait_status` must also be interpreted according to whether `wait` completed or was interrupted.

## 26. Practice Exercises with Answers

**Practice rule:** Only send signals to children created by the example itself. Never use PIDs of services, editors, browsers, or other users. Exercises covering process groups, service managers, and zombies **do not require running kill commands on a live system**.

### Exercise A — What Can You Conclude When `kill` Returns 0?

```bash
bash -c '
  sleep 10 &
  child=$!

  kill -TERM "$child"
  printf "send_status=%s\n" "$?"

  if wait "$child"; then
    printf "wait_status=0\n"
  else
    code=$?
    printf "wait_status=%s\n" "$code"
  fi
'
```

**Answer:** `send_status=0` only confirms the TERM request was accepted. `wait` is what waits for the child and collects its status. `wait_status` may be nonzero because the child was terminated by a signal.

### Exercise B — Child Returned an Error, Yet Has It Terminated?

```bash
bash -c '
  bash -c "exit 7" &
  child=$!

  if wait "$child"; then
    printf "success\n"
  else
    code=$?
    printf "status=%s\n" "$code"
  fi
'
```

**Answer:** The child finished with code `7` if `wait` completed normally and returned the child's status. Do not conclude "status is nonzero so the process is still alive."

### Exercise C — Does `kill -0` Indicate the Process Is Healthy?

Suppose a PID is in a stopped or zombie state yet `kill -0` returns `0`.

**Answer:** No. Signal 0 checks visibility/permission to signal at that moment; it does not prove the process is actively running or able to accept requests.

### Exercise D — Does `kill -0` Returning an Error Mean the Process Is Dead?

Account A checks a process owned by Account B and gets a permission error.

**Answer:** No. Nonzero can result from missing permissions, not just an absent PID. Classify the error and use authorized management/observation mechanisms.

### Exercise E — Calling `wait` on a PID from Another Terminal

A shell reads PID `12345` from a service-written file and runs `wait 12345`.

**Answer:** The current shell does not automatically have a child/job relationship with that process. `wait` may error; that does not prove the process stopped. Use a service manager or trusted handle.

### Exercise F — Does a Zombie Need Another `kill -KILL`?

A child has exited; state `Z` still shows up in `ps`.

**Answer:** No. The zombie has already stopped executing code; the parent has not collected its exit status. What is needed is parent/supervisor `wait`/reaping, not more SIGKILL to "kill the zombie."

### Exercise G — Is `SIGSTOP` a Shutdown?

```bash
# Syntax illustration only; do not run with external PIDs:
# kill -STOP "$pid"
# kill -CONT "$pid"
```

**Answer:** No. STOP pauses the process without cleaning up/releasing resources; CONT lets it resume.

### Exercise H — SIGKILL and `trap EXIT`

A script has `trap cleanup EXIT` and then receives SIGKILL.

**Answer:** SIGKILL cannot be caught; the EXIT trap is not guaranteed to run and on ordinary Unix systems will not run. Crash recovery design is needed.

### Exercise I — `wait` Interrupted by a Signal Handler

Bash is executing `wait "$child"`, receives TERM with a logging trap, and continues. `wait` returns greater than 128.

**Answer:** `wait` may have been **interrupted**, which does not prove the child terminated. The handler must coordinate signaling, resuming the wait, or handing off to a supervisor—never take an interrupted wait's status as proof of exit.

### Exercise J — Does `wait` with No Arguments Aggregate All Child Errors?

```bash
bash -c '
  bash -c "exit 7" &
  bash -c "exit 0" &
  wait
  printf "wait_all=%s\n" "$?"
'
```

**Answer:** In Bash, `wait` with no arguments typically returns `0` after waiting for waitable jobs, **not** aggregating failures across all children. To check each job, save and `wait` on each PID individually.

### Exercise K — PID Reuse

A script sends TERM to PID `12345`, waits briefly, and sees PID `12345` still exists.

**Answer:** It might not be the old process. The PID may have been reused after the old instance exited. Use child relationships, handles/pidfd, or a service manager to confirm the exact instance.

### Exercise L — Parent PID Gone Yet Port Still Held

Worker B spawns helper C and B exits. `wait B` finished, yet helper C still holds the port.

**Answer:** `wait B` only confirms B terminated; it does **not** confirm C stopped. When the goal is freeing a port/job, orchestrate all involved processes or use a supervisor.

### Exercise M — Signaling a Process Group

An operator proposes `kill -TERM -- "-$pgid"` with a PGID from an arbitrary `ps` call.

**Answer:** Dangerous because a process group may contain the shell or unrelated jobs. Only manage a **dedicated group with verified ownership**, and still verify each part of the workload exited.

### Exercise N — Graceful Shutdown Timeout

A program receives TERM yet fails to stop within 10 seconds.

**Answer:** The graceful step is **TIMED_OUT**. Escalate to KILL only if policy permits and the target remains verified; afterward re-verify or report UNVERIFIED rather than flipping it to STOPPED_CONFIRMED.

### Exercise O — GNU `timeout`

```bash
timeout --signal=TERM --kill-after=2s 5s sleep 30
```

**Answer:** `timeout` manages the `sleep` command it launches: sending TERM at the deadline and providing KILL after an additional wait. It does **not** wait on an arbitrary external PID. Return code depends on command state and GNU `timeout` options.

### Exercise P — Does PowerShell `Kill()` Guarantee Data Flush?

A script calls `$process.Kill()` and immediately prints "All data flushed."

**Answer:** Wrong. `Kill()` requests forced termination without running an application flush protocol. You need `WaitForExit` to confirm process termination and a **separate protocol** to verify business data/resources.

### Exercise Q — `Stop-Process` vs `Wait-Process`

An operator calls `Stop-Process -Id ...` and immediately opens a new database on the same resource.

**Answer:** Potential race condition. Wait for process exit/proper service state and verify resource readiness as required, rather than trusting that the request-sending tool returned success.

### Exercise R — Does Deleting a Pod Mean In-Flight Requests Are Done?

A Kubernetes Pod deletion command succeeds, yet in-flight requests may still be in graceful termination.

**Answer:** No. Requesting deletion, actual Pod termination, and completing requests are separate states. You need readiness/drain protocols and Kubernetes plus application-level observability.

### Exercise S — Cleanup Reported "Done" Yet `trap EXIT` Never Ran

A CI job was forcefully killed before entering `trap EXIT`.

**Answer:** Do not treat traps as an absolute cleanup guarantee. Systems need crash recovery, lifecycle-managed temp files, and an accountable supervisor.

### Exercise T — Is Exit Status `0` Enough to Prove Job Completion?

A process exits `0` after pushing a task to a queue, yet the consumer has not processed it.

**Answer:** No. The process finished **its own** action, without proving external work completed. Use queue/job status or authoritative ack/transaction protocols.

## 27. Self-Check Questions

1. **Does `kill -TERM PID` returning `0` prove the PID stopped?** No; it usually only proves the signal request was accepted.
2. **Can SIGTERM be handled by an application?** Yes; the application can trap, delay, or ignore it per applicable rules.
3. **Why is SIGKILL not proof of instantaneous stop?** The kernel may still need to finish termination, or the process may be waiting on I/O or unreaped.
4. **How does SIGSTOP differ from SIGTERM?** STOP pauses execution; TERM requests termination via the signal mechanism.
5. **Does `kill -0` send a termination signal?** No; it checks existence/permissions via the signal mechanism.
6. **Does a successful `kill -0` prove the process is healthy?** No; it could be stopped, a zombie, or no longer processing work.
7. **Does `kill -0` failing always mean the PID vanished?** No; it could be insufficient permissions.
8. **What does status `Z` in `ps` mean?** Zombie: the child has exited yet has not been reaped by its parent.
9. **Does sending another SIGKILL to a zombie help reap it?** No; reaping belongs to the parent/supervisor.
10. **What does `$!` in Bash usually provide?** The PID of the most recent asynchronous job/process per shell semantics, useful when the script itself spawns a child.
11. **What does `wait "$child_pid"` do?** Waits for a shell-managed child/job and collects status when wait completes.
12. **Can `wait` wait on any PID on the system?** No; primarily children/jobs belonging to that shell.
13. **Does `wait` returning code `7` prove the child is still running?** No; the child may have exited normally with code 7.
14. **When can `wait` be nonzero without proving the child exited?** When wait is interrupted by a trapped signal or encounters a wait/target error.
15. **Does `wait` with no arguments in Bash aggregate all child failures?** No; it usually returns 0 after waiting for waitable jobs.
16. **Does `wait -n` work in every POSIX `sh`?** No.
17. **What is PID reuse?** An old process's PID being reassigned to another instance after the old process terminates and is cleaned up.
18. **Why is a PID file insufficient to prove instance identity?** The file may be stale, modified, or the PID reused.
19. **Why does checking `kill -0` then `kill` still have a race?** The process can exit or change PID ownership between the two operations.
20. **Does stopping a parent PID guarantee stopping all descendants?** No; children/grandchildren can keep running.
21. **Can a process group receive a shared signal?** Yes via appropriate Unix APIs, though the group and ownership must be verified.
22. **Why avoid `pkill -f` with vague patterns?** It can target multiple unrelated processes.
23. **Does `trap EXIT` run when a script receives SIGKILL?** Not guaranteed; SIGKILL cannot be caught.
24. **Can INT/TERM traps interrupt `wait`?** Yes; distinguish interrupted wait from child exited.
25. **Why set a shutdown time limit?** To avoid waiting forever when an app ignores TERM or cleanup hangs.
26. **Does deadline expiry mean the process is dead?** No; it means TIMED_OUT for the awaited condition.
27. **Is `timeout` a tool for waiting on arbitrary PIDs?** No; it usually supervises the command it launches itself.
28. **How do process exit code and `kill` code differ?** One belongs to completed work, the other to the signal-sending request.
29. **Do systemd stop and `kill -TERM` give the same level of confirmation?** No; systemd manages units/jobs/cgroups under its own contract.
30. **Does a container being `exited` prove its queue has drained?** No; verify against the queue/application system.
31. **What does `Process.WaitForExit(5000)` return?** A Boolean indicating whether the tracked process exited before the deadline.
32. **When should `Process.ExitCode` be read?** After confirming the process has exited.
33. **Is `Stop-Process -Force` a default graceful shutdown?** No; use appropriate APIs/service protocols when cleanup is needed.
34. **Can `tasklist`/`ps` serve as sole evidence?** No; they are snapshots subject to races and PID reuse.
35. **When should you conclude STOPPED_CONFIRMED?** When evidence confirms the exact target and required postconditions per contract.
36. **If lacking observation permissions, what should be reported?** UNVERIFIED or a permission error per contract, never self-reporting stopped.
37. **If the signal was accepted yet you have not waited, what is the status?** REQUEST_ACCEPTED, not STOPPED_CONFIRMED.
38. **What is the main takeaway for CI/CD?** Use the right level of management mechanism, wait with deadlines, record truthful states, and verify postconditions before the next step.

## 28. Shutdown and Cleanup Implementation Checklist

- [ ] Identified the **exact managed target**: child, process group, service, container, or workload?
- [ ] Recognized that sent signals/commands carry **request semantics**, not exit certification?
- [ ] Verified the PID/handle belongs to the intended process instance rather than trusting arbitrary PID files?
- [ ] Retained `$!` or a Process object at launch time if spawning children yourself?
- [ ] Distinguished `kill` status from `wait`/child exit status when using Bash?
- [ ] Understood `wait` primarily waits on shell children/jobs, not arbitrary PIDs?
- [ ] Handled the case where `wait` is interrupted by a signal handler before the child exits?
- [ ] Accounted for children exiting nonzero yet genuinely having stopped?
- [ ] Avoided using `wait` with no arguments to aggregate failures across all background jobs?
- [ ] Avoided treating `kill -0` or `ps` as proof of liveness, health, or stable identity?
- [ ] Accounted for zombies and parent/reaper instead of sending repeated SIGKILL?
- [ ] Distinguished SIGSTOP (pausing) from SIGTERM/SIGKILL (terminating)?
- [ ] Preferred graceful shutdown via the application's protocol before forcing?
- [ ] Defined explicit wait deadlines and an approved escalation policy?
- [ ] Avoided killing process groups or matching broad patterns without verifying ownership?
- [ ] Accounted for children/grandchildren that may keep running after the parent exits?
- [ ] Understood traps are not guaranteed to run during SIGKILL, crashes, or power loss?
- [ ] Made cleanup safely repeatable and added a crash-recovery plan?
- [ ] Used the appropriate **manager interface** for systemd/Docker/Kubernetes/Windows Services?
- [ ] Distinguished `Stop-Process`, `Wait-Process`, and Process objects/handles in PowerShell?
- [ ] Understood `taskkill`'s `ERRORLEVEL` in CMD is the tool's code, not the app's code?
- [ ] Defined postconditions: PID exit, port ready, lock released, or queue drained?
- [ ] Separated **process termination** from **external business transaction completion**?
- [ ] Logged `REQUEST_ACCEPTED`, `STOPPED_CONFIRMED`, `TIMED_OUT`, and `UNVERIFIED` distinctly?
- [ ] Reported UNVERIFIED on permission errors/missing info instead of treating as success?
- [ ] Tested cases of unresponsive TERM, nonzero exit, SIGKILL, zombies, and auto-restart?
- [ ] Verified on the actual deployed OS, shell, version, and runner/container?
- [ ] Ensured examples/tests target only **self-created demo children**, never someone else's services?

**Remember:** A successful `kill` is only the **request-sending step**. `kill -0` and `ps` are **point-in-time observations**, not confirmation that a process is healthy, stopped, or free from PID reuse. For shell-created children, keep `$!` and use `wait` to collect status once waiting completes; for processes/services outside that scope, use an appropriate **process handle or supervisor interface**. In all cases, set a **deadline**, handle signals interrupting `wait`, separate exit status from business success, and report **STOPPED_CONFIRMED** only when evidence satisfies genuine postconditions.
