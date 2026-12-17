# Verify Shell, Version, and Startup Mode

A command runs fine when typed in a terminal but fails on CI with the message `bad substitution`. Another script runs well in an open PowerShell session, yet when Task Scheduler invokes it, it lacks the functions and modules the author always uses. The operator checks `$SHELL` and sees `/bin/bash`, checks `bash --version` and sees a new version, then claims "the job is definitely running new Bash." That conclusion can be wrong: **the account's default shell, an executable present on the machine, and the process actually executing a command snippet are three different entities**.

In practice, a command-line program passes through multiple layers: the terminal/SSH/scheduler/CI/container decides which process is created; the shell or interpreter parses the syntax; startup files and the inherited environment modify the session; the shell invokes a native tool; and then the exit code and stdout/stderr are passed back to the caller. When diagnosing, you must verify the exact **process and invocation** rather than guessing from the UI.

This lesson belongs to the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Knowledge of paths, quoting, environment variables, pipelines, exit codes, scripts, and process control is used to build a verification method: **which shell is running, which version, in which mode, which startup files it reads, and under which identity/working directory**. This lesson covers Bash, POSIX `sh`/dash/BusyBox, zsh, fish, PowerShell 5.1/7+, CMD, Windows Terminal, SSH, cron/systemd, CI, and containers.

> **Safety principle:** practical examples only read state or create short-lived child processes. Do not modify `~/.bashrc`, `$PROFILE`, the registry, machine-wide PATH, crontab, services, or the default shell just to test. Do not enable tracing on jobs containing secrets. Some `ps`/process inspection commands may display arguments containing sensitive information: avoid putting the entire output into public logs.

## 1. Ask the Right Five Questions

When a shell incident occurs, collect **evidence at each layer**:

1. **Which process parses the command?** Bash, dash, zsh, fish, PowerShell, CMD, or another interpreter?
2. **What is the version of that exact process?** The engine version, edition, implementation, and actual available features?
3. **What is the startup mode?** Interactive/non-interactive, login/non-login, `-c`/`-File`, POSIX mode, or a special mode?
4. **Which startup files and environment are in effect?** Profile, `BASH_ENV`, `ENV`, `ZDOTDIR`, `PATH`, `PSModulePath`, current directory?
5. **Who is the actual caller?** Terminal, SSH, cron, systemd, CI runner, IDE, Docker/Kubernetes, Windows Task Scheduler?

```mermaid
flowchart TD
    A["Launcher: terminal / SSH / CI / scheduler"] --> B["Executable + argv + environment + cwd"]
    B --> C["Actual shell process"]
    C --> D["Startup files / mode / command resolution"]
    D --> E["Script or native tool"]
    E --> F["Exit code + stdout/stderr + side effects"]
    G["Error symptom"] --> H["Collect evidence at the right layer"]
    H --> B
    H --> C
    H --> D
```

Do not assume that a command succeeding in a terminal means the same command will run in a non-interactive shell: **two invocations can differ in executable, mode, version, PATH, permissions, and parser**.

## 2. Terminal Differs from Shell, Shell Differs from OS

| Entity | Role | Example |
| --- | --- | --- |
| Terminal emulator | Provides the input/output interface, keys, PTY, or console. | Windows Terminal, GNOME Terminal, iTerm2. |
| Shell process | Parses command syntax and runs jobs. | `bash`, `zsh`, `pwsh`, `cmd.exe`. |
| File interpreter | Program that executes the script's contents. | `sh script.sh`, `python script.py`, `pwsh -File job.ps1`. |
| Login shell | Shell marked as login according to invocation/OS rules. | `bash -l`, zsh login mode. |
| Default shell | Shell used by default by an account/launcher in a context. | Shell entry in the account database on Unix. |
| Host OS | Kernel and APIs providing processes, filesystem, permissions. | Linux, Windows, macOS. |
| Scheduler | Creates processes when a trigger or schedule arrives. | cron, systemd, Task Scheduler, CI runner. |

A Windows Terminal tab can run PowerShell, CMD, WSL Bash, or another program. Opening a new terminal does not prove that the process in the tab is a specific kind of shell.

**Specifically:** calling `bash -c '...'` from PowerShell creates a **child Bash process**. At the moment Bash parses `...`, PowerShell is only the **caller**, not the shell parsing the content inside the quotes.

## 3. Why `$SHELL` Does Not Identify the Running Shell

On many Unix-like systems, `$SHELL` is an environment variable that usually reflects the **user's login shell** or a launcher's choice.

```sh
# Read-only diagnostic example:
printf 'SHELL variable: %s\n' "${SHELL-<unset>}"
```

You can have:

```text
SHELL=/bin/zsh
Running process: /bin/bash
```

because you are inside Bash invoked from a zsh session. `$SHELL` can be modified by a parent, passed through SSH/scheduler, or not exist at all.

**Do not use `echo "$SHELL"` to prove whether Bash, zsh, or dash is parsing the current command line.**

### 3.1. `$0` Is Also Just an Indicator

In POSIX-like shells:

```sh
printf 'argv0: %s\n' "$0"
```

`$0` relates to the **command name/argv0 of the shell or script** based on how it was launched; in a shell running a script file, it usually represents the script name. It can be altered by a wrapper, `exec -a` in supported environments, or the invocation mode.

A name containing `bash` **does not by itself prove** which Bash version the executable is or whether the file is running under Bash.

### 3.2. `ps` Shows the Process, but Is Still a Snapshot

On many Linux/Unix-like systems:

```sh
ps -p "$$" -o pid=,ppid=,args=
```

- `$$` in many POSIX shells is the PID of the shell process or a related PID according to current rules.
- `ps` gives a **snapshot**; the process may exit or `exec` into another program afterward.
- `args`/`comm` can be influenced by the launcher and are not cryptographic proof of the binary.
- `ps` flags differ between GNU/BSD implementations.

When using a Bash subshell, there is also the detail that `$$` may not change as learners expect; see the separate section on `$BASHPID`.

## 4. Reliability Classification Table of Indicators

| Evidence | Useful For | Does Not Prove by Itself |
| --- | --- | --- |
| `$SHELL` | Default shell or value passed by parent. | Current shell process. |
| `$0` | Call/invocation name of the shell/script. | Reliable binary identity. |
| `bash --version` | The `bash` binary found and run by that command. | That the failing script runs that Bash. |
| `$BASH_VERSION` | Current Bash runtime in a Bash context. | Path and permissions of the executable on disk. |
| `$ZSH_VERSION` | Current zsh runtime in a zsh context. | Every startup file that was read. |
| `ps` / process API | PID, PPID, arguments at snapshot time. | Full history and security provenance. |
| `/proc/<pid>/exe` Linux | Link to the executable the kernel associates with the process. | Argument set, shell mode, and all plugins. |
| `$PSVersionTable` | PowerShell engine/edition in the session. | That a native tool or OS subsystem has the same version. |
| `$Host.Name` | PowerShell host abstraction. | PowerShell engine version or desktop terminal. |
| `%ComSpec%` | Command processor path set by the environment in a Windows context. | That the current cmd process was definitely invoked from that exact path. |
| `Get-Command` / `command -v` | How a command name can be resolved in the session. | That the binary cannot be replaced or the script uses the same session. |

A more reliable diagnostic approach: **gather multiple corroborating pieces of evidence**, record them in the **exact failing context**, and clearly distinguish all assumptions.

## 5. Identifying the Current Bash

If the code is being parsed by Bash, Bash provides built-in variables:

```bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
printf 'BASH=%s\n' "$BASH"
printf 'BASHPID=%s\n' "$BASHPID"
printf 'argv0=%s\n' "$0"
```

- `$BASH_VERSION`: version string of the current Bash.
- `$BASH`: Bash path as managed by the Bash variable, **not a substitute for OS-level executable verification**.
- `$BASHPID`: PID of the Bash process executing the current context according to Bash semantics.
- `$0`: argv0 / invocation name of the shell or script.

These variables are **Bash-specific**. Do not copy them into a POSIX `/bin/sh` script and expect them to have the same meaning when `/bin/sh` is dash or BusyBox ash.

### 5.1. `BASH_VERSINFO` for Version Checks

Bash provides the `BASH_VERSINFO` array:

```bash
printf 'major=%s minor=%s patch=%s\n' \
  "${BASH_VERSINFO[0]}" \
  "${BASH_VERSINFO[1]}" \
  "${BASH_VERSINFO[2]}"
```

When a script requires a feature introduced in a certain Bash version, check the **actual feature/version** instead of just parsing the `bash --version` string.

### 5.2. `bash --version` Is Useful but Insufficient

```sh
bash --version
```

This command may spawn **a new Bash process** using the calling shell's command lookup. If a script executes via `#!/bin/sh`, information about a binary named `bash` in PATH does not prove the script uses Bash.

