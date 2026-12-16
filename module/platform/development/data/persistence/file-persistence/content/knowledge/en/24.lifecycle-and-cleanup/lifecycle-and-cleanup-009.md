# Storage Capacity Inventory and Orphan File Detection

A file-based storage system needs to know how much space data occupies, whether remaining capacity keeps up with write rates, and which files no longer belong to any valid object. Counting files in a directory alone can miss data in backups, temporary directories, quarantine, old segments, or files referenced by metadata elsewhere. Conversely, immediately deleting an unreferenced file can erase data currently being written, actively used by readers, or awaiting metadata commit.

Storage inventory and orphan file detection are therefore related yet distinct tasks. Inventory measures the physical state of the filesystem and logical state of the store. Orphan detection reconciles files against authoritative metadata sources such as manifests, indexes, catalogs, or metadata stores. A file unreferenced in a single scan is only a candidate; it requires verification over time, protection against concurrent operations, and quarantining before deletion.

This lesson demonstrates using Java NIO to walk directory trees, measure capacity, classify files, reconcile metadata, manage orphan candidates, clean up safely, monitor growth, and test crash/concurrency behavior. The objective is controlled space reclamation while protecting data integrity and recoverability.

## 1. What Questions Does a Storage Inventory Answer?

A useful inventory answers:

- How many files, directories, symbolic links, and other entry types exist?
- What is the total logical size of regular files?
- Which files are largest and which directories grow fastest?
- How much total, usable, and unallocated space remains on the filesystem?
- How much data resides in active store, temp, staging, quarantine, backup, or archive?
- How many files are unreferenced by current metadata?
- How many orphan candidates are waiting out grace periods, quarantined, or awaiting deletion?
- Did the scan skip entries due to permissions, I/O errors, or concurrent modifications?
- At current growth rates, when will warning thresholds or capacity exhaustion occur?

Do not collapse all numbers into a single "disk used" figure. Some metrics drive capacity planning, some drive billing, some drive reconciliation, and others drive cleanup. Every metric needs an explicit definition, scope, and capture timestamp.

## 2. Logical Size, Allocated Size, and Filesystem Space

These concepts are not equivalent:

| Measure | Meaning | Common source |
|---|---|---|
| Logical file size | Byte length represented by the file | `BasicFileAttributes.size()` |
| Allocated size | Physical blocks actually allocated by the filesystem | Filesystem-specific attributes/tooling |
| Total space | Total filesystem capacity | `FileStore.getTotalSpace()` |
| Usable space | Space currently available to this process | `FileStore.getUsableSpace()` |
| Unallocated space | Space unallocated according to the provider | `FileStore.getUnallocatedSpace()` |
| Quota remaining | Space remaining under user/project quotas | Quota systems or platform APIs |

`BasicFileAttributes.size()` usually reports logical size. Sparse files can have huge logical sizes while consuming only a fraction of physical blocks. Compressed, deduplicated, reflinked, or snapshotted files likewise mean allocated size cannot be summed from logical sizes.

Hard links can expose one inode under multiple paths. Summing size per path overcounts shared content in logical bytes. Conversely, counting unique file objects requires reliable identity; `BasicFileAttributes.fileKey()` can be `null`, unstable across runs, or meaningful only within the current provider.

Never use logical size to assert actual physical disk usage. Name metrics accurately, such as `logical_bytes`, `allocated_bytes`, or `filesystem_usable_bytes`.

## 3. FileStore and Limits of Space Measurement

Java NIO provides `FileStore`:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void reportFileStore(Path storageRoot) throws IOException {
    Path root = storageRoot.toRealPath();
    FileStore store = Files.getFileStore(root);

    long total = store.getTotalSpace();
    long usable = store.getUsableSpace();
    long unallocated = store.getUnallocatedSpace();

    System.out.println("store=" + store);
    System.out.println("total_bytes=" + total);
    System.out.println("usable_bytes=" + usable);
    System.out.println("unallocated_bytes=" + unallocated);
}
~~~

