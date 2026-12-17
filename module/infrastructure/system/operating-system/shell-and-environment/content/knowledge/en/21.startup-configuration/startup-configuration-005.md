# Differences When Invoking Bash as sh or in POSIX Mode

> **Chapter:** Startup Configuration  
> **Scope:** Explore how Bash selects POSIX compatibility mode when invoked as `sh`, via `bash --posix`, or when enabling `set -o posix`; compare startup file loading order across **login**, **interactive**, and **non-interactive** shells. This lesson focuses on Unix/Linux and compatible environments, while also noting differences with PowerShell to avoid carrying configs from one system to another by mistake.

## 1. Why Does the Same Bash Start Up Differently?

A shell can be the exact same Bash program yet be invoked in multiple ways:

~~~text
                   Bash Program Binary
                            |
               +------------+-------------+
               |            |             |
              bash          sh        bash --posix
               |            |             |
       Ordinary Bash    sh behavior    POSIX mode
           mode        + POSIX mode   from startup
               |            |             |
       .bash_profile?    .profile?      ENV?
       .bashrc?           ENV?         (interactive)
       BASH_ENV?       (interactive)
~~~

**Three decision layers** act at once:

1. **Which exact executable is running?** The name `sh` can point to Bash, dash, ash, or another shell.
2. **How does Bash recognize the invocation name and options?** Invoking as `sh` differs from invoking `bash`; `--posix` requests POSIX mode.
3. **What kind of shell is the process?** *Login* vs *non-login* and *interactive* vs *non-interactive* change which startup files are read.

Failing to separate these three layers leads to common surprises: aliases work in a terminal yet scripts do not see them; `PATH` in the terminal differs from CI; or `.bashrc` is read when logging in via Bash yet skipped when Bash runs under the name `sh`.

### 1.1. Learning Objectives

After this lesson, you will be able to:

- Recognize cases where `/bin/sh` is **not** Bash, and avoid inferring from the name `sh` that the shell supports Bash features.
- Distinguish **Bash's POSIX mode** from a shell supporting strictly the POSIX feature set.
- Build startup file tables for ordinary Bash, Bash invoked as `sh`, and Bash started with `--posix`.
- Use `$-`, `$0`, `BASH_VERSION`, `shopt -oq posix`, and `shopt -q login_shell` in the right contexts.
- Choose the right locations for `PATH`, aliases, prompts, and environment variables instead of sourcing every startup file.
- Write scripts independent of unexpected startup files, without running Bash syntax beneath a `#!/bin/sh` shebang.
- Experiment using child processes and isolated temporary directories without editing real `~/.bashrc` or `~/.profile`.

**Prerequisites:** Basic understanding of shells, `PATH`, environment variables, `export`, quoting, terminals, and shebangs. The examples below do not require administrative privileges.

## 2. First: The Name `sh` Does Not Guarantee the Executable Is Bash

### 2.1. `/bin/sh` Is an Interface, Not a Fixed Product

On Unix systems, `sh` is typically a shell name aiming for POSIX compatibility. It may be:

| Illustrative environment | `sh` may point to | Consequence |
|---|---|---|
| Some Linux distributions | dash | Lacks Bash arrays, `[[ ... ]]`, or Bash's `source`. |
| Other Linux systems | Bash, BusyBox ash, or another shell | Extension set depends on the actual executable. |
| macOS and Unix variants | A system-selected shell implementation | Do not assume same version/mode as interactive Bash. |
| WSL | The Linux distribution's shell inside WSL | Not Windows PowerShell or `cmd.exe`. |
| Git Bash/MSYS2/Cygwin | Shell belonging to that runtime | Paths, executables, and startup depend on the specific environment. |

These examples are **possibilities**, not guarantees for every OS/version. When you need certainty on the current machine, inspect the actual executable and behavior.

### 2.2. Observing Without Changing Configuration

~~~sh
command -v sh
command -v bash
~~~

`command -v` reports how the **current** shell resolves the command name; it is not sufficient to confirm the executable file's contents or final symlink chain. On systems with `ls`, you can also inspect:

~~~sh
ls -l /bin/sh
~~~

Results vary by system. On some, `/bin/sh` is a symlink to `dash`; on others, it points to Bash; on others, the command found via `PATH` is in a different location. Do not automatically change the `/bin/sh` symlink on a machine just to "make the lesson pass": that change can break system scripts.

### 2.3. `BASH_VERSION` Is Evidence of Bash, Not of Normal vs POSIX Mode

~~~sh
sh -c 'printf "BASH_VERSION=<%s>\n" "${BASH_VERSION-}"'
~~~

If the executable is actually Bash, `BASH_VERSION` typically has a value. If `sh` is dash/ash, the variable may be empty. However, **Bash sets `BASH_VERSION` in POSIX mode too**: seeing this variable does not prove you are in ordinary Bash mode.

To detect **POSIX mode**, check using Bash's own mechanism; do not infer from `$0` or `BASH_VERSION` alone.

## 3. Distinguishing Login, Interactive, and Non-Interactive

The three shell attributes do not lie on a single axis.

### 3.1. Login Shell

A shell launched as a **login shell** by an application/OS mechanism or shell option. For example, in Bash:

~~~bash
bash --login
~~~

A login shell can be **interactive** (login terminal) or **non-interactive** (invoked by a tool/option with a command). Login **does not** mean "a user is typing at a terminal."

### 3.2. Interactive Shell

An interactive shell typically reads commands from a user, has a prompt, and enables behaviors like job control and history when turned on.

In Bash:

~~~bash
case $- in
    *i*) printf '%s\n' 'interactive' ;;
    *)   printf '%s\n' 'non-interactive' ;;
esac
~~~

`$-` contains the shell's active flags; the letter `i` indicates interactive mode in Bash and many compatible shells. It **does not** tell you whether the shell is a login shell.

### 3.3. Non-Interactive Shell

A shell running a script or a command via `-c` is usually non-interactive:

~~~sh
sh -c 'printf "flags=<%s>\n" "$-"'
bash -c 'printf "flags=<%s>\n" "$-"'
~~~

The two outputs may differ, yet usually **neither contains `i`**. Do not assume a script run via CI, cron, a container, or `ssh remote-command` will read `~/.bashrc` like a personal terminal.

### 3.4. Four Combinations to Remember

| Type | Conceptual example | Has prompt? | Automatically reads startup files? |
|---|---|---|---|
| Login + interactive | Login terminal running a login shell | Usually yes | Depends on shell type and mode. |
| Login + non-interactive | Bash invoked with `--login -c` | No | Has its own login rules. |
| Non-login + interactive | Opening Bash inside an existing terminal shell | Yes | Usually differs from a login shell. |
| Non-login + non-interactive | `bash -c`, `#!/bin/bash` script | No | May use `BASH_ENV` in ordinary Bash. |

**Do not say "a login shell reads `.bashrc`" as a general rule.** Login Bash reads profile files; many systems **choose** to source `.bashrc` inside `.bash_profile`, yet that is user/distribution configuration content, not mandatory Bash behavior.

## 4. Three Ways to Enable POSIX Mode and Their Timing

| Invocation | Starts in POSIX mode? | Startup files selected by |
|---|---|---|
| `bash --posix` | Yes, right from Bash startup. | Bash POSIX mode rules. |
| `POSIXLY_CORRECT=1 bash` | Yes when variable is present in environment at Bash startup. | Bash startup rules in POSIX mode. |
| `bash -c 'set -o posix; ...'` | Not at startup time; switches mode **after** the `set` command runs. | Startup was already decided before `set`. |
| Bash invoked with basename `sh` | Bash simulates historical `sh` startup and then switches into POSIX mode after startup. | Bash **invoked as sh** rules. |

Two distinct things must always be separated:

1. **Selecting which startup files are read.**
2. **Whether POSIX mode is active while executing commands.**

`set -o posix` changes behavior **from the moment it is called**, without turning back time to alter `.bashrc` already read or automatically re-read `ENV`.

### 4.1. POSIX Mode Does Not Turn Bash into `dash`

