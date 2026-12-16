# Replayable Sources and Non-Replayable Sources

## 1. Why Does Replayability Matter?

In **Dataflow Programming**, data flows through processing nodes according to dependency relationships. When a node fails, a worker restarts, or an algorithm needs fixing, the system often must reprocess previously received data. The ability to re-read the exact same input data is called **replayability**.

A replayable source lets consumers re-read data from a defined position or version. A non-replayable source only provides data at the moment it appears; if the runtime misses the data or consumes it without saving it, the data may become permanently inaccessible.

Imagine a pipeline computing order revenue. If the program miscalculates tax and needs to re-run yesterday's data, an immutable batch snapshot or an event log still within retention can resupply those records. A direct socket receiving live sensor signals might have no copy to re-read. In that case, fixing the code bug cannot recover the lost signals.

This lesson belongs to the **Batch and Stream** chapter of the **DATAFLOW_PROGRAMMING** module. We will explore source replay contracts, offsets and checkpoints, batch snapshots, event logs, unbuffered live sources, capturing live data for replayability, and the impact of replay on duplicates, ordering, and side effects.

After this lesson, you will be able to:

1. Classify data sources by their replayability and its limits.
2. Define replay boundaries using snapshots, offsets, partitions, and retention.
3. Design checkpoints to recover pipelines without dropping or unintentionally duplicating work.
4. Distinguish data replay from task retries and API re-invocations.
5. Protect sinks against duplicates via idempotency or transactions.
6. Capture non-replayable sources into durable logs when business needs require recoverability.
7. Plan controlled replays that avoid overload or repeated side effects.

## 2. Replayability Is a Source Contract

A replayable source must answer these questions:

- From what position can data be re-read?
- Is that position stable across restarts and re-runs?
- Does the data retain identical content and order?
- How long is the data retained?
- Can consumers read partitions in parallel?
- Can the exact data version used by a prior run be identified?
- What happens when a target read position exceeds retention or a snapshot is replaced?

A source is replayable only within **a specific contract scope**. For instance, an event log might retain data for 7 days; past that window, consumers cannot rewind to older offsets without a separate archive. A file can be re-read, but if its contents change between runs, two reads are no longer the same input.

### 2.1. Common Replay Levels

| Level | Behavior | Limitations |
|---|---|---|
| Non-replayable | Receives data only as it arrives | Data lost without explicit capture |
| In-memory replay | Re-readable while process holds data | Lost on restart or memory exhaustion |
| Bounded-retention replay | Re-readable within retention period | Old offsets can expire |
| Snapshot replay | Re-reads a fixed data version | Must preserve snapshots and metadata |
| Long-term/archive replay | Re-readable from long-term storage | Higher storage cost and restore time |
| Selective replay | Re-reads by partition, key, range, or event ID | Requires indexing and precise selection rules |

Never label a source simply "replayable" or "non-replayable." Document retention, scope, data immutability, and read-position addressability.

### 2.2. Replay Differs from Retry

**Retry** re-executes a failed operation or task. **Replay** re-reads input data from a source to reproduce processing. The two can combine, but they are not synonymous.

Examples:

- An HTTP request to a pricing service timing out and retrying is a call retry.
- A consumer re-reading events from offset 1200 after a restart is a replay.
- Re-running last month's entire transaction file is a batch replay.
- Re-running just the tax function on saved input is a task-level retry or re-execution.

Replays typically regenerate many downstream tasks. Therefore, the system must manage checkpoints, duplicates, and side effects at a broader scale than a single retry.

## 3. Replayable Sources

### 3.1. Immutable Batch Files and Snapshots

Batch files are replayable when content and dataset identity are fixed. For example, a Parquet file completely written to object storage and never mutated in place can be read repeatedly.

To identify inputs accurately, store metadata:

| Metadata | Purpose |
|---|---|
| Dataset ID / batch ID | Identifies the data export run |
| Object URI and version | Points to the exact object/version |
| Checksum | Detects altered or corrupted content |
| Schema version | Defines how records are interpreted |
| Partition/date range | Defines data scope |
| Row count or manifest | Verifies completeness |
| CreatedAt / source watermark | Identifies when the data cutoff occurred |

