# Inspecting CPU, I/O, Memory, and Garbage Collection Usage

> **Key takeaway:** Dataflow performance optimization starts by pinpointing which stage limits throughput or freshness. High CPU utilization can indicate genuine computation, or it can come from serialization, compression, or garbage collection. Low CPU does not prove the system is idle: workers may be waiting on networks, connection pools, locks, or downstream services. Free heap space also does not rule out memory pressure because queues, direct buffers, thread stacks, and native memory can push a process or container to its limit. Measure CPU time, wall time, I/O latency, queue wait, allocation rate, live set, GC pauses, and backlogs along a shared timeline before changing configuration.

This lesson belongs to the **Performance** chapter of the **DATAFLOW_PROGRAMMING** module. It places resource measurement inside the dataflow graph: sources reading data, operators transforming it, edges/queues forwarding results, schedulers assigning workers, and sinks writing data. The focus is on distinguishing CPU-bound from I/O-bound stages, locating bottlenecks per stage, understanding heap and native memory, reading GC signals, using Java Flight Recorder and GC logs, and tuning batching, concurrency, queues, and executors from measurements.

## 1. Performance Must Be Measured Across the Whole Graph

A pipeline can suffer low total throughput even when most operators run fast. A single slow stage, constrained sink, or continuously growing queue can degrade freshness across the entire graph.

~~~mermaid
flowchart LR
    S["Source"] --> Q1["Input queue"]
    Q1 --> C["CPU transform"]
    C --> Q2["In-flight / buffer"]
    Q2 --> I["I/O enrichment"]
    I --> Q3["Output queue"]
    Q3 --> K["Sink"]
    C -. "CPU, allocation, GC" .-> M["Runtime metrics"]
    I -. "network, pool wait" .-> M
    K -. "write latency, retry" .-> M
~~~

Each stage should be observed through at least four metric groups:
- **Rate:** items or batches processed per second.
- **Latency:** wait times and processing times.
- **Capacity:** worker counts, queue capacities, connections, and in-flight tasks.
- **Resource:** CPU, memory, GC, network, and disk.

Do not look solely at CPU or total job duration. Identify which stage exhibits growing queues, high service time, frequent retries, or saturated resources.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish CPU time, wall-clock latency, and queue wait.
2. Identify CPU-bound, I/O-bound, lock-bound, and downstream-bound stages.
3. Measure throughput, latency, backlogs, and in-flight work per stage.
4. Estimate memory across heap, queues, buffers, thread stacks, and native allocations.
5. Read allocation rate, live set, GC pauses, and promotion.
6. Use GC unified logging, Java Flight Recorder, and profilers to diagnose root causes.
7. Tune concurrency, batching, queues, and executors to match real capacity.
8. Design benchmarks and load tests to prove improvements.

## 2. Distinguishing CPU Time and Wall-Clock Time

Two measurements are frequently confused:

- **CPU time:** time the CPU actively spends executing code for a thread or process.
- **Wall-clock time:** elapsed time from start to finish of an operation.

For example, an HTTP call takes 200 ms:
- CPU handling request prep and response parsing: 4 ms.
- Waiting on network and remote server: 190 ms.
- Queueing, scheduling, and remainder: 6 ms.

Wall-clock latency is 200 ms, while CPU time is only about 4 ms. Adding CPU workers will not necessarily speed up HTTP calls; inspect networking, the remote service, and connection pools.

Conversely, a transform taking 40 ms CPU time and roughly 40 ms wall time is typically compute-bound if there is little wait time.

### 2.1. Intervals to Separate

An operation breaks down roughly as:

\[
T_{end-to-end} =
T_{queue} + T_{compute} + T_{I/O} + T_{lock} + T_{other}
\]

This is an analytical model, not an exact sum in every system since some activities overlap. For asynchronous pipelines, measure both stage latency and end-to-end latency to see where waiting shifts.

## 3. Identifying CPU-Bound vs. I/O-Bound

