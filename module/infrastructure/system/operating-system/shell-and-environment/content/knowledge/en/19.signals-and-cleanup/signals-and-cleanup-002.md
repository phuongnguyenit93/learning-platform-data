# Keyboard Interrupts, Stop Requests, and Forced Termination

You start a backup command, a Bash script, or a data-processing task. The job runs longer than expected; you press **Ctrl+C**, yet the program has not stopped. Someone suggests `kill -9`, while someone else says to send `SIGTERM` first. If the script created temporary files or spawned child processes, which way of stopping preserves a chance to clean up? How do you know which command actually received the signal and what the exit code still means?

These questions belong to the topic **Signals and Cleanup**, a key link in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

On Unix/Linux, **Ctrl+C**, a polite stop request (`SIGTERM`), and forced termination (`SIGKILL`) are three distinct scenarios. They differ in origin, target recipient, handleability, and opportunity for cleanup. On Windows/PowerShell/CMD, process control mechanisms **are not exact copies of POSIX signals**; tools must be chosen according to the operating system.

**Safety scope:** signal-sending examples in this lesson only demonstrate on **test processes you created yourself**—never request stopping real services, arbitrary PIDs, system processes, or someone else's applications. When operating in production environments, you must follow operational procedures and granted permissions.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **terminal interrupts**, **process stop requests**, and **forced process termination**.
- Explain `SIGINT`, `SIGTERM`, `SIGKILL`, `SIGTSTP`/`SIGSTOP`, and `SIGPIPE` by their typical effects.
- Recognize that Ctrl+C typically involves the **foreground process group**, not just a single command's PID.
- Use `jobs`, `ps`, `kill`, `wait`, and exit codes intentionally, avoiding misdirected signals.
- Understand which signals can be caught/handled, which cannot be blocked, and why cleanup is not always guaranteed to run.
- Design `trap` in Bash/POSIX shell to clean up temporary resources, preserve exit codes, and avoid duplicate cleanup runs.
- Distinguish signaling a parent from stopping an **entire process tree** or process group.
- Diagnose cases where Ctrl+C does not take effect, a process is paused, a pipeline command fails, or a program holds a file lock.
- Compare with `Stop-Process`, `try/finally` in PowerShell, and `taskkill` in CMD, without assuming systems share identical semantics.

## 2. The Right Mindset: A Signal Is a Notification, Not "A Kind of Kill"

On Unix systems, a **signal** is an asynchronous notification mechanism for a process or a set of processes. A signal has a **default action**, yet for many signals an application can register a handler, ignore it, or adjust how it responds.

```text
                Request Source
          ┌─────────┼─────────────┐
          │         │             │
       Terminal  Utility    Operating system
       Ctrl+C   kill/other    or process
          │         │             │
          └─────────┼─────────────┘
                    ▼
            Send signal to target
                    │
             Receiving process
                    │
          ┌─────────┼──────────────┐
          │         │              │
       Default   Handler        Ignored
          │         │              │
     Terminate,  Cleanup /      Continue
     stop, ...   exit, ...     if permitted
```

**`kill` is the name of a signal-sending utility**, which does not mean every call forces a program to die immediately. For instance, `kill -s TERM PID` sends a `SIGTERM` request, whereas `kill -s KILL PID` sends `SIGKILL`. Some signals do not terminate a process at all, instead causing it to pause or resume.

### 2.1. Three Common Scenarios

| Scenario | Primary Request | Cleanup Opportunity | Points to Note |
| --- | --- | --- | --- |
| **Ctrl+C** in a typical Unix terminal | Terminal sends `SIGINT` to the foreground process group | Yes, if the process handles it appropriately; not guaranteed | May affect multiple stages of a pipeline |
| **`SIGTERM`** to a PID | Requests the process to terminate via the signal mechanism | Yes, if the program installs a handler/trap or appropriate cleanup mechanism | Program may delay, handle, or ignore it |
| **`SIGKILL`** to a PID | Forces the operating system to terminate the process | **No** handlers/traps run inside the killed process | Does not automatically clean application-level resources; may leave work needing recovery |

There is no rule that "Ctrl+C is SIGTERM" or "SIGTERM definitely runs cleanup": both statements are false. Ctrl+C typically causes **SIGINT**, while cleanup depends on code, timing of signal delivery, and execution context.

### 2.2. Signals and Exit Codes Are Two Layers of Information

An exit code is the status **the caller observes when work ends**. A signal may cause a program to stop before returning a code on its own. Many Unix shells, including Bash, commonly represent a process terminated by signal `N` with a status **greater than 128**, often seen as `128 + N`. This is a **widely observed convention**, not a contract guaranteeing identical numbers across every system, and a code passed by the application itself to `exit` can also collide with it.

Therefore, do not conclude "code `143` proves for sure the process received `SIGTERM`" from a single number alone. Combine status, logs, signal delivery mechanisms, and application documentation.

## 3. What Does Ctrl+C in a Unix Terminal Actually Do?

In a Unix terminal operating in standard mode with signal processing enabled, **Ctrl+C** usually generates a special interrupt character. The operating system's **terminal line discipline** translates that event into `SIGINT` sent to the terminal's **foreground process group**.

```text
          Terminal with foreground process group
                             │
                          Ctrl+C
                             │
                         SIGINT
                             ▼
               ┌────────────────────────┐
               │ Foreground process group│
               ├───────────┬────────────┤
               │ grep      │ sed / awk  │
               └───────────┴────────────┘
```

For example, while running:

```bash
grep -F 'ERROR' large.log | sort | uniq -c
```

the terminal can send `SIGINT` to **the processes in the pipeline's foreground process group**, not only to the last utility. How the processes react depends on their signal dispositions and the shell's job control.

### 3.1. Do Not Equate Ctrl+C with `kill -INT PID`

```bash
kill -s INT "$pid"
```

sends `SIGINT` to **one specific PID** when it is a valid PID and you have permission. By contrast, Ctrl+C emitted by the terminal usually targets the **foreground process group**. Both use `SIGINT`, yet their **target scope** differs.

Not every terminal emulator/IDE/PTY translates Ctrl+C by the same rules. Programs using the terminal in **raw mode**, terminal control software, or tools running over a network may handle keystrokes differently. When Ctrl+C fails to stop a program, examine the **terminal environment, process group, and handlers** rather than immediately blaming an OS bug.

