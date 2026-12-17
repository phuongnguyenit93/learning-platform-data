# Job Control with `jobs`, `fg`, and `bg`

> **Chapter:** Terminal Interaction
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing script authoring, process control, PATH configuration, and distinguishing Bash from PowerShell to automate tasks safely and testably.

You are running a long check command in a terminal, and you realize you need to type another command without waiting. You press **Ctrl+Z**, type `bg`, keep working, and then use `fg` to bring the task back on screen. These seemingly simple actions belong to **job control**: a coordination mechanism among an interactive shell, the operating system, process groups, and the controlling terminal.

Understand the boundaries: `bg` does not turn a process into a permanent service, `jobs` does not list every process on the machine, Ctrl+Z is not the same as Ctrl+C, and `fg %1` does not mean "bring PID 1 to the foreground". Job control inside an **interactive Bash session with a TTY** also differs markedly from launching background processes with `&` inside an **automated script**. PowerShell and CMD also have their own kinds of "jobs" that are not identical to Unix terminal job control.

This lesson explains the model, commands, signals, hands-on labs, status reading, and common incidents in SSH, CI/CD, and scripts. The goal is to operate confidently **without stopping the wrong process or losing data**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish process/PID, process group/PGID, session, shell job, and controlling terminal.
2. Understand how the shell determines which process is in the **foreground** and which is in the **background**.
3. Use `&`, `jobs`, `jobs -l`, `jobs -p`, `fg`, and `bg` in an interactive shell that supports job control.
4. Use jobspecs `%1`, `%+`, `%%`, `%-` and explain why they are not PIDs.
5. Distinguish Ctrl+Z (**suspend**) from Ctrl+C (**interrupt**) and Ctrl+\\ (**quit**, on supported environments).
6. Recognize `SIGTSTP`, `SIGCONT`, `SIGINT`, `SIGTTIN`, `SIGTTOU`, `SIGHUP`, and their limits.
7. Predict what happens when a multi-process pipeline is moved to the foreground or background.
8. Understand when a background process attempting to read from the terminal can be stopped.
9. Collect the exit status of background processes using `wait` in automated scripts.
10. Distinguish `nohup`, `disown`, `tmux`/`screen`, and long-running service managers.
11. Recognize the limitations of job control in non-interactive shells, pipelines, CI, and TTY-less environments.
12. Compare Unix shell job control with `Start-Job`/`Get-Job` in PowerShell and `start` in CMD.
13. Test job control inside a lab terminal without affecting out-of-scope processes.

## 2. A practical example to orient yourself

In an interactive Bash terminal, enter:

```bash
sleep 90
```

The terminal does not return the prompt while the command is waiting. To pause it temporarily:

```text
Press Ctrl+Z
```

Bash may report:

```text
[1]+  Stopped                 sleep 90
```

Inspect:

```bash
jobs
```

Then resume the job in the background:

```bash
bg %1
```

Bring it back to the foreground:

```bash
fg %1
```

If you want to **interrupt** the foreground job, use Ctrl+C instead of Ctrl+Z.

**Prerequisites for this example:** Must be run in an **interactive shell with a controlling terminal and job control support** (such as Bash in a regular terminal window). These commands and shortcuts do not mean the same thing when copied into a `.sh` file executed in CI.

**Do not use this example with database migrations, data-overwriting commands, or operations where you do not know whether pausing mid-way is safe.** `sleep` is a simulated task that modifies no files, making it appropriate for a lab.

## 3. Process vs. shell job

A process is an execution unit managed by the operating system and typically referenced by a **PID**. A shell job is a **unit of work tracked in the current shell's job table**. One job can contain one or more processes.

| Term | Example | Key point |
| --- | --- | --- |
| Process | A `sleep` process with PID 5421. | PID belongs to OS-level process management. |
| Process group | Multiple processes sharing a PGID, e.g., a pipeline. | The terminal normally sends a signal to the **foreground process group**. |
| Shell job | `[1] sleep 90`. | `1` is the **shell job number**, not PID 1. |
| Foreground job | Command currently receiving direct terminal interaction. | The shell transfers terminal foreground ownership to the job's process group. |
| Background job | Job that does not own the terminal foreground. | Can still run, print output, or be stopped when reading the terminal. |
| Session/controlling TTY | Session attached to a specific terminal. | Affects terminal signals, foreground group, and hangup behavior. |

**Pipeline example:** When running `producer | consumer`, the shell can manage **the entire pipeline as a single job** even though it spawns at least two processes. Therefore, `jobs -l` does not always show a one-job-to-one-PID relationship.

## 4. The foreground process group model

In an interactive shell supporting job control, the shell typically uses process groups to coordinate work. The terminal has one **foreground process group** at any moment, rather than an immutable "single foreground PID".

```mermaid
flowchart TD
    T["Terminal / controlling TTY"]
    SH["Interactive Bash"]
    F["Foreground job / PGID A"]
    BG["Background job / PGID B"]
    K["Ctrl+C or Ctrl+Z key"]
    T --> SH
    SH --> F
    SH --> BG
    T --> K
    K -->|"Signal to foreground process group"| F
    BG -.->|"Does not own terminal foreground"| T
```

When starting a foreground job, the shell normally transfers terminal foreground ownership to the job's process group; when the job finishes or stops, the shell reclaims control to print a prompt and read the next command.

### Important consequences

- Ctrl+C normally targets the **foreground process group**, not every process owned by the user.
- A background job is not automatically hit by Ctrl+C typed in the terminal when it is outside the foreground group.
- A pipeline with multiple processes can receive terminal signals together.
- A shell tracks jobspecs in **its own job table**; two terminal windows have two separate job tables.

Details depend on the shell, OS, and job-control mode, yet the process group model explains most observed behavior.

## 5. Interactive terminals and job-control mode

Full job control requires cooperation between the shell and a controlling terminal. In interactive Bash, **monitor mode** is usually enabled:

```bash
set -o | grep monitor
```

You may see `monitor on`. In Bash:

```bash
set -m
```

enables monitor mode when supported, while:

```bash
set +m
```

disables it. **Do not toggle monitor mode in an important working shell just to test an example.**

### Why are non-interactive scripts different?

When running:

```sh
sh ./task.sh
```

the shell inside the script is normally **non-interactive**. It can start background jobs with `&` and wait with `wait`, but you should not assume `fg`, `bg`, Ctrl+Z, or jobspecs behave as they do in an interactive terminal. CI scripts, cron jobs, and TTY-less containers also lack a user-session terminal control model.

**Distinguish two problems:**

1. **Interactive job control:** A human manages foreground/background jobs in a terminal.
2. **Programmatic process coordination:** A script saves PIDs, runs tasks concurrently, waits for results, handles signals, and performs cleanup.

Both share some terminology, yet **they cannot be substituted for one another**.

## 6. Foreground: commands holding terminal interaction

When you type:

```bash
sleep 60
```

the shell normally waits for the foreground job to finish before printing a new prompt. While waiting, the terminal associates its foreground with `sleep`'s process group rather than the shell reading new commands.

A real program can read from the keyboard, draw a text UI, and receive Ctrl+C or Ctrl+Z.

### Ctrl+C does not mean "exit shell"

