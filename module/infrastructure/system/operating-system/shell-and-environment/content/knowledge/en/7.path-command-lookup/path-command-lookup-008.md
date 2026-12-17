# Appending Directories Without Losing Existing Values

`PATH` is an environment variable that shells and many programs use to locate executable files when a user enters a **command name without an explicit path**. When installing new CLI tools, writing custom scripts in `~/bin`, or switching tool versions, you often need to add a new directory to `PATH`. Assigning it incorrectly can wipe out existing system directories from the search list; as a result, commands that used to run normally suddenly report *command not found* or resolve to a different program.

This lesson belongs to the **PATH and Command Lookup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to add directories to `PATH` **while preserving existing values**, understand the difference between prepending and appending, verify lookup order, avoid empty/duplicate entries, and know how to configure it persistently in **Bash, POSIX shell, PowerShell, and Windows**.

## 1. What does PATH contain and why does order matter?

On Linux and macOS, `PATH` is typically a list of directories separated by a colon (`:`):

~~~text
/usr/local/bin:/usr/bin:/bin
~~~

On Windows, entries are typically separated by a semicolon (`;`):

~~~text
C:\Program Files\PowerShell\7;C:\Windows\System32;C:\Windows
~~~

Each entry is a **directory**, not a path to an individual executable. When invoking `python3`, a Unix-like shell usually inspects directories in `PATH` in order, looks for an executable file named `python3`, and picks the matching result. On Windows, program lookup also depends on shell type, file extensions, and rules like `PATHEXT`.

Example:

~~~text
PATH=/home/learner/bin:/usr/local/bin:/usr/bin:/bin

Command entered: helper
                  |
                  +--> /home/learner/bin/helper  (checked first)
                  +--> /usr/local/bin/helper
                  +--> /usr/bin/helper
                  +--> /bin/helper
~~~

This leads to two different decisions:

- **Prepending**: tools in the new directory get a chance to be picked ahead of same-named tools in later directories.
- **Appending**: preserves the priority of existing directories; the new tool is mainly used when no command with that name was found in earlier directories.

`PATH` does not govern every way a shell handles command names. **Aliases, functions, builtins, keywords, and command location caching** can also take effect before or alongside `PATH` file lookup. Therefore, always inspect **which command is actually selected**, not only the variable's value.

## 2. Fundamental mistake: overwriting instead of appending

The following command **replaces** the entire old value in Bash:

~~~bash
PATH="$HOME/bin"
export PATH
~~~

If `$HOME/bin` holds only a few personal scripts, programs in `/usr/bin` or `/bin` can no longer be found by name. Shell builtins like `cd` may still run because they need no external executable lookup, making the bug harder to spot.

Common ways to add entries:

~~~bash
# Prepend: prioritize tools in the new directory.
export PATH="$HOME/bin:$PATH"

# Or append: preserve priority of old directories.
export PATH="$PATH:$HOME/bin"
~~~

However, these two short forms assume the initial `PATH` is **non-empty**, `HOME` has a valid value, and the new directory is appropriate. If `PATH` is empty, concatenating a leading/trailing `:` can produce an **empty entry**. In some Unix-like shells/utilities, an empty entry in `PATH` may be interpreted as the **current directory**, which is unsafe for many security contexts.

A safer conditional form when `PATH` may be empty or unset:

~~~bash
new_dir="$HOME/bin"

# Prepend; add : only if PATH was previously non-empty.
PATH="$new_dir${PATH:+:$PATH}"
export PATH
~~~

In POSIX shell, `${PATH:+:$PATH}` expands to `:$PATH` when `PATH` already has a **non-empty** value, and to an empty string otherwise. The command still requires verifying `new_dir` and the directory itself before production use.

To append to the end:

~~~bash
new_dir="$HOME/bin"

# Keep prior PATH and add : only if PATH is non-empty.
PATH="${PATH:+$PATH:}$new_dir"
export PATH
~~~

**Core principle:** every reassignment of `PATH` must preserve **the previous contents**, unless you are intentionally constructing an isolated environment with an audited directory list.

