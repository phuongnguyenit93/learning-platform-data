# Tension Between Fusion, Backpressure, and Recoverability

## 1. Why Do These Three Goals Often Conflict?

When optimizing a Dataflow graph, we typically want three things simultaneously:

- **Operator fusion:** running nearby operators inside the same task or execution chain to cut function call, serialization, message passing, and scheduling costs.
- **Controlled backpressure:** when downstream slows down, upstream throttles via demand or capacity rather than letting queues and memory grow unboundedly.
- **Recoverability:** when a worker, node, or dependency fails, the system can restore state, replay inputs, and resume under its contract within acceptable time.

These three goals directly govern how the graph is partitioned into tasks, threads, queues, network edges, and checkpoint boundaries. Fusing more operators usually lowers overhead and latency, yet makes them share resources, schedules, and failure domains. Splitting operators adds buffers and coordination boundaries that can isolate load and faults, yet increases data transfer costs, in-flight state, and recovery across coupled stages.

No single fusion level fits all graphs. A stateless, CPU-bound pipeline benefits heavily from fusion. A pipeline with slow APIs, large state, heavy key skew, or per-stage recovery requirements may need clear boundaries. Over-fusing lets one slow operator stall an entire chain. Over-splitting incurs heavy network, serialization, queuing, and checkpoint costs.

This lesson belongs to the **Graph Optimization** chapter of the **DATAFLOW_PROGRAMMING** module. We examine how fusion alters execution graphs, how backpressure crosses boundaries, how checkpoints/recovery are affected, and how to pick boundaries from measurements rather than average throughput alone.

After this lesson, you can:

1. Distinguish logical graphs, physical graphs, operator chaining, and task boundaries.
2. Explain benefits and risks of fusion for stateless and stateful operators.
3. Describe how bounded queues propagate backpressure and how oversized queues raise recovery costs.
4. Analyze fusion's impact on checkpoint barriers, in-flight data, and restart scopes.
5. Choose graph split points to isolate slow I/O, large state, shuffles, or failure domains.
6. Evaluate trade-offs among latency, throughput, memory, checkpoint size, and RTO.
7. Design A/B experiments comparing fused and unfused execution plans.
8. Make optimization decisions grounded in metrics, failure drills, and real workloads.

## 2. Logical Graphs and Physical Execution Graphs

The logical graph represents business computation: sources, maps, filters, joins, aggregates, and sinks. The physical execution graph describes how the runtime executes that computation using tasks, workers, threads, network channels, queues, and state backends.

Example logical graph:

```mermaid
flowchart LR
    S[Source] --> P[Parse]
    P --> V[Validate]
    V --> E[Enrich]
    E --> A[Aggregate]
    A --> K[Sink]
```

The runtime may fuse some nodes into a chain:

```mermaid
flowchart LR
    S[Source] --> C["Task chain<br/>Parse → Validate"]
    C --> E["Enrichment task"]
    E --> A["Aggregate task"]
    A --> K[Sink]
```

In this diagram, `Parse` and `Validate` run in the same task. `Enrich` and `Aggregate` sit in separate tasks due to differing I/O, state, or parallelism characteristics. This is only an illustrative physical plan; engines differ in how they construct tasks and network edges.

### 2.1. What Is Operator Fusion?

Fusion combines multiple consecutive operators into a single execution unit. With operator chaining, one operator's output passes straight to the next via direct calls or lightweight runtime mechanisms instead of serializing over a network channel.

Fusion typically reduces:

- Serialization/deserialization cost between operators.
- Network hops and context switches.
- Intermediate queues and buffers.
- Per-operator scheduling and bookkeeping.
- Boundary dispatch latency.

Fusion does not necessarily mean all operators run on a single thread in every runtime. Engines may use pipelined execution, vectorized operators, or code generation; understand the semantics of your engine.

### 2.2. Common Boundaries

A physical graph can contain several boundary types:

| Boundary | Purpose | Cost / trade-off |
|---|---|---|
| Function/operator boundary within a task | Logical structure and state isolation | Very low overhead when fused |
| Thread/async boundary | Decouples scheduling and I/O waits | Queues, synchronization, and context switches |
| Task boundary | Separates scheduling, parallelism, or failure scope | Serialization, buffers, and task management |
| Network/shuffle boundary | Exchanges data across workers/partitions | Network, serialization, retries, and buffering |
| Checkpoint boundary | Creates consistent recovery points | Barriers, snapshots, storage, and commits |
| Durable queue/log boundary | Persists messages for independent replay | Storage I/O, retention, and delivery semantics |

