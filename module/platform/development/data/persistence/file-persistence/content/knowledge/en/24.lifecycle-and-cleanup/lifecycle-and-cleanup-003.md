# Marking Logical Deletes Before Physical Reclamation

In file-based storage systems, deleting a record and reclaiming that record's bytes are two separate tasks. When a user deletes an account, the application must stop displaying it and disallow updates immediately at a well-defined commit point. Yet the old bytes may still reside in journals, snapshots, indexes, backups, or segments currently in use by readers. Deleting the file holding the data immediately could corrupt an unfinished transaction, break active readers, or cause old data to reappear after recovery.

A safe design typically marks a logical delete first. The system writes a tombstone or deleted state to the source of truth, commits the change, and all readers honor the new state. Afterward, a cleanup process checks retention, snapshots, backups, replicas, and reader leases to decide when the data is no longer needed. Only after passing those checks does the system physically reclaim space via compaction, file deletion, or old segment cleanup.

This article explains the deletion lifecycle from business request to byte reclamation in Java file persistence. The focus is on tombstones, safe watermarks, reader pins/leases/epochs, crash-recoverable cleanup, and the limits of deleting files on a filesystem.

## 1. Distinguishing Logical Deletion and Physical Reclamation

**Logical delete** changes the state visible to the application. Once the delete transaction commits, normal queries treat the record as nonexistent or deleted. Old data may still remain in files.

**Physical reclamation** frees the storage space occupied by old data. This may require merging/compaction to omit old records from a new segment, and then deleting the old segment once no readers remain.

The two operations complete at different times:

~~~text
User requests deletion
        |
        v
Write tombstone / deleted state
        |
        v
Commit transaction
        |
        v
Record disappears from new read views
        |
        |  Retention, snapshots, backups,
        |  replicas, and reader leases checked
        v
Eligible for reclamation
        |
        v
Compaction / unlink file / cleanup
        |
        v
No online data copies left to retain
~~~

Deletion APIs should usually return success once the logical delete state has committed according to the durability contract. They should not wait for all old bytes to vanish from every backup or storage device before returning the business result; that belongs to a separate retention/cleanup workflow.

### 1.1. Why not delete the file immediately upon request?

A single file can simultaneously contain:

- Active records of many entities.
- Older versions needed by snapshot readers.
- Committed journal events not yet checkpointed.
- Index pages referencing offsets in the file.
- Data belonging to a multi-record transaction.
- Bytes being read by another process via `FileChannel` or memory mapping.

Deleting or truncating the file immediately can cause active readers to lose data, leave indexes pointing to invalid offsets, or prevent recovery from reconstructing committed state. Therefore, logical deletion must be published via the storage protocol; cleanup only removes bytes proven no longer needed.

### 1.2. Lifecycle states

A lifecycle can be modeled as follows:

| State | Meaning | Visible in normal queries? |
|---|---|---|
| LIVE | Record is active. | Yes. |
| TOMBSTONED | Logical delete committed. | No. |
| RETAINED | Logically deleted but still under retention or legal hold. | No. |
| RECLAIMABLE | Past retention with no remaining readers/sources needing the data. | No. |
| RECLAIMING | Cleanup has claimed processing and is creating a new generation/reclaiming files. | No. |
| RECLAIMED | Online copies within cleanup scope have been reclaimed. | No. |

Not every state must be persisted as an explicit record. Some states can be derived from tombstones, manifests, retention policies, and cleanup checkpoints. However, the boundary between business state and cleanup state must remain clear.

## 2. Tombstone: The Deletion Marker Record

In append-only journals or LSM-style storage, old records are not modified in place to delete them. Instead, a tombstone with the key and a newer version/sequence is appended.

Example:

~~~text
PUT customer/42 version=7 payload=...
DELETE customer/42 version=8
~~~

When building a read view, readers compare versions. Tombstone version 8 wins over record version 7, so `customer/42` is treated as deleted. The old record stays in background runs until compaction proves it can be dropped.

### 2.1. Contents of a tombstone

A tombstone may contain:

| Field | Purpose |
|---|---|
| key/entity ID | Identifies the deleted object. |
| delete sequence/version | Ensures the tombstone supersedes prior versions. |
| transaction ID | Supports idempotency and recovery. |
| committed generation | Identifies the storage generation containing the tombstone. |
| deletedAt | Supports time-based retention if policy uses time. |
| reason/category | Business or audit classification if permitted for storage. |
| policy/retention class | Specifies retention duration or handling group. |

