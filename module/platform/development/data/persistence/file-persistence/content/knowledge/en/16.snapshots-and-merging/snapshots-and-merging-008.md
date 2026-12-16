# Handling New Changes Occurring During a Merge

Snapshot merging (*snapshot merge*) typically reads and processes a large volume of data: multiple segments, runs, or old snapshots are combined into a more compact new generation. This process can take anywhere from several seconds to many minutes. Meanwhile, the application still needs to accept new updates. If the merge only reads data at one point in time and then replaces the entire active state, changes occurring after the read point may be lost when the new generation is published.

For example, a merge begins when account A is at revision 10. While the merge is processing segments, the writer writes revision 11 and then revision 12. If the merge output contains only revision 10 and is published afterward, the two new updates can vanish from the active state.

A safe workflow must clearly separate **baseline** and **delta**. The baseline is a consistent state at a defined sequence, denoted `S`. Every change committed after `S` must be preserved in a separate log or delta segment. Once merging the baseline finishes, the application replays deltas in order up to a new watermark `T`. Finally, at a brief cutover boundary, the writer pauses or is coordinated, remaining deltas are drained up to the final sequence `F`, and the manifest publishes the new generation including all changes through `F`.

This lesson covers capturing the baseline, collecting concurrent changes, idempotent replay, handling conflicts and tombstones, designing cutover, recovering from merge crashes, and testing failure windows. The goal is for merges to run while the system keeps accepting writes without losing committed updates.

## 1. The Problem with Long-Running Merges

Suppose storage has three sorted segments and an active log:

~~~text
segment-01   segment-02   segment-03   active.log
     \           |           /             |
      \          |          /              | writer keeps appending
       +---------+---------+               |
                 |                         |
                 v                         v
           merge baseline          concurrent deltas
                 |                         |
                 +------------+------------+
                              |
                              v
                        new generation
~~~

The merge needs to read input segments, drop old versions or expired tombstones, re-sort data, and build new indexes. If writers continue modifying data, there are three groups of state:

- Data belonging to the baseline at the time the merge started.
- Changes committed while the merge was running.
- Changes occurring during the brief transition from the old generation to the new generation.

The second and third groups must be retained and applied onto the baseline output. You cannot simply copy the active log when the merge starts and ignore subsequent appends.

## 2. Setting a Sequence as the Baseline Boundary

Before reading input snapshots, establish a consistent point. Call the last committed sequence at that moment `S`.

~~~text
committed sequence:
  1001  PUT account-A revision=7
  1002  PUT account-B revision=3
  1003  DELETE account-C
  1004  PUT account-A revision=8

baseline sequence S = 1004
~~~

The baseline must reflect all transactions committed up to `S` and contain no partial uncommitted transactions. From this point onward, every new commit receives a sequence greater than `S` and must be kept in a delta log so the merge can replay it.

Sequences should be issued by a single writer coordinator or equivalent serialization mechanism. If multiple writers can issue sequences concurrently, a lock or sequencer is required so two records never receive the same sequence. If a transaction spans multiple records, count the transaction as part of the baseline only once its commit marker has been verified.

Do not use timestamps as the primary watermark. Clocks can skew, jump backward, or lack sufficient resolution to distinguish two close commits. Committed sequences or log offsets provide a verifiable boundary.

## 3. Capturing a Consistent Baseline

A consistent baseline requires coordination with the writer. A brief lock window can be used:

1. Acquire the merge coordination lock or writer barrier.
2. Prevent writers from starting new commits while capturing metadata.
3. Determine the last committed sequence `S`.
4. Record the list of input segments/snapshots and the current generation.
5. Ensure the active log and required segments are pinned or protected from deletion.
6. Enable delta capture for all commits with sequence greater than `S`.
7. Release the barrier so writers continue.

There is no need to hold the writer lock across the long merge process. The goal of the initial barrier is to establish a clean capture point and switch writers onto the delta path.

If storage already uses immutable segments and a sequenced append-only log, the baseline can be identified by the manifest and committed offset. The merge reader reads only up to the fixed offset; bytes appended after that offset belong to the delta portion.

## 4. Retaining Deltas Throughout the Merge

Once `S` is determined, every new change must be persisted somewhere the merge can replay:

| Collection Method | How It Works | When Suitable |
|---|---|---|
| Active append log | Writer continues appending records with sequence > `S` to the open log | The log is the source of truth and readable by sequence |
| Separate delta segment | After fixing baseline, writer writes into a new segment | Desirable to cleanly separate merge inputs from new changes |
| Write-ahead log (WAL) | Write commit records to WAL before applying changes to active structures | Explicit redo/recovery protocol exists |
| Durable change queue | Write changes to a journal/queue with offsets and retention | Independent merge consumer exists |

What matters is not the mechanism's name, but durability and replayability. Deltas must never reside only in an in-memory queue; if the process crashes, the merge must recover every committed change after `S`.

If using the same active log, the merge must store the starting delta scan position and prevent retention from deleting records after `S` until the merge finishes. If using separate delta segments, manifests or merge metadata must clearly specify which segments hold which sequence ranges.

## 5. Avoiding Uncoordinated Dual-Writes

A tempting idea is having each writer write the same change to both the old storage and the new merge output. This is called dual-write. If writing succeeds in one place and crashes before the other, the two copies diverge. On retry, one side might receive the record twice.

Dual-write is safe only with a transaction protocol or idempotency strong enough to resolve:

- One side succeeds while the other fails.
- Retries after timeouts when it is unknown whether the first side committed.
- Ordering across writers.
- Commit markers and crash recovery.
- When the new output is permitted to serve readers.

For file stores, it is usually simpler to maintain a single durable delta source and replay it onto the merge output. Once output catches up and is published, switch writers to the new generation via a coordinated cutover.

## 6. Baseline Plus Delta Model

Merge state can be expressed as:

~~~text
Baseline B(S)
  = valid state at sequence S

Delta D(S, T]
  = all committed changes after S through T

Merged state M(T)
  = apply(B(S), D(S, T])
~~~

Key conditions:

- Baseline and delta miss no committed sequences.
- Every delta is applied in exact protocol order.
- Applying a delta multiple times yields the right result or is deduplicated.
- Publish `M(T)` only after output contains all changes up to watermark `T`.

With multiple partitions, the watermark is a per-partition sequence vector rather than a single scalar. Deltas must then be replayed in order within each partition while obeying business rules for cross-partition changes.

## 7. Merge Workflow While Writers Stay Active

A typical workflow has the following phases:

1. **Prepare:** acquire a brief barrier, fix baseline sequence `S`, pin the input generation, and enable delta capture.
2. **Build:** read baseline up to `S`, merge/sort/deduplicate, and write a temporary output generation.
3. **Catch up:** read deltas after `S` and apply them to the output in sequence order.
4. **Repeat:** continue catching up in batches to shrink the remaining delta backlog.
5. **Cutover:** acquire the final barrier, briefly block new commits, determine final sequence `F`, and drain all deltas through `F`.
6. **Validate:** force and verify output data, indexes, sequences, checksums, and candidate manifest.
7. **Publish:** publish the manifest pointing to the new generation.
8. **Resume:** writers resume writing to the new generation's active log; new readers use the new manifest.
9. **Retire:** delete old inputs only once readers, backups, and recovery no longer need them.

The Build phase can run long while writers keep working. Cutover must be short and bounded; if the delta backlog is too large, the merge must catch up before requesting the final barrier.

## 8. Replaying Deltas in Order

Suppose the baseline ends at `S = 1004`:

~~~text
Baseline:
  account-A -> revision 8
  account-B -> revision 3

Delta:
  1005 PUT account-A revision=9
  1006 PUT account-D revision=1
  1007 DELETE account-B
  1008 PUT account-A revision=10
~~~

Output after replay:

~~~text
account-A -> revision 10
account-D -> revision 1
account-B -> deleted
~~~

Do not apply only the highest-sequence record in each batch if operations have order-dependent semantics. For state-assignment operations, keeping the latest version by sequence works. For additions/subtractions, money transfers, or non-commutative events, replay in exact commit order or use an appropriate transaction protocol.

If deltas are read in multiple batches, record `deltaAppliedSequence` or the applied offset. This checkpoint must belong to the output generation and advance only after the batch is written, forced, and verified under the durability policy.

## 9. Idempotency Across Repeated Replays

