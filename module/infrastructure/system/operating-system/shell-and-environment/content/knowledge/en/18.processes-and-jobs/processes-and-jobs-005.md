# PID, Job Identifiers, and Task Tracking

## 1. Problem Statement and Learning Objectives

You run a long command in the terminal, continue doing other work, and then want to know **whether the command is still running**, **whether it succeeded or failed**, and **how to bring it back to the foreground or stop the exact process**. These three questions sound similar, yet they rely on three distinct sets of concepts: **PID**, **shell job**, and **completion status**.

Example in Bash:

```bash
sleep 5 &
pid=$!
printf 'Background process PID: %s\n' "$pid"
jobs -l
wait "$pid"
printf 'Exit code: %s\n' "$?"
```

`sleep 5` is simply a safe test: it waits a few seconds and exits. `$!` captures the PID of the newly launched asynchronous task; `jobs -l` displays entries tracked by the **current shell**; `wait` blocks and receives the **exit code**. You cannot obtain a process's success code merely by seeing that its PID exists.

This lesson belongs to the **Processes and Jobs** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module, aimed at mastering the shell, paths, quoting, environment variables, pipelines, exit codes, and process control across Bash and PowerShell for safe, testable automation.

After this lesson, you can:

1. Distinguish **PID**, **PPID**, **process group (PGID)**, **session (SID)**, and **job ID**.
2. Launch, list, suspend, and move jobs to foreground/background in compatible shells.
3. Use `$!`, `jobs`, `ps`, `wait`, and exit codes for their intended purposes.
4. Track processes responsibly, without confusing "still exists" with "making progress" or "completed successfully."
5. Understand the risks of **PID reuse**, zombie processes, lost parent–child links, and the limitations of PID files.
6. Distinguish **PowerShell background job ID** from **Windows process ID**, and use `Get-Job`, `Get-Process`, `Start-Process`, and `Wait-Job` in the proper context.

## 2. Identifiers: PID, PPID, PGID, SID, and Job ID

On POSIX/Unix systems, the kernel manages **processes**; the shell additionally manages **jobs** at the interactive session level.

| Symbol | Issuing/Managing Entity | Meaning | Usage Scope |
|---|---|---|---|
| **PID** | Operating system | Process ID: identifies a process within a given PID namespace | Listing processes, waiting on children, sending signals |
| **PPID** | Operating system | Parent Process ID: identifies parent process | Reading parent–child relationships |
| **PGID** | Operating system | Process Group ID: groups processes, typically for job control and signaling | Controlling a group when authorized |
| **SID** | Operating system | Session ID: groups one or more process groups within the same session | Controlling terminal, session |
| **Job ID** (`%1`, `%2`...) | Current shell | Label for a job managed by the shell | `jobs`, `fg`, `bg`, `kill %1` in supporting shells |
| **Exit status** | Process/shell | Completion outcome, typically 0 or non-zero | `wait`, `$?`, conditionals in scripts |

**A PID is not a job ID.** For instance, `%1` means "job number 1" of the current shell, **not PID 1** of the operating system. Job IDs can be reassigned once a job finishes and can mean something entirely different in another terminal. PIDs can also be reused by the operating system after a process terminates.

```mermaid
flowchart TD
    T["Interactive terminal / shell"] --> J["Job %1: pipeline"]
    J --> P1["Process A — PID 4201"]
    J --> P2["Process B — PID 4202"]
    P1 --- G["Same process group / PGID"]
    P2 --- G
    T --> J2["Job %2: a background command"]
    J2 --> P3["Process C — PID 4210"]
```

PID numbers in the diagram are **examples only**, not live system values. A job can contain **multiple processes**, especially in pipelines. Processes sharing a process group can be controlled as a group using signals, though details of PGID, terminal, and job control depend on the shell and OS.

### 2.1. A PID Is Unique Only Within One Namespace and at One Point in Time

Linux has **PID namespaces** (e.g., containers): the same process can have different PIDs when viewed from inside a container versus from the host. On standard systems, a PID identifies a process **while it exists**, not as a permanent task identifier. For long-term tracking, combine start time, owner, command, or an orchestrator-assigned ID.

### 2.2. A Process Existing Does Not Mean "Program Doing Useful Work"

A process may be running on CPU, sleeping on I/O, stopped by a signal, waiting on a lock, or sitting as a zombie after exiting. Seeing a row in `ps` **does not prove** the application is making progress. Conversely, completed work may already be purged from the shell's job table, so you cannot re-query `jobs` later for its full result.

## 3. Process Lifecycle and Observable States

A launch-and-track flow can be illustrated as:

```mermaid
flowchart LR
    A["Shell invokes program"] --> B["Process created"]
    B --> C["Running / Sleeping / Stopped"]
    C -->|"completes, exit"| D["Terminated"]
    D --> E["Parent collects status via wait"]
    D --> F["May briefly appear as zombie"]
    F --> E
    C -->|"termination signal"| D
```

Key states to distinguish:

- **Running:** executing or ready to be scheduled on CPU; does not necessarily mean 100% CPU usage.
- **Sleeping/Waiting:** waiting for timer, network, I/O, locks, etc.; usually normal.
- **Stopped:** suspended by job control/signal; not finished.
- **Zombie:** child process has terminated, but parent has not collected its exit info; no longer runs application code, though its PID may still appear in the process table.
- **Orphan:** process whose original parent exited and was adopted by an appropriate managing process; does not mean it automatically stopped.

**Runtime state** and **exit status** are separate concepts. Exit status is meaningful only once a process completes and is retrieved via an appropriate mechanism; a normal `ps` snapshot cannot tell you whether a program will eventually exit 0.

