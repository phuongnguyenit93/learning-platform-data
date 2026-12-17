# Environment of Cron, Services, and Schedulers

A script runs fine when a user types it in a terminal, yet reports `command not found` when invoked by cron. A service opens a configuration file when started manually, yet fails to read it under systemd. A Windows task succeeds when triggered with Task Scheduler's **Run** button, yet fails overnight due to a missing network drive, wrong working directory, or different account. These symptoms are usually tied to the **non-interactive execution environment**, rather than simply invalid command syntax.

This lesson belongs to the **Automation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and Bash–PowerShell differences for safe, testable automation. The focus here is the **environment of cron, services, and schedulers**: who launches the process, which environment variables are passed in, which interpreter parses the command, which files the process can access, where output goes, and how to confirm the job genuinely succeeded.

> **Core message:** A scheduler is not your personal terminal. Every job is a process launch inside **a context defined by the scheduler/service manager**. Do not assume it inherits `PATH`, aliases, shell profiles, current directory, privileges, network mounts, or credentials from an open interactive session.

## 1. A Command Has at Least Two Context Layers

Distinguish between:

1. **The execution organizer (launcher):** cron daemon, systemd service manager, Windows Task Scheduler, CI runner, or another application.
2. **The executing process:** the shell, interpreter, or executable spawned by the launcher to do the actual work.

Between these two layers sits an **environment contract**: executable path, arguments, environment variables, working directory, user/token, file permissions, stdin/stdout/stderr, and termination conditions.

```text
Schedule / trigger / system state
               |
               v
Scheduler or service manager
    |-- identity and privileges
    |-- environment variables
    |-- working directory
    |-- executable + arguments
    |-- stdin/stdout/stderr, logs
    |-- runtime limits, restart policy
               |
               v
Process: shell / Python / PowerShell / binary
    |-- resolves tools via PATH or fixed paths
    |-- reads config, input files
    |-- runs task and produces output
    |-- returns exit status
               |
               v
Scheduler receives result via its own mechanism
```

### 1.1. Why Can "Running as the Same User" Still Differ?

Having the same UID/Windows account **does not** mean two processes share the same:

- Environment block at launch time.
- Current working directory.
- Login shell, profile, or interactive shell hooks.
- Supplementary groups, Windows access token/UAC elevation.
- Mount namespace, network drives, or container volumes.
- Standard streams and terminal/console.
- Timezone, locale, or code page.
- Service/runner security restrictions.

Running under the right account solves only **one factor** in the job's environment.

### 1.2. What Does Non-Interactive Mean?

A *non-interactive* process typically does not receive input from a user via a direct terminal. It may have no TTY/console, or stdin may already be redirected. The program might still **try to read stdin and wait**, yet nobody will type data the way it expects.

A job containing `read -p`, `sudo` prompting for a password, overwrite confirmation prompts, or GUI dialogs can hang or fail even though it works when run interactively by a user.

### 1.3. Terminal Emulator, Shell, and Scheduler Are Not the Same

| Component | Primary Responsibility | Examples |
| --- | --- | --- |
| Terminal emulator | Displays I/O and forwards interaction with shell/process | Windows Terminal, GNOME Terminal |
| Shell | Parses command syntax, expansion, redirection, pipelines | Bash, POSIX `sh`, PowerShell, CMD |
| Scheduler | Chooses timing/triggers to run jobs | cron, systemd timer, Task Scheduler |
| Service manager | Manages process lifecycle/services | systemd, Windows SCM, launchd |
| Runtime process | Executes business logic | Python, Java, Node, custom executables |

A systemd service **does not automatically run inside Bash**. A Windows scheduled task **does not automatically run in PowerShell**. Specify the interpreter explicitly whenever the script actually needs it.

## 2. Process Environment and Inheritance Mechanics

A process typically receives its environment when created. Later changes in a personal terminal **do not automatically update** already-running processes, including the cron daemon, Windows Services, or CI agents.

### 2.1. Unexported Shell Variables Differ From Child Environments

In Bash/POSIX shell:

```sh
DEMO_SCOPE=local-only

# An external process is not guaranteed to receive an unexported variable:
sh -c 'printf "child=%s\n" "${DEMO_SCOPE-<unset>}"'

export DEMO_SCOPE
sh -c 'printf "child=%s\n" "${DEMO_SCOPE-<unset>}"'
```

Note: if a variable was already exported beforehand, reassigning its value may retain the export attribute. For an example independent of the parent environment, use an assignment **immediately before the command**:

```sh
DEMO_SCOPE=explicit sh -c 'printf "child=%s\n" "$DEMO_SCOPE"'
```

### 2.2. Editing `.bashrc` Does Not Fix Cron's Environment

Someone adds:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

to `~/.bashrc`, opens a new terminal, and sees the tool is now on PATH. However, cron executes commands through a non-interactive shell according to the cron implementation's configuration, and **is not guaranteed to read `~/.bashrc` automatically**. Many service managers also do not automatically load personal shell profiles.

### 2.3. Distinguish Environment Variables From Configuration Data

- `PATH` determines where executables are searched when invoked by name, if command lookup occurs.
- `HOME` is commonly used by some programs to locate config/user files.
- `LANG`/`LC_*` can affect tool locale behavior.
- `TZ` can affect the process timezone in applications that support it.
- `APP_CONFIG` is an example of an application-defined variable; it has no standard OS meaning.
- A `.env` file **is not automatically loaded by a shell/scheduler** simply because the file exists.

An application may have precedence rules across CLI flags, environment, config files, and defaults according to **its own contract**.

## 3. A Minimum "Environment Contract" for a Job

Before scheduling, document explicitly:

| Attribute | Question to Answer | Evidence to Verify |
| --- | --- | --- |
| Runner identity | Which UID/GID or Windows account/token? | `id`, `whoami /all`, task/service config |
| Executable | Which exact interpreter/binary? | Absolute path, version |
| Arguments | Who parses quotes and special characters? | Shell grammar vs. direct argv |
| PATH | Which directories are searched for child tools? | Measure inside the job process |
| CWD | Which directory do relative paths resolve against? | `pwd`, `Get-Location` |
| HOME/profile | Where are config/credentials located? | Verify path without printing secrets |
| Locale/timezone | Are date/time and output formats stable? | Locale, TZ, system timezone |
| I/O | Where do stdout/stderr/stdin go? | Logs or structured status |
| Deadline | Are there timeouts, overlap rules, retries/restarts? | Scheduler policy |
| Privileges | Are read/write permissions, mounts, and network appropriate? | ACLs, security policy |
| Completion | Which exit code represents success? | Job result and business post-conditions |

**Prefer observing inside the actual job/process.** Do not use `echo $PATH` from a local terminal to conclude what a process running inside a service sees.

## 4. What Is Cron? Distinguishing Crontab and Scheduler

**cron** is a family of time-based command scheduling mechanisms on Unix-like systems. **crontab** can refer to the schedule configuration file, the utility used to view/edit that file, or the cron entry format. Implementation details differ among Vixie cron/Cronie, Debian cron, BusyBox cron, dcron, and others.

A **user** crontab line typically has the form:

```text
minute hour day-of-month month day-of-week command
```

Hypothetical example:

```cron
15 2 * * * /usr/bin/env
```

The line above **only illustrates syntax**. If actually added to a crontab, it could run daily at 02:15 per the scheduler's timezone/rules; `env` could expose secrets in output/mail, so **do not use** this entry in a real environment. Use read-only exercises to learn syntax first.

### 4.1. Cron Is Not a Shell

Cron decides **when** and **under which identity** to run a command; the shell used to parse the command is separate. Many cron implementations default to `/bin/sh` for the command portion in a user crontab, but you should not assume that across all schedulers or services.

### 4.2. User Crontab and System Crontab Differ

| Type | Typical Contents | Common Confusion |
| --- | --- | --- |
| User crontab | 5 time fields + command | No username field |
| Some `/etc/crontab` / `/etc/cron.d/*` files | 5 fields + username + command | Includes extra user field |
| `/etc/cron.daily` and similar | Scripts run via run-parts or distro mechanisms | Not identical across all systems/formats |
| Container using BusyBox cron | Syntax and paths may differ from full distros | Not all Cronie extensions apply |

**Do not copy a system crontab line verbatim into a user crontab**: the username field may be interpreted as part of the command.

### 4.3. Reading Crontab Without Editing the Schedule

On systems with the corresponding utility:

```sh
crontab -l
```

If the user has no crontab yet, the command may report no file or return a nonzero status. **Do not casually run `crontab -e`** during diagnostic lessons unless you actually intend to alter the account's schedule.

## 5. Variables Cron Typically Provides and What Not to Assume

Many cron implementations set a minimal environment for jobs, though details vary by OS, PAM, daemon configuration, and crontab type.

| Variable Name | Common Role | What to Verify |
| --- | --- | --- |
| `SHELL` | Shell used to process commands per cron implementation | Is it `/bin/sh` or explicitly specified? |
| `HOME` | Home directory of job account or override config | Does it exist, is it writable, does it hold right config? |
| `LOGNAME`/`USER` | Account identity per daemon mechanism | May not both be present; does not replace `id` |
| `PATH` | External command lookup | Can be very short, unlike interactive PATH |
| `MAILTO` | Email recipient for output in supporting implementations | Is there an MTA/policy for mail? |
| `LANG`/`LC_*` | Process locale if supplied | Do not assume shell profile sets it |
| `TZ`/`CRON_TZ` | Timezone per tool and extensions | Do not confuse scheduler timezone with process timezone |

Cron does not necessarily have `XDG_RUNTIME_DIR`, GUI display, SSH agent socket, desktop session bus, network-mounted home, or a developer's toolchain version manager.

### 5.1. Why Do `python`/`node` Work Manually Yet Report Not Found in Cron?

For example, a developer has `$HOME/.local/bin` or runtime shims on PATH thanks to `.bashrc`. Cron may use a minimal PATH containing only system directories.

Controlled solutions:

- Specify executables using **verified absolute paths**.
- Or declare the required PATH **inside the job's environment** per the scheduler's format.
- Do not prepend directories writable by untrusted users to PATH.
- Do not rely on a terminal's PATH or an incidental current directory.

### 5.2. Do Not Use `env` to Dump the Entire Environment Into Logs

A job may receive tokens/secrets from a runner or service manager. `env`, `printenv`, or `set` without arguments can print all of them. When diagnosing, log only authorized non-sensitive variables, such as a masked PATH or verified interpreter path.

