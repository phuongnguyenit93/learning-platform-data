# Risks from Directories Writable by Others

## 1. Core issue: is the located program actually trustworthy?

When entering `tool --version`, the shell can look for program files in the directories listed by `PATH`. This mechanism is convenient because no absolute path is needed, yet it simultaneously creates a **trust boundary**: who can place, rename, or replace files inside the directories the shell searches?

Consider a hypothetical PATH on a Unix machine:

```text
/opt/shared-tools:/usr/local/bin:/usr/bin:/bin
```

If `/opt/shared-tools` comes first and others can write to that directory, a short command name can resolve to a program other than the one the operator intended. The risk does not come from command-name syntax; it comes from **who controls the contents at a search location**.

The situation is especially concerning when a script runs under an identity or higher privilege than the person who has write access to the directory: an automation task can inadvertently execute code outside the administrator's control. Even without privilege elevation, running the wrong program can corrupt data, leak session details, or break deployment results.

This lesson belongs to the **PATH and Command Lookup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to apply knowledge of shells, paths, quoting, environment variables, I/O streams, exit codes, and processes to identify hazards, audit safely in Bash/PowerShell, and design verifiable scripts. Initial review steps prioritize read-only operations; examples running a program version apply only to already-verified files. This lesson neither creates spoofed programs nor teaches replacing another user's executables.

## 2. Threat model: three conditions to evaluate

A risk of running the wrong program via PATH typically involves three factors together:

1. **Command source:** the task invokes a short name like `tool`, without specifying a verified executable file.
2. **Search location:** a directory on the command search path allows an actor outside the trust boundary to create, delete, rename, or replace entries.
3. **Execution context:** the calling process holds privileges, data, or impact that the other actor should not control.

```mermaid
flowchart TD
    A["Script calls short name: tool"] --> B["Shell or launcher resolves command"]
    B --> C["Evaluates search directories / layers"]
    C --> D{"Contains entry controlled by untrusted party?"}
    D -->|"No"| E["Proceed with provenance and integrity checks"]
    D -->|"Yes"| F["Risk of invoking wrong program"]
    F --> G{"Process holds privileges or sensitive data?"}
    G -->|"Yes"| H["Potential impact can be high"]
    G -->|"No"| I["Still risks wrong results and data loss"]
```

Not every writable directory is malicious. For example, `$HOME/.local/bin` may be owned by the **exact user running the command** and writable only by that user: that is normal for personal tools. The more important question is **who else** can alter its contents, and whether the executing account should trust that group.

Warning signs that elevate risk:

| Indicator | What to verify |
| --- | --- |
| World-writable directory | Who can create new entries, and is the directory on the command search path? |
| Group-writable directory | Are there group members who should not decide which programs this task runs? |
| Network / shared directory | Do share permissions and filesystem permissions allow other actors to alter files? |
| Project/CI tree with many contributors | Can executable files be generated or replaced by untrusted jobs, branches, or artifacts? |
| Directory in PATH is a symlink | Where does the link point, and who controls the target or parent directories? |
| Task runs as admin / service account | Do the people controlling the directory hold lower trust than the executing account? |

## 3. Directory write permission differs from file write permission

On Unix/Linux, permissions on a **directory** govern looking up, creating, renaming, and deleting entries inside it under filesystem rules. Someone with write and traverse permission on the containing directory can rename entries even if they do not own the existing file's contents, subject to additional restrictions.

Illustrative example of a directory:

```text
drwxrwxr-x  root developers  ... /opt/team-tools
```

Mode `775` indicates owner and group have write permission on the directory; others lack write permission according to mode bits. If the `developers` group includes individuals who should not govern which tools a service executes, placing this directory in that service's PATH creates a control conflict.

Comparison:

| Attribute | Regular file | Directory on Unix |
| --- | --- | --- |
| `r` | Read contents | List entry names (when combined with appropriate conditions). |
| `w` | Modify file contents | Create/delete/rename entries inside when required permissions are met. |
| `x` | Eligible to execute per OS mechanism | Traverse directory, look up entries by name. |

