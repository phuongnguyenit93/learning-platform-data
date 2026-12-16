# Budgeting Time and Memory for Each Stage

A dataflow pipeline can be logically correct and still fail its SLA if a stage holds data too long, lets queues grow without bound, or consumes too much memory. To design and operate a stable pipeline, time and memory must be budgeted per stage rather than setting a single global limit for the whole job.

A time budget specifies how much latency, queue wait, I/O, and processing time each stage is allowed to consume. A memory budget specifies how many queued records, in-flight records, long-lived state, buffers, and transient data a stage may hold. The two budgets are tightly coupled: increasing concurrency or buffers can increase throughput up to a point, but also increases memory footprint and GC time; shrinking buffers too aggressively can trigger backpressure and reduce utilization.

This lesson belongs to the **Performance** chapter of the DATAFLOW_PROGRAMMING module. The focus is on decomposing SLAs across the graph, identifying critical paths and bottlenecks, estimating queues/state/buffers, setting concurrency limits, and verifying budgets with real metrics.

## 1. What Is a Stage Budget?

A stage budget is the maximum share of resources and time allocated to a processing stage. A stage may be a source reader, filter/map, remote enrichment, aggregate, window, shuffle, or sink writer.

A practical budget typically includes:
- **Latency budget:** maximum time for queue wait, processing, I/O, and commit.
- **Throughput target:** records or bytes to process per second.
- **Concurrency limit:** number of tasks, requests, or operations allowed to run concurrently.
- **Buffer budget:** records/bytes allowed to wait in input/output queues.
- **State budget:** memory for aggregates, caches, windows, or keyed state.
- **Transient memory budget:** temporary memory for serialization, batching, sorting, compression, and checkpoints.
- **Headroom:** reserve margin for load fluctuations, skew, GC, and runtime overhead.

Budgets must be attached to a clear unit: per task, per worker, per stage, per job, or cluster-wide. A figure like 128 MB is meaningless without knowing whether it applies to one task or the entire job.

## 2. Starting from the End-to-End SLA

Before allocating budgets, define the pipeline's targets:
- p50/p95/p99 latency or batch processing deadline.
- Average and peak records/second throughput.
- How long a backlog is allowed to persist.
- Expected data growth.
- Availability and recovery objectives.
- CPU, heap, direct memory, disk, and network limits.

For example, an order-event processing service targets a p95 under 450 ms from event receipt to output write. This target must be measured at the same start/end boundaries and across the same request population. If branches run in parallel, end-to-end latency is not the sum of all branch durations; it is typically governed by the slowest branch plus join time.

Do not substitute average SLA for percentiles. A pipeline with a 100 ms average can still have a multi-second p99 due to queueing, hot keys, or retries.

## 3. Decomposing Latency by Stage

A stage's latency should be broken down at least into:

| Component | Meaning | Questions to Measure |
|---|---|---|
| Queue wait | Time a record waits to be processed | Is the queue growing and is the consumer slow? |
| Scheduling wait | Time waiting for a worker/thread/slot | Is the executor or worker pool saturated? |
| Processing time | CPU time executing the operator | Is the processing function heavy or allocating heavily? |
| I/O wait | Time waiting on network, disk, or service | Is an external dependency slow? |
| Exchange/serialization | Time to encode, transfer, and decode | Is there a shuffle or an oversized payload? |
| Commit/flush | Time for the sink to confirm write | Is the sink throttling or are batches too small? |

For a sequential stage, an approximate budget can be written as:

~~~text
stage latency = queue wait
              + scheduling wait
              + processing time
              + I/O/exchange time
              + commit/flush time
~~~

Not every stage has every component. A pure CPU Map may have almost no I/O; a sink mostly waits on commits. Measure the components relevant to each operator.

## 4. Latency of a Graph with Parallel Branches

For independently running branches, wait time at the merge point usually depends on the last branch to complete. If two branches A and B start simultaneously:

~~~text
fan-in latency ~= max(latency(A), latency(B)) + combine latency
~~~

For sequential stages in series, latency is roughly the sum of stage times along that path. For complex graphs, the critical path is the path with the largest total latency through the graph. Do not sum the latencies of all nodes in a graph when there are parallel branches.

