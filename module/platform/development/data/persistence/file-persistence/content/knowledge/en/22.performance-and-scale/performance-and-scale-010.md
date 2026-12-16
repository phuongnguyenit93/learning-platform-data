# Managing Free Space and Headroom for Replacement Writes

Safe replacement writes normally require creating new data before publishing it. While writing, the old data must remain intact so readers keep working and recovery can fall back if the operation fails. Consequently, a replacement operation can demand far more free space than the final data size. Compaction, snapshots, index rebuilds, and migrations share this property: old sources and new outputs must coexist until the commit is verified.

If you only check free space right before starting, multiple writers can observe the same available figure and concurrently consume the remaining space. A write may fail midway on out-of-space errors, leaving temporary files, incomplete journals, or an unpublishable generation. Durable file persistence must estimate peak space, reserve recovery headroom, bound concurrent jobs, and handle `ENOSPC` without corrupting current data.

This lesson covers measuring space with Java NIO, calculating peak space for replacements, compaction, and backups, organizing reservations, colocating staging on the same filesystem, handling space exhaustion, and testing on bounded volumes or quotas.

## 1. Final Size vs. Peak Space

Final size is the space remaining after the operation completes and cleanup has run. Peak space is the space required when multiple artifacts coexist.

For example, a live file is 8 GiB, and the application builds a 9 GiB replacement. While writing the new file, the old file stays untouched. The operation needs at least 9 GiB of new space plus journal, manifest, temporary index, and headroom. Only after publishing the new file can the old file be cleaned up—and only if no reader or backup still needs it.

~~~text
Before replacement:
  current.data       8 GiB

During write:
  current.data       8 GiB
  replacement.tmp    9 GiB
  journal/metadata   0.2 GiB

After commit and cleanup:
  replacement.data   9 GiB
~~~

In this example, the final footprint is 9 GiB, yet the operation requires roughly 17.2 GiB before adding a safety margin. Sizing solely by final footprint underestimates peak demand by nearly half.

## 2. Operations That Create Peak Space Demand

| Operation | Why Extra Space Is Needed |
|---|---|
| Atomic replacement | Temporary file must finish writing before replacing target |
| Compaction | New segments/generation are built while old segments remain |
| Snapshot | New snapshot coexists with prior snapshot during publication |
| Index rebuild | New index is built prior to swapping active index |
| Schema migration | Target data may coexist alongside source data |
| Backup | Copy needs its own space; same-volume backups do not protect against volume loss |
| Journal/WAL | Logs grow before checkpoints or cleanup run |
| Recovery | Space to write markers, checkpoints, diagnostic copies, or redo data |
| Reader retention | Old generations stay pinned while readers remain open |

Not all components reside on the same volume. Calculate space separately per `FileStore` or quota. If staging sits on a different volume than the target, moves can degrade into copies and lose atomic rename guarantees.

## 3. Peak Space Estimation Formula

For a replacement write, start from:

~~~text
requiredPeak =
    replacementOutput
  + journalGrowth
  + manifestAndMetadata
  + temporaryIndexOrCheckpoint
  + concurrentWork
  + safetyHeadroom
~~~

Where:

- `replacementOutput`: maximum size of the new file or generation.
- `journalGrowth`: WAL/journal growth expected prior to checkpointing or cleanup.
- `manifestAndMetadata`: manifests, pointers, checksums, directory metadata, and auxiliary files.
- `temporaryIndexOrCheckpoint`: new indexes or checkpoints built alongside data.
- `concurrentWork`: space already allocated for peer jobs on the same volume.
- `safetyHeadroom`: space off-limits to normal work, reserved for recovery and variance.

For compaction, `replacementOutput` is usually the entire target generation, not merely incremental delta growth. Old sources stay until the new generation commits and reader pins clear.

When output size depends on data, use conservative bounds or cap output. Never treat average compression ratios as hard bounds; worst-case inputs compress poorly.

## 4. Calculating Space for a Simple Replacement

Suppose:

| Component | Space |
|---|---:|
| New target file | 9 GiB |
| Additional journal growth | 128 MiB |
| Manifest and checksums | 8 MiB |
| Temporary index | 512 MiB |
| Safety headroom | 2 GiB |
| Minimum total | ~11.63 GiB |

Do not add the existing file size into `requiredPeak` when computing *additional* free space needed, since the old file already occupies space before the job begins. However, still include the old file in total volume capacity planning.

Keep two questions distinct:

- How many free bytes remain on the volume right now?
- How many *additional* bytes beyond existing data does the operation need?

Never double-count the old file in free-space checks, yet never omit it from overall capacity forecasting.

## 5. Compaction Often Needs More Peak Space Than Final Output

Compaction reads multiple old segments and writes a new generation. During build:

~~~text
old segments:           12 GiB
new generation building: 10 GiB
new index:               1 GiB
journal & metadata:     0.3 GiB
~~~

The new generation may end up smaller than the old segments combined, yet the volume must hold both sources and targets concurrently. Even after `CURRENT` switches to the new generation, old segments may still be needed by active readers, snapshot retention, rollbacks, or backups.

Never reclaim old space immediately upon moving `CURRENT`. Cleanup must wait for reader leases/pins, transaction completion, and retention rules. When readers hold memory mappings, active mappings also affect file reclamation.

## 6. Distinguishing Free Space, Usable Space, and Quotas

Filesystems expose several space figures:

| Metric | Meaning |
|---|---|
| Total space | Total capacity reported by the provider for the `FileStore` |
| Unallocated space | Unallocated space on the filesystem |
| Usable space | Space the provider reports as usable by the current JVM |
| User/project quota | Allocation cap applied to a user, group, or project |
| Container/ephemeral quota | Cap enforced by the container runtime or deployment platform |

In Java NIO, `FileStore` provides `getTotalSpace()`, `getUnallocatedSpace()`, and `getUsableSpace()`. `getUsableSpace()` is typically best for application admission checks because it reflects space usable by the JVM. All values are still point-in-time snapshots that can change immediately afterward.

Quotas, container ephemeral storage, snapshot overhead, and inode limits may not be captured by a single `FileStore` metric. Where external quotas exist, query platform metrics or configure those limits explicitly in the application.

## 7. Reading Space with Java NIO

`Files.getFileStore` requires an existing path. When the target directory does not exist yet, query an existing parent directory on the same volume:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

record SpaceSnapshot(
        long totalBytes,
        long usableBytes,
        long unallocatedBytes) {
}

static SpaceSnapshot readSpace(Path existingDirectory)
        throws IOException {
    if (!Files.isDirectory(existingDirectory)) {
        throw new IOException(
                "Path to check must be an existing directory");
    }

    FileStore store = Files.getFileStore(existingDirectory);
    return new SpaceSnapshot(
            store.getTotalSpace(),
            store.getUsableSpace(),
            store.getUnallocatedSpace());
}
~~~

Never assume `usableBytes` always equals `unallocatedBytes`. If a provider cannot determine a metric, treat unknown or zero values as grounds to reject large jobs or fall back to platform-appropriate checks.

Ensure the checked path resides on the same `FileStore` as staging and target files. Checking a temp directory on another volume yields misleading numbers.

## 8. Overflow-Checked Byte Arithmetic

File sizes and capacities use `long`. When summing components, check for arithmetic overflow:

~~~java
import java.io.IOException;

record SpaceBudget(
        long replacementBytes,
        long journalBytes,
        long metadataBytes,
        long temporaryIndexBytes,
        long concurrentBytes,
        long safetyHeadroomBytes) {

    SpaceBudget {
        if (replacementBytes < 0
                || journalBytes < 0
                || metadataBytes < 0
                || temporaryIndexBytes < 0
                || concurrentBytes < 0
                || safetyHeadroomBytes < 0) {
            throw new IllegalArgumentException(
                    "Estimated space cannot be negative");
        }
    }

    long requiredBytes() throws IOException {
        try {
            long total = Math.addExact(
                    replacementBytes, journalBytes);
            total = Math.addExact(total, metadataBytes);
            total = Math.addExact(total, temporaryIndexBytes);
            total = Math.addExact(total, concurrentBytes);
            return Math.addExact(total, safetyHeadroomBytes);
        } catch (ArithmeticException e) {
            throw new IOException(
                    "Total estimated space overflowed", e);
        }
    }
}
~~~

