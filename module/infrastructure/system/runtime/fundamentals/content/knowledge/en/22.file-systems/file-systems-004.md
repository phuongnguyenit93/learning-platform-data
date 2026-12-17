# Access Permissions, Ownership, and Permission-Denied Errors

File systems do not merely store file and directory contents. They also govern **who is allowed to read, write, execute, list, or modify each resource**. When a program opens a file or creates a directory, the operating system typically checks the identity and permissions of the calling process.

Three concepts must be distinguished:

- **Owner:** the user or principal associated with the resource in the file system metadata.
- **Permissions:** the set of operations allowed or denied for a principal or group of principals.
- **Effective identity:** the identity and privilege set the operating system evaluates when checking a specific operation of a process.

A file can be owned by user A yet readable by group B; a directory can allow creating new files even if the user lacks write permission to a specific child file; a process can have permission to read a file yet lack permission to traverse a directory along the path. Therefore, permission errors must be analyzed across the entire path and execution context.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Language-Independent Runtimes**. Runtime here refers to the runtime of programs and software in general, not specific to one language. File system permissions are enforced primarily by the operating system and file system; runtimes, I/O libraries, and applications receive the result, translate errors, or apply additional policies of their own.

## 1. Why do file systems need access permissions?

A system has many users, processes, and services sharing resources. If every process could read, write, or delete any file, a bug in one program could corrupt another program's data, and private data could be exposed.

Access permissions help:

- Restrict who can read contents.
- Control who can modify or delete files.
- Control who can create, rename, or list entries in a directory.
- Restrict execution of programs or scripts.
- Intentionally share data among users, groups, or services.
- Support privilege separation between system components.
- Limit blast radius when a process fails or is compromised.

Permissions are part of the security contract between processes, the operating system, and resources. A program can request an operation, but the operating system decides whether to allow it based on active policies.

## 2. Owner, group, and other principals

On many file systems, a resource carries owner and owning-group information. Some systems also support ACLs (Access Control Lists) to assign permissions to multiple specific users or groups.

Conceptually:

- **Owner:** the principal that owns the resource.
- **Group:** the group associated with the resource.
- **Other/everyone:** the remaining principals according to the system's classification.
- **ACL entry:** an entry specifying permissions for a particular user, group, or principal.
- **Security token/credentials:** the set of identities, group memberships, and privileges of the process/thread at check time.

~~~mermaid
flowchart TD
    P["Process requests I/O"]
    I["Effective identity and credentials"]
    R["Resource metadata and ACLs"]
    C["Access check"]
    A["Allow operation"]
    D["Deny operation"]
    P --> I
    I --> C
    R --> C
    C --> A
    C --> D
~~~

The owner is not necessarily the most recent creator of the file, the party currently holding the file open, or the user running the program. Ownership can be transferred, created by a service account, inherited from a directory, or restored from backup.

## 3. Login identity vs. effective identity

A logged-in user can start a process, yet the process does not always perform operations with a single simple identity. The operating system may use effective user ID, group ID, supplementary groups, access tokens, impersonation, or capabilities to decide permissions.

On POSIX systems, several concepts must be distinguished:

- **Real user ID (RUID):** typically reflects the user who started the process.
- **Effective user ID (EUID):** the identity typically used in many access checks.
- **Saved set-user-ID:** supports certain programs switching between an effective identity and a saved identity.
- **Real/effective group ID:** similar roles at the group level.
- **Supplementary groups:** additional groups of which the process is a member.

On Windows, access checks typically rely on the **access token** of a thread or process. A token can contain a user SID, group SIDs, privileges, and other security attributes. A thread can impersonate another identity in certain scenarios, such as a service accessing resources on behalf of a client.

Therefore, the right question when encountering an error is not just "Which user am I logged in as?" but also "Which credentials is the thread/process using when calling this API?"

## 4. POSIX-style permissions: owner, group, and other

A common model on POSIX uses three principal classes: owner, group, and other. Each class can have read (r), write (w), and execute/search (x) permissions.

Example permission line:

~~~text
-rw-r-----  1 alice  finance  2048  report.txt
~~~

Generally read as:

- This is a regular file.
- Owner alice has read and write permissions.
- Group finance has read permission.
- Other has no read, write, or execute permissions.
- Size and timestamp are other metadata, not permissions.

