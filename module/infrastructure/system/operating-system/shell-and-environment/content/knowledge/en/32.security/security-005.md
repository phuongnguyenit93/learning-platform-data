# Risks from PATH, Current Directory, and Startup Files

A CI job invokes `report-tool` to generate a report. On the author's laptop, that command resolves to `/usr/local/bin/report-tool`. When the job runs inside a workspace checked out from an untrusted branch, `PATH` happens to have `.` at the front. The workspace contains an executable file also named `report-tool`. The script never uses `eval` and quotes data paths properly, yet the system can still **run the wrong program** before ever touching the data.

In another example, `git status` points to the right executable, yet earlier the shell session loaded a `.bashrc` or PowerShell profile containing unauthorized edits. Commands in startup files run **when the shell starts**, without the user actively invoking that file. This is a different risk class from command injection, yet they share a common trait: **the execution environment's trust boundary expanded outside the operator's control**.

This lesson belongs to the **Security** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Building on knowledge of shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and scripts, we analyze how `PATH`, the current working directory (CWD), and startup files can introduce untrusted code into seemingly safe workflows. The material compares Bash/POSIX shells, PowerShell, CMD, Windows, Linux, macOS, WSL, containers, and CI.

> **Practical rule:** dangerous examples are marked **DO NOT RUN**. Inspect only environments and files you own; never change machine-wide `PATH`, never modify someone else's profile/registry, never run scripts from untrusted repositories with high privileges, and never disable security controls just to make one command work.

## 1. Threat Model: Who Controls What?

Before picking a defense, identify which sources can be altered.

```mermaid
flowchart TD
    A["Job / user invokes command name"] --> B["Shell or API resolves program"]
    C["PATH and search order"] --> B
    D["CWD / execution location"] --> B
    E["Alias, function, module, extension"] --> B
    B --> F["Actual executable launched"]
    G["Startup files, profiles, environment"] --> H["Shell starts up"]
    H --> A
    I["Untrusted data and inputs"] --> J["Parser / target program"]
    F --> J
```

An actor **does not need to edit the main script** if they control:

- A directory placed ahead of standard tool directories in `PATH`.
- The task's working directory.
- An executable or script invoked without a path.
- Profile/startup files automatically loaded by the shell.
- Environment variables causing shells, language runtimes, or dynamic loaders to load code.
- A module path, shell function, or alias shadowing native applications.
- A directory containing binaries or shared libraries searched by the program.

### 1.1. Distinct Risk Categories

| Risk | Example | Control point |
| --- | --- | --- |
| **Executable/path hijacking** | `tool` resolves to a fake file in an untrusted directory. | Search order, absolute paths, directory permissions. |
| **Current-directory hijacking** | Tool searches CWD for executables or `.` is in `PATH`. | Job CWD, lookup rules, input directories. |
| **Startup/profile injection** | `.bashrc`/PowerShell profile altered and executed at shell launch. | Who can edit profiles, when shells read them, `NoProfile` mode. |
| **Function/alias shadowing** | `git` becomes a shell function or alias. | Command resolution and clean bootstrap. |
| **Module/import hijacking** | Wrong module loaded from `PSModulePath`, `PYTHONPATH`, or other import paths. | Module search paths, versions, provenance. |
| **Library loading/sideloading** | Process loads a fake DLL/shared library from an untrusted location. | Loader search, dependency pinning, safe loading APIs. |
| **Argument/command injection** | Data concatenated into a shell command string. | Data/code boundary, quoting, `argv`, and option parsing. |
| **Secret exposure** | Fake tool receives full environment/credentials. | Privileges, log output, secret scope, executable trust. |

**Note:** path hijacking and command injection can occur independently. Proper quoting prevents many parser bugs, yet **does not verify the binary** you invoke is genuine.

## 2. `PATH` Is a Directory List, Not a Safety Certificate

`PATH` is an environment variable used by shells and some runtimes when locating executables invoked without an explicit path.

Logical example:

```text
PATH=/home/service/bin:/usr/local/bin:/usr/bin:/bin
Command: report-tool
```

When `PATH` lookup applies, a matching file named `report-tool` in `/home/service/bin` can be selected ahead of the same-named file in `/usr/bin`.

### 2.1. Order Determines the Outcome

Suppose:

```text
PATH=/workspace/tools:/usr/bin:/bin

/workspace/tools/report-tool     (modifiable by others)
/usr/bin/report-tool             (administrator-supplied)
```

If the shell uses standard `PATH` lookup and the file in `/workspace/tools` meets execution criteria, **the first match can be invoked**. When the job has access to secrets or servers, whoever controls that file gains execution privileges matching the calling process.

### 2.2. `PATH` Has Multiple Layers of Ownership

`PATH` can originate from:

- Shell startup/profiles.
- Login managers, systemd, launchd, Windows User/Machine environments.
- Schedulers, CI runners, IDEs, or terminals.
- Parent processes passing environments when spawning.
- Virtual environments, language tool managers, package managers.
- A script appending/prepending paths with `export PATH=...` or `$env:PATH=...`.

**Never inspect just one profile file** and assume you know where `PATH` came from: the running process's value may be assembled across multiple layers.

### 2.3. Separators Differ by OS

| OS | Typical directory separator in `PATH` | Example |
| --- | --- | --- |
| Linux/macOS | `:` | `/usr/local/bin:/usr/bin:/bin` |
| Windows | `;` | `C:\Tools;C:\Windows\System32` |

A `PATH` value is **path-list data**, not a command string; never concatenate filenames onto `PATH` to run programs. In cross-platform PowerShell, you can read `[IO.Path]::PathSeparator`.

## 3. Command Name Resolution Depends on the Shell

A bare command such as `git` can resolve through multiple layers:

```text
Command name: git
   |
   +-- alias?
   +-- function?
   +-- cmdlet/builtin?
   +-- recognized script?
   +-- native application found via PATH and OS rules?
```

**Never apply one single precedence table across Bash, zsh, PowerShell, and CMD.** Exact order also depends on version, shell mode, hash caches, and how the program was invoked.

### 3.1. Bash: In-Shell Commands and Executable Files

In Bash, a command name can resolve to an alias during parsing, a function, a builtin, or an executable found via `PATH`. The shell can also cache previously resolved executable locations in its **hash table**.

Read-only inspection commands:

```bash
type -a git
command -v git
```

`command -v` can report a function/alias/builtin per shell rules rather than necessarily a binary path. In Bash, `type -P git` specifically queries executable paths when needed, yet the result **still does not prove the file is trustworthy**.

### 3.2. PowerShell: Aliases, Functions, Cmdlets, Scripts, Applications

In PowerShell:

```powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command ls -All
Get-Command curl -All -ErrorAction SilentlyContinue
```

PowerShell has layered command resolution; `ls` is commonly an alias for `Get-ChildItem`, not necessarily GNU/BSD `ls`. `where` is commonly an alias for `Where-Object`, distinct from Windows `where.exe`.

### 3.3. CMD: Builtins and Executables

CMD has built-in commands plus external executable lookup following Windows/CMD semantics and extension rules. `where.exe` is a utility for listing candidates; **it does not simulate everything CMD does in every case**.

Read-only example in CMD:

```bat
where.exe git
echo %PATH%
echo %PATHEXT%
```

Results are evidence only at the **time of observation**, not an immutable guarantee for the future.

## 4. `.` in `PATH`: An Explicit Risk on Unix-Like Systems

In many POSIX/Bash shells, `PATH` can contain the current directory:

```text
PATH=.:/usr/bin:/bin
```

or an empty component:

```text
PATH=:/usr/bin:/bin
PATH=/usr/bin::/bin
PATH=/usr/bin:/bin:
```

Under common POSIX/Unix semantics, **empty components** and `.` can cause command lookup to search the **current working directory**. Verify your specific shell/runtime if `PATH` is normalized differently.

### 4.1. Why Is Leading `.` in `PATH` Especially Dangerous?

You `cd` into a repository supplied by someone else and run `build`:

```text
Working directory: /workspace/untrusted-repo
PATH: .:/usr/local/bin:/usr/bin:/bin

./build            (unknown provenance)
 /usr/bin/build    (admin-provided tool)
```

If `build` is found in `.` first, the shell can run the file inside the repository. This **shifts the trust boundary on every `cd`**.

### 4.2. Trailing `.` in `PATH` Also Needs Evaluation

Placing `.` at the end of `PATH` reduces shadowing when a standard tool already exists earlier, yet if **no standard tool exists** (or a typo occurs), the shell can still execute a same-named file in CWD.

