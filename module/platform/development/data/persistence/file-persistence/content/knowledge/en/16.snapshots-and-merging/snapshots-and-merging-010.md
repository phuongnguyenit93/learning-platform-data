# Deleting Old Segments After No Readers or Backups Depend on Them

In file-based data stores, snapshots and compaction typically create a new generation of segments and then switch indexes or manifests to that generation. The old segments may no longer be used for new reads, yet they are not necessarily safe to delete. A reader may have resolved an old location before the manifest changed; another process may still be reading the segment; or a backup/incremental backup may still reference that segment.

Segment reclamation is the garbage collection step of the data store. It must establish that no active readers remain, no snapshot/backup needs the data, no valid manifest or journal still references the segment, and the deletion change can recover after a crash. Deleting too early can break readers, render backups unrestorable, or lose source data needed to rebuild indexes.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, deleting old segments ties directly into directory organization, `Path`/`Files`, inter-process locks, snapshots, manifests, backups, and recovery. This lesson constructs a controlled reclamation workflow for immutable segments.

## 1. Why Can't Segments Be Deleted Right After Compaction?

Suppose the store has two old segments and one new segment:

~~~text
store/
  segment-0007.dat
  segment-0008.dat
  segment-0009.dat
  manifest.json
~~~

Compaction reads segments 0007 and 0008, copies live records into segment 0009, and publishes a new manifest. New lookups may already point to 0009. However:

- Readers started before the manifest switched may still hold offsets inside 0007 or 0008.
- Another process may already have the old segment open and be reading payloads.
- The latest snapshot may only reference old segments instead of holding an independent copy.
- Incremental backups may depend on the old segment or on a parent backup containing that segment.
- Post-crash recovery may still need old segments if the new manifest was not fully committed.

Therefore, "the current manifest no longer points to the segment" is only one condition. It is not sufficient to prove all dependencies have disappeared.

## 2. Distinguishing Types of References

Before deleting, understand which components can keep a segment alive:

| Reference Type | Example | Condition to Clear Dependency |
|---|---|---|
| Active reader | Request already resolved old offset | Reader finishes and lease/handle is released |
| Current manifest | Manifest currently pointing to segment | New generation committed and manifest no longer references it |
| Snapshot | Snapshot stores only checkpoint and segment references | New snapshot holds required data or old snapshot expires |
| Independent backup | Backup copied full bytes elsewhere | Backup verified and retention policy permits |
| Reference-based backup | Backup uses hard links, deduplicated blobs, or segment IDs | All active backup sets drop the reference |
| Incremental backup chain | Incremental depends on full backup or prior incrementals | Restore chain remains valid without the live segment |
| Journal/recovery | Incomplete journal or transaction mentions segment | Transaction committed/rolled back and checkpoint covers it |
| Operational tools | Repair, export, or audit reading segment | Task completes and releases lease |

A segment is eligible for reclamation only when all mandatory reference types have been cleared.

## 3. Lifecycle of a Segment

Do not transition directly from "in use" to "deleted." A lifecycle can consist of:

~~~text
ACTIVE
  |
  v
SEALED
  |
  v
SNAPSHOTTED / REPLACED
  |
  v
RETIRED
  |
  v
ELIGIBLE_FOR_GC
  |
  v
DELETED
~~~

- **ACTIVE:** writers can append records.
- **SEALED:** segment closed; accepts no more records and has final metadata.
- **SNAPSHOTTED / REPLACED:** data to retain is included in a snapshot or new segment generation with an explicit commit.
- **RETIRED:** no longer selected for new lookups; old readers may still use it.
- **ELIGIBLE_FOR_GC:** no reader, backup, snapshot, manifest, or recovery dependency needs the segment.
- **DELETED:** segment entry removed from the namespace and deletion recorded per durability policy.

State must be stored in the manifest/catalog or reconstructible from logs. Never rely solely on filenames or modification timestamps.

## 4. Snapshots Must Commit Before Reclaiming Segments

Snapshots typically store state built up to a sequence/checkpoint `N`. Segments containing changes through `N` can be considered for reclamation only if the snapshot genuinely holds all data needed to recover that state.

