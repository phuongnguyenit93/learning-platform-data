# Determining When to Rotate Segments and Seal Old Segments

## Lesson Objectives

Append-only logs grow continuously over time. If all writes go into a single file, the file can become enormous, forcing recovery to scan large amounts of data, making backups harder to partition, and turning archiving or retention into expensive operations. Splitting the log into segments bounds file size, recovery time, and management scope.

However, switching to a new segment is not merely renaming a file or opening another one. The application must decide when to rotate, ensure no record is split in two, seal the old segment using a recoverable protocol, and publish the new segment so readers know which log chain is active.

In the DATA_PERSISTENCE_FILE_PERSISTENCE module, segment rotation must coordinate with append-only framing, in-JVM locking, inter-process `FileLock`, checksums, `force`, manifests, recovery, and backups. A segment created on disk is not necessarily active; a segment that stopped receiving writes is not necessarily sealed; and a sealed segment is not necessarily eligible for deletion.

This lesson covers:

- Why logs must be segmented and segment lifecycle states.
- Choosing thresholds by size, record count, time, and batch.
- Distinguishing target thresholds, hard limits, and maximum record size.
- Rotating segments on record and batch boundaries.
- Designing headers, footers, sequences, and predecessor metadata.
- Publishing the new segment via a `CURRENT` pointer or manifest.
- Safely sealing the old segment and defining the commit point.
- Recovering from crashes at each rotation step.
- Protecting readers, backups, archives, and retention.
- Testing rotation, crashes, and log continuity.

Java examples in this lesson use Java 11 or later.

## 1. Why Split an Append-Only Log into Segments?

A single log file has the advantage of structural simplicity. Yet once a log grows to tens or hundreds of gigabytes, several operations become difficult to manage:

- Recovery must scan a massive region of data.
- Backups may have to copy an actively written file.
- Archiving and retention are difficult to run by time intervals.
- A trailing error can prolong startup scans.
- Operational tools struggle to bound disk usage per unit.
- Moving or integrity-checking a file can affect the entire log.

Segments split the log into bounded files, each containing a contiguous range of records.

Example:

~~~text
logs/
  segment-000041.log
  segment-000042.log
  segment-000043.open
  CURRENT
  writer.lock
~~~

In this example:

- `segment-000041.log` and `segment-000042.log` are sealed.
- `segment-000043.open` is receiving new records.
- `CURRENT` identifies the active segment.
- `writer.lock` coordinates writers.

Segmentation enables per-unit backups, recovery, and retention. However, for readers to reassemble them in the right order, each segment needs an identifier, a sequence range, and a link to its predecessor.

## 2. Lifecycle of a Segment

A segment can pass through the following states:

| State | Meaning | Accepts New Records? |
|---|---|---|
| Prepared | New file created and header written, not yet published | Not yet |
| Active | `CURRENT` or manifest points to this segment | Yes |
| Sealing | Writer stopped appending data records and is writing closing metadata | No |
| Sealed | Footer/manifest verified and forced | No |
| Retired | No longer active; retained for reading/backups | No |
| Archived | Moved to long-term storage | No |
| Quarantined | Contents or metadata are not trustworthy | No |

Filenames like `.open` or `.sealed` help operators recognize state, yet filenames are not sole proof. Commit metadata, headers/footers, and the `CURRENT` pointer determine which segment is active and which are sealed.

An `.open` file might have been closed after a crash before being renamed. A `.sealed` file might have a footer with a bad checksum. Recovery must verify contents rather than trusting extensions.

## 3. Rotation Is a Commit Protocol

Rotation involves multiple changes:

1. Stop accepting new records into the old segment.
2. Ensure all acknowledged records in the old segment satisfy the durability contract.
3. Create the new segment and write its header.
4. Publish the new segment as active.
5. Write the footer for the old segment.
6. `force` and close the old segment.
7. Rename or update the manifest to reflect the sealed state.

These steps do not automatically form a single transaction. The process can stop between any two steps. Therefore, you must explicitly define the commit point and recovery rules.

In this lesson's design, atomically replacing the `CURRENT` pointer is the logical active-switch point. Before that point, the old segment remains active. After that point, the new segment is active and the old segment must not accept any more data records.

The old segment's footer can be written after the pointer switches. If the process crashes before the footer completes, recovery uses predecessor metadata in the new segment to finish sealing the old segment.

## 4. Choosing Segment Rotation Criteria

