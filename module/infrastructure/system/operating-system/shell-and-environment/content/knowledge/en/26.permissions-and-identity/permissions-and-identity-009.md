# Distinguishing Missing Permissions, Wrong Paths, and Missing Programs

When running a command in a terminal and receiving an error message, three very different situations can look remarkably similar:

- The shell **cannot find the program name** because the command does not exist or is not in `PATH`.
- The shell/program received a **wrong path**, cannot reach the file, or a path component is not a directory.
- Both the file and command name may exist, yet the **identity and effective privileges** of the process do not permit finding, opening, or executing it.

Beyond these three core causes, several other error layers are easily confused: a script whose shebang interpreter is missing, a file with CRLF line endings causing the interpreter path to contain `\r`, a filesystem mounted `noexec`, Windows application control mechanisms, or a child process running under a different account than the terminal's account.

The lesson **"Distinguishing Missing Permissions, Wrong Paths, and Missing Programs"** belongs to the **Permissions and Identity** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The content ties together shells, paths, quoting, environment variables, `PATH`, I/O streams, pipelines, exit codes, processes, and differences between Bash, PowerShell, and CMD. The goal is not memorizing a single error message, but knowing **which layer holds the right evidence** to fix issues safely and reproducibly.

> **Principle:** Never jump to "missing permissions" just because a command failed, nor run `sudo` or PowerShell Administrator as a default test. Identify **which command was found**, **where the path resolved**, **which identity the process runs under**, and **whether the specific operation was denied or the resource was missing**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **command-not-found**, **path-not-found**, and **permission-denied** errors along the command-processing flow.
- Use Bash tools such as `command -v`, `type -a`, `printf '%s\n' "$PATH"`, `pwd`, `ls -ld`, `namei -l`, and `id` for their exact purpose.
- Distinguish **shell lookup** from the OS opening an executable by an **explicitly specified path**.
- Explain why a file **exists** yet still cannot be read/executed.
- Understand `r`, `w`, `x` bits on files and directories in POSIX, especially **directory search/traverse permission**.
- Explain effective identity, supplementary groups, ACLs, and additional access-control mechanisms.
- Recognize shebangs, CRLF line endings, missing interpreters, loaders, or mismatched executable architectures.
- Interpret the limitations of shell exit codes `126` and `127` without treating them as absolute verdicts.
- Distinguish PowerShell's `CommandNotFoundException`, `ItemNotFoundException`, and `UnauthorizedAccessException` when they occur.
- Inspect `PATH`, `PATHEXT`, aliases/functions, absolute paths, and file associations on Windows.
- Understand differences between NTFS ACLs, UAC elevation, PowerShell `ExecutionPolicy`, Mark of the Web, and application control.
- Handle cases where services, scheduled tasks, IDEs, and WSL use different accounts, environments, or working directories.
- Design a read-only diagnostic workflow before changing permissions or modifying environment variables.
- Recognize limitations of pre-use file checks (TOCTOU), effective permissions, and OS/runtime exceptions.
- Complete exercises and real-world scenarios without elevating privileges or modifying system configurations.

## 2. Which Layers Does a Command Pass Through?

~~~mermaid
flowchart TD
    A["User enters command + arguments"] --> B["Shell parses quoting/expansion"]
    B --> C{"Does command name have explicit slash/path?"}
    C -->|No| D["Lookup alias / function / built-in / PATH"]
    C -->|Yes| E["Resolve path from cwd or root"]
    D --> E
    E --> F{"Can file/path be located and accessed?"}
    F -->|No| G["Not found / wrong path / missing search permission"]
    F -->|Yes| H{"Are file, interpreter, loader, and policy valid?"}
    H -->|No| I["Denied / bad format / missing interpreter"]
    H -->|Yes| J["Create process and run program"]
    J --> K{"Can program open its inputs/outputs?"}
    K -->|No| L["File not found / access denied reported by program"]
    K -->|Yes| M["Result + exit status"]
~~~

There are **two distinct failure locations**:

1. The shell/OS **fails to launch the program**.
2. The program **has already started**, yet it fails to read inputs, write outputs, or load dependencies.

Example:

~~~bash
report-tool /data/missing.csv
~~~

If `report-tool` exists and runs, a "file not found" message may come from the **argument `/data/missing.csv`**, not because the shell failed to find `report-tool`. Identifying error provenance is the first step of any diagnosis.

## 3. Three Error Groups and First Evidence

| Group | Common clues | Evidence to collect |
| --- | --- | --- |
| **Missing program / command not found** | `command not found`, `not recognized` | `command -v`, `type -a`, `Get-Command -All`, `PATH` |
| **Wrong path or missing resource** | `No such file or directory`, `cannot find path` | CWD, absolute path, path components, symlinks, input file |
| **Missing permissions / policy denial** | `Permission denied`, `Access is denied` | identity/token, mode bits/ACL, traverse, mount/security policy |

### The Table Is Not a Foolproof Inference Engine

A "No such file or directory" error can still appear when a **script's interpreter is missing** even though the script file exists. A path that cannot be queried due to missing **search permission** on a parent directory is sometimes presented by tools as "not found". And an application can print its own "Access denied" string when an internal error has nothing to do with OS ACLs.

**Do not treat a single English message string as sole proof.** Combine it with the failing component, invocation form, native error code/exception category, and process privileges.

## 4. Bare Command Names and Executable Paths Are Two Different Things

In Bash:

~~~bash
git --version
~~~

the shell can look up `git` via aliases, functions, built-ins, and `PATH`. However:

~~~bash
/usr/bin/git --version
~~~

supplies an **explicit executable path** to the shell/OS; it no longer performs the same `PATH` name lookup for `git`.

Similarly, these commands:

~~~bash
./my-script.sh
bash ./my-script.sh
~~~

**differ in execution mechanism**. The first requests opening `./my-script.sh` as an executable per shell/OS rules, requiring execute permission and a suitable interpreter. The second runs the `bash` executable and asks **Bash to read the script file as input**, typically requiring read permission on the script rather than the script's execute bit.

### Do Not Misinterpret This as "Using `bash` Fixes Permissions"

`bash ./my-script.sh` can bypass the execute bit requirement **on the script file** per interpreter semantics, yet does not bypass read permissions, directory traverse permissions, SELinux/AppArmor, or other policies. It can also change script semantics if the shebang actually expects a different interpreter.

## 5. `command -v` and `type -a`: What Is the Shell Finding?

In Bash:

~~~bash
command -v git
type -a git
~~~

`command -v` asks the shell how it recognizes a command name. `type -a` can list multiple resolutions, including aliases, functions, built-ins, and executables.

### Results Are Not Necessarily File Paths

~~~bash
command -v cd
command -v echo
~~~

`cd` is typically a shell built-in; `echo` can be a built-in even when `/bin/echo` also exists on the system. Thus `command -v` output does not mean "always returns an absolute executable path".

### `which` Has Limitations

~~~bash
which git
~~~

`which` is often an external program or shell function/alias depending on the environment. It may not match the current shell's command precedence and may miss aliases/functions as expected. When diagnosing **Bash shell resolution**, prefer `type -a` or `command -v`, then use an explicit path if needed.

### Do Not Invoke an Untrusted Name Just Because It Is in `PATH`

A same-named program placed in an untrusted directory can precede the standard executable. Finding a command **does not guarantee provenance**, trusted signatures, or the right version.

## 6. `PATH`: Why a Program Is Missing in One Shell Yet Present in Another

`PATH` is the list of directories searched by the shell when looking up executables by names containing no path separators, per system rules.

~~~bash
printf '%s\n' "$PATH"
~~~

On POSIX-like systems, directories are typically separated by `:`.

### When a Program Runs Only by Full Path

~~~bash
command -v mytool
/opt/mytools/bin/mytool --version
~~~

If `command -v mytool` finds nothing while the absolute path runs, very likely the **executable's directory is not in the lookup `PATH`** or different shell lookup rules apply.

Do not edit `/etc/profile` immediately. First:

1. Identify the tool's absolute path and provenance.
2. Check whether the tool's directory is in the current `PATH`.
3. Determine whether the shell is login/interactive/non-interactive, or whether `PATH` is set by profile, CI, or service.
4. In automation, consider using explicit executable paths instead of relying on global `PATH`.
5. If `PATH` must be updated, choose the appropriate process/user scope and avoid adding untrusted directories to the front.

### Warning About Empty `PATH` Entries or `.`

In some shells/utilities, an empty path entry or `.` can cause the **current working directory** to be searched for executables. This is an attack surface because the current directory may be untrusted. Never add `.` to `PATH` to fix a non-running script.

## 7. Command Location Cache and Alias/Function Shadowing

Bash can cache executable locations found through `PATH`. When installing a new tool or changing `PATH`:

~~~bash
type -a mytool
hash -t mytool
~~~

`hash -t` may report no entry, which does not prove the program does not exist.

Once you confirm `PATH` is right yet the shell uses an old path, Bash has:

~~~bash
hash -r
~~~

This clears the current Bash shell's command path hash; it does not install tools or change permissions.

### Shadowed by Another Name

~~~bash
type -a python
type -a ls
~~~

A function or alias named `python` or `ls` can take precedence over executables in `PATH`. If a user says "the program doesn't exist", the **command name may actually point to a different implementation**.

### Do Not Immediately Run `unalias` or Delete Shell Functions

Before altering shell state, check whether the user/project intentionally uses those aliases/functions. Make adjustments only in test shells or managed contexts; a `type -a` result is diagnostic info, not permission to disable user configs.

## 8. Relative Paths and Current Working Directory

When a script invokes:

~~~bash
./tools/report.sh
~~~

`.` refers to the **process's current working directory**, not automatically the directory containing the calling script.

~~~bash
pwd -P
printf 'PWD variable=%s\n' "$PWD"
~~~

