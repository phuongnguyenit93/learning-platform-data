# Atomicity, Consistency, Isolation, and Durability Requirements

## Why Does File Persistence Need These Guarantees?

A Java program can use `Path` and `Files` to save configuration, task state, user data, or an application snapshot. These APIs make filesystem operations convenient, but calling `Files.write(...)` by itself does not create a safe transaction. If the process stops mid-write, the machine loses power, two processes update the same file concurrently, or the disk reports an error, data can be truncated, overwritten by competing writers, or rendered unreadable.

To design durable storage, clarify four requirements commonly framed after the ACID model:

| Requirement | Meaning in File Persistence | Question to Answer |
| --- | --- | --- |
| **Atomicity** | An update is published as a whole; readers never see a partially written state. | After a failure, do readers see the old version or the new version? |
| **Consistency** | Every accepted state satisfies data rules and invariants. | Does the file have valid structure, version, and data relationships? |
| **Isolation** | Concurrent updates do not lose or interleave each other's changes. | Can two processes editing data concurrently overwrite one another? |
| **Durability** | After the system acknowledges a successful update, data can survive crashes within OS and device guarantees. | Has the data been flushed down to the storage device? |

These are design goals. The filesystem does not automatically provide full database-style ACID transactions. The application must coordinate file writes, renames, locking, integrity checks, data syncing, and recovery to achieve the appropriate guarantee level.

## 1. Atomicity: Publishing a Complete Version

### The Problem with Direct Writes

Suppose `settings.json` currently holds valid configuration. The application opens the file in overwrite mode and writes new content. If the process is killed halfway through, the old file has already been truncated and the new file is incomplete. On next startup, the application can neither parse the JSON nor fall back to the old version.

```java
// Risky approach: target file is mutated directly while writing.
Files.writeString(settingsPath, json, StandardCharsets.UTF_8);
```

The problem is not the `Files.writeString` syntax; the problem is that readers can encounter incomplete content if the update fails. Direct writes are suitable only when data is regenerable, noncritical, or when the application explicitly accepts that risk.

### Writing a Temporary File and Replacing

For a snapshot stored in a single file, the common pattern is:

1. Create a temporary file in the same directory as the target file.
2. Write the entire new content to the temporary file.
3. Call `FileChannel.force(true)` to ask the OS to push file content and metadata down to the storage device.
4. Rename the temporary file to the target file using `Files.move(..., ATOMIC_MOVE, ...)`.
5. Clean up the temporary file if publication fails.

