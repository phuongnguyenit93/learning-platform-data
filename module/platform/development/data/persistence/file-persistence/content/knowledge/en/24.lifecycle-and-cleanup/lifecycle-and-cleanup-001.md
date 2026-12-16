# Distinguishing Active Data, Temporary Data, and Expired Data

In a file-based storage system, not every file has the same role or the same lifetime. A snapshot currently in use by the application must be protected from cleanup. A half-written staging file might need to be kept for recovery or might be leftover debris after a crash. An expired export can be deleted, but only after verifying there are no remaining users, leases, references, or retention requirements.

If deletion decisions rely solely on filenames, directories, or modification times, cleanup can mistakenly delete active data. Conversely, without classification and cleanup, staging, cache, export, and expired data directories will grow without bound. The safe approach is to model the data lifecycle with explicit metadata and states, define state transition conditions, and then execute cleanup through a recoverable process.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable data storage using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, fsync, inter-process locking, integrity verification, crash recovery, backups, and testing to protect data when applications fail. Examples use Java 11 and later.

## Objectives

After this lesson, you will be able to:

- Distinguish active data, temporary data, expired data, and data pending deletion.
- Design metadata describing owner, generation, expiration time, lease, and legal hold.
- Define state transitions from staging to active, expired, quarantined, and deleted.
- Use retention policies per data class instead of a single shared TTL.
- Handle orphan temporary files after a crash without mistakenly deleting live tasks.
- Prevent cleanup from racing with writers, readers, and recovery.
- Use tombstones, quarantine, and atomic moves for controlled deletion.
- Clean directory trees safely while avoiding following symbolic links.
- Separate the lifecycle of live data from the lifecycle of backups/snapshots.
- Monitor storage usage and test cleanup across crash points.

## 1. The Three Main Data Groups

### Active data

Active data is data currently published or referenced by the system as part of the current state. Examples:

- The snapshot pointed to by the `CURRENT` pointer.
- Log segments containing committed records that have not yet been compacted.
- Indexes currently used by readers.
- Data files belonging to a published generation.
- Manifests and metadata required to reopen the data store.

Active data must be protected according to the storage protocol. Cleanup must never delete a file just because it is old, rarely accessed, or appears no longer needed. The reference graph, generation, reader leases, and retention policy must be verified before changing state.

### Temporary data

Temporary data is created during an incomplete task or serves only a time-bounded purpose. Examples:

- Staging files when writing a new snapshot.
- Temporary files used for export or import.
- Caches with a TTL.
- Scratch files of a transformation.
- Unconfirmed downloads.
- Intermediate outputs of a migration.

Temporary data does not equate to worthless data. A staging file can be recovery input if a crash occurs after writing finishes but before publish. A WAL segment or checkpoint might also be placed in a directory named `temporary` and still be recovery-critical data. Classification must be based on actual role, not merely directory name.

### Expired data

Expired data is data that has passed its defined retention deadline or condition. Examples:

- A cache past its TTL.
- An export past its download expiration date.
- An old snapshot past its retention window with no remaining reader pins.
- Temporary staging past its maximum time whose owner is no longer active.

**Expired does not mean deleted.** It means the data is eligible for cleanup consideration. Before deletion, the system must still check references, leases, legal holds, backup policies, and recovery state.

## 2. Lifecycle State Model

A practical model can use the following states:

| State | Meaning | Usable by readers? | Eligible for cleanup? |
|---|---|---|---|
| TEMPORARY | Being created or awaiting a publish decision | Only owner/recovery may access per protocol | No, if owner/lease is still active. |
| ACTIVE | Published and referenced by the system | Yes | No. |
| EXPIRED | Past retention deadline, awaiting deletion condition checks | Should not be granted new leases | Only when all cleanup conditions are met. |
| QUARANTINED | Claimed out of the active area and moved to a pending-deletion area | No | Can proceed to delete or restore per policy. |
| DELETED | Physical content has been deleted; tombstone/audit may remain | No | No payload left to delete. |

State transition diagram:

~~~text
    TEMPORARY -- validate + publish --> ACTIVE
        |                                |
        | orphan + grace period          | retired + retention deadline
        v                                v
                 EXPIRED
        |
        | no references, no leases,
        | no legal hold; claim under lock
        v
   QUARANTINED
        |
        | physical deletion completed
        v
     DELETED