In a properly functioning terminal, Ctrl+C generates `SIGINT` for the foreground process group. If the program uses default signal behavior, it typically terminates; the shell remains alive to accept the next command.

However, a program can handle or ignore the signal; Ctrl+C does not always terminate it immediately. In particular, complex interactive programs may bind Ctrl+C to a custom internal action.

## 7. Background: launching with `&`

To avoid waiting immediately, append `&`:

```bash
sleep 60 &
```

Interactive Bash usually prints:

```text
[1] 5421
```

Where:

- `[1]` is the **job number**.
- `5421` is the **PID** reported in this simple case—an illustrative number that will not repeat identically on your machine.
- The shell usually returns the prompt immediately so you can run other commands.

A background command still consumes CPU/RAM or waits on I/O. The `&` operator **does not** limit resources, automatically record errors, or turn the job into a daemon.

### `$!` in Bash and POSIX shells

Immediately after launching:

```sh
sleep 60 &
pid=$!

printf 'Background PID: %s\n' "$pid"
```

`$!` holds the PID associated with the most recently created asynchronous list per shell rules. Save it **right after `&`**, because launching another background command updates `$!`.

**Do not confuse:** `pid=$!` is PID data; it is not the exit code of `sleep`.

## 8. `jobs`: inspecting the current shell's job table

In interactive Bash:

```bash
jobs
```

Example:

```text
[1]-  Running                 sleep 60 &
[2]+  Stopped                 sleep 90
```

Meaning:

- `[1]`, `[2]` are job numbers local to this shell.
- `Running`, `Stopped` are states tracked by the shell.
- The `+` marker identifies the **current job** chosen by the shell, typically the default if you run `fg`/`bg` without arguments.
- The `-` marker identifies the **previous job**.
- The trailing command text is what the shell displays so the user can recognize the job.

### `jobs` is not `ps`

`jobs` only shows jobs that the current shell **manages and still keeps in its job table**. It does not list all processes on the machine, cannot inspect jobs in another terminal, and does not replace OS process-inspection tools like `ps` or Task Manager.

A completed job may briefly appear as `Done` and then be removed from the table once the user is notified. Therefore, **job numbers can be reused** and must not be treated as long-lived stable identifiers.

## 9. `jobs -l`, `jobs -p`, and the meaning of PIDs

Bash and supporting shells typically offer:

```bash
jobs -l
```

to display job info alongside PIDs, and:

```bash
jobs -p
```

to print PIDs/identifiers per the shell's rules. Depending on the shell, `jobs -l` lines for a pipeline may show multiple members or format them differently.

| Command | When to use | Limitations |
| --- | --- | --- |
| `jobs` | Want to see Running/Stopped/Done jobs in the current shell. | Not all system processes. |
| `jobs -l` | Want PIDs alongside job info for cross-checking. | Output formatting varies across shells. |
| `jobs -p` | Want PIDs from the job table. | Not a unified API for retrieving every PID in arbitrary process trees. |
| `ps` | Inspect processes at the OS level. | Does not replace the shell's jobspec table and wait state. |

**Caution:** `jobs -p` is helpful for observation, but do not turn it into a semaphore/worker pool by counting output lines. Both the job table and process states can change between checking and acting.

## 10. Jobspecs `%1`, `%+`, `%%`, `%-`

The `fg`/`bg` commands accept a **jobspec**: special syntax referring to a job in the current shell.

| Jobspec | Typical meaning in Bash |
| --- | --- |
| `%1` | Job number `1`. |
| `%2` | Job number `2`. |
| `%+` or `%%` | Current job, usually marked with `+` in `jobs` output. |
| `%-` | Previous job, usually marked with `-`. |
| `%prefix` | Job whose command text starts with `prefix`, if unambiguous. |
| `%?substring` | Job whose command text contains `substring`, if uniquely matched. |

Example:

```bash
fg %2
bg %1
```

These do not target PID 2 or PID 1. They target **job 2** and **job 1** managed by interactive Bash.

### Avoid ambiguous jobspecs in important environments

If multiple jobs start with `sleep`, `fg %sleep` can be ambiguous. Check first:

```bash
jobs -l
```

and then choose `%1`, `%2` specifically. For automated scripts, prefer **directly saved PIDs** over jobspecs matched by displayed command text.

## 11. `fg`: bringing a job to the foreground

The command:

```bash
fg %1
```

instructs the shell to place job 1 in the **foreground**; if the job is stopped, the shell normally sends a signal to **resume** it before waiting for it.

Example sequence:

```text
$ sleep 60
[Press Ctrl+Z]
[1]+  Stopped                 sleep 60
$ jobs
[1]+  Stopped                 sleep 60
$ fg %1
sleep 60
```

After `fg %1`, the prompt may not reappear immediately because the shell **waits on the foreground job**. Once the job finishes, the shell returns the prompt. If you press Ctrl+Z again, the job returns to the Stopped state.

### `fg` does not duplicate or restart work

`fg` does not re-run a command from the beginning. It controls an **existing job**, moves its process group into the foreground, and resumes it if stopped.

If a command has already exited, you cannot use `fg` to "revive" completed work. To run it again, launch a new job explicitly, taking data state and task idempotency into account.

## 12. `bg`: continuing a job in the background

When a job is stopped, use:

```bash
bg %1
```

to tell it to keep running **in the background**. Bash usually reports that the job resumed:

```text
[1]+ sleep 60 &
```

Key points to understand:

- `bg` **does not bring the job to the foreground**.
- `bg` normally sends `SIGCONT` to the stopped job.
- If the job tries to read from the keyboard, it may **stop again** when attempting terminal input in the background.
- A job that already finished or belongs to another shell cannot be resumed via `%1`.
- `bg` does not automatically silence stdout/stderr; output lines may still interleave with your prompt.

### `bg` is not "detach"

A job resumed in the background normally still belongs to the active shell/session, may still hold file descriptors pointing to the terminal, and can be affected when the terminal closes. To keep work alive across SSH disconnects, use another mechanism such as `tmux`, `screen`, or a service manager.

## 13. Ctrl+Z: pausing temporarily, not terminating

In many Unix terminals, Ctrl+Z maps to the suspend character, typically generating **SIGTSTP** for the foreground process group. The default reaction is to **stop the process** (*stopped*).

A stopped job:

- Still exists as a process.
- May still hold RAM, file descriptors, locks, and other resources.
- Performs no normal work until resumed.
- Can be put back into a running state with `fg` or `bg`.
- Does not mean the command finished successfully.

### A common reasoning mistake

Seeing:

```text
[1]+ Stopped editor file.txt
```

does not mean the editor saved the file or exited. It may simply be **suspended**; the file can still be open, unsaved, or holding an unreleased lock.

**Never press Ctrl+Z on state-sensitive tasks** unless you understand the consequences of pausing mid-execution, especially for programs holding transactions, network connections, or locks.

## 14. Ctrl+C: interrupting a foreground job

Ctrl+C typically generates **SIGINT** for the foreground process group. The program may:

1. Terminate with default behavior.
2. Catch the signal, clean up, and exit.
3. Ignore the signal.
4. Interpret the signal as a controlled cancellation request.

Therefore, **Ctrl+C and Ctrl+Z are not interchangeable**:

| Key | Typical signal | Practical intent |
| --- | --- | --- |
| Ctrl+Z | `SIGTSTP` | Pause foreground job so it can be `fg`/`bg`'d later. |
| Ctrl+C | `SIGINT` | Request interrupting the foreground job. |
| Ctrl+\\ | `SIGQUIT` | Request quit; some systems/programs may produce a core dump. |

Key mappings depend on terminal settings (`stty`), shell, application, and OS. Some raw-mode programs handle keys themselves and do not generate terminal signals as expected.

### Do not use Ctrl+\\ in labs unless necessary

`SIGQUIT` can terminate a program and generate a core dump, leaving unwanted files behind. This lab only uses **sleep**, Ctrl+Z, and Ctrl+C to minimize side effects.

## 15. `SIGSTOP`, `SIGTSTP`, and `SIGCONT` differ

Important POSIX signals:

| Signal | Common meaning | Catchable / ignorable? |
| --- | --- | --- |
| `SIGTSTP` | Terminal suspend request (usually Ctrl+Z). | Program can handle or ignore per system rules. |
| `SIGSTOP` | Forced system stop request. | **Cannot be caught or ignored.** |
| `SIGCONT` | Continue a stopped process. | Causes continuation; can be handled per signal rules. |
| `SIGINT` | Interrupt foreground job. | Catchable/ignorable. |
| `SIGTERM` | Handleable termination request. | Catchable/ignorable. |
| `SIGKILL` | Forced termination. | **Cannot be caught or ignored.** |

`bg`/`fg` typically operate on the job's **process group**, rather than merely signaling a single isolated PID.

### Why isn't `kill -CONT "$pid"` the same as `bg %1`?

Sending `SIGCONT` to a PID can make a process run again, but it **does not automatically manage terminal foreground ownership** or update the shell's job control state the same way. `bg` works through the shell's job table; `fg` also transfers terminal foreground control. For multi-process pipelines, signaling only one PID may not resume the whole job.

## 16. Lab A — Stopping and resuming a simulated job

Perform this only in an **interactive Bash terminal used for practice**. Do not copy this whole scenario into a `.sh` file: key presses are interactive actions.

**Step 1 — run a foreground job:**

```bash
sleep 90
```

**Step 2 — press Ctrl+Z once.** You may see:

```text
[1]+  Stopped                 sleep 90
```

**Step 3 — inspect status:**

```bash
jobs -l
```

Check the actual job number. If the shell displays job number 2 instead of 1, use **the displayed number**, not `%1` blindly.

**Step 4 — resume in the background:**

```bash
bg %1
```

**Step 5 — verify:**

```bash
jobs
```

Normally the status changes to Running.

**Step 6 — bring back to the foreground:**

```bash
fg %1
```

**Step 7 — press Ctrl+C** to interrupt the `sleep` job in the foreground.

Finally:

```bash
jobs
```

to verify the shell has no leftover test job running. `sleep` may finish by timing out before you act; if so, start a new lab job instead of trying to `fg` a job that no longer exists.

## 17. Lab B — Starting in the background from the beginning

Another approach:

```bash
sleep 60 &
jobs
```

The shell may report:

```text
[1]+  Running                 sleep 60 &
```

Bring the background job to the foreground:

```bash
fg %1
```

It may still be running. Press Ctrl+Z to stop it, then:

```bash
bg %1
```

to resume it in the background.

**Difference from Lab A:** `&` starts the job in the background **right from the beginning**, whereas Ctrl+Z stops an already running foreground job; `bg` only continues a stopped job.

There is no need to use `kill -9` to finish the lab. While the job is in the foreground, Ctrl+C is usually enough for `sleep`; if it already exited due to timeout, `jobs` will reflect the new status or stop listing it.

## 18. A job can be a pipeline

Suppose Bash runs:

```bash
sleep 90 | cat
```

This is a pipeline: `sleep` produces no output yet keeps the pipe write end open, while `cat` waits for data/EOF. An interactive shell with job control typically manages **the entire pipeline as one job**, even though two processes exist.

Pressing Ctrl+Z in the foreground can stop the entire foreground process group, causing Bash to report one Stopped job. Afterward:

```bash
jobs -l
bg %1
fg %1
```

controls that job as a single unit.

### Why doesn't `jobs -p` replace `ps`?

The pipeline can contain a PID for `sleep` and a PID for `cat`. Depending on the shell, `jobs -p` may output a representative/process-group-leader PID rather than the entire process tree. When you need to inspect individual processes, use OS inspection tools and understand **PID/PGID**.

### Pipeline exit status

In Bash, normal pipeline status reflects the last command unless `pipefail` is enabled. Thus, bringing a job to the foreground with `fg` **does not automatically verify every pipeline component succeeded**. When you need per-stage error detection, design the pipeline and status collection accordingly.

## 19. When a background job writes to stdout/stderr

A background job can print logs directly onto the same terminal:

```bash
(
    sleep 1
    printf 'Background says hello\n'
) &
```

You may see the output line appear **in the middle of commands you are typing**. That is normal because the job's stdout/stderr file descriptors may still point to the terminal.

### Separating output into files

Inside a dedicated lab directory, you can use:

```bash
sleep 60 > './lab-sleep.out' 2> './lab-sleep.err' &
```

However, this creates/truncates the files if those paths already exist. For real work, pick safe filenames, check directories, and enforce an overwrite policy.

For long-running programs, consider:

- Writing stdout/stderr to destinations controlled by the user.
- Avoiding having multiple jobs write to the same file without synchronization.
- Naming logs by task ID when running concurrently.
- Never printing secrets or tokens to logs.

**Background does not automatically mean silent output.**

## 20. Background jobs reading stdin from the terminal

A subtle pitfall: when a job running **in the background** tries to read from the controlling terminal, Unix systems normally send **SIGTTIN** to the background process group, stopping it by default.

Example (not recommended as a mandatory lab step):

```bash
cat &
```

In a supporting terminal, `cat` can be stopped as soon as it tries to read from the keyboard. `jobs` may report a status like:

```text
Stopped (tty input)
```

**Why?** Under job control rules, only the foreground process group may interactively read from the terminal. A background job cannot "claim" the keyboard merely by using `bg`.

If interactive input is needed, bring the job to the foreground:

```bash
fg %1
```

If the program is meant to run non-interactively, feed stdin from a **file, pipe, or `/dev/null`** per contract instead of assuming the terminal will be available.

## 21. Background jobs writing to the terminal and SIGTTOU

A background job **writing** to the terminal is usually allowed under default settings; that is why background logs often interleave with your prompt. However, terminals have a `TOSTOP` mode that, when enabled, can cause a background process group to stop when attempting to write output.

On supporting systems, inspect the setting:

```sh
stty -a
```

Some terminals display `-tostop` when stopping background writes is disabled, or `tostop` when enabled.

The associated signal is **SIGTTOU**. Beyond regular writes when `TOSTOP` is enabled, certain terminal control operations from the background have their own SIGTTOU rules.

### Do not enable `stty tostop` in the lab

Changing terminal settings can cause running jobs to stop unexpectedly. Unless you know how to restore configuration cleanly, stick to **observing** `stty -a` and learning the concept. For reliable automated scripts, redirecting stdout/stderr to files or a log sink is far more predictable.

