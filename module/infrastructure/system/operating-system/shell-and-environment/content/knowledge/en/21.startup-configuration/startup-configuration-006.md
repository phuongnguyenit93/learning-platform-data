# Comparing Configuration Files of Zsh or Fish

## 1. Why Does Startup Configuration Differ Across Shells?

Someone opens a terminal and sees `PATH` containing familiar directories, `EDITOR` set, a colorful prompt, and shorthand commands working. Yet when running a script in CI, invoking a command over SSH, opening a subshell, or switching from Bash to Zsh/Fish, those settings may vanish, reset, or cause syntax errors.

The reason is rarely "the shell forgot the config," but rather that **different shells select different startup files depending on run mode**, while the syntax and variable scopes of Zsh, Fish, and Bash are not completely compatible.

This lesson belongs to the **Startup Configuration** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to master shells, paths, quoting, environment variables, pipelines, and exit codes; practice organizing `PATH`, functions, aliases, and prompts so the command-line environment is safe and testable, while distinguishing Bash, Zsh, Fish, and PowerShell in automation.

### 1.1. Questions to Answer

Before editing a dotfile, determine:

1. Is the actually running shell **Bash, Zsh, Fish, or PowerShell**?
2. Is it **interactive** (user typing commands) or **non-interactive** (running a script or `-c`)?
3. Is it a **login shell** or a **non-login shell**?
4. Is it reading the exact configuration file you think it is?
5. Does the setting affect only the current shell or was it **exported** to child programs?
6. If configuration breaks, do you have a recovery path that does not require running the broken file again?

Do not infer shell type from the terminal emulator's name. A terminal window can run Bash, Zsh, Fish, `pwsh`, SSH into another machine, or a shell inside a container. An **SSH login session** also does not guarantee every remote command is an interactive shell.

### 1.2. Quick Map

```mermaid
flowchart TD
    A["A shell starts"] --> B{"Which shell?"}
    B --> Z["Zsh"]
    B --> F["Fish"]
    B --> BASH["Bash for comparison"]
    Z --> Z1[".zshenv: broadest scope"]
    Z --> Z2[".zprofile / .zlogin: login"]
    Z --> Z3[".zshrc: interactive"]
    F --> F1["config.fish and conf.d"]
    F --> F2["status is-interactive to gate UI"]
    F --> F3["autoloaded functions / completions"]
    BASH --> BA[".bash_profile / .bashrc per mode"]
```

This diagram reflects only **guidance for choosing where to place configuration**. System-wide paths, detailed sequencing, and special modes depend on version, operating system, installation method, and startup flags.

## 2. Distinguish Interactive from Login Before Inspecting Files

These two properties are **conceptually independent**. A shell can be interactive-login, interactive-non-login, non-interactive-login, or non-interactive-non-login.

| Shell type | Common example | Typical configuration need |
| --- | --- | --- |
| Interactive login | Shell launched by terminal/SSH as a login session | Login environment and prompt/command completion |
| Interactive non-login | Typing `zsh` or `fish` from an existing prompt | Prompt, key bindings, aliases, completions |
| Non-interactive login | Launched in login mode yet executing a command/script | Login environment, yet **must not print UI** |
| Non-interactive non-login | Ordinary `zsh -c '...'` or `fish -c '...'` | Run command with deterministic stdout/stderr and exit code |

**Login** does not mean **interactive**. For instance, a terminal emulator may be configured to run a login shell, while a script run from that very session spawns a separate non-interactive shell.

### 2.1. Starting Shell Differs from the Shell Processing the Script

```sh
# Run from a POSIX shell for illustration:
zsh -c 'print -r -- "Zsh command started"'
fish -c 'printf "%s\n" "Fish command started"'
```

These two commands run only when `zsh` and `fish` are installed. Both examples use `-c` invocation, so they are normally **non-interactive**. They can still read certain startup configurations according to each shell's rules. Do not assume that because a command displays no prompt, **no startup file** ran.

### 2.2. Inspect the Actual Shell Instead of Trusting `$SHELL` Blindly

The `SHELL` environment variable normally indicates the **login shell recorded in account info** or a value passed through the environment. When you invoke `zsh` from Bash, `$SHELL` does not necessarily change to match the currently running program.

In Zsh:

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

In Fish:

```fish
echo "fish version: $version"

if status is-interactive
    echo 'interactive=yes'
else
    echo 'interactive=no'
fi

if status is-login
    echo 'login=yes'
else
    echo 'login=no'
end
```

These are **two snippets in two different languages**. Do not copy Zsh's `then`/`fi` keywords into Fish; Fish uses `if ...; ...; end` or newline-separated blocks per its syntax.

## 3. Zsh: A Chain of Startup Files by Shell Mode

In standard Zsh startup, the relative order of **per-user** files is:

1. `.zshenv` — used for most Zsh invocations, including non-interactive (with exceptions per options/modes).
2. `.zprofile` — when it is a **login shell**, before `.zshrc`.
3. `.zshrc` — when it is an **interactive shell**.
4. `.zlogin` — when it is a **login shell**, after the interactive configuration stage.
5. `.zlogout` — when a login shell exits normally per Zsh semantics.

System files such as `/etc/zshenv`, `/etc/zprofile`, `/etc/zshrc`, `/etc/zlogin`, and `/etc/zlogout` may be read at corresponding points, though **actual paths may be determined by the distribution or Zsh build** (e.g., configuration directories under `/etc/zsh/`). Do not guess system-wide pathnames when editing a specific machine's configuration.

### 3.1. Zsh File Selection Table by Session Type

| User file | Interactive login | Interactive non-login | Non-interactive login | Non-interactive non-login |
| --- | --- | --- | --- | --- |
| `.zshenv` | Usually read | Usually read | Usually read | Usually read |
| `.zprofile` | Read | No | Read | No |
| `.zshrc` | Read | Read | No | No |
| `.zlogin` | Read | No | Read | No |
| `.zlogout` | When login shell exits per applicable rules | No | Per login shell logout rules | No |

This table shows **typical default** rules, and does not apply mechanically when `-f`, `RCS/GLOBAL_RCS`, `ZDOTDIR`, missing files, customized system files, or special compatibility modes are involved. A file might also be explicitly `source`d again by another file, causing duplicate execution.

### 3.2. `ZDOTDIR` Changes Where Zsh Looks for Dotfiles

Zsh uses the `ZDOTDIR` variable as the base directory for locating several user startup files; when unset, the location is normally the home directory. For example:

```zsh
print -r -- "HOME=$HOME"
print -r -- "ZDOTDIR=${ZDOTDIR:-<unset>}"
```

If configuration points `ZDOTDIR` to a dedicated dotfiles directory, inspecting only `~/.zshrc` can miss **the file actually being loaded**. Before moving files, understand **where and when `ZDOTDIR` was set**; even which early files are found depends on that value.

Do not arbitrarily set `ZDOTDIR` to a nonexistent directory or one outside your control, as the shell may fail to locate needed configuration.

### 3.3. Zsh Can Read Startup Files Even with `zsh -c`

```sh
zsh -c 'print -r -- "non-interactive command"'
```

For ordinary Zsh, the `.zshenv` stage is still relevant even when the shell is non-interactive. If this file prints greetings to stdout, emits JSON data, alters exit codes with trailing commands, or calls programs requiring a TTY, it can **break machine-invoked commands**.

**Important principle:** put in `.zshenv` **only very early, very small, non-printing settings valid even for non-interactive shells**. Activities meant solely for interactive users belong in `.zshrc`.

## 4. Putting the Right Responsibilities in the Right Zsh File

There is no rule requiring everyone to use the exact same set of dotfiles. However, the following split helps prevent prompts and interactive tools from running inside shell scripts:

| Configuration type | Usually appropriate Zsh location | Reason |
| --- | --- | --- |
| Minimal, strictly early variables | `.zshenv` if genuinely needed | Broad scope; affects non-interactive invocations too |
| Environment for login sessions | `.zprofile` | Read when shell is login |
| Prompt, completion, aliases, history, key bindings | `.zshrc` | Serves interactive sessions only |
| End-of-login work if specially needed | `.zlogin` | Runs after interactive config in login shells |
| Actions for login shell logout | `.zlogout` | Does not replace cleanup for arbitrary scripts |

### 4.1. Minimal `.zshenv` Example

```zsh
# ~/.zshenv -- small example, prints no output.
export LANG=vi_VN.UTF-8
```

This is a syntax example, **not a mandatory recommendation to set `LANG` to that value**. The `vi_VN.UTF-8` locale might not be installed on the machine, and forcing `LANG` in every child Zsh can surprise tools expecting another locale. On many systems where login/OS config already sets locale properly, **this line is unnecessary**.

A practical approach is keeping `.zshenv` nearly empty. If variables must be passed to **every program, including ones not launched from Zsh**, configuring environment at the OS/session/service-manager level may fit better than a Zsh-only startup file.

### 4.2. `.zprofile` Example for Login Environment Setup

```zsh
# ~/.zprofile -- illustrative only.
if [[ -d "$HOME/.local/bin" ]]; then
    path=("$HOME/.local/bin" $path)
    typeset -U path
fi
```

In Zsh, the special array `path` is tied to the `PATH` variable; assigning elements to the array updates `PATH`. `typeset -U path` keeps unique elements per Zsh's mechanism, useful when configuration is reloaded.

However, changing `PATH` in `.zprofile` affects only **login Zsh**. If a `zsh -c` command runs in an environment that did not inherit that `PATH`, it will not automatically read `.zprofile` to add the directory. When `PATH` is required for non-interactive tasks, select **the environment-initialization point actually used by the task**, rather than relying solely on login dotfiles.

### 4.3. `.zshrc` Example for Interactive Use

```zsh
# ~/.zshrc -- for interactive Zsh only.
HISTSIZE=5000
SAVEHIST=5000
setopt HIST_IGNORE_DUPS

alias ll='ls -l'
PROMPT='%n@%m:%~%# '

autoload -Uz compinit
compinit
```

These `PROMPT`, `setopt`, `autoload`, and `compinit` examples are **Zsh syntax**, not Fish or POSIX `sh` syntax. `compinit` may check the security of completion directories and issue warnings; do not disable security checks merely to silence warning messages.

The `.zshrc` file is read every time an eligible interactive Zsh starts, so configuration should **avoid running slow programs**, making network requests, or appending duplicate `PATH` entries. Never prompt users for passwords on every shell startup.

### 4.4. `.zlogin` Is Not a Copy of `.zprofile`

Both files relate to login shells, yet at **different times**. `.zprofile` is processed before interactive `.zshrc` configuration, whereas `.zlogin` normally runs **after**. Do not duplicate the same `PATH`-modifying commands or daemon launches in both files.

If you have no special need, you are **not required to create `.zlogin`**. Most users need only the few files that genuinely serve their needs.

### 4.5. `.zlogout` Is Not a Reliable Teardown Handler

`.zlogout` relates to **login shell termination**; it does not run at the end of every Zsh script, is not a transaction rollback mechanism, and is not guaranteed to run when a process receives `SIGKILL` or the machine loses power. To release resources created by a specific script, use **in-script traps/cleanup** with clear lifecycles rather than relying on a user logout dotfile.

## 5. Fish: A Different Configuration Organization from Zsh

Fish (*friendly interactive shell*) focuses on command-line usability, yet **is not a POSIX `sh` syntax interpreter**. Common user configuration files are:

```text
~/.config/fish/
├── config.fish
├── conf.d/
│   ├── 10-environment.fish
│   └── 40-interactive.fish
├── functions/
│   └── croot.fish
└── completions/
    └── mytool.fish
```

This tree illustrates layout; filenames under `conf.d`, `functions`, and `completions` are examples, not default files guaranteed to exist.

Fish usually uses **`$XDG_CONFIG_HOME/fish`** if `XDG_CONFIG_HOME` is appropriately set, with **`$HOME/.config/fish`** as the common default. System-wide and package-provided configurations can live in other directories such as `/etc/fish/` or vendor directories depending on packaging. Therefore, paths a user sees may not match an example from another distro verbatim.

### 5.1. `config.fish` and Non-Interactive Startup

Fish typically reads startup config and corresponding snippets **not only when interactive**. Do not put greeting prints, password prompts, or TTY-requiring programs at the top level of `config.fish` without conditional checks.

Conceptual pitfall example:

```fish
# DO NOT place directly at the top of config.fish:
echo 'Welcome to my terminal'
read -P 'Enter your name: ' username
```

If a tool invokes `fish -c '...'` and expects stdout to contain solely machine-readable data, the `Welcome` line can corrupt output. Without a TTY stdin, `read` may also block, fail, or consume input meant for child programs.

### 5.2. Using `status is-interactive`

Fish provides shell-mode checks through the `status` builtin:

```fish
# ~/.config/fish/config.fish -- illustrative.

set -gx EDITOR vim

if status is-interactive
    set -g fish_greeting ''
    alias ll 'ls -l'
end
```

Meaning:

- `set -gx EDITOR vim` sets `EDITOR` in Fish's global scope and **exports** it to child processes.
- `status is-interactive` is true only when Fish is running interactively.
- `fish_greeting` is a variable Fish uses to control the startup greeting per version behavior.
- `alias` in Fish provides command shorthand for interactive sessions; it is not a POSIX shell macro with all the same rules.

Do not assume `vim` is always installed; pick an editor actually available in the environment. The sample config does not require running network calls or writing files at startup.

### 5.3. Using `status is-login` for Login-Specific Settings

```fish
if status is-login
    # Settings specific to login sessions, if needed.
end

if status is-interactive
    # Prompt, key bindings, aliases, and UI.
end
```

Unlike Zsh, Fish **does not have separate `.zprofile`, `.zshrc`, `.zlogin` files per role**. You can organize logic in `config.fish` or snippets and use `status is-login`/`status is-interactive` to restrict parts belonging to one session type.

If a setting is needed by **processes not launched through Fish**, configuring it in `config.fish` will not cover all cases either. Consider initializing the environment at the user-session, OS, or service-manager level.

## 6. Fish `conf.d`: Splitting Configuration into Snippets

The `conf.d` directory holds **`*.fish`** files automatically loaded by Fish during startup per its mechanism. This feature separates environment, plugins, and interactive pieces instead of maintaining one long, unwieldy `config.fish`.

Example:

```text
~/.config/fish/conf.d/
  10-editor.fish
  20-path.fish
  60-ui.fish
```

Each snippet can contain valid Fish syntax:

```fish
# ~/.config/fish/conf.d/10-editor.fish
set -gx EDITOR vim
```

And:

```fish
# ~/.config/fish/conf.d/60-ui.fish
if status is-interactive
    alias ll 'ls -l'
end
```

### 6.1. Loading Order Differs from Manual `source` in Bash

Under modern Fish initialization, configuration snippets are normally loaded during initialization **before loading the user's `config.fish`**, following ordering and precedence rules across user, system, and vendor config directories.

Snippets with the same filename across multiple locations may be subject to **filename-based precedence/shadowing** rules; do not assume "every file with the same name runs sequentially" or "all directories merge and sort globally by name." Details can vary across versions and packaging; when distributing libraries widely, consult startup docs for the **exact Fish version deployed**.

**Practical consequence:** use `30-path.fish` and `40-ui.fish` to express intentional ordering **within the snippet set you manage**, without treating numeric prefixes as a real-time contract across unrelated third-party snippets.

### 6.2. Snippets Must Also Avoid Side Effects

