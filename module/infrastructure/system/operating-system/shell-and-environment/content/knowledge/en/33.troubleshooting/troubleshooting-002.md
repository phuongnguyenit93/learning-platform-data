# Verify the Actual Program Resolved from PATH

You type `python --version`, yet the terminal and CI report two different versions. You install a new CLI and still end up running the old one. `where.exe node` shows one path, while PowerShell `Get-Command node` returns what looks like a different result. Or a command has the same name as an executable, but is actually an **alias, function, builtin, script shim, or symlink path**. To explain this accurately, we must **verify the command name resolution process** rather than just looking at `--version` output or guessing from an installation folder.

The lesson **"Verify the Actual Program Resolved from PATH"** belongs to the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master the command line through shells, paths, quoting, environment variables, I/O streams, pipelines and exit codes, practicing scripting, process management, and PATH configuration, while distinguishing Bash from PowerShell for safe, testable automation. This lesson provides a reproducible investigative workflow to determine **which command the shell selects, which file lies behind that command, and which process ultimately executes**.

**After studying this, you can:**

- Distinguish **command name**, **command resolution**, **PATH search**, **executable file**, **launcher/shim**, **process image**, and **actual runtime version**.
- Differentiate the outputs of `type`/`command -v`/`hash` in Bash from `Get-Command` in PowerShell and `where.exe`/`where` in CMD.
- Recognize why aliases, functions, builtins, and PATH caching can make checking with `which` insufficient.
- Understand PATH ordering, current working directory, extensions, `PATHEXT`, symbolic links, wrappers, and version managers.
- Verify the Python interpreter via `sys.executable` and correlate the right `pip`, `python -m pip`, virtual environment, or version manager.
- Identify the exact context: **interactive shell, non-interactive shell, service, SSH, container, CI runner, or job scheduler**.
- Inspect executable files, real paths, ownership/permissions/provenance carefully to avoid PATH hijacking and installing the wrong version.
- Separate errors for "command not found", "permission denied", "wrong version", "wrong dependency", and "different runtime context".
- Write a read-only runbook with an evidence table, labs, exercises, and a post-configuration re-verification checklist.

**Safety scope:** The main commands in this lesson only read state. Examples that modify PATH or create wrappers are explicitly marked as **illustrative** and are not meant to be applied to production machines. Paths are illustrative only; there is no claim that those programs are installed on the current device.

## 1. What Does "Running a Program from PATH" Mean Exactly?

When a shell receives a command word, it must locate the corresponding target. In the common case, if the name contains no explicit path, the shell may search for an executable in the directories listed in the `PATH` environment variable. However, **PATH is not the only lookup step**.

~~~text
User enters:  tool --help
                   |
                   v
        Shell parses syntax first
                   |
                   v
        Look up command named "tool"
                   |
     +-------------+---------------+
     |             |               |
   Alias       Function         Builtin
     |             |               |
     +-------------+---------------+
                   |
        If an external executable is needed
                   |
                   v
             Search via PATH
                   |
                   v
           Resolved file / shim
                   |
                   v
       OS creates or replaces process
                   |
                   v
        Actual running program/process
~~~

This is a conceptual diagram, **not the absolute algorithm of every shell**. Precedence order, path-hashing capability, names with extensions, file extensions, and execution mechanisms differ across Bash, POSIX sh, PowerShell, CMD, and OSes.

### 1.1. PATH Is Part of a Process's Environment

`PATH` is an environment string that a process receives upon creation, which can be modified for the current session or for children. It is **not** a "list of installed programs" nor a system-wide database that every process must read simultaneously.

### 1.2. PATH Usually Lists Only Directories

POSIX example:

~~~text
/usr/local/bin:/usr/bin:/bin
~~~

Windows example:

~~~text
C:\Program Files\Tools;C:\Windows\System32;C:\Windows
~~~

On POSIX-like shells, directory entries are usually separated by a colon `:`; on Windows, a semicolon `;` is typically used. Do not take a string from one OS and apply it verbatim to another.

### 1.3. What the Shell Picks Differs from What the App Self-Reports as Version

`tool --version` states what the **invoked program** prints itself. It is not enough to prove the resolved path, symlink target, when the executable was modified, or which runtime/plugins the tool is using. To be certain, combine lookup + file identity + process/runtime evidence.

### 1.4. An Invocation with an Explicit Path Can Bypass PATH Lookup

Example:

~~~bash
# Path example only, do not run if the file does not exist.
/usr/local/bin/tool --version
~~~

When a command word contains a slash in Bash/POSIX shell, the shell does not need to scan the PATH list to pick that executable. Even so, that file may still be a symlink, a script with a shebang, or a wrapper invoking another program.

### 1.5. Missing from PATH Does Not Mean Uninstalled

A binary can exist in a directory outside PATH, be a module loaded through a runtime, be invoked by a GUI launcher, or only exist under a different name. `command not found` usually means **command lookup failed in that exact context**, and does not by itself prove the package is absent.

## 2. Distinguish Six Entities Easily Lumped Together as "The Program"

| Concept | Example | What It Proves |
| --- | --- | --- |
| Command name | `python`, `node`, `git` | Name string the caller asked the shell to process |
| Alias | `alias python=...` | Name expanded by the shell per configuration |
| Shell function/builtin | `cd`, `type`, function `python()` | May not need an external executable |
| Executable/launcher path | `/usr/bin/python3` or `C:\Tools\python.exe` | File selected at a lookup step |
| Wrapper/shim/symlink | A small file or link to another runtime | Intermediate layer that may forward commands |
| Actual running process | PID, image/path, arguments, interpreter | Actual entity running in the OS context |

### 2.1. An Alias Is Not Necessarily an Executable

An alias can expand a name into another command string or add options; `which` run as an external executable may not know about aliases in the running shell.

### 2.2. A Function Can Shadow an Executable of the Same Name

A shell function named `python` might run logging, pick an interpreter, or not run Python at all. You must check which object type the shell selects **before** inferring anything about PATH.

### 2.3. A Builtin Does Not Necessarily Have a Standalone File

`cd`, `export`, or `type` in Bash are commonly shell builtins. `which cd` may not return the same concept as `type cd`.

### 2.4. An Executable Path May Only Be a Starting Point

A script with shebang `#!/usr/bin/env python3` depends on PATH to locate the interpreter when executed via the appropriate mechanism; a wrapper may spawn another child or a version manager shim may decide the runtime per project directory.

### 2.5. Install Directory Does Not Equal Chosen Executable

A machine might hold three versions of the same tool in `/usr/bin`, `/usr/local/bin`, and a virtual environment. "Tool X is installed" does not answer **which shell uses which version**.

### 2.6. A Running Process Differs from Current Lookup

A service started before PATH changed may still be running the old binary. A new shell seeing the new version does not prove the service process has been restarted or is using the new image.

## 3. Three-Layer Investigation Map

To avoid jumping to wrong conclusions, break the problem into three questions:

**Layer A — Which name is the shell choosing?** You need to know alias/function/builtin/file, and which lookup mechanism applies in the **current shell**.

**Layer B — Which file sits behind that choice?** You need to know absolute path, symlink target, shim/wrapper, file type, permissions, and provenance.

**Layer C — When running, what does the actual process use?** You need to know interpreter/runtime, arguments, PID/path, environment, and dynamically loaded resources; verify from the app or OS when permitted.

~~~text
A. command word
        |
        v
  type / command -v / Get-Command / where
        |
        v
B. filesystem path
        |
        v
  symlink / script header / shim / ownership
        |
        v
C. process/runtime evidence
        |
        v
  sys.executable / process image / --version / logs
~~~

### 3.1. Do Not Mix Results Across Layers

`where.exe python` can list **file candidates on the Windows search path**, yet it does not by itself prove PowerShell selects that first file when an alias/function named `python` exists.

### 3.2. "Actual" Is Always Tied to a Specific Invocation

An accurate statement must specify: at time T, in shell/process S, working directory D, environment PATH P, invocation C resolved to X. Saying "the machine is using Python 3.12" without context can be misleading.

### 3.3. Decide First Whether to Execute the Binary at All

If you suspect an executable was replaced with an untrusted file, **do not run its `--version` right away**. Start with read-only metadata, install source, ownership, hashes/signatures per policy, and risk assessment. Even `--version` can execute code.

## 4. PATH Order: Which Entry Is Searched First?

In an external executable search via PATH, many shells typically scan directory entries **in order**. An earlier directory can decide the version.

~~~text
PATH=/home/user/tools:/usr/local/bin:/usr/bin

Candidates:
  /home/user/tools/mytool
  /usr/local/bin/mytool
  /usr/bin/mytool

When candidates satisfy search conditions:
  the earlier entry usually wins in PATH search.
~~~

This is a conceptual example. Check which file actually exists/has execute permission, the hash cache, and shell-specific rules before declaring the selected file.

### 4.1. Prepending Differs from Appending

~~~bash
# Bash/POSIX example; illustrative, do not run on user's machine:
# PATH="/opt/new/bin:$PATH"     # prioritizes new directory
# PATH="$PATH:/opt/new/bin"     # prioritizes existing directories
~~~

The two forms can produce different executable selections. Do not edit PATH just to force a result before knowing why a tool needs a particular version.

### 4.2. Empty Entries Can Be Dangerous

In some POSIX PATH search mechanisms, an empty component (such as `::` or leading/trailing `:`) can represent the **current working directory**. That creates risk if the current directory is writable by external parties. Do not create empty entries inadvertently.

### 4.3. Relative Directory Entries Change with `cwd`

`PATH=./bin:/usr/bin` makes the meaning of `./bin` depend on the working directory. For critical services/automation, use trusted absolute directories rather than relative entries or `.`.

### 4.4. PATH Applies Only During Lookups Requiring PATH

If a script invokes `/opt/app/bin/tool` by absolute path, changing PATH order does not alter **that step's** file selection. However, that script/file may go on to invoke other commands via PATH.

### 4.5. Duplicate Names Are Normal, Not Automatically an Error

Package managers and version managers intentionally provide multiple versions. What matters is **which invocation wants which version**, and whether the chosen candidate matches the requirement.

## 5. Bash: Using `type` to See What Kind of Command It Is

In Bash, `type` is a more reliable starting point than defaulting to external `which`. It shows whether the shell classifies a name as an alias, function, builtin, keyword, or file command.

### 5.1. First Commands to Try

~~~bash
# Reads metadata only in the current Bash shell.
type python3
type -a python3
~~~

- `type python3` describes how the shell interprets the command name.
- `type -a python3` can list multiple meanings/candidates, including aliases, functions, builtins, and files in PATH.
- Output depends on Bash, PATH, and the session; do not pre-assume paths.