## 22. Running, Stopped, Done, and Terminated states

Common shell notifications:

| Message | Approximate meaning | Usually appropriate action |
| --- | --- | --- |
| `Running` | Job is running or resumed. | Monitor; `fg` if interaction is needed. |
| `Stopped` | Job was stopped by a signal. | `fg` or `bg` if safe to resume. |
| `Stopped (tty input)` | Background job tried to read the terminal and was stopped. | `fg` to interact, or supply different stdin. |
| `Done` | Job finished per shell reporting. | Check status if needed; do not `fg` a finished job. |
| `Exit N` | Job exited with nonzero code `N` per shell formatting. | Inspect cause, exit code, and logs. |
| `Terminated` / signal notice | Job was ended by a signal. | Distinguish intentional cancel from failure. |

**A Stopped job can still hold resources.** A Done job may have already been reported and removed from the job table. Exact message strings vary across Bash, Zsh, other shells, and job-notification settings.

Do not interpret `Done` as proof of valid output data: it reflects **process/job termination**, not business-level correctness.

## 23. `jobs` can change every time you look

A background job can finish right after you run:

```bash
jobs
```

By the time you run:

```bash
fg %1
```

it has already exited and the jobspec is no longer valid. That is completely normal for asynchronous processes.

### Practical consequences

- Do not hardcode `%1` in documentation expecting it to always mean the same job.
- Do not treat job numbers as durable IDs across shell sessions.
- When multiple jobs exist, inspect `jobs -l` before acting.
- If a job has finished, check its outputs/logs or start a new run per policy rather than trying to revive it with `fg`.
- In scripts, save PIDs/job handles and handle completion via proper mechanisms rather than relying on an earlier `jobs` listing.

## 24. `fg`/`bg` do not manage jobs in other shells

Open two terminal windows A and B:

- Terminal A runs `sleep 90 &` and prints `[1] PID_A`.
- Terminal B may also have a completely different job `[1]`.
- In terminal B, `fg %1` cannot control job 1 **from terminal A** merely because both share number 1.

Jobspecs are resolved by the shell using **that shell's own job table**. If you must manage an OS-level process from another shell, use authorized process-management tools with the exact PID/process group—and even then, that does not move terminal A's controlling TTY foreground.

### Do not guess PIDs and `kill` blindly

PIDs can be reused. Only send signals to processes you manage or clearly own, and verify identity before acting. Especially avoid sending group signals using numbers guessed from stale output.

## 25. `fg` and `bg` can take a default argument

In Bash, if no jobspec is specified:

```bash
fg
bg
```

the shell normally targets the **current job** (marked `+` in `jobs` output). This is convenient when only one job is paused, but error-prone when several tasks exist.

Good habit:

```bash
jobs
fg %2
```

or:

```bash
jobs
bg %1
```

to name the **exact job**. If job numbers shift because a job finished, inspect the list again.

### `%-` is handy when switching between two jobs

In a session with two paused jobs, `%+` and `%-` normally let you toggle between the current and previous jobs. However, creating or modifying jobs changes current/previous ordering; never treat this syntax as a persistent identifier.

## 26. Pause, continue, and terminate are not the same

These are three distinct operations:

1. **Stop:** the process has not finished, merely paused via a signal.
2. **Continue:** puts a stopped process back into a runnable state.
3. **Terminate:** requests that the process end.

For terminal job control:

| Purpose | Common approach |
| --- | --- |
| Pause a foreground job | Ctrl+Z in a supporting terminal. |
| Resume in the background | `bg %job`. |
| Resume in the foreground | `fg %job`. |
| Interrupt a foreground job | Ctrl+C; depends on program SIGINT handling. |
| Wait for a background job in a script | `wait "$pid"` with a saved PID. |

**Do not use `bg` as a "close job" command.** It resumes the job. **Do not use `fg` as a "restart job from scratch" command.** It only controls the existing job.

## 27. Exit status after a foreground job

When a foreground command finishes, the shell updates `$?` with the command/job result per shell rules:

```bash
sh -c 'exit 7'
printf 'Status: %s\n' "$?"
```

Output `Status: 7` shows the command failed per its exit-code contract.

If you run:

```bash
fg %1
```

and the job then finishes, the shell can also return that job's status through `fg` per its rules. However, that status must be captured **immediately after `fg` returns control**, and you must distinguish the job **stopping again** from the job finishing.

### Avoid reading `$?` too late

```bash
fg %1
rc=$?
printf 'Foreground job status=%s\n' "$rc"
```

`rc=$?` should come right after `fg`. If you run `jobs`, `echo`, or another command before capturing it, `$?` will reflect that command instead.

**Still:** for accurate automation logic, use `wait` and saved PIDs inside scripts instead of manually driving foreground jobs and relying on interactive `$?`.

## 28. Background jobs and `wait`

In a Bash/POSIX script:

```sh
sh -c 'exit 7' &
pid=$!

if wait "$pid"; then
    rc=0
else
    rc=$?
fi

printf 'Background status=%s\n' "$rc"
```

`wait "$pid"` tells the shell to wait for the corresponding child/background job and collect its status. If the child returns `7`, `rc` will normally be `7` as expected.

### Why use `if wait ...`?

With `set -e`, a standalone `wait "$pid"` returning nonzero can make the script exit prematurely before you capture the error code. Placing `wait` inside an `if` condition lets you inspect failures intentionally.

### Do not use bare `wait` to collect every error code

A `wait` command with no arguments waits for known asynchronous jobs, but in POSIX shells it normally returns `0` when all complete; it is **not an aggregate status table of every child exit code**. When you need to detect failure of a specific job, save each PID and `wait "$pid"` individually.

## 29. Shell job control is not a concurrency limiter

Example:

```sh
for number in 1 2 3 4 5 6 7 8; do
    sleep 1 &
done
wait
```

launches eight jobs in the background almost simultaneously. Shell job control can track them, but **it does not cap maximum concurrency**. With thousands of heavy tasks, this can exhaust RAM, PIDs, file descriptors, or overload APIs.

If the goal is capping concurrency at N parallel jobs, build a scheduler/worker pool using PIDs + `wait` or use tools like GNU `xargs -P`, GNU Parallel, or PowerShell `-ThrottleLimit` where appropriate.

**`jobs` is not a rate limiter, and `bg` is not a scheduler.**

## 30. `jobs` in scripts: what to avoid

You might see a script like:

```sh
#!/bin/sh

sleep 5 &
jobs
fg %1
```

Do not treat this as a portable script. Problems:

- Shells executing scripts are normally **non-interactive**, and job control may be disabled.
- `/bin/sh` may not support `fg`/`bg` the way interactive Bash does.
- Jobspec `%1` may not exist or have a foreground TTY.
- Cron/CI runs normally lack a controlling terminal for `fg`.
- Even if `jobs` lists background tasks, that **does not** prove monitor mode is active.

A better design for automation:

```sh
#!/bin/sh

sleep 1 &
pid=$!

if wait "$pid"; then
    printf 'Child completed\n'
else
    rc=$?
    printf 'Child failed with code=%s\n' "$rc" >&2
    exit "$rc"
fi
```

