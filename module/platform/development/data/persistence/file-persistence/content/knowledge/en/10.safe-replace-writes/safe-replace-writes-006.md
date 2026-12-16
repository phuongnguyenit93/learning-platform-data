# Handling Moves Across Two Filesystems

Moving a file between two directories on the same filesystem can usually be accomplished by a *rename* operation. When source and target reside on two different filesystems or two different volumes, an atomic rename is usually not feasible. The application must copy the bytes to the destination filesystem, verify the copy, publish the new file, and only then delete the source. This workflow involves multiple steps and is not an atomic transaction across both locations.

This is a common situation when moving data from a temporary drive to a long-term storage drive, moving uploaded files to the main repository, transferring data between mount points, or implementing backup/restore across different volumes. If an application assumes `Files.move()` is always an atomic rename, it can leave behind incomplete files, lose the source, or report an error while the target has already been created.

The key is to clearly define which state counts as success. For a move across two filesystems, a safe workflow usually follows the order: create a temporary file at the destination, copy fully, synchronize, verify, publish atomically within the destination filesystem, and then delete the source. If the application stops mid-way, it must be able to recognize and resume or clean up the incomplete state.

## Why doesn't atomic rename work across two filesystems?

Filesystems manage names, metadata, and data regions in their own ways. A rename within the same filesystem usually only needs to update metadata linking a name to a data object. Because the entire contents do not have to be copied, the filesystem can provide an atomic rename operation: readers see the old name or the new name, never half a name.

When source and target reside on two different filesystems, they may have separate inode spaces, allocation tables, volumes, or storage protocols. The destination filesystem cannot simply swap a name entry to take ownership of data sitting on the source volume. The contents must be copied to the destination storage area first.

Example:

```text
Volume A (source)                 Volume B (destination)
-----------------                 ----------------------
uploads/report.bin                archive/report.bin
        |                                  ^
        |                                  |
        +------ cannot atomically rename --+
                 across two file systems
```

Even if two paths share the same host or the same physical disk, they can still belong to two different `FileStore` instances due to mount points, volumes, partitions, or providers. Conversely, two different directories can reside on the same filesystem and support atomic rename.

## What does `Files.move()` do?

`Files.move(source, target, options...)` is the standard API for moving or renaming an entry. Its behavior depends on the provider, options, and the relationship between source and target.

| Call | Meaning | Important notes |
|---|---|---|
| `Files.move(source, target)` | Requests a move per provider capabilities | If direct rename is impossible, the provider may copy then delete; the operation is then non-atomic |
| `Files.move(source, target, ATOMIC_MOVE)` | Requests an atomic move | If unable to perform atomically, usually throws `AtomicMoveNotSupportedException`; no automatic copy/delete fallback under atomic requirement |
| `Files.move(source, target, REPLACE_EXISTING)` | Allows replacing an existing target per provider semantics | Does not make the operation atomic |
| `Files.move(source, target, ATOMIC_MOVE, REPLACE_EXISTING)` | Requests atomic move while passing replace option | When using `ATOMIC_MOVE`, behavior if target already exists is implementation-dependent; do not assume all providers apply `REPLACE_EXISTING` identically |

If source and target belong to two different providers, the `Files.move()` contract allows the provider to perform copy and delete. If on the same provider but different `FileStore`s, the rename operation may fail as cross-device or the provider may use a copy mechanism. Exact details vary across platforms.

When requesting `ATOMIC_MOVE`, the application must be ready to handle `AtomicMoveNotSupportedException`. Do not catch every `IOException` and treat it as a cross-filesystem indicator; errors can also be caused by insufficient permissions, missing source, invalid target, out of disk space, or device errors. Only fall back after identifying the cause and when policy allows.

### Limits of atomic move

Atomic move only protects the name publication operation within the scope of a supporting provider and filesystem. It does not synchronize contents to the storage device, does not lock writers, does not create a multi-file transaction, and does not guarantee directory metadata is durable after power loss.

With `ATOMIC_MOVE`, other options may be ignored per the API contract. If the target already exists, the provider is allowed to replace or fail according to its implementation. When publishing a new version without accidentally overwriting data, use unique generation names or a locking and manifest protocol with explicit rules.

## Why shouldn't you copy straight into the target name?

An easy-to-write but dangerous approach is:

```java
Files.copy(source, target, StandardCopyOption.REPLACE_EXISTING);
Files.delete(source);
```

If readers open `target` while copying is in progress, they may see a new file that is only partially written. If the process stops mid-copy, the target name may exist with incomplete contents. If the application deletes the source before verifying the target, data can be lost.

