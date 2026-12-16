# Risks of Truncating the Old File Before Writing the New Version

When updating a data file, the shortest way to write it is often to open the old file in write mode, erase its current contents, and then write the new contents. This approach seems reasonable if the write always completes, but the open operation can **truncate the file right from the start**. If the process stops, the device runs out of space, or an I/O error occurs afterward, the old version is already lost while the new version is still incomplete.

This is one of the most dangerous bugs in file-based storage: the application loses a valid version of the data before it has a valid replacement. Calling `flush()`, `close()`, or `FileChannel.force()` afterward cannot recover the old bytes that were truncated.

This lesson is within the scope of **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based storage in Java via **Path**, **Files**, record formats, and directory organization. When updating a record, it is necessary to distinguish direct writes, append writes, and safe replacement; clearly identify when the old version can be lost; and design appropriate validation, backup, synchronization, and recovery mechanisms.

## 1. When does file truncation occur?

In Java NIO, text and byte writing APIs can truncate existing contents via default options or explicitly passed options. Some common examples:

| File open method | Behavior when file already exists |
|---|---|
| `Files.newBufferedWriter(path)` with no options | Opens for writing, creates if missing, and truncates old contents |
| `Files.writeString(path, text)` with no options | Creates if missing and replaces existing contents |
| `Files.write(path, bytes)` with no options | Creates if missing and replaces existing contents |
| `new FileOutputStream(file)` | Truncates the existing file before writing |
| `FileChannel.open(path, WRITE, TRUNCATE_EXISTING)` | Truncates the existing file when opened for writing |
| `FileChannel.open(path, WRITE)` | Does not automatically truncate existing contents; initial write position is at the beginning of the file |
| `Files.newOutputStream(path, APPEND)` | Appends to the end of the file according to the open option |

Options that must be clearly understood:

- **CREATE:** creates the file if it does not exist; if it already exists, opens the existing file.
- **CREATE_NEW:** creates a new file and fails if the path already exists.
- **TRUNCATE_EXISTING:** truncates the file size to 0 when opened with write access.
- **APPEND:** writes data at the end of the file.
- **WRITE:** opens the file for writing.

Do not rely on defaults when the behavior affects old data. Passing explicit options helps code readers see clearly whether an operation can erase contents.

Note: omitting `TRUNCATE_EXISTING` does not automatically turn an in-place write into a safe replacement. With `FileChannel` opened using `WRITE`, the initial position is the start of the file. If you write new contents shorter than the old contents without truncating the tail, old bytes at the end may remain. If you explicitly call `truncate()` after writing, there is still a time window where a reader sees intermediate data and a failure between steps can corrupt the primary copy. A separate temporary file remains the more appropriate approach when the old version must be preserved.

## 2. Example of a direct write at risk of data loss

The following code is often used to save a snapshot, but has a large risk window:

`Files.writeString` has been available since Java 11. On older Java versions, `Files.newBufferedWriter` or `Files.write` can also open a file in a create-and-truncate mode in a similar way.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void saveDirectly(Path file, String content) throws IOException {
    Files.writeString(file, content, StandardCharsets.UTF_8);
}
~~~

If `file` already exists, `Files.writeString` defaults to an open mode equivalent to creating if missing, truncating current contents, and writing. The old file can be truncated as soon as the open operation is performed, before all of the new contents are written.

Another example:

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

