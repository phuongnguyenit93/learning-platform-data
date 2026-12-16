# Observing Throughput, Latency, and Wait Time per Node

In a dataflow graph, total pipeline processing time can rise even while every node reports "running." One node may process quickly yet receive data slowly; another node may receive data quickly yet wait long in a queue; an asynchronous API-calling node may hold many operations in-flight while barely occupying worker threads. Measuring only overall pipeline time makes it very difficult to identify where the bottleneck resides.

Effective debugging requires measuring each node under a consistent model: **item counts in/out, throughput, queue wait, execution time, asynchronous stage completion time, in-flight operation count, and end-to-end latency**. These measurements distinguish slow-processing nodes, overloaded schedulers, congested downstream dependencies, and starved upstream sources.

This lesson explains node-level measurement, histograms and percentiles, applying Little's Law to connect throughput with wait time, designing metrics/tracing with bounded cardinality, and demonstrates these concepts in Java 17. The example uses `System.nanoTime()` to measure durations, instruments a `CompletionStage`, and prints per-node statistics.

## 1. A Node Has Multiple Types of Time

A node typically has at least three timestamps:

1. **Submitted/enqueued:** the item is received by the node or placed into an executor/queue.
2. **Started:** the node begins invoking processing logic.
3. **Completed:** the node's result finishes per contract.

From these three timestamps, we can compute:

\[
T_{queue} = T_{started} - T_{enqueued}
\]

\[
T_{stage} = T_{completed} - T_{started}
\]

\[
T_{node} = T_{completed} - T_{enqueued}
              = T_{queue} + T_{stage}
\]

```mermaid
sequenceDiagram
    participant P as Previous node
    participant Q as Node queue
    participant N as Current node
    participant D as Downstream
    P->>Q: submit item
    Note over Q: queue wait
    Q->>N: start processing
    Note over N: stage duration
    N->>D: complete output
```

**Queue wait** is how long an item waits before the node begins processing it. **Stage duration** is the time from when the node starts until the stage result finishes. **Node latency** covers both.

These three intervals mean different things. A node with low stage duration and high queue wait usually lacks workers or suffers from executor/queue overload. A node with low queue wait and high stage duration may be performing heavy transformations or waiting on external dependencies.

### 1.1. Example Distinguishing Time Types

Suppose an event records these timestamps:

| Milestone | Timestamp |
| --- | ---: |
| Enqueued | 10:00:00.000 |
| Started | 10:00:00.080 |
| Completed | 10:00:00.230 |

Then:

- Queue wait: 80 ms.
- Stage duration: 150 ms.
- Node latency: 230 ms.

If we only record "node took 230 ms," we do not know whether 80 ms came from queuing or 150 ms came from processing.

### 1.2. Asynchronous Stages Require One More Concept

For a processor returning `CompletionStage<R>`, `process(input)` may return a future very quickly while the future only completes after an HTTP request or database call finishes.

Distinguish:

- **Executor queue wait:** from submitting the callback until a worker starts executing the callback.
- **Dispatch/worker occupancy:** how long the worker executes the callback until it returns a `CompletionStage`.
- **Logical stage duration:** from when the callback starts until the `CompletionStage` completes, which may include network wait or timer wait.
- **End-to-end node latency:** from when the node receives the input until the stage completes.

Logical stage duration is not CPU time. If a node makes a 200 ms API call using only 1 ms of worker time to send the request and register the callback, stage duration is roughly 200 ms while worker occupancy is only about 1 ms. Both numbers are useful and answer different questions.

## 2. Throughput per Node

Throughput indicates how many items a node completes per unit of time:

\[
Throughput = \frac{CompletedItems}{ElapsedTime}
\]

For example, a node completes 12,000 records in 60 seconds:

\[
Throughput = 12,000 / 60 = 200 \text{ records/s}
\]

Measure separately:

- Input rate: records received per second.
- Output rate: records emitted/acknowledged per second.
- Completion rate: operations finishing successfully or failing per second.
- Error/reject rate: operations failing or rejected per second.

For a filter, an output rate lower than the input rate may be expected behavior. For a one-to-one map, output count is usually close to input count after accounting for errors. For flat-map, one input can yield multiple outputs; know the fan-out ratio.

### 2.1. Diverging Input Rate and Completion Rate

If inputs arrive faster than outputs complete over an extended period:

```mermaid
xychart-beta
    x-axis ["t1", "t2", "t3", "t4", "t5"]
    y-axis "records/s" 0 --> 1000
    line [300, 450, 600, 750, 900]
    line [300, 350, 400, 450, 500]
```

The gap between the two curves represents accumulating work. With bounded queues, the system must eventually exert backpressure, reject items, or spill data to durable buffers.

### 2.2. Throughput Does Not Indicate Latency

