# Replayable Sources, Read Positions, and Recovery Points

A distributed dataflow pipeline needs to know not only what data it is processing right now, but also **where to re-read data from after a failure**. When a worker dies mid-stream, a node restarts, or a cluster redeploys, the system must restore state and resume from an appropriate source position. If the read position advances past the saved state, events get skipped. If the read position rewinds too far without restoring corresponding state, events can be applied twice.

Three concepts work together:

- **Replayable source:** a source that retains data long enough and allows consumers to re-read from a known position.
- **Read position (cursor/offset):** a marker identifying the next record to read from the source.
- **Recovery point (checkpoint):** a consistent snapshot of source positions, state, and processing progress needed to resume computation.

A useful checkpoint must describe a consistent boundary: the snapshotted state reflects exactly the inputs applied prior to that boundary. On recovery, the source position must point to the exact next inputs matching that state.

This lesson belongs to the **Failures and Recovery** chapter of the DATAFLOW_PROGRAMMING module. It focuses on replay capabilities across source types, offset/cursor management, consistent checkpointing, multi-partition recovery, and coordinating sources with sinks to avoid data loss or duplicates.

## 1. Why must replayable sources and checkpoints go together?

Consider a pipeline reading payment events, summing totals per account, and writing results to a sink.

~~~mermaid
flowchart LR
    S["Replayable source"] --> P["Dataflow operators"]
    P --> ST["Operator state"]
    P --> O["Sink"]
    S --> CP["Checkpoint"]
    ST --> CP
    O --> CP
    CP --> R["Recovery"]
    R --> S
~~~

If a worker finishes event E10, updates the in-memory sum, and crashes before writing a checkpoint, the system cannot guess where to resume. It needs to know up to which event the latest durable state reflects.

Two failure cases:
- State snapshot reflects E10 while source position points back to E10: replaying E10 can credit the amount twice.
- Source position moved past E10 while state snapshot reflects only up to E9: recovery skips E10 and loses data.

Hence, read positions and state must be persisted inside the same logical checkpoint or a commit protocol guaranteeing alignment.

## 2. What is a replayable source?

A replayable source lets a consumer request data again starting from a stored cursor, offset, sequence, or position.

| Source type | Typical read position | Replay capability |
|---|---|---|
| Partitioned event log | Partition + offset | Re-readable within retention window and compaction policy |
| Sequential file | File identity + byte/record offset | Re-readable while file remains intact and unreplaced |
| Object storage | Object version + row/block cursor | Re-readable while object/version exists |
| Database CDC | LSN/binlog position/SCN or equivalent token | Re-readable while transaction logs are retained |
| Paginated API | Continuation token/page cursor | Depends on API keeping snapshots and valid tokens |
| Non-durable message queue | Queue delivery state | Often un-replayable once ACKed or deleted |
| Socket/live feed | Connection/session sequence | Typically requires external buffer or durable log to replay |

Not all sources are replayable. An API returning only live point-in-time responses cannot rewind. A file overwritten at the same path is no longer the same stream even with the same filename. A CDC log drops old LSNs once retention expires.

When designing recovery, determine:
- How long the source retains data.
- Whether cursors remain valid across restarts.
- Whether identical records can be re-read.
- Whether data can be compacted, mutated, or deleted.
- Whether a consistent snapshot can be read at a saved position.
- What happens if a cursor expires.

## 3. Read position: offsets do not always share the same semantics

A read position may represent:
- Offset of the last processed record.
- Offset of the next record to read.
- Next byte position in a file.
- Sequence number.
- Database log sequence number.
- API-issued continuation token.
- Position set across multiple partitions or source splits.

State the convention explicitly. In this lesson, examples use **next offset**: a value of 12 means record at offset 12 is the next record to read.

Some brokers number offsets from 0; some APIs return opaque cursors that cannot be incremented or subtracted. Never assume every offset is an integer you can bump by one.

~~~text
lastProcessedOffset = 11
nextOffset          = 12
~~~

If a checkpoint stores the last processed offset, restore must seek to that offset and skip it, or seek to the following offset. If a checkpoint stores the next offset, restore seeks straight to it. Either convention works when applied consistently.

### 3.1. Read positions must bind to source identity

Offset 120 only makes sense within a specific partition or log. Without source and partition identity, it is ambiguous.

