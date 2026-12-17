# Configuration Order When Starting Bash

Whenever someone opens a terminal, logs in over SSH, invokes a script, or runs `bash -c '...'`, many assume Bash always reads the same set of configuration files. In reality, **Bash decides which startup files to read based on how it is invoked, login mode, interactive mode, and several options/exceptions**. Misreading these rules leads to familiar bugs: the terminal finds a command while CI cannot, aliases work when typed manually but fail in scripts, `PATH` gets appended multiple times, or the shell executes commands from a config file the operator is unaware of.

This lesson belongs to the **Startup Configuration** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module — mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, processes, `PATH`, and recognizing differences between Bash and PowerShell.

The focus here is **Bash's own configuration-loading rules**. Files such as `/etc/profile`, `~/.bash_profile`, `~/.bash_login`, `~/.profile`, `~/.bashrc`, `~/.bash_logout`, along with the `BASH_ENV` variable, only take effect in **specific situations**. Configuration files from the operating system, terminal emulators, display managers, PAM, SSH, and other shells can make environments look similar or different, but must not be confused with Bash's intrinsic rules.

**Learning Objectives**

- Clearly distinguish *login/non-login* and *interactive/non-interactive* — two **independent** axes.
- Determine the set of files Bash searches for/reads, their order, and skip conditions in common scenarios.
- Understand why among `~/.bash_profile`, `~/.bash_login`, and `~/.profile`, only **the first existing and readable file** is directly selected by Bash.
- Understand the role of `~/.bashrc` and how a login profile can **explicitly load** it.
- Know the role of `BASH_ENV` for non-interactive Bash without treating it as a trusted config-loading path from any source.
- Recognize `--login`, `-l`, `-i`, `--noprofile`, `--norc`, and `--rcfile`/`--init-file`.
- Distinguish Bash invoked as `sh`, POSIX mode, SSH/remote-shell exceptions, and distribution-specific configuration mechanisms.
- Safely inspect startup scenarios using `$-`, `shopt -q login_shell`, `BASH_VERSION`, and isolated directory labs.
- Organize `PATH`, aliases, functions, exports, and terminal settings so they do not break scripts/CI.
- Diagnose startup issues without printing secrets or arbitrarily modifying user configuration files.

## 1. First: Bash Has Two Different State Axes

Two questions must be answered separately:

1. **Is it a login shell?** The shell was started in login mode — usually upon login or explicitly requested via `--login`/`-l`.
2. **Is it an interactive shell?** The shell interacts directly with a user, typically reading commands from a terminal and supporting prompts/job control as configured.

A shell can be simultaneously **login + interactive**, only **login**, only **interactive**, or **neither**. Never use one axis to automatically deduce the other.

| Login? | Interactive? | Illustrative scenario | Common Bash mechanism |
| --- | --- | --- | --- |
| Yes | Yes | Logging into an interactive Bash login shell | Reads login startup files |
| No | Yes | Running `bash` from another Bash or opening a terminal configured as non-login | Reads `~/.bashrc` |
| No | No | `bash script.sh`, `bash -c '...'` | Checks `BASH_ENV` |
| Yes | No | `bash --login -c '...'` | Has login startup behavior; non-interactive mode must also be considered |

The last row is important because **login does not mean interactive**. If code uses `[[$- == *i*]]` (or an equivalent pattern) to decide whether to run prompt setup, a login-but-non-interactive shell still needs to be handled properly.

### 1.1. Three Misconceptions to Eliminate

- **"Opening a terminal gives a login shell."** False: terminal emulators may start a login or non-login shell depending on OS and configuration.
- **"Every Bash instance runs ~/.bashrc."** False: normally only interactive non-login Bash reads this file automatically; there are indirect loading paths and exceptions.
- **"A script with a Bash shebang gets aliases from ~/.bashrc."** False: non-interactive scripts do not automatically receive all aliases/functions from an interactive shell.

## 2. Standard Bash Startup Decision Table

The table below applies to **Bash invoked under the name Bash**, before considering the `sh`/POSIX mode/special remote shell exceptions explained later.

| Bash Type | Files Bash reads automatically per primary rules | Order |
| --- | --- | --- |
| Interactive login | `/etc/profile`, then **first readable file** among `~/.bash_profile` → `~/.bash_login` → `~/.profile` | System first, user second |
| Non-interactive login (`--login`) | Startup files for login shell per `--login` rules | Same as login branch; non-interactive environment effects must be considered separately |
| Interactive non-login | `~/.bashrc` | One user rc file (plus system mechanisms depending on packaging) |
| Non-interactive non-login | File whose pathname is taken from `BASH_ENV`, if defined and applicable | Does not automatically read `~/.bashrc` or `~/.bash_profile` |

**Especially important:** Bash **does not automatically read all three** files `.bash_profile`, `.bash_login`, and `.profile` in sequence. It searches in order and stops at the **first existing and readable file**. If you want a login shell to also receive interactive settings from `.bashrc`, users typically write an explicit `source`/`.` command inside the chosen profile.

The table is a **baseline**, not a promise of every command running before the prompt: system files may source other files; a distribution may patch/configure extra startup behavior; remote-shell exceptions and `ENV` in other modes are explained separately.

## 3. What Is a Login Shell?

Bash can become a login shell when launched by convention with a command name starting with `-`, or when requested with `--login`/`-l`. For example:

~~~bash
# Request login Bash without forcing interactive:
bash --login -c 'printf "Hello from login mode\n"'

# An interactive login Bash, requiring a suitable terminal environment:
bash --login -i
~~~

The first command executes a command string using **login but non-interactive** Bash, because `-c` does not automatically enable interactive mode. The second forces interactive mode and can alter terminal/session state.

Bash has the `shopt` builtin to inspect the current shell:

~~~bash
if shopt -q login_shell; then
    printf 'This is a login shell\n'
else
    printf 'This is not a login shell\n'
fi
~~~

`shopt -q login_shell` is generally more reliable than guessing from terminal window titles or assuming `$0` always starts with `-`. `$0` is useful for diagnostics, but depends on how the command was invoked and can be altered in certain situations.

### 3.1. A Login Shell Does Not Have to Have a Prompt

~~~bash
bash --login -c 'printf "non-interactive command\n"'
~~~

This can still be a login shell, yet it is not a session where a user types commands directly. Therefore, things meant solely for prompts — interactive aliases, themes, completions, `stty` — must check **interactive**, not just **login**.

## 4. What Is an Interactive Shell?

Interactive Bash is normally a Bash instance receiving commands from a user via a terminal, capable of using prompts, history, job control, and command completion. Bash allows requesting interactive mode with `-i`:

~~~bash
# In a practice terminal; new Bash runs interactively.
bash -i
~~~

To check from **inside the current Bash**, use the special variable `$-`. Shell flags reside in this string; if the character `i` is present, the shell is interactive.

~~~bash
case $- in
    *i*) printf 'Interactive Bash\n' ;;
    *)   printf 'Non-interactive Bash\n' ;;
esac
~~~

Or Bash-specific syntax:

~~~bash
if [[ $- == *i* ]]; then
    printf 'Interactive\n'
else
    printf 'Non-interactive\n'
fi
~~~

Do not use the existence of `PS1` as the sole check: `PS1` can be set manually or inherited/modified in contexts that do not match interactive mode. Similarly, `test -t 0` checks whether stdin is attached to a terminal, which **differs** from Bash's interactive flag.

### 4.1. `bash -c` Is Normally Non-Interactive

~~~bash
bash -c 'case $- in *i*) echo interactive;; *) echo non-interactive;; esac'
~~~

`bash -c` reads a command string and normally runs non-interactively. When using `-ic`, Bash is forced into interactive mode even though the command comes from `-c`; in an environment without a TTY, you may see job control warnings or prompt behavior unlike a normal terminal.

## 5. Interactive Login: `/etc/profile` Is Read First

For login Bash, the typical startup rule is:

~~~text
Bash starts in login mode
          |
          v
/etc/profile (if it exists and is readable)
          |
          v
Search user files, in order:
  ~/.bash_profile
  ~/.bash_login
  ~/.profile
          |
          v