## 3. Workflow for updating PATH in a shell session

A testable, reversible workflow:

1. **Identify the shell, OS, and execution environment**: Bash, zsh, POSIX `sh`, PowerShell; local, WSL, SSH, container, or CI.
2. **Inspect the current value** and save a copy in the active session if rollback may be needed.
3. **Verify the directory to be added**: does it exist, have proper permissions, match the OS, lack the PATH separator character, and contain the desired executable?
4. **Choose priority order**: prepend if intentionally overriding with the new tool version; append if existing tools should stay prioritized.
5. **Join the list with the right separator** and avoid duplicate entries, especially when config files are sourced multiple times.
6. **Re-verify command lookup** using `command -v`, `type`, `Get-Command`, or equivalent tools.
7. **Only after verifying success**, place the change into a startup file or environment configuration with the appropriate scope.

Before modifying persistent configuration, test in a **separate shell** or record the old value so you can restore it if command lookup breaks.

## 4. Bash: inspecting the old value and new path

Observe without changing anything:

~~~bash
printf 'Current PATH: %s\n' "$PATH"
printf 'Shell: %s\n' "$0"
pwd -P
~~~

Entries in `PATH` may contain spaces; do not split them on whitespace. To display each entry for inspection, in Bash you can use:

~~~bash
# Read-only display, does not modify PATH.
printf '%s\n' "$PATH" | tr ':' '\n'
~~~

This works cleanly when entries do not contain newlines; if a directory name contains a newline, the output becomes ambiguous. `tr` is an external executable and runs only if found or invoked via an appropriate path.

Verify the actual directory before adding it:

~~~bash
new_dir="$HOME/.local/bin"

if [[ ! -d "$new_dir" ]]; then
    printf 'Directory does not exist: %s\n' "$new_dir" >&2
else
    printf 'Ready to add: %s\n' "$new_dir"
fi
~~~

`[[ ... ]]` is Bash syntax. For POSIX `sh`, use `[ -d "$new_dir" ]`. If the directory does not exist yet, decide whether to create it or pick another path; **never blindly create or add a wrong path without checking**.

When working with paths containing spaces, use double quotes:

~~~bash
new_dir="$HOME/My Tools/bin"

# The new_dir string stays intact as a single PATH entry.
PATH="$new_dir${PATH:+:$PATH}"
export PATH
~~~

`:` is the separator between PATH directories on Unix-like systems. Spaces **can** be a valid part of a directory name when properly quoted. Conversely, if a directory name contains a colon, string-based PATH has no uniform escaping mechanism to represent such an entry on Unix-like systems; relocate the directory or change how the command is invoked.

## 5. Bash/POSIX shell: a function to prepend without duplicates

If an export statement runs repeatedly—for example each time `~/.bashrc` is sourced—`PATH` can accumulate the same directory many times. A small helper checks for presence before adding.

~~~bash
# Uses POSIX sh syntax; call with exactly one directory.
path_prepend_once() {
    new_dir=$1

    # Do not put empty entries or separator characters into PATH.
    if [ -z "$new_dir" ]; then
        printf 'Cannot add an empty PATH entry\n' >&2
        return 2
    fi

    case $new_dir in
        *:*)
            printf 'Directory contains PATH separator (:): %s\n' "$new_dir" >&2
            return 2
            ;;
    esac

    if [ ! -d "$new_dir" ]; then
        printf 'Directory does not exist: %s\n' "$new_dir" >&2
        return 1
    fi

    # Surrounding colons match whole entries.
    # Quote variable so glob characters in names do not act as patterns.
    case ":${PATH-}:" in
        *:"$new_dir":*)
            return 0
            ;;
    esac

    # Add : only when old PATH is non-empty.
    PATH="$new_dir${PATH:+:$PATH}"
    export PATH
}

path_prepend_once "$HOME/.local/bin"
~~~

The `case ":${PATH-}:" in *:"$new_dir":*)` pattern matches **whole entries** and avoids naive prefix errors: `/opt/tool` will not be confused with `/opt/tool-old`. Quoting `"$new_dir"` in the pattern also prevents `*`/`?` characters in paths from acting as wildcards during matching.