A path like **daily/orders.parquet** is insufficient as a replay identifier if the file at that path can be overwritten. Use version IDs, content hashes, or immutable manifests to pin snapshots.

### 3.2. Event Logs with Retention

An append-only log stores events in order within each partition. Consumers can resume from a saved offset and read subsequent events.

Example:

```text
Partition 0:
offset 100 -> OrderCreated
offset 101 -> PaymentAuthorized
offset 102 -> OrderPacked
offset 103 -> OrderShipped

Consumer checkpoint: next offset = 102
Replay: re-read offset 102 and onward
```

An offset is a position within a log, not necessarily a timestamp or global ID. In partitioned logs, each partition has its own offset; an overall checkpoint must store positions for every partition.

Retention is part of the contract. If a log retains data for 7 days, replaying after 10 days may fail. Systems must alert before consumer lag approaches retention and archive data if longer recovery windows are required.

### 3.3. Database Snapshots and Change Logs

Databases can support replay via consistent snapshots, transaction logs, or change data capture (CDC). However, re-running a SQL query the next day does not automatically return the same results: table rows may have mutated.

To reproduce a run, use a deterministic data marker such as:

- A snapshot or transaction-consistent export.
- A CDC offset/LSN stored alongside the checkpoint.
- A consistent point-in-time read supported by the database.
- Versioned copies of data.

Avoid mixing a snapshot from one point in time with an unmatched CDC offset. Misaligned markers cause pipelines to miss or double-read boundary changes.

### 3.4. APIs with Cursors or Snapshot Tokens

An API supporting stable cursors or snapshot tokens can allow resuming from a defined page. However, standard pagination does not guarantee replay: records can be inserted, deleted, or reordered between calls.

API contracts should state clearly:

- Do cursors expire?
- Is the cursor tied to a fixed snapshot or live mutable data?
- Are ordering and zero skipped records guaranteed?
- Does retrying the same cursor return the exact same page?
- Are there rate limits or quotas during backfills?

If an API only serves latest live data, re-calling after a failure can fetch different records than the initial attempt.

## 4. Non-Replayable Sources

A non-replayable source does not retain sufficient data or provide a mechanism to re-read from prior positions. Once data passes by, consumers cannot reliably ask the source to resend it.

Examples:

- Direct TCP/socket streams where the app does not log payloads.
- Live WebSocket feeds without server-side history.
- Real-time sensor signals emitted once.
- Callbacks or webhooks from systems without reliable redelivery contracts.
- Internal events held only in an in-memory queue that vanishes on process crash.
- Live interactive streams with no logging or recording.

### 4.1. Not Every Webhook Is Non-Replayable

Some webhook providers retry when endpoints fail to respond; some offer event history or backfill APIs. However, retries typically have limited counts and time windows, and event history may require separate permissions or cursors.

Therefore, treat webhooks as **non-replayable by default** until source documentation confirms redelivery/history mechanisms and their bounds. Even with redelivery, consumers must handle duplicates since the same event may arrive multiple times.

### 4.2. Risks When Pipelines Depend on Non-Replayable Sources

If a pipeline receives an event and fails before persisting it, there may be no copy left to recover. Scenarios include:

1. A worker reads from a socket and crashes before writing to storage.
2. A consumer updates in-memory state and crashes before publishing output.
3. A callback returns success ACK before the event is durably persisted.
4. A transformation bug drops records; after deploying a fix, the source no longer resends old events.
5. An in-memory-only queue loses data on node restart.

The consequence is not just missing data. The pipeline can produce incomplete downstream outputs without knowing input was lost.

### 4.3. Storing Results Alone Is Insufficient for Replay

Suppose a system stores only hourly revenue totals. When tax formulas change, stored totals lack enough detail to recompute individual orders. To replay transformations, preserve raw inputs or normalized data containing enough detail to re-execute the logic.

Clarify what needs to be replayed:
- Raw input so parsers/normalizers can be updated.
- Canonical events after schema validation.
- Stage outputs to re-run downstream stages.
- The entire graph from scratch to rebuild state.

Storing raw inputs offers maximum flexibility but costs more storage and may include sensitive data. Storing canonical events reduces cost, though original parsers cannot be re-run once raw payloads are discarded.

## 5. Turning a Non-Replayable Source into a Replayable One