A single boundary may act as a network edge, queue, and checkpoint channel simultaneously, though engines structure these differently. Never assume simply splitting operators creates a durable recovery point.

## 3. Benefits and Costs of Fusion

Fusion works well when consecutive operators have compatible workloads and separating them adds little value.

### 3.1. Benefits

**Lower latency:** records pass through multiple transforms without waiting on networks or intermediate queues.

**Higher throughput:** lower per-record overhead leaves more CPU for actual computation.

**Smaller memory footprint:** fewer queues and record copies; smaller intermediate buffers.

**Less serialization:** objects or data vectors are shared directly in the same execution context.

**Simpler data paths:** fewer channels and runtime components to manage.

### 3.2. Costs and Risks

**Shared resources:** chained operators contend for CPU, heap, threads, and scheduling slices.

**Backpressure inside the chain:** a slow downstream operator stalls upstream operators right inside the same task.

**Harder fault isolation:** exceptions, memory pressure, or blocking calls can affect the entire chain depending on the runtime.

**Harder independent scaling:** one CPU-heavy operator and one I/O-heavy operator get forced into the same parallelism.

**Harder bottleneck visibility:** task/chain-level metrics can obscure which specific operator is slow.

**Larger restart scope:** when a task holding multiple operators fails, the runtime may restart the whole chain and restore state for every operator in that task.

### 3.3. Fusion Does Not Eliminate State Cost

If a chain holds multiple stateful operators, total state must still be snapshotted and restored. Fusion can shrink inter-operator channel state, yet does not erase keyed state, timers, window state, or their metadata.

A chain with few network edges yet massive state can still take a long time to recover. Measure state per operator and key group, not merely task counts.

## 4. Backpressure Across Fused and Unfused Graphs

Backpressure signals that downstream lacks capacity to accept more data. It caps in-flight work and protects memory.

Suppose upstream emits at \(\lambda\) records/sec and downstream processes at \(\mu\). When \(\lambda>\mu\), backlog grows roughly at:

\[
\Delta Q \approx (\lambda-\mu)\times \Delta t
\]

If a queue has capacity \(C\) and currently holds \(Q_0\) records, approximate time until full is:

\[
T_{full}\approx\frac{C-Q_0}{\lambda-\mu}
\]

This formula assumes steady rates and ignores bursts, batching, retries, and service-time variance. It helps estimate how long a buffer absorbs a capacity mismatch.

### 4.1. Backpressure in a Fused Chain

```mermaid
flowchart LR
    S[Source] --> P["Fused task<br/>Parse → Validate → Enrich"]
    P --> K[Sink]
    K -. "Demand drops" .-> P
    P -. "Reads slow down" .-> S
```

When operators run sequentially in the same task, a slow downstream blocks the call or stops the task from pulling from the source. Fusion removes intermediate queues so backlog rarely builds inside the chain, yet one slow stage stalls the entire chain and lowers CPU utilization of earlier stages.

### 4.2. Backpressure Across a Buffered Boundary

```mermaid
flowchart LR
    S[Source] --> P[Parse]
    P --> Q["Bounded queue"]
    Q --> E[Enrich]
    E --> K[Sink]
    K -. "Backpressure" .-> E
    E -. "Queue fills" .-> Q
    Q -. "Producer blocks / demand falls" .-> P
```

A boundary lets producer and consumer progress independently within buffer limits. Short bursts are absorbed without blocking the producer right away. Once the queue fills, backpressure propagates upstream per runtime mechanics.

With an unbounded queue, the system keeps ingesting while downstream falls behind, causing heap growth, long GC pauses, spills, or OOMs. Large queues do not eliminate backpressure; they only delay when pressure surfaces and can worsen RTO.

### 4.3. Buffers Buy Time, Not New Capacity

Buffers help absorb short-term load spikes. They never fix sustained \(\lambda>\mu\); the queue will eventually fill regardless of initial capacity.

Distinguish:

- Short burst: buffer absorbs it; downstream catches up gradually.
- Sustained bottleneck: lower arrival rate, raise capacity, or change algorithms.
- Hung downstream: queue fills to limit, then must block, reject, spill, or fail per policy.
- Unpausable source: requires durable queues, quotas, or contracted load shedding.

## 5. How Do Boundaries Isolate Load and Failures?

Splitting operators introduces a boundary where the runtime can schedule, observe, or recover stages more independently. A boundary's value depends on whether the runtime supports region restarts, independent scaling, durable buffering, and clear state ownership.

