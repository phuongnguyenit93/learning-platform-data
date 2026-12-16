# Managing Unreferenced Files

Applications that persist data in files often produce more files than are currently visible to users. An update may create a new version; a crash during a write may leave temporary files behind; deleting a record from an index may leave an older data file unused. Without a cleanup procedure, the storage directory grows steadily and consumes disk space even though many files no longer serve the business domain.

However, **a file not visible on the current screen is not necessarily unreferenced**. It may still be in use by a snapshot, backup, in-flight transaction, active reader, or recovery workflow. To delete safely, the application must identify reference roots, trace all files still reachable from those roots, and only then handle the remainder through a coordinated, recoverable protocol.

In durable Java file-storage systems, this task is commonly called file garbage collection, orphan cleanup, or mark-and-sweep.

## 1. What Is an Unreferenced File?

A file is considered an **unreferenced file** when no valid data root still requires it under defined storage rules.

For example, suppose an application stores objects by ID and uses manifests to link data:

```text
store/
  manifests/
    current.json
    snapshots/
      snapshot-100.json
  objects/
    01/ab/01ab...bin
    72/c0/72c0...bin
    a9/31/a931...bin
  transactions/
    tx-204.pending
  quarantine/
```

`current.json` may reference two objects; an older snapshot references a third object; an active transaction may be preparing to reference a fourth object. A file under `objects/` can only be cleaned up when no manifest, retained snapshot, transaction, lease, or valid reference source still needs it.

Common causes of orphaned files include:

- The application finishes writing an object but crashes before updating the manifest.
- A user deletes a record while the old object remains on disk.
- A new version replaces an older one, and old data is not pruned.
- An import job fails partway through, leaving intermediate files.
- A transaction aborts while already-written payloads remain.
- An index is rebuilt, leaving some objects unreferenced.

Not every file absent from the current manifest is garbage. Historical snapshots, backups, journals, and active transactions can all be valid reference roots.

## 2. Identifying the Root Set Before Cleanup

A file cleanup process is only correct if the **root set** is completely defined. The root set consists of documents or states treated as starting points to locate all still-needed objects.

Depending on architecture, the root set may include:

- The manifest or index of the current data version.
- Historical snapshots still within retention.
- Snapshot-style backups still referencing shared objects.
- Journals or write-ahead logs needed for recovery.
- In-flight transactions, ongoing uploads, or uncommitted batches.
- Reader leases, pins, or open snapshot-reading sessions.
- Export, replication, or synchronization jobs actively using data.
- Data versions retained for rollback per policy.

Document the root set as part of the storage contract. If any reference source is omitted, the garbage collector may delete still-needed data.

### Reference Graph Model

Manifests and objects can be modeled as a directed graph:

```mermaid
flowchart TD
    A[Root set] --> B[Current manifest]
    A --> C[Retained snapshot]
    A --> D[Active transaction]
    B --> E[Object A]
    B --> F[Object B]
    C --> F
    C --> G[Object C]
    D --> H[Object D]
    I[Object E] -. no reference path .-> J[Cleanup candidate]
```

An object is retained if a path exists from at least one valid root to it. The set of objects reachable from roots is the **reachable** set. Unreachable objects are candidates for cleanup review; before deletion, concurrency and retention periods must still be handled.

## 3. Two Approaches to Tracking References

### Reference Counting

Reference counting stores how many references point to an object. When adding a reference, the count increments; when removing a reference, the count decrements. Objects whose count reaches zero become cleanup candidates.

Example metadata:

```json
{
  "objectId": "01ab...",
  "referenceCount": 2
}
```

Its advantage is fast detection of unreferenced objects. However, counts are trustworthy only when counter updates and reference metadata are coordinated consistently.

Risks include:

- Crashing after adding a reference but before incrementing the count undercounts references, risking accidental deletion.
- Crashing after decrementing the count but before removing the reference leaves mismatched counts.
- Retrying a non-idempotent increment/decrement operation can double-count or double-decrement.
- A missed reference during import or recovery skews the count.
- If count metadata is corrupted, determining the true value from the number alone is difficult.

