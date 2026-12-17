# traps and Cleanup Points in Appropriate Shells

## 1. Why Must a Script Think About Cleanup from the Very Beginning?

An automation script may create intermediate files, open connections, hold locks, spawn child processes, or change the working directory. If every step succeeds, developers usually remember to clean up at the end of the script. In practice, however, an error can occur mid-way, the user can press **Ctrl+C**, the CI runner can send **SIGTERM**, a command in a pipeline can fail, or the script may need to return a nonzero error code to its caller.

**Cleanup** consists of operations that bring resources created by a task back to an appropriate state: closing/releasing resources, deleting properly scoped temporary files, waiting on necessary child processes, recording status, or safely undoing reversible changes. The **`trap`** mechanism in shells lets you register code to execute when the shell receives specific signals or terminates under implementation-defined conditions.

This lesson belongs to the **Signals and Cleanup** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its content connects shell skills, quoting, environment variables, paths, I/O streams, pipelines, exit codes, scripting, and process control, while distinguishing POSIX `sh`, Bash, and PowerShell to build testable automation.

### 1.1. Four Questions Before Writing a `trap`

1. **Which resources does the script own?** Temporary files created by the script differ from input files or shared logs.
2. **When should cleanup run?** On normal completion, on error, upon stop request, or after individual steps?
3. **Who holds cleanup authority?** Only the parent process, or a function/child process with clear ownership?
4. **What must the exit code be?** Success or failure of the main task; is a cleanup failure allowed to alter this code?

A script can print an error message to stderr yet still return **code 0**, or write partial output data and then return an error. Hence, **logs, data, and termination status** are three signals that must be managed separately.

### 1.2. Simple Lifecycle Diagram

```mermaid
flowchart TD
    A["Start script"] --> B["Set permissions and create temp resources"]
    B --> C["Register cleanup"]
    C --> D["Run mandatory steps"]
    D --> E{"Outcome / stop request"}
    E -->|"Success"| F["Exit with code 0"]
    E -->|"Error / handled signal"| G["Exit with nonzero code"]
    F --> H["Run cleanup when shell exits"]
    G --> H
    H --> I["Caller observes exit code"]
```

This is a **conditional** model: not every way a process ends allows traps to run. For instance, **SIGKILL**, unrecoverable crashes, or power loss can prevent all cleanup.

## 2. Unix Signals: Asynchronous Requests, Not Ordinary Shell Commands

A *signal* is a Unix mechanism for notifying a process or process group of an event. Behavior depends on the signal, signal handler, kernel rules, and execution state. Signals commonly encountered with shells:

| Signal | Common Context | Meaning for Cleanup |
| --- | --- | --- |
| `SIGINT` / `INT` | User presses Ctrl+C in foreground terminal | Can use trap to receive a controlled interrupt request |
| `SIGTERM` / `TERM` | Tool/manager requests process to terminate | Should stop accepting new work and finish appropriate cleanup |
| `SIGHUP` / `HUP` | Terminal hangup or program-sent signal | Do not assume it always means logout in every context |
| `SIGQUIT` / `QUIT` | Often bound to Ctrl+\ per terminal config | May have different default behavior from INT, including core dump generation |
| `SIGPIPE` / `PIPE` | Writing to a pipe with no remaining read end | Can terminate producer early; not always a business error |
| `SIGCHLD` / `CHLD` | Child process state changed | Requires understanding `wait` and status collection, not just traps |
| `SIGKILL` / `KILL` | Forces process termination | **Cannot be caught, ignored, or trapped** |
| `SIGSTOP` / `STOP` | Forces process pause | **Cannot be caught, ignored, or trapped** |
| `SIGCONT` / `CONT` | Resumes a paused process | Does not mean task completed or process just received an exit request |

**Do not try sending signals to arbitrary system PIDs/PGIDs just to learn traps.** Examples below primarily use `kill -s TERM "$pid"` targeting a `sleep` process or child shell launched by the exercise itself; administrative privileges are not needed.

### 2.1. Who Receives Ctrl+C?

In a Unix terminal with job control, the terminal typically sends **SIGINT to the foreground process group**, not automatically to just the shell or the last PID in a pipeline. A script foregrounded by the shell may receive SIGINT simultaneously with child programs in the same group. Thus, if a script also sends signals to its children upon receiving INT, weigh avoiding duplicate stops or hitting the wrong group.

A successfully sent signal **does not guarantee** the target has terminated: a process may handle, ignore, or stop at an appropriate wait step. When children fall under the script's management, track and `wait` on that exact PID.

### 2.2. Signals Can Arrive at Arbitrary Points

Signals do not arrive in the exact order a developer expects. They can appear:

- Before resources finish being created.
- Between creating a resource and registering cleanup.
- While invoking an external tool.
- While cleanup itself is executing.
- When the script has handled a task error yet has not returned the error code to the caller.

Therefore, cleanup must **tolerate uncreated resources**, ideally be *idempotent*—re-running it causes no harmful side effects. It must also have **clear ownership boundaries**: an empty variable or miscomputed path must never turn into deleting out-of-scope data.

## 3. How Does `trap` Work in POSIX sh?

Common syntax:

```sh
trap 'commands_to_run' INT TERM
trap 'commands_to_run' 0
```

Where:

- `INT` and `TERM` are names of signal conditions.
- `0` is the special condition when the shell **terminates** (similar to the name `EXIT` in many shells).
- The action string is parsed by the shell as code **when the trap runs**, after registration.
- `trap - SIGNAL` typically restores **default handling** for the corresponding signal within what the shell permits.
- `trap '' SIGNAL` requests **ignoring the signal**; it is not deleting a handler.

Example printing only a notice when the script ends:

```sh
#!/bin/sh

trap 'printf "Script sap ket thuc\n" >&2' 0

printf 'Da xu ly cong viec minh hoa\n'
```

Run from a separate script process:

```sh
sh ./demo-trap.sh
```

Output will show the data line followed by the termination notice on stderr. The example creates no files and sends no signals. Do not type `exit` directly into an interactive terminal unless you intend to close the current session.

### 3.1. `trap` Registers Handlers in the Current Shell

Registering a trap mutates **shell state**. If `. ./library.sh` loads a library file and that file installs `trap ... 0`, the handler can replace the **caller's** previous handler. A library should not arbitrarily install or clear top-level traps unless its interface explicitly declares cleanup ownership.

A script executed via `sh ./script.sh` has its own shell environment; its traps do not become traps of the parent terminal.

### 3.2. Registering Multiple Times for the Same Signal

```sh
trap 'printf "FIRST\n"' 0
trap 'printf "SECOND\n"' 0
```

In typical shells, the **later** registration replaces the action of the earlier trap for the same condition. Do not assume traps are automatically chained into a list.

If multiple actions are needed at exit, create **one central cleanup function** and invoke steps in order with an explicit error policy, rather than multiple libraries competing to register `EXIT`.

### 3.3. Printing the Trap List for Diagnostics

