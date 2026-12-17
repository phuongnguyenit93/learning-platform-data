# Why the Same Account Can Receive Different Environments

You log into a server via SSH and run `python3 --version` successfully, yet under that same account, a `cron` job reports that `python3` cannot be found. On your laptop, the `mytool` command works in the IDE terminal but fails when you click the **Run** button. In PowerShell, a module is recognized in a regular window but does not appear in a `pwsh -NoProfile` process. These situations do not necessarily mean that the account or access permissions have changed: **two processes running under the same account can be launched through different paths, inheriting and establishing different environments**.

In the **Startup Configuration** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson connects the shell environment, `PATH`, quoting, paths/CWD, environment variables, script execution, processes, and exit codes. The goal is to explain **where a process's environment comes from, which configuration files are read, when they are not read, and how to diagnose safely**. The focus is on Bash on Unix/Linux and PowerShell on Windows and cross-platform environments; with comparisons to POSIX `sh`, Zsh, SSH, `sudo`, `cron`, CI, containers, and automation runners.

After this lesson, you will be able to:

- Distinguish between **account identity**, **process privileges**, **inherited environment**, **shell configuration**, and **working directory**.
- Explain the differences between **login**, **interactive**, and **non-interactive** shells, especially in Bash.
- Identify which Bash/PowerShell/Zsh startup files may be loaded and the limits of each rule.
- Understand why IDE terminals, SSH, `sudo`, `su`, `cron`, service managers, and CI/CD produce different results.
- Analyze the causes of differences in `PATH`, environment variables, aliases, functions, modules, locale, and program versions.
- Write scripts that depend less on personal terminal state, do not require an interactive profile, and do not print extraneous data to stdout.
- Inspect **the exact failing process** and build diagnostic patterns without leaking sensitive information.

## 1. One Account Does Not Have a "Single Environment"

A user account is an identity used to determine the principal, ownership, and access policies. A **process's environment**, on the other hand, is a set of `KEY=value` variables passed by the operating system and invoking program to the process upon creation, after which the process can modify its own copy.

Imagine:

```text
Same account: alice
      |
      +-- SSH daemon -> login shell -> PATH, locale, profile A
      |
      +-- cron daemon -> /bin/sh -c ... -> minimal PATH and env
      |
      +-- IDE -> integrated terminal -> shell profile B
      |
      +-- IDE -> task runner -> separate interpreter/config
      |
      +-- service manager -> application directly -> env from service unit
```

All of these may use the **same UID/account**, but not the same *process tree*, the same environment source, the same interpreter, or the same CWD.

Distinguish five factors:

| Factor | Question | Example |
| --- | --- | --- |
| Account identity | Under what identity is the process running? | UID, supplementary groups, Windows identity |
| Execution privileges | What is the process permitted to do? | sudo/elevated token, ACL, capabilities |
| Environment | Which variables currently hold what values? | `PATH`, `HOME`, `LANG`, `MYAPP_MODE` |
| Shell state | What has the shell defined specifically for the session? | Aliases, functions, options, unexported variables |
| CWD and descriptors | Where is the process working, and where does it receive input from? | `/srv/app`, stdin is a TTY or pipe |

**CWD is not an environment variable**, even though many programs use the `PWD` variable to reflect it. Privileges are also not identical to whatever string `USER` or `USERNAME` happens to hold.

## 2. A Child Process Receives a Copy of the Parent Environment

In the standard Unix model, a process launches a child process with a specific list of environment variables. Usually this is a copy inherited from the parent process and can be modified via process-creation APIs or command-invoking utilities.

Bash example:

```bash
MESSAGE='shell-only'
export SHARED_MESSAGE='passed to child'

bash -c 'printf "MESSAGE=<%s>\n" "${MESSAGE-unset}"'
bash -c 'printf "SHARED_MESSAGE=<%s>\n" "${SHARED_MESSAGE-unset}"'
```

Output when no other configuration source interferes:

```text
MESSAGE=<unset>
SHARED_MESSAGE=<passed to child>
```

`MESSAGE` is an **unexported shell variable**, so it is not placed in the child process's default environment. `SHARED_MESSAGE` is marked with `export`, so it appears in the child.

Conversely, a child assigning a new variable cannot automatically modify the parent shell's environment:

```bash
export APP_MODE=dev
bash -c 'APP_MODE=prod; export APP_MODE; printf "Child=%s\n" "$APP_MODE"'
printf 'Parent=%s\n' "$APP_MODE"
```

Typically you will see `Child=prod` and `Parent=dev`. This is the fundamental reason why **opening a new window**, **running a child script**, and **sourcing a script into the current shell** produce different results.

## 3. An Environment Snapshot Differs from System-Wide Configuration Data

A process typically receives its environment at **creation time**. When you edit account configuration or environment variables intended for future launched processes, **already-running** processes usually do not update automatically.

Example scenario:

1. Open an IDE or terminal A with the old `PATH`.
2. Install a program and change the user's `PATH` configuration.
3. Open terminal B from a launcher that has received the new environment.
4. Terminal A and child processes of the old IDE may still see the old `PATH`.

This is not a contradiction: each process has its **own lifecycle**. Even a new terminal opened **inside the old IDE** may continue inheriting the old IDE's environment, even though the starting shell might supplement variables using startup files.

Other values such as aliases, shell functions, `shopt` options, or loaded PowerShell modules in one session also do not automatically propagate to another process simply because both processes share the same account.

## 4. Environments Are Formed in Multiple Layers

An actual launch flow may include:

```mermaid
flowchart TD
    A["Operating system / session / service manager"] --> B["Launcher: SSH, IDE, terminal, CI, or cron"]
    B --> C["Select interpreter and initial environment"]
    C --> D["Startup files or profiles allowed to load"]
    D --> E["Script/application configuration"]
    E --> F["Child processes and exported variables"]
    F --> G["Command behavior: PATH, locale, tool version"]
```

**Not every layer always exists.** For example, a service running an executable directly may **not launch a shell**, making `.bashrc` completely irrelevant. A CI runner may invoke `bash --noprofile --norc`, bypassing user configuration; a PowerShell session may use `-NoProfile`.

Which layer overrides which depends on the specific tool and invocation method, not just on the account name.

## 5. Three Critical Questions: Login, Interactive, Which Shell?

Before guessing which startup files are loaded, determine **three independent properties**:

1. **Interpreter:** Bash, POSIX `sh`, Zsh, PowerShell, CMD, or another shell?
2. **Login shell:** was the shell requested to start in login mode?
3. **Interactive shell:** was the shell started for user interaction, or just to run a command/script?

In Bash, four combinations must be distinguished:

| Login? | Interactive? | Intended example |
| --- | --- | --- |
| Yes | Yes | Interactive login shell session |
| Yes | No | `bash -lc 'command'` |
| No | Yes | `bash -ic 'command'` or a terminal configured as non-login |
| No | No | `bash -c 'command'`, `bash ./script.sh` by default |

**Having a terminal does not automatically mean the shell is a login shell.** Conversely, `bash -lc` is a login shell by invocation but does not necessarily take interactive input. These two axes drive the differences in startup files.

## 6. How to Identify the Mode of the Running Bash

In a session that is **actually Bash**:

```bash
printf 'Bash version: %s\n' "${BASH_VERSION-unknown}"
printf 'Flags: <%s>\n' "$-"

case $- in
    *i*) printf 'Interactive=yes\n' ;;
    *)   printf 'Interactive=no\n' ;;
esac

if shopt -q login_shell; then
    printf 'Login=yes\n'
else
    printf 'Login=no\n'
fi
```

In Bash, the character `i` in `$-` indicates **interactive** mode. `shopt -q login_shell` checks the login shell property. `shopt` and `BASH_VERSION` are Bash-specific mechanisms; do not use this snippet as a portable POSIX `sh` program.

