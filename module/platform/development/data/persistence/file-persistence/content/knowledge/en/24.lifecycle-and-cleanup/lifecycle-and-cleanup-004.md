# Identifying Files Still Referenced by Readers, Indexes, or Backups

A file no longer pointed to directly by the `CURRENT` path is not necessarily safe to delete. Readers may still be using an older generation; indexes may hold offsets pointing into a segment; backups may reference shared blobs; preparing transactions may not yet have published their manifests; or a restore process may be reading a snapshot. If cleanup inspects only filenames, file age, or the current directory, it can delete data that is still required.

To clean up safely, reference relationships among manifests, generations, segments, blobs, indexes, readers, and backups must be modeled. Live objects start from protected roots; every file reachable from those roots must be preserved. Only artifacts proven unreachable, with no active leases, and past their grace period are eligible for reclamation.

This lesson presents how to determine whether files remain referenced in Java file-based persistent storage. The focus is on reference graphs, reader pins/leases, index and backup roots, coordinating publishers with the garbage collector, handling stale leases, crash-resumable cleanup, and testing to prove no needed data is deleted by mistake.

## 1. Why Can't We Delete Based Solely on CURRENT?

Suppose `CURRENT` has just switched from generation 40 to generation 41:

~~~text
CURRENT -> generation-41

generation-40:
  accounts/A -> blob-A
  accounts/B -> blob-B

generation-41:
  accounts/A -> blob-C
  accounts/B -> blob-B
~~~

Generation 40 is no longer the current generation, yet:

- A reader started before `CURRENT` changed may still be reading generation 40.
- An active index may contain offsets into segments belonging to generation 40.
- A backup may store the generation 40 manifest.
- A snapshot supporting a restore may still be incomplete.

Deleting generation 40 or `blob-A` immediately after switching `CURRENT` can break those consumers mid-operation. No longer being referenced by `CURRENT` removes only one root; it does not prove all other reference paths have disappeared.

## 2. Distinguishing Files, Artifacts, and Logical Objects

A physical path can represent several roles:

| Object | Example | Reference relationship |
|---|---|---|
| Pointer | CURRENT | Points to the current manifest |
| Manifest | generations/gen-41/manifest.json | Points to segments, blobs, and indexes |
| Segment | segments/seg-008.log | Contains records or blob references |
| Blob | blobs/ab/abcdef... | Holds immutable content |
| Index | indexes/index-41.bin | Points to generation/segments and offsets |
| Reader lease | leases/reader-123 | Pins the generation being read |
| Backup manifest | backups/backup-2026-12-09.json | Retains generations and artifacts needed for restore |
| Transaction record | transactions/tx-9.json | Retains candidates being prepared or committed |

Cleanup must operate on logical objects and reference relationships. A file is merely a byte container; whether it can be deleted depends on whether any root still needs it.

## 3. Reference Graph and Reachability

The data store can be modeled as a directed graph:

~~~text
                         CURRENT
                            |
                            v
                    Manifest gen-41
                      /     |     \
                     v      v      v
                  Index   Segment  Blob-C
                    |        |
                    v        v
                 Segment  Blob-B

Reader lease gen-40 ----> Manifest gen-40
Backup manifest --------> Manifest gen-40
Transaction PREPARED ---> Candidate gen-42
~~~

An artifact is live if a path exists from at least one valid root to that artifact. Roots are operationally meaningful starting points, such as:

- Active `CURRENT`.
- Generations pinned by readers.
- Committed backups still within retention.
- Active transactions or candidates needed for recovery.
- Indexes currently used by readers.
- Running snapshot/replication/export jobs.
- Restore jobs with registered data sources.

Garbage collection (GC) marks all nodes reachable from roots and reclaims only unmarked nodes, after handling synchronization and grace periods.

## 4. Identifying Authoritative Roots

Roots must come from metadata governed by an explicit update protocol. Never infer a root solely from directory existence.

