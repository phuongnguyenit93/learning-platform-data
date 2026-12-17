# Distinguishing Shell Jobs From OS Processes

## 1. Why Does Seeing One Job Not Mean Only One Process?

When you type in Bash:

```bash
sleep 2 &
```

You have asked the shell to run an **asynchronous task** (*background job*). Bash may display a message like `[1] 12345`, where `1` is the shell session's **job number** and `12345` is typically a PID associated with the newly launched task. However, the two numbers are not the same identifier.

When running:

```bash
printf 'a\nb\n' | grep b | wc -l
```

The entire pipeline may be treated by the shell as **one job** for job-control purposes, while the operating system may create **multiple processes** corresponding to the pipeline's commands. In certain shells, some builtins in a pipeline may execute in a subshell or via other optimizations. You cannot infer the number of processes from the number of jobs alone.

In PowerShell, `Start-Job` creates a **PowerShell job object** to manage background work. `Get-Job` tracks that management object, whereas `Get-Process` lists **operating system processes**. A PowerShell job may have its own process, use a thread/runspace in the same process, or represent a remote task, depending on the job type.

This lesson belongs to the **Processes and Jobs** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the command line through the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripts, process control, PATH, and distinguishing Bash from PowerShell for safe, testable automation.

**Learning objectives:**

1. Explain the differences between **job ID**, **PID**, **PPID**, **process group**, and **shell session**.
2. Distinguish a foreground job, a background job, a suspended job, and a living process.
3. Use Bash's `jobs`, `fg`, `bg`, `wait`, and `$!` within their proper scope.
4. Understand how interactive shell job control differs from asynchronous handling in scripts.
5. Use `Start-Job`, `Get-Job`, `Wait-Job`, and `Receive-Job` distinctly from `Get-Process`, `Start-Process`, and `Stop-Process`.
6. Check exit codes, capture output, and clean up resources when work finishes.
7. Avoid confusing jobs with persistent task runners such as a service manager or scheduler.

## 2. Core Vocabulary: Non-Interchangeable Identifiers

| Concept | Managing Entity | Role |
|---|---|---|
| **Process** | Operating system kernel | An execution entity with an address space, resources, and a PID identifier |
| **PID** | Operating system / PID namespace | Identifies a process at a point in time within a PID space |
| **PPID** | Operating system | PID of the parent process per recorded relationship |
| **Process group (PGID)** | POSIX-style operating system | Group of processes for signals and terminal job control |
| **Session (SID)** | POSIX-style operating system | Scope linking process groups, associated with a controlling terminal |
| **Shell job** | Running shell | Work item tracked by the shell; usually a pipeline/command list |
| **Job number** | Interactive shell | Local index such as `[1]`, referenced by jobspec `%1` |
| **PowerShell job object** | PowerShell job subsystem | Task record with Id, State, output/error buffers, and metadata |
| **OS service / scheduled task** | Service manager / scheduler | Long-term execution mechanism beyond a single shell session's lifetime |

**A PID is not a job number.** In Bash, `%1` typically means "job number 1 of the current shell"; `12345` is an OS-level PID. In another shell, `%1` can refer to a completely different job, or not exist at all.

**A PowerShell job Id is not a PID.** `(Get-Job).Id` is an ID in PowerShell's job subsystem, not a process ID used by `Get-Process`.

## 3. What Is an Operating System Process Really?

A **process** typically has:

- A PID, access privileges, user/account info, and CPU scheduling state.
- An address space and process memory (or shared resources per the OS model).
- Open handles/file descriptors and an environment passed at creation time.
- Execution threads, possibly more than one.
- A parent-process relationship and a termination/status-reaping mechanism.

On Unix, many processes are created via mechanisms like `fork`/`exec` or equivalent APIs; on Windows, typically via process-creation APIs. **The shell is just one process among them**; the shell can ask the OS to create and track child processes, but it does not own the entire process subsystem.

A process may continue running even after the shell loses the ability to track it, depending on signals, handles, session, OS policy, and how the task was launched. Conversely, a shell may still retain a job entry showing `Done` for work that **has already exited**, before the notification is cleared from the job table.

### Do Not Confuse Processes With Threads

One process can contain multiple threads. Switching from running a process to running a thread is not just a change of terminology: threads typically share the process's memory space and introduce different synchronization risks. This matters when comparing `Start-Job` with `Start-ThreadJob` in PowerShell.

## 4. A Shell Job Is a Shell Orchestration Record

In interactive Bash with **job control** enabled, the shell organizes commands/pipelines into jobs, managing states such as:

- **Running:** work is executing or permitted to continue.
- **Stopped:** work is paused, typically due to a terminal signal.
- **Done:** the shell has recorded that the work completed.

The job table belongs to a **specific shell session** and has its own lifecycle. When you run `jobs`, the shell queries the records it tracks; it **does not scan all processes on the machine**.

Example with two terminal windows A and B:

- A launches `sleep 30 &` and sees job `[1]`.
- B calls `jobs` and does not see A's job.
- B may see the `sleep` process via `ps` if OS permissions allow.
- A calls `fg %1`, whereas B cannot call `fg %1` to seize A's job merely because both run Bash.

A Bash jobspec is a **reference to a job entry inside that shell**, not a global identifier.

## 5. Relationship Map: Job, Pipeline, and Process

```mermaid
flowchart TD
    T["Terminal / host"] --> S["Bash shell: PID 4000"]
    S --> J["Job table: job %1"]
    J --> G["POSIX process group: PGID 4100"]
    G --> P1["Process: producer PID 4100"]
    G --> P2["Process: filter PID 4101"]
    G --> P3["Process: consumer PID 4102"]
    S --> F["Another foreground command"]
    F --> P4["Process PID 4200"]
```

Numbers are **illustrative only**, not real PIDs. In the typical POSIX job-control model, a pipeline can belong to **one process group**, and a process group can contain multiple PIDs. How a shell creates processes for builtins, functions, and external commands depends on the shell and context.

**Key distinctions:**

- **One shell job** may correspond to multiple OS processes.
- **An OS process** is not necessarily part of a job still tracked by the current shell.
- **A job number** is meaningful only in the current shell's job table.
- **PGID** allows the OS/terminal to send signals to an entire group; it is not a synonym for job number.

## 6. Foreground and Background Describe Shell Session Control Rights

In Bash:

```bash
sleep 1
```

The command runs in the **foreground**: the shell typically waits for it to finish before accepting further interactive commands. With job control, the terminal designates a foreground process group to receive keyboard input and signals.

```bash
sleep 1 &
```

The trailing `&` requests **asynchronous** execution. The shell can return the prompt immediately while the process continues.

| Property | Foreground Job | Background Job |
|---|---|---|
| Does the shell wait immediately? | Typically yes | Does not wait immediately at launch |
| Can the job use CPU? | Yes | Yes |
| Terminal input | Typically receives input if controlling terminal exists | May be blocked/stopped if reading terminal under job control |
| Terminal Ctrl-C | Typically sent to foreground process group | Does not automatically target background jobs |
| Explicit completion wait | Shell waits in foreground | Use `wait` on appropriate job/PID |