Do not rely solely on `$0` having a leading `-` to infer all situations: the value of `$0` also depends on how the shell was invoked and the running script. Nor can you use `$SHELL` to prove that the **current** interpreter is Bash, because `SHELL` usually describes the user's configured login shell and may be inherited unchanged from the parent process.

## 7. Which Startup Files Does a Bash Login Shell Read?

Under standard Bash rules on Unix, when Bash is a **login shell** (unless invocation options instruct it to skip them), it reads:

1. `/etc/profile`, if the file exists and is readable — system-wide shared configuration.
2. **The first existing and readable file** in the order `~/.bash_profile`, `~/.bash_login`, `~/.profile`.

This is a **first-match** selection, not an automatic execution of all three files in the home directory.

| File | Typical role |
| --- | --- |
| `/etc/profile` | Common login shell setup, may source additional system scripts |
| `~/.bash_profile` | User's Bash-specific login configuration |
| `~/.bash_login` | A fallback if `.bash_profile` is not found |
| `~/.profile` | Login configuration shareable across compatible shells |

When an **interactive login Bash** is created, whether it gets the aliases or functions in `~/.bashrc` depends on **whether the chosen login file explicitly loads `~/.bashrc`**.

Common pattern inside `~/.bash_profile`:

```bash
# Example ~/.bash_profile content; do not run directly to modify your machine.
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

This is a **configuration convention**, not Bash automatically reading `.bashrc` in every login shell. The `.profile` file may require portable POSIX syntax if it is used by multiple different shells.

## 8. An Interactive Non-Login Bash Shell Usually Reads `~/.bashrc`

A Bash shell that is **interactive but not a login shell** typically reads `~/.bashrc` at startup, unless disabled by options or special environments.

```bash
# Example effects that may be placed in ~/.bashrc:
alias ll='ls -l'
export EDITOR='vi'
```

Common scenarios:

- A new terminal opens Bash in **non-login interactive** configuration: it sees the `ll` alias.
- A script invokes `bash ./job.sh`: it **does not automatically read `~/.bashrc`** under normal non-interactive rules.
- The user runs `source ~/.bashrc` in the current shell: changes appear in **that session**, and do not automatically apply to other open shells.

Some distributions have shared rc files such as `/etc/bash.bashrc` or `/etc/bashrc`; this is a **distribution/configuration detail**, not a universal path list guaranteed by Bash on every system.

For code used in libraries and CI, avoid relying on aliases or interactive functions located in `~/.bashrc` to provide essential programs.

## 9. Non-Interactive Bash Shells and `BASH_ENV`

Bash running a script or `bash -c '...'` is typically **non-interactive non-login**. It **does not automatically read `~/.bashrc` or `~/.bash_profile`** under normal rules.

However, Bash has the `BASH_ENV` mechanism: when running non-interactive Bash in supported contexts, Bash can open and execute the file specified by this variable before executing the script content.

```bash
# Illustrates an invocation pattern, not an instruction to set BASH_ENV arbitrarily:
BASH_ENV='./shell-setup.bash' bash -c 'printf "Starting\n"'
```

Points to note:

- `BASH_ENV` must point to a trusted file; the file's contents are **executable shell code**, not passive data.
- Bash does not search for the `BASH_ENV` path value via `PATH` the way it searches for programs.
- `BASH_ENV` can cause a **non-interactive script to receive extra functions, variables, or behavior** that you do not anticipate if the environment is controlled externally.
- When Bash is invoked in `sh` mode or other special mechanisms, startup rules may differ.

**Do not use `BASH_ENV` as a way to patch the environment across all of CI without documenting its source, contents, access permissions, and scope of impact.** A file automatically read before running a script is a security risk surface.

## 10. Bash Startup Matrix (Standard Modes)

| Launch method / property | Startup files typically involved | Notes |
| --- | --- | --- |
| Interactive login Bash | `/etc/profile` + first matching user login file | `.bashrc` is only loaded if configuration explicitly invokes it |
| Interactive non-login Bash | `~/.bashrc` | The system may supplement with its own rc file |
| Non-interactive non-login Bash | File specified via `BASH_ENV`, if set | Does not automatically read `.bashrc` under primary rules |
| Non-interactive login Bash | Login startup files, potentially plus effects from related startup mechanisms | `bash -lc 'command'` is not an interactive session |
| Bash with `--noprofile` | Skips login startup files per option | Does not automatically disable `.bashrc` for interactive non-login |
| Bash with `--norc` | Skips `~/.bashrc` per option | Does not automatically disable login profiles |

This is a **directional** matrix, not a description of every possible Bash invocation. Special mechanisms when Bash detects it was invoked by a network shell daemon, Bash running with differing identities, or Bash invoked as `sh` have different exceptions and rules. When precision is needed in production, inspect **process options, version, and actual behavior**, rather than inferring solely from terminal names.

## 11. Bash Invoked as `sh` Is Not Equivalent to Bash Startup Mode

`/bin/sh` on a machine may be Dash, BusyBox `ash`, Bash running under the name `sh`, or another shell. You cannot infer which one solely from the pathname:

```sh
/bin/sh -c 'printf "Hello from sh\n"'
```

When **Bash is invoked under the name `sh`**, it has rules compatible with historical `sh` and POSIX mode. For example, the startup path for login Bash-as-sh typically involves `/etc/profile` and `~/.profile`, rather than the full `.bash_profile`/`.bash_login` chain.

For **interactive Bash-as-sh**, the `ENV` variable may be used with appropriate semantics; non-interactive Bash-as-sh normally does not process startup like non-interactive Bash using `BASH_ENV`.

Therefore:

- Do not write Bashisms like `[[ ... ]]` or arrays into `#!/bin/sh` scripts just because your personal machine happens to use Bash for `sh`.
- Do not assume the `BASH_ENV` variable will apply to every shell executing a script.
- If you actually need Bash, write `#!/usr/bin/env bash` or invoke `bash ...` per project contract and verify interpreter availability.

## 12. `source` and `.` Modify the Current Shell, Not a New Child

In Bash:

```bash
. ./setup.sh
# Or:
source ./setup.sh
```

Both forms read and **execute** the file's contents in the context of the current shell. If the file assigns `export APP_MODE=dev` or defines functions, they can persist in the calling shell after the source command finishes.

Conversely:

```bash
bash ./setup.sh
```

creates a child Bash session; variable changes inside the child do not automatically flow back to the parent shell.

| Action | Does the current shell receive changes? | Primary risk |
| --- | --- | --- |
| `source ./setup.sh` | Yes, per shell variable/setting scope | Runs code and side effects inside the calling session |
| `bash ./setup.sh` | No, except external effects like files/network | May not use shell config as expected |
| `export NAME=value` in current shell | Children created afterward can inherit it | Does not retroactively apply to already-running children |
| Editing `~/.bashrc` | Not applied immediately to old shells | Only affects next load or manual sourcing |

**Do not source a configuration file received from an untrusted source.** This executes arbitrary code with the privileges of the calling shell, rather than safely parsing configuration.

## 13. Aliases and Shell Functions Are Usually Not Process Environment

You might be able to type `ll` in the terminal yet get `command not found` in CI because `ll` is only an alias in the interactive shell:

```bash
alias ll='ls -l'
ll
```

An alias is a **shell syntax mechanism**, not an executable in `PATH` or a `KEY=value` environment variable. Bash does not expand aliases the same way in non-interactive scripts without special configuration such as `expand_aliases`.

Shell functions are also shell state. Bash has a dedicated mechanism for exporting certain functions, but it should not be treated as an API for passing logic between shells or independent programs; passing function bodies through the environment carries its own risks and portability issues.

