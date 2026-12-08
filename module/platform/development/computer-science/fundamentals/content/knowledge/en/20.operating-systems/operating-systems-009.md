# Users, Access Permissions, and the Principle of Least Privilege

Imagine a web service that only needs to **read a configuration file**, **write logs**, and **connect to a database**. If that service runs with machine-wide administrative privileges, a file-handling bug or an exploited library can allow an attacker to affect many unrelated resources: system files, other users' data, or other active services. Functionally, the program can still run; from a security standpoint, the design has expanded the consequences of a single bug.

The **principle of least privilege (PoLP)** states that each subject should only have the **necessary permissions**, on the **necessary resources**, for the **necessary duration** to perform its assigned task. This is not merely a rule to "not use the root account"; it is a way of organizing **identities, resources, operations, timing, and trust boundaries**.

To apply it properly, one must understand **how the operating system decides who is requesting an operation**, **which operations are permitted**, and **which mechanism enforces the decision**. This knowledge connects to foundational computer science topics: representing information with permission bits, conditional logic, data structures for permission tables, type systems and API contracts, processes/memory, networking, databases, and program correctness.

**Lesson objectives:** after studying, you can explain user and process identities; read file/directory permissions under the Unix model; distinguish DAC, ACL, MAC, RBAC, and ABAC; understand service permissions, tokens, and sandboxes; design sufficient permissions for an application; and recognize the limits of "already set chmod" or "already running in a container".

## 1. Why does an operating system need the concepts of users and access permissions?

Multitasking computers allow multiple programs, and potentially multiple people, to share the same CPU, RAM, files, devices, and network. We cannot treat every program as equally trustworthy or grant every subject the same privileges across the entire system.

Operating systems typically provide these mechanisms:

- **Subject identification:** users, groups, processes, service identities, or security tokens.
- **Resource representation:** files, directories, devices, sockets, processes, system locks, memory regions.
- **Operation control:** read, write, execute, create/delete, connect, change permissions, administer.
- **Isolation:** virtual address spaces and mechanisms that prevent an ordinary process from reading another process's private memory.
- **Auditing:** security logs or audit events to support detection and investigation.

For example, two users `lan` and `minh` are logged into the same machine:

```text
lan  ──> editor        ──> /home/lan/report.txt
minh ──> reader app    ──> /home/lan/report.txt
                                |
                                v
                     Kernel checks permissions
                       /                 \
                    Allow               Deny
```

The outcome does not depend solely on the pathname. It also depends on the **effective identity of the process**, permissions on the directories that must be traversed, permissions of the target object, ACLs/mandatory policies, and other mechanisms.

### Protection boundaries are part of the operating system contract

A call to `open(path)` is not a "request to the CPU to read bytes from disk regardless of permissions." It is a request to the **operating system**. The kernel uses information about the calling process and the resource to decide whether to serve it or return an error.

Importantly, a general-purpose operating system **cannot infer business rules on its own** such as "customer A may only view their own orders" if the application connects to the DB using an account that has permission to read all orders. Protection must be combined across layers.

## 2. Subjects, objects, actions, and access decisions

In an access control model, we can write:

\[
\operatorname{Allow}(s,o,a,c)\in\{\text{true},\text{false}\},
\]

where:

- `s` — **subject:** a user, process, service, or authenticated principal.
- `o` — **object:** a file, record, socket, API, or other resource.
- `a` — **action:** read, modify, delete, execute, grant permission, send.
- `c` — **context:** time, login session, device state, policy, group, or request scope.

This is a conceptual expression. A real system may not have a single function taking all four parameters: permission information is often split across the kernel, filesystem, application middleware, database, and identity management system.

### Access-control matrix

A foundational model is the **access-control matrix**:

| Subject / Resource | `report.txt` | `app.log` | `admin.conf` |
| --- | --- | --- | --- |
| `analyst` | Read | None | None |
| `web_service` | None | Write | Read |
| `system_admin` | Manage per policy | Manage per policy | Manage per policy |

In this model, each cell holds the set of allowed operations. Real implementations may rely on:

- **ACL:** permissions attached to a resource.
- **Capability/token:** permissions represented as a capability or authorization information held by the subject.
- **Roles/policies:** mapping users, roles, and resources to decisions.

The matrix is a model for reasoning; it does not have to be stored as an actual two-dimensional table in RAM.

### Policy decision vs. policy enforcement

We should distinguish:

- **Policy decision:** the rule stating whether an operation is allowed or not.
- **Policy enforcement:** the component that actually blocks or allows the operation to proceed.

An application that only **hides the "Delete" button** in the user interface while the API still allows direct deletion does not have reliable access control. Permission checks must sit at the **boundary where the behavior is actually executed**.

## 3. User identity is not identical to a real person

An operating system has several kinds of identities:

1. **Interactive user account:** a person logs in to work.
2. **Service account:** an identity dedicated to a background service/program.
3. **Technical or system account:** used for OS tasks, daemons, and resource management.
4. **Groups and roles:** help bundle subjects that share similar permission needs.

One person may use multiple accounts in different contexts; a service account may also be used by an orchestration system. Therefore **an account name does not always uniquely identify a single human being**.

### Unix/Linux: UID and GID

In the common Unix model:

- **UID (User ID):** numeric user identifier.
- **GID (Group ID):** numeric group identifier.
- Processes carry identities and groups used in permission checks.
- Files and directories store **owner** and **group** information, combined with mode bits or ACLs.

For instance, names like `lan` and `minh` are conveniences for human readability, whereas the kernel typically works with **numeric identifiers and credential structures**. Names can be translated via sources such as configuration files, network identity services, or system lookup mechanisms.

### Windows: SID and access token

On Windows, a user or group can be identified by a **SID (Security Identifier)**. Upon login and process creation, the system provides an **access token** containing the information needed to evaluate permissions, such as identity, groups, system privileges, and integrity level according to Windows mechanisms.

This model is not a one-to-one copy of Unix UID/GID; Windows uses **security descriptors, ACLs, and access checks** with its own rules.

### Groups provide shared permissions, not business identity

For example, the group `project_editors` is allowed to edit project files. A user belonging to this group can use group permissions when accessing files; however, the application still needs to check **specific permissions on each business resource** if the project has multiple data partitions.

## 4. Authentication differs from authorization, and both differ from accounting

Three concepts often appear together but answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| **Identification** | Who does the subject claim to be? | "I am `lan`" |
| **Authentication** | Is there sufficient proof of that identity? | Password, passkey, key, MFA |
| **Authorization** | What is that identity allowed to do with this resource? | Allowed to read `report.txt`, not modify it |
| **Accounting/auditing** | Who did what, when, and did it succeed or fail? | Logs of denied file open attempts |

Successful authentication does **not** imply permission to do everything. A validly logged-in account can still be denied from reading someone else's file.

### API example

Suppose an HTTP request carries a valid login session:

```text
GET /orders/OD-1001
Session identity: user-42
```

The server can authenticate that the session belongs to `user-42`, but it must still check whether order `OD-1001` **belongs to or is legitimately shared with** `user-42` before returning data.

Object-control vulnerabilities such as **Broken Object Level Authorization (BOLA)** occur when an API only authenticates the session without checking permissions on the requested object. The kernel cannot patch this bug automatically because the application process may already have DB permission to read many orders.

### Credentials and permissions are different

A **credential** is proof or a mechanism to assert identity/authority in a context: a password, key, token, session ticket, etc. A **permission** is a rule allowing an operation. Do not treat every token as having the same meaning: bearer tokens, access tokens, OS access tokens, and capabilities have different trust and delegation models.

Keeping credentials secret is vital, but **do not turn a credential into unlimited permission**. Scope, expiration, revocation level, and effective permissions must be explicitly designed.

## 5. A process's identity determines many permission checks

When a program runs, operations such as opening files are typically evaluated against the **security context of the calling process/thread**, not just the program's name.

For example, the same executable can:

- Read a file when run under a permitted service account.
- Be denied when run under a different account.
- Have different capabilities when run inside a sandbox, container, or with additional privileges.

### Linux: real, effective, and saved IDs

Unix-like systems have the concepts of **real UID**, **effective UID**, and other identity forms such as saved set-user-ID, filesystem UID on Linux, and supplementary groups. In many Linux DAC checks, the system uses the **filesystem UID/GID and applicable groups** to determine the permission class; typically these correspond to effective IDs unless modified through specific mechanisms.

One should not oversimplify this to "the kernel always uses real UID" or "every syscall only checks one UID." Different checks may use different credentials and capabilities.

### Linux: inspecting the current identity

The following commands illustrate inspection operations in a Unix/Linux environment, **not a requirement to run on the machine you are working on**:

```bash
id
id -u
id -G
whoami
```

- `id` typically displays UID, GID, and groups.
- `id -u` prints the effective UID under the standard behavior of GNU/coreutils tools.
- `id -G` lists the relevant group IDs.
- `whoami` shows the name associated with the effective UID.

Exact output depends on the OS, identity service, and process. These commands only observe; they do not grant extra privileges.

### Windows: tokens and elevated execution

A Windows process has an **access token** that the system uses during access checks. An account belonging to the Administrators group does not mean **every process of that account always runs with full administrative privileges**: in many UAC configurations, interactive processes may use a filtered token, and elevation creates a separate process with an appropriately privileged token according to platform mechanisms.

The core mindset is: **the actual permissions of an operation depend on the token/context of the running process**, not merely on the account name written in deployment documentation.

## 6. Unix-style file permissions: owner, group, others, and the three basic bits

On standard Unix filesystems, an object has an **owner UID**, a **group GID**, and basic permission bits for three classes:

1. **Owner (u):** the file's owner.
2. **Group (g):** the group applied to the file.
3. **Others (o):** users to whom neither the owner nor group class applies.

Three basic permission types:

- **`r` — read:** read contents according to the object's semantics.
- **`w` — write:** write/modify contents according to the object's semantics.
- **`x` — execute:** execute a program file, or **traverse/search** for a directory.

Familiar display example:

```text
-rw-r----- 1 lan analysts 4096 report.txt
││  │  │
││  │  └─ others: ---
││  └──── group: r--
│└─────── owner: rw-
└──────── object type: - (regular file)
```

Explanation: the file owner can read/write; the group can read; others have no permissions under standard **mode bits**. However, **extended ACLs, MAC, mount options, and other policies** can alter the actual outcome; looking solely at the `-rw-r-----` string is not enough to prove which accesses are permitted.

### Viewing permissions with inspection commands