**Background does not mean "low-priority process."** `&` does not automatically lower CPU priority, memory usage, or I/O impact. To adjust priority, you need a separate mechanism such as `nice` on supported systems and must understand permissions/risks.

**Background also does not mean "permanently detached from the terminal."** When the session ends, signals, handles, and shell policies can still affect the job.

## 7. Bash: Creating a Background Job and Capturing Its PID With `$!`

A short, safe test:

```bash
sleep 2 &
child_pid=$!

printf 'PID recorded by shell: %s\n' "$child_pid"
jobs -l

wait "$child_pid"
child_status=$?
printf 'Status when job finished: %s\n' "$child_status"
```

**Reading in order:**

1. `sleep 2 &` launches the command asynchronously.
2. `$!` is the PID associated with the **most recently launched asynchronous pipeline/job**, usually the `sleep` process PID in this single-command example.
3. `jobs -l` inspects the **current shell's** job table with PID information if supported.
4. `wait "$child_pid"` waits on the appropriate child job/process and collects its status.
5. `$?` after `wait` is the status of the **`wait` command** per Bash rules, normally reflecting the waited command's outcome.

`$!` **is not a permanent identifier**. It can be overwritten by the next asynchronous launch, and the PID can be reused by the OS after the process exits. Save the PID immediately upon creation rather than reconstructing it with `ps | grep` by command name.

## 8. Bash Job Numbers and Jobspecs

In an interactive Bash session with job control:

```bash
sleep 10 &
jobs
jobs -l
jobs -p
```

Output may look similar to (numbers are examples and vary per session):

```text
[1]+  Running   sleep 10 &
[1]+  12345 Running sleep 10 &
```

`jobs` lists work managed by Bash. `jobs -l` can display PIDs; `jobs -p` prints PIDs/group identifiers used by the shell to describe jobs per its implementation. Do not assume this output always lists the PID of **every** process in the job.

Common jobspecs:

| Jobspec | Meaning in Interactive Bash |
|---|---|
| `%1` | Job number 1 in the current job table |
| `%2` | Job number 2 |
| `%%` or `%+` | Job considered the *current job* |
| `%-` | *Previous job* |
| `%?string` | Job whose command contains the string per Bash rules |

The notation `%1` is not `PID=1`. Job numbers can be reused and disappear once a job finishes/is reaped. **Do not store jobspec `%1` in configuration to manage tasks across shell sessions.**

## 9. A Pipeline Can Be One Job With Multiple Processes

In Bash:

```bash
printf 'alpha\nbeta\n' | grep -F beta | wc -l
```

This pipeline connects each component's stdout to the next component's stdin. In the standard Unix model, there can be multiple processes; for the `printf` builtin, the shell also has the choice of running it in a child environment.

Try a background pipeline that touches no files:

```bash
sleep 2 | cat &
pipeline_last_pid=$!

jobs -l
wait "$pipeline_last_pid"
status=$?

printf 'Wait returned status=%s\n' "$status"
```

`$!` in an asynchronous pipeline is typically the PID of the **last command in the pipeline** in Bash; it is not a list of all PIDs and not a "job number." `cat` in the example can wait for EOF from `sleep` and then exit normally.

**Do not treat a single pipeline PID as a guaranteed representative of the entire process tree.** When you need to signal every stage, you must understand process groups/job control or manage multiple processes via APIs rather than calling `kill` on an arbitrary PID.

### Pipeline Status Can Also Mask Errors

In default Bash, a pipeline's status is normally that of its **last** stage; `pipefail` changes the aggregation rule. Use `PIPESTATUS` to inspect each component's status after a **foreground** pipeline, captured immediately. For background pipelines, `wait` and Bash's pipeline policy are what must be checked—do not infer all exit codes from the final consumer alone.

## 10. Job Control in Interactive Bash Differs From Shell Scripts

**Job control** is the set of terminal-bound features for orchestrating foreground/background/stopped jobs. In interactive Bash with a controlling terminal, job control is normally enabled by default. In **non-interactive** Bash scripts, job control is normally disabled.

This creates key differences:

- Scripts can still run `command &` and `wait` to orchestrate asynchronous work.
- `fg` and `bg` depend on a job-control environment; they cannot be assumed available under cron, CI, TTY-less containers, or shells with monitor mode off.
- The job table and completion notices may not display the same way between interactive shells and scripts.
- Generating Ctrl-Z requires a terminal and a suitable foreground job; it cannot be simulated by feeding a file or character sequence to stdin.

Check in Bash:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
set -o | grep '^monitor'
```

`monitor` indicates the job-control option (equivalent to `set -m` in Bash). Do not enable monitor mode in a script just to "force `fg` to work"; doing so alters process groups and signal behavior and is not a general solution.

**For scripts:** treat `&` + `wait` as the mechanism for waiting on child jobs; reserve `jobs`/`fg`/`bg` for interactive TTY sessions to control the terminal.

## 11. Ctrl-C, Ctrl-Z, `fg`, and `bg`: Four Distinct Actions

In an interactive Bash session with job control:

- **Ctrl-C** typically causes the terminal to send `SIGINT` to the **foreground process group**.
- **Ctrl-Z** typically sends `SIGTSTP` to request suspending the foreground process group.
- `bg %1` instructs a stopped job to resume running in the **background**.
- `fg %1` brings the job back to the **foreground**, allowing appropriate terminal interaction.

Manual demonstration example, **not an automated script block**:

```text
bash$ sleep 30
    [press Ctrl-Z if the environment supports it]
bash$ jobs
    [identify the jobspec of the Stopped task]
bash$ bg %1
    [example; replace %1 with the actual jobspec]
bash$ fg %1
    [bring back to foreground; you can press Ctrl-C to terminate]
```

Some commands ignore signals, use another terminal, lack a TTY, or have already exited, so behavior will vary. Do not blindly run `fg %1` if `%1` points to a different task.

**Stopped does not mean completed.** A stopped process still exists and holds resources; it is not like a job in the Done/Completed state.

## 12. `wait`: Waits for Child Processes, Not a Machine-Wide Process List

Bash provides the `wait` builtin to wait for children/jobs that the **current shell** has authority to wait on:

```bash
sleep 1 &
first=$!

sleep 2 &
second=$!

wait "$first"
first_code=$?

wait "$second"
second_code=$?

