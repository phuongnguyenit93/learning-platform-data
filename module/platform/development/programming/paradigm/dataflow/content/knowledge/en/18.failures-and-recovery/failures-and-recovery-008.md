# Coordinating Checkpoints Across Branches and In-Flight Channels

## Learning objectives

After this lesson, learners will be able to:

- Explain why distributed pipelines need consistent snapshots across multiple operators, branches, and data channels.
- Describe checkpoint barriers, checkpoint IDs, source positions, and how barriers traverse a dataflow graph.
- Analyze **consistent cuts** and why multi-input operators must coordinate barrier alignment.
- Explain aligned checkpoints: blocking inputs that received barriers, waiting for remaining inputs, and snapshotting state at one logical boundary.
- Distinguish alignment delay, backpressure, channel state, and unaligned checkpoints.
- Explain how checkpoints handle broadcasts, joins, splits, multiple sources, and feedback edges.
- Distinguish aligned/unaligned checkpoints from synchronous/asynchronous snapshots.
- Restore state, source offsets, and in-flight records consistently from completed checkpoints.
- Design checkpointing and sink commits for at-least-once or exactly-once per contract.
- Interpret checkpoint metrics to diagnose prolonged alignment, timeouts, bloated checkpoints, or faulty recoveries.

In **Dataflow Programming**, a data stream frequently splits into concurrent branches—for example, one branch normalizes records while another runs fraud checks, followed by a join or aggregate merging results. When the system captures a checkpoint, it must record mutually consistent states across all branches and any data currently in flight between them.

If each branch snapshots state at arbitrary times, recovery can skip or duplicate records. For instance, branch A may record a transaction in its state while branch B has not yet processed the matching event, yet both snapshots get paired into one checkpoint. On recovery, a join or aggregate sees an impossible state that could never occur in a valid execution.

Checkpoint barriers establish a logical boundary to coordinate snapshots. For multi-input operators, the runtime handles barriers arriving on each channel. When barriers arrive skewed in time, the runtime must either wait and align them or capture the records sitting inside channels.

## 1. The checkpoint problem on multi-branch dataflows

Consider an order-processing pipeline:

```mermaid
flowchart TD
    SRC["Order source"] --> SPLIT["Route events"]
    SPLIT --> A["Branch A: enrich customer"]
    SPLIT --> B["Branch B: fraud checks"]
    A --> JOIN["Join by orderId"]
    B --> JOIN
    JOIN --> AGG["Update order state"]
    AGG --> SINK["Transactional sink"]
```

Branches A and B receive events for the same orders, running different logic at different speeds. The join combines both branches' outputs.

Suppose the source emits:

1. Order O-17.
2. Order O-18.
3. Checkpoint barrier C-42.
4. Order O-19.

Barrier C-42 separates pre-checkpoint data from post-checkpoint data. Each branch must process pre-barrier records in channel order, snapshot state at that boundary, and forward the barrier downstream.

If branch A delivers its barrier early while branch B is still processing pre-barrier records, the join cannot snapshot immediately. It must wait for branch B to reach the same checkpoint ID, or use a mechanism that snapshots records sitting inside channels.

### 1.1. Components of a checkpoint

A distributed checkpoint typically involves:

- **Checkpoint ID:** unique identifier for a snapshot run.
- **Source position:** offsets, sequences, split positions, or cursors consumed so far.
- **Operator state:** internal state of each subtask at the checkpoint boundary.
- **Channel state:** in-flight records between operators if the checkpoint mode snapshots them.
- **Sink state/transactions:** metadata needed to commit or abort matching outputs.
- **Checkpoint metadata:** operator/subtask mappings, state handles, and coordination info for restoration.

A checkpoint is complete only once the coordinator receives all required acknowledgements and persists metadata per runtime semantics. A single subtask succeeding does not mean the whole graph has a valid checkpoint.

## 2. Consistent cuts and logical boundaries

A distributed snapshot must form a **consistent cut**: combined process and channel states correspond to a valid execution history.

In dataflows, picture a cut dividing records into two sets:

- Records before the boundary are already reflected in checkpointed state.
- Records after the boundary are excluded from that state, or captured inside channel state to resume after restore.

### 2.1. Why arbitrary snapshots break correctness

Suppose a source sends event X to two branches:

- Branch A processed X and incremented its counter to 1.
- Branch B has not processed X yet because the record is still in transit on the channel.