Bash in POSIX mode is still Bash. Many Bash syntax extensions can still parse and run; POSIX mode mainly alters specific Bash-defined behaviors to align closer with POSIX, rather than **stripping all Bash extensions**.

Therefore:

~~~bash
bash --posix -c 'printf "version=%s\n" "$BASH_VERSION"'
~~~

still prints the Bash version. However, a script using `[[ ... ]]`, arrays, or `source` **does not become POSIX-portable** merely because it runs under `bash --posix`. If portability is required, test with target shells such as `dash`/`ash`/POSIX `sh` rather than only Bash POSIX mode.

## 5. Bash Invoked as `bash`: Default Startup Files

Which files are read is a **Bash rule**, while what goes inside the files is managed by the user/distribution. Bash does not itself "require" `.bash_profile` to source `.bashrc`.

### 5.1. Decision Table for Ordinary Bash

| How Bash is started | Startup files Bash typically considers | Notes |
|---|---|---|
| Login shell | `/etc/profile`, then **the first existing and readable file** among `~/.bash_profile`, `~/.bash_login`, `~/.profile`. | Does not read all three files in `HOME` by default. |
| Interactive, non-login | `~/.bashrc`. | Usually holds aliases, prompts, interactive customizations. |
| Non-interactive, non-login | File pointed to by `BASH_ENV` if this variable has an appropriate value. | Does not read `~/.bashrc` by default. |
| Non-interactive with `--login` | Login startup files listed above. | Login and interactive are two independent concepts. |

**Important exception:** Bash has special logic when detecting it was launched non-interactively by a login/remote shell daemon (such as certain `sshd` contexts), where it may read `~/.bashrc`. Do not treat this case as a guarantee for all SSH, container, or CI runs; it still depends on how the process is created and how Bash is invoked.

### 5.2. Why Might Login Shells See Aliases from `.bashrc`?

Suppose someone chooses to put into `~/.bash_profile`:

~~~bash
# Example profile content; DO NOT overwrite real files blindly.
if [ -r "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
~~~

Then login Bash reads the profile, and **the profile itself** reads `.bashrc`. Without an equivalent line, login Bash does not automatically read `.bashrc` simply because that filename exists.

`.bashrc` content should normally have a guard to prevent interactive commands from running in non-interactive shells if sourced elsewhere:

~~~bash
case $- in
    *i*) : ;;         # Interactive shell.
    *) return ;;      # Valid only when the file is being sourced.
esac
~~~

`return` in the example applies because this is content of **a sourced file**. Do not copy this snippet into a standalone executable script intending it to act like `exit`; handling must match the file's purpose.

### 5.3. `--noprofile` and `--norc`

Bash provides options to skip the respective sets of startup files:

~~~bash
# Do not read login-style startup files:
bash --noprofile --login -c 'printf "login command ran\n"'

# Do not read ~/.bashrc in interactive non-login Bash:
# bash --norc -i
~~~

Example commands should be run in child processes; the `bash --norc -i` line is commented out because uncommenting it opens a new interactive shell. `--noprofile` and `--norc` do not mean "disable every configuration source": environment, shell options, command-line arguments, and application behavior still exist.

### 5.4. `BASH_ENV` in Non-Interactive Bash

When ordinary Bash runs non-interactively, it can read the file specified by `BASH_ENV`:

~~~bash
# Conceptual pattern: test.sh must be a file you created and control.
# BASH_ENV=/absolute/path/to/noninteractive-init.sh bash ./test.sh
~~~

Bash expands the value of `BASH_ENV` to obtain a filename; **it does not search `PATH` for this file**. This is Bash-specific behavior, not a POSIX rule requiring every `sh` script to read `BASH_ENV`.

Do not put commands requiring a terminal/TTY, launching session managers, or printing verbose messages into the file pointed to by `BASH_ENV`: such commands can break JSON/CSV output of non-interactive programs.

## 6. Bash Invoked as `sh`: Startup per `sh` Conventions

If the **actual executable is Bash** yet Bash is launched under basename `sh`, it attempts to mimic historical `sh` shell startup while conforming to POSIX.

### 6.1. Primary Table for Bash Invoked as `sh`

| Shell type | Files read by Bash invoked as `sh` | Not read by default |
|---|---|---|
| Login (interactive or non-interactive with `--login`) | `/etc/profile` and `~/.profile`. | `~/.bash_profile`, `~/.bash_login`. |
| Interactive non-login | File whose name is expanded from `ENV`, if configured. | `~/.bashrc` and `BASH_ENV` under this startup rule. |
| Non-interactive non-login | Reads no user startup files under this mechanism. | `~/.bashrc`, `BASH_ENV`, and `ENV`. |

**Ordering when login + interactive:** profile files are evaluated under login rules, and `ENV` configuration may also participate in the interactive shell initialization stage. Do not use a "reads strictly one file" table to draw conclusions when the shell has both properties simultaneously.

### 6.2. Special Milestone: POSIX Mode Is Enabled After Startup

When Bash is invoked as `sh`, it applies `sh`-appropriate startup rules **first**, and then switches into POSIX mode. Consequences:

- Code inside startup files read **before the POSIX-mode switch** may observe pre-POSIX-mode Bash behavior in specific contexts.
- Commands typed/run by the user **after initialization** normally execute in POSIX mode.
- If a profile file runs `set -o posix` itself, that is the file's own decision and does not change the initial shell-detection principle.

Hence, with the very same Bash executable, `bash --posix` and Bash under the name `sh` do not necessarily read the same startup files, nor do they necessarily have the same **timing** for enabling POSIX mode.

### 6.3. The `ENV` File Is Not `BASH_ENV`

The two variable names look very similar, yet their roles differ:

| Variable | Ordinary Bash | Bash invoked as `sh` | Bash started directly in POSIX mode |
|---|---|---|---|
| `BASH_ENV` | Evaluated for non-interactive Bash per Bash rules. | Not used as non-interactive `sh` startup mechanism. | Does not replace POSIX mode's `ENV` mechanism. |
| `ENV` | Not the default mechanism for ordinary interactive Bash. | Interactive shell uses `ENV`. | Interactive shell uses `ENV`. |

Setting `BASH_ENV=$HOME/.bashrc` **does not** make an arbitrary `sh -c '...'` read `.bashrc` under POSIX; on many systems `sh` is not even Bash.

### 6.4. `--rcfile` and Path Customization

In ordinary interactive Bash, `--rcfile FILE` or `--init-file FILE` can choose a file instead of `~/.bashrc`. When Bash is invoked as `sh`, `--rcfile` **has no effect** on `sh` startup rules. Do not use `sh --rcfile ...` to configure a portable script.

## 7. Bash Run with `--posix`: Startup per POSIX Mode

When Bash is started with `--posix`, it begins in POSIX mode rather than selecting ordinary Bash startup and switching afterward.

### 7.1. Interactive POSIX Bash

In this mode, interactive Bash uses the value of `ENV` to determine its startup file; it does not automatically read `~/.bashrc` or the ordinary Bash profile chain merely because those files exist.

~~~bash
# Syntax example; opens a new interactive shell:
# ENV=/absolute/path/to/posix-init.sh bash --posix -i
~~~

If using non-interactive `bash --posix -c '...'`, **do not** conclude it sourced `ENV` merely because the variable is set. Check tables according to both POSIX mode and the interactive property.

### 7.2. Difference from `set -o posix` After Entering the Shell

~~~bash
bash -c '
    printf "before: "
    if shopt -oq posix; then printf "posix\n"; else printf "bash-default\n"; fi

    set -o posix

    printf "after: "
    if shopt -oq posix; then printf "posix\n"; else printf "bash-default\n"; fi
'
~~~

Typical output if `POSIXLY_CORRECT` and startup files have not altered mode:

~~~text
before: bash-default
after: posix
~~~

If the process **already** had POSIX mode enabled from the environment, both may print `posix`. This example checks the **current mode**, not which startup files were read.

### 7.3. `POSIXLY_CORRECT` Takes Effect at Startup

~~~bash
# Launch a child process in an environment with POSIXLY_CORRECT:
POSIXLY_CORRECT=1 bash -c '
    if shopt -oq posix; then
        printf "%s\n" "POSIX mode is enabled"
    fi
