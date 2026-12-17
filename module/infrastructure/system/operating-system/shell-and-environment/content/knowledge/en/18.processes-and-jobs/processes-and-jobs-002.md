# Running in the Foreground and Background

A test command often takes several minutes. When run directly, the terminal appears "occupied" until the command finishes. If you append `&` at the end, the shell can return the prompt immediately so the user can continue working. However, **running in the background does not mean running persistently, running independently of the login session, or having succeeded**. The program is still a process with stdin/stdout/stderr, an exit code, a lifecycle, and a relationship to the calling shell.

This lesson belongs to the **Processes and Jobs** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Learners will master moving work between *foreground* and *background*, distinguishing **process**, **job**, **PID**, and **job ID**, using Bash `&`, `jobs`, `fg`, `bg`, `$!`, and `wait`, managing streams and exit codes, and handling signals and process lifecycles. The lesson also compares PowerShell with Windows CMD to build safe, testable scripts and automation workflows.

## 1. What Are Foreground and Background?

In a Unix-like terminal running an interactive shell:

- **Foreground:** work placed in the primary interactive position of the terminal. When running a synchronous foreground command, the shell typically **waits for the command to finish** before displaying the next prompt. The foreground process group typically receives terminal-generated signals such as `Ctrl+C`.
- **Background:** the shell **does not wait immediately at launch time**. The user can type other commands while the background task continues executing. In a shell with job control, background work generally does not have permission to read directly from the controlling terminal like a foreground job.
- **Job:** a unit of work **managed by the shell**; it can be a single command or an entire pipeline. A job can contain **multiple processes**.
- **Process:** an operating system process executing a program or shell environment; identified at a given point in time by a **PID (process ID)**.

**Do not equate foreground with "running inside the shell process itself."** An external command like `sleep` in the foreground typically runs in a **child process** that the shell waits on. Conversely, a builtin like `cd` typically runs in the current shell even when typed in the foreground position.

```mermaid
flowchart TD
    T["Interactive terminal"] --> S["Bash shell"]
    S -->|"foreground: wait for result"| F["Foreground job"]
    S -->|"background &: keep accepting commands"| B["Background job"]
    F --> F1["One or more processes"]
    B --> B1["One or more processes"]
    F -->|"exit status"| S
    B -->|"wait PID / receive notification"| S
```

### 1.1. The Difference Between "Not Waiting" and "Completed"

When you write:

```bash
sleep 2 &
printf 'Shell can continue now\n'
```

`sleep` is a finite-duration task. The `printf` line can execute **before** `sleep` finishes. The shell returning the prompt or running the next line **only indicates that the asynchronous call was initiated according to shell rules**, not that the background work succeeded.

To confirm the work completed and retrieve its final status, you must **wait** using an appropriate mechanism such as `wait` in Bash/POSIX shell.

### 1.2. Foreground/Background Is Not a Security Boundary

A background program **does not have fewer privileges** just because of `&`. It still runs with the caller's privileges to read/write files, open network connections, and spawn processes. Likewise, running a command in the foreground does not guarantee it will not spawn child processes or leave side effects after returning.

## 2. How to Run in the Foreground in Bash

Example of running a foreground command:

```bash
printf 'Starting\n'
sleep 2
printf 'Completed sleep command\n'
```

Bash executes sequentially: print the opening message, **wait for `sleep`**, then print the final line. This pattern fits when **a later step depends on an earlier step**.

A foreground command can:

- Read stdin (typically the keyboard unless redirected).
- Write stdout and stderr to the terminal unless redirected.
- Receive terminal control signals when job control is active.
- Return an exit status to the shell upon termination.

**Key takeaway:** Foreground is purely an **interactive control and waiting** state, not a definition of whether a command is necessary, important, or guaranteed to succeed.

### 2.1. Running in the Foreground and Checking for Errors

In Bash:

```bash
if bash -c 'exit 7'; then
  printf 'Success\n'
else
  status=$?
  printf 'Failed, status=%s\n' "$status" >&2
fi
```

`bash -c 'exit 7'` is a child program simulating failure without modifying the system. When it finishes, `if` inspects its **exit code**, not whatever message the program printed.

If a script uses `set -e`, use `if ...; then ... else ... fi` to **handle errors intentionally** rather than relying on the shell automatically exiting in every context.

## 3. The `&` Operator: Running Background Work in Bash/POSIX Shell

Simple syntax:

```bash
command &
```

The `&` character is a **shell control operator**, not an argument to `command`. It causes the corresponding command list/pipeline to execute asynchronously.

Safe example:

```bash
sleep 2 &
pid=$!

printf 'Started process with PID=%s\n' "$pid"

if wait "$pid"; then
  printf 'Background job completed successfully\n'
else
  status=$?
  printf 'Background job failed: %s\n' "$status" >&2
fi
```

Sequence:

1. `sleep 2 &` instructs Bash to launch in the background.
2. `$!` holds the **PID associated with the most recent asynchronous job** per shell rules. For the single command `sleep 2 &`, this is usually `sleep`'s PID.
3. `pid=$!` saves the value immediately so it is not lost when another background job starts.
4. `wait "$pid"` waits for **a child process the shell knows how to wait on** and returns its exit status.
5. The `else` branch classifies the result if the process fails.

Because this example **waits immediately after launching**, it demonstrates `&` and `wait` cleanly without exploiting concurrency much. In real work, you can perform other **independent** steps before calling `wait`.

### 3.1. Comparing Three Ways of Writing It