~~~mermaid
flowchart TD
    S["Source: 40 ms"] --> V["Validate: 30 ms"]
    V --> C["Customer lookup: 100 ms"]
    V --> P["Product lookup: 140 ms"]
    C --> J["Join: 15 ms"]
    P --> J
    J --> A["Aggregate: 70 ms"]
    A --> K["Sink: 60 ms"]
~~~

In this example, two lookups run in parallel. The path through Product lookup is longer than Customer lookup, so the product lookup dictates wait time at Join. Adding both lookups together would misestimate the graph's latency.

Percentiles of a sum or maximum also do not always equal the sum of individual stage percentiles. Summing stage p95s is a conservative planning heuristic in some cases, but it does not guarantee end-to-end p95 if distributions and latency correlations differ. Ultimately, end-to-end latency must be measured directly.

## 5. Allocating the Latency Budget

To allocate an SLA:
1. Identify the graph's critical path.
2. Assign budgets to each stage on the critical path.
3. Set separate budgets for queueing, I/O, and runtime overhead.
4. Reserve headroom for tail latency and load fluctuations.
5. Set timeouts/deadlines for external dependencies.
6. Check parallel branches and fan-in wait times.
7. Re-measure end-to-end under representative load.

Example allocation for a 450 ms p95 target:

| Component on Critical Path | Reference Budget |
|---|---:|
| Source poll/ingest | 40 ms |
| Validate + normalize | 30 ms |
| Fan-out lookup (slower branch) | 140 ms |
| Join/combine | 15 ms |
| Aggregate | 70 ms |
| Sink write/commit | 60 ms |
| Runtime/network overhead | 40 ms |
| Planned total | 395 ms |
| Remaining headroom | 55 ms |

This is a planning example, not a mathematical percentile guarantee. If source poll regularly exceeds 40 ms or lookup p95 exceeds 140 ms, that stage has exhausted its budget and needs investigation before optimizing other stages.

## 6. Deadlines and Timeouts Must Propagate Across the Pipeline

Each stage should not set independent timeouts while ignoring the overall request deadline. If a request has 80 ms left before its deadline, calling a new dependency with a 500 ms timeout prevents the pipeline from meeting its SLA.

One approach is to propagate the deadline or remaining budget down through stages:
- Establish a deadline at ingress.
- Before each I/O call, compute remaining time.
- Set a timeout no larger than the remaining budget.
- Reserve time for combine and sink commit steps.
- When the deadline expires, cancel cancellable work and record timeout status.

Client timeouts and orchestration timeouts play different roles. Orchestration timeouts ensure requests terminate on time; client timeouts ensure the underlying I/O resources actually stop or get released. Do not assume timing out a CompletableFuture automatically aborts the underlying socket or query.

## 7. Throughput Budget and Bottleneck Stage

A latency budget alone does not ensure the pipeline keeps up with input. Each stage needs a throughput capacity greater than or equal to the data rate it must handle.

For a sequential pipeline that does not change cardinality, maximum throughput is constrained by the lowest-capacity stage. If an operator multiplies or filters records, account for amplification/selectivity:

~~~text
stage input rate = source rate x product of upstream amplification factors
stage utilization = arrival rate / service capacity
~~~

If utilization approaches 100%, queueing delay usually spikes when load fluctuates. Keep headroom to handle bursts and variable service times. Capacity must be measured via benchmarks under production-like workloads, not inferred solely from an ideal CPU calculation.

For a stage with c workers and average processing time s seconds per record, ideal capacity is roughly c/s records/second. This formula ignores I/O, contention, batching, retries, serialization, and skew; use it as an initial estimate, then verify with metrics.

## 8. Queueing and Little's Law

Little's Law relates the number of items in a system, arrival rate, and residence time:

\[L = \lambda W\]

Where:
- L is the average number of items inside the system or queue within the measurement scope.
- λ is the average arrival rate (records/second).
- W is the average time an item stays within that scope (seconds).

For example, a queue receives 20,000 records/second and records wait an average of 0.05 seconds. The average backlog is roughly 1,000 records. If each record occupies 2 KB of retained memory, the queue payload is around 2 MB, excluding queue and object overhead.

Little's Law describes average relationships in a stable system. It does not directly predict peak backlog during bursts or in an unstable system. If arrival rate continuously exceeds service capacity, the queue will keep growing and no finite buffer size will solve the problem long term.

## 9. Per-Stage Buffer Budgets