### 3.2. Ctrl+C Is Not "Interrupting a Line of Text"

The shell may be waiting on a child program, the child program may be waiting on I/O, and multiple processes may be running in the same pipeline. Ctrl+C does not automatically repair a file being written by a program, delete every temporary file, or roll back application transactions. That is the responsibility of **cleanup design and atomicity**.

## 4. Important Signals to Distinguish

| Unix Signal | Typical Behavior | Catchable/Handleable in Process? | When Encountered? |
| --- | --- | --- | --- |
| `SIGINT` | Default terminates process | Usually **yes** | Ctrl+C or sending an interrupt request |
| `SIGTERM` | Default terminates process | Usually **yes** | Requesting a service/task to stop |
| `SIGKILL` | Forces termination | **No** | Last step when unable to stop more gently |
| `SIGTSTP` | Pauses via job control mechanism | Usually **yes** | Ctrl+Z in an appropriate Unix terminal |
| `SIGSTOP` | Forces pause | **No** | Process management tool pausing a process |
| `SIGCONT` | Resumes after stopped state | Can be caught/handled | Resuming a stopped process |
| `SIGHUP` | Traditionally linked to terminal loss; some apps use for reload | Usually **yes** | Hangup or administrative command |
| `SIGPIPE` | Default terminates if writing to a pipe with no reader | Usually **yes** | Consumer closes pipe early |

Signal numbers commonly seen on Linux are `SIGINT=2`, `SIGTERM=15`, `SIGKILL=9`, `SIGSTOP=19`, `SIGPIPE=13`, but **do not hardcode numbers** across all Unix systems. Prefer names when using tools:

```bash
kill -l
```

`kill -l` lists the signals known to the utility/builtin on the machine; display format and names can differ across shells and operating systems.

### 4.1. `SIGKILL` and `SIGSTOP` Cannot Be Caught or Ignored

There is no way to write:

```bash
trap 'cleanup' KILL
```

to guarantee cleanup when a process receives `SIGKILL`. Unix does not allow a process to catch, block, or ignore `SIGKILL`/`SIGSTOP`. If a program receives `SIGKILL`, handlers, `trap EXIT`, application-level `finally` blocks, data flushes, and code-driven lock releases **do not run in that terminated process**.

The operating system may still reclaim kernel resources such as memory regions, file descriptors, and sockets per its own rules. However, application-level tasks like deleting temp files, closing transactions, or recording completion status **do not happen automatically**.

### 4.2. `SIGTERM` Is a Request, Not a Rollback Protocol

When receiving `SIGTERM`, a process may:

- Accept the request and exit via the default behavior.
- Catch the signal, stop accepting new work, finish the current step, and then exit.
- Catch the signal yet continue running or ignore it due to a programming bug.
- Not react immediately because it is inside a critical section, waiting on I/O, or constrained by kernel state.

Only when **the application actually implements shutdown/cleanup** does `SIGTERM` help it clean up application data. Do not treat `SIGTERM` as a "guarantee of zero data loss."

## 5. Ctrl+Z, Ctrl+D, and Ctrl+\ Are Not Like Ctrl+C

On many Unix terminals:

| Key/Combination | Common Meaning | Is It a Kill Request? |
| --- | --- | --- |
| **Ctrl+C** | Sends `SIGINT` to the foreground process group | Interrupt request, usually terminates by default |
| **Ctrl+Z** | Sends `SIGTSTP`, pauses the foreground job | **Does not** terminate; the job still exists |
| **Ctrl+D** | In canonical mode, signals EOF when no data is pending | **Not a signal** |
| **Ctrl+\\** | Usually generates `SIGQUIT` (may produce a core dump) | Different from `SIGINT`; do not use casually |

For example, if pressing Ctrl+Z makes a program "freeze," do not assume the program has exited: it may be **stopped** and still holding file descriptors, memory, or allocated resources.

In interactive Bash with job control:

```bash
jobs
fg %1
bg %1
```

This is the shell's **job control syntax**; `%1` should only be used when the corresponding job exists and you have verified it belongs to you. `fg` brings the job to the foreground; `bg` allows a stopped job to continue in the background when appropriate. Job IDs like `%1` are not PIDs and are not stable across sessions.

**Avoid pressing Ctrl+\ on processes holding sensitive data** just to test, because it has a different meaning and on some systems can create a core dump file containing sensitive data.

## 6. Sending Signals with `kill`: Verify the Target Before Acting

On Bash/Unix, `kill` can be a **shell builtin** or an external utility. Typical forms:

```bash
# Syntax illustration only; do not substitute an arbitrary number for PID to run.
kill -s TERM PID
kill -s INT PID
kill -s KILL PID
```

When used in a real script, `PID` must be a **verified value**, belonging to a process you are authorized to control and matching your stop plan.

To view help for the Bash builtin:

```bash
help kill
type -a kill
```

Depending on the shell/OS, alternative syntax may use `kill -TERM PID` or `kill -15 PID`, though writing **signal names** is usually clearer in intent and avoids hardcoding signal numbers.

### 6.1. PID, Job ID, and Process Group Are Not the Same

```text
   Interactive shell
       │
       ├─ job %1: pipeline
       │      ├─ process PID 4101
       │      └─ process PID 4102
       │
       └─ job %2: another program PID 4200
```

The numbers above are **illustrative only**, not live PIDs. A job can contain multiple processes. A PID identifies a process in the OS; a job ID is assigned by the shell in a job-managing session; a process group ID identifies a **process group**.

Under the `kill` rules on many Unix systems, **negative PIDs less than `-1`** can target the corresponding process group, **PID `0`** can target the sender's process group, and **`-1`** has a very broad special meaning affecting processes the sender is permitted to signal (with OS-specific exceptions). These forms easily affect unintended processes, even the shell currently in use.

**Safety rule:** do not use `kill 0`, `kill -1`, negative PIDs, `killall`, `pkill`, or broad name patterns as a way to "try if it stops." This lesson only operates on **positive PIDs of a test process launched by the example itself**.

### 6.2. Verifying the Process and Permissions