Snapshotting A after X and B before X yields an inconsistent combined state. Post-restore, a join might observe only one half of event X or reprocess one half without the other.

Checkpoints must keep both sides of every channel aligned with the boundary. Aligned checkpoints achieve this via barriers and waiting for all inputs; unaligned checkpoints persist in-flight records inside channel state.

### 2.2. Relation to distributed snapshots

The consistent cut concept follows classic distributed snapshot principles: record local component states alongside in-transit message information so restoration never violates causality.

In stream processors, checkpoint barriers propagate this boundary across the topology. Application developers rarely inject barriers manually; sources, operator runtimes, and the checkpoint coordinator manage them.

## 3. How checkpoint barriers work

When the coordinator triggers checkpoint C:

1. Coordinator assigns checkpoint ID C and notifies participating sources.
2. Sources capture required input positions, such as offsets or split positions.
3. Sources inject barrier C into every output channel in record order.
4. Operators receive barriers, align inputs if required, snapshot state, and forward barriers downstream.
5. Sinks participate in snapshots/commits per supported protocol.
6. Tasks send acknowledgements back to the coordinator.
7. Once required acknowledgements arrive and metadata commits durably, checkpoint C is marked complete.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant S as Source
    participant A as Branch A
    participant B as Branch B
    participant J as Join
    participant K as Sink
    C->>S: Trigger checkpoint C
    S->>S: Snapshot source position
    S->>A: Records before C, then barrier C
    S->>B: Records before C, then barrier C
    A->>J: Process records, then barrier C
    B->>J: Process records, then barrier C
    J->>J: Align barriers and snapshot state
    J->>K: Forward barrier C
    K->>C: Acknowledge snapshot
    A->>C: Acknowledge snapshot
    B->>C: Acknowledge snapshot
    J->>C: Acknowledge snapshot
    C->>C: Mark checkpoint C complete
```

This is a conceptual flow; exact acknowledgement ordering may vary. What matters is that the coordinator declares completion only when all mandatory components have participated and metadata is restorable.

### 3.1. Barriers follow record ordering

On FIFO channels, barriers travel strictly after all records belonging to the pre-checkpoint slice. Operators must never process post-barrier records as though they belonged to pre-checkpoint state.

Once a barrier crosses an output channel, downstream knows all pre-barrier records on that channel arrived prior to boundary C. Multi-input operators wait for matching barriers across all input channels to capture an aligned snapshot.

### 3.2. Same checkpoint ID across every branch

All branches of a checkpoint coordinate under the same ID. If one branch processes barrier C-42 while another snapshots C-43, the runtime cannot arbitrarily mix those two states into one checkpoint.

Checkpoints may abort or be subsumed by newer ones depending on coordinator policy. State handles from incomplete checkpoints must never be treated as a committed global snapshot.

## 4. Aligned checkpoints and barrier alignment

**Aligned checkpoints** align barriers across all input channels before snapshotting operator state.

Suppose a join subtask has two inputs:

- Input 0 receives barrier C-42 early.
- Input 1 still has pre-C-42 records in flight.

When the barrier reaches input 0, the runtime pauses reading from input 0. Input 1 keeps running to drain pre-barrier records. When barrier C-42 reaches input 1, both inputs share the boundary. The runtime snapshots join state and forwards the barrier downstream.

```mermaid
flowchart TD
    A["Barrier C arrives on input 0"] --> BLOCK["Block input 0"]
    BLOCK --> WAIT["Continue consuming input 1"]
    WAIT --> B["Barrier C arrives on input 1"]
    B --> ALIGN["All inputs aligned"]
    ALIGN --> SNAP["Snapshot operator state"]
    SNAP --> FORWARD["Forward barrier downstream"]
    FORWARD --> RELEASE["Unblock inputs"]