`getUsableSpace()` is closer to answering "how much more can this process write?" than `getUnallocatedSpace()`, yet the value can change immediately after reading. Filesystem quotas, reserved blocks, container volumes, network filesystems, and providers alter semantics. Never treat this value as a reservation or guarantee that the next write will succeed.

If the storage root contains mount points or separate volumes underneath, a single `getFileStore(root)` call does not reflect nested filesystems. When walking trees, detect whether traversal crosses `FileStore` boundaries and report per store where capacity boundaries lie.

## 4. Defining Inventory Scope

Before scanning, define roots and namespaces:

- Active data: files currently used by the application.
- Staging: files uploading/importing or awaiting validation.
- Temporary: intermediate files, temp writes, spill files.
- Quarantine: isolated files awaiting retention expiry.
- Backup: recovery copies, snapshot exports, and archives.
- Metadata: manifests, indexes, catalogs, journals, deletion ledgers.
- Runtime: lock files, pid files, caches, or telemetry files.

Do not sum everything into one uncategorized total. Backups may reside on another volume, temp files may consume active volume space without being user data, and quarantine still consumes space despite disappearing from catalogs.

An inventory record should carry:

- Root ID and `FileStore` ID.
- Scan start/completion timestamps.
- Scan epoch or snapshot generation.
- Entry counts by type.
- Logical bytes by category.
- Error count and unobserved entry count.
- Complete vs. partial status.
- Tool/format version producing the inventory.

A partial inventory must never be presented as complete. Whenever a directory cannot be read, total logical bytes is a lower bound, not the true total.

## 5. Walking Directory Trees with walkFileTree

`Files.walkFileTree()` suits visitor-based tree traversal. By default it does not follow symbolic links; visitors traverse directory links only when `FOLLOW_LINKS` is specified. For inventories and orphan scans, keep the default to avoid cycles and escaping the root via symlinks.

The following example counts directories, regular files, symbolic links, other entries, and logical bytes. It does not attempt to measure allocated bytes:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

final class InventoryStats {
    long directories;
    long regularFiles;
    long symbolicLinks;
    long otherEntries;
    long logicalBytes;
    long errors;
    boolean overflow;
    boolean partial;

    void addLogicalBytes(long size) {
        try {
            logicalBytes = Math.addExact(logicalBytes, size);
        } catch (ArithmeticException ex) {
            logicalBytes = Long.MAX_VALUE;
            overflow = true;
        }
    }
}

static InventoryStats scanTree(Path configuredRoot) throws IOException {
    Path root = configuredRoot.toRealPath();
    InventoryStats stats = new InventoryStats();

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult preVisitDirectory(
                Path dir, BasicFileAttributes attrs) {
            stats.directories++;
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) {
            if (attrs.isSymbolicLink()) {
                stats.symbolicLinks++;
            } else if (attrs.isRegularFile()) {
                stats.regularFiles++;
                stats.addLogicalBytes(attrs.size());
            } else {
                stats.otherEntries++;
            }
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFileFailed(Path file, IOException error) {
            stats.errors++;
            stats.partial = true;
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path dir, IOException error) {
            if (error != null) {
                stats.errors++;
                stats.partial = true;
            }
            return FileVisitResult.CONTINUE;
        }
    });

    return stats;
}
~~~

This is a lightweight inventory that avoids collecting every path in heap. For very large trees, stream results into a report file or partitioned accumulator instead of holding millions of `Path` objects in collections.

If the visitor skips errors, log the failures or at least count them and mark the scan partial. Never treat `errors > 0` as a complete inventory. In production, write failing paths, exception classes, and timestamps to a size-bounded error report.

## 6. Do Not Follow Symbolic Links in Default Inventories

With `walkFileTree()` lacking `FOLLOW_LINKS`:

- Symlinks to files are counted as symbolic link entries.
- Symlinks to directories do not cause the visitor to descend into targets.
- Symlink loops cannot cause infinite traversal because links are not followed.

If symlink targets must be measured, run a dedicated inventory governed by an explicit policy. Never automatically follow every link in active storage. Targets might live outside the root, on another volume, or overlap files already counted via another path.

When reading attributes with `Files.readAttributes()`, pass `LinkOption.NOFOLLOW_LINKS` to inspect the link entry itself rather than its target. `Files.size(path)` typically follows symbolic links; pick the API matching your measurement semantics.

