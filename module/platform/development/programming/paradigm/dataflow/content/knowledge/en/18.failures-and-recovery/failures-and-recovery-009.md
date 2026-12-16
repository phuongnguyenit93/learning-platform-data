# Recovering from Checkpoints and Handling Replayed Data

A dataflow pipeline can run for long durations, hold keyed state, read from multiple partitions, and write outputs to external systems. When a worker fails, the system must resume from a point where read data, updated state, and committed outputs align. Simply restarting a process without restoring accurate progress causes the pipeline to skip events, double-process records, or emit inconsistent results.

A **checkpoint** is a consistent snapshot of progress and state at a logical point in time. During recovery, the runtime loads the latest valid checkpoint, rewinds sources to matching positions, restores operator state, and reprocesses data not yet included in the committed checkpoint. Data re-read during this process is called **replayed data**.

This lesson belongs to the **Failures and Recovery** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on checkpoint barriers, source offsets, operator state, sink commits, aligned/unaligned checkpoints, replay, duplicate handling, restoration, and schema evolution.

## 1. Why are checkpoints needed?

Suppose a pipeline has this graph:

```mermaid
flowchart LR
    S["Source / broker"] --> P["Parse + validate"]
    P --> A["Keyed aggregate"]
    A --> J["Join / enrich"]
    J --> K["Sink / database"]
```

The aggregate operator maintains sums per account. After reading 10 million events, the worker has updated state across millions of keys. If the worker stops and simply restarts from the beginning, the system wastes time recomputing everything and risks emitting duplicate outputs. If the worker resumes from the latest offset with empty state, prior events already summed are missing from state.

Checkpoints combine **input positions** with **processing state** to establish a recovery point:

- How far has the source read?
- Which events are reflected in operator state?
- How is data sitting between operators handled?
- How far have sink outputs committed?

A checkpoint is not merely a RAM dump. It is a coordination protocol across dataflow components recording a resumable execution point.

## 2. What does a consistent snapshot contain?

A distributed checkpoint typically persists or identifies:

| Component | Contents |
| --- | --- |
| Source progress | Offsets, sequence numbers, cursors, or read positions per partition |
| Operator state | Keyed state, operator state, timers, window state, aggregates, and metadata |
| Channel/in-flight state | Events emitted by upstream but not yet processed downstream, if required by protocol |
| Logical progress | Checkpoint ID, epoch/barrier, watermark/frontier, or equivalent progress marker |
| Sink transaction state | Open transactions, pre-committed transactions, or commit markers |
| Metadata | Job/operator identities, parallelism, state schemas/versions, and snapshot references |

Not every runtime stores all items in one file. Some reside at sources, state backends, or sinks; checkpoint metadata links them into a single logical recovery point.

### Consistent cut

A consistent snapshot must never record one side of a message while omitting the other. Examples:

- Source offset saved after event E, while operator state snapshot ran before E applied. Post-restore, the source starts past E while state lacks E; the event is lost from results.
- Operator state includes E, while source offset saved before E. Post-restore, the source replays E and adds E a second time; results duplicate.

Checkpoint barriers and channel state help runtimes establish a consistent cut across the entire graph.

## 3. How do checkpoint barriers work?

In barrier-based checkpointing, a coordinator instructs sources to emit a barrier carrying a checkpoint ID. Barriers flow inline with data records and mark boundaries between pre-checkpoint and post-checkpoint data.

```mermaid
flowchart LR
    S["Source"] -->|"events"| A["Operator A"]
    A -->|"events + barrier"| B["Operator B"]
    B --> K["Sink"]
    C["Checkpoint coordinator"] -. "trigger checkpoint 42" .-> S
    S -. "barrier 42" .-> A
```

General workflow:

1. Coordinator triggers checkpoint N.
2. Sources record matching offsets/sequences and inject barrier N into each output channel.
3. Operators receive barriers across input channels following runtime alignment rules.
4. Operators snapshot state at the checkpoint boundary.
5. Barriers propagate downstream.
6. Sinks record matching transaction/output status.
7. Coordinator marks the checkpoint complete once all required components acknowledge.

Barriers are not business events and never appear in user outputs. They are control markers coordinating operator snapshots.

### Barriers vs. watermarks