```

### 4.1. Alignment sequence

For an operator with N input channels:

1. Receive barrier C on the first channel.
2. Mark that channel as having reached C and pause reading subsequent records from it.
3. Continue processing channels that have not yet seen barrier C.
4. When barrier C reaches the last channel, all inputs are aligned.
5. Snapshot operator state.
6. Forward barrier C to all output channels.
7. Unblock paused inputs and resume buffered records.

When a logical input spans multiple physical channels, alignment tracks every physical channel feeding that subtask—not just logical input names.

### 4.2. Two-branch join example

Suppose branch A is faster than branch B:

| Time | Input A | Input B | Join action |
| --- | --- | --- | --- |
| T1 | Barrier C arrives | Processing pre-C records | Block A, continue B |
| T2 | Post-C records queue on A | Pre-C records continue arriving | Hold post-C records on A |
| T3 | A still waiting | Barrier C reaches B | Both inputs aligned |
| T4 | — | — | Snapshot join state and forward barrier |
| T5 | A unblocked | B unblocked | Resume processing post-C records |

Snapshotting before T3 creates mismatched state across inputs. Waiting until T3 preserves a consistent cut while incurring delay from the slower input.

### 4.3. Barrier alignment time

Alignment time is how long an operator waits between the first barrier arriving and the last required barrier arriving.

It depends on:

- Speed differences across inputs.
- Upstream/downstream backpressure.
- Network congestion and buffer availability.
- Skew across partitions.
- Processing time of remaining pre-barrier records.
- Number of input channels requiring alignment.

One lagging channel stalls the entire operator even when other channels reached the barrier early. This explains why checkpoint duration climbs under data skew or downstream bottlenecks.

## 5. Branches, fan-out, joins, and broadcasts

Checkpoints must traverse every topology branch contributing to output state.

### 5.1. Fan-out and splits

When an operator emits to multiple outputs, checkpoint barriers must propagate down every output channel per runtime rules. A branch receiving zero business records for a period still needs checkpoint progress markers; otherwise downstream waits forever for barriers.

Under splits/selects, business records route selectively, yet checkpoint barriers must traverse the topology regardless of whether a branch saw business traffic at that instant.

### 5.2. Multi-input joins

Joins hold state from multiple inputs to match records. Barrier alignment ensures the join snapshot reflects compatible boundaries across inputs. If a join maintains large state, both snapshot and alignment times can be substantial.

On restore, joins reload state from a single checkpoint ID and resume each input from its matching source position. Never restore input A from a newer checkpoint than input B if both feed the same join state.

### 5.3. Broadcast state

With broadcasts, configuration records go to every subtask, each keeping a local copy of broadcast state. Checkpoints must ensure broadcast state and normal record state snapshot at compatible boundaries.

If one branch applies a policy update pre-barrier while another applies it post-barrier, uncoordinated snapshots leave subtasks running mixed policies after restore. Barrier ordering and alignment keep broadcast state consistent across the checkpoint.

### 5.4. Feedback edges and loops

In cyclic dataflows with feedback edges, records circle back to earlier operators. Checkpoints must account for records sitting on feedback channels. Ignoring feedback edges risks dropping or mis-counting emitted records still circulating back into the loop.

Runtimes may require special barrier/epoch protocols for loops or restrict cyclic topologies. Never assume engines handle cyclic graphs identically to DAGs; check the framework's specific checkpoint semantics.

## 6. Backpressure and the cost of aligned checkpoints

In aligned checkpoints, inputs that already received barriers pause until remaining inputs catch up. New records arriving on blocked inputs sit in buffers or queues.

When alignment drags on:

- Blocked channel buffers fill up.
- Backpressure propagates upstream.
- Subsequent barriers or new checkpoints stall.
- Record latency rises.
- Checkpoints risk timing out.

### 6.1. A common scenario

Branch A runs fast and receives barrier C immediately. Branch B calls an external service and lags. The join blocks A while waiting for B. Meanwhile, fresh records from A accumulate in network buffers or push backpressure all the way up to the source.

This is not necessarily a deadlock; it may simply be slow alignment from one lagging input. Check whether barriers continue advancing on remaining channels, whether queues are growing, and whether an operator is blocked on an external resource.

### 6.2. Separating alignment time from snapshot write time

Checkpoint duration comprises distinct phases:

- Start delay: time from trigger until the task begins checkpointing.
- Alignment: time waiting for barriers across inputs.
- Synchronous snapshot: time creating state handles or synchronous copies.
- Asynchronous persistence: time writing state to remote storage asynchronously.
- Acknowledgement/coordination: time completing and persisting metadata.

Looking only at total duration hides whether checkpoints are slow due to skewed inputs, massive state, sluggish storage, or coordinator bottlenecks.

## 7. Unaligned checkpoints and channel state

When barrier alignment stalls under heavy backpressure, some runtimes offer **unaligned checkpoints**. Instead of waiting for every input channel to reach the barrier before proceeding, the runtime snapshots in-flight records sitting inside network channels directly.

An unaligned checkpoint typically captures:

- Operator state at the checkpoint boundary.
- Source positions.
- Channel state holding buffered records awaiting processing after restore.
- Metadata linking channel state to respective input/output channels.

```mermaid
flowchart TD
    TRIGGER["Checkpoint barrier arrives"] --> SNAP["Snapshot operator state"]
    TRIGGER --> CHANNEL["Capture in-flight channel data"]
    SNAP --> META["Store state handles + metadata"]
    CHANNEL --> META
    META --> COMPLETE["Complete consistent checkpoint"]
