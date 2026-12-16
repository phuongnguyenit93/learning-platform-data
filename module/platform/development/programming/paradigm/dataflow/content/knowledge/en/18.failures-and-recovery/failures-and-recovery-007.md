# State Snapshots and Consistency Between Data and State

A running dataflow pipeline maintains several kinds of information simultaneously: read positions at sources, operator state, records buffered in queues, window timers, watermarks, and pending sink writes. When a worker or process fails, restoring individual pieces independently can leave data and state out of sync.

For example, an operator has already added transaction `T-105` to an in-memory revenue total, yet the persisted source offset still points to `T-104`. If the process crashes and resumes from the old offset, `T-105` will be re-read and added a second time. Conversely, if the offset already advanced past `T-105` while the state snapshot excludes it, recovery skips the record. Both failures stem from **data position and operator state not belonging to the same consistent point**.

Checkpointing solves this by capturing a **consistent snapshot** of all participating components at a logical point in execution. Snapshots typically bind source positions, operator state, and transit data state; sinks must coordinate commits so external outputs align with completed checkpoints.

This lesson belongs to the **Failures and Recovery** chapter of the `DATAFLOW_PROGRAMMING` module. We will explore consistent cuts, checkpoint barriers, aligned vs. unaligned checkpoints, source offsets, in-flight data, sink transactions, restore/replay, schema evolution, and scenarios producing duplicates or data loss.

## Learning objectives

After this lesson, you will be able to:

1. Explain why snapshotting operator state alone is insufficient to recover a dataflow graph.
2. Describe a consistent cut across source positions, operator state, and channel/in-flight records.
3. Explain checkpoint barriers and how aligned checkpoints form consistent snapshots.
4. Compare aligned and unaligned checkpoints under backpressure.
5. Distinguish at-least-once and exactly-once across state, source, and external sink boundaries.
6. Design sink commit/abort protocols using transactions or idempotency.
7. Restore state, offsets, timers, watermarks, and transit data after failures.
8. Select appropriate checkpoint frequencies, timeouts, retention, and schema/versioning strategies.

## 1. Why must data and state be snapshotted together?

A distributed dataflow holds multiple forms of state that must recover in sync:

| Component | Examples | If snapshot is inconsistent |
| --- | --- | --- |
| **Source position** | Kafka partition offset, file split position, sequence number | Re-reads already processed records or skips unprocessed records. |
| **Operator state** | Counters, aggregations, keyed state, join buffers | Post-recovery results diverge from pre-failure results. |
| **Channel/in-flight data** | Records between two operators or in transit across workers | Records are dropped or processed twice. |
| **Event-time state** | Watermarks, window state, timers | Windows fire early/late incorrectly or timers misfire. |
| **Sink transaction state** | Prepared, committed, or pending transactions | External outputs duplicate, go missing, or mismatch internal state. |

Checkpointing is not simply serializing an object. It is a snapshot of a distributed execution where every component describes the exact same logical progress.

### Example mismatch between offset and state

Suppose a source emits `A`, `B`, `C` in order and an operator accumulates `sum`:

```text
Processed: A, B
Current state: sum = value(A) + value(B)
Source next offset: C
```

A valid snapshot records state containing `A,B` alongside a source position marking `C` as the next record. Both pieces describe the same boundary.

If the checkpoint records `next offset = D` while state contains only `A`, `B`, record `C` is skipped. If it records `next offset = B` while state already added `B`, recovery re-reads `B`. Therefore, offsets and state must be captured along the same consistent cut.

### Exactly-once is not merely never calling a function twice

A record may re-execute after failure while observed outcomes remain exact if state restore, replay, and sink commits are coordinated. Exactly-once describes **effects recorded once per system semantics**, not guaranteeing every instruction executes only once. Tasks can re-run; what must be prevented are duplicate effects or data loss at guaranteed boundaries.

## 2. Consistent snapshots and consistent cuts

In a distributed graph, each operator and channel advances independently. A **consistent cut** is a collection of local states such that if the snapshot reflects an event received downstream, it also reflects the corresponding send upstream per causal order.

A snapshot may include:

- Each source's state, including resume read positions.
- Each operator's state (keyed state, operator state, accumulators, logic buffers).
- Channel states or in-flight records needed to bridge local operator states.
- Timers, watermarks, and window/operator metadata.
- Checkpoint ID, topology/operator IDs, and serializer/schema versions.

```mermaid
flowchart LR
    S["Source state\nnext offset = 120"] -->|"records"| A["Operator A\nstate = sum 450"]
    A -->|"in-flight records"| B["Operator B\nstate = count 37"]
    B --> K["Sink transaction\nprepared for checkpoint 8"]
    C["Checkpoint 8"] -.-> S
    C -.-> A
    C -.-> B
    C -.-> K
```

This diagram links components sharing the same checkpoint ID. In real runtimes, sink transactions may commit after checkpoint completion; `prepared` state and commit metadata must recover per the connector's protocol.

### Sent but not yet received records