Do not use host timestamps for version ordering. Sequences/versions must be assigned by the commit protocol. Timestamps can serve retention or auditing, provided time sources and clock skew rules are explicit when multiple processes participate.

### 2.2. Tombstones must be committed transactionally

A delete operation may need to:

1. Check permissions and deletion conditions.
2. Check current version to avoid deleting a newer version by mistake.
3. Write the tombstone with transaction ID and sequence.
4. Write the commit marker per the journal format.
5. Force per the durability policy.
6. Update read views/indexes so new queries do not return the record.
7. Return success only after commit.

If a tombstone was written without the transaction committing, recovery must apply journal rules to discard the incomplete transaction. Never treat any arbitrary `DELETE` bytes in a file as a committed delete.

### 2.3. Deletion must be idempotent

Callers may retry after timeouts without knowing whether the previous delete committed. Use a stable transaction ID or idempotency key so retries do not create independent delete operations.

Behavior when deleting an already tombstoned key must be defined: return success idempotently, return an already-deleted status, or return not found. Whichever is chosen, do not generate different sequences or side effects solely because a caller re-sent the same request.

### 2.4. Deleting and recreating the same key

If a key is deleted and later recreated, the new record must have a higher generation/version than the tombstone. Example:

~~~text
PUT customer/42 generation=3 sequence=100
DELETE customer/42 generation=3 sequence=140
PUT customer/42 generation=4 sequence=155
~~~

The sequence 140 tombstone must not mistakenly erase the generation 4 record. Compaction compares versions using the same rule and never uses filenames or mtime to pick the newest version.

## 3. Logical Deletion Must Take Effect Immediately on the Read Path

After commit, all normal queries must treat the record as deleted. If the application only writes a tombstone while lookups still return the old record from a base snapshot, logical deletion is not properly enforced.

Data sources that must coordinate:

- Base snapshots or immutable runs.
- Journal tail.
- Delta indexes and base indexes.
- In-process caches.
- Caches in other processes, if any.
- Read replicas or background workers.

### 3.1. Lookups must prioritize the newest version

With base + delta:

1. Find the latest tombstone/update in delta for the key.
2. If a version newer than base exists, use that delta.
3. If the latest delta is a tombstone, return not found/deleted.
4. If no delta exists, read base.

Do not stop lookup at the first LIVE record if a newer tombstone could exist in another source.

### 3.2. Cache invalidation

Caches must be aware of delete sequences or generations. On tombstone commit:

- Evict or replace the cache entry with a tombstone/version marker.
- Reject cache entries with versions lower than the tombstone.
- Send invalidations to other processes via the defined mechanism.
- Use TTL as an additional safeguard, not a replacement for the commit/version protocol.

If another process is temporarily disconnected, it must not continue serving stale data when read-after-delete is required. Require reading fresh manifests/versions, use bounded leases, or reject requests when freshness cannot be verified.

### 3.3. Indexes are not the source of truth

Indexes may still hold entries pointing to tombstoned records. Lookups must verify state/version against the authoritative data source. Compaction or index rebuilds will drop those entries later. If an index is derived data, it can be rebuilt; never delete journal/snapshot sources just because the index dropped an entry.

## 4. When Is a Tombstone Eligible for Reclamation?

A tombstone is proof that an older record was deleted. If a tombstone is removed while an older run still holds a LIVE record, that record can reappear after a merge or index rebuild.

Therefore, cleanup must determine a **safe reclamation point**: a watermark past which all remaining valid read views and sources have moved. In MVCC systems, snapshot readers may still need earlier versions; in systems with backups/replicas, those copies may need tombstones longer.

### 4.1. Conditions to check

Before dropping a tombstone or old version, verify:

- Every online run/base file that could hold an earlier version has been compacted or removed from the current manifest.
- No reader holds a pin on an older generation/sequence needing that version.
- No active snapshot transaction has a read timestamp earlier than the delete sequence.
- Replicas/consumers have received the tombstone or passed the replication watermark.
- Backup/restore policies still retain sufficient data to avoid resurrecting deleted records.
- No legal hold, retention policy, or audit requirement mandates retaining the content.
- No open transaction can commit an older write under conflict rules.

Do not collapse all conditions into a fixed time interval if the system has long-lived readers or multi-generation backups. Time is only one signal; watermarks and leases prove consumers have moved past a data point.

### 4.2. Safe watermark

Suppose storage has a globally increasing sequence. A low watermark can be defined as:

\[
W_{safe} = \min(W_{reader}, W_{snapshot}, W_{replica}, W_{backup})
\]

