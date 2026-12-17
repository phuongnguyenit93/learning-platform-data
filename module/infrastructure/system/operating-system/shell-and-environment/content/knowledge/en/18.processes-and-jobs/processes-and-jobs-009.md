# Background Tasks and Behavior When the Shell Exits

You launch a long computation with `command &` in a terminal, get your prompt back, and close the window. Does the program keep running? Maybe **yes**, maybe **no**: it depends on how the shell exits, the `SIGHUP` signal, the relationship between the process and the terminal, open file descriptors, login session policies, and the execution environment. **The `&` operator only requests asynchronous execution; it is not a promise that work will survive after the shell exits.**

This lesson belongs to the **Processes and Jobs** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The focus is distinguishing *background job*, *child process*, *job control*, *session*, and *terminal*; understanding Bash `&`, `$!`, `wait`, `jobs`, `disown`, `nohup`, `SIGHUP`, `huponexit`, and `setsid`; managing stdin/stdout/stderr and exit status; and comparing PowerShell and CMD. The practical goal is writing background scripts that **have clear ownership, are observable, clean up properly, and make no false assumptions about lifetimes**.

## 1. Three Questions That Must Be Kept Separate

When asking "does a background job survive after the shell exits?", there are actually **three independent questions**:

1. **Is the shell waiting for the job?** This is synchronous vs. asynchronous execution (`command` vs. `command &`).
2. **Does the process receive a signal or get terminated by the system when the session ends?** This involves job control, sessions, terminals, `SIGHUP`, logind/runners/containers, and process-management policies.
3. **If the process stays alive, can it still function properly?** This involves stdin, stdout, stderr, paths, environment variables, credentials, resources, and how results are collected.

| What You Do | What You Can Infer | What You **Must Not** Infer |
| --- | --- | --- |
| `sleep 5 &` | The shell launched a command asynchronously. | `sleep` will definitely survive logout or has succeeded. |
| `wait "$pid"` | The shell waits on an eligible child/job and receives status while state remains valid. | The job will auto-restart if it fails. |
| `nohup command &` | The program was launched ignoring `SIGHUP` per `nohup` behavior. | Immune to `SIGTERM`, `SIGKILL`, session limits, or I/O errors. |
| `disown -h %1` | Bash will not proactively send `SIGHUP` to that marked job under its rules. | The process cannot receive HUP from another source. |
| Close terminal window | The controlling session / I/O endpoints may be lost. | All children are definitely killed, or all children definitely survive. |
| Job disappears from `jobs` | The current shell no longer lists that job. | The process no longer exists in the OS. |

**Right mindset:** Lifecycle management must cover **launch, ownership, observation, completion status, signal handling, resource cleanup, and post-session survival policy**.

## 2. Foreground, Background, Process, Job, and Shell

In Bash on Unix-like systems:

- **Foreground job:** work granted foreground interaction rights by the terminal. Interactive shells typically wait for it to stop or exit before showing the prompt.
- **Background job:** work running asynchronously, typically launched with `&`; the shell can continue accepting commands.
- **Process:** an OS process with its own PID, environment, file descriptor table, and state.
- **Job:** a shell-tracked unit, which can comprise **one or more processes** of a pipeline.
- **Parent/child:** process-creation relationship; not synonymous with durable business ownership.
- **Session and process group:** Unix mechanisms linking processes, job control, and controlling terminals.

```mermaid
flowchart TD
    T["Terminal"] --> S["Interactive Bash"]
    S -->|"foreground"| F["Foreground process group"]
    S -->|"command &"| B["Background job: one or more processes"]
    S -->|"exit / receives SIGHUP"| E{"Shell exits"}
    E -->|"may send SIGHUP"| B
    T -->|"disconnect / close"| H["Hangup, I/O error, or session policy"]
    H --> B
    B -->|"may continue or terminate"| R["Outcome depends on environment"]
```

This diagram illustrates **possible relationships**, without claiming every system routes signals along a single path.

### 2.1. `&` Is a Shell Operator

```bash
sleep 2 &
pid=$!

printf 'Started PID=%s\n' "$pid"
printf 'Shell continues execution\n'

if wait "$pid"; then
  printf 'Child completed successfully\n'
else
  status=$?
  printf 'Child failed: %s\n' "$status" >&2
fi
```

- `sleep 2 &` runs asynchronously.
- `$!` saves the PID associated with the most recent asynchronous task; for a single `sleep` command, that is usually `sleep`'s PID.
- `wait "$pid"` is where the shell **waits and collects true status**, when the child is within waitable scope.
- `pid=$!` must immediately follow the launch, before subsequent background launches overwrite `$!`.

`&` does not automatically place the process into a reliable queue, capture logs, or perform retries.

### 2.2. A Background Process Is Not Necessarily a "Daemon"

A *daemon/service* has a long-lived lifecycle design, often managed by a service manager with start/stop control, health checks, logging, and restarts. A command like `script.sh &` is usually just **a job of the running shell**. The two concepts can overlap, yet are not identical.

A background process can also spawn multiple child processes of its own. **Saving a single PID does not automatically manage the entire process tree** it creates.

## 3. Three Exit Scenarios Often Lumped Together as "Closing the Shell"

### 3.1. User Types `exit` or `logout`

`exit` tells the shell to terminate per shell semantics. In interactive Bash, job-control rules may apply to running or stopped jobs. `logout` is primarily for eligible login shells. The shell **exiting normally** does not mean the OS always sends `SIGHUP` to all background processes.

In Bash, the `huponexit` option causes an **interactive login shell** to send `SIGHUP` to jobs when it exits normally. Without that condition, many background jobs may keep running after a normal `exit`, though you should never rely on this as a portable guarantee.

