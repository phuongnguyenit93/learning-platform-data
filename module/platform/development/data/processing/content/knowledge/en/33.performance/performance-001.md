# Measuring End-to-End Latency and Per-Stage Duration

## 1. Why measure both end-to-end and per-stage?

In the **DATA_PROCESSING** module, a pipeline may read data from files, databases, or brokers; normalize, filter, transform, group, join, and aggregate using Java Collections, the Stream API, or a distributed processing system. A pipeline that returns correct results yet is too slow can still violate data-serving commitments. Conversely, looking only at total execution time does not reveal which step is slow so you know what to optimize.

For example, the same batch may take 12 seconds: the `join` step might account for 9 seconds due to a missing index, or waiting for data from another source alone might take 9 seconds. The fixes are completely different. With streaming, a record might take 5 ms to transform yet wait 4 seconds in a queue due to backpressure. Measuring only the transformation function's runtime hides the delay that data consumers actually experience.

After this lesson, learners will be able to define measurement boundaries, use the right clock, add instrumentation to individual Java steps, analyze latency distributions, relate latency to throughput and backlog, and verify results across batch, streaming, and distributed flows.

## 2. Defining latency with clear boundaries

### 2.1. Timestamps

Consider an input record and its corresponding output result:

```mermaid
flowchart LR
    A["Event source<br/>t0"] --> B["Broker / input queue<br/>t1"]
    B --> C["Read into pipeline<br/>t2"]
    C --> D["Normalize, filter<br/>t3"]
    D --> E["Transform, join<br/>t4"]
    E --> F["Group, aggregate<br/>t5"]
    F --> G["Output queue / sink<br/>t6"]
    G --> H["Readable result<br/>t7"]
```

Depending on the product, there are at least three important metrics:

| Metric | Recommended boundary | Used to answer |
| --- | --- | --- |
| **Source-to-visible latency** (*source-to-visible*) | `t7 - t0` | How long does it take from when an event is emitted until the result is usable? |
| **Internal processing latency** (*pipeline end-to-end*) | `t6 - t2` or `t7 - t2` | After the pipeline receives work, how long does it take to output/commit the result? |
| **Stage execution time** (*stage service time*) | Actual processing time within a stage | How long do normalization, filtering, joining, aggregating, or writing to the sink take? |
| **Queue wait time** (*queue wait*) | Dequeue time minus enqueue time | How long was a record stuck before a worker picked it up? |
| **Batch completion time** (*job duration*) | Job start until all outputs/commits complete | How long does a data-processing run take? |

**The endpoint must be agreed upon:** a sink send call returning does not necessarily mean the data is durable, committed, or visible to readers. If the SLA requires "queryable data," the measurement endpoint must be tied to that condition. If a record is validly filtered out and produces no output, define a "processed/dropped by policy" outcome instead of forcing a nonexistent `t7` timestamp onto it.

For batch processing, each job has one `job duration`; schedule wait time and per-record latency must be calculated separately if the business cares about them. For streaming, a single event can trigger multiple output updates while a window remains open; decide whether to measure the first update, the final closed-window result, or both.

### 2.2. Units and example

Suppose a record has the following durations:

- Input queue wait: 120 ms.
- Normalization: 15 ms; filtering: 5 ms.
- Join: 80 ms; grouping/aggregation: 30 ms.
- Output queue wait: 50 ms; sink write and acknowledgment: 100 ms.

If the sequence of operations is **sequential with no other intervals**, the total from enqueuing into the input queue until the sink acknowledges is:

```text
120 + 15 + 5 + 80 + 30 + 50 + 100 = 400 ms
```

Meanwhile, the total CPU/wall-clock time of the instrumented processing functions is only `15 + 5 + 80 + 30 = 130 ms`. Optimizing the `filter` function from 5 ms down to 2 ms will not help much if queues and the sink dominate the path.

This example is for **one record on one sequential path**; do not extrapolate these numbers to system-wide percentiles.

## 3. Distinguishing latency, throughput, lag, and data freshness

