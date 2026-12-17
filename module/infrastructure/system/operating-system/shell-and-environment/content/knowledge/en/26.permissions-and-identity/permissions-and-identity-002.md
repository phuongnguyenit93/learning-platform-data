# UID, GID, and Effective Permissions in Unix Environments

> **Chapter:** Permissions and Identity
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate work safely and verifiably.

A script runs fine when you open a terminal, yet fails with `Permission denied` in cron, systemd, a container, or a CI pipeline. A file displays `-rw-r-----`, yet a user can still read it because they belong to the file's group; another user, even knowing the exact path, cannot open it because they lack permission to **traverse a parent directory**. Seeing the same account name in logs does not mean every process bearing that name has the same permissions on the same filesystem. These behaviors become clear when distinguishing **UID, GID, supplementary groups, effective process permissions, and kernel-enforced access decisions**.

On Unix-like systems, traditional access control relies on **numeric identifiers** and filesystem object metadata. The kernel typically does not evaluate text strings like "alice", "webapp", or "deploy" as abstract permissions: it compares the process's UID/GID and security credentials against the owning UID/GID, mode bits, ACLs, and other policy mechanisms. Linux also includes specific factors such as filesystem UID/GID, capabilities, user namespaces, mount flags, Linux Security Modules, and NFS configurations.

This lesson is aimed at people who write and operate shell scripts: understanding **which identity a command is actually running under**, why `chmod 644` does not solve every error, when to use `sudo -u`, why you should not `sudo` an entire script, and how to verify permissions **without running a risky operation on the system**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain UID and GID as numeric identifiers of a user/group and distinguish them from display names.
2. Distinguish logged-in user, real UID, effective UID, saved set-user-ID, and filesystem UID in environments that support them.
3. Distinguish real/effective GID and supplementary groups.
4. Use `id`, `whoami`, and `groups` to inspect process identity in applicable cases.
5. Understand why changing group membership may not affect already-running processes.
6. Read `ls -l`, `rwx` modes, owner/group/other permissions, and special bits.
7. Apply the owner → group → other evaluation order in basic DAC.
8. Explain the different roles of `r`, `w`, and `x` on **files** versus **directories**.
9. Understand why a path also depends on **traversal permission through every parent directory**.
10. Distinguish `chmod`, `chown`, `chgrp`, `umask`, and ownership when new files are created.
11. Understand the meaning of setuid, setgid on executables, and setgid on directories.
12. Distinguish the sticky bit on shared directories from data write permission.
13. Recognize POSIX ACLs, ACL masks, and the limits of looking only at `ls -l`.
14. Understand Linux-specific details: capabilities, fsuid/fsgid, user namespaces, mount options, and MAC.
15. Analyze `sudo`, `su`, and `runuser` by identity scope, without assuming every elevated command is safe.
16. Write commands to verify identity and permissions before running automation tasks.
17. Avoid confusing running a command under another user with changing file ownership.
18. Identify path, group, mount, and ACL errors instead of "fixing" them with `chmod 777`.
19. Practice inside a private directory without root privileges and without modifying system files.
20. Design least-privilege workflows that are verifiable and auditable.

## 2. Two Entities to Distinguish: Process and File

A permission error typically involves **two sides**:

| Side | Typical information | Role |
| --- | --- | --- |
| **Accessing process** | Real/effective UID, GID, supplementary groups, special capabilities, namespace, security policy. | Determines the identity and credentials the system uses for checking. |
| **Accessed object** | Owner UID, group GID, mode bits, ACL, filesystem/mount policy. | Determines which types of operations the object permits. |

Example file:

```text
-rw-r----- 1 appuser reports 4280 Dec  4  report.csv
```

A process whose effective UID belongs to `appuser` may match the owner branch. A process with an appropriate group belonging to `reports` may match the group branch, though it still needs other conditions such as directory traversal permission. A process matching neither case typically falls into the other branch when considering basic mode bits alone.

**You cannot conclude from only one side.** `ls -l` does not tell you who is trying to access, and `id` does not tell you the mode/ACL of the path.

## 3. What Is a UID?

A **UID** (*User ID*) is the numeric user identifier in a Unix environment. Illustrative example:

```text
Account name: deploy
UID:          1050
```

The name `deploy` is a label assigned to a UID by an identity lookup mechanism. The kernel uses numeric identifiers and process credentials in many access checks; text names are primarily for human and administrative convenience.

### Do Not Infer UID from Name

- The same username on two machines can have **different UIDs**.
- The same UID on two machines can map to **different names**.
- A UID inside a container can be **mapped** to a different UID on the host.
- Files store their owner as a **numeric value**, not a text name.
- A user may come from a local database, LDAP/SSSD/NSS, or another identity provider.

When investigating permissions across hosts, containers, and network filesystems, **record both the numeric UID and the resolved name** rather than recording only the name.

## 4. What Is a GID?

A **GID** (*Group ID*) is a numeric group identifier. A group may be named by the system, such as `reports`, `developers`, or `operators`.

A process has:

- A **Real GID** and an **effective GID**.
- A list of **supplementary group IDs** in addition to its primary/effective group.

Example:

```text
uid=1050(deploy) gid=1050(deploy) groups=1050(deploy),2200(reports)
```

The example shows a user with primary GID `1050` and a supplementary group `2200`. Names/values are illustrative only, **not information from your machine**.

### Primary Group and Supplementary Groups

Group membership allows multiple users to access resources via **group permissions** without sharing the same UID. However, creating a new file can also depend on the parent directory's group or setgid bit, not just the primary GID.

## 5. Basic-Level Access Determination Flowchart

```mermaid
flowchart TD
    A["Process requests open / write / execute file"] --> B["Determine credentials\nEUID/EGID, groups; Linux: FSUID/FSGID"]
    B --> C["Check path traversal capability"]
    C -->|Failed| X["Deny access"]
    C -->|Passed| D{"Applicable permission mechanism?"}
    D -->|Basic DAC| E{"Process matches owner UID?"}
    E -->|Yes| F["Evaluate owner bits"]
    E -->|No| G{"Matches applicable group?"}
    G -->|Yes| H["Evaluate group bits"]
    G -->|No| I["Evaluate other bits"]
    D -->|ACL / policy / capability| J["Apply additional OS-dependent rules"]
    F --> K["Result still subject to mount/MAC and other conditions"]
    H --> K
    I --> K
    J --> K
```

This diagram is a **mental model**, not an emulation of every kernel branch. Linux also has POSIX ACLs, capabilities, security modules, namespaces, and filesystem-specific behaviors. Do not assume "owner bit allows it so the operation is guaranteed to succeed" if the mount is read-only or another policy blocks it.

## 6. Inspecting Identity with `id`

Common command:

```sh
id
```

Example output:

```text
uid=1050(deploy) gid=1050(deploy) groups=1050(deploy),2200(reports)
```

In common `id` implementations, the following options inspect individual parts:

```sh
id -u          # effective user ID
id -ru         # real user ID
id -g          # effective group ID
id -rg         # real group ID
id -G          # group IDs per utility contract
id -un         # username corresponding to effective UID
id -gn         # group name corresponding to effective GID
```

Most normal shells have equal real and effective IDs. When running a setuid program, elevation tool, or credential-switching utility, these values may differ.

### Portability Notes

Syntax like `id -ru`, `id -rg`, and options `-r`, `-n` are common across GNU/BSD and standardized within relevant POSIX scopes, though specific output/support should still be tested on the target OS. In automated scripts, prefer **numeric values** when comparing IDs; avoid parsing names when numeric output can be used directly.

## 7. `whoami` Does Not Answer Every Permission Question

Try:

```sh
whoami
```

On common systems, this command displays the **effective user name**, close to:

```sh
id -un
```

It does **not** tell the whole story:

- Whether Real UID differs from effective UID.
- Which supplementary groups the process has.
- Whether special capabilities are present.
- Whether a Linux process has FSUID different from EUID.
- Which user namespace it is in.
- Whether access to a specific path is denied by ACL/MAC/mount.

When debugging `Permission denied`, using `id` and checking the path is usually more useful than recording only `whoami`.

## 8. How Do Real UID and Effective UID Differ?

A Unix-like process can hold several user-identity values.

**Real UID (RUID)** is typically tied to the origin/real identity of the process and participates in certain process-management or credential decisions.

**Effective UID (EUID)** is one of the primary credentials used for permission and privilege checks under OS mechanisms. Linux also has **filesystem UID (FSUID)** for specific filesystem permission checks.

In a normal shell session:

```text
RUID = EUID = UID of the account running the shell
```

However, when executing a setuid executable, or a privileged program that actively changes credentials:

```text
RUID and EUID may differ
```

**Do not assume `sudo` always produces an RUID different from EUID.** Policies and how the program is launched can make the IDs equal or different; **measure the running process**, do not guess from the parent command.

## 9. Saved Set-User-ID and Saved Set-Group-ID

Many POSIX/Linux systems support **saved set-user-ID** and **saved set-group-ID**. They store the information needed for certain programs to switch back and forth between permitted identities during the process lifecycle.

Conceptual example:

1. An executable with special privileges is exec'd.
2. The program performs an operation requiring the appropriate credential.
3. It can drop its **effective ID** by design.
4. Depending on the API, saved ID, and policy, it may or may not be able to regain the previous credential.

### Important Points for Shell Scripts

- Do not implement privilege escalation/dropping logic by modifying environment variables.
- Setting `UID=0` in a shell variable **does not** change kernel credentials.
- `id -u` only displays the normal effective UID, not all saved IDs.
- Changing credentials is an OS/process API and must be handled by a program designed for that purpose.

**Saved ID is a process credential concept**, not file ownership on disk.

## 10. Real GID, Effective GID, and Supplementary Groups

Like UID, GID has multiple roles:

- **Real GID (RGID)**.
- **Effective GID (EGID)**.
- **Saved set-group-ID** on systems that support it.
- **Supplementary groups** carried by the process.

A user can belong to multiple groups but has only one EGID at a time. For group-based file checks, the system may evaluate EGID and the supplementary group list.

### Example

```text
Process:
  effective UID = 1050
  effective GID = 1050
  supplementary groups = [2200, 2300]

File:
  owner UID = 2000
  group GID = 2200
  mode = 0640
```

In the basic DAC model, if the process does not match the owner but is in group `2200`, the group read bit allows **reading the file** provided path, ACL, mount, and other policy conditions also allow it.

## 11. Process Group Membership Is an Inherited Snapshot

After an administrator adds a user to a group, already-running processes **do not necessarily update their supplementary group list automatically**.

You can therefore encounter the situation:

```text
/etc/group or directory service has changed
but old terminals/daemons still hold old groups
```

**There is no contradiction**: a process's permissions depend on the credentials it currently carries. For a new process to receive the updated group list, a **new login session**, a service restart, or a dedicated mechanism like `newgrp` in appropriate scenarios may be required.

### What Not to Do

- Do not edit `/etc/group` yourself to fix an error in a lab.
- Do not assume closing/opening a terminal **tab** is always enough if the parent terminal still holds the old groups.
- Do not change file permissions to world-writable because a process has not picked up group membership yet.
- Do not confuse `id username` querying the user database with `id` of the **current process**.

## 12. `id user` Differs from `id` of the Current Process

On some systems:

```sh
id
```

describes the caller's credentials.

Whereas:

```sh
id someuser
```

queries identity and membership information for the **named account**, according to NSS and current configuration.

Two different questions:

1. "Which groups is this process **currently carrying**?"
2. "Which groups does the account database **record this user as belonging to**?"

Do not use the output of the second question to infer that a service running for several days has definitely received the latest group membership.

## 13. `groups` and Group Lists

Some systems support:

```sh
groups
```

or:

```sh
id -G
id -nG
```

to display groups by number or name.

### Limitations

- `groups` may be an external program or a shell builtin depending on the environment.
- Output when given a **username argument** may query account data, differing from the current process's groups.
- A group name may fail to resolve even though the numeric GID exists.
- Group membership does not by itself prove **file access** if a directory path lacks search permission or has another ACL.

In scripts needing to check for a specific group, avoid grepping a substring of a group name from output text; check the **exact entry/group ID** and other permission constraints.

## 14. User/Group Names and NSS Lookup

On Linux and many Unix-like systems, user and group names can be resolved via the **Name Service Switch (NSS)** mechanism, not only from local files.

Common sources:

- `/etc/passwd`.
- `/etc/group`.
- LDAP or a directory service.
- SSSD, NIS, or other providers depending on the system.

Therefore, **do not read `/etc/passwd` alone and conclude every user resides there**. Nor should you assume a missing name mapping means the UID does not exist in inodes/credentials.

### Optional Read-Only Utility

On Linux systems with `getent`:

```sh
getent passwd
getent group
```

These commands can print large amounts of data; do not write full output to public logs if it contains internal information. For a specific account, you can use an authorized key:

```sh
getent passwd 1050
```

`getent` is not guaranteed to exist on every Unix-like system. If unavailable, use the official identity query tool of that platform.

## 15. File Owner and Group Owner Are Numeric Metadata

Observation command:

```sh
ls -l some-file
```

Example:

```text
-rw-r----- 1 deploy reports 2718 Dec  4  some-file
```

The `deploy` and `reports` fields are typically display names resolved from **numeric owner UID/GID** values stored in filesystem metadata.

Use:

```sh
ls -ln some-file
```

to view owner/group as **numbers**, for example:

```text
-rw-r----- 1 1050 2200 2718 Dec  4  some-file
```

Two views of the same object can differ depending on name resolution. When moving disks between machines, UIDs/GIDs **are not automatically translated by name** unless the filesystem layer or transfer tool has a dedicated mapping mechanism.

## 16. Analyzing `ls -l` and Mode Bits

Example:

```text
-rwxr-x--- 1 deploy reports 9180 Dec  4  deploy.sh
```

Leading section:

```text
-  rwx  r-x  ---
|   |    |    |
|   |    |    +-- Other
|   |    +------- Group
|   +------------ Owner
+---------------- File type (regular file)
```

Traditional permissions are divided into **three groups of three bits**:

| Type | Owner | Group | Other |
| --- | --- | --- | --- |
| Read (`r`) | Yes/no | Yes/no | Yes/no |
| Write (`w`) | Yes/no | Yes/no | Yes/no |
| Execute (`x`) | Yes/no | Yes/no | Yes/no |

`rwxr-x---` is **0750** in octal notation. However, actual permissions are also subject to ACLs, parent directory permissions, mounts, security policies, and privileges.

## 17. Numeric Permissions: `4`, `2`, `1`

Each three-bit group can be represented by an octal digit:

| Character | Value |
| --- | --- |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |
| No permission | 0 |

Examples:

```text
7 = 4+2+1 = rwx
6 = 4+2   = rw-
5 = 4+1   = r-x
4 = 4     = r--
0 = 0     = ---
```

Some common examples:

- `0644`: owner read/write; group and other read-only.
- `0600`: owner read/write; group and other have no permissions.
- `0750`: owner `rwx`; group `r-x`; other `---`.
- `0700`: only owner has `rwx` permissions.

**The number `0644` contains no information about the owning UID/GID**; you must also inspect owner/group and process credentials.

## 18. File Permissions Are Not the Same as Directory Permissions

