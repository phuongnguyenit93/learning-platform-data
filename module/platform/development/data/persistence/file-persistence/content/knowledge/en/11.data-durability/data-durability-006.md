# Durability of Directory Changes and Portable API Limits

When writing an important file, applications typically write content to a temporary file, call `FileChannel.force(true)`, and then rename the temporary file to the official name using `Files.move(...)`. This workflow helps protect file content and can publish the new name atomically if the file system supports `ATOMIC_MOVE`. However, another part of storage state also requires protection: **the directory entry** mapping the filename to the file object.

Creating, renaming, moving, or deleting a file all modify parent directory metadata. Syncing file content does not automatically synchronize those namespace changes. If an application must survive power loss or OS crashes, it is necessary to clearly understand the difference between file synchronization and directory synchronization, as well as Java NIO limitations on each platform.

Within the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, data durability covers record contents, metadata, manifests, and directory structure. `Path`, `Files`, and `FileChannel` provide portable APIs for many operations, yet Java SE lacks a single common API guaranteeing directory entry `force` across all operating systems and file systems. Designs must state actual guarantee levels explicitly rather than treating `force(true)` as a promise covering the entire directory tree.

## 1. File Content and Directory Entries Are Two Types of State

A directory stores entries, each linking a name to a file system object. For example:

```text
store/
  state.dat
  manifest.json
```

The content of `state.dat` lives inside the file object. The name `state.dat` and the association between that name and the file object are managed by the `store` directory.

The following operations alter a directory's namespace:

- Creating a new file.
- Creating or deleting a subdirectory.
- Renaming a file.
- Moving a file from one directory to another.
- Deleting a file or directory.
- Creating or deleting hard links on file systems that support them.

Consequently, when an application calls `Files.createFile`, `Files.createDirectories`, `Files.move`, or `Files.delete`, the contents of the involved files and the directory metadata represent two separate durability scopes.

## 2. What Does `FileChannel.force()` Protect?

`FileChannel.force(boolean metaData)` requests that updates performed through the channel be transferred to the storage device per the OS and hardware capabilities.

- `force(false)` requests syncing file content; file metadata is synced only as far as needed to recover the content.
- `force(true)` requests syncing both file content and file metadata.

For instance, when writing a temporary file, `force(true)` requests that the system store the new content along with metadata attached to that file itself. It does not synchronize the parent directory entry holding the temporary filename or the target name after renaming.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForceFile(Path file, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(true);
    }
}
```

`force(true)` is not a full-file-system sync command, does not sync other files, and does not make `mkdir`, `rename`, or `unlink` operations in the parent directory durable on its own. Furthermore, final guarantees depend on the file system, storage device, controller, and hardware caches.

## 3. Why Must the Directory Be Synced After Renaming?

Suppose the application replaces `state.dat` with a new version:

```text
store/
  state.dat          <- old version
  state.dat.tmp      <- new version already written
