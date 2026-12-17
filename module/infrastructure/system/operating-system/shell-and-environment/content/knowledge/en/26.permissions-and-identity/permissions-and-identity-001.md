# User Identity and Process Permissions

When opening a terminal and running a command, users often say "**I** have permission to read this file" or "**I** cannot start the service". However, the operating system does not make decisions based on the person sitting in front of the screen in such a simple way. It evaluates the **security context of the process performing the operation**, the target resource, and the effective policies. Two terminal windows appearing under the same login account can have different permissions; a service running on the same machine can belong to a completely different identity.

The lesson **"User Identity and Process Permissions"** belongs to the **Permissions and Identity** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module — learning how to master the command-line environment, shells, PATH, quoting, environment variables, I/O streams, pipelines, scripts, and processes, while distinguishing Bash from PowerShell for safe and verifiable automation.

**After this lesson, you will be able to:**

- Distinguish between the logged-in human, the account, the security identity used by a process, and the access permissions on each resource.
- Explain the **UID, GID, effective UID, supplementary groups** model on Linux/Unix-like systems, without confusing a username with the actual identifier.
- Understand the concepts of **Windows SID, access token, group membership, privileges, integrity level**, and the effect of User Account Control (UAC).
- Predict how a normal child process inherits identity/permissions from its parent process and when specialized mechanisms can change that.
- Distinguish **file/directory permissions**, permissions to interact with processes/services, and permissions at the application or network level.
- Use `id`, `whoami`, `ps` on Unix-like systems; `whoami /user`, `whoami /groups`, `whoami /priv`, and PowerShell to observe context **without elevating privileges**.
- Recognize the risks when using `sudo`, Run as administrator, Windows services, CI runners, and scripts executed by another account.
- Explain why `PATH`, `HOME`, `USERNAME`, or a file with the same name **does not by itself prove** identity/permissions.
- Practice read-only inspection with verifiable results and apply the **principle of least privilege**.

## 1. A "User" and a "Process" Are Not the Same Object

A **user account** is an identity known to the operating system or an identity management system. A **process** is an entity executing a program. A process carries or is associated with **security information** used when requesting resources.

~~~text
Logged-in user (human)
         |
         v
Account / authentication credentials
         |
         v
Login session / launcher / service manager
         |
         v
Process A (security context A)
         |
         +----> requests to read file X
         |
         +----> launches process B
                    |
                    +----> requests to open socket Y

The OS checks the security context of each process
against the permissions and policies applied to each resource.
~~~

This is a conceptual model; not every operating system constructs security contexts with the exact same structure. One account can launch multiple processes; one process can launch multiple children; and authorized mechanisms can change the identity or part of the permissions in those processes.

### 1.1. Four Questions to Distinguish

| Question | Example | Where to observe |
| --- | --- | --- |
| **Who is logged in?** | Account opening the desktop/SSH session | Login/session manager |
| **Who is the command running under?** | Effective UID or Windows token of the process | Security context of the process |
| **Which groups/rights does the process belong to?** | Unix groups; Windows groups/privileges | Credentials/access token |
| **Is action X allowed on resource Y?** | Reading a file, binding a port, modifying a service | ACL/mode, privileges, policy, and resource state |

**Actual access permissions cannot be concluded from a username alone.** One must also consider the object, the action, and the corresponding control mechanisms.

### 1.2. One Account, Multiple Execution Contexts

The same Windows account can open a normal PowerShell window and a PowerShell window elevated via UAC. These two processes can have different tokens. On Unix-like systems, a user can run a regular shell and a command permitted to run with a different effective UID through `sudo` or set-user-ID mechanisms under applicable conditions.

Therefore, "I am an administrator" or "I belong to the sudo group" is **not proof** that the command at this exact moment already has all required permissions.

## 2. Identity, Authentication, and Authorization Are Three Different Concepts

- **Identity:** the subject identified by the system, such as a local user, domain account, service identity, Unix UID, or Windows SID.
- **Authentication:** the mechanism that proves or establishes a login context, such as a password, key, ticket, or managed credential.
- **Authorization:** the decision of whether a subject is permitted to perform an action on a specific resource.

~~~text
Identity:       Which user/service account?
Authentication: By what mechanism was this session/context created?
Authorization:  Is reading/writing/executing/modifying this resource allowed?
~~~

### 2.1. "Authenticated" Does Not Mean "Authorized"

A process may be running under a validly authenticated identity yet still not be allowed to read private files belonging to another account. Conversely, a public file may be readable by many principals without separate authentication on each open operation.

### 2.2. Operating System Permissions and Application/Business Permissions Differ

A process having permission to read a database connection file **does not automatically** have permission to view all records in the database. The database server enforces its own authentication and authorization mechanisms. Similarly, having permission to open a TCP connection does not automatically allow calling an administrative API.

### 2.3. Same Display Name Does Not Mean Same Identifier

A username is a human-friendly string. System identifiers are what need to be observed when analyzing permissions:

- Unix-like: **UID/GID** are numeric values.
- Windows: **SID** distinguishes accounts and security groups.

An account that is deleted and recreated can have the same name as before without keeping the same identity under the system's identification mechanism.

## 3. Unix-like: UID, GID, and Process Credentials

On Unix/Linux, each process has a set of identification information, typically including:

| Field | Basic role |
| --- | --- |
| **Real UID (RUID)** | Original user identity of the process according to certain system rules |
| **Effective UID (EUID)** | Effective identity used for many permission checks |
| **Saved set-user-ID** | Value retained by the system to support certain permitted identity transitions |
| **Real GID** | Original group ID |
| **Effective GID (EGID)** | Effective group ID |
| **Supplementary groups** | Additional groups in the credential set |
| **Linux FSUID/FSGID** | Specialized credentials that can participate in file permission checks on Linux |

This is a **model of key UIDs/GIDs**, which does not mean every Unix-like OS has the exact same APIs/fields or that every access check uses only EUID/EGID. Linux also has capabilities, namespaces, and Mandatory Access Control mechanisms.

### 3.1. Why Are There Real and Effective UIDs?

In a normal process, RUID and EUID are usually identical. However, an executable with the **set-user-ID** mechanism, when permitted by the OS, can run with an EUID different from RUID. This allows performing a specific task without changing the identity of the entire user session.

~~~text
Caller: UID 1001
      |
      +--> runs executable under an allowed mechanism
                 |
                 +--> RUID may still be 1001
                 +--> EUID may be the UID of the executable's owner
~~~

This is **not a way for learners to grant themselves privileges**. Setuid/setgid mechanisms are restricted by the operating system, filesystem, security policies, mount options, and sandboxing mechanisms; poor design is very dangerous.

### 3.2. Effective Identity Is a Very Common Question

When a command opens a file, many Unix-like permission checks use the effective credentials of the **process calling the syscall**, not simply the account name shown at the prompt. However, some operations use other UIDs or have additional policies. You must know the **type of operation** before drawing conclusions.

### 3.3. UID 0 Is Not an Absolute Pass

UID 0 is typically root on Linux/Unix-like systems, but inside containers/user namespaces, root may be mapped differently; capabilities may be dropped; SELinux/AppArmor and other restrictions can still block operations. Saying "root can always do everything everywhere" is inaccurate.

## 4. Primary Group and Supplementary Groups on Unix-like Systems

A Unix process typically has an **effective GID** along with a set of **supplementary group IDs**. When file permissions allow group access, the OS can evaluate this list according to relevant rules.

~~~text
Process credential:
  effective UID = 1001
  effective GID = 1001
  supplementary groups = [1001, 27, 998]
~~~

The numbers are illustrative only. A user can belong to multiple groups; **membership in account management data** and **the groups actually present in a running process** are not necessarily synchronized immediately.

### 4.1. Adding a User to a Group Does Not Automatically Update Running Processes

If an administrator updates an account's group membership, a previously opened shell may still use the group list established when the session/process started. In many cases, a new login session or an authorized mechanism to recreate group credentials is required.

Do not infer solely from an account management system listing "user belongs to group X" that the current process already has group X.

### 4.2. How Do File Mode and Group Membership Combine?

