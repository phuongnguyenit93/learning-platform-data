# Copying, Moving, and Renaming Files

## 1. Three Operations and Their Purposes

In Java, `Path` represents the location of a file or directory, while `Files` provides operations on the filesystem. When organizing persistent data, applications often need to copy a backup, move data to another directory, or rename a file after completing a write.

These three operations serve different purposes:

- **Copy:** creates a new entry from the content of the source entry; after copying, the source still remains.
- **Move:** transfers the source entry to a target path; upon success, the source path is no longer the location of that entry.
- **Rename:** a special case of moving where the new path is typically in the same directory, changing only the entry's name.

The primary APIs are:

| Need | API |
| --- | --- |
| Copy a file | Files.copy(source, target, options...) |
| Move a file | Files.move(source, target, options...) |
| Rename a file | Files.move(source, target, options...) |
| Create parent directories | Files.createDirectories(path) |
| Check if same entry | Files.isSameFile(path1, path2) |
| Check existence | Files.exists(path) or Files.notExists(path) |

Do not treat copy, move, and rename as operations with identical guarantees. Copy generally creates new data and can leave a partial target on failure. Move may simply rename metadata within the same filesystem, or it may have to copy and delete the source when crossing filesystem boundaries. Atomic renaming also depends on the filesystem provider.

## 2. Preparing the Target Path

Before performing operations, determine the source and target paths using Path. Avoid constructing paths by concatenating strings with slashes because separators and path rules vary across operating systems.

~~~java
import java.nio.file.Path;

Path source = Path.of("data", "tasks", "task-001.json");
Path target = Path.of("backup", "tasks", "task-001.json");
~~~

If the target's parent directory does not yet exist, Files.copy and Files.move do not automatically create the entire parent directory tree. You can create it beforehand with:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void ensureParentDirectory(Path target) throws IOException {
    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Target path has no parent directory");
    }
    Files.createDirectories(parent);
}
~~~

createDirectories creates any missing parent directories. If the directory already exists, the operation does not fail for that reason alone. However, if a component with the same name is a regular file or the application lacks permission to create directories, the method can still throw IOException.

Normalize the path and verify it lies within the permitted data area before using user-supplied keys to build paths. normalize() removes redundant components such as dots and resolves double dots syntactically, but does not by itself resolve symbolic links or access permissions.

## 3. Copying Files with Files.copy

The simplest approach is calling Files.copy(source, target):

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void copyFile(Path source, Path target) throws IOException {
    ensureParentDirectory(target);
    Files.copy(source, target);
}
~~~

If the target does not exist, Java creates the target file and copies the content. If the target already exists, the operation fails by default instead of overwriting. This behavior prevents accidentally losing an existing dataset.

### 3.1. Overwriting the Target File

If policy allows replacing an existing target, use StandardCopyOption.REPLACE_EXISTING:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void copyAndReplace(Path source, Path target) throws IOException {
    ensureParentDirectory(target);
    Files.copy(
            source,
            target,
            StandardCopyOption.REPLACE_EXISTING);
}
~~~

When using REPLACE_EXISTING, the entry at the target path may be replaced. If the target is a symbolic link, replacement affects the link itself at the target path per provider rules; do not assume the content pointed to by the link will be updated. When the target is a non-empty directory, replacement usually cannot proceed and may throw an error.

Copy is not an atomic operation. If copying fails, the target file may have already been created or contain partial content. Therefore, for critical data, do not copy directly over a file currently being read by readers. Copy to a temporary file, verify, and publish with an appropriate move operation.

### 3.2. Copying Attributes with COPY_ATTRIBUTES

By default, copying focuses on content and does not guarantee preserving all source attributes. If you need to keep certain attributes such as last modified time, you can use StandardCopyOption.COPY_ATTRIBUTES:

~~~java
Files.copy(
        source,
        target,
        StandardCopyOption.COPY_ATTRIBUTES);
~~~

Attribute copying depends on the filesystem and provider. Which attributes are supported and their precision when copied can vary across platforms. Do not assume that access permissions, owner, ACLs, extended attributes, or all metadata are preserved. If the application relies on a specific attribute, re-read the attribute after copying and test on the deployment environment.

### 3.3. Handling Symbolic Links

A symbolic link is an entry pointing to another path. When copying data containing symbolic links, decide whether the application wants to copy the target content the link points to or copy the link itself.

The LinkOption.NOFOLLOW_LINKS option requests not following symbolic links when copying the source. For example:

~~~java
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;

Files.copy(
        source,
        target,
        LinkOption.NOFOLLOW_LINKS,
        StandardCopyOption.COPY_ATTRIBUTES);
~~~

Support for copying the symbolic link itself depends on the provider and operating system. If the application needs to back up link structures accurately, test on the target system and clearly define how to handle broken links, links pointing outside the data directory, or link cycles.