### 3.2. Terminal or SSH Connection Drops

When a terminal closes or the controlling link drops, a **hangup** can occur, the shell can receive `SIGHUP`, and other processes can receive signals per terminal/session rules. A surviving job writing to a vanished terminal/pipe can encounter **I/O errors** or `SIGPIPE`.

Closing a terminal window and typing `exit` in an active session **do not necessarily follow the same signal path**. Over SSH, output flowing through a closed pipe/connection can cause a command to fail even if it ignores `SIGHUP`.

### 3.3. Session Manager or Environment Kills Processes

A CI runner, container runtime, service manager, or user-session manager may terminate **an entire process group, cgroup, or job object** when the job, session, or container ends.

In that scenario, `nohup`, `&`, or `disown` usually **grant no immunity**. Programs can be sent `SIGTERM`, followed by `SIGKILL`, or have resources reclaimed by the environment. For tasks to persist, an **authorized external owner** must manage them: a scheduler, job queue, service manager, or standalone service.

## 4. `SIGHUP` and Terminal Lifecycles

On Unix-like systems, `SIGHUP` (*hangup*) originated from terminal disconnects. Under many programs' default behavior, this signal terminates the process unless ignored or handled with a custom handler.

Distinguish clearly:

- **Shell receives `SIGHUP`:** the shell may forward `SIGHUP` to jobs it tracks.
- **OS/terminal generates `SIGHUP`:** which processes receive it depends on session, foreground group, and OS rules.
- **A program explicitly sends `SIGHUP`:** e.g., an admin tool signaling a valid PID; `disown` from another shell does not block this.
- **Application uses `SIGHUP` itself:** many daemons interpret `SIGHUP` as a configuration-reload request rather than an exit command.

Hence, **do not equate `SIGHUP` with "terminal closed"** and do not equate "ignores `SIGHUP`" with "cannot be terminated."

### 4.1. Distinguishing Common Signals

| Unix Signal | Typical Source / Effect | Blocked by Default by `nohup`? |
| --- | --- | --- |
| `SIGHUP` | Hangup; shell forwards to jobs; apps may use for reload. | `nohup` configures the launched command to ignore SIGHUP per utility design. |
| `SIGINT` | `Ctrl+C` from terminal to foreground process group. | No. |
| `SIGTSTP` | `Ctrl+Z` requests suspending foreground job. | No. |
| `SIGCONT` | Resumes a stopped process. | No. |
| `SIGTERM` | Termination request that can be handled. | No. |
| `SIGKILL` | Kernel forces termination; process cannot catch/block. | No. |
| `SIGPIPE` | Writing to a pipe with no readers under relevant conditions. | No. |

**Never test signaling arbitrary PIDs on a shared host.** To study signals, launch a short test process and signal only that controlled child.

### 4.2. Sending a Signal Is Not Proof of Termination

Illustrative command:

```bash
kill -TERM "$pid"
```

Use only when `pid` was saved from a **job you own and still control**. Sending the signal may fail if the PID no longer exists or lacks permissions; if it succeeds, the process may still take time to clean up.

In child-managing scripts, stopping safely normally requires **setting a deadline, waiting with `wait`**, and handling cases where the child fails to stop. Because PIDs can be reused, a PID saved from an old session is **insufficient** to verify the target at `kill` time.

## 5. Bash: Receiving `SIGHUP`, `huponexit`, and Stopped Jobs

This section matters because two Bash sessions can treat background jobs differently.

### 5.1. When Interactive Bash Receives `SIGHUP`

Under Bash behavior, an interactive shell receiving `SIGHUP` normally exits on that signal; **before exiting, it forwards `SIGHUP` to jobs** it still tracks, whether running or stopped. Stopped jobs may also receive **`SIGCONT`** so they can handle `SIGHUP`.

That is one signal path that can kill background jobs when a terminal/SSH disconnects. Depending on launch method, configuration, and environment, other paths can terminate jobs too.

### 5.2. When Does `huponexit` Apply?

In Bash:

```bash
shopt huponexit
```

prints the option status. If enabled:

```bash
shopt -s huponexit
```

Bash sends `SIGHUP` to jobs when an **interactive login shell** exits normally under eligible conditions. To disable:

```bash
shopt -u huponexit
```

**Do not toggle this option carelessly in a terminal with important jobs.** It modifies the running shell's behavior when the session closes. In particular:

- `huponexit` does not mean non-interactive Bash shells send HUP on normal exit.
- `huponexit` does not explain all signals when a terminal closes: **a shell receiving HUP** differs from **a shell exiting normally**.
- POSIX `sh`, `zsh`, `fish`, and other shells have their own settings and job control; do not project one Bash conclusion onto every shell.

You can check whether Bash is running as a login shell:

```bash
shopt login_shell
```

`login_shell` describes how Bash was started, not proof of whether child processes will live or die after logout.

### 5.3. `Stopped` Jobs Differ From `Running` Jobs

When you press `Ctrl+Z` in a job-control terminal, the foreground work can receive `SIGTSTP` and enter the **Stopped** state. It **has not exited**; it simply pauses execution until resumed by an appropriate signal such as `SIGCONT`.

In interactive Bash:

```bash
jobs -l
```

can display `Running`, `Stopped`, or `Done` for shell-managed jobs. When attempting to `exit` with stopped jobs present, Bash may **warn** about stopped jobs; behavior on a second exit attempt and signal policies depend on version/settings.

Never confuse **Stopped** with "finished" or "safe to close the shell." If a job holds file locks, pipes, or unflushed data, leaving it stopped can block other processes.

## 6. `jobs`, `fg`, `bg`, and Shell Job-Table Limits

In interactive Bash with job control:

| Syntax | Meaning |
| --- | --- |
| `jobs` | Lists jobs tracked by the **current shell**. |
| `jobs -l` | Displays additional info such as associated PIDs. |
| `fg %n` | Brings job number `n` to the foreground. |
| `bg %n` | Resumes a stopped job in the background. |
| `disown %n` | Removes the job from Bash's job table. |
| `disown -h %n` | Keeps the job in the table while marking it so Bash avoids sending HUP per `disown -h` semantics. |

`%n` is a **job spec**, not a PID. Check `jobs` for the actual number rather than assuming the first job is `%1`.

A pipeline such as:

```bash
printf 'data\n' | cat > /dev/null &
```

can be **one job with multiple processes**. Job IDs have meaning only inside the tracking Bash shell's table, not across sessions.

### 6.1. The `jobs` Table Is Not a System-Wide List

Once the shell exits, its job table can no longer be operated on as before. A surviving process may:

- Have been reparented to another process per OS policy.
- Not appear in `jobs` of any new shell.
- Have a different PPID while retaining its original PID until exit.
- Not be waitable by a new shell via `wait` just because the user knows its PID.

Tools like `ps`/`pgrep` on Unix-like systems or `Get-Process` in PowerShell query **OS processes**, a different scope from `jobs`. Seeing a process there also does not mean you have permission to control it or collect its exit code.

## 7. `nohup`: Ignoring SIGHUP for the Invoked Program

The **`nohup`** (*no hangup*) utility on many Unix-like systems runs a command with **`SIGHUP` ignored**. Common combination:

```bash
nohup long_command < /dev/null > ./run.log 2>&1 &
pid=$!
```

Here, `long_command` is a **placeholder**, not an existing command. Never run this template verbatim without a real executable and valid log path.

Each part has a distinct role:

1. `nohup`: configures the target program to ignore `SIGHUP` per utility mechanics.
2. `< /dev/null`: provides EOF on stdin, avoiding keyboard dependence.
3. `> ./run.log`: writes stdout to a file; **creates or overwrites the file** if permitted.
4. `2>&1`: sends stderr to stdout's current destination.
5. `&`: tells the calling shell **not to wait immediately**.
6. `pid=$!`: saves the PID associated with the background call.

**Nothing in this pattern validates business outcomes, restarts crashed processes, or guarantees durable log writes.**

### 7.1. Why Redirect stdin/stdout/stderr Explicitly?

When a terminal closes, a surviving program may encounter:

- `read` from terminal stdin becoming invalid or blocking/stopping under job states.
- `printf`, loggers, or runtimes writing to stdout/stderr connected to a closed terminal/SSH pipe and failing.
- A child process inheriting a pipe's write end, keeping the connection open without EOF and complicating debugging.
- Unredirected background output interleaving into prompts or getting lost entirely.

Common `nohup` implementations automatically redirect **certain streams if they are terminals**, e.g., to `nohup.out`. Still, **never rely on default filenames, locations, permissions, or subtle GNU/BSD/minimal differences**. Write explicit redirections so maintainers know exactly where data goes.

### 7.2. `nohup` Does Not Turn a Program Into a Daemon/Service

`nohup` does **not** automatically:

- Create a job queue or cap concurrency.
- Monitor the process to auto-restart after crashes.
- Detect unresponsive hangs.
- Bound resources via cgroups/job objects.
- Write structured logs, rotate files, enforce retention, or audit.
- Preserve expiring session secrets/credentials.
- Protect against `SIGTERM`, `SIGKILL`, OOM, host shutdown, container termination, or CI cancellation policies.

A program can also install its own signal handler overriding `SIGHUP` behavior. Saying "with `nohup`, it can never die" is false.

### 7.3. Do Not Add `nohup` Just to Run a Script and Wait for It

If the next step depends on the outcome:

```bash
if bash ./task.sh; then
  printf 'Task succeeded\n'
else
  status=$?
  printf 'Task failed: %s\n' "$status" >&2
fi
```

running in the foreground as shown is **simpler and more reliable**. If you background work to run other tasks concurrently, you still need a place to collect the final result. **Intentionally keeping a job alive after logout** is a specific operational requirement, not a default for every script.

## 8. Bash `disown`: Suppressing Shell HUP and Removing From the Job Table

Bash offers the `disown` builtin in job-control contexts.

### 8.1. `disown -h %job`

Assuming `jobs` in interactive Bash confirms the exact job:

```bash
jobs -l
disown -h %1
```

The second line is **syntax illustration for job number 1**; replace `%1` with actual output. `-h` marks the job so **Bash does not send `SIGHUP` to it** in scenarios where Bash would normally send HUP to jobs.

`disown -h` does **not**:

- Set `SIG_IGN` on the target process like `nohup`.
- Stop the OS, a service manager, or another process from sending signals.
- Alter file descriptors already inherited from the terminal.
- Create a service, scheduler, or watchdog.

The fundamental difference is **who alters behavior**: `nohup` alters how the target process handles `SIGHUP` at launch; `disown -h` affects whether **Bash itself sends HUP to the job**.

### 8.2. `disown %job` Removes the Job From Bash's Table

```bash
jobs -l
disown %1
```

Once removed, Bash no longer tracks the job under that job spec. You may no longer use `fg %1`, `bg %1`, or job-table commands on it as before. Never remove a job from the table if your workflow **still needs `wait` to check completion** and collect exit status.

Removing a job from the table also does not move the process into a new session or release open resources.

### 8.3. Comparing `nohup` and `disown`

