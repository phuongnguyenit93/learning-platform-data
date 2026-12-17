# PATH Separators on Unix and Windows

> **Chapter:** PATH and Command Lookup
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

When you type `git`, `python`, or `node` without specifying a path, the shell usually has to determine which program to run from the command name. A key piece of information for this is the **`PATH`** environment variable: a list of directories separated by a conventional character. On Unix-like systems, the standard `PATH` list separator is a colon **`:`**; in native Windows environments, that character is a semicolon **`;`**.

If you split a Windows `PATH` using `:`, an entry like `C:\Program Files\Tool` will be cut incorrectly right after `C`. If you join a Linux `PATH` with `;`, the shell may treat the entire string as a single entry instead of multiple directories. Understanding the proper separator is fundamental to configuring a stable command-line environment and writing cross-platform scripts.

## 1. Learning objectives

After this lesson, you can:

1. Explain that `PATH` is a list of directories for finding programs, not a path to a single file.
2. Recognize **`:` on Unix-like systems** and **`;` on native Windows**, and distinguish them from directory component separators `/` and `\`.
3. Read, split, join, and add directories to `PATH` in Bash, PowerShell, and CMD without introducing unintended empty entries.
4. Understand why `PATH` in WSL, Git Bash, Cygwin, or PowerShell 7 can differ even though all are running on a Windows machine.
5. Diagnose “command not found” or “not recognized” errors caused by wrong separators, wrong lookup order, missing directories, or unrefreshed environments.
6. Know when to use cross-platform tools and constants such as Python's `os.pathsep` or .NET's `[IO.Path]::PathSeparator`.
7. Reduce risks from putting untrusted directories, empty entries, or relative paths into `PATH`.

## 2. What is PATH and why is a separator needed?

The `PATH` environment variable typically holds a **list of directories** that the shell and command lookup mechanisms can consult when a user enters a program name. Each entry represents a directory; entries are separated by a **path-list separator** character.

Conceptual example:

```text
Unix-like:
PATH=/usr/local/bin:/usr/bin:/bin
     └─────1─────┘ └──2──┘ └─3─┘

Windows:
PATH=C:\Tools;C:\Windows\System32;C:\Windows
     └──1───┘ └─────────2────────┘ └───3────┘
```

In both cases, we have **three directories**, not one special filename. Entry order matters: if multiple directories contain programs with the same name, the lookup tool may prioritize one entry based on search order, alongside other shell and OS rules.

Distinguish these four items:

| Concept | Unix-like | Native Windows |
| --- | --- | --- |
| **Separator between `PATH` entries** | `:` | `;` |
| **Directory separator within a path** | `/` | `\` commonly; some APIs accept `/` |
| **Example of a directory in the list** | `/usr/local/bin` | `C:\Program Files\Tools` |
| **Example of a two-directory list** | `/opt/tools/bin:/usr/bin` | `C:\Tools;C:\Windows\System32` |

> **Core point:** `:` or `;` in `PATH` separates **different directories**. `/` or `\` separates **components inside a single path**. The two kinds of characters perform two different jobs.

## 3. Unix-like systems use the colon `:`

On Linux, macOS, and most POSIX/Unix-like systems, each `PATH` entry is typically separated by `:`.

```bash
# Illustrates a PATH value with three directories.
PATH='/usr/local/bin:/usr/bin:/bin'
printf '%s\n' "$PATH"
```

Output:

```text
/usr/local/bin:/usr/bin:/bin
```

In a real shell, `PATH` is usually already exported to child process environments; if you intentionally reset it for a command or script, understand that assigning `PATH` can change which program gets found. The snippet above **only illustrates syntax**: do not run this `PATH` assignment in your active working session unnecessarily.

### 3.1. The `/` character does not separate PATH entries

Consider an entry `/home/user/tools/bin`. The `/` character builds the directory hierarchy:

```text
/
└── home
    └── user
        └── tools
            └── bin
```

All of `/home/user/tools/bin` remains **one single entry** in `PATH`. To append `/usr/bin` to the list, use a colon:

```bash
# Read-only example, does not modify environment.
printf '%s\n' '/home/user/tools/bin:/usr/bin'
```

### 3.2. Spaces in directory names are not PATH separators

The path `/home/user/My Tools/bin` contains a space yet can still be **one entry** in the `PATH` list. The shell does not use spaces to split `PATH` entries under normal command lookup mechanisms.

```bash
# Example with a directory name containing spaces.
tool_dir="$HOME/My Tools/bin"
printf 'One directory: <%s>\n' "$tool_dir"