**Do not inspect only the permissions of the executable file itself.** Making a file read-only does not guarantee that pathname stays immutable if a directory containing it lets another actor swap entries. Check permissions on every parent directory, symbolic links, and other policies as well.

### 3.1. Effective permissions are not limited to owner/group/other

The mode-bits model is a starting point, not the whole picture. Unix systems may also enforce POSIX ACLs, platform ACLs, the sticky bit, filesystem flags, mount options, namespaces/containers, and additional protections. On Windows, NTFS permissions and network share permissions, token memberships, deny ACEs, and ACL inheritance all influence actual write capability.

When auditing, distinguish:

- **Owner:** the user or account assigned ownership.
- **Who can modify:** all accounts/groups that actually hold permission to create, rename, delete, or modify relevant contents.
- **Who executes:** the account/token running the command and the resources that process can access.

A directory owned by `root` can still be writable by a group or by everyone; ownership alone is not enough to declare safety. Conversely, a user-owned directory is not automatically unsafe if only that user can write to it and the process does not run with higher privileges.

### 3.2. Sticky bit does not turn a temporary directory into a trusted PATH

Unix-style temporary directories like `/tmp` typically carry mode `1777`: many users can create entries, while the sticky bit restricts certain delete or rename operations on entries owned by others. However, **others can still create new files with any unused name**. Thus, the sticky bit does not eliminate risk when using a temporary directory as a program lookup location.

This PATH example should never be used for critical tasks:

```text
/tmp:/usr/bin:/bin
```

The fix is not removing the sticky bit, but **never trusting a multi-user writable directory as a program source** for the task.

## 4. Easy-to-miss special directory types

### 4.1. Current directory in PATH

In many Unix shells, putting `.` in PATH makes the shell look up command names in the current working directory (CWD):

```text
.:/usr/local/bin:/usr/bin:/bin
```

CWD can change via `cd`, extracted directories, project workspaces, CI environments, or download folders. If a user or task enters an untrusted location, contents there can participate in program selection.

Similarly, an **empty component** in a Unix PATH—such as strings containing `::`, starting with `:`, or ending with `:`—can mean searching in CWD per shell rules. Never lazily append a trailing `:` to PATH:

```bash
# Examples to avoid — do not execute:
# PATH=".:$PATH"
# PATH="$PATH:"
```

To intentionally invoke a program in CWD, use a path like `./trusted-tool` after verifying the file's contents and permissions, rather than adding CWD to the entire session's PATH.

### 4.2. Relative directories

PATH does not have to contain only absolute entries. An entry such as `tools/bin` can be interpreted relative to the working directory; the target changes whenever the process changes CWD.

```text
tools/bin:/usr/bin:/bin
```

For automation and especially privileged tasks, use **absolute, controlled, and stable** directories. Check not only the path string, but also permissions on what it points to.

### 4.3. Build, cache, artifact, and download directories

A build tree or cache is often written by multiple stages. If it sits in PATH, an artifact from an unverified source can be chosen by the shell as a program, especially when scripts invoke short names and reuse workspaces.

Places to audit include: project build directories, artifact download directories, team shared drives, CI pipeline caches, and directories where other jobs can overwrite contents. What matters is **write permissions and data provenance**, not the folder's name.

In CI, separate directories holding **untrusted input source code** from directories holding **distributed, verified, and controlled tools**. Never put an artifact directory writable by low-trust jobs at the front of PATH for steps holding deployment tokens or release permissions.

## 5. Program lookup relies on more than PATH

### 5.1. Bash: aliases, functions, builtins, and lookup cache

In Bash, command names like `cd` and `printf` can be builtins, while another name can collide with an alias or function. Thus the shell does not search PATH for a file every time a command name is typed.

```bash
type -a git
command -v git
type -a printf
```