For automation handling multi-source data/repositories, generally **omit `.` and empty components from `PATH`**.

### 4.3. Do Not Equate `PATH=.` with Running `./tool`

- `tool`: asks the shell to resolve a name under lookup rules.
- `./tool`: **explicitly** runs a file from CWD.

`./tool` makes sense when you have verified that specific repository/script is trusted and intend to run that file. It is unsafe if CWD comes from untrusted data.

## 5. CWD Is an Execution Context, Not a Safe Default Zone

The **current working directory** affects far more than `PATH` lookup:

- Relative paths for input/output files.
- Loading configurations by relative name.
- Scripts calling `./helper` or `source ./env.sh`.
- Runtimes/languages searching for modules, plugins, or libraries under their rules.
- Tools auto-discovering configs in CWD or parent directories.
- Operations writing logs, caches, or build artifacts.

A job that changes CWD into an upload, checkout, or extracted-archive folder can inadvertently widen which code/config executes.

### 5.1. Shell Scripts Do Not Automatically Run from the Script's Directory

In Bash:

```bash
pwd
printf 'SCRIPT_ARG0=%s\n' "$0"
```

`pwd` is the shell's CWD; `$0` reflects the shell/script name per invocation; neither **defaults to matching the script's directory**.

In PowerShell:

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` generally gives the script file's directory inside script execution, while `Get-Location` gives the current location. In interactive sessions, `$PSScriptRoot` may not be populated as it is when running from a file.

### 5.2. Set CWD Intentionally

For tasks processing untrusted data:

1. Choose a **system-provisioned** working directory with proper permissions.
2. Use absolute paths for critical binaries and config files.
3. Read data files from a dedicated directory without executing binaries inside it.
4. Never `source`/dot-source user-uploaded files.
5. Keep process write permissions as narrow as necessary.

Even with a clean `PATH`, calling `./helper` inside an untrusted CWD still executes someone else's code.

## 6. Windows: CMD Commonly Searches Current Directory When Resolving Commands

On Windows, CMD's external command lookup is influenced by command name, extensions, current directory, `PATH`, and system settings.

**Unlike PowerShell:** in standard CMD configurations, a bare command can be resolved in the **current directory** ahead of `PATH` directories. Never copy the assumption "my `PATH` has no `.`, so CWD is safe" from Bash to CMD.

### 6.1. Hypothetical Example

```text
Current directory: C:\Work\Untrusted
PATH: C:\Windows\System32;C:\TrustedTools

C:\Work\Untrusted\analyze.cmd
C:\TrustedTools\analyze.exe
```

Running `analyze` without an extension depends on CMD search rules and `PATHEXT`. A script/command in CWD can take precedence in certain configurations.

**Never run `analyze` inside an untrusted directory** unless you know the true target.

### 6.2. `NoDefaultCurrentDirectoryInExePath` Has Limits

Windows provides `NoDefaultCurrentDirectoryInExePath` affecting some executable searches through Windows APIs. However:

- It is not a guarantee for **every** program, shell, shortcut, file association, or loader.
- APIs and Windows versions can search in different orders.
- Programs can select CWD themselves or receive different paths.
- Setting one environment variable does not replace directory/lookup controls.

Stronger defense uses **full executable paths from trusted origins** plus a controlled working directory, without treating an environment variable as a sandbox.

## 7. Windows `PATHEXT` and Extensionless Command Names

Windows/CMD uses `PATHEXT` to select executable/script extensions when a user types a command without an extension.

A typical configuration may contain:

```text
.COM;.EXE;.BAT;.CMD
```

Order and contents can be altered per process/launcher. `PATHEXT` is not a trust list; prepending another script extension can alter command selection.

### 7.1. Why Check Both Name and Extension?

If you type `build`, there might exist:

```text
build.exe
build.cmd
build.bat
```

and selection follows shell/OS config rules. `build.cmd` introduces a **separate CMD parsing layer**, unlike calling `.exe` directly; `%`, `!`, `&`, `|`, and quoting may be re-processed.

When a specific binary is required, avoid relying on bare extensionless names, especially in high-privilege scripts.

### 7.2. Read-Only CMD Environment Inspection

```bat
echo %CD%
echo %PATH%
echo %PATHEXT%
where.exe build
```

`where.exe build` is diagnostic; it does not prove every Windows API consumer selects the exact same candidate in the exact same order.

## 8. PowerShell Does Not Run Files in CWD by Bare Name by Default

In PowerShell, an executable/script sitting in CWD usually must be invoked explicitly with a relative or absolute path:

```powershell
# Only when the file belongs to your trusted workspace:
# & '.\my-tool.exe'
# & './my-script.ps1'
```

This reduces one class of accidental CWD lookups compared to CMD, yet **does not make the working directory safe**.

### 8.1. Ways It Can Still Be Affected

- The author explicitly invokes `.\tool.exe` from an untrusted CWD.
- `PATH` includes CWD or a repository path.
- An alias/function shadows the application name.
- A profile loads modules from an untrusted directory.
- `Import-Module` or dot-sourcing targets an untrusted path.
- A native executable launched from PowerShell **searches for DLLs/plugins/configs itself** under its own rules.

### 8.2. Viewing All Command Candidates

```powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition

Get-Command git -CommandType Application -All |
    Select-Object Name, Source