Suppose operator A sent record `X` to B, and B has not processed it at snapshot time. Two ways preserve consistency:

1. Channel snapshots capture `X` as in-flight so restore resumes delivering/consuming it.
2. Cut placement precedes sending/recording `X`, so recovery has A re-emit `X` from snapshotted state.

A snapshot must never show A having sent and B having finished `X` while omitting `X` from every state and channel; nor should both A and the channel re-emit `X` without deduplication.

### Consistency is a graph-wide property

Snapshotting operators at arbitrary independent times does not produce a consistent snapshot. If A snapshots after sending records while B snapshots before receiving them, the snapshot must capture channel records or align cut progress. Checkpointing protocols coordinate these points without halting the entire graph while snapshots persist.

## 3. Checkpoint barriers: marking a logical boundary

A common mechanism injects **checkpoint barriers** at sources. Barriers carry a checkpoint ID and flow alongside data records through the graph. They are not business records; they mark the boundary between records belonging to the current checkpoint and those following it.

At source partitions, sources record read positions as they emit barriers. Operators receive barriers from upstream, snapshot state per runtime rules, and forward barriers downstream. When barriers reach sinks, sinks prepare to commit that checkpoint's data. The coordinator tracks tasks and marks checkpoints completed or failed.

```mermaid
sequenceDiagram
    participant S as Source
    participant A as Operator A
    participant B as Operator B
    participant C as Coordinator
    S->>S: Snapshot source position
    S->>A: Records before barrier
    S->>A: Barrier(checkpoint 12)
    A->>A: Snapshot operator state
    A->>B: Barrier(checkpoint 12)
    B->>B: Snapshot operator state
    B->>C: Acknowledge checkpoint 12
    Note over S,B: Barrier travels with the dataflow
    C->>C: Mark complete when all required tasks acknowledge
```

### Role of the coordinator

The coordinator typically handles:

- Generating checkpoint IDs and triggering checkpoints on schedule or demand.
- Tracking task/operator acknowledgements.
- Enforcing timeouts and failing checkpoints missing responses.
- Persisting metadata identifying completed, restorable snapshots.
- Notifying sources, operators, and sink connectors of checkpoint completion or abort.

Never restore from a partially written checkpoint. Completion metadata signals that a checkpoint forms a consistent whole; temporary files from failed checkpoints must be ignored or cleaned up by the backend.

## 4. Aligned checkpoints

When an operator reads multiple input channels, barriers on different channels can arrive at different times. **Aligned checkpoints** wait for the barrier of the same checkpoint ID across all input channels before snapshotting state and forwarding the barrier downstream.

Consider a join operator reading inputs A and B:

```mermaid
flowchart LR
    A["Input A records"] -->|"Barrier 20 arrives first"| X["Alignment at Join"]
    B["Input B records continue"] -->|"Wait for barrier 20"| X
    X --> S["Snapshot join state"]
    S --> O["Forward barrier 20"]
```

When barrier 20 arrives from A first, the operator stops consuming post-barrier records on channel A while continuing to process channel B until B's barrier 20 arrives. Pre-barrier records on B still execute; post-barrier records on A wait/buffer per runtime semantics. Once all barriers arrive, the operator snapshots state and resumes.

### Why alignment yields consistency

At snapshot time, the operator has processed all pre-barrier records across every input. Post-barrier records have not touched the snapshotted state. Thus state matches a clean boundary across all channels. Records after the cut execute after restore or reside in checkpointed data per protocol.

### Alignment cost

If one input is slow or backpressured, its barrier arrives late. Channels that already saw their barriers block, forcing incoming records to queue in buffers. Rising alignment time can slow checkpoints or trigger timeouts.

That is why aligned checkpoints perform efficiently on balanced streams yet incur checkpoint delays under skew, network congestion, or a lagging upstream partition.

### Barrier alignment and record ordering

Runtimes must preserve per-channel record order. Never process post-barrier records from an already-aligned channel before snapshotting state, as that mixes post-cut data into the current checkpoint's state. Once alignment finishes, buffered records resume in defined order.

## 5. Unaligned checkpoints

**Unaligned checkpoints** cut barrier alignment wait time by snapshotting both operator state and records sitting inside network/input buffers. Barriers move forward immediately without waiting for every input channel to align.

```mermaid
flowchart TD
    A["Input A + barrier"] --> O["Operator"]
    B["Input B records in-flight"] --> O
    O --> S["Snapshot operator state"]
    O --> Q["Snapshot in-flight channel buffers"]
    S --> C["Checkpoint storage"]
    Q --> C
    C --> R["Restore state and replay buffered records"]
```

In unaligned checkpoints, buffered transit records become part of the snapshot. On recovery, the runtime restores those records so they keep flowing through the graph. Checkpoints stall far less on slow input channels.

### Advantages and trade-offs

