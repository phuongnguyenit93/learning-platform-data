# Splitting Logs into Segments

## 1. Why Must an Append-Only Log Be Split into Segments?

An append-only log writes new records to the end of a file. This organization is simple while the log is small, yet a single file can grow continuously over the application's lifetime. One monolithic file eventually creates operational and recovery problems:

- Startup must scan a massive file to find the last valid boundary.
- Backing up an actively written file requires tight coordination with the writer.
- Deleting expired old data may force rewriting or copying the retained portion.
- An error near the end of the file can slow down validation of the entire log.
- A huge file is hard to move, compress, archive to cold storage, or transfer over the network.
- Log rotation and capacity-based retention require clear management boundaries.

**Log segmentation** splits the stream of records into smaller files called segments. Each segment holds a contiguous range of records. When the current segment reaches a size, time, or record-count threshold, the writer closes that segment and opens the next one.

Example:

~~~text
segments/
  segment-000000000001.log
  segment-000000000002.log
  segment-000000000003.open
~~~

The two `.log` files are closed (sealed) segments. The `.open` file is the segment currently receiving records.

Splitting into segments does not by itself make data more durable. The application still needs per-record framing, checksums, a `force` policy, writer locking, and a recovery procedure. Segmentation organizes the log's lifecycle into smaller units that are easier to inspect and manage.

## 2. Defining Segment Boundaries and Identity

Each segment needs a stable identity independent of system clocks that might jump backward. One option is a **monotonically increasing `segmentId`**:

- The first segment has ID 1.
- The next segment has ID 2.
- IDs are never reused once a segment has been published.
- Processes writing to the same store must assign IDs under the same locking protocol.

Filenames can be zero-padded so lexicographical sorting matches numerical order:

~~~text
segment-000000000001.log
segment-000000000002.log
segment-000000000003.open
~~~

Never use timestamps alone as segment identities. Two segments could be created within the same time unit, clocks can be adjusted backward, and multiple machines can have differing clocks.

A segment should typically record the following metadata:

- Segment ID.
- Format version.
- First sequence.
- Last sequence when closed.
- Creation timestamp for observability and operations.
- Open/sealed status.
- Checksum or digest per integrity control policy.

Record sequences should increase continuously across the entire log rather than resetting to 1 in each segment. That enables readers to detect missing, duplicate, or out-of-order entries when assembling segments.

## 3. Directory Structure and Filenames

A basic layout:

~~~text
data/
  store.lock
  manifest.dat
  segments/
    segment-000000000041.log
    segment-000000000042.log
    segment-000000000043.open
    .segment-000000000044.tmp
~~~

Roles:

| Component | Purpose |
| --- | --- |
| `store.lock` | Stable lock file coordinating writers and administrative operations |
| `manifest.dat` | Metadata accelerating lookup of segments, sequences, and checkpoints |
| `segments/*.log` | Closed segments, no longer appended to |
| `segments/*.open` | Currently active segment |
| `segments/.*.tmp` | Temporary files during segment creation or transitions |

The lock file must be stable and never deleted or replaced while processes may access the store. Do not lock a segment directly that will be renamed upon closing; locks must bind to a separate file with a stable lifecycle.

Every new segment should be created with `CREATE_NEW` to avoid accidentally truncating an existing file with the same ID. If the name already exists, inspect the store state and allocate another ID per recovery; never reopen with `TRUNCATE_EXISTING`.

## 4. Segment Headers and Footers

Alongside per-record framing, a segment can have its own header and footer:

~~~text
+--------------------------------+
| Segment header                |
| magic / format version        |
| segment ID / first sequence   |
| creation metadata / checksum  |
+--------------------------------+
| Record 1                       |
+--------------------------------+
| Record 2                       |
+--------------------------------+
| ...                            |
+--------------------------------+
| Record N                       |
+--------------------------------+
| Segment footer / seal         |
| last sequence / record count  |
| digest / sealed marker        |
+--------------------------------+
~~~

The **header** tells the reader which segment it is reading and how to interpret its contents. The header should include magic, version, segment ID, and expected first sequence. A checksum can be added to detect header corruption.

The **footer** marks that the segment was intentionally closed. It can include the last sequence, record count, byte count, and a content digest. Readers can compare the footer against actual scan results.

An `.open` segment has no sealed footer. On rollover, the writer writes the footer, calls `force`, and renames the segment to `.log`. Readers treat `.log` as a closed segment only if both the footer and all records are valid.