A common architectural pattern places a **capture gateway** between a live source and the dataflow graph. The gateway writes events to a durable log before downstream processing.

```mermaid
flowchart LR
    S[Live source] --> G[Capture gateway]
    G --> D[Durable append-only log]
    D --> C[Consumer / dataflow graph]
    C --> O[Output sink]
    D -. Replay from offset .-> C
```

Recommended flow:

1. Receive data from the live source.
2. Assign an event ID or preserve source sequence numbers if present.
3. Validate envelope and schema.
4. Write the raw/canonical event to durable storage.
5. Acknowledge the source only after persistence satisfies the durability contract.
6. Consumers read from the log via offsets and checkpoint progress.
7. When fixes are needed, start a new consumer/replay run from a selected offset or snapshot.

**Acknowledgment ordering is critical.** If the gateway ACKs the source before durable persistence and crashes, the source may not resend and the event is lost. If the gateway persists durably but crashes before ACKing, the source may resend; event IDs/idempotency keys then deduplicate it.

### 5.1. Capture Does Not Automatically Create Absolute Guarantees

A gateway improves replayability only if data is stored durably and remains retrievable. Verify:

- Does storage survive process/node failures?
- Are appends atomic?
- When storage is full or unreachable, does the gateway block, reject, or drop?
- Are retention and archiving policies defined?
- Are checksums and schemas validated?
- Can events be queried by offset, key, or event ID?
- Who is authorized to read raw payloads and replay sensitive data?

If the source lacks redelivery and the gateway cannot write to the log, no software trick can recover already-lost events. The system must fail loudly or enter a controlled degraded mode.

### 5.2. Raw Logs and Canonical Logs

A **raw log** preserves payloads closest to source data, useful when parsers or schema mappings need fixes.

A **canonical log** stores events normalized to an internal schema, reducing downstream coupling to provider-specific formats.

A design can keep both: raw payloads in controlled storage and canonical events in the operational log, linked by matching event IDs or lineage. Storing raw data must comply with system retention, access control, and data protection policies.

## 6. Offsets, Sequences, and Checkpoints

Replay requires a deterministic starting point. Depending on the source, this can be:

- Byte offset in a file.
- Record index or page cursor.
- Log offset within a partition.
- LSN or transaction ID in a database log.
- Per-device or per-stream event sequence.
- Watermark/time range, if the source provides suitable time semantics.

Avoid using timestamps as default offsets. Multiple events can share identical timestamps, source clocks can drift, and late events can carry older event times.

### 6.1. Checkpoints Represent Durably Processed Progress

Suppose a consumer reads offsets 100, 101, 102. After successfully processing 100 and 101, the checkpoint can record **next offset = 102**. On restart, the consumer resumes from 102.

A checkpoint typically records:

| Field | Purpose |
|---|---|
| Pipeline/run ID | Distinguishes execution runs |
| Source ID | Identifies the source |
| Partition | Identifies the sub-stream |
| Next offset / sequence | Next position to read |
| Snapshot/version | Links checkpoint to exact dataset |
| Schema/transform version | Reproduces interpretation logic |
| State version | Links to operator state |
| UpdatedAt | Tracks progress and recovery |

In multi-stage graphs, checkpoints may include internal operator state alongside corresponding input positions. Saving offsets without matching state causes state and input positions to diverge.

### 6.2. Commit Offsets Before or After Processing?

Committing offsets **before** output is durably saved risks losing records on crash, because upon restart the consumer skips past the committed position.

Committing offsets **after** output is saved risks reprocessing records if a crash occurs between the two steps. This gives at-least-once behavior and requires idempotent or transactional sinks.

```mermaid
sequenceDiagram
    participant S as Source log
    participant C as Consumer
    participant K as Sink
    participant P as Checkpoint

    S->>C: Read offset 100
    C->>K: Write result for event 100
    K-->>C: Durable success
    C->>P: Commit next offset 101
    P-->>C: Checkpoint durable
```

If a crash happens after sink write succeeds but before checkpoint commit, offset 100 will be re-read. The sink must recognize the same logical operation so it does not create a duplicate side effect.

### 6.3. Checkpoints Consistent with State

For stateful operators such as windowed aggregates or counters, checkpoints must align:
- Processed input offsets.
- State resulting from those offsets.
- Emitted outputs or corresponding output positions.

