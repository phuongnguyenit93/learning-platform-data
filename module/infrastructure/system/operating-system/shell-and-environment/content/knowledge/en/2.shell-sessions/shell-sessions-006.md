# Working Directory, User Identity, and Effective Permissions

## 1. Three Factors That Determine Whether a Command Runs Correctly

When you enter `cat config.json` or `./deploy.sh`, the shell does not execute the command in a vacuum. Every command-line session has context: the **current working directory** determines how many relative paths are resolved; the **running identity** determines whom the program represents; and **effective permissions** determine which operations the operating system actually permits. These three factors interact, yet they are not the same thing.

For example, a user might open the right project but fail to modify a file due to lacking write permission. Conversely, the same user with write permission who runs a script from a different directory causes `./config.json` to point to the wrong location. A task running in CI or a service may run into both issues because its working directory and runtime account differ from an interactive terminal.

Goal of this lesson in the **Shell Sessions** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: clearly identify where paths are resolved, under which identity a program runs, which mechanism checks permissions, and how to diagnose differences between Bash and PowerShell. This skill is foundational for writing scripts, configuring `PATH`, controlling processes, and building safe, verifiable automation.

## 2. Current Working Directory (CWD)

The **current working directory (CWD)** is the base location from which the system resolves relative paths in the context of a process or shell session. Absolute paths do not depend on CWD, whereas `./data/report.csv` and `../config/app.yml` usually do.

Suppose a project has this structure:

```text
workspace/
├── app/
│   └── run.sh
├── config/
│   └── settings.json
└── data/
    └── input.csv
```

When CWD is `workspace/`, `./config/settings.json` points to the configuration file. When CWD is `workspace/app/`, that same string points to `workspace/app/config/settings.json`, which may not exist. The location of `run.sh` **does not automatically** become CWD simply because it is being executed.

### 2.1. Viewing and Changing CWD in Bash

```bash
pwd                 # Print current working directory
pwd -P              # Print physical path, resolving symlinks when possible
ls -ld .            # Inspect metadata of the current directory itself
cd /tmp             # Change to /tmp on Unix systems
cd -                # Return to the previous directory
cd                  # Go home according to shell session configuration
```

In Bash, `cd` is a builtin that changes the working directory of the **current shell**. External programs invoked afterward normally inherit the new CWD at launch time:

```bash
pwd
bash -c 'echo "Child process directory: $PWD"; cd /; pwd'
pwd
```

In this example, the child Bash starts at the inherited location and then changes to `/`. The final `pwd` in the parent shell is still in the previous directory: a child process cannot use `cd` to change the parent process's CWD.

Some shells preserve a **logical** path traversed through symbolic links. Consequently, `pwd` or `$PWD` may yield a different string than `pwd -P`. When you need the physical path, use `pwd -P`; when you want to display the exact path the user navigated, `pwd -L` is usually appropriate.

### 2.2. Viewing and Changing Location in PowerShell

```powershell
Get-Location
Set-Location -LiteralPath $env:TEMP
Get-Location
Push-Location -Path $HOME
Get-Location
Pop-Location
```

In PowerShell, `pwd` is an alias for `Get-Location`, and `cd` is an alias for `Set-Location`. `Push-Location` saves the previous location before switching, while `Pop-Location` restores the location from the stack.

There is an important difference: PowerShell supports **providers**, such as `FileSystem`, `Env:`, and on Windows also `Registry`. `Get-Location` can return a provider location rather than a regular filesystem directory path. `$PWD` is a PowerShell location object, not the same string type as Bash's `$PWD`. For paths passed to native programs, explicitly select a `FileSystem` location and convert it into an appropriate file path.

```powershell
Get-Location -PSProvider FileSystem
$currentPath = (Get-Location -PSProvider FileSystem).Path
Join-Path $currentPath 'config.json'
```

Native programs launched by PowerShell still run in a context with a filesystem working directory; commands operating directly on a PowerShell provider follow that provider's path rules.

### 2.3. Working Directory vs. Script Directory

This is a common cause of "works manually, fails in CI". For instance, when sitting in `workspace/` and running `bash app/run.sh`, relative paths inside the script may still be resolved from `workspace/`. If you need to load resources located **next to the script**, construct paths based on the script's location rather than blindly relying on CWD.

Example in a Bash script:

```bash
#!/usr/bin/env bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
config_file="$script_dir/../config/settings.json"
echo "Reading config from: $config_file"
```

`BASH_SOURCE` is a Bash feature; this snippet retrieves the script file's directory and builds the path to the config file. In complex deployments with symbolic links pointing to the **script file itself**, explicit rules are still needed on whether to follow the link path or final target.

Equivalent example in a `.ps1` file:

```powershell
$configPath = Join-Path $PSScriptRoot '../config/settings.json'
Write-Output "Reading config from: $configPath"
```