| Property | `nohup command ... &` | `disown -h %job` | `disown %job` |
| --- | --- | --- | --- |
| When used? | **Before** launching the program. | **After** Bash is already tracking the job. | After Bash is already tracking the job. |
| Primary effect | Runs target with `SIGHUP` ignored. | Prevents **Bash** from sending HUP to the marked job. | Removes job from Bash's table. |
| Needs job table? | Not required to run utility. | Yes. | Yes. |
| Fully handles stdout/stderr automatically? | Do not assume so. | No. | No. |
| Prevents session manager from killing process? | Not guaranteed. | No. | No. |
| Preserves exit status after shell vanishes? | Not automatically. | Not automatically. | Not automatically. |

When a command is already running normally and you want to keep it going without Bash sending HUP, `disown -h` can help. Still, for **important, long-lived jobs**, choosing a service manager/job scheduler is far cleaner.

## 9. `setsid`: Creates a New Session, Not "Crash-Proof"

On some Linux systems with the `setsid` utility (e.g., util-linux), you can launch a program in a **new session**, detaching its controlling terminal per Unix semantics.

Architectural template:

```bash
setsid long_command < /dev/null > ./run.log 2>&1 &
```

`setsid` **is not a POSIX command present on every machine**, and fork/PID behavior varies with invocation, implementation, and environment. When exact PID tracking matters, test the actual behavior; **never assume `$!` is always the application's final PID** across all `setsid` variants.

More importantly, a new session does **not** place the process outside account policies, privileges, cgroups, containers, CI runners, or session teardown. `setsid` addresses **part of terminal/session binding**, without replacing systemd or a supervisor.

### 9.1. `nohup`, `disown`, and `setsid` Address Three Different Layers

```mermaid
flowchart TD
    G["Want job to continue after leaving terminal?"] --> A["Remove terminal stdin/stdout/stderr dependence"]
    A --> B["Handle SIGHUP signal"]
    B --> C["Handle session/process group boundaries"]
    C --> D["Transfer lifecycle ownership to a manager"]
    D --> E["Policy-based status, logs, restarts, cleanup"]
```

- Redirection handles **I/O streams**.
- `nohup` handles **one signal** at the target program.
- `disown` handles **Bash-sent HUP and/or the job table**.
- `setsid` handles **session boundaries**.
- A service manager/scheduler handles **lifecycle ownership and supervision**.

No single command above covers all layers on its own.

## 10. Why Jobs Still Fail Even "Without SIGHUP"

A process can stay alive after the shell disappears and still fail to finish its work.

### 10.1. stdout/stderr Pointing to a Closed Pipe

When invoked over SSH, a terminal, or a tool runner, stdout/stderr may connect to a **pipe/socket** rather than a file. Once the client closes the connection, the read end vanishes. Continuing to write can trigger `EPIPE`, `SIGPIPE`, or runtime write errors.

`nohup` **does not ignore `SIGPIPE`**. Therefore redirect stdout/stderr to an independent destination and handle write errors appropriately.

### 10.2. Log File Cannot Be Written

Even when logs are redirected:

- The path may be wrong due to an unexpected CWD.
- Existing files containing important data can be **truncated** by `>`.
- Disk full, permission changes, replaced files, or unreachable log endpoints can occur.
- Multiple jobs writing to the same file can interleave lines.
- File existence does not prove **all bytes** were flushed or the application succeeded.

For critical data scripts, **task failure** and **logging failure** should be tracked independently if possible.

### 10.3. Environment Variables, Paths, and Credentials Expire

A job may inherit initial `PATH`, environment variables, file descriptors, and working directory, yet still depend on **session-bound resources**:

- Expiring tokens or revoked secrets.
- Network mounts active only during an interactive login session.
- Temporary directories cleaned up by a runner/manager.
- External processes shut down when the session or container stops.
- A helper server owned by the shell/terminal shutting down.

Hence, any task expected to outlive a session must be designed **independently of session-scoped resources**, not just marked with `&`.

## 11. `wait` Works Only While the Shell Still Owns the Child

The `wait` command in Bash/POSIX shells retrieves the status of processes/jobs that **the calling shell has an eligible wait relationship with**.

```bash
bash -c 'exit 7' &
pid=$!

if wait "$pid"; then
  printf 'Child succeeded\n'
else
  status=$?
  printf 'Child failed with status %s\n' "$status" >&2
fi
```

The child's status `7` is collected at `wait`, not when `&` runs. `set -e` does not automatically turn "background child failed" into a failure for subsequent commands unless you `wait`.

### 11.1. After the Parent Shell Exits, a New Shell Normally Cannot `wait` on the Old PID

Suppose an old script printed PID `12345` and exited. You open a new terminal and run:

```bash
wait 12345
```

This command **cannot** wait on arbitrary OS processes: the new shell is not that process's parent, so it lacks the child exit status state; `wait` typically returns `127` or an error.

Never treat storing a PID in a file as an exit-code retrieval mechanism. To collect results after the launcher exits, use a **durable result channel**, a scheduler/manager, or verified worker-written status records.

### 11.2. PIDs Can Be Reused

A PID is not a permanent identifier. Once a process dies and its PID is freed, the OS can assign that number to another process. Never read a PID from an old log to run `kill` or assume "my job is still alive" without verifying identity.

On Unix-like systems, you can inspect processes with `ps`, e.g.:

```bash
ps -p "$pid" -o pid,ppid,stat,command
```

This is an **inspection example once `pid` is known**; `ps` flags/columns vary across systems, and state can change right after checking. An existing process can also be a **zombie** or **stopped**, neither of which means useful work is succeeding.

### 11.3. Orphans and Zombies Differ

- **Orphan:** parent exited while child remained alive. The OS handles parent/reaping per system model (possibly via init/subreaper). Being an orphan **does not mean** the process died.
- **Zombie:** child exited, yet its exit metadata has not been reaped by its parent/reaper. A zombie **is no longer doing work**, even though a process table entry remains visible.
- **Stopped:** process still exists but is paused due to a signal/state, not finished.

