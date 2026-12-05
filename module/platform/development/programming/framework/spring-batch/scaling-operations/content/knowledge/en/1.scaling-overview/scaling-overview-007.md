# Coordination Overhead Between Workers in Spring Batch

## Lesson Objectives

A job processing 20 million records can speed up when running across multiple workers, yet the speedup never scales linearly with worker count. A manager must split and dispatch work, workers must fetch data and update state, the system must wait on the slowest slice, handle errors, and manage shared resources. The time, resources, and complexity introduced by these activities are collectively called **coordination overhead** between workers.

This lesson belongs to the **Scaling Overview** chapter in the **SPRING_BATCH_SCALING_OPERATIONS** module, aimed at scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models. This topic connects architecture choice with bottleneck measurement, thread safety, retry/restart behavior, operations, and real resource limits.

After this lesson, you will be able to:

- Identify which activities require coordination when a `JobExecution` runs across multiple threads, steps, partitions, or JVMs.
- Distinguish coordination overhead from useful item processing time and shared-resource wait time.
- Compare overhead across multi-threaded steps, parallel steps, local partitioning, remote chunking, and remote partitioning.
- Estimate the impact of chunk/partition size, worker count, load skew, message latency, and `JobRepository` updates.
- Measure actual speedup and locate the point where adding concurrency becomes counterproductive.
- Design dispatch, backpressure, retry/restart, and idempotency so workloads scale cleanly while keeping data accurate.

## 1. What Does “Coordination Between Workers” Actually Include?

A worker is a unit executing a slice of work. Depending on the Spring Batch model, a worker can be a thread executing chunks, a partition's worker `StepExecution`, an independent flow, or a remote JVM.

Coordination encompasses every activity **required for multiple units to complete one logical job together**:

1. **Work splitting:** deciding which items or ranges belong to which worker.
2. **Work dispatch:** delivering chunks, execution requests, or partition descriptors to processing units.
3. **State management:** creating, reading, and updating `JobExecution`, `StepExecution`, `ExecutionContext`, and checkpoints.
4. **Result synchronization:** knowing which slices succeeded, which failed, and when the job can proceed.
5. **Load throttling:** preventing a producer, thread pool, or manager from dispatching work beyond worker and DB capacity.
6. **Recovery:** handling timeouts, dead workers, rollbacks, redelivered messages, and restarts without dropping or duplicating data.
7. **Observability:** correlating logs, metrics, and traces across threads, processes, and shared resources.

Not every coordination task sends data over the network. Within one JVM, overhead may stem mainly from thread scheduling, locks, transactions, and state synchronization. Across multiple JVMs, you also pay for serialization, brokers, networking, heartbeats/timeouts, and multi-process operations.

### Distinguishing Three Kinds of Time

| Cost Type | Examples | Shrinks When Adding Workers? |
| --- | --- | --- |
| **Useful processing** | Reading records, business computation, writing valid output | Can drop along the critical path if well parallelized |
| **Coordination** | Splitting partitions, dispatching, persisting metadata, request/reply messages, joining | Usually rises with work units or communication hops |
| **Contention / waiting** | Connection waits, DB locks, queues, slow workers, rate limits | Can rise sharply when adding workers |

For instance, a 15-minute step does not mean all 15 minutes were spent burning CPU on items. If 6 minutes were spent waiting on DB writes and 3 minutes waiting on the last partition, adding worker CPU will not directly eliminate those two waits.

**Key point:** parallelism pays off when useful processing time drops by more than the added coordination and contention overhead.

## 2. Where Does Coordination Appear in Spring Batch?

Each Spring Batch component plays a distinct coordination role:

| Component | Coordination Role |
| --- | --- |
| **`JobRepository`** | Persists `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` metadata for tracking and restarts |
| **`Job`/`Step`** | Defines control flow, completion statuses, and processing boundaries |
| **`TaskExecutor`** | Supplies threads to execute chunks, flows, or partitions within one JVM per configuration |
| **`Partitioner`** | Generates partition names and `ExecutionContext` descriptors for each worker's data slice |
| **`PartitionHandler`** | Coordinates execution of partitions, either locally or via a remote mechanism |
| **Manager** | Splits, dispatches, or tracks work depending on the model |
| **Worker** | Executes chunks or worker steps; reports/persists results per the coordination protocol |
| **Message middleware** | Transports requests and replies in messaging-based distributed models |
| **Transaction manager** | Manages chunk/step transaction boundaries and configured resources |

The diagram below depicts a **remote partitioning** setup with manager, workers, and a shared `JobRepository`:

~~~mermaid
flowchart TB
    M["Manager JVM<br/>Partitioner + PartitionHandler"] --> Q[["Coordination channel / broker"]]
    Q --> W1["Worker JVM 1<br/>StepExecution A"]
    Q --> W2["Worker JVM 2<br/>StepExecution B"]
    Q --> W3["Worker JVM 3<br/>StepExecution C"]
    W1 --> D[("Source/destination DB")]
    W2 --> D
    W3 --> D
    R[("Persistent JobRepository")] --- M
    R --- W1
    R --- W2
    R --- W3
    W1 -. "status/response" .-> M
    W2 -. "status/response" .-> M
    W3 -. "status/response" .-> M