For directories, the meaning of x differs from regular files: x usually grants search/traverse access on the directory. Thus, directory permissions cannot be read identically to file permissions.

### 4.1. Numeric representation

The three bits r, w, x can be represented by the values 4, 2, 1. Summing the values forms one octal digit per class:

| Permission | Value |
| --- | ---: |
| read (r) | 4 |
| write (w) | 2 |
| execute/search (x) | 1 |
| No permission | 0 |

Examples:

- 7 = 4 + 2 + 1 = rwx.
- 6 = 4 + 2 = rw-.
- 5 = 4 + 1 = r-x.
- 4 = r--.

Mode 640 means owner rw-, group r--, other --- for a regular file. This is mode bit representation; additional ACLs can make the access check outcome more complex.

## 5. Read, write, and execute on files

For regular files, basic permissions are generally understood as:

- **Read:** read the file's contents.
- **Write:** modify content or truncate the file per API.
- **Execute:** request the system to execute the file as a program, if format and policy allow.

Execute permission does not guarantee the file can run. The contents must have a valid executable format, suitable interpreter, or supported loader mechanism. Mount options, security policies, CPU architecture, and dependency permissions can also affect execution.

Conversely, a script may be readable without having the execute bit; a program may have the execute bit without the caller having read permission depending on certain execution mechanisms or file system policies. Actual checks depend on the operating system and file type.

## 6. Directory permissions have distinct semantics

A directory is a structure mapping names to entries. Directory permissions control the ability to look up and modify entries inside it.

On POSIX, the common understanding is:

- **Read (r):** list entry names in the directory.
- **Write (w):** add, delete, or rename entries, typically requiring execute/search as well.
- **Execute (x):** search/traverse, meaning looking up entries by name or passing through the directory in a path.

For example, a user may know the exact file name and have read permission on the file, yet still be unable to open it if a parent directory lacks search permission.

~~~mermaid
flowchart TD
    A["/srv"]
    B["/srv/team"]
    C["/srv/team/report.txt"]
    A --> B
    B --> C
    U["Process needs to open report.txt"]
    U -->|"must traverse/search"| A
    U -->|"must traverse/search"| B
    U -->|"check file permissions"| C
~~~

To access a file through a path, the system typically requires search permission on component directories and appropriate permissions on the target file. A parent directory missing x can cause the operation to fail even if the final file's mode permits reading.

### 6.1. Deleting a file requires permission on the directory

A common misconception is that write permission on a file is required to delete it. On POSIX, deleting or renaming an entry primarily depends on permissions on the directory containing the entry, along with additional rules such as the sticky bit and file system policies.

This means a user may lack write permission to a file's content yet still be able to delete its entry if the directory permits it and no policy blocks it. Conversely, having write permission on a file does not allow deleting or renaming it if the directory disallows entry changes.

## 7. Creating new files and umask

When creating a file or directory, programs usually supply a desired mode. **Umask** masks out certain permission bits from the requested mode before the new resource is created.

Conceptual POSIX example:

~~~bash
umask 027
# Create a file with requested mode 666:
# bits removed by umask, typical result is 640.
# Create a directory with requested mode 777:
# typical result is 750.
~~~

Conceptually:

~~~text
effective_mode = requested_mode AND NOT umask
~~~

This is the basic bit model. Default ACLs on the directory, file system rules, and file creation APIs can influence the final result.

Umask does not modify permissions of existing files. It affects the initial permissions of newly created resources within the process carrying that umask.

## 8. Set-group-ID and sticky bit on directories

Beyond the three rwx groups, POSIX modes have special bits:

- **setuid:** has semantics related to effective user identity when executing a file on systems that support it; details depend on OS, file system, and mount policy.
- **setgid:** on a directory, new files may inherit the directory's group instead of the process's default group; subdirectories may also inherit the bit per system rules.
- **sticky bit:** on shared directories, restricts who can delete or rename entries, typically allowing only the entry owner, directory owner, or appropriate privileges.

For example, a shared temporary directory often has mode 1777: any user can create entries, while the sticky bit restricts deleting another user's entries.

Do not treat special bits as a general-purpose way to grant permissions. They alter specific rules and must be evaluated alongside owner, group, ACLs, and system policies.