The footer does not replace per-record checksums. The footer verifies the segment as a whole; record checksums pinpoint error locations and individual record boundaries.

## 5. Choosing Rollover Thresholds

A segment can be closed when it meets one or more thresholds:

- **Size:** total segment bytes reach `maxSegmentBytes`.
- **Time:** segment has been active longer than `maxSegmentAge`.
- **Record count:** record count reaches `maxRecordsPerSegment`.
- **Operational events:** backup, checkpoint, snapshot, or administrative command.
- **Storage conditions:** need to open a new segment on a volume with sufficient free space.

In practice, thresholds are often combined:

~~~text
rotate when:
  currentBytes >= maxSegmentBytes
  OR nextRecordBytes > maxSegmentBytes - currentBytes
  OR currentAge >= maxSegmentAge and segment is non-empty
  OR currentRecordCount >= maxRecordsPerSegment
~~~

Checking size before appending avoids exceeding the threshold merely because of one new record. If a single record is larger than `maxSegmentBytes`, choose an explicit policy:

- Reject the record if it exceeds format limits.
- Allow a segment containing only that large record and log the exception.
- Set the segment threshold larger than the maximum payload limit.

Never split a single record across two segments unless the format is explicitly designed to support it. One record must reside entirely within one segment.

When evaluating thresholds, use overflow-safe comparisons instead of blindly adding two `long` values. First verify `currentBytes` is non-negative and does not exceed `maxSegmentBytes`, then compare `nextRecordBytes` against the remaining capacity.

## 6. Choosing Segment Size Based on Workload

Segments that are too small increase file count, directory metadata overhead, open/close operations, and manifest size. Segments that are too large increase scan, backup, and restore times as well as the amount of data inspected during recovery.

Consider:

- Average and peak write rates.
- Average and maximum record sizes.
- Target recovery time.
- Backup schedule and retention period.
- Filesystem performance with large file counts.
- Compression, checksumming, and segment transfer costs.
- Disk space and retention policies.

For example, 256 MiB, 1 GiB, or 4 GiB can serve as starting points for benchmarking, not universal standard sizes for every application.

If a log writes 20 MiB per second, a 1 GiB segment fills up in roughly 51 seconds under sustained load. If the write rate is only 100 KiB per second, the same segment can take hours to fill. Thus, time thresholds may be needed when periodic backup boundaries are desired.

## 7. Time-Based Rollover

Time-based rollover is useful when systems need hourly/daily segments or want to bound how long data stays in an open segment.

Avoid creating a new segment every time a timer fires if no new records arrived. You can store `openedAt` or `lastAppendAt`, and rotate only when the segment is non-empty and has exceeded the configured duration.

Segment creation time serves classification and operations; `segmentId` remains the primary ordering identity. Do not use timestamps to infer sequences or determine which segment should be replayed first.

System clocks can change due to NTP, manual adjustment, or reboots. When measuring segment age within a running process, use a monotonic clock such as `System.nanoTime()` for elapsed duration; wall-clock times remain useful for observability metadata.

`nanoTime` values are meaningful only when comparing readings within the same process execution; never persist them as absolute timestamps or compare `nanoTime` values across JVM restarts.

## 8. Safe Rollover Sequence

A rollover protocol must ensure the old segment is completely closed before the new segment becomes the active write target.

General sequence:

~~~text
Stop accepting appends to old segment
          |
          v
Write footer / seal marker
          |
          v
force(true) old segment
          |
          v
Close old channel
          |
          v
ATOMIC_MOVE .open -> .log
          |
          v
Sync directory if platform supports
          |
          v
Create new .open segment with CREATE_NEW
          |
          v
Write header and force(true)
          |
          v
Sync directory if platform supports
          |
          v
Update active segment and resume appends
~~~

Principles:

1. Only one writer may perform rollover at a time.
2. Never write more records into a segment after the seal footer has been written.
3. Never rename a segment before its footer and content have been forced per policy.
4. Create the new segment with a higher ID and a valid header.
5. Resume accepting appends only after the new segment is ready.
6. If atomic move is mandatory yet unsupported by the provider, report an error and stop rollover safely.

Atomic move changes the filename in a single step if supported by the provider. It does not automatically sync directory metadata. If surviving power loss includes file creation, renaming, or directory entry deletion, a platform-appropriate directory sync mechanism is needed. Java SE provides no portable directory fsync guarantee across all providers.