`type -a` lists all ways Bash recognizes the name, while `command -v` shows the corresponding resolution. If a name is an alias or function, checking file paths in PATH alone is insufficient to understand actual behavior.

Bash also caches previously looked-up paths. When suspecting an executable was moved or cached state is stale, inspect with `hash` and refresh with `hash -r`. However, **clearing the cache does not fix a PATH containing untrusted directories**.

### 5.2. PowerShell and Windows have distinct rules

PowerShell has aliases, functions, cmdlets, and external applications. Use:

```powershell
Get-Command git -All
Get-Command Get-Location -All
```

to inspect items matching a command name. On Windows, `PATHEXT` can influence program extension matching; different external invocation mechanisms can also apply **search orders outside PATH**, such as the application directory or CWD depending on the API used.

PowerShell normally requires writing `.\tool.exe` to intentionally run a program located in CWD rather than treating CWD as a command lookup directory for short names. Even so, **do not assume every native Win32 call shares PowerShell's rules**. An application may spawn child processes using Windows APIs with their own search order.

Windows also has the risk of finding and loading libraries (DLLs) from untrusted locations. That is a **separate mechanism** from shell command-name resolution via PATH; never treat a PATH review as a complete audit of DLL issues.

### 5.3. Privileged tasks require a different perspective

A personal terminal running under a user account and a deployment task running under a service account can invoke the same `tool` with completely different consequences. Using `sudo`, service managers, scheduled tasks, or CI runners can alter PATH and process identity per policy.

Some `sudo` configurations enforce a managed PATH option such as `secure_path`; do not assume `sudo` always preserves the user's PATH or always eliminates every risk. Verify the actual operational policy.

In particular, never place a directory controlled by a low-privilege account in the PATH of a high-privilege process. When running with elevated privileges, even a file placed there by a regular user account must not automatically become trusted code.

## 6. Defensive inspection in Bash: observe, do not run unknown files

### 6.1. Inspect how a program name resolves

Suppose the application expects to use `git`:

```bash
type -a git
command -v git
```

Compare the output against the **organization-approved installation path**. If the command resolves somewhere unexpected, do not rush to run that binary to “test” it before knowing its provenance.

In a context where PATH is suspected of compromise, even invoking `ls`, `stat`, or `git --version` by **short name** could hit an unintended file. Therefore, during initial inspection use shell builtins or programs at independently verified absolute paths.

### 6.2. Auditing each PATH entry using Bash builtins

The example below **calls no external programs**, only splitting PATH on `:` and performing a preliminary check with Bash syntax. It does not modify PATH, execute any discovered entry, or create files:

```bash
rest=$PATH
while :; do
    if [[ $rest == *:* ]]; then
        dir=${rest%%:*}
        rest=${rest#*:}
        is_last=0
    else
        dir=$rest
        is_last=1
    fi

    if [[ -z $dir ]]; then
        printf 'WARNING: empty PATH entry (may resolve to CWD)\n'
    elif [[ $dir != /* ]]; then
        printf 'WARNING: relative PATH entry: %s\n' "$dir"
    elif [[ ! -d $dir ]]; then
        printf 'DIRECTORY NOT FOUND: %s\n' "$dir"
    elif [[ -w $dir ]]; then
        printf 'NEEDS REVIEW: current account can write: %s\n' "$dir"
    else
        printf 'No write access seen for current account: %s\n' "$dir"
    fi

    if (( is_last == 1 )); then
        break
    fi
done
```

**Limitations of the `-w` test:** it checks only write capability for the current identity in the context running that snippet; it does not answer “can another user write here?”. A directory not writable by **you** may still be writable by **another group or another service account**. Moreover, symbolic links, ACLs, mounts, parent directories, and additional security controls must be checked separately.

The snippet also treats only paths starting with `/` as absolute under Unix syntax; do not use it to parse Windows PATHs. An entry marked “no write access seen” is **not a safety certification**.

### 6.3. Verifying permissions and parent directories