In POSIX sh, `trap` with no arguments can print trap settings in a shell-supported format. This is a useful observation tool when suspecting a library overwrote a handler. Do not assume printed formats across Bash, dash, and other Unix shells are identical.

## 4. The Most Important Rule: Preserve the Original Exit Code

A script can fail and then clean up successfully. If it exits with the status of the cleanup operation, the caller will think the main task succeeded. Conversely, the main processing may succeed while mandatory cleanup fails. **How to prioritize error codes** must be a predefined decision.

### 4.1. The `$?` Pitfall When Logging

Suppose the following snippet sits at the end of a Bash script:

```bash
bash -c 'exit 7'
printf 'Buoc con da ket thuc\n' >&2
exit
```

The `printf` command normally succeeds, so an argumentless `exit` may pass **0** instead of **7** to the caller. The right pattern when needing to keep the child command's status:

```bash
bash -c 'exit 7'
child_status=$?
printf 'Buoc con tra ma %s\n' "$child_status" >&2
exit "$child_status"
```

When placing both patterns in **separate scripts**, an interactive shell calling `bash ./script.sh` can observe the child script's `$?`. Do not paste `exit` commands directly into a terminal used for other work.

### 4.2. Passing the Code into the Cleanup Function

An easily controllable design has the cleanup function accept the **status to preserve** as an argument:

```sh
cleanup() {
    original_status=$1
    printf 'Dang don dep, original_status=%s\n' "$original_status" >&2
    # Buoc thu hoi tai nguyen duoc them vao day.
    return 0
}

if false; then
    main_status=0
else
    main_status=$?
fi

cleanup "$main_status"
exit "$main_status"
```

In this example, `false` only simulates failure without harming resources. Status 1 is preserved across the cleanup call. However, this snippet only cleans up along a **programmed path**: if an early `exit` occurs in another branch or a signal terminates execution, cleanup can be skipped.

### 4.3. Cleanup with `trap` for Exit Time

POSIX shell pattern with a **central exit handler**:

```sh
#!/bin/sh

on_exit() {
    original_status=$1
    trap - 0
    printf 'Dang ket thuc, ma goc=%s\n' "$original_status" >&2
    exit "$original_status"
}

trap 'on_exit "$?"' 0

false
exit "$?"
```

Explanation:

1. `trap 'on_exit "$?"' 0` registers code to run when the shell terminates.
2. **Single** quotes keep `$?` unexpanded at registration time; it is evaluated when the trap actually runs.
3. `on_exit` receives the status at exit time as argument `$1`.
4. `trap - 0` clears the exit handler before the handler itself calls `exit`, avoiding reliance on how implementations handle re-entrant trap calls.
5. `exit "$original_status"` restores the code the caller needs to observe.

In POSIX shell, the exit status after running an exit trap action usually remains the status existing prior to the action; even so, **saving and passing the code explicitly** clarifies the contract for readers and avoids helper functions accidentally calling `exit` with another code.

### 4.4. Should a Cleanup Failure Alter the Main Error Code?

Suppose the main task succeeded yet failed to delete a temp file containing sensitive data. If the requirement mandates clean deletion, **returning 0 is inappropriate**. A simple policy:

- If the main task is **nonzero**, prioritize the main task's code while logging the cleanup error.
- If the main task is **0** yet mandatory cleanup fails, return a dedicated cleanup code, e.g., **4**.
- If cleanup is strictly best-effort and does not affect business requirements, keep the original code and log appropriate diagnostics.

Do not silently put `rm ... || true` on mandatory cleanup just to report success. Also do not let an auxiliary log statement turn the main error code into another code.

## 5. Common Case: Trapping `EXIT`, `INT`, and `TERM`

In POSIX shells, condition `0` indicates when the shell terminates; Bash also provides the name `EXIT`. For scripts needing to run across various `/bin/sh` implementations, writing `trap ... 0` is widely recognizable.

A conceptual template:

```sh
#!/bin/sh

cleanup() {
    original_status=$1
    trap - 0
    printf 'Cleanup; status=%s\n' "$original_status" >&2
    exit "$original_status"
}

trap 'cleanup "$?"' 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Script dang chay\n'
```

- When terminating normally after a successful `printf`, the code is usually 0.

- When the shell **executes the INT trap**, the `exit 130` action terminates the shell and triggers exit cleanup. `130` is an **illustrative convention code** commonly used for SIGINT (128 + 2); not every platform guarantees that numeric rule.

- Similarly, `143` is commonly used for SIGTERM (128 + 15) in typical Linux environments. Do not rely on specific signal numbers when high portability is needed; documented application status codes can be used instead.

- If a signal was **ignored prior to launch**, POSIX has limits preventing a trap from turning it back into a catchable signal inside a non-interactive shell. Do not assume registering a `trap` always takes effect for all signals and launch modes.

### 5.1. Why `trap cleanup TERM` Alone May Not Suffice

```sh
# PATTERN MISSING STATUS CONTRACT:
# trap 'printf "Cleanup on TERM\n" >&2' TERM
```

If the `TERM` action only prints a message and returns, the shell may **continue executing** the remainder rather than stopping as the manager intended. When TERM's intent is graceful shutdown, the handler must decide to **stop accepting new work**, ask children to stop, and **exit with an appropriate code**.

A common approach is having signal traps `exit` per policy while the exit trap is the **single place** reclaiming resources. That avoids duplicating cleanup steps across separate handlers for `INT`, `TERM`, and `HUP`.

### 5.2. If You Need to Preserve "Killed by Signal" Semantics

Some supervisors distinguish a **normal exit code** from a process **genuinely terminated by a signal**. Calling `exit 143` from a TERM handler is not strictly equivalent to the kernel terminating the process with SIGTERM: the exit status seen by the caller can differ at the detailed API layer.

When preserving exact signal semantics is required, you may need a mechanism to **restore the default handler and re-send the signal to the process itself** after cleanup. That pattern is environment-dependent and risks looping or unexpected effects if written wrongly. This lesson prefers **translating to an application error code** in the entrypoint and requires testing the contract against the real supervisor.

### 5.3. When a Signal Arrives While Waiting on an External Command

The shell is not required to execute the trap snippet at the exact instant the physical signal arrives. If the script is waiting on a synchronous foreground command, trap processing may be **deferred until the command returns** per shell rules. If the signal was sent to the entire terminal process group, the child command may receive the signal at the same time.

Therefore, do not build a contract promising "cleanup will finish instantly in every case." Set **timeouts** and stop strategies at the process-management layer when hard stop deadlines are required.

## 6. Quoting When Registering a Trap: Avoid Premature Expansion

A trap accepts a string of shell code. If double quotes are used at registration time, the shell may expand variables **immediately**:

```sh
name='old'
trap "printf 'Current name: %s\n' '$name'" 0
name='new'
```

In the pattern above, the action is constructed with the value `old` at registration time, so at exit it does not pick up `new`.

With outer single quotes:

```sh
name='old'
trap 'printf "Current name: %s\n" "$name"' 0
name='new'
```

