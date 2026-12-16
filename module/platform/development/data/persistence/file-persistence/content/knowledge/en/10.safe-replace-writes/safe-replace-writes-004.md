# Distinguishing Content Write Completion from Publication Rename

When updating a critical data file, an application typically needs two distinct operations: **completing the write of the new version's contents** and **publishing that version under the name readers use**. Finishing writing bytes to a temporary file does not mean readers already see the new version. Conversely, a successful file rename does not by itself prove the contents have been durably written to the device.

A safe replacement workflow separates these two phases. The writer creates a temporary file, writes all bytes, flushes/forces as required, closes resources, and validates the contents. Only then does the writer rename the temporary file to the target name, typically using `Files.move` with `StandardCopyOption.ATOMIC_MOVE` when the filesystem supports it. The moment of rename is the publication point for new opens of the path; ensuring the data survives a power loss is a separate durability concern.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage using Java `Path`, `Files`, record formats, directory organization, atomic writes, and crash recovery. Examples use Java 11 or later. Code snippets illustrate method bodies and include the necessary exception declarations.

## Objectives

After this lesson, you will be able to:

- Distinguish content write completion, data synchronization, and filename publication.
- Explain the roles of buffers, `flush()`, `close()`, `FileChannel.force()`, and atomic move.
- Design a workflow for writing to a temporary file on the same filesystem as the target file.
- Identify the publication point and the state readers observe before/after replacement.
- Handle write errors, close errors, validation errors, move errors, and temporary file cleanup without masking the primary error.
- Analyze the remaining state when a process stops at each step.
- Coordinate multiple writers and design recovery when atomic move is unsupported.

## 1. Two phases with two different purposes

Suppose the application stores data at `data/current.json`. Readers open this path to obtain the current state. When updating, the writer can write the new version to a temporary file such as `data/.current-<id>.tmp`, then replace `current.json` after the data is ready.

The two phases have distinct purposes:

| Phase | Work | Desired outcome |
|---|---|---|
| Content completion | Write all bytes to temp file, handle buffers, force as required, close resources, and validate format | The temporary file contains a complete version that can be read and verified. |
| Publication | Move/rename temporary file to target path | New opens against the target path can see the new version per filesystem semantics. |

Do not conflate these two concepts into a single `written=true` flag. A file may have finished writing without being published; or the target name may have been replaced while durability after a power failure still depends on the filesystem and device.

### Lifecycle illustration

```text
Target path currently contains old version
                 |
                 v
     Create temp file on same filesystem
                 |
                 v
        Write full new contents
                 |
                 v
        Flush / force / close
                 |
                 v
       Validate format and hash
                 |
                 v
      Atomic move to target name
                 |
                 v
       New version is published
```

Before the move step, readers using the target name still see the old version. After the atomic move succeeds, new opens by the target name see the new version. Handles already opened beforehand may continue referencing the old object depending on the operating system; this behavior is analyzed later.

## 2. What does content write completion mean?

A `write()` call returning normally does not necessarily mean all contents have left Java buffers or have been durably written. Distinguish the buffer and resource layers:

1. **Application buffer:** for example, `BufferedWriter` holds data in Java memory before forwarding it to the underlying stream.
2. **Stream/channel:** receives bytes from the application and forwards I/O requests to the provider/OS.
3. **Page cache and device cache:** the operating system or device may temporarily hold data before writing to storage media.
4. **File in the namespace:** a pathname points to a file object. This is the layer modified during rename/move.

Therefore, "write completion" must be defined according to the application's requirements. For a temporary file intended for publication, the workflow usually requires:

- All expected bytes have been transferred through `write` calls.
- Java buffers have been flushed or writer resources have been closed normally.
- If durability is needed, `FileChannel.force(true)` is called before closing the channel.
- The file has passed size, checksum, and format structure checks.
- No writer continues modifying the temporary file.

Only when the required conditions are met does the writer move to the publication phase.

## 3. `write`, `flush`, `close`, and `force` are not the same

