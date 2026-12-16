# Defining Transaction Scope and Partial Success Handling

A persistence operation is often described in a short phrase such as "update user profile." Yet to complete that operation, the application may need to write the profile file, update an index, increment a version number, append to a log, and create a marker for future recovery. If the application stops after writing only some of those components, data can end up in a state where every individual file is readable, yet the system as a whole is inconsistent.

Therefore, when designing file-based storage, you must define the **transaction scope**: the set of changes that must be treated as a single logical unit. You need to know which states are allowed after success, after ordinary failures, and after sudden process or machine termination. This is the foundation for choosing write strategies, locking, logging, recovery, and testing.

## 1. A Transaction Is a Logical Unit of Change

A transaction is a unit of work with clear start and end boundaries. From the application's perspective, a transaction usually protects one or more data invariants.

For example, an inventory application has two files:

```text
data/
  products/
    product-42.json
  indexes/
    products.idx
```

When changing the category code of product `42`, the application may need to update both the profile content and the search index. The invariant is that the index must reflect the exact same profile version. If the profile changed while the index still holds old data, the operation succeeded only partially.

Transaction scope must include every change required to preserve that invariant. If a business operation modifies three files and all three must take effect together, treating each file write as an independent transaction leaves gaps between writes. Conversely, do not bundle unrelated changes into an unnecessarily broad transaction, because larger scopes make locking, recovery, and testing much more complex.

### Properties to Consider

When saying an operation "succeeded," clarify at what level it succeeded:

- **Atomicity:** readers observe all changes of the transaction or none of them. Intermediate states such as a new profile paired with an old index are never exposed.
- **Consistency:** after the transaction completes, data invariants still hold. For example, every entry in the index points to an existing profile.
- **Isolation:** concurrent operations do not observe or overwrite intermediate states in ways that corrupt results. Isolation level depends on the locking protocol and read strategy.
- **Durability:** once the application confirms commit, data survives the failure classes defined within the target protection scope.

These properties are commonly discussed alongside database transactions. When persisting with files, the application must construct much of that protocol itself; a single `Files.write` call does not automatically provide these properties.

## 2. How Does Partial Success Occur?

An operation can fail after already producing side effects. For example, `Files.write` may open a file, truncate old content, and write part of the new data before hitting an error. If a program writes the profile first and the index second, a failure on the second write leaves the two files on different versions.

Common scenarios:

| Failure Point | Possible Remaining State | Risk |
|---|---|---|
| During a direct in-place file write | Target file is truncated or holds only part of new content | No valid old copy left to read |
| After writing profile, before writing index | New profile, old index | Queries return wrong results or fail to find the record |
| After writing a few files in a group | Some files new, some files old | Mixed state violating invariants |
| After writing data, before writing commit marker | Unconfirmed new data | Next startup does not know whether to keep or discard data |
| After confirming success, before data is durable | Application reported success, but data may be lost on power loss | Loss of acknowledged updates |
| When two processes update concurrently | Updates overwrite each other or mix data from two versions | Lost updates and corrupted indexes |

The crucial point is that **an exception does not mean no changes occurred**. After an I/O error, the application must determine what was written, what is missing, and how to recover safely. Do not simply catch `IOException`, log it, and proceed as if data remained untouched.

### Ordinary Errors vs. Sudden Crashes

Ordinary errors are situations where the process continues running and receives an error result, such as disk full or insufficient permissions. The application can perform cleanup or compensation if it knows how far state changed.

Sudden crashes include process kill, JVM crash, OS reboot, power loss, or storage device failure. In these cases, `finally` blocks may not run, buffers may not have flushed to the device, and some metadata operations may not be durable. Recovery must rely on state left on disk, not on in-memory variables from the old process.

## 3. Choosing the Right Transaction Scope

Before choosing APIs, identify the data units and business invariants:

| Scope | Example | Design Question |
|---|---|---|
| Single file | Rewriting a configuration file | Can readers see a partially written file? |
| Multiple files for one logical record | Profile and its index | How are both published as one consistent version? |
| Multiple records | Transferring inventory between two warehouses | How do you avoid deducting source stock without crediting destination? |
| Multiple processes | Two workers updating the same data | Who has the right to commit and how are conflicts detected? |
| Multiple volumes or backends | Writing primary data and replica to another drive | How do you handle one succeeding while the other fails? |
| Primary data and backup | Creating a snapshot for recovery | Does the snapshot represent a consistent point in time? |