When the trap runs, `name` is read at **that moment**, so the result is normally `new`.

### 6.1. Why Is Splicing Untrusted Data into a Trap String Dangerous?

Patterns like:

```sh
# DO NOT CONCATENATE UNTRUSTED INPUT PATHS INTO CODE:
# trap "rm -f $user_path" 0
```

When the shell parses the action, spaces, quotes, or control characters in the value can change semantics; with crafted inputs, there is also the risk of interpreting data as **shell code**. This is both a quoting bug and an interface design flaw.

A safer pattern is **registering a fixed function name** and having the function read properly established variables:

```sh
tmp_file=''

cleanup() {
    if [ -n "$tmp_file" ] && [ -f "$tmp_file" ]; then
        rm -f "$tmp_file"
    fi
}

trap 'cleanup' 0
```

However, this short example is **not sufficient** for production: ensure `tmp_file` is a path **created and owned by the script**, resides in a trusted area, and cannot be replaced by a dangerous value. Checking solely with `-f` does not resolve TOCTOU races or symlinks along paths modifiable by other actors.

**Rule:** do not use `eval` or concatenate unverified strings into trap code. Proper quoting is necessary, while resource ownership decides what gets deleted.

## 7. Creating Appropriately Permitted Temp Areas and Cleaning Within Scope

A common use case for `trap` is cleaning up intermediate files. Yet a deletion command targeting the wrong path can be worse than the failure it is handling. Thus, before adding `rm`, establish the **script-created temporary area**, access permissions, and the list of resources permitted for reclamation.

### 7.1. Avoid Predictable Temporary File Names

Patterns like `/tmp/report.tmp` or `/tmp/task.$$` are unsafe on shared systems: names can collide or be pre-created by another process, including as symlinks. `$$` is the shell's PID per its semantics and is **not a secret random source**.

Linux, macOS, and many BSDs provide the `mktemp` utility, so a private temporary directory is often created with a randomized template; however, **`mktemp` is a common utility rather than a uniform mandatory interface across all POSIX sh**. Verify syntax on the target system.

```sh
umask 077
work_dir=$(mktemp -d "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX") || exit 3
printf 'Temporary dir created: %s\n' "$work_dir"
```

- `umask 077` requests that newly created files/directories **grant no group/other permissions** under common mode-bit rules.

- `mktemp -d` creates a temporary directory with a unique name; it does not just print a hypothetical name.

- `${TMPDIR:-/tmp}` chooses the temp parent directory if `TMPDIR` is set and non-empty, otherwise falling back to `/tmp`. In privileged tasks, **never blindly trust** environment variables controlled by others.

- Paths can contain spaces; always quote `"$work_dir"` when using it.

**The example above creates a real directory.** Run only in a writable test environment with a cleanup procedure; the next section shows a complete script with a trap.

### 7.2. Avoid `rm -rf` on Unvalidated Variables

A dangerous pattern:

```sh
# DO NOT RUN:
# rm -rf "$work_dir"
```

Simply quoting a variable is **not enough** to prove it is a script-owned temporary directory. If the variable is mistakenly assigned an important path, the shell will still delete whatever that value holds.

If an exercise creates only one file and one temporary directory, a safer cleanup is **deleting the exact known file**, then using `rmdir` for the **directory that must be empty**:

```sh
if [ -n "$work_dir" ] && [ -d "$work_dir" ]; then
    rm -f "$work_dir"/output.tmp
    rmdir "$work_dir"
fi
```

In the example, `rm -f` must still target **only a path created and controlled by the script**. `rmdir` fails if other files remain in the directory, preventing recursive deletion of unexpected resources. If multiple intermediate files exist, manage an **explicit list of files** rather than recursively deleting a tree based on a hard-to-verify variable.

### 7.3. Complete POSIX Script: Cleaning Up a Temp Area

Save the following content into **`safe-cleanup.sh`** in a test directory. The script creates a temporary directory, writes an owned file, and cleans it up before exiting. The example assumes the system has `mktemp -d` and the syntax shown above.

```sh
#!/bin/sh

umask 077
work_dir=''

cleanup() {
    original_status=$1
    trap - 0

    if [ -n "$work_dir" ] && [ -d "$work_dir" ]; then
        if [ -e "$work_dir/output.tmp" ]; then
            if ! rm -f "$work_dir/output.tmp"; then
                printf 'ERROR: cannot delete temp file\n' >&2
                if [ "$original_status" -eq 0 ]; then
                    original_status=4
                fi
            fi
        fi

        if ! rmdir "$work_dir"; then
            printf 'ERROR: temp directory not empty/accessible\n' >&2
            if [ "$original_status" -eq 0 ]; then
                original_status=4
            fi
        fi
    fi

    exit "$original_status"
}

trap 'cleanup "$?"' 0
trap 'exit 130' INT
trap 'exit 143' TERM

if work_dir=$(mktemp -d "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX"); then
    :
else
    printf 'ERROR: cannot create temporary directory\n' >&2
    exit 3
fi

if printf 'demo content\n' > "$work_dir/output.tmp"; then
    printf 'Wrote temporary data\n'
else
    printf 'ERROR: cannot write temporary file\n' >&2
    exit 3
fi

printf 'Main task completed\n'
exit 0
```

**What to observe:**

1. `work_dir=''` is set before registering the trap; if the script ends early, the cleanup function knows no directory exists to delete.
2. `trap 'cleanup "$?"' 0` registers **one cleanup point when the shell terminates**.
3. `trap 'exit 130' INT` and `trap 'exit 143' TERM` express two controlled stop paths (numbers follow common Linux conventions).
4. The directory is created with `mktemp -d` and `umask 077`, avoiding fixed colliding paths.
5. Cleanup deletes only `output.tmp` created by the script and uses `rmdir` to refuse deleting a directory holding unexpected contents.
6. If the main task returns 0 yet mandatory cleanup fails, the example chooses code **4**. If the main task already errored, the example prioritizes the main error code while still logging cleanup errors.

This template clarifies structure yet is **not an absolute guarantee against every adversary**. A signal can arrive right between `mktemp` creating the directory and command substitution assigning the result to `work_dir`; if the shell exits in that narrow window, the newly created name is not yet in the variable for cleanup. For privileged tasks or strict zero-leak requirements, use stronger system/manager mechanisms and resource creation protocols.

Additionally, if `TMPDIR` or the parent directory is controlled by an untrusted party, check permissions and location before use. **Do not run this script as root just to practice.**

### 7.4. A Trap Does Not Replace Checking Operation Results

Even with a cleanup handler installed, the script body must still:

- Verify `mktemp` succeeded before using the path.
- Check file writes and data-processing commands.
- Avoid publishing the output file before verifying contents and status.
- Maintain appropriate read/write permissions on intermediate data.
- Decide whether a cleanup failure fails the whole task.

A trap only helps **run part of the work at the right moment**; it does not verify the correctness of the main step.

## 8. Choosing Cleanup Points by Resource Lifecycle

