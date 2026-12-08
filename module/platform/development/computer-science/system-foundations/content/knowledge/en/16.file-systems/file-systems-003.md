# Hard Links, Symbolic Links, and Dangling Links

In a file system, a path such as `/home/linh/report.txt` is a way to locate a stored object. A filename is not necessarily where the data resides: directories store name entries, while metadata and file contents are managed by the file system. Therefore, one object can have multiple names pointing to it, or one name can store a path leading to another object.

Two common mechanisms are **hard links** and **symbolic links (symlinks)**. A hard link creates an additional name for the same file object. A symlink is a separate object containing a target path; when accessed, the system resolves that path to find the pointed-to object. If the target path no longer exists or cannot be resolved, the symlink becomes a **dangling link**.

## 1. Filenames, directory entries, and inodes

On Unix-like file systems such as ext4, XFS, or UFS, a directory can be pictured as a collection of **directory entries**. Each entry associates a name in the directory with a corresponding inode or object identifier. The inode stores file metadata such as file type, access permissions, owner, size, timestamps, and references to data blocks.

The name `report.txt` resides in the directory entry. File contents are not duplicated just because we create another name for the same inode.

```mermaid
flowchart TD
    D[Directory /docs]
    D --> E1[Directory entry: report.txt]
    D --> E2[Directory entry: report-hard.txt]
    D --> E3[Directory entry: report-link.txt]
    E1 --> I[Inode 420<br/>file metadata and data]
    E2 --> I
    E3 --> S[Inode 815<br/>symbolic link object]
    S -->|Stored content: report.txt| I
```

The diagram shows that `report.txt` and `report-hard.txt` are two names referencing the same inode 420. `report-link.txt` references inode 815 of the symlink itself; this inode stores the path string `report.txt`. When the system follows the symlink, it continues resolving that string to locate the target file.

Inodes are a common organization in Unix file systems, not a mandatory model for every file system. When learning hard links and symlinks, the inode model helps clearly explain the difference between a name, a file object, and a path.

## 2. Hard links: multiple names for the same object

A **hard link** is a new directory entry referencing the same file object as an existing name. Two hard link names do not have an original-and-copy relationship: they are equal because both point to the same inode.

Example on Linux or a Unix system with the `ln` command:

```bash
printf 'Noi dung ban dau\n' > report.txt
ln report.txt report-hard.txt
```

After the commands above, `report.txt` and `report-hard.txt` are two names for the same file. Writing content through one name will be seen when reading through the other name, because both reference the data of one inode.

You can check the inode and hard link count using:

```bash
ls -li report.txt report-hard.txt
stat -c '%n inode=%i links=%h' report.txt report-hard.txt
```

On GNU/Linux, both paths will display the same inode number and link count. The `stat -c` syntax is a GNU coreutils extension; on other Unix systems, use the corresponding `stat` option or `ls -i`.

### Link count

Metadata of a regular file has a link count field, commonly referred to as `st_nlink`. This field counts the number of hard link directory entries currently referencing the inode. When an additional hard link is created, the link count increases; when a name is removed with `unlink()` or the `rm` command, the link count decreases.

If the link count is still greater than 0, the object has at least one name in the file system. If the link count drops to 0 while a process still has the file open, the data can still be accessed via the open file descriptor. The system only reclaims the data when there are no remaining linked names and no open references using the object, according to the operating system's management mechanism.

### Deleting or renaming a hard link

Suppose `report.txt` and `report-hard.txt` both point to inode 420. When `report.txt` is deleted, the system only removes the directory entry bearing that name. `report-hard.txt` still references inode 420, so the data remains intact.

```bash
rm report.txt
cat report-hard.txt
```

The `mv` command within the same file system typically renames a directory entry; it does not create a data copy. If another hard link still exists, the object can still be accessed via that name.

### Limitations of hard links

- Regular hard links can only be created within the same file system. You cannot create a hard link from one file system to another; the operation usually fails with error `EXDEV` or the message `Invalid cross-device link`.
- Regular users are not permitted to create hard links to directories. This restriction avoids creating cycles in the directory structure and keeps directory tree traversal rules consistent. Some systems have internal directory links managed by the system, but that is not a regular file hard link operation.
- A hard link does not create an independent copy. Content, permissions, owner, and metadata are tied to the same inode, so changes through one name affect the remaining names.