| Bash | What Does the Shell Do? | When Is the Final Status Known? |
| --- | --- | --- |
| `command` | Runs synchronously in the foreground as usual. | Immediately upon completion, via `$?`. |
| `command &` | Launches asynchronously and continues to the next command. | Upon `wait` or an appropriate completion-tracking mechanism. |
| `command & pid=$!; wait "$pid"` | Launches in the background and then waits specifically on it. | At `wait`. |

`command` is a placeholder name; replace it with a real command. In every case, **never infer success merely from the fact that the command launched**.

### 3.2. The Exit Code Immediately After `&` Is Not the Job's Completion Code

```bash
bash -c 'exit 7' &
launch_status=$?
pid=$!
printf 'Status after launch=%s\n' "$launch_status"

if wait "$pid"; then
  final_status=0
else
  final_status=$?
fi

printf 'Status after wait=%s\n' "$final_status"
```

The status immediately after starting an asynchronous job usually indicates that the shell handled the asynchronous launch, **not the actual outcome of `bash -c 'exit 7'`**. Checking `$?` right after `&` and reporting "job succeeded" is a serious logic bug.

In this example, `launch_status=$?` is placed **right after the `&` command list**, so it captures the shell's status for launching the asynchronous list (usually `0`), **not the child's exit status**. `$!` still points to the latest asynchronous job because assigning `launch_status` does not start another background job; then `pid=$!` saves the PID for `wait`. In real scripts, capture both any needed status and the PID right next to launch so intervening commands do not overwrite context.

## 4. Job Control in Interactive Bash

**Job control** lets an interactive shell track and control running or stopped jobs. In interactive Bash with job control enabled, common tools include:

| Usage | Meaning |
| --- | --- |
| `jobs` | Lists jobs currently tracked by the current shell. |
| `jobs -l` | Typically displays associated PIDs as well. |
| `fg` | Brings the appropriate current job to the foreground. |
| `fg %1` | Brings job number `1` of the current shell to the foreground. |
| `bg %1` | Resumes job number `1` in the background if it is stopped. |
| `Ctrl+C` | Terminal typically sends **SIGINT** to the foreground process group. |
| `Ctrl+Z` | Terminal typically sends **SIGTSTP** to the foreground process group to request suspension. |
| `kill -TERM PID` | Sends a graceful termination signal to an appropriate PID; requires permission and target verification. |

**Notations like `%1` and `%2` are shell job specifications**, not OS PIDs. Job number `1` in another terminal can be a completely different task.

### 4.1. Interactive Workflow: Suspend Then Resume

In an **interactive Bash terminal with job control enabled**, try with a command that modifies no files:

```bash
sleep 30
```

While the command runs in the foreground:

1. Press **`Ctrl+Z`** to request suspension.
2. Type `jobs` to see the **Stopped** state if the terminal and process handle the signal as expected.
3. Type `bg %1` (if it is indeed job number `1`) to resume it in the background.
4. Type `jobs` to see the **Running** state.
5. Type `fg %1` to bring that job back to the foreground.
6. You can use `Ctrl+C` to send an interrupt request to the foreground work, or wait for `sleep` to finish.

The job number may **not be `1`** if your terminal already has other jobs. Always check `jobs` before using `fg %n` or `bg %n`. On some terminals, keybindings, signal handlers, or job-control settings may cause different behavior.

**Do not try this key sequence in a session running critical tasks** or where foreground processes hold unsaved data.

### 4.2. `fg` Is Not the Same as `wait`

- `fg %job` places the job in the **terminal's foreground**, allowing stdin interaction and making the shell wait until the job completes or stops.
- `wait "$pid"` **waits for the exit status** of a child process without handing terminal control over to that job.
- `bg %job` resumes a stopped job and lets it run in the background; it **does not confirm completion**.

In automated scripts, prefer `&` + saving PID + `wait`, rather than `fg`/`bg` which depend on interactive job control/terminals.

### 4.3. Why Might `jobs` Not Show a Process That Still Exists?

`jobs` displays the **current shell's job table**, not a list of all processes on the machine.

- Processes started by another shell will not appear.
- Jobs already waited on/reaped may no longer remain in the table.
- A sub-invocation like `bash -c 'jobs'` **does not inherit the parent shell's interactive job table** as a system-wide table.
- A process detached into another session, handed to a service manager, or no longer tracked by the shell may still exist even when `jobs` is empty.

When inspecting OS processes, tools like `ps` on Unix-like systems or `Get-Process` in PowerShell have a different scope; appearing in the OS process table **does not mean** the current shell can call `wait` to retrieve its status.

## 5. PID, Job ID, Process Group, and Session

To understand foreground/background accurately, distinguish multiple levels of identification.

| Concept | What Is It Used For? | What Not to Infer |
| --- | --- | --- |
| **PID** | Identifies one process at a point in time in the OS. | Not a permanent ID; PIDs can be reused. |
| **PPID** | PID of the parent process at a point in time. | PPID does not always reflect business ownership. |
| **Job ID** | Indexes jobs in the shell's table, e.g., `%1`. | Has no system-wide or cross-shell meaning. |
| **Process group ID (PGID)** | Groups processes, typically for pipelines and terminal signals. | Not necessarily equal to a PID saved from `$!`. |
| **Session ID (SID)** | Groups processes/sessions and relates to the controlling terminal in Unix. | Not proof a job will survive logout. |

In a Unix-like interactive shell with job control, the terminal's **foreground process group** normally receives signals from control keys. A pipeline such as `producer | consumer` may contain two processes yet be treated by the shell as **one job**.

### 5.1. `$$`, `$BASHPID`, and `$!` Are Different

In Bash:

- `$$`: PID associated with the invoking Bash, with special rules in certain subshells.
- `$BASHPID`: PID of the current Bash process; useful when inspecting subshells.
- `$!`: PID related to the most recent asynchronous task/job per Bash rules. For a background pipeline, it typically relates to the **last component of the pipeline**, not a complete list of all PIDs.

Observation-only example that does not touch other processes:

```bash
printf 'Caller: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
  printf 'Subshell: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)

sleep 2 &
pid=$!
printf 'Last background PID=%s\n' "$pid"
wait "$pid"
```

Do not rely on `$$` everywhere and conclude there is no subshell just because `$$` did not change. When inspecting process groups/terminals, use appropriate OS tools in a test environment; do not guess process topology from a single PID number.

### 5.2. A PID Is Not a Permanent Ownership Token

After a process terminates, the OS can **reuse its PID** for another process. A script that writes a PID to a file and hours later runs `kill` **without verifying identity** risks affecting the wrong process.

For long-lived tasks, prefer supervision mechanisms with clear lifecycles such as a service manager, container runtime, or language/OS process-handle APIs; do not manage them via stale contextless PIDs.

## 6. Background Job I/O: stdin, stdout, stderr

Background **is not silent mode**. If a background job still inherits stdout/stderr attached to the terminal, it can **interleave output into the prompt and other commands**.

```bash
(
  bash -c 'sleep 1; printf "Background message\n"' &
  pid=$!

  printf 'Caller is still working\n'
  wait "$pid"
)
```

The background message may appear after the caller's line and is not guaranteed to render cleanly in the terminal UI. If multiple processes write concurrently to the same stdout, consider **interleaving order** and **record integrity**.

### 6.1. Redirecting Output to Avoid Polluting the Prompt

In Bash/Unix-like environments:

```bash
command > job.log 2>&1 < /dev/null &
pid=$!
```

This is an architectural template; replace `command` with an actual program.

- `> job.log`: redirects stdout to a file and typically **creates/overwrites** the file.
- `2>&1`: redirects stderr to the **current destination of stdout**, so both go to the file.
- `< /dev/null`: provides an empty stdin source returning EOF, preventing the job from accidentally reading the keyboard.
- `&`: launches asynchronously.
- `pid=$!`: saves the identifier immediately before any other background call.

**Redirection order matters.** `command 2>&1 > job.log &` is not equivalent: stderr may remain pointed at the original stdout (typically the terminal).

Do not overwrite an existing `job.log` holding important data. If old logs must be kept, use `>> job.log 2>&1`, or better yet use a **unique path per run**, appropriate file permissions, and a rotation/retention policy.

### 6.2. Why Shouldn't a Background Job Wait for Keyboard Input?

When job control is enabled, a background process attempting to read from the controlling terminal may be sent **SIGTTIN** and stopped. In non-interactive Bash with job control disabled, asynchronous commands may receive stdin from `/dev/null` per shell rules if no explicit stdin redirection is given.

Exact behavior depends on the shell, session, and controlling terminal, so **never build background scripts that expect interactive user input**. Pass data via arguments, files, pipes, or an explicitly designed stdin source.

### 6.3. Discarding Output Does Not Mean Errors Are Handled

```bash
command > /dev/null 2>&1 &
pid=$!
```

This intentionally discards all stdout/stderr, yet the job can still fail. You must still check status with `wait` or an appropriate management mechanism. Closing a descriptor (`1>&-`) differs from redirecting to `/dev/null`: an application may encounter write errors if its descriptors are closed.

For CI or critical jobs, prefer **retaining appropriate diagnostic logs** while protecting sensitive data rather than silencing all output.

## 7. `wait`: Waiting for and Collecting a Background Job's Exit Code

`wait` is the bridge from **"started in the background"** to **"finished with a known outcome"**.

Bash pattern:

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  printf 'Completed successfully\n'
else
  status=$?
  printf 'Job exited with status %s\n' "$status" >&2
fi
```

Here the final status is `7` under normal conditions. Using `if wait` prevents `set -e` from exiting before saving and classifying the job's status.

### 7.1. Two Jobs: Store Separate PIDs and Wait Separately

```bash
bash -c 'sleep 1; exit 0' &
pid_a=$!

bash -c 'sleep 1; exit 7' &
pid_b=$!

if wait "$pid_a"; then
  status_a=0
else
  status_a=$?
fi

if wait "$pid_b"; then
  status_b=0
else
  status_b=$?
fi

printf 'Job A=%s, Job B=%s\n' "$status_a" "$status_b"

if (( status_a != 0 || status_b != 0 )); then
  printf 'At least one job failed\n' >&2