## 7. Large Volumes and Overflow

Byte totals can exceed `Long.MAX_VALUE` across multi-filesystem inventories or huge sparse/synthetic datasets. Use `Math.addExact()` to detect overflow instead of silently wrapping negative or wrong.

Options:

- Keep `long` plus an overflow flag; on overflow, report saturated/unknown metrics.
- Use `BigInteger` when exact totals across multiple volumes are needed.
- Compute per `FileStore` and aggregate in reporting layers.

Never silently skip files when size addition fails. File counts must remain accurate within range; apply similar saturation flags if counts can overflow.

## 8. Inventories Are Not Consistent Snapshots

`walkFileTree()` traverses a live mutating filesystem. During a scan:

- Files may be created after their parent directory was visited.
- Files may be deleted before being visited.
- File sizes may change between reading attributes and finalizing reports.
- Directories may be renamed.
- Writers may publish new generations.

Therefore, a live scan is not a consistent snapshot. Approaches include:

| Approach | Advantage | Limitation |
|---|---|---|
| Pause writers | Easy to interpret results | Causes downtime or write pauses |
| Filesystem snapshot | Observes a fixed point-in-time state | Platform and operations dependent |
| Immutable generations | Readers pin generations; writers publish new ones | Requires generation and retention management |
| Live scan + reconciliation | No writer pauses required | Must tolerate races and re-verify candidates |

For capacity dashboards, live scans may suffice if capture timing and approximation are disclosed. For orphan deletion, stronger protocols are required: snapshots/epochs, leases, revisions, or two verifications separated by a grace period.

## 9. Reconciling the Filesystem Against Metadata

The filesystem knows only paths and file objects; the metadata store knows which objects are valid and which files are referenced. Detecting orphans requires picking an authoritative reference source.

Example reference sources:

- Manifests listing current segments and generations.
- Indexes mapping object IDs to storage keys.
- Catalogs storing object states and revisions.
- Journals holding committed records.
- Backup catalogs managing backups.
- Lease registries tracking active reader/writer pins.

A file is an orphan only when used by no valid reference source within the defined scope. If a file is still referenced by backups, replication, or legal holds, it is not a candidate for deletion from that namespace.

Form two conceptual sets:

~~~text
Referenced keys (metadata snapshot S)
              |
              v
       compare with
              ^
              |
Observed files (filesystem scan)

Observed - Referenced = orphan candidates
Referenced - Observed = missing-file candidates
~~~

Both directions matter. Unreferenced files are orphan candidates; metadata pointing to missing files indicates missing data requiring alerts/recovery, not cleanup.

## 10. Use Logical Storage Keys Instead of Arbitrary Paths

Metadata should reference stable storage keys, such as object IDs or segment IDs, letting the storage layer map keys to paths under the root. Never store arbitrary absolute paths in metadata that could escape the root.

A key can map to:

~~~text
objects/ab/cd/abcdef012345.blob
~~~

When sharding hashes or IDs into subdirectories, the mapping must be deterministic over a restricted alphabet. Every read/write/delete must still pass through a storage resolver performing containment checks; keys from metadata are not inherently safe if metadata can be corrupted or imported externally.

Never use user-supplied display filenames as storage keys. Display names collide, change, or contain special characters; object IDs should be immutable and never arbitrarily chosen by users.

## 11. Classifying Files Before Concluding Orphanhood

Observed files should be classified:

| State | Meaning | Action |
|---|---|---|
| REFERENCED | Valid reference exists | Keep |
| ACTIVE_WRITE | Currently being created or updated | Keep, wait for commit |
| READER_PINNED | Currently used by a reader | Keep until lease releases |
| TEMPORARY | Intermediate file within TTL | Keep or handle per temp policy |
| BACKUP/ARCHIVE | Belongs to backup/retention catalog | Keep per backup policy |
| QUARANTINED | Isolated from active namespace | Wait out retention and verify |
| ORPHAN_CANDIDATE | No reference seen yet, not yet eligible for delete | Re-scan after grace period |
| MISSING_REFERENCE_TARGET | Metadata points to missing file | Alert and recover |
| UNKNOWN | Unclassifiable due to errors or missing metadata | Keep and investigate |