```bash
ls -l report.txt
stat report.txt
```

`ls -l` provides one representation of permissions, owner, group, and metadata. On systems with extended ACLs, an extra marker such as `+` may appear in the permission string depending on the system/tool, signaling that mode bits do not tell the whole policy.

### Permission bits are a discrete representation

In a three-bit triad:

| Permission | Bits | Octal value |
| --- | --- | --- |
| `r` | `100` | `4` |
| `w` | `010` | `2` |
| `x` | `001` | `1` |
| `rw-` | `110` | `6` |
| `r-x` | `101` | `5` |
| `rwx` | `111` | `7` |
| `---` | `000` | `0` |

Each class uses a three-bit triad, so a mode like `640` can be decomposed as:

\[
640_8 \Rightarrow
\begin{cases}
u=6=r+w,\\
g=4=r,\\
o=0=\varnothing.
\end{cases}
\]

**The digits in `chmod 640` are octal by command convention**, not a count of users or a percentage of permissions.

## 7. Files and directories have different permission meanings

One of the most important points: **`r`, `w`, and `x` on a directory do not have the same semantics as on a regular file**.

| Bit | Regular file | Directory |
| --- | --- | --- |
| `r` | Read file contents | List entry names in the directory under applicable conditions |
| `w` | Write/modify file contents | Modify name entries: create/delete/rename entries, usually also requires `x` |
| `x` | Allow execution per OS/loader rules and file format | **Traverse/search** names and access entries when the name is known, subject to applicable permissions |

### Permission to traverse a path

Suppose we need to open:

```text
/srv/reports/2026/summary.txt
```

To access the file, a process typically needs **search/traverse permission on each ancestor directory** involved, along with appropriate permission on the target object. Having `r` permission on `summary.txt` **is not sufficient by itself** if the process cannot traverse `/srv/reports`.

### File deletion depends primarily on the parent directory

On standard Unix filesystems, unlinking/deleting a filename typically requires **write + traverse permission on the directory containing that name**, not necessarily write permission on the file's contents.

For example: in a group directory with `rwx` permissions, one member can delete a filename created by another member if no additional protective constraints exist, even if the file is read-only to that member. The system may also apply **sticky bit, ACLs, policies, immutable attributes**, and other conditions.

This shows that "a read-only file" and "nobody can delete the file" **are not the same contract**.

### Sticky bit for shared directories

Directories such as `/tmp` on many Unix systems use the **sticky bit**, often displayed as `drwxrwxrwt`. Under common semantics, in a directory with the sticky bit set, deleting/renaming an entry is additionally subject to checks involving the **file owner, directory owner, or appropriate privilege**.

The sticky bit helps reduce cases where an arbitrary user deletes someone else's entry in a shared writable directory. It **does not replace permission control on data inside files**, and does not turn the directory into a place for absolute secret storage.

## 8. Practicing reading and setting mode bits

The commands below are **academic examples**, intended for a practice directory you own in a Unix environment. Do not run them on system directories, running applications, or real data paths without first checking permissions and consequences.

### Using symbolic syntax

```bash
# Only the owner can read and write the file; other classes have no permissions.
chmod u=rw,go= notes.txt

# Owner: rw-, group: r--, others: ---.
chmod u=rw,g=r,o= report.txt

# Add execute permission for owner without changing other bits.
chmod u+x script.sh
```

### Using octal notation

```bash
chmod 600 secrets.txt
chmod 640 report.txt
chmod 750 private_project
```

| Mode | Sample file/directory | Reason for choice |
| --- | --- | --- |
| `600` | File with private information read/written by owner | Grants no group/others permissions via mode bits |
| `640` | Report written by owner, read by group | Read sharing within a group |
| `700` | Personal directory accessed only by owner | Does not open traversal path for group/others |
| `750` | Project directory managed by owner, read/traversed by group | Group can access permitted entries |
| `755` | Publicly readable/traversable directory | Others can traverse, owner writes |

`chmod` changes mode bits and may interact with the **ACL mask/entries** according to system rules. `chmod 600` cannot be considered a complete security solution if a process holds high privileges, copies of the file exist elsewhere, or another filesystem/policy permits access.

### Who is allowed to call chmod?

A process is not allowed to change the mode of any arbitrary file. On Unix systems, the right to change mode typically belongs to the **owner** or a subject with appropriate capabilities/privileges, and may still be restricted by policies, environments, or filesystems.

### Avoid setting overly broad permissions as a "quick fix"

```bash
# Example to avoid unless there is a clear reason:
chmod 777 private_project
```

`777` grants read/write/traverse to all classes on a directory via mode bits. This can increase the risk of entries being modified, deleted, or replaced by other accounts. Before granting broad access, identify **which user/group actually needs which kind of operation**.

## 9. Umask: restricting default permissions upon creation

**Umask** is a mask typically used during file/directory creation to **turn off bits from the initially requested permissions**:

\[
\operatorname{mode}_{final}
=\operatorname{mode}_{requested}\ \&\ \sim\operatorname{umask}
\]

This is a model for the relevant permission bits; factors such as **default ACLs, special modes, filesystems, and policies** can affect the detailed outcome.

### Example with umask `027`

Assuming an application creates a regular file with requested mode `0666` and a directory with `0777`:

\[
0666\ \&\ \sim 0027=0640,
\]

\[
0777\ \&\ \sim 0027=0750.
\]

Expected result:

- New file: owner read/write, group read, others no permission.
- New directory: owner full access, group read/traverse, others no permission.

**Umask never grants missing permissions on its own.** If an application only requests `0600`, a umask of `0000` will not automatically turn it into `0666`. Umask primarily **removes bits**, it does not add them.

### Why do files usually lack execute permission by default?

Applications usually create data files with a requested mode like `0666` rather than `0777`; therefore, even if umask allows execute, the `x` bit does not appear automatically if the program creating the file does not request it.

### Umask is part of the execution configuration

In Unix-like systems, umask is usually a per-process attribute inherited according to process creation mechanisms. A service launched by a service manager may have a different umask than an administrator's shell session.

Therefore, do not rely on "my current terminal has umask X" to assert that every file created by a service has those permissions. One must check the **actual service runtime environment**.

## 10. ACLs: when the three owner/group/others classes are not enough

Mode bits are compact but only represent three basic classes. A project might need to **allow one specific person to read a file** without adding that person to a group permitted to modify other resources.

**Access Control Lists (ACLs)** allow describing more granular permissions via entries attached to users/groups/resources, depending on the operating system and filesystem.

### Conceptual POSIX ACL example

```text
owner lan       : rw-
user minh       : r--
group analysts  : r--
others          : ---
```

Systems with POSIX ACLs often provide tools such as:

```bash
getfacl report.txt
# Example adding an entry by confirmed UID/name, in a permitted environment:
setfacl -m u:minh:r-- report.txt
```

This is only an illustrative example on systems supporting `getfacl/setfacl`. Actual permissions are also governed by the **ACL mask** — an effective upper bound typically applied to the owning group class and named user/group entries — as well as mode and filesystem rules. Do not read an entry `u:minh:rwx` and conclude for certain that `minh` has effective `rwx` permissions if the mask restricts it.

### Default ACLs for directories

A directory can have a **default ACL** that affects new ACLs when entries are created inside it, according to filesystem rules. This is useful for collaborative directories, but one must check:

- **Traversal** permissions along the path.
- Actual ACLs on newly created files.
- Umask and the mode requested by the application.
- Inheritance or mask rules.

**Granular ACLs are not automatically better than simple ACLs.** Many overlapping entries can make auditing difficult; prefer groups with clear roles if they meet the requirement.

## 11. Root, Administrator, and why administrative accounts must be restricted

On Unix/Linux, **UID 0**, commonly called **root**, holds a special administrative role in many system mechanisms. On Windows, the **Administrators** group and privileges inside a token provide management capabilities, though effective permissions depend on the token/UAC, policies, and operational context.

A task with overly broad administrative privileges can:

- Modify configuration files of multiple services.
- Read data belonging to other accounts if protection mechanisms allow it.
- Change access permissions and identities.
- Interfere with processes or system resources.

Therefore, a process receiving Internet data should not have machine-wide administrative privileges **just to be allowed to write a log file**.

### Root does not necessarily bypass every single check

On Linux, many root privileges are decomposed into **capabilities**. Mechanisms such as **SELinux/AppArmor, namespaces, seccomp, mount policies, and lockdown** can still restrict behavior depending on configuration. "UID 0" inside a user namespace/container is also not automatically equivalent to **unrestricted root on the host**.

Still, running with high privileges usually increases the **scope of damage** significantly when a program has a bug or is hijacked. Avoid assuming "root can always do everything" or "root in a container is completely harmless."

### Do not turn an admin account into a daily driver for every task

An employee may need permission to read documents, a deployment job may need permission to update an application directory, while a security administrator needs to manage system-wide policies. Bundling all those permissions into a standing account increases:

- The attack surface if the account is compromised.
- The number of operations that can cause incidents by mistake.
- Difficulty distinguishing who performed a privileged activity.
- Difficulty revoking individual permissions when responsibilities change.

## 12. Controlled privilege elevation: sudo, UAC, and responsibility boundaries

Some operations require elevated privileges: changing system configuration, installing services, or managing accounts. **Least privilege does not require banning elevated privileges entirely**, but rather limiting **who can use them, for what purpose, and for how long**.

### sudo on Unix/Linux

`sudo` allows running a command under another identity/authorization according to **sudoers/PAM policies and related configuration**. Effective permission does not depend solely on entering a password successfully.

Conceptual example:

```text
Regular account
    |
    +-- Requests a specific administrative task
           |
           v
    Policy determines permitted commands/identities
           |
        Allow or Deny
```

**Granting permission to run a program** can be equivalent to granting far more privilege than intended if that program allows spawning a shell, executing arbitrary commands, loading plugins, or writing files to paths that can affect other services. Thus a policy that merely lists program names without understanding actual behavior may **not be tight enough**.

### Windows UAC

**User Account Control (UAC)** can separate everyday activities from elevated activities for eligible accounts. It is a mechanism that helps control privilege elevation and reduce accidental operations; it **does not replace** ACL management, identity governance, or protecting all data.

### Temporary elevation instead of standing privileges

A reasonable policy can be:

1. Users perform daily work with standard privileges.
2. When a specific task is needed, they request **scoped elevated privileges**.
3. The system authenticates/enforces approval based on risk level.
4. Perform the operation, audit it, and end the privileged session.
5. Revoke temporary privileges or let them expire.