After identifying directories needing review, use **trusted system tools available on the machine** to inspect permissions, for example:

```bash
# Illustrative only; verify ls/namei tools before use:
ls -ld -- /opt/team-tools
namei -l -- /opt/team-tools/tool
```

`ls -ld` shows the directory's owner, group, and mode bits. `namei -l` on many Linux systems displays all path components and permissions, useful for spotting a modifiable parent directory. On macOS or other Unix systems, `namei` may not be installed; use the equivalent tool.

If the system uses ACLs, you may need `getfacl` or the platform's ACL tool. Files behind symlinks must be evaluated at their **real target**, not merely the friendly link name. Never rely on a single command's output to conclude effective permissions for all accounts.

## 7. Defensive inspection in PowerShell and Windows

### 7.1. Observing which command gets selected

```powershell
Get-Command git -All |
    Select-Object CommandType, Name, Source, Definition
```

On Windows, you can additionally consult:

```powershell
where.exe git
```

`where.exe` finds matching files per Windows utility rules; it does not list aliases, functions, and cmdlets that PowerShell may prioritize. Do not assume a `where.exe` result represents PowerShell's entire command resolution.

### 7.2. Listing PATH directories and inspecting access permissions

The snippet below reads the PATH list and inspects existence and ACLs of each directory; it does not write or launch files from those directories:

```powershell
$pathSeparator = [string][IO.Path]::PathSeparator
$directories = $env:PATH -split [regex]::Escape($pathSeparator)

foreach ($directory in $directories) {
    if ([string]::IsNullOrWhiteSpace($directory)) {
        Write-Warning 'Empty PATH component detected: requires inspection'
        continue
    }

    if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
        Write-Warning "Directory not found: $directory"
        continue
    }

    Write-Output "Directory: $directory"
    Get-Acl -LiteralPath $directory |
        Select-Object Owner, Access
}
```

On Windows, `Get-Acl` shows the object's owner and allow/deny access entries (typically including inherited entries). An `Allow` entry for a broad group like `Users` or `Everyone` granting modify/create rights must be analyzed in the context of tokens and inheritance. `Get-Acl` **does not compute full effective permissions for every account**; you must also review group memberships, deny ACEs, network share permissions, parent directory permissions, and system policies.

For a directory on Windows, the system utility `icacls` can also display ACLs:

```powershell
# Replace path with an actual, verified directory:
# icacls 'C:\Tools\bin'
```

Never edit ACLs by guesswork, and especially never grant `Full Control` to broad groups merely as a “quick fix” for command execution errors.

### 7.3. Differences between Windows and Unix

| Aspect to inspect | Bash on Unix/Linux | PowerShell on Windows |
| --- | --- | --- |
| Common PATH separator | `:` | `;` |
| Empty entry / CWD | Can be interpreted as CWD; avoid relying on this behavior. | Rules depend on specific lookup mechanism; still remove empty entries and avoid unclear paths. |
| Directory permissions | Mode bits, groups, ACLs, and system policies | NTFS ACLs, tokens, share permissions, and other policies |
| Command name diagnostics | `type -a`, `command -v` | `Get-Command -All`, optionally plus `where.exe` |
| Case sensitivity | Pathnames are typically case-sensitive | Typically case-insensitive on common Windows filesystems, with configuration exceptions |

Cross-platform compatibility requires verifying the real environment. Never copy PATH syntax or resolution commands verbatim from Bash to PowerShell or vice versa.

## 8. Mitigations when writing scripts

### 8.1. Use explicitly specified program paths

When a task must run a specific program, configure an **absolute path** to an installation controlled by your organization:

```bash
#!/usr/bin/env bash
git_exe='/usr/bin/git'   # Example for a specific Linux machine

if [[ ! -f $git_exe || ! -x $git_exe ]]; then
    printf 'Expected git program not available\n' >&2
    exit 1
fi

"$git_exe" --version
```

