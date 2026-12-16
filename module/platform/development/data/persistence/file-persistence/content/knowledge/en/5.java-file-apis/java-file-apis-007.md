# Deleting Files and Handling Non-Empty Directories

In Java, deleting a single file usually requires only a single call to `Files.delete`. However, deleting a non-empty directory is a different task: the application must traverse child entries, delete files and subdirectories first, and only then delete the parent directory. If an entry cannot be deleted due to insufficient permissions, being in use, or a device error, the directory tree may be left partially deleted.

For persistent data storage applications, deletion needs an explicit policy: which entries to delete, whether symbolic links may be followed, how mid-way errors are handled, and whether retries are safe. This article covers Java NIO APIs for deleting files, deleting empty directories, and deleting directory trees in a controlled manner.

## 1. Deleting a Single File or Empty Directory

Java NIO provides two basic methods in `java.nio.file.Files`:

- `Files.delete(path)` deletes the specified entry. If the entry does not exist, it throws `NoSuchFileException`.
- `Files.deleteIfExists(path)` deletes the entry if it exists and returns `true`; if it does not exist, it returns `false`.

Both methods can delete regular files, symbolic links, and empty directories. If the path is a directory containing child entries, the operation typically fails with `DirectoryNotEmptyException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void deleteOne(Path path) throws IOException {
    Files.delete(path);
}

static boolean deleteOneIfPresent(Path path) throws IOException {
    return Files.deleteIfExists(path);
}
```

`deleteIfExists` is useful when cleaning up temporary files or performing idempotent retryable operations. A `false` result indicates no entry existed to delete at the time of the call. Other errors such as insufficient permissions, non-empty directories, or filesystem errors can still arise; do not treat `deleteIfExists` as an operation that always succeeds.

### Deleting Symbolic Links

When the trailing path component is a symbolic link, `Files.delete` and `Files.deleteIfExists` delete the link entry itself without following the link to delete the target. This is important when cleaning directories containing links that point outside the data region.

Example:

```java
Path link = Path.of("data", "current");
if (Files.isSymbolicLink(link)) {
    Path target = Files.readSymbolicLink(link);
    System.out.println("Removing link to: " + target);
    Files.delete(link); // deletes the link, not the target
}
```

The target could be a file, directory, non-existent path, or location on another file store. Deleting the link does not equate to deleting data at the target.

## 2. Why Non-Empty Directories Cannot Be Deleted Directly

A directory containing child entries must be emptied before deletion. For example:

```text
data/
  users/
    42.json
    73.json
  index/
    users.idx
```

Calling `Files.delete(Path.of("data"))` will fail because `data` still contains `users` and `index`. To delete the entire tree, the application must delete bottom-up:

1. Delete the files inside `users`.
2. Delete the `users` directory once empty.
3. Delete `users.idx` inside `index`.
4. Delete the `index` directory once empty.
5. Delete the `data` directory last.

This order is called **post-order traversal**: processing child entries before processing the parent directory.

```mermaid
flowchart TD
    A[Receive root directory to delete] --> B[List child entries]
    B --> C{Is entry a directory?}
    C -- Yes --> D[Recursively traverse subdirectory]
    D --> E[Delete subdirectory after it is empty]
    C -- No --> F[Delete file or symbolic link]
    E --> G{More child entries?}
    F --> G
    G -- Yes --> B
    G -- No --> H[Delete current directory]
```

Java includes `Files.walkFileTree` to traverse a directory tree and act at the right moments before and after visiting a directory. This is usually the clearer choice when recursive deletion is needed.

## 3. Recursive Deletion with `Files.walkFileTree`

`Files.walkFileTree` invokes `FileVisitor` methods when encountering files, directories, or errors. Using `SimpleFileVisitor`, you only need to override the required steps.

The following example deletes the entire tree rooted at `root`:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteTree(Path root) throws IOException {
    Files.walkFileTree(root, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFileFailed(
                Path file,
                IOException exc) throws IOException {
            throw exc;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path directory,
                IOException exc) throws IOException {
            if (exc != null) {
                throw exc;
            }
            Files.deleteIfExists(directory);
            return FileVisitResult.CONTINUE;
        }
    });
}
```

Role of each callback:

- `visitFile` is called for files and also for symbolic links when not following links. Delete the entry here.
- `visitFileFailed` is called when an entry cannot be accessed. The example rethrows the error to report that the tree was not deleted completely.
- `postVisitDirectory` is called after child entries have been processed. Delete the directory only when traversal reported no error.

`Files.walkFileTree(root, visitor)` does not follow directory symbolic links by default. If `root` itself is a symbolic link, the link is treated as a link entry and deleted; its target is neither traversed nor deleted. This is usually the desired behavior for data-tree cleanup operations.

Do not add `FileVisitOption.FOLLOW_LINKS` during recursive deletion unless there is a very specific requirement and security boundaries have been thoroughly analyzed. Following links can take the operation outside the root directory or encounter cycles.

## 4. Handling a Non-Existent Root Directory

`walkFileTree` typically reports `NoSuchFileException` if the starting path does not exist. If business logic wants to "ensure the directory is gone" and treat prior absence as success, you can inspect the entry using `readAttributes` with `NOFOLLOW_LINKS`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteTreeIfPresent(Path root) throws IOException {
    try {
        Files.readAttributes(
            root,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );
    } catch (NoSuchFileException missing) {
        return;
    }

    deleteTree(root);
}
```

