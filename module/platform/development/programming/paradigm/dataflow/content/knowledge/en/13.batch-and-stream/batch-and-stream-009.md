# Latency, Throughput, and Result Freshness Requirements

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **latency**, **throughput**, and **result freshness** in batch and streaming pipelines.
- Decompose latency into batch accumulation wait, queueing delay, processing time, data transfer, and result publication.
- Explain why larger batches often improve processing efficiency yet force the first record to wait longer.
- Calculate batch fill wait time, throughput by batch size, and backlog growth when arrival rate exceeds processing rate.
- Apply Little's Law to relate items in the system, throughput, and average residence time under steady-state conditions.
- Compare batch, micro-batch, and record-at-a-time streaming against latency, throughput, and freshness SLAs.
- Distinguish event time, processing time, watermarks, and when results become visible downstream.
- Design SLOs, metrics, and load tests to detect bottlenecks, tail latency, and stale data.

In **Dataflow Programming**, data can be processed in batches or flow through a continuous pipeline. When organizing a flow, three questions arise together: **how long until a result is ready? how much data can the system handle? how fresh is the data reflected in the result?** These three questions correspond to latency, throughput, and freshness. They are closely linked yet cannot substitute for one another.

A high-throughput pipeline can still deliver results slowly if it waits to fill large batches. A record-at-a-time stream can still leave a dashboard stale if downstream backs up. A batch job might run very fast once started, while data waited hours for the scheduled run. Sound design sets targets for all three metrics rather than optimizing a single number.

## 1. Three Quantities to Distinguish

### 1.1. Latency

Latency is the elapsed time from a defined start point to a defined end point. For event-processing pipelines, a common measurement is:

\[
L_{e2e}=t_{visible}-t_{arrival}
\]

Where:

- `t_arrival`: when the event reaches the measured input boundary.
- `t_visible`: when the corresponding result becomes usable downstream.
- `L_e2e`: *end-to-end latency*.

Always specify both measurement points. Measuring only CPU time inside one operator gives **processing time**, not end-to-end latency. A record may take only 2 ms of CPU time yet sit 800 ms in a queue before processing.

### 1.2. Throughput

Throughput is the amount of completed work per unit time. Common measurements include:

- Records/second: records completed per second.
- Events/second: events processed per second.
- Bytes/second: data volume processed.
- Batches/minute or jobs/hour: completed batches or jobs.

Distinguish **input rate** (incoming data rate), **processing rate**, and **output/goodput** (rate of valid published results). A system may ingest 10,000 records/s while committing only 8,000 records/s; the remainder accumulates in backlog or gets dropped.

### 1.3. Result Freshness

Freshness expresses how recently reflected data occurred. When data carries event timestamps, a common measure is the age of the newest event included in the result:

\[
FreshnessLag = t_{now}-t_{event,newest\_included}
\]

Smaller values mean fresher results. For example, if a dashboard refreshes at 10:05 while the newest event in its snapshot has event time 10:00, the snapshot reflects data roughly 5 minutes old at observation time.

Freshness differs from individual record latency. Latency asks "how long did this event take to produce a result?"; freshness asks "how far behind reality is the current result?" If the source stops emitting new events, freshness lag rises even with zero records queued in the pipeline. Distinguish genuinely unchanged data from a disconnected source.

### 1.4. Quick Comparison

| Metric | Question | Common Units | Example |
| --- | --- | --- | --- |
| Latency | How long does a record/request wait for its result? | ms, s, min | p95 latency = 250 ms |
| Throughput | How many records are processed per second? | records/s, MB/s | 20,000 records/s |
| Freshness | How old is the newest data reflected in the result? | ms, s, min | freshness lag = 4 s |

```mermaid
flowchart LR
    EVENT["Event occurs"] --> ARRIVE["Event enters pipeline"]
    ARRIVE --> PROCESS["Queue + processing"]
    PROCESS --> VISIBLE["Result visible"]
    EVENT -.->|"Freshness based on newest event time"| VISIBLE
    ARRIVE -.->|"Latency starts"| VISIBLE
    PROCESS -.->|"Throughput counts completed results over time"| VISIBLE
```