This function prevents **exact string duplicates**. It does not deduplicate equivalent forms such as `/opt/tool` vs. `/opt/tool/`, unexpanded `~/bin`, symlinks, or filesystem case differences. If canonicalization is required, clarify policy and portability before reaching for `realpath` or other APIs.

**Important detail:** if the directory already sits at the end of PATH, the function **keeps its existing position** rather than moving it to the front. Thus `path_prepend_once` here means “prepend only if not already present”. If the requirement is *forcing this directory to have top priority*, you need logic that removes old occurrences and places it at the front with every component controlled.

### 5.1. Appending without changing existing priorities

A similar helper:

~~~bash
path_append_once() {
    new_dir=$1

    [ -n "$new_dir" ] || return 2
    [ -d "$new_dir" ] || return 1

    case $new_dir in *:*) return 2 ;; esac

    case ":${PATH-}:" in
        *:"$new_dir":*) return 0 ;;
    esac

    PATH="${PATH:+$PATH:}$new_dir"
    export PATH
}

path_append_once "$HOME/.local/bin"
~~~

Placing a directory after existing entries is especially helpful when adding personal tools while **preserving** system precedence order. If multiple executables share a name, the existing version will typically still be selected first.

## 6. Never introduce leading/trailing separators accidentally

For Unix-like PATHs, concatenating like this can create an empty entry:

~~~bash
# Suppose PATH is currently empty:
PATH=''
PATH="$PATH:/opt/tools/bin"
printf '<%s>\n' "$PATH"
# </opt/tools/bin> with a leading :
~~~

When a `:` sits at the start, between two `::`, or at the end of the string, some lookup mechanisms treat the empty entry as the **working directory**. That can cause users to accidentally execute an executable in the current directory when typing a command name.

To avoid this, add the separator only when an existing entry is present:

~~~bash
# When PATH is empty, the result is simply /opt/tools/bin.
PATH="${PATH:+$PATH:}/opt/tools/bin"
export PATH
~~~

If `PATH` **already contained** an empty entry beforehand, adding a new directory **does not automatically fix** those existing entries. Detect and handle stale data per your environment's policy instead of silently mutating the system outside your scope.

Similarly, on Windows, the PATH separator is normally `;`, and empty entries/quoting follow runtime rules. Never use `:` to join a Windows PATH; colons are part of drive paths such as `C:\Tools`.

## 7. Prepend or append: decide based on intent

| Goal | Appropriate placement | Reason |
| --- | --- | --- |
| Run a new tool version in `~/tools/bin` for testing | Prepend in a **test shell** | Intentionally prioritize the new version |
| Have custom uniquely named scripts without overriding system programs | Append | Preserve priority of existing directories |
| Build requires a fixed compiler/toolchain | Controlled PATH or full executable path | Reduce dependency on machine and config order |
| Manage multiple runtime versions with a dedicated tool | Follow the version manager's instructions | Avoid conflicting PATH edits across multiple places |
| Run privileged scripts | Strict PATH / absolute path after verification | Reduce risk of running unintended executables |
| Temporarily add a tool for a single call | Set PATH only for the child | Leave interactive shell unaffected |

Example to use a new directory **for a single invocation** in Bash:

~~~bash
tool_dir="$HOME/.local/bin"

# Child bash process gets augmented PATH; parent shell stays unchanged.
PATH="$tool_dir${PATH:+:$PATH}" \
    bash -c 'printf "Child PATH: %s\n" "$PATH"'
~~~

The `PATH=... command` assignment before an external program sets the environment for that invocation. In Bash/POSIX shells, behavior with functions and special builtins has scoping nuances; this example uses `bash -c` for a clear process boundary.

Another approach using the `env` utility:

~~~bash
env PATH="$HOME/.local/bin:$PATH" \
    bash -c 'command -v mytool || true'
~~~

The simple example assumes the old PATH is non-empty. In general-purpose scripts, use the conditional concatenation above. `|| true` in the example is solely for inspection and can mask a “not found” exit code; do not apply it blindly when validating builds or deployments.