~~~

Depending on the system, state can be stored in a manifest, metadata sidecar, or journal. The important thing is having a single source of truth updated through a durable procedure. Do not infer state merely from whether a file resides in `tmp` or `archive`.

## 3. State and Retention Policy Are Two Different Concepts

State answers: which stage of its lifecycle is the data currently in? Retention policy answers: what class does the data belong to, how long must it be kept, and what conditions permit deletion?

Examples:

| Data class | Possible states | Illustrative retention rule |
|---|---|---|
| Current snapshot | ACTIVE | Keep until another generation is published and all readers have unpinned. |
| Previous snapshot | ACTIVE or EXPIRED | Keep at least 7 days and retain a minimum number of rollback generations. |
| Export link | ACTIVE or EXPIRED | Expire after 24 hours if no legal hold exists. |
| Rebuildable cache | ACTIVE or EXPIRED | 30-minute TTL; can be rebuilt when needed. |
| Staging output | TEMPORARY or EXPIRED | Keep while owner holds a lease; orphans only considered after grace period. |
| Audit record | ACTIVE | Keep under a separate retention policy; do not delete alongside payload just because payload expired. |
| Backup | ACTIVE or EXPIRED | Follow independent backup retention and recovery rules. |

The numbers in the table are illustrative only. Actual durations must come from business requirements, contracts, legal regulations, rollback capability, storage cost, and backup policies.

Do not use a single TTL for all files. Caches can expire quickly, snapshots need longer retention, audit records may need their own schedule, and WAL must not be deleted before checkpoint/recovery confirms it is no longer needed.

## 4. Required Metadata to Manage Lifecycle

A metadata record may contain:

| Field | Purpose |
|---|---|
| dataId | Stable ID of the data object. |
| dataClass | Data class: snapshot, cache, export, staging, audit... |
| state | TEMPORARY, ACTIVE, EXPIRED, QUARANTINED, or DELETED. |
| generation | Version/generation of the content. |
| createdAt | Creation timestamp, stored in UTC. |
| publishedAt | Timestamp when the content became active. |
| expiresAt | Expiration deadline, if applicable. |
| cleanupAfter | Earliest timestamp when claiming for cleanup is allowed. |
| ownerToken | Token identifying the owner/job that created temporary data. |
| leaseUntil | Lease/heartbeat deadline of the owner or reader if the model uses leases. |
| legalHold | Flag preventing deletion due to hold requirements. |
| checksum | Verifies content/metadata has not been unexpectedly altered. |
| referenceCount or references | Reference information, if the system tracks references. |
| schemaVersion | Version of the metadata format. |

Not every system needs every field. However, cleanup must have sufficient evidence to answer: who owns the data, has it been published, which generation is it, has it expired, is it still referenced, is anyone using it, and is it retained by policy?

### Metadata example

~~~yaml
schemaVersion: 1
dataId: export-7f9a2
dataClass: USER_EXPORT
state: ACTIVE
generation: 12
createdAt: 2026-12-01T02:00:00Z
publishedAt: 2026-12-01T02:00:05Z
expiresAt: 2026-12-02T02:00:00Z
cleanupAfter: 2026-12-02T02:15:00Z
ownerToken: job-4c91
legalHold: false
checksum: sha256:...
~~~

The metadata above is an example to illustrate structure, not a mandatory YAML schema. If metadata is part of the commit protocol, it must be written and published atomically or use a journal for recovery.

## 5. Do Not Use mtime as the Sole Source of Truth

`Files.getLastModifiedTime(path)` is useful for observation and heuristics, but should not be the sole basis for deleting data:

- Copy/restore operations can change modification time.
- A task may remain active without writing additional bytes for a long period.
- A cache may be read many times without updating mtime.
- The machine's clock may be adjusted.
- File timestamp resolution depends on the filesystem.
- A file created earlier but published later may have an old mtime.

Use metadata with business semantics such as `expiresAt`, `publishedAt`, leases, and generation. Mtime should only be a secondary signal to locate orphans when metadata is missing, and even then a grace period and owner/lock checks are required before deletion.

## 6. Expiration Time and Clocks

Store deadlines as UTC timestamps, such as `Instant` in Java. Do not store time as strings dependent on locale or host timezone.

Distinguish:

- `Instant.now()` / wall clock: suitable for storing absolute timestamps and deadlines across restarts.
- `System.nanoTime()`: suitable for measuring durations within a single process; meaningless as a persistent timestamp across restarts.
- Lease/heartbeat: use UTC timestamps or a protocol with sequence/version and clearly defined timeouts.

Clocks can jump backward or forward. If the clock is untrustworthy, cleanup should fail closed: defer deletion rather than delete prematurely. A grace period can be applied to mitigate clock skew across hosts. In multi-host environments, synchronize clocks and standardize timezone/format.

For sliding TTLs, each renewal must update metadata atomically and with versioning to avoid two requests overwriting a newer deadline with an older one. Do not update expiry only in memory if it governs deletion eligibility after a restart.

## 7. Java Classification Example

The following code illustrates minimal metadata and cleanup eligibility conditions. This targets Java 11, so it uses a class instead of a `record`:

~~~java
import java.time.Instant;

enum DataState {
    TEMPORARY,
    ACTIVE,
    EXPIRED,
    QUARANTINED,
    DELETED
}

final class LifecycleMetadata {
    final String dataId;
    final DataState state;
    final Instant expiresAt;
    final Instant cleanupAfter;
    final boolean legalHold;

    LifecycleMetadata(String dataId, DataState state,
                      Instant expiresAt, Instant cleanupAfter,
                      boolean legalHold) {
        this.dataId = dataId;
        this.state = state;
        this.expiresAt = expiresAt;
        this.cleanupAfter = cleanupAfter;
        this.legalHold = legalHold;
    }
}

boolean isCleanupEligible(LifecycleMetadata metadata,
                          Instant now,
                          boolean hasReferences,
                          boolean hasActiveLease) {
    if (metadata.state != DataState.EXPIRED) {
        return false;
    }
    if (metadata.legalHold || hasReferences || hasActiveLease) {
        return false;
    }
    if (metadata.cleanupAfter == null) {
        return false;
    }
    return !now.isBefore(metadata.cleanupAfter);
}
~~~

This function answers only one question: whether the metadata is eligible to be considered for claiming. It does not delete files itself. `hasReferences` must come from an authoritative reference source; `hasActiveLease` must be checked via the lock/lease protocol, not guessed from process names or file existence.

If metadata is missing or fails to parse, the safe outcome is not to delete and to route the object to an investigation/recovery queue.

## 8. Temporary Data Must Have an Owner and Purpose

When creating temporary data, record:

- The ID of the job/request creating the data.
- A unique owner token.
- Artifact type and purpose.
- Creation time and maximum deadline.
- Lease/heartbeat if the task can be long-running.
- How recovery decides whether to resume, publish, or delete.

Example directory layout:

~~~text
store/
  active/
    generation-104/
    generation-105/
  staging/
    job-4c91/
      snapshot.part
      manifest.part
  quarantine/
  tombstones/
  locks/
~~~

Directory names aid operational clarity, but metadata remains the source of truth. A `staging/job-4c91` directory might hold data needed for recovery if a crash occurred after writing finished. Never delete just because the directory name contains `staging`.

Temporary files should be created with unique names and appropriate permissions. Do not use a fixed name like `data.tmp` across multiple writers without clear locking/ownership.

## 9. Orphan Temporary Data After a Crash

A job can die after creating staging files. When the process stops, files remain on disk. Cleanup must distinguish:

- A job that is still active and writing.
- A stalled job whose lease is still valid.
- A crashed job whose lease has expired.
- A job that finished writing and is waiting for recovery to publish.
- A file that is an artifact to preserve for failure investigation.

Do not rely solely on PID to conclude the owner is dead: PIDs can be reused after a process terminates. Use random owner tokens, leases/heartbeats, process identity where available, and a lock protocol.

Orphan cleanup procedure:

1. Find temporary data past its grace period.
2. Read metadata and identify the owner token.
3. Try to acquire the stable lock for the job/data.
4. If the lock is held, skip.
5. Once the lock is acquired, re-read metadata because state may have just changed.
6. Check whether recovery can resume/publish.
7. If no longer needed, transition state to EXPIRED and record cleanup evidence.
8. Move into quarantine and then delete per policy.

If the owner or metadata cannot be verified, retain the data and raise an alert. The cost of keeping an extra temporary file is usually much lower than the cost of mistakenly deleting data needed for recovery.