## 6. Declaring Environment in Crontab: Right Syntax, Right Scope

Many cron implementations allow variable assignment lines of the form `NAME=value` in a crontab. They are not interpreted identically to a Bash script.

A **read-only** example—do not add to a real schedule:

```cron
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin
HOME=/home/demo

# Only if a real authorized script exists at that path:
# 30 1 * * * /usr/bin/env sh /home/demo/jobs/report.sh
```

Values, paths, and tools in this example depend on the host. `HOME=/home/demo` does not create the directory, grant permissions, or switch the job's UID to user `demo`.

### 6.1. Do Not Confuse Crontab Assignments With Bash Expansion

Writing:

```cron
PATH=$HOME/bin:$PATH
```

**is not guaranteed** to expand `$HOME` and `$PATH` like a Bash statement; many cron implementations use their own parser for environment assignments. Use **full paths** or specify PATH using syntax genuinely supported by the active cron implementation.

Similarly, a value with spaces/quotes in crontab may follow different quote-stripping rules than a shell, so do not arbitrarily copy:

```bash
export APP_FLAGS="a b c"
```

into a crontab and assume the same parser.

### 6.2. Variables Inside the Command Are Handled Differently by the Shell

When cron's command field is interpreted by a shell, syntax like `"$HOME"` or `;` belongs to that shell. However, **before the command reaches the shell**, cron may apply special processing to the command field itself.

This matters most for the `%` character.

### 6.3. `%` in Crontab Is Not the Same as `%` Typed in Bash

In common crontabs such as Vixie cron/Cronie, an **unescaped** `%` in the command portion can be turned into a newline by cron; everything after the first `%` may also be passed to the command's stdin rather than reaching the shell as arguments.

Example that should not be put directly in a crontab without understanding scheduler rules:

```cron
# Example LIKELY TO BREAK if uncommented:
# 0 2 * * * /bin/date +%Y-%m-%d
```

In crontabs using this rule, escape percent signs according to **crontab syntax**, or better yet: place the `date '+%Y-%m-%d'` logic inside a script and have cron invoke the script. The latter reduces nested parsers and is easier to test and read.

### 6.4. Why Should Crontab Usually Contain Only a Short Command?

A long command containing `$(...)`, pipes, heredocs, nested quotes, `%` signs, and redirection must pass through multiple parsers. Moving the logic into a version-controlled script provides:

- A shebang defining the interpreter.
- Exit-code control and centralized logging.
- Easy testing under the same identity and environment.
- Code review, linting/testing, and rollback.
- Less escaping complexity in the schedule file.

**Do not**, however, `source` scripts from an untrusted repo in a process holding secrets; the script executed by the scheduler is itself code running with the job's privileges.

## 7. Choosing the Right Interpreter: `SHELL`, Shebang, and `sh`/`bash`

Suppose cron invokes:

```cron
# 0 * * * * /opt/app/scripts/report.sh
```

If the script is executable and has a valid shebang, the OS can use the shebang to select the interpreter. If cron is configured to run the command via `/bin/sh -c`, the command-field interpreter and the script file's shebang interpreter are **two separate layers**.

### 7.1. Bash Shebang Differs From POSIX sh

```bash
#!/usr/bin/env bash
set -euo pipefail

printf 'Hello from Bash\n'
```

This script requires **Bash**, because `pipefail` and certain Bash options are not portable across all `/bin/sh`. If cron calls:

```cron
# 0 2 * * * /bin/sh /opt/app/scripts/report.sh
```

then `/bin/sh` is invoked directly, which can **ignore the shebang** and run the script under a POSIX shell. If Bash is required, specify the appropriate Bash executable or execute the script directly with the proper shebang and execute permission.

### 7.2. The Interpreter Path Must Actually Exist at Runtime

`#!/usr/bin/env bash` depends on `/usr/bin/env` and `bash` being found via the process PATH, which is not guaranteed in every minimal image. `#!/bin/bash` works only where that path exists. In minimal Linux containers, only `/bin/sh` may exist; on Windows, CMD does not use Unix shebangs in the same way.

### 7.3. Other Bash Features Can Vanish

Aliases, shell functions, history, interactive shell options, and developer shell hooks are not automatically loaded into cron jobs. `[[ ... ]]`, arrays, process substitution, and `source` require shell support; running a Bash script with `sh` can fail in non-obvious ways.

### 7.4. Do Not Use Interactive Startup as a Hidden Dependency

A well-designed automation script should declare its interpreter and required binaries/configs rather than requiring the developer's `~/.bashrc` startup file to be loaded. If toolchain setup is genuinely needed, use reviewed setup inside **the job process itself** or invoke executables by absolute path.

## 8. Working Directory: A More Common Failure Than You Think

The command:

```sh
python3 report.py
```

implicitly depends on both resolving the right `python3` and finding `report.py` in the **current working directory**. A scheduler might start in HOME, root directory, or another folder; that depends on the platform/launcher.

### 8.1. Relative Path Is a Contract, Not the "Script's Folder"

In Bash:

```sh
pwd
printf 'PWD=%s\n' "$PWD"
```

`pwd` inspects the active directory; `PWD` is a shell variable that in some cases reflects a logical path. A script at `/opt/app/jobs/report.sh` **does not automatically have a cwd** of `/opt/app/jobs`.

### 8.2. Set Working Directory Explicitly

In a reliable Bash script:

```bash
#!/usr/bin/env bash
set -euo pipefail

cd /opt/example-app
# Run real logic only when the directory exists and is authorized:
# /opt/example-app/.venv/bin/python -m app.report
```

This is an illustrative script and `cd` has a side effect on the **script process** cwd, without changing the parent terminal/scheduler directory. `set -e` can stop the script if `cd` fails, though production code needs explicit logging/errors rather than relying on `set -e` as a complete error handler.

### 8.3. Absolute Paths Often Reduce Dependencies

```sh
# Pattern for calling a script at a known path:
# /usr/bin/env sh /opt/example-app/jobs/run-report.sh
```

Explicit paths also require checking that the file and interpreter exist, have read/execute permissions, and cannot be replaced via symlinks. Absolute paths reduce ambiguity; **they do not automatically make the target trustworthy**.

### 8.4. Script Directory and Data Directory Can Differ

A script may reside in `/usr/local/libexec` yet need to read data from `/srv/data`. Do not reflexively `cd` into the script folder; define `WORKDIR`, `CONFIG_PATH`, and `OUTPUT_PATH` explicitly per application.

## 9. Permissions and Identity of Cron Jobs

User crontab jobs typically execute under the corresponding user account, though this also depends on daemon and configuration. Some system crontabs have a user field; that does not mean every cron command runs as root.

### 9.1. Verify Runtime Identity

In a debug script **without printing sensitive data**:

```sh
id
id -u
id -Gn
```

`whoami` is also helpful, but a username alone does not describe all supplementary groups, capabilities, or filesystem policies.

### 9.2. Reading Config and Writing Output Are Two Different Permissions

A job may be able to read `config.yml` yet fail to write to `/var/log`, or vice versa. On Unix, you must consider permissions on **every parent directory**, file mode/ACLs, owner/group, SELinux/AppArmor, read-only mounts, and storage quotas.

### 9.3. Umask Affects Files Created by the Job

```sh
umask
```

A cron job creating a file using the application's default mode may produce different permissions when its umask differs from the terminal's. When generating files containing sensitive information, enforce restricted permissions **at creation time** and verify ACLs/default ACLs/filesystem policies, rather than waiting to run `chmod` after secrets have already been written.

### 9.4. Running as Root Can Break Correctness

A file created by root inside a dev workspace can prevent a regular user from modifying/deleting it later. Avoid switching a cron job to root just to bypass `Permission denied`; instead, choose the right owner/group or provision a directory for the proper service identity.

## 10. Stdout, Stderr, and Stdin: "Seeing No Output" Does Not Mean the Job Didn't Run

In a terminal, stdout/stderr usually appear on screen. In cron, services, or tasks, they may go to mail, journal, files, pipes, or be discarded depending on configuration.

### 10.1. Cron and Mail Output

Some cron implementations send job output via the local mail system to a designated recipient, often tied to `MAILTO`. However, on minimal hosts without an MTA or inside containers, **do not assume mail is sent or read by operators**.

### 10.2. Separating stdout and stderr

```sh
# Illustration only: redirection can create/overwrite files.
# /opt/app/jobs/report.sh > /var/log/example/report.out 2> /var/log/example/report.err
```

`>` normally overwrites the stdout file, while `2>` redirects stderr. For critical logs, ensure the directory exists, write permissions are set, and rotation/retention policies are in place.

### 10.3. Redirection Order Matters

```sh
# Illustration only:
# command > output.log 2>&1
# command 2>&1 > output.log
```

In the first pattern, stderr goes to stdout's destination after stdout has already been pointed at the file. In the second, stderr may still point to the old stream. The two patterns are not equivalent.

### 10.4. Do Not Let Jobs Depend on Interactive Input

A script using:

```sh
read -r answer
```

may receive immediate EOF or wait, depending on the stdin supplied by the scheduler. For automation, use explicit parameters/config, check for missing input, and return an error status; do not rely on someone pressing Enter.

### 10.5. Do Not Hastily Redirect Everything to `/dev/null`

```sh
# Should not be used as a default without monitoring:
# /opt/app/jobs/report.sh > /dev/null 2>&1
```

This makes output vanish and easily hides errors. Even when stdout is unneeded in the success case, you still need a failure observation channel: stderr logs, journal, alerts, exit status, or structured telemetry.

## 11. Exit Status: The Scheduler Needs to Know Whether the Job Succeeded or Failed

A script can print `SUCCESS` and still return a nonzero error code; conversely, it can swallow an error and return 0. Automation should define an **exit contract**.

| Process Status | Common Meaning | Note |
| --- | --- | --- |
| Exit `0` | Completed successfully per command contract | Does not alone prove business goal was met |
| Nonzero exit | Error or special condition defined by the program | Not every nonzero indicates infrastructure failure |
| Signaled/terminated | Job may have been canceled, timed out, or crashed | Reported code depends on runtime/manager |
| Does not exit | Job waiting on input, lock, network, or infinite loop | Scheduler may still consider it running |

### 11.1. Use Observable Errors

Bash example:

```bash
#!/usr/bin/env bash

if ! cd /opt/example-app; then
  printf 'ERROR: cannot enter workdir\n' >&2
  exit 2
fi

# Below is illustrative; run only inside a real test project:
# /opt/example-app/.venv/bin/python -m app.report
# status=$?
# exit "$status"
```

In production, never put an unconditional `exit 0` at the end if an earlier business step could fail. Verify `stdout`, `stderr`, status, and **real post-conditions** (valid output file created, DB updated, API response, etc.) as required.

### 11.2. Pipelines Can Mask Early-Stage Status

In POSIX-like shells, a pipeline `producer | consumer` generally follows an exit status rule based on the last command, barring extensions like Bash `pipefail`. Do not pipe into a log or `tee` and assume every stage succeeded without checking.

### 11.3. `set -e` Does Not Replace Active Error Handling

Bash `set -e` has exceptions when commands appear inside `if`, `while`, `&&`, `||`, pipelines, or command substitutions. Do not treat it as a guarantee that all errors will be caught. For critical steps, handle status and report errors clearly in context.

### 11.4. Cron Does Not Automatically Guarantee Alerts on Job Failure

Cron is responsible for triggering the command. A job returning nonzero **does not automatically produce** an email, ticket, or incident alert. You need logging/monitoring or a wrapper with an error-reporting contract.

## 12. Execution Timing: Cron Is Not an Exact Clock Guarantee

Cron commonly schedules at minute granularity, yet actual triggering depends on a running daemon, whether the machine is powered on, CPU/load, timezone, clock changes, and resource availability.

### 12.1. Five Time Fields in a User Crontab

```text
*  *  *  *  *
|  |  |  |  |
|  |  |  |  +-- day of week
|  |  |  +----- month
|  |  +-------- day of month
|  +----------- hour
+-------------- minute
```

Read-only examples:

```cron
# Every day at 02:30 per scheduler timezone:
# 30 2 * * * /opt/app/jobs/daily.sh

# Every hour at minute 0:
# 0 * * * * /opt/app/jobs/hourly.sh
```

Cron expressions may support extensions (day names, ranges, steps, macros like `@daily`, `@reboot`) depending on the implementation. Do not assume Cronie syntax always applies to BusyBox, Quartz, or cloud provider schedulers.

### 12.2. Day-of-Month and Day-of-Week Have Special Rules

In Vixie/Cronie-style cron implementations, when **both day-of-month and day-of-week are restricted**, matching may follow an **OR** relationship rather than AND. Other schedulers may use different semantics.

If the business rule requires "the first day of the month that is also a Monday", check the target tool and write the business condition explicitly in the command/app rather than guessing from an unverified cron expression.

### 12.3. DST Can Cause Skipped or Duplicate Schedules

When local clocks **spring forward** for daylight saving time, a wall-clock time may not exist. When clocks **fall back**, an hour may occur twice. How a daemon handles missed or duplicated schedules varies by implementation and schedule type.

For jobs requiring exact once-per-business-day execution:

- Identify both the **scheduler's timezone** and the timezone used inside the application.
- Use an idempotency key tied to the **business date**, not just the run timestamp.
- Have a catch-up mechanism if the host was off or a run was missed.
- Test DST behavior on the applicable timezone; not all regions observe DST.
- Ensure a duplicated/skipped trigger cannot cause irreversible business impact.

### 12.4. Process `TZ` and Scheduler `CRON_TZ` Are Not Identical

`TZ` can adjust how an application formats/interprets time. `CRON_TZ` is an extension supported by some cron implementations to define the schedule's timezone. Do not assume changing `TZ` in a crontab always changes **when the job fires**. Conversely, cron daemon logs may still be written in the daemon's timezone.

### 12.5. If the Machine Was Off at Trigger Time, Will It Automatically Catch Up?

Traditional cron generally does not backfill all missed runs when a host is powered off; whereas some schedulers like systemd timers offer a **Persistent** option for certain cases. Do not treat cron as a durable queue with exactly-once delivery.

## 13. Overlapping Jobs and Idempotency

Suppose a schedule runs every 5 minutes, yet one run takes 8 minutes. Two instances can run simultaneously, writing to the same file, acquiring locks, or modifying data.

```text
00:00  job A starts ----------------- ends 00:08
00:05       job B starts ---------------- ends 00:13
                 ^ time overlap
```

### 13.1. Why Not Solve It Simply by "Spacing Out the Schedule"?

Latency and network dependencies can spike unexpectedly. Every schedule still needs a **concurrency** policy: allow parallel runs, queue, skip the new run, or stop the old run according to business requirements.

### 13.2. Locks Must Be Atomic

For example, `flock` on Linux:

```sh
# Illustration; do not run unless the job and lock path are designed:
# /usr/bin/flock -n /run/lock/example-report.lock /opt/app/jobs/report.sh
```

`flock` is not a mandatory POSIX utility; options/lock behavior depend on the implementation. The lock path must reside in a directory with proper owner/permissions, and you must understand which process holds the descriptor/lock, when it releases, and how it behaves on network filesystems.

An unreliable approach is creating `/tmp/job.lock` with `touch` and checking whether the file exists; that suffers from races, stale locks, or hijacking by another user.

### 13.3. Locks Do Not Replace Idempotency

A lock prevents two processes from running concurrently within a defined scope. Yet if a job performs half an operation and crashes, a scheduler retry can run it again. The application needs the ability to recognize "already processed" via an idempotency key, transaction, or proper checkpoint.

### 13.4. Do Not Expect Exactly-Once Promises From Cron/Systemd Timers

A scheduler can trigger **at least once, at most once, or best effort** depending on its design and conditions. For operations with irreversible effects, enforce controls at the **business layer** and monitor, rather than assuming "one line in crontab" guarantees exactly one execution.

## 14. What Is a systemd Service and How Does It Differ From Cron?

On many Linux systems, **systemd** manages units such as services, timers, sockets, and mounts. A service unit describes the process; a timer unit describes **when to activate a unit**. This is a different mechanism from cron, not an alias for `crontab`.

### 14.1. systemd Does Not Run Commands Inside a Shell by Default

A service line:

```ini
ExecStart=/usr/bin/python3 -m myapp.worker
```

is parsed by systemd using **unit-file syntax**, not automatically passed through `/bin/sh -c`. Operators like `|`, `>`, `&&`, `$(...)` expansions, or shell variable assignments do not work as they do when typed in Bash.

If you need a pipeline, use a wrapper script with a proper shebang or invoke a shell explicitly per systemd's contract with careful quoting. For a simple executable with straightforward arguments, **avoiding an unnecessary shell** reduces parser and injection risks.

### 14.2. Service Units Have Managed Lifecycles and States

Typical properties:

- `ExecStart=`: startup command.
- `Type=`: how systemd determines service startup/process lifetime.
- `User=`/`Group=`: runtime identity for system services.
- `WorkingDirectory=`: cwd.
- `Environment=`/`EnvironmentFile=`: environment variables.
- `StandardOutput=`/`StandardError=`: output routing.
- `Restart=` and related policies: when to restart the service.
- `TimeoutStartSec=` and timeout options: time limits per service type/operation.

Property names/semantics can vary across systemd versions. This is a conceptual illustration, not a request to edit production units yourself.

### 14.3. `Type=oneshot` for Tasks That Exit

A one-off job like reporting/backup may suit `Type=oneshot`, unlike a long-running daemon service. When triggered repeatedly by a timer, the unit must return to an appropriate state to be triggered again.

If `RemainAfterExit=yes` is configured on a oneshot, the service may still be considered **active** after the command exits, affecting subsequent triggers. Never copy a long-running service template for periodic execution without understanding its lifecycle.

### 14.4. A systemd Timer Is Not Equivalent to a Single Cron Line

A timer typically activates a configured service unit. For instance, `example-report.timer` may activate the matching `example-report.service`. The timer only decides the trigger; **the service decides the executable, identity, environment, cwd, and I/O**.

## 15. Sample systemd Oneshot Service With Explicit Environment

**Read-only example for understanding structure**—do not create units or run `systemctl enable` while studying:

```ini
# /etc/systemd/system/example-report.service (illustration)
[Unit]
Description=Generate an example report

[Service]
Type=oneshot
User=reporter
Group=reporter
WorkingDirectory=/opt/example-app
Environment="APP_ENV=production"
Environment="PATH=/opt/example-app/.venv/bin:/usr/local/bin:/usr/bin"
UMask=0077
ExecStart=/opt/example-app/.venv/bin/python -m app.report
StandardOutput=journal
StandardError=journal
```

### 15.1. What Is Explicitly Chosen Here?

- `User`/`Group` sets identity to a user/group that must already exist.
- `WorkingDirectory` specifies where relative paths resolve.
- `Environment` supplies variables in unit syntax.
- `ExecStart` uses an **absolute interpreter path** so `source activate` is unnecessary.
- `UMask` affects newly created file modes per Unix logic and other policies.
- `StandardOutput=journal` and `StandardError=journal` send output to the journal via systemd's mechanism.

### 15.2. What the Sample Unit Does Not Guarantee

- That the `reporter` account has been created.
- That the directory and Python environment exist with proper ownership.
- That module `app.report` exists and succeeds.
- That the service has permissions to read config, write output, and access the network.
- That the journal is configured with sufficient log retention or alerts.
- That sensitive information is absent from output.
- That a timer triggers it periodically.
- That the job has anti-overlap/retry logic and idempotency.

**Do not run the sample unit on a real host without satisfying all of those conditions.**

### 15.3. `EnvironmentFile=` Is Not a Bash Script

Some services use:

```ini
EnvironmentFile=/etc/example-app/worker.env
```

Systemd parses the file using its own environment-file syntax; it **does not `source`/`eval` the file with a shell**. Quoting/escaping rules differ from a shell. Do not copy a `.bashrc` or a framework `.env` file into `EnvironmentFile` expecting every `$VAR` expression and command substitution to be evaluated like Bash.

### 15.4. Do Not Put Secrets Directly in `Environment=` When Better Options Exist

Environment can be exposed through process/unit inspection tools and logs depending on permissions/platform. For secrets, consider systemd credentials, a secret manager, or a protected file/handle mechanism suited to the target system. Do not treat an `EnvironmentFile` with mode `0600` as a complete solution for every threat model.

### 15.5. `User=` and `Group=` Do Not Replace ACLs/Permissions

A service running as `reporter` still cannot open `/opt/example-app/config/secrets.json` if parent directories lack traverse/search bits or ACLs deny access. Do not run as root just to avoid designing permissions.

