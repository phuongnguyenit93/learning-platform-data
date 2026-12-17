# Signal Handling Limits and Uncatchable Cases

On Unix-like systems, a **signal** is a mechanism by which the operating system or another process notifies a process of an event such as a stop request, a terminal interrupt, a memory access fault, or a child process state change. A shell can use `trap` to control responses to **some** signals, such as `SIGINT` or `SIGTERM`. However, not every signal is catchable, not every handler runs immediately, and there is no promise that cleanup code will execute in every situation.

This lesson belongs to the **Signals and Cleanup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the command-line environment, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, and differences between Bash and PowerShell for safe, testable automation.

The central question is: **"When a script is interrupted, what can it do to clean up; and when can it do nothing at all?"** Answering this requires separating POSIX signals, job/process group rules, how shells execute traps, resource ownership, OS limits, and policies for handling incomplete results.

**Learning Objectives**

- State what a signal is and distinguish **generating/sending a signal**, **delivering/receiving a signal**, **handling a signal**, and **process termination**.
- Know why `SIGKILL` and `SIGSTOP` **cannot be caught, ignored, or blocked** by a normal signal handler or `trap`.
- Distinguish `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGPIPE`, `SIGCHLD`, and signal-generation conditions.
- Understand the limits of Bash `trap` and POSIX `sh` when the shell waits on a foreground command, waits on a child, runs a subshell, or receives multiple signals.
- Recognize that `EXIT` is a shell trap event, **not a POSIX signal**; distinguish normal cleanup from unguaranteed cleanup.
- Design cleanup with clear ownership, idempotency, and without overwriting the original error's exit code.
- Appropriately handle child processes, signal forwarding, timeouts, and potentially partially written data.
- Understand why PowerShell on Windows cannot map every POSIX signal verbatim to `trap` or `Ctrl+C`.
- Practice using read-only exercises without sending destructive signals to arbitrary processes.

## 1. A Signal Is Not an Ordinary Function Call

When calling a Bash function, code actively transfers execution control to that function. When a process **receives a signal**, the event can arrive **asynchronously** relative to the main code flow. The process cannot always choose when it arrives or reacts.

~~~text
Terminal / OS / another process
              |
              | signal (SIGINT, SIGTERM, ...)
              v
      Process receiving signal
              |
       +------+------+
       |             |
  Customizable    Not customizable
  disposition        |
       |          SIGKILL,
  Handler/ignore/ SIGSTOP
  default action
       |
  Effect per runtime/OS
  semantics
~~~

For a handleable signal, a process has the following reaction modes per OS mechanics:

- **Default action:** default behavior such as terminate, stop, continue, or ignore.
- **Catch/handler:** installing a function/mechanism executed when the signal is delivered.
- **Ignore:** requesting to ignore the signal in supported cases.
- **Block/mask:** deferring signal delivery in supported cases, usually at the OS API level.

Not every signal supports all four forms. In particular, `SIGKILL` and `SIGSTOP` are designed so a process cannot disable them by catching, ignoring, or blocking.

### 1.1. A Signal Does Not Carry a Ready-Made "Business Result"

A process receiving `SIGTERM` may not exit instantly if it has a handler and decides to clean up. A process hit by `SIGKILL` gets no chance to run its own handler. Conversely, a script calling `exit 1` can fail **without receiving any signal at all**.

Therefore, separate:

| Fact | Meaning |
| --- | --- |
| Signal **sent** | Sender asked the kernel to deliver the signal to the target |
| Signal **delivered/handled** | Process actually received and reacted per its disposition |
| Process **terminated** | No longer running and has an exit status per parent/supervisor mechanics |
| Cleanup **completed** | Resources needing cleanup were handled per contract |
| Work **succeeded** | Final output satisfies business criteria |

Never equate "sent SIGTERM" with "all temp files have been deleted."

## 2. Signals Commonly Encountered in Shell Scripts

| Signal | Common Situation | Notes |
| --- | --- | --- |
| `SIGINT` | Interrupt request, usually terminal Ctrl+C | Catchable/ignorable; Ctrl+C involves foreground process group |
| `SIGTERM` | Termination request, usually default `kill` or supervisor | Catchable; used to request a controlled stop |
| `SIGHUP` | Terminal/session hangup or supervisor signal by convention | How apps interpret it depends on the program |
| `SIGQUIT` | Quit request, usually terminal keystroke like Ctrl+\ when configured | Default action differs from SIGINT on many Unix-like systems |
| `SIGPIPE` | Writing to a pipe with no remaining reader, per config | Not always an "application bug" |
| `SIGCHLD` | A child's state changed | Prone to races if managed manually with traps |
| `SIGALRM` | Timer/alarm from OS/API | Do not assume portable shells always provide this timer |
| `SIGUSR1`, `SIGUSR2` | Signals reserved for app conventions on Unix-like systems | Must define a contract; never guess meaning |
| `SIGSTOP` | Force stop/suspend process | **Cannot be caught, ignored, or blocked** |
| `SIGCONT` | Allow paused process to continue | Used in job control; does not prove task completed |
| `SIGKILL` | Force process termination | **Cannot be caught, ignored, or blocked** |

Signal numbers vary across platforms. Do not rely on `SIGTERM = 15` or `SIGINT = 2` as a rule across **every** Unix-like system; use signal names when the CLI/API supports them.

Example observing signal names in Bash:

~~~bash
# List only; sends no signals.
kill -l
~~~

`kill` in a shell may be a builtin; systems also provide `/bin/kill`. Exact `kill -l` formatting depends on shell/OS.

### 2.1. Use Names Instead of Numbers Whenever Possible

~~~bash
# Illustrative syntax only; do not run against arbitrary PIDs.
# kill -TERM "$child_pid"
# kill -INT "$child_pid"
~~~

Signal names make intent clear and reduce reliance on signal numbers. When you truly need to cancel a task, signal only processes **owned and verified by the script itself**, never acting on stale PIDs from logs.

## 3. SIGKILL: The Uncatchable, Uncleanable Case

`SIGKILL` is a signal asking the kernel to forcefully terminate a process within permitted authority. The application gets no chance to run a `SIGKILL` signal handler, and therefore cannot:

- Run Bash `trap 'cleanup' KILL` to delete files.
- Invoke a Python/C/PowerShell handler inside the killed process.
- Ask to "catch the signal and write one last log."
- Recover an in-progress write transaction via code **inside the terminated process**.

Attempting to register a handler for `SIGKILL` is invalid:

~~~bash
# DO NOT USE as a cleanup mechanism:
# trap 'printf "Cleaning up\n"' KILL
~~~

Bash cannot install a trap for a signal the OS forbids catching. An example may report an error like "invalid signal specification" or similar depending on the shell, rather than creating an active handler.

**Do not test `kill -KILL` on your shell, system PIDs, active services, or processes with real data** to verify this behavior. Being uncatchable is an OS constraint; you do not need to destroy processes to learn it.