| Aligned | Unaligned |
| --- | --- |
| Waits for barriers on every input channel before snapshotting/forwarding. | Proceeds without full alignment; snapshots in-flight buffers as well. |
| Channel snapshot data is minimal because barriers form an input cut. | Snapshots can be large due to buffered in-flight records. |
| Can slow down under heavy backpressure or input skew. | Reduces alignment delays under backpressure. |
| Restore relies on aligned operator state and channel progress. | Restore must reload snapshotted buffer/channel data as well. |

Unaligned checkpoints do not drop data or sacrifice consistency. They represent the consistent cut differently: unprocessed transit records live inside the checkpoint itself. Under large network buffers, checkpoint size and recovery I/O can grow substantially.

### When to consider unaligned checkpoints?

- Alignment times are chronically high due to backpressure.
- Pipelines have high fan-in and unavoidable skew.
- Checkpoints time out waiting on slow upstream inputs.
- Checkpoint storage and bandwidth can absorb in-flight buffer sizes.

If checkpoint size, storage I/O, or restore time is already the bottleneck, unaligned checkpoints can make things worse. Measure alignment duration, in-flight bytes, checkpoint size, and restore time before switching.

## 6. Snapshotting operator state and checkpoint storage

Once the protocol establishes a boundary, operators persist state to checkpoint storage—whether small counters, keyed maps, join buffers, window aggregates, timers, or large embedded stores.

### Operator state vs. keyed state

| State type | Examples | Recovery mechanism |
| --- | --- | --- |
| **Operator state** | Internal offsets, partition assignment lists, non-keyed state | Tied to operator/subtask; runtime redistributes per operator rules if parallelism changes. |
| **Keyed state** | Total revenue per `customerId`, status per `deviceId` | Tied to key groups/partitions; runtime reassigns key groups across subtasks on restore. |
| **Timer state** | Pending event-time/processing-time timers | Restores alongside state so callbacks trigger per semantics. |
| **Buffer state** | Unmatched join records, pending aggregations, channel data | Restores records/state in order per checkpoint protocol. |

State needs stable serializers and clear ownership rules. When keys shift to different subtasks under parallelism changes, state redistributes by key group or equivalent partitioning.

### Synchronous vs. asynchronous snapshots

Operators may capture a consistent state handle rapidly and upload large payloads in the background. State backends often use copy-on-write, immutable handles, or incremental snapshots to minimize blocking processing.

- **Synchronous snapshot phase:** freezes/pins a consistent view or handle of state.
- **Asynchronous persistence:** writes pinned state to remote storage/disk in the background.
- **Incremental checkpoint:** stores only changed segments while referencing immutable files from earlier checkpoints.

Asynchronous writing never permits unconstrained mutation during serialization. Backends must guarantee the snapshotted view stays immutable, such as via copy-on-write or immutable pages. If a writer reads mutable objects while the operator mutates them, checkpoints capture torn state across timestamps.

### Full vs. incremental checkpoints

| Mode | Contents | Advantage | Trade-off |
| --- | --- | --- | --- |
| **Full checkpoint** | Entire state needed to restore at checkpoint time | Simpler standalone restores. | Writes high byte volumes; heavy I/O and storage cost. |
| **Incremental checkpoint** | New deltas/files plus references to prior immutable state | Cuts bytes written when only a slice of state mutates. | Depends on chains/shared files; cleanup and restores need exact reference tracking. |

Incremental checkpoints require retention/garbage collection so files referenced by active checkpoints are never deleted prematurely. Restores need all base files and deltas in proper version order.

### Checkpoints, savepoints, and backups

Checkpoints are typically created periodically by the runtime for automatic failure recovery. Savepoints are deliberate snapshots for upgrades, migrations, or controlled stop/restart; exact details vary by engine. Storage backups protect data long-term but do not necessarily form a consistent cut capable of resuming a streaming job at an exact boundary. Never treat these three terms as interchangeable.

## 7. Source positions and input replay

Source positions must be captured alongside operator state. For partitioned sources, checkpoints typically store an offset/sequence per partition:

```text
SourceSnapshot(
    topic = "payments",
    offsets = {
        partition-0: nextOffset=1200,
        partition-1: nextOffset=845,
        partition-2: nextOffset=992
    }
)
```

Define clearly whether offsets mean **last processed offset** or **next offset to read**. Mixing the two conventions causes off-by-one bugs leading to duplicates or lost records.

### Replaying after restore

After restoring checkpoint `C`, sources resume from the positions saved in `C`. Records after the cut are re-read or restored from channel state depending on checkpoint mode. Operator state matches all records applied before the cut.

```mermaid
sequenceDiagram
    participant S as Source
    participant O as Operator
    participant K as Checkpoint storage
    S->>O: A, B
    O->>O: Apply A and B to state
    S->>K: Snapshot next offset = C
    O->>K: Snapshot state after A, B
    Note over S,K: Checkpoint C completes
    O--xO: Process crashes
    K->>O: Restore operator state
    K->>S: Restore source position C
    S->>O: Replay from C
```

If a source lacks replay capability or durable retention long enough to cover outages, checkpointed state alone cannot recreate lost inputs. Source retention must exceed recovery and catch-up duration with outage headroom.