| Signal | CPU-Bound | I/O-Bound |
| --- | --- | --- |
| CPU utilization | High and steady | Can be low or fluctuating |
| Thread state | Frequently RUNNABLE | WAITING, TIMED_WAITING, or socket read/write |
| CPU time / wall time | High ratio | Low ratio |
| Adding workers | May not raise throughput past saturation | Can raise throughput up to connection/downstream limits |
| Common bottlenecks | Algorithms, serialization, compression, locks | Network, database, APIs, disk, connection pools |
| Metrics to inspect | CPU per event, hot method profiles | I/O latency, queue wait, pool wait, timeouts |

A single pipeline can contain both stage types. For example, parsing and aggregation consume CPU, while database enrichment is I/O-bound. Separating stages and executors isolates interference between them.

### 3.1. Low CPU Does Not Mean Healthy

Low CPU alongside low throughput can result from:
- Source not supplying enough data.
- Workers waiting on connections or rate limits.
- Queues stalled by backpressure.
- A lock serializing tasks.
- Thread pool lacking available workers.
- Slow sink writes.
- Event time or watermarks held back by another input.

Combine CPU metrics with queue depth, thread states, I/O latency, and input rates.

## 4. CPU Metrics to Monitor

At the process or worker level:
- Per-core and total process CPU utilization.
- Process CPU time.
- RUNNABLE vs. parked thread counts.
- Context switches if provided by the OS.
- CPU throttling in containers/cgroups.
- CPU time by stage or operation.
- Throughput per core.

At the application level:
- CPU milliseconds per event.
- CPU time of hot transforms.
- Serialization/compression time.
- Lock contention and monitor blocked time.
- GC CPU time.
- Retry and reprocessing CPU.

### 4.1. CPU Quotas and Container Throttling

In containers, CPU quotas can be lower than host core counts. A JVM may see many processors while the container receives only a fraction of CPU time. Under throttling:
- Container CPU utilization hits its quota.
- Runnable threads and queues grow.
- Wall-clock latency rises with unchanged code.
- Adding workers can worsen contention.

Read CPU quota/throttling from container runtime or monitoring telemetry. Treat Runtime.availableProcessors() as a hint about processors visible to the JVM, and verify against actual deployment and JDK limits.

## 5. Measuring Per-Stage Processing Time

Measure durations with System.nanoTime(), as it is monotonic and unaffected by system wall-clock adjustments.

~~~java
long started = System.nanoTime();

Result result = transform(input);

long elapsedNanos = System.nanoTime() - started;
long elapsedMillis =
    TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

PROCESS_TIME_MS.update(elapsedMillis);
output.output(result);
~~~

In a Beam DoFn, Metrics counters and distributions can record counts and processing-time distributions. Name metrics after fixed stages; never create separate metrics per record or key.

Examples:
- Counter: processed, failed, retried.
- Distribution: process_time_ms, payload_bytes.
- Gauge or snapshot metric: in-flight, queue depth if the integration supports proper semantics.

Avoid timing ultra-tiny operations when instrumentation overhead outweighs its benefit. Start at meaningful boundaries: batch reads, transforms, external calls, aggregates, and sink writes.

### 5.1. Measuring Queue Wait Separately from Service Time

Measuring only inside the transform function misses how long items waited before executing.

Capture:
- Enqueue timestamp.
- Dequeue/start timestamp.
- Completion timestamp.

Then:
- Queue wait = start - enqueue.
- Service time = completion - start.
- End-to-end = completion - arrival.

Rising queue wait with stable service time typically signals insufficient capacity or overly fast upstream emission.

## 6. Throughput, Latency, and Little's Law

Throughput is items completed per unit time. Latency is the time an item takes to traverse the system. Read both together.

Little's Law:

\[
L = \lambda \times W
\]

Where:
- L is average items in the system.
- lambda is average throughput.
- W is average time in the system.

For example, at 2,000 events/s throughput and 0.25 s average end-to-end time, roughly 500 events are in-flight on average.

This formula applies to stable systems over appropriate measurement windows. If backlogs grow continuously, steady-state assumptions fail; measure arrival rate, completion rate, and backlog growth slope instead.

### 6.1. Backlogs Are an Early Signal

If arrival rate exceeds completion rate over time:
- Queues grow.
- Event age rises.
- Memory retains more payloads.
- Timeouts and retries can climb.
- Eventually the system may reject or exhaust resources.