### 5.2. Illustrative Output

~~~text
python3 is /home/student/venv/bin/python3
python3 is /usr/bin/python3
~~~

This is **hypothetical** output, not the inspection result of the current machine. If a line reports `python3 is a function` or `python3 is aliased to ...`, that is evidence to investigate before looking at the file list.

### 5.3. When It Is an Alias

~~~bash
# Read-only if the python3 alias exists in the session:
alias python3
~~~

Aliases belong to the shell context and are usually defined in profile/startup files. `which` running as an external executable typically does not know the parent shell's aliases.

### 5.4. When It Is a Function

~~~bash
# Read-only if the Bash function exists:
declare -f python3
~~~

A function can add flags, call a version manager, or run a different executable. Reading the function code can explain behavior, though a function can still branch differently depending on input/environment.

### 5.5. When It Is a Builtin

~~~bash
type cd
type export
type printf
~~~

`cd` and `export` are common builtins; `printf` can have both a builtin and an external variant. Do not assume a command is always searched in PATH.

### 5.6. Getting the Command Type

~~~bash
type -t python3
~~~

The output can be `alias`, `keyword`, `function`, `builtin`, or `file`. `file` is only the type; it is not enough to tell where a symlink points or which file actually runs.

### 5.7. Requesting a PATH File Lookup

~~~bash
type -P python3
~~~

`type -P` asks Bash to look up a file command via PATH even when the name has another meaning. However, if a path has been hashed, the reported path can still be influenced by the cached entry. Cross-check `type -a` and `hash` when in doubt.

## 6. Bash and POSIX: `command -v`, `command -V`, `which`

### 6.1. `command -v` Belongs to the Shell

~~~sh
command -v python3
command -V python3
~~~

`command -v` looks up a command name using the calling shell's mechanism and may print a path, a builtin/function name, or an alias description; **it is not guaranteed to always be an absolute executable path**. `command -V` provides more descriptive details depending on the shell.

### 6.2. `which` Does Not Replace `type`

~~~bash
# If the system has the which utility:
which python3
~~~

An external `which` mainly searches PATH file entries and does not know Bash functions/aliases in the parent shell. Some systems provide `which` as a shell alias/function. Do not treat a `which` result alone as definitive proof of what the command will pick.

### 6.3. Checking Whether a Command Can Be Found by the Shell

~~~bash
if command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Shell can resolve python3'
else
    printf '%s\n' 'python3 not found in this context' >&2
fi
~~~

This checks only **resolution**; it does not guarantee the program is the right version or trustworthy; `python3` could point to a shim.

### 6.4. `command -p` Is Not `command -v`

In the POSIX `command` utility, `-p` uses a default search path for certain standard utilities; it does not list the path of arbitrary programs. Distinguish this feature from `-v` and `-V`.

### 6.5. Names Containing Slashes Usually Bypass PATH

~~~bash
# If /usr/local/bin/tool exists:
# /usr/local/bin/tool --help
# ./tool --help
~~~

Bash/POSIX shells typically do not search PATH entries for a name containing a slash. `./tool` not being found does not mean `tool` in PATH is also missing.

### 6.6. Do Not Let External Input Pick Arbitrary Executables

Even if `command -v "$userInput"` resolves a command, that does not prove an application should let the requester **run that command**. Map operation IDs to trusted executables and validate caller permissions.

## 7. Bash Hash Table: Remembered Paths

Bash often remembers the path of certain external commands so it does not search PATH again on every call.

### 7.1. Viewing the Current Cache

~~~bash
# Read-only; hash -t may return nonzero if no entry exists yet.
hash
hash -t python3
~~~

No entry **does not mean the tool is not installed**; Bash may simply never have hashed that name yet, or the cache was cleared.

### 7.2. When a Remembered Path Is Found to Be Outdated

Compare `hash -t`, `type -a`, current PATH, and file metadata. The issue might be the cache, or a function/alias/shim calling another version. Do not guess cache without evidence.

### 7.3. Clear the Cache Only After Recording Sufficient Evidence

~~~bash
# Illustrates an operation changing the Bash session state; deletes no files.
# hash -r
# type -a python3
~~~

`hash -r` makes Bash forget remembered paths for the current session. It **does not uninstall software**, but can cause the next invocation to select a different file.

### 7.4. Reassigning PATH Can Clear Bash's Cache

Bash typically discards hashed paths when `PATH` is reassigned. Thus a session that already modified PATH does not necessarily keep a "stale hash." Other shells have different caching rules; check the running shell version.

### 7.5. A New Shell Is a New Cache Context

Another tab/session/CI step has its own hash table. If the issue reproduces across every new process, investigate the launcher, PATH source, symlinks, or version manager rather than blaming the cache alone.

### 7.6. Cached Path and Actual Executable Still Differ

A cached path can point to a symlink whose target changed or a wrapper deciding runtime per project. Inspecting the cache resolves only the **lookup layer** and does not replace verifying the final process.

## 8. Actual PATH Differs from the PATH You Assume

The `PATH` variable is **process-local**. What you see in a terminal can differ from services, cron, IDEs, containers, SSH, and CI.

### 8.1. Reading the PATH of the Exact Bash Being Checked

~~~bash
# Read PATH. Avoid sharing output if it contains internal paths.
printf 'PATH=%s\n' "$PATH"
~~~

It reflects only this shell process's PATH. An application already running earlier **does not automatically pick up a new PATH** you export in the current tab.

### 8.2. Login, Interactive, and Non-Interactive Differ

Bash loads startup files according to how it was started: login/non-login, interactive/non-interactive, and runtime conditions. Do not assume every invocation reads all `.bashrc`, `.bash_profile`, or `.profile` files. A startup file may also load only when a TTY is present.

### 8.3. Do Not Assume a Script's Interpreter Is Bash

A script with shebang `#!/bin/sh` can run under a different shell; Bash features like arrays, `type -a`, and `hash -t` may not exist or may behave differently. A `#!/usr/bin/env bash` shebang uses `env` to look up Bash in the calling process's PATH.

### 8.4. Service and Automation Environments Differ from Terminals

Cron, systemd, launchd, Windows Task Scheduler, container entrypoints, and CI runners create processes via their own mechanisms. Adding `/opt/tool/bin` to your current shell's PATH does not change the PATH of an already-running service.

### 8.5. Remote Shells and Local Shells Can Use Two Different PATHs

~~~bash
# Illustrative syntax; invoke only authorized servers:
# ssh approved-host 'command -v python3; printf "%s\n" "$PATH"'
~~~

This lookup happens **on the remote host**, using the shell configured by the SSH server. The result is not the laptop's PATH and does not prove the environment of another app/service on the remote node.

### 8.6. IDEs and Integrated Terminals Are Also Child Processes

An IDE may have been launched from a GUI launcher with an old PATH, whereas a standalone terminal was opened after config changes. When an error occurs only in the IDE, investigate the parent launcher/environment rather than just repeating the command in another terminal.

## 9. Bash/POSIX Diagnostic Command Table

| Question | Suggested Command | Limitation |
| --- | --- | --- |
| Does the shell recognize the command? | `command -v NAME` | May return builtin/function/alias |
| How does the shell interpret the name? | `type NAME`, `command -V NAME` | Shell-specific output |
| What candidates exist? | `type -a NAME` (Bash) | May mix alias/function/file |
| What command kind is it? | `type -t NAME` (Bash) | Does not give final executable |
| Where is the file candidate? | `type -P NAME` (Bash) | Need to check hash and path |
| Is there an alias? | `alias NAME` | Current shell aliases only |
| Is there a function? | `declare -f NAME` (Bash) | Function may invoke children |
| What is in the PATH cache? | `hash -t NAME` (Bash) | May be nonzero if not hashed yet |
| What is this process's PATH? | `printf '%s\n' "$PATH"` | Does not reflect other processes |
| Binary version? | `NAME --version` | **Executes the file**, must trust first |
| Shell version? | `printf '%s\n' "$BASH_VERSION"` | Not the version of NAME |

### 9.1. Suggested Observation Sequence

~~~bash
type python3
type -a python3
command -v python3
hash -t python3 2>/dev/null || :
~~~

The last line merely prevents the check sequence from failing when no hash entry exists yet; it does not mean executable verification succeeded. None of these commands invoke `python3`.

### 9.2. When Should You Run `--version`?

Only after verifying that the command/file can be trusted. The `--version` flag still executes the program's code; if a binary was replaced with an untrusted file, running a "read-only" flag can still be dangerous.

## 10. Symlinks, Wrappers, and Shims: The Found Path Is Not the Endpoint

`type -a` or `Get-Command` may point to a launcher file, script shim, or symbolic link. To understand the actual program, you must go one step further.

### 10.1. Symlinks on Linux/POSIX

~~~text
/usr/local/bin/python3 -> /opt/python/current/bin/python3
/opt/python/current/bin/python3 -> /opt/python/3.12.4/bin/python3
~~~

This is an illustrative chain. A symlink can have multiple levels, a relative target, or be altered during package/version manager updates.

### 10.2. Reading Link Information Only

~~~bash
# Only when the target path/file is verified:
# ls -l -- /usr/local/bin/python3
# readlink -- /usr/local/bin/python3
~~~

`readlink` has variants across GNU, BSD, and macOS; the `-f` flag to canonicalize is not portable across all systems. If using `realpath`, verify that the tool exists and its semantics.

### 10.3. Looking Only at `realpath` Does Not Reveal the Actual Running Executable

A script containing `#!/usr/bin/env python3` uses `env` to locate the interpreter; a wrapper may start Node or a Java runtime. A file named `python` might be a shell script selecting an interpreter per project. Use both file identity and **wrapper/source contents you are authorized to inspect** when needed; do not execute untrusted files.

### 10.4. File Type Helps Distinguish Binaries from Scripts

~~~bash
# If the file exists and metadata read permissions are available:
# file -- /path/to/candidate
# stat -- /path/to/candidate
~~~

`file`/`stat` syntax differs across GNU/BSD/Windows; do not reuse flags verbatim across all OSes. These commands report metadata/type and do not confirm a program lacks malicious behavior.

### 10.5. A Shebang Can Trigger Another Lookup

~~~text
#!/usr/bin/env python3
~~~

When a script runs via the Unix shebang mechanism, `env` can look up `python3` in the newly created process's PATH. Thus **script path** and **interpreter path** are two distinct entities, and evidence must be recorded for both.

### 10.6. Scripts Can Invoke Other Commands via PATH

A trusted wrapper script might write `exec python3 "$@"` and depend on PATH at runtime. If PATH is shadowed, the wrapper can call the wrong binary even though the wrapper itself has an absolute path.