Basic POSIX permissions typically have three classes: **owner**, **group**, and **other**. For a process, the OS checks according to its effective identity and groups along with other rules; supplementary groups can allow the process to match the file's owning group.

Lacking matching group membership does not mean every operation is blocked: the **other** class, POSIX ACLs, or other allowed privileges may also apply. Conversely, membership does not guarantee access if mode/ACL denies it.

## 5. Unix-like: Observing the Running Shell's Identity

In a Bash shell on Linux/macOS, commonly used read-only commands are:

~~~bash
# Print a summary of UID/GID and groups of the calling process.
id

# Effective user ID (according to the target system's id utility).
id -u

# Username corresponding to the effective UID.
id -un

# Effective group ID.
id -g

# Effective/supplementary group IDs.
id -G

# Names of those groups if the system can resolve them.
id -Gn
~~~

`id` displays the identity attributes of the calling process according to OS mechanisms. On many Unix-like systems, `id -u` returns the **effective UID**, while `id -ru` can be used to observe the **real UID**. Verify options on the target system when writing portable scripts.

### 5.1. `whoami` Is Useful but Does Not Tell the Whole Story

~~~bash
whoami
~~~

`whoami` typically prints the name corresponding to the **effective identity**; it does not automatically display all groups, Linux capabilities, or sandbox restrictions. Do not treat it as a complete access report.

### 5.2. Look at the Username, but Understand the ID

~~~bash
id -u
id -un
~~~

If a script must perform authorization based on Unix identity, numeric UIDs and actual credentials are usually more meaningful than account name strings. Do not use `$USER` or `$LOGNAME` to make security permission decisions; they are environment variables that can be modified.

### 5.3. Avoid Printing Sensitive Information During Diagnostics

Usernames, groups, and identity structures can be internal information. In CI/production, output only the fields needed for troubleshooting; do not dump the entire environment or credentials.

## 6. Unix/Linux: Viewing the Identity of Another Process

Not every process runs under the same account as the calling shell. For example, a web service and a personal terminal may belong to two different UIDs.

On systems where `ps` supports the corresponding columns:

~~~bash
# Observe the PID and user of a specific process if permitted.
ps -o pid=,user=,group=,comm= -p 12345
~~~

Replace `12345` with a PID reliably provided by the system under diagnosis. Reading process metadata can be restricted by the OS, permissions, namespaces, `/proc` configuration, and information protection policies.

### 6.1. Display Names from `ps` Are Not Full Credentials

Many `ps` implementations print the **effective user name** under the `USER` label, while fields like `RUSER` and `EUSER` may be supported separately depending on the implementation. Do not infer from a single "USER" column that the real UID, saved UID, effective groups, and all capabilities are the same.

### 6.2. On Linux, `/proc/PID/status` Has Additional Information

If actually running on Linux with procfs mounted, a diagnostic read can be:

~~~bash
# Observe only the current Bash shell on Linux.
# $$ is the shell's PID per Bash rules; see the note below.
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups):' "/proc/$$/status"
~~~

The `Uid:` output on Linux usually has four columns: **real**, **effective**, **saved set-user-ID**, and **filesystem UID**. `Gid:` has a similar structure, while `Groups:` lists group credentials.

**Limitations:** in Bash, `$$` has special rules in subshells; when you need the PID of the currently executing Bash shell in complex contexts, `BASHPID` may be more useful. Linux procfs may be hidden, unmounted, or show PIDs scoped by namespace. Do not use the `/proc` pathname as a portable API for macOS, Windows, or all Unix systems.

### 6.3. Seeing a Process Does Not Mean Controlling the Process

~~~bash
ps -p 12345
~~~

Even if you can see the PID and owner, the operating system may still refuse to send signals, attach a debugger, read memory, or change scheduling policy. **Permission to observe metadata** and **permission to act on a process** are different permissions.

## 7. Windows: SID and Access Token

On Windows, accounts and security groups are typically represented by **Security Identifiers (SIDs)**. When a process runs, security operations are evaluated in the context of an **access token** attached to the process or thread when impersonation is in use.

An access token may contain or reference information such as:

- The User SID of the running identity.
- Group SIDs, along with attributes such as enabled, deny-only, or related attributes.
- Assigned privileges and their enabled/disabled states.
- Integrity level under Mandatory Integrity Control.
- Logon session and related authentication/context information.
- Restriction/AppContainer or additional attributes depending on the token and Windows version.

~~~text
Windows process
      |
      +--> Primary access token
                 |
                 +--> User SID
                 +--> Groups + attributes
                 +--> Privileges + attributes
                 +--> Integrity level
                 +--> Other restrictions / token properties

A thread can impersonate -> access checks use the effective
security context according to the action being performed.
~~~

Do not view an access token as "a boolean admin role". Windows authorization has multiple layers, and a SID being present in a token does not mean that SID is **enabled to grant access**.

### 7.1. A SID Is Not the Same as a Username

A local account and a domain account can have the same display name, yet have different SIDs. Renaming an account does not necessarily change its SID. When analyzing ACLs or ownership, the **SID** is generally a more important identifier than the display name.

### 7.2. Primary Token and Impersonation Token

A process usually has a **primary token**, but a thread can be permitted to **impersonate** another principal to access resources under that context. Therefore, "the process owner is A" is not enough to assert that every operation of every thread is always evaluated under A.

Impersonation appears in scenarios such as network servers, Windows services, and applications serving multiple users. Beginners should follow the principle: **check the actual security context used at the point of access**, rather than inferring from a single displayed piece of information.

## 8. Windows: Observing the Token with `whoami`

In CMD or PowerShell **on Windows**, `whoami.exe` has useful diagnostic options:

~~~bat
whoami
whoami /user
whoami /groups
whoami /priv
~~~

| Command | Information typically returned |
| --- | --- |
| `whoami` | Domain/account name in the command context |
| `whoami /user` | User SID |
| `whoami /groups` | Group SIDs and their corresponding attributes |
| `whoami /priv` | Privilege names and states |
| `whoami /all` | Many token fields, potentially including sensitive information |

### 8.1. Do Not Conflate Group Membership with Elevated State

`whoami /groups` may list the Administrators SID with the **deny-only** attribute or not used equivalently to an elevated token. In that case, saying "the process has Administrators in its group list" is **not enough** to state the process is running elevated.

Conversely, a token having a privilege in the Disabled state does not mean the process can freely use that privilege at the time of inspection. The ability to enable/disable a privilege also depends on the token and Windows mechanisms.

### 8.2. Observing PowerShell `WindowsIdentity`

On Windows, in PowerShell:

~~~powershell
# Read-only inspection of the current thread context's identity via Windows API.
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()

$identity.Name
$identity.User.Value
$identity.IsAuthenticated
~~~

`WindowsIdentity` is a Windows-specific API. In PowerShell on Linux/macOS, do not use it as a portable way to get a UID; use `id` and appropriate OS APIs.

### 8.3. Do Not Dump All Token Metadata Unconditionally

`whoami /all`, `whoami /groups`, or logs containing SIDs can reveal domain structure, local groups, and internal administrative information. In shared environments, output only the necessary fields; do not post those logs on public forums.

## 9. User Account Control (UAC): Logging In as Administrator Does Not Automatically Elevate Every Process

On Windows systems with appropriate UAC configuration, an account belonging to the Administrators group may have a **limited token** for normal applications and an **elevated** token granted after satisfying the elevation mechanism. As a result, two PowerShell windows can look identical yet have different operational permissions.

~~~text
Account in Administrators
            |
            +-- Normal process
            |      (filtered / limited token)
            |          |
            |          +--> Writing to system folder may be denied
            |
            +-- Run as administrator + UAC
                   (elevated token when approved)
                       |
                       +--> More administrative operations may be allowed
~~~

This is the typical model; not every account, Windows edition, or enterprise policy has the exact same UAC prompt steps. "Run as administrator" also does **not** grant unlimited rights bypassing all ACLs, system protections, or application policies.

### 9.1. How to See the Result of a Specific Permission

~~~bat
whoami /groups
whoami /priv
~~~

Run the same commands in a regular PowerShell/CMD and a separate elevated session (if your organization permits), then compare the **actual token attributes** instead of relying solely on the window title.