| Barrier | Watermark |
| --- | --- |
| Marks checkpoint/epoch boundaries | Tracks event-time progress |
| Triggers state and source-progress snapshots | Triggers windows and late-event logic |
| Carries checkpoint ID or control metadata | Carries logical timestamps |
| Coordinates recovery consistency | Coordinates data-time progression |

Watermarks never replace checkpoint barriers. Pipelines often require both: watermarks to govern window firing, checkpoints to recover state and progress after failures.

## 4. Aligned checkpoints

In aligned checkpoints, an operator waits for barriers from all input channels before snapshotting and forwarding barriers. When one input delivers its barrier first, the operator pauses consuming records on that channel while continuing to process unaligned channels.

```mermaid
flowchart TD
    A["Input 1: barrier N arrives"] --> W["Wait for other inputs"]
    B["Input 2: events before barrier"] --> W
    W --> C["Input 2: barrier N arrives"]
    C --> S["Snapshot operator state"]
    S --> F["Forward barrier N"]
```

Alignment guarantees the operator snapshots right after processing all pre-barrier records across every input. It works well when channels stay roughly balanced and buffers hold waiting data.

### Cost of alignment

If one input lags, the operator may wait a long time:

- The fast input's barrier arrives early;
- The fast input blocks or buffers;
- The slow input keeps draining pre-barrier records;
- Checkpoints finish later;
- Queues and backpressure can build up.

This wait is called alignment time. Prolonged alignment can cause checkpoints to time out even while operators are actively processing events.

## 5. Unaligned checkpoints and channel state

Unaligned checkpoints allow snapshotting before barriers fully align. The runtime saves both operator state and in-flight records sitting in channels/buffers so execution can resume cleanly later.

```mermaid
flowchart LR
    A["Fast input"] -->|events in flight| C["Operator"]
    B["Slow input"] -->|barrier delayed| C
    C --> S["Snapshot operator + channel state"]
    S --> R["Restore state and buffered events"]
```

Advantages:

- Cuts alignment wait times when one input lags;
- Helps checkpoints complete under backpressure;
- Useful for pipelines with large network channel backlogs.

Trade-offs:

- Snapshots grow larger because they include channel state;
- Restores must reload in-flight records;
- Checkpoint storage and network I/O increase;
- Not every runtime or configuration supports identical behavior.

Aligned and unaligned are two checkpointing strategies, not different correctness tiers. Both must uphold consistent cuts per runtime protocol.

## 6. Source offsets and replay positions

Source progress is normally persisted per partition:

```text
Checkpoint 42:
  topic=orders, partition=0, nextOffset=1201
  topic=orders, partition=1, nextOffset=987
  topic=orders, partition=2, nextOffset=1450
```

Offsets here represent the next position to read. Some APIs store the last processed offset instead of the next offset; know your source connector's exact convention to prevent off-by-one bugs.

On restore:

1. Read checkpoint metadata.
2. Restore matching source partition assignments.
3. Seek or resume each partition at its stored offset.
4. Restore operator state corresponding to those exact offsets.
5. Resume reading events not yet part of the committed checkpoint.

### Why not use the broker's latest offset?

The broker's latest offset may lie far ahead of what operator state has processed. Seeking to latest skips events accepted by the broker that were never reflected in the state snapshot.

Conversely, seeking too early without deduplication/transactions replays events already reflected in state and sinks, applying them twice.

### Bounded vs. unbounded sources

For files or batch sources, checkpoints save file positions, record indices, or split progress. For unbounded streams, sources typically persist per-partition offsets/sequences and resume consuming on recovery. Source connectors must ensure saved positions remain replayable within source retention.

If source data expired past retention before restore, checkpoints alone may be insufficient. Retain raw event archives or maintain processes to rebuild from durable copies.

## 7. Snapshotting and restoring operator state

Operator state may include:

- Keyed state by `accountId`/`customerId`/`deviceId`;
- Operator list/union state;
- Window contents, aggregates, and timers;
- Processed deduplication keys or sequences;
- Caches/metadata affecting correctness;
- State migration/version metadata.

When snapshotting, the runtime records mappings linking state to operator identity, partitions, and key groups. When parallelism changes, state may redistribute across new workers.

### Synchronous vs. asynchronous snapshots

Some runtimes split snapshotting into:

1. Capturing/pinning a consistent point-in-time state view;
2. Resuming event processing;
3. Persisting the snapshot to durable storage in the background.

This cuts operator blocking time, provided the state backend supports copy-on-write or equivalent immutable handles. If background writing fails, the checkpoint must not be marked complete.