In enterprises, **just-in-time (JIT) access** and **just-enough administration (JEA)** models help narrow both duration and the set of operations. Implementation details vary by platform.

## 13. Setuid, setgid, and special bits

On Unix, besides the nine basic `rwx` bits, there are special mode bits such as **set-user-ID (setuid)**, **set-group-ID (setgid)**, and the **sticky bit**. They have different semantics for files and directories, depending on OS/filesystem/policy.

### Setuid on executables

On supporting Unix platforms, when an eligible executable has the **setuid** bit, execution can cause the process to use an **effective UID** tied to the file's owner according to platform rules, rather than merely retaining all caller permissions.

This has historically been used for programs that need to perform a privileged operation on behalf of a user. However, it also creates **difficult security boundaries**: inputs, environment variables, paths, file descriptors, and every library the program uses must be scrutinized.

### Do not use setuid as a "quick fix" for permission errors

If a service cannot open a file, the right solution is not automatically granting setuid/root to the executable. First identify:

- Which files need to be accessed?
- Are read, write, or create permissions needed?
- Which account or group should have that permission?
- Can data be passed through a narrower-privilege service?

Privileges are elevated **at the process level**, so bugs in code handling untrusted input can have much larger consequences.

### Setgid on collaborative directories

On many Unix filesystems, setgid on a **directory** can cause newly created files/subdirectories inside to inherit the **parent directory's group** instead of another default group, aiding collaboration within a project team.

For example, if `/srv/team` belongs to group `writers`, group inheritance can be convenient. However, **group ownership does not automatically grant full write/read permissions**: mode, umask, default ACLs, and other policies still govern access.

### Reviewing sticky bit in context

The sticky bit on a shared directory helps restrict **deleting/renaming entries owned by others**; it is not used to protect contents like encryption or read access control.

## 14. Linux capabilities: decomposing part of root privilege

Linux supports the **capabilities** model to divide certain privileged operations into smaller permissions rather than treating everything as one monolithic administrative power.

A few conceptual examples:

| Capability | Type of operation it can permit under appropriate conditions |
| --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind sockets to privileged Internet ports on systems with that rule |
| `CAP_CHOWN` | Certain changes to file owner/group |
| `CAP_DAC_OVERRIDE` | Bypass certain DAC checks for files |
| `CAP_SYS_TIME` | Certain operations setting the system clock |
| `CAP_SYS_ADMIN` | Broad group of administrative operations; should not be treated as a narrow permission |

**Capabilities are not "flip one flag and the operation always works"**: conditions also depend on thread capability sets, user namespaces, filesystems, seccomp, MAC, kernel configuration, and operation scope.

### Principles for choosing capabilities

If a service only needs to bind a port that the system considers privileged, granting **unrestricted root** usually exceeds what is required. One can consider the appropriate capability, socket activation, a reverse proxy, or another infrastructure solution.

However, do not treat every capability as harmless. In particular, broad capabilities such as `CAP_SYS_ADMIN` can enable many dangerous operations; granting them "just to make it run" can nullify many expected defense layers.

### File capabilities and binary scope

On Linux, there is a mechanism to attach capabilities to executables under suitable conditions. One must evaluate **the executable itself and all libraries/inputs it processes**, not just the permission name. A file might be replaceable by someone with write access, or the program might load external code, allowing granted privileges to be used in unintended ways.

To understand the running configuration, one must inspect the **effective capabilities and restriction mechanisms** of the actual process, not just a pre-written configuration file.

## 15. DAC, MAC, and sandboxes: multiple decision layers coexisting

**Discretionary Access Control (DAC)** allows permissions attached to a resource to be decided in part by the owner/administrator per policy; Unix mode bits and many ACLs are common examples.

**Mandatory Access Control (MAC)** enforces system-wide policies that processes/owners generally cannot arbitrarily relax. On Linux, **SELinux** or **AppArmor** can apply additional constraints to processes and resources depending on mode/configuration.

### Actual access permission is the intersection of multiple constraints

Conceptually:

\[
\mathrm{Allow}_{effective}
=\mathrm{DAC\_allow}\land\mathrm{MAC\_allow}
\land\mathrm{Sandbox\_allow}\land\mathrm{OtherPolicies\_allow},
\]

in a simplified model where all relevant layers must permit the action. Real systems have additional precedence rules, exceptions, tokens, capabilities, and mechanism-specific handling; the formula above is a **multi-layer intuition**, not the exact algorithmic sequence of every kernel.

### Multi-layer example

A file with mode `644` allows a user to read it under standard DAC, yet a process running under an AppArmor profile can be **forbidden from reading** that path. Conversely, a MAC profile allowing reads **does not mean** the process bypasses all standard DAC checks if it lacks the necessary permissions.

### What kinds of restrictions can a sandbox impose?

- Access to files or paths.
- Set of system calls/kernel operations allowed.
- Namespaces for filesystem, process, network, or users.
- Limits on CPU, RAM, processes, I/O.
- Access to devices, sockets, and secrets.

**A sandbox does not replace business validation.** A program blocked from reading `/etc/shadow` can still return customer A's data to customer B if the application is already permitted to read both records in the database without checking permissions at the API.

## 16. Windows: NTFS permissions, ACLs, and effective access

On Windows, securable objects can use a **security descriptor** containing information such as owner, DACL, and SACL depending on object type. For standard access control:

- **DACL (Discretionary ACL)** describes access control entries that allow/deny permissions.
- **SACL** relates to auditing and certain system labels/policies per Windows mechanisms.
- A process uses an **access token** when the system performs an access check.

Permissions can be specific such as **read data**, **write data**, **append**, **execute**, **delete**, **change permissions**, or **take ownership**, depending on the object. There is no exact mapping "`rwx` Unix = all Windows NTFS permissions."

### Effective access is not just a checkbox

To evaluate access, one must consider:

1. User SID and group SIDs in the token.
2. Allow/deny ACEs and their **ordering/application rules**.
3. Inherited permissions from directories, explicit permissions, and permissions in the token.
4. **Integrity level** rules and additional policies.
5. The type of access requested when opening the object.

Saying "deny always beats every allow" is **too coarse**: actual DACL evaluation depends on ACE ordering, canonical ordering, scope of granted rights, and access-check mechanisms. When certainty is needed, inspect **effective access** for the actual object and identity.

### Permission inheritance and network shares

A file on an NTFS volume can inherit ACLs from its directory. When accessed over an SMB share, **share permissions** and filesystem permissions can jointly restrict the result. Someone reading a file locally on the machine may have different effective access than when going through a share with a stricter policy.

### UAC, integrity, and service identity

A Windows service can run with a dedicated service account, LocalService, NetworkService, or another configured identity. Running every service under a broadly privileged account should not be the default.

On Windows, inspect **file/registry/service object permissions, tokens, network permissions, and protective policies**. Changing permissions on a directory alone may not cover every boundary.

## 17. RBAC, ABAC, and the principle of separation of duties

Mode bits and ACLs fit many OS resources, but large applications also need policies tied to **business roles and attributes**.

### RBAC — Role-Based Access Control

**RBAC** assigns permissions to **roles**, then assigns users or principals to roles.

```text
User Lan -> role "viewer" -> permission "read_report"
User Minh -> role "editor" -> permissions "read_report", "edit_report"
```

Advantage: easier administration when many people share the same job, rather than assigning each permission directly to each person.

### ABAC — Attribute-Based Access Control

**ABAC** uses attributes of the subject, object, action, and context:

```text
Allow viewing an order when:
  user.organization_id == order.organization_id
  AND user.account_status == "active"
  AND action == "read"
```

Rules can be more complex than pure RBAC, but they express conditions depending on **data ownership, organization, and resource state** well.

### Combining RBAC and ABAC

A practical policy:

\[
\operatorname{AllowRead}(u,o)
=\operatorname{HasRole}(u,\text{viewer})
\land\operatorname{SameTenant}(u,o).
\]

The `viewer` role is necessary, but not sufficient: the user must also belong to the record's tenant. If only the role is checked while omitting the tenant condition, any viewer could read anyone else's data.

### Separation of duties

**Separation of duties (SoD)** prevents one person from both creating and approving/finalizing an entire sensitive transaction without independent control.

Examples:

- The person creating a payment request cannot unilaterally approve a large transfer.
- The person editing a policy is not simultaneously the sole person confirming that policy change.
- The account running an application does not have permission to modify the very policies protecting it.

This is a form of least privilege at the **process/workflow level**. It does not merely grant fewer permissions, but separates conflicting privileges to reduce abuse or error.

### Default deny and periodic review

A safe design approach is **deny by default**: if an operation is not explicitly permitted by policy, deny it. When a user changes job roles, a project ends, or an account is no longer used, permissions should be **revoked**.

This prevents **privilege creep**: permissions are only added over time but rarely removed, causing accounts to gradually accumulate more capabilities than currently required.

## 18. The principle of least privilege: scope, time, and functionality

PoLP does not just ask "does the user have admin rights?". We need at least four dimensions:

| Dimension | Question | Example of privilege reduction |
| --- | --- | --- |
| **Subject** | Who needs the permission? | Dedicated service account instead of an administrator account |
| **Resource** | Which objects need to be accessed? | Only `/srv/app/data` instead of all directories |
| **Action** | What needs to be done? | Only read config, only append logs |
| **Time/context** | When and under what conditions? | Deployment permissions expire after the maintenance window |

Some organizations also consider **location, device type, trust level, data classification, and tenant resources**. There is no single representation fitting every system; what matters is reducing permissions to the level **sufficient to operate without creating unnecessary privileges**.

### The "minimum required permissions" method

For a program, tabulate all operations truly needed:

```text
Config-reading service:
    READ /etc/myservice/config.yaml

Log-writing service:
    APPEND /var/log/myservice/app.log

DB-calling service:
    CONNECT db.internal:5432
    SELECT/INSERT on specific required tables

Not required:
    WRITE into /etc
    READ all home directories
    MANAGE_USERS
    CAP_SYS_ADMIN
    full DBA privileges
```

These paths/ports are **illustrative examples**, not standard configuration for any particular environment.

### Ask questions before granting permissions

1. Can a dangerous operation be replaced with a smaller API?
2. Can permission be granted on **one file** instead of an **entire directory**?
3. If logging is needed, can a logging service or stdout be used instead of granting permissions on system directories?
4. Can a **read-only, scoped, or expiring** token be used?
5. If the program is hijacked, which resources will be affected?

### Least privilege differs from least functionality, yet they complement each other