## 9. Java Example for the Rollover Workflow

The example below focuses on operation order. `encodeSeal()`, `encodeHeader()`, and `writeFully()` are log-format helpers; `syncDirectoryIfSupported()` is platform-specific implementation.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Locale;

final class SegmentRotator {
    private FileChannel activeChannel;
    private Path activePath;
    private final Path segmentDirectory;

    SegmentRotator(
            FileChannel activeChannel,
            Path activePath,
            Path segmentDirectory) {
        this.activeChannel = activeChannel;
        this.activePath = activePath;
        this.segmentDirectory = segmentDirectory;
    }

    void rotate(
            long currentSegmentId,
            long nextSegmentId,
            long lastSequence,
            long recordCount) throws IOException {

        if (nextSegmentId <= currentSegmentId) {
            throw new IOException("New segment ID must increase");
        }
        if (recordCount <= 0) {
            throw new IOException("Do not roll over an empty segment");
        }
        if (lastSequence == Long.MAX_VALUE) {
            throw new IOException("Sequence reached long limit");
        }

        Path sealedPath = segmentDirectory.resolve(
                String.format(Locale.ROOT, "segment-%012d.log", currentSegmentId));
        Path nextPath = segmentDirectory.resolve(
                String.format(Locale.ROOT, "segment-%012d.open", nextSegmentId));

        // IDs must be assigned under an exclusive lock; never overwrite existing segments.
        if (Files.exists(sealedPath) || Files.exists(nextPath)) {
            throw new IOException("Target segment already exists; recovery/new ID needed");
        }

        // 1. Seal the content of the current segment.
        ByteBuffer footer = encodeSeal(lastSequence, recordCount);
        writeFully(activeChannel, footer);
        activeChannel.force(true);
        activeChannel.close();

        // 2. Publish the old segment under the sealed name.
        try {
            Files.move(
                    activePath,
                    sealedPath,
                    StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Atomic segment rollover not supported", e);
        }
        syncDirectoryIfSupported(segmentDirectory);

        // 3. Create the new segment without overwriting an existing file.
        try (FileChannel next = FileChannel.open(
                nextPath,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {
            writeFully(next, encodeHeader(nextSegmentId, lastSequence + 1));
            next.force(true);
        }
        syncDirectoryIfSupported(segmentDirectory);

        // 4. If using a manifest, update the manifest atomically here.
        // Only switch the active pointer and resume appends after metadata is published.
        activePath = nextPath;
        activeChannel = FileChannel.open(
                nextPath,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
        activeChannel.position(activeChannel.size());
    }

    // These helpers depend on the record/segment format and platform.
    private static ByteBuffer encodeSeal(long lastSequence, long recordCount) {
        throw new UnsupportedOperationException("Implement per segment format");
    }

    private static ByteBuffer encodeHeader(long segmentId, long firstSequence) {
        throw new UnsupportedOperationException("Implement per segment format");
    }

    private static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        int zeroWrites = 0;
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("No progress while writing segment");
                }
                Thread.yield();
                continue;
            }
            zeroWrites = 0;
        }
    }

    private static void syncDirectoryIfSupported(Path directory)
            throws IOException {
        // Must be implemented and tested for the target filesystem/provider.
    }
}
~~~

This skeleton illustrates rollover ordering, not a production-ready class to drop straight in. The example requires the current segment to hold at least one record and checks for sequence overflow; filenames use `Locale.ROOT` to stay independent of the machine's locale. Production implementations must also handle failures after closing the old channel, move failures, new segment creation errors, and restarts occurring mid-way. If a failure happens after the old channel closes, the writer must halt and run recovery; never keep using the `SegmentRotator` object with a closed `activeChannel` or stale `activePath`. All of these steps must execute under the data store's locking protocol.

## 10. Manifests and Segment Indexes

When segment counts grow large, applications can use a manifest to avoid scanning the entire directory on every startup.

A manifest can contain:

- Lowest retained segment ID.
- Highest sealed segment ID.
- Current active segment ID.
- First and last sequences of each segment.
- Segment sizes.
- Checksums or digests.
- Replay checkpoints.
- Manifest version.

A manifest is metadata that speeds up lookups. Decide whether it is the source of truth or merely a rebuildable cache.

A safe policy typically treats verified segments as the primary data source and allows rebuilding the manifest by scanning the directory. If the manifest is corrupted or stale, the application scans segments and reconstructs it.

