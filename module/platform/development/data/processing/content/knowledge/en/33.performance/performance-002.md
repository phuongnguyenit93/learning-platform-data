# Distinguishing Processing Throughput from Output Publication Rate

## 1. Two performance questions that are not the same

In the **DATA_PROCESSING** module, a data pipeline may include **normalization, filtering, transformation, joining, grouping, and aggregation** using Java Collections and the Stream API. When evaluating performance, we must distinguish two questions:

1. **How much data can the pipeline process over a period of time?** This is a question about **processing throughput** (*processing throughput*).
2. **How many published results do users or downstream systems see during that period?** This is a question about **output publication rate** (*output publication rate*, also called *emission rate* or *sink output rate*, depending on the measurement boundary).

They are **not the same measurement**. A pipeline can process 200 transactions/second yet publish only 6 aggregated records per minute; that is completely normal if business rules require **one result per region after closing a one-minute window**. Conversely, a `flatMap` operation can produce multiple outputs from a single input record, making the output record rate **higher** than the input record throughput.

The key is to define the **counting unit, observation interval, the point considered "processed," and the point considered "published."** Without agreeing on these four elements, comparing two numbers on a dashboard easily leads to wrong decisions.

### Lesson objectives

After this lesson, you will be able to:

- Distinguish `input rate`, `processing throughput`, `result production rate`, `publication rate`, and `end-to-end latency`.
- Explain the impact of `filter`, `flatMap`, `groupingBy`, joins, batching, and windows on output record counts.
- Design metrics to identify bottlenecks in the **processing phase** vs. the **publication/sink-write phase**.
- Measure both rates in Java, distinguishing handled records, dropped records, and sink-acknowledged results.
- Verify behavior in **batch, streaming, and distributed systems**, including retries, duplicates, backpressure, and late data.

## 2. Defining metrics and measurement units

Suppose we observe the system over the interval `[t1, t2)` of length `Δt` in seconds. For *cumulative counters*, use the counter increment over that interval:

\[
\text{processing throughput}
=\frac{\Delta\,\text{handled input records}}{\Delta t}
\quad\text{(input records/second)}
\]

\[
\text{publication rate}
=\frac{\Delta\,\text{acknowledged output records}}{\Delta t}
\quad\text{(output records/second)}
\]

These are **two different record types**. Specify concrete units, such as `source-record/s` and `published-aggregate/s`, rather than writing a vague `records/s`.

| Metric | Question | Suggested unit |
| --- | --- | --- |
| **Input arrival rate** | How many records arrive or are received? | `source-record/s` |
| **Processing throughput** | How many input records have been processed to a success or policy-rejected state? | `handled-source-record/s` |
| **Valid/accepted rate** | How many valid records continue past validation? | `accepted-record/s` |
| **Result production rate** | After filtering, joining, grouping, and windowing, how many results are ready to be written? | `result-record/s` |
| **Publication attempt rate** | How many attempts are made to send results to the sink? | `send-attempt/s` |
| **Acknowledged publication rate** | How many output records are acknowledged by the sink at the specified level? | `acknowledged-output-record/s` |
| **Publication batch rate** | How many output batches are sent? | `batches/s` |
| **Published bytes rate** | How many bytes of data does the system publish? | `bytes/s` |

**"Processed" needs a clear contract.** For instance, an invalid record that has been validated and routed to an error stream may count as *handled*, though not *accepted*. An in-progress, timed-out, or failed task should not be counted as successfully processed. Do not use the invocation count of `map` to represent the number of completed business events.

Similarly, **"published" should not be equated with merely calling `send()`**. Calling send, buffering, broker acknowledgment, database commit, and end-user visibility are different milestones. Choose and name the exact measurement boundary.

### Relationship to latency

Throughput and publication rate are **count-over-time** measurements. **Latency** measures the time an element or result spends traversing the system:

\[
\text{end-to-end latency}
=t_{\text{visible output}}-t_{\text{input arrival}}
\]