### External source acknowledgements

Some sources maintain external offset commits or ACKs. Never commit external offsets ahead of completed checkpoints if doing so lets the source purge or skip replayable records. Connectors often defer external offset commits until checkpoint completion while relying on checkpointed offsets for restore accuracy.

## 8. Sink consistency: external data must match checkpoints

Internal checkpoints guarantee consistent restoration of source and operator state per protocol. If an operator pushes outputs to a database, object store, or broker before a checkpoint finishes, a failure can replay those records and write outputs again.

Two common ways coordinate sinks:

1. **Idempotent/upsert sink:** writes by business key or event ID; retries add no extra effects. Requires versions/sequences so stale updates never overwrite newer ones.
2. **Transactional sink:** buffers output in transactions bound to checkpoints; prepares first, commits only upon checkpoint completion confirmation, and aborts if the checkpoint fails.

### Two-phase commit with checkpoints

A transactional sink can coordinate via a two-phase protocol:

```mermaid
sequenceDiagram
    participant O as Operator
    participant S as Transactional sink
    participant C as Checkpoint coordinator
    O->>S: Begin transaction for checkpoint 31
    O->>S: Write records for checkpoint 31
    C->>O: Trigger checkpoint 31
    O->>S: Pre-commit / prepare transaction
    O->>C: Acknowledge prepared state
    C->>C: Checkpoint 31 completes
    C->>S: Notify checkpoint complete
    S->>S: Commit transaction 31
```

Phase 1 (prepare): the sink writes outputs into an uncommitted, invisible transaction and persists recoverable transaction handles. Phase 2 (commit): once the corresponding checkpoint finishes, the sink commits the transaction. If the checkpoint aborts, the transaction aborts or resolves via recovery protocols.

### Failure between prepare and commit

A coordinator may crash after the sink prepares and before committing. Sinks must store transaction IDs and state durably so recovery can decide whether to commit or abort against checkpoint metadata. Orphaned transactions cause resource leaks and lingering locks.

Exactly-once transactional sinks rely on:

- Unique transaction IDs deterministic per checkpoint/attempt.
- Durable, idempotent prepare/commit/abort semantics.
- Durably stored checkpoint completion metadata.
- Recovery able to look up pending transactions and finalize them.
- Sinks retaining pending transactions long enough to survive outages and recovery windows.

### At-least-once vs. exactly-once

| Semantics | Behavior after retry/recovery | Sink requirement |
| --- | --- | --- |
| **At-most-once** | May drop records if failure occurs at non-replayable boundaries | Prioritizes zero duplicates; accepts data loss per contract. |
| **At-least-once** | Records may reprocess/rewrite, while retries prevent loss | Sink should deduplicate or tolerate duplicates. |
| **Exactly-once effect** | Observed output matches single execution within guarantee scope | Transactional commits or idempotent updates coordinated with checkpoints. |

Exact terminology varies across frameworks and connectors. Specify the scope: source-to-state, state-to-sink, or end-to-end across systems. A pipeline with exactly-once internal state and a non-idempotent HTTP sink can still create duplicate external side effects.

### Idempotency keys and upserts

When sinks cannot participate in cross-system transactions, pass event IDs or `(checkpointId, subtaskId, sequence)` as idempotency keys. The sink records applied keys and rejects duplicates. For latest-value projections, upserting by business key plus monotonic version can suffice; event ledgers require unique event IDs and insert-if-absent semantics.

Idempotency alone does not solve everything: dedup stores must be durable, retention must exceed retry/replay windows, and identical keys must always map to identical effects. Minting fresh keys on retries still causes duplicates.

## 9. Common failure windows

| Failure point | Consequence if protocol is wrong | Protection |
| --- | --- | --- |
| State updated, source position lags behind | Record replays and double-counts into state | Capture offsets and state along the same checkpoint cut. |
| Source position advances ahead of state | Record skipped after restore | Source offsets must reflect only data included in the snapshot. |
| In-flight record missing from state and channel snapshot | Record lost on recovery | Aligned cuts or snapshotting in-flight buffers. |
| Sink wrote before checkpoint completion | Replay writes duplicates | Checkpoint-bound transactions or idempotent sinks. |
| Partial checkpoint file treated as complete | Restores incomplete snapshot | Write completion metadata last; discard failed checkpoints. |
| Coordinator lost after sink prepare | Pending transaction left unresolved | Durable transaction handles and commit/abort recovery protocol. |
| State restored with incompatible serializer | Corrupted reads or deserialization failures | Schema evolution, serializer snapshots, and controlled migrations. |
| Timers/watermarks not restored | Windows fire early, late, or never | Snapshot timer services, watermarks, and window state together. |

### Why not simply snapshot state after processing a batch?

If operator A outpaces operator B, the queue A→B accumulates records. Snapshotting A and B while ignoring the queue drops records that left A without reaching B. Rewinding sources too far while also restoring channels processes records twice. Checkpointing protocols must define cleanly which records belong to state, source replay, and channel snapshots so no gaps or overlaps appear.