Do not turn every unrecognized file into an orphan. Lock files, temporary manifests, uncheckpointed journals, running exports, or files from older software versions may not follow current naming conventions.

## 12. Why Temporary Files Can Be Mistaken for Orphans

A writer may create files in this sequence:

1. Create temp file.
2. Write payload.
3. Force file.
4. Verify checksum.
5. Publish file or update manifest.
6. Commit metadata.

Between step 1 and step 6, the file may not yet appear in a metadata snapshot. If cleanup scans during that interval, it could conclude the file is unreferenced.

Safeguards:

- Keep temp files in a separate namespace, excluded from active data scans.
- Store transaction/owner IDs and creation timestamps in sidecar metadata or internal filenames.
- Maintain leases/locks so cleanup sees active writers.
- Consider only files older than a sufficiently long grace period.
- Commit writer metadata per an explicit protocol before treating files as published.
- Have cleanup re-check state before quarantining.

Old file age alone never proves orphanhood. Slow uploads, paused processes, or large batches can keep files around longer than typical TTLs.

## 13. Building Reference Inventories from Metadata Snapshots

To reconcile, read metadata at a consistent epoch or revision. For example, a catalog might expose:

~~~java
interface CatalogSnapshot extends AutoCloseable {
    long epoch();
    java.util.Set<String> referencedStorageKeys() throws IOException;
    @Override
    void close() throws IOException;
}
~~~

`CatalogSnapshot` is an application abstraction, not a standard Java API. Snapshots must guarantee the key set reflects one logical point in time. If a catalog reads page by page while writers mutate concurrently, the reference set can miss keys or mix two revisions.

If the metadata store lacks transactional snapshots, you can:

- Use immutable generation manifests.
- Capture a watermark/sequence and replay deltas.
- Briefly lock publishing operations.
- Run multi-round reconciliation and clean up only stable candidates.

Record the catalog epoch alongside the scan ID so you can explain why any file became a candidate.

## 14. Controlled Key and Path Comparison

Never compare raw absolute path strings from metadata against strings emitted by scans. Normalize storage keys to a canonical logical format, for instance:

- Lowercase hex or an allowlisted alphabet only.
- Forward slash `/` as logical separator regardless of host OS.
- No `.` or `..` components.
- No drive prefixes, UNC paths, or absolute roots.
- Canonicalize before persisting metadata and before reconciling.

When mapping keys to `Path`, use the configured root and `Path` APIs; never concatenate path strings arbitrarily. If a storage key has invalid format, classify it `UNKNOWN` and never delete files based on it.

## 15. Reporting Two Discrepancy Classes Separately

Reconciliation yields at least two distinct groups:

### Observed but unreferenced

Files present in the tree with no matching key in the metadata snapshot. These are orphan candidates, potentially caused by:

- Writer crashing before committing metadata.
- Metadata deleted while file cleanup lagged.
- Leftover temp files.
- Backup/legacy files misplaced in the wrong namespace.
- Inconsistent metadata snapshot.

### Referenced but missing

Keys exist in metadata while corresponding files are absent from the filesystem. These represent integrity or recovery errors:

- Accidental file deletion.
- Unmounted storage volume.
- Scan lacking permissions or hitting I/O errors.
- Metadata published before files became durable.
- Files residing in another generation/partition.

Never create empty placeholder files to "fix" missing references. Verify backups, replicas, journals, or generations before repairing.

## 16. Multi-Round Orphan Detection Workflow

A conservative workflow:

1. Capture catalog snapshot S and extract valid storage keys.
2. Scan the filesystem, recording observed files and attributes.
3. Compute `observed - referenced`.
4. Exclude temps, active leases, backups, quarantine, brand-new files, and out-of-scope namespaces.
5. Persist candidates with path/key, size, mtime, `fileKey` if available, scan epoch, and scan ID.
6. Wait out the grace period.
7. Run a second scan against a fresh snapshot.
8. Verify candidates still exist, remain unreferenced, and hold no leases.
9. Claim candidates via lock/CAS so only one cleanup worker processes each.
10. Move candidates to quarantine.
11. After retention elapses, run a final check and delete.