## 9. ACLs: finer-grained permissions than mode bits

Mode bits only have three classes: owner/group/other. An **Access Control List (ACL)** lets you describe more entries, such as granting read permission to user A, read/write to group B, and restricting another principal per platform semantics.

An extended POSIX ACL might contain entries like:

~~~text
user::rw-
user:alice:r--
group::r--
group:finance:rw-
mask::rw-
other::---
~~~

This illustrates an ACL format; interpreting effective permissions must consider both the ACL mask and relevant entries. The ACL mask can cap the effective permissions of named user, named group, and owning group entries.

ACLs are useful when sharing files with multiple groups or users without changing primary owner/group. However, ACLs also complicate diagnostics because mode bits shown in ls may reflect the mask rather than the full ACL meaning.

## 10. Default ACLs and inherited permissions

A directory can have a **default ACL** specifying the initial ACL of new entries created inside it. This helps new files automatically receive appropriate sharing permissions for a project team.

Distinguish between:

- **Access ACL:** permissions currently applied to the resource itself.
- **Default ACL:** ACL template used when creating child resources inside the directory.
- **Inheritance on Windows:** ACEs can be marked to inherit down to files or subdirectories according to DACL rules.

Inheritance does not mean every permission of a parent directory is always copied verbatim. Requested mode, umask, default ACL, inheritance flags, and creation operations can all affect the outcome.

When a file has unexpected permissions, check both current permissions and the inheritance mechanism at creation time.

## 11. Windows security descriptors, access tokens, and DACLs

On Windows, access permissions are typically described by an object's **security descriptor**. A key component is the **DACL (Discretionary Access Control List)**, containing ACEs (Access Control Entries) that allow or deny specific rights for user/group SIDs.

Access checks generally compare the requested operation against the thread/process access token and the object's DACL:

~~~mermaid
flowchart TD
    T["Thread / process access token"]
    S["User SID, group SIDs, privileges"]
    O["Object security descriptor"]
    D["DACL and ACEs"]
    C["Windows access check"]
    A["Granted access mask"]
    X["Access denied"]
    T --> S --> C
    O --> D --> C
    C --> A
    C --> X
~~~

A DACL can contain allow ACEs and deny ACEs; the order and evaluation rules of ACEs matter. Do not assume that seeing an allow entry guarantees the operation is permitted. Deny ACEs, group memberships, inherited ACEs, requested access masks, privileges, and other policies can all influence the result.

Windows also has an object owner, yet ownership does not equal full read/write access to content. The owner typically holds certain rights to manage the security descriptor per system rules; content access rights must still be evaluated separately.

## 12. Ownership does not equal full control

The owner can typically modify certain metadata or permission policies, but do not assume the owner can always perform every operation on every system.

Examples:

- A file owner may change mode or ACL if policy allows.
- The owner may be unable to write content if mode/DACL does not grant write permission.
- The file may reside on a read-only file system.
- A MAC policy may deny access even when DAC permissions allow it.
- The file may be locked by a sharing mechanism or subject to another policy.
- Certain attributes may only be changeable by an administrator or appropriate capability.

Ownership is part of the access control model, not a guarantee that every operation will succeed.

## 13. Effective permissions and multiple check layers

An I/O operation may have to pass multiple check layers:

1. Effective identity of the process/thread.
2. Owner, group, mode bits, or ACLs of the resource.
3. Search/traverse permissions on every directory in the path.
4. Handle permissions or access mask granted upon opening.
5. File system mount options and read-only state.
6. Mandatory access control or additional security policies.
7. Container namespace, sandbox, or runtime environment policies.
8. Specific rules of a network file system or storage service.

~~~mermaid
flowchart TD
    R["I/O request"]
    I["Identity / token"]
    P["Path traversal"]
    A["DAC: mode / ACL / DACL"]
    M["MAC / sandbox / mount policy"]
    H["Handle access and resource state"]
    G["Allow or return error"]
    R --> I --> P --> A --> M --> H --> G
~~~

The diagram depicts layers that may be involved; it does not assert every OS executes them in this exact linear order. Some checks are combined or performed at different times.

## 14. Mandatory access control and additional policies

