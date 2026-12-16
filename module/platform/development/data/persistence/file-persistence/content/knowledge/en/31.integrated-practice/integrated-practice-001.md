# Designing a File-Based Profile Store with Explicit Storage Requirements

This lab requires designing a business profile store running on Java that persists data using files and can recover from failures. Learners must produce a complete design from requirements to directory structure, record format, commit protocol, concurrency control, indexing, snapshots, backup, security, deployment, and testing.

The goal is not to create a CRUD layer that merely calls `Files.writeString`. A reliable profile store must answer: when a change is considered committed, what happens if the process stops mid-write, how to prevent two writers from overwriting each other, how indexes are rebuilt, what point in time a backup represents, and what evidence proves that acknowledged data still exists.

In the DATA_PERSISTENCE_FILE_PERSISTENCE module, this exercise combines `Path` and `Files`, record framing, charset handling, append-only logs, atomic replacement, `force`, inter-process locking, integrity checks, crash recovery, backup, testing, and multi-environment deployment. The numbers in the prompt are design targets for the lab; in a real deployment, they must be benchmarked and verified on the target infrastructure.

## 1. Problem Context

An operations unit needs to store profiles of service entities. Each profile has an identifier, display name, group, status, creation/update timestamps, and a set of business attributes. The application needs to create, read, update, deactivate, and search profiles by status.

The system runs as a Java service on a server or VM with a persistent volume. Multiple requests may arrive concurrently across multiple threads. Only one process is permitted to write to the store at a time; other instances must use the same verified coordination mechanism or access the store through the writer service.

The initial version does not store large attachments. Profile content is size-bounded and serialized as UTF-8 JSON. If attachments are added later, an immutable blob store and a separate blob-reference commit protocol must be designed; do not write attachments directly to client-supplied paths.

## 2. Functional Requirements

| ID | Requirement | Observable Outcome |
|---|---|---|
| FR-01 | Create profile | Returns committed ID, revision, and sequence |
| FR-02 | Read by ID | Returns latest non-deleted profile |
| FR-03 | Update profile | Increments revision if expected revision still matches |
| FR-04 | Logical delete | Writes tombstone; does not delete physical record immediately |
| FR-05 | Find by status | Returns results from a rebuildable index |
| FR-06 | Idempotent retry | Same request ID does not create duplicate changes |
| FR-07 | Audit | Transactions are traceable by sequence and request ID |
| FR-08 | Export/backup | Produces a consistent copy at a sequence |
| FR-09 | Recovery | Reconstructs state after process crash |
| FR-10 | Integrity check | Detects truncated frames, bad checksums, or incompatible formats |

## 3. Non-Functional Requirements and Assumptions

The prompt uses the following reference targets to give learners design criteria:

| Attribute | Lab Target |
|---|---|
| Scale | Up to 250,000 profiles |
| Payload size | Up to 256 KiB per profile |
| Read load | 300 requests/second in representative benchmark |
| Write load | 30 requests/second in representative benchmark |
| Concurrency | Multiple reader threads, single writer process |
| Durability after ACK | No loss of acknowledged transactions after process crash; host reboot on verified volume |
| Volume loss | Target RPO of at most 5 minutes via off-machine backup/WAL archive |
| Recovery | Target RTO of at most 60 minutes in restore drill |
| Integrity | Every record checked for framing and SHA-256 |
| Portability | Supports Windows and Linux after testing respective providers |
| Security | Root accessible only to service identity and administrators |

Throughput and latency targets must be measured on documented CPU, RAM, filesystem, volume, and JVM configurations. Do not treat target numbers as universal guarantees across all machines.

## 4. Failure Model and ACK Guarantees

The design must explicitly state which failures are supported:

- Request validation failure or caller timeout.
- `IOException` when opening, reading, writing, or forcing files.
- Thread interruption or process kill.
- JVM crash before or after the commit point.
- Host reboot on verified storage.
- Complete volume loss, requiring restore from backup.