### 10.7. Version-Manager Shims Can Select by Directory

Tools such as pyenv, asdf, rbenv, nvm, conda, or similar launchers can decide the executable/runtime based on workspace, config, or environment variables. The same shim path can lead to a different version after `cd`-ing into another repo. Check the **effective interpreter**, not just the shim.

## 11. Permissions, Provenance, and Spoofed Executables

A file candidate may exist yet be untrusted or unrunnable.

### 11.1. OS Permissions Are a Separate Condition

On Unix, execute permission, mount options, interpreter availability, and OS security policies can all cause an invocation to fail. Being in PATH does not mean a file has execute permission; a symlink may point to an unreadable/unexecutable target.

### 11.2. What Is PATH Hijacking?

If a directory writable by an untrusted party sits **before** a directory containing a trusted tool in PATH, a file with the same name placed there can be found first by the shell. Risk depends on shell search rules, permissions, filenames, and the executor's context.

### 11.3. Diagnose Order and Permissions, Do Not Run Suspicious Files

~~~text
PATH=/home/shared/bin:/usr/bin
Candidate "backup-tool": /home/shared/bin/backup-tool
Expected trusted path: /usr/bin/backup-tool
~~~

This hypothetical example calls for checking ownership/ACL/source of the first file, rather than **running it immediately** to check its version.

### 11.4. Trusted Absolute Paths Reduce Ambiguity

For sensitive automation, you can use absolute paths whose provenance and permissions have been deployed/verified, or an operation-to-binary allowlist. Still, symlinks along that path, package updates, dynamic load dependencies, and file replacement can still affect integrity.

### 11.5. Root/Administrator Privileges Increase Impact

A high-privilege service using a PATH containing a directory writable by a less-trusted party is a risky configuration. Do not fix it by granting broader write/execute permissions; consider reducing privileges, pinning executables, and controlling PATH directories.

### 11.6. Verifying File Identity per Policy

An application with supply-chain requirements may verify package origin, digital signatures, digests, ownership, and expected releases. **A digest alone does not prevent** races where a file is swapped after verification; use deployment mechanisms and filesystem permissions that prevent unintended modification of executable files.

### 11.7. DLL/Shared-Library Lookup Is a Separate Layer

Resolving an executable via PATH is not the same as locating shared libraries/DLLs that the executable loads later. The right binary file can still load the wrong library/runtime due to `LD_LIBRARY_PATH`, `DYLD_*`, DLL search order, RPATH, or respective OS policies. Investigate this as a separate dependency layer when necessary.

## 12. PowerShell: What Does `Get-Command` Find?

In PowerShell, `Get-Command` is the primary tool to see how PowerShell identifies a command, including aliases, functions, cmdlets, scripts, and external applications. It is not completely equivalent to Unix `which` or Windows `where.exe`.

### 12.1. Checking a Command Name

~~~powershell
# Read-only command discovery in the current PowerShell.
Get-Command python
Get-Command python -All
~~~

- `Get-Command python` returns the result per PowerShell's command-discovery rules.
- `Get-Command python -All` lists **multiple matching commands**, potentially including aliases/functions/applications.
- Do not assume the first result of `-All` is "the executable CMD would run" or "the file an app process already launched earlier."

### 12.2. Inspecting Useful Properties

~~~powershell
Get-Command python -All |
    Select-Object Name, CommandType, Source, Path, Definition
~~~

The `Path` property is generally meaningful for external application/script command info, not for every alias/function/cmdlet. `Definition` for an alias or function may be the target name/script body; `Source` has semantics specific to CommandType, so **do not treat a single property as the absolute executable path in every case**.

### 12.3. Listing External Applications Only

~~~powershell
Get-Command python -All -CommandType Application |
    Select-Object Name, Path, Source
~~~

This command is useful for viewing **executable candidates** PowerShell detects, yet it does not prove a bare `python` call isn't shadowed by an alias/function. Check `Get-Command python -All` first.

### 12.4. Aliases/Functions/Cmdlets Are Distinguished

~~~powershell
Get-Command Get-ChildItem
Get-Command dir
Get-Command where
~~~

In many PowerShell sessions, `dir` is an alias for `Get-ChildItem`; `where` is usually an alias for `Where-Object`, **not the Windows `where.exe` utility**. So if you want the Windows locator, write `where.exe` explicitly.

### 12.5. Functions Defined with the Same Name as a Program

If a `python` function is created by a profile/module, PowerShell can choose the function instead of the executable when invoking the bare name. `Get-Command -All` helps reveal name collisions; a function might wrap the real tool or another version.

### 12.6. Module Auto-Loading and Command Discovery

PowerShell has module command discovery/auto-loading, so invoking a command can trigger a module to load per configuration rather than just searching PATH. Therefore, a file list from `where.exe` does not describe the whole way PowerShell selects commands.

## 13. PowerShell: Which Process's Environment Is PATH?

### 13.1. Viewing PATH in the PowerShell Process

~~~powershell
# May reveal internal paths: read only in authorized environments.
$env:PATH
~~~

`$env:PATH` is the current process environment. It does not automatically reflect all Machine/User PATH registry values or the PATH of processes launched earlier.

### 13.2. Splitting PATH Entries on Windows

~~~powershell
$env:PATH -split [Regex]::Escape([IO.Path]::PathSeparator)
~~~

`[IO.Path]::PathSeparator` is the PATH separator character for the current .NET platform (usually `;` on Windows and `:` on Unix-like systems). Use the OS-appropriate method; do not apply semicolons when PowerShell runs on Linux.

### 13.3. Process/User/Machine Scopes

On Windows, a process's environment is typically constructed from user/machine/launcher sources when the process starts. You can observe:

~~~powershell
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

Values are not necessarily identical; a process may have been created before Machine/User PATH changed. On Unix-like .NET, User/Machine environment scopes have different rules/capabilities; do not assume this is a unified API for all Linux environments.

### 13.4. PowerShell Profiles Also Depend on Host and Scope

A profile for Windows PowerShell 5.1 can differ from PowerShell 7 or the VS Code integrated terminal. A script running in a scheduled task/service does not automatically read interactive profiles. Identify the shell executable and `$PROFILE` of the **session under investigation**, rather than assuming all environments share them.

### 13.5. Modifying PATH in One PowerShell Does Not Modify Other Processes

~~~powershell
# Example, do not execute:
# $env:PATH = 'C:\ApprovedTools;' + $env:PATH
~~~

This modifies the **current PowerShell process** and can be inherited by children spawned afterward. It does not modify the environment of a running service or an already-open terminal.

### 13.6. Command Not Found May Stem from Aliases, Modules, Executable Paths, or Permissions

Instead of reflexively "adding the install folder to PATH," check `Get-Command`, host architecture, aliases/functions, PowerShell version, parent launcher, and permissions first.

## 14. PowerShell: Verifying the Exact Executable a Native Application Receives

### 14.1. With an Explicit Path, Use the Call Operator

~~~powershell
# Illustrative only; do not run untrusted files:
# $exe = 'C:\Program Files\Approved\tool.exe'
# & $exe --version
~~~

`&` allows invoking executable paths containing spaces and passing explicit arguments. If you only want to read metadata, use `Get-Item -LiteralPath` instead of executing.

### 14.2. Calling a File Differs from Calling a Bare Name

~~~powershell
# These two statements can choose differently when PATH/alias/function differs:
# python --version
# & 'C:\Python\python.exe' --version
~~~

Calling with an explicit path bypasses selecting the `python` name among candidates. However, that file could still be a launcher or load different DLLs/runtimes.

### 14.3. Inspect File Metadata Before Running

~~~powershell
# Use only when the path is verified and you have read permission:
# Get-Item -LiteralPath 'C:\Approved\tool.exe' |
#     Select-Object FullName, Length, LastWriteTime, Attributes
~~~

`LastWriteTime` is not a security signature; ACLs/owner and package provenance provide stronger trust evidence. Windows has code-signing/Authenticode with policy validation conditions to consider separately.

### 14.4. `Get-Command` Differs from Running Processes

PowerShell may show a new file after PATH changes, while an older service process still holds its previously launched image. `Get-Command` speaks to **current resolution capability**, not directly inspecting a running process binary.

### 14.5. PATH Does Not Dictate Every GUI Application

Windows has launch mechanisms such as file associations, App Paths registry keys, Start Menu shortcuts, MSIX/App Execution Aliases, or application-specific launchers. Those mechanisms are not equivalent to finding files with `Get-Command -CommandType Application` or `where.exe`.

### 14.6. Native Exit Status Is Supplementary Evidence

Once authorized to run a trusted program, capture `$LASTEXITCODE` immediately after the native command, cross-check version output and program-specific runtime identity. Do not treat command type/path as sufficient proof if the app has multiple internal modes.

## 15. PowerShell on Linux/macOS Differs from Windows PowerShell

PowerShell 7 is cross-platform; command discovery logic is performed by PowerShell, yet executable suffixes, case sensitivity, PATH syntax, and OS process APIs differ by platform.

### 15.1. `where.exe` Is Not Present by Default

~~~powershell
# Available on Windows:
# where.exe python

# More portable for PowerShell command discovery:
Get-Command python -All
~~~

`where.exe` is a Windows utility and normally does not exist on Linux/macOS. Pick the tool suited to the platform.

### 15.2. Splitting PATH by Platform

~~~powershell
[IO.Path]::PathSeparator
$env:PATH -split [Regex]::Escape([IO.Path]::PathSeparator)
~~~

On Windows this is typically `;`, and on Unix-like systems `:`. You still need to check whether the current process PATH contains empty or relative entries.

### 15.3. Executable Scripts on Linux Need the Right Shebang/Permissions

A `.ps1` run via `pwsh -File` differs from the OS executing the script directly. Inspect the shebang/execute bit and `pwsh` executable path when the invocation uses a Unix process launcher.

### 15.4. Check Shell Version Before Assuming Behavior

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
~~~

Version differences can affect native argument passing, command discovery, profile paths, and startup behavior. Do not assume a Windows PowerShell 5.1 script will run identically on PowerShell 7 on Linux.

### 15.5. Name Collisions Do Not Happen Only in PATH

PowerShell aliases/functions/modules can shadow native program names on Unix-like OSes too. Thus `Get-Command -All` remains important even without `PATHEXT`.

## 16. Windows CMD: What File Candidates Does `where.exe` Find?

In CMD, `where.exe` searches for files matching a name/pattern from the current directory and PATH per utility rules. It is very useful, yet **does not guarantee every launcher/shell will run that file**.

### 16.1. Observation Commands