Here each component is the lowest sequence still potentially needed to serve a valid read view or restore. Drop versions older than the watermark only per defined inclusive/exclusive rules. This formula applies directly only when all watermarks share the same sequence domain; backups lacking compatible sequences must be handled via a separate restore horizon or deletion ledger. Exact calculation depends on snapshot, replication, and backup semantics; never use unverified values or ignore offline consumers that still hold restore privileges.

In systems without a single shared sequence, use separate generations/epochs and define corresponding ordering rules. Never compare sequences across two independent partitions if they do not share an ordering domain.

### 4.3. Time-based retention vs. watermark-based retention

Time-based retention might require keeping tombstones for at least 30 days. Yet if a reader pins a 45-day-old snapshot, 30 days passing is still unsafe for removing old versions. Conversely, even after all readers and replicas pass the watermark, policy may still require keeping tombstones longer for backups or audits.

Practice usually combines:

- Minimum retention duration: no cleanup before policy allows.
- Watermark: all relevant consumers have moved past the old version.
- Legal/operational holds: no cleanup while a hold exists.
- Backup horizon: valid restore points may still need tombstones or deletion metadata.

## 5. Reader Pins, Leases, and Epochs

Cleanup cannot delete files merely because the current manifest now points to a new generation. Old readers may still be reading old files.

### 5.1. Generation pinning

When opening storage, a reader reads the manifest once and pins the referenced generation. Throughout its lifetime, the reader uses only files of that generation. When done, it releases the pin.

~~~text
Reader A ---- pin generation 10 ---------------- release
Writer    -------- publish generation 11 ----------------
Reader B                    pin generation 11 ---- release
Cleanup                         wait for A to release
                                 before deleting gen 10
~~~

While Reader A runs on generation 10, it continues seeing a consistent read view of generation 10. Reader B, opening after publish, uses generation 11. Cleanup waits for A to finish before deleting files exclusive to generation 10.

### 5.2. Reference counts within a single JVM

In-process reference counting is simple but suffices only when all readers share one JVM and process crashes release all readers automatically. With multiple processes, each process must register pins through an inter-process mechanism.

Never store a reference count in a Java variable and use it to make system-wide file deletion decisions.

### 5.3. Leases with heartbeats

A lease indicates a process is using a generation until an expiry timestamp. The process renews the lease periodically. Cleanup treats an expired lease as stale only with rules covering dead processes, clock skew, and long pauses.

Leases can encounter:

- Processes paused long due to GC or host sleep, resuming after expiry.
- Delayed heartbeats from disk/network congestion.
- Clock skew between two processes.
- Non-atomic lease file updates.

To prevent cleanup from deleting files while an old process resumes running, fencing tokens/epochs are needed. Once a lease expires and a generation is revoked, the old process must be blocked from access or required to verify its token before impactful operations.

### 5.4. Epoch-based reclamation

Each reader registers the epoch/generation it uses. Cleanup publishes a new epoch and waits for all readers from the old epoch to leave the read region. Once no old readers remain, files exclusive to that epoch can be reclaimed.

Epochs work well when many readers exist and per-record reference counts are undesirable. Still, there must be a way to detect dead processes and safely clear stale registrations.

### 5.5. Memory mapping extends lifetime

A `MappedByteBuffer` can continue referencing a mapped region after its `FileChannel` is closed. Closing the channel does not prove the mapping has unmapped. With legacy mappings, cleanup must account for buffer/JVM lifetimes and filesystem behavior; on Windows, mapped files may fail to delete or replace.

When deterministic lifetime is needed on JDKs supporting the Foreign Function & Memory API, a `MemorySegment` bound to an `Arena` enables scoped unmapping. Even so, a reader lease/generation protocol remains necessary so files still used by other processes are not reclaimed.

## 6. Record Deletion and File Deletion Are Two Different Levels

A tombstoned record may sit in a segment shared with thousands of other records. You cannot call `Files.deleteIfExists` on a single record inside a file. You must write a new segment containing only surviving records, publish a new manifest, and then delete the old segment.

### 6.1. Record-level reclamation

With append-only files:

1. Read the segment and related deltas.
2. Drop tombstoned records if past the safe watermark.
3. Retain latest LIVE records and still-needed historical versions.
4. Write the new output segment.
5. Build the corresponding index.
6. Verify checksums, key ranges, sequences, and record counts.
7. Publish the new manifest.
8. Wait for old readers to exit the old generation.
9. Delete the old segment.

This is filtering compaction. Logical deletion does not free bytes directly; it enables compaction to drop old bytes safely.

