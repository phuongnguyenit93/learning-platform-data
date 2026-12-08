# Filenames, Metadata, Inodes, and Path Resolution

When a program opens `/home/linh/report.txt`, the operating system must turn the path string into a concrete file object. It looks up each name component in the directories one by one, checks access permissions, handles links and file system mount points, and returns a file descriptor so the program can read or write. File contents, filename, and metadata are related pieces of information, but they are managed differently.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects file systems to storage, memory, processes, and operating system protection mechanisms. Understanding filenames, inodes, and path resolution explains why two names can point to the same object, why renaming does not necessarily change the inode, why a deleted file can still be used by an already-open process, and why access permission can fail at a parent directory even when the target file allows reading.

## 1. Three layers of information: name, object, and content

A useful way to view Unix-like file systems is to separate three concepts:

1. **Name:** the name component appearing in a directory, such as `report.txt`.
2. **File object:** the object identified within the file system, typically described by an inode.
3. **Content (data):** the bytes a program reads or writes, managed by the file system in blocks or extents.

The name is usually stored in a directory as a directory entry mapping the name to an inode number. The inode holds metadata and information for locating the data. The actual content resides in data regions managed by the file system. The structure above is the common Unix conceptual model; physical storage details depend on the file system such as ext4, XFS, Btrfs, or another file system.

```mermaid
flowchart TD
    P["Path /home/linh/report.txt"] --> D1["Directory /"]
    D1 -->|"home"| D2["Directory /home"]
    D2 -->|"linh"| D3["Directory /home/linh"]
    D3 -->|"report.txt"| E["Directory entry: name → inode"]
    E --> I["Inode: metadata and data references"]
    I --> B["Blocks/extents containing file bytes"]
```

Importantly, the name `report.txt` is not the inode itself, and the inode is not the file contents. One object can have multiple names; a name can be deleted while the object remains in use through an open file descriptor.

## 2. Filenames and path components

A filename is a label used to look up a directory entry. On Unix-like file systems, a regular name component can contain many bytes, except the NUL byte and `/` because NUL terminates strings and `/` separates path components. The names `.` and `..` have special meanings during directory traversal.

Several points to remember:

- Extensions such as `.txt`, `.jpg`, or `.c` are usually just naming conventions. The kernel does not rely on the extension to determine file content or file type.
- Names starting with a dot, such as `.config`, are commonly treated by Unix tools as hidden names by display convention; that is not a separate inode type.
- On many Linux file systems, names are case-sensitive, so `Report.txt` and `report.txt` are two distinct names. Some file systems or configurations have a case-insensitive mode.
- Linux typically treats names as byte strings; applications and user environments usually standardize on UTF-8. Unicode normalization and name comparison rules can differ across file systems or platforms.
- The length limit for a single name component is typically expressed via `NAME_MAX`; path length limits can depend on the system, API, and how the application constructs paths. Do not assume a single fixed number applies to every system.

A path is a sequence of components separated by `/`. For example:

```text
/home/linh/projects/app/config.json
```

The components in the example are `home`, `linh`, `projects`, `app`, and `config.json` in order. Each directory lookup step leads to the next directory object until the final component is found.

## 3. Absolute and relative paths

An **absolute** path starts with `/` and is resolved from the process's root directory. A **relative** path does not start with `/` and is resolved from the process's current working directory (CWD), or from a directory specified by an API such as `openat`.

| Path | How resolution starts | Meaning |
|---|---|---|
| `/var/log/app.log` | From `/` | Absolute path |
| `reports/annual.txt` | From CWD | Look up `reports` inside the current directory |
| `../shared/data.csv` | From CWD, moving up one level via `..` | Look up `shared/data.csv` in the parent directory |
| `./run.sh` | From CWD via `.` | File `run.sh` in the current directory |

Two commonly encountered special components:

- `.` denotes the current directory during resolution.
- `..` denotes the parent directory according to the directory structure presented by the file system. At the root directory `/`, going up via `..` stays at `/`.