Not every resource should wait until `EXIT` to be cleaned up. Some resources serve a single step and should be released **immediately after that step**; others must persist until the entire task confirms success.

| Resource | Appropriate Cleanup Time | Reason |
| --- | --- | --- |
| Intermediate file used in one filter | Right after the step using it finishes | Reduces disk space and data exposure |
| Job-wide temporary directory | When the job ends, in `EXIT` or `finally` | Shared across steps; needs one owner |
| Child process required for the job | When processing ends or stop requested; wait for status | Avoids leaving orphaned/stray processes |
| Resource lock | After finishing critical section, even if it errors | Reduces risk of locks held too long |
| Staging result file | On successful publish or controlled abort | Prevents readers seeing incomplete data |
| Activity log file | Usually kept on error | Preserves diagnostics, yet secrets must be protected |
| User input file | **Never auto-delete** unless part of contract | Not a temporary resource of the script |

### 8.1. Distinguish *Commit* and *Rollback*

In automation, cleanup sometimes includes **undoing actions**. Yet not every effect can be undone. Having sent an email, called a payment API, or pushed a record to another system, deleting a temporary file does not make those side effects vanish.

Therefore, separate:

1. **Local cleanup:** reclaiming file descriptors, temp files, locks, and script-managed processes.
2. **Commit:** publishing output only after mandatory steps and data checks pass.
3. **Compensation/rollback:** distinct business operations that can themselves fail and require idempotency contracts, not just an `rm` command.

Do not stuff everything into a TERM handler and assume the system will cleanly revert to its initial state.

### 8.2. Staging Before Publishing Results

A pipeline can emit **partial data** and then fail. Writing directly to the public file lets consumers see incomplete results.

Conceptual pattern:

```sh
# Structural example; substitute real input/tools and verify permissions:
# work_file="$work_dir/output.tmp"
# if producer > "$work_file" && validate "$work_file"; then
#     mv "$work_file" "$final_path"
# else
#     printf 'Output chua duoc cong bo\n' >&2
#     exit 7
# fi
```

`producer` and `validate` are placeholder names, not real commands. In real apps, whether `mv` guarantees atomic rename depends on **the same filesystem**, platform, and write behavior; you must also handle conflicts, file permissions, and an already-existing destination. Staging cleanup should belong to **one clear owner**, and never delete the destination file just because cleanup does not know whether `mv` succeeded.

## 9. Child Process Cleanup: Request Stop, Then Wait for Exit

A script can spawn background tasks with `&`. Upon receiving TERM or INT, it must decide whether children are allowed to continue or must stop. However, you cannot safely manage a process merely by sending a signal and exiting immediately.

### 9.1. Direct Child PID and `wait`

In Bash, a simple example:

```bash
sleep 30 &
child_pid=$!

printf 'Started child PID=%s\n' "$child_pid"
if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi

printf 'Child exit status=%s\n' "$child_status"
```

With a single `sleep`, `$!` is normally the PID of the backgrounded process; `wait "$child_pid"` collects its exit status. `wait` does not automatically prove every further process that `sleep` or another program **might** have spawned has ended.

### 9.2. Lightweight Child Management Pattern for Learning `TERM` and `EXIT`

The following example should be placed in a **separate Bash script**, not sourced in a shell managing important work:

```bash
#!/usr/bin/env bash

child_pid=''

cleanup() {
    local original_status=$1
    trap - EXIT

    if [[ -n $child_pid ]]; then
        # Target only the child launched by this script itself.
        # Send TERM if child still exists; do not signal by group.
        if kill -0 "$child_pid" 2>/dev/null; then
            kill -TERM "$child_pid" 2>/dev/null || :
        fi

        # Child may have already exited; still collect status.
        wait "$child_pid" 2>/dev/null || :
    fi

    printf 'Cleanup finished, status=%s\n' "$original_status" >&2
    exit "$original_status"
}

trap 'cleanup "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 30 &
child_pid=$!

if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi
child_pid=''
exit "$child_status"
```

This pattern illustrates: saving the child PID, `wait`, and a cleanup handler in the parent shell. To test the success path faster, replace `sleep 30` with `sleep 2` in your **exercise file**.

**Limitations to understand:**

- `kill -0` only checks existence/permission to signal per kernel semantics, not definitive proof the process is still the exact old target. PIDs can be reused under certain conditions; managing direct children via `wait` reduces but does not eliminate all races.
- When a signal arrives while the shell is in `wait`, Bash may return early and run the trap; the handler must still manage child state and signal interaction appropriately.
- If the **terminal** sent INT to the whole foreground process group, the child may have already received INT **directly**; having the handler also send TERM is an application policy, not a requirement of job control.
- If the child ignores TERM or hangs, `wait` in cleanup can block indefinitely. Systems requiring timeouts need a **supervisor or dedicated time-limiting strategy**, not just a trap.
- If the child created its own process group/session or grandchildren, stopping the child PID does not necessarily stop the entire process tree; managing the whole tree requires appropriate mechanisms, never guessing a PGID from a PID.

### 9.3. Avoid Group-Wide Signals Without Verifying Scope

On Unix, some `kill` interfaces support targeting a **process group** using negative numbers. This is a powerful operation that can affect multiple processes outside the job you intended.

```sh
# ILLUSTRATION ONLY, DO NOT RUN:
# kill -TERM -- -"$pgid"
```

In shells with job control and when a script runs in the same process group as other programs, signaling the whole group can **signal your own shell**. Hence, a cleanup lesson example **does not automatically use negative PGID commands**. When you truly need group management, create the group via controlled mechanisms and verify ownership/membership before sending.

### 9.4. SIGCHLD Does Not Replace `wait`

A `CHLD` trap can indicate that a child's state changed, yet it does not hand the shell **the code of each finished child** as a single result. If a script needs to know which child failed, it must save PIDs, track state, and `wait` on the exact processes, while handling multiple children finishing close together.

Do not write a complex `trap CHLD` just to replace a simple `wait` loop over PIDs directly managed by the script.

## 10. Traps and Process Groups: Do Not Confuse Handlers with Signal Delivery

**Process group** is the unit to which a terminal can send signals like INT/TSTP; a **trap** is an action inside a specific shell when that shell itself receives a signal. The two mechanisms are related yet not identical:

```mermaid
flowchart LR
    T["Terminal foreground PGID"] -->|"SIGINT"| P1["Shell / script"]
    T -->|"SIGINT"| P2["Child process"]
    T -->|"SIGINT"| P3["Pipeline stage"]
    P1 -->|"Bash/POSIX trap if set"| C["Shell cleanup"]
    P2 --> A["Own handler / default action"]
    P3 --> B["Own handler / default action"]
```

A signal sent to a group does not mean **one shell trap** can do the cleanup work of every child program. Each process has its own lifecycle. If children hold their own resources, they too need handlers or appropriate shutdown mechanisms.

### 10.1. Job Control Works Differently in Non-Interactive Scripts

