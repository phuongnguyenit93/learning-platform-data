# Guarantee Boundaries of the Application, Operating System, and Storage Device

When a Java application writes data to a file, a successful write call is not enough to conclude the data is safe against every failure. Data may still sit in a Java buffer, the operating system's page cache, or a device's volatile cache. A file rename can prevent readers from seeing half-written content, yet that operation itself may not survive a sudden power outage.

To design reliable file persistence, you must clearly define what each layer is responsible for, which operation provides which guarantee, and which limits remain outside the application's control. This lesson focuses on four layers: the application, the JVM and Java libraries, the operating system and filesystem, and the storage device. These concepts form the foundation for choosing record formats, directory structures, atomic writes, data syncing, inter-process locking, integrity checks, and crash recovery.

## 1. Distinguishing Types of Guarantees

The word "saved" is often used loosely for very different states. When designing persistence, separate at least these five properties:

| Property | Question to Answer | Example |
|---|---|---|
| Visibility | Can another process read the new content? | After writing, the next read returns the new version. |
| Atomicity | Can a reader observe a half-written state? | Readers observe either the complete old version or the complete new version. |
| Durability | Does the data survive an abrupt process or machine stop? | Committed records remain intact after a reboot. |
| Integrity | Can missing or corrupted data be detected? | Record length and checksum match the content. |
| Recoverability | Can the application return to a valid state after failure? | Trailing truncated record is detected and recovery stops at the latest valid record. |

One operation may provide one property without providing the others. For instance, `Files.move` with `ATOMIC_MOVE` can replace a filename atomically on a filesystem that supports it. That does not automatically prove data has been flushed out of device caches. Similarly, `FileChannel.force(true)` requests syncing file content and metadata per the API contract, but it does not turn multiple files into one atomic transaction.

Therefore, requirements should be written as testable statements, such as:

- After `save` returns successfully, another process reads a complete version.
- If the process dies mid-write, the old version remains or the next startup detects the temporary file.
- If the machine loses power after the application confirms a transaction, committed data is preserved within what the deployment OS and hardware support.
- If a byte is altered unexpectedly, the application detects it before using the data.

## 2. Four Layers and Responsibility Boundaries

### 2.1. Application Layer

The application defines data semantics and the point at which a change is considered committed. The application must:

- Define record structure, format versions, write ordering, and validity rules.
- Choose transaction boundaries: a single record, a snapshot, or a group of related files.
- Never report success before completing the synchronization steps promised by the application's contract.
- Handle errors explicitly; never swallow `IOException` and continue treating data as saved.
- Coordinate concurrent writers with locks or a coordination protocol.
- Validate data on read and build recovery procedures when partial states are detected.
- Create and test backups according to the chosen retention policy.

The application cannot infer that data is on non-volatile media merely because a `write` call returned. Nor can it guarantee multi-file consistency if it updates files sequentially without a transaction protocol.

### 2.2. JVM and Java Libraries

The Java layer provides APIs to interact with paths, byte streams, buffers, and file channels:

- `Path` represents a path and supports joining and normalizing paths. It does not prove a file exists, is accessible, or resides on a local device.
- `Files` provides operations to create, read, write, move, delete, and query metadata.
- `BufferedOutputStream`, `BufferedWriter`, and similar buffers can hold data in process memory before passing it down to the OS. `flush()` is needed to push that layer's buffer down to the underlying stream; `flush()` still does not mean physical durability.
- `FileChannel.force(boolean)` requests the OS to sync file updates to the storage device per Java's contract. Passing `true` requests syncing file metadata as well; `false` requests syncing content only.
- `FileLock` provides file-region locks. Behavior and enforcement depend on the OS; designs should treat it as a cooperative mechanism that every writing process must obey.

Standard Java APIs aim to provide a uniform interface, yet they cannot make every filesystem, device, and platform offer the exact same guarantee level. An operation may be supported on one system and rejected or behave differently on another.

### 2.3. Operating System and Filesystem

The OS receives requests from processes, manages the page cache, write scheduling, metadata, and filesystem update ordering. A write call can return as soon as the new data is copied into kernel buffers. The kernel may write that data to the device later.

The filesystem also determines how renames, block allocation, directory updates, and post-crash metadata recovery work. Some filesystems journal metadata; some configurations journal data as well or use copy-on-write. These mechanisms protect filesystem structural consistency within their own scope, but do not automatically protect logical consistency of application-level formats.

Guarantees also depend on filesystem type, mount options, network protocols, drivers, OS version, and how the device reports write completion. Never extrapolate test results from a single workstation to every deployment environment.

### 2.4. Storage Device and Controller

SSDs, HDDs, RAID controllers, USB drives, virtualized volumes, and remote storage services may all have their own cache layers. Depending on protocol and configuration, a device may report completion before data reaches non-volatile media. Battery-backed caches or power-loss-protection circuits can improve safety; volatile write caches can weaken guarantees.