Never perform plain `long` addition and check `< 0` afterward; overflow can wrap huge positive numbers into negative values and fool admission checks.

`concurrentBytes` covers peer concurrent work not already tracked in a reservation ledger. If a budget manager already tracks reservations for all running jobs, do not pass the same bytes again via `concurrentBytes` or capacity will be double-counted.

## 9. Admission Checks Before Starting

A basic check:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void requireSpace(
        Path stagingDirectory,
        SpaceBudget budget) throws IOException {

    long required = budget.requiredBytes();
    long usable = Files.getFileStore(stagingDirectory)
            .getUsableSpace();

    if (usable <= 0 || usable < required) {
        throw new IOException(
                "Insufficient space: usable=" + usable
                + ", required=" + required);
    }
}
~~~

This is only an initial admission gate. It does not lock space on the filesystem and does not guarantee later writes will succeed. Other processes, system logs, or operators can consume space right after the check. Pair it with in-app reservations, safety headroom, and real write-error handling.

## 10. Free-Space Checks Have Race Conditions

Two writers can read usable space simultaneously:

~~~text
Volume usable: 10 GiB

Writer A needs 7 GiB -> check PASSES
Writer B needs 6 GiB -> check PASSES

A writes 7 GiB
B writes 6 GiB
Total demand: 13 GiB -> ENOSPC
~~~

Each individual check was accurate at read time. The mistake is treating a point-in-time read as an exclusive reservation.

Admission control must account for admitted work that has not yet finished allocating bytes. Within one JVM, route all writers through a shared budget manager. Across multiple processes, use a shared reservation ledger or a central coordinator with inter-process locks.

## 11. Reservations for Concurrent Writers

Suppose:

- `U` is current usable space.
- `H` is safety headroom to retain.
- `R` is total unconsumed reservations across admitted jobs.
- `B` is the new reservation request.

Admit a new job only when:

~~~text
U >= H + R + B
~~~

Hold the reservation until the job commits or aborts and releases unnecessary staging files. As bytes are genuinely allocated and reflected in subsequent `usableSpace` measurements, decrement the remaining reservation accordingly to avoid counting those bytes twice. If a job grows beyond its estimate, require an additional reservation before writing further.

An in-JVM budget manager can use `synchronized` or locks to update `R` atomically. All writers must share the same manager; creating separate managers per component restores the race condition.

## 12. Example: In-JVM Space Reservations

This code demonstrates managing committed space promises across jobs within one process:

~~~java
import java.io.IOException;

final class InProcessSpaceBudget {
    private long reservedBytes;
    private final long safetyHeadroomBytes;

    InProcessSpaceBudget(long safetyHeadroomBytes) {
        if (safetyHeadroomBytes < 0) {
            throw new IllegalArgumentException();
        }
        this.safetyHeadroomBytes = safetyHeadroomBytes;
    }

    synchronized Reservation reserve(
            long usableBytes,
            long requestedBytes) throws IOException {
        if (usableBytes < 0 || requestedBytes <= 0) {
            throw new IllegalArgumentException();
        }

        final long required;
        try {
            required = Math.addExact(
                    Math.addExact(
                            reservedBytes,
                            safetyHeadroomBytes),
                    requestedBytes);
        } catch (ArithmeticException e) {
            throw new IOException("Reservation overflow", e);
        }

        if (usableBytes < required) {
            throw new IOException("Insufficient headroom for new job");
        }

        reservedBytes = Math.addExact(
                reservedBytes, requestedBytes);
        return new Reservation(this, requestedBytes);
    }