A system can have multiple Bash versions installed, such as the system version and a version provided by a package manager. Diagnostics must record the **absolute executable path** and the context that selected that version.

## 6. `$BASHPID`, `$$`, and Subshells

In Bash, the difference can be observed with an informational-only example:

```bash
printf 'parent: $$=%s BASHPID=%s\n' "$$" "$BASHPID"

(
    printf 'subshell: $$=%s BASHPID=%s\n' "$$" "$BASHPID"
)
```

In Bash, `$$` inside a subshell can still represent the PID of the original shell per Bash-defined behavior, whereas `$BASHPID` reflects the PID of the Bash process running that part.

### 6.1. Why Does This Matter?

If you diagnose with:

```bash
ps -p "$$" -o args=
```

inside a subshell, you may be observing the **root shell**, not the process executing the subshell body as you assumed.

### 6.2. Command Substitution and Pipelines Have Separate Process Semantics

```bash
result=$(printf 'hello')
```

Command substitution can create a different execution context, and Bash has optimizations/options affecting subshell behavior in pipelines. Do not infer the entire PID tree from `$$` at a single location.

To manage real processes, use handles/PIDs provided by the shell immediately upon spawning (`$!` for a background child in the appropriate context) and verify ownership; do not send signals to PIDs collected from old diagnostic logs.

## 7. Inspecting a Process's Executable on Linux

Linux provides procfs such as `/proc`, with varying namespaces/permissions. A useful observation once the right PID is identified:

```sh
# Only inspect the demo session's own process on Linux with procfs.
readlink "/proc/$$/exe"
```

You can also use:

```sh
ps -p "$$" -o pid=,ppid=,comm=,args=
```

### 7.1. Limitations

- `/proc` is not a universal POSIX feature; macOS and Windows do not have the same interface.
- Containers may mount procfs differently or restrict inspection permissions.
- The symlink `/proc/<pid>/exe` gives information about the executable associated with the process; it **does not tell you which startup files** were loaded.
- If inside a Bash subshell, choose the right PID; do not assume `$$` is the subshell's PID.
- A process may have called `exec`, been killed, or had its executable on disk replaced/deleted.
- Do not inspect other processes without permission or a clear reason.

### 7.2. `readlink -f` and `realpath` Are Not Completely Portable

GNU `readlink -f` is convenient on Linux, but BSD/macOS have differences in options and command availability. In cross-platform diagnostics, separate the **concept of resolving a symlink** from the **syntax of a specific utility**.

## 8. Identifying POSIX `/bin/sh`: Do Not Assume It Is Bash

A script file with the shebang:

```sh
#!/bin/sh
```

only asks the OS to look for the interpreter at `/bin/sh` when the system handles the shebang. On different systems, `/bin/sh` can be:

- `dash` on many Debian/Ubuntu releases.
- `bash` in `sh` compatibility mode on some systems.
- `ash`/BusyBox in minimal images.
- Another POSIX shell implementation.

### 8.1. Available Syntax Matters More Than the Name

A POSIX shell is not guaranteed to have:

```bash
# Bash-only, DO NOT use in scripts requiring POSIX sh:
# [[ -f "$file" ]]
# array=(a b)
# source ./helpers.sh
# shopt -q login_shell
```

In POSIX `sh`, use syntax according to the corresponding standard, such as `test`/`[ ]` and the dot command `.` when appropriate. `source` is a common builtin in Bash/zsh, but it is **not the standard POSIX name for the dot command**.

### 8.2. Why Are `bash script.sh` and `sh script.sh` Different?

The command:

```sh
bash script.sh
```

explicitly asks the Bash binary (searched via PATH) to open the file. The command:

```sh
sh script.sh
```

asks for a shell named `sh`. **The shebang in `script.sh` does not control the interpreter** when you explicitly invoke an interpreter this way.

### 8.3. Verifying `/bin/sh` Without Modifying the System

On Linux/Unix-like systems:

```sh
ls -l /bin/sh
```

If the path is a symlink, you can see its target. However, the target may itself be another symlink, the file on disk may change, and a running process may be a different version. **Inspecting the `/bin/sh` file does not replace observing the actual process.**

## 9. zsh, fish, and Shells That Do Not Follow Bash Semantics

If the current shell is zsh, you can use zsh's own version variable:

```zsh
print -r -- "$ZSH_VERSION"
```

In a zsh session, `ZSH_VERSION` is a stronger indicator than just checking `$SHELL`.

With fish, familiar commands might be:

```fish
fish --version
status is-interactive
status is-login
```

The two `status` subcommands are executed inside **fish** to query the current fish mode. They are not Bash, PowerShell, or POSIX `sh` syntax.

### 9.1. Do Not Copy Syntax Across Shells

| Intent | Bash/POSIX-like | PowerShell | fish |
| --- | --- | --- | --- |
| Read environment variable | `$PATH` | `$env:PATH` | `$PATH` with fish type/list semantics. |
| Conditional | `if ...; then ...; fi` | `if (...) { ... }` | `if ...; ...; end` |
| Last status | `$?` in applicable shells | `$?`, `$LASTEXITCODE` by command type | `$status` |
| Command lookup | `command -v`, `type` depending on shell | `Get-Command` | `type`, `command` per fish semantics. |
| Current shell version | `$BASH_VERSION` in Bash | `$PSVersionTable` | `$version`/`fish --version` per fish. |

Reading a `.sh` file with fish or PowerShell does not mean it is parsed according to POSIX shell rules. You must identify the **file's interpreter**.

## 10. Shell Mode Is Part of the Execution Contract

Two sessions with the same executable/version can load different files and accept different behaviors because of mode.

Commonly independent axes:

- **Interactive vs non-interactive:** is there a shell prompt/interactive loop based on the invocation?
- **Login vs non-login:** is the session marked as login, triggering corresponding startup rules?
- **Command string vs script file vs stdin:** `-c`, file, or standard input?
- **Language compatibility mode:** Bash invoked as `sh`, POSIX mode, compatibility options?
- **Terminal/TTY presence:** are stdin/stdout/stderr attached to a TTY, PTY, pipe, or file?
- **Privilege/identity:** user/group, restricted shell, container namespace?
- **Profiles/RC loading:** disabled by flags/env/host config?

**Having a TTY does not absolutely determine whether a shell has the interactive flag**, and **interactive is not synonymous with login**.

## 11. Bash: Checking Interactive Mode with `$-`

In Bash and many POSIX-like shells, `$-` contains the current option flags. Bash sets the letter `i` when in interactive mode.

```bash
case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac
```

This checks the **current Bash shell** instead of inferring from `$PS1` or the presence of a terminal.

### 11.1. `$PS1` Is Not a Reliable Detector

A script can set `PS1` itself; an interactive shell can use a custom prompt. The environment passed by a parent can also cause `PS1` to exist in another context.

Distinguish **shell mode** from the **prompt string**.

### 11.2. TTY Is a Different Question

In Bash or POSIX `sh`:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

`[ -t 0 ]` checks whether FD 0 is attached to a terminal on supported systems. A shell can be forced interactive with `-i` while stdin is not connected to a TTY; it may show warnings or behave differently when job control is inactive.

### 11.3. Be Careful with `tty` and Job Control

`tty` prints the terminal name or reports no TTY depending on the implementation. A CI job with a pseudo-terminal is not necessarily a login shell. A remote command over SSH may or may not have a PTY, depending on `ssh -t` and server policy.

## 12. Bash: Verifying a Login Shell

In Bash, the direct way is:

```bash
if shopt -q login_shell; then
    printf 'login=yes\n'
else
    printf 'login=no\n'
fi
```

`shopt` is a Bash builtin; **do not use this in POSIX `sh`**.

### 12.1. A Leading `-` in `$0` Is an Indicator, Not the Only Proof

By convention, a login shell may have an argv0 starting with `-`, such as `-bash`. However, Bash also supports `--login`/`-l` depending on invocation, and argv0 can be modified by a launcher.

If you are already certain you are in Bash, `shopt -q login_shell` reflects the runtime mode more specifically than just looking at `$0`.

### 12.2. Login Does Not Necessarily Mean Interactive

A launcher can request **login semantics** while running a command string non-interactively. Therefore, both of the following statements are wrong:

- "Login mode means a prompt will definitely appear."
- "No TTY means login startup files are definitely not read."

When diagnosing, record **both flags** rather than inferring one from the other.

## 13. Bash: `-c`, `-i`, `-l`, `--noprofile`, `--norc`

| Invocation | Main Meaning | What Not to Infer |
| --- | --- | --- |
| `bash -c '...'` | Runs a command string with Bash. | Not automatically interactive/login. |
| `bash script.sh` | Bash reads the script file's contents. | The shebang in the file does not change the chosen interpreter. |
| `bash -i` | Requests interactive mode. | Does not mean a valid TTY exists. |
| `bash -l` or `bash --login` | Requests login mode. | Not automatically interactive. |
| `bash --noprofile` | Skips reading login profile files per option. | Does not clear all environment variables. |
| `bash --norc` | Skips reading `.bashrc` in interactive mode per option. | Does not prove `BASH_ENV` is disabled. |
| `bash --posix` | Requests POSIX mode with certain semantic changes. | Does not mean all Bash extensions disappear. |

