# Resource Management When Structure or Volume Changes

In a dataflow system, the number of tasks, processing branches, and data rates can change while the system is running. A pipeline that starts with a few nodes may open additional branches when encountering new event types; a `groupBy` operator may create more groups by key; a traffic spike can rapidly swell queued tasks and buffered data.

**Dynamic resource management** is the adjustment of CPU, memory, workers, queues, connections, and processing state to match actual demand while preserving system safety limits. The goal is to maintain appropriate throughput and latency without letting queues, state, or running task counts grow out of control.

This lesson belongs to the **Dynamic Dataflow** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on managing resources as topology or workload changes: measuring load, budgeting resources, bounding concurrency and buffers, backpressure, scaling out/in, migrating state, and handling overload.

One principle to keep in mind: when data persistently arrives faster than it can be processed, a system cannot simultaneously retain every element, use finite memory, and neither throttle nor offload storage elsewhere. An explicit policy is required: slow the source, persist durably, add capacity, or shed/reduce data if business rules allow.

## 1. Why Do Resource Demands Change in Dataflow?

Consider an order-processing pipeline:

```mermaid
flowchart LR
    S["Event source"] --> V["Validate"]
    V --> R{"Order type?"}
    R -->|Standard| N["Normal flow"]
    R -->|Needs review| F["Fraud check"]
    N --> M["Merge results"]
    F --> M
    M --> W["Write data"]
```

When the share of orders requiring fraud review rises, the `Fraud check` branch receives more traffic. If that branch is slow, its queue can grow even while other nodes have spare CPU. If a new order type appears and the system spawns an extra branch, required workers, buffers, and connections shift as well.

Common drivers:

- **Fluctuating source rates:** events surge during peak hours, campaigns, or batch imports.
- **Varying data sizes:** large payloads, images, logs, or wide records increase memory and network load.
- **Topology changes:** adding/removing branches, filters, joins, partitions, or nodes by data type.
- **Growing cardinality:** new keys, tenants, sessions, or windows expand state.
- **Dependency latency:** a slow external service keeps tasks and connections alive longer.
- **Errors and retries:** downstream failures cause messages to be retained or replayed, adding load.
- **Changing parallelism:** partition or worker counts scale up or down.

Therefore, watching overall CPU alone is insufficient. One node may bottleneck on queues, memory, I/O, connections, or hot keys while aggregate machine CPU stays low.

## 2. Identifying Resources to Manage

| Resource | Where typically consumed | Metrics to observe | Risk when unbounded |
|---|---|---|---|
| **CPU** | Transforms, parsing, joins, compression/encryption | CPU utilization, processing time, run queue | Rising latency, worker contention |
| **Heap / memory** | Queues, state, batches, object graphs | Heap, allocation rate, GC pauses, state bytes | Long GC pauses, OOM |
| **Thread / task** | Executors, async callbacks, blocking I/O | Active workers, pending tasks, in-flight | Context switching, growing task queues |
| **Network** | RPCs, brokers, shuffles, state transfers | Bytes/s, connection count, retries, latency | Network saturation, cascading timeouts |
| **Disk / durable log** | Spills, checkpoints, replays, brokers | IOPS, disk usage, write latency, lag | Disk exhaustion, backlog |
| **Connections** | Databases, HTTP clients, brokers | Pool active/idle, wait time, rejections | Connection exhaustion, stalled requests |
| **State** | Windows, joins, dedup, groupBy | Active keys, state bytes, state age | Unbounded state growth |
| **Queues / buffers** | Between nodes and at sources | Depth, bytes, oldest item age | Memory growth, accumulated latency |

A system may still have spare CPU yet be out of database connections. Adding workers in that case usually worsens contention. Likewise, enlarging buffers absorbs short spikes but cannot fix a sustained throughput mismatch.

## 3. Measuring Load per Node and per Edge

To adjust the right component, monitor data flow through every stage:

```mermaid
flowchart LR
    A["Source"] --> QA["Queue A"]
    QA --> P["Processor"]
    P --> QB["Queue B"]
    QB --> S["Sink"]
    QA -.->|"Depth / age"| M["Metrics"]
    P -.->|"CPU / latency"| M
    QB -.->|"Depth / bytes"| M
    S -.->|"Throughput / errors"| M
```

Key metrics:

- **Arrival rate (`λ`):** items or bytes arriving per second.
- **Service rate (`μ`):** items or bytes processed by a node per second.
- **Queue depth:** waiting items count.
- **Queue age:** how long the oldest item has waited.
- **In-flight:** accepted items/tasks not yet completed.
- **Processing latency:** processing duration at a single node.
- **End-to-end latency:** time from source to sink.
- **Error/retry rate:** failure rate and retry counts.
- **State size/cardinality:** active keys and retained state volume.

If `λ > μ` persists, backlog grows roughly by:

```text
backlog growth ≈ λ - μ
```

For example, a node receives 1,500 events/second but processes 1,200 events/second. Without throttling or dropping:

```text
backlog growth = 1,500 - 1,200 = 300 events/second
```

An empty queue with a 9,000-event capacity fills in roughly 30 seconds under a constant-rate model. Actual time also depends on payload sizes, bursts, other queues, and variable processing speeds.

Measure **P95/P99 latency** alongside averages. A node with low mean processing time yet occasional slow requests can hold workers and connections long enough to cut effective throughput under load.

## 4. Budgeting Resources Before Scaling

Do not wait for an OOM crash to establish limits. Estimate maximum resource consumption per component upfront.

### 4.1. Memory budget

An estimate for a pipeline:

```text
M_total ≈ M_queues + M_state + M_batches
          + M_inflight + M_network + M_runtime_headroom
```

For a queue bounded by item count:

```text
M_queue ≈ queueCapacity × averageRetainedBytesPerItem
```

For example, 3 queues, each capped at 2,000 events, averaging 2 KiB retained payload per event:

```text
3 × 2,000 × 2 KiB = 12,000 KiB ≈ 11.72 MiB payload
```

That covers payload only. Object headers, references, queue nodes, metadata, serialization copies, and library buffers raise real consumption higher. If event sizes vary widely, use max bytes or high percentiles rather than relying solely on averages.

### 4.2. Concurrency budget

If a node has `W` workers and each worker handles an average of `μ_w` events/second, ideal capacity is near:

```text
capacity ≈ W × μ_w
```

Actual capacity is constrained by CPU, databases, network, rate limits, and downstream nodes. Adding workers past the bottleneck only increases queued tasks or resource contention.

For CPU-bound work, worker counts typically start near available cores and tune by measurement. For I/O-bound work, more concurrent waiting tasks than cores may be needed, yet connections and in-flight requests must remain bounded. Virtual threads reduce thread overhead in some blocking workloads; they **do not give databases, networks, or downstream services extra capacity**.

### 4.3. Total budget rather than isolated per-queue budgets

If every queue gets a generous individual capacity, total memory can exceed heap even when each queue looks safe in isolation. Sum all queues, state, batches, retries, tasks, and buffers across every stage. Reserve headroom for GC, thread stacks, direct memory, and recovery operations.

## 5. Bounding Queues, Tasks, and In-Flight Data

Every asynchronous boundary can accumulate data:

- Executor queues.
- Buffers between operators.
- Batches being assembled or transmitted.
- Tasks awaiting RPC responses.
- Join/window/groupBy state.
- Retry queues and dead-letter queues.

At each boundary, specify:

1. Maximum capacity by **item count**.
2. Maximum capacity by **bytes** when payload size varies.
3. Active in-flight tasks or requests.
4. Maximum wait duration.
5. Full-buffer behavior: wait, reject, spill, retry, or drop.

An unbounded queue can mask a bottleneck temporarily, yet backlog keeps growing whenever the source outpaces the sink. Once queues grow large, end-to-end latency climbs because events wait much longer before processing.

### Bounded queues in Java