### 6.2. File-level reclamation

A file can be deleted when:

- No current manifest references it.
- No valid manifest/restore workflow needs it.
- No reader lease or mapping is using it.
- No compaction/backup job is reading it.
- Retention and legal holds allow it.
- Cleanup has recorded the decision and can recover after a crash.

Do not rely solely on filenames or file age. An old file may still be the only piece of a valid backup.

### 6.3. Directory-level cleanup

Old generation directories should only be deleted after all child files are confirmed unreferenced. Use manifests/catalogs to determine contents; never scan and delete every directory containing `old`, `temp`, or `backup` in its name.

Unreferenced temporary files may be crash orphans, but distinguish:

- Incomplete temporary files.
- Complete outputs not yet published.
- Published files whose old pointers were not cleaned up.
- Files referenced by a backup catalog or restore point.

Orphan cleanup must check both manifests and journals/commit markers before deleting.

## 7. Two-Phase Cleanup Process

A cleanup worker can use two phases: mark candidates, then reclaim.

### Phase 1: Mark candidate

1. Select generations/segments no longer referenced by the active manifest.
2. Check retention, backups, replicas, and legal holds.
3. Check reader leases/epochs.
4. Record a cleanup intent containing candidate ID, generation, file list, and policy version.
5. Commit the intent so cleanup can resume after restarts.

### Phase 2: Reclaim

1. Verify the intent is still valid and the candidate has not been re-pinned.
2. Re-check the manifest/current generation before deleting.
3. Delete files per the list recorded in the intent.
4. Record per-file results or checkpoints for idempotent retries.
5. Verify files no longer exist per filesystem rules.
6. Mark the intent complete and update space accounting.

~~~text
Candidate discovered
        |
        v
Retention / backup / lease checks
        |
        +---- not safe yet ----> Defer + retry later
        |
        v
Commit cleanup intent
        |
        v
Revalidate generation and references
        |
        v
Delete candidate files
        |
        v
Verify + mark reclaimed
~~~

Separating intent from deletion makes cleanup resumable. If the process crashes halfway through deleting the list, the next run checks each file: missing files are treated as complete; remaining files are retried if the intent is still valid.

### 7.1. Intent must not jump ahead of commit points

Cleanup intent does not alter the read view. Only once a manifest/generation commit has removed files from the active source and all retention/reader conditions pass may an intent authorize deletion. If an intent is written before the manifest switches generations, recovery could confuse active files as deleted.

### 7.2. Revalidation right before deletion

Between marking a candidate and reclaiming, state can change: a restore job starts, a new reader pins an old generation, or a retention hold is placed. Revalidate before each delete batch or use a lock/epoch protocol held valid across cleanup.

If a file becomes referenced again by a new manifest, cancel the intent or return the candidate to retained state. Never delete blindly from an old list despite new references.

## 8. Java: Writing a Tombstone and Publishing Delete

The following conceptual example illustrates a storage API. The journal itself handles frame encoding, checksums, sequences, and commit markers. `appendAndForce` returns only after the delete transaction commits durably under the durability contract.

~~~java
import java.io.IOException;

final class DeleteCommand {
    final String key;
    final long expectedVersion;
    final String transactionId;

    DeleteCommand(String key, long expectedVersion,
                  String transactionId) {
        this.key = key;
        this.expectedVersion = expectedVersion;
        this.transactionId = transactionId;
    }
}

final class Tombstone {
    final String key;
    final long deleteSequence;
    final String transactionId;
    final long deletedAtEpochMillis;

    Tombstone(String key, long deleteSequence,
              String transactionId, long deletedAtEpochMillis) {
        this.key = key;
        this.deleteSequence = deleteSequence;
        this.transactionId = transactionId;
        this.deletedAtEpochMillis = deletedAtEpochMillis;
    }
}

interface DeleteStore {
    long currentVersion(String key) throws IOException;
    Tombstone committedTombstone(String transactionId) throws IOException;
    long nextSequence() throws IOException;
    void appendAndForce(Tombstone tombstone) throws IOException;
    void publishDeleteToReadView(Tombstone tombstone) throws IOException;
}

static Tombstone delete(DeleteStore store, DeleteCommand command)
        throws IOException {
    Tombstone previous = store.committedTombstone(command.transactionId);
    if (previous != null) {
        return previous;
    }

    long current = store.currentVersion(command.key);
    if (current != command.expectedVersion) {
        throw new IOException("Version conflict");
    }

    long sequence = store.nextSequence();
    Tombstone tombstone = new Tombstone(
            command.key,
            sequence,
            command.transactionId,
            System.currentTimeMillis());

    store.appendAndForce(tombstone);
    store.publishDeleteToReadView(tombstone);
    return tombstone;
}
~~~