# Illustrates creating a two-directory list string.
example_path="$tool_dir:/usr/bin"
printf 'List: <%s>\n' "$example_path"
```

Double quotes are needed so that when variables are used in many commands, values containing spaces are not split into unintended arguments. They **do not replace** the `:` list separator of `PATH`.

### 3.3. A `:` inside a directory name is a difficult edge case

On many Unix-like filesystems, `:` can appear in a directory's name. However, when a `PATH` string itself uses `:` as the list separator, a directory name containing that character **cannot be represented intact under the usual simple PATH convention**. Do not assume adding double quotes around an entry will always solve the problem: quotes inside a `PATH` value do not create a general CSV-like syntax capable of escaping the separator.

When naming directories that will hold programs, avoid characters used as the `PATH` separator of the target environment.

## 4. Native Windows uses the semicolon `;`

In native Windows environments (CMD, Windows PowerShell, PowerShell 7 running directly on Windows), directory lists in the `PATH` environment variable normally use a semicolon **`;`**.

```text
C:\Tools;C:\Program Files\App\bin;C:\Windows\System32
```

This list has three directories. The `:` in `C:\Tools` is **part of the drive-letter syntax** (`C:`), not a `PATH` list separator.

This is a key reason why you cannot “swap `;` for `:` and expect Windows to read it like Unix”. For example:

```text
CORRECT under Windows PATH convention:
C:\Tools;D:\SDK\bin

WRONG if splitting Windows PATH on colon:
C  \Tools;D  \SDK\bin
^         ^
':' belongs to C: and D:, does not separate PATH entries
```

A UNC path such as `\\server\share\tools` is also a Windows path entry that may appear in some environments, though running programs over the network also depends on security policies, access permissions, and how the tool handles paths.

### 4.1. Windows PATH does not necessarily contain only directories under `C:\`

An entry can live on drive `D:`, in a directory containing spaces, in a user directory, or in a path provided by a deployment system. The semicolon remains the separator **between entries**, regardless of whether individual entries contain `\` or the `:` of a drive specifier.

Example:

```text
C:\Windows\System32;D:\Dev Tools\bin;C:\Users\Demo\AppData\Local\Programs\Tool
```

If you want to include a directory with spaces in `PATH`, the directory string in the list is normally stored **without surrounding quotation marks around that entry itself**; quoting is used when **assigning or running commands** per shell syntax, not to create a new delimiter format inside `PATH`.

### 4.2. PATH and PATHEXT are different

In CMD, `PATH` helps locate **directories**, whereas `PATHEXT` specifies which executable or script file extensions may be tried when you invoke a name without an extension—for example, `tool` may be considered against `tool.exe`, `tool.cmd`, `tool.bat` according to Windows environment rules.

```bat
@echo off
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
```

`PATHEXT` is also typically a semicolon-delimited list, but it holds **file extensions**, not directories. Never confuse editing `PATHEXT` with editing `PATH`.

## 5. Distinguishing list separators from directory separators

Imagine `PATH` as **a list of addresses**. The `:` or `;` divides the list into distinct addresses; `/` or `\` describes the directory levels within each address.

```mermaid
flowchart TD
    A["PATH is a string containing directories"] --> B{"Which convention does the environment use?"}
    B -->|Unix-like| C["Split list by :"]
    B -->|Native Windows| D["Split list by ;"]
    C --> E["Each entry: e.g. /usr/local/bin"]
    D --> F["Each entry: e.g. C:\\Tools\\bin"]
    E --> G["Locate program per shell rules"]
    F --> G
