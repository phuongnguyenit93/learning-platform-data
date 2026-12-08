# User Identities, Groups, and Process Credentials

The operating system needs to know under which identity a process is acting in order to decide whether the process may read a file, write to a directory, send a signal to another process, or use a protected resource. On Linux and Unix-like systems, this identity is represented by the user ID (UID), group ID (GID), supplementary groups list, and credentials attached to the process. On Windows, the corresponding mechanism relies on an access token containing a SID, group SIDs, and privileges.

These values are typically established when a user logs in or when a service is launched. They are inherited when creating child processes and can change under certain conditions when a program calls `execve()`, `setuid()`, or related APIs. Consequently, two processes running the same executable file can still have different permissions.

One point must be distinguished from the outset: **user authentication verifies who is logging in; process credentials are the operating system data used to check permissions when a process performs operations**. A program cannot prove that a user entered the right password simply by calling `getuid()`. A UID indicates the identity the kernel associates with the process at that moment.

## 1. Process Identity and Credentials

In an operating system, a process must answer three questions:

1. Which user does the process represent?
2. Which groups does the process belong to?
3. What special privileges does the process hold beyond ordinary file ownership permissions?

On Linux, the kernel stores credential information in an internal structure attached to the task. Important fields include:

- Real UID/GID.
- Effective UID/GID.
- Saved set-user-ID and saved set-group-ID.
- Filesystem UID/GID.
- Supplementary groups.
- Linux capabilities and several related security flags.

This information participates in resource access decisions alongside mode bits, ACLs, capabilities, user namespaces, and other access control mechanisms.

### Credentials Are Not Login Secrets

A username like `alice`, a UID like `1001`, a password, a login session token, and process credentials are distinct concepts.

| Concept | Role |
|---|---|
| Username | Human-readable name used to look up accounts via the user/NSS database. |
| UID | Numeric identifier of a user within a user namespace. |
| GID | Numeric identifier of a group within a user namespace. |
| Password/hash or authentication credential | Used during the authentication workflow; not checked every time a file is opened. |
| Process credentials | Identity and privileges used by the kernel when a process operates on resources. |
| Capability | Special privilege subdividing certain powers traditionally tied to root. |

The kernel typically checks numeric IDs and object permissions. It does not re-prompt for a password every time a process opens a file.

## 2. User ID and Group ID

UID identifies a user; GID identifies a group. Files on a filesystem typically store numeric UIDs/GIDs as the owner and group owner.

Example:

~~~bash
ls -ln report.txt
~~~

The output might show:

~~~text
-rw-r----- 1 1001 2000 8192 Nov 29 10:00 report.txt
~~~

In this example, the file has owner UID `1001` and group GID `2000`; the owner has read/write permissions, the group has read permission, and other users have no permissions in the mode bits.

The `ls -l` command normally resolves numeric IDs into names for display. If an account name changes or the user database lacks a matching entry, the file's numeric UID/GID still persists.

### Primary User and Group

A user typically has:

- A unique UID within the administrative scope.
- A primary group declared in account information.
- Potential membership in multiple supplementary groups.

The primary GID is usually recorded in account information. When creating a login session, programs such as `login`, the PAM stack, or a service manager configure the appropriate group credentials.

### Supplementary Groups

A process can belong to multiple groups in addition to its effective GID. This list is called **supplementary groups**.

For example, user `alice` might have:

~~~text
uid=1001(alice) gid=1001(alice) groups=1001(alice),27(sudo),44(video),120(dev)
~~~

If a file belongs to group `video`, the user can access the file via supplementary group membership even though the user's primary GID is `alice`.

The kernel checks the file's group owner against the effective/filesystem group identity and supplementary groups list according to access rules. ACLs can add entries for specific users or groups.

## 3. Real, Effective, and Saved IDs

A Linux process has multiple UIDs/GIDs because a program may need to temporarily raise or drop privileges while running.

### Real UID/GID

Real UID/GID typically reflect the user/group that launched the process or the original identity the process represents. They are used in certain checks involving process relationships, signals, and resources; not every file operation uses the real ID.

### Effective UID/GID

Effective UID/GID is the identity normally used in permission checks. For example, a program with effective UID `0` typically has broader access than a program running with a regular UID, subject to capabilities, namespaces, and security policies.

### Saved Set-User-ID and Saved Set-Group-ID