### 3.1. Why Does the OS Need SIGKILL?

If every process could block every stop request, a hung or severely buggy process could never be terminated by administrators or the system per policy. `SIGKILL` provides kernel-level enforcement.

Even so, "SIGKILL always makes a process vanish instantly under all circumstances" is also too strong a claim: some processes may temporarily delay releasing resources due to kernel states (e.g., uninterruptible I/O on some systems), and namespaces/permissions can affect observed outcomes. The core point is that **a process cannot catch or ignore SIGKILL to run cleanup**.

### 3.2. What Remains Behind After SIGKILL

After forced termination, the OS normally frees process-bound kernel resources such as memory and file descriptors per kernel rules. Yet it **does not automatically**:

- Delete temporary files created by the application.
- Restore a partially written file to its prior version.
- Undo outbound requests sent to external services.
- Roll back database work if operations were not designed transactionally.
- Confirm that other child/grandchild processes also stopped.
- Write a "cleanup completed" report from the killed process's code.

Therefore, reliable systems must have a **post-restart recovery plan**, not just a shell trap.

## 4. SIGSTOP: Pauses Execution, Not Termination

`SIGSTOP` puts a process into a **stopped/suspended** state per OS mechanics. It too **cannot be caught, ignored, or blocked**.

Unlike `SIGKILL`:

- `SIGSTOP` **does not mean the process has exited**.
- A stopped process normally executes no user code, so cleanup also makes no progress.
- The process can be resumed with `SIGCONT` if conditions permit.
- A job in `Stopped` state has no final exit result to declare success or failure.

Rules for observing stop and continue transitions can differ between Bash job control, `wait` with status options, and OS APIs. Never read `Stopped` in `jobs` as "task completed."

### 4.1. Ctrl+Z Differs from SIGKILL

In a Unix-like terminal with default configuration, Ctrl+Z usually makes the terminal send `SIGTSTP` to the foreground process group. `SIGTSTP` is **catchable/ignorable** (unlike `SIGSTOP`), though programs may leave default behavior to pause themselves.

Users can normally use `fg` or `bg` in an interactive shell to resume a stopped job. Yet **resuming** is just changing run state; the final exit code arrives only when the job actually finishes.

### 4.2. Do Not Treat a Stop Command by Printing "Cleanup Done"

If a script holds temp files and gets `SIGSTOP`, traps have no chance to run while paused. Temp files can stay on disk, and other processes can still see partial output. That is why you should record **Pending/Stopped** rather than **Complete**.

## 5. What Is a Bash Trap and What Is It Not?

Basic syntax:

~~~bash
trap 'printf "Received SIGTERM\n" >&2' TERM
trap 'printf "Received SIGINT\n" >&2' INT
~~~

When Bash receives a trappable signal under suitable execution conditions, it can execute the registered command string. Note:

1. `trap` takes **shell code**, not an independent OS callback able to run at any arbitrary instant.
2. Bash normally executes traps at a **safe point in the shell runtime**, which can be deferred while waiting on a foreground command.
3. A Bash trap does not automatically handle an entire **process group** or grandchild processes.
4. A trap can be replaced by another `trap` registered for the same signal.
5. Traps are not guaranteed to run if the process receives `SIGKILL`, `SIGSTOP`, suffers a kernel crash, power loss, or certain other forced terminations.
6. A handler does not dictate the final exit code if execution continues afterward or alters status.

Example registering and logging only, **sending no signals**:

~~~bash
#!/usr/bin/env bash

on_int() {
    printf 'INT requested\n' >&2
    exit 130
}

on_term() {
    printf 'TERM requested\n' >&2
    exit 143
}

trap on_int INT
trap on_term TERM

printf 'Running a demonstration. Press Ctrl+C to request stop.\n'
sleep 5
printf 'Task completed normally\n'
~~~

When practicing in a separate terminal, Ctrl+C can send `SIGINT` to the **foreground process group**, potentially including both the shell and `sleep`. In some setups, Bash waiting on a foreground command handles traps differently; **never promise "INT requested" always appears before `sleep` changes state**. Practice only in a test environment, never on critical services.

### 5.1. Why Do Handlers Usually Call `exit`?

If a handler only prints a line and returns, the script may **continue running** after the signal if context allows. When `SIGTERM` means "stop," the handler normally transitions state to shutdown and triggers a controlled exit after cleanup.

However, codes `130` and `143` are merely **common conventions** for SIGINT/SIGTERM on typical Linux/Bash setups; they are not immutable proof the process was genuinely terminated by a signal. For critical scripts, record "interrupted/terminated" explicitly in metadata and follow the supervisor's exit code contract.

## 6. EXIT Trap Is Not a POSIX Signal

Bash provides the `EXIT` pseudo-event, commonly written:

~~~bash
trap 'printf "Shell leaving\n" >&2' EXIT
~~~

`EXIT` is a **shell trap execution condition**, not a signal like `SIGTERM`. In many cases when Bash exits a script normally, via `exit N`, or due to an error causing shell exit, the `EXIT` trap is called.

However, `EXIT` **cannot run code after SIGKILL**, while `SIGSTOP` holds the process paused, or after OS power loss.

### 6.1. How Do SIGTERM Traps and EXIT Traps Cooperate?

One design approach:

~~~bash
#!/usr/bin/env bash

cleanup() {
    printf 'Cleanup phase\n' >&2
}

on_term() {
    printf 'Stop requested\n' >&2
    exit 143
}

trap cleanup EXIT
trap on_term TERM

# Read-only work in the example.
sleep 2
~~~

When `TERM` is handled by Bash, `on_term` calls `exit 143`; Bash can then run the `EXIT` trap during exit. Yet this is a **conditional sequence**: if the process hit `SIGKILL`, traps get no chance to execute.

### 6.2. EXIT Trap Running Does Not Mean Cleanup Succeeded

A handler that started running can still hit I/O errors, permission denials deleting files, another signal, or SIGKILL before finishing. Hence there are three distinct states:

~~~text
Cleanup not attempted
Cleanup attempted
Cleanup verified completed
~~~

Only after verifying cleanup operations truly succeeded can the workflow confirm the third state. When high data integrity is required, use transactions or durable recovery outside the shell process.

## 7. When Can Bash Defer a Trap?

Bash does not necessarily run handlers the instant a signal is sent by the kernel. A common case is a script waiting on an **external foreground command**:

~~~bash
trap 'printf "Got TERM\n" >&2' TERM

# Shell is waiting for foreground command to finish.
sleep 5

printf 'Resumed shell control flow\n'
~~~

If a trapped signal is sent solely to the **Bash parent** while Bash waits on a foreground command, trap execution can be **deferred until the command finishes**. In reality, a signal may also be sent by the terminal to the entire foreground process group including the child command, so the outcome depends on who sent it, job control, and each process's signal disposition.