```

This is **observation**, not a full security audit. The name `git` can still have aliases/functions/wrappers; the path returned at query time does not verify write permissions or file integrity.

## 9. `where`, `which`, `command -v`, `type`, and Cache: Pick the Right Tool

These tools have similar goals yet distinct semantics.

| Environment | Reference command | Caveat |
| --- | --- | --- |
| Bash | `type -a name` | Shows aliases/functions/builtins and paths per Bash resolution. |
| Bash/POSIX shell | `command -v name` | May return a function/builtin name, not just a binary. |
| Bash | `type -P name` | Focuses on executable pathnames; Bash-specific. |
| Linux/macOS | `which name` if present | External utility; may not understand shell aliases/functions. |
| PowerShell | `Get-Command name -All` | Includes multiple command types; filter for `Application`. |
| CMD | `where.exe name` | Lists candidates; does not model all shell/API precedence. |
| Windows PowerShell | `where.exe name` | Avoid the `where` alias for `Where-Object`. |

### 9.1. Bash Can Cache Command Paths

Bash uses a **hash table** to avoid re-searching `PATH` for certain commands. When `PATH` or files change, diagnostics may inspect/clear the current shell's cache:

```bash
hash
# Bash-only: clear command cache in session only if truly needed for diagnostics.
# hash -r
```

`hash -r` does not fix executables on disk or sanitize untrusted directories. It only resets the shell's lookup cache. If `PATH` still points to a compromised directory, the next lookup can still pick a fake file.

### 9.2. Shell Resolution Differs from Native Process APIs

`Get-Command`, `type`, and `which` do not fully emulate `execve`, `CreateProcessW`, `SearchPathW`, or OS loaders. When investigating how a program launches children, inspect the **launcher's actual API and arguments**, not just `which` on a dev machine.

## 10. PATH Hijacking Without a Dot or Command Injection

A common misconception: "There is no `.` in `PATH` and filenames are quoted, so we're safe."

Suppose:

```text
PATH=/workspace/bin:/usr/bin
```

`/workspace/bin` is created by pipeline checkout and writable from an untrusted branch. Placing a same-named executable inside it suffices to replace the standard tool, even though `PATH` has no `.`.

### 10.1. Quoting Does Not Prove Executable Identity

```bash
"$tool" "$input"
```

Quoting `$tool` prevents word splitting/globbing when the shell parses the line. Yet if `tool` holds the path to a fake binary, the shell happily executes **that exact fake path**.

Similarly:

```powershell
& $tool $input
```

The call operator `&` does not verify the trust of `$tool`.

### 10.2. Absolute Paths Help, Yet Are Not a Silver Bullet

Using:

```text
/usr/bin/some-tool
C:\Windows\System32\some-tool.exe
```

avoids `PATH` lookups, yet you must still verify:

- Has the real file been swapped?
- Are any parent directories writable by untrusted users?
- Are symlinks/reparse points redirecting it?
- Does the tool load plugins/DLLs/configs from elsewhere?
- Are there OS/architecture/installation path differences?
- Is there a **race** between check and execution?

Never treat a string starting with `/usr/bin` or `C:\Windows` as proof the file is verified.

## 11. Permissions of Each `PATH` Directory Define the Trust Boundary

A "clean-looking" `PATH` is still dangerous if any early entry has overly broad write permissions.

### 11.1. Unix/Linux/macOS: Who Can Replace Files?

Read-only inspection example on directories you are permitted to view:

```bash
printf 'PATH=%s\n' "$PATH"
ls -ld /usr/bin /usr/local/bin
```

`ls -ld` on chosen absolute paths is a common Unix-like inspection pattern. Mode/owner output is only a snapshot; also inspect ACLs, mount options, symlinks, and namespaces.

To audit a specific path, check **every parent directory** that could allow renaming/replacing entries, not only the executable's own mode.

### 11.2. Windows: DACLs and Reparse Points

On NTFS, ownership, DACL/ACEs, and inherited permissions govern who can replace files or edit directories. A program sitting in `C:\TrustedTools` whose directory lets ordinary user groups create or replace files can still be hijacked.

**Never fix ACL errors by granting Everyone Full Control** just to clear an Access Denied error.

### 11.3. Path Lookup and Execute Permission

A file with the execute bit on Linux is not automatically trusted; it merely satisfies one OS launch condition. Conversely, a file without the execute bit can still be loaded as data/script by an explicitly invoked interpreter under matching semantics.

Distinguish **can run** from **should run**.

## 12. Symlinks, Junctions, and Races When Checking Executables

A program checks:

```text
resolve /trusted/bin/tool
check owner/signature
...
execute /trusted/bin/tool
```

Between check and execution, an attacker with directory or link control can swap the entry on the filesystem. This is **TOCTOU**.

### 12.1. Why Checking Path Strings Is Insufficient

- `/trusted/bin/tool` can be a symlink pointing outside.
- A parent directory can be a symlink/junction/reparse point.
- A bind mount/volume can change underlying contents.
- A binary can be overwritten in-place if permissions allow.
- Container/CI setups can stack differing overlay layers.

### 12.2. Mitigations by Rigor Level

- Use filesystem directories owned by admin/service accounts with restricted write permissions.
- Never allow untrusted users to modify executables or parent directories.
- Pin dependency hashes/signatures/package sources where required.
- Use code signing/integrity checks and safe file-opening APIs in sensitive systems.
- On some Unix APIs, file descriptors can narrow the check/execute window, though exact behavior depends on OS and interpreter semantics.
- Reduce process privileges in case an executable is swapped.
- Never build a "trusted executable validator" out of `Test-Path` or `stat` followed by sleep.

No simple shell one-liner eliminates races if the target remains modifiable by an attacker.

## 13. Startup Files Are Code Executed at Sensitive Moments

When a shell starts, it may read specific configuration files and **execute their contents as shell code**.

This differs from a purely data configuration file. A single line in a profile can:

- Set or alter `PATH`.
- Declare aliases/functions shadowing commands.
- Launch executables immediately.
- Load another file via `source`, `.`, or dot-sourcing.
- Alter the environment of every child process.
- Add plugin/module paths.
- Print to stdout/stderr, breaking automation protocols.
- Access credentials available to the shell process.

Consequently, **who can edit startup files** is part of the threat model of any account running jobs.

### 13.1. Do Not Trust "The User Hasn't Typed Anything Yet"

A freshly opened terminal or a shell spawned by another script may already have loaded startup files. Code can run **before a prompt ever appears**.

For automation, ask: **which shell does the launcher invoke, is it interactive/login, which startup files are read, and which environment is inherited?**

## 14. Bash Startup Files: Login, Interactive, and Non-Interactive

Bash does not read the same files on every launch. Common cases:

| Bash mode | Files typically read under matching conditions |
| --- | --- |
| Login shell | `/etc/profile` and one of `~/.bash_profile`, `~/.bash_login`, `~/.profile` per Bash order/rules. |
| Interactive non-login shell | `~/.bashrc` and sometimes system config depending on distro. |
| Non-interactive Bash script | Usually skips `.bashrc` by default; may read the file named by **`BASH_ENV`**. |
| `bash --noprofile` | Skips login startup files per option behavior. |
| `bash --norc` | Skips `.bashrc` for interactive shells per option behavior. |

Details vary when Bash is invoked as `sh`, via SSH/rsh daemons, in POSIX mode, or with distro integration; verify **your exact version and invocation**.

### 14.1. `.bash_profile` Often Sources `.bashrc`

A common pattern:

```bash
# Structural illustration only; do not edit/create blindly.
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

If the login file sources `.bashrc`, `.bashrc` contents execute in login sessions even though Bash checked the login file first. An attacker-modified `.bashrc` becomes an **execution path across associated logins**.

### 14.2. Startup Files in `/etc` Have Broader Scope

System-level files like `/etc/profile` or distro configs affect many accounts. A script that elevates privileges to edit them impacts all future shell sessions.

Never experiment by editing system-wide startup files on shared machines.

## 15. `BASH_ENV`: An Environment Variable Causing Non-Interactive Scripts to Load Code

In certain non-interactive Bash modes, if `BASH_ENV` is set, Bash can **expand its value and read the pointed file** at startup. This matters because many CI systems run `bash -c` or `bash script.sh`.

A seemingly harmless environment variable can swap **the script executed ahead of the main job code**.

### 15.1. Hypothetical Scenario

```text
Parent environment:
    BASH_ENV=/workspace/untrusted/setup.sh

Launcher:
    bash -c 'run-safe-command'
```

In matching non-interactive Bash contexts, `setup.sh` can be loaded before the main command. If the workspace is untrusted, a job holding secrets can run code from it.

**Never create and point `BASH_ENV` at an unknown file to test inside CI holding credentials.**

### 15.2. `--noprofile --norc` Does Not Replace Environment Control

Those two options govern login profiles and `.bashrc`; they **should not be treated as a universal guarantee that every non-interactive mode ignores `BASH_ENV`**.

A launcher wanting a clean environment must verify:

- Is it truly running Bash or another shell?
- Does the parent environment contain `BASH_ENV`?
- Can that variable be stripped/controlled before starting the child?
- Is there a safe way to load configs from a verified origin?

Do not repeat "running `bash --noprofile --norc` is a sandbox".

## 16. POSIX Shell `ENV` and zsh Startup

Shells follow distinct rules:

- POSIX-compatible interactive shells can use `ENV` to locate a startup file under shell rules.
- Bash invoked as `sh`, or in POSIX mode, differs in startup details from invoking `bash`.
- zsh uses files such as `.zshenv`, `.zprofile`, `.zshrc`, `.zlogin` in corresponding modes.
- zsh uses `ZDOTDIR` to select user startup file locations per configuration.

### 16.1. `.zshenv` Demands Special Attention

zsh typically reads `.zshenv` across many modes, including non-interactive invocations under zsh rules. Placing heavy logic, diagnostic output, or untrusted code here affects **every matching zsh invocation**.

Do not assume zsh reads `.bashrc` or `BASH_ENV` like Bash. macOS uses zsh as the default interactive login shell, yet a script with `#!/bin/sh` does not automatically become zsh.

### 16.2. Never Blindly "Source Every Profile"

An anti-pattern to get a desired `PATH`:

```sh
# DO NOT apply arbitrarily:
# . ~/.profile
# . ~/.bashrc
# . ~/.zshenv
```

A file authored for a **specific shell and mode** may execute inappropriate commands or rely on interactive variables. Dot-sourcing it from a high-privilege script pulls another account/branch's code into the same process.

Instead of sourcing everything, **configure the required environment variables explicitly in the job launcher**.

## 17. PowerShell Profiles: Four Scopes and Multiple Hosts

PowerShell defines profile files by combination:

- All Users / Current Host.
- All Users / All Hosts.
- Current User / Current Host.
- Current User / All Hosts.