When the appropriate tool is available on Unix:

```bash
ps -p "$pid" -o pid=,ppid=,stat=,comm=
```

This command helps inspect a PID. However, the command name and displayed fields **do not prove that the process is the exact job**: a PID can be reused after the old process finishes. In automation, it is best to keep **process identifiers created and tracked by yourself**, rather than storing a PID long-term and stopping it minutes or hours later without verification.

Some commands may be written as:

```bash
kill -0 "$pid"
```

`-0` is a **signalability/existence check with permission evaluation** without sending a terminating signal. It is **not absolute proof** that the process is still doing the right work, or that the PID has definitely not been reused. A nonzero result can also be caused by **lack of permissions** rather than just non-existence.

### 6.3. Validating a PID Before Using the Variable

If an administrative script must accept a PID from external input, validate that:

- The value is non-empty and matches valid **positive PID syntax** for the environment.
- It is not `0` and not negative.
- It belongs to a process/user/scope you are **authorized** to control.
- It is not a system PID, parent/terminal shell, or another job.
- There is a process identity check beyond the bare PID number when safety requires it.

It is **not safe enough** to merely use a regex checking "PID is all digits." For critical operations, PID reuse and process groups remain risks that must be managed at the architectural level.

## 7. Safe Practice: Sending TERM to Your Own Test Process

The following Bash example creates a `sleep` process, captures its PID immediately at launch, sends `SIGTERM` **only to that process**, and waits with `wait`. It does not signal anyone else's PID and modifies no files.

```bash
(
  sleep 30 &
  child_pid=$!

  printf 'Created sleep with PID %s\n' "$child_pid"

  if kill -s TERM "$child_pid"; then
    printf 'Sent SIGTERM to test process\n'
  else
    send_status=$?
    printf 'Failed to send SIGTERM: code %s\n' "$send_status" >&2
    exit "$send_status"
  fi

  if wait "$child_pid"; then
    printf 'Test process exited with code 0\n'
  else
    child_status=$?
    printf 'Observed status from wait: %s\n' "$child_status"
  fi
)
```

**Explanation:**

1. `sleep 30 &` is a background process **just created by the example**.
2. `$!` is read **immediately after** the background call to avoid capturing the PID of a different new job.
3. `kill -s TERM "$child_pid"` sends the request to that exact PID.
4. `wait "$child_pid"` waits for the job's completion status; the code is captured immediately in the `else` branch.
5. The subshell `(...)` isolates the test variables.

On common Unix systems, `sleep` defaults to terminating on `SIGTERM` and `wait` may return a code greater than 128. However, a race condition can cause `sleep` to finish or the PID to become invalid before `kill`; in that case the signal command can fail. **Do not treat a specific code as invariant across all versions/systems.**

If your Windows environment runs Git Bash/MSYS, signal emulation may differ from a real Unix kernel; run this experiment on Unix/WSL when confirming POSIX semantics.

### 7.1. Why Still Call `wait` After Sending TERM?

**Successfully sending a signal does not mean the work has finished.** There is latency between the moment of sending and the moment the process handles the signal or terminates. For processes launched by the shell, `wait` tracks the result and avoids reading state too early.

For a PID that is not a child of the current shell, `wait PID` **does not mean** the shell can wait on any arbitrary process on the machine; `wait` is defined for processes/jobs the shell can manage. Use an appropriate monitoring API when controlling external services or processes.

## 8. Exit Codes After Ctrl+C, TERM, and KILL

In Bash on many Unix systems, common statuses are:

| Observation | Commonly Seen Code | Cautious Interpretation |
| --- | --- | --- |
| Command calls `exit 0` | `0` | Success per command contract |
| Command calls `exit 1` | `1` | Failure/application status |
| Terminated by `SIGINT` number 2 | `130` | Bash convention 128 + 2; not every app returns this exact code |
| Terminated by `SIGTERM` number 15 | `143` | Bash convention 128 + 15 |
| Terminated by `SIGKILL` number 9 | `137` | Bash convention 128 + 9 |
| Hit `SIGPIPE` number 13 | `141` | Can occur when consumer closes pipe early |

In Bash:

```bash
some_command
status=$?
printf 'Command code is %s\n' "$status"
```

Capture `status=$?` **before calling** `printf` or another command, because `$?` is always the status of the most recent command/pipeline.

### 8.1. A Trap Can Turn the Code into a Script-Chosen Value

For example, a Bash script that catches `SIGTERM`, cleans up, and then calls `exit 0` will report success to the caller, **even though termination came from a signal**. That may be inappropriate for CI or systems needing to know the run was cancelled.

A reasonable policy might be:

- `SIGINT` leads to `exit 130` after cleanup.
- `SIGTERM` leads to `exit 143` after cleanup.
- Business errors return the main task's code.
- Cleanup errors are logged separately to avoid accidentally masking the original error.

**This is a design choice**, not a standard forcing every script to return those exact two codes. Tools may use other codes per their contract, provided it is documented and consumers understand it properly.

### 8.2. Pipelines Make Exit Codes Harder to Read

```bash
some_producer | some_consumer
```

In Bash, by default a pipeline's `$?` reflects the last command. When you need to inspect each stage, **copy immediately**:

```bash
codes=( "${PIPESTATUS[@]}" )
```

`PIPESTATUS` is a Bash feature, not POSIX `sh`. Enabling `set -o pipefail` can cause an earlier stage's error to affect the overall code, yet `SIGPIPE` when a consumer intentionally closes early (e.g., `head`) may be **expected behavior**, not necessarily a data error. Combine the pipeline contract with each stage's status.

## 9. `trap` in Bash: Registering Actions on Signals

The `trap` command tells the shell what to do when encountering certain signals or pseudo-events like `EXIT`.

```bash
on_interrupt() {
  printf 'Received SIGINT\n' >&2
  exit 130
}

on_terminate() {
  printf 'Received SIGTERM\n' >&2
  exit 143
}

trap on_interrupt INT
trap on_terminate TERM
```

In Bash, `trap` can use signal names formatted as `INT` or `SIGINT` in supported contexts. The `INT`/`TERM` form in the example suits many Unix shells.

