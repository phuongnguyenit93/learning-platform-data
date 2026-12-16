# Distinguishing File Names, File Identifiers, and Open File Handles

When working with files in Java, we typically use a `Path` to point to data and then open the file using `Files`, `FileChannel`, or an I/O stream. This style makes it easy to think that the file name, the file itself, and the open object are all the same thing. On a file system, they are three distinct concepts.

A name such as `records/current.log` is a name entry in a directory. A file identifier describes the object that the name entry currently points to in the file system. When a program opens a file, the operating system allocates an access resource, commonly represented by a file descriptor or handle; Java wraps that resource in `FileChannel`, `InputStream`, `OutputStream`, or a similar object. These three concepts have different lifecycles and behaviors when a file is renamed, replaced, linked, or updated by another process.

In module **DATA_PERSISTENCE_FILE_PERSISTENCE**, distinguishing them is foundational for designing persistent file storage with `Path`, `Files`, record formats, and directory organization. Decisions about atomic writes, `fsync`, cross-process locking, integrity control, crash recovery, and backups all depend on the application knowing accurately which name, which data object, and which handle it is operating on.

## 1. Three Concepts to Separate

### File Name and Path

A file name is the name of an entry in a directory, such as `records.log`. A `Path` describes how to traverse the directory tree to locate that entry, such as `data/records/records.log` or `D:/app-data/records/records.log`.

In Java, `Path` is an object representing a path according to the rules of the corresponding `FileSystem`. It is neither the file content nor an open handle. A `Path` can be created even when the file does not yet exist:

```java
import java.nio.file.Path;

// Path.of(...) is available since Java 11.
Path path = Path.of("data", "records", "records.log");
System.out.println(path.getFileName()); // records.log
System.out.println(path.toAbsolutePath());
```

Relative paths are interpreted based on the process's current working directory. Consequently, the same string `data/records/records.log` can point to different locations when the application is launched from different directories.

Some operations on `Path` only transform its representation:

- `normalize()` removes `.` components and collapses some `..` pairs according to path syntax. It does not need to access the file system and does not prove that two normalized paths refer to the same object.
- `toAbsolutePath()` constructs an absolute path based on the current working directory if the initial path is relative. It does not necessarily check whether the file exists.
- `toRealPath()` requires resolving the path on the file system. By default, this operation follows symbolic links and requires the path to be resolvable.

Example:

```java
Path relative = Path.of("data", "records", "..", "records.log");
Path normalized = relative.normalize();
Path absolute = normalized.toAbsolutePath();

System.out.println(normalized);
System.out.println(absolute);
```

`normalized` can be simplified to `data/records.log`, but that result is only a syntactically normalized path representation. If directories contain symbolic links, mount points, or undergo concurrent modifications, actual resolution still depends on the file system.

File names also do not share a universal rule across all operating systems. Some file systems are case-sensitive while others are not; Unicode normalization rules and valid characters can also vary. You should not assume `Report.txt` and `report.txt` are always two separate files or always the same file.

### File Object Identifier

A file identifier is how the file system identifies the data object that a name entry references. Depending on the system, the identifier may relate to an inode, a file ID, or another internal key. Java does not provide a single global, stable, long-term storable identifier format across all file systems.

Crucially, a single file object can have multiple names:

- **Hard link:** two name entries within the same file system scope can reference the same file object. Writing through one name changes the content visible through the other name.
- **Symbolic link:** a name entry containing a reference to another path. When following a symbolic link, the application typically accesses the object at the link's target.
- **Rename:** a name entry can be moved to another name while the data object remains the same object.
- **Replacement:** a path can be bound to a new file object. The path name stays the same, but the object found by the next open operation has changed.

Thus, a path is a way to find an object through the file system's namespace; it is not an immutable identifier of the object.

### Open Object