## 10. Timers, watermarks, and time-based state

For event-time processing, window state travels alongside timers and watermarks. Snapshotting aggregates without timers/watermarks causes restores to:

- Re-fire already completed timers and emit duplicate outputs.
- Miss pending timers that should have fired.
- Clean up window state too early or retain it too long.
- Evaluate late events against a different watermark than before failure.

Checkpoints must capture or consistently reconstruct watermarks, timer registrations, window state, and input progress. Timers may run on processing time or event time; their recovery semantics differ because wall clocks advance during downtime whereas event-time watermarks track data progress.

### Processing-time timers after downtime

Suppose a timer was scheduled for 12:00 and the job recovers at 12:05. The runtime may fire overdue timers immediately on restore, drop them, or apply engine-defined rules. Define this behavior explicitly, as immediate firing can cause post-recovery callback bursts.

### Watermarks and late data after restore

Watermarks advanced prior to a checkpoint must restore alongside window state. If watermarks regress, previously rejected too-late events can be accepted again and alter window outputs. If watermarks jump ahead of state, valid events get dropped. Checkpoints must pin watermarks to the exact slice of processed data.

## 11. Schema evolution and state compatibility

State snapshots outlive individual deployments. New code versions modify classes, fields, enums, key encodings, or state structures. If a new serializer cannot read an old snapshot, jobs fail to restore despite intact checkpoint files.

Determine:

- **Serializer identity/version:** which serializer and version wrote the snapshot?
- **Compatibility:** can the new serializer read old state; is the change compatible, migration-required, or incompatible?
- **State descriptor/name:** are state names and schemas kept stable?
- **Key serializer/partitioning:** did key encoding or key-group mapping change?
- **Migration path:** can state migrate during restore, via a dedicated transformation job, or an intermediate savepoint/backup?

### Safe state modifications

Adding a nullable field with a default can be compatible if the serializer supports schema evolution. Switching a `long` to a complex structure, changing key hashing, or shifting semantics from cents to dollars can break semantics even if deserialization succeeds.

Valid migrations preserve both **data structure** and **data meaning**. If `amount` used to store cents and new code interprets it as dollars, a successfully deserialized checkpoint still yields wrong results.

### Versioning checkpoints

Checkpoint metadata should record job/operator identities, topology versions, parallelism/key-group mappings, serializer snapshots, and state backend metadata. When topology changes, the runtime needs to know which operator states to retain, rename, drop, or migrate. Never manually edit checkpoint files to bypass compatibility errors.

## 12. Recovery: from checkpoint back to a running pipeline

A typical recovery workflow:

1. **Detect failure:** coordinator detects dead tasks/workers and stops or restarts affected components per policy.
2. **Select latest completed checkpoint:** pick only checkpoints with valid completion metadata and intact state files.
3. **Restore topology/state:** recreate operators/subtasks, restore keyed/operator state, and redistribute across current parallelism if supported.
4. **Restore source positions:** initialize sources at checkpointed offsets/sequences.
5. **Restore channels/timers:** load in-flight buffers if required by checkpoint mode; restore watermarks and timers.
6. **Recover sink transactions:** commit/abort pending transactions per completion protocol; open transactions for the next checkpoint.
7. **Replay and catch up:** resume reading inputs, process post-cut records, and catch up to source head.
8. **Verify output:** confirm sink versions/commits and critical post-recovery invariants.

```mermaid
flowchart TD
    F["Failure detected"] --> C["Select latest completed checkpoint"]
    C --> R["Restore operator and channel state"]
    R --> S["Restore source positions"]
    S --> T["Recover pending sink transactions"]
    T --> P["Replay input after checkpoint"]
    P --> V["Validate state/output consistency"]
    V --> O["Resume normal processing"]
```

### Why pick the latest completed checkpoint?

Newer checkpoints may be half-written or aborted. Only checkpoints marked completed by the coordinator serve as reliable recovery points. If the newest completed checkpoint suffers storage corruption, fall back to an earlier completed checkpoint or fail loudly; never stitch files together across distinct checkpoint IDs.

### Replay and catch-up

After restore, pipelines process accumulated backlogs while live sources continue ingesting new events. Ensure source retention is long enough, sink commits prevent duplicates, and catch-up throughput exceeds live ingestion rate for long enough to drain lag. If recovery throughput equals or trails live input rate, lag never clears.

## 13. Java 17 example: snapshotting source positions and operator state

This example models an operator summing revenue per customer. Snapshots record `checkpointId`, next offsets per source partition, aggregate state, and watermark. `snapshotAfterBarrier` is invoked only after the runtime reaches a consistent checkpoint boundary.

