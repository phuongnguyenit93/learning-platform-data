# The Relationship Between Data Representation, File Layout, and Recoverability

When an application saves data to disk, that data passes through a chain of decisions: how the in-memory model is converted to bytes, how bytes are divided into records, which files and directories those records reside in, and how the application recognizes a successfully committed state. These three decisions are tightly coupled. A readable format lacking clear record boundaries can be hard to recover after a partial write. A directory layout containing multiple copies without rules defining which copy was confirmed can cause the application to restore the wrong state.

In Java, `Path` represents file and directory locations, while `Files` and APIs in `java.nio.channels` support reading, writing, moving, and syncing data. These APIs provide the tools to build durable persistence; actual reliability still depends on the format, operation ordering, filesystem behavior, and recovery rules designed by the application.

## 1. Three Layers of a Data Write

A data write can be viewed across three consecutive layers:

1. **Application representation:** objects and business rules, such as an account with an identifier, balance, and update revision.
2. **On-disk representation:** how objects are encoded into bytes, such as UTF-8 JSON, CSV, or binary records.
3. **Storage layout:** how bytes are organized into files, directories, state snapshots, journals, and backups.

Recoverability emerges when all three layers provide enough information to distinguish valid data, partially written data, and committed data. For example, if a file contains multiple records without delimiters or length fields, the program may not know where to stop when the last record is truncated. If each record carries a length, sequence number, and verification code, the program has a concrete basis to determine which records remain intact.

| Layer | Design Question | Impact on Recovery |
|---|---|---|
| Business model | What states are considered valid? | Defines the invariants to check after reading |
| Byte format | How are records started, ended, and versioned? | Determines ability to detect missing, malformed, or out-of-order data |
| File layout | Which file is committed state, and which is temporary or a copy? | Determines which data sources can be used at restart |

Therefore, do not choose a format based purely on readability or compactness. Choose it based on the unit of data written, the unit of recovery, and the failure modes the application must tolerate.

## 2. Data Representation Determines the Unit of Recovery

### JSON File Containing Full State

A single JSON file can hold the entire state of an object or a small dataset. This approach is easy to read, inspect with ordinary tools, and fits state *snapshots*. On update, the application generates complete new content and replaces the old file via temporary-file writing and atomic move.

The advantage is that state is read as one unit. If the new file is valid, the application adopts the entire new state; if publishing the new file did not occur, the old file can remain intact. The downside is that a single syntax error or corrupted byte segment can render the entire file unreadable. For large datasets, every update may also re-serialize and rewrite large amounts of unchanged data.

Include a format version inside the content, for example:

```json
{
  "formatVersion": 2,
  "sequence": 120,
  "accounts": [
    { "id": "acct-17", "balance": 250000, "revision": 8 }
  ]
}
```

`formatVersion` tells the decoder which rules interpret the structure. `sequence` helps order snapshots or correlate with a journal. On read, validate version, required fields, data types, and business invariants before treating the content as valid state.

### JSON Lines or One-Record-Per-Line Formats

JSON Lines (commonly using the `.jsonl` extension) stores one JSON object per line. This structure is convenient for append-only logs: the program can read record by record, process sequentially, and limit how much data must be re-read.

Line boundaries help detect an incomplete trailing record. For instance, if each record ends with a newline character, recovery can identify a final line missing its terminator or failing to parse. However, you must define an explicit policy: ignore the incomplete tail, truncate the file back to the last byte of the last valid record, or quarantine the file for inspection. Never silently skip a corrupted record in the middle of a file because subsequent records may depend on it.

A JSON line may contain escaped newline characters inside strings, while the writer must still emit exactly one physical line per record. To detect bit flips or distinguish a truncated line from a valid line missing a field, add a sequence number and checksum to each record.

### CSV

CSV fits tabular data that must be exchanged with spreadsheets or other systems. However, commas, double quotes, and newlines inside text fields must be escaped consistently. Simply calling `split(",")` is insufficient to parse CSV. CSV also does not self-describe data types, schema version, or null semantics; those rules must be defined separately, such as via a schema file or a versioned header.

### Length-Prefixed Binary Format

For large logs or data requiring efficient sequential reads, a binary format can frame each record with the structure:

```text
+----------+---------+--------+----------+---------+------------+
| magic    | version | length | sequence | payload | checksum   |
+----------+---------+--------+----------+---------+------------+
```

- `magic` helps identify the right file or record type.
- `version` specifies how fields are interpreted.
- `length` specifies the byte count of the payload according to convention.
- `sequence` determines record order.
- `payload` contains the serialized data.
- `checksum` detects altered bytes or truncated records.