When a program opens a file, the operating system creates an access resource bound to the object found at the time of opening. In Java, that resource is represented via `FileChannel`, `SeekableByteChannel`, `InputStream`, `OutputStream`, or another API.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "records.log");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    System.out.println("Size seen through channel: " + channel.size());
    // Read data via the channel within the scope of the open resource.
}
```

`FileChannel` is a live access object inside the program. It has its own state such as the current read/write position and can be used to read, write, lock, or sync data according to supported APIs. Closing the channel releases the associated resource. Keeping a `Path` variable afterward does not keep the channel open; conversely, closing the channel does not delete the file name entry.

## 2. Comparison Table

| Aspect | File name/path (`Path`) | File object identifier | Open object (`FileChannel`, stream...) |
|---|---|---|---|
| Answers the question | Where to find the file? | Which data object is it? | Which resource is the program using to access the file? |
| Scope | Directory namespace | File system's identification mechanism | One open instance or access resource |
| When created | Can be created purely from a path string | When the file system has a corresponding object | When the open operation succeeds |
| Can exist before the file exists | Yes | No existing object to identify | Cannot open for reading if the file does not exist; can create new with appropriate options |
| Effect of renaming | The old path may no longer find the file | The object may remain the same | An open handle may remain bound to the old object, depending on the platform |
| Effect of replacing the file at the same path | The `Path` string does not change | The new object has a different identifier | An old handle may still access the previously opened object |
| End of lifecycle | When the Java object is no longer referenced or its processing scope ends | When the object is reclaimed by the file system according to its rules | When the channel/stream closes or the resource is reclaimed by the system |

Do not use these three concepts interchangeably in design. For instance, saving a path string in configuration only saves the intended location; it does not guarantee that on the next run the path will still point to the exact same content that existed today.

## 3. A Path Can Point to the Same or a Different Object

Suppose the data directory has the following structure:

```text
application-data/
  records.log
  records-current.log
  records-link.log
```

`records-current.log` could be a hard link to `records.log`; `records-link.log` could be a symbolic link pointing to `records.log`. Three different paths can lead to the same object depending on how the file system handles links.

Java provides `Files.isSameFile(...)` to check whether two existing paths reference the same file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean refersToSameFile(Path first, Path second) throws IOException {
    return Files.isSameFile(first, second);
}
```

This method may need to access the file system and can throw `IOException`, for example when one of the paths cannot be checked. It is useful for comparing two paths at check time, but it does not lock the file system to guarantee that the relationship will not change immediately after the method returns.

`Files.readAttributes(...)` allows reading basic attributes, including `fileKey()`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Object readFileKey(Path path) throws IOException {
    BasicFileAttributes attributes = Files.readAttributes(
            path,
            BasicFileAttributes.class);
    return attributes.fileKey();
}
```

`fileKey()` is an opaque value supplied by the provider. This value can be `null`; if present, it should only be used within the scope and guarantees defined by that provider. Do not treat it as a permanent unique ID, store it in a database, and expect it to remain usable after migrating drives, copying files, restoring backups, or changing file systems.

For example, when copying `records.log` to a backup directory, the copy is usually a new file object even though its byte content is identical. Conversely, when creating a hard link, two paths can reference the same object. Comparing content, comparing paths, and comparing object identifiers are three distinct checks.

## 4. How Do Symbolic Links and Hard Links Affect This?

### Symbolic Links

A symbolic link is a name entry pointing to another path. When an application opens a symbolic link in the normal way, the system resolves the path stored in the link and then accesses the target object. The target can be moved, replaced, or cease to exist; in that case the path through the symbolic link may fail to resolve.

Java allows checking whether a path is a symbolic link using `Files.isSymbolicLink(path)`. When reading attributes, you can pass `LinkOption.NOFOLLOW_LINKS` to request not following the link during the attribute operation:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspectLink(Path path) throws IOException {
    if (Files.isSymbolicLink(path)) {
        System.out.println("This is a symbolic link");
    }

    BasicFileAttributes attributes = Files.readAttributes(
            path,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS);
    System.out.println("Entry type: " + (attributes.isSymbolicLink()
            ? "symbolic link"
            : "not a symbolic link"));
}
```

Checking for a symbolic link before opening a file does not eliminate all concurrent modification risks. Another process can swap the name entry between the check step and the open step. This is a form of TOCTOU (*time of check to time of use*) bug: the inspected object and the used object may no longer be the same.

### Hard Links

A hard link is an additional name entry pointing directly to the same file object as another name. Deleting a hard link usually only removes that name entry; the data remains if another hard link exists or an open handle keeps the object alive according to system rules. Not every file system or permission level supports creating hard links in the same way.

Because multiple names can reference the same object, checking only one name and concluding nobody else is accessing the data is unsafe. When managing critical data, the application needs to understand the link policy and ownership of the data directory.