### Incremental checkpoints

Instead of rewriting full state every time, incremental checkpoints write only changes while referencing prior segments/snapshots. This reduces I/O for large state at the expense of metadata and lifecycle complexity:

- Old segments must stay while newer checkpoints still reference them;
- Deleting old checkpoints must not purge shared segments still in use;
- Restores require the full chain of files/manifests;
- Storage corruption in a shared segment can break multiple checkpoints.

## 8. Sink commits and preventing duplicate writes

Checkpointing sources and operators does not automatically guarantee single sink side effects. Suppose a worker sends output O to a database, the database commits, and the response drops. The worker times out and cannot tell whether O committed.

If the worker retries O against a non-idempotent sink, output writes twice.

### At-least-once vs. exactly-once

| Semantics | Meaning | Risk |
| --- | --- | --- |
| At-most-once | Each event is tried at most once | Events can be lost on failures |
| At-least-once | Unconfirmed events may be replayed | Outputs may process/write twice |
| Exactly-once effect | Observed sink state matches applying each event once | Requires end-to-end transactions/idempotency and recovery protocol |

Exactly-once does not mean every code function runs only once. After failures, operators can re-run; what must hold is that committed state/output reflects single application per contract.

### Two-phase commit at sinks

A transactional sink coordinates with checkpoints along these lines:

1. **Begin transaction:** open a transaction tied to a checkpoint/epoch.
2. **Write:** stream outputs into the open transaction.
3. **Pre-commit:** on barrier arrival, flush and prepare commit without making outputs visible.
4. **Checkpoint complete:** coordinator confirms the snapshot is durable.
5. **Commit:** sink commits the matching transaction.
6. **Recover:** on worker restart, sink inspects pending transactions and commits/aborts against completed checkpoints.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant S as Source/Operator
    participant K as Transactional Sink
    C->>S: Trigger checkpoint N
    S->>K: Write outputs in transaction N
    S->>K: Pre-commit N
    S-->>C: Snapshot complete
    C->>K: Notify checkpoint N complete
    K->>K: Commit transaction N
```

This is a conceptual model. Specific runtimes and connectors may implement different protocols, yet all must bind transactions to checkpoints and recover commit status reliably.

### Idempotent sinks

When a sink lacks distributed transactions, use idempotency keys/versions:

- Assign stable event IDs;
- Write outputs using unique keys or upserts;
- Store versions/sequences and accept only newer revisions;
- Combine output writes and dedup markers in one database transaction when possible.

For example, `INSERT ... ON CONFLICT DO UPDATE` by event ID prevents retries from adding extra rows. However, if outputs increment a balance, you must persist processed event IDs and update the balance atomically; upserting an event log alone does not stop aggregates from double-counting.

## 9. Replay: what happens after restore?

Replay is re-reading events from a source or log after restoring a checkpoint. Replay is normal behavior in fault-tolerant systems, not an error by itself.

Example:

```text
Checkpoint 42:
  source nextOffset = 1201
  account A balance = 500
  sink committed through checkpoint 42

Failure occurs while processing offsets 1201..1210

Restore checkpoint 42:
  restore balance = 500
  seek source to offset 1201
  replay 1201.. and continue
```

Events from offset 1201 onward are re-read because they were not included in checkpoint 42. If sinks commit strictly by checkpoint, matching uncommitted outputs abort or rely on idempotency so replay produces exact results.

### Where can duplicates come from?

- Sources re-emitting events due to uncommitted offsets;
- Network retries resending messages;
- Operator callbacks retrying after timeouts;
- Sinks committing while acknowledgements vanish;
- DLQ replays feeding old events back into the main path;
- A fresh job reprocessing an overlapping batch/source range.

Not every duplicate can be eliminated at the source. Operators and sinks need identity/version strategies matching business semantics.

## 10. Safe replay and idempotency

An idempotent operation yields the same observable result when applied repeatedly with the same identity/version.

Examples:

| Operation | Idempotent? | Conditions |
| --- | --- | --- |
| Writing events by unique `eventId` | Potentially | Proper unique constraint or upsert |
| Adding 100 to balance | No | Retries add repeatedly |
| Upserting order status by version | Potentially | Older versions never overwrite newer ones |
| Sending email | Usually no | Needs outbox/idempotency or sender dedup |
| Writing snapshots by checkpoint ID | Potentially | Unique checkpoint ID and atomic write |

### Deduplication state

An operator may track processed event IDs:

```text
if eventId not in processed:
    apply event to state
    add eventId to processed
