# exec and Process Replacement in Unix Environments

> **Chapter:** Processes and Jobs  
> **Scope:** Understand `exec` accurately when working with Unix shells and processes: replacing the running program **without creating a new PID**; distinguishing shell `exec` from the `exec*` family of system calls; passing arguments, environment variables, file descriptors, and signals; applying it in wrappers, launchers, pipelines, jobs, and containers. Examples use POSIX `sh` by default, with dedicated sections highlighting Bash extensions and comparing PowerShell.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the differences among a **process**, a **program**, a **PID**, and a **process image**.
2. Describe how `exec` replaces the currently running process's program rather than creating a new child process.
3. Distinguish normal command execution, `fork` then `exec`, calling `exec` from a shell script, and shell optimizations that may vary.
4. Understand why statements after a successful `exec command` **do not return** to run in the old shell.
5. Predict what stays intact and what changes: PID/PPID, current directory, environment, argument vector, file descriptors, signal dispositions, and unexported shell variables.
6. Use `exec "$@"` inside an input-validating wrapper to hand control over to the target program.
7. Distinguish `exec command` from `exec >file` **with no command**; understand how redirection affects the current shell.
8. Understand why `exec` is used in service/container entrypoints, without treating it as a silver bullet for all PID 1, signal, and zombie issues.
9. Distinguish POSIX shells, Bash extensions, and process invocation in PowerShell.
10. Run labs safely inside a **child shell** so you never accidentally replace your interactive terminal.

**Prerequisites:** Comfort running commands, paths/PATH, quoting, environment variables, `$?`, stdin/stdout/stderr, and basic scripting. **Key warning:** `exec` replaces the calling shell process itself; never test `exec` directly in your active terminal until you understand the result.

## 2. The Big Picture: One PID, Two Sequential Programs

When a user runs a program from a shell, a **child process** may be created to execute the command. When a shell invokes `exec` to replace itself, the **existing process** loads the new program in place of the old one.

~~~text
Before exec                         After successful exec

PID 4100: shell wrapper             PID 4100: application
  cwd=/app                            cwd=/app
  env={...}                           env={...} (selected to pass)
  fd 0/1/2                            fd 0/1/2 (unless closed/changed)
  shell code                          application code
         |                                     |
         +---------- exec app ----------------+

No new PID is created solely by exec.
The application inherits the PID and inherited resources of that process.
~~~

This is a conceptual model. PID `4100` is illustrative only, not actual output from a specific machine.

### 2.1. Commonly Confused Terms

| Term | Meaning |
|---|---|
| **Program** | Executable file/code that the operating system can load. |
| **Process** | Running entity managed by the kernel with a PID, state, and resources. |
| **PID** | Process identifier within the relevant PID namespace. Can be reused after exit. |
| **PPID** | PID of the parent process, where provided by the system. |
| **Fork** | Creates a new process based on the current process; parent and child have distinct PIDs. |
| **Exec** | Loads a new program to replace the process image of the **calling process**. |
| **Exit** | Process terminates and leaves status for parent/waiter per system mechanics. |
| **Job** | Shell work-management unit; a job can span **multiple processes** in a pipeline. |

**Key point:** `exec` is not synonymous with `fork`; the two mechanisms are often used together yet perform opposite tasks.

### 2.2. Timeline: Normal Command Execution vs. exec

~~~text
Terminal shell (PID 100)
    |
    | command_name arg                 or             exec command_name arg
    |
    +--> [normally] create child PID 101              No separate child created by exec
              |                                       |
              +--> load command_name                  shell PID 100 replaced by command_name
              |                                       |
              +--> child exits                        command_name exits -> PID 100 exits
    |                                                 (does not return to old shell)
    +--> shell resumes after waiting on child
~~~

Shells can optimize certain cases, so the left side shows the **typical model**, not a guarantee that the shell always calls `fork` for every command. Builtins like `cd` usually run directly inside the shell, and some trailing external commands may be `exec`-optimized by the shell.

## 3. The `exec` Command in POSIX sh

### 3.1. Basic Form

~~~sh
exec command_name argument1 argument2
~~~

The `exec` builtin tells the shell to **replace itself** with `command_name` using the supplied arguments. If replacement succeeds:

- The original shell no longer exists as a running program.
- Statements located **after** `exec` in that shell are not executed.
- The process runs the new program while **keeping its PID** in the same PID namespace.
- The caller/parent observes the final status of the **new program** once the process exits.

### 3.2. Safe Test Inside a Child Shell

~~~sh
sh -c '
    printf "%s\n" "before exec"
    exec printf "%s\n" "from replacement program"
    printf "%s\n" "never reached"
'
printf '%s\n' 'caller still running'
~~~

Expected output:

~~~text
before exec
from replacement program
caller still running
~~~

Because `sh -c` spawns a dedicated shell process for the example, `exec` replaces only this **child shell**. Your interactive shell, being the **parent**, stays alive.

### 3.3. Why Do Lines After `exec` Not Run?

Once `exec` succeeds, there is no return path to the old shell code. The new program runs until it exits or is terminated. There is no "step back to the next command" as when a shell spawns a normal child process.

~~~sh
(
    printf '%s\n' 'A'
    exec printf '%s\n' 'B'
    printf '%s\n' 'C'
)
printf '%s\n' 'D'
~~~

Output:

~~~text
A
B
D
~~~

Parentheses `(...)` create a subshell (a child execution environment). `exec` replaces the subshell's program, not the shell outside the parentheses.

### 3.4. When Not to Use exec

If you want to **run a program and then continue working in the same shell**, do not use `exec`:

~~~sh
printf '%s\n' 'step one'
printf '%s\n' 'step two'
~~~

This snippet illustrates sequencing only. In real workflows, it might be `build` then `test`, or checking files then analyzing results. Writing `exec build` at step one leaves no shell behind to run step two after replacement succeeds.

## 4. Shell `exec` vs. the `exec*` System Call Family

### 4.1. Two Distinct Layers

| Layer | Example | Responsibility |
|---|---|---|
| Shell builtin | `exec /usr/bin/myprogram arg` | Shell parses syntax, expands variables/arguments, then asks the OS to replace the process. |
| System API (POSIX/C) | `execve(path, argv, envp)` | Kernel replaces process image with executable, arguments, and environment. |
| C library | `execvp(file, argv)` | Searches PATH per API rules and invokes the appropriate exec mechanism. |
| Others | `execl`, `execv`, `execlp` | Interface variants for how arguments are passed or programs are located. |

When someone says "call exec," clarify whether they mean the **shell builtin** or the **system call / library function**. At the C level, a successful `execve` **does not return to the caller**; only on failure does it return and set `errno`. At the shell level, error messages and exit codes on failure follow shell rules.

### 4.2. `argv` and `envp` Are Two Separate Datasets

Conceptually:

~~~text
argv = ["myprogram", "--mode", "safe"]
envp = ["PATH=/usr/bin:/bin", "APP_MODE=safe", ...]
~~~

- `argv` is the program's **argument list**, conventionally including element `argv[0]`.
- `envp` is the list of **environment variables** received by the new process.
- `cwd`, uid/gid, file descriptors, resource limits, and other process attributes are not "passed via argv"; they belong to process state under distinct inheritance rules.

### 4.3. Why Do `fork + exec` Usually Go Together?

A parent process often needs to stay alive to continue work and wait for a child program's result:

~~~text
parent process
    |
  fork
    |
    +----> child process (new PID) ---> exec executable
    |                                      |
    |                                      v
    |                                runs executable
    |
    +----> parent continues / waits on child
~~~