```java
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class ConsistentCheckpointDemo {
    record Event(String partition, long offset, String customerId, long amount) {}

    record CheckpointSnapshot(
            long checkpointId,
            Map<String, Long> nextOffsets,
            Map<String, Long> revenueByCustomer,
            Instant watermark) {
        CheckpointSnapshot {
            nextOffsets = Map.copyOf(nextOffsets);
            revenueByCustomer = Map.copyOf(revenueByCustomer);
            Objects.requireNonNull(watermark);
        }
    }

    static final class RevenueOperator {
        private final Map<String, Long> totals = new HashMap<>();

        void process(Event event) {
            totals.merge(event.customerId(), event.amount(), Math::addExact);
        }

        Map<String, Long> snapshotState() {
            return Map.copyOf(totals);
        }

        void restoreState(Map<String, Long> restored) {
            totals.clear();
            totals.putAll(restored);
        }

        Map<String, Long> currentTotals() {
            return Map.copyOf(totals);
        }
    }

    static CheckpointSnapshot snapshotAfterBarrier(
            long checkpointId,
            Map<String, Long> sourceNextOffsetsAtBarrier,
            RevenueOperator operator,
            Instant watermarkAtBarrier) {
        // Caller must invoke this only after the graph reaches a consistent cut.
        return new CheckpointSnapshot(
                checkpointId,
                sourceNextOffsetsAtBarrier,
                operator.snapshotState(),
                watermarkAtBarrier);
    }

    static void restore(CheckpointSnapshot snapshot, RevenueOperator operator) {
        operator.restoreState(snapshot.revenueByCustomer());
        // The source connector must seek each partition to snapshot.nextOffsets().
        System.out.println("Resume offsets: " + snapshot.nextOffsets());
        System.out.println("Restore watermark: " + snapshot.watermark());
    }

    public static void main(String[] args) {
        RevenueOperator operator = new RevenueOperator();
        operator.process(new Event("p0", 10, "C1", 100));
        operator.process(new Event("p1", 21, "C1", 50));
        operator.process(new Event("p0", 11, "C2", 80));

        CheckpointSnapshot checkpoint = snapshotAfterBarrier(
                7,
                Map.of("p0", 12L, "p1", 22L),
                operator,
                Instant.parse("2026-12-06T10:01:00Z"));

        RevenueOperator recovered = new RevenueOperator();
        restore(checkpoint, recovered);
        System.out.println(recovered.currentTotals()); // {C1=150, C2=80}
    }
}
```

Here, `p0` offset `12` means the next record to read is offset 12; records through offset 11 are already reflected in the aggregate snapshot. Similarly, `p1` resumes at 22. Saving offset 12 without adding offset 11 drops the event; adding offset 11 while saving offset 11 re-reads the event.

### Limitations of this example

- Models a single operator and in-memory snapshots without a checkpoint coordinator, barrier propagation, or durable storage.
- `snapshotAfterBarrier` assumes the runtime already created a consistent cut; invoking it at arbitrary times does not guarantee consistency.
- No channel state; multi-operator graphs require aligned cuts or snapshotting in-flight buffers.
- No transactional sink; external outputs still need idempotency or commit protocols.
- Stores only a watermark, omitting timer/window state and serializer metadata.

## 14. Sink protocol: prepare/commit outline

A transactional sink typically exposes an API along these lines (method names are illustrative):

```text
onCheckpointBegin(checkpointId):
    tx = sink.beginTransaction(checkpointId)

write(record):
    tx.write(record)

snapshotState(checkpointId):
    handle = tx.prepareCommit()
    store transaction handle in checkpoint state

onCheckpointComplete(checkpointId):
    for each prepared handle of checkpointId:
        sink.commit(handle)

onCheckpointAborted(checkpointId):
    sink.abort(handle)
```

Crucially, `commit` happens only after the checkpoint is confirmed complete. On recovery, the connector reads snapshotted transaction handles and finalizes commits/aborts according to coordinator status. Actual framework APIs vary, and not every sink supports 2PC.

## 15. Choosing checkpoint interval, timeout, and retention

Frequent checkpoints shrink post-failure replay volume while raising snapshot overhead, storage I/O, and coordinator load. Rare checkpoints reduce normal overhead while lengthening recovery replay.

### Key parameters

| Parameter | Meaning | If set too low/short | If set too high/long |
| --- | --- | --- | --- |
| **Checkpoint interval** | Time between checkpoints | Higher snapshot overhead; competes for CPU/network. | Larger recovery replay and more uncheckpointed progress lost. |
| **Checkpoint timeout** | Max wait for a checkpoint to finish | Slow checkpoints abort repeatedly. | Hung checkpoints hold resources and delay recovery. |
| **Min pause** | Minimum rest between consecutive checkpoints | Short pause packs checkpoints tightly and spikes load. | Long pause reduces snapshot frequency and increases potential replay. |
| **Max concurrent checkpoints** | Checkpoints permitted simultaneously | Too many overlapping checkpoints spike I/O, memory, and contention. | Too low blocks new checkpoints behind stalled prior ones. |
| **Retention** | Completed checkpoints retained | Too few fallbacks if newest snapshot is corrupted. | Consumes storage and metadata; slows cleanup. |
| **Source retention** | Duration source retains replayable logs | Data may expire before recovery/catch-up finishes. | Costs storage while expanding recovery windows. |

### Estimating recovery point objective