## 2. Decomposing End-to-End Latency

A record passing through a pipeline experiences multiple stages:

\[
L_{e2e}=L_{ingest}+L_{batch}+L_{queue}+L_{process}+L_{transfer}+L_{commit}
\]

Where:

- `L_ingest`: time to receive, decode, and validate input.
- `L_batch`: wait time to fill a batch or trigger a flush timer.
- `L_queue`: time waiting in queues before processing.
- `L_process`: time spent transforming, computing, and joining data.
- `L_transfer`: time transmitting results over channels, brokers, or networks.
- `L_commit`: time for durable writes and making results readable downstream.

This breakdown describes a sequential path. In a DAG with parallel branches, join wait time is generally governed by the slowest branch; you cannot sum every branch's duration as if they executed sequentially.

### 2.1. Stage-by-Stage Latency Example

| Stage | Time |
| --- | ---: |
| Ingest and decode | 4 ms |
| Batch wait | 80 ms |
| Queue wait | 25 ms |
| Processing | 18 ms |
| Result transfer | 7 ms |
| Commit/visible | 6 ms |
| **Total** | **140 ms** |

In this example, optimizing CPU processing from 18 ms to 9 ms trims only 9 ms. If the p95 target is under 100 ms, the 80 ms batch wait is the first thing to examine.

### 2.2. Measuring Latency by Percentiles

Never report only average latency. Latency distributions typically have long tails caused by GC, retries, queue bursts, network hiccups, or skewed keys.

| Metric | Meaning |
| --- | --- |
| p50 | Half of samples have latency at or below this value |
| p90 | 90% of samples have latency at or below this value |
| p95 | 95% of samples have latency at or below this value |
| p99 | 99% of samples have latency at or below this value |
| max | Maximum observed value; sensitive to outliers |

For instance, p50 = 40 ms with p99 = 2,000 ms indicates most requests are fast while a small subset suffers severe delays. For user experience or business deadlines, tail latency often matters more than the mean.

### 2.3. Choosing Accurate Measurement Clocks

- Use monotonic clocks like `System.nanoTime()` for intervals within one process; avoid `currentTimeMillis()` for durations because wall-clock time can jump.
- Use wall-clock/event-time timestamps to tie events to business time, accounting for clock skew across machines.
- Measure at the input boundary and when results are actually committed/visible, not merely when a callback returns.
- Attach trace/correlation IDs to break down a single record's latency across operators.

## 3. Throughput and Bottlenecks

In a sequential pipeline with stages having steady capacities `μ1`, `μ2`, ..., `μn`, long-term throughput is bounded by the slowest stage:

\[
\mu_{pipeline}\leq \min(\mu_1,\mu_2,\ldots,\mu_n)
\]

Scaling a stage horizontally can increase total capacity roughly with worker count under favorable conditions, though partitioning, contention, I/O, and coordination overhead also play a role.

```mermaid
flowchart LR
    SOURCE["Source: 12k/s"] --> A["Decode: 20k/s"]
    A --> B["Enrich: 8k/s"]
    B --> C["Aggregate: 15k/s"]
    C --> SINK["Sink"]
```

In this diagram, `Enrich` is the bottleneck at 8,000 records/s assuming these figures are sustainable capacities in matching units. Raising Decode from 20,000 to 30,000 records/s will not push pipeline throughput past 8,000 records/s. You may need more workers for Enrich, lookup caching, batched enrichment requests, or cheaper per-record logic in that stage.

### 3.1. Input Rate Exceeding Processing Rate

Let:

- `λ`: incoming record rate.
- `μ`: completed processing rate.
- `Q(t)`: backlog at time `t`.

If rates are steady and `λ > μ`, backlog grows roughly as:

\[
Q(t)=Q(0)+(\lambda-\mu)t
\]

For example, a source emits 5,000 records/s while the consumer processes 4,000 records/s. Backlog grows by ~1,000 records/s; after 60 seconds, 60,000 extra records accumulate without backpressure, durable buffering, scaling out, or dropping data.

