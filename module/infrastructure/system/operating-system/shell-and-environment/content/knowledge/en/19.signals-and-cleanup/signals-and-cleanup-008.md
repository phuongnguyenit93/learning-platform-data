# Signals When Pipelines or Terminals Terminate

## 1. Why Are Interrupted Pipelines and Terminal Closures Different from Normal Termination?

Imagine running a tool that continuously generates data and taking only the first line:

```sh
yes | head -n 1
```

On common Unix environments with `yes` and `head`, the reader `head` consumes one line and **closes the read end of the pipe**. The writer `yes` continuing to write can receive **SIGPIPE**. This is not equivalent to a user pressing Ctrl+C or closing a terminal window: those events can involve **SIGINT**, **SIGHUP**, and closing terminal file descriptors.

An automation script that fails to distinguish these cases can:

- Report failure even though the reader intentionally stopped after getting enough data.
- Report success because a pipeline takes the last command's status and masks an error in the first command.
- Fail to clean up temp files, collect child statuses, or leave background processes behind.
- Assume `nohup` lets an application survive every way a terminal can close.
- Send signals to the wrong PID/process group when handling an already-exited job.

This lesson belongs to the **Signals and Cleanup** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects knowledge of shells, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, process control, and distinguishing Bash from PowerShell for **safe, testable** automation.

**After this lesson, you will:**

1. Understand pipe lifecycles, `SIGPIPE`, and `EPIPE` errors when the read end closes.
2. Distinguish `Ctrl+C`, `Ctrl+Z`, terminal closure, `exit`, and I/O errors.
3. Identify which processes/process groups can receive `SIGINT`, `SIGTSTP`, `SIGHUP`, or `SIGTERM`.
4. Read pipeline exit statuses, `pipefail`, and `PIPESTATUS` without confusing legitimate early-stop codes with data corruption.
5. Write `trap` handlers to clean up temp files and children within practical limits without assuming cleanup always runs.
6. Design controlled experiments on POSIX sh/Bash and recognize mechanism differences on PowerShell/Windows CMD.

## 2. Three Channels and Three Termination Types to Distinguish

A command-line program on POSIX typically reads stdin (fd 0), writes stdout (fd 1), and logs diagnostics to stderr (fd 2). A pipeline only connects **stdout of one element into stdin of the next**, unless additional redirections are added.

```mermaid
flowchart LR
    A["Producer: writes bytes to fd 1"] -->|"Kernel pipe"| B["Consumer: reads from fd 0"]
    A -->|"fd 2"| LA["Producer error log"]
    B -->|"fd 2"| LB["Consumer error log"]
    B -->|"fd 1"| C["Final result / next stage"]
    B -. "read enough, exits, or closes fd 0" .-> X["No remaining reader"]
    X -. "producer keeps writing" .-> P["SIGPIPE or EPIPE"]
```

**Three easily confused scenarios:**

| Scenario | What Happens? | What to Check |
|---|---|---|
| **Consumer closes pipe early** | Producer writes to a pipe with no remaining reader: by default receives SIGPIPE, or hits EPIPE error if SIGPIPE is ignored/blocked per config | Data contract: did consumer intentionally take enough, or was data lost unexpectedly? |
| **User interrupts foreground task** | Terminal usually sends SIGINT to the foreground process group on Ctrl+C | Does the script handle interrupts, clean up, and return the right code? |
| **Terminal disconnects/closes** | Terminal/session and shell may emit SIGHUP; terminal-attached stdin/stdout/stderr may stop working | Must the app survive logout? Have streams been redirected away from the terminal and a manager used? |

A fourth case is the **program exiting on its own** (code 0/nonzero), without any signal. A shell can finish a pipeline without anyone pressing a key or closing the terminal. When analyzing an incident, ask **which event happened first** instead of concluding every interrupted command was "killed."

## 3. `SIGPIPE`: When the Pipe's Reader Disappears

A pipe is a kernel-managed byte channel with a **read** end and a **write** end. When no open read file descriptor references the pipe anymore, the next write to the write end hits a **broken pipe**:

- Under typical POSIX behavior, the kernel generates **SIGPIPE** for the writing process.
- **By default**, SIGPIPE terminates the process.
- If SIGPIPE is **ignored** or **blocked** per the process's handling, the write call can fail with `EPIPE` for the application to handle itself.
- If another open read descriptor still exists somewhere, the producer may **not yet** receive SIGPIPE and either keep writing or **block** waiting for buffer space.

The "no remaining reader" condition applies to **all open read descriptors**, not solely whether one program named `head` exited. Child processes and misconfigured redirections inheriting descriptors can accidentally keep a pipe alive longer than expected.

### 3.1. Classic Example: `yes | head`

```sh
yes | head -n 1
```

`yes` continuously emits lines of `y`, while `head` takes only one line. `head` exits normally after meeting its goal, closing the read end; the producer, if it continues writing, has no remaining consumer. On Linux/Unix, `yes` usually gets SIGPIPE and terminates—**which does not mean `head` processed data wrongly**.

Not every pipeline with `head -n 1` guarantees upstream hits SIGPIPE. If the producer emits a few bytes and **finishes before the reader closes**, the producer can return 0. Execution speed, pipe buffer size, and scheduling determine whether an extra write occurs.

### 3.2. When the Consumer Stops Because It Has Enough Results

Tools can intentionally stop reading early:

```sh
# Need only the first element of the stream.
some_generator | head -n 1

# grep -q finds one match and can stop reading.
some_generator | grep -q 'READY'
```

`some_generator` is an illustrative placeholder. In the second case, `grep -q` can return 0 upon finding a match while the producer hits SIGPIPE. If the producer's output must be **fully read and verified**, early stop is inappropriate. If the task only needs **one matching result**, that can be a completely valid termination.

**Conclusion:** SIGPIPE reflects that the channel has no remaining reader; it does not itself determine business-data correctness. The program/caller must define whether "reader stops after getting enough" is acceptable.

## 4. `EPIPE` Is Not a Signal Name

These are two related yet **distinct categories**:

| Concept | Nature | How Applications Observe It |
|---|---|---|
| `SIGPIPE` | OS signal when writing to a pipe/socket that lost its reader under applicable conditions | Process may be terminated or handle the signal |
| `EPIPE` | Error code of a write operation | Write function returns an error when SIGPIPE does not terminate the process by default |