Replay volume spans from the **checkpoint cut** to failure time, not from when checkpoint upload finished. For example, if a checkpoint cuts at `t=0`, finishes uploading at `t=10s`, and crashes at `t=30s`, source/operators must restore and replay roughly 30 seconds of post-cut progress—even though the upload finished only 20 seconds prior. Under steady checkpoints, replay tracks roughly interval plus checkpoint duration; missed checkpoints, rising source lag, or delayed barriers widen it further. These are time-based estimates; for variable-rate sources, measure actual offset/record counts.

### Checkpoint duration and backpressure

Checkpoint duration spans barrier propagation/alignment, state snapshotting, async uploads, and coordinator completion. If duration persistently approaches the interval, new checkpoints fail to start or get throttled by concurrency limits. Monitor individual phases rather than total duration alone.

## 16. State backends and checkpoint storage

State backends manage how operator state is stored, accessed, and snapshotted. Checkpoint storage stores files/handles and metadata for later restoration. They may reside on the same system or separately.

| Model | How state is stored | Characteristics |
| --- | --- | --- |
| **Heap state** | Objects in worker memory | Fast access; snapshots add GC pressure and copy/serialization overhead. |
| **Embedded key-value state** | State in local databases like LSM trees | Suits large state; snapshots can leverage immutable/SST files. |
| **Remote state service** | State hosted outside workers | Decouples compute from state; adds network latency and operational dependencies. |

Checkpoint storage can be a distributed filesystem, object store, or durable storage service. Verify durability, metadata consistency, encryption, access controls, retention, and cross-worker/region readability.

### Atomic publication of checkpoints

A standard pattern writes state files to temporary/immutable locations first, then writes a manifest/completion metadata record last. Restores use only completed manifests. If a process crashes mid-upload, incomplete checkpoints are ignored and orphaned files are cleaned up later.

Never overwrite the latest checkpoint in place while restores might read it. Using checkpoint IDs/versions and immutable paths prevents readers from seeing mixed old/new files.

### Incremental snapshots and shared files

Incremental checkpoints reference state files from earlier checkpoints. When purging old checkpoints, storage garbage collection must know which files remain referenced by retained checkpoints. Deleting base files prematurely breaks restores of newer checkpoints whose manifests still look intact.

## 17. Testing failures and consistency

Checkpoint/recovery requires active fault injection at boundaries, not just normal-run tests.

### Failure injection matrix

| Injection point | What to verify |
| --- | --- |
| Before source emits barrier | Restores prior checkpoint; subsequent inputs replay. |
| After source offset snapshot, before operator snapshot | Incomplete checkpoint is never selected for restore. |
| While aligned barrier waits on slow input | Checkpoint times out/aborts and job continues or retries per policy. |
| Mid-upload of state files | Partial checkpoint never marks complete; orphaned files clean up. |
| After sink prepare, before checkpoint complete | Recovery locates pending transaction and aborts/commits accurately. |
| After checkpoint complete, before sink commit notice | Transaction completes during coordinator recovery. |
| After sink commit, before external source offset ack | Replay produces zero duplicate effects. |
| During incremental checkpoint restore | All shared state files and deltas load at matching versions. |
| Across serializer/schema changes | Restores succeed via migration or fail cleanly with compatibility error. |

### Invariants to check

Post-recovery, verify:

- Every source record in committed scope reflects once in state/output per chosen semantics.
- Source next offset matches state applied before the cut.
- No channel records are dropped or duplicated by the barrier/snapshot protocol.
- Timers and watermarks neither regress nor jump inconsistently relative to the checkpoint.
- Sinks expose only outputs from committed checkpoints; pending transactions eventually resolve.
- Restoring the same checkpoint with deterministic inputs yields the same logical outcome.

### Checking with sequence IDs

In small tests, tag inputs with contiguous sequence IDs, then compare processed ID sets against expected IDs after recovery. Verify both count and uniqueness: checking total record counts alone misses cases where one record duplicates while another drops.

## 18. Metrics and alerts

| Metric | Meaning |
| --- | --- |
| `checkpoint_duration_seconds{job}` | Total time from trigger to completion/abort. |
| `checkpoint_alignment_seconds{operator}` | Time spent waiting on barrier alignment. |
| `checkpoint_snapshot_bytes{job}` | State/channel bytes snapshotted. |
| `checkpoint_upload_seconds{backend}` | Time spent writing state to storage. |
| `checkpoint_failures_total{reason}` | Checkpoint failures by reason. |
| `checkpoint_last_completed_timestamp{job}` | Timestamp of most recent completed checkpoint. |
| `checkpoint_restore_duration_seconds{job}` | Restore duration after failure. |
| `checkpoint_replay_records_total{source}` | Records replayed after restore. |
| `checkpoint_unaligned_buffer_bytes{job}` | In-flight buffer bytes inside unaligned snapshots. |
| `sink_pending_transactions{sink}` | Prepared transactions awaiting commit/abort. |
| `source_lag_records{source}` | Gap between source head and processed position. |