A safer workflow uses a temporary file located directly in the destination directory:

```text
1. source on FileStore A remains intact
2. create destination/.move-123.part on FileStore B
3. copy source -> .move-123.part
4. force and verify .move-123.part
5. atomic move .move-123.part -> destination/final-name
6. delete source on FileStore A
```

The temporary file and the final published name reside in the same destination directory, so the publication step can use an atomic move if the destination filesystem supports it. An incomplete copy never appears under the name official readers use.

## The copy, verify, publish, delete workflow

A cross-filesystem move workflow should have separate stages.

### 1. Preparation and policy definition

Before copying, determine:

- Whether source is a regular file, symbolic link, directory, or other entry type.
- Whether writers are allowed to modify source during the copy.
- Whether target has a unique name or may already exist.
- Whether timestamps, permissions, owner, ACLs, extended attributes, or other metadata must be preserved.
- Which checksum is used to verify the copy.
- When the application stops at each step, how state will be identified and recovered.

The source must remain stable throughout the copy process. A simple way is locking writers per application protocol or transitioning the source to an immutable state before copying. If the source can still be modified, the size and checksum of the copy may reflect a mixed state across multiple points in time.

### 2. Create a temporary file in the destination filesystem

The temporary file must reside on the same filesystem as the final target name. This increases the chance of the publication step using an atomic rename. Generate the temporary name with `Files.createTempFile()` to avoid name collisions with other processes.

Do not place the temporary file in a directory on the source filesystem and then move to the target. If the two sides are on different `FileStore`s, the final step will still have to copy again or fail when atomic move is requested.

### 3. Complete copying

`Files.copy()` can be used for simple cases, or `FileChannel` when control over the byte stream, checksums, and synchronization is needed. Do not assume a single `FileChannel.read()` or `write()` call processes the entire buffer; loop until complete.

If using `Files.copy()`, options like `COPY_ATTRIBUTES` and `NOFOLLOW_LINKS` affect metadata and symbolic links. By default, copy may follow symbolic links and copy the target contents; if preserving the link itself is needed, choose `NOFOLLOW_LINKS` and verify provider support for that behavior.

### 4. Synchronize temporary file data

After copying, use `FileChannel.force(true)` if durability requirements demand asking to push file contents and metadata to the storage device. `force(true)` does not make the copy atomic and does not automatically synchronize the metadata of the directory containing the filename.

Guarantees after power loss depend on the OS, device, controller, and filesystem. If ensuring the post-rename name survives crash/power loss is required, platform-specific directory synchronization may be needed; Java NIO does not provide a portable way to guarantee that across all providers.

### 5. Verify the copy

Before publishing, check at least:

- Copy size equals the locked source size.
- Copy checksum equals source checksum.
- Header, magic, version, and record structure are valid if the format has a header.
- Business ID or key inside the file matches the object being moved.
- Required metadata has been applied per policy.

CRC32 is suitable for detecting random transmission or storage errors; SHA-256 enables comparing contents with very low collision probability. If authentication against intentional tampering is required, use HMAC or a digital signature with protected keys. A checksum does not replace a writer lock: it only verifies the bytes read at computation time.

### 6. Publish in the destination filesystem

Once the temporary file is complete, use `Files.move(temp, target, ATOMIC_MOVE)` to rename within the destination filesystem. If the provider does not support atomic move, do not automatically copy straight into the final name and treat it as equivalent. Stop and choose an explicitly designed fallback.

To avoid name collisions, use unique generation names or locks coordinating publication. Do not rely on `Files.exists(target)` followed by a move as a guarantee against overwriting: between the check and the move another process could create that name, and existing-target semantics under `ATOMIC_MOVE` are provider-dependent.

### 7. Delete source after target is published

Only delete the source after the target has been published and verified. If deleting the source fails, the true state is **target exists, source still remains**. This is not a reason to delete the target; the application must record the pending source cleanup task and retry later.

Only after this step is the move complete in the sense that both conditions hold: the target copy is published and the source name is removed. If the process stops between the two conditions, recovery must recognize the published target state so it does not blindly copy or overwrite.

## Java example: copy to temp file, verify, then publish

The following example illustrates moving a regular file. The source is assumed stable throughout the process; the application must lock writers or use an immutable snapshot. The target is a new generation name not yet used by any other process.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32;

public final class CrossFileStoreMove {
    private CrossFileStoreMove() {}