On some runtimes, an application blocks/ignores SIGPIPE and displays a **Broken pipe** error instead of terminating silently. For example, Python programs commonly encounter `BrokenPipeError`, while the shell builtin `printf` may report a write error in the shell's own way. Behavior and exit codes depend on the runtime, environment, and signal configuration.

**Never assume every "Broken pipe" error comes from a consumer intentionally stopping early.** It can also happen when a consumer hits an error and exits abnormally. Read stderr, consumer status, and pipeline intent.

### 4.1. Pipelines Do Not Guarantee the Producer Finishes Before the Consumer

Pipeline elements typically run **concurrently**, not sequentially. Therefore:

```sh
producer | consumer
```

does not mean "producer emits all data first, then consumer receives it." If the consumer errors, exits early, or stops reading, the producer may still be writing and hit SIGPIPE. Tools with buffered stdout may also only surface the error upon **flushing/closing the stream**, not necessarily at the first logical statement.

## 5. Pipeline Exit Status: Upstream Errors Can Be Masked

In POSIX sh and Bash under default configuration, a **pipeline's exit code** is normally the code of its **last element**. An example independent of SIGPIPE timing:

```sh
false | true
printf 'Default pipeline code: %s\n' "$?"

true | false
printf 'Code when last command fails: %s\n' "$?"
```

Results are normally `0` and `1` respectively. The first `0` does **not** prove `false` succeeded; it only says `true` (the final consumer) returned 0.

### 5.1. Bash `pipefail`

In Bash, `set -o pipefail` sets the overall pipeline code to the **nonzero code of the rightmost failing element**, or 0 if all succeeded:

```bash
(
    set -o pipefail
    false | true
    printf 'Pipeline code with pipefail: %s\n' "$?"
)
```

Result is normally 1. Parentheses spawn a subshell so outer Bash settings stay unchanged. `pipefail` is not guaranteed in pure POSIX sh; scripts using `#!/bin/sh` must check the environment or design per-step status checks.

### 5.2. SIGPIPE and pipefail Can Turn "Success" into Nonzero

Illustrative example on systems with GNU `yes` and `head`:

```bash
(
    set -o pipefail
    yes | head -n 1
    rc=$?
    printf 'Pipeline code: %s\n' "$rc"
)
```

`head` can return 0 after taking one line, yet `yes` can receive SIGPIPE and the overall pipeline code with `pipefail` becomes **nonzero**. On Bash/Linux, code `141` is commonly seen for programs killed by `SIGPIPE` (128 + signal 13 convention), yet **do not treat 141 as a portable constant** across every shell/OS; a producer returning 141 on its own can also collide with it.

If checking purely Boolean `if yes | head -n 1; then ...`, with `pipefail` enabled it can jump into the error branch even though the "get one line" requirement was met. Classify the context properly rather than simply ignoring every 141 code.

### 5.3. Inspecting Each Element's Code with Bash `PIPESTATUS`

```bash
yes | head -n 1
codes=( "${PIPESTATUS[@]}" )
printf 'Producer=%s; consumer=%s\n' "${codes[0]}" "${codes[1]}"
```

In common Linux environments, the producer may return 141 and the consumer 0. This lets you see whether the failure came from the writer or the reader, yet **you must copy the array right after the pipeline**. Inserting a `printf`, `echo`, or test command can overwrite `PIPESTATUS`.

| Element Statuses | Default | Bash with pipefail | Interpretation |
|---|---:|---:|---|
| Producer 0; consumer 0 | 0 | 0 | Both elements reported success |
| Producer 1; consumer 0 | 0 | 1 | Final consumer masks producer failure in default mode |
| Producer hit SIGPIPE, consumer 0 | 0 | Nonzero per producer | Can be valid if consumer intentionally stopped early |
| Producer 0; consumer 2 | 2 | 2 | Consumer had an error |
| Producer 1; consumer 2 | 2 | 2 | Both failed; overall code shows only one code |

**An overall code does not replace per-step status logging.** When you need to separate "got enough" from "mid-pipeline error," inspect per-element codes, stderr, output record counts, and postconditions.

### 5.4. Why Avoid `|| true` to Mask All Errors?

```bash
# Dangerous pattern if the pipeline must process full data:
some_producer | some_consumer || true
```

It makes the pipeline look successful even when the consumer hits I/O errors, the parser breaks, or the producer cannot read input. If a nonzero code is **genuinely acceptable**, check that exact code per the program's definition while verifying expected data/progress, rather than turning every failure into 0.

## 6. Ways a Pipeline Closes Early Other Than SIGPIPE

SIGPIPE ties to a **pipe writer having no remaining reader**. Besides that, a pipeline can end due to:

1. **Normal EOF:** producer closes write end, consumer finishes reading and receives EOF. No SIGPIPE occurs just because the writer finished.
2. **Consumer exits early:** consumer closes read fd while producer keeps writing, leading to potential SIGPIPE/EPIPE in producer.
3. **Consumer fails:** parser error, read permission, disk full when writing file, network error, etc., make consumer exit; producer may later hit SIGPIPE, yet the **root cause** is the consumer.
4. **Producer fails:** consumer can receive early EOF, finish per its own logic, and still return 0, masking the producer's error code.
5. **Signal interrupting the whole foreground process group:** both producer and consumer can receive SIGINT, not just one side closing the pipe.
6. **Redirection truncating a file before the command runs:** `producer > same_file` can wipe file contents before producer starts, unrelated to SIGPIPE.

### 6.1. A Reader Holding a Descriptor Open Can Make the Writer Wait Forever

If an auxiliary process or the shell holds a duplicate copy of the read fd, the producer may not see EOF/broken pipe when you expect. The kernel pipe does not check "did the main process finish" by command name; it checks **which descriptors remain open**. Forgetting to close a descriptor can hang a pipeline instead of triggering SIGPIPE right away.

Hence, when designing multiple processes and extra fds, define clearly **who owns read/write ends and when they close**. Start with simple pipes; only create extra descriptors when there is an explicit contract.

### 6.2. `head` Does Not Automatically Mean an Upstream Error