| Concept | Meaning | Common units |
| --- | --- | --- |
| Latency | Time to complete one processing run/record under the chosen boundary | ms, s |
| Throughput | Volume successfully processed per unit of time | records/s, MB/s |
| Queue depth/backlog | Number of records waiting to be processed at measurement time | records |
| Consumer lag | How far behind the source a consumer is; depending on the system, measured in offsets/records or time | records, s |
| Data freshness/age | Age of data relative to the current time or when the result becomes available | s, minutes |
| Job completion time | Time from batch start to batch end | s, minutes |

High throughput does not guarantee low latency. A batch collecting 100,000 records has good throughput, yet the first record has to wait for the whole batch to finish. Conversely, record-by-record processing reduces waiting but can lower throughput due to I/O overhead.

By **Little's Law**, in a stable system, `L = λ × W`, where `L` is the average number of items in the system, `λ` is the average arrival rate, and `W` is the average time spent in the system. This relationship is useful for spotting queue growth when arrival rate exceeds processing capacity, provided you use consistent boundaries and units; do not apply it to a sudden traffic spike, an unstable system, or by substituting p95/p99 for `W`.

## 4. Choosing the right clock for each measurement type

### 4.1. Measuring elapsed intervals within one JVM: `System.nanoTime()`

In Java, the standard way to measure **elapsed time** of a code block within the same process is:

```java
long start = System.nanoTime();
try {
    doWork();
} finally {
    long elapsedNanos = System.nanoTime() - start;
    // Record the duration even if doWork() throws an exception.
}
```

`System.nanoTime()` provides a monotonic clock source suitable for taking time **differences**; its absolute value is not a calendar time and must not be used to compare timestamps between two different machines or processes. The nanosecond unit is the **display resolution**, not a guarantee of 1 ns accuracy.

Do not use `System.currentTimeMillis()` to benchmark a short processing block because wall-clock time can be adjusted and its resolution is unsuitable. Conversely, to record "when an event occurred," use `Instant.now()` or a timestamp from a well-defined source.

### 4.2. Time across multiple services: `Instant` and clock synchronization

When an event is created on machine A and the result on machine B, the difference between two wall-clock timestamps is reliable only when both machines' clocks are well synchronized. Clock skew, timezones, producer timestamp assignment timing, and network latency can cause event age to appear negative or overly large.

Rules to follow:

1. Carry `eventTime`/source timestamp with the data or trace context if measuring from the source.
2. Record `ingestTime` at the ingress boundary; document who assigns this timestamp.
3. Use a monotonic clock for **in-process** durations.
4. Monitor clock skew when computing source-to-visible across multiple hosts.
5. Do not use `eventTime` as the start of "CPU processing time"; it might represent a historical transaction backfilled days earlier.

In event-time windows, "event age," "late event," and "processing time" are three different things. An event 10 minutes old might be processed in just 3 ms; conversely, a newly emitted event might sit in a queue for 10 seconds.

## 5. Designing a per-stage measurement diagram

A pipeline with normalization, filtering, transformation, joining, grouping, and aggregation should separate:

```mermaid
flowchart LR
    I["Source / read"] --> Q1["Queue wait"]
    Q1 --> N["Normalize"]
    N --> F["Filter"]
    F --> T["Transform"]
    T --> J["Join"]
    J --> A["Group & aggregate"]
    A --> Q2["Output wait"]
    Q2 --> O["Write / commit"]
    O --> V["Visible result"]
```

Each boundary should specify:

- **Stable stage name**: `read`, `normalize`, `filter`, `transform`, `join`, `aggregate`, `sink`, `queue_wait`.
- **Start and end**: before/after which physical operations; whether serialization, network, retries, or blocking I/O are included.
- **Volume**: input/output record counts, bytes, key counts, partitions, batch size, join fan-out row count, dropped records.
- **Outcome**: success, error, timeout, canceled, retry; do not measure only successful runs.
- **Correlation**: `jobId`, `traceId`, or `batchId` to connect timestamps when investigating a specific case.

Do not overlook queues, backpressure, checkpoints, lock contention, and sink commits. For async tasks, callback registration time is tiny while actual work runs longer; place timers **inside the executed work** or use spans with accurate completion times.

## 6. Java 17 example: measuring each step with Collections and the Stream API

The example below simulates a small batch: normalizing orders, filtering out negative amounts, joining customer region data, and summing revenue by region. Each step is **materialized** into a separate collection or map for easy measurement; the entire pipeline is also wrapped by a timer.

