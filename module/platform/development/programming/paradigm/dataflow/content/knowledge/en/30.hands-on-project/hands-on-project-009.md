# Adding State Persistence, Checkpoints, and Replay After Failure

## 1. Project Context

You are tasked with extending a dataflow pipeline that processes order events. The pipeline reads events from a partitioned source with offsets, updates aggregated state per customer, and sends results to a sink.

The initial version only kept state in memory. When a worker or JVM stops abruptly, state is lost and the pipeline does not know which source position to resume from. Restarting from the beginning may double-count; resuming from the latest offset without persisted state may drop data.

This project adds three coordinated capabilities:

- **State persistence:** saving processing state to durable storage.
- **Checkpointing:** capturing a consistent snapshot of state, source positions, and pending outputs.
- **Replay/recovery:** restoring a valid checkpoint, replaying unacknowledged outputs, and resuming source reads from saved offsets.

You will build a small version runnable and testable within a single JVM first, then scale out to multiple workers or stages. The design must clarify the boundary between processed state, committed outputs, and records needing replay after failure.

## 2. Objectives and Deliverables

After this project, the pipeline must meet the following objectives:

1. Process events in order within each source partition.
2. Maintain aggregated state per customer ID.
3. Save `nextOffset` for each partition alongside state snapshots.
4. Create checkpoints with generation, schema version, and checksum.
5. Acknowledge a checkpoint only after snapshot data is durably written.
6. Keep unacknowledged outputs inside the checkpoint so they can be replayed.
7. Replay outputs using deterministic IDs so the sink deduplicates repeated writes.
8. Restore state and offsets from the newest valid checkpoint.
9. Detect corrupted checkpoints and fall back to an earlier checkpoint.
10. Test crashes at critical points during the commit protocol.
11. Track checkpoint age, recovery duration, replay count, and pending output count.
12. Explain the system's guarantee clearly: at-least-once, effectively-once, or exactly-once.

### 2.1. Scope of the First Version

The first version uses:
- Java 17 or higher for records and collection factory methods in examples.
- One job processing order events.
- A logical source with two partitions.
- One stateful operator updating aggregates per customer.
- Full-state checkpoint snapshots for ease of inspection.
- File-based checkpoints on the local filesystem or a mock `CheckpointStore` with controllable fault injection.
- An idempotent sink storing outputs by deterministic ID.
- A coordinator serializing checkpoint operations.

The first version does not yet need distributed consensus or cross-system transactions. Extensions at the end show how to move from one worker to multiple subtasks.

## 3. Data Model and Processing Rules

Each event is an order confirmed by the source with a unique position within its partition.

```java
record OrderEvent(
    int partition,
    long offset,
    String eventId,
    String customerId,
    long amountCents
) {}

record CustomerState(
    long orderCount,
    long totalAmountCents
) {}

record CustomerSummary(
    String outputId,
    String eventId,
    String customerId,
    long orderCount,
    long totalAmountCents
) {}

record PendingOutput(
    String outputId,
    CustomerSummary value
) {}
```

Use integer cents to avoid floating-point errors when summing money. `eventId` supports business traceability; `partition` and `offset` identify the durable position in the source.

### 3.1. State Rules

For each `customerId`, state includes:
- `orderCount`: number of processed orders.
- `totalAmountCents`: sum of order amounts.

Upon receiving a valid event:
1. Read current state for the customer.
2. Increment `orderCount` by one.
3. Add `amountCents` to `totalAmountCents`.
4. Build `CustomerSummary`.
5. Append the summary to the pending outputs list.
6. Update `nextOffset` of the partition to `offset + 1`.

### 3.2. Offset Rules

`nextOffset` is the next offset to read, not the last processed offset.

For example, if partition 0 processed offsets 0, 1, and 2, the checkpoint stores `nextOffset[0] = 3`. Upon recovery, the source starts reading from offset 3.

| Partition | Last processed offset | nextOffset saved in checkpoint |
|---:|---:|---:|
| 0 | 2 | 3 |
| 1 | 8 | 9 |

Never advance `nextOffset` before the corresponding state is included in the same consistent checkpoint. If the offset is saved ahead of state, recovery may skip events that state does not yet reflect.

### 3.3. Ordering and Duplicate Rules

Within each partition, the baseline requires contiguous offsets:
- `offset == expected`: process event.
- `offset < expected`: event was already processed in the current run or replayed; skip cleanly.
- `offset > expected`: detect gap and halt the partition or escalate to an operational error.

Do not assume global ordering across partitions. Two partitions can progress independently; checkpoints must save each partition's offset.

For customer aggregates to have deterministic ordering in the baseline, the source must partition by customer ID: all events for the same customer go to the same partition. If one customer can appear concurrently across multiple partitions, a keyed-state operator with its own merge and ordering mechanism is required; per-partition offsets cannot establish global order.

## 4. Target Architecture

```mermaid
flowchart LR
    S["Partitioned source"] --> R["Source reader"]
    R --> P["Stateful processor"]
    P --> ST["Working state"]
    P --> PO["Pending outputs"]
    ST --> C["Checkpoint coordinator"]
    PO --> C
    C --> CS["Checkpoint store"]
    C --> D["Idempotent sink"]
    CS --> M["Committed manifest"]
    M --> REC["Recovery loader"]
    REC --> ST
    REC --> R
    REC --> D
```