printf 'first=%s; second=%s\n' "$first_code" "$second_code"
```

Two tasks are launched asynchronously; the `wait` commands collect each job's status via its stored PID. **Do not call `wait 12345` to wait on an arbitrary system process:** a shell can only wait on children/jobs it manages under its rules.

`wait` with no arguments in Bash generally waits for all remaining background jobs known to the shell, but its return status differs from waiting on **one** specific job; if your application must check errors for each child, save the IDs and collect each status individually.

### When to Use `wait -n`?

Some Bash versions provide `wait -n` to wait for *one* next child/job to finish. This is a version-dependent Bash feature, not portable POSIX `sh` syntax. For scripts supporting multiple shells/OSes, use `wait` on saved PIDs or a well-specified orchestration API.

## 13. Status After `wait`: Distinguishing Launched From Succeeded

A background command may **launch** yet ultimately fail:

```bash
(
  sleep 1
  exit 7
) &
child_pid=$!

printf 'Launched PID=%s\n' "$child_pid"
wait "$child_pid"
child_status=$?

printf 'Child status=%s\n' "$child_status"
```

In typical Bash, the status after `wait` is `7`. `&` does not mean "command succeeded"; it only means "launched asynchronously" at that moment.

When a child is stopped or terminated by a signal, Bash's representation of the exit/wait status may use values above 128 per shell convention. Do not assume a specific code always equals `128 + signal number` across every shell/platform; check the target shell and tooling.

**If launching multiple jobs in a loop**, aggregate errors per job. Merely having the final `wait` succeed does not prove all background jobs succeeded.

## 14. `$!`, `$$`, `BASHPID`, and `PPID` Measure Different Things

In Bash:

| Variable / Syntax | Common Meaning |
|---|---|
| `$!` | PID associated with the most recent asynchronous job/pipeline |
| `$$` | PID of the root shell in certain Bash contexts; may remain unchanged inside subshell `(...)` |
| `$BASHPID` | PID of the executing Bash process, including inside subshells |
| `$PPID` | PID of the parent process provided by Bash in the current environment |
| `$?` | Numeric status of the most recently completed command |

Observation-only example:

```bash
printf 'Outside: $$=%s BASHPID=%s PPID=%s\n' "$$" "$BASHPID" "$PPID"

(
  printf 'Subshell: $$=%s BASHPID=%s PPID=%s\n' "$$" "$BASHPID" "$PPID"
)

sleep 1 &
child_pid=$!
printf 'Async child PID=%s\n' "$child_pid"
wait "$child_pid"
```

`$$` is not a reliable way to obtain the PID of **every** process spawned in subshells or pipeline stages. When you need individual job/process identifiers, use IDs returned by management tools or process APIs rather than guessing from command strings.

## 15. `ps` Inspects Processes; `jobs` Inspects Shell Jobs

On Linux/macOS with `ps`, you can inspect live processes:

```bash
sleep 3 &
pid=$!

printf '%s\n' '--- Bash job table ---'
jobs -l

printf '%s\n' '--- OS-observed process ---'
ps -p "$pid" -o pid,ppid,stat,comm

wait "$pid"
```

Exact column names/formats in `ps` differ between GNU/Linux and BSD/macOS. `STAT` represents process state per OS/tool rules; it is **not** the same `Running/Stopped/Done` table as `jobs`.

| Question | What to Use? | Limitation |
|---|---|---|
| Which jobs is the current shell tracking? | Bash `jobs` | Does not list jobs from other shells |
| Which job numbers are Running/Stopped? | Bash `jobs -l` | Job ID is meaningful only locally |
| Is a specific PID still listed by the OS? | `ps -p PID` | Snapshot may become stale immediately after the command |
| Processes belonging to current user? | `ps` / OS monitor | Depends on permissions and namespaces |
| What exit status did a job return? | Bash `wait PID/jobspec` when possible | Can only wait on children/jobs of that shell |

Do not use `ps | grep sleep` to infer with certainty the PID of a **recently launched job**: multiple processes may share the name, grep may match itself, the process may exit while reading, and PIDs get reused.

## 16. Process Groups and Signals Do Not Mean "Kill One PID"

On Unix, signals are typically sent to **one process** or **one process group**, depending on syntax/API:

- `kill -TERM PID` typically sends `SIGTERM` to the process with that PID.
- In a shell with job control, `kill %1` (when the jobspec is valid) may target the **job/process group** per shell handling.
- POSIX has APIs to signal a process group; that is not advice to arbitrarily prepend a minus sign to any PID.

`SIGTERM` is a termination request that can be handled or ignored; `SIGKILL` on Unix cannot be caught, though it denies the application a chance to clean up.

**Do not run commands without verifying ownership:**

```bash
# Dangerous examples, for recognition only:
# kill -9 12345
# kill -TERM -12345
# pkill -f 'overly broad string'
```

They can affect other processes or an entire group unintentionally. Verify the newly created ID, group scope, permissions, and PID reuse risk before sending signals.

On POSIX systems with a controlling terminal, Ctrl-C/Ctrl-Z normally affect the **foreground process group**, not all background jobs of the user.

## 17. `trap` Helps Clean Up Children Created by the Script Itself

A script managing a child must clean up when its scope exits before the task completes:

```bash
(
  child=''

  cleanup() {
    if [[ -n $child ]]; then
      kill -TERM "$child" 2>/dev/null || :
      wait "$child" 2>/dev/null || :
      child=''
    fi
  }

  trap cleanup EXIT

  sleep 2 &
  child=$!

  wait "$child"
  code=$?
  child=''

  printf 'Child finished with status=%s\n' "$code"
)
```

Everything runs inside a subshell so `trap` does not alter the parent shell's configuration. `cleanup` signals only the PID of the child created in the exercise, without scanning process names or deleting files. After normal `wait` completion, `child` is cleared so the trap does not send another signal.

This is not a perfect defense against every signal, PID reuse, OS failure, or grandchildren; `SIGKILL`, for instance, cannot be trapped for cleanup. With multiple children, store a list of IDs and check each status. Stopping a parent **does not guarantee** all child/grandchild processes are stopped.

## 18. Process Termination: Exit Code, Signal, and Job Status

A process may terminate by returning a normal code, receiving a signal, encountering an unrecoverable error, or failing to start in the first place. A shell may report `Done`, `Exit 7`, or `Terminated`, but those are **shell descriptions**, not a uniform API format.

```bash
(
  exit 7
) &
pid=$!

wait "$pid"
status=$?

if (( status == 0 )); then
  printf 'Child succeeded\n'
else
  printf 'Child failed: status=%s\n' "$status" >&2