Two nodes may both achieve 500 records/s throughput with very different latencies:

- Node A processes each record in 2 ms, running multiple records concurrently.
- Node B takes 500 ms per record but has enough concurrency to match the same throughput.

High throughput does not mean individual records are processed fast. Always inspect throughput alongside queue wait, stage duration, and in-flight counts.

### 2.3. Measuring Over Time Windows

Counters cumulative from process startup are useful for total event counts. To measure current throughput, take the counter rate over a stable window, such as 1 minute or 5 minutes. Too short a window creates noisy charts; too long a window obscures brief incidents.

## 3. Per-Node Latency and End-to-End Latency

Node latency is the time from when a node receives input until its result completes per contract. End-to-end latency is the time from when an event enters the graph until final output is confirmed.

Example graph:

```mermaid
flowchart LR
    S["Source"] --> A["Parse"]
    A --> B["Enrich"]
    B --> C["Aggregate"]
    C --> D["Sink commit"]
```

An event might measure:

| Node | Queue wait | Stage duration | Node latency |
| --- | ---: | ---: | ---: |
| Parse | 2 ms | 3 ms | 5 ms |
| Enrich | 10 ms | 120 ms | 130 ms |
| Aggregate | 4 ms | 8 ms | 12 ms |
| Sink | 20 ms | 30 ms | 50 ms |

If the graph is sequential for this event, node durations sum to roughly 197 ms. In graphs with parallel branches, joins, buffering, or batching, end-to-end latency does not simply equal the sum of all node latencies; it depends on the actual execution path and when joins complete.

### 3.1. Measuring p50, p95, and p99

Average latency can mask tail latency. For instance, 99 records take 10 ms while 1 record takes 2 seconds; the average can still look acceptable while some requests suffer severe delays.

| Statistic | Meaning |
| --- | --- |
| p50 | Half of operations complete within this duration |
| p90 | 90% of operations complete within this duration |
| p95 | 95% of operations complete within this duration |
| p99 | 99% of operations complete within this duration |
| max | Maximum observed value; sensitive to outliers |

For latency-sensitive pipelines, track p50/p95/p99 per node and end-to-end. Histograms are generally preferred over summaries when percentiles must be aggregated across multiple instances.

### 3.2. Why Histograms Need Proper Buckets

If all latencies fall within 0–10 ms but the lowest bucket starts at 1 second, the histogram lacks resolution. Conversely, overly granular buckets across all nodes and labels can explode time series counts.

Choose buckets according to SLOs and workload characteristics, for example:

- 1 ms, 2 ms, 5 ms, 10 ms, 25 ms, 50 ms.
- 100 ms, 250 ms, 500 ms.
- 1 s, 2.5 s, 5 s.

These are only examples. An API call with a 2-second deadline and a CPU transform targeting 5 ms need different buckets.

## 4. Queue Depth, Queue Wait, and In-Flight

These three signals complement each other:

- **Queue depth:** number of items waiting in the queue at the time of observation.
- **Queue wait:** time an item waited before starting.
- **In-flight:** number of accepted operations not yet completed.

Queue depth is a gauge, not a counter. It goes up and down. Queue wait is a per-operation distribution. In-flight counts existing work inside the node, including both active execution and asynchronous waiting.

### 4.1. Distinguishing In-Flight from Active Workers

A worker that sends an HTTP request and yields to an event loop is no longer using CPU, yet the logical operation is still unfinished. Therefore:

- Active worker count measures worker threads executing callbacks.
- In-flight count measures received operations not yet completed.

With async I/O, in-flight can vastly exceed active workers. Looking only at thread counts misses thousands of requests waiting on dependencies.

### 4.2. Queue Wait Rising While Stage Duration Is Stable

This usually indicates:

- Insufficient worker pool capacity.
- Oversized queues causing long waits.
- Blocking callbacks occupying workers.
- A shared executor competing with other nodes.

Remedies include isolating executors, lowering admission rates, scaling capacity cautiously, or fixing blocking callbacks. Increasing queue size only delays overload and can worsen latency.

### 4.3. Stage Duration Rising While Queue Wait Is Low

Check:

- CPU utilization and GC pauses.
- Database/API wait times.
- Connection pool wait times.
- Lock contention.
- Retries/backoff.
- Large payloads or key skew.
- Downstream response times.

### 4.4. Queue Depth Equal to 0 Does Not Mean a Healthy Node

A queue may be 0 because the source emits no data, or because the node drains everything immediately. Read queue depth alongside input rate, completion rate, and in-flight count. If input rate is also 0, the node may be idle rather than healthy.

## 5. Little's Law: Relating Throughput, In-Flight, and Latency

Little's Law describes a steady-state system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of items in the system (in-flight).
- \(\lambda\): average throughput (items/second).
- \(W\): average time an item spends in the system (seconds).