Safe snapshot creation workflow:

1. Select a committed checkpoint `N`.
2. Build consistent state at `N`.
3. Serialize the snapshot with schema version, checkpoint sequence, and checksum.
4. Write the snapshot to a temporary file and force contents per durability policy.
5. Publish the new snapshot generation.
6. Update the manifest/catalog to reference the new snapshot.
7. Verify the snapshot can be read and decoded.
8. Only then evaluate whether old segments can be replaced.

If a crash happens before the manifest publishes the snapshot, the temporary snapshot or new generation may be an orphan. Source segments must remain so recovery can rebuild. Deleting segments before the snapshot is committed and verified can cause the store to lose data.

A snapshot holding only current state may not replace business history. If audit or historical replay is required, retain logs/backups under a separate retention policy even after the snapshot covers the checkpoint.

## 5. Manifests and Generations Identify Live Data

A manifest can list the snapshot, active segments, and checkpoint:

~~~json
{
  "generation": 42,
  "checkpointSequence": 8500,
  "snapshot": "snapshot-000042.dat",
  "segments": [
    {"id": "segment-0012", "state": "SEALED", "firstSequence": 8501, "lastSequence": 9100},
    {"id": "segment-0013", "state": "ACTIVE", "firstSequence": 9101, "lastSequence": null}
  ]
}
~~~

When compaction finishes, a new manifest generation can drop old segments and add new ones. Manifests must be written under a safe replacement protocol; old generations should stay around long enough for readers that resolved an older manifest to finish.

Do not delete a segment merely because the new manifest omits it. Readers may still be using a previous manifest generation. Combine generation pins/leases or epochs to know when old readers have exited that generation.

## 6. Reader Leases Protect Segments Being Read

A reader typically performs:

1. Read the current manifest.
2. Look up the index to obtain segment ID and offset.
3. Open the segment.
4. Read and decode the record.
5. Close the channel.

If compaction swaps the manifest between steps 2 and 3, the garbage collector may see the old segment unreferenced by the new manifest and delete it before the reader opens the file. To avoid this race, readers must register dependencies before GC can reclaim segments.

A reader lease indicates that a reader or process is currently using a segment/generation. Leases can be implemented via:

- Reference counts inside a single service managing all readers.
- Dedicated lease files per process/request.
- Locks on stable lease files for the duration of the read.
- Epoch/RCU-style grace periods: GC waits for all readers that observed an old generation to pass a safe boundary.

Leases must be registered before the reader uses physical locations and released only after the reader stops accessing the segment.

## 7. Avoiding Races Between Reader Registration and the Garbage Collector

Merely having a lease list is insufficient if a reader can register right while GC is checking the list. Synchronization between registration and retire/delete decisions is required.

A simple protocol using a coordination lock:

~~~text
Reader:
  acquire coordination lock
  read manifest and confirm segment is still readable
  create lease for segment/generation
  release coordination lock
  read data
  acquire coordination lock
  release lease
  release coordination lock

Garbage collector:
  acquire coordination lock
  mark segment RETIRED, blocking new reader registrations
  check existing leases
  if leases remain: defer deletion
  if no leases and no backup dependencies remain: eligible to proceed
  release coordination lock after recording the decision
~~~

Crucially, new readers cannot register once the segment is marked `RETIRED`, while old readers must register leases before releasing the coordination lock. Thus, GC never misses a reader about to open a segment.

The coordination lock can be a `ReentrantLock` within one JVM combined with `FileLock` on a stable lock file to coordinate across processes. Every reader and GC must follow the same protocol, acquire locks in the same order, and handle `OverlappingFileLockException` within the JVM.

## 8. Lease Files and Handling Dead Processes

In multi-process systems, lease files help GC detect active readers. Each reader or process creates its own lease:

~~~text
store/
  locks/
    gc.lock
  leases/
    segment-0012/
      reader-<process-nonce>-<lease-id>.lock
~~~

A workflow can use the coordination lock to guard lease file creation/deletion. The reader creates the file using `CREATE_NEW`, opens a channel, and holds an exclusive `FileLock` on the lease file while using the segment. GC acquires the coordination lock and attempts to lock each lease file:

- If `tryLock` returns `null` or the region is locked, the lease is active.
- If `tryLock` throws `OverlappingFileLockException` because the lease belongs to a reader in the same JVM, also treat the lease as active; never treat this exception as proof of a stale lease.
- If locking succeeds, no process holds that lease anymore; GC can verify metadata and clean up the old lease file.
- If an I/O error occurs or the filesystem cannot determine status, treat the segment as unsafe to delete and retry later.

Lease files must have unique IDs; never reuse names based solely on PID. PIDs can be recycled after processes exit. Store process start identity, host identity, nonce, and segment generation for diagnostics.

`FileLock` semantics depend on the filesystem and may be advisory. Within the same JVM, internal locking is needed to avoid `OverlappingFileLockException`. Across network filesystems or multiple hosts, test failover and consider fencing tokens; an old lease must never be allowed to continue writing after ownership moves to another process.

## 9. Never Rely Solely on Timeouts to Conclude a Reader Is Dead

A lease with an overdue heartbeat may belong to a stalled reader, a sleeping machine, a network interruption, or a long-paused process. Deleting a segment solely due to an old heartbeat allows the reader to wake up and continue accessing a reclaimed location.

If TTL leases are used, require:

- Owner identity and monotonically increasing fencing tokens.
- Lease renewal ahead of deadline with a safety margin.
- Monotonic process-local time for internal deadlines; never compare timestamps from multiple machines as a single absolute clock.
- Once a lease expires, block the old owner from accessing or writing via fencing/version checks.
- A grace period and system health checks prior to reclamation.

For local stores, `FileLock` on a lease file helps determine whether handles remain held; for distributed systems, stronger lease/fencing protocols are needed. Never use an arbitrary timestamp as sole proof that a reader has departed.

## 10. How Can Backups Still Depend on Segments?

Not every backup is independent of the live store. Several models exist:

| Backup Model | Relationship to Live Segments |
|---|---|
| Independent full copy | Backup holds its own copy of bytes; after verification, the source file usually need not be kept for that backup's restore |
| Hard link or reflink | Backup may share blocks or inodes/storage objects with source files; unlinking the source name does not necessarily free physical data, yet filesystem semantics must be understood |
| Deduplicated backup | Catalog may point to shared blobs/chunks; source segment cannot be deleted if a blob remains the sole dependency |
| Incremental backup | Incrementals may depend on a full backup or earlier incrementals |
| Catalog referencing segment IDs | Restore needs the segment or corresponding copy to exist |
| Volume snapshot | Snapshot may hold old blocks via copy-on-write; lifecycle depends on the snapshot system |

The backup catalog should explicitly record which backup sets need which segments, snapshot generations, checkpoint sequences, and parent backups. The garbage collector must query the catalog or backup system before deleting.

## 11. Checking Backup Dependency Chains

An incremental backup is usually not self-sufficient for restore. Example:

~~~text
Full backup B0
   |
   +--> Incremental B1
           |
           +--> Incremental B2
                   |
                   +--> Incremental B3
~~~

If B3 depends on B2, B2 depends on B1, and B1 depends on B0, deleting B0 can render the entire chain unrestorable. Before deleting a segment or backup object, determine:

1. Whether the backup set is still within retention.
2. Whether child backups still depend on parent backups.
3. Whether segment data was copied independently or only referenced.
4. Whether backup checksums and manifests have been verified.
5. Whether test restores can reach the required checkpoint.

If a verified backup still depends on shared deduplicated blobs, do not delete the blob until reference counts across all backup sets reach 0. If the backup is a complete independent copy, live-segment dependency can be dropped once the catalog confirms the copy is valid.

## 12. Backup Pins and Retention

A backup pin is a reference keeping data from GC deletion for a specified period. Pins can be stored in the backup catalog:

~~~text
backupId: backup-2026-12-09-01
segmentId: segment-0012
checkpoint: 9100
retentionUntil: 2027-03-09T00:00:00Z
state: VERIFIED
~~~

GC may ignore a pin only when:

- The backup's retention period has expired per policy.
- No child backup still needs this backup.
- The restore chain remains valid after dropping the pin.
- If required, a verified replacement backup exists.

Do not automatically drop a pin just because the backup file is not visible in the current directory; the catalog may manage objects on another volume or backup service. If the catalog is unreachable, the safe behavior is to defer deleting segments with unknown dependencies.

## 13. Sufficient Conditions to Delete a Segment

A segment can be marked `ELIGIBLE_FOR_GC` when all necessary conditions hold:

1. The segment is `SEALED` and no writer appends to it.
2. The active manifest does not reference the segment.
3. Snapshots/checkpoints have replaced the retained data from the segment, and the snapshot is committed and verified.
4. Journal/recovery holds no incomplete transactions needing the segment.
5. No active reader lease or reader generation remains.
6. No backup pin or backup chain depends on the segment.
7. No export, repair, or audit task is using the segment.
8. Retention and legal hold policies allow reclamation.
9. The retire/GC state transition is durably recorded per durability policy.

Even a single false or unknown condition is enough to defer GC. Deferring deletion is usually far cheaper than losing recoverability.

## 14. Two-Phase Garbage Collection Workflow

Separating the retire decision from physical deletion is recommended:

**Phase A — Retire**

1. Acquire the GC coordination lock.
2. Verify the segment has been replaced in a committed manifest generation.
3. Mark the segment `RETIRED` so new readers cannot register leases on it.
4. Record the associated generation and sequence in the catalog.
5. Publish manifest/catalog changes per durability policy.
6. Release the lock.

**Phase B — Reclaim**

1. Acquire the GC coordination lock.
2. Recheck reader leases.
3. Check backup pins, backup dependency chains, and legal holds.
4. Check that snapshots, manifests, and journals no longer reference it.
5. If dependencies remain, keep the segment in `RETIRED` and retry later.
6. If no dependencies remain, write state `DELETING` or a GC intent.
7. Delete the segment and sync directory entries per platform capabilities if required.
8. Record `DELETED` and update the catalog/manifest.
9. Clean up expired lease/pin metadata in a separate workflow.

Rechecking in Phase B is necessary because dependencies can change between retire time and reclaim time. If new backups can be taken from `RETIRED` segments, backup creation must acquire the same coordination lock or check state so it never adds a dependency after GC decided to delete.

## 15. Ordering Deletion and Manifest Updates

Deleting a file and updating the manifest are two distinct filesystem operations. A crash can occur between them:

| Ordering | Risk |
|---|---|
| Delete segment first, then update manifest | Manifest still points to a nonexistent file |
| Delete segment and crash before recording GC result | Recovery does not know whether deletion completed |
| Remove segment from manifest first, then crash before deleting | Orphan file stays on disk; can be cleaned up later |

A safe approach writes a GC intent/retired generation first, publishes a manifest no longer using the segment, and only then performs physical deletion. If a crash occurs after the manifest changes yet before deletion, the remaining file is an orphan that can be identified and cleaned up later. If a crash occurs after deletion, the GC intent shows the file was permitted to disappear and recovery can finalize the state update.

Never allow recovery to automatically bring a retired segment back to active solely because the file still exists. Logical state must come from generationed manifests/catalogs/journals, not path presence.

## 16. Deleting via Files and Handling Errors

Java NIO provides `Files.delete` and `Files.deleteIfExists`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static boolean deleteRetiredSegment(Path segment) throws IOException {
    try {
        Files.delete(segment);
        return true;
    } catch (NoSuchFileException exception) {
        return false;
    }
}
~~~

This snippet illustrates only the delete call. It does not check reader leases, backup pins, manifests, or journals; never invoke it directly in production GC without passing eligibility checks first.

`Files.delete` can throw `IOException` if the file is open or locked under OS semantics, permissions are insufficient, the filesystem is read-only, or the device fails. On some POSIX systems, `unlink` removes the filename while processes holding open handles continue reading; on Windows, deletion may be rejected depending on share modes. Do not rely on these differences to skip reader leases.

If deletion fails, keep the state as `DELETING`/`RETRY_PENDING` and retry after classifying the error. Never delete manifest/GC intent in a way that causes the system to forget a file requiring reclamation.