Execute the FIRST existing and readable FILE
          |
          v
Run command or enter interactive loop
~~~

`/etc/profile` is usually reserved for system-level settings: base environment, paths, locale, or distribution logic. This is a **system file**, and should not be edited casually if you do not administer the environment and understand the impact on all users.

Distinguish clearly:

- `/etc/profile` is a loading path under Bash's login rules.
- `/etc/profile.d/*.sh` is a **common convention on many distributions**, not a directory Bash automatically scans by a universal rule.
- If `/etc/profile` sources files in `/etc/profile.d/`, those files execute because of **code inside `/etc/profile`**, not a hardcoded Bash step.
- Each distribution may add its own logic, so inspect actual installation behavior when diagnosing.

### 5.1. Why Must `/etc/profile` Be Handled Carefully?

It can run in **many sessions** for many users. Printing unintended messages to stdout can break tools that invoke a shell to parse output. Slow commands, network access, or waiting for input in login startup also slow down or hang shells, especially in automation environments.

`PATH` changes here require safe policies, avoiding placing directories writable by others at the front of `PATH` for privileged users.

## 6. Order of the Three User Profiles

After `/etc/profile`, Bash searches for one user profile file in order:

1. `~/.bash_profile`
2. `~/.bash_login`
3. `~/.profile`

Bash runs **the first existing and readable file**, and **does not** automatically read the remaining ones.

~~~text
~/.bash_profile readable?
   |
  Yes ---> use .bash_profile, stop searching
   |
  No
   v
~/.bash_login readable?
   |
  Yes ---> use .bash_login, stop searching
   |
  No
   v
~/.profile readable?
   |
  Yes ---> use .profile
   |
  No ---> no user login startup file at these three locations
~~~

For example, if a user has both `~/.bash_profile` and `~/.profile`, adding an export line to `~/.profile` **may not take effect in a Bash login shell**. Bash already chose `~/.bash_profile` first; unless the first file explicitly sources `~/.profile`, configuration in the later file does not run.

### 6.1. `.profile` May Be Used by Other Shells

`~/.profile` is commonly written in POSIX `sh` syntax so it can be shared with compatible login shells. Placing Bash-specific syntax such as `[[ ... ]]`, Bash arrays, or `shopt` here can break another shell if it also reads this file.

If you need Bash-only configuration, `~/.bash_profile` or `~/.bashrc` is usually clearer; this does not mean `.profile` can never contain Bash commands, but portability requirements must be stated.

## 7. Interactive Non-Login: `~/.bashrc`

When Bash starts as **interactive non-login**, Bash normally reads and executes `~/.bashrc` if the file exists:

~~~text
bash -i (without --login)
        |
        v
~/.bashrc
        |
        v
Prompt / interactive commands
~~~

This is generally the appropriate place for:

- Aliases meant solely for users typing commands directly.
- Daily-use shell functions.
- Prompt (`PS1`), colors, completion, key bindings.
- Certain `shopt` options for interactive convenience.
- Tool setup logic meant for interactive shells, after confirming the environment.

Example snippet of `~/.bashrc` (illustrative only, **do not edit your real file blindly**):

~~~bash
# Continue only for interactive Bash.
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -l'
export EDITOR=vi
~~~

Here `return` exits **the file currently being sourced by Bash** as a startup file; do not call `exit` to avoid closing the active shell. Ensure this file is only loaded/sourced in contexts where `return` is valid.

### 7.1. Why Do Interactive Commands Usually Not Belong in Scripts?

Aliases are not a stable interface for non-interactive shells, and alias expansion follows its own rules. Instead of relying on `alias ll='ls -l'`, a script should call explicit executables/functions per contract.

Prompts and completion are also unnecessary for CI. Inserting `read` waiting for user input, `stty` requiring a terminal, or prompt updates in non-interactive startup can hang or fail jobs.

## 8. Do `/etc/bash.bashrc` or `/etc/bashrc` Exist?

On many systems, there are files such as:

~~~text
/etc/bash.bashrc
/etc/bashrc
/etc/profile.d/*.sh
~~~

**Do not treat these pathnames as mandatory default Bash steps on every machine.** Some distributions or Bash builds include support/patches to read a system-wide rc; other systems use `/etc/profile` or `~/.bashrc` itself to source system files. Therefore:

- Having the file on the machine **does not prove Bash will automatically read it**.
- Lacking the file **does not prove Bash has no system configuration**.
- The ordering among distribution-added files must be verified on the target machine.
- Portable documentation should distinguish **Bash rules** from **Linux/macOS/distribution packaging conventions**.

When investigating "machine A has the alias, machine B does not," identify the OS, shell version, and terminal configuration before deducing source order from a familiar-looking filename.
## 9. Does Login Bash Automatically Read `~/.bashrc`?

**Not under basic login startup rules.** For a login shell, Bash reads `/etc/profile` and then picks the first user profile; it **does not automatically add `~/.bashrc` to that list**.

However, many user configurations contain a snippet like this inside `~/.bash_profile`:

~~~bash
# Illustrative content of ~/.bash_profile

# Use Bash rc file for interactive settings.
if [[ -f "$HOME/.bashrc" ]]; then
    source "$HOME/.bashrc"
fi
~~~

In that case, `~/.bashrc` executes **because code inside `~/.bash_profile` explicitly sources it**, not because Bash automatically reads it too. As a result, users can observe the same aliases in login and non-login shells, even though the actual execution paths differ.

### 9.1. Keeping the Interactive Boundary Clear

A stricter approach:

~~~bash
# ~/.bash_profile (illustrative)

# Environment values needed for the login shell are placed separately here.
# Source Bash rc only when the shell is truly interactive.
case $- in
    *i*)
        if [[ -r "$HOME/.bashrc" ]]; then
            . "$HOME/.bashrc"
        fi
        ;;
esac
~~~

Benefit: an invocation `bash --login -c 'command'`, which is non-interactive, will not accidentally run aliases, completions, or prompt setup in `.bashrc`. However, do not conclude that every non-interactive login shell *must* skip `.bashrc`: that is a **policy set by the user profile itself**, not an immutable rule.

### 9.2. If `.bash_profile` Only Sources `.bashrc` Without Setting Environment

When `PATH`/locale is needed by scripts running inside a login session, placing those variables only beneath an interactive guard in `.bashrc` can leave non-interactive login Bash missing configuration. Distinguish:

- **Login session environment:** `PATH`, `LANG`, non-secret application variables.
- **Interactive utilities:** `PS1`, aliases, completions, history, key bindings.
- **Per-application configuration:** should live in the application's own config file or parameters, not rely on dotfiles for scripts to guess.

### 9.3. Why Not Unconditionally Source `.bashrc` from Scripts?

~~~bash
# Do not place in every script by default:
# source "$HOME/.bashrc"
~~~

It can import aliases, change `PATH`, set shell options, print to stdout, make network calls, or return early if guarded for interactive mode. Scripts should receive explicit inputs rather than relying on terminal config files to function.

## 10. Where Should `PATH` Be Placed?

`PATH` is an environment variable used by many shells and commands to locate executables. Where to place `PATH` depends on **who needs to receive the change**.

| Purpose | Usually appropriate location | Notes |
| --- | --- | --- |
| Shared `PATH` for login session | Login profile or supported system environment mechanism | Do not prepend untrusted directories |
| Interactive tools in Bash | `~/.bashrc` if truly only for interactive use | Not guaranteed to be seen by non-interactive scripts |
| Script with defined dependencies | Explicit config/CLI and dependency checks inside script | Do not rely on terminal aliases or `PATH` |
| CI job | Environment declared by CI job | Easy to reproduce and review |
| Service/background process | Environment specified by service/supervisor | Does not automatically read user dotfiles |

If the same `PATH`-adding line runs multiple times because a profile sources an rc file or the user re-sources the file, `PATH` can get duplicated. A Bash pattern checking path components:

~~~bash
# Syntax illustration only; do not modify real PATH during this lesson.
add_to_path_once() {
    local directory=$1

    # Skip empty paths to avoid accidentally adding CWD.
    [[ -n "$directory" ]] || return 2

    case ":$PATH:" in
        *":$directory:"*) return 0 ;;
        *)
            PATH="$directory${PATH:+:$PATH}"
            export PATH
            ;;
    esac
}
~~~

This handles **colon-delimited path lists in Unix-like environments**, not a perfect universal solution for every bizarre pathname (especially paths containing `:`, which cannot be represented as a standalone entry in `PATH` this way). Nor does it automatically evaluate directory permissions or symlinks.

### 10.1. Watch Out for Empty Entries or Dots in `PATH`

In many Unix-like shells, an empty `PATH` entry can allow command lookup in the **working directory**. Putting `.` or an empty entry at the front of `PATH` increases the risk of accidentally running a program with the same name in an untrusted directory.

Do not write:

~~~bash
# Easily creates an unintended entry if the variable value is empty:
# PATH="$MY_TOOL_DIR:$PATH"
~~~

without verifying that `MY_TOOL_DIR` is non-empty and belongs to a trusted directory. The same applies when `PATH` is configured in startup files of privileged users.

### 10.2. `PATH` Is Not the Same as the Bash Hash Cache

Bash can remember resolved executable paths in a hash table. After changing `PATH` or installing a new tool, lookup results can be affected by the hash/cache mechanism and how the shell updates it. To observe:

~~~bash
type -a python3
command -v python3

# Bash-specific; refreshes only lookup cache, does not change PATH.
hash -r
~~~

Do not automatically call `hash -r` in every script if the real issue is that `PATH` lacks the required directory. The goal is to **verify the final `PATH` and running tool**, not use cache resets to hide configuration bugs.

## 11. Non-Interactive Bash: The `BASH_ENV` Variable

When Bash is invoked **non-interactively** to run a script or command, it does not automatically read `~/.bashrc` along the usual branch. Instead, Bash can look up the `BASH_ENV` environment variable; if defined and permitted by invocation conditions, it opens the specified file and executes its contents before running the main command/script.

~~~text
Non-interactive Bash is launched
             |
             v
Check BASH_ENV in environment
             |
      +------+------+
      |             |
   Absent       Has value
      |             |
      v             v
 No user rc    Open and execute
 per normal    specified file
   rules       (if present/readable)
      |             |
      +------+------+
             |
             v
     Run main command/script
~~~

Illustration:

~~~bash
# This command only invokes non-interactive Bash,
# without automatically adding ~/.bashrc.
bash -c 'printf "child shell flags=%s\n" "$-"'
~~~

### 11.1. `BASH_ENV` Is Not a File List

`BASH_ENV` points to a single **pathname** that Bash will open per rule. Bash does not look up that value via `PATH` as it does when searching for executables.

~~~bash
# Illustration: use only if the file is intentionally created and trusted.
BASH_ENV='/safe/path/to/bash-env.sh' \
    bash -c 'printf "worker started\n"'
~~~

Do not write `BASH_ENV=helpers.sh` and expect Bash to find the file in `PATH` like a command. Use an absolute/explicit pathname and ensure file contents are controlled.

### 11.2. A `BASH_ENV` File Executes Code, Not Just Imports Variables

Bash does not merely parse a set of `KEY=value` lines. It **executes shell commands** in the file much like a sourced file.

Therefore, the file can:

- Declare functions used by child scripts.
- Set variables or `PATH`.
- Adjust shell options/traps.
- Print to stdout/stderr and corrupt the caller's output.
- Invoke commands with side effects before the main script starts.

**Pointing `BASH_ENV` to an untrusted script or from a directory writable by others is a code-execution risk.**

### 11.3. `BASH_ENV` Is Not a Universal Mechanism Across All Shells

- Bash invoked as `sh` has different startup rules and does not apply `BASH_ENV` per the ordinary Bash branch.
- Bash in POSIX mode references the `ENV` variable in interactive contexts.
- Exceptions when running under a remote shell daemon or environments where effective credentials differ from real credentials can affect startup.
- Non-interactive login mode requested by `--login` has its own login startup files; do not apply the simplified table in a way that ignores the login branch.

When designing automation, state the exact **Bash invocation**, not just the word "script" or "non-interactive."

## 12. Safe Practice to Observe `BASH_ENV`

No need to touch real user `~/.bashrc` or `~/.bash_profile`. Create an isolated test directory:

~~~bash
# Run in Bash inside a suitable test directory.
lab=$(mktemp -d) || exit 1

printf '%s\n' \
    'printf "BASH_ENV loaded\n" >&2' \
    'LAB_COLOR=blue' \
    > "$lab/startup-env.sh"

# This is a new non-interactive Bash; BASH_ENV applies only to this invocation.
BASH_ENV="$lab/startup-env.sh" bash -c \
    'printf "LAB_COLOR=%s\n" "$LAB_COLOR"'
~~~

Expected: the `BASH_ENV` file runs before the command, emits a diagnostic line to stderr, and sets `LAB_COLOR=blue` for the child Bash to use.

This demonstrates a **code-execution mechanism**. Perform it only with files you just created in a directory you own, never using files downloaded from the Internet or modifiable by others. When finished with the lab, clean up the directory only after verifying the exact `"$lab"` value and lab components.

### 12.1. What If `BASH_ENV` Points to an Unreadable File?

The outcome and extent of continuation depend on the Bash invocation and the error encountered. The right thing to check is **what log/error was received, whether the shell executed the main command, and what the final exit status was**. Do not treat the absence of `BASH_ENV loaded` as proof that the file was not attempted.

### 12.2. Preventing `BASH_ENV` from Leaking to Other Processes Unintentionally

If you run:

~~~bash
export BASH_ENV='/safe/path/to/env.sh'
~~~

the variable can be inherited by non-interactive child Bash processes in the current session. If that file prints messages to stdout or changes shell options, other scripts may unexpectedly change behavior.

To have a task use a `BASH_ENV` file only for the needed invocation, prefer a **per-command** environment assignment instead of a session-wide export:

~~~bash
BASH_ENV="$lab/startup-env.sh" bash -c 'printf "only this child\n"'
~~~

## 13. Non-Interactive Bash and Shebang Scripts

A script starting with:

~~~bash
#!/usr/bin/env bash
printf 'Hello\n'
~~~

is normally executed by the Bash interpreter in **non-interactive** mode, because the script reads commands from a file rather than a user prompt. It **does not automatically become a login shell** and does not automatically source `~/.bashrc`.

Similarly:

~~~bash
bash ./worker.sh
bash -c 'printf "done\n"'
~~~

normally belong to the non-interactive non-login branch. Do not rely on variables, aliases, or functions **that exist only in a terminal session** unless the script is designed to receive them via explicit environment/config.

### 13.1. Inherited Environment Differs from Startup Files

When you open a terminal and already have:

~~~bash
export APP_HOME='/opt/my-app'
~~~

a child Bash can **inherit** `APP_HOME` even if it does not read any profile or rc file. That is **environment inheritance from the parent process**, and does not prove a startup file ran again.

Conversely:

~~~bash
APP_LOCAL='not-exported'
~~~

an unexported shell variable is normally not inherited by child processes. Thus, the same terminal can see the variable while a child script does not, even though the startup file ran earlier in the parent shell.

### 13.2. Functions and Aliases Are Not Like Environment Variables

Bash supports exporting functions in certain contexts, but that is a Bash-specific mechanism with compatibility and trust-boundary risks. Aliases are normally not exported as environment variables.

For scripts with dependencies, **prefer library files sourced via trusted paths** or an explicitly located/verified executable tool; do not rely on interactive shell state that happens to exist.
## 14. Bash Invoked as `sh`: Different Order

Bash may be invoked under the program name `sh` on some systems, such as when `/bin/sh` points to Bash. However, **not every `/bin/sh` is Bash**: many systems use `dash` or another shell. Only when Bash itself is actually invoked under the name `sh` do the special Bash-in-sh-mode rules apply.

For Bash invoked as `sh`, startup is designed to closely match traditional `sh` shell behavior:

| Bash invoked as `sh` | Primary startup rule |
| --- | --- |
| Login shell | Reads `/etc/profile` and `~/.profile` per corresponding conditions |
| Interactive shell | Uses `ENV` variable to select startup file per corresponding rules |
| Non-interactive shell | Does not read user startup files per ordinary Bash branch; does not use `BASH_ENV` like Bash invoked as Bash |
| After startup | Bash enters POSIX mode per this invocation's semantics |

Point to remember: **`~/.bash_profile` and `~/.bashrc` are not the default path for Bash when invoked as `sh`.** Therefore, a `#!/bin/sh` script should not use Bash-specific syntax or assume the user's Bash rc ran.

### 14.1. Example: Do Not Assume Bash Sits Behind `/bin/sh`

~~~sh
#!/bin/sh

# POSIX syntax; do not rely on BASH_SOURCE, [[ ... ]], or Bash arrays.
printf 'POSIX-compatible shell script\n'
~~~

A Bash-specific example needs the corresponding shebang:

~~~bash
#!/usr/bin/env bash

if [[ -n ${BASH_VERSION-} ]]; then
    printf 'Running in Bash\n'
fi
~~~

The existence of `/bin/sh` does not prove the shell invoked is Bash; verify on the target machine when compatibility is a requirement.

### 14.2. `ENV` and `BASH_ENV` Are Not Interchangeable

`ENV` has a role in some **interactive POSIX/sh** modes, while `BASH_ENV` is the file-loading mechanism for **non-interactive Bash in standard Bash contexts**. Renaming `BASH_ENV` to `ENV` does not automatically make a non-interactive Bash script read a configuration file.

In particular, `ENV` can be expanded to locate a shell-code file in supported contexts; therefore it too must come from a trusted source, not arbitrary input.

## 15. `bash --posix` and Its Effect on Startup

Bash has the `--posix` option to operate in POSIX-compatibility mode in aspects defined by Bash. In POSIX mode, startup rules differ: for an **interactive shell**, Bash uses `ENV` under corresponding conditions instead of executing the entire traditional Bash rc branch.

~~~bash
# Only to inspect shell mode; no need to edit dotfiles.
bash --posix -c 'printf "flags=%s\n" "$-"'
~~~

This is non-interactive Bash in POSIX mode, so do not assume it will load `~/.bashrc` or a `BASH_ENV` file like ordinary Bash.

### 15.1. POSIX Mode Does Not Make Any Arbitrary Bash Script Portable

If a script uses Bash arrays, `[[...]]`, `BASH_SOURCE`, or process substitution, running under a compatibility mode **does not turn those features into POSIX standard**. To write scripts usable with `/bin/sh`, use POSIX syntax and test with the target shells.

### 15.2. Do Not Confuse POSIX Mode with a Custom Shell Environment Variable

A script might set:

~~~bash
POSIX_MODE=true
~~~

but this is merely an application-created variable, **not something that switches Bash semantics to POSIX mode**. Distinguish interpreter options/mechanisms from invented variable names.

## 16. Exception When Launched by `sshd`/`rshd`

Bash has special logic when it detects a **non-interactive invocation carried out by a remote shell daemon** in certain environments: it may attempt to read `~/.bashrc` even though the standard table says non-interactive Bash does not read this file.

This explains a real-world phenomenon: a command run over SSH may unexpectedly receive output from `~/.bashrc` or an environment initialization script, whereas the same command run with `bash -c` locally produces no such output.

However, **do not generalize** that every `ssh host command` will always read `~/.bashrc`:

- How `sshd` creates the shell depends on the user's login shell and server configuration.
- Bash might be invoked as `sh`, in which case this exception branch does not apply like ordinary Bash.
- A server or tool may invoke another interpreter or a forced command.
- Certain paths involving pseudo-terminals, login shells, or wrapper scripts change the loading order.
- Rules vary by version/build/system; verify in practice when relying on it.

### 16.1. Why Can `~/.bashrc` Printing Text Break a Remote Protocol?

A `~/.bashrc` containing:

~~~bash
printf 'Welcome to my shell\n'
~~~

can cause an SSH command result to include a greeting line before the data a tool expects. For protocols requiring "clean" output, extra lines can cause parse errors.

The usual solution is:

~~~bash
# Top of ~/.bashrc (illustrative pattern)
case $- in
    *i*) ;;
    *) return ;;
esac

# Below is the section truly meant only for interactive use:
# aliases, prompt, completion...
~~~

When the file is sourced in non-interactive Bash, the `return` guard exits the rc before printing prompts/greetings. However, if a user **needs some environment configuration for remote commands**, design a separate non-interactive config source and load it explicitly, rather than putting everything after the guard and wondering why it does not run.

### 16.2. `ssh -t` Does Not Automatically Determine Login Mode

~~~bash
# Illustrates invocation style only; requires a real SSH host to run.
# ssh example-host 'printf "hello\n"'
# ssh -t example-host 'bash -i'
~~~

`-t` requests pseudo-terminal allocation on the remote side, **not a Bash login option**. Having a TTY does not prove the shell read `/etc/profile` or `~/.bash_profile`; those are two separate matters.

## 17. Options That Alter Startup Files

Bash provides suitable options for testing or controlling startup:

| Option | Main effect | Limits to remember |
| --- | --- | --- |
| `--login` or `-l` | Requests a login shell | Does not automatically force interactive |
| `-i` | Requests an interactive shell | Does not automatically force login |
| `--noprofile` | Skips reading `/etc/profile` and user login profiles | Mainly affects the login branch; does not automatically disable all code-loading mechanisms |
| `--norc` | Skips automatically reading `~/.bashrc` in the applicable rc branch | Not the same as disabling `BASH_ENV` in non-interactive Bash |
| `--rcfile FILE` | Interactive Bash uses the specified rc file instead of `~/.bashrc` | Affects the corresponding rc branch; does not replace login profiles |
| `--init-file FILE` | Interactive startup file selection similar to `--rcfile` | Must know whether invocation is login or non-login |

Examples:

~~~bash
# Run non-interactive Bash without login flag.
bash -c 'printf "hello\n"'

# Request login Bash and run command string.
bash --login -c 'printf "hello\n"'

# Request interactive Bash; requires an appropriate TTY.
bash --norc -i

# Interactive non-login: use the specified rc file.
bash --rcfile '/path/to/trusted-rc.sh' -i
~~~

### 17.1. `--noprofile` and `--norc` Are Not a "Clean Shell Guarantee"

A new Bash process still **inherits the environment** from its parent. If `BASH_ENV` is set and Bash runs non-interactively, it may execute the corresponding file. If variables such as `PATH`, `SHELLOPTS`, or `BASHOPTS` are placed into the environment per Bash rules, they can also affect startup/option behavior.

Therefore, do not say "`bash --noprofile --norc -c ...` is guaranteed free of environment influence." True reproducibility requires controlling the input environment, Bash executable/version, and permitted files.

### 17.2. Testing `$BASH_ENV` in a Lab Without Editing User Profiles

To avoid inheriting `BASH_ENV` in a test, you can run the shell with a separate environment via an OS-supported tool, such as GNU `env -u BASH_ENV`. However, `env -u` is not available in every `env` implementation and must be verified on the target system.

~~~bash
# On systems where env supports -u; illustrates clearing only this variable.
env -u BASH_ENV bash --noprofile --norc -c \
    'printf "BASH_VERSION=%s\n" "$BASH_VERSION"'
~~~

Removing only `BASH_ENV` does not necessarily eliminate all parent configuration. If a hermetic environment is needed, use a container/test runner that explicitly documents which variables are kept.

### 17.3. `--rcfile` Does Not Automatically Turn Interactive into Login

`bash --rcfile ./test.rc -i` and `bash --login -i` can read different sets of startup files. Do not infer that a custom rc file is read in every mode just because the option is present; test using the exact actual invocation.

## 18. Bash Logout: `~/.bash_logout` Is Not a Startup File

A login Bash shell may read `~/.bash_logout` when the **login shell terminates** per corresponding semantics. It is not a file read when the shell starts.

~~~text
Login shell starts
      |
      v
Read startup login files
      |
      v
Run work/session
      |
      v
Login shell leaves session
      |
      v
May execute ~/.bash_logout
~~~

`~/.bash_logout` does not replace `trap cleanup EXIT` for short scripts, and certainly is not guaranteed to run when a process receives `SIGKILL` or the host loses power.

If a user places an important temp-file deletion command in `.bash_logout`, it will not cover non-login shells, child processes with independent lifecycles, or forcibly terminated sessions.

## 19. Environment Outside Bash: Terminal, PAM, systemd, and Parent Shell

Not every existing variable/path is created by Bash startup files. Other sources include:

| Source | What can it affect? | Why it is easily confused |
| --- | --- | --- |
| Terminal emulator | Choosing Bash, passing environment, enabling login mode | Two terminal apps create different shells |
| Parent shell | Exported variables, cwd, file descriptors | Child sees variables without reading rc |
| SSH server | Login shell, remote command, environment/TTY per policy | Interactive SSH and remote commands differ |
| Display/login manager/PAM | Session environment per system | Values exist before Bash runs |
| systemd service | Environment, WorkingDirectory, executable | Does not automatically run user login profile |
| CI runner/container | ENV/secret injection, PATH, shell invocation | Jobs use non-interactive shells by default |
| sudo/su | User identity, HOME, PATH, login mode per flags/policy | Same command runs under different environment |

Do not see an `APP_HOME` variable in the terminal and immediately credit `~/.bashrc`: it may have been exported from the parent shell or set in the session environment before Bash started.

### 19.1. `systemd` Services Do Not Load Dotfiles by Default

A systemd unit with `ExecStart=/path/to/script.sh` does not create an interactive login Bash before running. If the service needs `PATH` or configuration variables, use supported environment/service configuration mechanisms, or pass them to the process explicitly.

Similarly, cron and other schedulers normally use minimal environments. Scripts must work even without the aliases/prompts/history of an interactive terminal.

### 19.2. `su`, `sudo`, and `HOME` Must Be Verified

Commands like `su - user` and `sudo -i` can create environments/login shells according to options and system policies. However, `sudo command` or `su user -c command` does not always execute the exact same startup flow as an interactive login.

Do not guess startup purely from "having switched user." Determine the actual command being run, login/interactive flags, `HOME`, and the identity the process receives.
## 20. Diagnose the Current Shell Before Editing Configuration

A `PATH`/alias error often causes users to immediately open `~/.bashrc` and add a line. That approach can complicate the issue. Verify first **which shell**, **which mode**, and **which files are likely to be read**.

In the current Bash:

~~~bash
printf 'Bash version: %s\n' "${BASH_VERSION-unavailable}"
printf 'Program name: %s\n' "$0"
printf 'Flags: %s\n' "$-"

if [[ $- == *i* ]]; then
    printf 'Interactive: yes\n'
else
    printf 'Interactive: no\n'
fi

if shopt -q login_shell; then
    printf 'Login shell: yes\n'
else
    printf 'Login shell: no\n'
fi
~~~

This snippet is **read-only**, changing no configuration and launching no new login shell. It helps classify the session accurately into a cell of the login/interactive matrix.

### 20.1. Check Expected Files Without Sourcing Them

~~~bash
for candidate in \
    "$HOME/.bash_profile" \
    "$HOME/.bash_login" \
    "$HOME/.profile" \
    "$HOME/.bashrc"; do
    if [[ -r "$candidate" ]]; then
        printf 'Readable candidate: <%s>\n' "$candidate"
    else
        printf 'Absent/not readable: <%s>\n' "$candidate"
    fi
done
~~~

**A file existing/being readable does not mean Bash executed it in the current session.** This list only assists diagnostics. For instance, if `~/.profile` is readable while `~/.bash_profile` is also readable, normal login Bash chooses the first file and does not automatically read both.

The `[[ -r ... ]]` check is a preliminary permission test; it does not eliminate races, ACLs, or I/O errors when actually opening the file.

### 20.2. Check `PATH` and Resolved Commands

~~~bash
printf 'PATH=%s\n' "$PATH"
type -a git
command -v git
~~~

In environments where `PATH` contains sensitive locations, print this information only in controlled logs. `type -a` is a Bash builtin showing definitions/commands matching the name, including aliases/functions in applicable contexts; `command -v` shows how Bash resolves a command name.

Do not rely solely on `which`: it is often an external tool that may not know the shell's own functions/aliases in an equivalent way.

### 20.3. Do Not Dump All Variables in CI

~~~bash
# Do not do this in CI/production containing secrets:
# export -p
# env
# set
~~~

These commands can output tokens, credentials, and internal values. Print only **variables approved for disclosure** or report presence/absence without revealing values.

Example:

~~~bash
if [[ -n ${APP_HOME-} ]]; then
    printf 'APP_HOME is set and nonempty\n'
else
    printf 'APP_HOME is unset or empty\n'
fi
~~~

If a task needs to distinguish an **unset** variable from a variable **set to empty**, use an appropriate parameter expansion check rather than generic truthiness.

## 21. Expectation Table for Common Bash Invocations

Assuming you are invoking **Bash under the name Bash**, with no special remote-shell exception and no extra wrapper/sourced files:

| Invocation | Login? | Interactive? | Startup worth checking first |
| --- | --- | --- | --- |
| `bash` from a terminal with TTY stdin/stderr | No by default | Usually yes | `~/.bashrc` |
| `bash -i` | No by default | Yes | `~/.bashrc` |
| `bash --login -i` | Yes | Yes | `/etc/profile` + first user login profile |
| `bash --login -c 'cmd'` | Yes | No | Login startup files |
| `bash -c 'cmd'` | No | No | `BASH_ENV` if set |
| `bash script.sh` | No | No | `BASH_ENV` if set |
| `./script.sh` with Bash shebang | Usually no | No | `BASH_ENV` if present in environment |
| `bash --norc -i` | No by default | Yes | Skips user rc in applicable rc branch |
| `bash --noprofile --login -i` | Yes | Yes | Skips primary login profiles |
| `bash --rcfile ./test.rc -i` | No by default | Yes | `./test.rc` instead of user rc |
| Bash invoked under the name `sh` | Per invocation | Per invocation | `sh`/`ENV` rules instead of ordinary Bash matrix |

**The word *usually* is intentional.** TTY, symlink/executable name, terminal profile, init daemon, distro patches, and how Bash detects a remote shell can make real examples differ. Do not use this table as an inference tool instead of checking `shopt -q login_shell` and `$-` inside the process itself.

### 21.1. Direct Loading Path Differs from Indirect Loading Path

A login shell may load `~/.bashrc` because `~/.bash_profile` contains a `source` command, yet when describing Bash rules, that path must be drawn **under the profile node**:

~~~text
Login Bash
  |
  +--> /etc/profile
  |
  +--> ~/.bash_profile
           |
           +--> source ~/.bashrc  (if profile explicitly requests it)
                    |
                    +--> aliases, prompt, options ...
~~~

Similarly, `/etc/profile.d` participates only if explicitly loaded by system files or related distribution mechanisms.

### 21.2. "Order" Is Not Just Filename Order

Inside a startup file, code runs **in shell command-line order**, including other sourced files, called functions, and command substitutions. An earlier-loaded file can modify `PATH`, and then a later-loaded file overwrites `PATH`. Thus, the final environment state depends on **both file order and code content**.

## 22. Lab: Testing Interactive RC Without Editing Real `~/.bashrc`

In a test directory you create yourself, you can use `--rcfile` to load a temporary rc file for an **interactive non-login Bash**:

~~~bash
lab=$(mktemp -d) || exit 1

printf '%s\n' \
    'printf "TEST_RC_LOADED\n" >&2' \
    'LAB_RC=from_test_rc' \
    > "$lab/test.rc"

# Should be run in a separate interactive terminal.
bash --rcfile "$lab/test.rc" -i
~~~

In this child shell, inspect:

~~~bash
printf 'LAB_RC=%s\n' "${LAB_RC-unset}"
shopt -q login_shell
printf 'login check status=%s\n' "$?"
~~~

When done, use `exit` to **leave the child shell** and return to the parent shell. Do not delete the lab directory while the child Bash still needs that file.

**Note:** `bash -i` without a real terminal may print a job control warning. This does not prove the rc file is wrong; interactive commands require a suitable terminal. The exercise should take place in a separate test session, not in a production CI job.

### 22.1. Why Not Edit `~/.bashrc` to Test?

A syntax error in `~/.bashrc` can break **every** new terminal, and a misplaced `exit` or `exec` command can drop your session. Using `--rcfile` in a lab reduces the blast radius and avoids breaking user configuration.

### 22.2. The Lab Does Not Replace System File Verification

`--rcfile` tests the interactive rc loading path; it **does not fully simulate all `/etc/profile` or SSH login behaviors**. To study full login startup, use a dedicated test user/container/VM with appropriate configuration permissions, without editing the `/etc/profile` of your working machine just to measure order.

## 23. Startup File Layout Model to Reduce Duplication

A maintainable architecture can have three layers:

~~~text
Environment for login session
  ~/.profile or ~/.bash_profile
       |
       +-- Export permitted shared variables
       |
       +-- If interactive Bash:
              source ~/.bashrc

Interactive configuration for Bash
  ~/.bashrc
       |
       +-- Guard: run interactive content only when i is in $-
       +-- Aliases, prompt, completion, history
       +-- Small interactive functions with few side effects

Application/script configuration
  ./config/app.conf or explicit CLI/CI variables
       |
       +-- Script parses and validates
       +-- Does not need personal terminal dotfiles
~~~

### 23.1. Bash Login Profile Example

~~~bash
# ~/.bash_profile (illustrative template, do not auto-write to machine)

# Non-sensitive login environment:
export LANG='en_US.UTF-8'

# Only for interactive Bash.
case $- in
    *i*)
        if [[ -r "$HOME/.bashrc" ]]; then
            . "$HOME/.bashrc"
        fi
        ;;
esac
~~~

In real environments, setting `LANG` must be based on **installed and permitted** locales rather than blindly copying an illustrative value. If the OS already manages locale well, there is no need to override it in the user profile.

### 23.2. `.bashrc` Example

~~~bash
# ~/.bashrc (illustrative template)

# Do not print or run interactive utilities in non-interactive shells.
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -l'

# Configure prompt only if the shell needs and supports it.
PS1='demo:\w\$ '
~~~

The syntax `PS1='demo:\w\$ '` is a prompt string for Bash; it is not a path or a command to pass to child scripts.

### 23.3. Do Not Create Circular Sourcing Between `.bashrc` and `.bash_profile`

If `.bash_profile` sources `.bashrc`, and `.bashrc` sources `.bash_profile`, an infinite load loop or repeated `PATH` appending can occur. Choose one clear dependency direction: **profile → rc** when login + interactive, without letting rc circle back to profile.

### 23.4. Edit Dotfiles Only When You Have a Rollback Path

Before editing a real startup file, maintain a controlled backup, syntax-checking tools, and another still-logged-in terminal. Do not add commands that modify system data or call remote services directly inside startup files without timeouts and failure handling.
## 24. Bash Startup and PowerShell Profiles Do Not Share the Same Order

This module distinguishes Bash from PowerShell in automation, so avoid a false translation: **PowerShell does not use `~/.bash_profile`, `~/.bashrc`, or `BASH_ENV` under Bash rules**.

PowerShell has its own profile system; for example, the `$PROFILE` variable points to the user/current-host profile path depending on context, and has all-users/current-user/all-hosts/current-host variants. The profile loading mechanism depends on the host and options such as `-NoProfile`.

~~~powershell
# Read-only inspection, does not modify files:
$PSVersionTable.PSVersion
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

Comparison table:

| Purpose | Bash | PowerShell |
| --- | --- | --- |
| Interactive user shell setup | `~/.bashrc` in applicable branch | PowerShell profile per user/host |
| Login setup | `/etc/profile` and first user login profile | No direct mapping to Bash order |
| Non-interactive startup injection | `BASH_ENV` in appropriate Bash branch | Does not use `BASH_ENV` like Bash |
| Skip profile for a run | `--noprofile` / `--norc` per startup type | `-NoProfile` |
| Run standalone script | `bash script.sh`, Bash shebang | `pwsh -File file.ps1` or `& ./file.ps1` |
| Load library functions | `source ./lib/helpers.sh` | `. ./lib/helpers.ps1` or `Import-Module` |

**Do not assume** `pwsh -NoProfile` has the exact same effect as `bash --noprofile --norc`; each shell has its own engine, environment sources, and configuration scopes.

### 24.1. Same `PATH` Concept, Yet Symbols/Path Separators Differ

On Unix-like systems, the `PATH` list is normally separated by `:`; on Windows, the `PATH` environment variable normally uses `;`. PowerShell on both platforms uses `$env:PATH` syntax rather than Bash's `export PATH=...`.

The key takeaway in this lesson is not memorizing every PowerShell file, but **not using Bash profile names to explain the startup behavior of another shell**.

## 25. Security: Startup Files Are Executable Code

A startup file can contain arbitrary shell commands. It is a trust boundary, not a pure-data configuration file:

~~~bash
# These operations should not run automatically at startup unexpectedly:
# curl ... | bash
# eval "$UNTRUSTED_TEXT"
# source "$DOWNLOAD_DIR/startup.sh"
~~~

Besides changing `PATH`, startup code can read personal files, print secrets, download programs, open network connections, or inject output into another tool's stdout. Therefore:

1. Verify **ownership and write permissions** of startup files and parent directories.
2. Do not source files modifiable by others without controls.
3. Do not let `BASH_ENV` point to a path taken directly from unvalidated user input.
4. Do not place untrusted writable directories at the front of `PATH` for privileged scripts.
5. Do not automatically run code downloaded over the network every time a shell opens.
6. Do not print full environments/secrets in startup debugging.
7. Clearly define which startup files are allowed to set aliases, `PATH`, traps, and shell options.
8. Minimize side effects: avoid creating/deleting files, sending requests, calling `sudo`, or waiting for input.

### 25.1. `BASH_ENV` Is Especially Sensitive in Automation

An environment variable injected into a job/container can cause every eligible non-interactive Bash instance to execute a file before the main command. This can be used legitimately for test harnesses, but is also a **risk of unintended code loading**.

For jobs handling sensitive data, it is better to pass application config via validated CLI/variables or call an explicit init script, rather than relying on a `BASH_ENV` inherited from a broad uncontrolled environment.

### 25.2. `BASH_ENV` Is Not a Safe Mechanism for User-Uploaded `.env` Files

A file looking like:

~~~text
APP_MODE=development
REPORT_DIR=./reports
~~~

may look like data, yet if someone adds a shell command, `source` or `BASH_ENV` can run that command. With untrusted data, use a configuration-format parser with schema and validation; do not evaluate the file as shell code.

### 25.3. Startup Changing Shell Options Can Cause Unpredictable Bugs

Setting `set -e`, `set -u`, `set -o pipefail`, or `shopt` in a startup file can alter how scripts handle errors, word splitting, and globbing if executed in the same shell. A script needing these options should **declare and control them in its entry-point**, rather than hoping a profile set them.

In environments where `SHELLOPTS`/`BASHOPTS` are inherited, you also need to know the conditions under which Bash imports those settings; do not assume a new process always matches one started from a clean environment.

## 26. Case Study: "Works in Terminal, CI Reports Command Not Found"

Suppose a developer installs `mytool` in `$HOME/.local/bin` and adds the `PATH` in `~/.bashrc`. In an interactive terminal, the command:

~~~bash
mytool --version
~~~

works. Yet when the CI runner executes:

~~~bash
bash -c 'mytool --version'
~~~

it reports "command not found."

**Analysis:**

1. The interactive non-login terminal may have read `~/.bashrc`, adding `$HOME/.local/bin` to `PATH`.
2. Non-interactive CI Bash **does not automatically read `~/.bashrc`** along the standard branch.
3. CI may also have a different `HOME`, a different container image, or lack `mytool` installed.
4. Even if the tool is on the machine, CI's `PATH` may still omit that directory.
5. Even when `PATH` is added, the tool version might differ; inspect the executable actually resolved.

### 26.1. Diagnose Before Fixing

In a CI job, if diagnostic logging is permitted:

~~~bash
printf 'Bash=%s\n' "${BASH_VERSION-unavailable}"
printf 'Flags=%s\n' "$-"

if shopt -q login_shell; then
    printf 'Login=yes\n'
else
    printf 'Login=no\n'
fi

if command -v mytool >/dev/null 2>&1; then
    printf 'mytool was found\n'
else
    printf 'mytool is unavailable\n' >&2
fi
~~~

This checks root cause **without blindly modifying `PATH`**. If you need to verify the exact executable location, inspect `command -v mytool` in logs containing no sensitive data.

### 26.2. Controllable Fixes

- Install the right tool version in the CI image/job.
- Declare the tool path via reviewed environment/CI step configuration.
- Check `command -v mytool` and `mytool --version` before business logic.
- If the script runs across environments, accept the executable path via validated CLI/config.
- Do not simply change every CI command to `bash -lc` to force running user profiles; doing so can introduce uncontrolled side effects into CI.

### 26.3. Why `bash -lc` Sometimes "Fixes It" Yet Is a Poor Fix

`bash -lc` requests login startup, which may load `PATH` from a profile. That makes the tool discoverable, yet also pulls in system/user login file execution, which can alter locale, shell options, or write to stdout. It also depends on the CI account. Choose this route only if **the environment contract genuinely requires a login shell**, and you have inspected the startup contents.

## 27. Common Startup Configuration Mistakes

| Symptom | Possible cause | Check / Fix |
| --- | --- | --- |
| Login Bash does not see changes in `~/.profile` | `~/.bash_profile` exists first and was chosen | Identify the first readable user profile |
| Opening a new terminal tab shows different `PATH` than SSH | Terminal opens non-login; SSH has different login/remote behavior | Measure login + interactive flags in both places |
| `~/.bashrc` does not run with `bash -c` | Non-interactive Bash does not automatically read rc | Declare environment/script dependencies explicitly |
| `~/.bashrc` runs during SSH remote command | Remote-shell exception or another file sources rc | Inspect invocation and interactive guard |
| Command works in terminal but missing in CI | CI `PATH`/installation/config differs | Inspect `PATH`, executable, image |
| Alias works at prompt but not in shell script | Aliases are not a stable interface in non-interactive Bash | Use explicit functions/executables |
| `PATH` gets the same directory added multiple times | Profile sources rc or rc is sourced repeatedly | Use non-duplicating guards/logic and review dependencies |
| `bash --norc` still has environment changes | Variables exported from parent or `BASH_ENV` | Control environment, not just rc option |
| `bash --login -c` prints unexpected greeting | Login profile prints text regardless of interactive mode | Separate diagnostic output, guard interactive code |
| `#!/bin/sh` script fails on `[[` or arrays | `/bin/sh` is not Bash or runs in sh mode | Choose proper shebang/syntax |
| `/etc/bash.bashrc` missing on another machine | Path depends on distro/build | Do not assume system rc files are identical |
| Slow login startup | Startup runs network/heavy commands | Move out of startup or cache safely |
| New shell changes directory automatically | Startup contains `cd` | Remove side effect or run only intentionally |
| SSH protocol breaks due to welcome line | Startup writes stdout during remote command | Log only interactively or to stderr as appropriate |
| `BASH_ENV` exported session-wide | Multiple children load unintended code | Scope assignment per command; remove global export |
| Config works in Bash but not PowerShell | Profile mechanism and syntax differ | Use corresponding profiles/modules per shell |

### 27.1. Avoid Fixing Symptoms by Sourcing Everything

An anti-pattern:

~~~bash
# Do not prepend to the top of every script:
# source /etc/profile
# source "$HOME/.bash_profile"
# source "$HOME/.bashrc"
~~~

This can double-load files, duplicate `PATH`, run alias/prompt code in non-interactive contexts, and alter shell options. Startup files already have conditional rules; scripts should **explicitly load only the application libraries they need**, rather than bundling all profiles together as a workaround.

### 27.2. Is the Issue an Input Problem or a Bash Startup Problem?

If a script cannot see `APP_TOKEN`, ask: is the token expected to be provided by CLI/secret manager/CI environment, or inside `~/.bashrc`? Not every missing variable requires editing Bash startup. For secrets, the right approach is usually an organization-approved secret distribution mechanism, rather than putting passwords directly in dotfiles or echoing them to logs.
## 28. Practice Exercises and Scenario Questions

### Exercise A — Classifying Login and Interactive

Given four invocations:

~~~bash
bash -i
bash --login -i
bash -c 'printf "hello\n"'
bash --login -c 'printf "hello\n"'
~~~

Determine **login?** and **interactive?** for each invocation.

**Answer:**

| Invocation | Login? | Interactive? |
| --- | --- | --- |
| `bash -i` | No by default | Yes |
| `bash --login -i` | Yes | Yes |
| `bash -c '...'` | No | No |
| `bash --login -c '...'` | Yes | No |

Note: external options/symlink wrappers may add context; this is how the illustrative invocations are classified.

### Exercise B — Three User Profiles: Which File Wins?

In `HOME`, all three exist:

~~~text
~/.bash_profile
~/.bash_login
~/.profile
~~~

All three are readable. Which file does login Bash automatically select first? Does it automatically read the other two?

**Answer:** It selects `~/.bash_profile`. Bash **does not automatically** read `~/.bash_login` and `~/.profile` afterward. They run only if the selected file or another mechanism explicitly sources them.

### Exercise C — Does `.bashrc` Run Automatically in a Login Shell?

Suppose `~/.bash_profile` has no line sourcing `~/.bashrc`. When `bash --login -i` starts, does Bash automatically read `.bashrc` under the default login branch?

**Answer:** No. It reads login startup files; if you want rc to run as well, the profile must explicitly source it or another intentional mechanism must do so.

### Exercise D — Checking Interactive Mode Properly

Why is this snippet generally more reliable than `[[ -n $PS1 ]]`?

~~~bash
case $- in
    *i*) echo interactive ;;
    *)   echo non-interactive ;;
esac
~~~

**Guidance:** `$-` contains the interactive flag `i` per Bash's state. `PS1` can be set even in non-interactive contexts; checking terminal `-t` is also not identical to the interactive flag.

### Exercise E — What Does `BASH_ENV` Mean?

~~~bash
BASH_ENV='/tmp/my-test-env.sh' bash -c 'echo hi'
~~~

**Question:** Where does Bash look for the file? Does it automatically search for `my-test-env.sh` in `PATH`? Is that file pure data configuration?

**Answer:** At the pathname determined from `BASH_ENV`, **not searched via `PATH`**. The file is executed as **shell code**, so its source must be trusted. The example pathname is illustrative only; do not run it if the file is not under your control.

### Exercise F — Do Scripts Inherit Aliases from the Terminal?

A user creates `alias ll='ls -l'` in `~/.bashrc`. Can a script run via `bash ./script.sh` use `ll` automatically?

**Answer:** Cannot be assumed. Non-interactive Bash normally does not read rc; alias expansion also has its own rules. Scripts must call explicit commands/functions rather than relying on interactive aliases.

### Exercise G — Export vs Source

If the terminal has:

~~~bash
export APP_MODE=testing
~~~

and then invokes `bash -c 'printf "%s\n" "$APP_MODE"'`, can the child Bash see the value without sourcing `.bashrc`?

**Answer:** Yes. This is **environment inheritance**, and does not prove the child Bash read a user startup file. If the variable is not exported, the child normally will not see it.

### Exercise H — `PATH` Duplicated Multiple Times

In `~/.bash_profile`, a user sources `~/.bashrc`, and `.bashrc` prepends `"$HOME/.local/bin"` to `PATH` every time it is read. After several loads, `PATH` grows longer. How do you fix the architecture?

**Guidance:** Designate a clear place to set `PATH` and avoid duplicates via membership checks, do not create circular sourcing, and do not add empty directories. For CI/services, configure `PATH` separately instead of relying on rc.

### Exercise I — SSH Remote Command Produces Unusual Output

A tool invokes SSH to run a remote script and expects a JSON object. The output received starts with "Welcome!". Why?

**Guidance:** A startup file may have been loaded due to the SSH/remote-shell exception, or a wrapper/profile explicitly printed to stdout. Inspect the remote invocation, guard interactive content, and separate diagnostics from stdout.

### Exercise J — `.profile` of `sh` Differs from `.bash_profile`

Bash is invoked under the name `sh` in login mode. Should you assume it reads `~/.bash_profile`?

**Answer:** No. Bash-in-sh-mode has login rules based on `/etc/profile` and `~/.profile`, while targeting POSIX mode. On real machines, however, `sh` may be an interpreter other than Bash; identify it first.

### Exercise K — Does `--norc` Guarantee a Clean Environment?

A script is run via:

~~~bash
bash --noprofile --norc -c 'printf "ready\n"'
~~~

but the parent environment has `BASH_ENV` pointing to a file containing code. Can you claim this Bash instance is guaranteed not to load startup code?

**Answer:** No. `--norc` and `--noprofile` target different startup branches; non-interactive Bash can still be affected by `BASH_ENV` and inherited environment in applicable contexts.

### Exercise L — Distinguishing Login Shell and Terminal

Two terminal apps both run Bash, yet one enables "Run as login shell" and the other disables it. Why might they receive different `PATH`/aliases?

**Guidance:** Different startup files are chosen: login profile versus non-login rc. If the login profile sources rc, some settings may match, yet that does not prove Bash automatically reads both in every case.

### Exercise M — `bash -c` Does Not Automatically Load Interactive RC

Given:

~~~bash
bash -c 'printf "flags=<%s>\n" "$-"'
~~~

Does it have the `i` flag? Is `~/.bashrc` read by default along the normal path?

**Answer:** Normally there is no `i` and `~/.bashrc` is not read automatically. If the environment has `BASH_ENV` or a special remote-shell exception, examine separately.

### Exercise N — Choosing the Right Place for Application Config

A service requires a fixed `APP_DATA_DIR` variable; the operator adds `export APP_DATA_DIR=...` to `~/.bashrc` and finds the service still does not see it. What should be done?

**Guidance:** Configure the variable in the service manager/unit/runner or pass it to the process per contract; do not expect a service to read interactive shell rc files.

### Exercise O — Why Should Startup Not Print to Stdout?

A login profile file contains:

~~~bash
printf 'Starting application...\n'
~~~

Why can this line cause errors in automated tools invoking login Bash to retrieve data?

**Guidance:** Unschematized output mixes into the real command's stdout. User messages must be gated on interactive mode or diagnostics moved to an appropriate stream, avoiding extraneous text in data protocols.

## 29. Self-Check True/False Table

| Statement | True/False | Brief explanation |
| --- | --- | --- |
| "Every Bash automatically runs ~/.bashrc" | False | Depends on interactive/login and exceptions |
| "Login and interactive are the same state" | False | Two independent axes |
| "Login Bash reads all three user profiles" | False | Only the first readable file |
| "/etc/profile is normally checked before user login profiles" | True | Per login startup branch |
| ".bash_profile can explicitly source .bashrc" | True | That is a command in the profile, not automatic loading |
| "BASH_ENV is a path for loading code in eligible non-interactive Bash" | True | Depends on invocation conditions |
| "BASH_ENV looks up filenames via PATH" | False | Uses pathname, not PATH lookup |
| "sh's ENV is always synonymous with Bash's BASH_ENV" | False | Different startup modes |
| "bash --login -c can be non-interactive" | True | `-c` does not automatically enable flag `i` |
| "--norc removes all exported environment variables too" | False | Variables can still be inherited |
| "Bash invoked as sh reads .bash_profile per normal Bash rules" | False | Has its own sh/POSIX startup mode |
| ".bash_logout is a startup file" | False | Related to logout per context |
| "SSH commands always read ~/.bashrc" | False | Has exceptions/conditions depending on invocation |
| "Terminals always open shells in login mode" | False | Depends on app/OS configuration |
| "CI scripts must source all dotfiles to get PATH" | False | Should supply environment/dependencies explicitly |
| "PowerShell profiles have the same order as Bash dotfiles" | False | Different mechanisms/paths |

## 30. Checklist Before Editing or Relying on Bash Configuration

- [ ] Have I verified the actual executable is Bash, not `sh`/PowerShell or another shell?
- [ ] Is the current shell in **login mode** or not (e.g., `shopt -q login_shell`)?
- [ ] Does the shell have the **interactive flag `i`** in `$-`?
- [ ] Have I identified the exact matching cell in the login/interactive matrix?
- [ ] Do I remember login Bash checks `/etc/profile` before user login profiles?
- [ ] Do I understand Bash chooses the **first readable file** in `.bash_profile` → `.bash_login` → `.profile`?
- [ ] Am I avoiding assuming a login shell automatically reads `~/.bashrc`?
- [ ] If the login profile sources rc, is interactive/non-interactive behavior controlled?
- [ ] Do I know `~/.bashrc` belongs to the interactive non-login Bash branch under primary rules?
- [ ] Am I avoiding prompts, aliases, completions, or input-waiting commands in unnecessary non-interactive startup scripts?
- [ ] Am I avoiding relying on `~/.bashrc` to supply dependencies to CI/services?
- [ ] Do I know `BASH_ENV` can load code before non-interactive Bash, and does not search via `PATH`?
- [ ] Do `BASH_ENV`, `ENV`, and startup paths come from trusted sources?
- [ ] Did I distinguish Bash invoked as `sh` and `bash --posix` from ordinary Bash?
- [ ] Did I consider remote-shell/SSH exceptions rather than assuming all SSH commands behave identically?
- [ ] Do I understand which branches `--login`, `-i`, `--noprofile`, `--norc`, and `--rcfile` affect?
- [ ] Do I know `--noprofile --norc` **does not** automatically clear inherited environment?
- [ ] Am I avoiding treating `/etc/bash.bashrc` or `/etc/profile.d` as mandatory portable Bash mechanisms?
- [ ] Have I verified final `PATH` and real executables via `type -a`/`command -v`?
- [ ] Does `PATH` config avoid empty directories, dots, and untrusted entries?
- [ ] Have duplicate `PATH` entries been avoided when sourcing rc multiple times?
- [ ] Do startup files avoid emitting greetings to stdout of jobs requiring schema-compliant output?
- [ ] Do startup files avoid making network calls, calling `sudo`, or performing unnecessary data-modifying actions?
- [ ] Are secrets kept out of easily readable dotfiles and debug logs?
- [ ] Do I distinguish environment inheritance from a parent shell from a child loading startup files?
- [ ] Have I refrained from editing `/etc/profile`, `~/.bashrc`, or active profiles just to test without rollback?
- [ ] Does my lab use separate directories/files without altering production dotfiles?
- [ ] Have login/non-login and interactive/non-interactive cases been tested per target?
- [ ] For PowerShell, am I using its own profile mechanism rather than translating Bash order directly?
- [ ] When bugs appear only in CI/SSH/services, did I inspect how the program is launched before editing `PATH`?

**Conclusion:** Bash startup configuration order is not a single list of files run for every session. **Login Bash** reads `/etc/profile` and then the **first readable file** among `~/.bash_profile`, `~/.bash_login`, and `~/.profile`. **Interactive non-login Bash** typically reads `~/.bashrc`. **Non-interactive Bash** can use `BASH_ENV`, while Bash invoked as `sh`/POSIX mode and certain remote connections follow separate rules. Bash does not automatically load `~/.bashrc` in the login branch; if it appears, look for a `source` call from a profile or supplemental mechanism. Only by separating **login**, **interactive**, **inherited environment**, and **indirectly sourced files** can you place `PATH`/aliases/config in the right spot, keep CI scripts reproducible, and prevent unintended startup code execution.