For example, a node with 200 records/s throughput and an average of 50 records in-flight:

\[
W = L / \lambda = 50 / 200 = 0.25s
\]

Average residence time in the node is about 250 ms.

Little's Law is useful for sanity-checking metric consistency and estimating required concurrency. However, it assumes steady state over the measurement window and requires identical boundaries for \(L\), \(\lambda\), and \(W\). Do not combine one stage's queue depth with the entire graph's end-to-end throughput to calculate that stage's latency.

### 5.1. Queueing and Service Time

For a simple node:

\[
W = W_{queue} + W_{service}
\]

If the queue holds 20 items on average and throughput is 100 items/s, average queue wait under steady state is near 200 ms:

\[
W_{queue} \approx 20 / 100 = 0.2s
\]

This is a Little's Law estimate for the queue portion, not a direct per-item measurement.

### 5.2. When the System Is Unstable

If input rate persistently exceeds service capacity, the queue has no steady state. Little's Law cannot predict a stable latency; queue depth and in-flight count will grow until backpressure, rejections, or resource exhaustion occur.

## 6. Measuring Time Properly in Java

### 6.1. Use System.nanoTime for Durations

To measure elapsed time inside the same JVM, use:

```java
long startedAt = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - startedAt;
```

`System.nanoTime()` provides a monotonic clock suitable for measuring durations. Do not use `System.currentTimeMillis()` for short durations because wall-clock time can jump or be adjusted.

Do not compare `nanoTime()` values across two processes or machines. Differences are only meaningful within the same JVM instance. For distributed traces, use span durations recorded by the tracing SDK within each process.

### 6.2. Measuring Executor Queue Wait

Wrap the `Runnable` at submission time:

```java
long enqueuedAt = System.nanoTime();
executor.execute(() -> {
    long startedAt = System.nanoTime();
    long queueWait = startedAt - enqueuedAt;
    recordQueueWait(queueWait);
    task.run();
});
```

Queue wait here measures the time from calling `execute` until the task begins running. It does not include time spent waiting in another internal queue inside an HTTP library or database driver.

### 6.3. Measuring a Stage Returning CompletionStage

If an operation returns a future, do not record completion right after invoking the method:

```java
long startedAt = System.nanoTime();
CompletionStage<Result> stage = operation.apply(input);

stage.whenComplete((result, error) -> {
    long duration = System.nanoTime() - startedAt;
    recordStageDuration(duration, error);
});
```

This calculates logical stage duration until the future completes. It includes I/O wait time if the future represents the entire I/O operation.

### 6.4. Avoid Timing Mistakes

| Mistake | Problem |
| --- | --- |
| Stopping the timer right after receiving the future | Measures future creation time, not operation execution |
| Using `currentTimeMillis` for short latencies | Affected by clock resolution and adjustments |
| Subtracting `nanoTime` across two machines | Two monotonic clocks do not share an origin |
| Measuring queue wait from graph entry time | Includes upstream nodes |
| Summing latencies of all nodes in a parallel graph | Double-counts overlapping execution time |
| Calling in-flight active threads | Wrong for async operations waiting on I/O |

## 7. Recommended Metric Set per Node

A baseline metric suite:

| Metric | Type | Meaning |
| --- | --- | --- |
| `dataflow_node_input_total` | Counter | Total inputs received |
| `dataflow_node_output_total` | Counter | Total outputs emitted |
| `dataflow_node_succeeded_total` | Counter | Operations completed successfully |
| `dataflow_node_failed_total` | Counter | Operations failed |
| `dataflow_node_rejected_total` | Counter | Operations rejected due to overload |
| `dataflow_node_queue_wait_seconds` | Histogram | Time waiting before execution starts |
| `dataflow_node_dispatch_seconds` | Histogram | Worker time executing callback to create/obtain stage |
| `dataflow_node_stage_duration_seconds` | Histogram | Logical stage duration until completion |
| `dataflow_node_end_to_end_seconds` | Histogram | Time from node receipt until completion |
| `dataflow_node_in_flight` | Gauge | Operations awaiting completion |
| `dataflow_node_queue_depth` | Gauge | Items currently waiting |
| `dataflow_node_active_workers` | Gauge | Workers currently executing |
| `dataflow_node_retry_total` | Counter | Retry count |
| `dataflow_node_backpressure_seconds` | Histogram | Time waiting for capacity/demand |

Not every node needs every metric. For example, a filter needs input/output counts and selectivity; a sink needs commit latency and errors; an async HTTP node needs in-flight, dependency latency, and retry count.

### 7.1. Selectivity and Fan-Out

For a filter:

\[
Selectivity = \frac{OutputCount}{InputCount}
\]

If a node receives 10,000 events and emits 2,000 events, selectivity is 20%. If output drops unexpectedly, the predicate may have changed or input schemas may be malformed.

