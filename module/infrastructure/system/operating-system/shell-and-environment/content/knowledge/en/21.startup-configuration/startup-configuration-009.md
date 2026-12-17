# Keeping Configuration Safe to Reload Without Duplicating Values

> **Chapter:** Startup Configuration
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, testable automation.

You just added your personal tools directory to `PATH` in `.bashrc`, then ran `source ~/.bashrc` to apply the change. After several reloads, `PATH` looks like this:

```text
/home/demo/.local/bin:/home/demo/.local/bin:/home/demo/.local/bin:/usr/bin:/bin
```

The exact same directory was added multiple times even though the goal was merely **letting the shell find commands**. Similar situations happen with `PSModulePath` in PowerShell, plugin lists, prompt hooks, event handlers, or commands that automatically spawn background processes. Repeated side effects make configuration hard to read, degrade performance, make command lookup unpredictable, and complicate debugging.

The solution is designing configuration with **safe reloadability** (*idempotence*): when the same setup block is applied multiple times to an already-correct state, it stops creating duplicates or unintended changes. This lesson focuses on shell startup files—especially `PATH`, `source`/`.` in POSIX `sh` and Bash, and PowerShell profiles—while distinguishing setting values, registering hooks, conditional loading, and managing environments for CI/CD.

The goal is not wiping out every duplicate in the system with a blunt command. Instead, we build **conditional update operations** that respect existing configuration, check proper scope, and verify results after loading **two or more times**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain idempotence in startup configuration and distinguish it from "run only once."
2. Identify statements that commonly duplicate values upon reload: `PATH=...:$PATH`, list appending, hook registration.
3. Use `.` in POSIX shells and `source` in Bash in the right contexts.
4. Write a POSIX `sh` function that adds a directory to `PATH` **only if not already present as a complete element**.
5. Handle colons, empty entries, spaces, and wildcard characters in paths.
6. Distinguish **append-if-absent**, **prepend-if-absent**, and **enforcing precedence order** in `PATH`.
7. Explain why you should not automatically delete all existing duplicates without knowing where configuration came from.
8. Set default variables without overwriting user choices.
9. Recognize `.profile`, `.bash_profile`, `.bashrc`, `BASH_ENV`, and differing login/interactive modes.
10. Prevent reloads from re-running installers, changing directories, writing logs, or spawning background processes.
11. Distinguish redefined functions/aliases from hook lists that accumulate elements.
12. Write a PowerShell function to add paths to `$env:PATH` using the OS separator.
13. Manage `PSModulePath`, module imports, and PowerShell profiles intentionally.
14. Design tests loading configuration twice in an isolated environment without editing real profiles.
15. Detect the difference between duplicate **path strings** and duplicate **filesystem objects**.
16. Operate configuration securely, silently, and testably across terminals, SSH, cron, and CI.

## 2. What Does Idempotence Mean?

Suppose `S` is shell state (environment variables, functions, aliases, hook lists, etc.) and `F` is a configuration-loading operation.

Ideally:

\[
F(F(S)) = F(S)
\]

This means once `F` brings the configuration to the desired state, applying `F` again **causes no further changes to the portion of state `F` manages**.

Example:

```sh
# Not idempotent if directory is already present:
PATH="$HOME/.local/bin:$PATH"
export PATH
```

On every reload, the prefix gets added once more.

Conversely, "if `/home/demo/.local/bin` is not yet an element, add it exactly once" can be idempotent under a **clearly defined comparison**.

### An Important Exception

Idempotence **does not** mean "a script always yields the exact same result even if inputs change." If a directory did not exist earlier yet is created later, a reload can **validly add that directory**. We want to avoid redundant mutations when state is already right, not freeze the environment forever.

## 3. Three Types of Configuration and Their Duplication Risk

| Operation type | Example | What happens on repeated loads |
| --- | --- | --- |
| **Assigning a fixed value** | `export LANG=C.UTF-8` | Usually assigns the same value again; no duplication, though it may overwrite user choices. |
| **Defining/overriding by name** | `alias ll='ls -l'`; fixed-name function | Usually replaces the same-named definition; does not multiply aliases, yet can clobber customizations. |
| **Appending to a set/list** | `PATH="$dir:$PATH"`; adding hooks/callbacks | Easily creates duplicate entries when sourced multiple times. |
| **Executing side effects** | Starting processes, sending requests, writing files | Can repeat real effects on every load. |
| **Loading modules/plugins** | `source plugin.sh`, `Import-Module ...` | Depending on loading mechanism and plugin, may register duplicates or run top-level code. |

Hence, idempotence cannot be verified merely by checking `PATH`. A file may keep `PATH` stable while still registering **two event handlers** or starting **two background processes**.

## 4. Why Does a Startup File Get Loaded Multiple Times?

Common reasons:

- User edits the file and types `source ~/.bashrc`.
- `.bash_profile` or `.profile` already invoked `.bashrc`; user sources it manually again.
- A shell or tool spawns subshells, each inheriting the parent's environment.
- Login shells and interactive shells traverse different startup paths.
- A dotfile-management framework loads modular config files.
- A plugin manager executes initialization code after every refresh.
- A PowerShell profile is dot-sourced by the user to apply edits without opening a new terminal.
- A CI/IDE tool both inherits an environment and reloads shell startup files.

**Loading twice in the same process** and **inheriting environment variables into child processes** are two distinct phenomena. Both can expose unsafe "always prepend to list" designs.

## 5. `source` and `.` Do Not Open a New Shell

In POSIX shells:

```sh
. './config.sh'
```

In Bash, an equivalent-purpose syntax also exists:

```bash
source './config.sh'
```

The command reads and **executes code inside the current shell** via dot-sourcing/sourcing, so variable assignments, `PATH` edits, function declarations, or traps affect the active session.

Compare:

```sh
# Load config in current shell:
. './config.sh'

# Run file in a child shell:
sh './config.sh'
```

The second form can emit output or external effects, yet shell-local changes normally do not flow back into the calling shell.

### Safety Note

Sourcing a file is **executing code**, not parsing a passive data file. Source only trusted files, and avoid `. "$path"` when `$path` comes from an untrusted source. A "config" file can still run `rm`, `curl`, change permissions, or mutate shell state.

## 6. Typical Problem with `PATH`

Initial configuration example:

```sh
PATH="/usr/local/bin:/usr/bin:/bin"
```

A configuration line:

```sh
PATH="$HOME/.local/bin:$PATH"
```

After the first load:

```text
/home/demo/.local/bin:/usr/local/bin:/usr/bin:/bin
```

After the second load:

```text
/home/demo/.local/bin:/home/demo/.local/bin:/usr/local/bin:/usr/bin:/bin
```

With a few duplicate directories, command lookup still works. However:

- The environment string becomes longer than necessary.
- Lookup order becomes harder to read when multiple tools edit `PATH`.
- It can add redundant search overhead.
- Code inferring from entry counts can produce wrong results.
- Users struggle to tell which source added what.
- If config has extra logic alongside `PATH`, repeated behavior can go far beyond `PATH` duplication.

**Not every `PATH` duplicate breaks functionality immediately**, yet duplicates signal unconditional updates.

## 7. `PATH` Structure on Unix-Like Systems

`PATH` is a string of directories separated by colons `:`:

```text
/usr/local/bin:/usr/bin:/bin
```

A directory is considered present only if it matches a **complete element** between two delimiters, not merely appearing as a substring.