Even when a sync completes, devices can suffer firmware bugs, controller errors, bad blocks, cable failures, full volume corruption, or operator mistakes. A second copy on the same device does not protect against all of those failures. Independent backups and tested restore procedures remain necessary.

## 3. Where Does a Write Pass Through?

Consider a simple write path:

```mermaid
flowchart TD
    A[Application creates record] --> B[Java buffer]
    B --> C[System call / kernel]
    C --> D[Page cache and filesystem]
    D --> E[Driver and controller]
    E --> F[Device cache]
    F --> G[Storage medium]
```

These layers are not always separate steps in the exact same order across every platform. The diagram simply shows where data can travel and where it may remain buffered.

| Moment | What the Application Can Know | What Cannot Be Concluded Yet |
|---|---|---|
| Written to Java buffer | Bytes were copied into process memory. | Kernel or device has received the data. |
| Java buffer `flush()` | The Java wrapper's buffer pushed data down to the underlying stream. | Data is durable across power loss. |
| OS write call returns | Kernel accepted the reported number of written bytes. | Data has left page cache or device cache. |
| `FileChannel.force(true)` returns | Sync request for file content and metadata completed per platform contract. | Every hardware tier or storage service faithfully honored that request. |
| Directory metadata sync after rename | On supporting platforms, the directory rename entry was requested to persist durably. | All related files across multiple directories were transacted together. |

An application should name its own confirmation levels. For instance, `BUFFERED` means data was only written through standard APIs; `FILE_FORCED` means `force` was called; `PUBLISHED` means the new filename was exposed; `DURABLE_COMMIT` should be used only when the full required sync protocol has completed and the deployment environment meets stated assumptions.

## 4. Atomic Single-File Write Using a Temporary File

If an application overwrites an active file directly, a sudden crash can leave the file truncated or holding partial new content. The common pattern to avoid publishing incomplete records is:

1. Create a temporary file in the same directory as the target file.
2. Write all content to the temporary file.
3. Call `force(true)` on the temporary file's channel.
4. Move the temporary file to the target name using `ATOMIC_MOVE` if supported by the filesystem.
5. On platforms where rename durability is required, sync directory metadata using a platform-appropriate mechanism.
6. Confirm the transaction only at the guarantee level the completed steps actually achieved.

Java example:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

public final class AtomicFileWriter {
    private AtomicFileWriter() {}

    public static void replace(Path target, byte[] content) throws IOException {
        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path directory = absoluteTarget.getParent();
        if (directory == null) {
            throw new IOException("Target must have a parent directory");
        }

        Files.createDirectories(directory);
        Path temporary = Files.createTempFile(
                directory,
                "." + absoluteTarget.getFileName() + ".",
                ".tmp");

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

            try {
                Files.move(
                        temporary,
                        absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException unsupported) {
                throw new IOException(
                        "File system does not support atomic replacement", unsupported);
            }
            published = true;

            // Directory metadata durability is platform/provider-specific.
            // Apply the platform's directory-sync operation here when required.
        } finally {
            if (!published) {
                Files.deleteIfExists(temporary);
            }
        }
    }
}
```

This pattern has several limits that must be understood clearly:

- The temporary file is created in the same directory to avoid moving across two different filesystems. Cross-filesystem moves generally cannot be atomic renames.
- `ATOMIC_MOVE` may be unsupported. This example chooses to fail so the caller decides the fallback policy; do not silently switch to copy-and-move while still claiming atomicity.
- According to Java's specification, when `ATOMIC_MOVE` is used, other options may be ignored and behavior when the target exists depends on the provider. Test replacement behavior on the actual OS and filesystem. If atomic replacement cannot be proven, design a separate versioning or pointer protocol rather than relying on assumptions.
- `force(true)` applies to the temporary file. To protect the rename across power loss, some platforms require syncing the parent directory after the move. Standard Java provides no uniform cross-platform directory `fsync`; OS- or provider-specific code may be required. If that step is omitted, document the weaker guarantee.
- After a successful move but before directory metadata becomes durable, post-power-loss state can depend on the filesystem. You may observe the old name, the new name, or another platform-specific outcome.

Atomic single-file writes also do not create an atomic transaction across two or more files. If data and an index are updated separately, a crash between updates can leave them out of sync. In such cases, use a manifest published last, a write-ahead journal, or structures that allow rebuilding derived parts.

## 5. Choosing Record Formats and Directory Layouts

The storage format should help the application identify versions, detect incomplete data, and recover in a controlled manner.

### 5.1. Record Formats

For snapshot files, you can use JSON, CBOR, or a headered binary format. Whichever format is chosen, consider storing:

- Magic bytes to recognize the right file type.
- Schema version number to know how to decode.
- Snapshot ID or generation number.
- Payload length to detect truncated files.
- Checksum or hash to detect unexpected alterations.
- Creation timestamp and source metadata if required by business logic.

For append-only logs, each record should have explicit boundaries, such as `length | sequence | payload | checksum`. On read, the application validates length, sequence number, and checksum before accepting the record. If the trailing record is incomplete because the process died mid-append, the application can stop at the last valid record and trim the bad tail per defined policy.

Checksums like CRC32C work well to detect many accidental errors, but do not stop intentional tampering. To detect forgery, use a keyed MAC such as HMAC or digital signatures, with separate key management and a defined threat model. An unkeyed hash proves only that content matches the stored hash value, not who created it.

### 5.2. Snapshots and Journals

Snapshots hold current state and are typically replaced via the temporary-file workflow. Append-only logs store changes sequentially and fit when history or sequential recovery is needed.

| Storage Style | Advantages | Risks to Handle |
|---|---|---|
| Snapshot | Fast state load, easy atomic single-file replacement. | Rewrites large amounts of data; must protect temporary files and old versions. |
| Append-only log | Sequential writes, recoverable by replaying records. | Trailing record can be truncated; requires framing, checksums, and sync policy. |
| Snapshot + log | Faster recovery than long logs while preserving recent updates. | Must accurately track which logs belong to which snapshot and when to truncate logs. |

When writing logs, calling `force` after every record provides higher durability at the cost of higher latency and lower throughput. Multiple records can be grouped into a batch, provided the contract explicitly states the data-loss window if a crash happens. Never confirm individual transactions as durable while they sit only in an unsynced batch.

### 5.3. Directory Layout

A usable layout:

```text
data/
  current/
    snapshot-000042.dat
    manifest.json
  journal/
    segment-000043.log
    segment-000044.log
  tmp/
  backup/
    snapshot-000039.dat