`pwd -P` prints the physical directory per shell/utility rules; `$PWD` is usually the logical cwd maintained by the shell. With symlinks, these two representations can differ.

### Example

~~~text
Script: /home/user/project/scripts/run.sh
Caller cwd: /tmp
Command: ./tools/report.sh
~~~

The command looks for `/tmp/tools/report.sh`, not `/home/user/project/tools/report.sh`.

### How to Fix

- If the path is **caller input**, resolve relative paths against the documented cwd.
- If the path is a **resource bundled with the script**, build the path from the script's directory using appropriate shell mechanisms.
- If a service/scheduler runs the script, specify the working directory or use absolute paths.
- Do not call `cd` globally and accidentally change the meaning of other relative paths in the workflow.

## 9. Quoting and Expansion Can Split One Path into Multiple Arguments

Bash example:

~~~bash
path='/tmp/My Reports/output.txt'
cat $path
~~~

Due to unquoted expansion, Bash can perform **word splitting and pathname expansion**, passing multiple incorrect arguments to `cat`.

Better:

~~~bash
cat -- "$path"
~~~

`--` is an end-of-options convention supported by many Unix utilities, preventing filenames starting with `-` from being parsed as options; however, **not every program supports `--`**. For other APIs or tools, check the exact contract.

### Errors That Are Not Permissions

- A path containing spaces gets split into multiple arguments.
- An asterisk `*` expands into a list of files when unquoted.
- An empty variable causes the command to receive too few arguments.
- The shell parses `&`/`|` as control operators when outside quotes.
- Paths with newlines or special bytes make logs hard to read.

**Fix quoting before changing permissions.** If a command is called with the wrong path, `chmod` or `sudo` will not fix argument logic.

## 10. Existence, Reading, Writing, and Executing Are Different Permissions

On common POSIX filesystems, a file can:

- Exist yet not be readable by the user.
- Be readable yet not executable.
- Be executable yet unreadable by the script's interpreter.
- Be readable/executable, yet the program cannot write to the output directory.
- Be accessible via one path yet blocked via another due to parent directory permissions.

### Observational Checks

~~~bash
ls -ld -- /path/to/file
test -e /path/to/file
test -r /path/to/file
test -x /path/to/file
~~~

`test` results reflect a **check at that exact moment**, not a guarantee all subsequent syscalls will succeed. Actual access depends on identity, ACLs, mounts, policies, process state, and can change between check and use.

### Do Not Confuse File Execute Bit with Shell Command Availability

A file with the execute bit whose directory is not in `PATH` still cannot be called by **bare name**. A command in `PATH` blocked by directory permissions or mounts still cannot execute. The two issues belong to separate layers.

## 11. Directory Permissions: `x` Is Traverse/Search

POSIX mode bits carry different meanings on files vs. directories.

| Bit | Regular file | Directory |
| --- | --- | --- |
| `r` | Read file contents | List entry names per filesystem rules |
| `w` | Modify file contents when allowed to open for writing | Add/delete/rename directory entries, typically also requiring `x` |
| `x` | Permit requesting executable execution | **Search/traverse** through directory to access entries by name |

Example file:

~~~text
/home/demo/private/reports/data.csv
~~~

Even if `data.csv` is `-rw-r--r--`, a user still cannot read it via that path if missing `x` on `/home/demo/private`.

### Lesson on "File Exists Yet Reports Not Found"

Inability to traverse a parent directory can cause lookup/probing operations to fail or conceal information. An `ls` on the file itself and an `ls -l` on the directory have different access requirements.

When in doubt, inspect **every component of the path** and the actual identity, instead of looking only at the final file's mode bits.

## 12. `ls -ld` and `namei -l` Help Inspect Every Path Layer

To inspect mode bits/owner/group of a directory entry **without listing directory contents**:

~~~bash
ls -ld -- /path/to/directory
ls -ld -- /path/to/file
~~~

On many Linux systems with util-linux, `namei -l` breaks down the path:

~~~bash
namei -l -- /path/to/file
~~~

Output helps inspect:

- Permissions on parent directories.
- Owner and group of each component.
- Symlinks along the path.
- Missing or inaccessible components.

### Availability Limits

`namei` is not guaranteed on macOS/BSD or minimal images. Do not treat `namei -l` as a universal POSIX command. When missing, inspect each path component via available safe methods or suitable filesystem APIs.

### Do Not Change Permissions Across an Entire Directory Tree Yourself

A path `/srv/team/private` with restrictive mode may **intentionally** protect data. Never run `chmod -R 777` or alter ownership just because a script reported "Permission denied".

## 13. Execution Identity: `id`, UID, GID, and Supplementary Groups

On POSIX/Linux, access permissions do not depend solely on the username string displayed in a terminal, but on **UID, GID, supplementary groups**, and effective process privileges.

~~~bash
id
id -u
id -g
id -G
~~~

`id` output shows which groups the user belongs to. However, do not assume group memberships recently updated by an admin **are already active in all running processes**: existing processes and login sessions may retain credentials/group lists assigned at startup.

### Common Confusions

- User is in the `developers` group in the database, yet the current session has not picked up that group.
- Script runs under a service account not belonging to the interactive user's groups.
- A process launched via `sudo`/`su`/container has a different identity.
- Files were created with another owner by a deployment pipeline.
- A command inside the script switches effective identity or uses capabilities, differing from the initial shell info.

### Effective UID and Real UID

Some tools/checks rely on **effective identity**; setuid/setgid execution, capabilities, or other privilege mechanisms can cause process permissions to differ from the logged-in user. `id` in the shell describes the running shell process, **not guaranteeing** the identity of child processes after privilege transitions.

When investigating a service or task, inspect the **exact process** accessing the resource, not only the account of someone opening a terminal.

## 14. Mode Bits: Owner, Group, and Others

Illustrative line:

~~~text
-rwxr-x--- 1 deploy operators 4096 ... run.sh
~~~

`rwxr-x---` describes:

- Owner has `rwx`.
- Group has `r-x`.
- Others have no `rwx`.

However, the kernel also evaluates owner/group matching and mechanisms such as ACLs, filesystems, capabilities, and other policies. Seeing "group has `x`" does not mean a specific user can run it if group membership is missing.

### One Permission on the File Is Not Enough

To run `/srv/app/bin/run.sh`, a process normally must traverse `/srv`, `/srv/app`, and `/srv/app/bin` with appropriate search permission. On Linux, it also must not be denied by mount options or security policies.

### Do Not Use "`chmod 777`" as a Default Fix

~~~bash
# Do not execute as a debugging step:
# chmod -R 777 /srv/app
~~~

This unnecessarily opens read/write/execute permissions, jeopardizing confidentiality, integrity, and other applications. When real permission changes are needed, identify **user, group, path, and desired operation**, then apply least privilege through controlled change management.

## 15. ACLs Supplement POSIX Mode Bits

On Linux with POSIX ACL support, `getfacl` can inspect specific permission grants:

~~~bash
getfacl -- /path/to/file
getfacl -- /path/to/directory
~~~

For example, a file's mode bits may look like group read is allowed, yet the **ACL mask** can restrict effective permissions for named users/groups.

### Questions to Check

- Does the file have POSIX ACL entries beyond owner/group/others?
- Does a user have a named ACL entry?
- Does the ACL mask restrict effective permissions?
- Does the parent directory have ACL/traverse permissions?
- Does the filesystem support ACLs the way you assume?

`getfacl` may not be installed or supported on all filesystems/platforms. On macOS/BSD, ACL tools and models differ; on Windows, NTFS ACLs/security descriptors apply, so never use POSIX mode bits directly as a complete explanation.

### "Permitted" in One Layer Does Not Guarantee Success

An ACL permitting read cannot override a denying mandatory access control policy. Conversely, `ls -l` output does not reveal full ACLs or security contexts. Evaluate multiple permission layers before changing file modes.

## 16. SELinux, AppArmor, and Additional Controls on Linux

A process with proper DAC permissions (owner/group/ACL) can still be denied by **SELinux**, **AppArmor**, or another security policy.

### Read-Only Observation Without Altering Policy

On Linux machines with SELinux tools:

~~~bash
getenforce
ls -Z -- /path/to/file
~~~

`getenforce` can return `Enforcing`, `Permissive`, or `Disabled` depending on state. `ls -Z` inspects security context where supported by filesystem/tools.

In environments with AppArmor, tools like `aa-status` can report profile status, though they often require elevated privileges and are not present on all distros.

### Never Fix by Disabling Policy

Do not run:

~~~bash
# Example you MUST NOT run to test:
# setenforce 0
~~~

When logs/policies indicate a denial, identify the process domain/profile, file label, action, and valid policy. Adjusting labels/profiles requires security admin review; **disabling security controls to "verify a bug" can introduce greater risk than the original bug**.

### Note: Access Denied Does Not Always Mean SELinux/AppArmor

If `getenforce` reports `Enforcing`, that does not prove SELinux blocked the specific operation. You need audit evidence or appropriate policy diagnostic tools tying the denial to PID/action/path.

## 17. Filesystem Mount Option `noexec`

A file with `-rwxr-xr-x` still cannot execute directly if the filesystem holding it is mounted with `noexec`.

Inspecting the mount table on Linux:

~~~bash
findmnt -T /path/to/file
~~~

On other systems, use `mount` or platform-specific tools; `findmnt` is not universal.

### Why Can `chmod +x` Not Fix This?

The execute permission bit and **mount execution policy** are two separate layers. If the kernel blocks execution from a `noexec` filesystem, adding the execute bit to the file resolves nothing.

### Running the Interpreter Directly Changes the Scenario

~~~bash
bash /path/to/script.sh
~~~

Bash can **read the script as data** rather than the OS executing the script file directly; thus behavior can differ from `/path/to/script.sh`. Never use this to bypass system security policies: it remains constrained by read/traverse permissions and other policies. In enterprise environments, obey mount/security policies and request changes through proper procedures if genuinely needed.