Example:

```text
/home/demo/bin
/home/demo/bin-extra
```

These two paths are **different**. If you merely use:

```sh
case "$PATH" in
    *"$candidate"*) ...
esac
```

then candidate `/home/demo/bin` can be mistaken as present because it is a substring of `/home/demo/bin-extra`.

The right pattern checks using **element boundaries**:

```text
:<PATH>:
```

and searches for `:<candidate>:`.

## 8. POSIX `sh` Function: Prepend a Directory Only When Absent

This is the core pattern of the lesson:

```mermaid
flowchart TD
    A["Load configuration"] --> B{"Valid entry?"}
    B -->|No| E["Report error; do not add"]
    B -->|Yes| C{"Directory exists?"}
    C -->|No| F["Skip; can check again on later reload"]
    C -->|Yes| D{"PATH already has complete element?"}
    D -->|Yes| G["Keep PATH unchanged"]
    D -->|No| H["Add exactly one element"]
```

```sh
# Use in POSIX sh or Bash sourced from a trusted file.
path_prepend_once() {
    candidate=$1

    # Reject empty entries and entries unrepresentable in Unix PATH.
    [ -n "$candidate" ] || return 2

    case $candidate in
        *:*)
            printf 'Invalid PATH component: contains colon\n' >&2
            return 2
            ;;
    esac

    # Do not add nonexistent directories.
    [ -d "$candidate" ] || return 0

    case ":${PATH-}:" in
        *:"$candidate":*)
            # Already present as a full element; do not duplicate.
            ;;
        *)
            PATH=$candidate${PATH:+:$PATH}
            export PATH
            ;;
    esac

    return 0
}
```

Usage in a config file:

```sh
if [ -n "${HOME:-}" ]; then
    path_prepend_once "$HOME/.local/bin"
fi
```

**Property:** If the entry already exists as an **exact string** in `PATH`, the function adds nothing more. If the directory does not exist yet, it skips; once the directory is created later, reloading can add it once.

### Why Write `*:"$candidate":*`?

- The outer `*` characters outside quotes are `case` wildcard patterns.
- `":"` marks `PATH` element boundaries.
- `"$candidate"` is quoted so characters like `[` or `*` inside the directory name are treated as **literal data**, not pattern wildcards.
- `"${PATH-}"` avoids errors when the variable is unset in shells with `set -u`.

This is **component** checking, not substring grep.

## 9. Checking That the Path Is a Directory

In the function above:

```sh
[ -d "$candidate" ] || return 0
```

skips entries that do not exist at load time.

Benefits:

- Avoids adding deleted paths.
- Reduces environment clutter when tools are installed only on certain machines.
- Allows reloading after the user creates the directory.
- Keeps startup quiet for optional configurations.

Yet this choice carries a **tradeoff**: a tool might be installed after startup and stay absent from `PATH` until the file is reloaded or a new shell opens. If a system intentionally needs a directory that may be created later, state that policy explicitly rather than assuming existence checks are always right.

### Directory Existence Does Not Mean Safe

`[ -d ]` does not verify ownership, writability by others, symlinks, filesystem trust, or whether the directory actually holds the expected commands. On privileged setups or shared machines, those checks must be evaluated separately.

## 10. Append-if-Absent in POSIX Shell

If you want the directory at the **end** of `PATH` rather than the front:

```sh
path_append_once() {
    candidate=$1
    [ -n "$candidate" ] || return 2

    case $candidate in
        *:*)
            printf 'Invalid PATH component: colon\n' >&2
            return 2
            ;;
    esac

    [ -d "$candidate" ] || return 0

    case ":${PATH-}:" in
        *:"$candidate":*)
            ;;
        *)
            PATH=${PATH:+$PATH:}$candidate
            export PATH
            ;;
    esac

    return 0
}
```

The difference lies in:

```sh
PATH=${PATH:+$PATH:}$candidate
```

versus:

```sh
PATH=$candidate${PATH:+:$PATH}
```

Using `${PATH:+...}` avoids creating a stray delimiter when `PATH` is empty, which can carry unsafe meaning in some environments.

### Command Precedence Order

`PATH` is searched left to right per shell/OS rules. **Prepending** can let your tool take priority over system-installed versions; **appending** usually preserves existing directories' priority.

Changing command lookup order affects **correctness and security**, not just aesthetics.

## 11. Prepend-if-Absent Does Not Mean Always First

Suppose `PATH` already has the candidate at the end:

```text
/usr/bin:/bin:/home/demo/.local/bin
```

Running:

```sh
path_prepend_once "$HOME/.local/bin"
```

leaves `PATH` unchanged, because the function's goal is **no duplication**. It **does not move** an existing entry to the front.

Two distinct requirements:

- "This directory must appear **exactly once**."
- "This directory must sit **first in the list**, with no duplicates."

If the second requirement is needed, you must implement an algorithm that **removes old entries on exact boundaries and adds it back once**, with safe tests for empty entries, symlinks, delimiters, ordering, and user directories. Do not alter global command lookup order just to enforce a new invariant without approval.

## 12. Do Not Use Substring `grep` to Check `PATH`

Error-prone pattern:

```sh
printf '%s\n' "$PATH" | grep -q "$candidate"
```

Problems:

1. Substring `/home/demo/bin` matches `/home/demo/bin-extra`.
2. `.` or `[` in the candidate acts as a regular expression.
3. Unnecessary pipeline for a shell built-in check.
4. `$candidate` starting with `-` can cause option-parsing bugs without proper syntax.
5. Newlines in paths make text parsing unpredictable.

Use element boundaries with `case` or a formal list parser. Using `grep` requires handling **fixed strings, boundaries, options, and encoding**—far more complex than necessary for startup config.

## 13. Special Characters in Paths

Example directory with spaces:

```sh
candidate="$HOME/Tools And Scripts"
```

`path_prepend_once "$candidate"` still receives **one argument** because the variable is quoted.

Example directory with wildcard-meaning characters:

```sh
candidate="$HOME/tools[old]"
```

If the `case` pattern used an unquoted variable, `[` and `]` would become **pattern syntax**. Thus, `*:"$candidate":*` keeps the candidate literal.

### Important Limitation of `PATH`

On Unix-like systems, a directory name can technically contain `:`; however, the `PATH` string uses `:` as its delimiter, so that directory cannot be represented as an independent component normally. The function above **rejects** it rather than silently splitting one path into two entries.

Similarly, Windows uses a semicolon as the `PATH` separator; a path containing that separator cannot be represented normally.

## 14. Empty Entries and Current Directory

On many Unix-like systems, an empty element in `PATH` can mean the **current working directory**. Patterns requiring caution:

```text
:/usr/bin:/bin
/usr/bin::/bin
/usr/bin:/bin:
```

For security reasons, avoid accidentally creating empty entries when constructing `PATH`, especially in privileged shells.

Dangerous pattern:

```sh
PATH="$PATH:$candidate"
```

if `$candidate` is empty, you just created a trailing `:`. The append-if-absent pattern requires a non-empty candidate and uses `${PATH:+...}` to avoid stray delimiters when `PATH` is empty.

**Never add `.` or empty entries to `PATH` just to run scripts in a project.** Invoke files with an explicit path `./script.sh` or use commands installed/managed in trusted directories.

## 15. The Function Prevents Creating New Duplicates; It Does Not Strip Old Duplicates

