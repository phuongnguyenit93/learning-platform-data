# Safely Reclaiming Old Data Generations and Segments

File stores frequently generate multiple data generations and segments throughout their operational lifecycle. A snapshot creates a new generation; compaction replaces old segments with merged ones; migrations produce new formats; ongoing backups and readers may still need earlier generations. If files are deleted simply because they are no longer the newest or are older than a few days, the application can mistakenly delete data still referenced by readers, recovery, backups, or transactions.

**Safe reclamation** is the process of determining which data is no longer reachable from any valid state, waiting for all readers/writers that might still use that data to finish, and only then deleting it. Three points in time must be distinguished: data is no longer selected as current state; data is no longer referenced by anyone; and data is actually permitted to be deleted. These three points do not necessarily occur simultaneously.

A reliable design combines manifests/pointers, generation-to-segment reference relationships, reader leases or epochs, grace periods, inter-process ownership, and two-phase garbage collection. The workflow must be resumable after crashes, never delete newly published files, and never depend solely on file modification times.

## Why Can't Old Files Be Deleted Right After Publish?

Suppose `CURRENT` has just switched from `gen-010` to `gen-011`. A writer might assume `gen-010` is old and delete it immediately. Yet a reader that opened `gen-010` before the cutover may still be reading that generation's index or segments. If files are deleted before the reader finishes:

- On some operating systems, open handles can still read after unlink; however, the reader's next file open will fail.
- On Windows, delete or rename may be denied while handles are open depending on sharing modes.
- Readers may hold pathnames rather than file handles.
- Transaction recovery or a backup may not have opened the file yet yet still need it.
- A new snapshot may reference segments shared with the old snapshot.

Thus, publishing a new generation changes only the active state. It does not prove the old generation has no remaining users.

## Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| Generation | A consistent version of the dataset | gen-011 |
| Segment | Data file belonging to one or more generations | log-000087.dat |
| Manifest | Describes generation, files, and dependencies | manifest-gen-011 |
| Root/current pointer | Points to the active generation | CURRENT |
| Reference/reachability | A valid state still needs the file | manifest, snapshot, backup |
| Reader lease | Proof a reader is still using a generation | lease reader-42 |
| Epoch | Monotonically increasing generation number for fencing | epoch 119 |
| Retired | No longer active but not yet eligible for deletion | gen-010 |
| Reclaimable | Passed all safety conditions for deletion | gen-007 |

A segment can be shared across multiple generations. For instance, snapshot `gen-011` can retain immutable segments from `gen-010` and add only one new segment. In that case, `gen-010` is no longer active yet some of its segments remain reachable from `gen-011`. Reclaiming by generation name or parent directory without checking references would mistakenly delete shared data.

## Directory and Manifest Model

An illustrative layout:

~~~text
store/
  CURRENT
  manifests/
    gen-010.manifest
    gen-011.manifest
  generations/
    gen-010/
      snapshot.bin
      index.bin
    gen-011/
      snapshot.bin
      index.bin
  segments/
    log-000087.dat
    log-000088.dat
    log-000089.dat
  gc/
    gc-epoch-119.plan
    gc-epoch-119.progress
  readers/
    reader-42.lease
~~~

A manifest should clearly record:

- Store ID and generation ID.
- Parent/base generation if using incremental snapshots.
- List of segment IDs and digests.
- Index, snapshot, catalog, and dependent metadata files.
- Checkpoint sequence/offset.
- Schema/format version.
- Publish state and transaction ID.

Manifests must be verified by checksum or signature per threat model. Filenames alone do not prove which generation content belongs to. If two generations reference the same segment, the catalog must represent shared ownership or GC must compute reachability across all retained manifests.

`CURRENT` must be published via the atomic, durable protocol defined for the storage engine. The garbage collector must never infer the active generation from the file with the newest timestamp or highest sequence number.

## Determining Reachability

A file becomes a reclamation candidate only when no reference path from any valid root remains. Roots typically include:

- `CURRENT` and the active generation.
- Previous generations still within the rollback window.
- Snapshots currently used for recovery.
- Backups or replication checkpoints still within retention.
- Migrations running or ready to commit.
- Open transactions and journals needed for replay.
- Valid reader leases/epochs.
- Export, restore, or scrub jobs pinning a generation.
- Legal holds or retention policies requiring data retention.

Manifests can be modeled as a graph:

~~~text
              CURRENT
                 |
                 v
              gen-011 ---------> snapshot-011
                 |                    |
                 +-----> log-087 <----+
                 |
                 +-----> log-088

       rollback root
             |
             v
          gen-010 ---------> log-087
             |
             +------------> log-086

  reader lease reader-42 -----> gen-010
~~~

In this example, `log-087` remains reachable from `gen-011` and `gen-010`; `log-086` is reachable only from `gen-010`. Once `gen-010` exits rollback retention and `reader-42` finishes, `log-086` can become a candidate. `log-087` must still be retained because the active generation uses it.

Mark-and-sweep algorithm:

1. Collect the valid root set at a GC epoch.
2. Traverse manifests and dependencies to mark every reachable generation/file.
3. List files belonging to the store that are unmarked.
4. Place those files into the candidate set without deleting immediately.
5. Wait the grace period and verify reader/transaction pins.
6. Re-snapshot the root set or verify epoch to detect new publishes.
7. Delete candidates only if still unreachable and unpinned.

If manifests or catalogs are unreadable, files missing from the graph must never be treated as orphans. Whenever reachability cannot be determined, GC must halt or fall back to report-only mode.

Do not use reference counts as the sole source of truth. A crash can occur after creating a reference before incrementing the count, or after removing a reference before decrementing the count. Drifted counts can leak data or cause premature deletion. Reference counts can prioritize candidates, but before reclaiming you must still verify the manifest/root graph and reader pins. Even if the format updates reference counts transactionally alongside the manifest, they still require reconciliation during recovery.

## Two Phases: Retire Then Reclaim

Do not delete immediately when a generation leaves `CURRENT`. Use two phases:

### Phase 1: retire

- Publish the new generation.
- Mark the old generation `RETIRED` in the catalog/GC journal.
- Record retirement timestamp, epoch, manifest digest, and reason.
- Stop issuing new reader leases for the old generation, except for authorized rollback/maintenance operations.
- Keep all files so current readers can finish.

### Phase 2: reclaim

- Wait the minimum grace period.
- Verify no reader leases, transaction pins, or backup/restore jobs remain.
- Recompute reachability from the latest root set.
- Generate a durable GC plan.
- Delete candidate files one by one per plan.
- Record progress so cleanup can resume after crashes.
- Verify remaining roots are still readable.

Retire is a logical state change; reclaim is physical deletion. Separating the two phases gives operations time to observe, roll back, or investigate before losing old data.

## Reader Pins: How to Know Readers Are Finished

Readers typically open a generation at a point in time and read multiple files over a duration. GC needs to know which readers might still reference old data.

Common strategies:

### Reader lease

When a reader opens a generation, it registers a lease containing:

- Unique reader ID.
- Process ID/instance ID.
- Generation ID or epoch.
- Start timestamp.
- Heartbeat/expiry.
- Fencing info, if any.

When the reader closes, it deletes or ends the lease. If the process crashes, the lease expires after an interval. However, expiry is safe only if the reader cannot continue using files after lease expiration. A long-paused process can wake up after GC has deleted files.

Therefore, leases require fencing: each lease carries a token/epoch; before continuing operations that can cause side effects, the reader must verify its token is still valid. For readers only reading immutable files, GC can use a stronger lock-based pin/unpin protocol or open handles, provided filesystem semantics are understood.

### Shared/exclusive lock

Readers hold shared locks on a generation lock file; GC requires an exclusive lock before reclaiming. This works only if every process obeys the same protocol and the provider/FileStore supports the required semantics. `FileLock` is advisory and does not stop processes that ignore locks; network filesystems may behave differently.

### Epoch-based reclamation

Each generation publish increments an epoch. Readers record the epoch at pin time. GC reclaims objects retired at epoch E only once all active readers have epochs greater than E or have exited. This mirrors read-copy-update (RCU): writers publish a new version, old readers finish, and then the old version is reclaimed.

Epochs must be persisted and synchronized across processes. Never declare a process dead solely from a delayed heartbeat if that process could resume running and use old handles. Use fencing tokens or a supervisor guaranteed to stop old processes before reclaiming.

## Grace Periods and Clocks

A grace period is a waiting interval after retirement giving old readers time to finish. It is helpful but not sufficient proof on its own.

- Use a monotonic clock within a single process for durations; never use wall clocks shifted by NTP for internal timeouts.
- Persisted lease timestamps require rules handling clock skew across hosts.
- Never delete merely because file mtime is older than N days.
- If GC restarts, retirement timestamps must be durably stored; even then, re-verify leases and root sets.
- If readers have no bounded max duration, a finite grace period cannot prove readers have finished.