Two scans reduce false positives yet do not replace locks/leases and consistency protocols. A writer can still start after the second scan; cleanup must still synchronize with writers before quarantining.

## 17. State Machine for Orphan Cleanup

~~~text
OBSERVED
   |
   v
ORPHAN_CANDIDATE
   |  grace period + second scan
   v
VERIFIED
   |  acquire cleanup claim
   v
QUARANTINED
   |  retention expires + final check
   v
DELETED

Any uncertainty -> HOLD / UNKNOWN
New valid reference -> REFERENCED
~~~

Every transition must be idempotent and timestamped. If the process crashes:

- Before quarantine: candidate is re-scanned.
- After quarantine before ledger update: locate file in quarantine by operation ID and reconcile.
- After ledger update before physical delete: retry delete.
- After delete before ledger update: verify file absence and complete state.

Never mark `DELETED` before confirming deletion completed. If a file vanished due to another error, record that separate state and cause.

## 18. Quarantine Before Deletion

Quarantine is an isolation area under the same storage policy where files are removed from the active namespace yet remain recoverable for a window.

Benefits:

- Separates the "no longer active" decision from "permanent deletion".
- Enables rollback if reconciliation erred.
- Makes bytes awaiting deletion observable.
- Reduces risk of immediate data loss from cleanup bugs.

When moving, source and quarantine destination should share a filesystem. Consider moves atomic only when the provider supports `ATOMIC_MOVE` and the move genuinely succeeds. Never assume cross-volume moves are atomic.

Quarantine requires:

- A dedicated root excluded from active scans.
- Metadata linking original key, candidate ID, epoch, size, mtime, `fileKey`, and reason.
- Strict permissions preventing user access.
- Explicit retention.
- No symlink following during moves/deletes.
- Dedicated capacity alerts since quarantine still consumes storage.

## 19. Re-Checking File Identity Before Quarantining

Attributes observed during scanning can become stale. Before moving, re-check:

- Path still resides under the storage root.
- Entry remains a regular file per policy.
- Size and last-modified time match the observation.
- `fileKey` matches if stably provided by the provider.
- Candidate ID remains owned by the cleanup worker.
- Latest metadata snapshot still has no reference to the key.
- No active writer/reader leases exist.

`fileKey` is not portable. When `null` or unstable, never assume size + mtime guarantees identical file objects. Use storage generations, opaque IDs, locks/leases, or directory-relative operations for protection.

If attributes differ from observation, move the candidate to `HOLD` and re-scan. Never move a "new file" merely because it appeared at the same path.

## 20. Coordinating with Writers and Readers

Cleanup and writers must share one protocol. An example lifecycle:

~~~text
Writer:
  reserve object ID / acquire write lease
  create temp file
  write + force + validate
  commit catalog reference
  publish immutable file
  release lease

Cleanup:
  snapshot catalog
  scan candidate
  wait grace period
  acquire cleanup claim
  verify no writer/reader lease and no catalog reference
  quarantine
  release claim
~~~

Exact publish ordering depends on storage design. If catalog references commit before files publish, readers can see references to nonexistent files. If files publish before metadata, orphan scanners see unreferenced files. Use transaction markers, staging namespaces, or generation manifests so recovery knows which state committed.

Long-running readers can pin generations or acquire leases. Cleanup deletes only when no reader pins remain. Lease timeouts need heartbeats and fencing tokens so old processes cannot continue writing after leases pass to newer processes.

## 21. Cleanup Locks and Claims

Never let two cleanup workers handle the same candidate. Options include:

- Database/catalog compare-and-set from `VERIFIED` to `QUARANTINING`.
- Stable lock files keyed by candidate ID.
- Leases in metadata store with owner, expiry, and fencing token.
- Single cleanup coordinator per partition.

Claims must commit atomically. Reading state then writing state in two separate operations lets two workers claim simultaneously. `FileLock` is advisory and filesystem/provider-dependent; all relevant writers must follow the same protocol.