This lesson **does not require opening an elevated session**; if you lack permission or do not need it, simply observe the session you are using.

### 9.2. Membership, Elevation, and Authorization Are Not the Same

| Question | Cannot be decided solely from |
| --- | --- |
| Does the account belong to Administrators? | The word "Administrator" in the window |
| Is the process currently elevated? | Account name or the `USERNAME` environment variable |
| Can the process modify file X? | Having elevation without considering DACL/IL/policy |
| Is the service allowed to restart? | Having access to the service executable file |

### 9.3. Role Checks in PowerShell Have Limitations

~~~powershell
# Applies to Windows only; checks enabled membership of the current context.
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)

$principal.IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
~~~

The result is an **effective role membership check according to that API**, not a general test that "every administrative operation will succeed". Certain special contexts, policies, or ACLs can still deny access. If you are using an older version of Windows PowerShell or an environment that does not support `::new` syntax, use the appropriate constructor syntax.

## 10. Windows Privileges, Integrity Level, and ACLs Together Decide Access

Windows has system **privileges** (for example, rights related to backup/restore or managing certain objects) that differ from **permissions** on a file or registry key.

- **Privilege:** a special capability allowed by the system in a token, subject to conditions for use/enabling.
- **Discretionary ACL (DACL):** permissions assigned to a principal/SID on a securable object.
- **Integrity level (IL):** trust/integrity level used in Mandatory Integrity Control rules.
- **Additional policy:** AppContainer, restricted token, protection, endpoint policy, or application-specific controls.

### 10.1. Having a Privilege Does Not Automatically Grant All File Permissions

A privilege like `SeBackupPrivilege` has special access semantics when used properly via specific APIs/conditions, but its presence or Disabled state in a token does not prove the user has permission to read all files via ordinary commands. Do not conflate a **privilege** with an entry in a DACL.

### 10.2. Integrity Level Can Prevent Write Operations

A low-integrity process may be restricted from writing to a medium/high-integrity object even when the DACL appears to allow it. Windows commonly enforces policies such as **no-write-up** under Mandatory Integrity Control; exact rules depend on the object and mandatory label.

You can observe the integrity group through `whoami /groups` on many Windows systems. Do not treat a "High Mandatory Level" label as the entire permission check.

### 10.3. A Permission Decision Is the Result of Multiple Conditions

~~~text
Windows access request:
  Token (user SID / groups / privileges / integrity / restrictions)
                      |
                      v
       Security descriptor of resource
           (owner, DACL, mandatory label, ...)
                      |
                      v
        OS security reference monitor
                      |
               Allow / Deny
      + additional app/policy conditions
~~~

If a command is denied, determine **which permission the command is requesting on which resource** before advising "run as Administrator". Elevating privileges too early can mask design flaws in paths, ACLs, or service accounts.

## 11. Windows Services, Scheduled Tasks, and Non-Desktop User Identities

A Windows service can run under accounts such as **LocalSystem**, **LocalService**, **NetworkService**, a dedicated service account, a virtual account, or a domain-managed service account. The identities and resource access capabilities of these accounts differ.

| Example account type | Things to note |
| --- | --- |
| LocalSystem | High local privileges in certain contexts; does not mean all network connections use the desktop user's identity |
| LocalService | Limited local privileges; network capability follows the account's mechanism |
| NetworkService | More limited local privileges than System; network identity has specific rules |
| Virtual service account | Identity tied to the service, typically having a SID for ACL isolation |
| Domain/service account | Local and network permissions governed by account, token, policy, and credential management |

Do not assume "I installed the service, so it runs under my account". The Service Control Manager and the service configuration determine the account/process context.

### 11.1. File Read Permission and Service Control Permission Are Different

A user may be able to read a service's executable yet **lack permission to stop/start or modify the service configuration**. Conversely, a service account may be granted dedicated read access to a data folder that desktop users cannot read.

### 11.2. Scheduled Tasks Also Have Their Own Tokens

Task Scheduler can run under a configured account, in a specific logon type, and with options like **Run with highest privileges** under appropriate conditions. The "highest privileges" setting does not turn the task into an arbitrary identity; it depends on the account, policy, UAC, and rights granted by the OS.

### 11.3. Read-Only Diagnostics Before Changing Configuration

In PowerShell on Windows:

~~~powershell
# Read-only view of queryable properties of an actual service.
# Replace 'Spooler' with a service name you are permitted to observe.
Get-CimInstance Win32_Service -Filter "Name='Spooler'" |
    Select-Object Name, State, StartName, ProcessId
~~~

`StartName` describes the configured account of the service; it does not replace checking the **token of the actual running process** when permissions must be verified. CIM queries may be denied depending on policy and Windows edition.

## 12. Child Processes Usually Inherit Security Context, but Not Always Identically

When a shell launches a child command, many operating systems create the child process with default credentials from the parent according to appropriate mechanisms.

~~~text
Normal Bash or PowerShell
       |
       +--> tool.exe / program
                |
                +--> receives credentials/token
                     according to process-creation rules
~~~

However, do not turn this observation into an absolute rule. The following mechanisms can alter the identity or permissions of a new process:

- Unix-like: `sudo`, `su`, set-user-ID/set-group-ID executables, capabilities, service managers, namespaces.
- Windows: `CreateProcessAsUser`/`WithLogonW` and equivalent APIs, UAC elevation, service/task scheduler, restricted tokens, impersonation.
- Containers/orchestrators: user mapping, identity provided by launcher/sandbox, seccomp/capability policy.
- Remote execution: SSH, WinRM, or agents using the remote side's account and authentication context.

### 12.1. Environment Inheritance Differs from Security Identity Inheritance

A child process can receive `PATH`, `HOME`, `USERNAME` from its parent, but those strings are **not a mechanism to automatically change an access token or UID**.

~~~bash
# Only changes text in the child command's environment; does NOT change UID.
USER=administrator id -u
~~~

Without an authorized credential-changing operation by the OS, `id -u` still reflects the actual effective UID, rather than taking the string `administrator` from the environment.

### 12.2. Changing the Parent's Environment Does Not Change a Running Child's Token

Modifying `PATH` or a username variable in the parent after a child has been created does not change the child's token, effective UID, or group list. Distinguish between **security identifiers** and **configuration data**.

### 12.3. A Parent Process Does Not Necessarily Supply Permissions Forever to the Child

Once a child is created, access checks for operations performed by the child rely on the effective credentials/token of the **child or thread**, rather than simply "borrowing all of the parent's permissions forever". A child can drop privileges, impersonate, or have additional restrictions applied by a sandbox.

## 13. `sudo`, `su`, `runas`, and Elevation: Conditional Changes

Certain commands can **request** the system to launch a command under a different identity or security context:

| Platform | Example | Key point to understand |
| --- | --- | --- |
| Unix-like | `sudo command` | Uses sudo policy and permitted authentication/context |
| Unix-like | `su user` | Requests identity switch via the `su` mechanism |
| Unix-like | `sudo -u serviceuser command` | Runs under an account permitted by policy |
| Windows | Run as administrator | Requests UAC/elevation according to account/policy |
| Windows | `runas /user:... command` | Runs under another account via permitted credential mechanism |
| Windows | Service/Task Scheduler | Account, token, and rights are configured by the manager |

These approaches are **not a group of synonymous commands**. `sudo` can change UID and has its own environment policy; `runas` selects another account without necessarily creating an Administrator-style elevated token; UAC elevation may use the same account but with a different token.

### 13.1. Do Not Run an Entire Shell Elevated When Only One Operation Needs Privileges

If a tool only needs to write a system-managed file, design a separate step with the required privileges rather than running an entire build pipeline or IDE under Administrator/root. This reduces the blast radius if another tool/extension/script has a bug.

### 13.2. `sudo` Does Not Guarantee Preserving `PATH` and `HOME`

`sudo` may apply `env_reset`, `secure_path`, or other system-dependent settings. Resulting `PATH`/`HOME` values in commands run through `sudo` may differ from the original shell. This **does not prove the UID did not change**; environment and credentials are two different dimensions.

### 13.3. Privilege Testing Should Not Be Inferred from the Account Alone