    private static long crc32(Path path) throws IOException {
        CRC32 crc = new CRC32();
        try (var input = Files.newInputStream(path, LinkOption.NOFOLLOW_LINKS)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                crc.update(buffer, 0, count);
            }
        }
        return crc.getValue();
    }

    public static void moveAcrossFileStores(Path source, Path target)
            throws IOException {
        Path src = source.toAbsolutePath().normalize();
        Path dst = target.toAbsolutePath().normalize();
        Path destinationDirectory = dst.getParent();
        if (destinationDirectory == null) {
            throw new IOException("Target must have a parent directory");
        }

        Files.createDirectories(destinationDirectory);

        if (Files.isSymbolicLink(src)
                || !Files.isRegularFile(src, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("This example only supports regular files");
        }

        long expectedSize = Files.size(src);
        long sourceChecksumBefore = crc32(src);
        Path temp = Files.createTempFile(
            destinationDirectory, ".move-", ".part");
        boolean published = false;

        try {
            long copied = 0;
            try (FileChannel input = FileChannel.open(
                        src, StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS);
                 FileChannel output = FileChannel.open(
                        temp, StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {

                ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count == 0) {
                        continue;
                    }
                    copied += count;
                    buffer.flip();
                    while (buffer.hasRemaining()) {
                        output.write(buffer);
                    }
                    buffer.clear();
                }
                output.force(true);
            }

            if (copied != expectedSize || Files.size(src) != expectedSize) {
                throw new IOException("Source changed size during copy");
            }

            long sourceChecksumAfter = crc32(src);
            long destinationChecksum = crc32(temp);
            if (sourceChecksumBefore != sourceChecksumAfter
                    || sourceChecksumBefore != destinationChecksum
                    || Files.size(temp) != expectedSize) {
                throw new IOException("Copy does not match source");
            }

            try {
                Files.move(temp, dst, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException e) {
                throw new IOException(
                    "Destination FileStore does not support atomic publication", e);
            }
            published = true;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }

        try {
            Files.delete(src);
        } catch (IOException cleanupFailure) {
            throw new IOException(
                "Target was published; source still remains and needs cleanup retry: " + src,
                cleanupFailure);
        }
    }
}
```

The code uses CRC32 to illustrate content comparison, not cryptographic authentication. It reads the source before and after copying to detect ordinary modifications, but checksum checks do not create an exclusive lock and do not prove the source was not modified and restored byte-for-byte in between. In a system with concurrent writers, lock the source or create an immutable snapshot.

`ATOMIC_MOVE` here applies only to the step of renaming the temporary file to the final name inside the destination directory. If the destination provider does not support it, the method preserves the source and reports an error; it does not publish the final file with a non-atomic copy. The target name should be a unique generation name or protected by a locking protocol because behavior when the target already exists is provider-dependent.

If `Files.delete(src)` fails after publication, the method clearly reports that the target exists and the source still remains. The caller must persist job state to retry the delete step, not rerun the whole workflow in a way that could overwrite the target.

## Simpler approach with `Files.copy()`

If checksum control during the copy is not needed, `Files.copy()` can be used to copy to a temporary file:

```java
Path temp = Files.createTempFile(destinationDirectory, ".copy-", ".part");
boolean published = false;
try {
    Files.copy(source, temp, StandardCopyOption.REPLACE_EXISTING,
               StandardCopyOption.COPY_ATTRIBUTES);

    // Open temp with FileChannel and call force(true) if needed.
    verifyCopy(source, temp);
    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}

// Only delete source after target has been published and verified.
```

`COPY_ATTRIBUTES` requests copying file attributes supported by the provider; it does not guarantee all specialized metadata such as ACLs, owner, extended attributes, or alternate data streams are preserved across all platforms. If attributes are part of business requirements, inspect and apply them separately.

`Files.copy()` does not automatically delete the source. This is an advantage when separating the copy and delete stages. Do not pass `REPLACE_EXISTING` if the temporary file is newly created and does not need replacing; if using an already-created temporary file, overwriting that temporary file itself must be allowed. Do not use this option for the final target name without an explicit overwrite policy.

## Detecting two filesystems

`Files.getFileStore(path)` returns the `FileStore` containing an existing entry. Given an existing source and destination parent directory, diagnostic information can be obtained:

```java
FileStore sourceStore = Files.getFileStore(source);
FileStore destinationStore = Files.getFileStore(destinationDirectory);

System.out.println(sourceStore.name() + " / " + sourceStore.type());
System.out.println(destinationStore.name() + " / " + destinationStore.type());
```

`name()` and `type()` information is useful for logging and diagnostics, but do not compare name or type strings to definitively conclude two paths support atomic move. `FileStore.equals()` is also provider-dependent. A more reliable approach is requesting atomic move and handling `AtomicMoveNotSupportedException` per policy.

`Files.getFileStore()` requires the specified path to exist. Therefore, use the already-created destination parent directory, not a non-existent target file path, to obtain the `FileStore`.

## Metadata when moving across filesystems

Copying data does not necessarily preserve all metadata. Each filesystem may support a different set of attributes.

| Metadata | Capability when copying across FileStores | Notes |
|---|---|---|
| Byte contents | Can be copied completely | Must verify size and checksum |
| Modification time | May be preserved with `COPY_ATTRIBUTES` | Timestamp precision may differ |
| Access/creation time | Provider-dependent | May not be supported or settable |
| POSIX permissions | Depends on destination filesystem | Source permissions may be invalid on destination |
| Owner/group | Depends on privileges and platform | Processes often lack privileges to set arbitrary owners |
| ACL | Depends on provider and security model | Check ACLs after copying |
| Extended attributes | Not universally guaranteed | May need separate copying |
| Hard links | Cannot preserve hard link relationships across FileStores | Copy becomes a new object |
| Symbolic links | Must decide whether to copy link or target contents | Target path may no longer be valid at the new location |

If metadata carries security or business significance, define the list of required attributes, verify after copying, and reject publication if unmet. Do not assume `COPY_ATTRIBUTES` is a complete copy of all attributes.

## Moving symbolic links and directories

Before moving, determine what type of entry the source is. `Files.isRegularFile(source)` follows symbolic links by default; use `NOFOLLOW_LINKS` when checking the named entry itself.

For symbolic links, there are two different policies:

- **Move the link itself:** preserve the path stored in the link. After moving to another directory, a relative link may point somewhere else or become dangling.
- **Copy target contents:** follow the link and copy the data the link points to. The result is a regular file, no longer a symbolic link.

Do not choose one of the two policies automatically. Backup or migration specifications must explicitly state whether links are preserved or contents materialized.

Moving a directory across two FileStores is more complex than a single file. It requires traversing the tree, copying each file and directory, handling symbolic links, permissions, open files, directory creation order, checksums, and partial errors. Only after the entire destination tree is verified should a manifest be published or the staging directory renamed inside the destination FileStore. Only delete the source tree after the destination state is confirmed. Do not assume `Files.move()` can move a non-empty directory tree across two filesystems portably.

## Recovery when the process stops mid-way

Moving across two FileStores is a multi-step workflow. Treat it as a state machine to define behavior on restart.

| Observed state | Meaning | Recovery action |
|---|---|---|
| Source only | Copy or destination publication has not started | Can restart if source is valid and no other job is running |
| Source and `.part` file | Copy incomplete or not published | Verify owner/generation; delete incomplete temp file or resume per journal |
| Source and verified final target | Target published, source deletion incomplete | Keep target, retry deleting source |
| Verified final target only | Move completed, or source was already cleaned up | Mark complete per manifest |
| Final target exists but checksum wrong | Corrupt target or wrong name used | Quarantine and report error; do not delete source |
| Source and target share logical name but have different contents | Conflict or two competing writers | Stop and resolve by generation/ID; do not overwrite blindly |

A journal or manifest can store `operationId`, source path, target path, checksum, size, generation, and current state. Write the journal in a suitable durable order before performing irreversible steps. On restart, the application reads the journal and inspects actual state on both FileStores.

Do not rely solely on the `.part` name to delete temporary files. The file may belong to a running process. Use names containing an operation ID, identifying metadata, and a lease/lock mechanism; only clean up expired operations or those confirmed to have no remaining owner.

### Why can't the source be deleted right after starting the copy?

If the source is deleted before the target is published and verified, running out of disk space or losing connection can leave no complete copy of the data. The order copy-first, verify-next, publish, and then delete retains at least one valid copy in most recoverable states.

In exchange, for a period of time both copies coexist. The system must avoid reading the two copies as two independent objects or allowing a writer to update one copy while the other is already published. A stable ID/generation and state manifest solve this.

## Concurrency and idempotency

Two workers may simultaneously request moving one source to the same target. Without coordination, they may create two temporary files, both publish, or one worker may delete the source while the other is still copying.

Required measures:

- Use a stable `operationId` for a move request.
- Lock by record ID or record a `MOVING` state in business metadata.
- Only one worker is authorized to publish the target generation.
- Staging names must be unique and tied to the operation ID.
- If the target already exists, verify generation/checksum/ID before treating it as the result of the same operation.
- Delete the source only when the corresponding target is verified and no valid writers remain on the source.
- Design retry operations so they can rerun without overwriting a different target or accidentally deleting a new source.

`FileLock` can help coordinate cooperating processes, but it does not lock pathnames themselves and does not stop non-compliant processes. The lock file must reside in a trusted directory, have a stable lifecycle, and use the same protocol across all writers.

## Errors to handle separately

| Error | Possible cause | Appropriate action |
|---|---|---|
| `AtomicMoveNotSupportedException` | Destination FileStore does not support atomic rename | Keep source; use copy-to-temp then publish via a mechanism the destination supports, or stop if cannot guarantee |
| Cross-device `FileSystemException` | Cross-volume rename unsupported | Identify cause; execute copy/verify/publish/delete workflow |
| `AccessDeniedException` | Insufficient permissions to read source, write target, or delete source | Keep data; report required permissions, do not fall back blindly |
| `NoSuchFileException` | Source deleted/renamed or target directory vanished | Re-read journal and actual state; do not assume operation did not run |
| `FileAlreadyExistsException` | Temp or target name occupied | Use a new operation ID or verify target belongs to same operation |
| `FileSystemException` due to out of space | Destination out of space | Keep source, clean up invalid operation's staging, and retry later |
| Error deleting source after publish | Target published but source remains | Record cleanup pending state; retry deletion, do not delete target |
| Checksum mismatch | Incomplete copy, source modified, or storage error | Do not publish; keep source, quarantine staging, and investigate |

Do not catch generic `IOException` and fall back to `Files.copy()` regardless of cause. If the source does not exist or permission is denied, copy will fail too and may create a more confusing state. Classify errors, keep the source, and record operation state before retrying.

## Testing moves across two FileStores

Testing on two directories on the same drive does not prove the cross-filesystem workflow works. Create an environment with two genuinely different FileStores/volumes, such as separate volumes, separate mount points, or an equivalent test environment.

Critical test cases:

1. Move small files, large files, and empty files; verify size and checksum.
2. Source and target on the same FileStore; verify atomic move path.
3. Source and target on different FileStores; verify copy, publish, and delete workflow.
4. Atomic move rejected; verify source remains intact and staging file is cleaned up per policy.
5. Out of disk space during copy; final target does not appear and source remains.
6. Stop process after copy, after force, after publish, and before delete; verify recovery for each state.
7. Source modified during copy; verify checksum/lock detects it or snapshot protocol prevents modification.
8. Target already exists with the same checksum and with a different checksum; verify idempotency and conflict handling.
9. Insufficient permission to delete source; verify target is kept and cleanup pending is recorded.
10. Files with symbolic links, hard links, ACLs, or special metadata; verify explicit preservation policy.
11. Two processes moving the same operation simultaneously; only one process publishes and deletes the source.
12. Backup and restore after an interrupted operation; verify journal/manifest is sufficient to resume safely.

Crash tests should stop the process at observable points, not just throw exceptions within the same thread. The goal is to prove that after restart, the system loses no valid data copy and publishes no unverified copy.

## Decision workflow

Before moving, determine:

1. **Are source and target on the same FileStore?** If unsure, attempt requesting atomic move and handle errors per contract; `FileStore.name()`/`type()` only assist diagnostics.
2. **Is atomicity required at the target name?** If yes, staging must reside on the destination FileStore and the publish step needs atomic move within that FileStore.
3. **Can the source change during the copy?** If yes, a lock or immutable snapshot is needed.
4. **Which metadata must be preserved?** Specify contents, timestamps, permissions, ACLs, owner, and symbolic links.
5. **How is the copy verified?** Use size, checksum, header, and business keys.
6. **When may the source be deleted?** Only after the target has been published and verified.
7. **How to recover if stopped mid-step?** Use operation ID, journal/manifest, and idempotent states.
8. **Has it been tested on two real FileStores?** Check permissions, disk space, atomic move, force, and backup/restore behavior.

## Conclusion

Moving across two filesystems cannot be treated as a single atomic rename. Copy into a temporary file directly on the destination FileStore, synchronize and verify contents, publish via atomic move within the destination filesystem if supported, and only then delete the source. If copy, publish, or delete fails, preserve the valid data copy and record state for recovery. The workflow must clearly define metadata, symbolic links, writer locks, idempotency, and crash points. With a copy–verify–publish–delete approach, applications can move data across different volumes while still controlling incomplete states and preventing data loss on errors.