Grace periods should exceed the policy maximum reader duration plus headroom, but if reader duration cannot be bounded, use verifiable locks/pins instead of relying solely on time.

## GC Locking and Multi-Process Coordination

Two garbage collectors running simultaneously could build plans from different root sets, causing one collector to delete files the other still needs. Writers can also publish manifests while GC is marking.

A coordination protocol is required:

1. GC acquires a lock/coordinator token so only one collector drives sweeping.
2. Writers publish generations with transaction IDs and monotonically increasing epochs.
3. GC snapshots the root set at epoch E.
4. GC marks reachability and writes a plan carrying epoch E.
5. Before deleting, GC verifies the current epoch and root set contain no new references to candidates.
6. If a new publish or lease could pin a candidate, abort/recompute the plan.
7. GC deletes only while holding valid ownership/fencing tokens.

A simple approach has writers and GC share a coordinator lock around publishing and sweep decisions. Do not hold an exclusive lock across long file reads/writes if it stalls workloads; snapshot the root set and revalidate right before each delete batch.

The final synchronization point must span both candidate revalidation and deletion: writers must not publish a new manifest referencing a candidate between those two steps. Hold the coordinator lock for a short delete batch, or use a fencing/epoch protocol ensuring writers only reference `LIVE` objects. Simply checking the epoch, releasing the lock, and then deleting is insufficient because a writer could publish right after the check.

`FileLock` on a stable lock file can coordinate processes on local filesystems, but the lock file must never be deleted/recreated while in use. All writers/GC must obey it. Across multiple hosts or network shares, use a fenced coordinator or single storage service.

## GC Journal: Making Cleanup Resumable After Crashes

Deleting multiple files is not atomic. A process can stop after deleting half the candidates. The journal should record:

- GC run ID and epoch.
- Root set digest or manifest version.
- Candidate path/ID and expected file identity/digest.
- Reason the file is no longer reachable.
- State: `PLANNED`, `DELETE_STARTED`, `DELETED`, or `SKIPPED`.
- Timestamps and any errors.

Example:

~~~text
GC_BEGIN run=gc-119 epoch=119 rootsDigest=...
MARK_DONE run=gc-119 files=1204
CANDIDATE run=gc-119 file=log-086.dat expectedGeneration=gen-010
DELETE_STARTED run=gc-119 file=log-086.dat
DELETED run=gc-119 file=log-086.dat
GC_PAUSED run=gc-119 reason=process_restart
~~~

On restart:

- Read the journal up to the last complete record.
- Re-acquire the GC lock/fencing token.
- Verify current epoch and root set.
- For `DELETE_STARTED`, check whether the file still exists and remains the expected candidate.
- If the file is already gone, record `DELETED`; if still present but no longer safe to delete, record `SKIPPED` and recompute reachability.
- Continue remaining candidates.

Cleanup must be idempotent: re-running must not delete a newly created file sharing the same name. Identify candidates by generation/file ID and `fileKey`/digest where possible, not pathname alone.

## Java Example: Pinning Generations with a Lock File

The example below illustrates a simple protocol on a `FileStore` supporting shared/exclusive `FileLock`. Readers acquire a shared lock before using a generation; GC attempts a non-blocking exclusive lock. If the lock cannot be acquired, GC defers reclamation. All readers and GC must use the same stable lock file.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class GenerationLease implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    private GenerationLease(FileChannel channel, FileLock lock) {
        this.channel = channel;
        this.lock = lock;
    }

    static GenerationLease acquireReader(Path lockPath)
            throws IOException {
        FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
        try {
            FileLock lock = channel.lock(0L, Long.MAX_VALUE, true);
            return new GenerationLease(channel, lock);
        } catch (IOException | RuntimeException failure) {
            channel.close();
            throw failure;
        }
    }

    static boolean canReclaim(Path lockPath) throws IOException {
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {
            try (FileLock lock = channel.tryLock()) {
                return lock != null;
            } catch (java.nio.channels.OverlappingFileLockException busy) {
                return false;
            }
        }
    }

    @Override
    public void close() throws IOException {
        try {
            if (lock.isValid()) {
                lock.release();
            }
        } finally {
            channel.close();
        }
    }
}
~~~