~~~

This is a conceptual model: exact payloads, reply channels, and metadata update sequences depend on your Spring Batch / Spring Batch Integration setup. Not every model uses a broker; local partitioning typically uses a `TaskExecutor` and ships zero items over the network.

### Why Does Metadata Have Overhead Too?

Each partition usually has a `StepExecution` with its own state. As workers read/write chunks and checkpoints, the system must persist execution state through `JobRepository`. Splitting a dataset into **tens of thousands of tiny partitions** can make `StepExecution` creation, bean instantiation, status updates, and completion processing a substantial cost.

`JobRepository` guarantees traceability and restartability, yet it also consumes DB connections and has a throughput ceiling. Adding workers does not automatically scale the metadata store's capacity.

## 3. A Simple Mathematical Model of Coordination Overhead

Suppose a workload has:

- \(T_s\): strictly sequential time.
- \(T_p\): execution time of the parallelizable portion on a single worker.
- \(p\): number of parallel processing units.
- \(T_c(p)\): coordination overhead lying on the critical execution path.
- \(T_w(p)\): wait time on shared resources/slow workers and load imbalance effects.
- \(T_f(p)\): extra cost caused by failures, retries, or recovery.

An estimation model can be written as:

\[
T_{\mathrm{job}}(p)
\approx T_s + \frac{T_p}{p}
+ T_c(p) + T_w(p) + T_f(p)
\]

This is a **reasoning model, not an exact benchmark predictor**. Activities can overlap in time; when measuring, classify time carefully to avoid double-counting. In particular, DB wait times can occur inside reading/writing as well as inside coordination.

In the ideal limit \(T_c=T_w=T_f=0\), this reduces to Amdahl's Law. In real systems, raising \(p\) shrinks \(T_p/p\) while the remaining terms can grow.

### Illustrative Example

Suppose sequential execution takes **3,720 seconds**: 120 seconds sequential and 3,600 seconds distributable. With 8 workers, ideal time is:

\[
120 + 3\,600/8 = 570\ \mathrm{seconds}
\]

After measuring in a test environment, the team estimates an extra 40 seconds on the critical path from startup/coordination, 130 seconds from DB waits, 70 seconds from an oversized final partition, and 20 seconds of error reprocessing:

\[
T_{\mathrm{observed}} \approx 570+40+130+70+20=830\ \mathrm{seconds}
\]

Actual speedup is:

\[
S(8) = 3\,720/830 \approx 4.48
\]

With eight workers, speed improves by about 4.48x instead of the ideal 6.53x. The durations in this example **are assumed non-overlapping for illustration**; in real measurements they must be timestamped/traced to avoid double-counting.

Reference **parallel efficiency**:

\[
E(p)=\frac{S(p)}{p}
\]

Here \(E(8)\approx56\%\). Efficiency is not the sole criterion, yet it highlights the combined drag of sequential work, coordination, and shared resources.

## 4. Multi-Threaded Step: Coordination Overhead Inside One JVM

A **multi-threaded step** uses a `TaskExecutor` to run chunks of one step across multiple threads. It usually needs no broker or separate worker JVMs, keeping network coordination low, yet introduces internal costs:

- Thread scheduling and context switching.
- Synchronizing access to a shared `ItemReader` or mutable components.
- Multiple concurrent transactions/chunks hitting the connection pool, writer, and DB at once.
- Chunks finishing out of read order; checkpoints/restarts must be verified.
- Lock, queue, or thread contention when spawning too many threads.
- Single-JVM GC pressure and memory bandwidth saturation.

~~~mermaid
flowchart TB
    S["One Step in one JVM"] --> T["TaskExecutor"]
    T --> A["Thread A: chunk 1"]
    T --> B["Thread B: chunk 2"]
    T --> C["Thread C: chunk 3"]
    A --> DB[("Shared DB")]
    B --> DB
    C --> DB
~~~

Complexity is easily underestimated because adding a `TaskExecutor` takes only a few lines. If the reader holds a mutable cursor or file position, adding threads can introduce race conditions and data corruption. **Synchronizing reads alone does not guarantee accurate checkpoints/restarts** when chunks commit out of order.

**Strategy:** use a moderate thread count, audit thread safety across reader/processor/writer, measure connection waits and rollbacks, and consider partitioning if data splits into independent slices.

## 5. Parallel Steps: Coordination Overhead Sits at the Join Point

**Parallel steps** run multiple independent flows/steps via a split with a `TaskExecutor`. Each flow keeps its own logic and step metadata; primary overhead typically stems from:

- Defining accurate dependencies across flows.
- Initializing and running multiple flows simultaneously.
- Sharing DB/CPU resources across concurrent steps.
- Waiting on the slowest branch at the synchronization point (*join*).
- Determining fail/restart state if one branch succeeds while another fails.