Components:

| Component | Responsibility |
|---|---|
| Source reader | Reads events from each partition by offset |
| Stateful processor | Updates state and produces deterministic outputs |
| Working state | Holds latest state in memory |
| Pending outputs | Holds outputs not yet acknowledged by the sink |
| Checkpoint coordinator | Creates consistent cuts and coordinates commits |
| Checkpoint store | Writes snapshots, manifests, checksums, and generations |
| Idempotent sink | Writes outputs by stable ID, deduplicating repeated writes |
| Recovery loader | Selects a valid checkpoint and restores state/offsets |

The coordinator decides which checkpoint is committed. The source reader does not save offsets independently, and the processor does not write checkpoints on its own. This keeps state and source positions in the same generation.

## 5. Checkpoint Snapshot Design

A checkpoint must store enough information to resume processing without guessing pre-crash state.

```java
import java.util.List;
import java.util.Map;

record CheckpointSnapshot(
    int formatVersion,
    long generation,
    Map<Integer, Long> nextOffsets,
    Map<String, CustomerState> customerStates,
    List<PendingOutput> pendingOutputs
) {}
```

Meanings:
- `formatVersion`: version of the snapshot format.
- `generation`: monotonically increasing checkpoint sequence number.
- `nextOffsets`: next position for each source partition.
- `customerStates`: customer state at the consistent cut.
- `pendingOutputs`: outputs computed but not yet confirmed as completed by the sink.

The checkpoint must store `pendingOutputs`. Saving only state and offsets means a crash after state/offsets are written but before the sink receives the outputs would lose those outputs permanently.

### 5.1. A Checkpoint Is a Consistent Cut

A consistent snapshot must reflect a single processing boundary:
- All events before the saved offsets have been applied to state.
- No events after those offsets are included in snapshot state.
- Outputs generated by processed events that are not yet acknowledged are in the pending list.
- Async operations before the barrier have completed or have their in-flight state fully captured.

In the sequential baseline, the coordinator pauses dispatching new events, waits for in-progress events to finish, and takes a snapshot. When scaling to multi-stage graphs, use checkpoint barriers and alignment to form a consistent cut across the entire graph.

### 5.2. Creating a New Generation

Never overwrite the active checkpoint in place. Create a new generation, such as `checkpoint-000042`, so the previous checkpoint remains available for recovery if the new write fails.

Each manifest must specify:
- Generation.
- Snapshot file or object key.
- Format version.
- Checksum.
- Source offsets.
- Committed status.
- Creation timestamp and job identity.

## 6. Stateful Processor Design

The processor must update state, offset, and pending outputs as a single logical operation. The example below uses synchronized to clarify sequentiality in a single-JVM baseline.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

final class OrderProcessor {
    private static final int FORMAT_VERSION = 1;

    private final String jobId;
    private final Map<Integer, Long> nextOffsets = new HashMap<>();
    private final Map<String, CustomerState> customerStates = new HashMap<>();
    private final List<PendingOutput> pendingOutputs = new ArrayList<>();

    OrderProcessor(String jobId) {
        this.jobId = jobId;
    }

    synchronized Optional<CustomerSummary> accept(OrderEvent event) {
        if (event == null || event.partition() < 0 || event.offset() < 0 ||
                event.customerId() == null ||
                event.customerId().isBlank() || event.eventId() == null ||
                event.eventId().isBlank() || event.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid order event");
        }

        long expected = nextOffsets.getOrDefault(event.partition(), 0L);

        if (event.offset() < expected) {
            return Optional.empty();
        }
        if (event.offset() > expected) {
            throw new IllegalStateException(
                "Offset gap: expected " + expected + ", got " + event.offset()
            );
        }

        CustomerState oldState = customerStates.getOrDefault(
            event.customerId(), new CustomerState(0, 0)
        );

        CustomerState newState = new CustomerState(
            Math.addExact(oldState.orderCount(), 1),
            Math.addExact(oldState.totalAmountCents(), event.amountCents())
        );

        String outputId = jobId + ":" + event.partition() + ":" + event.offset();
        CustomerSummary output = new CustomerSummary(
            outputId,
            event.eventId(),
            event.customerId(),
            newState.orderCount(),
            newState.totalAmountCents()
        );

        customerStates.put(event.customerId(), newState);
        pendingOutputs.add(new PendingOutput(outputId, output));
        nextOffsets.put(event.partition(), Math.addExact(event.offset(), 1));

        return Optional.of(output);
    }

    synchronized CheckpointSnapshot snapshot(long generation) {
        return new CheckpointSnapshot(
            FORMAT_VERSION,
            generation,
            Map.copyOf(nextOffsets),
            Map.copyOf(customerStates),
            List.copyOf(pendingOutputs)
        );
    }