A checkpointed source position might look like:

~~~json
{
  "sourceId": "payments-log",
  "topic": "payments",
  "partition": 3,
  "nextOffset": 120,
  "sourceEpoch": "log-generation-8"
}
~~~

`sourceEpoch` or version detects cases where a log was recreated, a file replaced, or a cursor belongs to an obsolete generation. For opaque API tokens, persist the token verbatim alongside source/version metadata rather than trying to parse or mutate it.

## 4. Single partition or multiple partitions?

In distributed systems, sources are usually split into multiple partitions or splits, each maintaining its own read position.

~~~mermaid
flowchart TD
    S["Partitioned source"] --> P0["Partition 0<br/>next offset 120"]
    S --> P1["Partition 1<br/>next offset 88"]
    S --> P2["Partition 2<br/>next offset 205"]
    P0 --> C["Checkpoint source positions"]
    P1 --> C
    P2 --> C
    C --> R["Restore each partition"]
~~~

A checkpoint must not store a single global offset when a source has independent partitions. It typically stores a map:

~~~text
sourcePosition = {
  partition-0: nextOffset 120,
  partition-1: nextOffset 88,
  partition-2: nextOffset 205
}
~~~

Offset 120 on partition 0 did not necessarily happen before offset 88 on partition 1. Offsets across independent logs cannot be compared to form a global total order. They form a vector of read positions, not a single global scalar.

If a split divides or merges during rebalancing, the source connector needs rules mapping old positions to new splits. Partition count or source topology changes must be recorded in checkpoint metadata.

## 5. A checkpoint is a computation snapshot, not just an offset

A complete checkpoint may include:
- Read positions for every source partition/split.
- Operator state, keyed state, and window state.
- Watermarks, timers, and trigger state.
- State versions/schemas.
- Sink progress or transaction metadata.
- Topology/operator identities and recovery metadata.
- Buffered/in-flight data when snapshot mode persists transit records.

~~~mermaid
flowchart TD
    subgraph Sources
      S1["Source A positions"]
      S2["Source B positions"]
    end
    subgraph Operators
      O1["Operator 1 state"]
      O2["Operator 2 state"]
      W["Watermark / timers"]
    end
    K["Checkpoint coordinator"]
    S1 --> K
    S2 --> K
    O1 --> K
    O2 --> K
    W --> K
    K --> CP["Durable checkpoint"]
~~~

Storing only offsets without state forces replaying from the beginning (or a distant anchor) to rebuild state. Storing only state without source positions leaves recovery blind as to where to resume reading.

Checkpoints must also identify graph/operator versions. If new code alters semantics or state schemas, restores require explicit compatibility or migration paths.

## 6. Consistent cut: state and source positions must reflect the same boundary

A distributed dataflow runs multiple operators concurrently. When a checkpoint begins, records may be in flight on network channels or queues between operators.

A **consistent cut** is a set of local snapshots that never contradicts causal message relationships: for example, a snapshot cannot record downstream as having processed a message while recording upstream as never having sent it, unless the in-flight message itself is captured appropriately.

Simply put:
- Source positions identify which inputs crossed the checkpoint boundary.
- Operator states reflect all inputs prior to that boundary.
- Messages emitted but not yet processed downstream follow the engine's snapshot protocol.
- Sink commits align with confirmed checkpoints.

If every operator snapshots state and sources commit offsets at arbitrary independent times, the snapshots will not align.

## 7. Checkpoint barriers and alignment

Many stream engines inject barriers or markers to mark checkpoint boundaries. Sources emit a barrier after an input position; barriers travel along the dataflow graph and operators forward them after processing pre-barrier records.

For multi-input operators, **aligned checkpoints** typically wait for barriers from all inputs before snapshotting state; earlier-arriving inputs pause or buffer post-barrier records while waiting.

~~~mermaid
flowchart LR
    A["Input A"] --> BA["Barrier A"]
    B["Input B"] --> BB["Barrier B"]
    BA --> W["Two-input operator"]
    BB --> W
    W --> CP["Snapshot state"]
~~~

Alignment establishes a crisp consistent boundary, though it can increase checkpoint duration under slow inputs or backpressure.

Some engines support **unaligned checkpoints** by snapshotting in-flight buffers directly to avoid waiting for barrier alignment. In return, checkpoints grow larger because they include buffered transit data.

