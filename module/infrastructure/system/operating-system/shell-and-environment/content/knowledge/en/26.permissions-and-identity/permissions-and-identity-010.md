# Designing Scripts That Operate with Least Privilege

## 1. Least Privilege Is a Design Property, Not a `sudo` Flag

An application deployment script needs to validate configurations, download/generate data, verify contents, and finally perhaps write into an administrator-owned directory. A common shortcut is **running the entire script as root or Administrator** for convenience. When doing so, a parsing bug, wrong path, malicious symlink, or executable resolved wrongly via `PATH` can all execute **with the highest privileges**, even though only the final step needed them.

The principle of **least privilege** requires each process, step, and resource to receive **only enough rights for the legitimate task, at the moment needed, within the smallest scope**. In shell scripting, this is not merely removing `sudo` from the start of lines: you must also determine **who runs**, **what is acted upon**, **which rights are genuinely required**, **how long those rights are held**, and **which paths allow low-trust data/commands to reach high-privilege steps**.

Target example:

```text
Inspect status / validate arguments / prepare artifacts:      standard user
Verify checksums, policies, provenance, paths:                standard user
Protected operation on administrative target:                 narrow-privilege helper
Re-run verification tests and read results:                   standard user
```

This lesson belongs to the **Permissions and Identity** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The topic connects closely to mastering shells, environment variables, `PATH`, quoting, pipelines, exit codes, scripts, and process control; examples highlight differences across **Bash/POSIX shell, PowerShell, and CMD on Windows**.

**Objectives after this lesson:**

1. Identify process identity and distinguish **account permissions** from **effective process/token permissions**.
2. Design scripts separating standard steps from privileged steps, **without elevating the entire session/script unnecessarily**.
3. Understand `UID/EUID/GID`, permission bits, ACLs, `umask`, `sudo`; contrast with Windows `SID`, access tokens, UAC, ACLs, and integrity levels.
4. Limit the impact of `PATH`, current working directory, environment variables, temporary files, symbolic links, redirection, and external commands.
5. Define behavior when **lacking permissions**: never self-modify ACLs or relaunch as admin; emit clear error codes and messages.
6. Build permission test plans across standard accounts, service accounts, insufficient permissions, and sufficient permissions, **without performing real administrative changes** in the lesson.

## 2. Threat Model: A Functionally Correct Script Can Still Be Over-Privileged

In an automation workflow, common risk sources include:

- **Input**: CLI arguments, filenames, configuration files, environment variables, stdin, downloaded content.
- **Command resolution**: utility names resolved via `PATH`, aliases/functions, extension lookup, working directory.
- **Filesystem**: same-named files, symbolic links, junctions, parent directory permissions, shared temporary files.
- **Identity**: shell running under an unexpected user, service account, scheduled task, container root, UAC-filtered token.
- **Outputs**: script overwriting files, secrets in logs, changing ACLs, or deleting beyond the intended target.
- **Privilege boundary**: content prepared under standard privileges feeding into a command running with high privileges.

```mermaid
flowchart LR
    U["Untrusted input<br/>CLI/config/env/path"] --> V["Validate/parse<br/>standard privileges"]
    V --> P["Prepare artifact<br/>standard privileges"]
    P --> G{"Authorization boundary<br/>valid target + operation?"}
    G -->|"No"| X["Controlled failure<br/>no state change"]
    G -->|"Yes"| H["Narrow-privilege helper<br/>one specific operation"]
    H --> C["Verify post-conditions<br/>standard privileges"]
    H --> L["Audit & exit status"]
```

**Safety scope:** Examples in this lesson use **read-only** commands, hypothetical paths, or operations inside a demo directory owned by the learner. Any example involving root, Administrator, system configuration, or ACLs is presented as a **design pattern requiring review/authorization**, not something to run on production hosts.

### 2.1. "Not Using Root" Is Not Enough

A script running as a standard user can still cause severe damage if that user has write access to source repositories, documentation, credentials, or shared folders. Conversely, a process named `root` inside a container **does not by default** hold full host privileges. Least privilege must rest on **effective permissions against real resources**, not surface role names.

### 2.2. Three Questions for Every Step

Before adding any command to a script, ask:

1. **Operation:** reading a file, creating a file, binding a port, changing a service config, changing ownership, modifying ACLs, or deleting?
2. **Resource:** which exact set of files/directories/processes may be touched; can it be narrower than a broad folder/volume?
3. **Identity:** which process performs it; which permission/privilege suffices; can a narrow service/helper or admin-pre-provisioned configuration replace running as root?

If the answer is "needs root to avoid errors", the functional requirements may not be decomposed cleanly yet.

## 3. Running Identity on Unix: Real UID, Effective UID, and Groups

A Unix process normally carries a **real UID (RUID)**, **effective UID (EUID)**, saved UID, real/effective GIDs, and supplementary groups. The kernel uses these identifiers and related security mechanisms to decide permissions for many operations. In common shells, never judge solely by the display name at the prompt.

### 3.1. Observing Identity Without Elevating Privileges

```sh
id
id -u
id -g
id -G
whoami
```

Meaning:

- `id -u`: effective UID per `id` on common Unix systems.
- `id -g`: effective GID.
- `id -G`: list of group IDs.
- full `id`: displays UID/GID/groups, sometimes including extra identity fields.
- `whoami`: typically prints the name associated with EUID; **does not confirm** the process can write to a specific file.

Never trust `USER`, `LOGNAME`, or `HOME` environment variables as proof of permissions: they can be reassigned. UID/GID may also be subject to **user namespaces**, container mapping, ACLs, capabilities, or MAC policies like SELinux/AppArmor.

### 3.2. Bash `$EUID` Is Not a Universal POSIX `sh` Variable

In Bash, `$EUID` is a shell variable readable for effective UID. However, if a script declares `#!/bin/sh`, do not use `$EUID` assuming every POSIX shell provides it. A more portable check pattern:

```sh
effective_uid=$(id -u) || {
    printf 'Cannot determine current UID\n' >&2
    exit 70
}
printf 'Effective UID: %s\n' "$effective_uid"
```

This script is **read-only** for identity. Code `70` is an example error convention, not a mandatory standard exit code for `id`.

### 3.3. EUID Equal to 0 Does Not Certify Every Privilege

In traditional Unix, UID 0 holds broad rights, yet containers/rootless namespaces, Linux capabilities, seccomp, and MAC policies can restrict operations. Conversely, a process with non-zero EUID can still perform certain authorized operations via groups, ACLs, or capabilities.

Therefore:

- **Checking EUID** is useful to detect when a script was accidentally run entirely as root.
- **Checking specific permissions** helps prepare clearer error messages.
- The **actual operation** and kernel exit status/error tell you whether permissions sufficed at execution time.

Do not treat `if [ "$(id -u)" -eq 0 ]` as a complete authorization check.

## 4. Windows: SID, Access Token, UAC, and Integrity Level

On Windows, user identity is represented by a **Security Identifier (SID)**, not just the string `DOMAIN\name`. When a process is created, it receives an **access token** carrying user SID, group SIDs, privileges, integrity level, and other restriction states. Windows evaluates access using the token alongside the object's **security descriptor**, policies, and related mechanisms.

### 4.1. Viewing User, Groups, and Privileges of Current CMD/PowerShell

```powershell
whoami
whoami /user
whoami /groups
whoami /priv
```

These are **read-only** commands. They can print sensitive organizational identifiers, so limit pasting full outputs into public tickets/logs. `whoami /groups` displays SIDs and group states; `whoami /priv` displays privileges and enabled/disabled states depending on the token.

### 4.2. Account in Administrators Does Not Mean the Process Is Elevated

With User Account Control (UAC), members of the Administrators group normally run processes with a **filtered token**, while another process receives an **elevated token** once approved by the system. Therefore:

| Concept | What does it tell you? | What cannot be concluded |
|---|---|---|
| User belongs to Administrators | User identity holds group membership | Current CMD/PowerShell is elevated |
| Process token is elevated | Process holds high-privilege access token in matching UAC context | Holds full control over all files/network/services |
| High integrity level | Affects Mandatory Integrity Control | Replaces all DACL/privilege checks |
| Run as another user | Process has another account's identity/token | Definitely elevated or holds needed resource rights |
| Service running under `LocalSystem` | Strong local machine service identity | Automatically has expected network/SMB permissions |

### 4.3. Checking Whether Token Holds Administrator Role via .NET

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$role = [Security.Principal.WindowsBuiltInRole]::Administrator