The lab version guarantees: when the API returns a success ACK, the transaction's WAL frame has been fully written and successfully forced under the contract of supported local persistent storage. After a process crash, recovery must preserve all acknowledged transactions. Volume loss is handled via backups outside the failure domain, with the RPO/RTO targets above.

Do not claim that Java `force` guarantees durability on all network filesystems or cloud volumes. If the environment does not meet the contract, the service must refuse to start in mandatory durability mode or explicitly surface a degraded mode according to policy.

## 5. Scope Lock and Exclusions for the Initial Version

The initial version has a single store, a single writer process, multiple threads, size-bounded JSON records, and rebuildable indexes. It does not support distributed multi-writer setups, atomic multi-profile transactions, full-text search, arbitrary attachments, or direct file editing by external tools.

Every profile change is a single-record transaction. If atomic multi-profile updates are needed later, the WAL frame must be extended into a transaction containing multiple operations and a commit marker, and recovery must be defined for multi-record transactions.

## 6. Data Model

A reference profile may include:

~~~json
{
  "id": "c1d3f7b2-7f1c-4f6d-ae9b-9b12f7f3a100",
  "revision": 4,
  "status": "ACTIVE",
  "displayName": "Warehouse A Temperature Sensor",
  "groupCode": "WAREHOUSE-A",
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-09T03:30:00Z",
  "attributes": {
    "serialNumber": "TH-2048",
    "location": "Zone-A"
  }
}
~~~

Data rules:

- ID is a service-generated UUID; never derive paths directly from arbitrary input.
- Revision starts at 1 and increments by exactly one on each successful update.
- Status belongs to a defined enum.
- `createdAt` is immutable after creation.
- `updatedAt` is updated according to the application's clock policy.
- `attributes` has a defined schema, field count limit, and size limit.
- Delete writes a tombstone with a new revision so replay and audit do not confuse a deleted record with one that never existed.

## 7. API and Update Semantics

A minimal API:

| Operation | Input | Outcome |
|---|---|---|
| create | requestId, new profile | ID, revision 1, commit sequence |
| get | profileId | current profile or not found |
| update | requestId, profileId, expectedRevision, patch | new revision or conflict |
| delete | requestId, profileId, expectedRevision | new tombstone revision |
| findByStatus | status, page token | list of IDs/profiles |
| getOperation | requestId | committed result if prior request outcome was unknown |

Update must check `expectedRevision` inside the writer critical section. If the current revision differs from `expectedRevision`, return conflict and do not append a transaction. This prevents lost updates when two callers edit the same profile concurrently.

Request ID serves as the idempotency key. If a caller times out after a transaction commits but before receiving the ACK, retrying with the same request ID must return the prior result instead of creating a second revision.

## 8. Overall Architecture

~~~text
HTTP / Application API
        |
        v
Validation and Domain Service
        |
        v
Repository / Transaction Coordinator
        |
        +---- In-process writer lock
        |
        +---- Inter-process FileLock
        |
        v
Append-only WAL  <---- authoritative committed history
        |
        +---- In-memory current-state index
        |
        +---- Rebuildable secondary indexes
        |
        +---- Snapshot / backup pipeline
~~~

The WAL is the authoritative commit source. Indexes and in-memory state are derived state. A snapshot is a verified checkpoint; when old WAL segments are safely retired, the snapshot becomes the recovery base for its sequence, and newer WAL segments continue the history. If an index is corrupted, the service rebuilds it from a valid snapshot and the WAL.

## 9. Directory Structure

The root is supplied by application configuration and verified at startup:

~~~text
profile-store/
  store.meta
  locks/
    writer.lock
  wal/
    segment-0000000000000001.log
    segment-0000000000004096.log
  snapshots/
    snapshot-0000000000004000.bin
  index/
    status-index.cache
  tmp/
  quarantine/