## 5. What Happens When a File Is Renamed or Replaced?

Renaming typically changes a name entry in a directory. On file systems that support atomic operations within the same file system, a rename can cause readers to see either the old name or the new name at the operation boundary. However, exact behavior when the target already exists and durability of directory changes depend on the platform and API options.

A data-saving workflow often uses a temporary file and then replaces the target file:

```text
1. Write new version to records.tmp
2. Finish writing and request syncing temporary file content
3. Move records.tmp to records.log
4. When high durability is required, handle directory metadata syncing per platform capability
```

Suppose process A opened `records.log` before process B replaced that path with a new file. On many Unix-like systems, A's handle may continue referencing the old object, while a new open of `records.log` will access the new object. On Windows, whether an open file can be renamed or deleted also depends on how the handle was opened and sharing modes. Never assume all operating systems behave identically.

The practical consequence is that one process can continue reading old content via an open channel while another process has already published a new version at the path. If the application needs all processes to observe the same version, an explicit coordination protocol is required: locking, version numbers, change notifications, or a workflow to close and reopen resources.

## 6. An Open Channel Is Not a Path

When opening a `FileChannel`, the application creates an access resource. The channel can maintain its own read/write position and perform operations on the already opened object. If the program keeps the `Path` and calls `Files.readString(path)` at a later time, that operation resolves the path at the new point in time; it may find a different object if the name entry was replaced.

Example illustrating the difference in resolution timing:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readFromOpenedChannel(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (size > Integer.MAX_VALUE) {
            throw new IOException("File is too large for this example");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                break;
            }
        }
        buffer.flip();
        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    }
}

