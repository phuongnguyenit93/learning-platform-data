# Waiting for Tasks and Collecting Exit Status

When a shell launches work in the background, control normally returns to the prompt or script **before the work finishes**. The moment "the command has been launched" is not equivalent to "the command has completed," and certainly does not guarantee success. To build reliable automation, operators must know **what entity they are waiting on**, **where status is collected from**, and **which contract determines the outcome**.

In **Bash**, the essential tools are `&`, `$!`, `wait`, `$?`, the job table, and exit status mechanics. In **PowerShell**, you must distinguish two different models: **PowerShell background jobs** with `Start-Job`, `Wait-Job`, and `Receive-Job`; and **operating system processes** with `Start-Process -PassThru`, `WaitForExit()`, and `ExitCode`. Both support waiting, yet their status objects and result-retrieval mechanisms are not equivalent.

This lesson belongs to the **Processes and Jobs** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, process control, and distinguishing Bash from PowerShell for safe, testable automation.

**After this lesson, you can:**

- Explain the differences among a process, a job, a backgrounded task, and a pipeline.
- Launch two Bash tasks in parallel, save the exact PIDs, wait for each task, and collect the exact exit status.
- Understand why `wait` without arguments, `$?`, `jobs`, and `$!` have distinct scopes and limits.
- Use `wait -n` with version checks when processing whichever task finishes first.
- Combine `pipefail`, `PIPESTATUS`, stderr, and exit codes so pipeline errors are never dropped.
- Run and wait for PowerShell jobs, collect data/error streams, and distinguish `Completed` from "business-level success."
- Wait on native processes, retrieve exit codes, and handle timeouts safely.
- Design cleanup, cancellation, logging, and failure policies for CI scripts.
- Self-test edge cases: "no data," "unable to wait," and "task finished running yet reported an error."

## 1. Four Questions That Must Be Kept Separate

An asynchronous workflow must answer at least four questions:

| Question | Example | Signal to Observe |
| --- | --- | --- |
| **Did it launch?** | Did the shell create the process/job? | PID/job object or launch error |
| **Did it finish?** | Is the work still running? | `wait`, `Wait-Job`, `WaitForExit()` |
| **How did it finish?** | Code 0, 2, signal, exception? | Exit status, `ExitCode`, job state/error record |
| **Is the result valid?** | Are the expected files complete for downstream steps? | Output inspection, schema, and business criteria |

For example, a JSON-writing task can exit with code `0` yet emit JSON missing required fields due to a logic bug. Conversely, a search tool returning code `1` may mean "no matches found" under **that tool's own contract**, not necessarily a system failure.

**Never treat a task "no longer running" as proof of success.**

## 2. Process, Job, and Pipeline Are Not Synonymous

~~~text
Orchestrating shell / script
         |
         +-- Foreground command ---------------> finishes before returning control
         |
         +-- Background child process (Bash &) ----+
         |                                         |
         +-- Background child process (Bash &) ----+--> wait for each child
         |
         +-- PowerShell Start-Job --> Job object --> Wait-Job --> Receive-Job
         |
         +-- PowerShell Start-Process --> Process object --> WaitForExit --> ExitCode
~~~

A **process** is an OS-managed execution entity with identifiers such as a PID, permissions, and its own lifecycle. A **Bash job** is a shell-tracked unit that may consist of one process or a multi-process pipeline. A **PowerShell job** is a task-management object in PowerShell's job engine; a job may run out-of-process or use another model depending on the command/provider.

A **pipeline** is a chain of commands linked by data streams. The overall pipeline status and individual stage statuses can differ; hence a background pipeline must be evaluated under **pipeline rules**, not solely one command's PID.

The terms "background," "asynchronous," and "parallel" are not identical either. Running in the background means the caller does not wait immediately at launch; having two background jobs does not guarantee both are scheduled in parallel in every environment.

## 3. Bash: Foreground and Background With `&`

Running in the foreground:

~~~bash
sleep 2
printf 'Sleep finished\n'
~~~

The shell normally waits for `sleep` to finish before running `printf`.

Running in the background:

~~~bash
sleep 2 &
printf 'Caller continues immediately\n'
~~~

The `&` character is a **Bash control operator**, not part of the `sleep` command name. The shell launches the background work and can immediately execute the next statement before `sleep` finishes.

Inside a script, a task with an explicit exit code:

~~~bash
(
    sleep 1
    exit 7
) &

pid=$!
printf 'Started child PID=%s\n' "$pid"
~~~

Bash's `$!` reflects the PID associated with the **most recently launched background job** in that context. If you start another background job before saving it, you will lose the PID you needed to wait on.

### 3.1. Why Use a Subshell `(...)` for Examples?

~~~bash
(
    printf 'Worker running\n'
    sleep 1
    exit 7
) &
~~~

Grouping with `(...)` creates a subshell environment, allowing multiple statements to run as a single background job and explicitly pick a final exit code. Variables modified inside the subshell normally do not propagate back to the parent shell; to exchange data, use stdout, files, pipes, or an explicit IPC mechanism.

**Do not place `exit 7` outside `(...)` if practicing in an interactive shell**, as `exit` in the current shell will close your session.

### 3.2. Save the PID Immediately After Launch

~~~bash
(sleep 1; exit 0) &
first_pid=$!

(sleep 2; exit 4) &
second_pid=$!

printf 'first=%s second=%s\n' "$first_pid" "$second_pid"
~~~

Each PID is saved immediately after its `&`. Never use `ps | grep` to guess a PID from a command name when `$!` is available; multiple processes can match the command line, PIDs can be reused, and grep can match inaccurately.

## 4. Bash: `wait PID` and Capturing Status Immediately

To wait for a child:

~~~bash
(sleep 1; exit 7) &
pid=$!

if wait "$pid"; then
    printf 'Child succeeded\n'
else
    status=$?
    printf 'Child failed: exit status=%s\n' "$status" >&2
fi
~~~

`wait "$pid"` waits on the corresponding child/job tracked by the **calling shell** and returns the exit status Bash collects. The value is not "what the child printed to stdout"; it is the **completion status**.

Distinguish:

- `0` is conventionally success.
- Non-zero indicates an abnormal or non-success outcome; exact meaning is defined by the program.
- Signal-related values are typically represented above 128 in Bash, though you should not hardcode the meaning of all numbers without knowing the platform.
- A PID that is not a child the shell can wait on, or an invalid job specifier, may cause `wait` itself to return non-zero rather than collecting the intended task's status.

### 4.1. Save Status Before Running Another Command

~~~bash
(sleep 1; exit 7) &
pid=$!

wait "$pid"
status=$?

printf 'Exit status was %s\n' "$status"
~~~

If you run `printf` **before** `status=$?`, `$?` will already reflect `printf`'s status, not `wait`'s.

An easy-to-make mistake:

~~~bash
# Wrong if the goal is preserving the original status code:
# if ! wait "$pid"; then
#     status=$?
# fi
~~~

The `!` operator negates the logical exit status for testing. Inside the `then` branch, `$?` can be `0` from the negated expression, **not the original non-zero code**. The `if wait ...; then ... else status=$?; fi` pattern preserves the original code.

### 4.2. `wait` Cannot Wait on Arbitrary PIDs

Shell `wait` is designed for **child processes/jobs managed by that shell**. You cannot take an arbitrary PID from a log file, SSH session, or `ps` and assume `wait "$pid"` will retrieve its exit code.