**Least functionality** recommends enabling only necessary features/services, such as not running unused daemons or not exposing debug endpoints on the network. **Least privilege** restricts the permissions of the features that must remain active.

Reducing both **the number of externally exposed features** and **the privileges of each feature** is usually more effective than reducing only one side.

## 19. Privilege separation: dividing an application into different trust zones

An application does not need to use **one single permission set for all tasks**.

Suppose a service receives images from the Internet, stores validated content, and updates metadata. It can be split into:

- **HTTP frontend:** receives requests, handles parsing and validation at low privilege.
- **Image worker:** processes files inside a sandbox with minimal permissions on a temporary area.
- **Storage broker:** a narrow component with permission to write only to the designated storage area.
- **Database adapter:** a DB account with only the necessary operations.

```mermaid
flowchart TB
    U["User submits image"] --> F["Frontend: low privilege"]
    F --> V["Validator / size limit"]
    V --> W["Worker processes image in sandbox"]
    W --> B["Storage broker: narrow write permission"]
    B --> S["Permitted data directory"]
    B --> D["Metadata DB: limited SQL permissions"]
    F -. "No system admin privileges" .-> X["Other files/resources"]
```

The diagram is a design model; components may be separate processes or modules depending on isolation policy. If everything runs in **one process with the same OS permissions**, naming a class `StorageBroker` does not create a privilege boundary on its own. To achieve real privilege separation, appropriate enforcement mechanisms are needed: process identity, sandboxing, a validating broker, capabilities, or an independent service.

### Privilege separation reduces the "blast radius"

**Blast radius** is the scope of the system affected when a component fails or is exploited. If the image parser has no permission to read secret databases or modify system files, a bug in the parser can have a **more limited** consequence.

However, the boundary can still be bypassed if the broker allows overly broad operations, the IPC protocol lacks authentication, or an attacker can control the worker to send unchecked requests.

### The broker must validate requests

A broker with file-write permission should not accept any arbitrary path sent by the frontend and write blindly. It must verify **resource scope, naming rules, requester identity, size, and concurrency behavior**. Otherwise, we merely move dangerous privileges elsewhere without constraining them.

## 20. Service accounts and filesystem permissions of an application

Let us design a `report-api` service that needs to:

1. Read a configuration file.
2. Read prepared reports.
3. Write exported output files into a dedicated directory.
4. Send logs via stdout/service logging.
5. Connect read-only to a DB to look up metadata.

A permission model:

| Object | `report-api` runtime identity needs | Does not need |
| --- | --- | --- |
| Config file | Read | Write/modify permissions |
| Source reports directory | Traverse + read specific files | Delete/modify source reports |
| Output directory | Create/write entries and required permissions | Write anywhere else on the system |
| Database | `SELECT` on required tables | `DROP TABLE`, manage DB users |
| Network | Connect to required DB endpoint | Access all admin services |
| OS | Execute binary, use RAM/CPU within quotas | UID 0, manage devices |

### Directory permissions must be sufficient along the path

If the output path is `/srv/report-api/output/`, the service needs the ability to traverse ancestor directories and permission to create entries in `output`. It **does not necessarily** need write permission on `/srv` or `/srv/report-api`.

If the config contains secrets, one must examine **who can read it** and whether the service should receive secrets via a file or a dedicated secret management mechanism. Using mode `644` for a config file containing passwords can open read access too broadly.

### Conceptual example of service manager configuration

A Linux `systemd` service unit might state:

```ini
[Service]
User=report-api
Group=report-api
WorkingDirectory=/srv/report-api
ExecStart=/srv/report-api/bin/server
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=/srv/report-api/output
```

This is an **illustrative configuration snippet**, not a complete deployment unit or a guarantee of safety for every server. Validity and support level depend on the systemd version/configuration, filesystem, mount namespace, directory DAC permissions, library locations, and other resources.

**`ReadWritePaths` does not grant DAC permissions on its own**: if the `report-api` identity lacks write permission on the directory, putting the path in the sandbox allowlist will not make the operation succeed automatically.

`NoNewPrivileges` helps restrict ways a process can gain new privileges via `execve` under appropriate Linux conditions, but it does not replace all policies. When an application needs to bind privileged ports or use devices, those privileges must be designed separately rather than turning on full root.

### Verify actual runtime behavior

In a real deployment, verify the **actual process credentials**, path traversal permissions, specific read/write permissions, and sandbox restrictions. Do not conclude from a few hardening lines in a unit file that a service already complies with least privilege.

## 21. Containers, namespaces, and why root inside a container still needs control

**Containers** are usually built from multiple OS mechanisms rather than creating a new kernel per container. On Linux, common components include:

- **Namespaces:** isolate the view of certain resources, such as process IDs, filesystem mounts, hostname, network, or user IDs.
- **Cgroups:** manage/limit consumption of resources like CPU, memory, and process count per configuration.
- **Capabilities:** narrow certain process privileges.
- **Seccomp:** restrict the set of system calls or operations via a filter.
- **MAC and filesystem policies:** further restrict access to files, devices, and resources.

### User namespaces and UID mapping

A process may see itself as **UID 0 inside a user namespace**, yet that UID can map to a different UID outside the namespace and lack full privileges on the host. This helps build useful isolation, yet **simply the name "root" inside a container does not fully describe effective privileges**.

Conversely, overly permissive container configurations, mounting sensitive host paths, sharing administrative sockets, or granting many capabilities can greatly expand risk.

### Example deployment principles

A containerized application can:

1. Run with an **unprivileged UID/GID**.
2. Mount the root filesystem read-only when writing is unnecessary.
3. Allow writing only to designated data directories.
4. Drop capabilities, syscall access, and device access appropriately.
5. Limit resources to prevent one workload from exhausting the machine.
6. Avoid mounting host control sockets into the container unless functionality demands it.

### Responsibility boundaries

Namespaces can make a process see a different set of processes and paths, yet they **do not replace application permission checks on orders**. An API access control bug still exists if all application users call the same process that holds broad DB privileges.

**A container is an isolation layer**, not automatic proof that the program has least privilege.

## 22. Permissions follow opened resources: file descriptors and handles

When successfully opening a file/socket, a process can receive a **file descriptor** (Unix) or **handle** (Windows) representing the capability to operate on a resource according to the permissions established at open time.

```text
Process
    |
    +--> fd 3 --(access rights at open time)--> Open file description
                                                   |
                                                   v
                                                 File
```

### Permissions at open time vs. at use time are not identical to re-checking paths every time

In the standard Unix model, once a process successfully opens a file in an appropriate read mode, it can use the open descriptor to read even if **the pathname is deleted** under certain conditions. Because the descriptor references a **kernel open file description/object**, not merely a path string.

Even so, this **does not mean** every operation on a descriptor always bypasses all subsequent security checks: MAC mechanisms, per-operation checks, mounts, filesystems, resources, or process permissions can still apply depending on the system.

### Descriptors can be inherited or transferred

A process can:

- Spawn a child process that inherits certain descriptors per spawn/fork/exec rules.
- Transfer a descriptor to another process over appropriate IPC.
- Receive a pre-opened socket from a service manager (socket activation).

This can aid **privilege separation**: a broker has permission to open a special file, then passes only the **verified descriptor** to a worker that lacks permission to open the whole directory itself.

### Yet there is also a risk of privilege leakage

If a process accidentally passes a descriptor holding secrets or an administrative socket to an untrusted child, the child can use the transferred capability **even though it has no permission to open the original path itself**.

Therefore, one must check:

- Which descriptors/handles may be inherited.
- Which handles must be closed before creating a child process.
- **Close-on-exec** mechanisms or equivalent policies.
- The actual permissions attached to the granted descriptor, not just the filename.

### Capability in the design sense

A **capability** is the concept of an unforgeable reference/authority that can be used to perform operations on a resource under a specific protection mechanism. Do not confuse the broad concept of **capability-based security** solely with **Linux capabilities** in section 14; they share the spirit of narrowing privileges, but their structures and semantics are not identical.

## 23. Confused deputy: a service with authority acting for the wrong party

A **confused deputy** occurs when a component with elevated or special privileges is induced by another subject to use those privileges **beyond the scope the requesting subject is permitted**.

### Report export service example

Suppose a service has permission to read all report files in `/srv/reports` and exposes an API:

```text
GET /download?filename=...
```

Callers are only allowed to download reports belonging to their own project. If the service blindly trusts the filename supplied by the client and **uses the service's own OS permissions to open arbitrary files**, callers can obtain data their accounts are not authorized to view — even though the OS is working "correctly" according to the service's permissions.

### Causes

- The **caller principal** lacks permission to read other data.
- The **service principal** has permission to read broad data to do its job.
- The service fails to verify that the **target object** belongs to the caller's permissions.

### Designs to reduce risk

1. Require a **logical resource identifier** such as `report_id`, rather than letting users freely specify system paths.
2. Authenticate the caller and check **caller -> report_id** authorization.
3. Map the report ID to an internal path using trusted data.
4. Ensure the resolved path stays within the permitted scope, with appropriate protections against symlink/path traversal confusion.
5. Split the project-data-reading service into smaller permission scopes if feasible.

**Key takeaway:** the OS knows the permissions of the process opening the file; **the application must ensure the process does not use those permissions on behalf of an unauthorized party**.

## 24. TOCTOU: checking permissions before acting can encounter changes

**Time-of-check to time-of-use (TOCTOU)** is a class of bugs where software checks a condition at time `t_1`, but the resource or state can change before the operation at `t_2`.

### A path example

```python
import os

path = "shared/report.txt"
if os.access(path, os.R_OK):
    with open(path, "rb") as handle:
        data = handle.read()
```

This code **should not be viewed as an infallible permission check** before opening a file:

- `os.access` checks under specific identity rules and options; it may not match the credentials used by `open` identically.
- The file/path can change between the check and the open call.
- A symlink or directory entry can be swapped by another party if they have permission.

### The right mindset

- When possible, **perform the actual operation** and handle returned errors, rather than checking first and assuming state will not change.
- For path protection requirements, use **APIs that open relative to a directory descriptor/handle with name-resolution constraints** appropriate to the platform.
- Restrict untrusted parties from having write permission on directories used to resolve paths.
- Keep critical invariants inside **transactions or synchronized lock regions** when involved objects can be modified.

A simpler example:

```python
try:
    with open("shared/report.txt", "rb") as handle:
        data = handle.read()
except PermissionError:
    data = None
except FileNotFoundError:
    data = None
```

