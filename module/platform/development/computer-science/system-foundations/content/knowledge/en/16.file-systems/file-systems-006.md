# Access Permissions, Owners, Groups, and Access Control Lists

An operating system must decide which users or processes are allowed to read, modify, execute, or manage a file and directory. That decision is part of **access control**. On Unix/Linux systems, each inode typically stores a user owner, an owning group, and basic permission bits. When granular permissions need to be granted to multiple users or groups, the file system can support **Access Control Lists (ACLs)**.

Access permissions do not depend solely on the filename. The kernel checks the identity and groups of the process, permissions on every directory component in the path, mode bits or ACLs, along with additional system policies. Therefore, a user with read permission on a file may still be unable to open it if they lack permission to traverse a parent directory.

This lesson focuses on the POSIX-style permission model commonly seen on Linux: owner/group/other, the `rwx` bits, the `chmod`, `chown`, `chgrp`, `umask` commands, special bits, and POSIX ACLs.

## 1. Owner and owning group

An object in a Unix/Linux file system typically has:

- **Owner:** user ID (UID) of the user who owns the file or directory.
- **Owning group:** group ID (GID) of the group associated with the object.
- **Mode bits:** bits describing permissions for owner, group class, and other.
- **ACL (if present):** more granular permission entries for specific users/groups.

Usernames and group names are human-readable representations of UIDs/GIDs. The kernel primarily checks the IDs in the process's credentials. A process can carry a primary group and multiple supplementary groups.

Example:

```bash
$ ls -l report.txt
-rw-r----- 1 an developers 2048 Nov 29 10:30 report.txt
```

In the example:

- `an` is the owner.
- `developers` is the owning group.
- The owner has read and write permissions.
- Appropriate members of the group have read permission.
- Other has no permissions.

The `id` command reports the UID, primary GID, and groups the current user belongs to:

```bash
id
id an
groups an
```

Adding a user to a group is usually done by an administrator via the distribution's account management tools. An already-running process may still retain the old group list; the user usually needs to log in again or start a new session to pick up new supplementary groups.

## 2. Three permission classes: owner, group, and other

The basic mode has three permission groups:

| Class | Checked against |
| --- | --- |
| `user` / owner | Process UID matches the file's owner UID |
| `group` | Process belongs to the owning group or a group granted permission by ACL |
| `other` | Cases matching neither owner nor group class |

With traditional mode bits without extended ACLs, the kernel selects one matching class to check; permissions are not arbitrarily summed across owner and other. If the process UID matches the owner, the system uses the owner permission set. An owner cannot rely on broader `other` permissions to bypass restricted owner permissions.

For example, if a file has mode `rwxr-----`, owner has `rwx`, group has `r--`, and other has no permissions. Even if the owner is also a member of the group, the owner is still evaluated under the owner class.

## 3. Meaning of read, write, and execute

The three basic permissions are `r`, `w`, `x`. Their meanings differ between regular files and directories.

### On regular files

| Permission | Symbol | Meaning |
| --- | --- | --- |
| Read | `r` | Read file contents. |
| Write | `w` | Modify file contents, if other policies permit. |
| Execute | `x` | Request the kernel to execute the file as a program or script with a suitable interpreter. |

Execute permission does not mean the file will definitely run: the format must be valid, the file system must not be mounted `noexec`, the architecture must be compatible, and other security checks must permit it.

### On directories

| Permission | Symbol | Meaning |
| --- | --- | --- |
| Read | `r` | List entry names inside the directory, e.g., via `ls`. |
| Write | `w` | Create, delete, or rename entries in the directory, usually needing to be combined with `x`. |
| Execute | `x` | Search/traverse: pass through the directory and look up entries inside when their names are known. |

For directories, `x` is commonly called **search** permission. Having `r` without `x` can allow seeing entry names in some cases but not accessing metadata or contents through those names. Having `x` without `r` can allow accessing a file whose name is already known, without being able to list all names in the directory.