**Note:** `trap` is behavior of the **running shell**, not a way to force an arbitrary external program to handle signals your way. If Bash is waiting on a foreground program, trap handling may be **deferred** until that program finishes or returns control. Do not assume Ctrl+C instantly executes trap code on the exact waiting line.

### 9.1. Three Distinct Actions: Catch, Ignore, Restore Default

```bash
trap 'printf "received INT\n" >&2' INT   # Register handler
trap '' INT                                # Ignore SIGINT in this shell
trap - INT                                # Restore default handling
```

These commands only illustrate syntax; **do not run `trap '' INT` in a working terminal session** and forget to restore it, as Ctrl+C may no longer work as expected.

To list traps Bash has installed:

```bash
trap -p
```

`SIGKILL` and `SIGSTOP` cannot have handlers registered. Furthermore, a signal already **ignored** when Bash starts in a non-interactive environment may not be reset/caught as you expect; shutdown designs must be tested in the real launch environment.

### 9.2. `trap ... EXIT` Is Cleanup, Not an OS Signal

```bash
cleanup() {
  printf 'Cleaning up before shell exits\n' >&2
}

trap cleanup EXIT
```

`EXIT` is a special event supported by the shell, not a kernel signal like `SIGTERM`. It runs when the shell terminates along paths supported by the trap mechanism, **cannot run after SIGKILL**, and is not guaranteed to run in every scenario such as power loss, kernel crash, or an `exec` command replacing the process before it gets a chance to run.

### 9.3. Avoid Only Logging and Forgetting to Exit

Example:

```bash
trap 'printf "Saw TERM\n" >&2' TERM
```

If the handler only prints a log and does nothing else, the script **may continue running** after handling the trap. If the goal is to stop, design an explicit exit path, such as `exit 143`, while ensuring proper cleanup. A `TERM` signal does not necessarily force termination once a handler has altered default behavior.

## 10. Complete Bash Pattern: Cleaning Up Temp Files and Preserving Status

Goals of the following script:

1. Create a **new** temporary directory using `mktemp -d`.
2. Write the sample file only inside that exact directory.
3. Register `trap EXIT` to clean up the sample file when the script exits through supported paths.
4. When receiving `SIGINT`/`SIGTERM`, choose exit codes `130`/`143`, and let the **EXIT trap** perform cleanup.
5. Preserve the main task's error code instead of accidentally returning `0` because `printf` or `rm` succeeded.
6. If temporary resources cannot be deleted and the preceding task succeeded, return an error so the caller does not receive a false success.

### 10.1. Self-Contained Demo Script

```bash
#!/usr/bin/env bash

(
  set -u

  temp_dir="$(mktemp -d)" || {
    printf 'error: failed to create temporary directory\n' >&2
    exit 1
  }

  cleanup() {
    local original_status=$?
    trap - EXIT

    # Only delete the directory created by mktemp in this exact run.
    if [[ -n ${temp_dir:-} && -d $temp_dir ]]; then
      if rm -r -- "$temp_dir"; then
        :
      else
        printf 'error: failed to clean up temporary directory\n' >&2
        if (( original_status == 0 )); then
          original_status=1
        fi
      fi
    fi

    exit "$original_status"
  }

  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  if ! printf '%s\n' 'data=demo' > "$temp_dir/sample.txt"; then
    printf 'error: failed to write sample data\n' >&2
    exit 1
  fi

  printf 'Created temporary data and finished task\n'
)
```

**Scope note:** the example uses Bash, `mktemp`, `rm`, and `trap`; it suits Unix systems with the corresponding tools. The subshell `(...)` isolates variables and traps from the interactive shell. Use the example only in a **test environment**: even automatic cleanup is a file-deletion operation, so read and understand it before running.

### 10.2. Why Save `$?` at the Start of the `EXIT` Handler?

On the line:

```bash
local original_status=$?
```

the status is expanded **before the `local` builtin runs**, so `original_status` receives the value of `$?` when the handler begins. From then on the code uses the **saved variable**, without re-reading `$?` after `trap`, `[[ ... ]]`, `rm`, or `printf`.

However, in scripts with command substitution, avoid the `local result=$(command)` pattern if you want to preserve `command`'s code, because the `local` builtin's exit status can mask the substitution's code. In the handler above, `$?` is a **special parameter**, invoking no additional program in the assignment.

When cleanup finishes with:

```bash
exit "$original_status"
```

the script returns the chosen code, instead of accidentally returning the status of `rm` or a log line. `trap - EXIT` is called before leaving the handler to unregister the used trap, avoiding unexpected looping during cleanup.

### 10.3. Why Use `trap EXIT` Instead of Repeating Cleanup in Every Branch?

If a script has many `if`, `return`, or `exit` statements, calling `rm` separately in each branch is easy to forget or invoke twice. A unified cleanup path makes the logic easier to verify. However:

- **`SIGKILL`** prevents traps from running in the signaled process.
- Power loss, kernel crash, or forced kill can leave **stale temporary directories behind**.
- A child process holding or using temp files can cause cleanup to fail or trigger business errors.
- When applications write real data, cleanup must also handle **transactions, locks, staging files, and resource-closing order**.

Thus, `trap EXIT` is a **risk-reduction measure**, not a guarantee that resources will be clean in every circumstance.

### 10.4. Idempotency: Cleanup Should Tolerate Being Re-Run

The code checks if the directory exists before deleting it. In real applications, cleanup should be designed to be **idempotent** as far as possible: calling it again does not corrupt data, and an already-deleted resource is not treated as an unrecoverable failure.

Do not build cleanup solely around an unvalidated directory name variable. If a privileged script runs with `temp_dir` empty or accidentally pointing to an important directory, recursive deletion is very dangerous. **Path provenance and scope must be strictly controlled**.

## 11. Waiting on Child Programs: A Signal to Parent May Not Stop Children

A shell script may spawn multiple processes:

```text
         Parent Bash script
          /       |       \
         v        v        v
     worker A  worker B  logger
         \        |        /
            pipeline
```

**A signal sent only to the parent** does not automatically guarantee all descendants receive the signal. Conversely, Ctrl+C sent to the **foreground process group** can affect multiple processes, including descendants in the foreground group.

This difference explains why a script stops yet a `worker` keeps running, holding a file lock or continuing to write to temp files: **the full lifecycle of child processes** was not adequately designed.