Saved IDs store an effective identity that can be restored in certain situations. They are useful for programs that must temporarily drop privileges and later restore a legitimately granted privilege.

For example, a set-user-ID program might have:

~~~text
real UID = 1001
effective UID = 0
saved set-user-ID = 0
~~~

The program can temporarily switch effective UID to `1001` and later restore it to `0` if privilege rules permit and the saved ID remains `0`.

### Filesystem UID/GID

Linux also has filesystem UID/GID (`fsuid`/`fsgid`) used in certain filesystem permission checks. They normally stay synchronized with effective UID/GID and matter only in special cases, such as services needing to keep an effective identity for other purposes while changing the identity used for filesystem access.

Normal applications should not arbitrarily call `setfsuid()` or `setfsgid()` without a very specific need. Those APIs have Linux-specific history and semantics.

### Summary Table

| ID | Primary purpose |
|---|---|
| Real UID/GID | Real identity of the process; participates in certain process and permission checks. |
| Effective UID/GID | Effective identity typically used during permission checks. |
| Saved set-user-ID/set-group-ID | Stores an effective ID so privileges can be toggled within permitted limits. |
| Filesystem UID/GID | Identity used for certain filesystem permission checks on Linux. |
| Supplementary groups | Additional groups evaluated during group permission checks. |

## 4. How the System Uses Credentials When Accessing Files

When a process opens a file, the kernel performs several steps:

1. Resolve the path through directories.
2. Check search/execute permission on each directory traversed.
3. Identify the final object.
4. Check object type, access permissions, and relevant policies.
5. Return a file descriptor if the operation is permitted.

With traditional mode bits, file permissions have three classes:

- Owner: permissions for the user owning the file.
- Group: permissions for the group owning the file.
- Other: permissions for remaining users.

Common permission bits:

| Bit | File | Directory |
|---|---|---|
| r | Read content | List entry names in the directory. |
| w | Modify content | Create, delete, or rename entries, if other conditions permit. |
| x | Execute file | Search/traverse the directory. |

Directory permissions are crucial. Having read permission on a file is insufficient if the process lacks traverse permission on a parent directory. Conversely, write permission on a directory can allow deleting or replacing a directory entry even if the process lacks write permission on the file's contents.

### Permission Check Example

Suppose:

~~~text
-rw-r----- 1 alice dev 4096 report.txt
~~~

If a process has `alice`'s filesystem UID, it matches the owner class and can read/write the file per the mode bits. If a process has a different UID yet its effective GID or supplementary groups contain `dev`'s GID, it has read permission. Users belonging to neither class have no read permission under the mode bits.

If ACLs are enabled, the final decision also depends on ACL entries and the ACL mask. Do not inspect only the three mode-bit groups to draw conclusions when the filesystem uses ACLs.

### Root and Capabilities

On traditional systems, UID `0` had special power. In modern Linux, part of root's privileges is represented via capabilities. Examples:

- `CAP_DAC_OVERRIDE`: bypass many traditional file access permission checks.
- `CAP_DAC_READ_SEARCH`: bypass certain file read and directory search checks.
- `CAP_CHOWN`: change file owner/group within allowed scope.
- `CAP_SETUID`: change a process's UID.
- `CAP_SETGID`: change a process's GID and supplementary groups according to rules.

UID `0` inside a user namespace does not mean root has full privileges on the host. Actual privileges depend on capability sets and the namespace in which the process operates.

## 5. Supplementary Groups and Session Initialization

When a user logs in, the system usually retrieves the group list from the group database through NSS/PAM or an equivalent mechanism.

On Linux, `initgroups(username, basegid)` looks up the groups a user belongs to and sets supplementary groups for the calling process. This function requires appropriate privileges to change the group list.

### Why Group Changes Do Not Automatically Update Running Processes

The group list is attached to the process's credentials. If an administrator adds a user to the `docker` group, already-running processes normally retain their old supplementary groups list. The user must start a new login session or launch a new process with refreshed credentials.

This is why running `id` in a new terminal may show the new group while an old service or shell does not yet see the change.

### Inspecting Group Lists

~~~bash
id
groups
getent group dev
~~~

`id` displays UID, GID, and supplementary groups of the invoking process. `getent group` queries the group database via NSS, not necessarily just reading a single local file.

## 6. Credentials Are Inherited Across `fork()`

When a process calls `fork()`, the child receives a copy of the parent's credential state:

- Real UID/GID.
- Effective UID/GID.
- Saved IDs.
- Filesystem UID/GID.
- Supplementary groups.
- Capability state per kernel rules.

Thus, the child normally starts with the same identity and permissions as the parent at the moment of `fork`.

~~~mermaid
flowchart TD
    P["Parent process<br/>UID/GID and capabilities"] -->|fork()| C["Child process<br/>inherits credentials"]
    C --> E["execve()"]
    E -->|set-user-ID / set-group-ID / file capabilities if permitted| N["New program<br/>credentials may change"]
    E -->|no privilege transition| S["New program<br/>credentials retained per exec rules"]
~~~

Inheriting credentials does not mean the child must keep privileges forever. The child can drop privileges before running unprivileged work.

### Child Processes Do Not Automatically Pick Up New System Groups

If a user's group membership changes in the database after the parent is already running, `fork()` still inherits the parent's current supplementary groups list. To apply a new list, a privileged process must explicitly re-establish credentials or be launched from an updated session.

## 7. Credentials When Calling `execve()`

`execve()` replaces the current program image with a new program inside the same process. The PID is normally preserved, while some credentials may change based on executable metadata and kernel policy.

### Set-User-ID Files

If the executable file has the set-user-ID bit set, the process's effective UID after `exec` can be set to the file's owner UID.

Example:

~~~bash
ls -l /usr/bin/passwd
~~~

On many Linux systems, the `passwd` program is configured so it can update protected password data. Exact implementation mechanisms depend on distribution and configuration; do not assume every system uses the same owner, mode, or helper.

### Set-Group-ID Files

The set-group-ID bit on an executable file can cause the process's effective GID after `exec` to be set to the file's group owner, if conditions allow.

### Saved IDs After `exec`

After permitted set-user-ID/set-group-ID transitions, saved set-user-ID and saved set-group-ID are updated to match the new effective IDs. This gives the program a mechanism to temporarily drop privileges and restore granted privileges.

Real UID/GID are normally not altered merely by executing a set-ID file. The supplementary group list is also preserved across `exec`; the set-group-ID bit on an executable affects only effective GID per rules, rather than replacing supplementary groups.

### When Are Privilege Transitions Disabled?

On Linux, set-user-ID/set-group-ID transitions and file capabilities across `exec` can be disabled in several cases, including:

- The process has `no_new_privs` enabled.
- The file resides on a filesystem mounted with the `nosuid` option.
- The process is being traced via `ptrace` in cases where the kernel enforces restrictions.
- Namespace or filesystem conditions disallow the transition.

Therefore, inspecting only the setuid bit on a file is insufficient to conclude the process will definitely receive a new effective UID.

## 8. `setuid()`, `seteuid()`, and `setresuid()`

System calls that alter UID have different semantics. Choosing the wrong API can leave a program unable to restore privileges or accidentally retaining privileges.

### `setuid(uid)`

On Linux, a process with appropriate `CAP_SETUID` can use `setuid()` to set real UID, effective UID, and saved set-user-ID to the requested value. An unprivileged process can only set its effective UID to its real UID or a valid saved set-user-ID according to rules.

Thus, for a privileged program, calling `setuid()` to switch completely to an unprivileged user is typically an irreversible privilege drop by that process itself once no suitable capability remains.

### `seteuid(uid)`

`seteuid()` alters the effective UID within permitted bounds. It is commonly used when a program needs to temporarily drop privileges and later restore a validly saved effective UID.

Do not assume `seteuid()` alters the real UID. Nor should you use it as a way to change the entire identity without checking real/saved IDs.

### `setresuid(ruid, euid, suid)`

`setresuid()` allows setting real, effective, and saved set-user-ID individually. On Linux, passing `(uid_t)-1` for a field leaves that field unchanged.

Corresponding GID APIs include `setgid()`, `setegid()`, and `setresgid()`.

### Example Reading the IDs

~~~c
#define _GNU_SOURCE
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>

int main(void) {
    uid_t ruid, euid, suid;
    gid_t rgid, egid, sgid;

    if (getresuid(&ruid, &euid, &suid) == -1) {
        perror("getresuid");
        return 1;
    }
    if (getresgid(&rgid, &egid, &sgid) == -1) {
        perror("getresgid");
        return 1;
    }

    printf("UID real=%u effective=%u saved=%u\n",
           (unsigned)ruid, (unsigned)euid, (unsigned)suid);
    printf("GID real=%u effective=%u saved=%u\n",
           (unsigned)rgid, (unsigned)egid, (unsigned)sgid);
    return 0;
}
~~~