No single threshold fits every workload. Common criteria:

- Segment byte size.
- Number of written records.
- Segment age or time boundaries.
- Size of the incoming batch.
- Backup, archive, or retention requirements.
- Operational events such as format version or key rotation.
- Remaining disk space and store quota policies.

Multiple criteria can be combined. Rotation triggers when any mandatory condition meets its threshold, though priorities and evaluation timing must be defined to avoid continuously creating empty segments.

## 5. Size Thresholds: Target and Hard Limit

Distinguish two bounds:

- Target size: desired size to trigger rotation.
- Hard limit: maximum size a segment is ever permitted to reach per policy.

Example:

| Parameter | Illustrative Value | Role |
|---|---:|---|
| Target size | 256 MiB | Trigger rotation before the next record |
| Max record | 8 MiB | Reject records exceeding this limit |
| Hard segment limit | 264 MiB | Absolute ceiling accounting for the max record |

These values are illustrative only. Choose them based on scan duration, write rate, backup size, memory budget, and operational constraints.

In the policy example below, `dataBytes` includes the header and data frames, excluding the footer. Thus, the hard limit should reserve extra room for the footer and seal metadata; if the limit applies to the entire physical file, include footer overhead in the projected size calculation.

### Computing Projected Size

If the current segment has `currentBytes` and the next frame has `nextFrameBytes`, compute:

\[
projectedBytes = currentBytes + nextFrameBytes
\]

Use overflow-checked addition such as `Math.addExact`. If the segment already contains records and `projectedBytes` exceeds the target, rotate before writing the next frame.

Never split a frame across two segments. Each record must fit completely within a single segment.

### Record Larger Than Target

If a newly opened segment contains only its header and a single valid record exceeds the remaining target capacity, you may allow that record to occupy its own segment, provided it does not exceed the max record limit or hard limit. After that record, seal the segment before the next record.

Never let a record violate the hard limit merely to avoid rotation. If a frame exceeds the allowed limit, reject it before writing and return a clear error.

## 6. Record Count Threshold

A segment can be bounded by record count even when its byte size remains low.

Example:

~~~text
maxRecordsPerSegment = 1_000_000
~~~

A record-count limit is helpful when:

- Individual records are very small.
- Indexes or readers process by record count.
- You want to bound the number of entries needing verification.
- Segments have batch-based inspection or replay requirements.

Once `recordCount` reaches the threshold, rotate before the next record. Do not rotate immediately upon hitting the threshold if there is no reason to create empty files while the log is idle; wait until the next record arrives.

## 7. Time Thresholds

Some logs must be partitioned by hour, day, or month for easier backups and retention.

Example:

~~~text
logs/
  2026-12/
    segment-000001.log
    segment-000002.log
  2027-01/
    segment-000001.log
~~~

When using time as a criterion:

- Store timestamps in UTC or a clearly defined timezone rule.
- Never rely on local time without a timezone.
- Define whether rotation follows segment creation time or event time.
- Handle clock skew and system clock adjustments.
- Avoid creating new segments every minute just because a scheduler fires if the current segment has no data to close.

For elapsed time within one process, `System.nanoTime()` is suited for measuring elapsed duration because it is unaffected by clock adjustments. For calendar boundaries persisted to disk, use `Instant`/UTC and explicit calendar rules. On restart, never compare `nanoTime` values saved from a prior process run directly.

## 8. Combining Multiple Criteria

A policy might state:

~~~text
Rotate before next record when:
  current record count >= maxRecords
  OR current age >= maxAge
  OR current bytes + next frame bytes > targetBytes
  OR format/key version must change
~~~

With batches, evaluate total batch size and record count. If a batch exceeds the target, split the batch at record boundaries and rotate between sub-batches. Never split a single frame.

A reference evaluation order:

1. Reject any frame exceeding max record or hard limit.
2. If the current segment has data and hit count/time/size thresholds, rotate.
3. If the next record pushes projected size past target, rotate.
4. If even a fresh segment cannot fit the frame within hard limits, reject.
5. Write the complete frame into the active segment.

Rules must run under the writer lock so two writers do not make conflicting decisions based on stale sizes.

## 9. Rotating on Record Boundaries

Never rotate between a header and payload or between a payload and checksum. If a frame is written across multiple `FileChannel.write` calls, the writer must hold the lock across the entire frame.

Append sequence:

1. Encode frame and verify max record limit.
2. Acquire the JVM writer lock.
3. Acquire `FileLock` if multiple processes exist.
4. Read active segment state.
5. Evaluate projected size and thresholds.
6. If needed, rotate before the frame.
7. Write the entire frame.
8. Call `force` per durability policy.
9. Update runtime state.
10. Release `FileLock`, then the JVM writer lock.

With a single-writer queue, the writer thread naturally serializes these steps. With multiple processes, all processes must use the same lock file and protocol.

## 10. Rotating Between Batches

Group commit can write multiple records and call `force` once. Rotation should occur on batch boundaries or between frames within a batch.

Example:

~~~text
Batch request: R1, R2, R3, R4, R5

Current segment has room for R1, R2:
  append R1
  append R2
  force

Rotate segment

New segment:
  append R3
  append R4
  append R5
  force
~~~

If a batch must commit as a single business unit, never split the batch across two segments unless transaction metadata allows readers to verify the complete batch. If a batch is merely an I/O optimization group, you can split at record boundaries and complete futures per forced group.

Distinguish I/O batches from business transactions. Calling `force` once for multiple records does not automatically turn them into an atomic transaction.

## 11. Segment Identifiers and Naming

Segments need unique IDs independent of `mtime`. Use increasing sequences, UUIDs, or a combination of partition and sequence.

Example:

~~~text
segment-00000041.open
segment-00000042.sealed
segment-00000043.sealed
~~~

When using sequences:

- Segment sequences increase monotonically.
- Never reuse IDs after a restore or rollback.
- Define rules for handling overflow.
- Zero-padded filenames aid display sorting only; they do not replace metadata.
- Manifests explicitly record IDs and predecessors.

If UUIDs are used, separate sequence metadata is required to establish order. Never pick the newest segment by UUID name or timestamp.

## 12. Segment Header

The header identifies the segment's format and position in the log chain.

Example:

~~~text
magic=SEGM
formatVersion=1
segmentId=segment-00000043
createdAt=2026-12-09T03:00:00Z
firstSequence=900001
previousSegmentId=segment-00000042
previousDataEndOffset=268435400
previousLastSequence=900000
previousDigest=sha256:...
headerCrc32c=...
~~~

The header can contain:

- Magic and format version.
- Segment ID.
- Creation timestamp.
- First sequence.
- Previous segment ID.
- End offset of the data section in the previous segment.
- Last sequence of the previous segment.
- Digest of the verified data region in the previous segment.
- Header checksum.

Predecessor fields help recovery confirm which segment the new one continues from. `previousDataEndOffset` marks the boundary of the last record in the previous segment, excluding any seal footer that may be appended afterward.

Never let headers reference absolute paths supplied by requests. Readers must construct paths from validated segment IDs under a trusted log root.

## 13. Footer Marking a Segment as Sealed

Once an old segment no longer accepts data records, a dedicated footer can be written:

~~~text
magic=END!
segmentId=segment-00000042
recordCount=500000
firstSequence=400001
lastSequence=900000
dataEndOffset=268435400
segmentDigest=sha256:...
footerCrc32c=...
~~~

The footer lets readers and recovery verify:

- Which segment was closed.
- Number of written records.
- First and last sequences.
- End offset of data records.
- Digest of the data region.
- That the footer was neither truncated nor altered.

The footer must be written after the last data record and forced per the durability contract. Once a valid footer exists, never append another data record to that segment.

If a crash occurs mid-footer, recovery can truncate the partial footer back to the verified `dataEndOffset` and rewrite the footer. Do this only when rotation metadata proves the segment is retired and no writer is allowed to append to it.

## 14. CURRENT Pointer and Manifest

Readers need a trustworthy source to know which segment is active.

Example `CURRENT`:

~~~text
formatVersion=1
activeSegmentId=segment-00000043
firstSequence=900001
headerSha256=...
pointerCrc32c=...
~~~

`CURRENT` should be written to a temporary file in the same control directory, forced, verified, and atomically replaced. If the provider does not support atomic move, a specifically designed and tested alternative must be in place.

A manifest can list multiple segments:

| Segment ID | First sequence | Last sequence | State |
|---|---:|---:|---|
| segment-00000041 | 1 | 400000 | SEALED |
| segment-00000042 | 400001 | 900000 | SEALED |
| segment-00000043 | 900001 | — | ACTIVE |

Manifests need a version, sequence/generation, checksum, and update rules. Never update `CURRENT` and the manifest in two independent operations and assume they always stay in sync. Choose `CURRENT` as the active source while treating the manifest as rebuildable derived metadata; or publish immutable manifest generations via a single pointer.