Pairing a newer state snapshot with an older offset can double-apply events. Pairing an older state snapshot with a newer offset loses event effects. Use proper barrier/checkpoint protocols or transactions to persist consistent state.

## 7. Replay and Duplicates: Reprocessing Is Not Always an Error

Replay intentionally sends the same events through the graph again. Downstream must distinguish:

- New events never processed before.
- Events resent due to retries/redelivery.
- Events replayed in a bug-fix run.
- Events with identical payloads representing two distinct business occurrences.

Use **event ID** to identify a specific event and **idempotency key** to identify a retryable operation. These two keys can match, though they do not have to.

For instance, an `OrderPaid` event has a stable event ID. A ledger sink stores applied event IDs to skip redeliveries. However, if a replay builds a new analytics table version, you want to recompute outputs into a new namespace rather than skipping events because they exist in the old table.

### 7.1. Idempotent Sinks

An idempotent operation yields the same final outcome when the same logical operation is applied repeatedly. For example, upserting by business key and version is safer than unconditional inserts.

Still, not every side effect is idempotent:

- Sending an email can send twice.
- Charging money can charge twice.
- Sending push notifications can create duplicates.
- Incrementing a counter via addition can double-count.

To protect against this, use idempotency ledgers, unique constraints, transactional outbox/inbox patterns, or combined output-and-checkpoint transactions when supported.

### 7.2. Exactly-Once Requires Specifying Scope

"Exactly-once" does not appear automatically just because a source has offsets. Specify what the guarantee covers:

- Is an event read once?
- Is a transformation executed once?
- Is a result written once to the sink?
- Is an external side effect executed once?

In distributed systems, consumers can reprocess after crashes. End-to-end guarantees typically require transactions or idempotency at side-effect boundaries paired with consistent checkpoints. If an external service lacks idempotency support, offsets alone cannot guarantee emails or payments happen strictly once.

## 8. Batch Replay vs. Stream Replay

### 8.1. Batch Replay

In batch, replay usually means re-running the same snapshot or partition/range.

```text
Run 2026-12-06:
dataset = orders-snapshot-v42
partitions = 0..15
transform = tax-v3

Replay:
dataset = orders-snapshot-v42
partitions = 0..15
transform = tax-v4
output = revenue-rebuild-v4
```

The advantage is pinned inputs, making it easy to compare outputs across transform versions. Preserve manifests, schema versions, and checksums. If source files change, assign a new snapshot ID.

### 8.2. Stream Replay

In streaming, replay usually starts from offsets/sequences of one or more log partitions. Consumers can:
- Start from the earliest offset still within retention.
- Start from the committed offset.
- Start from an operator-specified offset.
- Read a range to backfill or rebuild state.
- Run under a new consumer group to avoid altering production consumer progress.

Watch retention, partition assignment, ordering, and replay speed. Replaying too fast can overwhelm sinks or dependencies. Throttle replays or isolate them onto separate clusters/pools.

### 8.3. Replays Should Not Blindly Use Current Processing Time

When replaying historical events, processing time is when the replay runs, while event time is when events actually occurred. For windowed aggregations, watermarks, and timers, mistakenly using processing time produces different results than the original run.

To reproduce outputs, preserve event times, sequences, schema versions, and semantics-relevant metadata. Also decide whether replay timers fire on event time, simulated historical clocks, or skip expired timers per policy.

## 9. Ordering, Partitions, and Selective Replay

In partitioned logs, ordering is usually guaranteed only within a partition. There is no automatic global order across partitions.

If state is keyed by `accountId`, partition keys ensure all events for an account land in the same partition. Replays must preserve partition/offset layout so per-key ordering stays intact.

### 9.1. Choosing Replay Boundaries

Replaying the entire graph can be expensive. Choose appropriate boundaries:

- Replay from source across all operators to rebuild complete state.
- Replay from raw log up to a stage to fix parsers.
- Replay from canonical log downstream to fix calculations.
- Replay a single partition or key to fix localized data.
- Replay an offset range to verify or backfill.

Replaying from an intermediate stage is safe only if the prior stage's outputs were durably stored with matching schema/lineage. Otherwise, re-run from the original source.

### 9.2. Selective Replay Can Break Invariants