## 4. Inspecting Shell and Child PIDs in POSIX sh/Bash

In a POSIX shell:

```sh
printf 'Current shell PID: %s\n' "$$"
printf 'Parent PID per shell info (if any): %s\n' "${PPID:-khong-co}"
```

`$$` is a special parameter giving the shell's PID per shell rules. `PPID` is a common variable in Bash and several shells, though **not universal across all POSIX sh environments**; extracting PPID depends on the specific shell.

Bash additionally provides `BASHPID`:

```bash
printf 'Outside: $$=%s; BASHPID=%s\n' "$$" "$BASHPID"
(
    printf 'Inside subshell: $$=%s; BASHPID=%s\n' "$$" "$BASHPID"
)
```

In Bash, `$$` may remain the original shell's PID inside a subshell, while `BASHPID` reflects the PID of the Bash process executing **at that location**. Do not use `$$` as "the PID of every current Bash block" when subshells or pipelines are involved.

### 4.1. `$!` Is the PID of the Most Recently Launched Background Task

```sh
sleep 2 &
child_pid=$!

printf 'sleep PID: %s\n' "$child_pid"
wait "$child_pid"
child_status=$?
printf 'Exit code: %s\n' "$child_status"
```

For a single asynchronous command, `$!` is normally the PID of the newly launched process. For a backgrounded pipeline, rules for `$!` and the job's processes are more involved; **do not assume `$!` lists every PID in a pipeline**.

Save the PID **immediately after `&`** before launching another background job; similarly, save `$?` **immediately after `wait`** if needed for diagnostics. `$!` does not give you a PID you can query forever once the shell forgets the job.

## 5. Terminal Job Control: `jobs`, `fg`, `bg`

Job-control operations are normally performed in an **interactive shell with job control enabled** (such as standard interactive Bash). They are not multi-host orchestration APIs or long-lived service managers.

A safe test session in a Bash terminal:

```bash
sleep 60 &
jobs
jobs -l
```

Illustrative output (numbers will differ on a real machine):

```text
[1]+  Running                 sleep 60 &
[1]+  4201 Running            sleep 60 &
```

In Bash:

| Syntax | Purpose | Condition |
|---|---|---|
| `jobs` | List jobs managed by the **current shell** | Must run in that exact shell |
| `jobs -l` | Also display PID info | Suitable for Bash/job control |
| `jobs -p` | Print PID/process-group leader associated with jobs | Not a complete list of every PID in all pipelines |
| `fg %1` | Bring job 1 to foreground | Job still exists in shell and job control is available |
| `bg %1` | Resume stopped job 1 in background | Job is currently in stopped state |
| `%+` / `%-` | Current job / previous job | Jobspec notation in compatible shells |

**Try foreground:** run `fg %1` on the `sleep 60` job, then press **Ctrl+C** to interrupt the test. **Try stop:** run `sleep 60` in the foreground and press **Ctrl+Z**; run `jobs` to observe `Stopped`, then `bg %1` to resume in the background or `fg %1` to return to the foreground.

Ctrl+C and Ctrl+Z are delivered by terminal/job control to the **foreground process group** when supported; they are not the same as a script explicitly signaling a specific PID.

### 5.1. Job ID Belongs to the Current Shell, Not System-Wide

If you open two Bash terminals, both can have `%1` simultaneously, referring to **two different jobs**. Job numbers can be reassigned once a job finishes. Running `jobs` in a new shell does not list work started in an old shell, even if those processes still live at the OS level.

In non-interactive scripts, job control is normally **disabled by default**. Bash can still track background commands and `wait` on them, yet **do not assume `fg`/`bg` work** as in an interactive terminal.

### 5.2. Never Treat `%1` as a PID

```bash
# In a Bash terminal that has job number 1:
jobs -l
fg %1
```

`%1` is a *jobspec*, resolved by Bash within the current shell. Certain shell builtins like `kill` may accept a jobspec; however, a native program expecting a PID argument typically **does not understand** `%1`. Look up the actual PID via `jobs -l` / `ps` when interfacing with the OS or external tools.

## 6. Waiting for the Right Child and Capturing Exit Status With `wait`

Launching with `&` and reading `$!` confirms only that **the shell started an asynchronous task**, not that the child command succeeded. The exit code of an asynchronous list at launch time is usually 0; to learn the final outcome, you must `wait`:

```sh
( sleep 1; exit 7 ) &
started=$?
pid=$!

printf 'PID=%s; launch operation code=%s\n' "$pid" "$started"

wait "$pid"
finished=$?
printf 'Completion code=%s\n' "$finished"
```

The `finished` output in this example is **7**. `started` is normally 0 and is not the final code. Never read `$?` right after `sleep 1 &` to conclude the background task succeeded; wait for the final result using `wait`.

**Scope of `wait`:** a shell can reap statuses of asynchronous children managed by **itself**. It is not a utility to watch arbitrary PIDs started by another terminal, daemon, or process. For a PID that is not a known child/job, `wait PID` typically cannot retrieve an exit status and may return 127 per shell rules.

### 6.1. Waiting on Multiple Children and Preserving Individual Statuses

Example runnable in Bash (no heavy load tools required):

```bash
#!/usr/bin/env bash

( sleep 1; exit 0 ) &
p1=$!

( sleep 2; exit 3 ) &
p2=$!

failed=0
for pid in "$p1" "$p2"; do
    if wait "$pid"; then
        printf 'Child %s: succeeded\n' "$pid"
    else
        rc=$?
        printf 'Child %s: error code %s\n' "$pid" "$rc" >&2
        failed=1
    fi
done

exit "$failed"
```