static void saveWithStream(Path file, String content) throws IOException {
    try (FileOutputStream output = new FileOutputStream(file.toFile())) {
        output.write(content.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

The `FileOutputStream(File)` constructor in write mode truncates existing file contents by default. `try-with-resources` ensures the stream is closed, but does not preserve the old version if the write process fails.

If the goal is to create a new record and reject duplicate names, use `CREATE_NEW`. If the goal is to replace an existing record, do not open the primary file directly with `TRUNCATE_EXISTING` when old data must be protected.

## 3. Failure windows after truncation

Suppose the file `account.dat` currently contains valid version A. The application wants to replace it with version B and opens the primary file in truncate mode.

~~~text
Initial state:        account.dat = valid version A
Open for writing:     account.dat is truncated to 0 bytes
Partial write:        account.dat = part of version B
Write complete:       account.dat = version B in cache/stream
Sync and close:       requests write completion per selected API
~~~

If a failure occurs at each stage, the outcome can differ:

| Time of failure | Possible remaining state | Consequence |
|---|---|---|
| Before opening the file | Version A | No data loss from this update |
| After opening and truncating, before the first new byte | Empty file | Version A is lost |
| Mid-write | File contains partial B | Readers may read missing or malformed data |
| During flush or close | Part or all of the new data is unconfirmed | Cannot assert the record is complete |
| When `force` or `sync` fails | Write state has not reached the required sync level | Durability is not confirmed |
| After write completes but before verification | Possibly B, but unverified | Format or checksum errors may remain undetected |

The key point is that version A is destroyed too early. Even if a normal write usually finishes very fast, the application must still handle cases where the process is killed, the machine loses power, the volume becomes read-only, quota is exhausted, or the device encounters an error.

## 4. Why flush, close, and force cannot save the old version

These three operations have different roles:

- **flush():** pushes data sitting in the Java stream buffer down to the underlying layer.
- **close():** terminates the stream and releases resources; buffered output streams usually flush remaining data.
- **FileChannel.force(true)** or **FileDescriptor.sync():** requests the operating system to synchronize file contents and metadata according to the capabilities of the provider and device.

The operations above can help complete or increase durability for the new data. They do not save the old version that was erased by the truncate operation. If writing B fails after A has already been truncated, `force` cannot reconstruct A.

Therefore, the requirement "new data is synchronized" and the requirement "the old version is kept until the new version is valid" are two separate conditions. A safe replacement process must satisfy both when required by the business logic.

## 5. Consequences for integrity and availability

Truncating a file before writing can cause more consequences than a single read error:

- **Loss of the latest valid version:** the application no longer has data to roll back to.
- **Truncated records:** the parser may hit EOF mid-field or mid-record.
- **Half-old, half-new state:** if multiple regions are written separately, some fields may belong to the old version and others to the new version.
- **Readers observe intermediate data:** a reader opening the file while a writer is writing may read an empty file or partial contents.
- **Ambiguous state on restart:** the file exists, but it is unclear whether it is a valid empty record or a corrupted record.
- **Loss of recoverability:** without a backup or journal, the old data may have no remaining source for recovery.

A file with size greater than 0 does not mean it is valid either. Header, version, payload length, checksum, and business invariants must be verified before accepting the record.

## 6. Do not check first and then write directly

Another common pattern is checking whether the file exists before opening it:

~~~java
if (Files.exists(file)) {
    Files.writeString(file, newContent, StandardCharsets.UTF_8);
}
~~~

This check does not make the write safer. `Files.writeString` still truncates the old contents when opened. Furthermore, between `exists` and `writeString`, another process can delete or replace the path. This is a TOCTOU (time-of-check to time-of-use) bug.

If the application needs to create a new file and reject an existing name, use `CREATE_NEW`. If it needs to update an existing record, perform a replacement workflow with staging and writer coordination. `Files.exists()` is only a point-in-time observation, not a lock, and does not preserve the path state.

## 7. Safe replacement workflow using a temporary file

A common way to avoid destroying the old version too early is to write the new version to a **separate temporary file**, verify it, and only then publish it with a move operation. General workflow:

1. Normalize the target path and ensure the parent directory exists.
2. Create a temporary file with a unique name in the **same directory** as the target file.
3. Write the full new contents to the temporary file.
4. Flush stream buffers if any, and call `FileChannel.force(true)` when durability requirements demand it.
5. Close the channel and verify the format, length, checksum, or contents of the temporary file.
6. Move the temporary file to the target name using `ATOMIC_MOVE` if the provider and filesystem support the exact semantics needed.
7. Only confirm the update as successful after the publication step completes.

The temporary file should be in the same directory because atomic move operations are usually only supported within the same filesystem. Do not assume the system temp directory (`java.io.tmpdir`) resides on the same volume as the data directory.

~~~text
account.dat (valid version A)
        |
        | create and write separately
        v
account.dat + account-<unique>.tmp (building B)
        |
        | write fully, force, verify B
        v
account.dat (A) + account-<unique>.tmp (valid B)
        |
        | publish via verified-supported atomic move
        v
account.dat (version B)
~~~

Throughout the entire preparation phase, the primary file A remains intact. If writing or verifying B fails, the application can discard the temporary file and continue using A.

### 7.1. Example of writing a temporary file and sync requirements

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeTempAndForce(Path temp, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }
}

static Path createStagedFile(Path target, String content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    if (absoluteTarget.getFileName() == null) {
        throw new IllegalArgumentException("Target path must be a file");
    }

    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "record-", ".tmp");
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try {
        writeTempAndForce(temp, bytes);
        // You can re-read, parse, and verify the checksum of temp here.
        return temp;
    } catch (IOException | RuntimeException ex) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupFailure) {
            ex.addSuppressed(cleanupFailure);
        }
        throw ex;
    }
}
~~~