| Bit | For a regular file | For a directory |
| --- | --- | --- |
| `r` | Read file contents subject to other conditions. | Read the list of entry names in the directory. |
| `w` | Write/modify file contents, depending on flags/mount. | Create, delete, or rename entries **when combined with search/execute permission** and applicable policy. |
| `x` | Allow executing the file as a program/script via appropriate mechanisms. | **Search/traverse**: pass through the directory and look up a known entry. |

### Very Common Intuition Mistake

A user may be allowed to **read a file** according to mode bits yet still fail to open it, because `x` is missing on a parent directory.

Conversely, a user may have `x` on a directory without `r`: if they **know the entry name**, they can look it up/access it according to the entry's permissions, but they cannot list all names in the directory using `x` alone.

**Do not interpret `x` on a directory as "allowing execution of every file inside that directory".** It is permission to traverse/look up names.

## 19. A Path Requires Search Permission at Every Level

Suppose we need to open:

```text
/srv/reports/2026/summary.txt
```

The process must have appropriate permission to **traverse** the component directories:

```text
/
└── srv
    └── reports
        └── 2026
            └── summary.txt
```

Even if `summary.txt` has `0644`, the process can receive `EACCES` if it lacks search permission on `/srv/reports` or `/srv/reports/2026`.

### Scoped Check

```sh
ls -ld /srv /srv/reports /srv/reports/2026
ls -l /srv/reports/2026/summary.txt
```

This is a **read-only** example, though these paths do not necessarily exist. If listing permission is missing, `ls` may fail at a parent directory. On Linux, `namei -l` can inspect each path component when installed:

```sh
namei -l /srv/reports/2026/summary.txt
```

`namei` is not a POSIX utility guaranteed on every Unix-like system; if unavailable, inspect each directory within granted permissions.

## 20. Directory Read Permission and Name Lookup Can Differ

A directory with only `x` permission for a group:

```text
d--x--x---
```

Appropriate processes can **traverse** and look up a known name, but cannot list names for operations that require `r` permission.

Conversely, having `r` without `x` may allow listing entry names in some operations, while disallowing normal access to attributes/contents of a known entry.

### Reasoning Examples

- `ls directory` may list names or report errors per entry depending on bits and options.
- `cat directory/known.txt` depends on `x` on the directory **and** `r` on the file.
- `touch directory/new.txt` requires entry creation permission on the directory and other conditions.
- `rm directory/file.txt` primarily depends on permissions of the **directory containing the entry**, not simply `w` on the file's contents.

This is why you cannot read a single line of file permissions and deduce the full cause of an error.

## 21. Deleting/Renaming a File Usually Checks Directory Permissions

In the traditional Unix permission model:

- `write` on a regular file allows modifying file contents conditionally.
- **Unlink/rename** modifies an entry in the parent directory; therefore it depends on permissions on the **directory** and policies such as the sticky bit.

Example:

```text
Directory: drwxrwx---  owner=alice group=team
File:      -r--r-----  owner=bob   group=team
```

A user in `team` with `w+x` on the directory may be permitted to delete/rename the entry even though the file itself has no `w` bit for them, **unless blocked by the sticky bit, ACLs, immutable flags, mounts, or other rules**.

### Operational Impact

- `chmod 444 file` does not by itself protect a file from deletion inside a writable directory.
- To protect output structures, manage **directory permissions** and ownership.
- On shared directories, consider the sticky bit or separate storage mechanisms.

## 22. Owner/Group/Other Order in Basic DAC

Suppose:

```text
File:
  owner UID = 1050
  group GID = 2200
  mode = 0640
```

Process:

```text
effective UID = 1050
groups = [2200]
```

In the traditional mode-bits model, the process **matches owner** first, so owner bits are used for the check. Group permissions are not "added" to owner just because the process is also in the file's group.

A special example:

```text
File mode = 0040
owner UID = 1050
group GID = 2200
```

The owner lacks the `r` bit, while the group has `r`. If the caller is both owner UID `1050` and in group `2200`, the **owner match** can cause the read request to be denied under basic DAC; group read does not automatically supplement permissions for the owner.

**Key takeaway:** Do not sum all permission columns of groups the process belongs to. Evaluate the exact matching branch and relevant ACL mechanisms.

## 23. POSIX ACLs Add Conditions Beyond Mode Bits

Many Linux systems and some Unix-like systems support **Access Control Lists (ACLs)** beyond the three owner/group/other bit sets.

ACLs can assign permissions to:

- File owner.
- A specific named user / UID.
- Owning group.
- Specific supplementary groups.
- Other.
- An ACL mask limiting effective permissions of certain entries.

On Linux, an optional tool is available:

```sh
getfacl -- file.txt
```

Output may look like:

```text
user::rw-
user:reviewer:r--
group::r--
mask::r--
other::---
```

This is an **illustrative example** only; you do not need to modify ACLs to learn. `getfacl` is not guaranteed to exist on every machine or filesystem.

## 24. ACL Mask and the Word "Effective"

An ACL may contain:

```text
user:reviewer:rwx
mask::r--
```

In the POSIX ACL system on Linux, a named-user entry is constrained by the mask, so the effective permission of `reviewer` from this entry may only be **read**.

`getfacl` may display a comment such as:

```text
user:reviewer:rwx  #effective:r--
```

### Why Is This Easy to Misdiagnose?

- Learners see `rwx` in the ACL entry and assume the user has full permissions.
- However, the mask can restrict actual effective permissions.
- `ls -l` often appends a `+` after the mode when extended ACLs are present; display behavior varies by OS/tool.
- The group permission bits shown by `ls -l` may reflect the **ACL mask** rather than solely the `group::` entry under Linux ACL rules.

**Two meanings of "effective" to separate:** *effective UID/GID* belongs to **process identity**, whereas *effective permissions after ACL mask* is the **evaluated permission result of an ACL entry**.

## 25. ACLs Do Not Bypass Parent Directory Search Permission

Suppose an ACL on a file allows named user `reviewer` to read, yet a parent directory does not allow that user to traverse.

Result: the user may still be unable to open the file.

To debug:

1. Determine EUID/EGID and groups of the process.
2. Determine owner/group/mode/ACL of the **target file**.
3. Check the parent directories.
4. Check the ACL mask along the relevant path.
5. Check mounts, MAC, and conditions outside DAC.

**Do not "fix" it by opening ACLs across the entire directory tree** before verifying which permission branch is missing.

## 26. `umask`: New File Creation, Not Changing Existing Ownership

`umask` is the default permission mask when a process creates files/directories using standard APIs.

Observation:

```sh
umask
umask -S
```

In many shells, for example:

```text
0022
```

If a program requests base modes:

```text
regular file: 0666
directory:    0777
```

then after applying `umask 0022`, typical modes can be:

```text
regular file: 0644
directory:    0755
```

### Limitations

- This is an example for ordinary file creation calls, **not a guarantee for every application**.
- A program may request a stricter mode, such as `0600`.
- A default ACL on the parent directory can affect newly created modes/ACLs per filesystem rules.
- `umask` does not change owner UID/GID.
- `umask` does not modify existing files.

A `0644` file does not prove the user had `umask 0022`; you must also check the mode requested by the program.

## 27. `umask` Is Process State — Be Careful When Sourcing Scripts

If you type:

```sh
umask 077
```

directly in your active shell, new files/directories created afterward by the shell and child processes may receive stricter permissions conditionally.

This can be useful for jobs handling confidential data, but you should not change `umask` **unconditionally inside a sourced file** without explanation, because it affects other operations in the session.

One way to avoid changing the current terminal is running the script in a **subshell**:

```sh
sh -c '
    umask 077
    printf "umask in child: "
    umask
'
```

The parent process keeps its own `umask`. Even then, that script must understand the permissions of the files it creates and protect output paths against races.

## 28. Where Do Owner/Group of a New File Come From?