`ArrayBlockingQueue` or bounded `LinkedBlockingQueue` caps waiting elements. With executors, note that `Executors.newFixedThreadPool(n)` uses an unbounded pending queue in standard JDK implementations. Limiting thread count does not limit pending task count.

## 6. Backpressure and Admission Control

**Backpressure** communicates receiving capacity from downstream back upstream. In Reactive Streams, subscribers grant demand via `Subscription.request(n)`; publishers emit only within remaining demand.

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> J["Join"]
    J --> W["Write"]
    W -.->|"Demand / capacity"| J
    J -.->|"Backpressure"| P
    P -.->|"Backpressure"| S
```

Data flows forward; throttling signals flow backward. The mechanism works only when operators and sources honor demand. If a node receives events and immediately dumps them into an unbounded queue, pressure merely shifts into that queue.

**Admission control** decides whether to accept new work before consuming resources. Examples:

- Reject new requests when pending tasks hit a threshold.
- Cap concurrent requests to a database.
- Enforce per-tenant or per-task-type quotas.
- Use timeouts so workers are not held indefinitely.
- Route requests to a durable queue if sources cannot wait.

On `Publisher<PaymentEvent>`, `request(100)` authorizes up to 100 events. On `Publisher<List<PaymentEvent>>`, the same call authorizes 100 batches, not 100 records or 100 bytes. Demand must pair with limits on batch size and in-flight bytes.

## 7. Tuning Parallelism per Node

Not every node needs the same worker count. A pipeline might include:

- Parse: CPU-bound.
- Enrich: I/O-bound calling external services.
- Aggregate: stateful, partitioned by key.
- Sink: constrained by database connections or write throughput.

Each node needs its own concurrency, queue, and timeout settings. If the sink writes only 500 records/second, raising parse workers from 4 to 32 will not raise final throughput; it will likely just grow the queue ahead of the sink.

### Increasing and decreasing workers

When increasing parallelism:

1. Confirm the bottleneck sits at a scalable node.
2. Check that downstream has spare capacity.
3. Increase workers/partitions gradually.
4. Observe throughput, latency, queues, and errors.
5. Stop scaling if gains diminish or contention rises.

When decreasing parallelism:

1. Stop assigning new tasks to workers slated for removal.
2. Wait for in-flight tasks to finish or cancel per policy.
3. Persist checkpoints/state if required.
4. Release connections and buffers.
5. Hand over partitions to remaining workers.

Never abruptly terminate a worker holding uncommitted state or open transactions.

## 8. Scaling Out and Scaling In When Topology Changes

**Scale out** adds workers or partitions to process more data concurrently. **Scale in** reduces workers during low load to save resources.

```mermaid
flowchart TD
    G["Monitor load and backlog"] --> D{"Sustained threshold breach?"}
    D -->|Yes| C{"Can the node scale?"}
    C -->|Yes| O["Scale out / add partitions"]
    C -->|No| A["Admission control / load shedding"]
    D -->|No| L{"Low load sustained?"}
    L -->|Yes| I["Drain and scale in"]
    L -->|No| W["Keep current config"]
    O --> V["Re-measure throughput, latency, state"]
    A --> V
    I --> V
    W --> V