Never place locks directly on files about to be moved/deleted. Use separate lock objects or stable ledgers outside candidate namespaces.

## 22. Deleting Files with Java NIO

For verified files free of races under your threat model:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteVerifiedRegularFile(Path file) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
            file, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    if (!attrs.isRegularFile()) {
        throw new IOException("Expected a regular file");
    }
    Files.delete(file);
}
~~~

This is a minimal example only. Between `readAttributes()` and `Files.delete()`, entries can still be swapped. Against adversaries able to mutate directories concurrently, use `SecureDirectoryStream.deleteFile(relativeName)` on an opened directory handle or equivalent OS primitives. If unavailable and permissions cannot eliminate races, do not use this function for sensitive cleanup.

`Files.delete()` removes directory entries; it does not guarantee overwriting contents, removing all hard links, or clearing physical SSD blocks. Nor does deleting a file remove data from backups, snapshots, replicas, or caches.

## 23. Cleaning Up Empty Directories

After deleting files, empty directories may remain. Delete a directory only if:

- The directory sits inside an authorized cleanup root.
- It is not a protected root or mount point.
- It contains no remaining entries.
- No writer is actively creating files inside it.
- It is not a symlink.

`Files.delete(directory)` fails if a directory is non-empty on typical providers; manually checking emptiness before deleting is unnecessary for best-effort cleanup, though `DirectoryNotEmptyException` must be handled. Avoid recursive deletion on unverified paths since misconfigured traversal could follow links.

## 24. Temporary Files and Stale Temp Cleanup

Temporary files need dedicated policy:

- Temp naming conventions embedding transaction IDs.
- Creation timestamps or sidecar metadata.
- Writer leases/heartbeats.
- TTLs exceeding maximum expected upload/write/compaction durations.
- Temp crash-recovery rules.

Never delete files solely because names end with `.tmp`. Writers may still be writing or awaiting publish. For temp files older than TTL:

1. Verify no lease remains.
2. Check owner process/job if applicable.
3. Confirm transaction did not commit or cannot resume.
4. Mark candidate.
5. Quarantine.
6. Delete after retention.

Temp files containing uncommitted or complete data may require recovery rather than deletion. For example, a complete temp snapshot where `CURRENT` wasn't updated yet may be a publishable generation.

## 25. Old Segments and Compaction

Append-only logs, snapshots, and indexes can leave old segments behind after compaction. A segment is orphaned only when the current manifest and all pinned generations no longer reference it.

Procedure:

- Snapshot current generation manifests.
- Map which segments belong to which generations.
- Check retention/reader pins.
- Check whether backups or replication still need the segment.
- Mark obsolete.
- Wait grace period.
- Quarantine then delete.

Never delete a segment simply because new indexes no longer point directly to it; replay, recovery checkpoints, or incremental backups may still depend on that segment.

## 26. Backups and Snapshots Are Not Orphans

Backups may not be referenced by the active catalog yet remain essential for recovery. Maintain a separate backup catalog tracking:

- Backup ID, scope, and timestamps.
- Base snapshots and incremental chains.
- Retention expiry.
- Encryption/key IDs.
- Integrity verification status.
- Legal holds or retention locks.

Reconciliation must consult backup catalogs and retention policies before scheduling files for cleanup. Never use a single active catalog to authorize deleting files across an entire volume.

## 27. Measuring Growth and Forecasting Capacity

Inventories over time enable calculating:

- Logical byte growth per hour/day.
- File and directory count growth.
- Ratios across active/temp/quarantine/backup.
- Orphan candidate generation rate.
- Cleanup success rate.
- Remaining usable space per `FileStore`.

Estimating time to threshold:

\[
T_{\text{remaining}} =
\frac{B_{\text{usable}} - B_{\text{reserve}}}
     {R_{\text{growth}}}
\]

Where `B_usable` is usable space, `B_reserve` is operational reserve, and `R_growth` is byte growth rate per time unit. When `R_growth` is zero or negative, do not divide to produce a finite duration; report "cannot forecast from current trend".

This is a linear projection, not a guarantee. Workloads spike, compaction introduces temporary write amplification, backups run periodically, and filesystem quotas can change.