To open `/srv/team/report.txt`, a process needs search permission (`x`) on every directory component of the path, such as `/`, `/srv`, `/srv/team`, as well as appropriate permission on the file. Having read permission on the file alone is not sufficient.

### Deleting a file depends on parent directory permissions

An entry deletion operation mainly modifies the contents of the parent directory. Therefore, to delete or rename `report.txt`, a user normally needs write and search permissions on the directory containing it; write permission on the file itself is not the sole deciding condition.

This is why a directory can allow a user to delete a file even when the user does not have write permission on that file's contents. The sticky bit and ACLs can add restrictions to this operation.

## 4. Reading permissions with `ls -l` and `stat`

Example:

```text
-rwxr-x--- 1 mai qa 4096 Nov 29 09:00 deploy.sh
```

The mode string has 10 leading characters:

```text
- rwx r-x ---
| |   |   |
| |   |   +-- other: no permissions
| |   +------ group: read, execute
| +---------- owner: read, write, execute
+------------ object type: - is a regular file
```

The first character can denote object types such as:

- `-`: regular file.
- `d`: directory.
- `l`: symbolic link.
- `c` or `b`: character device or block device.
- `p`: named pipe/FIFO.
- `s`: socket.

The `stat` command displays more detailed metadata:

```bash
stat report.txt
stat -c '%A %a %U:%G %n' report.txt
```

If a file has extended ACLs, `ls -l` usually displays a `+` at the end of the permission string, e.g., `-rw-r-----+`. The `+` indicates that you should inspect the ACL with `getfacl` to understand the full effective permissions.

## 5. Representing permissions in octal

Each permission class has three bits: read, write, and execute. Values of each bit:

| Permission | Value |
| --- | ---: |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |
| No permission | 0 |

Add the values to form an octal digit for each class:

| Symbol | Value | Meaning |
| --- | ---: | --- |
| `rwx` | 7 | Read, write, execute/search |
| `rw-` | 6 | Read, write |
| `r-x` | 5 | Read, execute/search |
| `r--` | 4 | Read-only |
| `-wx` | 3 | Write, execute/search |
| `-w-` | 2 | Write-only |
| `--x` | 1 | Execute/search only |
| `---` | 0 | No permissions |

Three digits represent owner, group, and other in that order:

```text
chmod 750 deploy.sh

7 = rwx  owner
5 = r-x  group
0 = ---  other
```

Some commonly seen modes:

| Mode | Symbolic | Common usage |
| ---: | --- | --- |
| `644` | `rw-r--r--` | Publicly readable data file, modifiable by owner. |
| `600` | `rw-------` | Owner's private file. |
| `640` | `rw-r-----` | Owner modifies, group reads. |
| `755` | `rwxr-xr-x` | Directory or program accessible/executable by everyone per permissions. |
| `750` | `rwxr-x---` | Owner has full access, group accesses, other blocked. |
| `700` | `rwx------` | Owner's private directory. |
| `770` | `rwxrwx---` | Shared access for owner and group. |

Mode `755` on a directory grants everyone search permission and listing of names; that does not automatically grant read permission for the contents of every file inside. Each file still has its own mode/ACL.

## 6. Changing permissions with `chmod`

`chmod` changes the mode bits of a file or directory. Numeric octal form or symbolic form can be used.

### Numeric form

```bash
chmod 640 report.txt
chmod 750 /srv/team
chmod 700 ~/.ssh
```

Numeric form normally resets all three permission classes at once. If four digits are used, the first digit can represent special bits such as setuid, setgid, and sticky bit.

### Symbolic form

General syntax:

```text
chmod [who][operator][permissions] path
```

- `who`: `u` (owner), `g` (group), `o` (other), `a` (all).
- `operator`: `+` add permission, `-` remove permission, `=` set exact specified permissions.
- `permissions`: `r`, `w`, `x`, and special bits such as `s`, `t` in appropriate contexts.

Examples:

```bash
chmod u+x deploy.sh       # add execute for owner
chmod g-w report.txt      # remove write from group
chmod o-rwx secrets.txt   # remove all permissions from other
chmod u=rw,g=r,o= file    # set permissions per class
chmod a+r README.md       # add read for all three classes
```

When working on directory trees, understand the difference between `chmod -R` and setting permissions separately for files vs. directories. For example, applying mode `755` recursively can accidentally make data files executable. Use recursive operations only when the scope and desired modes are clearly determined.

## 7. Changing owner and group

`chown` changes the owner and can change the group. `chgrp` changes the owning group.

```bash
sudo chown mai report.txt
sudo chown mai:qa report.txt
sudo chgrp developers /srv/team
```

In the syntax `chown mai:qa report.txt`, `mai` is the new owner and `qa` is the new group.

Some systems allow an owner to change the group to a group the owner is a member of; changing the owner usually requires administrative privileges. Exact rules depend on the operating system and process privileges.

Recursive option:

```bash
sudo chown -R mai:qa /srv/team
```

This command affects the entire tree underneath the path. Verify the path carefully before running because recursive owner/group changes can affect many services and users.

Verify after changing:

```bash
ls -ld /srv/team
ls -l /srv/team/report.txt
stat -c '%U:%G %A %a %n' /srv/team/report.txt
```

## 8. Umask and default permissions when creating objects

When a program creates a file or directory, it passes a requested mode to the kernel. **Umask** strips certain permission bits from the requested mode; it does not add permissions by itself.

In the absence of a default ACL, the general formula is:

\[
\text{Final mode} = \text{Requested mode} \;\&\; \sim\text{umask}
\]

Commonly requested modes:

- Regular file: `0666` (does not request execute by default).
- Directory: `0777` (needs execute/search to access).

Example `umask 027`:

```text
File:       0666
Umask:      0027
Result:     0640  (rw-r-----)

Directory:  0777
Umask:      0027
Result:     0750  (rwxr-x---)
```

Check and change umask in the shell:

```bash
umask
umask -S
umask 027
```

Umask is typically configured in the shell environment or session initialization files. It affects objects created afterward; it does not automatically change permissions of existing files.

### Umask and default ACLs

If a parent directory has a **default ACL**, Linux file systems typically create the new object's ACL by inheriting the default ACL and then masking permissions according to the mode requested by the program. In this case, object creation follows the default ACL rather than applying `umask` in the usual way. Therefore, when a directory has a default ACL, inspect the inherited ACL and the application's requested mode rather than relying solely on `umask`.

## 9. Special permission bits

Besides `rwx`, Unix/Linux has three special bits: setuid, setgid, and sticky bit. They have different meanings depending on the object type.

| Bit | Octal value | Common display | Main meaning |
| --- | ---: | --- | --- |
| setuid | `4000` | `s` in owner's execute slot | On an eligible executable, the process runs with the effective UID of the file owner. |
| setgid | `2000` | `s` in group's execute slot | On an eligible executable, the process runs with the effective GID of the group; on a directory, new entries usually inherit the directory's group. |
| sticky | `1000` | `t` in other's execute slot | On a shared writable directory, restricts who can delete/rename entries. |

### Setuid on executables

For example, an administrative program configured with setuid can run with the effective UID of the file owner. This mechanism has historically been used to allow a program to perform a task requiring higher privileges than the caller's.

```bash
chmod u+s program
ls -l program
```

Setuid carries high security risks if the program handles input unsafely. Linux also ignores or restricts setuid on certain file types, file systems, or mount options such as `nosuid`; setuid on scripts does not work portably the way it does on binary executables.

### Setgid on directories

When setgid is set on a directory, newly created files and subdirectories inside usually receive the owning group of the parent directory instead of the creator's default primary group. Subdirectories also normally inherit setgid so group ownership is maintained throughout the tree.

```bash
sudo chgrp developers /srv/shared
sudo chmod 2770 /srv/shared
```