When waiting on a **non-child process**, process-monitoring tools can detect when it disappears, yet disappearance tells you only that it is no longer present; normally you **cannot recover the exit status of an unrelated process** from its PID alone. System design must ensure the original parent or supervisor collects and publishes status.

## 5. Bash: Waiting on Multiple Children and Aggregating Results

Example running two independent background tasks:

~~~bash
#!/usr/bin/env bash

(sleep 1; exit 0) &
pid_a=$!

(sleep 2; exit 5) &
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

printf 'Task A status=%s\n' "$status_a"
printf 'Task B status=%s\n' "$status_b"

if (( status_a != 0 || status_b != 0 )); then
    printf 'At least one task failed\n' >&2
    exit 1
fi
~~~

Both tasks are launched **before** the script waits on `pid_a`, so execution can overlap. Even if `pid_b` finishes early while the script is still waiting on `pid_a`, Bash retains exit status information per job/child rules for waitable PIDs.

**Contract of this example:** overall work succeeds only if **both A and B return 0**. If either fails, the orchestrating script returns `1`. Some systems need to preserve the first failing exit code rather than a generic `1`; document that in your CLI contract.

### 5.1. Why Is `wait` Without Arguments Insufficient?

~~~bash
(sleep 1; exit 3) &
(sleep 1; exit 4) &

wait
printf 'wait-without-args returned %s\n' "$?"
~~~

In Bash, `wait` **without a PID/job ID** waits for all shell-tracked background jobs per its rules, yet can return `0` upon completion without **aggregating individual failure codes**. Therefore, never write `wait; echo success` to conclude both tasks succeeded.

**To aggregate errors, save each PID and `wait` on each task individually.**

### 5.2. Do Not `wait` on the Same PID Multiple Times Expecting the Same Code

Once a child's status has been consumed or is no longer retained by the shell, a subsequent `wait` for the same PID may not return the original exit code as intended. The safe pattern is **wait once, store status in a variable**, and reuse that variable in later steps.

## 6. Bash: Job ID, `jobs`, and Interactive Job Control

In an interactive Bash shell with **job control**, users may see output like:

~~~text
[1] 12345
[2] 12346
~~~

`[1]` is the **job number** displayed by the shell; `12345` is typically an associated PID. One job can include multiple processes in a pipeline, so a job number is not synonymous with an arbitrary PID.

Common commands:

~~~bash
jobs
jobs -l
jobs -p
~~~

- `jobs` reports jobs managed by the **current shell**.
- `jobs -l` can display PIDs as well.
- `jobs -p` prints PID info in a supported format; it is not a tool to list all OS processes.
- In interactive sessions, `fg` and `bg` transition eligible jobs between foreground and background.

Example in interactive Bash with job control:

~~~bash
sleep 5 &
jobs
wait %1
~~~

`%1` is a **jobspec** belonging to the current shell's job table, not numeric PID string `1`. In non-interactive scripts, job control is usually **not enabled in the same way as interactive shells**, and jobspec behavior may differ; using **PIDs saved in variables** is clearer and more reliable.

### 6.1. `jobs` Does Not Replace `wait`

`jobs` can show `Running` or `Done`, yet provides no contract stating "what status each task returned" to an orchestrator. `wait` is the tool for retrieving status; once you lose waitability because the job belongs to another shell, you cannot recover the original status from `jobs` no longer listing it.

### 6.2. Terminal Exit and Background Jobs

A background child does not automatically survive every case of terminal closure, the shell receiving SIGHUP, or an SSH session ending. `nohup`, `disown`, `setsid`, `tmux`, and service managers serve different purposes; **none guarantee you can call `wait` in a new shell to retrieve an old child's exit code**.

To ensure durable execution and status after logout, use an appropriate supervisor/scheduler (systemd, job scheduler, CI runner, container orchestrator, or task management service) alongside durable storage for **IDs, statuses, and logs**.

## 7. Bash: `wait -n` and "Which Task Finished First?"

Modern Bash supports `wait -n` to wait for the **next** child/job to finish rather than always waiting on a specific PID in launch order:

~~~bash
(sleep 1; exit 3) &
pid_a=$!

(sleep 2; exit 0) &
pid_b=$!

# Wait for the next task to finish.
if wait -n "$pid_a" "$pid_b"; then
    printf 'One task completed successfully\n'
else
    status=$?
    printf 'One task completed with status %s\n' "$status" >&2
fi
~~~

`wait -n` is helpful for worker pools, with important caveats:

- It is a **Bash extension**, not required POSIX `sh` syntax.
- It selects one of the waitable jobs/children; if no eligible job exists, Bash may return a status indicating nothing could be waited on (often `127`).
- Certain versions/conditions consider only **currently running** children as candidates for `wait -n`, so if children already finished before the call, do not assume it acts like a durable queue of unread completions.
- `wait -n` alone returns the **status** of the completed task; identifying **which task** completed requires additional ID tracking.

Bash 5.1+ adds `wait -p variable` to store the waited job/PID identifier in a variable. When using it, verify the target Bash version, initialize the variable to a known state beforehand, and handle the case where no job was waited on.

For a **small known set of tasks**, separate `wait "$pid_a"` and `wait "$pid_b"` calls remain simpler, easier to test, and less version-dependent.

## 8. Bash: Waiting on Pipelines and Understanding Per-Stage Exit Status

A pipeline can contain multiple processes:

~~~bash
printf 'a\nb\n' | grep 'a' | wc -l
~~~

In Bash, by default a pipeline's exit status is that of the **last command**. If an earlier command fails while the last command returns `0`, the script may mistakenly think the pipeline succeeded.

### 8.1. `set -o pipefail`

~~~bash
set -o pipefail

if printf 'a\n' | grep 'not-found' | wc -l; then
    printf 'Pipeline status is zero\n'
else
    status=$?
    printf 'Pipeline status=%s\n' "$status" >&2
fi
~~~

With `pipefail`, a pipeline returns `0` when every command returns `0`; if any return non-zero, Bash normally reports the **rightmost failing command's** status. That does not automatically reveal which other commands failed when multiple stages fail.

**Note:** `grep` returns `1` on no match under its standard contract. If "no matches" is normal, do not apply a blanket "any non-zero is a fatal infrastructure error" policy without considering program semantics.

### 8.2. `PIPESTATUS`: Capture Individual Statuses Immediately

Bash provides the special `PIPESTATUS` array storing the statuses of commands in the most recent **foreground pipeline**:

~~~bash
printf 'a\nb\n' | grep 'not-found' | wc -l

# Must capture immediately, before running any other command.
statuses=("$${PIPESTATUS[@]}")

printf 'printf=%s grep=%s wc=%s\n' \
    "${statuses[0]}" "${statuses[1]}" "${statuses[2]}"
~~~

The array assignment `statuses=("${PIPESTATUS[@]}")` copies each stage's status before the next statement overwrites `PIPESTATUS`. This is Bash array syntax; strict POSIX `sh` does not guarantee support.

When a pipeline runs in the **background**, `$!` and `wait` on the background job do not automatically expose each child process's `PIPESTATUS` array to the parent. If per-stage statuses of a background pipeline are required, run a **Bash wrapper** inside the child to capture statuses and emit a separate report, or split into separate tasks with separate PIDs.

### 8.3. What to Do About "False-Success" Pipelines?