Automated scripts **manage child lifecycles by PID**, without requiring a user interacting with a terminal.

## 31. POSIX sh, Bash, Zsh, and Fish do not behave identically

Shell manuals may all mention `jobs`, `fg`, `bg`, yet actual support varies:

| Environment | Usually true | What not to assume |
| --- | --- | --- |
| **Interactive Bash with TTY** | Has monitor mode and `jobs`/`fg`/`bg`. | Every app handles Ctrl+Z/INT identically. |
| **Interactive POSIX sh with job control** | Has job control mechanisms when supported. | `/bin/sh` on every OS is equivalent to Bash. |
| **Dash / non-interactive sh** | `&`, `$!`, `wait` work for background jobs. | `fg`/`bg` work in every script. |
| **Interactive Zsh** | Rich job control support. | Option syntax and messages match Bash verbatim. |
| **Interactive Fish** | Has job control, but different shell syntax. | Bash scripts run unmodified in Fish. |
| **BusyBox ash** | Features depend on build/config. | Minimal embedded builds always include full job control. |

These labs primarily target **interactive Bash on Unix-like systems**. For portable scripts, stick to simple POSIX constructs and avoid single-shell or single-version extensions.

## 32. Checking for a TTY and interactivity

In POSIX shell:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

Depending on the descriptor number:

```sh
[ -t 1 ] && printf 'stdout is a terminal\n'
[ -t 2 ] && printf 'stderr is a terminal\n' >&2
```

`[ -t 0 ]` only checks whether descriptor 0 points to a terminal. It **does not prove the shell is in interactive job-control mode** or that the terminal is the controlling terminal.

In Bash:

```bash
case $- in
    *i*) printf 'Interactive Bash shell\n' ;;
    *) printf 'Non-interactive Bash shell\n' ;;
esac
```

The letter `i` in `$-` reflects the interactive flag. Combining that with checking for a controlling TTY and monitor mode gives the complete picture.

**Never call `fg` in a script just because `[ -t 0 ]` succeeded.** A script with a terminal stdin can still be running in a non-interactive shell with job control off.

## 33. `stty -a`: terminal control key settings

In a Unix-like terminal:

```sh
stty -a
```

may display control characters such as:

```text
intr = ^C; quit = ^\; susp = ^Z;
```

This is an illustrative example, not necessarily your system's exact output.

| Attribute | Role |
| --- | --- |
| `intr` | Interrupt request character, usually Ctrl+C. |
| `susp` | Suspend request character, usually Ctrl+Z. |
| `quit` | Quit request character, usually Ctrl+\\. |
| `tostop` | Setting governing background jobs writing to the terminal. |

In terminal emulators, IDEs, notebooks, or containers, settings can differ. `stty` can fail if stdin is not a terminal; that is why scripts in pipelines cannot rely on the same interactive controls.

### Avoid altering configuration before knowing how to restore it

Some `stty` commands alter echo, canonical input, or control characters. Misusing them can leave a terminal "not showing typed characters". To learn job control, **only read `stty -a`**; do not change settings. In automated scripts, redirecting stdout/stderr to files or a proper log channel is far more predictable.

## 34. `SIGHUP`: what happens when closing the terminal?

When a terminal session or controlling connection drops, the OS and shell may send **SIGHUP** or related signals according to session/job-control rules. Interactive Bash also has its own policies on exit for running and stopped jobs.

Unsafe assumptions:

- "I used `&`, so the job is guaranteed to survive logout."
- "I used `bg`, so the job is no longer tied to the terminal."
- "Closing the window only removes the prompt and won't affect children."
- "Every SSH/container environment sends SIGHUP the same way."

**Reality:** Depending on the shell, terminal, process group, session, configuration, and supervisor, a job may receive SIGHUP, be terminated by a service manager, or stay alive with broken I/O channels.

If long-running work must survive disconnection, pick a suitable mechanism and **test your actual deployment environment**, instead of relying on `bg`.

## 35. `nohup`: ignoring SIGHUP is not full daemonization

On many Unix-like systems:

```sh
nohup some-command > './job.log' 2>&1 < /dev/null &
```

`nohup` typically configures the command to ignore **SIGHUP**, helpful against hangups in some environments. However:

- It is **not** a service manager.
- It **does not** restart crashed jobs.
- It **does not** guarantee survival if the OS forcefully stops the cgroup/container/session.
- It **does not** guarantee the command stops using other session-bound resources.
- It **does not** turn an interactive program into a non-interactive application.
- It **does not** manage status, log rotation, health checks, or deadlines.

The example above uses `some-command` as a placeholder—**do not run it without replacing it with a trusted command**. Redirection `>` truncates existing logs; choose log paths in a workspace you control and verify overwrite rules.

### When is it suitable?

A simple command needing no user input, no restart guarantees, and running in an environment that permits processes to outlive their parent can use `nohup`. For long-running production jobs, prefer a service manager or orchestrator with an explicit lifecycle.

## 36. `disown`: removing a job from Bash's table

Bash provides its own builtin:

```bash
disown %1
```

which typically removes the job from the shell's job table, so the shell no longer manages it under that jobspec. Bash also supports:

```bash
disown -h %1
```

to mark the job not to receive SIGHUP **from Bash when Bash sends hangups to jobs per its rules**, without necessarily removing it from the table right away.

**`disown` is not absolute protection against all signals or supervisors.**

| Action | Main effect | What it does not guarantee |
| --- | --- | --- |
| `bg %1` | Resumes job in the background. | Does not detach from terminal/session. |
| `disown %1` (Bash) | Removes job from Bash's job table. | Does not turn it into a daemon/service. |
| `disown -h %1` (Bash) | Changes how Bash handles SIGHUP for that job. | Does not block SIGHUP from external sources. |
| `nohup command ... &` | Starts command with SIGHUP ignored per the utility. | Does not manage restarts or container lifetime. |
| `tmux`/`screen` | Provides a detachable/reattachable terminal session. | Does not survive machine crash or forced session kill. |

**Note:** `disown` is not a mandatory POSIX shell builtin. Never put `disown` into a portable `/bin/sh` script.

## 37. `tmux` and `screen`: preserving interactive terminal sessions

When working over SSH and needing a shell session you can return to after a disconnect, a **terminal multiplexer** like `tmux` or GNU `screen` is usually better than trying to keep an interactive command alive with `bg`.

Conceptual example when `tmux` is installed:

```sh
tmux new -s lesson-session
```

Inside that session you run commands and can detach using tmux's key shortcut; after reconnecting, run:

```sh
tmux attach -t lesson-session
```

This is an **external utility**, not guaranteed to be preinstalled, and shortcuts/session persistence depend on configuration.

### Distinguishing tmux detach from `bg`

- `bg` puts a **job** in the background within the same shell session.
- `tmux` detaches the **terminal client UI** from a terminal session managed by the tmux server.
- `tmux` can keep a **foreground interactive job inside a pane** even when the user disconnects temporarily.
- If the host reboots or the tmux server is killed, there is no guarantee jobs stay alive.

When tasks must survive reboots automatically, tools like systemd or dedicated orchestrators are better suited than tmux.

## 38. `exit`, `logout`, and shells with stopped jobs