| Operation | Role | What must not be assumed |
|---|---|---|
| `write()` | Transfers bytes/characters to the next I/O layer | Does not guarantee the entire buffer was processed or data is durable. |
| `flush()` | Pushes buffered data in the Java layer down to the underlying stream | Does not guarantee bytes have reached the storage device. |
| `close()` | Finalizes the resource; buffered writers/streams typically flush before closing | Not a universal guarantee against power loss. |
| `FileChannel.force(false)` | Requests synchronizing file contents | Does not request synchronizing all file metadata. |
| `FileChannel.force(true)` | Requests synchronizing file contents and metadata | Does not automatically guarantee directory entries after a rename are durable across all platforms. |
| `Files.move(..., ATOMIC_MOVE)` | Changes the namespace in an atomic operation if supported by the provider | Does not automatically force contents or guarantee durability after power loss. |

With `BufferedWriter`, `flush()` pushes buffered characters to the underlying writer. If the underlying writer is an `OutputStreamWriter`, data is encoded into bytes and forwarded. `close()` typically performs a flush and closes the underlying layer. If `flush`/`close` fails, the application must treat the write operation as failed.

`FileChannel.force(true)` is a stronger synchronization request in Java NIO.2. It is appropriate when the application needs to request that file contents and metadata be updated to the storage device. However, the actual contract also depends on the provider, filesystem, operating system, controller, and device caches. In particular, Java does not provide a universal portable API to force directory entries after a rename operation.

## 4. Why is writing directly to the target file dangerous?

Suppose `current.json` contains a valid state. If a writer opens the file with `TRUNCATE_EXISTING`, old contents are truncated before the new contents finish writing:

```java
Files.writeString(
        target,
        newContent,
        StandardCharsets.UTF_8,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING);
```

If the process stops mid-write, readers may see an empty file or only partial new contents. The old version was already lost at the moment of truncation. If the data cannot be regenerated, this is a severe risk.

Writing to a temporary file preserves the old version until the new contents are complete. If writing or validation fails, the application discards the temporary file and continues using the old target file. Only the publication step changes the target name.

## 5. Creating the temporary file on the same filesystem as the target

Atomic move can usually only be supported when source and target reside on the same filesystem. Thus, the simplest approach is creating the temporary file inside the parent directory of the target file:

```java
Path target = Path.of("data", "current.json").toAbsolutePath().normalize();
Path parent = target.getParent();
Files.createDirectories(parent);

Path temporary = Files.createTempFile(parent, ".current-", ".tmp");
```

The temporary filename should:

- Not collide with filenames readers consider current data.
- Have a clear identifier for cleanup and monitoring.
- Be uniquely created, avoiding two writers sharing one temporary file.
- Reside on the same filesystem as the target if atomic move is required.
- Not be scanned by ordinary readers as a published record.

Do not place temporary files in a shared `/tmp` directory if that directory may reside on a different filesystem from the data directory. Moving across two filesystems may fail or have to fall back to copy-then-delete, losing atomic guarantees.

## 6. Writing all bytes to the temporary file

`FileChannel.write(ByteBuffer)` may write fewer bytes than remain in the buffer. The writer must loop until the buffer is completely consumed. The following example writes the payload to a temporary file and requests `force` before closing the channel:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeAndForce(Path temporary, byte[] payload) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(payload);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }

        channel.force(true);
    }
}
```

Upon exiting the try-with-resources block, `FileChannel` is closed. If `write` or `force` throws an error and `close()` also fails, the first exception remains the primary exception, and the close error is stored in `getSuppressed()`. The caller must not proceed to publish the temporary file when this method throws an error.

For large payloads, there is no need to hold the entire contents in a `byte[]`. You can read from the source buffer by buffer and write sequentially to the channel while updating a checksum. The rule remains the same: all expected bytes must be written; then force/close and validate before moving.

## 7. Validating contents before publishing

Writing the full byte count only confirms byte transfer completed per the `write` calls. The file can still have the wrong format, missing records, invalid lengths, or a checksum mismatch. Before publishing, check format-specific conditions:

- Size equals the expected value or is within allowed bounds.
- Magic number and format version are supported.
- Length/offset fields fall within file bounds and do not cause overflow.
- Record count and record boundaries are valid.
- Checksum/hash matches the value computed from the contents.
- Critical business invariants are satisfied.

For small files, you can re-read the entire file to check. For large files, use a stream or channel to compute the digest and parse sequentially, avoiding loading the whole payload onto the heap. If the file has been forced and no writer continues modifying it, re-reading helps catch application-layer errors before publishing.

Example checking minimum size and header:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void validateHeader(Path temporary) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary, StandardOpenOption.READ)) {
        if (channel.size() < 16) {
            throw new IOException("File is shorter than the header");
        }

        ByteBuffer header = ByteBuffer.allocate(16);
        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                throw new IOException("Truncated header");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
        }
        header.flip();
        validateMagicAndVersion(header);
    }
}
```