Do not use unbounded queues to hide throughput gaps. Use bounded queues, admission control, and backpressure.

## 7. I/O: Separating Network, Pool Wait, and Remote Service Time

A database or HTTP call can be slow for several reasons:
1. Waiting to acquire a connection.
2. DNS/TLS or connection establishment.
3. Network round trip.
4. Remote service processing.
5. Response transmission.
6. Deserialization/parsing.
7. Retries or backoff.

Logging only total request duration obscures which piece dominates.

Measure:
- Connection pool acquire latency.
- Connection pool active/idle/pending counts.
- DNS/TLS/connect latency where exposed.
- Request duration and response sizes.
- Timeouts, retries, and status codes.
- Network bytes and errors.
- Remote service quotas/rate limits.
- Queue wait before the I/O stage.

### 7.1. Connection Pools Are Capacity Limits

If 500 virtual threads share a 30-connection database pool, most tasks wait for connections. Adding threads does not increase concurrent queries to the database.

Set concurrency to match downstream capacity and monitor pool wait. If increasing pool size, verify the database can handle extra connections without spiking latency and lock contention.

## 8. Measuring I/O and Inspecting Blocking

In Java, you can use:
- JFR socket read/write events.
- Thread dumps to locate waiting threads.
- HTTP/database client metrics.
- OS network/disk metrics.
- Connection pool metrics.
- Trace spans for external dependencies.

Do not infer I/O wait solely from low CPU. Threads may be waiting on locks, semaphores, queues, or schedulers.

### 8.1. Blocking Inside Dataflows

An asynchronous processing stage calling a blocking API can hold workers longer than intended. Consequences:
- Executor workers stay tied up.
- Waiting queues grow.
- Backpressure propagates upstream.
- Tail latency rises.
- Cancellation responds sluggishly if clients lack support.

Isolate blocking I/O from CPU executors when needed. Even when using virtual threads for blocking I/O, still bound concurrent calls to databases/APIs and measure downstream capacity.

## 9. JVM Memory Comprises Multiple Regions

Heap is only part of process memory.

| Region | Contents | Signals to Watch |
| --- | --- | --- |
| Heap | Java objects | Used/committed, live set, allocations |
| Metaspace | Class metadata | Used/committed, class loading |
| Thread stacks | Per-thread stacks | Thread count and native memory |
| Direct buffers | Off-heap buffers | Direct memory usage |
| Code cache | JIT-compiled code | Code cache usage |
| Native/JNI | Native libraries, allocators | RSS and native memory tracking |
| Runtime/GC structures | Internal JVM structures | Native memory and GC metrics |

Process RSS or container memory can run high even with low used heap. Inspect direct buffers, thread stacks, metaspace, native allocations, memory-mapped files, and container limits.

### 9.1. Heap Used, Committed, and Max

- **Used:** heap space currently holding objects.
- **Committed:** heap space currently reserved from the OS for JVM use.
- **Max:** maximum configured or JVM-determined heap limit.

A drop in used heap after GC does not mean RSS drops proportionally; the JVM may retain committed memory for reuse.

Never set Xmx equal to the entire container memory limit. Leave room for metaspace, stacks, direct buffers, native libraries, code cache, and OS overhead.

## 10. Sources of Memory Growth in Dataflows

Common sources:
- Large or unbounded queues.
- Many in-flight tasks retaining payloads.
- Overly large batches.
- Fan-out creating multiple copies or references.
- GroupByKey/aggregations buffering many values.
- Long windows and allowed lateness retaining state.
- Caches lacking TTLs or bounds.
- Retries holding stale requests/responses.
- Accumulating trace/log buffers.
- Direct buffers and serialization buffers.
- Too many threads, each holding a stack.

### 10.1. Estimating Queue Memory

Simple estimate:

\[
QueueMemory \approx QueueCapacity \times AverageRetainedBytesPerItem
\]

With 20,000 queued items each retaining an 8 KB object graph on average, retained memory nears 160 MB—excluding queue, wrapper, reference, and shared-object overhead.

Use retained sizes and heap dumps for real measurements. Shallow size of a single object underestimates the full object graph held by a queue.

### 10.2. In-Flight Work Also Holds Memory