## 8. Verifying which command is actually found

Printing PATH does not completely answer “which program will run when I type this name?”.

In Bash:

~~~bash
printf 'PATH=%s\n' "$PATH"

# Check the resolved path for the command name.
command -v git

# See how Bash classifies it: alias, function, builtin, or file.
type git

# List multiple matching results if supported by Bash.
type -a git
~~~

`command -v` and `type` are useful choices because `which` is often an external program that may not reflect the active shell's aliases/functions. In other shells, `type -a` and lookup syntax can differ; identify the running shell before using them.

Example checking a tool version:

~~~bash
command -v python3
python3 --version
~~~

If `python3` is not found, `command -v python3` normally exits non-zero. In a script with `set -e`, wrap it in an explicit condition:

~~~bash
if command -v python3 >/dev/null 2>&1; then
    python3 --version
else
    printf 'python3 is not available on PATH\n' >&2
    exit 1
fi
~~~

Some shells remember executable locations after prior lookups for speed. In Bash, if you suspect a stale lookup result, you can run:

~~~bash
hash -r
command -v mytool
~~~

`hash -r` clears Bash's remembered table; it **does not fix** PATH and does not guarantee an executable will be found if directories or permissions are wrong. Bash usually resets cache state when `PATH` is reassigned, yet running diagnostic checks helps when troubleshooting.

### 8.1. Aliases and functions can take precedence over PATH

~~~bash
# Bash: create a function sharing a tool's name.
demo() {
    printf 'Shell function was called\n'
}

type demo
command -v demo
~~~

Even if a `demo` executable exists in PATH, the shell may invoke the same-named function depending on context. To check the exact external executable, use its full path after verification.

If you run `./mytool` or `/opt/tools/bin/mytool`, the name already includes a path, so the shell does not search PATH as it does for bare-name lookup. This also means the current directory is **not automatically searched via PATH** unless PATH contains an entry allowing it or you call `./mytool` directly.

## 9. PowerShell: keeping existing values when adding directories

In PowerShell, the process's environment value is accessed via `$env:PATH`. On Windows, PATH paths are typically separated by `;`; on PowerShell running on Linux/macOS, typically by `:`. Use `[System.IO.Path]::PathSeparator` to get the platform character:

~~~powershell
$separator = [System.IO.Path]::PathSeparator
$separator
$env:PATH
~~~

A simple example prepending to PATH for the current PowerShell process:

~~~powershell
$newDir = Join-Path $HOME 'bin'
$separator = [System.IO.Path]::PathSeparator

if (-not (Test-Path -LiteralPath $newDir -PathType Container)) {
    throw "Directory does not exist: $newDir"
}

if ([string]::IsNullOrEmpty($env:PATH)) {
    $env:PATH = $newDir
}
else {
    $env:PATH = '{0}{1}{2}' -f $newDir, $separator, $env:PATH
}
~~~

Formatting with `-f` clarifies the three parts—**new directory + separator + old value**—avoiding complex string interpolation edge cases. Because this assigns `$env:PATH`, the change applies only to the **current PowerShell process** and child programs launched afterward.

Appending example:

~~~powershell
$separator = [System.IO.Path]::PathSeparator

if ([string]::IsNullOrEmpty($env:PATH)) {
    $env:PATH = $newDir
}
else {
    $env:PATH = '{0}{1}{2}' -f $env:PATH, $separator, $newDir
}
~~~

The second snippet assumes `$newDir` has already been verified as a valid directory containing no PATH separator character.

### 9.1. Avoiding duplicate PATH entries in PowerShell

A cleaner function to prepend **only if not already present**:

~~~powershell
function Add-DirectoryToPathFront {
    param(
        [Parameter(Mandatory)]
        [string] $Directory
    )

    $separator = [System.IO.Path]::PathSeparator

    if ([string]::IsNullOrWhiteSpace($Directory)) {
        throw 'PATH directory cannot be empty'
    }

    if ($Directory.Contains([string]$separator)) {
        throw "Directory contains PATH separator: $Directory"
    }

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        throw "Directory does not exist: $Directory"
    }

    # Windows generally compares paths case-insensitively.
    # On Unix-like systems, use case-sensitive string comparison.
    $onWindows = [System.IO.Path]::DirectorySeparatorChar -eq '\'
    $comparison = if ($onWindows) {
        [System.StringComparison]::OrdinalIgnoreCase
    }
    else {
        [System.StringComparison]::Ordinal
    }

    $entries = @($env:PATH -split [regex]::Escape([string]$separator))
    foreach ($entry in $entries) {
        if ([string]::Equals($entry, $Directory, $comparison)) {
            return
        }
    }

    if ([string]::IsNullOrEmpty($env:PATH)) {
        $env:PATH = $Directory
    }
    else {
        $env:PATH = '{0}{1}{2}' -f $Directory, $separator, $env:PATH
    }
}

Add-DirectoryToPathFront (Join-Path $HOME 'bin')
~~~

The function prevents **exact string duplicates** using name comparison suitable for common Windows/Unix-like cases, without canonicalizing aliases, symbolic links, trailing slashes, or other equivalent paths. If the path does not yet exist, the function throws an error instead of silently inserting an unverifiable value.

On Windows, drive syntax and semicolons make per-entry checks necessary. Never use global string replacement to strip an arbitrary substring from `PATH`: another path may contain the same text fragment.

### 9.2. Seeing which program PowerShell selects

~~~powershell
$env:PATH

# Check how a same-named command resolves.
Get-Command git
Get-Command git -All

# View actual executable path if resolved as Application.
Get-Command git -CommandType Application -All |
    Select-Object Name, Source, Definition
~~~

PowerShell also has aliases, functions, cmdlets, and external applications, so `Get-Command -All` helps explain why a command name behaves unexpectedly. On Windows, `PATHEXT` and executable extensions can affect lookup; on Unix-like systems, file execute permissions also matter.

## 10. Windows: temporary PowerShell additions vs. persistent PATH edits

Keep these configuration levels distinct:

| Level | Effective scope | Updates running processes? |
| --- | --- | --- |
| `$env:PATH = ...` | Current PowerShell process and child processes spawned afterward | Yes, in current process; does not update other processes |
| User environment | Windows account config, for processes spawned after config is read | Typically does not directly update older processes |
| Machine environment | System-wide config, may require administrative privileges | Typically does not directly update older processes |
| Launcher/IDE/CI PATH | Application- or job-specific environment | Depends on launcher and spawn timing |
| PATH assigned inside a script | Script process and its children | Does not alter parent terminal if script runs in a separate process |

**Common mistake:** taking the entire `$env:PATH` of the current process (which may already combine Machine + User parts plus session edits) and writing it wholesale into **User PATH**. That can duplicate system directories or persist temporary values by accident.

When editing persistent PATH on Windows, you can use the OS **Environment Variables** UI to inspect each entry and retain all existing items. With PowerShell, use the API to read specifically the **User scope** before updating; the illustrative example below should be run only when you intentionally mean to change user configuration and have verified the path:

~~~powershell
# Windows: illustrative example, DO NOT run on shared machines
# without verifying scope and configuration requirements.
$newDir = 'C:\Tools\bin'
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')

if (-not (Test-Path -LiteralPath $newDir -PathType Container)) {
    throw "Missing directory: $newDir"
}

$entries = @($userPath -split ';')
if ($entries -notcontains $newDir) {
    $updatedUserPath = if ([string]::IsNullOrEmpty($userPath)) {
        $newDir
    }
    else {
        '{0};{1}' -f $userPath, $newDir
    }

    # Modify User PATH on Windows only intentionally.
    [Environment]::SetEnvironmentVariable(
        'Path', $updatedUserPath, 'User'
    )
}
~~~

This example uses PowerShell's default case-insensitive comparison, appropriate for many Windows paths yet not canonicalizing all equivalent paths. When multiple tools update concurrently, non-atomic read-modify-write operations can still overwrite one another. For production configs, account for permissions, backing up the old value, corporate policies, and expandable registry variables.