Create the illustrative file `LatencyPipelineDemo.java` in a practice project if you want to run it:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.HashMap;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import java.util.stream.Collectors;

public class LatencyPipelineDemo {
    record Order(String id, String customerId, long amountCents) {}
    record Enriched(String id, String region, long amountCents) {}

    // Measures all work inside the Supplier, even when an exception occurs.
    static <T> T timed(
            String stage,
            Supplier<T> work,
            Map<String, Long> stageNanos) {
        long start = System.nanoTime();
        try {
            return work.get();
        } finally {
            long duration = System.nanoTime() - start;
            stageNanos.merge(stage, duration, Long::sum);
        }
    }

    public static void main(String[] args) {
        List<Order> input = List.of(
                new Order("O1", " C1 ", 1500),
                new Order("O2", "C2", 2400),
                new Order("O3", "C1", -100),
                new Order("O4", "C3", 600));

        Map<String, String> customerRegion = Map.of(
                "C1", "NORTH",
                "C2", "SOUTH",
                "C3", "NORTH");

        Map<String, Long> stageNanos = new HashMap<>();
        long pipelineStart = System.nanoTime();

        List<Order> normalized = timed("normalize", () ->
                input.stream()
                    .map(o -> new Order(
                            o.id().strip(),
                            o.customerId().strip(),
                            o.amountCents()))
                    .toList(), stageNanos);

        List<Order> filtered = timed("filter", () ->
                normalized.stream()
                    .filter(o -> o.amountCents() >= 0)
                    .toList(), stageNanos);

        List<Enriched> enriched = timed("join", () ->
                filtered.stream()
                    .map(o -> new Enriched(
                            o.id(),
                            customerRegion.getOrDefault(o.customerId(), "UNKNOWN"),
                            o.amountCents()))
                    .toList(), stageNanos);

        Map<String, Long> totals = timed("aggregate", () ->
                enriched.stream()
                    .collect(Collectors.groupingBy(
                            Enriched::region,
                            TreeMap::new,
                            Collectors.summingLong(Enriched::amountCents))),
                stageNanos);

        long pipelineNanos = System.nanoTime() - pipelineStart;

        System.out.println("Output: " + totals);
        System.out.printf("Pipeline: %.3f ms%n",
                pipelineNanos / 1_000_000.0);
        stageNanos.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .forEach(entry -> System.out.printf("%s: %.3f ms%n",
                        entry.getKey(),
                        entry.getValue() / 1_000_000.0));
    }
}
```

The expected data output is `{NORTH=2100, SOUTH=2400}` (in cents), because the negative order is filtered out. **Exact timings are not fixed**: they depend on the JVM, JIT, CPU, GC, OS, and load. Verify output correctness before analyzing performance; a pipeline that drops records to run faster is not a valid optimization.

### What is measured in the example?

- `normalize`: creates a new list with `strip()` applied to keys.
- `filter`: creates a new list of valid records.
- `join`: performs a `Map` lookup and constructs `Enriched`.
- `aggregate`: groups and sums amounts.
- `pipelineNanos`: from before `normalize` until after `aggregate`; includes method-call overhead, allocation, and timer recording.

The `input` data is already in RAM, so it **does not** include file reading, JDBC/broker connections, queuing, output writing, durable persistence, or result visibility. A realistic E2E benchmark must add the boundaries required by the SLA.

This measures **one duration sample per stage per batch run**, not one sample per record. Because `Stream` executes lazily (*lazy*), timing only `stream.map(...)` without executing a terminal operation measures pipeline construction, not transformation. `toList()` and `collect(...)` in the example force actual execution to happen.

Materializing after each stage aids understanding but allocates extra collections and memory; when optimizing production code, you can fuse transformations into a single stream. In that case, per-stage time should be measured inside element-processing functions or via appropriate tracing/profiling, while weighing overhead and parallelizability.

## 7. Measuring wait time and execution in asynchronous pipelines

For a worker with a queue, **service time** is from when the worker starts processing until it finishes; **queue wait** is from when an item is put into the queue until the worker pulls it out. These two intervals must be measured separately. One approach for an internal queue **within the same JVM**:

```java
record Envelope<T>(T payload, long enqueuedAtNanos) {}

