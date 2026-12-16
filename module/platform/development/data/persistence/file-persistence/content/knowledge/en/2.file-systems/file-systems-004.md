# Regular Files, Symbolic Links, and Hard Links

In a file system, a file's name and its data are two distinct concepts. A path such as `data/users.bin` helps the application locate an entry in a directory; that entry points to the object storing the actual data. One object can be accessed via multiple names, or one name can direct the application to a different path. Therefore, when working with Java NIO, it is necessary to distinguish between a **regular file**, a **symbolic link**, and a **hard link**.

The differences directly affect reading, writing, deleting, backing up, traversing directories, and protecting data. If an application treats every path as an independent file, it may accidentally modify data through another name, mistakenly delete a link target, or read data located outside the intended directory.

## Path Names and Data Objects

Imagine a directory as a place storing name entries. Each name entry links to an object in the file system. On many Unix-like systems, this object is described by an inode; on Windows/NTFS, there are corresponding structures and file identifiers. Implementation details vary, but a useful conceptual model is:

```text
Directory
  |
  +-- "report.bin" --------+
  |                        |
  +-- "report-copy.bin" ---+----> File object containing data
  |
  +-- "latest" ----------------> Symbolic link: "report.bin"
```

In the diagram, `report.bin` and `report-copy.bin` can be two hard names pointing together to one data object. `latest` is a symbolic link: its content is a path for the file system to resolve further. A symbolic link does not become a hard name of the object it points to.

Do not equate the inode model with all file systems. It is a common explanation on POSIX systems; on other systems, internal structures may differ. Java provides an API at an abstraction level to work with paths and attributes, while specific capabilities depend on the file system provider, operating system, and access permissions.

## Regular Files

A regular file contains a stream of bytes read or written by applications. Examples include text files, JSON, CSV, images, binary files, SQLite databases, and log files. A regular file is neither a directory nor a symbolic link itself.

A regular file can be accessed via multiple paths if multiple hard links exist. In that case, the paths are different names for the same object. Thus, a "file name" does not necessarily uniquely identify a single region of data.

In Java, `Files.isRegularFile(path)` follows symbolic links by default. If `path` is a symbolic link pointing to an existing regular file, the method can return `true`. To inspect the path entry itself without following symbolic links, pass `LinkOption.NOFOLLOW_LINKS` or read `BasicFileAttributes` with this option.

```java
boolean targetIsRegularFile = Files.isRegularFile(path);
boolean entryIsRegularFile = Files.isRegularFile(
    path,
    LinkOption.NOFOLLOW_LINKS
);
boolean entryIsSymbolicLink = Files.isSymbolicLink(path);
```

The first two variables answer different questions. The first asks whether the object the path resolves to is a regular file; the second asks whether the name entry itself is a regular file, without following symbolic links.

## Symbolic Links

A symbolic link is a file system entry containing a path to another entry. When a program accesses a symbolic link in the normal way, the operating system resolves the path stored in the link and then continues accessing the target.

For example, `current.json` might contain the relative path `versions/v3.json`. When opening `current.json`, the application receives the contents of `versions/v3.json`. If the link target is changed to `versions/v4.json`, the same path `current.json` leads to the new version.

Important characteristics:

- A symbolic link can point to a file or a directory, depending on the file system and platform.
- A link can point to a path on another file system or drive if the platform permits.
- A link can be created before the target exists. In that case, it is a **dangling link**; the link path still exists, but following the link finds no target.
- A link stores a path; it does not keep the target object alive. If the target is renamed or deleted, the link can become dangling.
- For a relative target path, the system resolves it relative to the directory containing the symbolic link, not the process's current working directory.

Symbolic links are useful when a stable name is needed for data whose location or version can change. For example, an application can use `config/current.json` pointing to the active configuration version file. However, the application must clearly define how to handle broken links or links pointing outside the data directory.

### Creating and Reading Symbolic Links in Java