    synchronized void restore(CheckpointSnapshot snapshot) {
        if (snapshot == null || snapshot.nextOffsets() == null ||
                snapshot.customerStates() == null || snapshot.pendingOutputs() == null ||
                snapshot.formatVersion() != FORMAT_VERSION) {
            throw new IllegalArgumentException("Unsupported checkpoint format");
        }

        nextOffsets.clear();
        nextOffsets.putAll(snapshot.nextOffsets());

        customerStates.clear();
        customerStates.putAll(snapshot.customerStates());

        pendingOutputs.clear();
        pendingOutputs.addAll(snapshot.pendingOutputs());
    }

    synchronized void acknowledgeOutputs(Collection<String> outputIds) {
        Set<String> delivered = new HashSet<>(outputIds);
        pendingOutputs.removeIf(item -> delivered.contains(item.outputId()));
    }

    synchronized long nextOffset(int partition) {
        return nextOffsets.getOrDefault(partition, 0L);
    }

    synchronized List<PendingOutput> pendingOutputs() {
        return List.copyOf(pendingOutputs);
    }
}
```

Key points to note:
- An offset gap halts the processor rather than silently skipping records.
- Duplicate offsets lower than expected do not update state again.
- `outputId` is derived from job, partition, and offset so it stays stable across replays.
- `Math.addExact` detects overflow instead of letting counts or totals wrap around.
- Snapshot creates immutable copies of maps and lists.
- Pending outputs are removed only after the sink confirms successful writes.

In real systems, `jobId` must include stable identities for both the job and the source. If source offsets can reset or be reused, include an epoch/source incarnation in the output ID.

The Optional returned by accept only informs the caller that the event was accepted and produced a summary. Do not send this value directly to the sink; outputs are delivered only by the coordinator after the snapshot containing the pending output has committed.

## 7. Designing a Durable CheckpointStore

Define contracts decoupling the processor from specific storage details:

```java
import java.util.Optional;

interface CheckpointStore {
    void writeCommitted(CheckpointSnapshot snapshot) throws Exception;

    Optional<CheckpointSnapshot> loadLatestValid() throws Exception;
}

interface IdempotentSink {
    void putIfAbsent(String outputId, CustomerSummary value) throws Exception;
}
```

`writeCommitted` returns successfully only after the new generation is durable and discoverable by the recovery loader. `loadLatestValid` must verify the manifest, checksum, and format version; never choose a checkpoint solely because a filename has the highest generation number.

### 7.1. Safe Filesystem Write Procedure

A simple local implementation:

1. Serialize the snapshot using a versioned format.
2. Write bytes to a temporary file on the same filesystem as the target checkpoint.
3. Flush and fsync the data file.
4. Compute the checksum over the exact serialized bytes.
5. Rename the data file to an immutable name with the generation.
   Fsync the containing directory if the filesystem requires it to ensure the directory entry is durable.
6. Create a temporary manifest containing generation, file name, checksum, format version, and source offsets.
7. Flush and fsync the manifest.
8. Atomically rename the manifest to the committed name.
   Fsync the containing directory if required by the backend/filesystem.
9. Report checkpoint success only after the committed manifest is published.

Recovery reads only committed manifests. Temporary files or generations without a valid manifest are considered uncommitted and can be cleaned up later.

Atomic rename and fsync semantics differ across filesystems, OSes, and storage backends. With object storage, use immutable object keys, checksums, and conditional writes/commit markers instead of assuming renames are atomic.

### 7.2. Checksums and Corruption

Checksums detect truncated or unintentionally altered snapshots. During recovery:
- Read the manifest.
- Check job identity and format version.
- Read snapshot bytes.
- Recompute checksum and compare.
- Deserialize using a supported schema.
- Restore only after all checks pass.

If the newest generation is corrupted, try the previously committed generation. Never patch corrupted snapshot bytes in place or bypass checksums to proceed.

### 7.3. Retention

Retain at least the current checkpoint and several prior generations per recovery policy. Delete an old generation only when:
- A newer generation is committed and verified.
- No active recovery operation references that older generation.
- Pending outputs and source retention still suffice to recover under the promised guarantee.

Checkpoint retention cannot exceed source retention if recovery needs source replay. Coordinate retention policies across checkpoints, source logs, and dead-letter queues.

## 8. Commit Protocol Between Checkpoint and Sink

The checkpoint store and the sink are typically separate systems. Without distributed transactions, a single write cannot be assumed to commit both atomically.

The project uses a simple protocol based on pending outputs and an idempotent sink.

### 8.1. Checkpoint Sequence

1. Coordinator emits a barrier or pauses the source reader at a consistent cut.
2. Wait for all pre-barrier events and related async operations to complete.
3. Build a snapshot containing state, next offsets, and pending outputs.
4. Write the snapshot and manifest under a new generation to the checkpoint store.
5. Begin delivering pending outputs to the sink only after the manifest is committed.
6. For each pending output, call the sink with its deterministic output ID.
7. Once the sink acknowledges success, remove the corresponding output from the pending list in working state.
8. Resume the source reader and continue processing.

In the sequential baseline, the coordinator can keep the source reader paused until pending outputs finish flushing. In high-throughput systems, sink flushing can run asynchronously after checkpointing; in that case, bound the number of generations holding unacknowledged outputs and prevent the pending buffer from growing without limit.

### 8.2. Why Must Snapshots Contain Pending Outputs?

Suppose event offset 12 updated state and created an output. Checkpoint generation 7 stores:
- State already reflecting event offset 12.
- nextOffset is 13.
- Pending output with ID `job-A:0:12`.

If the worker crashes right after generation 7 commits but before the sink writes the output, recovery restores state and nextOffset 13, then resends pending output `job-A:0:12`. Event 12 does not need to be re-read to recreate the output.

If the sink already wrote the output yet the worker crashed before receiving the ACK, recovery still resends the same ID. The idempotent sink returns the existing result and does not create a second record.

### 8.3. Never Remove Pending Outputs Before ACK

The proper order is:

```text
Checkpoint committed
        |
        v