For a flat-map, fan-out ratio can exceed 1:

\[
FanOut = \frac{OutputCount}{AcceptedInputCount}
\]

Increased fan-out can overload downstream stages even when input rate stays constant.

### 7.2. Naming and Labels

Metrics should use static, low-cardinality labels:

- `graph`: graph or pipeline name.
- `node`: stable node name in the graph.
- `operation`: operation kind from a finite set.
- `outcome`: success, failure, rejected.
- `environment`: deployment environment.

Do not use event ID, user ID, order ID, trace ID, exception message, or URLs with query strings as metric labels. Those produce massive cardinality and can overload the metrics backend. Use traces/logs for specific identifiers.

## 8. Histograms and Percentiles with Prometheus

A histogram records observation counts per bucket, cumulative duration sum, and observation count. With a Prometheus client, a histogram typically exposes series:

- `_bucket`: observations less than or equal to each bucket boundary.
- `_sum`: sum of observed durations.
- `_count`: total observation count.

Example query for successful throughput per node:

```promql
sum by (graph, node) (
  rate(dataflow_node_succeeded_total[5m])
)
```

Total completion rate, including both successes and failures:

```promql
sum by (graph, node) (
  rate(dataflow_node_succeeded_total[5m])
  + rate(dataflow_node_failed_total[5m])
)
```

P95 stage duration:

```promql
histogram_quantile(
  0.95,
  sum by (le, graph, node) (
    rate(dataflow_node_stage_duration_seconds_bucket[5m])
  )
)
```

P99 queue wait:

```promql
histogram_quantile(
  0.99,
  sum by (le, graph, node) (
    rate(dataflow_node_queue_wait_seconds_bucket[5m])
  )
)
```

Current in-flight operations:

```promql
sum by (graph, node) (dataflow_node_in_flight)
```

Error ratio:

```promql
sum by (graph, node) (rate(dataflow_node_failed_total[5m]))
/
clamp_min(
  sum by (graph, node) (
    rate(dataflow_node_succeeded_total[5m])
    + rate(dataflow_node_failed_total[5m])
  ),
  1
)
```

The denominator includes both succeeded and failed operations. Operations rejected by the executor are tracked separately; if rejects should count in the error ratio, add `rejected_total` per your system's definition of accepted requests.

### 8.1. P95 Is Not the Average of P95s

Do not average per-instance p95s to compute cluster-wide p95. Aggregate histogram buckets first, then calculate the quantile over the combined histogram.

### 8.2. Counter Resets

Counters reset on process restarts. Use `rate()` or `increase()` so Prometheus handles resets properly; do not manually subtract raw counter values across scrapes.

## 9. Distributed Tracing per Node

Metrics reveal which node is broadly slow. Traces show which stages a specific event passed through and where time was spent.

A trace may contain spans:

```mermaid
flowchart LR
    R["ingest event"] --> P["parse"]
    P --> V["validate"]
    V --> E["enrich API"]
    E --> A["aggregate"]
    A --> S["sink commit"]
```

Each span should include:

- A stable node name.
- Start/end timestamps.
- Parent/child relationships.
- Success/error status.
- Low-cardinality attributes such as graph, node, partition class.
- Events for retries, timeouts, or backpressure when needed.

Avoid creating spans for tiny operations if overhead outweighs observational value. Sample traces by ratio, elevate sampling for errors, or use tail-based sampling to retain slow traces.

### 9.1. Context Propagation Across Async Boundaries

When a stage hops to another executor, trace context must cross into the callback. Do not assume `ThreadLocal` automatically persists on another worker thread. Use OpenTelemetry context propagation or an appropriate framework wrapper.

### 9.2. Queue Wait in Traces

If executor wait needs visibility, create a dedicated queue-wait span/event or record enqueued/started timestamps within the same process. Do not merge queue wait into a remote call span because the two issues require different remedies.

### 9.3. Traces Do Not Replace Metrics

Traces excel at investigating an individual request or event. Metrics excel at trends and alerting. Logs provide granular event details. All three complement each other:

| Tool | Question Answered |
| --- | --- |
| Metrics | Which node is slow, are errors rising, or is throughput dropping? |
| Traces | Where did a specific event travel and how long did it wait? |
| Logs | What exact error occurred, and which input/partition was involved? |

## 10. Structured Logging and Correlation

Log in structured format to filter by graph/node/outcome:

```json
{
  "timestamp": "2026-12-06T10:15:30.123Z",
  "level": "WARN",
  "graph": "order-enrichment",
  "node": "customer-lookup",
  "event": "stage_slow",
  "duration_ms": 840,
  "queue_wait_ms": 12,
  "outcome": "success",
  "trace_id": "example-trace-id",
  "partition": "orders-03"
}
```