The script waits on **both PIDs**, reports specifically which process returned 3, and then exits with overall code **1**. If you need to preserve each child's exact failure code instead of a binary flag, store them in an array or separate log keyed by PID.

With `set -e` enabled, a failing `wait` outside a conditional context can abort the script **before** waiting on other children. The `if wait "$pid"; then ... else ... fi` pattern avoids that and lets you collect the error code.

### 6.2. Bash `wait -n` and `wait -p` (Not POSIX sh)

In modern Bash, `wait -n` waits for **one** next child task to finish rather than a specific PID; `wait -p VAR` in supporting versions records the completed task's identifier. These are handy for worker pools, but are not universal POSIX sh.

```bash
#!/usr/bin/env bash

sleep 1 &
p1=$!
sleep 2 &
p2=$!

if wait -n "$p1" "$p2"; then
    printf 'At least one child completed successfully\n'
else
    rc=$?
    printf 'A child returned %s or could not be waited on\n' "$rc" >&2
fi

# In real applications, continue collecting remaining child statuses
# using a PID tracking strategy matching your Bash version.
```

This example illustrates the **meaning** of `wait -n`, not a complete collector for every child's code: whichever PID `wait -n` reaped must be tracked so you do not re-wait on it or lose its status. For portable code, use `wait "$p1"`, `wait "$p2"`, or a task orchestration framework with an explicit contract.

### 6.3. Why Calling `wait` After the Original Shell Exited Cannot Recover Status

Job IDs and exit-status tables held by a shell have limited lifetimes. If a task was started by a shell that already exited, or you switch to another shell to run `wait`, the new shell **is not the managing parent** and cannot retrieve historical exit statuses from a bare PID number. For tasks tracked across logouts, use a **task manager** or design durable output/status persistence.

## 7. A Pipeline Can Be One Job Yet Have Multiple PIDs

Consider in Bash:

```bash
printf 'a\nb\n' | sort | wc -l
```

This is a multi-stage pipeline that can be organized into **one job** when the shell has job control enabled. The kernel may run each external command in a separate process, yet you should not assume every component always has an identically observable PID: builtins, functions, shell optimizations, and `lastpipe` settings can affect it.

Example of a background pipeline lasting long enough to observe:

```bash
sleep 20 | cat &
last_pid=$!
jobs -l
printf 'PID saved from $!: %s\n' "$last_pid"
```

In an interactive shell, `jobs -l` may show **multiple PIDs belonging to one job**. `$!` helps the shell track the asynchronous work, yet **is not a full list of PIDs** and does not give you the exact PGID for every kind of pipeline.

To collect a pipeline's exit result once finished:

```bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'Pipeline with pipefail returned: %s\n' "$rc"
)
```

In default Bash, a pipeline takes the exit status of its **last** element; with `pipefail` enabled, the status is the non-zero code of the rightmost failing element, or 0 if all succeed. An **overall job/pipeline** status does not automatically supply every individual process's code.

Bash also provides `PIPESTATUS` holding the statuses of the most recently executed foreground pipeline's stages:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf 'Element statuses: %s\n' "${codes[*]}"
```

The typical output is `1 0 1`. You must copy `PIPESTATUS` **immediately after the pipeline**: a subsequent logging command will overwrite it. `PIPESTATUS` is Bash-specific and unavailable in strict POSIX sh.

**Do not confuse:** `jobs` reports shell-level job state (Running/Stopped/Done), whereas `PIPESTATUS` reports exit codes of the most recent completed pipeline stages. Those two sources answer **two different questions**.

## 8. Observing OS Processes With `ps` and Companion Tools

`jobs` returns entries belonging to the **current shell**. To inspect processes outside the shell or inspect parent–child relationships, use OS tools. On Linux with `procps`:

```bash
sleep 30 &
pid=$!

ps -o pid,ppid,pgid,sid,stat,etime,args -p "$pid"
wait "$pid"
```

Common column meanings:

| Field | Meaning |
|---|---|
| `PID` | Process ID |
| `PPID` | PID of parent process |
| `PGID` | Process group ID |
| `SID` | Session ID |
| `STAT` | Process state, optionally with extra characters |
| `ETIME` | Elapsed time since process creation |
| `ARGS` | Command line/argv as visible to the tool and kernel |

For instance, `STAT` commonly includes `R` (running/runnable), `S` (sleeping), `D` (uninterruptible sleep, often I/O-related), `T` (stopped), and `Z` (zombie). **Exact definitions and flags depend on the OS and `ps` version.**

Additional helpful tools on Linux:

```bash
# Inspect all processes in system format.
ps -ef

# Find processes by name and show command line (requires suitable procps package).
pgrep -af 'sleep'

# Monitor CPU/memory of one PID (if compatible top is available).
top -p 12345

# Inspect the process tree (if pstree is installed).
pstree -p
```

PID `12345` is only a placeholder, **not** a recommended target to touch. Utilities `pgrep`, `top`, and `pstree` are not guaranteed on every Unix system, and options differ on macOS/BSD.

### 8.1. PID and Elapsed Time Do Not Accurately Measure Business Progress

If `ps` shows `sleep` in state `S`, that is normal: the process is waiting on a timer. If a data-processing program still has an active PID and increasing `ETIME`, you know only that it **has not disappeared from the process table**, not how many records it has processed.

For tasks needing progress measurement, the application should emit **structured progress** to stderr/logs or expose an endpoint/metric, rather than guessing remaining work from PID, CPU%, or `Running` status.

### 8.2. Pipeline and Child PIDs Can Shift

A program can `fork`/`exec` multiple children, which in turn spawn grandchildren. The PID saved from `$!` typically identifies only the **direct task** launched by the shell, not automatically every descendant. A parent process exiting early also does not prove all grandchildren exited; that is why complex services/jobs require **process groups, cgroups, containers, or job objects** rather than a single PID.

## 9. Checking Liveness: What Does `kill -0` Mean?

On POSIX, sending signal number **0** does not actually send a kill signal; it tests whether a PID exists and the caller **has permission to signal it** in context:

```sh
sleep 3 &
pid=$!