Another case is the `wait` builtin: when `wait` is interrupted by a trapped signal, it can return early with a status greater than 128, and Bash then runs the trap. In job-management code, `wait` returning early **does not guarantee the child exited** — analyzed next.

### 7.1. Avoid Assuming "Trap Always Runs Immediately to Unlock"

Never use a trap as a millisecond-accurate deadline for releasing locks. If a process is waiting on I/O or uninterruptible work, traps may not run within your expected window. When hard timeouts are needed, use a supervisor with separate state and time-limit policies, plus recovery when processes go inactive.

## 8. Bash: Signals Can Make `wait` Return Early

An orchestrating shell managing children often runs `wait "$pid"` to get exit status. If a signal with a registered trap arrives while waiting, Bash may **interrupt `wait`**, return a status greater than 128, and execute the trap.

This is the difference between:

- **`wait` collected the child's exit code**.
- **`wait` was interrupted; the child may still be running**.

Never deduce from `wait` returning nonzero that the child definitely died.

Example introducing the structure without intentionally sending signals:

~~~bash
#!/usr/bin/env bash

on_term() {
    printf 'TERM requested while coordinating child\n' >&2
    exit 143
}

trap on_term TERM

(sleep 3; exit 0) &
child_pid=$!

if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi

printf 'wait result=%s\n' "$child_status"
~~~

On the normal path, `wait` collects child status `0`. If `TERM` is sent to the **parent shell** during `wait`, the trap can exit the script; if the handler merely logs and returns, you must decide whether to **wait again** or **cancel the child**. Never treat the >128 status from an interrupted `wait` as the child's final exit code.

### 8.1. Designing Around Interrupted Waits

A coordinator can maintain a flag:

~~~bash
shutdown_requested=false

request_shutdown() {
    shutdown_requested=true
    printf 'Shutdown was requested\n' >&2
}

trap request_shutdown TERM INT
~~~

When `wait` returns, the script inspects `shutdown_requested` and enters a controlled shutdown branch. In that branch:

1. Do not declare the job successful.
2. Send termination requests to **managed children**, if policy permits.
3. Wait a reasonable duration for children to stop.
4. Collect final child status if possible.
5. Clean up coordinator-owned resources.
6. Return shutdown/timeout status per contract.

Avoid turning an interrupted `wait` into an infinite retry loop; repeated incoming signals or unresponsive children can hang the script. Use a supervisor with timeouts if strict time bounds are required.

## 9. Ctrl+C, Terminals, and Foreground Process Groups

In a Unix-like terminal with standard line discipline, Ctrl+C usually makes the terminal driver send `SIGINT` to the **foreground process group**, not necessarily just the Bash shell.

~~~text
Terminal: Ctrl+C
       |
       v
Foreground process group
       |
       +-- interactive shell (if in that group)
       +-- foreground command / pipeline processes
       +-- other processes in the same foreground group
~~~

In interactive Bash with job control, the shell normally puts foreground jobs into **their own process groups**. The Bash shell waits for that job and handles `SIGINT` per shell/job-control rules; thus the child command may receive Ctrl+C directly while Bash does not run traps like a simple callback.

In non-interactive scripts, process groups and signal dispositions can differ. A background command launched with job control disabled usually **inherits ignored `SIGINT`/`SIGQUIT` handling** set by the shell per Bash rules; that affects whether sending `SIGINT` to a background child interrupts it.

### 9.1. Keystrokes Are Not OS Signals in Themselves

- Ctrl+C is a terminal action, usually mapped to `SIGINT` on Unix-like systems.
- Ctrl+Z is usually `SIGTSTP`, requesting suspend per terminal configuration.
- Terminals can remap keys or disable signal generation.
- In environments without an interactive terminal (cron, CI, services), **there is no Ctrl+C key**; supervisors may request termination using other signals.

Hence, never build cleanup expecting an operator to press Ctrl+C. Background jobs and services can be stopped through many paths.

### 9.2. Never Signal an Entire Group Without Checking

On Unix-like systems, some `kill` commands support targeting a **process group** via negative PIDs. Used carelessly, this can send signals to **many unintended processes**.

~~~bash
# Illustrating risk only; DO NOT RUN in a live session:
# kill -TERM -1234
~~~

Verify process group ID, ownership, and real scope before applying. For complex jobs, use a supervisor/process-group manager with explicit controls rather than constructing kill commands from an unverified PID string.

## 10. Signal Forwarding: A Parent Shell Does Not Automatically Stop Every Child

A script may launch a background child:

~~~bash
(sleep 10; exit 0) &
child_pid=$!

printf 'Started child %s\n' "$child_pid"
~~~

If the parent receives `SIGTERM` and its handler calls `exit`, that **does not automatically ensure** the child terminates too. Parent and child can have different signal dispositions, process groups, and lifecycles.

Therefore, define a clear policy:

| Aspect | Question |
| --- | --- |
| Ownership | Was that PID created by this script and still a managed child? |
| Delivery | Signal the **child**, process group, or supervisor? |
| Grace period | How long is the child allowed to finish? |
| Escalation | Upon expiry, who has authority to request forced termination? |
| Reaping | Does the coordinator wait and collect final child status? |
| Output | Are files/DB/queues left in a partial state? |
| Reporting | Is cancelled/timed out distinguished from ordinary failure? |

Conceptual pattern:

~~~text
TERM to coordinator
    |
    v
Stop accepting new work
    |
    v
Ask managed children for soft stop
    |
    v
Wait within defined deadline
    |
    +-- Child exited --> collect status, clean resources
    |
    +-- Not exited ----> supervisor decides escalation
    |
    v
Report cancelled / timeout / completed based on real data
~~~

**Do not** use `pkill -f` on generic command names or a `ps | grep | kill` pipeline for ad-hoc cleanup: it can hit unrelated processes, reused PIDs, or mismatched command strings.

### 10.1. Children Can Have Grandchildren

If a child spawns grandchildren, sending `SIGTERM` only to the child's PID does not guarantee all grandchildren stop. For multi-process tree jobs, design process groups/sessions, cgroups/job objects, or an OS-appropriate supervisor. Managing **one PID** is not managing **a process tree**.

### 10.2. SIGTERM Does Not Force Immediate Compliance

A program can trap/ignore `SIGTERM` or be blocked. Thus, a successful TERM send usually confirms only that the request **was accepted**, not that cleanup callbacks finished. Supervisors must observe state and enforce timeouts rather than logging "stopped" right after sending.

## 11. Bash: Cleaning Up Without Losing the Original Exit Status

A script may fail with main-step status `4`, then cleanup deletes a temp file and returns `0`. If structured carelessly, cleanup or log commands can **mask the original error**.

A readable Bash pattern:

~~~bash
#!/usr/bin/env bash

temp_file=''

cleanup_on_exit() {
    local original_status=$1

    # Prevent this EXIT registration from re-invoking on exit inside the handler.
    trap - EXIT

    if [[ -n "$temp_file" ]]; then
        if rm -f -- "$temp_file"; then
            :
        else
            printf 'Warning: temp cleanup failed\n' >&2
        fi
    fi

    exit "$original_status"
}