"User: $($identity.Name)"
"Current token has Administrator role: $($principal.IsInRole($role))"
```

This example is for **PowerShell on Windows** and does not apply intact to PowerShell running on Linux/macOS. The result checks the current token's Administrator role per .NET/Windows rules; it **does not** prove every API/file permits writes.

Do not use `([Security.Principal.WindowsIdentity]::GetCurrent()).Name` as proof of admin privileges: the account name does not reveal current token rights.

### 4.4. UAC Elevation Is an Explicit Boundary, Not a Function Call

```powershell
# Illustrates one way to request opening an elevated process on Windows.
# DO NOT run in practice exercises without administrative requirement/authorization.
# Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile'
```

`Start-Process -Verb RunAs` can launch **another process** through the elevation flow, subject to UAC interaction/policy. It does not make the parent shell elevated and does not automatically synchronize variables, working directory, or stdout/stderr between the two processes.

Good design **does not trigger UAC for the whole script** when only one command needs high privileges: isolate a helper, let the operator/runner pick the necessary context, and restrict the arguments the helper accepts.

## 5. Resource Permissions Differ from Process Privileges

Access permission is not merely an account property. It is a relation among **process identity/token**, **target object**, and **operation**. Having permission to read a directory does not mean having permission to create files inside; having read permission on a file does not mean write permission; having write permission on a file does not mean permission to change ownership.

### 5.1. Analyze by Operation Instead of "Works or Fails"

| Operation | What to analyze |
|---|---|
| Read file contents | File read permission, path component traversal, related security policies |
| List directory | Directory list permission, traverse depending on OS and ACL |
| Create new file | Entry creation permission in parent directory and naming policies |
| Write existing file | File write permission (and opening with proper mode) |
| Rename/move | Permissions on source/target directories, delete rights, share locks, and volume |
| Delete entry | Directory and/or object rights, sticky bit, ACL/ownership, policy |
| Bind low network port | OS/capability/socket rules and platform config |
| Restart service | Dedicated service control permissions/authorization |
| Change owner/ACL | Appropriate privileges, ownership, ACL, and policy |
| Read secret/key | Secret store policy, ACL, token, and auditability |

**Do not extrapolate from a narrow permission to a broader one.** On Unix, a user can delete a file without write permission on the **file's contents** if parent directory rights and policies allow it; the sticky bit can alter that. On Windows, delete rights and DACLs follow their own rules.

### 5.2. Principle of Least Authority: Grant Capabilities per Operation

Instead of saying "the script needs admin", check whether you can:

- Grant **write permission on one specific data directory** to a service account without granting admin.
- Use a service API offering `restart` or `reload` per policy rather than editing system files directly.
- Use an **unprivileged port** and an admin-operated reverse proxy, instead of running an app perpetually as root just to bind one port.
- Provide a **narrowly scoped service token/secret**, allowed to perform only the required action.
- Build a **privileged helper** with an operation allowlist and input validation instead of permitting arbitrary shell execution.

Privileges can be narrowed by **resource set**, **operation type**, **validity duration**, **API endpoint**, or **service identity**. The more explicit the design, the easier it is to test and audit.

### 5.3. Never Use `chmod 777` or "Everyone: Full Control" as a Fix

When hitting `Permission denied`, making an entire directory writable by everyone may fix the symptom immediately while opening modify, delete, or file-replacement rights to unauthorized parties. The right way is identifying the **running identity** and **required operation**, then granting a **specific** ACL/group permission if authorized.

Scenario example: a script needs to generate reports in `/srv/app/reports`. A better solution is a **pre-provisioned reports directory owned by a dedicated service group** with appropriate group write or ACL, rather than running the script as root or `chmod -R 777 /srv`.

## 6. Unix File and Directory Permissions: Mode Bits, Owner, Group, and ACLs

In Unix, files normally have `r`, `w`, `x` for owner/group/other. For **directories**, `x` normally denotes **search/traverse**, `r` governs listing entries, and `w` governs creating/deleting entries when other conditions are also met.

### 6.1. Read-Only Metadata Inspection to See Why an Operation Was Denied

```sh
id
pwd
ls -ld -- .
ls -ld -- ./data 2>/dev/null
ls -l -- ./data 2>/dev/null
umask
```

This snippet assumes `ls` supports `--` (GNU and many modern Unixes), and `./data` might not exist. When strict portability is required, check tool flags on the target OS. `2>/dev/null` here is only to reduce noise in the example; in real diagnostic scripts, **do not swallow critical errors**—preserve identifiable stderr.

### 6.2. File `rwx` Differs from Directory `rwx`

| Permission | Regular file | Directory |
|---|---|---|
| `r` | Read contents | List entry names per filesystem rules |
| `w` | Modify file contents | Add/delete/rename entries when other conditions permit |
| `x` | Permitted to execute (also depends on format, mount, interpreter) | Traverse/search inside directory, access known entry names when permitted |

**Common trap:** running a script requires more than the `x` bit on the file: interpreter, read permission when read by the interpreter, parent directory traversal, `noexec` mounts, and MAC policies can all interfere. On some OSes, `sh script.sh` works if the script is readable even without the execute bit; that is **invoking an interpreter to read the script**, not proof the file permits direct execution.

### 6.3. `umask` Limits Permissions on New Creations

A process's `umask` affects default permissions of **newly created** files/directories (when creation APIs specify a mode), without changing ACLs/permissions of existing files:

```sh
(
    umask 077
    printf 'private demo\n' > "./private-demo.txt"
)
```

This snippet **creates or overwrites** `private-demo.txt`; test only inside a clean demo directory. `umask 077` restricts group/other permissions when new files are created under standard modes. However, existing files retain existing permissions; **`>` redirection can truncate an existing file** before you verify exact ownership/path.

Safer practice is creating **new, exclusive** files via `mktemp` inside a private directory and using appropriate APIs instead of relying on `umask` to guard against overwrites.

### 6.4. Groups and ACLs: Grant to the Exact Subject

On Linux, `getfacl` (if installed) can **read** extended ACLs:

```sh
getfacl -- ./data
```

Do not infer ACLs from `-rw-r-----` in `ls -l` when extended ACLs, SELinux/AppArmor, mount options, or other policies also apply. Some tools show a `+` sign after the mode when ACLs exist, though rendering varies. When ACL edits are needed, that belongs to **authorized provisioning**, not self-healing permission logic inside a business script.

### 6.5. Sticky Bit and Shared Directories

In shared directories like `/tmp`, the sticky bit (commonly displayed as `t` in directory permissions) restricts deleting/renaming others' entries per OS rules. Yet the sticky bit **does not make files inside `/tmp` secret or safe**: predictable filenames still face races, symlinks, and observable metadata.

Never construct predictable temp names like `/tmp/report_123.txt` and write to them with high privileges. Use exclusive file/directory creation and verify parent directory permissions.

## 7. Windows ACLs: Read-Only Inspection and Accurate Identity Analysis

Windows uses a **Discretionary Access Control List (DACL)** in the security descriptor of files, folders, and many other objects. Access checks evaluate Access Control Entries (ACEs) against the token's SID/groups/privileges, ordering, and security context. A folder can hold inherited ACEs and explicit ACEs, deny/allow entries, owner, and Mandatory Integrity Control.

### 7.1. Reading ACLs from PowerShell

```powershell
$path = 'C:\Data'

if (Test-Path -LiteralPath $path) {
    $acl = Get-Acl -LiteralPath $path
    "Owner: $($acl.Owner)"
    $acl.Access | Select-Object IdentityReference, FileSystemRights,
        AccessControlType, IsInherited
}
```

This code is **read-only**, running only when `C:\Data` exists and the caller is permitted to view the security descriptor. Permissions shown in a DACL **cannot be interpreted from a single Allow row**: consider effective token, deny ACEs, inheritance, parent folder permissions, SMB share permissions, and other policies.

### 7.2. `icacls` for Observing Permissions

```bat
icacls "C:\Data"
```

`icacls` has many flags to **modify ACLs**, yet the example above is read-only. Never embed `/grant Everyone:(F)` or `/reset`/`/inheritance` commands inside a business script just to avoid access-denied errors; they can alter permissions outside authorized scope.

### 7.3. Windows File ACLs and Share Permissions

When accessing a UNC path like `\\server\share\reports`, effective permissions can depend simultaneously on:

1. Token/credentials **used against the remote server**.
2. **Share permissions** and SMB/session policies.
3. Server-side **filesystem ACLs** on the real file/folder.
4. Authentication, network connectivity, service policies, and how the client specifies the path.

A scheduled task running elevated locally **does not automatically gain** network write rights matching an interactive PowerShell session. "Run as Administrator" and "having credentials/permissions accepted by the file server" are two separate requirements.

### 7.4. DACL and UAC Do Not Replace Each Other

A file can deny **both** standard users and administrators if DACL/policy forbids access. Conversely, there are folders where non-elevated users can write because permissions were properly granted. If an operation only needs writes under an application directory, scoping **resource permissions** through controlled provisioning can be safer than running automation with an elevated token.

## 8. Privilege-Elevation Boundaries on Unix: `sudo`, `su`, and Narrow Helpers

`sudo` (and similar tools depending on OS/policy like `doas`) permits executing a **command** under an authorized identity. However, `sudo` is not a command meaning "give admin to an arbitrary string": authorization depends on sudoers/policy, target identity, command/path/arguments, and authentication.

### 8.1. Do Not Do This

```sh
# ANTI-PATTERN — do not run with unverified scripts:
# sudo sh ./automation.sh
# sudo bash -c "$user_supplied_command"
```

Running the entire script as root makes **every** action inside—config parsing, environment reading, file downloads, running tools found via `PATH`, temp writes, cleanup—execute with high privileges. `sudo bash -c "$..."` also feeds **a string** through a privileged interpreter, opening shell injection risks on untrusted data.

### 8.2. Separating Preparation Steps from Authorized Steps

A better structure:

```text
automation.sh (standard user):
    - validate inputs and arguments
    - build artifact in user's workspace
    - verify format/signature/hash per policy
    - invoke privileged helper for a defined operation
    - verify state using read-only commands