~~~bat
@echo off
where.exe python
where.exe node
where.exe git
~~~

If a name is not installed or is outside the search scope, the utility may return nonzero. These are example commands; do not assume the programs are present.

### 16.2. Distinguishing CMD `where` from PowerShell `where`

- In CMD, `where` is usually the name of `where.exe`.
- In PowerShell, `where` is usually an alias for `Where-Object`.
- When you want to invoke the Windows locator from PowerShell, write `where.exe` explicitly.

### 16.3. Multiple Different Candidates

~~~text
C:\Users\sample\Apps\Python312\python.exe
C:\Users\sample\AppData\Local\Microsoft\WindowsApps\python.exe
~~~

This is **hypothetical output**. The `python.exe` file under WindowsApps may be an app execution alias/launcher, not the final interpreter. `where.exe` also does not list PowerShell functions/aliases.

### 16.4. Current Directory Plays a Role

CMD and several Windows command lookup mechanisms may inspect the current directory, unlike the simple "PATH-only search" assumption on many Unix shells. A file with the same name in the working directory can be a candidate and is a risk if the directory is untrusted.

### 16.5. CMD Internal Commands Are Not Files

`dir`, `cd`, `echo`, and `set` are commonly CMD internal commands. `where.exe dir` is not the tool to determine which builtin will run, because `where` only searches files.

### 16.6. `where.exe` Is Not Provenance Verification

A path reported by `where` does not automatically mean the file is digitally signed, from the right publisher, of the right architecture, or untampered. Check ownership/ACL, source package/signature/digest per policy before running suspicious files.

## 17. Windows `PATHEXT` and Executable Suffixes

On Windows/CMD, `PATHEXT` typically lists extensions considered when calling a command without an extension, such as `.COM`, `.EXE`, `.BAT`, and `.CMD` per configuration.

### 17.1. Checking PATH and `PATHEXT` in CMD

~~~bat
@echo off
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
~~~

Output may contain internal paths. This is the environment of the **current CMD process**, not reflecting other service processes.

### 17.2. Checking in Windows PowerShell

~~~powershell
$env:PATH
$env:PATHEXT
~~~

On Linux/macOS with PowerShell 7, `PATHEXT` may not exist or lack its Windows role; do not assume identical semantics.

### 17.3. Same Name, Multiple Extensions

~~~text
C:\Tools\report.exe
C:\Tools\report.cmd
C:\Tools\report.bat
~~~

Calling `report` may choose differently depending on `PATHEXT`, directory order, shell, and API. For automation scripts requiring a specific file, consider a verified **absolute path with extension**.

### 17.4. Batch Files Are Not Native Executables

`report.cmd` is a script processed by CMD. The found file might only be a wrapper calling `report.exe`, Java, Python, or another tool. Inspect the wrapper logic/actual process when diagnosing version mismatches.

### 17.5. `PATHEXT` Is Not Used Identically by All Windows APIs

`where.exe`, CMD, PowerShell, `CreateProcess`, ShellExecute, and application launchers have different search rules. Do not assume a single result from `where` represents how **every** launcher selects files.

### 17.6. Do Not Edit `PATHEXT` to Mask Errors

If a script needs `tool.exe` yet lookup resolves `tool.cmd`, verify the design/dependency instead of arbitrarily moving `.CMD` to the front of `PATHEXT`. That change can affect many other commands.

## 18. CMD Session, PATH, `cwd`, and Exit Status

### 18.1. Capturing the Current CMD Context

~~~bat
@echo off
cd
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe python
~~~

`cd` reports the current working directory. `where.exe` shows file candidates in this context, not the executable running in another Windows Service.

### 18.2. `SET` Modifies the CMD Process's Environment

~~~bat
rem Illustrative only; DO NOT edit system PATH:
rem set "PATH=C:\Approved\Tools;%PATH%"
~~~

Child processes created afterward may inherit the new value; already-running services/tasks are not updated automatically. `setx` and GUI environment settings have separate persistent scopes; do not use them as a first diagnostic command.

### 18.3. Percent Expansion and Delayed Expansion

CMD expands `%PATH%` at parse time. Inside a `(...)` block, expansion can happen before an inner `set` actually updates the variable; `!PATH!` when delayed expansion is enabled has different timing. Do not write scripts modifying PATH based on a misunderstanding of expansion.

### 18.4. `ERRORLEVEL` Is Not a Single Error Table

CMD stores command status; `if errorlevel N` is a **>= N** comparison, not equal to N. Do not use one generic code to declare "program not found" when it could also be permission denied, shell parsing, or an exit code returned by the executable itself.

### 18.5. App Execution Aliases

A `python.exe` in the WindowsApps folder may be an alias/launcher associated with the Microsoft Store rather than the Python interpreter you intended. When spotted, inspect Windows App Execution Aliases settings and the real interpreter folder per policy.

### 18.6. File Associations, App Paths, and GUI Launching

Windows Shell/Explorer/Run dialog can launch apps via App Paths registry entries, shortcuts, or file associations. Being able to open an application via GUI does not prove CMD/PowerShell can locate that name via PATH search.

### 18.7. Different Results Between CMD and PowerShell Are an Important Signal

If CMD `where.exe python` returns file A while PowerShell `Get-Command python -All` shows alias/function/file B, **do not edit PATH right away**. Record shell/process/version, all candidates, precedence, and launcher before drawing conclusions.

## 19. Python: Finding the Right Interpreter, Not Just the Name `python`

One of the most common mistakes is installing a package into Python A while running the program with Python B. `python`, `python3`, `py`, `pip`, and `pip3` can point to **different launchers/interpreters**.

### 19.1. Query the Shell First, Interpreter Second

In Bash:

~~~bash
type -a python python3 pip pip3
command -v python3
~~~

In PowerShell:

~~~powershell
Get-Command python, python3, pip -All |
    Select-Object Name, CommandType, Path, Source
~~~

Both sets of commands perform only command discovery; they do not launch the Python interpreter.

### 19.2. The Real Interpreter Reports Itself via `sys.executable`

Once the file is verified trustworthy and you are **permitted to run Python**, you can ask:

~~~bash
python3 -c 'import sys; print(sys.executable)'
~~~

Hypothetical output example:

~~~text
/home/student/.venvs/report/bin/python3
~~~

`sys.executable` is the executable path of the Python interpreter per runtime information; it is good evidence of the **interpreter used by that process**, though it does not by itself verify signatures or distinguish every launcher/symlink target.

### 19.3. `sys.prefix` and `sys.base_prefix` for Virtual Environments

~~~bash
python3 -c 'import sys; print("exe:", sys.executable); print("prefix:", sys.prefix); print("base:", sys.base_prefix)'
~~~

With standard `venv`, `sys.prefix != sys.base_prefix` usually indicates the interpreter is running inside a virtual environment. Other environment systems like conda or custom runtimes may have different semantics; do not treat this as a detector for every Python environment type.

### 19.4. `python -m pip` Binds `pip` to the Exact Interpreter

~~~bash
# Run only when Python/interpreter is verified:
# python3 -m pip --version
~~~

Use `python3 -m pip` to invoke the `pip` module of the **exact interpreter chosen by `python3`**. `pip --version` could come from a different executable/shim appearing earlier in PATH.

### 19.5. Installing Packages Also Needs the Right Interpreter

~~~bash
# Illustrative, DO NOT require installing packages in this lesson:
# /path/to/approved/venv/bin/python -m pip install package-name
~~~

To repair a project venv, use that venv's interpreter path, requirements/lockfile, and dependency policy. Do not run `sudo pip install` or alter system Python as an automatic diagnostic step.

### 19.6. Virtual Environment Activation Does Not Affect Every Process

`source .venv/bin/activate` typically modifies PATH and a few variables in the current shell; already-running processes or other terminals do not pick it up automatically. On Windows, activation differs between CMD/PowerShell. You do not need to activate to run the **exact interpreter path** if you already know it.

### 19.7. Python Launcher on Windows

On some Windows machines with the classic Python launcher, `py -0p` can list Python installations known to the launcher. However, not every machine/launcher version shares the same syntax, and newer Python install managers may differ. Use it only after verifying what `py` is.

### 19.8. `pip --version` and Import Location Are Two Pieces of Evidence

`python -m pip --version` typically shows the pip package path/interpreter; meanwhile, actual modules can be imported from paths influenced by `sys.path`, `PYTHONPATH`, project working dir, or installed packages. When encountering `ModuleNotFoundError` or importing the wrong version, inspect both the interpreter and the **module search path**.

## 20. Node.js, npm, and CLI Shims

In the Node.js ecosystem, `node`, `npm`, and CLIs like `eslint` or `tsc` can be resolved from different PATH locations, via version-manager shims, or `node_modules/.bin`.

### 20.1. Determine Command Lookup First

~~~bash
# Bash: check only where candidates are located
type -a node npm
~~~

~~~powershell
# PowerShell: inspect all command candidates
Get-Command node, npm -All |
    Select-Object Name, CommandType, Path, Source
~~~

A command named `npm` may be a shell/batch shim invoking Node.js, not necessarily a native binary.

### 20.2. The Node Runtime Can Report Its Own Executable Path

~~~bash
# Run only when the node executable is trusted:
# node -p 'process.execPath'
~~~

`process.execPath` is runtime information about the process's Node executable; combine it with `process.version` when you need the version. This is helpful if PATH points to a version-manager shim.

### 20.3. `node_modules/.bin` Is a Separate Lookup Layer

Npm scripts usually prepend directories like `node_modules/.bin` to PATH during execution, so `eslint` invoked through an npm script may be the **local dependency binary**, whereas `eslint` in a terminal outside the repo is a different global tool.

### 20.4. Version Managers Change Selection per Shell/Project

nvm, fnm, volta, asdf, and other tools can alter PATH, use shims, or select Node per project. To reproduce an issue, record the tool manager/version, current directory, repo config, and the actual interpreter invoked.

### 20.5. Do Not Use `npx` as a Harmless Observation Command

Some ways of using `npx`/package executors can download/install/run packages if a local binary is missing, depending on the tool/version/options. In sensitive environments, **do not arbitrarily run `npx TOOL --version`** just to check whether a tool exists. Use command lookup and local package metadata you are allowed to inspect.

### 20.6. CLI Shims Can Select Different Executables per Platform

On Windows, npm usually creates `.cmd`/`.ps1` shims; PowerShell, CMD, and Bash in WSL may invoke them differently. A global npm install does not guarantee a CI/Linux container has the same shim.

## 21. Java, Go, Rust, and Tools with Launchers

### 21.1. Java Launcher and Runtime