A script used in CI should call real tools, or define/import functions **explicitly and in a controlled way**:

```bash
#!/usr/bin/env bash

require_program() {
    command -v "$1" >/dev/null 2>&1
}

if ! require_program git; then
    printf 'ERROR: git is not in current PATH\n' >&2
    exit 127
fi

git --version
```

`command -v` checks how the shell resolves a **command name**, without verifying the executable's version, origin, or trustworthiness. If a script requires a specific version, additional checks are needed.

## 14. Zsh on macOS Has a Different Set of Startup Files from Bash

On many modern macOS versions, the default shell for new accounts is **Zsh**, not Bash. Therefore, `~/.bashrc` configuration does not automatically appear in a Zsh session.

Some Zsh startup files:

| User file | Typical timing |
| --- | --- |
| `~/.zshenv` | Zsh may read it on almost all launch types, including non-interactive |
| `~/.zprofile` | Login shell |
| `~/.zshrc` | Interactive shell |
| `~/.zlogin` | Login shell, at a stage after the corresponding login/interactive configs |
| `~/.zlogout` | When a login shell exits under applicable circumstances |

Zsh also has system configuration files; order and behavior are influenced by launch options and Zsh configuration. An important practical point: **do not blindly rename `.bashrc` to `.zshrc` and reuse all syntax as-is**, because each shell has different features and mechanisms.

In particular, `~/.zshenv` has a broad impact scope. Avoid putting banner printing, password prompts, network calls, or time-consuming programs into a file read across many non-interactive Zsh invocations. If a tool needs an environment variable, design the placement to match both the consuming application and the actual launch method, rather than guessing that Zsh always reads `.zprofile`.

## 15. `/etc/environment`, PAM, and Session Configuration Are Not Shell Scripts

Some Linux distributions can set environment variables via **PAM**, a session manager, a display manager, or system login mechanisms before a shell starts. The `/etc/environment` file is often consumed by a component like `pam_env` using its own configuration format; **it should not be treated as a Bash script to `source` directly**.

Illustrative distinction:

```text
USER_CONFIG_DIR=/srv/config
APP_MODE=production
```

That is configuration data format, and it does not prove that the actual system will load that file in every session type. SSH sessions, desktop sessions, cron, and services may go through different PAM/session management chains, or not use the same environment source at all.

System variables can also come from service units, desktop launchers, session management tools, Windows policies, MDM, or software installers. **There is no single file controlling the environment for all processes of an account.**

## 16. Interactive SSH Differs from SSH Running a Remote Command

Two invocations can use the same account and host without opening the same kind of shell:

```bash
ssh user@example-host

ssh user@example-host 'printf "Remote command\n"'
```

The first invocation typically establishes an **interactive/login session** when the remote shell and TTY options allow it. The second invocation requests **remote command execution**, usually non-interactive, and how the remote daemon invokes the shell may differ.

Points to check:

- Is a **PTY** allocated? Does the command use `ssh -t` or `ssh -T`?
- Which login shell does the remote use according to account information?
- With which login/interactive modes is the shell invoked?
- Which environment variables does the server allow forwarding from the client (e.g., `SendEnv`/`AcceptEnv`)?
- Does the remote command invoke `bash -lc` or a separate script?
- Does the startup file check `$-` and skip the interactive-only section?

**Notable exception:** Bash has special behavior when detecting non-interactive startup via certain network shell daemons, and may read `~/.bashrc` under relevant circumstances. Therefore, do not declare absolutely that "an SSH remote command will never read `.bashrc`" or "it always reads it." Inspect the **server, shell, version, and actual command**.

Do not conflate SSH access permissions with `PATH` setup rules. The same user can receive different sets of variables because of the SSH daemon and login/session configuration.

## 17. `sudo` and `su` Can Change the Environment Even When the Username Looks the Same

On Unix/Linux, the following commands serve different purposes:

```bash
sudo -u someuser some-command
sudo -iu someuser
sudo -s
su - someuser
```

These are examples of **invocation semantics**, not requests to execute or alter system privileges. `sudo`/`su` commands may require authentication, need appropriate administrative policies, and be configured differently across machines.

Differences commonly involved:

| Scenario | What may change |
| --- | --- |
| `sudo command` | Target identity/privileges; environment is usually filtered per `sudoers` |
| `sudo -i` | Simulates the target user's login environment, depending on policy |
| `sudo -s` | Runs a shell per `sudo` rules, not identical to `-i` |
| `su - user` | Requests a login shell for the target user |
| `su user` | Switches user without applying the exact same startup as a login shell |

For example, `sudoers` `env_reset` and `secure_path` policies can make `PATH` differ from the caller's terminal. An option like `sudo -E` is not a universal way to preserve all variables, as it still depends on permissive policy.

**Do not use `sudo -E` just "so the script can find the command"** if doing so pulls untrusted environments, libraries, or unintended executables into a high-privilege process. Trusted paths and tools must be configured explicitly.

## 18. `cron` and `at` Do Not Automatically Use Interactive Profiles

Scheduled tasks are typically spawned directly by a service/scheduler, rather than through a user opening a terminal and running a login shell.

A crontab may specify some variables:

```text
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin

15 2 * * * /opt/app/bin/report-job
```

This is an illustrative pattern, not a configuration to install into the machine's crontab. In common `cron` implementations, variables such as `HOME`, `LOGNAME`, and `SHELL` may be set based on user/crontab information, but exact values and inherited environment **vary by implementation**.

Commonly observed differences:

- The user terminal has `~/.local/bin` in `PATH`; cron does not.
- The terminal has the `myreport` alias/function; cron knows nothing about that alias/function.
- The CWD when cron runs differs from the script directory or project directory.
- Cron output has no interactive terminal; a `read` command may hit EOF or hang depending on stdin configuration.
- The scheduler's locale and timezone may differ from the desktop session.

Sustainable solution: **use explicit executable paths, declare the required environment, define CWD/config files, and check exit codes**. Do not force cron to source `~/.bashrc` just to make a one-line command work.

## 19. `systemd` Services and User Services Have Their Own Environments

On Linux systems using `systemd`, a service may run under the target account **without initializing a login/interactive shell for that user**.

Example lines describing a service unit:

```ini
[Service]
User=appuser
WorkingDirectory=/srv/app
Environment=APP_MODE=production
ExecStart=/usr/bin/python3 /srv/app/worker.py
```

This is an **illustrative snippet** of some service properties, not a complete unit file ready to deploy as-is. In this context:

- `User=` sets process identity per unit policy.
- `WorkingDirectory=` sets the CWD.
- `Environment=` sets certain variables.
- `ExecStart=` directly specifies the executable and arguments per unit syntax — **it is not automatically a Bash command with pipelines, globbing, or aliases**.

A user service run via `systemd --user` also receives its environment from the **user manager**, and does not automatically load the `~/.bashrc` of your open terminal. If variables are needed, use configuration mechanisms supported by the service manager and consider how the user manager is updated per deployment design.

Do not put passwords into `Environment=` and treat that as a secure secret storage mechanism. Use secrets/credentials mechanisms appropriate for the service and system.

## 20. CI/CD Does Not Inherit All Personal Terminal Settings

A CI runner may:

1. Set the environment from pipeline configuration, a secret store, and job variables.
2. Choose `/bin/sh`, Bash, PowerShell, or another shell.
3. Run scripts in non-interactive mode, even with flags skipping startup profiles.
4. Set CWD to the workspace/check-out or a runner-chosen directory.
5. Spawn each step in a separate process/shell, depending on the system.

Therefore:

```bash
export REPORT_MODE=debug
```