~~~bash
# Contract: every stage of the pipeline must succeed.
set -o pipefail

if producer | transformer | consumer; then
    printf 'Pipeline completed\n'
else
    status=$?
    printf 'Pipeline failed: %s\n' "$status" >&2
fi
~~~

`producer`, `transformer`, and `consumer` are illustrative names only; replace them with real tools. If a consumer exits early on purpose (`head` is a classic example), the producer can receive SIGPIPE and exit non-zero—that condition must be classified per contract rather than blindly treating any signal-related status as an "infrastructure error."

## 9. Bash: Signal Errors, Stops, Termination, and 128+ Codes

On Unix-like systems, a process can stop due to a signal such as `SIGINT` or `SIGTERM` instead of calling `exit N`. In Bash, the observed status typically follows the **128 + signal number** convention for processes terminated by a signal; for example, `130` commonly corresponds to SIGINT and `143` commonly corresponds to SIGTERM on systems with those signal numbers.

**Do not treat this convention as an invariant API across every shell/OS**: encodings and signal numbers can vary. An application can also explicitly call `exit 130`, so seeing `130` does not always prove a signal was delivered.

Example simulating a non-success status without sending a signal:

~~~bash
(
    printf 'Task simulated a cancellation\n' >&2
    exit 130
) &
pid=$!

if wait "$pid"; then
    printf 'Success\n'
else
    status=$?
    printf 'Task nonzero status=%s\n' "$status" >&2
fi
~~~

This process **intentionally calls exit 130**, rather than sending SIGINT. The aim is to practice capturing and interpreting status without accidentally interrupting user processes.

### 9.1. "Stopped" Is Not "Exited"

In an interactive shell with job control, a job can enter **stopped/suspended** state after a stop signal, while the process has not exited. Such a job does not yet have a final **exit code**.

Bash provides `wait` options related to state transitions (e.g., `-f` when job control is on). If a task requires the result **after the process actually terminates**, specify the target state properly and test under your Bash version/job-control mode. In non-interactive scripts, it is usually simpler to let children run to exit and call `wait "$pid"`.

## 10. Bash: `trap`, Cleanup, and Cancellation Limitations

A script orchestrating multiple children may need to handle stop signals. Cleanup must **target only children launched and managed by the script itself**, rather than searching by command name and signaling every matching process.

Ownership-safe structural template:

~~~bash
#!/usr/bin/env bash

child_pids=()

cleanup() {
    # Perform script-specific cleanup here.
    # Stopping children with kill requires a clear policy on ownership,
    # graceful shutdown windows, and signal escalation.
    :
}

on_interrupt() {
    printf 'Interrupted; stopping coordinator\n' >&2
    exit 130
}

trap cleanup EXIT
trap on_interrupt INT

(sleep 1; exit 0) &
child_pids+=("$!")

(sleep 2; exit 0) &
child_pids+=("$!")

failed=0
for pid in "${child_pids[@]}"; do
    if wait "$pid"; then
        :
    else
        failed=1
    fi
done

exit "$failed"
~~~

The simulated tasks only use `sleep` and `exit`, writing or deleting no data. In production systems, registering a trap does not automatically guarantee every child stops or every resource is restored.

**Limitations to know:**

- `SIGKILL` cannot be trapped for cleanup; neither can host power loss.
- When a parent is interrupted, some children may keep running depending on process group/session and signal type.
- Sending `kill -TERM "$pid"` is valid only after verifying it is an owned child; PIDs can be reused after a child exits.
- `trap ... EXIT` cleans up coordinator resources; it does not automatically roll back output a child already wrote.
- When multiple processes live in a pipeline/job group, managing individual PIDs differs from managing the whole process group.
- Under `set -e`, an unguarded `wait` returning non-zero can abort the script before remaining children are processed; use `if wait ...; then ... else ... fi`.

### 10.1. `kill -0` Does Not Reap Exit Codes

~~~bash
# Use only for the PID of a recorded child.
if kill -0 "$pid" 2>/dev/null; then
    printf 'PID may exist and be signalable\n'
fi
~~~

`kill -0` generally tests existence and signaling permission, **does not wait for the child**, and **does not collect an exit code**. It can also match a zombie or a reused PID. Therefore, never use `kill -0` polling loops instead of `wait` when you have authority to wait on the child.

## 11. Timeouts: Wait Expiration Does Not Mean Termination

There are three distinct policies:

1. **Wait indefinitely** until the child completes.
2. **Stop waiting after a time limit**, letting the child keep running.
3. **Request stopping the child upon expiration**, then wait for cancellation to finish.

Never lump all three under a single `timeout` label without specifying post-expiration behavior.

### 11.1. GNU `timeout`: Convenient, Yet Exit Status Must Be Understood

On systems with GNU coreutils `timeout`:

~~~bash
# Runs sleep only; touches no files.
timeout 2s sleep 5
status=$?

printf 'timeout wrapper status=%s\n' "$status"
~~~

Under standard GNU `timeout` configuration, code `124` indicates the time limit expired and the wrapper handled the timeout; distinct codes exist for command-invocation errors, wrapper failures, or signal/kill cases. Options like `--preserve-status` alter how status is returned. This command is not identical in features/defaults across all macOS/BSD or minimal POSIX `sh` setups.

If your timeout policy requires **not stopping the child**, do not apply `timeout` without understanding what signals it sends and whether stopping suits the workload. For a process writing data, forced cancellation can leave incomplete output.

### 11.2. Timeouts Must Be Reported Distinctly From Business Failures

Contract example:

| Scenario | Recommended Orchestrator Report |
| --- | --- |
| Child returns 0 within limit | Succeeded |
| Child returns non-zero within limit | Failed with exit code |
| Coordinator wait timed out, child still running | Timed out / final status unknown |
| Cancellation requested, child has not stopped | Cancellation pending |
| Child canceled and reaped | Cancelled with recorded final status |

Never write "job failed with code 124" if you do not know whether `124` came from a timeout wrapper or the target program itself. Record the **status source** (process, wrapper, scheduler, job engine) when investigation matters.

## 12. Bash: stdout, stderr, and Status Are Three Independent Signals

A child can emit both data output and diagnostics:

~~~bash
(
    printf 'DATA: 2 records\n'
    printf 'WARN: fallback enabled\n' >&2
    exit 0
) &
pid=$!

if wait "$pid"; then
    printf 'Child exited 0\n'
else
    status=$?
    printf 'Child exited %s\n' "$status" >&2
fi
~~~

Reading output shows **what the child printed**, while `wait` shows **how the child exited**. A program can write warnings to stderr and still succeed; conversely, a program can exit non-zero with nothing on stderr.

When multiple background children share stdout, lines from different tasks can **interleave or arrive out of order**, especially with long outputs or multiple writes. Share stdout among children only when the downstream contract tolerates interleaving.

### 12.1. Collecting Output Per Child

In real workflows, direct each child to its own temporary file or pipe and wait for completion before reading. Example:

~~~bash
log_a=$(mktemp) || exit 1
log_b=$(mktemp) || {
    rm -f -- "$log_a"
    exit 1
}

cleanup_logs() {
    rm -f -- "$log_a" "$log_b"
}
trap cleanup_logs EXIT

(
    printf 'A: completed\n'
    exit 0
) >"$log_a" 2>&1 &
pid_a=$!

(
    printf 'B: failed intentionally\n'
    exit 6
) >"$log_b" 2>&1 &
pid_b=$!