| Root | Required evidence | When root can be dropped |
|---|---|---|
| CURRENT | Valid pointer, matching manifest digest | After new pointer is published and verified |
| Reader | Valid lease/pin | Reader completes and lease is safely revoked |
| Index | Index manifest active or pinned | New index published and old readers finish |
| Backup | Committed backup catalog/manifest | Past retention with no restore/hold |
| Transaction | Non-terminal journal state or recovery needs it | Verified COMMITTED/ABORTED and cleanup allowed |
| Replication/export | Active job or checkpoint | Destination verified and job completed |

If no trustworthy catalog exists to identify roots, halt automatic cleanup or clean only staging areas with definite ownership. Guessing roots turns GC into deletion of valid data.

## 5. Manifests Must Fully Describe References

A manifest should list every artifact needed to read a generation:

~~~json
{
  "manifestVersion": 1,
  "generation": "gen-41",
  "parentGeneration": "gen-40",
  "segments": [
    {
      "path": "segments/seg-008.log",
      "sha256": "..."
    }
  ],
  "blobs": [
    {
      "id": "ab/abcdef...",
      "size": 4096,
      "sha256": "abcdef..."
    }
  ],
  "index": {
    "path": "indexes/index-41.bin",
    "generation": "gen-41",
    "sha256": "..."
  }
}
~~~

Readers should not list directories and guess which files belong to a generation. They read only artifacts confirmed by the manifest. GC likewise follows this list when marking reachability.

Manifests need versions, checksums, entry count limits, and path rules. If one artifact can reference another, the schema must represent that edge explicitly.

## 6. Blobs Shared Across Multiple Generations

With content-addressed storage, multiple manifests can point to the same blob:

~~~text
gen-40 manifest ----+
                    +----> blob-B
gen-41 manifest ----+
                    |
backup manifest ----+
~~~

`Blob-B` may be deleted only when no generation, backup, transaction, index, or reader needs it. Never delete blobs by the generation directory that originally owned them, since blobs may already be shared.

Blob names are typically content digests. When GC marks them, validate IDs and paths against formatting rules; never accept arbitrary paths from a manifest without verifying they reside within the data root.

## 7. Readers Must Pin Generations Before Use

A reader typically performs:

1. Read `CURRENT`.
2. Open manifest.
3. Read segments and blobs.

If GC runs between step 1 and step 3, the old generation might be deleted before the reader opens the files. Thus, readers must register pins in coordination with GC.

The rule is: register the pin before GC can conclude a generation has no roots. The reader holds the pin throughout snapshot usage and releases it afterward.

~~~text
Reader                         GC
------                         --
Acquire coordination lock
Read CURRENT
Create and lock lease
Release coordination lock
Use generation
                               Acquire coordination lock
                               Enumerate active leases
                               Mark pinned generations
                               Sweep unmarked artifacts
                               Release coordination lock
Release reader lease
~~~

If a reader reads `CURRENT` first and registers its lease afterward without a coordination lock, a race window opens: GC could delete the generation between those two operations.

## 8. What Information Should a Reader Lease Contain?

A lease should record enough metadata for GC to know which object it pins:

~~~json
{
  "leaseVersion": 1,
  "leaseId": "reader-7c2",
  "processId": "pid-8421",
  "generation": "gen-40",
  "manifestSha256": "...",
  "createdAt": "2026-12-09T04:00:00Z",
  "heartbeatAt": "2026-12-09T04:02:00Z"
}
~~~

Fields:

- `leaseId`: unique identifier for the read session.
- `processId` or `instanceId`: aids diagnostics.
- `generation`: snapshot being pinned.
- `manifest` digest: identifies exact generation content.
- `createdAt` and `heartbeatAt`: support lease monitoring.
- `leaseVersion`: metadata version.

Do not write secrets or business data into leases. Lease files are coordination metadata only and do not replace manifests or data checksums.

## 9. FileLock for Long-Lived Leases

One filesystem implementation creates a dedicated lease file and holds a `FileLock` on it for as long as the reader uses the generation. GC tries to acquire the lock:

- If the lock cannot be acquired, the lease is held by a cooperating process; treat the generation as pinned.
- If the lock succeeds, no holder holds the lock per protocol; GC can verify the lease is stale.

Reader side example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class ReaderLease implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    private ReaderLease(FileChannel channel, FileLock lock) {
        this.channel = channel;
        this.lock = lock;
    }

    static ReaderLease acquire(Path leasePath) throws IOException {
        FileChannel channel = FileChannel.open(
                leasePath,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
        try {
            FileLock lock = channel.lock();
            return new ReaderLease(channel, lock);
        } catch (IOException | RuntimeException failure) {
            channel.close();
            throw failure;
        }
    }

    @Override
    public void close() throws IOException {
        try {
            lock.release();
        } finally {
            channel.close();
        }
    }
}
~~~

This covers lock holding only, not the full protocol. The reader must create the lease and write metadata under the coordination lock before using the generation; the lease file must have a unique name. On close, the reader releases the lock and closes the channel; only then can GC reclaim stale lease files per policy.

`FileLock` behavior depends on the provider and filesystem. Within the same JVM, an overlapping `tryLock` can throw `OverlappingFileLockException` rather than returning `null`; GC must treat this as an active lease. All processes must obey the same protocol. Advisory locks do not stop an arbitrary program from modifying or deleting files. On network filesystems or providers without inter-process lock guarantees, use an external coordinator or keep generations with conservative retention; never assume `FileLock` behaves identically across all mounts.

GC lease check example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean isLeaseActive(Path leasePath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            leasePath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        try {
            FileLock probe = channel.tryLock();
            if (probe == null) {
                return true;
            }
            probe.release();
            return false;
        } catch (OverlappingFileLockException activeInThisJvm) {
            return true;
        }
    }
}
~~~

GC must hold the coordination lock while checking leases and deciding whether a root can be dropped. If `tryLock` throws `IOException` or the provider cannot verify, treat the lease as `UNKNOWN` and keep the generation. When the lock probe succeeds, no holder holds the lease per protocol; delete stale lease metadata only after verifying the transaction/reader is no longer active. Lease names must be unique and never reused.

## 10. Coordination Lock Between Readers and GC

Reader leases are safe only if lease creation is coordinated with GC. A stable coordination lock can be used:

1. Reader acquires coordination lock.
2. Reader reads `CURRENT` and verifies pointer/manifest.
3. Reader creates a unique lease file, writes generation and digest, and forces required metadata.
4. Reader acquires the lease lock.
5. Reader releases coordination lock.
6. Reader uses generation.
7. When done, reader releases lease lock and closes channel.

GC:

1. Acquires the same coordination lock.
2. Lists registered lease files.
3. Probes each lease lock.
4. Held leases are treated as active roots.
5. Stale leases are verified and handled per policy.
6. Marks graph from all roots.
7. Sweeps while preventing root changes or revalidating before each batch.

The coordination lock must have a stable path, never renamed or deleted while processes might hold it. When using `FileLock`, use a local JVM mutex as well to avoid threads acquiring overlapping locks simultaneously.

## 11. Reader Pins When Using Memory-Mapped Files

`MappedByteBuffer` has a different lifetime from `FileChannel`. Closing the channel does not immediately unmap the mapping; the buffer can hold file-backed memory until it becomes unreachable and JVM GC runs.

If readers use memory mapping:

- Hold the reader lease for as long as the mapping can be accessed.
- Do not release the lease just because a request returned a response if the buffer stays in a cache or view.
- Never truncate old generations while mappings are alive.
- Do not assume assigning `null` unmaps immediately in Java 21.
- If mapping completion cannot be determined, retain the generation or use `FileChannel` read/write for paths requiring deterministic cleanup.

A lease is an application-level contract. It holds only when every buffer/view stays within the lifetime guarded by the lease.

## 12. Indexes Can Hold References to Underlying Data

Indexes typically hold keys, offsets, segment IDs, or blob IDs rather than payloads:

~~~text
index-41:
  account-A -> segment-8, offset 1200
  account-B -> segment-8, offset 9400
~~~

While `index-41` is used by readers, `segment-8` must continue to exist. When an index is rebuilt from a new generation, the old index can be dropped once its reader pins finish.

An index manifest should record:

- Data generation from which the index was built.
- Referenced segment/blob IDs.
- Index schema version.
- Checksum.
- State: `BUILDING`, `PUBLISHED`, or `RETIRED`.

Never use generation 41's index to access generation 42 merely because key names match. Index and data snapshot must belong to the same generation or have a verified compatible mapping.

## 13. Rebuildable Indexes Do Not Mean Source Data Can Be Deleted

If an index is rebuildable, GC can delete the old index once no readers use it. However, the segments the index points to must still be retained if:

- Old readers are using that index.
- Backups need the segments.
- A generation is retained for rollback.
- Recovery or audit needs history.

If an index is a derived artifact with no remaining roots, the index can be dropped first. Deleting an index does not automatically make its segments garbage if other roots reference them.

## 14. Backups Are Independent Roots

A backup manifest must retain all artifacts required to restore:

~~~text
backup-2026-12-09
  -> manifest gen-40
       -> segment-8
       -> blob-A
       -> blob-B
       -> index metadata (if needed)
~~~

Completed backups still within retention are roots, even after `CURRENT` has moved forward through many generations. GC must read backup catalogs/manifests and mark every artifact needed for restore.

A backup becomes a root only once published complete, yet an in-progress backup needs its own transaction/lease to pin the source generation from read start until the backup manifest commits.

## 15. GC-Safe Backup Workflow

Backups should:

1. Acquire the coordination lock.
2. Read `CURRENT` and verify the manifest.
3. Create a backup lease pinning the generation and manifest digest.
4. Release the coordination lock.
5. Copy segments/blobs or create a snapshot via supported mechanisms.
6. Verify checksums, sizes, and reference lists.
7. Write the backup manifest to staging.
8. Force and publish the backup manifest.
9. Mark backup `COMPLETE` in the catalog.
10. Release the source lease after backup completion.

If a backup fails mid-run, the lease must be held until the job is confirmed aborted and staging artifacts are handled. Never let GC delete sources merely because a partial backup file was created.

A backup on separate storage remains a logical root in the backup catalog. If the backup is self-contained with all bytes copied, the source lease only needs to exist during copying and verification; after the backup is `COMPLETE`, GC on the source volume does not need to keep source blobs solely for the off-volume backup's retention. If the backup shares content-addressed blobs or references source files directly, those blobs/files remain roots until the backup expires or is converted into a self-contained copy. The catalog must explicitly state whether a backup is self-contained or shared-reference so GC makes the right decision.

## 16. Backup Retention and Legal Holds

A backup may expire by schedule yet still require retention due to:

- Legal holds or audit requirements.
- Open restore incidents.
- Being selected as a test verification baseline.
- Unconfirmed replication.
- Post-rollback reconciliation workflows.

Catalogs should have states `RETAINED`, `EXPIRED`, `HELD`, `RESTORING`, and `DELETING`. GC drops backup roots only when policy permits and no hold or restore lease exists.

Do not infer backup expiration solely from filenames or timestamps. Decisions must rely on authoritative catalog metadata.

## 17. Preparing Transactions Are Also Roots

Writers may have written some blobs without yet publishing the manifest. Those blobs are not referenced by `CURRENT`, yet the transaction still needs them to commit or recover.

A transaction root may include:

- Transaction ID.
- Candidate generation.
- Staged manifest.
- Written blob IDs.
- Commit intent.
- Checkpoints and journal ranges.

GC must read the transaction journal or registry to retain artifacts of non-terminal transactions. Drop the root only after the transaction is confirmed `COMMITTED`, `ABORTED`, or resolved decisively by recovery.

Do not clean up staging by file age. Compactions can run for hours while old temporary files are still being written.

