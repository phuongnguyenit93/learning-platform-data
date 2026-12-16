# Choosing a Consistent Point to Create a Snapshot

A snapshot stores data state at a logical point in time so an application can start up quickly, read stable data, or merge changes without rebuilding the entire history. However, a snapshot is only useful when every part of it reflects the exact same point in history. If one part of the data is captured before a new write and another part is captured after that write, the snapshot may contain a state that never existed in the system.

Therefore, the critical question is not just when to run the snapshot task, but how to lock in a consistent point `S`. For an append-only log, `S` is typically the last committed sequence along with the offset immediately after its corresponding frame. The snapshot must include every committed change up to `S` and exclude any changes after `S`. At startup, the application loads the snapshot and replays the log from `S+1`.

There are several ways to capture a consistent snapshot: pausing the writer to lock in state, placing a barrier in a single-writer queue, using copy-on-write/MVCC to hold an immutable version, or using generation-based checkpoints/manifests. The right choice depends on data size, acceptable latency, write rate, and durability requirements.

## What Does a Consistent Snapshot Mean?

A consistent snapshot is a capture of the data store's state at a single logical point. If a transaction updates multiple fields or multiple files, the snapshot must reflect either the entire transaction or none of it. It must not capture half before commit and half after commit.

For example, an order consists of order status and total amount:

~~~text
State before:
  order.status = PENDING
  order.total  = 100

Transaction T:
  order.status = PAID
  order.total  = 100
~~~

If the snapshot reads `status` before `T` commits, but reads `total` after another update, it may store a combination that does not correspond to any committed state. This is an inconsistent snapshot.

With a sequential log, a consistent snapshot at sequence `S` can be defined as:

- All committed events with sequence less than or equal to `S` are applied.
- No event with sequence greater than `S` is applied.
- The checkpoint records sequence `S` and the exact byte position after frame `S`.
- Indexes, tombstones, versions, and related metadata all reflect that same log prefix.

~~~text
records.log
  seq 100  CREATE A
  seq 101  UPDATE B
  seq 102  UPDATE A
  seq 103  DELETE C
  seq 104  CREATE D
  seq 105  UPDATE B
              |
              +---- checkpoint S = 103

snapshot S contains state after seq 103
startup replays from seq 104, 105, ...
~~~

A snapshot does not necessarily have to be created at the exact moment event `S` finishes writing. It can be created later, provided the application can reproduce the exact state at `S` without mixing events after `S` into the capture.

## Distinguishing Snapshot Execution Time and Consistency Point

A snapshot task may take several seconds or minutes. Meanwhile, the writer may continue receiving requests. Therefore, distinguish:

- **Trigger time:** when the scheduler decides to start a snapshot.
- **Capture point:** the logical point `S` that the snapshot represents.
- **Copy interval:** the window during which data is read and written to the new snapshot.
- **Publish time:** when the new snapshot is published for startup use.

These four times can differ. For instance, the scheduler starts at 10:00:00, a barrier fixes `S=500,000` at 10:00:01, the snapshot finishes writing at 10:00:08, and the manifest is published at 10:00:09. The snapshot still represents the state at `S`, even though it is published later.

Do not use wall-clock timestamps as the sole consistency point. Timestamps can collide, system clocks can jump, and timestamp order does not necessarily match commit order. Use sequences, log offsets, transaction IDs, or writer-issued generations.

## Fixing Point S with a Single Writer and a Barrier

If a single writer thread owns the log, an understandable approach is to place a barrier into the same write queue. Every request ahead of the barrier completes before the writer fixes `S`; every request behind the barrier belongs to the log segment after `S`.

~~~text
Write queue:
  [event A] [event B] [BARRIER] [event C] [event D]
       |         |        |          |        |
       v         v        v          v        v
  append A   append B  capture S  append C  append D
                       snapshot S
~~~

Procedure:

1. Enqueue the barrier in FIFO order.
2. The writer processes and commits all requests ahead of the barrier.
3. The writer records the last committed sequence as `S` and the offset after frame `S`.
4. The writer creates an immutable view or copy of the index state at `S`.
5. The writer resumes processing requests behind the barrier.
6. A snapshot worker writes the captured view to a temporary file, verifies it, and publishes it.

The advantage is a clear point `S` and potentially very short write pauses if only references or an immutable view need to be copied. If copying the entire map happens inside the writer thread, the barrier can add noticeable latency. Therefore, it is usually better to lock in a fast snapshot view and serialize it on a separate worker.

A barrier is only meaningful if all writers go through the same queue. If another thread writes directly to the channel, it can append while the snapshot fixes `S` and break ordering.

### Barrier Pseudocode Example

~~~java
sealed interface WriterCommand permits AppendCommand, SnapshotBarrier {}

record AppendCommand(LogEvent event,
                     CompletableFuture<WriteReceipt> result)
        implements WriterCommand {}

record SnapshotBarrier(
    CompletableFuture<SnapshotView> result
) implements WriterCommand {}

record SnapshotView(
    long sequence,
    long endOffset,
    ImmutableIndex state
) {}
~~~

The writer processes commands sequentially:

~~~text
while command = queue.take():
    if command is AppendCommand:
        append and force according to commit policy
        update in-memory index
        complete request

    if command is SnapshotBarrier:
        S = lastCommittedSequence
        O = endOffsetAfterLastCommittedFrame
        view = immutableViewOfIndexAt(S)
        complete barrier with (S, O, view)
~~~

The snapshot worker receives `SnapshotView` and writes the snapshot without keeping the writer paused. If `ImmutableIndex` is merely a wrapper around a mutable map that keeps changing, it is not a true snapshot. The view must be immutable or use copy-on-write/versioning so values at `S` do not change.

## Pausing Writers During Capture

The simplest approach is to stop all writers, capture the state, copy the data, and then reopen writes. This is often called a stop-the-world snapshot or pause-the-writer snapshot.

~~~text
RUNNING
   |
   v
STOP accepting writes
   |
   v
WAIT for in-flight writes to finish
   |
   v
CAPTURE sequence, offset and state
   |
   v
WRITE snapshot
   |
   v
RESUME writers
~~~

Advantages:

- Easy to explain and implement.
- No need to retain multiple data versions in RAM.
- Usable for small stores, low-write workloads, or administrative tools.
- Easy to ensure all related indexes and files share one state if every writer is properly stopped.

Disadvantages:

- Write downtime grows with copy and force duration.
- Large snapshots can cause long pauses.
- Requests arriving during the pause must wait or be rejected.
- Forgetting to stop a secondary write path can still leave an inconsistent snapshot.

Do not merely lock the log file and then read the in-memory index. If the index is updated via another path, stop or capture both simultaneously. Point `S` must cover all data constituting the state.

## Copy-on-Write and MVCC

If the application needs to keep writing while a snapshot runs, copy-on-write or multi-version concurrency control (MVCC) can be used. The idea is that the snapshot holds an immutable version at `S`, while writers create new versions for changes after `S`.

With copy-on-write:

- The snapshot holds references to current pages/nodes.
- When a writer modifies a page referenced by the snapshot, the writer creates a new page copy instead of mutating in place.
- The snapshot worker reads the immutable older pages.
- Once the snapshot finishes and no readers reference them, the old pages can be freed.

With MVCC:

- Each data version has a sequence or commit timestamp.
- The snapshot reads the latest version whose commit sequence does not exceed `S`.
- The writer can commit versions newer than `S` without altering snapshot read results.
- The garbage collector only deletes old versions once no snapshot/reader needs them.

~~~text
                    Snapshot reader at S=500
                             |
                             v
Page P version 500 ---------+
       |
       | writer updates after S
       v
Page P version 501 (new copy) ----> active state

Snapshot continues reading version 500.
Normal readers may see version 501.
~~~