Even when split into small files, Fish can still run them when invoked via:

```sh
fish -c 'printf "%s\n" "OK"'
```

If a snippet prints data to stdout, the command given to `-c` may receive unintended output. If a snippet appends to `PATH` incrementally every run, child environments can suffer duplicate-path bloat.

A good startup snippet should:

- Have a single responsibility and clear name.
- Never prompt the user in non-interactive phases.
- Never download/install software over the network automatically.
- Never run destructive commands or mutate resources just from opening a shell.
- Check `status is-interactive` when setting prompts, aliases/keybindings, or UI features.
- Minimize unnecessary global/universal variables.

### 6.3. `config.fish` Is Not a "File to Source All Snippets"

Because Fish automatically loads `conf.d/*.fish`, do not write a loop in `config.fish` to `source` all those files again. Reloading them can duplicate aliases/functions, append `PATH` multiple times, register handlers twice, or run plugins twice.

If migrating from a monolithic config file to `conf.d`, establish **a single owning source** for each group of settings, then delete duplicate calls rather than keeping both "just in case."

## 7. Fish `functions` and `completions`: Autoloaded on Demand

A notable distinction: Fish has a mechanism to **automatically search and load function definitions** from directories in `fish_function_path`, alongside autoloading completions from `fish_complete_path`.

### 7.1. One Function in Its Own File

Example creating `~/.config/fish/functions/croot.fish`:

```fish
function croot --description 'Go to workspace'
    cd "$HOME/workspace"
end
```

When Fish needs the `croot` function, it can automatically locate `croot.fish` along the function search path. Users do not necessarily need `source ~/.config/fish/functions/croot.fish` in `config.fish`.

This example works only when `$HOME/workspace` exists. If absent, `cd` reports an error—more observable than silently changing to a different directory.

**Naming rule:** a function file normally matches the function name, e.g., `croot.fish` defines `function croot ... end`. Misnaming the file can prevent autoloading from triggering when expected.

### 7.2. A Completion Definition

Example in `~/.config/fish/completions/mytool.fish`:

```fish
complete -c mytool -l verbose -d 'Enable verbose output'
complete -c mytool -l dry-run -d 'Preview without changes'
```

Fish can automatically load the corresponding `complete` commands when the user requests completion suggestions for `mytool`. Not all completion definitions need to execute every time any shell opens.

**Security warning:** completion scripts and functions are **shell code that can execute in the user's session**. Never take completion files from untrusted sources or prepend directories writable by others to search paths.

### 7.3. Why Might a Function Not Appear When Inspecting Only `config.fish`?

A Fish function can come from:

- Autoload files under the user's `functions/`.
- System/vendor-supplied functions directories.
- Direct definitions in `config.fish` or a snippet.
- Functions added dynamically by a plugin or command in the session.

When debugging, inspect the function lookup mechanism and definition location instead of concluding "it's not in `config.fish`, so Fish isn't reading it."

### 7.4. `funcsave` and Function Persistence

In Fish, a function defined **temporarily in the current session** can be saved as an autoload file using a tool like `funcsave` when intentionally requested. That is a persistent configuration write; it is not mandatory after every function definition.

Before saving, check whether the function name collides with a system/plugin function. If it collides, the user file can **shadow** the function provided by the other source.

## 8. Fish: Global, Local, and Universal Variables Differ from Zsh/Bash

Fish uses the `set` builtin to manage variables, with scopes and export attributes. In Fish, variables can typically be:

| Fish syntax | General meaning |
| --- | --- |
| `set -l name value` | **Local** variable within applicable scope |
| `set -g name value` | **Global** variable for the Fish session |
| `set -U name value` | **Universal** variable persisted and shared across Fish sessions |
| `set -gx name value` | Global variable **exported** to child processes |
| `set -Ux name value` | Universal **exported** variable; use caution regarding persistence |
| `set -e name` | Erase a variable per scope/arguments used |

In Bash/Zsh, environment variables pass to child processes via `export`. In Fish, export attributes are managed using `set -x`/`set -gx`/etc., rather than POSIX shell's `export NAME=value` syntax.

### 8.1. Universal Variables Exist Beyond One Terminal

```fish
# Illustration: set -U can persist across Fish sessions.
set -U MY_SHELL_PREFERENCE 'compact'
```

When `-U` is used, the value can outlive the current shell and be observed by other Fish sessions. This is useful for user preferences, yet **should not be used casually for temporary script state**.

If a `set -U` command sits in `config.fish` and runs again every time Fish opens, it can **overwrite changes the user made in an earlier session**, defeating the purpose of persistent preferences.

Avoid manually editing the universal-variables storage file. Use Fish's variable commands and inspect scope before changing values.

### 8.2. Checking Which Scope a Variable Belongs To

In Fish:

```fish
set -S PATH
set -S fish_user_paths
set -S EDITOR
```

Depending on version, `set -S` displays information about scope, export status, and variable values. This is safer for discovering **where a variable came from** than running `echo $PATH` and guessing.

If sensitive variables exist, **do not print raw values to logs or share screenshots**. Inspect non-sensitive metadata or redact secrets before reporting bugs.

### 8.3. Fish Is a Shell with List Semantics

In Fish, a variable can hold multiple elements:

```fish
set -l items 'one item' 'second item' ''
for item in $items
    printf 'ITEM=<%s>\n' "$item"
end
```

Here `$items` expands into its elements, and Fish **does not automatically split strings on spaces like POSIX shells**. This difference directly affects how you configure `PATH` and pass path lists.

Do not copy `for x in "$@"` verbatim from Bash to Fish: Fish uses `$argv` for function arguments and has different quoting/array rules.

## 9. Configuring `PATH` Properly: How Does Zsh Differ from Fish?

**`PATH`** determines which directories are searched when the shell needs to run a command without an absolute path. It is both a convenience and a security variable: **prepending an untrusted directory to `PATH` can cause a spoofed program to run before the real program**.

### 9.1. In Zsh, `PATH` and the `path` Array Are Linked

```zsh
# Read-only list of paths in Zsh:
print -rl -- $path
```

Zsh supports the `path` array tied to the `PATH` string. Example adding a directory only if it exists:

```zsh
if [[ -d "$HOME/.local/bin" ]]; then
    path=("$HOME/.local/bin" $path)
    typeset -U path
fi
```

Key points:

- `[[ -d ... ]]` is valid Zsh/Bash conditional syntax, not Fish's `test`.
- `"$HOME/.local/bin"` keeps a path containing spaces as **one array element**.
- `typeset -U path` avoids duplicate elements per Zsh's mechanism and order.
- If the directory is placed at the front of `PATH`, programs inside it gain **higher resolution priority** than later directories.

Do not put `.` or a world-writable directory at the **front of `PATH`** just for convenience. For critical scripts, consider absolute paths to verified programs.

### 9.2. In Fish, Prefer `fish_add_path` When Available

In modern Fish versions with `fish_add_path`:

```fish
if test -d "$HOME/.local/bin"
    fish_add_path "$HOME/.local/bin"
end
```

This command manages path additions per Fish rules and typically avoids duplicate elements. However, **depending on options and version, it may update `fish_user_paths` in a way that persists across Fish sessions**; therefore, do not treat it purely as a temporary per-subshell change.

To inspect state:

```fish
for directory in $PATH
    printf '%s\n' "$directory"
end

set -S fish_user_paths
```

If you added a directory via configuration and want to change where it is managed, check **both config files and universal variables**; deleting a line in `config.fish` does not necessarily remove a value previously saved to `fish_user_paths`.

### 9.3. Why Not Write Zsh's `export PATH=...` Verbatim into Fish?

POSIX/Zsh example:

```zsh
export PATH="$HOME/.local/bin:$PATH"
```

Fish does not treat this line as an equivalent ordinary variable assignment. Typical Fish syntax is:

```fish
set -gx PATH "$HOME/.local/bin" $PATH
```

In Fish, `PATH` is handled according to multi-element path variable rules; when exported to external programs, it converts to the environment format programs expect. **Do not** take a colon-separated concatenated POSIX string and force it into a single list element without understanding how Fish handles path variables.

For Fish versions with `fish_add_path`, that helper is usually easier to maintain than rebuilding the entire `PATH` manually as a string.

### 9.4. `PATH` Changed by Startup May Not Be Seen by Other Scripts

Suppose you add `$HOME/.local/bin` in `.zshrc`. A script launched with `sh script.sh` from an open Zsh terminal **can inherit that `PATH`**, because Zsh exports `PATH` to child processes. Yet the same script run from cron or a service manager **does not pass through that Zsh terminal** and may receive a different `PATH`.

Similarly, Fish can place directories into the `PATH` of shells it launches, without altering the environment of a program launched **outside Fish's process tree**.

**Principle:** a child program inherits the environment of its **direct parent process in the launch chain**, rather than hunting down user dotfiles just because those files exist on disk.

## 10. Bash for Comparison: Do Not Copy Bash's File-Loading Strategy to Zsh

In Bash running in standard modes:

- **Interactive login Bash** typically reads `/etc/profile` and then **the first existing file** among `~/.bash_profile`, `~/.bash_login`, `~/.profile`.
- **Interactive non-login Bash** typically reads `~/.bashrc`, alongside system configurations if added by the distribution.
- **Non-interactive Bash** may read a file from **`BASH_ENV`** per Bash rules, rather than loading `~/.bashrc` by default.
- When Bash is invoked as `sh` or with special options, rules may differ; do not extrapolate the rules above to all modes.

Summary table:

| Intent | Typical Bash | Typical Zsh | Typical Fish |
| --- | --- | --- | --- |
| Interactive configuration | `~/.bashrc` | `~/.zshrc` | `config.fish`/`conf.d` guarded by `status is-interactive` |
| Login environment | `~/.bash_profile`, `~/.bash_login`, or `~/.profile` | `~/.zprofile` and sometimes `~/.zlogin` | `status is-login` logic in Fish files |
| Very early/non-interactive config | `BASH_ENV` depending on case | `.zshenv` with broad scope | `config.fish`/`conf.d` at startup; must gate UI |
| Autoloaded completions/functions | Usually configured explicitly via builtins/scripts | Autoload features and `compinit` | `functions/` and `completions/` |
| Scripting language | Bash with POSIX extensions | Zsh with its own syntax/options | Fish is not POSIX `sh`-compatible |

**Note:** in Bash, a `.bash_profile` configuration often explicitly sources `.bashrc` to share interactive settings, yet that is **decided by the user/distributor**, not an assumption that every login Bash reads both files automatically the same way.

Similarly, putting `source ~/.zshrc` inside `.zprofile` "to be sure it is read" typically causes interactive sections to **run twice**, because interactive login Zsh already reads `.zshrc` in its normal flow.

### 10.1. `BASH_ENV` Is Not `.zshenv`

Similar names invite confusion. `BASH_ENV` is an **environment variable name** that can point to a startup file read by non-interactive Bash under applicable conditions. `.zshenv` is a Zsh **dotfile name** with its own discovery/loading rules.

Do not set `BASH_ENV=$HOME/.zshenv` just to "share environment": the two languages can differ in syntax, and configuration safe for one shell is not automatically safe for the other.

### 10.2. Run Scripts with the Selected Interpreter, Not by Relying on Default Shell

A script beginning with:

```sh
#!/bin/sh
printf 'Portable shell script\n'
```

should use POSIX `sh` syntax if portability is desired. If a script requires Bash arrays, `[[ ... ]]` expressions, or `mapfile`, select **Bash** explicitly; if a script uses `set -gx` or `function name ... end`, that is **Fish** syntax.

Typing inside a Zsh terminal does not mean `#!/bin/sh` will be executed by Zsh. When invoking `sh script.sh`, the actual interpreter is whichever `sh` program is invoked.

## 11. PowerShell Profiles Are Yet Another Mechanism

In PowerShell, the automatic variable **`$PROFILE`** provides the path to the profile script corresponding to the user/host, and also has properties for profiles shared across hosts or scoped to a single host.

**Read-only** example:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost

Test-Path -LiteralPath $PROFILE
```

PowerShell has multiple profile scopes (AllUsers/CurrentUser, AllHosts/CurrentHost). Exact reading order and paths depend on host, platform, and version; when debugging, inspect the exact `$PROFILE` value **inside the PowerShell session experiencing the issue**.

### 11.1. PowerShell Does Not Read `.zshrc` or `config.fish` as Its Profile

A terminal emulator launching `pwsh` follows PowerShell's profile mechanism, and does not automatically read `~/.zshrc` simply because the user also uses Zsh on the same machine.

```powershell
if (Test-Path -LiteralPath $PROFILE) {
    Get-Content -LiteralPath $PROFILE
}
```

Do not paste Zsh's `export PATH=...` verbatim into a PowerShell profile; PowerShell uses syntax like `$env:PATH` and handles paths differently across OSes/hosts.

### 11.2. Launching Without Profile for Diagnostics

PowerShell has the option:

```text
pwsh -NoProfile
```

This opens a session without loading PowerShell profiles per that option. It is a way to **separate profile bugs from PowerShell core bugs**; it does not mean the program stops inheriting environment variables from its parent process or avoids host/OS policies.

Similarly, Zsh and Fish have startup options to reduce/skip configuration depending on version, yet exact rules differ. Do not pass `-NoProfile` to Fish or Zsh expecting PowerShell behavior.

## 12. Inherited Environment: Common Ground Across All Three Shells

When a process spawns a child process, **exported** environment variables are part of the data the child normally receives via OS APIs. This explains why:

- `PATH` settings in interactive Zsh can affect a program launched by Zsh afterward.
- A `fish -c` launched by Bash can inherit variables exported by Bash, even if no Fish file sets them.
- A command run by a service manager does not automatically receive variables set inside `.zshrc` or `config.fish` of another terminal window.
- Variable changes inside a child do not automatically update the parent's environment.

### 12.1. Observation Example in Zsh

```zsh
export DEMO_ENV='from-parent-zsh'

zsh -c 'print -r -- "Zsh child: $DEMO_ENV"'
fish -c 'printf "Fish child: %s\n" "$DEMO_ENV"'
```

If `fish` is installed and startup files do not overwrite `DEMO_ENV`, both children can read the exported variable. There is no need to place that variable into both dotfiles for the child to inherit it.

### 12.2. Observation Example in Fish

```fish
set -gx DEMO_ENV 'from-parent-fish'