## 16. systemd Timer: Activating a Service on Schedule

Corresponding timer example, **illustration only**:

```ini
# /etc/systemd/system/example-report.timer (illustration)
[Unit]
Description=Schedule the example report

[Timer]
OnCalendar=*-*-* 02:30:00
Persistent=true
Unit=example-report.service

[Install]
WantedBy=timers.target
```

This timer describes a calendar schedule, and operates only when the unit is installed/started through the corresponding systemd mechanism. `Persistent=true` can cause a calendar-triggered timer to catch up after inactive periods per systemd logic, **without promising to replay every missed run or guarantee exactly once**.

### 16.1. Difference Between `OnCalendar` and Monotonic Timers

| Trigger Type | Nature | Example |
| --- | --- | --- |
| `OnCalendar=` | Based on real-time calendar/date-time | Daily at 02:30 |
| `OnBootSec=` | Relative to boot time | An interval after boot |
| `OnUnitActiveSec=` | Relative to last time the unit became active per timer logic | Periodic re-triggering |
| `OnUnitInactiveSec=` | Relative to when the unit became inactive | Wait after job ends |
| `Persistent=` | Catches up certain missed runs for calendar timers | State/implementation dependent |

Do not equate these trigger types with cron schedules or assume they share identical firing times, wake-up behavior, and missed-run semantics.

### 16.2. `AccuracySec` and `RandomizedDelaySec`

Systemd timers have accuracy/delay mechanisms to smooth load and prevent thousands of machines from running tasks at the exact same instant. Thus, even with `OnCalendar` at a specific second, actual activation may undergo **coalescing or delay** depending on timer settings and system state.

For deadline-sensitive business logic, account for scheduling latency, time synchronization, load, retries, and business-state validation.

### 16.3. What If a Timer Triggers While the Service Is Still Running?

A timer normally does not spawn **an independent duplicate instance** of the same service unit while that unit is still active. Specific behavior depends on unit state/type. It does not replace a distributed lock when **multiple hosts**, different timers, or multiple instance/template units write to a shared data source.

### 16.4. `Persistent` Must Be Understood Accurately

`Persistent=true` records calendar timer state per systemd's mechanism and can fire immediately when the timer becomes active again if a matching trigger was missed. It does not guarantee replaying the entire history of missed timestamps sequentially, does not replace a queue, and does not guarantee committed actions if the service fails.

### 16.5. Observing Timers Read-Only

On a host with systemd and appropriate permissions:

```sh
systemctl list-timers --all
```

This command reads the list of timers and schedules per systemd's capabilities. You do not need to create a new timer to learn how to inspect them. The command may be absent or inactive in containers/WSL/images not running systemd as the manager.

## 17. Reading systemd Status and Journal

Common **read-only** commands:

```sh
systemctl status example-report.service
systemctl status example-report.timer
systemctl list-timers --all
journalctl -u example-report.service --no-pager
```

`example-report.*` is an illustrative name; on a real host, inspect authorized units. `journalctl` may require log-viewing privileges, and journal retention varies across hosts.

### 17.1. Service Status Does Not Equal Business Success

A oneshot service that exited with code 0 may still have generated invalid file content or skipped a necessary transaction. Conversely, a service whose `ExecStart` returned nonzero yet had a wrapper swallowing the error may report success. Combine:

- Unit exit status and result.
- Structured output/stderr.
- Actual execution timestamp.
- Business post-conditions.
- Metrics/alerts for missed triggers.

### 17.2. `systemctl status` Does Not Replace Retained Logs

The command may only show a portion of recent logs; the journal can be volatile, rotated, or size-capped. For jobs requiring auditability, design logging/retention per policy rather than assuming one `systemctl status` run can retrieve every past execution.

### 17.3. `systemctl show` Reads Properties

```sh
# Example reading properties of an existing unit:
systemctl show example-report.service -p User -p Group -p WorkingDirectory -p ExecStart
```

Syntax and output are systemd-specific. Do not assume every displayed property represents the **effective runtime result** when namespaces, credentials, or additional policies apply.

### 17.4. User Services Differ From System Services

`systemctl --user` interacts with the **user service manager**, distinct from the system instance. A user service inherits the **user manager's** environment, not automatically every new change made in a terminal tab. Login sessions, lingering, and user manager lifetime can determine whether a service continues running after logout.

Do not switch between `systemctl` and `systemctl --user` assuming properties like `User=`/`Group=` or system privileges behave identically.

## 18. systemd: Where Does the Process Environment Come From?

A service's environment is influenced by the **manager environment**, unit configuration, and service manager mechanisms per systemd rules. Typical sources include:

- `Environment=` in the unit and drop-ins.
- `EnvironmentFile=` in the unit.
- Environment supplied by manager/service settings.
- `PassEnvironment=`, `UnsetEnvironment=`, and related options.
- Account settings such as `User=`, PAM, or deployment launch environment.
- Executable/arguments paths, while **not automatically loading shell profiles**.

### 18.1. `Environment=` Is Not Bash `export`

```ini
[Service]
Environment="APP_MODE=scheduled"
Environment="LANG=C.UTF-8"
```

Each line follows unit-file parsing syntax without Bash command substitution. `C.UTF-8` must be supported by the OS/runtime if the application needs that locale; do not set it blindly across all images.

### 18.2. `EnvironmentFile` Has Its Own File Permissions and Read Timing

```ini
[Service]
EnvironmentFile=/etc/example-app/job.env
```

The file path must exist and be readable in the manager context per systemd's mechanism. Do not treat it like a framework `.env` file, and do not source it in Bash to "imitate" systemd. File/parent directory permissions and trust boundaries matter because its values are passed into the service process.

### 18.3. Why Does Editing `~/.bashrc` Not Fix a Service?

System services are generally not spawned from a user's interactive Bash shell. User services may also be launched from a user manager that started before a terminal altered PATH. When the launcher's environment changes, existing processes/services do not pick up updates automatically.

Make changes in the **proper configuration source**, follow authorized reload/restart procedures if needed, and verify the environment inside the actual process. Do not restart production services just to test hypotheses.

### 18.4. `ExecStart` With Arguments Differs From a Bash Command

```ini
[Service]
ExecStart=/usr/bin/printf hello
```

Here systemd parses the executable and arguments per unit rules, **not** as a `sh -c '...'` string. A line like:

```ini
# WRONG if expecting shell redirection (illustration):
# ExecStart=/usr/bin/printf hello > /tmp/example.out
```

does not cause `>` to redirect automatically as in Bash. Use `StandardOutput=` when appropriate, or a reviewed wrapper script when shell grammar is genuinely required.

### 18.5. Do Not "Activate a Venv" in systemd When Using an Absolute Python Path

```ini
ExecStart=/opt/example-app/.venv/bin/python -m app.report
```

The interpreter path already selects the Python venv environment. Running `source /opt/example-app/.venv/bin/activate` beforehand is unnecessary for Python to locate its site-packages. However, subprocesses invoked by Python using **bare command names** may still require an explicitly declared PATH.

## 19. systemd and Filesystem/Network Access Permissions

A systemd service can run under restrictions imposed by sandboxing options and mount namespaces. User permissions are not the only factor.

Common directives designed according to need:

| Directive/Group | General Meaning | Notes |
| --- | --- | --- |
| `User=`/`Group=` | Service process identity | Account and group must match requirements |
| `UMask=` | Restricts permission bits on new files | ACLs/mount policies still apply |
| `WorkingDirectory=` | Process CWD | Does not create the directory |
| `RuntimeDirectory=` | Manager-managed runtime directory | Has systemd-managed lifecycle/ownership |
| `StateDirectory=` | Policy-managed persistent state directory | Distinct from temp directories |
| `CacheDirectory=` | Service cache path | Not a secret store |
| `LogsDirectory=` | Policy-managed log directory | Requires defined permissions and retention |
| `ProtectSystem=` | Restricts writes to parts of the filesystem | Can cause write errors if writable paths aren't granted |
| `ReadWritePaths=` | Selects writable paths in certain sandbox modes | Does not override hard read-only mounts/ACLs |
| `PrivateTmp=` | Provides a private temp scope for the service | Do not assume the host's `/tmp` |
| `NoNewPrivileges=` | Restricts privilege escalation per policy | Does not replace application authorization logic |

### 19.1. "The Path Exists, Yet the Service Cannot See It"

If a service enables `PrivateTmp=` or uses a different mount namespace, `/tmp/report.dat` seen from a host terminal can **differ** from `/tmp/report.dat` inside the service. Similarly, container path mappings and permissions can differ from the development environment.

### 19.2. Grant Writable Directories in the Right Place

A service needing to write output can use a directory managed via `StateDirectory`/`RuntimeDirectory` or an appropriate writable path, rather than opening the entire root filesystem for writes. Distinguish data that must survive reboots from temporary data that gets cleaned up.

### 19.3. A Service's Network May Differ From a Terminal's

A service may start before the network is ready, face firewall/proxy/namespace restrictions, or depend on unfinished DNS/mounts. `After=network.target` does not automatically guarantee all external endpoints are reachable; dependency ordering differs from a readiness check. Jobs should have bounded timeouts/retries and observe real errors.

### 19.4. Configuring Sandboxing Requires Verification

Do not disable `ProtectSystem` or add the entire filesystem to `ReadWritePaths` just to "make the service run". Identify which operation is blocked, which permission is truly required, and verify against the system's security policy.

## 20. Diagnosing Services by Layer, Not Just by a Log Line

Example: systemd reports a service failed while running a Python script. Check:

1. Was the timer/service **actually triggered**?
2. Does `ExecStart` point to a real executable? Does the file exist?
3. Is `WorkingDirectory` valid and accessible?
4. Are `User`/`Group` running under the right account?
5. Are `PATH`/`Environment`/`EnvironmentFile` valid?
6. Does the Python environment contain the needed modules/packages?
7. Are input/config/secret paths readable by the service?
8. Are output/temp/cache directories writable per policy?
9. Are network/mount readiness and timeouts satisfied?
10. What do the exit code, journal, and business post-conditions say?

### 20.1. Measure Inside the Failing Process Instead of in a Terminal

If a service runs under UID `reporter` while another Bash login shell is open under UID `developer`, running `which python` in the developer terminal is **evidence from a different environment**. Use controlled unit configuration and logging or an authorized diagnostic command inside the actual service context.

### 20.2. Separate Startup Errors From Business Logic Errors