**Discretionary access control (DAC)** typically allows the owner or an authorized principal to change access permissions. **Mandatory access control (MAC)** enforces policies controlled by the system or administrator, which can restrict access even when normal mode bits or ACLs allow it.

Examples:

- SELinux or AppArmor on some Linux systems.
- Windows integrity levels, restricted tokens, or other security policies.
- Application sandbox profiles.
- Container runtime or deployment platform policies.
- Storage service or network share policies.

If chmod or fixing ACLs leaves the error intact, inspect logs and policies of additional security layers. Do not disable MAC or sandboxing merely to make an operation work; first identify which policy is denying access and adjust permissions to the minimum required.

## 15. File permissions vs. open handle permissions

Distinguish permissions checked when opening a resource from permissions held by an already granted handle.

On many systems, the open operation performs an access check and creates a descriptor/handle with specific rights. Subsequent operations use that handle according to the granted rights and state, without necessarily rechecking all mode bits or DACLs the same way as at open time.

This has several consequences:

- Changing mode or ACLs after a file is opened does not necessarily revoke permissions on all existing handles immediately.
- A handle opened read-only does not automatically become writable if file mode is widened.
- Closing and reopening can produce a different access check outcome.
- Exact behavior depends on OS, object type, file system, and API.

Therefore, changing permissions is not always an immediate revocation of all granted access. If active access needs to be revoked, understand the semantics of handles, processes, and the corresponding session/connection management mechanisms.

## 16. Access permissions and permission-denied errors

An operation can fail for many reasons. Operating systems and APIs use different error codes, but common categories include:

- **Permission denied / access denied:** the current identity lacks necessary rights or a policy denies access.
- **Read-only filesystem/device:** the resource or mount does not permit writing.
- **Not found:** the name or a path component does not exist, or the system intentionally avoids revealing existence.
- **Not a directory:** a path component needs to be a directory but is not.
- **Too many open files/handles:** the process or system hit a resource limit.
- **Sharing violation / file in use:** conflicting sharing modes or locks, not necessarily permissions.
- **Operation not permitted:** the operation is prohibited by specific privileges/rules; on POSIX this often differs from EACCES.

Do not lump everything into "insufficient permissions." Preserve the original error code and API context to distinguish permissions, paths, resource limits, locks, and device state.

## 17. EACCES, EPERM, and common POSIX errors

On POSIX, common errors include:

- **EACCES:** access permission denied, such as lacking file read permission or directory search permission.
- **EPERM:** operation not permitted under specific privileges or rules, such as changing attributes the process lacks authority for.
- **EROFS:** file system is mounted read-only.
- **ENOENT:** path or a component not found.
- **ENOTDIR:** a path component is not a directory as required.
- **EMFILE:** process has reached the file descriptor limit.
- **ENFILE:** system has reached the file table limit.
- **EBUSY:** resource is busy or cannot perform the operation in its current state.

Error codes and conditions depend on syscalls, file systems, and the OS. Some systems may return different errors or intentionally return a generic error to avoid leaking information about resources.

## 18. Access denied on Windows is not always DACL

Windows has multiple access-related error codes. Access denied can stem from DACL, access token, privilege, integrity level, sharing mode, security policy, or resource state.

Distinguish:

- Read/write access requested when opening the handle.
- Share mode determining what other concurrent access types are allowed.
- A file currently opened by another process with an incompatible sharing mode can cause a sharing violation.
- UAC/elevation affects tokens and effective privileges.
- Inherited ACLs or deny ACEs can produce unexpected results.
- Antivirus, endpoint protection, or system policies can block operations.

A file opened exclusively can trigger a sharing violation even when the ACL allows the user to read/write. Changing the ACL will not resolve a share-mode conflict.

## 19. TOCTOU: permissions or targets can change between check and use

**Time-of-check to time-of-use (TOCTOU)** occurs when a program checks a condition and uses the resource later, while the resource state or path changed between the two moments.

Example:

1. The program checks that a path points to an allowed file.
2. Another process swaps a symlink or directory entry.
3. The program opens the path afterward.
4. The opened resource may differ from the checked resource.

~~~mermaid
sequenceDiagram
    participant A as Process A
    participant F as Filesystem namespace
    participant B as Process B
    A->>F: Check path and permissions
    F-->>A: File X is valid
    B->>F: Swap entry or symlink
    A->>F: Open path
    F-->>A: May open File Y
    Note over A,B: Check and use no longer apply to the same object