A transaction does not necessarily have to encompass every backup copy. Writing primary data can be treated as the transaction, while backups run as an asynchronous process with lag and separate status tracking. What matters is defining when a record is considered committed, how much backup lag is acceptable, and how incomplete copies are detected.

If business logic requires updating many records simultaneously, consider a database. General-purpose filesystems do not provide a portable Java API to atomically commit a multi-file set across directories or volumes.

## 4. Single-File Transactions: Write Temp Then Replace

For an independent file, the common pattern is:

1. Serialize new data to memory or an output stream.
2. Create a temporary file in the same directory as the target file.
3. Write all data to the temporary file.
4. Call `FileChannel.force(true)` if durability requires syncing file content and metadata.
5. Move the temporary file to the target file using `ATOMIC_MOVE` if supported by the provider.
6. Handle leftover temporary files when the transaction did not complete.

```mermaid
flowchart TD
    A[Start update] --> B[Serialize new data]
    B --> C[Create temp file next to target]
    C --> D[Write all bytes to temp file]
    D --> E[force file content and metadata]
    E --> F{Atomic move supported?}
    F -- Yes --> G[Move temp file to target file]
    G --> H[Commit at file-replacement level]
    F -- No --> I[Apply defined error or fallback policy]
    D --> J{Error occurred?}
    E --> J
    J -- Yes --> K[Keep old target file, clean up temp if possible]
```