~~~mermaid
flowchart TB
    J[Job start] --> X[Split]
    X --> F1["Flow A: 8 min"]
    X --> F2["Flow B: 2 min"]
    X --> F3["Flow C: 5 min"]
    F1 --> G[Join/continue]
    F2 --> G
    F3 --> G
    G --> Z[Aggregation step]
~~~

If flows are independent and run concurrently with adequate resources, time to the join point is roughly **max(8, 2, 5) = 8 minutes** plus overhead. Running all three sequentially takes about 15 minutes. Yet adding threads will not shrink Flow A below 8 minutes unless Flow A itself is parallelized.

**When to choose:** business branches are clearly independent. Do not use parallel steps for steps with direct data dependencies unless termination/synchronization conditions are properly handled.

## 6. Local Partitioning: More `StepExecution`s, Less Reader Sharing

With **local partitioning**, the manager builds a `Map` of **partition name → `ExecutionContext`**. The `PartitionHandler` runs worker `StepExecution`s on threads inside the same JVM. Each worker gets its own input and checkpoint, such as an ID range or file list.

In return, the system must:

- Compute complete, non-overlapping partition boundaries.
- Create/manage separate metadata for each `StepExecution`.
- Initialize readers, processors, and writers under proper lifecycle scopes.
- Dispatch partitions onto available threads.
- Wait for the slowest worker and aggregate status.
- Keep partition names/inputs stable across restarts.

For example, 8 million records split across 8 partitions: if seven finish in 10 seconds while the eighth takes 90 seconds, group completion time is still dominated by the eighth partition. Coordination loss from **load skew** can exceed initialization and metadata time combined.

**Benefit:** when each partition gets a `@StepScope` reader bound to its own `ExecutionContext`, sharing a mutable read pointer is avoided. Thus, despite extra `Partitioner` and metadata work, data-boundary and restart logic are often clearer than sharing one stateful reader across threads.

### Partition Names Carry Operational Value

Names like **`partition-0`**, **`partition-1`**... are the identifiers Spring Batch uses to bind `StepExecution` state to work slices. If a `JobInstance` restarts and partition splits or names shift arbitrarily, new input slices may no longer match old checkpoints.

Lock high-watermarks/snapshots and split schemes before running; verify stability across restarts. Never re-query a changing `MAX(id)` per worker and alter ranges mid-process.

### Local Partitioning Example: Partition Count and Thread Count Are Separate Parameters

The Spring Batch 5.x Java DSL example below splits a fixed ID domain into multiple partitions while the `TaskExecutor` may run only four threads concurrently:

~~~java
@Bean
public Partitioner orderRangePartitioner() {
    return gridSize -> {
        int count = Math.max(1, gridSize);
        long total = 1_000_000L;
        long width = (total + count - 1) / count;
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (int i = 0; i < count; i++) {
            long minId = 1L + i * width;
            if (minId > total) {
                break;
            }
            long maxExclusive = Math.min(total + 1, minId + width);
            ExecutionContext input = new ExecutionContext();
            input.putLong("minIdInclusive", minId);
            input.putLong("maxIdExclusive", maxExclusive);
            result.put("partition-" + i, input);
        }
        return result;
    };
}

@Bean
public Step localManagerStep(
        JobRepository jobRepository,
        @Qualifier("workerStep") Step workerStep,
        Partitioner orderRangePartitioner,
        @Qualifier("partitionExecutor") TaskExecutor partitionExecutor) {
    return new StepBuilder("managerStep", jobRepository)
            .partitioner("workerStep", orderRangePartitioner)
            .step(workerStep)
            .gridSize(12)
            .taskExecutor(partitionExecutor)
            .build();
}
~~~

This example assumes standard imports, `workerStep`, `partitionExecutor`, and Spring Batch infrastructure beans are defined. The worker reader must use **`@StepScope`**, inject `minIdInclusive`/`maxIdExclusive` from **`stepExecutionContext`**, and read only that ID slice. **`gridSize(12)`** merely passes the suggested grid size to the `Partitioner`; concurrent execution is capped by the executor and infrastructure. If `partitionExecutor` has four threads, 12 partitions exist while at most roughly four worker steps run at once. The manager still tracks all 12 `StepExecution`s, so adding partitions adds management overhead even if thread count stays fixed.

## 7. Remote Chunking: Overhead of Shipping Items Over the Network

In **remote chunking**, the manager typically reads items, builds chunks, and sends them over middleware to workers to process/write, then receives replies. Coordination cost in this model scales **with chunk count and transported payload size**.

~~~mermaid
flowchart LR
    SRC[("Source")] --> M["Manager JVM<br/>read + build chunks"]
    M --> Q[["Broker / message channel"]]
    Q --> W1["Worker JVM A<br/>process/write"]
    Q --> W2["Worker JVM B<br/>process/write"]
    W1 --> DEST[("Destination")]
    W2 --> DEST
    W1 -. "response" .-> M
    W2 -. "response" .-> M
~~~

Cost components:

1. **Serializing/deserializing** items and chunk payloads.
2. **Sending messages/receiving replies**, network latency, broker throughput, and persistence depending on middleware.
3. **Handling acks, retries, timeouts**, and failed/late messages.
4. **In-flight throttling** when the manager reads faster than workers write.
5. **Payload versioning** between manager and workers.
6. **Central reader ceiling:** every input item still passes through the manager.

### Message Volume Grows with Smaller Commit Intervals

In a simple error-free scenario where each chunk carries at most \(c\) items, chunk count is roughly:

\[
N_{\mathrm{chunks}} \approx \left\lceil\frac{N}{c}\right\rceil
\]

For 2 million items:

| Chunk Size | Approx. Chunk Requests | Implications |
| ---: | ---: | --- |
| 100 | 20,000 | Many coordination/messaging round trips |
| 500 | 4,000 | Fewer requests |
| 1,000 | 2,000 | Larger payload per request |
| 5,000 | 400 | Few requests, but payload/retry size may be too large |

Actual message traffic also includes responses, errors, retries, and protocol metadata. **Do not** equate chunk count with total system messages.

If one serialized item is 2 KiB, a 1,000-item chunk has roughly **1.95 MiB** of raw data before metadata and framing overhead. That size can exceed message limits on some infrastructure or cause heavy allocations/GC; measure and verify actual broker limits.

### When Does Remote Chunking Make Sense?

When the manager's reader is fast enough, item payloads are modest over the network, and processing/writing is much heavier than reading. If the manager can read at most 5,000 items/s, adding workers with 30,000 items/s combined capacity will not raise read throughput to 30,000 items/s.

## 8. Remote Partitioning: Per-Partition Coordination Overhead

In **remote partitioning**, the manager creates partitions and sends execution requests to worker JVMs. Each worker reads its own data range using `StepExecution`/`ExecutionContext`. The manager **does not ship every item** through a broker as in remote chunking.

Coordination overhead typically involves:

- Creating/persisting a `StepExecution` for each partition.
- Dispatching requests and receiving/polling results.
- Workers loading metadata, instantiating `@StepScope` beans, and managing transactions/checkpoints.
- Handling slow, failed, or disconnected workers.
- Accessing a shared `JobRepository` per deployment architecture.
- Aligning message versions, context serializers, and step identities.

Data transfer over **the coordination channel** is usually much smaller than in remote chunking since only work descriptors/IDs are sent. However, **total load on the source DB** can be higher because every worker opens connections and runs queries.

### How Local and Remote Partitioning Differ

| Criterion | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Worker execution | Threads inside the same JVM | Separate JVMs/processes |
| Work dispatch | Internal `PartitionHandler` and `TaskExecutor` | Remote `PartitionHandler`/coordination mechanism |
| Network dispatch traffic | Usually none | Requests/responses or protocol metadata |
| Metadata | Worker `StepExecution`s | Worker `StepExecution`s, shared/synchronized across processes |
| Worker failure | Thread/step error; JVM crash affects whole process | Single JVM can die; needs timeouts and recovery |
| Resource scaling | CPU/heap within one host/JVM | Can span multiple hosts |
| Typical overhead | Scheduling, shared pools, metadata | Adds network, worker lifecycle, deployment, and metadata load |

**Common misconception:** remote partitioning **does not** magically speed up a source database. If 12 workers simultaneously query an unindexed table, the DB can saturate and the job may run slower than local partitioning with four threads.

## 9. Work Unit Size: Too Small and Too Large Both Carry a Price

Chunk or partition size determines the ratio between **useful work** and **allocation/coordination overhead**.

Suppose a worker executes repeated slices, each taking \(t_{\mathrm{work}}\) seconds of processing and \(t_{\mathrm{coord}}\) seconds of coordination on the worker's critical path. The overhead fraction in this simple model is:

\[
f_{\mathrm{coord}} =
\frac{t_{\mathrm{coord}}}{t_{\mathrm{work}}+t_{\mathrm{coord}}}
\]

Hypothetical example assuming **0.5 seconds** of coordination overhead per work slice:

| Useful Work / Slice | Coordination / Slice | Overhead Ratio |
| ---: | ---: | ---: |
| 0.1 seconds | 0.5 seconds | 83.3% |
| 1 second | 0.5 seconds | 33.3% |
| 5 seconds | 0.5 seconds | 9.1% |
| 30 seconds | 0.5 seconds | 1.6% |

These numbers are purely illustrative, not default Spring Batch costs. Across multiple workers, operations overlap, so never sum per-slice overheads to compute exact **wall-clock overhead**.

If partitions are too small, the system spends excessive time creating readers, dispatching work, updating `StepExecution`s, and finalizing partitions. If partitions are too large, a slow worker stalls the entire job; rollbacks and restarts become costly, and load balancing suffers.

### Sizing Guidelines

- Each partition's runtime should be large enough to amortize dispatch/initialization overhead.
- Partition count can **exceed worker count** so idle workers pick up remaining slices and smooth out skew.
- Avoid creating so many tiny partitions that metadata/`JobRepository` or the broker becomes a bottleneck.
- Tune chunk size inside workers independently of partition size: a single partition can contain thousands of chunks.
- Account for the maximum acceptable rework time if a partition fails and must rerun.