The length field must be counted in **bytes**, not character count. UTF-8 uses a variable number of bytes per character, so the two quantities are not interchangeable. On read, validate minimum length, maximum length bounds, actual remaining bytes, and checksum before allocating memory or parsing payload. Length bounds also prevent a corrupted value from causing the program to attempt an excessive memory allocation.

### Versioning and Compatibility

Storage formats often outlive a single program version. Therefore, define how a new program handles old files and how an old program handles new fields. A common strategy is:

- Attach `formatVersion` to the whole file or each record type.
- Allow ignoring unknown optional fields if the format specifies forward compatibility.
- Provide explicit defaults for new fields that may be absent.
- Write migration functions from old versions to the current version and publish data only after migration succeeds.
- Reject unsupported versions instead of trying to interpret bytes under a similar-looking layout.

If you need to preserve original data during an upgrade, write a new migrated file, verify it, and only then update the reference to the active state. Overwriting the sole file in place during migration can turn a migration bug into data loss.

## 3. Directory Layout Reflects the Data Lifecycle

A good file layout shows which data is active, which is awaiting publication, and which exists strictly for recovery. For a data store combining snapshots and a journal, you might organize it like this:

```text
store/
├── manifest.json
├── snapshots/
│   └── snapshot-000120.json
├── journal/
│   └── segment-000121.log
├── backups/
│   └── snapshot-000100.json
├── quarantine/
└── locks/
    └── store.lock
```

Meaning of each component:

- `manifest.json` records the currently selected snapshot name, format version, and last applied sequence number.
- `snapshots/` holds completed state snapshots.
- `journal/` holds changes generated after the snapshot.
- `backups/` keeps verified copies for recovery if primary data is corrupted.
- `quarantine/` retains corrupted or unrecognized files for investigation instead of deleting them immediately.
- `locks/` holds a stable lock file to coordinate processes accessing the store concurrently.

This is an example organization, not a mandatory structure for every application. A small application storing only a single configuration may need only one state file, one temporary file, and a few backups. A transaction journal is only needed when the application must append many incremental changes or recover to the latest state without rewriting the whole dataset.

Filenames should be stable and sortable, such as using identifiers or sequence numbers rather than user-entered display names. If a path segment comes from external input, normalize it and verify it remains within the permitted root directory. Never concatenate raw input into a path and assume it is safe.

Temporary files should be created on the same filesystem as the target file. The simplest way is creating the temporary file directly in the target file's parent directory. This avoids moving across two filesystems, where atomic operations are generally unsupported.

## 4. Safe File Writes: Finish Writing Before Publishing

Writing directly over an active file carries high risk. If the process stops mid-way, the file may hold only part of the new content while the old content has already been overwritten. A common workflow for state snapshots is:

1. Serialize state to bytes and validate data before writing.
2. Create a unique temporary file in the same directory as the target file.
3. Write all bytes to the temporary file; never assume a single `write` call writes the entire buffer.
4. Call `FileChannel.force(true)` to request syncing file content and metadata.
5. Move the temporary file to the target name with `ATOMIC_MOVE` if supported by the filesystem.
6. Treat the new snapshot as current state only after publication succeeds.