if wait "$pid_a"; then status_a=0; else status_a=$?; fi
if wait "$pid_b"; then status_b=0; else status_b=$?; fi

printf 'Task A output:\n'
cat -- "$log_a"
printf 'Task B output:\n'
cat -- "$log_b"

printf 'A=%d B=%d\n' "$status_a" "$status_b"
~~~

Both temp files are created via `mktemp` to avoid fixed names; `trap` removes only the files created by this example. `2>&1` **merges stderr into each child's stdout** inside its own log file. When Error and Success streams must stay separate, use two separate files per child.

**Note:** This example illustrates status and log collection, not a complete logging protocol. Temp files can hold sensitive data; set appropriate permissions and temp directories. `cat` after waiting can also fail; strict workflows should check log read/write errors too.

## 13. Bash: Never Lose Status When Handling Jobs in Groups

Several error-prone patterns:

~~~bash
# A. Does not aggregate per-job errors:
# job_a &
# job_b &
# wait
# echo "Everything succeeded"

# B. Reads output file before waiting on child:
# producer > report.json &
# cat report.json

# C. Fails to keep each PID:
# job_a & job_b &
# pid=$!    # Stores only the most recent job's info.

# D. Negates status then reads $?:
# if ! wait "$pid"; then
#     status=$?  # No longer the original non-zero code.
# fi
~~~

Correct principle:

~~~bash
job_a & pid_a=$!
job_b & pid_b=$!

if wait "$pid_a"; then a=0; else a=$?; fi
if wait "$pid_b"; then b=0; else b=$?; fi

if (( a == 0 && b == 0 )); then
    printf 'All children exited zero\n'
else
    printf 'Some children failed: A=%s B=%s\n' "$a" "$b" >&2
fi
~~~

`job_a` and `job_b` in the final example are **application-defined functions/commands**, not built-in commands. In production, invoke them only after verifying function names, inputs, permissions, and side effects.

### 13.1. Coordinator Exit Code Must Follow a Contract

A coordinator may choose to:

- Return `0` if all tasks return `0`.
- Return `1` if one or more tasks fail.
- Return the **first** error code so the caller can classify the cause.
- Return dedicated codes for timeout/cancelled.
- Emit a structured report containing `job_id`, `exit_code`, `completed`, and `error` alongside an aggregate exit code.

No single option fits every system; the key rule is **never silently treat a failure as success**.

## 14. PowerShell: `Start-Job` Creates a Background Job

PowerShell includes a **job engine** to run a script block asynchronously:

~~~powershell
$job = Start-Job -Name 'sample' -ScriptBlock {
    Start-Sleep -Seconds 2
    [pscustomobject]@{
        Task   = 'sample'
        Count  = 3
        Status = 'ready'
    }
}

$job
~~~

`Start-Job` returns a **job object** before the script block is guaranteed to have finished. The job object exposes `Id`, `Name`, `State`, `HasMoreData`, and related properties.

**Job ID differs from PID.** `$job.Id` is a PowerShell job identifier, not an OS process ID; never guess and pass `$job.Id` to `Stop-Process -Id` or `kill -9 $job.Id`.

Standard jobs created by `Start-Job` typically run in a background PowerShell process; other job types (thread jobs, remote jobs, or module jobs) have distinct execution models.

### 14.1. Waiting on a Job and Receiving Output

~~~powershell
$finished = Wait-Job -Job $job

"Job state: $($finished.State)"

$data = Receive-Job -Job $job
$data

Remove-Job -Job $job
~~~

`Wait-Job` waits for the job to reach a terminal state and returns the **job object**, not the business payload directly. `Receive-Job` retrieves the stored data and stream records.

By default, `Receive-Job` **consumes** the received records. If you need to read them again, use `-Keep` as covered below; do not assume calling it twice returns two independent copies by default.

`Remove-Job -Job $job` deletes only **the job created by this example**. Never run `Get-Job | Remove-Job -Force` in a shared shell session: it can delete someone else's active work.

## 15. PowerShell: `State` Differs From Business Status

Possible states depending on job type:

| State | General Meaning | Sufficient to Conclude Success? |
| --- | --- | --- |
| `NotStarted` | Not started yet | Not yet |
| `Running` | Running | Not yet |
| `Completed` | Job engine recorded completion | Uncertain: may have non-terminating errors or invalid data |
| `Failed` | Terminating error or engine-recorded failure | No; inspect errors |
| `Stopped` | Stopped | No |
| `Blocked`/`Suspended` | Paused/waiting per job type | Not completed |

Some remote/custom jobs introduce additional states. Do not assume all states behave identically across every PowerShell job implementation.

### 15.1. `Completed` Can Still Contain `Write-Error`

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Error 'An optional input failed'
    [pscustomobject]@{ Processed = 2; Skipped = 1 }
}

Wait-Job -Job $job | Out-Null

"State: $($job.State)"