There is no universal partition-to-worker ratio or partition duration for all jobs. Measure throughput and per-partition execution time variance.

## 10. Load Imbalance and the Slowest Worker

In practice, data is rarely uniform. One partition holds 200,000 tiny orders while another holds 200,000 orders requiring slow tax-service calls; record counts match while runtimes diverge.

For a batch of parallel partitions, completion time stays close to **when the last partition finishes**, not the average duration.

~~~mermaid
flowchart TB
    M[Manager dispatches four partitions] --> A["Worker A: 2 time units"]
    M --> B["Worker B: 3 time units"]
    M --> C["Worker C: 2 time units"]
    M --> D["Worker D: 9 time units"]
    A --> J["Join completes only at time 9"]
    B --> J
    C --> J
    D --> J
~~~

The diagram shows three workers finishing early while one worker holds the whole group until time unit 9 (illustrative units). Simply adding workers cannot fix a single oversized partition that cannot be split further.

### Ways to Mitigate Stragglers

- Split into **moderately more partitions than workers** to enable dynamic load balancing.
- Choose partition keys based on record count or processing cost, not merely uniform ID spans.
- Track read/write counts and durations per partition.
- Isolate tenants or files with abnormal load.
- For workloads with special ordering dependencies, identify which parts cannot run in parallel without breaking ordering/consistency.

Distinguish **workers slowed by heavy data** from **workers slowed by infrastructure** such as CPU throttling, GC, disk, or connection waits. Misdiagnosing the cause can lead to adding more partitions without relieving the real bottleneck.

## 11. `JobRepository` and Connection Pools Are Shared Resources

Multiple workers do more than read/write business data. They also update Spring Batch metadata for state tracking and restarts. In remote partitioning, participating components typically rely on a persistent repository with consistent `StepExecution` access.

### Why Can the Metadata Store Become a Bottleneck?

Each partition and chunk triggers lifecycle-managed metadata/checkpoint updates. As partition counts, worker counts, and commit frequencies climb, total load on `JobRepository` rises too. Costs include:

- Creating and updating `StepExecution` and `ExecutionContext`.
- Metadata connection acquisition, transactions, and I/O.
- Contention when updating status or metadata versions.
- State serialization cost; oversized contexts or complex objects worsen this load.
- Manager time spent aggregating statuses from many workers.

This **does not mean** every single item is written individually to `JobRepository`. Actual frequency depends on chunk size, transactions, reader state, Spring Batch version, and repository settings.

**Rule of thumb:** keep `ExecutionContext` limited to small control parameters and necessary checkpoint state. Never store millions of items inside the context to pass data to workers.

### Calculating Total Connection Pools

Suppose a manager and 6 worker JVMs exist, each worker configured with a max pool of 12 connections and the manager with 8:

\[
6\times12+8=80\ \mathrm{connections}
\]

This is the **combined configured ceiling**, not active open connections at all times. The DB also serves other apps, and components may use separate pools for business DB vs. `JobRepository`. When monitoring, measure active/idle/waiting connections per pool alongside database-wide limits.

If the DB supports lower concurrency, adding workers can raise connection or lock wait times, lower throughput, and increase retries.

## 12. Backpressure: Throttling When Producer Outpaces Consumer

Suppose the manager produces work at **4,000 items/s**, while workers and the target DB sustain only **3,000 items/s**. If an intermediate queue absorbs backlog, the queue grows roughly at:

\[
4\,000-3\,000=1\,000\ \mathrm{items/s}
\]

After one minute, **60,000 items** can be waiting if rates hold steady. In remote chunking, backlogs appear as unprocessed messages/chunks; convert between items and messages when reading queue depth.

If each chunk holds 200 items, the mismatch adds roughly **5 chunks/s** to the backlog under these assumptions. A queue with a 500-chunk capacity fills in about **100 seconds** starting from empty, assuming constant rates and no other drain.

### Backpressure Measures

- Cap the number of concurrently dispatched chunks or partitions (*in-flight work*).
- Bound worker concurrency, thread pools, and DB transactions.
- Use bounded queues with explicit full-queue behavior.
- Throttle the manager/producer when broker lag or write latency crosses thresholds.
- Configure bounded retries with backoff to prevent retry storms.
- Monitor queue age and completion time, not just queue depth.

In a synchronous chunk-oriented step without an unbounded queue, the read/process/write cycle naturally throttles; do not apply broker-backlog assumptions blindly to every step without checking the architecture.

**Little's Law** describes a stable system:

\[
L=\lambda W
\]

where \(L\) is average work items in the system, \(\lambda\) is average completion rate, and \(W\) is average time in the system. If throughput is 200 requests/s and each request averages 0.1 seconds, average in-flight requests are roughly **20**. The formula helps reason about needed concurrency, yet does not guarantee the target can sustain 200 requests/s; under overload, latency can spike rapidly.

## 13. Retries, Restarts, and Idempotency Change Coordination Overhead