```

### 7.1. Aligned vs. unaligned differences

| Criterion | Aligned checkpoint | Unaligned checkpoint |
| --- | --- | --- |
| Input handling | Blocks inputs after barrier, waits for remaining inputs | Proceeds without waiting for full barrier alignment |
| In-flight records | Processed pre-snapshot or held post-barrier in runtime buffers | Persisted inside channel state for recovery |
| Alignment delay | High when one input lags | Cuts alignment waiting |
| Checkpoint size | Smaller; avoids storing queued alignment buffers | Larger due to channel state |
| Restore | Restores operator/source state per cut | Also restores channel state and replays in-flight records |
| Best fit | Balanced load, fast alignment | Prolonged backpressure or severe input skew |

Unaligned checkpoints still enforce consistent cuts. They do not mean "each branch snapshots whenever it wants" or allow inconsistent state. The runtime preserves transit records via channel state.

### 7.2. Trade-offs of unaligned checkpoints

Advantages:

- Cuts barrier alignment waits when channels congest.
- Allows checkpoints to complete during sustained backpressure.
- Reduces checkpoint timeouts caused solely by barriers queuing behind large buffers.

Trade-offs:

- Checkpoints grow larger from persisted channel state.
- Writing checkpoints consumes extra network, disk, and storage bandwidth.
- Restores must read and inject in-flight records.
- Massive backlogs inflate channel state and lengthen recovery.
- Not every operator, connector, or runtime supports unaligned mode equally.

Unaligned checkpoints do not fix chronic processing bottlenecks. If ingestion consistently outpaces downstream capacity, backlogs still grow; address capacity, partitioning, or backpressure directly.

### 7.3. Channel state during restore

When restoring an unaligned checkpoint, the runtime injects channel state back into matching input channels in proper relative order per snapshot semantics. Processing resumes seamlessly alongside restored operator state and source positions.

Restoring operator state without channel state drops records that left sources without reaching operator state. Replaying them from sources while also restoring channel copies processes records twice. Channel state, source offsets, and operator state must restore together as one unified checkpoint.

## 8. Aligned/unaligned and synchronous/asynchronous are orthogonal axes

Two pairs of terms are frequently confused:

- **Aligned vs. unaligned** describes how the runtime handles barriers and in-flight channel records.
- **Synchronous vs. asynchronous snapshots** describes how snapshots are captured and persisted to storage.

Once an operator hits its snapshot boundary, the runtime can take a fast synchronous handle or copy-on-write view, then flush state to storage asynchronously in the background. Asynchronous persistence does not turn an aligned checkpoint into an unaligned checkpoint.

Example:

1. Aligned checkpoint waits for all input barriers.
2. Operator takes a consistent state snapshot.
3. Runtime resumes task processing while uploading snapshotted state in the background.

This remains an aligned checkpoint despite asynchronous persistence.

Some state backends also support incremental checkpoints, writing only new or mutated state segments. Incremental snapshotting is a storage optimization, independent of whether barriers aligned.

## 9. Checkpoint coordinator and checkpoint lifecycle

The coordinator manages checkpoint IDs, triggers, timeouts, acknowledgements, and completion status.

### 9.1. Conceptual states

| State | Meaning |
| --- | --- |
| Triggered | Coordinator initiated the checkpoint |
| In progress | Barriers traverse the graph and tasks snapshot |
| Acknowledged | A task reported snapshot success |
| Completed | Required acknowledgements and metadata persisted |
| Failed | A task failed, timed out, or snapshot errored |
| Cancelled/subsumed | Checkpoint aborted or superseded by a newer one per policy |

Exact state names depend on the engine. What matters is that only completed checkpoints serve as reliable recovery points under the runtime contract.

### 9.2. Why wait for all branches?

A DAG may contain multiple sinks or stateful branches. If a checkpoint completes when branch A ACKs while branch B has not snapshotted, the coordinator cannot guarantee a consistent global recovery point.

Coordinators track acknowledgements across participating tasks. If any task fails or times out, the checkpoint aborts and the runtime tries again on the next cycle.

### 9.3. Storage and metadata

State files may finish uploading while the checkpoint remains incomplete if metadata has not committed. Conversely, metadata pointing to missing state handles leaves a checkpoint un-restorable.

Ensure:

- State storage provides durability and proper permissions.
- Metadata commits durably before marking completion.
- Cleanup never deletes state still referenced by completed checkpoints.
- Retention keeps enough checkpoints to meet recovery policies.

## 10. Failure recovery from checkpoints

When a task or worker fails, the runtime normally restores from the latest completed checkpoint per policy:

1. Select a restorable completed checkpoint.
2. Restore all operators/subtasks from that same checkpoint ID.
3. Restore source offsets/splits/cursors.
4. For unaligned checkpoints, restore channel state and in-flight records.
5. Restart the topology and resume post-cut records.
6. Finalize sink transactions or replay outputs per configured semantics.

```mermaid
flowchart TD
    FAIL["Task / worker failure"] --> SELECT["Select latest completed checkpoint"]
    SELECT --> RESTORE["Restore operator state"]
    SELECT --> SOURCE["Restore source positions"]
    SELECT --> CHANNEL["Restore channel state if present"]
    RESTORE --> RESTART["Restart tasks"]
    SOURCE --> RESTART
    CHANNEL --> RESTART
    RESTART --> REPLAY["Replay / continue records"]
    REPLAY --> SINK["Commit output according to sink protocol"]