// Producer: capture timestamp before placing into the queue.
Envelope<String> item = new Envelope<>("payload", System.nanoTime());
queue.put(item); // queue is BlockingQueue<Envelope<String>>

// Consumer: once the item is taken.
Envelope<String> next = queue.take();
long queueWaitNanos = System.nanoTime() - next.enqueuedAtNanos();
long processStart = System.nanoTime();
try {
    process(next.payload());
} finally {
    long processNanos = System.nanoTime() - processStart;
    recordQueueWait(queueWaitNanos);
    recordProcessing(processNanos);
}
```

`queue`, `process`, and the `record...` methods represent hypothetical application components; this snippet illustrates where to place timers, not a standalone program. `queue.put` may **block if the queue is full**; that producer blocking time must be measured separately if it falls within E2E. To distinguish "successfully enqueued" from "waiting to enqueue," record the timestamp at actual enqueue completion rather than only right before a potentially blocking call.

Do not send `System.nanoTime()` values over Kafka, a database, or from another process and subtract them to compute duration: two processes do not share a monotonic origin. To measure cross-service queue wait, use wall-clock timestamps from producer/consumer under clock-synchronization assumptions or tracing with skew adjustment.

With `CompletableFuture`, place timers **inside** the callback and record when the future completes:

```java
long registeredAt = System.nanoTime();
CompletableFuture<Result> result = CompletableFuture.supplyAsync(() -> {
    long workStart = System.nanoTime();
    try {
        return performProcessing();
    } finally {
        recordStage(System.nanoTime() - workStart);
    }
}, executor);

result.whenComplete((value, error) ->
        recordAsyncTotal(System.nanoTime() - registeredAt));
```

`Result`, `performProcessing`, `recordStage`, `recordAsyncTotal`, and `executor` represent application APIs. The interval from `registeredAt` to completion includes executor queuing and processing; `workStart` to the end of the supplier execution is the actual service time. In pipelines with retries, also measure wait times between retry attempts.

## 8. Distribution statistics: averages are not enough

Data processing often has a long tail: most records are fast, while a few hit lock contention, disk reads, GC pauses, or slow remote joins. Keep a **histogram or sketch** to observe latency distributions over a defined window.

| Statistic | Meaning | When useful |
| --- | --- | --- |
| Count | Number of valid measurements | Assessing sample reliability and load level. |
| Mean | Total duration / sample count | Resource estimation, computing total processing cost. |
| p50 | About 50% of samples have latency less than or equal to this value | Typical experience. |
| p90/p95 | About 90%/95% of samples fall below the respective threshold | Tracking common slowdowns and SLO targets. |
| p99 | About 99% of samples fall below the threshold | Detecting long tails; sensitive to spikes and sample size. |
| Max | Largest measurement in the window | Investigating outliers; noisy. |
| Error/timeout count | Number of unsuccessful runs | Preventing artificially "good" charts caused by counting only successes. |

For example, out of 100 records, 99 take 10 ms and one takes 2,000 ms. The mean is `(99 × 10 + 2000) / 100 = 29.9 ms`, yet the consumer receiving the slow record waited 2 seconds. Inspect histograms, p95/p99, and timeout counts together.

**Clarify how percentiles are computed:** Given a sorted set of 100 elements in ascending order using the nearest-rank rule, p99 is the 99th element, which is 10 ms in the example; the slowest element only appears in max/p100. Other libraries may interpolate differently. Therefore, always accompany percentiles with sample size and histogram/quantile definitions.

Notes:

- Do not sum per-stage p95 values and treat the sum as E2E p95; different stages can be slow on different records.
- Do not subtract `join` p95 from E2E p95 to infer the p95 of the remaining stages.
- Do not compute p99 from a handful of samples or change histogram configurations without noting it.
- Statistics must distinguish different boundaries such as `enqueue-to-commit` vs `process-only`.
- If only successes are recorded, latency can look artificially lower when slow requests time out or get canceled.

Systems using Prometheus, Micrometer, OpenTelemetry Metrics, HdrHistogram, or equivalents can record histograms for aggregation over time. Choose units and buckets/ranges appropriate for the SLO; use actual library formats and versions when implementing.

## 9. Metric names, labels, and observability overhead

A minimal useful metric set for a pipeline:

| Suggested metric | Type | Bounded-cardinality labels |
| --- | --- | --- |
| `pipeline_e2e_duration_seconds` | Histogram | pipeline, environment, result |
| `pipeline_stage_duration_seconds` | Histogram | pipeline, stage, result |
| `pipeline_queue_wait_seconds` | Histogram | pipeline, queue |
| `pipeline_records_total` | Counter | pipeline, stage, outcome |
| `pipeline_inflight_records` | Gauge | pipeline, stage |
| `pipeline_queue_depth` | Gauge | queue, consumer_group |
| `pipeline_batch_duration_seconds` | Histogram | pipeline, result |
| `pipeline_checkpoint_failures_total` | Counter | pipeline, job |

These are **illustrative names** and should align with your existing metrics system's conventions and units. Combine latency with `input_count`, `output_count`, errors, queue depth, consumer lag, and bytes to see whether a stage is slow due to volume, I/O, or contention.

Do not use `eventId`, `orderId`, `userId`, exact timestamps, or trace IDs as **metric labels** because they cause a massive explosion in time series; place those in logs/traces with retention limits and data-protection policies. `stage` and `outcome` should have finite value sets. When you need detailed analysis of a single event, use traces with correlation IDs and sampling instead of exploding histogram labels.

Recording every item at nanosecond granularity can itself introduce overhead, allocation, and contention; multiple workers updating a shared counter can create a new bottleneck. At high volume, use controlled sampling, efficient histograms, split only stages that add real diagnostic value, and always measure **instrumentation overhead**.

## 10. Spans, traces, and critical path in distributed pipelines

In distributed pipelines, a single result may depend on multiple workers, databases, RPCs, and sinks. Events can be linked via `traceId`/span context, using traces to reveal the actual execution path.

```mermaid
flowchart TB
    P["Trace: ingest → visible result"]
    P --> A["Read event"]
    P --> B["Join lookup"]
    P --> C["Aggregate"]
    P --> D["Sink commit"]
    B --> B1["DB read A"]
    B --> B2["DB read B"]
    C --> C1["Worker partition 1"]
    C --> C2["Worker partition 2"]