Suppose `PATH` **already** contains:

```text
/home/demo/.local/bin:/home/demo/.local/bin:/usr/bin
```

When loading a new file using `path_prepend_once`, the function sees the candidate is present and **does not add a third copy**. However, it **does not remove the two existing copies**.

This is intentional by design:

- Startup config should avoid mutating data outside the scope it owns.
- Deduplicating all of `PATH` can alter order, empty entries, or values with special meaning to the user.
- Two different path strings cannot be assumed to be the same filesystem object solely from slashes/trailing slashes.
- Another installation manager may have added entries before your file ran.

If you need to **migrate** an old duplicated configuration, perform a dedicated inspection/cleanup task with backups and tests; do not silently rewrite all of `PATH` every time a terminal opens.

## 16. String Duplicates vs Physical Directory Duplicates

These two entries can point to the same location:

```text
/home/demo/tools
/home/demo/tools/
```

or:

```text
/home/demo/tools
/home/demo/current-tools
```

when the latter is a symlink to the former.

Exact string matching **does not** detect every filesystem equivalence. Conversely, blindly canonicalizing with `realpath` also has drawbacks:

- Symlinks may be the mechanism selecting the **current version** of a tool.
- Symlink targets can change during deployments.
- Filesystems may be case-sensitive or case-insensitive.
- A directory might not exist yet when config loads.
- `realpath` and its flags are not uniform across all systems.
- Canonicalization can cause I/O side effects or alter precedence semantics.

Therefore, the pattern in this lesson guarantees **not adding duplicate identical strings**, without promising to eliminate every symlink-resolved equivalent directory. Document that guarantee clearly in code comments.

## 17. Does `export PATH` Duplicate Anything Itself?

No. In POSIX shells:

```sh
export PATH
```

marks the variable for inheritance by child processes. Repeating `export PATH` without changing its value **does not add an entry**.

The source of duplication is an assignment like:

```sh
PATH="$candidate:$PATH"
```

before `export`.

A variable does not need `export` if used only by functions in the current shell, whereas `PATH` must be exported as expected so child programs find tools in the new directory. **Assigning a value and exporting are two separate decisions.**

## 18. Default Values Without Overwriting User Intent

Besides `PATH`, startup files often set `EDITOR`, `PAGER`, `LANG`, `HISTSIZE`, or application variables.

If you write:

```sh
EDITOR=vi
export EDITOR
```

every reload resets it to `vi`, even if the user explicitly chose another editor in the session.

To set a value only when the variable is **unset**:

```sh
: "${EDITOR=vi}"
export EDITOR
```

To set a default when **unset or empty**:

```sh
: "${EDITOR:=vi}"
export EDITOR
```

Difference:

| Syntax | Unset variable | Set but empty variable | Non-empty variable |
| --- | --- | --- | --- |
| `${EDITOR=vi}` | Sets `vi`. | Keeps empty string. | Keeps existing value. |
| `${EDITOR:=vi}` | Sets `vi`. | Sets `vi`. | Keeps existing value. |
| `EDITOR=vi` | Sets `vi`. | Sets `vi`. | **Overwrites** existing value. |

**Choose the `:` based on contract:** an empty variable can be a valid setting, such as disabling a feature. Do not automatically treat every empty string as "unconfigured."

## 19. Do Function and Alias Definitions Duplicate Themselves?

In Bash/POSIX shells, redeclaring the same function normally **replaces the definition**:

```sh
lab_hello() {
    printf 'Hello\n'
}
```

An alias is likewise assigned by name:

```sh
alias labls='ls -l'
```

Reloading multiple times does not create a three-element `lab_hello` function list. Still, risks remain:

- You can accidentally overwrite a function/alias customized by the user after the first load.
- Overly generic names like `ls`, `cd`, or `test` can shadow standard behavior.
- A redefined function might rely on prior state.
- If a **callback-registration** statement sits alongside the declaration, callbacks can still accumulate.

To avoid breaking customizations, use dedicated namespaces or declare aliases only when no colliding command/alias exists per clear policy. Do not treat "redefinition does not increase count" as proof the entire config is reload-safe.

## 20. Operations Prone to Side Effects When Sourced

A startup file should minimize statements like these at top level:

```sh
# Examples of behavior requiring caution; avoid auto-running in profiles.
cd /some/project
some_network_request
start_background_service &
append_event_to_log
```

Even if `PATH` assignments are idempotent, every source can:

- Change the current directory, causing subsequent commands to run in the wrong place.
- Send requests or launch new processes.
- Append lines to logs/data.
- Add cron jobs, hooks, or event subscribers.
- Open an editor/password prompt and hang terminals/CI.
- Alter session `umask`, shell options, or traps.

**Principle:** An ideal startup file sets only necessary environment, fast, quietly, and without unintended effects. Installation/setup actions belong in dedicated setup commands that can be tested and approved.

## 21. `PROMPT_COMMAND` and Bash Prompt Hooks

Bash has `PROMPT_COMMAND`, allowing commands to run before displaying the primary prompt in certain interactive contexts.

A pattern prone to duplication:

```bash
PROMPT_COMMAND="${PROMPT_COMMAND:+$PROMPT_COMMAND; }lab_update_prompt"
```

Every reload appends the hook name again. After three reloads, the prompt may invoke `lab_update_prompt` three times, slowing the terminal or writing duplicate logs.

### There Is No Single Universal Append Pattern Across Versions

In Bash, `PROMPT_COMMAND` can be used as a string or, in eligible versions, an array. Prompt plugins often have their own hook mechanisms. Simple substring checks can break when commands include `;`, quoting, or similar function names.

Reliable strategies:

1. Use the prompt framework's official registration/deregistration API if available.
2. Check for the **exact entry** matching the data type the framework uses.
3. If you fully own `PROMPT_COMMAND`, set a stable hook rather than appending endlessly.
4. If you do not own it, do not overwrite user config just to avoid duplicates.
5. Test how many times the hook executes after loading once, twice, and three times.

Do not copy the string-concatenation example above into a real profile; it is an **anti-example**.

## 22. Completions, History Hooks, and Plugin Managers

Completion helpers, history synchronization, prompt themes, and runtime managers typically install shell code via `eval "$(tool init ...)"` or by sourcing a file.

These commands can:

- Declare functions (usually replacing by name).
- Insert an element into `PATH`.
- Append a callback to a list.
- Create plugin variables or state.
- Query the filesystem or run child commands.

**Never assume every tool's init command is idempotent.** Read the installed version's docs, confirm whether it can be sourced repeatedly, and avoid loading the same plugin via two paths (e.g., framework startup and personal config).

A plugin list containing duplicate entries can cause a framework to run initialization **twice** even when the file is sourced only once.

## 23. `trap`: Overwriting vs Appending Callbacks

In POSIX shells:

```sh
trap 'printf "exit hook\n"' 0
```

sets an action for the exit condition. Re-sourcing the same command usually **overwrites the trap with the same action**, rather than duplicating like `PATH`.

However, if you write logic that "reads the old trap and appends a new action" on every source, callbacks can duplicate. Parsing `trap` output to concatenate hooks also runs into quoting and cross-shell differences.

### Recommendations

- Never register an interactive-session trap just to configure `PATH`.
- A task script should **own its trap lifecycle**, rather than letting profiles mutate session-wide traps.
- If a framework truly needs multiple callbacks, use a hook registry with duplicate checking and proper cleanup.
- Do not interpret "sourcable" as meaning it can mutate user traps infinitely.