Therefore, reference counting typically requires transactions or journals to ensure recoverable updates. It can optimize spotting unused objects, yet should be paired with periodic mark-and-sweep reconciliation against actual reference roots.

### Mark-and-Sweep

Mark-and-sweep does not rely solely on counters. It traverses from the root set to mark live objects, then scans the object region for unmarked files.

General workflow:

1. Capture a consistent view of the root set.
2. Traverse manifests, snapshots, journals, and retained references.
3. Mark the ID or relative path of every referenced object.
4. Scan object directories for files missing from the marked set.
5. Exclude new files, temporary files, pinned files, or files within the grace period.
6. Flag candidates for cleanup, then re-verify before moving to quarantine.
7. Permanently delete after the quarantine period and final verification.

Mark-and-sweep fits well when manifests or metadata are the source of truth. The cost is traversing metadata and potentially scanning large file counts. Objects can be partitioned by directory, shard, or generation to break up the work.

## 4. Snapshotting the Root Set and Handling Active Writers

A tricky problem is that the root set can change while the garbage collector is scanning. For example:

1. GC reads the manifest and sees object `A` is unreferenced.
2. A writer creates object `A` and prepares to publish a new manifest pointing to it.
3. GC scans the directory, finds `A` unmarked, and deletes it.
4. The writer publishes a manifest referencing a deleted file.

This is a race condition between reference creation and collection. Taking a single snapshot of the manifest is insufficient if writers can publish new references while GC runs.

Coordination strategies include:

| Strategy | How It Works | Prerequisites |
|---|---|---|
| Pause writers during mark/sweep | GC takes an exclusive lock; writers wait | Suitable when cleanup is brief and writes can pause |
| Coordinated writer/GC locks | Writers hold a shared lock from object creation through publish; GC takes an exclusive lock during mark and quarantine | All writers must follow the same protocol; test lock semantics on the file store |
| Generations or epochs | Writers write to new generations; GC collects only closed generations with no active readers/transactions | Requires tracking generations, reader leases, and expiration |
| Object pin/lease | Readers or writers register active use of an object; GC skips pinned objects | Leases need expiration, heartbeats, and dead-process recovery rules |
| Grace period | Collect only unreferenced objects older than a waiting period | Supplementary safeguard only; cannot replace synchronization if writers can stall long |

With `FileLock`, remember that lock semantics depend on OS and provider; on some systems locks are advisory. Shared locks may not behave as expected everywhere. When strict coordination is required, test multiple independent JVMs on the actual target file store or use an appropriate coordination service.

## 5. A Grace Period Is Not Proof That a File Is Orphaned

A common rule inspects only files older than a duration, such as several hours or days. This avoids deleting newly created objects that have not yet appeared in a manifest because a writer is still running.

However, file age is only an auxiliary signal:

- A writer may stall longer than the waiting threshold.
- System clocks can shift or skew.
- `lastModifiedTime` can be preserved during copies or restores.
- A file may belong to a retained historical snapshot.
- A reader may hold an open handle or lease longer than expected.

Therefore, never delete simply because `Files.getLastModifiedTime(path)` is older than a threshold. Simultaneously prove the file is outside the root set, holds no valid pin/lease, belongs to no active transaction, and passes verification before deletion.

## 6. Two-Phase Workflow: Retire, Quarantine, Then Delete

Immediately deleting an unmarked object increases risk if reference metadata is out of sync or a reader is still using it. A cautious workflow splits into two phases:

**Phase 1 — Retire and quarantine**

1. Determine the object is unreachable from the root-set snapshot.
2. Wait out the policy grace period.
3. Acquire a lock or verify epoch to prevent concurrent reference creation.
4. Re-read the latest root set and check pins/leases.
5. Write a tombstone or `RETIRING` state with object ID and generation.
6. Move the object into the quarantine directory using an atomic move if on the same file store and supported by the provider.
7. Record the quarantine timestamp and verified generation.