Some interactive shells, including Bash under matching conditions, may warn you when you try to `exit` while **Stopped** jobs remain:

```text
There are stopped jobs.
```

This warning alerts you that you may be leaving an editor or a resource-holding process behind. Do not reflexively type `exit` a second time without knowing the consequences.

### Responsible session exit workflow

1. Run `jobs -l` to see jobs in the current shell.
2. Identify which jobs are Stopped, Running, or Done.
3. For jobs that must finish, resume with `fg`/`bg` and monitor them.
4. For unwanted jobs, cancel them using the application's proper shutdown path and ownership checks.
5. For jobs that must survive logout, use `tmux`, `nohup`, a service manager, or another environment-supported mechanism.
6. Check files, logs, and statuses before closing the session.

Whether a shell warns or sends HUP on exit varies between **login shells**, **interactive shells**, Bash's **huponexit** option, and system policy. Do not treat that warning as a "backup mechanism" for unsaved data.

## 39. When a stopped job still holds files or locks

A stopped process does not have all of its resources released by the OS the way a terminated process does. It can still:

- Hold open file descriptors.
- Hold advisory locks or application-managed lock states.
- Occupy memory.
- Hold open transactions or connections to external systems as seen by the backend.
- Leave the terminal in a display mode needing restoration.
- Block other processes waiting on those resources.

Therefore, `Ctrl+Z` is not a safe way to "freeze" arbitrary tasks. For database operations, editing sessions, or lock-holding programs, use application-supported pause/cancel mechanisms or let them finish cleanly.

**Some resources enforce their own timeouts** while a process is stopped, meaning pausing mid-operation can cause unpredictable errors rather than preserving state.

## 40. Inspecting process groups and TTYs with `ps`

On many Unix-like systems, `ps` can display PID, PPID, PGID, SID, state, and terminal:

```sh
ps -o pid,ppid,pgid,sid,stat,tty,command -p "$pid"
```

Here `pid` must be a variable obtained from a job **you created yourself**. Column syntax and field names vary across GNU/Linux, BSD, and macOS; check `ps` documentation on your current OS.

| Field | Common meaning |
| --- | --- |
| `PID` | Process ID. |
| `PPID` | Parent process ID. |
| `PGID` | Process group ID. |
| `SID` | Session ID. |
| `STAT` | Process state per the utility's notation. |
| `TTY` | Associated terminal, if any. |

### Observation does not imply control permission

`ps` is a point-in-time snapshot. A process may exit or change state immediately afterward, and PIDs can be reused. Never rely on a stale `ps` line to send forced signals to processes serving other users.

## 41. Inspecting the current job without guessing PIDs

Lab example in interactive Bash:

```bash
sleep 60 &
lab_pid=$!

printf 'Launched PID=%s\n' "$lab_pid"
jobs -l
```

If the job is still running, `jobs -l` shows its jobspec and PID info. Then you can inspect:

```bash
ps -o pid,ppid,pgid,sid,stat,tty,command -p "$lab_pid"
```

**Note:** If `sleep 60` finished before you checked, `ps` may find no process. That is not evidence that the shell abnormally "lost the job".

To interact using `fg`/`bg`, rely on the **job number from `jobs`**; to `wait` within the same shell, rely on the **saved PID** and `wait` rules.

## 42. When to use `kill` vs. `fg`/`bg`?

The utility name `kill` can be misleading: on Unix it is used to **send signals**, not solely to terminate.

Conceptual example:

```sh
kill -CONT "$lab_pid"
```

can send a continue request to the process with PID `lab_pid` **that you own**. However:

- It does not automatically move the job to the foreground.
- If a pipeline has multiple processes, signaling one PID does not necessarily affect the whole process group.
- The PID might have expired or been reused.
- SIGCONT can resume a process that is in a sensitive application state.

For **jobs inside your interactive shell**, `fg %job` and `bg %job` are usually clearer and more appropriate for controlling foreground/background placement. Use `kill` when you need to send a specific signal and clearly understand the target process or process group scope.

**Do not use `kill -9` or negative-number group signals in this lab**: those actions can affect much more than your simulated job if you pass the wrong ID.

## 43. SSH interaction: where do the shell and terminal live?

When you SSH into another machine and run Bash, job control happens inside the **shell on the remote machine** and its corresponding terminal (usually a pseudo-terminal allocated by SSH).

Example:

```text
Laptop terminal
    |
    | ssh connection
    v
Remote Bash + pseudo-terminal
    |
    +-- foreground/background jobs on remote host
```

If the SSH connection drops, related processes/sessions may receive a hangup or be handled according to host policy. **Having run `bg` on the remote host does not guarantee the job keeps running.**

### When work must survive disconnects

- Use `tmux`/`screen` on the remote host if you want to resume an interactive session.
- Use a service manager or job scheduler for reliable execution and restarts.
- For simple non-interactive tasks, consider `nohup` with I/O redirection while understanding its limits.
- Write logs and task IDs somewhere retrievable after reconnecting.
- Never use terminal job control as your sole audit mechanism.

## 44. Job control in containers and CI/CD

In a TTY-less container or CI pipeline, you can run:

```sh
some-command &
pid=$!
wait "$pid"
```

to coordinate children, yet **there is no basis for using Ctrl+Z/fg/bg as in an interactive terminal**.

Other characteristics:

- Containers can have their own PID namespace; PIDs inside differ from host PIDs.
- When container PID 1 exits, the runtime normally stops the container lifecycle and associated processes.
- CI runners may enforce timeouts, terminate process groups, or wipe workspaces after a step.
- Non-interactive shells may have monitor mode disabled.
- Service managers can terminate entire cgroups regardless of `nohup`/`disown`.

**For CI:** Use explicit PIDs, exit statuses, timeouts, and cleanup. For interactive sessions: use `jobs`, `fg`, `bg` with the current job table and TTY.

## 45. Moving a job to the background is not a retry mechanism

Suppose a running command fails with exit code `7`. Having previously run:

```bash
bg %1
```

does not make the shell:

- Re-launch the command on error.
- Validate output data.
- Send alerts.
- Collect every child exit code.
- Cap maximum retries or wait duration.

If automatic retries are required, write a script/loop with **explicit termination conditions, retry limits, backoff, timeouts, and error codes**. Job control only adjusts where a job runs and how a user steers it in a terminal.

## 46. PowerShell: `Start-Job` vs. Unix `bg`

PowerShell has **background jobs**, which are not identical to Bash/terminal process-group job control.

Example in PowerShell supporting `Start-Job`:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Job result'
}

Get-Job -Id $job.Id
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

Meaning:

- `Start-Job` creates a background job under PowerShell's job model.
- `Get-Job` lists **PowerShell jobs** managed by the session, not all OS processes.
- `Wait-Job` waits for completion.
- `Receive-Job` retrieves output/error streams per job rules.
- `Remove-Job` removes the job from the session's job repository; it does not delete files created by the job.

On Windows PowerShell 5.1 and PowerShell 7, `Start-Job` typically spawns a child PowerShell process; thread jobs and remote jobs use different models.

### Do not use `fg %1` to control PowerShell jobs

PowerShell has no direct POSIX `fg %1`/`bg %1` equivalent for controlling-terminal process groups using Bash syntax. In PowerShell, use PowerShell's job/command APIs and understand the lifecycle of each job type.