trap 'cleanup_on_exit "$?"' EXIT

if temp_file=$(mktemp); then
    :
else
    printf 'Cannot create temporary file\n' >&2
    exit 4
fi

printf 'Preview-only data\n' > "$temp_file" || exit 4

# Never touch user files; create and clean only temp files.
printf 'Temporary file created for this run\n' >&2
~~~

Strengths:

- `temp_file` is assigned only after `mktemp` succeeds.
- `cleanup_on_exit` receives the **status at the exact moment Bash triggers the EXIT trap**.
- `trap - EXIT` removes the EXIT trap before calling `exit` inside the handler.
- Cleans up only the pathname of the temp file **created by this script**.
- Cleanup failure logs a warning, while preserving the initial status per the example's contract.
- Never uses `rm -rf` on data roots or uncontrolled globs.

**Warning:** even safely created temp files can still be affected by permissions/symlink policies in shared environments. `mktemp` varies across implementations, and file creation time does not itself guarantee subsequent I/O steps succeed.

### 11.1. Should You Use an EXIT Trap Instead of Manual Cleanup?

`EXIT`'s advantage is centralizing cleanup across many normal exit paths. Its drawback is **implicit side effects** that can be tricky to trace if libraries alter traps, functions are sourced, or shells run subshells.

In small scripts, explicit cleanup at the end of `main` can be clearer; in long scripts with multiple exit branches, an `EXIT` trap is often helpful. Crucially, **never treat traps as an absolute rollback guarantee**.

### 11.2. Cleanup Can Introduce New Errors

If deleting a temp file fails, evaluate severity. In security-sensitive systems, failing to delete a file holding secrets may need to be **flagged as a failure**, not just a warning. Record failed cleanup status in the overall result per contract, never silently swapping out the original status without a trace.

## 12. Avoid Using Traps as Transactions

Anti-pattern:

~~~bash
# DO NOT USE with real data files:
# cp -- important.db important.db.bak
# trap 'mv -- important.db.bak important.db' EXIT
# update_database
~~~

Problems:

- If the process receives `SIGKILL`, the trap never runs.
- If the process is paused via `SIGSTOP`, the trap cannot run yet.
- On power loss or filesystem corruption, the trap also fails to run.
- The backup/move command can fail or no longer hold the expected data.
- A child or external system may have written data beyond the trap's reach.
- Concurrent writers can break single-move rollback assumptions.

For valuable data, use transactions, verified backup/restore, atomic renames where suitable, proper file locks, and **post-restart recovery**. Shell traps are only one piece of lifecycle management.

### 12.1. Conceptual Staging/Commit Pattern

~~~text
Create private staging area with tight permissions
             |
             v
Write output to staging
             |
             v
Check exit code, checksum/schema
             |
       +-----+------+
       |            |
     Error         Pass
       |            |
       v            v
  Report failed  Controlled commit/rename
       |            |
       +-----+------+
             |
             v
     Clean up leftover staging
~~~

If hit by SIGKILL before cleanup, staging can remain behind. You can design a **startup scan-and-clean process for stale staging** verifying ownership, names, versions, TTL, and locks so active sessions' data is never deleted.

## 13. SIGPIPE: Pipeline Termination Is Not Always a Business Error

`SIGPIPE` usually relates to a process writing to a pipe with **no remaining reader**.

Common example:

~~~bash
# Query limiting output; "head" may close the pipe early.
# In practice, the producer may receive SIGPIPE.
seq 1 100000 | head -n 1
~~~

If `head` reads one line and closes the pipe, `seq` can keep writing and hit a closed pipe. Depending on implementation/timing, the producer may receive SIGPIPE or a write error. In Bash:

~~~bash
set -o pipefail

seq 1 100000 | head -n 1
status=$?

printf 'Pipeline status=%s\n' "$status"
~~~

You may see a nonzero pipeline status even though the requirement "only need the first line" was satisfied. When that is by design, evaluate status per contract rather than assuming every `SIGPIPE` indicates data corruption.

**Do not** fix this by removing `pipefail` from every script. If a pipeline must produce complete output for downstream processing, SIGPIPE genuinely signals incomplete data.

### 13.1. SIGPIPE and Traps Do Not Guarantee Handling All Write Errors

Some programs handle SIGPIPE with default termination, while others ignore it to catch write errors like `EPIPE`. Bash's `printf` builtin, external tools, and C/Python libraries can behave differently. Never treat a parent shell's `PIPE` trap as a way to catch write errors in **separate child processes**.

## 14. Subshells, Pipelines, and Command Substitution Have Separate Traps

Bash has distinct execution contexts:

~~~bash
# Grouped in a subshell.
(
    printf 'Running inside subshell\n'
)

# Command substitution uses a subshell execution environment.
value=$(printf 'hello')

# Pipelines may run elements in separate processes/subshells.
printf 'data\n' | cat
~~~

Traps registered in the parent shell **are not always preserved and executed inside subshells**. Under Bash/POSIX semantics, many caught (non-ignored) traps reset to their initial disposition inside subshell environments; Bash has context- and version-specific exceptions/variants.

This means:

- An `EXIT` trap in the parent does not automatically clean up every child.
- A process in a pipeline can receive signals directly without the parent trap seeing them.
- If each worker must clean its own files, each worker needs **its own cleanup** or a clear resource-ownership protocol.
- Parent and child variables are isolated; a child setting `done=true` does not automatically update the parent.

### 14.1. Do Not Rely on Mutating Variables from Pipeline Children

~~~bash
found=false

printf 'item\n' | while IFS= read -r line; do
    found=true
done

printf 'found=%s\n' "$found"
~~~

In standard Bash, the `while` loop on the right side of a pipeline can run in a subshell, leaving `found` in the parent as `false`. Bash's `lastpipe` alters some cases, yet you should not rely on that default state when writing portable code.

If the parent needs a worker's result, use exit codes, output pipes/files, or IPC mechanisms; never treat subshell variables as shared memory.

## 15. EXIT, ERR, DEBUG, and RETURN Are Not All Signals

Bash supports several special trap names:

| Name | Kind | Practical Meaning |
| --- | --- | --- |
| `EXIT` / `0` | Pseudo-event | Shell is about to leave the applicable scope; usually used for cleanup |
| `ERR` | Bash trap condition | Tied to command failure, sharing `errexit` conditional exceptions |
| `DEBUG` | Bash trap condition | Fires before executing simple commands per rules |
| `RETURN` | Bash trap condition | Fires when a function or sourced file returns |
| `INT`, `TERM`, `HUP` | Signal | Corresponding OS signals |

`ERR` is not a real POSIX signal and is not guaranteed by minimal `sh`. `DEBUG` and `RETURN` are also Bash-specific. When moving scripts between Bash and POSIX `sh`, respect portability boundaries.