Send output with stable ID
        |
        v
Sink confirms durable write
        |
        v
Remove output from in-memory pending set
        |
        v
Next checkpoint persists the cleared pending set
```

If pending outputs are removed before sink confirmation, a crash can lose outputs. If a crash happens after ACK but before the next checkpoint, the old checkpoint still contains pending outputs; recovery resends them, and the sink deduplicates by ID.

### 8.4. Coordinator Pseudocode

```java
import java.util.ArrayList;
import java.util.List;

void checkpointAndFlush(
    long generation,
    OrderProcessor processor,
    CheckpointStore store,
    IdempotentSink sink
) throws Exception {
    // Source reader is paused at a consistent cut.
    CheckpointSnapshot snapshot = processor.snapshot(generation);

    // Durable commit of state, offsets and pending outputs.
    store.writeCommitted(snapshot);

    List<String> deliveredIds = new ArrayList<>();
    for (PendingOutput pending : snapshot.pendingOutputs()) {
        sink.putIfAbsent(pending.outputId(), pending.value());
        deliveredIds.add(pending.outputId());
    }

    // Only acknowledged outputs are removed from working memory.
    processor.acknowledgeOutputs(deliveredIds);

    // The source reader may resume after this method returns.
}
```

If `writeCommitted` fails, do not send pending outputs from that snapshot and do not report checkpoint success. If the sink fails mid-loop, halt flushing, retain unacknowledged outputs in working state, and do not expand load unboundedly. Recovery from the committed checkpoint will resend the full pending list; the sink safely treats already-written IDs as duplicates.

A real coordinator must ensure source pause/resume in a `try/finally` block, record checkpoint failure state, and distinguish retryable errors from configuration errors. Never swallow exceptions and resume the source as if the checkpoint succeeded.

## 9. Recovery and Replay After Crash

The recovery loader must restore both state and source offsets from the same generation. Never load state from a newer generation while taking offsets from an older generation.

### 9.1. Recovery Sequence

1. Transition the job to recovering state and stop dispatching new events.
2. List committed manifests in descending generation order.
3. Verify job identity, schema version, checksum, and snapshot integrity.
4. Pick the latest valid generation; if corrupted, try earlier generations.
5. Restore customer states and next offsets.
6. Resend all pending outputs using their original output IDs.
7. Only after pending outputs are acknowledged by the sink, start the source from each partition's nextOffset.
8. Resume periodic checkpointing normally.
9. Record recovery duration, replayed output count, and fallback count metrics.

If no valid checkpoint exists, initialize empty state only when the source still retains all data from the initial offset and policy permits rebuilding. If source retention has expired needed data, halt the job and report a recovery error; never start silently with empty state.

### 9.2. Replay Means Reading from the Committed Position

Replay does not mean arbitrarily replaying the entire source. The source reader starts at the checkpoint's `nextOffset` for each partition.

For example, a checkpoint stores:
- Partition 0: nextOffset 100.
- Partition 1: nextOffset 240.

After recovery, partition 0 reads from offset 100, and partition 1 reads from offset 240. Events prior to those positions are already reflected in the checkpoint state.

### 9.3. Replaying Records and Replaying Outputs Are Distinct

- **Record replay:** re-reading events from the source when they were not yet included in a checkpoint.
- **Output replay:** resending outputs already captured in a checkpoint's pending list.

These two replay paths have different goals. Do not re-read records already reflected in a checkpoint merely to recover pending outputs; those outputs are already saved in the snapshot.

## 10. Guarantees: At-Least-Once, Effectively-Once, and Exactly-Once

Guarantees must be stated at concrete boundaries. "Exactly-once" does not mean code never runs twice; after a crash, an event or output may still execute again. What matters is that observable state and results are not duplicated.

| Guarantee | Meaning | Typical conditions |
|---|---|---|
| At-most-once | Results may be lost, never replayed | Advancing offsets before side effects complete |
| At-least-once | No drops within retention, but may write duplicates | Replay from checkpoint and output retries |
| Effectively-once | Retries occur, but observable results are deduplicated | Deterministic IDs and idempotent sink |
| Exactly-once | State, source position, and sink effect commit atomically together | Coordinated transactions or checkpoint-integrated transactional sink |

The project's design targets effectively-once for sinks supporting atomic `putIfAbsent` by output ID. Checkpoints persist state, offsets, and pending outputs under one generation; recovery may resend outputs, yet the sink keeps only one result per ID.

### 10.1. Conditions for an Idempotent Sink

The sink must guarantee:
- Insert-if-absent by output ID is atomic.
- Re-sending the same ID with the same payload creates no new record.
- Same ID with a different payload reports a conflict rather than silently overwriting.
- ACK is returned only after data is durable per the sink's contract.

If a sink only performs blind appends without unique keys or deduplication, the pipeline provides only at-least-once. Never claim effectively-once merely because requests are retried.

### 10.2. When Can It Be Called Exactly-Once?

End-to-end exactly-once requires source position, state updates, and sink effects to commit atomically or be coordinated by a transaction recovery protocol. For instance, the sink participates in a transaction alongside the checkpoint, or the system uses a transactional log/outbox with consumer deduplication managed inside the same transaction.

When the checkpoint store and sink are two independent systems, `putIfAbsent` typically delivers effectively-once observable results, not a general distributed exactly-once transaction.

### 10.3. Output IDs Must Be Deterministic

Never generate output IDs with a random UUID on each replay. IDs must derive from stable event identity or job/source/partition/offset. If code changes and the same input produces a different payload, the sink should raise a conflict to expose non-determinism or version mismatches.

## 11. Checkpoint Barriers in Multi-Stage Graphs

The baseline has one stateful operator, so it can pause the source, wait for in-flight events to finish, and take a snapshot. Real graphs have multiple operators, queues, and parallel branches; the coordinator must form a consistent cut across the entire graph.

### 11.1. Barrier Propagation

The coordinator injects a barrier tagged with a checkpoint ID. Sources insert the barrier at a deterministic position in each partition. Each operator:
1. Finishes processing all records preceding the barrier.
2. Forwards the barrier to output edges.
3. Snapshots local state.
4. Sends an ACK to the coordinator.
5. Resumes processing post-barrier records according to its mode.

For operators with multiple inputs, alignment is required: wait for the barrier to arrive on all inputs before snapshotting combined state. Records from inputs that already received the barrier may need buffering until remaining inputs reach the same checkpoint.

### 11.2. Fork and Join

In forked graphs, barriers must traverse every branch. The coordinator acknowledges the graph-wide checkpoint only when all required operators/subtasks have ACKed snapshots for the same checkpoint ID.

At joins, barrier alignment ensures state is captured at a consistent cut; if one branch snapshots early while the other still processes pre-barrier records, joined state could reflect two inconsistent points in time.

### 11.3. Async Operators and In-Flight Requests

With CompletableFuture or Reactive Streams, an operator may have pending I/O requests when a barrier arrives. There are two options:
- Wait for all pre-barrier requests to finish before snapshotting.
- Persist enough in-flight info, request IDs, and state to recover them.

The baseline picks the first option to reduce complexity. Never snapshot an offset past an incomplete async request unless that request's state/output is captured.

## 12. Testing Recovery with Fault Injection

Recovery is trustworthy only after testing crashes at every commit boundary. Do not test only clean restarts.

### 12.1. Fault Points to Simulate

| Fault point | Possible leftover state | Expected recovery outcome |
|---|---|---|
| Before writing snapshot | Only older committed checkpoint exists | Use older checkpoint and replay new records |
| While writing temporary snapshot | Temp file or partial bytes | Ignore uncommitted generation |
| After snapshot write, before manifest | Snapshot data exists, manifest uncommitted | Ignore that generation |
| After manifest committed, before sink write | Pending outputs remain in checkpoint | Restore and resend pending outputs |
| After sink write, before worker ACK | Sink already has output, worker unaware | Resend same ID; sink deduplicates |
| After ACK, before next checkpoint | Old checkpoint still holds pending outputs | Replay outputs; sink deduplicates |
| While source processes post-checkpoint records | New state/offsets uncommitted | Restore old checkpoint and replay those records |
| Corrupted checksum on latest checkpoint | Latest generation invalid | Fall back to prior committed generation |

### 12.2. Core Test Scenarios

**Scenario A — Crash before checkpoint commit**

1. Process a batch of events.
2. Inject failure before manifest commits.
3. Restart job.
4. Verify loader selects the earlier generation.
5. Verify source replays events not yet in that checkpoint.
6. Verify final state matches an independent calculation over all inputs.

**Scenario B — Crash after checkpoint, before sink**

1. Process events and create pending outputs.
2. Commit checkpoint containing state, offsets, and pending outputs.
3. Stop worker before calling sink.
4. Restart.
5. Verify pending outputs are delivered.
6. Verify source starts at nextOffset without reprocessing events already reflected in the snapshot.

**Scenario C — Sink wrote, ACK lost**

1. Sink stores output by output ID.
2. Simulate connection drop before worker receives ACK.
3. Restart and replay pending outputs.
4. Verify sink holds only one output for that ID.
5. Verify payload hash matches the first write.

**Scenario D — Corrupted latest checkpoint**

1. Create at least two committed generations.
2. Flip one byte in the latest generation's snapshot or use a test store returning a bad checksum.
3. Start recovery.
4. Verify the latest generation is rejected.
5. Verify the prior generation loads and the source replays the missing tail.

### 12.3. Test Invariants

After every scenario, verify:
- `orderCount` equals the number of valid processed events per customer.
- `totalAmountCents` equals the sum of cents for those events.
- nextOffset never advances past events unreflected in state.
- Every output ID has only one observable result in the sink.
- No pending output is removed before sink confirmation.
- No record is silently skipped due to an offset gap.
- Recovery never chooses an uncommitted or checksum-failing snapshot.

Use fixed test data, deterministic offsets, and fault hooks at each boundary. Never use random sleeps to induce races; use controllable latches or callbacks to trigger failures at exact points.

### 12.4. Idempotent Sink Test Example

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class InMemoryIdempotentSink implements IdempotentSink {
    private final Map<String, CustomerSummary> rows = new HashMap<>();

    @Override
    public synchronized void putIfAbsent(
        String outputId,
        CustomerSummary value
    ) {
        CustomerSummary existing = rows.putIfAbsent(outputId, value);
        if (existing != null && !existing.equals(value)) {
            throw new IllegalStateException("Output ID payload conflict");
        }
    }

    synchronized int size() {
        return rows.size();
    }
}

class IdempotentSinkTest {
    @Test
    void repeatedDeliveryCreatesOneVisibleOutput() throws Exception {
        InMemoryIdempotentSink sink = new InMemoryIdempotentSink();
        CustomerSummary output = new CustomerSummary(
            "job-A:0:12", "event-12", "customer-7", 3, 12500
        );

        sink.putIfAbsent(output.outputId(), output);
        sink.putIfAbsent(output.outputId(), output);

        assertEquals(1, sink.size());
    }
}
```