The current working directory belongs to process state. Two processes can have different CWDs, so the same relative path can point to two different objects. The `pwd` command reports the current shell's CWD; `pwd -P` requests displaying the physical path after handling symbolic links according to the tool's behavior.

```bash
pwd
pwd -P
cd /var/log
ls -la
```

Absolute paths are also resolved in the context of the process's root. This root is normally `/`, but it can be changed by mechanisms such as `chroot` or mount namespaces. Thus, the same string `/etc/config` can see different contents in two different containers or namespaces.

## 4. Directories and directory entries

A directory is a special kind of file object responsible for organizing child names. In the Unix model, directory data contains directory entries, each linking a name to its corresponding inode. For example, the `/home/linh` directory might have entries such as:

| Name in directory | Referenced inode | Common object type |
|---|---:|---|
| `report.txt` | 41025 | Regular file |
| `projects` | 41080 | Directory |
| `latest` | 41102 | Symbolic link |

The inode numbers in the table are illustrative; real numbers are allocated by the file system. A directory also has its own inode. When looking up `/home/linh/report.txt`, the system looks up the `home` entry in `/`, `linh` in `/home`, and then `report.txt` in `/home/linh`.

The `.` and `..` directories are typically represented as links to the directory itself and its parent directory. Some modern file systems optimize storage or do not represent them as two physical entries in the traditional way, but the semantics during resolution are preserved.

You can list names and inodes on Linux:

```bash
ls -li /home/linh
```

The `-i` option displays inode numbers. `ls -l` displays metadata in a more readable form. When listing a directory, the tool needs read permission on the directory to retrieve the list of names; accessing a specific path also requires search permission on the directories along the path.

## 5. Inodes and file metadata

An inode (index node) is the data structure representing an object in many Unix-like file systems. An inode typically holds metadata and data-location information; the filename typically resides in the directory entry rather than in the inode.

Metadata typically includes:

| Metadata field | Meaning |
|---|---|
| File type and mode | Object type and access permissions, e.g., regular file, directory, symlink, read/write/execute permissions |
| UID, GID | User owner and group owner |
| Size | Logical size of the content, measured in bytes |
| Link count | Number of hard links currently pointing to the inode |
| Timestamps | Times of access, content modification, metadata change; some systems also store creation time |
| Block count | Information on allocated storage space, usually measured in system block units |
| Data pointers/extents | Information helping the file system locate the object's data regions |
| Extended attributes | Additional attributes such as security labels or application data |

Not every file system stores the exact same set of fields or the same physical structures. POSIX defines the metadata interface observable through APIs such as `stat`, while how inodes are organized underneath depends on the implementation.

### Important timestamps

On Linux/POSIX, common timestamps include:

- **atime (access time):** the time when the file's contents were last accessed according to the system's update rules. Depending on mount options such as `noatime`, `relatime`, or system policy, atime may not be updated on every read.
- **mtime (modification time):** the time when the file's contents were last modified. Writing bytes to the file typically updates mtime.
- **ctime (status change time):** the time when the inode's metadata last changed, such as changing permissions, owner, link count, or content. `ctime` is not creation time.
- **birth time / btime:** creation time, if supported by the file system and API. This field is not available or uniformly provided across all systems.

For example: modifying content usually changes mtime and ctime; changing permissions with `chmod` changes ctime but does not necessarily change mtime; reading a file may update atime according to the mount policy.

### Viewing metadata with `stat`

```bash
stat report.txt
stat -c 'inode=%i links=%h mode=%A owner=%U:%G size=%s' report.txt
```

`stat` displays the metadata of the object resolved through the path. The format fields in the second command print the inode, link count, symbolic permissions, owner, and size, respectively. On GNU/Linux, `stat` describes the symlink itself by default; add `-L` to follow the link and describe the target object. GNU `stat` has its own options; on BSD/macOS the syntax can differ.

On Linux, you can view information about the file system containing a path:

```bash
df -T report.txt
findmnt -T report.txt
```

`df -T` shows the file system type and capacity; `findmnt -T` identifies the mount containing the path. Two files with the same inode number residing on two different file systems are not necessarily the same object; when comparing identity, check both the device/file system (`st_dev`) and the inode (`st_ino`).

## 6. File types and access permissions

On Unix-like systems, the mode field contains the object type along with permission bits. Common types include:

| First character in `ls -l` | Object type |
|---|---|
| `-` | Regular file |
| `d` | Directory |
| `l` | Symbolic link |
| `c` | Character device |
| `b` | Block device |
| `p` | FIFO / named pipe |
| `s` | Unix domain socket |

Three basic permission groups apply to owner, group, and others:

- `r` (read): read file contents; for directories, allows listing names inside the directory.
- `w` (write): modify file contents; for directories, allows changing entries such as creating, deleting, or renaming when combined with appropriate search permission.
- `x` (execute/search): execute the file if it is a valid program; for directories, allows traversing/searching for names inside the directory.

Permissions on directories often cause confusion. To open `/a/b/file.txt`, a process needs search permission (`x`) on the directories `/`, `/a`, and `/a/b`, along with appropriate permissions on the file. To list names inside `/a/b`, `r` and `x` on that directory are typically required. Having read permission on a file does not mean you can reach the file if a parent directory lacks `x` permission.

Examples:

```bash
ls -l report.txt
chmod 640 report.txt
chmod u+x run.sh
chown linh:developers report.txt
```

`640` corresponds to owner having `rw-`, group having `r--`, and others having no permissions. `chmod` changes the mode; `chown` changes the owner and group, typically requiring appropriate administrative privileges.

Besides traditional mode bits, systems can use ACLs to grant granular permissions to additional users/groups, extended attributes, SELinux, or AppArmor for additional access control. The final outcome also depends on process credentials, ACLs, security policies, and mount options.

Directories with the sticky bit, commonly seen on `/tmp`, restrict deleting or renaming entries: in a sticky directory, only the file owner, the directory owner, or a process with appropriate privileges can delete/rename an entry. Thus, write and search permissions on `/tmp` do not mean everyone can delete one another's files.

## 7. Hard links: multiple names for the same inode

A hard link is a new directory entry pointing to the same inode as another name. Two hard link names are two different paths that identify the same file object. They share content and metadata because both point to one inode.

Create and inspect hard links:

```bash
printf 'shared data\n' > original.txt
ln original.txt alias.txt
ls -li original.txt alias.txt
stat original.txt
stat alias.txt
```

Both paths will usually have the same inode number, and the link count increases. Modifying content through `alias.txt` will be visible when reading `original.txt`, because both names lead to one object.

Delete one hard link name:

```bash
rm alias.txt
cat original.txt
```

The `rm` command removes the `alias.txt` directory entry and decrements the link count. The data remains because `original.txt` still points to the inode. When the link count drops to 0, the data can be reclaimed after no process holds the object open and the file system finishes any required references.

Regular hard links cannot cross file system boundaries because inodes are identified within the scope of a single file system. Users are generally not permitted to create hard links to directories to avoid creating cycles in the directory tree; this operation is restricted by tools and the kernel.

## 8. Symbolic links: a file containing a target path

A symbolic link (symlink) is a separate file object whose content stores a target path string. When path resolution encounters a symlink and needs to follow it, the system replaces the symlink component with the target path and continues resolution.

Create a symlink:

```bash
ln -s original.txt shortcut.txt
ls -li original.txt shortcut.txt
readlink shortcut.txt
stat shortcut.txt
stat -L shortcut.txt
```

A symlink has its own inode; the inode number of `shortcut.txt` typically differs from `original.txt`. `readlink` prints the target string stored by the symlink. `stat` without following symlinks on GNU/Linux describes the symlink itself; `stat -L` follows the link and describes the target object.

The target path can be absolute or relative:

- If the target starts with `/`, resolution starts from the process's root.
- If the target is a relative path, it is interpreted relative to the directory containing the symlink, not the process's CWD.

A symlink can point to a nonexistent name (a dangling symlink). In that case, the symlink itself still exists, but operations following the link usually fail because the target is not found. Symlinks can also form loops; the kernel limits how many symlinks are followed in a single resolution and returns an error when a loop is detected or the limit is exceeded.

Hard links and symlinks differ fundamentally:

| Characteristic | Hard link | Symbolic link |
|---|---|---|
| Object stored in directory entry | Target object's inode | Symlink's own inode |
| Link content | No separate target string; same object | Path string to target |
| Cross file system | Normally no | Possible |
| Target deleted | Remaining hard links still access content | Link becomes dangling if target path is no longer valid |
| Linking directories | Strictly restricted | Can point to a directory |

## 9. The path resolution process

When an application calls `open`, `stat`, `unlink`, or a related system call, the kernel resolves the path in the context of the process and mount namespace. General model:

1. Determine the starting point: root for an absolute path, CWD or a specified directory file descriptor for a relative path.
2. Split the path into components by `/`; handle empty components, `.`, and `..` according to the rules.
3. For each current directory, check search permission and look up the component name in the directory.
4. If the entry is a symlink and the operation requires following links, read the target string, combine it with the remaining path, and continue resolution.
5. When crossing a mount point, continue lookup in the file system mounted at that point.
6. Upon reaching the final component, apply rules specific to the system call, such as whether to follow a trailing symlink or create a new entry if it does not exist.

In Linux, VFS (Virtual Filesystem) provides a common interface layer for many file system types. Structures such as the dentry cache remember name-to-object relationships during lookups; VFS inodes represent file objects under a common interface; specific file systems provide their own ways to locate and store data. This is a Linux implementation detail, while the name–object–content model can be used more broadly.

### Example tracing a path

Suppose the CWD is `/home/linh`, and the user runs:

```bash
cat projects/app/current/config.json
```

The system starts at `/home/linh`, finds `projects`, then `app`, then `current`. If `current` is a symlink pointing to `releases/v3`, the relative target path is interpreted from the directory `/home/linh/projects/app`, because that is the directory containing the symlink. Resolution continues through `releases`, `v3`, and then `config.json`.

```mermaid
flowchart TD
    A["CWD: /home/linh"] --> B["projects"]
    B --> C["app"]
    C --> D["current is a symlink"]
    D -->|"releases/v3"| E["app/releases/v3"]
    E --> F["config.json"]
    F --> G["Inode of target file"]
```

If `current` is an absolute symlink pointing to `/srv/app/releases/v3`, the next step starts from root instead of the directory containing the symlink. This is why a relative symlink can keep working when a directory tree is moved together, whereas an absolute symlink often depends on a fixed location in the tree.

### Rules for the final component

Not every system call handles a trailing symlink the same way. `open()` normally follows a trailing symlink to open the target object; `lstat()` retrieves metadata of the symlink itself; `unlink()` removes the symlink's directory entry rather than deleting the target object. Some APIs provide flags such as `O_NOFOLLOW` to request not following a trailing symlink where supported.

The following tools help observe the resolution chain:

```bash
namei -l /var/log
readlink -f /path/to/link
realpath /path/to/file
```

`namei -l` displays each component and permissions along the path on Linux. `readlink -f` and `realpath` attempt to produce a resolved absolute path; how nonexistent paths or broken symlinks are handled depends on options and tool versions.

## 10. Mount points and multiple file systems

A directory tree can combine multiple file systems. A mount point is a directory in the tree where another file system is attached. When path resolution reaches a mount point, the kernel continues lookup in the file system mounted there.

For example, a Linux machine might have:

```text
/                 root file system
/home             separate file system for user data
/boot             file system containing boot files
/mnt/backup       storage drive mounted when needed
```

To a process, mount points appear as directories in a unified tree. The `findmnt` command helps inspect the mount structure:

```bash
findmnt
findmnt -T /home/linh/report.txt
mount
df -hT
```

Mount namespaces allow processes or groups of processes to see different mount trees. Containers commonly use namespaces to get a separate file system view, even though the kernel and some underlying file systems remain shared with the host. Consequently, the same absolute path in two containers does not necessarily refer to the same object.

Hard links cannot link across two different file systems because inodes are managed within the scope of one file system. Symlinks can contain paths that cross another mount point, so they can point across file systems if the target path is valid in the process's namespace.

## 11. From path to file descriptor

When a program calls `open()` successfully, the kernel returns a file descriptor (FD), usually a small integer such as `3`, `4`, or `5`. An FD is an index into the process's file descriptor table, not an inode and not a memory address.

Conceptual model:

```mermaid
flowchart LR
    A["FD 3 in process"] --> B["Open file description"]
    B --> C["File object / inode"]
    C --> D["Data on file system"]
```

An open file description (on Linux tied to a kernel `file` structure) holds the state of an open instance, such as the current offset and certain open status/flags. Multiple FDs created by `dup()` or inherited across `fork()` can reference the same open file description, thus sharing the offset. Two separate calls to `open()` usually create two separate open file descriptions, even when opening the same inode.

C example:

```c
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("report.txt", O_RDONLY);
    if (fd == -1) {
        perror("open");
        return 1;
    }

    char buffer[128];
    ssize_t count = read(fd, buffer, sizeof buffer);
    if (count == -1) {
        perror("read");
        close(fd);
        return 1;
    }

    (void)write(STDOUT_FILENO, buffer, (size_t)count);
    close(fd);
    return 0;
}
```

`open()` performs path resolution and returns an FD; `read()` uses the FD to retrieve bytes; `write()` writes bytes to stdout; `close()` releases the FD reference in the process. System calls can fail due to permissions, path errors, resource limits, or storage device errors.

### Why can a deleted file still be read?

Suppose process A opens `report.txt`, receiving FD 3. Process B runs `rm report.txt`. `rm` removes the directory entry (hard link) from the directory. If no names remain pointing to the inode, the link count can drop to 0, yet A's FD still holds a reference to the open object. A continues reading/writing through the FD according to the permissions and mode at open time. Data is only reclaimed when there are no remaining hard links and no open references or other required internal references.

This is also why `df` can show space still occupied after a large file has been deleted: a process is still holding an open FD. On Linux, you can find deleted files that are still open using a tool such as `lsof +L1` (if installed and you have permission to inspect).

Renaming a file within the same file system typically updates directory entries, without copying all the contents and without necessarily changing the inode. Already-open FDs continue referencing the same object across a rename operation. Moving between two file systems typically has to follow a copy-then-delete mechanism, because `rename()` cannot move an inode directly across file system boundaries.

## 12. Safer APIs when working with paths

Programs should not assume the CWD is always fixed or concatenate paths from arbitrary strings without checking. APIs based on directory FDs allow operations relative to an already-opened directory:

- `openat(dirfd, path, flags, ...)` resolves a relative path from `dirfd` when `path` is not absolute.
- `fstat(fd, ...)` retrieves metadata of an already-open object, avoiding re-resolving a path that might have changed.
- `fstatat(dirfd, path, ..., flags)` retrieves metadata relative to a directory FD, with flags controlling symlink following.
- `readlinkat(dirfd, path, ...)` reads a symlink's target string relative to a directory FD.

These APIs are useful for file management software, daemons, and programs handling user-supplied directories. They help reduce dependence on the CWD and make it possible to confine operations within a directory tree by design. Even so, flags and symlinks must be checked carefully; simply concatenating path strings and checking beforehand does not automatically eliminate every race condition between check and use.

On Linux, newer APIs such as `openat2()` can enforce resolution constraints, such as not escaping a specified root directory or not following symlinks. This is a Linux-specific interface, not a universal POSIX API.

## 13. Practice observing names, inodes, and paths