fi
```

Both jobs can **run concurrently**. The **wait** order above is A then B, which does not force B to start after A. If B finishes before A, the shell can retain B's status until `wait "$pid_b"` is called under appropriate conditions.

**Important:** `wait` only collects statuses of processes/jobs that the shell has authority and state to wait on under shell rules. It is not a command to "wait on any arbitrary system-wide PID"; if the PID does not belong to a known child process or its state is no longer valid, it may return an error such as `127`.

### 7.2. Why Is `wait` Without Arguments Insufficient to Know Which Job Failed?

In Bash, `wait` without arguments can wait for **all** active background jobs, but its aggregate return value **does not replace** collecting each job's individual status. In Bash, `wait` without IDs typically returns `0` after waiting on jobs, even if one child failed earlier.

Therefore, **do not write**:

```bash
command_a &
command_b &
wait
printf 'Everything succeeded\n'
```

to conclude both succeeded. `command_a`/`command_b` are placeholders. To enforce success criteria, save each PID and `wait` on each PID individually, or use an orchestration mechanism with an explicit result-collection protocol.

### 7.3. `wait -n` When Handling Whichever Job Finishes Earliest

Bash supports `wait -n` in suitable versions (Bash 4.3+) to wait for **the next child job to finish**, instead of waiting for a specific PID in launch order. Newer Bash versions also provide options to retrieve the finished job's identifier such as `wait -p` (Bash 5.1+).

These options **are not basic POSIX `sh`**; many older macOS setups ship Bash 3.2. If a pipeline must be portable across machines, check the Bash version and pick a compatible approach. For two small jobs, individual `wait "$pid_a"`/`wait "$pid_b"` calls are usually simpler and clearer.

### 7.4. Background Jobs, `set -e`, and `pipefail`

`set -e` does not cause the shell to actively wait on and fail for every background job. Example:

```bash
bash -c '
  set -e
  bash -c "exit 7" &
  pid=$!
  printf "Launch did not prove success\n"
  wait "$pid"
  printf "Unreachable after failed wait in this context\n"
'
```

In normal execution, only at `wait "$pid"` does the child's non-zero code become the status of the foreground command Bash is running. **Do not rely on `set -e` to classify errors**: use `if wait "$pid"; then ... else ... fi`.

`pipefail` adjusts the status of a **pipeline**, not replacing `wait` for job result collection. A backgrounded pipeline can also contain multiple processes and status details; if per-stage status is needed, design an appropriate solution instead of relying solely on `$!`.

## 8. Running a Pipeline or Command Group in the Background

The `&` operator can apply to an entire **pipeline**:

```bash
printf 'alpha\nbeta\n' | cat > /dev/null &
pid=$!
wait "$pid"
```

This example is finite and creates no files. Bash organizes the pipeline into one job; `$!` for a pipeline has semantics tied to a background process component per Bash rules, and **does not provide all PIDs** of every component. The aggregate result when waiting on a pipeline should be understood in light of shell semantics and options such as `pipefail` where applicable.

### 8.1. Grouping Multiple Steps Into One Background Job

For clear boundaries, use a subshell `(...)`:

```bash
(
  printf 'Step one\n'
  sleep 1
  printf 'Step two\n'
) &
pid=$!

printf 'Caller can perform other work\n'

if wait "$pid"; then
  printf 'Grouped job finished\n'
else
  status=$?
  printf 'Grouped job failed: %s\n' "$status" >&2
fi
```

The `&` operator applies to the **entire group**. Commands inside `( ... )` run sequentially inside the subshell, while the caller continues asynchronously.

`(...)` isolates shell variable and CWD changes from the caller, but it does **not** isolate filesystem/network permissions: commands in the group can still modify real files.

### 8.2. Grouping Avoids Misinterpreting `&&`, `||`, and `&`

Complex constructs:

```bash
prepare && run_task &
```

have shell parsing rules that beginners may misread regarding **which part runs in the background**. When you want to group a sequence of steps and run it in the background, write it explicitly:

```bash
(
  if prepare; then
    run_task
  else
    exit 2
  fi
) &
pid=$!
```

`prepare` and `run_task` are placeholders. This pattern sets a clear boundary that **the entire workflow resides inside the background subshell**, and the caller waits with `wait "$pid"` when needed. Steps that can fail must be checked explicitly; do not assume wrapping in a subshell handles all errors automatically.

### 8.3. Variable and CWD Changes in the Background Do Not Propagate Back to the Caller

```bash
value='caller'

(
  value='background'
  cd /tmp || exit 1
  printf 'Background value=%s\n' "$value"
) &
pid=$!