Actual Bash options also have parsing rules and interactions between modes. A command supported on one Bash version may differ on a shell named `sh`.

### 13.1. `bash --version` Creates Another Process

When running:

```bash
bash --version
```

you typically launch a **new** Bash process to print the version; if PATH contains another Bash version, the info does not represent the parent Bash. Inside a Bash session, use `$BASH_VERSION` to verify the current session runtime.

### 13.2. Record the Launcher's `argv` When Possible

When an application/scheduler invokes a shell, the `Executable + argv` configuration is a primary source of evidence:

```text
Executable = /bin/bash
Arguments  = ["--noprofile", "--norc", "-c", "..."]
```

Relying solely on the result of `echo $SHELL` inside the script does not reflect these flags.

## 14. Bash Startup Files Table

Below is the **common model**; it does not cover every distro, `bash` invoked as `sh`, SSH remote shell special cases, or POSIX mode.

| Bash Session Type | Files/Sources Bash Typically Checks |
| --- | --- |
| Interactive login Bash | `/etc/profile` and the first existing user file among `~/.bash_profile`, `~/.bash_login`, `~/.profile`, unless altered by flags/policy. |
| Interactive non-login Bash | `~/.bashrc`, along with system-wide hooks depending on the distro. |
| Non-interactive Bash | Typically checks `BASH_ENV` if set; does not read `~/.bashrc` by default. |
| Bash invoked as `sh` | Startup and POSIX compatibility rules differ; check the exact mode/implementation. |
| Bash with `--noprofile` | Skips login profile files per option. |
| Bash with `--norc` | Skips interactive `.bashrc` per option. |

### 14.1. `.bash_profile` Can Source `.bashrc` Itself

A login file can contain logic equivalent to:

```bash
# Illustrative only, DO NOT edit real files.
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

In that case, an interactive login Bash can indirectly execute code in `.bashrc`. You cannot say "a login shell only reads `.bash_profile`, never `.bashrc`."

### 14.2. `BASH_ENV` for Non-Interactive Shells

A non-interactive Bash session can load a file specified by the `BASH_ENV` environment variable according to Bash rules.

```text
Parent environment: BASH_ENV=/some/path/automation-init.sh
Launcher: bash -c '...'
```

Code in that file can run before the command string. Do not assume `--noprofile --norc` has disabled all startup sources: you must examine the **inherited environment** and how Bash actually initializes.

### 14.3. Startup Code Is Code, Not Data

A profile can change PATH, aliases/functions, print to stdout, or run programs. Do not `source` an untrusted user's profile just to make a job "like a terminal." Instead, declare environment dependencies explicitly.

## 15. Bash Experiment Printing Only Two Mode Flags

Once **you are sure this is Bash** and want to diagnose inside the running session:

```bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
printf 'argv0=%s\n' "$0"

case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac

if shopt -q login_shell; then
    printf 'login=yes\n'
else
    printf 'login=no\n'
fi

if [ -t 0 ]; then
    printf 'stdin_tty=yes\n'
else
    printf 'stdin_tty=no\n'
fi
```

**Results must be read separately:**

- `interactive=yes` refers to Bash mode.
- `login=yes` refers to login mode.
- `stdin_tty=yes` refers to FD 0.
- `BASH_VERSION` refers to the runtime engine.
- `argv0` refers to how the invocation is presented in the shell.

Do not infer one field from another. For example, `bash -i -c ...` can be interactive even if stdin is not attached to a terminal.

### 15.1. Do Not Execute Bash Snippets Under `sh` When the Interpreter Is Unknown

`shopt` and `$BASH_VERSION` are not guaranteed in POSIX `sh`. If debugging a "bad substitution" issue, first use simple POSIX commands to capture `argv0`, `ps`, or check the shebang, and only then run a Bash-specific probe inside Bash.

## 16. Bash Experiment: Spawning a Non-Interactive Child Without Profiles

On a Linux or macOS machine where the **exact Bash executable has been verified**, a harmless test can invoke:

```bash
bash --noprofile --norc -c '
  printf "child version=%s\n" "$BASH_VERSION"
  case $- in
    *i*) printf "interactive=yes\n" ;;
    *)   printf "interactive=no\n" ;;
  esac
  if shopt -q login_shell; then
    printf "login=yes\n"
  else
    printf "login=no\n"
  fi
'
```

This is a normal non-interactive Bash child; however, **`BASH_ENV` can be inherited from the parent**. If you need to test a clean baseline environment, the experiment operator should **unset this startup variable before spawning**, rather than sourcing an unknown profile.

### 16.1. Test Session with a Minimal Environment

On a Linux test environment with `/usr/bin/env` and `/bin/bash`:

```sh
# Only for test environments that have these executables.
# /usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin \
#   /bin/bash --noprofile --norc -c 'printf "%s\n" "$BASH_VERSION"'
```

The commented lines intentionally **do not assert** that the paths exist on every distro/macOS. In a suitable test environment, `env -i` strips most inherited variables, including `BASH_ENV`. It **does not** change the account UID, filesystem trust, working directory, or OS policy.

### 16.2. Note for CI

Do not print the entire `env` or secrets just to compare environments. Only log the **necessary redacted fields**, and create a test runner without deploy secrets.

## 17. POSIX Interactive Mode and Uneven Login Semantics

POSIX shells have their own interactive mode and startup rules; with `dash`/BusyBox ash, **there is no portable `shopt login_shell`**.

A safe general experiment:

```sh
printf 'argv0=%s\n' "$0"

case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac

if [ -t 0 ]; then
    printf 'stdin_tty=yes\n'
else
    printf 'stdin_tty=no\n'
fi
```

To determine the login behavior of a specific `sh`, you must know the **implementation** and launcher invocation, rather than relying on a Bash-only built-in.

### 17.1. The `ENV` Variable

In some POSIX-like interactive shell configurations, `ENV` can specify a startup file. How it applies depends on the implementation and mode. `ENV` cannot be completely equated with Bash's `BASH_ENV`.

### 17.2. `"bad substitution"` Syntax Error Is a Clue, Not Proof

The `bad substitution` message may occur because a script contains Bash/Zsh extension syntax but is run through `sh`, such as an unsupported parameter expansion form. However, it can also be caused by quoting mistakes or malformed variables. Collect the **file, failing line, actual interpreter, and mode**, rather than randomly fixing it by changing every `sh` to `bash`.

## 18. zsh: Verifying Mode and Startup Order

In zsh, the `ZSH_VERSION` variable indicates the zsh runtime. Startup files typically include:

| zsh Mode | Files Commonly Checked |
| --- | --- |
| Many zsh invocations | System/user `.zshenv` per rules and configuration. |
| Login zsh | `.zprofile` and `.zlogin` at their respective stages. |
| Interactive zsh | `.zshrc`. |
| Non-interactive zsh | Not equivalent by default to an interactive `.zshrc`. |

System-level files and the `ZDOTDIR` variable can change the paths or order; `zsh -f` affects startup processing but should not be treated as a sandbox against all system-level configs.

### 18.1. Querying the Current Session Directly

In zsh:

```zsh
print -r -- "ZSH_VERSION=$ZSH_VERSION"

if [[ -o interactive ]]; then
  print -r -- 'interactive=yes'
else
  print -r -- 'interactive=no'
fi

if [[ -o login ]]; then
  print -r -- 'login=yes'
else
  print -r -- 'login=no'
fi
```

The `[[ -o ... ]]` syntax above is **zsh-specific in this example**; do not put it into a POSIX `sh` script without testing.

### 18.2. macOS Default Shell Does Not Dictate Every Script

A macOS user may have zsh as their interactive shell, yet a `#!/bin/sh` script is still parsed by `/bin/sh`; an IDE task may invoke `bash -c`. You must inspect the specific shebang/launcher.

## 19. fish: Querying Mode with Its Own Builtins

In fish (if installed):

```fish
echo "fish version: $version"
status is-interactive
echo "interactive check status: $status"
status is-login
echo "login check status: $status"
```

`status is-interactive`/`status is-login` return status per fish semantics, suitable for use in fish's `if`:

```fish
if status is-interactive
    echo interactive
else
    echo non-interactive
end
```

### 19.1. Do Not Use Bash Tests to Diagnose fish

Fish does not implement POSIX shell syntax such as `if [ ... ]; then` and has no `$BASH_VERSION`. In a fish terminal, running `bash -c ...` still creates an independent Bash child; the result of the Bash child **does not tell you whether the parent fish is interactive or login**.

