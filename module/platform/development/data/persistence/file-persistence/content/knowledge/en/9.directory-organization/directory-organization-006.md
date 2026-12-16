# Distinguishing Active Data from Pending Data

In a file-based storage system, not all data written to disk is ready for other applications to consume. A batch being imported, an export still undergoing validation, or a snapshot under construction may be missing files, have invalid checksums, or lack finalized metadata. If a consumer reads those files too early, it may observe an intermediate, inconsistent state.

Directory organization should clearly reflect the data lifecycle. **Active data** is the version that has been validated and published for consumers to read. **Pending data** is data being constructed, validated, or awaiting a commit decision. Separating these two regions controls when data becomes visible, enables crash recovery, and supports safe cleanup of incomplete work.

## 1. Active and Pending Represent Two Distinct States

Active and pending are states in the data lifecycle, not merely two folder names.

| Property | Pending | Active |
|---|---|---|
| Purpose | Ingest or prepare a new version | Serve the published version |
| Who may write | The process creating or updating data | Normally not written in place; create a new version and publish |
| Who may read | Transaction owner and validation tasks | Authorized consumers |
| Completeness | May be missing files or metadata | Has passed required validation |
| Mutability | Can continue writing, modifying, or aborting | Should be immutable once published |
| On failure | Can resume, retry, quarantine, or delete after verification | Keep active version; recover via another valid version |

A file's existence does not mean it has been published. Likewise, renaming a directory to active does not by itself prove the contents are complete. Publication must be an explicit, rule-governed step after data and metadata are ready.

### Why Separate the Regions?

Suppose an application generates a report consisting of three files: data, an index, and a manifest. If the application writes directly into the directory consumers read, a consumer might read the new data together with the old index, resulting in an inconsistent snapshot.

With a dedicated pending area, the application can write all three files, verify their relationships, and switch the published state via a pre-designed commit operation. Consumers simply follow the active version pointer and never have to guess which write step is in progress.

## 2. Designing the Directory Structure

A reference layout for a local data store:

~~~text
data-store/
├── pending/
│   ├── txn-7f3a.../
│   │   ├── payload/
│   │   └── manifest.json
│   └── txn-a91c.../
│       ├── payload/
│       └── manifest.json
├── generations/
│   ├── gen-000041/
│   │   ├── payload/
│   │   └── manifest.json
│   └── gen-000042/
│       ├── payload/
│       └── manifest.json
├── control/
│   └── current.manifest
├── locks/
│   └── publish.lock
├── quarantine/
└── backup/
~~~

Purpose of each region:

- **pending/** holds transactions under preparation. Each transaction gets its own directory so two processes do not overwrite the same set of files.
- **generations/** holds completed versions. Once published, a generation's contents are treated as immutable.
- **control/current.manifest** is a small pointer indicating which generation is currently considered active.
- **locks/** holds lock resources for inter-process coordination.
- **quarantine/** holds corrupted data or data whose safe state cannot be determined.
- **backup/** holds copies managed under a separate backup policy.

This structure uses immutable generations to avoid modifying data in place while consumers are reading it. Simpler systems can use two directories—active and pending. However, when retaining previous versions, supporting rollback, or allowing multiple readers to operate while a publisher builds new data, immutable generations with a pointer manifest are usually easier to manage.

Never use directory names as the sole source of truth. The manifest must clearly describe the version, schema, and published state. The directory name is only a physical identifier.

## 3. Lifecycle Model of a Data Batch

A data batch may pass through the following states:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Validating: Finished writing payload
    Validating --> Pending: Needs fixes or additions
    Validating --> Ready: Validation passed
    Validating --> Quarantine: Invalid data
    Ready --> Published: Commit active pointer
    Ready --> Pending: Abort commit / retry
    Published --> Retired: Newer generation published
    Retired --> Deleted: Retention expired
    Quarantine --> Deleted: Handling policy permits
~~~

Typical steps include:

1. **Create transaction:** generate a unique transaction ID and create a new pending directory.
2. **Write data:** write payloads and required metadata into the isolated directory.
3. **Finish writes:** close streams/channels, flush buffers, and apply durability sync requirements if applicable.
4. **Validate:** check structure, sizes, checksums, schema versions, and domain constraints.
5. **Mark ready:** create a complete manifest describing the publishable generation.
6. **Commit:** move the completed generation into the generations area and update the current pointer.
7. **Post-check:** confirm the active pointer references a valid generation; record logs and metrics.
8. **Clean up:** retain old generations per retention policy; handle orphaned pending directories separately.

Not every system needs all these states or a separate journal. What matters is defining which state is visible to consumers and where the commit boundary lies.

## 4. Naming Rules and Transaction Identifiers

Pending directory names should be unique, easy to log, and independent of user-supplied data. UUIDs are a common choice:

~~~java
import java.util.UUID;

String transactionId = "txn-" + UUID.randomUUID();
String generationId = "gen-" + UUID.randomUUID();
~~~

Rules to follow:

- Each ingestion or snapshot build uses a distinct transaction ID.
- Never use user-provided filenames directly in paths.
- Never reuse the transaction ID of a completed transaction.
- Never name generations solely by timestamp if clock resolution can cause collisions.
- If monotonically increasing order is needed, allocate sequence numbers under synchronization locks or pair unique IDs with timestamp metadata.
- Log the transaction ID to trace the full lifecycle.

Identifiers like **txn-UUID** also simplify validation. When reading an ID from a manifest, accept only the defined format; never concatenate arbitrary strings into filesystem paths.

## 5. Manifest Describing the Prepared Version

A manifest is metadata describing the contents of a transaction or generation. A manifest may contain:

~~~json
{
  "schemaVersion": 1,
  "generationId": "gen-7f3a9c2e",
  "transactionId": "txn-91ab24d0",
  "createdAt": "2026-12-09T03:30:00Z",
  "files": [
    {
      "path": "payload/records.bin",
      "size": 4096,
      "sha256": "..."
    }
  ]
}
~~~

Fields to include as needed:

- Schema versions of the manifest and the data.
- Generation ID and transaction ID.
- Creation timestamp in ISO-8601 UTC.
- List of relative file paths, sizes, and checksums.
- Record count or data range.
- Application or format version that produced the data.
- Validation status and information needed for recovery.

Manifests should not contain machine-dependent absolute paths. Use paths relative to the generation and validate each path when resolving from the root directory. Reject absolute paths, **..** segments, paths escaping the root, and disallowed symbolic links.

Checksums detect unintended data changes or corruption. They do not replace digital signatures or origin authentication if deliberate tampering must be prevented. When using checksums in manifests, specify the algorithm and compute them over the exact bytes of each file.

## 6. Writing Pending Data Safely

Create an isolated transaction directory using a create-new operation to avoid accidentally writing into an old transaction:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

Path root = Path.of("data-store");
Path pendingRoot = root.resolve("pending");
Files.createDirectories(pendingRoot);

String transactionId = "txn-" + UUID.randomUUID();
Path transactionDir = pendingRoot.resolve(transactionId);
Files.createDirectory(transactionDir);

Path payloadDir = Files.createDirectory(transactionDir.resolve("payload"));
~~~

**createDirectory** fails if the name already exists. This catches ID collisions instead of silently overwriting old data. Across multiple processes, per-UUID directories and create-new operations provide a useful safeguard; a publish lock is still necessary when updating the active pointer.

When writing payload files:

- Use schema-defined filenames, or map validated IDs to safe names.
- Write strictly inside the current transaction's pending directory.
- Use `CREATE_NEW` when overwriting an existing file is disallowed.
- Write all data, close resources, and compute checksums over the stored bytes.
- Write the manifest after payload files are complete.
- Never let normal consumers read the pending directory.

If the process stops mid-way, the pending directory may contain only partial data. This is expected by design. Consumers do not treat it as an active version.

### Example: Writing Payload and Syncing File Content

For critical data, use `FileChannel` to write the full buffer and request the OS to flush file content and metadata to the storage device:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writePayload(Path target, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);

        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

**force(true)** requests synchronizing updates to file content and metadata within provider and system capabilities. It does not automatically sync all parent directories or offer identical guarantees across every filesystem and device. If strict power-loss resilience is required, specify the deployment platform, directory-entry sync strategy, and test on the real filesystem.

Never overwrite existing payload files inside an active generation. Build a new generation in pending, validate it completely, and publish the new version.

## 7. Validating Before Publishing

A transaction transitions to ready only when all mandatory conditions pass. Common checks include:

| Check | Purpose |
|---|---|
| Required files present | Detect missing payloads or indexes |
| Valid sizes | Detect unexpectedly empty or oversized files |
| Checksum | Detect altered or corrupted data |
| Schema version | Ensure consumers know how to decode |
| Record count | Reconcile metadata against actual data |
| Domain constraints | Reject duplicate records, missing keys, or broken relationships |
| Safe paths | Prevent manifests from pointing outside the generation |
| Closed resources | Avoid publishing while writers still buffer data |

Checksum verification should re-read the exact written bytes, or compute the checksum during writing and verify per design. If the manifest includes checksums, write the manifest only after checksums are finalized.

A ready status can be recorded in the transaction manifest. Only the publisher may create or accept this state after validation succeeds. Do not rely on an empty marker file as sole proof unless it is guaranteed to be created after all payloads and required metadata.

## 8. Publishing via Immutable Generations and an Active Pointer

A safe pattern keeps completed generations immutable and updates only a small pointer file. General workflow:

1. Build data in the pending directory.
2. Validate payloads and manifest.
3. Rename the pending directory to a new generation name on the same filesystem.
4. Write the new pointer manifest to a temporary file in the control directory.
5. Sync the temporary pointer file if durability requires it.
6. Use an atomic move to replace the current manifest.
7. Consumers read the current manifest and open the specified generation.

The logical commit point is when the current pointer is replaced successfully. Before that point, consumers still read the old generation. After that point, new consumers select the new generation. The new generation was already built and validated before the pointer ever referenced it.

~~~mermaid
flowchart TD
    A["Write payload to pending"] --> B["Verify files and checksums"]
    B --> C["Move directory to generations"]
    C --> D["Write temporary current manifest"]
    D --> E["Atomic move replacing current manifest"]
    E --> F["Consumers read new generation"]
    E --> G["Commit error: old current remains in use"]
~~~

### Conditional Atomic Move

Java NIO supports **StandardCopyOption.ATOMIC_MOVE**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void moveAtomically(Path source, Path target) throws IOException {
    Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

Atomic move depends on the filesystem provider and system conditions. Typically, source and target must be on the same filesystem; never assume cross-volume moves are atomic. If unsupported by the provider, Java may throw **AtomicMoveNotSupportedException**.

Do not silently drop `ATOMIC_MOVE`, fall back to copy-and-delete, and still claim atomic publication. If atomic move is mandatory, abort the commit and keep the pending data for retry or error reporting. If the system allows a fallback, design a dedicated protocol so consumers never read a half-copied version.

When replacing an existing current manifest, target-exists behavior can depend on the provider under `ATOMIC_MOVE`. Test exact behavior on the target filesystem. Never let two publishers swap the pointer concurrently without locking or version comparison.

## 9. Example: Updating the Current Manifest Pointer

The following code demonstrates writing a temporary manifest, syncing file contents, and replacing the pointer. It is invoked after the generation already exists and has been validated:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void publishPointer(
        Path controlDirectory,
        String generationId) throws IOException {

    Files.createDirectories(controlDirectory);

    // generationId must be validated against the application-generated ID format.
    String manifest = "generationId=" + generationId + "\n";
    Path current = controlDirectory.resolve("current.manifest");
    Path temporary = controlDirectory.resolve(
        "current-" + UUID.randomUUID() + ".tmp"
    );

    Files.writeString(
        temporary,
        manifest,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );

    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.WRITE)) {
        channel.force(true);
    }

    try {
        Files.move(
            temporary,
            current,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (IOException e) {
        Files.deleteIfExists(temporary);
        throw e;
    }
}
~~~

This is a simplified example illustrating the protocol. Production applications must:

- Hold the publish lock across reading the current version, checking preconditions, and replacing the pointer.
- Verify the target generation exists, has a valid manifest, and has not been altered.
- Verify the provider supports atomic replacement on the deployment filesystem.
- Handle cases where the move fails after the generation was already moved into `generations`; that becomes an orphan generation that recovery can clean up.
- Consider syncing the control directory after swapping directory entries if power-loss durability is required.
- Avoid deleting the old generation immediately after commit while readers may still be using it.

If the current manifest uses JSON, use a schema-backed serializer and write the complete content before moving. The pointer file should stay small to minimize commit duration and simplify validation.

## 10. Reading a Consistent Snapshot

Consumers should read the current pointer once, obtain the generation ID, and read data exclusively within that generation. Never re-read the current manifest mid-operation for individual files, because a publisher may publish a new generation while the consumer is still processing.

Reading workflow:

1. Read the entire current manifest.
2. Parse and validate the generation ID against the allowed format.
3. Locate the corresponding generation directory.
4. Validate the generation manifest and relative paths.
5. Read payloads from the selected generation.
6. Verify checksums if required by data reliability policies.

Example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.regex.Pattern;

static Path resolvePublishedGeneration(
        Path storeRoot,
        Path currentManifest) throws IOException {

    String text = Files.readString(currentManifest).trim();
    String prefix = "generationId=";

    if (!text.startsWith(prefix)) {
        throw new IOException("Invalid current manifest");
    }

    String generationId = text.substring(prefix.length());
    if (!Pattern.matches("gen-[A-Za-z0-9-]{1,80}", generationId)) {
        throw new IOException("Invalid generation ID");
    }

    Path realRoot = storeRoot.toRealPath();
    Path generationsRoot = realRoot.resolve("generations").toRealPath();
    Path generation = generationsRoot.resolve(generationId).toRealPath();

    if (!generation.startsWith(generationsRoot)) {
        throw new IOException("Generation escapes storage area");
    }

    return generation;
}
~~~

The snippet checks the resolved real path to prevent a generation from escaping the root directory via symbolic links. For manifests listing files, repeat equivalent validation for every payload path. If other processes could modify data concurrently, restrict write permissions and keep active generations immutable.

Once a consumer selects a generation, it sticks to that same generation for the entire operation. Even if the current manifest changes immediately afterward, the selected snapshot stays consistent as long as the old generation is not deleted.

## 11. Locking During Publication and State Updates

Two publishers concurrently updating the current manifest can overwrite each other's decisions. For instance, publisher A reads generation 10 and publisher B also reads generation 10; A publishes generation 11, and then B publishes generation 12 based on stale state. If the domain requires ordering or forbids lost updates, the commit step must be serialized.

Java provides `FileLock` via `FileChannel`:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runWithPublishLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("Failed to acquire a valid publish lock");
        }

        // Read current manifest, check preconditions, and commit here.
    }
}
~~~

Important considerations:

- Wrap only the section requiring serialization. Preparing and validating pending data can run outside the lock to minimize contention; only the decision and pointer swap need locking.
- Never delete or replace lock files while processes may be holding locks. Changing the inode or lock file can cause processes to lock distinct objects.
- `FileLock` typically wraps OS-provided locks and may be advisory. All publishers must adhere to the same protocol.
- Within the same JVM, overlapping lock requests on the same file region can throw `OverlappingFileLockException` rather than blocking like an ordinary Java lock. An in-process `ReentrantLock` combined with inter-process `FileLock` may be necessary.
- Lock behavior on network filesystems depends on server and provider. Verify before relying on it as the sole synchronization mechanism.

To prevent publishers from committing based on stale versions, include the current generation or sequence in the manifest. Publishers read that value inside the lock and check the precondition before publishing. Do not rely on timestamps to resolve conflicts when system clocks can skew.

## 12. Recovering After Mid-Operation Process Termination

The pending and immutable-generation design helps classify states after a crash:

| Failure Point | Possible Remaining State | Recovery Action |
|---|---|---|
| During payload write | Pending directory missing files or incomplete files | Keep for retry if transaction is still valid; quarantine or clean up if expired |
| After payload write, before validation | Pending has all bytes but is unverified | Re-run validation from scratch |
| After validation, before moving generation | Pending has a ready manifest | Can resume commit after re-verification |
| After moving to generations, before updating current | Orphan generation; current still points to old version | Keep old current; verify then retry or clean up orphan generation |
| After updating current | Current points to new generation | Verify generation and serve readers; do not guess from logs alone |

Recovery should begin by reading the current manifest and verifying the generation it references. This is the source of truth for the published version. Never automatically pick the generation with the largest timestamp: the newest generation may never have been committed or its data may be corrupted.

A recovery workflow can:

1. Acquire the publish lock.
2. Read and verify the current manifest.
3. Verify the active generation, its manifest, and checksums.
4. List `pending` and `generations` to identify incomplete transactions.
5. Reconcile transaction IDs with journals or metadata if present.
6. Resume valid ready transactions idempotently per policy, or move corrupted data to quarantine.
7. Delete temporary files and orphaned data only after confirming no readers or publishers use them.

If the current manifest is corrupted or the active generation is invalid, stop serving untrusted data and fall back to recovery from a verified backup or prior generation. Clearly log the recovery decision and selected generation.

### Idempotency for Retry Operations

An operation is idempotent when re-running it produces no wrong result or duplicate side effects. Transaction IDs can serve as idempotency keys:

- If the transaction is already published, return the existing result.
- If the generation was created but `current` did not change, verify the generation and complete the commit.
- If pending is only partially written, do not mark it ready; continue writing or start a new transaction per policy.
- Do not create a new generation on every retry if the earlier transaction already produced a valid generation.

Store the transaction ID inside the generation manifest so recovery can recognize partially completed transactions.

## 13. Cleaning Up Pending, Old Generations, and Quarantine

Cleanup can cause data loss, so conditions must be explicit. Never delete merely because a directory is named pending or is temporarily unreferenced by the current manifest.

### Cleaning Up Orphaned Pending Directories

A pending directory may belong to a still-running process. Use leases or heartbeat metadata to track ownership and last-update time. Clean up only when:

- The transaction has exceeded its allowed deadline.
- No publisher or worker holds the corresponding lock.
- The lease has expired according to policy.
- Data is no longer needed by retry or investigation workflows.

Without leases, apply a conservative age threshold combined with locks and process checks. Do not rely solely on last-modified time because clocks can skew or writes may not update timestamps as expected.

### Retention of Old Generations

Old generations may still be used by readers after `current` switches to a newer generation. Therefore:

- Retain at least a set number of recent generations or a minimum duration.
- Delete only generations no longer referenced by the current manifest.
- If readers can be long-lived, use per-generation leases or a retention window exceeding maximum read duration.
- Never delete generations needed for rollback or backups.
- Verify checksums and backup status before deletion if required by policy.

### Quarantine

Data with malformed manifests, mismatched checksums, unsupported schemas, or anomalous paths should be moved to quarantine for investigation. Quarantine should have restricted permissions and its own retention period. Never promote quarantined data back to active merely by renaming; fix the root cause, revalidate, and run through the publish workflow.

## 14. Backup and Rollback

Backups must capture a consistent snapshot. Copying files individually while a publisher mutates data can produce a backup mixing multiple generations.

With immutable generations, backup is simpler:

1. Read the current manifest once to determine the generation to back up.
2. Copy that entire generation along with its manifest.
3. Verify file count, sizes, and checksums in the backup copy.
4. Record backup metadata, including generation ID and creation time.
5. Mark the backup complete only after all files are copied and verified.

Backups should reside in a separate directory or independent storage target. If backups sit on the same disk as primary data, they do not protect against hardware failure or loss of the volume. Frequency and retention must match the application's recovery objectives.

Rollback should be performed by re-publishing a verified older generation via the same current-manifest update workflow. Never modify old generation contents in place and never copy data directly into the directory consumers are reading.

If the schema format has changed, verify that the current application version can read the old generation before rolling back. A byte-intact backup that is schema-incompatible may still be unusable.

## 15. Access Permissions and Path Safety

Separating pending and active only holds if access permissions are also restricted:

- Data producers have write permission to `pending`.
- Publishers have permission to validate and commit.
- Consumers have read-only access to published generations.
- Cleanup jobs only have permission to delete data meeting retention criteria.
- Quarantine and backups have dedicated access policies.

Never grant consumers write access to active generations. If every component can modify files, immutability is reduced to a code convention.

When manifests contain file paths, validate paths before opening:

- Accept only relative paths.
- Normalize paths and verify they stay within the generation directory.
- Verify real paths with `toRealPath` when targets already exist.
- Reject symbolic links if disallowed by the format.
- Bound directory depth, file size, and total size to prevent resource exhaustion.

Never pass filenames from user input directly into `pending` or `generation` directories. Generate internal names from UUIDs or schema-validated identifiers.

## 16. Monitoring and Operations

Clear directory organization helps operations diagnose issues faster. Log by transaction ID and generation ID, and track metrics:

| Metric | What to Watch |
|---|---|
| Open pending count | Hung transactions or abnormal growth |
| Oldest pending age | Potentially abandoned transactions |
| Validation duration | Large payloads or slow checks |
| Publish duration | Bottlenecks in the commit step |
| Retained generation count | Storage growth and retention enforcement |
| Quarantine size | Sudden spikes may indicate upstream errors |
| Checksum failures | Corrupted data or incomplete writes |
| Atomic move failures | Filesystem or provider not behaving as expected |
| Latest backup age | Risk of lacking recent recovery copies |

Never log full payloads or sensitive data. Log transaction IDs, normalized relative paths, error codes, and sufficient context for tracing.

Enforce capacity limits for `pending` and `quarantine`. When storage fills up, reject new transactions or enter a controlled degraded state rather than writing half-finished data and jeopardizing active data.

## 17. Testing the Active and Pending Lifecycle

Tests must prove consumers see only committed generations and failures between steps never lose the active version.

Key test scenarios:

| Scenario | Expected Outcome |
|---|---|
| Pending written but not ready | Consumers continue reading the current generation |
| Validation fails | Current manifest is not updated |
| Generation directory moved, pointer commit fails | Current still points to the old generation |
| Commit succeeds | New readers select the new generation |
| Reader selected old generation during publish | Reader finishes on the old snapshot while retained |
| Two publishers commit concurrently | Locking or version checks prevent lost updates |
| Pending abandoned after crash | Recovery identifies and handles it per retention |
| Current manifest corrupted | Stop serving invalid snapshots; run verified recovery workflow |
| Checksum mismatch | Generation is not published or is quarantined |
| Atomic move unsupported | Commit fails cleanly per policy without pretending atomicity |

### JUnit Example Verifying Pending Does Not Alter Active

The following test simulates the current pointer. Pending data is created first, yet consumers read only the generation designated by the current manifest:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PublicationPointerTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void pendingDataIsInvisibleUntilPointerChanges() throws IOException {
        Path generations = Files.createDirectory(
            temporaryDirectory.resolve("generations")
        );
        Path pending = Files.createDirectory(
            temporaryDirectory.resolve("pending")
        );
        Path control = Files.createDirectory(
            temporaryDirectory.resolve("control")
        );

        Path oldGeneration = Files.createDirectory(
            generations.resolve("gen-old")
        );
        Files.writeString(
            oldGeneration.resolve("records.txt"),
            "old",
            StandardCharsets.UTF_8
        );

        Path newPending = Files.createDirectory(
            pending.resolve("txn-new")
        );
        Files.writeString(
            newPending.resolve("records.txt"),
            "new",
            StandardCharsets.UTF_8
        );

        Path current = control.resolve("current.manifest");
        Files.writeString(current, "generationId=gen-old");

        String activeBeforeCommit = Files.readString(current);
        assertEquals("generationId=gen-old", activeBeforeCommit);

        Path newGeneration = Files.move(
            newPending,
            generations.resolve("gen-new")
        );

        // At this point the new generation exists, but is not yet published.
        assertEquals("generationId=gen-old", Files.readString(current));

        // Simulate committing the pointer once the generation is complete.
        Files.writeString(current, "generationId=gen-new");

        assertEquals("generationId=gen-new", Files.readString(current));
        assertEquals(
            "new",
            Files.readString(newGeneration.resolve("records.txt"))
        );
    }
}
~~~

This tests state logic, not filesystem atomic moves or durability. Separate integration tests on the target OS and filesystem are needed to verify atomic replacement, lock behavior, permissions, and crash recovery after process termination.

### Failure Testing at Each Commit Point

You can inject deliberate stops after each step: after writing payloads, after forcing files, after validation, after moving the generation, and immediately before or after swapping the current manifest. Restart the recovery process and verify:

- The current manifest always points to a valid generation or the system refuses to serve.
- Old generations are untouched during publication.
- Uncommitted new generations never become visible to consumers.
- Retries do not create duplicate records.
- Pending and orphan generations are classified properly.
- Generations still usable by readers are never deleted.

## 18. Key Principles to Remember

- Pending is the preparation area; active is the published version trusted by consumers.
- Each transaction writes into an isolated directory with a unique ID.
- Publish only after payloads, manifest, checksums, and schema are validated.
- Published generations should be immutable; create a new version instead of editing in place.
- Use a current manifest as the version pointer; readers read the pointer once per snapshot.
- Use atomic moves when supported by the filesystem and verify behavior on the target platform.
- Never claim atomicity if falling back to copy-and-delete.
- Serialize publishers with locks or version checks to avoid lost updates.
- Base recovery on a verified current manifest, not by picking the newest generation by name or timestamp.
- Clean up pending and old generations only after checking leases, locks, readers, and retention.
- Back up immutable generation snapshots and verify checksums.
- Enforce clear permissions separating writers, publishers, consumers, and cleanup jobs.

## Self-Check Exercises

1. Why does a file existing in a directory not mean it is ready for consumers?
2. How do pending and active differ in write access, read access, and mutability?
3. Why does each transaction need its own pending directory?
4. What metadata should a manifest contain to verify a generation?
5. Why should publication use immutable generations paired with a small current pointer?
6. If a new generation has been moved into `generations` but the current manifest has not changed, which version should consumers read?
7. Under what conditions can atomic move fail? How should the application respond?
8. Why should readers read the current manifest once rather than re-reading it for every file?
9. How can two concurrent publishers cause a lost update?
10. During crash recovery, why should you avoid automatically selecting the generation with the newest timestamp?
11. When is an old pending directory considered orphaned and eligible for cleanup?
12. Why must old generations be retained after a publisher has published a newer generation?

Separating active and pending turns data writes into an observable, recoverable lifecycle. When consumers read only committed versions, the system avoids half-written state and can manage retries, rollbacks, backups, and retention under clear rules.