With mode `2770`, owner and group have `rwx`, other has no permissions, and setgid is enabled. Members of the `developers` group can create content together and new entries usually retain the `developers` group.

### Sticky bit on shared directories

The sticky bit is commonly used on directories where many users have write permission, such as `/tmp`. When the sticky bit is enabled, users can normally delete or rename an entry only if they are the owner of the entry, the owner of the directory, or hold appropriate special privileges.

```bash
chmod 1777 /shared-tmp
ls -ld /shared-tmp
```

Mode `1777` displays as `drwxrwxrwt`. The sticky bit does not prevent users from modifying the contents of a file they have write permission on; it restricts deleting/renaming entries inside the directory.

## 10. Limitations of the three-class permission model

The simple owner/group/other model can only represent one permission set for owner, one for group class, and one for other. Suppose a project directory needs:

- Owner `mai` has read, write, and access permissions.
- Group `developers` has read and access permissions.
- User `linh`, who belongs to another group, also needs read and access permissions.
- Others must not have access.

Traditional mode bits cannot accurately express specific permissions for `linh` without adding `linh` to the owning group or opening up `other` permissions. ACLs solve the need to grant permissions to specific users/groups.

## 11. Access Control List (ACL)

An **ACL** is a list of permission entries attached to a file system object. With POSIX ACLs on Linux, common entries include:

| ACL entry | Meaning |
| --- | --- |
| `user::` | Permissions of the object's owner. |
| `user:name:` or `user:UID:` | Permissions for a specific user. |
| `group::` | Permissions of the owning group. |
| `group:name:` or `group:GID:` | Permissions for a specific group. |
| `mask::` | Maximum limit for the group class in an extended ACL. |
| `other::` | Permissions for users matching neither owner nor group entries. |

A minimal ACL may consist only of owner, group, and other, equivalent to the basic mode model. When a named user or named group is added, the ACL becomes an extended ACL and usually gains a mask.

### Viewing ACLs with `getfacl`

```bash
getfacl report.txt
getfacl -p /srv/shared
```

Example output:

```text
# file: report.txt
# owner: mai
# group: developers
user::rw-
user:linh:r--
group::r--
group:qa:r-x
mask::r-x
other::---
```

Meaning:

- Owner `mai` has `rw-`.
- User `linh` has entry `r--`.
- Owning group `developers` has `r--`.
- Group `qa` has entry `r-x`.
- Mask `r-x` limits the effective permissions of entries in the group class.
- Other has no permissions.

In this example, `linh` has effective permission `r--` because the user's entry permission is intersected with mask `r-x`. Group `qa` has effective permission `r-x`. Owning group `developers` only has `r--` even though the mask allows up to `r-x`.

## 12. ACL mask and effective permissions

`mask::` is one of the most easily misunderstood parts of POSIX ACLs. The mask determines the maximum permission level for:

- Named user entries (`user:name:`).
- Owning group entry (`group::`).
- Named group entries (`group:name:`).

The effective permission of these entries is the bitwise AND between the entry permission and the mask. For example:

```text
user:linh:rwx
mask::r-x
```

The effective permission of `linh` is `r-x`: write permission is stripped by the mask.

The mask does not limit the owner's `user::` entry or `other::`. Therefore, the mask cannot be viewed as a limit applying to the entire ACL.

When an extended ACL exists, the three group bits in `ls -l` usually reflect the mask, not necessarily the `group::` entry directly. This is why `ls -l` can display `r-x` in the group portion while `getfacl` shows `group::r--` and `mask::r-x`.

### Adding an ACL for a user or group

```bash
setfacl -m u:linh:r-- report.txt
setfacl -m g:qa:r-x report.txt
getfacl report.txt
```

The `-m` option modifies or adds entries. You can specify numeric UID/GID instead of a name if the system cannot resolve the name.

### Removing an ACL entry

```bash
setfacl -x u:linh report.txt
setfacl -x g:qa report.txt
```