## 20. Windows: CMD Has No Login Shell Model Like Bash

CMD is the Windows command interpreter; you need to verify the command processor, `/C`, `/K`, `/D` invocation, arguments, and environment, rather than applying Bash's `login_shell`.

### 20.1. Some Diagnostics in CMD

```bat
@echo off
echo COMSPEC=%ComSpec%
echo CMDLINE=%CMDCMDLINE%
echo CURRENT_DIR=%CD%
ver
```

- `%ComSpec%` is usually an environment variable pointing to the command processor, but it can be set by a parent/launcher.
- `%CMDCMDLINE%` is a dynamic variable provided by CMD in appropriate contexts, representing the command line used to initialize the process.
- `%CD%` is the current working directory.
- `ver` mainly reports the **Windows OS version**, **not a separate build of `cmd.exe`**.

### 20.2. CMD Command-Line Options

| Option | Common Purpose |
| --- | --- |
| `/C` | Executes the command and then terminates the CMD process. |
| `/K` | Executes the command but keeps the CMD session open. |
| `/D` | Disables execution of AutoRun registry commands upon CMD startup. |
| `/Q` | Controls echo according to CMD rules. |
| `/E:ON` / `/E:OFF` | Controls command extensions. |
| `/V:ON` / `/V:OFF` | Controls delayed environment expansion. |

Illustrative example just to recognize configuration:

```bat
rem Does not modify registry/profile:
rem cmd.exe /D /C "echo child command completed"
```

`/D` **does not clear PATH, AutoRun of other software, or the environment passed by the parent**.

### 20.3. `%ComSpec%` Is Not Enough to Confirm the Actual Process

If a Windows job is invoked through PowerShell or another app, `%ComSpec%` may exist in the environment even though the current command **is not parsed by CMD at all**. To confirm CMD, inspect the launcher action/parent process and test a CMD builtin in the exact command context.

## 21. PowerShell: Engine, Edition, and OS