### 11.1. Save PIDs of Processes You Launch

```bash
worker_one &
pid_one=$!

worker_two &
pid_two=$!
```

This is a **syntax pattern**, where `worker_one`/`worker_two` are hypothetical commands; do not run without identifying exact programs. `$!` is read immediately after the corresponding background call to retain the exact PID/job the shell is tracking.

In real scripts, you need to:

- Save the identifier of each job/process you create.
- Decide the **stop order** based on dependencies between workers.
- Send appropriate stop requests to the exact processes, without relying on broad name searches.
- `wait` and record the status of each child still within the shell's management scope.
- Guard against race conditions and PID reuse if monitoring over long periods.

### 11.2. Signals During Bash `wait`

```bash
if wait "$child_pid"; then
  printf 'Child succeeded\n'
else
  status=$?
  printf 'Child exited with code %s\n' "$status" >&2
fi
```

`wait` returns the status of a job the shell can manage. If a trapped signal arrives at the shell while waiting, Bash may cause `wait` to return per interrupt rules and execute the trap; in that case `wait`'s status does not necessarily mean the child has finished. **Do not assume the child died just because `wait` was interrupted**.

When handling this case, design a clear state machine: **stop requested? child still alive? child awaited/reaped?** Avoid blindly calling `kill` on a long-saved PID without verifying identity/process ownership.

### 11.3. Do Not Rely on `kill parent` to Eliminate the Entire Process Tree

A parent can launch child processes and exit; the child processes can keep living per OS and supervisor policies. Some workers create their own process group/session.

If you need to stop an entire **group of work**, use a monitoring mechanism that manages the **process tree/group/job/container** of the runtime, rather than cobbling together `pkill` by name or `kill` with negative PIDs. Group-wide operations require very clear permission boundaries, because the wrong process group can stop the shell itself or other jobs.

## 12. Safe Stop-Request Workflow: Gentle First, Forced Later

A general operational workflow:

1. **Identify the exact job and owner:** service name, process ID, session, job, or container; verify the job matches granted permissions.
2. **Check the official stop interface:** API, service manager stop command, job scheduler, or in-app mechanism. Usually prefer this over raw signals.
3. **Stop accepting new work** if supported by the app, to avoid continuously creating partially written jobs.
4. **Send a handleable stop request** (on Unix typically `SIGTERM`), strictly within the verified scope.
5. **Monitor and wait** for a duration defined by operational procedures; check whether tasks are still serving/writing data.
6. **Escalate in a controlled manner** when unable to stop: inspect logs, lock files, child processes, and policies permitting forced termination.
7. **Terminate forcefully if truly authorized and necessary**; afterward inspect resources, temp files, data state, incomplete transactions, and leftover children.

Do not treat step 7 as the default. For databases, storage, or migration tasks, a forced kill can require recovery via **transaction logs, backups, or a dedicated runbook**, not simply deleting a temp file.

### 12.1. Do Not Assume "SIGKILL Definitely Takes Effect Instantly"

`SIGKILL` cannot be caught or ignored by a process, yet OS completion of termination still depends on process state. For example, a process in **uninterruptible kernel sleep** may not vanish from the process list immediately. Do not send repeated signals uncontrollably; diagnose resource and kernel state if the process remains.

### 12.2. Automatic Retries Must Not Forget Cleanup and Partial Data

If a job fails or is stopped while writing:

```text
Receive request → Create temp data → Write result → Commit/rename → Complete
```

then before retrying you must know **which step** the work reached. Sending SIGTERM or KILL does not guarantee "rolling back" every written byte. When critical side effects exist, use idempotent designs, staging files, transactions, or application-supported resume mechanisms.

## 13. One Signal Does Not Mean a Fixed Sequence of Events

By now it is clear that steps do not always unfold like:

```text
SIGTERM → handler → clean up → child stops → exit 143
```

Reality can look like:

```text
SIGTERM → parent waiting on child → trap runs late
                                  → child still running
                                  → cleanup fails to remove file
                                  → supervisor requests stronger stop
```

Or:

```text
SIGINT from Ctrl+C → all foreground stages receive signal
                   → consumer exits first
                   → producer writes to closed pipe → SIGPIPE/EPIPE
                   → shell reports unexpected pipeline status
```

Therefore, **no single shell command guarantees cleanup of the entire application**. The solution comes from designing the lifecycle, preserving error codes, using proper IPC protocols, checking state, and using a supervisor when needed.

## 14. PowerShell on Windows: Ctrl+C, `Stop-Process`, and `try/finally`

On Windows, Ctrl+C in a **console** can be delivered as a **console control event** to eligible processes, while the PowerShell host has its own pipeline cancellation mechanism. That **is not the same POSIX `SIGINT` kernel call** as when a Linux terminal emits a signal.

| Situation | Bash on Unix | PowerShell on Windows |
| --- | --- | --- |
| Ctrl+C in terminal | Usually sends `SIGINT` to foreground process group | Console/host handles cancellation event; do not assume parity with all POSIX handlers |
| Request stop via CLI | `kill -s TERM PID` | `Stop-Process -Id PID` or appropriate API/service manager |
| Forced stop | `SIGKILL` | Windows process termination mechanism; not 1-to-1 with `SIGKILL` |
| Script cleanup | `trap`/shutdown logic | `try/finally`, PowerShell `trap`, and host-specific APIs within lifecycle limits |
| Exit code after native command | Bash numeric `$?` | PowerShell `$LASTEXITCODE` for native executable; `$?` is Boolean |
| Stop service | Unix-appropriate service manager | Typically API/Service Control Manager, `Stop-Service` when authorized |

**Pitfall to avoid:** do not teach that `Stop-Process` on Windows "is SIGTERM," or that `Stop-Process -Force` "is SIGKILL." Their underlying mechanisms and parameter handling differ. In particular, `-Force` on `Stop-Process` relates to **bypassing confirmation prompts** in appropriate scenarios; do not view it as a gentle-first, forceful-second shutdown layer.

### 14.1. Inspect the Exact Process Before Acting

```powershell
# Example using a verified variable solely for observation:
$TargetPid = 12345
Get-Process -Id $TargetPid -ErrorAction SilentlyContinue |
    Select-Object Id, ProcessName, StartTime
```