wait "$pid"
printf 'Caller value=%s\n' "$value"
```

The caller still has `value='caller'`. Because the task runs in a separate process/subshell environment, assignments and `cd` inside do not directly mutate the parent shell's state. To pass data **back to the caller**, use stdout/files/pipes or an IPC mechanism with a clear contract, rather than expecting global variables to sync automatically.

## 9. `Ctrl+C`, `Ctrl+Z`, `SIGINT`, `SIGTSTP`, and `SIGTERM`

Signals are a Unix-like mechanism for notifying a process or process group of events. Key signals include:

| Signal | Typical Meaning | Common Source |
| --- | --- | --- |
| `SIGINT` | Request to interrupt work. | `Ctrl+C` targeting the foreground group in a terminal. |
| `SIGTSTP` | Interactive request to suspend. | `Ctrl+Z` targeting the foreground group. |
| `SIGCONT` | Resume a stopped process. | Shell when using `bg` or `fg`. |
| `SIGTERM` | Termination request that a program may handle. | Process management command or service manager. |
| `SIGHUP` | Hangup/session-status signal; applications may handle as designed. | Terminal/login session and certain shell policies. |
| `SIGKILL` | Forces kernel to terminate process; cannot be caught/blocked in target process. | Administrative tools in special situations. |

**`Ctrl+C` is not equivalent to "kill every process in the session."** In a terminal with job control, it typically affects the **foreground process group**; jobs running in the background do not automatically receive the same signal from the keystroke.

### 9.1. Sending a Signal Differs From Confirming a Process Exited

When a program receives `SIGTERM`, it may:

- Stop and clean up resources.
- Catch the signal to run cleanup and exit later.
- Ignore it or handle it per its own policy.
- Fail to respond if stuck in a special OS state.

Successfully sending a signal does not prove the process **has terminated**. If a script must stop a job it created, it must implement a confirmation mechanism, deadline, `wait` for its own child, and scoped resource cleanup.

### 9.2. Using `kill` Safely

`kill` is a command to **send a signal**, not necessarily to "destroy a process." Syntax example:

```bash
kill -TERM "$pid"
```

**Do not run it if `pid` has not been verified.** In real scripts, `pid` should come directly from a child process you just created and still track, and the action must comply with privilege policies. Strictly avoid taking arbitrary PIDs from untrusted input, reusing stale saved PIDs, or signaling a broad process group without knowing its members.

`kill -9` (corresponding to `SIGKILL`) bypasses cleanup opportunities in the target process and should only be considered with clear administrative justification. Even when the target process exits, partially written data or resources of other child processes may remain.

### 9.3. Exit Code When Terminated by a Signal

Bash conventionally uses status values greater than `128` when a command exits due to a signal (commonly `128 + signal number`), but **do not treat every value above 128 as definitive proof the process received a signal**: a program can also `exit` directly with such a code. For accurate diagnostics, combine status with logs, process events, and OS APIs.

## 10. Terminal Closes: What Do `&`, `nohup`, and `disown` Mean?

A common misconception: "Just add `&` and the program will keep running forever after closing the terminal." In reality, **there is no such guarantee**.

A background process may still be tied to a **controlling terminal, session, process group, stdout/stderr file descriptors, or user session management**. When the terminal disconnects, signals such as `SIGHUP`, terminal write errors, or service manager policies can impact the job.

### 10.1. `nohup` Reduces SIGHUP Impact, Not a Daemon Manager

On Unix-like systems with the `nohup` utility, a common pattern is:

```bash
nohup command < /dev/null > job.log 2>&1 &
pid=$!
```

`nohup` configures the launched program to ignore `SIGHUP` per the utility's rules; redirections are written explicitly so the process does not depend on the terminal for stdin/stdout/stderr. Even so:

- `command` must be a real executable and `job.log` a controlled path; `>` can truncate an existing file.
- `nohup` does **not** restart the program on failure, manage health checks, or rotate logs.
- `nohup` does not guarantee survival against `SIGTERM`, `SIGKILL`, resource exhaustion, or session/container termination policies.
- The child process may also depend on environment variables, working directory, secrets, or connections supplied by the original interactive session.

Therefore, this is a technique for running a task that **can continue past a hangup**, not proof you have "deployed a resilient service."

### 10.2. `disown` Is a Builtin in Job-Control Bash

In interactive Bash, `disown` can remove a job from the **shell's job table**, or forms like `disown -h %1` can mark a job not to receive `SIGHUP` sent by Bash in applicable scenarios. Details depend on job spec and Bash configuration.

`disown` **does not turn a process into an OS-managed service**. Once removed from the job table, `fg`/`jobs`/`wait` by that job spec may no longer work as before. Do not apply it mechanically in CI when the goal is **status tracking and cleanup**.

### 10.3. When Should You Use a Service Manager or Scheduler?

For programs that need to run long-term, auto-restart, and have logging/health checks, consider tools suited to the environment, such as:

- Machine service manager (such as `systemd` on Linux systems using it).
- Container/job orchestrator or CI runner with lifecycle and status tracking.
- Task Scheduler / Windows Service for Windows tasks when appropriate.
- A job queue system when retries, idempotency, and controlled distribution are required.

The decision hinges on **who owns the lifecycle**: interactive terminal, parent shell script, scheduler, or service manager. Backgrounding with `&` does not transfer that responsibility automatically.

## 11. Organizing Background Jobs in CI Scripts

In CI, shells typically run **non-interactively** without a user controlling terminal. Therefore:

- `Ctrl+Z`, `fg`, and `bg` are generally not reliable orchestration interfaces in CI jobs.
- Use `&` when steps are **truly independent** and can run concurrently.
- Save the PID immediately after each launch, and **collect status with `wait`**.
- Direct stdout/stderr into appropriate files or loggers; prevent interleaved logs from different sources.
- Bound concurrency according to CPU, RAM, I/O, and resource limits.
- Never leave background jobs alive beyond the pipeline lifecycle without explicit management ownership.

### 11.1. Complete Bash Example: Two Finite Tasks, Two Separate Logs

The example below runs in Unix-like Bash with `mktemp`, `sleep`, and `cat`. It **only creates log files in a temporary directory** and reads them back for observation. One job succeeds while the other intentionally returns status `7`, demonstrating why every job must be checked.

```bash
#!/usr/bin/env bash

set -u

demo_dir=$(mktemp -d) || exit 1

cleanup() {
  rm -f -- "$demo_dir/one.log" "$demo_dir/two.log"
  rmdir -- "$demo_dir"
}

trap cleanup EXIT

bash -c '
  printf "Job one started\n"
  sleep 1
  printf "Job one finished\n"
  exit 0
' > "$demo_dir/one.log" 2>&1 < /dev/null &
pid_one=$!

bash -c '
  printf "Job two started\n"
  sleep 1
  printf "Job two exits 7\n" >&2
  exit 7
' > "$demo_dir/two.log" 2>&1 < /dev/null &
pid_two=$!

printf 'Started: one=%s two=%s\n' "$pid_one" "$pid_two"

if wait "$pid_one"; then
  rc_one=0
else
  rc_one=$?
fi

if wait "$pid_two"; then
  rc_two=0
else
  rc_two=$?
fi

printf '%s\n' '--- Job one log ---'
cat -- "$demo_dir/one.log"
printf '%s\n' '--- Job two log ---'
cat -- "$demo_dir/two.log"

printf 'Results: one=%s two=%s\n' "$rc_one" "$rc_two"

if (( rc_one != 0 || rc_two != 0 )); then
  printf 'At least one job failed\n' >&2
  exit 1