`java` on PATH can point to a JDK/JRE directory, symlink, or wrapper. Commands like `java -version` and `java -XshowSettings:properties -version`, when permitted to run, provide runtime information, though output must be interpreted per version/OS; do not run them on untrusted files.

### 21.2. `JAVA_HOME` Does Not Prove Command Resolution

`JAVA_HOME` may point to one JDK while `java` on PATH points to another. Build tools such as Maven/Gradle/IDEs may use Java via their own launcher/settings. Inspect `JAVA_HOME`, `Get-Command java`/`type -a java`, and the runtime the **actual build process** used.

### 21.3. Go/Rust Toolchains Have Separate Executables and Wrappers

`go`, `cargo`, and `rustc` can reside in home toolchain directories or shims, while the compiled application is a different file produced at build output. PATH picking a toolchain does not prove a deployed app binary was built with that toolchain; use build metadata/reproducibility when required.

### 21.4. `java` Command Differs from Java Application Image

`java -jar service.jar` starts a JVM; the file chosen by PATH is `java`, while application logic lives in the JAR. Diagnosing "which Java does the service use?" requires the JVM process path and JVM properties, not just the JAR's directory.

### 21.5. Build-Tool Wrapper Scripts Can Pin Runtimes

Wrappers like `./gradlew` or `./mvnw` do not use PATH to locate that script file, yet may look up Java/toolchains from environment or config files inside. Thus "the wrapper script has the right path" is not enough to explain the runtime.

### 21.6. Package-Manager Aliases and Desktop Launchers Are Not Always PATH Files

Some systems use symlinks via package alternatives; Windows has file associations, App Execution Aliases, and MSIX shims; macOS has app bundles. For GUI applications, the launch path from Finder/Explorer can differ from CLI resolution; inspect the launcher chain.

## 22. Verifying a Running Process Instead of Only Looking Up Current Commands

If an issue occurs in an **already-running process**, checking PATH in a terminal right now is only indirect evidence. Distinguish expected lookup from the actual process's executable image.

### 22.1. Linux: `/proc` Can Help Observe Process Paths

~~~bash
# Read-only sample, replace PID with an authorized process:
# ls -l /proc/PID/exe
# readlink /proc/PID/exe
~~~

On Linux, `/proc/PID/exe` is typically a special symlink pointing to the process's executable image. View permissions depend on OS/security settings, PID namespace, and procfs mount. If the PID belongs to a Python script, this path is usually the **Python interpreter**, not the `.py` filename.

### 22.2. Evidence Limitations of Linux `ps`

~~~bash
# Read-only sample:
# ps -p PID -o pid,ppid,comm,args
~~~

`args` can be modified by the process or insufficient to confirm file identity; `comm` has length/semantic limits. PIDs can be reused. Use start time/container identity or procfs when you need to distinguish processes.

### 22.3. Windows: `Get-Process` Can Provide `Path`

~~~powershell
# Query only processes you are authorized to inspect:
# Get-Process -Id 1234 | Select-Object Id, ProcessName, Path, StartTime
~~~

`Path`/`StartTime` can be empty or denied depending on permissions, 32/64-bit context, and process protection. Do not treat an empty value as proof the process has no executable.

### 22.4. Interpreter Image Differs from Script/Module

If a process was launched via `python app.py`, the OS process executable is usually the Python binary. The script path must be obtained via arguments/app diagnostics, not inferred from `/proc/PID/exe`. Similarly, `java -jar` points to the JVM binary, while app code is in the JAR.

### 22.5. Container PID Namespace and Host PID Can Differ

An app may be PID 1 inside a container yet have a different host PID; if running commands from the host, map the exact process/container. `docker exec env` or `kubectl exec env` creates a new process and **does not measure the runtime environment of the old application process**.

### 22.6. Process Metadata Can Be Sensitive

Arguments/environment sometimes contain tokens or internal endpoints. Do not dump entire `/proc/PID/environ` or full process command lines into public reports. Extract only necessary fields, redact per policy, and retain least-privilege access.

## 23. SSH, Containers, Kubernetes, and CI: Which Context Does PATH Belong To?

PATH errors are often actually **executing-in-the-wrong-place** errors. Local terminal, SSH remote shell, container shell, Pod app process, and CI runner can each have different PATHs, `cwd`s, and users.

### 23.1. SSH Remote Commands Do Not Use the Laptop's PATH

~~~text
Local laptop (Bash)
     |
     +-- ssh approved-node 'command -v python3'
                |
                v
       Remote shell / account / PATH
~~~

If the remote output reports `/usr/bin/python3`, that is the result in the **remote shell**. An application running inside a container on that node can still receive a different interpreter or have no Python at all.

### 23.2. Docker CLI Context Matters

~~~bash
# Inspect metadata only when authorized:
# docker context show
# docker ps
~~~

The Docker CLI can point to a local daemon, a remote daemon, or a Docker Desktop backend. Identify the right context/daemon/container before concluding which image or file a container uses.

### 23.3. `docker exec` Creates a New Process in the Container

~~~bash
# Illustrative only; requires container with /bin/sh and exec permission:
# docker exec APPROVED_CONTAINER /bin/sh -c 'command -v python3; printf "%s\n" "$PATH"'
~~~

This command reads the PATH of the **new exec shell**, which does not necessarily match the PATH or `cwd` of the previously started app process. Minimal/distroless containers may lack `/bin/sh`; missing a shell does not mean the app is broken.

### 23.4. `kubectl exec` Must Target the Exact Pod and Container

~~~bash
# Syntax sample, do not run without permission:
# kubectl exec -n training POD -c app -- /bin/sh -c 'command -v python3'
~~~

You need the cluster context, Kubernetes namespace, Pod, and container. A Pod may have sidecars; `kubectl exec` into a sidecar can yield a completely different PATH from the app. `--` separates `kubectl` flags from the command run inside.

### 23.5. Kubernetes App Config Differs from a Shell

An app may receive env vars via Pod spec and alter them in its entrypoint, load config files, or use CLI flags. `kubectl exec env` is the environment of the new exec process and does not prove which executable the app is running.

### 23.6. CI Runners Have Per-Step/Per-Job PATHs

A CI runner can install a tool via a setup action, use a virtual environment, or add local package bins to PATH **only for specific steps**. When behavior differs from local, record toolchain image/version, shell used per step, `cwd`, and command discovery output inside the exact failing step.

### 23.7. Container Image Paths Differ from Host Paths

The host having `/usr/local/bin/python3` does not mean the image has that file. A container image may contain only a compiled app and have no Python/Bash/`which`. The host's PATH is not automatically mounted or exported into the container.

### 23.8. WSL and Windows Differ

Windows PowerShell `Get-Command python` and WSL Bash `type -a python3` query two different OS/process contexts. A Windows-style path `C:\Python` does not automatically become Linux `/usr/bin`, even though interoperability may support certain paths per configuration.

## 24. From Generic Error to Root Cause: Symptom Matrix

| Symptom | Main Possibilities | Appropriate Verification |
| --- | --- | --- |
| `command not found` | Directory missing from PATH; wrong shell; typo | `type -a`, `command -v`, process PATH |
| `Permission denied` | File/mount/ACL lacks permission; interpreter | File identity, OS access, mount flags |
| `Exec format error` | Wrong architecture/format, shebang | File type, platform/ABI |
| Bash runs old version | PATH precedence, alias/function, cache, shim | `type -a`, `hash -t`, real path |
| PowerShell runs cmdlet instead of exe | Alias/function/cmdlet collision | `Get-Command -All` |
| CMD finds exe, PowerShell doesn't | Different process PATH, alias/module, PATHEXT | Both `where.exe` and `Get-Command` |
| `which` and `type` disagree | Shell function/alias/builtin | `type -a`, `command -V` |
| `pip` installs into wrong Python | `pip` wrapper belongs to different env | `python -m pip`, `sys.executable` |
| Python version changes on `cd` | Version-manager shim/project config | `cwd`, manager, `sys.executable` |
| npm script differs from terminal | `node_modules/.bin` PATH injection | Script environment, command path |
| `java` on PATH mismatches `JAVA_HOME` | Launcher precedence, tool-specific Java | PATH vs build process runtime |
| Windows Python opens Store | App Execution Alias stub | `Get-Command -All`, WindowsApps path |
| Tool fails only in IDE | IDE parent env / integrated terminal | Inspect launcher/terminal process |
| Tool fails only in cron/systemd | Different service PATH/identity | Service unit/start context |
| `docker exec` has tool, app doesn't | Different process env or app path | Container spec + app runtime |
| Kubernetes Pod differs across nodes | Image/config/node architecture | Pod placement, image/version |
| Container app has no shell | Distroless/minimal image | Logs/metrics/approved debug method |
| Unexpected symlink target | Alternatives/version manager/update | Link chain, owner, package origin |
| Candidate in writable dir | PATH hijacking risk | Directory ACL/order/ownership |
| PATH changed but service unchanged | Process environment snapshot | Process start time/launcher |
| Right executable but DLL fails | Dependency lookup/runtime library | DLL search/RPATH/env/loader logs |
| `--version` right but app wrong | Wrapper picks per-project runtime | Runtime/app diagnostics and arguments |

### 24.1. Do Not Edit PATH When the Error Is Permission Denied

If the right executable was already found yet the OS denies execution, adding that directory to PATH repeatedly will not help. Evaluate filesystem mode/ACL/mount policy, interpreter availability, and process identity.

### 24.2. Do Not Edit PATH When the App Has Been Running for a Long Time

A new PATH in a terminal cannot replace the loaded image of an old process. When an app executable needs updating, perform a controlled rollout/restart per procedure, rather than just editing profiles.

### 24.3. Do Not Guess from a Single Version Output Line

A wrapper may print the version of a manager, launcher, or another runtime. If a pipeline needs to prove which binary was used, save **context + resolved path + final process evidence**.

### 24.4. Do Not Publicly Expose Credentials via Metadata

PATH and command arguments can contain usernames, repository paths, or tokens when launchers use URLs/flags. Extract only needed fields and redact before sharing.

## 25. Read-Only Labs: Comparing What the Shell Actually Picks

These labs require no root/Administrator privileges and **do not require installing packages, changing PATH, creating files, or executing unverified programs**. Choose a program that **actually exists and is authorized for observation** on the study machine; `python3` or `python` are merely sample names.

### 25.1. Bash Lab: First Three Questions

~~~bash
# Builtin/query commands; even if python3 is absent, the result is useful.
type python3
type -a python3
command -v python3
~~~

Answer sheet:

| Question | Record Based on Output |
| --- | --- |
| Which kind did the shell select? | alias/function/builtin/file/not found |
| How many candidates were reported? | Count the `type -a` results |
| Are there different paths? | No / Yes: which paths |
| Need to check cache? | If signs of a stale path exist |
| Proven the actual running interpreter yet? | Not yet: this is only command discovery |