## 10. Leases and Heartbeats

A lease indicates that an actor currently holds permission to use or continue operating on data for a bounded duration. Heartbeats renew the lease periodically.

A lease should include:

- A unique `ownerToken`.
- `leaseUntil` or last heartbeat timestamp.
- Version/sequence to prevent stale updates from overwriting newer ones.
- Renewal and timeout rules.
- Rules for handling owner disconnect.

Cleanup should only consider a lease expired once the deadline has passed and the clock policy's grace period has been applied. With multiple processes, the lease file must be updated atomically; never overwrite in-use metadata with uncoordinated unlocked writes.

A lease alone does not prevent an old process from continuing to write after expiration. If an actor can revive or experience long pauses, fencing tokens / monotonically increasing generations are required: every write must prove its token is still the latest. Without fencing, an old writer could continue modifying data after cleanup has granted access to a new writer.

## 11. Reader Leases and Generation Pinning

An old snapshot or index might no longer be CURRENT while readers are still using it. Therefore, cleanup must not inspect only the current pointer and immediately delete older generations.

One management approach:

1. Reader reads `CURRENT` once.
2. Reader acquires a lease for the specific generation.
3. Reader opens files belonging to that generation.
4. Upon completion, reader releases the lease.
5. Cleanup only considers generations with no remaining leases that are past their retention window.

Leases can be managed via lock files, a registry, or heartbeat metadata. Each approach has tradeoffs:

- Lock files hold a lock for the duration of reader usage; suitable when provider/OS semantics are tested.
- Lease metadata aids observability but requires handling stale leases and clock skew.
- An in-process reference registry works only within a single JVM and is insufficient across multiple processes.

If a reader crashes, OS locks are typically released when the process/channel closes, whereas lease metadata may persist until timeout. Cleanup must distinguish the two mechanisms and not assume lock file existence means a lease is still alive.

## 12. Active Data and the Reference Graph

A file may still be needed even if it is not frequently opened. Examples:

- A manifest referencing log segments.
- An index pointing to offsets in a data file.
- A snapshot used as the base for an incremental backup.
- CURRENT pointing to a generation.
- A checkpoint requiring WAL retention from a specific sequence onward.

Cleanup must compute reachability from authoritative roots. A file is considered unreferenced only when all pointers, manifests, indexes, and backup dependencies have been updated and committed.

If using reference counts, count updates and reference graph updates must be transactionally consistent. An incorrect reference count can cause accidental deletion or data leaks. With immutable generation structures, periodic mark-and-sweep from manifests/roots can be used instead of trusting a single counter.

Mark-and-sweep example:

1. Read a consistent snapshot of the roots (CURRENT, manifest, checkpoint).
2. Mark all reachable generations/segments/indexes.
3. Collect files past retention that are unmarked.
4. Check leases and legal holds.
5. Claim candidates under a lock.
6. Re-scan references before quarantining.

Do not run mark-and-sweep over mutating metadata without a snapshot/generation pin. If roots change between mark and sweep, a newly referenced file could be mistakenly deleted.

## 13. Transitioning ACTIVE to EXPIRED

When the retention deadline arrives, do not delete immediately. Perform a logical state transition:

1. Check the data class policy.
2. Check deadline and legal hold.
3. Check whether the data is still CURRENT or a checkpoint dependency.
4. Stop issuing new reader leases if the generation is retired.
5. Write EXPIRED state along with `cleanupAfter`.
6. Publish metadata/tombstone durably.
7. Wait for the grace period and existing leases to finish.

After EXPIRED, the application should no longer treat the data as active. However, the payload remains on disk for rollback, recovery, or audit during the waiting window.

If state metadata and pointers live in separate files, commit ordering must be defined. A common protocol is to publish the new root/manifest first, verify no references remain, and then record retirement/tombstone for the old generation. Avoid states where metadata says EXPIRED while CURRENT still points to the payload.

## 14. Tombstones and Physical Deletion

A tombstone is metadata recording that an ID/generation has been logically deleted. It helps:

- Prevent an old backup/replica from resurrecting deleted data.
- Preserve evidence of the deletion decision.
- Distinguish an ID that never existed from an ID that was deleted.
- Support synchronization or recovery after payload cleanup.