fi
```

Points to observe:

1. Both `bash -c ... &` commands launch **before the script waits on both**; they can run concurrently.
2. `pid_one=$!` and `pid_two=$!` store each ID separately right after launch.
3. Each job directs stdout and stderr to **its own file**, with stdin from `/dev/null`.
4. `wait "$pid_one"` and `wait "$pid_two"` yield two separate statuses; do not rely on `wait` without arguments.
5. Job two returns `7`, so despite producing a valid log, `rc_two` is non-zero and the script reports failure.
6. `trap cleanup EXIT` cleans up only the **two log files created by the example** and the temporary directory on normal Bash exit. It does not accept user-supplied paths.
7. Because temporary logs are deleted at the end, **do not use this pattern for long-term audit logging**. In real CI, decide whether to retain logs as artifacts on task failure, enforcing access permissions and retention policies.

**Limitations:** `trap EXIT` does not run in every case such as `SIGKILL` or system crashes. If the script can be interrupted while jobs are still running, additional cleanup and child stop/wait policies are needed; this snippet teaches **status collection**, not a complete process supervisor. Temp filenames and directories must be controlled, and `rm`/`rmdir` operations can fail; in real applications, define how cleanup errors are reported.

### 11.2. Why Not Run Every Step in the Background?

If stage B **needs a file produced by A**, running:

```bash
make_data &
consume_data &
```

can cause B to execute before A finishes writing data. `make_data`/`consume_data` are placeholders. The `&` operator does **not** create dependency ordering; it can even cause B to read stale or partially written files.

A clearer structure:

```bash
make_data &
producer_pid=$!

if wait "$producer_pid"; then
  consume_data
else
  status=$?
  printf 'Producer failed: %s\n' "$status" >&2
  exit "$status"
fi
```

If there is no independent work to do while waiting, **running in the foreground can be simpler and more accurate**.

## 12. PowerShell: Background Jobs, Processes, and Scope

PowerShell provides distinct mechanisms for non-blocking execution. **`Start-Job`** is the **PowerShell background job** mechanism, while **`Start-Process`** manages launching native processes.

### 12.1. `Start-Job`, `Wait-Job`, `Receive-Job`, `Remove-Job`

Finite PowerShell example that writes no files:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Job completed'
}

$job | Wait-Job | Out-Null

$result = Receive-Job -Job $job
"Output: $result"

"Job state: $($job.State)"

Remove-Job -Job $job
```

How to interpret this:

- `Start-Job` creates a **job object** to track background work. In common PowerShell versions, the work runs in **another PowerShell process** with its own context.
- `Wait-Job` waits for the job to reach a terminal state; **waiting for completion does not prove the inner operation succeeded at the business level**.
- `Receive-Job` reads stored output and error records from the job; normally received results are consumed unless a retention mechanism like `-Keep` is used.
- `Remove-Job` cleans up the job record when tracking is no longer needed.

**`Job.State = Completed` is not automatically equivalent to "all inner native programs returned 0."** If a job calls a native executable with its own exit code, collect and surface that status under an explicit contract. If a job enters `Failed`, inspect errors via `Receive-Job` and relevant job properties.

### 12.2. Caller Variables Do Not Sync Automatically With PowerShell Jobs

```powershell
$label = 'caller'

$job = Start-Job -ArgumentList $label -ScriptBlock {
    param($name)
    "Received: $name"
}

$job | Wait-Job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

`-ArgumentList` passes data into the job's script block. Variables inside the job are not automatically updated back in the caller's scope. For complex objects, PowerShell background jobs may **serialize/deserialize** data across processes, so do not assume every object is passed as a live reference.

Other mechanisms exist such as `Start-ThreadJob` (when the corresponding module is available), but they use a thread/runspace model with different resource sharing; verify the environment before substituting for `Start-Job`.

### 12.3. `Start-Process` Differs From `Start-Job`

On Windows, a finite process can be used to inspect an exit code:

```powershell
$process = Start-Process `
    -FilePath 'cmd.exe' `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

"Native exit code: $($process.ExitCode)"
```

`-PassThru` returns a **process object**, and `-Wait` waits for execution to complete per `Start-Process` mechanics. `ExitCode` represents the target process's exit code. `Start-Process` can be used without `-Wait` for asynchronous launch, in which case you need a mechanism to track/wait and read status after exit.

**Do not confuse `$LASTEXITCODE` with a process object's `.ExitCode`**: `$LASTEXITCODE` tracks the exit status of a native application invoked directly in PowerShell context, whereas when managing via `Start-Process -PassThru`, the final outcome is read from the process object. For PowerShell cmdlets and jobs, error reporting can include exceptions and error streams rather than just an integer code.

### 12.4. PowerShell Has Its Own Foreground and Background Operators

Modern PowerShell versions also provide a syntax to background a pipeline using `&` in the appropriate position, but **do not mechanically translate all Bash rules** (job specs, `fg`, `$!`, `wait`) into PowerShell. When writing scripts that must run across multiple PowerShell versions or require state management, prefer `Start-Job`, `Wait-Job`, `Receive-Job`, or `Start-Process` with documented APIs for the target environment.

## 13. Windows CMD: `start`, `/b`, and `/wait`

`cmd.exe` does not have Bash-like `&`, `$!`, `jobs`, `fg`, `bg`, or `wait` mechanisms. In particular, in CMD the **`&` symbol is typically a command separator/chaining operator**, **not** Bash's background operator:

```bat
echo One & echo Two
```

This line executes two commands sequentially under CMD rules; it does not create a background job like Bash `sleep 2 &`.

### 13.1. Launching a Process With `start`

Example in CMD:

```bat
start "" cmd /d /c "echo Child process"
```

`start` initiates a program/process invocation with its own window and console handling based on flags. **The empty double quotes `""` serve as the window title**, preventing CMD from mistaking the first quoted string for a window title instead of the executable.

Common variants:

| CMD Syntax | Typical Meaning |
| --- | --- |
| `start "" program.exe` | Launches the program; may open a new window depending on program and flags. |
| `start "" /b program.exe` | Launches without opening a new CMD window, sharing the current console per CMD rules. |
| `start "" /wait program.exe` | Tells CMD to **wait** for the program to finish. |
| `cmd /d /c "command"` | Invokes a child CMD, executes command, and exits; does not background by default. |

`/b` **does not mean complete detachment from the console**. Output can still appear in the same console, and input/signals have specific rules; do not treat it like Unix `nohup` or a service manager.

### 13.2. Exit Codes When Using `/wait`

Example in a simple `.cmd` file, run only when `cmd.exe` is available:

```bat
@echo off
start "" /wait cmd /d /c "exit /b 7"
set "RC=%ERRORLEVEL%"