The example below demonstrates writing a serialized byte array. The temporary file is created directly in the target directory so the rename does not cross onto a different filesystem.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceSnapshot(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path directory = absoluteTarget.getParent();
    if (directory == null) {
        throw new IOException("Target path has no parent directory");
    }

    Files.createDirectories(directory);
    Path temporary = Files.createTempFile(
            directory, "." + absoluteTarget.getFileName() + ".", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Filesystem does not support atomic rename", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

`FileChannel.write` may write only part of a `ByteBuffer`, so the `while (buffer.hasRemaining())` loop is necessary. `ATOMIC_MOVE` requires the move to be executed atomically according to the filesystem provider's capabilities. If the provider does not support it, Java throws `AtomicMoveNotSupportedException`; when atomicity is a strict requirement, the application should fail explicitly instead of silently falling back to a non-atomic rename.

One detail must be verified in the deployment environment: Java specifies that when `ATOMIC_MOVE` is used, other move options may be ignored and behavior when the target file already exists is provider-dependent. Therefore, atomically replacing an existing file must be tested on the actual OS, filesystem, and `FileSystem` provider. Never assume every combination of `ATOMIC_MOVE` and `REPLACE_EXISTING` behaves identically across all platforms.

If the temporary file and target file reside on different filesystems, the operation may be non-atomic or unsupported. Creating the temporary file inside the target directory avoids this case.

### What Do Readers Observe?

When replacement is genuinely atomic, a fresh open of the target path observes either the old version or the new version, never half the content. A thread that already opened the old file before replacement may continue reading the old file's content depending on the OS; that does not mean the update was partially written.

The atomicity of a rename applies only to a single directory entry. It does not automatically turn a group of files into a transaction. If an update must change `users.json`, `index.json`, and `metadata.json` together, the process can stop after replacing only the first file. For multi-file data, consider consolidating state into a single snapshot, using a transaction journal, or writing a new data generation and publishing a manifest/version pointer last.

## 2. Consistency: Accepting Only Valid State

Atomicity prevents publishing partial content, yet a completely written file can still hold invalid data. For instance, JSON can be syntactically valid while `balance` is negative against business rules; a record can reference a nonexistent user ID; or a newer application might misinterpret an older version's format.

The application must define the invariants that every valid state obeys. A safe update workflow typically includes:

- Read and parse the current version; reject unreadable data or wrong versions.
- Apply changes in memory without mutating the currently published file.
- Validate data types, required fields, value bounds, unique keys, and referential integrity.
- Serialize the new state in a versioned format.
- Compute a checksum over the protected content, then write and publish the new snapshot.

For example, a snapshot file might have the following logical structure:

```json
{
  "formatVersion": 2,
  "generation": 42,
  "payload": {
    "nextId": 108,
    "records": []
  },
  "checksum": "<checksum-of-defined-content>"
}
```

`formatVersion` specifies decoding rules; `generation` orders snapshots; `payload` contains the data; `checksum` detects unintended modifications or corruption. Checksum computation rules must be stably defined, specifying exact bytes included in the calculation and string encoding. Do not compute a checksum over a JSON serialization whose field ordering or whitespace can vary without canonicalization rules.

Checksums such as CRC32C or SHA-256 can detect accidental errors with different characteristics. A checksum does not prove data came from a trusted source and does not stop someone from intentionally modifying both data and checksum. If tamper authentication is required, use a keyed mechanism such as HMAC or a digital signature with proper key management.

### Recovering When Corruption Is Detected

At startup, validate structure, version, and checksum before using a snapshot. If the current snapshot is invalid, recovery can fall back to the latest verified backup or rebuild state by replaying a valid journal.

For append-only logs, each record should have identifiable boundaries, such as length, sequence number, and checksum. When reading back, the application can stop at a trailing truncated or bad-checksum record, keep the valid prefix, and handle the corrupted tail per defined policy. Never assume a single `write` or append always writes a complete record when the process or machine can crash midway.

Consistency also involves format upgrades. When changing schemas, maintain format versions, migration rules, and handling for unsupported versions. Never silently read an unrecognized version and rewrite it with defaults, as that can discard fields stored by another program version.

## 3. Isolation: Coordinating Concurrent Writers

### Lost Update Bugs

Suppose two processes both read a balance of `100`. Process A adds `10` and writes `110`; nearly simultaneously, process B subtracts `5` and writes `95`. The final result can be `110` or `95`, whereas the correct result must be `105`. Each individual write might be atomic, yet the entire read-modify-write cycle was not isolated.

For read-modify-write updates, locking must cover the whole cycle:

1. Acquire an exclusive lock.
2. Read the latest version and validate integrity.
3. Compute the new state and verify invariants.
4. Write the temporary snapshot, sync, and publish.
5. Release the lock.

Java provides file locks via `FileChannel.lock()`:

```java
Path lockPath = dataDirectory.resolve("records.lock");

try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     var fileLock = lockChannel.lock()) {

    // Read latest version, validate, update, and publish snapshot.
    // Lock is held throughout the entire read-modify-write cycle.
}
```

Use a stable lock file separate from the data file being replaced. If you lock the data file itself and replace it via atomic rename, another process can open the new directory entry while the first process still holds a lock attached to the old unlinked file. A separate lock file avoids changing the identity of the locked object across snapshot replacements.

Do not delete and recreate the lock file after every transaction. If one process still holds a lock on the old file object, another process can create a new file with the same name and lock a different object; both processes then believe they hold an exclusive lock without coordinating at all.

### Scope and Limits of File Locks

File locks coordinate only processes that follow the locking protocol. Enforcement and behavior also depend on the operating system, filesystem, and network sharing environment. Every component permitted to write data must share one locking convention; you cannot rely on advisory locks to block another program that intentionally writes directly.

`FileChannel` locks are managed at the JVM level and do not replace intra-process thread locks. For multiple threads within one JVM, add in-memory synchronization such as `ReentrantLock` or a transaction coordinator. Overlapping lock requests within the same JVM can trigger `OverlappingFileLockException`; `tryLock()` can also return `null` when the lock cannot be acquired.

If multiple hosts access a shared network directory, carefully verify locking and rename semantics on that network filesystem. When concurrency is high, multiple nodes participate, or transactions span multiple records, a database is usually preferable to building a custom file-locking protocol.

## 4. Durability: Ensuring Data Survives Acknowledgment

Durability answers whether data survives abnormal process termination, OS reboots, or power loss. Closing an `OutputStream`, closing a `FileChannel`, or returning from `Files.write(...)` does not necessarily mean every byte has been written durably to the device. Data may still sit in OS or device caches.

With `FileChannel`, `force(true)` requests syncing both file content and metadata down to the storage device. `force(false)` focuses on content without requiring all metadata to sync. Final guarantees still depend on the OS, filesystem, device, and storage controller; in particular, remote storage or network filesystems can provide very different guarantees from local disks.

A durability-oriented snapshot replacement workflow typically requires two kinds of syncing:

- **Syncing the temporary file:** call `force(true)` after writing all content and before renaming so the new snapshot content is pushed to the device as guaranteed by the platform.
- **Syncing the parent directory:** after renaming, sync directory metadata to increase the chance the new filename entry survives a power failure.

Java SE does not provide a portable, uniform way to open and `fsync` a directory across all operating systems. Directory syncing may require platform-specific APIs or native libraries. If the application cannot perform this step, operational documentation must clearly state the actual guarantee level and test on the target system. Do not claim that `force(true)` on the temporary file alone guarantees the new filename survives every type of power loss.

### Distinguishing Atomicity and Durability

These two concepts are often confused:

- **Atomicity** concerns what other processes observe during an update: either the old version or the new version, never half-written content.
- **Durability** concerns what remains after a failure: whether an acknowledged update actually persists after a restart.

A rename can be atomic to running processes while directory metadata has not yet been synced to the device. Conversely, data may already be flushed to the device while the application publishes it in multiple steps that expose an intermediate state to readers. To obtain both guarantees, design both the write/publication ordering and the synchronization points.

### Operation Order and State After Failure

With a single-file snapshot protocol, failure points look like this:

| Failure Timing | Observable / Recoverable State |
| --- | --- |
| Before temporary file write completes | Old target file is preserved; an incomplete temporary file may remain. |
| After `force(true)`, before rename | Old target file remains published; the new temporary file can be inspected or cleaned up after verification. |
| After rename, before directory sync | Running processes may see the new version; power-loss outcome depends on the filesystem and platform. |
| After syncing both data and directory metadata per platform support | New version has stronger durability guarantees, within device and storage subsystem limits. |

The exact sequence must align with the recovery protocol. At startup, do not pick a temporary file merely because it has the newest modification timestamp; verify format, checksum, generation, and commit rules. Leftover temporary files may hold data that was never published.

## 5. Backup and Restore as Part of the Design

Atomic snapshots and checksums do not replace backups. They help detect or avoid certain partial writes and corruptions, but do not protect against accidental deletion, business-logic bugs, ransomware, device failure, or structurally valid but logically wrong writes.

A useful backup policy must specify:

- Backup frequency and how many generations are retained.
- How consistent backups are created, such as holding the lock while copying or copying an already-published immutable snapshot.
- How each backup's checksum and readability are verified.
- Selection order for recovery and how to avoid overwriting a good state with a corrupted backup.
- Retention period, storage location, and access-permission protections.
- Periodic restore-drill procedures.

For multi-file data, you can write a complete new generation directory, verify all files, and then update a manifest pointing to that generation. The manifest itself must be published atomically and durably following the same principles. Old generations should be pruned only after the new generation is verified and backup policy permits.

## 6. Testing Guarantees with Failure Scenarios

A test that merely calls write and then read back is rarely sufficient. You must test the points where the system can fail:

| Scenario | What to Verify |
| --- | --- |
| Process killed while writing temp file | Old target file remains readable; partial temp file is not mistaken for committed state. |
| `ATOMIC_MOVE` unsupported | Application fails appropriately if atomicity is mandatory. |
| Two processes update concurrently | No lost updates; locking protocol covers the entire read-modify-write cycle. |
| Truncated file or checksum mismatch | Application detects corruption and follows the recovery policy. |
| Disk full or missing write permissions | Clear error reported; current version is not replaced with incomplete content. |
| Restart across commit points | Application selects the right committed snapshot per generation and checksum rules. |
| Restoring from backup | Restored copy is readable, satisfies invariants, and loses no unexpected data. |

Test on the real operating system and filesystem type, including network directories if applicable. Simulating exceptions in unit tests helps exercise control flow, but does not fully replicate device caches, power loss, or each filesystem's rename semantics. Recovery tests should document preconditions, injection points, and expected outcomes.

## 7. Recommended Snapshot Update Workflow

For a small application storing state in a single file, an update transaction can be structured in this order:

1. Acquire the JVM lock and stable file lock.
2. Read the current snapshot; verify version, checksum, and invariants.
3. Apply changes in memory; re-verify business invariants.
4. Serialize the new snapshot, increment `generation`, and compute checksum.
5. Write all bytes to a temporary file in the same directory; call `force(true)`.
6. Replace the target file with an atomic rename verified on the deployment platform.
7. Sync the parent directory using a platform-appropriate mechanism if power-loss durability is required.
8. Return success only after completing every step promised by the storage contract.
9. Release locks; clean up orphaned temporary files and manage backups in a separate workflow.

If the application returns an error after publication already happened but before the caller receives the response, the caller may retry the same operation. For non-idempotent operations such as "add 10," a retry could apply the change twice. Store a transaction ID / idempotency key with the snapshot or journal to recognize already-processed requests.

## When Should You Move to a Database?

File persistence works well for configuration, snapshots, regenerable caches, simple logs, or small datasets with straightforward update rules. When you need multi-record or multi-file transactions, complex queries, many concurrent writers, point-in-time recovery, or strong ACID guarantees across hosts, building custom file protocols drastically increases complexity and risk. In those cases, consider a database that already provides transactions, locking, write-ahead logging, and recovery.

The core takeaway is to document the storage contract explicitly: which updates count as committed, what states readers can observe, how data is verified, how processes coordinate locks, and how the system recovers from each failure mode. Only when those answers are implemented and tested does using `Path` and `Files` become a trustworthy persistence mechanism.