Seeing a PID in `ps` after a shell exits is **insufficient** to conclude the job is running usefully. Inspect state, progress logs, and outputs.

## 12. Bounded Experiment: Observing a Shell Exit Before Its Background Child

The goal is observing **one possible outcome**, not proving all terminals/runners behave identically. This Bash/Unix-like example creates a temp directory, spawns a short-lived child Bash just to start a brief child and exit, and then checks the output file from the outer test shell.

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/result.txt"; rmdir -- "$demo_dir"' EXIT

  bash -c '
    (
      sleep 1
      printf "child finished\n" > "$1"
    ) < /dev/null > /dev/null 2>&1 &
  ' _ "$demo_dir/result.txt"

  # Intended only for this bounded experiment.
  sleep 2

  if [[ -f $demo_dir/result.txt ]]; then
    printf 'Observed: '
    cat -- "$demo_dir/result.txt"
  else
    printf 'No result observed; do not infer a universal rule\n'
  fi
)
```

How to read this:

1. `bash -c ' ... '` spawns a short-lived **child Bash**.
2. `( sleep 1; ... ) &` is a background task inside that child Bash.
3. Its standard streams are redirected away from terminal/pipes, avoiding certain I/O dependencies.
4. The child Bash can exit before the background job writes the file.
5. The outer Bash **cannot use `wait` to retrieve the exit status of the child Bash's own child** solely from a PID number.
6. If the file appears, that is merely an **observation in this current test environment**.
7. The outer subshell's `trap` cleans up the two test paths upon normal exit.

**Limitations:** Scheduling delays and host load can make the child write later than `sleep 2`; a session manager could also kill the child. If no result appears, **do not conclude for certain that Bash sent `SIGHUP`**. Because cleanup runs after a bounded sleep, run this only in non-critical test environments; real programs need an owner capable of waiting/collecting status before cleaning up resources. `trap EXIT` is not guaranteed to run under `SIGKILL` or system crashes.

### 12.1. Why Can an SSH Test With `&` Appear to "Hang"?

Suppose a background job inherits the SSH session's stdout/stderr. Even after the main shell exits, **the job's file descriptors keep the write end of the pipe/socket open**, preventing the SSH client or caller from seeing EOF and causing it to keep waiting.

If a session stays open, the shell isn't necessarily still running; a child may simply be holding an open write fd. Here `< /dev/null > /dev/null 2>&1` detaches the **three standard streams** from the session, though additional descriptors and resources can still be inherited.

Never declare success just because an SSH command returned, or failure just because an SSH client waited. Record results and statuses using an explicit protocol.

## 13. Shell Traps: When Should You Stop Children Before Exiting?

When a script **owns and manages a background job**, the proper policy is normally **never leaving an unowned child running**. This differs from intentionally handing a job off to a scheduler/service manager.

### 13.1. `trap EXIT` Does Not Automatically Terminate Children

Skeleton example:

```bash
#!/usr/bin/env bash
set -u

child_pid=