~~~

Purpose:

- `store.meta`: store UUID, format version, and initialization metadata.
- `writer.lock`: stable lock file, never deleted or replaced while the service is running.
- `wal`: append-only segments; closed segments are immutable.
- `snapshots`: state checkpoints at a specific sequence.
- `index`: cache that can be deleted and rebuilt.
- `tmp`: temporary files on the same filesystem as the target for atomic moves.
- `quarantine`: suspect artifacts retained for investigation.

Complete backups must be stored on separate storage or in another failure domain. Do not treat a `backup-staging` directory on the same volume as an independent backup.

## 10. Root Configuration and Startup

The application reads the root configuration only at the composition root. Resolve relative paths from a known config directory, convert to an absolute normalized path, create directories if policy permits, obtain the real path, and verify permissions.

Do not use the working directory as a production fallback. If the volume is unmounted or the root is inaccessible, fail startup instead of silently creating an empty store in a different location.

After verification, construct an immutable `StorageLayout` and inject it into the repository, WAL manager, snapshot manager, and backup service. Do not let individual components read environment variables on their own.

## 11. WAL Frame Format

Each change is encoded as a structured frame:

| Field | Size | Meaning |
|---|---:|---|
| Magic | 4 bytes | Identifies file format |
| Format version | 2 bytes | Encoding version |
| Record type | 1 byte | 1=CREATE, 2=UPDATE, 3=TOMBSTONE |
| Flags | 1 byte | Reserved for format options |
| Frame length | 4 bytes | Total frame size, including checksum |
| Sequence | 8 bytes | Monotonically increasing commit order |
| Request ID | 16 bytes | Idempotency key |
| Profile ID | 16 bytes | Profile UUID |
| Revision | 8 bytes | Profile revision |
| Payload length | 4 bytes | Number of payload bytes |
| Payload | N bytes | UTF-8 JSON, up to 256 KiB |
| SHA-256 | 32 bytes | Checksum over header and payload |

Integers use big-endian byte order. Frame length must equal header + payload + checksum. Readers must validate bounds before allocating buffers. Checksums detect byte corruption; they do not authenticate against an attacker who can modify both the file and the checksum.

## 12. Record Framing and Checksums

Readers must read the full header, verify magic/version/length, and then read the payload and checksum. Never assume a single `FileChannel.read` fills the buffer. If EOF occurs in the middle of the header or payload, the final frame is truncated.

Classification:

- EOF before the first byte of a new frame: normal end of segment.
- EOF mid-header/payload/checksum: incomplete tail.
- Full-length frame with bad checksum: corruption.
- Unsupported version or length exceeding bounds: format error, never skip silently.

Only the final incomplete tail of the active segment may be truncated according to recovery policy after acquiring the exclusive writer lock. A bad checksum on a full-length frame or an error in the middle of a segment must halt and trigger quarantine/investigation, never truncate silently to mask corruption.

## 13. Frame Encoding Example

The following example illustrates binary header and checksum encoding. The method takes an already serialized, validated, and size-bounded payload:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

static final int MAGIC = 0x50524631;
static final short FORMAT_VERSION = 1;
static final int HEADER_BYTES = 64;
static final int CHECKSUM_BYTES = 32;
static final int MAX_PAYLOAD_BYTES = 256 * 1024;