`fork` creates the child; `exec` replaces only the **child**. This combination differs from the parent calling `exec` directly. Modern systems may also use `posix_spawn` or other optimizations instead of this exact call sequence; the key takeaway remains **which process is created and which process is replaced**.

## 5. PID, PPID, and Exit Status Across exec

### 5.1. PID Remains Unchanged Across a Successful exec

Suppose a shell program in PID `2050` successfully runs `exec myapp`:

| Attribute | Before exec | After successful exec |
|---|---|---|
| PID | `2050` | Still `2050` |
| Running program | Shell | `myapp` |
| Parent (PPID) | E.g., PID `2000` | Remains the corresponding parent, barring independent lifecycle changes |
| Shell code after `exec` | Not yet run | Nowhere left to run |
| `wait` in parent | May be waiting on PID `2050` | Continues waiting for that PID to exit |

When the parent calls `wait`, the exit code it receives is the **outcome when the new program exits** (or is signaled), not an event meaning "shell exec succeeded so return 0 immediately."

### 5.2. `$$` and Observing PID in the Shell

In many POSIX shells, `$$` expands to the shell's PID. However, inside subshells or under certain optimizations, how a shell reports `$$` may **not intuitively match the executing process**. Never use `$$` inside arbitrary subshells as your sole test for proving actual PIDs at each stage.

To inspect real processes, use `ps` and relevant PID/PPID/command fields on systems supporting them. `ps` flags vary across Unix/Linux/macOS, so do not treat one example's output as universally portable.

### 5.3. Exec Does Not Detach an App From the Current Terminal or Job

Because no new PID is created:

- The new process typically stays in the same **process group** and session, unless the program explicitly acts to change them.
- It typically inherits stdin/stdout/stderr and open terminal/file descriptors unless redirected or closed.
- An outer job-controlling shell can keep tracking **that exact process**.
- `exec` does not mean daemonize, create a session, drop the terminal, or run in the background.

If the goal is detaching a daemon from the terminal or managing a durable service, use an appropriate service manager/entrypoint; do not treat `exec` alone as a full process-management tool.

## 6. Arguments, Quoting, and Passing argv Safely

### 6.1. Preserving Argument Boundaries

In a shell, spaces and special characters can alter argument splitting **before** exec is invoked. Example:

~~~sh
name='Quarterly Report'
sh -c 'printf "argument=<%s>\n" "$1"' sh "$name"
~~~

Output:

~~~text
argument=<Quarterly Report>
~~~

`"$name"` keeps `Quarterly Report` as **one argument**. Omitting quotes lets the shell split it into two arguments, `Quarterly` and `Report`.

### 6.2. `exec "$@"`: The Essential Wrapper Pattern

In shell scripts, `"$@"` expands to separate **positional arguments**, preserving exact boundaries including spaces and empty arguments.

~~~sh
#!/bin/sh
# run-target.sh: minimal wrapper

if [ "$#" -eq 0 ]; then
    printf 'Usage: %s PROGRAM [ARG...]\n' "$0" >&2
    exit 2
fi

exec "$@"
~~~

When run with:

~~~sh
sh ./run-target.sh /bin/echo 'hello world'
~~~

the wrapper hands control to `/bin/echo` with a single argument `hello world`. In production scripts, restrict/validate which commands may be executed; never allow arbitrary executables from untrusted input if the wrapper holds elevated privileges.

### 6.3. Why `exec $*` and Unquoted `exec $@` Should Not Be Used

~~~sh
# Never use when argument boundaries must be preserved:
# exec $*
# exec $@
~~~

Without quotes, word splitting and pathname expansion can alter argument counts and values. Concatenating strings and passing them to `sh -c` or `eval` additionally risks turning data into shell syntax.

**Rule:** For wrappers forwarding positional arguments, use `exec "$@"`. When calling a fixed executable with extra flags, write e.g. `exec /path/to/program --mode safe "$@"` using validated options supported by the target program.

### 6.4. Leading Hyphens and the Target Program

Even when the shell preserves arguments cleanly, the receiving program itself may interpret `-x` or `--help` as an option. Use `--` as an end-of-options marker **if the target utility supports it**, or pass unambiguous paths. Never assume every Unix program supports `--` identically.

## 7. PATH and Selecting the Executable

Shell `exec` must still locate the program to load. Given a name without `/` such as `myapp`, the shell looks it up via `PATH` and its command-resolution rules. Providing an explicit path avoids searching arbitrary PATH directories.

### 7.1. Example With an Explicit Command Path

~~~sh
sh -c '
    printf "%s\n" "starting"
    exec /bin/sh -c '"'"'printf "%s\n" "replaced shell is running"'"'"'
    printf "%s\n" "unreachable"
'
~~~

This example assumes a Unix system with `/bin/sh`. The first child shell prints `starting`, then gets replaced by the second `/bin/sh`; `unreachable` in the first child shell never runs.

### 7.2. PATH Can Be an Attack Surface

If `PATH` is altered to prioritize an untrusted directory, a short command name can resolve to an unintended executable:

~~~sh
# Theoretical illustration only; do not alter your terminal's PATH:
# PATH=/untrusted/bin:/usr/bin:/bin
# exec myapp
~~~

For privileged launchers or sensitive jobs, specify **absolute paths**, verify file/owner/permissions per policy, and sanitize the environment. `exec` does not protect against PATH hijacking by itself.

### 7.3. Executable Files and Execute Permissions

A file containing program code without execute permission, or a path pointing to a directory or broken symlink, can cause exec to fail. Codes `126` and `127` commonly map to **found but not executable** and **command not found** per shell rules; exact messages/codes depend on the shell and program.

Do not treat `[ -x "$program" ]` alone as a guarantee; file permissions and state can change between check and exec (TOCTOU), and actual loading also depends on the dynamic loader, binary format, mount flags (`noexec`), interpreter, and system policies.

### 7.4. Shebangs and Interpreters

A script with the line:

~~~sh
#!/bin/sh
printf '%s\n' 'hello from script'
~~~

When executed with execute permission on a kernel supporting shebangs, the interpreter program is selected from the `#!` line. Exact shebang mechanics are OS/platform-specific; do not equate "exec a script" with "the kernel loads script text as native machine code."

Never assume `#!/usr/bin/env bash` exists on every Unix host, or that runtime PATH/environment always matches your development terminal. Pick an interpreter present in the target environment and test under real deployment conditions.

## 8. Exported Environment Variables Are Inherited; Unexported Shell Variables Are Not

When `exec` replaces the process's program, the new program receives the **environment** prepared for it. Not every variable in the pre-exec shell automatically becomes an environment variable.

### 8.1. Distinguishing Shell Variables From Exported Variables

~~~sh
sh -c '
    unset PRIVATE_VALUE
    PRIVATE_VALUE="only in shell"
    export APP_MODE="training"

    exec sh -c '"'"'
        printf "APP_MODE=%s\n" "$APP_MODE"
        printf "PRIVATE_VALUE=<%s>\n" "$${PRIVATE_VALUE-}"
    '"'"'
'
~~~

Expected output:

~~~text
APP_MODE=training
PRIVATE_VALUE=<>
~~~

`APP_MODE` was exported, so the new shell receives it in its environment. `PRIVATE_VALUE` was only a local variable of the old shell, not exported into the environment. `${PRIVATE_VALUE-}` ensures an unset variable expands to an empty string.

**Do not misunderstand:** `exec` does not "wipe all environment variables." Exported variables pass through per environment rules. However, the new program itself can inspect, modify, or filter its environment.

### 8.2. Per-Command Environment Variables

In POSIX shells, you can set an environment variable for a single command without exporting it permanently in the calling shell:

~~~sh
sh -c '
    APP_MODE=training exec sh -c '"'"'printf "mode=%s\n" "$APP_MODE"'"'"'
'
~~~

Output:

~~~text
mode=training
~~~

This pattern supplies environment variables for that exec invocation; `APP_MODE` applies only to the invoked command context and does not alter the parent terminal.

### 8.3. When a "Clean" Environment Is Needed

If a launcher must tightly restrict the environment, you can use `env` to start from an empty environment where supported (commonly `env -i`, though not guaranteed portable everywhere):

~~~sh
# Conceptual example; requires env supporting -i:
# exec env -i PATH=/usr/bin:/bin APP_MODE=training /path/to/program
~~~

Clearing the environment can strip variables the application relies on (locale, HOME, SSL settings, credential providers). Use it only after compiling a minimal allowlist, testing, and verifying no essential security configuration is dropped.

### 8.4. Other Commonly Inherited Process Resources

Beyond the environment, much process state normally persists across `exec` per OS rules: current working directory, file mode creation mask (`umask`), resource limits, process group/session, user/group credentials (barring intentional changes by executable/security mechanisms), and file descriptors without the close-on-exec flag.

**Do not** assume every attribute stays identical: process memory, code/data segments, custom signal handlers, other threads, and many attributes tied to the old image are reset or replaced. Exact details belong to the POSIX/kernel and C-library contract.

## 9. Redirection With exec: Two Completely Different Behaviors

### 9.1. `exec command >file`: Replaces the Process and Configures the New Program's stdout

~~~sh
sh -c '
    exec sh -c '"'"'printf "%s\n" "saved output"'"'"' > "./demo-output.txt"
'
~~~

The new program writes stdout to `./demo-output.txt` instead of the terminal. **The file is created/overwritten** by redirection before exec; test only inside a newly created lab directory or with verified paths.

### 9.2. `exec >file` Without a Command: The Shell Stays Alive

When `exec` has **no command name**, the redirection applies **persistently to the current shell**:

~~~sh
sh -c '
    exec > "./demo-log.txt"
    printf "%s\n" "line one"
    printf "%s\n" "line two"
'
~~~

Here no new process image is loaded at `exec >`; the shell keeps running and both `printf` statements write into the file.

| Statement | Effect |
|---|---|
| `exec myapp` | Replaces current program with `myapp`. |
| `exec myapp >out.log` | Replaces program and redirects its stdout to file. |
| `exec >out.log` | Keeps current shell alive, redirecting stdout of the **shell and subsequent commands** to file. |
| `exec 2>errors.log` | Keeps current shell alive, redirecting shell stderr to file. |
| `exec 3<config.txt` | Keeps current shell alive, opening file for reading on descriptor 3. |

Any file output redirection using `>` can **truncate an existing file**. Never apply this pattern directly to real files without verifying the path and overwrite plan.

### 9.3. Redirection Order Determines the Result

~~~sh
sh -c '
    exec > "./combined.log" 2>&1
    printf "%s\n" "stdout message"
    printf "%s\n" "stderr message" >&2
'
~~~

Here the shell opens `combined.log` as stdout, and then `2>&1` points stderr to the same destination stdout currently uses. Both messages land in the lab file.

Reversing the order to `exec 2>&1 >combined.log` does not mean the same thing: stderr is duplicated to the **old stdout** first, and then stdout is redirected to the file. Inspecting terminal output can easily mislead if order is ignored.

### 9.4. Saving and Restoring stdout Within the Same Shell

In POSIX sh, an extra file descriptor can be used:

~~~sh
sh -c '
    exec 3>&1
    exec > "./temporary-stdout.log"
    printf "%s\n" "goes to file"
    exec 1>&3
    exec 3>&-
    printf "%s\n" "goes to original stdout"
'
~~~

`3>&1` duplicates current stdout to descriptor 3; `1>&3` restores stdout; `3>&-` closes descriptor 3. **File paths must belong to a dedicated workspace** because `>` overwrites existing files.

This is file-descriptor manipulation, not program replacement. If the shell exits before restoration, stdout does not "magically" revert to the terminal inside that exited process.

## 10. Inherited File Descriptors and the Close-on-Exec Flag

### 10.1. From File Descriptors to Open Resources

A process has a **file descriptor (fd) table** pointing to open file descriptions, sockets, pipes, and I/O resources:

~~~text
Process PID 300                       Process PID 300 after exec
  fd 0 ---> stdin                       fd 0 ---> stdin
  fd 1 ---> output.log                  fd 1 ---> output.log
  fd 2 ---> stderr                      fd 2 ---> stderr
  fd 3 ---> config.txt                  fd 3 ---> config.txt (if not CLOEXEC)
  fd 4 ---> socket                      fd 4 ---> (closed if CLOEXEC set)

    exec program ----> new process image, yet open fds follow inheritance rules
~~~

`exec` does not automatically close all fds. Descriptors **not marked close-on-exec** can remain open in the new program, keeping shared file offsets or active sockets/pipes alive under Unix open-file-description semantics.

### 10.2. What Is `FD_CLOEXEC`?

At the POSIX API level, the `FD_CLOEXEC` flag on a file descriptor instructs the kernel to **close that descriptor upon a successful exec**. C programs configure this via `fcntl`; modern fd-opening APIs offer atomic close-on-exec flags to avoid multithreaded races.

This is a **per-descriptor flag**, not a file permission. Shells also keep internal descriptors for redirections, pipelines, and job control; never assume a descriptor opened with `exec 3<...` stays open or closes across every shell unless implementation docs confirm it.

### 10.3. Why Can Inheriting fds Be Dangerous?

If a wrapper accidentally leaves open a credential file, admin socket, or lock-holding fd, the replacement program inherits access to that unintended resource. Consequences include:

- Data leaks or unintended capability access through leaked fds.
- Pipes failing to reach EOF because a write end remains held open.
- Locks or resources held longer than expected.
- Corrupted writes at unexpected offsets due to shared open file descriptions.

**Rule:** Minimize open fds before `exec`; close or mark unnecessary descriptors close-on-exec, and test how the target app handles stdin/stdout/stderr.

### 10.4. Redirection Still Affects the New Program

~~~sh
sh -c '
    exec sh -c '"'"'printf "%s\n" "hello via stderr" >&2'"'"' 2>&1
'
~~~

The new program loads after redirection is applied; its stderr message goes wherever stdout points. This demonstrates that loading a new program **does not create a brand-new set of stdin/stdout/stderr streams**.

## 11. Signals, Traps, and Process Groups After exec

### 11.1. Exec Does Not "Forward" Signals; It Removes the Middle Process Layer

Suppose a wrapper spawns a child and waits; a **wrapper process** sits between the supervisor and the application needing signal handling. If the wrapper successfully calls `exec app`, the wrapper shell vanishes and the application **takes over the same PID**.

~~~text
Without exec:                       With exec:
Supervisor                          Supervisor
    |                                   |
Wrapper PID 20                     Application PID 20
    |
Application PID 21
~~~

With `exec`, no PID 21 is created just to launch the application. Signals sent directly to PID 20 reach the **new application**. Still, how the terminal sends process-group signals, what policy the supervisor uses, and how the app handles signals must be analyzed separately.

### 11.2. What Happens to Signal Handlers?

Upon a successful exec:

- Signal dispositions set to **custom handlers** in the old program are generally reset to default per POSIX rules.
- Signals set to **ignore** generally remain ignored, with certain standard/system nuances (for example, check environment rules for `SIGCHLD`).
- The process's signal mask has its own inheritance rules and may keep signals blocked.
- Shell traps from the wrapper **do not remain active as shell code** in the new application.