echo Child result: %RC%
if not "%RC%"=="0" exit /b %RC%
```

`/wait` makes the call wait for the child program; `ERRORLEVEL` can be inspected after `start` completes. Exact exit codes and propagation depend on the program, CMD version, and start options. Notably, **do not assume the status of an asynchronous `start` call reflects the child's final exit code**.

Inside parenthesized CMD blocks, `%VARIABLE%` can be **expanded early** when the parser reads the block, so status must be saved/read in the right place. `setlocal EnableDelayedExpansion` solves some cases but alters handling of data containing `!`; do not enable it blindly with untrusted pathnames or data.

### 13.3. `call` Is Not `start`

In batch scripts, `call other.cmd` normally means **invoke another batch script and return to the caller**, whereas `start` launches via CMD's command/process creation mechanism. If you only need sequential execution followed by checking results, `call` or a direct foreground call is usually better than spawning an untracked background process.

## 14. Managing Resource Limits and Correctness

Background execution is convenient, but can cause failures when **too many jobs run at once**:

- **CPU**: jobs contend for CPU; adding more jobs does not always reduce total wall time.
- **Memory**: many concurrent processes can exhaust RAM or be terminated by the OS.
- **File descriptors/handles**: jobs failing to close files/pipes can leave readers blocked waiting for EOF or hit OS limits.
- **Disk**: concurrent logging can fill disks; writing to the same file can interleave lines.
- **Network/services**: many jobs hitting an API concurrently can trigger rate limits.
- **Output files**: two jobs writing to the same pathname can race, overwrite, or read incomplete data.
- **Lifecycle**: when the caller is stopped, child jobs may keep running or be killed depending on process group and manager; define an explicit policy.

### 14.1. Orchestrating Dependencies

If B needs A's output, launch B only after A **has succeeded and its output data is valid**, not merely after A appears in `jobs`.

```bash
run_step_a &
pid_a=$!

if wait "$pid_a"; then
  run_step_b
else
  status=$?
  printf 'Step A failed: %s\n' "$status" >&2
  exit "$status"
fi
```

Function names in this example are placeholders. If A writes an output file, exit code `0` alone does not prove the file has valid contents or was flushed durably; validate the output artifact's contract separately.

### 14.2. Limiting Concurrency

For many work items, rather than launching thousands of commands with `&` followed by `wait`, consider:

1. A job queue with bounded concurrency.
2. A worker pool with an active-job counter, using `wait -n` when Bash supports it.
3. `xargs -P` on implementations supporting it, with safe argv boundaries.
4. Built-in orchestrators provided by your CI/container/platform.

Do not use `jobs | wc -l` as an exact concurrency limiter in all cases: its output may include other job states, suffer from races, or differ across shells/job-control settings.

## 15. Security: Do Not Turn Background Processes Into "Unowned" Tasks

A background script running with elevated privileges or accepting untrusted input can cause harm even when no terminal is visible.

1. **Specify command and argv explicitly:** quote paths, use `"$@"`/Bash arrays when forwarding; never concatenate user input into `eval` or `sh -c`.
2. **Do not trust default PATH:** executables are resolved from the shell environment; use explicit paths or trusted resolution policies.
3. **Do not write secrets to background logs:** stdout/stderr can expose tokens, credentials, environment variables, or personal data.
4. **Control log files:** enforce access permissions, avoid truncating important files, and consider symlinks/path traversal.
5. **Do not `kill` arbitrary PIDs:** PIDs can be reused and job IDs are meaningful only in the current shell.
6. **Avoid `SIGKILL` as routine cleanup:** processes lose the chance to finish transactions or close resources per application logic.
7. **Design behavior when caller exits:** track/wait, stop unfinished jobs, or hand off to an appropriate manager.
8. **Do not treat `nohup`/`disown` as security or durability guarantees:** they provide no auto-restart, health checks, auditing, or privilege policies.
9. **Bound concurrency:** too many jobs can overload shared systems.
10. **Verify completion:** process creation or a "started" log line does not prove the task succeeded.

## 16. Diagnostic Checklist When Background Jobs Misbehave

1. **Are you in interactive Bash or a non-interactive script?** Job control (`fg`, `bg`, `Ctrl+Z`) does not have the same capabilities in CI.
2. **Did the command actually run in the background?** Where is `&` placed; does it apply to a whole group or only a pipeline?
3. **Was `$!` saved right after launch?** A subsequent background job overwrites its value.
4. **Are you confusing job ID with PID?** `%1` is not PID `1`.
5. **Does the job require stdin?** A background process reading the terminal can stop or hit EOF.
6. **Where do stdout/stderr go?** Are they interleaving on the terminal, discarded to `/dev/null`, or written to the wrong file?
7. **Did you verify redirection order?** `>file 2>&1` differs from `2>&1 >file`.
8. **Did you `wait` on the right PID and classify the code?** Launch status and completion status are distinct.
9. **Could a job fail a command while the caller still reports success?** `set -e` does not replace `wait`.
10. **Is the job still tied to the terminal/session?** `&` does not guarantee survival past logout.
11. **Are SIGINT/SIGTERM/SIGTSTP/SIGHUP involved?** These signals have distinct meanings and application-specific handling.
12. **Did a child process "fall out" of the job table?** `jobs` is not a system-wide process monitor.
13. **Are there file or resource contentions?** Multiple jobs writing one file, unclosed pipes, full disks.
14. **Which Windows/PowerShell mechanism is in use?** `Start-Job` differs from `Start-Process`; CMD `&` differs from Bash `&`.
15. **Is a proper lifecycle manager used?** Long-lived services need a supervisor/scheduler, not just a background operator.

## 17. Self-Verification Exercises

### Exercise A — Foreground and Background

Compare in Bash:

```bash
sleep 2
printf 'Foreground finished\n'
```

and:

```bash
sleep 2 &
pid=$!
printf 'Caller can continue\n'
wait "$pid"
printf 'Background finished\n'
```

Predict the execution order of statements and when the shell waits. Why does a command running after `&` **not prove** the job succeeded?

### Exercise B — Collecting Status Correctly

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  status=0
else
  status=$?
fi

printf 'Final status=%s\n' "$status"
```