The example below illustrates writing and publishing one file. Serialization and data validation occur before calling the method:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, "write-", ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
        );
    } catch (IOException | RuntimeException error) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            error.addSuppressed(cleanupError);
        }
        throw error;
    }
}
```

This snippet demonstrates three key points: the temporary file sits next to the target file, the write loop runs until the buffer is empty, and the temporary file content is requested to sync before moving. In production implementations, applications must also define permissions, ownership, and file attributes to preserve when replacing an old file.

`ATOMIC_MOVE` takes effect only when the filesystem provider supports it. Otherwise, Java can throw `AtomicMoveNotSupportedException`; when atomicity is mandatory, the application should fail and preserve the old state rather than automatically falling back to copy-and-delete. Under Java NIO's contract, when using `ATOMIC_MOVE`, how replacement of an existing target is handled depends on the filesystem provider; test replacement behavior in the actual deployment environment.

`FileChannel.force(true)` requests syncing file content and metadata, though ultimate guarantees depend on the OS, storage device, and filesystem type. Renaming a file also modifies directory metadata. If the system must survive power loss immediately after a rename, it may need to sync the parent directory using a platform-appropriate mechanism; Java NIO does not provide a portable, uniform directory-sync call across all operating systems.

A completely written temporary file is still not published data. If the process terminates before the move operation, the next startup must continue using the old target file and treat the temporary file as uncommitted data. Relying solely on filename or modification timestamp to pick the newest file is insufficient.

## 5. Distinguishing Atomicity, Durability, Consistency, and Integrity

The following properties solve distinct problems:

| Property | Meaning | Common Mechanisms |
|---|---|---|
| Atomicity | Readers do not observe half the content of a publication | Write temp file then atomic move |
| Durability | Committed data survives failures per chosen guarantee level | `force`, required metadata syncing, reliable storage hardware |
| Consistency | Recovered state satisfies business rules | Schema checks, invariants, transaction ordering |
| Integrity | Missing or altered bytes can be detected | Length fields, checksums, or hashes |
| Concurrency exclusion | Processes do not overwrite each other's updates | Process locks and in-JVM locks |
| Recoverability | A valid data source exists to fall back to after failure | Journals, snapshots, backups, and recovery procedures |

An atomic move does not automatically guarantee data has been persisted durably to the device. `force` does not stop two processes from overwriting each other. Checksums detect corruption but cannot repair data by themselves. Backups provide another recovery source but offer no help if restores have never been tested and copies turn out corrupted. Reliable design combines mechanisms matched to the failure types to be handled.

## 6. Record Journals and Recovery Rules

When an application frequently updates a large dataset, rewriting a full snapshot for every change can be expensive. One option is appending changes to a *journal* (or *write-ahead log*) and periodically creating a new snapshot.

A journal record can contain sequence number, length, payload, and checksum. For transactions requiring confirmation, the journal also includes a separate commit record. A simple workflow might be:

1. Assign an increasing sequence number to the change.
2. Write all records describing the change.
3. Write a commit record confirming the transaction.
4. Call `force` at the chosen commit boundary.
5. Return success to the caller only after reaching the confirmation level committed by the application.

At startup, the application reads the journal from the known valid position. For each record, it verifies magic bytes, version, length, sequence number, and checksum. Only transactions with complete data and a valid commit record are applied. If the end of the file is truncated, the application can stop at the last valid record and trim the incomplete tail after saving diagnostic information.

If an error is detected in the middle of a journal, never arbitrarily skip it and apply subsequent records. Later changes may depend on state that was lost. Stop recovery at the error point, preserve the corrupted file in quarantine, and switch to a verified snapshot or backup according to policy.

A journal needs safe replay rules. If the program may re-run the same record after a restart, sequence numbers or transaction IDs must reveal whether the change was already applied. Otherwise, a repeated recovery could credit money, deduct inventory, or apply a business change twice.

### Snapshotting and Journal Compaction

Suppose the current snapshot already includes changes up to sequence number 120. The journal holds changes from 121 onward. When creating a new snapshot up to sequence 150:

1. Build the new snapshot from state applied through 150.
2. Write and verify the new snapshot using the temporary-file workflow.
3. Update `manifest` to point to the new snapshot and record sequence number 150 via a safe publication step.
4. Only after the new manifest is confirmed at the chosen durability level should unneeded journal segments be deleted.

If the application crashes before step 3, the old manifest remains the recovery starting point; the new snapshot can be treated as an unreferenced file. If the application crashes after step 3, the new snapshot is now the starting point and the journal only needs to replay entries after sequence 150. This ordering prevents deleting journal data before the new snapshot is published.

For small applications, an atomically written snapshot paired with verified backups may suffice. Do not add a transaction journal if the overhead and complexity of replay bring no real benefit for actual requirements.

## 7. Locking When Multiple Threads or Processes Write

Two processes can read the same old state, each compute a new state, and sequentially overwrite each other's files. As a result, the later writer's update loses the earlier writer's update. Atomic writes protect only each individual file publication; they do not resolve business conflicts between multiple writers.

A stable lock file and `FileChannel.lock()` can coordinate processes:

```java
import java.nio.channels.FileLock;