- Wrong `ExecStart` path: the manager may fail to launch the process.
- Inaccessible CWD: the process may fail before starting.
- Interpreter runs but cannot import a module: dependency error.
- App calls network and times out: runtime/dependency error.
- App exits 0 but output is wrong: business/validation error.

Each layer requires a different fix; do not apply a PATH tweak for every error.

### 20.3. `daemon-reload` and Restart Have Different Scopes

In systemd, updating a unit file and updating a running process are two separate actions; reloading unit definitions differs from restarting a service. Both can affect production. In this lesson, only read configurations and statuses; **do not execute** commands that alter schedules, enable units, or restart services.

## 21. Windows Task Scheduler: Triggers, Actions, and Process Environment

**Task Scheduler** on Windows can trigger tasks by time, boot, logon, events, or other conditions. A task can have multiple **triggers**, **actions**, **conditions**, **settings**, and **security options**. The action determines which executable is launched; a task is not inherently PowerShell or CMD.

### 21.1. Illustrative Action Configuration

```text
Program/script:
  C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe

Add arguments:
  -NoProfile -NonInteractive -File "C:\Ops\Jobs\daily-report.ps1"

Start in:
  C:\Ops\Jobs
```

This is a **configuration example**; the script path may not exist yet. `powershell.exe` is Windows PowerShell, whereas `pwsh.exe` is PowerShell 7+ when installed. They do not necessarily share identical modules, encoding, versions, or default behaviors.

### 21.2. Three Action Fields Serve Distinct Roles

| Field | Meaning | Common Mistake |
| --- | --- | --- |
| Program/script | Executable to run | Typing the entire command string into one box |
| Add arguments | Arguments passed to the executable | Misquoting paths containing spaces |
| Start in | Process working directory | Leaving blank, causing relative file lookup errors |
| Security options | Account and token | Confusing with the interactive desktop user |
| Conditions/Settings | Conditions, timeout, retry, concurrency | Assuming trigger time guarantees execution |

"Start in" takes a directory only, not the script's file path. In some Task Scheduler UIs/mechanisms, wrapping the Start in value in quotes can cause the path not to be handled as expected; test in the real task configuration.

### 21.3. Why Use `-NoProfile` and `-NonInteractive`?

`-NoProfile` avoids depending on personal PowerShell profiles. `-NonInteractive` indicates that the command must not request interactive user input in the normal manner; it **does not** turn a script with `Read-Host`/GUI prompts into one that completes automatically.

Verify options for `powershell.exe` and `pwsh.exe` on the actual target version. Do not bypass organizational PowerShell Execution Policy just to make a script run.

### 21.4. A PowerShell Script Can Locate Its Own Directory

Inside a PowerShell script file:

```powershell
$configPath = Join-Path $PSScriptRoot 'config.json'
```

`$PSScriptRoot` typically holds the directory of the running script file. It differs from `Get-Location`, which is the current working directory. If invoked interactively or via `-Command` rather than a file, the value/context may differ.

### 21.5. Do Not Treat an Action as an Interactive Shell

A Task Scheduler action launches an executable with arguments; redirection, pipes, and command chaining exist **only if a specific shell parses them**. In PowerShell, `&` is the call operator; in CMD, `&` chains commands. Pick the right interpreter and quote for the real parser.

## 22. Accounts, Permissions, and Network Drives in Scheduled Tasks

A task can run under a local/domain/service account and logon mode different from a terminal. **The same username** does not guarantee the same access token, UAC privileges, network credentials, or mapped drives.

### 22.1. Measure Identity From Within the Job Itself

In Windows PowerShell:

```powershell
whoami
whoami /groups
Get-Location
[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
```

These are **read-only inspection commands** for the current process. Running them in a personal terminal tells you nothing about a job actually launched by Task Scheduler.

### 22.2. Mapped Drives Like `Z:` May Not Exist

Mapped drives usually depend on a logon session and account. A non-interactive job may not see `Z:\Reports` even if the user sees it in Explorer.

For network shares, UNC paths like:

```text
\\fileserver\team-share\reports
```

are often cleaner to define when the application supports them. Still, UNC requires network connectivity, share permissions, NTFS ACLs, and **the task account's** credentials; never store plaintext passwords on the command line.

### 22.3. UAC Elevation Does Not Fix Every Error

**Run with highest privileges** can change the task's token if allowed by account/policy. It does not install Python dependencies, auto-mount network drives, or fix the working directory, and it increases risk if the script is untrusted. Enable it only when the task requires those privileges and is approved.

### 22.4. User Environment Changed, Yet the Task Still Uses an Old PATH

The Task Scheduler service, an IDE, or a long-lived process launcher may have started before User PATH changed. A new task launched through that mechanism can receive a different effective environment than a newly opened terminal. Measure inside the job and configure the launcher/task properly instead of endlessly editing Machine PATH.

### 22.5. "Run whether user is logged on or not" Provides No Desktop

This mode can use a non-interactive logon session. The job must not require browser clicks, message boxes, an RDP desktop, or terminal input. If a script attempts to prompt, replace it with CLI parameters/config and error handling.

## 23. PowerShell, CMD, and Exit Codes in Task Scheduler

### 23.1. Inspect Tasks With Read-Only Tools

On Windows PowerShell with the ScheduledTasks module and proper permissions:

```powershell
Get-ScheduledTask -TaskName 'ExampleReport'
Get-ScheduledTaskInfo -TaskName 'ExampleReport'
```

In CMD/PowerShell:

```bat
schtasks /query /fo LIST /v
```

These commands can error if the task does not exist or the user lacks read permissions. Verbose output can include sensitive paths, command arguments, and account names: **do not paste full logs into public places**.

### 23.2. Last Run Result `0x0` Does Not Guarantee Business Success

An action can return success while ignoring a child process failure. Correlate **Last Run Time**, trigger schedule, action status, application logs, output files, and real post-conditions.

### 23.3. CMD Uses `/C` for One-Shot Tasks

```bat
rem Illustrative syntax, no real script:
rem cmd.exe /D /C "call C:\Ops\Jobs\report.cmd"
```

`/C` executes the command and terminates the child CMD process. `/D` disables Command Processor AutoRun for the child, reducing startup side effects; `/K` keeps CMD alive and can prevent a task from ending. Inside a batch file calling another batch file, `CALL` allows subsequent lines in the parent batch to execute.

### 23.4. PowerShell Must Propagate Exit Codes Promptly

```powershell
# Sample script for a verified native executable:
& 'C:\Ops\Tools\report.exe' '--daily'
$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Error "Report command failed with code $code"
    exit $code
}
exit 0
```

`$LASTEXITCODE` holds the status of the latest native executable per PowerShell semantics. It is not equivalent to Boolean `$?` and does not replace handling PowerShell cmdlets' terminating/non-terminating errors. Scripts must handle each error category appropriately and avoid an unconditional `exit 0` that hides failures.

### 23.5. Do Not Launch a Child Job and Exit Immediately If Waiting Is Required

A script that invokes `Start-Process` or a background job and returns right away can make Task Scheduler think the action finished before the real work completed. Choose a process-creation approach with **wait, timeout, and status propagation** supported by the runner.

## 24. Task Scheduler: Missed Runs, Conditions, and Overlap

Beyond time triggers, a task can be affected by options such as:

- Run only if the computer is idle.
- Run only on AC power or specific network per policy.
- Wake the computer if hardware/policy supports it.
- Run after a missed schedule under eligible conditions.
- Stop if the task runs longer than a limit.
- Retry on failure per configuration.
- If already running: do not start a new instance, queue, run in parallel, or stop the existing instance as selected.

### 24.1. Reaching Trigger Time Does Not Prove the Process Launched

Machine sleep/offline, battery/network conditions, disabled task status, account logon restrictions, or permissions can prevent an action from starting. Distinguish **schedule time arrived**, **scheduler decided to run**, and **process actually ran**.

### 24.2. "Run task as soon as possible after a scheduled start is missed" Is Not an Exactly-Once Queue

Do not assume the scheduler stores and replays **every missed run** in order. For daily data requirements, the application needs checkpoints by business date and idempotency.

### 24.3. Concurrency Policy Applies Only Within That Task

If the same report is also triggered by CI or another host, the "do not start a new instance" setting on one task registration does not prevent system-wide overlap. You need data-scoped locking/deduplication.

### 24.4. Termination Does Not Always Run Cleanup

If Task Scheduler kills a process due to timeout or power loss, `finally`/trap or cleanup handlers may not execute. Design temp artifacts, partial outputs, and stale locks with recovery mechanisms.

## 25. Windows Service Is Not a Scheduled Task

The **Service Control Manager** manages Windows Services with lifecycle, accounts, restart/recovery, and the service control protocol. **Task Scheduler** primarily triggers jobs based on triggers/actions.

| Criterion | Windows Service | Task Scheduler |
| --- | --- | --- |
| Purpose | Long-running background process | Scheduled/triggered job |
| Identity | Service account/Service SID and token | Task principal/logon mode |
| Lifecycle | Start/stop/control/recovery | Run/finish/retry/timeout per task |
| Interaction | Typically non-interactive | Should not rely on GUI, per task mode |
| Logging | Event Log/app telemetry/files | Task History and action logs |

### 25.1. A PowerShell Script Is Not Automatically a Valid Service Binary

Registering raw `powershell.exe -File script.ps1` as a Windows Service **does not guarantee** the process speaks the Service Control Manager protocol. A proper service needs an SCM-integrated executable or an appropriate service host/wrapper; for one-shot jobs, Task Scheduler is usually much clearer.

### 25.2. Service Accounts Differ From Desktop Users

LocalSystem, NetworkService, virtual accounts, domain service accounts, or gMSAs have different tokens, profiles, and network permissions. `whoami` in a desktop terminal is not evidence for a service.

### 25.3. Recovery Policy Does Not Replace Transactions/Idempotency

A service that auto-restarts after a failure can repeat partially completed steps. For critical operations, the application must define checkpoints/retries and duplicate prevention rather than merely enabling restart.

### 25.4. Do Not Embed Secrets in Arguments

Command lines, task metadata, unit files, and logs can expose data depending on permissions/platform. Use proper secret delivery/credential stores rather than putting plaintext passwords in scripts or arguments just to avoid interactive prompts.

## 26. macOS: `launchd` Is the Core Mechanism, Not "Cron on Mac"

