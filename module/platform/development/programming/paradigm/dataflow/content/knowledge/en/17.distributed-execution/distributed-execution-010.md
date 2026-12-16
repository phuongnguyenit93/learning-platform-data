# Scaling Resources and Migrating State

## 1. Why Scale and Migrate State?

In **DATAFLOW_PROGRAMMING**, a distributed pipeline is executed by multiple tasks across different workers or nodes. When traffic grows, incoming data can exceed current CPU, memory, network, or I/O capacity. When traffic drops, the system may be provisioning more resources than necessary. Consequently, the runtime needs the ability to add resources (*scale out/up*) and reduce resources (*scale in/down*).

For stateless pipelines, adding workers is mostly a matter of distributing more pieces of work. Stateful pipelines, however, also maintain state such as per-customer totals, time windows, user sessions, join buffers, timers, and processing positions. When worker counts or parallelism change, state must be redistributed so each new task resumes accurately from prior progress.

For example, consider a pipeline summing transactions per account. Initially there are two workers, each holding state for a group of accounts. When scaling to four workers, state for some accounts must move to new workers. Launching workers without consistent state migration can cause new workers to start from empty balances while old workers retain stale copies; results will be missing, duplicated, or overwritten.

```mermaid
flowchart LR
    S["Data source"] --> P["Stateful operator"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    W1 -. "Rescale" .-> W3["Worker 3"]
    W2 -. "Rescale" .-> W4["Worker 4"]
    W1 --> C["Checkpoint / snapshot"]
    W2 --> C
    C --> R["Redistribute state"]
    R --> W1
    R --> W2
    R --> W3
    R --> W4
```

This lesson belongs to the **Distributed Execution** chapter in the **DATAFLOW_PROGRAMMING** module. This module covers designing pipelines via dependency graphs, scheduling, backpressure, distributed processing, and implementations with `CompletableFuture` or Reactive Streams. This lesson focuses on changing execution capacity while preserving state correctness.

After this lesson, you can:

- Distinguish scale up, scale out, scale in, and scale down.
- Separate logical parallelism from provisioned workers, CPU, and memory.
- Estimate required worker counts from throughput and target utilization.
- Recognize when autoscaling actually resolves a bottleneck.
- Distinguish keyed state, operator state, and broadcast state.
- Explain consistent checkpoints and the roles of source offsets, timers, and watermarks.
- Describe scale-up/down workflows and state redistribution.
- Identify hot keys, state skew, migration costs, and rollback risks.

## 2. Resources, Workers, and Parallelism

The following concepts are related yet distinct:

| Concept | Meaning |
|---|---|
| **Worker / node** | Machine or process providing resources to run tasks |
| **CPU / memory quota** | Physical resources or quotas allocated to a worker/container |
| **Task / subtask** | An execution unit of an operator |
| **Parallelism** | Number of subtasks that can process the same operator concurrently |
| **Slot / execution capacity** | Logical resource unit used by the runtime to schedule tasks, platform-dependent |
| **State partition** | Portion of state assigned to a task or group of tasks |

Adding workers does not automatically increase an operator's parallelism. Conversely, increasing parallelism without adding CPU, memory, or slots can merely raise resource contention. When planning, inspect graph configuration, worker capacity, and state partitioning together.

### 2.1. Scale Up and Scale Out

- **Scale up (vertical scaling):** adding resources to a single worker, such as more CPU or RAM. This avoids communication overhead and helps when an application is not yet well distributed, though it hits machine size and quota ceilings.
- **Scale out (horizontal scaling):** adding workers or subtasks to split work. This raises total capacity and fault tolerance, at the cost of network communication, coordination, and state movement.

### 2.2. Scale Down and Scale In

- **Scale down:** reducing CPU/RAM allocated to existing workers.
- **Scale in:** reducing the number of workers or subtasks.

Cutting resources while the system carries a backlog or long checkpoints can slow the pipeline and raise processing times. For stateful operators, scaling in also requires merging state from many old tasks into fewer new tasks.

### 2.3. Stateless vs. Stateful Scaling

| Operator Type | Example | What Matters During Rescaling |
|---|---|---|
| Stateless | Parse, validate, independent per-event map | Input distribution and preserving required order |
| Keyed stateful | Balance per `accountId`, session per `userId` | Moving all state for a key to its new owner |
| Operator stateful | Buffers, batch accumulators, reader state | Splitting or merging state per operator semantics |
| Broadcast state | Configuration rules sent to every subtask | Every new subtask must receive the same state version |