### 3.4. Copying Directories

A single call to Files.copy(sourceDirectory, targetDirectory) does not automatically copy the entire directory tree. When the source is a directory, the API creates an empty target directory; child entries must be traversed and copied individually.

You can use Files.walkFileTree to copy recursively:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;

static void copyDirectory(Path sourceRoot, Path targetRoot)
        throws IOException {
    Path source = sourceRoot.toAbsolutePath().normalize();
    Path target = targetRoot.toAbsolutePath().normalize();

    if (target.startsWith(source) || source.startsWith(target)) {
        throw new IOException("Source and target directories must not be nested");
    }

    Files.walkFileTree(source, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult preVisitDirectory(
                Path directory, BasicFileAttributes attrs)
                throws IOException {
            Path relative = source.relativize(directory);
            Path destination = target.resolve(relative);
            Files.createDirectories(destination);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs)
                throws IOException {
            Path relative = source.relativize(file);
            Path destination = target.resolve(relative);
            Files.createDirectories(destination.getParent());

            Files.copy(
                    file,
                    destination,
                    LinkOption.NOFOLLOW_LINKS,
                    StandardCopyOption.COPY_ATTRIBUTES);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

By default, walkFileTree does not follow directory symbolic links. The example above requests copying each entry without following symbolic links; if the provider does not support copying links, the operation may fail. This illustrative code does not yet handle merging into a target tree that already contains data, name collisions, partial failures, or full-tree recovery. For critical backups, copy into a new generation directory, verify it, and only then publish.

If the source tree changes during traversal, the copy may contain data from different points in time. To create a consistent backup, lock writers, use immutable snapshots, or use a storage-system snapshot mechanism.

## 4. Moving Files with Files.move

Moving a file to a new path:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void moveFile(Path source, Path target) throws IOException {
    ensureParentDirectory(target);
    Files.move(source, target);
}
~~~

Upon success, the source entry is moved to the target path. If the target already exists, the operation fails by default. To replace the entry at the target path, you can use REPLACE_EXISTING:

~~~java
import java.nio.file.StandardCopyOption;

Files.move(
        source,
        target,
        StandardCopyOption.REPLACE_EXISTING);
~~~

Do not use the overwrite option unless it is clearly defined which data is allowed to be replaced. In particular, if the target is a directory or contains data that must be kept, replacement may fail or cause data loss per application policy.

### 4.1. Moving Within the Same Filesystem

When source and target are on the same filesystem, the provider can usually perform the move by changing the entry's name or location in the filesystem. This is typically faster than copying all content.

However, do not rely on the assumption that every same-filesystem move is atomic. If atomicity is required, request it explicitly with StandardCopyOption.ATOMIC_MOVE and handle the case where the provider does not support it.

### 4.2. Moving Across Different Filesystems

If source and target lie on two different filesystems, a simple rename may not be possible. The provider may have to copy data to the target and then delete the source. This behavior is provider-dependent and does not carry the same atomic guarantee as a rename within the same filesystem.

When a non-atomic move fails, the state of source and target may not be fully deterministic: the target may have been partially created, and the source may still exist or may have been deleted depending on timing and provider. Therefore, for critical data, use a verifiable data-transfer workflow:

1. Copy the source to a temporary location on the target filesystem.
2. Verify size, checksum, and data structure.
3. Synchronize data if durability requirements demand it.
4. Publish the target using an appropriate move/rename.
5. Delete the source only after the target has been verified and committed.
6. Record the outcome so processing can resume or recover if the process stops mid-way.

Never delete the source right after starting a copy. If the application loses power or runs out of space mid-transfer, both the complete copy and the source data could be lost.

## 5. Renaming Files with Files.move

Java does not have a separate Files.rename method. Renaming is a move operation to a new path, usually in the same directory:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path renameFile(Path source, String newName)
        throws IOException {
    Path parent = source.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Could not determine parent directory");
    }

    Path target = parent.resolve(newName);
    return Files.move(source, target);
}
~~~

For example, renaming draft.json to published.json in the same directory:

~~~java
Path source = Path.of("data", "draft.json");
Path target = source.resolveSibling("published.json");

Files.move(source, target);
~~~

If the target name already exists, move fails by default. When replacement is desired, decide whether to use REPLACE_EXISTING. Avoid building new names from unvalidated strings; file names may contain path components or OS-reserved names.

## 6. Atomic Moves with ATOMIC_MOVE

For persistent storage, a common pattern is writing a new version to a temporary file and renaming it so readers see either the old version or the new version. The StandardCopyOption.ATOMIC_MOVE option requests that the move be performed as an atomic operation according to the provider's capability.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void atomicMove(Path source, Path target) throws IOException {
    Files.move(
            source,
            target,
            StandardCopyOption.ATOMIC_MOVE);
}
~~~

If the provider does not support atomic operations, Java throws AtomicMoveNotSupportedException. When atomicity is a strict requirement, the application should fail and preserve the source data rather than silently performing a non-atomic move.

### 6.1. Behavior When the Target Already Exists

When using ATOMIC_MOVE, other move options may be ignored. If the target path already exists, whether replacement succeeds or fails depends on the provider. Consequently, you cannot assume combining ATOMIC_MOVE with REPLACE_EXISTING will behave identically across all operating systems and filesystems.

If the application needs to replace an existing file, test the exact provider and deployment environment. You can design a protocol using unique generation names and then updating a manifest/pointer with a verified atomic operation. This reduces reliance on the behavior of replacing an existing target name.

### 6.2. Atomic Move Does Not Mean Data Is Durable

Atomicity and durability are two distinct guarantees:

- Atomic move concerns the name/location change being observed as a single step.
- Durability concerns whether content and metadata survive power loss or operating system restart.

An atomic move does not automatically guarantee content has been synced to the storage device. If snapshots must be protected against power failures, sync the temporary file's content before publishing and consider syncing directory metadata after renaming using a platform-appropriate mechanism.

## 7. Temporary File Replacement Pattern

A common pattern for a snapshot is:

1. Create a temporary file in the same directory as the target file.
2. Copy or write the entire new content into the temporary file.
3. Verify size and checksum.
4. Call FileChannel.force(true) if syncing file data and metadata is required.
5. Move the temporary file to the target name using ATOMIC_MOVE.
6. Clean up the temporary file if the operation fails.

The following example illustrates copying a source file to a temporary file and publishing via atomic move. The example requires the provider to support atomic move and assumes source content does not change during the copy.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void copyAndPublish(Path source, Path target) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target path has no parent directory");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(
            parent, "." + absoluteTarget.getFileName() + ".", ".tmp");
    boolean published = false;

    try {
        Files.copy(
                source,
                temporary,
                StandardCopyOption.REPLACE_EXISTING,
                StandardCopyOption.COPY_ATTRIBUTES);

        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            channel.force(true);
        }

        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Could not publish copy via atomic move", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