### 25.2. Bash Lab: Builtins and External Names

~~~bash
type cd
type printf
command -v printf
~~~

`printf` is commonly a builtin. If the system also has an external variant, `which printf` output may point to another file. This demonstrates why `which` cannot replace `type`.

### 25.3. PowerShell Lab: Aliases Differ from Applications

~~~powershell
Get-Command where -All |
    Select-Object Name, CommandType, Definition
Get-Command where.exe -All |
    Select-Object Name, CommandType, Path
~~~

In common Windows PowerShell, `where` is an alias for `Where-Object`, while `where.exe` is the native executable. If the platform lacks `where.exe`, record the actual result rather than editing PATH.

### 25.4. Windows Lab: Two Different Questions

~~~powershell
Get-Command python -All |
    Select-Object Name, CommandType, Path, Source
# On Windows only, if where.exe exists:
# where.exe python
~~~

First question: which commands does PowerShell know about? Second question: which files does the Windows locator find? Compare them without **merging them into a single resolution algorithm**.

### 25.5. PATH Lab: Only Count Entries, No Need to Publish Full PATH

~~~powershell
# PowerShell (cross-platform):
$paths = $env:PATH -split [Regex]::Escape([IO.Path]::PathSeparator)
"Number of PATH entries: $($paths.Count)"
~~~

Many PATH entries are neither good nor bad on their own. When checking trust, inspect order and ACLs within authorized bounds without sharing full contents to unsafe places.

### 25.6. Simulated Analysis Lab: Two Candidates

~~~text
PATH=/home/student/bin:/usr/bin
/home/student/bin/tool        exists, executable
/usr/bin/tool                 exists, executable
Alias tool                    absent
Function tool                 absent
Bash hash entry               absent
~~~

**Expected answer:** Under typical PATH search, the shell will likely pick `/home/student/bin/tool` first. Yet to verify **reality**, you must run the command-resolution query in the exact shell, inspect file trust, and determine whether the tool has a wrapper/symlink or another interpreter.

### 25.7. Version Lab: Only When the File Is Trusted

~~~bash
# After verifying the interpreter is authorized to run:
# python3 -c 'import sys; print(sys.executable)'
~~~

Compare the output with `type -a python3`. If `sys.executable` differs from the initial candidate, there may be a shim/redirect/interpreter-level behavior; investigate rather than treating a mismatch as an automatic error.

### 25.8. What Do the Labs Not Prove by Themselves?

- They do not prove which file a running service process uses.
- They do not prove a file is safe just because it has a path or `--version`.
- They do not prove a container's environment using host shell commands.
- They do not prove `pip` installs packages into the interpreter running the app.
- They do not prove a GUI launcher uses PATH the same way CMD/PowerShell does.

## 26. Runbook: Verify the Right Executable Before Changing Configuration

The runbook below prioritizes **read-only evidence collection**, identifies the cause, and only then proposes changes under approved authorization. Not all steps are mandatory on every system; select the branch matching the actual shell/process.

### 26.1. Phase A — Define Target and Scope

1. Record the **exact command name**, case, options, and observed error.
2. Record the OS and executing shell: Bash, POSIX sh, which PowerShell version, CMD, or a custom launcher.
3. Record `cwd` and when the process/shell was created if known.
4. Record user/process identity and local/remote/CI/container context if applicable.
5. Identify **which version** the user wants (version, package, checksum, toolchain) per project requirements.
6. Do not run suspicious files just to try `--version`; verify origin and permissions first.

### 26.2. Phase B — Ask What the Shell Selects

7. Bash: use `type -a NAME`, `command -v NAME`, `hash -t NAME` when applicable.
8. PowerShell: use `Get-Command NAME -All`, inspect `CommandType` and `Path/Definition`.
9. CMD: use `where.exe NAME`, inspect `PATH`, `PATHEXT`, current directory, and whether it is an internal command.
10. Check aliases/functions/builtins; do not assume every name picks a file in PATH.
11. If multiple candidates exist, record their order and the specific selection rules of the shell/launcher.
12. Do not edit PATH before saving current evidence, to avoid losing reproducibility.

### 26.3. Phase C — Verify File and Source

13. If there is a path, check whether it is an executable, symlink, script, launcher, or shim.
14. Follow the symlink chain/version-manager configuration with platform-appropriate **read-only** tools.
15. Check owner, ACL/mode, whether untrusted parties can write to it, package origin, and signatures/digests when policy requires.
16. For scripts, check the shebang/interpreter and whether child commands also look up PATH.
17. On Windows, check `.exe`/`.cmd`/`.bat` suffixes, `PATHEXT`, App Execution Aliases, and launchers.
18. For Python/Node/Java, verify the specific runtime identity once authorized to run the trusted binary.

### 26.4. Phase D — Cross-Check Running Processes

19. If the failure belongs to a service/daemon, get the process ID/start time and image/interpreter identity from authorized OS/app diagnostics.
20. Determine whether the process started before or after the PATH, image, or venv change.
21. For containers/Pods, map the exact daemon/cluster/context, namespace, container, and process.
22. Do not use the env of `docker exec`/`kubectl exec` as absolute proof of an older app process.
23. Compare actual runtime against project config: `sys.executable`, app version/runtime logs, dependency paths, and startup args.

### 26.5. Phase E — Fix at the Narrowest Scope and Verify

24. Formulate a specific hypothesis, e.g.: "function `node` shadows the executable in PATH."
25. Check at least one piece of evidence that could **refute** the hypothesis before changing state.
26. Choose a remediation at the appropriate source of truth: version manager config, venv interpreter path, CI environment, service unit, image build, or trusted PATH.
27. Assess impact/rollback and obtain approval per procedure before changing service/system PATH or processes.
28. After the change, re-test with the **same command, same shell, same context**, then verify runtime identity and business tests.
29. Record command discovery outputs, versions, file origin, and exit status **after redaction**.
30. Summarize the lesson: was the bug due to PATH precedence, alias/function, cache, launcher, permissions, or process lifecycle?

### 26.6. Investigation Report Template

~~~text
incident: <id>
time_utc: <observed timestamp>
target_command: <exact name>
expected_version: <project requirement>
OS_and_shell: <version>
exec_context: <local, SSH, CI, container, service>
user_identity: <approved non-sensitive form>
working_directory: <when relevant>
PATH_source: <parent, profile, service, image, CI>
shell_resolution_type: <alias/function/builtin/file/none>
resolved_candidate: <verified path if safe to share>
all_candidates: <redacted list if needed>
symlink_or_shim: <yes/no/unknown>
actual_process_interpreter: <verified value if available>
file_origin_and_permission: <verified metadata>
result_and_exit_code: <actual outcome>
root_cause: <evidence, not guess>
fix_scope_and_rollback: <approved plan>
~~~

Do not fabricate values in the report. Items in angle brackets are **fields to collect**, not pre-existing results.

## 27. Security When Inspecting and Modifying PATH

PATH is a form of **executable selection policy** for a process. A PATH misconfiguration might just cause a wrong version, yet it can also enable **PATH hijacking**.

### 27.1. Review Trust Levels of Earlier Directories

Do not put directories writable by less-trusted users ahead of system/approved executables in the PATH of a privileged service. A matching command name could be picked first if lookup uses PATH.

### 27.2. Do Not Add a Dot to PATH to "Make Running Tools Easier"

`.`, relative entries, or empty entries can cause the current working directory to be searched. If `cwd` is controlled by an outside party, executable shadowing risk rises. For files in `cwd` that you intentionally run, use an explicit path and verify the file.

### 27.3. Properly Quoted Paths Do Not Guarantee Trusted Files

An explicitly written `/trusted/bin/tool` can still be a symlink pointing elsewhere, or the directory may allow file replacement by someone with write permission. Verify file owner/ACL/provenance and how deployment prevents unintended tampering.

### 27.4. Do Not Run Untrusted Commands to Inspect Them

`--help`, `--version`, and `-V` can all execute code. If a path looks suspicious, prioritize metadata/source/package signatures under appropriate permissions; do not run with elevated privileges just to get a version.

### 27.5. DLL Search and Executable PATH Are Two Separate Layers

Even with the right executable file, dynamic library search can load the wrong dependency due to environment or library lookup rules. Investigate loader configuration separately instead of blindly tweaking PATH.

### 27.6. Service PATH Should Belong to Managed Configuration

Do not overwrite system PATH with a test command, and do not edit the Windows registry or another user's shell profile out of scope. In CI/services, edit the reviewed source of truth (manifest/unit/job config) and test rollout/restart behavior.

### 27.7. Do Not Broadcast Full Environments When Debugging

PATH can contain usernames, repository paths, network mounts, or internal software paths. Other variables can contain tokens. Store only path entries needed for investigation, mask identifying information, and do not dump full env into public logs.

### 27.8. Least Privilege Matters Even More Than the Right Version

A CLI running the right version under an overly privileged user still poses risk. Choose least-privilege accounts/permissions for automation; control executable paths, options, and inputs per business requirements.

### 27.9. Distinguish Integrity from Availability

A missing file, missing execute permission, or broken library is an availability issue. A file sitting in an untrusted writable directory is an integrity issue. Both can produce the symptom "wrong tool ran," yet their fixes differ.

### 27.10. Notes on Inspecting Running Processes

Linux procfs and Windows process APIs may disallow reading paths/arguments of other processes due to permissions/security. Do not elevate privileges arbitrarily; request access or use narrowly scoped application diagnostics.

## 28. Real-World Scenarios and How to Conclude

### 28.1. Case A — Installed New Python, Still Running Old Version

**Symptom:** Installer reports success; Bash `python3 --version` is still the previous version.

**Possibilities:** PATH directory order, symlink/version manager, alias/function, Bash hash table, or shell hasn't picked up new config.

**Verification:** `type -a python3`, `hash -t python3`, current PATH; after verifying the file is trusted, `python3 -c 'import sys; print(sys.executable)'`. Fix only the confirmed layer.

### 28.2. Case B — `pip` Reports Installed, Import Fails

**Symptom:** `pip install` shows the package present; app raises `ModuleNotFoundError`.

**Possibilities:** `pip` and the app use two different interpreters/venvs, or the module import path is affected by `cwd`/`PYTHONPATH`.

**Verification:** `type -a python pip` (or `Get-Command`), `python -m pip --version` with the exact app interpreter, and redacted `sys.executable`/`sys.path`. Do not blindly install system-wide.

### 28.3. Case C — PowerShell and CMD See Different Things