**Phase 2 — Permanent deletion**

1. Wait for the quarantine retention period to expire.
2. Re-verify the object is unreferenced and has no valid restore request.
3. Delete the file from quarantine.
4. Record the outcome and prune tombstone metadata once audit retention expires.

```mermaid
stateDiagram-v2
    [*] --> LIVE
    LIVE --> CANDIDATE: Unreachable
    CANDIDATE --> LIVE: Reference reappears
    CANDIDATE --> RETIRING: Grace period passed & rechecked
    RETIRING --> QUARANTINED: Atomic move succeeded
    QUARANTINED --> LIVE: Restored per policy
    QUARANTINED --> DELETED: Retention expired & rechecked
    DELETED --> [*]
```

Quarantine should live on the same file store as objects if relying on atomic renames. Moving across volumes can degrade into copy/delete or fail to be atomic. A `.quarantine` directory can live inside the storage root, provided recovery tools and normal users do not treat it as live data.

## 7. Tombstones and Generations Aid Crash Recovery

A tombstone records intent to remove an object without deleting it immediately. Example:

```json
{
  "objectId": "01ab...",
  "state": "QUARANTINED",
  "observedGeneration": 482,
  "retireAfter": "2026-12-16T00:00:00Z",
  "quarantineName": "gc-482-01ab....bin"
}
```

The generation indicates which root set evaluated the object. Quarantine names can include a transaction ID or generation so recovery can reconcile if the process stops between moving the file and updating metadata.

Scenarios to define:

- Crash after writing tombstone but before move: object remains at original path; next run can continue or cancel retirement if a reference reappears.
- Crash after move but before recording `QUARANTINED` state: recovery matches the quarantine name by transaction ID and finishes updating metadata.
- Crash during deletion: file may already be gone or still present; `deleteIfExists` makes retries idempotent.
- Restore requested for a quarantined object: workflow must verify permissions, checksum, and move the object back into active location before publishing a new reference.

Never rely solely on timestamps to determine which state is newest. Use generations, transaction IDs, and state written in a recoverable order.

## 8. Reader Leases and the Lifecycle of Active Data

An object may no longer appear in the current manifest while still being used by a reader. For instance, a request opens an older snapshot and reads multiple files over several minutes. If GC deletes an object mid-read, behavior differs across OSes: already-open handles may continue reading on some platforms, while subsequent opens of another file in the snapshot fail.

Readers can be managed via leases:

- Readers register a snapshot or object ID before starting reads.
- Leases carry an expiration and are renewed while the reader stays active.
- GC treats valid leases as temporary roots.
- When the reader finishes, the lease is released.
- If a process crashes, its lease expires after a timeout; GC checks generation and heartbeat before collecting.

Leases must avoid two bugs: expiring while a reader is still active, or leaking permanently after a reader crashes. Timeouts and heartbeats must fit maximum processing duration, system latency, and crash recovery rules.

In a single-process application without long-lived readers, read/write locks or immutable snapshots can replace dedicated leases. Whichever approach is chosen, reader protection rules must be part of the root set.

## 9. Backups, Snapshots, and Retention Are Also References

An object unused by the current manifest may still be required by a valid snapshot or backup. For example, last week's snapshot points to object `A`; the current version swapped to object `B`. Deleting `A` immediately breaks restoring last week's snapshot.

Distinguish between:

- **Shared-object snapshots:** the snapshot directly references objects in the store. Objects must be retained until the snapshot's retention expires and its references are removed.
- **Self-contained backups:** the backup copied data into an isolated store and verified it. Once independent, the backup may no longer need the source object, depending on policy and recovery requirements.
- **Journals/recovery logs:** may still reference objects until checkpoints or transactions complete.
- **Unconfirmed replication copies:** do not delete sources if the workflow requires waiting for replica acknowledgment.

When retention expires, update reference metadata prior to or within the same commit protocol as removing the snapshot. GC collects only after the snapshot leaves the root set.

## 10. Java: Scanning Objects and Building Candidate Lists