For a newly created file, owner UID is typically assigned from the **credentials of the creating process** (on Linux, filesystem UID is an important factor). Group GID of a new file can depend on:

- Effective/filesystem GID of the process.
- **Setgid bit on the parent directory**.
- Filesystem/mount rules, such as group-inheritance policy.
- Default ACL or other policies at the filesystem layer.

### Common Mistake

"User `deploy` belongs to group `reports`, so every file that user creates has group `reports`."

**Not generally true.** Belonging to a supplementary group typically helps **access** the group's files, whereas the group owner of a new file usually comes from the group selected by file/directory creation rules, rather than automatically choosing any supplementary group.

## 29. Setgid Bit on a Directory Helps Share Group Ownership

A project directory may be configured as:

```text
drwxrws--- owner=alice group=project
```

The `s` in the **group** execute position indicates the setgid bit is enabled while the group execute bit is also enabled.

On many Unix-like systems, new files and subdirectories created under a setgid directory can inherit the **group owner of the parent directory**, helping multiple group members collaborate.

Conceptual example:

```text
project/                owner=alice group=project mode=2770
project/report.csv      owner=bob   group=project
```

### Do Not Treat Setgid as "Enable Full Permissions"

- New files remain subject to `umask`, requested mode, and default ACL.
- It does not automatically guarantee everyone in the group has write access to new files.
- It does not bypass missing search permission on parent directories.
- Outsiders outside the group do not automatically gain access.
- Different filesystems may have different inheritance details.

Use setgid directories according to collaborative directory policy; do not apply it arbitrarily across the entire system tree.

## 30. Setuid Bit on an Executable

For an appropriate **executable file**, the setuid bit can cause the launched process to run with an **effective UID** corresponding to the file's owner according to OS mechanisms.

Example displayed mode:

```text
-rwsr-xr-x 1 root root ... trusted-helper
```

The `s` in the owner execute position reflects the setuid bit when the owner execute bit is set.

### Why Is This an Important Security Topic?

A privileged executable can operate with permissions different from the original user; therefore:

- Code must be carefully reviewed and designed.
- Do not trust data from `argv`/`env`/`PATH`/`CWD`.
- Avoid invoking shells and building untrusted command strings.
- Restrict privileges and drop privileges using vetted APIs.
- Do not run setuid executables from untrusted directories.

**Do not practice creating setuid-root files** in this lesson. Only observe files for which you already have metadata read permission; do not elevate privileges.

## 31. Setuid on Shell Scripts Is Not a Reliable Elevation Mechanism

On Linux and many modern Unix environments, the setuid bit on an **interpreted script** does not behave as beginners expect; the kernel typically ignores setuid for scripts due to corresponding security mechanisms.

Therefore:

```text
chmod u+s helper.sh
```

is not a portable/safe method to run a script with the owner's privileges. It can also cause misunderstandings or risks if the file is executed through other wrappers.

If a script needs to perform a privileged operation:

- Design the minimal functionality needed.
- Use `sudo` with a policy clearly controlling command/user.
- Consider a service/API or a properly designed and audited privileged helper.
- Do not use wildcard sudoers rules or setuid-script workarounds to arbitrarily widen permissions.

## 32. Setgid on an Executable Differs from Setgid on a Directory

Two contexts to distinguish:

| Object | What setgid can affect |
| --- | --- |
| **Executable file** | Effective GID of the process upon `exec` per OS rules. |
| **Directory** | Group owner of newly created files/subdirectories and system-dependent group inheritance mechanisms. |

Both share the name "setgid", yet their **purposes and risks differ**. Do not take the meaning of a setgid directory and assume it will "run a script as that group" when sourcing a file.

### When Sourcing a Shell File

```sh
. './helpers.sh'
```

the file is executed **inside the current shell** as shell code, not by exec'ing a new setgid executable. It does not change kernel credentials simply because of the file's setgid metadata.

## 33. Sticky Bit on Shared Directories

A shared directory is commonly seen as:

```text
drwxrwxrwt ...
```

The `t` in the other execute position reflects the **sticky bit** when other execute is set. On Linux and many Unix-like systems, the sticky bit on a directory can restrict **deleting/renaming entries** by users who are not the file owner, directory owner, or appropriately privileged, even if the directory is writable by many users.

A familiar example is system-managed public temporary directories.

### What Does the Sticky Bit Not Do?

- Does not encrypt contents.
- Does not automatically grant file read permissions.
- Does not change owner UID/GID.
- Does not prevent the file owner from modifying contents if they have write access.
- Does not replace `w+x` permission checks on the directory.
- Does not by itself prevent all race conditions or symlink attacks.

**Do not create a world-writable directory and rely solely on the sticky bit** to protect sensitive data. For confidential jobs, use a private `0700` directory per security policy.

## 34. Letters `s`, `S`, `t`, `T` in `ls -l`

Special characters are displayed in execute positions:

| Character | Common meaning |
| --- | --- |
| `s` in owner execute | Setuid and owner execute are both enabled. |
| `S` in owner execute | Setuid is enabled; owner execute is not enabled. |
| `s` in group execute | Setgid and group execute are both enabled. |
| `S` in group execute | Setgid is enabled; group execute is not enabled. |
| `t` in other execute | Sticky bit and other execute are both enabled. |
| `T` in other execute | Sticky bit is enabled; other execute is not enabled. |

Special mode examples:

```text
-rwsr-xr-x
drwxrws---
drwxrwxrwt
```

Do not equate `S` with execute permission. **Uppercase letters usually indicate the special bit is set while the corresponding execute bit is off.**

## 35. `chmod`: Changes Mode, Does Not Change Owner

In a directory you own, commands such as:

```sh
chmod 600 private.txt
chmod 700 private-dir
```

can change the mode of the specified file/directory within current permissions.

**Do not run these commands on system paths or other users' files** to "test things out". A mode change can cut off access for a running service or application.

### Distinguishing Effects

- `chmod`: changes **permission/mode bits**.
- `chown`: changes owner UID and optionally group owner per syntax.
- `chgrp`: changes group owner per permissions and policy.
- `umask`: affects mode when **creating new objects**.
- `sudo`: runs a command in a **different credential context** per policy.
- `setfacl`: modifies ACLs if the utility/filesystem supports it.

These are distinct operations; no single command completely replaces the others.

## 36. `chown` and `chgrp` Modify Metadata Under Controlled Permissions

Illustrative syntax only:

```text
chown alice:project report.csv
chgrp project report.csv
```

These operations change file owner/group when the caller is **permitted**. On many systems, changing owner UID requires special privileges; a user may be allowed to change the group of a file they own within a subset of groups, depending on OS and policy.

### What to Avoid

- Do not run `sudo chown -R` on ambiguous paths or paths containing uncontrolled symlinks.
- Do not `chown` all of `/var`, `/etc`, or someone else's home just because a service failed.
- Do not change ownership of files belonging to a package manager or system service without understanding the contract.
- Do not use `chmod 777` to bypass owner/group errors.

Identify the **exact path, expected UID/GID, and reason** before making any metadata change.

## 37. `sudo`: Changing Execution Context per Policy

`sudo` allows executing a command with an identity permitted by policy. Read-only example:

```sh
sudo -n -u someuser id
```

This tests running `id` as `someuser` **if** policy permits it and does not require a prompt. `-n` requests non-interactive mode: if interactive authentication is needed, the command fails instead of waiting for a password.

**Do not run `sudo` commands in the lab if you have not been granted permission or do not need to check another user.** The lesson concepts can be fully understood using `id` of the current process.

### Principles That Must Not Be Ignored