Java example:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceOneFile(Path target, byte[] bytes) throws IOException {
    Path destination = target.toAbsolutePath();
    Path parent = destination.getParent();
    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(parent, ".write-", ".tmp");
    boolean committed = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temporary,
            destination,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        committed = true;
    } finally {
        if (!committed) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

This is an example for a single independent file. `ATOMIC_MOVE` may not be supported; Java may throw `AtomicMoveNotSupportedException`. When atomicity is mandatory, the application should fail and preserve the old file instead of falling back to copy-then-delete while claiming success. When the destination exists, replacement behavior with `ATOMIC_MOVE` can depend on the provider; test on the actual filesystem.

`force(true)` asks the OS to sync file content and metadata through the channel. It does not automatically ensure the parent directory's metadata is durable across all platforms. Java provides no single portable way to sync directories across all OSes and providers. Therefore, post-power-loss guarantees must be determined per deployment platform, not inferred merely from calling `force(true)`.

This pattern also requires locking if multiple writers exist. If two processes both create temporary files and sequentially replace the target, both moves can succeed while the later update overwrites the earlier result. Atomic replacement solves publishing one complete file; it does not automatically resolve business conflicts.

## 5. Multi-File Transactions: Why Are They Harder?

Suppose a transaction must update `account-A.json` and `account-B.json` to transfer a balance. Writing file A first and file B second creates a window where the balance has been deducted from A but not yet credited to B. If the application stops during that window, remaining data violates the total-balance invariant.

Replacing each file with `ATOMIC_MOVE` makes only each individual replacement atomic. Two replacements do not automatically become a joint atomic transaction. A reader can observe the state after the first move and before the second move.

Common strategies for handling multi-file transactions:

### One File Containing the Whole Transaction Unit

If data is small enough and access patterns suit it, related records can live in the same snapshot or container file. Then one file replacement publishes the entire group as one version. This simplifies committing, though it can increase write, read, and contention costs as data grows.

### Generation Directories and Version-Publishing Manifest

Another approach is writing all new data into a dedicated generation directory, such as `generation-00042/`. Once every file in the new generation is written and verified, the application updates a small manifest file pointing to the new generation. Readers read the manifest once and then read only files within the indicated generation.

```text
store/
  CURRENT                  # contains generation-00041
  generation-00041/
    account-A.json
    account-B.json
    index.json
  generation-00042/
    account-A.json
    account-B.json
    index.json
```

Commit sequence:

1. Create a new generation directory with a unique name.
2. Write all data and index files into that directory.
3. Sync files per durability requirements; verify checksums, counts, and invariants.
4. Write a temporary manifest pointing to the new generation.
5. Sync the temporary manifest and replace `CURRENT` atomically if supported.
6. Only after `CURRENT` is published is the new generation considered active.

If the process stops before step 5, `CURRENT` still points to the old generation; the new generation is merely unpublished data and can be cleaned up after inspection. If it stops after step 5, new readers pick the new generation. Old generations must be retained long enough for readers still using the old manifest to finish; do not delete immediately upon swapping `CURRENT` if readers may still hold open files in the old generation.

This pattern publishes a group of files through one small switch point. It still requires writer locks, old-generation cleanup rules, data validation, and a recovery strategy. Durability of swapping `CURRENT` across power loss still depends on atomic move, directory metadata sync, and the specific filesystem.

### Write-Ahead Log (WAL)

A system can write a transaction description to a log before applying data changes. Log records typically contain a transaction ID, operation type, target changes, length, and checksum. Once the record is fully written and synced per policy, the application applies changes to data files and writes a commit marker.

On restart, the program reads the log to determine which transactions committed, which are incomplete, and whether to redo or undo. The log format must be able to detect a truncated trailing record. One approach uses record length, sequence number, and checksum; an incomplete tail can be ignored or truncated per defined rules.

A write-ahead log can support multi-file recovery, but the protocol must specify the exact ordering of log write, sync, applying changes, and writing commit. If that order is wrong, the log might claim a transaction committed while required data is not yet durable. This is a complex mechanism requiring crash testing at every boundary.

### Compensation Transactions

In some domains, multiple systems cannot commit atomically together. In those cases, an application can use compensating steps: if a later step fails, run another operation to return the business state to an acceptable condition. For example, if inventory was reserved but payment failed, the system issues a reservation release command.

Compensation is not the same as atomic rollback. In the window between the initial action and the compensating action, intermediate state may be observable. Compensating operations themselves can fail, requiring progress state logging, controlled retries, and ensuring every step can execute safely if repeated.

## 6. Commit and Recovery Protocols Must Be Explicitly Specified

A multi-file storage protocol should define observable states. Example:

| State | Meaning | Action on Restart |
|---|---|---|
| `PREPARING` | Creating new data, not yet published | Inspect and clean up temporary data or incomplete generations |
| `PREPARED` | New data written and verified, not yet committed | Proceed to commit or abort per policy |
| `COMMITTED` | Commit point recorded | Select new version as active |
| `ABORTED` | Transaction canceled | Preserve previous version, clean up unneeded data |

State names may vary, but meanings must be consistent between write code and recovery code. Avoid inferring commit solely from the existence of a data file; a file can be created before the transaction completes.

### A Startup Recovery Workflow

1. Acquire an exclusive recovery lock or ensure no writers run concurrently.
2. Read the manifest or log using a parser that checks version, length, and checksums.
3. Identify the last committed transaction per protocol.
4. Verify all files referenced by the committed version.
5. If incomplete transactions are found, redo, undo, finish committing, or abort per the designed policy.
6. Record recovery status and release the lock.

Never automatically pick the file with the newest modification timestamp as the valid copy. Timestamps can be altered, system clocks can skew, and a newer file might belong to an uncommitted transaction. Use application-managed sequence numbers, generation IDs, or commit states.

## 7. Locking and Concurrent Updates

Transaction scope also defines locking scope. If a transaction updates a profile and an index, locks must protect both changes or another mechanism must ensure readers never observe a mixed state.

Java provides `FileLock` via `FileChannel` to request file-region locks. Example:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runAsSingleWriter(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        // Perform storage transaction inside the protected region.
        // Other writers must obey the same locking protocol.
    }
}
```

Limitations to keep in mind:

- File lock semantics depend on OS and provider. On some platforms, locks are advisory: other processes can still write if they ignore the protocol.
- Locking can behave differently on NFS, SMB, or distributed filesystems. Do not infer inter-process guarantees solely from code running successfully on a dev machine.
- Within the same JVM, overlapping lock requests can throw `OverlappingFileLockException`; file locks do not completely replace synchronization across Java threads.
- Locks do not provide rollback and do not make data durable by themselves. They are only one piece of a coordination protocol.
- Define acquisition order for multiple locks to prevent deadlocks, and rules for handling processes that die while holding a lock.

If multiple processes can write the same data, test with multiple independent JVMs on the actual deployment file store type. Multi-threaded testing in one JVM is insufficient to prove inter-process locks work properly.

## 8. Retries, Idempotency, and Uncertain Outcomes

A difficult scenario occurs when an application issues a write, waits for a response, and crashes before knowing whether the operation committed. On restart, the application does not know whether to retry or skip. Retrying an unsafe operation can apply the change twice.

**Idempotency** is the property where executing the same request multiple times produces the same logical outcome as executing it once. You can support idempotency using:

- A unique transaction ID (`transactionId`) recorded in the journal or manifest.
- Monotonically increasing sequence numbers to detect stale or duplicate requests.
- Persisting committed results keyed by request ID so retries return the prior result.
- Designing operations to set target values rather than repeatedly adding/subtracting when appropriate.
- Recording progress per workflow step so restarts can resume or compensate safely.

Do not promise "exactly once" merely because you used a file lock or wrote a `done` flag. The application must define its commit point and how to handle responses lost after commit. In practice, controlled retries combined with idempotency achieve effectively-once semantics within the business scope.

## 9. Backups and Snapshots Must Be Transaction-Consistent

Copying multiple files one by one while a writer keeps updating can produce a backup containing some files from an old version and some from a new version. Every individual file may be valid, yet the backup set does not represent a consistent state.

Ways to reduce risk:

- Pause writers or acquire appropriate locks while capturing a snapshot.
- Use immutable generation directories: once published, files inside are never modified; back up a complete generation.
- Use volume or storage-system snapshots if the platform supports them and consistency semantics are verified.
- Write a backup manifest containing generation ID, file list, sizes, and checksums to verify after copying.
- Test restoring into an independent directory or environment, rather than merely checking that backup files exist.

Backups are part of a recovery plan, not a substitute for commits. A consistent backup that is too old can still lose recent transactions; define appropriate Recovery Point Objectives (RPO) and Recovery Time Objectives (RTO).

## 10. When Should You Use a Database?

Building custom file transactions fits configuration, snapshots, small local data, or a single writer with a simple protocol. When requirements involve multiple records, concurrent writers, complex queries, constraints, and concurrent transactions, the cost of building custom journals, recovery, locking, indexing, and backups can outweigh the benefits.

| Requirement | Self-Managed File Storage | Transactional Database |
|---|---|---|
| Replace one config file | Usually fits temp + atomic move | Often overkill |
| Publish an immutable snapshot | Fits generation + manifest | Can store snapshot as record or blob |
| Update multiple records together | Requires custom journal or commit protocol | Built-in transactions and recovery |
| Multiple concurrent writers | Requires complex locking and conflict handling | Built-in locking, MVCC, or coordination |
| Diverse queries and indexes | Must build, sync, and verify manually | Built-in indexes and query language |
| Crash recovery | Must design journal and test manually | Usually has pre-built logs and recovery workflows |

Base the choice on actual requirements and operational cost. A database still needs backups, monitoring, and restore drills; the advantage is that core transactional and query mechanisms are already provided by the engine.

## 11. Testing Partial Success

A test that merely writes and reads back successfully is insufficient to prove a transaction is recoverable. Test at every point where the process can stop:

1. After creating the temporary file, before writing bytes.
2. After writing partial data.
3. After writing all bytes, before `force`.
4. After `force`, before publishing or renaming.
5. After replacing one file, before updating a related file.
6. After writing the commit marker, before returning to the caller.
7. While two writers update concurrently and while readers read a snapshot.
8. During disk full, permission loss, read-only volume, or network file store disconnect.

For each stopping point, specify the expected post-restart state:

| Scenario | Expected Recovery Outcome |
|---|---|
| Incomplete temporary file | Old target file remains valid; temp file is detected and cleaned per policy |
| New data complete but unpublished | Readers still use the previously committed version |
| New generation published | Readers use the complete new generation |
| Log has truncated final record | Parser detects incomplete record and handles per rule |
| Writer dies while holding lock | Another writer can proceed after OS releases lock; recovery verifies state before writing |
| Caller lost response after commit | Retry with same transaction ID does not re-apply the business operation |

Faults can be injected by spawning a child process and killing it at test hooks placed between steps. For power-loss or hardware-durability testing, process kills only partially simulate failures; use appropriate test environments to evaluate OS and device layers.

## 12. Transaction Design Checklist

Before implementing, document answers to these questions:

- Which business invariant does the transaction protect?
- Which set of files or records belongs to the same transaction?
- Which exact operation is the commit point, and when is the caller notified of success?
- After each possible failure point, what state remains on disk?
- How long is old data retained, and who is allowed to clean it up?
- Are there multiple readers or writers? What are the lock scope and protocol?
- How is a committed transaction identified if the response is lost?
- Does recovery use manifests, journals, generation IDs, or what rules?
- Which data needs `force`, and what are the directory sync limits on the target platform?
- Are backups consistent, and have restore drills been performed?
- Have process kills been tested at each write and commit boundary?

## Conclusion

Transaction scope is defined by the changes that must work together to protect a data invariant. A single file can be published with a temporary file and atomic move; multiple files require an application-level protocol such as generation + manifest, write-ahead log, or compensation. In every case, define the commit point, post-partial-success states, locking, retries, recovery, and backups. When transactional demands outgrow a simple file protocol, use a database management system for proper commit and recovery mechanisms.