A merge may crash after applying part of a delta batch but before saving the checkpoint. On restart, the same batch may be replayed. Two common strategies exist:

- Rebuild the output generation from baseline `S` and replay deltas from the start.
- Keep temporary output and durable checkpoints, then resume replaying from the sequence after the checkpoint.

The first approach is easier to prove correct, at the cost of more time and I/O. The second is faster, but checkpoints must be published consistently with output state. If the checkpoint gets ahead of the data, the merge skips unapplied deltas.

Merge operations should be idempotent by record identity:

- Set key to a specific value/revision.
- Replace entry only if the new sequence is higher than the current entry.
- Deduplicate by event ID or transaction ID.
- Use sequenced tombstones so deletes are never reversed by older records.

Do not perform operations like incrementing a counter by 1 during replay without durable deduplication. If the same delta is applied twice, the counter will increment twice.

## 10. Resolving Multiple Changes to the Same Key

During a merge, a single key may be updated many times:

~~~text
S:    account-A revision 8
S+1:  account-A revision 9
S+5:  account-A revision 10
S+9:  account-A revision 11
~~~

Under a sequence-based last-write-wins model, output keeps revision 11. However, latest must be determined by log commit order, not by client-submitted timestamps.

If two writers update the same key based on the same old revision, merely picking the higher sequence can mask a business-level lost update. Writers need optimistic concurrency checks or per-key locking to detect conflicts prior to commit.

For data requiring domain-specific merging, such as shopping carts, counters, or sets, use a merge function instead of last-write-wins. The merge function must have well-defined commutativity, associativity, and idempotency so outcomes do not depend on batch boundaries.

## 11. Handling Deletes with Tombstones

Deletes in a system with snapshots and deltas must be explicitly represented. Simply omitting the entry from output without saving a deletion marker allows an old record from the baseline to reappear during merging or rebuilding.

~~~text
Baseline S:
  account-B revision 3, value=2500

Delta S+4:
  DELETE account-B, sequence=1008
~~~

Output must retain a tombstone or equivalent metadata until all older baselines that might be merged/replayed are guaranteed eliminated. The tombstone needs a sequence/revision so older records cannot overwrite it.

Drop tombstones only when:

- The new generation covers all older records as required.
- No input snapshot or replica remains that could replay pre-delete records.
- Required consumers/checkpoints have advanced past the delete sequence.
- Backup and retention policies permit removing deletion markers.

Deleting tombstones too early allows lagging replicas or old snapshots to resurrect deleted records.

## 12. Handling Multi-Record Transactions

A transaction may update multiple keys:

~~~text
BEGIN tx-77
  PUT account-A
  PUT account-B
COMMIT tx-77
~~~

The merge must not apply the first record alone if the transaction lacks a commit marker. The baseline at `S` must end at a committed transaction boundary. Delta replay must also apply a transaction only after verifying all its records and commit marker.

If a transaction spans multiple segments or partitions, transaction metadata must identify its full scope and commit status. A simple record-sequence watermark may be insufficient to define a consistent snapshot if transaction records are written across multiple places.

## 13. Batch Catch-Up and Controlling Backlog

While the merge builds output, writers keep producing deltas. If write rate exceeds merge replay rate, the backlog can grow continuously and cutover will never finish within an acceptable window.

Monitor at least:

- `mergeBaseSequence`: `S`, the baseline watermark.
- `deltaProducedSequence`: latest committed sequence.
- `deltaAppliedSequence`: latest sequence applied to temporary output.
- `deltaLag`: gap between produced and applied within the same log/partition.
- Delta production rate versus replay rate.
- Retained delta disk volume.
- Estimated catch-up duration.

If replay is faster than writers, backlog shrinks. If writers consistently outpace replay, speed up merging, throttle write rate, partition data, or run multiple catch-up rounds before cutover. Never drop deltas to shorten execution time.

A backpressure policy may delay large write batches or make writers wait briefly when backlog exceeds thresholds. Thresholds should reflect real latency and disk space; never block writers indefinitely.

## 14. Cutover Barrier

Cutover is the transition from the old generation to the new generation. This is the most sensitive step because it must ensure no commit slips in between the final drain and manifest publication.

A safe sequence:

1. Ask the writer coordinator to enter cutover state.
2. Block new commits from starting; new requests wait or enter a durable queue per policy.
3. Wait for in-flight transactions to finish or roll back per protocol.
4. Determine final committed sequence `F`.
5. Replay deltas from `deltaAppliedSequence` through `F`.
6. Force and validate output data/indexes.
7. Write the candidate manifest with the new generation and watermark `F`.
8. Force the candidate manifest, then publish via atomic replacement if supported by the provider.
9. Switch writers to the new active log/generation.
10. Open the barrier so writers and readers resume.

If the new manifest is published before deltas up to `F` are applied, readers may see a generation missing updates. If writers keep committing to the old log after the new manifest is published, new changes may be stranded outside the active generation. Therefore, cutover ordering and write-target switching must be part of the protocol.

## 15. Leaving No Gap Between the Two Write Paths

A common bug:

1. Disable delta capture.
2. Publish the new generation.
3. Only then switch writers to the new log.

Between steps 1 and 3, writers can write to the old log while deltas are no longer captured. Those changes will be absent from the new output.

A writer coordinator with explicit states is needed:

~~~text
NORMAL_OLD
    |
    v
CAPTURE_DELTA
    |
    v
CUTOVER_BLOCKED
    |
    v
PUBLISH_NEW
    |
    v
NORMAL_NEW
~~~

Only the coordinator is permitted to transition states. Writers must resolve the active generation/write route under the same synchronization mechanism; never read the route once and keep using it after cutover has switched.

The manifest should be the source determining the active generation after restart. If the process crashes after the new manifest is published but before the coordinator updates its in-memory route, on restart the writer must read the manifest and resume writing to the new generation. Within the same process, if switching routes fails after publish, keep the writer blocked and recover the route from the manifest; never reopen the writer on the old route.

## 16. Readers During a Merge

Readers can continue reading the old generation while the new output is built, provided old inputs are pinned and not deleted. However, readers need a consistent policy:

- **Read old generation:** simple, though it may not see new deltas if the old index does not reflect them.
- **Read old generation plus delta:** sees newer data, but must apply deltas in sequence order and handle tombstones.
- **Read snapshot at watermark:** reader binds to a specific sequence and sees state only up to that watermark.
- **Brief reader pause during cutover:** new readers wait for the new manifest; in-flight readers keep the old generation until finished.

With manifests, readers should read the manifest once at query start, open the right generation, and hold a reference to that generation throughout the operation. Never read indexes from the new generation alongside data from the old generation.

If readers require read-your-writes, ensure the read path observes post-baseline deltas or acknowledge writes only once indexes/reader views have caught up. Do not claim strong consistency if readers still query stale indexes without checking watermarks.

## 17. Publishing via Manifest

Do not let readers pick the generation with the newest timestamp. New outputs may already exist without being complete or caught up on deltas. A small manifest can serve as the source of truth:

~~~text
CURRENT:
  generation = 24
  dataSegments = [data-24-0001.seg, data-24-0002.seg]
  index = index-24.idx
  lastCommittedSequence = 8804
  schemaVersion = 3
  checksum = ...
~~~

Publish procedure:

1. Write the candidate manifest to a temporary file in the same directory.
2. Call `force(true)` on the temporary file.
3. Read back and verify checksum, generation, and watermark.
4. Move to `CURRENT` via provider atomic move.
5. Evaluate syncing directory metadata if durability requirements include directory entries.

`ATOMIC_MOVE` does not by itself ensure directory metadata is durable across power loss. Java NIO has no portable directory `fsync` API across all platforms. Explicitly document limitations and test on target filesystems.

## 18. Recovery When a Merge Crashes

If a merge crashes before publish, the old generation remains active. Temporary outputs can be discarded or resumed if trustworthy checkpoints exist.

| Crash Point | State After Startup | Handling |
|---|---|---|
| Before fixing baseline | No valid merge session | Start a new merge |
| After fixing `S`, before build | Inputs and delta range determined | Start build from baseline `S` |
| While writing temporary output | Output may be partial | Delete/quarantine temp output and rebuild, or resume from verified checkpoint |
| After build, before catch-up | Deltas still retained | Replay deltas after `S` |
| While replaying deltas | Output may be partially applied | Replay idempotently or rebuild from checkpoint |
| After catch-up, before cutover | Old generation still active | Continue catch-up then cutover |
| After blocking writer, before publish | Writer still blocked or must recover to old state | Inspect manifest; proceed or abort cutover |
| After publish, before updating writer in-memory route | New manifest is now active source | Recover route from manifest; do not keep writing to old log |
| After publish, before cleanup | New generation active | Keep new generation; clean up old per retention |