Inspect real paths in a session:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
```

Exact names/paths depend on **PowerShell edition, version, OS, and host**; Windows PowerShell 5.1 and PowerShell 7+ may use different directories.

### 17.1. Profiles Are Code, Not Just Preferences

In a profile, a user can define:

```powershell
# Illustrative only; DO NOT edit real profiles.
# function git { 'shadowed command' }
# Set-Alias deploy Invoke-SomethingElse
```

A function/alias can shadow `git` or `deploy` when scripts call bare names in that scope. Profiles can also run executables or import modules before you ever see a prompt.

### 17.2. `pwsh -NoProfile` Removes One Source of Variance

An automation launcher can invoke:

```powershell
# Illustration once pwsh and script are verified:
# pwsh -NoProfile -NonInteractive -File ./job.ps1
```

`-NoProfile` skips loading **PowerShell profile scripts** per host mechanics. Yet it **does not**:

- Clear variables inherited from the parent.
- Protect `PATH` from untrusted directories.
- Stop the script from calling `Import-Module` or dot-sourcing unknown files.
- Turn the process into a sandbox.
- Replace Windows execution policy or permissions.
- Undo startup/configs of other shells that ran earlier.

### 17.3. Windows PowerShell 5.1 Differs from PowerShell 7

Executables:

```text
powershell.exe   Windows PowerShell 5.1
pwsh.exe         PowerShell 7+ on Windows
pwsh             PowerShell 7+ on Linux/macOS
```

A Scheduled Task calling `powershell.exe` does not automatically switch to PowerShell 7 merely because PowerShell 7 is installed. Verify the executable path, host args, and `$PSVersionTable`.

## 18. PowerShell Dot-Sourcing and Module Loading

In PowerShell, a leading dot before a script path **dot-sources** the script into the current scope:

```powershell
# Syntax illustration only with trusted files:
# . ./helpers.ps1
```

Dot-sourcing differs from reading a file as data. It can execute code and declare or overwrite functions and variables in the caller's scope.

### 18.1. Convenient Technique Requiring a Trust Boundary

If an elevated script dot-sources a file in a workspace controlled by an untrusted PR, code from the PR can run with elevated privileges.

Never take a file like `.env`, `settings.txt`, or Markdown and dot-source it just because "it defines a few variables". Use an explicit data parser (JSON/YAML via a trusted library under proper policy) rather than treating data files as shell scripts.

### 18.2. `PSModulePath` Is Also a Code-Search Path

`$env:PSModulePath` tells PowerShell where to find modules. If an untrusted directory is added early and holds a same-named module, `Import-Module` can load **unwanted code**.

```powershell
$env:PSModulePath
Get-Module -ListAvailable |
    Select-Object -First 15 Name, Version, Path