## 17. Directory Durability After Deletion

Deleting a segment modifies the parent directory's entry. `FileChannel.force` on segment contents does not make an `unlink` operation durable. Java SE has no dedicated portable API to force directory entries across all platforms.

If the durability policy requires namespace changes to survive power loss, platform-specific directory sync mechanisms are required, such as native `fsync` on a directory descriptor on POSIX systems. On Windows and other filesystems, corresponding implementations and tests are needed. If unsupported, explicitly declare best-effort mode or prevent GC from confirming durable deletion.

When deletion succeeds yet directory sync fails, post-crash physical state is unconfirmed under policy. GC should retain the intent so the next startup checks again: if the file still exists, continue deleting; if the file is gone, verify the catalog and finish committing. Never report durable deletion when a required step failed.

## 18. Eligibility Check Example

Dependencies can be represented using a result object:

~~~java
record SegmentDependencies(
        boolean activeWriter,
        boolean activeReader,
        boolean currentManifestReference,
        boolean snapshotReference,
        boolean backupReference,
        boolean recoveryReference,
        boolean legalHold) {

    boolean canReclaim() {
        return !activeWriter
                && !activeReader
                && !currentManifestReference
                && !snapshotReference
                && !backupReference
                && !recoveryReference
                && !legalHold;
    }
}
~~~

This is a decision model, not a self-verifying source of truth. Booleans must be obtained from catalogs/manifests/leases read under proper synchronization protocols. If a dependency source is unreachable or its outcome is unknown, never default it to `false`. The example uses a `record` class and therefore requires Java 16 or later.

Example check before writing a GC intent:

~~~java
static void requireReclaimable(SegmentDependencies dependencies)
        throws IOException {
    if (dependencies == null || !dependencies.canReclaim()) {
        throw new IOException("Segment still has dependencies or unknown state");
    }
}
~~~

This method checks only one snapshot of state. In multi-process systems, hold the coordination lock or use generations/fencing to guarantee no new dependency appears between check time and delete time.

## 19. Coordinating New Backups and GC

A race can happen:

1. GC checks that the segment has no backup pins.
2. A backup job starts and writes a catalog referencing the segment.
3. GC deletes the segment.
4. The backup completes with a reference lacking data.

To prevent this race, backup creation and GC must share the same coordination mechanism:

- Backups register pins before reading segments.
- GC marks `RETIRED` and blocks new pins once a segment crosses the disallowed boundary.
- If a backup started before retirement, its pin must be visible in the eligibility check.
- If a backup needs a segment already `RETIRED`, reject or pull from another verified copy/source.
- Pins are released only after the backup set and dependency catalog have committed.

Never record pins only after the backup finishes. By then, GC may have deleted the segment while the backup was reading it.

## 20. Reader Generations and Grace Periods

Instead of tracking individual file descriptors, epochs/generations can be used:

- Each manifest publication gets a monotonically increasing generation.
- Readers record their generation on start and register as active in that epoch.
- GC retires segments in generation `G`.
- Do not delete until no readers remain in generations less than or equal to `G`.

This mirrors read-copy-update (RCU). New readers use only the new generation; old readers are permitted to finish with old segments. The grace period ends once all old readers exit the epoch.

If a process dies, the registry must detect inactive readers via locks/leases or fenced heartbeats. Never remove reader registrations solely on short timeouts because processes may pause or machines may freeze temporarily.

## 21. GC Observability and Operations

GC should expose metrics to spot segments held too long:

- Segment counts in `ACTIVE`, `SEALED`, `RETIRED`, `ELIGIBLE`, and `DELETING`.
- Bytes awaiting reclamation.
- Age of the oldest `RETIRED` segment.
- Active reader leases by segment/generation.
- Backup pins and retention expiration times.
- GC deferral reasons: reader, backup, snapshot, legal hold, manifest, or I/O error.
- Delete retry counts and directory sync errors.

Operational logs should record segment ID, generation, checkpoint, GC intent ID, and decision reason. Never log sensitive record payloads in diagnostic logs.