If a producer emits ten lines and a consumer runs `head -n 100`, the consumer normally waits until EOF and the producer finishes cleanly. If the consumer only wants the first line of a huge stream, the producer may receive SIGPIPE because the reader exited early. Actual line counts, speeds, and buffering all influence what happens.

**Do not test by looking at one fixed exit code and generalizing to all systems.** Test in the target environment and verify real business postconditions.

## 7. Foreground Terminal, Process Groups, and Control Keys

A terminal has a **foreground process group**. When job control is active, an interactive shell organizes foreground/background jobs into process groups so the terminal can deliver signals by **group**, rather than simply to the "window PID."

```mermaid
flowchart TD
    T["Controlling terminal"] -->|"Ctrl+C: SIGINT"| G["Foreground process group"]
    T -->|"Ctrl+Z: SIGTSTP"| G
    G --> A["Command A in pipeline"]
    G --> B["Command B in pipeline"]
    S["Interactive shell"] -->|"fg / bg / jobs"| G
    S --> H["Background job / other process group"]
```

In an interactive Bash shell with job control:

| Action | Common Event | Outcome |
|---|---|---|
| Press **Ctrl+C** | Terminal sends `SIGINT` to foreground process group | Usually interrupts foreground command unless process catches/ignores signal |
| Press **Ctrl+Z** | Terminal sends `SIGTSTP` to foreground process group | Usually pauses job, **does not** terminate |
| Run `fg %1` | Shell brings job to foreground and resumes if stopped | Job can receive terminal input |
| Run `bg %1` | Shell resumes stopped job in background | Job is not allowed by default to read terminal |
| Close terminal | Hangup/session/shell may emit `SIGHUP`; I/O descriptors affected | Depends on session, shell, terminal, and redirection |

**Important:** Ctrl+C is not equivalent to `kill -INT "$pid"` for a single process. The terminal normally sends to the **entire foreground process group**, which can include multiple pipeline stages. Signaling an arbitrary PID is a different action.

### 7.1. `Ctrl+Z` Pauses a Job Without Running Exit Cleanup

In a Bash terminal, try:

```bash
sleep 60
```

While `sleep` runs in the foreground, press **Ctrl+Z**, then:

```bash
jobs -l
bg %1
jobs
fg %1
```

`jobs` can display `Stopped` when paused, then `Running` after `bg`. Press **Ctrl+C** after `fg` to interrupt the exercise. `%1` is valid only if it really is job 1 in that shell — check `jobs` first.

A job hit by **SIGTSTP** normally has not run `trap EXIT` because it **has not exited**. Temp files, locks, descriptors, and processes can still be held while stopped. If a script needs handling when paused, understand job-control signals separately and avoid cleaning up resources prematurely when a task is merely suspended.

### 7.2. Background Jobs Reading the Terminal Can Be Stopped

On systems with job control, a background process group attempting to read from the controlling terminal can receive **SIGTTIN** and be stopped; for writes, **SIGTTOU** can occur when the terminal enables appropriate flags like `TOSTOP` or certain terminal-control calls are made. This differs from `SIGPIPE` and does not happen by default on every write to a terminal from the background.

**Good design:** background jobs should not depend on prompts/keystrokes. Redirect stdin from a controlled source or `/dev/null`, stdout and stderr to desired logs/pipes, and ensure the job does not wait on unanswered interactive input.

## 8. Closing a Terminal and `SIGHUP`: What Is Actually Guaranteed?

`SIGHUP` originates from **terminal hangup**. When a controlling terminal disconnects, signal delivery across the session/foreground process group and shell also depends on the OS, terminal emulator, SSH, login shell, and job-control settings.

A typical sequence might be:

1. The terminal or SSH connection closes, causing the system to signal hangup.
2. The session leader/foreground group or associated shell receives **SIGHUP** per OS rules.
3. An interactive shell receiving SIGHUP and preparing to exit may send **SIGHUP to jobs it manages**, sometimes sending **SIGCONT** to stopped jobs so they can receive SIGHUP.
4. Processes still holding terminal-attached stdin/stdout/stderr may encounter EOF, `EIO`, or other read/write errors once the terminal disappears, even if they ignore SIGHUP.

This is a **common model**, not an invariant sequence identical across every system. For example, a Bash login shell has the `huponexit` option affecting whether SIGHUP is sent when an interactive login shell exits on its own; exiting with `exit` inside a terminal does not necessarily behave identically to **dropping the connection**.

### 8.1. Shell `exit` Is Not Always Like Closing a Terminal Window

```bash
sleep 120 &
jobs
exit
```

This is a scenario description only, **not an exercise to run in a session holding real work**, since `exit` closes the current shell. Whether background processes stay alive or stop depends on the shell, `huponexit` config, terminal/session signals, and how the process uses descriptors.

Do not state rules like "every command run with `&` survives closing the terminal" or "every job definitely receives SIGHUP when the shell exits." Both are false as universal guarantees.

### 8.2. SIGHUP Does Not Automatically Perform "Reconnect"

Some daemons deliberately use `SIGHUP` to **reload configuration**. That is an application convention and does not turn SIGHUP into a generic POSIX "reload" signal. Applications may catch/ignore SIGHUP or let default behavior terminate them.

For production tasks needing to survive logout, prefer a **service manager**, **scheduler**, **terminal multiplexer** (such as `tmux`/`screen` when appropriate), or job orchestrator with state persistence. `nohup` plus a PID file alone does not provide restarts, health checks, or full log management.

## 9. `nohup`, `disown`, `setsid`: Different Purposes

These mechanisms are often mentioned together yet **are not equivalent**:

| Mechanism | Primary Change | What It Does **Not** Automatically Guarantee |
|---|---|---|
| `nohup command` | Configures program to ignore SIGHUP; may adjust certain terminal-attached streams | No auto-restart, does not fix all terminal read/write errors, does not store historical exit status |
| Bash `disown` | Removes or marks a job in the shell's job table | Does not redirect stdin/stdout/stderr away from terminal; does not create a daemon |
| `setsid` | Creates a new session via supporting utility/API | Does not auto-redirect all descriptors, does not manage lifecycle or reboots |
| `tmux` / `screen` | Keeps a terminal environment you can reattach to | Does not replace health checks or a service manager |
| `systemd` / task manager | Manages services/tasks per platform policy | Requires proper permissions, environment, and cleanup configuration |