Buffers absorb short-term speed mismatches between producer and consumer. Too small a buffer can block the producer frequently; too large a buffer holds many objects, increases GC, and increases latency as records wait longer.

Estimating payload memory of a buffer:

~~~text
buffer bytes ~= capacity (records) x average retained bytes per record
~~~

Across multiple partitions/tasks:

~~~text
stage buffer bytes ~= tasks x buffers per task
                  x capacity per buffer
                  x average retained bytes per record
~~~

Distinguish serialized size from retained size. A 1 KB JSON record parsed into multiple Java objects can occupy many KB of heap due to object headers, references, collections, and alignment. Use a heap profiler or measure retained size to estimate.

Bound buffers by both record count and byte size when record sizes vary widely. Limiting only by count may fail to protect memory if a few records are very large.

## 10. Distinguishing Memory Categories in a Pipeline

Do not lump all memory into a single heap figure. A pipeline typically uses:

| Memory Type | Example | Lifecycle |
|---|---|---|
| Input/output buffer | Queues between source and operators | Exists while records wait for downstream |
| In-flight data | Records currently being processed, pending requests | Exists while task/request is incomplete |
| Operator state | Aggregate maps, window state, dedup state | Can persist across many records |
| Cache | Lookup tables, metadata caches | Per TTL/eviction or job lifecycle |
| Transient allocation | Temporary objects, serialization, sort buffers | Short-lived but can create high allocation rate |
| Checkpoint/snapshot | Copies of state or buffers being snapshotted | Spikes during checkpoints |
| Runtime overhead | Queue nodes, task metadata, framework objects | Scales with tasks, partitions, and operators |

Heap memory is only part of the picture. Direct buffers, native memory, thread stacks, client library memory, and container overhead must also be included in the capacity plan. A job with low heap can still be OOM-killed by the container due to direct/native memory.

## 11. State Budgets for Stateful Operators

Aggregates, joins, deduplication, windows, and caches typically retain state longer than a single record's lifetime. State estimation should be based on active key/window counts and the average retained size per entry.

~~~text
state bytes ~= active keys x retained bytes per key
~~~

For windowed aggregation:

~~~text
active state ~= active keys x active windows per key
              x retained bytes per key-window
~~~

For example, with 50,000 active customer keys, each keeping an average of 3 windows and 256 bytes of state per key-window: estimated payload state is about 38.4 MB, excluding map/table overhead, object headers, and checkpoint copies.

State policies must be set:
- TTL or expiration where business logic permits.
- Window retention and allowed lateness.
- Deduplication retention aligned with the idempotency horizon.
- Cache size/eviction policy.
- Maximum keys or maximum state bytes.
- Snapshot/checkpoint overhead.

Do not set an arbitrary TTL just to save memory. If the TTL is shorter than data lateness or retry windows, the pipeline can produce wrong results. State budgets must align with data semantics.

## 12. Memory Amplification from Objects and Serialization

Payload size does not equal retained heap size. As a record is parsed, enriched, and copied through multiple operators, one logical value may exist simultaneously in several representations:
- Original byte array from the network.
- Deserialized object.
- Maps/lists holding fields.
- Enriched object with added metadata.
- Buffers holding references to objects.
- Serialized output batches.

This creates memory amplification. If the same record is held across multiple queues or operator states, memory can grow with the number of copies and retained references.

To reduce amplification:
- Avoid copying the entire payload when only adding a few fields.
- Use compact schema/record representations.
- Keep only needed columns via projection.
- Release references once processing completes.
- Bound queue and batch sizes.
- Measure retained heap, allocation rate, and object counts with a profiler.
- Verify direct/off-heap buffers are released on the right lifecycle.

Do not optimize by reusing mutable objects if stages run concurrently or downstream still holds references. Improper reuse can cause data races and hard-to-diagnose corruption.

## 13. Concurrency Is Also a Memory Variable

Increasing concurrent tasks or requests can boost throughput, but each running operation typically holds inputs, contexts, callbacks, buffers, and temporary state. Therefore concurrency increases memory roughly linearly in many workloads—or faster if each task builds batches or fans out.

~~~text
in-flight memory ~= concurrent operations x average retained bytes per operation
~~~