```

### 10.1. Never mix state across different checkpoint IDs

Suppose branch A completed checkpoint C-10 while branch B only partially wrote C-11. Never restore A from C-10 alongside temporary C-11 files from B as a "consistent" graph.

Restores must pull from one unified completed checkpoint—combining state handles, source positions, and channel state from the exact same checkpoint ID.

### 10.2. Incomplete checkpoints

Incomplete checkpoints may leave behind partial state files or acknowledgements without forming a valid global recovery point. Runtimes ignore or clean up those artifacts per policy and fall back to the prior completed checkpoint.

Never cherry-pick the newest state file per operator independently; that stitches incompatible execution points together.

## 11. Checkpoints and delivery semantics

Checkpoints form the foundation for recovery, yet they do not automatically guarantee every external side effect occurs once.

### 11.1. At-least-once

If checkpoint C records source offsets before a sink confirms an output, recovery replays that record. Sinks may observe duplicates without deduplication.

At-least-once works when downstream tolerates duplicates or applications supply idempotency keys.

### 11.2. Exactly-once

Exactly-once observable outcomes typically coordinate:

- Replayable sources resuming from checkpointed positions.
- Consistent snapshots of operator state and source positions.
- Sinks supporting transaction/commit protocols or idempotent operations.
- Outputs published strictly upon checkpoint completion.

A common pattern is two-phase commit:

1. Pre-commit: sink prepares outputs linked to checkpoint C.
2. Coordinator marks checkpoint C completed.
3. Commit: sink commits C's transaction.
4. On recovery, transactions tied to incomplete checkpoints abort or resolve per protocol, while transactions of completed checkpoints commit/recover cleanly.

Protocol specifics depend on connectors and sinks. A database sink lacking transaction coordination or idempotency can still duplicate rows despite operator checkpoints.

### 11.3. Exactly-once does not mean operators execute once

After failures, records can re-execute inside the runtime. Exactly-once governs observable committed results per contract, not the number of times Java methods run. Operator code should still remain pure or emit idempotent side effects.

## 12. Java 17: simulating barrier alignment on a two-input operator

This example simulates an operator with two input channels. When barrier C-7 reaches input 0, that input blocks. Subsequent records on input 0 buffer while input 1 keeps processing. Once barrier C-7 arrives on input 1, the operator snapshots state, unblocks inputs, and drains buffered records.

```java
import java.util.ArrayDeque;
import java.util.List;

public class BarrierAlignmentDemo {
    enum Type { DATA, BARRIER }

    record Event(Type type, int checkpointId, long value) {
        static Event data(long value) {
            return new Event(Type.DATA, -1, value);
        }

        static Event barrier(int checkpointId) {
            return new Event(Type.BARRIER, checkpointId, 0);
        }
    }

    private final boolean[] blocked;
    private final boolean[] barrierSeen;
    private final List<ArrayDeque<Event>> pending;

    private int activeCheckpoint = -1;
    private long processedCount;
    private long sum;