This avoids a **separate check before opening**, though it **does not automatically solve all anti-symlink/out-of-scope path requirements**. High-security code requires appropriate kernel-level resolution constraints and specification checks.

### Application permission checks can also race

Suppose a client is allowed to edit an order while its status is `draft`, but between reading the status and updating it, another thread moves the order to `paid`. Without a transaction or version control, the operation can violate business rules.

Thus **authorization and concurrency** are related: policy must be enforced **at the time the operation takes effect**, not only when the UI page is rendered.

## 25. Protecting secrets and credentials in real programs

A service may need API keys or DB credentials. Least privilege also applies to the **ability to read and use secrets**.

### Avoid overly broad granting

- Do not allow all accounts to read configuration files containing passwords.
- Do not use a DB credential with full administrative rights for a service that only needs `SELECT`.
- Do not pass high-privilege tokens to untrusted plugins.
- Do not put real credentials in public source code or log messages.

### Files, environment variables, and secret managers

Common channels include **permission-restricted files**, process environment variables, injected secrets, or secret management services. No channel is completely safe under every threat model:

- **Environment variables** may appear in certain diagnostic/process-inspection tools, dumps, or inherited child environments depending on OS/configuration.
- **Files** require proper DAC/ACL/MAC permissions, path controls, and lifecycle management.
- **Secret managers** require authentication and authorization on retrieval, plus grant checks and auditing.

What matters is **choosing according to the threat model**, limiting allowed principals, managing lifecycle/rotation, and avoiding leaks in logs/traces.

### Token scope and expiration

A token issued for a task that only needs to read a report list should be restricted by **object/operation** when supported by the technology; set a reasonable expiration and proper revocation mechanisms.

A token valid for only 15 minutes can still cause damage during those 15 minutes if its permission scope covers all data. **Short lifetimes** and **narrow scopes** address two different dimensions of PoLP.

## 26. Auditing, observability, and permission reviews

A permission system may be right on paper yet drift out of alignment after many changes. **Continuous verification** is needed to prevent privilege accumulation and configuration drift from the design.

### Events worth monitoring

1. Logins/logouts and notable authentication failures.
2. Changes to group/role memberships.
3. Changes to ACLs, ownership, or protective policies.
4. Elevation requests and use of administrative privileges.
5. Access denials to sensitive resources.
6. High-risk bulk data read/export operations.
7. Changes to service accounts, token scopes, and database permissions.

### Bounded auditing

Do not write **full secrets, passwords, access tokens, or sensitive payloads** into logs just for investigation. One must balance:

- Ability to determine **who/what/when/outcome**.
- Detail level sufficient for incident analysis.
- Log read permissions, retention, and integrity protection.
- Event volume and performance impact.

### Periodic reviews

Check for accounts without an accountable owner, groups with unnecessary members, unrevoked temporary permissions, active tokens, old keys, and services running with elevated privileges unnecessarily.

A useful operational rule: **new permissions must have a justification and an owner; old permissions must have an expiration or re-certification mechanism**.

## 27. Case study 1: a project directory with viewers and editors

A research team has three types of participants:

- **Owner/project administrator:** organizes directories, publishes documents, and manages groups.
- **Editor:** creates, reads, and modifies working documents.
- **Viewer:** may only read shared documents.

The requirement looks simple, yet one must separate permissions for **reading content**, **traversing directories**, **creating entries**, **deleting/renaming**, and **changing permissions**.

### Step 1 — Design the requirements table

| Resource | Owner | Editor | Viewer |
| --- | --- | --- | --- |
| `drafts/` | Full rights per policy | Read/write/create/edit | None |
| `published/` | Publish/revoke | Read; may submit candidate for review | Read |
| `secrets/` | Designated owners only | None | None |
| ACL/permissions | Managed via workflow | Cannot arbitrarily change | None |

The groups `editors` and `viewers` can represent two basic roles; however, **do not use the viewer group to open read access to `drafts`** if only published documents are meant to be public.

### Step 2 — Analyze filesystem permissions

For a viewer to read `published/summary.pdf`, they need:

1. Permission to traverse all directories required to reach `published`.
2. Permission to read `summary.pdf`.
3. No file write permission or entry create/delete permission.

For an editor to create files in `drafts`, they need appropriate permissions on **the `drafts` directory**, not necessarily write permission on ancestor directories.

### Step 3 — Examine filename deletion permissions

If multiple editors share write/traverse permission in a shared directory, they may be able to delete/rename each other's entries under standard DAC, **even when files have different owners**, unless extra constraints apply.

To decide properly, ask:

- Should team members be allowed to delete each other's files?
- Are the sticky bit or per-editor subdirectories needed?
- Are version history/recovery needed for accidental deletions?
- Who is allowed to publish from draft to published?

The sticky bit solves **part of entry deletion/renaming**, but it does not automatically create an approval workflow or version history.

### Step 4 — Separate the publishing operation

A publishing service can accept `document_id` and verify the requester's permission, then move an approved document into `published`. This service has write permission to the published directory, while editors generally cannot arbitrarily write directly to it.

The control point must sit at the **publish operation**, not merely by hiding a UI button.

### Step 5 — Verify with permission tests

A practical test suite should confirm:

1. Viewers can read published documents.
2. Viewers cannot create/delete files in `published`.
3. Viewers cannot access `drafts` or `secrets`.
4. Editors can create drafts but cannot arbitrarily publish.
5. The publishing service account can only write where required.
6. When new files are added, **inherited permissions/umask/default ACLs** remain correct.

**Lesson:** resource permissions and business workflows must stay aligned. Relying on a `777` directory and telling users "just be careful" is not enforcement.

## 28. Case study 2: a reporting API reading a DB and exporting files

Suppose an API exposes endpoints:

```text
GET /reports/{report_id}
POST /reports/{report_id}/export
```

The application needs to read data according to tenant permissions, generate a temporary export file, and return a download link.

### Identity diagram

```mermaid
flowchart LR
    C["Client: user-42"] --> H["HTTP API: OS identity report-api"]
    H --> A["AuthN/AuthZ middleware"]
    A --> D["DB connection: db_report_reader"]
    A --> W["Export worker: OS identity report-exporter"]
    W --> F["Export storage: write-limited"]
    D --> T["Report rows / tenant boundary"]
```

Each arrow crosses a **trust boundary** that may require its own check.

### Permissions to separate

| Subject | Reasonable permissions | Not needed |
| --- | --- | --- |
| Client `user-42` | Read/export reports within granted scope | Read reports of other tenants |
| API process | Handle HTTP, read config, call DB and worker | Root, write system directories |
| DB principal | `SELECT` on required views/tables under controls | `DROP`, alter roles, read unrelated tables |
| Export worker | Read validated forwarded data, write to export destination | Arbitrary access to other users' home directories |
| Object storage token | Write/read exact scoped bucket/prefix or object | Administer all object storage |

### Application-level user authorization

A SQL query by `report_id`:

```sql
SELECT report_id, tenant_id, title
FROM reports
WHERE report_id = :report_id;
```

is **not sufficient** to return data to any logged-in user. An authorization condition must be added, such as by tenant, or a properly configured and verified **row-level security** mechanism.

```sql
SELECT report_id, tenant_id, title
FROM reports
WHERE report_id = :report_id
  AND tenant_id = :authorized_tenant_id;
```

This is a logical illustration. `authorized_tenant_id` **must come from the authenticated and authorized identity context**, not arbitrarily from a client-supplied query string. Queries must be parameterized, and rules for users belonging to multiple tenants must be properly designed.

### Why are both SQL permissions and application permissions needed?

If the API checks the tenant yet the DB user has full administrative rights, another bug in the application could lead to broad-scope access. If the DB is read-only yet does not restrict tenants, a missing API check could leak data.

There should be **multiple independent layers**:

1. OS permissions grant only resources the process needs.
2. The DB account has only minimal table/operation privileges.
3. Appropriate tenant/row-level policies.
4. Permission checks at endpoints and workers.
5. Storage tokens restricted to prefix/object scope.

### Restricting export files and temporary data

An export may contain sensitive data. One should:

- Use permission-restricted directories/buckets, not default public web directories.
- Issue download links with scope and expiration proportional to risk.
- Maintain policies to delete temporary files or expired data.
- Limit export size and CPU/RAM resources.
- Avoid writing full reports into debug logs.

### Negative tests that must exist

Beyond testing that valid users receive results, test that:

- A tenant A user cannot export a tenant B report.
- Expired tokens or revoked roles lose access.
- The worker cannot open files outside the output scope.
- The DB principal cannot run administrative operations.
- Overly large exports are rejected or bounded in a controlled way.
- When a request fails mid-way, temporary files and tokens do not persist indefinitely.

**Lesson:** an application can have multiple principals across OS, DB, object storage, and end-user layers. Least privilege must be applied **to each principal**, not just one Linux account.

## 29. Case study 3: a backup job that reads broadly without breaking the source

A backup job must **read** many files on a server and **write** copies to backup storage. Because of its broad read scope, it is a sensitive subject.

### Objectives

- Accurately read approved sources.
- Never modify/delete sources during normal backup operations.
- Write backup copies to the destination.
- Prevent arbitrary deletion of the entire backup history.
- Protect secrets and encryption keys.

### Separating principals and permissions

| Component | Needed permissions | Avoid |
| --- | --- | --- |
| Backup reader | Read sources in scope | Write/modify/delete source data |
| Backup writer | Write backup copies to specific target | Manage/delete all historical backups |
| Restore operator | Restore via approved workflow | Standing privileges across all production |
| Audit service | View backup events and status | Read unnecessary secret contents |

An implementation can use **dedicated read permissions**, source snapshots, or application/database backup APIs, rather than running everything under machine-wide root. However, many system resources may require elevated privileges for consistent reads; in such cases, use a **broker/scoped quotas and time-bounded privilege windows**.

### Reading all files is not enough for a consistent backup

If an application is updating a database while the backup reader copies files one by one, the backup may contain files from **different points in time**, rendering it inconsistent upon restore.

Therefore, one needs:

- Filesystem/database snapshots or consistent backup protocols.
- Rules for transaction logs/WAL when backing up DBs.
- **Restore tests** and durability verification.
- Access management on backup artifacts since they can contain highly sensitive data volumes.

### Risk of using the same credential for reading and deleting history

An account able to read sources, write new backups, and delete all backups can cause an entire recovery strategy to fail if compromised.

It is better to separate **creating new backups** from **permanent deletion**, consider immutable/WORM storage or appropriate retention policies, and require approval for destructive actions.