Larger queues only delay when the queue fills up. They do not increase processing capacity.

### 3.2. Little's Law

In a stable system over matching measurement boundaries:

\[
L=\lambda W
\]

Where:

- `L`: average number of items in the system (waiting and/or in-process depending on boundary).
- `λ`: average throughput through the system.
- `W`: average residence time of an item within that boundary.

For example, a stable system processes 500 records/s with an average of 2,000 records waiting or in flight. Average residence time is approximately:

\[
W=\frac{L}{\lambda}=\frac{2000}{500}=4\text{ s}
\]

Little's Law applies to long-run stable systems; do not use it as a direct predictor for unboundedly growing backlogs or when `L`, `λ`, and `W` are measured at mismatched boundaries.

## 4. How Does Batch Size Affect Latency and Throughput?

Batching groups multiple records into one processing unit, amortizing fixed costs for database calls, network round trips, serialization, or GPU kernels. In return, the first record must wait for subsequent records or a flush timer.

### 4.1. Time to Fill a Batch

Suppose records arrive steadily at `λ` records/second and batches flush at `B` records. The time from the first record to the B-th record is roughly:

\[
T_{fill}\approx\frac{B-1}{\lambda}
\]

Under steady arrival, wait times for records inside the batch are roughly:

\[
\frac{B-1}{\lambda},\frac{B-2}{\lambda},\ldots,0
\]

Average batch accumulation wait time:

\[
W_{batch}\approx\frac{B-1}{2\lambda}
\]

This assumes steady arrival without bursts and timing starting from the first record. If traffic varies, actual accumulation times vary as well.

**Example:** `B=100`, arrival rate `λ=500 records/s`:

- Time to fill the batch is about `99/500 = 0.198 s`.
- Average batching wait is about `99/(2×500) = 0.099 s`.
- The first record waits nearly 198 ms for the batch to fill; the last record barely waits in the accumulation phase.

### 4.2. Flushing by Size or Timeout

Micro-batch systems usually flush upon whichever condition occurs first:

- Batch reaches `maxBatchSize`.
- `maxWait` expires since the first record entered the batch.
- Source or partition signals end-of-stream.
- An explicit business flush signal arrives.

```mermaid
flowchart TD
    IN["Record arrives"] --> ADD["Add to current batch"]
    ADD --> SIZE{"Reached maxBatchSize?"}
    SIZE -->|"Yes"| FLUSH["Flush batch"]
    SIZE -->|"No"| TIMER{"Exceeded maxWait?"}
    TIMER -->|"Yes"| FLUSH
    TIMER -->|"No"| ADD
    FLUSH --> PROCESS["Process batch"]
    PROCESS --> RESET["Start next batch"]
```

A timer bounds how long the first record waits during batching, not full end-to-end latency. After flushing, the batch still waits on queues, workers, I/O, and commits.

### 4.3. Large Batches Amortize Fixed Overhead

Suppose processing a batch of size `B` takes:

\[
T(B)=T_0+B\cdot t
\]

Where `T0` is fixed per-batch overhead and `t` is average per-record cost. Throughput during batch execution is approximately:

\[
Throughput(B)=\frac{B}{T_0+B\cdot t}
\]

As `B` grows, fixed cost spreads across more records so throughput rises toward `1/t`. However, this formula omits accumulation wait, queueing delay, contention, and memory cost; it solely illustrates amortizing setup overhead.

### 4.4. Oversized Batches

Batches that are too large can cause:

- Longer waits for early batch records.
- Larger memory footprints and GC pressure.
- More records retried or reprocessed when one batch fails.
- Longer batch processing times inflating tail latency.
- Fewer batches making load balancing harder when partitions are skewed.

Choose batch size by balancing throughput, latency, freshness, memory, and retry blast radius together.

## 5. Batch, Micro-Batch, and Streaming