Changing User PATH **does not guarantee** already-open PowerShell windows, terminals, IDEs, or services receive it immediately. Usually a new session/process must be launched from the updated environment or the launcher restarted.

Avoid using `setx PATH "%PATH%;..."` casually to edit PATH: `setx` has length limits, storage semantics, and variable-expansion differences from in-process assignment, and can lose variable references or truncate data depending on version/case. For persistent changes, prefer dedicated PATH management tools, the GUI, or controlled APIs.

## 11. Windows CMD: syntax differs from Bash/PowerShell

In `cmd.exe`, process PATH assignment typically looks like:

~~~bat
set "PATH=C:\Tools\bin;%PATH%"
~~~

The outer pair of double quotes is a common safe syntax for `set`, preventing unintended trailing spaces in the assigned value. The result applies to the **current CMD process** and its children; it does not alter persistent User/Machine PATH.

Verify:

~~~bat
echo %PATH%
where.exe git
~~~

`where.exe` finds programs per Windows rules, yet does not reflect PowerShell aliases/functions. When running in PowerShell, `where` can also be an alias for `Where-Object`; explicitly write `where.exe` if you need the external tool. `%PATH%` syntax cannot substitute for `$env:PATH` in PowerShell, nor can Bash's `$PATH` syntax be used in CMD.

## 12. Changing PATH in Bash startup files: which file is right?

For long-term configuration in Bash, know how the shell starts:

- **Interactive non-login Bash** typically reads `~/.bashrc`.
- **Interactive login Bash** reads applicable profile files such as `~/.bash_profile`, `~/.bash_login`, or `~/.profile` in Bash's order, along with system files.
- **Non-interactive Bash** does not simply read `~/.bashrc` like interactive Bash; rules may involve `BASH_ENV`.
- **zsh, fish, POSIX sh** have different startup files and syntax from Bash.

Example of an idempotent Bash configuration snippet:

~~~bash
# Place in the startup file Bash actually reads.
# Assumes $HOME/.local/bin is a trusted managed directory.
if [[ -d "$HOME/.local/bin" ]]; then
    case ":${PATH-}:" in
        *:"$HOME/.local/bin":*) ;;
        *)
            PATH="$HOME/.local/bin${PATH:+:$PATH}"
            export PATH
            ;;
    esac
fi
~~~

This snippet **does not create the directory**. It adds the directory only when valid and when PATH does not already contain that exact path string. If you need to change priority of a tool already located elsewhere, decide clearly whether you want to **only add** or **move** the entry.

To pick up changes in the **current shell**, you can reload a trusted configuration file once you understand its side effects:

~~~bash
# Bash: source only files you control and understand.
source "$HOME/.bashrc"
~~~

`source` executes the entire file inside the current shell; never use it on untrusted files and never assume a startup file modifies only PATH. When you want a fresh shell to pick up configuration, opening a new shell/tab in the right startup mode is usually cleaner.

### 12.1. Common pitfalls in CI, cron, and systemd

A script that works manually yet fails in an automated job with `command not found` is often caused by the **job-spawning process having a different environment from an interactive terminal**. For example, cron or systemd may not read `~/.bashrc`. CI runners may supply their own PATH depending on image, shell executor, or setup steps.

For automated jobs, configure PATH **explicitly in the process-launch environment** or use full executable paths when reproducibility is required. Never edit a user startup file and assume schedulers will read it.

## 13. PATH is inherited per process, not auto-synced across tabs

In Bash tab A:

~~~bash
export PATH="$HOME/.local/bin${PATH:+:$PATH}"
bash -c 'printf "Child PATH=%s\n" "$PATH"'
~~~

The child shell run via `bash -c` receives the exported PATH. Yet if you use the terminal menu to open tab B, shell B is typically spawned by the **terminal application**, not as a direct child process of Bash A. Therefore, changing PATH in A **does not propagate** to an existing B or a newly opened B spawned from a launcher with a different environment.

The same applies in PowerShell:

~~~powershell
$env:PATH = 'C:\Tools\bin;{0}' -f $env:PATH