in **one step** does not always make the next step receive `REPORT_MODE`. Some CI systems provide mechanisms to export variables across steps or jobs via dedicated files/configurations; use the runner's proper API rather than assuming shell state is preserved.

**Do not fix CI failures by copying your `~/.bashrc` or personal profile verbatim into the runner.** This increases hidden dependencies, makes testing harder, and can inadvertently load tokens or interactive commands. Declare dependencies and environments directly within the job/task.

## 21. Containers and Images Create a New "Default Environment"

A container can run with the **same username or same UID** as the host, yet the process environment can still differ:

- The image declares `ENV`, `WORKDIR`, and `USER`.
- The container runtime passes additional environment variables or secrets.
- `ENTRYPOINT`/`CMD` may invoke the executable directly or via a shell.
- Minimal images may lack Bash, Python, or full directories in `PATH`.
- A `~/.bashrc` file on the host does not automatically exist inside the container filesystem.

Two concepts to distinguish:

**Shell form** of certain image instructions may use a shell per container runtime rules; **exec form** passes the executable/arguments explicitly. Do not assume either opens a login shell and reads startup files.

Conceptual Dockerfile example:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=production
WORKDIR /app
CMD ["sh", "-c", "echo \"$APP_MODE\""]
```

This Dockerfile snippet only illustrates environment and CWD sources; the exactness of the image tag/string syntax must be verified before using it to build. The key point is that **image `ENV` and runtime environment** are separate sources from `.bashrc`/`.profile` on the host. When complex logic needs to be passed, prefer an explicit entrypoint script, control the shell actually running, and handle exit codes/signals properly.

## 22. IDE: Integrated Terminal and Run Button Do Not Necessarily Share the Same Process Tree

Inside an IDE, at least three different launch flows may exist:

1. **Integrated terminal:** the IDE creates an interactive shell, which may load `.bashrc`, `.zshrc`, or a PowerShell profile.
2. **Run/Debug configuration:** the IDE launches the interpreter and executable based on project configuration, which may bypass an interactive shell.
3. **Task/build runner:** the IDE runs commands using a shell, CWD, and variable set declared for the task.

Therefore:

```text
Integrated terminal:
  PATH=/home/alice/.local/bin:/usr/bin:/bin

Run configuration:
  PATH=/usr/bin:/bin
```

This is just an illustrative example, but it is enough to show why `mytool` works in the terminal while the Run button cannot find it. Conversely, the IDE might point to a Python interpreter inside a virtual environment, while the terminal is using the system Python.

**The right fix:** select/declare the interpreter, CWD, `PATH`, and environment in the **execution configuration of the task to run**. Do not assume that editing `~/.bashrc` and opening a new terminal tab is enough to change the environment of an already-running IDE process.

## 23. PowerShell Has Profiles at Multiple Scopes

PowerShell has a **profile scripts** system different from Bash. Common scopes:

| Property of `$PROFILE` | Scope |
| --- | --- |
| `AllUsersAllHosts` | All users, all applicable hosts |
| `AllUsersCurrentHost` | All users, current host |
| `CurrentUserAllHosts` | Current user, all applicable hosts |
| `CurrentUserCurrentHost` | Current user, current host |

Existing profiles are evaluated by PowerShell in order from the broadest scope to the most specific scope. **Not all files are guaranteed to exist**, and actual paths differ across Windows PowerShell, PowerShell 7+, OS, and host.

Observe **inside the exact PowerShell experiencing the issue**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PROFILE | Format-List *

$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
```

When used as a string, `$PROFILE` typically points to **CurrentUserCurrentHost**, not every profile. The other properties help locate the remaining scopes.

**PowerShell profiles contain executable code**, not plain text files merely declaring variables. If a profile is modified by an external source, it can run commands, alter `PATH`, load modules, and affect the user's session.

## 24. `pwsh -NoProfile` Explains Many Differences in PowerShell

An interactive terminal with a profile can automatically load modules, functions, custom prompts, and environment variables. However:

```powershell
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'
```

instructs **PowerShell 7+ not to load profile scripts** in this new session. On machines that only have Windows PowerShell, a different executable is `powershell.exe` with its own `-NoProfile` option.

Therefore:

```powershell
Get-Command my-helper

pwsh -NoProfile -Command 'Get-Command my-helper'
```

can yield different results if `my-helper` is a function/alias defined by the interactive session's profile, or if the two sessions have different environments.

However, `-NoProfile` **does not erase the entire environment inherited from the parent process**. If the launcher passed `PATH` or `MYAPP_MODE`, those variables can still exist in the `pwsh -NoProfile` process. Do not confuse "not reading profiles" with "a completely empty environment."

**Windows PowerShell 5.1 and PowerShell 7+ are different runtimes**: engine version, profile paths, module mechanisms, native argument behavior, and OS support can all differ. Both being called "PowerShell" does not make them identical.

## 25. PowerShell: Process, User, and Machine Variables Differ

In PowerShell, the **current process's** environment can be viewed/set via `Env:`:

```powershell
$env:DEMO_MODE = 'from-current-process'
Write-Output $env:DEMO_MODE
```

When a child PowerShell process is created and inherits the environment from its parent:

```powershell
pwsh -NoProfile -Command '$env:DEMO_MODE'
```

it usually receives the `DEMO_MODE` set in the parent process, if the launcher does not intentionally alter it.

On Windows, the system also has the concept of environment variables configured at the **User** and **Machine** scopes, serving as sources for new processes according to session/launcher creation rules. Example .NET API:

```powershell
# Illustrates the API only; DO NOT run to modify persistent settings:
# [Environment]::SetEnvironmentVariable('DEMO_MODE', 'value', 'User')

# Read by target:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
```

Changing values at the User/Machine scope does not automatically update every open process. Existing terminal and IDE windows may need to be **relaunched from an updated environment source**, not just by opening a new tab inside the old launcher process.

At the same time, setting a variable for the current process **does not persist it** in the Windows Registry or user/machine configuration mechanisms; clearly distinguish these two goals.

On Linux/macOS, user/machine environment mechanisms do not map identically to Windows scopes. Do not copy Windows Registry/environment manipulation patterns to Unix and expect the same effect.

## 26. `PSModulePath`, Module Autoload, and `Get-Command`

Under the same account, one PowerShell session finding a command while another does not can be due to:

- Different `PSModulePath` — different directories being searched for modules.
- One session loading modules in its profile while the other uses `-NoProfile`.
- Windows PowerShell 5.1 and PowerShell 7+ having different compatible modules/runtimes.
- The command being a **session function/alias**, not a native program.
- The native program's directory being in one process's `PATH` but absent in the other's.

Inspect:

```powershell
$PSVersionTable.PSVersion
Get-Command -Name git -All -ErrorAction SilentlyContinue
Get-Module
Get-Module -ListAvailable
```

`Get-Command` can return different command types such as function, alias, cmdlet, or application. `Get-Module` lists currently loaded modules, whereas `-ListAvailable` focuses on modules discoverable in module search paths.

Do not use `where` assuming it is always the `where.exe` executable in PowerShell: `where` is also an alias for `Where-Object`. When you need the Windows `where.exe` utility, call its full name, noting that it only resolves **one way of locating executables** rather than replacing `Get-Command`.

## 27. Windows Terminal, VS Code, and UAC Create Sessions with Different Privileges

On Windows, two windows under the **same account** can differ:

- One process runs **elevated** via UAC, while the other does not.
- Parent launchers provide different environment variables.
- Windows Terminal creates tabs from a profile launching `pwsh`, `powershell.exe`, `cmd.exe`, or WSL.
- The IDE chooses its own host, workspace, interpreter, and working directory.
- Process architecture (32-bit/64-bit) can affect module paths, program locations, and filesystem/registry redirection mechanisms.

