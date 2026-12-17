# Interactive and Non-Interactive Sessions

A command may be typed directly in a terminal window, run from a script file, executed by a CI/CD job, or triggered by a scheduler. All of these cases might use the same **Bash** or **PowerShell**, yet how the shell reads commands, loads configuration, handles user prompts, and reports errors can differ. Distinguishing an **interactive session** from a **non-interactive session** is fundamental to writing safe, reproducible, and testable automation scripts.

In the **Shell Sessions** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on the shell's interactive state, its relationship with a terminal/TTY and login sessions, how to detect it in Bash and PowerShell, and rules for turning manual steps into reliable scripts.

## 1. Two Ways of Working with a Shell

An **interactive shell session** is set up for a user to converse directly with the shell: the shell typically displays a *prompt*, reads a command, executes it, and waits for the next command. Examples: opening GNOME Terminal and typing commands in Bash, or opening Windows Terminal with a PowerShell tab.

A **non-interactive shell session** executes commands or a script from predefined input without operating as an interactive ask-and-answer loop at a prompt. Examples: `bash backup.sh`, `bash -c 'date'`, `pwsh -File ./build.ps1`, a CI/CD `run` step, or a scheduled task.

| Criterion | Interactive | Non-Interactive |
| --- | --- | --- |
| Common command source | User types commands one by one at the prompt | `-c`/`-Command` argument, script file, command stream, or caller program |
| Shell prompt | Usually present | Usually absent |
| Purpose | Exploration, inspection, flexible operation | Executing a defined workflow, reproducibility, automation |
| History, completion, line editing | Usually supported or enabled | Usually unused |
| Prompting the user | Can be appropriate | Often hangs or fails if input is missing |
| Primary outputs | Messages you can read and react to immediately | `stdout`, `stderr`, exit code, output files, logs |
| Startup configuration | Typically loads configuration for interactive users | May load a different set or skip interactive configuration |
| Process control | Can have job control when an appropriate terminal is present | Usually runs and exits according to the script/caller contract |

This describes **typical behavior**, not identical behavior across every system. An interactive shell can lack a true terminal, and a non-interactive program can still receive data over `stdin`.

## 2. Execution Flow Diagram

```text
                       SAME OPERATING SYSTEM
                                │
                 ┌──────────────┴──────────────┐
                 ▼                             ▼
       User opens terminal          CI/CD / scheduler / program
                 │                             │
                 ▼                             ▼
      Terminal emulator + PTY      Fixed command, script, and args
                 │                             │
                 ▼                             ▼
         Interactive shell            Non-interactive shell
           shows prompt                runs per script/args
                 │                             │
                 └──────────────┬──────────────┘
                                ▼
                Built-in commands / child programs
                                │
                                ▼
                 Kernel: processes, files, I/O, permissions
```

Both modes rely on the same operating system mechanisms to launch programs, enforce permissions, use environment variables, and handle data streams. **Interactivity is a property of how the shell is launched and operated**, not a separate kernel capability.

Example in Bash:

```bash
# Typed directly into interactive Bash: one command in the open session
pwd

# Launch another Bash to execute a single command and exit
bash -c 'pwd'

# Run contents from a script file with a new Bash, normally non-interactive
bash ./report.sh
```

The `pwd` command can produce the same output if the working directory is the same, yet the environment, loaded config files, and shell state of the three cases may differ.

## 3. Terminal/TTY Does Not Mean Interactive Mode

A **terminal** or **pseudo-terminal (PTY)** is an I/O channel for command-line applications. On Unix systems, standard file descriptors are typically `0` (**stdin**), `1` (**stdout**), and `2` (**stderr**). When a shell runs from a terminal window, these streams are usually connected to a PTY. In background jobs or CI, they are usually connected to pipes, files, or a log collector.

However, there are **two independent questions**:

1. **Is the shell running interactively?** This is determined by the shell's operating mode.
2. **Is a stream connected to a terminal?** This is determined by the file descriptors and process environment.

In Bash, check those two questions separately:

```bash
# Check whether the current Bash has interactive mode enabled
case $- in
  *i*) printf 'Bash is interactive\n' ;;
  *)   printf 'Bash is non-interactive\n' ;;
esac

# Check whether stdin (fd 0) and stdout (fd 1) are connected to a terminal
if [[ -t 0 ]]; then
  printf 'stdin is a terminal\n'
else
  printf 'stdin is not a terminal\n'
fi

if [[ -t 1 ]]; then
  printf 'stdout is a terminal\n'
else
  printf 'stdout is not a terminal\n'
fi
```

In Bash, the letter `i` in the special variable `$-` indicates that the *interactive option* is enabled. The expression `[[ -t 0 ]]` only tests **whether stdin is a terminal**, so **do not use `-t` as the sole way to conclude whether a shell is interactive**.

| Scenario | Bash Interactive? | Can `stdin` Be a TTY? | Explanation |
| --- | --- | --- | --- |
| Bash opened normally in a terminal | Yes | Yes | Common interactive case |
| `bash -c 'echo hello'` invoked from a terminal | No | Yes | Non-interactive child shell can still inherit the TTY |
| `bash -i -c 'echo hello'` | Yes, due to `-i` | Yes or no | Forces interactive mode; may warn about job control if no TTY exists |
| `bash ./task.sh < input.txt` | No | No, for fd 0 | Shell runs a script; stdin is redirected from a file |
| Bash executed by a CI job | Usually no | Usually no | Input/output set up by the runner |

The `tty` command on Unix can report the terminal attached to the process's **stdin**. When stdin is not a terminal, it usually prints `not a tty`. That result does not prove whether a shell is running interactively either. Do not confuse **"having a terminal window"** with **"having an interactive shell"**: inside a terminal tab, you can still run non-interactive child shells.

## 4. Interactive Sessions in Bash

When Bash is launched to accept commands from a terminal, it typically enables interactive mode, displays a prompt based on its configuration (`PS1`), and lets the user execute multiple commands in sequence:

```text
$ pwd
/home/lan/project
$ git status --short
$ echo 'Checking'
Checking
$ exit
```

In such a session, the user can edit commands before running them, use history/completion (depending on configuration), read error messages, and decide the next step. Bash's **job control** feature can manage foreground and background tasks (`Ctrl+Z`, `jobs`, `fg`, `bg`) when the terminal environment supports it; being interactive does not guarantee job control works without a suitable terminal.

Bash accepts several related options:

```bash
# Bash runs a command and exits: non-interactive by default
bash -c 'printf "done\n"'

# Force Bash to run interactively even with -c
bash -i -c 'printf "interactive shell\n"'

# Run a nested interactive shell inside the current shell
bash -i
```

The last command opens a child shell, so `exit` normally terminates only the child shell and returns to the parent shell. If you force `-i` when no TTY is present, Bash may print warnings such as `cannot set terminal process group` or `no job control in this shell`; that does not negate that interactive mode was requested.

## 5. Non-Interactive Sessions in Bash

Bash normally runs **non-interactively** when asked to execute a file or command:

```bash
# Run a script file
bash ./backup.sh

# Run a specific command
bash -c 'printf "build\n"'

# Supply commands via Bash's stdin
printf '%s\n' 'printf "stdin command\n"' | bash
```

In the third command, **stdin carries the command code itself** for Bash. This differs from `bash ./backup.sh < data.txt`: when a script is specified by path, Bash reads code from the script file while `stdin` can still feed **data** to a `read` command inside the script. Distinguishing the source of command code from data input is essential when designing scripts with pipelines or redirection.

### How to Verify the Running Mode

To test immediately without creating extra files, use:

```bash
bash -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
```

The output is normally `non-interactive`, even when you run that command from an interactive terminal window: the **child Bash** runs the command with `-c` and without `-i`.

Comparison command:

```bash
bash -i -c 'case $- in *i*) echo interactive ;; *) echo non-interactive ;; esac'
```

The second command prints `interactive` and may also emit warnings depending on TTY/job control state.

In automation, a script process needs a **clear termination point**, an exit code indicating success/failure, and no dependence on a user sitting in front of a screen.

## 6. Interactive and Login Are Two Separate Classification Axes

A common misconception is treating **interactive** and **login shell** as the same thing. In reality they refer to two distinct attributes:

- **Interactive**: whether the shell is running in interactive mode.
- **Login shell**: whether the shell was launched according to login session conventions. This state mainly affects startup configuration files and environment setup behavior.

In Bash, all four combinations are possible:

| Interactive? | Login? | Illustrative Example | Key Takeaway |
| --- | --- | --- | --- |
| Yes | Yes | `bash --login -i` in a terminal | Shell accepts interactive commands and uses login configuration mechanisms |
| Yes | No | `bash -i` | Regular interactive shell, without requesting login behavior |
| No | Yes | `bash --login -c 'echo ready'` | Runs command and exits, still requesting login mode |
| No | No | `bash -c 'echo ready'` or `bash script.sh` | Common combination for scripts |

A terminal emulator may offer an option like "run command as login shell". SSH can also initialize a login environment depending on how you connect and the remote machine's configuration. Therefore, **you cannot infer login mode solely from having or lacking a terminal window**.

For Bash, you can check login status with the built-in command:

```bash
if shopt -q login_shell; then
  printf 'Bash login shell\n'
else
  printf 'Bash non-login shell\n'
fi
```

The `shopt` command here is for **Bash**; do not use it verbatim to infer the status of PowerShell, `cmd.exe`, or other shells.

## 7. Why Do Startup Configuration Files Differ?

A script may work when typed manually yet fail with `command not found` in CI or cron. A frequent cause is a **different startup environment**: an interactive session may load aliases, functions, extra `PATH` entries, or SDK setups that a non-interactive shell does not have.

For Bash invoked **under its normal Bash name**, the main rules are as follows (not covering every exception such as Bash in `sh` compatibility mode, SSH startup behavior, or OS policies):

| Bash Mode | Startup Files Typically Read |
| --- | --- |
| Interactive login | `/etc/profile`, then the first existing and readable file among `~/.bash_profile`, `~/.bash_login`, `~/.profile` |
| Interactive non-login | `~/.bashrc` |
| Normal non-interactive | Does not automatically read `~/.bashrc`; may read the file specified by `BASH_ENV` |
| Non-interactive login | May read login configuration files due to `--login`, while non-interactive rules apply depending on invocation |

Those files may *source* one another depending on the account's setup. For example, `~/.bash_profile` often sources `~/.bashrc` to reuse settings, but that is **decided by the user or OS distribution**, not automatic behavior in every Bash build. Similarly, `BASH_ENV` takes effect only when properly set in the non-interactive Bash environment and pointing to a readable path.

Example of setting an alias meant only for manual command entry:

```bash
# Example snippet in ~/.bashrc
alias ll='ls -alF'
```

Do not assume the alias `ll` exists when `bash ./deploy.sh` is called from CI. Scripts should call real programs (`ls`, `git`) rather than relying on interactive aliases. Editing `~/.bashrc` to "fix" CI may have no effect if CI never reads that file.

### Organizing Configuration Properly

- Environment variables and paths required by **scripts** should be declared in runner/service config or passed explicitly at runtime.
- Aliases, prompts, colors, history, and key bindings belong to **interactive** configuration; enable them only where appropriate.
- Scripts needing programs in `PATH` should check or declare those inputs rather than relying on configuration that might not be loaded.
- Do not copy entire interactive shell configurations into background jobs if they contain user prompts, extra output, or auto-launched programs.

For example, a Bash script using `git` can check prerequisites up front:

```bash
#!/usr/bin/env bash

if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git is missing from PATH\n' >&2
  exit 127
fi

git --version
```

This style of check catches errors early and clearly in the logs of a non-interactive session.

## 8. Bash and PowerShell: Similar Goals, Different Syntax

PowerShell can also run in direct command-entry mode or execute scripts/commands from a calling program. However, **PowerShell does not use Bash's `$-` variable** and does not apply the `~/.bashrc`/`~/.bash_profile` file rules.

Examples in PowerShell:

```powershell
# Command typed at the PowerShell prompt
Get-Location

# Run a PowerShell script file
./build.ps1

# From PowerShell, invoke a new PowerShell process to run a command and exit
pwsh -NoProfile -NonInteractive -Command 'Write-Output "build completed"'

# Run a script in a new PowerShell process with explicit arguments
pwsh -NoProfile -NonInteractive -File ./build.ps1
```

`pwsh` is the PowerShell 7+ executable if installed and present in `PATH`. On systems that only have **Windows PowerShell 5.1**, the corresponding executable is `powershell.exe`; do not assume every Windows machine has `pwsh`.