if kill -0 "$pid" 2>/dev/null; then
    printf 'PID %s can currently be inspected/signaled\n' "$pid"
else
    printf 'PID %s not observable or insufficient permissions\n' "$pid" >&2
fi

wait "$pid"
```

**Important limitations:**

1. `kill -0` succeeding **does not say the process is doing useful work**: it could be sleeping, stopped, or still present as a zombie.
2. `kill -0` failing does not always mean "no such process": it could be due to **insufficient permissions**, PID namespaces, or state changing between operations.
3. PIDs can be **reused**: a successful check later may point to **a completely different process**.
4. Checking `kill -0` before acting is a **TOCTOU** pattern; for sensitive processes, use kernel/process handles or a task manager with stronger identity binding.

**Do not use `kill -0` as a substitute for `wait`** to determine whether a task succeeded or failed. If it is a child of your script and you need its exit status, `wait` is the proper mechanism.

## 10. Controlled Signaling: Stop, Resume, and Terminate

On Unix systems, a program can receive signals sent by the terminal or another process:

| Signal | Basic Meaning | Characteristics |
|---|---|---|
| `SIGINT` | Interrupt request, usually from foreground Ctrl+C | Many programs catch/handle it |
| `SIGTERM` | Orderly termination request | Can be caught for cleanup |
| `SIGKILL` | Forces kernel to terminate process | Cannot be caught or ignored |
| `SIGSTOP` | Forces suspension | Cannot be caught or ignored |
| `SIGCONT` | Resumes a stopped process | Resumes execution |
| `SIGHUP` | Tied to session/terminal hangup; some apps use for reload | Application-dependent behavior |

Test only on a process **just launched by your current shell**:

```sh
sleep 30 &
pid=$!

kill -STOP "$pid"
kill -CONT "$pid"
kill -TERM "$pid"

wait "$pid"
code=$?
printf 'Code after sleep terminated: %s\n' "$code"
```

After SIGTERM, the code is typically non-zero; exact value depends on shell/OS and how the app handles signals. Do not treat 143 (common for SIGTERM on Linux/Bash) as universal. For real tasks, **prefer standard shutdown mechanisms / SIGTERM before SIGKILL**: SIGKILL prevents cleanup/traps from running, leaving resources and data half-finished.

### 10.1. Signaling a Process Group Differs From Signaling One PID

When pressing **Ctrl+C**, the terminal normally sends SIGINT to the **foreground process group**. By contrast, `kill -TERM "$pid"` signals a single specified process, not automatically all descendants. Tools may allow targeting an **entire process group** via PGID and special syntax, yet picking the wrong PGID can hit many processes.

**Do not test group-signaling commands on shared or production machines.** For containers, services, and complex jobs, use a service manager/cgroup/job object rather than stitching PIDs together manually. A job **Stopped** by Ctrl+Z is still alive, may hold locks, and makes no progress until receiving SIGCONT or being moved back to foreground/background.

## 11. PID Files and the Risk of PID Reuse

Some programs write a PID to disk so another process can find it:

```sh
# Run only in a controlled test directory.
sleep 10 &
pid=$!
printf '%s\n' "$pid" > './demo.pid'
wait "$pid"
```

`demo.pid` holds **only a number**; it **does not** create a lock, guarantee a single instance, record exit status, or clean up stale PID files automatically.

Failure modes:

1. The process exited, leaving a stale PID file behind.
2. The kernel reassigned the PID to a **different** process, so `kill` hits the wrong target.
3. Two instances write to the same PID file, overwriting the first instance's info.
4. The file is modified by an untrusted user or read from another PID namespace.
5. The program forks into a daemon, making the wrapper's `$!` PID differ from the main process PID.

**Never read an untrusted PID file and run `kill -KILL`.** For reliable process management, combine task ID, ownership, start time, lock/lease, or a stable process handle (such as Linux `pidfd` where supported).

### 11.1. Check-Then-Act May Already Be Too Late

The sequence "read PID → `kill -0` → `kill -TERM`" has a **race window (TOCTOU)**. The process can exit, its PID get reused, or permissions change before the third call. Repeatedly running `ps` does not turn a numeric PID into a reuse-proof handle.

To inspect outcomes after an old terminal has closed, write status/timestamp logs or use an orchestrator with **completion records**; a PID file cannot replace result persistence.

## 12. After Closing the Terminal: `nohup`, `disown`, and Service Managers

Running with `&` does **not** guarantee a task stays alive after logout. Ending a session can trigger SIGHUP, close descriptors, or cause the shell/session manager to stop jobs.

On systems with `nohup`, example in a demo directory:

```sh
nohup sleep 10 > './sleep-demo.log' 2>&1 < /dev/null &
pid=$!
printf 'Demo PID: %s\n' "$pid"
```

`nohup` generally helps ignore SIGHUP. The example explicitly redirects stdin/stdout/stderr away from the terminal. **It does not provide automatic restarts, health checks, job history, or survival across reboots.**

In interactive Bash, `disown` removes a job from the jobs table; `disown -h` marks a job not to receive shell-sent HUP where supported. This is Bash-specific, not universal POSIX sh. After `disown`, do not assume the shell can still `jobs`/`wait` on it as before.

| Need | Better-Suited Mechanism |
|---|---|
| Run a few background tasks and wait inside a script | `&`, `$!`, `wait` |
| Move terminal jobs to background / back to foreground | `jobs`, `bg`, `fg` |
| Demo command that should survive terminal close | `nohup` or an appropriate session |
| Service needing auto-restart and health checks | `systemd` or a service manager |
| Scheduled task | `cron`, systemd timer, Windows Task Scheduler |
| CI or multi-node task | CI scheduler, container/job queue |

These mechanisms are not equivalent: execution privileges, environment variables, logging, PID namespaces, and error reporting differ. Never use shell job control as a production daemon manager.

## 13. Bash Pattern for Tracking Tasks With Logical Labels and Exit Codes

A program can assign **business labels** to each task, separate from PIDs and job IDs:

```bash
#!/usr/bin/env bash