Test example on Unix with `nohup`:

```sh
nohup sleep 10 > './demo-sleep.log' 2>&1 < /dev/null &
pid=$!
printf 'Demo PID: %s\n' "$pid"
```

The command launches in the background with stdin from `/dev/null` and stdout/stderr going to a controlled log. **Run only in a test directory**, never using a log path that could overwrite real data. `nohup` ignores SIGHUP yet does not survive SIGTERM/SIGKILL, power loss, or application bugs.

### 9.1. Do Not `disown` If You Still Need `wait` for the Exit Code

In interactive Bash, `disown %1` can remove the job from the shell's normal job-management table; do not expect `jobs`/`wait` afterward to behave as before. If you need the final result, keep the job under the shell and call `wait` at the right time, or use a job manager with status history.

`disown -h` has a different meaning (marking the job so the shell does not send HUP per shell rules), yet still does not fix terminal I/O errors or PID reuse issues.

## 10. Related Signals and Default Behaviors

In POSIX, each signal has a name and platform-specific number. Use **signal names** in scripts instead of hardcoding numbers if portability matters.

| Signal | Common Situation | Common Default Behavior |
|---|---|---|
| `SIGPIPE` | Writing to a pipe with no remaining reader | Terminates process |
| `SIGINT` | Foreground terminal Ctrl+C | Terminates process |
| `SIGTSTP` | Foreground terminal Ctrl+Z | Pauses temporarily |
| `SIGCONT` | Resuming a stopped process | Resumes execution |
| `SIGTTIN` | Background process group reads controlling terminal | Pauses temporarily per conditions |
| `SIGTTOU` | Background process group writes/controls terminal under some conditions | Pauses temporarily |
| `SIGHUP` | Terminal hangup or sent by app/manager | Terminates process |
| `SIGTERM` | Request orderly termination | Terminates process |
| `SIGKILL` | Force termination | Terminates; cannot be caught/blocked |
| `SIGSTOP` | Force pause | Pauses; cannot be caught/blocked |
| `SIGCHLD` | Child had key state transition (exit/stop/continue per OS) | Notifies parent process; special handling |

You do not need to memorize every signal number. `kill -l` prints the list on supporting shells/tools, though format and numbering differ across environments. On Linux, you commonly see SIGPIPE=13, SIGINT=2, SIGTERM=15, SIGHUP=1; **never treat these numbers as immutable standards across all Unix systems**.

### 10.1. Distinguish Sending One Signal from "Kill Everything"

```sh
# Send TERM only to a verified PID belonging to your own job.
kill -TERM "$owned_pid"
```

`owned_pid` is an illustrative variable name, not a PID scraped from a random file. The shell's `kill` builtin defaults to SIGTERM; the name "kill" does not mean strictly forced behavior. `SIGTERM` can be handled by the app to close resources, whereas `SIGKILL` gives the process no chance to run handlers.

With a **pipeline** or **process tree**, sending TERM only to the wrapper's PID **does not guarantee** all children/grandchildren exit. To manage a group, use a process group/session/cgroup or service manager with controlled scope—never grab an arbitrary PID and use group-wide syntax.

## 11. POSIX/Bash `trap`: A Cleanup Anchor, Not Magic

In shells, `trap` registers an action when the shell receives a supported signal or when a pseudo-signal event like `EXIT` occurs in that shell.

```sh
cleanup() {
    printf 'Cleaning up before exit\n' >&2
}

trap 'cleanup' EXIT
```

This pattern normally calls `cleanup` when the **script-running shell exits** normally or via `exit`, and along many handled paths. Yet placing `trap EXIT` alone **does not guarantee** cleanup runs if the process gets SIGKILL, loses power, or terminates abruptly at the kernel/OS level. How shells react to SIGTERM/SIGINT also differs without explicit signal handlers.

### 11.1. Pitfall: Trapping Only EXIT May Not Be Enough for SIGTERM

A Bash pattern with explicit interruption intent:

```bash
#!/usr/bin/env bash

cleanup() {
    printf 'INFO: cleanup\n' >&2
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Main work goes here.
```

When SIGINT or SIGTERM is actually handled by Bash via traps, `exit` triggers execution of the `EXIT` trap. Codes 130 and 143 are common Bash/Linux conventions following `128 + signal number`, **not a portable promise across all shells**. Terminal `INT` also depends on foreground/background placement, job control, and whether the shell is waiting on an external command.

**Do not attach traps for `SIGKILL`/`SIGSTOP`:** neither signal can be caught or ignored by a process. A signal trap can also be **deferred** until Bash finishes/waits out a running command or reaches a safe point in the shell to handle it.

### 11.2. Preserving the Original Exit Status During Cleanup

If cleanup runs commands like `printf`, `rm`, or `wait`, `$?` afterward can belong to the cleanup command rather than the initial failure. Put `local rc=$?` **first** in the handler function:

```bash
cleanup() {
    local rc=$?
    printf 'Cleaning up (initial code: %s)\n' "$rc" >&2
    return "$rc"
}
trap cleanup EXIT
```

In Bash, `local rc=$?` is a declaration with its own exit status, yet **expands `$?` before the `local` builtin runs** in this form; to reduce confusion in complex handlers, people sometimes write:

```bash
cleanup() {
    local rc
    rc=$?
    # Note: 'local rc' just before already changed $?, so this pattern is WRONG
    # for keeping the initial code! Use the correct pattern above or next.
}
```

The second snippet intentionally shows a **pitfall**, not a pattern to adopt. If you want to preserve the code across any builtin, assign to a temporary variable first before calling `local`, or write `local rc=$?` directly in the first statement. Always verify captured codes with failure-branch tests.

### 11.3. Handlers May Run in a Different Context Than Expected

A trap registered in the parent shell **does not automatically become a handler for every process launched by that shell**. Bash/POSIX have specific rules on traps inherited or reset in subshells, command substitutions, and pipeline stages. If an external producer hits SIGPIPE, the calling shell's `EXIT` trap **will not necessarily run for that producer**, especially while the calling shell keeps running.