```java
Path dataDir = Path.of("data");
Path target = dataDir.resolve("versions/v3.json");
Path link = dataDir.resolve("current.json");

Files.createDirectories(target.getParent());
Files.createSymbolicLink(link, Path.of("versions/v3.json"));

Path storedTarget = Files.readSymbolicLink(link);
System.out.println("Link points to: " + storedTarget);
```

`Files.createSymbolicLink(link, target)` creates a link at `link`, with the target specified by `target`. The example uses a relative target so the link can keep working if the entire `data` directory is moved with its structure intact. Relative targets are resolved from the directory containing the link.

Creating a symbolic link can fail due to lack of file system support, insufficient user permissions, or operating system policies. On some Windows configurations, creating links requires appropriate privileges or developer mode. Application code needs to handle `IOException`, `UnsupportedOperationException`, and permission errors instead of assuming the operation always succeeds.

## Hard Links

A hard link is an additional directory name pointing directly to the same file object as another name. It does not store a path to the original name. If `report.bin` and `report-copy.bin` are hard links to each other, both names access the same content and metadata of the same object.

Important characteristics:

- Reading or writing data through one name is visible when accessing through the other hard link name, because they share the same data object.
- Deleting one hard link name only removes that name. The data persists as long as another hard link name exists or a process still has the object open according to system rules.
- If the original name is deleted or renamed, the remaining hard link can still access the data. It does not need to resolve the original name.
- Hard links can normally only be created within the same file system/volume. They cannot be used to directly link two files on two different volumes.
- File systems generally disallow creating hard links to directories to avoid cycles in the directory structure. Detailed rules depend on the platform.
- Not every file system or Java provider supports creating hard links; access permissions can also restrict the operation.

Hard links are suitable when an extra name is needed for the same data on the same file system. They are not suitable for creating independent copies. If content is modified through `report-copy.bin`, the content observed through `report.bin` changes as well.

### Creating Hard Links in Java

```java
Path original = Path.of("data/report.bin");
Path alias = Path.of("data/report-copy.bin");

Files.createLink(alias, original);

boolean sameObject = Files.isSameFile(original, alias);
System.out.println("Same object: " + sameObject);
```

The parameter order of `Files.createLink` is the new name path first, existing object second: `createLink(link, existing)`. The target file must exist. If `existing` is a symbolic link, whether the hard link is created to the link itself or to its target depends on the implementation; avoid relying on this behavior if code must run consistently across multiple platforms. If the alias already exists, the system typically reports an error rather than overwriting automatically. Applications should handle already-existing files, denied permissions, cross-volume errors, and unsupported file systems.

`Files.isSameFile(a, b)` checks whether two paths identify the same file according to the file system's capabilities. This method is more useful than comparing `Path` strings, since two textually different paths can still point to the same object via a hard link or symbolic link.

## Comparing the Three Path Types

| Feature | Regular file | Symbolic link | Hard link |
|---|---|---|---|
| Nature | Object containing a byte stream | Entry containing a target path | Additional name for the same file object |
| When reading by path | Reads the file's content | Normally follows the link and reads the target | Reads the same content as the other linked name |
| When target is deleted | That name is no longer accessible | Link may become dangling | Remaining hard link names still access the data |
| Can point to a directory | Not applicable; itself is not a directory | Yes, depending on platform | Usually no |
| Can span volumes | Not a link relationship | Yes, depending on path and platform | No |
| Multiple names for same data | Possible via hard links | Multiple links can point to one target | Yes; names point directly to the object |
| Deleting one name | Removes name entry; data reclaimed per file system rules | Deletes the link itself, not the target | Removes one name; other hard links remain |
| Common pitfall | Overwriting or corrupting content | Target disappears or link leads out of scope | Assuming the alias is an independent copy and accidentally modifying shared data |

## Identifying Entry Types with Java NIO