### 5.1. Isolating Slow I/O

Suppose `Parse` is CPU-bound while `Enrich` calls an external API. Fusing them risks blocking CPU threads waiting on the API. Splitting `Enrich` into an async task or separate worker lets `Parse` continue until the buffer fills, while `Enrich` tunes concurrency to API quotas.

A proper boundary needs:
- A bounded queue.
- An in-flight request limit.
- Timeouts and retry budgets.
- Queue age and dependency latency metrics.
- An explicit full-queue policy.

### 5.2. Isolating Stages with Different Resource Profiles

`Parse` needs CPU, `Enrich` needs network/I/O, `Aggregate` needs memory/state, and `Sink` needs commit throughput. Sharing one parallelism level overprovisions some stages while underprovisioning others.

Splitting stages allows sizing capacity per stage, at the expense of serialization and network cost. Split only when bottlenecks or SLAs genuinely differ.

### 5.3. Isolating Failure Domains

If a stage calls an unstable service, a boundary enables dedicated circuit breakers, retries, or dead-lettering. If the runtime supports region recovery, failures may restart only one graph region.

However, a boundary in a diagram does not automatically guarantee fault isolation. If stages share a process, heap, state backend, or coordinator, severe failures can still cascade. Verify your engine's actual restart semantics and failure domains.

## 6. How Does Fusion Affect Checkpoints and Recovery?

Checkpoints persist a consistent snapshot of input positions, operator state, and output progress. When a task fails, the runtime restores from a recovery point and replays needed inputs.

Fusion alters channel counts and state layout, yet does not remove the need for consistent checkpoints.

### 6.1. Fused Chains

For a chain containing `Parse`, `Validate`, and `Enrich`:
- The runtime snapshots state of all operators in the chain under the same task/checkpoint.
- Fewer intermediate channels reduce in-flight channel data needing storage.
- If the task fails, restart encompasses the whole chain.
- Each operator's state must still be identified and restored to the proper operator ID.
- One slow stage can delay checkpoint completion for the whole chain.

### 6.2. Unfused Graphs

When operators sit in separate tasks:
- Checkpoint barriers traverse channels per runtime protocol.
- Each task snapshots state for its own operators.
- Network edges can hold in-flight data.
- Aligned checkpoints may wait on barriers from slow inputs.
- Unaligned checkpoints persist channel data to cut alignment wait, yielding larger checkpoints.
- The runtime may support region restarts, though recovery scope depends on checkpoint and dependency management.

Splitting operators can isolate resources and restart regions, yet more channels and queues increase metadata, snapshot, or replay bookkeeping.

### 6.3. A Boundary Is Not an Independent Checkpoint

An in-memory queue between two operators is not a durable recovery boundary. When a process crashes, that queue vanishes. Independent replay across a boundary requires a durable log/queue or a checkpoint protocol that captures channel state and read/write positions consistently.

Never claim a stage recovers independently solely because it runs in a separate task.

## 7. Aligned and Unaligned Checkpoints Under Backpressure

Checkpoint barriers flow through the graph to establish a consistent cut.

### 7.1. Aligned Checkpoints

In aligned checkpointing, multi-input operators typically wait for barriers from all relevant inputs before completing a snapshot. If one input is backpressured or slow, barriers arrive skewed and the operator stalls waiting.

Consequences may include:
- Longer checkpoint durations.
- Channel buffers holding data throughout alignment.
- One slow input delaying downstream operator checkpoints.
- Repeated checkpoint failures if alignment exceeds timeouts.

Fusion cuts network channel count, yet cannot remove every synchronization point. Chains remain affected by slow inputs or blocking operators.

### 7.2. Unaligned Checkpoints

Unaligned checkpoints capture in-flight channel data inside the snapshot rather than waiting for all barriers to align. This helps under heavy backpressure, at the cost of substantially larger checkpoints.

If boundaries hold large queues, saved in-flight data grows large. Therefore, design queue capacities and checkpoint modes together.

### 7.3. Diagnosing by Bottleneck Symptom

| Symptom | What to inspect |
|---|---|
| High barrier alignment time, growing channel buffers | Input skew or backpressure |
| Very large unaligned checkpoints | Large in-flight queue/channel data |
| Long checkpoint duration despite tiny state | Barriers, network, or storage latency |
| Huge checkpoints despite minimal operator state | Channel data or snapshot metadata |
| Slow chain checkpoints | Blocking operator in chain or slow state snapshotting |