'
~~~

Because `NAME=value command` places the variable into the invoked command's environment, child Bash starts with `POSIXLY_CORRECT`. In CI systems, inspect the **actual** environment rather than inferring from a developer's terminal.

**Note:** `POSIXLY_CORRECT` can affect several other Unix utilities if exported to the environment. Do not set it globally to work around a local shell bug without evaluating other commands.

## 8. What Does POSIX Mode Change, and What Does It Not Change?

Bash's POSIX mode is not an "allow only POSIX syntax" switch. It alters **a specific set of semantic rules** to align better with POSIX, notably command lookup, special builtins, command substitutions, and error handling.

### 8.1. POSIX Special Builtins Have Special Roles

POSIX defines a group of *special built-in utilities*, typically:

~~~text
:  .  break  continue  eval  exec  exit  export
readonly  return  set  shift  times  trap  unset
~~~

When Bash operates in POSIX mode, special builtins differ from ordinary commands in key ways:

1. They are searched **before shell functions** during command lookup.
2. Certain errors in a special builtin can cause a **non-interactive shell to exit** per POSIX rules, rather than just returning a status.
3. Assignments preceding a special builtin can **remain in effect** in the shell after the builtin completes.

This is why a script relying on command side effects in ordinary Bash can behave differently when invoked as `sh` or with POSIX mode enabled.

### 8.2. Example Illustrating Assignment with a Special Builtin

Run in two **child** Bash processes:

~~~bash
bash -c '
    unset LESSON_VALUE
    LESSON_VALUE=alpha :
    printf "default=<%s>\n" "${LESSON_VALUE-}"
'

bash --posix -c '
    unset LESSON_VALUE
    LESSON_VALUE=alpha :
    printf "posix=<%s>\n" "${LESSON_VALUE-}"
'
~~~

In a Bash environment without startup/environment option overrides, typical behavior is:

~~~text
default=<>
posix=<alpha>
~~~

`:` is a special builtin, and `LESSON_VALUE=alpha` is an assignment preceding it. POSIX mode causes the assignment to **persist in the shell** after the builtin, whereas ordinary Bash applies the assignment only to that command invocation.

If you need a variable to persist in a script, the clearest approach is **assigning it as a separate statement**:

~~~sh
LESSON_VALUE=alpha
:
printf 'value=%s\n' "$LESSON_VALUE"
~~~

Avoid writing "tricks" that depend on special-builtin differences unless truly required.

### 8.3. Command Lookup Can Differ

In POSIX mode, special builtins take priority over shell functions per POSIX rules. For example, if a script tries defining a function named `export`, `set`, or `trap` to alter behavior, lookup behavior will not match ordinary Bash.

**Good practice:** do not name functions after special builtins; use domain-descriptive names like `configure_env` or `install_trap`. That keeps scripts readable even when someone turns on POSIX mode.

### 8.4. Propagating `errexit` Across Command Substitution

When using `set -e`, ordinary Bash has contexts that **do not inherit errexit into command substitution subshells**; Bash POSIX mode has different inheritance rules, corresponding to Bash's `inherit_errexit` option.

Misleading pattern:

~~~bash
# Illustrates behavior; do not use as production error handling.
# value=$(false; printf 'fallback')
~~~

In some contexts, `false` fails yet the trailing `printf` causes the substitution to succeed; when errexit is inherited, the substitution can exit early. **Do not rely on `set -e` to replace explicit error handling**:

~~~sh
if value=$(some_command); then
    printf 'received=<%s>\n' "$value"
else
    printf '%s\n' 'command failed' >&2
    exit 1
fi
~~~

`some_command` here is an illustrative command name to be replaced with a real command. Checking status with `if` states the condition far more clearly than inferring from implicit `set -e` failure.

### 8.5. Behavior of `. filename` and File Lookup

In POSIX mode, Bash applies POSIX file-lookup rules to the dot builtin rather than ordinary Bash convenience extensions. Do not rely on Bash automatically finding `./helpers.sh` when you write only `. helpers.sh` and the current directory is not in `PATH`.

~~~sh
# Unambiguous, controlled path:
. "./helpers.sh"
~~~

`.` / `source` loads code **into the current shell itself**, and can alter variables, `PATH`, and traps; source only trusted files.

### 8.6. What Remains Bash-Specific

Running with `bash --posix` does not automatically strip Bash features such as:

- Indexed/associative arrays.
- `[[ ... ]]` and Bash-specific patterns/regexes.
- `shopt` and many extended shell options.
- Process substitution and specialized expansion forms.
- Builtins/utilities outside the POSIX set that Bash still supports.

**Conclusion:** POSIX mode means **Bash behaves more closely to POSIX**, not that **source code uses strictly POSIX syntax**. This distinction is vital when learning whether a script can run under `/bin/sh`.

## 9. Startup Summary Table: Read Top to Bottom

The table below applies to **common Unix Bash versions without personal configurations cross-sourcing extra files**, excluding special `sshd` exceptions or external runtimes.

| How Bash is launched | Login? | Interactive? | Startup file rules |
|---|---|---|---|
| `bash` in terminal | Depends on how shell is spawned | Usually yes | Login: profile; non-login: `~/.bashrc`. |
| `bash -c '...'` | No | No | `BASH_ENV` if set. |
| `bash --login -c '...'` | Yes | No | `/etc/profile` and first profile file in `HOME`. |
| Bash as `sh` (login) | Yes | Depends | `/etc/profile`, `~/.profile`; interactive may also use `ENV`. |
| Bash as `sh` (interactive non-login) | No | Yes | `ENV`. |
| Bash as `sh -c '...'` (non-login) | No | No | Does not read user startup files under this rule. |
| `bash --posix -i` | No | Yes | `ENV`. |
| `bash --posix -c '...'` | No | No | Does not read `ENV` because non-interactive. |
| `bash -c 'set -o posix; ...'` | No | No | Ordinary Bash startup rules apply **before** enabling POSIX mode; `BASH_ENV` may still have been read. |

To reason accurately, ask in sequence:

1. **What exact name invoked Bash?** (If invoked as `sh`, have you verified it is Bash?)
2. **Was `--posix` or `POSIXLY_CORRECT` present at start time?**
3. **Is the shell a login shell?**
4. **Is the shell interactive?**
5. **Are `ENV` / `BASH_ENV` present and pointing to valid files?**
6. **Do the startup files explicitly source other files?**

Missing even one question can invalidate a hypothesis that "Bash already read file X."

## 10. Special Points When Invoking Shells via Shebang or Other Programs

### 10.1. `#!/bin/sh` Does Not Mean "Bash in `sh` Mode"

~~~sh
#!/bin/sh
printf '%s\n' 'portable shell script'
~~~

The OS chooses the executable at `/bin/sh` per machine configuration. If it is `dash`, the script runs under `dash`; if it is Bash, Bash sees basename `sh` and applies Bash-invoked-as-sh rules.

Therefore, **do not use Bash-only syntax** when the shebang is `#!/bin/sh`:

~~~sh
# Bash-only, unsuitable for #!/bin/sh scripts:
# names=(alpha beta)
# [[ $value == a* ]]
# source ./helpers.sh
~~~

Prefer equivalent POSIX syntax:

~~~sh
case $value in
    a*) printf '%s\n' 'starts with a' ;;
esac

. "./helpers.sh"
~~~

### 10.2. `#!/usr/bin/env bash` Requests Bash, Not POSIX Mode

~~~bash
#!/usr/bin/env bash
names=(alpha beta)
printf '%s\n' "${names[0]}"
~~~

This is Bash syntax, not POSIX-portable. `/usr/bin/env` locates `bash` via environment/`PATH` and might not exist at that path on every system; scripts can be affected by environments provided by services, CI, or containers. If using Bash features, request Bash intentionally and document the dependency.

### 10.3. Running `sh script.sh` Can Bypass the File's Shebang

Suppose a file has `#!/usr/bin/env bash` and contains Bash arrays. The call:

~~~sh
# Illustrative invocation:
# sh ./script.sh
~~~