$jobErrors = @()
$data = @(Receive-Job -Job $job -ErrorAction Continue `
    -ErrorVariable jobErrors)

"Errors observed: $($jobErrors.Count)"
$data

Remove-Job -Job $job
~~~

`Write-Error` normally produces a **non-terminating error**. The script block can keep running and the job can finish as `Completed` while holding an ErrorRecord. If business rules require every input to succeed, **checking `State -eq 'Completed'` alone is insufficient**.

`-ErrorAction Continue` on `Receive-Job` controls how the caller receives/displays errors, **not retroactively how the job ran**.

### 15.2. `Failed` Should Be Investigated With `Receive-Job`

~~~powershell
$job = Start-Job -ScriptBlock {
    throw 'Required input was missing'
}

Wait-Job -Job $job | Out-Null

"State: $($job.State)"

Receive-Job -Job $job -ErrorAction Continue

Remove-Job -Job $job
~~~

`throw` raises a terminating error. Standard `Start-Job` jobs normally transition to `Failed`; error details are emitted upon `Receive-Job` and can be captured as ErrorRecords.

Do not classify errors merely by parsing red console text. For automation, inspect exception, category, error ID, and the task's contract status.

### 15.3. `HasMoreData` Is Not a Success Flag

`HasMoreData` indicates whether the job still has buffered output/stream records to receive; it **does not tell whether the task succeeded or failed**. A valid job can complete with no output; a failed job can still have emitted records before failing.

## 16. PowerShell: Waiting on Multiple Jobs and Aggregating Results

~~~powershell
$jobs = @(
    Start-Job -Name 'alpha' -ScriptBlock {
        Start-Sleep -Seconds 1
        [pscustomobject]@{ Task = 'alpha'; Passed = $true }
    }

    Start-Job -Name 'beta' -ScriptBlock {
        Start-Sleep -Seconds 2
        [pscustomobject]@{ Task = 'beta'; Passed = $true }
    }
)

Wait-Job -Job $jobs | Out-Null

$allPassed = $true

foreach ($job in $jobs) {
    if ($job.State -ne 'Completed') {
        $allPassed = $false
    }

    $received = @(Receive-Job -Job $job -ErrorAction Continue)

    foreach ($item in $received) {
        if (-not $item.Passed) {
            $allPassed = $false
        }
    }
}

Remove-Job -Job $jobs
"All business checks passed: $allPassed"
~~~

Both jobs are created before `Wait-Job`, so they can run concurrently. `Wait-Job -Job $jobs` waits for **all supplied jobs** to reach an appropriate terminal state. The script then checks each `State` and business `Passed` property.

**What to add in real systems:** if the second `Start-Job` fails before creating a job, `$jobs` will be missing an element. Use `-ErrorAction Stop` on job creation where supported, verify the number of created jobs, and clean up any already-created jobs on launch failure.

### 16.1. Waiting for Any Job to Finish First

`Wait-Job` supports `-Any` in supporting environments:

~~~powershell
# $jobs is a list of jobs owned by the script.
$firstFinished = Wait-Job -Job $jobs -Any

"First finished job: $($firstFinished.Name)"
~~~

When processing the remaining jobs afterward, avoid double-counting or double-receiving the first job. For a small batch without early-result needs, waiting for all and iterating each job is usually simpler.

## 17. PowerShell: `Wait-Job -Timeout` Does Not Automatically Cancel the Job

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 5
    'finished'
}

# Timeout is in seconds; stops waiting early if the job is not done yet.
Wait-Job -Job $job -Timeout 1 | Out-Null

if ($job.State -eq 'Running') {
    Write-Warning 'Wait expired; job is still running'
}

# Example explicitly waits again before receiving output.
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

`Wait-Job -Timeout` bounds **wait duration**, not automatically stopping the job. To wait to completion, call `Wait-Job` again; to cancel, apply an explicit policy to jobs owned by the script.

- **`Stop-Job`:** requests stopping the job; does not automatically delete metadata/output.
- **`Remove-Job`:** removes the job from management after proper lifecycle handling.
- **`Stopped`:** must not be treated as `Completed successfully`.
- Remote/thread/custom jobs may differ in stop and cleanup behavior.

Never run `Get-Job | Stop-Job` on a shared session because it can interrupt other users' work.

## 18. PowerShell: `Receive-Job`, `-Keep`, and Partial Output

A job can emit both Success data and diagnostic streams:

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Output 'DATA'
    Write-Warning 'Using fallback'
    Write-Information 'Job started' -InformationAction Continue
    Write-Verbose 'Diagnostic detail' -Verbose
}

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

`Receive-Job` replays data and diagnostics through their respective PowerShell streams. Do not treat everything shown on the terminal as **Success objects**. For JSON/CSV output, keep error/warning/verbose streams out of the primary data stream.

### 18.1. `-Keep` Does Not Mean "Receive Only New Records"

~~~powershell
$job = Start-Job -ScriptBlock { 10; 20 }
Wait-Job -Job $job | Out-Null

$first = @(Receive-Job -Job $job -Keep)
$second = @(Receive-Job -Job $job -Keep)

"First count: $($first.Count)"
"Second count: $($second.Count)"

Remove-Job -Job $job
~~~

`-Keep` retains already-received records so they can be inspected again. Consequently, subsequent calls can return **the same old records**; never accumulate them across calls without deduplicating. Do not use `HasMoreData` as a pass/fail flag; it mainly reflects whether unread data remains.

### 18.2. Receiving Early Output Does Not Mean the Job Finished

~~~powershell
$job = Start-Job -ScriptBlock {
    'Early'
    Start-Sleep -Seconds 3
    'Final'
}

# May receive only currently buffered output.
Receive-Job -Job $job

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

If a task requires complete output, publish results only after verifying **the job finished and the data satisfies the contract**, not right after seeing `Early`.

## 19. PowerShell: Caller Variables and Functions Are Not Shared Automatically

`Start-Job` normally executes in a separate environment. Do not assume it sees the same variables/functions as the caller; pass input explicitly:

~~~powershell
$label = 'inventory'
$count = 4

$job = Start-Job -ScriptBlock {
    param([string] $TaskName, [int] $ItemCount)

    [pscustomobject]@{
        Task  = $TaskName
        Count = $ItemCount
    }
} -ArgumentList $label, $count

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

Out-of-process jobs can **serialize and deserialize** data. A `FileInfo`, process object, or custom object returned by `Receive-Job` does not necessarily retain the same methods, live handles, or reference identity it had inside the worker. Other job types (thread/remote) have different sharing or transfer semantics; verify per job type.

Where `$using:variable` is supported, that reference likewise **does not guarantee live two-way variable synchronization** across processes.

### 19.1. Jobs Do Not Persist Across New Login Sessions Automatically

Local `Start-Job` jobs are normally tied to the managing session/host. Never close the terminal expecting `Get-Job` in a new session to find old jobs/output.

For tasks spanning multiple sessions, use a scheduler, system service, or orchestrator with durable storage for **task IDs, logs, and status**. Some remote jobs support reconnection, which is not default behavior for local `Start-Job`.

## 20. PowerShell: `Completed` Differs From `Passed`

~~~powershell
$job = Start-Job -ScriptBlock {
    [pscustomobject]@{
        Task     = 'validate-sample'
        Passed   = $false
        Problems = 2
    }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job

if ($job.State -ne 'Completed') {
    Write-Error "Job did not complete: $($job.State)"
}
elseif (-not $result.Passed) {
    Write-Error "Validation failed: $($result.Problems) problems"
}
else {
    'Validation passed'
}

Remove-Job -Job $job
~~~

`State` belongs to the job engine, whereas `Passed` is the **business result**. `Completed` can occur alongside `Passed = $false`. When an orchestrating script must fail CI, `Write-Error` alone is normally non-terminating; rethrow or set a non-zero exit code at the script/process boundary per policy.

## 21. PowerShell: `Start-Process` Returns a Process Object, Not a Job

When you need to run a **native executable** and capture its **numeric exit code**, use `Start-Process -PassThru` or an appropriate process API.

Example running a child PowerShell process returning code 7, assuming executable `pwsh` exists:

~~~powershell
$exe = (Get-Command pwsh -CommandType Application `
    -ErrorAction Stop).Source

$process = Start-Process -FilePath $exe `
    -ArgumentList @('-NoProfile', '-Command', 'exit 7') `
    -Wait -PassThru

$exitCode = $process.ExitCode

if ($exitCode -ne 0) {
    Write-Warning "Native process exited with code $exitCode"
}
~~~

`Start-Process -Wait` waits for the process per cmdlet semantics. `-PassThru` returns `System.Diagnostics.Process` so you can read `ExitCode`. **Never use `$LASTEXITCODE` from an earlier native command** to judge `Start-Process` results.

On Windows PowerShell 5.1, you can use `powershell.exe` instead of `pwsh`. `-ArgumentList` passing and complex argument quoting can vary by version, platform, and target executable; verify the argv the real program receives.

### 21.1. Launch First, Wait Later

~~~powershell
$process = Start-Process -FilePath $exe `
    -ArgumentList @('-NoProfile', '-Command', 'exit 0') `
    -PassThru

$process.WaitForExit()
$code = $process.ExitCode

"Native process status: $code"
~~~

`WaitForExit()` waits on a **Process object** and does not accept PowerShell jobs. Read `ExitCode` only after the process has actually exited.

### 21.2. Timeout Is Measured in Milliseconds

~~~powershell
$process = Start-Process -FilePath $exe `
    -ArgumentList @('-NoProfile', '-Command', 'Start-Sleep -Seconds 5') `
    -PassThru

$exited = $process.WaitForExit(1000)

if ($exited) {
    "Exit code: $($process.ExitCode)"
}
else {
    Write-Warning 'Wait expired; process may still be running'
    # The coordinator must decide whether to keep waiting or cancel
    # the exact process the script created and owns.
}
~~~