try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateStore();
}
```

All processes writing to the same store must follow the same locking protocol. Do not delete or replace the lock file while processes might be locking it, because one process may hold a lock on the old file object while another opens a new file with the same name.

File locks have platform-dependent limits. Locking behavior may be *advisory*, and network filesystems can have semantics different from local filesystems. Within the same JVM, overlapping lock regions can throw `OverlappingFileLockException` instead of blocking the second thread like a normal queue. Multithreaded applications should coordinate with an in-JVM lock, such as `ReentrantLock`, before acquiring the inter-process lock.

If multiple processes cannot obey a shared locking protocol, another coordination mechanism is required, or data must be designed to avoid contending writes. Merely giving each process a different filename does not solve conflicts when changes must update a shared state.

## 8. Integrity Verification and Backup Management

Checksums like CRC32C are suitable for detecting accidental byte errors in files or records. Hashes like SHA-256 can identify content and verify copies. However, neither checksums nor hashes prove data came from a trusted source if anyone able to modify the file can also recompute the check value. When intentional tampering must be detected, consider HMAC or digital signatures with proper key management.

When creating a backup, write the copy to a new file, verify readability and checksum, and only then add the copy to the valid backup list. Backups should have a multi-generation retention policy and, for critical data, live on an independent storage device or location from primary data. If all copies reside on one device, a single device failure can wipe out both primary data and backups.

Do not merely check that a backup file exists. Periodically run restore tests in a staging environment: read the copy, verify checksums, decode with the proper version, and verify business invariants. A backup that has never been successfully restored is not proof that the application can recover.

## 9. Reference Startup and Recovery Sequence

A startup procedure can execute in the following order:

1. Acquire an exclusive lock on the store to prevent two processes from recovering concurrently.
2. Read the manifest; check version, referenced filename, and checksum if present.
3. Open the referenced snapshot, checking format, length, checksum, and business invariants.
4. If the snapshot is invalid, locate the newest verified backup per recovery policy; record which source was selected.
5. Read and replay valid journal transactions after the snapshot sequence number.
6. Handle any partially written trailing data per defined rules; retain corrupted data needed for investigation.
7. Open the service to write operations only after in-memory state passes consistency checks.

If no valid snapshot or backup can be found, the application should halt with a clear error and preserve existing files for investigation. Automatically creating an empty store in this situation can make the system appear to start cleanly while silently discarding old data.

The recovery process should log which snapshot was used, the last applied journal sequence number, which records were discarded, and why. This helps operators distinguish a normal startup from a post-crash recovery.

## 10. Testing by Failure Points

Persistence testing should not test only happy-path writes. Identify points where the process or machine can stop, then inspect state after restarting.

| Scenario | What to Verify |
|---|---|
| Stop before creating temp file | Active file remains readable |
| Stop mid-write of temp file | Old target file is still chosen; temp file is not treated as committed |
| Write and `force` finished, not yet moved | Old target file remains current state |
| Move completed, then process stops | Next startup reads one complete state per the chosen protocol |
| Out of disk space or permission lost | Application fails cleanly and does not publish partial data |
| Atomic move unsupported | Application follows the defined failure policy |
| Last record truncated | Recovery stops at a valid boundary and handles the tail safely |
| Checksum mismatch mid-journal | Later changes are not arbitrarily applied |
| Two processes update concurrently | No lost updates from racing overwrites |
| Backup corrupted | System rejects invalid copy and falls back to another source per policy |

Use test-created temporary directories so real data is untouched. You can inject controlled failure points after each write step, or spawn child processes and terminate them at specific points. Breakpoint-style failure testing validates recovery against actual file state on disk rather than relying solely on successful runs.

## 11. Choosing a Design Based on Recovery Requirements

Before finalizing format and layout, answer these questions:

- **What is the unit of update?** One setting, the entire state, or an independent record?
- **What is the unit of recovery?** An entire snapshot, a single journal line, or a multi-record transaction?
- **When is an update considered committed?** After writing to a buffer, after `force`, or after publishing the manifest?
- **How many writers exist?** Single thread, multiple threads in a JVM, or multiple processes?
- **Which failures must be tolerated?** Process crash, OS reboot, power loss, byte corruption, or full device failure?
- **What is the maximum tolerable data loss?** This answer drives snapshot frequency, journal syncing, and backup placement.
- **How fast must recovery complete?** Journal size, backup generations, and validation speed directly affect recovery time.

Two common metrics for expressing these requirements are **RPO** (*Recovery Point Objective*), the maximum acceptable amount of data loss, and **RTO** (*Recovery Time Objective*), the target time to restore service. Low RPO typically requires frequent write confirmations and may increase I/O cost. Low RTO typically requires well-sized snapshots, bounded journals, and tested recovery procedures.

For example, a small config file can use versioned JSON, temp-file writes, syncing, atomic moves, and a few verified backups. An append-only event store can use length-prefixed records with sequence numbers, checksums, commit markers, and periodic snapshots. A store with multiple updating processes needs an additional locking protocol or suitable coordination mechanism.

Data representation defines how valid records are recognized; file layout defines where committed state is found; write ordering and recovery rules define how to return to that state after failure. When these three parts are designed together, `Path`, `Files`, `FileChannel`, locks, and backups combine into a durable storage mechanism that can be explained, tested, and recovered in a controlled manner.