already selected the **interpreter from the command line**; the shebang inside the script becomes merely a comment to that shell. On systems where `sh` is `dash`, the script can fail immediately.

To honor the shebang (given execute permissions), use `./script.sh`; or invoke `bash ./script.sh` explicitly if you truly want Bash. Avoid changing real lesson file permissions just to test.

### 10.4. `bash script.sh` Also Differs from `source script.sh`

| Usage | Process / environment | Consequence |
|---|---|---|
| `bash ./script.sh` | New Bash executes file contents. | Internal variables do not propagate back to parent shell. |
| `sh ./script.sh` | Shell pointed to by `sh`. | May not be Bash; different startup rules. |
| `. ./script.sh` | Executes code directly in current shell. | Can alter `PATH`, aliases/functions, CWD, and traps of active shell. |
| `exec bash ./script.sh` | Replaces calling shell process with new Bash. | Old shell never returns if `exec` succeeds. |

Do not source a script just "so it can see variables." To pass configuration, prefer `export` or arguments instead of importing all code into the parent shell.

## 11. Where Should `PATH`, Aliases, Functions, and Prompts Be Placed?

There is no **single startup file** right for every case. Determine the **purpose of the configuration** first:

| Configuration type | Usually reasonable location in ordinary Bash | Risk if placed wrongly |
|---|---|---|
| `PATH` needed in login session | Profile file suitable for login Bash, e.g., `~/.profile` or `~/.bash_profile`. | Scripts running `sh -c` or services may not read this file. |
| Aliases like `ll` | `~/.bashrc` for interactive Bash. | Aliases are not expected in CI/non-interactive scripts. |
| `PS1` prompt, colors, completions | Guarded interactive configuration. | Commands printing output/requiring TTY break pipelines or non-interactive scripts. |
| Personal helper functions | Interactive file or explicitly sourced library. | Functions are not automatically passed to children; Bash syntax may not be portable. |
| Configuration mandatory for a script | Inside the script, arguments, dedicated config file, or **explicitly provided** environment. | Relying on personal profiles hurts reproducibility. |
| Service/CI configuration | Environment provided by service manager/CI or app's own config file. | Services are not required to read user startup files. |

### 11.1. Placing Interactive Settings Behind a Guard

A *sample* configuration section for `~/.bashrc`:

~~~bash
# Run the section below only in interactive Bash.
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -l'
# Completion/prompt settings here (if needed).
~~~

**Do not overwrite an existing `~/.bashrc`.** A real machine's config may hold work environment settings; replacing it can break new sessions. The example's goal is understanding the guard, not modifying your machine.

### 11.2. `PATH` Configuration and Lookup Order

~~~sh
# Config pattern; apply only after verifying actual directories.
# PATH="$HOME/.local/bin:$PATH"
# export PATH
~~~

Directories appearing **earlier** in `PATH` take precedence when the shell searches for executables. Do not prepend `.` or directories writable by untrusted users to `PATH` in privileged scripts. Re-verify executable paths when systems have multiple tool versions.

If a program must use a specific version, prefer **a pinned path or controlled toolchain selector** instead of hoping some startup file fixed `PATH` properly.

### 11.3. Aliases Are Not a Shell Script Contract

Aliases are text substitutions performed at shell parse time per each shell's rules. They are not executables and are not exported like ordinary environment variables.

~~~bash
# Interactive configuration pattern:
alias croot='cd /'
~~~

Do not write a CI script whose body expects the `croot` alias to exist automatically. Use the underlying command such as `cd /` if actually appropriate, or use an explicitly supplied standalone function/script.

### 11.4. Bash Functions and Portability

~~~bash
# This function uses POSIX function syntax name() { ...; }.
say_message() {
    printf '%s\n' "$1"
}
~~~

The function syntax above works in POSIX `sh`, yet does not carry the function across child processes automatically. While Bash has its own function-export mechanism, it is **not** a portable contract for `dash`/`ash` and introduces security implications when importing code from the environment.

### 11.5. Do Not Use `.bashrc` as a General Configuration Database

If an application needs only `APP_MODE`, `LOG_LEVEL`, or a data path, it is better to have:

~~~sh
APP_MODE=staging
export APP_MODE
exec /path/to/your-application
~~~

This is a conceptual launcher pattern; `/path/to/your-application` is not a real executable. Values can come from CI variables, config files, or a managed secret manager. Do not source an entire interactive file just to grab one variable, because that file can run commands and produce side effects.

## 12. SSH, Cron, systemd, Containers, and CI: Startup Easily Differs from Terminals

### 12.1. Terminal Environments vs Automation Environments

~~~text
Personal Terminal
  -> login Bash reads profile?
  -> profile sources ~/.bashrc?
  -> PATH, aliases, functions, prompt

CI or Service Manager
  -> process with separately prepared environment
  -> shell -c or direct executable
  -> usually DOES NOT read terminal startup files
  -> PATH and variables must be provided explicitly
~~~

Do not assume that because `node`, `python`, or `java` run in a terminal, they will resolve to the same version inside a non-interactive job.

### 12.2. SSH Has No Single Startup Rule

The command:

~~~sh
# Usage pattern only; no real connection required:
# ssh host.example 'command -v bash; command -v sh'
~~~

may execute through the remote account's shell and the SSH server's remote-command mechanism. Bash has a special exception when detecting certain non-interactive sessions from network daemons, yet that exception does not apply to every shell/server and **is not guaranteed if Bash is invoked as `sh`**.

When reproducible results are needed, use an explicit shebang/interpreter, configure the environment right inside the job, or call the executable via its exact path.

### 12.3. Cron and `systemd`

A cron job usually has a different environment from a terminal; the command line runs under the shell chosen/configured by cron, not automatically reading the user's `~/.bashrc`. A systemd service with `ExecStart=` has its own process-creation mechanism; it also does not launch "login Bash" to read personal profiles by default.

Supply `PATH` and config variables through the scheduler/service manager's official mechanism or a tested launcher script. If commands are Bash-specific, explicitly invoke Bash.

### 12.4. Dockerfile Shell Form and Exec Form

~~~dockerfile
# Shell form: usually executed via the image's default shell.
RUN printf '%s\n' hello

# Exec form: skips the shell-parsing step for that instruction.
CMD ["/opt/app/bin/server", "--foreground"]
~~~

On common Linux images, shell form typically involves `/bin/sh -c`, **which does not guarantee Bash**. Exec form runs the command directly, so **no Bash startup files are read merely because a Dockerfile uses exec form**.

To use Bash features in Dockerfile shell form, configure the interpreter explicitly per the tool/build system, without assuming every image ships `/bin/bash`.

### 12.5. Child Processes Do Not Inherit Aliases or All Shell Options

A child process inherits **environment variables** and certain OS attributes per process-creation rules; it does not automatically inherit aliases, unexported shell variables, functions, or terminal Bash settings.

Certain Bash-specific mechanisms can pass options/functions through the environment, yet they are **non-portable and should not become invisible dependencies** of real-world scripts.

## 13. Security and Reliability of Startup Files

### 13.1. `BASH_ENV` and `ENV` Are Paths to Executable Code

These two variables are not pure configuration data. Files they point to can contain **shell commands executed with the privileges of the starting process**:

~~~text
BASH_ENV=/some/file bash -c 'do_work'
                     |
                     +-- Bash reads /some/file when eligible
                     |      |
                     |      +-- any command in the file can execute
                     |
                     +-- only then runs do_work
~~~

Therefore, **never trust** `BASH_ENV` / `ENV` or startup paths obtained from untrusted sources when launching privileged scripts. Even stray output in a startup file can break stdout-reading parsers.

### 13.2. File Permissions and Paths

If a startup file or its containing directory is writable by others, its contents can be altered before the shell opens. This is especially dangerous when a launcher runs with higher privileges than the shell that set the environment variable.

In operations, verify ownership, ACLs, parent directories, `PATH`, and isolation mechanisms. Do not use instructional scripts to alter ownership/permissions of real profiles; such actions require dedicated administrative policy.

### 13.3. Avoiding Unexpected Output in Startup