    public BarrierAlignmentDemo(int inputCount) {
        if (inputCount < 2) {
            throw new IllegalArgumentException("Use at least two inputs");
        }
        blocked = new boolean[inputCount];
        barrierSeen = new boolean[inputCount];

        var queues = new java.util.ArrayList<ArrayDeque<Event>>();
        for (int i = 0; i < inputCount; i++) {
            queues.add(new ArrayDeque<>());
        }
        pending = List.copyOf(queues);
    }

    public void accept(int input, Event event) {
        if (input < 0 || input >= blocked.length) {
            throw new IllegalArgumentException("Invalid input index");
        }

        if (blocked[input]) {
            pending.get(input).addLast(event);
            System.out.printf("buffer input %d: %s%n", input, event);
            return;
        }
        handle(input, event);
    }

    private void handle(int input, Event event) {
        if (event.type() == Type.DATA) {
            processedCount++;
            sum += event.value();
            System.out.printf(
                "process input %d value=%d count=%d sum=%d%n",
                input, event.value(), processedCount, sum
            );
            return;
        }

        if (activeCheckpoint == -1) {
            activeCheckpoint = event.checkpointId();
        }
        if (event.checkpointId() != activeCheckpoint) {
            throw new IllegalStateException("Unexpected checkpoint barrier");
        }

        blocked[input] = true;
        barrierSeen[input] = true;
        System.out.printf(
            "barrier %d arrived on input %d%n",
            event.checkpointId(), input
        );

        if (allBarriersSeen()) {
            completeCheckpoint();
        }
    }

    private boolean allBarriersSeen() {
        for (boolean seen : barrierSeen) {
            if (!seen) {
                return false;
            }
        }
        return true;
    }

    private void completeCheckpoint() {
        int completedId = activeCheckpoint;
        System.out.printf(
            "SNAPSHOT checkpoint=%d count=%d sum=%d%n",
            completedId, processedCount, sum
        );

        activeCheckpoint = -1;
        for (int i = 0; i < blocked.length; i++) {
            blocked[i] = false;
            barrierSeen[i] = false;
        }

        // Records buffered after a barrier belong after this snapshot.
        for (int i = 0; i < blocked.length; i++) {
            var queue = pending.get(i);
            while (!blocked[i] && !queue.isEmpty()) {
                handle(i, queue.removeFirst());
            }
        }
    }