Java NIO traverses directory trees with `Files.walkFileTree`. By default, the visitor does not follow directory symbolic links; this is beneficial for GC because it prevents accidentally leaving the storage area. When inspecting objects, process only regular files and skip symlinks.

The following example builds a candidate list from a `markedRelativePaths` snapshot and grace period. It **does not delete files**; quarantining requires coordinated locking and re-checking the latest root set.

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

static List<Path> findCandidates(
        Path objectRoot,
        Set<Path> markedRelativePaths,
        Instant olderThan) throws IOException {
    Path root = objectRoot.toRealPath();
    List<Path> candidates = new ArrayList<>();

    Files.walkFileTree(root, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) {
            if (!attrs.isRegularFile() || attrs.isSymbolicLink()) {
                return FileVisitResult.CONTINUE;
            }

            Path relative = root.relativize(file);
            boolean unmarked = !markedRelativePaths.contains(relative);
            boolean oldEnough = !attrs.lastModifiedTime().toInstant()
                .isAfter(olderThan);

            if (unmarked && oldEnough) {
                candidates.add(relative);
            }
            return FileVisitResult.CONTINUE;
        }
    });

    return List.copyOf(candidates);
}
```

`markedRelativePaths` must be derived from a consistent root set using the exact same path normalization rules as writes. For example, match normalized object IDs or normalized relative paths rather than arbitrary path string comparisons. When object IDs are content hashes, verify names and contents conform to format rules.

### Recheck Before Quarantining

Once candidates are collected, each candidate must be re-verified under writer/GC coordination. Pseudocode:

```text
acquire GC coordination lock
load latest root generation
rebuild or update mark set
for each candidate:
    verify candidate is still unmarked
    verify no active transaction or reader lease pins it
    verify it is still a regular file inside object root
    write RETIRING tombstone
    atomically move it into same-file-store quarantine
    record QUARANTINED state
release GC coordination lock
```

Never use a stale candidate list directly for deletion after a long delay. During that interval, a writer may have published a new reference. Rechecking is mandatory; locks, epochs, and leases prevent races, while grace periods merely add a safety margin.

## 11. Deleting Quarantined Files Idempotently

Once an object is in quarantine and its retention expires, delete it using `Files.deleteIfExists`. If the process crashes after deleting the file but before updating metadata, the next retry receives `false` and can finish updating state.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteQuarantinedObject(Path quarantinedFile) throws IOException {
    return Files.deleteIfExists(quarantinedFile);
}
```

Call this method only after verifying the tombstone, retention, generation, leases, and restore state. `deleteIfExists` makes single-item deletion retryable; it does not verify that the file is unreferenced.

If quarantine contains subdirectories, perform post-order deletion via `Files.walkFileTree` without `FOLLOW_LINKS`. With flat-directory object stores, keep the structure simple so deletion, statistics, and recovery stay manageable.

## 12. Symbolic Links, Hard Links, and Storage Boundaries

GC should operate strictly inside the application-owned data root. Never follow symbolic links during scans or recursive deletes, because a link can point outside the root or form a cycle. Use `BasicFileAttributes` without following links on the target entry, and collect only regular files managed by the storage format.

Hard links are trickier because multiple names can point to the same underlying data object. If the application does not intentionally use hard links, forbid creating them inside the object area. If used, reference counts cannot be inferred solely by counting manifest paths; understand filesystem semantics and inspect link counts with platform-appropriate APIs.

Quarantine files should reside on the same file store if the workflow relies on atomic moves. If `objectRoot` and `quarantine` sit on different volumes, moves may not be atomic. Inspect `FileStore` when validating deployment layout, and test on the actual provider.

## 13. Common Design Mistakes

**Deleting every file absent from the current manifest.** This can destroy data belonging to snapshots, backups, journals, or running transactions. Define the complete root set.

**Using reference count 0 as sole proof.** Counters can drift after crashes or retries. Pair with transactions/journals and periodic mark-and-sweep reconciliation.

**Deleting based on file age.** An old file may still be referenced by a snapshot. Age is only a secondary check after verifying unreachability.