`$PSScriptRoot` reflects the directory containing the running script; when typing commands directly at a prompt outside a script, it may not have the same meaning. `Join-Path` combines path segments in a PowerShell-appropriate way.

### 2.4. Quoting, Paths, and Reproducibility

Directory names containing spaces are normal, such as `Project Files`. In Bash, enclose paths in quotes when passing them as a single argument to prevent word splitting:

```bash
cd "$HOME/Project Files"
cat "./input files/data.csv"
```

In PowerShell, also pass path arguments as strings and prefer `-LiteralPath` when you want characters that could be wildcards handled literally:

```powershell
Set-Location -LiteralPath (Join-Path $HOME 'Project Files')
Get-Content -LiteralPath './input files/data.csv'
```

If the directory does not exist yet, these examples will fail; that is behavior to handle, not proof of lacking permissions. When writing automation, explicitly choose the starting directory and input paths. Do not assume that terminal, IDE, cron, services, or CI all start in the same CWD.

## 3. Process User Identity

The **logged-in user** is information about the login session, whereas the **identity used by the process** is the data checked by the operating system when the program requests access to resources. Both often match, yet they can differ in environments with `sudo`, service accounts, impersonation/run-as mechanisms, or privilege elevation.

### 3.1. Unix/Linux: UID, EUID, GID, and Supplementary Groups

On Unix/Linux, accounts are represented by numeric IDs. Key concepts:

| Component | Role |
| --- | --- |
| Real UID | Records the original identity associated with the process; useful when explaining identity transitions. |
| Effective UID (EUID) | Usually the identity used in most permission-check decisions. |
| Effective GID | Primary effective group of the process. |
| Supplementary groups | Additional groups of the process that can grant extra access. |
| Additional privileges / capabilities | Mechanisms that can grant special privileges beyond the basic owner/group/other model. |

Most ordinary interactive shells have matching real UID and effective UID. However, running through a user-switching tool or a program with special mechanisms can change this relationship. Linux also has *filesystem UID/GID*, ACLs, and additional security mechanisms; thus EUID is a useful starting model, not the entire permission-evaluation algorithm.

Diagnostic commands:

```bash
whoami         # Username corresponding to the effective identity
id             # UID, GID, and groups
id -u          # Effective UID
id -ru         # Real UID on systems supporting this option
id -G          # Group IDs
groups         # Human-readable list of groups
```

Do not treat `$USER`, `$LOGNAME`, or the home directory name as definitive proof of current permissions. They can be inherited environment variables, reassigned, or fail to reflect an identity switch.

A process can be launched under another identity using a tool like `sudo -u username command` if system policy permits. Running under another identity affects read/write access, port binding, signal delivery, and many other resources. Do not add `sudo` out of habit just to make error messages disappear.

### 3.2. Windows: Accounts, Security Tokens, and UAC

On Windows, a process normally carries an **access token** containing the user's SID, groups, special privileges, and related metadata. The system compares the token against a resource's security policy. Two PowerShell sessions opened under the same account name can still hold different tokens when one runs normally and the other is elevated via UAC.

Run in PowerShell on Windows:

```powershell
whoami
whoami /user
whoami /groups
whoami /priv
```

Check whether the current token has the Administrators role enabled:

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
```

The Boolean value here is a useful indicator of an administrative session on Windows, yet it does not guarantee **every** operation is allowed: NTFS permissions, network share permissions, service-specific rights, UAC state, and additional policies can still restrict access.

### 3.3. How Do Child Processes Inherit Identity?

Normally, a child process is created with appropriate security credentials from the calling process and inherits the initial CWD, unless the API or launcher specifies otherwise. **Normal inheritance** does not mean **permanently identical**: mechanisms switching accounts, tokens, UIDs, or privileges can produce a different execution context.

```mermaid
flowchart TD
    A["Shell session"] --> B["CWD + environment"]
    A --> C["Process identity / token"]
    B --> D["Launch child program"]
    C --> D
    D --> E["Request open, read, write, or execute"]
    E --> F{"OS checks permissions"}
    F -->|Allowed| G["Operation succeeds"]
    F -->|Denied| H["Permission denied / Access is denied"]