If 5,000 tasks await I/O while each holds a request, context, future, and response buffer, total memory can be large even without an obvious large queue.

Limit in-flight work before submitting tasks; semaphores capping resources inside a task do not necessarily limit how many tasks have already been created.

## 11. Allocation Rate and Live Set

Two critical metrics:
- **Allocation rate:** bytes/objects allocated per second.
- **Live set:** reachable objects surviving GC that must remain resident.

High allocation rate does not automatically indicate a leak. Applications can create many temporary objects and reclaim them rapidly. However, high allocation runs GC more often and consumes extra CPU.

A rising live set over time under steady workloads can indicate:
- Unbounded caches.
- Growing queues/backlogs.
- Uncleaned state.
- Listeners/subscribers retaining references.
- ThreadLocals holding objects.
- Accumulating collections.
- Retries or futures capturing closures and payloads.

### 11.1. Distinguishing Allocation Churn from Memory Leaks

| Signal | Allocation Churn | Retained Memory / Leak |
| --- | --- | --- |
| Allocation rate | High | Can be high or normal |
| Heap after full/major GC | Often stable | Tends to climb |
| Live set | Stable | Grows over time |
| GC frequency | Can be high | Can spike as heap nears full |
| Cause | Excessive temporary objects | Objects unexpectedly remain reachable |

Compare heap across equivalent post-GC points; do not diagnose leaks solely from pre-GC used heap.

## 12. What Does Garbage Collection Do?

GC reclaims unreachable objects. It consumes CPU and can introduce pauses depending on collector, heap, and workload.

Key concepts:
- Allocation: creating objects.
- Young generation: region typically holding newly allocated objects in generational collectors.
- Promotion: long-lived objects moving into longer-lived regions/spaces.
- Old generation: region holding long-lived objects.
- Pause: interval where application execution stops or pauses during certain GC phases.
- Concurrent phase: collector executes alongside the application, still consuming CPU.

Not all collectors share identical generational layouts or pause behaviors. Understand your actual collector before interpreting metrics.

### 12.1. GC Pauses and Tail Latency

Even a brief pause coinciding with heavy load can spike p99 latency. Concurrent GC reduces some pauses while consuming CPU and memory bandwidth during application execution.

Monitor:
- Pause duration p50/p95/p99/max.
- GC counts and durations.
- Allocation rate.
- Promotion rate.
- Pre/post-GC heap occupancy.
- Concurrent cycle duration.
- Humongous allocations when using G1.
- Safepoint durations.
- Application throughput during GC.

## 13. Reading GC Unified Logging

On modern JDKs, enable unified logging:

~~~text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Logs reveal:
- When GC runs.
- Which phases the collector executes.
- How long pauses last.
- Heap sizes before/after collections.
- Allocation pressure and promotions.
- Non-GC safepoints.

Do not inspect only total GC counts. Frequent short young GCs can be normal; prolonged major/full GCs paired with a high live set warrant deeper investigation.

### 13.1. Do Not Swap Collectors Before Reading Logs

Swapping collectors or growing heap can mask symptoms briefly without fixing growing queues, allocation churn, or cache leaks.

Before changing settings:
1. Save a baseline.
2. Record collector and JDK version.
3. Inspect pause and allocation patterns.
4. Check live set.
5. Benchmark on the same workload.
6. Compare throughput, p99, CPU, and memory.

## 14. Java Flight Recorder for Root Cause Analysis

Java Flight Recorder (JFR) captures runtime events including CPU sampling, allocations, locks, thread parks, socket I/O, and GC. It helps pinpoint resource-heavy code paths.

Start a recording with jcmd:

~~~text
jcmd <pid> JFR.start name=DataflowProfile settings=profile duration=5m filename=dataflow-profile.jfr
~~~

Once finished, open the file in Java Mission Control or a compatible JFR analysis tool.

Event groups to inspect:
- Execution samples / hot methods.
- Object allocations and allocation stack traces.
- Garbage collection and heap summaries.
- Java monitor blocked events.
- Thread park/sleep events.
- Socket reads/writes.
- File reads/writes.
- Exception and error events.
- Thread counts and CPU load.