## 15. Safe Rotation Protocol

A protocol can follow this sequence. All steps run under the JVM writer lock and exclusive `FileLock` when multiple processes exist.

1. Read and verify `CURRENT` and the active segment.
2. Verify the tail of the active segment is complete.
3. `force` the old segment so all records acknowledged under the durability policy are synced.
4. Compute `previousDataEndOffset`, `previousLastSequence`, record count, and digest.
5. Create the new segment with a unique ID; write predecessor metadata in its header.
6. `force` and verify the new segment header.
7. Write a temporary `CURRENT` pointing to the new segment, `force`, and verify.
8. Atomically replace `CURRENT`. This is the logical active-switch point.
9. From this moment on, no writer may append data records to the old segment.
10. Write the seal footer to the old segment, `force`, and close the channel.
11. Rename the old segment from `.open` to `.sealed` if naming conventions require it.
12. Update the derived manifest and release locks.

At step 8, the new segment becomes active. The old segment has already been forced and its predecessor boundary is recorded in the new header, so readers can determine the valid data region even if the footer has not yet finished writing.

### Why Prepare the New Segment Before Switching CURRENT?

If creating or forcing the new segment fails, `CURRENT` still points to the old segment. The writer can continue or report an error per policy without pointing readers at an incomplete segment.

If the process crashes after creating the new segment but before replacing `CURRENT`, the new segment is uncommitted. Recovery treats it as an orphan candidate; never pick it merely because its ID is larger.

### Why Seal the Old Segment After Switching CURRENT?

Once `CURRENT` points to the new segment, writers stop appending data to the old segment. If a crash happens before the footer completes, recovery knows the old segment is already the predecessor of the active segment and can finish writing the footer using the boundary recorded in the new header.

This is one sample protocol. If a system uses two `CURRENT` slots or manifest generations, the commit point can be the corresponding atomic slot/pointer replacement. Explicitly document a single commit point.

## 16. State Transitions During Rotation

~~~text
Before rotation:
  CURRENT -> segment-42.open
  segment-42 receives records

Prepare:
  segment-43.open created
  header records previousSegmentId=42
  force segment-43 header

Commit:
  CURRENT atomic replace -> segment-43.open

After commit:
  segment-43 receives new records
  segment-42 stops receiving data records
  append SEAL footer to segment-42
  force + close + rename to segment-42.sealed
~~~

A reader fetching `CURRENT` before commit may see segment 42 as active in its snapshot. A reader fetching `CURRENT` after commit will see segment 43 along with predecessor metadata indicating the exact data boundary of segment 42.

## 17. Crashes at Each Rotation Point

| Crash Point | Observable State | Recovery |
|---|---|---|
| Before forcing old segment | Old segment still active | Scan tail; handle incomplete record per policy |
| After forcing old segment, before creating new segment | `CURRENT` still points to old segment | Resume appending to old segment |
| While creating new segment header | New segment lacks header | Keep or quarantine candidate; old `CURRENT` stays active |
| After forcing new segment, before `CURRENT` | New segment is valid but uncommitted | Do not activate automatically; old `CURRENT` stays active |
| While writing temp `CURRENT` | Temp pointer may lack bytes | Ignore temp; use prior valid `CURRENT` |
| After atomic replace of `CURRENT` | New segment is logically active | Verify pointer and header; finish sealing old segment |
| While writing old footer | Old segment has partial footer | Truncate back to `previousDataEndOffset` then rewrite footer |
| After forcing footer, before close | Footer may be valid, channel unclosed | Verify and close during recovery |
| After close, before rename | Old file still has `.open` suffix | Verify footer then rename |
| After rename, before updating manifest | Old segment `.sealed`, manifest stale | Rebuild/update manifest from `CURRENT` and metadata |
| During cleanup | Old segment may still exist or be archived | Never delete segments referenced by snapshots/readers/backups |

Process crashes and power losses can leave different filesystem states due to caches and directory metadata. `force(true)` on a file does not automatically guarantee directory entries are durable on every provider. Test durability on your target OS and filesystem.

## 18. Recovery After Rotation

Recovery must run before new writers and before cleanup. A reference sequence:

1. Acquire the JVM writer lock and exclusive `FileLock`.
2. Read, parse, and verify `CURRENT`.
3. Verify the active segment's header.
4. Read the predecessor ID and boundary from the active header.
5. Verify the predecessor segment up to `previousDataEndOffset`.
6. If the predecessor lacks a footer, verify records within the boundary and write the footer.
7. If the footer is already valid, ensure the old segment no longer receives data records.
8. Rename `.open` to `.sealed` if needed.
9. Scan the active segment and recover any incomplete tail per framing policy.
10. Classify segments not referenced by `CURRENT` or the manifest.
11. Update derived metadata.
12. Permit further appends only after recovery finishes.

Never choose the highest-numbered segment as active. A new segment may have been created and forced before `CURRENT` was committed.

## 19. Classifying Orphan Segments

A segment not referenced by `CURRENT` may be:

- A partially created candidate.
- A complete new segment that never committed.
- An old sealed segment waiting for a manifest update.
- A segment retained for rollback or backup.
- A leftover segment from a migration.
- Data of unknown origin.

Reconcile against the predecessor chain, manifest, rotation journal, and footers. Never delete a segment merely because it is not active.

| Situation | Handling |
|---|---|
| Missing or invalid header | Quarantine or delete per policy after investigation |
| Valid new segment while `CURRENT` still points to old segment | Uncommitted candidate; hold or clean up after grace period |
| Old segment has valid footer but `.open` suffix | Complete the rename |
| Predecessor segment lacks footer but new `CURRENT` references it | Verify boundary and finish sealing |
| Segment outside the chain or manifest | Orphan; preserve for investigation or clean up per retention |
| Segment checksum mismatch | Quarantine; never splice into the chain automatically |

## 20. Java: Policy Deciding When to Rotate

The example below illustrates a policy based on size, record count, and segment age. `SegmentState` and `SegmentPolicy` are application-defined data classes; `dataBytes` includes the header but excludes the footer.

~~~java
import java.time.Duration;
import java.time.Instant;

final class SegmentPolicy {
    final long targetBytes;
    final long hardLimitBytes;
    final int maxRecordBytes;
    final long maxRecords;
    final Duration maxAge;

    SegmentPolicy(
            long targetBytes,
            long hardLimitBytes,
            int maxRecordBytes,
            long maxRecords,
            Duration maxAge) {
        this.targetBytes = targetBytes;
        this.hardLimitBytes = hardLimitBytes;
        this.maxRecordBytes = maxRecordBytes;
        this.maxRecords = maxRecords;
        this.maxAge = maxAge;
    }
}

final class SegmentState {
    final long dataBytes;
    final long recordCount;
    final Instant createdAt;

    SegmentState(long dataBytes, long recordCount, Instant createdAt) {
        this.dataBytes = dataBytes;
        this.recordCount = recordCount;
        this.createdAt = createdAt;
    }
}

static boolean shouldRotate(
        SegmentState current,
        int nextFrameBytes,
        Instant now,
        SegmentPolicy policy) {

    if (nextFrameBytes < 0
            || nextFrameBytes > policy.maxRecordBytes) {
        throw new IllegalArgumentException("Frame exceeds limit");
    }

    long projected = Math.addExact(
        current.dataBytes,
        (long) nextFrameBytes
    );

    if (projected > policy.hardLimitBytes) {
        if (current.recordCount == 0) {
            throw new IllegalArgumentException(
                "A single record cannot fit within segment hard limit"
            );
        }
        return true;
    }

    if (current.recordCount == 0) {
        return false;
    }

    boolean sizeLimit = projected > policy.targetBytes;
    boolean countLimit = current.recordCount >= policy.maxRecords;
    boolean timeLimit = !now.isBefore(current.createdAt.plus(policy.maxAge));

    return sizeLimit || countLimit || timeLimit;
}
~~~

This policy does not rotate an empty segment merely because it aged out. On an empty segment, the first record is written as long as it fits within the hard limit; afterward, size/count/time checks apply before the next record.

In real applications, if `shouldRotate` returns `true`, the caller must execute rotation under the same writer lock before writing the frame. After rotation, recompute projected size on the new segment. If a frame exceeds the hard limit even when the new segment only has its header, reject the frame before writing.

If using UTC calendar date boundaries instead of elapsed age, replace `maxAge` with partition-date evaluation logic. Never use local timestamps without a timezone.

## 21. Java: Coordinator-Level Rotation Sequence

Format-specific I/O operations should be extracted into helpers. The snippet below shows the sequence and commit point; helpers must be implemented using `FileChannel`, checksums, `force(true)`, and atomic move on the target provider.