## 3. Symbolic links: an object storing a target path

A **symbolic link** (symlink) is a separate file object. Its content stores a path string to the target, which can be a relative or absolute path.

Create a symlink with `ln -s`:

```bash
ln -s report.txt report-link.txt
```

`report-link.txt` has its own symlink inode and stores the content `report.txt`. When running `cat report-link.txt`, the system resolves the symlink and then opens `report.txt`.

You can view the target string stored by a symlink using:

```bash
readlink report-link.txt
ls -l report-link.txt
```

`readlink` reads the symlink's path content; it does not need to open the target file. `ls -l` usually displays an arrow `->` along with the target string for easy inspection.

### Symlinks can point to many kinds of targets

A symlink can point to a file or directory, to a path on another file system, or to a path that does not yet exist. The system does not require the target object to already exist when creating a symlink.

Examples:

```bash
ln -s /srv/releases/app-v3 current-app
ln -s ../shared/config.yaml config-link.yaml
```

The first symlink stores an absolute path. The second symlink stores a relative path. Both are path strings; the system only checks target resolution when an application accesses through the link.

## 4. Relative and absolute paths in symlinks

An absolute path starts from the root directory `/`. A relative path is interpreted based on the **directory containing the symlink**, not the current working directory of the process accessing the link.

Example structure:

```text
/srv/app/
├── releases/
│   └── v3/
│       └── config.yaml
└── current/
    └── config-link -> ../releases/v3/config.yaml
```

Because `config-link` is located in `/srv/app/current`, the target `../releases/v3/config.yaml` is resolved from the directory `/srv/app/current`, going up one level and then into `releases/v3/config.yaml`. It is not calculated from the directory the user is standing in inside a terminal.

Relative paths often allow moving an entire directory tree while keeping links working, provided the relative relationship between the symlink and the target is preserved. Absolute paths are easy to understand when the target has a fixed location, but they can break if the directory tree is moved to another machine or location.

## 5. Dangling links: symlinks whose targets cannot be resolved

A **dangling symlink** is a symlink whose target path currently cannot be resolved to an existing object. The symlink itself still exists as a separate object, but operations that open or access along the path usually fail.

Example:

```bash
ln -s missing.txt broken-link.txt
readlink broken-link.txt
cat broken-link.txt
```

`readlink` can still print `missing.txt`, because the target string is stored inside the symlink. However, `cat` reports file not found because the target path does not yet exist.

Dangling links can appear when:

- The target file or directory is deleted.
- The target is renamed or moved.
- A file system or volume containing the target is not mounted yet.
- A relative path becomes invalid after moving a directory tree.
- The symlink is created ahead of time to wait for a software release or configuration file to be deployed later.

A dangling link is not necessarily a sign of lost data. In some deployment workflows, a symlink may be created in advance or temporarily point to a version that is not ready yet. However, if an application expects the target to always exist, a dangling link is an error that needs investigation.

### When the target reappears

A symlink stores a path rather than a target inode. If that path is created again, the symlink can work again and point to the new object at the same path.

For example, `broken-link.txt` stores `missing.txt`. If `missing.txt` is later created, accessing through the symlink will open the newly created file. This is a key difference from hard links: a hard link continues referencing the original inode as long as the inode exists, whereas a symlink re-resolves the pathname on every access.

## 6. How do hard links and symlinks differ?

| Aspect | Hard link | Symbolic link |
| --- | --- | --- |
| Nature | Another directory entry pointing to the same object/inode | A separate object storing a target path string |
| Inode | Shares inode with the other names | Has its own inode for the symlink |
| File data | Does not copy data; same single content | Symlink only stores the path; data resides at the target |
| When deleting a name | Remaining hard links still access the object | Deleting the target can break the symlink |
| When renaming the target | Other hard links still access the same inode | Symlink can break because the old pathname no longer exists |
| Across file systems | Cannot create regular hard links across file systems | Can point to another file system if the path resolves |
| Pointing to a directory | Normally prohibited for users | Supported on common systems |
| Target does not exist yet | Cannot create a hard link to a nonexistent object | Can create a symlink to a nonexistent path |
| Resolution method | Look up directory entry and reference inode | Read pathname and continue path resolution |