~~~

Mitigation approaches:

- Use APIs that open the resource first and inspect the opened handle whenever possible.
- Use operations relative to a directory handle to restrict path traversal.
- Avoid checking a path then opening it in two separate steps inside directories modifiable by untrusted users.
- Use exclusive create or flags preventing symlink following where appropriate and supported.
- Keep write permissions on sensitive directories minimal.
- Do not trust normalized paths if the namespace can change.

## 20. Permissions on network file systems and storage services

When files reside on NFS, SMB, or storage services, access checks can involve both client and server.

Key factors:

- User/group ID mapping between client and server.
- Credentials or tickets sent to the server.
- Server ACLs and share permissions.
- Mount options and metadata/permission caching.
- Identity mapping in a domain or directory service.
- Permissions of the service account running the application.
- Bucket/object policies or storage API access policies.

A file may be readable on one machine yet denied on another due to different ID mappings or credentials. Permissions visible on the client do not necessarily reflect the full final policy on the server.

When investigating, check identities on both client and server, mount/share permissions, effective ACLs, and storage-side logs.

## 21. Permissions in containers and namespaces

Containers typically share the host kernel but can have separate user namespaces, mount namespaces, capability sets, and file system mappings. UIDs/GIDs seen inside a container may map to different IDs on the host.

Therefore:

- A user with UID 1000 inside a container is not necessarily UID 1000 on the host.
- Bind mounts preserve permissions and ownership of the source file system according to relevant mappings and policies.
- Root inside a container does not automatically have all privileges on the host.
- Dropped capabilities can cause administrative operations to fail.
- Read-only mounts can block writes even if file modes permit them.
- Container security profiles can deny syscalls or resource access.

If a process inside a container encounters EACCES, inspect effective UID/GID, supplementary groups, namespace mappings, host ownership, mount flags, and security profiles. Broadly changing chmod on the host can introduce risks without fixing the root cause.

## 22. Step-by-step diagnosis of permission errors

When an I/O operation returns access denied, gather evidence before changing permissions.

1. **Identify the failing operation:** open, read, write, create, rename, delete, execute, or metadata update.
2. **Preserve the exact error code:** EACCES, EPERM, EROFS, sharing violation, or equivalent.
3. **Identify effective identity:** UID/GID/groups or thread/process access token.
4. **Inspect the full path:** search/traverse permissions of each parent directory and permissions on the target object.
5. **Inspect owner/group/mode:** determine which permission class applies to the caller.
6. **Inspect ACLs:** named entries, masks, inherited entries, or deny ACEs.
7. **Inspect handles:** rights requested at open, closed state, and share mode.
8. **Inspect other policies:** read-only mounts, MAC, sandboxes, containers, and network shares.
9. **Check for races:** was the path altered between check and use?
10. **Retry with identified least-privilege rights:** do not grant broad permissions just to hide the error.

### 22.1. Observation tools on Linux/POSIX

~~~bash
# Identity and groups of the current process
id

# Permissions and owner of a file
ls -l /srv/team/report.txt

# Inspect each path component (if available)
namei -l /srv/team/report.txt

# Resource ACLs
getfacl /srv/team/report.txt

# Basic metadata
stat /srv/team/report.txt
~~~

Tools may not be installed or may have different options across POSIX systems. For other processes, inspect the credentials of that specific process rather than just running id in the current shell.

### 22.2. Observation tools on Windows

~~~text
whoami /all
icacls C:\data\report.txt
~~~

Administrative tools or Process Explorer can be used to inspect tokens, handles, and access states when needed. Distinguish NTFS permissions from SMB share permissions; access via a network share may be subject to both layers.

## 23. Fixing permissions by least privilege

Once the cause is identified, modify only the necessary permissions.

POSIX examples:

~~~bash
# Owner read/write only, group read-only, other no access
chmod 640 report.txt

# Change owner and group with appropriate administrative rights
chown alice:finance report.txt

# Grant read permission to a specific user via ACL
setfacl -m u:bob:r-- report.txt
~~~

Windows example:

~~~text
icacls C:\data\report.txt /grant DOMAIN\User:(R)
~~~