This lesson does not require learners to enter passwords, run `sudo`, or open Administrator sessions. If a real-world task requires elevated permissions, verify the scope and your organization's authorization mechanism first; do not attempt to disable UAC, ACLs, or security policies.

## 14. Unix: Mode Bits on Files/Directories and Process Identity

For example, a file on Unix-like systems may be displayed as:

~~~text
-rw-r----- 1 alice dev 1024 Dec  4  report.txt
~~~

In basic permission notation, the `-rw-r-----` columns mean:

~~~text
-  rw-  r--  ---
|   |    |    |
|   |    |    +-- other: not granted read/write/execute via mode bits
|   |    +------- group: read
|   +------------ owner: read + write
+---------------- file type
~~~

This is only **part** of the access mechanism. If the filesystem supports POSIX ACLs, mandatory policies, capabilities, or mount options, the actual outcome may differ from what you infer from the nine mode-bit characters.

### 14.1. Read-Only Observation

~~~bash
# Read metadata only, without changing permissions.
ls -l -- "report.txt"
stat -- "report.txt"
~~~

`--` marks the end of options for filenames starting with a hyphen, on implementations that support it. `stat` has different options/formats between GNU/Linux and BSD/macOS; do not assume all outputs from the two systems are identical.

### 14.2. Directory Permissions Differ from File Permissions

For a Unix-like directory:

- `r`: typically allows reading the list of entry names.
- `w`: typically participates in creating/deleting/renaming entries **when appropriate search/execute permission is present**.
- `x`: search/traverse permission through the directory.

A process may have permission to read a file's contents according to mode bits yet still **fail to open the file by path** because a parent directory lacks search/execute permission.

### 14.3. Deleting a File Often Depends on Directory Permissions

On Unix-like systems, deleting a file is generally checked against the **directory containing the entry** (along with sticky bit/policy rules), not simply whether the file itself has the writable bit. Therefore, "the file is read-only so it cannot be deleted" is an incomplete conclusion.

### 14.4. File Execute Permission Does Not Guarantee Successful Execution

Even when mode bits include `x`, a process may still fail to run an executable due to wrong binary format, missing interpreter, `noexec` mount, MAC policy, missing dependencies, or other constraints. Shell scripts also have semantics involving interpreters and shebangs.

## 15. Windows: NTFS ACLs and Resource Access Checks

Windows NTFS typically uses **Access Control Lists (ACLs)** that are more granular than a simple owner/group/other triad. Each ACE in a DACL can grant or deny specific rights to a SID or group.

Example rights can include read, write, execute, modify, delete, change permissions, or take ownership (exact names/bits depend on the object and display tool).

~~~text
Windows process access token
       |
       +-- User SID
       +-- Enabled group SIDs
       +-- Privileges, integrity, restrictions
                     |
                     v
            File security descriptor
                DACL / owner / label
                     |
                     v
          Access check: allow / deny
~~~

### 15.1. Reading ACLs with PowerShell Without Modifying

~~~powershell
# Observe only a file or folder whose metadata you have permission to read.
Get-Acl -LiteralPath 'C:\Users\Public' |
    Select-Object Owner, AccessToString
~~~

`Get-Acl` only reads ACL information per current API/permissions. Some paths and certain properties may not be readable depending on policy/object. This path is illustrative only; verify it exists on the target machine.

You can inspect via the command line on Windows:

~~~bat
icacls "C:\Users\Public"
~~~

**Do not use** `icacls /grant`, `/reset`, or `/inheritance` merely to observe. Those are operations that modify security configuration.

### 15.2. Access Denied Does Not Automatically Mean "Needs Administrator"

It can occur because of a denying DACL, share permissions, a locked file, low process integrity, application policy, or another account owning the resource. Instead of immediately running elevated, identify the **actual path and the exact type of permission being denied**.

### 15.3. Windows Share Permissions and NTFS Permissions Can Jointly Restrict Access

When accessing files over SMB/shares, access can be constrained by **share permissions** and NTFS ACLs together with the authentication context to the server. Thus, a process able to read a local file is not guaranteed to read the same data via a UNC share; the remote server sees a separate identity/authentication context.

### 15.4. Being Owner Does Not Implicitly Grant Read/Write Access at All Times

Object ownership affects the ability to modify the security descriptor under Windows rules, but should not be oversimplified to "the owner can always read every byte regardless of DACL/policy". Ownership and access checks for a specific operation are two separate issues.

## 16. There Is No Single "Global" Permission for Every Operation

The statement "the process has permission" only makes sense if supplemented by: **which principal/security context**, **which resource**, **which operation**, **on which host/namespace**, and **which policies are in effect**.

| Operation | Mechanisms potentially involved |
| --- | --- |
| Read local Linux file | Effective/filesystem credentials, groups, mode/ACL, mount, MAC |
| Read NTFS file | Token SIDs/privileges, DACL, integrity, restrictions |
| Send signal to Unix process | Credentials, capabilities, signal type, policy |
| Stop Windows service | Permissions on the service object and security token |
| Call REST API | Network access, authentication, and application authorization |
| Read cloud object | Cloud IAM identity/role, resource policy, and conditions |
| Open file over SMB | Network authentication, share permissions, NTFS ACL |

### 16.1. UID, GID, and SID Differ from Application/Business Roles

Having UID 1001 or Windows SID `S-...` does not automatically define a process as an "editor" in an application. Application roles may come from a database, JWT, identity provider, or dedicated policy engine.

### 16.2. Admin/Root Also Has Limits

Root inside a container cannot necessarily modify the host filesystem; an elevated Administrator on Windows cannot necessarily access a share if network credentials/ACLs do not allow it. **Permissions are decided at the point of access**, not solely by role name.

## 17. Path and Identity Together Determine File-Opening Capability

Suppose a service needs to read:

~~~text
/var/lib/myapp/config/settings.json
~~~

On Unix-like systems, opening by pathname also depends on the ability to traverse each parent directory, file existence, symlink resolution, effective credentials/ACLs, mount state, MAC/sandbox policy, and concurrent modifications.

### 17.1. Checking Mode Bits on the Final File Is Not Enough

~~~bash
# View only metadata of directories along a hypothetical path.
ls -ld -- /var /var/lib /var/lib/myapp /var/lib/myapp/config
ls -l -- /var/lib/myapp/config/settings.json
~~~

If "Permission denied" or "No such file" appears, that is diagnostic information. Do not alter system directory permissions just to practice.

### 17.2. A Path in an Environment Variable Does Not Grant Permission

~~~bash
APP_CONFIG=/var/lib/myapp/config/settings.json
~~~

This is only a **pathname string**. The process must be permitted to open the actual file under OS/security policy; setting a variable name or changing the string in the variable does not alter credentials.

### 17.3. Preliminary Checks Do Not Replace Actual I/O Operations

On Unix-like systems, `test -r file` performs a preliminary check; in PowerShell, `Test-Path` checks existence according to the provider. Even when the check returns true, the object/ACL can change before the real operation runs, or the real operation may require a different permission. Production code must handle errors **directly at the open/read/write operation**.

## 18. Environment Variables Are Not Proof of Identity

Variables such as `USER`, `LOGNAME`, `HOME`, `USERNAME`, `USERPROFILE`, and `PATH` are configuration data **that can be modified by a shell/launcher**; they are not authentication evidence.

~~~bash
# Does not change the effective UID of the process running id.
USER=someone_else id -u
~~~

On Windows, `$env:USERNAME` can differ from the account name in the access token if a launcher/app sets the variable, whereas `[Security.Principal.WindowsIdentity]::GetCurrent().Name` reflects the identity according to the Windows API.

### 18.1. Do Not Grant Authorization Based on Environment Values

~~~bash
# Anti-pattern: checking a string that is easily modified.
if [[ "$USER" == "admin" ]]; then
    echo "Assume access"
fi
~~~

Similarly:

~~~powershell
# Anti-pattern: does not prove the token is elevated.
if ($env:USERNAME -eq 'Administrator') {
    'Assume elevated'
}
~~~

Instead, let the OS perform the access check or verify authorization through dedicated APIs/policies, then handle the outcome. Do not build an authorization layer based on variable names.

### 18.2. `HOME`/`USERPROFILE` Remain Useful for Determining Paths