When using `trap` in a **sourced library**, overwriting the caller's trap can break the caller's registered cleanup. Let the **entrypoint script** own lifecycle handlers, or provide an explicit cleanup-registration API across components. Avoid letting a library call `trap EXIT` and silently overwrite the active handler.

## 12. Bash Pattern: Cleaning Up Temp Files and Children on Completion or Interrupt

The next example runs in **Bash on Unix with compatible `mktemp` and `rm` utilities**. Its goal is managing resources **created by the script itself**, without operating on unknown PIDs. It creates a randomly named temp directory, spawns a `sleep` child, waits for the child, and publishes the result. On `SIGINT` or `SIGTERM`, it asks the child to stop and cleans up the temp area:

```bash
#!/usr/bin/env bash
set -uo pipefail

work_dir=$(mktemp -d) || {
    printf 'Failed to create temporary directory\n' >&2
    exit 1
}
child_pid=

cleanup() {
    local rc=$?

    # Prevent EXIT trap from re-invoking itself on exit at end of cleanup.
    trap - EXIT
    trap - INT TERM

    if [[ -n "$child_pid" ]]; then
        # Only the PID of the child just launched by this script.
        kill -TERM "$child_pid" 2>/dev/null || :
        wait "$child_pid" 2>/dev/null || :
    fi

    # Delete only the directory created by mktemp -d.
    if [[ -n "$work_dir" && -d "$work_dir" ]]; then
        rm -rf -- "$work_dir" ||
            printf 'WARNING: failed to clean up temporary directory\n' >&2
    fi
    exit "$rc"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

(
    sleep 2
    printf '%s\n' 'COMPLETED' > "$work_dir/result.txt"
) &
child_pid=$!

if wait "$child_pid"; then
    child_pid=
else
    rc=$?
    child_pid=
    printf 'Child failed with code %s\n' "$rc" >&2
    exit "$rc"
fi

if [[ ! -s "$work_dir/result.txt" ]]; then
    printf 'No valid result found\n' >&2
    exit 5
fi

cat -- "$work_dir/result.txt"
# EXIT trap runs automatically when the script finishes.
```

**Design significance:**

- `work_dir` is set solely from `mktemp -d`, never taking deletion paths from arbitrary input. Never change this to `rm -rf "$user_input"`.
- `child_pid=$!` saves the PID **right after** launching the child, avoiding mixing up another background job.
- `if wait "$child_pid"` reports how the child finished and preserves handling of nonzero codes; no `kill` is needed once `wait` has completed and `child_pid` was cleared.
- `cleanup` is designed to run from the EXIT trap. `local rc=$?` is the **first statement**, keeping the script's decided code before cleanup commands alter `$?`.
- `trap - EXIT` prevents re-registering/re-invoking the EXIT trap when the handler finishes with `exit "$rc"`.
- `kill` and `wait` inside cleanup use `|| :` because the child having already exited is acceptable here; the handler still cleans the directory and preserves the original code.
- `set -uo pipefail` intentionally omits `errexit`: error branches are checked explicitly. If using `set -e`, you must still account for its exceptions in `if`/`&&`/`||` and functions.

### 12.1. Limitations of This Pattern

This is an educational model, not a complete daemon supervisor:

1. There is a tiny window between `mktemp -d` finishing and registering the trap where an unexpected signal can leave the temp directory uncleaned.
2. If the script receives **SIGKILL**, loses power, or terminates without running handlers, resources can remain.
3. The child might spawn grandchildren; sending TERM to one PID **does not guarantee** the whole process tree stops.
4. Deleting paths in directories writable by others can face races/symlinks; proper temp areas, permissions, and file mechanisms are required.
5. When producer/consumer live in separate processes in a pipeline, the entrypoint's EXIT trap **does not replace** handlers and error handling inside each program.
6. The example publishes only one line after the child succeeds, without designing large streams/transactions/backups.

When work needs clean multi-process shutdown, survival across logouts, or restarts on death, prefer a **service manager** or orchestrator with tested shutdown and process-scope policies.

## 13. Designing SIGPIPE Error Handling per Pipeline Contract

The goal is not making every SIGPIPE vanish, but deciding **what counts as a valid end** of the stream.

### 13.1. When You Only Need a Few Records

If you only need the **first line of a file**, the simple way is usually avoiding an unnecessary pipeline:

```sh
head -n 1 './input.txt'
```

That eliminates any external producer trying to emit endlessly. Still, `head` must open the file and can error. If input comes from a **mandatory stream**, you cannot always switch to direct file reading.

When the API allows the consumer to take only a prefix, accepting early upstream termination is an intentional decision. Reflect that in documentation and tests instead of using `|| true` to swallow every code from every source.

### 13.2. When You Must Read Everything and Verify the Source

Suppose a producer computes results and feeds them through a filter:

```bash
# Illustrative example: if the source fails, do not inspect only the filter's status.
producer | filter
codes=( "${PIPESTATUS[@]}" )

if (( codes[0] != 0 || codes[1] != 0 )); then
    printf 'Pipeline failed: producer=%s filter=%s\n' \
        "${codes[0]}" "${codes[1]}" >&2
    exit 1
fi
```

`producer` and `filter` are placeholders for real tools. This is Bash-specific and **intentionally checks each code**; supplement with post-checks on record counts, checksums, or format if the pipeline must retain all data.

If `filter` is meant to stop early, this policy may be too strict. Conversely, if `filter` errored and closed stdin, the upstream SIGPIPE may be a **consequence** of the filter error; during diagnosis, inspect the filter's failure state before blaming only the producer.

### 13.3. Do Not Catch SIGPIPE Just to "Clean Up" Messages

Usually you should let command-line producers follow standard behavior when the reader closes, rather than installing complex signal handlers. An application may choose to ignore SIGPIPE and handle EPIPE to finish resource cleanup, yet that must be implemented **in the writing process itself**, not merely by adding `trap PIPE` in the parent shell hoping external commands will use that trap.

In Bash, builtins writing to a broken pipe can report `write error: Broken pipe` in their own way; external commands under default SIGPIPE usually exit without a traceback. There is no single "silence all Broken pipe messages" rule fitting all runtimes. When fixing programs, prioritize clean stdout/stderr design, proper close/flush, and semantically accurate error codes.