fish -c 'printf "Fish child: %s\n" "$DEMO_ENV"'
zsh -c 'print -r -- "Zsh child: $DEMO_ENV"'
```

Again, the commands work only when the target programs are installed. For critical variables, check **both variable export and whether startup scripts overwrite it**.

### 12.3. Do Not Use the Environment for Every Kind of Data

Environment variables are normally **string data passed to child processes** and have broader visibility than a local shell variable. They can be inspected via system utilities, logs, or privileged processes.

Do not export passwords, tokens, and unnecessary secrets to the entire process tree just to use a shortcut alias. If a tool needs a secret, choose an appropriate secret-management mechanism and permissions, limiting recipients and lifetimes.

### 12.4. New Sessions Do Not Make Other Shells Re-Read Dotfiles

When opening a new terminal, the new shell reads its own startup files. However, **an already-running process** normally does not re-read dotfiles when files change. Editing a config file does not mean all existing shells receive the new config.

To apply changes immediately in the current shell, you can source the right file in that shell's syntax, keeping in mind that **this executes code in the current session**, potentially changing `PATH`, aliases, traps, working directory, or active variables. The safest practice is testing in **a new shell** first, then deciding whether to reload an active working session.

## 13. Inspecting Session Type and Config Sources Instead of Guessing

The best diagnostic approach is a **controlled experiment**, rather than directly editing the main dotfile and closing all terminals. The goal is distinguishing "file was not read," "file was read yet the `if` branch did not run," and "file ran yet variable was not exported."

### 13.1. Testing Zsh Modes

When Zsh is installed, try in a practice terminal:

```sh
zsh -c 'print -r -- "plain -c; interactive=$options[interactive]"'
zsh -l -c 'print -r -- "login -c; login=$options[login]"'
zsh -i -c 'print -r -- "interactive -c; interactive=$options[interactive]"'
```

Both `-c` commands request execution of the passed command. `-l` requests login mode, while `-i` requests interactive mode.

**Note:** using `-i` without a TTY can produce unusual job-control/terminal messages. The patterns above only illustrate differences, not a guarantee that every startup config will print identically.

### 13.2. Testing Fish Modes

```sh
fish -c 'status is-interactive; and echo interactive; or echo noninteractive'
fish -l -c 'status is-login; and echo login; or echo nonlogin'
fish -i -c 'status is-interactive; and echo interactive; or echo noninteractive'
```

These are **Fish commands inside `-c` strings**. `and`/`or` is Fish conditional syntax; the outer shell passes the single-quoted command string as literal data. If an existing config blocks interaction or hits a startup error, some calls may emit unexpected logs—which is itself a useful signal to investigate.

Like Zsh, forcing `-i` in a terminal-less environment can cause differences depending on the app or current config.

### 13.3. Comparing When the Shell Is Invoked by Another Manager

Contexts to test separately:

| Launch method | Questions to verify |
| --- | --- |
| Terminal opening Zsh directly | Does the terminal request a login shell? What is `ZDOTDIR`? |
| Typing `fish` from Zsh | Does Fish receive `PATH`/`EDITOR` exported from Zsh? |
| Typing `zsh` from Fish | Does the new non-login Zsh read `.zprofile`? |
| `zsh -c '...'` | Does `.zshenv` emit output or alter `PATH` unexpectedly? |
| `fish -c '...'` | Does Fish config/snippets contain unguarded interactive logic? |
| SSH remote command | Is a PTY present; what are actual login/interactive flags of remote shell? |
| CI or service manager | Who sets `PATH` and environment before the shell is invoked? |
| PowerShell `pwsh -NoProfile` | Does the issue still occur without loading the PowerShell profile? |

Do not assume that running `ssh host command` and opening `ssh host` will read **the exact same startup files**. Which shell `sshd` invokes, whether a PTY exists, `-c` arguments, and target host config all matter.

### 13.4. Checking Existing Files Without Creating New Ones

In Zsh:

```zsh
for file in "${ZDOTDIR:-$HOME}"/.zshenv \
            "${ZDOTDIR:-$HOME}"/.zprofile \
            "${ZDOTDIR:-$HOME}"/.zshrc \
            "${ZDOTDIR:-$HOME}"/.zlogin
do
    if [[ -f "$file" ]]; then
        print -r -- "exists: $file"
    fi
done
```

In Fish:

```fish
if test -f "$HOME/.config/fish/config.fish"
    printf 'Found default-location config.fish\n'