If the manifest is a mandatory source of truth, design a transaction/commit protocol to update segments and the manifest in order. Never write a manifest pointing to a new segment before that segment has been created and successfully forced.

You can write a new manifest to a temporary file, force it, and atomically move it to replace the old manifest. Directory metadata after the move still warrants attention per durability requirements.

For retention, if the manifest is the source of truth, publish the updated manifest excluding expired segments before deleting those files. If a crash happens after updating the manifest but before deletion, leftover files can be recognized as orphans and cleaned up later. Deleting first and updating the manifest afterward risks leaving the manifest pointing to nonexistent segments. If the manifest is only a rebuildable cache, durable checkpoints or retention metadata are still required so recovery does not reintroduce expired segments into the replay set.

## 11. Recovering from Crashes Mid-Rollover

Rollover spans multiple steps, so rules are needed for every stopping point:

| Crash Point | Possible State | Recovery Action |
| --- | --- | --- |
| While writing footer | `.open` may have an incomplete footer | Scan records; identify valid boundary, do not treat segment as sealed |
| After forcing footer, before rename | `.open` has a valid footer | Verify and resume rename or complete rollover |
| After rename, before directory sync | `.log` may be visible; entry durability depends on filesystem | Rescan directory and inspect footer |
| After rename, before creating new segment | Sealed segment exists, no active segment yet | Create next segment ID after recovery |
| While writing new segment header | New `.open` may have incomplete header | Quarantine/investigate or recreate per policy; never append blindly |
| After forcing header, before directory sync | Header sync was requested, directory entry may not be durable | Scan and verify segment names after reboot |
| After creating new segment | Both old `.log` and new `.open` exist | Verify contiguous sequences and resume |

Never rely solely on `.open` or `.log` extensions to conclude contents are valid. Readers must verify headers, records, footers, and sequences.

If multiple `.open` files are found, stop writing and run controlled recovery. Never automatically pick the file with the newest timestamp and discard the others; they may hold written records or artifacts of a failed rollover.

## 12. Scanning and Verifying Segments on Startup

Recovery should run under an exclusive lock so no other writer modifies the directory or segments during the scan.

A common sequence:

1. List segment files sorted by numeric ID.
2. Check for duplicate names and IDs.
3. Read headers and verify magic/version/segment ID.
4. Scan each record, validating length, checksum, marker, and sequence.
5. For `.log` segments, require a valid sealed footer.
6. For `.open` segments, locate the last valid record and inspect tail state.
7. Verify contiguous sequences across segments.
8. Identify which segment can continue accepting appends.
9. Rebuild the manifest if it is missing or inconsistent.
10. Open the writer only after recovery finishes.

A sealed `.log` segment missing its footer requires investigation. An `.open` segment with a truncated tail can be truncated to the last valid record if policy permits and no writer is active.

If sequences skip or duplicate, or if segment IDs collide, never skip automatically. Preserve evidence, reconcile against checkpoints/backups, and follow the defined recovery policy.

## 13. Readers Reading Across Multiple Segments

Readers should traverse segments in ascending ID order, then traverse records in sequence order. Never sort merely by file modification timestamp, because timestamps can change during copies or restores.

A reader can:

- Read sealed segments first, as their contents no longer change.
- Read the active segment up to a defined snapshot offset.
- Use a shared lock or snapshot protocol to avoid reading data actively being written.
- Validate sequences and checksums throughout replay.

If a reader runs while a writer rolls over, it may observe a segment rename from `.open` to `.log`. Readers should use a snapshot of the segment list or coordinate via locks/manifest generations so segments are neither skipped nor read twice.

A reader with an already-open channel to an old segment may continue using that file handle after a rename depending on the platform. Do not rely on this behavior as a portable contract; define reader and segment lifecycles explicitly.

## 14. Segment-Based Backups and Snapshots

Sealed segments are convenient backup units because their contents never change. Closed segments can be copied without blocking writers for long, provided retention does not delete them prematurely.

The active segment is still changing. Options include:

- Hold a shared/exclusive lock while copying.
- Record a committed offset and copy only the committed portion per format support.
- Perform a rollover to seal the active segment, then back up the sealed segment.
- Take a consistent snapshot via an application or filesystem mechanism.

A consistent backup needs metadata as well to determine ordering and replay boundaries. Do not copy only `.log` files while omitting manifests/checkpoints if restoration depends on them; conversely, if the manifest is rebuildable, document the rebuild steps.