For an output aggregated across multiple records, specify the input timestamp reference: the earliest record in the window, the window close time, or the time enough data has arrived for the result to be considered final. A latency metric without defined anchor points is very hard to compare across pipelines.

## 3. Example: processing 200 orders/second while emitting only 6 results/minute

A system collects order events and aggregates revenue across **6 regions**, closing once per minute:

- Receives and processes **12,000 valid events in 60 seconds**.
- Each region gets one total-revenue record for the one-minute window.
- Once the window qualifies to close, it emits **6 aggregated records** instead of emitting per-order results.

When observed in steady state across multiple windows over the same 60-second interval:

| Measure | Count in 60 seconds | Average rate |
| --- | ---: | ---: |
| Handled input records | 12,000 | 200 source records/second |
| Published aggregated records | 6 | 0.1 aggregated records/second |

**Do not conclude the pipeline is 2,000 times slower** because `200 / 0.1 = 2,000`. That ratio only reflects **2,000 input records per aggregated result on average**, not a speed ratio or CPU utilization.

```mermaid
flowchart LR
    A["12,000 events / 60 seconds"] --> B["Normalize and filter"]
    B --> C["Aggregate across 6 regions"]
    C --> D["Hold state in 60-second window"]
    D --> E["Window ready to publish"]
    E --> F["6 results / window"]
    F --> G["Sink acknowledgment"]
```

The example above simplifies finalization timing: in an **event-time** system with late events, results may be published after the window ends plus a grace/watermark delay. During the first startup minute, there may be **no final results yet**; therefore, do not infer steady-state rate from an overly short observation window.

**Another case:** if the system emits updated revenue totals **after every event**, it may publish many update records for the same region within a single window. Output record count increases, yet **source data processing throughput** may not have changed. Distinguish **intermediate updates** from **final window results**.

## 4. Output record count depends on transformations

A Data Processing pipeline can change the number of records between steps. That is a **semantic property**, not inherently good or bad performance.

| Operation | Output count relative to input | Example |
| --- | --- | --- |
| One-to-one `map` | Usually equal to valid input count | Normalize region name |
| `filter` | Equal or fewer | Keep only paid orders |
| `flatMap` | Can be fewer, equal, or more | One order expands into multiple line items |
| `distinct` / deduplication | Equal or fewer | Remove duplicates by defined key |
| `groupingBy` | One result per group key at close time | 10,000 orders → 6 region groups |
| One-to-one join | Row count depends on join type and key match | Enrich with customer code |
| One-to-many join | Can multiply rows | One order joined with multiple detail lines |
| Windowed aggregation | Depends on keys, window count, update policy | 6 regions × 24 windows |
| Batch publication | Sink call count may drop, yet output record count need not drop | 1 send call containing 1,000 results |

For `flatMap`: a system processing **100 orders/second**, each with exactly **3 line items**, can produce **300 line items/second**. `output records/s` exceeding `input records/s` is normal; it does not prove faster processing in terms of completion time.

Conversely, if 20% of corrupted events are filtered out, `handled rate` may remain 200/s while `accepted rate` drops to 160/s. This matters when monitoring quality: **a fast pipeline that drops data incorrectly is not a good pipeline**.

### Do not confuse result count with write call count

A batch of 1,000 records sent to a sink in **one API call** corresponds to:

- 1 send/batch (*batch call*),
- 1,000 output records,
- a byte volume depending on serialization size,
- 1 or more acknowledgments/commits depending on the API.

Therefore, measure **calls/s, records/s, and bytes/s** separately. Optimizing batching can reduce call overhead without reducing the actual number of published results.

## 5. Which stage is the bottleneck?

Picture a pipeline with five measurement boundaries:

```mermaid
flowchart LR
    S["Source"] -->|arrival| Q1["Input queue"]
    Q1 -->|handling| P["Parse / filter / join / aggregate"]
    P -->|result ready| Q2["Result queue"]
    Q2 -->|send| O["Sink / output"]
    O -->|ack / commit| V["Published results"]
```

There are at least three distinct situations:

1. **Source faster than processing:** incoming data grows while `handled-source-record/s` cannot keep up; input queue, consumer lag, or wait time increases.
2. **Processing faster than output emission:** `results ready` rises while sink acknowledgment rate stays low; output queue and publication latency grow.
3. **Low output due to aggregation/filtering:** the processor does not build up queues, the sink is healthy, yet published results are few by design; this is not a bottleneck.

**Do not subtract `processing throughput - publication rate` to calculate backlog**, because the two rates use **different units**.

If the input queue is measured in **source records**, we can write a balance equation in the same counting domain:

\[
Q_{\text{input}}(t_2)
=Q_{\text{input}}(t_1)
+N_{\text{enqueued input}}
-N_{\text{dequeued input}}
\]

If the output queue is measured in **results awaiting publication**:

\[
Q_{\text{output}}(t_2)
=Q_{\text{output}}(t_1)
+N_{\text{results enqueued}}
-N_{\text{results removed}}
\]

**Note:** "removed from queue" differs from "sink-acknowledged." For systems tracking *in-flight* results, also measure records dequeued but not yet acked. When retries, duplicate writes, or lost acks occur, use counter definitions that reflect true state rather than merely counting function calls.

In steady state, Little's Law can check the approximate relationship `L = λ × W` between average work items in a system, entry/exit rate, and average residence time, **when all three quantities are measured on the same work unit and boundary** and stability assumptions hold. Do not directly combine `input-record/s` with the latency of an aggregated record to infer the number of orders in a queue.

## 6. Java 11 example: measuring processing separately from result publication

The following is a **self-contained Java 11+ program** using only the JDK. It reads a small CSV list, normalizes and aggregates revenue by region, then publishes **one result per region** to an in-memory sink.

To avoid conflating the two stages:

- `received`: number of source rows pulled for processing.
- `handled`: number of rows that reached a final **accepted** or **rejected** decision under the example's rules.
- `accepted` / `rejected`: valid / dropped row counts.
- `resultsReady`: number of aggregated records formed.
- `publishedAcked`: number of results acknowledged as received by the example sink.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class ProcessingVsPublishingDemo {
    static final class Metrics {
        long received;
        long handled;
        long accepted;
        long rejected;
        long resultsReady;
        long publishedAcked;
    }

    interface OutputSink {
        // Returns only after the sink acknowledges per its contract.
        void publishAndAwaitAck(String region, long total) throws Exception;
    }

    static final class InMemorySink implements OutputSink {
        final Map<String, Long> values = new TreeMap<>();

        @Override
        public void publishAndAwaitAck(String region, long total) {
            values.put(region, total);
            // "Ack" here only means successful receipt in RAM,
            // not durable persistence to a DB/Kafka.
        }
    }

    static Map<String, Long> process(
            List<String> sourceRows, Metrics metrics) {
        Map<String, Long> totals = new TreeMap<>();

        for (String row : sourceRows) {
            metrics.received++;

            try {
                String[] fields = row.split(",", -1);
                if (fields.length != 2 ||
                        fields[0].trim().isEmpty()) {
                    throw new IllegalArgumentException("Bad CSV");
                }

                String region = fields[0]
                        .trim().toUpperCase(Locale.ROOT);
                long amount = Long.parseLong(fields[1].trim());
                if (amount < 0) {
                    throw new IllegalArgumentException("Negative amount");
                }

                totals.merge(region, amount, Math::addExact);
                metrics.accepted++;
            } catch (IllegalArgumentException badRecord) {
                // Illustrative policy: drop identifiable malformed records;
                // real systems need logging/quarantine with source IDs.
                metrics.rejected++;
            }

            // Processing finished under one of the two decisions above.
            metrics.handled++;
        }

        metrics.resultsReady = totals.size();
        return totals;
    }

    static void publish(
            Map<String, Long> results, OutputSink sink, Metrics metrics)
            throws Exception {
        for (Map.Entry<String, Long> result : results.entrySet()) {
            sink.publishAndAwaitAck(result.getKey(), result.getValue());
            // Increment only after the sink call acknowledges.
            metrics.publishedAcked++;
        }
    }

    static double perSecond(long count, long elapsedNanos) {
        return elapsedNanos <= 0
                ? Double.NaN
                : count * 1_000_000_000.0 / elapsedNanos;
    }

    public static void main(String[] args) throws Exception {
        List<String> input = Arrays.asList(
                "HN,120", "HCM,80", "hn,50", "DN,40",
                "HCM,20", " HN ,30", "BROKEN");

        Metrics metrics = new Metrics();
        InMemorySink sink = new InMemorySink();

        long processStart = System.nanoTime();
        Map<String, Long> results = process(input, metrics);
        long processEnd = System.nanoTime();

        publish(results, sink, metrics);
        long publishEnd = System.nanoTime();

        System.out.printf(Locale.ROOT,
                "received=%d handled=%d accepted=%d rejected=%d%n",
                metrics.received, metrics.handled,
                metrics.accepted, metrics.rejected);
        System.out.printf(Locale.ROOT,
                "resultsReady=%d publishedAcked=%d%n",
                metrics.resultsReady, metrics.publishedAcked);
        System.out.println("sink=" + sink.values);

        System.out.printf(Locale.ROOT,
                "processing=%.2f source-record/s%n",
                perSecond(metrics.handled, processEnd - processStart));
        System.out.printf(Locale.ROOT,
                "publishing=%.2f output-record/s%n",
                perSecond(metrics.publishedAcked, publishEnd - processEnd));
    }
}
```

**Expected counter values:**

```text
received=7 handled=7 accepted=6 rejected=1
resultsReady=3 publishedAcked=3
sink={DN=40, HCM=100, HN=200}
```

The two rate lines are **host-specific measurements**, with no fixed numeric answer. With only seven rows and an in-memory sink, JIT overhead, class initialization, GC, and clock resolution easily dominate the arithmetic. **Do not use this tiny example as a benchmark or SLA.** It only demonstrates counter placement and timing.

### Analyzing the measurement boundaries

1. Seven rows are received and all reach a policy outcome: six valid rows and one malformed row dropped.
2. The six valid rows aggregate into three keys `DN`, `HCM`, `HN`; hence `resultsReady = 3`.
3. One call to `publishAndAwaitAck` corresponds to one grouped result, three calls total. The counter increments **after** the sink returns.
4. `processEnd - processStart` is the processing-phase duration; `publishEnd - processEnd` is the publication-phase duration. The two rates **use different time intervals** and **different units**, so do not subtract them to infer bottlenecks.
5. For an operations dashboard, take increments of **cumulative counters over the same time window**, such as every 60 seconds; record per-stage latency separately.

For a real sink, `publishAndAwaitAck` might correspond to **awaiting a Kafka producer acknowledgment**, a database commit, or an API confirmation, depending on the defined contract. `InMemorySink` **has no durability guarantee**, as data is lost if the process exits. Do not equate an in-memory success call with data being visible to end users.

### What the example leaves unaddressed

- The CSV parser handles only two simple columns and does not handle commas inside quoted values.
- Dropped records are not written to an error channel or tracked with provenance; production systems need clear IDs and handling policies.
- `Math.addExact` fails aggregation on `long` overflow. That case **differs** from invalid input data droppable by policy; it must not be silently treated as valid.
- Plain `long` counters are safe only in this sequential example. When multiple workers update concurrently, use thread-safe counters (such as `LongAdder`) or a metrics framework; avoid treating `volatile long++` as atomic.
- If the sink fails midway, `publishedAcked` counts only acknowledgments received prior to failure; some results may be in an **unknown commit state**, requiring retry/idempotency handling.

## 7. Measuring rates properly in a real system

### 7.1. Use consistent time windows and units

In production, expose metrics as **cumulative counters** and compute `rate` from increments over an appropriate observation window. For example:

```text
input_received_total
source_records_handled_total
source_records_accepted_total
source_records_rejected_total
aggregate_results_ready_total
output_send_attempts_total
output_records_acked_total
output_batches_acked_total
output_bytes_acked_total
```

These are **naming suggestions**, not built-in metrics automatically provided by every framework. Label pipeline, stage, partition/instance when needed, error type, and result version clearly. Do not attach record IDs with huge value counts (*high-cardinality labels*), which can overload the monitoring system.

With two samples taken 60 seconds apart:

```text
handled input counter:     120000 -> 132000
acked output counter:        8000 ->   8006