The overload `WaitForExit(1000)` takes **milliseconds**, unlike `Wait-Job -Timeout 1` which takes **seconds**. It returns a boolean, **not an exit code**. When `$exited` is `$false`, the process may still be running and has no final exit code yet.

Never call `Kill()` unconditionally to "handle timeout": stopping a process requires an ownership policy, handling related children, and avoiding partially written data.

## 22. `Wait-Process`, `Get-Process`, and Limitations in Retrieving Exit Codes

`Wait-Process` can wait on processes by ID/name depending on platform and version:

~~~powershell
# Illustrative pattern; use only with verified PIDs:
# Wait-Process -Id $process.Id -Timeout 5
~~~

However:

- `Wait-Process` **does not return a numeric exit code** for the coordinator to inspect.
- `Get-Process` inspects live processes, yet cannot recover the exit status of an unowned process after it disappears.
- PIDs can be reused; never read a PID from an old log assuming it still refers to the tracked task.
- When you need accurate status for a script-launched process, keep the `Process object` from `Start-Process -PassThru` or an appropriate supervisor interface.

### 22.1. Call Operator `&` and `$LASTEXITCODE`

~~~powershell
& $exe -NoProfile -Command 'exit 7'
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Warning "Direct native call exited $code"
}
~~~

This is a direct native invocation, synchronous under normal PowerShell rules. `$LASTEXITCODE` reflects the exit code of the native executable just called; it is not a universal exit code for cmdlets.

**Syntax difference:** PowerShell `&` at the **start of a call** is the call operator; Bash `&` at the **end of a command** backgrounds the task. Never swap one for the other when porting scripts between shells.

## 23. Wait Command Selection Table by Target Entity

| Task | Bash | PowerShell |
| --- | --- | --- |
| Spawn background child | `command &` | `Start-Process` or `Start-Job` as required |
| Obtain identifier | `$!` | `$process.Id` or `$job.Id` — two different IDs |
| Wait on child/job | `wait "$pid"` | `WaitForExit()` or `Wait-Job` |
| Collect native status | Exit status from `wait` | `ExitCode` on Process object or `$LASTEXITCODE` on direct call |
| Wait for all | `wait` without args (does not aggregate individual errors) | `Wait-Job -Job $jobs` on job collection |
| Receive job data | stdout/stderr/pipe/file per app | `Receive-Job` |
| Verify business outcome | Parse output and status per contract | `State`, ErrorRecord, and data objects like `Passed` |
| Timeout | GNU `timeout` or appropriate supervisor | `Wait-Job -Timeout` or `WaitForExit(ms)` |
| Cancel | Signal/kill scoped process group | `Stop-Job` or policy-controlled process termination |
| Persist across sessions | Supervisor/scheduler and durable logs | Supervisor/scheduler or reconnect-capable job type |

No single API covers both Processes and PowerShell Jobs. **Before waiting, know what entity you are waiting on.** Never use job-table state as a replacement for an executable's exit code, or pass a process PID as a Job ID.

## 24. Complete Bash Example: Two Tasks, Two Exit Codes

This sample runs two simulated workers **without modifying source files**. The coordinator reports success only if both workers return `0`.

~~~bash
#!/usr/bin/env bash
set -u

worker_a() {
    sleep 1
    printf 'A completed\n'
    return 0
}

worker_b() {
    sleep 2
    printf 'B simulated failure\n' >&2
    return 6
}

worker_a &
pid_a=$!

worker_b &
pid_b=$!

if wait "$pid_a"; then
    code_a=0
else
    code_a=$?
fi

if wait "$pid_b"; then
    code_b=0
else
    code_b=$?
fi

printf 'Worker A exit=%s\n' "$code_a"
printf 'Worker B exit=%s\n' "$code_b"

if (( code_a != 0 || code_b != 0 )); then
    printf 'Coordinator: at least one worker failed\n' >&2
    exit 1
fi

printf 'Coordinator: all workers succeeded\n'
exit 0
~~~

**Expected outcome:** A returns `0`, B returns `6`, and the coordinator returns `1`. Both workers launch before waiting so their execution overlaps. stdout/stderr lines from workers can interleave in the terminal; **display ordering is not a data contract**.

### 24.1. Why Not Replace With `wait` Without Arguments?

~~~bash
# Insufficient to conclude all workers succeeded:
# worker_a &
# worker_b &
# wait
# exit $?
~~~

In Bash, `wait` without arguments waits for all jobs yet returns `0` without aggregating B's code `6`. To know which task failed, **store each PID and each task's exit code**.

### 24.2. What Must Be Added for Production?

- Limits on worker count and CPU/RAM/I/O consumption.
- Policies for timeouts, interruption, graceful shutdown, cleanup, and PID ownership.
- Separate stdout/stderr if downstream expects JSON/CSV or reliable logs.
- Handling partial writes, rollback/idempotency if workers write files.
- Never reporting `success` before all mandatory steps finish.
- Persistent storage for task IDs, logs, and results if the session might close before completion.

## 25. Complete PowerShell Example: Two Jobs, Checking Business Results Too

This snippet self-checks **launch**, **job state**, **Error stream**, **record count**, and **Passed**. It uses simulated data only.

~~~powershell
$jobs = @()
$failed = $false

try {
    $jobs += Start-Job -Name 'task-a' -ErrorAction Stop -ScriptBlock {
        Start-Sleep -Seconds 1
        [pscustomobject]@{
            Task   = 'task-a'
            Passed = $true
            Count  = 3
        }
    }

    $jobs += Start-Job -Name 'task-b' -ErrorAction Stop -ScriptBlock {
        Start-Sleep -Seconds 2
        [pscustomobject]@{
            Task   = 'task-b'
            Passed = $false
            Count  = 0
        }
    }

    if ($jobs.Count -ne 2) {
        throw 'Not all jobs were created'
    }

    Wait-Job -Job $jobs | Out-Null

    foreach ($job in $jobs) {
        if ($job.State -ne 'Completed') {
            $failed = $true
        }

        $errorsForJob = @()
        $results = @(Receive-Job -Job $job -ErrorAction Continue `
            -ErrorVariable errorsForJob)

        if ($errorsForJob.Count -gt 0 -or $results.Count -ne 1) {
            $failed = $true
        }
        elseif (-not $results[0].Passed) {
            $failed = $true
        }

        Write-Information `
            "Job=$($job.Name) State=$($job.State) Errors=$($errorsForJob.Count)" `
            -InformationAction Continue
    }
}
catch {
    $failed = $true
    Write-Error "Coordinator failure: $($_.Exception.Message)" `
        -ErrorAction Continue
}
finally {
    # Clean up only jobs created by this script.
    foreach ($job in $jobs) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction Continue
        }
        Remove-Job -Job $job -Force -ErrorAction Continue
    }
}

if ($failed) {
    throw 'At least one task did not pass'
}

'All tasks passed'
~~~

**Expected outcome:** A returns `Passed = $true`, B returns `Passed = $false`. Both may show `State = Completed`, yet the coordinator still throws a terminating error because B's business data failed.

This template uses `throw` after `finally` so callers can handle the error. When run as a script in a **separate PowerShell process** where CI needs a numeric exit code, the entrypoint should explicitly translate the final failure into a non-zero exit code. Avoid placing `exit` deep inside reusable functions or pasting `exit` into an interactive terminal where it would close your session.