## 14. `SIGCHLD` and Collecting Child Status

When a child exits (and on other state transitions), the kernel provides information via **SIGCHLD** and process status tables. Shells typically manage this to support `jobs` and `wait`.

```sh
( sleep 1; exit 3 ) &
pid=$!
wait "$pid"
rc=$?
printf 'Child %s finished, code %s\n' "$pid" "$rc"
```

Code `3` from `wait` carries clearer meaning than a `kill -0` check. A child that exited before its parent collected status may appear briefly as a **zombie**; zombies no longer execute application code. It does not resume "working" just because the PID stays observable briefly.

**You do not need to attach `trap CHLD` to every Bash script.** Bash already tracks children; homemade CHLD traps can fire multiple times, be delayed, or interact with `wait`, creating extra races and lost statuses. With a few children, saving `$!` and `wait`ing by ID is straightforward. For large systems, use an asynchronous orchestrator with a reliable result API.

## 15. PowerShell: Stopping a Pipeline Is Not Equivalent to POSIX SIGPIPE

PowerShell has pipelines passing **objects** between cmdlets/functions, unlike POSIX shell byte stdout pipelines. Native executables invoked in PowerShell still have OS-level stdin/stdout/stderr, yet cmdlet-to-cmdlet pipelines cannot be interpreted simply as "Unix process writing to a pipe."

```powershell
1..100 | ForEach-Object { $_ } | Select-Object -First 1
```

`Select-Object -First 1` can tell upstream pipeline elements to stop producing objects per PowerShell mechanics, which is **not** equivalent to a Unix process receiving SIGPIPE. On Windows, a native process writing to a pipe whose reader closed can encounter a **broken pipe** per Win32/.NET APIs, not a POSIX SIGPIPE signal.

### 15.1. `Ctrl+C` in PowerShell

PowerShell running in a Windows console/terminal usually handles Ctrl+C as a request to **stop the current pipeline/command**, potentially via console control events like `CTRL_C_EVENT` and host cancellation mechanics. Do not assume behavior always matches SIGINT sent to a foreground process group on Unix.

```powershell
Start-Sleep -Seconds 30
```

In an interactive PowerShell terminal, you can press Ctrl+C to interrupt this test. Do not treat interactive interruption as an **exception always caught by try/catch**, or assume `finally` definitely runs if the host process is closed forcefully. Behavior depends on the command, PowerShell version, host, and how the process ends.

### 15.2. `try/finally` Cleaning Up Script-Created Resources

Example on Windows PowerShell 5.1 or PowerShell 7 (Windows):

```powershell
$tempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("ps-cleanup-demo-" + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $tempDir -ErrorAction Stop

try {
    $resultFile = Join-Path $tempDir 'result.txt'
    Set-Content -LiteralPath $resultFile -Value 'OK' -ErrorAction Stop

    $value = Get-Content -LiteralPath $resultFile -ErrorAction Stop
    if ($value -ne 'OK') {
        throw 'Postcondition not met'
    }
    'Completed illustrative task'
}
finally {
    if (Test-Path -LiteralPath $tempDir -PathType Container) {
        Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
```

Files and folders are created strictly inside a private path allocated by the script. Under normal PowerShell control flow, `finally` is the right place to close resources/clean up files even when `try` throws an exception. However, `finally` **is not guaranteed to run** when the process is forcefully stopped, power fails, or the system shuts down abruptly. If policy requires logging cleanup failures, do not ignore deletion errors with `SilentlyContinue` as in the demo snippet.

### 15.3. Native Processes Differ from PowerShell Background Jobs

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'exit /b 7' -PassThru -Wait
"Native PID=$($proc.Id); ExitCode=$($proc.ExitCode)"

$job = Start-Job -ScriptBlock { Start-Sleep -Seconds 1; 'DONE' }
$null = Wait-Job -Job $job
Receive-Job -Job $job
Remove-Job -Job $job
```

`Job.Id` and `Process.Id` are not equivalent. Use `Stop-Job` for background jobs and `Stop-Process` for OS processes of the right kind, yet do not assume stopping one process stops all descendants. With `Start-Process -PassThru`, read `Process.ExitCode` after waiting; for native commands called directly, read `$LASTEXITCODE`. `$?` in PowerShell is a Boolean success/failure status, not a raw numeric code like in POSIX shells.

### 15.4. Closing Windows Terminal Is Not `SIGHUP`

Windows does not apply the Unix POSIX terminal/session/SIGHUP model verbatim. When a console/terminal window closes, processes can receive console control events, hit interrupted I/O, or be terminated by the host/OS per policy. Do not use Bash `trap HUP` in PowerShell/CMD as a way to handle Windows terminal closure.

Tasks that must run across logouts/reboots on Windows should use **Task Scheduler**, Windows services, or a job manager with status/log persistence and restart policies. A `Start-Job` inside an interactive session is **not** a persistent scheduler across sessions.

## 16. CMD and Native Programs on Windows

In Command Prompt:

```bat
rem These two commands run sequentially, NOT Unix background &.
echo first & echo second