## 18. Mark-and-Sweep for the Data Store

General algorithm:

~~~text
1. Acquire GC coordination lock
2. Collect authoritative roots
3. Mark every artifact reachable from roots
4. Record mark epoch and candidate set
5. Verify roots have not changed
6. Sweep only unmarked, eligible artifacts
7. Persist GC result
8. Release lock
~~~

Marking traverses manifest, index, backup, and transaction metadata as a graph. Sweeping deletes only artifacts within GC-managed namespaces, never unknown or unrecognized files.

For large stores, the mark set can be stored off-heap or partitioned. Even if using Bloom filters for optimization, final deletion decisions must avoid false negatives; false positives in Bloom filters merely keep extra files, whereas false negatives can accidentally delete live data.

## 19. Why Two Phases or a Grace Period Are Needed

A mark pass may snapshot state while roots change. For example, a new backup may be created after GC reads the backup catalog but before GC deletes blobs. Without coordination, blobs newly referenced by the backup could be deleted.

Safeguards:

- Hold the coordination lock during root collection and sweeping.
- Or mark by epoch, then re-check roots under lock before deleting.
- Or move unmarked artifacts into quarantine first, waiting a grace period before deleting.
- Every operation creating new roots must register the root before reading or referencing artifacts.

Grace periods protect against recent transitions and transient visibility gaps caused by stale protocols. They do not substitute for root synchronization; simply waiting longer does not fix a race condition if a reader can register a pin after GC has deleted the file.

## 20. Two-Cycle GC and Quarantine

A conservative policy can use two cycles:

~~~text
GC cycle N:
  artifact unmarked
       |
       v
  move to quarantine / record candidate
       |
       v
  wait grace period
       |
       v
GC cycle N+1:
  re-read all roots
  verify still unreferenced
       |
       v
  delete
~~~

Quarantine can be a metadata state or a dedicated directory on the same filesystem. If renaming into quarantine, that step must also coordinate with readers/publishers and must not break recovery.

If a file becomes referenced again before deletion, restore its state or retain it. With immutable content-addressed blobs, candidates can be removed from quarantine and reused if paths/digests remain valid.

## 21. Preventing Races Between Publisher and GC

Publishers and GC both mutate or inspect the reference graph. The protocol must specify:

- Publishers write artifacts before manifests reference them.
- Publishers register transaction roots under the coordination lock or increment a root version per protocol before creating artifacts.
- Publishers force and verify artifacts before publishing.
- `CURRENT`/manifests are published per the commit protocol.
- GC sees transaction roots until terminal commit/abort.
- GC never deletes artifacts being prepared by transactions.

A simple global coordination lock makes correctness easy to prove at the cost of concurrency. Critical sections can be shortened by marking outside the lock, then taking the lock to re-verify the entire root set/candidates before sweeping. Use epochs or versions to detect changes during marking.

This rule applies to all root types: reader leases, backups, restores, replication/export jobs, publishing indexes, and transactions. If any component creates a root without passing the coordination gate or advancing a verifiable root version, GC cannot know a new reference just appeared. In that situation, never sweep candidates based on an old root snapshot.

## 22. Reference Counting vs. Mark-and-Sweep

Two common approaches:

| Approach | Advantage | Risk |
|---|---|---|
| Reference counting | Fast reference count lookup | Counters drift after crashes or non-transactional updates |
| Mark-and-sweep | Recomputed from roots and manifests; independent of accumulated counters | Requires scanning metadata and can take time |
| Hybrid | Counters optimize selection; periodic mark verifies | Must maintain reconciliation logic |

If reference counts are used, increments/decrements must happen atomically in the same transaction as manifest publication/removal. If a process crashes between the two operations, counts become wrong. Never delete a blob merely because its counter is 0 unless reconciled against the root graph.

Mark-and-sweep is generally easier to verify for file stores with immutable manifests. Reference counts can optimize prioritization while periodic marks serve as the source of verification.

## 23. Java: Checking Paths Stay Under Managed Roots