Idempotence here means controlling the **callback list/chain**, not just checking signal names.

## 24. Do Not Overuse "Loaded-Once" Sentinels

A common pattern:

```sh
if [ "${LAB_RC_LOADED-}" = 1 ]; then
    return 0
fi
LAB_RC_LOADED=1
```

If sourced in an eligible shell, subsequent loads skip the entire file. That reduces repeated effects, yet carries limitations:

- Users who edit the file and re-source it **will not pick up edits**.
- Newly created directories after the first load will not be added to `PATH`.
- Changing environments or workspaces may require refreshing settings.
- Sentinel variables can be inherited or collide if exported improperly.
- Top-level `return` in a file **executed directly** does not behave like a sourced file.
- A whole-file guard does not make **first-run** side effects safe.

### When Is a Sentinel Useful?

For code whose contract is strictly **initialize once in the same shell** without refreshing, a sentinel may fit. Yet for `PATH`, default variables, and directories that may be installed later, **operation-level idempotence** is usually more useful than a whole-file guard.

## 25. Two-Layer Design: State Configuration vs Run-Once Initialization

A maintainable structure:

```text
startup/
├── environment.sh      # Conditional value/path settings.
├── interactive.sh      # Interactive aliases, prompt, completions.
└── once-only.sh        # Initialization meant to run once, with its own guard.
```

This layout is illustrative only; you do not have to create these files for the exercise.

### Responsibilities of Each Layer

- `environment.sh`: Reloading keeps `PATH` and config variables stable.
- `interactive.sh`: Skips if not in an eligible interactive session; inserts no duplicate hooks.
- `once-only.sh`: Performs only actions permitted by contract to initialize once; controls state explicitly.
- Separate `setup.sh`: Performs installation, file creation, system config changes, data downloads, or permission edits with explicit confirmation.

**Separating side effects from startup** usually solves the root cause of "re-sourcing duplicates everything."

## 26. Bash: When Is `.bashrc` Read?

In Bash, shell modes have distinct startup paths:

| Common Bash case | Files involved |
| --- | --- |
| **Interactive login** | `/etc/profile`, then the first readable file among `~/.bash_profile`, `~/.bash_login`, `~/.profile` in precedence order. |
| **Interactive non-login** | Often reads `/etc/bash.bashrc` or equivalent system-wide mechanism per distribution, then `~/.bashrc`; system-wide details depend on platform. |
| **Non-interactive script shell** | Does not read `~/.bashrc` by default like interactive shells; Bash has `BASH_ENV` if configured. |
| **Bash run with `--noprofile` or `--norc`** | Skips corresponding startup paths per option. |

On many machines, `~/.bash_profile` explicitly sources `~/.bashrc` to share interactive config. Then a login shell loads `.bashrc` via `.bash_profile`, and the user manually running `source ~/.bashrc` later causes a **second load**.

**Do not blindly edit all startup files to match another machine's template**: check how the current system actually opens shells, then place logic in a single responsible owner.

## 27. Interactive Guard in `.bashrc`

Settings meaningful only in interactive terminals include:

- Prompts/themes, completions, key bindings.
- User convenience aliases.
- Colors or progress display.
- Tools requiring user confirmation.

In Bash, you can check:

```bash
case $- in
    *i*)
        # Interactive shell.
        ;;
    *)
        # Do not run interactive-session-only parts.
        ;;
esac
```

If `.bashrc` is definitely used **only via sourcing** and you want to skip the rest in non-interactive shells, some configs use:

```bash
case $- in
    *i*) ;;
    *) return 0 ;;
esac
```

**Note:** top-level `return` is valid only in matching function/sourced-script contexts; do not copy that guard into a file meant to be executed directly via `bash file.sh` expecting it to act like sourcing.

### `PATH` Is Not Necessarily Interactive-Only Config

If batch commands also need tools in `$HOME/.local/bin`, do not hide mandatory batch path configuration entirely behind an interactive guard. Separate the environment part and pass/configure it explicitly for automated scripts.

## 28. Login Shells, Non-Login Shells, and `PATH` Duplication via Inheritance

A terminal session may inherit a `PATH` already edited by:

- Login manager or desktop environment.
- Parent shell.
- IDE/terminal emulator.
- System profile.
- Runtime manager.
- Startup files of Bash or another shell.

Suppose the parent already added `$HOME/.local/bin`; an interactive child runs `.bashrc` with an unconditional prepend. Result: **duplicate entry** even though each process sourced the file only once.

Therefore, the invariant to check is **the current state of `PATH`**, not merely how many times one file was loaded in the current process.

### Do Not Rewrite Global `PATH` Just to "Clean Duplicates"

If parent and child have different `PATH` policies, stripping all duplicates or silently reordering can break commands the user expects. The safe approach is establishing ownership of each config block and preventing **unnecessary new additions**.

## 29. `BASH_ENV` and Risks to Automated Scripts

When Bash runs non-interactively, if `BASH_ENV` is set in an eligible environment, Bash can open the specified startup file per documented mechanism.

This can be useful for tightly managed systems, yet introduces risks:

- Every `bash -c` command can incur unexpected side effects.
- Config containing `echo` corrupts machine-readable output.
- `PATH`, shell options, and exported functions can alter script behavior.
- An untrusted file specified via environment can be executed.
- Reproducible debugging becomes harder as shells differ with/without `BASH_ENV`.

**Never use `BASH_ENV` to "force every script to load `.bashrc`."** For CI/production scripts, prefer passing needed environments explicitly or calling an application-controlled bootstrap.

## 30. PowerShell Profiles: Similar Purpose, Different Mechanism