Copy-on-write/MVCC reduces write pauses, at the cost of increased version and memory management complexity. If a snapshot runs for a long time, old versions must be retained longer, increasing RAM or disk consumption. Track the oldest active snapshot, the number of copy-on-write pages, and the volume of versions awaiting reclamation.

## Capturing Multiple Files at a Single Point

A data store may consist of:

- Append-only log.
- Hash/sorted index.
- Metadata or manifest file.
- Snapshot payload.
- Tombstones or auxiliary journals.

If each file is captured independently without a shared protocol, the files may represent different sequences. For example, the index is captured at `S=1000` while the log copy reaches `S=1050`; if the checkpoint mistakenly records 1050, startup may skip 50 events not yet in the index.

A shared coordination point is needed:

1. Fix `S` and related offsets/generations.
2. Create consistent views of all structures at `S`.
3. Write the snapshot files into a new generation.
4. Force and verify each file.
5. Publish a single manifest referencing the entire generation.
6. Only after publishing the manifest is the snapshot set considered active.

The manifest is the logical publication point for multiple files. Readers do not search for the newest file by name or timestamp; readers read the manifest and open the exact designated generation.

## Durability Ordering When Creating a Snapshot

A new snapshot should only be published after its contents are complete and verified. General sequence:

~~~text
1. Fix S and immutable view
2. Write snapshot-42.tmp
3. force(snapshot-42.tmp)
4. Read back / verify header, checksum, and checkpoint
5. Rename to snapshot-42.bin
6. Write manifest.tmp pointing to snapshot-42
7. force(manifest.tmp)
8. Publish manifest atomically
9. Sync directory metadata if platform and contract require
10. Clean up old generations once confirmed unreferenced
~~~

`FileChannel.force(true)` requests synchronization of file content and metadata. It does not automatically sync directory metadata after a rename. Directory entry durability after power loss depends on the OS, filesystem, and platform-specific capabilities; Java NIO does not provide a portable way to force directories across all providers.

An atomic move protects the rename within the scope supported by the filesystem. It does not replace forcing snapshot contents, does not create cross-file transactions, and does not guarantee durable directory metadata across every power-loss scenario.

## Choosing Snapshot Timing by Load and Thresholds

Snapshots can be triggered based on:

- Number of events since the latest checkpoint.
- New log bytes written.
- Elapsed time since the previous snapshot.
- Index size or entry count.
- Ratio of log suffix to snapshot size.
- Low-traffic windows or maintenance schedules.

For example, a system may take a snapshot after 100,000 new events or 256 MiB of log since the checkpoint. If the log grows quickly, the byte threshold may trigger before the time threshold; if writes are sparse, a periodic schedule bounds snapshot age.

Do not start a new snapshot simply because a timer fired if the previous snapshot is still in progress. A checkpoint coordinator should ensure only one snapshot generation is being built for the same store, or explicitly manage concurrent generations.

If the previous snapshot takes longer than the interval, you can:

- Skip the new trigger and record that a checkpoint is already running.
- Schedule the next snapshot after the current generation publishes.
- Capture a new `S` after the previous snapshot completes.

Do not queue snapshot tasks unboundedly, because they may hold onto old views simultaneously and exhaust memory.

## Snapshotting While Writers Are Active: Java Example

The example below illustrates a barrier in a single-writer queue. The writer processes appends and barriers in FIFO order. The barrier returns an immutable snapshot view with fixed sequence and offset; another worker can serialize the view afterward.

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.LinkedBlockingQueue;
import java.io.IOException;

sealed interface Command permits Append, Capture {}

record Append(LogEvent event,
              CompletableFuture<WriteReceipt> result) implements Command {}

record Capture(CompletableFuture<SnapshotView> result) implements Command {}

record SnapshotView(long sequence,
                    long endOffset,
                    ImmutableIndex state) {}