fi
```

In Bash, the normal child wait status is 7. If the child exited due to a signal, the shell may represent the status as greater than 128; **do not decode a specific number across all shells with a fixed formula without checking**.

Once a process finishes and its status is reaped by the OS, its PID may be reused. A file containing only a PID cannot prove **the same process** is still alive; long-term auditing needs start time, executable, owner, and an application-level job/request ID.

## 19. `disown`, `nohup`, `setsid`, and Terminal Multiplexers

| Mechanism | Primary Purpose | Does Not Guarantee |
|---|---|---|
| Bash `disown` | Remove/mark job in Bash table | Does not turn process into an OS service |
| `nohup command` | Ignore `SIGHUP` per Unix utility | Does not survive reboot; does not auto-restart |
| `setsid` / new session | Detach process from session/controlling terminal per POSIX | Does not monitor or manage logs |
| `tmux`/`screen` | Preserve terminal environment after client detaches | Does not survive host reboot |
| Service manager / scheduler | Monitor, launch/restart per policy | Still requires proper permissions and app configuration |

`disown` does not delete the OS process; after a job is removed from the shell table, the process may keep running while no longer appearing in `jobs`. It may still die from closed I/O streams, other signals, or its own errors.

`nohup` does not guarantee file descriptors are managed properly, and the `setsid` CLI utility is not guaranteed to exist on all Unix/macOS systems. **Important, long-running tasks** should use a supervisor/service manager/scheduler rather than `&` or `nohup`.

## 20. Job Lifecycle and Process Lifecycle Do Not Coincide

Different situations:

- **Shell still running, job Running:** `jobs` knows the job; OS can see the process.
- **Job Done:** the shell may still retain a completion record, while the corresponding OS process has already exited.
- **New shell, old process still alive:** `jobs` in the new shell does not see the job; `ps` may see the process if permissions allow.
- **Process has terminated:** PID may be reused; job table may already have cleared the entry.
- **Host reboot:** no pre-reboot running processes remain; a scheduler/service manager may start a new run.

A **business task** like "daily report sync" may span multiple process runs or retries. Do not use a PID as a durable business identifier; use an application-level job/request ID and status metadata.

## 21. Orphans and Zombies Are Not Shell Job States

In POSIX:

- An **orphan process** is still alive after its original parent exited, typically reparented by the OS to a process like init/subreaper in its namespace.
- A **zombie process** has terminated, but its parent has not yet collected its `wait` status; it no longer executes tasks, yet retains a process table entry awaiting reaping.

These two states **differ** from Bash's Running/Stopped/Done job states. A zombie process is not a "sleeping" job, and an orphan process does not automatically appear in a new shell's `jobs`.

`wait` lets a parent collect a child's status. In real applications, runtimes invoke the corresponding child-management APIs.

**Do not intentionally create orphans/zombies on a production machine** to study job control. When investigating a system, examine the process tree, parent/subreaper, and reaping logic.

## 22. PID Namespaces, Containers, and Access Permissions

Inside a container, the PID a process sees internally **may differ** from the PID seen from the host. `ps` and process inspection commands also depend on permissions and namespace scope:

- PID `1` inside a container is not always host PID 1.
- Processes in different namespaces may not be visible to one another.
- A PID from environment A's logs is not a valid signal target in environment B.
- PID 1 in a container may be responsible for forwarding signals and reaping children depending on configuration.

Do not use PIDs as global IDs for tasks running across multiple hosts/containers. Use an independent business identifier and controlled metadata. In production, choose an appropriate init/reaper and orchestrator if an application spawns multiple child processes.

## 23. A PowerShell Job Is a Task-Management Object

In PowerShell, the **background jobs** system tracks asynchronous work:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 300
    'Done.'
}

$job | Select-Object Id, Name, State
```

`$job` is a **job object** with `Id`, `Name`, `State`, and metadata. This `Id` **is not a PID**. `Get-Job` views jobs managed by PowerShell; `Get-Process` views OS processes.

Local `Start-Job` normally executes in another PowerShell worker process, but **not every PowerShell job** creates a separate process: thread jobs run in the same process via another runspace, and remote jobs orchestrate commands on another machine.

This example only **starts** the task; it does not yet wait/collect output or confirm success. The next section illustrates the full lifecycle.

## 24. `Start-Job`, `Wait-Job`, `Receive-Job`, `Remove-Job`

Pattern runnable on Windows PowerShell 5.1 and PowerShell 7+ when local jobs are supported:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 250
    [pscustomobject]@{
        Result = 42
        Message = 'Done'
    }
}