### Removing extended ACLs

```bash
setfacl -b report.txt
```

`-b` removes extended ACL entries, returning the ACL to the corresponding basic permissions. Check the result with `getfacl` after modifying.

### Setting the mask explicitly

```bash
setfacl -m m::r-- report.txt
getfacl report.txt
```

This command limits the group class to read-only. Some `setfacl` operations recalculate the mask automatically from related entries by default; if you need to keep an intended mask, use the mask-control option supported by your system's `setfacl` documentation.

## 13. Entry selection rules when checking POSIX ACLs

When a process accesses a file, the kernel checks the ACL in priority order. General model:

1. If the process UID matches the owner, use `user::`.
2. If not the owner, but it matches a named user entry, use that entry after applying the mask.
3. If no named user matches, check the group entries matching the process's credentials, including the owning group and named groups. If one or more entries match, combine the permissions of the matching entries and then apply the mask.
4. If neither owner, named user, nor any group entry matches, use `other::`.

Permissions are not summed between owner and named user. When a process matches multiple group entries, the group permissions are combined by bitwise OR before applying the mask. If a group entry matches but the effective permissions are insufficient, the system does not fall back to `other::` to grant additional permissions.

```mermaid
flowchart TD
    A[Process requests access] --> B{Does UID match owner?}
    B -->|Yes| C[Use user::]
    B -->|No| D{Matching named user entry?}
    D -->|Yes| E[User entry AND ACL mask]
    D -->|No| F{Matching group entry?}
    F -->|Yes| G[OR matching group entries then AND mask]
    F -->|No| H[Use other::]
    C --> I[Compare requested permissions]
    E --> I
    G --> I
    H --> I
    I --> J[Allow or deny]
```

ACLs determine permissions for a specific object; the process must still have search permission on every parent directory in the path. Other mechanisms such as mount options, immutable flags, Linux capabilities, SELinux/AppArmor, or security policies can further restrict access.

## 14. Default ACLs and permission inheritance for new directories

A regular ACL applies to the object itself. A **default ACL** is attached to a directory to specify the ACL inherited when creating files or subdirectories inside it.

For example, suppose everything newly created in `/srv/shared` should give full rights to its creator as owner, share the group class with `developers`, and block `other`:

```bash
sudo setfacl -m d:u::rwx,d:u:linh:rwx,d:g::rwx,d:g:developers:rwx,d:m::rwx,d:o::--- /srv/shared
getfacl /srv/shared
```

Entries prefixed with `default:` in `getfacl` output are default ACLs. When creating a file or subdirectory, the default ACL is inherited according to POSIX ACL rules and constrained by the mode requested by the program.

For example:

- Creating a subdirectory with requested mode `0777`: execute/search permissions can be inherited according to the default ACL.
- Creating a regular file with requested mode `0666`: execute bits are not requested, so the effective ACL of the new file does not include execute, even though the parent directory's default ACL has `rwx`.

New subdirectories normally continue inheriting the default ACL so objects created deeper also receive the policy. A default ACL does not automatically alter files that already existed beforehand.

Verify:

```bash
getfacl /srv/shared
getfacl /srv/shared/new-report.txt
```

If you only want to grant permissions on a current file, use an access ACL (`u:...`, `g:...`). If you want the rule applied to objects created in the future, you need a default ACL (`d:u:...`, `d:g:...`).

## 15. Example designing a shared directory for a team

Suppose the `developers` group works together in `/srv/project`. Goals:

- The owner of each file has full permissions.
- Members of `developers` can read and modify shared content.
- The owning group of new objects is inherited from the project directory.
- People outside the group cannot access it.
- One subdirectory can grant additional read permission to user `auditor`.

Create the directory and set up group ownership:

```bash
sudo mkdir -p /srv/project
sudo chown root:developers /srv/project
sudo chmod 2770 /srv/project
```