Hence, if a wrapper registers `trap 'cleanup' EXIT` and then succeeds with `exec app`, **do not expect** that trap to run when `app` exits; the wrapper shell has already been replaced.

### 11.3. Cleanup Before or After exec?

If work absolutely requires cleanup **after the application exits**, you may need a living wrapper to wait on the child and process its status. That is a **different architectural choice from exec**:

| Requirement | Recommendation |
|---|---|
| App should inherit wrapper's PID and receive signals directly | `exec app` may fit. |
| Wrapper must clean up / collect results **after app exits** | Do not replace wrapper with exec; run child, `wait`, and clean up explicitly. |
| Need signal forwarding, timeouts, and cleanup together | Use a proper process supervisor rather than expecting a one-line `exec` to do everything. |
| Need to clean up resources **before** handing off control | Complete cleanup first, then call `exec`. |

### 11.4. Do Not Use exec as a Process-Termination Command

`exec` sends no SIGTERM, stops no other jobs, and terminates no existing children spawned by the wrapper. Any surviving child processes remain governed by process/group relationships and OS policies. Managing an entire process tree requires dedicated signal/wait/supervision logic.

## 12. Exec Inside Subshells, Functions, Pipelines, and Background Jobs

### 12.1. Inside a Function: Replaces the **Current Shell**, Not Just Returning From the Function

~~~sh
(
    launch() {
        printf '%s\n' 'inside function'
        exec sh -c 'printf "%s\n" "replacement launched"'
        printf '%s\n' 'not reached'
    }

    launch
    printf '%s\n' 'not reached in subshell'
)
printf '%s\n' 'outer caller survives'
~~~

Output:

~~~text
inside function
replacement launched
outer caller survives
~~~

Calling `exec` inside a function is **not** like `return`. It replaces the program of the entire shell process running the function. Here `(...)` protects the parent terminal.

### 12.2. Inside a Subshell: Replaces Only the Subshell Process

~~~sh
(
    printf '%s\n' 'child before'
    exec sh -c 'printf "%s\n" "child replacement"'
)
printf '%s\n' 'parent after'
~~~

Output:

~~~text
child before
child replacement
parent after
~~~

From the parent's perspective, this is just a child task finishing. Inside the subshell, the prior shell was replaced by the new program.

### 12.3. Inside a Pipeline: Do Not Assume All Stages Run in the Same Shell

~~~sh
printf '%s\n' alpha beta | sh -c '
    exec grep alpha
'
~~~

Here `sh -c` is one pipeline stage; `exec grep alpha` replaces **that stage**, not the user's terminal shell. Shells can isolate pipeline stages in separate processes/subshells; never use exec in a pipeline assuming a variable assignment in an earlier stage modifies the caller.

### 12.4. Background Execution and Job Control

~~~sh
(
    exec sh -c 'printf "%s\n" "background example"'
) &
job_pid=$!
wait "$job_pid"
printf 'job completed with status=%s\n' "$?"
~~~

This example merely prints one line; `&` places the group in the background, and `$!` supplies the PID associated with the most recent job per shell rules. `wait` waits for that job to finish.

**Keep distinct:**

- `&`: changes how the shell launches/tracks the job.
- `exec`: replaces the currently executing process when invoked.
- `wait`: waits for a child/job and retrieves its status.
- `jobs`, `fg`, `bg`: interactive shell job-control features, not exec APIs.

Do not assume `$!` always equals "the last program's PID" across every background pipeline in all shells; verify the exact process model if automation depends on a specific PID.

## 13. Exec in Service Launchers and Container Entrypoints

### 13.1. Eliminating the Wrapper as a Middle Process

An entrypoint script often prepares configuration and then runs the main program:

~~~sh
#!/bin/sh
# Architectural template: target application must exist on the real system.

if [ -z "${APP_MODE-}" ]; then
    APP_MODE=production
fi
export APP_MODE

# Here you can validate config, check inputs, and create needed directories.
exec /opt/example/bin/service --mode "$APP_MODE"
~~~

When the wrapper has no work left after the service exits, `exec` avoids leaving an unnecessary shell sitting between the supervisor and the service. **The path `/opt/example/bin/service` is an architectural placeholder only**, not a preinstalled command for learners to run.

### 13.2. Why Is PID 1 Special in Linux Containers?

Inside a Linux PID namespace, PID 1 takes on special responsibilities when child processes exit, and the kernel handles certain signals differently for PID 1 than for ordinary processes. When a shell runs as PID 1 and invokes `exec service`:

- The service **takes over PID 1** in that namespace if exec succeeds.
- No shell wrapper sits between the container runtime's process manager and the service.
- Yet the service must **handle signals and child lifecycles properly itself**, or rely on a lightweight init/supervisor designed for that role.

`exec` does **not** fix zombie leaks by itself, does not turn an application into a full init, and does not force an app to handle SIGTERM properly. If the service spawns children without reaping/waiting, design proper reaping or use an appropriate init process.

### 13.3. Two Easily Confused ENTRYPOINT Forms

Dockerfile examples (for reading only, no container execution required):

~~~dockerfile
# Exec form: Docker executes the binary directly, needing no shell to replace.
ENTRYPOINT ["/opt/example/bin/service", "--foreground"]
~~~

If the entrypoint requires a shell script:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/opt/example/entrypoint.sh"]
~~~

And `entrypoint.sh` ends with:

~~~sh
exec /opt/example/bin/service --foreground
~~~

In the second case, `exec` is what the **shell script author** invokes to hand the PID over to the final program. Do not confuse Dockerfile's **exec form** with the shell `exec` command; they are two different interface layers.

### 13.4. When Should You Not Exec Immediately?

If an entrypoint must manage multiple processes, wait for all children, collect per-child exit statuses, or run post-processing after the application stops, a single `exec` line may **not satisfy requirements**. Use an appropriate init/supervisor or split services rather than keeping an ad-hoc wrapper shell around an app without proper signal and wait handling.

## 14. Safe Wrappers: Validate First, Then Exec Once

### 14.1. Minimal Launcher Principles

A good wrapper should:

1. Validate arguments and environment variables **before** calling exec.
2. Prepare CWD, paths, and required file descriptors.
3. Restrict allowed executables; never concatenate user input into shell commands.
4. Report errors with a non-zero status when required inputs are missing.
5. Call `exec` only when no further work remains **after** the target application.

### 14.2. Shell Script Example With a Fixed Executable

~~~sh
#!/bin/sh
# safe-launcher.sh: Launcher skeleton for /bin/sh.

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s MODE\n' "$0" >&2
    exit 2
fi

case $1 in
    preview|check)
        mode=$1
        ;;
    *)
        printf '%s\n' 'ERROR: MODE must be preview or check' >&2
        exit 2
        ;;
esac

APP_MODE=$mode
export APP_MODE
exec /bin/sh -c 'printf "launched with APP_MODE=%s\n" "$APP_MODE"'
~~~

This example uses `/bin/sh` itself as the **replacement program** (so the lab requires no external app). The wrapper never calls `eval`, accepts no arbitrary commands, and never executes input strings as code.

### 14.3. Safe Invocation

If saved in the lab directory:

~~~sh
sh ./safe-launcher.sh preview
sh ./safe-launcher.sh check
~~~

Each invocation spawns **a child shell** via `sh script`. Inside that child process, `exec` loads the next `/bin/sh` program. The parent terminal stays alive.

### 14.4. Why Never Use `eval` in a Wrapper?

~~~sh
# Unsafe pattern if input data is untrusted:
# eval "exec $user_supplied_command"
~~~