JFR profile settings are a starting point, not a guarantee of capturing every event. Tune event sets and durations to avoid excessive overhead or huge files.

### 14.1. JFR and Async-Profiler

JFR integrates into the JVM and offers broad runtime visibility. Async-profiler complements it with CPU, allocation, lock, or native flame graphs depending on flags.

Use profilers to answer concrete questions:
- Which methods consume CPU?
- Which code paths allocate the most objects?
- Where do threads block?
- Which locks cause contention?
- Is time spent in native libraries or Java?

Do not run heavy continuous profiling across everything without an overhead budget.

## 15. Heap Dumps and Native Memory

When live set climbs, heap dumps locate objects holding references. Example command:

~~~text
jcmd <pid> GC.heap_dump heap.hprof
~~~

Heap dumps can contain payloads, tokens, personal data, and business contents. Store them with restricted access, encrypt them, never attach them to public tickets/logs, and delete them per retention policies.

If heap is small while process RSS is high, inspect Native Memory Tracking (if enabled on the JVM), direct buffers, thread stacks, JNI, and memory-mapped regions.

You can run:
~~~text
jcmd <pid> VM.native_memory summary
~~~

Native Memory Tracking must be enabled at JVM startup with appropriate flags; not every native allocation is tracked completely.

## 16. Tuning Concurrency and Worker Counts

Adding workers raises throughput up to a point. Beyond that, it can:
- Increase context switching.
- Increase lock contention.
- Increase task and queue memory.
- Open more downstream connections.
- Trigger GC more frequently.
- Increase CPU throttling.

For CPU-bound stages, start near effective CPU core count and benchmark. For I/O-bound stages, concurrency can exceed cores, bounded by connection pools, API quotas, memory, and latency.

### 16.1. Estimating CPU Capacity

A simple upper bound:

\[
Throughput_{CPU} \leq \frac{N_{effectiveCPU}}{CPUSecondsPerEvent}
\]

With 8 effective CPU cores and 0.004 CPU-seconds per event, the theoretical upper bound is near 2,000 events/s before overhead, contention, GC, and OS CPU usage.

Formulas estimate; they do not replace benchmarks. If real throughput falls far below the bound, profile hot paths and inspect queues/I/O/locks.

### 16.2. Sizing Concurrency to Downstream

I/O stage concurrency should consider:
- Max connections.
- API rate limits.
- Remote service capacity.
- Request timeouts and retries.
- Payload memory.
- In-flight task budgets.

Do not raise concurrency to mask high service time if the remote system is already saturated.

## 17. Batch Size and Serialization

Large batches can:
- Reduce per-item overhead.
- Improve network and storage efficiency.
- Raise peak memory.
- Increase wait latency to fill batches.
- Make retries costlier.
- Create GC pressure from large buffers.

Small batches lower latency and memory at the expense of more syscalls, network requests, and scheduling overhead.

Measure:
- Batch size distribution.
- Bytes per batch.
- Serialization/deserialization time.
- Compression CPU.
- Request counts.
- Retry costs.
- End-to-end latency.

Choose batches for both throughput and latency SLOs. Do not maximize throughput if freshness matters more.

## 18. Queues, Backpressure, and Memory Safety

Queues buffer unprocessed work. Unbounded queues let memory grow whenever producers outpace consumers.

A safe design needs:
- Finite capacity.
- Admission control before spawning excessive tasks.
- Backpressure or rejection policies.
- Timeouts/deadlines.
- Drop policies only when semantics allow.
- Queue depth and oldest item age metrics.
- Cleanup on cancellation/shutdown.

~~~mermaid
flowchart TD
    P["Producer"] --> A["Admission control"]
    A --> Q["Bounded queue"]
    Q --> W["Workers"]
    W --> D["Downstream"]
    Q -. "Full" .-> R["Wait / reject / persist"]
    W -. "Slow" .-> A
~~~

Do not move backlogs into another unbounded layer. For example, placing a bounded queue before an executor yet submitting onward to unbounded virtual threads can still create massive pending tasks.

## 19. Direct Memory, Buffers, and Native Allocations

Networking libraries, NIO, and serialization frameworks can use off-heap direct ByteBuffers. Thus heap graphs can look flat while RSS grows.