```

`Get-Module -ListAvailable` is discovery; **never import unknown modules** to test them. `Import-Module` can execute module code.

### 18.3. Execution Policy Is Not a Security Boundary

Windows PowerShell execution policy helps limit accidental script execution in certain scenarios, yet **is not a full security boundary preventing determined users from running arbitrary code**.

Never run machine-wide `Set-ExecutionPolicy Bypass` to work around a broken module/path or hijacked profile. Investigate code provenance, directory permissions, and real trust policies.

## 19. CMD AutoRun: A Windows-Specific Startup Hook

On Windows, CMD supports **AutoRun** settings via registry values in locations such as:

```text
HKEY_CURRENT_USER\Software\Microsoft\Command Processor
HKEY_LOCAL_MACHINE\Software\Microsoft\Command Processor
```

An `AutoRun` value in the right key/configuration can cause a **command** to execute whenever `cmd.exe` initializes in matching modes.

### 19.1. What Is `cmd.exe /D` For?

`/D` disables processing AutoRun registry commands for that CMD invocation per CMD's contract:

```bat
rem Launcher illustration only when CMD is needed:
rem cmd.exe /D /C "echo environment ready"
```

However, `/D` **does not**:

- Eliminate PATH/CWD hijacking.
- Protect an invoked `.bat` from code injection.
- Wipe the entire environment inherited from the parent.
- Block other launchers or plugins.
- Replace registry permission controls.

### 19.2. Read-Only and Verify per Policy

Never edit `HKCU`/`HKLM` on shared machines. An administrator can inspect AutoRun values during incidents using registry auditing or Group Policy per administrative workflows.

**Do not confuse the CMD AutoRun registry key with the Windows Startup folder, Run keys, or PowerShell profiles**: they are distinct mechanisms with different triggers and scopes.

## 20. Shell Startup Is Not the Only Source of Auto-Loaded Code

Applications can use other environment variables or config paths to auto-load code, for example:

| Variable/mechanism | Example consumer | Risk |
| --- | --- | --- |
| `BASH_ENV` | Non-interactive Bash under rules. | Loads shell code file before script. |
| `ENV` | POSIX-like interactive shells under rules. | Startup code in matching shell. |
| `ZDOTDIR` | zsh startup location. | Redirects where shell finds startup files. |
| `PSModulePath` | PowerShell module discovery. | Loads fake/shadowed modules. |
| `PYTHONPATH` | Python module search. | Imports modules from wrong origin. |
| `NODE_OPTIONS` | Node.js runtime options by version. | Alters runtime behavior, including preload flags. |
| `RUBYOPT` | Ruby runtime options. | Alters flags and code loading per runtime. |
| `LD_PRELOAD` | Linux dynamic loader when permitted. | Preloads shared libraries; restricted in secure-execution mode. |
| `DYLD_*` | macOS dynamic loader when permitted. | Controls dynamic loading, subject to SIP/platform restrictions. |
| Tool-specific plugin dirs | Compilers/build tools/package managers. | Finds and loads plugins/configs elsewhere. |

This table illustrates **configuration surfaces**, not a claim that every variable always takes effect across all OSes, runtimes, and privilege modes.

### 20.1. `PATH` Does Not Mean Every Search Path

A Python process might find the right `/usr/bin/python3` via `PATH` yet import the wrong module because of `PYTHONPATH` or the script directory. A PowerShell process might find the right `pwsh` yet import the wrong module because of `PSModulePath`.

Always ask: **which component is searching for code?** Shell, interpreter, package manager, or loader?

### 20.2. Secret Injection Increases Impact

If automation receives database credentials or API tokens via environment, a fake program selected via `PATH` can access any secrets the process holds under OS permissions.

Therefore, scope secrets tightly, withhold secrets from build scripts of untrusted repositories, and separate privileged CI jobs from untrusted pull-request execution.

## 21. Distinguishing Executable Hijacking from Library Loading

**Executable hijacking:** the launcher picks the wrong program file when resolving a command name.

**Library hijacking/sideloading:** the launcher picked the right executable, yet the executable or runtime loader loads an unwanted **shared library/plugin**.

On Windows, DLL search order depends on APIs, Safe DLL search mode, KnownDLLs, application directory, DLL redirection, package model, flags, and other factors. On Linux, the ELF loader considers `RUNPATH`/`RPATH`, `ld` configuration, loader environment, and privileged-execution restrictions. macOS has `dyld` rules/frameworks and its own protections.

### 21.1. Why Shouldn't You Just "Fix PATH" When a Tool Loads a Strange DLL?

An application may load from:

- A DLL directly inside the application directory.
- A self-declared plugin directory.
- A relative path opened for a shared library.
- Loader environment inherited by the process.
- Package-supplied configs/manifests.

Library search paths do not necessarily match shell `PATH` executable lookup.

### 21.2. Defensive Principles

- Use OS-safe library loading APIs and flags.
- Pin/verify dependencies in trusted directories.
- Never place user-uploaded libraries/plugins beside privileged executables.
- Restrict writable application directories.
- Avoid relying on "current directory" for plugin discovery.
- Enforce package signatures/integrity attestations when policy requires.

**You cannot protect all dynamic libraries merely by putting `/usr/bin` first in `PATH`.**

## 22. `source` and `.env`: Data Must Not Automatically Turn into Code

A `.env` file usually holds key–value pairs, yet syntax and loading behavior depend on the tool. An anti-pattern:

```bash
# DO NOT apply to files from untrusted sources:
# . ./.env
```

The `.` in POSIX shell means **source**, meaning execute the file under shell semantics. If `.env` contains command substitutions, functions, or other commands, it can run code.

### 22.1. Handling Environment Variables Properly

If configuration data comes from users or untrusted repositories:

- Use a parser dedicated to the **data format**.
- Validate variable names/values and bound lengths.
- Never pass input into `eval`, `Invoke-Expression`, `source`, dot-source, or `cmd /c` strings.
- Scope environment **solely to the child process** needing the values.
- Never log raw secrets or connection strings.

For trusted shell scripts owned by the project itself, sourcing can be valid; the deciding factor is **whether executing code from that file is intentionally accepted**.

## 23. `PATH` and Build/Test Utilities in Repositories

Build systems often locate tools in:

- `node_modules/.bin`, `.venv/bin`, virtualenv `Scripts`, toolchain caches.
- Local package manager shims.
- Repo `scripts`/`bin`.
- Compiler/build plugin paths.
- CI runner preinstalled tools.
- Previously downloaded caches.

These directories can be completely valid **when the repository and dependencies are trusted**, yet are not safe by default against pull requests from outsiders.

### 23.1. Same Executable Name, Different Provenance

A job calling `eslint` can find a local package binary; a job calling `terraform` can find a shim cache; a job calling `git` can be shadowed by a wrapper on `PATH`.

Check:

1. Job process `PATH`.
2. Actual selected executable candidate.
3. Who can modify that candidate and its parent directories.
4. Tool version/hash/signature/package provenance.
5. Secrets and privileges of the launching process.
6. Whether CWD is influenced by user-controlled input.

### 23.2. Dependency Scripts Are Code

Package manager lifecycle scripts, build hooks, and repository-local tools can **actively execute code**. Putting a path in `PATH` is just one execution path; successful dependency installation does not establish trust.

If untrusted PRs need tests run, use an isolated, secret-free, least-privilege runner, never sharing context with deploy credentials.

## 24. Git Hooks, Editors, and IDEs: Other Code Execution Paths

When working inside a repository, shell startup is not the only point where code runs:

- Git hooks can run on Git events per configured hooks paths.
- IDE tasks/extension activation can launch scripts.
- Build/test tools can read configs or plugins from the repository.
- `direnv` and similar tools can alter environment upon entering directories if the user **installed the hook and granted trust**.
- Editor terminals may load a different profile than external terminals.

**Never open an untrusted repository in an automation context holding secrets** and let hooks/extensions/scripts auto-run. Inspect trust settings of IDEs, SCM tools, and package managers.

### 24.1. Watch Out for "Opening a Folder Runs Things"

Some tools auto-load environments when entering a directory. With misconfigured trust, changing CWD can trigger code or alter `PATH` before you type a command.

That is why **directory trust** should be treated as an independent security decision, not merely a developer convenience.

## 25. `sudo`, Privilege Boundaries, and Environment

On Unix-like systems, `sudo` enforces policies controlling environment, `PATH`, command selection, and user identity; options/settings like `env_reset` or `secure_path` **depend on sudoers policy and system setup**.

### 25.1. Never Rely on User `PATH` When Running Privileged

A privileged script using:

```text
PATH=/home/untrusted/bin:/usr/bin:/bin
```

risks running a shadowed command with elevated privileges if the launcher does not enforce a safe environment.

This is especially dangerous when a script inherits an untrusted user's environment and invokes bare command names.

### 25.2. `sudo -E` Is Not a Portable Solution

Depending on configuration, `sudo -E` asks to preserve many environment variables from the user context. Preserving `PATH`, loader variables, or startup-related variables can widen the trust boundary.

Never recommend `sudo -E` blindly to "keep `PATH` working". Build an allowlist for truly needed variables, provision proper executable paths, and follow admin policies.

### 25.3. Command Name in Policy Can Differ from Runtime

A command permitted in sudoers or service config may use an absolute path; when that child script launches further native commands, it **opens new lookups**. Audit the **entire execution chain**, not only the entry point.

## 26. Cron, systemd, launchd: Environments Unlike Interactive Terminals

Scheduled tasks run under the account, working directory, and environment supplied by the scheduler, often differing from interactive logins.

| System | Common config locations | What to verify |
| --- | --- | --- |
| Cron (Unix-like) | Crontab and cron environment. | `PATH`, `HOME`, selected shell, account, `cwd`, timezone. |
| systemd service/timer | Unit environment, manager state. | `ExecStart`, working directory, `User`, `Environment`, sandbox/privileges. |
| macOS launchd | Launch agent/daemon config. | `ProgramArguments`, `WorkingDirectory`, account/domain, environment. |
| Windows Task Scheduler | Task action, account, triggers. | `powershell.exe` vs. `pwsh`, `Start in`, privileges, environment. |
| CI runner | Workflow config + runner image. | `PATH` injection, repo workspace, caches, secrets. |

### 26.1. Never Use Personal Profiles as Dependencies

A cron job may skip `.bashrc`; a systemd service does not load PowerShell profiles; Task Scheduler may launch PowerShell with `-NoProfile`. To keep jobs portable/reproducible, **declare environment and dependencies directly in the job configuration**.

### 26.2. Set Working Directory Explicitly

In services/schedulers, configure the working-directory option intentionally. If a job creates or reads relative files, the wrong CWD can touch files in untrusted directories or fail permissions.

Do not fix by casually running `cd /tmp`, because `/tmp` is typically writable by many accounts. Use an appropriate service-owned directory.

### 26.3. CWD and Script Location Differ

A file `script.sh` in `/opt/app` invoked by cron can still run with a CWD other than `/opt/app`; in PowerShell, `$PSScriptRoot` also differs from `Get-Location`. If a script needs adjacent files, resolve paths explicitly and avoid loading code from an unintended CWD.

## 27. SSH, Remote Shells, and Parent Session Variables

A script invoked over SSH may be started via:

- A login shell.
- A non-login command shell.
- A configured SSH subsystem.
- A forced command or environment allowed by the SSH server.
- A remote PowerShell remoting endpoint.

These modes can read **different startup files** and pass **different sets of environment variables**.

### 27.1. Risk Example

Someone tests `ssh host`, runs `which deploy-tool`, and sees the expected path. Yet automation runs:

```text
ssh host deploy-tool
```

which may enter a non-interactive shell with different startup behavior/`PATH`, leading to a different command or command-not-found.

Conversely, a `BASH_ENV` controlled by an untrusted environment might only trigger in non-interactive Bash, remaining invisible during interactive terminal tests.

### 27.2. Properly Diagnosing Remote Contexts

- Use absolute executable paths where the contract allows.
- Log shell/OS/UID and versions in diagnostics **without leaking secrets**.
- Distinguish login vs. non-login and interactive vs. non-interactive.
- Review SSH server/authorized environment policies under admin privileges.
- Never assume `$HOME`, `$PATH`, locale, or `PSModulePath` match your terminal.
- Avoid building strings from input into `ssh host "command ..."` without separating local and remote parsers.

## 28. Windows User Scope, Machine Scope, and Process Inheritance

On Windows, environment scopes include **Process, User, Machine** per APIs and persistence mechanisms. A running process usually receives an environment snapshot when created by its parent/launcher.

### 28.1. Changing `PATH` in the Current Session Does Not Update Running Sessions

In PowerShell:

```powershell
$env:PATH
```

Modifying `$env:PATH` affects the current process and children spawned afterward; it does not retroactively update already-running programs.

### 28.2. A Polluted `PATH` Can Propagate Down Many Generations

```text
Explorer / service / IDE
  |
  +-- Terminal / PowerShell
        |
        +-- build script
              |
              +-- compiler / tool
```

If a parent passes a `PATH` with an untrusted directory at the front, descendants keep using it unless a component sanitizes the environment.

### 28.3. `setx` Is Not a Safe Runtime `PATH` Fix

`setx` and registry environment persistence have their own behaviors and limits; never use them just to test a job immediately. Editing persisted User/Machine `PATH` alters executable selection for future processes across many unrelated programs.

Use process-scoped environment wherever possible; machine-wide `PATH` updates need review, rollback, and clear ownership.

## 29. Native Process APIs: Avoiding a Shell Does Not Mean Avoiding Path Hijacking

Python, Node.js, Java, Go, and .NET apps can call executables directly without a shell command string. This reduces **shell injection**, yet if the executable is still a bare name and the launcher searches `PATH`, choosing the wrong binary remains a risk.

### 29.1. Python `subprocess`

Illustration:

```python
import subprocess

# Better when path and args come from verified configuration.
tool = "/usr/bin/printf"  # Linux example; not portable to Windows.
args = ["%s\n", "safe data"]