| Aspect | Batch | Micro-Batch | Record-at-a-Time Streaming |
| --- | --- | --- | --- |
| Processing unit | Large dataset | Small groups by size/time | Individual record or event |
| Execution trigger | Scheduled or once data is ready | Periodic flush or batch full | On arrival when downstream has demand |
| Typical latency | Higher, depends on schedule and batch size | Moderate/lower than large batch | Can be low, still affected by queues and processing |
| Throughput | High with sequential scans/bulk ops | High via amortized overhead | Can be lower if per-record overhead is high |
| Freshness | Tied to job cadence | Tied to flush cadence | Can be near real-time |
| Memory | Can be large if loading full set | Bounded by batch/queue size | Depends on buffers, state, and in-flight count |
| Errors/retries | Typically per job/partition/batch | Per batch or per record | Typically per record, window, or checkpoint |
| Best suited for | Large reports, periodic ETL, backfills | Near-real-time analytics, efficient ingest | Alerts, interactive events, continuous updates |

Streaming does not automatically mean low latency: operators may wait for windows to close, subscribers may lack demand, or sinks may stall. Batch is not always slow: small continuous batches or event-triggered jobs can deliver solid freshness. Measure the entire pipeline.

### 5.1. Choosing a Model by Requirements

| Problem | Primary Requirement | Starting Approach |
| --- | --- | --- |
| End-of-day financial reports | Completeness, consistency, no per-second updates needed | Daily batch with reconciliation checks |
| Near-real-time revenue dashboard | Freshness of a few seconds, high throughput | Short micro-batches or streaming aggregates |
| Fraudulent transaction detection | Low latency, event-driven evaluation | Streaming with bounded in-flight count and keyed state |
| Multi-month historical backfill | Throughput and per-partition retryability | Parallel batch with resource quotas |
| Search index synchronization | Freshness of a few minutes, bursty load | Size/time micro-batches, durable queue |

## 6. Windowing and Freshness in Streaming

Streaming often aggregates within *windows*. Windows clarify which data is grouped, while also introducing latency waiting for windows to close or late data to arrive.

### 6.1. Tumbling Window

Fixed-size, non-overlapping windows, e.g., total orders per minute:

```mermaid
flowchart LR
    W1["10:00-10:01"] --> R1["Aggregate 1"]
    W2["10:01-10:02"] --> R2["Aggregate 2"]
    W3["10:02-10:03"] --> R3["Aggregate 3"]
```

If results emit only when a 1-minute window closes, an event arriving right at the start of the window waits nearly one full minute for the final aggregate. Events arriving near the end wait less. This latency stems from window semantics, not necessarily slow processing.

### 6.2. Processing Time and Event Time

- **Processing time:** When the engine receives or processes the record.
- **Event time:** When the event occurred according to data timestamps.
- **Ingestion time:** When the system ingested the record, typically stamped at ingress.

With slow networks or delayed source retries, processing time can lag significantly behind event time. Processing-time windows reflect when the system saw the data; event-time windows reflect when the events happened.

### 6.3. Watermarks and Late Data

Watermarks represent the engine's estimate of event-time progress per source rules. Once a watermark passes window end, the engine can emit results per policy. Watermarks do not guarantee zero older events remain; events arriving after the watermark follow allowed lateness, emit corrections/retractions, or route to a late-data branch.

For example, window `10:00–10:01` has 10 seconds of allowed lateness. The engine may wait for the watermark to pass window end plus the grace period before finalizing the final result. Exact emission timing depends on engine, triggers, and settings—it cannot be deduced from window size alone.

### 6.4. Freshness of Aggregates

An aggregate emitted at 10:01:05 might reflect events only up to event time 10:00:50. Freshness lag at emission is roughly 15 seconds, even if processing latency of recently arrived records is very low.

To improve freshness:

- Use shorter windows or triggers emitting partial updates.
- Reduce allowed lateness if business rules accept fewer late corrections.
- Increase processing capacity so watermarks advance faster.
- Monitor source lag and distinguish silent sources from stalled consumers.
- Emit provisional snapshots followed by corrections when late data arrives, if downstream supports updates.

Each option trades off freshness against completeness and update frequency.

## 7. Queueing, Bursts, and Tail Latency

Latency rises sharply as utilization approaches capacity limits. When workers are almost constantly busy, even a small burst builds a long queue.