    private synchronized void release(long bytes) {
        reservedBytes -= bytes;
        if (reservedBytes < 0) {
            throw new IllegalStateException(
                    "Reservation accounting went negative");
        }
    }

    private synchronized void consume(long bytes) {
        reservedBytes -= bytes;
        if (reservedBytes < 0) {
            throw new IllegalStateException(
                    "Reservation accounting went negative");
        }
    }

    static final class Reservation implements AutoCloseable {
        private InProcessSpaceBudget owner;
        private long remainingBytes;

        private Reservation(
                InProcessSpaceBudget owner, long bytes) {
            this.owner = owner;
            this.remainingBytes = bytes;
        }

        public synchronized void consume(long allocatedBytes) {
            if (owner == null
                    || allocatedBytes < 0
                    || allocatedBytes > remainingBytes) {
                throw new IllegalArgumentException(
                        "Invalid consumed space amount");
            }
            owner.consume(allocatedBytes);
            remainingBytes -= allocatedBytes;
        }

        @Override
        public synchronized void close() {
            if (owner != null) {
                owner.release(remainingBytes);
                remainingBytes = 0;
                owner = null;
            }
        }
    }
}
~~~

This example is single-JVM only. Call `consume` only after confirming physical space has been allocated and reflected in the next usable-space check; never treat sparse logical offsets as physically consumed bytes. Production systems must also handle process crashes, stalled jobs, reservation adjustments, and transaction state. Heap-held reservations vanish on process exit; across multiple processes, use a durable ledger or shared coordinator.

## 13. Inter-Process Reservations

When multiple JVMs write to one volume, a local lock is insufficient. Options:

- A dedicated capacity coordinator service across all writers.
- A persistent reservation file/ledger updated under a stable `FileLock`.
- A bounded job queue whose worker exclusively owns the volume.
- Separate volume quotas partitioning storage so jobs do not share one budget.

Ledgers should record reservation ID, transaction ID, volume ID, byte count, creation timestamp, and status. On recovery, never delete a reservation solely because its owning process died; verify first whether the transaction committed, aborted, or left staging requiring cleanup.

Never use path strings alone as volume identifiers. Two mount points can point to the same filesystem, or a path can be remounted. Use explicit volume IDs provided or configured by the deployment environment.

## 14. Choosing Safety Headroom

Safety headroom is capacity reserved for operations outside normal write flows:

- Writing journals or recovery markers.
- Creating small checkpoints.
- Writing diagnostic logs and manifests.
- Completing temporary file cleanup.
- Keeping the service operational while rejecting new heavy jobs.

No single percentage fits every system. Size headroom based on:

1. Maximum recovery metadata size.
2. Log growth while transitioning to read-only mode.
3. Number of transactions potentially sitting in `PREPARED` state.
4. Largest cleanup operation footprint.
5. Space fluctuations from system processes or peer tenants.
6. Practiced RPO/RTO recovery procedures.

Configure headroom explicitly in bytes, backed by metrics and alerts. Never shrink headroom just to push extra throughput.

## 15. Stop and Resume Thresholds

Use dual thresholds for admission throttling:

- Stop threshold: when usable space drops below this level, stop accepting heavy jobs or lower concurrency.
- Resume threshold: re-open admission only after space climbs past a higher threshold than the stop level.

Two thresholds introduce hysteresis, preventing rapid admission oscillation near one boundary.

Example:

~~~text
usable space drops
       |
       v
below STOP -> stop compaction and large replacements
       |
       v
cleanup / backup rotation / operator action
       |
       v
above RESUME -> resume admission gradually
~~~

`RESUME` must exceed `STOP` when measuring free space. Pick thresholds around peak job footprints and ingest rates rather than arbitrary volume percentages.

## 16. Dedicated Recovery Reserve

Some systems keep a preallocated emergency reserve file. When a volume nearly fills, operators or runbooks delete that file to free blocks for small recovery markers or cleanup.

Reserve files have caveats:

- Creating an empty or sparse file does not guarantee physical block allocation.
- Java NIO has no portable API guaranteeing physical block preallocation across all filesystems.
- Writing zeros may be compressed, sparsified, or deduplicated by the filesystem.
- Deleting a reserve file can require directory metadata updates, which may still fail if the filesystem is completely full.
- A reserve file does not provide room for a large replacement; it is strictly a safety valve for tiny recovery writes.

If using a reserve file, create and verify it while space is plentiful, isolate its name/path, never map it, and exclude it from regular cleanup. Release it only under incident runbooks during space exhaustion, then recreate it once space recovers.

## 17. Preallocation and Sparse Files

Preallocation detects space exhaustion earlier, provided filesystem semantics are understood. `Files.createFile` creates only a directory entry and an empty file; it reserves zero future payload blocks.

`FileChannel.truncate` only shrinks files when the target size is smaller than the current size; do not call `truncate` to extend a file and assume preallocation. Writing one byte at the trailing offset can create a sparse file depending on the filesystem, proving nothing about physical block allocation.

Standard Java has no portable equivalent to `posix_fallocate`. If physical preallocation is required:

- Use controlled native/platform-specific APIs.
- Or write actual data blocks and `force`, accounting for I/O cost.
- Verify quotas and space after allocation.
- Test on the target filesystem, including sparse handling, compression, deduplication, and copy-on-write if enabled.

Never treat preallocation as an absolute guarantee against future `ENOSPC`; metadata, journals, and other writers still consume capacity.

## 18. Staging Must Reside on the Same FileStore as the Target

To publish via atomic move, create staging in the same directory or filesystem as the target:

~~~text
data/
  CURRENT
  generation-41/
  generation-42.tmp/
~~~

If staging lives on a different volume, moves may fail or fall back to copying. Cross-filesystem copies are not atomic renames; they can fail mid-copy and leave partial target files.

Call `Files.getFileStore` on both staging and target directories to confirm they share the same `FileStore`. Sharing a parent directory usually keeps staging on the same filesystem, though mount points and providers must still be verified in deployment environments.

## 19. Safe Ordering for Replacement Writes

A safe replacement sequence:

1. Compute maximum output size plus auxiliary artifacts.
2. Check usable space and acquire a reservation.
3. Create the temporary staging file inside the target directory.
4. Stream data while handling partial writes.
5. `force` the temporary file per durability policy.
6. Read back or verify checksums, size, and schema.
7. Write commit intent if required by the protocol.
8. Publish the new file via atomic move or manifest pointer.
9. Re-read the commit point to verify.
10. Only then release the reservation and schedule cleanup.

If writing, forcing, or verifying fails, leave the current file untouched. Delete transaction-owned staging when safe; if cleanup fails due to `ENOSPC` or I/O errors, leave it marked for orphan recovery.

## 20. Example: Writing and Forcing a Staging File

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(
        FileChannel channel, ByteBuffer buffer) throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written <= 0) {
            throw new IOException("Write made no progress");
        }
    }
}