```

### Scaling out is not just adding threads

For stateless nodes, spreading work across new workers is straightforward. For stateful nodes such as keyed joins, windows, or deduplication, state ownership and pending data must move too.

A common sequence:

1. Identify the partition key and key-to-worker mapping.
2. Snapshot/checkpoint current state.
3. Pause or coordinate data emission for partitions being moved.
4. Transfer state and corresponding offsets/progress to the new worker.
5. Restore state, confirm readiness, then switch traffic.
6. Monitor late events, retries, and ordering after migration.

If state and offsets fall out of sync, the new worker may reprocess events or skip uncommitted ones. When per-key ordering is required, all events for a key must follow strict ownership rules during rebalancing.

### Scaling in requires draining

When removing a worker, do not immediately kill the container or thread. Mark the worker to accept no new partitions, wait for in-flight tasks to finish, checkpoint state, transfer partitions, and only then release resources. If draining cannot complete within a deadline, apply explicit cancellation and safe replay policies.

## 9. Controlled Topology Changes

Dynamic dataflow may add or remove nodes/edges based on config or data types. This creates risk if a new topology activates without sufficient resources.

Before enabling a new branch:

- Validate schemas and token types at both ends of new edges.
- Check cycles, dependencies, and initial tokens if feedback exists.
- Estimate additional workers, queues, state, connections, and network bandwidth.
- Configure capacities and timeouts before admitting traffic.
- Version topologies/configs so it is clear which structure processed each event.
- Roll out incrementally with rollback capability.
- Reclaim state, timers, subscriptions, and buffers when nodes are removed.

If an event spawns extra nodes or subtasks, cap fan-out and depth. Otherwise, a small input can multiply work many times over and expand the topology unboundedly.

## 10. Autoscaling: Signals, Thresholds, and Stability

Autoscalers typically rely on one or more signals:

| Signal | What it indicates | Limitation |
|---|---|---|
| CPU utilization | CPU consumption | Misses queue buildup caused by I/O waits |
| Queue depth | Pending work count | Ignores per-event size variations |
| Queue age | Wait time of oldest event | Requires SLA definitions per event type |
| Consumer lag | Gap between incoming and processed data | Can spike from partition skew alone |
| In-flight requests | Currently active requests | Does not indicate remaining duration |
| State bytes / active keys | State memory footprint | Must account for TTL and cardinality |
| P95/P99 latency | Service quality | Rises later after queues have already built up |
| Error/rejection rate | Overload or downstream failures | Must distinguish transient vs. data errors |

A sound autoscaling policy needs:

- **Min/max replicas:** avoid scaling to 0 when processing is needed and cap runaway growth.
- **Hysteresis:** separate scale-out and scale-in thresholds to prevent flapping.
- **Cooldown/stabilization windows:** do not react repeatedly to brief bursts.
- **Step size:** scale in moderate increments.
- **Scale-in drain:** reduce capacity only when tasks/state can hand off safely.
- **Downstream awareness:** do not add workers if the sink or database is already saturated.

For example, scale out when queue age exceeds SLA over several consecutive measurement windows, and scale in only when queues stay low and latency stays steady over a sustained period. Thresholds must reflect real workloads and SLAs rather than copying one fixed number across all nodes.

Autoscaling cannot fix an unscalable bottleneck, such as a single database at its throughput ceiling or a hot key forced into serial execution. In those cases, optimize queries, batch, partition, cache, apply quotas, or redesign the computation.

## 11. Handling Overload: Wait, Persist, Reject, or Shed Load?

Once capacity is reached, the system must apply a defined policy.

| Policy | When appropriate | Trade-off |
|---|---|---|
| **Backpressure / throttle source** | Source can wait or slow down | Can increase producer-side latency |
| **Durable queue / spill-to-disk** | Zero data loss required and source cannot stop | Requires capacity, retention, and replay management |
| **Reject / fail fast** | Caller can retry or handle failure | Task is not accepted on that attempt |
| **Drop newest** | Newest samples are optional | Loses recent samples |
| **Drop oldest / latest-only** | Only latest state matters | Loses historical/intermediate states |
| **Sampling / coalescing** | High-frequency telemetry or updates | Output no longer retains every event |
| **Degrade gracefully** | Non-essential secondary steps can be skipped | Reduced quality/completeness per policy |

Never drop payments, audit records, or mandatory business commands unless another durable guarantee exists. In multi-tenant setups, enforce quotas so one noisy tenant cannot exhaust queues and workers for everyone else.

## 12. Retries, Timeouts, and Circuit Breakers

When downstream slows down or fails, retries can amplify load. If many workers retry immediately in lockstep, the system can trigger a **retry storm**.

Safeguards:

- Bound retry count and total retry duration.
- Use exponential backoff with jitter to desynchronize retries.
- Set timeouts on RPCs, queue waits, and tasks.
- Use circuit breakers to pause calls to failing downstream services.
- Quarantine unrecoverable messages to a dead-letter queue.
- Enforce idempotency at sinks so retries do not duplicate side effects.
- Cap concurrent in-flight retry requests.

A timeout does not automatically cancel an external operation if the client or server lacks cancellation support. Understand whether the operation can keep running after the caller times out; if so, retrying may create two concurrent executions.

## 13. Java 17 Example: Bounded-Queue Executor and Worker Resizing

The example below uses `ThreadPoolExecutor` to illustrate a processing node with bounded workers and a bounded queue. When the queue is full and the pool hits max workers, new tasks are rejected; the application must decide whether to retry, wait, persist durably, or fail.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class DynamicResourceDemo {
    static ThreadPoolExecutor createPool() {
        return new ThreadPoolExecutor(
                2,                         // core workers
                4,                         // maximum workers
                30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(32), // bounded pending tasks
                new ThreadPoolExecutor.AbortPolicy()
        );
    }

    static void resize(ThreadPoolExecutor pool,
                       int targetCore,
                       int targetMax) {
        if (targetCore < 0 || targetMax <= 0 || targetCore > targetMax) {
            throw new IllegalArgumentException("Invalid pool size");
        }

        // When increasing max, raise max first so core never exceeds current max.
        // When decreasing max, lower core first so max never drops below core.
        if (targetMax > pool.getMaximumPoolSize()) {
            pool.setMaximumPoolSize(targetMax);
            pool.setCorePoolSize(targetCore);
        } else {
            pool.setCorePoolSize(targetCore);
            pool.setMaximumPoolSize(targetMax);
        }
    }

    static void process(int eventId) {
        try {
            // Simulates a finite-duration processing step.
            Thread.sleep(40);
            System.out.println("Processed event " + eventId);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor pool = createPool();

        try {
            // Initial load burst: bounded workers and pending tasks.
            for (int id = 1; id <= 80; id++) {
                final int eventId = id;
                try {
                    pool.execute(() -> process(eventId));
                } catch (RejectedExecutionException rejected) {
                    // Do not silently drop data: record for upstream handling.
                    System.out.println("Rejected event " + eventId);
                }
            }

            // Simulate adjusting capacity after observing load.
            resize(pool, 3, 6);

            System.out.println("Workers active: " + pool.getActiveCount());
            System.out.println("Queue depth: " + pool.getQueue().size());
            System.out.println("Pool size: " + pool.getPoolSize());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

Save as `DynamicResourceDemo.java`, then run `javac DynamicResourceDemo.java` and `java DynamicResourceDemo` (Java 17 or higher).

**Observations:**

- The pool has 2 core workers, up to 4 max workers, and a pending queue capped at 32 tasks.
- When core workers are busy, tasks enter the queue. Once the queue fills, the pool scales up to max workers; beyond that, `AbortPolicy` throws `RejectedExecutionException`.
- The application catches rejections so it can apply admission control or offload work to a durable queue. The demo merely prints a message to highlight the decision boundary; real systems must ensure lossless delivery if business rules require it.
- `resize` increases maximum before core when scaling up, and reduces core before maximum when scaling down, avoiding invalid intermediate configurations.
- `getActiveCount()`, `getQueue().size()`, and `getPoolSize()` are instantaneous observational metrics, not exact point-in-time invariants.

This example adjusts concurrency within **one JVM**. Scaling a distributed dataflow also requires migrating partitions/state, updating topology, coordinating checkpoints, and preserving ordering. Adding threads alone does not expand downstream capacity.

## 14. Operational Process for Managing Resources Under Changing Load or Topology

An operational workflow to apply:

1. **Measure baseline:** throughput, latency, queue age/depth, state bytes, CPU, memory, connections, and errors per node.
2. **Locate the bottleneck:** identify the node/edge driving backlog; do not scale the whole pipeline from total CPU alone.
3. **Estimate bounds:** calculate capacity by workers, bytes, queues, state, connections, and downstream quotas.
4. **Pick an action:** backpressure, add workers, repartition, increase batching, optimize the node, spill, or shed load.
5. **Validate topology:** ensure new branches have schemas, capacity, lifecycles, and fan-out caps.
6. **Controlled scale-out:** increase gradually, migrate state/partitions as needed, and monitor results.
7. **Safe scale-in:** drain tasks, checkpoint, hand off state, and release resources.
8. **Verify recovery:** test restarts, retries, node failures, and replays to ensure zero unintended data loss or duplicate side effects.
9. **Tune thresholds:** use operational metrics to adjust min/max, cooldowns, quotas, and alerts.

Each change should have success criteria: queue age drops, throughput rises, P99 latency meets SLA, state stays within budget, and errors/rejections do not spike abnormally.

## 15. Applied Exercise

A pipeline receives three event types:

- `OrderCreated`: 800 events/second.
- `PaymentConfirmed`: 400 events/second.
- `Telemetry`: 1,800 events/second.

The `Enrich` node can process 1,500 events/second. The `DatabaseSink` node writes at most 1,000 events/second. Each event averages 1 KiB payload. The queue before the sink has a capacity of 5,000 events. The system must never lose `OrderCreated` or `PaymentConfirmed`; telemetry may be sampled.

**Questions:**

1. What is the total arrival rate into `Enrich`? Does `Enrich` have enough capacity on average?
2. With `Enrich` processing at most 1,500 events/second, what is the maximum rate entering the pre-sink queue? How fast does backlog grow there per second?
3. Roughly how long until an empty 5,000-event pre-sink queue fills if `Enrich` runs at full speed under steady rates? What problem occurs in the queue ahead of `Enrich`?
4. Roughly how many MiB of payload sit in the full pre-sink queue, excluding overhead?
5. Which policies should apply to telemetry versus the two business event types?
6. If `Enrich` scales out to double capacity while `DatabaseSink` remains at 1,000 events/second, where is the bottleneck?
7. When scaling in a worker holding state keyed by `orderId`, what must happen before stopping the worker?

**Suggested Answers:**

1. Total arrival into `Enrich` is `800 + 400 + 1,800 = 3,000` events/second, exceeding its 1,500 events/second capacity by 1,500 events/second.
2. `Enrich` forwards at most 1,500 events/second while the sink handles 1,000 events/second, so the pre-sink queue grows by roughly `1,500 - 1,000 = 500` events/second.
3. The pre-sink queue fills in about `5,000 / 500 = 10` seconds. Meanwhile, sources send 3,000 events/second while `Enrich` handles 1,500, so backlog ahead of `Enrich` grows by roughly 1,500 events/second without backpressure or durable buffering. Sources must be throttled or pending data stored durably.
4. `5,000 × 1 KiB = 5,000 KiB ≈ 4.88 MiB` payload, excluding object/queue overhead.
5. `Telemetry` can use sampling/coalescing per contract; `OrderCreated` and `PaymentConfirmed` require backpressure, durable queues, or lossless retry mechanisms.
6. `DatabaseSink` remains the bottleneck if `Enrich` output exceeds 1,000 events/second; optimize/scale the sink or throttle upstream.
7. Stop assigning new partitions, drain in-flight tasks, checkpoint `orderId` state, hand off partitions/state and offsets to another worker, confirm the new owner is ready, and then release the worker.

### Takeaways

**Dynamic resource management must cover nodes, edges, and state.** Measure arrival/departure rates, queue age, in-flight tasks, state bytes, and latency to pinpoint the true bottleneck; bound workers, queues, batches, connections, and fan-out; use backpressure or admission control to keep load within service capacity. When scaling out/in or altering topology, coordinate checkpoints, partition ownership, state migration, and draining to maintain ordering, prevent data loss, and avoid duplicate side effects outside the contract.