A startup file containing:

~~~sh
printf '%s\n' 'Welcome!'
~~~

can cause a script expecting **stdout to be strictly JSON** to hit parse errors if startup executes during the run. Greetings, update notices, or prompt initialization belong only in the appropriate interactive branch.

### 13.4. Reproducibility Matters More Than Convenience

A script that works cleanly with explicit environment inputs, pinned executable versions, and checked errors is easier to debug than one requiring a user to log in and open a terminal "so `PATH` is populated" before running.

Document dependencies explicitly:

~~~text
Interpreter: /bin/sh (POSIX) or Bash with specific version
Mode: ordinary Bash / invoked as sh / POSIX mode
Inputs: arguments, environment variables, config file
Executable lookup: absolute paths or controlled PATH
Startup reliance: none / explicitly documented
~~~

Do not store passwords/tokens in profile files just because they can be sourced. Use secret storage/delivery mechanisms suited to the environment.

## 14. Quick Comparison with PowerShell

PowerShell has **its own profile mechanism**; it does not read `~/.bashrc` or `~/.profile` for initialization like Bash. Furthermore, PowerShell has no POSIX mode equivalent to `bash --posix`.

| Need | Bash | PowerShell |
|---|---|---|
| User configuration for shell session | `~/.bashrc` or profile files per login/interactive. | Profile scripts referenced via `$PROFILE`; has user/host scopes. |
| Skip profiles when launching new shell | `--noprofile` / `--norc` per startup type. | `pwsh -NoProfile` or `powershell.exe -NoProfile`. |
| Run a non-interactive command | `bash -c '...'` | `pwsh -NoProfile -Command '...'` (where `pwsh` is available). |
| POSIX compatibility mode | `--posix` / `set -o posix`. | No direct equivalent mechanism. |
| Read environment variables | `$PATH`, `$HOME`. | `$env:PATH`, `$env:HOME` depending on platform. |
| Inspect running shell | `BASH_VERSION`, `shopt`, and startup context. | `$PSVersionTable` and host/session context. |

### 14.1. Inspecting PowerShell Without Editing Profiles

~~~powershell
$PSVersionTable.PSVersion
$PROFILE
$env:PATH
~~~

`$PROFILE` normally describes the profile script location for the current host/session, yet **having a path does not mean the file exists or was loaded**. Do not edit your profile just for this lesson.

### 14.2. Do Not Equate `-NoProfile` with `-NonInteractive`

`-NoProfile` aims to **skip loading profiles**. `-NonInteractive` adjusts non-interactive behavior of the PowerShell process. They are not the same concept; when needing a CI process independent of personal profiles, specify options and environment/commands explicitly instead of guessing from the terminal host.

### 14.3. `sh.exe` on Windows Still Needs Verification

A Windows user might have `sh.exe` installed by Git for Windows, MSYS2, or Cygwin; an `sh` command in `PATH` may be a completely different tool from `powershell.exe` or `pwsh.exe`. Do not run Bash-only commands inside PowerShell and assume Bash startup files will be read merely because both were opened from the same terminal.

## 15. Diagnosing Which Mode Bash Is Running In

### 15.1. Read-Only Observation Snippet

The following snippet uses only Bash builtins and modifies no startup files:

~~~bash
printf 'argv0=%s\n' "$0"
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"

case $- in
    *i*) printf '%s\n' 'interactive=yes' ;;
    *)   printf '%s\n' 'interactive=no' ;;
esac

if shopt -q login_shell; then
    printf '%s\n' 'login=yes'
else
    printf '%s\n' 'login=no'
fi

if shopt -oq posix; then
    printf '%s\n' 'posix-mode=yes'
else
    printf '%s\n' 'posix-mode=no'
fi
~~~

This snippet must run **inside Bash**, since `BASH_VERSION` and `shopt` are not POSIX-portable. If you do not yet know whether `sh` is Bash, start with a portable snippet:

~~~sh
printf 'argv0=<%s> flags=<%s>\n' "$0" "$-"
printf 'bash-version=<%s>\n' "${BASH_VERSION-}"
~~~

`$0` is the name the shell/script knows for the invocation, not a tool to authenticate the absolute executable file. Inside scripts, `$0` may be the script path rather than the interpreter name.

### 15.2. Step-by-Step Investigation Process

When a script behaves differently from a terminal, check in order:

1. **Interpreter:** What are the actual shebang and invocation command? Is `sh` Bash?
2. **Invocation name:** Was Bash invoked with basename `bash` or `sh`?
3. **Session type:** Login? Interactive? Check `$-` and `shopt -q login_shell` if in Bash.
4. **POSIX mode:** `shopt -oq posix` reports current status.
5. **Environment:** Check **presence and paths** of `BASH_ENV`/`ENV` without printing secret contents.
6. **Startup files:** Do the applicable files exist/are readable, and do they source other files?
7. **Executable resolution:** Which version does `command -v TOOL` resolve in that exact process's `PATH`?
8. **Status:** Upon failure, read `$?` immediately after the relevant command, separating command errors from startup errors.

### 15.3. Checking Presence Without Dumping All Variables

~~~sh
if [ "${BASH_ENV+x}" = x ]; then
    printf '%s\n' 'BASH_ENV is set'
else
    printf '%s\n' 'BASH_ENV is not set'
fi

if [ "${ENV+x}" = x ]; then
    printf '%s\n' 'ENV is set'
else
    printf '%s\n' 'ENV is not set'
fi
~~~

The pattern `[ "${VARIABLE+x}" = x ]` uses POSIX parameter expansion to check whether a variable **is set**, distinct from checking **whether its value is non-empty**. It also avoids relying on the `[[ -v NAME ]]` operator available only in newer Bash versions.

Avoid printing raw contents of environment variables that may contain sensitive data. Inspect paths only when genuinely needed, and ensure logs are controlled.

### 15.4. Do Not Use `set -x` Carelessly to Hunt Startup Bugs

`set -x` can print commands and post-expansion arguments to stderr, including tokens or personal paths. In CI/shared logs, use minimal examples with dummy data to compare modes and startup files first; if tracing is enabled, scope it narrowly and mask secrets.

### 15.5. Why Checking `ps` Alone Is Sometimes Insufficient

Process title and argv can show which program is running, yet do not guarantee visibility into every startup file that was sourced or current `set -o posix` state. A process can change shell mode **after startup**; a more reliable observation is running checks inside the exact process/shell under diagnosis.

## 16. Common Errors and Fixes

### 16.1. "`~/.bashrc` has the new `PATH`, yet the `sh` script cannot see it"

**Cause:** `sh` may be dash or Bash invoked as `sh`; non-interactive `sh` does not automatically read `.bashrc`. **Fix:** Pass `PATH` explicitly to the job/script or choose Bash properly if truly needed.

### 16.2. "`BASH_ENV` is set, yet `sh -c` ignores it"

**Cause:** The name `sh` uses its own startup rules; on many systems `sh` is not Bash. **Fix:** Do not rely on `BASH_ENV` for POSIX scripts; if using Bash, invoke `bash` explicitly.

### 16.3. "Set `ENV`, yet `bash --posix -c` does not read it"

**Cause:** This is a **non-interactive** shell. Bash POSIX mode's `ENV` rule applies to interactive shells. **Fix:** Provide config explicitly in the command/job; do not force it to read interactive startup.

### 16.4. "Login Bash does not read `~/.bashrc`"

**Cause:** Login Bash reads profile files. **Fix:** If needed, your profile file can explicitly source `.bashrc` with a safe guard; do not assume Bash does so automatically.

### 16.5. "Edited `~/.bash_profile`, yet Bash invoked as `sh` did not change"

**Cause:** Bash as `sh` under login rules typically uses `~/.profile`, not the Bash profile list. **Fix:** Check the real shell and startup mapping rather than editing dotfiles en masse to test.

### 16.6. "Same Bash binary, yet `bash` and an `sh` symlink differ"

**Cause:** Bash inspects its **invocation name** to pick startup behavior, then enters POSIX mode when invoked as `sh`. **Fix:** Do not treat a symlink renaming an executable as a meaningless detail.