```

Actual names and partitioning depend on application scale. Key principles:

- Use an explicitly configured root path; avoid implicit reliance on the process working directory.
- Create temporary files near the target file when atomic rename is needed.
- Keep filenames stable with sortable versioning or sequence rules.
- Never use user-supplied names directly as paths without validation. Normalize paths and explicitly define symlink handling, directory permissions, and path-traversal checks.
- Separate active data, journals, temporary files, and backups so cleanup jobs never delete live data by mistake.
- Do not delete a shared lock file while processes may still hold locks on it.

## 6. Inter-Process Locking and Multiple Writers

Atomic writes prevent readers from seeing certain partial-write states, yet do not resolve conflicts between two processes. If two processes both read version 10, each modifies it independently, and writes back, the later writer can overwrite the earlier writer's change.

Java can use `FileChannel.lock()` to coordinate via a lock file:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public static void updateUnderLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock ignored = channel.lock()) {
        // Read latest version, check preconditions, and write update.
    }
}
```

This snippet illustrates only holding a lock within a `try` scope. A real implementation must account for:

- File locks are usually cooperative (advisory). Every process with write access must follow the same protocol.
- `FileLock` locks a region of a file; it does not automatically turn a read-modify-write sequence into a transaction if another code path bypasses the lock.
- Two threads in the same JVM can hit `OverlappingFileLockException` when requesting overlapping lock regions instead of waiting for one another. An intra-process `ReentrantLock` may also be needed.
- Use a separate, stable lock path such as `store.lock`. If you lock the data file itself and replace it via rename, another process can open a new inode or file object while the old lock remains tied to the replaced file.
- Network filesystems can have distinct locking semantics and connection errors. Test on the exact deployment environment.
- If a process dies, the OS typically releases locks held by that process; the application still needs to check for partial data on restart.

Locking prevents concurrent updates under the protocol, while generation or sequence numbers detect updates based on stale versions. For systems with multiple hosts writing over a network, consider a coordination service or transactional store rather than assuming every filesystem provides reliable distributed locks.

## 7. Crash Recovery

Recovery must be part of the format and write protocol, not an improvised patch after an error occurs. At startup, an application can perform these steps:

1. Acquire an exclusive lock or ensure no other writer is active.
2. Read the manifest and determine the most recently published snapshot.
3. Verify magic bytes, version, length, and checksum of the snapshot.
4. Identify journal segments belonging to that snapshot using sequence or generation numbers.
5. Read records sequentially; apply only records with valid framing, checksum, and ordering.
6. If the tail is truncated, apply the defined policy: discard the incomplete tail, preserve the file for inspection, or move it to quarantine.
7. Write a recovered snapshot via the temporary-file workflow and publish the manifest once the snapshot is verified.
8. Clean up temporary files or old journal segments only after the new state is published and recoverable.

Design recovery steps to be safely re-runnable. If the application crashes during recovery, the next startup must not corrupt an existing good snapshot. Replayed operations should be idempotent or carry sequence numbers to avoid applying the same change twice.