else:
    skip duplicate
```

Checking the ID and mutating state must be atomic or share a transaction. Recording `processed` before updating state risks skipping events if a crash intervenes. Updating state before recording `processed` risks double-applying on replay.

Dedup state also needs TTL/retention. Purging event IDs too soon allows old replays to apply again. Base retention on replay horizons, source retention, and business requirements.

### Per-key sequence/version

For per-account or per-order state, monotonically increasing sequences detect stale records and gaps:

```text
Current version: 17
Incoming version: 18 -> apply
Incoming version: 18 -> duplicate, skip
Incoming version: 16 -> stale, reject/reconcile
Incoming version: 20 -> gap at 19, wait or reconcile
```

Versions must come from an authoritative source with clear semantics. Avoid relying on producer wall-clock timestamps as sequences when clocks can skew or collide.

## 11. State recovery and schema evolution

Checkpoints created by old code versions may be loaded by new code versions after deploys. If state structures change, restores can fail or misinterpret data.

### Common schema changes

- Adding a new field with a default;
- Renaming a field;
- Changing numeric types or collection types;
- Changing key serializers;
- Changing state encoding;
- Splitting/merging operators or changing operator identities;
- Changing key partitioning or key-group mappings.

### Compatibility strategies

1. Use serializers with explicit schema versions.
2. Define defaults and migrations for new fields.
3. Preserve backward/forward compatibility as supported by the runtime.
4. Test restoring old checkpoints with new binaries prior to rollout.
5. Use savepoints/exported snapshots for controlled upgrades.
6. Retain old checkpoints while rollbacks remain possible.

Never alter serializers or key schemas arbitrarily while live state exists. Seemingly minor changes can prevent the runtime from locating or decoding legacy keyed state.

### Checkpoints vs. savepoints

Terminology varies by platform, though differences typically include:

| Checkpoint | Savepoint |
| --- | --- |
| Automatic recovery after failures | Intentional snapshot for deploys, upgrades, or job moves |
| Often runtime-managed and pruned per retention | Typically kept longer per operational policy |
| Tuned for frequent recovery | Tuned for controlled lifecycle operations |

Verify your specific runtime's semantics. Never assume all systems store, upgrade, or prune checkpoints and savepoints identically.

## 12. Choosing checkpoint interval and retention

Checkpointing too often raises I/O, CPU, and metadata overhead. Checkpointing too rarely increases replay volume and can stretch recovery.

A simple rule of thumb:

\[
Recovery\ replay\ window \approx Checkpoint\ interval
\]

If checkpoints succeed every 60 seconds and a failure occurs right before the next checkpoint, the system may replay nearly one minute of data on top of restore and backlog drain time.

### Factors to weigh

- State size and state mutation rate;
- Checkpoint duration and storage throughput;
- Source retention and replay capability;
- Sink transaction timeouts;
- Recovery time objective (RTO);
- Recovery point objective (RPO);
- Failure frequency and replay tolerance;
- Number of checkpoints needed for rollback.

### RTO and RPO

- **RPO:** maximum progress/data acceptable to reprocess or lose under the designed failure scenario.
- **RTO:** elapsed time from failure onset until the pipeline runs stably again.

In replayable pipelines with consistent checkpoints, RPO corresponds to uncheckpointed progress since the last checkpoint; uncheckpointed inputs are re-read rather than lost. RTO spans detection, snapshot download, state restore, backlog replay, and sink catch-up.

Do not measure checkpoint completion time alone. Measure restore duration, replay throughput, and time to catch up to real time.

## 13. Failures during checkpointing

Checkpoints can fail due to timeouts, unavailable storage, worker crashes, excessive barrier alignment, or state serialization errors.

When checkpoint N fails:

- Never mark N as completed;
- Never prune the latest valid completed checkpoint;
- Abort or clean up sink transactions bound to N per protocol;
- Continue running from the prior checkpoint if runtime permits;
- Trigger a fresh checkpoint once the cause resolves.

If a checkpoint uploads partial files, commit manifests/metadata must prevent the runtime from treating partial snapshots as valid. Storage needs atomic manifest publication or commit markers.

### Checkpoint timeouts

Timeouts can stem from high alignment waits, oversized state snapshots, slow disk/network storage, operators blocked on external calls, backpressure stalling barriers downstream, or hung tasks/long GC pauses.

Increasing timeouts can let legitimate heavy-state workloads finish, yet it will not fix unbounded state, network saturation, or deadlocks. Break down checkpoint duration by phase and operator.

## 14. Restore, rescale, and topology changes

Restoring at identical parallelism typically maps state straight back to matching tasks. Changing parallelism requires redistributing keyed state across key groups or partition assignments.

Ensure:

- Operator identities stay stable or have migration mappings;
- State redistributes accurately across keys/partitions;
- Source partition assignments match checkpointed source progress;
- Timers and watermarks restore properly;
- In-flight events are neither lost nor doubled;
- Old sink transactions commit/abort cleanly;
- Two workers never inadvertently own the same state/keys concurrently.

If topology or schema changes make a checkpoint unrestorable, use a migration job, savepoint, or rebuild state from historical logs. Never delete old checkpoints until the new deployment restores cleanly.

## 15. Java 17 example: modeling checkpoints and replay

This example illustrates the pieces that must coordinate. It is a simplified single-process model, not a substitute for a distributed runtime's checkpoint protocol.

```java
import java.util.Map;