This is an in-memory sink to test the contract. Production sinks require unique constraints or equivalent atomic operations on durable storage. Tests should also cover same output ID with differing payloads and confirm the sink raises a conflict.

## 13. Integrating with CompletableFuture and Reactive Streams

When transformations perform async I/O, checkpoints must know clearly which work has started, which has finished, and which has emitted outputs.

### 13.1. CompletableFuture

If a record spawns a future calling an external service, never advance nextOffset past that record and snapshot state as if the future finished. You can:
- Stop dispatching new records when a barrier arrives.
- Wait for all pre-barrier futures to complete.
- Apply results to state and pending outputs.
- Then snapshot offsets.

If higher throughput is needed, design an in-flight registry with request IDs, input references, and recoverable status. On restart, the system must know which requests to re-issue, and the sink needs idempotency for side effects.

`orTimeout` or cancelling a future changes only JVM future state; it does not guarantee the external system stopped processing the request. Use deadlines and idempotency at service boundaries.

### 13.2. Reactive Streams

With Reactive Streams, a barrier is a control signal traveling with the stream and handled per operator semantics. When a barrier arrives:
- Stop requesting additional upstream data if needed.
- Complete or capture state of already-demanded elements.
- Ensure buffers/prefetch are in a consistent state.
- Snapshot operator state and corresponding offsets.
- Propagate the barrier downstream.