## 47. PowerShell: distinguishing jobs, native processes, and runspaces

| Mechanism | Example | Managed unit |
| --- | --- | --- |
| `Start-Job` | `Start-Job { ... }` | PowerShell background job, typically process-based. |
| `Start-ThreadJob` | `Start-ThreadJob { ... }` if module available | Thread-based PowerShell job/runspace. |
| `ForEach-Object -Parallel` (PowerShell 7+) | `1..5 | ForEach-Object -Parallel { ... }` | Scriptblocks running in runspaces. |
| `Start-Process` | `Start-Process -FilePath ... -PassThru` | Native OS process with PID/ExitCode. |
| `Get-Process` | `Get-Process` | OS processes observable by PowerShell. |
| `Get-Job` | `Get-Job` | PowerShell jobs managed by the session. |

`Get-Job` **does not** list everything returned by `Get-Process`. A job in `Completed` state also does not prove a native executable inside it returned `0`; check `$LASTEXITCODE` inside the scriptblock or return a structured status object.

PowerShell uses `$?` as a Boolean indicating success of the most recent command/statement, while `$LASTEXITCODE` normally holds the exit code of the last native command. That error model differs from Bash `$?`.

## 48. CMD on Windows: `start` is not `bg`

In CMD, syntax like:

```cmd
start "" /b cmd /c "echo demo"
```

can launch a command without opening a new window via `/b`, whereas:

```cmd
start "" /wait cmd /c "echo demo"
```

waits for the command to finish. These syntaxes **do not provide Unix-style job control**:

- No job table with Bash-style `%1` jobspecs.
- No direct `fg %1` and `bg %1` commands.
- `start` does not automatically gather exit codes of backgrounded child processes when not waiting.
- Windows Ctrl+C/Ctrl+Break use console control events rather than POSIX signals.

**Do not paste Bash `jobs`/`fg`/`bg` examples into `.cmd` files expecting them to work.** For accurate background job management on Windows, PowerShell and process APIs are usually more appropriate.

## 49. Safety when multiple jobs print to the terminal

If multiple background jobs run concurrently:

```bash
(
    printf 'Job A: start\n'
    sleep 1
    printf 'Job A: end\n'
) &

(
    printf 'Job B: start\n'
    sleep 1
    printf 'Job B: end\n'
) &
```

their stdout lines can interleave. Never rely on **log line order** to prove completion order or success. `jobs` helps observe status, while the caller should tag logs with a **task ID** and check exit statuses.

For scripts emitting JSON/CSV, mixing background messages into stdout can corrupt the output. Separate clearly:

- stdout for machine-readable output.
- stderr for diagnostics/logs.
- separate log files per job when auditing is required.
- explicit status per worker.

**Job control manages process execution, not output synchronization or file-overwrite protection.**

## 50. Debugging: did the job finish or just stop?

A practical diagnostic workflow:

1. Run `jobs -l` in the **shell that started the job**.
2. Check for `Stopped`, `Running`, `Done`, or error notices.
3. If Stopped, check why: Ctrl+Z, background terminal read, `TOSTOP`, or an external signal.
4. If Running with no output, check whether it is waiting on I/O, sleeping, locked, or blocked on a backend.
5. If Done, inspect outputs and status instead of trying to `fg`.
6. If absent from `jobs`, check which shell owns it, whether it already finished, or whether it was disowned.
7. To inspect OS-level processes, use `ps` or equivalent tools with an **identified PID**, never guessed from a job number.

### Scenario: "ran `bg` and it immediately Stopped again"

When you run `bg %1` and see the job resume only to become Stopped right afterward, a common cause is the job trying to read from the terminal while in the background, triggering SIGTTIN.

The right fix is usually to **bring it to the foreground** for input, or redesign stdin to come from a file or pipe. Running `bg` repeatedly will not solve the fact that the program still wants terminal input.

## 51. Common errors and how to fix them

| Symptom or mistake | Cause | Resolution |
| --- | --- | --- |
| `fg %1` says no such job. | Job finished, job number changed, or belongs to another shell. | Run `jobs -l` in the right shell; do not reuse old IDs. |
| Confusing `%1` with PID 1. | Jobspec differs from PID. | Look at `[1]` in `jobs` vs. `$!`. |
| Typed `bg` but program goes Stopped again. | Background job tried to read TTY, receiving SIGTTIN. | Use `fg` to interact or supply explicit stdin. |
| Treating Ctrl+Z as "already exited". | Suspending does not terminate the process. | Check `jobs`; resume or cancel per policy. |
| Ctrl+C does not stop the application. | Program catches/ignores SIGINT or uses a different terminal mode. | Check the app's cancellation mechanism; avoid blind kills. |
| `jobs` does not list system processes. | Job table belongs only to the current shell. | Use `ps`/OS tools for system-wide process inspection. |
| Job prints logs mixed into prompt. | stdout/stderr remain attached to the terminal. | Redirect logs or run inside a multiplexer. |
| Closing SSH kills the job. | Background job remains tied to session/HUP policy. | Use `tmux`, a service manager, or `nohup` appropriately. |
| `nohup` still fails to keep job in container. | Container/cgroup is stopped forcibly. | Use the platform's lifecycle mechanisms. |
| `disown` missing in `/bin/sh`. | Bash extension, not required by POSIX. | Do not use in portable sh scripts. |
| `fg` fails in CI. | Non-interactive shell lacks job control/TTY. | Track PIDs and use `wait`; do not use `fg`. |
| Bare `wait` hides child failures. | No per-child status tracking. | Save PIDs with `$!`, run `wait "$pid"`. |
| Stopped job still holds locks. | Stopping does not release resources. | Resume/cancel safely per application design. |
| Multi-process pipeline shows one PID in `jobs -p`. | A job can be a process group. | Inspect PGID and members with OS tools. |
| Sent `kill -CONT PID` without foregrounding. | SIGCONT only resumes execution; does not switch TTY foreground. | Run `fg %job` in the owning shell. |
| Concurrent jobs overwrite shared output. | No write synchronization. | Use per-job outputs, a merge step, or locking. |
| Treating `bg` as a concurrency limit. | `bg` does not cap job count. | Use a scheduler/semaphore with explicit N. |
| Pasting Bash syntax into PowerShell/CMD. | Different job model and syntax. | Use `Get-Job`, `Wait-Job`, `Start-Process` properly. |

## 52. Self-check exercises

### Exercise 1 — Job number and PID

A shell prints:

```text
[2] 6381
```

after running `sleep 60 &`. How do `2` and `6381` differ?

**Answer:** `2` is the **job number** in the shell's job table; `6381` is the reported PID. `fg %2` uses the shell jobspec and does not target PID 2.

### Exercise 2 — Ctrl+Z and Ctrl+C

Which key typically pauses a foreground job temporarily, and which typically sends an interrupt?

**Answer:** Ctrl+Z usually sends SIGTSTP to **stop**; Ctrl+C usually sends SIGINT to **interrupt**. Programs can handle signals, so actual effects may vary.

### Exercise 3 — `fg`

Does `fg %1` restart a command from the beginning?