These variables can guide an application to personal data locations, but **they do not grant read/write permission** for that path. If a high-privilege script uses a path controlled by another party, evaluate ownership, symlinks/reparse points, ACLs, and the risk of writing to the wrong target.

## 19. `PATH`, Executables, and the Risk of Running Code Under High Privileges

A process locates commands via `PATH` or the shell/OS command resolution mechanism. If a high-privilege process invokes an executable **controlled by an untrusted party**, that code may execute under the process's own security context.

~~~text
High-privilege process
       |
       +-- calls a bare command name
               |
               +-- search order / PATH
                       |
                       +-- executable in an untrusted directory
                                  |
                                  +-- code runs with the process's privileges
~~~

### 19.1. Observing How Bash Finds Commands

~~~bash
command -v mytool
type -a mytool
~~~

`type -a` can display aliases/functions/executables with the same name, depending on the session. It does not verify the publisher, owner, mode, or contents of the executable.

### 19.2. Observing PowerShell Command Resolution

~~~powershell
Get-Command mytool -All -ErrorAction SilentlyContinue
Get-Command mytool -CommandType Application -All -ErrorAction SilentlyContinue
~~~

PowerShell has alias, function, cmdlet, and application precedence. `Get-Command` helps reveal how a name is resolved; it is not enough to prove a binary is trustworthy.

### 19.3. `Permission denied` Differs from `command not found`

- `command not found`: may involve `PATH`, installation, quoting, or command name.
- `Permission denied`: may involve execute permission, file ACL, mount, policy, or directory traversal.
- `Access denied` when writing a file: involves token/credentials and permissions on the resource, not automatically a missing `PATH` entry.

Do not blindly change `PATH` or elevate privileges before identifying the error category.

## 20. Redirection and Pipelines: Which Process Opens the Resource?

Shells can set up redirection before running a command. This affects **which security context is used to open the output file**.

### 20.1. Bash Example with `sudo` and `>`

~~~bash
# Illustrative example; DO NOT run against a protected path:
# sudo some-command > /protected/output.txt
~~~

The current shell typically sets up `> /protected/output.txt`, while `sudo` applies to `some-command`. Therefore, the output redirection can be denied under the permissions of the **calling shell**, even if the inner command could run via `sudo`.

### 20.2. Pipelines Have Multiple Security Contexts

~~~bash
producer | filter | consumer
~~~

Each stage can be a separate process (or a shell construct) with credentials established at execution time. One stage being elevated does not guarantee the remaining stages share those privileges.

### 20.3. PowerShell Output Redirection Uses the Caller's Permissions

A non-elevated PowerShell process calling `Out-File` to a system folder can be denied at the write operation itself. Running a native child under another account does not automatically grant the child's token to the parent PowerShell process.

### 20.4. Stream Handling Is Not Access Control

`2>$null`, `2>nul`, or writing stderr to a file only redirects where data goes. They do not elevate UIDs, Windows tokens, privileges, or modify ACLs.

## 21. Effective Permissions: Do Not Infer from a Single Condition

When determining whether a process can open a file, send a signal, or modify a service, you must consider process/thread credentials, the actual object, symlink/path, ACL/mode, mounts, sandboxing, network authentication, and concurrent changes.

### 21.1. Time-of-Check to Time-of-Use (TOCTOU)

~~~text
T0: Check confirms file exists and appears readable
T1: File/symlink/ACL is modified
T2: Process actually opens the file
~~~

A preflight check at T0 **does not guarantee** the operation at T2 will succeed or access the right object. Sensitive applications need handle-based file-opening APIs and OS-appropriate race-prevention techniques, rather than relying blindly on `Test-Path`/`test -r`.

### 21.2. Do Not Over-Broaden Permissions for Ambiguous Errors

Reflexively running `chmod 777` or `icacls /grant Everyone:F` typically opens access far too broadly. This lesson **does not require** running such commands. Identify the principal, resource, and operation first, then grant only the minimum required permission through an approved process.

### 21.3. Permission to View Metadata Is Also Restricted

`ps`, `Get-Acl`, and `/proc` can deny or hide information. Do not automatically elevate privileges just to collect more diagnostic data; weigh what data is genuinely needed against host policy.

## 22. Containers, User Namespaces, and Linux Capabilities

A Linux container still runs processes managed by the host kernel, but can be placed inside **namespaces** and **security boundaries** that make internal identity numbers differ from how the host sees them.

### 22.1. Root Inside a Container Is Not Always Root on the Host

~~~text
Inside container/user namespace:
  UID 0 (root from the inside perspective)
             |
             +-- UID mapping on the host
             |
             +-- Capability bounding set
             +-- Mount + namespace restrictions
             +-- LSM / seccomp / orchestrator policy

Result: do not infer from "id -u = 0" that the
process has full privileges on the host.
~~~

In a **rootless container** or user namespace, UID 0 inside can be mapped to an unprivileged UID on the host. Even a container running as host root can have dropped capabilities or operations blocked by policy.

### 22.2. Capabilities Are a Way to Split Up Root Privileges

Linux provides **capabilities**, dividing certain system privileges into specific units instead of a single root label. A process can hold a capability for one type of operation while lacking others.

Lacking a capability does not mean every similarly named operation always fails: system configuration mechanisms, namespaces, policies, and resource types also matter. To understand actual permissions, evaluate the operation and credential/capability set at the right moment.

### 22.3. Read-Only Diagnostics in a Linux Container

~~~bash
id
id -u
id -G

# If procfs is present and readable:
grep -E '^(Uid|Gid|Groups|CapEff|CapBnd):' "/proc/$$/status"
~~~

`CapEff` and `CapBnd` are bitmask representations of capability sets on Linux; they **do not automatically translate into capability names or general permissions**. In this lesson, they are only used to recognize that UID/GID is not the entire security context.

### 22.4. Container Identity Differs from Cloud Identity

A Pod may run with a fixed UID/GID yet also use a cloud workload identity to call external APIs. The Unix UID governs many OS permissions inside, while the cloud IAM role/token determines permissions toward cloud services; the two authorization systems **do not automatically unify**.

## 23. CI/CD: Job Identity, Runner Identity, and Artifact Permissions

A pipeline typically has multiple layers:

~~~text
CI control plane
        |
        +-- provides job / secrets / workspace
                   |
                   v
             Runner/agent process
                   |
                   +-- shell (Bash / PowerShell / CMD)
                           |
                           +-- build command
                           |
                           +-- artifact writer
                           |
                           +-- deployment client
~~~

These layers can use **multiple types of identities**:

| Layer | Example credentials to observe |
| --- | --- |
| Linux runner | UID/GID/groups of the service account or container user |
| Windows runner | Windows token of the service/task process |
| Git hosting | Job token/permissions issued by CI |
| Container registry | Registry credentials or workload identity |
| Cloud deployment | IAM/workload identity scoped per environment |

### 23.1. "Works on My Machine" Differs from Runner Identity

A developer might be able to read `$HOME/.ssh` or user folders, whereas a CI runner runs under a dedicated account. A command succeeding on a personal terminal does not prove the runner has the same read/write permissions, group membership, or `HOME`.

### 23.2. Do Not Elevate the Runner Globally

If a build step only needs workspace write access, do not run the entire CI agent as root/Administrator to avoid errors. Instead, verify workspace ownership/ACL and service account, then grant the **narrowest permission** per policy.

### 23.3. Created Files Inherit Ownership from the Executing Process

Artifacts created inside a container or CI may belong to a UID/GID that the host does not map like the developer user. On Windows, created files get ACLs/owners based on the token and target directory inheritance. This explains the error "the build finished, but cleanup in another step cannot delete the files".

### 23.4. CI Secrets Do Not Change OS Identity

A variable like `DEPLOY_TOKEN` can authenticate to a target API, yet it does not turn the runner into root/Admin on the local OS. Similarly, running an elevated shell does not automatically provide a valid cloud token for deployment.

## 24. Services, Scheduled Jobs, and Permission Drift Over Time

A service or scheduled job typically runs without an interactive terminal; it receives credentials, working directory, and environment from its launcher/scheduler.