Failure states to anticipate:

| Failure Point | Possible Remaining State | Handling Approach |
|---|---|---|
| Before creating temp file | Old target file intact. | Use old version. |
| While writing temp file | Missing or partial temp file; old target usually intact. | Inspect and clean up/quarantine temp file. |
| After `force` but before move | Temp file was requested to sync; target name still holds old version. | Verify temp file, then decide whether to complete or discard. |
| After move but before directory sync | Outcome after power loss depends on filesystem and platform. | Check manifest and checksum after startup. |
| While appending log | Trailing record may be incomplete. | Stop at the last valid record per framing. |
| Between updating two files | Two files may belong to different generations. | Use manifest/journal to determine the committed generation. |

Do not automatically delete every `.tmp` file on startup. First ensure no writer is active, then classify files by name, timestamp, generation, and content. A temporary file may hold data needed for investigation or be part of the recovery protocol.

## 8. Backups and Practical Restorability

Single-file durability and system-wide recoverability are two different goals. Syncing files does not protect against accidental deletion, logic bugs overwriting good data, malware, device failure, or regional outages.

A backup policy should define:

- **Scope:** snapshots, journals, manifests, configuration, and any keys needed to decrypt data.
- **Consistency:** backups must represent a valid generation. Pause writers briefly, hold a snapshot lock, use filesystem snapshots, or copy an immutable snapshot.
- **Independence:** keep at least one copy on a separate device or failure domain. If all copies reside on the same volume, a volume failure can lose everything.
- **Retention:** number of versions, retention window, pruning policy, and off-host storage requirements.
- **Security:** access permissions, encryption at rest, and encryption key management.
- **Restore:** documented restore steps, post-restore checksum verification, and measured restore time.

Copying a directory while a writer is active can produce an inconsistent backup: a snapshot from one point in time and a journal from another. Use a consistent-point protocol or back up from a frozen snapshot. A backup is useful only after restore has been regularly tested in a separate environment.

## 9. Testing at the Right Guarantee Boundaries

Unit tests for serialize/deserialize functions are necessary but insufficient to verify durability. Test across layers:

| Test Type | How to Perform | What to Verify |
|---|---|---|
| Format | Truncate bytes, flip checksum, change version, create oversized record. | Parser rejects or recovers accurately per contract. |
| I/O errors | Use a fake filesystem or wrapper to throw errors on write, force, move, and delete. | Application never reports success when protocol has not finished. |
| Process crash | Kill process mid-temp-write, mid-force, mid-move, and mid-manifest-update. | Next run finds a valid state. |
| Concurrency | Run multiple threads and multiple processes updating simultaneously. | No unpermitted lost updates; locks release after process death. |
| Platform | Run on real filesystem, OS, and volume type. | Atomic move, lock, and force behave as assumed. |
| Backup restore | Restore to a separate directory or host. | Data is readable, checksums pass, and application resumes operation. |

Killing a process is not equivalent to power loss. When a process is killed, the kernel and storage device keep running and may continue flushing dirty pages. Evaluating power-loss behavior requires a test environment capable of cutting power or simulating storage layers appropriately; simulation still does not replace verification from hardware vendors and deployment configuration.

Record assumptions in operational documentation: OS and version, filesystem, mount options, drive type, controller cache, volume type, network protocol, and Java version. When any of these factors changes, consider re-running the relevant tests.

## 10. Pre-Production Design Checklist

- [ ] Clearly defined when the application returns success and the corresponding guarantee level.
- [ ] Format includes version, framing, and ways to detect missing or corrupted data.
- [ ] Snapshots are written via temporary files on the same filesystem, with atomic move support verified.
- [ ] Explicit policy exists if `ATOMIC_MOVE` or sync operations are unsupported.
- [ ] Distinguished `flush`, OS write, `force`, and directory metadata sync.
- [ ] Writers share one locking protocol and version control.
- [ ] Startup routine safely detects and handles incomplete states.
- [ ] Backups are taken from consistent state, reside outside the primary failure domain, and have been test-restored.
- [ ] Tested I/O errors, process crashes, concurrent writes, and the target filesystem environment.
- [ ] Operational documentation states hardware, OS, and filesystem assumptions.

## Conclusion

The application controls data structure, update ordering, commit protocol, and recovery. Java provides APIs to write, lock, and request synchronization. The operating system and filesystem determine how those requests are executed and how metadata is persisted. The storage device governs the final leg of the data path, including caching and power-loss protection. No single layer guarantees the entire system on its own.

Reliable design starts with a concrete contract: what data is considered committed, what failures must be tolerated, what states are recoverable, and which environment has been verified. When that contract is reflected in record formats, atomic write protocols, locking, integrity checks, backups, and tests, the application can make clear, evidence-backed storage commitments.