**Scanning once and deleting later.** Writers can create new references between steps. Use locks, epochs, or pins and recheck immediately before quarantine.

**Permanently deleting orphans immediately on discovery.** Metadata errors are hard to reverse. Quarantine and retention create a recovery window.

**Ignoring active readers.** Old snapshots may still be read even after the current manifest advances. Use leases, pins, or read locks.

**Following symbolic links while scanning.** Can escape the root, double-scan data, or hit link cycles. Do not follow links by default.

**Deleting shared backup objects.** Referenced snapshots or backups remain valid roots until retention expires and references are cleanly removed.

## 14. Testing Garbage Collection

A test suite must confirm both which files are retained and which are eligible for cleanup:

| Scenario | Expected Result |
|---|---|
| Object referenced by current manifest | Marked and retained |
| Object referenced only by retained snapshot | Retained |
| Object belonging to active transaction | Retained or pinned |
| Object with active reader lease | Not quarantined |
| Object unreachable and past grace period | Becomes candidate after recheck |
| Newly created object not yet in manifest | Not deleted while writer holds pin/lock |
| Reference reappears before quarantine | Candidate or retiring state canceled |
| Crash after tombstone before move | Recovery continues or aborts per generation |
| Crash after move before metadata update | Recovery recognizes file in quarantine |
| Crash during deletion | Retries cleanly via `deleteIfExists` |
| Symlink pointing outside root | Not followed; target not deleted |
| Backup retention still active | Objects referenced by backup retained |
| Two GC workers run concurrently | Locks/leases prevent duplicate work or conflicts |

Provide a **dry run** mode that reports candidate counts and byte totals without moving or deleting files. Before enabling real deletion, compare dry-run output across multiple cycles, inspect logs, and verify the root set against sample data.

## 15. Observability and Operations

GC needs metrics so operators know it cleans accurately without over-deleting:

- Counts of scanned, marked, and unmarked objects.
- Counts of candidates skipped due to recency or leases.
- Counts of objects moved to quarantine and permanently deleted.
- Total bytes freed and bytes currently held in quarantine.
- Counts of permission, I/O, atomic move, and cleanup errors.
- Average quarantine holding duration.
- Counts of restores or canceled retirements when references reappear.
- Generation/root snapshot used for each GC run.

Log by object ID and transaction/generation ID. Avoid logging only absolute paths, which vary across environments. Never log sensitive payloads.

Run GC in bounded batches to avoid saturating I/O, slowing readers/writers, or generating excessive metadata operations. Partition by shard and save checkpoints to resume after crashes. Each batch should be idempotent with explicit state.

## 16. Checklist Before Enabling Automatic Deletion

- Does the root set include manifests, snapshots, backups, journals, transactions, and reader leases?
- Is there a consistent source of truth for generations or reference metadata?
- Do writers have a pin/lock protocol spanning from object creation to reference publication?
- Does GC snapshot the root set, mark, recheck, and coordinate with writers before quarantine?
- Does the grace period exceed maximum transaction and reader durations?
- Are files moved to a quarantine on the same file store?
- Do tombstones carry transaction IDs/generations for crash recovery?
- Can restores cancel retirement or recover objects within retention?
- Does GC avoid following symbolic links and stay inside the trusted root?
- Are dry-run mode, metrics, logging, and batch limits in place?
- Have crashes been tested at each tombstone/move/delete boundary?
- Has backup restoration been tested after GC finishes?

## Conclusion

Managing unreferenced files starts by defining the complete root set, not by looking for old files or files missing from the current manifest. Mark-and-sweep identifies reachable objects; reference counting can assist, but requires reconciliation because crashes can skew counts. To prevent accidental deletion while writers and readers run concurrently, use locks, generations, pins/leases, grace periods, and rechecks. Retiring via tombstones and quarantine provides a safety window before permanent deletion. In Java, traverse with NIO without following symbolic links, keep operations inside a trusted root, make GC idempotent, and test against the actual deployment file store.