Never drop barriers in custom operators. Never snapshot an upstream offset beyond the elements downstream has processed unless in-flight/buffered state is persisted for recovery.

### 13.3. Backpressure During Checkpointing

Checkpointing can briefly pause sources. If sources keep pushing into unbounded queues, checkpoint pauses cause memory growth. Use bounded queues, backpressure, or durable source logs to absorb pauses.

Monitor checkpoint duration and alignment time. A barrier delayed by one slow branch can inflate in-flight state and queue occupancy.

## 14. State Schema Evolution and Compatibility

State outlives individual deployments. When state schemas change, older checkpoints may still be used for recovery.

For example, version 1 stores only `orderCount` and `totalAmountCents`; version 2 adds `lastOrderAt` or changes currency representation. Never assume old snapshots deserialize directly into new classes.

### 14.1. Format Versioning

Each checkpoint carries a format version and job/operator version. Recovery must:
- Recognize supported versions.
- Run explicit migrations if applicable.
- Verify invariants after migration.
- Write new checkpoints in the current version.
- Retain old checkpoints until migration is verified.

### 14.2. Testable Migrations

Migrations should be deterministic functions from old versions to new versions, tested against checkpoint fixtures generated by older versions. If migration fails, halt recovery and keep original files for investigation.

Never deserialize untrusted data with Java native serialization. Use a versioned schema format with validation; bound payload sizes before parsing.

### 14.3. Changing Partitioning or Keys

Changing partitioners can route a customer to a different partition. Old checkpoint offsets cannot automatically translate to a new topology without a state repartition/rebuild procedure.

When changing partition counts or keying strategies:
- Establish a migration boundary.
- Drain or checkpoint the old graph.
- Rebuild/repartition state from durable sources or state exports.
- Create a new checkpoint tagged with the topology version.
- Resume the new topology only after verifying counts and aggregates.

## 15. Checkpoint Metrics and Operations

Measure checkpointing as a first-class pipeline stage.

| Metric | Meaning |
|---|---|
| `checkpoint_generation` | Latest committed generation |
| `checkpoint_duration_seconds` | Time to build and commit a checkpoint |
| `checkpoint_bytes` | Snapshot size |
| `checkpoint_age_seconds` | Age of the latest committed checkpoint |
| `checkpoint_failures_total` | Count of failed checkpoints |
| `checkpoint_fallback_total` | Count of recoveries falling back to older generations |
| `recovery_duration_seconds` | Time from recovery start to resuming |
| `replay_records_total` | Count of replayed source records |
| `replay_outputs_total` | Count of resent pending outputs |
| `pending_outputs` | Count of outputs awaiting ACK |
| `source_lag_records` | Distance between source head and nextOffset |
| `sink_deduplicated_total` | Count of existing output IDs seen by sink |