The most important distinction: a hard link is another name for the same object; a symlink is a separate object that redirects path resolution to another pathname.

## 7. What happens when the target file is deleted or renamed?

Suppose there are three names:

```text
report.txt        -> inode 420
report-hard.txt   -> inode 420
report-link.txt   -> content "report.txt", inode 815
```

If `report.txt` is renamed to `report-v2.txt`:

- `report-v2.txt` still points to inode 420.
- `report-hard.txt` still points to inode 420.
- `report-link.txt` still stores the string `report.txt`, so it becomes a dangling link if that path no longer exists.

If a new file named `report.txt` is created afterward, the symlink can point to the new file. It does not automatically revert to inode 420.

For hard links, if `report-v2.txt` is deleted while `report-hard.txt` still exists, inode 420 still has one name. When both names are deleted, the link count drops to 0; if there are no remaining open file descriptors or other references, the system can reclaim the inode and data blocks.

## 8. Deleting a symlink is not the same as deleting the target

When running:

```bash
rm report-link.txt
```

the delete operation removes the symlink's directory entry and the symlink object itself. The target file `report.txt` is not deleted.

This is a rule to remember in system administration: deleting a regular symbolic link does not delete the file it points to. Similarly, `unlink("report-link.txt")` in a POSIX program removes the symlink name without following the link to delete the target.

Conversely, when using `cat`, `open()`, or many regular operations on a path ending in a symlink, the system follows the symlink to access the target. Specific behavior depends on the API and flags used; removal tools are generally designed to remove the specified link.

## 9. Commonly used commands and APIs

### Shell commands

| Command | Meaning |
| --- | --- |
| `ln source hard-name` | Create a new hard link to the same object as `source`. |
| `ln -s target link-name` | Create a symlink storing the path `target`. |
| `readlink link-name` | Read the symlink's target string. |
| `ls -li path` | List inodes and link information on common Unix systems. |
| `stat path` | View object metadata; note whether symlinks are followed. |
| `rm link-name` | Delete the specified name; if it is a symlink, delete the symlink. |

Example creating and inspecting both link types in a test directory:

```bash
mkdir link-demo
cd link-demo

printf 'hello filesystem\n' > original.txt
ln original.txt hard.txt
ln -s original.txt soft.txt

ls -li original.txt hard.txt soft.txt
readlink soft.txt
cat hard.txt
cat soft.txt
```

`original.txt` and `hard.txt` have the same inode. `soft.txt` has its own inode and stores the string `original.txt`. When reading `soft.txt`, the system follows the link to open `original.txt`.

### POSIX APIs

| API | Function |
| --- | --- |
| `link(oldpath, newpath)` | Create a new hard link to the object specified by `oldpath`, according to system rules. |
| `symlink(target, linkpath)` | Create a symlink at `linkpath` storing the string `target`. |
| `unlink(path)` | Remove a directory entry; if `path` is a trailing symlink, remove the symlink itself. |
| `stat(path, &st)` | Retrieve metadata after following a symlink at the final path component. |
| `lstat(path, &st)` | Retrieve metadata of the symlink itself at the final component, without following it. |
| `readlink(path, buf, size)` | Read the symlink's target string; returned data is not automatically NUL-terminated with `\0`. |

The difference between `stat()` and `lstat()` is very useful when writing file management tools. If you need to determine whether a path is a symlink, use `lstat()` and check the `S_ISLNK(st.st_mode)` macro. `stat()` usually returns the metadata of the target object, so it does not tell you whether the final component was a symlink.

Some APIs have `*at()` variants such as `linkat()`, `fstatat()`, or `unlinkat()` that allow operations relative to a directory file descriptor. They are useful when building programs that handle paths safely and reduce dependence on the current working directory.

## 10. Symlink chains, loops, and resolution errors

A symlink can point to another symlink. The system continues resolving each path until it finds the final object or encounters an error.

Example:

```text
latest -> current
current -> releases/v3
releases/v3 -> app-v3
app-v3 -> (real directory)
```