Setgid helps new objects inherit the `developers` owning group. Mode `2770` gives owner and group `rwx` permissions and gives `other` no permissions.

Add an ACL for the audit user on a subdirectory:

```bash
sudo setfacl -m u:auditor:--x /srv/project
sudo setfacl -m u:auditor:r-x /srv/project/reports
getfacl /srv/project/reports
```

If user `auditor` also needs continued permissions on newly created content in `reports`, set an appropriate default ACL:

```bash
sudo setfacl -m d:u:auditor:rx /srv/project/reports
```

The first command grants search permission on the project directory so `auditor` can traverse the path; `/srv` must also allow `auditor` to search (usually this directory has mode `755`). In a real configuration, verify permissions across the entire path `/srv`, `/srv/project`, `/srv/project/reports`; if search (`x`) is missing on any parent directory, `auditor` still cannot reach the files.

## 16. How do ACLs and mode bits relate to each other?

Extended POSIX ACLs do not completely replace mode bits. The three basic mode fields map to the ACL as follows:

| Mode bits | Corresponding ACL |
| --- | --- |
| Owner bits | `user::` |
| Group bits | `mask::` if the ACL has a mask; otherwise `group::` |
| Other bits | `other::` |

Therefore, running `chmod` on a file with extended ACLs can alter the mask and thereby alter the effective permissions of named user/group entries. For example, after `chmod 640 file`, effective group-class permissions can become limited to read-only even if a named user entry previously read `rwx`.

When administering a system using ACLs, do not look only at `ls -l`. Use `getfacl` to inspect entries and the mask, and then test permissions using an actual account if needed.

## 17. Checking why a user cannot access a file

A diagnostic procedure can include:

1. Identify the user/process identity and groups with `id`.
2. View owner, group, and mode with `stat` or `ls -l`.
3. If a `+` sign is present, view the ACL with `getfacl`.
4. Check search (`x`) permissions on all parent directories with `namei -l`.
5. Check mount options such as `ro`, `noexec`, `nosuid` and the file system type.
6. Check additional policies such as SELinux/AppArmor, network ACLs, or permissions inside containers/user namespaces.
7. Use the corresponding account to try a minimal operation and read the error message.

Useful commands:

```bash
id linh
stat -c '%U:%G %A %a %n' /srv/project/report.txt
getfacl /srv/project/report.txt
namei -l /srv/project/report.txt
findmnt -T /srv/project/report.txt
```

`namei -l` displays each path component and its corresponding permissions. `findmnt -T` helps identify the file system containing the object along with related mount options.

## 18. File permissions in containers and networked systems

Linux containers normally use UID/GID and permission bits similar to the host, but user namespaces can map UIDs/GIDs between the container and the host. A process seeing UID 0 inside a container does not necessarily have UID 0 on the host.

Bind mounts or volumes can cause owner/group permissions on the host to directly affect access from inside the container. If the application inside the container runs with a different UID/GID than the owner of the mounted data, it may hit `Permission denied` even though the administrator sees the container running.

With network file systems such as NFS, access permissions also depend on how the server maps UIDs/GIDs, the NFS version, authentication mechanisms, and supported ACLs. Do not assume every network file system implements POSIX ACLs identically to a local file system.

## 19. Security guidelines when granting permissions

- Apply **least privilege**: grant only the minimum permissions needed for a user or service to complete its task.
- Avoid `chmod 777` as a quick fix for permission errors; it lets everyone write or access depending on the object type.
- Use groups to manage shared permissions for a set of users rather than granting piecemeal when the policy is the same.
- Use setgid on team directories when owning group needs to be preserved for new content.
- Use the sticky bit on shared writable directories when entry deletion/renaming needs to be restricted.
- Use ACLs when the owner/group/other model cannot express the requirement; periodically audit named entries and masks.
- Protect files containing keys, tokens, and secret configurations with restrictive permissions, such as `600` or minimum necessary group permissions.
- Check permissions across the entire path, not only on the final file.
- Be cautious with recursive commands and special bits; verify the path before making broad changes.