## 18. System Error Codes Commonly Lumped Together as "Cannot Run"

On Unix-like systems, common kernel/API causes include:

| Common error code | General meaning | Example |
| --- | --- | --- |
| `ENOENT` | File or required component does not exist | Wrong executable path, missing interpreter/loader path |
| `ENOTDIR` | A component expected to be a directory is not | `/tmp/file.txt/child` |
| `EACCES` | Permission check denies operation | Missing execute/search/read, `noexec` in some cases |
| `EPERM` | Operation disallowed by policy/privilege | Security policy/capability/restriction |
| `ENOEXEC` | File lacks an executable format recognized by OS | Invalid binary/script for direct execute path |
| `ELOOP` | Too many symlink levels or symlink loop | Path points in a cycle |
| `ETXTBSY` | Executable busy/cannot write or execute in current state | Filesystem/kernel dependent |
| `E2BIG` | Argument list/environment too large | Process launch exceeding data limits |

Actual error codes depend on syscall/kernel/filesystem. Not every shell error message prints the **`errno` name**. The same `errno` can be phrased differently across shells, and some programs print custom errors.

### Know Which Syscall/Operation Failed

`EACCES` from `open` while reading input differs from `EACCES` from `execve` while launching an executable. Both can produce "Permission denied", yet their fixes differ.

Do not use an `errno` table as an automatic root-cause classifier; you need context on **process, operation, path, and identity**.

## 19. Script Exists Yet Shebang Interpreter Is Missing

Example script:

~~~bash
#!/missing/interpreter
printf 'hello\n'
~~~

If the file has the execute bit and the shell asks the OS to execute it, the kernel can return an error for the **missing interpreter**, even though the script file itself exists.

### Diagnostic Signals

- `ls -l ./script.sh` shows the file exists.
- `test -x ./script.sh` can succeed.
- Running `./script.sh` reports "bad interpreter" or "No such file or directory".
- The first line after `#!` contains an invalid path for the actual environment.

### A Sensible Shebang Example

~~~bash
#!/usr/bin/env bash
~~~

This requires `/usr/bin/env` to exist and `env` to locate `bash` in the supplied `PATH`. Never assume `#!/usr/bin/env bash` guarantees Bash exists in the environment: minimal containers or sandboxes might lack that interpreter.

### Do Not Arbitrarily Change the Shebang to "Fix" Errors

If a script is written for Python, Node, or a specific interpreter, changing it to `#!/bin/sh` can break syntax or alter semantics. Confirm the runtime/version required by the project before editing.

## 20. CRLF in Scripts Can Produce "Interpreter Not Found" Errors

A script edited on Windows may use CRLF (`\r\n`) line endings. On shebang lines in some Unix-like environments, the trailing `\r` can be parsed as **part of the interpreter path or argument**, causing errors like:

~~~text
bad interpreter: No such file or directory
~~~

or messages containing `^M`.

### Distinguish by Bytes, Not by Screenshots

On a **test file you are allowed to read**, inspect control characters:

~~~bash
sed -n '1l' ./script.sh
~~~

or hex bytes:

~~~bash
od -An -tx1 -N80 ./script.sh
~~~

If the first line ending is `0d 0a` (CRLF), that is a signal to check compatibility. Still, never conclude solely from CRLF presence: different interpreters handle line endings differently, and the error could lie elsewhere.

### How to Handle

Fix the source file inside the project workflow using an appropriate editor/formatter and review the diff. Never run bulk `dos2unix` conversions over files you are not authorized to change; that can corrupt data/binaries unintentionally.

## 21. Executable Exists Yet Loader/Dependencies Are Missing

On Linux, a dynamic ELF binary can specify a **dynamic program interpreter** (loader), such as `/lib64/ld-linux-...`. If that interpreter path does not exist inside a container or environment, execution can fail much like "No such file or directory", even though the executable file exists.

### Observing Metadata If Tools Exist

~~~bash
file -- /path/to/binary
readelf -l -- /path/to/binary
~~~

`file` guesses format from bytes; `readelf` inspects ELF metadata on supporting systems. These are observation commands that **do not execute the target binary**.

### Distinguishing Missing Loader from Missing Shared Library

- **Missing loader path** can cause `execve` to fail before the process truly starts.
- **Missing shared library** can cause the loader to start and then report failing to load a library before main application code runs.
- Wrong target architecture/ABI can produce other errors, such as exec format error or loader/runtime mismatch.

### Warning About `ldd`

Never run `ldd` on untrusted binaries just to inspect dependencies: some implementations/configurations of such tools carry **code execution risks** or invoke loader mechanisms. When inspecting files from untrusted sources, prefer static metadata tools and organizational security procedures.

## 22. Wrong Executable Format and Missing Program Are Two Different Errors

A file named `tool` with the `x` bit does not mean the OS can run it. It could be:

- A text file lacking an appropriate shebang.
- A Windows PE binary brought onto Linux.
- A binary compiled for a different CPU architecture.
- A corrupted or partially downloaded file.
- A script using an interpreter absent from the environment.
- A data file misnamed as an executable.

### Shell Fallback Behavior

Some shells may attempt to interpret an `ENOEXEC` file as a shell script under certain conditions. However, **this behavior depends on the shell and invocation**, and should never be relied upon to run production scripts.

### Differentiation Technique

1. Verify file existence and traverse/execute permissions.
2. Inspect file format with metadata tools.
3. Inspect shebang or ELF interpreter metadata when relevant.
4. Check process architecture/runtime/platform.
5. Read stderr and exit status instead of trying `chmod +x` on every file.
6. Never run binaries from untrusted sources just to see what error they print.

## 23. Shell Exit Statuses `126` and `127`: Clues, Not Verdicts

In many POSIX-like shells:

- `127` typically indicates **command not found**.
- `126` typically indicates **command found yet not executable**.

Example:

~~~bash
command-that-does-not-exist
printf 'status=%s\n' "$?"
~~~

Usually prints status `127` in Bash if no such command exists. Yet if a command actually runs and **returns exit code 127 itself**, `$?` will still be `127`. Looking at the number alone **cannot distinguish the source of the status**.

### Pipelines Complicate Things Further

~~~bash
missing-command | cat
printf 'pipeline status=%s\n' "$?"
~~~

In default Bash/POSIX shell behavior, a pipeline's exit status is typically the status of the **last command**, not the first command. Thus the pipeline can print `0` even though an earlier stage failed.

In Bash, `set -o pipefail` and `PIPESTATUS` let you observe stage failures; capture timing must be handled carefully to avoid overwriting status:

~~~bash
missing-command | cat
statuses=( "${PIPESTATUS[@]}" )
printf 'stage exit codes: %s\n' "${statuses[*]}"
~~~

This is Bash-specific, not portable POSIX `sh`. Record both **stderr** and stage statuses when investigating, rather than guessing the cause from an overall status.

## 24. Pre-Checking Permissions Does Not Replace Handling Execution Errors

A script:

~~~bash
if [[ -r $file ]]; then
    cat -- "$file"
fi
~~~

can encounter state changing between `[[ -r ]]` and `cat`, such as the file being replaced, permissions/ACLs changing, or a symlink being redirected. This is **time-of-check/time-of-use (TOCTOU)**.

### Rules to Apply

- Existence/permission checks help emit **early, friendly error messages**.
- The **actual operation** (open/read/write/exec) decides whether it succeeds.
- For sensitive files or untrusted paths, use safe handle-opening APIs, restrict symlink traversal, and verify file identity per policy.
- Never write logic like "if `test -w` fails, `chmod 777` and continue".
- Never work inside shared world-writable directories without evaluating race/security risks.

### Exit Codes Can Be Overwritten

If a script needs accurate error reporting, capture the status immediately after the command, before running another command:

~~~bash
cat -- "$file"
rc=$?
printf 'cat status=%s\n' "$rc"
~~~

This snippet is illustrative; do not print secret filenames into public logs. In real applications, use `if cat ...; then ... else ... fi` or manage `set -e` carefully to avoid aborting prematurely before capturing status.

## 25. Classify Errors Before Choosing a Fix

| Evidence | Right layer response | Response to avoid |
| --- | --- | --- |
| `command -v` does not find tool name | Check installation, `PATH`, shell lookup | `sudo chmod 777` an arbitrary file |
| Absolute executable path runs yet bare name fails | Configure explicit `PATH`/process launcher | Elevate the entire shell |
| Input file path does not exist | Fix cwd, path, quoting, mount/volume | Broaden ACLs to cure "file not found" |
| Parent dir lacks `x` | Verify exact user/group, grant specific traverse right | `chmod -R 777` |
| File lacks execute bit and policy permits running | Review design and grant minimum execute bit | Run arbitrary data files as executables |
| POSIX ACL mask limits effective permission | Review ACL/mask with owner | Look only at `ls -l` and conclude |
| Confirmed SELinux/AppArmor denial | Inspect policy/logs and adjust with approval | Disable MAC machine-wide |
| `noexec` filesystem | Review deployment/mount policy | Arbitrarily remount `exec` |
| Missing shebang interpreter | Install/select right interpreter per contract | Arbitrarily switch script to `/bin/sh` |
| CRLF corrupts shebang | Normalize line endings on that exact script | Unconditionally convert the whole repository |
| Missing ELF loader/dependency | Fix compatible runtime/container/base image | Repeatedly run `chmod +x` |
| Process uses another service account | Fix launch identity, working directory, suitable ACLs | Run service as root without risk review |

**Changing configs/permissions belongs to a separate change workflow.** The table above is a reasoning map, not an instruction to unlock security controls or grant unrestricted permissions.

## 26. Windows CMD: "is not recognized" Is Not Enough to Claim a Program Is Uninstalled

In Command Prompt, typing `mytool` when CMD cannot find a valid command often yields:

~~~text
'mytool' is not recognized as an internal or external command,
operable program or batch file.
~~~

This indicates **CMD command resolution failed**; it does not prove the program is absent from the machine.

### Possibilities

- The executable does not exist.
- The executable exists, yet its folder is not in the process's `PATH`.
- Requires an `.exe`, `.cmd`, or `.bat` extension matching `PATHEXT`/invocation rules.
- User is in a different working directory.
- Command name was mistyped.
- CMD process holds a stale environment.
- Launcher/shortcut finds the app through a mechanism other than CMD `PATH`.
- A path was split wrongly due to missing quotes.

### Basic Diagnostics

~~~bat
where.exe mytool
echo %PATH%
echo %PATHEXT%
cd
~~~

`where.exe` does not imply all CMD command types are searched identically; built-ins and other launcher mechanisms have their own rules. `where.exe` searches files per its implementation and can consult `PATHEXT`/current directory.

**Do not assert** "`where` found nothing, so the app is not installed". Check installation info, shortcut targets, and absolute executable paths when permitted.

## 27. `PATH`, `PATHEXT`, App Paths, and File Associations on Windows

Windows has **multiple mechanisms for finding/launching programs**, not only `PATH`:

| Mechanism | Scenario |
| --- | --- |
| CMD internal commands | `cd`, `dir`, `set`, and built-ins |
| CMD `PATH`/`PATHEXT` search | Typing `tool` to find command/executable files |
| PowerShell command precedence | Alias, function, cmdlet, script, application |
| File association/ShellExecute | Double-clicking a document or shortcut |
| App Paths/registered apps | Shell launcher finds app via registration |
| App Execution Alias | Command names from specialized Windows apps/launchers |
| Absolute executable path | Explicitly calling a known executable |

### App Runs from Start Menu Yet Fails in CMD

The app may launch via a **shortcut with an absolute target**, ShellExecute/App Paths, or an app launcher. Typing a bare name in CMD fails because no matching `PATH` entry exists.

The right automation solution is usually an **explicit executable path** or configuring via an installer/toolchain contract, rather than dumping every app folder into machine-wide `PATH`.

### `PATHEXT` Is Not an ACL

`PATHEXT` guides command lookup for extensions runnable as commands. It grants no file open rights, alters no NTFS ACLs, and never turns data files into valid binaries.

## 28. CMD: Wrong Paths, Missing Permissions, and Paths with Spaces

Common error:

~~~bat
C:\Program Files\Example App\tool.exe --help
~~~

CMD can misparse the executable path due to spaces. Better when the file exists:

~~~bat
"C:\Program Files\Example App\tool.exe" --help
~~~

### With an Input File

~~~bat
"C:\Tools\report.exe" "C:\Work Files\input.csv"
~~~

If `input.csv not found` appears after `report.exe` starts, identify **which file the application is opening**; an input error is not a command-lookup error.

### Where Can "Access is denied" in CMD Come From?

- Executable path lacks execute permission per access control.
- User lacks directory traverse permission.
- Command attempts to open a directory as an executable file.
- Program ran yet could not read input/write output.
- Process blocked by app control/security policy.
- Program prints its own message mimicking OS wording.

Check each operation individually rather than merely switching to an Administrator CMD.

## 29. PowerShell: `Get-Command` and `CommandNotFoundException`

PowerShell has its own command resolution:

~~~powershell
Get-Command mytool -All -ErrorAction SilentlyContinue
Get-Command mytool.exe -CommandType Application -All -ErrorAction SilentlyContinue
~~~

If you call a command PowerShell cannot recognize, a `CommandNotFoundException`-category error typically occurs. Yet the cause may be a typo, different `PATH`, unloaded module, or the command not existing in that session.

### PowerShell Normally Does Not Run Executables in Current Directory by Bare Name

If `mytool.exe` is in the current directory, PowerShell typically requires:

~~~powershell
.\mytool.exe
~~~

or a full path, rather than typing `mytool` the way CMD can prioritize the current directory.

### Paths with Spaces Need the Call Operator

~~~powershell
$exe = 'C:\Program Files\Example App\tool.exe'
& $exe --help
~~~

This is a syntax example; run only when the file genuinely exists and is trusted. `&` invokes the specified path value; **never use `Invoke-Expression` to build command strings** from untrusted input.

### `Get-Command` Can Return Aliases or Functions

~~~powershell
Get-Command ls -All
Get-Command where -All
~~~

`ls` is commonly an alias for `Get-ChildItem`, and `where` an alias for `Where-Object`; if you need the Windows `where.exe` utility, call `where.exe` explicitly.

## 30. PowerShell: `Test-Path -LiteralPath`, `Get-Item`, and `Resolve-Path`

To inspect input files or executable paths in a **read-only** scope:

~~~powershell
$path = 'C:\Work Files\input.csv'

Test-Path -LiteralPath $path
Get-Item -LiteralPath $path -ErrorAction SilentlyContinue
Resolve-Path -LiteralPath $path -ErrorAction SilentlyContinue
~~~

These three commands do not share the exact same contract:

- `Test-Path` asks whether a path exists per the used provider/predicate.
- `Get-Item` retrieves the object representing the file/directory when possible.
- `Resolve-Path` resolves an existing path per provider, aside from version-specific features like unresolved-path parameters.
- `-LiteralPath` prevents wildcard expansion, suitable for names containing `[` or `*`.

### `Test-Path -eq $false` Does Not Prove Missing File Is the Sole Cause

Providers, permissions, invalid paths, environment, remoting, and error handling can make a probe fail. Never rely on that Boolean to conclude "the file was deleted" without inspecting error details.

### Distinguishing Files and Directories

~~~powershell
Test-Path -LiteralPath $path -PathType Leaf
Test-Path -LiteralPath $path -PathType Container
~~~

`Leaf` and `Container` help describe item types in matching providers, yet do not replace all filesystem APIs or ACL checks.

## 31. PowerShell Exception Categories: Read the Underlying Error Before Fixing

Common PowerShell error categories:

| Type / Error category | Situation |
| --- | --- |
| `CommandNotFoundException` | Command name could not be resolved by PowerShell |
| `ItemNotFoundException` | Provider could not find item at path |
| `UnauthorizedAccessException` | Operation denied per permission/context |
| `PathNotFound` (error ID/category message depending on cmdlet) | Part of path or target path missing |
| `SecurityException` or policy exception | A policy layer blocked the operation |
| Native command stderr + exit code | External program reported its own error |

### Catching Terminating Errors on Permitted Cmdlets

~~~powershell
$path = 'C:\Work Files\input.csv'

try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    [pscustomobject]@{
        Found = $true
        Type = $item.GetType().Name
        FullName = $item.FullName
    }
}
catch {
    [pscustomobject]@{
        Found = $false
        ExceptionType = $_.Exception.GetType().FullName
        Category = $_.CategoryInfo.Category.ToString()
        ErrorId = $_.FullyQualifiedErrorId
    }
}
~~~

This is a **non-file-writing** diagnostic example. Exact exception type/error ID depends on PowerShell provider, version, and real conditions.

### `-ErrorAction Stop` Does Not Control Every Native Executable

For cmdlets, `-ErrorAction Stop` normally turns non-terminating errors into terminating ones for `catch` to handle. Native CLIs typically report errors via **stderr and exit code**; inspect `$LASTEXITCODE` per the native command's contract. Newer PowerShell versions offer dedicated native error handling preferences, not identical to Windows PowerShell 5.1 by default.

## 32. Inspecting Windows Identity: `whoami` and Process Tokens

On Windows:

~~~powershell
whoami.exe
whoami.exe /user
whoami.exe /groups
whoami.exe /priv
~~~

These commands inspect user SID, group SIDs/attributes, and privileges associated with the current token as Windows displays them.

### Identity Differs from Actual File Permissions

A process can run under an account belonging to the Administrators group yet hold a **filtered/unelevated token** under UAC. Account membership does not prove the process holds all elevated rights.

### Implications When Accessing Folders

- An interactive process can differ from a scheduled task despite the same displayed username.
- A service may use `LocalSystem`/`NetworkService` or a dedicated service account.
- An elevated process can see different resources/permissions than a standard process.
- Mapped network drives can differ per logon session/token.
- A file on an SMB share also requires considering **share permissions and NTFS permissions** on the server.

Never share full `whoami /priv` outputs or internal paths publicly unnecessarily; prefer the minimum info required for diagnosis.

## 33. NTFS ACLs and `icacls`

Windows uses security descriptors/ACLs to control resource access. On paths you are permitted to check:

~~~powershell
icacls.exe 'C:\Work Files\input.csv'
icacls.exe 'C:\Work Files'
~~~

`icacls` without modifying switches inspects ACLs/ACEs on files/directories. Output can still be complex due to inheritance, allow/deny ACEs, group memberships, and special identities.

### Why Is "I Am Administrator" Not Enough?

- The token is unelevated under UAC.
- An explicit deny ACE or inherited ACE can govern the access check.
- File has another owner and the ACL does not grant desired rights.
- Parent folder has access restrictions.
- SMB share permissions and NTFS permissions combine.
- App is also blocked by application control or security policy.

### Never Run `icacls /grant Everyone:F` to Fix Errors

~~~powershell
# DO NOT run as a diagnostic action:
# icacls.exe 'C:\Private' /grant 'Everyone:(F)' /T
~~~

Commands like this can open permissions excessively across an entire data tree. When permissions are genuinely wrong, identify **account/SID, operation, file/path, inheritance, and minimum ACE**, then apply changes through an approval process.

## 34. UAC Elevation Switches Tokens, Not File Lookup

An app launched via **Run as administrator** may work because the token holds different rights. However, that result **does not prove** the sole cause was ACLs:

- The app may open files from a different working directory.
- The app may use a different registry location/profile.
- If elevation prompted for another account's credentials, user profile/`PATH` may differ.
- The app may have been launched by `ShellExecute` or a broker with different mechanics.
- A legacy app may have flawed logic writing into `Program Files`.