### 7.1. Utilization

For a single simple worker with arrival rate `λ` and service capacity `μ`, ideal utilization is:

\[
\rho=\frac{\lambda}{\mu}
\]

As `ρ` approaches 1, headroom to absorb variance shrinks. If `ρ > 1` persists, backlogs grow. With multiple workers, capacity depends on total workers and task distribution; this simple formula gives intuition for a single steady server.

### 7.2. Bursts and Buffers

Bounded buffers absorb short bursts. If a source bursts to 4,000 records/s for 5 seconds while the consumer handles 5,000 records/s afterward, a sufficiently sized queue absorbs the spike and drains afterward. If a source sustains 6,000 records/s against a 4,000 records/s consumer, the queue grows continuously.

Backpressure throttles sources when downstream slows. Durable queues/logs hold backlogs over longer durations, requiring retention, disk quotas, and policies when consumer lag grows excessive.

### 7.3. Why Does p99 Spike Before Throughput Drops?

Near saturation, some requests hit deeper queues or retries, driving tail latency up before average throughput visibly falls. Watching only aggregate throughput misses early overload warnings. Monitor p50/p95/p99, queue depth, oldest pending age, error/retry rates, and resource utilization together.

## 8. Designing SLAs/SLOs for Batch and Streaming

Saying "near real-time" is not concrete enough. Translate it into measurable targets.

Example SLOs for a dashboard pipeline:

| Indicator | Sample Target | Measurement |
| --- | --- | --- |
| End-to-end latency | p95 under 3 seconds | Event arrival until snapshot visible |
| Freshness lag | p95 under 5 seconds | Now minus newest event time in snapshot |
| Throughput | 20,000 events/s sustained | Valid events committed per second |
| Backlog | No sustained growth under target load | Queue depth and consumer lag |
| Completeness | Zero lost events within committed scope | Offset/count/checkpoint reconciliation |

These figures are examples only. Real SLAs/SLOs must match user needs, infrastructure capacity, and cost. If required throughput exceeds sustainable capacity, latency and freshness eventually degrade or the system must apply backpressure/overflow policies.

### 8.1. Do Not Substitute One SLO for All Others

- Good p95 latency does not guarantee good freshness if the source stops sending data.
- Good freshness on the latest snapshot does not guarantee historical events were processed completely.
- High throughput does not guarantee durable commits; metrics might count only records read or emitted.
- Low backlog does not mean a healthy pipeline if the source is dropping or rejecting data.

Instrument **received**, **processed**, **emitted**, **committed**, and **visible** separately so you know which stage metrics describe.

## 9. Java 17: Measuring Latency, Throughput, and Freshness

The following example simulates a sequential pipeline. Each sample records:

- `eventTime`: when the event occurred on the wall clock.
- `receivedNanos`: in-process receipt timestamp.
- `visibleNanos`: in-process publication timestamp.