Exact mechanics depend on the engine. Check whether checkpoints include in-flight data and at which boundary source positions are recorded.

## 8. Checkpoint barriers are not business events

A barrier is a runtime control marker—not a payment, order, or domain event. Operators must process barriers according to the checkpoint protocol rather than feeding them into business aggregates.

If a custom node filters or reorders barriers improperly, checkpoints can stall or corrupt state consistency. Custom operators must obey framework checkpoint APIs rather than treating barriers like regular records.

Similarly, watermarks and barriers serve distinct roles:
- Watermarks track event-time progress.
- Checkpoint barriers mark computation snapshot boundaries.
- Source offsets mark log/source positions.
- ACKs/commits mark protocol-level acknowledgments at sources or sinks.

Never conflate them.

## 9. Checkpoint cadence and recovery points

Systems typically checkpoint periodically. If the latest completed checkpoint is C10 and a worker crashes afterward, recovery reverts to C10 and replays inputs from the source positions saved in C10.

~~~mermaid
flowchart LR
    C9["Checkpoint C9"] --> E["Process more events"]
    E --> C10["Checkpoint C10"]
    C10 --> X["Crash"]
    X --> R["Restore C10"]
    R --> P["Replay from saved positions"]
    P --> C11["Next checkpoint C11"]
~~~

The interval between checkpoints governs:
- Volume of input to replay after a crash.
- Snapshot and storage overhead.
- Recovery duration.
- Amount of uncheckpointed progress lost/reprocessed.
- Pressure on source retention windows.

Checkpointing too frequently increases I/O, serialization, and coordination overhead. Checkpointing too rarely increases replay volume and recovery time. Tune intervals based on throughput, state size, source retention, and recovery objectives.

## 10. Recovery sequence: restoring in the right order

A typical recovery sequence:

1. Detect task/worker/job failure.
2. Select the latest valid completed checkpoint.
3. Restore topology and operator/partition mappings.
4. Restore operator state, timers, watermarks, and metadata.
5. Restore source positions for every split.
6. Recover or resolve sink transactions tied to the checkpoint.
7. Start sources from the saved next positions.
8. Replay post-checkpoint data.
9. Resume periodic checkpointing and monitor progress.

Never let sources resume from the broker's current latest position while operator state restores from an older checkpoint; doing so skips everything between the checkpoint and the head.

Likewise, never replay from the beginning into current live state without resetting/restoring state first; doing so double-counts historical inputs already embedded in state.

## 11. Source offset commits vs. engine checkpoint offsets

Some sources maintain external offset commits, such as consumer group offsets. Inside a stream engine, however, offsets stored inside checkpoints are often the source of truth for recovery.

Distinguish:
- **Fetched position:** how far the source reader has pulled.
- **Processed position:** how far operators have processed.
- **Checkpointed position:** position recorded in a completed checkpoint.
- **Externally committed position:** position pushed to external source metadata.

Never commit external positions past durable state/checkpoints if recovery relies on those external offsets; on crash, the source might refuse to redeliver inputs not yet saved in state.

A framework managing offsets in checkpoints may not need manual consumer offset commits at all. Follow connector semantics rather than adding ad-hoc commits outside the framework.

## 12. Replay from beginning, from checkpoint, or from a chosen position?

Common strategies:

| Strategy | Starting point | Purpose |
|---|---|---|
| **Restore latest checkpoint** | Most recent completed checkpoint | Standard failure recovery |
| **Restore named savepoint** | Operator-triggered snapshot | Upgrades, rollbacks, or job forks |
| **Replay from beginning** | Earliest retained position | State rebuilds or logic verification |
| **Replay from timestamp** | Position matching timestamp if supported | Analyzing a specific time slice |
| **Replay from explicit offset** | Operator-specified cursor | Debugging or controlled backfills |
| **Start from latest** | Tail of log at launch time | Ingesting fresh events, intentionally skipping history |

Replaying from the beginning does not guarantee the source still holds full history. Retention, compaction, file deletion, or CDC log pruning may have removed the earliest offsets.

When running a backfill concurrently alongside a live job, isolate output namespaces/versions or implement safe merging and deduplication. Letting both jobs write blindly to the same production sink risks duplicates or bad overwrites.