Unix-style DAC permissions are one access control layer. Final access can be further restricted by Linux capabilities, SELinux, AppArmor, mount options, read-only file systems, or application policies.

## 20. Common misconceptions

- **"Having write permission on a file guarantees you can delete the file."** Deleting an entry usually depends on write and search permissions on the parent directory, along with sticky bit and other policies.
- **"Having read permission on a directory lets you open every file inside."** You need search (`x`) on the directory and appropriate permissions on each file.
- **"Owner, group, and other permissions are added together."** The kernel picks the matching class by UID/GID; permissions are not arbitrarily summed across classes.
- **"Umask grants additional permissions."** Umask only strips bits from the requested mode.
- **"The ACL mask is the owning group's permissions."** The mask is the maximum limit for the group class; `group::` remains a separate entry.
- **"A named user ACL always receives the exact permissions written in the entry."** Effective permissions of a named user are bounded by the mask.
- **"A default ACL changes all existing files."** A default ACL applies when creating new objects inside the directory.
- **"Setgid on a directory makes everyone run programs with the group's permissions."** On a directory, setgid primarily controls group inheritance for new entries.
- **"Sticky bit makes files read-only."** The sticky bit restricts deleting/renaming entries inside a directory; it does not turn file contents read-only.
- **"Root always bypasses every policy."** DAC override/capabilities can bypass certain mode checks, but LSMs, mounts, namespaces, and other policies can still apply.

## 21. Self-check exercises

### Exercise 1: Reading a mode

A file has mode `-rwxr-----`. State the permissions for owner, group, and other.

**Solution:** Owner has `rwx` (7), group has `r--` (4), and other has `---` (0). The numeric mode is `740`.

### Exercise 2: Computing mode after umask

An application creates a file with requested mode `0666` in a shell with `umask 027`. What is the final mode if there is no default ACL?

**Solution:** `0666 & ~0027 = 0640`, corresponding to `rw-r-----`.

### Exercise 3: Directory permissions

A user has `r--` on a directory but lacks `x`. Can that user traverse the directory to open `report.txt` by its full path?

**Solution:** No. Lacking `x` means lacking search/traverse permission on the directory, even though listing names might be permitted depending on how it is accessed.

### Exercise 4: ACL mask

An ACL has `user:linh:rwx` and `mask::r-x`. What is the effective permission of `linh`?

**Solution:** `r-x`; the mask removes write permission.

### Exercise 5: Group inheritance

Directory `/srv/shared` belongs to group `developers` and has mode `2770`. A user belonging to group `developers` creates a subdirectory. What will the owning group of the subdirectory usually be on Linux?

**Solution:** The subdirectory will usually inherit group `developers`; setgid on the parent directory helps maintain this group ownership.

## Key takeaways

- Every file/directory has an owner UID, an owning group GID, and a mode; processes carry a UID and group credentials for the kernel to check permissions.
- `rwx` on a file means read, write, execute respectively; on a directory, it means list names, create/delete entries (combined with search), and search/traverse.
- Deleting or renaming an entry primarily depends on permissions on the parent directory; the sticky bit can restrict who can delete.
- Three octal digits represent owner, group, and other; `chmod` changes mode, `chown` changes owner/group, and `chgrp` changes group.
- Umask strips permissions from the requested mode when creating objects; default ACLs follow separate inheritance rules.
- Setuid, setgid, and sticky are special bits; setgid on a directory usually causes new entries to inherit the group.
- POSIX ACLs add named user/group entries; the ACL mask bounds the effective permissions of the group class.
- The kernel evaluates ACLs in order: owner, named user, matching group entries, then other; matching group entry permissions are combined before applying the mask.
- Default ACLs apply to new objects; `getfacl` and `setfacl` are used to inspect and modify ACLs.
- When diagnosing `Permission denied`, check UID/GID, ACLs, mask, all parent directories, mount options, and additional security policies.