### Questions Layer by Layer

1. Is the executable found under the standard token?
2. Is the absolute path right?
3. Is a specific resource denied on read/write?
4. Which process token/identity is accessing?
5. Are required ACLs or policies missing?
6. Can the path/config/output directory be fixed instead of demanding admin?

**Least privilege:** Never elevate an entire script to admin just to mask a bug writing files into a directory designed as read-only.

## 35. PowerShell `ExecutionPolicy` Differs from NTFS Execute Permission

A `.ps1` script can exist and be readable by the user, yet PowerShell reports it cannot be loaded due to **Execution Policy**. This is a mechanism governing PowerShell script execution in certain contexts, **not an ACL**, and **not a security boundary strong enough** to replace access controls.

Observe:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Scopes such as `MachinePolicy`, `UserPolicy`, `Process`, `CurrentUser`, and `LocalMachine` follow precedence/contracts per platform/version. Group Policy can override local settings.

### Do Not Change Machine-Wide Policy Yourself

~~~powershell
# NOT recommended as a default:
# Set-ExecutionPolicy Unrestricted -Scope LocalMachine
~~~

If a script is blocked, check policy, file origin, signature, and organizational rules; requesting admin rights or disabling policy unconditionally is not the right fix.

### Different Invocation Forms Have Different Rules

- Running `.\script.ps1`: PowerShell checks script execution rules for the context.
- Running `powershell.exe -File script.ps1`: runs in Windows PowerShell with matching policy/context.
- Running `pwsh -File script.ps1`: uses PowerShell 7 with platform/runtime differences.
- Invoking an executable directly `& $exe`: does not turn an executable into a PowerShell script.

Distinguish **PowerShell script execution policy**, **Windows app control**, and **NTFS permissions** before intervening.

## 36. Mark of the Web, SmartScreen, AppLocker, and WDAC

A file downloaded from the Internet can carry **Mark of the Web** (zone metadata) and face stricter handling than locally created files. Windows can also enforce SmartScreen, AppLocker, or Windows Defender Application Control (WDAC) depending on configuration.

### Symptoms Can Differ

- PowerShell reports the script cannot run due to policy/signature.
- Windows displays a warning about files from an untrusted source.
- Executable is blocked by application control policy.
- File has read permission yet still cannot launch.
- Another user or another machine has a different policy.

### Do Not Lump Everything Under "Wrong ACL"

| Mechanism | Question to answer |
| --- | --- |
| NTFS ACL | Does the token have the required rights on the object? |
| ExecutionPolicy | Does the PowerShell session allow this script/source type? |
| Mark of the Web | How are the file's origin/zone attributes recorded? |
| SmartScreen | Are reputational protection warnings/rules active? |
| AppLocker/WDAC | Does application policy allow executing the file? |
| UAC | Does the current token hold required elevated privileges? |

For organization-managed policies, collect appropriate error codes/logs and work with administrators. **Never provide instructions to bypass protections** as a general fix for "program won't run".

## 37. PowerShell `Get-Item` Sees the File, Yet `&` Still Fails

Example:

~~~powershell
$exe = 'C:\Tools\Example\tool.exe'
$item = Get-Item -LiteralPath $exe -ErrorAction Stop

$item.FullName
# Only run executable after verifying trusted source:
# & $exe --version
~~~

Seeing a `FileInfo` proves certain metadata queries succeeded, **not that the executable can run**.

Other layers to check:

- NTFS read/execute/traverse permissions.
- Is the file a valid PE executable for Windows/architecture?
- Are required DLLs/runtimes present?
- Does Windows app control/policy block it?
- Is the executable locked or quarantined by antivirus?
- Did the process start and exit itself with a non-zero error code?
- Did the caller pass valid arguments and an appropriate working directory?

Similarly, `Test-Path -LiteralPath $exe` returning `True` does not verify signatures or certify "safe file". Never run untrusted binaries just to check `--version`.

## 38. Scheduled Tasks, Services, and IDEs: Different Identity/CWD/`PATH` from Terminal

When running via Task Scheduler, a service, or an IDE, the same script can fail because:

- **Run-as user/token** differs from the terminal.
- Task is configured to run when user is not logged on; no interactive desktop exists.
- **Start in**/working directory is blank or different.
- `PATH`/process environment differs from the user-configured shell.
- Network shares/mapped drives lack the same credentials.
- Output files are created with a different owner/ACL.
- PowerShell profiles are not loaded.
- The tool worked in the terminal only because of an alias/function or active virtual environment.

### Right Verification Sequence

1. Is the program/script path absolute or relative?
2. Do arguments contain quotes and special characters?
3. What is the working directory?
4. Under which identity does the task/service process run?
5. Are executable dependencies resolved from the **exact process's** `PATH`?
6. Are input/output paths real and accessible?
7. What logs/exit status and error category exist?

**Never edit your personal account's `PATH` and assume a service immediately picks it up.** Already-running processes keep their own environments and may not reinitialize after User/Machine changes.

## 39. WSL: Windows Paths and Linux Paths/Permissions Are Not Equivalent

A Windows file:

~~~text
C:\Work\run.sh
~~~

can appear inside WSL via a mapping such as:

~~~text
/mnt/c/Work/run.sh
~~~

when distro and mount settings support it. However:

- WSL Bash uses Linux `PATH` and distro process credentials.
- Windows PowerShell/CMD use Windows path syntax and tokens/ACLs.
- Windows filesystems inside WSL have permission semantics governed by DrvFS/mount metadata/config.
- Symlinks, case sensitivity, and newlines can differ.
- CRLF scripts from Windows can break shebangs inside WSL.
- `chmod +x` inside WSL does not guarantee Windows apps/ACLs or policies changed identically.

### Which OS Generated the "Permission denied"?

Determine **which process** issued the operation: a Linux Bash process in WSL, a Windows executable invoked via interop, or a Windows PowerShell process. Two OS/runtime layers can participate simultaneously; never substitute Windows `whoami.exe` for Linux `id` when judging Linux permissions.

## 40. Layered Diagnostic Workflow, Not Guesswork

When encountering an error, analyze in sequence:

~~~mermaid
flowchart TD
    A["Command fails"] --> B{"Identified shell and invocation?"}
    B -->|No| C["Bash / sh / CMD / PowerShell / WSL / service?"]
    B -->|Yes| D{"Did the shell resolve the command?"}
    C --> D
    D -->|No| E["Check typo, alias/function, PATH, PATHEXT, and installation"]
    D -->|Yes| F{"Did the error happen at process launch?"}
    F -->|Yes| G["Check exact executable path, traverse, x/ACL, policy, interpreter, loader"]
    F -->|No| H["Program ran; which input/output/dependency path failed?"]
    G --> I{"Evidence of access denial?"}
    H --> J["CWD, quoting, path, owner, provider, file format"]
    I -->|Yes| K["Identity + effective permissions + policy at operation"]
    I -->|No| L["ENOENT/ENOTDIR/ENOEXEC/arch/loader"]
    E --> M["Fix at smallest scope"]
    J --> M
    K --> M
    L --> M
    M --> N["Rerun in same context; verify result and exit status"]
~~~

### Five Questions You Must Be Able to Answer

1. **Who is running?** User/process token, groups, session, service account.
2. **What is running?** Where the command name resolved or exact executable path.
3. **Where?** Working directory, `PATH`, environment, mount/share, symlinks.
4. **Which operation failed?** Command lookup, exec, open input, write output, load dependency.
5. **What is the evidence?** Error category/`errno`, stderr, exit status, ACL/mode/mount/policy, logs.

Collecting these facts resolves most incidents without changing permissions. If something is unknown, mark it **unknown** rather than filling gaps with assumptions.

## 41. Read-Only Bash Pattern to Diagnose One Command or Path

Save the contents below into `inspect-command.sh` **inside a private learning directory**. The script **does not execute the supplied command**, does not alter `PATH`, and does not change permissions.

~~~bash
#!/usr/bin/env bash

# Read-only diagnostics for one command name or path.
# Usage: bash inspect-command.sh COMMAND_OR_PATH

set -u