```

If a script modifies environment variables or working directory in a child process, those changes do not flow back to the parent shell. Likewise, running one command via a service account does not mean the current user's terminal now carries that service's identity.

## 4. Effective Permissions Are the Permissions Actually Available at Access Time

**Effective permissions** are the result of the operating system evaluating the security identity, permissions assigned to the resource, and additional rules at the time of the operation. File ownership, login username, or a single `ls -l` line alone is not enough for certainty.

### 4.1. Linux/Unix: Owner, Group, Other, and rwx

In the traditional permission representation, each file or directory has three permission sets:

| Permission Set | Applies To |
| --- | --- |
| Owner | User owning the file/directory. |
| Group | Owning group when the process matches per permission-check rules. |
| Other | Processes falling into neither of the two cases above. |

The three characters `rwx` stand for read, write, and execute, respectively. Example:

```text
-rw-r----- 1 alice dev 2048 ... settings.json
drwxr-x--- 2 alice dev 4096 ... reports/
```

- `settings.json` has mode `640`: owner read/write; group read; other has no permissions per mode bits.
- `reports/` has mode `750`: owner read/write/traverse; group read/traverse; other has no permissions per mode bits.
- Leading `-` indicates a regular file; `d` indicates a directory. A `+` or extended symbol can indicate ACLs or extra metadata, depending on the system.

You cannot interpret `rwx` identically for directories and files:

| Permission | Regular File | Directory |
| --- | --- | --- |
| `r` | Read file contents. | List entry names inside, subject to additional permissions. |
| `w` | Modify file contents. | Create/delete/rename entries when combined with directory traversal and other rules. |
| `x` | Allow executing the file per OS mechanisms. | Traverse through the directory and look up names inside. |

For example, lacking `x` on a parent directory can cause access to a child file to be denied even if the file grants read permission. Conversely, having `w` on a file does not necessarily allow deleting it: deletion is typically governed by permissions on the **containing directory** and rules like the sticky bit.

Inspect details in Bash on Unix:

```bash
pwd
id
ls -ld .
ls -ld ..
ls -l ./settings.json  # Run when this file actually exists
```

On Linux you can use `namei -l /path/to/file` to inspect each path component, or `getfacl` when ACLs are supported. These utilities are not uniform across every Unix/macOS system.

**Note:** even when mode bits appear permissive, ACLs, read-only mounts, SELinux/AppArmor, filesystem flags, container policies, or missing parent directory permissions can still cause operations to fail.

### 4.2. How `umask` Affects Creating New Files

On Unix, `umask` is a mask applied to permissions requested by a program when **creating** files or directories; it does not change permissions of existing files. With common creation modes, a mask of `027` yields at most `640` for new files (from requested `666`) and `750` for new directories (from `777`), before additional permission mechanisms.

Example to run inside a dedicated practice directory, avoiding name collisions:

```bash
(
    umask 027
    : > example-created-file.txt
    mkdir example-created-dir
    ls -l example-created-file.txt
    ls -ld example-created-dir
)
```

Parentheses create a Bash subshell context so changing `umask` does not affect the parent shell. Actual results may differ when a program requests a more restrictive mode or the system applies default ACLs. Do not use `chmod -R 777` to "fix" access errors; that typically opens permissions too wide and hides the root cause.

### 4.3. Windows: NTFS Permissions, ACL Inheritance, and Network Shares

On Windows, for NTFS files/folders, permissions are represented by an **ACL** containing entries granting or denying access to user/group SIDs. Common permission levels include Read, Write, Modify, Read & Execute, and Full Control. Permissions can be inherited from parent folders, and **deny** entries can affect evaluation in ways you cannot infer simply from one group having an allow entry.

In PowerShell at a filesystem location:

```powershell
Get-Location -PSProvider FileSystem
Get-Acl -LiteralPath . | Format-List Owner, Access
```

`Get-Acl` displays declared access entries on the object; it **does not automatically compute the final effective permissions** of the running account in every scenario. When accessing network shares, **share permissions** also apply in addition to filesystem permissions. Files locked by another application, other protection mechanisms, or non-existent resources can also produce errors easily mistaken for missing permissions.

## 5. How Do CWD and Permissions Combine?

Suppose a script uses `./logs/output.log`:

1. The shell or program resolves `./logs/output.log` relative to CWD at the moment of the operation.
2. The operating system checks traversal access across the directories leading to `logs`.
3. If the file does not exist yet, the OS checks permission to create an entry in the target directory, along with related policies.
4. If the file already exists, the OS checks permission to open/write to the file per the requested access flags.
5. If checks fail, the program receives an error; the shell may display a message and corresponding exit code.

Therefore, "cannot write `output.log`" can stem from a **wrong path**, **missing parent directory**, **missing write permission**, **missing directory traversal permission**, a **read-only environment**, or **another security rule**. Do not immediately jump to elevating privileges.

This model also explains how `PATH` interacts: `PATH` helps locate **the program to execute**, while CWD helps locate **data files the program opens**. A command that runs because `PATH` is right can still fail when reading relative resources because CWD is wrong.

## 6. Comparing Bash and PowerShell Diagnostic Commands

| Question to Answer | Bash on Unix/Linux | PowerShell on Windows |
| --- | --- | --- |
| Where am I? | `pwd`, `pwd -P` | `Get-Location`, `Get-Location -PSProvider FileSystem` |
| Change directory? | `cd /path` | `Set-Location -LiteralPath 'path'` |
| Current identity? | `id`, `whoami` | `whoami /all` |
| Real and effective UID? | `id -ru`, `id -u` | Does not use Unix UIDs; inspect token/SID and UAC |
| File/directory permissions? | `ls -l`, `ls -ld`; ACL if supported | `Get-Acl` |
| Path next to script? | `BASH_SOURCE` in Bash | `$PSScriptRoot` when running `.ps1` files |
| Account of another process? | `ps -o user,pid,comm -p PID` | `Get-CimInstance Win32_Process` and owner query method, depending on permissions |

The commands in this table are **observation tools**, not absolute proof for every access check. Checks like `test -r`, `test -w`, or `Test-Path` can assist initially, yet pre-use checks can become stale if resource state changes right afterward. Automated programs must still handle errors from the open/read/write operations themselves.

### `Permission denied` Diagnostic Workflow

When encountering an error, proceed in order:

1. **Verify the path:** print CWD, print the resolved path, and confirm the file/directory exists at that exact location. In shells with providers, verify you are operating in `FileSystem`.
2. **Verify the process:** which user/account is the program running under, in an interactive shell or CI/service; were there identity, group, or UAC changes?
3. **Check parent directories and the resource:** directory traversal permissions, create/write/delete permissions; ACLs and group rights, plus share permissions over a network.
4. **Check additional policies:** file locks, read-only drives, mount/container policies, OS security mechanisms, or service-specific restrictions.
5. **Fix at the source:** adjust the path, execution account, or grant the **least privilege necessary** for the task; then re-run the real operation and check the exit code.

If you need to write logs but lack permission in the installation directory, the right fix is usually selecting a log directory with explicit write permissions, rather than running the entire script as an administrator.

## 7. Practice Predicting Outcomes

### Exercise A: Parent and Child Shell CWD

Run in Bash on Unix/Linux:

```bash
start_dir=$PWD
bash -c 'echo "Child initially: $PWD"; cd /; echo "Child after cd: $PWD"'
echo "Parent after child exits: $PWD"
```

**Prediction:** the child process initially inherits the parent's CWD; after `cd /` it prints `/`. The parent shell still prints `start_dir`. Being able to explain this shows you grasp CWD and process boundaries.

### Exercise B: Directory Permissions Differ from File Permissions

Suppose:

```text
drwxr-x--- alice dev shared/
-rw-r----- alice dev shared/data.txt
```

A process running under an account **other than `alice` that belongs to group `dev`** (and has traversal access to parent directories) can normally **read** the file but not **write** to it. A process neither `alice` nor in `dev` cannot traverse `shared/` according to the mode bits above. Why won't granting read permission to `other` on `data.txt` necessarily let those processes read the file? Because they still lack `x` traversal permission on the containing directory.

### Exercise C: Verifying Permissions in PowerShell

Run on Windows in a directory you are permitted to inspect:

```powershell
Get-Location -PSProvider FileSystem
whoami /user
whoami /groups
Get-Acl -LiteralPath . | Format-List Owner, Access
```

**Observation:** does the identity printed by `whoami` match the name shown in the terminal? Is the Administrators group enabled or restricted by the token? `Get-Acl` lines describe declared permissions on the directory; to confirm a specific operation succeeds, check further conditions and test that operation safely.

### Exercise D: Distinguishing Path Errors from Permission Errors

Suppose `cat ./settings.json` fails in a CI pipeline while succeeding on your personal machine. Verify CWD and the resolved path first; only then inspect the CI process identity and read/traversal permissions. If changing CWD with the same permissions makes the command succeed, the initial root cause was the relative path rather than access permissions.

## 8. Principles for Verifiable Scripts

- **Make path inputs explicit:** use absolute paths, clearly configured paths, or paths built from the script's directory where appropriate. Quote paths containing spaces and distinguish `Path` from `LiteralPath` in PowerShell.
- **Identify the runtime identity:** accounts running under terminal, cron, CI, containers, and services can differ. Do not infer current identity solely from environment variables or UI labels.
- **Distinguish declared permissions from effective permissions:** mode bits, ACLs, groups, tokens, and system policies all affect the outcome; verify operations safely.
- **Use least privilege:** grant only read, write, or execute rights needed for the task; avoid running every step as root/Administrator and avoid opening permissions across entire directory trees.
- **Preserve root-cause context:** log CWD, target path, operation type, and exit code; never write tokens or sensitive data into logs.

A reliable script starts by knowing **where it is**, **under what identity it is running**, and **what the operating system actually permits**. Bash and PowerShell differ in syntax, yet both follow the same principle: location identifies the target resource, while identity and permission policy determine whether that resource can be accessed.