- `sudo` is a **policy mechanism**, not a command meaning "allowed to do anything".
- `sudo -u target` does not necessarily mean root; it selects the target user.
- `PATH`, `HOME`, current directory, and other variables may be adjusted by sudo policy.
- The spawned process has actual credentials set by sudo and the OS; **measure with `id` inside that process**.
- Succeeding when `sudo` calls `id` does not prove file access on another mount/namespace will be allowed.

## 38. `sudo -n` in Automation

In cron, CI, systemd, or headless scripts, a password prompt can cause a job to hang or fail mysteriously.

An intentional check pattern if policy already permits it:

```sh
if sudo -n -u serviceuser id >/dev/null 2>&1; then
    printf 'Non-interactive credential change was permitted\n'
else
    printf 'Cannot use sudo non-interactively for this user\n' >&2
fi
```

This only **tests the ability to run `id`**; it does not prove another command is also permitted by sudoers. `sudoers` can restrict by **command and arguments**.

### What Not to Do

- Do not add `NOPASSWD: ALL` to sudoers on your own.
- Do not use `echo password | sudo -S` for automation.
- Do not store passwords in scripts, `argv`, or logs.
- Do not probe permissions on unauthorized accounts.

When a long-running job needs to run under a service account, check the **service manager's User/Group configuration** instead of launching an entire script and elevating multiple unnecessary commands.

## 39. `su`, `runuser`, Login Shell, and Environment

Depending on the Unix/Linux distribution, you may encounter:

```text
su - user
su user
runuser -u user -- command
```

They differ in authentication, target user, environment behavior, session/PAM handling, and availability. Not every Unix system has `runuser`.

### Why Distinguish Them?

A script run via `su -` may receive an environment **closer to a login session** than a non-login user-switch mechanism. `HOME`, `PATH`, `SHELL`, or working directory may differ, causing the script to read different files/configs.

**An identity-switching command does not automatically change file ownership.** Newly created files use the running process's credentials at creation time and corresponding filesystem rules.

When debugging, record all of:

```sh
id
pwd
printf 'HOME=%s\n' "${HOME-}"
```

inside the **process actually performing the task**, rather than checking only the launching shell.

## 40. "Effective" Identity and Linux FSUID/FSGID

Linux has **filesystem UID (FSUID)** and **filesystem GID (FSGID)** involved in filesystem permission checks. In ordinary situations, they usually track effective UID/GID, though privileged programs can adjust them via specific APIs.

A conceptual diagram:

```text
Process
  real UID / real GID
  effective UID / effective GID
  saved IDs
  supplementary groups
  Linux: FSUID / FSGID
  Linux: capabilities and other security state
```

Therefore:

- `id -u` observes **effective UID**, which does not prove every FSUID state in the kernel.
- A program that changed FSUID may exhibit file access behavior not deduced from `whoami` alone.
- **Do not alter FSUID yourself** just to bypass a permission error.
- When a bug involves a privileged program, check the process's API documentation and appropriate debugging tools, not only shell output.

For most ordinary shell scripts, EUID/EGID/groups are a sufficient starting point to find the root cause.

## 41. Linux Capabilities: Special Rights Do Not Equal UID 0

Linux splits many special privileges into **capabilities**. Capabilities related to DAC checks include:

- `CAP_DAC_OVERRIDE`: can bypass certain permission checks according to Linux rules.
- `CAP_DAC_READ_SEARCH`: can bypass certain file/directory read/search checks within capability scope.

There are additional capabilities related to changing identity, managing files, or system administration. **Do not memorize capabilities by guessing from their names**; consult Linux man pages and actual policies.

### Two Consequences

1. A process **without UID 0** can still hold a specific capability in appropriate circumstances.
2. A process **with UID 0** is not guaranteed to have all capabilities in a container or restricted environment.

Optional command on Linux:

```sh
getcap some-executable
```

is useful only if the system has the tool and allows reading metadata. Do not practice assigning file capabilities to real executables in this lesson.

## 42. "Root Can Always Read Everything" Is a False Deduction

On many Unix-like systems, UID 0 or appropriate privileges can bypass certain DAC checks. However, you should not conclude that every operation is guaranteed to succeed.

Other restrictions may include:

- Read-only mounts.
- Linux Security Modules such as SELinux/AppArmor.
- Actual filesystem permissions/ACLs and capability sets.
- User namespaces or container restrictions.
- Filesystem flags (immutable, append-only).
- NFS/root-squash and server policies.
- Missing file, broken path, quota, or out of space.
- Certain execute-permission requirements with specific conditions.
- Seccomp or syscall restrictions.

A script should not "try sudo first" and skip identifying the **exact error type**. High privileges also increase the impact when acting on the wrong file.

## 43. User Namespaces and UID 0 Inside Containers

Linux has **user namespaces**, allowing UIDs/GIDs inside a namespace to map to different UIDs/GIDs outside.

Conceptual example:

```text
Container: UID 0 (root inside namespace)
Host:      mapped unprivileged UID
```

Therefore:

```sh
id -u
```

inside a container may print `0`, yet that **does not by itself prove the process has host-root privileges**.

### Consequences When Mounting Volumes

- Files on a bind mount have owner UID/GID viewed through the mapping layer.
- A user inside a container may see a different username than on the host.
- Ability to `chown`/`chmod` on a mount also depends on the user namespace, filesystem, and host permissions.
- Many runtimes drop capabilities or apply seccomp/LSM.
- Docker/Podman/Kubernetes have their own mechanisms for determining user/group/security context.

When debugging, record **UID/GID inside the container** and determine the **mapping/owner on the host** using authorized tools.

## 44. Network Filesystems and NFS

On NFS or network storage, permission checks can involve UID/GID, groups, ACLs, and **server** policies.

Some NFS configurations use **root squash**, mapping requests from UID 0 on the client to a less-privileged identity on the server. Hence `sudo cat file` on the client can still be denied.

### The Right Questions

- Is the file on a local filesystem or a network mount?
- Is the server using NFSv3, NFSv4, or another protocol?
- How are identities mapped?
- Are user/group IDs consistent between client and server?
- Does the server have ACLs/policies differing from local mode bits?
- Is `root_squash` or an identity-mapping policy active?

**Do not mass-change permissions on the client** when the problem lies in server-side identity mapping.

## 45. Mount Options Can Block Execution or Writing

Even when a file has `0755`, a mount may have options such as:

- `noexec`: restricts direct execution of files from the mount per OS semantics.
- `ro`: read-only mount, blocking write operations.
- `nosuid`: ignores or restricts setuid/setgid effects and certain file capabilities per OS.
- `nodev`: affects use of device files.

A process with a matching EUID and correct file mode can still fail because of these options.

### Diagnostics

On Linux you can consult:

```sh
mount
```

or mount-specific tools; output can be very long. You do not need to change mount options for this lesson.

Only **observe** relevant mounts when granted permission; changing mount policy can affect the running system.

## 46. MAC Differs from DAC

Mode bits and POSIX ACLs are generally considered part of **Discretionary Access Control (DAC)**. Linux can also enforce **Mandatory Access Control (MAC)** through SELinux, AppArmor, or another LSM.

Consequence:

```text
DAC allows
MAC denies
→ operation still fails
```

A path with `rwx` does not disable MAC policy.

### Practical Workflow

- Check DAC first via identity, path mode, and ACLs.
- If DAC looks correct, inspect policy/security logs within granted permissions.
- Do not disable SELinux/AppArmor just to "make it work".
- Distinguish policy errors from missing files or read-only mounts.
- Escalate to the responsible administrator when policy adjustments are needed.

**Granting `chmod 777` does not fix every MAC denial**, while unnecessarily weakening DAC.

## 47. `test -r`, `test -w`, `test -x` Are Convenience Checks, Not Guarantees

In the shell:

```sh
if [ -r "$file" ]; then
    printf 'Looks readable now\n'
fi
```