**Lesson:** least privilege is not just "file read/write," but also **protecting the recoverability of the entire system**.

## 30. Common misconceptions

### "Being validly logged in means being allowed to view all data"

False. **Authentication** verifies identity; **authorization** verifies permission for each operation and resource. An API that has authenticated a user must still check that the order or record belongs within the right scope.

### "Mode `644` means everyone can write"

False. `644` corresponds to owner `rw-`, group `r--`, others `r--`. Under standard mode bits, only the owner has the write bit.

### "The `x` permission on a directory means executing a program inside it"

Not the primary meaning of `x` on a directory. It allows **searching/traversing entries** subject to applicable permissions. Executing a file inside also depends on the file's permissions and other policies.

### "Having read permission on the target file allows opening it even without parent directory permissions"

False in the standard Unix model. Traversing the appropriate ancestor directories is required. A permission on the target inode cannot by itself bypass path boundaries.

### "A read-only file definitely cannot be deleted"

False. Permission to delete a filename is typically governed primarily by the **parent directory**, along with the sticky bit and other policies.

### "`chmod 777` is a safe way to fix permission errors"

No. It expands permissions for owner/group/others on the object via mode bits, potentially giving many unnecessary subjects read/write/delete entry access. One must identify the exact account, group, and required operations.

### "Umask adds extra permissions to new files"

No. Umask typically **removes** bits from the requested mode. A `000` umask will not automatically add execute permission if the application creates files with mode `0666`.

### "ACLs only add permissions; one allow entry is always enough"

No. The ACL mask, other entries, and OS/filesystem policies can restrict effective permissions. On Windows, ACE order and type as well as tokens and integrity policies also matter.

### "Root always bypasses all protections"

Not unconditionally on every system. MAC, namespaces, capabilities, kernel lockdown, mount policies, and other configurations can restrict root. Still, high privileges significantly increase risk.

### "UID 0 in a container = unlimited host administration"

Not by default. User namespaces, capabilities, and sandboxes can restrict it. However, an overly privileged container configuration can still strongly impact the host; root inside a container should not be assumed safe automatically.

### "Having an administrator account means every process runs elevated"

No. Processes are governed by their **actual token/credentials**, such as UAC on Windows or IDs/capabilities on Linux.

### "Setuid is the simplest way to stop a program from having permission errors"

No. It can amplify the consequences when untrusted input is exploited. Identify minimum resource permissions first, preferring brokers/ACLs/capabilities where appropriate.

### "Every Linux capability is small and harmless"

No. Some capabilities have very broad scope. One must evaluate all effective privileges, namespaces, and related protection mechanisms.

### "If DAC allows it, access is guaranteed to succeed"

No. MAC, sandboxes, filesystem options, and additional policies can deny access.

### "A sandbox protects an application from all authorization bugs"

No. A sandbox constrains a process within an OS scope, whereas logic for **who may view which record** must be checked at the application/DB layer.

### "Hiding a button in the UI counts as authorization"

No. Users can call endpoints directly or use other clients. Permission checks must occur at the **point where the operation is executed**.

### "A user with the viewer role can view every tenant"

No. If data is partitioned by organization/tenant, policy must also check the user–object relationship, not just the role.

### "Sudo is a minor privilege as long as it only allows running one program"

Not automatically. The allowed program might perform many operations, load plugins, or run other commands; one must consider **the actual capabilities that permission confers**.

### "Changing a file's permissions immediately revokes all already-open descriptors"

This cannot be asserted in general. An open descriptor may continue to permit read/write operations according to open state and OS policy. Revoking permission at the pathname and revoking **an already-held capability** are two distinct issues.

### "Checking that a path is safe before opening prevents race conditions"

False if the resource/path can change between the two steps. That is TOCTOU; appropriate APIs and synchronization models are needed.

### "A service running under a regular account cannot leak data"

No. The service may hold DB permissions, cloud tokens, or connections to APIs that read sensitive data. **Low OS privileges do not automatically restrict all permissions outside the OS**.

### "A short-lived token does not need scope restrictions"

No. While still valid, a broad token can still cause major impact. Both **scope, resources, operations, and lifetime** should be bounded.

### "Having backups means no need to separate delete permissions"

No. If the same account that creates backups can also delete all copies, compromise can cause total loss of recoverability.

### "Logging as much secret data as possible is better for investigation"

No. Logs can become a source of leaked credentials or personal data; log events sufficient for analysis, protect logs, and avoid unnecessary sensitive content.

### "PoLP means an application should always be denied"

No. The goal is to **grant the exact permissions needed**, sufficient to function, not to strip permissions until the program cannot perform its job.

## 31. Process for designing access permissions under least privilege

A pragmatic workflow when starting a project or reviewing a system:

```mermaid
flowchart TD
    A["Identify tasks, data, and subjects"] --> B["List required operations and resources"]
    B --> C["Separate user, service, DB, and cloud principals"]
    C --> D["Select the smallest permissions for each principal"]
    D --> E["Enable enforcement: OS/ACL/MAC/API/DB"]
    E --> F["Test both allowed and denied operations"]
    F --> G{"Does the task work and avoid over-privileging?"}
    G -- "No" --> D
    G -- "Yes" --> H["Audit, review, expire/revoke"]
    H --> I["Monitor changes and re-verify"]
```

### Step 1 — List resources and paths

Do not list only the target file; also examine:

- Directories needing traversal.
- Files/registry keys needing read or write.
- Network sockets/endpoints needing connection.
- Tables and SQL statements needing execution.
- Secrets and token-issuing services.
- Resources received from other processes via handles/IPC.

### Step 2 — Define each principal

Distinguish:

- End users.
- The OS account running the API.
- Workers executing heavy/untrusted tasks.
- Database accounts.
- Token/object-storage principals.
- Deployment and backup jobs.

If everything uses one overly broad principal, application boundaries can unintentionally expand.

### Step 3 — Write the desired allow/deny table

Example:

| Principal | Resource | Action | Policy |
| --- | --- | --- | --- |
| `report-api` | `config.yaml` | Read | Allow |
| `report-api` | `config.yaml` | Write | Deny |
| `report-api` | `output/` | Create file | Allow |
| `report-api` | `/etc/shadow` | Read | Deny |
| `db_report_reader` | `reports` | SELECT | Allow within scope |
| `db_report_reader` | `reports` | DROP | Deny |
| `report-exporter` | `export-bucket/prefix` | Put object | Allow |
| `report-exporter` | `all-buckets` | Admin | Deny |

This policy is a **design target**. It must be verified against actual effective permissions and other mechanisms; writing "Deny" in a documentation table does not automatically make the OS deny it.

### Step 4 — Define what happens on denial

When permission is lacking:

- The application must **return an appropriate error**, never silently fall back to an admin account.
- Log the event at the needed level without exposing secrets.
- If the operation is multi-step, do not leave a half-finished state violating the contract.
- Provide a workflow to request additional permissions with **approval and expiration**, when genuinely needed.

### Step 5 — Two-sided testing: allow and deny

Testing only functional success is insufficient to verify PoLP. Test that:

1. Permitted operations work properly.
2. Unnecessary operations are denied.
3. Permissions do not silently escalate when the service restarts.
4. Newly created files have the right permissions.
5. Changing groups/roles/tokens alters effective permissions as expected.
6. Errors and retries do not "fall back to admin" or open broad permissions.

### Step 6 — Operate, measure, and fix the exact bottleneck

An overly tight policy can cause a program to fail. When encountering `PermissionError`, inspect **which exact action and resource were blocked**, rather than reflexively running `chmod 777` or running as root.

Access control checks carry ACL/policy lookup and audit overhead. Usually that cost is reasonable for system protection, yet if policies become overly complex or external authorization services are called too frequently, measure **latency and policy caching** without breaking correctness upon permission revocation.

## 32. Practice exercises

Try the exercises before reading the answers. For each scenario, specify the **subject**, **resource**, **action**, **enforcement layer**, and necessary assumptions. Questions about mode bits follow the standard Unix model, ignoring extra ACL/MAC unless explicitly stated.

**Exercise 1 — Identifying layers.** A user logs in successfully, then tries to view another user's file and receives `Permission denied`. Which part is authentication, and which part is authorization? Is the account name a credential?

**Exercise 2 — Access-control matrix.** There are two principals `writer` and `reader`, and two resources `draft` and `published`. `writer` can edit `draft` and read `published`; `reader` can only read `published`. Write the read/write permission table for all four combinations.

**Exercise 3 — Process identity.** The same executable `reporter` runs under a service UID and an interactive user's UID, yet only the service can read the config. Why does the same machine code produce different results?

**Exercise 4 — Mode `640`.** The file `report.txt` has mode `640`, owner `lan`, group `analysts`. What permissions do `lan`, a member of `analysts` other than `lan`, and an account outside the group have?

**Exercise 5 — Mode `750`.** A project directory has mode `750`. Do owner, group, and others have search/traverse permission? Can the group create a file in that directory under mode bits?

**Exercise 6 — Deleting a read-only file.** A file with mode `444` sits in a directory where a user has `wx` permissions. Can that user delete the filename even though they cannot write the file contents? State additional conditions that could alter the result.

**Exercise 7 — Missing `x` on a directory.** An account has read permission on a file at `/a/b/file.txt` but lacks traverse permission on `/a`. Can it open the file via that path in the standard model?

**Exercise 8 — Converting octal mode.** Break down `chmod 754 file` into `rwx` permissions for owner/group/others.

**Exercise 9 — Umask `027`.** If a program creates a file requesting mode `0666` and a directory requesting `0777`, with umask `0027`, what are the resulting basic permissions respectively?

**Exercise 10 — Umask does not add permissions.** If a program requests mode `0600` with umask `0000`, does the new file automatically become `0666`? Why?

**Exercise 11 — ACL mask.** A POSIX ACL has an entry `user:minh:rwx`, but the mask is only `r--`. Can we conclude `minh` can write/execute? Why must we inspect effective permissions?

**Exercise 12 — Windows.** An account belongs to the Administrators group on Windows. Does every process of that account always run with a full administrative privilege token? What is the role of UAC?

**Exercise 13 — Root and MAC.** File mode bits allow the owner to read; a process runs as UID 0, yet a MAC profile blocks reading. Can we conclude root can definitely read the file?

**Exercise 14 — Capabilities.** A service only needs one special networking ability. Why can granting `CAP_SYS_ADMIN` or machine-wide root exceed requirements? What alternative mindset is worth considering?

**Exercise 15 — Setgid directory.** A collaborative team wants new files in a directory to normally carry the project group. How can setgid on the directory help, and why must mode/umask/ACLs still be checked?