### 15.1. ERR Trap Does Not Replace Explicit Error Checking

~~~bash
trap 'printf "Command failed\n" >&2' ERR

# ERR trap does not necessarily run in every nonzero-status context:
if grep -q 'missing' './optional.txt'; then
    printf 'Found\n'
else
    printf 'Not found or grep failed; inspect status\n'
fi
~~~

`if` conditions, `&&`/`||` branches, `!` negation, pipelines, and functions called from conditionals follow special rules for `ERR` and `set -e`. Thus, never rely on a global ERR trap to claim all tasks were thoroughly checked.

### 15.2. Do Not Use DEBUG Traps as a Safety Guard

`DEBUG` traps can slow down scripts, introduce new side effects, and leak sensitive data into logs. They are neither a sandbox nor a permission boundary; their role is Bash runtime diagnostics/hooks.

## 16. POSIX sh: Portable Trap Syntax

A script running under `#!/bin/sh` should stick to the POSIX subset rather than relying on Bash extensions:

~~~sh
#!/bin/sh

cleanup() {
    printf 'Cleaning owned resources\n' >&2
}

on_stop() {
    printf 'Stop requested\n' >&2
    exit 1
}

trap 'cleanup' 0
trap 'on_stop' INT TERM

printf 'POSIX sh task\n'
~~~

`trap ... 0` expresses handling on shell exit in POSIX `sh`. Signal names work per shell-supported syntax, yet actual behavior still depends on OS and context.

| Feature | Bash | Traditional POSIX `sh` |
| --- | --- | --- |
| `trap '...' EXIT` | Yes | `0` clearly conveys portability |
| `trap -p` | Yes | Do not assume portable syntax |
| `trap ... ERR/DEBUG/RETURN` | Bash has it | Not guaranteed by POSIX |
| `[[ ... ]]`, arrays `array=(...)` | Bash has it | Not guaranteed |
| `wait -n` | Bash extension | Not guaranteed |
| `pipefail` | Bash has it | Do not assume every `sh` supports it |

### 16.1. When Is the Action Expanded?

~~~sh
label='before'
trap 'printf "label=%s\n" "$label"' TERM
label='after'
~~~

With the action inside **single quotes**, `$label` is not expanded at registration time and instead is evaluated when the trap runs, yielding `after`. Carelessly nesting double quotes can interpolate variables immediately at registration time.

A trap action is **shell code**, not a config file or safe callback for splicing user input. Avoid `eval` and building actions from untrusted data.

### 16.2. Ignore vs. Reset

~~~sh
trap '' INT
trap - INT
~~~

An empty action normally requests **ignore**; `-` requests reset per shell rules. In non-interactive shells, a signal already ignored when the shell started may not have its disposition changed as intended, per POSIX rules. Never treat reset as a way to "catch every signal."

`SIGKILL` and `SIGSTOP` cannot be caught, ignored, or blocked by any shell `trap`.

## 17. SIGCHLD Is Not a Job-Result Queue

`SIGCHLD` generally indicates a child's state changed. At the OS programming level, code pairs it with `waitpid` to learn whether children finished. In Bash, however, writing a `CHLD` trap and using it as a complete job manager easily introduces races.

~~~bash
# Illustrates registration mechanics only:
trap 'printf "Child state changed\n" >&2' CHLD
~~~

Limitations:

- One signal can correspond to **multiple** child transitions; it is not 1-to-1 with tasks.
- Pending signals can be **coalesced**; it is not a lossless event queue.
- A child might stop/continue rather than exit.
- Bash already manages the job table and `wait`; calling `wait` inside a handler can contend with main execution.
- Handlers printing to stdout can corrupt JSON/CSV formats.
- IDs/PIDs must be tied to tasks and saved per contract, never inferred from signal counts.

With a few children, saving `$!` and calling `wait "$pid"` **once per child** is easy to test. At large scale, use an event loop/supervisor with explicit state and retry contracts.

### 17.1. Zombies Are Not Solved by SIGKILL

A terminated child can leave a **zombie** entry until the parent collects its status. A zombie **no longer executes user code**; sending SIGKILL again does nothing to help cleanup. The parent/supervisor must `wait` or reap the child properly.

## 18. Bash Traps Differ from C Asynchronous Signal Handlers

At the OS and C/POSIX program level, signal handlers execute in an asynchronous context restricted to **async-signal-safe** functions; calling complex allocators/locks/logging can cause deadlocks or undefined behavior if API rules are violated.

A Bash `trap` is not directly a C handler running at any arbitrary machine instruction. Bash typically records the signal and executes the trap action at a suitable point in the shell itself. Therefore Bash handlers can invoke functions/commands, yet **that does not make long cleanups or blocking I/O safe inside them**.

Pragmatic handler design:

1. Keep the action short and clearly defined.
2. When possible, record the stop request and return to orchestration flow.
3. Never let the handler wait indefinitely or make unreliable network calls.
4. Make cleanup **idempotent** so repeated calls cause no harm.
5. Preserve the original exit code and report cleanup failures separately.
6. Avoid logging secrets and keep diagnostics out of Success stdout.
7. Never confuse a signal handler with a transaction/rollback.

### 18.1. Reducing Impact of Multiple Stop Requests

~~~bash
shutdown_started=false

on_term() {
    if [[ "$shutdown_started" == true ]]; then
        return
    fi

    shutdown_started=true
    printf 'Shutdown requested\n' >&2
    exit 143
}

trap on_term TERM
~~~

This flag limits duplicate handling inside **one shell**, not an inter-process lock. For worker pools and data with side effects, use a supervisor and dedicated data protocols.

## 19. PowerShell `trap` Is Error Handling, Not a POSIX Signal Trap

PowerShell has a `trap` keyword, yet it handles **terminating errors in PowerShell**, not POSIX signal handlers like Bash:

~~~powershell
trap {
    Write-Warning "PowerShell error: $($_.Exception.Message)"
    break
}

throw 'Sample exception'
~~~

This code **cannot catch SIGKILL** and is not equivalent to Bash `trap ... TERM` or `trap ... EXIT`.

In PowerShell, resource cleanup usually uses `try/catch/finally`:

~~~powershell
$stream = $null