Stateless tasks can usually restart from uncommitted input. Stateful tasks must recover corresponding state and source progress; restarting code alone is insufficient.

## 3. Estimating Required Capacity

Before scaling, measure incoming data rates and the sustainable processing rate of one worker.

Let:

- \(\lambda\): incoming data rate, in records/second;
- \(\mu\): sustainable processing capacity of one worker, in records/second;
- \(n\): number of equivalent workers;
- \(u\): target utilization, strictly less than 1 to leave headroom.

An initial estimate:

\[
n\ge\left\lceil\frac{\lambda}{u\mu}\right\rceil
\]

For example, a source emits 900 records/second, each worker steadily processes 250 records/second, and target utilization is 75%:

\[
n\ge\left\lceil\frac{900}{0.75\times250}\right\rceil=5
\]

Roughly five equivalent workers are needed. This assumes work splits evenly, workers have identical capacity, and no bottlenecks exist at sinks, networks, or state backends. In practice, measure per operator because graph throughput is capped by its bottleneck.

### 3.1. Backlog and Catch-Up Time

If arrival rate is \(\lambda\) and total processing capacity is \(C\), backlog changes approximately as:

\[
\frac{dB}{dt}=\lambda-C
\]

Only when \(C>\lambda\) can the pipeline burn down existing backlog. Given initial backlog \(B_0\), ideal catch-up time is:

\[
t_{catchup}\approx\frac{B_0}{C-\lambda}
\]

If capacity merely matches arrival rate, backlog stops growing yet never shrinks. Autoscaling targets must account for backlog drain time, not just CPU utilization.

### 3.2. Resources Are Not Just CPU

An operator can be constrained by:

- CPU from serialization, deserialization, compression, or heavy computation;
- heap/RAM from state, caches, queues, and object allocations;
- garbage collection from high allocation rates or long-lived references;
- network from shuffling, broadcasts, or state transfers;
- disk/object storage from checkpoints and state backends;
- connection pools or quotas of external services;
- sink throughput or transaction commit rates.

Adding workers will not fix a bottleneck if every worker waits on a database capped at 500 requests/second. There you must throttle concurrency, batch, cache, optimize queries, or scale the target service.

## 4. Autoscaling and Resource Adjustment Policies

Autoscaling adjusts worker counts or parallelism from operational signals. Watching CPU alone misleads: low CPU with rising queues points to I/O or downstream stalls; high CPU while still meeting throughput targets may not require immediate scaling.

Combine signals:

| Signal | What It Reveals |
|---|---|
| Input rate and output rate | Whether arrival rate exceeds processing capacity |
| Queue depth / consumer lag | Where backlog is accumulating |
| Busy time / backpressure | Which operator is busy or blocked |
| CPU utilization | Whether CPU capacity is lacking |
| Heap, GC pauses, and memory pressure | Risk of OOM or oversized retained state |
| Network throughput | Whether shuffles or state transfers are throttled |
| Checkpoint duration/failures | Whether snapshotting has become a bottleneck |
| State size | How heavy migration and recovery will be |
| Sink latency / rejections | Whether the target service is the bottleneck |

### 4.1. Hysteresis and Cooldowns

Scaling the instant CPU crosses a threshold for a few seconds triggers constant thrashing. A stable policy usually specifies:

- separate scale-out and scale-in thresholds;
- sustained breach conditions across multiple measurement intervals;
- a cooldown period after each adjustment;
- maximum step size per adjustment;
- min/max workers and resource budgets;
- waiting for in-progress migrations to finish before making another decision.

For example, scale out only when backlog climbs continuously for 3 minutes and utilization exceeds 75%; scale in only when backlog is near zero, utilization stays below 35% for 15 minutes, and no checkpoint/maintenance is active. These are illustrative values; real thresholds must match SLAs and traffic patterns.

### 4.2. Scale the Right Operator

Pipeline operators can have different parallelism levels. If the source reads fast while a join operator is slow, adding source workers solves nothing. Pinpoint the bottleneck via throughput, busy/backpressure time, queue depth, and state size, then scale the appropriate operator and coordinate its neighbors.

### 4.3. Do Not Scale on Short Spikes

A 10-second burst can be absorbed by bounded buffers or backpressure. If rescaling takes minutes to provision workers and migrate state, scaling out for a brief spike finishes only after load subsides. Weigh autoscaler reaction time against load duration and migration overhead.