`BasicFileAttributes` lets you read the type and several basic attributes. To distinguish the name entry itself from the target a link points to, use `LinkOption.NOFOLLOW_LINKS`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class InspectEntry {
    public static void inspect(Path path) throws IOException {
        BasicFileAttributes entry = Files.readAttributes(
            path,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );

        if (entry.isSymbolicLink()) {
            Path target = Files.readSymbolicLink(path);
            System.out.println("Symbolic link -> " + target);

            // Reading attributes by default follows the link to the target.
            try {
                BasicFileAttributes targetAttributes = Files.readAttributes(
                    path,
                    BasicFileAttributes.class
                );
                System.out.println("Target is regular file: "
                    + targetAttributes.isRegularFile());
            } catch (java.nio.file.NoSuchFileException e) {
                System.out.println("Link has no current target");
            }
        } else if (entry.isRegularFile()) {
            System.out.println("Regular file");
        } else if (entry.isDirectory()) {
            System.out.println("Directory");
        } else {
            System.out.println("Other entry type");
        }
    }
}
```

`isOther()` in `BasicFileAttributes` can help identify certain entry types that are not regular files, directories, or symbolic links, such as devices or pipes on supported platforms. Not every file system supplies all attribute types.

Note: the example above classifies the entry at the time `readAttributes` is called. If another process has permission to modify the directory concurrently, the entry can be replaced between inspection and opening. Inspecting attributes and then using the path does not form an atomic operation.

## Confusing Java Behaviors

### Default Methods May Follow Symbolic Links

Many `Files` operations operate on the target of a symbolic link by default. For instance, `Files.isRegularFile(path)`, `Files.isDirectory(path)`, `Files.size(path)`, and `Files.readAttributes(path, ...)` normally resolve links. When you need to check the link entry itself, use a specialized method like `Files.isSymbolicLink`, or pass `NOFOLLOW_LINKS` to APIs that support this option.

A confusing case is `Files.exists`:

```java
boolean targetExists = Files.exists(link);
boolean linkEntryExists = Files.exists(
    link,
    LinkOption.NOFOLLOW_LINKS
);
```

If `link` is a dangling symbolic link, `targetExists` can be `false`, while `linkEntryExists` is `true`. In addition, `Files.exists` can return `false` when existence cannot be determined due to permission or access errors. Therefore, do not interpret every `false` result as meaning the name entry is definitely absent.

### Deleting and Moving Links

`Files.delete(link)` deletes the symbolic link entry itself when the path is a symbolic link; it does not delete the target file. For a hard link, `Files.delete` removes the specified name; other hard links still access the same data. Data is only reclaimed by the system when no names or open references remain according to file system rules.

When moving a symbolic link with `Files.move`, the moved object is the link itself. When copying, by default `Files.copy` follows symbolic links and copies the target's content; pass `LinkOption.NOFOLLOW_LINKS` to request copying the link itself if supported by the provider. Explicitly choose this behavior in backup or directory synchronization workflows.

### Path Normalization Is Not Link Resolution

`Path.normalize()` only removes syntactically redundant path components, such as `.` or a reducible `..` pair. It does not access the file system and does not know whether a component is a symbolic link. `Path.toRealPath()` accesses the file system to obtain the resolved real path; by default, this operation follows symbolic links and requires the path to be resolvable.

`Files.isSameFile(a, b)` is useful when you need to know whether two paths refer to the same object. `BasicFileAttributes.fileKey()` can provide a file identification key if supported by the provider, but this value is opaque, may be `null`, and should not be stored as a persistent identifier across restarts or file systems.

### Directory Traversal May Encounter Symbolic Links

Tree traversal APIs require an explicit policy. `Files.walk` does not follow symbolic links by default. If `FileVisitOption.FOLLOW_LINKS` is requested, the program may enter external directory trees or encounter cycles due to links pointing back to parent directories. When following links, handle `FileSystemLoopException` and bound the traversal scope.

## Impact on Persistent Data Storage

These three entry types produce different behaviors when updating and recovering data.

**Writing through a hard link modifies shared data.** If `state.bin` and `state-alias.bin` are hard links, writing or truncating content through one name affects the other name. Therefore, hard links are not a mechanism for creating independent snapshots of mutable data.

**Atomically replacing one hard link name can detach that name from remaining aliases.** Suppose two names point to object A. The application writes temporary file B and moves B to replace `state.bin`. After the replacement succeeds, `state.bin` points to B, while `state-alias.bin` still points to A. This is an important distinction between overwriting content in place and replacing a name entry with a new object.

**Symbolic links can cause the application to write outside the data directory.** If the application opens `data/current.json` for writing and this entry is a link pointing to another location, a normal write operation may update the target. Never assume that because a path lies under the data directory, the final object also resides within that directory.

**Backups must decide whether to follow links.** If a backup tool follows symbolic links, the backup may include data outside the original directory tree or duplicate the same content in multiple places. If a backup preserves links as links, the link target may not exist on the recovery machine. If a backup uses hard links to save space, backup copies can share the same data and are not independent if one side is modified.

For data requiring reliable recovery, explicitly define whether backups store content, preserve links, or store link metadata. If snapshots are needed, use a snapshot mechanism or independent copies suited to the storage system; only use hard links for immutable data or when you fully understand how the backup tool handles modifications.

## Safety When Handling User-Supplied Paths

Symbolic links create an important risk: a path may appear to lie inside an allowed directory yet resolve elsewhere. For example, an application may only allow uploading files to `uploads/`, but someone with permission to create links in that directory could make `uploads/avatar.png` point to a file outside the storage area.

Several principles to reduce risk:

- Do not trust that `normalize()` or string `startsWith()` checks are sufficient to prevent escaping the root directory; syntactic checks do not resolve symbolic links.
- When links need to be checked, read attributes with `NOFOLLOW_LINKS` and explicitly decide whether links are permitted.
- Restrict write permissions on the data directory so untrusted actors cannot swap name entries between the time the application checks and opens the file.
- For sensitive operations in directories that another process might modify concurrently, consider `SecureDirectoryStream` if supported by the file system provider. This API permits operations relative to an already-open directory and reduces some risks of path swaps between steps.
- Do not use `toRealPath()` as an absolute guarantee against race conditions: the path can still be altered after the check.
- When deleting or cleaning up, clearly determine whether to delete the link or the target content. Avoid automatically following links in recursive operations unless there is an explicit policy.

## Choosing the Right Type for Each Need

| Need | Usually suitable choice | Reason |
|---|---|---|
| Storing JSON content, images, logs, or independent records | Regular file | Data is stored directly and lifecycle is easy to control |
| Having a stable name pointing to the current configuration version | Symbolic link | The target can be switched without changing the path used by the application |
| Having an extra name for the same data on one volume | Hard link | No need to copy content and does not depend on the original name |
| Creating an independent backup that can be modified separately | Real copy or suitable snapshot | Hard links share data and are not independent |
| Referencing a shared directory or changeable location | Symbolic link, if policy permits | Can point to a directory or another location |
| Storing data updated by multiple processes | Choose an appropriate storage mechanism and locking; often consider a database | Link types do not themselves provide transactions or write coordination |

Before choosing, answer three questions: does the application need to share **data** or only share a **path**; when one name is deleted, should the data remain or disappear; and during backup/recovery, should link relationships be preserved or independent content created? These answers help avoid using links as copies or transaction mechanisms that they do not provide.

## Conclusion

A regular file holds a byte stream. A symbolic link stores a path and resolves to the target when the application follows the link. A hard link is another name for the same data object, so the names share content. In Java, use `Files.isSymbolicLink`, `BasicFileAttributes`, `LinkOption.NOFOLLOW_LINKS`, `Files.readSymbolicLink`, `Files.createSymbolicLink`, `Files.createLink`, and `Files.isSameFile` according to the question you need to answer. When writing, deleting, traversing, or backing up critical data, always determine clearly whether the operation acts on the name entry, the link, or the target object.