This example works only when the provider supports shared locks and every process obeys. On some providers, shared locks upgrade to exclusive or are unsupported; `tryLock` can throw `OverlappingFileLockException` within the same JVM. Production code must catch provider-specific errors and never interpret I/O errors as "no readers remain".

Lock files must be created once inside a trusted managed directory and retain constant identity. Never delete a lock file while readers or GC might open it; if deleted and recreated, two processes could lock different file objects under the same pathname.

This example assumes the lock file was provisioned with the generation. If the lock file is missing, `open` must fail and GC must preserve the data for investigation; never recreate it with `CREATE` because another process might hold a handle to the unlinked old lock file. Within the same JVM, Java also forbids overlapping `FileLock` instances on the same file, even shared ones; use a process-level shared lock with an in-JVM reader counter, or an internal coordinator so multiple readers pin the generation under one lock.

This simple protocol locks the entire generation. For per-segment locking, use a stable lock file per segment or an ID-based coordinator. Never lock the data file itself and delete it while locked if the OS restricts unlink/rename behavior.

## Java Example: Checked Candidate Deletion

The following code shows basic checks before deleting a candidate file. It does not replace the GC coordinator, root revalidation, or `SecureDirectoryStream` under a threat model with attackers mutating directories concurrently.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Objects;

record ReclaimCandidate(
    Path path,
    Object expectedFileKey,
    long expectedSize
) {}