The `createStagedFile` function returns the path to the written and synchronized temporary file; it has not replaced the target file yet. Separating the preparation phase from the publication phase lets the caller verify the data before performing the final step. The caller must clean up the temporary file if it decides not to publish.

### 7.2. Publishing with ATOMIC_MOVE

When the provider supports atomic move as required, the temporary file can be published:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishNewFile(Path temp, Path target) throws IOException {
    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

The example above shows the case of publishing to a non-existent target name. When replacing an existing target file, you must clearly understand the provider's contract: per the `Files.move` specification, when `ATOMIC_MOVE` is used, other options are ignored, and whether an existing target is replaced or causes the operation to fail is implementation-dependent. `REPLACE_EXISTING` does not turn that behavior into a portable guarantee.

Therefore:

- Test replacing an existing target on the exact provider and volume used in deployment.
- Handle `AtomicMoveNotSupportedException` as a case requiring an explicit policy.
- Do not automatically fall back to a non-atomic copy or move if the requirement is that the old version must always be preserved.
- If the provider cannot satisfy the requirement, keep the old version and report an error, or switch to an immutable-version storage design.

Do not confuse **atomic** with **durable**. `ATOMIC_MOVE` makes observers see the rename as a single state transition when supported; it does not automatically synchronize file contents and does not guarantee directory metadata is durable after a power loss.

## 8. When an existing file cannot be atomically replaced

One option is to store data versions under immutable names instead of overwriting a single file. For example:

~~~text
records/
  account-v000041.dat
  account-v000042.dat
  commit-v000041.meta
  commit-v000042.meta
~~~

The workflow can be:

1. Choose a new generation under a writer lock.
2. Write `account-v000042.dat` using a non-existent name, force, and verify contents.
3. Write a temporary commit metadata file containing the generation, filename, and checksum.
4. Force the temporary metadata, then atomically move it to a unique, non-existent commit name.
5. On startup, scan commit metadata files, check the corresponding data version, and select the latest valid generation.
6. Only clean up old versions when retention and backup policies allow.

Because the new generation and commit names do not yet exist, the publication step can use an atomic move without needing to replace an old target file. This approach requires careful management of generations, writer locks, commit ordering, and garbage collection, but creates a version history and aids recovery when a write is interrupted.

Do not blindly pick the largest generation. Commit metadata must point to an existing file with the right size, checksum, and format. A generation that has a data file without a valid commit is only staged data and is not yet considered the official version.

## 9. Coordinating readers and writers

Replacing via a temporary file helps readers avoid seeing partially written contents in the primary file, but synchronization conventions are still needed when multiple threads or processes update concurrently.

- **Multiple writers:** two writers may both read the old generation, both create a new version, and publish sequentially; the second writer can unintentionally overwrite the first writer's changes. Use locks or check generation/version before committing.
- **Readers in the same JVM:** coordinate using a `ReadWriteLock` or a snapshot mechanism so readers get a consistent version.
- **Readers in another process:** if read-modify-write logic must be guaranteed, all processes must follow the same locking protocol.
- **Lock file:** use a separate stable lock name; do not delete and recreate the lock file after each use, as that can cause processes to lock different file objects.
- **Open handles:** rename/delete behavior for open files varies by OS and sharing mode; close unused resources and test on Windows, Linux, and macOS.

`FileLock` is advisory: a writer that does not follow the convention can still modify the data. The lock must cover reading the current state, deciding the generation, writing, and committing if the business logic requires preventing lost updates.

## 10. Verifying the new version before publishing

Do not merely check that the temporary file exists or has size greater than 0. Depending on the format, verify:

- Magic number and format version are correct.
- Payload length matches the header.
- Checksum or hash matches the payload.
- Required fields are present and within bounds.
- The record decodes or parses completely.
- Internal identifiers match the record name or key.
- Relationships between related records are not violated.

For large files, compute the checksum in a streaming manner instead of loading all contents into memory. If using a hash to verify integrity before publishing, compute it from the temporary file itself after writing and closing the writer. Checksums do not authenticate origin if someone who modifies the file can also modify the checksum; data from untrusted sources requires a MAC or digital signature with securely managed keys.

## 11. Error handling and cleaning up temporary files

Temporary files can be left behind if the application stops before publishing. Do not delete all `.tmp` files in the data directory because another process may be using them or they may not belong to the application.

Define clear conventions:

- Staging files have an application-specific prefix or directory.
- Each update has a transaction ID or generation.
- Only the writer owning the transaction may delete that transaction's staging file.
- On startup, verify staging files before deciding whether to resume, quarantine, or delete them.
- Do not automatically publish a temporary file simply because it looks newer than the primary file.

Example of a caller cleaning up a temporary file if writing or verification fails:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void discardStagedFile(Path temp, IOException original)
        throws IOException {
    try {
        Files.deleteIfExists(temp);
    } catch (IOException cleanupFailure) {
        original.addSuppressed(cleanupFailure);
    }
    throw original;
}
~~~

If the move operation returns an error, especially on a network filesystem, the actual state may need to be re-checked before retrying. Do not blindly repeat a commit operation: the first attempt may have completed on the server side even though the client received an error due to a dropped connection. Use the generation, checksum, or transaction ID to determine which version is published.

## 12. Recovery when the application restarts

Startup routines must distinguish the primary copy, backup copies, staged copies, and committed copies. An applicable sequence:

1. Read the primary copy and validate its structure, version, length, and checksum.
2. If the primary copy is valid, continue using it according to the current policy.
3. If the primary copy is invalid, locate the latest committed backup or generation and verify it before restoring.
4. Inspect staging files by transaction ID; only resume a transaction if metadata proves it was fully written and policy allows it.
5. Quarantine unidentified files for investigation; do not delete the only remaining data just because the parser cannot read it.
6. Log the recovery status, the chosen generation, and the reason other candidates were rejected.

Do not use file timestamps as the sole evidence for picking the newest version. Timestamps may have low resolution, be copied during a restore, or change during cross-system synchronization. Use monotonically increasing generations or sequence numbers in commit metadata.

If both the primary copy is valid and a newer staging file is valid, the decision of which version to choose must be based on commit state. A fully written but unpublished staging file might not have been business-confirmed. Only commit metadata or an equivalent protocol determines whether an update completed.

## 13. Backups and retaining old versions

Atomic replacement preserves the old version during the preparation phase, but after a successful commit, the old file may no longer exist at the primary name. If business requirements demand rollback or keeping history, backups or immutable generations must be maintained.

A backup policy must define:

- **Timing:** backup before updating, periodic snapshots, or retaining every generation.
- **Consistency:** locks or snapshots to avoid copying while a writer is modifying the data.
- **Location:** a copy on the same drive does not protect when the entire device fails; critical data needs an independent copy.
- **Verification:** check checksum, size, and readability after backing up.
- **Retention:** number of versions or duration to keep.
- **Recovery:** a tested restore procedure, not just a reverse copy command.

Do not treat a copy created while a file is being written directly as a valid backup. It may contain an intermediate state. If updating via temporary files and atomic moves, take snapshots of committed versions or retain immutable generations.

## 14. Comparing file update approaches

| Approach | Old version during write | Main risk | When suitable |
|---|---|---|---|
| Direct write with truncate | Erased immediately upon open | Empty or partially written file on error | Only for regenerable data or when old versions do not need to be kept |
| Append write | Preserved | Last record may be truncated; readers need framing | Append-only logs with record and recovery conventions |
| Write temp file then move | Preserved during preparation | Atomic move and durability depend on provider/filesystem | Snapshots or records needing safe replacement |
| Store immutable generations and commit manifest | Old generations are preserved | Requires managing manifest, generations, and garbage collection | Critical data needing rollback or recovery |
| Use a database or transactional store | Per the system's transaction mechanism | Requires operating another storage component | Multiple writers, complex queries, or multi-record transactions |

No single approach fits every application. The decision depends on whether old data is regenerable, acceptable data loss level, number of writers, filesystem type, and desired recovery capability.

## 15. Testing failure windows

A test that only verifies the final contents after a successful write is not sufficient to prove a safe replacement workflow. Failures must be injected at critical boundaries to confirm the old version remains usable until the new version is committed.

| Scenario | How to test | Result to verify |
|---|---|---|
| Failure before creating temp file | Make parent directory unwritable | Primary copy unchanged |
| Failure mid-write to temp | Use a test writer/channel that errors after partial bytes | Primary copy still has old version |
| Out of disk space | Use a test volume with limited quota or space | Primary copy is not truncated; error is reported |
| Flush or close failure | Use a test stream that throws IOException | Incomplete temp file is not published |
| Force failure | Simulate sync failure or test error-handling branch | Required durability level is not confirmed |
| Verification failure | Alter checksum or corrupt temp file header | Temp file is rejected; primary copy remains intact |
| Atomic move unsupported | Use an unsupported provider/volume | Application keeps old version and reports error per policy |
| Target already exists | Test atomic move replacement on each supported provider | Replacement or failure behavior is clearly confirmed |
| Process stop before commit | Kill process after force but before move | Old primary copy remains valid; staging is identified |
| Process stop after commit | Kill right after move | Restart identifies the committed generation accurately |
| Concurrent writers | Have two processes update the same record | No lost updates; generation/lock is checked |
| Concurrent reader | Read while writer prepares and commits | Reader receives a valid version per protocol |
| Backup and restore | Restore old version into a test directory | Backup is readable and checksum matches |

Do not simulate power loss by shutting down the application normally. Use a test process and a controllable environment for abrupt termination; do not test device failures on real data.

## 16. Design checklist before updating a record

- Determine whether the old version must remain intact until the new version is valid.
- Explicitly check whether the API being used has `TRUNCATE_EXISTING` or truncates contents by default.
- Write new data to a separate temporary file, preferably in the same directory as the target.
- Use a unique staging name and appropriate access permissions.
- Write all bytes, flush/close at the right layer, and call `force(true)` if durability requires it.
- Verify version, length, checksum, and invariants before publishing.
- Test `ATOMIC_MOVE` on the exact provider, especially when the target already exists.
- If the required atomic semantics are not supported, keep the old version and use a pre-designed strategy.
- Coordinate multiple writers using locks or generation checks.
- Specify how to handle leftover staging files, unknown errors, and backups.
- Only return success after the commit step completes and state is confirmed.

## 17. Principles to uphold in source code

- Treat `TRUNCATE_EXISTING` as an operation that destroys old contents, not a harmless file-opening detail.
- Pass file open options explicitly; do not rely on defaults when old data must be preserved.
- Do not write directly onto the sole copy of critical data.
- Do not assume `flush()`, `close()`, or `force()` can recover truncated contents.
- Separate the new data preparation phase from the publication phase.
- Use a temporary file on the same filesystem, verify before moving, and handle staging cleanup failures.
- Understand the limits of `ATOMIC_MOVE`, especially when the target already exists and on remote filesystems.
- Do not fall back to non-atomic copy/overwrite if doing so violates the requirement to preserve the old version.
- Use generations, checksums, and commit metadata to recover from ambiguous states.
- Coordinate readers/writers and control lost updates.
- Maintain independent backups with verification and restore drills.
- Test failure windows, not just the happy path.

The greatest risk of direct writes is that the old version is erased before the new version is ready. A safe replacement design preserves old data throughout the preparation phase, verifies new data before publishing, and provides a way to determine state after a failure. This is the foundation for avoiding turning a routine I/O error into unrecoverable data loss.