Alert when checkpoints repeatedly time out/fail, last completed checkpoint grows stale, alignment duration climbs, state size spikes anomalously, pending sink transactions stall, or source retention approaches exhaustion before catch-up.

Never put `checkpointId`, record IDs, or customer IDs into high-cardinality metric labels. Restrict labels to job/operator/source/sink and bounded failure reasons.

## 19. Checkpoint/recovery design workflow

1. **Define failure model:** process crashes, worker loss, network partitions, storage outages, or coordinator restarts.
2. **Inventory state:** source positions, operator/keyed state, timers, watermarks, channel data, and sink transactions.
3. **Select consistency protocol:** aligned vs. unaligned; define barriers and in-flight data semantics.
4. **Select state backend/storage:** durability, incremental snapshots, retention, and access controls.
5. **Define sink guarantees:** transactions, idempotent upserts, deduplication, or at-least-once.
6. **Define recovery points:** what constitutes completion, where source replay begins.
7. **Define compatibility:** serializer/schema versions, operator identities, and state migrations.
8. **Configure cadence/timeouts/retention:** balance overhead, replay volume, storage, and recovery SLAs.
9. **Failure-injection tests:** inject crashes across every boundary and verify post-restore invariants.
10. **Observe:** monitor duration, alignment, bytes, failure reasons, replay counts, pending transactions, and catch-up lag.

## 20. Self-check exercises

**Q1.** An operator applied record offset 41 to state. The checkpoint saved post-41 state alongside `nextOffset=41`. What happens if the connector interprets that as the next record to read?

**Answer:** Record 41 will be re-read and potentially applied twice. If state already includes record 41, next offset must be `42` under next-to-read semantics.

**Q2.** Why doesn't snapshotting operator states at two independent timestamps guarantee a consistent snapshot?

**Answer:** Records can be in flight between operators. The snapshot may show upstream having sent while downstream has not received without saving channel records, causing data loss on restore. You need a consistent cut via barriers/alignment or snapshotting in-flight buffers.

**Q3.** In an aligned checkpoint, input A's barrier arrives before input B's barrier. What does a join operator typically do?

**Answer:** It pauses consuming post-barrier records on A, keeps processing B until B's barrier arrives, then snapshots state and forwards the barrier. This forms a consistent boundary across inputs.

**Q4.** How do unaligned checkpoints cut alignment delays, and at what cost?

**Answer:** They snapshot in-flight channel buffers alongside operator state instead of waiting for every input to align. Checkpoints grow larger and restores must reload buffered transit data.

**Q5.** A sink wrote output before its checkpoint completed. If the job crashes and replays, how do you avoid duplicate effects?

**Answer:** Bind transactions to checkpoints and commit only upon completion, or use idempotent/deduplicating sinks keyed by event ID/version. Direct unprotected writes risk duplicates.

**Q6.** Checkpoint files finished uploading, yet the coordinator hasn't recorded completion metadata. Can you restore from it?

**Answer:** Not under standard protocols. Only checkpoints confirmed complete are valid recovery points; files from incomplete checkpoints must be ignored or cleaned up.

**Q7.** Why must watermarks and timers be snapshotted alongside window state?

**Answer:** If watermarks or timers diverge from state, windows fire or expire at wrong times post-restore, producing missing/duplicate outputs or misclassifying late events.

**Q8.** An incremental checkpoint references files from an older checkpoint. Can you delete the older checkpoint immediately once the newer one completes?

**Answer:** Only after garbage collection confirms shared files are no longer referenced by any active/retained checkpoint. Deleting still-referenced base files breaks restores of newer checkpoints.

**Q9.** Does exactly-once mean tasks never execute twice?

**Answer:** No. Tasks can re-execute after failures. Exactly-once governs observable effects within the guaranteed scope; consistent state/offsets plus sink transactions or idempotency ensure retries produce no duplicate effects.

## Key takeaways

- **Checkpoints are consistent graph snapshots**, not isolated serializations of one operator's state.
- **Source positions and operator state must describe the same cut**; offset skew causes duplicates or data loss.
- **Checkpoint barriers** mark logical boundaries; aligned checkpoints wait for barriers from all inputs, while unaligned checkpoints also snapshot in-flight buffers.
- **Channel state, watermarks, and timers** are essential when graphs carry transit records or event-time logic.
- **Only completed checkpoints are restorable**; partial writes are never valid recovery points.
- **Exactly-once effects** require coordinating source replay, operator state, and sink commits/idempotency; tasks still re-run.
- **Two-phase commit** prepares sink transactions first and commits after checkpoint completion; recovery must resolve pending transactions.
- **Schema/serializer versions, state backends, and retention** determine whether checkpoints remain restorable across deploys and outages.
- **Failure injection** across every boundary catches duplicates, data loss, and transaction leaks before production.

When designing recovery, answer **which records are reflected in state, where sources resume reading, where transit records live, and whether external outputs committed**. Only when all four reference a single completed checkpoint can a pipeline resume with consistent data and state.