result = subprocess.run(
    [tool, *args],
    check=True,
    shell=False,
    capture_output=True,
    text=True,
    timeout=5,
)
print(result.stdout)
```

This uses a specific Linux executable path; **do not apply the path verbatim to Windows/macOS**. `shell=False` and an argument array avoid shell-parsing layers, yet do not certify `tool` itself is a trusted binary.

### 29.2. Node.js, Java, Go, and .NET

APIs such as Node `spawn`/`execFile`, Java `ProcessBuilder`, Go `os/exec`, and .NET `ProcessStartInfo` accept executable paths and arguments. Verify:

- If executable is just `"tool"`, does the runtime search `PATH`?
- Is there any intermediate shell parser?
- What are the child's `cwd` and `env`?
- Could `.cmd`/`.bat` or `sh -c` be loaded implicitly?
- Are Windows `CreateProcessW` and child-side `argv` parsing rules different from POSIX?
- Are timeouts, stdout/stderr handling, and exit status clear?

**"No shell" is an important control, yet does not replace verifying executables and dependency lookups.**

## 30. Windows `CreateProcess` Search Order and Current-Directory Risk

When a Windows app calls `CreateProcessW`, executable selection depends on `lpApplicationName`, `lpCommandLine`, full/relative paths, and related system rules.

When `lpApplicationName` is null and the program is given as a pathless name, Windows can apply a **search order including the application directory, current directory, system directories, Windows directory, and `PATH`**, subject to API/version rules and exceptions.

### 30.1. Why Is This a Separate Risk?

A Windows app may launch executables via direct APIs rather than CMD/PowerShell. Hence, even though PowerShell requires `.\tool.exe` for CWD files, **another** app calling Win32 search APIs may still perform current-directory lookup.

Never generalize "PowerShell does not search CWD by default" into a rule for every Windows program.

### 30.2. Risk-Reduction Steps for Developers

- Specify absolute paths to trusted executables.
- Where APIs support it, pass the application path explicitly instead of embedding a bare name in a command-line string.
- Never use an untrusted CWD as a place to resolve executables.
- Control handle and environment inheritance.
- Use safe DLL loader flags/paths separately.
- Verify paths and permissions in the service/worker's real execution context.

Do not rewrite the entire Win32 search order in a script assuming it matches every Windows release, packaged app, or file association.

## 31. Bash Example: Inspecting Command Lookup Without Running Unknown Binaries

A **read-only** procedure you can run in a terminal you own:

```bash
printf 'Current directory: %s\n' "$PWD"
printf 'PATH: %s\n' "$PATH"

type -a git
command -v git
```

### 31.1. Checking for Empty `PATH` Entries

Bash splits `PATH` entries on `:`. In practice, inspect the printed value for:

```text
: at start
:: in the middle
: at end
.
```

If `PATH` is long and hard to read, use a dedicated parser to spot empty/relative entries. Never "fix" a production service's `PATH` mid-investigation; document it and propose a tested replacement config.

### 31.2. Auditing Function/Alias Shadowing

In Bash:

```bash
type -a git
alias
```

`alias` only lists aliases in the current shell; functions may also exist. `type -a` on specific names helps distinguish them. Never dump the entire shell environment/secrets into public logs.

### 31.3. What These Commands Alone Cannot Prove

- That the executable was not swapped after checking.
- That shared libraries/plugins are trustworthy.
- That a child process has the same `PATH`/CWD.
- That a startup hook did not already execute earlier.
- That the shell shares production's file/namespace privileges.

Diagnostics are **evidence gathering**, never a complete security certification on their own.

## 32. PowerShell Example: Read-Only Inspection of Command Candidates and `PATH`

Works in PowerShell 7+ or versions supporting these cmdlets:

```powershell
$separator = [IO.Path]::PathSeparator

'Current PowerShell location:'
Get-Location

'Command candidates for git:'
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source

'PATH entries:'
$env:PATH -split ([regex]::Escape([string]$separator)) |
    ForEach-Object {
        [pscustomobject]@{
            Directory = $_
            Empty     = ($_ -eq '')
            Relative  = (
                $_ -ne '' -and
                -not [IO.Path]::IsPathRooted($_)
            )
        }
    }
```

### 32.1. Why List Without Modifying?

A relative entry may serve a specific toolchain purpose. Review scope before changing configs, especially when teams depend on it. This script **removes no entries**, alters no User/Machine `PATH`, and launches no discovered executables.

### 32.2. Is Every Rooted Path Trusted?

No. An absolute path can point to a user-writable directory or network share, and can be redirected by links/junctions. `[IO.Path]::IsPathRooted` answers a **syntactic** question, not an **ownership** question.

### 32.3. Windows Note

Paths like `C:relative-to-drive` have special semantics; `IsPathRooted` and `IsPathFullyQualified` are distinct checks depending on API/version. When building executable allowlists, use **fully qualified trusted paths** and account for normalization/UNC/reparse points, not a single boolean.

## 33. Safer Bash Launcher for a Defined Linux Task

When authoring a launcher for a known OS, you can set a **minimal `PATH` allowlist** and use absolute executable paths.

Example **illustrating a Linux test job only**, running no privileged actions:

```sh
#!/bin/sh
set -eu

# Select only directories verified as system-owned.
PATH=/usr/bin:/bin
export PATH

# Clear shell-startup variables an untrusted environment might pass.
unset BASH_ENV ENV

# Do not source files from the working directory.
# Do not rely on ~/.profile or ~/.bashrc.

# Example program only; performs no file/secret operations.
exec /usr/bin/printf '%s\n' 'Launcher reached a known executable'
```

### 33.1. Critical Limitations

- `#!/bin/sh` and `/usr/bin/printf` are **OS/image-dependent** paths. Never apply verbatim to Windows, macOS, minimal Alpine, or differing layouts without checking.
- The shebang is processed by the kernel/launcher **before** the script resets `PATH`; if the interpreter path is compromised or the launcher runs another shell, setting `PATH` inside the script cannot protect earlier steps.
- `unset BASH_ENV ENV` limits related startup hooks **for future child shells**; it cannot undo code already executed in a parent shell before the launcher began.
- `PATH` is only one environment variable; still evaluate `PYTHONPATH`, `LD_PRELOAD`, module/plugin directories, and config data used by children.
- `exec` removes one wrapper process layer, yet **does not verify** the executable or the dynamic libraries it loads.

This is a pattern for **narrowing trust boundaries**, not an absolute sandbox for untrusted code.

## 34. PowerShell Launcher: Profile-Independent with Explicit Tool Paths

PowerShell automation can apply these principles:

```powershell
#requires -Version 7.0

$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($PSScriptRoot)) {
    throw 'Run this from a script file'
}

$toolPath = Join-Path -Path $PSScriptRoot -ChildPath 'trusted-tool'

if (-not (Test-Path -LiteralPath $toolPath -PathType Leaf)) {
    throw "Expected tool is missing: $toolPath"
}

# Do not run the tool here: demonstrates checking only.
"Expected executable candidate: $toolPath"
```

### 34.1. Why Is This Still Not a Complete Trust Check?

The file could be altered by an untrusted repo or be a symlink pointing outside the workspace. If the script runs with high privileges, verify **who can modify `$PSScriptRoot` and its target**; never treat a file "next to the script" as trusted by default.

When the job actually calls an executable:

- Use a provisioned/verified full path.
- Pass arguments as discrete elements, never concatenating command text.
- Launch with `pwsh -NoProfile -NonInteractive` where appropriate.
- Check `$LASTEXITCODE` immediately after native calls.
- Scope environment, secrets, `cwd`, and output.
- Never dot-source configs from untrusted sources.

## 35. Risks of Prepending Toolchain Directories to `PATH`

Some tool installers automatically prepend a directory to `PATH`:

```text
PATH=<some-tool-directory>:<old-PATH>
```

This helps virtualenvs, language version managers, and project tools, yet **changes resolution priority for every colliding command name**.

### 35.1. Checks to Perform First

1. Who owns the new directory?
2. Is it writable by other user groups or PR checkouts?
3. Are files inside version/checksum-pinned?
4. Do any tool names collide with system commands?
5. Is `PATH` modified only inside a **specific shell/job** or machine-wide?
6. Will child processes inherit the same `PATH`?
7. When the job ends, is `PATH` restored if needed?

### 35.2. Virtual Environments Are Not Security Boundaries

A Python virtualenv or Node project-local `bin` places project tools ahead in `PATH`. It manages dependencies, **without isolating OS privileges**. Malicious package scripts still run with the caller's privileges; activating a virtualenv does not replace container sandboxes, account isolation, or dependency review.

## 36. CI Running External PRs: Where Code Must Be Assumed Untrusted

In CI, a repository is input modifiable by contributors. When a workflow checks out PR code and runs build scripts, it is generally **executing code submitted by the PR**, not merely testing passive data.

### 36.1. Dangerous Anti-Pattern

```text
1. Runner holds deploy tokens and secrets.
2. Checks out an untrusted PR branch.
3. Prepends repo/bin to PATH.
4. Calls "deploy-helper" by bare name.
5. Tool is resolved from repo/bin and can read secrets.
```

Even without `eval`, putting the repository at the front of `PATH` creates an executable-substitution path.

### 36.2. Safer Design