A distributed system must account for **a worker finishing work without the manager knowing**.

Example sequence:

1. Manager dispatches partition P3 to a worker.
2. Worker reads data, writes chunks, and commits to the DB.
3. Network drops before completion status/response reaches the manager.
4. Manager or restart mechanism detects an indeterminate work outcome.
5. The slice may require metadata inspection and policy-driven retry.

If the writer is not idempotent, already-committed data can be written twice. Metadata and acks are essential, yet they do not turn a DB transaction and an ack message into a single atomic transaction.

### The Cost of Retries

Retries increase:

- Read/write operations and transactions.
- CPU, network, and broker traffic.
- Resource hold times and contention with other workers.
- Error investigation and reconciliation steps.
- Time to reach a final terminal state.

Benchmarking only **error-free** runs misses this cost. Just a few large partitions needing re-execution can wipe out all speedup gained from extra workers.

### Designing for Safe Recovery

- Use unique business keys or semantically correct upserts where appropriate.
- Pass idempotency keys to external APIs if supported.
- For combined DB and messaging side effects, consider transactional outboxes or proper coordination patterns.
- Lock high-watermarks/snapshots and partition boundaries across restarts.
- Ensure `ItemReader`/`ItemWriter`/`ItemStream` handle checkpoints properly.
- Separate retryable errors from non-retryable ones, with caps and backoff.
- Track `StepExecution` ID, partition name, attempt count, and reconciliation results.

**Key metrics to watch:** retry counts, rollbacks, reprocessed work, recovery duration, and final unique business keys—not merely throughput when a job reports `COMPLETED`.

## 14. How to Measure Coordination Overhead

Do not invent a single vague “coordination time” metric and guess. Measure concrete, verifiable checkpoints:

| Checkpoint / Metric | Question Answered |
| --- | --- |
| **Partition creation duration** | How long does the manager take to lock ranges and generate partitions? |
| **Dispatch latency** | How long from request readiness until a worker picks up the work? |
| **Worker startup latency** | How long does a worker take to load `StepExecution`, create beans, and start reading? |
| **Queue age / broker lag** | How long does work wait due to missing workers or broker congestion? |
| **Chunk duration** | How long does one chunk take across read/process/write/commit? |
| **Read/write throughput** | Is useful work increasing, or only request volume? |
| **`JobRepository` latency** | Do metadata loads/saves/updates slow down under many partitions? |
| **Connection wait / lock wait** | Are workers slowed by shared DB access or computation? |
| **Partition elapsed time** | Are a few stragglers stalling the job at the join point? |
| **Retry/rollback rate** | Are coordination and contention causing extra failures? |
| **End-to-end job time** | Did the entire change actually shorten total completion time? |

### Identifiers for Correlating Events

Logs/traces should include fields like:

~~~text
jobExecutionId=5812
stepExecutionId=6021
partition=orders-2026-11-25-03
worker=worker-jvm-04
dispatchLatencyMs=17
startupLatencyMs=49
chunkSize=500
readCount=125000
writeCount=125000
rollbackCount=0
status=COMPLETED
~~~

These values are examples. Align correlation IDs across manager and workers, avoid logging sensitive data, and control metric label cardinality (do not put unbounded dynamic IDs into metric labels).

### Before-and-After Analysis When Adding Workers

Keep dataset, code, DB/indexes, chunk size, and pool config constant. Scale workers from 2 to 4 and inspect:

- How much did total throughput increase?
- Did dispatch latency or queue age rise?
- How did p95/p99 chunk duration and connection waits change?
- Did the last partition's finish time drop or stay flat?
- Did retries/rollbacks climb?
- Are CPU/RAM/broker and DB resource costs acceptable?

Measuring **total elapsed time** matters most; detailed metrics explain why it changed.

## 15. Benchmarking the Worker Saturation Point

The table below shows **hypothetical numbers** for the same input dataset and business logic, illustrating how rising coordination overhead appears:

| Workers | Write Throughput | p95 Dispatch Latency | DB Connection Wait | Speedup by Throughput |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1,500 items/s | 1 ms | Low | 1.00× |
| 2 | 2,700 items/s | 2 ms | Low | 1.80× |
| 4 | 4,200 items/s | 8 ms | Medium | 2.80× |
| 8 | 4,700 items/s | 35 ms | High | 3.13× |
| 16 | 4,100 items/s | 120 ms | Very high | 2.73× |

**Speedup by throughput** is only meaningful when data shape, volume, and item definitions match. At eight workers, reference efficiency is roughly \(3.13/8\approx39\%\). Scaling from 8 to 16 workers causes throughput to **drop**, while dispatch latency and connection waits climb.

Hypotheses to investigate:

- The DB is near its connection/CPU/lock limit.
- Manager or broker cannot dispatch work any faster.
- Metadata updates have become significant.
- Partitions are too small or stragglers exist.
- Retries/timeouts are generating wasted rework.

Experimental conclusions require granular metrics; a single summary table cannot prove whether the culprit is the DB or the broker. Yet it clearly shows **16 workers deliver no throughput benefit under those assumptions**.