### 16.7. "`bash --posix` still runs `[[ ... ]]`"

**Cause:** POSIX mode does not remove all Bash extensions. **Fix:** Validate portability with the actual target shell to be supported, rather than treating passing in Bash POSIX mode as proof.

### 16.8. "Script runs with `bash script` yet fails with `sh script`"

**Cause:** The script uses Bash-only syntax or depends on Bash startup; `sh` selects a different interpreter. **Fix:** Pick the right shebang and interpreter, or rewrite in POSIX syntax.

### 16.9. "`bash --posix` differs from `bash -c 'set -o posix'`"

**Cause:** `--posix` takes effect **at startup**, whereas `set -o posix` runs after the startup-file selection stage. **Fix:** Check mode at the time execution is needed and document the purpose of the change.

### 16.10. "Assignment before `:` sometimes persists and sometimes disappears"

**Cause:** POSIX special builtin semantics differ from ordinary Bash. **Fix:** If a value must persist, assign it in a separate statement rather than relying on prefix-assignment side effects.

### 16.11. "`set -e` inside command substitution behaves differently"

**Cause:** Bash POSIX mode differs in `errexit` inheritance. **Fix:** Check status using `if command; then...else...fi` when error handling is mandatory.

### 16.12. "Script runs in SSH yet fails in cron"

**Cause:** Interpreter, interactive status, environment, and startup logic differ; SSH also has special cases. **Fix:** Log brief non-sensitive mode/`PATH` info and configure explicitly in the job.

### 16.13. "Dockerfile `RUN` using `[[ ... ]]` hits a syntax error"

**Cause:** Shell form usually runs `/bin/sh -c`; that shell may not be Bash. **Fix:** Use POSIX syntax in `RUN` or specify the interpreter explicitly when Bash is required.

### 16.14. "Alias works in terminal yet not in scripts"

**Cause:** Aliases are not exported and non-interactive Bash does not default to interactive shell behavior. **Fix:** Use transparently supplied commands/functions; do not treat aliases as an API.

### 16.15. "Startup file prints a greeting and corrupts program output"

**Cause:** The file was sourced when a non-interactive shell started and wrote to stdout. **Fix:** Move output/prompts into the interactive branch; recheck `BASH_ENV` paths.

### 16.16. "`source helpers.sh` runs in Bash yet `sh` reports command not found"

**Cause:** `source` is a common Bash builtin name, not POSIX `sh` syntax. **Fix:** For portability, use `. ./helpers.sh` with controlled paths.

### 16.17. "`helpers` file is sourced in Bash, yet not found in POSIX mode"

**Cause:** File lookup rules for `.` can change. **Fix:** State the path explicitly as `. "./helpers.sh"` instead of expecting the shell to search the current directory automatically.

### 16.18. "Edited real profile to test and now cannot open a new Bash session"

**Cause:** The startup file has a bad command, misplaced `exit`/`exec`, or a `PATH` assignment breaking command lookup. **Fix:** Test in an isolated `HOME`/workspace, keep backups per admin procedures before touching real files, and apply only verified incremental changes.

### 16.19. "Set `POSIXLY_CORRECT` globally and other tools changed behavior"

**Cause:** It is an environment variable recognized by multiple utilities. **Fix:** Scope it to a specific command or process, not machine-wide unless intentional.

### 16.20. "Edited `~/.bashrc` yet current shell did not change"

**Cause:** Editing a file on disk does not automatically update an **already-started shell**. **Fix:** Open an appropriate new shell to test; if re-sourcing is truly needed, source only trusted contents with full awareness of side effects. Avoid re-sourcing entire files in production scripts.

## 17. Lab 1: `BASH_ENV` in Ordinary Bash vs `bash --posix`

**Goal:** Observe startup file differences between **two non-interactive Bash invocations** using a script that makes no network calls, modifies no real profile files, and does not alter the parent shell.

**Prerequisites:** A Unix system with Bash, POSIX `sh`, `mkdir`, and `cat`. Run in a directory where you have file-creation permission. The `bash-startup-lab` directory must **not yet exist**; if it already exists, pick another workspace rather than deleting old content.

### 17.1. Create Test Data and Run Two Child Processes