**Limitations:** For jobs emitting multiple records, the script needs its own schema/validation logic. If a job transitions to `Failed` after emitting partial records, never treat those partial records as a complete report. For very large job counts, use a worker pool and concurrency limit rather than launching every job simultaneously.

## 26. Standard Result Model for Orchestration Systems

In real systems, a single `"Completed"` string or bare status code is rarely enough for operators to evaluate outcomes.

A status record might contain:

~~~json
{
  "task_id": "inventory-2026-01",
  "started": true,
  "finished": true,
  "engine_state": "Completed",
  "exit_code": 0,
  "business_passed": true,
  "partial_output": false,
  "error_count": 0
}
~~~

This is an **illustrative schema**, not an object returned automatically in this exact format by Bash or PowerShell. Each field has a distinct meaning:

- `started`: whether the orchestrator successfully launched the task.
- `finished`: whether the task reached a terminal state or is still running.
- `engine_state`: job engine/supervisor state name (if applicable).
- `exit_code`: native process exit code, possibly `null` before completion or not applicable for code-less job engines.
- `business_passed`: whether output data satisfies business rules.
- `partial_output`: whether emitted output might be only part of the full result.
- `error_count`: number of errors collected per contract, not necessarily the number of stderr lines printed.

**Do not coerce** PowerShell `Job.State` into a native `exit_code` without an explicit conversion contract. Likewise, exit code `0` from a native process does not itself prove an output file conforms to its schema.

### 26.1. Distinguishing "Unknown" From "Failed"

If the coordinator loses authority to wait on a child or exits before completion, the accurate state may be **Unknown** rather than guessing **Failed** or **Succeeded**. If a timeout merely stops waiting, report **TimedOut/StillRunning** explicitly as appropriate.

Summary status table:

| Launched | Finished | Result Check | Conclusion |
| --- | --- | --- | --- |
| No | No | None | LaunchFailed |
| Yes | No | Incomplete | Running/Pending |
| Yes | Unknown due to lost tracking link | None | Unknown |
| Yes | Yes, non-zero code / job Failed | Has errors | Failed |
| Yes | Yes, code 0 / job Completed | Data fails validation | BusinessFailed |
| Yes | Yes, code 0 / job Completed | Data passes validation | Succeeded |

This schema exists to prevent blurring **execution status** with **data validity**.

## 27. Troubleshooting Common Failures

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Bash prints `Done` even though one worker failed | Only called `wait` without arguments | Save PIDs and `wait` individually to collect each code |
| `$?` is 0 even though preceding `wait` was non-zero | Another command ran before saving status | Assign `status=$?` immediately after `wait` |
| `if ! wait...` captured 0 when task failed | `!` inverted status before reading `$?` | Use `if wait; then ... else code=$?; fi` |
| `wait "$pid"` reports not a child | PID belongs to another shell/process or status was already reaped | Parent/supervisor must collect status |
| `jobs` does not list a system process | Lists only the current shell's job table | Use OS inspection for processes; do not infer exit codes |
| `wait -n` misses an already-finished job | Version/mode waits only on active jobs | Wait per PID when known statuses are required |
| Pipeline treated as success though first stage failed | Default status is last command's status | Inspect `pipefail`/`PIPESTATUS` |
| `grep` returns 1 and script aborts whole run | No-match is expected per `grep` contract | Classify exit codes per application |
| Output file read before writes completed | Consumer ran before producer finished | Wait on producer and verify complete file |
| PowerShell `Wait-Job` finished yet no data returned | Forgot to call `Receive-Job` | Retrieve output and process streams |
| Job shows `Completed` yet errors occurred | Non-terminating ErrorRecord did not turn state to Failed | Capture errors and validate business result |
| Second `Receive-Job` returns empty | First call consumed the records | Use `-Keep` intentionally or store locally |
| `Receive-Job -Keep` double-counts | Subsequent calls re-emit prior records | Deduplicate and separate historical vs. current |
| `Wait-Job -Timeout` expired yet job still runs | Timeout does not cancel the job | Choose to keep waiting or call scoped `Stop-Job` |
| `$LASTEXITCODE` holds stale value after `Start-Process` | Read the wrong status mechanism | Read `$process.ExitCode` |
| `WaitForExit(1000)` assumed to be 1000 seconds | Timeout unit is milliseconds | Verify API units |
| `Wait-Process` gives no exit code | Wait cmdlet does not return ExitCode | Keep Process object or use status-tracking supervisor |
| Job disappears after opening a new terminal | Local job is session-scoped | Use a scheduler/supervisor with persistent storage |
| CI hangs indefinitely | Child/job hung, timeout lacks cleanup | Enforce time limits, cancellation, and resource policies |

### 27.1. Gather Environment Facts Before Fixing

Bash:

~~~bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell PID: %s\n' "$$"

# Jobs managed by this shell, if any:
jobs -l
~~~

PowerShell:

~~~powershell
$PSVersionTable.PSVersion
Get-Job | Select-Object Id, Name, State, HasMoreData

# Current PowerShell process:
Get-Process -Id $PID | Select-Object Id, ProcessName
~~~

These commands are purely observational and stop no jobs. When debugging production, **never dump full command lines, environments, or sensitive outputs** into public logs.

### 27.2. Verify Lifecycle Ownership Before Cleaning Up

Before calling `Stop-Job`, `Remove-Job`, `Stop-Process`, or sending signals, answer:

- Was this entity created by the coordinator itself?
- Is any other user/program managing it?
- Is it still the exact process/job whose ID was saved at launch?
- Has the worker written partial data or held file locks?
- If stopped, are rollback and explicit cancellation status reporting in place?

Never take a PID found via `grep` and run `kill -9` or wipe all jobs in a session just because "many processes are running on the machine."

## 28. Safety, Performance, and Durability

### 28.1. Limit Concurrent Tasks

Launching hundreds of processes/jobs unchecked can exhaust CPU, RAM, file descriptors, network connections, or CI quotas. Worker pools should enforce a **concurrency limit** and backpressure.

For a few jobs, backgrounding and `wait` by PID is enough. For large volumes, a scheduler/worker pool is better than a loop spawning all children at once.

### 28.2. Job State Needs Durable Storage

In systems that may restart, persist:

- Task ID at the **supervisor** (not only shell PID/job ID).
- Creation, start, completion timestamps, and deadlines.
- Exit code/exception/status by source.
- Retry info and attempt count.
- Access-controlled log/output locations.
- Partial output and commit status if applicable.

Do not stake the entire reliability of a workflow on `$!` or `$job.Id` and then close the orchestrating session.

### 28.3. Logs and Exit Codes Must Not Leak Secrets

Workers may emit tokens, personal data, or sensitive paths upon error. Redirecting stderr to a file, enabling `-Verbose`, or calling `Receive-Job -Keep` can retain that data longer than intended. Collect only necessary fields, restrict log file permissions, and apply retention limits.

### 28.4. Canceling Tasks Can Leave Partial Data

If a child is writing a report, stopping the process mid-write can leave a truncated file. A reliable pattern is **write temporary file → complete and validate → safe move/commit**, with rollback where possible. Waiting properly does not automatically make side effects transactional.

### 28.5. Waiting Does Not Replace Permission and Filesystem Checks