This structure is illustrative; actual trace IDs and partitions must come from runtime. Do not log sensitive payloads or secrets. At high volume, logging every record adds cost and can drown out signals; prioritize errors, slow operations, and controlled sampling.

## 11. Dashboards and Bottleneck Diagnostics

A graph dashboard should contain rows for:

1. End-to-end throughput and p95/p99 latency.
2. Input/output rates per node.
3. Queue depth and queue wait per node.
4. Stage duration p50/p95/p99.
5. In-flight operations and active workers.
6. Failures, rejections, retries, and backpressure.
7. Dependency latency/connection pools.

### 11.1. Diagnostic Patterns

| Observation | Likely Cause | Check Next |
| --- | --- | --- |
| Queue wait rising, stage duration stable | Worker shortage or overloaded executor queue | Active workers, queue capacity, blocking callbacks |
| Stage duration rising, queue wait stable | Slow node or dependency | CPU, GC, DB/API latency, locks |
| In-flight growing continuously, completion rate low | Hung operations or slow downstream | Timeouts, connection pools, incomplete futures |
| Input rate > output rate persistently | Insufficient capacity or ineffective backpressure | Queue growth, rejections, admission control |
| Sudden spike in rejections | Executor/queue full | Queue capacity, traffic bursts, dependency quotas |
| Throughput drops with CPU at 100% | CPU-bound bottleneck | Profiler, allocations, worker count |
| Throughput drops, CPU low, high I/O wait | Blocking I/O/dependency bottleneck | DB pool, APIs, network, disk |
| p99 rising while p50 is stable | Tail latency, key skew, or retries | Partition-level metrics, slow trace samples |
| Queue depth 0 and input rate 0 | Idle source or no data | Source health, schedules, consumer assignments |
| Fast sink but slow end-to-end | Upstream bottleneck or join wait | Per-event traces and node latencies |

### 11.2. Partition/Key Skew

A graph may achieve good average throughput while a single partition is slow due to a hot key. Node-only metrics mask skew. Use bounded-cardinality partition groups or sampling to observe distribution; avoid labels per `customerId`.

### 11.3. Joins and Fan-In

A join node awaits multiple branches. Join latency is typically governed by the slowest arriving branch. Measure:

- Arrival time of each input branch.
- Wait time between the first and last branch.
- Pending join count.
- Timeout/late/missing branch counts.

If you only measure join processing time after all inputs arrive, you miss time spent waiting for the remaining branch.

## 12. SLO- and Trend-Based Alerting

Alerts should reflect user impact or pipeline targets:

- End-to-end p95/p99 persistently exceeding SLO.
- Error ratio exceeding threshold.
- Abnormally low throughput when the source has data.
- Sustained rise in queue wait or queue depth.
- In-flight growing while completions lag behind.
- Rejections/backpressure rising past threshold.
- Checkpoint lag or watermark lag rising.

Do not alert just because queue depth spikes for a brief moment. Use time windows, signal persistence, and workload baselines. An idle node with queue depth 0 needs no overload alert.

### 12.1. Distinguish Symptom Alerts from Cause Alerts

High end-to-end latency is a symptom. High queue wait at the enrich node points closer to the cause. Good alerts guide operators to the relevant node's dashboards/traces instead of firing generic notifications.

## 13. Java 17 Example: Instrumenting a CompletionStage per Node

The example below separately measures:

- Submitted, completed, failed, and rejected operation counts.
- Queue wait from calling `process` until the executor starts the callback.
- Dispatch time workers spend invoking the operation and obtaining a `CompletionStage`.
- Logical stage duration until the `CompletionStage` completes.
- End-to-end node latency from submission until stage completion.
- Current and maximum in-flight counts.

Averages in the demo illustrate the calculations. Production should record durations into a histogram backend to compute p50/p95/p99; do not store all raw samples in memory.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Function;

public class DataflowNodeObservabilityDemo {
    record RawOrder(String orderId, String customerId) {}
    record NormalizedOrder(String orderId, String customerId) {}
    record EnrichedOrder(
            String orderId,
            String customerId,
            String riskLabel) {}

    static final class NodeMetrics {
        private final String node;
        private final LongAdder submitted = new LongAdder();
        private final LongAdder completed = new LongAdder();
        private final LongAdder failed = new LongAdder();
        private final LongAdder rejected = new LongAdder();
        private final LongAdder queueWaitTotal = new LongAdder();
        private final LongAdder dispatchTotal = new LongAdder();
        private final LongAdder stageDurationTotal = new LongAdder();
        private final LongAdder endToEndTotal = new LongAdder();
        private final LongAdder started = new LongAdder();
        private final AtomicInteger inFlight = new AtomicInteger();
        private final AtomicInteger maxInFlight = new AtomicInteger();
        private final AtomicLong maxQueueWait = new AtomicLong();
        private final AtomicLong maxStageDuration = new AtomicLong();