## 13. Source retention limits recoverability

A checkpoint is useful only if the source still retains the data required for replay, or an equivalent durable copy exists.

Suppose checkpoint C10 was taken at 10:00. The job fails at 15:00, yet the source only retains logs for 3 hours. If recovery needs to replay from 09:55, those offsets are gone. Options then become limited:
- A newer checkpoint still within retention is required.
- Rebuild from archives/backups if available.
- Initialize fresh state and backfill from another historical store.
- Explicitly document unrecoverable data gaps if no source copy remains.

Retention must exceed worst-case combined outage, detection, incident response, restore, and replay time with safety headroom. For CDC, align transaction log retention with checkpoint schedules and maintenance windows.

Never assume old offsets remain readable simply because a checkpoint file still exists.

## 14. Compaction and logs that no longer retain every record

A log may use compaction to retain only the latest value per key rather than full history. Replaying from an old offset on a compacted log may not return the original sequence of events.

Compaction works for rebuilding current per-key state in certain models, yet it cannot replace event history when auditing or replaying every intermediate transition is required. Distinguish:
- Append-only event log: keeps events across retention.
- Compacted changelog: drops superseded older records for the same key.
- Snapshot + changelog: builds state from a base snapshot then applies subsequent logs.
- Archive: keeps long-term history in separate storage.

Source connectors must document log semantics and supported replay modes. If exact replay of every side effect is required, a compacted topic alone may be insufficient.

## 15. Multiple sources: checkpoints hold a vector of positions

One job might consume a payment log, customer CDC, and an exchange-rate feed. No single scalar offset represents all of them.

~~~text
checkpoint = {
  paymentPartition0: nextOffset 120,
  paymentPartition1: nextOffset 88,
  customerCdc: LSN 0/16B6C50,
  rateFeed: sequence 9021,
  operatorState: ...,
  watermarks: ...
}
~~~

Together these form a progress vector. A consistent checkpoint ensures state reflects the matching prefix of each source at the snapshot boundary.

When sources are business-coupled, coordinated snapshots or shared transaction boundaries may be needed. For instance, if payment events reference customer versions and the payment snapshot is newer than the customer CDC snapshot, a join can observe combinations that never existed concurrently.

Sources do not always support global snapshots. Without them, define explicit semantics: eventual consistency, versioned joins, event-time alignment, or designating one authoritative source.

## 16. Database CDC: snapshot and log position must join seamlessly

A CDC connector typically begins with an initial table snapshot and then streams the transaction log. The boundary between snapshot and log must join cleanly so changes are neither missed nor duplicated.

Conceptual flow:
1. Anchor a database log position/LSN.
2. Read the table snapshot consistent with that position per database semantics.
3. Stream log changes starting right after that snapshot position.
4. Persist source positions in checkpoints.
5. On recovery, restore state/snapshot and resume the log from the saved position.

If the snapshot reads rows at a different logical point than the log boundary without a proper handshake, transactions can be dropped or doubled.

CDC connectors must use the database's native snapshot/stream handoff mechanisms. Never query row timestamps to guess an LSN.

## 17. Replay can create duplicates: source positions alone do not guarantee exactly-once

Intentional replay means inputs can be reprocessed. If a sink already received outputs before the checkpoint finalized, recovery can emit those outputs again.

Example:
1. Operator processes E5.
2. Sink writes output O5 successfully.
3. Worker crashes before the checkpoint past E5 completes.
4. Recovery restores the prior checkpoint and re-reads E5.
5. Sink may receive O5 a second time.

End-to-end exactly-once requires coordinating source, state, and sink. Common approaches:
- Transactional sinks bound to checkpoints.
- Two-phase commit: prepare first, commit upon checkpoint completion.
- Idempotent upserts by key/version or event ID.
- Deduplication state checkpointed alongside computation.
- Transactional outbox/inbox for external side effects.

Engine checkpoints alone do not make an arbitrary email API, HTTP call, or database write exactly-once.

## 18. At-least-once, at-most-once, and exactly-once in recovery

| Guarantee | Failure behavior | Conditions / trade-offs |
|---|---|---|
| **At-most-once** | Does not replay acknowledged input; may drop output on early commits | Lower latency, risks data loss |
| **At-least-once** | Replays uncheckpointed/unacked input; may duplicate output | Consumer/sink needs idempotency or dedup |
| **Exactly-once** | Each logical effect commits once within guarantee scope | Requires transactions or idempotent state/sink protocols and accurate recovery |