```

After writing and forcing the temporary file, the application calls:

```java
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
```

If the move succeeds, new readers can observe `state.dat` pointing to the new version. However, changing a name in a directory is a namespace update. If the system fails before directory metadata is synchronized per file system rules, the filename state after restart cannot be guaranteed solely by calling `force(true)` on the temporary file.

On POSIX systems, the common practice pattern for durable creation or renaming is:

1. Write file content.
2. `fsync` the file to synchronize content and needed file metadata.
3. Create/rename the entry in the directory.
4. `fsync` the parent directory to request syncing the namespace change.

This pattern relies on OS and file system capabilities, not a uniform guarantee across every platform. On some systems, both the source and target directories need synchronization when renaming across two directories.

## 4. Does Java NIO Have a Portable API to Force a Directory?

Java SE provides `FileChannel.force(...)` for file channels, but it does not define a dedicated portable API such as `Files.forceDirectory(path)` or `DirectoryChannel.force(...)` to sync directory entries.

Do not treat the following as a portable solution:

```java
// No portable Java SE API is defined for this operation:
// Files.forceDirectory(directory);
```

Attempts to open a directory with `FileChannel.open(directory, READ)` and call `force(true)` may work on some providers or runtimes, yet fail with `AccessDeniedException`, `FileSystemException`, `UnsupportedOperationException`, or OS-dependent errors. Java NIO does not promise that every provider permits opening a directory as a `FileChannel`, nor that `force()` on such a channel carries semantics equivalent to `fsync(dirfd)`.

Therefore, if product requirements demand namespace survival across power loss, you must pick one of these approaches:

- Platform-specific native integration—for example, calling `fsync` on a directory descriptor on POSIX via JNI/JNA or a controlled native layer.
- Using a library or storage engine that already implements and tests directory syncing for the target platform.
- Explicitly documenting a weaker guarantee if no supported directory sync mechanism is available.
- Moving to a storage system with suitable transactional and durability protocols if portable file APIs cannot satisfy the requirements.

Never silently swallow errors when attempting directory sync and report the operation as durable. If directory sync is mandatory, errors or missing support must fail the commit operation per the application contract.

## 5. Platform-Specific Approaches

On POSIX systems, the typical operation is opening the directory via a file descriptor and calling `fsync(fd)`; opening usually passes `O_RDONLY` and optionally `O_DIRECTORY` where supported. After syncing, close the descriptor.

On Windows, directory and namespace synchronization follow different semantics and APIs than POSIX; native solutions typically open a directory handle with appropriate flags and permissions and invoke the corresponding OS API. Do not assume POSIX `fsync` semantics map verbatim onto every Windows file system.

Network file systems, virtualized volumes, container overlays, and devices with write caches may offer guarantees different from common local file systems. A successful sync call at the application layer cannot fix a device or storage tier that acknowledges completion before data is genuinely protected.

Consequently, document the supported platform matrix: OS, file system, Java runtime, volume type, and native mechanism if any. Portability of API syntax does not imply portability of durability semantics.

## 6. Decoupling Directory Sync Policy from Storage Logic

To keep file-writing logic independent of JNI/JNA directly, create an abstraction for directory synchronization:

```java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface DirectorySync {
    void forceDirectory(Path directory) throws IOException;
}
```

The application can supply environment-specific implementations:

- `PosixDirectorySync`: invokes a tested native layer to open and `fsync` the directory.
- `WindowsDirectorySync`: invokes a native implementation tailored to Windows and the target volume.
- `UnsupportedDirectorySync`: throws an error when durability is mandatory but unsupported by the environment.
- `BestEffortDirectorySync`: used only when the product accepts a lower guarantee and documents this clearly in configuration and operational telemetry.

Never place a dummy implementation that silently returns success if callers interpret that return as meaning the directory entry has been synced. If a best-effort mode exists, its naming and API documentation must state the limitation clearly.

## 7. File Replacement Workflow Accounting for Directory Durability

With a target whose parent directory is stable and a temporary file created in the same directory, the general sequence is:

```text
Write temp
   |
   v
force(true) on temp
   |
   v
Close temp channel
   |
   v
Files.move(temp, target, ATOMIC_MOVE)
   |
   v
forceDirectory(parent)  <-- if supported by platform and required for durability
   |
   v
Commit confirmed per durability policy
```

The example below illustrates calling the abstraction. It assumes `target` is an absolute path, the temporary file resides in the same directory, and target-replacement semantics have been tested on the real provider:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

static void publish(
        Path target,
        byte[] content,
        DirectorySync directorySync) throws IOException {

    if (target == null || !target.isAbsolute()) {
        throw new IllegalArgumentException("target must be absolute");
    }
    Path normalizedTarget = target.normalize();
    Path parent = normalizedTarget.getParent();
    if (parent == null) {
        throw new IOException("Target has no parent directory");
    }
    Objects.requireNonNull(directorySync, "directorySync must not be null");
    if (!Files.isDirectory(parent)) {
        throw new IOException("Parent directory must be created and prepared beforehand: " + parent);
    }

    String prefix = normalizedTarget.getFileName().toString() + ".";
    if (prefix.length() < 3) {
        prefix = "tmp-" + prefix;
    }
    Path temp = Files.createTempFile(parent, prefix, ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count == 0) {
                    throw new IOException("Writing temp made no progress");
                }
            }
            channel.force(true);
        }

        try {
            Files.move(temp, normalizedTarget, StandardCopyOption.ATOMIC_MOVE);
            moved = true;
        } catch (AtomicMoveNotSupportedException exception) {
            throw new IOException("Atomic move not supported", exception);
        }

        // If policy requires namespace durability, implementation must actually
        // sync the directory on the current platform or throw IOException.
        directorySync.forceDirectory(parent);
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
```

This example uses `ATOMIC_MOVE` with a non-existent target or with a provider whose existing-target semantics have been tested. Under Java's specification, when using `ATOMIC_MOVE`, other options are ignored and existing-target behavior is implementation-dependent; do not assume `REPLACE_EXISTING` always takes effect. When replacing existing files, test specifically or use unique generation filenames with manifest commits.

The code also highlights an important design case: if the move succeeds but `forceDirectory` fails, the new name may already be visible to active readers yet lack the required durability level. The application must report an unconfirmed durability commit state, record it for recovery, and avoid simply pretending the operation never occurred. Retries also require idempotency or generations to avoid duplicate publications.

## 8. Creating Durable Directory Trees