GC may delete only artifacts inside application-managed directories. Manifest paths must be checked before resolving:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveManagedPath(
        Path storageRoot, String relativePath) throws IOException {

    Path root = storageRoot.toAbsolutePath().normalize();
    Path relative = Path.of(relativePath);

    if (relative.isAbsolute()) {
        throw new IOException("Manifest path cannot be absolute");
    }

    Path resolved = root.resolve(relative).normalize();
    if (!resolved.startsWith(root) || resolved.equals(root)) {
        throw new IOException("Path escapes storage root");
    }
    return resolved;
}
~~~

`normalize`/`startsWith` checks alone do not eliminate symbolic links or TOCTOU. In environments with path-tampering risk, restrict directory write permissions, reject symlinks per policy, and verify file identity before deleting. Never use user-supplied paths directly in GC.

## 24. Java: Deleting Artifacts Idempotently

Once an artifact is proven unreachable and eligible for deletion:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteIfPresent(Path managedFile)
        throws IOException {
    return Files.deleteIfExists(managedFile);
}
~~~

`deleteIfExists` allows re-running the operation if the file was already deleted previously. However, it does not verify ownership, reachability, or file type. Those checks must occur before calling it.

When deleting a generation directory, process contents in order and record cleanup progress so recovery can resume after crashes. Never delete a directory merely because its generation name is lower than `CURRENT`.

## 25. Deleting by Manifest and Dependency Order

For a generation with no remaining roots:

1. Mark the generation `RETIRED` in GC metadata.
2. Verify no reader leases, backups, indexes, or transactions reference it.
3. Verify the manifest has no remaining roots.
4. Delete generation-specific indexes if no other root uses them.
5. Delete generation-specific segments if no other manifest uses them.
6. Delete blobs only after marking the entire root graph.
7. Delete the manifest/generation directory last.
8. Write a GC completion record.

For shared blobs, do not delete per generation directory order. Blobs are handled only during store-wide sweeping after marking all manifests.

If the process stops between steps 4 and 7, the next run reads GC metadata and resumes. Every delete operation must be idempotent.

## 26. Handling Stale Leases

A lease file still existing does not mean the reader is alive. A process may have crashed and left the lease file behind. Conversely, an old heartbeat timestamp is not enough to prove a process is dead: the process may be paused, the host overloaded, or heartbeats delayed.

Options:

- `FileLock` held throughout reader lifetime; GC probes the lock to check for holders.
- Heartbeat leases with fencing tokens, with timeouts chosen per environment pause/clock bounds.
- Central coordinator managing leases and sessions.
- Retaining generations longer if lease death cannot be proven with certainty.

Never delete a lease merely because its heartbeat is older than an arbitrary threshold if the reader could still be using the data.

## 27. Fencing Tokens for Leases with Timeouts

When using lease timeouts, each lease grant needs a monotonically increasing token or epoch. Readers must verify the token before operations impacting storage; a stale reader waking up after timeout must not publish or write.

Metadata example:

~~~json
{
  "leaseId": "reader-7c2",
  "generation": "gen-40",
  "fencingToken": 8821,
  "expiresAt": "2026-12-09T04:10:00Z"
}
~~~

Fencing tokens detect stale holders at token-checking boundaries. They do not by themselves stop a read-only reader from continuing to read old files. For reader leases protecting files from GC, use strong liveness checks or conservative grace/retention windows.

## 28. Long-Running Readers

A query or export may hold a snapshot for hours. You can:

- Cap maximum reader lifetime.
- Renew leases via heartbeats.
- Pin the generation until the stream/response closes.
- Switch the reader to a new snapshot at safe boundaries if business logic permits.
- Retain old generations up to maximum retention.

Do not silently expire a lease while a reader is actively streaming data. If cancelling a reader is needed, establish a cancellation protocol and verify it has stopped accessing files before dropping the pin.

## 29. Backup Restores Also Require Pins

Restores can run long and read backups outside normal request paths. Before starting:

1. Mark the backup `RESTORING` or create a restore lease.
2. Pin the backup manifest and all referenced blobs/segments.
3. Verify checksums and key availability.
4. Restore into a dedicated root.
5. Verify complete generation.
6. Publish the new root per protocol.
7. Release the restore lease.

If restore fails, retain source backups per retention. Cleanup must not delete artifacts just because a backup entered restoring state or files were partially copied.

## 30. Replication and Exports

A replication job may hold a source generation until the destination confirms full receipt and verification. Export jobs may read segments for extended periods to generate archives.

Register job roots before reading:

- Source generation and manifest digest.
- Destination ID.
- Transferred checkpoint/sequence.
- State: `RUNNING`, `VERIFIED`, or `FAILED`.
- Timestamps and owner.

Release the root only when the destination confirms all artifacts and checkpoints. If a job resumes after restart, the root must be restored from the journal or catalog.

## 31. Epoch-Based GC

To avoid holding a global lock across a huge scan, use GC epochs:

1. Under the coordination lock, create epoch E and snapshot root version.
2. Release lock, scan the graph, and record mark set for E.
3. Re-acquire the coordination lock.
4. Verify root version has not changed, or re-mark changed portions.
5. Verify candidates are not referenced by new roots.
6. Move candidates to quarantine.
7. Record epoch completion.
8. Delete quarantine after grace period and the next verification cycle.

Every root-creating or generation-publishing operation must increment the root version or write metadata detectable by GC. Without trustworthy versions, GC must re-scan all roots under lock before deleting.

## 32. GC Crash Recovery

GC itself can stop mid-run. Persist metadata per batch:

~~~json
{
  "gcRunId": "gc-2026-12-09-03",
  "epoch": 120,
  "phase": "QUARANTINE",
  "rootVersion": 991,
  "lastProcessedArtifact": "blobs/ab/abcdef...",
  "candidateCount": 420,
  "deletedCount": 0
}
~~~

Phases:

- `SCAN`: collect roots and mark graph.
- `VERIFY`: verify candidates and root version.
- `QUARANTINE`: transition artifacts to pending-deletion state.
- `DELETE`: delete artifacts past grace period.
- `COMPLETE`: record results.

On restart, do not resume deleting based solely on the old candidate list. Re-read roots, verify epoch/version, and exclude any artifacts that became referenced again. If unable to verify, retain the artifacts.

## 33. Do Not Use Timestamps as Sole Proof

Rules like "delete all files older than 7 days" are unsafe:

- Backups may still retain them.
- Readers may hold snapshots longer than 7 days.
- Preparing transactions may be paused.
- Timestamps can be altered or differ across processes.
- New files may contain references to old blobs.

Timestamps should only be a secondary filter after proving no references or leases remain. Base decisions on manifests, transaction states, backup catalogs, and reader pins.

## 34. Retention Policy

Retention determines which roots stay alive and for how long:

| Artifact | Example policy |
|---|---|
| CURRENT generation | Always keep |
| Previous generations | Keep at least N generations or T days |
| Reader-pinned generation | Keep until lease ends |
| Backup | Keep per schedule and legal holds |
| Transaction PREPARED/COMMITTING | Keep until recovery decides |
| Old index | Keep until old readers finish or rebuild completes |
| Quarantine | Keep through grace period and at least one verification GC cycle |
| Orphan staging | Delete only after transaction owner is confirmed terminal |

Retention must be bounded so capacity does not grow infinitely. When volumes fill up, do not bypass reader pins or backup holds; throttle admission, expand capacity, or execute approved retention runbooks.

## 35. Permissions and Path Protection

Because GC can delete data, constrain it:

- Operate only within the configured root.
- Reject absolute paths and path traversal.
- Never follow symbolic links outside the root.
- Verify file types and file identity before deleting.
- Use separate directories for staging, leases, quarantine, and blobs.
- Never execute deletes directly from unverified manifest data.
- Record audits for every deletion batch.