Common parameters when automating PowerShell:

| Parameter | Practical Meaning |
| --- | --- |
| `-File` | Runs the specified script file (and passes script arguments per the executable's rules) |
| `-Command` | Executes the supplied command |
| `-NoProfile` | Skips loading PowerShell profile files for the new session |
| `-NonInteractive` | Operates the session assuming no user can answer prompts; operations requiring interactive input may fail |

PowerShell has its own **profile** files, whose location can be viewed via `$PROFILE`. Profile contents depend on the user, PowerShell host, and how it is launched. When you want reproducible scripts in CI or schedulers, `-NoProfile` reduces dependence on user configuration; that is a **configuration** choice, independent of whether the shell has a prompt loop.

There is no simple universal check in PowerShell equivalent to the `i` flag in Bash's `$-`. Signals such as `[Console]::IsInputRedirected`, `$Host.Name`, or `[Environment]::UserInteractive` may describe I/O conditions or host environment, **not guarantee accurately determining the interactive state of every PowerShell session**. For automation scripts, control behavior using explicit arguments such as `-NonInteractive`, `-NoProfile`, and script-level parameters.

## 9. Impact on stdin, stdout, stderr, and Exit Codes

A non-interactive script still uses the standard streams:

```text
           Prepared input
       args / files / stdin
                 │
                 ▼
       Shell + child programs
           │          │
        stdout      stderr
           │          │
           ▼          ▼
        Results   Error logs / diagnostics
           │          │
           └────┬─────┘
                ▼
     CI runner / scheduler / caller
     checks the process exit code
```

- **`stdin`**: source of data or commands if the program is designed to read it; there may be no data and no human to answer.
- **`stdout`**: destination for normal output; the caller may capture it to parse or pipe into a pipeline.
- **`stderr`**: destination for error/diagnostic messages; keeping it separate lets machines parse output even when logs are verbose.
- **Exit code**: the critical signal telling the parent process whether work succeeded or failed. By common Unix convention, `0` means success and non-zero means failure; do not assume every program uses the same meaning for specific non-zero codes.

Here is a simple Bash script for automation:

```bash
#!/usr/bin/env bash

if [[ $# -ne 1 ]]; then
  printf 'Usage: %s <project-dir>\n' "$0" >&2
  exit 2
fi

project_dir=$1
if [[ ! -d $project_dir ]]; then
  printf 'ERROR: directory does not exist: %s\n' "$project_dir" >&2
  exit 3
fi

printf 'Project directory: %s\n' "$project_dir"
exit 0
```

Running it from an interactive terminal:

```bash
bash ./check-project.sh .
printf 'Exit code: %s\n' "$?"
```

If an argument is missing or the directory does not exist, the script writes an error to `stderr` and returns a non-zero exit code, making it easy for CI to mark the step failed. If the directory is valid, the script returns `0`. Here `$?` is **the exit code of the immediately preceding command** in Bash, so read it right away before running another command that overwrites it.

In PowerShell, you can report a fatal error and set an explicit exit code for the script session:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $ProjectDir
)

if (-not (Test-Path -LiteralPath $ProjectDir -PathType Container)) {
    [Console]::Error.WriteLine("ERROR: directory does not exist: $ProjectDir")
    exit 3
}

Write-Output "Project directory: $ProjectDir"
exit 0
```

Save this example as `check-project.ps1` and invoke it:

```powershell
pwsh -NoProfile -NonInteractive -File ./check-project.ps1 -ProjectDir .
$LASTEXITCODE
```

In PowerShell, `$LASTEXITCODE` receives the exit code of a native program or PowerShell script launched under the appropriate rules; do not use it to replace all cmdlet error-handling mechanisms. `$?` in PowerShell is a Boolean success status of the last command, **different** from Bash's integer exit code `$?`. For automation, be clear on whether the caller checks the **process exit code** or errors raised by PowerShell cmdlets.

## 10. Why User Prompts Easily Break Automation

In an interactive session, `read` (Bash) or `Read-Host` (PowerShell) can make sense because a user directly supplies input. In CI, cron, services, and terminal-less jobs, the program may wait forever for input, hit EOF on stdin, or fail immediately when prompted.

An **interactive** Bash example:

```bash
read -r -p 'Enter project name: ' project
printf 'Project: %s\n' "$project"
```

If a similar script is called non-interactively while `stdin` is closed or exhausted, `read` can fail. A more reliable approach is **accepting input via arguments** and checking that it is present:

```bash
#!/usr/bin/env bash