rem Redirect stdout and stderr into two test files.
dir "C:\path-does-not-exist" > output-demo.txt 2> error-demo.txt
```

In CMD, `&` chains commands **sequentially**. `|` connects streams between commands on Windows, yet CMD provides neither `PIPESTATUS` nor `set -o pipefail` like Bash. Ctrl+C, Ctrl+Break, or closing the console can generate **Windows console control events**, not POSIX SIGPIPE/SIGHUP signals emitted by a Unix kernel.

Native processes using Windows anonymous pipes can still report **broken pipe** errors if downstream closes the reader. Programs handle error codes/exceptions per their APIs; do not assume an exit code of 141 or that the process received SIGPIPE 13 on Windows.

**Safety:** `> output-demo.txt` can create/truncate the file before the command runs; use demo paths only. Do not use `taskkill /F` with unverified PIDs to simulate "closing the terminal"; that forces process termination and can lose data.

### 16.1. Comparison Table of the Three Shell Families

| Question | POSIX sh/Bash | PowerShell | CMD |
|---|---|---|---|
| Consumer stops reading early | Producer may get SIGPIPE/EPIPE | Cmdlet pipelines signal upstream to stop; native may hit broken pipe | Native may hit Windows broken pipe |
| Ctrl+C | Usually SIGINT to foreground process group | Host/console cancellation | Console control event; batch depends on situation |
| Ctrl+Z | Usually SIGTSTP in terminal with job control | No equivalent POSIX job-control behavior | No Bash jobspec |
| Terminal closes | May get SIGHUP and terminal I/O errors | Close event/host policy, not POSIX SIGHUP | Console close, not POSIX SIGHUP |
| Temp file cleanup | `trap` and cleanup functions | `try/finally` or lifecycle APIs | Batch control flow, no POSIX traps |
| Check native exit code | `$?`, `wait` | `$LASTEXITCODE`, `Process.ExitCode` | `ERRORLEVEL` |
| Persistent tasks | Service manager/scheduler | Windows Task Scheduler, service | Windows Task Scheduler, service |

There is no single verbatim cleanup syntax shared across all three shell families. Select mechanisms by **operating system, shell/interpreter, execution privileges, and lifecycle contract**.

## 17. Testing Pipelines and Cleanup Without Breaking Live Work

Signal tests should use **dedicated self-created processes**, temp files in a demo directory, and finite time bounds. Never "test signals" by stopping an arbitrary PID found via `ps` or `tasklist`.

### 17.1. Scenario Matrix

| Test | How to Create Test Condition | What to Observe |
|---|---|---|
| Pipeline reads completely | `printf 'a\nb\n'` piped to `cat` | Two lines, both producer/consumer finish |
| Consumer closes early | `yes` piped to `head -n 1` on suitable Unix | Consumer gets one line; producer may hit SIGPIPE |
| Producer fails | `false` piped to `true` | Default code differs from code when Bash pipefail is on |
| Consumer fails | `true` piped to `false` | Pipeline code is nonzero |
| Foreground Ctrl+C | Run `sleep 30` then interrupt in demo terminal | Foreground command interrupted; interactive shell keeps running |
| Foreground Ctrl+Z | Run `sleep 30`, press Ctrl+Z | `jobs` may report Stopped; not yet terminated |
| Child exits with failure | `( sleep 1; exit 7 ) &` then `wait` | Child's final code is 7 |
| Cancel script with cleanup | Demo script with EXIT/TERM traps | Observe cleanup log and temp dir cleaned when handler runs |
| Forced termination | **Simulate only in an isolated test environment** | Never assume traps run after SIGKILL |
| Close terminal | Dedicated demo terminal/session with no real work | Observe shell policy, signals, and redirection |

### 17.2. Comparing Bash Pipeline Statuses in Isolation

Run in Bash:

```bash
(
    set +o pipefail
    false | true
    printf 'Default: %s\n' "$?"

    set -o pipefail
    false | true
    printf 'With pipefail: %s\n' "$?"
)
```

Expected results are `0` and `1`. No real signals need to be sent in this test. It isolates **pipeline status rules** before you examine trickier SIGPIPE cases.

### 17.3. Identifying SIGPIPE per Element

On Bash/Unix with `yes`:

```bash
yes | head -n 1
codes=( "${PIPESTATUS[@]}" )

printf 'Producer code=%s; consumer=%s\n' \
    "${codes[0]}" "${codes[1]}"
```

Producer code is usually nonzero (141 on many Bash/Linux systems) and consumer is usually 0, yet the primary test criterion is that **the consumer received one valid line** and results match the contract. Never hardcode 141 to assert test success across every Unix.

### 17.4. Verifying Temp File Cleanup via Postconditions

If a demo script writes a temp directory created with `mktemp -d`, record that exact directory name in test logs, run the script along success and error paths, and verify **whether that directory was cleaned up**. Never test by scanning/deleting all of `/tmp`.

For signal tests, cover at least:

1. Script finishes normally: exit code 0, right output, temp directory cleaned.
2. A child command returns an error code: script's exit code is nonzero, cleanup still ran.
3. SIGTERM sent to the **PID of the demo script created in the same test**: when the handler can run, cleanup logs and status are appropriate.
4. Unexpectedly skipping cleanup (SIGKILL/process crash): does the system have a policy to **detect and clean leftover temp files** after restart?

**Do not turn tests into destructive operations:** never run `kill -9 -1`, never signal unfamiliar process groups, and never write `rm -rf` cleanup taking paths from potentially empty or untrusted variables.

## 18. Exercises with Answers

### Exercise A — What Causes Broken Pipe?

Suppose:

```sh
yes | head -n 1
```

**Question:** Why can upstream `yes` receive SIGPIPE even though `head` got one valid line?

**Answer:** `head` finishes and closes the read end after receiving enough output. `yes` keeps writing with no remaining read descriptor, so the kernel can emit SIGPIPE to the writer. This is not due to the user pressing Ctrl+C or SIGHUP from terminal closure.

### Exercise B — Do Consumers Using `head` Always Trigger SIGPIPE?

```sh
printf '%s\n' 'alpha' 'beta' | head -n 1
```

**Question / Answer:** Not guaranteed. A very short producer may write all its output and exit before the consumer closes the read end. Results depend on scheduling and buffering. Never use a tiny pipeline to prove every upstream definitely returns 141.

### Exercise C — Which Command's Code Does a Pipeline Reflect?

```sh
false | true
printf 'Code: %s\n' "$?"
```

**Answer:** Default POSIX sh/Bash normally prints `0`: the status of the last element `true`. With Bash `pipefail` enabled, the overall pipeline code becomes `1`. You do not even need SIGPIPE to illustrate producer status being masked.

### Exercise D — Checking Each Element Properly

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[@]}"
```

**Answer:** Normally prints three codes `1`, `0`, `1` from left to right. `PIPESTATUS` is Bash-specific and must be copied immediately after the pipeline. Running `echo` before saving it can wipe the pipeline's status array.

### Exercise E — Does Ctrl+C Send SIGPIPE?

A user is running a foreground pipeline in a Unix terminal and presses Ctrl+C.

**Answer:** A terminal with job control typically sends **SIGINT** to the foreground process group. If the consumer is interrupted and closes the pipe before the producer, the producer may also receive SIGPIPE **afterward**; that is a secondary consequence of the reader closing, not the direct signal corresponding to Ctrl+C.