For PowerShell, the standard set of information in the **currently running session**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable
$PSHOME
```

- `$PSVersionTable.PSVersion`: PowerShell engine/runtime version.
- `$PSVersionTable.PSEdition`: edition, such as `Desktop` or `Core` depending on version.
- `$PSHOME`: engine directory, **not the user's home directory**.
- `$HOME`: PowerShell variable for the user's home directory.

### 21.1. Windows PowerShell 5.1 and PowerShell 7+ Have Different Executables

| Type | Common Executable | Platform |
| --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | Windows. |
| PowerShell 7+ | `pwsh.exe` on Windows, `pwsh` on Unix-like | Windows/Linux/macOS on supported versions. |

Installing `pwsh` does not automatically replace `powershell.exe` in Task Scheduler, shortcuts, or old Windows Terminal profiles.

### 21.2. How to Verify the Platform in PowerShell 7+

```powershell
$IsWindows
$IsLinux
$IsMacOS
[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
```

`$IsWindows`, `$IsLinux`, and `$IsMacOS` **are not standard automatic variables in Windows PowerShell 5.1**. If 5.1 support is needed, you must branch deliberately by engine/version.

### 21.3. Current Session Engine Differs from Binaries Found in PATH

In PowerShell:

```powershell
Get-Command pwsh -All -ErrorAction SilentlyContinue
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
```

The results can show binaries **that can be found** from the current session, but they do not replace `$PSVersionTable` for knowing which version is parsing the script.

## 22. PowerShell `$Host` Differs from Engine Version

The PowerShell host abstraction reflects the host application providing the UI and runspace context.

```powershell
$Host.Name
$Host.Version
$PSVersionTable.PSVersion
```

`$Host.Version` should not be used as a substitute for `$PSVersionTable.PSVersion`; they can represent **two different components**.

For example, a personal terminal, IDE-integrated console, remoting endpoint, and hosted runspace can provide different host names/UI capabilities even when using the same engine.

### 22.1. `$PID` and Process Details

In PowerShell:

```powershell
$PID
Get-Process -Id $PID |
    Select-Object Id, ProcessName, Path
```

The `Path` output may be missing/inaccessible in certain OS/permission contexts. It helps inspect the **running process**, whereas `$PSVersionTable` describes the **engine runtime**.

### 22.2. `$PSCommandPath` and `$PSScriptRoot`

Inside a script file:

```powershell
$PSCommandPath
$PSScriptRoot
Get-Location
```

- `$PSCommandPath`: path of the current script in supported contexts.
- `$PSScriptRoot`: directory containing the script.
- `Get-Location`: working directory of the session.

Do not confuse the directory containing the script with CWD. In an interactive console, script-specific variables may be empty.

## 23. PowerShell: `-File`, `-Command`, `-NoProfile`, `-NonInteractive`

| Flag | Meaning | What Not to Infer |
| --- | --- | --- |
| `-File` | Tells the engine to run a script file. | Does not automatically verify module/tool dependencies. |
| `-Command` | Parses and runs command text using the PowerShell parser. | Does not mean bash-like quoting across all callers. |
| `-NoProfile` | Does not load PowerShell profile scripts per host semantics. | Does not clear inherited environment or modules the script imports itself. |
| `-NonInteractive` | Used for contexts not requiring prompts/interaction. | Not a sandbox restricting filesystem/network. |
| `-NoLogo` | Suppresses the banner in supported contexts. | Does not automatically eliminate all startup output. |
| `-ExecutionPolicy` | Applies policy for the appropriate Windows/session context. | Not a guarantee of trusted code or a cross-platform policy. |

With PowerShell 7+ installed and a trusted command path:

```powershell
# Illustrates invocation only, do not run a dummy script:
# pwsh -NoProfile -NonInteractive -File './job.ps1'
```

If a script requires PS7, calling Windows `powershell.exe` 5.1 is not equivalent.

### 23.1. `-Command` Adds Another Parser Boundary

If the parent is CMD, Bash, or a programmatic API, the command string is **interpreted/quoted by the parent** and then **re-parsed by PowerShell**. This differs from invoking a script file with separate arguments.

Avoid concatenating untrusted input into `-Command` or `Invoke-Expression`. Use `-File` and a clearly designed argument list whenever possible.

### 23.2. Cannot Infer PowerShell Interactivity Solely from `$Host.Name`

PowerShell has no simple interactive detector completely equivalent to Bash `$-` letter `i`. The presence of a host UI or `$Host.Name` does not prove it is safe to prompt the user in a scheduler.

To verify a non-interactive invocation, inspect the **launcher arguments, host configuration, and input/output types**, then test code paths requiring interaction in an unattended environment via a separate procedure. Do not run `Read-Host` in production CI just to see if it prompts: it can hang the job.

## 24. PowerShell Profile: Know the Right File and Host

PowerShell has profile scopes such as Current User/All Users and Current Host/All Hosts. In a session:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
```

Profile paths can differ between **Windows PowerShell 5.1 and PowerShell 7**, and between ConsoleHost/VS Code/other hosts. A file not existing is also normal.

### 24.1. Do Not Read/Copy Profiles Just Because a Script Lacks PATH

A profile can modify aliases/functions, PATH, module imports, or print output; relying on personal profiles makes automation hard to reproduce.

When using `-NoProfile`, actively configure environment/job dependencies rather than sourcing the entire profile to replicate a developer machine.

### 24.2. Checking the Profile Path Does Not Mean the Profile Was Executed

`Test-Path $PROFILE` only tells you whether the file exists. You cannot infer that the profile was loaded without knowing the host, flags, launcher, and dot-sources/imports.

During an investigation, compare sessions **configured deliberately** and capture the startup timeline; do not edit shared profile files just to add logging.

### 24.3. Profile Security

A profile script can execute code before the prompt; therefore, verify the owner/permissions/trust of a profile before letting a privileged account or CI agent load it. `-NoProfile` only reduces one source of auto-loaded code and does not replace least privilege.

## 25. CMD AutoRun and How It Differs from a PowerShell Profile

CMD can execute startup commands from the registry `Command Processor\AutoRun` in applicable invocations. The `/D` option prevents AutoRun processing for that CMD process.

PowerShell profiles are a **separate mechanism**. A PowerShell job can be invoked by CMD, so CMD AutoRun can run **before the PowerShell process is created** if the launcher uses CMD with AutoRun.

```text
Task Scheduler / CI launcher
          |
          +-- cmd.exe (may use AutoRun per config)
                    |
                    +-- pwsh.exe -NoProfile -File job.ps1
```

`pwsh -NoProfile` does not turn back time to undo code that the parent CMD already ran. When diagnosing, inspect the **entire chain**, not just the final process.

## 26. Identifying the Launcher by Process Tree, Not Just One PID

Common diagram:

```mermaid
flowchart TD
    A["CI Runner / Scheduler / SSHD"] --> B["Shell wrapper"]
    B --> C["Script interpreter"]
    C --> D["Native tool"]
```

The same final command can be executed after multiple parser and environment layers:

```text
CI runner -> /bin/bash -e -c '...'
Terminal -> zsh -> bash script.sh
Task Scheduler -> cmd.exe /D /C -> pwsh -File
SSH server -> user shell -c -> script
Container runtime -> /bin/sh -c -> app
```

### 26.1. Signals to Collect at Each Edge

- Executable path, arguments, and working directory.
- User/group/security token.
- Inherited environment, especially `PATH`, `BASH_ENV`, `PSModulePath`.
- Signals/TTY/console handles.
- Profile/startup files loaded per mode.
- Exit status and stdout/stderr ownership.

### 26.2. Limitations of `ps -p "$PPID"`

In Bash/POSIX-like shells, `$PPID` can indicate the parent per shell semantics, but the parent process may have exited/reparented, or a PID namespace can alter observation. Do not use a single parent PID snapshot to assert the entire launch history.

## 27. SSH: Login Session Differs from Remote Command

A user can run:

```text
ssh remote-host
```

to get a remote interactive session; or:

```text
ssh remote-host 'some-command'
```

to request execution of a remote command. The two forms often differ in PTY, interactive mode, login mode, environment, and startup files.

### 27.1. Do Not Infer Login/Non-Login from the Word SSH

SSH server configuration, account shell, forced commands, `sshd` implementation, PAM, subsystems, and specific policies can alter behavior. Bash also has special cases regarding remote non-interactive shells in specific environments.

Diagnostics must record the **actual remote shell executable/version/mode**, rather than using the local shell's mode to draw conclusions.

### 27.2. Adding Another Quoting Layer

When local Bash calls `ssh host "command with arguments"`, the local shell parses the command string first, and then the remote shell parses it again per SSH server behavior. If the command runs PowerShell from a remote shell, another parser may be added.

Separate code from data, avoid concatenating untrusted input into remote command strings; use appropriate APIs/transports and check remote exit status.

### 27.3. SSH TTY Does Not Prove a Login Shell

`ssh -t` requests pseudo-terminal allocation depending on context; it does not turn every remote command into a login shell or disable startup hooks.

## 28. Cron: Usually Non-Interactive with a Minimal Environment

A cron implementation may invoke commands via a configured shell (often `/bin/sh` if unchanged) and provide a minimal environment set. Thus:

```cron
SHELL=/bin/sh
# A schedule/command line for illustration only, do not install a crontab here.
```

If a script relies on Bash arrays, `[[ ... ]]`, or Bash-specific substitutions while cron uses `/bin/sh`, errors can occur even if the user opens interactive Bash to test.

### 28.1. Items to Verify

- Cron implementation and actual command shell.
- Account running cron.
- `SHELL`, `HOME`, `PATH`, locale/timezone set by cron.
- Actual process CWD.
- Whether the script has a shebang and how it is invoked.
- Whether `BASH_ENV` is passed to Bash children.
- Stdout/stderr logs and exit code.
- Trigger time versus actual script start time.

### 28.2. Do Not "Fix" by Arbitrarily Sourcing `.bashrc`

`.bashrc` may contain interactive code, aliases, prompts, or PATH edited by another user. Use explicit job configuration instead of loading an entire profile just to "make it like a terminal."

## 29. systemd: Services Do Not Necessarily Run Through a Shell

In a typical service unit, `ExecStart` invokes an executable according to systemd's syntax and rules. It **does not by default** parse the whole command with `/bin/sh -c` as someone used to Bash might think.

If a unit has:

```ini
[Service]
ExecStart=/usr/local/bin/worker
```

then there is by default no Bash login, `.bashrc`, or Bash `BASH_ENV` in between.

Only if a unit explicitly calls:

```ini
[Service]
ExecStart=/bin/sh -c 'exec /usr/local/bin/worker'
```

does a shell process appear with its corresponding mode/resolution. Both examples only illustrate syntax and **are not complete units to deploy**.

### 29.1. What to Diagnose

- Exact `ExecStart` command line.
- `User`, `WorkingDirectory`, `Environment`/`EnvironmentFile`.
- Whether the service manager is a system or user instance.
- Whether there is an `ExecStartPre`/wrapper.
- Actual running process and children.
- Journal/logs, exit status, and service type/restart policy.

**Do not edit a real service's systemd unit just to see which shell runs.** Use authorized read-only tools or a separate demo configuration in a test environment.

### 29.2. `EnvironmentFile` Is Not Bash `source`

A systemd `EnvironmentFile` has its own syntax/parsing; it must not be treated as equivalent to running `. file` in Bash. This confusion both creates portability bugs and can turn data into code if the author sources that file manually.

## 30. CI: The Shell Is Chosen by the Job Runner, Not the One You Are Used To

In CI, a `run` step may be executed by a shell selected by the runner with extra options passed, such as setting `-e` or `-o pipefail` depending on the provider/platform.

### 30.1. Same YAML, Different Parser

A Linux job may use Bash, a Windows job PowerShell, a Windows job CMD, and a container job `/bin/sh` because the image lacks Bash. This depends on the provider, action type, and specific `shell:` configuration.

Do not assume expressions like `$VAR`, `$env:VAR`, or `%VAR%` are valid in all CI steps.

### 30.2. Profile and PATH Issues

CI runners may use `--noprofile --norc`, `-NoProfile`, or another wrapper; do not rely on a developer's profile. PATH can change when activating a virtualenv, downloading toolchains, or running actions.

### 30.3. Properly Classifying Errors

| Symptom | Hypothesis to Test |
| --- | --- |
| `bad substitution` | Bash extension script ran under `sh`/another shell. |
| `shopt: not found` | Not Bash or command ran in another subshell. |
| `Get-Command: not found` | Currently in Bash/CMD instead of PowerShell. |
| `pwsh: command not found` | PowerShell 7 is not on the runner's PATH. |
| `powershell.exe` missing | Currently on Unix or a different image. |
| Profile functions missing | CI does not load profiles or different host/edition. |
| File exists but does not execute | Unix execute bit/shebang/permissions, mount options. |
| `no such file or directory` despite file existing | Wrong interpreter path, CRLF shebang, or loader dependency. |

Capture the exact executable/argv/mode before changing toolchains.

## 31. Containers: PID 1, `ENTRYPOINT`, `CMD`, and `docker exec`

In a Linux container:

- Exec-form `ENTRYPOINT` can run the executable directly.
- Shell-form `ENTRYPOINT` typically uses `/bin/sh -c` per common Dockerfile semantics.
- PID 1 inside the container may be a shell, an init helper, or the application.
- `docker exec` creates a **new** process inside the container without altering the main process.

### 31.1. Why `docker exec -it` Does Not Prove the Entrypoint Is Interactive

A diagnostic command entering a container with an interactive shell is **a separate process**. It can load its own startup files and use a different TTY and environment than PID 1.

Therefore:

```text
docker exec -it my-container /bin/bash
```

if successful, only proves that a new Bash can run inside the container; **it does not prove PID 1 was started with Bash**, nor does it confirm the main process's version/mode.

Do not run this command on containers you are not authorized to access just to gather evidence.

### 31.2. Minimal Images Lack a Shell

Distroless/scratch images may not contain `/bin/sh`, Bash, `ps`, or `cat`. Do not solve this by immediately altering the production image; use an authorized debug image/environment with appropriate scope.

### 31.3. PID Namespace and Process Identity

PID 1 inside a container can be a different PID when viewed from the host. If using `--pid=host` or sharing PID namespaces, observations have different semantics. Do not send signals to guessed PIDs or stop containers just to check the mode.

## 32. WSL, Git Bash, MSYS2, and Windows Terminal

On Windows there can be multiple environments that look like Unix shells:

| Environment | Common Shell | What to Verify |
| --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | Desktop engine, host, startup profile. |
| PowerShell 7 on Windows | `pwsh.exe` | Core engine, Windows paths, profile. |
| CMD | `cmd.exe` | `/D`, `/C`, `/K`, AutoRun, PATH/PATHEXT. |
| WSL distribution | Bash/zsh/sh/pwsh **Linux process** | Distro, executable, Linux mounts, startup mode. |
| Git Bash/MSYS2 | Bash in a compatibility runtime on Windows | Path conversion, toolchain, Bash version. |
| Windows Terminal | Terminal UI running one of many shells | UI profile does not prove script interpreter. |

A Bash script running through Git Bash is not equivalent to running inside WSL Linux. A Windows `pwsh.exe` invoked from WSL is still a Windows process, with its own environment/path translation boundaries.

### 32.1. Checking the Right Interpreter When Environments Intersect

If CI or an IDE uses `bash`, ask:

1. Where is `bash` found in the **launcher PATH**?
2. Is Bash a Linux binary in WSL or MSYS/Git Bash on Windows?
3. Does the shell have interactive/login mode?
4. In which environment are `/bin/sh`, `/usr/bin/env`, and filesystem paths interpreted?
5. Do child native tools share the same runtime/OS view?

Do not treat an answer like "the terminal is named Bash" as a complete conclusion.

## 33. Shebang and Invocation: Who Wins When Selecting the Interpreter?

A script whose first line is:

```sh
#!/usr/bin/env bash
```

typically asks the OS launcher via `env` to locate `bash` in `PATH` at runtime on Unix-like systems.

Another script:

```sh
#!/bin/sh
```

requests `/bin/sh` when executed directly by the OS via shebang handling.

### 33.1. Different Ways of Invoking

| Invocation | Who Selects the Interpreter? |
| --- | --- |
| `./script.sh` on Unix | OS/shebang (if file is executable and mount/format permit). |
| `bash script.sh` | The invoked Bash binary; shebang is not used to pick the interpreter. |
| `sh script.sh` | The invoked `sh` binary. |
| `source script.sh` in Bash | **Current Bash** reads/executes the file in the current scope. |
| `. script.sh` in POSIX shell | **Current shell** dot-sources the file per shell semantics. |
| `pwsh -File script.ps1` | The invoked PowerShell engine reads the script. |
| `& ./script.ps1` in PowerShell | PowerShell invocation per engine/provider/policy. |

### 33.2. `#!/usr/bin/env bash` Depends on PATH

If PATH has a fake Bash or an unwanted version at the front, `/usr/bin/env` may pick the wrong binary. This is a tradeoff between portability and executable provenance. In tightly controlled environments, **pinning a trusted interpreter path** per OS/image may be more appropriate.

### 33.3. BOM/CRLF Can Break Unix Shebangs

A first line with a UTF-8 BOM or CRLF can prevent the kernel/interpreter lookup from understanding `#!` or the interpreter name properly, depending on the platform. A `bad interpreter` or `not found` error when the file clearly exists often requires checking the **first line's bytes and line endings**, not just chmod or PATH.

With cross-platform PowerShell 7, UTF-8 without BOM + LF is often helpful for `.ps1` files with shebangs; legacy Windows PowerShell 5.1 has encoding differences that must be tested separately.

## 34. Execute Permission Is Not Shell Mode

On Unix-like systems:

- A file having the execute bit is one condition for the OS to run it directly.
- `bash script.sh` usually only requires Bash to have **read** permission on the file contents.
- `./script.sh` also requires the path/shebang/filesystem mount to allow it.
- An executable file does not guarantee the shell is in login mode.
- A file lacking the execute bit does not cause the Bash runtime to change versions.

On Windows, `.cmd`, `.bat`, `.exe`, and `.ps1` have different invocation/association/policy rules. Do not use `chmod +x` as a portable fix for every platform.

## 35. PATH, Aliases, and Command Hash When Misdiagnosing the Executable

If the job actually uses Bash, check:

```bash
type -a bash
type -a sh
command -v bash
```

These checks help see how the **current** shell resolves command names, but do not prove the interpreter of a previously created process.

### 35.1. Bash Has a Command Hash Table

Bash can remember the paths of previously found executables. When PATH changes or a file moves, the cache can make diagnostics unexpected. `hash` and `hash -r` (Bash builtins) relate to this mechanism in the current session; they **do not fix binaries** or make PATH safe.

### 35.2. PowerShell Has Its Own Resolution Order

```powershell
Get-Command pwsh -All -ErrorAction SilentlyContinue
Get-Command git -All -ErrorAction SilentlyContinue
```

Results may include aliases/functions/cmdlets/applications. Do not confuse a native binary with a function of the same name.

### 35.3. Avoiding Executable Shadowing in CI

A PATH with a repo-local bin or `.` at the front can select an executable controlled by a PR. When a trusted interpreter is needed for a privileged job, use a provisioned and verified binary; do not blindly run `bash` or `pwsh` from an untrusted workspace.

## 36. Mode Can Alter Environment and Output

An interactive shell often has behaviors suited only for human users:

- Printing prompts or welcome/banners.
- Enabling command history, completion, aliases.
- Loading RC/profiles, toolchain shims.
- Having a TTY, job control, or terminal signals.
- Colorizing output.

A non-interactive/automation shell needs:

- Low-noise stdout/stderr with a clear contract.
- Reliable exit status.
- No indefinite `read`, `Read-Host`, or password prompts.
- No loading code from untrusted profiles.
- Explicit PATH, CWD, locale, and dependencies.

### 36.1. Profile Output Can Break JSON Protocols

If a startup wrapper prints:

```text
Welcome to my terminal!
```

before a script outputs JSON, another program reading stdout may fail to parse. The reason lies not in the JSON serializer, but in **startup mode/profile side effects**.

### 36.2. Pipeline Exit Status Varies by Shell

Bash has `pipefail` depending on options; POSIX `sh` does not guarantee it. PowerShell pipelines pass objects with separate error streams; native exit codes require `$LASTEXITCODE`. CMD has `ERRORLEVEL` and its own parser.

Changing shells can make the **same text** return a different exit code, even when the output looks similar.

## 37. Exit Code, Failure, and Trace: Gathering the Right Evidence

In Bash:

```bash
printf 'hello\n'
rc=$?
printf 'last exit status=%s\n' "$rc"
```

In PowerShell:

```powershell
$?
$LASTEXITCODE
```

In CMD:

```bat
echo Hello
echo ERRORLEVEL=%ERRORLEVEL%
```

**Limitations:**

- `$?` in Bash is the status of the most recently completed pipeline/command, overwritten by the next command; capture it immediately if needed.
- `$LASTEXITCODE` in PowerShell is generally for native commands/invocations with corresponding semantics, not the exit status of every cmdlet.
- `%ERRORLEVEL%` in CMD can be affected by expansion timing, especially inside parenthesized blocks; when needed in batch, understand delayed expansion and `if errorlevel`.
- No single exit code carries the exact same meaning across every shell/tool.

### 37.1. Tracing Can Expose Secrets

Bash `set -x`, PowerShell tracing, or debug-level logging can record arguments, environment values, or credential fragments. Do not enable tracing on a production job carrying secrets just to determine version/mode.

It is better to start with a **minimal fingerprint stripped of sensitive data**.

## 38. Minimal, Safe Fingerprint for Bash

When a script is definitely run by Bash, you can add a **read-only** snippet at the start, sending diagnostics to stderr so it does not pollute a stdout protocol:

```bash
printf 'shell=Bash version=%s\n' "$BASH_VERSION" >&2
printf 'pid=%s bashpid=%s\n' "$$" "$BASHPID" >&2
printf 'argv0=%s\n' "$0" >&2

case $- in
    *i*) interactive=yes ;;
    *)   interactive=no ;;
esac

if shopt -q login_shell; then
    login=yes
else
    login=no
fi

printf 'interactive=%s login=%s\n' "$interactive" "$login" >&2
printf 'stdin_tty=%s\n' "$([ -t 0 ] && printf yes || printf no)" >&2
```

### 38.1. Do Not Use the Bash Fingerprint Snippet Under POSIX `sh`

`$BASH_VERSION`, `$BASHPID`, and `shopt` are not portable. If placed in a file with only a `/bin/sh` shebang, the probe may generate extra noisy errors. Use a simplified POSIX probe or explicitly specify the Bash requirement.

### 38.2. Do Not Log Full PATH in Secrets Contexts

PATH is usually less sensitive than credentials, but can still reveal usernames/internal paths. If you need to inspect PATH, report a hash/status of relative entries or log to an appropriately protected system. Never use a full `env` or `printenv` as a public diagnostic in CI with secrets.

## 39. Minimal Fingerprint for PowerShell

In a PowerShell script where the engine is already known:

```powershell
$engine = $PSVersionTable.PSVersion.ToString()
$edition = $PSVersionTable.PSEdition
$hostName = $Host.Name
$processId = $PID
$scriptPath = $PSCommandPath

[pscustomobject]@{
    EngineVersion = $engine
    Edition       = $edition
    HostName      = $hostName
    ProcessId     = $processId
    ScriptPath    = $scriptPath
    CurrentFolder = (Get-Location).Path
} | ConvertTo-Json -Compress
```

**Output data:** does not print arguments/secrets, does not auto-import modules or edit profiles. Results from `$PSVersionTable` in this session are more reliable than invoking `pwsh --version` from another binary on PATH.

### 39.1. There Is No Universal `IsInteractive` for Every Host

PowerShell remoting, the VS Code host, CI runspaces, and custom hosts can have different UIs. If you need to distinguish the ability to prompt a user, design automation **without relying on prompts** and specifically test `-NonInteractive` invocations, rather than inferring from `$Host.UI.RawUI`.

### 39.2. Is stdout Meant for Machine-Readable Data?

If the script is a JSON API/CLI, the fingerprint should go to **stderr or an internal logger**, not mixed as a diagnostic document into stdout where it would break the parser. The sample above prints JSON as a **diagnostic example**, not as a library function to embed in every pipeline.

## 40. Minimal Fingerprint for CMD

A test batch script can print:

```bat
@echo off
echo SHELL=CMD
echo PROCESS_CMDLINE=%CMDCMDLINE%
echo WORKDIR=%CD%
ver
```

If the batch is inside a parenthesized block and uses environment variables modified between commands, you need to understand CMD expansion timing; this is a simple example without blocks.

### 40.1. Security Limitations

`%CMDCMDLINE%` can contain sensitive command arguments. In production CI, **do not log the raw command line to public logs**. When collecting for incident response, use access-controlled logging or log only non-sensitive launcher identifiers/flags.

### 40.2. `ver` Does Not Replace Executable Provenance

`ver` returns Windows version info; it does not prove the shell was launched from a trusted path or that CMD AutoRun did not execute beforehand. Cross-check the launcher, process path, `/D` flags, and environment.

## 41. Diagnosing Differences Between Terminal and Scheduler

Suppose a command runs well in a terminal but fails in cron:

```text
Developer terminal:
    zsh interactive login
       └── bash script.sh

Cron:
    /bin/sh -c 'script.sh'
       └── interpreter determined by shebang or invocation
```

Possible differences include:

1. Cron does not use Bash to parse the command string.
2. Is the script called directly or through `sh`?
3. Cron's PATH lacks the executable or picks a different version.
4. The program needs config loaded via `.zprofile` or `.bashrc`.
5. Home/CWD differs, relative files are not found.
6. The account lacks execute/read permissions.
7. Different locale/encoding causes data parsing errors.
8. Bash `BASH_ENV` is present in only one context.
9. TTY/interactive mode differs.
10. Output/errors are not captured, leading to misdiagnosis.

**Fix by switching the job to a deterministic interpreter and declaring the necessary environment**, rather than sourcing a personal profile and hoping everything matches the terminal.

## 42. Scenario: `bad substitution` on Ubuntu

**Symptom:**

```text
script.sh: Bad substitution
```

The script uses Bash-only syntax, but the job calls:

```text
sh script.sh
```

On systems where `/bin/sh` is dash, the script may fail.

### 42.1. Verification Sequence

1. Confirm the exact command line of the scheduler/CI.
2. Check whether the script has Bash-specific syntax.
3. If the script only needs POSIX sh, fix the syntax to POSIX and test with the appropriate dash/ash.
4. If the script truly requires Bash, invoke a trusted Bash interpreter and specify `#!/usr/bin/env bash` or an explicit path per policy.
5. Check executable/version and PATH.
6. Confirm CI uses the right shell setting, rather than just editing the shebang line in the file while the job still runs `sh file`.

**Do not conclude** that every `bad substitution` is caused by dash; the error text is the starting point of investigation and requires parser evidence.

## 43. Scenario: Script Has a Bash Shebang but Still Runs with `sh`

A file:

```sh
#!/usr/bin/env bash
# ... Bash syntax ...
```

yet the launcher uses:

```text
sh ./job.sh
```

The `sh` interpreter was chosen **explicitly**. The shebang is now just a comment at the top of the file to the shell parser; it is not used by the OS to select Bash.

Fix at the right layer: adjust the launcher to **run the file directly** via shebang when permissions/mount allow, or invoke the **Bash executable** at a trusted path and pass the script path.

## 44. Scenario: PowerShell 7 Is on the Machine, but the Task Still Runs 5.1

**Symptom:** the script uses PS7 syntax, yet Scheduled Task fails even though `pwsh --version` in a terminal shows PS7.

Things to check:

- Does the Task Action invoke `powershell.exe` or `pwsh.exe`?
- What do `Get-Process -Id $PID` and `$PSVersionTable` return **inside the job itself**?
- Do the task user and PATH know about `pwsh`?
- Does the script have an appropriate `#requires -Version`?
- Do modules/assemblies require a specific edition/OS?
- Does the job run `-NoProfile` and miss a dependency from the profile?

Changing the current terminal's PATH **does not automatically fix** the Task Scheduler Action. You must configure the executable/arguments in the task as approved by its owner.

## 45. Scenario: SSH Sees Different PATH Between Login and Remote Command

**Symptom:** opening a terminal over SSH finds `deploy-tool`, but running a one-line remote command does not find it.

Hypotheses:

- Login vs non-login shell.
- Interactive vs non-interactive mode.
- `.profile`/`.bashrc`/`.zshenv` loaded differently.
- `BASH_ENV`/`ENV` or login startup special cases.
- SSH server passes a different environment.
- PATH in the profile is only appended in an interactive branch.
- The shell is invoked as `/bin/sh` instead of Bash.
- The command is run by a separate SSH subsystem.

The solution is to verify the actual remote executable/version/mode and declare PATH/toolchain in the **remote job launcher**, rather than just editing `.bashrc`.

## 46. Scenario: Docker Container Has Bash, but Entrypoint Is `sh`

Dockerfile:

```dockerfile
ENTRYPOINT myapp --serve
```

In a typical Linux Dockerfile, shell form invokes `/bin/sh -c ...`. Someone running `docker exec -it ... bash` and seeing `$BASH_VERSION` does not prove the entrypoint runs Bash.

Steps:

1. View the effective image/container entrypoint config using authorized tools.
2. Determine shell form vs exec form.
3. Observe PID 1, arguments, and executable in the namespace.
4. Check whether the application/script has Bash-only syntax.
5. Fix invocation/exec form or wrapper per operational requirements.
6. Test shutdown signals and exit status if a shell is PID 1.

**Changing the shell can also alter signal forwarding/lifecycle**, not just the parser. Do not modify a production entrypoint just to make one Bash extension work.

## 47. Diagnostic Workflow in Minimal Order

```mermaid
flowchart TD
    A["Start: error occurs only in one context?"] --> B["Record launcher executable + argv + user + cwd"]
    B --> C["Verify actual engine in failing process"]
    C --> D["Verify version and OS"]
    D --> E["Verify interactive/login/command mode"]
    E --> F["Verify startup/profile and environment"]
    F --> G["Verify script interpreter + PATH"]
    G --> H["Reproduce in sandbox with same invocation"]
    H --> I["Compare exit code, stdout/stderr, and side effects"]
    I --> J["Fix at right layer, add regression test to CI"]
```

### 47.1. Do Not Start by Mass-Changing Configurations

Some actions commonly mask the root cause:

- `chmod -R 777` to stop execute errors.
- `export PATH=...` for all users.
- `source ~/.bashrc` from CI.
- Machine-wide `Set-ExecutionPolicy Bypass`.
- `exec bash` in a production service.
- Replacing the system `/bin/sh` symlink.
- Adding `-i` so a script looks interactive.
- Sending SIGKILL to clean up suspected processes.

These actions can create security/operational side effects worse than the original error.

### 47.2. Test the Smallest Possible Hypothesis

If you suspect a Bash-only script is running in dash, first verify the **exact launcher command** and run a child test with the intended interpreter in an isolated environment. There is no need to edit `.profile`, the default shell, or system symlinks.

## 48. Table Distinguishing Easily Misanswered Questions

| Question | Accurate Answer |
| --- | --- |
| Does `$SHELL=/bin/bash` prove you are in Bash? | **No.** Usually inherited/default shell information. |
| Is `bash --version` the parent shell's version? | **Not necessarily.** It may be another Bash found via PATH. |
| If a script has a Bash shebang, will `sh script.sh` use Bash? | **No.** `sh` was specified explicitly. |
| Does having a TTY mean Bash is interactive? | **Not necessarily.** You must check the shell's mode. |
| Is interactive Bash always login? | **No.** Two different axes. |
| Does non-interactive Bash never read startup files? | **No.** Check `BASH_ENV` and invocation specifics. |
| Does `shopt -q login_shell` work for every `/bin/sh`? | **No.** It is a Bash builtin. |
| Does `ps -p $$` inside a Bash subshell always show the subshell? | **No.** `$$` has specific semantics; check `$BASHPID`. |
| Is `$Host.Version` the PowerShell engine version? | **Not by default.** Check `$PSVersionTable.PSVersion`. |
| Does `pwsh -NoProfile` strip all inherited config? | **No.** Scoped only to PowerShell profile loading. |
| Does `cmd /D` clear PATH/AutoRun of all software? | **No.** Only handles CMD AutoRun per option. |
| Does `docker exec ... bash` confirm PID 1 is Bash? | **No.** It is a new process. |
| Does systemd `ExecStart` always go through `/bin/sh -c`? | **No.** A shell appears only if explicitly invoked. |
| Does `ssh -t` turn the remote shell into login mode? | **No general guarantee.** PTY and login mode are two different things. |

## 49. Evidence Collection Checklist

- [ ] Identify OS, container/namespace, and actual host.
- [ ] Do you have the launcher executable path and arguments?
- [ ] Know which process **actually parses** the failing command?
- [ ] Separate terminal emulator, shell, script interpreter, and OS?
- [ ] Avoid using `$SHELL`/`ComSpec` as sole evidence?
- [ ] Check engine version in the **failing session**?
- [ ] Distinguish Bash `$BASH_VERSION` from the `bash --version` command?
- [ ] Know PID/PPID and limitations of process snapshots?
- [ ] In Bash subshells, use `$BASHPID` when appropriate?
- [ ] If `/bin/sh`, identified the implementation?
- [ ] Checked whether script invocation overrides the shebang?
- [ ] Distinguished interactive, login, and TTY?
- [ ] For Bash, checked `case $-` and `shopt -q login_shell`?
- [ ] For zsh, checked its own version/mode?
- [ ] For fish, used `status is-interactive/is-login`?
- [ ] For PowerShell, checked `$PSVersionTable` and `$Host.Name`?
- [ ] For PowerShell jobs, confirmed `powershell.exe` vs `pwsh`?
- [ ] For CMD, confirmed `/C`, `/K`, `/D`, AutoRun context?
- [ ] Know which profile/startup files could be read?
- [ ] Checked `BASH_ENV`/`ENV`/`ZDOTDIR` when relevant?
- [ ] Avoided sourcing/dot-sourcing untrusted configs?
- [ ] Verified scheduler PATH/CWD/user/permissions?
- [ ] Distinguished SSH login, remote command, and remote subsystem?
- [ ] Does systemd `ExecStart` explicitly call a shell?
- [ ] In Docker, distinguished PID 1/ENTRYPOINT from `docker exec`?
- [ ] Checked CRLF/BOM, shebang path, and execute bit?
- [ ] Checked exit code and stdout/stderr in the right shell?
- [ ] Avoided logging secrets/unredacted argv during diagnostics?
- [ ] Reproduced in a test context with an equivalent invocation?
- [ ] Fix modifies only the right layer and has a regression test?

## 50. Practice Exercises

### Exercise A — Separating Terminal and Shell

Someone opens Windows Terminal and says they are using the "Windows Terminal shell." Explain which processes can run inside the tab and how to verify the actual shell/engine.

### Exercise B — `$SHELL` Is Not Enough

A Bash process has `$SHELL=/bin/zsh`. Why is this not a contradiction? Provide two better ways to gather Bash runtime indicators.

### Exercise C — `bash --version` Differs from `$BASH_VERSION`

A job fails due to an old Bash, yet running `bash --version` in a terminal shows a new Bash. List at least four reasons that could lead to this difference.

### Exercise D — `$$` vs `$BASHPID`

Inside a Bash subshell, how can `$$` and `$BASHPID` differ? If you use `ps -p $$`, which process might you be observing?

### Exercise E — What Is POSIX `sh` Really?

On Linux with `/bin/sh -> dash`, an account's login shell is Bash. How should a script with `#!/bin/sh` run directly be parsed? What does calling `bash script.sh` change?

### Exercise F — Bypassed Shebang

A script has `#!/usr/bin/env bash`, and the runner calls `sh ./script.sh`. Why does the shebang not choose the interpreter? Propose the right way to fix the launcher.

### Exercise G — Interactive Flag

Analyze `case $- in *i*) ...` in Bash. Why are `$PS1` or a TTY alone insufficient to determine shell interactive mode?

### Exercise H — Login Shell

Compare `bash -l`, `bash -i`, and `bash -i -l`. Which Bash builtin checks login mode? Can a shell be non-interactive login?

### Exercise I — Bash Startup Matrix

List the startup files typically used for interactive login, interactive non-login, and non-interactive Bash. Why can `.bash_profile` cause `.bashrc` to be read?

### Exercise J — `BASH_ENV`

A CI job calls `bash --noprofile --norc -c '...'` while the parent has `BASH_ENV` pointing into an untrusted workspace. What must be checked? Why are those two flags not a sandbox?

### Exercise K — Clean Environment Bash Experiment

Design a child Bash test that prints version/mode and strips `BASH_ENV` using a launcher/environment allowlist in a sandbox. State the limitation of why a clean environment does not alter UID, PATH trust, and filesystem permissions.

### Exercise L — zsh Modes

In zsh, use `ZSH_VERSION` and option flags to verify version and interactive/login. Why does macOS's default shell being zsh not mean `#!/bin/sh` scripts run zsh?

### Exercise M — fish

In fish, what do `status is-interactive` and `status is-login` report? Why must POSIX `if [ ... ]; then` syntax not be used in a fish script?

### Exercise N — CMD

Distinguish CMD `/C`, `/K`, `/D`, `%ComSpec%`, and `%CMDCMDLINE%`. Why does `ver` not by itself verify that `cmd.exe` comes from a trusted path?

### Exercise O — PowerShell Edition

A Windows machine has `powershell.exe` and `pwsh.exe`. Which version does a script run under if Scheduled Task invokes `powershell.exe`? Which variables/commands inside the job itself record engine version and edition?

### Exercise P — `$Host.Version` vs `$PSVersionTable`

Compare the two values and give an example of why `$Host.Version` should not be treated as the PowerShell language engine version.

### Exercise Q — PowerShell Profile

A script lacks a profile-defined function when run with `-NoProfile`. Why shouldn't you blindly remove `-NoProfile`? How can you declare module/function dependencies more explicitly?

### Exercise R — Non-Interactive PowerShell

Why does `$Host.Name` or being able to call `Get-Host` not prove a job has a human providing input? How do you test a script without relying on `Read-Host` in CI?

### Exercise S — CMD AutoRun and PowerShell

A task launches `cmd.exe` and then runs `pwsh -NoProfile`. If CMD has AutoRun, what may have happened before PowerShell startup? Which CMD option do you need to know for diagnosis?

### Exercise T — SSH Mode

A command finds `deploy-tool` when `ssh host` opens a terminal, but not when running `ssh host deploy-tool`. Explain how login/interactive/PTY/startup/PATH differ and how to verify safely.

### Exercise U — Cron Shell

A crontab has `SHELL=/bin/sh`; the script uses `[[` and Bash arrays. State the cases where the script still runs or fails depending on how it is invoked, and how to fix the invocation.

### Exercise V — systemd Does Not Invoke a Shell by Default

Compare `ExecStart=/usr/local/bin/worker` with `ExecStart=/bin/sh -c ...`. Which line spawns a shell process, and why doesn't it automatically read `.bashrc`?

### Exercise W — Container Debug Shell

A Docker container's PID 1 is `/bin/sh -c app`; you run `docker exec -it ... bash` and see interactive Bash. Why can't you conclude the app started with interactive Bash?

### Exercise X — Shebang and Encoding

A Unix file has the execute bit set, yet `./script.sh` reports interpreter not found. List hypotheses involving CRLF, BOM, interpreter path, `/usr/bin/env`, PATH, and loader.

### Exercise Y — Observation and Security

An engineer wants to enable `set -x`, print `env`, and dump all process arguments to CI logs to see which shell runs. List the secret-exposure risks and design a safer minimal fingerprint.

### Exercise Z — Comprehensive Case Study

A system involves a macOS laptop with zsh, a minimal Linux CI container, and Windows Task Scheduler. The script currently runs fine on the laptop, hits syntax errors in Linux CI, misses modules in Task Scheduler, and sometimes gets a different PATH when invoked over SSH.

Build a runbook that includes:

1. Identifying the **launcher executable and argv** in each environment.
2. Separating default shell, terminal, and script interpreter.
3. Recording engine version from the **actual runtime**.
4. Distinguishing interactive/login/TTY per shell.
5. Identifying Bash/zsh/PowerShell/CMD startup files and flags.
6. Checking `BASH_ENV`, `$PROFILE`, CMD `/D`, and dependency configuration.
7. Checking `PATH`, `PSModulePath`, working directory, and permissions.
8. Verifying shebang/encoding/line endings on Unix.
9. Recording exit status and stderr without leaking credentials.
10. Reproducing in a sandbox with the same invocation.
11. Fixing the right place (CI shell setting, task action, SSH remote command).
12. Adding matrix/regression tests for supported modes.

Explain why **changing the account's default shell**, **sourcing all profiles**, or **elevating privileges for the entire pipeline** are unfounded fixes that can make the system less secure.

**Expected outcome:** learners no longer confuse terminal, default shell, interpreter, and actual process; know how to verify the **Bash/zsh/fish/PowerShell/CMD runtime** along with its version; distinguish login/non-login, interactive/non-interactive, terminal/TTY, `-c`/`-File`, and shebangs; understand Bash startup files and `BASH_ENV`, PowerShell profiles and hosts, and CMD AutoRun; diagnose differences across terminal, SSH, cron, systemd, CI, and containers using minimal safe evidence; and thereby fix bugs at the right layer, in a testable way, while avoiding unnecessary system-wide configuration changes.