Reading attributes with `NOFOLLOW_LINKS` detects the root entry itself, even if it is a dangling symlink. If the entry does not exist, the method exits normally. Other permission or I/O errors are still propagated out for the caller to decide.

A race condition can occur: the entry may be deleted after `readAttributes` but before `walkFileTree` starts. If the application must tolerate concurrent changes, define retry rules clearly and control permissions to modify the directory tree. Do not catch all `IOException` instances and ignore them, as that can mask the fact that part of the data still remains.

## 5. Safety Boundaries: Only Delete Inside Permitted Directories

If the deletion path is constructed from external input, prevent path traversal such as `../../important`. Also account for symbolic links in parent directories.

Example checking an existing child path before deletion:

```java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveChildForDeletion(Path trustedRoot, Path supplied)
        throws IOException {
    if (supplied.isAbsolute()) {
        throw new SecurityException("Absolute paths are not allowed");
    }

    Path root = trustedRoot.toRealPath();
    Path candidate = root.resolve(supplied).normalize();
    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new SecurityException("Refusing to delete outside the data root");
    }

    Path parent = candidate.getParent();
    if (parent == null || !parent.toRealPath().startsWith(root)) {
        throw new SecurityException("Parent directory escapes the data root");
    }

    // If candidate is a symlink pointing outside, deleting candidate deletes the link itself.
    // walkFileTree does not follow symlinks by default.
    return candidate;
}
```

Then you can call `deleteTreeIfPresent(resolveChildForDeletion(root, relative))`. `Path.startsWith` compares by path components, avoiding string prefix bugs such as `data` vs. `data-old`.

The snippet above is an input and path-structure validation layer. It does not completely eliminate TOCTOU: if an untrusted process can replace a parent directory with a symlink after validation but before traversal/deletion, the path can be redirected. The primary defense is keeping root and parent directories owned by the service account and disallowing untrusted actors from modifying the structure. For stronger race protection, consider `SecureDirectoryStream` when supported by the provider or OS-specific APIs.

### Policy for Symbolic Links

When deleting a directory tree, define clearly:

- When encountering a symlink inside the tree, delete the link or keep it?
- Is it ever permissible to follow a link to delete its target?
- Are symlinks pointing outside the root allowed to exist within the data?
- Should the link's target path be logged before deleting the link?

The safe default for tree cleanup is not following links. `Files.delete(link)` deletes the symlink itself; `walkFileTree` without `FOLLOW_LINKS` will not recurse into the target directory.

## 6. Errors That Can Occur During Deletion

Deletion is an operation with side effects. If some files are deleted and then an error occurs, there is no automatic rollback to restore the lost files.

| Error or Scenario | Common Cause | Handling Approach |
|---|---|---|
| `NoSuchFileException` | Path does not exist or was deleted prior to access | Define whether deleting a missing entry counts as success; use `deleteIfExists` when appropriate |
| `DirectoryNotEmptyException` | Directory still contains child entries | Traverse and delete child entries first |
| `AccessDeniedException` | Missing permissions, ACLs, or read-only volume | Check parent directory permissions and JVM service account |
| `FileSystemException` | Filesystem, file-sharing, device, or provider error | Inspect path and reason; perform bounded retry if transient |
| `FileSystemLoopException` | Traversal followed symbolic links and hit a loop | Avoid `FOLLOW_LINKS` during tree cleanup or handle loops explicitly |
| Open file | OS/provider has different sharing rules | Close streams/channels before deleting; handle platform differences |
| Out of space or device error | May affect metadata operations or related cleanup steps | Report error and keep observable recovery state |

On Unix-like systems, an open file can usually be unlinked; data is retained until the last handle closes. On Windows, deletion can fail if an open handle does not allow delete sharing. Therefore, close `InputStream`, `OutputStream`, `FileChannel`, and related resources before deleting, and test on the deployment operating system.

Delete permissions often depend on permissions on the containing directory. On POSIX systems, deleting a directory entry typically requires write and execute permissions on the parent directory; write permission on the file itself is not always the deciding factor. On Windows, ACLs and the read-only attribute can affect behavior differently.

## 7. Handling Partial Deletion and Retries

Suppose a tree has 100 files. The first 60 files delete successfully, and the 61st fails with permission denied. Then:

- 60 files are gone and cannot be recovered by catching the exception.
- The parent directory and undeleted entries remain.
- The next run must continue processing the remaining items or switch to a backup restore workflow.

Therefore, recursive deletion should be designed to be retryable:

1. Use `deleteIfExists` for entries that may have already been deleted by a prior run or another process.
2. On error, log the path, operation type, and specific cause.
3. Do not mark the entire task complete if any entries remain undeleted.
4. Allow bounded retries for transient errors; do not retry infinitely on permission or configuration errors.
5. For critical data, verify backups or retention policies before starting deletion.

### Moving to a Quarantine Area Before Deleting

For some applications, you can rename the directory slated for deletion to a quarantine area and delete it in the background later. Users see the data removed from the active location while the cleanup process can retry independently.

```text
data/
  active/                 # data actively used by the application
  quarantine/
    delete-<unique-id>/   # pending complete deletion
```

Moving the directory into quarantine requires the same filesystem if an atomic rename is desired; the provider must support the corresponding operation. This is only a logical rename step—it does not erase content and does not guarantee the whole tree has been deleted. You need a quarantine cleanup job, persisted state, and alerts when an item stays stuck for too long.

Do not rely on `deleteOnExit` as the primary cleanup mechanism for server applications. It only asks the JVM to attempt deleting entries upon normal JVM shutdown; it does not handle killed processes, power loss, deletion failures, or large directory trees needing state management.

## 8. Deleting a File Does Not Mean Securely Erasing Data From the Device

`Files.delete` removes a name or directory entry from the filesystem's namespace. It does not promise to overwrite every byte copy on the storage device.

With SSDs, flash devices, copy-on-write filesystems, snapshots, journals, backups, or virtualized storage, old blocks may still exist elsewhere or cannot be addressed directly by the application. Overwriting file content before deletion is also not a universal secure-erasure guarantee.

If sensitive data must comply with secure-deletion policies, design it from the start: encrypt data with per-item keys, manage key lifecycles, control snapshots/backups, and apply key-destruction or storage-platform sanitization procedures. Standard file-deletion APIs do not substitute for those measures.

## 9. Testing File and Directory Deletion

Create a temporary directory tree in each test and clean it up in `finally` or a dedicated fixture. Cases to test:

1. Delete a regular file and verify the file no longer exists.
2. Delete a non-existent file with `deleteIfExists` and verify the result is `false`.
3. Delete an empty directory successfully.
4. Delete a non-empty directory with `Files.delete` and verify `DirectoryNotEmptyException`.
5. Delete a multi-level tree with files across multiple branches.
6. Delete a tree containing a symbolic link pointing outside and verify the external target remains intact.
7. Handle dangling links and link loops without following links.
8. Simulate missing permissions or an open file on the target operating system.
9. Force deletion of a child entry to fail, verify the task reports an error, and verify a retry cleans up the remainder.
10. Test `..` paths, absolute paths, and attempts to delete the root directory itself.

Suppose the `deleteTree` method from Section 3 is placed in a `FileTreeDeleter` class. A short JUnit test example can verify basic API behavior:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class DeleteFilesTest {
    @TempDir
    Path temp;

    @Test
    void deleteIfExistsReturnsFalseForMissingEntry() throws Exception {
        Path missing = temp.resolve("missing.txt");
        assertFalse(Files.deleteIfExists(missing));
    }

    @Test
    void nonEmptyDirectoryCannotBeDeletedDirectly() throws Exception {
        Path directory = Files.createDirectory(temp.resolve("data"));
        Files.writeString(directory.resolve("record.txt"), "data");

        assertThrows(DirectoryNotEmptyException.class,
            () -> Files.delete(directory));
    }

    @Test
    void recursiveDeleteRemovesNestedTree() throws Exception {
        Path directory = Files.createDirectories(
            temp.resolve("data/users/active"));
        Files.writeString(directory.resolve("42.txt"), "user");

        FileTreeDeleter.deleteTree(temp.resolve("data"));

        assertFalse(Files.exists(temp.resolve("data")));
    }
}
```

Symbolic link tests require appropriate OS conditions and link-creation privileges. If the CI environment does not support them, conditionally tag those tests by platform rather than skipping all tree-deletion tests.

## 10. Checklist Before Deleting Real Data

- Has the target path been normalized and verified to reside inside the permitted data region?
- Are attempts to delete the root directory itself or unintended system directories rejected?
- Is the symbolic link policy clear and consistent?
- Have related streams and channels been closed?
- Is a backup, user confirmation, or quarantine step needed before deleting?
- If partial deletion occurs followed by an error, where are state and retry tracking recorded?
- Are logs and metrics emitted for deleted count, failed count, and cleanup duration?
- Has deletion been tested on the actual deployment operating system and file store?

## Conclusion

`Files.delete` and `Files.deleteIfExists` delete a single entry or empty directory; non-empty directories must be traversed and deleted in post-order. `Files.walkFileTree` provides callbacks to delete files, handle errors, and delete directories last. In implementation, avoid following symbolic links unintentionally, constrain paths within a trusted root, handle partial deletion failures, and design controlled retries. Deleting a file name also does not equate to device-level data sanitization, so secure-erasure requirements must be addressed at the encryption and storage-operations level.