static byte[] encodeFrame(
        byte recordType,
        long sequence,
        UUID requestId,
        UUID profileId,
        long revision,
        byte[] payload) throws IOException {

    if (requestId == null || profileId == null || payload == null
            || recordType < 1 || recordType > 3
            || sequence <= 0 || revision <= 0
            || payload.length > MAX_PAYLOAD_BYTES) {
        throw new IOException("Invalid frame metadata or payload");
    }

    int frameLength;
    try {
        frameLength = Math.addExact(
                Math.addExact(HEADER_BYTES, payload.length),
                CHECKSUM_BYTES);
    } catch (ArithmeticException exception) {
        throw new IOException("Frame length overflow", exception);
    }

    ByteBuffer frame = ByteBuffer.allocate(frameLength)
            .order(ByteOrder.BIG_ENDIAN);
    frame.putInt(MAGIC);
    frame.putShort(FORMAT_VERSION);
    frame.put(recordType);
    frame.put((byte) 0);
    frame.putInt(frameLength);
    frame.putLong(sequence);
    frame.putLong(requestId.getMostSignificantBits());
    frame.putLong(requestId.getLeastSignificantBits());
    frame.putLong(profileId.getMostSignificantBits());
    frame.putLong(profileId.getLeastSignificantBits());
    frame.putLong(revision);
    frame.putInt(payload.length);
    frame.put(payload);

    byte[] covered = new byte[frame.position()];
    System.arraycopy(frame.array(), 0, covered, 0, covered.length);
    try {
        byte[] checksum = MessageDigest.getInstance("SHA-256")
                .digest(covered);
        frame.put(checksum);
    } catch (NoSuchAlgorithmException exception) {
        throw new IllegalStateException("JDK missing SHA-256", exception);
    }
    return frame.array();
}
~~~

The header in this example is 64 bytes. A production codec needs a symmetric decoder that validates minimum/maximum `frameLength`, `payloadLength`, sequence continuity, record type, and checksum before constructing domain objects.

## 14. Append and Commit Protocol

For a single-profile transaction:

1. Validate the request and serialize the payload.
2. Acquire the in-process writer lock.
3. Acquire the inter-process `FileLock`.
4. Check the idempotency key and `expectedRevision`.
5. Allocate the next sequence.
6. Encode the frame.
7. Append the frame to the active WAL using a write loop.
8. Call `force(true)` on the WAL according to the durability policy.
9. Apply the change to the in-memory index only after `force` succeeds.
10. Return ACK along with the sequence and revision.

A complete frame with a valid checksum present in the WAL constitutes a committed record under this protocol. Successful `force` is a prerequisite for returning ACK. If `force` throws `IOException`, the outcome may be indeterminate: the frame may have been saved partially or completely. The service does not ACK, transitions the writer into a recovery-required state, and requires retrying with the same request ID after reconciliation.

## 15. Write Loop and Force

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void appendAndForce(
        FileChannel wal,
        byte[] encodedFrame) throws IOException {

    wal.position(wal.size());
    ByteBuffer source = ByteBuffer.wrap(encodedFrame);
    while (source.hasRemaining()) {
        int count = wal.write(source);
        if (count <= 0) {
            throw new IOException("WAL write made no progress");
        }
    }
    wal.force(true);
}
~~~

This method assumes the caller already holds the writer lock and there is only a single writer. `FileChannel.write` may write only part of the buffer, so looping is required. If an error occurs after a partial write, do not guess the offset and keep appending; mark the store as needing recovery.

`force(true)` does not automatically guarantee that the directory entry of a new WAL segment is durable on all platforms. When creating a segment, synchronize both the file and directory metadata using a verified platform durability adapter. Java NIO does not provide a uniformly portable directory fsync.

## 16. Idempotency and Indeterminate Outcomes

Suppose a caller sends request `R`, and the service appends and forces successfully, but the process dies before sending the ACK. The caller does not know whether the transaction committed.

On retry:

- The caller resends the same request ID.
- The service looks up the request ID in the index rebuilt from snapshot/WAL.
- If already committed, it returns the prior result.
- If no commit record exists, it executes a new transaction with that same ID.
- Do not generate a new transaction ID simply because the previous request timed out.

If `force` returns an error, do not conclude that the transaction definitely did not commit. Restart/recover or inspect the WAL under an exclusive lock before handling retries.

## 17. Concurrency Within One JVM and Across Processes

The design uses two layers of locking:

- A `ReentrantLock` or equivalent mutex so threads in the same JVM do not concurrently call `FileChannel.lock` on the same lock file.
- A `FileLock` on `writer.lock` to coordinate processes following the protocol.

The lock file is a stable file; do not delete or atomically replace it while the service is running. `FileLock` is often advisory, so all writers and recovery processes must obey it.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class WriterCoordinator {
    private final ReentrantLock localLock = new ReentrantLock();
    private final Path lockPath;

    WriterCoordinator(Path lockPath) {
        this.lockPath = lockPath;
    }

    void executeLocked(IoAction action) throws IOException {
        localLock.lock();
        try (FileChannel lockChannel = FileChannel.open(
                     lockPath,
                     StandardOpenOption.CREATE,
                     StandardOpenOption.WRITE);
             FileLock ignored = lockChannel.lock()) {
            action.run();
        } finally {
            localLock.unlock();
        }
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
~~~

This example illustrates lock scope; production code needs a single coordinator singleton per normalized lock path within the same JVM. If each repository creates its own `ReentrantLock`, threads can still contend on the same `FileLock` and hit `OverlappingFileLockException`. Every operation that modifies the WAL, performs recovery, rotates segments, or compacts must go through the coordinator. Verify lock semantics on the target filesystem. Do not treat `FileLock` as a fenced distributed lock across arbitrary network filesystems.

## 18. Optimistic Concurrency via Revision

Suppose two callers both read revision 7. Caller A updates first, producing revision 8. Caller B then sends `expectedRevision=7`.

The writer must read the current revision under the writer lock. If it is no longer 7, return conflict; do not append B's record. Never check the revision before acquiring the lock and reuse the stale result afterward, because another writer could commit between the two steps.

Revision protects updates to a single profile. Store-wide sequence establishes WAL ordering. These two values serve different roles.

## 19. Rebuildable Indexes

When replaying the WAL, the service builds:

- A map from profile ID to current state.
- A map from request ID to transaction result for idempotent retries.
- A map from status to set of profile IDs.
- The last applied sequence.

Indexes are derived state. If an index cache fails checksum or format checks, discard the cache and rebuild from snapshot/WAL. Never treat an index file as proof of commit.

At 250,000 profiles, benchmark the memory footprint of in-memory indexes. If indexes grow too large, use index segments or a B-tree file with its own protocol; do not expand ad hoc before measuring.

## 20. Snapshots and Checkpoints

A snapshot stores the current state at sequence `S`. To create one:

1. Acquire the writer coordinator (in-JVM lock and `FileLock`), then capture an immutable view along with sequence `S`.
2. Write the snapshot to a temp file inside the `snapshots` directory.
3. Write the full header, store UUID, format version, `S`, record count, and checksum.
4. `force` the snapshot file.
5. Atomically move to a unique snapshot name containing `S`.
6. Synchronize directory metadata according to the platform contract if needed.
7. Verify the snapshot by reading it back.
8. Only then consider retiring WAL segments covered by the snapshot.

If snapshotting fails, the WAL remains the recovery source. Do not delete old WAL segments merely because a snapshot file appeared; verify the snapshot and its dependencies first.

## 21. WAL Rotation and Compaction

Close a segment when it reaches a threshold, such as 64 MiB or a time limit. Before switching to a new segment:

- `force` the current segment.
- Close the segment and record its sequence range.
- Create the new segment with an explicit starting sequence.
- `force` the file and directory metadata via the platform adapter.
- Only then allow the writer to append to the new segment.

Compaction creates a new snapshot and retires only segments whose sequence ranges are covered by that snapshot. If directory entry durability is unverified, retain the WAL or backup copies until safe evidence exists. Never delete segments based solely on filename or `mtime`.

## 22. Startup Recovery

Recovery runs before accepting writes:

1. Acquire the exclusive writer lock.
2. Read and verify `store.meta`, store UUID, and format version.
3. Select the newest snapshot with a valid checksum.
4. Load snapshot state and sequence `S`.
5. Scan WAL segments in order.
6. Skip frames already covered by the snapshot.
7. Validate framing, checksum, sequence, and request ID.
8. Apply valid frames after `S`.
9. Distinguish an incomplete tail from corruption.
10. Truncate an incomplete tail at the end of the active segment per policy.
11. Rebuild secondary indexes and the idempotency map.
12. Open the writer only after recovery completes.

Recovery must be idempotent: re-running it must not create extra revisions, duplicate records, or new sequences.

## 23. Distinguishing a Truncated Tail from Corruption

A trailing frame missing bytes due to a crash can be identified when `frameLength` exceeds the remaining bytes. After acquiring the exclusive lock and verifying this is the active tail, recovery may truncate back to the last valid offset.

If a frame has full length but an invalid SHA-256, that is corruption, not a normal truncated tail. If a sequence is duplicated, skips unexpectedly, or uses an unknown format version, halt and transition the store into an investigation-needed state. Never silently skip a corrupt record and keep writing.

## 24. Distinct Roles of Snapshot, WAL, and Index

| Artifact | Role | When Corrupted |
|---|---|---|
| WAL | Authoritative commit history | Halt, quarantine, and restore from backup |
| Snapshot | Reduces replay time | Fall back to an older snapshot if corresponding WAL is still retained; otherwise restore from backup |
| Index cache | Speeds up queries | Delete cache and rebuild |
| `store.meta` | Identifies store and format | Fail startup; never auto-initialize a new store |
| `writer.lock` | Coordination | Never replace/delete while a process may be running |

Clearly classifying authoritative versus derived artifacts tells recovery which data may be regenerated.

## 25. Consistent Backups

A backup must contain a snapshot at sequence `S` and the WAL needed after `S` up to high-water mark `H`. A simple lab procedure:

1. Acquire the writer coordinator (in-JVM lock and `FileLock`).
2. `force` the active WAL.
3. Rotate the segment so the just-closed segment becomes immutable.
4. Fix `H` and pin the snapshot along with the segments needed for backup.
5. Open a new segment so the writer can continue.
6. Copy pinned artifacts to staging on the backup destination.
7. Recompute sizes and SHA-256 digests.
8. Write a backup manifest containing store UUID, `S`, `H`, file list, and format version.
9. Verify all dependencies.
10. Publish the `COMPLETE` marker.
11. Release pins after the backup is published or safely aborted.

Do not copy a mutating active WAL without a high-water mark and boundary. A backup without a `COMPLETE` marker or verification does not count as a successful backup.

## 26. Restore and RPO/RTO Targets

Restore:

1. Verify the backup manifest and checksums.
2. Check store UUID, format version, and encryption metadata.
3. Restore into an isolated directory.
4. Load the snapshot at `S`.
5. Replay the WAL up to `H`.
6. Rebuild indexes.
7. Run an integrity scan and verify record counts.
8. Verify recent request IDs and the final sequence.
9. Run a read/write smoke test.
10. Measure elapsed time and determine actual RPO.

The 5-minute RPO target is achievable only if off-machine WAL archiving lags by no more than that limit and backups are verified. The 60-minute RTO must be proven via a restore drill using data close to target scale.

## 27. Security and Integrity

- Restrict root, WAL, snapshot, and backup access strictly to the service identity and administrators.
- Use UUIDs/opaque IDs; never use client-supplied filenames.
- Bound payload size, field counts, and string lengths.
- Never deserialize native Java objects from untrusted data.
- SHA-256 detects byte corruption; use a MAC or digital signature if protection against intentional tampering is required.
- Encrypt backups and sensitive data per policy; manage keys outside the backup.
- Do not log payloads or sensitive information.
- Retain corrupt artifacts in quarantine with restricted access.

## 28. Required Testing

| Category | Scenario | Pass Criteria |
|---|---|---|
| Codec | Empty payload, max size, oversized, bad checksum | Rejects accurately without unbounded allocation |
| I/O | Short read/write, `IOException` after N bytes | Loops properly or transitions writer to recovery |
| Crash | Halt before/after `force`, before/after ACK | Every ACK survives; un-ACKed outcomes reconcile |
| Recovery | Truncated tail, frame corruption, sequence gap | Clear tail policy; corruption is never masked |
| Concurrency | Two updates with the same `expectedRevision` | One commits, one conflicts |
| Idempotency | Retry same request ID after timeout | No duplicate created |
| Lock | Two processes opening writer simultaneously | Only one writer holds the lock |
| Snapshot | Crash while writing temp or after move | Prior snapshot/WAL still recovers |
| Backup | Copy failure, bad checksum, missing WAL | `COMPLETE` is not published |
| Restore | Restore full backup and replay WAL | Records, revisions, and sequence are accurate |
| Deployment | Windows/Linux, target volume | Lock, `force`, and atomic move match contract |
| Security | Path traversal, wrong permissions, symlinks | No access outside root |

Power-loss testing requires an appropriate lab/VM/storage fault environment. Process kills in unit tests do not prove data survives power loss.

## 29. Acceptance Criteria

The lab is considered passed only with evidence showing:

- Create, read, update, tombstone, and find-by-status work properly.
- Revisions prevent lost updates.
- Request IDs prevent duplicates on retry.
- Every acknowledged transaction is present after process crash tests.
- Trailing incomplete tails are handled per policy.
- Frame corruption or sequence gaps halt the store safely.
- Index rebuild produces identical results to pre-crash state.
- Snapshots are verified before retiring WAL segments.
- Backups include a manifest and `COMPLETE` marker.
- Restore drills meet the defined RPO/RTO targets.
- Locks prevent two concurrent writer processes on supported filesystems.
- Metrics record read/write/force/lock wait and recovery duration.
- Deployment inventory documents OS, JVM, filesystem, mount, volume, and durability contract.

## 30. Phased Implementation Roadmap

**Phase 1 — Requirements and domain model**

- Write functional requirements and failure model.
- Lock down Profile schema, ID, revision, status, and payload limits.
- Define API, conflict, and idempotency behavior.

**Phase 2 — Root and format**

- Resolve storage root from configuration.
- Build `StorageLayout` and verify permissions.
- Write codec, frame header, length validation, and checksums.

**Phase 3 — WAL and commit**

- Implement `writeFully` and `readFully`.
- Append frames sequentially.
- `force` before ACK.
- Handle unknown outcomes and idempotency.

**Phase 4 — Concurrency and recovery**

- Add local lock and `FileLock`.
- Scan segments, validate frames, and rebuild state.
- Inject faults at every operation boundary.

**Phase 5 — Indexes and snapshots**

- Build indexes from the WAL.
- Persist checksummed snapshots.
- Rotate WAL segments and define compaction conditions.

**Phase 6 — Backup and operations**

- Pin snapshot/WAL boundaries.
- Copy and verify backups.
- Run restore drills, metrics, alerts, and runbooks.

**Phase 7 — Deployment qualification**

- Test on target filesystem/volume.
- Verify `force`, atomic move, locking, and directory durability.
- Record deployment inventory and sign off acceptance criteria.

## 31. Learner Deliverables

Submit a design package and evidence bundle:

1. Requirements document covering FR, NFR, failure model, and ACK boundary.
2. Directory diagram and lifecycle description for each artifact.
3. WAL frame and snapshot format specification.
4. API contract for create/get/update/delete/find.
5. Description of commit, lock, idempotency, and recovery protocols.
6. Java implementation or prototype for codec, append, `force`, and replay.
7. Test matrix with fault points, inputs, expected states, and actual results.
8. Sample backup manifest and restore drill results.
9. Deployment inventory of the test environment.
10. Runbook for startup, recovery, backup, restore, and handling corruption.

## 32. Design Questions to Defend

1. Why is the WAL the authoritative data source while indexes are only derived state?
2. Where is the commit point, and why must ACK only be sent after `force`?
3. If `force` throws `IOException`, how should the caller retry without creating duplicates?
4. Why are both `ReentrantLock` and `FileLock` needed?
5. What happens if the process crashes after WAL commit but before updating indexes?
6. When is truncating the WAL tail permitted, and when must the store halt for corruption?
7. How is a snapshot verified before deleting old segments?
8. Why must a backup record both sequence `S` and high-water mark `H`?
9. How does the system defend against path traversal and unauthorized file modification?
10. What evidence confirms that production storage meets the durability contract?

## 33. Design Decisions to Record as ADRs

| Decision | Lab Choice | Rationale to Document |
|---|---|---|
| Authoritative source | Append-only WAL | Provides commit order and replay |
| Serialization | UTF-8 JSON inside binary frame | Easy payload inspection, clear framing |
| Integrity | SHA-256 over header + payload | Detects byte corruption |
| Concurrency | Single writer process, multiple reader threads | Bounded coordination |
| Update conflict | Expected revision | Prevents lost updates |
| Retry | Durable request ID in WAL | Handles lost ACKs |
| Indexes | Derived/rebuildable | Not a commit source |
| Snapshot | Checkpoint at sequence | Reduces recovery time |
| Backup | Snapshot + WAL range | Restores up to high-water mark |
| Multi-host | Unsupported by default | `FileLock` is not a distributed lock |

If any choice changes, update the failure model, format, tests, and runbook accordingly.

## 34. Design Pitfalls to Avoid

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Overwriting one file per profile directly without a protocol | Crash can leave a partial file | Use WAL and an explicit commit point |
| ACK immediately after write | Data may not be durable | `force` per contract before ACK |
| Index as sole source of truth | Index corruption loses state | Rebuild from WAL/snapshot |
| Treating `IOException` as definitely uncommitted | Retries create duplicates | Unknown outcome + idempotency |
| Using only in-JVM `synchronized` | Does not coordinate other processes | `FileLock` or coordinator |
| Truncating any frame with a bad checksum | Masks mid-log corruption | Handle only incomplete tails per policy |
| Deleting WAL as soon as a snapshot appears | Snapshot might not be durable/restorable | Verify snapshot and directory semantics |
| Backing up active log without boundaries | Backup may miss or include inconsistent transactions | Rotate/pin and record high-water mark |
| Storing client paths directly | Path traversal | Opaque IDs resolved under root |
| Testing only on dev machine | Does not prove production storage | Qualification on target volume |

## 35. Final Self-Assessment

Score each criterion using three states: not done, done without evidence, or verified:

- [ ] Requirements and failure model are testable.
- [ ] Commit point and ACK boundary are accurately specified.
- [ ] WAL frames have length bounds, versioning, and checksums.
- [ ] Partial reads/writes are handled.
- [ ] Concurrency and idempotency are verified.
- [ ] Recovery distinguishes tail truncation from corruption.
- [ ] Indexes are rebuildable.
- [ ] Snapshot/compaction never removes recovery sources prematurely.
- [ ] Backups are verified and test-restored.
- [ ] Root, permissions, and paths are protected.
- [ ] Durability is tested on target infrastructure.
- [ ] RPO/RTO and runbooks have supporting evidence.

A file-based profile store is trustworthy only when storage requirements translate into a protocol with an explicit commit point, inspectable formats, rule-based recovery, and reproducible tests. The WAL provides the commit history; snapshots and indexes accelerate access; backups protect against volume loss; locks prevent conflicting writers; and deployment qualification confirms that Java's guarantees are actually honored by the underlying storage. Complete the lab with post-crash and restore evidence, not merely passing CRUD API calls.