Tombstones may require longer retention than payloads. Do not delete a tombstone at the same time as the data file if the system might still restore old backups or sync delayed data.

One workflow:

~~~text
ACTIVE
  |
  | retire and verify no references
  v
EXPIRED + durable tombstone
  |
  | grace period + no lease + no legal hold
  v
QUARANTINED
  |
  | physical deletion
  v
DELETED (tombstone retained)
~~~

Logical deletion and physical deletion are two distinct steps. If the product requires deleting personal or sensitive data, copies, caches, backups, exports, and tombstones must all be addressed under appropriate policies; do not assume deleting the active file removes every copy.

## 15. Quarantining Before Deletion

Quarantine is a separate area to move claimed candidates out of the active area prior to physical deletion. It establishes a clear boundary:

- Normal readers do not look for data in quarantine.
- The cleanup worker owns claimed data.
- If deletion fails or restoration is needed, investigation or recovery is possible per policy.
- A crash between rename and delete does not lose track of the candidate.

Quarantine should reside on the same filesystem as the data area so atomic moves are possible. Use unique names, record audit events, and preserve enough metadata to know where the candidate came from.

If `ATOMIC_MOVE` is not supported, do not silently fall back to copy-then-delete for safe claiming. Copy-then-delete can leave two copies coexisting or partial data. Defer cleanup and alert operations to choose a protocol suited to the filesystem.

## 16. Locking Cleanup to Prevent Races with Writers

A cleanup worker and a writer might operate on the same data ID concurrently:

~~~text
Writer                         Cleanup
  |                               |
  | checks state ACTIVE           | reads EXPIRED
  | starts write                  | tries to delete
  |                               |
  +----------- race --------------+
~~~

To avoid races:

- Writers and cleanup must follow the same lock protocol.
- Use a stable lock path keyed by data ID or generation.
- Cleanup acquires an exclusive lock before re-reading metadata and claiming.
- Writers must check state/fencing tokens after acquiring the lock.
- Do not delete lock files when other processes might still have them open or be waiting for a lock on the same path.

A lock file can exist for a long time even when nobody holds the lock. File existence does not prove a lock is held. Conversely, deleting a lock file while a process holds a lock can cause another process to create a new file with the same name and lock a different file object, creating split-brain. With stable lock files, typically keep the small file and only close the channel / release the lock.

`FileLock` is generally advisory. Every writer, recovery process, maintenance tool, and cleanup worker must obey it. On network filesystems, semantics may differ from local filesystems; test against the actual provider.

## 17. Trying to Acquire a Lock with Java NIO

The following example illustrates a non-blocking exclusive lock attempt. If the lock is already held, cleanup skips the candidate and retries on the next cycle:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

boolean tryCleanupLock(Path lockPath, RunnableWithLock action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath, StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {
        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException alreadyLockedInThisJvm) {
            return false;
        }

        if (lock == null) {
            return false;
        }

        try (FileLock held = lock) {
            action.run();
            return true;
        }
    }
}

@FunctionalInterface
interface RunnableWithLock {
    void run() throws IOException;
}
~~~

In production code, the action must re-read metadata, verify state, and check references/leases after acquiring the lock. This snippet illustrates channel and lock lifecycle; it does not by itself guarantee writers obey the same protocol.

Do not delete `lockPath` after closing the channel. Keep the lock file stable so all processes continue locking the same file object.

## 18. Deleting Directory Trees Without Following Symbolic Links

If a candidate is a directory, cleanup may need to delete the entire tree. By default, `Files.walkFileTree` does not follow symbolic links unless `FOLLOW_LINKS` is passed. This allows the visitor to treat a symlink as an entry and delete the link itself instead of traversing into its target.

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