GC should run in bounded batches to avoid deleting thousands of files simultaneously and causing metadata or I/O spikes. It can prioritize the oldest eligible segments, though file age never overrides eligibility rules.

## 22. Testing Segment Reclamation

Scenarios to test:

1. Retired segment with no reader/backup dependencies gets reclaimed.
2. Reader holding a lease causes GC to defer deletion.
3. Reader registers a lease concurrently with GC; no missed window occurs.
4. Reader process crashes; lease is verified inactive and cleaned up.
5. Active backup pin causes GC to defer deletion.
6. Incremental backup chain still depends on parent backup.
7. Verified independent backup copy releases live-segment dependency per catalog.
8. Uncommitted snapshot keeps source segments retained.
9. Crash after retire but before delete.
10. Crash after delete but before GC result/manifest update.
11. Directory sync fails after delete.
12. Old manifest generation still used by an active reader.
13. Legal hold or export job pins a segment.
14. `Files.delete` fails due to permissions, read-only volume, or open handle.
15. Repeated GC runs never delete new segments or reuse IDs.
16. Restoring backup after live segments were reclaimed.

Multi-process tests must run on the target filesystem. Two threads in one JVM are insufficient to prove cross-process `FileLock`/lease coordination. Process kills also do not fully simulate power loss or device caches.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting segments right after compaction | Old readers cannot read | Use leases/epochs and grace periods |
| Checking only the latest manifest | Misses older reader generations | Track reader pins or leases |
| Deleting before snapshot commits | Loses recovery source | Commit and verify snapshot first |
| Ignoring incremental backup chains | Backups cannot restore | Check dependency graph and retention |
| Creating backup pin after copy completes | GC may delete while backup reads | Register pin before reading |
| Using PID as the sole lease ID | PID reuse causes misidentification | Use nonces and process start identity |
| Deleting leases on simple timeouts | May delete segments of paused readers | Use locks/fencing or safe TTL rules |
| Treating `Files.delete` success as directory durable | Namespace may be unsynced per policy | Platform-specific directory sync |
| Deleting the coordination lock file | Processes may lock distinct file objects | Keep the coordination lock file stable |
| Ignoring catalog/backup errors | Deletes with unknown dependencies | Fail closed and retry later |

## 24. Design Checklist

- [ ] Segment is sealed and no writer appends to it.
- [ ] New snapshot committed, checksum and checkpoint verified.
- [ ] New manifest generation no longer references the segment.
- [ ] Old readers exited the generation or released leases.
- [ ] New readers blocked from registering on retired segments.
- [ ] No journal/recovery transaction needs the segment.
- [ ] Backup catalog confirmed no remaining pins or dependency chains.
- [ ] Replacement backup restore-tested if policy requires.
- [ ] No legal hold, export, repair, or audit task uses the segment.
- [ ] GC intent recorded before deletion.
- [ ] Delete and directory durability handled per platform.
- [ ] Delete/sync failures leave retryable, recoverable state.
- [ ] GC is idempotent and never deletes new generations.
- [ ] Metrics, deferral-reason logs, and multi-process tests exist.

## 25. Self-Check

1. Why is a new manifest no longer referencing a segment still insufficient for deletion?
2. Which race between lookup and compaction do reader leases solve?
3. Why must readers register a lease before opening or using a segment?
4. How does a full-copy backup differ from hard-link/deduplicated backups regarding dependencies?
5. Why can an incremental backup chain keep a parent backup alive longer than its own retention?
6. Which conditions must hold before a segment reaches `ELIGIBLE_FOR_GC`?
7. Why should retire and physical reclaim be separated into two phases?
8. If deletion succeeds yet directory sync fails, how must GC handle it?
9. How do fencing tokens help stop stale readers/owners?
10. Why should a standalone timestamp or PID not be used to decide a lease is dead?

Delete old segments only after every dependency is resolved: old readers have exited the generation, replacement snapshots have committed, manifests and journals no longer reference them, backup chains remain restorable, and no operational task is using the data. Separating retire from reclaim, registering reader/backup pins prior to use, and recording GC intent before deleting make the operation crash-recoverable. Whenever dependency status is unknown, retaining the segment and retrying later is safer than premature deletion.