static Path writeStagingFile(
        Path targetDirectory, byte[] bytes) throws IOException {
    Path stagingFile = Files.createTempFile(
            targetDirectory, ".replacement-", ".tmp");
    try {
        try (FileChannel channel = FileChannel.open(
                stagingFile, StandardOpenOption.WRITE)) {
            writeFully(channel, ByteBuffer.wrap(bytes));
            channel.force(true);
        }
        return stagingFile;
    } catch (IOException failure) {
        try {
            Files.deleteIfExists(stagingFile);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This snippet uses a byte array for clarity; for large files, stream in chunks to avoid holding the entire output on the heap. `Files.createTempFile` creates a unique staging name inside the target directory. If the process dies before cleanup, the dedicated prefix lets recovery identify it—never delete temp files purely based on age.

This code throws `IOException` if a write makes no progress so callers can apply bounded retries or abort per policy. It focuses on partial writes and `force`; production writers must also enforce backpressure and cancellation.

## 21. Publishing via Atomic Move

Simple example:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publish(
        Path staging, Path target) throws IOException {
    try {
        Files.move(
                staging,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Filesystem does not support required atomic move", e);
    }
}
~~~

Providers can enforce distinct rules when `target` already exists under `ATOMIC_MOVE`; never assume every filesystem replaces targets identically. Test real semantics before relying on them. If atomic move is unsupported, never silently fall back to copying while still claiming atomic replacement.

For generation-based storage, it is usually safer to create uniquely named generation directories, verify the full generation, and then swap a tiny pointer like `CURRENT` under a tested protocol. Retain older generations per retention rules and reader pins.

Atomic move also does not guarantee directory-entry durability across power loss on all platforms. Under strict durability contracts, sync directory metadata using platform-appropriate mechanisms and run crash tests.

## 22. Never Delete the Old File First to Free Space Before Writing the New File

A tempting space-saving shortcut is deleting the old file first and then writing its replacement. If the process crashes in between, the only copy of the data is gone with nothing left for recovery.

If space is insufficient for old + new:

- Reject the operation and request safe capacity reclamation.
- Write chunked replacements under a journal/redo protocol specifically designed for partial progress.
- Stage on a separate volume under an appropriate copy/verify/publish workflow.
- Increase quotas or expand the volume before admitting the job.

Never invent ad-hoc in-place overwrites to save space without WALs, checksums, recovery, and crash testing. Data safety outweighs pushing a replacement through without headroom.

## 23. Handling ENOSPC and Quota Exceeded

Space exhaustion can strike during:

- Opening a file or creating a directory entry.
- Writing a chunk.
- Forcing data.
- Writing journals or manifests.
- Creating indexes or checkpoints.
- Renaming/replacing files requiring metadata updates.
- Writing backups or logs.

Many providers surface these failures as `IOException` or `FileSystemException`. Never rely solely on exception message text to distinguish every quota type; pair telemetry with native error codes where available.

When hit:

1. Stop admitting new jobs on that volume.
2. Mark the active transaction uncommitted.
3. Never publish unverified staging files.
4. Keep `CURRENT` or the active file untouched.
5. Close channels and release locks per protocol.
6. Clean up only artifacts owned by that transaction if safe.
7. If metadata-constrained cleanup fails, apply the emergency reserve runbook.
8. Log an incident and transition the service to degraded/read-only mode if needed.
9. Once capacity is restored, run recovery and verification before reopening writes.

Never blindly retry writes while usable space has not increased. Blind retries generate I/O and log storms and can worsen instability.

## 24. When Even the Journal Cannot Be Written

`ENOSPC` can occur right when the application tries to write an `ABORTED` or recovery marker. That is why headroom for journals and metadata must be reserved separately.

If terminal records cannot be written:

- Never declare the transaction durably aborted.
- Leave transaction outcome unknown and keep the service not-ready/read-only per policy.
- Embed transaction IDs in staging names so recovery identifies them.
- Once space returns, inspect `CURRENT`, journals, and manifests to resolve commit/abort state.
- Never delete artifacts purely by file age.

An emergency reserve can help write a tiny marker or complete cleanup, but cannot replace a sound journal protocol. Recovery must stay deterministic even when the final marker fails to write.

## 25. Cleaning Up Staging Files After Failures

Every staging file should carry or link to:

- Transaction ID.
- Generation or job ID.
- Status or candidate manifest.
- Checksum if writing finished.
- Rules identifying ownership and safe cleanup timing.

Cleanup must check whether the file is referenced by `CURRENT`, manifests, backups, or reader pins. Delete only artifacts proven to be orphans. Never delete another active process's temp file merely because it is older than a fixed age threshold.

If cleanup fails due to metadata exhaustion or permissions, record it and retry later. Orphan cleanup must be idempotent.

## 26. Space for Backups and Retention

Same-volume backups consume capacity without protecting against volume failure, ransomware, or accidental whole-filesystem deletion. Even when operational staging puts a temporary copy on the same volume, keep an independent copy elsewhere.

Capacity models must account for:

- Current active generation.
- Older generations pinned by active readers.
- Rollback windows.
- Retained backups and their sizes.
- Snapshot retention.
- Uncheckpointed journals.
- Rebuildable indexes.
- Temporary compaction/migration outputs.

Without bounded retention, storage grows unboundedly even when each replacement maintains sufficient headroom. Enforce caps on generation counts, ages, backup counts, and total volume usage.

## 27. Copy-on-Write, Snapshots, and Reflinks

Some filesystems and storage layers support snapshots, reflinks, or copy-on-write. Two files may initially share physical blocks; when one mutates, the system allocates new blocks. Logical file sizes then fail to reflect actual new physical space required.

Under COW:

- Snapshots look cheap when created, then grow as data mutates.
- Deleting a logical file does not guarantee freeing blocks still referenced by snapshots.
- Compaction can allocate more fresh blocks than expected.
- Quotas may charge against physical blocks, logical sizes, or custom rules.

Read provider metrics and test with production-like workloads. Never multiply file size by snapshot count as an exact formula when storage uses block sharing.

## 28. Compression and Output Size Variance

Compression makes output sizes data-dependent. Repetitive text compresses sharply; already-compressed or high-entropy batches barely shrink.

For estimation:

- Use worst-case codec bounds if defined.
- Without tight bounds, enforce a maximum output cap and abort if exceeded.
- Add metadata, indexes, and block alignment.
- Never admit jobs against tight headroom using average compression ratios.
- If output outgrows its reservation, request additional reservation before continuing writes.

When codecs can expand incompressible inputs via framing headers, never assume compression always saves space.

## 29. Inodes and Metadata Limits

Free bytes do not guarantee files can still be created. Filesystems can run out of inodes, directory entries, or metadata quotas before exhausting data blocks—especially under one-file-per-record designs.

Monitor:

- File and directory counts.
- Inode or file-count quotas if exposed by the platform.
- Uncleaned staging files.
- Retained segments and snapshots.
- File creation rate per second.

Packing records into segments or container files curbs metadata pressure, provided suitable indexes and compaction exist.

## 30. Capacity Monitoring and Alerting

Track metrics including:

| Metric | Purpose |
|---|---|
| `filesystem_total_bytes` | Total capacity |
| `filesystem_usable_bytes` | Space provider reports usable to JVM |
| `filesystem_unallocated_bytes` | Unallocated space |
| `application_reserved_bytes` | Reservations held by active jobs |
| `safety_headroom_bytes` | Required safety headroom |
| `replacement_peak_estimate_bytes` | Estimated peak space per job |
| `staging_bytes` | Current staging footprint |
| `orphan_bytes` | Unreferenced artifact footprint |
| `compaction_output_bytes` | Compaction outputs |
| `backup_bytes` | Backup footprint |
| `enospc_failures` | Out-of-space failure count |
| `quota_exceeded_failures` | Quota failure count |
| `capacity_admission_rejections` | Jobs rejected by admission control |

Tag metrics by volume ID, tenant, or quota scope. Never track only one machine-wide percentage if data spans multiple mount points.

Alerts should include time-to-exhaustion forecasts. For instance, if average growth is `G` bytes/hour and usable space beyond reservations is `U`, estimated runway is `U / G`. Forecasts guide operations but never replace admission checks.

## 31. Multi-Volume Capacity Models

When data, journals, backups, and staging occupy separate volumes, budget each independently:

| Volume | Contents | Required Checks |
|---|---|---|
| Data | Current and new generations | Replacement/compaction peak |
| Journal | WAL, checkpoints, transaction markers | Commit/recovery headroom |
| Staging | Temporary files and migration outputs | Dedicated quota and cleanup |
| Backup | Snapshots and copies | Retention and restore tests |
| Index | Active indexes and index rebuilds | Rebuildability or coexisting space |

Never sum usable space across volumes and assume any job can use the total. A job needing 5 GiB on the data volume cannot use 10 GiB free on the backup volume unless architecture supports moving data there with compatible semantics.

## 32. Testing Out-of-Space Scenarios

Never fill production volumes to test failure handling. Use dedicated test filesystems, loopback volumes, container quotas, or space-limited test fixtures.

Tests should cover:

- Admission passing when headroom is satisfied.
- Admission rejecting when one byte short of budget.
- Two competing writers prevented from oversubscribing by reservations.
- Reservations released properly after commits and aborts.
- Process crashing while holding a reservation; recovery cleaning/resolving ledger state.
- Replacement aborting midway through staging write.
- `ENOSPC` during chunk writes.
- `ENOSPC` during `force` or journal writes.
- `AtomicMoveNotSupportedException`.
- Existing target with differing provider replacement semantics.
- Staging and target located on distinct `FileStore` instances.
- Compaction output exceeding initial estimates.
- Quota exceeded while `FileStore` still reports usable space.
- Inode exhaustion while free bytes remain.
- Snapshot/COW causing physical block growth on updates.
- Idempotent repeated runs of orphan cleanup.
- Emergency reserve release and restoration per runbook.

Every test must verify that live data remains readable, `CURRENT` never points to partial candidates, uncommitted transactions are never reported successful, and subsequent recovery proceeds cleanly.

## 33. Common Mistakes

- **Checking only final size:** replacements require old and new to coexist. Size for peak space.
- **Treating `getUsableSpace` as a lock/reservation:** values change right after reading. Use budget managers and headroom.
- **Letting each writer check independently:** concurrent writers oversubscribe the volume. Use a shared coordinator.
- **Staging on another volume:** moves can become copies or lose atomicity. Keep staging on the same `FileStore`.
- **Deleting old files before writing new ones:** crashes destroy the sole data copy. Keep sources until commit.
- **Sizing with average compression ratios:** worst-case inputs expand output. Use conservative bounds.
- **Treating empty files as preallocation:** directory entries do not reserve data blocks.
- **Calling `truncate` to extend and preallocate:** `FileChannel.truncate` is not a preallocation API.
- **Omitting journal headroom:** under `ENOSPC`, recovery cannot write markers either.
- **Cleaning up purely by file age:** can delete staging of slow active jobs. Check transaction states and references.
- **Assuming free bytes guarantee file creation:** inodes or metadata quotas may be exhausted.
- **Deleting old generations immediately on publish:** readers, snapshots, or rollbacks may still pin them.
- **Falling back to copy when atomic move fails:** silently breaks atomicity without a supporting commit protocol.

## 34. Recommended Operational Workflow

Before executing a replacement, compaction, or migration:

1. Identify actual volumes and quotas for every output.
2. Measure source size and calculate maximum output size.
3. Add journals, manifests, indexes, checkpoints, and temporary metadata.
4. Add reservations of concurrent jobs and safety headroom.
5. Read usable space and verify quota/inode headroom where available.
6. Acquire a reservation under the coordinator or stable inter-process lock.
7. Create staging on the exact same `FileStore` as the target.
8. Stream writes, handle partial writes, and enforce output caps.
9. `force` and verify sizes, checksums, and schemas.
10. Record commit intent and publish via atomic protocol.
11. Read back the commit point to confirm.
12. Release the reservation once the transaction reaches a terminal state.
13. Retain older generations per reader pins and retention policies.
14. Clean up orphans only after confirming zero remaining references.
15. On `ENOSPC`, halt admission, preserve active data, and run recovery before reopening writes.

## Conclusion

Space management for replacement writes must plan around peak footprints throughout the transaction. Old files, new files, journals, manifests, temporary indexes, and reader-pinned generations coexist; free space after completion never reflects real demand. Use `FileStore.getUsableSpace` for visibility, treating it as a snapshot rather than a lock. Combine budget managers, inter-process reservations, stop/resume thresholds, and safety headroom. Stage on the same `FileStore`, `force` and verify before publishing, and retain old data until commit confirmation. When `ENOSPC` strikes, halt admission and safeguard the commit point—never delete live data just to push an under-provisioned operation through.