`12345` is only an **illustrative number**, which could collide with a real PID on the machine; never use it to send a stop command. `StartTime` or `ProcessName` are properties that help cross-check, yet do not by themselves prove ownership/task identity.

When **authorized and the exact target is verified**, the tool can be used:

```powershell
# SYNTAX TEMPLATE; DO NOT run with the illustrative PID above.
Stop-Process -Id $TargetPid
```

`Stop-Process` on Windows can terminate a process **without giving it an arbitrary application cleanup protocol**. For services or processes with a dedicated shutdown API, prefer the **published stop interface** instead of calling Stop-Process directly.

### 14.2. `try/finally` Cleans Up Resources While Control Still Runs

In PowerShell, a common pattern:

```powershell
$state = [pscustomobject]@{
    ResourceName = 'demo'
    Closed       = $false
}

try {
    Write-Output "Using $($state.ResourceName)"
}
finally {
    $state.Closed = $true
    [Console]::Error.WriteLine("Cleanup: Closed=$($state.Closed)")
}
```

`finally` executes when control flow leaves the `try` block along paths where the runtime still has a chance to run cleanup (including many catchable errors). It is suited for releasing objects, closing files, or completing resource-management steps.

**Do not promise** that `finally` definitely runs if the PowerShell process is terminated at the OS level, power fails, or the host closes abruptly. With Ctrl+C, timing and cleanup capability also depend on the PowerShell host, running command, and cancellation mechanism — test on the deployed runtime/version.

### 14.3. Native Commands and PowerShell Exit Codes

Example on Windows with `cmd.exe`:

```powershell
& cmd.exe /d /c "exit /b 7"
$nativeStatus = $LASTEXITCODE
Write-Output "Native process returned code $nativeStatus"
```

`$LASTEXITCODE` reflects the code of the most recently run native command. `$?` in PowerShell is the Boolean success status of the most recent PowerShell command/pipeline and **can be overwritten by the next command**. To record why a job was cancelled, collect **status, logs/diagnostics, and cancellation mechanism** together, rather than inferring solely from a numeric code.

### 14.4. On Unix, PowerShell Is Still Subject to OS-Level Unix Mechanics

PowerShell 7+ can run on Linux/macOS via `pwsh`. When running as a Unix process, it is subject to Unix process IDs and signals, yet **how the PowerShell engine and each host convert signals into pipeline cancellation/traps does not necessarily match Bash**. Do not copy Bash's `trap 'exit 130' INT` code verbatim into a PowerShell script.

When supporting both Windows and Unix, script documentation should specify the OS, PowerShell version, Ctrl+C semantics, and corresponding resource-recovery approach.

## 15. CMD/Windows: `taskkill`, Batch, and Cleanup Limits

In CMD, an administrator can inspect or request stopping a process using Windows tools such as:

```bat
REM SAMPLE FOR ILLUSTRATION ONLY, 12345 IS NOT AN AUTHORIZED PID TO STOP:
tasklist /FI "PID eq 12345"
```

`tasklist` is an inspection tool. When authorized and knowing the exact PID, the syntax is:

```bat
REM DO NOT run with an illustrative PID or an unmanaged process.
taskkill /PID 12345
```

Depending on the process type and environment, `taskkill` may behave differently; **do not assume the command above is equivalent to Unix `SIGTERM`**.

### 15.1. `/F` and `/T` Can Significantly Widen Impact

| Option | Commonly Documented Meaning | Risk |
| --- | --- | --- |
| `/PID N` | Targets process with PID `N` | PID can be wrong or reused |
| `/IM NAME` | Targets process by image name | Can match multiple instances outside the task |
| `/F` | Requests forceful termination | May prevent application-level cleanup from finishing |
| `/T` | Terminates associated child processes per tool mechanics | Easily affects multiple tasks if the wrong parent is selected |

Do not use `/IM` with generic names like `python.exe`, `node.exe`, or `cmd.exe` to "clean up the whole system." Do not add `/F /T` out of habit without confirming the entire affected scope and having authorization.

### 15.2. Ctrl+C in Batch Is Not POSIX `SIGINT`

When running `.bat`/`.cmd` files in CMD, Ctrl+C or Ctrl+Break can trigger console control mechanisms and sometimes a prompt like **"Terminate batch job (Y/N)?"**. Whether the prompt appears depends on launch method/host/version; do not treat it as a stable machine-readable API.

A batch file using:

```bat
@echo off
echo Processing...
exit /b 0
```

only runs `exit /b 0` if execution control reaches that line. If the process is forcefully terminated by the operating system, the batch script **is not guaranteed** an opportunity to run any cleanup labels or commands at the end of the file.

### 15.3. Windows Job Objects and Service Manager

For complex tasks with multiple children, Windows provides **Job Objects** and lifecycle management mechanisms at the application/supervisor level. For Windows services, use the appropriate **service management interface** instead of manual `taskkill`.

Just because a Windows command contains the word "kill" does not permit assuming it behaves like Unix `kill -TERM`/`kill -KILL`. Consult documentation and test on the exact runtime.

## 16. Environments That Alter How Signals Reach a Process

### 16.1. SSH, Containers, and CI Runners

A process may run:

- Directly in a terminal.
- Over SSH with or without a PTY.
- Inside a container managed by a supervisor.
- In CI with runner-controlled timeouts/cancellations.
- Under a service manager or scheduler without an interactive terminal.

Without an appropriate PTY, **a user's keyboard Ctrl+C will not necessarily send `SIGINT` properly to all job children**. In containers/services, stopping mechanics also depend on PID 1, signal forwarding, process groups, and the launcher.

For example, a container management command may send a **stop request first**, wait a while, and then force termination per runtime policy. Timeout values, default signals, and behavior depend on configuration; read the exact documentation of the tool in use before operating.

### 16.2. Shell Scripts Do Not Replace Process Managers

Complex cases should use a supervisor responsible for:

- Registering and tracking children.
- Stopping acceptance of new work.
- Sending appropriate signals to the right work group.
- Waiting, verifying, and recording completion status.
- Cleaning up leftover processes and partial data per runbook.