~~~java
void rotateActiveSegment() throws IOException {
    // Caller already holds JVM writer lock and exclusive FileLock.

    SegmentMetadata old = loadAndVerifyCurrentSegment();

    old.channel().force(true);
    long previousDataEndOffset = old.channel().size();
    long previousLastSequence = old.lastSequence();
    byte[] previousDigest = digestDataRegion(
        old.channel(),
        previousDataEndOffset
    );

    SegmentMetadata next = createPreparedSegment(
        nextSegmentId(),
        old.segmentId(),
        previousDataEndOffset,
        previousLastSequence,
        previousDigest,
        Math.addExact(previousLastSequence, 1)
    );

    next.channel().force(true);
    verifySegmentHeader(next);

    Path currentTemp = writeForcedCurrentTemp(next);
    verifyCurrentTemp(currentTemp, next);

    // Commit point: from here onward, the new segment is active.
    atomicReplaceCurrent(currentTemp);

    // Do not append data records to old after this point.
    old.channel().position(previousDataEndOffset);
    appendSealFooter(old, previousDataEndOffset, previousLastSequence);
    old.channel().force(true);
    old.channel().close();

    renameToSealed(old);
    updateDerivedManifest(next);
}
~~~

Helpers in this example must adhere to these requirements:

- `loadAndVerifyCurrentSegment` verifies the pointer, header, and tail.
- `digestDataRegion` hashes only the verified data region, excluding the footer.
- `createPreparedSegment` generates a unique name and a header with predecessor metadata.
- `writeForcedCurrentTemp` creates the temp file inside the same control directory.
- `atomicReplaceCurrent` uses atomic move and throws an error if the provider does not support it.
- `appendSealFooter` writes the footer after `previousDataEndOffset`.
- `updateDerivedManifest` must never become a second active source conflicting with `CURRENT`.

The snippet assumes sequence has not overflowed. In practice, use `Math.addExact(previousLastSequence, 1)` and handle overflow via an error or format migration. If `atomicReplaceCurrent` fails, the old segment remains active; the new segment is an uncommitted candidate. Never write the seal footer to the old segment before confirming the new pointer was published.

## 22. Closing a Channel Does Not Replace force

`FileChannel.close()` releases resources and closes the channel. It does not replace the need for `force(true)` if the application requires data synchronization before closing.

For the old segment:

1. Stop accepting new records.
2. `force` the last data record.
3. Write the seal footer.
4. `force` the footer.
5. Close the channel.
6. Rename or update sealed metadata.

If the footer was written without forcing, a crash could leave the footer lost or incomplete. Recovery must rely on the boundary recorded in the new segment to verify and recreate the footer.

## 23. Readers Traversing the Segment Chain

A reader can start by reading `CURRENT` once, then walking the predecessor chain backward from the active segment to older segments.

~~~text
CURRENT
   |
   v
segment-43 (active)
   |
   +--> previous = segment-42
                 |
                 +--> previous = segment-41
~~~

To avoid reading a mid-flight inconsistent state:

- The reader captures a snapshot of `CURRENT`.
- Reads the active header and predecessor metadata.
- Uses `previousDataEndOffset` to bound the data section of the preceding segment.
- For the active segment, can snapshot the size at read start time.
- If a consistent snapshot across multiple segments is required, use immutable manifest generations or reader leases.
- Never depend on `mtime` for ordering.

If a reader is still using an old segment, cleanup must not delete it until the reader finishes or its lease expires per protocol.

## 24. Concurrent Readers and Writers

Once `CURRENT` switches to the new segment, the old segment stops receiving data records, though its footer might still be writing. Readers need to know the data boundary independently of the footer.

`previousDataEndOffset` in the new segment's header lets readers read strictly the data region of the previous segment. The footer can additionally be read to confirm the sealed state without altering the record range.

For the active segment, readers can read up to the snapshotted size and process only complete frames. If EOF occurs mid-last-frame, wait for the next read or treat it as an incomplete tail per API. Readers never truncate; only an exclusive recovery writer may repair tails.

## 25. Retention and Deleting Old Segments

Rotation creates new segments; retention decides when old segments are deleted. These two policies must not be conflated.

Before deleting a segment, verify:

- The segment is sealed and its checksum is valid.
- No `CURRENT` or manifest snapshot references it.
- No active reader leases remain.
- It is not part of an ongoing backup.
- It is outside the rollback window.
- A newer checkpoint or snapshot suffices to recover retained data.
- Time/capacity retention policies permit deletion.