After copying segments, verify file sizes and checksums. Periodically test restoring into a separate directory and replaying the log to prove backups are usable.

## 15. Retention and Deleting Old Segments

Retention is usually based on age or capacity:

- Keep segments for N days.
- Keep at most M GiB.
- Keep at least the K most recent segments.
- Keep all segments needed to replay from the latest checkpoint.

Never delete a segment simply because it is old. Before deleting, verify that a newer checkpoint/snapshot has been created, forced, and successfully validated. Deleting segments required for replay can prevent the store from recovering current state.

A safe retention workflow:

1. Create a new checkpoint/snapshot.
2. Force and publish the checkpoint.
3. Verify the checkpoint can be read and replayed.
4. Compute the set of obsolete segments.
5. Update the manifest or retention metadata per protocol.
6. Delete old segments under the appropriate administrative lock.
7. Sync directory metadata if durability requires it and the platform supports it.

Never delete the active segment. Never delete a segment still in use by a reader or backup job. You can use application-level reference counts or a dedicated lease/lock protocol for reading and deletion.

## 16. Compression, Encryption, and Cold Storage

Sealed segments are suitable candidates for compression or encryption since appends have ceased. Follow this workflow:

1. Read the sealed segment and verify its footer.
2. Compress or encrypt into a new temporary file.
3. Write metadata indicating codec, key version, and checksum.
4. Force the output file.
5. Atomically move to the official name.
6. Update the manifest.
7. Delete the old version only after the new version is verified and backed up per policy.

Never compress an `.open` segment directly while a writer is active. To compress the active segment, roll over first to produce a sealed segment.

When encrypting, store the nonce/IV, algorithm, and key version in the format. Key rotation must retain decryption support for older segments or provide an explicit re-encryption process.

## 17. Multiple Writers and Locking During Rollover

Rollover modifies the active segment, manifest, and filenames. Therefore, it requires the exact same locking protocol as appends.

A single writer is the simplest model:

~~~text
Caller A ----+
Caller B ----+--> Queue --> Single log writer
Caller C ----+                  |
                                 +--> append record
                                 |
                                 +--> check thresholds
                                 |
                                 +--> seal / force / rename
                                 |
                                 +--> create next segment
~~~

If multiple processes write, use an in-JVM lock and `FileLock` on a stable lock file. The critical section must enclose:

- Identifying the active segment.
- Checking rollover thresholds.
- Assigning the new segment ID.
- Assigning record sequences.
- Writing records or seal footers.
- Forcing and renaming.
- Updating the manifest/active pointer.

Never lock the segment being renamed directly. A separate lock file must preserve the same underlying file object across all rollovers.

## 18. Operational Monitoring

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `active_segment_id` | Segment currently receiving appends |
| `active_segment_bytes` | Size of the active segment |
| `active_segment_age_seconds` | Age of the active segment |
| `segments_total` | Total existing segments |
| `sealed_segments_total` | Number of sealed segments |
| `rollover_total` | Number of rollovers |
| `rollover_duration_ms` | Time to seal and create a new segment |
| `rollover_errors_total` | Number of rollover errors |
| `oldest_segment_age_seconds` | Age of the oldest segment |
| `recovery_scan_duration_ms` | Scan duration on startup |
| `recovery_truncated_bytes` | Tail bytes discarded per policy |
| `retention_deleted_segments_total` | Number of deleted segments |
| `manifest_rebuild_total` | Number of manifest rebuilds required |

Alert when:

- The active segment exceeds thresholds without rolling over.
- More than one `.open` segment exists.
- Segment IDs or sequences duplicate or skip.
- Rollover fails repeatedly.
- Directory disk space runs low.
- Retention cannot delete because readers/backups still pin segments.
- Recovery scan exceeds the allowed startup window.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using timestamps as unique IDs | Name collisions or wrong order on clock shifts | Use monotonically increasing segment IDs |
| Omitting segment headers | Hard to identify segment version and identity | Include a fixed, verified header |
| Lacking footers/seals | Cannot clearly tell closed vs. active segments | Write footer and force before renaming |
| Renaming before `force` | Sealed name may publish unsynced content | Force before publishing |
| Deleting the lock file | Processes may lock two different objects | Keep the lock file stable |
| Creating new segments with truncate | May overwrite old segment data | Use `CREATE_NEW` |
| Relying solely on manifest | Corrupted manifest breaks segment discovery | Support rebuilding from segments or manifest backups |
| Deleting segments before checkpoints | Cannot replay current state | Verify checkpoints before retention |
| Backing up active segment uncoordinated | Backup may cut off mid-record | Snapshot/lock/rollover or committed offset |
| Multiple `.open` files and picking one arbitrarily | May drop written data | Halt writes and run controlled recovery |
| Splitting a record across two segments | Reader struggles with framing | Keep each record intact inside one segment |
| Compressing the active segment | Writer and compressor contend over data | Process sealed segments only |
| Sorting by file modification timestamp | Restore/copy can alter timestamps | Sort by segment ID and sequence |