```

A quick check:

| String | What is it? | Meaningful character |
| --- | --- | --- |
| `/usr/local/bin` | One Unix-like directory path. | `/` separates directory levels. |
| `/usr/local/bin:/usr/bin` | Two Unix-like `PATH` entries. | `:` separates the two directories. |
| `C:\Tools\bin` | One Windows directory path. | `:` specifies drive; `\` separates directory levels. |
| `C:\Tools\bin;D:\SDK\bin` | Two Windows `PATH` entries. | `;` separates the two directories. |

A full path to a program such as `/usr/bin/git` or `C:\Tools\git.exe` is a different concept from `PATH`. When invoked by a full path, the shell usually does not need to search for the program name through the `PATH` list as it does when typing just `git`.

## 6. How to inspect PATH in Bash

In Bash on Unix-like systems, you can inspect the current value:

```bash
printf 'PATH=%s\n' "$PATH"
```

This is a read-only observation operation and does not modify the environment. Avoid `echo $PATH` when you want to preserve exact display of the variable's value, because unquoted expansion can be affected by shell rules and how `echo` interprets arguments.

If you want to view each entry on its own line to inspect `:` placement, you can use the following **Bash** snippet. It preserves leading, middle, and trailing empty entries:

```bash
path_rest="${PATH-}"
index=0

while :; do
    entry="${path_rest%%:*}"
    printf '%02d: <%s>\n' "$index" "$entry"

    if [[ "$path_rest" != *:* ]]; then
        break
    fi

    path_rest="${path_rest#*:}"
    ((index += 1))
done
```

For example, the input `/usr/local/bin:/usr/bin:/bin` is displayed as:

```text
00: </usr/local/bin>
01: </usr/bin>
02: </bin>
```

If there are two consecutive `:` characters or a leading/trailing `:`, the check displays an empty `<>` element. That is useful for spotting cases that could cause programs to be searched directly in the current working directory.

### 6.1. Finding the actual path Bash selects

```bash
# See how the shell identifies the git command.
command -v git

# See multiple resolution candidates (alias, function, builtin, file...) in Bash.
type -a git
```

Do not treat the output of `command -v` as absolute proof of every command lookup mechanism. Bash may match an alias, function, or builtin before using an external program path. After changing `PATH` in Bash, if you still see a previously remembered lookup result, consider the **command hash** mechanism and use `hash -r` where appropriate. You do not need to clear all caches or alter system-wide configuration just to test examples.

## 7. How to inspect PATH in PowerShell

PowerShell uses `$env:Path` (or `$env:PATH` in many environments) to read the environment variable. On Windows, spellings `Path`/`PATH` are generally handled case-insensitively in the Windows environment; on Linux/macOS, environment variable names are case-sensitive, so use `PATH` consistently.

```powershell
# Read-only, does not modify PATH.
Write-Output $env:PATH
```

PowerShell 7 runs on Windows, Linux, and macOS. Therefore, hardcoding `;` in every PowerShell script is incorrect if the script needs to run on Unix-like systems.

.NET provides an appropriate constant:

```powershell
$delimiter = [System.IO.Path]::PathSeparator
Write-Output "OS PATH list separator: [$delimiter]"
```

Expected values:

- On **Windows**: `;`.
- On **Linux/macOS** when using native .NET/PowerShell for that platform: `:`.

This constant reflects the **path-list convention of the operating system .NET is running on**. In hybrid environments like Git Bash invoking native Windows programs, verify specifically **which shell or process format** the `PATH` string belongs to before applying it.

### 7.1. Splitting PATH into entries in PowerShell

```powershell
$delimiter = [System.IO.Path]::PathSeparator
$pathText = [string]$env:PATH

# Split on the platform separator; preserve empty entries for diagnostics.
$entries = $pathText.Split([char[]]@($delimiter))

$index = 0
foreach ($entry in $entries) {
    '{0:D2}: <{1}>' -f $index, $entry
    $index++
}
```

This snippet uses the .NET string split method instead of hardcoding `-split ';'` or `-split ':'`. If you use PowerShell's `-split` operator, remember that its pattern parameter is a **regular expression**, so special characters generally need proper escaping.

### 7.2. Checking commands in PowerShell

```powershell
Get-Command git -All -ErrorAction SilentlyContinue
```

`Get-Command` can return cmdlets, functions, aliases, scripts, or external programs. On Windows, you can also consult `where.exe git` to find executables per the `where.exe` utility's rules. In PowerShell, be sure to write `where.exe` explicitly because `where` can be an alias for `Where-Object`; `where.exe` results do not always match every PowerShell resolution rule completely.

## 8. How to inspect PATH in CMD on Windows

In CMD, environment variables are referenced with `%NAME%`:

```bat
@echo off
echo %PATH%