# Omit set -e to actively collect results from both children.
labels=( 'extract' 'transform' )
pids=()

( sleep 1; exit 0 ) &
pids+=( "$!" )

( sleep 2; exit 4 ) &
pids+=( "$!" )

failed=0
for i in "${!pids[@]}"; do
    pid="${pids[i]}"
    label="${labels[i]}"

    if wait "$pid"; then
        printf 'OK job=%s pid=%s\n' "$label" "$pid"
    else
        rc=$?
        printf 'FAIL job=%s pid=%s code=%s\n' "$label" "$pid" "$rc" >&2
        failed=1
    fi
done

if (( failed != 0 )); then
    printf 'At least one task failed\n' >&2
    exit 1
fi
printf 'All tasks completed\n'
```

The script waits for both children, prints `FAIL` for label `transform` with code 4, and returns overall code 1. Labels `extract` and `transform` are **logical IDs**, not Bash `%1`/`%2` or kernel PIDs. Mapping label → PID → exit status makes logs readable and independent of PID reassignment across runs.

This pattern calls `wait` in declaration order, so if the first child runs long, logs may print late even if the second child failed earlier; large systems need explicit timeout, cancellation, progress, and completion-time logging policies.

### 13.1. Timeout Is Not a Property of a PID

On Linux with GNU `timeout`:

```bash
timeout 5s sleep 20
rc=$?
printf 'timeout/sleep code: %s\n' "$rc"
```

GNU `timeout` typically returns **124** when the time limit expires under default configuration; options like `--preserve-status` change the code's meaning. A child program can also exit 124 on its own. `timeout` is not a universal POSIX sh utility and may be absent on some Unix/Windows environments.

For real workloads, timeouts also involve terminating an entire process tree, graceful shutdown periods, partial writes, and rollback. Do not use an infinite `kill -0` loop in place of a proper process manager.

## 14. PowerShell on Windows: Process ID Differs From Job ID

PowerShell has OS **processes** and PowerShell-managed **background jobs**. Both object types may expose an `Id` property, yet **their identifiers are not interchangeable**.

| PowerShell Object / Command | Identifier Type | Meaning |
|---|---|---|
| `$PID` | OS PID | PID of the process running the PowerShell session |
| `Get-Process` | `Process.Id` | Windows Process ID |
| `Start-Process -PassThru` | `Process.Id` | PID of newly launched native process |
| `Start-Job` | `Job.Id` | ID of the **PowerShell job** in the session |
| `Get-Job` | `Id`, `InstanceId` | Session job ID and instance GUID |
| `Get-CimInstance Win32_Process` | `ProcessId`, `ParentProcessId` | System PID/PPID |

In PowerShell:

```powershell
"PowerShell session PID: $PID"
Get-Process -Id $PID | Select-Object Id, ProcessName, StartTime
```

`$PID` is a PowerShell automatic variable, not Bash's `$$`. `StartTime` may require permissions and not be readable for every process.

### 14.1. Tracking Native Processes via `Start-Process -PassThru`

Example merely creating a Windows `cmd.exe` process returning code 7:

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'exit /b 7' -PassThru -Wait
"Native PID: $($proc.Id)"
"Completion code: $($proc.ExitCode)"
```

`-PassThru` returns a `System.Diagnostics.Process` object; `-Wait` waits for completion; `ExitCode` is the **native exit code**, here 7. An exited process may no longer show up in `Get-Process -Id`, so you cannot recover historical exit codes just by looking up the PID after the process disappears.

To launch first and wait later:

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'ping -n 3 127.0.0.1 >nul' -PassThru
"Started PID $($proc.Id)"
$proc.WaitForExit()
"ExitCode: $($proc.ExitCode)"
```

Here `WaitForExit()` waits on the returned process object. `Wait-Process -Id` can also wait for a PID, but it **does not return the native exit code**; if you still hold a valid process object, read `ExitCode` after completion.

**Important distinction:** `$LASTEXITCODE` is the exit code of a native command invoked **directly** in the PowerShell session per automatic variable rules; do not assume it reflects a process launched via `Start-Process`. With `Start-Process -PassThru`, read `$proc.ExitCode` after waiting.

### 14.2. Checking Whether a PID Exists

```powershell
$targetPid = 12345  # Illustrative PID, not a request to stop.
$proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue

if ($null -eq $proc) {
    'PID not visible; may have exited or insufficient permissions.'
} else {
    $proc | Select-Object Id, ProcessName, CPU, StartTime
}
```

The `CPU` property is **total CPU time** in `Get-Process`, not instantaneous CPU percentage. `StartTime` and certain fields may be permission-restricted. Like Linux, Windows PIDs can also be **reused**; querying a PID later does not guarantee it is still the same task.

### 14.3. Reading Parent–Child Relationships on Windows

```powershell
Get-CimInstance -ClassName Win32_Process |
    Select-Object ProcessId, ParentProcessId, Name, CommandLine