## 5. Types of State in Distributed Pipelines

Migrating state works correctly only when the runtime knows who owns the state and how it can be split or merged.

### 5.1. Keyed State

Keyed state binds to a logical key such as `accountId`, `customerId`, or `deviceId`. All data needing serialization per key is normally routed to the same owner for consistent updates.

Example:

```text
account-A -> balance=1200, lastSequence=42
account-B -> balance=850,  lastSequence=19
account-C -> balance=430,  lastSequence=77
```

During rescaling, `account-A`'s state may move from worker 1 to worker 3. Crucially, all state tied to `account-A`—balance, version, timers, and metadata—must be restored consistently on the new owner.

### 5.2. Operator State

Operator state binds to an operator instance rather than a business key. For instance, a source reader tracks its assigned partitions, per-partition offsets, or an internal buffer.

During rescaling, the runtime/operator must define how to split and merge:

- **Split/distributed list state:** state is divided into pieces and distributed across new subtasks.
- **Union/broadcast-like restore:** every new subtask receives the full set of state, if semantics demand it.
- **Custom redistribution:** the operator itself defines how to partition state by partition or ownership.

Never assume every operator state can be divided evenly by slicing a list. Two offsets for the same partition cannot be handed to two independent readers if the source protocol enforces a single owner.

### 5.3. Broadcast State

Broadcast state is data distributed to all subtasks, such as rule sets or small configuration tables. When scaling out, new tasks must receive the exact active configuration version. If subtasks restore different versions, identical events can be evaluated under different rules.

## 6. Partitioning Keyed State

A common strategy maps keys into partitions or key groups, then maps those partitions to subtasks. This decouples assignment logic from concrete worker counts.

```mermaid
flowchart TB
    K["Business key"] --> H["Hash / key-group assignment"]
    H --> G1["Key groups 0..3"]
    H --> G2["Key groups 4..7"]
    H --> G3["Key groups 8..11"]
    G1 --> T1["Subtask A"]
    G2 --> T2["Subtask B"]
    G3 --> T3["Subtask C"]
```

When parallelism changes, the runtime reassigns key groups to new subtasks. All keys in the same key group move together, ensuring a key's state is never split across two owners.

Some runtimes like Apache Flink use key groups and max parallelism to support redistributing keyed state. That is a detail of a specific runtime, not a universal requirement of every dataflow system. In other frameworks, the partitioning unit may be a partition, shard, or virtual node.

### 6.1. Scale Out

Suppose 8 key groups are split across 2 subtasks, 4 groups each. Scaling up to 4 subtasks assigns roughly 2 groups per new subtask. State migrates by group without recomputing all state from scratch.

### 6.2. Scale In

Scaling down from 4 subtasks to 2 merges groups from pairs of old subtasks onto each new subtask. States for distinct keys share a process, yet must never be blindly added together if they belong to separate keys. Only aggregates sharing the same key or logical scope may be combined under defined operations.

### 6.3. Changing the Partition Scheme

Changing the hash function, serializer, key extractor, or key-group count alters assignments. The runtime must still read old state and compute the new mapping. State schema changes also require migration/versioning; never treat code changes affecting keys as pure rescaling.

## 7. Consistent Checkpoints Before Migrating State

You cannot snapshot state arbitrarily while tasks mutate it and expect consistency. The runtime needs a consistent cut across inputs, state, and outputs.

A distributed checkpoint typically coordinates:

- operator/subtask state;
- source read positions (offsets, sequences, or partition positions);
- in-flight data progress across operators;
- timers, windows, and metadata needed to resume;
- sink transactional state if consistent output guarantees are required.

### 7.1. Checkpoint Barriers

In the barrier-based model, sources inject checkpoint barriers into data streams. Operators record barriers across inputs according to runtime rules, snapshot state, and forward barriers downstream. Once the checkpoint finishes, the runtime holds a unified recovery point for the graph.

```mermaid
sequenceDiagram
    participant S as Source
    participant A as Operator A
    participant B as Operator B
    participant C as Checkpoint store
    S->>A: Records + barrier 42
    A->>A: Snapshot state
    A->>B: Records + barrier 42
    A->>C: Persist snapshot A
    B->>B: Snapshot state
    B->>C: Persist snapshot B
    C-->>S: Checkpoint 42 completed
```