If the segment chain relies on predecessor IDs, deleting an old segment requires a new anchor/checkpoint or manifest so the remaining chain does not break under reader rules. Never delete a segment merely because it is not active.

## 26. Backups and Archiving

Sealed segments are ideal units for backups and archiving because their contents no longer change. Reference workflow:

1. Verify the footer and digest.
2. Copy the sealed segment.
3. Verify the size and checksum of the backup copy.
4. Write a backup manifest containing segment IDs, sequence ranges, and digests.
5. Mark the backup complete only after backup metadata is published.
6. Periodically test restoring into a separate root.

Never copy an active segment as if it were immutable. If backing up an active segment is required, use a snapshot/lock or a mechanism that establishes a snapshot offset and handles tails.

## 27. Multiple Processes and Lock Ordering During Rotation

Rotation modifies both segment files and `CURRENT`, so it must use the exact same locking protocol as appends:

1. Acquire the shared JVM lock for the log path.
2. Acquire the exclusive `FileLock` on the stable lock file.
3. Read `CURRENT` and segment state after locking.
4. Evaluate thresholds and perform rotation.
5. Write the record into the new active segment if applicable.
6. `force` per durability contract.
7. Release `FileLock`, then the JVM lock.

Never acquire `FileLock` and then call a helper waiting for the JVM lock if the append path does the reverse. Two lock layers in opposite orders can deadlock.

All processes must use the same canonicalized lock path. Never delete the lock file while processes may hold locks. On network filesystems, verify `FileLock` semantics before relying on it for coordination.

## 28. When Rotation Fails

Certain failures require explicit handling:

| Failure | State | Action |
|---|---|---|
| Disk full creating new segment | `CURRENT` remains unchanged | Keep old segment active; report error and apply backpressure |
| Failed to `force` new header | Candidate is untrustworthy | Do not publish `CURRENT` |
| Atomic move of `CURRENT` fails | Old segment remains active | Retain candidate for recovery/quarantine |
| Failed to `force` old footer after commit | New segment is active | Block appends if recovery is needed; retain old segment and repair later |
| Rename `.open` to `.sealed` fails | Footer may already be valid | Recovery verifies and completes rename |
| Derived manifest update fails | `CURRENT` already committed | Rebuild manifest from chain/pointer |
| Old segment checksum invalid | Insufficient proof to seal | Halt and quarantine; do not delete |
| Lost `FileLock` or I/O error | Operation state may be indeterminate | Halt writes until recovery runs |

Once `CURRENT` has committed to the new segment, never revert to appending to the old segment just because sealing its footer failed. The new segment remains active per the commit point. Preserve old data and complete recovery.

## 29. Observing and Measuring Rotation

Useful metrics:

- Counts of active, sealed, orphan, and quarantined segments.
- Average, maximum, and percentile segment sizes.
- Record count per segment.
- Segment age at rotation.
- Rotation reason: size, count, time, format, or manual.
- Time to prepare the new segment.
- `force` duration for data, headers, and footers.
- Time to publish `CURRENT`.
- Count of footer completions during recovery.
- Count of orphan candidates.
- Retention/archive storage volume.
- Duration readers hold old segments.
- Rotation failures and disk-full errors.

Operational logs should record segment ID, previous ID, sequence range, operation ID, reason, and commit point. Do not log sensitive payloads.

## 30. Testing Rotation

| Test Group | Scenario | Expected Outcome |
|---|---|---|
| Size threshold | Next record exceeds target | Rotates before the record |
| Hard limit | Frame exceeds max record | Rejected prior to write |
| Empty segment | First record exceeds target but within hard limit | Written intact; never split |
| Record count | Hits `maxRecords` | Rotates before next record |
| Time threshold | Segment ages out | Rotates on a record boundary |
| Batch | Batch exceeds target | Splits at record boundaries or rotates before batch |
| Sequence | New segment begins | First sequence continues from old last sequence |
| Predecessor | New segment header | Points to exact previous ID, offset, and digest |
| `CURRENT` | Atomic replace succeeds | Readers see new segment active |
| Orphan candidate | Crash before `CURRENT` replace | New segment is not automatically selected |
| Seal footer | Crash mid-footer | Recovery rewrites from verified boundary |
| Rename | Crash after footer force | Recovery finishes rename |
| Manifest | Crash after `CURRENT` before manifest | Manifest is rebuilt |
| Reader snapshot | Reader reading old segment | Cleanup does not delete prematurely |
| Retention | Segment still in backup/rollback | Not deleted |
| Multi-process | Two processes append and rotate | Only one rotation commits at a time |
| Disk full | New segment creation fails | Old `CURRENT` remains unchanged |
| Restore | Restore multiple segments | Chain, sequences, and digests are valid |