**Symptom:** CMD `where.exe foo` reports file A, yet PowerShell `Get-Command foo` returns alias/function B.

**Possibilities:** Command precedence in PowerShell, alias/module, different process PATH, or `PATHEXT`.

**Verification:** `Get-Command foo -All` and `where.exe foo` in the exact Windows session, inspecting `CommandType`/`Path`. Do not assume either tool is "wrong"; they answer different questions.

### 28.4. Case D — npm Script Sees `eslint`, Terminal Does Not

**Symptom:** `npm run lint` succeeds, while `eslint` in a terminal reports not found.

**Possibilities:** npm added `node_modules/.bin` to PATH when running the script; the terminal lacks that local binary directory.

**Verification:** Inspect package scripts, local dependency metadata, and the script runner's PATH. No need to install `eslint` globally just to mask the difference.

### 28.5. Case E — Tool Works Over Direct SSH, Fails in Cron

**Symptom:** Script works from a remote terminal; cron job reports command not found.

**Possibilities:** Cron has a different PATH, shell, and `cwd` than an interactive login session.

**Verification:** Log PATH/shell from the exact cron job safely, compare with interactive shell and script shebang; use absolute trusted executable paths or scheduler env config per policy.

### 28.6. Case F — App in Container Does Not See Host Program

**Symptom:** Node has `/usr/bin/curl`, app container reports `curl not found`.

**Possibilities:** Image does not include `curl`, container PATH differs, or minimal image lacks a shell.

**Verification:** Image metadata, app runtime requirements, and logs of the exact container; do not ad-hoc install debug packages into production instances.

### 28.7. Case G — Windows Python Opens Microsoft Store

**Symptom:** Typing `python` directs the user to an install prompt instead of the expected interpreter.

**Possibilities:** Windows App Execution Alias in `WindowsApps` or another launcher was picked first.

**Verification:** `Get-Command python -All` and `where.exe python`, check alias settings/installed Python paths; select the interpreter by path after verification.

### 28.8. Case H — Java Version Is Right, Gradle Uses Wrong One

**Symptom:** Terminal `java -version` is right, yet the build uses a different JDK.

**Possibilities:** `JAVA_HOME`, Gradle daemon/toolchain/IDE settings, or wrapper configured with a separate JDK.

**Verification:** Distinguish the Java launcher on PATH from the **build process's** Java executable, inspect trusted toolchain/daemon metadata; do not change machine-wide PATH first.

### 28.9. Case I — Bash Reports Function, `which` Reports File

**Symptom:** `which tool` gives `/usr/bin/tool`, while `type tool` reports a function.

**Possibilities:** A Bash function of the same name shadows the external binary.

**Verification:** `declare -f tool` and `type -a tool` to see which binary/when the function invokes; do not claim `which` is wrong about PATH file candidates.

### 28.10. Case J — PATH Prioritizes a Shared Directory with a Strange Executable

**Symptom:** `type -a backup-tool` shows a file in a shared directory ahead of the approved version.

**Possibilities:** PATH shadowing and directory integrity risk.

**Verification:** Inspect ownership/ACL/provenance read-only without running the suspicious file; notify the security owner if tampering is suspected. Fix PATH/permissions via procedure; do not just delete the file yourself.

### 28.11. Case K — Container Restarted, Still Uses Old Shim

**Symptom:** New image, yet app version did not change.

**Possibilities:** Container was not recreated from the expected image digest, a mount shadows the tool, the entrypoint wrapper calls a runtime at another path, or the app is not the restarted container.

**Verification:** Exact context/Pod/container, image digest, mounts, entrypoint, app effective interpreter/process path; do not infer from image tag or `docker exec` alone.

### 28.12. Case L — Right File in PATH, Fails to Run

**Symptom:** `type -P tool` or `where.exe tool` finds the file, invocation fails with permission/format error.

**Possibilities:** Missing execute permission, mount policy, wrong architecture, missing interpreter/shebang, OS loader, or security policy.

**Verification:** File type, permissions, platform, process identity, and diagnostic status. **Being found** does not mean **executable successfully**.

## 29. Practice Exercises and Answers

Exercises assume typical environments unless stated otherwise. When answering, state the **shell/process context** rather than just guessing a path.

### Exercise A — What Is PATH?

**Question:** Is PATH a list of every program installed on a machine?

**Answer:** No. PATH is a set of directory entries used in certain command search rules and belongs to a process's environment. Programs outside PATH can still exist or be launched via other paths/launchers.

### Exercise B — Builtin or Executable?

**Question:** Bash `type cd` reports builtin; `which cd` finds no file. Contradiction?

**Answer:** No. `cd` is a common shell builtin; external `which` normally searches only files on PATH.

### Exercise C — Alias Shadowing Executable

**Question:** `type python3` reports an alias; `which python3` reports `/usr/bin/python3`. Will calling `python3` definitely run that file?

**Answer:** No. You must inspect the alias definition and the actual call; `which` returns file candidates and does not necessarily reflect shell aliases.

### Exercise D — Function Sharing Name with Binary

**Question:** Bash `type -a report` reports one function and two paths. Next step?

**Answer:** Inspect the function definition in an authorized scope, what command/binary the function actually calls, and PATH/hash. Do not assume the first file is the running program.

### Exercise E — `command -v` Returning a Builtin

**Question:** Can `command -v printf` return something other than an absolute path?

**Answer:** Yes. It looks up a shell command and can return a builtin/function/alias; it does not promise an executable file.

### Exercise F — Two Directories with the Same Command

~~~text
PATH=/opt/old/bin:/opt/new/bin:/usr/bin
/opt/old/bin/tool exists
/opt/new/bin/tool exists
No alias, function or cached path
~~~

**Answer:** With standard PATH search and both being valid executables, `/opt/old/bin/tool` has priority by order. Still, verify the actual shell context.

### Exercise G — `hash -t` Has No Entry

**Question:** Bash `hash -t tool` returns nonzero. Does that prove the tool is not installed?

**Answer:** No. Only that there is no entry in Bash's command hash table; the binary may exist outside the cache.

### Exercise H — Reassigning PATH

**Question:** Does Bash always keep old cached paths after assigning a new `PATH`?

**Answer:** No. Bash usually clears hashed paths when PATH is reassigned; check the actual behavior before diagnosing stale cache.

### Exercise I — `which` Differs from `type`

**Question:** Why can `which tool` and `type tool` differ?

**Answer:** External `which` searches file candidates along PATH; Bash `type` knows the shell's own aliases/functions/builtins/file commands. They do not mean the same thing.

### Exercise J — Invoking `./tool`

**Question:** `/usr/bin/tool` exists, yet `./tool` in current `cwd` reports not found. Will adding to PATH fix it?

**Answer:** No. `./tool` specifies an explicit relative path and normally does not search PATH.

### Exercise K — Symlink Target

**Question:** `type -P tool` returns `/usr/local/bin/tool`, which is a symlink. Have you verified the final binary?

**Answer:** Not yet. Inspect the symlink chain, file type, wrapper/interpreter, and provenance/runtime identity.

### Exercise L — Python/`pip` Mismatch

**Question:** `pip --version` belongs to env A; the app imports modules using interpreter env B.

**Answer:** Check `sys.executable` from the app runtime and use `/path/to/envB/python -m pip` for the right environment; do not install globally to mask the mismatch.

### Exercise M — Venv Activation

**Question:** Does activating a virtualenv in terminal A automatically change PATH in an already-open terminal B?

**Answer:** No. Environment is a per-process property; you must use the right interpreter/launcher in context B.

### Exercise N — PowerShell `where`

**Question:** Does typing `where` in PowerShell guarantee running the Windows locator?

**Answer:** No. In many PowerShell sessions, `where` is an alias for `Where-Object`. Use `where.exe` on Windows when you want the file locator.

### Exercise O — `Get-Command -All`

**Question:** `Get-Command python -All` returns an alias and an external application. `where.exe python` returns only one result. Do the tools contradict each other?

**Answer:** No. PowerShell command discovery covers multiple command types; `where.exe` primarily searches files. Inspect precedence in PowerShell.

### Exercise P — `PATHEXT`

**Question:** The same folder contains `report.exe` and `report.cmd`. Does calling `report` always pick the EXE in every Windows API?

**Answer:** No. Extension search order and API/launchers differ. Check actual `PATHEXT`/CMD/PowerShell/OS behavior; pin path+extension if needed.

### Exercise Q — App Execution Alias

**Question:** `where.exe python` points to a file in WindowsApps; typing `python` opens the Store prompt.

**Answer:** It may be a Windows App Execution Alias/launcher rather than the intended Python interpreter. Check alias settings and Python installations; verify the file before running.

### Exercise R — Running Process vs Current Lookup

**Question:** New PATH selects Java 21; a service running for two days reports Java 17.

**Answer:** The service process may have been created from the old interpreter; command lookup in a terminal now does not replace a running JVM. Check process identity/start time and service deployment.

### Exercise S — Linux procfs

**Question:** `/proc/1234/exe` for `python app.py` points to the Python interpreter, not `app.py`. Is that wrong?

**Answer:** No. The OS executable image is the interpreter; the script path is typically an argument/app-level metadata.

### Exercise T — Container Has a Different PATH

**Question:** `python3` exists on the host, yet the container cannot run it.

**Answer:** Image/instance has its own filesystem/environment. Inspect the exact container/Pod, image, and PATH of the relevant process; do not blindly sync host PATH.

### Exercise U — npm Script Finds Local CLI

**Question:** Why does `npm run lint` find `eslint`, while a shell outside the repo does not?

**Answer:** The npm script runner normally prepends local `node_modules/.bin` to PATH. Global installation is not required to fix this.

### Exercise V — Shebang via `env`

**Question:** A script has `#!/usr/bin/env python3`. Have you identified the interpreter from the script path alone?

**Answer:** Not yet. `env` can look up `python3` via the process's PATH at runtime; you must check the interpreter/runtime.

### Exercise W — PATH Hijacking

**Question:** A high-privilege service has PATH starting with a shared writable directory containing a file with the same name as a trusted binary.

**Answer:** There is a risk of picking an untrusted executable. Prioritize inspecting ACL/owner/provenance read-only, report via the proper security channel, and use a trusted path/restrict PATH per policy; do not execute the suspicious file.

### Exercise X — `which` and Process Image

**Question:** `which node` reports `/usr/bin/node`, yet the currently running process uses another version. Can you conclude `which` is wrong?

**Answer:** Not yet. The process may have been created from a different path before env changed, or via a shim or version manager. Compare context and process evidence.

### Exercise Y — File Exists but Cannot Execute