For multi-input operators, aligned checkpoints wait for barriers from all inputs to avoid mixing pre- and post-checkpoint data. Unaligned checkpoints in some runtimes also snapshot data sitting in network buffers to cut alignment delays under heavy backpressure, at the cost of larger snapshots. Exact behavior depends on the runtime.

### 7.2. Checkpoints and Savepoints

Checkpoints are usually triggered periodically by the runtime for failure recovery. Savepoints are typically operator-triggered snapshots for upgrades, configuration updates, or job migrations. Naming and compatibility guarantees vary by platform, yet both must capture a recoverable state per contract.

### 7.3. Snapshots Are More Than a Data Map

A stateful pipeline may need to save:

- keyed/operator state;
- source offsets and split assignments;
- event-time timers and processing-time timers;
- watermarks or event-time progress;
- window state and allowed-lateness metadata;
- sequence numbers, deduplication state, and versions;
- sink transaction or commit protocol state;
- schema/serializer details needed to read state.

Moving only the business state map while omitting timers or offsets causes misfired timers, re-read data, or dropped events.

## 8. Rescaling and State Migration Workflow

General workflow for changing parallelism on a stateful pipeline:

1. **Define the goal:** identify the bottleneck operator, new parallelism, and needed CPU/RAM/network.
2. **Verify compatibility:** ensure state schemas, serializers, key assignments, source/sink connectors, and runtime versions support restore/rescale.
3. **Establish a consistent point:** take a checkpoint/savepoint or use an equivalent live-rescale mechanism.
4. **Stop or throttle intake:** drain sources/queues or let the runtime coordinate barriers; prevent two owners from writing the same key.
5. **Compute the new mapping:** map partitions/key groups/operator state to new subtasks.
6. **Transfer and restore state:** read the snapshot, ship state slices to new owners, restore timers and metadata.
7. **Restore source progress:** resume from the offsets/sequences bound to the checkpoint.
8. **Resume processing:** allow inputs and outputs to proceed in order.
9. **Verify:** compare state, throughput, lag, checkpoints, and sink results.
10. **Keep a rollback path:** retain old snapshots until stability is confirmed and a new healthy checkpoint completes.

### 8.1. Stop-and-Restore

A straightforward strategy is stopping the job cleanly, taking a savepoint, restarting with new parallelism, and restoring from the savepoint. This is easy to observe and suits planned migrations, though it introduces downtime.

### 8.2. Live Rescaling

Some runtimes support changing parallelism while a job runs. The runtime coordinates checkpoints, state repartitioning, and task transitions. This cuts downtime yet demands explicit support from the runtime, connectors, and state backend. Do not assume every framework can live-rescale every state type.

### 8.3. Draining Before Stopping

For pipelines that must finish already-received events, stop admitting new input, let queued/in-flight tasks finish, flush final batches, and commit sinks before snapshotting/stopping. Infinite drains may never end if sources keep emitting; set explicit input bounds or deadlines.

## 9. Moving State During Scale Out and Scale In

### 9.1. Scale Out: Splitting State

When increasing parallelism, old state is divided across more subtasks. If state is partitioned by key groups, the runtime keeps groups intact and reassigns owners. Each key retains a single owner at any instant per operator semantics.

The benefit is enabling more workers to process keys independently. Costs include serialization, reading snapshots, network transfer, writing state backends, and warming caches/indexes.

### 9.2. Scale In: Merging State

When decreasing parallelism, each new subtask inherits state from multiple old subtasks. Guard against:

- dropping a partition due to an incomplete mapping;
- loading the same partition twice;
- merging two distinct keys into one state entry;
- reapplying already-committed deltas;
- purging tombstones/versions still needed for replay;
- losing active timers or open windows.

### 9.3. Large State and Incremental Checkpoints

With massive state, taking full snapshots every cycle consumes excessive time and bandwidth. Some state backends support incremental checkpoints that write only changes since the prior snapshot. During migration, the runtime must still resolve the snapshot chain or materialize state so new tasks restore independently.

Incremental checkpoints cut steady-state write volume, yet do not guarantee rescaling only transfers a small delta. Inspect snapshot formats, file references, and backend support.

## 10. What State Must Migrate with an Operator?

Several pieces of state are easily overlooked if you only look at business maps:

| State | Why It Matters | Risk If Omitted |
|---|---|---|
| Keyed state | Accumulated per-key results | Lost or duplicated results |
| Window/buffer state | Events awaiting window close or batch fill | Missing or duplicate emissions |
| Timers | Scheduled callbacks by event/processing time | Timers missed or fired twice |
| Watermarks | Event-time progress | Windows close prematurely or stall |
| Source offsets/splits | Input read positions | Dropped or re-read events |
| Dedup/version state | Blocks replay or stale events | Deltas applied twice |
| Async in-flight metadata | Sent requests awaiting responses | Lost correlation or duplicate emissions |
| Sink transactions | Prepared/committed output boundary | Duplicate or missing side effects |

For async I/O, define explicitly how in-flight requests are checkpointed. Some runtimes wait for requests to finish before checkpointing; others snapshot metadata to re-issue after restore. If requests carry side effects, retries need idempotency keys.

## 11. Hot Keys and Data Skew

Increasing parallelism does not guarantee balanced load. If 40% of events belong to one `accountId`, all events for that key can still hit a single owner. The worker holding the hot key stays saturated while others sit idle.

```mermaid
flowchart TB
    I["Input events"] --> P["Partition by key"]
    P --> A["Worker A: 70% load"]
    P --> B["Worker B: 10% load"]
    P --> C["Worker C: 10% load"]
    P --> D["Worker D: 10% load"]
```

Mitigations:

- **Salting / key splitting:** append shard suffixes to split a hot key into sub-keys, followed by a merge step.
- **Two-stage aggregation:** compute partial aggregates in parallel, then combine into final aggregates.
- **Adaptive partitioning:** change mappings based on load statistics if semantics and runtime support it.
- **Separate hot-key path:** route hot keys through dedicated resources or operators.
- **Batching and local combining:** coalesce multiple updates for the same key before network transfer.

You cannot arbitrarily split a key requiring strict sequential order or an independent state machine across workers. Salting is safe only when partial results combine deterministically or eventual synchronization exists. Per-event ordered state machines must maintain per-key serialization or redesign semantics.

## 12. Migration Cost and Duration

State migration can be expensive. A minimum transfer-time bound is:

\[
T_{transfer}\ge\frac{S}{B_{effective}}
\]

Where:

- \(S\): volume of state to migrate;
- \(B_{effective}\): effective bandwidth after subtracting overhead, contention, and serialization.

For example, with 600 GB of state and 300 MB/s effective bandwidth:

\[
T_{transfer}\ge\frac{600,000\text{ MB}}{300\text{ MB/s}}
=2,000\text{ s}\approx33.3\text{ minutes}
\]

This is only an ideal lower bound. Actual duration also includes taking snapshots, storage reads/writes, deserialization, rebuilding indexes, initializing timers, synchronizing barriers, and cache warm-up.

### 12.1. Reducing Migration Cost

- Keep only required state; omit regenerable caches from checkpoints if the runtime allows.
- Use incremental checkpoints or suitable backends.
- Stream state transfers concurrently within bounded concurrency.
- Avoid frequent rescaling while state is actively migrating.
- Schedule during low-traffic windows if SLAs allow.
- Track restore times and checkpoint sizes across runs.
- Keep schemas/serializers stable to avoid unnecessary state conversions.

Never shrink snapshots by dropping business state merely to rescale faster. If data is regenerable, ensure replay sources and consistent offset boundaries exist.

## 13. Failures, Rollback, and State Compatibility

Migrations can fail at many stages: incomplete checkpoints, new workers short on resources, unreadable serialized state, network transfer timeouts, or sinks failing to recover transactions.

A safe plan requires:

- keeping source checkpoints/savepoints until the new job stabilizes;
- recording old/new parallelism, runtime versions, and state schemas;
- verifying every partition/key group was assigned exactly once;
- verifying source offsets have no gaps and do not exceed commits;
- using idempotent/transactional sinks to handle replays;
- deleting old snapshots only per defined retention;
- having a procedure to restore to the old configuration if migration misses criteria.

### 13.1. Changing Schemas Alongside Rescaling

Changing parallelism and changing state schemas simultaneously multiplies variables to debug. Separate the two changes whenever possible to isolate failures. If forced to combine them, serializers must support migrating old schemas to new ones and restoration must be tested on representative snapshots.

### 13.2. Never Let Two Versions Write the Same Key Simultaneously