A PID may exit successfully while its output file was altered by another process. If data drives critical actions, check path, ownership, checksum/schema, and reuse conditions **after waiting**. Where race/TOCTOU risks exist, use appropriate handle or transactional APIs.

## 29. Self-Study Exercises

### Exercise A — Why Does `wait` Without Arguments Mislead?

~~~bash
(sleep 1; exit 0) &
(sleep 2; exit 7) &
wait
printf 'Status=%s\n' "$?"
~~~

**Question:** Is `Status` guaranteed to be `7`?

**Answer:** No. In Bash, `wait` without arguments can return `0` after waiting for all jobs without aggregating individual worker statuses. Save each PID and `wait` individually.

### Exercise B — Saving Exit Codes Correctly

Fix the following snippet so it does not lose the code when the child fails:

~~~bash
(sleep 1; exit 9) &
pid=$!

if ! wait "$pid"; then
    result=$?
fi
~~~

**Reference answer:**

~~~bash
if wait "$pid"; then
    result=0
else
    result=$?
fi
~~~

`!` negates the status, so never combine it with `$?` when you need the original code.

### Exercise C — Distinguishing Three Types of IDs

Explain `$!`, `$job.Id`, and `$process.Id` across Bash, PowerShell `Start-Job`, and `Start-Process` examples.

**Guidance:** `$!` reflects Bash's most recent background PID/job; `$job.Id` is a PowerShell job ID; `$process.Id` is an OS process PID. Never use them interchangeably.

### Exercise D — `Completed` State With Errors

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Error 'Bad optional row'
    'OK'
}
~~~

**Question:** Can the job end as `Completed`? How do you detect the error?

**Guidance:** Yes, because `Write-Error` is normally non-terminating. Call `Wait-Job`, then `Receive-Job`, capture ErrorRecords, and apply business policy.

### Exercise E — Timeout Is Not Cancelled

~~~powershell
Wait-Job -Job $job -Timeout 1 | Out-Null
~~~

**Question:** If the job is still `Running`, does this line stop it?

**Answer:** No. Timeout only bounds waiting. You must decide whether to keep waiting or call `Stop-Job` on that job and run cleanup.

### Exercise F — Repeated Reads With `-Keep`

`Receive-Job -Keep` is called three times and returns two records each time. Can you conclude the job emitted six distinct records?

**Answer:** No. `-Keep` re-returns already-received records. Deduplicate or retrieve once and store in a variable.

### Exercise G — Reading the Native Code From the Right Source

A process is created with:

~~~powershell
$p = Start-Process -FilePath $exe -PassThru
$p.WaitForExit()
~~~

**Question:** Should you read `$LASTEXITCODE` or `$p.ExitCode`?

**Answer:** `$p.ExitCode`. `$LASTEXITCODE` may hold a stale code from an earlier direct native invocation.

### Exercise H — `PIPESTATUS` and `pipefail`

~~~bash
printf 'x\n' | grep 'no-match' | wc -l
statuses=("$${PIPESTATUS[@]}")
~~~

Why can `grep` return `1` while the default pipeline status is `0`? What does `set -o pipefail` change?

**Guidance:** Default Bash pipeline status comes from the last command; `wc` can return `0`. `pipefail` reports the non-zero code of the rightmost failing command in the pipeline. A `grep` no-match may be a valid business case, so classification is still needed.

### Exercise I — Job Output Differs From Business Status

A `Start-Job` returns:

~~~powershell
[pscustomobject]@{ Passed = $false; Problems = 3 }
~~~

Yet `State` is `Completed`. How should the coordinator handle this?

**Guidance:** The job engine completed, yet the business validation failed. Mark it BusinessFailed, report the problem count, and return non-zero to CI if required by contract.

### Exercise J — Non-Child Process

You obtain a PID from a log file written yesterday and run `wait PID` in a new Bash shell. Are you guaranteed to get that process's exit code?

**Answer:** No. The new shell does not manage the original child; the PID may have exited or been reused. A supervisor/scheduler must persist durable status.

### Exercise K — Incomplete Output

A worker runs in the background to produce `report.json`. The coordinator reads the file right after launch and parsing fails. What is the design flaw?

**Guidance:** Consumed output before confirming the worker finished and data was complete. Wait via the proper mechanism, check status, validate schema, and use a safe commit strategy.

### Exercise L — Designing Checks for Two Jobs

Write pseudocode to run 2 tasks, wait for both, collect separate output/errors, and report success only when:

1. Both launched validly;
2. Both actually finished;
3. Neither had mandatory errors;
4. Each task's business result passed.

**Guidance:** create + save IDs → wait by ID/job object → collect streams/statuses → validate data → cleanup → decide aggregate exit code; timeout/unknown must be distinct states.

## 30. Pre-Backgrounding Checklist

- [ ] Is the entity to wait on a **Bash child**, **PowerShell job**, or **OS process**?
- [ ] Immediately after each `command &`, did I save `$!`?
- [ ] Did I use separate `wait "$pid"` calls for each child's status rather than bare `wait`?
- [ ] Did I save `$?` immediately before another command alters it?
- [ ] Did I avoid `if ! wait ...; then status=$?` when needing the original code?
- [ ] For pipelines, did I determine whether `pipefail`/`PIPESTATUS` is required?
- [ ] Did I distinguish signals, native codes, and timeout-wrapper codes?
- [ ] If using `wait -n`, did I verify the Bash version and how IDs map to results?
- [ ] Did I avoid calling `wait` on PIDs not owned as children by this shell?
- [ ] Did PowerShell `Start-Job` get `Wait-Job` before assuming completion?
- [ ] Did I call `Receive-Job` to retrieve data/errors rather than checking `State` alone?
- [ ] Did I avoid equating `Completed` with `Passed` or "zero non-terminating errors"?
- [ ] Do I understand `-Keep` can cause re-receiving and double-counting records?
- [ ] Did I avoid mistaking `Wait-Job -Timeout` for `Stop-Job`?
- [ ] With `Start-Process`, did I read `ExitCode` from the Process object after exit?
- [ ] Did I distinguish `WaitForExit(ms)` from `Wait-Job -Timeout seconds`?
- [ ] On timeout, do I have a policy for still-running processes/jobs and partial output?
- [ ] Do I stop/remove only jobs and processes **owned** by the script?
- [ ] Is concurrency bounded to avoid resource exhaustion?
- [ ] Does the script report **LaunchFailed/Running/TimedOut/Failed/BusinessFailed/Succeeded/Unknown** per contract?
- [ ] Are Success data, diagnostic streams, exit status, and metadata cleanly separated?
- [ ] If the session closes, are there durable supervisor/ID/log mechanisms to track outcomes?
- [ ] Was final output validated before being treated as valid or triggering downstream mutations?
- [ ] Did I test success, error, timeout, cancelled, empty output, and partial output cases?
- [ ] Do logs avoid leaking tokens, private data, or sensitive paths unnecessarily?

**Conclusion:** To *wait for tasks and collect completion status*, never just call a bare "wait" and print "Done." In **Bash**, save PIDs from `$!`, wait for each child with `wait "$pid"`, and capture exit status immediately; account for pipelines, signals, and timeouts. In **PowerShell**, `Wait-Job` confirms job lifecycle, `Receive-Job` retrieves data/errors, and `Start-Process -PassThru` with `ExitCode` handles native processes. In both shells, success is declared only when **the right work finished**, status came from **the right source**, and **the data satisfies the business contract**.