### 24.1. Do Not Assume a Service's `HOME` Is a Developer's `HOME`

A Linux systemd service can run under the user configured with `User=` and have its own environment/working directory. A Windows service has its own `StartName`/service account. Neither sources developer shell dotfiles by default.

### 24.2. Directory Permissions Can Differ When a Service Restarts

If user/group membership, ACLs, tokens, or service configuration change, an **already running process** may retain old credentials/group lists; a new process created after a restart may receive updated information. This resembles environment inheritance, except it is **security state**, which cannot simply be fixed with `export USER=...`.

### 24.3. Do Not Use Desktop Admin to Test on Behalf of a Service

An administrator successfully opening a file does not prove the service account has permission. Use approved diagnostics for the service in its actual security context or inspect ACLs/accounts; do not make the service run elevated simply to avoid a diagnostic failure.

### 24.4. Logs Should Record Identity When Needed, Without Overexposing

A service can log the account name, PID, and failed operation, but should not dump tokens, environments containing secrets, or entire directory trees. Balance investigability with internal data confidentiality.

## 25. Remote Connections: Local User Does Not Automatically Become Remote User

When invoking SSH or WinRM/PowerShell Remoting, commands can run in a **security context on the remote host**, completely distinct from the local client process.

~~~text
Machine A, local shell (UID A / token A)
          |
          +-- SSH / WinRM client
                    |
                    v
             Machine B, remote service
                    |
                    +-- authenticates user/credentials
                    |
                    +-- creates remote process/context B
                              |
                              +-- access check on Machine B resources
~~~

### 25.1. SSH Username and Remote Effective UID