**Question:** `where.exe tool` or `type -P tool` finds the file, yet calling the command throws a permission or format error.

**Answer:** Lookup and execution are two separate conditions. Check execute permissions/ACLs, mounts, shebang/interpreter, platform architecture, and OS security policy.

### Exercise Z — Verification Complete?

**Question:** You have PATH and the candidate path, yet the tool is a wrapper calling another runtime. Can you finalize the root cause?

**Answer:** Not yet. You need to inspect the wrapper/symlink chain and runtime/process identity alongside project requirements before concluding which version actually runs.

### 29.1. True/False Self-Check Table

| Statement | True/False | Explanation |
| --- | --- | --- |
| PATH lists every installed application | False | Only search directories in one context |
| Every bare command typed is an executable on PATH | False | Alias/function/builtin |
| External `which` always knows Bash aliases | False | Usually unaware of shell state |
| `type -a` helps view multiple meanings of a command | True | Bash command resolution |
| `command -v` always returns an absolute filename | False | May return builtin/function/alias |
| `hash -t` lacking an entry proves not installed | False | Just no cached entry |
| Bash can forget hashes when PATH is reassigned | True | Do not assume rigid stale cache |
| Prepending and appending to PATH are always equivalent | False | Order affects precedence |
| A found file will definitely execute | False | Permissions/format/interpreter may fail |
| A symlink path always equals the final runtime executable | False | Link/wrapper/interpreter |
| `sys.executable` helps identify Python runtime | True | Belongs to actual Python process |
| `pip` always uses `python`'s interpreter | False | May be another wrapper |
| `python -m pip` binds `pip` to the selected interpreter | True | If the `pip` module exists in that interpreter |
| PowerShell `where` is usually `Where-Object` | True | Need `where.exe` for Windows locator |
| `Get-Command -All` returns only native executables | False | Multiple CommandTypes |
| `PATHEXT` is used identically to CMD by all Windows APIs | False | API search behavior differs |
| WindowsApps `python.exe` is always the real Python interpreter | False | May be an App Execution Alias |
| Current directory is never relevant to CMD lookup | False | May be searched |
| A new shell PATH updates all running processes | False | Environment is process-local |
| `docker exec env` is always the app process environment | False | New exec process |
| Pod sidecar and app definitely share the same executable | False | Image/process context differs |
| `/proc/PID/exe` of a Python script is usually the interpreter | True | OS executable image |
| `--version` is completely harmless on untrusted files | False | Still executes the program |
| A writable directory early in PATH can be risky | True | PATH hijacking |
| An absolute path eliminates all supply-chain risks | False | Symlinks/file replacement/dependencies |
| PID and executable name alone suffice to identify a process | False | PID reuse/wrapper/context |

## 30. Checklist for Verifying the Located and Executed Program

- [ ] Have I identified the **exact command name** and the project's version requirement?
- [ ] Have I identified the actual shell: Bash, POSIX sh, PowerShell, CMD, or another launcher?
- [ ] Have I recorded shell/OS version and local, remote, CI, service, or container context?
- [ ] Do I know **which process's** environment PATH belongs to, rather than calling it a machine-wide PATH?
- [ ] Did I distinguish interactive/login/noninteractive startup when diagnosing Bash?
- [ ] Did I avoid assuming every shell reads the same profile/startup files?
- [ ] Do I know PATH directories are ordered and prepending/appending differ?
- [ ] Have I checked for relative/empty PATH entries and current directory effects?
- [ ] Did I avoid putting current directory/writable directories first in a privileged job's PATH?
- [ ] Do I know commands with slashes like `./tool` usually bypass Unix-style PATH search?
- [ ] In Bash, did I check `type NAME` to distinguish alias/function/builtin/file?
- [ ] Did I check `type -a NAME` when multiple candidates may exist?
- [ ] Did I avoid treating `which` output as always equivalent to Bash `type`?
- [ ] Do I know `command -v` might not return an absolute file path?
- [ ] Did I distinguish `command -p` from `command -v`?
- [ ] Did I check the alias definition if the shell chose an alias?
- [ ] Did I check the function definition if the shell chose a function?
- [ ] Did I avoid expecting a builtin to have an external executable of the same name?
- [ ] Did I check Bash `hash -t` when suspecting a stale lookup?
- [ ] Did I avoid treating an empty hash cache as proof a tool is not installed?
- [ ] Do I understand Bash may clear cached paths when PATH is reassigned?
- [ ] Did I avoid running `hash -r` before recording needed evidence?
- [ ] Have I checked that the executable actually exists/has the right path/right extension?
- [ ] Have I inspected the symbolic link and wrapper/shim chain when necessary?
- [ ] Did I avoid treating a link path as the final runtime identity?
- [ ] Have I verified the script interpreter in the shebang, especially `/usr/bin/env`?
- [ ] Do I know a wrapper can call another child executable via PATH?
- [ ] Do I know a version manager can select runtimes by `cwd`/project config?
- [ ] Did I avoid assuming `python`, `python3`, `py`, `pip`, and `pip3` are the same interpreter?
- [ ] When Python runtime matters, did I check `sys.executable` from the exact process?
- [ ] For a venv, did I compare `sys.prefix` and `sys.base_prefix` when appropriate?
- [ ] Did I use `python -m pip` of the right interpreter when checking package installation?
- [ ] Did I avoid installing global packages to mask an interpreter mismatch?
- [ ] Did I consider `PYTHONPATH`/module import paths when an app imports the wrong dependency?
- [ ] For Node, did I check the npm script PATH and local `node_modules/.bin`?
- [ ] Did I avoid running package executors that might download software as a harmless test?
- [ ] Did I check version managers/shims for Node, Python, Ruby, or other toolchains?
- [ ] For Java, did I distinguish `JAVA_HOME`, the `java` launcher, and the build-tool runtime?
- [ ] For PowerShell, did I inspect `Get-Command NAME -All`?
- [ ] Did I read `CommandType`, `Path`, `Source`, and `Definition` according to command type?
- [ ] Did I avoid confusing PowerShell `where` with Windows `where.exe`?
- [ ] Did I distinguish `Get-Command -CommandType Application` from all PowerShell commands?
- [ ] Did I confirm `$env:PATH` belongs to the PowerShell process, not always Machine/User PATH?
- [ ] On Windows, did I check `PATHEXT` if the name has no suffix?
- [ ] Did I consider current directory and internal commands when using CMD?
- [ ] Do I know `where.exe` does not describe all Windows App Paths/ShellExecute behavior?
- [ ] Did I check Windows App Execution Aliases/WindowsApps when Python opens the Store?
- [ ] Did I avoid assuming `.cmd`/`.bat` are identical to native `.exe`?
- [ ] Did I avoid applying `PATHEXT`/CMD rules to every Windows API launcher?
- [ ] Did I avoid applying Windows PATH separator `;` to Linux/macOS PATH `:`?
- [ ] Did I avoid assuming WSL, Docker Desktop, and Windows PowerShell share the same filesystem/PATH?
- [ ] Do I know SSH command discovery speaks to the remote shell, not the local shell?
- [ ] Did I identify the right Docker daemon/context and container when debugging?
- [ ] Do I know `docker exec` creates a new process, not necessarily the running app process?
- [ ] Did I identify the right Kubernetes cluster/namespace/Pod/container?
- [ ] Did I avoid assuming host PATH exists inside a container or sidecar?
- [ ] Did I distinguish processes started before a PATH change from current lookups?
- [ ] When needed, did I cross-check process image/interpreter, PID/start time, and arguments safely?
- [ ] Did I avoid treating `/proc/PID/exe` of a Python script as the `.py` file path?
- [ ] Did I consider permissions/ACL/mount/ABI/interpreter when a file is found yet still fails to run?
- [ ] Did I check directory owner/permissions if there is a risk of PATH hijacking?
- [ ] Did I avoid running `--version`/`--help` on untrusted binaries just to inspect them?
- [ ] Did I avoid sharing full environments, argv containing secrets, or sensitive metadata?
- [ ] Did I distinguish executable lookup from dynamic library/DLL dependency lookup?
- [ ] Do I know version output is insufficient to verify file provenance and app runtime?
- [ ] Did I identify the root cause with evidence instead of guessing "wrong PATH"?
- [ ] Did I prioritize fixing the source of truth in project/toolchain/launcher before modifying system-wide PATH?
- [ ] Do I have scope/approval/rollback before modifying service or CI configuration?
- [ ] Did I repeat the same test in the **exact shell, cwd, and process context** after fixing?
- [ ] Did I verify executable identity, runtime version, and business outcome?
- [ ] Did I write a short runbook sufficient for others to reproduce without guessing?

### 30.1. Final Decision Flow Diagram

~~~text
             Command name NAME
                     |
                     v
     Right shell/process/OS/cwd/PATH?
                     |
                 +---+----+
                 |        |
                No       Yes
                 |        |
       Verify context  Shell picks alias/function/builtin?
                          |
                      +---+----+
                      |        |
                     Yes       No
                      |        |
               Read definition  PATH/PATHEXT lookup
                      |        |
                      +---+----+
                          |
                          v
              Is candidate file trusted?
                          |
                      +---+----+
                      |        |
                     No       Yes
                      |        |
              Check metadata  Link/wrapper/interpreter?
                      |        |
                      +---+----+
                          |
                          v
                 Actual process/runtime
                          |
                          v
                Right version and scope?
                          |
                      +---+----+
                      |        |
                     No       Yes
                      |        |
               Fix right layer  Verify business task
~~~

### 30.2. Three Conclusions to Distinguish

| Conclusion | Required Evidence |
| --- | --- |
| **Shell can resolve the name** | Command discovery in the exact shell/process |
| **Selected file is correct and trusted** | Absolute path, type, symlink/shim, provenance, permissions |
| **Application actually runs the right runtime** | Process image/interpreter, version, arguments/context, and business outcome |

**Conclusion:** when diagnosing **the actual program resolved from PATH**, do not stop at "`which` returned this path" or "`--version` gave that version." In Bash, use `type`, `type -a`, `command -v`, and `hash` to understand command lookup alongside aliases/functions; in PowerShell, use `Get-Command -All` and distinguish cmdlets/aliases/functions/applications; on Windows CMD, inspect `where.exe`, `PATHEXT`, and the current directory. After lookup, you must also inspect **symlinks, wrappers, shims, virtual environments, interpreters, and the actual running process**, especially across SSH, containers, IDEs, or CI. Every process has its own PATH, and a found executable is not necessarily permitted or safe to execute. A read-only workflow backed by evidence of context, file identity, installation source, exit status, and business results enables fixing the **right root-cause layer**, preventing PATH hijacking, and maintaining reliable automation.