For example, 200 concurrent enrichment requests, each retaining an average of 96 KB while waiting for responses, consume roughly 18.75 MB of in-flight memory. This excludes connection pools, TLS buffers, response objects, and retry state.

Set concurrency limits at multiple layers:
- Active tasks/partitions per worker.
- Concurrent requests to each dependency.
- Batches currently being built or flushed.
- Records currently being processed in each operator.
- Concurrent checkpoint/snapshot operations.

Concurrency limits should reflect downstream capacity. Increasing requests 10x when the target service has no additional capacity may simply move the queue from the pipeline into the target service and increase timeouts.

## 14. Budgeting Memory from Task to Worker to Job

Allocating across levels helps catch overcommitment:
1. Per operation: memory held for one in-progress request/record.
2. Per task: task input/output buffers, state, and transient memory.
3. Per worker: sum of concurrent task memory plus runtime, thread stacks, and client pools.
4. Per job: total worker memory, coordinator/job manager, and shared resources.
5. Per container/host: heap, direct/native memory, process overhead, and other processes.

~~~mermaid
flowchart TD
    O["Per-operation memory"] --> T["Per-task buffers + state + transient"]
    T --> W["Worker: concurrent tasks + runtime"]
    W --> J["Job: all workers + coordinator"]
    J --> H["Container/host capacity + headroom"]
~~~

If each worker is allowed 2 GB for the job, you cannot allocate the entire 2 GB to operator state. Runtime overhead, thread stacks, network buffers, client pools, checkpoint memory, and headroom must be subtracted before setting stage budgets.

For containers, total memory limits must account for both heap and off-heap memory. Setting max JVM heap equal to the container limit can result in an OOM kill before the JVM reports Java heap space.

## 15. Example Memory Estimation for a Worker

Suppose a worker runs 8 tasks of an order pipeline. Retained record size measured via profiler averages 1.5 KiB. Conservative estimate using binary MiB units:

| Component | Assumption | Estimated Memory |
|---|---|---:|
| Source buffer | 8 tasks × 256 records × 1.5 KiB | 3.00 MiB |
| Transform buffers | 8 tasks × 2 buffers × 128 records × 1.5 KiB | 3.00 MiB |
| Enrichment in-flight | 64 requests × 48 KiB | 3.00 MiB |
| Aggregate state | 30,000 keys × 256 B | 7.32 MiB |
| Sink batch | 8 tasks × 128 records × 1.5 KiB | 1.50 MiB |
| Serialization/checkpoint transient | Initial measured estimate | 4.00 MiB |
| Subtotal |  | 21.82 MiB |
| 30% Headroom |  | 6.55 MiB |
| Planned budget |  | about 28.4 MiB |

This is only an example of memory held directly by the pipeline, not a full JVM/container sizing. In reality, aggregate state has hash table overhead; object sizes vary by JVM; checkpoints can cause larger peaks; and multiple tasks can peak simultaneously. Measure peak retained heap, direct memory, and container RSS under representative load, then adjust.

## 16. Bounded Queues and Backpressure

Finite queues turn overload into a controllable signal. When a queue fills, the producer can block, reduce demand, return an error, drop per policy, or spill to temporary storage. Each option carries different semantics.

Do not use unbounded queues for a pipeline whose arrival rate can exceed its service rate. If the producer outpaces the consumer over time, backlog and memory will grow indefinitely.

With Flow/Reactive Streams, downstream uses request(n) to signal demand. An implementation can propagate demand upstream and cap emitted records. In queue-based runtimes, set capacity limits and define full-queue behavior.

Backpressure does not make workload disappear. It throttles speed or pushes pressure back to the source. If the source cannot slow down, you need durable buffering, admission control, load shedding, or planned capacity scaling.

## 17. Batching: Balancing Throughput, Latency, and Memory

Large batches generally reduce per-record I/O, serialization, and commit costs. However, large batches hold more data, increase batch-accumulation latency, and raise peak memory.

| Batch size | Common Impact | Risk |
|---|---|---|
| Small | Low latency, frequent flushes | High I/O/commit overhead |
| Medium | Balances throughput and latency | Needs tuning per record size |
| Large | Good throughput in suitable workloads | High memory peak, timeout, and retry costs |

Bound batches by record count, total bytes, and wait time. Flush whenever any threshold is reached, such as maxRecords, maxBytes, or maxWait. This prevents small batches from waiting forever at low traffic and oversized batches when record sizes grow.