This is an interface sketch, not a full transaction implementation. Sequence allocation, `expectedVersion` checking, and tombstone appending must execute within the same critical section / transaction protocol so no other writer updates the record between check and commit. `committedTombstone` returns the already-committed tombstone for a prior transaction ID, enabling retries to return the same result without generating a new sequence.

If `publishDeleteToReadView` updates derived caches/indexes and the process crashes after `appendAndForce`, recovery must rebuild the read view from the journal before serving requests. Do not report deletion failure and let a retry create a non-idempotent new transaction.

## 9. Java: Validating and Deleting Files Under the Storage Root

Cleanup typically obtains relative paths from manifests. Never concatenate arbitrary strings from user requests into file paths. Normalize paths, reject absolute paths and traversal, verify the real parent sits under the storage root, and then delete the exact candidate file.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveCandidate(Path storageRoot, String relativeName)
        throws IOException {
    Path root = storageRoot.toRealPath();
    Path relative = Path.of(relativeName);

    if (relative.isAbsolute()) {
        throw new IOException("Absolute cleanup path is forbidden");
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new IOException("Cleanup path escapes storage root");
    }

    Path parent = candidate.getParent();
    if (parent == null) {
        throw new IOException("Candidate has no parent");
    }

    Path realParent = parent.toRealPath();
    if (!realParent.startsWith(root)) {
        throw new IOException("Candidate parent escapes storage root");
    }

    return candidate;
}