rem Check a program path using the where.exe mechanism.
where git
```

In CMD, `;` separates `PATH` entries; `\` is commonly used inside each path. `where` is a helpful diagnostic tool for programs findable in a Windows context, though the path another application actually picks is also influenced by command resolution rules, extensions, working directory, and how the application spawns processes.

**CMD syntax differs from Bash and PowerShell:**

| Purpose | Bash on Unix-like | CMD on Windows | PowerShell |
| --- | --- | --- | --- |
| Print PATH value | `printf '%s\n' "$PATH"` | `echo %PATH%` | `$env:PATH` |
| Default separator | `:` | `;` | Depends on OS running PowerShell |
| See resolved Git command | `command -v git` | `where git` | `Get-Command git` |
| Environment variable in command syntax | `$PATH` | `%PATH%` | `$env:PATH` |
| Add directory for current session | `export PATH="/opt/tools/bin:$PATH"` | `set "PATH=C:\Tools;%PATH%"` | Assign `$env:PATH` with appropriate separator |

Do not use `%PATH%` in Bash or `$PATH` to read environment variables on Windows PowerShell with the same meaning as Bash.

## 9. How to add a directory to PATH without breaking the list

Syntactically, “adding a directory” means **concatenating an entry** and an **environment-appropriate separator**. Adding to the beginning of the list (*prepend*) versus the end (*append*) has different effects on program lookup priority.

### 9.1. Bash on Unix-like systems

If you want programs in `$HOME/.local/bin` to be found before same-named programs in later directories, you can **prepend** to `PATH`:

```bash
tool_dir="$HOME/.local/bin"

if [[ -d "$tool_dir" ]]; then
    if [[ -n "${PATH-}" ]]; then
        export PATH="$tool_dir:$PATH"
    else
        export PATH="$tool_dir"
    fi
fi
```

The example checks that the directory exists before adding it; it requires no administrative privileges and modifies only **the current Bash session's environment**. If you want to preserve the priority order of existing tools, you can **append**:

```bash
tool_dir="$HOME/.local/bin"

if [[ -d "$tool_dir" ]]; then
    if [[ -n "${PATH-}" ]]; then
        export PATH="$PATH:$tool_dir"
    else
        export PATH="$tool_dir"
    fi
fi
```

**Why handle an empty `PATH`?** If you unconditionally concatenate `PATH="$tool_dir:$PATH"` when `PATH` is empty, the result ends with a `:`. In many Unix-like shells, an empty entry can denote the **current working directory**, causing lookup differences and security risks. The condition above avoids creating an unintended empty entry.

Before adding a path to `PATH`, know that the directory is trusted and what programs it contains. This pattern uses a user-controlled directory; that does not mean every user directory is safe inside a privileged process.

### 9.2. Cross-platform PowerShell

PowerShell can retrieve the separator from the running operating system:

```powershell
$toolDir = Join-Path $HOME 'tools'
$delimiter = [System.IO.Path]::PathSeparator

if (Test-Path -LiteralPath $toolDir -PathType Container) {
    if ([string]::IsNullOrEmpty($env:PATH)) {
        $env:PATH = $toolDir
    } else {
        $env:PATH = "$toolDir$delimiter$env:PATH"
    }
}
```

When running native PowerShell on Windows, the expression uses `;`; when running native PowerShell on Linux/macOS, it uses `:`. `Join-Path` constructs a directory path using the appropriate provider, while `PathSeparator` picks the **list** separator; these two functions are distinct.

This snippet modifies `PATH` for the current PowerShell process and can affect child processes launched afterward. It **does not permanently modify PATH** for all terminals or the whole system.

### 9.3. CMD on Windows

```bat
@echo off
rem Prepend C:\Tools to PATH only in the current CMD session.
set "PATH=C:\Tools;%PATH%"