Explain why the final status is `7` under normal execution and why you cannot replace `if wait "$pid"` with checking the status immediately upon launching with `&`.

### Exercise C — Two Independent Jobs

Run the two-job `pid_a`/`pid_b` example in Section 7.1. Predict `status_a`, `status_b`, and how to implement a policy where "one job fails means the entire run fails." If B finishes before A while we `wait` for A first, why does that not mean B ran after A?

### Exercise D — Interactive Job Control

In a Bash terminal **not running critical work**, use a finite `sleep` as in Section 4.1. Practice `Ctrl+Z`, `jobs`, `bg %n`, `fg %n`, `Ctrl+C`, making sure to **verify the actual job number before using `%n`**.

Answer: how does the **Stopped** state differ from **Running**? What effect does `fg` have on terminal interaction rights? Why should these operations not be the job-management interface in CI?

### Exercise E — Background Job I/O Streams

Explain the redirections in:

```bash
some_command > result.log 2>&1 < /dev/null &
pid=$!
```

What goes into the log, where does stdin come from, and why must status be checked with `wait`? If the order is changed to `2>&1 > result.log`, where might stderr go? Do not run it verbatim if `some_command` is unverified, because `>` creates/overwrites the file.

### Exercise F — A Background Command Group

```bash
(
  printf 'A\n'
  sleep 1
  printf 'B\n'
) &
pid=$!

printf 'Caller\n'
wait "$pid"
```

Distinguish the guaranteed order **A before B** inside the group from the possible interleaving between **Caller** and the group's output. If the group performs `cd` or modifies variables, does the calling shell change?

### Exercise G — `wait` Without Arguments

A script runs three background jobs; the second returns an error while the other two return `0`. Why is **calling `wait` without parameters and then printing "all succeeded"** an insufficient check? Write pseudocode storing three separate PIDs and collecting three separate statuses.

### Exercise H — `nohup` and `disown`

Someone needs to run a long computation after disconnecting from the terminal. Explain why `command &` is not enough to guarantee survival after logout. Which **parts** of the problem do `nohup`, stdin/stdout/stderr redirection, and `disown` solve? Why does a long-lived service still need a manager/scheduler when restarts, health checks, and policy-based log retention are required?

### Exercise I — PowerShell `Start-Job` and `Start-Process`

Write a PowerShell job using `Start-Job -ScriptBlock`, followed by `Wait-Job`, `Receive-Job`, `Remove-Job`. Compare it with `Start-Process -PassThru -Wait` and `ExitCode`. Why does `Job.State='Completed'` not necessarily prove an inner native process had no business error?

### Exercise J — CMD `start`

In CMD:

```bat
echo One & echo Two
start "" /wait cmd /d /c "exit /b 7"
echo RC=%ERRORLEVEL%
```

Why does `&` on the first line **not** mean background execution? What is `""` in `start ""` used for? How do `/b` and `/wait` differ in effect, and why is checking the status of an asynchronous `start` not equivalent to checking the child's exit code?

### Exercise K — Designing a CI Pipeline With Two Jobs

A CI job needs to run **two independent test suites** in parallel, save output into **two separate log files**, and report success only when **both statuses are `0`**. Describe:

- How each test command is launched with `&`, appropriate log redirection, and stdin.
- When the PIDs are recorded.
- Where `wait` is called, statuses are collected, and an intentional summary is printed.
- If one job fails, whether to wait for the other or stop actively; who owns cleanup?
- How to bound CPU/memory and protect logs from containing secrets.

**Target outcome:** Learners distinguish **foreground/background**, **job/PID/process group**, use `&` and `wait` to run and confirm asynchronous work, use `jobs`/`fg`/`bg` in the proper interactive context, manage stdin/stdout/stderr and signals, understand the limits of `nohup`/`disown`, and avoid confusing Bash job management mechanisms with PowerShell or CMD.