Administrative privilege **is not just an environment variable**. Processes with the same login name can have different actual access tokens/privileges; conversely, identical `USERNAME` variables do not prove two processes have the same privileges.

Do not solve module-lookup errors or missing `PATH` entries by "running everything as Administrator." First determine whether the error is caused by **command not found**, **missing module**, **wrong CWD**, or **permission denied**.

## 28. WSL Is a Linux Environment, Not Another PowerShell Session

WSL runs Linux processes in an environment with a different filesystem mechanism, `PATH`, user, shell, and startup than the Windows host. One Windows Terminal tab opening `pwsh` and another opening Ubuntu WSL **do not share all variables and paths**, even when operated by the same person.

Illustrative example:

```text
Windows PowerShell: C:\Users\alice\project
WSL Bash:           /home/alice/project
```

In WSL, certain Windows paths may be mounted under `/mnt/c/...`, though exact configuration depends on the distribution and WSL integration settings. When invoking Windows tools from WSL or vice versa, there is also a path-conversion and encoding layer.

If running a script with `bash` in WSL, examine **Linux Bash startup**. If running with `pwsh` on Windows, examine **Windows PowerShell host/profile and environment**. The displayed account name may look the same, but the initialization process is completely different.

## 29. `PATH`: The Same Command Name Can Select Two Different Programs

`PATH` is a list of directories used by the shell/runtime when searching for an executable by name. It is not a list guaranteed to have the same order across every process.

Bash example:

```bash
export PATH="$HOME/.local/bin:/usr/bin:/bin"
command -v python3
type -a python3
```

If `~/.local/bin` contains `python3`, the tool may select a different executable from `/usr/bin/python3`. This explains why an account sees Python version A in a terminal but Python version B in CI.

**Directory order matters greatly.** A command name does not authenticate the location or origin of a program. For administrative commands or operations on sensitive data, a `PATH` with an untrusted directory near the front can create a **command hijacking** risk.

In Bash:

```bash
command -v git
type -a git
git --version
```

`type -a` is a Bash builtin; it can display aliases, functions, builtins, or available executable locations. A shell may remember command-lookup results in a hash table; `hash -r` in Bash can refresh the cache when you have reason to verify lookup after `PATH` changes. However, **do not use cache refreshing to mask an incorrect or untrusted `PATH`**.

## 30. Bash `PATH` and PowerShell Command Resolution Are Not Completely Identical

In PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command git -All -ErrorAction SilentlyContinue
```

PowerShell can find aliases, functions, cmdlets, scripts, or external applications according to the engine's **command precedence** rules; not every result comes from a directory in `PATH`.

Comparison:

| Goal | Bash | PowerShell |
| --- | --- | --- |
| Find the selected command | `command -v tool` | `Get-Command tool` |
| View multiple candidates | `type -a tool` | `Get-Command tool -All` |
| View `PATH` environment | `printf '%s\n' "$PATH"` | `$env:PATH` |
| Check version | `tool --version` if supported by tool | `tool --version` or module/cmdlet info |
| Invoke file in CWD | `./tool` | `.\tool.exe` or appropriate path |

In both shells, the current working directory **should not be assumed to be automatically in `PATH`**. Invoking `./script.sh` or `.\script.ps1` has specific meaning, distinct from typing a bare name.

Do not assume a PowerShell function is an executable found by the OS via `PATH`; when code moves to another process, the function may not exist.

## 31. `LANG`, `LC_*`, Timezone, and Encoding Are Also Part of the Environment

The same user's different processes can have different locales:

```bash
printf 'LANG=<%s>\n' "${LANG-unset}"
printf 'LC_ALL=<%s>\n' "${LC_ALL-unset}"
printf 'TZ=<%s>\n' "${TZ-unset}"
```

Variables such as `LANG`, `LC_CTYPE`, `LC_COLLATE`, `LC_ALL`, and `TZ` can affect:

- How tools classify letters, digits, and whitespace.
- Sort order for strings or filenames.
- Character conversions and localized error messages.
- Date/time formatting and calendar calculations by timezone.
- Whether a script using regex, globs, or Unicode processing produces different results.

`LC_ALL` on many Unix systems takes high precedence over locale categories; available values also depend on locales actually installed on the machine.

A tool processing machine-readable data should define a **specific encoding/schema** rather than assuming the caller terminal's locale. Do not change `LC_ALL=C` system-wide just to fix one sorting command; if needed, set the locale for **that specific invocation** and verify Unicode compatibility.

PowerShell on Windows/Linux/macOS has its own encoding, culture, and console host mechanisms. A UTF-8 output difference does not prove the account changed permissions.

## 32. CWD and Relative Paths Are Often Mistaken for Startup Configuration

Suppose a script reads:

```bash
config='./config/report.json'
```

It typically resolves `./config/report.json` from the process's **current working directory**, not automatically from the directory containing the script.

Example:

```bash
cd /tmp
bash /opt/app/report.sh
```

If `report.sh` contains the path `./config/report.json` and the code does not change CWD, the program looks at `/tmp/config/report.json`.

In Bash:

```bash
printf 'CWD: %s\n' "$PWD"
pwd -P
printf 'Script path: %s\n' "${BASH_SOURCE[0]}"
```

In PowerShell:

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` is normally meaningful when running from a script/module file; in an interactive console it may be empty. `BASH_SOURCE` is a Bash feature, not portable to every `/bin/sh`.

CWD is a per-process state, though commonly reflected by `PWD`; it can differ among IDE Run, cron, SSH, terminals, and services without involving any shell profile.

## 33. Same Account, Yet Privileges, Ulimits, and Terminals Also Differ

Do not narrow all differences down to environment variables. Processes with the same login identity can also differ in:

- **Effective UID, groups, capabilities, or Windows access token**.
- **Resource limits** such as maximum file descriptors, process count, and memory limits.
- **Umask**, which affects default permissions for newly created files/directories on Unix.
- **Controlling terminal**, or whether stdin/out/err is a TTY, pipe, or file.
- **Namespace/container**, mounts, chroot, working directory, and network environment.

Bash example:

```bash
id
umask
ulimit -n
if [[ -t 0 ]]; then
    printf 'stdin is a TTY\n'
else
    printf 'stdin is not a TTY\n'
fi
```

These checks should be run **inside the actual failing task**. Results in a personal terminal do not automatically represent cron or service processes.

If a script needs file access or a network port, do not look only at the `USER` variable. Check the **actual operation result**, because a process may face restrictions from ACLs, SELinux/AppArmor, containers, service sandboxes, or system policies.

## 34. Startup Scripts Should Not Cause Side Effects for Non-Interactive Shells

A widely used `.bashrc`/profile should not automatically:

- Prompt for passwords, confirmation input, or wait on `read` when there is no terminal.
- Print banners, color tables, or greetings to **stdout** of machine-readable commands.
- Make network calls, update packages, or install software on every shell startup.
- Automatically `cd` to a directory without considering the calling runner/application.
- Modify `PATH` with untrusted directories or inadvertently prepend the same directory multiple times.
- Enable shell options/traps that break the behavior of scripts receiving the configuration.

In a Bash `~/.bashrc` file, if you want the **interactive** portion to run only when the shell is truly interactive, a common pattern is:

```bash
# Example snippet in ~/.bashrc; do not add to a machine without reviewing design:
case $- in
    *i*) ;;
    *) return ;;
esac

# Operations intended solely for interactive terminals:
alias ll='ls -l'
```

`return` is appropriate here because `.bashrc` is a file **sourced** by the Bash startup mechanism. Do not copy `return` verbatim to the top level of a directly executed script and expect it to always work.

Putting variables needed by **non-interactive scripts** behind an interactive guard will prevent scripts from receiving those variables. Therefore, separate configuration for applications/runners from prompt, alias, and user-interface configuration.