In interactive Bash, `fg`, `bg`, and `jobs` usually manage job process groups. In Bash running a non-interactive script, job control is usually **off by default**, even though `&` and `wait` still work.

Thus, automation scripts should not expect to run `fg %1` upon receiving TERM to "clean up" a child: a job specifier like `%1` only has meaning in a **specific shell's job table**, not as a system-wide stable PID/PGID.

### 10.2. A Trap Receiving a Signal Does Not Mean Cleanup Code Runs Instantly

While the shell is waiting on a foreground command, trap processing can be **deferred** until that command finishes or returns control per shell semantics. Meanwhile, the child command may also receive the same signal from the terminal.

This explains situations where "the user pressed Ctrl+C yet the cleanup message only appeared after the underlying program stopped." If a hard stop deadline is required, combine timeouts and supervisor policies rather than relying on traps as a real-time mechanism.

## 11. Subshells, Pipelines, and Command Substitution: Which Context Owns the Trap?

A script may execute code inside `( ... )`, a pipeline, or `$(...)`. Those contexts may run in a **subshell** or another process, and how traps/variables are inherited follows specific rules.

### 11.1. A Parent Shell's Trap Does Not Automatically Clean Up Subshells

```sh
#!/bin/sh

trap 'printf "PARENT EXIT\n" >&2' 0

(
    printf 'Inside subshell\n'
)

printf 'Parent continues\n'
```

Do not assume that **every** `( ... )` exiting will run the `PARENT EXIT` action as if the parent shell exited. POSIX specifies that caught traps are normally reset in subshell environments with certain exceptions, and Bash has its own inheritance rules. To give a child context **its own** cleanup, install the handler in the appropriate context.

### 11.2. Example Installing Cleanup Inside a Subshell

```sh
(
    trap 'printf "Subshell cleanup\n" >&2' 0
    printf 'Subshell work\n'
)

printf 'Caller continues\n'
```

Here the trap is **registered directly inside the subshell**. When the subshell exits normally, it performs its own cleanup; the caller continues running.

If files are created or shared disk resources modified inside the subshell, those effects persist even though subshell variables do not return to the caller. Subshells isolate **shell state**, not security sandboxes.

### 11.3. Command Substitution Pitfall

```sh
make_value() {
    printf 'VALUE\n'
}

value=$(make_value)
printf 'Value=<%s>\n' "$value"
```

Command substitution can run in a subshell environment and **strips trailing newlines** from stdout. Thus, do not rely on a variable assignment inside a function executed inside `$(...)` updating a variable in the caller. Whether the parent shell's cleanup handler is inherited also cannot be inferred simply from the script containing a trap.

When temporary resources are needed inside a command substitution step, let **that step itself** own and release the resources within its lifecycle, rather than expecting a subshell-only variable to update back to the parent.

### 11.4. Pipelines and Cleanup Order

Pipeline stages can run concurrently. If a consumer exits early, the producer may receive `SIGPIPE`, while some stages may have already written partial data. Pipeline status in POSIX shells usually reflects the last stage; Bash offers `pipefail` and `PIPESTATUS`, though you cannot assume them when running under every `/bin/sh`.

When a pipeline step holds resources requiring mandatory cleanup, determine:

1. Which stage **owns** the resource?
2. Does the trap run in the **exact owning process**?
3. Does the caller **wait for and check** the codes of all mandatory stages?
4. Should partial output be kept for diagnostics or discarded?

A single trap placed in the parent shell is **not enough** to prove every pipeline stage completed properly or reclaimed all resources.

## 12. Bash Has Additional Traps: `ERR`, `DEBUG`, `RETURN`, and `EXIT`

Bash extends POSIX shell capabilities with special trap conditions:

| Bash Trap | General Meaning | Notes |
| --- | --- | --- |
| `EXIT` | Shell is about to terminate | Suited for cleaning up shell-owned resources |
| `ERR` | A command/pipeline meets Bash-defined error conditions | Has syntactic-position exceptions; not "every error is always caught" |
| `DEBUG` | Before commands per Bash rules | Can run very frequently and easily cause side effects |
| `RETURN` | When a function or sourced file completes per Bash rules | Not a universal replacement for `finally` in every function |

The `ERR`/`DEBUG`/`RETURN` traps **should not be treated as mandatory POSIX sh features**. If portable scripts are needed, prefer explicit error-code checking and appropriate `0`, `INT`/`TERM` traps.

### 12.1. `ERR` Does Not Replace `if` and Status Checking

```bash
#!/usr/bin/env bash

trap 'printf "ERR trap: status=%s\n" "$?" >&2' ERR

if false; then
    printf 'Never runs\n'
else
    printf 'Handled failure in if\n'
fi
```

In Bash, commands used as conditions of `if` fall under **exceptions** where `ERR`/`errexit` normally do not trigger as they would for a failing command in an ordinary position. Therefore, do not design logic assuming "trap ERR will always run whenever any command returns nonzero."

Contexts such as `while`, `until`, `&&`/`||` branches, `!`, and pipelines have specific exceptions or rules. Bash also has the **`errtrace`** option affecting ERR trap inheritance into functions, command substitutions, and subshells. They make scripts harder to predict if not specifically tested.

### 12.2. `set -e` and `ERR` Are Not a `try/finally` Construct

- `set -e` can cause the shell to exit in certain error situations, yet has **contextual exceptions**.

- `trap ... ERR` can assist with logging, yet **does not guarantee** the shell will exit after the action or that every error will be observed.

- `trap ... EXIT` can help clean up at shell termination, yet does not run if the process receives SIGKILL, crashes without allowing handlers, or is immediately terminated by the OS.

When a mandatory step requires clear failure handling, it is often more readable with:

```bash
if required_command; then
    printf 'OK\n'
else
    status=$?
    printf 'Required command failed: %s\n' "$status" >&2
    exit "$status"
fi
```

`required_command` is a placeholder name to replace with a real command. The code must be saved before printing logs; an independent EXIT trap can handle cleanup.

### 12.3. `DEBUG` and `RETURN` Are Advanced Tools

With `DEBUG`, the action can execute before many commands, adding overhead and creating security issues if logs include sensitive arguments or values. With `RETURN`, inheritance/triggering rules must be understood, especially with nested functions or sourced files.

Do not enable DEBUG/RETURN traps across the entire shell just to "print easier debug output" and forget to restore them. A public Bash library that enables such traps can alter the behavior of **every subsequent command the caller runs**.

## 13. Library Functions Should Clean Up Their Own Resources

A function can have multiple early return points (e.g., bad arguments, unreadable input, unwritable output). When resources serve only **a single function call**, there are two approaches:

1. **Clean up directly** before each `return`, or structure one common exit point.
2. **Isolate the body in a subshell** to have its own exit handler, if context limits and external side effects are acceptable.

### 13.1. One Common Exit Point Without Hijacking the Caller's Trap

Bash example managing only dummy state:

```bash
validate_and_format() {
    local input=$1
    local status=0
    local output=''

    if [[ -z $input ]]; then
        printf 'ERROR: input empty\n' >&2
        status=2
    else
        output="VALID:$input"
    fi

    # Function's own cleanup point, if resources exist.
    # No need to hijack the entire shell's EXIT trap.
    if (( status == 0 )); then
        printf '%s\n' "$output"
    fi
    return "$status"
}
```

No trap is needed here because no resources require reclamation if a signal stops the shell. If the function creates a temp file, caller or function must define who owns it and how cleanup runs if the function is interrupted.

### 13.2. Using a Subshell for a Function with Its Own Environment

```sh
isolated_step() (
    local_state='inside'
    trap 'printf "Isolated step ended\n" >&2' 0
    printf 'Step result: %s\n' "$local_state"
)

isolated_step
```

The function runs its body inside a subshell; the `trap 0` action is bound to this context. It does not mutate caller variables. However, **files, network connections, and child processes** created by the function remain real external effects.

Take care not to build overly nested trap systems: when a script has multiple libraries registering handlers, clarify ownership so two places do not delete the same file or signal the same PID.

### 13.3. Avoid Letting Library Cleanup Replace Application-Level Handlers

```sh
# NOT RECOMMENDED in a dot-sourced library:
# trap 'rm -f "$library_tmp"' 0
```

The new action can overwrite the entrypoint's previous trap. Better design:

- The library provides a `library_cleanup` function for the caller to **invoke explicitly**.
- The entrypoint owns **one EXIT handler** and manages the verified list of resources/cleanup functions of its components.
- If local cleanup is needed, isolate it in a subshell or separate process with clearly documented lifecycle.

Do not copy a POSIX cleanup function straight into PowerShell expecting equivalent semantics; PowerShell has different scoping, exceptions, and output streams.

## 14. PowerShell: Prefer `try / finally` and Structured Resource Management

PowerShell has execution-scoped error handling and cleanup via `try`, `catch`, and `finally`. This is usually the more direct choice when releasing resources at the end of an operation.

### 14.1. Signal-Free Example: `finally` Runs After Success or Error

```powershell
function Invoke-Demo {
    param([switch]$Fail)

    try {
        Write-Output 'Start work'
        if ($Fail) {
            throw 'Simulated error'
        }
        Write-Output 'Finished work'
    }
    finally {
        [Console]::Error.WriteLine('Cleanup in finally')
    }
}

try {
    Invoke-Demo -Fail
} catch {
    [Console]::Error.WriteLine("Caller caught: $($_.Exception.Message)")
}
```

If `throw` occurs, `finally` still runs **during normal PowerShell-managed unwinding** before the error propagates to the caller. However, `finally` is no guarantee when the process is forcefully killed, suffers an unrecoverable runtime crash, the OS shuts down abruptly, or power is lost.

### 14.2. `Write-Error` Is Not a Terminating Exception by Default

Some cmdlets emit a **non-terminating error**: the error action is recorded yet the script may continue; `catch` does not necessarily run. When an error must trigger `catch`:

```powershell
try {
    $text = Get-Content -LiteralPath './input.txt' -ErrorAction Stop
    $text | Write-Output
}
catch {
    [Console]::Error.WriteLine(
        "Read failed: $($_.Exception.Message)"
    )
    throw
}
finally {
    [Console]::Error.WriteLine('Read phase ended')
}
```

This snippet requires `input.txt` to exist to observe the success branch. In the error branch, `throw` rethrows the terminating error for the caller to handle. For scripts run via `pwsh -File` needing specific exit codes for CI, the **entrypoint** must apply an appropriate `exit N` policy.

### 14.3. Cleaning Up .NET Resources with `Dispose()` When Appropriate

.NET objects may implement `IDisposable` to release resources. When a PowerShell function opens a stream or `IDisposable` resource, ensure `Dispose()` is called in `finally` after confirming ownership.

Illustrative example:

```powershell
$stream = $null
try {
    # Run only in a writable test directory.
    $stream = [System.IO.File]::Open(
        './demo-stream.tmp',
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write
    )
    $bytes = [System.Text.Encoding]::UTF8.GetBytes('demo')
    $stream.Write($bytes, 0, $bytes.Length)
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
}
```

This example **creates a real file** via `CreateNew` and errors if the file already exists. `Dispose()` frees the stream; **it does not delete the file**. To delete a temp file, add a separate step targeting only the script-created path and check for deletion errors; never delete a user-supplied path without authorization.

### 14.4. Jobs and External Processes Require Separate Management

PowerShell `Start-Job` creates a **PowerShell job**, whereas `Start-Process` launches an **external process**. Both require separate lifecycle management: waiting for completion, collecting results/error codes, handling cancellation, and cleaning up resources.

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Done'
}