Durations use `System.nanoTime()`; freshness uses event timestamps and wall-clock time. In distributed systems, clocks across machines must be synchronized or paired with watermarks/offsets to interpret freshness reliably.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class PipelineMetricsDemo {
    record Sample(
        String id,
        Instant eventTime,
        long receivedNanos,
        long visibleNanos
    ) {}

    static double percentileMs(List<Long> values, double percentile) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("No samples");
        }
        List<Long> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = (int) Math.ceil(percentile * sorted.size()) - 1;
        index = Math.max(0, Math.min(index, sorted.size() - 1));
        return sorted.get(index) / 1_000_000.0;
    }

    static void report(
        List<Sample> samples,
        long measurementStart,
        long measurementEnd
    ) {
        List<Long> latencyNanos = samples.stream()
            .map(s -> s.visibleNanos() - s.receivedNanos())
            .toList();

        double elapsedSeconds =
            (measurementEnd - measurementStart) / 1_000_000_000.0;
        double throughput = samples.size() / elapsedSeconds;

        Instant newestIncludedEvent = samples.stream()
            .map(Sample::eventTime)
            .max(Instant::compareTo)
            .orElseThrow();
        long freshnessMs = Duration.between(
            newestIncludedEvent, Instant.now()).toMillis();

        System.out.printf("records=%d%n", samples.size());
        System.out.printf("throughput=%.1f records/s%n", throughput);
        System.out.printf("latency p50=%.2f ms%n", percentileMs(latencyNanos, 0.50));
        System.out.printf("latency p95=%.2f ms%n", percentileMs(latencyNanos, 0.95));
        System.out.printf("latency p99=%.2f ms%n", percentileMs(latencyNanos, 0.99));
        System.out.printf("freshness lag=%d ms%n", freshnessMs);
    }

    public static void main(String[] args) throws InterruptedException {
        List<Sample> samples = new ArrayList<>();
        long start = System.nanoTime();

        for (int i = 1; i <= 100; i++) {
            Instant eventTime = Instant.now();
            long received = System.nanoTime();

            // Simulate work; replace with real pipeline processing.
            Thread.sleep(1);

            long visible = System.nanoTime();
            samples.add(new Sample("E-" + i, eventTime, received, visible));
        }

        long end = System.nanoTime();
        report(samples, start, end);
    }
}
```

Run on JDK 17 or newer:

```bash
javac PipelineMetricsDemo.java
java PipelineMetricsDemo
```

Numbers vary by machine and load. This measures simulated throughput from start until all 100 records finish, per-record latency from receipt to visibility, and freshness based on the newest event time in the output set.

**Limitations:** This uses a single thread and `Thread.sleep` to demonstrate calculations, not as a benchmark. `eventTime` and `Instant.now()` share the same process wall clock; when event timestamps originate on other hosts, clock skew distorts freshness. Never use sample runs like this to size production capacity.

## 10. Java: Collecting Micro-Batches by Size or Timeout

The following snippet illustrates pulling a batch from a bounded queue. A batch completes upon reaching `maxBatchSize` or after `maxWait` from taking the first item. `BlockingQueue.put()` on the producer waits when the queue fills, creating in-process backpressure.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;

public class MicroBatchCollector {
    record Event(String id, long payloadBytes) {}

    static List<Event> nextBatch(
        BlockingQueue<Event> queue,
        int maxBatchSize,
        Duration maxWait,
        BooleanSupplier producerFinished
    ) throws InterruptedException {
        if (maxBatchSize <= 0 || maxWait.isNegative() || maxWait.isZero()) {
            throw new IllegalArgumentException("Invalid batch policy");
        }

        Event first = queue.poll(100, TimeUnit.MILLISECONDS);
        if (first == null) {
            return List.of();
        }

        List<Event> batch = new ArrayList<>(maxBatchSize);
        batch.add(first);
        long deadline = System.nanoTime() + maxWait.toNanos();

        while (batch.size() < maxBatchSize && !producerFinished.getAsBoolean()) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                break;
            }
            Event next = queue.poll(remaining, TimeUnit.NANOSECONDS);
            if (next == null) {
                break;
            }
            batch.add(next);
        }

        return List.copyOf(batch);
    }
}
```

This provides only the batch-collection helper; callers must loop on `nextBatch`, process returned batches, and manage producer lifecycle. Once the producer finishes, callers must drain any events remaining in the queue before stopping the consumer. If the producer finishes mid-batch, `producerFinished` lets the collector avoid waiting out the rest of `maxWait` when no more events will arrive.

In production, add total batch byte limits, sink exception handling, batch/record retries, explicit shutdown signals, and metrics for actual batch size, batch wait time, queue depth, and flush reasons.

## 11. How to Choose Batch Size and Flush Interval

A practical procedure:

1. Define latency/freshness SLOs and target throughput.
2. Measure average arrival rates, bursts, and payload sizes.
3. Estimate batch accumulation time from `B` and `λ`.
4. Measure batch processing times across multiple sizes; never assume throughput scales linearly forever.
5. Select `maxBatchSize` and `maxWait` to bound both latency and memory.
6. Check p95/p99 under slow sinks, near-full queues, and retries.
7. Measure freshness by event time/offset rather than just flush timestamp.
8. Test with bursts, silent sources, late data, and restarts.