cleanup() {
  local original_status=$?

  trap - EXIT INT TERM HUP

  if [[ -n $child_pid ]]; then
    kill -TERM "$child_pid" 2>/dev/null || :
    wait "$child_pid" 2>/dev/null || :
  fi

  exit "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

sleep 2 < /dev/null > /dev/null 2>&1 &
child_pid=$!

printf 'Started child=%s\n' "$child_pid"

if wait "$child_pid"; then
  result=0
else
  result=$?
fi

child_pid=
printf 'Child result=%s\n' "$result"
exit "$result"
```

This structure illustrates:

- The **owner** saves the PID immediately after launch.
- On the normal path, the owner `wait`s and collects the child's status.
- On early script exit, the `EXIT` trap attempts to send `SIGTERM` to **the child it created** and reap it.
- `trap - EXIT INT TERM HUP` prevents re-entrant handler calls during cleanup.
- `original_status` is captured **before** running cleanup statements.
- Clearing `child_pid=` after `wait` prevents cleanup from signaling an already-reaped child.

This is a **learning pattern for a single finite child**, not a full process supervisor. If the job spawns grandchildren, sending TERM to the direct PID **does not guarantee the whole tree stops**. `wait` can be interrupted by signals; real applications need deadlines, process-group isolation, PID-reuse protection, and handling for cleanup failures.

### 13.2. Never Delete Temporary Files While a Child Is Still Writing

A common bug:

```bash
command > "$tmp/log.txt" 2>&1 &
rm -rf -- "$tmp"
```

This is a **bad example; do not run** with an unverified `tmp` value. The parent may delete the directory while the child **has not finished**, losing data or crashing the child.

Resource management rules:

1. Identify **who owns** the job and temporary files.
2. Wait for the job (`wait`) or transfer ownership to a real manager.
3. Read/verify results and status before cleaning up.
4. Never wipe shared directories using an untrusted PID/path.
5. If a process intentionally outlives the shell, give it output storage that **is not deleted when the shell exits**.

Never use `rm -rf` to "clean up a job" without verifying path boundaries. File cleanup is separate from process cleanup.

## 14. Running in Parallel Does Not Exempt You From Responsibility

A CI script may background two **independent** tasks:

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

printf 'A=%s B=%s\n' "$status_a" "$status_b"

if (( status_a != 0 || status_b != 0 )); then
  printf 'At least one background job failed\n' >&2
  exit 1
fi
```

Both children can execute concurrently, yet the script reports success only when **both** succeed. If the script exits without `wait`, final status and child progress may be lost, while the runner may kill lingering children once the step ends.

### 14.1. `wait` Without Arguments Does Not Replace Per-Job Checks

In Bash, `wait` without arguments can wait on relevant background children/jobs, yet its aggregate status is **insufficient to prove every child succeeded**; standard execution typically returns `0` after waiting even when a job failed.

Therefore:

```bash
work_a &
work_b &
wait
printf 'All succeeded\n'
```

is an **incorrect pattern for thorough checks**. `work_a`/`work_b` are placeholders. Save each `$!` and `wait` on each child, or use a dedicated result-orchestration API.

### 14.2. Concurrency, Timeout, and Signal Boundaries

When running multiple jobs, specify:

- How many concurrent jobs are safe for CPU/RAM/I/O?
- If job A fails, should job B be canceled or waited on for results?
- Does each job have its own timeout? If it hangs, who signals it and confirms termination?
- Which files/FDs/pipes must close so consumers receive EOF?
- If the entire CI step is canceled, which processes does the runner signal?
- If retried, are operations idempotent or at risk of duplicate side effects?

`set -e` does not answer those questions automatically, and `&` does not establish dependencies between steps.

## 15. Differences Across Interactive Shells, SSH, CI, and Containers

| Environment | Common Issue After Shell Exits | Management Approach |
| --- | --- | --- |
| Interactive Bash terminal | `SIGHUP`, `huponexit`, job control, terminal I/O closes. | Use `nohup`/`disown` for ad-hoc tasks; use a manager for durability. |
| Interactive SSH session | Connection drops, shell gets HUP, session/I/O lost. | Redirect I/O, consider tmux/screen for interactive work; manager for long tasks. |
| Non-interactive SSH command | stdout/stderr pipe/socket held by child; client hangs waiting for EOF or child hits EPIPE. | Detach I/O intentionally; track status via protocol/job manager. |
| CI runner | Step/job end may kill leftover processes and wipe workspace. | Let runner/job scheduler manage lifecycle; `wait` before step completes. |
| Container | Processes follow PID 1/cgroup; stopping container normally kills children inside. | Let container orchestrator manage service/job; handle signals and shutdown. |
| User login with session manager | Policy may terminate session/cgroup processes at logout. | Use authorized user/system services or scheduler. |

**Do not assume `systemd`, `tmux`, `screen`, or specific login policies exist everywhere.** These tools apply only when installed and permitted by system administration.

### 15.1. `tmux` and `screen` Preserve Terminal Sessions Differently From `nohup`

Terminal multiplexers like `tmux` or GNU Screen run a **server/session** that keeps running when a terminal client **detaches**. Users can **reattach** and continue working interactively.

They fit well when:

- Work requires an interactive terminal rather than running non-interactively.
- You want to inspect live output and send commands after an SSH disconnect.
- Long-lived sessions/servers are permitted on the host.

Still, if the host reboots, a session manager kills user processes, or the account is revoked, a multiplexer offers no absolute guarantee. It does not automatically mean the workflow has retries, health monitoring, or durable log persistence.

### 15.2. Handing Off Properly to a Service Manager

If a program must **continue after user logout** with startup policies, health checks, restarts, log retention, and controlled stops, use an appropriate manager, such as:

- A **service unit** managed by systemd on supporting systems.
- A **scheduler** job or operated queue system.
- Windows Services / Task Scheduler on Windows.
- Containerized jobs/services managed by an orchestrator independently of the invoking shell.

Then the **manager owns the lifecycle**, not the old shell terminal. Sound design clarifies who receives exit codes, reads logs, and handles cleanup on failure.

## 16. PowerShell: `Start-Job` and `Start-Process` Have Different Lifecycles

PowerShell has multiple ways to run asynchronous work. **Do not translate Bash `&`, `$!`, `jobs`, `disown`, or `nohup` literally into PowerShell.**

### 16.1. `Start-Job` Is Tied to the PowerShell Session

Safe example in PowerShell:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'Background job finished'
}

$job | Wait-Job | Out-Null
Receive-Job -Job $job
"State: $($job.State)"
Remove-Job -Job $job
```

- `Start-Job` creates a job object tracked by the shell; work normally runs in **another PowerShell process**.
- `Wait-Job` waits for completion/state transition per cmdlet rules.
- `Receive-Job` collects recorded output and errors.
- `Remove-Job` frees the job record when no longer needed.
- `State = Completed` does not automatically prove **every native program inside the job returned `0`**; check business output / exit codes explicitly.

**Important:** Normal PowerShell background jobs are **owned by the PowerShell session**; when the parent session exits, do not assume jobs persist reliably. Work needing independent survival needs a different owner or out-of-session process management per policy.

### 16.2. `Start-Process` Creates a Process, Without Guaranteeing Survival After Logout

On Windows, example running a finite command returning status `7`:

```powershell
$process = Start-Process `
    -FilePath 'cmd.exe' `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