`trap` in a Bash script is only one part of this design; it does not replace a process-tree/job management system or data transactions.

### 16.3. Git Bash/MSYS on Windows Is Not a Linux Kernel

When using Git Bash on Windows, several utilities and signals are emulated by the runtime. The exact same Bash snippet may behave differently than on WSL/Linux when sending `SIGTERM`, receiving Ctrl+C, or managing native Windows processes. To test POSIX knowledge, prefer a **real Linux/Unix/WSL environment** for scenarios sensitive to process groups and signal dispositions.

## 17. Symptom-Based Troubleshooting Table

| Symptom | Possible Cause | Safe Diagnostic Direction |
| --- | --- | --- |
| Pressed Ctrl+C but program keeps running | Handler catches/ignores SIGINT, terminal raw mode, host translates key differently, or job runs outside foreground group | Check terminal/PTY, foreground job, and signal disposition per program docs |
| Ctrl+C stops pipeline but workers remain | Child detached process group/session, or parent exited while child remained alive | Inspect process tree and supervisor mechanism; do not `pkill` by broad name |
| Ctrl+Z makes window "freeze" | Job received `SIGTSTP` and is in stopped state | `jobs`/`ps` to inspect; `fg`/`bg` exact job if permitted |
| `kill -s TERM PID` returns success yet PID persists | Signal delivered, handler delayed, process waiting, or other state | Re-verify identity/state after waiting; do not immediately send KILL |
| `kill` reports "Operation not permitted" | Insufficient permissions on target process | Check permissions and account; do not escalate privileges arbitrarily |
| `kill` reports "No such process" | PID did not exist at send time or already changed | Check race, PID reuse, and PID source |
| `kill -0` returns `0` yet job makes no progress | Process existing does not mean job is running normally | Check status/health check/logs and wait |
| `wait PID` reports cannot wait | PID is not a manageable child/job of shell or already handled | Use `wait` only for shell-tracked tasks |
| Shell script has TERM trap yet does not stop | Handler only logs and returns to loop | Design explicit exit/cancellation path, not just printing a message |
| `trap EXIT` did not run after stop | Received SIGKILL, runtime forcefully aborted, or crashed | Build out-of-process recovery; do not promise trap always runs |
| Trap code prints wrong exit code | `printf`, `rm`, test ran before capturing `$?` | Assign code at start of handler and use saved variable |
| Cleanup deleted wrong directory | Uncontrolled temp path, empty/overwritten variable | Delete only paths created by script itself; validate scope |
| Pipeline returns `141` or "Broken pipe" | Consumer closed read end, producer kept writing | Check `SIGPIPE`, `PIPESTATUS`, `pipefail`, and pipeline intent |
| Script exited yet lock file remains | Child still running, worker holds descriptor, or app skipped cleanup | Inspect entire lifecycle and resource owner |
| PowerShell `Stop-Process` differs from `kill -TERM` | Termination mechanism differs from Unix | Use Windows-appropriate shutdown API/service manager |
| Batch still returns `0` after error | `exit /b 0` line or `echo` masked previous code | Save `%ERRORLEVEL%` promptly; check batch block expansion |
| Container reported stopped yet children remain | Signal forwarding/PID 1/process groups did not behave as expected | Check runtime/supervisor and timeout policy |

### 17.1. Step-by-Step Debugging Workflow

When a task does not stop as expected:

1. **Identify:** determine the exact process/job/container, ownership, and stop goal.
2. **Request source:** Ctrl+C in which terminal, `SIGTERM` from which script, or service manager stop API?
3. **Recipient:** single PID, foreground process group, child tree, or container?
4. **Signal/operation:** can it be caught, ignored, or require special handling? On Windows, is it a console event?
5. **Response:** read exit code, process state, logs, and error messages; do not guess from a single number.
6. **Cleanup:** inspect temp files, partial data, children, sockets, lock files, and retry behavior.
7. **Escalation:** force only after verifying scope, permissions, consequences, and operational procedure.

### 17.2. Observation Commands That Do Not Send Stop Signals

On Bash/Unix with appropriate tools:

```bash
jobs -l
ps -p "$pid" -o pid=,ppid=,stat=,comm=
kill -l
trap -p
```

Commands using `$pid` assume **you already have a valid positive PID**. `jobs` tracks only jobs of the current shell; `ps` views OS processes within permission scope; `trap -p` views only the current shell's traps.

In PowerShell:

```powershell
Get-Process | Select-Object -First 5 Id, ProcessName
```

This command only **observes** part of the process list without stopping any process. When assessing a specific service, use the service manager tool with appropriate permissions.

## 18. Practice Exercises with Solutions

### Exercise 1 — Are the Three Ways of Requesting Stop the Same?

**Question:** A user presses Ctrl+C in a Linux terminal, an administrator sends `SIGTERM` to a PID, and another process sends `SIGKILL`. Are they identical in scope and cleanup?

**Answer:** No. Ctrl+C normally causes the terminal to send `SIGINT` to the foreground process group. `SIGTERM` is a catchable/handleable signal sent to a chosen target. `SIGKILL` cannot be caught/ignored and does not allow the process to run cleanup handlers. Signal reception scope and cleanup opportunities differ.

### Exercise 2 — Which Signals Cannot Be Trapped?

**Question:** Can you use `trap 'cleanup' KILL` and guarantee `cleanup` runs?

**Answer:** No. `SIGKILL` and `SIGSTOP` cannot be caught, blocked, or ignored by a Unix process. Prior cleanup might have run, yet **SIGKILL itself does not trigger traps**.

### Exercise 3 — Is Ctrl+Z the Same as "Stopped Completely"?

**Answer:** No. In a Unix terminal with job control, Ctrl+Z typically sends `SIGTSTP` and **pauses** the foreground job. The job still exists and can be resumed with `fg`/`bg` when appropriate. That differs from terminating the process and returning an exit status.

### Exercise 4 — Does Ctrl+D Send a Signal?

**Answer:** Typically **no**. In canonical terminal mode, Ctrl+D is a mechanism indicating EOF under appropriate conditions, not `SIGINT`. A program may choose to exit when stdin hits EOF, but that is data-reading logic.

### Exercise 5 — Why Doesn't Successfully Sending TERM Prove the Job Stopped?