try {
    # Read-only operation.
    $stream = [System.IO.File]::OpenRead('./sample.bin')
    Write-Output 'Opened a stream'
}
catch {
    Write-Error "Cannot open input: $($_.Exception.Message)" `
        -ErrorAction Continue
    throw
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
~~~

`finally` helps clean up handles when control flow leaves `try/catch` per PowerShell/.NET rules. It is **not guaranteed to run** if the process is forcefully terminated, the PowerShell host crashes, the OS shuts down abruptly, or an interrupt skips normal unwinding.

### 19.1. Windows and Linux/macOS Differ

- On Windows, Ctrl+C usually ties to a **console control event** and PowerShell host, not a 1-to-1 POSIX SIGINT mapping.
- On Linux/macOS, `pwsh` runs on a signal-supporting OS, yet PowerShell/.NET handles them per runtime/host, not via Bash traps.
- `Stop-Process -Force` or Windows termination APIs can stop processes without letting `finally` run.
- `Stop-Job` manages PowerShell jobs, distinct from directly signaling a native process PID.
- A Windows service has its own Stop protocol, not identical to all SIGTERM rules.

Never mechanically translate `trap cleanup TERM` into a PowerShell `trap` and assume you have cross-platform graceful shutdown.

### 19.2. `Console.CancelKeyPress` Is Not an Absolute Guarantee

.NET offers events such as `Console.CancelKeyPress` for suitable console applications; effectiveness still depends on host, OS, and process lifecycle. This handler cannot rescue a process from `SIGKILL`, will not run on power loss, and never replaces transactions/recovery.

## 20. Forced Termination on Windows Also Has Cleanup Limits

Windows uses mechanisms such as console control events, window closing, Service Control Manager, Job Objects, and process termination APIs. They do not map 1-to-1 to POSIX signals.

A service can receive a Stop request per protocol and perform soft shutdown. Yet a forcefully terminated process may get no opportunity to run cleanup code or record a final status.

Seeing a process vanish from Task Manager **does not prove**:

- Child processes stopped.
- Temp files or locks were completely released.
- Transactions rolled back.
- Output files finished writing with valid schemas.
- PowerShell jobs had data collected via `Receive-Job`.
- Error sources or exit codes were logged.

When high reliability is needed, supervisors must persist state and verify data after restart.

## 21. Situations Where Cleanup Is Not Guaranteed

| Situation | Chance of Running Handler/Trap | Appropriate Design Approach |
| --- | --- | --- |
| Normal Bash `exit 0` | `EXIT` usually runs | Verify cleanup and output |
| Bash `exit N` on error | `EXIT` usually runs | Preserve original error code |
| Receive SIGTERM with valid trap | May run when shell handles it | Forward to children and collect status |
| Terminal Ctrl+C | Depends on foreground group/job control | Do not promise instant trap execution |
| SIGKILL | **No** | Out-of-process recovery |
| SIGSTOP | **No while stopped** | Process has no final exit code yet |
| Host power loss, abrupt OS shutdown | **Not guaranteed** | Post-restart recovery |
| Severe process crash | Not guaranteed | Supervisor and output validation |
| Bash waiting on external command | Trap may be deferred | Enforce deadlines/supervisor |
| Parent dies while child keeps running | Parent can no longer clean up | Manage process tree |
| Permission/I/O error | Cleanup may run yet fail | Report CleanupFailed/RecoveryNeeded |

This table describes **likelihoods**, not guarantees across every shell/OS. For cleanup to truly complete, the process must still be executing, the action must run, resources must remain accessible, and the cleanup commands must succeed.

### 21.1. Graceful Shutdown Is a Multi-Step Protocol

~~~text
Request shutdown
       |
       v
Stop accepting new work
       |
       v
Tell owned workers to stop safely
       |
       v
Wait with bounded deadline
       |
       +-- Workers exited -> inspect statuses/results
       |
       +-- Deadline exceeded -> supervisor may escalate
       |
       v
Release owned resources
       |
       v
Record final state
       |
       v
Recover incomplete staging on restart if needed
~~~

A Bash trap can participate in receiving shutdown, yet does not replace a **supervisor, transactions, and recovery**.

## 22. "Unknown" State Is Also a Valid Outcome

A workflow can have multiple distinct states:

| State | Meaning |
| --- | --- |
| `Running` | Work has not completed |
| `ShutdownRequested` | Soft stop requested |
| `Stopping` | Waiting on workers and cleanup |
| `Cancelled` | Stop confirmed per contract |
| `Completed` | Processing finished |
| `Failed` | Identified error occurred |
| `Unknown` | Lost ability to track final state |
| `RecoveryNeeded` | Output/staging needs post-incident inspection |

If a process gets SIGKILL mid-write, **that process cannot itself log "cleanup succeeded."** After restart, the system may only know `Unknown` until an inspection routine establishes the facts.

An exit code like `128 + signal number` in Bash also **does not tell the whole story**: a process can explicitly exit with that number, a timeout wrapper can alter status, the parent may no longer be able to wait on the child, and exit `0` can still accompany invalid output.

**Rule:** store process state, status source, cleanup outcome, and business outcome separately.

## 23. Shutdown Workflow for Scripts with Child Processes

A script owning multiple children needs a shutdown contract:

1. **Save the PID** right after launching the child yourself; never guess PIDs by process name.
2. When stop is requested, **stop accepting new work**.
3. Request managed children to perform a soft stop.
4. **Wait with a bounded deadline** and collect each child's exit status if possible.
5. Check partially written files/transactions; never treat partial data as complete.
6. Clean up only the run's owned resources and log cleanup errors separately.
7. Return `Cancelled`/`Failed`/`TimedOut`/`Unknown` per contract.
8. Maintain **out-of-process recovery** for when traps cannot run.

### 23.1. One Child's PID Does Not Represent the Entire Process Tree

~~~bash
(sleep 3; exit 0) &
child_pid=$!
printf 'Started child %s\n' "$child_pid"
~~~

`$!` saves Bash's background child/job ID, yet the child may spawn grandchildren. Signaling `"$child_pid"` does not automatically force all grandchildren to stop.

Avoid building `kill` commands from PIDs read in stale log files or command-name patterns; PIDs can be reused. Avoid negative PIDs to signal process groups without verifying **all group members and ownership**.

### 23.2. Supervisors Control the Grace Period

A service manager, scheduler, or CI runner can request a soft stop, wait for a timeout, and then **escalate** to forced termination. Past that limit, the killed process's handlers get no chance to fix output.

Thus scripts must handle shutdown within a finite window and keep a recovery plan when the grace period is insufficient. "Registered a TERM trap" does not equate to guaranteeing transactions finish.

## 24. Bash Example: Cleanup Deletes Only Script-Created Resources

The following template creates a temp file and one simulated child. The child writes only to the temp file without altering user data sources.

~~~bash
#!/usr/bin/env bash
set -u

temp_file=''
child_pid=''

cleanup_on_exit() {
    local original_status=$1

    # Prevent handler from re-running while cleanup is in progress.
    trap - EXIT INT TERM

    if [[ -n "$child_pid" ]]; then
        if kill -0 "$child_pid" 2>/dev/null; then
            kill -TERM "$child_pid" 2>/dev/null || :
        fi

        # Collect status if shell can still wait on child.
        wait "$child_pid" 2>/dev/null || :
    fi

    if [[ -n "$temp_file" ]]; then
        if rm -f -- "$temp_file"; then
            :
        else
            printf 'Warning: cleanup failed\n' >&2
        fi
    fi

    exit "$original_status"
}

trap 'cleanup_on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if temp_file=$(mktemp); then
    :
else
    printf 'Cannot create temp file\n' >&2
    exit 4
fi

(
    sleep 2
    printf 'sample record\n'
    exit 0
) > "$temp_file" &
child_pid=$!

if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi

# Child has been waited on; do not signal again.
child_pid=''

if (( child_status != 0 )); then
    printf 'Worker status=%s\n' "$child_status" >&2
    exit 4
fi

if cat -- "$temp_file"; then
    :
else
    printf 'Cannot read completed output\n' >&2
    exit 4
fi

exit 0
~~~

On the normal path, the worker exits 0, the parent reads the output, and the EXIT trap cleans up the temp file while keeping the status.

If a handled signal arrives, its handler transitions to `exit 130`/`exit 143`, then the EXIT trap attempts to stop/wait on the living child and delete the temp file.

**Unavoidable limitations:**

- SIGKILL, SIGSTOP, or power loss prevents guarantees that traps will run.
- `kill -0` only observes existence/permissions; it does not eliminate PID or process-group races.
- The child might ignore SIGTERM; `wait` in cleanup can **wait forever**. Production requires explicit timeouts/supervisors.
- Grandchildren can keep running even if the parent stops.
- Cleanup can fail due to permissions/I/O; a warning does not mean the file was deleted.
- Codes `130/143` are merely common conventions, not proof an OS signal actually terminated the process.

### 24.1. Never Use `rm -rf` on a Data Root

~~~bash
# DO NOT use as cleanup without clear ownership:
# rm -rf -- "$ROOT"/*
~~~

`ROOT` could be real data, mispointed, or altered. Clean only temp files/locks/handles **created and owned by the run itself**. When using a temp directory, verify ownership and scope before cleaning, never deleting blindly by glob.

## 25. Recovery When Traps Cannot Run

A system relying solely on `EXIT`/`TERM` traps will not properly handle SIGKILL, power loss, or host crashes. Out-of-process recovery mechanisms can include:

1. Allocating a **private staging directory** per run, with unique IDs and restricted permissions.
2. Storing a manifest describing run ID, owner, version, and `in_progress`/`committed` status.
3. Writing output to staging and **verifying schema/checksums** before publishing.
4. On restart, confirming the prior run stopped via the **supervisor**, not solely by file timestamp.
5. Cleaning only staging whose owner, scope, symlinks, and locks are verified.
6. Recording recovery status separately, including `RecoveryNeeded` when inconclusive.

### 25.1. An Old File Is Not Automatically Safe to Delete

A temp file unchanged for a long time might belong to a long task, a stopped child, or a process blocked on I/O. Never rely solely on `find -mtime +N -delete` in a shared area. Combine run identity, supervisor state, ownership, and policy TTLs.

### 25.2. Retries Need Idempotency

If a request was already sent externally before the process received KILL, re-running can create duplicate transactions. Use run IDs/idempotency keys, transactional commits, or reconciliation rules instead of expecting traps to undo outbound requests.

## 26. Uncatchable vs. Untimely

| Situation | Example | Analysis |
| --- | --- | --- |
| OS forbids catching | SIGKILL, SIGSTOP | No handler exists for these signals |
| Trap deferred | TERM arrives while Bash waits on foreground command | Handler may run late |
| Signal ignored | INT set to ignore by shell | Callback does not run as expected |
| Trap ran, cleanup failed | `rm` permission denied | Attempted ≠ Completed |
| Parent exits, child keeps running | No TERM forwarding or grandchildren exist | Process tree needs supervisor |
| Partially written data | Worker stopped mid-write | Recovery/transactions |
| Unable to run user code | Power loss, host crash | Out-of-process cleanup |

During investigations, identify which exact phenomenon occurred instead of lumping everything under "trap doesn't work."

### 26.1. Four Layers of Protection

~~~text
Handler/trap -> graceful shutdown -> supervisor -> recovery
       |                 |               |            |
   react if         handle workers    deadlines    post-incident
   still running    and resources     and status   verification
~~~

Each layer addresses a distinct category of risk.

## 27. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `trap ... KILL` does not run | SIGKILL cannot be caught | Out-of-process recovery |
| `trap ... STOP` does not run | SIGSTOP cannot be caught | Do not promise cleanup on stop |
| Ctrl+C does not call handler | Foreground group/job control | Identify which process receives SIGINT |
| TERM trap runs late | Bash waiting on foreground command | Grace period and supervisor |
| `wait` returns > 128 yet child is alive | Wait may have been interrupted by signal | Wait/monitor child properly |
| Cleanup reports done yet file remains | Permission/I/O error or interrupted handler | Verify actual deletion status |
| Child still alive after parent exit | No forwarding, grandchildren present | Manage entire process tree |
| `ERR` trap does not run inside `if` | Exclusion context of ERR/errexit | Check statuses explicitly |
| Wrong pipeline status when using `head` | Producer may hit SIGPIPE | Understand nonzero contracts |
| Zombies appear after child exit | Parent has not reaped | `wait`/supervisor |
| Parent trap absent in subshell | Different scope and signal dispositions | Give workers their own cleanup |
| Temp file remains after power loss | Handlers could not run | Recovery via run metadata |
| PowerShell `trap` does not catch TERM | It is an exception handler | Host/runtime shutdown APIs |
| PowerShell `finally` did not run after kill | Process did not unwind normally | Supervisor/recovery |

### 27.1. Safe Observation Commands

In Bash:

~~~bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell PID: %s\n' "$$"
printf 'Working directory: %s\n' "$PWD"

# Show traps and signal names without sending signals.
trap -p
kill -l
~~~

In POSIX `sh`, `trap -p` is not guaranteed with identical Bash syntax; use observation commands supported by the target shell.

In PowerShell:

~~~powershell
$PSVersionTable.PSVersion
Get-Location
Get-Process -Id $PID | Select-Object Id, ProcessName
~~~

These examples only read metadata. Never enable long-lived tracing or log the entire environment in setups holding secrets/tokens.

## 28. Self-Practice Exercises

### Exercise A — Uncatchable Signals

**Question:** Which POSIX signals cannot be caught, ignored, or blocked?

**Answer:** `SIGKILL` and `SIGSTOP`. This is an OS limitation, not missing Bash syntax. Process handlers never execute for these two signals.

### Exercise B — Is STOP an Exit?

A process receives `SIGSTOP` while creating a file. Can it be considered completed?

**Answer:** No. Execution is paused without a final exit code. When resumed via SIGCONT, it may continue running under appropriate conditions.

### Exercise C — Where Is Ctrl+C Sent?

Why might Ctrl+C in interactive Bash stop a foreground command while a Bash INT trap fails to run as you expected?

**Guidance:** The terminal typically sends SIGINT to the foreground process group. Job control can place the foreground job in a separate process group; Bash also follows specific rules while waiting on commands.

### Exercise D — EXIT Is Not a Signal

~~~bash
trap 'printf "Exiting\n"' EXIT
~~~

**Question:** Can the snippet above run when the process receives SIGKILL?

**Answer:** No. EXIT is a shell pseudo-event, not a POSIX signal; SIGKILL prevents the process from running handlers.

### Exercise E — Not Losing Status

A script returns status `7` before cleanup; the temp-deletion command returns `0`. If `$?` is read after cleanup as the final status, what happens?

**Guidance:** The original error is masked. Capture status at the very start of the EXIT handler and decide how to report cleanup failures separately.

### Exercise F — Interrupted `wait`

`wait "$pid"` returns a status greater than 128 when the parent receives TERM. Does that prove the child exited?

**Answer:** No. `wait` can return early due to a trapped signal; the parent must inspect the child and continue shutdown per policy.

### Exercise G — Recovery After Power Loss

Why is `trap cleanup EXIT` alone insufficient to clean up staging, and what must be saved for restarts?

**Guidance:** Power loss does not guarantee handlers run. Save run ID, owner, manifest, supervisor status, schema/checksums, and safe cleanup rules.

### Exercise H — SIGPIPE in a Pipeline

~~~bash
set -o pipefail
seq 1 100000 | head -n 1
~~~

Why is the pipeline sometimes nonzero even though the user already saw the first line?

**Guidance:** The consumer may close the pipe early, and the producer may receive SIGPIPE/EPIPE. Define the "only need one line" contract and acceptable statuses.

### Exercise I — Subshell Cleanup

A Bash worker inside `(...) &` creates a temp file. The parent has an EXIT trap. Is the worker's temp file guaranteed to be deleted?

**Answer:** No. Parent and child traps and shell scopes differ; each worker needs its own ownership and cleanup or an explicit resource-transfer protocol.

### Exercise J — Stale PID

A script reads a PID from yesterday's log and sends TERM. What is the risk?

**Guidance:** The PID may have been reused and no longer belong to that run. Verify ownership, process identity, and supervisor state; never signal based on stale names/PIDs.

### Exercise K — PowerShell

Why can `trap { ... }` in PowerShell not replace Bash's `trap ... TERM`? Does `finally` always run after forced termination?

**Answer:** PowerShell `trap` handles language errors, not POSIX signal handlers. `finally` is not guaranteed when a process is forcefully terminated.

### Exercise L — Children and Grandchildren

A coordinator sends TERM to a child PID. Can you conclude all grandchildren stopped?

**Answer:** No. One PID does not represent an entire process tree; you need a supervisor, process group, or multi-process management protocol.

### Exercise M — Multiple Outcome Levels

A service sends TERM, waits, and sends SIGKILL because the worker is unresponsive. Should it record `Completed`?

**Guidance:** Not without verifying data. It may need `Unknown`/`RecoveryNeeded` until output/transactions are inspected.

### Exercise N — Sensitive Cleanup

A temp file containing secrets could not be deleted, yet the main task succeeded. Should you only log a warning and exit 0?

**Guidance:** Under security policy, this can be a severe incident requiring a failure status and recovery handling. Never log secret contents.

## 29. Quick Knowledge Check

| Statement | True/False | Explanation |
| --- | --- | --- |
| "Having an EXIT trap means temp files are always cleaned" | False | KILL, power loss, cleanup errors |
| "`SIGSTOP` terminates a process" | False | It suspends without producing a final exit code |
| "`SIGTERM` can be caught" | True | Yet traps can be deferred |
| "Ctrl+C sends INT only to Bash" | False | Terminal foreground process group |
| "Interrupted `wait` means the child exited" | False | Must collect actual child status |
| "`SIGCHLD` is a queue with one event per child" | False | Can coalesce; no 1-to-1 mapping |
| "`ERR` is a POSIX signal" | False | Bash trap condition |
| "PowerShell `trap` catches SIGKILL" | False | PowerShell `trap` handles terminating errors |
| "Cleanup started means cleanup finished" | False | Can error or be interrupted |
| "Graceful shutdown needs recovery" | True | Handles cases where handlers do not run or finish |

## 30. Pre-Production Cleanup Script Checklist

- [ ] Identified which signals/stop conditions are **catchable** and which are not?
- [ ] Remembered that **SIGKILL and SIGSTOP cannot be caught, ignored, or blocked**?
- [ ] Distinguished `SIGINT`/`SIGTERM` from Bash's `EXIT`/`ERR`?
- [ ] Understood Ctrl+C usually affects the **foreground process group**, not strictly just the shell?
- [ ] Avoided assuming traps always run immediately while Bash waits on external commands?
- [ ] When `wait` is interrupted by a signal, avoided assuming the child exited?
- [ ] Saved original exit status right before cleanup so logs/`rm` cannot overwrite it?
- [ ] Restricted cleanup strictly to **files/locks/children** owned by the run?
- [ ] Defined policies for children unresponsive to TERM and shutdown deadlines?
- [ ] Avoided signaling PIDs from stale logs or unverified process groups?
- [ ] Accounted for children spawning grandchildren and stopping the process tree?
- [ ] Remembered `SIGSTOP` does not mean work completed?
- [ ] Avoided treating `kill -0` as definitive proof the process still has the same identity?
- [ ] Avoided treating one `SIGCHLD` as strictly one result record?
- [ ] Avoided replacing explicit status checks with `ERR`/`set -e`?
- [ ] Accounted for trap dispositions of subshells/pipelines/children?
- [ ] In PowerShell, avoided confusing language-error `trap` with POSIX signal handlers?
- [ ] Avoided promising `finally` runs after every forced termination?
- [ ] Distinguished "cleanup attempted," "cleanup completed," and "recovery needed"?
- [ ] Used staging/validation/commit for writes rather than relying solely on traps?
- [ ] Implemented **post-restart recovery** for SIGKILL, crashes, and power loss?
- [ ] Enforced ownership, permissions, and policy TTLs on temp files to prevent misdeletion?
- [ ] Equipped retries with appropriate idempotency or transaction strategies?
- [ ] Had the coordinator record worker states, stop causes, and business outcomes separately?
- [ ] Ensured logs never accidentally write secrets, tokens, or personal data?
- [ ] Tested success, I/O failures, TERM/INT in isolated environments, cleanup failures, and timeouts?
- [ ] Avoided testing KILL/STOP on system processes or live data just to prove theory?

**Conclusion:** `trap` is a useful tool for Bash/POSIX shells to react to certain signals and perform cleanup while the program can still run. However, **SIGKILL and SIGSTOP cannot be caught, ignored, or blocked**; moreover, traps can be deferred, children may fail to stop, cleanup can fail, and host crashes or power loss deny user-space code a chance to finish. PowerShell also has no 1-to-1 conversion from Bash signal traps to language-error `trap` or `finally`. For reliable automation, combine **short, clear handlers**, **ownership-based process/worker management**, **deadlines and supervisors**, and **staging, transactions, and post-incident recovery**. Declare success only when **final data and state have actually been verified**, never merely because a script contains a cleanup line.