rem Verify the value again.
echo %PATH%
```

The `set "PATH=..."` syntax wraps **the entire assignment** in quotes, helping avoid putting stray quotes and trailing spaces into the value. The example path should be verified as an existing, trusted directory before use. If `PATH` was empty or undefined, this fixed concatenation can create an empty component; scripts used in production environments should handle that case separately.

The `set` command changes variables only in the current CMD session. To modify stored environment settings for future sessions on Windows, use the appropriate environment configuration mechanism and understand User vs. Machine scope; do not mechanically run `setx PATH ...`, as issues can arise with length limits, variable expansion behavior, and not updating the current session.

## 10. Git Bash, Cygwin, MSYS2, and WSL: do not look only at the host OS

A single Windows machine can run multiple shell environments with different path conventions.

| Environment | Common PATH representation | Key points to note |
| --- | --- | --- |
| **CMD on Windows** | Windows directories, separated by `;`. | Uses drive paths `C:\...` and Windows command lookup. |
| **Windows PowerShell / PowerShell 7 on Windows** | Typically uses `;`. | `[IO.Path]::PathSeparator` returns the Windows separator. |
| **Git Bash (MSYS2) on Windows** | Inside the Bash session, typically Unix/MSYS2-style paths separated by `:`. | Has path/environment translation mechanisms when interoperating with Windows programs; do not equate all PATH strings between both sides. |
| **Cygwin Bash on Windows** | Typically uses POSIX conventions, `:` separator. | Has a Unix-like environment layer and its own translation rules. |
| **WSL (Linux inside Windows)** | `PATH` inside Linux typically uses `:` and Linux paths such as `/usr/bin`. | This is a Linux environment even though the host is Windows; importing Windows paths follows mount/translation rules. |
| **PowerShell 7 on Linux/macOS** | Uses `:` per Unix-like platform. | `;` is PowerShell statement-separator syntax, not the default `PATH` separator here. |

**Two questions to confirm:** **Inside which process/shell** are you reading `PATH`, and **which environment's convention** does that string use?

For example, a Git Bash session on Windows may display:

```bash
printf '%s\n' "$PATH"
```

The output might contain directories like `/usr/bin:/mingw64/bin:/c/Windows/System32`, using `:` in Bash's POSIX representation. Meanwhile, CMD running directly on Windows still uses `C:\...;C:\...`. Passing `PATH` between Git Bash and native Windows programs may involve environment translation; **never replace all `:` with `;` via naive string substitution**, as that would corrupt the `:` in Windows drive specifiers if present.

In WSL, a Windows directory may be mounted under `/mnt/c/...`, though the location and automatic inclusion of Windows PATH into WSL depend on configuration. A Bash script in WSL must process `PATH` using **Linux conventions**, not CMD conventions just because the physical machine runs Windows.

## 11. Writing cross-platform code: get the separator from the runtime

If you write programs that manipulate `PATH` directly, use runtime or library constants instead of guessing the separator from the terminal UI.

### Python: `os.pathsep` differs from `os.sep`

```python
import os

path_value = os.environ.get("PATH", "")

print("PATH list separator:", repr(os.pathsep))
print("Directory separator:", repr(os.sep))

entries = path_value.split(os.pathsep)
for index, entry in enumerate(entries):
    print(f"{index:02}: {entry!r}")