`eval` forces the shell to **re-parse** the string as source code. Special characters from users can alter execution syntax. Instead, select a controlled executable and preserve parameters as **separate arguments** via `"$@"`.

### 14.5. Do Not Blindly Add `exec` to Every Script

A script like:

~~~sh
# Pseudocode; the three names below are placeholder functions, do not run directly:
validate_input
run_task
write_summary
~~~

has three steps and must continue after `run_task`. Replacing `run_task` with `exec run_task` prevents `write_summary` from running once exec succeeds. To log a summary afterward, keep the wrapper shell alive or delegate that responsibility to another process.

## 15. POSIX sh vs. Bash: Differences to Recognize

### 15.1. Portable Syntax

POSIX shells support `exec command [arg...]` and `exec` redirections without a command. For `#!/bin/sh` scripts, stick to syntax supported by POSIX/target shells:

~~~sh
#!/bin/sh
if [ "$#" -lt 1 ]; then
    printf '%s\n' 'ERROR: missing program' >&2
    exit 2
fi
exec "$@"
~~~

Note that accepting an executable from arguments still requires validating **caller trust**, because it can execute a different program than expected.

### 15.2. Bash Has Builtin `exec` Extensions

In Bash, `help exec` documents extended flags such as:

| Bash Extension | General Effect | Portable to POSIX sh? |
|---|---|---|
| `exec -c command` | Runs command with an empty environment per Bash rules. | No. |
| `exec -a name command` | Sets `argv[0]` passed to command, without changing PID or actual executable. | No. |
| `exec -l command` | Invokes with `argv[0]` marked like a login shell per Bash rules. | No. |
| `shopt -s execfail` | Adjusts **non-interactive** Bash behavior when exec fails. | No. |

Do not rely on `exec -a custom-name` as a guarantee of changing **process name** across all inspection tools: `argv[0]` is just one piece of caller-supplied data; the kernel, `ps`, process title, and executable path follow separate rules.

### 15.3. Bash `execfail` Does Not Make a Successful exec Return

`execfail` affects only **failure** handling of the `exec` builtin in applicable Bash contexts. When `exec` **succeeds**, trailing Bash code still never executes regardless of this option.

### 15.4. Do Not Confuse `exec` With `source` or `.`

| Command | Replaces Process Image? | Consequence |
|---|---|---|
| `. ./config.sh` / Bash `source ./config.sh` | No | Executes file contents inside the calling shell; can modify variables/CWD. |
| `sh ./script.sh` | Does not replace parent shell | Runs script in a child process; parent shell continues. |
| `exec ./program` | Yes, on success | Replaces calling shell process with target program. |
| `( commands )` | Creates subshell context | Changes stay inside subshell; exec there does not replace parent. |

**Exercise extreme caution:** If a **sourced** file contains `exec myapp`, that command can replace the **sourcing shell**, even an interactive terminal. Always inspect scripts from trusted sources before sourcing them.

## 16. PowerShell: Equivalent Goals, No Same Shell Builtin Syntax

PowerShell runs native programs, passes arguments, and can use .NET Process objects, yet **has no POSIX sh-like `exec` builtin** to replace the currently running PowerShell process image directly.

### 16.1. Invoking External Programs With `&`

~~~powershell
& pwsh -NoProfile -Command 'Write-Output "child output"'
Write-Output 'PowerShell caller continues'
~~~

Expected output on a system with `pwsh`:

~~~text
child output
PowerShell caller continues
~~~

Calling `pwsh` as a native child leaves the parent PowerShell process running after the child exits. This is **not exec replacement**. On Windows PowerShell 5.1, `pwsh` may not be installed; choose an available executable for similar tests.

### 16.2. Reading Status After an External Process

~~~powershell
# Pattern: run a real native executable and capture code immediately.
# & $program @arguments
# $code = $LASTEXITCODE
# if ($code -ne 0) {
#     throw "Child program failed with code $code"
# }
~~~

`$LASTEXITCODE` in PowerShell records the exit code of an applicable native executable/script; running another cmdlet may leave this value unchanged. Avoid translating Bash `$?` literally to PowerShell: in PowerShell, `$?` is a Boolean indicating whether the last operation succeeded, not a POSIX numeric exit code.

### 16.3. When No PowerShell Wrapper Is Needed

If the sole goal is running a service's main program, configure the **service manager/launcher** to invoke the executable directly rather than simulating `exec` by calling `Start-Process` and exiting PowerShell. `Start-Process` spawns a **new process**, not replacing PowerShell's PID; `-Wait` and `-PassThru` aid tracking without making it equivalent to exec.

### 16.4. Quick Comparison

| Goal | POSIX sh/Bash | PowerShell |
|---|---|---|
| Run child then continue | `command arg` | `& program arg` |
| Replace running shell with another program | `exec command arg` | No direct builtin equivalent. |
| Run without shell wrapper layer | `exec command` from wrapper | Configure launcher/service to run executable directly. |
| Check native exit status | `$?` right after command | `$LASTEXITCODE` right after command |
| Persistent redirection after changing command | `exec >file` alters current shell | PowerShell redirection has its own semantics; no equivalent exec syntax. |
| Wait for child | `wait` on child/job | `Start-Process -Wait` or corresponding wait API. |

**Do not mechanically translate** `exec "$@"` to `Start-Process`. State whether your goal is keeping the PID, running and waiting, running detached, or managing multiple children, then pick the platform's idiomatic tool.

## 17. Exec Failures and Honest Status Reporting

### 17.1. Successful Exec Never Returns

~~~sh
sh -c '
    exec sh -c '"'"'printf "%s\n" "new program"; exit 7'"'"'
    printf "%s\n" "old shell resumed"
'
rc=$?
printf 'caller saw exit=%s\n' "$rc"
~~~

Output:

~~~text
new program
caller saw exit=7
~~~

The parent shell observes exit code `7` returned by the **replacement program**. Successfully loading the replacement does not mean "wrapper succeeded with 0"; final status must reflect the target program's result.

### 17.2. When Exec Fails, Trailing Handling Code May Still Not Run

Test inside a child shell:

~~~sh
sh -c '
    exec ./program-that-does-not-exist
    printf "%s\n" "might not run after exec failure"
'
rc=$?
printf 'child exited with status=%s\n' "$rc"
~~~

In standard POSIX shells, failing to locate the command commonly results in status `127` and an error on stderr. A **non-interactive** shell may exit immediately when `exec` fails because `exec` is a special builtin; never build logic assuming lines after `exec` always execute.

**Key takeaway:** Calling a nonexistent command normally allows a shell to continue after the non-zero status; however, the `exec` builtin obeys special rules. Validate preconditions **before exec** and let the caller receive a non-zero status if the program cannot be loaded.

### 17.3. Distinguishing Lookup, Permission, and Loader Errors

| Scenario | Common Symptom | Approach |
|---|---|---|
| Command name absent from PATH | Often status `127` | Check PATH and executable location; do not blindly mutate global PATH to "try." |
| File found yet cannot exec | Often status `126` | Check permissions, file type, mount options, interpreter/loader. |
| Shebang points to missing interpreter | May report not found even though script file exists | Check interpreter path and target runtime environment. |
| File busy / invalid binary format | OS-specific code and message | Check executable format and OS contract. |
| Program loaded then exited non-zero | Caller sees **new program's** status | Debug application failure; do not treat as exec syscall failure. |

Codes `126` / `127` are common shell conventions, not complete diagnostics. Never rely on a status code alone as proof of a single root cause, especially when loaders, interpreters, and filesystems are involved.

### 17.4. Pre-Exec Checks Improve Diagnostics Without Guaranteeing Success

~~~sh
#!/bin/sh
target='/usr/local/bin/myapp'