`Files.createDirectories(root.resolve("a/b/c"))` creates missing directories, yet the API offers no guarantee that every newly created entry in the tree has been synchronized to the device.

If durability for a new directory hierarchy is needed, consider each namespace change:

1. Create subdirectory `a` in `parent`; sync `parent` if retaining entry `a` after failure is required.
2. Create `b` in `a`; sync `a` per policy.
3. Create `c` in `b`; sync `b` per policy.
4. When creating a file in `c`, force file content and then sync `c` to protect the file's entry.

This reflects thinking parent by parent: a directory's contents and that directory's entry inside its own parent are separate scopes. For pre-existing and previously protected directory trees, repeating the entire creation sequence is unnecessary; however, when creating new partitions or directories at runtime, clear policies are required.

Never assume a single `force(true)` on a file inside `c` makes every parent directory from `root` to `c` durable.

## 9. Renames Within the Same Directory vs. Across Two Directories

If source and target live in the same directory, a rename alters the namespace of a single directory. After renaming, directory sync applies to that directory if required by policy.

If source and target reside in two different directories on the same file system, a rename modifies entries in both the source and target directories. Under the POSIX model, a durable procedure typically requires syncing both directories after the rename:

```text
before:
  staging/  -> temp.dat
  records/  -> (no record.dat yet)

rename(staging/temp.dat, records/record.dat)

after:
  staging/  -> (temp.dat gone)
  records/  -> record.dat
```

Syncing only `records/` can protect the target entry without necessarily protecting removal of the source entry. If recovery requires consistent state across both directories, synchronize both per platform semantics.

If the two directories reside on different file systems, atomic rename is typically impossible. In that case, copy followed by delete is a multi-step protocol with intermediate states; it must never be treated as equivalent to an atomic rename.

## 10. Deleting Files and Directories Also Requires Namespace Durability

`Files.delete(path)` or `Files.deleteIfExists(path)` updates the parent directory's entries. If deletion must remain in effect after a failure, a platform-appropriate parent directory sync mechanism is needed.

For instance, when retention deletes an old segment:

1. Verify the segment is no longer referenced by active readers or the manifest.
2. Update the manifest/index following a designed commit protocol.
3. Delete the segment.
4. Synchronize the directory containing the segment if durability policy requires it.
5. Synchronize other directories whose entries changed if deletions/moves touched them.

Manifest updates and segment deletion ordering must be designed so crashes never leave a manifest pointing to a vanished file without recovery. Immutable generations, tombstones, or journals can help determine state after a crash.

## 11. States Encountered During Crashes

With the workflow of writing a temporary file, forcing the file, renaming, and forcing the directory, different failure points produce different states:

| Stopping Point | Possible State Seen After Restart | Handling Approach |
|---|---|---|
| Before creating temp | Old main file remains intact | Use old version |
| After creating temp, before finishing write | Temp incomplete or absent after crash | Ignore/quarantine invalid temp |
| After write, before `force(true)` | Temp content may not be durable | Verify checksum; do not publish if invalid |
| After `force(true)`, before rename | Temp content sync requested; temp entry might not be durable | Old main file stays published; clean up/handle temp per recovery |
| After rename, before directory sync | Active readers may see new name; namespace state after crash not guaranteed by file force | Check generation and recover per file system contract |
| After directory sync succeeds | Namespace sync requested per native API and platform semantics | Commit may be confirmed per published durability policy |

This table outlines general failure windows, not exact state predictions across every file system. Some file systems employ journaling or custom write ordering; post-crash outcomes depend on implementation and hardware.

## 12. `SYNC`, `DSYNC`, and `force()` Do Not Replace Directory Sync

Java provides file-open options `StandardOpenOption.SYNC` and `StandardOpenOption.DSYNC`:

- `SYNC` requests synchronous writes for file content and metadata per option semantics.
- `DSYNC` requests synchronous writes for file content; metadata need only sync as required to read content back.

They apply to file update operations on a channel opened with those options. They do not establish a portable API to synchronize parent directory entries after `create`, `move`, or `delete`.

Synchronous options can significantly lower throughput because every write may wait for storage. Choose them per durability contract, batch records where possible, and benchmark on the real file system.

## 13. Designing Abstractions and Publishing Guarantee Levels

A store can accept `DirectorySync` via its constructor so it explicitly knows whether the environment supports directory durability:

```java
final class FileStoreWriter {
    private final DirectorySync directorySync;
    private final boolean requireDirectoryDurability;

    FileStoreWriter(DirectorySync directorySync, boolean requireDirectoryDurability) {
        this.directorySync = directorySync;
        this.requireDirectoryDurability = requireDirectoryDurability;
    }

    void afterNamespaceChange(Path parent) throws IOException {
        if (directorySync == null) {
            if (requireDirectoryDurability) {
                throw new IOException("Environment lacks directory sync");
            }
            return; // Best-effort mode: namespace durability is not guaranteed.
        }
        directorySync.forceDirectory(parent);
    }
}
```