### A Controlled Benchmarking Workflow

1. Lock input data, business keys, and output reconciliation method.
2. Measure a single-worker baseline; optimize queries, indexes, writer, and commit interval first.
3. Scale workers in steps 1 → 2 → 4 → 8 as resources allow.
4. Keep chunk size and partition count sensible, changing **one variable at a time**.
5. Collect application, `JobRepository`, DB, broker, and external-system metrics.
6. Test worker kills mid-chunk, timeouts, and restarts to measure recovery cost.
7. Pick an operating point meeting the SLA with resource headroom, minimal rollbacks, and clean operability.

## 16. Real-World Scenario: 12 Million Orders in 20 Minutes

An enterprise needs to process **12,000,000 orders** within 20 minutes after data cutoff. Minimum average input throughput:

\[
R_{\mathrm{required}} =
\frac{12\,000\,000}{20\times60}
=10\,000\ \mathrm{items/s}
\]

To leave headroom for startup, retries, and aggregation steps, target capacity must exceed this ideal minimum.

### Phase 1 — Measure Source/Destination Limits

Suppose benchmarking yields:

| Component | Measured Capacity |
| --- | ---: |
| Source DB read via multiple ID ranges | 15,000 items/s |
| Business processing per worker JVM | 2,500 items/s |
| Target DB write with initial configuration | 9,000 items/s |
| Target DB after batch-write optimization | 12,500 items/s |

All figures are **hypothetical**, not an actual Spring Batch benchmark. Assuming 1:1 input-to-output, 6 workers provide **15,000 items/s** theoretical processing capacity. While the target DB writes only 9,000 items/s, the model's pipeline ceiling cannot exceed 9,000 items/s; adding workers cannot meet the SLA yet.

### Phase 2 — Optimize Target, Then Pick Remote Partitioning

After optimizing batch writes and queries/indexes, the target reaches 12,500 items/s. The ideal upper bound becomes:

\[
R_{\mathrm{job}}
\leq\min(15\,000,\ 6\times2\,500,\ 12\,500)
=12\,500\ \mathrm{items/s}
\]

Ideal time to process 12 million items:

\[
T_{\mathrm{ideal}}\geq
12\,000\,000/12\,500 = 960\ \mathrm{seconds}
=16\ \mathrm{minutes}
\]

That leaves roughly 4 minutes before the SLA to absorb overhead, load swings, and failures. Splitting into around 120 partitions—averaging 100,000 items/partition—across 6 workers is a reasonable benchmark starting point if data distribution is fairly even.

**Why remote partitioning?** Each worker reads its own ID range, so the manager only sends assignments; this fits when the source supports multiple concurrent readers and one JVM lacks CPU. Still, verify the source tolerates 6 concurrent workers and partitions do not trigger full scans.

### Phase 3 — Measure Coordination Overhead

Suppose useful execution hits near the 16-minute ceiling, while dispatch/startup, stragglers, and contention push actual measured time to **18 minutes**. This is an illustrative assumption; trace that 2-minute gap before blaming coordination alone.

Scaling from 6 to 12 workers while the target DB still caps at 12,500 items/s leaves extra workers merely raising contention. Better levers may be balancing partitions, cutting metadata overhead, or optimizing the target further.

### Phase 4 — Verify Recovery

Kill a worker mid-processing, then restart incomplete partitions. Verify that:

- No business keys are missed or duplicated.
- Partition bounds and high-watermarks remain unchanged.
- `StepExecution` metadata reflects true state.
- Total recovery time is predictable and fits operational SLAs.
- Queues/DB connections stabilize cleanly without triggering a retry storm.

This scenario shows that **coordination overhead is a variable to measure alongside data and CPU limits**. The value of multi-process lies in reliable, accurate completion within deadlines—not maximizing worker count.

## 17. Choosing a Model Based on Acceptable Overhead

| Need / Bottleneck | Model to Consider | Coordination Overhead to Check |
| --- | --- | --- |
| One step with independent chunks, spare JVM capacity, thread-safe components | Multi-threaded step | Shared state, scheduling, connections, checkpoints |
| Separate business branches | Parallel steps | Dependencies, join points, slowest flow |
| Dataset splittable by ID/file/tenant, single JVM has enough CPU | Local partitioning | `Partitioner`, `StepExecution`s, load skew |
| Manager reads fast, process/write is heavy, moderate item payloads | Remote chunking | Serialization, broker, request/reply, queues, idempotency |
| Single JVM lacks CPU/RAM, workers read independent ranges | Remote partitioning | Dispatch, shared metadata, worker lifecycle, DB contention |
| Source or target DB/API is already saturated | Optimize reads/writes before adding workers | Queries/indexes, batching, locks, quotas, pools |

**Practical guidelines:**

- If workers mostly wait on the DB, adding workers rarely helps.
- If the manager/broker struggles dispatching many tiny chunks, increase slice size within payload/retry limits.
- If a tail worker delays the job, rebalancing partitions often beats spawning more processes.
- If rollbacks rise with concurrency, inspect transactions, locks, and idempotency first.
- If `JobRepository` becomes the bottleneck, reduce tiny partitions and evaluate metadata store capacity.
- If the SLA is already met stably, weigh operational cost before adding distributed complexity.