privileged helper (pre-provisioned by administrator):
    - accepts narrow inputs, never arbitrary command strings
    - re-verifies path/owner/format against its own authority
    - writes to one fixed valid target with specified mode/permissions
    - returns exit code and safe audit info
```

**Important:** data already "validated" by a standard user can still be swapped between validation and when the helper reads it. A high-privilege helper must **re-validate integrity and source/destination permissions at the trust boundary**, never blindly trusting manifests, paths, or hashes passed from a lower-privilege process.

### 8.3. Avoid Unnecessary `sudo -E` and `sudo sh -c`

```sh
# How to inspect the current identity's policy without running admin tools:
sudo -l
```

`sudo -l` may prompt for a password per policy and exposes privilege descriptions that should not be posted to public logs. It only reflects part of policy **at check time**, not replacing authorization of the real operation.

Dangerous patterns to avoid:

- `sudo -E` broadly preserves environment variables into privileged processes unnecessarily; libraries, `PATH`, dynamic linker settings, and tool-specific configs can influence the program (depending on sudo's filtering).
- `sudo bash -c '...'` launches an entire privileged interpreter, widening the boundary far beyond a single-purpose executable.
- Allowing general shells or editors with root privileges in sudoers while trusting their arguments not to produce other side effects.
- Using `sudo -S` with hardcoded/piped passwords to "automate"; leaks secrets and masks operational errors.

### 8.4. `sudo -n` in Non-Interactive CI

```sh
# Call pattern only; requires pre-provisioned policy.
# sudo -n -- /usr/local/libexec/approved-helper --validate "$artifact"
```

`-n` (non-interactive) instructs `sudo` to **fail instead of prompting for a password** when policy requires authentication. Very useful for headless CI or services, though it **grants no permissions itself**. If it fails, the script must report clearly and stop, never trying alternative escalation paths.

When a helper is allowed to run, invoke it by an **absolute, trusted path**. Never read the helper path from an uncontrolled environment variable and never let callers pick arbitrary root-privileged commands/flags.

### 8.5. Sudoers Rules Should Be Provisioned Separately

Administrators can grant permissions to **one narrow executable** instead of all root commands, constraining arguments as policy capabilities allow. Still:

- **Never write/edit `/etc/sudoers` inside business scripts.**
- Use syntax-checking config tools like `visudo` in approved administrative workflows, never raw echo/redirection.
- Allowlisted commands must **not offer shell escapes** or arbitrary command execution.
- The helper itself must defend against path traversal, symlink following, TOCTOU, file replacement, and unsafe environments.
- Sudoers argument matching cannot replace validation inside the helper.

An existing managed **service API, package manager, or deployment agent** can be safer than writing a custom privileged shell helper.

### 8.6. Do Not Treat `sudo echo ... > protected-file` as an Atomic Privileged Write

```sh
# Conceptual error example; DO NOT run:
# sudo echo "new value" > /etc/example.conf
```

In an ordinary shell, `>` is set up by the **current shell** before running the command; `sudo` affects only `echo`. Redirecting to a protected file can be denied by the unprivileged shell. Fixing it by running an **entire root shell** significantly widens privileges and is not the default answer.

Better design: a helper authorized to perform **validated writes**, with fixed or policy-controlled destination path/mode/owner; it reads artifacts through safe APIs, checks them, and creates/writes the proper target. In approved admin workflows, tools like `install` help set owner/mode, though they **do not automatically make reading files from low-trust workspaces safe**.

## 9. Windows: Narrow Elevation, Scheduled Tasks, and Service Identities

### 9.1. Do Not "Relaunch Yourself as Admin" Unconditionally

PowerShell scripts often check privileges and call `Start-Process -Verb RunAs` to relaunch the **entire script** if not elevated. That may be an intentional UX for interactive admin tools, yet is not a safe default for automation:

- Half the script before relaunching may have created files/altered state, and the second half could repeat work.
- The new command line requires separate quoting/argument passing, easily dropping spaced arguments or secrets.
- UAC cannot work in headless CI/services; prompts go unanswered.
- Working directory/environment differs in the newly created process.
- A script loaded from a user-writable path can be tampered with before the elevated process re-reads it.

If an admin operation is needed, isolate it into a **separate step/agent with a clear contract** and explicit authorization. Never automatically switch to another high-privilege account upon hitting Access Denied.

### 9.2. Scheduled Task "Run with highest privileges" Is Not a Universal Fix

Windows Task Scheduler offers **Run with highest privileges** for tasks meeting identity/policy rules. It does not make a script **safer**; it runs the task with a higher-privilege token when permitted. Restrict:

1. Which identity is allowed to run the task.
2. Which users/principals can **edit the task's actions, arguments, and working directory**.
3. Whether scripts/executables called by the task sit in folders **unmodifiable by low-privilege users**.
4. Whether the task's input sources are re-validated under high privileges.
5. Whether schedule, logs, secret access, and output folders are properly scoped.

An elevated task whose script lives in a folder writable by others is a dangerous boundary: lower-privilege users can replace code that later runs under an elevated token.

### 9.3. Service Accounts Instead of Interactive Administrators

On Windows and Linux, services should run under **dedicated identities** with rights only to the right folders, sockets, and APIs. Windows offers models such as virtual service accounts or domain gMSAs (where supported). Unix offers service users and service-manager sandboxing options.

Never use a personal admin account to run a periodic service just to reach `C:\ProgramData\App\Reports` or `/var/lib/app/reports`. Provision **write permission on the exact target** for the service identity, keeping the rest of the system unwritable to it.

### 9.4. High Local Privileges Do Not Solve Remote Access

A Windows service running under `LocalSystem` has different identity/network behavior from an interactive PowerShell session under a domain user. On Linux, an EUID 0 process likewise does not gain credentials to a cloud bucket or SMB server. Permission design must separate:

- **Local OS permissions**.
- **Network identity and authentication**.
- **API authorization**: roles/scopes on the target service.

If a script fails to write to a share or cloud object, **never default to elevating local privileges**. Check the network identity and remote ACL/role.

## 10. `PATH`, Command Lookup, and the Environment of Privileged Processes

A script invoking `sudo` at the right moment can still suffer **command hijacking** if the high-privilege helper resolves executables via an uncontrolled `PATH` or working directory.

### 10.1. Command Names Are Not Enough to Identify Executables

```sh
# Inspect how command names resolve on Unix.
command -v ls
command -v id
printf 'PATH=%s\n' "$PATH"
```

In Bash:

```bash
type -a ls
type -a id
```

`type -a` is a Bash-specific check; POSIX `command -v` is more portable. Output depends on the shell and files on the system. For sensitive tasks, using **verified absolute paths to executables** reduces the risk of picking a same-named command from a user-writable folder.

In PowerShell:

```powershell
Get-Command -Name 'Get-ChildItem' -All
Get-Command -Name 'where.exe' -CommandType Application -All
$env:PATH -split [IO.Path]::PathSeparator
```

`Get-Command` can return Alias, Function, Cmdlet, ExternalScript, and Application. For external tools, inspect `CommandType` and `Source`/`Path` before calling them under high privileges. The executable's path must also sit on a filesystem **protected from edits by lower-privilege accounts**.

### 10.2. Fixed `PATH` Does Not Mean Libraries/Configs Are Safe

Some runtimes use environment variables or config files for:

- Shared library/module search paths.
- Proxies/endpoints and credential helpers.
- Git hooks, plugins, shell profiles, or loadable modules.
- Temp directory names, working directories, locales, and encodings.

`sudo` often filters/resets environments per policy, yet never assume every dangerous variable was stripped. Never forward the caller's raw environment into a privileged process; define an allowlist of **genuinely needed variables** and verified values.

### 10.3. Shell Startup Files Are Code, Not Just Data

`.bashrc`, `.profile`, PowerShell profiles, and shell startup files can contain commands, aliases/functions, or `PATH` edits. If privileged automation starts an interactive/login shell that loads a user-writable profile, untrusted code can run before the main task.

In controlled environments, launch shells without profiles or invoke executables/functions through explicit APIs. Remember flags like `-NoProfile` only address **one startup config source**; they do not replace checking paths/modules/plugins/other configs.

### 10.4. Never Invoke Helpers via `eval`-Built Strings

```powershell
$exe = 'C:\Program Files\Approved Tool\helper.exe'
$args = @('--check', 'C:\Data\report.txt')