**Exercise 16 — Least privilege over time.** An employee needs deployment admin access for 30 minutes. Compare granting standing admin rights with scoped, time-bounded permissions and an approval workflow.

**Exercise 17 — RBAC and ABAC.** The `viewer` role is allowed to read reports, but only reports with the same `tenant_id`. Write a logical expression combining both conditions. What goes wrong if only the role is checked?

**Exercise 18 — Separation of duties.** A high-value payment workflow lets the same person create, modify, and approve a transaction. Why might those actions need to be separated?

**Exercise 19 — File descriptors.** A process successfully opened a secret file, and later the mode was changed so others cannot open it anew. Can we assert the already-open descriptor automatically loses all read capability? Why?

**Exercise 20 — Descriptor inheritance.** A process holds an open administrative socket and spawns an untrusted child process. What is the risk if the handle is inherited uncontrolled? State measures under the contract.

**Exercise 21 — Confused deputy.** An API runs under an account that can read all reports, yet the file-download endpoint only checks "user is logged in." At which layer does the bug occur? What check must be added?

**Exercise 22 — TOCTOU.** Why does `if os.access(path, os.R_OK): open(path)` fail to prove safety by itself when the path can change at runtime? What is the remediation direction?

**Exercise 23 — Service account.** A service reads `config.yaml`, writes to `output/`, and queries a DB read-only. List at least five permissions that **do not need** to be granted to the service.

**Exercise 24 — Container.** A process sees UID 0 inside a container with user namespaces. Does that mean it is unrestricted root on the host? Why must capabilities and mounts be checked?

**Exercise 25 — Sandbox and application.** A service is sandboxed from reading sensitive system files. Yet an endpoint can return tenant B's orders to a tenant A user. Does the sandbox prevent this bug on its own?

**Exercise 26 — DB principal.** A read-only API uses a DB account permitted to `DROP TABLE`. Why is this a PoLP violation even if the endpoint checks application permissions?

**Exercise 27 — Secrets and tokens.** Compare a read-only single-bucket expiring token with a non-expiring full-cloud token for a job that only downloads reports. Which permission dimensions must be considered?

**Exercise 28 — Backup.** A backup account can read all sources, write, and delete the entire backup history. What is the risk? Propose how to separate permissions.

**Exercise 29 — Audit.** List permission events that should be logged and explain why raw passwords/access tokens must not be written to logs. Does auditing automatically block invalid actions?

**Exercise 30 — Complete reasoning.** A config file has mode `600`, yet the service process still receives `PermissionError`. List at least six possible causes or checkpoints, without immediately suggesting `chmod 777`.

**Exercise 31 — Allow/deny tests.** Design at least six test cases for the `report-api` service with config read, source read, output creation, and DB `SELECT` permissions. Both allowed and denied outcomes must be covered.

**Exercise 32 — Revoked role.** A user holds an authenticated session, and then their editor role is revoked. Why is authenticating the session at login insufficient to ensure the user cannot keep editing? How should permission revocation be handled?

**Exercise 33 — Privilege creep.** An employee rotates through three job groups and each time only the new group is added without removing old groups. What are the risks and the remediation process?

**Exercise 34 — Shared resources.** A group-writable directory has multiple editors, each creating their own files. Why can users delete each other's entries, and why does the sticky bit only solve part of the problem?

**Exercise 35 — System modeling.** An application receives images from the Internet, processes them in a worker, writes to object storage, and writes DB metadata. Draw the principals and list least-privilege permissions per component. State at least two risks that still require business-level or concurrency controls.

## 33. Answers and explanations

### Exercise 1 — Authentication and authorization

Successful login is the **authentication** step. Requesting to read someone else's file is an operation requiring **authorization**; denial may stem from missing filesystem permissions or another policy. An **account name** is an identifier, not authentication proof on its own; passwords, keys, or authentication mechanisms provide proof per the protocol.

### Exercise 2 — Access matrix

| Principal | `draft` | `published` |
| --- | --- | --- |
| `writer` | Read/write if needed for editing | Read, no write |
| `reader` | No read/write | Read, no write |

Because the prompt only says `writer` can "edit draft," to complete the table we assume editing includes reading; in a concrete permission model, clarify whether that action requires read. **Do not grant extra permissions** merely because of a role name.

### Exercise 3 — Process identity

The kernel evaluates many operations according to the **process's credentials/security context**, including IDs, groups, tokens, ACLs, MAC, and applicable constraints. The same executable does not imply the same effective permissions. The service can open the config while the other process is denied.

### Exercise 4 — Mode 640

- Owner `lan`: `rw-` (read/write, no execute bit).
- Member of `analysts` other than owner: `r--` (read).
- Others: `---` (no permissions via mode bits).

Standard class application is not an arbitrary union of permission sets: if the caller is the owner, owner permissions are evaluated per rules; extended ACLs/policies can also apply.

### Exercise 5 — Mode 750 on a directory

- Owner: `rwx`, can traverse, list, and modify entries per directory permissions.
- Group: `r-x`, can traverse and list, but **lacks the write bit**, so it cannot create entries under standard mode bits.
- Others: `---`, no traverse permission.

Enforced permissions also depend on ACLs/MAC and other conditions.

### Exercise 6 — Deleting a read-only file

Under the standard Unix model, a user with **write + execute** on the directory containing the entry can unlink the entry even if the file has a read-only mode, absent other constraints. Sticky bit, owner/privilege checks, ACLs, immutable attributes, mount policies, or the filesystem can change the outcome.

### Exercise 7 — Cannot traverse parent directory

**No**, the file cannot be opened via that path under the standard filesystem permission model because path resolution is blocked when traversing `/a`. Having content permission on the target file does not replace search permission on ancestors. An already-opened/transferred descriptor is a different situation.

### Exercise 8 — Mode 754

\[
754_8 \Rightarrow
u=rwx,\quad g=r-x,\quad o=r--.
\]

Digit 7 = 4+2+1; 5 = 4+1; 4 = read.

### Exercise 9 — Umask 027

- File requesting `0666` → `0640`.
- Directory requesting `0777` → `0750`.

This is the mode-bit calculation under standard assumptions; default ACLs or policies may affect it.

### Exercise 10 — Umask 000

**No.** Umask does not add unrequested bits on its own. `0600 & ~0000 = 0600` under the bitwise model.

### Exercise 11 — ACL mask

We cannot conclude `minh` has write/execute permissions. If the mask is only `r--` and the entry is subject to the mask under standard POSIX ACL rules, the **effective** permission of the `rwx` entry is capped at read. Inspect the mask and related ACL entries.

### Exercise 12 — Windows/UAC

**No.** Under appropriate UAC configurations, everyday processes can run with a filtered token; operations requiring high privilege must go through elevation to obtain an appropriate token. Actual permissions also depend on the object's DACL, groups, integrity level, and policies.

### Exercise 13 — Root and MAC

No. MAC can deny read access per policy even if DAC/mode bits allow it or the process has UID 0. The outcome depends on system state, namespaces, capabilities, MAC profiles, and related constraints.

### Exercise 14 — Capabilities

`CAP_SYS_ADMIN` has a broad permission scope, and machine-wide root has many other powers; both can far exceed the specific networking need. Look for the exact relevant capability, or use a **reverse proxy/socket activation/unprivileged port** if it fits the business and deployment model.

### Exercise 15 — Setgid directory

Setgid on a directory can make new entries inherit the **directory's group owner**, keeping project group ownership consistent. It does not automatically add the `w` bit for the group: check the mode requested by the application, umask, default ACLs, and filesystem policies.

### Exercise 16 — Time-bounded privileges

Standing admin rights create a prolonged risk window and make justification hard to verify. **JIT/JEA** access with a 30-minute limit, defined task scope, authentication/approval, and auditing can reduce usage duration and mistake scope. Still, design incident handling for when permissions expire mid-task, and ensure no indirect privileges persist longer than intended.

### Exercise 17 — RBAC combined with ABAC

One condition:

\[
\operatorname{Allow}(u,r)
=\operatorname{HasRole}(u,\text{viewer})
\land \bigl(u.\mathrm{tenantId}=r.\mathrm{tenantId}\bigr).
\]

If only the role is checked, any viewer could be granted access to read another tenant's reports. Tenant ID must be derived from a trusted identity source, not a parameter the caller can freely alter.

### Exercise 18 — Separation of duties

One person creating, modifying, and approving large payments can cause errors or abuse without independent oversight. **Separation of duties** requires critical steps to be approved by different roles or use a two-person control workflow. This is a **workflow-level** privilege constraint, not just filesystem permissions.

### Exercise 19 — Previously opened descriptor

No. An **already-open descriptor** can continue referencing the resource and permit certain operations per the open-time permissions/mode, whereas new opens may be blocked. Revocation is not merely changing the filename's mode; one must account for already-granted descriptors and OS/MAC-specific checks.

### Exercise 20 — Privilege leakage via descriptors

The child process can inherit the administrative handle/socket and perform operations beyond its needs. Close unneeded handles before spawning, use appropriate **close-on-exec/handle inheritance** mechanisms, pass only validated resources, and restrict the child's permissions.

### Exercise 21 — Confused deputy

The OS allows the API process to read files per process permissions, yet the application **lacks authorization linking the requesting subject and the report object**. Verify that the caller is allowed to read `report_id`, map the ID to a valid resource, and restrict the service's broker/scope. Merely checking "logged in" is insufficient.

### Exercise 22 — TOCTOU

Between `os.access` and `open`, the path or effective permissions can change; the stale check result no longer reflects the new operation. Perform the operation and handle errors rather than relying on a separate check; for untrusted paths, use appropriate open APIs/resolution constraints and restrict directory modification permissions.

### Exercise 23 — Unneeded permissions

Some examples:

1. UID 0/root or full administrative rights.
2. Write/modify permissions on `config.yaml` if only reading is needed.
3. Write/delete permissions on the entire source reports directory.
4. Read access to other users' home directories.
5. `DROP TABLE`, `CREATE USER`, or DBA privileges.
6. Permissions to modify devices, kernel modules, or firewall policies.
7. Access to unrelated secrets/cloud accounts.

At the same time, ensure proper traverse permissions on directories and file creation in `output`.

### Exercise 24 — Root in a user namespace

Not by default. UID 0 inside a user namespace can map to another identity outside and be constrained by the namespace's permission/capability sets. Inspect **effective capabilities, mount/host device exposure, syscall limits, security profiles, and user namespace mapping**.