## 20. Testing Segmentation and Recovery

A test suite should include:

| Scenario | What to Verify |
| --- | --- |
| Segment reaches byte threshold | Rolls over before next record per policy |
| Segment reaches time threshold | Seals non-empty segment on schedule |
| Record larger than segment threshold | Applies large-record policy consistently |
| Rollover when log is empty | Does not create an endless chain of empty segments |
| Crash while writing footer | `.open` segment recovers cleanly |
| Crash after force, before rename | Can finish sealing after verification |
| Crash after rename, before creating new segment | Allocates next segment ID |
| Crash while writing new header | Does not append to a partially headed segment |
| Multiple `.open` files | Recovery halts and requires intervention |
| Sequences across segment boundaries | No duplicates or unexpected gaps |
| Corrupted manifest | Rebuilds from verified segments |
| Backup/restore | Accurate replay order and checkpoints |
| Retention | Never deletes segments needed for recovery |
| Compressing sealed segments | Decompressed content matches checksum |
| Two writers rolling over concurrently | Only one active segment and unique IDs |

Use fault injection at every rollover step: after footer write, after `force`, after close, after rename, after directory sync, after creating the new segment, and after forcing the header. After each simulated crash, run recovery and verify every acknowledged record can still be replayed.

Killing processes only tests process crashes. Testing power-loss durability requires an environment capable of resetting a VM or target hardware and filesystem.

## 21. General Implementation Workflow

A segmented append-only log store can operate with this workflow:

1. Create the segment directory and stable lock file.
2. Acquire the exclusive lock during initialization or recovery.
3. Scan segments, verifying headers/footers and sequences.
4. Locate the active segment or create a new segment using `CREATE_NEW`.
5. Open the active segment and locate valid EOF.
6. Encode records, enforce bounds, and assign sequences.
7. If the next record exceeds thresholds, roll over before appending.
8. Write the complete record, checksum, and commit marker.
9. Call `force` per durability policy before acknowledging callers.
10. Monitor size/time/count thresholds and repeat rollover when needed.
11. Back up sealed segments and checkpoints on schedule.
12. Retention deletes segments only after checkpoints are verified.
13. On shutdown, force pending data and close the active channel.
14. On restart, run recovery before accepting new appends.

## 22. Pre-Production Checklist

| Question | Required Outcome |
| --- | --- |
| Are segment IDs unique and increasing? | Independent of timestamps |
| Are active and sealed names clear? | `.open` and `.log` per convention |
| Do headers include version and first sequence? | Segments can be verified |
| Do footers include seal marker and last sequence? | Confirms segment is closed |
| What are the rollover thresholds? | Bytes, time, record count, or combination |
| Does each record fit within one segment? | Never split records arbitrarily |
| Does rollover `force` before renaming? | Old content is synced before sealing |
| Is atomic move used? | Tested on the target provider |
| How is directory metadata handled? | Platform-specific mechanism if durability requires |
| Is there only one active segment? | Recovery enforces this invariant |
| Can the manifest be rebuilt? | Defined data source and rebuild procedure |
| Are backups consistent? | Sealed segments or locked snapshots |
| Does retention protect checkpoints? | Never deletes data required for replay |
| Are multiple writers coordinated? | Single writer or locking protocol |
| Are crashes tested at every rollover step? | Fault injection and recovery verification in place |

Splitting an append-only log into segments establishes clear management boundaries for backups, replay, retention, and recovery. A reliable design requires stable segment IDs, verifiable headers/footers, rollover with explicit force and publication ordering, and recovery procedures for every crash point. When segments are combined with record framing, writer locking, rebuildable manifests, and verified checkpoints, the data store can grow over the long term while remaining controllable and recoverable.