Unaligned checkpoints do not fix a hung sink, an overloaded state backend, or an unreplayable source. They only change how snapshots capture in-flight data.

## 8. Recovery Scope and Restart Regions

When failure strikes, the runtime decides which portion of the graph to restart.

### 8.1. Full-Graph Restart

Advantages:
- Simpler semantics.
- Easier to restore consistent state from a unified checkpoint.
- Lowers risk of live and restarted stages running incompatible state versions.

Costs:
- Healthy operators must also restart.
- Restores more state and replays more input.
- RTO grows with graph size.

### 8.2. Region or Single-Task Restart

Advantages:
- Restarts fewer operators if the runtime supports local recovery.
- Healthy independent stages can stay running.
- Cuts restore compute when state is cleanly partitioned.

Costs and requirements:
- Requires compatible checkpoint/state ownership.
- Boundaries need exact replay/ack semantics.
- Upstreams/downstreams must resynchronize offsets and outputs.
- Buffers or durable logs may be needed while a stage restarts.
- Must prevent duplicate or lost outputs when restarting a stage.

### 8.3. Fusion Can Widen the Restart Unit

When multiple operators chain into one task, a task failure restarts all chained operators together. This works well when operators are stateless, cheap, and tightly coupled. It works poorly when one operator holds massive state or slow dependencies while other operators should stay responsive.

Evaluate recovery scope by **state bytes to restore**, **input records to replay**, **restarted operator count**, and **catch-up time**, not merely restarted process count.

## 9. State Placement and Operator Identity

Stateful operators need stable identities so the runtime maps state correctly during restores or physical plan updates.

### 9.1. State Ownership

State can be distributed across key groups, partitions, shards, or tasks. Fusion must not blur logical state ownership boundaries. When changing parallelism or topology, the runtime must know how old state splits/merges and transfers to new owners.

### 9.2. Operator IDs and Topology Evolution

When changing fusion plans, adding/removing operators, altering chains, or changing parallelism:
- Keep stable operator identities if state semantics remain compatible.
- Use migrations when state schemas or layouts change.
- Verify which operators can restore from older checkpoints.
- Test key-group rescaling and repartitioning.
- Check timers and pending async operations.
- Never reuse IDs for operators with different state meanings.

A new physical plan can restore from an old checkpoint if the runtime supports it and state mappings remain valid. Never assume every engine migrates state automatically just because the logical graph looks unchanged.

### 9.3. Large State Warrants Considering Boundaries

If `Aggregate` holds tens of GBs of state while `Parse`/`Filter` are stateless, fusing everything means a failure in `Parse` forces the task holding huge state to restart. Splitting out the stateful stage can shrink recovery scope if the runtime supports independent restores. Conversely, adding network boundaries and queues can enlarge channel checkpoints. Compare total cost.

## 10. Shuffles, Repartitioning, and Fusion Limits

Certain operations force data to switch partitions, such as keyed group-bys, distributed joins, or global sorts. These are usually natural physical boundaries.

### 10.1. Why Are Shuffles Expensive Boundaries?

Shuffling may require:
- Record serialization.
- Key hashing/partitioning.
- Network transmission.
- Producer and consumer buffering.
- Disk spills when memory runs short.
- Retries/replays on worker or network failures.

Fusing before a shuffle reduces map/filter overhead. Fusing across a shuffle usually cannot execute as an in-process call because data must cross partitions/workers.

### 10.2. Fusing on Both Sides of a Boundary

A common pattern:

```mermaid
flowchart LR
    S[Source] --> C["Fused CPU chain<br/>Parse → Filter → Normalize"]
    C --> H["Shuffle / repartition<br/>key = accountId"]
    H --> A["Stateful chain<br/>Aggregate → Format"]
    A --> K[Sink]
```

Before the shuffle, fuse stateless transforms to shrink bytes sent over the network. After the shuffle, fuse small operators sharing a lifecycle as long as state/recovery scope stays manageable.

### 10.3. Fusion Does Not Solve Skew

If one key receives most events, a single partition remains a bottleneck even when operators are fused. Inspect key distributions, partition sizes, and state bytes. Splitting operators may aid visibility or scaling, yet hot keys require proper partitioning fixes.

## 11. Queue Capacity and Memory Budgets

Every buffered boundary needs a budget. When queue capacity is counted in records yet payloads vary in size, record limits alone fail to protect memory.

An estimate:

\[
Memory_{queue}\approx Capacity_{records}\times AverageRecordBytes
\]