## 18. Spill-to-Disk and Its Limits

Spilling allows some operators to move temporary data from memory to disk when exceeding thresholds. It is useful for large sorts, hash aggregations, or shuffles, though it is not free.

Spilling can cause:
- Higher disk I/O and latency.
- More serialization/deserialization.
- Disk bandwidth contention with checkpoints or sinks.
- Temporary files requiring cleanup on success/failure.
- Sharp tail latency spikes when disks are slow.

Set clear memory thresholds, disk quotas, and cleanup policies. If spilling happens frequently, examine partition sizes, skew, cardinality, batch sizes, and memory allocation. Raising disk quotas only postpones issues if workload permanently exceeds capacity.

## 19. Garbage Collection and Allocation Rate

Pipelines creating many short-lived objects can spend significant time in GC even when the live set is small. Track:
- Allocation bytes/second.
- GC pause count and duration.
- Old-generation occupancy after GC.
- Promotion rate and humongous allocations if provided by the JVM collector.
- Retained heap per stage/task.
- Direct buffer pools and native memory.

If GC pauses account for a large share of latency, examine object churn, batch copies, boxing, collection growth, and payload parsing. If old-gen grows steadily, state/caches/queues may be holding references too long or leaking memory.

Do not swap collectors or expand heap before measuring. A larger heap can reduce GC frequency but lengthen pauses and mask leaks. Reducing allocations and bounding state usually address root causes better.

## 20. Checkpoints and Peak Memory

Checkpoints can create memory peaks when the runtime snapshots state, copies buffers, or serializes state while the pipeline continues processing data. Peaks do not necessarily coincide with steady-state memory.

When budgeting, measure separately:
- Steady-state heap/direct memory.
- Peak during checkpoint/snapshot.
- Memory during restore/recovery.
- Memory during scale up/down or partition rebalance.
- Temporary buffers during shuffle and sink flush.

Overly frequent checkpoints can increase CPU, I/O, and transient memory. Overly infrequent checkpoints increase recovery time and replay volume. Choose intervals based on recovery objectives, state size, and storage capability.

With off-heap or remote state backends, do not overlook network buffers, native memory, and client-side caches. Logical state byte counts do not equal actual worker footprint.

## 21. Per-Stage Budget Template

For each stage, write a budget line specifying both limits and measurement methods. Example:

| Stage | Input rate | Latency budget | Concurrency | Buffer/state budget | Verification Metric |
|---|---:|---:|---:|---:|---|
| Source | 40,000 rec/s | 40 ms | 8 reader tasks | 256 records/task | source lag, read latency |
| Validate/normalize | 40,000 rec/s | 30 ms | 8 tasks | 128 input + 128 output/task | processing p95, allocation rate |
| Enrichment | 40,000 req/s max | 140 ms critical branch | 64 requests/worker | 48 KB/request | in-flight count, remote latency, timeout |
| Aggregate | by key post-enrichment | 70 ms | 8 tasks | 30,000 keys/worker per example | state bytes, update latency, skew |
| Sink | per output rate | 60 ms | 8 writer tasks | 128 records/batch | commit p95, retry, buffer bytes |

This is an illustrative budget for a specific workload, not a default configuration. If enrichment fans out two requests per record, actual request rate can double the source rate. If a Filter drops 90% of records, downstream rates can be lower. Account for amplification/selectivity across every edge.

Each budget should also list an owner, alert thresholds, and breach actions. For example, if sink commit p95 exceeds 60 ms for 5 minutes, reduce admission rate or inspect quotas before enlarging buffers.

## 22. Java Example: Estimating Buffer and State per Task

The following Java 17 snippet computes a simple upper bound for a stage's input/output buffers, state, and in-flight memory. Record size must be measured retained bytes, not wire JSON size.