static boolean deleteCandidate(Path storageRoot, String relativeName)
        throws IOException {
    Path candidate = resolveCandidate(storageRoot, relativeName);

    // Do not follow symlinks: if candidate is a symlink, delete the link itself.
    if (Files.isSymbolicLink(candidate)) {
        return Files.deleteIfExists(candidate);
    }

    if (Files.isDirectory(candidate, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Directory requires a separate cleanup policy");
    }

    return Files.deleteIfExists(candidate);
}
~~~

This example must be called within a cleanup protocol that has already verified manifests/leases. Path validation does not prove a file is lifecycle-eligible for deletion. In environments where other processes can concurrently modify directories, appropriate locks/permissions are required to prevent TOCTOU between parent checks and deletion. The storage root should be protected so only storage components can create or replace entries.

### 9.1. Symlinks and path traversal

Never pass client-supplied paths directly to `Files.delete`. A value like `../../important-file` can escape the storage root. Symlinks inside the storage root can also point outside. Simply calling `normalize()` and `startsWith()` is insufficient if a parent directory can be swapped for a symlink between check and delete.

Countermeasures:

- Manifests store storage-generated relative paths.
- Reject absolute paths and traversal segments.
- Verify the real path of parents.
- Do not follow symbolic links during directory tree cleanup.
- Restrict write permissions on the storage root.
- Use `SecureDirectoryStream` when supported by the provider for race-safe relative operations against concurrent directory modifications.
- Revalidate candidate and generation under the same lock/lease protocol.

### 9.2. Recursive directory deletion

When a generation directory must be deleted, use `walkFileTree`, which by default does not follow symbolic links. Delete files/symlinks in `visitFile` and delete directories after all children are handled. If an error occurs on a file, record the failure and retain the cleanup intent for retry; do not mark the whole generation reclaimed while files remain.

Never run recursive deletion on a path not verified against the storage root or on directories other processes can mutate.

## 10. Deleting a File Does Not Guarantee Bytes Vanish Immediately

File deletion typically removes a directory entry. Filesystems handle open files differently:

- On Unix-like systems, `unlink` can succeed while the file is open; bytes persist until all open file descriptors/mappings close.
- On Windows, delete/replace may fail if handles or mappings are open with incompatible sharing modes.
- With memory mapping, mapped regions can outlive channel closure.
- Filesystem snapshots, copy-on-write, backups, or volume snapshots can retain old blocks.

Thus, `Files.deleteIfExists` returning `true` confirms only that the directory entry was removed per provider semantics; it does not prove all physical copies were overwritten or blocks removed from every snapshot.

### 10.1. Never truncate files still in use by readers

Truncating a file to free space can cause active readers to read short data or mappings to access beyond EOF. Use immutable generations: publish a new generation, wait for old readers to release, then delete the old file.

### 10.2. Delete failures need controlled retries

`AccessDenied`, sharing violations, or file-in-use errors can be transient. Cleanup workers should:

- Record pending/retry state and reason.
- Retry with bounded backoff.
- Never busy-spin.
- Distinguish permission/invalid-path errors from transient errors.
- Emit metrics for candidate age and retry count.
- Never mark RECLAIMED before verifying the file no longer exists.

If a file was deleted by a prior run before the cleanup worker crashed prior to updating metadata, the next run seeing `deleteIfExists` return `false` can treat it as complete after confirming the candidate is unreferenced.

## 11. Retention, Backups, Replicas, and Legal Holds

Logical deletion in the online application does not automatically mean immediate deletion from all backups. Separate the policies:

| Scope | Question to answer |
|---|---|
| Online read view | Starting at which commit is the record no longer queried? |
| Snapshot/journal | When are old versions dropped by compaction? |
| Replicas | Which replicas have received the tombstone or passed the delete watermark? |
| Backups | Can unexpired backups restore the old record? |
| Exports/caches | Do copies exist in export files, caches, or staging? |
| Audit | Must deletion event metadata be kept without retaining payload? |
| Legal hold | Is physical reclamation required to pause? |

### 11.1. Backups can resurrect deleted data

Suppose a backup was taken before a tombstone committed. Restoring that backup without replaying post-backup deletion metadata or journals can cause deleted records to reappear.

Restore workflows need one of these measures:

- Restore the backup then replay journals/tombstones up to an appropriate watermark.
- Restore from a catalog maintaining an independent deletion ledger.
- Apply a deletion manifest after checking generation and sequence.
- Prevent an old backup from becoming current if mandatory deletion history is missing.

Do not delete online tombstones merely because a new snapshot compacted if backup retention can still restore an older snapshot unaware of the delete.

### 11.2. Deletion ledger

In some systems, keeping deletion metadata longer than payloads is valuable. A deletion ledger can store policy-compliant key hashes/identifiers, delete sequences, and transaction IDs. It prevents restores/imports from resurrecting deleted data.

The ledger itself is sensitive data: identifiers may still constitute personal data. Keep minimal fields, restrict access, and enforce separate retention. Never assume hashing guarantees anonymity; hashes can be reversed when the ID space is small.

### 11.3. Legal holds and retention policies

Cleanup must check holds before marking RECLAIMABLE. Holds may apply to entities, file generations, or time windows. When a hold is placed, pending cleanup must revalidate and stop before deleting.

If deletion requests conflict with legal holds, business/legal policy must explicitly govern state; cleanup code must not guess. Record audit metadata about cleanup deferral without unnecessarily copying payload.

## 12. Secure Deletion and Filesystem Limits

Removing a directory entry is not equivalent to securely erasing content from media. Overwriting a file multiple times does not guarantee removing old data on SSDs, copy-on-write filesystems, thin provisioning, snapshots, or backups.

Reasons include:

- SSDs use wear leveling and flash translation layers; logical overwrites may write to different physical blocks.
- Filesystems may retain old versions in journals, snapshots, or copy-on-write extents.
- Backups/replicas have independent retention.
- Files may have been copied to temp, exports, or crash dumps.
- Freed blocks may retain data until reused/trimmed.

If secure content erasure is required, define the threat model and storage policy from initial design. One strategy is encrypting data with dedicated data encryption keys per tenant/object/group, then destroying keys via a verified crypto-erasure process. This works only if all ciphertext copies use that key and no key copies remain in backups, logs, caches, or key escrow. Destroying keys does not erase metadata/identifiers stored elsewhere.

Never claim secure erase merely because `Files.deleteIfExists` or zero-overwriting succeeded. Distinguish:

- Logical deletion: records no longer appear in the application.
- Online physical reclamation: online files/segments are no longer managed by storage.
- Cryptographic erasure: keys needed to decrypt ciphertext have been destroyed per policy.
- Media sanitization: device disposal/sanitization following vendor/organizational standards.

## 13. Recovery When Delete or Cleanup Crashes

Each stage must have deterministic recovery outcomes:

| Crash point | Possible remaining state | Recovery method |
|---|---|---|
| Before writing tombstone | Record stays LIVE. | Caller can retry request. |
| After writing tombstone, before commit marker | Transaction commit uncertain. | Journal scanner discards incomplete transaction per framing/commit protocol. |
| After commit, before cache invalidation | Tombstone is already source of truth. | Startup/refresh rebuilds read view and invalidates caches by sequence. |
| After marking candidate, before delete | Intent remains pending. | Revalidate retention/leases then resume or cancel intent. |
| Mid-multi-file deletion | Subset of files deleted. | Idempotent per-file retry; retain intent for remaining files. |
| After delete, before marking RECLAIMED | Files may be gone while metadata lags. | Verify references and absence; complete state transition. |
| After publishing new generation, before old cleanup | Both new and old generations remain on disk. | Use new manifest; clean up old after reader grace period. |
| Cleanup when restore/hold appears | Candidate may no longer be eligible. | Revalidate; abort delete and revert to retained if needed. |

### 13.1. Startup recovery

On startup:

1. Read the current manifest and verify checksum/generation.
2. Replay the journal up to the committed watermark.
3. Restore tombstones and the deletion ledger.
4. Read incomplete cleanup intents.
5. Check which files are referenced by manifests/backups/reader leases.
6. Mark orphans or candidates for handling once storage is ready.

Never run recursive cleanup over the entire storage root before determining the current manifest and recovery state. A file unreferenced by the current manifest may still belong to a backup/restore point.

### 13.2. Cleanup must be idempotent

Every step must be safely repeatable:

- Write intents with stable IDs.
- Delete files using idempotent operations.
- Checkpoint per file or batch.
- Re-check references before proceeding.
- Transition to RECLAIMED only after all conditions finish.

If retries could mistakenly delete a newly created file reusing the same name, filenames must embed generations/unique IDs and manifests must reference exact identity rather than path alone.

## 14. Java: Cleanup Worker with Intent and Retry

The following example illustrates per-candidate processing. The repository persists intents durably and checks references/retention/leases. Deletion is invoked only after the repository confirms the candidate remains safe.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

enum CleanupState {
    PENDING,
    RECLAIMING,
    RECLAIMED,
    DEFERRED
}

final class CleanupCandidate {
    final String id;
    final List<String> relativeFiles;

    CleanupCandidate(String id, List<String> relativeFiles) {
        this.id = id;
        this.relativeFiles = List.copyOf(relativeFiles);
    }
}

interface CleanupRepository {
    boolean stillSafeToReclaim(String candidateId) throws IOException;
    void markReclaiming(String candidateId) throws IOException;
    void markFileDeleted(String candidateId, String relativeFile)
            throws IOException;
    void markReclaimed(String candidateId) throws IOException;
    void defer(String candidateId, String reason) throws IOException;
}

static void reclaim(CleanupCandidate candidate,
                    Path storageRoot,
                    CleanupRepository repository) throws IOException {
    if (!repository.stillSafeToReclaim(candidate.id)) {
        repository.defer(candidate.id, "Retention or reader reference remains");
        return;
    }

    repository.markReclaiming(candidate.id);

    for (String relativeFile : candidate.relativeFiles) {
        // Recheck right before each delete as reference state can change.
        if (!repository.stillSafeToReclaim(candidate.id)) {
            repository.defer(candidate.id, "Candidate became referenced");
            return;
        }

        Path file = resolveCandidate(storageRoot, relativeFile);
        Files.deleteIfExists(file);
        repository.markFileDeleted(candidate.id, relativeFile);
    }

    repository.markReclaimed(candidate.id);
}
~~~

This example assumes candidates contain immutable files with unique identities and the repository enforces a cleanup lock/epoch preventing new references after revalidation. Without such a barrier, check-then-delete still races. A sound protocol locks the generation or marks it retiring so new readers cannot pin the candidate while cleanup runs.

If a delete throws `IOException`, do not transition the candidate to RECLAIMED. Record the error and let the worker retry with backoff. In multi-process systems, intent/state transitions must commit across processes via locks or generation compare-and-set.

## 15. Testing the Delete Lifecycle

Testing must verify more than APIs returning not found. It must prove old bytes are retained long enough, cannot be resurrected, and are eventually reclaimed.

| Scenario | Outcome to verify |
|---|---|
| Delete transaction commit | New read view does not return record. |
| Delete crashes before commit | Record stays LIVE after recovery. |
| Delete crashes after commit | Record remains deleted after recovery. |
| Re-send same idempotency key | Produces no second delete side effect. |
| Delete then recreate same key | New version is not shadowed by old tombstone. |
| Base has old record, delta has tombstone | Lookup returns deleted. |
| Reader pins old generation | Cleanup waits for reader release. |
| Reader lease expires during process pause | Fencing blocks old process from using reclaimed files. |
| Old snapshot/MVCC reader active | Historical version remains retained. |
| Replica has not received tombstone | Cleanup preserves necessary deletion metadata. |
| Old backup restored | Deleted records do not automatically reappear. |
| Legal hold placed before reclaim | Candidate transitions back to deferred/retained. |
| Crash mid-multi-file delete | Retry completes remaining deletions. |
| Open or mapped file | Platform-specific delete failures/lifetimes handled properly. |
| Candidate is symlink/path traversal | Cleanup rejects or safely deletes link alone per policy. |
| Orphan file not in manifest | Cleaned up only after checking backup/restore references. |

### 15.1. Fault injection

Inject simulated crashes at:

- After appending tombstone.
- After commit marker.
- After force.
- After manifest switch.
- After cleanup intent.
- After deleting the first file in a batch.
- After the final delete but before marking RECLAIMED.

After each restart, verify read views, manifests, file references, and cleanup state. Tests must prove no LIVE data is lost and no deleted records resurrect.

### 15.2. Testing on deployment filesystems

Behavior of unlinking open files, renaming, directory durability, and memory mapping varies across OS/filesystems. Run integration tests on production-like environments, especially if the application runs on Windows, network filesystems, or volumes with snapshots.

## 16. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Deleting files immediately on request | Readers/recovery may lose sources. | Commit tombstone first, clean up later. |
| Tombstones only in cache | Restarts can resurrect records. | Persist tombstones to durable source of truth. |
| Lookup stops at first base record | Misses newer tombstones. | Resolve newest version across all sources. |
| Dropping tombstones when compacting one run | Older records in another run may resurrect. | Use safe watermarks and retention horizons. |
| Using TTL alone for cleanup | Readers/backups outliving TTL may need data. | Combine duration, watermarks, leases, and holds. |
| Counting readers in one JVM | Other processes may still use files. | Inter-process leases/epochs. |
| Closing FileChannel and deleting immediately | Mappings may still be alive. | Manage mapping lifetimes and generation pins. |
| Deleting files absent from current manifest | May break backup/restore points. | Check all catalog/retention references. |
| Non-durable cleanup intents | Crashes leave deletion unable to resume. | Commit intents and idempotent checkpoints. |
| Using user-supplied paths for delete | Path traversal or symlink escape. | Manifest-relative paths and storage root checks. |
| Overwriting zeros and claiming secure erase | SSD/COW/backups retain copies. | Distinguish logical delete, reclaim, and sanitization. |

## 17. Checklist for Marking Logical Deletes Before Physical Reclamation

- [ ] Logical deletion and physical reclamation have distinct states/timings.
- [ ] Tombstones are written to the source of truth and committed per durability contract.
- [ ] Deletes carry transaction IDs/idempotency keys and conflict versions.
- [ ] Recreating the same key uses a generation/version newer than the tombstone.
- [ ] All read paths, indexes, and caches honor delete sequences.
- [ ] Safe watermarks exist for readers, snapshots, replicas, and backups.
- [ ] Retention policies, legal holds, and audits are checked before reclaiming.
- [ ] Readers pin generations; cleanup never deletes files in active use.
- [ ] Leases use heartbeats and fencing/epochs to stop revived old processes.
- [ ] Compaction drops old records while retaining needed historical versions.
- [ ] New manifests are verified and committed before deleting source generations.
- [ ] Cleanup intents are durable with idempotent retries after crashes.
- [ ] References are revalidated immediately before deleting each batch/file.
- [ ] Paths come from manifests, never arbitrary client inputs.
- [ ] Symlinks, traversal, and TOCTOU are controlled.
- [ ] Delete failures have backoff, metrics, and pending states.
- [ ] Backups/restores do not resurrect deleted data.
- [ ] `Files.deleteIfExists` is never claimed as secure erase.
- [ ] Fault injection and integration tests run on deployment filesystems.

## Conclusion

Marking logical deletes before physical reclamation allows an application to publish a deleted state at an explicit commit point while preserving old bytes for readers, snapshots, replicas, and backups that still need them. Tombstones must be durable, carry sequences/versions, and take precedence over older versions on every read path. Cleanup may remove tombstones or files only when retention, watermarks, reader leases/epochs, backups, and legal holds all allow it.

In file persistence, reclaiming records generally requires compaction into a new generation; reclaiming files requires manifest commits, waiting for old readers to exit the generation, and then unlinking. Cleanup intents must be durable, idempotent, and resumable after crashes. Finally, removing directory entries does not prove bytes vanished from mappings, snapshots, backups, or hardware. Clearly separate logical deletion, online physical reclamation, and secure erasure to design the data lifecycle properly.