~~~sh
(
    if [ -e './bash-startup-lab' ] || [ -L './bash-startup-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './bash-startup-lab' || exit 1
    cd './bash-startup-lab' || exit 1

    cat > './bash-env.sh' <<'STARTUP'
LAB_STARTUP_MARKER='from-BASH_ENV'
export LAB_STARTUP_MARKER
printf '%s\n' 'startup-file=BASH_ENV'
STARTUP

    cat > './posix-env.sh' <<'STARTUP'
LAB_STARTUP_MARKER='from-ENV'
export LAB_STARTUP_MARKER
printf '%s\n' 'startup-file=ENV'
STARTUP

    # Affects only the lab subshell, without altering parent shell environment.
    unset POSIXLY_CORRECT LAB_STARTUP_MARKER

    printf '%s\n' '--- ordinary bash -c ---'
    BASH_ENV="$PWD/bash-env.sh" bash -c '
        if shopt -oq posix; then mode=posix; else mode=default; fi
        printf "mode=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '

    printf '%s\n' '--- bash --posix -c ---'
    BASH_ENV="$PWD/bash-env.sh" ENV="$PWD/posix-env.sh" bash --posix -c '
        if shopt -oq posix; then mode=posix; else mode=default; fi
        printf "mode=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '
)
~~~

### 17.2. Expected Output

~~~text
--- ordinary bash -c ---
startup-file=BASH_ENV
mode=default marker=<from-BASH_ENV>
--- bash --posix -c ---
mode=posix marker=<>
~~~

When Bash behaves as described with no external environmental factors outside the lab, ordinary Bash reads `BASH_ENV`, whereas non-interactive Bash started in POSIX mode reads neither `BASH_ENV` nor `ENV`.

### 17.3. Why Did the Results Differ?

1. Both invocations are the **Bash executable**, not `dash`/`ash`.
2. The first command starts Bash in **ordinary mode**, non-interactive; it sees `BASH_ENV` and sources the sample file.
3. The second command has `--posix` from startup; `ENV` is a startup source only for **interactive POSIX Bash**, so it is not read here.
4. `LAB_STARTUP_MARKER` variables do not persist in the parent shell after child Bash exits.
5. The lab does not modify `~/.bashrc`, `~/.profile`, or the user's `PATH`.

### 17.4. Extension Exercises with Answers

1. **Change `BASH_ENV` to a nonexistent path.** Does `startup-file=BASH_ENV` still appear? No; Bash cannot read that sample file.
2. **Remove `--posix` from the second command.** If `BASH_ENV` still has a value, which file might be read? `bash-env.sh` per ordinary Bash rules.
3. **Add `set -o posix` at the start of the ordinary Bash command.** Does that stop Bash from having read `BASH_ENV` earlier? No; the startup phase has already taken place.
4. **Remove `unset POSIXLY_CORRECT` at the top of the lab.** What changes if the parent environment exports this variable? The supposedly "ordinary" Bash may start in POSIX mode, changing the output from expectations.
5. **Why did the startup file print to stdout?** Because the sample file contained `printf`; this is an intentional illustration, not advice to print messages in real `BASH_ENV`.

**Success criterion:** Explain why identical `bash -c` calls with `--posix` added change startup files, while adding `set -o posix` after startup has no retroactive effect.

## 18. Lab 2: Invoking the Same Bash as `sh` via a Local Symlink

**Goal:** Create a symlink named `sh` pointing to Bash inside the lab workspace, then confirm **Bash invoked as sh** enables POSIX mode and skips `BASH_ENV` when run non-interactively. This does not alter the OS's `/bin/sh`.

### 18.1. Before Running

The lab requires Unix with `ln -s` and Bash locatable via `PATH`. Does not apply verbatim on native Windows if the environment lacks Unix symlink support. Run in a writable workspace without an existing `bash-sh-name-lab` directory.

### 18.2. Practice

~~~sh
(
    if [ -e './bash-sh-name-lab' ] || [ -L './bash-sh-name-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    bash_path=$(command -v bash) || exit 1
    case $bash_path in
        /*) : ;;
        *)
            printf '%s\n' 'ERROR: bash path is not absolute' >&2
            exit 1
            ;;
    esac

    mkdir './bash-sh-name-lab' || exit 1
    cd './bash-sh-name-lab' || exit 1

    ln -s "$bash_path" './sh' || exit 1

    cat > './startup-test.sh' <<'STARTUP'
LAB_STARTUP_MARKER='from-BASH_ENV'
export LAB_STARTUP_MARKER
printf '%s\n' 'unexpected BASH_ENV startup was read'
STARTUP

    unset POSIXLY_CORRECT LAB_STARTUP_MARKER

    printf '%s\n' '--- called as bash ---'
    BASH_ENV="$PWD/startup-test.sh" bash -c '
        if shopt -oq posix; then mode=on; else mode=off; fi
        printf "posix=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '

    printf '%s\n' '--- same binary called with basename sh ---'
    BASH_ENV="$PWD/startup-test.sh" "$PWD/sh" -c '
        if shopt -oq posix; then mode=on; else mode=off; fi
        printf "posix=%s marker=<%s>\n" "$mode" "${LAB_STARTUP_MARKER-}"
    '
)
~~~

### 18.3. Expected Output

~~~text
--- called as bash ---
unexpected BASH_ENV startup was read
posix=off marker=<from-BASH_ENV>
--- same binary called with basename sh ---
posix=on marker=<>
~~~

If `bash` on the real system is a wrapper rather than a direct Bash executable, or a Bash build with custom behavior, re-verify the symlink assumption before relying on the output. The lab targets the standard case: **symlink `./sh` executes as Bash under basename `sh`**.

### 18.4. Why Does This Lab Not Try Changing `/bin/sh`?

Changing the system symlink `/bin/sh` can alter the interpreter for many admin scripts, package managers, or boot scripts. Simply **changing the name used to invoke the executable** within the lab directory suffices to observe behavior, with no reason to modify OS config.

### 18.5. Practice Questions

1. **Both commands had the same `BASH_ENV`. Why did only the first invocation read it?** Because startup rules depend on the invocation name `bash`/`sh`, not just the binary.
2. **Why is `BASH_VERSION` present in `./sh` even though it is in POSIX mode?** Because POSIX mode does not change the Bash executable's identity.
3. **What if `/bin/sh` is executed instead of `./sh`?** Results depend on the system executable/symlink, which may not be Bash at all.
4. **What if `bash --posix -c` is used instead of a symlink?** Both have POSIX mode active when the command runs, yet startup paths and the timing of enabling mode differ from Bash invoked as `sh`.
5. **Why not use this test to verify POSIX-portable source code?** Because Bash in POSIX mode can still accept Bash-only syntax.

## 19. Optional Lab 3: `ENV` with Interactive POSIX Bash

This lab is **optional** for learners using a real Unix terminal. `-i` launches interactive Bash; when the environment lacks a TTY, Bash may print job control warnings. This does not change the `ENV` principle, though output may differ from the sample.

### 19.1. Prepare a File in an Isolated Directory

Run only if `bash-interactive-env-lab` does not already exist:

~~~sh
(
    if [ -e './bash-interactive-env-lab' ]; then
        printf '%s\n' 'ERROR: lab directory already exists' >&2
        exit 1
    fi

    mkdir './bash-interactive-env-lab' || exit 1
    cd './bash-interactive-env-lab' || exit 1

    cat > './env-init.sh' <<'STARTUP'
LAB_INTERACTIVE_MARKER='from-ENV'
export LAB_INTERACTIVE_MARKER
printf '%s\n' 'interactive startup-file=ENV'
STARTUP

    ENV="$PWD/env-init.sh" bash --posix -i -c '
        printf "marker=<%s>\n" "${LAB_INTERACTIVE_MARKER-}"
    '
)
~~~

### 19.2. Typical Output

~~~text
interactive startup-file=ENV
marker=<from-ENV>
~~~

Without a TTY, the shell may print extra warnings about terminal/job control to stderr. **Do not** edit `/etc/profile`, `~/.bashrc`, or set `ENV` globally to complete the lab.

### 19.3. Variants to Deduce Yourself

- Keep `ENV` but remove `-i`. When non-interactive, is the sample file still read? Under these rules: **no**.
- Try ordinary interactive non-login Bash with `ENV` set and without `--posix`. Does it use `ENV` like POSIX mode? **No**, it typically checks `~/.bashrc`.
- Run Bash with `--posix` and afterward run `set +o posix`. Does that cause it to re-read `~/.bashrc`? **No**; startup has already completed.

**Success criterion:** Distinguish the `ENV` variable for interactive POSIX startup from `BASH_ENV` for ordinary non-interactive Bash, without modifying real dotfiles.

## 20. Self-Check Questions

1. Why is `/bin/sh` not automatically Bash on every Unix/Linux system?
2. If `sh` is actually `dash`, does `BASH_VERSION` indicate Bash?
3. Is Bash invoked under basename `sh` actually the same Bash binary?
4. When Bash is invoked as `sh`, is POSIX mode enabled before or after `sh`-specific startup rules?
5. At what point in time do `bash --posix` and `bash -c 'set -o posix'` differ?
6. What role does `POSIXLY_CORRECT` play when Bash starts?
7. Does `--posix` remove all Bash extensions like arrays and `[[ ... ]]`?
8. Why does a test passing under `bash --posix` not prove a script is portable to `dash`?
9. Must a login shell always be an interactive shell?
10. Which character in `$-` typically indicates interactive Bash?
11. How do you check whether a running Bash process is a login shell?
12. How many files does login Bash normally select among `~/.bash_profile`, `~/.bash_login`, and `~/.profile`?
13. Which file does interactive non-login Bash typically read?
14. Which file can ordinary non-interactive Bash read via the environment?
15. Is `BASH_ENV` searched through the directories in `PATH`?
16. Why do login Bash shells sometimes have aliases defined in `.bashrc` even though Bash does not read that file automatically?
17. Which profiles does Bash invoked as `sh` in a login shell normally evaluate?
18. Which variable does interactive non-login Bash invoked as `sh` use to pick a startup file?
19. Does non-interactive non-login Bash invoked as `sh` automatically read `ENV`?
20. Does Bash started with `--posix -c` read `ENV` simply because the variable is set?
21. When is `ENV` used in Bash POSIX mode?
22. Why does `set -o posix` after startup not make Bash re-read startup files?
23. In what ways do POSIX special builtins differ from ordinary commands?
24. Why can `LESSON_VALUE=alpha :` leave the variable set in POSIX mode yet behave differently in ordinary Bash?
25. Why should you not rely on `set -e` inside command substitution for mandatory error handling?
26. How does `. ./helpers.sh` differ from `. helpers.sh` in path clarity?
27. What different environment requirements do `#!/bin/sh` and `#!/usr/bin/env bash` impose?
28. Why can `sh ./script.sh` override the intent of a script's shebang?
29. Is `source` a portable POSIX builtin name?
30. Do Bash aliases and functions automatically propagate to child processes like exported environment variables?
31. Why do CI/cron/systemd often lack the same `PATH` as a personal terminal?
32. Does Dockerfile shell form run Bash by default?
33. How can SSH cases reading `~/.bashrc` differ from normal non-interactive Bash?
34. Why can sourcing all of `~/.bashrc` in a backend script cause failures?
35. What is the security risk of `BASH_ENV` or `ENV` pointing to an untrusted file?
36. Why should you not change the `/bin/sh` symlink to test this lesson?
37. Why does the lab use a symlink named `sh` inside the workspace instead of modifying the system?
38. Do Bash `--noprofile` and `--norc` have the same effect?
39. In PowerShell, is `-NoProfile` equivalent to POSIX mode?
40. Once Bash has started, what is a safe way to check current POSIX mode?

## 21. Suggested Answers

1. `/bin/sh` is a system-chosen executable/symlink; it may be `dash`, `ash`, Bash, or another shell.
2. No; if it is truly `dash`, there is no Bash-provided `BASH_VERSION`. You can check `${BASH_VERSION-}` in POSIX syntax.
3. When the symlink/launcher actually points to Bash, yes. Yet verify; the name `sh` alone is insufficient.
4. Bash simulates `sh`-named startup first, then switches to POSIX mode.
5. `--posix` takes effect from startup; `set -o posix` runs only after commands inside the shell have begun.
6. If present in the environment when Bash starts, it requests POSIX mode and can affect other utilities when passed onward.
7. No. Bash can still support many extensions even in POSIX mode.
8. Because `dash`/`ash` do not necessarily understand Bash-only syntax; only testing on the target shell proves corresponding portability.
9. No. Login and interactive are two independent properties.
10. The character `i` in `$-` in Bash.
11. In Bash, use `shopt -q login_shell` and check the exit status.
12. Only **the first matching file** in precedence order, after evaluating `/etc/profile`.
13. `~/.bashrc` under ordinary Bash rules.
14. `BASH_ENV` if set and startup conditions match.
15. No; Bash opens the filename derived from `BASH_ENV` without searching `PATH`.
16. Because the profile file may **explicitly source** `.bashrc`.
17. `/etc/profile` and `~/.profile`.
18. `ENV`.
19. No.
20. No; `ENV` startup is used for interactive Bash in POSIX mode.
21. When Bash starts interactively under applicable POSIX startup rules.
22. Startup file selection occurs only at initialization; changing options afterward is not retroactive.
23. Command lookup precedence, handling of certain errors, and persistence of assignments preceding special builtins.
24. POSIX mode applies the rule that assignments before special builtins may persist in the shell after the command.
25. Because POSIX mode and ordinary Bash differ on `errexit` inheritance; an `if` condition checks status explicitly.
26. The `./` form specifies a relative path explicitly, avoiding reliance on dot-builtin lookup rules.
27. `/bin/sh` requires the system shell, whereas `/usr/bin/env bash` requires `env` and Bash discoverable via `PATH`.
28. Because the command line already chose the `sh` interpreter; the file's shebang is then a comment to the interpreter.
29. No; use `. ./file` for POSIX compatibility.
30. Not automatically; aliases do not export normally, and Bash functions use a non-portable separate mechanism.
31. They have entrypoints and environments supplied by the scheduler/service manager, and are not required to read terminal profiles.
32. No; Linux images usually use `/bin/sh -c` unless configured otherwise.
33. Bash has an exception detecting certain network daemon/remote non-interactive invocations, though not all SSH environments behave alike.
34. The file may contain interactive commands, output, `exit`, `exec`, or CWD/`PATH` changes, causing unintended side effects.
35. Startup files can execute code with the launching process's privileges, rather than merely supplying data.
36. Because it can alter the interpreter of system scripts and impact the whole machine.
37. It suffices to simulate Bash's `sh` basename strictly within the lab directory's scope.
38. No; they target different groups of Bash startup files depending on shell type.
39. No; `-NoProfile` only controls loading PowerShell profiles, without enabling POSIX syntax/semantics.
40. Use `shopt -oq posix` directly inside the Bash process being checked.

## 22. Checklist Before Writing Startup Configuration or Scripts

| Question | Action to take |
|---|---|
| **Have I verified the `sh` executable?** | Check `command -v sh`, symlinks, and behavior; do not assume `/bin/sh` is always Bash. |
| **Is Bash genuinely needed?** | If using arrays, `[[ ]]`, or Bash-only features, use an explicit Bash shebang/interpreter. |
| **Must the script be POSIX-portable?** | Use `#!/bin/sh` and strictly POSIX syntax; test on target shells, not just Bash POSIX mode. |
| **Is Bash invoked as `sh`?** | Apply the invoked-as-sh startup table and separate POSIX-mode timing. |
| **Was `--posix` enabled from the start?** | Interactive uses `ENV`; non-interactive does not automatically read `ENV`. |
| **Only using `set -o posix` after startup?** | Remember startup files were already selected and read before `set` ran. |
| **Is `POSIXLY_CORRECT` present?** | Check presence/source and scope; avoid setting it globally arbitrarily. |
| **Is the shell login or interactive?** | Use `$-` and `shopt -q login_shell` (if sure it's Bash); do not conflate the two concepts. |
| **Am I putting config in the right file?** | Login Bash checks profiles; interactive non-login Bash checks `.bashrc`; invoked as `sh` follows different rules. |
| **Does one file source another?** | Inspect explicit contents; do not attribute every `source` to default Bash behavior. |
| **Is `BASH_ENV` present?** | For ordinary non-interactive Bash; treat path as a trusted code source. |
| **Is `ENV` present?** | Assume startup only in appropriate interactive POSIX/`sh` contexts. |
| **Do commands print output in startup?** | Move greetings/prompts/completions to the interactive branch to avoid polluting script stdout. |
| **Is `PATH` safe and reproducible?** | Set for the exact job/process, prefer verified executables, never prepend untrusted directories. |
| **Are aliases/functions becoming dependencies?** | Put logic in explicitly loaded scripts/library functions, not terminal aliases. |
| **Using `source`/dot?** | Source only trusted files; use explicit paths, understand impacts on CWD/`PATH`/traps. |
| **Running in cron/SSH/systemd/Docker?** | Identify exact interpreter, command line, environment, and launcher mechanism. |
| **Are secrets in logs or startup?** | Never dump full `env` or enable `set -x` uncontrolled. |
| **Am I altering `/bin/sh` or real profiles?** | No. Practice with subshells and isolated directories. |
| **Did I verify all three labs?** | Compare `bash -c` / `bash --posix -c` / Bash invoked with basename `sh`; check interactive `ENV` if a TTY is available. |

### 22.1. Quick Selection Table

| Scenario | Do not expect | Better choice |
|---|---|---|
| Script `#!/bin/sh` | Bash arrays/`[[ ]]` to always run. | POSIX syntax and tested target shell. |
| Bash interactive non-login | `~/.profile` to always be read. | `~/.bashrc` for interactive config. |
| Bash login | `~/.bashrc` to always be read automatically. | Explicit profile, optionally sourcing `.bashrc` intentionally. |
| Ordinary non-interactive Bash | Terminal aliases to be available automatically. | Self-contained code, explicitly supplied environment; `BASH_ENV` only when genuinely needed. |
| Non-interactive Bash invoked as `sh` | `BASH_ENV` and `ENV` to be read automatically. | Config via argv/env/dedicated app file. |
| Interactive `bash --posix` | `~/.bashrc` to be read by default. | Use `ENV` in a trusted environment. |
| `bash --posix -c` | `ENV` to be read just because the variable exists. | Pass config explicitly in command/job. |
| `bash -c` running then `set -o posix` | Startup files to be re-selected. | Choose mode **before startup** if startup needs to be affected. |
| App in CI/container | `PATH` like dev terminal. | Explicit executable/environment/dependencies. |
| PowerShell script | Reading Bash dotfiles, understanding POSIX mode. | Use PowerShell profiles/options and dedicated config. |

## 23. Summary

**The name used to invoke Bash, POSIX mode, and shell type are three distinct factors.** Bash running under the name `bash` typically selects `.bash_profile`/`~/.bashrc`/`BASH_ENV` depending on login/interactive; Bash invoked as `sh` uses `.profile`/`ENV` rules and switches into POSIX mode after startup; Bash launched with `--posix` enters POSIX mode from the very beginning and uses `ENV` in interactive contexts.

What matters is not only "which file is read" but also **when** the mode is enabled. `set -o posix` does not go back and re-read startup files, and `bash --posix` is still Bash rather than an absolute portability checker. `/bin/sh` may not be Bash; shebangs and interpreter invocations must be chosen explicitly.

**End-of-lesson reminder:** For terminals, keep interactive settings in places meant for interactive shells. For scripts, CI, services, and containers, prefer **explicit interpreters, controlled environments, and configuration independent of personal dotfiles**. When debugging, verify executable → invocation name → login/interactive → POSIX mode → startup sources → `PATH`, in that exact order instead of editing profiles en masse to guess.