        NodeMetrics(String node) {
            this.node = Objects.requireNonNull(node);
        }

        void onSubmitted() {
            submitted.increment();
            int current = inFlight.incrementAndGet();
            maxInFlight.accumulateAndGet(current, Math::max);
        }

        void onStarted(long queueWaitNanos) {
            started.increment();
            queueWaitTotal.add(queueWaitNanos);
            maxQueueWait.accumulateAndGet(queueWaitNanos, Math::max);
        }

        void onDispatchReturned(long dispatchNanos) {
            dispatchTotal.add(dispatchNanos);
        }

        void onFinished(
                long stageNanos,
                long endToEndNanos,
                Throwable error) {
            stageDurationTotal.add(stageNanos);
            endToEndTotal.add(endToEndNanos);
            maxStageDuration.accumulateAndGet(stageNanos, Math::max);
            if (error == null) {
                completed.increment();
            } else {
                failed.increment();
            }
            inFlight.decrementAndGet();
        }

        void onRejected() {
            rejected.increment();
            inFlight.decrementAndGet();
        }

        String snapshot() {
            long startedCount = started.sum();
            long finishedCount = completed.sum() + failed.sum();
            double averageQueueMs = startedCount == 0
                    ? 0.0
                    : queueWaitTotal.sum() / 1_000_000.0 / startedCount;
            double averageDispatchMs = startedCount == 0
                    ? 0.0
                    : dispatchTotal.sum() / 1_000_000.0 / startedCount;
            double averageStageMs = finishedCount == 0
                    ? 0.0
                    : stageDurationTotal.sum() / 1_000_000.0 / finishedCount;
            double averageNodeMs = finishedCount == 0
                    ? 0.0
                    : endToEndTotal.sum() / 1_000_000.0 / finishedCount;

            return String.format(
                    Locale.ROOT,
                    "%s submitted=%d completed=%d failed=%d rejected=%d "
                            + "inFlight=%d maxInFlight=%d "
                            + "avgQueueMs=%.2f maxQueueMs=%.2f "
                            + "avgDispatchMs=%.2f avgStageMs=%.2f "
                            + "maxStageMs=%.2f avgNodeMs=%.2f",
                    node,
                    submitted.sum(),
                    completed.sum(),
                    failed.sum(),
                    rejected.sum(),
                    inFlight.get(),
                    maxInFlight.get(),
                    averageQueueMs,
                    maxQueueWait.get() / 1_000_000.0,
                    averageDispatchMs,
                    averageStageMs,
                    maxStageDuration.get() / 1_000_000.0,
                    averageNodeMs);
        }
    }

    static final class InstrumentedProcessor<I, O> {
        private final Executor executor;
        private final Function<I, CompletionStage<O>> operation;
        private final NodeMetrics metrics;

        InstrumentedProcessor(
                Executor executor,
                Function<I, CompletionStage<O>> operation,
                NodeMetrics metrics) {
            this.executor = Objects.requireNonNull(executor);
            this.operation = Objects.requireNonNull(operation);
            this.metrics = Objects.requireNonNull(metrics);
        }

        CompletionStage<O> process(I input) {
            long enqueuedAt = System.nanoTime();
            metrics.onSubmitted();
            CompletableFuture<O> result = new CompletableFuture<>();

            try {
                executor.execute(() -> {
                    long startedAt = System.nanoTime();
                    metrics.onStarted(startedAt - enqueuedAt);

                    try {
                        CompletionStage<O> stage =
                                Objects.requireNonNull(
                                        operation.apply(input),
                                        "operation returned null stage");
                        long dispatchReturnedAt = System.nanoTime();
                        metrics.onDispatchReturned(
                                dispatchReturnedAt - startedAt);

                        stage.whenComplete((value, error) -> {
                            long completedAt = System.nanoTime();
                            metrics.onFinished(
                                    completedAt - startedAt,
                                    completedAt - enqueuedAt,
                                    error);
                            if (error != null) {
                                result.completeExceptionally(unwrap(error));
                            } else {
                                result.complete(value);
                            }
                        });
                    } catch (RuntimeException error) {
                        long completedAt = System.nanoTime();
                        metrics.onDispatchReturned(
                                completedAt - startedAt);
                        metrics.onFinished(
                                completedAt - startedAt,
                                completedAt - enqueuedAt,
                                error);
                        result.completeExceptionally(error);
                    }
                });
            } catch (RejectedExecutionException error) {
                metrics.onRejected();
                result.completeExceptionally(error);
            }

            return result;
        }
    }

    static Throwable unwrap(Throwable error) {
        while (error instanceof CompletionException
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
                task, prefix + "-" + sequence.incrementAndGet());
    }