`getresuid()` and `getresgid()` are Linux APIs; the program must declare the appropriate feature macro and handle errors.

## 9. Safe Privilege-Dropping Order

A service may need elevated privileges during initialization, and afterward only need to read/write data for a dedicated user. If it keeps elevated privileges throughout its lifecycle, a bug in a parser or network handler can cause greater impact than necessary.

A privilege-dropping procedure typically includes:

1. Determine the target user/group from trusted configuration.
2. Configure required supplementary groups while the process still holds `CAP_SETGID`.
3. Set real/effective/saved GID to the target group.
4. Set real/effective/saved UID to the target user.
5. Drop capabilities that are no longer needed.
6. Enable `no_new_privs` if appropriate for the execution model.
7. Re-verify UID/GID, supplementary groups, and capability state.
8. Only then process untrusted input.

Order matters because after lowering UID, the process may lose permission to alter supplementary groups or GID. Do not call `setgroups()` after already dropping `CAP_SETGID` and expect the operation to succeed.

### Illustrative Privilege-Dropping Example

The following snippet illustrates only the ordering for a Linux service initially running with appropriate privileges. Production code must handle configuration, errors, capability sets, signals, file descriptors, and service manager policies:

~~~c
#define _GNU_SOURCE
#include <grp.h>
#include <sys/prctl.h>
#include <sys/types.h>
#include <unistd.h>
#include <stdio.h>

int drop_to_user(const char *name, uid_t uid, gid_t gid) {
    if (initgroups(name, gid) == -1) {
        perror("initgroups");
        return -1;
    }

    if (setresgid(gid, gid, gid) == -1) {
        perror("setresgid");
        return -1;
    }

    if (setresuid(uid, uid, uid) == -1) {
        perror("setresuid");
        return -1;
    }

    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1) {
        perror("PR_SET_NO_NEW_PRIVS");
        return -1;
    }

    return 0;
}
~~~

`initgroups()` looks up group memberships and sets supplementary groups. `setresgid()` and `setresuid()` set all three IDs so no privileged saved ID remains unintentionally. `PR_SET_NO_NEW_PRIVS` prevents the process from gaining new privileges across `exec`; it does not itself erase privileges or capabilities the process already holds.