Another process could swap a file between checking and deleting (TOCTOU). Mitigate risk using directory permissions, immutable naming, coordination locks, and platform-safe file APIs. Never claim path normalization alone eliminates all symlink races.

## 36. Observing Cleanup Activity

Metrics should include:

| Metric | Meaning |
|---|---|
| gc_marked_artifacts | Count of reachable artifacts |
| gc_candidate_artifacts | Count of unmarked artifacts |
| gc_quarantined_artifacts | Count of artifacts in quarantine |
| gc_deleted_artifacts | Count of deleted artifacts |
| gc_bytes_reclaimed | Reclaimed bytes |
| gc_duration | Duration of a GC run |
| active_reader_leases | Count of active reader pins |
| stale_reader_leases | Count of leases verified stale |
| pinned_generations | Count of pinned generations |
| backup_roots | Count of retained backups |
| transaction_roots | Count of non-terminal transactions |
| gc_revalidation_failures | Count of candidates dropped during revalidation |
| orphan_bytes | Bytes classified as staging/orphan |

Logs need `gcRunId`, epoch, `rootVersion`, artifact ID, keep/delete reason, and outcome. Avoid logging payload contents or secrets. Valid artifacts can be sampled in logs, but all errors and abnormal deletion decisions must be logged completely.

## 37. Testing the Reference Graph

Tests should verify:

- Active generation preserves all blobs referenced by its manifest.
- Old generations pinned by readers remain preserved after `CURRENT` changes.
- Readers registering pins concurrently with GC do not lose races.
- Old indexes used by readers retain their associated segments.
- Retired indexes with no remaining readers can be cleaned up.
- Backups within retention preserve old generations/blobs.
- In-progress backups keep sources alive before copying finishes.
- Restore leases preserve backup artifacts throughout restores.
- `PREPARED` transactions retain candidate blobs.
- Confirmed `ABORTED` transactions allow candidate cleanup.
- Blobs shared across two generations are not deleted when one generation expires.
- Stale leases are identified via the lock/coordinator protocol.
- Running GC twice yields idempotent results.
- Crashes between quarantine and delete recover properly.
- New roots appearing between mark and sweep are detected.
- Manifests containing path traversal or symlinks are rejected.
- GC never touches files outside the storage root.
- Memory-mapped readers hold pins until mappings are no longer used.

Concurrency tests should use multiple threads and multiple processes if supported by the environment. A sequential test does not prove coordination locks prevent races.

## 38. Recommended Cleanup Workflow

A safe GC run can follow:

1. Acquire the stable coordination lock or start a GC epoch with a root version.
2. Read and verify `CURRENT`.
3. Collect reader leases, index manifests, backup catalogs, transaction journals, and restore/replication jobs.
4. Verify each root and its associated digests.
5. Traverse the reference graph and mark manifests, segments, blobs, and indexes to retain.
6. Build a candidate set from unmarked artifacts.
7. Revalidate root version and leases before quarantining.
8. Move candidates to quarantine or record candidate epoch.
9. Wait out the policy grace period.
10. Run a fresh mark pass and verify candidates remain unreachable.
11. Delete artifacts in batches, recording progress to resume after crashes.
12. Record GC completion, reclaimed bytes, and errors.
13. Release the coordination lock.

If any root or lease cannot be verified, preserve related artifacts and emit an alert. GC should prefer over-retaining over mistakenly deleting live data.

## Conclusion

A file is eligible for cleanup only when no reference path from any valid root remains. `CURRENT`, reader leases, indexes, backups, transactions, restores, and replication can all keep data alive. Readers must pin generations before use; backups must register sources before copying and distinguish self-contained copies from shared-blob backups; publishers must preserve transaction roots until commit/abort is confirmed. GC marks via the reference graph, coordinates with root-creating operations, revalidates before sweeping, and uses quarantine/grace periods for recoverability. Timestamps, filenames, or a generation no longer being current do not constitute deletion proof. Whenever a lease or root cannot be verified, retain the artifact and investigate rather than risking deletion.