    static ThreadPoolExecutor boundedPool(String name, int workers) {
        return new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                namedFactory(name),
                new ThreadPoolExecutor.AbortPolicy());
    }

    static void shutdown(ThreadPoolExecutor executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    static void shutdown(ScheduledExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ThreadPoolExecutor cpuExecutor = boundedPool("cpu", 2);
        ThreadPoolExecutor ioDispatchExecutor = boundedPool("io-dispatch", 2);
        ScheduledExecutorService remoteSimulator =
                java.util.concurrent.Executors.newScheduledThreadPool(2);

        NodeMetrics normalizeMetrics = new NodeMetrics("normalize");
        NodeMetrics enrichMetrics = new NodeMetrics("enrich");
        NodeMetrics sinkMetrics = new NodeMetrics("sink");

        InstrumentedProcessor<RawOrder, NormalizedOrder> normalize =
                new InstrumentedProcessor<>(
                        cpuExecutor,
                        raw -> CompletableFuture.completedFuture(
                                new NormalizedOrder(
                                        raw.orderId().strip().toUpperCase(Locale.ROOT),
                                        raw.customerId().strip().toUpperCase(Locale.ROOT))),
                        normalizeMetrics);

        InstrumentedProcessor<NormalizedOrder, EnrichedOrder> enrich =
                new InstrumentedProcessor<>(
                        ioDispatchExecutor,
                        order -> {
                            CompletableFuture<EnrichedOrder> future =
                                    new CompletableFuture<>();
                            remoteSimulator.schedule(
                                    () -> future.complete(
                                            new EnrichedOrder(
                                                    order.orderId(),
                                                    order.customerId(),
                                                    "LOW")),
                                    40,
                                    TimeUnit.MILLISECONDS);
                            return future;
                        },
                        enrichMetrics);

        InstrumentedProcessor<EnrichedOrder, String> sink =
                new InstrumentedProcessor<>(
                        ioDispatchExecutor,
                        order -> {
                            System.out.println("SINK " + order);
                            return CompletableFuture.completedFuture("stored");
                        },
                        sinkMetrics);

        try {
            List<RawOrder> input = List.of(
                    new RawOrder("o-101", "customer-1"),
                    new RawOrder("o-102", "customer-2"),
                    new RawOrder("o-103", "customer-3")
            );

            List<CompletableFuture<String>> results = new ArrayList<>();
            for (RawOrder raw : input) {
                CompletableFuture<String> result =
                        normalize.process(raw)
                                .thenCompose(enrich::process)
                                .thenCompose(sink::process)
                                .toCompletableFuture();
                results.add(result);
            }

            CompletableFuture.allOf(
                    results.toArray(CompletableFuture<?>[]::new)).join();

            System.out.println(normalizeMetrics.snapshot());
            System.out.println(enrichMetrics.snapshot());
            System.out.println(sinkMetrics.snapshot());
            System.out.println(
                    "ioDispatch queueDepth="
                            + ioDispatchExecutor.getQueue().size()
                            + " activeWorkers="
                            + ioDispatchExecutor.getActiveCount());
        } finally {
            shutdown(cpuExecutor);
            shutdown(ioDispatchExecutor);
            shutdown(remoteSimulator);
        }
    }
}
```

Save as `DataflowNodeObservabilityDemo.java`, compile, and run with JDK 17+:

```text
javac DataflowNodeObservabilityDemo.java
java DataflowNodeObservabilityDemo
```

Sample output; the order of `SINK` lines may vary because branches run concurrently:

```text
SINK EnrichedOrder[orderId=O-101, customerId=CUSTOMER-1, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-102, customerId=CUSTOMER-2, riskLabel=LOW]
SINK EnrichedOrder[orderId=O-103, customerId=CUSTOMER-3, riskLabel=LOW]
normalize submitted=3 completed=3 failed=0 rejected=0 inFlight=0 ...
enrich submitted=3 completed=3 failed=0 rejected=0 inFlight=0 ...
sink submitted=3 completed=3 failed=0 rejected=0 inFlight=0 ...
ioDispatch queueDepth=0 activeWorkers=0
```

Actual durations depend on the scheduler and host machine; do not assert fixed latency numbers in tests.

### Example Breakdown

- `process` captures the enqueue timestamp via `System.nanoTime`.
- `executor.execute` establishes the boundary to measure queue wait.
- `operation.apply` runs once a worker starts; time until obtaining the `CompletionStage` is dispatch/worker occupancy.
- `whenComplete` records logical stage duration when the operation actually completes.
- `inFlight` increments on submit and decrements on complete, failure, or executor rejection.
- `CompletableFuture` chains three nodes, each with its own metric set.
- `enrich` simulates async remote I/O using `ScheduledExecutorService`. The dispatch worker is not held for the entire 40 ms wait.
- Queue depth and active workers are read separately from `ThreadPoolExecutor`.

The demo uses averages and maxes for illustration; it neither stores histogram samples nor calculates percentiles. Production should push durations to a metrics backend like Micrometer/Prometheus histograms while bounding admission to prevent accepting too many concurrent futures.

## 14. Measurement Limits and Overhead

Instrumentation also consumes CPU, memory, and network. Measuring too finely can alter the behavior of the very system being observed.

Guidelines:

- Use counters/gauges/histograms for aggregated values.
- Do not store every duration sample in an unbounded list.
- Sample traces by policy; prioritize error/slow traces if tail sampling is supported.
- Avoid logging every event in high-throughput pipelines.
- Keep label cardinality low.
- Never serialize payloads solely to measure latency.
- Benchmark instrumentation overhead separately.
- Align scrape intervals with the duration of incidents you need to detect.

### 14.1. Node-Level vs. Partition-Level Metrics

Node-level metrics usually suffice for overview dashboards. When investigating skew, group partitions into a finite set or record detailed partition info in traces/logs. Avoid per-user-key labels when keys are numerous.

### 14.2. Clocks and Distributed Systems

`nanoTime` is only valid for measuring durations within the same process. When events traverse multiple machines:

- Create spans in each process and propagate trace context.
- Use each span's duration instead of subtracting monotonic timestamps across machines.
- Synchronize wall clocks to aid correlation, without assuming clocks across machines are exact.
- Distinguish when an event occurred from when the system processed it.

## 15. Applied Exercises

### Exercise 1 — Separating Queue Wait and Stage Duration

A node receives an event at 09:00:00.000, starts at 09:00:00.150, and completes at 09:00:00.210. Compute queue wait, stage duration, and node latency.

**Hint:** 150 ms, 60 ms, and 210 ms.

### Exercise 2 — Identifying the Bottleneck

P95 queue wait jumps from 5 ms to 400 ms, while p95 stage duration remains at 20 ms. What should you inspect first?

**Hint:** Executor queues, active workers, blocking callbacks, pool sharing, and input bursts.

### Exercise 3 — Async I/O

A node sends an HTTP request taking 300 ms, while the dispatch callback takes only 2 ms. Which metrics should be measured?

**Hint:** Dispatch/worker occupancy around 2 ms and logical stage duration around 300 ms; also track in-flight count and dependency latency.

### Exercise 4 — Little's Law

A stable node processes 400 records/s with an average of 80 operations in-flight. Estimate average residence time in the node.

**Hint:** \(W = 80 / 400 = 0.2s\), or about 200 ms if measurements share the same boundary.

### Exercise 5 — Tail Latency

P50 is 12 ms while p99 is 1.8 seconds. The average is not unusually high. What does this suggest?

**Hint:** A small subset of operations is slow; check key skew, retries, timeouts, dependency tail latency, and queueing.

### Exercise 6 — Metric Cardinality

Should `eventId` or `customerId` be added as labels on a latency histogram?

**Hint:** No. Use stable labels like `graph`/`node`/`outcome`; put event ID and customer ID in controlled traces/logs.

## 16. Checklist for Observing a Dataflow Graph

Before taking a graph to production, verify:

1. Does every node have input/output counters?
2. Over which time window is throughput measured?
3. Are queue wait and stage duration separated?
4. Do async stages measure until `CompletionStage` completion?
5. Is worker occupancy separated from logical in-flight?
6. Are queue depth, active worker, and in-flight gauges present?
7. Are p50/p95/p99 histograms configured with SLO-aligned buckets?
8. Are rejections, retries, failures, and backpressure measured?
9. Do metric labels have low cardinality?
10. Does trace context propagate across async boundaries?
11. Can a single event be traced from source to sink via traces/logs?
12. Does the dashboard reveal the first node that begins slowing down?
13. Are alerts based on SLOs and sustained signals?
14. Are clocks used for durations scoped properly to each process?
15. Has instrumentation overhead been evaluated?

## 17. Summary

Observing a dataflow graph requires separating **throughput, queue wait, dispatch time, logical stage duration, in-flight count, and end-to-end latency**. High queue wait typically signals scheduler or capacity issues; high stage duration points to node logic or dependencies; steadily rising in-flight signals operations failing to finish in time.

Counters report counts, gauges report current state, and histograms report latency distributions. Metrics reveal trends, traces follow an event across nodes, and structured logs provide granular clues for investigation. Little's Law ties together throughput, in-flight count, and latency in steady state.

A good observability setup tells you **which node is slow, whether time is spent queuing or processing, and which stage the bottleneck propagates into**. Measuring across proper async boundaries and keeping cardinality low keeps telemetry actionable without overloading the system.