if [ ! -f "$target" ]; then
    printf '%s\n' 'ERROR: application binary is missing' >&2
    exit 127
fi

if [ ! -x "$target" ]; then
    printf '%s\n' 'ERROR: application is not executable' >&2
    exit 126
fi

exec "$target"
~~~

This is a **pattern for study**, not to run without `myapp` at that path. Pre-checks improve error messages, yet file state and permissions can change between test and exec; code after exec is not a reliable fallback across shells.

### 17.5. Exit Codes and CI

In a CI pipeline:

1. Wrapper starts successfully and prepares the environment.
2. Wrapper invokes `exec app`.
3. Application returns `0` or non-zero.
4. CI receives the exit status of the **current process**, now running the new program.

Thus, `exec` prevents the app's status from being masked by a wrapper that logs and exits `0`. Still, if the app itself returns `0` despite failing its task, `exec` cannot repair that exit contract.

### 17.6. Logs, Secrets, and Paths

Never print the entire environment or secret-bearing command lines just to prove `exec` worked. Command-line arguments can appear in process inspection tools/logs depending on the system; environments can also be read by authorized parties. Prefer secret APIs or safer delivery channels, and log **step names/error codes** instead of sensitive values.

## 18. POSIX sh Lab: Unchanged PID, Forwarded argv, and Propagated Exit Code

**Objective:** Observe a shell wrapper replaced by a new program inside the **same process**, space-containing arguments preserved without splitting, exported variables inherited, and the caller receiving the new program's exit code.

**Safety:** The lab creates only an `exec-process-lab` directory and two text files inside your current workspace. It does not replace your interactive terminal because the wrapper is always invoked via `sh ./replacer.sh`. Ensure no directory of that name exists yet; if it does, pick another workspace rather than deleting old data.

### 18.1. Create the Wrapper and Run Two Cases

~~~sh
(
    if [ -e './exec-process-lab' ]; then
        printf '%s\n' 'ERROR: exec-process-lab already exists' >&2
        exit 1
    fi

    mkdir './exec-process-lab' || exit 1
    cd './exec-process-lab' || exit 1

    cat > './replacer.sh' <<'SCRIPT'
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s ok|fail PAYLOAD\n' "$0" >&2
    exit 2
fi

case $1 in
    ok)
        LAB_MODE=ok
        target_status=0
        ;;
    fail)
        LAB_MODE=fail
        target_status=7
        ;;
    *)
        printf '%s\n' 'ERROR: unsupported mode' >&2
        exit 2
        ;;
esac

export LAB_MODE
printf 'wrapper pid=%s\n' "$$"

exec /bin/sh -c '
    printf "target pid=%s\n" "$$"
    printf "mode=%s\n" "$LAB_MODE"
    printf "payload=<%s>\n" "$1"
    exit "$2"
' replacement "$2" "$target_status"

printf '%s\n' 'unreachable after successful exec'
SCRIPT

    printf '%s\n' '--- success case ---'
    sh './replacer.sh' ok 'two words'
    rc=$?
    printf 'caller status=%s\n' "$rc"

    printf '%s\n' '--- failure case ---'
    sh './replacer.sh' fail 'different value'
    rc=$?
    printf 'caller status=%s\n' "$rc"

    printf '%s\n' 'caller still alive'
)
~~~

### 18.2. Expected Output

~~~text
--- success case ---
wrapper pid=<PID_A>
target pid=<PID_A>
mode=ok
payload=<two words>
caller status=0
--- failure case ---
wrapper pid=<PID_B>
target pid=<PID_B>
mode=fail
payload=<different value>
caller status=7
caller still alive
~~~

`<PID_A>` and `<PID_B>` are **illustrative placeholders**, not literal printed text. Within **each run**, wrapper PID and target PID must match because exec replaces the program within the same process. The two runs are separate processes, so their PIDs usually differ, though you should not rely on that as a durable identifier.

### 18.3. Result Analysis

1. `sh ./replacer.sh` spawns a child process environment to execute the script; the parent terminal remains alive.
2. `printf 'wrapper pid...'` runs before exec and observes the current shell's PID.
3. `exec /bin/sh -c ...` loads a new shell into **that exact process**.
4. Target prints `$$`, matching the wrapper's PID before replacement.
5. `LAB_MODE` was exported, so the new shell receives it; payload crosses as a single argument `"$2"` despite containing a space.
6. `exit "$2"` in target produces `0` or `7` for the caller. The `unreachable` line never runs.

### 18.4. Controlled Modifications to Try

1. Remove `export LAB_MODE` (only in the lab file). Does target still receive `LAB_MODE`? Explain using environment inheritance.
2. Replace `"$2"` in the exec call with unquoted `$2`. Does `two words` stay a single argument?
3. Add a `printf` right after exec. When exec succeeds, does that line run?
4. Change `target_status=7` to `target_status=5`. What code does the caller see?
5. Change the executable to a nonexistent path **only in a lab copy**. Observe the exit status and shell behavior when exec fails, without assuming every shell handles failures identically.

**Pass criteria:** Explain why the same process runs two sequential programs, why the PID stays unchanged, and why the caller receives the post-exec program's outcome rather than a separate "exec ran" status.

## 19. POSIX sh Lab: exec Without a Command, File Descriptors, and stdout/stderr

**Objective:** Distinguish `exec >file` (mutates shell redirections while keeping the shell alive) from `exec command >file` (loads a new program); observe an extra file descriptor surviving across exec.

**Safety:** Run only in a writable workspace without an existing `exec-fd-lab`. The lab creates **new files inside this directory** without altering the parent terminal's stdout because every `exec` executes inside a child shell.

### 19.1. Run as a Block

~~~sh
(
    if [ -e './exec-fd-lab' ]; then
        printf '%s\n' 'ERROR: exec-fd-lab already exists' >&2
        exit 1
    fi
    mkdir './exec-fd-lab' || exit 1
    cd './exec-fd-lab' || exit 1

    printf '%s\n' '--- exec without command ---'
    sh -c '
        exec 3>&1
        exec > "./stdout-only.log"
        printf "%s\n" "written to the log"
        exec 1>&3
        exec 3>&-
        printf "%s\n" "stdout restored in child"
    '
    cat './stdout-only.log'

    printf '%s\n' '--- exec with command ---'
    sh -c '
        exec > "./replacement.log" 2>&1
        exec /bin/sh -c '"'"'
            printf "%s\n" "new program stdout"
            printf "%s\n" "new program stderr" >&2
        '"'"'
    '
    cat './replacement.log'

    printf '%s\n' '--- extra file descriptor ---'
    printf '%s\n' 'sample input' > './input.txt'
    sh -c '
        exec 3< "./input.txt"
        exec /bin/sh -c '"'"'
            IFS= read -r line <&3
            printf "fd3=<%s>\n" "$line"
        '"'"'
    '

    printf '%s\n' 'outer caller still active'
)
~~~

### 19.2. Expected Output

~~~text
--- exec without command ---
stdout restored in child
written to the log
--- exec with command ---
new program stdout
new program stderr
--- extra file descriptor ---
fd3=<sample input>
outer caller still active
~~~

### 19.3. Explanation

1. In the first section, `exec 3>&1` saves stdout to fd3, `exec >stdout-only.log` redirects stdout to the file, and `exec 1>&3` restores it. No program replacement happens.
2. In the second section, `exec >replacement.log 2>&1` redirects the child shell's streams; the subsequent `exec /bin/sh -c ...` **replaces that shell**. The new program writes to the file because it inherits fd 1 and fd 2.
3. In the third section, fd3 is opened for reading `input.txt`. The exec'd new program can still read from fd3 because that descriptor was not closed before exec in this lab context.
4. The `cat` commands run in the outer subshell, **not** inside the replaced child shells; therefore they execute and print results.