Metrics must have bounded labels such as job, operator, partition, or outcome. Never use event IDs or customer IDs as metric labels.

Alerts should fire when:
- Checkpoint age exceeds threshold.
- Checkpoints fail repeatedly.
- Pending outputs grow persistently.
- Recovery fallbacks spike abnormally.
- Source lag rises while sink throughput drops.
- Recovery duration exceeds RTO target.

### 15.1. Recovery Objectives

Define:
- **RPO:** amount of data that may need replay or could be lost under the stated guarantee.
- **RTO:** maximum time allowed to recover and resume processing.
- **Checkpoint interval:** frequency of creating checkpoints.
- **Replay window:** amount of source data needing to be re-read after a crash.

Short checkpoint intervals generally reduce the replay window at the cost of higher snapshot and I/O overhead. Long intervals reduce overhead but increase recovery time and replay volume. Choose based on RPO/RTO and measure under realistic workloads.

## 16. Sample Data and Expected State

Assume the source partitions by customer ID. All events for the same customer go to one partition.

| Partition | Offset | Event ID | Customer | Amount (cents) |
|---:|---:|---|---|---:|
| 0 | 0 | evt-a-1 | customer-A | 1200 |
| 0 | 1 | evt-a-2 | customer-A | 500 |
| 1 | 0 | evt-b-1 | customer-B | 800 |
| 1 | 1 | evt-b-2 | customer-B | 250 |

After processing all four events, state must be:

| Customer | orderCount | totalAmountCents |
|---|---:|---:|
| customer-A | 2 | 1700 |
| customer-B | 2 | 1050 |

The corresponding checkpoint must contain:
- Partition 0 nextOffset = 2.
- Partition 1 nextOffset = 2.
- Both customers' states as shown above.
- Pending outputs containing outputs not yet acknowledged by the sink at snapshot time.

If the checkpoint is taken after all four events are processed but before sink writes, pending outputs hold four entries. Once the sink acknowledges all four outputs and the next checkpoint generation is created, the new generation's pending list is empty.

### 16.1. Simulating Crashes

Create test modes stopping execution at:
- After processing partition 0 offset 1, before checkpointing.
- After checkpoint generation 1 commits, before sending pending outputs.
- After sink writes the first output, before ACK.
- After all outputs are acknowledged by the sink, before the next checkpoint generation.

After each restart, compare final state and sink outputs against a crash-free run.

## 17. Implementation Milestones

### Milestone 1 — Data Model and Processor

- Create `OrderEvent`, `CustomerState`, `CustomerSummary`, `PendingOutput`, and `CheckpointSnapshot`.
- Implement `OrderProcessor.accept`.
- Check contiguous offsets, duplicates, and gaps.
- Verify totals use integer cents and overflow is detected.
- Write tests for multiple customers and multiple partitions.

### Milestone 2 — Checkpoint Store

- Create the `CheckpointStore` interface.
- Write an in-memory test store simulating commit success/failure.
- Write a file store using snapshot bytes, checksums, manifests, and immutable generations.
- Recovery loader ignores temp files, missing manifests, and bad checksums.
- Retain prior generation for fallback.

### Milestone 3 — Idempotent Sink

- Create `IdempotentSink`.
- Derive stable output IDs from job/partition/offset.
- Ensure insert-if-absent is atomic.
- Same ID/same payload is a safe duplicate.
- Same ID/different payload raises a conflict error.

### Milestone 4 — Checkpoint Coordinator

- Pause source at barrier.
- Wait for in-progress events to complete.
- Snapshot state, next offsets, and pending outputs.
- Commit snapshot and manifest.
- Flush pending outputs to sink.
- Clear pending entries from working state only after ACK.
- Resume source once the protocol completes.

### Milestone 5 — Recovery

- Select newest committed generation with valid checksum.
- Restore state and offsets from the same snapshot.
- Resend pending outputs.
- Resume each source partition from nextOffset.
- Do not proceed if source retention no longer covers replay.

### Milestone 6 — Fault Injection

- Add hooks before/after each commit point.
- Run crash and corruption scenarios.
- Verify state, offsets, and sink outputs.
- Verify retries do not duplicate side effects.
- Record recovery times and replay volumes.

### Milestone 7 — Async Extension

- Integrate CompletableFuture or Reactive Streams.
- Pass barriers through operators.
- Wait for or persist in-flight state.
- Bound queues/prefetch.
- Measure checkpoint alignment and pause durations.

### Milestone 8 — Distributed Extension

- Snapshot per subtask/partition.
- Each subtask writes a sub-manifest and ACKs by checkpoint ID.
- Coordinator commits global manifest once all mandatory subtasks have ACKed.
- Recovery restores only a complete global generation.
- Test worker disconnection during barrier alignment.

## 18. Acceptance Criteria