```

Permissions may restrict results; `CommandLine` can contain sensitive arguments like tokens or passwords, so do not log or publish it wholesale. PPID reflects creation relationship at a point in time and does not prove the parent process is still alive.

### 14.4. `Wait-Process` and Timeouts

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'ping -n 3 127.0.0.1 >nul' -PassThru
try {
    Wait-Process -Id $proc.Id -Timeout 10 -ErrorAction Stop
    "Finished: ExitCode=$($proc.ExitCode)"
}
catch {
    Write-Warning "Could not wait: $($_.Exception.Message)"
}
```

If it times out, `Wait-Process` failing **does not mean the process stopped**; it may still be running. To cancel, implement an explicit stop branch verifying the exact process/handle and permissions. `Stop-Process` can terminate one process without guaranteeing graceful cleanup or stopping the entire child tree.

## 15. PowerShell `Start-Job`: Job ID Is Not a Windows PID

PowerShell provides background jobs for script blocks and asynchronous tasks. Common cmdlets include `Start-Job`, `Get-Job`, `Wait-Job`, `Receive-Job`, `Stop-Job`, and `Remove-Job`.

```powershell
$job = Start-Job -Name 'demo-sleep' -ScriptBlock {
    Start-Sleep -Seconds 2
    'RESULT: completed'
}

"Job ID: $($job.Id)"
"Job InstanceId: $($job.InstanceId)"
Get-Job -Id $job.Id | Select-Object Id, Name, State, HasMoreData

$null = Wait-Job -Job $job
Get-Job -Id $job.Id | Select-Object Id, State, HasMoreData
Receive-Job -Job $job
Remove-Job -Job $job
```

`Job.Id` is the **PowerShell job ID** scoped to the session/job repository; `InstanceId` is the job instance's GUID. They are **not** OS PIDs. Never pass `$job.Id` to `Stop-Process -Id` or `taskkill /PID`: you could stop a completely unrelated Windows process.

### 15.1. Tracking PowerShell Job State

| Common `State` | Meaning |
|---|---|
| `NotStarted` | Not started yet |
| `Running` | Running |
| `Completed` | Completed per job runtime |
| `Failed` | Job reported failure |
| `Stopped` | Stopped/canceled |
| `Blocked`, `Disconnected`, `Suspended` | Can appear for supporting job/remote job types |

`Completed` **is insufficient** to prove all business work succeeded: a script block may emit non-terminating errors and continue, or produce invalid output. Inspect `State`, the error stream, received data, and postconditions.

### 15.2. `Wait-Job`, `Receive-Job`, and Job Cleanup

`Wait-Job` waits for the job to finish, yet **does not automatically deliver business data** to the caller's pipeline. `Receive-Job` retrieves data/errors buffered by the job. Normally, reading results **consumes** that buffered data; `Receive-Job -Keep` retains it for subsequent reads, though reading multiple times can cause the caller to process **duplicate** output.

```powershell
$job = Start-Job -Name 'config-check' -ScriptBlock {
    if (Test-Path -LiteralPath '.\config.txt') {
        'CONFIG_OK'
    } else {
        throw 'Missing config.txt'
    }
}

$null = Wait-Job -Job $job
if ($job.State -ne 'Completed') {
    Receive-Job -Job $job -ErrorAction Continue
    Write-Warning "Job in state $($job.State)"
} else {
    Receive-Job -Job $job
}
Remove-Job -Job $job
```

The relative path `.\config.txt` inside the job resolves relative to the **job's execution environment**, not guaranteed to match the caller or a remote session. When depending on specific files, pass **absolute paths** and configurations/arguments explicitly via job parameters rather than relying on working directory or unpassed variables.

### 15.3. `Stop-Job` Differs From `Stop-Process`

```powershell
$job = Start-Job -ScriptBlock { Start-Sleep -Seconds 30 }
Stop-Job -Job $job
Get-Job -Id $job.Id | Select-Object Id, State
Remove-Job -Job $job
```

`Stop-Job` stops a **PowerShell job** object per job type/provider. `Stop-Process` stops a **native process**. A job can spawn child processes; canceling the job does not guarantee all descendants terminate as business logic requires.

Both Windows PowerShell 5.1 and PowerShell 7 share the core job cmdlets, though capabilities vary by environment/job type. In PowerShell, `&` **before** a path is the *call operator*; PowerShell 6+ also supports `&` at the **end** of a pipeline/statement to run a background job in suitable contexts. Do not confuse either with POSIX sh or CMD `&`.

A PowerShell job ID **is not durable across sessions, machines, or reboots by default**. For long-term tracking, use Task Scheduler, a queue, or a job engine with real state persistence; the `InstanceId` GUID does not automatically make an ordinary job persistent history.

## 16. CMD and Windows Job Objects: Similar Terms, Different Mechanisms

Command Prompt lacks Bash-equivalent `jobs`, `fg`, and `bg` builtins. On Windows, use `tasklist` to list PIDs and `taskkill` to request stopping processes:

```bat
tasklist
tasklist /FI "PID eq 12345"
```

PID `12345` is a **placeholder** only. `tasklist` output varies by system locale, Windows version, and permissions, so avoid building critical parsers tied to a single display layout.

To stop a PID **verified to belong to a task you manage**, CMD syntax is:

```bat
rem Syntax illustration; DO NOT run on unverified PIDs.
taskkill /PID 12345
```

`/F` forces termination; `/T` targets child processes per the tool's implementation. Both risk losing in-flight data. Never run `taskkill /F /T` to "clean everything up" without clearly identifying the root PID and impact scope.