Recovery must read the manifest to determine whether a generation was published. Never infer state solely from the existence of output files.

## 19. Resume or Rebuild?

Two strategies exist:

**Rebuild from baseline:** delete/quarantine temporary output, create fresh output from inputs pinned at `S`, and replay deltas. This is simpler to prove correct, though it costs more I/O and time.

**Resume from checkpoint:** save merge checkpoints, such as input run positions, output segment offsets, and `deltaAppliedSequence`. On resume, verify every written output page/segment, checksums, and that checkpoints committed consistently with data. This saves resources, but is more complex.

If checkpoints are written before outputs, resuming can skip unwritten data. If outputs are written before checkpoints, replay can repeat operations; hence outputs must be idempotent or carry record identities. Without a clear resume-time requirement, rebuilding is usually easier to test.

## 20. Input Retention During Merge

The merge needs baseline segments and post-`S` deltas until the new generation is published and no longer needed for recovery. Do not delete inputs immediately after reading if:

- Old readers are still using segments.
- The merge might need a restart.
- Backups do not yet include the new generation.
- Consumers or replicas still need replay.
- The new manifest has not yet been forced/published per policy.

Reference counts, leases, generation pinning, or time-based retention can protect inputs. Delete only after the new manifest is valid, old readers have exited the generation, and backup policy allows it.

## 21. Multiple Partitions or Multiple Delta Sources

If data is partitioned, the baseline can be a vector:

~~~text
S = {
  partition-0: 1200,
  partition-1: 875,
  partition-2: 991
}
~~~

Deltas are replayed according to each partition's sequence. If a transaction modifies multiple partitions, a transaction coordinator or commit metadata is needed to determine that all changes committed together. Do not sort sequences from different partitions into one global order.

If the merge reads multiple delta sources, define merge ordering by protocol. Use global sequences, coordinated transaction timestamps, or causal metadata. Uncoordinated timestamps from separate machines are insufficient to prove commit order.

## 22. Pseudocode Example for Merge with Deltas

The snippet below illustrates the protocol at the orchestration level. I/O and locking functions are abstracted; a real implementation must use stable lock files, `FileChannel.force`, checksums, and provider-appropriate atomic manifest replacement.

~~~java
MergeResult mergeWhileWritersContinue() throws IOException {
    Baseline baseline;

    // Brief barrier: fix S and ensure all commits after S are captured.
    try (WriterBarrier ignored = writerCoordinator.beginCapture()) {
        baseline = storage.pinCommittedBaseline();
        deltaLog.startCaptureAfter(baseline.sequence());
    }

    Path output = mergeBaselineToTemporaryGeneration(baseline);
    long applied = baseline.sequence();

    // Catch up while writers remain active.
    while (deltaLog.backlogAfter(applied) > CUTOVER_THRESHOLD) {
        DeltaBatch batch = deltaLog.readCommittedAfter(applied, BATCH_SIZE);
        applyIdempotently(output, batch);
        forceAndCheckpoint(output, batch.lastSequence());
        applied = batch.lastSequence();
    }

    // Final barrier: prevent commits slipping between drain and publish.
    try (WriterBarrier ignored = writerCoordinator.beginCutover()) {
        long finalSequence = storage.lastCommittedSequence();

        DeltaBatch tail = deltaLog.readCommittedRange(
                applied + 1, finalSequence);
        applyIdempotently(output, tail);
        forceAndValidate(output, finalSequence);

        Manifest next = buildManifest(output, finalSequence);
        publishManifestAtomically(next);
        writerCoordinator.switchToPublishedGeneration(next);
    }

    return MergeResult.published(output);
}
~~~

The pseudocode assumes the delta log retains sufficient data and sequences are contiguous within one log. If batches can be empty, safely handle `applied + 1` when sequences approach `Long.MAX_VALUE`. With multi-record transactions, `readCommittedRange` must return complete transactions without splitting mid-transaction. If manifest publication fails, the writer coordinator must abort cutover and continue using the old generation in a well-defined state.