record Checkpoint(
    long checkpointId,
    Map<String, Long> sourceOffsets,
    Map<String, Long> balances,
    long sinkCommittedCheckpoint
) {}

final class AccountProcessor {
    private final Map<String, Long> balances = new java.util.HashMap<>();

    void apply(String accountId, long delta) {
        balances.merge(accountId, delta, Math::addExact);
    }

    Map<String, Long> snapshot() {
        return Map.copyOf(balances);
    }

    void restore(Map<String, Long> snapshot) {
        balances.clear();
        balances.putAll(snapshot);
    }
}
```

Creating a checkpoint from state and source progress:

```java
Map<String, Long> offsets = Map.of(
    "orders-0", 1201L,
    "orders-1", 987L
);

AccountProcessor processor = new AccountProcessor();
processor.apply("A-1", 500);

Checkpoint checkpoint = new Checkpoint(
    42L,
    offsets,
    processor.snapshot(),
    42L
);
```

Restoring and replaying:

```java
AccountProcessor recovered = new AccountProcessor();
recovered.restore(checkpoint.balances());

long nextOffset = checkpoint.sourceOffsets().get("orders-0");
System.out.println("Resume orders-0 at " + nextOffset);

// Source adapter seeks to nextOffset and emits uncommitted events again.
// Sink adapter must coordinate commit or use idempotency keys.
```

In real deployments, source offsets, operator snapshots, and sink commits must never be captured via three separate uncoordinated calls. They must bind together via barrier/transaction protocols so checkpoints capture one consistent cut.

`Map.copyOf` yields an immutable map snapshot, yet nested mutable value objects require deep copying or proper serializers. Since this example uses `Long`, values are immutable.

## 16. Failure recovery workflow

A general recovery workflow:

1. **Detect:** detect task/worker/job failure and identify the latest completed checkpoint.
2. **Fence:** stop stale workers from writing outputs or mutating state after ownership transfers.
3. **Load metadata:** read checkpoint manifest, operator identities, source offsets, and sink transaction metadata.
4. **Restore state:** load keyed/operator/channel state and timers.
5. **Restore sources:** assign partitions and seek exact offsets/sequences.
6. **Resolve sinks:** commit/abort pending transactions or activate idempotency/dedup protocols.
7. **Replay:** reprocess data not yet checkpointed/committed.
8. **Resume:** reopen admission and resume backpressure-aware processing.
9. **Verify:** check outputs, source lag, state invariants, and new checkpoints.

### Fencing old workers

During failover, a stale worker may not realize it lost ownership and keep emitting outputs. Use fencing tokens, lease epochs, or generation IDs so sinks and state stores reject writes from obsolete owners.

For example, worker generation 7 is replaced by generation 8. Once generation 8 acquires ownership, sinks must reject writes tagged generation 7. Without fencing, two workers can write concurrently across a network partition.

## 17. Testing and observing replay

Critical test cases:

| Scenario | What to verify |
| --- | --- |
| Worker crashes before checkpoint | Restores prior checkpoint and replays subsequent data |
| Worker crashes after snapshot, before checkpoint complete | Partial snapshot is not treated as committed |
| Sink commits but ACK is lost | Recovery produces no duplicate outputs |
| Source offset diverges from state | Verify zero skipped or double-applied records |
| Checkpoint storage unavailable | Checkpoint fails loudly; older checkpoint stays usable |
| Aligned checkpoint meets slow input | Alignment time/timeouts are observable |
| Unaligned checkpoint under large backlog | Channel state size and restore duration stay reasonable |
| Schema changes | Old checkpoint restores/migrates or deploy fails safely |
| Parallelism changes | Keyed state redistributes accurately |
| Old worker returns after failover | Fencing blocks stale writes |
| DLQ replay | Event IDs/versions prevent duplicates |

Metrics to monitor:

- Checkpoint ID, success/failure, duration, size, and age;
- Alignment duration, barrier travel time, and channel state bytes;
- Restore duration, state load throughput, and replayed record count;
- Source offsets/lag before and after recovery;
- Pending/pre-committed/committed/aborted sink transactions;
- Duplicates detected, idempotency hits, and version conflicts;
- Time to catch up to real time after replay;
- State size, schema version, and migration failures.

### Post-recovery reconciliation

Do not merely verify that the job shows `RUNNING`. Compare source events read against events processed/committed, totals/sums or business invariants across the same snapshot window, filtered duplicates, DLQ counts, sink transaction/checkpoint IDs, source lag, and catch-up throughput.

When events replay, confirm they reprocessed intentionally rather than from broken offset/commit handling. Reconcile across matching epochs/windows to avoid comparing skewed snapshots.

## 18. Common design pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Snapshotting state without source progress | Restore skips or replays wrong ranges | Checkpoint source positions and operators consistently |
| Committing offsets before durable state | Worker crashes lose events | Commit per checkpoint protocol |
| Restoring sources at latest instead of checkpoint offset | Skips events missing from state | Seek exact checkpointed positions |
| Replaying into non-idempotent sinks | Duplicate side effects | Transactions, event IDs, or versioned upserts |
| Treating checkpoints as automatic exactly-once | External sinks can still duplicate | Coordinate sink commit protocols |
| Pruning old checkpoints too early | Loses rollback/restore paths | Retain per policy and verify new checkpoints |
| Dropping channel state under unaligned checkpoints | In-flight events lost or duplicated | Restore channel state per runtime protocol |
| Changing serializers/key schemas without migration | Old state unreadable or misdecoded | Versioning and compatibility tests |
| Missing fencing on old workers | Stale workers keep writing | Leases, generations, or fencing tokens |
| Checking only job `RUNNING` post-restore | Misses data loss or duplicates | Reconcile sources, state, sinks, and replays |

## 19. Self-check exercises

**Q1.** Why must checkpoints link source offsets with operator state?

*Answer:* If offsets outrun state, events are skipped; if offsets lag behind state, already-applied events replay and double-count.

**Q2.** How do checkpoint barriers differ from watermarks?

*Answer:* Barriers mark snapshot boundaries for recovery; watermarks measure event-time progress for windows and late-event handling.

**Q3.** What must aligned checkpoints wait for at multi-input operators?

*Answer:* Barriers from every input channel must arrive at the checkpoint boundary before snapshotting and forwarding barriers.

**Q4.** What extra data do unaligned checkpoints persist?

*Answer:* Channel/in-flight state—events sitting inside buffers or channels at snapshot time.

**Q5.** A sink committed, but its acknowledgement vanished. How do you make replay safe?

*Answer:* Use transaction/checkpoint commit protocols or idempotency keys/versions so retries never apply duplicate side effects.

**Q6.** Why must old workers be fenced after failover?

*Answer:* An old worker may not realize it lost ownership and continue writing. Fencing tokens/generations cause state stores or sinks to reject stale writes.

## Key takeaways

**Checkpoints are consistent snapshots of source progress, operator state, and sink commit progress.** Barriers mark snapshot boundaries; aligned checkpoints wait for inputs to align, while unaligned checkpoints persist channel state to cut waiting. On restore, the runtime loads state, restores source offsets, and replays everything outside the committed checkpoint.

Replay is a normal part of recovery. It creates duplicates unless sinks are idempotent or transactions coordinate cleanly. Use event IDs/versions, transactional sinks, checkpoint retention, schema migrations, and fencing; after restore, reconcile state, source progress, and outputs. A pipeline is truly recovered only when data is intact, side effects are free of unintended duplicates, and processing has caught up stably.