processing throughput = (132000 - 120000) / 60 = 200 input-record/s
publication rate     = (  8006 -   8000) / 60 = 0.1 output-record/s
```

In this example, the count difference reflects a pipeline aggregating many records into a few output records; it is not evidence of a sink bottleneck. To detect bottlenecks, also observe **ready-but-waiting results**, unacked in-flight records, and ack latency.

### 7.2. Tracking latency and data freshness

| Metric | Meaning |
| --- | --- |
| **Processing latency** | Time an input record spends passing through computation steps |
| **Queue wait time** | Wait time before a worker begins processing |
| **Publication latency** | Time from result readiness until sink acknowledgment |
| **End-to-end latency** | Time from the chosen input milestone until the result meets publication criteria |
| **Output freshness/staleness** | How recent the underlying data represented by currently visible results is |
| **Consumer/source lag** | Read or processing lag behind the source, if the source exposes offsets/lag |
| **Window completeness** | Whether a window has enough data per watermark/grace or closing criteria |
| **Rejected/retried records** | How many records failed or required resending |

**Publication latency** and **data freshness** are not quite the same. A sink may acknowledge very quickly yet receive reports only once every 24 hours, leaving visible user data stale. Conversely, a system may emit frequent temporary updates while final-result publication latency is long due to waiting for late events.

Measuring p50/p95/p99 latencies exposes the "slow tail" hidden by averages. Separate **CPU processing**, **I/O wait**, **queue wait**, **sink write/ack**, and **window close wait** instead of measuring only one final span.

### 7.3. Distinguishing sent, acked, durable, and visible

In asynchronous write systems:

```text
Result ready
   -> send() called
   -> client buffer/queue accepts
   -> broker or server acknowledges
   -> data committed/persisted per contract
   -> queries or users see it
```

These milestones do not always happen simultaneously. For example, the Kafka producer API may return a Future immediately upon calling send; you must wait for the Future/callback to succeed to have **broker acknowledgment** under your config. Whether querying users see the result further depends on downstream consumers, target systems, caches, transactions, or indexes.

The definition of `output_records_acked_total` must specify **which system's ack**; if the SLA requires data to be visible on a dashboard, an ack metric for writing to an intermediate topic is insufficient.

## 8. Batch, streaming, and publication windows

### 8.1. Batch: compute first, write later

A batch job processes 10 million records in 100 seconds, then takes 20 seconds to write 100,000 results. You can report:

- **Processing-phase throughput:** `10,000,000 / 100 = 100,000` source records/second.
- **Publication rate during write phase:** `100,000 / 20 = 5,000` results/second.
- **End-to-end duration:** roughly 120 seconds if the two phases are sequential, excluding setup and other steps.

The rate of `5,000` results/second does not prove the sink is faster or slower than the computation step. To evaluate bottlenecks, measure source/sink costs on the **same work unit** or evaluate against the overall job's time budget/SLA.

### 8.2. Streaming: final results may arrive at window boundaries

In a streaming pipeline, **processing throughput** can update every second as workers continuously process events. However, **final output publication rate** may arrive in bursts at window-close boundaries:

```text
Time:                  10:00 ------ 10:01 ------ 10:02 ------ 10:03
Events processed:      continuous -- continuous -- continuous -- continuous
Intermediate results:  updated per policy (possibly unemitted)
Final window results:             [6]           [6]           [6]
```

With event time, an event with `eventTime=10:00:45` arriving at 10:01:10 may update the 10:00–10:01 window, depending on watermark/grace. Thus, state clearly whether the dashboard counts **intermediate updates** or **finalized results**.

Java `Stream.collect(groupingBy(...))` over a finite batch typically returns results only at the **terminal operation** once the pass completes, with no built-in mechanism to emit event-time updates or manage continuous state/windows. With Kafka Streams, Flink, or Spark Structured Streaming, configure time semantics, state, emission triggers, and checkpointing according to the engine.

### 8.3. Distributed: per-partition publication or single global output

An engine may process fast across 20 workers yet require a shuffle to merge data for a handful of keys. If all final results must be written through **a single sink or single partition**, publication rate can be capped despite high aggregate processing throughput.

Conversely, multiple partitions can emit results in parallel. **Cluster-wide total rate** must be summed from non-overlapping counters accounting for retries and task attempts; do not simply take one worker's throughput and multiply by worker count when load is skewed.

## 9. Backpressure: throttling input based on whole-pipeline capacity

If incoming data keeps rising while publication is slow, ready results can accumulate in RAM. Ignoring queues only makes the system "appear fast" for a while before running out of memory, timing out, or losing data.

A load-throttled design:

```mermaid
flowchart LR
    A["Source: pausable / rate-limited"] --> Q["Bounded input queue"]
    Q --> P["Processing workers"]
    P --> R["Bounded result queue"]
    R --> S["Sink with bounded in-flight count"]
    R -. "Full" .-> B["Slow consumption / signal overload"]
    B -.-> A