These are illustrative examples; syntax, required privileges, and semantics depend on OS, shell, file system, and policy. Before applying bulk changes, verify path scope, inheritance, and impact on child files.

Avoid overly broad fixes like granting write access to everyone or opening permissions across an entire directory tree. Doing so can expose data or allow modifying/deleting unintended resources.

## 24. Why don't chmod or running as administrator always solve it?

If chmod granted permissions yet the operation still fails, the cause may lie in:

- Missing search permission on a parent directory.
- ACL mask capping effective permissions.
- Deny or inherited entries in the ACL.
- File system mounted read-only.
- Denial by MAC policy or sandbox.
- Container UID/GID mapping mismatch.
- Denial by network share or server policy.
- File held under an incompatible share mode/lock.
- Previously opened handle with a different access mask.
- Path altered due to TOCTOU.
- Operation requiring a capability/privilege distinct from standard read/write permissions.

Running as administrator/root can alter access checks, but it is not a design solution. Elevated privileges widen the impact of bugs and can obscure the service's actual identity or policy requirements.

## 25. Logging and observing permission failures

Useful logs should record enough context for investigation while avoiding leaking sensitive data.

Log:

- Operation: open/read/write/rename/delete/execute.
- Resource path or resource ID filtered per policy.
- Process/service identity and relevant user context.
- Original error code and failing API.
- Timestamp, request ID, and correlation ID.
- Mount, share, or container context if relevant.
- Resource handle state or operation stage if available.
- Policy decision/logs from MAC or storage servers when permitted.

Do not log only "permission denied" while omitting error code, path, or operation. Nor should you log access tokens, credentials, secrets, or file contents.

## 26. Common mistakes to avoid

**"The owner always has full control."** No. The owner can manage certain metadata, but content read/write rights still depend on modes, ACLs, and other policies.

**"Having file read permission means you can open the file."** No. Search/traverse permissions on directories along the path are also required, and additional policies may apply.

**"You need write permission on a file to delete it."** Not necessarily. On POSIX, entry modification permissions generally reside on the containing directory, alongside the sticky bit and additional policies.

**"chmod is enough to fix any access denied error."** No. ACLs, MAC, mounts, containers, share modes, and effective identity can also deny access.

**"Root or administrator always bypasses every policy."** No. Capabilities, MAC, protected resources, remote servers, and custom policies can still restrict operations.

**"File permissions are rechecked identically on every read/write."** No. Open-time access checks and existing handle rights have distinct semantics; changing an ACL does not necessarily revoke all issued handles.

**"Access denied means the file does not exist."** No. These are distinct error classes, though some systems may mask existence by returning a generic error.

**"Read-only and permission denied are the same."** No. A file system or mount can be read-only even when mode bits permit writing.

**"A sharing violation is an ACL error."** Not necessarily. It can be caused by incompatible sharing modes or locks.

**"Running the program with elevated privileges is the right fix."** No. Identify the principal and minimum permissions the operation actually requires.

## 27. Key takeaways

**Owner** identifies the principal owning the resource. **Permissions** describe allowed operations. **Effective identity** is the identity and credentials the operating system evaluates during access checks.

When dealing with file system permissions, remember:

1. **Identify the right principal:** logged-in user, effective UID/GID, supplementary groups, or Windows access token can differ.
2. **Read the right permission model:** POSIX mode bits/ACLs and Windows DACL/ACEs have distinct semantics.
3. **Check the entire path:** directory search/traverse is as critical as target file permissions.
4. **Understand ownership and handles:** owners do not automatically have full rights; open handles have their own access rights and lifetimes.
5. **Distinguish errors:** permission denied, operation not permitted, read-only file system, not found, and sharing violation are not synonymous.
6. **Check additional policies:** MAC, sandboxes, containers, network shares, and mount options can apply.
7. **Fix using least privilege:** grant only needed rights, to the right principal, within the right scope.
8. **Avoid TOCTOU:** prefer operating on open handles and appropriate protocols when paths can change.

Access permissions and ownership are part of the resource protection mechanisms operating systems provide to programs. Understanding them helps runtimes and applications distinguish I/O errors, avoid overly broad permissions, and manage files/directories safely in software generally, independent of programming language.