try {
    Wait-Job -Job $job | Out-Null
    Receive-Job -Job $job
}
finally {
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
}
```

`Remove-Job` removes the job object per PowerShell mechanics; it is **not a general solution for stopping all native grandchild processes** a job might spawn. If the job is still running, an appropriate stop/wait policy is needed; do not treat one job-cleanup command as proof the entire process tree terminated.

### 14.5. Engine Events Do Not Universally Replace `finally`

PowerShell has an event infrastructure and engine-lifecycle events across versions/hosts. However, do not view callbacks like **PowerShell.Exiting** or similar events as direct equivalents to Unix `trap TERM`/`trap EXIT`: whether they run when the host is killed or shuts down abruptly depends on the platform, host, and termination mechanism.

For a discrete processing step, **`try/finally` and caller-managed lifecycle** are usually easier to test. For long-lived services, use service management mechanisms and application-level graceful shutdown requests.

## 15. Cases Where Traps Cannot Save You

Shell cleanup is a **best-effort mechanism within the scope of shell-handleable events**, not an absolute guarantee. There are situations where handlers do not run or fail to complete:

| Situation | What Can Happen? | Complementary Design Direction |
| --- | --- | --- |
| `SIGKILL` | Process terminated without running traps | Use supervisor, startup cleanup, or resource TTL |
| `SIGSTOP` | Process paused; STOP cannot be trapped | Do not treat stopped as completed; manage external timeout |
| Power loss or kernel panic | No process remains to run cleanup | Durable transactions, journals, recovery mechanisms |
| Script crash due to severe runtime fault | Traps may not run to completion | Avoid sole reliance on exit handlers |
| Signal arrives between two resource-creation steps | Handler does not yet know new resource name | Shrink race window, atomic creation/naming, recovery mechanism |
| TERM sent to shell but not children | Children may keep running after shell exits | Supervisor managing process tree; control PID/PGID |
| Child ignores signal or hangs | Cleanup `wait` may wait indefinitely | Manager-level timeouts and escalation policy |
| Cleanup fails due to permissions or I/O | Temp files/locks remain | Selective logging, return cleanup error if contract requires |
| Trap overwritten by another library | Original handler is no longer called | Establish one entrypoint owner; inspect `trap` when debugging |
| Cleanup invoked multiple times | Could delete wrongly or emit duplicate errors | Idempotent design, check state and ownership |

### 15.1. Cleanup Must Tolerate Re-Execution

In some systems, error paths call cleanup explicitly and then the exit handler invokes it again. Good design practices:

1. Maintain state variables describing whether the resource was created.
2. Paths are created and controlled by the script itself, never taken directly from user input.
3. After successful release, mark state as "released" if appropriate.
4. Subsequent calls must never delete any **new** object merely because it shares the old name.

**Do not rely solely on `[ -f "$path" ]`** if the parent directory is writable by another party: check-then-delete is not atomic, and the object at that path can change.

### 15.2. Cleanup Can Receive Additional Signals

If cleanup is interrupted by a new INT/TERM, it might clean up only part of the resources. You can temporarily adjust handlers during the cleanup phase to reduce reentrancy risk, yet you must weigh needed signals, time bounds, and hung-process scenarios.

Example illustrating **unregistering EXIT** before calling `exit` inside the handler:

```sh
on_exit() {
    original_status=$1
    trap - 0
    printf 'One cleanup pass\n' >&2
    exit "$original_status"
}
trap 'on_exit "$?"' 0
```

This pattern covers **basic exit handler registration**, not protection against all signals or all reentrancy forms. Evaluate INT/TERM policies separately when writing critical services.

## 16. Diagnosing Cleanup and Exit-Code Bugs

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| Child script fails with 7 yet parent returns 0 | Successful logging/cleanup overwrote `$?` | Save error code early, `exit "$original_status"` |
| Installed TERM trap yet script keeps running | TERM handler only logs and returns | Define intentional exit path, use unified exit handler |
| Trap prints stale variable value | Variable expanded at registration with double quotes | Register fixed action in single quotes, read variable at runtime |
| Trap called twice or deletes same file twice | Explicit cleanup and overlapping traps | Single owner; track cleaned state; idempotent |
| Cleanup deleted wrong file | Input-supplied path or predictable temp name | Private temp area, script-created file list, avoid blind `rm -rf` |
| Temp file left behind after SIGKILL | KILL cannot be trapped | Recovery/TTL mechanisms and out-of-process resource management |
| Child job still running after shell exits | Child missed or ignored TERM; detached session | Intentionally track PID/PGID, use appropriate supervisor |
| `wait` in cleanup never finishes | Child hung or ignores signals | External timeout, controlled escalation |
| `trap ERR` did not run inside `if` | Bash contextual exception | Use `if command; then ... else status=$?; ... fi` for mandatory logic |
| Cleanup in subshell did not update outer variable | Shell state is isolated | Pass results via stdout/exit code/structured files |
| PowerShell `catch` did not run | Cmdlet emitted non-terminating error | Use `-ErrorAction Stop` on appropriate cmdlets |
| PowerShell `finally` did not run on process kill | No opportunity for normal unwinding | Do not promise guarantees on forced kill; use manager |
| Used `nohup` yet job stopped on logout | Nohup is not a service manager; other FD dependencies | Check resources and process-management setup |
| Output remains even though job failed | Producer wrote partial data before failing | Staging, verify all step statuses, publish only after passing |

### 16.1. Questions When a Temp File Is Not Cleaned Up

1. **When was the resource created?** Possibly before assigning the tracking variable or installing the handler?
2. **Which shell is running?** POSIX sh, Bash, zsh, or PowerShell; is trap syntax/signal handling right?
3. **Did the process actually receive the signal?** Was it aimed at PID or group, and was the shell in the terminal foreground?
4. **Did the cleanup action belong to the right process?** Did the function run in the parent shell, subshell, pipeline, or PowerShell job?
5. **Was the trap overwritten?** Did a sourced library register a new trap?
6. **Did cleanup itself error?** Changed permissions, non-empty directory, invalid path, or filesystem fault?
7. **What was the original exit code?** Was it overwritten by a log print or another function call?
8. **Is cleanup scope safe?** Can you prove every path is a script-created, owned resource?

In real systems, do not enable full environment logging or dump secrets to stderr just to debug. Log enough to identify failure phase, PID, and status codes within proper permission scopes while protecting sensitive data.

## 17. A Cleanup Design Runbook for Automation

Use the following workflow when preparing a batch-processing or pipeline script:

1. **List resources:** temp files, temp directories, child PIDs, connections, locks, and staging output files.
2. **Assign owners:** entrypoint, function, subshell, or service manager — never let two components delete arbitrarily.
3. **Define supported signals:** TERM/INT are common; decide policies for HUP, SIGPIPE, or child errors.
4. **Initialize state:** clearly represent absent file names/PIDs (e.g., empty variables) so uncreated resources are not deleted.
5. **Register cleanup as early as sensible**, before long phases or phases allocating many resources.
6. **Create resources safely:** private temp area, appropriate permissions, unpredictable names, no untrusted data in control paths.
7. **Check main step codes:** save `$?` or per-stage statuses if pipelines can mask errors; in PowerShell, use proper error handling.
8. **Execute controlled cleanup:** release only script-owned resources, log cleanup errors, prevent duplicate deletion.
9. **Decide final code:** whether main error or cleanup error takes precedence in each scenario.
10. **Test abnormal paths too:** missing input, unwritable file, TERM while waiting on child, cleanup failure, supervisor timeout, and forced termination.

Do not try to prove "traps always run" with a single `Ctrl+C` test. Good tests must **observe file presence/absence, child state, stdout/stderr, and caller exit codes**, and account for signals arriving before or after allocation steps.

## 18. Practice Exercises and Answers

### Exercise A — Why Use `trap 0` If Cleanup Is Already at the End of the Script?

A script creates a temp file, runs three steps, and only deletes the file after step three. Step two can call `exit 7`.

**Answer:** The `exit 7` path skips cleanup statements written after step three. Registering **a cleanup on shell termination** via `trap ... 0` routes both normal exits and many error exits through the handler. Still, it does not guarantee cleanup on SIGKILL, power loss, or severe crashes.

### Exercise B — `trap` Registered Twice

```sh
trap 'printf "A\n"' 0
trap 'printf "B\n"' 0
```

**Answer:** The second handler normally **replaces** the first handler for the same condition `0`; it does not build a list of A and B. If both steps are needed, write a cleanup function and call both operations inside one action with a clear status policy.

### Exercise C — Losing the Error Code When Logging

```sh
false
printf 'Main task failed\n' >&2
exit
```

**Answer:** The final `exit` may pass **0** because `printf` succeeded. Fix by saving the code **immediately after the main command**:

```sh
false
status=$?
printf 'Main task status=%s\n' "$status" >&2
exit "$status"
```

Practice inside a **child script**, not directly in an interactive terminal since `exit` can close your session.

### Exercise D — Single or Double Quotes When Registering a Handler?

```sh
value='before'
trap 'printf "Value=%s\n" "$value"' 0
value='after'
```

**Answer:** The output is normally `Value=after`, because `$value` inside the action sits inside single quotes at **registration**, expanding only when the trap executes. If `$value`'s contents were interpolated into the action with double quotes at registration, it might retain the old value or introduce quoting risks.

### Exercise E — Can `SIGKILL` Be Trapped?

Someone adds `trap 'cleanup' KILL` wanting the script to always delete temp files upon a hard kill.

**Answer:** **Impossible.** POSIX does not allow catching, ignoring, or registering an effective handler for `SIGKILL` and `SIGSTOP`. Out-of-process recovery mechanisms are needed, such as managing temp directory TTLs and cleaning up leftover resources on subsequent runs according to verified ownership.

### Exercise F — Why Not Use Temp Names Based on `$$`?

```sh
# Pattern to avoid:
# temp_file="/tmp/result.$$"
```

**Answer:** PID is not a secret random name source; names are predictable, collide, or already exist. In shared directories, opening that name can be exploited via symlink attacks. Use temp file/directory creation mechanisms **with real creation and collision resistance** like `mktemp` supported on the target environment, with proper permissions and a handler deleting only created resources.

### Exercise G — Exit Code Policy After Cleanup Failure

The main task returns **0**, yet a mandatory temp file requiring reclamation cannot be deleted. If the contract defines cleanup failure as an error, should the final code be 0?

**Answer:** **No.** The script needs a distinct cleanup error code, e.g., **4**, and should log diagnostics. If the main task already returned 7, the project may choose to prioritize code 7 while still logging the cleanup failure. The precedence policy must be documented up front.

### Exercise H — When the Shell Receives TERM, Do Children Automatically Stop Too?

A script spawns a child process with `&` and then receives SIGTERM **targeted solely at the parent script's PID**.

**Answer:** **You cannot assert the child also received TERM.** A signal targeting one PID is not automatically delivered to all children/grandchildren. The parent handler must manage children using PIDs/deadlines/appropriate managers, and may need to `wait`. PGID-wide signaling has broad scope and must not be used without verifying membership/group ownership by the task.

### Exercise I — Does `ERR` Run in Every `if` Statement?

In Bash:

```bash
trap 'printf "ERR\n" >&2' ERR