### 19.4. Controlled Modifications

1. Swap `exec >replacement.log 2>&1` to `exec 2>&1 >replacement.log`. Predict where the stderr message goes.
2. Add `exec 3<&-` before calling the new program in section three. Can fd3 still be read after exec?
3. Remove the stdout restoration in section one. Where does the subsequent `printf` print?
4. Replace `exec /bin/sh -c ...` with `/bin/sh -c ...` without exec. After the child finishes, does the wrapper shell still run further commands?
5. Write another non-secret data file and distinguish **open inherited fds** from `export`ed shell variables.

**Pass criteria:** Read redirection order accurately, distinguish file descriptors from environment variables, and explain why child shell actions leave the parent terminal's stdout intact.

## 20. Inspecting PIDs and State in Real Environments

### 20.1. Why Is `ps` Not Sole Proof?

On Unix systems, `ps` shows PID, PPID, and command. However, how a process name is displayed can reflect executable, `argv[0]`, or platform metadata; one line in `ps` does not necessarily reveal full `exec` history.

For more reliable observation, combine:

- Wrapper PID **before** exec.
- New program PID **after** exec, as in the Section 18 lab.
- Exit code received by caller **after** the new program exits.
- Parent–child relationships and file descriptors where OS inspection permits.

### 20.2. Do Not Rely on PIDs for Long-Term Identity

The kernel can **reuse a PID** after a process terminates. If a script remembers only a PID number without confirming it still represents the intended process, it risks inspecting or controlling a different process later. Serious process managers use more stable lifecycle tracking (process handles, Linux `pidfd` where suitable, or direct parent supervision) instead of storing just a bare number.

### 20.3. Container PIDs vs. Host PIDs Can Differ

When running inside a PID namespace, the same process can have different PIDs when observed from the host vs. from inside the container. The statement **"exec preserves PID"** holds within the same observed PID namespace; it does not mean every tool in every namespace prints the exact same number.

## 21. Common Mistakes and Troubleshooting

### 21.1. "Typed exec and my terminal disappeared"

**Cause:** Ran `exec command` directly in the interactive shell, replacing that shell process; once the new program exited, no original shell remained. **Fix:** Test via `sh -c 'exec ...'` or subshells `( exec ... )`. Run `exec` directly in a terminal only when intentionally replacing the shell session.

### 21.2. "Lines after exec never executed"

**Cause:** A successful exec never returns to the old shell program. **Fix:** Run the command **without exec** if the shell must continue, or move post-processing to a parent/supervisor.

### 21.3. "I thought exec created a new child process"

**Cause:** Confused exec with fork/spawn. **Fix:** Exec replaces only the calling process. A new child process appears only when the shell/app explicitly spawns one, such as a parent invoking `sh -c`.

### 21.4. "PID differs between host and container"

**Cause:** Different PID namespaces. **Fix:** Compare PIDs within the **same namespace**, at the same point in time, verifying which process is being inspected.

### 21.5. "Wrapper received a space-containing payload split in two"

**Cause:** Used `$*` or unquoted `$@`. **Fix:** Use `"$@"` to preserve argument boundaries; quote variables that must pass as single arguments.

### 21.6. "New program doesn't see the shell variable I just set"

**Cause:** Variable was not `export`ed or launcher filtered the environment. **Fix:** Export variables that must pass through, or construct the environment explicitly. Never dump the entire environment as it may contain secrets.

### 21.7. "Exec launched the wrong program"

**Cause:** Altered PATH lookup, colliding executable names, or wrapper accepted untrusted command names. **Fix:** Use a fixed/verified executable path; control PATH and file permissions.

### 21.8. "Script file exists yet reports command not found"

**Cause:** Interpreter in shebang is missing, script has wrong line endings on the shebang line on some Unix systems, or loader/executable was not found. **Fix:** Check the interpreter and runtime environment, not only the script filename.

### 21.9. "Exec returned 127 or 126"

**Cause:** Typically command not found or not executable, respectively. **Fix:** Check path, permissions, binary format, and loader; read stderr. Do not treat the status code alone as complete root-cause proof.

### 21.10. "Code after exec didn't handle exec failure"

**Cause:** In some non-interactive shells, a failed exec causes immediate exit. **Fix:** Validate prerequisites before exec and let the parent/caller handle final non-zero status. In Bash, study `execfail` if custom behavior is genuinely required, without replacing an error contract.

### 21.11. "`exec >log` made all subsequent lines disappear from terminal"

**Cause:** `exec >log` redirects the current shell's stdout even with no command. **Fix:** Put redirections only on **specific commands**, or save/restore fds if intentionally redirecting shell stdout.

### 21.12. "stderr did not go into the log"

**Cause:** Redirected only stdout, or placed `2>&1` before `>log` leaving stderr pointed to the old destination. **Fix:** Use the order `>log 2>&1`; test with dummy data.

### 21.13. "New app holds sockets/files opened by the wrapper"

**Cause:** Open fds without close-on-exec were inherited. **Fix:** Close unneeded resources or set `FD_CLOEXEC` via appropriate APIs. Also check whether lingering open fds prevent pipes/locks from closing.

### 21.14. "Wrapper's `trap EXIT` did not run when app exited"

**Cause:** Exec replaced the shell program; no old shell trap code remains to execute later. **Fix:** Clean up before exec, or keep the wrapper alive when post-exit cleanup is needed.

### 21.15. "Container received SIGTERM yet didn't exit cleanly"

**Cause:** New app ignores/lacks signal handling or runs as PID 1 with special rules; exec does not invent signal handlers. **Fix:** Verify how the app handles TERM/INT, service manager, and init/supervisor; do not treat exec as a shutdown guarantee.

### 21.16. "Zombies appear even though entrypoint used exec"

**Cause:** PID 1 program or subreaper is not reaping its children properly. **Fix:** App must wait/reap children or run under an appropriate init/supervisor. Exec only removes the wrapper shell layer.

### 21.17. "App returns non-zero, CI fails even though exec loaded fine"

**Cause:** Caller receives the final exit status of the new program. **Fix:** This is usually desired behavior; debug the app failure. Never mask status just to make a job look green.

### 21.18. "PowerShell `Start-Process` didn't keep the old PID"

**Cause:** `Start-Process` spawns a new process, not exec replacement. **Fix:** If no middle launcher is desired, configure the service manager to invoke the executable directly; if running/waiting on a child, use appropriate process APIs and expect a new PID.

### 21.19. "Code assumed exec succeeded yet data is still wrong"

**Cause:** Exec only swaps the process image, without validating input schemas or business outcomes. **Fix:** Validate upfront and let the target program emit meaningful exit codes; verify postconditions in the caller if needed.

### 21.20. "Cannot tell which program is running after exec"

**Cause:** Inspection tools may report argv0, process title, executable path, or different namespaces; PIDs get reused after exit. **Fix:** Use proper inspection tools and track process lifecycle rather than reading one name string alone.

## 22. Self-Check Questions