During cutover, old and new jobs must never simultaneously own and write the same state/output without fencing protocols or ownership leases. Otherwise, both can emit conflicting results or overwrite one another. Enforce an explicit ownership handoff point and sink checks on generation/epoch whenever split-brain risk exists.

## 14. Java 17: Demonstrating Keyed State Redistribution

The example below simulates moving per-account state from an old parallelism to a new parallelism. Each key is assigned to exactly one new worker via hash modulo parallelism. This only demonstrates mapping and data conservation checks; production systems require consistent checkpoints, stable key-group assignments, compatible serializers, source offsets, and cutover protocols.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class StateRescaleDemo {
    static Map<Integer, Map<String, Long>> rescale(
            Map<Integer, Map<String, Long>> oldState,
            int newParallelism) {
        if (newParallelism <= 0) {
            throw new IllegalArgumentException("parallelism must be positive");
        }

        List<Map<String, Long>> newState = new ArrayList<>();
        for (int i = 0; i < newParallelism; i++) {
            newState.add(new LinkedHashMap<>());
        }

        for (Map<String, Long> oldPartition : oldState.values()) {
            for (Map.Entry<String, Long> entry : oldPartition.entrySet()) {
                String key = entry.getKey();
                int owner = Math.floorMod(key.hashCode(), newParallelism);
                Long previous = newState.get(owner).putIfAbsent(
                        key, entry.getValue());
                if (previous != null) {
                    throw new IllegalStateException(
                            "Duplicate key in old state: " + key);
                }
            }
        }

        Map<Integer, Map<String, Long>> result = new LinkedHashMap<>();
        for (int i = 0; i < newState.size(); i++) {
            result.put(i, Map.copyOf(newState.get(i)));
        }
        return Map.copyOf(result);
    }

    static long total(Map<Integer, Map<String, Long>> state) {
        long result = 0;
        for (Map<String, Long> partition : state.values()) {
            for (long value : partition.values()) {
                result = Math.addExact(result, value);
            }
        }
        return result;
    }

    static void printState(String label,
            Map<Integer, Map<String, Long>> state) {
        System.out.println(label);
        new TreeMap<>(state).forEach((worker, values) ->
                System.out.println("worker-" + worker + " " + new TreeMap<>(values)));
        System.out.println("total=" + total(state));
    }

    public static void main(String[] args) {
        Map<Integer, Map<String, Long>> oldState = Map.of(
                0, Map.of("account-A", 120L, "account-C", 90L),
                1, Map.of("account-B", 50L, "account-D", 140L));

        printState("Before: parallelism=2", oldState);

        Map<Integer, Map<String, Long>> scaledOut = rescale(oldState, 4);
        printState("After scale out: parallelism=4", scaledOut);

        Map<Integer, Map<String, Long>> scaledIn = rescale(scaledOut, 2);
        printState("After scale in: parallelism=2", scaledIn);
    }
}
```

Save as `StateRescaleDemo.java`, compile, and run with JDK 17:

```bash
javac StateRescaleDemo.java
java StateRescaleDemo
```

Total state must always equal 400 across all three prints. Each account appears exactly once in the new state. The example uses `String.hashCode` for readability; real distributed systems must use a stable, versioned partitioning/key-group scheme compatible across runs. If the hash function or serializer changes, mappings may fail to restore properly.

## 15. Post-Rescale Verification

Do not stop at confirming the job transitioned to `RUNNING`. Verify both correctness and capacity:

1. **Coverage:** every key group, partition, or operator state was restored.
2. **Uniqueness:** no two subtasks own the same key in the same generation.
3. **State equivalence:** total counts/sums or per-partition checksums match the source checkpoint.
4. **Source progress:** offsets/sequences resume cleanly with no out-of-policy gaps.
5. **Timers/windows:** timers and watermarks remain valid; windows do not fire twice.
6. **Outputs:** sinks neither drop nor double-write data due to replay/cutover.
7. **Backpressure:** queues and consumer lag drop as expected.
8. **Resource headroom:** CPU, heap, network, and disk stay within new thresholds.
9. **Checkpoint health:** subsequent checkpoints complete steadily post-migration.
10. **Rollback readiness:** old snapshots remain intact and restorable within committed RTO.

### 15.1. Metrics to Watch

| Metric | What It Evaluates |
|---|---|
| `operator_parallelism` | Current subtask count |
| `worker_cpu_utilization` | Spare CPU headroom |
| `worker_memory_pressure` | Risk of OOM/GC overhead |
| `input_rate` / `output_rate` | Actual processing capacity |
| `consumer_lag` / `queue_depth` | Backlog |
| `state_bytes` | Volume of managed state |
| `checkpoint_duration` | Snapshot overhead |
| `checkpoint_alignment_time` | Barrier alignment wait time |
| `restore_duration` | State recovery time |
| `state_migration_bytes` | State volume transferred |
| `partition_skew` | Load imbalance across subtasks |
| `failed_restore_count` | Compatibility or recovery failures |

## 16. Self-Practice Exercises

**Exercise 1 — Estimating parallelism.** A source emits 1,200 events/second. Each worker sustainably handles 300 events/second. Target utilization is 80%. At least how many equivalent workers are needed?

**Exercise 2 — Identifying bottlenecks.** CPU sits at 25%, yet queue depth climbs steadily and sink latency spikes. Should you only increase source parallelism? List the checks to perform.

**Exercise 3 — Keyed state.** Key `account-A` has balance, version, timers, and dedup state. When moving the key to a new worker, which components must move together? Why is moving balance alone insufficient?

**Exercise 4 — Scale out and scale in.** There are 12 key groups, initially split evenly across 3 subtasks. When scaling up to 6 subtasks, how many groups does each receive if evenly distributed? When scaling down from 6 to 2, what happens to state?

**Exercise 5 — Checkpoints.** Why can snapshotting state without saving source offsets cause events to be re-read or skipped after restore? Explain the role of a consistent cut.

**Exercise 6 — Hot keys.** One account generates 45% of events. Why might raising parallelism from 4 to 16 fail to improve throughput? Propose one mitigation and state when it is safe.

**Exercise 7 — Migration cost.** State to transfer is 900 GB at 300 MB/s effective bandwidth. Compute the lower bound on transfer time using decimal GB units. Why is actual time longer?

**Exercise 8 — Rollback.** A new job restores successfully, yet the sink detects duplicate outputs post-cutover. List mechanisms to check before retrying migration.

### Suggested Answers

- **Exercise 1:** Each worker is targeted at 300 × 0.8 = 240 events/second. Minimum workers = `ceil(1,200 / 240) = 5`.
- **Exercise 2:** No. High sink latency points to a sink bottleneck. Check sink throughput/quotas, network, connection pools, backpressure propagation, and per-operator queues; scale the true bottleneck or throttle the source.
- **Exercise 3:** Balance, version, timers, dedup state, and metadata tied to the same key must restore consistently. Missing version/dedup risks applying stale or duplicate events; missing timers can drop scheduled actions.
- **Exercise 4:** With 12 groups split evenly, 3 subtasks hold 4 groups each; 6 subtasks hold 2 groups each. Scaling down to 2 gives each roughly 6 groups; states from multiple old owners co-reside while distinct keys stay isolated.
- **Exercise 5:** If state reflects data through offset N yet the source restores at a different offset, events can be skipped or reapplied. A consistent cut binds state to exact input progress and required output state.
- **Exercise 6:** `account-A` still routes to a single owner, keeping that owner overloaded. Salting and partial aggregation work if results combine deterministically; per-event ordered state machines must maintain per-key serialization.
- **Exercise 7:** 900,000 MB / 300 MB/s = 3,000 seconds, roughly 50 minutes. Real duration adds snapshotting, serialization, storage I/O, restore, index/timer initialization, contention, and warm-up.
- **Exercise 8:** Inspect sink transactions/idempotency keys, checkpoint-offset alignment, whether two generations wrote simultaneously, fencing/ownership epochs, dedup state, and rollback procedures to the old snapshot. Never run two jobs owning the same keys without fencing.

## 17. Summary

Scaling resources adjusts execution capacity; rescaling operators adjusts subtask counts; state migration ensures new tasks resume from consistent state and progress. Stateless operators redistribute easily, whereas keyed state, operator state, timers, watermarks, source offsets, and sink transactions must all be handled according to exact semantics.

In **DATAFLOW_PROGRAMMING**, pinpoint bottlenecks before adding workers, estimate capacity with headroom, use autoscaling with hysteresis, and avoid nonstop rescaling. For stateful pipelines, take consistent checkpoints/savepoints, partition state by key/partition, restore metadata, and verify outputs before pruning old snapshots. Hot keys, state skew, schema compatibility, and state transfer costs can cap the gains of raising parallelism; migration is only done once both correctness and operational capacity are verified.