if false; then
    printf 'Never\n'
else
    printf 'Handled in if\n'
fi
```

**Answer:** Do not expect the ERR trap for `false` failing in an `if` condition position. Bash has syntactic-context exceptions for `ERR`/`set -e`. For errors needing explicit handling, `if command; then ... else status=$?; ... fi` is clearer.

### Exercise J — Subshell Cleanup

```sh
trap 'printf "Parent exit\n"' 0
(
    trap 'printf "Subshell exit\n"' 0
    printf 'Inner work\n'
)
printf 'Outer work\n'
```

**Answer:** The subshell has its own `0` handler so it prints `Subshell exit` upon termination; the parent shell keeps running and prints `Outer work`, then `Parent exit` when the parent shell terminates. Do not conflate the lifecycles of the two shells. File effects from the subshell can still persist after it ends.

### Exercise K — PowerShell `finally` and Non-Terminating Errors

A PowerShell cmdlet emits a non-terminating error without `-ErrorAction Stop` and without `throw`. Is `catch` guaranteed to run?

**Answer:** No. `catch` normally requires a **terminating error**. Use `-ErrorAction Stop` on appropriate cmdlets when converting errors into terminating errors, and put cleanup inside `finally`. Even then, do not promise `finally` runs when the host is forcefully terminated immediately.

### Exercise L — Identifying the Right Resource Owner

Library A creates `temp-A`, Library B creates `temp-B`, and the entrypoint loads both via dot/source. Each library installs `trap cleanup 0` on its own. Are both files guaranteed to be cleaned up?

**Answer:** No. Later trap registrations can **overwrite** earlier traps in the same shell. Better: each library provides an explicit cleanup function while the **entrypoint** registers one exit handler and calls authorized cleanups, or tasks are isolated in separate subshells with clear lifecycles and responsibilities.

### Exercise M — Producer Failed Yet Staging File Has Data

A producer writes partial data and returns code 7. A subsequent consumer checks only that the file is non-empty and returns code 0. Should cleanup publish the staging file as the official output?

**Answer:** No. Check **the producer's error code and all mandatory stages**, verifying format and completeness before publishing. Having partial data does not prove success. Cleanup should delete or preserve staging per diagnostic policy, never publish silently.

### Exercise N — SIGTERM and Code `143`

A script receives TERM and its handler runs `exit 143`. Can you assert the kernel terminated the script via SIGTERM?

**Answer:** No. The handler called normal `exit` with **code 143**. That is a common Linux convention for representing TERM, yet at the API level it differs from a process actually killed by a signal from the kernel. When a supervisor requires distinguishing the two termination kinds, establish the corresponding contract and tests.

## 19. End-of-Lesson Checklist: Cleanup at the Right Point, Right Status, Right Scope

- **Ownership:** Does the script/function genuinely create and own the resources it plans to clean up?
- **Registration point:** Is the handler installed early enough, yet after initial state variables are clearly initialized?
- **Event types:** Is cleanup needed on normal exit, errors, INT, TERM, or HUP? Which signals cannot be caught?
- **Single exit point:** Is there one central handler instead of multiple libraries overwriting `trap 0`?
- **Quoting:** Is the trap action a fixed code string, without interpolating untrusted data for the shell to re-parse?
- **Exit code:** Was status captured before logging, cleaning up, or calling other programs?
- **Error priority:** Is it clearly defined when cleanup errors override code 0 and when main errors take precedence?
- **Temporary resources:** Are names created safely via appropriate utilities/OS mechanisms with controlled permissions, avoiding predictable paths?
- **Scoped deletion:** Is `rm -rf` on unvalidated variables avoided, cleaning only known files/resources?
- **Idempotence:** Does cleanup tolerate being re-run or missing uncreated resources?
- **Child processes:** Were PIDs saved, `wait` used, PID/PGID differences understood, and blind mass signaling avoided?
- **Subshell/pipeline:** Is the handler in the exact process owning the resource, and is producer status observed?
- **POSIX/Bash:** Are trap 0/EXIT distinguished from Bash-specific features like ERR/DEBUG/RETURN and `set -e` exceptions?
- **PowerShell:** Is lifecycle-scoped `try/finally` used, handling terminating/non-terminating errors and caller exit codes?
- **Real-world limits:** Is there a plan for SIGKILL, power loss, hung children, supervisor timeouts, and leftover temp files?
- **Testing:** Were stdout/stderr, final code, temp files, child PIDs, and failure/signal states all observed in the target environment?

**Conclusion:** `trap` is a tool enabling the shell to execute code on specific events, yet **it is not an absolute cleanup guarantee**. A reliable design needs clear resource ownership, an early handler that does not delete mistakenly, error paths preserving exit codes, repeatable cleanup, and proper child-process management. In POSIX sh/Bash, a single `trap 0` point usually reclaims resources alongside explicit `INT`/`TERM` policies; in PowerShell, `try/finally` handles execution-scoped cleanup. Separating **resources, signals, data, and status** makes scripts safer, easier to diagnose, and ready for controlled automation.