Beyond unit tests, run multi-process integration tests on the target filesystem. Use fault injection to terminate the process after each rotation step and restart recovery.

## 31. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rotating mid-frame after partial write | Record splits across two segments | Rotate only at frame boundaries |
| Relying on `mtime` to pick active segment | Picks uncommitted candidates by mistake | Use `CURRENT`/manifest |
| Switching `CURRENT` before forcing new header | Readers point to a segment missing a header | Force and verify candidate first |
| Sealing old segment without recovery path | Crash can leave `CURRENT` pointing to a closed segment with unclear next steps | Record predecessor boundary and recovery protocol |
| Deleting old segment immediately on rotation | Breaks active readers or backups | Use leases, snapshots, and retention |
| Treating manifest and `CURRENT` both as truth | Two metadata files can diverge | Pick one commit pointer; keep the other derived or generation-based |
| Rotating by time using local clock without timezone | Inconsistent boundaries | Use UTC and explicit rules |
| Treating target as hard limit | Valid large records get rejected unnecessarily | Separate target, max record, and hard limit |
| Closing channel without `force` | Data/footer may not be durable | `force` per durability contract before closing |
| Scanning entire log on every rotation | Rotation grows slower over time | Use checkpoints, segment digests, and indexes |
| Treating `.sealed` as sole proof | File may be corrupted or half-renamed | Verify footer and digest |

## 32. Implementation Process

When implementing segment rotation:

1. Define recovery time, backup window, and retention targets.
2. Choose target size, hard limit, max record, max record count, and time policy.
3. Define segment IDs, headers, data frames, and seal footers.
4. Define sequence ranges and predecessor metadata.
5. Pick `CURRENT` pointer or manifest generation as the single active source.
6. Implement threshold policy checked before each record/batch.
7. Execute rotation under the same writer lock and `FileLock` as appends.
8. `force` and verify the new segment before publishing `CURRENT`.
9. Establish atomic replace of `CURRENT` as the commit point.
10. Seal, `force`, close, and rename the old segment after commit.
11. Build recovery for every crash point.
12. Protect reader snapshots, backups, and retention.
13. Measure `force` duration, rotation latency, and segment sizes.
14. Test disk full, multi-process, crash, restore, and cleanup scenarios.

## Design Checklist

Before deploying segment rotation to production, confirm:

- Is there a clear operational reason for segmenting the log?
- Are target size and hard limit distinguished?
- Is max record smaller than the allowed segment limit?
- Does rotation happen on record/batch boundaries?
- Are segment IDs and sequences stable and never reused?
- Do headers contain version, first sequence, and predecessor metadata?
- Do footers contain record count, last sequence, data end offset, and digest?
- Is `CURRENT` the sole authority deciding the active segment?
- Is the new segment header forced before publishing `CURRENT`?
- Is the rotation commit point explicitly defined?
- Does recovery handle crashes before/after `CURRENT` and mid-footer?
- Is the old segment forced before switching active?
- Do readers have snapshot boundaries or leases?
- Does retention preserve segments referenced by backups or readers?
- Are multi-process, disk-full, and chain-restore tests in place?

## Conclusion

Segment rotation bounds log size, shortens recovery, and partitions backups/retention. Rotation timing should be driven by projected size of the next frame, record count, segment age, or time boundaries. Every decision must happen on record boundaries and under the same locking protocol as appends.

Sealing an old segment requires a protocol with an explicit commit point. Prepare and force the new segment first, publish `CURRENT` via atomic replacement, then seal, force, and close the old segment. The new segment's header stores the predecessor boundary so recovery can finish writing the footer if a crash occurs after `CURRENT` switches.

Never rely on filenames, `mtime`, or the mere existence of a new segment to infer active status. Verify pointers, headers, footers, sequences, and digests; retain old segments for readers/backups/rollbacks; and delete only when retention proves no references remain. Combining threshold policies, manifests, recovery, and fault-injection tests keeps an append-only log chain consistent across many segment rotations.