This snippet does not configure capability sets. For programs using `PR_SET_KEEPCAPS`, securebits, inheritable, or ambient capabilities, you must actively clear unneeded sets using appropriate capability/`prctl` APIs, then read back `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, and `CapAmb` to verify. Never assume that merely setting a non-zero UID removes all capabilities in every configuration.

The example assumes the process holds necessary privileges and no other threads are running with old credentials. In multithreaded applications, changing credentials must obey POSIX semantics and thread-library wrappers; it should be performed before spawning worker threads.

### Not Every Service Needs to Call `setuid()` Itself

Service managers like systemd can launch processes directly under a configured user/group and apply additional restrictions. Running a service with a dedicated user from the start often reduces the need to switch credentials in code. If binding a privileged port or performing a specific administrative operation is needed, consider granting minimal capabilities or using a separate helper.

## 10. `setgid()`, `setgroups()`, and Group Permissions

GID also has real/effective/saved/filesystem variants. APIs for changing GID mirror UID APIs.

- `setgid()` can change GIDs according to privilege rules.
- `setegid()` changes effective GID.
- `setresgid()` sets real, effective, and saved GID individually.
- `setgroups()` replaces the supplementary groups list on Linux.
- `initgroups()` computes the group list from the account database.

Changing supplementary groups normally requires `CAP_SETGID` in the appropriate user namespace. Some user namespace configurations lock down this operation via the `setgroups` policy.

### Why Inspect Both GID and Supplementary Groups?

A service may have effective GID `app`, yet its supplementary groups might still include `docker`, `disk`, or `adm`. Those groups can substantially expand privileges, such as accessing container management sockets, raw devices, or system logs.

When auditing privileges, looking only at the primary UID/GID is insufficient. Inspect the entire group list.

## 11. Linux Capabilities

Capabilities subdivide certain special powers of root into smaller privileges. A process can run with a non-zero UID while still holding a specific capability; conversely, UID `0` inside a namespace or restricted capability configuration does not mean having all host privileges.

Common capabilities:

| Capability | Typical privilege |
|---|---|
| `CAP_CHOWN` | Change file owner/group within permitted scope. |
| `CAP_DAC_OVERRIDE` | Bypass many DAC checks on files. |
| `CAP_DAC_READ_SEARCH` | Bypass certain file read and directory search checks. |
| `CAP_SETUID` | Change UID. |
| `CAP_SETGID` | Change GID and supplementary groups. |
| `CAP_NET_BIND_SERVICE` | Bind privileged network ports per kernel configuration. |
| `CAP_SYS_ADMIN` | Broad bundle of administrative operations; must be tightly restricted. |

### Capability Sets

Linux manages capabilities in sets:

- **Permitted (P):** capabilities the process is allowed to move into its effective set.
- **Effective (E):** capabilities currently used by the kernel when checking privileged operations.
- **Inheritable (I):** capabilities that can participate in permission calculation across `exec` according to rules.
- **Bounding (B):** upper limit on capabilities that can be granted via certain inheritance/`exec` paths.
- **Ambient (A):** a set of capabilities that can be preserved across `exec` of unprivileged programs if conditions are met.

Capability calculation after `execve()` follows specific formulas and conditions depending on file capabilities, UID transitions, securebits, `no_new_privs`, and current sets. Do not infer capabilities solely from UID.

### Inspecting Capabilities

~~~bash
grep -E '^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs):' /proc/self/status
capsh --print
~~~

`CapEff` is the effective capability mask in hexadecimal; `capsh` helps decode states into capability names if the tool is installed.

## 12. Set-User-ID Executables and File Capabilities

Executable files can carry metadata that modifies a process's credentials or capabilities after `execve()`.

### Set-User-ID and Set-Group-ID Bits

The set-user-ID bit typically appears as `s` in the owner execute position; set-group-ID appears in the group position:

~~~bash
ls -l /usr/bin/passwd
~~~

For example, the mode might contain:

~~~text
-rwsr-xr-x
~~~

When allowed, executing a set-user-ID file changes the process's effective UID to the file's owner UID. Similarly, set-group-ID can change effective GID to the group owner.

These bits can be disabled by `nosuid` mounts, `no_new_privs`, `ptrace`, and other security conditions. Thus, you cannot rely solely on the mode string to deduce runtime privileges.

### File Capabilities

Linux supports attaching capabilities directly to executable files. Upon `exec`, the kernel computes new capability sets based on file capability metadata and current credentials.

For example, an administrator can grant the capability to bind privileged ports:

~~~bash
sudo setcap cap_net_bind_service=+ep ./server
getcap ./server
~~~

This is an example of configuring an executable file. Carefully evaluate the binary and all of its execution paths because capabilities assigned to a file can take effect every time that binary is executed under eligible conditions.

## 13. User Namespaces and What UID Means Inside Containers

Linux user namespaces allow a process to see UIDs/GIDs within a private scope. A process can see UID `0` inside the namespace while being mapped to an unprivileged UID on the host.

Mapping example:

~~~text
         User namespace          Host
         UID 0  ----------------> UID 100000
         UID 1  ----------------> UID 100001
         UID 2  ----------------> UID 100002
~~~

A process that is root inside a user namespace can hold capabilities within that namespace, yet does not automatically have host-wide root privileges. Access to host resources still depends on mappings, mounts, filesystems, capabilities in the resource-owning namespace, and other policies.

### Viewing UID Mappings

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Each mapping line describes the ID range inside the namespace, the corresponding starting ID in the parent namespace, and the range length. Output must be interpreted relative to the namespace the process is observing.

### Rootless Containers

Rootless runtimes run containers with user namespaces and appropriate mappings so processes inside the container see UID `0` without requiring a daemon or workload with host-wide root privileges. Rootless mode reduces blast radius, yet still requires restricting mounts, devices, networking, and access to shared files.

## 14. `no_new_privs` and Restrictions on `exec`

`no_new_privs` is an attribute that can be enabled via `prctl(PR_SET_NO_NEW_PRIVS, 1, ...)`. Once enabled, a process cannot disable this attribute; it is inherited across `fork`/`clone` and `exec`.

Its primary effect is preventing `execve()` from granting the process additional privileges via set-user-ID, set-group-ID, or file capabilities in kernel-defined cases.

`no_new_privs` does not:

- Clear existing effective UID or capabilities.
- Automatically close open file descriptors.
- Replace dropping UID/GID and capability sets.
- Prevent all logic bugs or all resource access operations.

It is an additional defense layer after the application has established appropriate credentials.

## 15. Credentials and Permissions in Windows

Windows uses an access token to represent the security context of a process or thread. A token contains information such as:

- User SID: user identifier.
- Group SIDs: groups to which the token belongs.
- Privileges: special rights such as debug or backup as configured.
- Restricted SIDs: additional restrictions for access checks.
- Integrity level: integrity level used in certain security decisions.
- Other token attributes such as session ID and token type.

### Primary Token and Impersonation Token

Each process has a primary token. A thread can impersonate a client using an impersonation token in certain server models. While a thread is impersonating, access checks can use the client's security context per Windows rules.

This lets a server access resources under the client's identity, though impersonation must be reverted promptly to prevent subsequent operations from accidentally using the wrong token.

### Access Checks

When a process opens an object, Windows compares the token against the object's security descriptor, including its DACL and ACEs. User/group SIDs and privilege states influence the access decision.

A token is not a password. Having a particular user SID on a process does not prove the user just entered a password; a token is a security context already created and issued by the system.

### High-Level Comparison

| Linux/Unix | Windows | Roughly corresponding role |
|---|---|---|
| UID | User SID | User identifier. |
| GID and supplementary groups | Group SIDs | Group membership. |
| Capabilities | Token privileges | Special privileges beyond basic file permissions. |
| Effective credentials | Primary/impersonation token context | Security context used during access checks. |
| File mode/ACL | Security descriptor/DACL | Object access rules. |

This is a conceptual comparison; semantics and APIs of the two operating systems are not completely equivalent.

## 16. Inspecting Credentials in Practice

### Linux Commands

~~~bash
id
id -u
id -ru
id -g
id -rg
id -G
ps -o pid,uid,euid,gid,egid,comm -p <pid>
~~~

`id -u` prints the effective UID by default; `id -ru` prints the real UID. Similarly, `id -g` prints the effective GID and `id -rg` prints the real GID. `id -G` prints the user's group list. `ps` can display several credential fields of a process.

### Reading `/proc`

~~~bash
grep -E '^(Uid|Gid|Groups|CapEff|CapBnd|NoNewPrivs):' /proc/<pid>/status
~~~

The `Uid` and `Gid` fields on Linux display real, effective, saved, and filesystem IDs respectively. `Groups` displays supplementary groups. `CapEff` and `CapBnd` show capability masks.

For multithreaded processes, kernel credentials attach per thread. You can view per-thread state via `/proc/<pid>/task/<tid>/status`. POSIX thread libraries on Linux typically coordinate UID/GID changes to satisfy the process-wide semantics POSIX applications expect; do not replace library wrappers with direct syscalls in multithreaded applications.

### Observing via C

~~~c
#define _GNU_SOURCE
#include <grp.h>
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>

int main(void) {
    int count = getgroups(0, NULL);
    if (count < 0) {
        perror("getgroups");
        return 1;
    }

    gid_t groups[count > 0 ? count : 1];
    if (count > 0 && getgroups(count, groups) == -1) {
        perror("getgroups");
        return 1;
    }

    printf("real uid=%u, effective uid=%u\n",
           (unsigned)getuid(), (unsigned)geteuid());
    printf("real gid=%u, effective gid=%u\n",
           (unsigned)getgid(), (unsigned)getegid());

    /* getgroups() returns supplementary groups; effective GID is printed separately. */
    for (int i = 0; i < count; ++i) {
        printf("supplementary gid[%d]=%u\n",
               i, (unsigned)groups[i]);
    }
    return 0;
}
~~~

In production code, if using a VLA as in this example, consider group-count bounds and stack size; you can dynamically allocate after obtaining `count`.

## 17. Common Mistakes

- **Treating usernames as stable identifiers:** names can change; filesystems store numeric IDs.
- **Treating real UID as the identity used for all checks:** many operations use effective or filesystem IDs.
- **Checking only primary UID/GID:** supplementary groups and capabilities can expand privileges.
- **Assuming `fork` creates fresh credentials:** the child typically inherits the parent's credentials.
- **Assuming `exec` always preserves permissions:** set-ID bits and file capabilities can alter effective credentials if permitted.
- **Assuming UID 0 is always host root:** user namespaces alter the scope of IDs and capabilities.
- **Dropping UID before setting supplementary groups:** the process may lose the `CAP_SETGID` privilege required.
- **Using `setuid()` without understanding saved IDs:** can lose the ability to restore privileges or retain privileges unintentionally.
- **Treating `no_new_privs` as a privilege-dropping mechanism:** this attribute prevents gaining privileges across `exec`, rather than clearing existing privileges.
- **Assuming group membership changes update running processes:** current credentials are not refreshed automatically.
- **Treating a Windows token as a password:** a token is a system-issued security context.

## 18. Real-World Scenario: A Service Accepting Network Connections

Suppose a service needs to bind a privileged port, read a configuration file, and then process requests from the network.

One possible design:

1. Start under the designated user/group configuration.
2. Read configuration and open necessary files.
3. If binding a privileged port is needed, use minimal capabilities or bind first and then transition privileges by design.
4. Configure supplementary groups needed for data directories.
5. Drop UID/GID and capability sets before parsing requests.
6. Enable `no_new_privs` if suitable.
7. Verify credentials after dropping.
8. Run workers under the minimal security context.

If the service can start directly under an unprivileged user and use a dedicated capability for port binding, that design is usually easier to confine than running the entire service with UID `0`.

### What Should Be Observed?

- Real, effective, saved, and filesystem UID/GID.
- Supplementary groups.
- Effective/permitted/bounding capabilities.
- `NoNewPrivs`.
- User namespace and UID mapping if running in a container.
- File descriptors and sockets opened before dropping privileges.

## 19. Credential Audit Checklist

- [ ] Distinguish authentication from process credentials.
- [ ] Identify real, effective, saved, and filesystem UID/GID.
- [ ] Inspect supplementary groups, not only primary GID.
- [ ] Understand permissions on files, directories, and ACLs.
- [ ] Verify credentials inherited across `fork()`.
- [ ] Verify set-ID transitions and file capabilities across `execve()`.
- [ ] Set supplementary groups before dropping needed privileges.
- [ ] Drop all of real/effective/saved IDs when a permanent drop is required.
- [ ] Remove unnecessary capabilities.
- [ ] Use `no_new_privs` as an added defense layer, not a replacement for dropping privileges.
- [ ] Understand container user namespaces and UID/GID mappings.
- [ ] Inspect the full group list and capability masks.
- [ ] On Windows, inspect primary tokens, impersonation tokens, and privileges.
- [ ] Verify credentials after transitions and in each worker/thread.

## 20. Self-Check Questions

1. How do UID and GID differ?
2. Distinguish real UID, effective UID, and saved set-user-ID.
3. What role do filesystem UID/GID play on Linux?
4. Why do supplementary groups affect file access permissions?
5. How does the kernel use credentials when checking mode bits and ACLs?
6. How do a child's credentials change after `fork()`?
7. How can a set-user-ID executable change effective UID during `execve()`?
8. Why does real UID normally not change when executing a set-user-ID file?
9. How do `setuid()`, `seteuid()`, and `setresuid()` differ?
10. Why must supplementary groups be set before dropping UID?
11. How do Linux capabilities subdivide root privileges?
12. Distinguish permitted, effective, inheritable, bounding, and ambient capability sets.
13. Does UID `0` inside a user namespace equal root on the host?
14. What does `no_new_privs` prevent and what does it not prevent?
15. Why do system group membership changes not automatically update running processes?
16. What types of information does a Windows access token contain?
17. How do a primary token and an impersonation token differ?
18. Which commands or files help inspect the credentials of a Linux process?

If you can fully determine a process's UID/GID, supplementary groups, capabilities, and namespace, and explain how they change across `fork`, `exec`, and identity-changing system calls, you understand the mechanism the operating system uses to bind privileges to processes.

## Conclusion

Credentials define the security context the operating system uses when a process accesses resources. On Linux, real/effective/saved/filesystem IDs, supplementary groups, and capabilities all participate in permission decisions; on Windows, an access token holds user SID, group SIDs, and privileges. This information is inherited through process creation and can change on `exec` or identity-switching API calls.

Managing credentials securely requires understanding APIs and transition ordering. Services should run under dedicated users/groups, retain only necessary capabilities, set supplementary groups before dropping privileges, and verify state after transitioning. When running in containers, account for user namespaces and mappings rather than inferring host privileges solely from the UID displayed inside. Distinguishing authentication from credentials also prevents confusing login identity with actual process privileges.