if [[ $# -ne 1 || -z $1 ]]; then
  printf 'Usage: %s <project-name>\n' "$0" >&2
  exit 2
fi

project=$1
printf 'Project: %s\n' "$project"
```

In PowerShell, `Read-Host` is also unsuitable for tasks invoked with `-NonInteractive`, because interactive input requests will have no user to answer. Use `param(...)` and caller-provided inputs instead. Note that a `Mandatory` parameter can cause PowerShell to attempt prompting if missing; when strictly non-interactive behavior is required, the script should validate missing input itself or let the process fail cleanly according to the caller's policy.

For secrets such as passwords/tokens, do not write them to logs and avoid passing them directly on command lines visible in shell history when safer alternatives exist. CI systems typically provide secret stores and mechanisms to inject environment variables or restricted-permission files; scripts should read through those established channels rather than pausing to prompt for a password.

## 11. Three Common Operational Scenarios

### 11.1. Works Manually, Fails with `command not found` in Cron/CI

**Symptom:** Typing `mytool --version` in the terminal succeeds; running the script in cron, CI, or a service fails to find `mytool`.

**Common possibilities:** the interactive session set `PATH` via a profile or a version manager; the automated task does not inherit the same environment. Other differences include the executing user, working directory, and file permissions.

**How to check:** from inside the task's actual execution environment, inspect the working directory, needed `PATH` entries (avoiding printing secrets), and the output of `command -v mytool` in Bash or `Get-Command mytool` in PowerShell. Then configure the task's environment explicitly and use reliable paths where appropriate.

### 11.2. Script Stalls at a Confirmation Prompt

**Symptom:** running manually shows `Continue? [y/N]`; running in CI hangs or fails.

**Cause:** a program or command inside still requests interactive input. A successful first run in a terminal cannot be taken as proof that the script will automate cleanly.

**How to handle:** check whether the tool provides a non-interactive flag such as `--yes` or `--non-interactive` **if the tool actually supports it**, and verify the policy before applying it; or supply the decision through controlled configuration parameters. Do not blindly pipe `yes` into every prompt of a command that can alter critical data.

### 11.3. SSH Has a Terminal, Yet Remote Commands Behave Unexpectedly

**Example:**

```bash
# Log in to work directly with a shell on the remote machine
ssh server.example

# Run a single command on the remote machine and exit
ssh server.example 'pwd'
```

The first command normally opens a remote session for user input; depending on SSH configuration, a PTY may be allocated. The second command normally executes the command remotely in a non-interactive manner and by default does not allocate a PTY. Which shell is used, which configuration files are loaded, and what the working directory is depend on the remote machine and account setup.

**Lesson:** local terminal, remote PTY, interactive shell, login shell, and remote environment must each be checked independently. A command run over SSH does not automatically receive the same aliases, `PATH`, and environment variables as logging in and typing interactively.

## 12. Rules for Designing Scripts That Work Reliably in Both Modes

A script might be run manually by an engineer for testing and also invoked automatically by CI. To support both:

1. **Make inputs explicit:** use documented parameters, config files, and environment variables; validate required values at the start.
2. **Control the working directory:** do not assume commands are always called from the script's directory; resolve paths from parameters or the script's location when needed.
3. **Quote properly for the shell:** Bash favors `"$variable"` when handling paths with spaces; PowerShell uses its own variable and expression syntax.
4. **Verify environment dependencies:** confirm required programs can be found, check versions/paths when important, and declare `PATH` in the execution environment.
5. **Avoid prompts in automated paths:** prefer explicit parameters; if input is missing, stop with an appropriate message and exit code.
6. **Separate output from errors:** send machine-readable results to the proper stream; diagnostic logs should include context while avoiding leaking sensitive data.
7. **Report meaningful exit codes:** do not mask failures of critical commands; when using pipelines, understand which exit code the shell returns and its error-handling rules.
8. **Test in the target environment:** beyond manual terminal runs, test in a fresh shell with profiles disabled (where appropriate), redirected input, and conditions matching CI/scheduler execution.

### Dual-Mode Pattern in Bash

A script may allow prompting when run manually, while requiring an argument when run automatically. Example:

```bash
#!/usr/bin/env bash

project=${1:-}

if [[ -z $project ]]; then
  # Prompt only when clear terminal input/output channels are available
  if [[ -t 0 && -t 1 ]]; then
    if ! read -r -p 'Enter project name: ' project; then
      printf 'ERROR: cannot read project name\n' >&2
      exit 2
    fi
  else
    printf 'ERROR: provide a project name as argument\n' >&2
    exit 2
  fi
fi

if [[ -z $project ]]; then
  printf 'ERROR: project name cannot be empty\n' >&2
  exit 2
fi

printf 'Using project: %s\n' "$project"
```

Here `-t 0 && -t 1` only verifies that the streams are suitable for **prompting on a terminal**; it **does not replace checking Bash's interactive mode with `$-`**. This design intentionally checks **actual input capability**, because even when launched from an interactive parent shell, `bash script.sh` is a non-interactive child Bash that may still inherit the terminal. For tasks that always run automatically, a simpler design is to require arguments with no prompting branch.

## 13. Hands-On Verification

### Exercise A — Shell Mode and stdin State

Open Bash in a terminal and run:

```bash
printf 'Parent options: %s\n' "$-"
bash -c 'printf "Child options: %s\n" "$-"; if [[ -t 0 ]]; then echo stdin-is-tty; else echo no-tty; fi'
```

**Expected:** in an interactive Bash session, `$-` normally contains `i`. The child `bash -c` lacks `i`, yet `stdin-is-tty` may still appear when run from a terminal. This confirms that **interactive state** and **TTY state** are two separate conditions.

### Exercise B — Redirecting stdin Does Not Make a Session Interactive

In Bash:

```bash
printf '%s\n' 'printf "Hello from piped script\n"' | bash
```

**Expected:** Bash reads and executes the command from the pipe, then exits; it does not show a prompt waiting for further user input. Output is printed to stdout by the `printf` command inside.

### Exercise C — Separating Output and Errors

Assuming you saved `check-project.sh` from Section 9, run:

```bash
bash ./check-project.sh ./not-existing-directory > out.txt 2> err.txt
result=$?
printf 'Exit code: %s\n' "$result"
```

**Expected:** `out.txt` is empty; `err.txt` contains the error message about the non-existent directory; exit code is `3`. If that path happens to exist already, choose a directory name guaranteed not to exist for your test. Reading `result` immediately after execution preserves the script's exit code.

### Exercise D — Comparing PowerShell Sessions

In a PowerShell window where `pwsh` is installed, run:

```powershell
Write-Output "Current session: $PID"
pwsh -NoProfile -NonInteractive -Command 'Write-Output "Child session: $PID"'
```

**Expected:** the child command creates a separate PowerShell process, finishes, and exits. The PID normally differs from the parent session. There is no reason for the child process to prompt the user at an interactive prompt.

## 14. Self-Check

1. **Does running `bash -c 'echo hello'` from a terminal make the child Bash interactive?** No; `bash -c` runs a non-interactive child Bash by default even though it may inherit the TTY.
2. **Do `[[ -t 0 ]]` and the `i` character in `$-` check the same thing?** No; one checks whether stdin is attached to a terminal, while the other checks Bash's interactive mode.
3. **Must an interactive shell also be a login shell?** No; these are two independent classification axes.
4. **Why can a CI script fail to use an alias defined in `~/.bashrc`?** Because a normal non-interactive Bash does not automatically read `~/.bashrc`; aliases also have specific expansion rules in Bash.
5. **Can PowerShell run a new script without loading profiles and without waiting at prompts?** Yes, using `pwsh -NoProfile -NonInteractive -File ./script.ps1`, provided PowerShell 7 is installed and the script fits automated execution.
6. **What signal should a CI system use to decide whether a step succeeded?** The process exit code, combined with structured logs/outputs if needed; not whether a prompt appeared on screen.

**Core point:** *interactive/non-interactive* describes **how the shell operates**; *login/non-login* describes **how the session was initialized**; *TTY/non-TTY* describes **how I/O streams are connected**. A reliable script handles all three distinctions separately, accepts clear inputs, never expects someone at a terminal, and reports errors using signals the caller can inspect.