Specify exactly where exactly-once applies:
- Are source records applied once to state transitions?
- Is operator state updated once?
- Are sink transactions committed once?
- Are external side effects executed once?

An engine may provide exactly-once state processing while a custom non-transactional sink still produces duplicates. State guarantees by actual boundaries rather than broad labels.

## 19. Replay must be reproducible or controlled

If computations read random generators, wall clocks, mutable external services, or mutable configs, replaying the exact same event can produce a different result.

Examples:
- Currency conversion fetched from live API instead of the event-time version.
- Formulas reading current execution time instead of source timestamps.
- Random IDs regenerated after crashes.
- Lookup tables modified since initial execution.

To keep replays reliable:
- Embed necessary timestamps and versions inside events.
- Version configurations, models, and reference data.
- Separate pure transformations from side effects.
- Record seeds/random values if results must be reproducible.
- Use stable event IDs and idempotency keys.
- When necessary, persist input snapshots or key decision outputs.

Deterministic replay does not mean external systems never change; it means computation dependencies are pinned or versioned enough to reproduce outcomes.

## 20. Poison events and stuck read positions

A persistently failing record can stop a consumer from advancing past that offset. That is a poison event.

Handling options:
- Bounded retries with backoff.
- Quarantine into a dead-letter queue (DLQ) with source position, error, and payload/reference.
- Pause the partition for investigation.
- Controlled skip after auditing the decision and confirming business tolerance for data loss.
- Repair data and replay from the appropriate position.

Never silently bump offsets past poison events. Any skip requires audit trails, metrics, and reconciliation policies. If a partition pauses, other keys inside that partition suffer head-of-line blocking; weigh partitioning and quarantine strategies.

## 21. Watermarks, timers, and time-based state must also recover

Stream operators often hold window state, event-time timers, processing-time timers, and watermarks. Restoring aggregate values without watermarks or timers causes duplicate triggers, missed firings, or incorrect finalization.

Checkpoints for time-aware operators may need:
- Current watermark per input/partition.
- Registered timers and firing timestamps.
- Window state and allowed-lateness metadata.
- Trigger state such as counts or on-time fired flags.
- Idle partition metadata.
- Versions/sequences to separate late events from duplicates.

For processing-time timers, define downtime rules: do overdue timers fire immediately on restore, or recalculate from remaining duration? For event-time timers, watermarks restore from checkpoints and advance as sources replay.

## 22. Savepoints, checkpoints, and backups differ

| Concept | Purpose | Lifecycle |
|---|---|---|
| **Checkpoint** | Automatic failure recovery | Typically runtime-managed and auto-cleaned |
| **Savepoint** | Intentional snapshot for upgrades, migrations, or forks | Typically retained per operator policy |
| **Backup/archive** | Long-term data protection or disaster recovery | Governed by retention/backup policy |
| **Cache** | Accelerating computation | Recomputable and safely evictable |

A savepoint can bootstrap a new job, subject to operator identity and state schema compatibility. Backups do not necessarily capture source positions or metadata sufficient to resume a computation directly. Know exactly which artifacts are restorable and by which runtime versions.

## 23. Java 17 example: checkpointing next offset alongside aggregate state