Shell test operators evaluate permissions according to the current implementation and OS. The result reflects a **single point in time**, not a guarantee that opening the file immediately afterward will succeed.

### Why?

- Permissions can change between checking and opening the file.
- The file can be replaced by a symlink or have its target changed.
- ACLs, mounts, and security policies can apply during the open operation.
- The process may change credentials.
- Check implementations may use real vs. effective IDs under different mechanisms.
- Checking requires `x` on parent directories.

When an actual operation is needed, **perform the operation and handle errors**, rather than treating a pre-check as a guarantee.

## 48. `access()` and `open()`: TOCTOU Risks

A flawed pattern in programs:

```text
Check file permission
        ↓
Looks OK
        ↓
Perform open/modify operation afterward
```

Between the two steps, metadata or the path can change. This is **time-of-check-to-time-of-use (TOCTOU)**.

Especially in privileged programs, an attacker can exploit replacing a symlink or directory if the program checks via a path and later reopens that path unsafely.

### Reducing Risk

- Open/create using appropriate APIs and check the **result of the actual operation**.
- Use descriptor-based operations when object consistency is required.
- Use OS/API-appropriate flags against symlink following when needed.
- Do not place predictable temporary filenames in untrusted directories.
- Do not use shell globs/dynamic paths to change permissions or delete files where an attacker is present.
- Drop privileges and choose directories owned by the process.

For basic shell scripting, simply understand that **pre-testing does not replace error handling on the real operation**.

## 49. Symlinks and Permissions

On Linux, permission bits on a symbolic link itself are typically not used as target access permissions the way regular file bits are; permissions are checked on the resolved path/target and involved directories. On other Unix systems, details may vary.

Example:

```text
/current/report.txt -> /archive/2026/report.txt
```

The process needs lookup permissions along the relevant directory paths and read permission on the **target file**, not just to inspect link metadata.

### Shell Pitfalls

- `ls -l link` typically displays **link** metadata and target text.
- Some `stat` tools follow or inspect the link depending on options/platform.
- `chmod`/`chown` on symlinks have differing semantics across OSes, options, and recursive behaviors.
- Do not run recursive commands on untrusted inputs when symlinks may exist.

If a permission error involves a symlink, determine the **actual object being opened**, not just the mode of the link name.

## 50. `stat`: Viewing Numeric Metadata and GNU/BSD Differences

On GNU/Linux, commonly used:

```sh
stat -c 'uid=%u gid=%g mode=%a type=%F' -- "$file"
```

This displays owner UID, group GID, permission mode, and file type in GNU `stat` format.

On BSD/macOS, format syntax typically differs, for example:

```sh
stat -f 'uid=%u gid=%g mode=%Lp' "$file"
```

**Do not treat `stat -c` as POSIX portable.** For simple cross-platform examples, `ls -ln` or a chosen runtime API is often easier to maintain, though `ls` output also has platform quirks.

### Why Do Numbers Matter?

When a name service temporarily fails, a file still retains its numeric UID/GID. `ls -l` printing numbers instead of names may simply mean name resolution failed; ownership metadata has not necessarily been lost.

## 51. Procedure for Debugging `Permission denied`

A non-destructive procedure:

1. **Identify the command and process actually denied.** Shell, direct executable, subprocess, or service?
2. **Record credentials at the exact spot:** `id`, `id -u`, `id -g`, `id -G`.
3. **Verify the absolute path** and current directory.
4. **Inspect numeric mode/owner** of the target file: `ls -ln`.
5. **Check parent directories** and `x`/search permissions.
6. **Inspect ACL/mask** if the filesystem supports them.
7. **Check operation type:** reading file, writing contents, creating entry, deleting, renaming, or executing?
8. **Check mounts** for read-only/`noexec`/`nosuid`, container namespaces, and filesystem servers where applicable.
9. **Check MAC/capabilities** if DAC does not explain the error.
10. **Apply the minimal scoped fix** once root cause is confirmed, with backup and authorization.

### What Not to Do

Do not start with:

```text
sudo chmod -R 777 /some/path
```

That breaks permission boundaries, can affect other files, and still fails to fix mounts/MAC or wrong identity.

## 52. Lab 1 — Read-Only Inspection of Process Identity

In your own Unix-like terminal:

```sh
printf 'Username (effective): '
id -un

printf 'Effective UID: '
id -u

printf 'Real UID: '
id -ru

printf 'Effective GID: '
id -g

printf 'Real GID: '
id -rg

printf 'Groups: '
id -G

printf 'Full credentials: '
id
```

This lab is **observation only**. Do not run under `sudo`; no user switch is needed.

### Observation Questions

- Are RUID and EUID equal?
- Are RGID and EGID equal?
- How many group IDs are in the output?
- Does `whoami` return a name matching `id -un`?
- Which command returns **numbers** for exact comparison?

Results depend on host/namespace/process; there is no fixed UID required to match examples in this lesson.

## 53. Lab 2 — Creating a Personal Directory with a Private Umask

The following lab uses a **subshell** so it does not alter the current terminal's `umask`, and uses `mktemp -d` if available.

```sh
sh -c '
    set -eu
    umask 077

    lab_dir=$(mktemp -d "${TMPDIR:-/tmp}/unix-identity-lab.XXXXXXXX")
    printf "LAB=%s\n" "$lab_dir"

    mkdir "$lab_dir/private-dir"
    : > "$lab_dir/private.txt"

    printf "Owner/group and mode:\n"
    ls -ldn "$lab_dir" "$lab_dir/private-dir"
    ls -ln "$lab_dir/private.txt"

    printf "Process identity:\n"
    id
'
```

### Limitations and Safety

- `mktemp -d` is common on GNU/BSD but is not a POSIX-guaranteed utility/option on every system.
- The program creates files/directories only inside the **newly returned temporary directory**; it does not modify system files.
- If `mktemp` or permissions fail, `set -e` may terminate before all output is printed.
- The lab directory remains for the learner to inspect; **do not run recursive delete commands blindly**.
- Actual modes may differ if the filesystem has default ACLs or custom policies.
- Because the subshell has `umask 077`, newly created objects are normally accessible only to the owner under basic permissions.

**When cleaning up the lab**, verify the exact directory created and delete only files you own following your environment's safe procedures.

## 54. Lab 3 — Observing File/Directory Mode Differences

In the **private lab directory created** in the previous section, you can try:

```sh
# Replace with the actual LAB path printed by the command above.
lab_dir='/tmp/unix-identity-lab.EXAMPLE'

ls -ldn "$lab_dir"
ls -ldn "$lab_dir/private-dir"
ls -ln "$lab_dir/private.txt"
```

`EXAMPLE` is a placeholder, **not a real path**. Do not run permission-changing commands on system files.

### Questions

- Does the regular file have `x`?
- Does the directory have `x` for traversal?
- What are the owner UID/GID of the file and directory?
- Do they match the credentials of whoever created the file?
- If modes differ from expectations, is there a default ACL?

Merely **observing** is enough to learn the basic differences.

## 55. Lab 4 — Using `chmod` Only on Self-Created Files

In a **lab directory you own whose path you have verified**, for example:

```sh
# Set the exact lab path you created; do not use a system path.
lab_dir='/tmp/unix-identity-lab.EXAMPLE'
```

After verifying `$lab_dir` is your private directory, on the lab file:

```sh
chmod 600 "$lab_dir/private.txt"
ls -ln "$lab_dir/private.txt"

chmod 640 "$lab_dir/private.txt"
ls -ln "$lab_dir/private.txt"
```

### Key Takeaways

- `chmod` modifies **mode bits**, not owner UID/GID.
- If the file's group does not match another user, `0640` will not let them read it.
- If `x` is missing on a parent directory, group read on the file is insufficient.
- On filesystems with ACLs, changing mode can affect the ACL mask.
- `chmod` on a file you do not own may fail; do not use `sudo` to force the lab to run.