## 28. Alert Thresholds and Budgets

Establish budgets per namespace:

| Namespace | Metric | Suggested threshold |
|---|---|---|
| Active data | Usable space, logical bytes, growth rate | Warning/critical per SLO and capacity lead time |
| Temp/staging | Bytes, oldest age, active lease count | Alert on old files lacking leases |
| Quarantine | Bytes, oldest candidate age | Alert on backlog exceeding retention/budget |
| Backup | Bytes, restore-point count, chain health | Alert on backup bloat or missing restore points |
| Metadata/index | Bytes, rebuild cost, generation count | Alert on index bloat or old pinned generations |

Filesystem percentage thresholds are only one signal. Account for absolute remaining bytes, growth rates, volume provisioning lead times, and scratch space required for compaction/restores.

Never set automated cleanup triggers only at critical levels without preserving reserves. When volumes near capacity, compaction or atomic replacement may require temporary space larger than the target file.

## 29. Inventory Reports and Metrics

Keep metric label cardinality bounded:

- `storage_root_id`
- `filesystem_id` or `volume_id`
- `namespace`
- `entry_type`
- `scan_status`

Never use full paths or object IDs as metric labels; cardinality will explode and leak sensitive details. Per-file details belong in access-controlled reports or audit stores.

Useful metrics:

- `inventory_scan_duration_seconds`
- `inventory_scan_errors_total`
- `inventory_files_total`
- `inventory_logical_bytes`
- `filesystem_total_bytes`
- `filesystem_usable_bytes`
- `orphan_candidates_total`
- `orphan_candidate_bytes`
- `quarantined_files_total`
- `quarantined_bytes`
- `cleanup_deleted_files_total`
- `cleanup_failed_total`
- `oldest_orphan_candidate_age_seconds`
- `missing_reference_targets_total`
- `active_writer_leases`
- `pinned_generation_count`

Attach `scanId`, epoch, `startedAt`, `completedAt`, and a `partial` flag to reports. When a scan fails mid-run, never overwrite the last known complete inventory with a partial report without clearly distinguishing them.

## 30. Pagination and Scaling for Large File Trees

For millions or billions of files:

- Partition scans across shard directories.
- Checkpoint per partition.
- Limit concurrency to avoid saturating metadata servers.
- Stream results rather than keeping all `Path`s in heap.
- Use Bloom filters or sorted key merges when reference sets are huge; verify final candidates via authoritative exact lookups.
- Run incremental scans from journals/events where available, backed by periodic full reconciliations.

Bloom filters have false positives: they can claim "possibly referenced" when unreferenced. That merely keeps extra files, safer than false negatives. Never use a Bloom filter alone to authorize deletion; verify candidates via exact lookups.

Sorted merges between metadata keys and observed keys save RAM if both are sorted under identical canonical keys. Since filesystem traversals rarely guarantee stable ordering, sort per partition or use external sorting.

## 31. Error Handling During Inventory

Common errors:

| Error | Meaning | Response |
|---|---|---|
| `AccessDeniedException` | Lacks read permission on entry/directory | Mark scan partial, fix permissions |
| `NoSuchFileException` | Entry vanished mid-scan | Log race event; do not assume orphan |
| `FileSystemLoopException` | Symlink cycle when following links | Do not follow links by default; report separately if seen |
| `IOException` | I/O or provider failure | Bounded retry, keep scan partial |
| `FileSystemException` | Provider-specific filesystem error | Log reason and safe path ID |
| `ArithmeticException` | Byte total overflow | Saturate or switch to `BigInteger` |

Never catch `Exception` and ignore it. If an error leaves part of a tree unobserved, halt orphan deletion for that partition. Missing observations cannot prove other files are orphans.

## 32. Cleanup Crash Recovery

Cleanup must tolerate crashes at every step. Persist state transitions durably by operation ID:

~~~text
candidate discovered
       |
       v
claim recorded
       |
       v
move to quarantine
       |
       v
quarantine location recorded
       |
       v
retention elapsed
       |
       v
final verification
       |
       v
delete
       |
       v
DELETED recorded
~~~