### 11.1. Batch Size Balancing Example

Suppose:

- Average source rate is 2,000 records/s.
- Target batch size is 200 records.
- Average batch processing time is 30 ms.
- Fixed per-batch overhead is already optimized.

Steady-rate fill time for 200 records is approximately:

\[
T_{fill}=\frac{199}{2000}=99.5\text{ ms}
\]

Average accumulation wait is ~49.75 ms. With 30 ms processing time, minimum latency for the first record already sits near 129.5 ms before adding queueing, transfer, and commit times. If the p95 SLO is 100 ms, batch size 200 may miss it despite high batch processing throughput.

You can shrink batch size, shorten the flush timer, or use record-level streaming for latency-sensitive paths. Another option is splitting paths: alerts travel via streaming while reports run via batch.

## 12. Common Pitfalls When Reading Metrics

| Misconception | Why It Is Wrong | How to Measure Properly |
| --- | --- | --- |
| High throughput means low latency | Large batches process quickly yet force items to wait while filling | Measure per-record latency and batch wait |
| Low latency means good freshness | Source may stop sending or data may already be old before ingest | Monitor event-time lag and source health |
| Low queue depth means healthy pipeline | Producers might be rejecting or failing to emit data | Cross-check input, output, error, and drop counts |
| Low average means every request is fast | Tail latency may still be very high | Track p50/p95/p99 and max |
| Flush interval equals end-to-end latency | Queues, processing, and commits follow after flush | Measure arrival to visible |
| Emitted record count equals durable records | Sink may not have committed or transaction failed | Track committed/visible records separately |
| Current watermark means no more late events | Watermarks estimate progress per policy | Track late events and corrections |
| Larger batches always increase throughput | Memory, GC, retry cost, and tail latency can worsen | Benchmark multiple batch sizes under realistic load |

## 13. Operational Observability and Load Testing

A batch/stream dashboard should include:

| Metric | Purpose |
| --- | --- |
| `input_records_total` | Total records received |
| `processed_records_total` | Records processed |
| `committed_records_total` | Records durably committed |
| `records_per_second` | Throughput per stage and whole pipeline |
| `end_to_end_latency` | Latency from input to visible |
| `queue_wait_seconds` | Time spent waiting in queues |
| `batch_wait_seconds` | Time spent waiting to fill batches |
| `batch_size` | Actual batch size |
| `batch_flush_total{reason}` | Flushes by size, timer, or end-of-stream |
| `queue_depth` | Current backlog |
| `oldest_pending_age` | Age of oldest queued record |
| `freshness_lag_seconds` | Event-time lag of newest reflected data |
| `watermark_lag_seconds` | Watermark lag per engine definition |
| `late_records_total` | Late-arriving records |
| `retry_total` / `dropped_total` | Retry volume and data loss |

Metric names here are suggestions; standardize to your actual platform. Avoid high-cardinality labels such as unique `eventId` or `requestId`; use logs/traces for per-record identifiers.

### 13.1. Test Scenarios

- **Steady state:** Source emits steadily at target rate; verify throughput, p95/p99, and freshness.
- **Burst:** Short spike in arrival rate; verify buffers absorb spikes and drain backlogs afterward.
- **Sustained overload:** `λ > μ`; verify backpressure, rejections, or durable spilling adhere to contract.
- **Low traffic:** Below batch size; verify flush timers bound waiting time.
- **Slow sink:** Increase commit latency; inspect queue depth and freshness lag.
- **Late data:** Emit records with old event times past watermark; check correction/late-data policy.
- **Restart:** Stop and restart workers; check buffered batches, checkpoints, and duplicates.
- **Skew:** One key receives far more traffic than others; check partitions and tail latency.

## 14. Practice Exercises

### Exercise 1: Distinguishing Three Metrics

A dashboard refreshes at 10:05:00. The newest event in its snapshot has event time 10:04:52. An event `E-77` occurred at 10:04:50 and its result became visible at 10:04:53.