On macOS, **launchd** manages many background jobs, agents, and daemons. Cron may exist on some systems, yet jobs integrated with macOS startup/sessions normally use launchd. Do not treat Linux crontab files as the standard auto-run configuration for every macOS setup.

### 26.1. LaunchAgents and LaunchDaemons

| Type | General Context | When to Consider |
| --- | --- | --- |
| LaunchAgent | User/session domain | Tasks tied to user context |
| LaunchDaemon | System domain, not for user interactive GUI | Background services/system jobs |
| User LaunchAgent folder | Typically `~/Library/LaunchAgents` | User-managed agents |
| System-level folders | Typically `/Library/LaunchAgents`, `/Library/LaunchDaemons` | Requires admin rights and governance |

Effective environment values also depend on bootstrap domain, identity, system policy, and platform version—not merely where the plist file lives.

### 26.2. Structural Example of a launchd Property List

**Read-only** example for understanding:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>org.example.report</string>

  <key>ProgramArguments</key>
  <array>
    <string>/opt/example-app/.venv/bin/python</string>
    <string>-m</string>
    <string>app.report</string>
  </array>

  <key>WorkingDirectory</key>
  <string>/opt/example-app</string>

  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>2</integer>
    <key>Minute</key><integer>30</integer>
  </dict>

  <key>StandardOutPath</key>
  <string>/var/tmp/example-report.out</string>
  <key>StandardErrorPath</key>
  <string>/var/tmp/example-report.err</string>
</dict>
</plist>
```

Paths and labels are illustrative only. Log files can record real data and their directory must be writable by **the job's identity**; do not use example paths in production.

### 26.3. `ProgramArguments` Differs From a Shell Command String

The `ProgramArguments` array specifies the executable and its arguments; launchd **does not implicitly wrap it in `/bin/sh -c`** to expand pipes, globs, redirection, or Bash variables. If shell grammar is genuinely required, use a trusted wrapper script with the appropriate interpreter and controlled arguments.

### 26.4. Do Not Assume `PATH` and Profile From Terminal.app

A LaunchAgent does not automatically read `~/.zshrc` or `~/.bash_profile` like an interactive shell. Likewise, changing Terminal.app's environment does not cause an already-running launchd manager to inherit new variables. Specify required executables, working directory, and environment in the job's configuration mechanism.

### 26.5. Timing While Asleep Has Special Characteristics

`StartCalendarInterval`, `StartInterval`, `RunAtLoad`, and `KeepAlive` control different trigger/lifecycle behaviors, yet behavior when a Mac sleeps, wakes, or misses a schedule must be checked against the macOS version and power policy. Do not treat them as identical in semantics to cron `@reboot` or systemd `Persistent=true`.

### 26.6. Inspecting launchd Without Registering a Job

In an appropriate context:

```sh
launchctl list
```

This can list jobs in the current domain depending on permissions. Commands like `launchctl bootstrap`/`bootout`/`kickstart` alter service state; **do not run them** just to explore an environment lesson.

## 27. Comparison Table: cron, systemd Timer, Task Scheduler, and launchd

| Feature | cron | systemd timer + service | Windows Task Scheduler | macOS launchd |
| --- | --- | --- | --- | --- |
| Common target OS | Unix/Linux | Linux with systemd | Windows | macOS |
| Schedule definition | Crontab | Timer unit | Trigger definitions | plist keys |
| Command process | Usually via shell per cron | `ExecStart` per unit parser | Action executable/arguments | `ProgramArguments` |
| CWD | Depends on cron/shell/job | `WorkingDirectory=` | Start in | `WorkingDirectory` |
| Identity | User/system crontab | `User=`/user manager | Task principal/token | Agent/daemon domain/account |
| Variables | Crontab env and daemon | Unit/manager environment | Task/process context | plist/manager context |
| Stdout/stderr | Mail/file per config | Journal/StandardOutput | Action/process logs | StandardOutPath/ErrorPath |
| Missed-run policy | Implementation-dependent, often limited | `Persistent` for calendar timers | Task settings | Platform launchd semantics |
| Concurrency | Can overlap | Unit state affects overlap | Multiple instances policy | Job/lifecycle per launchd |
| Monitoring | Cron logs + app telemetry | systemctl/journalctl | Task history + Event Logs | launchctl/logs/app telemetry |

This table is a **conceptual comparison** and does not guarantee 1:1 equivalence across tools. For instance, a systemd service "restart" is not the same as a scheduled task "retry", and "missed-run" behavior varies significantly.

### 27.1. Do Not Convert Configurations Between Systems via Find/Replace

A line like:

```cron
30 2 * * * ...
```

must not be mechanically translated into a plist/Task Scheduler trigger expecting UTC/DST, missed starts, overlap, and error handling to remain identical. Define the job's timezone, deadline, idempotency, and runtime account explicitly on **each platform**.

### 27.2. When Should You Choose an Application-Level Scheduler?

If a business workflow requires durable queues, transactions, retries with exponential backoff, dependency DAGs, distributed concurrency, or per-business-event tracking, a simple OS scheduler may not suffice. You can use a managed orchestrator/job queue, yet you still must understand **the worker process environment** covered in this lesson.

## 28. Reproducing a Job Environment Without Creating a Real New Schedule

To diagnose, you do not have to install a real cron entry or enable a real service immediately. You can separate a **manually callable script** from a thin scheduler layer.

### 28.1. Read-Only Diagnostic Bash Script Template

```bash
#!/usr/bin/env bash
set -u