**Do not copy this example to production paths.** The goal is observation, not changing real application permission policies.

## 56. Lab 5 — Demonstrating That a Child Shell Keeps Credentials Within Scope

Run:

```sh
printf 'Parent identity:\n'
id

printf 'Child identity:\n'
sh -c 'id'
```

Under normal circumstances, the child shell inherits appropriate identity from the parent, so outputs will appear nearly identical. This is **process credential inheritance**, not proof that every child process always keeps the same EUID if an executable has setuid or changes credentials itself.

### Environment Extension

```sh
sh -c '
    printf "Child UID: "
    id -u
    printf "Child CWD: "
    pwd
'
```

No privilege escalation or file ownership change is involved. When running in containers/CI, record process identity **where the job actually executes**, rather than assuming from a host terminal.

## 57. Lab 6 — Predicting Permissions Based on a Table

Given hypothetical information:

```text
Process: euid=2001 egid=2001 groups=[2001,3001]
File:    uid=1001 gid=3001 mode=0640
Parent directories: all searchable
No ACL override, no special capabilities, no MAC/mount denial
```

**Question:** Can the process read the file?

**Answer:** Yes, in the basic DAC model. It does not match owner UID `1001`, but supplementary group `3001` matches the file group and the group read bit is enabled.

**Question:** Can the process write to the file?

**Answer:** No, because the group write bit of `0640` is off.

**Question:** What if a parent directory lacks search permission?

**Answer:** Reading the file may be denied before reaching the file's read bit check.

### Lesson

Reading permissions requires combining **process identity + file metadata + path permissions**.

## 58. Quick Diagnostic Matrix

| Symptom | What to check | What not to conclude hastily |
| --- | --- | --- |
| `whoami` is right, yet cannot read file. | EUID, groups, file owner/mode, ACL, directory `x`, mount/MAC. | "Right name means permission must suffice." |
| User added to group, yet service still errors. | Group list of running process and session/service restart. | "Updating `/etc/group` updates all processes." |
| File mode `0644`, yet `cat` fails. | Parent directory, ACL, NFS, MAC, path/symlink. | "File mode must be changed to 777." |
| Able to `rm` a read-only file. | Directory write+search, sticky bit, owner, and policy. | "File without `w` cannot be deleted." |
| Root inside container cannot `chown` volume. | User namespace/mapping, capabilities, host mount. | "UID 0 is always host root." |
| `chmod +x` still cannot run file. | `noexec` mount, interpreter/shebang, format, path, MAC. | "Only the `x` bit is needed." |
| New file lacks desired supplementary group. | EGID, directory setgid, filesystem inheritance. | "Supplementary groups automatically pick group owner." |
| ACL shows `rwx`, yet operation blocked. | ACL mask, matching entry, directory, and other policies. | "ACL entry having `rwx` is enough." |
| `sudo -u` behaves differently from normal session. | Credential context, `HOME`, `PATH`, `umask`, CWD, sudo policy. | "`sudo` only changes the display name." |
| NFS denies root. | Server identity mapping, root squash, and ACLs. | "Host root bypasses all network policies." |
| `test -r` succeeds, `open` fails. | Race, symlink, credentials, mount, actual syscall error. | "Pre-testing guarantees `open`." |

## 59. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Comparing usernames without checking UID. | Confusing file owners across host/container. | Record numeric UID and namespace. |
| Using only `whoami` to gauge permissions. | Misses EGID, groups, ACLs/capabilities. | Use `id` and path metadata. |
| Reading `/etc/passwd` as the list of all accounts. | Misses NSS/LDAP. | Use appropriate identity providers. |
| Checking user's group membership instead of process's. | Service uses stale groups. | Inspect group list of the actual process. |
| Summing owner/group/other bits of the same file. | Wrong DAC prediction. | Evaluate matching branch and ACL. |
| Treating directory `x` as executing binaries. | Wrong permission grants. | Treat directory `x` as search/traverse. |
| Seeing `0644` file and ignoring parent path. | Fails to find `EACCES`. | Check `x` on every directory. |
| `chmod 777` to fix every error. | Risky over-broadening of access. | Fix identity/group/mode minimally. |
| Adjusting only file mode on delete errors. | Misses directory write/search. | Check parent directory/sticky permissions. |
| Using `umask` to fix old files. | Does not work as expected. | `umask` is for newly created objects. |
| Assuming file group owner always comes from effective GID. | Misjudges group owner. | Check setgid directories/inheritance. |
| Setting setuid on `.sh` to elevate privileges. | Non-portable, dangerous. | Use proper policy/privileged helper. |
| Treating sticky bit as encryption. | Data can still be read per permissions. | Use private directory/appropriate ACL. |
| Ignoring ACL mask. | Named-user entry has different permissions than expected. | Use `getfacl`, inspect effective rights. |
| Treating UID 0 as having every permission. | Errors in containers/LSM/mounts. | Check capabilities/namespaces. |
| Changing client permissions to fix NFS root squash. | Does not fix server policy. | Check server-side identity mapping. |
| `sudo`ing entire script instead of one operation. | Increases privileged blast radius. | Least privilege, narrow scope. |
| Using interactive `sudo` in cron. | Headless job hangs/fails. | `sudo -n` when policy permits. |
| Trusting `[ -r ]` as a permission guarantee. | Races and actual open still fail. | Perform operation, handle failure. |
| Logging all sensitive paths/groups. | Exposes internal info. | Log necessary metadata with redaction. |
| `chown -R` on untrusted path variables. | Modifies unintended owners. | Verify path, permissions, and scope. |

## 60. Self-Check Exercises

### Exercise 1 — What Is a UID?

**Question:** Is a UID a username or a numeric identifier?

**Answer:** A UID is a **numeric user identifier**; a username is a label resolved by the system through an identity source.

### Exercise 2 — GID

**Question:** Can one user have multiple group IDs?

**Answer:** Yes. A process has real/effective GIDs and can also have **supplementary groups**.

### Exercise 3 — `id -u`

**Question:** What does `id -u` typically print?

**Answer:** The caller's **Effective UID**. Use `id -ru` if you need the real UID on supporting implementations.

### Exercise 4 — `whoami`

**Question:** Does `whoami` report all effective permissions on a file?

**Answer:** No. It typically prints the effective user's name; groups, ACLs, capabilities, path permissions, and other policies are not evaluated.

### Exercise 5 — Supplementary Groups

**Question:** A process has EGID 1000, supplementary group 2000, and the file has group 2000 with mode 0640. Can it read the file?

**Answer:** Under basic DAC, group read applies, provided directory path/search and other policies allow it.

### Exercise 6 — Owner Before Group

**Question:** A process matches both the owner and the group of a file. Are the two bit sets combined?

**Answer:** Not under basic DAC mode bits; owner matching is evaluated along the owner branch without adding group bits.

### Exercise 7 — Mode 0640

**Question:** What does `0640` mean?

**Answer:** Owner `rw-`, group `r--`, other `---`.

### Exercise 8 — Directory `x`

**Question:** What does `x` on a directory allow?

**Answer:** **Search/traverse** to look up known entries and pass through the directory under applicable conditions.

### Exercise 9 — Reading a File Without Directory Search

**Question:** A file is `0644`, but a parent directory denies `x` to the process. Is reading guaranteed?

**Answer:** No. Lacking search permission on a parent directory can cause opening the file to be denied.

### Exercise 10 — Deleting a File

**Question:** If a file has `0444`, can a user with sufficient directory permissions delete it?

**Answer:** Possibly yes, because unlink primarily depends on permissions of the **directory containing the entry** and policies like the sticky bit, not solely the file's `w` bit.

### Exercise 11 — `umask`