# Child programs launched by this PowerShell can inherit the new PATH.
# Other PowerShell tabs do not auto-sync PATH with the current process.
~~~

The PowerShell example assumes Windows and a non-empty old PATH; use the conditional concatenation above in general scripts. The goal is to understand **parent → child** environment inheritance.

To inspect a child process's PATH:

~~~bash
# Bash
env | grep '^PATH='
~~~

This displays only the PATH of the child `env`/`grep` process and assumes values have no unusual newlines. For strict testing or sensitive data, use a program that reads the variable and prints only what is needed.

## 14. Avoiding security risks when prioritizing PATH

Prepending to PATH alters the **execution order of duplicate-named programs**. If the new directory allows others to write, an executable sharing a name with a system tool could be chosen instead. This matters for automated scripts, privileged tasks, and build environments.

Before adding:

~~~bash
new_dir="$HOME/.local/bin"

# Inspect directory and permissions on Unix-like systems (tools vary by OS).
ls -ld -- "$new_dir"

# Inspect a specific executable if name is known.
ls -l -- "$new_dir/mytool"
~~~

On Linux and macOS, permission semantics, ACLs, and ownership can vary; `ls` is only an informational check and does not replace real permission analysis. On Windows, you can inspect ACLs with `Get-Acl` and check whether applications can execute files from that directory.

Core principles:

1. **Never prepend an untrusted directory to PATH**, especially when commands run with elevated privileges.
2. **Never put empty elements or current-directory markers into PATH** unless a workflow genuinely requires it.
3. **Never replace the entire system PATH** just to add one tool.
4. **Never append/prepend the same directory infinitely** via startup scripts sourced multiple times.
5. **Verify the actual executable** before running critical tasks.
6. For high-reliability automation, consider **absolute paths** to tools or version-pinned build environments.
7. Never alter Machine/User PATH on shared systems without understanding the impact on other applications.

Some runtimes/tools have their own lookup mechanisms, or search the current directory/default paths per OS rules. PATH is an important factor, yet **not the sole factor** deciding which executable is invoked.

## 15. Recovering when editing PATH breaks commands

If you accidentally overwrote PATH and commands like `ls`, `grep`, or `python3` disappear, inspect the variable in the failing shell itself.

In Bash:

~~~bash
printf 'PATH=%s\n' "$PATH"
type printf
command -v bash
command -v ls
~~~

`printf` and `type` are typically Bash builtins, so they remain usable even when PATH is broken. If you saved a backup of the old PATH:

~~~bash
# Restore from a backup prepared in the same shell:
PATH="$original_path"
export PATH
hash -r
~~~

Do not use `original_path` if it was not created in the current shell. Without a backup, one option is to **open a new shell/terminal from a known-good configuration**, review the startup file causing the error, or set a minimal PATH verified for your specific OS/environment. Never guess a “standard” PATH string for every machine: OSes, shells, Homebrew, Nix, Conda, WSL, Java, Node, and organizations can all use different paths.

In PowerShell:

~~~powershell
$env:PATH

# If a prior value was saved:
$env:PATH = $oldPath
Get-Command git -ErrorAction SilentlyContinue
~~~

For Windows User/Machine configurations, restore using the **saved old value for that exact scope** or system configuration tools; avoid overwriting Machine config with a temporary PATH copied from a process.

### 15.1. Quick diagnostic table

| Symptom | Common cause | How to check |
| --- | --- | --- |
| System commands vanish right after editing PATH | Overwrote entire PATH | Print PATH, restore old value, or open a new session |
| Directory added yet tool still not found | Wrong directory or non-executable file | Check `-d`, executable name, permissions, and `command -v` |
| Command resolves to unwanted version | PATH order, alias/function, tool manager | `type -a` or `Get-Command -All` |
| PATH has multiple copies of the same directory | Startup file adds repeatedly | Inspect config and use a “once” helper |
| Works in PowerShell yet fails in CI | Different process/job PATH | Inspect CI and launcher environment |
| PATH changed in tab A, tab B unchanged | Independent processes | Check parent/child, profile, and spawn timing |
| Windows PATH unusually long | Repeated concatenation or User PATH contains Machine PATH | Inspect each scope before editing |
| Tool fails with `Permission denied` | File found yet not permitted to execute | Check permissions, mount policy, and OS restrictions |
| New shell loses configuration | Change applied only in current process | Configure right startup/profile/scope |