An SSH command may use a login account on the server, yet a remote script can still change effective UID via valid mechanisms or encounter a restricted environment. Check `id`/**process identity on the server** if needed; do not use `id` on your laptop to guess.

~~~bash
# Illustrative call only; does not require a remote server.
# ssh example-host 'id -u; id -un; id -G'
~~~

### 25.2. WinRM and Credential Delegation

PowerShell Remoting on Windows can run commands via WinRM with an identity/token established according to the authentication mechanism and endpoint/session configuration. Access to a **second remote resource** from a remote session also involves credential delegation and policy, commonly known as the "second hop" problem.

Do not assume a remote session can use every credential and network permission available in a desktop logon session. Use an organization-approved delegation/identity mechanism.

### 25.3. Multiple Authorization Layers in Remote Operations

A command to "copy a file from a server" may require:

1. Permission to authenticate the remote connection.
2. Permission to execute commands in the endpoint.
3. Permission to read the file according to the process/token on the server.
4. Permission to write to the destination (local/remote).
5. Network/share permissions if traversing a third host.

Being permitted at one layer does not prove the remaining layers permit it.

## 26. Diagnostic Procedure When Encountering Permission Denied / Access Denied

Follow this sequence before changing permissions:

1. **Identify the actual operation:** read, write, execute, delete, signal, service control, bind, or API call?
2. **Identify the resource:** full path, file/dir, process PID, service, registry key, network endpoint.
3. **Identify the requesting process:** which command, which PID, is it a shell or native child?
4. **Identify the OS/host/namespace:** Linux, macOS, Windows, container, WSL, or remote.
5. **Read the right process credentials:** UID/EUID/GID/groups on Unix; token user/groups/privileges/IL on Windows.
6. **Check resource permissions:** mode/ACL/parent directories/share permissions, within allowed observation rights.
7. **Check additional policies:** SELinux/AppArmor, mounts, sandboxes, UAC/MIC, app policy, or cloud IAM.
8. **Check the launcher:** CI runner, systemd, Task Scheduler, Windows service, SSH/WinRM account.
9. **Check path and executable:** is the command the right binary? Does a symlink lead to a different resource?
10. **Separate configuration from credentials:** `HOME`/`USERNAME`/`PATH` are just environment strings.
11. **Test a small, safe operation in the right context**, if permitted, and record the actual error code.
12. **Choose the narrowest change:** change target/path, adjust ACL for the exact principal, or update service config per policy.
13. **Prepare a rollback** if changing permissions, ownership, or service configuration.
14. **Verify after the change in a new process with the right identity**, not just in a personal terminal.

### 26.1. Common Symptom–Cause Table

| Symptom | Possible cause | What not to do immediately |
| --- | --- | --- |
| Shell sees file, service cannot read it | Different UID/token/group/ACL | Unconditionally run the service as Administrator |
| File has read bit, still cannot open | Parent dir, ACL/MAC/mount, or race | Only `chmod 644` the file |
| Windows account in Administrators, command denied | UAC filtered token or ACL/policy | Conclude the machine is broken |
| CI creates file, developer cannot delete it | Artifact owner/mode or NTFS ACL | `chmod -R 777` the whole workspace |
| SSH command cannot access network share | Remote identity/delegation | Assume local credentials are forwarded intact |
| Container reports root but cannot edit host file | Namespace/capability/mount policy | Disable all sandboxing to test |
| Command cannot find executable | PATH/installation/lookup | Elevate to root/Admin |
| CMD/PowerShell process reads it, child cannot | Different child token/account/context | Change `USERNAME` |
| Cannot read ACL of another process | Restriction/privacy policy | Dump secrets or disable endpoint security |
| API returns 403 while local file is readable | App/cloud authorization | Modify local filesystem ACL |

### 26.2. Distinguishing Capability Errors from Path Errors

On Linux, an operation may be blocked due to a missing capability, yet a similar error can also come from namespaces or other policies. Do not guess from a single errno name; inspect the syscall/resource, identity, and security logs within granted permissions.

### 26.3. The Goal Is Necessary Permission, Not "More Permission"

A good request to an administrator should specify: **which principal**, **which resource**, **which operation**, **why it is needed**, **for how long**, and **how to verify and roll back**. Simply saying "grant full access" lacks a contract and increases risk.

## 27. Real-World Scenarios: Same Command, Different Permissions

### 27.1. Developer Can Read a File, Linux Service Cannot

A developer can read `/var/lib/myapp/config/settings.json`, but a service running under `User=myapp` reports `Permission denied`.

**Analysis:** The terminal and the service have different UID/GID/group lists; parent directory traverse permissions, ACLs, mounts, SELinux/AppArmor, and policies may also differ.

**Approach:** Verify the service account and actual process context, read metadata along the directory chain within allowed permissions, and fix the exact principal/resource/operation. Do not run the service as root or make the file world-readable just because of this error.

### 27.2. Regular Windows PowerShell Denied, Elevated Succeeds

The same account in Administrators can open PowerShell with a **filtered token** and an elevated session. An administrative action fails in the regular session.

**Analysis:** The two processes may have different group attributes, privileges, and integrity levels.

**Approach:** Inspect `whoami /user`, `whoami /groups`, `whoami /priv` if permitted; identify the specific ACL/operation. Do not elevate the entire IDE, build pipeline, or browser just because one step needs high privileges.

### 27.3. CI Container Creates Files the Host Cannot Delete

A container runner creates artifacts whose UID/GID/ACL do not match the developer user on the host. Inside a user namespace, container UID 0 may also map differently on the host.

**Analysis:** Inspect runner user, mapping/mount, artifact owner/ACL, and the file handoff workflow. Design group/permissions for the workspace before running, instead of `chmod -R 777`.

### 27.4. Windows Service Reads Local File but Cannot Read SMB Share

A service reads `C:\App\Data` successfully but cannot access `\\server\share\report.csv`.

**Analysis:** Local NTFS access differs from network authentication, share permissions, and remote ACLs. A service account does not automatically use a desktop user's credentials.

**Approach:** Identify the service identity, network principal, delegation policy, share ACL, and server NTFS ACL. Do not hard-code credentials in batch scripts or persistent environment variables.

### 27.5. Added to a Group, but Old Shell Still Lacks Permission

An admin adds a Linux account to a project group; an already-open shell still has the old group list.

**Analysis:** Supplementary groups are part of process credentials and do not automatically update simply because the group database changed.

**Approach:** Observe `id -G` in the current session and compare with a new session when permitted; do not weaken file permissions to bypass recreating credentials.

### 27.6. Changing `USERNAME` Does Not Make You Administrator

An application sets `$env:USERNAME='Administrator'`, then attempts to write to a system directory and is denied.

**Analysis:** Environment text does not change the user SID, token privileges, or integrity.

**Approach:** Use the Windows API to obtain the current context's identity and handle permissions according to real privileges. Do not check authorization using the `USERNAME` string.

### 27.7. `sudo` Command Runs, but Output Redirection Is Denied

~~~bash
# Non-executable example:
# sudo mytool > /protected/output.txt
~~~

**Analysis:** The shell usually sets up redirection before running `sudo mytool`; the output file is opened by the shell using its own credentials.

**Approach:** Identify the entity opening the file and use an authorized write mechanism rather than elevating the entire script.

## 28. Read-Only Lab on Current Process Identity and Permissions

Does not require `sudo`, Administrator, changing owners/ACLs, or modifying `PATH`. Choose **one** command group based on your OS; results may differ across containers, WSL, regular terminals, CI, and services.

### 28.1. Lab A — Bash on Unix-like Systems

~~~bash
printf 'Effective UID: '
id -u

printf 'Effective username: '
id -un

printf 'Effective GID: '
id -g

printf 'Group IDs: '
id -G

printf 'Full summary: '
id
~~~

**Observe:** How does the same effective UID appear in `id -u` and `id`? Which supplementary groups are present? These numbers do **not** prove the process can read every file.

### 28.2. Lab B — Linux procfs, When Available

~~~bash
# Run only on Linux with readable procfs.
if [[ -r "/proc/$$/status" ]]; then
    grep -E '^(Uid|Gid|Groups):' "/proc/$$/status"
else
    printf 'procfs unavailable in this context\n'
fi
~~~

`Uid:`/`Gid:` on Linux can include real/effective/saved/fs IDs. `$$` in Bash has special rules in subshells; do not use this example to assert the PID of every type of child process.

### 28.3. Lab C — CMD or PowerShell on Windows

~~~bat
whoami /user
whoami /groups
whoami /priv
~~~

**Observe:** user SID, group attributes, and privileges. If the Administrators SID is present, is it enabled or deny-only? Is there a mandatory integrity label? Do not infer that a SID or a Disabled privilege means every access check will succeed.

### 28.4. Lab D — `WindowsIdentity` in PowerShell

~~~powershell
# Windows only, read-only:
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()

[pscustomobject]@{
    Account = $identity.Name
    Sid     = $identity.User.Value
    Authenticated = $identity.IsAuthenticated
}
~~~

Do not use `WindowsIdentity` to obtain a Linux UID. Only disclose SIDs/accounts when logs are permitted to contain identity data.

### 28.5. Lab E — Viewing Metadata of a File You Own

On Unix-like systems:

~~~bash
ls -l -- "./my-lab-file.txt"
~~~

On Windows PowerShell:

~~~powershell
Get-Acl -LiteralPath '.\my-lab-file.txt' |
    Select-Object Owner, AccessToString
~~~

Substitute an existing lab file you are permitted to inspect; if no file exists, **skip** this step without needing to create or change permissions. The result is metadata only; actual I/O permissions may still be restricted by other policies.

### 28.6. Lab F — Question About Environment

If the `USER` variable contains `root` or `USERNAME` contains `Administrator`, does the effective UID or access token change automatically?

**Answer:** No. Environment variables are text inside the process; an appropriate OS security mechanism is required to change credentials/tokens.

### 28.7. Lab Recording Table

| Observation | Source | What must not be concluded |
| --- | --- | --- |
| EUID or user SID | `id` or Windows token API | Has all permissions |
| Groups | `id -G` or `whoami /groups` | Every group is allowed every operation |
| Privilege state | `whoami /priv` | Disabled privilege is currently active |
| File mode/ACL | `ls -l` or `Get-Acl` | No MAC/sandbox/share policy exists |
| Env `USER`/`USERNAME` | Shell environment | Credentials have changed |
| `PATH`/command lookup | `type`/`Get-Command` | Binary is trusted or permitted to execute |

**Lab conclusion:** no single line of output proves all permissions accurately. You must connect **process security context**, **resource**, and **specific operation**.

## 29. Scenario Exercises and Answers

### Exercise A — Are User and Process the Same?

A person opens two PowerShell windows using the same Windows account; one window is elevated, the other is not.

**Question:** Can we assume by default that they have the same permissions?

**Answer:** No. Security tokens can differ in group attributes, privilege state, and integrity. You must observe the actual process and access checks against the target resource.

### Exercise B — Effective UID

**Question:** In a valid set-user-ID case, must the real UID and effective UID be equal?

**Answer:** No. This mechanism can create a process with an EUID different from RUID. Linux also has saved UID, FSUID, capabilities, and policies affecting access checks.

### Exercise C — `id -G`

~~~bash
id -G
~~~

**Question:** Is this proof that project files have read/write permission?

**Answer:** No. It indicates group credentials per the utility, whereas file permissions depend on owner/mode/ACL, directories, and relevant policies.

### Exercise D — Changing the `USER` Variable

~~~bash
USER=root id -u
~~~

**Question:** Why does `id -u` not automatically become `0`?

**Answer:** Environment variables are only text; kernel process credentials do not change when assigning the string `USER`.

### Exercise E — Shell Parent and Child

**Question:** Can a parent process running under user A set `USERNAME=B` so that the child receives token B?

**Answer:** No. Identity/token is determined by the OS process-creation mechanism, not by environment variable names.

### Exercise F — Windows SID

**Question:** If a local account is deleted and a new account is created with the same username, is it guaranteed to be the same security principal?

**Answer:** No. The Windows SID may differ; old ACLs still reference the previous SID.

### Exercise G — Administrators Group

An account belongs to the Administrators group, but PowerShell is not elevated.

**Question:** Can we assume an operation modifying a service config will succeed?

**Answer:** No. The UAC token may be filtered; permissions on the service object and policies still need to be checked.

### Exercise H — Disabled Privilege

`whoami /priv` displays a privilege in the Disabled state.

**Question:** Can that privilege be used immediately for every access check?

**Answer:** No. A privilege must be used under applicable API/token/policy conditions; "present" differs from "enabled and operation permitted".

### Exercise I — Process Identity and File Owner

**Question:** Can a process belonging to the file owner always delete the file on Unix-like systems?

**Answer:** No. Deletion generally depends on permissions on the directory containing the entry, the sticky bit, and additional policies.

### Exercise J — Directory Traverse

A file has read mode for the user, but a parent directory does not allow search/traverse.

**Question:** Is a command reading the file by pathname guaranteed to succeed?

**Answer:** No. The process also needs permission to traverse the directory chain and resolve the pathname.

### Exercise K — Windows Local ACL and SMB

A service can read `C:\Data\report.csv` but is denied `\\server\share\report.csv`.

**Question:** Why can you not infer this from the local token alone?

**Answer:** SMB also involves network authentication, share permissions, and remote ACLs, sometimes with delegation limits.

### Exercise L — Service Account

**Question:** Does a desktop user being able to read a config file prove the Windows service account can also read it?

**Answer:** No. You must check the service `StartName`/token/context, file ACL, and service operation.

### Exercise M — Container Root

Inside a container, `id -u` returns `0`.

**Question:** Does that automatically grant permission to modify host files outside mount policy?

**Answer:** No. User namespace mapping, capabilities, mounts, LSM, and orchestrator policies can restrict it.

### Exercise N — New Group Membership

A user is added to a group on Linux, but an old shell session still lacks that group's permissions.

**Question:** What needs to be verified?

**Answer:** The actual group list of the current process using `id -G`, when membership was granted, and the policy for creating new sessions/processes. Do not broaden ACLs just to work around the issue.

### Exercise O — `PATH` and Execute Permission

**Question:** Does a binary appearing in `command -v` or `Get-Command` automatically prove it is executable and trustworthy?

**Answer:** No. Command resolution does not verify signature, owner, execute permission, dependencies, or sandbox policy.

### Exercise P — `sudo` and Redirection

~~~bash
# Hypothetical, do not run:
# sudo some-tool > /protected/file.txt
~~~

**Question:** Why can redirection be denied before the tool even runs?

**Answer:** The calling shell typically opens the target file when setting up redirection, under the shell's own credentials; `sudo` only applies to the appropriate command.

### Exercise Q — Cloud API 403

A root process on Linux calls a cloud API and receives HTTP 403.

**Question:** Should you `chmod` or change the Linux UID to fix it?

**Answer:** Do not reason that way. Cloud IAM/API authorization is a separate layer; check workload identity, token scope, resource policy, and operation.

### Exercise R — Early Check Differs from Real Operation

`Test-Path` reports that a file exists, yet the command opening the file right afterward fails.

**Question:** Is there a contradiction?

**Answer:** No. Existence does not mean sufficient permissions; the file/ACL may change between the two points in time (TOCTOU) or the actual operation requires different permissions.

### Exercise S — Principle of Least Privilege

A build job only needs to write to a single workspace directory.

**Question:** Is running the entire runner as Administrator/root the right first choice?

**Answer:** No. Identify the service account/UID, workspace ACL/group, and grant write permission only on the exact resource per policy.

### Exercise T — Remote SSH

A developer runs `id -u` on a laptop and gets `1001`, then SSHs into another host.

**Question:** Is the command on the remote host guaranteed to run with UID `1001`?

**Answer:** No. The remote process uses the remote host's account/credentials and namespace; verify on the remote host within permitted rights.

### 29.1. True/False Self-Check Table

| Statement | True/False | Why |
| --- | --- | --- |
| "The displayed username is the entire process identity" | False | There are UID/GID/token/groups/privileges |
| "One account can have multiple processes with different permissions" | True | Elevation, sandboxing, launchers |
| "`id -u` typically returns the effective UID" | True | Per standard Unix-like `id` behavior |
| "`$USER` is proof of the kernel UID" | False | Environment can be modified |
| "Supplementary groups can participate in file access checks" | True | Per permission/group rules |
| "Being added to a group always updates all running processes" | False | Credentials may retain an old snapshot |
| "Windows username and SID remain permanently equivalent" | False | New SID when a new principal is created |
| "Seeing the Administrators SID means every process is elevated" | False | Filtered token/UAC |
| "A privilege in a token differs from an ACL permission" | True | Two distinct mechanisms |
| "Integrity level can affect write permissions" | True | Mandatory Integrity Control |
| "A Windows service runs under the desktop user by default" | False | Follows the service account |
| "A root process in a container has full host privileges" | False | Namespaces/capabilities/policies |
| "A file read bit is enough to open a path if the parent directory denies search" | False | Must traverse the directory chain |
| "A file owner on Unix can always delete the file" | False | Deletion checks the directory and policies |
| "Local file permission means SMB share permission" | False | Remote auth/share ACL |
| "`PATH` can lead a privileged process to an untrusted binary" | True | Search order affects executed code |
| "`sudo cmd >file` automatically elevates shell redirection writes" | False | The shell usually opens the output |
| "`Test-Path` true guarantees subsequent I/O succeeds" | False | Different operation and race potential |
| "HTTP 403 is fixed with local `chmod 777`" | False | Separate API/cloud authorization |
| "Least privilege reduces risk if code has bugs" | True | Reduces the scope of allowed operations |

## 30. Checklist for Diagnosing Process Identity and Permissions

- [ ] Have I identified the **process actually requesting permission**, not just the person using the terminal?
- [ ] Do I distinguish the logged-in human, account, session, process context, and resource?
- [ ] Do I understand that **identity**, **authentication**, and **authorization** are different?
- [ ] Do I know that one account can spawn multiple processes with different permissions?
- [ ] On Unix-like systems, did I check effective UID, GID, and supplementary groups?
- [ ] Do I distinguish real UID, effective UID, and saved UID when identity changes occur?
- [ ] Do I know Linux also has filesystem UID/GID, capabilities, and policies?
- [ ] Do I avoid treating `$USER`, `$LOGNAME`, or `$HOME` as proof of kernel credentials?
- [ ] Do I understand that new group membership does not automatically update credentials of already-running processes?
- [ ] Did I check search/traverse permission on parent directories, not just the final file?
- [ ] Do I distinguish file permissions from permissions to delete/rename an entry in a parent directory?
- [ ] Did I check ACLs, mounts, and SELinux/AppArmor if mode bits do not explain the error?
- [ ] Do I avoid treating UID 0 in a container as full host privileges?
- [ ] Do I know Linux capabilities and namespaces restrict certain process operations?
- [ ] On Windows, did I identify the user SID of the current security context when needed?
- [ ] Do I know an access token contains groups, privileges, integrity, and restrictions?
- [ ] Do I avoid using the `USERNAME` variable or window title to prove elevated state?
- [ ] Do I distinguish Administrators membership from an elevated process?
- [ ] Do I know a present privilege differs from Enabled state and the right to use it?
- [ ] Did I check DACL, integrity, restrictions, and policies when evaluating file access?
- [ ] Do I avoid treating NTFS owner as unlimited read/write permission?
- [ ] Do I distinguish share permissions from NTFS permissions on remote SMB?
- [ ] Do I understand that services/scheduled tasks differ in account and token from desktop users?
- [ ] Did I identify the actual service account instead of testing with a desktop administrator?
- [ ] Do I distinguish permission to read an executable from permission to control a service?
- [ ] Do I know a child normally inherits credentials from its parent, though launchers can create different contexts?
- [ ] Do I distinguish environment inheritance from credential/token inheritance?
- [ ] Do I avoid thinking that changing `PATH`, `HOME`, or `USERNAME` changes UID/Windows token?
- [ ] For SSH/WinRM, did I determine the identity of the remote process rather than inferring from the client?
- [ ] For network resources, did I consider server-side authentication/delegation?
- [ ] Do I distinguish local OS permissions from cloud IAM/application roles?
- [ ] Did I verify the actual executable resolved when a script has high privileges?
- [ ] Do I avoid adding untrusted writable directories to the front of a privileged process's `PATH`?
- [ ] Do I understand shell redirection can open files with the shell's permissions, not the command after `sudo`?
- [ ] Do I understand a pipeline can involve multiple processes/security contexts?
- [ ] Do I avoid treating `Test-Path`/`test -r` as a guarantee for future I/O?
- [ ] Did I account for symlinks, race/TOCTOU, and the actual resource being opened?
- [ ] Did I record the **specific resource + operation + error** before requesting a permission change?
- [ ] Do I avoid using `chmod 777` or granting `Everyone:F` as a generic fix?
- [ ] Do I prefer the narrowest permission, with a clear owner and justification?
- [ ] If changing ACLs/owners/service settings, do I have review and rollback?
- [ ] Do the labs only read metadata without requiring Administrator/root?
- [ ] Do diagnostic logs avoid exposing secrets or unnecessary internal information?
- [ ] Did I verify permissions in the **exact PID/account/container/host** running the application?
- [ ] Do I remember that a successful access check does not prove the application's business logic is correct?
- [ ] Do I handle errors at the real operation instead of only pre-checking permissions?

### 30.1. Summary by Environment

| Environment | Key question |
| --- | --- |
| Unix/Linux | Which EUID/GID/groups/capabilities? What are the resource's mode/ACL/MAC permissions? |
| Windows | Which access token, enabled SIDs, privileges, integrity, and DACL for which operation? |
| Container | How do UID mapping, namespaces, capabilities, mounts, and runtime policy differ from the host? |
| CI or service | Under which account/token does the runner/service process run, with which workspace permissions? |
| SSH/WinRM/network | What are the remote identity/delegation and ACL/policy on the target server? |

**Conclusion:** the true identity of a process is not determined by the display name at the prompt or variables like `USER`/`USERNAME`. The operating system evaluates the **effective credentials or access token of the process (or thread in applicable contexts)** against a **specific resource and operation**, along with relevant modes/ACLs, groups, privileges, integrity, namespaces, and policies. On Unix-like systems, start from UID/GID/groups; on Windows, inspect SID/token and distinguish UAC membership from elevation. In scripts, services, CI, and remote commands, always identify **who the process is actually running as**, protect `PATH`/executables, apply least privilege, and handle errors on the real operation rather than broadening permissions or relying on environment variables. That is the foundation for safe, verifiable, and reproducible shell automation.