## 18. Common Misconceptions

| Claim | What to Understand |
| --- | --- |
| “Scaling from 4 to 8 workers will double speed.” | Sequential portions, coordination, and shared resources limit speedup. |
| “No network means zero coordination overhead.” | Thread scheduling, locks, transactions, `StepExecution`s, and joins still incur overhead. |
| “Remote partitioning always has less overhead than remote chunking.” | Differences depend on partition count, DB load, broker, metadata, and item size. |
| “More partitions always yield better balance.” | Excessive tiny partitions inflate initialization, dispatch, and metadata overhead. |
| “Equal ID ranges mean equal load.” | Datasets have ID gaps or items with widely varying processing costs. |
| “Long queues prove workers are well utilized.” | Large backlogs may simply mean producer outpaces consumers and latency climbs. |
| “Message acked means written exactly once.” | Ack may not be atomic with DB commit; idempotency is still required. |
| “`TaskExecutor` makes the job multi-process.” | Threads inside one JVM remain single-process. |
| “`JobRepository` never hurts performance since it only tracks state.” | Metadata also uses I/O, connections, and transactions and has a throughput ceiling. |
| “If a worker dies, just rerun the whole partition.” | Checkpoints, stable input, idempotent writers, and external side effects must be handled. |
| “Idle CPU means add more workers.” | Workers may be waiting on DB, network, locks, or rate limits. |
| “Measuring happy-path throughput is enough.” | Recovery time and post-failure correctness are also requirements of scaling. |

## 19. Checklist Before Increasing Worker Count

- [ ] Sequential baseline and bottleneck measured.
- [ ] Separated CPU processing, coordination, DB wait, and queue wait times.
- [ ] Shared components audited for thread safety.
- [ ] Non-overlapping, restart-stable partition/input boundaries defined if splitting data.
- [ ] Chunk/partition sizes large enough to amortize overhead without making rollbacks excessive.
- [ ] Total connection pools and concurrent transactions fit database limits.
- [ ] `JobRepository` handles the `StepExecution` count and checkpoint updates.
- [ ] If distributed, broker, serialization, queue capacity, and timeouts measured/bounded.
- [ ] Backpressure and retry/backoff in place so producers or retries do not overwhelm the target.
- [ ] Metrics tagged by `JobExecution` ID, `StepExecution` ID, partition/chunk, and worker.
- [ ] Slowest partition time measured, not only average duration.
- [ ] Tested worker kills, disconnects, rollbacks, and restarts.
- [ ] Idempotent writer and business-key reconciliation in place.
- [ ] Scaling validated by end-to-end elapsed time, SLA, and resource cost.

## 20. Self-Check Questions

**1. Why can a 16-worker job still run slower than an 8-worker job?**

Because DB connection waits, lock contention, metadata I/O, broker queues, and retries can increase. Once shared resources saturate, extra workers only grow queues and competing transactions.

**2. When remote chunking uses tiny chunks, which coordination costs rise?**

Request/response counts, serialization, broker operations, and chunk tracking all increase. Oversized chunks inflate payloads, memory, and retry cost, so find a balance via benchmarking.

**3. In local partitioning, why are multiple `StepExecution`s created despite running in one JVM?**

Each partition is an independent work slice with its own `ExecutionContext` and state/checkpoint. Concurrent worker threads do not have to equal total partition count.

**4. How do you spot a straggler?**

Record execution time, item counts, and statuses per partition. When most partitions finish while a few keep running long after, those stragglers can govern job duration; distinguish skewed data from slow infrastructure.

**5. When a worker commits successfully and then loses acknowledgment, why can a retry corrupt data?**

If the manager cannot confirm completion, the work unit may be re-executed. A non-idempotent writer can insert duplicates or double-count totals; business keys, checkpoints, and proper recovery policies are needed.

**6. When the source reader serves at most 8,000 items/s, should you triple processing workers?**

Only if processing itself was previously the bottleneck. If the source is already capped at 8,000 items/s, adding processing workers will not raise the pipeline ceiling.

**7. In benchmarks, should you measure average worker time or total elapsed time?**

Both are needed, yet total elapsed time governs the SLA. Averages and p95/p99 per-partition distributions help explain stragglers, contention, and coordination overhead.

**8. When should you increase partition count without increasing worker count?**

When load is skewed and a few large partitions stretch job time, splitting into moderately more slices lets idle workers pick up extra work. Balance this against dispatch and `JobRepository` overhead.

---

**Key takeaway:** Coordination overhead between workers is the price paid for splitting work, dispatching slices, synchronizing state, waiting on the slowest unit, throttling load, and recovering from errors. In Spring Batch, that cost varies with the parallel model, worker count, chunk/partition size, `JobRepository`, broker, and shared read/write capacity. **Adding workers is only worthwhile when total completion time drops and data correctness holds.**