### Exercise 25 — A sandbox does not replace the application

No. A sandbox blocks a layer of OS resource access. If the API has DB permissions to read both tenant A and B without checking the user–order relationship, it can still disclose tenant B's orders to A. **Object/resource authorization at the application or database layer** is required, not just a filesystem sandbox.

### Exercise 26 — Overly broad DB account

`DROP TABLE` is unneeded for a read-only API. If the application has an injection flaw or a component is hijacked, an overly broad DB account can cause far greater damage. Use a DB principal with only **SELECT on required views/tables**, tenant constraints, and appropriate access policies.

### Exercise 27 — Token scope and expiration

A token that only reads one bucket or prefix suffices for the job with a narrower **resource and action** scope. A non-expiring full-cloud token creates risk across **privileges, scope, and time**. Manage ownership, secret storage, rotation, revocation, and logs.

### Exercise 28 — Backup permissions

One account can **destroy both sources and backup history** if overly privileged or compromised. Separate backup reader from backup writer, restrict history deletion, use retention/immutable backups where appropriate, and require separate administrative workflows for restore or permanent deletion.

### Exercise 29 — Audit

Log role changes, ACL changes, privilege elevation, sensitive data access, and important access denials. Never log raw passwords/tokens because logs can be exposed or copied to many systems. **Auditing primarily supports detection/investigation**, and does not automatically block invalid operations without enforcement.

### Exercise 30 — Why can mode 600 still be denied?

At least these hypotheses/checkpoints:

1. The process is **not running under the file's owner UID**.
2. The process has unexpected credentials due to the service manager, container, or elevation method.
3. Missing **traverse** permission on an ancestor directory.
4. The file or path does not exist, changed, or differs from the mount view seen by the process.
5. A MAC profile such as SELinux/AppArmor denies access.
6. Sandbox/mount policies forbid reading the path.
7. OS/user namespace/mapping affects credentials and ownership.
8. The file resides on a filesystem with special policies or permissions.
9. Mode 600 applies to a different file with the same name elsewhere, not the object being opened.

**How to handle:** inspect error logs and process identity, determine the real path, and check parent directory permissions and multi-layer policies. Do not reflexively widen to `chmod 777`.

### Exercise 31 — Allow/deny tests for report-api

A test suite could include:

1. Service successfully reads `config.yaml`.
2. Service **cannot modify** config.
3. Service successfully reads authorized reports.
4. Service cannot delete or overwrite source reports.
5. Service successfully creates files in `output/`.
6. Service cannot create files outside `output/`.
7. DB principal runs valid `SELECT` queries.
8. DB principal cannot run `DROP` or alter roles.
9. New output files have appropriate default permissions.
10. Restarting the service does not broaden permissions or lose sandbox restrictions.

Tests must be run under the **actual identity of the service in a safe test environment** to verify enforcement, not just under an administrator account.

### Exercise 32 — Revoking a role while a session is active

The session may continue authenticating the old identity, yet **editor permissions have changed**. If the application caches roles forever until logout, the user can keep editing despite revocation. A policy for refreshing effective permissions is needed: check authorization on every sensitive operation, use permission versions/appropriately expiring tokens, or explicitly designed revocation and invalidation mechanisms.

### Exercise 33 — Privilege creep

Accounts gradually accumulate permissions from past groups, increasing the impact of credential compromise and creating conflicts of duties. Implement **reviews against current roles, a joiner–mover–leaver process**, remove unneeded groups, and bound temporary permissions with expiration or re-approval.

### Exercise 34 — Group-writable directory

`w+x` on a directory can allow one member to delete/rename another's entry under standard DAC. The sticky bit can restrict **unlink/rename of entries not owned by permitted subjects per rules**, but it does not restrict **reading/modifying file contents**, grant publishing workflows, or preserve history. ACLs, separate directories, or workflows may be needed.

### Exercise 35 — Principals in an image application

One design:

```text
Client user principal
     |
     v
HTTP API (OS user web-api, low privilege)
     |
     v
Parser/worker (sandbox, read input area + write temp area only)
     |
     +--> Storage broker (PutObject token for permitted prefix)
     |
     +--> DB adapter (only required INSERT/SELECT metadata)
```

**Least privileges:**

- Clients may only submit/view images within their own scope.
- API has no OS admin privileges; only receives requests and coordinates.
- Worker handling untrusted data holds no DB secrets or whole-filesystem write access.
- Storage token only writes objects into the appropriate bucket/prefix, not delete all data.
- DB principal has no DB admin privileges and is restricted to required tables/tenants.

**Remaining risks to handle:**

1. Malformed or oversized image files exhausting resources; require validation, CPU/RAM/size limits, and proper sandboxing.
2. Clients forging user/object IDs to access others' images; require object-level authorization checks.
3. Partial failure: object written while DB fails; require compensation workflows, idempotency, and cleanup.
4. Two workers writing the same object name causing overwrites; require unique IDs, versioning/conditional writes, or appropriate transactional mechanisms.

**Exercise conclusion:** a reliable system does not just have one right ACL; it requires **multiple identity boundaries, OS/infrastructure permissions, business authorization checks, and consistency mechanisms** working together.

## 34. Summary checklist: designing and reviewing least privilege

Before deploying a program or granting permissions to a user, check sequentially:

1. **Who is the real subject?** End user, service account, OS process, DB principal, or cloud token?
2. **Are effective credentials correct?** Do they differ from the display identity or account name in docs?
3. **What are the actual resources needed?** Files, directories, sockets, database tables, buckets, secrets, or devices?
4. **What are the minimal operations?** Read, write, execute, create, delete, change ownership, or admin?
5. **Do ancestor directories have proper traverse permissions?** Was directory `x` confused with file execute?
6. **Are mode bits and owner/group right?** Have `r/w/x` for each class been checked under file/directory semantics?
7. **Do ACLs/default ACLs/umask interact?** Do newly generated files get expected permissions?
8. **Is there additional MAC or sandboxing?** Can SELinux/AppArmor, seccomp, namespaces, mounts, and other policies restrict access?
9. **Are admin/root rights truly necessary?** Can they move to a lower-privilege principal or smaller operation?
10. **Can a capability/broker replace system-wide privilege?** Does the broker validate request scope?
11. **Are file descriptors/handles being inherited?** Could granted rights persist beyond path checks?
12. **Is there TOCTOU risk?** Can filenames, symlinks, roles, or state change between check and use?
13. **Is the authenticated user allowed to act on that exact object?** Are tenant/owner and resource state checked?
14. **Are roles and attributes narrow enough?** Does RBAC need ABAC conditions or tenant constraints?
15. **Is there a conflict of duties?** Must creators and approvers of sensitive actions be separated?
16. **Do permissions expire?** Is there a temporary grant, approval, expiration, and revocation workflow?
17. **What permissions does the process receiving untrusted input hold?** If exploited, what is the blast radius?
18. **Do DB/cloud tokens have proper scope?** Low OS privilege cannot compensate for a full-privilege infrastructure token.
19. **Does the application handle permission errors properly?** Without switching to an admin account or opening modes too broadly.
20. **Were both allow and deny tested?** Tested using the actual credentials and runtime environment of the granted principal.
21. **Was permission revocation tested?** Do sessions, tokens, and policy caches update per contract?
22. **Was restart behavior tested?** Do the service manager, container, mounts, and ACLs retain the expected config?
23. **Are auditable activities logged?** Without putting secrets or unnecessary data into logs.
24. **Is the recovery path protected?** Are backups, delete permissions, encryption keys, and restore separated?
25. **Is there a permission review schedule?** Role changes, unused accounts, and temporary privileges must be addressed.
26. **Are assumptions and limits documented?** Are permissions across OS, DB, API, network, and cloud layers described?

### Mechanism reference table

| Mechanism | What it helps control | Limitations to remember |
| --- | --- | --- |
| UID/GID and process credentials | Execution identity in Unix-like systems | Does not automatically describe app user/tenant |
| Unix mode bits | Owner/group/others permissions for files/directories | Simple; ACL/MAC and path permissions still apply |
| Umask | Reduces default permissions on new objects | Never adds permissions; depends on requested mode |
| POSIX ACL | Fine-grained permissions per user/group | Mask and effective permissions must be checked |
| Windows token/DACL | Access checks by SID, groups, and access rights | UAC, integrity, inheritance, and policies affect outcome |
| Linux capabilities | Decomposes certain special privileges | Some capabilities are very broad; does not replace MAC |
| SELinux/AppArmor/sandbox | Constrains processes even when DAC permits | Does not replace business authorization checks |
| Container isolation | Limits process view/permissions/resources | Typically shares host kernel; config can be too broad |
| RBAC | Permissions tied to roles | May need object/tenant conditions |
| ABAC | Permissions by attributes and context | Complex policies require testing and trusted data |
| JIT/JEA and SoD | Reduces permissions over time and workflow | Requires approval, revocation, and auditing management |
| Idempotency/transactions | Preserves operation consistency under retry/concurrency | Does not grant or check user permissions by itself |

### A final thought experiment

Suppose an application encounters an error:

```text
PermissionError: cannot write /srv/app/output/report.csv
```

Instead of immediately running the program as root or setting `chmod 777`, analyze:

1. **Under what identity is the process running?**
2. **Is the target to write a file or the parent directory?** If the file does not exist yet, where is entry-creation permission needed?
3. **Do ancestor directories allow traversal?**
4. **Are there other ACLs, ownerships, read-only mounts, or MAC policies on the filesystem?**
5. **Does the app truly need to modify an old file, or just create a new one in a permitted directory?**
6. **What is the smallest permission needed to fix the exact error without opening paths to other resources?**

This is how to apply the principle of least privilege as **a reasoning method**, rather than merely as a list of commands.

### Final summary

**Users, groups, processes, and tokens** are the identities/credentials that the operating system and service layers use to identify subjects. **Access permissions** describe which subject may perform which operation on which resource; enforcement mechanisms can span from **mode bits, ACLs, kernel, MAC, and sandboxes** to **RBAC/ABAC, database permissions, and cloud tokens**.

The **principle of least privilege** requires narrowing permissions by **subject, resource, action, and time**, while verifying correctness at the boundary where behavior is actually executed. Least privilege cannot replace data validation, synchronization, or business correctness; rather, they work together so that a bug at one layer **does not automatically open permissions or corrupt data across all remaining layers**. With clear permission tables, both allow/deny tests, auditing mechanisms, and revocation workflows, a system becomes easier to protect, easier to operate, and more reliable.