**Question:** What does `umask 0022` typically turn requested mode `0666` into?

**Answer:** Usually `0644`, if there are no ACLs/special rules and the program requests `0666`.

### Exercise 12 — Setgid Directory

**Question:** What is the benefit of setgid on a team directory?

**Answer:** It helps new files/subdirectories inherit the appropriate group owner per filesystem semantics, supporting group collaboration.

### Exercise 13 — Setuid Script

**Question:** Should you use the setuid bit on a shell script to run portably as root?

**Answer:** No. Linux and many modern systems do not support it the way beginners expect; use properly designed and controlled privilege mechanisms.

### Exercise 14 — Sticky Bit

**Question:** Does the sticky bit on a shared directory automatically forbid all users from reading each other's files?

**Answer:** No. It mainly restricts deleting/renaming entries inside the directory; reading contents still relies on applicable permissions and policies.

### Exercise 15 — ACL Mask

**Question:** What permissions can ACL `user:reviewer:rwx`, `mask::r--` grant `reviewer`?

**Answer:** For a named-user ACL entry subject to the mask on Linux, the effective permission may only be **read**.

### Exercise 16 — `sudo -n`

**Question:** What advantage does `sudo -n` offer in automation?

**Answer:** Avoids waiting for a password prompt; if interaction is needed, the command fails clearly. It still requires a permitting sudoers policy.

### Exercise 17 — Group Update

**Question:** Why does a service not pick up a new group immediately after a user is added to the group?

**Answer:** The process may retain the **supplementary groups received at creation/session start**; an appropriate mechanism to recreate credentials is needed.

### Exercise 18 — Container Root

**Question:** Does `id -u` returning `0` inside a container equal root permissions on the host?

**Answer:** No. User namespaces, capability sets, runtime restrictions, and mounts can limit it.

### Exercise 19 — NFS Root Squash

**Question:** Why can `sudo` on an NFS client still be denied?

**Answer:** The server may enforce root squash/identity mapping or ACLs so client UID 0 lacks corresponding permissions.

### Exercise 20 — `test -r`

**Question:** Does `[ -r "$file" ]` passing guarantee `cat "$file"` will succeed?

**Answer:** No. Races, changes in symlinks/mounts/policies/credentials, or differences in checking behavior can occur.

### Exercise 21 — FSUID

**Question:** What is FSUID on Linux?

**Answer:** It is a credential used for certain **filesystem permission checks**, typically related to—but not necessarily always equal to—EUID.

### Exercise 22 — `chmod` vs. `chown`

**Question:** Does `chmod 600 report.txt` transfer ownership of the file?

**Answer:** No. It changes mode. `chown` is intended to change owner within granted permissions.

### Exercise 23 — `noexec`

**Question:** If a file has the execute bit on a `noexec` mount, is it guaranteed to run?

**Answer:** No. Mount policy can prevent direct execution, independent of file mode conditions.

### Exercise 24 — Errors from ACL/MAC

**Question:** Why might `chmod 777` still fail to resolve `Permission denied`?

**Answer:** Because the cause may be ACL/mask, parent directory, mount, MAC, capabilities, namespace, or server-side policy.

## 61. Operational Checklist Before Changing Permissions

- [ ] Identified the **actual process** failing, not just the calling shell?
- [ ] Recorded effective UID, real UID, effective GID, and groups as needed?
- [ ] Avoided confusing usernames with numeric UIDs or user namespaces?
- [ ] Checked file/directory owner UID/GID numerically?
- [ ] Read owner/group/other mode bits accurately?
- [ ] Distinguished file permissions from directory permissions?
- [ ] Checked search `x` on parent directories?
- [ ] For delete/rename tasks, checked parent directory and sticky bit?
- [ ] If newly created files have the wrong group, checked EGID and setgid directories?
- [ ] Determined `umask`, default ACL, and creation mode when needed?
- [ ] Checked ACLs and masks if the filesystem supports them?
- [ ] Considered whether symlinks or paths could change between check and use?
- [ ] If the process has special rights, checked capabilities/FSUID?
- [ ] If running in a container, checked host UID/GID mapping?
- [ ] If on NFS, checked server policy and root squash?
- [ ] Checked `ro`, `noexec`, `nosuid` mounts where relevant?
- [ ] Checked MAC/LSM policies if DAC does not explain the error?
- [ ] Avoided using `chmod 777` as a shortcut?
- [ ] Avoided `chown -R`/`chmod -R` on unverified paths?
- [ ] Applied least privilege rather than elevating an entire script?
- [ ] If `sudo` is needed, does policy allow the **specific command**?
- [ ] If the job is headless, avoided interactive prompts by design?
- [ ] Handled errors of the actual operation instead of relying solely on `[ -r ]`?
- [ ] Prepared backup/rollback if changing production permissions?
- [ ] Avoided logging excessive sensitive identifiers/paths?
- [ ] Tested in a temporary directory **you own** before modifying real files?
- [ ] Verified the service/CI runs in the right user/group context after changes?

## 62. References

These references are useful when checking against your **exact operating system and version**:

1. [POSIX — `id`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/id.html): user/group identity via utility.
2. [POSIX — `chmod`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/chmod.html): permissions and modes.
3. [Linux man-pages — `credentials(7)`](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved IDs and supplementary groups.
4. [Linux man-pages — `path_resolution(7)`](https://man7.org/linux/man-pages/man7/path_resolution.7.html): directory search/traversal, path lookup.
5. [Linux man-pages — `inode(7)`](https://man7.org/linux/man-pages/man7/inode.7.html): owner/group/mode and special bits.
6. [Linux man-pages — `acl(5)`](https://man7.org/linux/man-pages/man5/acl.5.html): ACL entries, mask, and effective permissions.
7. [Linux man-pages — `capabilities(7)`](https://man7.org/linux/man-pages/man7/capabilities.7.html): special capabilities-based privileges.
8. [Linux man-pages — `user_namespaces(7)`](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): identity mapping and permissions in namespaces.
9. [Linux man-pages — `umask(2)`](https://man7.org/linux/man-pages/man2/umask.2.html): creation-time mode mask.
10. [Linux man-pages — `access(2)`](https://man7.org/linux/man-pages/man2/access.2.html): permission checks and differences from real operations.
11. [sudo project documentation](https://www.sudo.ws/docs/): `sudo` policy, authentication, and environment.

**Limitations:** Linux-specific details such as FSUID, capabilities, user namespaces, or how POSIX ACLs are displayed are not universal across all Unix systems. For macOS, BSD, Solaris, AIX, NFS, and specific container runtimes, consult the man pages and policies of the **target system**. Root privileges are not required in the labs to observe the fundamental principles.

## 63. Summary

**UID and GID are numeric identifiers; effective permissions are the result of process credentials, filesystem metadata, and security policies at access time.** A username shown in a prompt does not prove a process has the necessary groups or privileges. You must distinguish real/effective IDs, supplementary groups, and—where applicable on Linux—FSUID/FSGID, capabilities, and user namespaces.

In the traditional DAC model, `owner`, `group`, and `other` govern `rwx` permissions along matching branches, yet **directory permissions** are critical: `x` enables traversal/lookup, `w+x` can enable entry creation or deletion, and `r` allows listing names. A `0644` file can still be denied if a parent directory lacks search permission. ACL masks, setgid directories, the sticky bit, `umask`, mount flags, MAC, and NFS policies introduce further conditions.

In automation, **measure identity directly inside the process performing the work**, inspect numeric UID/GID of the file and every parent directory, handle errors on the real operation, and grant only least privilege. Do not use `chmod 777`, unconditional `sudo`, or recursive ownership changes as quick fixes. The right approach is to diagnose along **process identity → path traversal → file mode/ACL → filesystem and security policy**, then apply the smallest permitted change and verify the outcome.