```bash
kill -s TERM "$child_pid"
```

**Answer:** The signal-sending command only confirms the request was handled at the OS level or reports a corresponding error. The process might install a handler, delay shutdown, or be waiting. For jobs created and tracked by the shell, `wait "$child_pid"` and state verification are required.

### Exercise 6 — Recognizing the Risk of PID `0`

A colleague plans to use:

```bash
kill -s TERM 0
```

to "stop only the current process."

**Answer:** Unsafe. On Unix, PID value `0` in `kill` typically targets the **current process group**, not just the current shell process. It can stop multiple tasks. Do not run it; verify the exact PID/job and scope first.

### Exercise 7 — Does `kill -0` Prove the Right Application Is Alive?

**Answer:** No. It typically checks existence/permission to send a signal **at the time of the call**, without proving the process is the right job or that the PID has not been reused; nor does it prove application health. Identity verification and lifecycle tracking are needed.

### Exercise 8 — Saving the Code After `wait`

```bash
(
  ( exit 7 ) &
  child_pid=$!
  wait "$child_pid"
  status=$?
  printf 'status=%s\n' "$status"
)
```

**Answer:** In typical Bash/Unix, prints `status=7`. `$!` saves the newly created job and `status=$?` is assigned immediately after `wait`. Do not print logs before saving the code.

### Exercise 9 — Does a Log-Only `trap` Stop the Script?

```bash
trap 'printf "Received TERM\n" >&2' TERM
```

**Answer:** Not necessarily. Because the handler changed `SIGTERM`'s default behavior, after printing the log the shell may continue. To stop, design an explicit `exit`/cancellation flag and cleanup, e.g., having the handler call `exit 143` for the EXIT trap to handle.

### Exercise 10 — Preserving the Original Error Code in Cleanup

```bash
cleanup() {
  printf 'cleanup\n'
  exit $?
}
```

**Question:** Why can this report `0` even when the main task just failed?

**Answer:** `$?` at `exit` reflects `printf`, which just succeeded. Capture the code **before** the log line:

```bash
cleanup() {
  status=$?
  printf 'cleanup\n' >&2
  exit "$status"
}
```

Real traps must also avoid recursion and define resource cleanup order. This minimal example only illustrates preserving status.

### Exercise 11 — Why Is Cleanup Not Guaranteed After SIGKILL?

A script creates a temporary file and sets `trap cleanup EXIT`. Later, the system forcefully terminates the script with SIGKILL.

**Answer:** The process gets no chance to run the `EXIT` trap when hit with SIGKILL. Temp files may remain. External recovery/collection mechanisms are needed; do not treat traps as atomic transactions or cleanup guarantees under all conditions.

### Exercise 12 — Parent Exits, Child Still Running?

**Answer:** Possible. Stopping a parent PID does not automatically ensure every child in another process group/session receives the signal. A lifecycle management model for the work group is needed: identifying each child, signal forwarding, `wait`, and properly configured supervisor/job/container.

### Exercise 13 — Is `SIGPIPE` Always a Data Error?

```bash
some_producer | head -n 1
```

**Answer:** No. `head` may intentionally read one line and close its read end; the producer still writing can hit `SIGPIPE`/`EPIPE`. The result may **meet the goal** even though the pipeline code is nonzero with `pipefail` enabled. Yet if the consumer closed due to a real error, inspect logs/codes per stage rather than ignoring all broken pipes.

### Exercise 14 — Is Windows `Stop-Process -Force` Equivalent to SIGKILL?

**Answer:** Should not be viewed as a 1-to-1 mapping. `Stop-Process` uses Windows/PowerShell mechanics; `-Force` does not turn it into a POSIX signal and relates to confirmation handling per cmdlet. To stop a service with cleanup, prefer the official stop interface rather than Stop-Process directly.

### Exercise 15 — Why Is `try/finally` Insufficient to Protect Data?

**Answer:** `finally` is a useful cleanup tool while the runtime still controls execution flow. It is not guaranteed to run if the process is forcefully terminated by the OS, power fails, or the app crashes unexpectedly. Data requires transactions, safe file writes, backup/recovery, or appropriate idempotent strategies.

### Exercise 16 — Workflow for Handling a Hung Process

**Requirement:** Outline an action workflow without sending kill to an unidentified PID.

**Answer:** Verify job/process owner and permissions; prefer stop API/service manager; send a handleable stop request to the exact scope if needed; monitor and wait per runbook; inspect children/lock files/state; use forced measures only when authorized and data loss is accounted for; finally verify cleanup/recovery and record exit codes/logs.

## 19. Takeaways

- **Ctrl+C, SIGTERM, and SIGKILL are not the same.** On Unix, Ctrl+C usually sends `SIGINT` to the foreground process group; `SIGTERM` can be handled; `SIGKILL` cannot be trapped or ignored.
- **Target accuracy matters more than signal-sending syntax.** PID, job ID, process group, and child tree differ; do not use `kill 0`, negative PIDs, broad `pkill` by name, or `taskkill /F /T` without verifying scope and permissions.
- **A sent signal does not mean the process has stopped.** Use `wait` for children/jobs the shell can manage, monitor supervisors, and check health/exit status.
- **`trap EXIT` aids cleanup on many exit paths**, yet does not run after SIGKILL, crashes, or power loss. Cleanup must limit scope, should be idempotent, and needs out-of-process recovery strategies.
- **Save `$?` before logging or cleaning up**, especially in traps; do not let `printf`, `rm`, or another command mask the initial error code. Codes `130`/`143`/`137` often seen in Bash are conventions, not immutable meanings across all systems.
- **Parent and child have separate lifecycles.** Stopping the parent does not automatically stop the entire tree; terminal Ctrl+C can affect the entire foreground group. Pipelines and `SIGPIPE` must be interpreted according to data-processing intent.
- **PowerShell/CMD on Windows have control mechanisms distinct from POSIX signals.** `Stop-Process`, `taskkill`, Ctrl+C, and `try/finally` cannot mechanically replace Bash `kill`/`trap`.
- **When critical data is involved, prioritize graceful shutdown and runbooks:** verify process identity, stop accepting new work, wait for cleanup, force only when necessary, and verify recovery afterward.