In real deployments, use a clearer result type or configuration distinguishing `DURABLE`, `BEST_EFFORT`, and `UNSUPPORTED`. Never log "durable" when the implementation simply skips directory sync.

Operational documentation should state:

- Tested operating systems and file systems.
- Which native API implements directory sync.
- Whether the application rejects commits when directory sync is unsupported.
- Scope of operations requiring sync: create, rename, unlink, mkdir, manifest update.
- Limitations on network file systems, container volumes, and cached devices.

## 14. Testing Namespace Durability

Unit tests only verify that code calls the right abstraction; they do not prove a real file system retains entries across power loss. Combine multiple levels:

1. **Unit test:** verify order `write -> force file -> move -> force directory`, and verify error propagation at each step.
2. **Integration test:** run on target file system; verify create/rename/delete and existing-target behavior.
3. **Crash test:** halt process before/after `force` and rename, then restart to inspect recovery.
4. **Platform test:** test on each supported OS, file system, volume, or provider.
5. **Power-loss test:** if true power loss is in scope, use appropriate hardware/virtualization test beds and verify device semantics; killing processes cannot substitute for this test.

Cases to include:

- Create new file then crash before/after directory sync.
- Rename within the same directory and across two directories.
- Delete file then crash before/after directory sync.
- Create multi-level directory tree.
- Directory sync throws an error or is unsupported.
- File system mounted read-only or disconnected.
- Device reports write error or out-of-space.
- Two writers concurrently update namespace and manifest.
- Restart with temporary files, tombstones, or manifests in intermediate states.

## 15. Common Misconceptions

| Misconception | Reality |
|---|---|
| `FileChannel.force(true)` syncs everything related to a file | It affects content and metadata of the file through the channel, not parent directory entries |
| Closing a stream means data reached the device | Closing resources does not replace `force`/`sync` policies |
| `ATOMIC_MOVE` means a rename is durable across power loss | Atomicity and namespace durability are two distinct requirements |
| `Files.createDirectories()` ensures the directory tree is durable | The API creates directories without providing a contract to force each parent directory |
| Java has `Files.forceDirectory()` | Java SE defines no such portable API |
| Opening a directory with `FileChannel` always works | Providers and OSes may reject it or exhibit different semantics |
| Directory sync replaces file sync | Directory sync protects the namespace; file content still needs its own `force` |
| Syncing the target directory suffices when renaming between two directories | The source directory also lost an entry and may need syncing |
| Killing a process simulates power loss | OS and device caches remain active when a process terminates |

## 16. Design Checklist

- [ ] Distinguish file content from directory name entries.
- [ ] Force files before publication when durability requires it.
- [ ] After create/rename/delete, identify which parent directories changed.
- [ ] For cross-directory renames, consider syncing both source and target directories.
- [ ] Do not assume Java NIO has a portable API to force directories.
- [ ] Do not treat `FileChannel.force(true)` on a file as directory sync.
- [ ] If directory durability is required, integrate platform-native calls and test.
- [ ] If unsupported, publish best-effort mode clearly or reject commits per policy.
- [ ] Handle cases where move succeeds but directory sync fails as unconfirmed durable commits.
- [ ] Design recovery for temporary files, manifests, tombstones, and generations.
- [ ] Test on the actual deployment file system and hardware.
- [ ] Do not equate process crash tests with power-loss tests.

## 17. Self-Check Questions

1. Why does forcing file content not automatically make a filename durable in its directory?
2. Which file system operations modify parent directory entries?
3. Does Java SE have a dedicated portable API to synchronize directories?
4. On POSIX systems, why is opening a directory descriptor and calling `fsync` necessary?
5. When renaming between two directories, why might both source and target directories need syncing?
6. How do `SYNC`, `DSYNC`, and `FileChannel.force(true)` differ from directory sync?
7. If a rename succeeded but directory sync failed, how should the application report commit status?
8. Why does killing a process not prove data survives power loss?

File durability and directory durability protect two distinct parts of storage state. `FileChannel.force(true)` helps synchronize file content and metadata; name changes, creations, or entry deletions require platform-specific directory sync mechanisms. Java NIO does not provide a portable directory sync API, so applications with strict durability needs must integrate and test appropriate native APIs, or clearly state the limits of best-effort mode. Only when these two scopes are clearly separated can write, replacement, deletion, and recovery workflows provide accurate durability commitments.