This example simulates an append-only source log and an operator summing totals per account. Checkpoints store both `nextOffset` and aggregate state. The worker processes one additional event and simulates a crash before the next checkpoint. On restore, a new worker loads the saved state and `nextOffset` and replays inputs after the checkpoint.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class ReplayCheckpointDemo {
    record Event(String id, String account, long amount) {}

    record Checkpoint(
            int nextOffset,
            Map<String, Long> totals) {}

    static final class Worker {
        private int nextOffset;
        private final Map<String, Long> totals = new HashMap<>();

        void restore(Checkpoint checkpoint) {
            nextOffset = checkpoint.nextOffset();
            totals.clear();
            totals.putAll(checkpoint.totals());
        }

        void processUntil(List<Event> log, int exclusiveEnd) {
            while (nextOffset < exclusiveEnd && nextOffset < log.size()) {
                Event event = log.get(nextOffset);

                totals.merge(
                        event.account(),
                        event.amount(),
                        Math::addExact
                );

                System.out.println(
                        "apply offset=" + nextOffset
                                + " event=" + event.id());

                // nextOffset always points to the next record to read.
                nextOffset++;
            }
        }

        Checkpoint snapshot() {
            return new Checkpoint(
                    nextOffset,
                    Map.copyOf(totals)
            );
        }

        Map<String, Long> totals() {
            return Map.copyOf(totals);
        }

        int nextOffset() {
            return nextOffset;
        }
    }

    public static void main(String[] args) {
        List<Event> durableLog = List.of(
                new Event("E0", "AC-7", 100),
                new Event("E1", "AC-7", 50),
                new Event("E2", "AC-8", 30),
                new Event("E3", "AC-7", -20)
        );

        Worker firstRun = new Worker();

        // Process E0 and E1, then checkpoint.
        firstRun.processUntil(durableLog, 2);
        Checkpoint checkpoint = firstRun.snapshot();

        System.out.println("checkpoint nextOffset="
                + checkpoint.nextOffset()
                + " state=" + checkpoint.totals());

        // E2 is processed, then the worker crashes before the next checkpoint.
        firstRun.processUntil(durableLog, 3);
        System.out.println("before crash state=" + firstRun.totals());

        // New worker restores the committed checkpoint.
        Worker recovered = new Worker();
        recovered.restore(checkpoint);

        System.out.println("restored nextOffset="
                + recovered.nextOffset()
                + " state=" + recovered.totals());

        // Replay from nextOffset=2, then continue to the end of the log.
        recovered.processUntil(durableLog, durableLog.size());

        System.out.println("recovered final state=" + recovered.totals());
        System.out.println("nextOffset=" + recovered.nextOffset());
    }
}
~~~

Save as **ReplayCheckpointDemo.java**, compile with **javac ReplayCheckpointDemo.java**, and run **java ReplayCheckpointDemo** (Java 17+). Expected output:

~~~text
apply offset=0 event=E0
apply offset=1 event=E1
checkpoint nextOffset=2 state={AC-7=150}
apply offset=2 event=E2
before crash state={AC-7=150, AC-8=30}
restored nextOffset=2 state={AC-7=150}
apply offset=2 event=E2
apply offset=3 event=E3
recovered final state={AC-7=130, AC-8=30}
nextOffset=4
~~~

**Reading the output:**
- The checkpoint runs after E1; state holds `AC-7 = 150` and `nextOffset = 2`.
- The first run applies E2 and crashes before the next checkpoint.
- The new worker restores the old snapshot, so state excludes E2 and `nextOffset` remains 2.
- E2 replays exactly once onto the restored state, followed by E3.
- Final totals are `AC-7 = 130` and `AC-8 = 30`.

**Limitations:** this models a single source log, one worker, and in-memory snapshots. It does not simulate broker retention, checkpoint barriers, concurrent channels, transactional sinks, or crashes mid-checkpoint write. Real systems persist and publish checkpoints atomically as a whole unit; never restore half of state alongside half of offsets.

If a sink already received a side effect from E2 prior to crashing, replaying E2 can duplicate that side effect. This example guarantees consistent in-memory aggregate recovery; production sinks require transactions or idempotency.

## 24. Testing replay and recovery

Good recovery tests deliberately inject faults at multiple boundaries:

1. Crash before processing a record.
2. Crash after reading but before updating operator state.
3. Crash after updating state but before snapshotting.
4. Crash while a checkpoint is writing.
5. Crash after checkpoint completion but before committing external source offsets.
6. Crash after sink output write but before checkpoint confirmation.
7. Restore when source retention is nearly expired.
8. Restore with a partition reassigned away from its previous owner.
9. Restore after topology or schema changes.
10. Replay a poison event and verify DLQ/skip policies.
11. Replay events with old timestamps and check watermarks/timers.
12. Verify final outputs show zero loss or duplication outside published guarantees.

Compare:
- Total inputs emitted by sources.
- Checkpointed source positions.
- Events applied by operators.
- Restored state.
- Committed sink outputs.
- Duplicate/retry counts.
- Recovery duration and replayed volume.

## 25. Observing checkpoints and replay capability

Metrics to monitor:

| Metric | Meaning |
|---|---|
| Checkpoint duration | Time to complete a snapshot |
| Checkpoint size | Bytes of stored state/metadata |
| Checkpoint success/failure | Snapshot health |
| Time since last completed checkpoint | Age of latest recovery point |
| Source lag | Distance between source head and processed position |
| Replay distance | Records/bytes needing replay after recovery |
| Replay throughput | Speed of rebuilding state |
| Recovery duration | Time from restart to active processing |
| Offset expired count | Times cursors fell outside retention |
| Alignment time | Time waiting on barriers at multi-input operators |
| In-flight bytes | Data inside channels/queues |
| Sink transaction status | Prepared/committed/aborted transactions |
| Duplicate/retry count | Indicators of replay or redelivery |
| DLQ/poison event count | Records blocking progress |

Alert when time since the last successful checkpoint approaches the source retention horizon. If a source retains only 24 hours and the latest checkpoint is 20 hours old, a prolonged outage can make replay impossible.

## 26. Common design pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Checkpointing offsets without state | State mismatches read inputs | Snapshot source positions alongside operator state |
| Checkpointing state without source positions | Recovery doesn't know where to resume | Save cursors per source split |
| Confusing last processed with next offset | Boundary records skipped or duplicated | Document cursor semantics explicitly |
| Committing source offsets before durable checkpoints | Crash loses unpersisted inputs | Commit per checkpoint protocol |
| Restoring old state while reading source latest | Post-checkpoint data skipped | Seek to checkpointed source positions |
| Replaying into un-reset/live state | Aggregates double-counted | Restore consistent snapshot before replaying |
| Assuming offsets stay available forever | Recovery fails past retention | Design retention, archives, and fallbacks |
| Treating offsets across partitions as global order | Wrong ordering | Store per-partition position vectors |
| Omitting in-flight data improperly | Messages dropped or duplicated between operators | Use engine checkpoint alignment/protocols |
| Treating checkpoints as automatic exactly-once for all sinks | External side effects duplicate | Transactional sinks or idempotency |
| Dropping watermarks/timers | Wrong window finalization and triggers post-restore | Checkpoint time-related state |
| Ignoring source generation/schema | Incompatible cursors or state | Version sources and snapshots |
| Skipping poison events without audit | Silent data loss | DLQ, reasons, source positions, reconciliation |
| Running backfill alongside live job into one sink uncoordinated | Duplicates or overwrites | Isolate namespaces/versions and merge safely |

## 27. Workflow for designing replayable sources and recovery points

Before deploying a pipeline to production, specify:

1. **Source contract:** is the source replayable, how long is retention, are cursors stable?
2. **Cursor semantics:** last processed vs. next to read; opaque or versioned?
3. **Partition map:** what position tracks each split; how does rebalancing map them?
4. **Checkpoint contents:** which source positions, operator states, timers, watermarks, topology, and sink metadata must persist?
5. **Consistency protocol:** how do barriers/alignment or snapshot protocols form a consistent cut?
6. **Checkpoint cadence:** what are interval, timeout, concurrency, and snapshot retention?
7. **Commit protocol:** when do source offsets and sink transactions commit?
8. **Recovery sequence:** in what order do state, sources, timers, and sinks restore?
9. **Replay horizon:** does the source retain data long enough for outages, recovery, and backfills?
10. **Data mutation:** how do compaction, file replacement, or CDC pruning impact replay?
11. **Determinism:** are inputs, configs, models, time, and randomness versioned for replay?
12. **Failure policy:** how are poison events, expired cursors, and partial checkpoints handled?
13. **Observability:** how are replay distance, checkpoint age, source lag, and recovery duration alerted?
14. **Testing:** have crashes been injected across read/state/sink/checkpoint boundaries?

A reliable recovery point is never just an offset. It is a contract uniting source, operator state, runtime topology, and sink commits.

### Key takeaways

**Replayable sources allow re-reading inputs; read positions identify the next record; checkpoints bind those positions to state at one consistent boundary.** In multi-partition systems, store per-split offset vectors. On recovery, restore state and metadata first, then replay from checkpointed next positions. Source retention must span recovery windows, while sinks need transactions or idempotency so replay never duplicates side effects. Checkpoints recover computation; they do not automatically make arbitrary external systems exactly-once.