if (( $# != 1 )); then
    printf 'Usage: bash inspect-command.sh COMMAND_OR_PATH\n' >&2
    exit 2
fi

target=$1

printf 'Shell PID: %s\n' "$$"
printf 'Working directory: %s\n' "$PWD"
printf 'UID: %s\n' "$(id -u)"
printf 'GID: %s\n' "$(id -g)"
printf 'Target: [%s]\n' "$target"

if [[ $target == */* ]]; then
    printf '%s\n' 'Mode: explicit path'

    if [[ -L $target ]]; then
        printf '%s\n' 'The path is a symbolic link.'
    fi

    if [[ -e $target ]]; then
        printf '%s\n' 'The path resolves to an existing item.'
    else
        printf '%s\n' 'The path does not resolve to an existing item.'
        printf '%s\n' 'Possible reasons: missing component, broken link, access restriction.'
    fi

    if [[ -d $target ]]; then
        printf '%s\n' 'Item type: directory'
    elif [[ -f $target ]]; then
        printf '%s\n' 'Item type: regular file'
    else
        printf '%s\n' 'Item type: other, missing, or inaccessible'
    fi

    [[ -r $target ]] && printf '%s\n' 'Read test: yes' ||
        printf '%s\n' 'Read test: no or unknown'

    [[ -x $target ]] && printf '%s\n' 'Execute/search test: yes' ||
        printf '%s\n' 'Execute/search test: no or unknown'

    if [[ -e $target || -L $target ]]; then
        ls -ld -- "$target"
    fi
else
    printf '%s\n' 'Mode: shell command name'

    if command -v "$target" >/dev/null 2>&1; then
        printf '%s\n' 'Shell resolves the name:'
        command -v "$target"
        type -a "$target"
    else
        printf '%s\n' 'Shell cannot resolve this name in the current context.'
    fi
fi

printf '%s\n' 'No target command was executed.'
exit 0
~~~

### Safe Testing Examples

~~~bash
bash ./inspect-command.sh bash
bash ./inspect-command.sh ./inspect-command.sh
bash ./inspect-command.sh /path/that/does/not/exist
~~~

These are examples only. Results depend on working directory and installed tools. The script neither modifies files nor executes `target`.

### Limitations to Understand

- `id`/`ls`/`type` may be unavailable or error in minimal images.
- `-r`/`-x` tests are **pre-checks**, not full predictors of future `execve`/`open` behavior.
- `test -e` may miss broken symlinks; `-L` helps record an extra signal.
- The script does not inspect SELinux/AppArmor/ACLs/mounts or loaders thoroughly.
- `type -a` and `command -v` output reflects the Bash session running the script; it does not represent login shells or other services.
- Untrusted input may contain newlines/control characters making logs hard to read; do not use this pattern as a security scanner.
- Exit status 0 means **diagnostics completed**, not that the target executable is safe or runnable.

**The pattern's goal is classification**, not a final verdict. Once a likely cause is spotted, verify at the failing operation in the exact process context.

## 42. Read-Only PowerShell Diagnostic Pattern

Save as `Inspect-CommandOrPath.ps1` on Windows if your organization allows diagnostic scripts. The code **does not invoke the target executable** and does not alter ACLs/`ExecutionPolicy`.

~~~powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Target
)

Write-Verbose 'Collecting read-only command/path evidence'

[pscustomobject]@{
    Kind = 'Context'
    PowerShellVersion = $PSVersionTable.PSVersion.ToString()
    ProcessId = $PID
    WorkingDirectory = (Get-Location).Path
    User = [Security.Principal.WindowsIdentity]::GetCurrent().Name
}

# Command lookup. Alias/function/cmdlet entries may be returned.
$commands = @(
    Get-Command -Name $Target -All -ErrorAction SilentlyContinue
)

foreach ($command in $commands) {
    [pscustomobject]@{
        Kind = 'Command'
        Name = $command.Name
        CommandType = $command.CommandType.ToString()
        Source = $command.Source
    }
}

# Literal filesystem path lookup; catches provider/path failures.
try {
    $item = Get-Item -LiteralPath $Target -ErrorAction Stop

    [pscustomobject]@{
        Kind = 'Path'
        ExistsAsItem = $true
        FullName = $item.FullName
        ItemType = $item.GetType().Name
        IsDirectory = $item.PSIsContainer
    }
}
catch {
    [pscustomobject]@{
        Kind = 'Path'
        ExistsAsItem = $false
        ErrorCategory = $_.CategoryInfo.Category.ToString()
        ExceptionType = $_.Exception.GetType().FullName
        ErrorId = $_.FullyQualifiedErrorId
    }
}
~~~

### Usage

~~~powershell
# If in the script's directory and allowed to run .ps1:
.\Inspect-CommandOrPath.ps1 -Target 'git'

# Or:
.\Inspect-CommandOrPath.ps1 -Target 'C:\Tools\Example\tool.exe'
~~~

### Why Not Use `try { & $Target }`?

Because executing an executable can trigger side effects: opening GUIs, modifying files, opening network connections, requesting admin, or running untrusted code. Initial diagnostics should stop at **lookup + metadata + provider errors**.

### Note on Cross-Platform PowerShell

This pattern uses `WindowsIdentity`, meant for **PowerShell on Windows**. When running `pwsh` on Linux/macOS, replace the identity part with appropriate OS APIs/tools. `Get-Item` and `Get-Command` remain valid, though filesystem/provider/permission semantics differ.

### Results Must Be Interpreted Carefully

`ExistsAsItem = $false` in the diagnostic object simply means `Get-Item` threw an error; it does not assert the physical file is completely absent. Read `ExceptionType`/`ErrorCategory`, then inspect ACLs and process token if needed.

## 43. Scenario A: Tool Runs by Absolute Path Yet Reports "command not found"

### Context

In a Bash shell, a user runs:

~~~bash
mytool --version
~~~

and gets `command not found`, yet:

~~~bash
/opt/team/bin/mytool --version
~~~

works.

### Reasoning

The second piece of evidence shows the **executable at the absolute path can run in that context**, yet the bare name did not resolve as expected. This strongly points to **`PATH` or command lookup**, not input file read permissions.

### Diagnostic Steps

~~~bash
command -v mytool
type -a mytool
printf 'PATH=%s\n' "$PATH"
ls -ld -- /opt/team/bin
~~~

If `/opt/team/bin` is absent from `PATH`, that clearly explains why the bare command was not found.

### Controlled Fixes

- For CI/scripts: use the absolute executable path or set `PATH` scoped to the job/process.
- For personal terminals: add the properly managed directory to `PATH` per tool documentation.
- Never use `sudo` to fix command lookup issues.
- Never add world-writable directories to `PATH` just to "make it findable".
- Never modify system-wide profiles when only one job needs the tool.

### Post-Fix Verification

Rerun under the **exact same shell/job environment**, comparing executable path and version. Do not rely only on a fresh terminal with a different `PATH`.

## 44. Scenario B: File Exists, User Still Receives "Permission denied"

### Context

A pipeline wants to read:

~~~text
/srv/team/private/reports/input.csv
~~~

The file has group read mode, yet the process runs under an account outside that group; or the `private` directory denies traversal to that account.

### Layers to Separate

1. What mode/ACL does the final file have?
2. Does every parent directory have search permission?
3. What are the identity and group list of the **actual process**?
4. Does the filesystem have SELinux/AppArmor/mount policies?
5. Which file is the app actually opening? Could cwd/quoting point elsewhere?

### Read-Only Evidence

~~~bash
id
ls -ld -- /srv /srv/team /srv/team/private
namei -l -- /srv/team/private/reports/input.csv
~~~

Run `namei` only on hosts with the tool and within permitted inspection rights. If policy restricts disclosing internal paths, do not publish full structures in public reports.

### Avoid Wrong Fixes

A developer might try `chmod 777 input.csv`, yet if a parent directory lacks `x`, that neither fixes traversal nor protects data. Proper fixes consider **least-privilege grants on the exact path component**, accounts/groups, and organizational policy.

## 45. Scenario C: Script Exists Yet Reports "No such file or directory"

### Context

`./deploy.sh` is present and looks executable:

~~~bash
ls -l ./deploy.sh
~~~

Yet:

~~~bash
./deploy.sh
~~~

reports "No such file or directory" or "bad interpreter".

### Reasoning Steps

- Check `pwd -P` and verify `./deploy.sh` truly exists in cwd.
- Check for broken symlinks.
- Inspect the shebang line, e.g., `#!/usr/bin/env bash` or another interpreter path.
- Inspect line endings with read-only tools like `sed -n '1l'`/`od`.
- Verify the interpreter is installed and resolves in the **process's environment**.
- If it is an ELF binary, inspect program interpreter/architecture with safe metadata tools.
- Check permission/mount policies only when symptoms align.

### Do Not Misinfer

The script file existing **does not mean the interpreter exists**. For a script with CRLF in its shebang, the bug is not `PATH` to the script. And if the path sits on a non-executable filesystem, the cause may be mount policy/permissions rather than "Bash is uninstalled".

## 46. Scenario D: PowerShell Sees the File, Yet Running It Is Blocked

### Context

~~~powershell
Test-Path -LiteralPath 'C:\Scripts\report.ps1'
~~~

returns `True`, yet:

~~~powershell
.\report.ps1
~~~

is denied.

### Distinct Causes

- `ExecutionPolicy` does not permit this script type.
- The file carries Mark of the Web or requires a signature.
- User/token lacks access permissions.
- Application control policy blocks it.
- Script was invoked from a different cwd or different path name.
- Script started and failed inside its own input/output logic.
- Missing module/runtime/dependency.

### Observe Before Changing

~~~powershell
Get-ExecutionPolicy -List
Get-Item -LiteralPath 'C:\Scripts\report.ps1' -ErrorAction Stop
whoami.exe /user
~~~

Depending on context, inspect error records from the actual run, policies, and accessible Event Logs. Never default to `Set-ExecutionPolicy Unrestricted` or `RunAs Administrator` as the solution.

### Key Distinction

If PowerShell reports "cannot be loaded because running scripts is disabled", evidence points toward policy; if `Get-Item` throws `UnauthorizedAccessException`, inspect ACLs/tokens; if a `module not found` error occurs **inside the script**, the launcher already succeeded in running the script.

## 47. Scenario E: Task Scheduler Fails to Run a Tool That Works in Terminal

A scheduled task may configure:

~~~text
Program: mytool.exe
Arguments: --input .\data.csv
Start in: (empty)
Run as: svc-reports
~~~

While a developer succeeds using their own user and shell.

### Classified Possibilities

| Evidence | Cause layer |
| --- | --- |
| Task fails to resolve `mytool.exe` | Task's `PATH`/command-lookup policy |
| Task resolves tool yet cannot find `.\data.csv` | Working directory / relative path |
| Task sees input yet gets Access denied | Identity/ACL/share permissions |
| Task invokes PowerShell script and hits `ExecutionPolicy` | Script policy/session |
| Task launches GUI yet shows no dialog | Non-interactive desktop/session |
| Task returns unexpected exit code | App error; check app logs/contract |

### More Durable Design

- Program/script uses a managed absolute executable path.
- Input/output uses absolute paths or explicit **Start in**.
- Account/token has least privilege on exact resources.
- Log and exit codes clearly identify errors.
- Avoid depending on mapped drives or interactive profiles.
- Never run the whole task as admin just to read a share file.

### Verification

Run in staging/test under the **same task account and configuration** when permitted; never treat developer terminal success as proof the production task will succeed.

## 48. Error Lookup and Evidence Gathering Table

| Message/symptom | Could be | Appropriate diagnostic check |
| --- | --- | --- |
| Bash: `command not found` | Typo, `PATH`, alias/function, missing tool | `type -a`, `command -v`, inspect `PATH` |
| Bash: `No such file or directory` at exec | Wrong path, broken link, missing interpreter/loader | CWD, `ls -ld`, shebang, `readelf` |
| Bash: `Permission denied` at exec | Execute/search permission, `noexec`, policy | `id`, mode/ACL, mount, security logs |
| Bash: `Exec format error` | Wrong format/architecture/shebang | File/arch/interpreter metadata |
| Bash: `bad interpreter ... ^M` | CRLF in shebang | Inspect first-line bytes |
| Binary exists yet shared lib error | Runtime/loader/library mismatch | Static metadata + loader logs |
| `126` | Found yet not executable in shell conventions, or app returned 126 | Context + stderr |
| `127` | Command not found in shell conventions, or app returned 127 | Context + stderr |
| `test -e` returns false on symlink | Broken symlink, missing or inaccessible target | `-L` and inspect components |
| `test -x` true yet exec fails | Interpreter, mount, architecture, policy | Separate execute permission from runnability |
| File mode grants group read yet app denied | Group inactive, parent traverse, ACL/MAC | `id`, `namei`, `getfacl`, policy |
| CMD: `not recognized` | CMD lookup/`PATH`/`PATHEXT` | `where.exe`, `PATH`, absolute path |
| CMD: `Access is denied` | ACL/token/policy, directory-vs-file | `whoami`, `icacls`, command context |
| PowerShell: command not found | Missing alias/function/cmdlet/application | `Get-Command -All` |
| PowerShell: path cannot be found | Wrong `LiteralPath`/cwd/provider, access | `Get-Item -LiteralPath -ErrorAction Stop` |
| PowerShell: unauthorized access | NTFS ACL, token, policy | Exception category, `whoami`, `icacls` |
| PowerShell script loading disabled | `ExecutionPolicy`/signature/source | `Get-ExecutionPolicy -List` |
| `Get-Command` sees app, `&` fails | Binary format, policy, ACL, deps, wrong args | Metadata + error record/exit status |
| App opens yet misses input | CWD, argument quoting, permissions | Absolute input path + app logs |
| Service fails only in production | Identity, `PATH`, session, ACL, MAC | Inspect exact process account/context |
| Task fails on `.\data.csv` | Start in/working directory | Task action + absolute path |
| WSL denied yet Windows opens | Two runtime/security semantics | Identify Windows vs. Linux process/path |
| Switching to Administrator makes it run | Different token/rights or context | Compare path, account, ACL, cwd, policy |
| Permissions changed yet error persists | Wrong root cause or cache/policy/race | Repeat evidence collection at right layer |
| Pipeline status 0 yet middle stage failed | Last-stage status masked error | Bash `PIPESTATUS`/`pipefail` or stage inspection |

### How to Read This Table

Each row lists **hypotheses and verification checks**, not one-to-one mappings. Use messages, error codes, and failing operations to prioritize checks; if evidence points elsewhere, revise your hypothesis instead of forcing the system into a preconceived story.

## 49. Exercises with Answers

Examples use illustrative files/paths. Only run read commands on resources you are authorized to inspect. Do not alter permissions, ACLs, mounts, execution policies, or run unfamiliar executables to complete exercises.
### Exercise 1 — Three Error Categories

**Question:** Are an unrecognized bare command, a missing input file, and a file blocked by ACL the same type of error?

**Answer:** No. They relate respectively to **command lookup**, **resource path**, and **permission/identity**. Identify which operation failed before fixing.

### Exercise 2 — `command -v`

**Task:** In Bash, verify whether the current shell resolves `git`.

**Answer:**

~~~bash
command -v git
type -a git
~~~

Output can be an alias, function, built-in, or executable—not solely a file path.

### Exercise 3 — Tool Missing from `PATH`

**Scenario:** `mytool` reports command not found, yet `/opt/tools/mytool` runs. Priority hypothesis?

**Answer:** The shell cannot find the bare name via `PATH` or command lookup. Inspect `PATH` and prefer an absolute executable path in automation. Do not jump to `sudo`/`chmod`.

### Exercise 4 — `which` and `type`

**Question:** Why is `which mytool` insufficient to see every way Bash resolves commands?

**Answer:** `which` is an external utility/alias depending on environment and may miss shell aliases/functions/built-ins. `type -a` is better suited to describe Bash resolution.

### Exercise 5 — Paths with Spaces

**Task:** In Bash, read `$path` which may contain spaces without word splitting.

**Answer:**

~~~bash
cat -- "$path"
~~~

`--` works when the utility supports it; quoting the whole path string is the key point.

### Exercise 6 — Working Directory

**Scenario:** A script lives at `/opt/app/scripts/run.sh`, while the caller is in `/tmp`. Where does `./config.json` point?

**Answer:** To `/tmp/config.json` relative to the current cwd, not automatically next to the script. Use a script-directory path or absolute config path for bundled resources.

### Exercise 7 — Read and Execute Permissions

**Question:** Can a `-rw-r--r--` file be executed directly via `./script.sh`?

**Answer:** Normally execute permission is missing so direct execution fails; `bash ./script.sh` can read the script file if readable/traversable and valid Bash, though it does not bypass all security policies.

### Exercise 8 — Directory `x`

**Question:** Why can a process still fail to read `data.csv` with `-rw-r--r--` along a path?

**Answer:** A parent directory may lack search/traverse `x` for the current identity, or an ACL/MAC policy denies it. Inspect every path component and user/groups.

### Exercise 9 — Observing Identity

**Task:** Print UID, GID, and supplementary groups of the current Bash process.

**Answer:**

~~~bash
id
id -u
id -g
id -G
~~~

Never substitute personal shell output for a different service process's identity.

### Exercise 10 — `namei -l`

**Question:** When is `namei -l /path/to/file` useful?

**Answer:** On Linux systems with the utility, it inspects each component, symlinks, and permissions/owners to spot a parent directory blocking traversal. It is not guaranteed present on all POSIX hosts.
### Exercise 11 — Owner/Group and ACLs

**Question:** If `ls -l` shows group read permission, is an account belonging to that group name on screen guaranteed to read it?

**Answer:** Not guaranteed. Check effective groups inside the process, ACL mask, parent traversal, filesystem, and security policies. Group changes may not have updated running sessions.

### Exercise 12 — SELinux

**Scenario:** Mode bits and ACLs allow access, yet a Linux process is still blocked. Where could that come from?

**Answer:** SELinux/AppArmor or an additional policy; inspect security logs/contexts for the exact operation. Never disable the policy yourself to "test".

### Exercise 13 — `noexec`

**Question:** Why is `chmod +x` insufficient when a file sits on a `noexec` mount?

**Answer:** Mount policy and file execute bits are separate layers. Review deployment/mount policy instead of remounting arbitrarily.

### Exercise 14 — Missing Interpreter

**Scenario:** `./run.sh` exists and is executable yet reports "No such file or directory". What should you check?

**Answer:** Shebang interpreter path, broken symlink, cwd, CRLF in shebang, ELF loader if binary, alongside permissions/paths.

### Exercise 15 — CRLF

**Task:** Inspect the beginning bytes of a script file to check for CRLF in the shebang without modifying the file.

**Answer:**

~~~bash
od -An -tx1 -N80 ./run.sh
~~~

Seeing `0d 0a` at the end of the first line indicates carriage return could affect the interpreter path. Do not run bulk conversions without authorization.

### Exercise 16 — Wrong Binary Format

**Scenario:** A file has the execute bit yet reports exec format error. Is adding permissions the right fix?

**Answer:** Usually no. Inspect binary format, architecture, ABI, shebang, or file corruption using appropriate static metadata tools.

### Exercise 17 — Code 126

**Question:** Does `$?=126` always prove the shell found the file yet permission was denied?

**Answer:** No. In many shells `126` relates to command found yet unexecutable, **but an application can return `126` itself**, and the cause can be format/policy rather than permissions alone.

### Exercise 18 — Code 127

**Question:** Does `$?=127` always prove `PATH` is wrong?

**Answer:** No. Usually command not found in shell conventions, yet programs can also return `127` themselves. Inspect stderr, command resolution, and context.

### Exercise 19 — Pipeline Status

**Scenario:** `missing-command | cat` yields overall exit code `0`. Why?

**Answer:** Some shells take the last stage's status when `pipefail` is off. In Bash, inspect `PIPESTATUS` right after the pipeline or configure `pipefail` appropriately.

### Exercise 20 — TOCTOU

**Question:** Does `[[ -r $file ]]` returning true guarantee `cat "$file"` immediately afterward succeeds?

**Answer:** No. Files, ACLs, symlinks, or mounts can change; the real operation must handle errors, especially on critical resources.
### Exercise 21 — CMD Unrecognized Command

**Task:** In CMD, check whether `mytool` is found by `where.exe` lookup.

**Answer:**

~~~bat
where.exe mytool
echo %PATH%
echo %PATHEXT%
~~~

`where.exe` does not cover every mechanism such as ShellExecute/App Paths or PowerShell functions.

### Exercise 22 — CMD Path Containing Spaces

**Scenario:** `C:\Program Files\My App\tool.exe` fails to run due to spaces.

**Answer:** Quote the executable path:

~~~bat
"C:\Program Files\My App\tool.exe" --help
~~~

Run only if the executable actually exists and is trusted.

### Exercise 23 — PowerShell Does Not Auto-Search Current Directory for Executables

**Scenario:** `tool.exe` is in the current directory, yet PowerShell does not recognize `tool`. Explicit way to invoke?

**Answer:**

~~~powershell
.\tool.exe
~~~

Or use an absolute path. Never add current directory `.` to `PATH`.

### Exercise 24 — `Get-Command`

**Task:** Observe command resolution in PowerShell.

**Answer:**

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue
~~~

Results can differ from Windows `where.exe` and do not validate binary trustworthiness.

### Exercise 25 — `Test-Path -LiteralPath`

**Task:** Check a path containing `[` without treating it as a wildcard.

**Answer:**

~~~powershell
Test-Path -LiteralPath 'C:\Data\report[1].csv'
~~~

A false value is insufficient to distinguish a missing file from provider/permission issues.

### Exercise 26 — Provider Errors

**Question:** Why use `Get-Item -ErrorAction Stop` inside `try/catch` when classifying PowerShell errors?

**Answer:** Some cmdlets emit non-terminating errors; `-ErrorAction Stop` allows catching the error record/exception to inspect category and type. Native CLIs require separate checks via stderr and exit code.

### Exercise 27 — Windows Token

**Task:** View current account SID, group memberships, and privileges on Windows.

**Answer:**

~~~powershell
whoami.exe /user
whoami.exe /groups
whoami.exe /priv
~~~

Never treat membership in the Administrators group as proof the token is elevated.

### Exercise 28 — NTFS ACL

**Task:** View a Windows file's ACL without modifying the ACL.

**Answer:**

~~~powershell
icacls.exe 'C:\Data\report.csv'
~~~

Only when permitted to inspect. Also check identity, inheritance, and share permissions when the file resides on a network share.

### Exercise 29 — `ExecutionPolicy`

**Scenario:** `report.ps1` exists yet reports scripts disabled. Which layer should be examined?

**Answer:** PowerShell `ExecutionPolicy`/origin/signature; check:

~~~powershell
Get-ExecutionPolicy -List
~~~

This is not equivalent to NTFS ACLs. Never edit machine-wide policy just to "fix" it.

### Exercise 30 — Mark of the Web and Application Control

**Question:** Why might a readable executable still fail to run outside NTFS ACLs?

**Answer:** SmartScreen, Mark of the Web related to file origin, AppLocker/WDAC, binary format, missing DLL/runtime, antivirus/quarantine, architecture, or file state. Collect evidence from the exact policy/layer.

### Exercise 31 — UAC

**Scenario:** A program runs under Run as administrator yet fails in a normal session. Is missing ACL permission definitely the only cause?

**Answer:** No. Token, account, working directory, config, and environment can all change; identify the denied operation and resource before elevating an entire script.

### Exercise 32 — Scheduled Task

**Scenario:** Task Scheduler running `.\input.csv` cannot find it, while the developer's terminal finds it.

**Answer:** Check Program/script, Arguments, Start in, run-as user, account permissions, and absolute input path. Never assume a task's cwd matches a terminal.

### Exercise 33 — Service Account

**Scenario:** A service cannot read a share that an interactive user can read.

**Answer:** Services have different identities/tokens/credentials and network access. Verify share/NTFS ACLs, account, and policies rather than using a user terminal's result as proof the service has permission.

### Exercise 34 — WSL

**Question:** Can `id` inside WSL replace `whoami.exe` on Windows when explaining NTFS/UAC?

**Answer:** No. Linux credentials and Windows tokens/ACLs are two distinct layers; determine which process/runtime is actually performing I/O.

### Exercise 35 — Choosing the Right Fix

**Scenario:** `git` runs via `/usr/bin/git`, yet bare `git` reports command not found. Should you run `sudo chmod -R 777 /usr/bin`?

**Answer:** No. Inspect Bash lookup/`PATH`/functions/cache and use case. Fix command resolution at the needed scope rather than opening filesystem permissions.

### Exercise 36 — Minimum Evidence

**Task:** Name at least four pieces of evidence to collect before diagnosing a command reporting "Access denied".

**Answer:** Collect **shell/launcher**, **exact command and path**, **current identity/token**, **working directory**, **failing operation**, and **error category/`errno` and exit status**, then add mode/ACL/mount/security policy as clues dictate. Never conclude from a lone message.
## 50. Checklist for Distinguishing Missing Permissions, Wrong Paths, and Missing Programs

- [ ] I know which **shell/launcher** is executing: Bash, POSIX `sh`, CMD, PowerShell, WSL, IDE, service, or task.
- [ ] I determined whether the command failed at **command lookup**, **process launch**, or **I/O inside the program**.
- [ ] I recorded the exact executable path and arguments, not just a short name.
- [ ] I do not treat "command not found" as sole proof a program is uninstalled.
- [ ] I use `command -v`/`type -a` to inspect Bash command resolution.
- [ ] I remember `which` does not always reflect all aliases/functions/built-ins.
- [ ] I check `PATH` of the **exact process**, rather than relying on another terminal.
- [ ] I never add `.` or untrusted directories to the front of `PATH`.
- [ ] I check Bash's command hash when `PATH` changed and the shell uses a stale path.
- [ ] I distinguish bare command names from `./relative` and `/absolute/executable`.
- [ ] I quote paths containing spaces and special characters.
- [ ] I never use `eval`/`Invoke-Expression` to build commands from untrusted data.
- [ ] I know caller `PWD`/working directory is not automatically the script directory.
- [ ] I inspect every path component when suspecting missing traverse permission.
- [ ] I distinguish `r`/`w`/`x` bits on files vs. directories.
- [ ] I do not equate file existence with readability or executability.
- [ ] I do not treat `test -r`/`test -x` as guarantees for subsequent operations.
- [ ] I identify the required user, effective UID/GID, and supplementary groups.
- [ ] I never substitute the developer shell's identity for a service/task account.
- [ ] I inspect ACLs/ACL masks when mode bits alone do not explain a failure.
- [ ] I remember SELinux/AppArmor can block access even when DAC permits it.
- [ ] I check mount options like `noexec` when execute bits are already set.
- [ ] I never use `chmod -R 777` to fix an unclear error.
- [ ] I check the shebang interpreter when a script exists yet reports `ENOENT`.
- [ ] I inspect for CRLF/`^M` on the shebang if a file moved from Windows to Linux.
- [ ] I distinguish a missing loader path from a missing shared library/runtime.
- [ ] I never run `ldd` on untrusted binaries as a first check.
- [ ] I check file format/architecture instead of blindly adding the execute bit.
- [ ] I know `126`/`127` are shell clues, not proof of a single root cause.
- [ ] I capture pipeline stage exit statuses when an earlier stage fails.
- [ ] I inspect stderr/logs of the **specific failing operation**.
- [ ] I understand TOCTOU and never treat existence/permission prechecks as atomic.
- [ ] I use `where.exe`, `PATH`/`PATHEXT` accurately when diagnosing CMD.
- [ ] I do not conflate CMD command lookup with ShellExecute/file association/App Paths.
- [ ] I use `Get-Command -All` to view PowerShell aliases/functions/cmdlets/applications.
- [ ] I use `-LiteralPath` when filenames contain wildcard characters.
- [ ] I distinguish `CommandNotFoundException`, path/provider errors, and access errors.
- [ ] I never treat `Test-Path=$false` as sole evidence of a missing file.
- [ ] I check native exit codes via `$LASTEXITCODE` when running external programs.
- [ ] I inspect Windows token, SID, groups, and NTFS ACLs when suspecting missing rights.
- [ ] I never assume Administrators members automatically hold an elevated token.
- [ ] I never run `icacls /grant Everyone:F` as a test step.
- [ ] I distinguish UAC, `ExecutionPolicy`, Mark of the Web, SmartScreen, and AppLocker/WDAC.
- [ ] I never disable application control/policy yourself just to get one binary running.
- [ ] I check the account, Start in, `PATH`, and share rights of Task Scheduler/services.
- [ ] I never equate Windows `PATH`/permissions with WSL Linux `PATH`/permissions.
- [ ] I observe only resources I am authorized to view and limit logging sensitive info.
- [ ] I propose a **fix at the exact layer with smallest scope**, including post-fix verification.
- [ ] I can cite specific evidence for the cause, not merely guess from an error message.

## 51. Takeaways

**The three error types to distinguish are fundamentally different.** Not recognizing a **command name** points toward shell lookup/`PATH`/`PATHEXT`, not proof a binary is uninstalled. A **nonexistent path or wrong working directory** prevents the shell/program from reaching the resource. A **permission/policy denial** means the OS or program refuses an operation on an object in that specific identity and context. Identical words like "not found" or "access denied" can originate from different layers, so always pinpoint **which operation failed**.

**On Linux/POSIX, file permissions are only part of the picture.** Reaching a file requires search/traverse permission on parent directories; running a script directly also requires execute permission, a valid interpreter, and compatible policy. `id`, `ls -ld`, `namei -l`, ACLs, SELinux/AppArmor, and `noexec` explain "file exists yet won't run". Missing shebang interpreters/ELF loaders can raise `ENOENT` even when the target file exists; CRLF can corrupt shebangs. Codes `126` and `127` are useful clues, yet do not replace error context or actual program return statuses.

**On Windows, command resolution and access control also span multiple layers.** CMD uses `PATH`/`PATHEXT` with its own rules; PowerShell has alias/function/cmdlet/application precedence and `Get-Command -All`. `Get-Item -LiteralPath` inspects files without proving an executable can run. NTFS ACLs, Windows tokens/UAC, PowerShell `ExecutionPolicy`, Mark of the Web, and application control are separate mechanisms. A scheduled task/service also carries a different identity, `PATH`, cwd, and network permissions from an open terminal.

**Safe fixes start from evidence.** Identify launcher, exact executable, arguments, cwd, effective identity, path components, error type, and operation. Run read-only checks first; never execute untrusted binaries, elevate an entire shell to admin, broaden permissions indiscriminately, or disable protections. Once the root cause is known, fix **one layer at the minimum scope**, then re-verify in the exact process/service context with actual exit status and business output. That is the foundation for building trustworthy, testable shell automation.