## 35. Diagnose Inside the Failing Process Itself

When a cron job or CI job cannot find `git`, opening a personal terminal and typing `git --version` **does not answer the question about the job's environment**.

A small diagnostic function for Bash:

```bash
#!/usr/bin/env bash

report_context() {
    printf 'Bash version: <%s>\n' "${BASH_VERSION-unknown}" >&2
    printf 'Interactive: ' >&2
    case $- in
        *i*) printf 'yes\n' >&2 ;;
        *)   printf 'no\n' >&2 ;;
    esac

    if shopt -q login_shell; then
        printf 'Login shell: yes\n' >&2
    else
        printf 'Login shell: no\n' >&2
    fi

    printf 'CWD: <%s>\n' "$PWD" >&2
    printf 'HOME set: <%s>\n' "${HOME+yes}" >&2

    if command -v git >/dev/null 2>&1; then
        printf 'Git resolved: <%s>\n' "$(command -v git)" >&2
    else
        printf 'Git resolved: <not found>\n' >&2
    fi
}

report_context
```

This is an **unprivileged** diagnostic focused on specific root causes. Because output is sent to stderr, it does not break CSV/JSON data expected on stdout.

In production environments, **do not print the entire environment with `env`/`printenv` to logs**: this can expose tokens, access keys, internal addresses, or sensitive data. Even CWD and executable paths can contain internal information; reduce detail or redact before outputting logs.

## 36. Controlled Bash Testing to Isolate Startup Effects

When you need to distinguish an error caused by **environment inheritance** from **startup files**, you can launch a test session with a minimal environment:

```bash
env -i HOME="$HOME" PATH=/usr/bin:/bin \
    bash --noprofile --norc -c \
    'printf "PATH=<%s>\n" "$PATH"; command -v bash'
```

Meaning:

- `env -i` launches a command with a cleared environment before adding the listed variables.
- `HOME` is passed explicitly for testing purposes.
- `PATH` is set to a list of directories expected to exist on many Unix systems; **not guaranteed to be right on every system**.
- `bash --noprofile --norc -c` runs a non-interactive Bash command without loading profile/rc files per those two options.
- Because the initial environment was cleared, `BASH_ENV` is not inherited in this example.

**Do not use `env -i` unconditionally for production workloads.** Many applications need locale, certificate paths, proxy settings, credentials, scheduler-provided variables, or other runtime values.

In a controlled test terminal, you can compare:

```bash
bash -c 'printf "noninteractive flags=%s\n" "$-"'
bash -lc 'printf "login flags=%s\n" "$-"'
```

`bash -lc` can execute profiles configured by the account and produce side effects, so test it only when you know the startup files are trustworthy. Do not test by editing system-wide startup files or wiping the environment of your active working session.

## 37. Corresponding Check Set in PowerShell

Inside the exact failing PowerShell host or task:

```powershell
Write-Output "PSVersion: $($PSVersionTable.PSVersion)"
Write-Output "PSEdition: $($PSVersionTable.PSEdition)"
Write-Output "Host: $($Host.Name)"
Write-Output "CWD: $(Get-Location)"

Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source

Write-Output "CurrentHostProfile: $PROFILE"
Write-Output "ProfileExists: $(Test-Path -LiteralPath $PROFILE)"
```

If a module is not found, inspect further:

```powershell
Get-Module -Name MyModule
Get-Module -ListAvailable -Name MyModule
Get-Command -Name My-Command -ErrorAction SilentlyContinue
```

`MyModule` and `My-Command` are illustrative names; substitute the real module/cmdlet names. If a profile loaded the module in an interactive session while the task uses `pwsh -NoProfile`, the discrepancy can be explained without changing accounts.

Do not log every `Env:` variable or an entire profile unnecessarily; profiles can contain private paths, internal configuration, or even improperly stored secrets.

## 38. Case Study: Python Runs Over SSH, Yet Cron Reports Missing Module

**Context:** in an SSH terminal, a user activates a virtual environment and runs:

```bash
python3 /srv/reporting/run.py
```

successfully. Yet cron under the same account reports `ModuleNotFoundError` or cannot find the interpreter. Possible causes:

- The SSH terminal had the virtual environment activated; cron did not.
- `PATH` differs, so `python3` points to a different executable.
- CWD differs, preventing the application from finding `./config.json`.
- Cron does not receive environment variables set by a login profile.

**Solution reducing profile reliance:** specify the interpreter and paths explicitly in a small POSIX wrapper:

```sh
#!/bin/sh
set -eu

cd /srv/reporting
exec /srv/reporting/.venv/bin/python /srv/reporting/run.py
```

This is a **template to adapt to real paths**, not advice to run on a machine lacking those directories. If the application needs a variable like `REPORT_MODE`, declare/pass it inside the task itself or through a managed config file.

This wrapper resolves **selecting the right interpreter and CWD**, but does not automatically guarantee dependencies are installed, file permissions are valid, or secrets are present. You must still verify exit codes and logs in the cron environment.

## 39. Case Study: IDE Terminal Sees Command, Run Button Does Not

**Context:** opening the IDE integrated terminal:

```bash
command -v mytool
```

returns `/home/alice/.local/bin/mytool`. Yet when clicking the Run button, the IDE reports `mytool` cannot be found.

Analysis:

1. The integrated terminal may run interactive Bash that loaded `~/.bashrc`.
2. The Run configuration may invoke the executable directly with the environment provided by the **IDE process**.
3. The IDE process may have been opened before you edited `PATH`.
4. The Run configuration's CWD may differ from the terminal's CWD.

Remediation:

- Verify the real executable and version of `mytool`.
- Configure the exact **interpreter/command path** in the Run/Debug or task config.
- Declare `PATH`/environment where the runner supports it, rather than only editing Bash aliases.
- Re-run with the same configuration to confirm **CWD, stdin/stdout/stderr, and exit code**.

If a PowerShell terminal recognizes `mytool` because of a function defined in `$PROFILE`, a Run button invoking an external executable **will not see that function**. In that case, move the logic into an explicit script/module rather than trying to stuff a function into `PATH`.

## 40. Case Study: PowerShell Profile and `-NoProfile`

**Context:** in a regular terminal, you use a command defined in your profile:

```powershell
function Show-ProjectStatus {
    Write-Output 'Project status: ready'
}

Show-ProjectStatus
```

This function exists **in the current session**. If a new `pwsh -NoProfile` session does not load the profile defining the function, calling `Show-ProjectStatus` in that session will fail because it does not exist.

A more stable design is storing the logic in a **separate module or script** explicitly imported by the task:

```powershell
# Example when a trusted module has been deployed:
Import-Module -Name MyProject.Tools -ErrorAction Stop
Show-ProjectStatus
```

`MyProject.Tools` is a hypothetical name illustrating logic separation; real applications must provide the module and verify origin, version, and `PSModulePath`. Do not solve this by requiring **every CI step to run the user's profile**.

`-NoProfile` is not an absolute security guard: importing an untrusted module can still execute code. It merely reduces one source of hidden dependency, without replacing control over what code gets executed.

## 41. Case Study: SSH Remote Command Corrupts Tool Stdout

Suppose a remote tool is expected to output valid JSON:

```bash
ssh user@example-host '/opt/app/bin/status'
```

If a startup file is loaded in this situation and **prints a banner to stdout**, the result can become:

```text
Welcome back!
{"ok":true}
```

This is **no longer a valid JSON document** if the receiver expects strictly one JSON object. Tools using stdout protocols or binary streams, such as file-transfer tools, can also be broken by unwanted startup output.

Design rules:

- Print greetings/prompts only in **truly interactive sessions**, ideally via an appropriate UI mechanism.
- Avoid unnecessary output in startup scripts that may be invoked during remote execution.
- Keep the invoked command's stdout **strictly aligned with its data contract**, using stderr for errors/diagnostics.
- In remote-calling scripts, verify **exit status and data validity**, not just whether the string `ok` appears.

Do not arbitrarily add `bash -lc` to "enable the profile" for every SSH command. That can increase extra output and environment coupling; prefer explicit configuration in the called script/application itself.

## 42. Securing Startup Configuration and Environment

A startup file can be a source of **code execution before the main command**. The environment can choose **which program gets executed**. Thus, environment differences do not merely break convenience—they directly affect security:

| Risk source | What can happen | Control principle |
| --- | --- | --- |
| `PATH` containing a directory writable by untrusted parties | Wrong executable with the same name is selected | Choose verified paths, restrict `PATH`, check directory permissions |
| `BASH_ENV` pointing to a file modifiable by others | Code runs before non-interactive script | Do not inherit blindly; control file and environment source |
| Modified `.bashrc`/PowerShell profile | Aliases/functions/modules or external commands run at startup | Protect file permissions, review changes |
| Library/tool control variables | Can load unexpected code or config | Accept only allowlisted variables; use clean environments as needed |
| Script sourcing untrusted config files | Data becomes executable code | Parse using data formats/schemas; do not `source` arbitrarily |
| Dumping environment to CI logs | Leaks tokens, keys, internal details | Log only an allowlist of keys; mask secrets |
| Startup file changing CWD or shell options | Script behaves differently than intended | Separate interactive configuration from application requirements |
| Running privileged tools with user environment | Risk of selecting unintended code or wrong behavior | Configure `sudo`/services following least privilege |

Variables such as `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS`, or `PSModulePath` (depending on runtime) can alter library/module loading paths. **Do not check only `PATH` and conclude the environment is safe.**

Do not pass a secret directly to `printf '%s\n' "$API_TOKEN"` just to "check if the variable is set." When checking presence, display only a **present/missing** label without revealing the value:

```bash
if [[ -n ${API_TOKEN-} ]]; then
    printf 'API_TOKEN=present\n' >&2
else
    printf 'API_TOKEN=missing-or-empty\n' >&2
fi
```

This condition intentionally groups **unset** and **empty** together; if you need to distinguish them, use `${API_TOKEN+x}` and check length separately while still **never printing the secret content**.

## 43. Designing Scripts with Deterministic Environments

A reliable script **does not need to assume the user customized their terminal like the author**.

Suggested workflow:

1. **State the required interpreter:** POSIX `sh`, minimum Bash version, PowerShell 7+, or specific Python.
2. **Choose trusted executable paths:** especially in privileged operations or when exposed to untrusted `PATH`.
3. **Publish supported environment variables:** name, type, default, meaning of empty string, and override source.
4. **Separate data configuration from shell startup:** load JSON/TOML/INI with a proper parser; do not source files merely to read data.
5. **Set CWD/paths explicitly:** do not depend on wherever the terminal happened to open.
6. **Do not require aliases/functions in `.bashrc`:** move logic into intentionally imported scripts/modules.
7. **Use quoting and argument lists:** do not concatenate command strings and pass them to `eval` or `Invoke-Expression` with input data.
8. **Keep stdout/stderr and exit codes consistent:** stdout is data, stderr is diagnostics, and failures must return non-zero codes as specified by the contract.
9. **Test both interactive and non-interactive runtimes:** especially in CI, cron, services, and SSH.
10. **Apply least privilege, protect secrets, and verify config files** before running real changes.

Bash example using an explicit interpreter and CWD/config fallback:

```bash
#!/usr/bin/env bash
set -u

config_dir=${CONFIG_DIR:-/etc/myapp}

if [[ ! -d $config_dir ]]; then
    printf 'ERROR: missing config directory: %s\n' "$config_dir" >&2
    exit 2
fi

printf 'Config directory: <%s>\n' "$config_dir"
```

This is an example of **checking a directory**, not a full config-loading template. It explicitly defines the input variable and default rather than assuming a login shell set `CONFIG_DIR`.

In real applications, if an empty string is an error, use `${CONFIG_DIR-/etc/myapp}` instead of `:-` and handle empty values separately so defaults do not mask misconfiguration.

## 44. Symptom and Cause Differentiation Table

| Symptom | What to check first | Avoid jumping to conclusions |
| --- | --- | --- |
| Command exists in terminal, missing in cron | Cron's `PATH` and interpreter | "Cron is using a different account" |
| Function exists in shell, script cannot see it | Whether alias/function lives in interactive rc | "Just source `.bashrc` and it's fine" |
| Interactive SSH works, remote command fails | Login/interactive flags, PTY, remote shell, forwarded vars | "SSH always reads the same profiles" |
| `sudo` cannot find tool | `secure_path`, `env_reset`, permissions, target user | "Must preserve the whole environment with `-E`" |
| Service does not pick up new variable | Service unit/manager environment, restart timing | "Editing `.profile` will update the service" |
| PowerShell profile has function, CI lacks it | `-NoProfile`, host, and module imports | "PowerShell on every machine is the same runtime" |
| Edited `PATH` yet IDE still uses old version | Parent IDE holds an old environment snapshot | "Opening a new terminal tab is enough" |
| Script reads wrong config | CWD and how relative paths are resolved | "The config file was deleted" |
| Sort/regex results differ across machines | Locale, encoding, tool version | "The account's permissions changed" |
| Command runs the wrong executable | Alias/function, `PATH` order, lookup cache | "The program name is enough to identify the binary" |
| Script prints banner and breaks JSON | Startup file writes stdout in non-interactive context | "The application emitted invalid JSON" |
| Fails only inside a container | Image, runtime, UID, `WORKDIR`, `ENV`, available shell | "The container uses all host configurations" |

This is a **prioritized hypothesis-checking table**, not an absolute diagnostic table. One symptom can have multiple simultaneous causes; cross-check **information from the exact failing process**.

## 45. Controlled Synthesis Labs

### Test the difference between shell variables and environment

In a Bash terminal:

```bash
LOCAL_ONLY='alpha'
export EXPORTED='beta'

bash --noprofile --norc -c \
    'printf "LOCAL_ONLY=<%s>, EXPORTED=<%s>\n" "${LOCAL_ONLY-unset}" "${EXPORTED-unset}"'
```

Explain why the child process typically sees `EXPORTED` but not `LOCAL_ONLY`. Then change `EXPORTED` in the child and demonstrate that the parent shell retains the old value.

### Test a shell without reading profiles

Compare Bash session info:

```bash
bash --noprofile --norc -c 'printf "flags=%s\n" "$-"'
bash -lc 'printf "flags=%s\n" "$-"'
```

Only test `bash -lc` on **trusted accounts and startup files**, because login profiles can execute code. Observe the difference, without editing system configuration to force an anticipated result.

### Test PowerShell with/without profile

In PowerShell where `pwsh` is installed:

```powershell
$PROFILE
Get-Command -Name git -ErrorAction SilentlyContinue

pwsh -NoProfile -Command '$PROFILE; Get-Command git -ErrorAction SilentlyContinue'
```

If both results are identical, that is also reasonable: the profile might not change how `git` is resolved, or both inherit a matching `PATH`. The exercise aims to **explain observations**, not guarantee a difference always exists.

## 46. Exercises and Practice Questions

**Exercise 1 — Distinguishing account from environment.** One process runs with the same UID as another process yet has a different `PATH`. Does this contradict the Unix model? Explain the environment inheritance mechanism.

**Exercise 2 — What is not environment?** Classify `PATH`, `HOME`, alias `ll`, Bash function `build`, CWD, effective UID, and umask. Which items are environment variables, and which are shell or process state?