"Exit code: $($process.ExitCode)"
```

`Start-Process` launches an executable; `-PassThru` returns a process object for tracking, `-Wait` waits for completion, and `.ExitCode` reflects the target process's exit code. Without `-Wait`, the caller needs its own completion-observation mechanism before concluding success.

If the PowerShell host, remote session, console, or task-management system closes, the created process **may** survive or be terminated depending on platform and ownership rules. **`Start-Process` is not a durable job-persistence mechanism**, especially with remote sessions or runners enforcing process-cleanup policies.

For long-running tasks on Windows, prefer Scheduled Tasks/Windows Services or an authorized manager. In all cases, manage the executable path, stdout/stderr, access permissions, and logs.

### 16.3. Other PowerShell Mechanisms Have Their Own Lifecycles

- `Start-ThreadJob` (when the module is available) uses threads/runspaces and **does not isolate processes the way `Start-Job` normally does**.
- Modern PowerShell provides backgrounding syntax for pipelines in supported contexts; it creates a PowerShell job under PowerShell's job engine and **does not mean Bash `$!`/`disown`**.
- `Start-Process` manages native processes; it does not automatically provide PowerShell result objects like `Receive-Job`.

Choose according to your requirement: **PowerShell object output and errors**, **native exit code**, **post-session lifetime**, or **supervised service**.

## 17. Windows CMD: `start /b` Does Not Guarantee Survival After Closing the Shell

In CMD, `&` is a **command-chaining operator**, not Bash's background symbol:

```bat
echo One & echo Two
```

These are two CMD commands joined on one line.

CMD has the `start` builtin:

```bat
start "" cmd /d /c "echo Child started"
```

The first double-quoted pair `""` is typically the **window title**, set empty to prevent CMD from mistaking a quoted path for a title.

### 17.1. `start /b` and `/wait`

| CMD | Meaning |
| --- | --- |
| `start "" program.exe` | Launches the program per `start` mechanics and corresponding window configuration. |
| `start "" /b program.exe` | Requests running without opening a new CMD console window; typically shares the current console. |
| `start "" /wait program.exe` | Instructs CMD to wait for the started program to exit. |
| `cmd /d /c "..."` | Launches a child CMD to run the command string and exit; not a default background operator. |

`/b` **is not equivalent to `nohup`**. A process sharing a console may still be tied to console close events, `Ctrl+C`/`Ctrl+Break` handling, stdout/stderr, and session privileges. Upon logoff or when a process manager terminates a job object, the program can be terminated.

### 17.2. Never Confuse Launch Status With Child Exit Code

In a batch file, for example:

```bat
@echo off
start "" /wait cmd /d /c "exit /b 7"
set "RC=%ERRORLEVEL%"

echo Result: %RC%
if not "%RC%"=="0" exit /b %RC%
```

With `/wait`, CMD waits and retrieves status per CMD mechanics. Never infer that a `start` call without `/wait` captured the child's final exit code.

In real workloads, nesting `cmd /c`, other batch files, and `start` involves complex quoting and expansion rules. Never concatenate untrusted user paths/arguments into a `cmd /c` string assuming single quoting is enough.

## 18. Decision Table: Choosing a Tool by Lifecycle Requirement

| Goal | Typical Appropriate Choice | Important Caveat |
| --- | --- | --- |
| Run a command and need immediate result | Run in foreground, check exit status. | Simplest when concurrency is not needed. |
| Run two independent tasks concurrently in one script | Bash `&`, save `$!`, `wait` each PID. | Do not let the script exit before collecting results. |
| Run a short computation after leaving the terminal | `nohup` + redirection or equivalent when environment permits. | Reduces only some dependencies; can still be killed by session manager. |
| Already have an interactive Bash job and want to prevent shell HUP | `disown -h` after verifying the job spec. | Does not block signals from other sources; does not redirect stdout/stderr. |
| Want a separate Unix session | `setsid` if utility exists and used properly. | Does not guarantee survival outside cgroup/session policies. |
| Want to keep interacting with a terminal over SSH | `tmux`/`screen` if installed. | Multiplexer/server must remain alive. |
| Want a long-lived service with restarts/health | Service manager. | Requires unit/config, permissions, and proper operations. |
| Want scheduled jobs with retries | Scheduler/queue. | Requires idempotency, logging, and status contracts. |
| Run background PowerShell script within a session | `Start-Job`, `Wait-Job`, `Receive-Job`. | Not guaranteed to survive after the PowerShell session ends. |
| Run a standalone executable from PowerShell | `Start-Process` and process object. | Track ExitCode/lifecycle; remote sessions may kill it. |
| Launch a program via CMD | `start` with `/b`/`/wait` as intended. | Does not automatically detach from user session or console. |

**Solve the lifecycle problem before choosing syntax.** If the requirement is "run to completion even after the user logs out," **verify infrastructure policy first**. Never answer with a single command while ignoring operational conditions.

## 19. Security, Resources, and Cleanup Policies

A background job outliving its shell can become an **unowned/rogue workload** without proper logging and resource controls.

1. **Never log secrets:** stdout/stderr may contain tokens, environment variables, API keys, or internal details; enforce file permissions and retention.
2. **Watch out for `> logfile`:** it can truncate existing files before the app starts; use controlled dedicated paths and avoid unintended symlinks.
3. **Never leave file descriptors open indefinitely:** background processes can hold pipes/FDs, blocking consumers from EOF or hanging SSH clients.
4. **Cap concurrency:** too many jobs exhaust CPU, RAM, FDs, or service rate limits.
5. **Never use stale PIDs with `kill`:** PIDs get reused and can hit unrelated processes.
6. **Never use `kill -9` as default cleanup:** processes lose the chance to flush writes and release resources cleanly, risking corrupted state.
7. **Never treat `nohup` as a sandbox:** the program still runs with the caller's read/write/network privileges.
8. **Never `eval` commands from untrusted data:** `&`, `;`, `|`, and redirections are shell syntax; quote/pass argv arrays properly.
9. **Clarify cleanup ownership:** parent shell, the job itself, or a manager—never let two parties delete shared paths concurrently.
10. **Require a completion channel:** durable status, verified artifacts, or job-manager state—never rely solely on a PID having existed.
11. **Respect session and infrastructure policies:** never try to "bypass" runner or admin process teardown when a task belongs in an official scheduler.

## 20. Diagnostic Checklist When a Job Vanishes After Closing the Shell

If a running job disappears when the terminal closes:

1. **How did the shell exit?** Normal `exit`, logout, dropped SSH connection, closed terminal, or CI job completion?
2. **Did it receive `SIGHUP`?** Check application logs/signal handlers if recorded; do not guess solely from the PID vanishing.
3. **Is Bash `huponexit` set?** Was it an interactive login shell?
4. **Was the job `Stopped`?** Check `jobs -l` before closing; do not confuse stopped with finished.
5. **Did you use `nohup` or `disown` within proper scope?** One alters process signal handling, the other alters shell job/HUP behavior.
6. **Were stdout/stderr still attached to the terminal/SSH pipe?** Redirect stdin, stdout, stderr, and any other FDs as needed.
7. **Did a session manager, runner, or container kill the process?** `nohup` does not grant immunity from those.
8. **Does the PID still point to the same process?** Verify process name/state to guard against PID reuse.
9. **Were there children/grandchildren?** Stopping one PID does not prove the entire tree stopped.
10. **Where are results stored?** Log files, status artifacts, job manager, or task queue?
11. **Was the log truncated, disk full, or permission lost?** Never conclude "job died" just because log output stopped.
12. **Are deadlines, retries, and health checks configured?** A surviving yet hung process is still an operational failure.
13. **Is proper ownership configured?** For critical tasks, use a scheduler or service manager.

## 21. Self-Verification Exercises

### Exercise A — `&` and `wait`

In Bash:

```bash
sleep 2 &
pid=$!
printf 'Caller continues\n'