PowerShell has profile scripts by **user/host**. The `$PROFILE` variable in supported hosts normally points to the current profile path and exposes properties for accessing other scopes:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
```

Users may edit a profile and **dot-source** it again:

```powershell
. $PROFILE
```

That executes PowerShell code in the current scope. If the profile always does:

```powershell
$env:PATH = "$HOME\Tools;$env:PATH"
```

then on Windows it can add duplicate directories into the `PATH` environment variable of the **current PowerShell process**.

### Key Differences to Remember

- PowerShell has **module session state**, `Import-Module`, aliases/functions, and its own event subscriptions.
- `$env:PATH` uses an **OS-dependent** separator, not always `;`.
- `pwsh` sessions on Linux/macOS normally use `:` for `PATH`.
- `$PROFILE` can point to different paths depending on host.
- `pwsh -NoProfile` helps test a session without auto-loading profiles.

**Do not copy shell syntax `PATH="$dir:$PATH"` into PowerShell**: environment variables and string concatenation syntax differ.

## 31. `PATH` Separators in PowerShell

In PowerShell you can use:

```powershell
[System.IO.Path]::PathSeparator
```

instead of hardcoding `;` or `:`.

On Windows, it is usually a semicolon:

```text
C:\Windows\System32;C:\Program Files\Tools
```

On Unix-like systems, it is usually a colon:

```text
/usr/local/bin:/usr/bin:/bin
```

### Path Comparison Contract

- Windows filesystems are normally case-insensitive in common setups, so case-insensitive comparison can avoid adding strings differing only in case.
- Unix-like systems normally use case-sensitive comparison; however, macOS has case-insensitive filesystems in many installations.
- Symlinks and trailing separators remain separate concerns.
- Automatically normalizing every path can change the semantics of a configured symlink.

The next pattern chooses **case-insensitive ordinal comparison on Windows** and **case-sensitive ordinal comparison on Unix-like systems**. This is a simple contract, **not guaranteeing every filesystem-equivalent path is detected as duplicate**.

## 32. PowerShell: Add to `PATH` Once, Cross-Platform

This function works across common Windows PowerShell 5.1 and PowerShell 7 models:

```powershell
function Add-LabPathOnce {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Directory
    )

    $separator = [string][System.IO.Path]::PathSeparator

    if ($Directory.Contains($separator)) {
        throw "Invalid PATH component: contains separator '$separator'"
    }

    # Use absolute directory location chosen by caller.
    if (-not [System.IO.Path]::IsPathRooted($Directory)) {
        throw "PATH component must be absolute: $Directory"
    }

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        return
    }

    $isWindows = (
        [System.Environment]::OSVersion.Platform -eq
        [System.PlatformID]::Win32NT
    )

    $comparer = if ($isWindows) {
        [System.StringComparer]::OrdinalIgnoreCase
    }
    else {
        [System.StringComparer]::Ordinal
    }

    $current = [string]$env:PATH

    if ($current.Length -gt 0) {
        $entries = $current -split [regex]::Escape($separator)

        foreach ($entry in $entries) {
            if ($comparer.Equals($entry, $Directory)) {
                return
            }
        }

        $env:PATH = "$Directory$separator$current"
    }
    else {
        $env:PATH = $Directory
    }
}
```

Usage:

```powershell
$toolsDir = Join-Path -Path $HOME -ChildPath 'Tools'
Add-LabPathOnce -Directory $toolsDir
Add-LabPathOnce -Directory $toolsDir
```

If `$toolsDir` is an existing directory initially absent from `PATH`, two consecutive calls **add exactly one string element**.

### What the Function Does Not Do Automatically

- Does not modify persistent User/Machine `PATH` in the Windows Registry.
- Does not guarantee symlinks and differently written paths are treated as duplicates.
- Does not reorder if the directory is already at the end.
- Does not verify directory ownership/trust.
- Does not do the same for every kind of list variable or module structure.

Changing only `$env:PATH` takes effect in the **current PowerShell process**, and child processes spawned later can inherit that value.

## 33. PowerShell: Avoid Wrong Splitting or Stray Separators

Unchecked pattern:

```powershell
$env:PATH = "$toolsDir;$env:PATH"
```

repeating on Windows creates duplicates. Carrying this line verbatim to PowerShell on Linux also uses the wrong separator.

Using `-contains` is unsuitable if `$env:PATH` is still **one string** rather than split:

```powershell
# Do not compare an unsplit PATH string as an array.
if ($env:PATH -contains $toolsDir) {
    # ...
}
```

Right approach:

1. Obtain the separator from `[IO.Path]::PathSeparator`.
2. Split into **complete entries**.
3. Compare using the contract's comparer.
4. Concatenate only when no matching entry exists.
5. Handle empty `PATH` to avoid stray `;` or `:`.

Do not use `.Contains($toolsDir)` on the `PATH` string, as it easily matches a **substring** such as `C:\Tools` inside `C:\ToolsOld`.

## 34. PowerShell `PSModulePath` Can Also Be Duplicated

`PSModulePath` tells PowerShell which directories to search for modules, observable via:

```powershell
$env:PSModulePath
```

Its multi-path delimiter depends on the host environment. Always prepending:

```powershell
$env:PSModulePath = "$myModules;$env:PSModulePath"
```

both duplicates entries and **is not portable** to Unix-like PowerShell.

### Handling Principles

- Write an **entry-level append/prepend-if-absent** helper similar to `Add-LabPathOnce`, targeted at the right variable.
- Choose module lookup order intentionally; a same-named module in another directory may be selected unexpectedly.
- Verify module version/path when reproducibility is needed.
- Do not arbitrarily modify machine/user `PSModulePath` just to run one script.
- If a module ships alongside an application, consider `Import-Module` via an **explicit path** from `$PSScriptRoot`.

Do not apply a raw `PATH` function to module path strings without verifying that list's validity and semantics.

## 35. `Import-Module` and Reinitialization Risk

A profile may contain:

```powershell
Import-Module -Name 'ExampleTools'
```

PowerShell tracks loaded modules in the session, so re-importing does not always duplicate every command. Yet modules can have top-level code, module versions, nested modules, hooks, and state affected by **import method and options**.

Specifically:

```powershell
Import-Module -Name 'ExampleTools' -Force
```

can cause the module to **reload**, re-running initialization code accordingly. If the module registers events, alters environment, or writes files without idempotence controls, duplicate effects can occur.

### Checking Before Importing

```powershell
if (-not (Get-Module -Name 'ExampleTools')) {
    Import-Module -Name 'ExampleTools' -ErrorAction Stop
}
```

This is only a **simple guard**. It does not ensure the loaded module has the required **version/path**. When a system requires a specific module, compare version/path and declare dependencies explicitly rather than checking only the name.

## 36. PowerShell Event Subscriptions Easily Register Duplicates

PowerShell supports mechanisms like `Register-EngineEvent`, `Register-ObjectEvent`, or module event handlers. Sourcing a profile multiple times can **register multiple subscribers** doing the exact same work.

Scenario example:

```powershell
# Anti-example: running multiple times can create multiple subscribers.
Register-EngineEvent `
    -SourceIdentifier 'Lab.CustomEvent' `
    -Action { Write-Verbose 'Event handled' }