1. Does `exec` in POSIX shell create a new child process or replace the current process?
2. After a successful `exec`, does PID change? What normally happens to PPID?
3. What is the difference between `fork` and `exec`?
4. Why does shell code after `exec /bin/sh` not run when exec succeeds?
5. Why is `sh -c 'exec ...'` generally safer than testing exec directly in the terminal?
6. Inside a POSIX function, does `exec` merely exit the function like `return`?
7. How do `exec command` and `exec >output.log` differ?
8. If you redirect only stdout with `>log`, does the new command's stderr automatically go to `log`?
9. Why do `>log 2>&1` and `2>&1 >log` typically produce different results?
10. Which file descriptors normally carry stdin, stdout, and stderr?
11. What does `FD_CLOEXEC` do to a descriptor?
12. Upon a successful exec, what normally happens to file descriptors without close-on-exec?
13. Why can an unexported shell variable vanish from the new program's environment?
14. What is the difference between `"$@"` and unquoted `$*` in a wrapper?
15. Why is accepting a command string and calling `eval` risky?
16. When an executable name has no `/`, how does PATH matter?
17. What errors do codes `126` and `127` commonly suggest?
18. What event does the status received by the caller after a successful `exec app` reflect?
19. If a script requires cleanup **after the app exits**, should it always exec the app?
20. Does exec forward signals from an old wrapper PID to a new app PID?
21. Upon a successful exec, what happens to custom signal handlers of the old program?
22. Why does `exec` in an entrypoint not automatically solve child zombies?
23. Inside a pipeline, does `exec` in one stage replace the parent interactive shell?
24. What does Bash `exec -a` do, and is it part of POSIX sh?
25. Is PowerShell `Start-Process` equivalent to POSIX shell `exec`?
26. Why can a script file exist while exec still reports command not found?
27. Inside a container, within which PID space does exec preserve the PID?
28. Why can `. ./script.sh` containing exec be more dangerous than `sh ./script.sh`?
29. If a wrapper calls `exec` and the app returns `7`, what code does CI normally see?
30. When should you avoid `exec "$@"` accepting a caller-supplied program?

### 22.1. Short Answers

1. Replaces the current process's process image; creates no new PID.
2. PID stays the same; parent relationship normally stays with the process, barring independent lifecycle changes.
3. Fork creates a new process; exec loads a new program into the calling process.
4. The old shell was replaced and no code remains to execute next.
5. Because it replaces only the **child shell**; the terminal shell stays alive for observation.
6. No; exec replaces the process running the function, whereas return only exits the function.
7. With a command, it replaces the image; without a command, it applies persistent redirections to the current shell.
8. No; stderr needs its own redirection or intentional merging.
9. Because redirections apply left to right; `2>&1` copies stdout's target **at the moment it is evaluated**.
10. Fds 0, 1, 2.
11. Marks the descriptor to be closed upon a successful exec.
12. They can be inherited by the new program according to system rules.
13. Exec passes only the active environment; shell variables usually require `export`.
14. `"$@"` preserves each argument intact; unquoted forms undergo word splitting/globbing.
15. `eval` parses data as shell syntax, creating command injection risk.
16. PATH and command lookup rules determine which executable runs.
17. Typically not executable (126) or not found (127); check stderr and environment details.
18. Status when the **new** program exits, not a status reporting that exec loaded.
19. No; keep the wrapper/supervisor alive to wait on the app and run cleanup, or move cleanup elsewhere.
20. There is no separate shell forwarding layer after exec; the app receives signals on that exact process PID via OS mechanics.
21. Many custom handlers reset to default per POSIX; ignored dispositions follow specific rules.
22. Because reaping/waiting children must be performed by the PID 1 app or init/supervisor; exec does not call wait for them.
23. Typically no; pipeline stages run in separate contexts/processes, though exact shell behavior should be verified.
24. Sets `argv[0]` passed to the executable; this is a Bash-only extension.
25. No; Start-Process creates a new process rather than replacing PowerShell's process image/PID.
26. The shebang interpreter or loader may be missing or non-executable even though the script file exists.
27. The same observed PID namespace; host and container views can show different numbers.
28. Dot/source runs in the caller's shell itself, so an exec there can replace the calling shell.
29. Normally `7`, the new program's code.
30. When caller/input is untrusted or the wrapper holds privileges without restricting allowed executables.

## 23. Checklist Before Putting exec Into Production Scripts

| Question | Verification Action |
|---|---|
| **Does code need to run after the target program?** | If yes, do not exec in the same shell process; run as a child and wait/check. |
| **Want to keep PID or spawn a child?** | Exec keeps PID, fork/spawn creates a new process; verify supervisor requirements. |
| **In an interactive shell?** | Never test exec directly unless intending to replace your session; use `sh -c` or a subshell. |
| **Is the executable trusted?** | Use explicit paths and permissions; never accept arbitrary command names from untrusted inputs. |
| **Is PATH controlled?** | Avoid prioritizing untrusted directories; prefer absolute paths. |
| **Are arguments validated?** | Use `"$@"` or quote each variable; never concatenate strings into `eval`. |
| **Is the environment explicit?** | Export needed variables; never print secrets to logs. |
| **Should file descriptors stay open?** | Close unneeded fds; understand `FD_CLOEXEC` and streams 0/1/2. |
| **Using redirections with exec?** | Distinguish command-less `exec >file` from `exec program >file`. |
| **Could files be overwritten?** | `>` can truncate files; test in an isolated directory first. |
| **Need traps/cleanup after app exits?** | Old shell traps will not run after successful exec; move responsibility to app/supervisor. |
| **Are signals/process groups handled?** | Verify TERM/INT, shutdown, wait, timeouts, and child lifecycles. |
| **Running in a container?** | Do not confuse Docker exec form with shell exec; check PID 1 and zombie reaping. |
| **Target shell POSIX or Bash?** | Never use `exec -a`, `exec -c`, or `execfail` in portable POSIX scripts. |
| **How are exec failures reported?** | Validate upfront, handle 126/127, and let parent observe non-zero; do not rely on lines after exec. |
| **Is final status honest?** | Caller/CI must see the new app's status, unmasked by a wrapper's trailing log command. |
| **Comparing with PowerShell?** | `Start-Process` does not keep PID; pick the right launcher/service manager. |
| **Tested with dummy data?** | Run both labs in child shells and verify PID, argv, fds, status, and environment. |

### 23.1. Quick Decision Table

| Your Goal | Choice |
|---|---|
| Run command, wait, and process result in shell | Invoke command **without exec**, then check `$?`. |
| Wrapper prepares environment then hands entire process to app | `exec /path/to/app args` after validation. |
| Keep shell alive to clean up or write summary after app | Do not exec; use controlled child/wait/trap mechanics. |
| Redirect current shell's stdout/stderr only | Command-less `exec >file` / `exec 2>file` in an authorized context. |
| Launch a background process | `&`, service manager, or process-creation API; exec does not mean background. |
| Customize argv[0] in Bash | Consider `exec -a` (Bash-only), distinct from executable name. |
| Switch to another shell in same terminal process | `exec /bin/sh` or chosen shell, knowing the prior shell is replaced. |
| Manage multiple children and signals in a container | Use init/supervisor or an app supporting them, not just one exec line. |

## 24. Summary

`exec` is one of the most important operations for understanding the **Unix process lifecycle**: it loads a new program into the **current process**, creates no new PID, and never returns to old shell code upon success. A normal command typically spawns a child or runs a shell builtin depending on context; `fork` and `exec` solve two different problems even when paired together.

When designing a wrapper, verify **arguments, exported environment, PATH, file descriptors, redirections, and signal policies** before calling exec. Remember that command-less `exec >file` **does not replace the program**, but redirects the current shell's streams. In containers, `exec` removes the extra shell layer without replacing PID 1's responsibility for zombies and clean shutdown in the app or supervisor.

**Final takeaway:** Use `exec` only when you intend to **hand over the process completely** to the next program. If you still have work to do **after that program finishes**, keep a separate orchestrating process, run the program as a child, and handle status and cleanup intentionally. When unsure, test inside `sh -c` or a subshell instead of replacing your interactive shell.