final class CandidateDeleter {
    static boolean deleteIfUnchanged(
            Path trustedRoot,
            ReclaimCandidate candidate) throws IOException {

        Path root = trustedRoot.toRealPath();
        Path path = candidate.path().toAbsolutePath().normalize();
        if (!path.startsWith(root) || path.equals(root)) {
            throw new IOException("Candidate is outside storage root");
        }

        rejectSymlinkComponents(root, root.relativize(path));
        BasicFileAttributes attrs = Files.readAttributes(
            path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        if (!attrs.isRegularFile() || attrs.isSymbolicLink()) {
            throw new IOException("Candidate is not a regular file");
        }
        if (attrs.size() != candidate.expectedSize()
                || candidate.expectedFileKey() == null
                || !Objects.equals(
                    attrs.fileKey(), candidate.expectedFileKey())) {
            throw new IOException("Candidate has changed");
        }

        // Caller must hold the GC lock and re-verify reachability right before this.
        Files.delete(path);
        return true;
    }
}
~~~

This is an extra check example, not TOCTOU-proof: the pathname can be swapped between `readAttributes` and `delete`. On directories an attacker can modify, use relative delete operations on an opened `SecureDirectoryStream` and restrict parent permissions. In production, before deleting, verify the candidate remains unreachable, has no leases/pins, and the GC token is valid. If any check cannot be performed, keep the file.

The example also assumes the candidate directory is managed solely by a trusted service. `rejectSymlinkComponents` is a pathname check and still has a race; if the threat model allows other processes to swap parent directories concurrently, use it only to catch misconfigurations and switch to relative deletion through a pinned directory handle.

## Deleting Generations with Shared Segments

When a generation is retired, never delete every segment directory it ever referenced. Perform:

1. Read manifests of all retained generations.
2. Compute the set of still-reachable segment IDs.
3. Read the retired generation's manifest to identify its exclusive segments.
4. Mark as candidates only segments outside the reachable set.
5. Verify backup/rollback retention no longer needs the segments.
6. Delete candidates per GC plan.
7. Delete the retired generation's snapshot/index/manifest last if no other root references them.

If the retired generation's manifest is the sole record of which segments need cleanup, keep the manifest until the GC journal records completion. Never delete metadata before finishing the sweep.

## Retention, Backups, and Legal Holds

Retention policy is part of the root set, not just a cron job deleting old files. Examples:

- Keep the 3 most recent generations.
- Keep the last snapshot of each day for 30 days.
- Keep weekly backups for 12 weeks.
- Keep generations serving readers or migrations.
- Keep data under legal hold until explicitly released.

These milestones are illustrative. Distinguish time-based retention from reachability. A 60-day-old generation must still be kept if `CURRENT` or a backup references it; a 2-day-old segment can be reclaimed if proven unreferenced and allowed by policy.

Backups on another volume may have a separate catalog. If a backup is merely a hard link or reflink to source files, deleting the source can have filesystem-dependent semantics; verify how snapshots/clones work. Never assume copy-on-write clones, hard links, and independent copies share identical lifecycles.

## When Must GC Stop?

GC should fail closed and preserve files when:

- `CURRENT` or manifests are unreadable/unverifiable.
- The root set might change yet no lock/fencing token can be acquired.
- It is unknown whether a reader lease is alive or the process is paused.
- Epochs or journals conflict.
- Candidate `fileKey`/size/digest mismatches the plan.
- File paths involve symlinks, junctions, or out-of-policy mounts.
- Backups/restores/replication are not confirmed complete.
- Uncommitted transactions or migrations exist.
- `FileStore` reports errors or `delete` returns an unclassified error.

Never delete files simply because GC cannot read metadata. Never interpret a missing lease file as reader completion unless the lease protocol guarantees durability and fencing.

## Metrics and Operations

Track at least:

- Counts of `ACTIVE`, `RETIRED`, `CANDIDATE`, and `RECLAIMED` generations/segments.
- Total reclaimable bytes and deleted bytes.
- Age of oldest candidate.
- Active reader leases and overdue leases.
- Paused, retried, or failed GC runs.
- Duration of mark, revalidate, sweep, and cleanup.
- Files skipped due to file identity changes.
- Bytes retained due to rollback/backups/legal holds.
- Free space and data growth rate.

Do not alert only when disk is nearly full. If GC is continuously blocked by reader pins or manifest errors, storage can grow until exhausted. Alerting on candidate age, reclaimable bytes, and GC progress catches issues early.

## Testing Crashes and Races

Important test cases:

1. Reader pins `gen-010`, writer publishes `gen-011`; GC does not delete `gen-010` while the lease holds.
2. Reader finishes; after the grace period, GC recomputes reachability and reclaims `gen-010`.
3. `gen-011` still references `log-087` from `gen-010`; GC keeps `log-087`.
4. Rollback window remains valid; old generation is kept.
5. Backup or migration pins segment; GC does not delete segment.
6. Crash after retire before GC plan; restart builds a new plan.
7. Crash after `DELETE_STARTED` before `DELETED`; restart verifies file and resumes idempotently.
8. Crash mid-sweep; already-deleted files do not break retry runs.
9. Writer publishes new generation during mark; epoch mismatch forces GC to revalidate/restart.
10. Two GC processes run simultaneously; lock/fencing lets only one sweep.
11. Lease expires while reader is paused; fencing stops the old reader from using reclaimed data.
12. Candidate pathname replaced with a symlink or different file; deleter rejects.
13. `FileKey` missing or changed; GC keeps candidate for investigation.
14. `CURRENT` or manifest corrupt; GC stops without guessing orphans.
15. Disk full or permission denied during cleanup; journal enables retries.
16. Windows blocks deleting open files; GC defers and retries after handle closes.
17. Network filesystem has different lock semantics; integration tests verify or policy disables automatic GC.

After each fault injection, restart the process and verify every reachable generation remains readable, checksums match, `CURRENT` points to the right generation, and the GC journal resumes cleanly.

## Safe Reclamation Procedure

1. **Snapshot root set:** read `CURRENT`, manifests, backups, migrations, transactions, and reader pins.
2. **Compute reachability:** mark referenced generations, segments, and metadata.
3. **Retire:** record the generation is no longer active with epoch and manifest digest.
4. **Wait grace period:** let old readers finish per policy.
5. **Fence and lock:** acquire GC ownership and verify writer/reader protocol.
6. **Revalidate:** re-snapshot root set, leases, and epoch before sweeping.
7. **Hold publish barrier:** synchronize with writers across revalidation and batch deletion so no new reference slips in.
8. **Build plan:** record candidate ID, file identity, expected metadata, and state.
9. **Sweep in batches:** delete via safe directory handles where needed, persisting progress durably.
10. **Verify:** check remaining roots and shared files still exist.
11. **Finalize metadata:** delete old manifests/indexes last once no dependencies remain.
12. **Monitor:** report reclaimable bytes, skipped files, leases, and GC lag.

## Conclusion

Safely reclaiming old generations and segments is a reachability and reader-lifecycle synchronization problem, not a file-age deletion problem. Treat `CURRENT`, rollback windows, backups, migrations, transactions, and reader leases as roots; mark all dependencies before creating candidates. Separate retirement from reclamation, use grace periods alongside verifiable locks/epochs/fencing, and maintain a GC journal so sweeps resume idempotently after crashes. Whenever manifests, leases, file identities, or ownership are unclear, preserve files and halt GC. Delete only when candidates remain unreachable right before deletion and every reader/writer that could use them is fenced or confirmed finished.