```

If two join queries A and B run concurrently, the join stage usually waits for the **slowest** result. If worker partitions 1 and 2 process in parallel, total aggregation completion time is governed by the slowest worker or the final synchronization step. **The sum of all span durations does not equal E2E elapsed time**: nested and parallel spans can overlap.

Therefore:

1. Use parent/child spans following causality; propagate context across thread pools, messages, and RPCs where the framework supports it.
2. Measure **wait** segments, including queues, network, barriers, checkpoints, locks, and retries.
3. Distinguish *inclusive* time (including children) from *exclusive* time (stage-only); avoid double counting.
4. Identify the **critical path**: the chain of waits and work that determines E2E completion time, especially with fan-out/fan-in.
5. Enforce tracing and sampling policies so observability does not slow down the system while still retaining useful error/slow traces.

Across services on different hosts, each span's internal duration can be more accurate than subtracting timestamps between two skewed-clock systems. A trace viewer can help adjust for skew, but exact ordering should not be inferred from unsynchronized wall clocks.

## 11. Setting an actionable latency budget

Suppose the product goal is **95% of events have usable results within at most 800 ms**, measured from when the producer emits the event to when the consumer can read the result. This is a **hypothetical SLO** used to practice designing a budget.

To investigate, break down components along the sequential path of a sample record:

| Component | Observed duration for sample record |
| --- | ---: |
| Input queue | 120 ms |
| Normalize + filter | 30 ms |
| Transform + join | 110 ms |
| Aggregate | 70 ms |
| Output queue | 80 ms |
| Sink and commit | 160 ms |
| Other network/overhead | 60 ms |
| **Sample record E2E** | **630 ms** |

In that sample, 170 ms remains under the 800 ms threshold. However, **630 ms is not the p95**, and summing stage p95s does not yield E2E p95. To evaluate the SLO, measure the **actual E2E distribution** of records under the SLA boundary, within the same time window and with a sufficiently large sample size.

Individual stage budgets can be used to route alerts and assign ownership, but you must verify each stage's impact on the critical path, load distribution, and parallel steps. When E2E p95 breaches, open traces for slow cases, compare queue wait, DB/sink time, load, and retries before choosing optimizations.

## 12. Batch-specific measurements: job duration and per-record latency

Batches typically have these milestones:

```text
scheduled → job_started → read_done → transform_done
          → join_done → aggregate_done → commit_done