- Run PR tests on runners with no deploy secrets.
- Use minimal write permissions and short-lived credentials where possible.
- Never let fork PRs control privileged job definitions or executable paths.
- Pin trusted actions/tool versions per policy.
- Separate "build/test untrusted code" from "publish/deploy artifacts" across a trust boundary checking provenance.
- Never cache executables from untrusted runs for privileged runs to reuse unverified.
- Verify binary provenance and dependency scripts.
- Require approval gates for publish/deploy actions per workflow policy.

**No `PATH` allowlist can rescue a workflow that intentionally runs untrusted PR code with full deploy privileges.** That is a question of isolation, permissions, and workflow trust.

## 37. Containers, WSL, and Remote Environments

A container has its own `PATH` in its process environment and its own filesystem/mounts. `/usr/bin` inside a container can differ completely from `/usr/bin` on the host.

### 37.1. CWD or Volume Mounts Can Be Controlled

If a container bind-mounts a host repository and sets CWD there:

- The repo may contain same-named executables.
- Scripts may read configs/plugins right out of the working directory.
- Container user permissions can differ from host user permissions.
- An image startup script may alter `PATH`.
- Secret mounts/environments may have different read permissions.

Never attach production secrets to a container running untrusted PR code just because the container isolates its filesystem.

### 37.2. WSL: Two Different Command-Search Worlds

Running Bash inside WSL applies Linux `PATH`/ELF rules to Linux processes; invoking a Windows executable via WSL interop crosses into Windows executable lookup, `argv` semantics, and path mapping.

Windows PowerShell running `wsl.exe` is still a Windows process before spawning the Linux task. Never treat WSL as "one unified `PATH`" across CMD, PowerShell, and Bash.

### 37.3. Remote Hosts Differ from Local

A tool at a safe path locally may not exist remotely. SSH/CI/schedulers can pass different environments. Pin absolute paths, identities, and version checks **in the context where the process actually runs**.

## 38. Scenario: `git` Resolves Yet Unexpectedly Runs a Wrapper

**Symptom:** `git` prints unusual messages or makes unexpected network calls.

Low-impact investigation steps:

1. **Do not run `git` again** if you suspect the binary was swapped.
2. Inspect the current process's `PATH`/CWD under the relevant account.
3. In Bash run `type -a git`; in PowerShell run `Get-Command git -All`.
4. Distinguish aliases, functions, scripts, applications, and candidates.
5. Check permissions/ownership of the executable and parent directories per policy.
6. Compare hashes/signatures/package provenance against trusted sources.
7. Check startup/profile/module injection.
8. Remediate in an isolated/operator-authorized environment.

Do not immediately delete files or wipe profiles; evidence may matter for investigation, and active processes may still depend on them.

## 39. Scenario: Script Only Fails After `cd` into a Repository

**Symptom:** a job in `/opt/app` works properly, then invokes a different tool upon entering `/workspace/repo`.

Possible causes:

- `PATH` contains `.` or an empty component.
- `PATH` contains a relative directory like `scripts` resolved from CWD.
- A wrapper calls `./tool`.
- Configs/plugins are discovered from CWD or parent directories.
- `direnv`/IDE hooks modified the environment on directory change.
- Repo-local `bin` was injected into `PATH`.
- Symlinks or mounts redirect paths elsewhere.

Do not blindly fix by adding `cd /` before every command; the script may need to read repository data. **Separate trusted code/executable paths from untrusted data paths.**

## 40. Scenario: Cron Runs Differently from an Interactive Terminal

**Symptom:** typing `report-tool` in a terminal works; cron reports command-not-found or runs a different version.

Check:

- Which user does cron run as?
- What actual shell runs the cron command?
- What `PATH`/working directory does cron supply?
- Are `.bashrc`, `.profile`, `BASH_ENV`, or other profiles read?
- Does the script call `report-tool` by bare name or absolute path?
- Is the tool inside a trusted directory?
- Are virtualenv/module dependencies involved?
- Where is output sent, and what is the exit code?
- Are there cron parser nuances or missing environment variables?

**Never fix cron by sourcing the entire `.bashrc`** in a job holding credentials; pass only the minimal required variables in the job config.

## 41. Scenario: PowerShell Profile Shadows a Legitimate Tool

**Symptom:** `Get-Command deploy` returns a function instead of an application.

Investigation:

1. Run `Get-Command deploy -All` to inspect candidates.
2. Identify which profile, module, or session command defined the function/alias.
3. Inspect `$PROFILE` variants for the exact host and edition.
4. In an authorized **profile-free test session**, compare outcomes.
5. Inspect `PSModulePath` and imported module provenance.
6. If a native program is needed, invoke its absolute trusted executable path with an argument list.
7. Evaluate how the profile gained permission to define that function; never merely remove the function in-session while the root cause persists.

`-NoProfile` helps isolate the cause, **without guaranteeing the inherited environment is clean**.

## 42. Scenario: Fails on Windows but Not on Linux

A script calls `analyze` by bare name without an extension:

- In Bash with a CWD-free `PATH`, the tool resolves in `/usr/bin`.
- In CMD, CWD/`PATHEXT` and Windows lookup rules may select a `.cmd` or a different `.exe`.
- In PowerShell, alias/function precedence and no implicit CWD execution make behavior differ from CMD.
- In an application calling `CreateProcessW` directly, search semantics depend on API arguments.
- On Linux, filenames are usually case-sensitive; on Windows, many folders are case-insensitive.

The fix is **specifying the exact launcher**, absolute paths, and executable semantics, rather than applying a `which` habit across all three platforms.

## 43. Response Procedure When `PATH`/Profile Tampering Is Suspected

Not every incident requires halting an entire machine. A sound process:

1. Assess impact scope: which accounts, hosts, and secrets/credentials were present in the process.
2. Pause **sensitive privileged tasks** that could continue using the suspected environment, per operational authority.
3. Record environment and command candidates as needed without exposing secrets in logs.
4. Check provenance, permissions, profile modifications, and auto-loading hooks.
5. If compromise is suspected, coordinate with incident response to preserve evidence.
6. Isolate the runner/host or rotate credentials per policy when warranted by evidence.
7. Restore binaries, profiles, and CI configs from verified sources.
8. Test in a low-privilege, clean environment before re-enabling jobs.
9. Monitor for recurrence and update policies.

Never run `rm -rf`, `taskkill /F`, or delete all `.bashrc` files on a host as a quick fix; that risks data loss, breaking environments, and destroying forensic trails.

## 44. Defense Mapping by Layer

| Attacked layer | Indicator | Priority control |
| --- | --- | --- |
| User shell `PATH` | Command resolves to unexpected repo/tmp/home location. | Trusted `PATH` allowlist, absolute executable paths. |
| CWD | Changing directories switches executables/configs. | Intentional CWD, separate code from untrusted data. |
| Bash/zsh startup | Unexpected commands run when shell opens. | Profile ownership, mode/invocation audit, env control. |
| PowerShell profile | Unexpected aliases/functions/modules in session. | `-NoProfile` automation, verify modules/sources. |
| CMD AutoRun | Code runs whenever `cmd.exe` opens. | Registry policy/audit, `/D` where appropriate. |
| Modules/imports | Same-named module loaded from another directory. | Explicit module paths, pin source/hash/version. |
| Shared libraries | Right binary yet wrong DLL/plugin. | Loader-safe APIs, trusted library directories, integrity. |
| Parent environment | Child inherits risky variables/credentials. | Env allowlist, least privilege, process scope. |
| CI workspace | PR controls scripts/tool bins. | Runner isolation, no secrets for untrusted code. |
| Scheduler/remote | Command differs between terminal and job. | Explicit launcher, `PATH`, CWD, account, version. |
| Response/monitoring | Unclear which binary actually ran. | Source/lookup telemetry, tamper-aware logs. |

Good systems rely on **layered controls**, not a single "just fix `PATH`" command.

## 45. Pre-Flight Checklist for Automation