Re-running a single event may be insufficient if an operator depends on prior state or ordering. For example, calculating an account balance requires the preceding transaction chain. You must:
- Restore state from a checkpoint before the boundary.
- Replay events sequentially in proper order up to the fix point.
- Write output to a new namespace/version or apply controlled corrections.

Never arbitrarily replay old events into live production state if operations are non-idempotent or business ordering would break.

## 10. When Should Non-Replayable Sources Be Captured?

Not every live source needs capture. The decision depends on data value, loss impact, and storage cost.

| Condition | Recommended Approach |
|---|---|
| Losing a sample does not hurt business | Best-effort processing, log drops |
| Events affect transactions or audits | Capture durably before acknowledging |
| Data is expensive to re-collect | Store raw or canonical events |
| Source has a reliable backfill API | Save cursors/watermarks and monitor retention |
| Source emits only once | Place a durable gateway/log at ingress boundary |
| Sensitive data or strict retention | Encrypt, enforce access control, delete per policy |

Size a capture gateway for peak ingress rates, event sizes, expected storage outage durations, and retention. When storage is unavailable, the gateway needs bounded buffers or clear backpressure policies. RAM buffers are temporary cushions, not replacements for durable logs.

## 11. Java 17: Modeling Replayable Sources and Offset Reads

The following example models an in-memory immutable snapshot. It demonstrates the **readFrom(nextOffset, limit)** contract and re-reading the same slice. This is an educational illustration; in-memory data disappears when the process stops. Production sources must use object storage, database snapshots, or durable logs.

```java
import java.time.Instant;
import java.util.List;

public class ReplayableSourceDemo {
    record SourceRecord<T>(
        long offset,
        Instant eventTime,
        String eventId,
        T value
    ) {}

    interface ReplayableSource<T> {
        long earliestAvailableOffset();
        long nextOffset();
        List<SourceRecord<T>> readFrom(long nextOffset, int limit);
    }

    static final class SnapshotSource<T> implements ReplayableSource<T> {
        private final List<SourceRecord<T>> records;

        SnapshotSource(List<SourceRecord<T>> records) {
            this.records = List.copyOf(records);
            for (int i = 0; i < this.records.size(); i++) {
                if (this.records.get(i).offset() != i) {
                    throw new IllegalArgumentException(
                        "Snapshot offsets must be contiguous from zero");
                }
            }
        }

        @Override
        public long earliestAvailableOffset() {
            return 0;
        }

        @Override
        public long nextOffset() {
            return records.size();
        }

        @Override
        public List<SourceRecord<T>> readFrom(long offset, int limit) {
            if (limit <= 0) {
                throw new IllegalArgumentException("limit must be positive");
            }
            if (offset < earliestAvailableOffset() || offset > nextOffset()) {
                throw new IllegalArgumentException("Offset outside snapshot");
            }

            int start = Math.toIntExact(offset);
            int end = start + Math.min(limit, records.size() - start);
            return List.copyOf(records.subList(start, end));
        }
    }

    static void printRange(
        ReplayableSource<String> source,
        long startOffset,
        int limit
    ) {
        for (SourceRecord<String> record :
                source.readFrom(startOffset, limit)) {
            System.out.printf(
                "offset=%d eventId=%s value=%s%n",
                record.offset(), record.eventId(), record.value());
        }
    }

    public static void main(String[] args) {
        SnapshotSource<String> source = new SnapshotSource<>(List.of(
            new SourceRecord<>(0, Instant.parse("2026-12-06T08:00:00Z"),
                "evt-100", "OrderCreated"),
            new SourceRecord<>(1, Instant.parse("2026-12-06T08:01:00Z"),
                "evt-101", "PaymentAuthorized"),
            new SourceRecord<>(2, Instant.parse("2026-12-06T08:02:00Z"),
                "evt-102", "OrderPacked")
        ));

        System.out.println("First processing:");
        printRange(source, 0, 3);

        System.out.println("Replay from offset 1:");
        printRange(source, 1, 2);

        System.out.println("Read the same snapshot again:");
        printRange(source, 0, 3);
    }
}
```

Save as **ReplayableSourceDemo.java**, compile with **javac ReplayableSourceDemo.java**, and run **java ReplayableSourceDemo** on JDK 17 or newer.