This pattern keeps the current target version intact until the temporary file is ready to publish. However, if the target already exists, atomic move behavior depends on the provider. Choose a unique generation naming strategy or verify replacement behavior on the deployment environment. If stronger integrity guarantees are needed, verify the temporary file's checksum before moving.

For a source being written by another process, copying may capture inconsistent content. Coordinate with locking or create an immutable snapshot before copying.

## 8. Distinguishing Important Options

Options are passed as CopyOption instances:

| Option | Used With | Meaning |
| --- | --- | --- |
| StandardCopyOption.REPLACE_EXISTING | copy, move | Allows replacing an existing target entry per operation/provider rules |
| StandardCopyOption.COPY_ATTRIBUTES | copy | Requests copying file attributes supported by the provider |
| StandardCopyOption.ATOMIC_MOVE | move | Requests an atomic move operation |
| LinkOption.NOFOLLOW_LINKS | copy | Does not follow a source symbolic link when copying |

Not every option applies to every API. COPY_ATTRIBUTES is not a move option; ATOMIC_MOVE is not a copy option. When combining ATOMIC_MOVE with other options, remember that the provider may ignore the remaining options.

## 9. Checking Source and Target Before Operating

Before copying or moving, the application can check existence, entry type, and access permissions:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void validateCopySource(Path source) throws IOException {
    if (Files.notExists(source)) {
        throw new IOException("Source not found: " + source);
    }
    if (!Files.isRegularFile(source)) {
        throw new IOException("Source is not a regular file: " + source);
    }
    if (!Files.isReadable(source)) {
        throw new IOException("No read permission on source: " + source);
    }
}
~~~

Checks such as exists, isRegularFile, and isReadable only reflect state at the time of inspection. The file may be deleted or modified, or permissions may change before the subsequent operation occurs. Therefore, you must still handle exceptions from Files.copy or Files.move.

If you need to determine whether two paths point to the same file, use Files.isSameFile(path1, path2) when both exist and the provider supports identification. Comparing path strings or calling normalize() is insufficient to prove two paths refer to the same entry, especially when symbolic links are involved.

## 10. Common Exceptions