# Execute only when exe is verified and check is authorized:
# & $exe @args
```

Separating `$exe` and `$args` avoids issues from building a single string and calling `Invoke-Expression`. Yet it is **still insufficient** if an attacker controls `$exe` or an argument turns into a dangerous privileged flag. Always allowlist commands and parameters and verify paths.

## 11. Current Directory, Symlinks, TOCTOU, and Path Validation

A script can hold the right permissions and a fixed `PATH`, yet still write to the wrong file because **paths are not immutable objects**. Relative paths resolve against working directory; symlinks/junctions can point elsewhere; another actor can swap an entry between checking and writing.

### 11.1. Never Rely on Implicit Current Working Directory

```sh
# Read-only observation; does not change permissions.
pwd -P
```

`pwd -P` in supporting shells shows the physical path after resolving symbolic link components per shell rules. Still, a path can change after checking, and `pwd -P` is neither a permission check nor TOCTOU defense.

In PowerShell:

```powershell
Get-Location
$PSScriptRoot
```

`$PSScriptRoot` is populated by PowerShell in script/module contexts when applicable; at interactive prompts it may be empty. To reference resources bundled with a script, `Join-Path` with a known root is clearer than assuming the process always starts from the script's directory.

### 11.2. Relative Inputs and Absolute Outputs Cause Permission Confusion

Suppose a script runs as root, from a user-chosen working directory, and opens:

```sh
# Do not run this example on real systems:
# root-run-tool --config ./config.yml --output ./result.txt
```

The user can control `./config.yml` or turn `./result.txt` into a symlink. If a high-privilege process trusts those paths, impact can expand. Defenses include:

- Never treat caller-selected working directories as **trusted code/config sources** for a helper.
- Separate user-provided inputs from **allowlisted destination paths**.
- Reject or deliberately handle symbolic links/reparse points at boundaries.
- Open files using APIs supporting **no-follow/dirfd/handle-based operations** when defending against races.
- Inspect the **actual opened object/handle** before acting, not solely a one-time `realpath` or `Resolve-Path`.

### 11.3. TOCTOU: `Test-Path` and `-w` Are Not Atomic Authorization

```powershell
$path = 'C:\Data\report.txt'

# Checks existence only at the instant of the call:
$exists = Test-Path -LiteralPath $path
```

On Unix:

```sh
file='./report.txt'
if [ -w "$file" ]; then
    printf 'Writable at check time\n'
fi
```

Between checking and opening/writing, the entry or ACL can change. This is **time-of-check-to-time-of-use** (TOCTOU). For critical tasks, use real open/create APIs and **handle errors raised**. For no-overwrite guarantees, use `O_EXCL`, `FileMode.CreateNew`, or equivalent primitives, not `if not exists` followed by ordinary writes.

### 11.4. Symlinks/Junctions Can Change Cleanup Scope

Never feed user-input paths into high-privilege recursive deletes hoping quoting keeps things safe. Quoting protects **shell syntax**, not **what object the path points to** or whether it stays inside allowed scope.

Before cleanup, design an **exclusively created workspace** with proper ownership/ACLs, preserve the created path, and prevent untrusted processes from altering contents/paths. Avoid `rm -rf` or `Remove-Item -Recurse` on paths from unverified metadata; this lesson requires no deletion operations on real data.

## 12. Temporary Files, `umask`, and Outputs with Appropriate Permissions

Scripts often write intermediate data. If run as root/Admin, temporary files or output directories can become **root-owned**, preventing ordinary users from editing or deleting them; worse, a temp file in a shared directory can be swapped before the helper uses it.

### 12.1. Bash Pattern: Creating a Private Workspace with `mktemp -d`

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# mktemp is common on Linux/macOS, not a mandatory POSIX utility.
workdir=$(mktemp -d) || {
    printf 'ERROR: cannot create private workspace\n' >&2
    exit 73
}

cleanup() {
    # workdir comes solely from mktemp and was verified.
    if [[ -n $workdir && -d $workdir ]]; then
        rm -rf -- "$workdir"
    fi
}
trap cleanup EXIT

printf 'sample data\n' > "$workdir/result.txt"
printf 'Prepared an artifact in a private temporary directory\n'
```

**Notes:**

- The code is designed to run **as a standard user**, not via `sudo bash ...`. It creates and deletes a demo directory in the process's temp area.
- `mktemp -d` creates a directory with an unguessable name and exclusive check per tool support. `umask 077` restricts permissions on newly created files under standard modes.
- Cleanup via `rm -rf` is acceptable here only because `$workdir` came from `mktemp`, **not** from CLI arguments or config files. In untrusted shared temp spaces, also assess symlink/hardlink and directory permissions.
- A script can be killed with `SIGKILL` or lose power so `trap EXIT` never runs; operations need retention/cleanup policies for leftover temp files.
- `set -Eeuo pipefail` is **Bash** syntax, not verbatim POSIX `/bin/sh`. `pipefail` and `ERR` traps are not guaranteed in POSIX `sh`.

### 12.2. Do Not Pass a User-Writable Temp Path to Root and Trust It Blindly

Suppose a script prepares `/tmp/report.tmp` for root to copy into config. Between creation and copy, another user could swap an entry if directory/file permissions allow, or the calling user itself could alter the artifact. This is a **trust boundary**, not merely a permission issue.

A high-privilege helper should:

- Accept a **narrow input format**, re-validating contents, size, owner, and policy.
- Use handle-based/open flags to prevent link/race issues; avoid disconnected `lstat` then `open` when guarantees matter.
- Write to a **helper-controlled fixed target** with explicit mode/ACL and policy-appropriate no-overwrite/atomic replace.
- Never read secrets from a caller's temp input unless explicitly designed and authenticated.

**No one-line shell trick** replaces proper privileged helper design when data/paths are controlled by low-trust users.

### 12.3. New File Permissions vs. Existing File Permissions

`umask` affects only **creation-time permissions** based on the mode the application requests. If an output file already exists with overly broad permissions, `> file` does not tighten them. On Windows, a new file's ACL can be **inherited** from the parent directory; there is no direct translation from `umask 077` to a Windows DACL.

Output design should specify:

1. Does the file/dir require **exclusivity**?
2. Who may read or write the data?
3. Is overwriting allowed or append-only?
4. Does the output contain secrets/PII?
5. Who cleans up, and how is partial output handled after failure?

### 12.4. Atomic Rename Does Not Solve Authorization by Itself

Workflows often write to a new file and then **rename** to the destination so readers never see partial writes. Yet atomic rename (where supported by filesystem/API under valid conditions) **does not prevent overwriting wrong targets**, validating inputs, or altering ACLs. In particular, cross-filesystem renames may lack atomic semantics, and destination directories writable by others allow collisions/races.

For critical targets, define an explicit contract for **no-overwrite**, validating created files, metadata, rollback, and per-operation authorization.

## 13. Secrets, Environment, and Logs: Low Privileges Can Still Leak Data

Least privilege is not only about OS permissions; **secret scope** is also a privilege. A token allowed to delete every object in a cloud bucket can cause huge damage even if the process runs as a standard user.

### 13.1. Avoid Secrets on Command Lines and in Logs

Process argument strings can be observed by monitoring tools or users with appropriate rights. Avoid patterns like:

```sh
# NOT recommended: secret appears in process args/history/logs.
# tool --password "secret-value"
```

Depending on target APIs, use a **credential manager/secret store**, ephemeral identities, short-lived tokens, or protected file descriptors/stdin. Even these channels carry their own risks; pick based on your threat model rather than assuming stdin is always confidential.

### 13.2. Environment Variables Are Not a Secret Store

```powershell
# Example inspecting variable presence rather than value:
$present = [bool]$env:APP_TOKEN
"Token configured: $present"
```

Environments can be inherited by children and appear in crash dumps, debug tools, or logs if a script prints the full environment. `sudo -E`, `Start-Process` with extra environment, or unisolated CI runners can amplify secret exposure.

Deliver secrets properly:

- Inject secrets only into the **exact step that uses them**, not the whole workflow.
- Use **narrowly scoped** secrets: read-only if only downloading, write-to-one-bucket if only uploading.
- Enforce expiry/rotation per policy.
- Never log inputs/command lines containing secrets; mask across errors and telemetry.
- Never pass secrets onward to grandchildren that do not need them.

### 13.3. Do Not Elevate Privileges to Read Another User's Secrets

If a script lacks permission to read a private key, never "fix" it with root by copying the key into a world-readable folder. Determine which identity **is permitted to own and use the key**, grant narrow access where the key lives, or use a secret-management service. A business script should never automatically alter secret ownership/ACLs over a path error.

### 13.4. Error Messages Are Also Security Outputs

In logs, prefer emitting:

```text
Step=publish-config
Status=denied
Identity=service-account-alias
TargetClass=managed-config
ExitCode=E_PERMISSION
```

instead of printing credentials, sensitive internal paths, config contents, or environment dumps. Even so, when investigating real permission issues, **sufficiently specific identifiers** and correlation IDs may need to be recorded in access-controlled log systems.

## 14. Bash Pattern: Read-Only Script Refusing to Run Entirely as Root

Scenario: a script wants to **count regular files** inside an operator-specified directory for reporting. No administrative rights are needed, so the script is designed to **fail clearly** if run with EUID 0.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
    printf 'Usage: %s DIRECTORY\n' "${0##*/}" >&2
}