The path `latest` is resolved through multiple links before reaching the real directory. Symlink chains can be useful for version deployment layouts, but too many layers of links make diagnosis harder.

If symlinks form a loop, such as `a -> b` and `b -> a`, the system cannot find a final target. On Linux, resolution typically fails with the `ELOOP` error when the limit on symlink traversals is exceeded.

A path can also fail even when the symlink exists due to missing search permission on a directory along the path, an unmounted file system, a path component that is not a directory, or a nonexistent target name. Therefore, not every error opening a symlink is a dangling link.

## 11. Impact of hard links when editing files

Because hard links share the same inode, how a program updates content affects all linked names.

If a program opens the file and overwrites the inode's contents directly, every hard link sees the new content. However, some editors or deployment tools update files by creating a temporary file and then renaming the temporary file over the old name. In that case, the replaced name can point to a new inode, while the remaining hard link still points to the old inode.

Initial example:

```text
config.txt       -> inode 100
config-backup    -> inode 100
```

A tool creates a temporary file `config.tmp` with inode 200 and renames it to `config.txt`:

```text
config.txt       -> inode 200
config-backup    -> inode 100
```

After the operation, the two names are no longer hard links to the same inode. This is why hard links should not be treated as independent backups or assumed to be updated across all linked names by every file-saving method.

## 12. Notes on access permissions and path safety

Hard links share inode metadata. Changing permissions, owner, or content through one name affects the same object accessed through other hard link names. Creating an additional hard link does not create a separate set of permissions.

For symlinks, access permissions to data are typically checked on the target object and the directories along the path. Permissions on the symlink itself are generally not used in the same way as file permissions on many Unix systems; exact rules depend on the file system and operating system.

Privileged programs must be careful when operating through symlinks. If a program checks a pathname and then reopens that pathname, another process can swap the symlink between the two operations. This is a form of **TOCTOU (time-of-check to time-of-use)** vulnerability. For sensitive operations, you can use APIs based on directory file descriptors, non-following flags such as `O_NOFOLLOW` where appropriate, and verify the actually opened object with `fstat()`.

You should not inspect only the path string to conclude that an object lies within a safe directory. A symlink can lead outside the intended directory tree. Systems handling files must explicitly decide whether following symlinks is allowed and apply appropriate path resolution rules.

## 13. Procedure for diagnosing a broken link

When an application reports file not found through a path suspected to be a symlink, you can check in sequence:

1. **Confirm the final object is a symlink:** use `ls -l` or `lstat()`.
2. **Read the target string:** use `readlink` to find the exact pathname stored by the symlink.
3. **Determine how it is interpreted:** if it is a relative path, evaluate it from the directory containing the symlink.
4. **Check the target:** confirm the target file/directory exists with exact case and component names.
5. **Check mounts and permissions:** ensure the file system is mounted and the process has permission to traverse every directory along the path.
6. **Check link chains:** detect broken intermediate symlinks or loops.
7. **Check recent changes:** see if the target was renamed, deleted, or replaced during a deployment.

Example on Linux:

```bash
ls -l config-link
readlink config-link
namei -l config-link
```

`namei -l` shows each component along the path and its corresponding permissions, helping detect which directory component causes the error. This tool is commonly available on Linux; other operating systems can use equivalent tools.

## Key takeaways

- Directory entries link a name in a directory to a file system object; on Unix-like systems, inodes store metadata and data references.
- A hard link creates an additional name for the same inode. Deleting a name only decrements the link count; the object continues to exist while hard links or open references remain.
- A symbolic link is a separate object storing a pathname. It can point to a file, directory, another file system, or a nonexistent path.
- Relative paths in a symlink are interpreted from the directory containing the symlink; absolute paths start from `/`.
- A dangling symlink still exists, but its target cannot be resolved; if the target pathname is recreated, the link can work again.
- Hard links cannot be created across file systems and are normally disallowed for directories; symlinks are more flexible but depend on pathnames.
- `stat()` follows a trailing symlink, `lstat()` inspects the symlink itself, and `readlink()` reads the target string.
- Deleting a symlink removes the link, not the target file. When handling sensitive paths, pay attention to symlinks, directory permissions, and TOCTOU bugs.