Monitor:
- Direct buffer counts and capacities.
- Native memory summaries.
- Thread counts and stacks.
- Metaspace and class loading.
- Memory-mapped files.
- Container RSS and memory limits.
- Native library allocations.

If pooling direct buffers, verify lifecycles and releases. Never hold ByteBuffers or native resources longer than necessary. For JNI, enforce clear ownership and freeing.

## 20. Tuning Garbage Collection by Symptom

Investigation directions:
- High allocation rate: cut temporary objects, boxing, copies, and intermediate buffers.
- High live set: locate retained references, queues, caches, and state.
- Long pauses: inspect heap occupancy, allocation bursts, collector, and object graphs.
- High promotion: inspect long-lived objects in queues/caches or batches.
- G1 humongous allocations: inspect oversized objects/arrays and buffer sizes.
- High GC CPU with short pauses: concurrent collectors may be burning CPU.
- Repeated full GCs: inspect heap pressure, fragmentation, or collector-specific allocation patterns.

Never apply the same GC flags blindly to every application. Change one setting at a time and compare via repeatable benchmarks.

## 21. A Repeatable Profiling Workflow

1. Record JDK, runner, collector, heap limits, and container quotas.
2. Select a representative workload with fixed data and concurrency.
3. Measure baseline without changing configuration.
4. Collect per-stage and end-to-end metrics.
5. Enable GC logs over the same measurement interval.
6. Capture JFR recordings while symptoms occur.
7. Identify hot methods, wait points, allocation sources, or queues.
8. Formulate one testable hypothesis.
9. Change a single factor.
10. Re-run the exact same workload and warm-up.
11. Compare throughput, p95/p99, CPU, memory, GC, and backlogs.
12. Keep changes only when reproducible and semantically valid.

Changing heap, worker count, batch size, and collector together obscures which change drove the outcome.

## 22. Benchmarks and Load Tests

### 22.1. Microbenchmarks with JMH

JMH suits measuring small code units like parsers, serializers, or transform algorithms. It manages warm-ups, forks, and measurement iterations.

Never extrapolate end-to-end distributed pipeline throughput from microbenchmarks. Networks, queues, runners, sinks, and checkpoints are not fully modeled.

### 22.2. Full-Graph Load Tests

Load tests should cover:
- Explicit input rates and bursts.
- Representative datasets and key distributions.
- Production-like payload sizes.
- Realistic source and sink capacities.
- Warm-up and steady-state durations.
- Failures/retries and downstream slowdowns.
- Queue, backlog, event age, and resource monitoring.
- Recovery verification after load subsides.

Measure both achieved throughput and p50/p95/p99 latency. Higher throughput accompanied by SLO-violating p99 is not necessarily a win.

## 23. Example: Reading CPU and Memory per Stage

Illustrative DoFn measuring processing duration and estimated input bytes:

~~~java
public class MeasureStageFn extends DoFn<OrderEvent, OrderEvent> {
    private static final Counter PROCESSED =
        Metrics.counter("orders", "processed");

    private static final Distribution PROCESS_TIME_MS =
        Metrics.distribution("orders", "stage_process_time_ms");

    private static final Distribution INPUT_BYTES =
        Metrics.distribution("orders", "estimated_input_bytes");

    @ProcessElement
    public void process(
        @Element OrderEvent event,
        OutputReceiver<OrderEvent> output
    ) {
        long started = System.nanoTime();

        OrderEvent normalized = normalize(event);

        long elapsedNanos = System.nanoTime() - started;
        PROCESS_TIME_MS.update(
            TimeUnit.NANOSECONDS.toMillis(elapsedNanos)
        );

        INPUT_BYTES.update(estimateEncodedSize(event));
        PROCESSED.inc();

        output.output(normalized);
    }
}
~~~

This instrumentation is illustrative:
- Process time excludes queue wait prior to DoFn execution.
- Estimated input bytes must be defined consistently; avoid serializing whole objects just to measure size per event.
- Metric dimensions must keep low cardinality.
- Runners export metrics differently.

To measure allocation rates or GC pauses, use JVM/runtime metrics and JFR rather than approximating with a counter inside a DoFn.