### 11.1. Reading the Example Contract

- `SourceRecord` holds offset, event time, event ID, and payload.
- `SnapshotSource` copies the list using `List.copyOf`, so callers cannot add or remove records via the original list. This is structural immutability; payload type `T` should also be immutable or defensively copied if mutable.
- `readFrom` returns data starting at the requested offset up to the limit.
- The same offset within the same snapshot returns identical records.
- `earliestAvailableOffset` and `nextOffset` indicate the readable bounds.

In this example, offsets are contiguous indices starting from 0. Real distributed logs have per-partition offsets, may contain gaps due to compaction or retention, and must not be assumed to match list row indices.

### 11.2. Modeling a Non-Replayable Live Source

An interface for a live source can be as simple as:

```java
import java.util.function.Consumer;

interface LiveSource<T> {
    AutoCloseable subscribe(Consumer<T> onEvent);
}
```

This interface only delivers events as they are emitted. It offers no `readFrom`, event history, or recoverable offset. To enable replay, add durable capture in front of the consumer or obtain a history API from the source provider.

Never invent a local counter and call it a durable offset. If the process restarts and the source lacks sequences, the counter resets and missed events cannot be identified.

## 12. Safe Replay Workflow

A replay workflow can follow these steps:

### Step 1 — Define Goal and Scope

Clarify whether you are fixing logic bugs, recovering from a crash, backfilling new data, or rebuilding state. Specify source snapshot, partitions, offset range, keys, and transform version.

### Step 2 — Verify Data Availability

Check retention, object versions, checksums, schemas, and access permissions. If offsets expired past retention, switch to archives/backfills or report inability to replay from the live source.

### Step 3 — Create an Isolated Run and Output Target

Attach a replay run ID, transform version, and output namespace. For report recomputations, write to a new table/version and compare before promoting.

### Step 4 — Restore Consistent State

Load the checkpoint preceding the replay boundary and ensure it aligns with source offsets, operator state, and committed outputs.

### Step 5 — Run Under Resource Bounds

Configure concurrency, rate limits, and queue capacity. Throttle replays so they do not starve live traffic of CPU, database connections, or network bandwidth.

### Step 6 — Handle Duplicates and Side Effects

Use event IDs/idempotency keys, unique constraints, transactions, or outbox/inbox patterns. Isolate replay outputs from production side effects if the goal is solely rebuilding state.

### Step 7 — Reconcile and Conclude

Compare record counts, checksums, aggregates, missing/duplicate counts, and business invariants. Store the replay manifest and final checkpoint for auditing.

## 13. Common Mistakes in Replay Design

**Assuming a fixed file path means an immutable snapshot.** Files can be overwritten; store versions/checksums or manifests.

**Using timestamps as offsets.** Timestamps can collide or skew; prefer source-defined sequences/offsets.

**Committing checkpoints before outputs are durable.** Crashes lose data because the consumer already advanced past the record.

**Assuming post-output commits prevent duplicates.** Crashes between output and checkpoint cause reprocessing; sinks need idempotency/transactions.

**Replaying directly into production sinks as a fresh run.** Side effects may repeat. Use new namespaces/versions or deduplication.

**Ignoring retention.** Consumers can lag past retention and lose the ability to replay from needed offsets.

**Storing only aggregates and discarding raw inputs.** When logic changes, there is not enough detail to recompute.

**Replaying isolated events to stateful operators.** Missing prior events corrupts state and output.

**Using checkpoints mismatched with state.** Offsets and operator state must be snapshotted consistently.

**Unthrottled replays.** Backfills can overload sinks and degrade live traffic.

**Treating webhook redeliveries as complete history.** Retries can expire or miss dropped events; verify source contracts.

## 14. Testing Replayability