Add object overhead, indexes, serialization buffers, network buffers, retry copies, and batch containers. When payload sizes vary widely, bound by bytes or enforce both record and byte limits.

### 11.1. Small Queues

Advantages:
- Backpressure propagates early.
- Less memory and less in-flight data to snapshot.
- Lower queue age when downstream slows down.

Trade-offs:
- Short bursts block producers easily.
- Throughput may dip if queues are smaller than batching/network latency needs.
- Can increase context switching and rate jitter.

### 11.2. Large Queues

Advantages:
- Absorbs longer bursts.
- Reduces immediate blocking between producer and consumer.
- Can improve throughput during brief downstream slowdowns.

Trade-offs:
- Large memory footprint.
- Higher queueing latency.
- Large unaligned/in-flight checkpoints.
- Recovery must replay or restore more data.
- On process crash, in-memory queues lose unpersisted data unless snapshotted or durable.

### 11.3. Byte-Level and Age-Level Queue Monitoring

Monitor:
- Queue depth in records and bytes.
- Oldest message age.
- Queue fill ratio.
- Producer blocked time.
- Consumer utilization.
- Spill bytes.
- Drop/reject counts.

Queue age reveals how long items wait; record count alone masks payload sizes and wait times.

## 12. Choosing Boundaries by Operator Characteristics

| Characteristic | Typical leaning | Rationale |
|---|---|---|
| Stateless, CPU-bound, small records | Prefer fusion | Cuts per-record overhead |
| Stateless, needs different parallelism | Consider splitting | Scales independently |
| I/O-bound or slow API calls | Split async/buffer boundary | Avoids stalling CPU chains while waiting |
| Stateful, small state, same lifecycle | Can fuse | Cuts channel overhead |
| Stateful, large state or costly restore | Consider splitting | Limits recovery scope if engine supports it |
| Shuffle/repartition | Boundary usually needed | Data must switch partitions |
| Slow/unstable sink | Split with bounded queue or durable log | Controls pressure and retries |
| Non-idempotent side effects | Explicit boundary/transaction | Controls replay and duplicates |
| Ultra-low latency | Fusion helps | Fewer hops and queues |
| Very tight RTO | Prefer verifiable recovery boundaries | Shrinks state/replay scope |

These are tendencies, not rigid rules. For instance, an API call can use an async operator inside the same task without a network task boundary; conversely, a CPU-bound map may need splitting if it is the bottleneck needing separate scaling.

## 13. Quantitative Model for Weighing Fusion

Never choose fusion just to reduce operator count. Estimate end-to-end cost.

### 13.1. Latency

A simple model:

\[
L_{total}\approx
L_{compute}
+L_{queue}
+L_{network}
+L_{serialization}
+L_{scheduling}
\]

Fusion usually lowers network, serialization, queueing, and scheduling latency. Yet if fusion lets a slow operator stall the chain, wait times and contention can rise.

### 13.2. Throughput

End-to-end throughput is bounded by the lowest-capacity stage:

\[
Throughput_{graph}\leq
\min(C_1,C_2,\ldots,C_n)
\]

Fusion does not raise an inherently slow stage's natural capacity. It trims overhead to raise effective capacity, yet can forfeit the ability to scale the bottleneck stage independently.

### 13.3. Backpressure and Queue Growth

When arrival rate \(\lambda\) exceeds service rate \(\mu\), queues grow. Once full, producers must block, drop demand, spill, or reject. A larger buffer only delays when backpressure reaches the source.

### 13.4. Recovery Time

Approximate as:

\[
T_{recovery}\approx
T_{detect}
+T_{restart}
+T_{restore}
+T_{replay}
+T_{catchup}
+T_{verify}
\]

Fusion shrinks channel data to restore yet widens the restart unit. Splitting stages shrinks restart scope yet adds channel state and queues. Net outcome depends on state placement, checkpoint mode, and runtime recovery semantics.

### 13.5. Recovery Work

A useful conceptual comparison is total work to recover:

\[
RecoveryWork =
StateBytesToRestore
+InFlightBytesToRestore
+InputBytesToReplay
\]

This is a conceptual indicator, not a single homogeneous physical unit. Measure each component separately rather than adding state bytes and input bytes as if they shared identical processing cost.

## 14. Java 17 Example: Direct Fusion vs. Bounded-Queue Boundary

The example below simulates two ways of connecting `Parse` and `Enrich`:

- **Fused:** producer calls `Parse` and `Enrich` directly in the same execution thread.
- **Buffered:** producer submits records through an `ArrayBlockingQueue`; consumer runs `Enrich` on a separate thread. When the queue fills, `put` blocks, demonstrating backpressure.

This example uses only an in-memory queue. It is not a durable recovery boundary and loses queued items on process crash. Surviving crashes requires a durable broker/log or a checkpoint protocol recording channel state and source positions consistently.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class FusionBackpressureDemo {
    private static final int RECORDS = 20;
    private static final String STOP = "__STOP__";

    static String parse(int id) {
        return "record-" + id;
    }

    static String enrich(String record) {
        // Simulate a slower downstream operation.
        try {
            Thread.sleep(40);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(interrupted);
        }
        return record + "-enriched";
    }

    static void runFused() {
        long started = System.nanoTime();

        for (int id = 0; id < RECORDS; id++) {
            String parsed = parse(id);
            String enriched = enrich(parsed);
            consume(enriched);
        }

        printElapsed("Fused", started);
    }

    static void runBuffered() throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(3);
        long started = System.nanoTime();

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    String item = queue.take();
                    if (STOP.equals(item)) {
                        break;
                    }
                    consume(enrich(item));
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }, "enrichment-consumer");

        consumer.start();

        for (int id = 0; id < RECORDS; id++) {
            String parsed = parse(id);
            long beforePut = System.nanoTime();
            queue.put(parsed);
            long blockedNanos = System.nanoTime() - beforePut;

            if (blockedNanos > TimeUnit.MILLISECONDS.toNanos(1)) {
                System.out.printf(
                    "Producer waited %.2f ms for queue capacity%n",
                    blockedNanos / 1_000_000.0
                );
            }
        }

        queue.put(STOP);
        consumer.join();
        printElapsed("Buffered", started);
    }

    static void consume(String value) {
        // Replace with a real downstream operation.
        if (value.isEmpty()) {
            throw new IllegalArgumentException("empty record");
        }
    }

    static void printElapsed(String label, long started) {
        double millis = (System.nanoTime() - started) / 1_000_000.0;
        System.out.printf("%s elapsed: %.2f ms%n", label, millis);
    }

    public static void main(String[] args) throws InterruptedException {
        runFused();
        runBuffered();
    }
}
```

Save as **FusionBackpressureDemo.java**, compile with **javac FusionBackpressureDemo.java**, and run **java FusionBackpressureDemo** on JDK 17 or later.

### 14.1. What to Observe

- In fused mode, the producer advances only after `Enrich` finishes the current record.
- In buffered mode, the producer can run ahead of the consumer until queue capacity 3 fills.
- Once full, `put` blocks; wait time illustrates backpressure propagating to the producer.
- The queue absorbs short bursts yet does not speed up `Enrich`.
- Buffered mode is not guaranteed to beat fused mode in total elapsed time; results depend on workload, thread scheduling, and actual costs.

### 14.2. Example Limitations

- `Thread.sleep` merely simulates slow I/O and is not a benchmark.
- The queue is not durable; a process crash drops pending records.
- Does not simulate checkpoint barriers, state backends, retries, or exactly-once sinks.
- Uses one producer and one consumer without partitioning or key skew.
- Real runtimes implement async boundaries with mailboxes, network buffers, or brokers rather than `BlockingQueue`.

## 15. Observing the Graph Before Changing Fusion

Collect baseline metrics under identical workloads and durations.

| Metric | Question |
|---|---|
| Operator busy/idle time | Which operator actually burns CPU? |
| Task/chain busy time | Is the chain blocked or computing? |
| Backpressure time | At which stage does pressure start and how far does it spread? |
| Queue depth/bytes/age | Are buffers absorbing bursts or building backlog? |
| Serialization bytes/time | Which boundaries cost CPU and network? |
| Network throughput/latency | Are shuffles or remote edges bottlenecked? |
| State bytes per operator | Which operator makes checkpoints/restores heavy? |
| Checkpoint duration | Does alignment, snapshotting, or uploading dominate? |
| Checkpoint size | Does state or in-flight channel data dominate? |
| Restart scope | When one task fails, how many operators restart? |
| Restore/replay duration | Which step consumes recovery time? |
| Time-to-catch-up | How long after restart to return to target lag? |

### 15.1. Signs to Fuse

- Small, stateless, consecutive operators.
- High serialization/network cost relative to compute.
- No need for independent scaling or scheduling.
- Small intermediate queues creating significant overhead.
- Restarting the chain does not meaningfully increase state/replay cost.

### 15.2. Signs to Split

- An I/O-bound stage stalls a thread or chain.
- A stage has sharply different capacity or SLAs.
- A bounded queue is needed to absorb bursts.
- A stateful operator holds huge state needing its own recovery scope.
- A shuffle or repartition is mandatory.
- Retries, circuit breakers, or isolation are needed for flaky dependencies.
- Metrics show a bottleneck operator is hidden inside a chain.

## 16. Controlled Optimization Process

### Step 1 — Capture Logical and Physical Plans

Record operator chains, tasks, threads, network edges, queues, state owners, and checkpoint boundaries. Identify engine-mandated vs. configurable boundaries.

### Step 2 — Classify Operators

Label each operator:
- Stateless or stateful.
- CPU-bound or I/O-bound.
- Processing time and variance.
- State size and mutation rate.
- Required parallelism.
- Whether it has side effects.

### Step 3 — Identify the Bottleneck

Use busy time, backpressure, queue age, serialization, state size, and checkpoint duration to locate the limiting stage. Never optimize an operator solely because it sits on the data path.

### Step 4 — Formulate a Fusion Hypothesis

For example: fusing `Parse` + `Validate` will cut serialization and queue overhead because both are stateless, share parallelism, and have tiny service times.

### Step 5 — Change One Boundary at a Time

Keep workload, input rate, parallelism, checkpoint interval, and sink semantics constant if possible. Change the fusion plan and re-measure. Changing multiple factors at once obscures causality.

### Step 6 — Measure Both Steady State and Failure Paths

Measure normal latency/throughput; then inject worker failures, checkpoint failures, downstream slowdowns, and source replays. A faster plan whose RTO blows past budget is not a good plan.

### Step 7 — Verify Correctness

Compare outputs by event ID/key, counts, aggregates, revisions, and sink commits. Confirm zero lost or duplicated records across retries and recovery.

### Step 8 — Keep or Roll Back by Thresholds

Accept changes that improve target metrics without violating memory, checkpoint, RTO, RPO, or correctness budgets. Archive the physical plan and measurements for reproducibility.

## 17. Decision Matrix by Primary Goal

| Primary goal | Fusion | Boundary / buffer | Recovery |
|---|---|---|---|
| Low latency for CPU pipelines | Higher across small stages | Keep only essential boundaries | Checkpoint chain under shared lifecycle |
| Absorb short bursts | Moderate | Bounded queues at capacity mismatches | Explicit snapshot/queue semantics |
| Slow downstream API | Split async stage | Cap in-flight requests and queues | Retries/timeouts, replay, or durable queues |
| Large state, expensive restore | Selective fusion | Consider boundaries around stateful stage | Separate checkpoints and state mapping if engine supports |
| Large shuffles | Fuse before/after shuffle | Keep network boundary | Checkpoint channels and partition mappings |
| Very tight RTO | Avoid overly wide chains | Verifiable recovery boundaries | Warm capacity, frequent checkpoints, fast replay |
| Low infrastructure cost | Fuse stateless stages appropriately | Fewer buffers and network hops | Longer replay if business rules permit |
| High fault isolation | Limit chains to small failure domains | Isolate unstable dependencies | Region restarts and durable handoffs |

Never pick "maximum fusion" or "maximum splitting" as an isolated goal. Pick the topology that meets SLAs at reasonable total cost.

## 18. Common Design Mistakes

**Fusing every operator to boost throughput.** One slow I/O stage stalls the whole chain and blocks independent scaling.

**Splitting every operator into a separate task.** Serialization, network, and scheduling overhead can outweigh isolation benefits.

**Treating large queues as a cure for backpressure.** Queues only delay filling and inflate memory, latency, checkpoints, and replay cost.

**Treating in-memory queues as durable boundaries.** Process crashes lose queued items.

**Assuming boundaries automatically isolate failures.** Tasks may share a process, heap, state backend, or restart region.

**Assuming fusion eliminates checkpoint costs.** Stateful operators still require snapshotting and restoring.

**Ignoring unaligned checkpoint channel state.** Large in-flight data inflates checkpoints.

**Changing chains without preserving operator identities.** Restoring from old checkpoints can fail or map state wrongly.

**Scaling stages without checking key skew.** One hot partition still caps throughput.

**Measuring throughput while ignoring latency and queue age.** Systems can achieve high throughput by accumulating huge backlogs.

**Skipping recovery testing after optimization.** Plans fast in steady state may widen restart scope and replay distance.

**Using unbounded retries after splitting stages.** Queues and pending work grow indefinitely when dependencies fail.

**Omitting byte/in-flight limits.** Large records can exhaust memory long before hitting record-count caps.

## 19. Practice Exercise: Optimizing an Order Pipeline with Slow API Enrichment

### Context

A pipeline ingests 30,000 order events/second. The graph consists of:
- Parse JSON.
- Validate schema.
- Enrich via customer API.
- Aggregate by account.
- Write to sink.

`Parse` and `Validate` are CPU-bound and stateless. `Enrich` calls an external API with p95 latency of 250 ms and concurrency limits. `Aggregate` holds 80 GB of keyed state. `Sink` commits in batches.

Currently `Parse`, `Validate`, and `Enrich` share one chain; `Aggregate` and `Sink` run in separate tasks. When the API slows down, the source experiences backpressure and checkpoint duration climbs.

### Requirements

Design a new physical plan balancing latency, backpressure, and recovery.

### Implementation Steps

1. Measure CPU time of `Parse`/`Validate` and API latency/concurrency of `Enrich`.
2. Verify `Parse` + `Validate` can fuse without altering semantics.
3. Evaluate splitting `Enrich` behind an async/buffer boundary.
4. Set byte-bounded queue capacity and cap in-flight requests to API quota.
5. Define timeouts, retry budgets, circuit breakers, and dead-letter policies for `Enrich`.
6. Check whether enrichment data can be cached or versioned for deterministic replay.
7. Keep the 80 GB `Aggregate` state at a boundary matching checkpoint/restart semantics.
8. Measure aligned checkpoints before/after splitting `Enrich`; test unaligned checkpoints if supported under heavy backpressure.
9. Compare channel state size, state restore time, and replay distance.
10. Inject API timeouts, worker crashes, checkpoint failures, and sink slowdowns.
11. Verify event IDs, aggregates, and sink revisions have no duplicates or losses.
12. Compare network, queue memory, workers, and RTO between the two physical plans.

### Acceptance Criteria

- `Parse`/`Validate` cut overhead without changing results.
- `Enrich` does not block CPU chain threads while waiting on the API.
- Queues are bounded and propagate backpressure to the source when full.
- API concurrency stays within quota.
- Retries do not cause unbounded pending request growth.
- Checkpoints still capture consistent state and source positions.
- Recovery neither loses nor duplicates orders.
- Aggregate state restore stays within target RTO.
- Time-to-catch-up after failures is measured.
- Total compute, network, storage, and operational cost stays within budget.

## 20. Checklist Before Deciding Fusion Boundaries

1. **Physical plan:** Which operators chain, which tasks are separate, and which boundaries are network/shuffles?
2. **Operator profile:** Stateless/stateful, CPU/I/O, service time, and variance?
3. **Capacity:** Which stage is the bottleneck, and do stages need different parallelism?
4. **Backpressure:** Where does pressure start, which queues fill, and can sources pause?
5. **Buffers:** Record/byte capacities, oldest age, and overflow policies?
6. **Memory:** How much do queues, state, network buffers, and in-flight data consume?
7. **Checkpoints:** Barrier alignment, channel state, snapshot size, and commit duration?
8. **Recovery scope:** Which tasks/regions restart when an operator fails?
9. **State mapping:** Are operator IDs, key groups, and schemas checkpoint-compatible?
10. **Replay:** Which inputs must be reread, and is the sink idempotent/transactional?
11. **Durability:** Is the boundary an in-memory queue, durable log, or checkpointed channel?
12. **Observability:** Are operator-level metrics visible inside chains and queue age tracked at boundaries?
13. **Failure isolation:** Do slow/failing dependencies affect a shared process or state backend?
14. **SLAs:** Are latency, throughput, RPO, RTO, and time-to-catch-up met?
15. **Cost:** Are compute, network, storage, memory, and operational overhead balanced?
16. **Validation:** Have steady-state benchmarks and worker/node failure drills been run?

Fusion lowers overhead by bringing nearby operators into a single execution unit. Boundaries regulate demand, isolate resources, and can narrow recovery scope when supported by the runtime. Yet boundaries also introduce queues, network traffic, serialization, and in-flight state; fusion can widen restart units and let a slow stage stall an entire chain. Place boundaries where real differences exist in capacity, I/O, state, shuffles, or failure domains; fuse small operations sharing a lifecycle. Base final decisions on latency, queue age, checkpoint size, restore/replay times, and correctness under failure drills—not healthy-state throughput alone.