Perform this in a separate test directory to avoid modifying real data:

```bash
mkdir -p fs-lab/subdir
cd fs-lab
printf 'first version\n' > note.txt
ln note.txt note-hard.txt
ln -s note.txt note-soft.txt
```

Observe names and inodes:

```bash
ls -li
stat note.txt note-hard.txt note-soft.txt
readlink note-soft.txt
```

Results to recognize:

- `note.txt` and `note-hard.txt` have the same inode and a link count reflecting two hard link names.
- `note-soft.txt` has its own inode; the symlink's content is the string `note.txt`.
- `stat note-soft.txt` describes the symlink on GNU/Linux, while `stat -L note-soft.txt` describes the target object.

Try modifying through one hard link and reading through the other name:

```bash
printf 'second version\n' >> note-hard.txt
cat note.txt
```

Next, rename and watch the inode:

```bash
mv note.txt renamed.txt
ls -li
cat note-soft.txt
```

The symlink `note-soft.txt` stores the relative target `note.txt`; after renaming the target, the symlink can become dangling. The hard link `note-hard.txt` still points to the same inode, so the contents remain accessible. This is an important difference between linking to an object and linking to a path name.

Inspect paths and mounts:

```bash
namei -l "$PWD/note-hard.txt"
findmnt -T "$PWD/note-hard.txt"
df -hT "$PWD/note-hard.txt"
```

Finally, delete the test directory when the data is no longer needed:

```bash
cd ..
rm -rf fs-lab
```

## 14. Common errors and how to analyze them

| Message or symptom | Possible causes | How to check |
|---|---|---|
| `No such file or directory` | Missing path component, wrong CWD, nonexistent symlink target, or nonexistent parent component | `pwd`, `namei -l`, `readlink` |
| `Not a directory` | An intermediate component is a regular file instead of a directory | Check each component with `namei -l` and `stat` |
| `Permission denied` | Missing search permission on parent directory, read/write permission on file, ACL, or security policy | `namei -l`, `stat`, `getfacl`, and check credentials |
| `Too many levels of symbolic links` | Symlinks form a loop or a link chain is too long | `readlink`, `namei -l`, and inspect related links |
| `Invalid cross-device link` | Attempted to create a hard link or rename directly across two file systems | `findmnt -T` for both paths |
| Names look identical but cannot be found | Differences in letter case, UTF-8 bytes, or Unicode normalization form | Use `ls -lb`, `printf '%q\n'`, or byte-inspection tools |
| File deleted but space has not decreased | A process still holds an open file descriptor | `lsof +L1`, inspect FDs in `/proc/<PID>/fd` |

A path resolution error can occur before the system even checks permissions on the final file. For example, if `/home/linh` lacks search permission for the process, then even if `report.txt` has a mode allowing reading, the path still cannot be resolved to the file. When diagnosing, inspect from root or CWD through every component, rather than only looking at `ls -l` on the final file.

## 15. Connecting to storage, memory, and the operating system

Filenames are the identifier layer that users and applications manipulate. Directory entries map names to inodes; inodes provide metadata and data references; the file system decides how bytes are organized on the storage device. When an application opens a path, the VFS and file system resolve each component and create an open reference that the process uses via a file descriptor.

This separation explains several important behaviors:

- An inode can have multiple hard links, so multiple paths access the same object.
- A symlink is a separate object storing a path, so the target can change or disappear while the symlink remains.
- Rename and unlink mainly change name relationships in directories; data lifetime also depends on the link count and open references.
- Search permission on directories controls the ability to traverse the path tree; permissions on the file control operations on its contents.
- Mount namespaces and CWD make how a path string resolves depend on process context.

When working with files, distinguish three questions: **which name is being looked up**, **which inode/object that name leads to**, and **which open references processes hold to that object**. Tools such as `namei`, `stat`, `ls -i`, `readlink`, `findmnt`, `/proc/<PID>/fd`, and `lsof` provide evidence at different layers to answer these questions.