if (( $# != 1 )); then
    usage
    exit 64
fi

if [[ $(id -u) == 0 ]]; then
    printf 'ERROR: do not run this read-only report as root\n' >&2
    exit 77
fi

directory=$1

if [[ ! -d $directory ]]; then
    printf 'ERROR: input is not a directory\n' >&2
    exit 66
fi

# Preflight only for early error reporting; real operations can still hit EACCES.
if [[ ! -r $directory || ! -x $directory ]]; then
    printf 'ERROR: cannot list/traverse requested directory\n' >&2
    exit 77
fi

# Single-level report; no recursion or writing/deleting files.
shopt -s nullglob dotglob
count=0
for item in "$directory"/*; do
    if [[ -f $item ]]; then
        ((count += 1))
    fi
done

printf 'File count (top level): %d\n' "$count"
```

### 14.1. Defensive Points in the Script

1. `set -Eeuo pipefail` enables strict-ish mode in Bash: exiting on certain errors, unset variables, and handling pipelines with `pipefail`. This is **not** a complete exception system; `if`, `!`, `&&`, subshells, command substitutions, and other contexts have intricate `errexit` rules.
2. `id -u` reads EUID; if `0`, the script **refuses** to run as root because it is **unnecessary**. Do not call `sudo -u` to guess caller identity, as launch methods and mappings vary.
3. `directory=$1` captures one argument. When used, `"$directory"/*` quotes the path variable while intentionally leaving `*` as a glob.
4. `shopt -s nullglob dotglob` is Bash-specific; it returns an empty list on non-matching globs and includes hidden entries. Do not copy verbatim into POSIX `sh`.
5. `[[ -f $item ]]` normally follows symlinks to files in tests, so the count does not strictly reflect non-symlink regular file inodes. If requirements exclude symlinks, add `[[ ! -L $item ]]` and consider races between test and read.
6. `((count += 1))` is used instead of `((count++))` because an arithmetic expression evaluating to `0` can return nonzero exit status and interact unexpectedly with `set -e`.
7. The script needs no `sudo`, `chmod`, `chown`, `setfacl`, or writes to admin folders.

### 14.2. Limitations of the Read-Only Pattern

`[[ -r $directory && -x $directory ]]` **is not atomic authorization**, and the directory could change between preflight and globbing. Globbing a directory with millions of entries can consume substantial memory/time. Moreover, `-f` evaluates paths after symlink resolution and can observe different states at different moments.

In production, bound inputs, timeouts, output size, symlink handling policy, and directory provenance. Still, the core lesson holds: a read-only task **does not need to run as root**.

### 14.3. Testing Suggestions

Inside a demo folder **owned by the current user**, create two empty files and call the script with a path containing spaces. Avoid embedding paths into code with `eval`, and avoid changing real directory permissions to induce errors. To test the missing-permission branch, use a pre-provisioned test account or sandbox instead of running `chmod 000` on active data.

If the script returns `77` when run as root, **never turn it into success** by swallowing the exit code. Runners must treat that as an **execution contract** violation.

## 15. PowerShell Pattern: Read-Only Inventory with Explicit Token Check

The following pattern uses PowerShell on **Windows**, accepts a directory, counts only files, and refuses to run when the token holds the Administrator role under UAC because the task needs no elevated rights. It modifies no ACLs, Registry, services, or user permissions.

```powershell
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$Directory
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    $adminRole = [Security.Principal.WindowsBuiltInRole]::Administrator

    if ($principal.IsInRole($adminRole)) {
        throw 'This inventory task should not run elevated.'
    }

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        throw 'Input directory does not exist or is not accessible.'
    }

    $files = @(
        Get-ChildItem -LiteralPath $Directory -File -Force `
            -ErrorAction Stop
    )

    [pscustomobject]@{
        Success     = $true
        FileCount   = $files.Count
        Identity    = $identity.Name
        Elevated    = $false
    }
}
catch {
    [Console]::Error.WriteLine(
        'ERROR: inventory failed; verify the token, path and access policy.'
    )
    exit 1
}
```

**Note when running:** `param(...)` must sit at the top of a **`.ps1` file or script block** (after valid comments/attributes); do not paste mid-session expecting file parameters. This is a read/validate/count/error-handling example; **no need to create practice files** to study the syntax.

### 15.1. Why Use `try/catch` While Still Checking the Real Operation?

`Test-Path` is only a preflight. `Get-ChildItem` can still fail **immediately afterward** if ACLs change, a share disconnects, or the directory is renamed. `-ErrorAction Stop` promotes many nonterminating cmdlet errors into terminating errors handled by `catch`, exiting with code 1.

Detailed errors can leak sensitive paths, so the illustration prints a short message. Production systems need access-restricted internal logs recording correlation IDs and full error records for troubleshooting without exposing data to unauthorized callers.

### 15.2. `-File` Is a Dynamic Parameter of the FileSystem Provider

`Get-ChildItem -File` is supported on the FileSystem provider in standard Windows PowerShell 5.1/PowerShell 7, yet not every provider (Registry, certificates, custom) supports `-File`. This function targets **filesystem directory paths**; handling other providers requires an explicit separate contract.

### 15.3. Counting Files Does Not Prove Read Access to Every File

A user can list filenames without being allowed to read individual file contents. Conversely, in some permission models, specific files are readable while directory listing is restricted. Hence the script claims only **counting listed entries**, not **permission to read inside every file**.

### 15.4. Windows PowerShell Differs from PowerShell on Unix

`WindowsIdentity` and `WindowsPrincipal` are Windows identity/token APIs and do not apply the same way on Linux/macOS. When building cross-platform tools, detect the OS runtime and check UID/permissions on Unix vs. tokens/ACLs on Windows. Never assume from `$PSVersionTable` that every host is Windows.

## 16. CMD/Batch: Identifying Identity and Preserving Errors Without Privileges

In batch scripts on Windows, `whoami` and `whoami /groups` help inspect current identity/token. CMD offers no simple native API equivalent to reading `WindowsPrincipal`; tricks like probing admin commands to detect elevation can be non-portable, cause side effects, or be restricted by policy.

### 16.1. Read-Only Batch Returning Clear Codes When Directory Is Inaccessible

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    1>&2 echo ERROR: A directory argument is required
    endlocal & exit /b 64
)

set "TARGET=%~1"

if not exist "%TARGET%\." (
    1>&2 echo ERROR: Directory is unavailable
    endlocal & exit /b 66
)

rem Read-only example: attempt listing, preserve code of just-run command.
dir /a "%TARGET%" >nul 2>&1
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: Cannot list directory
    endlocal & exit /b 77
)

echo Directory listing succeeded
endlocal & exit /b 0
```

This snippet is an illustration that **creates/deletes no files**, yet CMD `dir` remains subject to path parser rules, Unicode/code pages, and permissions. `if exist` is not an authorization check; `dir` is the attempted operation. A `dir` error code can also arise from non-permission causes (path changing, I/O errors), so do not treat it as sole proof of Access Denied. `>nul 2>&1` suppresses file output to stdout, though production code must retain **appropriate error details** in restricted logs rather than silencing everything.

### 16.2. Do Not Use `net session` as a Generic Privilege Check

Older batch scripts sometimes probe `net session` to infer admin because it usually requires high rights. However, the underlying service may be stopped, policy may differ, and status of **one specific command** does not prove full token/permissions. If a specific permission is required, test **that exact operation** or use a purpose-built helper/API.

### 16.3. When Branching on Error Codes

CMD `if errorlevel N` tests **greater than or equal to N** (typically for positive codes), not equal to N. Reading `%ERRORLEVEL%` inside `( ... )` suffers **early percent expansion**, so save the code on a separate line outside blocks or use controlled delayed expansion. Never overwrite the real status of a permission operation with a subsequent `echo`'s status.

### 16.4. Limitations of `%~1` and User-Supplied Paths

`%~1` strips surrounding quotes from the first argument per batch rules without **validating path safety**. A value containing nested quotes, CMD control characters, or expansion patterns can break parsing when passed to other commands. If a script handles untrusted paths for critical tasks, prefer PowerShell/.NET APIs taking `-LiteralPath` or file handles, rather than building another `cmd /c` string from user-supplied text.

## 17. CI/CD, Containers, and Services: Runner Identity Is the Real Identity

A pipeline succeeding on a developer's machine does not prove it is safe under a CI agent, scheduled task, or service. Those environments often differ in accounts, groups, tokens, `PATH`, working directory, mounts, and secret scopes.

### 17.1. Choose Job Identity Before Writing Commands

| Environment | Common identity/permission source | Common mistake |
|---|---|---|
| GitHub/GitLab/CI runner | Runner OS user + service tokens | Assuming every runner holds root/admin privileges |
| Windows Scheduled Task | Task principal/token and "highest privileges" option | Running highest privileges just to write one output folder |
| Windows service | Service account / `LocalService` / `NetworkService` / virtual account / gMSA per config | Equating local rights with remote SMB rights |
| Linux systemd service | `User=`, `Group=`, sandbox options, and capabilities when configured | Running as root by default instead of provisioning directories |
| Container | User inside image + namespaces/capabilities/mounts | Thinking container UID 0 = full host root |
| Kubernetes workload | `SecurityContext`, service account, mounted tokens, pod policy | Granting `cluster-admin` or `hostPath` write unnecessarily |
| WSL workflow | Linux UID/GID, Windows host identity, and mount translation | Assuming `chmod`/ACL always map 1:1 between WSL and NTFS |

Avoid configuring permissions directly inside a recurring business script when orchestrators/deployments can **pre-provision identities and permissions**.

### 17.2. Root Inside a Container Is a Distinct Context

A container can run UID 0 inside namespaces while constrained by Linux capabilities, seccomp, AppArmor/SELinux, and mount settings. Conversely, if given privileged mode, host PID namespace, writable host mounts, or control sockets, impact can expand dramatically.

Lowering container privileges requires combining:

- Running images as a **non-root user** when the workload permits.
- Dropping Linux capabilities (and adding back only strictly needed capabilities).
- Making code/config filesystems/mounts **read-only** where suitable; separate writable volumes.
- Never mounting host control sockets for apps that do not need them.
- Scoping secrets per pod/job, never granting `cluster-admin` to every task.
- Setting process limits, network policies, and admission policies per organization standards.

UID 0/non-root is only one piece; never judge container security from a single flag.

### 17.3. Services Should Receive Pre-Provisioned Writable Directories

For example, a report only needs writes under `/var/lib/report-service/output`. Sound design: deployment provisions the directory owned by group `report-service` with proper rights, then runs the script under that user. Avoid having the script run `chown -R` on every execution or demand root because directory permissions are wrong.

Similarly on Windows, for a folder under `C:\ProgramData\ReportService\Output`: provision the ACL properly for the service identity instead of running the whole job elevated.

### 17.4. Non-Interactive CI Must Fail Clearly

If a workflow needs a privileged operation yet the runner lacks authorization, **never fall into a prompt**:

```sh
# Call pattern when policy is already in place; no need to run in this lesson:
# sudo -n -- /usr/local/libexec/approved-helper --check
```

The job should exit nonzero, log the exact missing permission, and let administrators fix provisioning through approval workflows. Never feed passwords over stdin, `chmod -R 777` workspaces, or cycle through hardcoded admin accounts.

## 18. Error Flows, Pipelines, and Exit Codes at Privilege Boundaries

A permission-denied step must be **recognized as a failure** by the orchestrator. Printing `Permission denied` to stderr helps yet does not replace exit codes; a pipeline can mask the producer's status, or a later logging command can overwrite status.

### 18.1. Bash: Preserving Status in Pipelines

```bash
#!/usr/bin/env bash
set -o pipefail

# Illustrative without root; producer intentionally fails.
{ printf 'data\n'; false; } | cat
rc=$?

if (( rc != 0 )); then
    printf 'ERROR: pipeline failed with status %d\n' "$rc" >&2
    exit "$rc"
fi
```

In Bash, `set -o pipefail` makes the pipeline status reflect a nonzero stage per Bash rules, rather than only the last stage's status. To inspect **each stage's code**, Bash provides the `PIPESTATUS` array, which must be saved/read **immediately after the pipeline**: an intervening command overwrites it.

This pattern is **not** general POSIX `sh`, since POSIX does not mandate `pipefail` or `PIPESTATUS`. For critical privileged steps, usually **keep the command out of pipelines** or use a process manager capturing each child's real exit code.

### 18.2. PowerShell: Nonterminating Errors Differ from Native Exit Codes

```powershell
try {
    # Read-only cmdlet, though path may not exist.
    Get-Item -LiteralPath 'C:\NonexistentLessonFile.txt' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Warning 'Read operation failed; do not auto-elevate.'
}
```

For **cmdlets**, `-ErrorAction Stop` promotes many nonterminating errors into terminating errors catchable by `catch`. For native executables, exit codes usually must be read from `$LASTEXITCODE` right after the call. `$?` is a Boolean of the last command, **not** the numeric exit code.

```powershell
# Windows: launch child CMD returning code 13, no admin action.
& $env:ComSpec /d /c 'exit /b 13'
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    "Native step failed with code $rc"
}
```

Do not assume `try/catch` automatically catches all native nonzero codes in Windows PowerShell 5.1. Newer PowerShell versions have separate native error-handling preferences, so scripts must **state versions/policies** and check `$LASTEXITCODE` for consistent behavior.

### 18.3. CMD: Never Mask a Privileged Command's Exit Code with `echo`

```bat
@echo off
setlocal DisableDelayedExpansion

cmd /d /c exit /b 13
set "rc=%ERRORLEVEL%"

if not "%rc%"=="0" (
    1>&2 echo ERROR: Required operation failed
    endlocal & exit /b 13
)

echo Completed
endlocal & exit /b 0
```

Here the child CMD **intentionally** returns code `13` to test the error branch. The error code is saved on the very next line and the script exits nonzero. Never run `some-important-tool | findstr ...` and treat `findstr`'s status as proof the left-hand tool succeeded.

### 18.4. Missing Permissions Are No Reason to Retry with Higher Privileges

`EACCES`/`EPERM` on Unix or `Access denied` on Windows can stem from ACLs, file locks/share modes, sandbox policies, wrong paths, wrong accounts, or swapped objects. Retrying as root/Admin does not solve the real cause in all cases and can produce **a different behavioral path with side effects**.

Scripts should:

1. Classify the error and failing **resource/operation**.
2. Stop at a safe point, preserving exit code/semantic error for the caller.
3. Log **provisioning-oriented** remediation: "grant write to service account on directory X", not "run the whole job as Administrator".
4. Never auto-retry if the operation may have **partially executed** and is non-idempotent.

## 19. Preventing Privilege Escalation Through Data and Configuration Commands

A script may run as a standard user yet **be invoked later by a service/elevated task**. When that script's code or config files sit in user-writable folders, a low-privilege user can alter contents to execute under high privileges. This is why **trusted code** and **input data** must be separated.

### 19.1. Trust Boundary Control Table

| Component | Typically edited by | Rule for privileged helpers |
|---|---|---|
| Executable/script code | Approved maintainer/administrator | Never load from paths writable by standard users |
| Config able to change commands/hooks/modules | Config-authorized roles | Treat as **code-equivalent** if capable of altering execution |
| Input data files | Caller or external party | Parse strictly per restricted schema; never `eval` |
| Administrative write target | Provisioning policy | Fixed or allowlisted via safe path/handle checks |
| `PATH`, environment, locale | Launcher/caller | Filter and validate at the boundary |
| Temp directory | Process/caller | Private, exclusive, never predictable paths |
| stdout/stderr/exit code | Executing process | Keep free of sensitive data; inspect in caller |

### 19.2. Never Load Modules/Plugins from Folders Writable by Low-Privilege Users

PowerShell `Import-Module`, Bash `source`, POSIX `. script.sh`, or `cmd /c` on a batch file can all execute logic. If a privileged helper loads modules from the current directory or user-provided paths, that is **executing untrusted code**, not merely "reading configuration".

Select modules/commands by pre-provisioned absolute paths, verify signatures/hashes or appropriate trust controls, and exclude plugin search paths containing entries writable by unauthorized users.

### 19.3. Option Injection Does Not Vanish Merely from Proper Quoting

For example, a filename starting with `-` can be treated as an option by a native tool. On some POSIX CLIs, `--` marks end of options, yet not every executable supports it.

```sh
filename='-dangerous-looking-name.txt'
# Only if tool supports -- and this was verified:
# tool -- "$filename"
```

Proper quoting **keeps it one argument**, yet the target program must still distinguish **data arguments** from **option arguments**. In privileged helpers, never let users inject powerful flags disguised as filenames or config fields.

### 19.4. Signature and Hash Checks Also Have Boundaries

Hashes/checksums verify **byte contents** at computation time. If a privileged helper later reopens a path controlled by a low-privilege user, the file could have been swapped. For strong guarantees, the helper should read/validate from a **consistent handle** or an artifact store protecting against changes between validation and use, rather than trusting hashes declared by an unprivileged caller.

## 20. Least-Privilege Testing Matrix

You cannot test a permission design merely by "running as admin and seeing it succeed". You need **negative tests**: missing rights, wrong identity, unwritable folders, swapped input paths, and non-interactive CI.

| Scenario | Test condition | Expected result |
|---|---|---|
| Standard user runs read-only task | Has directory list access | Succeeds, no elevation requested |
| Root user runs Section 14 read-only task | EUID = 0 | Deliberately refuses, exit 77 |
| Missing file | Wrong input path | Clear message, nonzero; never creates placeholder file |
| Inaccessible directory | Denied by ACL/mode | Controlled failure; never runs `chmod`/`icacls` |
| Runner lacks sudo permission | `sudo -n` denied by policy | Fails fast, no password prompt in CI |
| Administrators member with filtered token | Windows UAC standard token | Does not assume currently elevated |
| Elevated process lacks remote access | Share ACL/auth differs from local | Reports remote permission accurately; no local privilege bump |
| Command path hijacked | `PATH` has another folder first | Uses allowlisted/verified absolute command path |
| Untrusted shell profile/module | Profile sits in user-writable location | Privileged workflow never depends on that code |
| Config/helper path altered mid-flight | Race or symlink | Never writes wrong target; boundary authorization uses safe operations/handles |
| Output file already exists | No-overwrite policy | Refuses, preserves original data |
| Temp workspace collision | Same temp name exists beforehand | Exclusive creation or fail; never overwrites |
| Secret inherited by child | Child does not need token | Token not injected into child; logs clean |
| Native tool returns nonzero | Simulated failure | Job exits nonzero, never masked by filters/logs |
| CMD block expands status early | Reading `%ERRORLEVEL%` inside parens | Test catches and fixes flow |
| Unicode/paths with spaces | `C:\Work Files\...` | Passed as one exact path, no `eval` |
| File swapped between check/use | Parallel rename sandbox test | No out-of-scope action/no overwrite |
| Service restart after config update | Specific helper privilege | Only authorized service targeted, no full admin for job |

### 20.1. Testing with Two Independent Identities

To test **privilege separation**, establish at least two roles in an admin-provided test environment:

- **Caller (standard user):** permitted to prepare artifacts in its own workspace; forbidden from editing system/service configs.
- **Helper identity:** permitted to perform only one approved operation on one defined destination.

**Required tests:** caller sends valid input, malformed input, out-of-scope path, symlink, oversized file, duplicate request, and calls from an unauthorized account. Expect the helper to reject every policy-violating input **even if the caller pre-checked it**.

No need to create real users/admins in this lesson. You can describe and run tests in an admin-provisioned sandbox, or use a mock helper to verify flow/exit codes.

### 20.2. CI Testing Should Have Two Tiers

**Unit tests** for code and input validation: run as a standard user, verifying command/argument arrays, permitted paths, messages, error codes, and absence of secret logging. **Integration tests** for real OS permissions: run on a provisioned runner/VM with proper ACL/UID/GID/tokens; verify granted operations succeed and out-of-scope operations fail.

In ordinary CI, never run tests changing owners, editing sudoers, modifying real machine ACLs, or widening runner privileges just for a "quick test".

### 20.3. Error Codes Should Be Meaningful, Independent of Verbatim Stderr

Each script should publish its own convention, for example:

| Example code | Script-defined meaning | Caller action |
|---:|---|---|
| 0 | Valid task completed | Proceed |
| 64 | Wrong/missing arguments | Fix input |
| 66 | Input resource missing or unusable | Check input/path |
| 73 | Cannot create artifact/workspace | Check disk space, quota, permissions |
| 77 | Insufficient permissions / violated script execution policy | Check provisioning, do not auto-sudo |
| 70 | Other internal error in example | Investigate |

This is an **illustrative convention similar to `sysexits` names**; not every shell/tool across OSes follows this exact table. Windows process exit codes and specific native/tool codes can have different semantics. Always document the **current script's** contract and distinguish it from underlying native error codes.

### 20.4. Logging Mechanisms Can Leak Privileges

Debug logs should not contain full `sudo -l` output, ACL lists of all sensitive folders, secret contents, full environments, or artifacts from high-privilege accounts without policy approval. To remain auditable, record reviewed identity alias, operation, resource class, decision, exit code, timestamp, and correlation ID in a **properly access-controlled log store**.

### 20.5. Never Use "Any User Can Write" Tests as Success Criteria

If a test passes under a high-privilege account, and also passes for standard accounts only because broad write permissions were granted to everyone, least privilege has **failed**. Tests must prove:

1. Valid operations **succeed** under the designated identity.
2. Out-of-scope operations **are expected to be denied**.
3. Evidence shows no process in the workflow **holds broader permissions** than required.

## 21. Comparison Table: Bash/POSIX, PowerShell, and CMD

| Need | Unix/Bash/POSIX | Windows PowerShell | CMD |
|---|---|---|---|
| Current identity | `id`, `id -u`, `id -G` | `whoami /user`, `WindowsIdentity.GetCurrent()` | `whoami /user` |
| Groups/token rights | `id -G`, mode/ACL/capabilities | `whoami /groups`, `/priv`, token API | `whoami /groups` |
| View file permissions | `ls -l`, `getfacl` if available | `Get-Acl`, `icacls` | `icacls` |
| Check over-privileged run | `id -u` (not enough for all rights) | `WindowsPrincipal` token role; per-object access check | Needs extra API/logic; avoid one-off tricks |
| Restrict new file rights | `umask`, mode/ACL, create-exclusive | Inherited DACL/ACL, `FileMode.CreateNew` | Usually parent folder ACL |
| Run one privileged step | `sudo`/`doas`/polkit/provisioned helper | Deliberate separate helper/service/UAC | Call authorized helper/flow; never elevate whole batch |
| Run CI without prompt | `sudo -n` when policy permits | Pre-provisioned task/service principal | Run under exact runner identity |
| Preserve exit code | `$?`, `PIPESTATUS` (Bash), `pipefail` | Native `$LASTEXITCODE`, cmdlet `-ErrorAction Stop` | `%ERRORLEVEL%`, `if errorlevel` |
| Untrusted paths | Quote and handle symlink/TOCTOU via API | `-LiteralPath`, handles/ACLs; no `Invoke-Expression` | Complex CMD quote/escape; restrict inputs |
| Permission scope | UID/GID, mode, ACL, capabilities, MAC | SID/token/DACL/integrity, share permissions | Relies on Windows token/DACL |

Differences go beyond permission-checking commands. **Token/identity structures**, **file permissions**, **process creation**, **shell quoting**, and **elevation mechanisms** differ across OSes; when porting scripts, translate the **authorization goal** rather than translating syntax line by line.

## 22. Worked Scenario Exercises

### Exercise A — Does a Report-Reading Script Need Root?

**Scenario:** A script reads a list of files the working user already has permission to list, then prints the count to stdout. An operator suggests `sudo ./report.sh` to avoid errors.

**Answer:** Unnecessary. Run as a standard user, state exact read/list requirements, and fail when paths are inaccessible. Running as root widens the impact of parsing/`PATH` bugs with zero benefit to the legitimate task. You can actively **refuse EUID 0** as in Section 14.

### Exercise B — Distinguishing RUID and EUID

**Question:** Why is `echo "$USER"` not a valid way to verify Unix effective UID?

**Answer:** `USER` is an environment variable and can be reassigned. `id -u` reads effective UID via the `id` utility in Unix, yet **having EUID 0 still does not prove all permissions** when namespaces/capabilities/MAC policies restrict access.

### Exercise C — User in Administrators Yet PowerShell Cannot Write

**Scenario:** A Windows user is a member of Administrators, yet a running PowerShell session cannot write to a protected file.

**Answer:** UAC may have given PowerShell an unelevated **filtered token**. In addition, DACLs, share permissions, or other policies can still deny even an elevated process. Use `whoami /groups` and token APIs to inspect context; **never elevate the entire script** when only one operation requires dedicated authorization.

### Exercise D — Writing a Report Under a Service Directory

**Scenario:** An hourly job only needs to create files inside `/var/lib/app/reports`. Currently the job runs as root.

**Answer:** Provision the directory with the right owner/group/ACL for a dedicated **service user**; run the job under that identity. Ensure the job lacks write access to code, configs, or out-of-scope data. Never run `chmod -R 777 /var/lib` or `chown` the entire tree on every run.

### Exercise E — Why Does `sudo echo ... > /etc/file` Usually Fail?

**Answer:** The `>` operator is handled by the **calling shell**, not the elevated `echo` program. An unprivileged shell still cannot open the protected file for writing. Never fix it by feeding an untrusted command string to a root shell interpreter; use a privileged helper tasked with **writing one exact target** with validation and authorization.

### Exercise F — Is `sudo -E` Always Right for Keeping Configs?

**Answer:** No. Broadly preserving the environment can pass user `PATH`, library/module search paths, proxies, and configs into the privileged process, causing unexpected behavior. Pass **only genuinely needed variables** through controlled policies; keep high-privilege tool environments deterministic.

### Exercise G — What Does `sudo -n` Do When Permissions Are Missing?

**Answer:** `-n` is **non-interactive** mode: `sudo` will not prompt for a password and fails when authentication is required without a valid cached/passwordless mechanism. It **grants no permissions** and **does not allow running** commands unauthorized by sudoers/policy. CI must return nonzero and stop, without embedding passwords.

### Exercise H — Why Does `Test-Path` Before `Rename-Item` Not Prevent Races?

**Answer:** Entries/ACLs can change **between** checking and renaming, causing a TOCTOU bug. For no-overwrite guarantees and sensitive tasks, use filesystem primitives/APIs with proper guarantees and check the status of the **actual** operation, rather than authorizing writes based on `Test-Path` milliseconds earlier.

### Exercise I — Directory Has `r` Without `x`

**Question:** On Unix, can you always open every file inside merely because the directory lets you list entry names?

**Answer:** No. For directories, `x` governs **search/traverse**; reading directory listings and traversing components are distinct. Consider permissions on every path component and the target file, ACLs, and other policies. Directory `r` does not equal permission to read every file's contents.

### Exercise J — Does `umask 077` Fix Existing File Permissions?

**Answer:** No. `umask` restricts modes at **creation time** per matching APIs, without modifying ACLs/modes of existing files. If `> file` opens an existing file, it may truncate the file while keeping old permissions. For confidential artifacts, create exclusively in a private workspace and control the destination.

### Exercise K — Temporary File in a Shared Directory

**Scenario:** An administrative script creates `/tmp/config.tmp` and copies it into a system config file. What is the problem?

**Answer:** Predictable temp names and shared directories enable races/symlinks/path replacement. A privileged helper must never trust a temp path controlled by a lower-privilege user. Use a private workspace and exclusive creation; the helper validates input via handle/policy and writes only to an allowed destination, never treating user-writable paths as authoritative.

### Exercise L — Why Do Root-Owned Files Appear After Running a Script?

**Scenario:** A user runs `sudo ./build.sh` to build artifacts in their workspace and afterward cannot edit build outputs.

**Answer:** Running the entire script as root makes newly created files owned by root, breaking normal-user workflows. The right fix is running the **build step as the standard user**, separating only the privileged step after artifacts are verified—never blindly running `chown -R` across an uncontrolled workspace.

### Exercise M — Does an Allow File ACL Guarantee Writing?

**Answer:** No. Effective access can depend on other ACEs (especially Deny), inheritance, token SIDs, share permissions, integrity, service policies, and parent path permissions. `Get-Acl` assists investigation yet never replaces the **outcome of the actual operation** under the exact identity.

### Exercise N — Elevated Windows Service Cannot Write to SMB Share

**Answer:** Remote identity/credentials and SMB server permissions differ from local admin tokens. Identify the principal used for network access, share permissions, and server-side ACLs; never try to solve this by further elevating local privileges or running services under overly broad user accounts.

### Exercise O — `PATH` and Fake Executables

**Scenario:** A privileged helper invokes `backup-tool` without an absolute path. Users can write to a folder appearing earlier in the helper's `PATH`.

**Answer:** **Command hijacking** risk: the helper might run an unexpected executable. Resolve from trusted locations, use protected paths/configs, and exclude caller search paths. Even an absolute path helps only if the file and all parent directory components **cannot be replaced by unauthorized users**.

### Exercise P — Are Secrets in Environment Variables Safe Enough?

**Answer:** No. Environments can be inherited by children, appear in debug/crash dumps or logs, and be read by processes with matching rights. Supply narrowly scoped tokens only to processes that need them; avoid printing variables and prefer platform secret stores/identity mechanisms where available.

### Exercise Q — Is Container UID 0 Root on the Host?

**Answer:** Cannot be assumed. User namespaces, capabilities, seccomp, mounts, and policies govern effective permissions; container root does not necessarily equal host root. However, privileged containers or writable host mounts can grant massive privileges. Evaluate the **actual resource set and operations**, not merely `id -u`.

### Exercise R — Can a Pipeline Hide the Exit Code of a Privileged Step?

```bash
{ printf 'report\n'; false; } | cat
```

**Answer:** Yes. Without `pipefail` in Bash, normal pipeline status reflects the last stage, which can be `0` even if the producer failed. For critical steps, enable `pipefail` in Bash, save status immediately, and/or split steps to collect the real process's exit code. POSIX `sh` and CMD do not share identical semantics.

### Exercise S — An Elevated Task Executes a Script from a User-Writable Folder

**Scenario:** A Windows scheduled task is configured "Run with highest privileges"; `C:\Users\Public\job.ps1` can be edited by low-privilege users.

**Answer:** Very dangerous boundary. Anyone able to edit the code can alter what runs under the elevated token. Scripts/executables and code-controlling configs must reside in **write-protected locations**, task definitions need restricted edit rights, and user inputs must be treated strictly as data validated at the boundary.

### Exercise T — Decomposing a Deployment Workflow

**Task:** A workflow needs to (1) download artifact, (2) extract, (3) verify hash/signature, (4) place config into a managed directory, and (5) check the service. Identify which steps can run under standard privileges.

**Answer:** Preparation, extraction inside a private workspace, and verification against trusted sources/signatures can run as a **standard user**. Placing the managed config should be a **narrow-privilege helper/operation** that re-validates inputs at the boundary and sets exact owner/mode/path. Checking the service should use a **read-only API** as a standard user if policy allows; if service control/reload requires privileges, isolate that narrow operation too. Every step needs exit codes, safe logs, and a rollback plan, never running the whole pipeline as root just because step 4 has protected targets.

## 23. Design Checklist and Summary

### 23.1. Pre-Review Checklist for an Automation Script

- [ ] **Clear scope:** which resources and operations does the script genuinely need?
- [ ] **Clear identity:** which user/group/token launches it across interactive shells, CI, services, and scheduled tasks?
- [ ] **No root/admin by default:** every step runnable with standard privileges runs with standard privileges.
- [ ] **Privileged parts isolated:** only a defined executable/helper/operation receives high privileges.
- [ ] **Privileged code protected:** executables, modules, profiles, and code-controlling configs are not user-writable.
- [ ] **Controlled command paths:** helpers never resolve executables wrongly via caller `PATH` or current directory.
- [ ] **Minimal environment:** never inherit full environment variables/secrets from low-trust processes.
- [ ] **Boundary inputs re-validated:** data types, sizes, path allowlists, ownership, format, and provenance.
- [ ] **Never `eval` command strings:** never pass user input into `sudo bash -c`, `Invoke-Expression`, or `cmd /c` carelessly.
- [ ] **Path traversal/symlinks/TOCTOU addressed:** never check existence and trust the result forever.
- [ ] **New files get right permissions:** `umask`/mode/ACL, exclusive creation when needed, existing files handled.
- [ ] **Private temp workspace:** unpredictable names, never `/tmp/name-fixed` for privileged steps.
- [ ] **No out-of-scope overwrites:** fixed/allowlisted destinations; no recursive deletes on unverified paths.
- [ ] **Narrowly scoped secrets:** tokens carry only needed rights, never logged or passed via command lines when avoidable.
- [ ] **Output stream contract:** stdout for data, stderr for diagnostics, logs properly permissioned.
- [ ] **Exit statuses unmasked:** preserve native/permission errors right after operations without masking via pipeline status.
- [ ] **No auto-elevation on missing rights:** fail cleanly, request approved provisioning.
- [ ] **Negative testing:** standard accounts are properly denied out-of-scope operations.
- [ ] **Headless testing:** no password/UAC prompts in non-interactive CI/services.
- [ ] **Post-checks and rollback:** failure/partial-completion states explicitly handled.

### 23.2. Four Shortest Principles

**1. Grant privileges strictly per operation and target.** Never turn a need to write one file into an entire root/Administrator session.

**2. Treat data from lower-privilege processes as untrusted at the boundary.** Never let caller paths/configs/arguments select actions outside the helper's scope.

**3. Effective permissions are a property of process + object + operation.** `id -u`, `whoami`, membership, or a single DACL entry cannot replace the real access check.

**4. Failures must be safe and observable.** Missing permissions → error code and diagnostics; never broaden ACLs, self-elevate, discard stderr, or report fake success.

**Conclusion:** A trustworthy script is not one that "works everywhere" thanks to high privileges. It is a script that **holds only the privileges it needs**, knows its operational limits, maintains clear trust boundaries between standard and authorized steps, prevents paths/environment variables from causing command hijacking, and produces verifiable results. That is the foundation for automating Bash, PowerShell, and CMD safely across personal machines, servers, CI, and services.

### Technical References

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — shell, expansion, redirection, and exit status.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — `set`, traps, pipelines, parameter expansion.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html) — UIDs, GIDs, and process identity.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capabilities and privilege limits.
- [Linux man-pages — open(2)](https://man7.org/linux/man-pages/man2/open.2.html) — file descriptors, flags like `O_EXCL`/`O_NOFOLLOW`.
- [Linux man-pages — path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) — path lookup and permissions.
- [Linux man-pages — sudoers(5) (sudo project)](https://www.sudo.ws/docs/man/sudoers.man/) — sudo policy and command authorization limits.
- [Microsoft Learn — Access Tokens](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-tokens) — user, groups, and privileges in tokens.
- [Microsoft Learn — Access Control Lists](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-control-lists) — DACL/ACE.
- [Microsoft Learn — How User Account Control Works](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/user-account-control/how-it-works) — UAC and tokens.
- [Microsoft Learn — Windows Integrity Mechanism](https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control) — integrity levels.
- [Microsoft Learn — Get-Acl](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-acl) — reading ACLs with PowerShell.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process) — process creation/RunAs.
- [Microsoft Learn — Get-ChildItem](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-childitem) — listing filesystems.
- [Microsoft Learn — icacls](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/icacls) — Windows filesystem permissions.
- [Microsoft Learn — Task Security Context](https://learn.microsoft.com/en-us/windows/win32/taskschd/security-contexts-for-running-tasks) — principals and permissions of scheduled tasks.
- [Microsoft Learn — FileMode.CreateNew](https://learn.microsoft.com/en-us/dotnet/api/system.io.filemode) — creating files without overwriting.
- [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html) — running services with identity and sandbox policies.