if wait "$pid"; then
  printf 'Child finished successfully\n'
else
  status=$?
  printf 'Child failed: %s\n' "$status" >&2
fi
```

Explain why the first `printf` can execute before `sleep` finishes, and why `wait` is the only place to collect this child's final exit status.

### Exercise B — Three Shell Exit Scenarios

Distinguish:

1. Typing `exit` in an interactive login Bash shell with `huponexit` enabled.
2. Interactive Bash receiving `SIGHUP` due to terminal/connection drop.
3. A CI runner finishing a job and terminating processes in the step's group/cgroup.

Why does `command &` fail to guarantee survival across these three scenarios? Which scenario does `nohup` help with, and which ones does it not solve?

### Exercise C — `nohup` and Descriptors

Analyze:

```bash
nohup worker < /dev/null > worker.log 2>&1 &
pid=$!
```

Identify the role of each redirection and `&`. If stdout still pointed to a closed SSH pipe, what errors could happen even if the process ignores `SIGHUP`? Why should you never test with a `worker.log` holding critical data?

### Exercise D — `disown -h` and `disown`

In a Bash terminal with job control, assume `jobs` confirms job number `2`. Distinguish:

```bash
disown -h %2
disown %2
```

How does one command alter **shell HUP handling** and the other alter the **job table**? Why must you never guess `%2` from a different terminal?

### Exercise E — Shell Exit and PID

A child Bash prints a background child's PID and exits. You open a new Bash shell under the same account. Why can `wait <PID>` in the new Bash normally **not retrieve** the old child's status? Why does `ps` showing a PID still fail to prove it is the same job or that the job is making progress?

### Exercise F — Temporary Path Experiment

Run the bounded experiment in Section 12 in a test environment without touching real files. If `result.txt` appears, what did you observe? If it does not appear, can you conclude **with certainty** that Bash sent `SIGHUP`? How can host load, session policy, I/O streams, and cleanup timing affect the outcome?

### Exercise G — Cleaning Up Children When Launcher Exits

Review the `cleanup` skeleton in Section 13. Determine:

- When can the `EXIT` trap run, and when cannot it run?
- Why must the PID be saved right after launch?
- Why must cleanup verify `child_pid` before sending TERM?
- Why is killing only the direct child insufficient for complex process trees?
- If the launcher intentionally hands a job to a scheduler, who owns cleanup?

### Exercise H — CI Requiring Per-Job Status

Write Bash pseudocode running two independent tests in parallel, saving both PIDs and `wait`ing on each PID, returning non-zero if either fails. Why is `wait` without arguments followed by printing "all succeeded" insufficient? If CI cancels the step mid-run, what policy should the script apply to running children?

### Exercise I — PowerShell and Session Exit

In PowerShell, compare `Start-Job`/`Wait-Job`/`Receive-Job` with `Start-Process -PassThru -Wait`. When a **PowerShell session closes**, why cannot `Start-Job` be assumed to persist durably? Is a process launched by `Start-Process` guaranteed to survive when a remote session is torn down?

### Exercise J — CMD and Console

Distinguish:

```bat
echo One & echo Two
start "" /b cmd /d /c "echo Background-ish"
start "" /wait cmd /d /c "exit /b 7"
```

Why does `&` in CMD not mean background execution? What do `/b` and `/wait` mean, and why is `/b` not synonymous with independence from the console or Windows session?

### Exercise K — Designing a Task to Survive Logout

A report computation is expected to run long and must finish even if the user disconnects SSH. Build a decision table comparing `nohup`, `disown`, `tmux`, `setsid`, and a scheduler/service manager based on:

- Is interactive terminal access needed after reconnecting?
- Are auto-restart, health checks, retries, and log retention needed?
- Is the job permitted to keep running under account/infrastructure policies?
- Who persists the final result and error code?
- Who manages file/secret permissions and cleanup after host reboot?

Recommend an option with clear ownership. Never substitute a "magic command" for real operational requirements.

**Target outcome:** Learners understand that **background tasks are not guaranteed to survive after the shell exits**; distinguish `exit`/hangup/session-manager shutdown; use Bash `&`, `$!`, `wait`, `jobs`, `SIGHUP`, `huponexit`, `nohup`, `disown`, and `setsid` within proper scope; manage stdin/stdout/stderr, statuses, and cleanup; and choose a job/service manager when durability is required instead of confusing PowerShell/CMD mechanisms with Bash.