```

- `os.pathsep`: separator between **entries in a PATH list**, typically `:` on Unix-like systems and `;` on Windows.
- `os.sep`: separator between **directory path components**, typically `/` on Unix-like systems and `\` on Windows.

The two constants are not interchangeable.

If you use native Python on Windows to process a `PATH` string coming from a Git Bash session, `os.pathsep` reflects the environment where **Python is running**, not necessarily the specific string format Git Bash just provided. Verify the data source before applying it.

### PowerShell/.NET: `PathSeparator` and `DirectorySeparatorChar`

```powershell
Write-Output "PATH list delimiter: $([IO.Path]::PathSeparator)"
Write-Output "Directory delimiter: $([IO.Path]::DirectorySeparatorChar)"
```

- `[IO.Path]::PathSeparator` is for path lists per runtime convention.
- `[IO.Path]::DirectorySeparatorChar` is for components within a single path.
- `Join-Path` or library path functions are generally preferable to manually concatenating `\` and `/` in complex paths.

In Node.js JavaScript, the equivalent constants are `path.delimiter` (for PATH lists) and `path.sep` (for directory components). The overarching rule is to **identify the separator's role**, then use the right API for that purpose.

## 12. PATH order affects which command actually runs

Having the right separator is not enough to guarantee expected results. Directory **order** also matters.

Suppose two directories both contain a program `tool`:

```text
/opt/team-v1/bin/tool
/opt/team-v2/bin/tool
```

In Bash, if `PATH=/opt/team-v1/bin:/opt/team-v2/bin`, external program lookup for `tool` normally prioritizes `team-v1` first. Reversing those two entries can switch which program gets picked.

On Windows, command lookup rules also depend on CMD, PowerShell, extensions, working directory, and process launch APIs. A `tool.cmd` and `tool.exe` can be affected by `PATHEXT` and the execution context. Therefore, do not treat `PATH` as **the entirety of command lookup rules** for every program.

Inspect each environment:

```bash
# Bash: where the node command resolves in this session.
command -v node
type -a node
```

```powershell
# PowerShell: candidates named node in the session context.
Get-Command node -All -ErrorAction SilentlyContinue
```

After finding a candidate, you can check the program version with a read-only command such as `node --version` when Node.js is installed. If the program does not exist or PATH is misconfigured, the check commands may return no path.

## 13. Empty components in PATH: a small mistake that can be concerning

On many Unix-like shells and systems, an empty entry in `PATH` can be interpreted as the **current working directory**. For example:

```text
/usr/bin:/bin        -> two directories /usr/bin and /bin
:/usr/bin            -> an empty entry at the start, then /usr/bin
/usr/bin:            -> /usr/bin, then an empty entry
/usr/bin::/bin       -> /usr/bin, an empty entry, then /bin
```

Bash and corresponding command lookup mechanisms can treat those empty entries as a signal to check the current working directory. If the current directory contains a spoofed program with the same name, a command invoked by its simple name could inadvertently run an unintended program.

Therefore:

- Avoid producing extra `:` characters from string concatenation when `PATH` is empty.
- Avoid placing `.` or untrusted directories at the front of `PATH` for privileged processes.
- Never automatically put someone else's project directory at the front of `PATH` and then run administrative commands.
- For sensitive tasks, consider using an absolute path to a verified program or a strictly controlled `PATH` environment.

On Windows, rules for searching the current directory **are not identical to Bash**; CMD and certain Windows APIs may examine the current directory under their own rules. PowerShell, meanwhile, generally requires `.\tool.exe` when directly calling a program in the current directory if that directory is not part of the active search mechanism. Thus, **do not extrapolate Unix PATH empty-entry behavior onto Windows behavior** without checking tool documentation.

### 13.1. PATH can contain non-existent directories

A `PATH` entry pointing to a non-existent directory may be skipped or yield no commands there, depending on the program. This does not automatically invalidate the entire `PATH` variable. However, long lists containing many missing or duplicate directories make debugging harder and cause environment discrepancies.

When normalizing the list, do not blindly delete every duplicate based on simple string comparison: case-sensitivity rules, symlinks, access permissions, or relative paths differ across platforms. Check the impact on command lookup rules before editing shared configurations.

## 14. Scope of PATH changes and how configuration is persisted

A shell statement modifying `PATH` normally changes only the **current shell process environment** and new child processes that inherit that value.

- In **Bash**, `export PATH="..."` modifies the current Bash variable. If the command sits in a script run via `bash script.sh`, changes in the child Bash do not propagate back to the parent Bash. To affect the current Bash session from a **trusted** script, you can use `source`, while understanding that every command in the script executes with the session's permissions.
- In **PowerShell**, `$env:PATH = ...` modifies the environment of the current PowerShell process. Calling `pwsh -File script.ps1` spawns a new PowerShell process whose changes do not alter the parent process.
- In **CMD**, `set "PATH=..."` modifies the current CMD session; `cmd /c ...` creates a new CMD session whose changes do not return to the parent.

To configure **future sessions**, each OS and shell has its own mechanism, such as Bash/Zsh startup configuration files, Windows User/System environment settings, session managers, or how CI/CD passes variables between jobs. Editing a configuration file does not automatically alter the environment of every currently running process.

Do not add permanent `PATH` modifications just to test an example in a lesson. Before altering shared configuration, record the original value and verify where changes will take effect.

## 15. Diagnosing errors caused by PATH separators

A common situation is running `tool --version` and receiving “command not found” in Bash or “not recognized” in CMD.

Check systematically:

1. **Identify the shell and environment:** Bash on Linux/WSL/Git Bash, CMD, or PowerShell? Do not guess solely from the terminal application name.
2. **Read `PATH` from the exact failing process:** `printf '%s\n' "$PATH"` in Bash, `echo %PATH%` in CMD, `$env:PATH` in PowerShell.
3. **Verify the separator for the context:** `:` for Unix-style PATH, `;` for native Windows PATH. The `:` in `C:` is not an entry separator.
4. **Split the list and inspect each directory:** are there repeated separators, empty entries, non-existent paths, stray quotes, or extra whitespace?
5. **Determine where the program actually lives:** check the exact directory holding the executable, not just the parent project directory. A tool may live in `bin` inside its installation folder.
6. **Check command lookup order:** is another version of the same program earlier in `PATH`? Check with `type -a` or `Get-Command -All` where appropriate.
7. **Check syntax and execute permissions:** on Unix-like systems, the file may lack execute permission; on Windows, file extensions and script execution policies can apply.
8. **Check update scope:** was `PATH` changed inside a script/child process while you tested the command from the parent terminal? Has a new session picked up the configuration?
9. **Read stderr and exit codes:** do not assume every command invocation failure is a `PATH` error; the program may exist yet fail on its own when running.

### Quick diagnostic example in Bash

```bash
printf 'PATH=%s\n' "$PATH"
type -a git
git --version
```

If `type -a git` reports command not found, check the Git installation and existing directories. `git --version` is only useful once the program is actually found.

### Quick diagnostic example in PowerShell

```powershell
Write-Output "PATH list separator: $([IO.Path]::PathSeparator)"
Get-Command git -All -ErrorAction SilentlyContinue
```

If the output does not include Git, inspect the installation and environment of that PowerShell session rather than immediately assigning an unverified path to `PATH`.

## 16. Common mistakes

| Mistake | Possible consequence | How to handle |
| --- | --- | --- |
| Splitting Windows `PATH` by `:` | `C:\Tools` gets cut into broken pieces. | Use `;` in native Windows environments. |
| Splitting Linux `PATH` by `;` | Multiple directories get merged into one string. | Use `:` in Unix-like environments. |
| Confusing `/` or `\` with PATH entry separators | Cannot distinguish one directory from multiple directories. | Split the list using the platform's own separator. |
| Adding extra `:` or `;` when PATH is empty | May create empty entries; behavior varies by environment. | Check the current value before concatenating. |
| Storing literal quotes around each directory inside PATH | Some tools fail to resolve entries as expected. | Quote the **assignment command** properly for the shell; store path strings per convention. |
| Using `;` for PowerShell running on Linux | `PATH` violates Unix convention. | Use `[IO.Path]::PathSeparator` or appropriate runtime API. |
| Seeing Windows and always using `;` in Git Bash/WSL | The internal Unix-like environment's `PATH` format differs from native Windows. | Confirm the convention of the process actually consuming `PATH`. |
| Placing an untrusted directory at the front of PATH | May execute the wrong same-named program. | Check directories, order, and use absolute paths when needed. |
| Editing PATH in child Bash and expecting parent Bash to change | Parent terminal keeps the old environment. | Edit the right process or use the proper session config mechanism. |
| Using `where` in PowerShell without specifying `.exe` | May invoke the `Where-Object` alias. | Use `where.exe` when intending to run the Windows tool. |

## 17. Real-world scenario: a tool works in CMD but is missing in WSL

A development team installs a program at `C:\DevTools\bin`, adds this directory to Windows `PATH`, and verifies it successfully from CMD:

```bat
where tool
```

Then they open WSL and enter:

```bash
command -v tool
```

The second command may fail to find the program because it checks a **Linux environment** with a different `PATH`, even though both run on the same computer. Even if WSL is configured to import part of the Windows PATH, the path may appear in Linux form as `/mnt/c/DevTools/bin`; whether a Windows program can actually run still depends on WSL integration settings and program type.

Reasonable troubleshooting steps:

- Determine whether the program belongs to Windows or Linux; a Windows tool does not automatically become a Linux executable just because a directory is added to `PATH`.
- Inspect `PATH` and its separator **inside WSL**, rather than copying `C:\DevTools\bin;...` directly from CMD.
- Use proper integration mechanisms and paths to run Windows programs from WSL when supported by the platform; or install a native Linux version if that is what the project needs.
- Verify the actual command, exit code, and tool version before putting it into automation scripts.

This scenario shows that the separator is part of the **execution environment**, not merely a property of the hardware.

## 18. Self-check exercises

### Exercise 1 — Identify the separator

Given two strings:

```text
A = /opt/acme/bin:/usr/local/bin:/usr/bin
B = C:\Acme\bin;D:\SDK\bin;C:\Windows\System32
```

**Question:** Which string uses the Unix-like PATH format and which uses the native Windows format? How many entries does each string have?

**Suggested answer:** `A` uses `:`, `B` uses `;`; both have three entries.

### Exercise 2 — Why can you not `split(':')` on a Windows PATH?

```text
C:\Tools;D:\Apps\bin
```

**Question:** Where does splitting on `:` go wrong?

**Suggested answer:** The two `:` characters belong to the drive prefixes `C:` and `D:`. The correct separator between the two `PATH` entries is `;`.

### Exercise 3 — Two kinds of separators

**Question:** In the path `C:\Program Files\App\bin`, does `\` serve the same role as `;` between two `PATH` entries?

**Suggested answer:** No. `\` divides components of **one path**; `;` divides a **list of multiple paths** on Windows.

### Exercise 4 — Detecting empty entries

```text
PATH=/usr/bin::/bin:
```

**Question:** How many entries are there when split on `:`, and why does this deserve attention?

**Suggested answer:** There are four entries: `/usr/bin`, an empty entry, `/bin`, and a trailing empty entry. In many Unix-like environments, an empty entry can cause the current working directory to be searched during program lookup.

### Exercise 5 — Cross-platform PowerShell

A PowerShell script needs to add a `tools` directory to `PATH` and run on both Windows and Linux.

**Question:** Should you hardcode `;` or use `[IO.Path]::PathSeparator`? Why?

**Suggested answer:** Use `[IO.Path]::PathSeparator` when handling PATH according to the OS conventions where PowerShell/.NET is running. It returns `;` on Windows and `:` on Unix-like systems; you should also handle an empty `PATH` value and validate the directory before adding it.

### Exercise 6 — Spaces in directory names

```text
C:\Program Files\Demo\bin;C:\Windows\System32
```

**Question:** Does the space in `Program Files` turn the list into three entries?

**Suggested answer:** No. Windows lists are separated by `;`, so this is still two entries. When constructing commands, quote properly for CMD or PowerShell to preserve paths containing spaces.

### Exercise 7 — Bash and Git Bash

**Question:** Why, when using Git Bash on Windows, should you not take CMD's `PATH` as-is and split it by `:`?

**Suggested answer:** Git Bash can use a POSIX representation with `:` inside the shell and translate paths when interacting with Windows programs. Native Windows `PATH` uses `;` and contains drive prefixes `C:`, `D:`. Identify the format of the specific string being processed instead of mechanically swapping separators.

### Exercise 8 — Troubleshooting scenario

You add `/opt/team/bin` to `PATH` with `export PATH="/opt/team/bin:$PATH"` inside `setup.sh`, then run `bash setup.sh`. Back in interactive Bash, `command -v tool` still reports not found.

**Question:** Is it guaranteed that the separator is wrong?

**Suggested answer:** Not necessarily. `:` is right on Unix-like systems, but the `export` command ran in the **child Bash** spawned by `bash setup.sh`. The parent Bash's `PATH` was not automatically updated. Check process scope and how the script was executed before changing the separator.

## 19. Takeaways

- **PATH is a list of directories for finding programs.** On Unix-like systems, entries are typically separated by **`:`**; on native Windows, by **`;`**.
- **The list separator is not the directory separator:** `/` and `\` belong to the structure of each individual path, while `:`/`;` separate multiple `PATH` entries.
- **Identify which environment uses the PATH string:** Windows can run CMD, PowerShell, Git Bash, and WSL with different representations.
- **Use purpose-built APIs in cross-platform code:** `os.pathsep`, `[IO.Path]::PathSeparator`, or equivalent constants, while considering the data source if strings cross hybrid environments.
- **Be careful when concatenating PATH:** check the current value, avoid empty entries, untrusted directories, unnecessary duplicates, and wrong process scopes; use `command -v`, `type -a`, `Get-Command`, or `where.exe` to verify which program is actually found.

Mastering `PATH` separators helps you configure command search paths accurately, handle quoting and environment variables properly per shell, and write scripts that can be verified and operated reliably on both Unix and Windows.