```

`job_started → commit_done` is the job duration. If a job is scheduled for 01:00 but actually starts at 01:10, the 10-minute scheduler wait must be measured separately. If a record enters the system at 00:05 and is only processed by the 01:00 batch, its data age upon visibility is significantly larger than the job duration.

Key measurements:

- Total time per job, per stage, and slot/worker wait time.
- Record/byte counts read, filtered, joined, and successfully written.
- Per-stage throughput, e.g., records/s and MB/s, alongside data size.
- Time spent spilling to disk, reading/writing storage, and sorting/shuffling if using a distributed engine.
- Latency breakdown by batch size and partition; do not directly compare a 1,000-record job to a 100-million-record job.

For fair benchmarks, use identical inputs, schema, measurement boundaries, and environment settings; also report output size. A join step that looks faster merely because it dropped keys or skipped records must be caught via correctness tests.

## 13. Streaming-specific measurements: queues, lag, windows, and backpressure

Streaming requires observing three different timelines: event time at the source, pipeline ingestion time, and result availability time.

**Scenarios to test:**

- **Steady load**: measure E2E p50/p95/p99 and queue wait across multiple partitions.
- **Burst**: abruptly increase input rate; observe queue depth, in-flight count, consumer lag, and recovery time.
- **Backpressure**: slow or downed sink forces upstream to wait; identify which stage accumulates wait time.
- **Late events**: records with old event times arriving after the watermark; verify whether they are dropped, sent to side output, or update the window.
- **Restart/checkpoint**: measure downtime, state restore, replay, and backlog catch-up; avoid measuring only successful pre-crash records.
- **Skew**: one partition or hot key is slower than the rest; aggregate percentiles can mask important data subsets.

If a windowed aggregation waits for a watermark before emitting the **final result**, latency to the final result can be much larger than per-event CPU time. Distinguish `first-result latency` from `final-window latency`, especially when a window allows late updates.

If applying sampling, ensure heavily queued, failed, and timed-out records are not excluded from measurements. You can compute an additional business **freshness** metric for the latest successful output; do not equate freshness with offset-based consumer lag.

## 14. Collecting metrics under comparable conditions

Meaningful measurements require controlling both data and environment:

| Factor | What to record |
| --- | --- |
| Dataset | Record count, bytes, filter ratio, string lengths, key count, skew distribution, join cardinality, null ratio |
| Runtime | JDK, vendor, heap, GC, CPU, RAM, thread count, and container limits |
| Build | Commit, benchmark config, framework/connector versions, optimization build flags |
| I/O | Local/remote storage, DB pool, network latency, warm/cold cache, batch size |
| Load | Input rate, concurrency, partition count, queue size, run duration |
| Results | Throughput, latency distribution, errors/timeouts, CPU, GC, allocation, bytes, backlog |
| Procedure | Warm-up duration, number of trials, data reset method, and acceptance criteria |

Java involves JIT compilation, class loading, and GC. The first run often differs from post-warm-up runs; running one iteration and concluding "it takes 2 ms" easily leads to false conclusions. For pure-Java microbenchmarks, use a dedicated tool like JMH when appropriate; end-to-end measurement still requires testing on pipelines and infrastructure representative of production.

Distinguish measurement from **profiling**: timers tell you *which* stage is slow; CPU profilers, allocation profilers, GC logs, thread dumps, and network/database tracing tell you *why*. Optimize only after forming a hypothesis and establishing repeatable measurements.

## 15. Diagnosing typical slowdowns

| Observation | Possible cause | How to verify |
| --- | --- | --- |
| E2E increases while per-stage service time is stable | Queue/backpressure or waiting on external dependency | Inspect queue wait, backlog, sink commits, and input rate. |
| `join` increases as key cardinality grows | Expensive lookups, missing index, cache misses, join fan-out | Track lookup counts, joined row counts, DB queries, and cache hits. |
| p50 stable while p99 spikes | GC pauses, lock contention, slow I/O, partition skew | Correlate slow traces with GC, thread/DB/partition metrics. |
| Batch duration drops while output count also drops | Wrong filter, dropped records, swallowed parse errors | Run golden-dataset tests and reconcile input/output counts. |
| Throughput increases while freshness worsens | Larger batch sizes or longer window waits | Measure source-to-visible instead of only service time. |
| Low CPU yet high latency | Waiting on queues, locks, I/O, network, or external RPCs | Measure blocked time and critical path. |
| Sum of stage times exceeds E2E | Overlapping stages, async/parallel execution, double-counted parent-child | Use a trace timeline and separate inclusive/exclusive durations. |
| Latency metric improves while error rate rises | Missing timeout/cancel recording or dropping slow cases | Track all successes, failures, timeouts, and input counts. |

Do not change JDK, framework, worker count, and schema all at once and rely on a single chart to claim root cause. Record a baseline, make controlled changes, re-measure under identical conditions, verify data correctness, and roll out only verified changes.

## 16. Practice exercise: locating the latency-causing stage

A pipeline reads orders, normalizes, filters, joins customers, aggregates by region, and writes to a database. Data from a 5-minute load window:

| Component | Measured p95 |
| --- | ---: |
| E2E from input enqueue to sink commit | 1,800 ms |
| Normalize service time | 12 ms |
| Filter service time | 3 ms |
| Join service time | 150 ms |
| Aggregate service time | 35 ms |
| Sink service time | 200 ms |
| Input queue wait | 1,100 ms |
| Output queue wait | 90 ms |

Questions to solve:

1. Can we conclude `join` is the bottleneck because 150 ms is larger than normalize's 12 ms? List additional metrics to check.
2. Why shouldn't we sum the per-stage p95s to prove E2E p95 equals that sum?
3. If increasing workers reduces queue wait p95 but increases sink p99, what else should we measure before deciding whether to keep the change?
4. If a record's `eventTime` is three hours ago due to a backfill, should that count as three hours of "processing time"?
5. When a record is filtered out according to valid business rules, how should completion be recorded so it does not skew E2E metrics?

**Solution guide:** Input queue wait of 1,100 ms is a notable signal, though insufficient by itself: inspect input rate, worker utilization, queue depth, partition skew, and sink throughput over time. Stage p95s do not necessarily belong to the same record, so they cannot be summed to form E2E p95. Adding workers can push load onto the sink and worsen tail latency; inspect traces, E2E histograms, errors, and throughput. Backfills must separate data age from processing latency. Filtered records need a policy-processed status and a corresponding completion timestamp.

## 17. Performance measurement and reporting checklist

Before declaring a "pipeline meets target," confirm:

1. **E2E boundaries** are clearly documented for every outcome type: success, filtered, error, timeout, retry, window update.
2. **Clocks** are appropriate: monotonic within a process, wall clocks across services evaluated for skew.
3. **Stages** have consistent names and boundaries; queues, I/O, checkpoints, and commits are measured when on the path.
4. **Latency distributions** include count, p50, p95, p99, histogram, and measurement window; errors/timeouts are also recorded.
5. **Performance pairs with correctness**: record counts, keys, aggregations, and invariants are reconciled against golden data.
6. **Environment and workload** provide enough detail for reproducibility; warm-up and test duration are sufficient.
7. **Realistic load patterns** are verified: bursts, skew, backpressure, retries, restarts, and recovery.
8. **Instrumentation overhead** is evaluated; metric labels have bounded cardinality.
9. **Critical path** and completion criteria are defined when async, parallel, or distributed execution is involved.
10. **SLOs** are evaluated using the actual E2E distribution on the proper subjects, never inferred by summing stage percentiles.

## 18. Key takeaways

Measuring performance in **DATA_PROCESSING** pipelines requires two complementary views: **end-to-end** latency tells you how long data consumers wait; **per-stage and queue** durations tell you where time is spent or blocked. In Java, use `System.nanoTime()` for in-JVM durations, force the Stream API to actually execute before drawing conclusions, record histograms rather than just averages, and read traces along the critical path when parallel or distributed processing is involved. Every performance improvement must be accompanied by data-correctness verification and repeatable measurement conditions.