| Exception | Common Cause | Handling Approach |
| --- | --- | --- |
| NoSuchFileException | Source or parent directory does not exist | Verify paths and directory creation order |
| FileAlreadyExistsException | Target already exists and replacement is disallowed | Choose another name or an explicit replacement policy |
| DirectoryNotEmptyException | Replacing or deleting a non-empty directory | Define merge/cleanup content policy |
| AccessDeniedException | Insufficient permissions or entry is held by OS | Check permissions and file handle status |
| AtomicMoveNotSupportedException | Provider does not support atomic move | Report error if atomicity is required or use another protocol |
| FileSystemException | Filesystem, device, name, or entry state error | Record getFile() and getReason() for diagnostics |
| IOException | General I/O, device, or capacity error | Keep source, verify target, and recover per protocol |

Do not catch all exceptions and ignore them. If a copy fails midway, the target may already contain partial data. If a move fails in a non-atomic scenario, the state of source and target may need to be re-checked before retrying.

## 11. Limitations to Remember When Copying and Moving

### 11.1. Copy Does Not Automatically Create a Consistent Snapshot

If one process writes to the source while another copies it, the copied content may not correspond to a single business point in time. Lock writers, create an immutable snapshot, or use a filesystem snapshot mechanism.

### 11.2. Copying Directories Requires Recursive Traversal

Files.copy on a directory does not recursively copy the contents inside. Applications must use walkFileTree and clearly define handling for symbolic links, permissions, special files, and per-entry errors.

### 11.3. Cross-Filesystem Moves Do Not Have the Same Guarantees as Renames

Do not assume a move between two volumes is an atomic rename. When transferring critical data, copy to the target, verify, publish, and delete the source only at the very end.

### 11.4. Atomic Move Is Not a Multi-File Transaction

An atomic move publishes only a single entry at the target path. If an application needs to update data, indexes, and manifests together, design an additional commit protocol, journal, or generation-based snapshot scheme.

### 11.5. Data Sync and Directory Sync Are Separate Concerns

FileChannel.force(true) requests syncing file content and metadata. It does not automatically guarantee directory metadata after a rename is durable. If power-loss protection is required, consider syncing the directory using platform-appropriate mechanisms and testing on real storage hardware.

## 12. Testing Copy, Move, and Rename

Test both success cases and error conditions:

| Scenario | What to Verify |
| --- | --- |
| Copy to non-existent target | Target content matches source and source still remains |
| Copy when target already exists | Fails by default; REPLACE_EXISTING follows policy |
| Copy with COPY_ATTRIBUTES | Required attributes are read back and compared |
| Copy symbolic link | Link is followed or preserved per selected option |
| Copy directory | All required entries are copied; link and error handling are clear |
| Move within same filesystem | Source disappears and target contains correct data |
| Move across different volumes | Check provider behavior and recovery when copy/delete is interrupted |
| Atomic move unsupported | Application receives AtomicMoveNotSupportedException and handles properly |
| Target exists during atomic move | Behavior is verified on the deployment provider |
| Out of space or missing permissions | Source is not deleted before target is verified |
| Process stops mid-operation | Temporary files, committed versions, and recovery items can be identified |

Unit tests can use temporary directories created by Files.createTempDirectory to avoid affecting real data. However, tests for atomic move, permissions, symbolic links, and cross-volume moves must run on environments matching production; a temporary directory on the same disk cannot simulate differences between two filesystems.

## 13. Operation Selection Workflow

You can apply the following questions:

1. If you need to keep the source intact and create a new copy, use copy.
2. If you need to change location and can remove the source name upon success, use move.
3. If you only change the name in the same directory, use move with the new target path.
4. If readers must not see a partially published state, create a temporary file and use a tested atomic move.
5. If source and target may lie on two different filesystems, design copy – verify – publish – delete.
6. If copying a directory tree, use recursive traversal and define an explicit symbolic link policy.
7. If power-loss protection is required, add data and metadata synchronization per platform capabilities.

## 14. Pre-Production Checklist

| Question | Required Outcome |
| --- | --- |
| Are source and target identified and normalized? | Valid paths within the permitted data area |
| Does the target parent directory exist? | Created via createDirectories when needed |
| How is an existing target handled? | Clear fail or replace policy |
| Do file attributes need preservation? | Choose COPY_ATTRIBUTES and verify attributes |
| Are symbolic links present? | Clear follow/no-follow policy |
| Could the source change during copy? | Locking or consistent snapshot in place |
| Is atomic move required? | Provider tested and unsupported errors handled |
| Might moves cross volumes? | Copy, verify, publish, and delete workflow present |
| How is temporary data cleaned up? | Rules to identify and recover temporary files |
| Is durability across power loss required? | Data forced and directory synchronization considered |
| Have errors and recovery been tested? | Results verified for existing target, missing permissions, disk full, and mid-operation stop |

Understanding the differences between copying, moving, and renaming helps Java applications control the lifecycle of data on the filesystem. When choosing the right API, specifying clear options, and testing provider behavior, these operations become a reliable foundation for backups, snapshot deployment, and persistent data organization.