### 16.1. `start` and `start /wait` Do Not Create Bash Job IDs

In CMD:

```bat
start "" notepad.exe
start "" /wait notepad.exe
```

`start` interprets the first quoted string as the **window title**; `""` provides an empty title so a path with spaces is not mistaken for a title. `start /wait` makes CMD wait for the program accordingly, without issuing a Bash-like `%1` jobspec. This example may open a Notepad window; **test only when you intend to interact with the GUI**.

In CMD, `&` is a **sequential command separator**. In POSIX sh, `&` launches an asynchronous list; in PowerShell, leading `&` is the call operator. Never copy a command verbatim assuming all three environments behave the same.

### 16.2. Windows Job Objects Differ From PowerShell Jobs

The Windows kernel also provides **Job Objects** to set limits, group, and manage multiple processes via OS APIs. They are **not** synonymous with PowerShell `Job.Id`, Bash `%1`, or CMD batches. Supervisors/containers may use Job Objects to manage resources and child lifecycles; calling `Start-Job` does not mean you are directly utilizing all kernel Job Object controls.

## 17. Common Pitfalls and Decision Table

| Symptom | Likely Cause | Action |
|---|---|---|
| Typing `fg %1` in a new terminal says job not found | Job ID belongs only to the creating shell | Return to the old shell or find the corresponding PID/manager |
| PID still exists yet program makes no progress | Process may be sleeping/stopped/blocked on I/O | Check `ps`, progress logs, health metrics |
| `jobs` does not show a still-running process | Process was started in another shell, or job was disowned | Use OS process tools; do not treat `jobs` as system-wide |
| `$!` does not hold every PID in a pipeline | A job can contain multiple processes | Use `jobs -l`/`ps` and process groups when appropriate |
| `wait 12345` says not a child | PID is not among the jobs/children managed by this shell | Use the originating manager; do not force `wait` on an arbitrary PID |
| `kill -0` returns 0 yet job already finished | Could be a zombie or a reused PID | Rely on `wait`, process handles, and metadata |
| Script sees only code 0 after `&` | That is the asynchronous launch status | Save `$!` then `wait` for the final code |
| Job stopped after Ctrl+Z | Currently Stopped, not completed | `bg`/`fg`/SIGCONT when appropriate |
| One child failed yet script still reports "done" | Read the trailing log command's code or waited on only one child | Collect exit status per PID and verify postconditions |
| Used `nohup` yet task does not survive reboot | `nohup` only addresses `SIGHUP`, not service management | Use a service manager/scheduler |
| PID file has a number that no longer matches the task | Stale PID, reuse, concurrent writes | Use locks/leases, start time, or a handle-holding manager |
| Used PowerShell `Job.Id` with `taskkill` | Confused job ID with OS PID | Use `Stop-Job` for jobs or `Process.Id` for native processes |
| PowerShell job reports `Completed` yet result is empty | Forgot `Receive-Job`, or script block emitted no output | Check `HasMoreData`, streams, and data |
| `Wait-Process` finishes with no exit code | Wait cmdlet does not return application exit code | Retain Process object and read `ExitCode` |
| `tasklist` sees multiple processes with the same name | Executable name does not identify an instance | Cross-check PID, command, start time, and owner |

### Choosing a Tool Based on Your Question

| You Want to Know... | POSIX/Bash | PowerShell/Windows |
|---|---|---|
| What is the current shell/session PID? | `$$`, Bash `BASHPID` | `$PID` |
| What is the PID of a newly backgrounded task? | `$!` right after `&` | `(Start-Process -PassThru).Id` |
| Which jobs in the shell are running? | `jobs -l` | `Get-Job` |
| Move a job to foreground/background? | `fg`/`bg` when job control is active | No general equivalent for all PowerShell jobs |
| With what code did a child complete? | `wait "$pid"` then `$?` | `Process.WaitForExit()` and `Process.ExitCode` |
| Inspect OS processes? | `ps`, Linux `pgrep`/`top` | `Get-Process`, `tasklist` |
| Retrieve output from a background job? | Explicit stdout/files/pipes and `wait` status | `Receive-Job` |
| Stop work in a controlled manner? | `kill -TERM` or service manager | `Stop-Job` or `Stop-Process` of matching type |

**Never use a PID as an immutable identifier key.** With every tool, answer "is this definitely the process I created?" before sending signals or stopping processes, especially on shared machines or when a PID was stored long ago.

## 18. Guided Practice With Answers

### Exercise A — Classifying PID, Job ID, and Exit Status

An interactive Bash session prints:

```text
[1]+  4210 Running    sleep 30 &
```

**Question:** What do `1`, `4210`, and `0` (if `wait` later returns 0) represent?

**Answer:** `1` is the job number in the shell, referencable as `%1` in job-control commands; `4210` is the OS PID of the process in this example; `0` is the exit status of successful completion. Never pass `fg 4210` in place of `fg %1` or `kill -TERM 1` to "stop job 1."

### Exercise B — Getting PID and Completion Code of a Background Command

Run in POSIX sh/Bash:

```sh
( sleep 1; exit 5 ) &
pid=$!
wait "$pid"
rc=$?
printf 'pid=%s rc=%s\n' "$pid" "$rc"
```

**Answer:** PID is an OS-assigned number that changes across runs; `rc` is **5**. If you print `$?` immediately after `&`, that initial status may be 0, **not reflecting** the child's later failure upon termination.

### Exercise C — Codes of Two Independent Background Processes

```bash
( exit 0 ) &
p1=$!
( exit 9 ) &
p2=$!

wait "$p1"
rc1=$?
wait "$p2"
rc2=$?
printf 'A=%s B=%s\n' "$rc1" "$rc2"
```