### Exercise F — Did Ctrl+Z Clean Up Temp Files?

A Bash script is running in the foreground with `trap cleanup EXIT`. The user presses Ctrl+Z.

**Answer:** Normally the job only received **SIGTSTP** and moved to Stopped—**it has not exited**—so the EXIT trap does not run just from being paused. To resume, use `fg`/`bg` with the right jobspec; cleanup runs only when the script reaches an exit path that triggers the handler, or via a separate cleanup mechanism.

### Exercise G — Does Closing the Terminal Mean Every Process Definitely Receives SIGHUP?

**Answer:** No. SIGHUP may be sent to the session leader/foreground group or by the shell to jobs per rules and configuration. Terminal connections, SSH, interactive shells, sessions, and redirections vary; a process may also ignore SIGHUP yet still hit I/O errors because the terminal vanished.

### Exercise H — Why Is `nohup` Insufficient for Services?

**Answer:** `nohup` primarily handles SIGHUP behavior. It does not ensure survival across reboots, automatic restarts after crashes, metric collection, log rotation, child-tree management, or durable exit-status storage. Use a service manager or scheduler for those needs.

### Exercise I — Can Exit Trap Codes Be Altered?

A handler executes `printf`, `rm`, and only then reads `$?`.

**Answer:** Yes. The code read may be `rm`'s status rather than the initial script failure. In Bash, save the code in the handler's very first statement (e.g., `local rc=$?`), clean up, and return/preserve that code per contract.

### Exercise J — What Happens If the Process Receives SIGKILL?

**Answer:** SIGKILL cannot be caught/blocked by a process; there is no guarantee `trap EXIT`, Bash cleanup, or `finally` inside the terminated process will run. The system needs leftover cleanup mechanisms: scoped temp filenames, TTL policies, safe restarts, or supervisors/transactions.

### Exercise K — Does PowerShell Receive Linux SIGPIPE When a Pipeline Stops Early?

```powershell
1..100 | Select-Object -First 1
```

**Answer:** You cannot describe it that way. This is a PowerShell object pipeline with its own upstream stop mechanism. When running native executables with OS pipes, broken pipe errors can occur, yet Windows has no Linux-style POSIX SIGPIPE.

### Exercise L — Does SIGTERM to One PID Stop an Entire Pipeline?

**Answer:** Not by default. Sending TERM to one PID may stop only that process; other children, other pipeline stages, or grandchildren can continue. To stop the whole scope, use a properly verified and tested process group/job manager rather than assuming the first PID represents the entire job.

## 19. Troubleshooting Checklist and Key Rules to Remember

### 19.1. When a Pipeline Stops Abruptly

1. **Determine who exited first:** did the consumer stop intentionally with enough data, or did the consumer error?
2. **Read stderr of the right element:** are there I/O, parser, or permission errors?
3. **Check per-stage statuses:** use Bash `PIPESTATUS` where available; in POSIX scripts design explicit status collection.
4. **Understand SIGPIPE/EPIPE:** a producer error may be a consequence of the reader closing, not necessarily the root cause.
5. **Verify postconditions:** are there enough records, is the output file valid, and do checksums/line counts/formats match?
6. **Do not mask all errors:** avoid `2>/dev/null` or `|| true` merely to report success.

### 19.2. When a User Interrupts or Closes a Terminal

1. Check whether a **foreground process group** and job control exist.
2. Distinguish Ctrl+C (usually SIGINT), Ctrl+Z (usually SIGTSTP), and terminal hangup (potentially SIGHUP).
3. Check whether the script attaches stdin/stdout/stderr to the terminal; processes ignoring HUP can still fail on I/O.
4. If cleanup is needed, register handlers **early** and clean up **only script-owned resources**.
5. Do not expect traps/finally to run after SIGKILL, power loss, or forced termination.
6. Do not rely on stale PID files to stop new processes; verify ownership/PID reuse.
7. For tasks that must survive logout or reboot, use an appropriate **service manager/scheduler/queue**.

### 19.3. Solution Selection Table

| Goal | Recommended Approach |
|---|---|
| Read only the head of a file | Use `head -n N file` when possible, avoiding unnecessary pipes |
| Check whether a stream matches a condition | Define allowable early reader stop, classify statuses |
| Catch producer failures in a Bash pipeline | `pipefail` or capture `PIPESTATUS` immediately |
| Keep complete source data and destination file | Consume full stream, post-check, temp file, controlled replace |
| Clean up resources on Bash exit paths | `trap` EXIT and explicit INT/TERM handlers |
| Limit damage when cleanup does not run | Scoped/unique temp files, recovery/TTL, locking, or transactions |
| Keep demo command alive after Unix logout | `nohup`, redirect appropriate streams; understand limits |
| Long-lived Unix service | Platform-supported service manager |
| PowerShell script needing structured cleanup | `try/finally`, handle cmdlet/native error types properly |
| Windows task running after session closes | Task Scheduler/Windows service |

**Conclusion:** closing a reader, interrupting a foreground job, and closing a terminal are **three distinct events**. SIGPIPE/EPIPE describe data-channel behavior; SIGINT/SIGTSTP are terminal job controls; SIGHUP relates to hangup/sessions and shell policies. Writing reliable scripts requires tracking **causes, per-step statuses, signal scopes, and cleanup**, not just a single exit code or PID.

### Technical References

- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html).
- [GNU Bash Manual — Signals](https://www.gnu.org/software/bash/manual/html_node/Signals.html).
- [GNU Bash Manual — Bourne Shell Builtins (trap)](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Pipelines, Redirection, trap](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [POSIX kill utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/kill.html).
- [POSIX trap utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/trap.html).
- [GNU Coreutils — nohup invocation](https://www.gnu.org/software/coreutils/manual/html_node/nohup-invocation.html).
- [Microsoft Learn — about_Pipelines](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines).
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).
- [Microsoft Learn — about_Try_Catch_Finally](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally).
- [Microsoft Learn — Stop-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/stop-process).
- [Microsoft Learn — Windows Console Control Handlers](https://learn.microsoft.com/en-us/windows/console/console-control-handlers).