## 23. Testing Concurrent Changes During Merge

Tests should control when writers commit relative to merge phases:

| Scenario | What to Verify |
|---|---|
| No writers during merge | Output matches baseline |
| Writer updates existing key after `S` | Delta overwrites baseline version per rules |
| Writer inserts new key after `S` | Output contains the new key |
| Writer deletes key after `S` | Tombstone prevents old record from reappearing |
| Same key updated multiple times | Output reflects commit order or merge function |
| Writer commits during merge build | Deltas are fully captured |
| Writer commits during catch-up | Next batch picks up new records |
| Writer submits concurrent with cutover | Commit drains before publish or waits for new generation |
| Crash while replaying deltas | Replaying again causes no duplicates/side effects |
| Crash before publish | Old manifest remains active source |
| Crash after publish, before cleanup | New manifest valid; old inputs retained for later cleanup |
| Delta backlog exceeds threshold | Backpressure/catch-up works without dropping records |
| Multi-record transaction | No partial transaction published |
| Two partitions | Watermarks and replay follow partition/transaction protocol |

Use barriers/latches in tests to position writers precisely rather than relying on `Thread.sleep()`. After merging, compare output against a reference model produced by replaying the entire commit log from start through `F`.

## 24. Crash and Durability Testing

Killing processes can test partial merge outputs, checkpoints, and recovery logic, but does not simulate OS crashes or power loss. If requirements cover those failure models, test on appropriate VMs/filesystems and storage devices.

Points to inject faults:

- After fixing `S` but before starting build.
- While writing output segments.
- After output force but before checkpoint.
- After delta replay but before delta checkpoint.
- After draining `F` but before publishing manifest.
- After publishing manifest but before resuming writers.
- After resuming writers but before cleaning up old generation.

After each restart, verify that the manifest is the source of truth, no committed sequence was lost, deltas were never applied out of order, and old generations are deleted only once no longer needed.

## 25. Observability and Operations

Metrics to track:

- Baseline sequence `S`.
- Latest committed sequence.
- Latest sequence applied to output.
- Delta lag and backlog size.
- Delta production rate vs. replay rate.
- Baseline build duration.
- Catch-up duration.
- Cutover barrier hold duration.
- Counts of merged records, dropped old versions, and retained tombstones.
- Current generation and generations pinned by readers.
- Merge restart or rebuild count.

If delta lag climbs steadily, the merge cannot keep up with write rate. If cutover runs long, perform additional catch-up rounds before the barrier, shrink final write batches, or split partitions. Never sacrifice correctness by skipping deltas to meet cutover targets.

Do not log sensitive payloads. Sequence, generation, transaction ID, offset, and error type are generally sufficient for tracing.

## 26. Design Checklist

Before running merges while writers stay active, confirm:

- Baseline is fixed at a committed sequence/offset.
- Transactions are never split across baseline and delta.
- Input generation is pinned throughout the entire merge.
- All commits after `S` are written to a durable delta.
- No uncoordinated dual-writes lacking transaction protocols.
- Deltas replay in exact order and idempotently.
- Per-key conflicts have explicit rules.
- Tombstones are retained long enough to prevent resurrection.
- Delta checkpoints never advance ahead of forced output.
- Backlogs are measured with catch-up/backpressure policies.
- Cutover barrier blocks new commits during final drain.
- Manifest publishes only after output reaches final sequence `F` and passes validation.
- Writers switch to the new generation with no write gap.
- Readers pin a consistent generation.
- Old inputs are kept until readers, backups, and recovery no longer need them.
- Recovery handles crashes both before and after publish.
- Tests cover interleaved writers, crashes, and multi-record transactions.

Merging snapshots while data keeps changing requires a baseline with a clear watermark and a durable delta path for all post-baseline commits. The merge builds output from the baseline, replays deltas in order, and uses a cutover barrier to drain up to the final sequence before publishing the manifest. Idempotency, transaction markers, tombstones, and generation pinning protect retries, deletes, concurrent readers, and crashes. When the protocol defines exact start points, end points, and sources of truth at every phase, applications can compact data while continuing to accept updates without losing committed changes.