void deleteTreeNoFollowLinks(Path root) throws IOException {
    if (!Files.exists(root, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
        return;
    }

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attributes) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path directory, IOException failure) throws IOException {
            if (failure != null) {
                throw failure;
            }
            Files.deleteIfExists(directory);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

Call this function only with a path verified to be a quarantine candidate owned by cleanup. Do not pass the data root or paths taken directly from requests. If an error occurs while visiting an entry, the visitor's default `visitFileFailed` throws an exception and stops; do not ignore errors and report deletion as complete.

In environments where untrusted actors can concurrently modify directories, additional race/path-traversal controls, strict directory permissions, and `SecureDirectoryStream` (if supported by the provider) are needed. Do not rely solely on `normalize()` to defend against symbolic links or TOCTOU.

## 19. Verifying Paths Belong Under the Storage Root

Do not accept arbitrary paths from metadata or users and delete directly. Prefer allowlisted character sets for data IDs and resolve beneath the configured root:

~~~java
import java.io.IOException;
import java.nio.file.Path;

Path resolveDataDirectory(Path configuredRoot, String dataId)
        throws IOException {
    if (dataId == null || !dataId.matches("[A-Za-z0-9_-]{1,100}")) {
        throw new IOException("Invalid data ID");
    }

    Path root = configuredRoot.toRealPath();
    Path candidate = root.resolve(dataId).normalize();
    if (!root.equals(candidate.getParent())) {
        throw new IOException("Data path escapes storage root");
    }
    return candidate;
}
~~~

This is a basic check when the ID is a single path segment. If data lives in nested directories or involves symbolic links, additional checks per policy and filesystem provider are required. `normalize()` only resolves `.`/`..` path string components; it does not resolve all symbolic links or prevent races when paths change after checking.

The storage root and quarantine/lock directories must be created with appropriate permissions so untrusted users cannot create arbitrary entries inside them.

## 20. Two-Phase Cleanup Process

A cleanup workflow can be split into two phases:

### Phase A: claim

1. Obtain candidate from metadata/index.
2. Acquire stable lock for the data ID/generation.
3. Re-read metadata after acquiring the lock.
4. Verify EXPIRED, `cleanupAfter` has passed, and no legal hold.
5. Verify no remaining references or reader leases.
6. Write durable tombstone/cleanup intent.
7. Atomically move candidate into quarantine.
8. Record audit event for QUARANTINED state.

### Phase B: physical delete

1. Scan quarantine.
2. Verify candidate belongs to cleanup worker and has a claim record.
3. Verify policy does not require restoration.
4. Delete file tree without following symbolic links.
5. Record deletion outcome and retain tombstone per retention.
6. Update reclaimed space metrics.

If a crash happens after writing the tombstone/cleanup intent but before the atomic move, recovery reads the intent and continues claiming. If a crash happens after the atomic move, the quarantine sweeper resumes deletion. If a crash happens mid-tree-deletion, the next run deletes remaining entries. Every step must be idempotent: re-running must not corrupt already completed state.

## 21. Example: Claiming into Quarantine with Atomic Move

The following code assumes the candidate has been verified EXPIRED, has no remaining references/leases, and the caller holds the exclusive lock for the data ID:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

Path moveToQuarantine(Path candidate, Path quarantineRoot,
                      String dataId) throws IOException {
    Files.createDirectories(quarantineRoot);

    String claimName = dataId + "-" + UUID.randomUUID();
    Path destination = quarantineRoot.resolve(claimName);

    try {
        return Files.move(candidate, destination,
                StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
                "Atomic quarantine move is not supported; defer cleanup",
                unsupported);
    }
}
~~~

Quarantine should reside on the same filesystem as the candidate; on a different filesystem, atomic move generally cannot succeed. Destination names use a unique token to reduce name collisions. The caller still needs to hold the lock and record claim/audit metadata per protocol. If the move fails because the file is open or rejected by the provider, do not delete the candidate directly; let a later cleanup cycle retry.

`ATOMIC_MOVE` has provider-dependent details when the target already exists. Use a tightly permissioned quarantine directory, unique claim names, and treat collisions as errors requiring investigation. Do not assume all providers share identical semantics.

Atomic move guarantees the name/path change is executed as a single atomic operation as supported by the provider; it does not by itself prove directory entries are durable across power loss. If rename durability is required, sync data and metadata according to the deployment filesystem/OS protocol. Java NIO does not provide a portable way to force directories across all providers, so platform durability limits must be tested and documented.

## 22. Crash Recovery for Lifecycle and Cleanup

Typical crash points:

| Crash point | Possible remaining state | Recovery |
|---|---|---|
| After creating staging, before finishing write | Incomplete TEMPORARY | Check owner/lease; resume if protocol allows, otherwise expire after grace period. |
| After finishing staging write, before publish | Complete TEMPORARY | Validate checksum/manifest then publish or keep for investigation. |
| After publishing ACTIVE, before staging cleanup | ACTIVE alongside leftover staging | Verify staging is no longer a recovery source, then clean up. |
| After writing EXPIRED, before quarantine move | EXPIRED still in old location | Cleanup worker retries claim under lock. |
| After writing tombstone, before move | Tombstone present, payload remains | Recovery resumes move or rolls back per recorded decision. |
| After atomic move, before physical delete | QUARANTINED | Quarantine sweeper resumes deletion. |
| Mid-tree deletion | Partial entries missing | Delete remaining entries; operation must be idempotent. |
| After deleting payload, before updating metrics | Payload gone, metrics not updated | Reconcile metrics from audit/tombstones; do not recreate payload. |

Do not infer commit from file existence or absence. Use commit markers, manifests, tombstones, or journals with durable ordering.

## 23. Backups, Snapshots, and Independent Retention

Active data expiring does not mean all its backups expire too. Backups may need to persist longer to meet recovery point, retention, or audit requirements. Conversely, a data deletion request may need to propagate to backups under a separate policy.

Separate at least these lifecycles:

- Live data retention.
- Snapshot/generation retention.
- Incremental backup dependency.
- WAL/checkpoint retention.
- Export/download retention.
- Audit/tombstone retention.

Do not delete WAL just because a segment is old; verify checkpoint and recovery boundaries. Do not delete a base snapshot while newer incremental backups still depend on it. Do not delete backups simply because the live generation was cleaned up.

If restoring an old backup could resurrect deleted data, recovery must apply tombstones/deletion logs after restore before serving traffic.

## 24. Legal Hold and Policy Override

A data item may have passed its TTL yet must be retained due to legal hold, dispute, investigation, or business requirement. Cleanup must check holds before claiming and re-check immediately before quarantining.

A legal hold should include:

- ID/request that created the hold.
- Approving person or system.
- Start and end timestamps (if any).
- Scope of data IDs/generations.
- Audit trail for enabling/disabling.

If hold state is unreadable or metadata conflicts, fail closed: do not delete. Never let a missing sidecar file or parse error cause the system to default to `legalHold=false`.

## 25. Distinguishing Caches, Temporary Artifacts, and Rebuildable Data

These three categories are often conflated:

| Type | Characteristic | Cleanup rule |
|---|---|---|
| Cache | Copy reconstructible from an authoritative source | Can expire by TTL; rebuild as needed; verify cache key/generation. |
| Temporary artifact | Intermediate result of a job | Delete only when job finishes/lease expires and recovery does not need it. |
| Rebuildable index | Derived data rebuildable from a source generation | Delete only while source still exists and rebuild path is verified. |

Never call a file a cache if it is the sole copy of the data. If the authoritative source has been deleted, a supposedly rebuildable cache becomes the only remaining copy.

## 26. Scheduled Cleanup and Quotas

Cleanup typically runs on a schedule or when storage crosses thresholds:

- Scheduled: process candidates in batches, rate-limit, and avoid peak load hours.
- Quota-driven: prioritize expired caches/temps first, then process expired data per policy.
- Event-driven: when a job completes, transition unneeded staging to expired.

Never delete active data merely to free space when quotas are hit. If no safe candidates exist, return capacity errors, throttle incoming jobs, or expand storage operationally.

A cleanup worker should have:

- Bounded batch size.
- Rate limits to avoid I/O contention with requests.
- Retry/backoff when locks are busy or filesystem errors occur.
- Dead-letter/quarantine handling for corrupt metadata.
- Checkpointing to resume after restarts.
- Metrics for bytes scanned, candidates, skipped, deleted, reclaimed bytes, and errors.

## 27. Observability and Alerting

Track:

- Total ACTIVE bytes by data class.
- TEMPORARY/STAGING bytes and age of oldest item.
- Count of EXPIRED items awaiting cleanup.
- QUARANTINED bytes and dwell time.
- Items skipped due to leases, legal holds, or references.
- Lock/move/delete error counts.
- Time from expiration to physical deletion.
- Cleanup success rate and retry counts.
- Count of orphan temporary files after crashes.
- Backup and tombstone bytes under separate retention.

A system with many EXPIRED items is not necessarily broken if cleanup is paused by policy; however, a continuously growing backlog or non-shrinking quarantine can indicate quota exhaustion, stuck locks, filesystem errors, or lifecycle bugs.

Do not measure file count alone. A handful of large snapshot files can dominate storage usage; metrics should include both counts and bytes.

## 28. Testing Lifecycle and Cleanup

Key tests:

1. ACTIVE data is never cleaned up even with an old mtime.
2. TEMPORARY data with a valid lease is retained.
3. Orphan TEMPORARY data expires only after the grace period.
4. EXPIRED data with remaining references is not claimed.
5. EXPIRED data under legal hold is not deleted.
6. EXPIRED data with an active reader lease is not deleted.
7. Backward clock jumps or corrupt metadata timestamps cause cleanup to defer.
8. Two cleanup workers competing for the same candidate result in only one claim.
9. Writer and cleanup contending on the same data ID do not create split-brain.
10. Crashes before/after tombstone and atomic move can recover.
11. Crashes mid-recursive-delete can be re-run idempotently.
12. Symlinks inside quarantine do not lead cleanup outside the root.
13. Unsupported atomic move preserves the candidate and reports an error.
14. Backup restore applies tombstones so deleted data is not resurrected.
15. A legal hold enabled while a candidate awaits cleanup blocks claiming.

Use an injectable `Clock` to test time without waiting for real TTLs. Use dedicated test directories and fault injection at every commit step. Do not test by deleting real data or exhausting shared environment storage.

## 29. Common Mistakes

### Deleting files solely because they sit in a temp directory

Directory names do not prove the owner has stopped or that recovery does not need the file. Check metadata, leases, and recovery state.

### Deleting immediately when TTL expires

Readers or backups may still depend on the data. Use EXPIRED, grace periods, reference checks, and leases.

### Using mtime as the sole expiry signal

Copies/restores and jobs not writing bytes make mtime fail to reflect lifecycle. Use deadlines in metadata.

### Using PID as proof the owner is dead

PIDs can be reused. Use owner tokens, leases, and lock protocols.

### Deleting lock files after cleanup

Another process may lock a newly created file object with the same name while an old process still holds the old lock object. Keep lock paths stable.

### Deleting backups alongside live data

Incremental backups or recovery may still depend on them. Manage backup retention separately.

### Deleting directly inside active directories

Crashes mid-delete can leave current state partially missing. Claim into quarantine first.

### Using recursive walks with FOLLOW_LINKS

Symlinks can point outside the storage root. Do not follow links during cleanup unless governed by an explicit policy.

### Ignoring delete failures and still marking DELETED

Payloads may remain behind. Record completion only after verifying deletion; keep in quarantine for retry.

## 30. Implementation Procedure

1. Inventory data classes and distinguish active, temporary, cache, expired, backup, and audit.
2. Define the state machine and authoritative metadata source.
3. Specify retention deadlines, grace periods, legal holds, and backup policies.
4. Attach owner tokens/leases to temporary data.
5. Publish new data via staging, validation, and atomic pointers.
6. On retirement, remove references and write EXPIRED/tombstone per the commit protocol.
7. Wait for reader leases, recovery dependencies, and grace period.
8. Claim candidates under a stable lock; re-read metadata after acquiring the lock.
9. Atomically move into quarantine on the same filesystem.
10. Delete quarantine contents without following symbolic links; retain tombstones/audit.
11. Reconcile cleanup backlogs and metrics after restarts.
12. Test crashes, races, clock skew, backup restores, and legal holds.

## Practice Exercise

Design a lifecycle for a snapshot store with three data types: current snapshot, staging snapshot, and old snapshots. Define metadata containing data ID, generation, state, createdAt, expiresAt, cleanupAfter, owner token, reader lease, and legal hold. Draw the state transitions and state the exact conditions for a snapshot to transition to EXPIRED.

Write a Java service using `Clock` to find expired candidates. Use `FileLock` on a stable lock file, re-read metadata after acquiring the lock, verify references/leases/legal holds, write a tombstone, and move the candidate to quarantine using `ATOMIC_MOVE`. Write a quarantine deletion function using `Files.walkFileTree` without following symbolic links by default.

Inject simulated faults after each step: writing the tombstone, moving to quarantine, partially deleting the directory tree, and recording audit completion. Restart the cleanup worker and prove that each state can safely resume, without deleting ACTIVE data, without deleting data with leases/legal holds, and without resurrecting payloads when restoring an old backup.