**Exercise 3 — Shell variables and export.** Set `LOCAL_ONLY=one` and `export SHARED=two`. Run `bash -c` printing both variables with `${var-unset}`. Explain the output.

**Exercise 4 — Already-running processes do not auto-update.** Set a variable in a parent process, start a child process, then change the variable in the parent. Why does the running child not necessarily see the new value? Spawn a **new** child invocation and compare.

**Exercise 5 — Bash's two axes.** Explain the difference between login and interactive. Classify `bash -c '...'`, `bash -lc '...'`, and `bash -ic '...'` along both properties.

**Exercise 6 — Distinguishing modes with evidence.** Use `case $-` and `shopt -q login_shell` in Bash to print both states. Why does `$SHELL` not prove which interpreter is currently executing?

**Exercise 7 — Bash login files.** If both `~/.bash_profile` and `~/.profile` exist, which user file does login Bash typically choose? Does it automatically read both?

**Exercise 8 — `.bashrc` in a login shell.** An interactive login Bash lacks alias `ll` even though an interactive non-login Bash has it. Give a plausible configuration that explains this. Why should you not conclude Bash always reads `.bashrc` on login?

**Exercise 9 — Non-interactive Bash.** Why does `bash ./job.sh` normally not automatically have aliases declared only in `~/.bashrc`? Under what circumstances can `BASH_ENV` change this, and what risks does it introduce?

**Exercise 10 — Bash-as-sh.** A `#!/bin/sh` script containing `[[ -f "$file" ]]` runs on one machine but fails on a machine using Dash. Choose two different fixes and explain portability.

**Exercise 11 — Source vs execute.** Using a test file that sets `APP_MODE`, compare `source ./setup.sh` and `bash ./setup.sh`. Which case modifies the calling shell's variable?

**Exercise 12 — Zsh and macOS.** Distinguish the purpose of `.zshenv`, `.zprofile`, and `.zshrc`. Why should interactive prompts or slow network calls not be placed in `.zshenv`?

**Exercise 13 — PAM and data files.** Why must `/etc/environment` on Linux not be treated like an ordinary Bash file and sourced into a shell? Name other components that can construct a session's environment.

**Exercise 14 — SSH.** Compare `ssh user@host` and `ssh user@host 'command'`. List what needs to be verified before concluding the same login profile was loaded.

**Exercise 15 — SSH and stdout.** A remote command must return strictly one JSON object, yet a startup script prints `Welcome` to stdout. Propose a condition to block interactive output and a way to validate machine-readable output.

**Exercise 16 — sudo/su.** Why can `sudo -i` produce a different `PATH` from `sudo command` and the user's terminal? State the possible roles of `env_reset`/`secure_path` without using elevated privileges to test on an unmanaged machine.

**Exercise 17 — Cron.** Write a wrapper that invokes the exact Python interpreter inside a virtual environment, explicitly sets CWD, and returns the exit code to the scheduler. Explain why you should not rely on `source ~/.bashrc`.

**Exercise 18 — systemd.** Compare `User=`, `WorkingDirectory=`, `Environment=`, and `ExecStart=`. Why does a service having `User=appuser` not mean it loaded `appuser`'s profile?

**Exercise 19 — CI variables.** A job exports `MY_MODE=debug` in one step, yet the next step does not see the variable. Provide two possibilities: process state is not preserved, and the runner uses a dedicated mechanism to pass variables between steps.

**Exercise 20 — Containers.** An image has `WORKDIR=/app` and `ENV APP_MODE=production`. Why does the container not automatically receive aliases or variables from the host's Bash profile, even if the UID inside matches the host user's UID?

**Exercise 21 — IDE terminal vs Run.** The IDE terminal finds `mytool`, yet the Run button reports it missing. Write a checklist of information to measure **directly in the Run configuration** instead of the terminal.

**Exercise 22 — PowerShell profiles.** List the four `$PROFILE` scopes and their meanings. Does `-NoProfile` affect startup files or wipe out all inherited environment variables?

**Exercise 23 — Windows environment.** Distinguish changing `$env:DEMO_MODE` in the current process from setting a variable at the `User`/`Machine` target on Windows. Why might an already-open IDE keep using the old value?

**Exercise 24 — PowerShell modules.** In a regular session, `Get-Command My-Command` succeeds, yet `pwsh -NoProfile` cannot find it. Distinguish functions in a profile, module autoloading, and `PSModulePath`.

**Exercise 25 — `PATH` and security.** If a directory writable by another user sits at the front of a privileged process's `PATH`, what is the hazard? Propose how to verify an executable instead of trusting just the command name.

**Exercise 26 — Locale.** Two processes under the same account have different `LANG` or `LC_ALL` values. List three behaviors that can be affected regarding sorting, characters, and text data.

**Exercise 27 — CWD.** Why can a script at `/opt/app/script.sh` reading `./config.json` look in the wrong place when invoked from `/tmp`? Provide two explicit path policies as alternatives.

**Exercise 28 — Privileges are not environment variables.** Two Windows processes share the same `USERNAME`, yet one is UAC-elevated. Why must you not infer that they have identical privileges?

**Exercise 29 — Safe diagnostics.** Write a `report_context` function that displays only shell mode, CWD, and `git` location, without printing tokens or full `env`. Test from two launch methods and explain any observed differences.

**Exercise 30 — Synthesis scenario.** Design a command-line application that runs reliably in a terminal, SSH remote command, cron, and CI: specify the interpreter, config file, CWD, supported environment, executable selection, stdout/stderr, exit status, and test matrix. Require that the application **not depend on personal aliases/profiles**.

## 47. Key Takeaways

- **Same account does not mean same environment.** Each process receives its environment through its specific launch chain and may modify its own copy.
- **Identity, privileges, environment variables, shell state, and CWD are distinct concepts.** A "command not found" symptom does not prove the account changed.
- **Bash login and interactive are two independent properties.** Login startup and `.bashrc` follow distinct rules; non-interactive Bash can be affected by `BASH_ENV`.
- **`~/.bash_profile`, `~/.bash_login`, and `~/.profile` are not all read automatically**; login Bash selects the first suitable user file in precedence order.
- **`source` executes code in the current shell**, whereas running `bash script.sh` creates a child process; `export` affects the environment of subsequent children and does not update already-running processes.
- **Bash, POSIX `sh`, and Zsh have different startup files and semantics.** Do not assume `.bashrc` applies to every shell on macOS/Unix.
- **SSH, sudo, cron, systemd, CI, containers, IDEs, and WSL are distinct launch sources** that can choose interpreter, environment, CWD, and privileges independently of a personal terminal.
- **PowerShell has profiles per user/host**; `pwsh -NoProfile` skips profiles without erasing inherited variables. Windows PowerShell 5.1 and PowerShell 7+ are not the same runtime.
- **`PATH`, `PSModulePath`, locale, and relative paths** are frequent causes of identical command names and source code yielding different results.
- **Profiles and `BASH_ENV` are executable code.** Never load untrusted files, never place unintended directories at the front of `PATH`, and never print secrets to logs.
- **Measure inside the actual failing process**, rather than inferring from another terminal. Use selective diagnostics to keep data safe.
- **Automation scripts should declare dependencies, interpreter, CWD, environment, and exit codes explicitly**, without relying on aliases, prompts, or interactive user startup files.

Understanding **why the same account can receive different environments** helps you distinguish environment errors from permission errors, pick the right configuration file to inspect, and make Bash–PowerShell workflows predictable across terminals, SSH, IDEs, cron, services, CI, and containers. The ultimate goal is not making every session of an account identical, but **knowing what each process needs and supplying exactly and safely what it needs**.