~~~java
public record StageMemoryBudget(
        int tasks,
        int inputBufferRecords,
        int outputBufferRecords,
        long retainedBytesPerRecord,
        long stateBytesPerTask,
        long inFlightBytesPerTask
) {
    public long estimateBytes() {
        long bufferedRecords = Math.addExact(
                inputBufferRecords, outputBufferRecords);
        long bufferBytesPerTask = Math.multiplyExact(
                bufferedRecords, retainedBytesPerRecord);
        long perTaskBytes = Math.addExact(
                bufferBytesPerTask,
                Math.addExact(stateBytesPerTask, inFlightBytesPerTask));
        return Math.multiplyExact(tasks, perTaskBytes);
    }

    public static void main(String[] args) {
        StageMemoryBudget budget = new StageMemoryBudget(
                8, 128, 128, 1536, 256 * 1024, 96 * 1024);

        long bytes = budget.estimateBytes();
        double mebibytes = bytes / (1024.0 * 1024.0);
        System.out.printf("Estimated stage memory: %.2f MiB%n", mebibytes);
    }
}
~~~

Save as **StageMemoryBudget.java**, compile with **javac StageMemoryBudget.java**, and run with **java StageMemoryBudget** on Java 17 or higher. The formula assumes all buffers are simultaneously full, so it is conservative; it omits framework overhead, hash table overhead, checkpoint copies, thread stacks, direct/native memory, and headroom.

In production, extend the model with queue counts, batch bytes, percentile retained sizes, and state peaks. If record sizes are skewed, use p95/p99 retained size or group by schema instead of relying solely on averages.

## 23. Benchmarking to Calibrate Budgets

Initial budgets are hypotheses. Measure under representative workloads:
1. Use input snapshots or generators with key and record-size distributions close to production.
2. Measure low-load baseline to learn base service time and allocation.
3. Step up arrival rates to find the point where queues begin growing continuously.
4. Test short bursts to measure peak buffers and recovery capability.
5. Test skew/hot keys to measure task max and state distribution.
6. Test slow dependencies or sink throttling to observe backpressure.
7. Test checkpoints, restarts, and restores to measure peak memory and recovery time.
8. Measure end-to-end p50/p95/p99 alongside per-stage metrics.

Do not benchmark only maximum throughput. A pipeline achieving high throughput for 30 seconds while backlogs grow endlessly is not a stable configuration. Run long enough for state, caches, GC, and queues to reach representative states.

## 24. Alerting on Budget Breaches

Alerts should reflect operationally meaningful limits, not fire on every rising metric.

| Budget | Suggested Alert Condition | Initial Action |
|---|---|---|
| Stage latency | p95 continuously exceeds budget | Identify whether queue, processing, I/O, or commit increased |
| Queue capacity | High occupancy and continuing to rise | Check consumer rate, downstream bottleneck, and admission control |
| Memory | Retained/working set approaches limit | Reduce concurrency/buffers, hunt for state growth or leaks |
| State | Key count/bytes grow beyond forecast | Check TTL, cardinality, hot keys, and window retention |
| GC | Pauses or allocations exceed SLO | Profile allocations and retained references |
| Spill | Spill bytes or spill time spike | Check partition size, skew, and memory allocation |
| Sink | Commit p95 or retries increase | Check quotas, batch sizes, and idempotency |

Alert thresholds must be calibrated to the workload. An 80% queue occupancy for a few seconds might be a normal burst; sustained high occupancy alongside queue growth and rising latency signals a capacity issue.

## 25. Budgeting Checklist

- Does the end-to-end SLA specify p50/p95/p99 and clear measurement points?
- Have the critical path and parallel branches been identified?
- Is per-stage latency split across queue, scheduling, processing, I/O, and commit?
- Do throughput targets account for amplification/selectivity?
- Does the bottleneck stage have enough headroom under peak load?
- Are queues bounded by both record count and byte size?
- Has retained record size been measured instead of using wire size?
- Have buffers, in-flight work, state, caches, and transient allocations been accounted for?
- Is concurrency bounded by dependency and sink capacity?
- Does state have TTL/window retention aligned with semantics?
- Have direct/native memory, thread stacks, and checkpoint peaks been included?
- Is there headroom for skew, bursts, GC, and recovery?
- Do benchmarks measure steady-state, peak, tail latency, and queue stability?
- Are alerts tied to specific budgets and concrete actions?

### Key Takeaways

**Time and memory budgeting turns SLAs into concrete limits for each stage.** Latency must be decomposed along the critical path; throughput is constrained by low-capacity stages; queue and in-flight memory scale with arrival rate, wait time, concurrency, and retained size; state and checkpoints add long-lived and peak footprints. Use finite buffers, concurrency limits, backpressure, and headroom to keep pipelines stable, then calibrate with real benchmarks and metrics.