## 16. Controlled practice

### Exercise A — Prepend without losing old values

In a test Bash session, save the initial value and prepend an existing directory:

~~~bash
original_path=$PATH
new_dir="$HOME/.local/bin"

if [ -d "$new_dir" ]; then
    PATH="$new_dir${PATH:+:$PATH}"
    export PATH
fi

printf 'Before: %s\n' "$original_path"
printf 'After : %s\n' "$PATH"
~~~

Explain which entry was added and why previous entries remain. This snippet does not deduplicate; run it once to observe, then use the helper in Section 5 when repeatability is needed.

### Exercise B — Comparing prepend and append

Suppose both `/opt/tool-v1/bin` and `/opt/tool-v2/bin` contain an executable `tool`, and initial PATH prioritizes v1. Predict which version runs when adding v2 to the **front** vs. the **end** of PATH. Verify with `command -v tool` and `type -a tool` in a sample environment.

**Guidance:** prepending can switch the selected version; appending keeps existing version priority unless other lookup mechanisms intervene.

### Exercise C — Empty PATH

Suppose a test shell has an empty PATH:

~~~bash
saved_path=$PATH
PATH=''

new_dir='/opt/learn/bin'
PATH="${PATH:+$PATH:}$new_dir"

printf 'Result: <%s>\n' "$PATH"

# Restore using Bash builtin.
PATH=$saved_path
export PATH
~~~

Explain why the result has no extra leading `:`. Never run this exercise in a shell performing critical work or lacking a way to restore PATH.

### Exercise D — Detecting duplicates

Call `path_prepend_once` twice with the same valid directory. Compare PATH before and after the second call. Does the function detect `/opt/bin` and `/opt/bin/` as equivalent? If that form of duplication must be avoided, what normalization policy would be needed?

**Guidance:** the function compares exact entry strings; path canonicalization is a separate requirement.

### Exercise E — PowerShell across two platforms

In PowerShell on Windows and on Linux (if available), print:

~~~powershell
[System.IO.Path]::PathSeparator
$env:PATH
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Explain why a single fixed separator cannot be used for both environments. On Windows, distinguish `Get-Command` from `where.exe`.

### Exercise F — Inspecting CI PATH

A script works in a Bash terminal yet fails in a CI job. List the items to check: executables in the image/runner, PATH inside the job, entry order, login/non-login mode, shell, user, permissions, and job configuration.

**Guidance:** editing PATH in an interactive terminal does not update the CI process; configure it where the runner/job obtains its environment.

## 17. Takeaways

- `PATH` is an ordered list of **directories**; on Unix-like systems typically separated by `:`, on Windows typically by `;`.
- **Assigning `PATH=new_dir` wipes out the old list**. To add entries, join with the existing value, such as Bash `PATH="$new_dir${PATH:+:$PATH}"` or PowerShell using `$env:PATH` and `PathSeparator`.
- **Prepending** can change which executable is prioritized; **appending** usually preserves existing matches on name collision.
- **Check directories, separators, empty entries, and duplicates** before changing anything. In startup files, ensure idempotency without infinitely duplicating PATH.
- `PATH` belongs to a **process's environment**; changing one tab, shell, or child script does not modify other processes.
- Use `command -v`, `type -a`, `Get-Command -All` to verify **which command is actually found**; do not rely solely on reading the PATH string.
- For persistent configuration, pick the **right startup file or User/Machine scope** and preserve existing entries; for CI/services, configure in launch settings.
- In critical automation, PATH ordering is a security-relevant decision. Use trusted directories and control executable versions.

Adding to PATH is a small operation that directly affects how shells locate and run programs. The most important habit is to **preserve the existing list, make intentional single-item changes, and immediately verify the outcome inside the process that will use that PATH**.