final class SnapshotCoordinator {
    private final BlockingQueue<Command> queue = new LinkedBlockingQueue<>();
    private long lastCommittedSequence;
    private long endOffset;
    private MutableIndex currentIndex;

    void runWriter() throws IOException, InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            Command command = queue.take();
            if (command instanceof Append append) {
                try {
                    WriteReceipt receipt = appendAndCommit(append.event());
                    currentIndex.apply(append.event());
                    lastCommittedSequence = receipt.sequence();
                    endOffset = receipt.endOffset();
                    append.result().complete(receipt);
                } catch (IOException | RuntimeException e) {
                    append.result().completeExceptionally(e);
                    throw e;
                }
            } else if (command instanceof Capture capture) {
                SnapshotView view = new SnapshotView(
                    lastCommittedSequence,
                    endOffset,
                    currentIndex.immutableSnapshot()
                );
                capture.result().complete(view);
            }
        }
    }

    CompletableFuture<SnapshotView> captureAtCurrentCommit() {
        CompletableFuture<SnapshotView> result = new CompletableFuture<>();
        queue.add(new Capture(result));
        return result;
    }
}
~~~

This is an illustrative skeleton; `appendAndCommit`, `MutableIndex`, and `ImmutableIndex` are storage engine components. In a real implementation:

- The queue must be bounded with a backpressure policy.
- All writes must go through the same writer.
- `appendAndCommit` only returns after meeting the chosen commit policy.
- `immutableSnapshot()` must produce an immutable copy or a true MVCC view.
- If copying the entire index on the writer thread takes too long, consider persistent data structures or copy-on-write.
- The writer must handle errors and shutdown so every future is completed.

`LinkedBlockingQueue` in the example leaves capacity unbounded solely to clarify control flow. Production systems should use a bounded queue, such as `ArrayBlockingQueue`, or pass a capacity to the `LinkedBlockingQueue` constructor. The capture command is ordered at enqueue time; if the barrier must also close admission to clearly separate before/after request groups, protect both submission and barrier enqueueing with the same admission gate.

## Java Example: Writing Snapshot Generation and Manifest

Once an immutable `SnapshotView` is obtained, the snapshot worker can write a new generation. The following example only illustrates the sequence of writing a temporary snapshot file and publishing a small manifest; a real format needs headers, checksums, store ID, and checkpoints.