end
```

Both examples **only check existence**; they do not prove the shell sourced any file. For Fish, if `XDG_CONFIG_HOME` is non-default, check the actual config path; the example intentionally notes "default-location."

## 14. Diagnosing Startup Issues by Symptom

| Symptom | Possible cause | How to inspect and fix |
| --- | --- | --- |
| Zsh terminal has alias, `zsh -c` lacks it | Alias lives in `.zshrc` (interactive-only) | Do not rely on aliases in scripts; invoke real programs |
| `zsh -c` emits greeting before JSON | `.zshenv` or a file sourced from it prints to stdout | Move greeting to `.zshrc` or interactive guard |
| Login Zsh adds `PATH` twice | Both `.zprofile` and `.zshrc` edit `PATH` or cross-source | Assign one owner; use deduplicating lists |
| Fish `fish -c` prompts for input | `config.fish`/snippet runs unguarded `read` | Use `status is-interactive` before UI |
| Fish function file does not work automatically | Wrong filename, wrong `fish_function_path`, or shadowed function | Check autoload behavior and function location |
| Fish completion does not appear | Wrong filename/completion search path or wrong command | Check `fish_complete_path` and matching `*.fish` file |
| Deleted `fish_add_path` yet `PATH` still keeps old directory | `fish_user_paths` was persisted | Inspect `set -S fish_user_paths` before deleting value |
| Zsh still uses `.zshrc` in another location | `ZDOTDIR` points to another directory | Inspect `ZDOTDIR` and active startup file |
| CI cannot find command in `~/.local/bin` | `PATH` set only in interactive/login shell | Set `PATH` explicitly in CI/job or process launcher |
| SSH remote command has extra output | Startup file prints prompt/greeting or plugin logs to stdout | Remove unnecessary output in non-interactive startup |
| Sourcing file gives syntax error | Loaded file of another shell, e.g., Fish in Zsh | Pick right interpreter and compatible syntax |
| PowerShell opens fast with `-NoProfile`, slow normally | Profile/imported scripts run heavy tasks | Inspect profile, modules, and initialization commands |
| `PATH` changes after login on macOS | System config or path helper runs in login phase | Check system/user file order and real `PATH` policy |
| Shell opens slowly after installing plugin | Plugin manager, completion, or network runs at startup | Initialize only when interactive; check source count |
| Function collides with real command name | User function/alias shadows command or `PATH` prioritizes another path | Use inspection commands like `type`, `whence`, or Fish tools |

### 14.1. Syntax Check Before Reloading Config

With Zsh you can check **syntax of a file** without running its body:

```sh
zsh -n "$HOME/.zshrc"
```

If using `ZDOTDIR`, substitute the **actual file path**. `zsh -n` helps catch parse errors, yet **does not prove commands inside will run successfully** or safely.

Fish has a syntax-check tool:

```sh
fish -n "$HOME/.config/fish/config.fish"
```

The Fish path above applies to the default location; when `XDG_CONFIG_HOME` has changed, use the right path. Passing syntax check **does not** guarantee plugins, `PATH`, network, or commands called by the file will succeed at runtime.

### 14.2. When You Need to Know Where a Command Name Points

In Zsh:

```zsh
whence -va python
whence -va git
```

In Fish:

```fish
type -a python
type -a git
```

These are **observational** command-resolution examples. Replace `python`/`git` with the problematic program. If the program is not installed, the tool reports not found; that is not necessarily a startup error.

Distinguish whether a name resolves to an **alias, function, builtin, or executable**. A command working at the prompt does not prove a corresponding external binary exists in the `PATH` a non-interactive script will use.

### 14.3. Timing Startup Without Sacrificing Security Checks

Some Zsh configurations take long to start because they run plugin managers, call `compinit` repeatedly, or perform network checks. You can measure startup time of a test session:

```sh
# If the environment provides the time utility:
time zsh -i -c 'exit'
time fish -i -c 'exit'
```

Results can be skewed by system load, caches, terminals lacking a TTY, and forcing interactive mode. Do not optimize based on a single measurement. **Never disable completion security checks or source scripts from untrusted directories just to save a few milliseconds.**

## 15. Migrating from Zsh to Fish or Vice Versa Without Breaking Config

There is no reliable automatic dotfile converter to turn all Zsh syntax into Fish. Migrate the **configuration intent**, not just the file extension.

### 15.1. Inventory Before Migrating

| Existing item | Zsh | Fish | Safe migration approach |
| --- | --- | --- | --- |
| Environment variable | `export NAME=value` | `set -gx NAME value` | Check scope and whether export is needed |
| `PATH` | `path=(...)`, `export PATH=...` | `fish_add_path`, `set -gx PATH ...` | Check order, trust, duplicates |
| Alias | `alias ll='ls -l'` | `alias ll 'ls -l'` or function | Test arguments and quoting |
| Function | `name() { ... }` | `function name ... end` | Rewrite conditional logic and arguments |
| Function arguments | `"$@"`, `$1` | `$argv`, `$argv[1]` | Preserve individual args; avoid word splitting |
| Conditionals | `if [[ ... ]]; then ... fi` | `if test ...; ...; end` | Convert syntax rather than copying verbatim |
| Loops | `for x in ...; do ...; done` | `for x in ...; ...; end` | Verify list and glob handling |
| Prompt | `PROMPT=...` | `fish_prompt` function | Do not pass Zsh prompt strings as Fish commands |
| Completion | `compinit`, `fpath`, completion scripts | `completions/*.fish`, `complete` | Use each shell's native format |
| Login-only | `.zprofile` or `.zlogin` | `status is-login` | Place only login-needed settings |
| Interactive-only | `.zshrc` | `status is-interactive` | Keep non-interactive startup clean |

### 15.2. Migrate in Small Batches

1. **Back up** real config files before editing, using trusted storage and proper permissions.
2. Start with a **minimal** config that opens new shells cleanly.
3. Migrate non-sensitive environment variables, then verify `PATH`.
4. Migrate low-dependency functions/aliases, and only later completions and prompts.
5. Test both non-interactive `-c` and interactive, login, and non-login sessions as work requires.
6. Only after verifying, consider changing the account's **default login shell**.

Do not edit `/etc/passwd` or run login-shell change commands by guessing; changing login shells should use system-approved tools while understanding impacts on SSH, recovery, and work environments.

### 15.3. Do Not Set Fish as the Interpreter for POSIX Scripts

If you have a script:

```sh
#!/bin/sh
if [ "$#" -ne 1 ]; then
    printf 'Need one argument\n' >&2
    exit 2
fi
printf 'Argument=<%s>\n' "$1"
```

that script should continue running under `sh` per contract. Switching your interactive shell to Fish **does not require** rewriting every POSIX script into Fish.

If you want to write **a new Fish script**, use a shebang matching where Fish is installed and write Fish syntax; verify the actual interpreter on target machines rather than inferring its path from prompt appearance.

### 15.4. Migrating Prompts and Completions Is Usually Harder Than Environment Variables

Zsh has prompt expansion via `PROMPT`, its own completion system, and plugins. Fish uses functions such as `fish_prompt` and `complete` syntax. Do not assign a Zsh prompt string with `%n`/`%m` escapes to Fish hoping it will render automatically.

For plugins, consult **version-matched** documentation and load libraries only from trusted sources. Plugins can run code at startup, change `PATH`, or register handlers; they are part of the **shell startup trust chain**.

## 16. Security and Trustworthiness of Startup Files

A dotfile is not merely configuration data. When a shell **sources** or loads a startup file, it **executes code with that shell's own privileges**. A harmless line setting a prompt differs completely from running a program that fetches network code, alters environment variables, or changes directory permissions.

### 16.1. Avoid Sourcing from Untrusted Paths

Example pattern requiring scrutiny:

```zsh
# Do not auto-load if the path can be written by others:
# source "$some_shared_dir/zsh/plugin.zsh"
```

The danger lies not in the `source` command itself, but in **the path, write permissions, and contents of the executed file**. If a directory in a plugin list or autoload function path is writable by others, a spoofed file can run in the user's session.

Precautions:

- Check permissions and ownership of dotfiles, parent directories, and plugins before loading.
- Never treat URLs, downloaded files, or files in public temporary directories as trustworthy just because their name looks like a plugin.
- Never disable Zsh completion permission warnings merely to bypass the check.
- Avoid putting directories writable by others at the **front of `PATH`**, Zsh's `fpath`, or Fish's `fish_function_path`.
- Never run unverified shell configurations with administrative privileges "just to make it work."

### 16.2. Limit `eval` with Untrusted Data

Some version managers request dynamic setup using code printed by their binary. Before using patterns like:

```zsh
# Illustrative only; DO NOT run before verifying the tool:
# eval "$(trusted_tool init zsh)"
```

verify which `trusted_tool` program `PATH` resolves, whether it genuinely comes from a trusted source, and whether its output matches the current shell.

An `eval` call turns an **output string** into shell code. If the program or `PATH` is controlled by another party, this creates code execution right upon opening a terminal. The same vetting applies to dynamic code-loading patterns in Fish despite differing syntax.

### 16.3. Startup Should Not Have Large Side Effects

Actions in startup files execute **every time an eligible shell starts**. A "run-once" action placed in the wrong file can run dozens of times as an IDE spawns terminals, tools launch subshells, or scripts use nested shells.

Avoid:

- Installing/updating packages or running automatic system updates.
- Creating or deleting files at unvalidated paths.
- Launching new services/daemons every time a terminal opens.
- Prompting for passwords or reading stdin on non-interactive startup paths.
- Printing banners to stdout of machine-readable commands.
- Overwriting variables like `PATH`, `HOME`, or `XDG_CONFIG_HOME` with arbitrary values.

For periodic tasks or service management, use a **scheduler/service manager** instead of shell-open logic.

### 16.4. `PATH` Can Be Modified Afterward by Other Tools

On some systems, system-wide login configuration or version managers can **reset or prepend paths** after user files have run. Seeing an unexpected `PATH` does not automatically mean your file went unread.

When debugging, observe **`PATH` values after each layer** per login/interactive mode, then locate the owner of the setting; do not add the same directory to every dotfile to "win" the last write.

### 16.5. Avoid Storing Secrets in Dotfiles

Example to avoid:

```zsh
# DO NOT DO THIS:
# export API_TOKEN='secret-value'
```

Files in the home directory can end up in backups, dotfile repositories, screenshots, or sync tools. Exported variables also travel to child processes. Use appropriate secret management with least privilege, supplying credentials only when an application truly needs them.

## 17. Testing Startup Files in an Isolated Area Instead of Editing Real Profiles

A safe way to learn is creating an **isolated configuration directory for experimentation**, writing sample files into it, spawning a child shell, and cleaning up temporary resources.

### 17.1. Testing an Isolated User-Level `.zshrc`

POSIX shell/Bash example on a machine with `zsh` and a suitable `mktemp -d` utility:

```sh
#!/bin/sh

umask 077
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/zsh-lab.XXXXXXXX") || exit 3

cleanup() {
    rm -f "$tmp_dir/.zshrc"
    rmdir "$tmp_dir"
}
trap 'cleanup' 0

printf "print -r -- 'LAB: zshrc loaded'\n" > "$tmp_dir/.zshrc" || exit 3

ZDOTDIR="$tmp_dir" zsh -i -c 'print -r -- "LAB: command executed"'
status=$?
printf 'Child status=%s\n' "$status"
exit "$status"
```

Save this snippet as a **separate test script** before running; do not paste `exit` statements into your main interactive terminal. The script removes only the `.zshrc` file it created and deletes the directory with `rmdir`, **never recursively deleting any user directories**.

Because the example forces `-i` in a script-launched process, if the environment lacks a TTY, Zsh may print job-control messages. That does not itself prove `.zshrc` is broken.

**Limitation:** `ZDOTDIR` isolates most **user** dotfiles Zsh looks up via that variable, yet does not fully isolate system-wide configuration, inherited environment variables, or external plugins. `mktemp` syntax also varies across systems; use this pattern only when supported by the utility.

### 17.2. Testing a `config.fish` in an Isolated XDG Config

POSIX shell example creating a temp directory and running child Fish:

```sh
#!/bin/sh

umask 077
tmp_dir=$(mktemp -d "${TMPDIR:-/tmp}/fish-lab.XXXXXXXX") || exit 3

cleanup() {
    rm -f "$tmp_dir/fish/config.fish"
    rmdir "$tmp_dir/fish" 2>/dev/null || :
    rmdir "$tmp_dir" 2>/dev/null || :
}
trap 'cleanup' 0

mkdir "$tmp_dir/fish" || exit 3
printf "if status is-interactive\n    echo 'LAB: interactive Fish'\nend\n" \
    > "$tmp_dir/fish/config.fish" || exit 3

XDG_CONFIG_HOME="$tmp_dir" fish -c \
    'printf "%s\n" "LAB: noninteractive Fish command"'
status=$?
printf 'Child status=%s\n' "$status"
exit "$status"
```

In ordinary non-interactive Fish, the **`status is-interactive`** branch of the sample config does not run, so stdout contains only the data printed by the `-c` command unless external config interferes.

This XDG area is isolated for the exercise; however, Fish can still receive environment variables from the parent shell and run installed system/vendor configurations. Hence, this is a **user-config-scoped test**, not a security sandbox or completely isolated environment.

### 17.3. Do Not Run Test Commands with Out-of-Scope Effects

Never run the two patterns above with `sudo`, never set `TMPDIR` to someone else's directory, and never edit the scripts to delete arbitrary files. If a child program is missing, the script should report an error and clean up the resources it created; do not auto-download/install Zsh/Fish inside startup to "fix" missing dependencies.

### 17.4. Testing for Clean Stdout

A quick check to see whether a startup file accidentally prints unexpected data is running a `-c` command with a fixed expected output:

```sh
zsh -c 'print -r -- "PAYLOAD"'
fish -c 'printf "%s\n" "PAYLOAD"'
```

Expected **stdout** for each call is `PAYLOAD` and a newline. If a greeting/plugin log precedes it, locate the startup file or snippet printing that output. Remember stderr may still hold valid warnings; when an application uses a machine-readable protocol, design separate contracts for stdout, stderr, and exit status.

Do not treat clean output as sole proof that all plugins are safe: startup code can modify environment variables or the system without printing anything.

## 18. Two Maintainable Sample Configurations: Zsh and Fish

This section consolidates the principles into **two independent example sets**. The purpose is illustrating proper placement, not asking learners to immediately replace existing configurations.

### 18.1. Zsh Set: Minimal Early File, Login Environment, and Interactive UI

**`.zshenv` file:** in a setup needing no very-early variables, leave it empty or comment-only:

```zsh
# ~/.zshenv
# Keep minimal. No echo, no prompts, no stdin reads.
```

**`.zprofile` file:**

```zsh
# ~/.zprofile -- settings specific to login shells.
if [[ -d "$HOME/.local/bin" ]]; then
    path=("$HOME/.local/bin" $path)
    typeset -U path
fi
```

**`.zshrc` file:**

```zsh
# ~/.zshrc -- Zsh interactive UI.
HISTSIZE=5000
SAVEHIST=5000
setopt HIST_IGNORE_DUPS

alias ll='ls -l'
PROMPT='%n:%~%# '

autoload -Uz compinit
compinit
```

**Overall meaning:** `.zshenv` does not break non-interactive calls; `.zprofile` sets `PATH` for login sessions; `.zshrc` holds only interactive customizations.

Yet **this is not `PATH` configuration for every process on the machine**: a `zsh -c` from another environment may not read `.zprofile`. If an app or CI needs an executable, set the path in **the task's launch environment**.

### 18.2. Fish Set: `conf.d` for Environment Variables, `config.fish` for UI

**`~/.config/fish/conf.d/10-editor.fish` file:**

```fish
set -gx EDITOR vim
```

**`~/.config/fish/conf.d/20-path.fish` file:**

```fish
if test -d "$HOME/.local/bin"
    fish_add_path "$HOME/.local/bin"
end
```

**`~/.config/fish/config.fish` file:**

```fish
if status is-interactive
    set -g fish_greeting ''
    alias ll 'ls -l'
end
```

**Optional function file `~/.config/fish/functions/croot.fish`:**

```fish
function croot --description 'Go to workspace'
    if test -d "$HOME/workspace"
        cd "$HOME/workspace"
    else
        printf 'Workspace directory is missing\n' >&2
        return 2
    end
end
```

The Fish snippet uses `return 2` to signal an error to the function's caller. That is a shell status code, **not** PowerShell's `return value` syntax.

**Key traits:** Fish can autoload functions from `functions/`, so there is no need to `source croot.fish` in `config.fish`. `PATH` configuration via `fish_add_path` can affect the persisted `fish_user_paths` variable; check state before adding the same directory from another plugin.

### 18.3. Do Not Use Both Sets to Configure the Same Target for All Tasks

When Zsh launches a child Fish shell, Fish can inherit the `PATH` exported by Zsh. Then Fish startup can add or reorder `PATH` again. This is not necessarily a bug, yet if multiple places have permission to mutate the list, **program resolution order becomes hard to predict**.

Good approach:

1. Designate one **primary managing source** for each setting.
2. Avoid sourcing Bash/Zsh files from Fish or vice versa.
3. Document which settings are **interactive UI** and which are **environment for non-interactive commands**.
4. Test with `-c` and a new shell before applying to your active terminal.
5. Verify `PATH` still contains essential tools like `sh`, `git`, or target-system operational utilities.

## 19. Practice Questions with Answers

### Exercise A — Which File Does a Non-Interactive Zsh Shell Read?

Suppose Zsh uses default configuration, with no options disabling startup files. You run `zsh -c 'print hello'`. Is `.zshrc` automatically read, and what about `.zshenv`?

**Answer:** `.zshrc` is usually **not** read because the shell is non-interactive. `.zshenv` sits on Zsh's broadest startup path, so it may be read. Therefore, do not print banners or invoke UI inside `.zshenv`.

### Exercise B — Does Interactive Login Zsh Have the Same Order as Non-Interactive Login?

**Question:** In what order are `.zprofile` and `.zshrc` read when the shell is interactive-login?

**Answer:** The usual order is `.zshenv`, then `.zprofile`, next `.zshrc`, and then `.zlogin` (interleaved with corresponding system files). Non-interactive login does not automatically read `.zshrc`. Thus, there is no need to try sourcing `.zshrc` twice.

### Exercise C — Why Was `~/.zshrc` Not Read?

A user wrote `~/.zshrc`, yet Zsh continues loading a `.zshrc` in a different dotfiles directory.

**Answer:** Check **`ZDOTDIR`**. Zsh can take the user startup path from `ZDOTDIR` instead of always using `$HOME`. Do not move/delete files until confirming where that variable was set.

### Exercise D — Can Fish `config.fish` Corrupt `fish -c` Output?

```fish
# Example to avoid without a guard:
echo 'Welcome'
```

**Answer:** Yes. If this setting runs in a non-interactive Fish command, stdout can emit `Welcome` before the payload expected by the caller. Place UI code behind `if status is-interactive ... end` or remove unnecessary output.

### Exercise E — Translating an Alias from Zsh to Fish

Zsh:

```zsh
alias ll='ls -l'
```

Write the equivalent idea in Fish.

**Sample answer:**

```fish
alias ll 'ls -l'
```

Do not blindly copy `alias ll='ls -l'` in Zsh syntax expecting Fish to handle every case identically. For wrappers with complex parameters, a Fish function may be needed instead of an alias.

### Exercise F — Translating Environment Variables

A Zsh script uses `export EDITOR=vim`. Write how to set an exported variable in Fish.

**Answer:**

```fish
set -gx EDITOR vim
```

In Fish, `-g` is global scope and `-x` denotes export. If only a function-local variable is needed, do not habitually use global exported variables.

### Exercise G — Distinguishing `fish_user_paths` from `PATH`

A user deleted `fish_add_path "$HOME/.local/bin"` from `config.fish`, yet when opening a new Fish session, `PATH` still contains that directory.

**Answer:** Check `set -S fish_user_paths` and other `conf.d`/plugin files. The path may have been saved in a universal variable or loaded elsewhere. Deleting a startup line **does not automatically erase persisted values** it set earlier.

### Exercise H — When Are Fish Completions Loaded?

A `~/.config/fish/completions/mytool.fish` file contains `complete -c mytool ...` commands. Must it be `source`d from `config.fish`?

**Answer:** Usually not. Fish supports **completion autoloading** by command name/search path, loading it when completion for `mytool` is needed. However, it must have the right filename and reside in a directory Fish actually searches.

### Exercise I — Do Fish Universal Variables Disappear When Closing the Terminal?

Someone runs:

```fish
set -U MY_PREF 'dark'
```

and then closes and reopens Fish. Can you expect the variable to persist?

**Answer:** Yes. Universal variables are a feature **persisted and shared across Fish sessions** per Fish's mechanism. Therefore, do not use `set -U` for state variables needed only within a single script run, and do not re-assign universal variables in startup unintentionally.

### Exercise J — Why Can a CI Script Not Find `mytool`?

A user runs `mytool` successfully at the Zsh prompt; CI reports `command not found`. The `mytool` directory is in `PATH` thanks to `.zshrc`.

**Answer:** CI normally does not run interactive Zsh or inherit the environment of an open terminal. Set `PATH` properly in the **CI job's environment** or invoke the executable via a verified path; do not source all of `.zshrc` (with prompts, plugins, and UI config) in a CI script just to obtain one path.

### Exercise K — Why Does `fish -c` Still See a Variable from Zsh?

In Zsh:

```zsh
export DEMO_ENV='hello'
fish -c 'printf "%s\n" "$DEMO_ENV"'
```

**Answer:** Child Fish can inherit variables **exported** by Zsh through the process environment. It does not need the same line configured in `config.fish`. If Fish startup alters the value or an application blocks export per another policy, results can differ.

### Exercise L — Is `conf.d` Order the Same as Sourcing Everything from `config.fish`?

Someone writes Fish snippets under `conf.d`, then adds a loop to `source` all snippets inside `config.fish`.

**Answer:** Do not do that. Fish automatically loads `conf.d` snippets. Manually re-sourcing can cause code to run **twice**, adding duplicate `PATH` entries, duplicate aliases/handlers, or slow plugin reloads. Establish a single loading point.

### Exercise M — Does a PowerShell Profile Change `.zshrc`?

A user edits `$PROFILE.CurrentUserCurrentHost` in PowerShell and opens a new Zsh terminal, expecting Zsh to read the change.

**Answer:** There is no such default mechanism. PowerShell profiles belong to PowerShell startup, while Zsh looks for Zsh dotfiles; they can only indirectly share environment if one process actually launches the other and exports the relevant variables.

### Exercise N — Is `.zlogout` Cleanup for Every Script?

A non-interactive Zsh script creates temporary files. The user puts a file-deletion command in `.zlogout` to clean up when the script ends.

**Answer:** Unreliable. `.zlogout` ties to the **login Zsh** lifecycle per its rules, and is not guaranteed to run on every script exit. A script owning resources must handle **cleanup within the script itself**, with explicit handlers and exit codes.

### Exercise O — Why Does `fish -n` Pass Yet the Shell Still Errors?

The command:

```sh
fish -n "$HOME/.config/fish/config.fish"
```

reports no syntax errors. Yet opening a new Fish session still fails saying `mytool` is missing.

**Answer:** `-n` checks **syntax**, not whether external programs are installed, `PATH` is right, or file/plugin permissions are valid at execution time. Check resolution with `type -a mytool`, `conf.d` files, and the current session environment.

### Exercise P — Should Zsh Completion Permission Checks Be Disabled for Faster Startup?

A plugin suggests skipping checks for unsafe directories and sourcing a world-writable directory to cut startup time.

**Answer:** Do not accept that workaround blindly. Completion/function files can **execute code**; directories writable by others carry tampering risk. First inspect ownership/permissions, fix the cause of the warning, and optimize duplicate loading or slow plugins. Do not trade away trust boundaries for an unmeasured few-millisecond gain.

### Exercise Q — Does Using `status is-interactive` in Fish Cover All Login Differences?

A block in `config.fish` runs only when `status is-interactive`, yet the user wants it to run in **every login shell**, including non-interactive ones.

**Answer:** No. Interactive and login are two distinct concepts. In Fish, `status is-login` can select login logic; understand that login-yet-non-interactive cases exist. Keep UI code inside the interactive branch, while login environment must avoid depending on prompts or stdin.

### Exercise R — How to Test the Right File Without Editing Real Files?

You want to prove a `.zshrc` is read by interactive Zsh without adding `echo` to your daily-use file.

**Answer:** Create a **test `ZDOTDIR` directory**, place a small `.zshrc` with identifiable output inside it, and launch child Zsh with `ZDOTDIR` pointing there, as shown in Section 17.1. Ensure temp files created by the exercise are cleaned up within scope. This is a test **that leaves user dotfiles untouched**, though system-wide configuration can still affect the child shell.

## 20. Checklist for Safe Zsh/Fish Startup Configuration

- **Real shell:** Have you verified the current program is Zsh/Fish/Bash/PowerShell, rather than relying only on `$SHELL`?
- **Mode:** Have you distinguished interactive from login and tested `-c` too when automating?
- **Zsh files:** Is `.zshenv` minimal, `.zprofile` for login, `.zshrc` for UI, and `.zlogin`/`.zlogout` used only when truly needed?
- **Zsh location:** Did you check `ZDOTDIR` before editing `~/.zshrc`?
- **Fish files:** Did you check `XDG_CONFIG_HOME`, `config.fish`, `conf.d`, `functions`, and `completions`?
- **Fish guards:** Is code printing prompts, aliases, greetings, reading keys, or calling TTY-requiring programs placed behind `status is-interactive`?
- **Variables:** Have you distinguished local/global/universal/exported variables in Fish and export rules in Zsh?
- **`PATH`:** Have you avoided untrusted directories, duplicate elements, and setting `PATH` in too many places?
- **Automated commands:** Have you placed needed environment at the exact CI/SSH/service launch point instead of relying on interactive dotfiles?
- **Functions/completions:** Are you avoiding re-sourcing autoloaded Fish files or shadowing critical commands with colliding names?
- **Syntax:** Have you checked `zsh -n`/`fish -n` on the right file and understood that parse PASS does not mean runtime PASS?
- **Resources:** Does startup avoid deleting files, spawning duplicate daemons, auto-installing software, or prompting for passwords non-interactively?
- **Security:** Have you verified plugin/function paths, directory write permissions, and avoided `eval`/sourcing untrusted code?
- **Secrets:** Have you avoided hardcoding/exporting unnecessary tokens in dotfiles that may be synced or shared?
- **Testing:** Do you have backups and tests in an isolated shell/config directory before changing the default login shell?
- **Observation:** Were output, stderr, `PATH`, resolved commands, and exit status verified in the **target deployment environment**?

**Conclusion:** Zsh organizes startup across multiple files with distinct roles and relative order — notably **broad `.zshenv`**, **`.zprofile`/`.zlogin` for login**, and **`.zshrc` for interactive**. Fish centers around **`config.fish` and `conf.d` snippets**, using `status is-interactive`/`status is-login` to separate behavior while supporting **autoloaded functions/completions** and **universal variables**. Proper configuration is not only picking the right filename: it also requires avoiding startup side effects, managing trusted `PATH`, keeping stdout clean for non-interactive commands, and passing environments where processes are spawned. By verifying the shell, session type, loaded files, and variable lifecycles before making changes, your command-line environment stays consistent and automation becomes easier to test.