1. What is `E-77`'s latency from event time to visibility?
2. What is the snapshot's freshness lag at 10:05:00?
3. Why do these two numbers differ?

### Exercise 2: Computing Batch Wait

Records arrive steadily at 400 records/s. Batch size is 80.

1. Roughly what is the maximum batch fill time from the 1st record to the 80th?
2. Roughly what is the average accumulation wait time inside the batch?
3. If the end-to-end p95 SLO is 100 ms, should batch size 80 be reconsidered? Why?

### Exercise 3: Throughput and Backlog

A pipeline receives 3,500 records/s and processes 3,000 records/s. The queue starts empty and rates hold steady for 2 minutes.

1. By how many records/s does the backlog grow?
2. After 2 minutes, roughly how many records are queued?
3. List three ways to handle this and their trade-offs.

### Exercise 4: Little's Law

A stable pipeline has throughput of 250 records/s and an average of 1,500 records waiting or in-process within the measured boundary.

1. What is the approximate average residence time?
2. If throughput stays constant while records in the system double, how does average residence time change?
3. Why should the formula not be applied directly to a system with continuously growing backlogs?

### Exercise 5: Choosing Batch, Micro-Batch, or Stream

Recommend a model for three requirements:

1. A reconciliation report needing complete data, runnable nightly.
2. A dashboard updating within 5 seconds at tens of thousands of events per second.
3. Fraud alerts needing decisions within a few hundred milliseconds.

Explain how to measure latency, throughput, and freshness in each case.

### Exercise 6: Watermarks and Late Data

An event-time window ends at 10:01. Results emit at 10:01:08. A record with event time 10:00:55 arrives at 10:01:12.

1. Why might this record be considered a late event?
2. How can the already-emitted result be handled?
3. Does the watermark guarantee no older records remain?

### Reference Answers

- **Exercise 1:** `E-77`'s latency is 3 seconds. Snapshot freshness lag is 8 seconds. Latency measures a specific event from occurrence to visibility; freshness measures the age of the newest reflected event in the snapshot at observation time.
- **Exercise 2:** `T_fill ≈ (80-1)/400 = 197.5 ms`; average accumulation wait is ~`98.75 ms`. Average accumulation wait alone nearly hits the 100 ms SLO and the first record waits ~197.5 ms, so batch size 80 fails a sub-100 ms p95 end-to-end SLO; shrink the batch or set an earlier flush timer.
- **Exercise 3:** The gap is 500 records/s; after 120 seconds, backlog grows by ~60,000 records. Options: backpressure the source (retains data but increases wait), scale/optimize consumers (costs resources), or spill to durable storage (needs retention and lag handling). Larger RAM queues only delay filling up.
- **Exercise 4:** `W=L/λ=1500/250=6 seconds`. If `L` doubles with constant throughput and stability holds, average `W` roughly doubles to 12 seconds. When backlogs grow unstably, Little's Law steady-state assumptions break down for direct forecasting.
- **Exercise 5:** (1) Nightly batch; measure job completion time, committed records, and freshness relative to data cutoff. (2) Short micro-batches or streaming aggregates; measure p95 latency, event-time freshness lag, and sustained throughput. (3) Record-level streaming with bounded queues/concurrency; measure p95/p99 from event arrival to visible decision and monitor backlog.
- **Exercise 6:** The record's event time belongs to a closed window and arrived after emission, making it a late event. The engine can drop it, send it to a late-data stream, or emit a correction/retraction depending on allowed lateness. Watermarks estimate event-time progress and never strictly guarantee no older events exist.

## Summary

Latency measures how long a record takes to produce a result; throughput measures completed work per unit time; freshness measures how recent the data reflected in current results is. Large batch sizes can boost throughput by amortizing fixed overhead at the cost of accumulation wait and memory; streaming reduces waiting yet remains subject to queues, windows, backpressure, and sink latency. To choose the right model, measure percentile end-to-end latency, committed throughput, event-time/offset freshness, and backlog together. Clear SLOs, bounded buffers, and steady-state/burst/overload testing keep pipelines meeting both speed and freshness targets.