## 24. Diagnosing by Symptom

| Symptom | First Check | Actions to Try |
| --- | --- | --- |
| High CPU, low throughput | JFR hot methods, CPU throttling, locks | Optimize hot paths, reduce contention |
| Low CPU, high latency | I/O, pool wait, queue wait, thread states | Add capacity at right boundary or fix dependency |
| Rising post-GC heap | Heap dump, retained objects, queues/caches/state | Bound retention and fix reference leaks |
| High RSS, low heap | Direct memory, stacks, metaspace, native | Check native allocations and buffer lifecycles |
| Rising GC pauses | GC logs, allocation bursts, live set | Cut allocations or tune heap/collector after measuring |
| Growing backlog | Arrival vs. completion rate, sink capacity | Backpressure, bounded queues, scale right stage |
| High p99 with stable p50 | Tail events, locks, retries, GC pauses | JFR/sampled traces, cut tail bottlenecks |
| Rising connection wait | Pool pending/active, DB capacity | Tune concurrency or optimize queries |
| Rising CPU throttling | Container quotas and runnable threads | Adjust quotas or worker concurrency |

This table is only a starting point. One symptom can have multiple causes; corroborate with at least two independent signals before making big changes.

## 25. Common Mistakes

### 25.1. Looking Only at CPU Utilization

Low CPU can stem from I/O waits, locks, queues, or source starvation. High CPU can be GC or serialization rather than business computation.

### 25.2. Adding Workers When the Sink Is Saturated

Adding workers increases queued requests and downstream pressure. Measure connection pools and sink latency first.

### 25.3. Growing Heap to Cure Unbounded Queues

Larger heaps merely delay OOMs if arrival rate exceeds completion rate. Cap queues and in-flight work.

### 25.4. Swapping GC Collectors by Generic Advice

The right collector depends on heap size, latency SLOs, CPU quotas, allocation patterns, and JDK. Measure before switching.

### 25.5. Measuring Duration While Skipping Queue Wait

Stage service time can look healthy while items wait ages before running. Measure both queue wait and end-to-end latency.

### 25.6. Judging Process Memory by Used Heap

Direct buffers, thread stacks, and native allocations live off-heap. Monitor RSS and native memory.

### 25.7. Benchmarking with Unrepresentative Workloads

Tiny payloads, few keys, or mock sinks hide production bottlenecks. Use realistic data and load distributions.

## 26. Dataflow Performance Optimization Process

1. **Define SLOs:** throughput, p95/p99, freshness, and memory limits.
2. **Map the graph:** sources, transforms, queues, external calls, and sinks.
3. **Instrument per stage:** rates, queue wait, service time, and errors.
4. **Classify bottleneck:** CPU, I/O, lock, memory, GC, or downstream.
5. **Measure baseline:** fixed workload, runner, JDK, and resources.
6. **Profile:** JFR, GC logs, thread dumps, or heap dumps as appropriate.
7. **Estimate capacity:** CPU/event, connections, queues, and retained bytes.
8. **Set bounds:** in-flight, queues, batches, pools, and rate limits.
9. **Change one factor:** algorithm, executor, batch, or GC settings.
10. **Re-run load tests:** steady-state, bursts, failures, and recovery.
11. **Verify semantics:** ordering, duplicates, timeouts, backpressure, and late data.
12. **Document results:** before/after metrics, settings, and new limits.

## 27. Practice Exercise: Investigating a Slow Pipeline and Rising GC

A pipeline processes 12,000 events/s:
- Worker CPU utilization is around 85%.
- p99 latency climbs from 120 ms to 900 ms.
- Post-GC heap rises steadily across cycles.
- Young GC runs more frequently.
- Database pool has 40 connections, with 35 active.
- The pre-sink queue is growing.
- Input rate remains steady.

Answer:

1. Does 85% CPU prove CPU transforms are the bottleneck?
2. How could a near-capacity database pool affect queues?
3. Why must rising post-GC heap be investigated?
4. How do you distinguish allocation churn from retained memory?
5. Which JFR events locate hot methods, allocations, and thread waits?
6. Which fields in GC logs should be inspected?
7. How could adding workers worsen the situation?
8. How should queue wait and sink service time be measured?
9. When are heap dumps or native memory summaries needed?
10. Which change should be tried first and which metrics prove effectiveness?