    public static void main(String[] args) {
        var operator = new BarrierAlignmentDemo(2);

        operator.accept(0, Event.data(10));
        operator.accept(0, Event.barrier(7));
        operator.accept(0, Event.data(100));

        operator.accept(1, Event.data(20));
        operator.accept(1, Event.barrier(7));

        operator.accept(1, Event.data(200));
        System.out.printf(
            "FINAL count=%d sum=%d%n",
            operator.processedCount, operator.sum
        );
    }
}
```

Run with JDK 17 or higher:

```bash
javac BarrierAlignmentDemo.java
java BarrierAlignmentDemo
```

Observations:

- After the barrier on input 0, record 100 is buffered instead of added to state.
- Input 1 still processes record 20 because its barrier hasn't arrived yet.
- Once barrier C-7 reaches input 1, the snapshot captures `count = 2` and `sum = 30`.
- Post-snapshot, record 100 drains from the buffer; record 200 processes afterward.

**Limitations:** this simulates a single-JVM state machine, not a production checkpoint implementation. It omits network channels, coordinators, durable state backends, timeouts, cancellations, checkpoint acknowledgements, and channel-state persistence. Real runtimes coordinate many subtasks and output channels, handle consecutive checkpoint IDs, and manage failures mid-snapshot.

## 13. Observing checkpoints and diagnosing issues

Track checkpoints by ID and per operator/subtask:

| Metric | Meaning |
| --- | --- |
| `checkpoint_start_delay` | Time from trigger until task starts checkpointing |
| `checkpoint_alignment_duration` | Time waiting for input barriers to align |
| `checkpoint_sync_duration` | Time creating synchronous snapshot |
| `checkpoint_async_duration` | Time writing snapshot asynchronously |
| `checkpoint_bytes` | Stored state size |
| `checkpoint_channel_bytes` | Channel state size in unaligned checkpoints |
| `checkpoint_ack_duration` | Time for task completion and acknowledgement |
| `checkpoint_duration` | Total time from trigger to completed/failed |
| `checkpoint_failures_total` | Failed checkpoint count |
| `checkpoint_timeout_total` | Timed-out checkpoint count |
| `last_completed_checkpoint_age` | Age of latest completed checkpoint |
| `source_lag` | Read lag per source/partition |
| `backpressured_time_ratio` | Fraction of time task spends backpressured by downstream |

Exact metric names vary by runtime. Inspect checkpoint ID, operator, subtask, and input channel together; job-wide aggregates hide a single lagging partition.

### 13.1. Reading symptoms

| Symptom | Likely cause | Investigation |
| --- | --- | --- |
| High alignment duration | Skewed input speeds, backpressure, or hot partition | Compare barrier arrivals and per-input queues |
| High sync snapshot | Large state or expensive copy/snapshot | Inspect state size, backend, and operator |
| High async duration | Slow storage, network/storage throttling | Measure checkpoint storage throughput and latency |
| Rising channel bytes | Unaligned checkpoint capturing large in-flight data | Check backlogs and sustained backpressure |
| Repeated checkpoint timeouts | Slow task, stalled barriers, storage or coordinator bottleneck | Isolate the slow phase before raising timeouts |
| Completed checkpoint, slow restore | Massive state/channel snapshot or too many files | Check restore throughput and state layout |
| One subtask always ACKs last | Data skew, hot key, or slow I/O | Compare busy time, lag, and input partitions |

### 13.2. Do not simply raise timeouts

Raising checkpoint timeouts helps jobs with large legitimate state finish, yet it will not cure alignment blocked by chronic downstream stalls or under-provisioned storage. Before raising timeouts, identify whether delays sit in start delay, alignment, snapshotting, or acknowledgement.

If alignment spikes under backpressure, fix the bottleneck, rebalance partitions, scale the slow operator, or switch to unaligned checkpoints if supported and channel state can persist/restore safely.

## 14. Checkpoint design workflow for multi-branch graphs

1. **Map topology:** list sources, branches, fan-outs, joins, broadcasts, feedback edges, and sinks.
2. **Identify stateful operators:** which state must snapshot vs. be rebuilt from sources?
3. **Identify source positions:** which offsets/splits/cursors bind to checkpoint IDs?
4. **Pick checkpoint mode:** aligned or unaligned based on alignment delay, backpressure, snapshot size, and runtime support.
5. **Audit multi-input nodes:** which joins/operators wait on barriers from multiple channels?
6. **Audit channel state:** do unaligned checkpoints persist and restore in-flight records completely?
7. **Define sink protocol:** at-least-once, idempotent writes, or transactional exactly-once?
8. **Tune interval/timeout/retention:** balance checkpoint overhead, RPO, storage, and recovery time.
9. **Test failures:** kill workers mid-alignment, mid-snapshot, post-ACK/pre-complete, and mid-sink commit.
10. **Verify restore:** all branches use the same checkpoint ID, sources replay accurately, and outputs suffer no loss or duplication per contract.

## 15. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Snapshotting branches at arbitrary times | Branch states fail to form a consistent cut | Use barriers sharing one checkpoint ID |
| Snapshotting operator state without source offsets | Restore doesn't know where to resume | Snapshot source positions inside the checkpoint |
| Treating first barrier as enough for multi-input | Other inputs still hold pre-checkpoint records | Wait for barriers on all inputs or snapshot channel state |
| Blocking inputs without bounding buffers | Buffers grow toward memory exhaustion | Monitor alignment and bound buffers |
| Using unaligned mode while dropping channel state on restore | Drops in-flight records | Restore channel state alongside operator/source state |
| Mixing state from two checkpoint IDs | Corrupted graph state | Restore from a single unified completed checkpoint |
| Confusing async snapshots with unaligned checkpoints | Picks wrong barrier handling strategy | Separate barrier alignment from persistence mode |
| Assuming checkpoints auto-guarantee sink exactly-once | Side effects can still duplicate | Use matching transactions or idempotency |
| Only raising timeouts on high alignment | Masks symptoms while backlogs grow | Locate lagging inputs and real bottlenecks |
| Skipping failure tests mid-checkpoint | Restore bugs surface only in production | Inject failures across all checkpoint phases |

## 16. Practice exercises

### Exercise 1: consistent cut

A source emits record X into branches A and B. Branch A processed X; branch B has not processed X yet, with the record still in the channel.

1. Why is snapshotting A after X and B before X inconsistent?
2. How do barriers establish a shared boundary?
3. If checkpoints do not block for alignment, what extra data must be saved?

### Exercise 2: aligned checkpoint

A join has three input channels. Barrier C reaches input 0 first, input 1 after 200 ms, and input 2 after 900 ms.

1. Which input blocks after the first barrier arrives?
2. When can the operator take an aligned snapshot?
3. Roughly what is the alignment duration ignoring other overhead?

### Exercise 3: backpressure

Input A receives barriers immediately while input B lags due to a congested downstream sink.

1. What happens to A in an aligned checkpoint?
2. How can backpressure propagate back to the source?
3. Name two ways to reduce checkpoint delay and their trade-offs.

### Exercise 4: unaligned checkpoint

An operator holds 500 MB of data inside network buffers when a checkpoint triggers.

1. What extra data must an unaligned checkpoint persist?
2. Why can checkpoint size and restore duration rise?
3. Why does dropping channel state on restore risk losing records?

### Exercise 5: aligned/unaligned vs. async

A runtime waits for barriers across all inputs, captures state handles, and writes state to object storage in the background.

1. Is this an aligned or unaligned checkpoint?
2. Does background uploading make it unaligned?
3. Along what separate axis do incremental checkpoints optimize?

### Exercise 6: recovery and exactly-once

Checkpoint C-12 completed. Checkpoint C-13 wrote state on some operators but timed out before the coordinator marked it completed. A worker then crashes.

1. Which checkpoint should the runtime restore?
2. Why can't you combine C-13 state from one branch with C-12 state from another?
3. What mechanism does the sink need so replayed outputs do not duplicate?

### Exercise 7: metric diagnosis

A job's checkpoint duration jumps from 8 seconds to 90 seconds. Alignment duration jumped to 75 seconds, async snapshot duration stays ~5 seconds, and channel backlogs grow.

1. Which phase is the main bottleneck?
2. Which metrics should you inspect per input channel/subtask?
3. When might unaligned checkpoints help?

### Reference answers

- **Exercise 1:** A included X in state while B did not, so the combined snapshot may not match any valid stream cut. Barrier C travels behind pre-checkpoint records per channel to mark a shared boundary. Without waiting for alignment, the runtime must snapshot in-flight channel data alongside operator/source state.
- **Exercise 2:** Input 0 blocks upon receiving its barrier. The operator aligns only once barrier C reaches all three inputs—roughly 900 ms after the first barrier if the timings are relative. Alignment duration is approximately 900 ms.
- **Exercise 3:** A pauses reading post-barrier records while new arrivals buffer/backpressure. Sink congestion slows B, delaying barrier B, lengthening alignment, and pushing backpressure upstream. Either resolve the bottleneck/add capacity or enable unaligned checkpoints; the latter cuts waiting at the cost of persisting channel state and heavier storage/restore.
- **Exercise 4:** Capture in-flight records in channel state at the checkpoint boundary. Checkpoints grow by 500 MB of channel data, and restores must read and re-inject those records into the right channels. Dropping channel state loses records that left sources without yet entering operator state.
- **Exercise 5:** It is an aligned checkpoint because the runtime waits for all barriers. Background uploads are asynchronous persistence and do not make it unaligned. Incremental checkpoints shrink written state by storing only new/mutated state segments, independent of barrier alignment.
- **Exercise 6:** Restore C-12, the latest completed checkpoint. Mixing C-13 and C-12 produces an inconsistent cut. Sinks need checkpoint-bound transaction/commit protocols or idempotency/dedup matching delivery semantics.
- **Exercise 7:** Alignment is the main bottleneck at 75 of 90 seconds. Inspect barrier arrival times, channel queues, backpressured time, busy time, partition lag, and the last-ACKing subtask. Unaligned checkpoints help when barriers stall under prolonged backpressure and the runtime supports channel state persistence/restore, though long-term capacity/backlog issues still need fixing.

## Summary

Checkpointing multi-branch dataflows must create a consistent cut across source positions, operator state, and in-transit channel records. Checkpoint barriers carrying matching IDs traverse the graph; multi-input operators align barriers across all inputs before snapshotting in aligned mode. Alignment keeps channel state lean yet can stall and trigger backpressure. Unaligned checkpoints persist channel state to avoid prolonged alignment waits, trading off larger checkpoints and heavier restores. Aligned/unaligned describes barrier handling; synchronous/asynchronous describes persistence mechanics. On recovery, every branch restores from the exact same completed checkpoint, including source offsets and channel state if present. Output exactly-once still requires sink transactions or idempotency per contract, because checkpoints do not stop operators from re-executing after failures.