static byte[] readByResolvingPathAgain(Path path) throws IOException {
    return Files.readAllBytes(path);
}
```

The two functions above can read two different versions if the path is replaced between the two opens. The first function reads through an already opened channel; the second asks the file system to resolve the path again when called. The example uses a byte array to make the idea clear; for large files, read chunk by chunk with a buffer rather than allocating the entire file size.

Open resources also have their own state and limitations:

- A channel can have a current position; read/write operations using this position can interfere with each other if multiple threads share the same channel.
- File locks, if created via `FileChannel`, are tied to the resource and platform locking rules. Closing the channel releases associated locks.
- A closed channel cannot be reused; the application must reopen the resource if access is needed.
- Closing a channel releases the handle; it does not mean deleting the file or deleting records.

## 7. Check-Then-Open Risk: TOCTOU

An error-prone code pattern is checking that a file exists, checking permissions, or checking for a symbolic link, and only then opening it:

```java
if (Files.exists(path) && !Files.isSymbolicLink(path)) {
    // Another process can change the name entry here.
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        // Read data.
    }
}
```

The window between checking and opening creates an opportunity for another process to replace the name entry. Thus, the check result is not a guarantee about the object that will be opened afterward.

For normal data in an application-owned directory, approaches can include:

1. Open the resource directly with appropriate options and handle exceptions if the operation fails.
2. Read attributes of the resource or path within the same workflow, and verify data after opening when the API and platform permit.
3. Use a data directory with controlled access permissions, preventing untrusted actors from replacing name entries.
4. For sensitive operations in directories that may be modified concurrently, consider directory-relative APIs such as `SecureDirectoryStream` if supported by the provider; do not assume this API is always available.

`toRealPath()` helps resolve a path at call time, but if the application subsequently reopens the path string, it can still encounter concurrent modification. Converting a path to absolute or canonical form does not by itself produce a safe handle and does not eliminate TOCTOU.

## 8. Applying This to Persistent Storage Design

When designing a file store, clearly define the responsibilities of each concept:

| Task | Concept to focus on | Design questions |
|---|---|---|
| Storing data location in configuration | `Path` or path string | Which directory is a relative path anchored to? Who has permission to modify the directory? |
| Detecting whether two names point to the same object | File identifier, `Files.isSameFile` | Do the two name entries refer to the same object at check time? |
| Checking object attributes | `BasicFileAttributes`, `fileKey()` | Does the provider supply a file key and what are its guarantees? |
| Reading/writing a data version | Open `FileChannel` or stream | Which version is the channel accessing? When must it be closed and reopened? |
| Atomic update | Temporary file, move/rename | Can already-open readers continue seeing the old version? |
| Coordinating multiple processes | `FileLock` and version protocol | Do all processes follow the same locking convention? |
| Crash recovery | Records, backups, and metadata | Does the current path point to a verified copy? |

### Example: Reading a Record by Version

Suppose the application stores the active record at `records/current.json`. One component may open the file and hold a channel to read. Meanwhile, a writer component creates a temporary file and replaces `current.json` with a new version.

If the reader keeps the old channel, it may continue reading the version it already opened. A new reader opening `current.json` after replacement can read the new version. If the application needs to avoid having two components silently process different versions, a version number can be included inside the record content, for example:

```json
{
  "formatVersion": 1,
  "recordVersion": 42,
  "updatedAt": "2026-12-09T02:00:00Z",
  "payload": {
    "state": "active"
  }
}
```

When reading, the application checks `formatVersion` and `recordVersion`, then associates this version with the state loaded in memory. When writing, the application can verify the underlying version has not been changed by another process before publishing the new version. Version comparison does not replace locking or atomic operations; it adds an application-layer conflict-detection mechanism.

### Managing Resource Lifecycles

Scope channels and streams with `try-with-resources` to ensure resources are closed upon completion:

```java
try (FileChannel channel = FileChannel.open(
        Path.of("data", "records.log"),
        StandardOpenOption.READ)) {
    // Perform necessary read operations.
}
```

Avoid keeping channels open longer than necessary if the application frequently replaces files, needs to release locks, or runs on platforms that restrict renaming/deleting open files. If the design intentionally holds long-lived channels, it must specify how to detect stale versions, how to close and reopen, and how to coordinate with writers.

## 9. Common Misconceptions

| Misconception | Reality |
|---|---|
| `Path` is the file itself | `Path` only represents how to locate a name entry in the file system |
| Two different paths are always two different files | Hard links or symbolic links can make multiple paths lead to the same object |
| Two identical path strings always point to the same data over time | The name entry can be replaced between two accesses |
| `fileKey()` is a permanent ID | The value can be null, is provider-dependent, and is not a portable long-term storage identifier |
| Renaming a file automatically updates all `Path` objects in the program | `Path` objects do not automatically track file system changes |
| An open channel always reads the latest content at the path | A channel may remain bound to the object opened before the path was replaced |
| `toRealPath()` eliminates all path race conditions | The path can still change after resolution and before opening |
| Closing a channel deletes the file | Closing a channel releases the access resource; name entries and data are managed separately |

## 10. Checklist When Handling Critical Files

- [ ] Determine which directory relative paths are anchored to; prefer passing an explicit `Path` into storage components.
- [ ] Do not use string comparison or `normalize()` to conclude that two paths refer to the same object.
- [ ] When comparing two existing name entries, consider `Files.isSameFile()` and handle `IOException`.
- [ ] Do not rely on `fileKey()` as a permanent identifier or one portable across systems.
- [ ] Decide whether the application permits symbolic links or hard links inside the data directory.
- [ ] Understand that an open channel may remain bound to an older version when the file name is replaced; verify behavior on the deployment OS.
- [ ] Use `try-with-resources` to close channels and streams promptly.
- [ ] Avoid relying on a path check at one point in time to guarantee the object opened at a later time.
- [ ] Design locking and version numbers if multiple processes can read or write concurrently.
- [ ] Test renaming, replacement, symbolic links, hard links, and concurrent opens on the target file system.

## 11. Self-Check

1. Why can `Path.of("data/records.log")` still be created when the file does not yet exist?
2. Under what circumstances can two different paths reference the same file object?
3. How do `Files.isSameFile()` and comparing two path strings answer two different questions?
4. Why should `fileKey()` not be stored as a permanent ID for a record in a backup system?
5. If process A already has an open channel and process B replaces the file at the same path, which versions can A and a newly opened reader see?
6. Why can checking `Files.exists()` before calling `FileChannel.open()` create a TOCTOU bug?
7. When does an application need to close and reopen a channel after an atomic update?

A reliable file storage system must distinguish location, object, and access resource. `Path` helps the application find a name entry; the file system decides which object that name entry currently references; a channel or stream holds the resource the program has opened. During renaming, replacement, linking, or concurrent access, these three layers can change independently. Understanding those boundaries helps the application avoid reading the wrong version, coordinate multiple processes accurately, and build safer write and recovery workflows.