```

Measures to consider:

1. **Bounded queue:** cap memory when upstream produces faster than downstream consumes.
2. **In-flight limit:** limit unacked Futures/requests, e.g., using a `Semaphore` or connection pool.
3. **Backpressure/pause:** slow reads or pause consuming from the source when the sink falls behind, matching source capabilities.
4. **Batching:** sending in batches can raise sink records/s, but measure its impact on the last record's latency and partial failures.
5. **Load partitioning:** add workers/partitions if the bottleneck truly scales horizontally, avoiding hot keys.
6. **Bounded retries:** apply backoff, idempotency, and dead-letter/quarantine where appropriate; never retry infinitely.

**Important:** if the system aggregates 2,000 records into one result, you cannot take `2,000 input-record/s` and expect the sink to write `2,000 output-record/s`. Compute the **ready-result production rate** and compare it against the **sink service rate for the same result type** to evaluate the output queue.

## 10. Errors, retries, and publication metric correctness

A processed result can be:

- sent but not yet acked;
- received by the sink while the client times out, leaving ack status unknown;
- retried and written twice if the sink is not idempotent;
- committed yet not visible in the query layer;
- rejected by output acceptance rules.

When retries exist, distinguish:

\[
\text{send attempts} \ne \text{unique acknowledged results}
\]

If the same result is sent three times due to timeouts, `send_attempts_total` may increase by three, yet **unique business results** remain one. If a distributed engine reruns a task, attempt-level "processed" counters can also increase without changing the number of unique business events handled.

Therefore, maintain:

- **attempts**, **successful acknowledgments**, and **failures** counters;
- result identifiers (e.g., `windowStart + region + reportVersion`) to support upserts/deduplication;
- commit or checkpoint state to avoid reporting success prematurely;
- **unique output result** metrics, if the business needs reconciliation across retries.

Do not assume `CompletableFuture.cancel()` cancels underlying I/O, nor assume Kafka or an event-processing framework guarantees exactly-once delivery for **every external target system**. End-to-end guarantees depend on the source, stateful processing, sink, and transaction/idempotency configuration.

## 11. Test suite to verify both rates

### 11.1. Verify output logic before measuring performance

For the data in the Java program in Section 6, the invariants are:

```text
received = handled = accepted + rejected = 7
accepted = 6
rejected = 1
resultsReady = 3
publishedAcked = 3         (when the sink succeeds for all three results)
sum(input accepted amounts) = sum(published group totals) = 340
```

If the sink fails after acknowledging two groups, `publishedAcked` equals only 2; do not report 3 "successfully published" even though processing produced all 3 results. If the source sends a new record rejected for bad schema, `handled` increases by 1 while `accepted` and revenue do not increase.

### 11.2. Testing a sink bottleneck

Use a **fake sink** that can block or slow down acks in a controlled way (for example, via `CountDownLatch` in integration tests). When the pipeline processes and publishes on separate workers, verify:

1. **Ready results** grow within configured bounds.
2. **Output acks** do not rise while the fake sink has not returned.
3. Queues/in-flight counts do not exceed bounds; the system throttles consumption or rejects in a controlled way.
4. Once the fake sink is released, results are acknowledged with the right count and required ordering per contract.
5. On timeouts or retries, outputs are not double-counted if the business requires idempotency.

A fake sink simulates only certain behaviors; to evaluate true throughput, run integration tests with a source, serialization, network, and sink representative of production.

### 11.3. Testing windows and publication cadence

With a one-minute tumbling window and 6 regions, generate events with timestamps near the boundaries `10:00:59.999` and `10:01:00.000`. Verify:

- Events are assigned to the proper `[start,end)` window.
- Handled source record counts are measured separately from **final** emitted results.
- Changing watermark/grace may shift publication timing while finalized results still follow the contract.
- If intermediate updates exist, `intermediate_updates` metrics are not mistakenly folded into `final_results_published`.

In distributed systems, also test task retries, one slow partition, hot keys, sink disconnects, and post-restart lag. Count both **written results** and **query-visible results** when required by the SLA.

## 12. Measurement and optimization workflow

A practical decision-making workflow:

1. **Map the stages**: receive → process → produce result → queue to write → sink ack → visible. Specify boundaries and units.
2. **Place meaningful counters**: received, handled, accepted, rejected, results ready, attempts, acked, unique output; track bytes and batches if needed.
3. **Monitor queues/in-flight**: separate input queues from output queues; never subtract two rates with different units.
4. **Add latency/freshness**: p50/p95/p99 per stage, result freshness, finalized windows, consumer lag, and error rate.
5. **Measure over the same window**: use `Δcounter/Δt`; for batches, measure processing time, write time, and end-to-end separately.
6. **Verify cardinality**: input→output ratios change via filtering, grouping, joining, windowing, and updates; understand semantics before declaring a bottleneck.
7. **Optimize the real bottleneck**: add CPU if processing is saturated; improve sink/batching/network if publication is slow; throttle load if queues grow.
8. **Reconcile correctness**: ensure no dropped or double-counted records; track logic versions and replays/retries.
9. **Validate under representative load**: measure throughput, latency, RAM/GC, CPU, I/O, and error rates at realistic scale; do not extrapolate from tiny microbenchmarks.

### Summary of dashboard interpretation

| Observation | Reasonable initial conclusion | What to check next |
| --- | --- | --- |
| High processing, low publication, output queue flat | Likely due to aggregation/windowing or periodic emission | Cardinality, publication policy, finalized windows |
| High processing, ready results rising, low acks | Possible sink or network bottleneck | Ack latency, in-flight, retries, write errors |
| High arrival, low handled, input queue growing | Processing cannot keep up with source | CPU, I/O, partitioning, hot keys, backpressure |
| Very high output rate after retries | Possible duplicate emission or frequent updates | Unique result IDs, send attempts, idempotency |
| Steady publication rate yet stale user data | Possibly publishing results for old windows | Event time, watermark, freshness, lag |
| Low publication rate while sink is idle | Insufficient to conclude an error | Result generation rate, filters, suppression, schedule |

**Key takeaway:** **processing throughput** answers *"how many source records have been processed?"*; **output publication rate** answers *"how many results have reached the defined publication milestone?"*. The two numbers can diverge widely due to **cardinality, batching, grouping, time windows, and acknowledgment points**. To optimize effectively, measure each stage separately, compare quantities with **identical units**, and verify result correctness before speeding things up.