```

Do not copy this anti-example into a real profile. One event can trigger the action multiple times, and unregistering subscribers requires knowing the exact session/module scope.

### Design Approach

- Pick a namespaced `SourceIdentifier`.
- Use `Get-EventSubscriber` to check for matching subscriptions before registering.
- If a handler must be replaced, remove only **the subscription owned by the application**, then register the new one safely.
- Never remove all subscribers sharing a generic name if multiple modules may use it.
- Consider moving registration into a module with a clear lifecycle instead of a profile.

**Extended principle:** Items that are **registered/appended** require idempotency by entry identity, not merely by sourced filename.

## 37. PowerShell Aliases and Functions Can Also Overwrite

In PowerShell:

```powershell
function Get-LabGreeting {
    'Hello'
}
```

If the profile is dot-sourced again, a same-named function is normally **redefined**, rather than creating two identically named commands in the same scope the way a list works.

However, if you intentionally modified the function in your session, re-sourcing the profile can overwrite that change.

For aliases:

```powershell
Set-Alias -Name 'labg' -Value 'Get-LabGreeting'
```

similarly, re-running does not necessarily create multiple aliases, yet can replace an existing alias by name and scope.

### Design Lessons

- Use distinct names; avoid shadowing common cmdlets.
- Do not automatically overwrite user aliases/functions outside your declared scope.
- Place reusable APIs in a module with explicit command exports when a project grows.
- Register completions/hooks only when the framework lacks a matching entry.

Do not equate "does not duplicate" with "does not alter the user experience."

## 38. Does Repeatedly Loading a Profile Increase Process Count?

It can, if the profile contains a background command or process launch at top level.

Anti-pattern example:

```bash
# Should not auto-launch a new process on every source.
some_background_helper &
```

Each source can start another process, even if `PATH` is idempotent and functions/aliases do not duplicate.

Similarly in PowerShell:

```powershell
# Anti-example: spawns another process every time the profile runs.
Start-Process -FilePath 'some-helper'
```

If an agent or service genuinely must stay running long-term, manage it with a service manager or session-lifecycle mechanism that verifies ownership, PID/process identity, and cleanup. A sentinel in a profile cannot replace a service manager, especially when users open multiple terminals/processes.

**Do not put real service initialization into an idempotence test** just to count how many terminals open.

## 39. Keep Startup Fast and Silent

Startup files often run many times a day. A snippet that creates no `PATH` duplicates yet always invokes a slow tool still hurts experience:

```sh
# Anti-example: heavy command on every load.
very_slow_network_lookup
```

Things to avoid at top level:

- Package updates or network checks without timeouts.
- Opening GUI programs, editors, or prompting for passwords.
- Printing long banners to stdout in shell startup paths used by scripts.
- Scanning the whole filesystem on every prompt.
- Writing logs on every startup without a rotation policy.
- Changing the user's working directory.
- Setting shell-wide `set -e`, `IFS`, `umask`, or traps without understanding consequences.

If an expensive task is necessary, consider **lazy initialization** or a TTL cache. Caches require an invalidation policy; "run once" can also leave stale state unrefreshed.

## 40. Do Not Use Startup Files to "Fix" Every CI Environment

A CI script may run with:

```sh
bash --noprofile --norc -c '...'
```

or another shell that does not read personal files. That is normally **desirable for reproducible environments**.

If a production job needs a tool path, do not depend on a user having opened a terminal to source `.bashrc`. Configure via:

- Runner/service environment.
- Build image or controlled setup step.
- Explicit `--config`/`--tool-dir` parameters.
- An application bootstrap script explicitly invoked by CI.
- Absolute paths when appropriate.

The goal is **reproducible configuration**: given the same inputs and tool versions, obtain the same results even if a user terminal was never opened.

## 41. `PATH` and Command-Chain Security

`PATH` order determines which program runs when you type a name without a path:

```sh
some-tool --version
```

If a directory writable by others sits **before** system directories, a spoofed program of the same name can take precedence. Risk increases with `sudo`, privileged automation, or multi-user machines.

### Minimal Checklist When Adding a `PATH` Entry

- The directory is **the exact path you intend**.
- Non-empty and contains no unrepresentable delimiter.
- Does not accidentally add `.` or an entry equivalent to the current directory.
- Ownership and write permissions are controlled.
- Symlinks and their targets come from trusted sources.
- **Prepend** vs **append** is chosen intentionally.
- Critical scripts can use absolute executable paths or verify command identity.

**Idempotence is not a security boundary.** An entry appearing only once is still dangerous if that directory is untrusted.

## 42. Be Careful with `LD_LIBRARY_PATH`, `MANPATH`, and Other List Variables

Many environment variables hold delimited lists, yet **that does not mean they share the exact semantics of `PATH`**.

For example:

- `LD_LIBRARY_PATH` affects dynamic library resolution on some Unix-like systems, carrying security risks and restrictions in privileged execution.
- `MANPATH` has its own semantics for empty entries or default search paths on many systems.
- `PYTHONPATH` controls Python module search paths, interacting with interpreters/virtual environments.
- Java's `CLASSPATH` has platform-dependent syntax/paths.
- PowerShell's `PSModulePath` affects module discovery.

Do not copy a `PATH` helper verbatim to other variables without reading the **delimiter, empty-value, ordering, and precedence rules** of that specific variable.

Many tools provide dedicated initialization commands. Prefer the stable API published by the tool and test its idempotence, rather than guessing string concatenation.

## 43. Safe Lab: Creating an Isolated Configuration File

No need to touch your real `.bashrc` to learn. On a Unix-like system with `mktemp`, inside a **working directory where creating files is allowed**, run:

```sh
lab_dir=$(mktemp -d "${TMPDIR:-/tmp}/startup-once.XXXXXXXX") || exit 1
mkdir -p "$lab_dir/bin" || exit 1

printf 'Lab directory: %s\n' "$lab_dir"
```

`mktemp -d` is common on GNU/BSD, though not a guaranteed POSIX utility/option everywhere. This lab creates its own directory and uses only scripts you write yourself, loading no external code.

### Create the Config File in the Lab Directory

```sh
cat > "$lab_dir/lab-rc.sh" <<'RC'
path_prepend_once() {
    candidate=$1
    [ -n "$candidate" ] || return 2

    case $candidate in
        *:*) return 2 ;;
    esac

    [ -d "$candidate" ] || return 0

    case ":${PATH-}:" in
        *:"$candidate":*)
            ;;
        *)
            PATH=$candidate${PATH:+:$PATH}
            export PATH
            ;;
    esac

    return 0
}

path_prepend_once "$LAB_STARTUP_DIR/bin"
RC
```

The `'RC'` delimiter keeps inner content **literal**, without expanding `$candidate`, `$PATH`, or `$LAB_STARTUP_DIR` when creating the file.

**Note:** `>` overwrites if the target file already exists. Inside the lab, a new randomly named directory is used; outside the lab, never run this pattern onto an existing configuration file with important contents.

## 44. Lab: Sourcing Once, Twice, and Three Times

Pass the lab path into a **separate child shell** so you do not alter your current terminal's `PATH`:

```sh
LAB_STARTUP_DIR=$lab_dir
export LAB_STARTUP_DIR

sh -c '
    rc_file=$1

    . "$rc_file" || exit 3
    after_first=$PATH

    . "$rc_file" || exit 4
    after_second=$PATH

    . "$rc_file" || exit 5
    after_third=$PATH

    if [ "$after_first" != "$after_second" ]; then
        printf "FAIL after second load\n" >&2
        exit 8
    fi

    if [ "$after_second" != "$after_third" ]; then
        printf "FAIL after third load\n" >&2
        exit 9
    fi

    printf "PASS: PATH unchanged after repeated loading\n"
    printf "PATH=%s\n" "$PATH"
' sh "$lab_dir/lab-rc.sh"
```

Expected: the child shell prints `PASS`. The first load can add the new entry; subsequent loads leave the `PATH` string unchanged because the entry is already present.

### Why Use `sh -c` Instead of Sourcing Directly in the Terminal?

- The experiment does not pollute the active session's `PATH`.
- No error-prone manual environment restoration is needed.
- Exit status and output can be inspected independently.
- Easily re-test with different input `PATH` values without closing the terminal.

**Keep the lab directory for inspection if needed.** Do not put unchecked recursive delete commands into the lesson; clean up resources only after verifying the exact path you created.

## 45. Lab: Testing Prevention of Substring False Positives

An important test must prove candidate `/tmp/foo/bin` is not treated as duplicate simply because `PATH` contains `/tmp/foo/bin-extra`.

In the created lab, add another directory:

```sh
mkdir -p "$lab_dir/bin-extra" || exit 1
```

Then test in a child shell:

```sh
LAB_STARTUP_DIR=$lab_dir
export LAB_STARTUP_DIR

sh -c '
    rc_file=$1

    PATH="$LAB_STARTUP_DIR/bin-extra:/usr/bin:/bin"
    export PATH

    . "$rc_file" || exit 3

    case ":$PATH:" in
        *:"$LAB_STARTUP_DIR/bin":*)
            printf "PASS: full PATH component added\n"
            ;;
        *)
            printf "FAIL: substring mistaken for full component\n" >&2
            exit 8
            ;;
    esac