- [ ] Do I know **from which exact path** the main executable is chosen?
- [ ] Are bare names resolved via `PATH` avoided in sensitive code?
- [ ] Does `PATH` lack `.` and empty/relative entries?
- [ ] Are there no user-writable or repo-writable directories ahead of system tools?
- [ ] Do all parent directories of the binary have trusted ownership/ACLs?
- [ ] Are there any symlinks/junctions/reparse points redirecting elsewhere?
- [ ] Can the native tool auto-load configs/plugins/DLLs from CWD?
- [ ] Is CWD explicitly set, independent of upload directories?
- [ ] Are `PATH`, `PATHEXT`, and command precedence verified for the **exact shell**?
- [ ] Could an alias/function shadow a native command?
- [ ] Could a shell hash cache distort diagnostic results?
- [ ] Are Bash login/interactive/non-interactive modes identified?
- [ ] Can `BASH_ENV`/`ENV`/`ZDOTDIR` be controlled by an untrusted environment?
- [ ] Are `.bashrc`/`.profile`/`.zshenv` provenance and write permissions clear?
- [ ] Have PowerShell `$PROFILE` variants been checked?
- [ ] Does automation need `-NoProfile` or minimal shell bootstrap?
- [ ] Could CMD AutoRun registry settings affect the Windows context?
- [ ] Are `PSModulePath`, `PYTHONPATH`, loader vars, and tool plugin paths controlled?
- [ ] Are untrusted config files never `source`d or dot-sourced?
- [ ] Are `eval`/`Invoke-Expression` avoided for input data?
- [ ] Are arguments passed as lists with option-injection controls?
- [ ] Do child processes receive minimal `env`, `cwd`, `PATH`, and secrets?
- [ ] Are deploy tokens withheld from jobs running untrusted PR code?
- [ ] Have machine-wide `PATH`/registry/profile edits for "quick testing" been avoided?
- [ ] Is command provenance logged without leaking secrets?
- [ ] Are exit codes and stderr handled without recording false successes?
- [ ] Have Bash/CMD/PowerShell/CI/scheduler been tested in their real execution modes?
- [ ] Is there a recovery and response plan if an executable swap is detected?

## 46. Exercises

### Exercise A — Identifying Expanded Trust

A job runs `report-tool` with `PATH=/workspace/bin:/usr/bin`, where `/workspace/bin` is modifiable by PRs. Why doesn't full argument quoting protect the job? Name the exact control path held by the attacker.

### Exercise B — `PATH` Without `.`

`PATH` is `/repo/tools:/usr/bin` with no `.`. A learner concludes "hijacking is impossible". Point out the flaw and recommend a fix.

### Exercise C — Empty `PATH` Entry

Explain the risk of a `PATH` starting with `:`, containing `::`, or ending with `:` in compatible POSIX shells. Why must trailing `.` in `PATH` still be evaluated?

### Exercise D — `tool` vs. `./tool`

Compare a bare name with an explicit relative path. When is `./tool` intentional, and when does it execute code from an untrusted CWD?

### Exercise E — Bash Lookup

In a test Bash session, what do `type -a git` and `command -v git` reveal? If the shell defines a `git` function, which check inspects executable candidates?

### Exercise F — Bash Hash Cache

An executable on disk was replaced yet the shell remembers the old path. What does `hash -r` fix, and what does it **not** fix regarding binary trust?

### Exercise G — PowerShell Aliases

Someone runs `where git` in PowerShell thinking they queried Windows `where.exe`. Explain the mistake and how to inspect command candidates properly.

### Exercise H — CMD and `PATHEXT`

CWD has `build.cmd` and a `PATH` directory has `build.exe`. Why must CMD search/`PATHEXT` rules be checked before assuming which runs? How do you avoid bare-name reliance?

### Exercise I — Current Directory on Windows

Why shouldn't CMD and PowerShell be described by one identical CWD rule? When an application calls `CreateProcessW`, which parameters/search semantics matter?

### Exercise J — Trusted Directories

An executable sits at an absolute path, yet its parent directory is writable by untrusted users. Why doesn't an absolute path prove identity? List ACL/ownership and package provenance controls.

### Exercise K — Symlink Races

A script calls `Test-Path` and then launches the file. An attacker can swap a symlink between those two steps. What bug class is this, and why are string-path checks insufficient?

### Exercise L — Bash Login and Interactive

Distinguish the files typically read by Bash login shells, interactive non-login shells, and non-interactive scripts. Why can `.bash_profile` pull in `.bashrc`?

### Exercise M — `BASH_ENV`

A non-interactive Bash process in CI inherits `BASH_ENV` pointing into a PR workspace. Where is the risk? Why shouldn't `--noprofile --norc` be the sole defense?

### Exercise N — POSIX `ENV` and zsh

Why can `.zshenv` affect even non-interactive zsh? What role does `ZDOTDIR` play? Why shouldn't a POSIX script blindly source `.bashrc`, `.profile`, and `.zshrc`?

### Exercise O — PowerShell Profiles

A profile defines `function git { ... }`. In a PowerShell session with profiles loaded, what can `Get-Command git -All` show? What does `pwsh -NoProfile` change, and what does it leave unchanged?

### Exercise P — PowerShell Dot-Sourcing

An elevated job uses `. ./settings.ps1` pulling values from someone else's repository. Why is this code execution? Propose a data-oriented config loading alternative.

### Exercise Q — `PSModulePath`

Two directories contain a module of the same name; the first is editable by untrusted users. What is the risk of `Import-Module`? Why doesn't `Get-Module -ListAvailable` prove a module is trusted?

### Exercise R — CMD AutoRun

Read about the CMD AutoRun registry setting and `/D`. What does `cmd.exe /D` prevent? Why doesn't it protect against `PATH` hijacking or untrusted code inside `.bat` scripts?

### Exercise S — Environment Loading

Compare `PATH`, `PSModulePath`, `PYTHONPATH`, and `LD_PRELOAD`. Which consumer uses each? Why doesn't fixing `PATH` secure dynamic libraries or language modules?

### Exercise T — `.env` Is Not Shell Code

A job runs `source ./.env` from a user-upload directory. Identify the risk and show how a data parser + key allowlist preserves the data/code boundary.

### Exercise U — `sudo` and `PATH`

A script runs via `sudo` and inherits `PATH` from an untrusted account. Why is there escalated code-execution risk? Should `sudo -E` be used as a shortcut for "command not found" errors?

### Exercise V — CI PRs and Secrets

A workflow runs `npm test` on untrusted PRs while also providing a production deploy token. Why is `PATH` safety alone insufficient? Design separation between test and deploy.

### Exercise W — CWD and Schedulers

A script works in a terminal yet fails or behaves differently when launched by cron/Task Scheduler from another CWD. Propose how to pin absolute executable/config paths, run account, environment, and real-mode tests.

### Exercise X — Python `subprocess`

Compare `subprocess.run(["tool","arg"], shell=False)` against `subprocess.run([trustedAbsolutePath,"arg"], shell=False)`. Which bug class does `shell=False` prevent, and how does it **fail** to prevent `PATH` hijacking?

### Exercise Y — Investigation Scenario

In PowerShell, `Get-Command deploy -All` shows a function before an application. In Bash, `type -a deploy` shows a repo path ahead of `/usr/bin`. Outline the steps to verify profiles, `PATH`, path permissions, signatures/versions, and provenance logging without executing the suspicious tool.

### Exercise Z — Comprehensive Anti-Tampering Design

A Linux CI runner executes Bash scripts from PRs, a Windows runner runs batch and PowerShell, and both invoke an internal tool to build artifacts. Design:

1. Trust-boundary separation between PR code and release/deploy jobs.
2. Accounts, permissions, and secrets for each job.
3. Specifying executables and dependency versions from trusted sources.
4. Checking `PATH`, CWD, and writable directories per shell.
5. Preventing repo-local binaries from shadowing privileged tools.
6. Disabling/controlling unnecessary shell startup and profile dependencies.
7. Managing `BASH_ENV`, PowerShell profiles, and CMD AutoRun by platform.
8. Passing discrete `argv` elements without `eval`/`Invoke-Expression`.
9. Controlling module/library loading and configuration files.
10. Logging provenance, exit codes, rollback, and incident handling.

Explain why **only removing `.` from `PATH`**, **only adding `-NoProfile`**, or **only quoting arguments** is insufficient to guarantee a pipeline runs only trusted code.

**Expected learning outcome:** learners recognize `PATH` as a code-discovery mechanism rather than mere convenience; understand risks from CWD, empty/relative `PATH` entries, Windows CMD/`PATHEXT`, PowerShell aliases/functions, and native API lookups; know that `.bashrc`, `.profile`, `BASH_ENV`, zsh startup, PowerShell `$PROFILE`, CMD AutoRun, and module/loader variables can run code before a job starts; distinguish quoting, executable identity, and data/code boundaries; and design `PATH`, working directories, launchers, and CI aligned with least privilege, observability, and recovery when environments are tampered with.