If a crash occurs after moving before updating the ledger, recovery scans quarantine for operation IDs or original keys. If a crash happens after deleting before recording `DELETED`, retry observes the missing file, checks state, and completes the ledger idempotently.

Quarantine metadata should be written before or atomically alongside the move so restarted processes can identify quarantined files. When metadata and files live on separate filesystems, no shared atomic transaction exists; use journal/intent records and a recovery state machine.

## 33. Never Confuse Orphan Cleanup with Secure Deletion

Orphan cleanup normally removes directory entries and frees blocks per filesystem semantics. It does not guarantee sensitive data is overwritten or unrecoverable:

- SSDs use wear leveling and over-provisioning.
- Snapshots/reflinks/dedup may preserve blocks.
- Backups/replicas retain copies.
- Journals or copy-on-write filesystems preserve old versions.
- Cloud/network storage enforces independent retention.

If secure deletion or crypto-erasure is required, design separate lifecycles for encryption keys, backup retention, and providers. Never describe `Files.delete()` as secure erase.

## 34. Testing Inventory and Orphan Detection

### Inventory correctness

- Regular files yield accurate logical sizes.
- Empty files are counted while contributing 0 bytes.
- Directories and symlinks are classified accurately.
- Symlinks to directories do not cause traversal outside the root.
- Permission denied marks scans partial.
- Files deleted mid-scan do not crash entire reports.
- Overflow is detected.
- Hard links and sparse files are accurately explained in reports.
- Multiple `FileStore`s are reported separately per policy.

### Reconciliation correctness

- Files with metadata references are retained.
- Unreferenced files become candidates rather than deleting immediately.
- Metadata pointing to missing files triggers missing-file alerts.
- Active writer leases block candidate transitions.
- Reader pins prevent quarantining/deletion.
- Backup catalogs and retention preserve backup files.
- Candidates reappearing in fresh snapshots revert to `REFERENCED`.
- Partial scans forbid cleanup in affected partitions.

### Crash/concurrency

- Writer creating temp files during inventory scan.
- Writer committing metadata during the grace period.
- Two cleanup workers claiming the same candidate.
- Crashes before/after quarantine moves.
- Crashes before/after delete ledger updates.
- Candidate path swapped with a symlink.
- File size/mtime/`fileKey` changing after observation.
- Restoring backups referencing older generations.
- Volumes filling up during quarantine or compaction.

Cleanup tests should use dedicated temporary directories and fixtures. Never run destructive tests against live production storage.

## 35. Operational Checklist

- Inventory roots and namespaces are explicitly defined.
- Logical size, allocated size, and filesystem capacity are distinguished.
- `FileStore`, quota, and container limitations are documented.
- Scans do not follow symlinks by default.
- Partial scans and all traversal errors are reported.
- Inventories carry scan ID, epoch, timestamps, and schema.
- Metadata snapshots serve as the authoritative reference source.
- Both observed-unreferenced and referenced-missing are reconciled.
- Temps, backups, leases, pinned generations, and legal holds are excluded from cleanup.
- Orphans require a grace period and a second verification pass.
- Cleanup claims are atomic with owners and fencing tokens where needed.
- Quarantine precedes permanent deletion.
- Quarantine has retention, capacity budgets, and recovery metadata.
- Identity and references are revalidated right before quarantine/delete.
- Writers and readers follow the same lifecycle protocol.
- Cleanup state machines are idempotent and crash-recoverable.
- Deletion is never treated as secure erase.
- Metrics, alerts, capacity forecasts, and dry-run reports exist.
- Symlinks, races, partial scans, crashes, and volume pressure are tested.

Storage capacity inventory shows where storage consumes resources; metadata reconciliation shows which files still belong to valid data. A file unreferenced in a single scan is only an orphan candidate, as it might be actively written, awaiting commit, pinned by readers, or part of a backup. Use consistent snapshots/epochs, grace periods, leases or locks, atomic claiming, and quarantines before deleting. Report partial scans, missing references, and orphan candidates separately; preserve any uncertain state. With this discipline, cleanup reclaims space repeatably, auditably, and recoverably across crashes.