| Scenario | Setup | What to Verify |
|---|---|---|
| Replay same snapshot | Read the same offset twice | Content and order remain identical |
| Resume | Stop after offset N, restart | Resumes from exact checkpoint |
| Crash before output | Stop before sink commit | Record is re-read |
| Crash after output, before checkpoint | Sink wrote, checkpoint uncommitted | Duplicate handled safely |
| Retention expired | Request offset older than earliest offset | Reports unavailable and triggers archive/backfill |
| Snapshot overwritten | Replace object at same path | Version/checksum detects input change |
| Partition replay | Read one partition only | In-partition ordering preserved |
| Duplicate delivery | Same event ID arrives twice | Sink creates no duplicate side effects |
| Poison event | One record consistently fails | Bounded retries, quarantine/DLQ |
| Throttled replay | Throttle consumer | Live traffic meets SLA |
| Schema evolution | Replay old-schema events | Compatible parser/version or explicit migration |
| Non-replayable loss | Simulate disconnect prior to capture | System reports gaps rather than faking recovery |

### 14.1. Invariants to Verify

- Every checkpoint references the exact source, partition, snapshot, and transform version.
- Progress is never committed past undurably persisted outputs.
- Identical event IDs never trigger extra side effects beyond contract.
- Replays preserve required ordering per key/partition.
- Replays never read past retention limits or bypass access controls.
- All unrecoverable gaps are explicitly recorded.
- Replays are resource-bounded and never starve live pipelines of committed capacity.

## 15. Practice Exercise: Capturing a Live Source for Replay

### Context

A device sends telemetry over a socket. It emits each reading once and has no history API. The pipeline computes per-minute averages, and operations wants to re-run historical data whenever noise-filtering algorithms change.

### Requirements

Design a gateway receiving telemetry, writing to a durable log, and feeding consumers. Minimum envelope:

```json
{
  "eventId": "sensor-7:sequence-1042",
  "sourceId": "sensor-7",
  "sequence": 1042,
  "eventTime": "2026-12-06T08:15:00Z",
  "schemaVersion": 2,
  "payload": {
    "temperature": 28.4
  }
}
```

### Implementation Steps

1. Authenticate source identity and validate schema.
2. Preserve device sequence numbers to detect gaps/duplicates.
3. Write raw or canonical events to a durable log.
4. ACK the device only after append meets the durability contract.
5. Consumers read the log by partition/offset and persist checkpoints.
6. Create a replay run starting from an offset prior to the algorithm change.
7. Write output to a new namespace and compare against current results.
8. Test crashing after append but before ACK to verify duplicate deduplication.
9. Test storage unavailability and define gateway backpressure or error responses.
10. Define retention, archiving, and access controls for raw telemetry.

### Acceptance Criteria

- Every ACKed event exists in the durable log.
- Device sequence gaps are detected and observable.
- Replaying from saved offsets returns identical events within retention.
- Duplicate events do not double-count metrics beyond policy.
- Crashes between append and ACK lose zero data.
- Storage full or unavailable conditions have well-defined behavior.
- Replays can run with new transform versions without overwriting production output.
- Retention and access control are enforced on raw/canonical data.

## 16. Pre-Production Checklist for Relying on Replay

1. **Replay contract:** From which positions and for how long can the source be re-read?
2. **Identity:** Are snapshots, event IDs, partitions, and offsets stable?
3. **Immutability:** Can file/log versions mutate during replay?
4. **Retention:** Do consumer lag and bug-detection windows fit within retention?
5. **Checkpoints:** Are offsets, operator state, and output commits consistent?
6. **Duplicates:** Does the sink have appropriate idempotency, unique constraints, or transactions?
7. **Ordering:** Does replay preserve required ordering per key/partition?
8. **Schemas:** Are raw/canonical payloads and transform versions retained?
9. **Side effects:** Could replay resend emails, repeat payments, or re-call external services?
10. **Capacity:** Does replay enforce rate limits, concurrency limits, and bounded queues?
11. **Observability:** Are replay run IDs, offset lag, gaps, duplicates, and progress tracked?
12. **Security:** Does raw data enforce encryption, access control, and retention/deletion policies?
13. **Non-replayable gaps:** When a source cannot resend, how does the system report and handle missing data?
14. **Recovery source:** If the primary log is lost or past retention, is there an archive or secondary copy?

Replayability is a property of **retained data paired with meaningful read positions**, not merely the ability to re-invoke a function. Immutable snapshots and offset-indexed event logs form the foundation for replay; live sources without history need durable capture if data must be recoverable. With consistent checkpoints, idempotent sinks, clear retention, and resource-bounded replays, pipelines can fix bugs and regenerate results while keeping duplicates, ordering, and side effects under control.