This example assumes the path exists and is controlled on the target system; it does not apply verbatim across every Linux/macOS machine. **Checking `-x` confirms only one execution condition, not that the program is trustworthy**. Installation governance, ownership, parent directory permissions, release integrity, and system controls are also required.

In PowerShell:

```powershell
$GitExecutable = 'C:\Program Files\Git\cmd\git.exe'  # Example

if (-not (Test-Path -LiteralPath $GitExecutable -PathType Leaf)) {
    throw "Expected program not found: $GitExecutable"
}

& $GitExecutable --version
```

The call operator `&` handles paths with spaces; verify the program's location and source before executing. This path is likewise illustrative of one install layout, not mandatory across all Windows machines.

### 8.2. Use a minimal PATH in high-assurance processes

When software must invoke programs by name, configure PATH to include only **audited, controlled directories**. Illustrative Bash example:

```bash
(
    # Use only if /usr/bin and /bin are verified on the target host
    PATH='/usr/bin:/bin'
    export PATH
    command -v git || printf 'git is not in expected PATH\n' >&2
)
```

Parentheses `( ... )` create a subshell environment so the parent session's PATH stays unchanged. Which directories belong in the list depends on OS and system setup; there is no single “safe default” PATH for all machines. For CI jobs or services, PATH configuration should live in deployment definitions managed by authorized operators.

**Note:** a safer PATH does not replace verifying code, signatures/hashes, write permissions, symlinks, or how that program invokes further child tools.

### 8.3. Separate build permissions from execution permissions

Never let a low-trust job or account modify tool directories used by privileged deployment steps. When consuming build outputs:

1. Produce artifacts in a workspace matching the source's trust level.
2. Verify provenance and integrity per organizational policy.
3. Publish into a location writable only by authorized principals.
4. Invoke via an explicit path or from a controlled PATH.

This is the principle of **separating data producers from those authorized to decide which code runs**. Release pipelines may include signing, hashing, testing, and approvals, and should never rely merely on a directory name “looking standard”.

### 8.4. Avoid opening permissions globally

Fixes like `chmod -R 777` or granting `Everyone: Full Control` on tool directories typically make matters worse. A directory in PATH needs policy governing **who can read, who can execute, and most importantly who can replace programs**, not “everyone has all permissions” for convenience.

When permissions must be adjusted, establish the owner, responsible administrative group, and least-privilege access. Permission changes on real resources must be performed by authorized personnel per system policy.

## 9. Response workflow when an untrusted PATH is discovered

Suppose an automated task's search path contains a directory managed by an external group. Do not immediately delete data or test-run files inside it. Defensive workflow:

1. **Capture minimal context:** shell/version, account/token, PATH of the affected process itself, and names of commands used. Avoid logging tokens, passwords, or full environments.
2. **Identify actual execution paths:** use shell command resolution tools, accounting for aliases, functions, caches, PATHEXT, and native launch mechanisms.
3. **Audit write permissions:** inspect the PATH directory, parent directories, symlinks/targets, ACLs, user groups, and network share permissions if applicable.
4. **Assess the trust boundary:** are principals able to modify the directory authorized to control code running under the target account? Does the task access secrets or deployment capabilities?
5. **Contain risk:** temporarily remove the uncontrolled entry from the job's PATH, invoke programs via verified paths, and verify integrity as needed.
6. **Fix at the configuration source:** update CI/service environments, install packages, or permission policies per organizational change process. Re-evaluate after fixing.

If there are signs a program **has already been replaced**, coordinate with incident response procedures rather than erasing evidence or running the suspect binary yourself. PATH reveals only one risk class; other loading mechanisms for libraries, plugins, or scripts must also be assessed within incident scope.

## 10. Differentiating risk levels across scenarios