**Answer:** `A=0 B=9`. A script checking only `wait "$p1"` misses the second child's failure. To report an overall status, define an "all succeed" or "tolerate certain errors" policy.

### Exercise D — Is a Stopped Job Still Working?

In a Bash terminal, run `sleep 60`, press **Ctrl+Z**, then enter:

```bash
jobs
bg %1
jobs
fg %1
```

**Answer:** After Ctrl+Z, the job is typically `Stopped`; `bg %1` resumes it in the background, and `fg %1` brings it back to the foreground. Press **Ctrl+C** after `fg` to abort the test if you do not want to wait 60 seconds. Job number `%1` is valid only if it is actually job 1 of the **current terminal**; check `jobs` first.

### Exercise E — One Pipeline, Multiple Processes, One Combined Code

Run:

```sh
false | true
printf 'Pipeline code: %s\n' "$?"
```

**Answer:** Under default POSIX sh/Bash, the code is typically **0** because the **last** stage `true` succeeded. In Bash with `set -o pipefail`, the code becomes **1**. This shows why a multi-process job/pipeline cannot be summarized by "the first process's PID" or assumed to surface every failure automatically.

### Exercise F — Does `kill -0` Check Progress?

```sh
sleep 5 &
pid=$!

if kill -0 "$pid" 2>/dev/null; then
    printf 'PID is observable/signalable\n'
fi
wait "$pid"
```

**Answer:** No. `kill -0` checks signaling permission and existence in context; it does not measure progress or return final exit status. `sleep` can legitimately be **Sleeping** while still being a valid process. Only `wait "$pid"` retrieves the completion status of the shell's child.

### Exercise G — Why Can a PID File Be Unsafe?

Suppose an application writes `4711` to `app.pid`; two days later an admin runs `kill -TERM 4711` without any further checks.

**Answer:** PID 4711 may have been reused by the kernel for a **different** process. The PID file could also be stale or tampered with. Verify identity/owner/start time and prefer a manager holding handles/locks; never signal solely from an old stored number.

### Exercise H — Distinguishing PowerShell `Process.Id` and `Job.Id`

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'DONE'
}
"PowerShell job number: $($job.Id)"
$null = Wait-Job -Job $job
Receive-Job -Job $job
Remove-Job -Job $job
```

**Answer:** `$job.Id` is the ID of a **PowerShell background job**. Do not pass this number to `Stop-Process -Id`. The `DONE` output is collected via `Receive-Job` after waiting; the worker process PID (if the job type spawns a separate process) is a separate identifier.

### Exercise I — Getting a Native Exit Code in Windows PowerShell

```powershell
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/d', '/c', 'exit /b 6' -PassThru -Wait
"PID=$($proc.Id); code=$($proc.ExitCode)"
```

**Answer:** The native code is **6**. Because `Start-Process` was used, read `$proc.ExitCode` after `-Wait`, **not** `$LASTEXITCODE` as with a direct native call. `cmd.exe`'s PID is not a PowerShell `Job.Id`.

### Exercise J — CMD and the Limitations of `start`

In Command Prompt:

```bat
start "" notepad.exe
tasklist /FI "IMAGENAME eq notepad.exe"
```

**Question:** Is there enough information to know the PID of the exact Notepad window just opened?

**Answer:** Not necessarily. `tasklist` may show **multiple notepad.exe processes**, and an executable name does not identify which instance was just created. When you need the exact PID, use a launch API that returns a process handle, such as `Start-Process -PassThru` in PowerShell, and retain that object. This example may open a real window; close the demo window after testing.

## 19. Summary and Reference Sources

The most important rule is to answer **the right kind of question** with **the right kind of identifier**:

- **PID:** identifies an OS process at a point in time within a PID namespace; can be reused.
- **PPID/PGID/SID:** parent–child, process group, and session relationships; helpful for understanding process trees and job control, not a substitute for exit status.
- **Shell job ID:** `%1`, `%2` have meaning only within the shell managing them; use `jobs`, `fg`, `bg` when job control is active.
- **Background work:** `$!` stores a PID after `&`, yet only `wait` or an appropriate orchestration mechanism reports the **completion outcome**.
- **Monitoring:** `ps`/`Get-Process` shows point-in-time state; `kill -0` does not prove useful liveness, progress, or success.
- **PowerShell:** `Start-Process -PassThru` returns a **native Process.Id**, whereas `Start-Job` returns a **PowerShell Job.Id**; never interchange the two.
- **Long-lived tasks:** use a service manager/job scheduler, logging, and health metrics; do not entrust full responsibility to a terminal, PID file, or `nohup`.

**Safety rule:** Before sending signals or stopping work, confirm the target truly belongs to the task you manage. Before reporting success, collect the exit status and verify postconditions; a surviving PID or a job labeled "Done/Completed" is not enough to conclude the data is valid.

### Technical References

- [GNU Bash Manual — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html).
- [GNU Bash Manual — Job Control Builtins](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Builtins.html).
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [POSIX Shell Command Language — Asynchronous Lists, Job Control, Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [GNU Coreutils — nohup invocation](https://www.gnu.org/software/coreutils/manual/html_node/nohup-invocation.html).
- [Microsoft Learn — Get-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-process).
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — Start-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/start-job).
- [Microsoft Learn — Get-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-job).
- [Microsoft Learn — Wait-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/wait-job).
- [Microsoft Learn — Receive-Job](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/receive-job).
- [Microsoft Learn — Windows tasklist](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/tasklist).
- [Microsoft Learn — Windows taskkill](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/taskkill).