try {
    $null = Wait-Job -Job $job

    $job | Select-Object Id, State
    $output = @(Receive-Job -Job $job)

    foreach ($item in $output) {
        Write-Output ("Result={0}; Message={1}" -f $item.Result, $item.Message)
    }
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

1. `Start-Job` returns an orchestration object, not the script block's direct result.
2. `Wait-Job` waits for a terminal state; it **does not guarantee business correctness**.
3. `Receive-Job` retrieves output/error records stored by the job.
4. `Remove-Job` deletes the job record after processing.

Inspect `State` (e.g., Running/Completed/Failed/Stopped), errors, and output schema. A `Completed` job can still produce invalid data; a `Failed` job must be handled per the error contract.

If execution exits the `try` block while the job is still Running, `Remove-Job` without `-Force` may refuse removal; production scripts should handle `Stop-Job`/`Wait-Job` and safe cleanup rather than using force indiscriminately.

## 25. `Get-Job` Differs From `Get-Process`

```powershell
# PowerShell jobs managed by the current session:
Get-Job | Select-Object Id, Name, State

# Current PowerShell OS process:
Get-Process -Id $PID |
    Select-Object Id, ProcessName, StartTime
```

A `Completed` job can still appear in `Get-Job` even after its worker process has exited. Conversely, a process launched by `Start-Process` may appear in `Get-Process` with no job object in `Get-Job`.

| Question | PowerShell Cmdlet | Do Not Infer |
|---|---|---|
| Job ID, state | `Get-Job` | Job Id is a PID |
| Wait for job completion | `Wait-Job` | Waiting guarantees success |
| Collect output and errors | `Receive-Job` | It is raw byte-level native stdout |
| View OS processes | `Get-Process` | Every process has a PowerShell job |
| OS process exit code | `Process.ExitCode` or `$LASTEXITCODE` depending on call | All process codes live inside Get-Job |

`Receive-Job` can consume collected output; `-Keep` retains it per job semantics. Do not treat the job repository as durable cross-session storage. For long-term retention, export artifacts with clear schemas and permissions.

## 26. `Start-Job` Isolates Scope, Environment, and Process

A local `Start-Job` background job normally has a separate process/runspace, so it does not automatically inherit local variables from the parent session and does not mutate the caller's variables.

Pass input explicitly:

```powershell
$label = 'report'

$job = Start-Job -ArgumentList $label -ScriptBlock {
    param($incomingLabel)

    [pscustomobject]@{
        Label = $incomingLabel
        WorkerPid = $PID
    }
}

try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job

    Write-Output "Label=$($result.Label)"
    Write-Output "Worker PID=$($result.WorkerPid)"
    Write-Output "Caller PID=$PID"
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

Local `Start-Job` normally has a WorkerPid different from the caller PID; however, the worker may already have exited before the caller receives the output. **A PID recorded in the result does not prove the process is still alive.**

### Serialization Is an Important Boundary

Output from an out-of-process job can go through serialization/deserialization, so the object at the caller retains data properties without preserving the original object's identity, live handles, or all methods. For cross-process data exchange, prefer simple types or explicit schemas; do not return live resources expecting to use them intact in the parent session.

## 27. Thread Jobs and Remote Jobs Prove a Job Is Not a PID

| PowerShell Job Type | Typical Execution Model | What to Watch |
|---|---|---|
| Local `Start-Job` | Separate PowerShell worker process | Scope, output serialization, and process lifetime |
| `Start-ThreadJob` | Different runspace/thread in the same process | No separate OS PID per thread job |
| Remote job such as `Invoke-Command -AsJob` | Remote host when remoting is configured | Client does not see remote processes via local Get-Process |
| Module/job-adapter-provided job | Implementation-dependent | No guaranteed 1:1 mapping with a PID |

`Start-ThreadJob` is typically built into PowerShell 7+, while Windows PowerShell 5.1 may require installing the `ThreadJob` module. Check support:

```powershell
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue |
    Select-Object Name, Source
```

A **thread job** shares the process with the caller while using a separate runspace. When tasks manipulate shared objects or state, you must consider race conditions, synchronization, and thread safety. Stopping a thread job does **not** terminate the entire PowerShell process.

For remote jobs, the job object on the client may represent child jobs on the server; the worker OS processes live on another host. Do not send a local PID to the server assuming it refers to the same task.

## 28. `&` in Bash, PowerShell, and `cmd.exe` Does Not Always Mean the Same Thing

In Bash, `&` after a command can create an asynchronous job:

```bash
sleep 1 &
```

In PowerShell, `&` **before** a command name/expression is the **call operator**:

```powershell
$commandName = 'Get-Date'
& $commandName
```

This call is normally synchronous and does not create a background job. PowerShell 7+ also has a background operator `&` at the **end of a pipeline**, creating a job where supported by the version's syntax:

```powershell
# For PowerShell 7+ (syntax illustration only):
# Get-Date &
```

Windows PowerShell 5.1 does not support that suffix background operator. In `cmd.exe`, `&` is normally a **command separator**, not Bash's background execution.

**To keep PowerShell scripts compatible across 5.1/7+**, use `Start-Job` (if supported by the hosting environment) instead of relying on an operator only available in newer versions.

## 29. `Get-Process`, `Start-Process`, and `Stop-Process` Operate on OS Processes

```powershell
# Inspect current PowerShell process, stopping nothing:
Get-Process -Id $PID |
    Select-Object Id, ProcessName

Get-Process |
    Select-Object -First 5 Id, ProcessName
```

`Start-Process` asks the OS to create a **new process**; `-PassThru` returns a Process object. Using `-Wait -PassThru` allows reading the `ExitCode` property after completion:

```powershell
# Pattern for a verified executable:
# $process = Start-Process -FilePath $trustedExe -ArgumentList $trustedArgs -Wait -PassThru
# $code = $process.ExitCode
```

`Start-Process -ArgumentList` has its own joining and quoting rules; it does not automatically guarantee exact argv boundaries solely because the caller passed an array. If an executable receives quotes, empty strings, and spaces, test it on the target OS/version.

`Stop-Process` targets an **OS process** by Id or Process object. It is not an alias for `Stop-Job`, and can stop an unrelated application if an ID is mistaken. **Never run `Stop-Process -Id $PID` in an active learning session**, as that is your current PowerShell process.

## 30. `Stop-Job` Differs From `Stop-Process` in Scope

You can stop a PowerShell job **created by the exercise itself**:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Finished'
}

try {
    Stop-Job -Job $job
    $job | Select-Object Id, State
}
finally {
    $null = Wait-Job -Job $job
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

`Stop-Job` asks PowerShell's job subsystem to stop the job, depending on job type/state/adapter. It has no absolute contract that **all native processes spawned by the script block** are also stopped, especially detached grandchildren.

`Stop-Process` requests stopping an **OS process**. Passing a job Id as an OS PID may target an unrelated process if numbers coincide; passing a PID as a job Id may stop the wrong PowerShell job.

**Stop only resources the workflow actually owns.** During cleanup, capture job objects/PIDs at creation time and verify state; never stop processes by a generic name or broad regex.

## 31. A `Completed` Job Does Not Guarantee Its Inner Native Command Returned 0

A job that finishes its script block **without throwing a terminating error** may be recorded by PowerShell as `Completed` even if an inner native program returned an error code, if the script block failed to check that code.

Distinguish job management state from **business result**:

```powershell
$job = Start-Job -ScriptBlock {
    # Example simulating an executable's result:
    $nativeCode = 7

    [pscustomobject]@{
        NativeExitCode = $nativeCode
        BusinessSuccess = ($nativeCode -eq 0)
    }
}

try {
    $null = Wait-Job -Job $job
    Write-Output "PowerShell job State=$($job.State)"

    $result = Receive-Job -Job $job
    Write-Output "BusinessSuccess=$($result.BusinessSuccess)"
    Write-Output "NativeExitCode=$($result.NativeExitCode)"
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

This is a simulation **without running an external executable**. The job can reach `Completed` while `BusinessSuccess=False` and `NativeExitCode=7`. When replacing the simulation with a real native call inside `Start-Job`:

```powershell
# Inside the script block:
# & $trustedExe @arguments
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     throw "Native command failed with exit code $nativeCode"
# }
```

If you signal job failure via `throw`, the caller still needs a way to preserve the specific native code when business logic must classify multiple error types. `Receive-Job` may return error records and `Job.State` may become `Failed`; do not assume PowerShell status and numeric exit codes sync automatically.

## 32. PowerShell Job States and OS Process States Differ

Common PowerShell job states include:

| Job State | Work-Management Meaning | Do Not Infer |
|---|---|---|
| `NotStarted` | Job has not begun executing | That an OS process definitely does not exist in every adapter |
| `Running` | Job is tracked as running | That every job has its own process |
| `Completed` | Script block/job finished per job subsystem | Valid output or native exit code 0 |
| `Failed` | Job failed per PowerShell error mechanism | A specific native code unless checked |
| `Stopped` | Job was requested/stopped from executing | That all child/grandchild OS processes died |
| `Blocked`/`Disconnected` or other states | Depends on job type/remote adapter | Same meaning as POSIX process `Stopped` |

An OS process has scheduler/kernel states such as running, sleeping, or stopped; that is **a different state axis**. Do not map `Job.State='Stopped'` directly to `SIGSTOP`, or `'Completed'` to `'zombie'`.

To handle PowerShell job errors, inspect error records, diagnostic messages, and emitted data. For native children, use `$LASTEXITCODE` or the process object's `ExitCode` in the right scope.

## 33. Output Buffering, Receiving Data, and Job Memory

In Bash, a background process can keep writing to terminal stdout/stderr unless redirected; that causes prompt and log interleaving. With `Start-Job`, script block output/errors are typically **captured by the job subsystem** and received by the caller via `Receive-Job`.

Two different models:

- **Bash `command &`:** the task may still inherit current stdout/stderr, so emitted data can appear directly and interleave with the prompt.
- **PowerShell `Start-Job`:** the caller receives a job object, while success/error data typically sits in job streams/buffers for later retrieval.
- **PowerShell `Start-Process`:** creates a process; stdio redirection/console behavior differs from `Start-Job` and depends on parameters and host.
- **Thread jobs:** output is also managed via the job abstraction, while executing in a runspace/thread of the main process.

**Be careful with tasks producing large output:** job buffers can consume significant memory. Do not use the job repository as long-term log storage. For large volumes, design bounded streams/files/artifacts with proper schemas, rotation, and access permissions.

`Receive-Job -Keep` retains output for re-reading, which can also prolong memory retention. After processing, remove the job record with `Remove-Job` per policy.

## 34. Comparison Table: Bash Shell Jobs vs. PowerShell Jobs

| Goal | Bash | PowerShell |
|---|---|---|
| Launch work asynchronously | `command &` | `Start-Job -ScriptBlock { ... }` |
| View jobs known to the shell | `jobs` | `Get-Job` |
| Internal identifier | Jobspec `%1`, `%+` | Job object `Id` / `InstanceId` |
| View OS processes | `ps` | `Get-Process` |
| Wait for work | `wait PID/jobspec` | `Wait-Job` |
| Get child numeric status | `$?` immediately after `wait` | No automatic numeric exit from `Wait-Job`; needs explicit job/native contract |
| Collect output | stdout/pipe/file via redirection | `Receive-Job` for job streams |
| Interactive pause/resume | Ctrl-Z, `bg`, `fg` with job control | Not identical with `Start-Job`; no 1:1 equivalent |
| Stop job | Signal/job control when owned | `Stop-Job` for PowerShell jobs |
| Stop OS process | `kill` right PID/group per privileges | `Stop-Process` right Process/Id |
| Keep alive across session exit | Not guaranteed with `&` alone | Not guaranteed with `Start-Job` alone |
| Long-term survival across reboot | Service manager/scheduler | OS service/Task Scheduler or orchestration platform |

Command names in the table represent **corresponding intent**, not character-for-character syntax translations. Bash `wait` relates to child process/job status; PowerShell `Wait-Job` relates to job object/state. They do not return the same data types.

## 35. Tasks Needing Persistence: Choose a Service Manager or Scheduler

If the requirement is "run daily even when no one is logged in," "auto-restart after a crash," or "start after reboot," **a shell background job is not a complete solution**.

Common mechanisms:

- Linux: systemd service/timer or an equivalent service manager/scheduler for the distribution.
- macOS: launchd jobs/agents with appropriate user/system scope.
- Windows: Task Scheduler, Windows Service, or an equivalent management platform.
- Containers/orchestration: init/reaper, container runtime, Kubernetes Job/CronJob, or equivalent if used.
- CI/CD: runner managing lifecycle and artifacts of each build step; defining timeouts, retries, and cancellation.

These manage **business tasks whose lifecycle exceeds a single shell session**. A shell can still act as the script execution entrypoint, while the supervisor/scheduler owns launching and monitoring the process.

| Requirement | Appropriate Starting Mechanism |
|---|---|
| Run a command in a terminal and keep typing | Bash `&` or PowerShell `Start-Job` |
| Control Ctrl-Z/fg/bg from keyboard | Bash job control with controlling terminal |
| Run a few children in parallel and wait for all | Bash `&` + `wait`, or PowerShell jobs |
| Run on a schedule after logout/reboot | Scheduler/service manager |
| Manage restarts and centralized logs | Service manager/orchestrator |
| Distribute across multiple nodes/machines | Queue/orchestrator with application-level job/request IDs |

Do not treat `disown`, `nohup`, or `Start-Job` as guarantees of self-healing, durable state persistence, or surviving host power loss.

## 36. CI and Non-Interactive Scripts: Wait for All, Aggregate Errors Clearly

In CI, a user cannot press Ctrl-Z and run `fg`. A script typically must **spawn children**, record IDs, wait for completion, and **return an accurate status to the runner**.

Bounded Bash pattern with two simulated tasks:

```bash
(
  children=()

  (
    sleep 1
    exit 0
  ) &
  children+=("$!")

  (
    sleep 2
    exit 7
  ) &
  children+=("$!")

  failed=0

  for child in "${children[@]}"; do
    if wait "$child"; then
      printf 'Child %s succeeded\n' "$child"
    else
      code=$?
      printf 'Child %s failed status=%s\n' "$child" "$code" >&2
      ((failed+=1))
    fi
  done

  printf 'Total failed=%s\n' "$failed"
)
```

Both children run asynchronously. The `wait` loop waits sequentially through the ID list, yet both **were launched upfront**. Expected outcome: one succeeds, one returns error 7.

This snippet does not `exit` the parent shell because it is a subshell practice example. In a **real CI entrypoint**, if `failed>0`, decide the final exit code per policy. Merely printing an error line or letting a trailing `printf` succeed can mislead CI.

### Corresponding PowerShell CI Pattern

In PowerShell, waiting with `Wait-Job` is not enough: read `State`, collect `Receive-Job`, and check error records or schema data. A `Completed` job may contain a result like `BusinessSuccess=False`, so the entrypoint must check business conditions **before publishing artifacts**.

## 37. Safety in Process Control: Ownership, Races, and Dynamic Commands

Common mistakes when managing jobs/processes:

1. **Confusing job ID with PID:** using the `1` from `[1]` as the target of `kill 1` or `Stop-Process -Id 1`.
2. **Finding processes by name and stopping them en masse:** can affect other applications sharing the name.
3. **Using stale PIDs:** the process exited and the OS may have reused the PID.
4. **Assuming stopping a parent stops all grandchildren:** child processes may have detached into another group/session.
5. **Passing user-supplied commands to a shell evaluator:** `eval`/`Invoke-Expression` on untrusted data introduces injection risks.
6. **Using `SIGKILL` as the first step:** loses graceful cleanup and log flushing opportunities.
7. **Not checking exit status after `wait`/`Receive-Job`:** can publish incomplete artifacts.
8. **Unbounded concurrency:** too many background jobs can saturate CPU, RAM, file descriptors, or network.

Safe design: control only children/jobs the workflow itself created, store objects/IDs immediately at launch, check timing and permissions, set clear timeouts, attempt graceful stops first, and escalate under control.

**Never read or write a PID file from an untrusted source and immediately run `kill`/`Stop-Process`.** A PID is neither an authorization token nor a durable identifier. In real orchestration systems, verify owner, namespace, executable/start time, and process/group scope.

## 38. Practice A — Bash: One Background Job and One OS Process

Use only `sleep`, `jobs`, and `ps`; write no files and stop no unfamiliar processes:

```bash
(
  sleep 3 &
  child=$!

  printf 'Saved PID: %s\n' "$child"
  printf '%s\n' '--- Bash jobs ---'
  jobs -l

  printf '%s\n' '--- OS process snapshot ---'
  ps -p "$child" -o pid,ppid,stat,comm || :

  wait "$child"
  code=$?
  printf 'wait status=%s\n' "$code"
)
```

**What to observe:**

- `$!` provides the identifier of the most recent asynchronous child.
- `jobs` inspects work known to the current subshell.
- `ps` inspects the process by PID in the OS/namespace, if still alive at snapshot time.
- `wait` waits and returns the child's status. Once the child exits, `ps` may no longer find it.

If running in an environment without `ps` or without support for these options, skip the `ps` step and use the corresponding OS monitoring tool. **Do not assume the process failed** just because a snapshot command ran after the process finished.

## 39. Practice B — Bash: A Background Pipeline With Multiple Processes

```bash
(
  sleep 3 | cat &
  last_pid=$!

  printf 'PID tied to end of pipeline: %s\n' "$last_pid"
  jobs -l

  wait "$last_pid"
  code=$?
  printf 'wait status=%s\n' "$code"
)
```

A pipeline is represented by the shell as **one job** for job control, yet normally requires multiple processes when executing external components such as `sleep` and `cat`.

`$!` here typically relates to the **last pipeline command**, not a list of all processes or a job number. `jobs -l` may show details for multiple job components, depending on environment.

**Self-check:** Compared to Practice A, does one entry in `jobs` prove there is only one PID? If `sleep` fails while `cat` finishes normally, what error might checking only the final pipeline status hide? Recall the meaning of `pipefail` and the difference between foreground pipeline status and `wait` on a background job.

## 40. Practice C — Bash: Collecting Codes From Multiple Children

This example has one job complete normally and one return an error without impacting the system:

```bash
(
  pids=()

  ( sleep 1; exit 0 ) &
  pids+=("$!")

  ( sleep 2; exit 7 ) &
  pids+=("$!")

  errors=0

  for child in "${pids[@]}"; do
    if wait "$child"; then
      printf 'OK child=%s\n' "$child"
    else
      code=$?
      printf 'ERROR child=%s code=%s\n' "$child" "$code" >&2
      ((errors+=1))
    fi
  done

  printf 'errors=%s\n' "$errors"
)
```

**Expected:** Two IDs are generated, the first child exits 0, the second exits 7, and `errors` is 1. Launching both children before waiting allows concurrent execution; the `wait` loop collects each result from the list.

**Pitfall to avoid:** Placing `printf` before `code=$?` in the error branch will lose the original exit code. Never wait on an arbitrary PID just because it appears in `ps`; `wait` only reaps children/jobs belonging to the relevant shell.

## 41. Practice D — PowerShell: Job Object, Output, and State

The following snippet creates no files and calls no external native executables:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 400
    [pscustomobject]@{
        Count = 3
        FinishedAt = [DateTimeOffset]::UtcNow
    }
}

try {
    Write-Output "Job Id=$($job.Id); initial State=$($job.State)"

    $null = Wait-Job -Job $job
    Write-Output "Final State=$($job.State)"

    $result = Receive-Job -Job $job
    Write-Output "Count=$($result.Count)"
    Write-Output "FinishedAt=$($result.FinishedAt)"
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

**Observations:**

- `Id` belongs to PowerShell's job subsystem, not a PID.
- `State` transitions from Running or an appropriate initial state to Completed when the script block succeeds.
- `Receive-Job` retrieves data records, not a process exit code.
- `Remove-Job` removes only the job record created by this exercise.

`FinishedAt` varies across runs without affecting job-management semantics. If reproducible CI output is required, do not treat current timestamps as golden-file data unless fixed by contract.

## 42. Practice E — PowerShell: Comparing Job Id and OS PID

```powershell
$callerPid = $PID

$job = Start-Job -ScriptBlock {
    [pscustomobject]@{
        WorkerPid = $PID
        Description = 'Worker example'
    }
}

try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job

    Write-Output "PowerShell Job Id: $($job.Id)"
    Write-Output "Caller OS PID: $callerPid"
    Write-Output "Worker OS PID recorded: $($result.WorkerPid)"

    Get-Process -Id $callerPid |
        Select-Object Id, ProcessName
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

In a typical local `Start-Job`, the worker has a different PID from the caller. However, **never compare `Job.Id` with `WorkerPid` as though they were the same kind of ID**; if two numbers happen to match, that is not a meaningful mapping.

After `Wait-Job`, the worker process may already have exited; `Get-Process -Id $result.WorkerPid` may no longer find it. If the OS later reuses that PID number, a new lookup might even match a different process.

**Optional variation:** If your PowerShell has `Start-ThreadJob`, try a thread job logging `$PID`; it typically matches the caller PID despite having a different job Id, because a thread job does not create a separate process.

## 43. Practice F — Task Reports Completed While Business Result Fails

```powershell
$job = Start-Job -ScriptBlock {
    # Simulated native result: 7 is an error code under a hypothetical contract.
    $code = 7

    [pscustomobject]@{
        ExitCode = $code
        Valid = ($code -eq 0)
        Rows = 2
    }
}

try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job

    Write-Output "Job State=$($job.State)"
    Write-Output "Business Valid=$($result.Valid)"
    Write-Output "ExitCode=$($result.ExitCode)"

    if ($job.State -ne 'Completed' -or -not $result.Valid) {
        Write-Warning 'Do not publish artifact.'
    }
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

Expected outcome: the job reaches `Completed` because the script block finished without throwing, yet `Valid=False`. The script warns **not to publish**. This clearly illustrates two separate questions: *did the job engine finish the lifecycle?* and *did the business task succeed?*

When replacing the simulated value with a real executable inside the job, read `$LASTEXITCODE` **inside the worker**, then pass status outward via a structured object or throw a terminating error per contract. The caller must not read `$LASTEXITCODE` in the **parent PowerShell session** expecting it to reflect a native command run inside a child job.

## 44. Troubleshooting Table: Which Job, Which Process, Which Layer Failed?

| Symptom | Cause to Check | Resolution |
|---|---|---|
| `jobs` does not see a running process | Process is not in the current shell's job table | Use `ps`/OS API; verify PID and owner |
| `%1` does not work in another terminal | Jobspec is local to each Bash session | Do not use jobspecs across sessions |
| `jobs` shows one entry but `ps` shows many PIDs | Pipeline/process group contains multiple processes | Inspect group and individual processes |
| `sleep 30 &` still affects the terminal | Background job still inherits I/O and session | Manage stdio/terminal; use a supervisor when needed |
| `fg`/`bg` reports no job control | Non-interactive shell / no TTY / monitor off | Use `wait` in scripts; do not force job control |
| Ctrl-C does not stop background task | Terminal signals foreground group only | Stop the owned child/job explicitly |
| `wait PID` reports not a child | PID is not a waitable child/job | Save ID immediately upon creation in the right shell |
| Script finishes while background job fails | Did not wait or collect status | `wait` on each child and aggregate errors |
| `$!` points to a PID not representing whole pipeline | `$!` is not a PID list | Use jobspec/group or an appropriately scoped API |
| After `disown`, process disappears from `jobs` | Job was removed from shell table | Distinguish OS process from job record |
| `nohup` still fails to keep task across reboot | It is not a supervisor/scheduler | Use a service manager/scheduler |
| `Get-Job` does not show `Start-Process` | Process is not a PowerShell job object | Use `Get-Process` |
| `Get-Process` does not show a Completed job | Worker process already exited | Check `Get-Job`/`Receive-Job` |
| `Job.Id` matches a PID number | Two independent ID spaces | Do not interchange IDs |
| `Wait-Job` returned but data is wrong | Completed does not guarantee business success | Receive output and validate |
| Second `Receive-Job` is empty | Output was already retrieved/consumed | Use `-Keep` if needed, or save artifact |
| ThreadJob has no separate PID | Runs inside caller's process | Understand threads/runspaces; do not stop parent process |
| After `Stop-Job`, native child stays alive | Descendant process has a separate lifecycle | Manage tree/process group per policy |
| CI stays green despite child exit code 7 | Trailing log succeeded or status was not propagated | Capture code and exit explicitly at entrypoint |
| Container PID differs from host PID | Different PID namespaces | Use namespace-appropriate IDs or orchestration |

**Diagnostic workflow:** identify shell, version, and TTY → distinguish job Id/jobspec/PID → inspect job table and OS process snapshot → verify child ownership → wait/collect status → check business outcome → clean up owned resources only.

## 45. Checklist for Writing Scripts That Manage Jobs and Processes

1. **Identify the management unit:** Bash job, PowerShell job, OS process, or persistent business task.
2. **Never equate job ID with PID.** Jobspec `%1`, PowerShell `Job.Id`, and PID each have separate scopes.
3. **Store PID/job object at creation time**, not by later filtering with broad process names.
4. **Use `jobs`/`fg`/`bg` in Bash environments with job control**, not assuming interactive behavior in CI.
5. **Use `wait` in Bash scripts** to wait for children; capture status immediately after wait.
6. **Aggregate statuses of all children**, never letting a trailing log command mask failures.
7. **In PowerShell, use `Wait-Job` and `Receive-Job`**, checking both `State` and business data.
8. **Do not treat `Completed` as native exit code 0** unless the job explicitly propagates status.
9. **Use `Get-Process` to inspect OS processes**, not `Get-Job` as a substitute.
10. **Use `Stop-Job` for PowerShell jobs owned by the workflow** and `Stop-Process` only when intending to stop that OS process.
11. **Prefer graceful stop and timeouts**, avoiding arbitrary forced kills.
12. **Do not rely on stale PIDs after a process exits**; guard against OS PID reuse.
13. **Do not use `disown`/`nohup` as a durability solution** for tasks that must survive logout/reboot.
14. **Limit concurrency**, controlling CPU/RAM/I/O and output buffers.
15. **Separate data stdout from diagnostics stderr/logs**, preventing interleaved background writes from corrupting parsers.
16. **Never evaluate untrusted input as shell code**, avoiding `eval`/`Invoke-Expression`.
17. **Define entrypoint/CI exit status** so any required task failure is clearly reflected.
18. **Test on the exact target OS/shell/version/namespace** and execution account privileges.

## 46. Self-Check Questions and Guided Answers

1. What is the core difference between an OS process and a shell job?
2. Is Bash job number `[1]` equal to PID 1?
3. Why can a pipeline be one job yet multiple processes?
4. How does `PGID` differ from PID?
5. What two information sources do `jobs` and `ps` query?
6. Why does `jobs` in terminal B not see terminal A's job?
7. What does `sleep 1 &` guarantee, and what does it not guarantee?
8. What does Bash `$!` represent after an asynchronous pipeline?
9. Can `wait PID` wait on any arbitrary process running on the machine?
10. How does `$?` after `wait` differ from `$?` right after `command &`?
11. Why should `fg`, `bg`, and Ctrl-Z not be treated as standard interfaces for CI scripts?
12. Which process group typically receives Ctrl-C in a POSIX terminal?
13. How do `Stopped` and `Done` differ?
14. How do `SIGTERM` and `SIGKILL` differ regarding cleanup opportunity?
15. Does `disown` make an OS process disappear?
16. Does `nohup` guarantee survival across reboot or automatic restarts?
17. Are orphan and zombie processes Bash shell jobs?
18. Why can a PID inside a container differ from its PID on the host?
19. Does PowerShell `Start-Job` return a process ID or a job object?
20. How do `Get-Job` and `Get-Process` differ?
21. Does `Wait-Job` guarantee valid output?
22. Why is `Receive-Job` a necessary step when retrieving job data?
23. Does `Start-ThreadJob` create a separate OS process per job?
24. Does `Start-Process` necessarily create a `Get-Job` record?
25. Is `Stop-Job` synonymous with `Stop-Process`?
26. Is there a contradiction between a job being `Completed` and a native code of 7?
27. Why should you not read the parent session's `$LASTEXITCODE` to infer the native exit code inside `Start-Job`?
28. If a task must survive logout/reboot, which management tool should be chosen?
29. Name three reasons not to use a PID saved yesterday to stop a process today.
30. Explain how to test two children—one returning 0 and one returning 7—so that CI receives a final failure.

**Hints:** (1) The OS manages processes, the shell manages job records; (2) no; (3) one pipeline consists of multiple commands/processes; (4) group ID groups multiple PIDs; (5) shell table vs. OS table; (6) different session/job table; (7) launches in background, does not guarantee success or longevity; (8) PID associated with latest asynchronous job/pipeline; (9) no, must be a waitable child/job; (10) wait receives completion outcome, `&` only launch; (11) depend on TTY/job control; (12) foreground process group; (13) paused vs. finished; (14) TERM permits cleanup, KILL does not; (15) no; (16) no; (17) no; (18) PID namespaces; (19) job object; (20) job subsystem vs. OS process list; (21) no; (22) output is stored in job streams; (23) typically no; (24) no; (25) no; (26) no, job state and business status are separate; (27) variables live in separate process/scope; (28) scheduler/service manager; (29) PID reuse, namespaces, different ownership/start time; (30) launch and save each PID, wait each child, aggregate errors, and exit non-zero at entrypoint.

**Key takeaway:** **A job is a unit of work managed by the shell or PowerShell job subsystem; a process is an execution entity managed by the operating system.** In Bash, a job can span an entire pipeline and have its own jobspec; use `jobs`/`fg`/`bg` for interactive job control, and `$!` and `wait` for background children in scripts. In PowerShell, `Start-Job` returns a job object; `Wait-Job`/`Receive-Job` manage lifecycle and data, while `Get-Process`/`Start-Process` operate on OS processes. Separating IDs, states, outputs, and scopes keeps scripts safe and testable; persistent tasks require a supervisor/scheduler, not just `&`.