| Scenario | Initial assessment |
| --- | --- |
| Individual user runs tools they installed in a directory writable only by themselves | Usually appropriate for personal use; still need to trust the tool source. |
| Admin script calls short command names from a world-writable directory | High risk; execution privilege and directory control are mismatched. |
| Release CI uses an artifact directory from a job processing unreviewed code | Must isolate trust levels and verify artifacts before treating them as tools. |
| PATH directory maintained jointly by a trusted admin team | Can be acceptable under operational model after verifying group membership and change controls. |
| PATH points to a symlink whose target is writable by outsiders | Must evaluate target and parent directories; link name confers no trust. |
| Tool installed properly in a safe directory yet process loads DLLs/plugins from elsewhere | Residual risk exists outside PATH command-name resolution. |

Risk evaluation always depends on **who can write, who runs, what runs, and what it can access**. Never use a single mode-bit threshold or directory name alone for absolute conclusions.

## 11. Self-check exercises

### Exercise A — Identifying risk indicators

A Unix system has PATH:

```text
/home/shared/bin:/usr/bin:/bin
```

The directory `/home/shared/bin` allows multiple accounts outside the operations team to create and delete files. A privileged deployment job invokes `report-tool` by short name.

**Question:** What are the two primary risk factors? **Answer:** an untrusted directory precedes system directories in PATH, and the job holds higher privileges than the group able to modify that directory. Identify the real program and move the job to a controlled tool source.

### Exercise B — Is the sticky bit enough?

Someone proposes adding `/tmp` (mode `1777`) to an admin script's PATH because it has the sticky bit set.

**Answer:** bad idea. The sticky bit restricts certain delete/rename operations, yet does not stop others from creating new entries with unused names. A shared temp directory does not become a trusted program repository just because it has a sticky bit.

### Exercise C — Choosing inspection commands across two shells

You need to know how the `git` command currently resolves.

```bash
type -a git
command -v git
```

```powershell
Get-Command git -All
```

**Question:** Do these commands prove the located file is safe? **Answer:** no. They show how resolution occurs; you must verify the path, write permissions, installation source, and integrity commensurate with risk.

### Exercise D — Directory permissions or file permissions?

An executable file is set read-only for other users, yet its parent directory lets an external group rename or delete entries.

**Answer:** read-only permission on the file is insufficient. Ability to alter entries in the parent directory can allow replacing the path the shell resolves. Protect the containing directory and any traversable or modifiable points along the path chain.

### Exercise E — Should you edit the machine-wide PATH?

A script runs only one verified tool at a specific location, yet the author plans to add that directory to the system-wide PATH.

**Answer:** unnecessary. Invoke it via an absolute path, or configure PATH scoped to that job/process if it must be called by name. System-wide edits widen blast radius and require explicit governance and testing.

### Exercise F — Evaluating two kinds of checks

In Bash, `[[ -w /opt/tools ]]` returns false. Can you conclude nobody else can write to `/opt/tools`?

**Answer:** no. The `-w` test reports only write capability in the context of the running identity; another user or group may hold permissions you lack. Inspect owner, groups, ACLs, parent directories, and system policies.

## 12. Secure design checklist

- **Execution source:** is the command invoked via a verified path or a short name that could be shadowed? Are any aliases/functions/shims involved?
- **Search directories:** does PATH contain relative entries, empty entries, `.`, temp folders, caches, or shared directories writable by outsiders?
- **Write control:** who can create, rename, or replace files at each lookup point? Are any symlinks or parent directories weaker?
- **Privilege boundary:** do path controllers hold lower privilege than the calling process? Does the script hold secrets, release rights, or system modification capabilities?
- **Configuration scope:** can an absolute path or job-scoped PATH be used instead of changing everyone's PATH?
- **Verification evidence:** has command resolution been observed under the exact Bash/PowerShell, user account, and CI/service environment?

**Conclusion:** a directory in PATH is not just a storage folder; it is a point from which the shell can choose **code to execute**. Securing command search paths means controlling directory write permissions, path components, and tool supply chains, while limiting privileges and verifying the exact selected program. Doing so reduces the risk of executing unintended commands and makes Bash/PowerShell automation safer and easier to audit.