printf 'diagnostic-start\n'
printf 'uid=%s\n' "$(id -u)"
printf 'cwd=%s\n' "$PWD"
printf 'shell-path=%s\n' "${SHELL-<unset>}"
printf 'home-set=%s\n' "$([ -n "${HOME-}" ] && printf yes || printf no)"
printf 'python-command=%s\n' "$(command -v python3 || printf '<not-found>')"
printf 'utc-time=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
```

This snippet reads identity, cwd, a few environment indicators, and command lookup; it **does not print the entire environment**. Even so, an absolute path or user ID can be sensitive in restricted environments: log only authorized details.

### 28.2. Corresponding Diagnostic PowerShell Template

```powershell
Write-Output 'diagnostic-start'
Write-Output "user=$([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)"
Write-Output "cwd=$(Get-Location)"
Write-Output "temp=$([System.IO.Path]::GetTempPath())"
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Source
Get-Date -AsUTC -Format 'yyyy-MM-ddTHH:mm:ssZ'
```

**Note:** `Get-Date -AsUTC` exists in newer PowerShell versions and is not guaranteed syntax in Windows PowerShell 5.1. In Windows PowerShell 5.1 you can use `[DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')` and check culture formatting if machine-readable output is needed. On non-Windows, `WindowsIdentity` does not apply in the same way. This sample targets Windows PowerShell with matching APIs.

### 28.3. Comparing Results Across Two Contexts

Run the same script in a dev terminal and in an appropriately authorized test job, then compare:

- Actual identity/account.
- CWD, HOME, TEMP/TMPDIR.
- Interpreter path/version.
- Non-sensitive executable paths.
- Locale/timezone.
- Read/write permissions on an authorized **test directory**.
- stdout/stderr/exit code.

Change only **one factor at a time** to determine whether PATH, cwd, identity, or a dependency is the root cause.

### 28.4. "Testing Under the Service User" Also Requires Authorization

Using `sudo -u` or `runas` can alter the environment per policy and fails to replicate full service manager restrictions/mount namespaces. Do not use elevated accounts or override security policies to fake a service. A test job running through **the same manager and unit config** is usually the strongest evidence, provided you are authorized to configure it.

## 29. Security Considerations Specific to Unattended Tasks

Automated jobs may handle secrets without a human watching. Therefore, the risk is not only "failing to run", but also "running with wrong privileges, wrong binary, or wrong output location".

### 29.1. Least Privilege

- Choose a dedicated service account when appropriate.
- Grant read only to config and write only to required output/temp directories.
- Never prepend workspaces writable by untrusted users to PATH.
- Restrict network/registry/secret access per job.
- Do not require Administrator/root by default for all automation.
- For jobs with destructive actions, validate target paths and ownership before running.

### 29.2. Do Not Put Secrets on the Command Line or in Schedule Files

Some schedules/tasks/units allow anyone with configuration read access to see arguments and environment. Tokens in `--password=...`, crontab, unit `Environment=`, or task actions can leak via metadata/log read permissions. Use platform-supported secret delivery mechanisms approved by organizational policy.

### 29.3. Logs Can Become a Leak Channel

Bash `set -x`, PowerShell transcripts/verbose output, CMD command echo, or installer logs can print variables, request headers, or paths containing credentials. Setting `chmod 600` on a secret file does not prevent it from being printed to a log. Design minimal logging, masking, and appropriate retention.

### 29.4. Untrusted Input and Shell Injection

Do not arbitrarily interpolate user-supplied branch names, filenames, user IDs, or URLs into:

```text
sh -c "<user input>"
cmd /C "<user input>"
powershell -Command "<user input>"
```

Data can contain `;`, `&`, `|`, `>`, `$()`, `%VAR%`, or quotes that the shell parses as syntax. Prefer specific executables and arguments via process APIs; when a shell is unavoidable, validate input for the context and run with least privilege.

### 29.5. Programs Resolved via PATH Are a Trust Boundary

`PATH=/tmp/project-bin:$PATH` can cause a job to execute a binary created by another user. Non-interactive environments are harder to monitor, so prefer absolute paths or directories controlled by trusted deployment/toolchains. Do not trust "running at midnight" to make a command safe.

## 30. Playbook When a Job Fails to Run or Differs From the Terminal

Inspect **the exact layer** rather than changing cron/PATH/permissions simultaneously without evidence.

### 30.1. Did the Scheduler Receive the Trigger?

- Is the cron daemon running, and is it the right crontab/user?
- Is the systemd timer active, and what is the next trigger?
- Is the Task Scheduler task enabled, and are there battery/network/idle conditions?
- Is the launchd job loaded in the right domain?
- Was the host on, clock/timezone accurate, and was there a missed-run case?

A properly fixed script still will not run if the trigger never arrives.

### 30.2. Was the Process Able to Launch?

If the executable path, working directory, account, or logon rights are wrong, the action may fail **before** application code executes. Read scheduler logs/results to separate launch failures from program errors.

### 30.3. Where Does the Process Environment Differ From the Terminal?

```text
identity  -> UID/GID or Windows token
PATH      -> which tools are found
cwd       -> where relative paths point
HOME      -> config/credential paths
LANG/TZ   -> date/time formats and timezone
temp      -> TMPDIR/TEMP and permissions
runtime   -> actual Python/Node/Java executable
```

Log only the non-sensitive variables needed for investigation; never print an entire environment containing tokens.

### 30.4. Did the Process Complete?

Verify timeouts, exit status, stderr, output files, and auxiliary process status. A job may have started yet be waiting on input, network, locks, or have been terminated.

### 30.5. Was the Business Work Completed?

A `completed` log or exit `0` does not prove a transaction committed or a valid report was produced. Check post-conditions: file checksum/schema, DB update, API result, processing-period checkpoint.

### 30.6. Evidence Recording Template

```text
Observed:
  Trigger reached scheduler.
  Action launched under service account.
  Relative config path resolved outside project root.
  Application exited with a file-open error.

Hypothesis:
  Working directory differs from interactive terminal.

Candidate:
  Declare WorkingDirectory/Start in or an absolute config path.

Validation:
  Run in the real job context; compare logs, exit and output.
```

## 31. Common Failures and Which Layer to Inspect First

| Symptom | Layer to Check |
| --- | --- |
| Cron cannot find `python` | PATH/interpreter in the cron job |
| Bash script hits syntax error in cron | `/bin/sh` vs. Bash, shebang/invocation method |
| `date +%F` directly in crontab breaks | `%` rule of the cron implementation |
| Cron output appears in a different language | Locale/`LANG`/`LC_*` in the job |
| Job creates files with different mode | Umask, ACL/default ACL, identity |
| Overlapping jobs | Interval, locks, concurrency, and idempotency |
| Job not caught up after host power-off | Missed-run policy |
| systemd `ExecStart` has `>` but doesn't redirect | Not passed through a shell by default |
| systemd fails changing CWD | `WorkingDirectory`, directory permissions |
| Service cannot write though file mode allows | Systemd sandbox/mount policy |
| Calendar timer fires late | Timer accuracy/delay/load |
| Oneshot timer stops re-triggering | Unit still active, `RemainAfterExit` |
| Task Scheduler runs in strange directory | Start in and script-relative paths |
| Task cannot see `Z:` | Mapped drives differ per logon session |
| Task does not run on battery | Conditions/trigger policy |
| Task `Last Run Result` succeeds yet report missing | Exit propagation and post-conditions |
| `Activate.ps1` blocked | Execution Policy/trust, direct interpreter |
| CMD task hangs forever | `/K`, input prompt, child process |
| Windows Service fails reading config | Service account/token, NTFS ACL |
| launchd cannot find executable | `ProgramArguments` path, no shell profile loaded |
| Container path differs from host | Mounts, namespaces, UID/GID |
| Temp left behind after timeout | Cleanup skipped, orphan policy |
| Job fails without alerting | Monitoring/logging not designed |
| Job writes data for the wrong date | Scheduler timezone, app timezone, DST |

### 31.1. Change as Little as Possible

Change the single variable, path, account, or option proven to cause the failure and test in **the actual job context**. Do not run `chmod -R 777`, enable admin/root, or disable security policies just to make a job temporarily turn green.

### 31.2. When Creating a Test Job Is Needed

A test task/service can replicate the manager environment more faithfully than running in a terminal, provided it is authorized, uses test data, does not harm production, and has a cleanup plan. This lesson does not register or activate any new schedules itself.

## 32. Practice Exercises With Answers

**Rule:** These exercises are primarily for **prediction and explanation**. You are not asked to edit real crontabs, enable systemd services, create Windows scheduled tasks, or load launchd jobs. If practicing, use only a sandbox and test data containing no secrets.

### Exercise A — Does Cron Have the User's Python Alias?

A user puts `alias python=python3.12` in `~/.bashrc`; cron invokes `python` and gets not found.

**Answer:** Cron is not guaranteed to read interactive Bash startup; the alias may not exist. Choose an explicit interpreter path and verify inside the job.

### Exercise B — PATH Differs Between Terminal and Cron

```text
Terminal: /home/demo/.local/bin:/usr/local/bin:/usr/bin
Cron:     /usr/bin:/bin
```

**Answer:** Normal. Cron has a minimal environment; declare the required paths for the job instead of blindly copying a personal PATH.

### Exercise C — Bash Script Run With `sh`

```cron
# Unactivated illustration:
# 0 1 * * * /bin/sh /opt/app/report.sh
```

The script has `#!/usr/bin/env bash` and `set -o pipefail`.

**Answer:** Explicitly specifying `/bin/sh` can ignore the Bash shebang. Use the real Bash interpreter on the host or write POSIX sh.

### Exercise D — Copying a System Crontab Line to a User Crontab

The line contains five time fields, an account name, and a command.

**Answer:** Many system crontabs include an extra username field, whereas user crontabs normally do not. Copying verbatim causes the command to be misparsed.

### Exercise E — The `%` Sign in Crontab

```cron
# Illustrative line likely to fail if uncommented:
# 0 2 * * * /bin/date +%Y-%m-%d
```

**Answer:** Vixie/Cronie-style cron handles unescaped `%` in the command field specially. Move the `date` command into a script or escape per implementation syntax.

### Exercise F — Does `PATH=$HOME/bin:$PATH` Expand in Crontab?

**Answer:** Do not assume Bash behavior. Cron environment assignments have their own parser; prefer absolute paths.

### Exercise G — Script Lives in `/opt/app/jobs` Yet Reads `./config.json`

**Answer:** The job's CWD is not automatically the script's directory. Use `WorkingDirectory`/Start in or an explicitly resolved config path.

### Exercise H — Job Cannot Find `~/.config` Config on the Same Machine

**Answer:** The process's account/`HOME`/profile may differ. Measure the identity and config path inside the job itself, not only on the desktop.

### Exercise I — Cron Creates Files With Different Permissions Than Terminal

**Answer:** Umask, ACLs, default ACLs, groups, and filesystem policies may differ. Check file permissions at creation time inside the job.

### Exercise J — Does a Failed Cron Job Automatically Send Email?

**Answer:** Some implementations send output when a mail transport/`MAILTO` exists; there is no guarantee nonzero exits always trigger alerts. Design separate monitoring.

### Exercise K — Job Scheduled Every 5 Minutes Takes 8 Minutes

**Answer:** Instances can overlap depending on the manager. Use properly scoped concurrency/locking, timeouts, and application idempotency.

### Exercise L — Is Locking With `touch /tmp/job.lock` Safe?

**Answer:** Insufficient due to races, stale files, and path hijacking. Use supported locking primitives and clear trust boundaries.

### Exercise M — Cron Skips a Run While the Host Is Powered Off

**Answer:** Traditional cron is not a persistent queue; use reconciliation/catch-up or a scheduler with appropriate missed-run semantics.

### Exercise N — Changing `LC_TIME` Does Not Change the Trigger Hour

**Answer:** `LC_TIME` mainly formats application dates/times, not schedule timezones. Check daemon timezone, `CRON_TZ` if supported, and app `TZ` separately.

### Exercise O — DST Causes a Timestamp to Repeat

**Answer:** This is clock/calendar semantics. Use a business-date idempotency key and check missed/duplicate scheduling policies.

### Exercise P — `ExecStart` Contains `>` Yet Does Not Write a File

```ini
# Illustration without shell redirection:
# ExecStart=/usr/bin/printf hello > /tmp/out.txt
```

**Answer:** Systemd does not parse `>` like Bash. Use `StandardOutput` or a wrapper script if shell grammar is required.

### Exercise Q — systemd `WorkingDirectory` Does Not Exist

**Answer:** The service may fail to launch. The directory must exist/be accessible under service policy; Python venv activation does not fix this.

### Exercise R — Does systemd `EnvironmentFile` Use `source`?

**Answer:** No. It is a format parsed by systemd under its own rules, not executed as a Bash shell script.

### Exercise S — Oneshot Service With `RemainAfterExit=yes`

A timer is expected to run repeatedly, yet the oneshot unit stays active.

**Answer:** The active unit state can prevent repeated timer starts; check `RemainAfterExit` and service lifecycle. Never use a copied template unchecked.

### Exercise T — Does systemd `Persistent=true` Replay All Missed Runs?

**Answer:** Not guaranteed. It can catch up missed calendar events per systemd logic, without replacing a business queue or exactly-once processing.

### Exercise U — Does `AccuracySec` Guarantee Exact Execution Time?

**Answer:** No. Systemd applies coalescing/delays per config, plus load and system state matter. Deadline-critical jobs need lateness verification.

### Exercise V — systemd Service Cannot See the Host's `/tmp/report.dat`

**Answer:** `PrivateTmp` or mount namespaces can make the service see a different `/tmp` scope. Check sandbox settings before changing chmod.

### Exercise W — User Service Does Not Receive New PATH From Terminal

**Answer:** The user manager has its own environment and may already have been running beforehand. Measure the effective environment inside the service rather than inferring from the current shell.

### Exercise X — Which PowerShell Does Task Scheduler Use?

The action specifies `powershell.exe`, while the user expected PowerShell 7.

**Answer:** `powershell.exe` is normally Windows PowerShell, not `pwsh.exe`. Modules, argument handling, and encoding can differ; choose the exact executable.

### Exercise Y — Task Cannot Find `config.json`

The action uses `-File "C:\Ops\Jobs\report.ps1"`, and the script reads `.\config.json`.

**Answer:** The task's working directory may not be the script folder. Declare Start in or use `$PSScriptRoot` per script context.

### Exercise Z — Task Scheduler Cannot See Drive `Z:`

**Answer:** Mapped drives may only exist in one logon session. Use UNC when appropriate and verify network permissions/credentials of the task account.

### Exercise AA — Why Does a Task Work When Clicking Run Yet Fail on Schedule?

**Answer:** Triggers/conditions, machine sleep, battery/network policies, account permissions, or missed-run settings differ from manual Run. Read Task History and actual conditions.

### Exercise AB — Should `Run with highest privileges` Always Be Enabled?

**Answer:** No. It elevates privileges/token when allowed, does not fix dependencies/paths, and increases blast radius if the script is wrong or tampered with.

### Exercise AC — Is `cmd /K` Suitable for Scheduled One-Shot Tasks?

**Answer:** Usually unsuitable; it keeps the child CMD alive. Use `/C` or call the executable directly and propagate the exit code.

### Exercise AD — When Should `$LASTEXITCODE` Be Read?

**Answer:** Immediately after the native executable being checked. Subsequent commands can alter inspection results; `$?` has different Boolean semantics.

### Exercise AE — Task Last Run Result Is `0x0` Yet Output Is Missing

**Answer:** The action may have returned 0 while business logic ignored an error or wrote to another path. Check app logs, output paths, and post-conditions.

### Exercise AF — Is a Windows Service the Same as Task Scheduler?

**Answer:** No. SCM manages service processes and recovery, whereas Task Scheduler uses triggers/actions/settings. Both have separate accounts/environments.

### Exercise AG — Is Registering `powershell.exe -File script.ps1` as a Service Enough?

**Answer:** It does not guarantee compatibility with the Service Control Manager protocol. Use a proper service host/wrapper or use Task Scheduler for periodic jobs.

### Exercise AH — Does `launchd ProgramArguments` Understand Pipes Automatically?

**Answer:** No. It passes the executable and argv per launchd mechanics; pipes exist only if you intentionally invoke an appropriate shell or the app handles streams itself.

### Exercise AI — Does a LaunchAgent Load `~/.zshrc`?

**Answer:** Do not assume so. A launchd agent is not an interactive terminal shell; declare environment/paths appropriate to the bootstrap domain.

### Exercise AJ — Why Does a Job Returning Exit 0 Still Need Business Monitoring?

**Answer:** Exit 0 only reflects the process contract, not proof that files are valid, transactions committed, or data matches the right period. Measure real outcomes and reconcile.

## 33. Self-Check Questions

1. **How does a scheduler differ from a shell?** A scheduler decides triggers and process context; a shell parses command syntax when used.
2. **Does a non-interactive process always have a TTY?** No.
3. **Does cron automatically read `~/.bashrc`?** Do not assume so.
4. **Does changing User PATH in a terminal update a running service?** Not automatically.
5. **Where must a job's environment be verified?** Inside the job's executing process.
6. **How many time fields does a user crontab normally have?** Five before the command.
7. **What extra field can a system crontab have?** Username.
8. **What is `SHELL` in cron used for?** Selecting the shell that processes the command per implementation.
9. **Can cron's `PATH` differ from a terminal's?** Yes.
10. **Does `PATH=$HOME/bin:$PATH` in crontab always expand like Bash?** No.
11. **What is special about `%` in some crontabs?** It can convert to a newline and affect stdin.
12. **Why put complex logic in a script?** Reduces parser layers, easier to test and control status.
13. **Does `/bin/sh script.sh` always obey a file's Bash shebang?** No.
14. **Is the script path automatically the current working directory?** No.
15. **Why might a job fail to open a file that has `r` permission?** Missing traverse rights/ACLs/mounts/policy or wrong path.
16. **Does umask affect files created by a job?** Yes.
17. **Does cron stdout/stderr appear in a user's terminal?** No.
18. **Does cron automatically alert when a process exits nonzero?** Not guaranteed.
19. **Does exit code 0 prove business correctness?** No.
20. **Does cron automatically backfill all missed schedules?** Do not assume so.
21. **Can DST cause daily schedules to skip or duplicate?** Yes, depending on timezone/implementation.
22. **Do application `TZ` and scheduler timezone have the same responsibility?** No.
23. **Does a lock solve idempotency completely?** No.
24. **Does systemd `ExecStart` automatically run under Bash?** No.
25. **What kind of job fits `Type=oneshot`?** A job that runs and exits.
26. **Can `RemainAfterExit=yes` affect repeating timers?** Yes; the service stays active.
27. **Does a systemd timer trigger a process directly or via a service unit?** Normally triggers the defined unit/service.
28. **How does `OnCalendar` differ from `OnBootSec`?** Wall-clock calendar vs. relative to boot time.
29. **Does `Persistent=true` guarantee exactly-once?** No.
30. **What does `AccuracySec` affect?** Scheduling coalescing/accuracy per systemd.
31. **Is `EnvironmentFile` sourced like a Bash script?** No.
32. **Can `PrivateTmp` make a service see a different `/tmp` than the host?** Yes.
33. **Does `User=` automatically grant read access to all files?** No.
34. **Does the systemd user manager automatically inherit new PATH from a terminal?** Not automatically.
35. **What is the Task Scheduler Start in field for?** Working directory.
36. **Are `powershell.exe` and `pwsh.exe` identical?** No.
37. **Should a task without a desktop use `Read-Host`?** No.
38. **Is a mapped drive `Z:` guaranteed to exist in a task?** No.
39. **How does `cmd /C` differ from `cmd /K`?** `/C` exits, `/K` keeps the CMD process open.
40. **What is PowerShell `$LASTEXITCODE` used for?** Native executable exit status.
41. **Do Windows Services and Scheduled Tasks share the same lifecycle?** No.
42. **Does launchd run ProgramArguments through a shell by default?** No.
43. **Does auto-restart/retry guarantee no duplicate processing?** No.
44. **What is the risk of printing all of `env` while debugging?** Secrets may leak.
45. **When is a job considered verified?** When trigger, process, environment, exit, logging, and post-conditions all succeed in the real runtime.

## 34. Checklist for Deploying Testable Automation

### 34.1. Choose the Right Scheduler and Trigger

- [ ] Identified whether using cron, systemd timer, Task Scheduler, launchd, or an app scheduler?
- [ ] Checked syntax for the **exact implementation/version** rather than copying expressions from another system?
- [ ] Distinguished user crontab from system crontab with a username field?
- [ ] Checked `%` rules in cron commands, if used by the implementation?
- [ ] Known whether the trigger is wall-clock or monotonic interval?
- [ ] Identified both the scheduler timezone and business data timezone?
- [ ] Checked DST behavior where seasonal clock shifts apply?
- [ ] Defined what happens when the host is off, asleep, or misses a run?
- [ ] Defined what the scheduler does if the previous run has not finished?
- [ ] Determined whether the job needs catch-up/reconciliation on missed runs?

### 34.2. Specify Executable and Shell

- [ ] Using the right executable/interpreter version and path?
- [ ] Distinguished the launcher from the shell actually parsing the command?
- [ ] Checked Bash vs. `/bin/sh`, PowerShell vs. CMD?
- [ ] Understood systemd `ExecStart`/launchd `ProgramArguments` do not run through a shell automatically?
- [ ] Minimized nested quoting and `sh -c`/`cmd /C` wrappers when unnecessary?
- [ ] Avoided personal aliases/functions/profiles as hidden dependencies?
- [ ] Checked PATH and command lookup **inside the job process**?
- [ ] Set cwd explicitly via WorkingDirectory/Start in or absolute paths?
- [ ] Verified script files, interpreters, modules, and toolchains all exist?
- [ ] Avoided prepending paths writable by untrusted users to PATH?

### 34.3. Process Environment, Identity, and Permissions

- [ ] Identified the job's UID/GID/groups or Windows account/access token?
- [ ] Checked `HOME`, `TMPDIR`/`TEMP`/`TMP`, locale, and timezone where relevant?
- [ ] Ensured variables are supplied to the **job's process**, not another terminal?
- [ ] Separated the application's `.env` file from scheduler environment settings?
- [ ] Avoided sourcing untrusted configs just to load environment?
- [ ] Verified the service account can read config and secrets per approved policy?
- [ ] Verified output/temp/cache directories are writable within proper scope?
- [ ] Checked all ancestor directories, ACLs, mounts, and container UID/GID mappings?
- [ ] Checked service sandbox settings like PrivateTmp/ProtectSystem if used?
- [ ] Avoided running as root/Administrator or granting Everyone Full Control reflexively?
- [ ] Tested network/share credentials under the job's identity?
- [ ] Avoided assuming desktop mapped network drives exist inside tasks?

### 34.4. I/O Streams and Termination Contract

- [ ] Job requires no interactive prompts, GUI, or user password entry?
- [ ] Defined stdin behavior if the program might read from stdin?
- [ ] Routed stdout/stderr to authorized log channels with proper retention?
- [ ] Checked redirection order and avoided hiding errors via wrong `2>&1 >/dev/null`?
- [ ] Avoided dumping environment/credentials into diagnostic logs?
- [ ] Handled exit statuses of native executables and pipelines accurately?
- [ ] Avoided unconditional `exit 0` when business steps fail?
- [ ] Configured bounded timeouts/retries/backoff for network and hung processes?
- [ ] Recognized cleanup may not run if the process is killed/crashes?
- [ ] Defined verifiable business post-conditions?
- [ ] Set up alerts for missed triggers, launch failures, and job errors?

### 34.5. Concurrency, Reliability, and Security

- [ ] Determined whether the job is permitted to run in parallel?
- [ ] If locking is needed, chosen an atomic primitive and proper path/permissions?
- [ ] Evaluated whether lock scope covers a single host or multiple hosts?
- [ ] Implemented idempotency/deduplication for scheduler retries or duplicate triggers?
- [ ] Defined policies for missed runs, partial completion, and stale files?
- [ ] Used a secret manager/credential delivery instead of command-line passwords?
- [ ] Treated scripts/dependencies as code executable with the job's privileges?
- [ ] Avoided sourcing/evaluating unreviewed repository code with production credentials?
- [ ] Checked backups/rollback when jobs overwrite critical data?
- [ ] Isolated separate test data and avoided writing to production during trials?

### 34.6. Post-Deployment Verification

- [ ] Scheduler reports triggering at the right time/conditions?
- [ ] Process actually spawns under the expected account and cwd?
- [ ] Executable path/version verified in the real runtime?
- [ ] App reads the right config and returns meaningful status?
- [ ] Output is created in the right place, schema/encoding, and time?
- [ ] No secret leaks in stdout/stderr/logs/task metadata?
- [ ] Log retention and alerts work during simulated failure tests?
- [ ] Tested long-running jobs, timeouts, overlap, or missed runs where applicable?
- [ ] Verified restarts/retries do not duplicate business processing?
- [ ] Documented how to observe, stop, fix, and recover the job per granted privileges?

**Key takeaway:** Cron, systemd timers, Windows Task Scheduler, and launchd differ in **how they trigger**, yet share the same core principles: the process must receive **the right identity, environment, executable, arguments, working directory, I/O, and lifecycle policy**. Never take an interactive terminal session as proof for automation. Keep schedules thin, scripts bound by clear contracts, paths/configs explicit, errors and timeouts handled, overlap controlled via locks/idempotency, and business post-conditions verified. An automated job is trustworthy only when **observed and tested in its actual execution environment**, not merely when a command succeeds manually.