**Answer:** No. It moves the **existing job** to the foreground; if the job is stopped, the shell normally sends SIGCONT to resume it.

### Exercise 4 — `bg`

Does `bg %1` mean the program will live forever across logout?

**Answer:** No. It only resumes a stopped job in the background; the job may still be tied to the terminal/session and subject to HUP or environment shutdown policies.

### Exercise 5 — Viewing current jobs

Which command should you run to view job numbers, statuses, and PIDs in Bash?

**Answer:**

```bash
jobs -l
```

It lists only jobs managed by the current shell.

### Exercise 6 — Current job

In `jobs` output, what does the `+` marker usually indicate?

**Answer:** The current job, which is normally the default target if you run `fg`/`bg` without arguments; `-` usually marks the previous job.

### Exercise 7 — Pipelines

How many shell jobs and how many processes can `cmd_a | cmd_b` involve?

**Answer:** Normally **one shell job** containing at least **two processes** (and potentially more depending on the tools), coordinated via a process group for terminal control.

### Exercise 8 — Background read

Why can `cat &` stop immediately when it attempts to read the keyboard?

**Answer:** A background process group attempting to read the controlling terminal can receive **SIGTTIN** and stop by default; bring the job to the foreground or supply appropriate stdin.

### Exercise 9 — SIGSTOP

Are `SIGSTOP` and `SIGTSTP` completely identical?

**Answer:** No. Both can stop a process, but SIGSTOP **cannot be caught or ignored**; SIGTSTP can be handled by a program under signal rules.

### Exercise 10 — SIGCONT and `fg`

Is sending `SIGCONT` to a PID equivalent to `fg %job`?

**Answer:** No. SIGCONT resumes execution, whereas `fg` also transfers the terminal foreground to the job's process group and waits for interaction/completion.

### Exercise 11 — Automated scripts

Why should CI scripts use `&`, `$!`, and `wait "$pid"` instead of `fg %1`?

**Answer:** CI normally lacks interactive job control and a controlling terminal. Saved PIDs + `wait` are the proper script mechanism for managing background children.

### Exercise 12 — `wait` and status

Write a snippet capturing the exit code of a background child returning `7`.

**Answer:**

```sh
sh -c 'exit 7' &
pid=$!

if wait "$pid"; then
    rc=0
else
    rc=$?
fi

printf '%s\n' "$rc"
```

The resulting code is `7` under normal execution.

### Exercise 13 — `nohup`

Does `nohup` automatically restart a crashed program and rotate logs?

**Answer:** No. It primarily configures SIGHUP handling and certain default I/O behaviors of the utility. Restarts, health checks, and log rotation belong to a service manager or dedicated management tool.

### Exercise 14 — `disown`

Why shouldn't `disown` be used as a POSIX `sh` builtin?

**Answer:** Because `disown` is a feature of Bash and certain shells, not guaranteed across all `/bin/sh` implementations.

### Exercise 15 — Another shell

Terminal A has job `[1]`, and terminal B also has job `[1]`. Does `fg %1` in B control A's job?

**Answer:** No. The jobspec belongs to **shell B's** job table, not a system-wide identifier.

### Exercise 16 — `stty`

What information is `stty -a` useful for inspecting when Ctrl+Z does not behave as expected?

**Answer:** Control characters like `susp`, `intr`, `quit` and terminal modes like `tostop`, provided stdin is genuinely a compatible terminal.

### Exercise 17 — PowerShell

Do `Get-Job` and `Get-Process` in PowerShell return the same list?

**Answer:** No. `Get-Job` manages session PowerShell jobs, whereas `Get-Process` inspects OS processes visible to PowerShell.

### Exercise 18 — CMD

Is `start "" /b ...` in CMD equivalent to Bash's `bg %1`?

**Answer:** No. `start /b` launches commands under Windows' model; CMD lacks Bash jobspecs, `fg`/`bg`, and Unix controlling-TTY job control.

### Exercise 19 — Resource locks

An editor is Stopped due to Ctrl+Z. Can you assume it released its locks and saved the file?

**Answer:** No. A stopped process can still hold file descriptors, locks, and unwritten data. Resume or cancel it cleanly per the application's mechanism.

### Exercise 20 — CI and logout

A job needs to run for two hours on a remote host and continue if your laptop loses network connectivity. What should you consider?

**Answer:** `tmux`/`screen` if you need an interactive reattachable session; a service manager or scheduler if reliable lifecycle management is required; `nohup` may suffice for simple tasks but does not bypass container/session termination policies.

## 53. Checklist for safe job control operations

- [ ] Am I in an **interactive shell with a controlling terminal** where job control is actually active?
- [ ] Have I distinguished job number `%1` from PID `$!`?
- [ ] Did I run `jobs -l` to identify the exact job before running `fg`/`bg`?
- [ ] Do I remember Ctrl+Z is **stop** and Ctrl+C is **interrupt**?
- [ ] Do I understand programs can catch or ignore those signals?
- [ ] Are any Stopped jobs still holding critical resources?
- [ ] Is a background job trying to read the terminal and getting stopped by SIGTTIN?
- [ ] Are background jobs printing to stdout/stderr across my prompt or overwriting files?
- [ ] For pipelines, do I remember one job can contain multiple processes?
- [ ] For long tasks, have I chosen a proper way to survive logout/SSH disconnect?
- [ ] Am I avoiding treating `nohup` or `disown` as a daemon/service manager?
- [ ] Am I avoiding jobspecs from another shell or PIDs from stale logs?
- [ ] Am I avoiding sending signals to PIDs/process groups outside my ownership?
- [ ] Am I avoiding `fg`/`bg` in TTY-less CI scripts?
- [ ] In automated scripts, did I save `$!` and call `wait "$pid"` to collect statuses?
- [ ] Am I avoiding treating `jobs` as a full process list or concurrency limiter?
- [ ] Have I distinguished Bash/POSIX `jobs` from PowerShell `Get-Job` and CMD `start`?
- [ ] After the lab, did I verify no leftover test `sleep` jobs are still Running or Stopped?

## 54. Summary

**Job control is an interactive shell mechanism for coordinating foreground and background jobs through process groups and a controlling terminal.** In Bash with a TTY, `jobs` lists jobs in the **current shell**, `fg %n` brings a job to the foreground, and `bg %n` resumes a job in the background. **Ctrl+Z usually suspends (SIGTSTP), while Ctrl+C usually interrupts (SIGINT)**; the two operations are not equivalent.

A **job is not a PID**, `%1` is not PID 1, and a pipeline can span multiple processes yet be managed by the shell as a single job. `bg` does not detach a job from its session, `nohup` is not a service manager, and `disown` is specific to Bash and certain shells. To survive SSH disconnects, use a terminal multiplexer or a lifecycle-managed orchestrator.

For non-interactive scripts in cron or CI, **do not imitate interactive `fg`/`bg` workflows**; manage child processes with `&`, `$!`, `wait`, explicit exit codes, timeouts, and cleanup. PowerShell background jobs and CMD `start` follow different models, so pick tools matching each ecosystem.

Once you understand the job table, jobspecs, process groups, terminals, and signals, you will **switch cleanly between foreground and background, avoid stopping the wrong processes, and keep long-running terminal tasks under control**.