| Item | Pass criteria |
|---|---|
| State correctness | Counts and total amounts match independent computation |
| Offset correctness | nextOffset is always the position right after snapshotted events |
| Consistent checkpoint | State, offsets, and pending outputs share the same generation |
| Durable commit | Without a committed manifest, checkpoint is never selected |
| Corruption handling | Bad checksum triggers fallback or clear failure |
| Replay | Records not yet in checkpoint are re-read from source |
| Pending outputs | Pending outputs are replayed after recovery |
| Sink deduplication | Each output ID yields only one observable result |
| Retry safety | Same ID/same payload retries safely; differing payload raises conflict |
| Crash recovery | All fault points yield expected outcomes |
| Schema evolution | Unsupported versions rejected; migrations tested |
| Resource control | Checkpoint pauses do not create unbounded queues |
| Observability | Generation, duration, age, pending, replay, and fallback metrics exist |
| Operations | Retention, RPO/RTO, alerts, and fallback procedures defined |

### 18.1. Deliverables

Deliver:
- Processor and data model source code.
- `CheckpointStore` with manifest format.
- `IdempotentSink` or adapter to a unique-keyed sink.
- Checkpoint coordinator and recovery loader.
- Unit tests for processor, snapshots, and sink.
- Fault-injection tests for commit boundaries.
- Sample dataset with expected state.
- Graph and commit/recovery sequence diagrams.
- Short README explaining how to run tests, configure checkpoint interval, and simulate crashes.
- Guarantee report: at-least-once/effectively-once/exactly-once with exact conditions.

## 19. Runbook When a Job Needs Recovery

When a worker crashes or checkpointing fails, operate in a fixed sequence:

1. Mark the job as recovering and stop admitting new work.
2. Check whether the source still retains data starting from the target checkpoint's nextOffset.
3. Select the newest committed manifest and verify checksum/schema.
4. If the checkpoint is bad, fall back to the prior generation and emit an audit event.
5. Restore state and offsets from the same snapshot.
6. Flush pending outputs through the idempotent sink; watch for conflicts.
7. Start the source reader at each partition's nextOffset.
8. Monitor source lag, replay rate, pending outputs, and checkpoint age.
9. Mark the job healthy only once state/sink invariants hold and a new checkpoint commits successfully.

If no valid checkpoint exists or source retention has expired, never automatically start from offset 0 while the sink still holds old outputs. Halt the job and require a controlled rebuild or restore from a compatible backup.

### 19.1. Error Classification

| Error | Action |
|---|---|
| Checkpoint write timeout | Retain older generation; retry within budget |
| Snapshot checksum mismatch | Reject bad generation, fall back |
| Unsupported format version | Halt recovery, run tested migration |
| Sink unavailable | Retain pending outputs, backoff and circuit breaker |
| Output ID conflict | Stop involved plugin/job version and investigate non-determinism |
| Source offset expired | Stop job, rebuild or restore from archive |
| Repeated worker crash | Quarantine poison record/plugin version |

### 19.2. Post-Recovery Checks

Compare:
- State aggregates against independent reconciliation.
- Sink output ID count against expected event count.
- Pending output count after flush.
- Source nextOffset vs. source head.
- New checkpoint generation after the job stabilizes.
- Duplicate/conflict/error counters.

## 20. Scaling from Full Snapshots to a Production State Backend

Snapshotting the entire map works for small projects, yet cost scales with total state size. For large state, reduce checkpoint time and write volume.

### 20.1. Incremental Checkpoints and Changelogs

Instead of rewriting full state every time:
- Store a base snapshot per generation.
- Log changelogs of keys modified since the snapshot.
- Manifest references the base snapshot and required changelog segments.
- Recovery loads the base snapshot and applies changelog segments in order.
- Periodically compact into a new base snapshot to bound replay.

Every segment needs a checksum, sequence range, and generation. Never delete segments still referenced by committed manifests.

### 20.2. Embedded Database State Backends

An embedded key-value store backend can hold state larger than in-memory maps and snapshot by file/segment. Manage:
- Write-ahead log or backend durability mechanisms.
- Snapshot consistency with source offsets.
- Compaction and disk space.
- Backup/restore.
- Schema migration.
- Locking to prevent two workers from opening one job's state simultaneously.

Even when the backend has its own durability, state and source offsets must still be bound under the same checkpoint protocol.

### 20.3. Remote Checkpoint Storage

For object storage or distributed filesystems:
- Use immutable object keys scoped by job/generation.
- Verify checksums after upload.
- Write committed manifests via conditional writes or commit markers.
- Publish the manifest only after all required objects finish uploading.
- Clean up incomplete multipart uploads and unreferenced objects.
- Enforce read/write permissions and encrypt checkpoint data.

Do not assume object listings are ordered or renames are atomic. The manifest is the source of truth for which generation is committed.

### 20.4. Protecting Checkpoint Data

Checkpoints may contain sensitive business data. Apply:
- Encryption at rest and TLS in transit.
- Access control per job/tenant.
- Key rotation and access auditing.
- Retention/deletion policies.
- Never write unnecessary secrets into state.
- Checksums to detect corruption; signatures/MACs if authenticity and tamper protection are required.

Checksums do not authenticate against an attacker who can alter both snapshot and manifest. If the threat model requires tamper resistance, use a MAC/signature with separately protected keys.