~~~java
static void publishSnapshot(
        Path directory,
        long generation,
        SnapshotView view,
        byte[] encodedSnapshot) throws IOException {

    Path snapshotTemp = Files.createTempFile(
        directory, ".snapshot-", ".tmp");
    Path snapshotFinal = directory.resolve(
        "snapshot-" + generation + ".bin");
    boolean snapshotPublished = false;

    try {
        try (FileChannel channel = FileChannel.open(
                snapshotTemp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(encodedSnapshot);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        verifySnapshot(snapshotTemp, view.sequence(), view.endOffset());
        Files.move(snapshotTemp, snapshotFinal,
            StandardCopyOption.ATOMIC_MOVE);
        snapshotPublished = true;
    } finally {
        if (!snapshotPublished) {
            Files.deleteIfExists(snapshotTemp);
        }
    }

    byte[] manifest = encodeManifest(
        generation, view.sequence(), view.endOffset());
    writeManifestAtomically(directory.resolve("snapshot.manifest"), manifest);
}
~~~

The manifest should be published after the snapshot generation. The generation must be a new, unique ID that is never reused; do not overwrite a snapshot generation still referenced by a manifest or reader. If a crash happens before manifest publication, the new generation is an orphan; the old manifest still points to the old snapshot. If a crash happens after publication, startup reads the manifest and verifies the referenced generation. Because this is a method fragment, imports and implementations of `verifySnapshot`, `encodeManifest`, and `writeManifestAtomically` are omitted; those functions must verify checkpoints/checksums and use the same temp, force, and publish flow.

Do not delete the old snapshot immediately after writing a new generation. Keep at least the generation referenced by the manifest and a fallback generation per retention policy. When deletion is needed, verify the active manifest and ensure all readers have closed the old generation.

## Consistent Snapshots with Log Segments and Compaction

When a log is divided into segments, a checkpoint is not just an offset. It requires a segment ID/generation and an offset within that segment, or a global sequence capable of locating the segment. The snapshot must identify the exact last applied segment.

Compaction typically removes old segments after a new snapshot already contains the corresponding state. Safe order:

1. Fix `S` at a frame/segment boundary.
2. Create a snapshot representing all events up to `S`.
3. Force and verify the snapshot.
4. Publish the manifest referencing the snapshot and checkpoint `S`.
5. Check backup/retention per policy.
6. Delete segments older than `S` that are no longer referenced by any snapshot or reader.

If segments are deleted before the new snapshot and manifest are published, a crash can lose both the source data needed for rebuilding and the incomplete snapshot. This is a severe ordering bug.

If readers are reading old segments, a pin/reference count or lease mechanism is needed so the compactor does not delete segments while readers remain. Across separate processes, an in-RAM reference count in one JVM is insufficient; use an inter-process lease protocol or only delete once all processes have acknowledged the new generation.

## Crash Recovery by Point of Failure

| Crash Point | Possible Remaining State | Startup Action |
|---|---|---|
| Before fixing `S` | Only old log and old snapshot | Use old snapshot and replay log |
| After fixing `S`, before writing temp | No new snapshot | Use old snapshot; recreate if needed |
| While writing snapshot temp | Incomplete temp file | Ignore or quarantine temp; keep old active snapshot |
| After forcing temp, before publishing generation | Complete temp file but unreferenced | Verify and clean up or resume publish per journal |
| After publishing generation, before manifest | New generation not yet active | Old manifest remains the authoritative pointer |
| While writing manifest temp | Incomplete manifest temp | Use old active manifest |
| After manifest publish | New generation selected | Verify snapshot and replay suffix |
| After manifest, before segment cleanup | New snapshot active and old segments remain | Clean up later per retention |
| During segment cleanup | Partial old segments may remain | Reconcile manifest and inventory; do not delete referenced segments |

Startup should not pick the snapshot with the highest generation number solely based on filename. The manifest or commit journal determines which generation has been published.

If the manifest is corrupted, inspect retained snapshot generations, verify checksums/checkpoints, and reconcile with logs/backups to select a valid generation. Do not infer the active generation solely from file modification timestamps.

## Multi-Source Snapshots and Transactional Consistency

If a snapshot spans multiple files or multiple partitions, fixing `S` separately per piece can create a globally inconsistent state. There are three strategies:

- **Global barrier:** pause or barrier all writers, fix a shared sequence/epoch, and create the snapshot.
- **Coordinated epoch:** a coordinator broadcasts epoch `E`; each partition fixes its state at `E` and reports completion; the manifest publishes only when all partitions are ready.
- **Consistent cut:** in distributed systems without a shared clock, use vector watermarks/causal metadata to define an event set that preserves causality.

If a transaction can update multiple partitions, the snapshot must ensure it includes either the entire transaction or none of it. An epoch coordinator needs to wait for in-flight transactions to complete or write transaction markers so replay can determine commit status.

Do not add local sequences from multiple partitions together and treat that as a global sequence. A sequence is only meaningful within the scope in which it was issued. A multi-partition manifest can store a vector checkpoint:

~~~text
epoch = 44
partition-0 -> sequence 920
partition-1 -> sequence 811
partition-2 -> sequence 1,205
~~~

Readers only use the manifest after all partition snapshots are verified and transactional relationships among them are preserved.

## Choosing a Strategy by Workload

| Condition | Suitable Strategy | Trade-off |
|---|---|---|
| Small store, low writes, brief pause acceptable | Pause writer | Simple, but introduces a pause window |
| Single writer queue, moderate snapshot map | Barrier then immutable copy | Fast `S` capture; copying requires RAM |
| Large data, continuous writes | MVCC/copy-on-write | Shorter pauses, but complex version management |
| Multiple files must publish together | Generation + manifest | Consistent logical publication, requires retention |
| Multiple independent partitions | Coordinated epoch/vector checkpoint | Increases parallelism; complex with cross-partition transactions |
| Segmented log needing compaction | Snapshot at segment boundary | Easy to remove old segments after publish |

Do not choose MVCC merely because it feels more modern. If snapshots are infrequent and data is small, a simple barrier can be much easier to verify. Conversely, if pausing writers directly impacts transaction latency, consider immutable views or copy-on-write.

## Measuring Cost and Choosing Timing

Metrics to measure:

- Barrier wait time.
- Writer pause duration.
- Time to create the immutable view.
- Bytes and pages copied.
- Time to serialize and force the snapshot.
- Time to publish the manifest.
- Number of events replayed after checkpoint.
- Volume of old versions retained in MVCC/COW.
- Startup time before and after snapshotting.
- Number of snapshots aborted or rejected during recovery.

If snapshotting causes long pauses, decouple the capture point from serialization: lock in `S` quickly, create an immutable view, and write in the background. If COW retains too many old pages, shorten snapshot duration, speed up serialization, or adjust checkpoint cadence. If startup still replays many events, checkpoint more frequently or improve the snapshot format.

Do not snapshot too frequently if force and copy costs degrade writer throughput. Thresholds must be grounded in target startup latency, log growth rate, available space, and actual snapshot duration.

## Testing Snapshot Timing

Tests should cover:

1. Sending multiple events before and after the barrier; the snapshot contains only events up to `S`.
2. Performing new writes while the snapshot serializes; verify the snapshot is not altered by the writer.
3. Updating multiple fields in a single transaction; the snapshot never holds half-transaction state.
4. Crashing before capture, during copy, after force, after generation publish, and after manifest publish.
5. Mismatched sequence/offset between snapshot and checkpoint; startup must reject.
6. Manifest missing a referenced partition or generation; startup must not expose partial state.
7. Compaction running while a reader exists; segments are not deleted while still referenced.
8. Snapshot worker slower than trigger interval; no unbounded snapshot backlog forms.
9. MVCC/COW retaining old versions while readers remain active; GC only deletes once safe.
10. Comparing state after restart from snapshot + suffix against replaying the entire log.

Tests must spawn a fresh process and read data from disk. Checking objects in RAM right after a snapshot does not prove data was forced or the manifest was durably published.

## Procedure for Choosing Snapshot Timing

1. **Identify data sources:** Which logs, indexes, segments, and manifests make up the state?
2. **Choose logical point:** Which sequence, offset, generation, or epoch defines the snapshot?
3. **Choose capture mechanism:** Pause writer, barrier, immutable copy, MVCC, or COW?
4. **Settle in-flight transactions:** Which transactions must finish before `S` and which belong after `S`?
5. **Create consistent view:** All related indexes and files must reflect the same `S`.
6. **Write snapshot generation:** Use temporary files, size limits, and checksums.
7. **Force and verify:** Publish only when every snapshot component is valid.
8. **Publish manifest:** The manifest is the selection point for the active generation.
9. **Retain old data:** Do not delete segments/generations still needed for recovery or readers.
10. **Measure and test:** Check pauses, startup, suffix replay, and every crash point.

## Conclusion

The consistent point for creating a snapshot must be defined by a logical point such as sequence `S`, an offset, or an epoch, rather than merely when the scheduler starts. A single-writer barrier or writer pause helps fix `S` cleanly; immutable views, copy-on-write, and MVCC allow snapshotting to proceed while writers accept new changes. For multi-file snapshots, write separate generations, force and verify each component, and then publish a single shared manifest. Only after the new snapshot is published and backup/retention requirements are satisfied should old logs or generations be cleaned up. This design accelerates startup and compaction while preserving crash-recoverable state.