<details>
<summary>Suggested Solution</summary>

85% CPU shows workers are busy, not that business CPU transforms are the primary cause; inspect CPU profiles and GC CPU. A database pool at 35/40 active connections alongside a growing sink queue and steady input points toward downstream nearing saturation. Workers continuing to process generate more queued outputs, retaining payloads and raising heap.

Compare allocation rate against post-GC live set. High allocations with stable live set suggest churn. A steadily growing live set calls for a heap dump to find retained objects, queues, caches, or state. JFR reveals execution samples, allocation stacks, socket I/O, thread parks, and locks. GC logs reveal pauses, pre/post-collection heap, promotions, and collector phases.

Adding workers can flood the database with more requests, raising connection waits, retries, and queues. First measure queue wait, sink write latency, pool pending counts, and retries; then inspect queries/transactions, in-flight limits, and backpressure. Test one reversible change, such as capping DB concurrency or optimizing queries. Accept only when queues drop, p99 recovers, throughput meets SLOs, and post-GC heap stabilizes across cycles.

</details>

### Self-Check Questions

1. **How does CPU time differ from wall time?** CPU time measures thread execution on CPU; wall time includes wait times too.
2. **What does low CPU with high latency suggest?** I/O, queueing, locks, pool waits, or source starvation.
3. **Why measure queue wait?** To see how long items wait before a stage begins processing.
4. **What does Little's Law describe?** Average items in a system equal throughput multiplied by average time in the system.
5. **Does used heap equal process RSS?** No; native memory, stacks, and direct buffers reside outside the heap.
6. **Is a high allocation rate always a leak?** No; inspect post-GC live set.
7. **How do long GC pauses affect pipelines?** They spike tail latency and cut useful processing time.
8. **What does JFR help investigate?** CPU, allocations, locks, thread waits, I/O, and GC.
9. **Why are unbounded queues dangerous?** Growing backlogs retain objects and can exhaust memory.
10. **Why shouldn't you immediately add workers?** Downstream may already be saturated, so extra concurrency only swells queues.
11. **When is a heap dump needed?** When finding retained objects and reference chains driving memory growth.
12. **What does a good benchmark need?** Representative workloads, repeatable baselines, and tracking throughput, latency, and resources together.

## 28. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **CPU time** | Time a thread/process actively runs on CPU |
| **Wall-clock time** | Elapsed time from start to completion |
| **Queue wait** | Time an item waits before processing begins |
| **Throughput** | Items completed per unit of time |
| **Latency** | End-to-end or per-stage processing time |
| **I/O-bound** | Workload mostly waiting on networks, disks, or dependencies |
| **CPU-bound** | Workload mostly consuming CPU |
| **Heap** | Memory region storing Java objects |
| **RSS** | Resident Set Size of the process in RAM |
| **Direct buffer** | Off-heap buffer, commonly used for I/O |
| **Allocation rate** | Objects/memory allocated per second |
| **Live set** | Objects remaining reachable after GC |
| **GC pause** | Duration where application execution is paused or restricted during GC phases |
| **Promotion** | Long-lived objects moving into longer-managed regions |
| **JFR** | Java Flight Recorder, runtime event recording tool |
| **Backpressure** | Throttling upstream according to downstream capacity |
| **Little's Law** | Relationship among item count, throughput, and time in system |
| **CPU throttling** | Container CPU time restricted by quota |

## 29. Conclusion

Measuring dataflow performance requires a full-graph view separating CPU time, wall-clock latency, queue wait, I/O service time, and downstream capacity. High CPU does not automatically mean business computation; stable heap does not guarantee safe process memory; frequent GC does not always mean a leak. Combine per-stage metrics with queues, sources/sinks, thread states, allocations, live sets, and GC pauses.

Use GC unified logging and JFR to gather evidence, heap dumps or native memory tools when warranted, and vary one factor at a time in repeatable benchmarks. Bound queues, in-flight work, batches, and connections to real capacity. Keep optimizations only when throughput, p95/p99, freshness, memory, and semantics all satisfy requirements.