' sh "$lab_dir/lab-rc.sh"
```

This snippet proves only that the helper handles string boundaries in this specific test case; it **does not** prove all symlink/case/trailing-slash paths are canonicalized.

## 46. Checking Duplicate Entry Counts Without Modifying Data

To inspect `PATH` in a learning shell, split entries using an appropriate tool. Simple Unix-like example with `awk`:

```sh
printf '%s\n' "$PATH" |
    awk -F: '{
        for (i = 1; i <= NF; i++) {
            if ($i == "") {
                print "(empty PATH entry)"
            } else {
                print $i
            }
        }
    }'
```

This is an **observation method**; it does not edit `PATH`. The example assumes `PATH` contains no unusual newlines. It still displays duplicates by **string**, without canonicalizing symlinks or filesystem paths.

### Never Strip Duplicates Blindly

Some `awk` or `sort -u` pipelines destroy `PATH` **precedence order**. In particular:

```sh
# Do not use blindly to replace PATH:
# printf '%s\n' "$PATH" | tr ':' '\n' | sort -u
```

`sort -u` sorts alphabetically, **not** preserving command lookup order. To move/remove entries in `PATH`, use an order-preserving algorithm and an explicit policy.

## 47. PowerShell Lab: Testing Profile Sourcing Without Editing Real Profiles

In a test PowerShell session, define `Add-LabPathOnce` from Section 32 and run:

```powershell
$labDir = Join-Path ([System.IO.Path]::GetTempPath()) (
    'ps-startup-once-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $labDir -ErrorAction Stop |
    Out-Null

$toolsDir = Join-Path $labDir 'Tools'

New-Item -ItemType Directory -Path $toolsDir -ErrorAction Stop |
    Out-Null

Add-LabPathOnce -Directory $toolsDir
$first = $env:PATH

Add-LabPathOnce -Directory $toolsDir
$second = $env:PATH

if ($first -ne $second) {
    throw 'FAIL: PATH changed after second invocation'
}

Write-Output 'PASS: repeated invocation did not duplicate PATH'
```

### Important Note

The snippet above **modifies `$env:PATH` in the test PowerShell process**. To avoid affecting your working session, run inside a separate PowerShell process with `-NoProfile`, or carefully save/restore the original value:

```powershell
$oldPath = $env:PATH

try {
    Add-LabPathOnce -Directory $toolsDir
    Add-LabPathOnce -Directory $toolsDir
}
finally {
    $env:PATH = $oldPath
}
```

The `try/finally` construct restores state along normal runtime-controlled paths, **not** guaranteed on `SIGKILL` or power loss. The created lab directory remains until the learner explicitly cleans it up.

## 48. Testing a "Seemingly Idempotent" Configuration

A thorough test checks more than `PATH`:

| What to observe | After 1 load | After 3 loads | Passes when |
| --- | --- | --- | --- |
| Number of managed `PATH` entries | At most 1. | Still at most 1. | No duplication. |
| User-chosen `EDITOR` value | Preserved. | Still preserved. | No unnecessary overwrite. |
| Managed aliases/functions | Defined properly. | Same names/behavior. | No new names/side effects spawned. |
| Prompt callbacks run per prompt | Count per contract. | Does not grow from sourcing. | No duplicate registration. |
| Background helpers | Per defined lifecycle. | No unintended extra processes. | No duplicate launches. |
| Current working directory | Not changed unexpectedly. | Still intact. | Startup does not hijack navigation. |
| Stdout when used in scripts | No junk banners. | Still clean. | Does not break pipelines. |
| Errors and exit status | Reported clearly. | Not masked. | No false-pass reporting. |

### Should You Test in the Same Shell or a New Shell?

**Both**, if the configuration must work in both scenarios:

1. Re-source in **one shell** → directly tests idempotence.
2. Open a **child shell** inheriting `PATH` → verifies no duplicate is added to parent-inherited `PATH`.
3. Open a **no-profile** session → verifies app dependencies do not silently rely on user startup.

Never use a single `PATH` snapshot after one startup as proof for all situations.

## 49. Common Mistakes

| Symptom | Cause | Remediation |
| --- | --- | --- |
| `PATH` grows longer every time `.bashrc` is sourced | Unconditional prepend/append | Helper adds only if full element is absent |
| `/home/demo/bin-extra` makes `/home/demo/bin` look present | Substring match | Use `:` boundaries in `case` |
| Entry containing `[` matches wrongly | Path variable treated as glob pattern | Quote variable inside pattern |
| `PATH` gets `::` or trailing `:` | Concatenated empty entry | Reject empty; handle empty `PATH` explicitly |
| Nonexistent directory enters `PATH` | Missing condition check | `[ -d ]` if policy skips missing entries |
| Reloading leaves `PATH` intact yet theme runs 3 times | Callbacks/hooks appended repeatedly | Check registration, not just `PATH` |
| `source` changes CWD | Startup invokes top-level `cd` | Avoid auto `cd`; provide user-called navigation function |
| Config gets slower when opening terminals | Repeated tool init or network calls | Cache/lazy-init and measure startup |
| Sentinel prevents config edits from taking effect | Guard skips entire file | Operation-level idempotence; guard only once-only items |
| `.bashrc` causes errors in cron | Interactive config used in batch | Split config; pass CI dependencies explicitly |
| `PSModulePath` has `;` on Linux | Hardcoded Windows separator | Use `[IO.Path]::PathSeparator` |
| PowerShell `PATH` has duplicate dir due to `.Contains` | Substring match on string | Split into entries, use comparer |
| `Import-Module -Force` duplicates event handlers | Module reinitialization has side effects | Manage lifecycle and explicit import/version |
| PowerShell profile writes to User/Machine `PATH` accidentally | Confusing process env with persistent env | Modify only the requested scope |
| `PATH` differs between machine and container | Inherited env, shell mode, and filesystem differ | Test target environment rather than relying on laptop |
| `sort -u` changes which command takes priority | Blindly reordered `PATH` | Never deduplicate by arbitrary sorting |
| Privileged shell uses spoofed tool | Prepended untrusted directory | Check permissions/trust and `PATH` order |
| Sourcing file downloaded from Internet causes side effects | Treating config file as safe data | Review source; never execute untrusted code |

## 50. Self-Check Exercises

### Exercise 1 — Concept of Idempotence

**Question:** For a configuration operation `F`, what does the equation \(F(F(S)) = F(S)\) express?

**Answer:** Once state has been brought to the desired configuration, running `F` again introduces no further changes within the scope managed by `F`.

### Exercise 2 — Finding the Cause of Duplication

**Question:** Why does `PATH="$HOME/.local/bin:$PATH"` in `.bashrc` easily duplicate entries?

**Answer:** Every time `.bashrc` is sourced, the statement **unconditionally** prepends the same directory without checking whether it is already present.

### Exercise 3 — Component Boundaries

**Question:** `PATH` contains `/home/demo/bin-extra`. Should `/home/demo/bin` be considered already present?

**Answer:** No. It matches only as a **complete entry**; use `:<candidate>:` boundary checks instead of substring matching.

### Exercise 4 — POSIX `source`

**Question:** What is the portable syntax to load a file in POSIX `sh`?

**Answer:**

```sh
. './config.sh'
```

`source` is syntax available in Bash and some other shells, not a mandatory POSIX keyword.

### Exercise 5 — Why Quote `candidate`?

**Question:** Why use `*:"$candidate":*` instead of `*:$candidate:*` in `case`?

**Answer:** Quoting the variable ensures `[` or `*` in the path string are treated as **literal**, rather than interpreted as shell pattern wildcards.

### Exercise 6 — Empty `PATH`

**Question:** Which prepend pattern avoids creating a stray `:` when `PATH` is empty?

**Answer:**

```sh
PATH=$candidate${PATH:+:$PATH}
export PATH
```

provided `candidate` has already been verified non-empty and valid.

### Exercise 7 — Append vs Prepend

**Question:** How do prepend and append differ?

**Answer:** Prepend puts the new directory first, potentially changing which command takes priority; append puts it last, usually preserving prior priority.

### Exercise 8 — Already at the End of `PATH`

**Question:** Does `path_prepend_once` move a directory from the end of `PATH` to the front?

**Answer:** No. It adds only when **absent**. Enforcing first position requires a separate reordering operation.

### Exercise 9 — Pre-Existing Duplicates

**Question:** `PATH` already contains two identical entries before loading a new config. Does an append-if-absent helper remove them?

**Answer:** No. It prevents adding new entries; cleaning up old data is a separate task that must preserve ordering and semantics.

### Exercise 10 — Default Variables

**Question:** How does `${EDITOR=vi}` differ from `${EDITOR:=vi}` when `EDITOR` is an empty string?

**Answer:** The `=` form keeps it empty; the `:=` form resets it to `vi`.

### Exercise 11 — `source` vs Child Shell

**Question:** Why does `sh ./config.sh` usually not modify the calling shell's `PATH`?

**Answer:** The file runs in a child shell; changes to shell/environment variables in a child do not flow back to the parent.

### Exercise 12 — Bash Startup

**Question:** Does interactive non-login Bash normally load `.bashrc`? Does non-interactive Bash always load `.bashrc`?

**Answer:** Interactive non-login Bash normally reads `.bashrc`; non-interactive Bash does not by default and uses other mechanisms such as `BASH_ENV` when configured.

### Exercise 13 — Sentinels

**Question:** Why can a "if already loaded then return" guard cause bugs when a tool directory is created after the first source?

**Answer:** It blocks even **valid** updates; operation-level idempotence lets reloads add new entries when conditions change.

### Exercise 14 — `PROMPT_COMMAND`

**Question:** What bug can `PROMPT_COMMAND="$PROMPT_COMMAND; hook"` create?

**Answer:** Repeated loading can invoke the same hook multiple times before every prompt. Use a registration check matching the data type/framework.

### Exercise 15 — PowerShell Separator

**Question:** Why not hardcode `;` for `$env:PATH` in cross-platform PowerShell?

**Answer:** On Unix-like systems, `PATH` is normally separated by `:`; use `[IO.Path]::PathSeparator`.

### Exercise 16 — PowerShell `Contains`

**Question:** Why is `$env:PATH.Contains($dir)` not a reliable duplicate check?

**Answer:** It checks for a **substring** in the `PATH` string, which can match a longer path. Split into complete entries.

### Exercise 17 — Module Imports

**Question:** Is checking `Get-Module -Name ExampleTools` enough to guarantee the right module version/path?

**Answer:** No. There may be a module with the same name at a different version or path; check metadata matching your dependency contract.

### Exercise 18 — Security

**Question:** Why can a `PATH` entry appearing only once still be dangerous?

**Answer:** If the directory is writable by others and takes command-lookup precedence, a spoofed program can execute. Idempotence does not replace permission/trust checks.

### Exercise 19 — CI

**Question:** Why should CI scripts not depend on a developer's `~/.bashrc`?

**Answer:** CI may run non-interactive shells, lack profiles, or have different environments; dependencies must be declared and configured explicitly.

### Exercise 20 — Lab

**Question:** What is the minimal test proving a `PATH` helper does not create duplicates upon repeated loading?

**Answer:** Run the helper once, save a snapshot of `PATH`, run it two or three more times in the **same shell**, and compare the `PATH` strings; also test substrings, empty `PATH`, and special-character paths.

## 51. Checklist Before Applying to a Real Profile

- [ ] Have I identified whether the file is read in **login**, **interactive**, or **non-interactive** shells?
- [ ] Have I avoided declaring the same `PATH` entry across multiple startup files unnecessarily?
- [ ] Do list updates check for **complete entries**, not substrings?
- [ ] Are paths quoted and checked for delimiters/empty entries?
- [ ] Does an empty `PATH` state avoid creating stray `:` or `;`?
- [ ] Was prepend vs append chosen per desired priority?
- [ ] Have I avoided arbitrarily reordering all of `PATH` or using `sort -u`?
- [ ] Have I distinguished string duplicates from filesystem path/symlink duplicates?
- [ ] If checking directory existence, do I understand what happens when the directory is created later?
- [ ] Do default variables respect existing user choices?
- [ ] Do functions/aliases have distinct names without shadowing critical commands?
- [ ] Do prompt/completion/event hooks have mechanisms preventing duplicate registration?
- [ ] Have installation tasks, file writes, network calls, and service launches been kept out of unconditional startup?
- [ ] Have unintended changes to CWD, traps, `umask`, and shell options been avoided?
- [ ] Was top-level `return` avoided if the file is also meant to be executed directly?
- [ ] Have whole-file once-only guards been avoided where they would block valid updates?
- [ ] On PowerShell, is the OS-specific separator used?
- [ ] If using `Import-Module`, were version/path and import-time side effects checked?
- [ ] Have machine-wide persistent `PATH` edits been avoided when only process-local is needed?
- [ ] Do `PATH` entries have trusted origins and proper filesystem permissions?
- [ ] Does startup avoid emitting output that corrupts JSON/CSV of other scripts?
- [ ] Was sourcing tested **1, 2, 3 times in the same process**?
- [ ] Was a child shell inheriting the environment tested?
- [ ] Was a no-profile/CI environment tested if required by the application?
- [ ] Are backups and recovery paths ready before editing production profiles?

## 52. Summary

**Keeping configuration safe to reload multiple times without duplicating values** is a vital requirement for shell startup. A `.bashrc`, `.profile`, or PowerShell profile can be re-sourced on demand, invoked indirectly from another file, or loaded inside an environment that already inherited `PATH` from a parent process. Adding entries unconditionally causes configuration to accumulate duplicates, even when the original goal was simply making one directory discoverable.

The core approach is **designing each update around current state**. In POSIX shells, check the directory as a **complete element** of `PATH` using colon boundaries, quote the candidate to prevent wildcard matching, and prepend/append only when absent. In PowerShell, split `$env:PATH` by `[IO.Path]::PathSeparator`, compare each entry with an appropriate comparer, and only then concatenate.

Idempotence is not just about `PATH`: it covers default values, aliases, prompt hooks, event subscribers, and initialization side effects. **Whole-file "already loaded" guards** fit only parts that genuinely must run strictly once; they do not replace conditional updates, especially when the environment can change after the shell opens.

Ultimately, keep startup **fast, silent, respectful of user choices, and free of dangerous auto-run actions**, and test by reloading in an isolated shell. When configuration is designed to be idempotent, you can edit and reload it safely without accumulating duplicates or surprising downstream commands.