`validateMagicAndVersion` is an application-defined function. Validation must read the exact format and reject unsupported versions; do not guess the structure when the header is wrong.

## 8. Renaming to publish the new version

Only after the temporary file has been written, forced, closed, and validated successfully does the writer perform the move:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

void publish(Path temporary, Path target) throws IOException {
    Files.move(temporary, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
}
```

If the provider supports atomic move, the name change is performed as an atomic operation in the namespace. Readers opening the target path will see either the old version or the new version, rather than seeing a target file being partially written under that same name.

### `ATOMIC_MOVE` has limitations

- The provider may throw `AtomicMoveNotSupportedException` if it does not support atomic operations.
- Atomic move does not automatically synchronize file contents; writing and forcing must be completed beforehand per durability requirements.
- When the target already exists, the `Files.move` contract with `ATOMIC_MOVE` leaves replacement up to the implementation: the provider may replace the target file or throw `IOException`.
- When using `ATOMIC_MOVE`, other options may be ignored per the API contract; do not treat `REPLACE_EXISTING` as a portable guarantee for atomic replacement.
- Moving across two filesystems usually cannot be performed atomically.

If atomic publication is a mandatory requirement, treat `AtomicMoveNotSupportedException` or target-replacement failures as errors to handle. Do not automatically fall back to a regular move without clearly defining what intermediate states readers might observe and how recovery will handle them.

### Publication point

Before `Files.move` completes, the target name still represents the old version. When the atomic move succeeds, the target name represents the new version in the filesystem namespace. This is the publication point of the new version.

The publication point does not mean every running reader immediately switches to the new version. Readers that already opened the old file may continue reading the old object; readers reopening the path after the move will resolve the new name. If the application needs a reader to stay consistent throughout a processing session, the reader should open once and use the same handle until finished.

## 9. A safe replacement method

The following example combines creating a temporary file, writing all bytes, forcing, closing, validating, and atomic moving. If any step fails before publication, the method attempts to clean up the temporary file while preserving the primary error.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void safeReplace(Path requestedTarget, byte[] payload) throws IOException {
    Path target = requestedTarget.toAbsolutePath().normalize();
    if (target.getFileName() == null) {
        throw new IllegalArgumentException("Target must name a file");
    }

    Path parent = target.getParent();
    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".pending-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(payload);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        validatePayload(temporary);

        Files.move(temporary, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (IOException | RuntimeException | Error failure) {
        if (!published) {
            try {
                Files.deleteIfExists(temporary);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}
```

`validatePayload` is an application function responsible for parsing and checking format, checksum, or business invariants. The example uses `byte[]` to make control flow clear; for large data, stream from the source into the channel. If the target already exists, replacement behavior with atomic move is provider-dependent as noted. The method intentionally does not fall back when atomic move is unsupported.

If `Files.move` succeeds, `published` is set to `true` and the temporary file no longer exists under its old name. If writing, forcing, closing, validation, or moving fails, cleanup is attempted. If cleanup also fails, the cleanup error is attached to the primary exception as a suppressed exception so the original cause is not masked.

## 10. Post-crash state at each step

A safe workflow must predict the remaining state if the process stops at any point:

| Stop point | Target file | Temporary file | Action on restart |
|---|---|---|---|
| Before creating temp file | Old version | None | Continue using old version. |
| After creating temp file | Old version | Empty file | Identify as orphaned staging; clean up per policy. |
| Mid-write | Old version | Incomplete contents | Do not publish; check age/lock then clean up or quarantine. |
| After write, before force | Old version | Bytes transferred via API, durability unconfirmed | Do not publish; inspect or discard temp file. |
| After force/close, before validation | Old version | Contents complete per writer workflow | Re-run validation or clean up per operation state. |
| After validation, before move | Old version | Valid temp file | May retry publication if manifest/operation confirms this is a complete version. |
| During / right after move | Depends on namespace state guaranteed by provider | Temp name may or may not remain | Read target name, check version/hash; do not infer solely from temp existence. |
| After successful move | New version published | Temp name gone | Verify new generation and continue. |

An atomic move helps prevent the target name from pointing to a partially copied record under conditions supported by the provider. However, if the machine loses power right after the move, whether the new name still exists after startup depends on the durability of directory metadata and the filesystem. Java NIO.2 has no universal portable API to force a directory; systems requiring high guarantees must test on the deployment platform and have backup/recovery.

### Do not automatically publish every leftover temporary file

A temporary file remaining after a crash may be completely written but unvalidated data, or data truncated mid-way. Do not rely solely on file size or filename to decide to publish. A manifest/operation marker can record generation, checksum, validation state, and transaction ID. Startup recovery must verify contents before resuming publication.

## 11. Multiple writers replacing the same file

Two writers updating `current.json` concurrently may create two valid temporary files and sequentially move them to the target name. Each move may be atomic, but the sequence of updates does not automatically prevent lost updates: the later writer can overwrite the result of the earlier writer.

A simple protocol uses a stable lock file:

1. Open `locks/current.lock` and acquire a `FileLock`.
2. Re-read the current version after acquiring the lock.
3. Generate new data based on the latest version.
4. Write, force, close, and validate the temporary file.
5. Publish via atomic move.
6. Release the lock when complete.

All writing processes must follow the same protocol. Do not delete and recreate the lock file while another process holds the lock; on some filesystems, processes may accidentally lock two different file objects with the same name. `FileLock` also has provider- and network-filesystem-dependent limits; test in the deployment environment.

If the data has multiple readers and writers, you can use immutable generations with a `CURRENT` pointer. The writer creates a new generation and atomically publishes the pointer; readers read the pointer once and use that generation for the entire session. This mechanism prevents readers from mixing data across generations, though retention must keep old generations until readers finish.

## 12. When atomic move is not possible

If the provider does not support `ATOMIC_MOVE`, the application must choose an explicit policy:

### Atomicity is mandatory

Do not publish via a regular move. Keep the old target version, report an error, and leave the temporary file in a state that can be cleaned up/quarantined per policy. You can switch to an immutable-generation design and update a small pointer if the filesystem supports atomic replacement for that pointer.

### Controlled non-atomic move is acceptable

Use only when business requirements accept the possibility of readers observing intermediate states or the application has a sufficiently strong recovery protocol. Document the states that may appear, how readers detect incomplete files, and how startup recovery picks a valid version. Do not assume a regular move is always implemented as copy-then-delete or always exhibits one specific behavior; that is a provider detail.

### Use generations and a manifest

For multiple related files, create a new generation directory, write payload/index/manifest, validate everything, and then publish a pointer such as `CURRENT`. Readers only use the generation indicated by the pointer. This approach reduces the number of objects that need replacing at the publication point and supports rollback, though it still requires an atomic move or a publication mechanism with equivalent guarantees.

## 13. Readers observing old and new versions

Replacing a filename does not mean all already-open handles automatically switch to the new object. On POSIX-like systems, old handles generally continue accessing the object opened prior to the rename; new opens against the target name will access the new object. On Windows, rename/replace may be rejected if an open handle does not allow delete/rename sharing permissions.

Therefore:

- Readers should open the file once per processing session and use the same handle until finished.
- If a reader needs the latest data, reopen the path after publication succeeds.
- Do not delete the old generation immediately when the pointer changes if readers may still hold handles or have not yet opened the payload.
- Test rename/replace while a reader holds a handle on supported operating systems.

A `Path` is only a name resolved at operation time. It is not an auto-updating reference to new contents after a move.

## 14. Distinguishing atomicity, visibility, and durability

Three properties that are often confused:

| Property | Question | Related mechanism |
|---|---|---|
| Atomicity | Does a reader see part of the replacement operation or only before/after states? | Atomic move within provider-supported scope. |
| Visibility | From what moment do new opens by the target name see the new version? | Publication point when move succeeds. |
| Durability | After a system crash or power loss, does the published version still exist? | Forcing data/metadata, filesystem and device durability, platform-specific namespace sync, backups. |

Atomicity does not automatically imply durability. Calling `force(true)` on a temporary file does not automatically publish the new name. An atomic move does not automatically force contents. A durable storage workflow must combine mechanisms according to requirements and test both process crashes and power loss/restarts on a real filesystem.

## 15. Common mistakes

### Publishing before closing the writer

If the writer still has buffers or an open handle, readers may see incomplete contents or the writer may keep modifying the object after the rename. Close the writer and handle close errors before moving.

### Treating `flush()` as `force`

Flush only pushes Java buffers down to the underlying layer. If durability is needed, use `FileChannel.force` per policy and understand provider limits.

### Moving a temporary file from a different filesystem

The move may fail or not be atomic. Create the temporary file in the same parent directory as the target.

### Automatically falling back to a regular move

Falling back can alter the contract readers rely on. Only allow it when the application has defined intermediate states and corresponding recovery.

### Using `REPLACE_EXISTING` as an atomic-replacement guarantee across all providers

When using `ATOMIC_MOVE`, behavior with an existing target is implementation-dependent. Test the actual provider and define error-handling behavior.

### Letting cleanup errors mask write/move errors

If deleting the temporary file also fails, attach the cleanup error to the suppressed list of the primary error. Do not ignore or replace the original cause.

### Checking only the existence of a temporary file after a crash

A remaining file does not mean contents are complete. Verify the manifest, checksum, format version, and operation state before retrying publication.

### Publishing multiple files with multiple independent moves

Two or more moves do not form a transaction. Use generations/manifest and a single shared publication point.

## 16. Testing a safe replacement workflow

Test on temporary directories and a filesystem close to production. Include the following cases:

1. Successful write, successful force/close, successful validation, and successful atomic move.
2. Failure mid-write of the payload; confirm old target file is unchanged.
3. Failure during `force` or `close`; confirm temporary file is not published.
4. Validation failure due to wrong header, version, length, or checksum.
5. Atomic move unsupported; confirm policy does not fall back unexpectedly.
6. Target already exists; confirm replacement behavior on the target provider.
7. Temporary file cleanup fails; confirm cleanup error is in the suppressed list.
8. Two writers updating concurrently; confirm locks or version checks prevent lost updates.
9. Reader holds handle during replacement; confirm behavior on Windows and POSIX.
10. Process stops after each step; restart and run recovery to select a valid version.
11. Test backup/restore to confirm a previous version can be recovered.

Record the Java runtime, operating system, filesystem, volume type, file size, open options, move result, and full exceptions. A test on a local drive does not prove identical behavior on a network filesystem or container volume.

## 17. Practical principles

- Write new contents to a temporary file and leave the old target file intact throughout preparation.
- Write all bytes; handle partial writes; flush/force and close as required.
- Verify format, size, checksum, and invariants before publishing.
- Create the temporary file on the same filesystem as the target file.
- Only treat the move as the publication point once the operation completes per the provider's contract.
- Do not confuse atomic move with durability; forcing a file does not automatically synchronize directory entries.
- Preserve the primary error when cleanup also fails by using suppressed exceptions.
- Use locks or a generation protocol when multiple writers exist.
- Design recovery for orphaned temporary files and test after crashes.

## Practice exercise

Write a method `safeReplace(Path target, byte[] content)` that creates a temporary file in `target`'s parent directory, writes all bytes using `FileChannel`, calls `force(true)`, closes the channel, validates the header and checksum, and publishes using `Files.move` with `ATOMIC_MOVE`. If atomic move is not supported, the method must throw an error and leave the old target file untouched. If temporary file cleanup fails, add that error to the suppressed list of the primary exception.

Next, write tests for each stop point: after creating the temporary file, mid-write, after force, after validation, and after move. Restart the program from the remaining states to verify that readers only accept the published target file or generation that has been validated.

Finally, run tests with a reader holding the target file open and two competing writers. Document the differences between visibility, atomicity, and durability on the target filesystem; add locks/generations if needed to protect concurrent updates.
