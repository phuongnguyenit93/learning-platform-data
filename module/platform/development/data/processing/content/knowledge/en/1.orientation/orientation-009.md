# Relationship among correctness, latency, throughput, and resources

> **Chapter:** Orientation  
> **Module:** DATA_PROCESSING  
> **Focus:** Understand how to evaluate a data processing pipeline when the system must produce accurate results while meeting speed requirements and resource limits.

## Learning Objectives

After this lesson, you can:

1. Explain and measure four dimensions: **correctness**, **latency**, **throughput**, and **resources**.
2. Distinguish per-record latency from total batch duration; distinguish input processing throughput from output record rate.
3. Recognize the relationship among arrival rate, processing capacity, queues, and latency under rising load.
4. Analyze trade-offs when changing batch size, parallelism, buffering, state storage strategies, or retry mechanisms.
5. Set up result verification alongside operational metrics for a pipeline using Java Collections and the Stream API, then extend the thinking to batch, streaming, and distributed processing.

## 1. Why Must We Examine All Four Dimensions?

Suppose a sales system receives order creation, payment, and cancellation events. The goal is to aggregate revenue by product for a dashboard. Simply saying a pipeline "runs fast" is not enough:

- If a resent payment event is counted twice, **revenue is wrong** even though the program runs very quickly.
- If computed accurately yet the dashboard updates 20 minutes later, the system may be **too slow** for an alert needing a response within seconds.
- If one machine processes only 500 events/second while the source sends 800 events/second, **queues steadily grow**, causing latency to climb higher and higher.
- If you add processes or hold too many records in memory to speed things up, the system may **consume CPU, RAM, disk, bandwidth, and budget** beyond limits.

In the **DATA_PROCESSING** module, every pipeline performing normalization, filtering, transformation, grouping, **joining**, and aggregation with **Java Collections and the Stream API** must be evaluated from these four angles. When moving to **batch, streaming, and distributed processing**, concerns around **state, time windows, backpressure, errors, and result verification** make the interdependence among them even sharper.

~~~mermaid
flowchart TD
    A["Input data + business rules"] --> B["Processing pipeline"]
    B --> C["Is result accurate per data contract?"]
    B --> D["Does latency meet requirements?"]
    B --> E["Does throughput keep up with input?"]
    B --> F["CPU, RAM, I/O, network, and cost?"]
    C --> G["Design and operational decisions"]
    D --> G
    E --> G
    F --> G
~~~

**Key mindset:** Correctness defines **which results are acceptable**; latency and throughput describe **how fast and at what rate results are produced**; resources represent **the cost paid to meet those goals**. They must be measured together under a defined data scope and load profile.

## 2. Four Concepts and How to Measure Them

| Dimension | Question | Metrics or evidence | Example |
| --- | --- | --- | --- |
| **Correctness** | Does the result follow rules, stay complete, and stay consistent? | Record count reconciliation, key checks, formulas, business invariants, boundary tests | Each payment `eventId` is counted only once |
| **Latency** | How long does one record or request take from a chosen start point to end point? | Milliseconds/seconds; p50, p95, p99; event-to-result latency | 95% of valid events appear on dashboard within 2 seconds |
| **Throughput** | How many units of work does the system complete per unit of time? | Records/sec, events/sec, bytes/sec, batches/min | Sustainably process 1,200 events/sec |
| **Resources** | How much capacity and cost does the system consume? | CPU, heap/RAM, GC, disk I/O, network, state size, node count, cost | RAM under 2 GiB at peak load |

### 2.1. Correctness: clearly define what "correct" means

Correctness depends on the **data contract** and **business rules**, not merely on the program throwing no exceptions. In a revenue pipeline, conditions may include:

1. **Format and validity:** non-empty event ID, quantity greater than 0, unit price in the proper currency unit, required fields present.
2. **Uniqueness:** replaying the same payment event does not inflate revenue; two distinct events are not mistakenly dropped.
3. **Join rules:** product code must match reference data properly; if the price table changes, use the price effective at transaction time or recorded in the transaction.
4. **Aggregation semantics:** define gross vs. net revenue, inclusion/exclusion of tax, discounts, and refunds; use suitable operations and numeric types.
5. **Temporal completeness:** daily reports must specify which date late-arriving data belongs to, and when results are finalized or recomputed.
6. **Reprocessability:** rerunning a batch or replaying events does not corrupt the final result.

In real applications, an aggregated result can be **accurate at a point in time for received data** yet still **incomplete relative to real-world events**. Communicate completeness or data freshness clearly, especially in streaming.

Do not equate **dropping records** with **fixing bad data**. Invalid, unmatched, or suspected duplicate records need separate counts and reasons for reconciliation; never lose data silently.

### 2.2. Latency: measure clearly from where to where

For a single record, we can define:

\[
L_i = t_{\text{complete},i} - t_{\text{start},i}
\]

However, you must state the **start and end points**, because the same system has multiple kinds of latency:

| Type | Measurement scope | Meaning |
| --- | --- | --- |
| **Processing latency** | When a stage starts until processing finishes | Compute cost, not necessarily including queue wait |
| **Queueing latency** | When entering a queue until picked up for processing | Waiting overhead due to load and scheduling |
| **End-to-end latency** | From chosen source timestamp until result is truly ready at sink | What users/downstream systems experience |
| **Batch duration** | From when batch processing starts until the batch completes | Important for scheduled reporting |
| **Data freshness / lag** | Up to what point in time current results reflect data | Important when dashboards must stay up to date |

**p50, p95, p99** are percentiles of the latency distribution—for example, p95 is the threshold that roughly 95% of observations do not exceed. A 100 ms average does not guarantee every record finishes under 100 ms; some records may take several seconds.

When measuring streaming, distinguish **event time** (when the event occurred), **ingestion time** (when received), and **processing time** (when processed). If measuring end-to-end from event time, network delays and late-arriving data also impact the metric.

### 2.3. Throughput: amount of work completed over time

Over an observation interval \(\Delta t\):

\[
X = \frac{N_{\text{completed}}}{\Delta t}
\]

For example, if a pipeline **completes processing 12,000 input records in 10 seconds**, input processing throughput is **1,200 records/second**. If filtering and deduplication leave only 10,000 output records, then output record throughput is **1,000 records/second** over that same interval. Both metrics are useful, yet **must not carry the same label**.

Throughput also depends on **record size, task complexity, filter rate, key distribution, and resources**. Two pipelines both achieving 1,000 records/second do not necessarily have equivalent performance if one merely checks a condition while the other joins and aggregates multiple fields.

Also distinguish:

- **Arrival rate (\(\lambda\))**: records entering per second.
- **Completion throughput (\(X\))**: records finished processing per second.
- **Service capacity (\(\mu\))**: maximum sustainable processing rate under defined conditions.

For a system to remain stable long term, **effective processing capacity must meet the arrival rate under real operational conditions**. You cannot conclude a system handles sustained load from a few seconds of burst testing.

### 2.4. Resources: cost of each stage

Resources are more than RAM size or CPU core count:

| Resource | Signs of becoming a bottleneck | Typical stages affected |
| --- | --- | --- |
| **CPU** | Sustained high CPU usage, growing task queues | Parsing, normalization, transformation, encoding, aggregation |
| **RAM / heap** | Rising heap, heavy GC, OutOfMemoryError | Grouping many keys, holding state, large batches |
| **Disk / I/O** | Slow reads/writes, deep disk queues | Batch file reads, checkpoints, spills, writing results |
| **Network** | High bandwidth utilization or network latency | Remote joins, inter-node data exchange |
| **External sources** | Database/API connection limits, quotas | Lookup joins, reporting sinks |
| **Cost and energy** | Needing extra machines/resources to hold targets | Any scaled pipeline |

Overall performance is usually governed by the **slowest stage or most constrained resource**. Adding CPU threads helps little if most time is spent waiting on database queries; adding RAM will not fix a sink that only writes 300 records/second.

## 3. Relationship Among Arrival Rate, Queues, Latency, and Throughput

Suppose:

- A source emits \(\lambda = 800\) events/second.
- One worker takes an average of 2 ms service time per event, processing **sequentially**; ideal capacity is near \(\mu = 500\) events/second.
- The queue starts empty; no source throttling, no data drops, and constant capacity.

When the source sends faster than completion capacity, backlog grows by roughly:

\[
\Delta Q \approx (\lambda - \mu)\Delta t
\]

After **60 seconds**:

\[
\Delta Q \approx (800 - 500) \times 60 = 18,000\ \text{events}
\]

Very important consequence: even though the worker still processes around **500 events/second**, new events wait longer and longer. With 18,000 queued events ahead, the time just to drain the events in front of a newly arriving one at 500 events/second is roughly **36 seconds**. This is an idealized illustration, ignoring queue priorities, processing-time variance, and overhead.

~~~mermaid
flowchart LR
    A["Source: 800 events/sec"] --> B["Queue"]
    B --> C["Worker: ~500 events/sec"]
    C --> D["Sink"]
    B -.->|Backlog grows ~300/sec| E["Queueing latency rises"]
~~~

### 3.1. Why Can Latency Spike Near Capacity Limits?

When resource utilization approaches maximum capacity, minor fluctuations in arrival rate or processing time create queues. **Throughput may barely increase, while latency rises sharply.** That is why you must measure p95/p99 and backlog across multiple load levels, not just peak throughput.

Scaling from one worker to four independent workers might give an ideal capacity near 2,000 events/second (4 × 500), yet reality introduces coordination overhead, resource contention, key skew, and sink limits. **Never linearly multiply worker count and treat it as guaranteed capacity.**

### 3.2. Little's Law: Relating Work-in-Progress and Time

For a **stable** system over a sufficiently long observation interval with consistent measurement boundaries:

\[
N \approx \lambda W
\]

Where:

- \(N\): average number of items currently **in the system** (waiting + in processing);
- \(\lambda\): average completion rate, equal to average arrival rate when the system is stable;
- \(W\): average time an item spends in the system.

For example, a system steady at **600 records/second** with an average end-to-end time of **0.15 seconds**:

\[
N \approx 600 \times 0.15 = 90\ \text{records}
\]

**Do not apply this steady-state formula directly to the growing-backlog example** above. Also do not substitute p95 for average latency \(W\): Little's Law uses **averages** over the same measurement scope.

## 4. Typical Trade-Offs When Optimizing a Pipeline

No single knob improves every metric simultaneously. Decisions must start from **business requirements, data shape, and measured bottlenecks**.

| Change | Potential benefit | Trade-off or risk | What to re-measure |
| --- | --- | --- | --- |
| **Increase batch size** | Reduces per-call/write overhead, raises throughput | Early records in batch wait longer, more RAM used; failures affect larger batches | Batch duration, p95 latency, RAM |
| **Increase workers/parallelism** | Increases capacity if tasks are independent | CPU/RAM, contention, data transfer, ordering, and key locking | Throughput, CPU, GC, latency, accuracy |
| **Cache lookups for joins** | Reduces DB/API hits and network latency | Consumes RAM, risk of stale reference data | Cache hit rate, data version, join errors |
| **Retain dedup state longer** | Reduces double-counting on late retries | Larger state size and checkpoint cost | Duplicate rate, storage size, recovery time |
| **Shorten windows/emit frequency** | Faster updates | More writes/updates, higher overhead; results may be provisional | Freshness, I/O, revision rate |
| **Checkpoint more frequently** | Limits rework after crashes | Increases I/O, synchronization overhead | Recovery time, checkpoint duration, throughput |
| **Retry transient errors** | Improves completion rate | Increases load and latency; risk of duplicate side effects | Retry count, queue depth, idempotency |
| **Compress and batch transfers** | Reduces bandwidth / round-trips | Uses CPU, may add wait time | CPU, network throughput, p95 |

**Hard boundary to respect:** Never "speed up" by silently dropping valid records, skipping mandatory validation, or approximating when the data contract requires exact results. If the business **allows** sampling, estimation, or dropping low-priority events, explicitly state the error margin, sampling rules, and data-loss policy.

### Example: Batching Increases Throughput Yet Can Raise Latency

Suppose each write initiation costs **8 ms**, plus **0.3 ms** per record; numbers are illustrative only:

| Strategy | Service time per batch | Ideal throughput under continuous data |
| --- | ---: | ---: |
| Write each record individually | 8 + 0.3 = **8.3 ms** | ~120 records/sec |
| Write in batches of 100 records | 8 + 100 × 0.3 = **38 ms** | ~2,632 records/sec |

Large batches reduce per-record overhead. Yet when data arrives at **800 records/second**, just waiting to collect 100 records can take roughly **0.124 seconds for the first record in the batch** (99 subsequent records arriving roughly 1/800 second apart), before even counting the 38 ms batch write and time spent in other queues.

Therefore, choose batch sizes based on **target throughput and latency requirements**, usually paired with a **maximum size or maximum wait timeout** to avoid waiting too long during low traffic.

## 5. Preserving Correctness Across State, Windows, Backpressure, and Errors

### 5.1. State and Resource Control

Deduplication pipelines typically must remember **processed `eventId`s**; aggregation pipelines must store sums, counts, or values per key. In streaming, the number of keys or events can grow over long periods.

Questions to answer:

- Does state live in RAM, on disk, or in a durable store?
- How long is data retained? Will evicting old state cause very late retried events to be counted again?
- If a worker restarts, do checkpoints and the sink allow recovery without miscounting?
- When distributed, how is data with the same key partitioned and updated consistently?

For example, shrinking `eventId` retention from **24 hours to 1 hour** saves RAM, yet if an event is replayed after 3 hours, the pipeline risks double-counting. Appropriate retention must follow the **data replay contract and result guarantees**.

### 5.2. Windows and Temporal Correctness

A requirement like *"total transactions per 5-minute window"* must specify **event time** vs. **processing time**. An event occurring at 10:04 yet arriving at 10:08 belongs to window 10:00–10:05 under event time.

If windows emit too early, results may be **fast yet incomplete**. If waiting long for late events, results may be **more complete yet slower**. Streaming systems typically use watermarks, allowed lateness, and update/finalization policies to manage this trade-off.

### 5.3. Backpressure and Bounded Buffers

If the source is persistently faster than the sink, growing RAM queues only **delays** the failure. Bounded queues protect memory, yet once full you need a clear policy: throttle the source, block/wait, buffer durably, scale the actual bottleneck, or shed by business-approved priority. For transactions requiring completeness, **never drop records silently**.

### 5.4. Retries and Delivery Semantics

A record may be reprocessed when a stage fails or it is unknown whether the sink write succeeded:

- **At-most-once:** events may be lost, but no replays occur under this delivery mode.
- **At-least-once:** events may be replayed, so duplicate effects must be prevented.
- **Exactly-once:** once-only processing semantics depend on **the entire workflow, state, and sink**, not a single operator.

For example, writing revenue to a database and crashing before acknowledging processing easily causes retries and double addition. Design **idempotency**, business keys, transactions, or recoverable write workflows as required.

**Correctness** and **recoverability** must be designed alongside latency/throughput targets; a system that runs fast under normal conditions yet corrupts results after a single retry fails requirements.

## 6. Java Collections and Stream API: Measuring Performance Alongside Verification

The following Java 17 example simulates an **in-memory batch**: ingesting six sales records, normalizing codes, filtering invalid records, removing replayed records, joining with a price catalog, and aggregating revenue by product.

| Event | Product | Quantity | Outcome |
| --- | --- | ---: | --- |
| E-01 | ` pen ` | 2 | Valid, code normalized to PEN |
| E-02 | BOOK | 1 | Valid |
| E-02 | BOOK | 1 | Resent, removed by `eventId` |
| E-03 | PEN | -1 | Invalid |
| E-04 | UNKNOWN | 1 | Missing code in price table |
| E-05 | PEN | 1 | Valid |

**Unit prices:** PEN = 5.000 VND; BOOK = 20.000 VND. Expected outcome: **3 unique valid events**, **2 invalid records**, **1 resent record**, total revenue **35.000 VND**.

Save as **ProcessingMetricsDemo.java**:

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ProcessingMetricsDemo {
    record Event(String eventId, String sku, long quantity) {}

    public static void main(String[] args) {
        Map<String, BigDecimal> priceBySku = Map.of(
            "PEN", new BigDecimal("5000"),
            "BOOK", new BigDecimal("20000")
        );

        List<Event> input = List.of(
            new Event("E-01", " pen ", 2),
            new Event("E-02", "BOOK", 1),
            new Event("E-02", "BOOK", 1),
            new Event("E-03", "PEN", -1),
            new Event("E-04", "UNKNOWN", 1),
            new Event("E-05", "PEN", 1)
        );

        long startNs = System.nanoTime();

        // Normalize + filter. Assumes non-null input strings.
        List<Event> valid = input.stream()
            .map(e -> new Event(
                e.eventId().trim().toUpperCase(Locale.ROOT),
                e.sku().trim().toUpperCase(Locale.ROOT),
                e.quantity()
            ))
            .filter(e -> !e.eventId().isBlank()
                && e.quantity() > 0
                && priceBySku.containsKey(e.sku()))
            .toList();

        // Deduplicate: keep only the first record for each eventId.
        Map<String, Event> uniqueById = valid.stream()
            .collect(Collectors.toMap(
                Event::eventId,
                Function.identity(),
                (first, repeated) -> first,
                LinkedHashMap::new
            ));

        // Join price table, group by SKU, sum revenue.
        Map<String, BigDecimal> revenueBySku = uniqueById.values().stream()
            .collect(Collectors.groupingBy(
                Event::sku,
                TreeMap::new,
                Collectors.mapping(
                    e -> priceBySku.get(e.sku())
                        .multiply(BigDecimal.valueOf(e.quantity())),
                    Collectors.reducing(BigDecimal.ZERO, BigDecimal::add)
                )
            ));

        BigDecimal total = revenueBySku.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        long elapsedNs = System.nanoTime() - startNs;

        long rejected = input.size() - valid.size();
        long replayed = valid.size() - uniqueById.size();

        // Correctness: reconciliation invariants and known expected result.
        if (uniqueById.size() != 3 || rejected != 2 || replayed != 1
                || total.compareTo(new BigDecimal("35000")) != 0
                || input.size() != uniqueById.size() + rejected + replayed) {
            throw new IllegalStateException("Ket qua pipeline khong khop!");
        }

        revenueBySku.forEach((sku, revenue) ->
            System.out.printf("%s = %s VND%n",
                sku, revenue.toPlainString()));

        // Metrics below measure only in-memory batch processing time.
        double elapsedSec = elapsedNs / 1_000_000_000.0;
        double throughput = input.size() / elapsedSec;
        System.out.printf(Locale.ROOT,
            "input=%d, accepted=%d, rejected=%d, replayed=%d%n",
            input.size(), uniqueById.size(), rejected, replayed);
        System.out.printf(Locale.ROOT,
            "elapsedMs=%.3f, throughputInput=%.1f records/s%n",
            elapsedNs / 1_000_000.0, throughput);
    }
}
~~~

Run:

~~~bash
javac ProcessingMetricsDemo.java
java ProcessingMetricsDemo
~~~

Output lines that are **deterministic given the data**:

~~~text
BOOK = 20000 VND
PEN = 15000 VND
input=6, accepted=3, rejected=2, replayed=1
~~~

The program also prints `elapsedMs` and `throughputInput`; **measured values vary by machine and run**. This only measures a tiny batch processing span, **not a reliable benchmark**: there are only six records, plus JVM startup/warmup overhead, clock resolution, and OS effects. For real performance evaluation, use sufficient load, warm up the JVM, run multiple iterations, examine distributions, and measure CPU/heap/I/O; for Java microbenchmarks, consider JMH.

The snippet **does not measure per-event end-to-end latency** because inputs are already in a `List` and nothing is written to an external sink. To measure end-to-end latency, record when each event enters and when its result is ready at the sink, then compute p50/p95/p99. Additionally, the example assumes `eventId`/`sku` are non-null, prices are constant, and the first record wins on duplicate keys; real systems need rules for nulls, key conflicts, price versioning, error records, and durable deduplication state.

## 7. Designing Monitoring Metrics and Evaluation Workflow

A performance dashboard for a pipeline should show **both result correctness and system behavior**:

| Category | Metrics to watch | Why |
| --- | --- | --- |
| **Quality / correctness** | Received, unique valid, rejected, duplicate, unmatched reference, reconciliation totals | Detect discrepancies from data or rules |
| **Latency** | End-to-end p50/p95/p99, per-stage latency, queue wait time, freshness | Detect users or downstream waiting |
| **Throughput / load** | Arrival rate, completed rate, batch duration, queue depth, consumer lag | Detect pipeline falling behind input |
| **Resources** | CPU, heap, GC pauses, state size, disk/network I/O, cost | Pinpoint bottlenecks and budget limits |
| **Recoverability** | Errors, retries, checkpoints, recovery time, replayed events | Prove the system stays accurate under failures |

### Example Service-Level Objective (SLO) Contract

Suppose the business proposes:

- **Correctness:** total revenue reflects every valid payment exactly once per agreed reconciliation rules.
- **Throughput:** sustainably process at least **1,000 input events/second** given specified record sizes and valid-event ratios.
- **Latency:** **p95 end-to-end latency under 2 seconds** at target load, with clearly defined start and end points.
- **Resources:** CPU and RAM remain within budget; no sustained backlog growth under design load.

These numbers are **hypothetical requirement examples**, not universal standards for every pipeline. To verify them, you need a dataset and load scenario detailing record-size distribution, duplicate/error rates, key cardinality, late-data scenarios, resource limits, and retry behavior.

A practical evaluation sequence:

1. **Lock down correctness rules:** schema, keys, filter criteria, joins, time semantics, aggregation formulas, reconciliation, and error handling.
2. **Set measurable targets:** throughput goals, p95/p99, data freshness, resources, and recovery time.
3. **Measure baseline under representative load:** measure individual stages, queues, sinks, CPU, RAM, and end-to-end latency.
4. **Find the bottleneck:** identify CPU, I/O, network, state, key skew, sink, or external system limits.
5. **Change one factor deliberately:** batch size, worker count, join strategy, data structures, or checkpoint interval.
6. **Re-check all four dimensions:** improving throughput is insufficient if p95 misses targets, memory grows excessively, or reconciliation counts fail.

### Guidance by Model

- **Batch:** monitor batch completion time, records/sec, peak RAM, checkpoint status, and accurate rerunnability.
- **Streaming:** monitor end-to-end latency, consumer lag, backlog, watermarks, late-event windows, state size, and backpressure.
- **Distributed:** monitor load skew across partitions, network shuffle cost, synchronization/checkpoint duration, and post-recovery result consistency.

## 8. Common Misconceptions

| Common misconception | Accurate understanding |
| --- | --- |
| "Doubling throughput cuts latency in half." | There is no universal inverse relationship; queues, batching, concurrency, and load govern latency. |
| "Low CPU means the pipeline has spare capacity." | The pipeline may be bottlenecked on disk, network, DB, or synchronization limits. |
| "More workers definitely runs many times faster." | Coordination overhead, limits to splitting work, skew, and shared bottlenecks apply. |
| "Processing time for one record is end-to-end latency." | End-to-end also includes waiting, transport, sink writes, and other stages. |
| "Running without errors means data is accurate." | Must verify business invariants, counts, joins, state, and late events. |
| "Increasing buffers solves overload." | Buffers only hold queued load; if arrival rate persistently exceeds capacity, backlog still grows. |
| "One operator's exactly-once guarantees an accurate report." | Exactly-once semantics require examining the full data path to the sink and business rules. |
| "Low average latency means every event is fast." | Must inspect p95/p99 percentiles, max, and long-tail cases. |
| "You can compare two records/sec numbers without knowing the data." | You need the same definition of completed unit, work per record, load conditions, and resources. |

## 9. Self-Check

### Questions

1. A worker processes **700 events/second** while a source continuously sends **900 events/second**. After 30 seconds, roughly how much has the backlog grown if initially empty and no throttling is active?
2. A steady-state pipeline completes an average of **600 records/second** with an average end-to-end time of **150 ms**. By Little's Law, how many records are in the system on average?
3. When increasing batch size from 1 to 100 records, throughput rises noticeably while p95 end-to-end latency rises. Explain one possible cause.
4. A payment event is resent after a timeout and the pipeline adds revenue a second time. Which dimension is this an issue for? Which other dimensions can retries affect?
5. After adding four workers, CPU rises yet completed throughput stays unchanged. Which components should you measure before adding more workers?
6. Why does timing a `List.stream()` operation with `System.nanoTime()` not tell you the p95 latency from event to dashboard?

### Suggested Answers

1. Backlog grows by roughly **(900 − 700) × 30 = 6,000 events**. This assumes idealized steady capacity and arrival rate.
2. **600 × 0.15 = 90 records** in the system on average, assuming steady state and consistent measurement bounds.
3. The first records in a batch must **wait until enough records accumulate or the batch timeout expires** before writing starts, increasing latency even while reducing per-record overhead.
4. This is a **correctness** failure due to duplicate effects. Retries also increase load, resource cost, queueing, and latency; idempotency and proper recovery are needed.
5. Measure **sink/DB**, disk/network I/O, locks/contention, key-partition skew, per-stage duration, and backlog. Higher CPU does not prove useful work completes faster.
6. It measures only **the duration of an in-memory code block**, excluding event sources, queues, network transport, other stages, sinks, and latency distributions across many events.

## Key Takeaways

- **Correctness** defines acceptable results; every optimization must continue preserving agreed invariants.
- **Latency** measures completion time across explicit boundaries; watch percentiles and queue wait times.
- **Throughput** measures completion rate; distinguish input, output, arrival rate, and service capacity.
- **Resources** set practical limits for every performance goal: CPU, RAM, I/O, network, state, and cost.
- When **arrival rate persistently exceeds processing rate**, backlog and latency grow; larger buffers do not create more capacity.
- Every decision on **batch size, parallelism, state, windows, backpressure, retries, or distribution** must be re-verified with **performance metrics and correctness evidence**.

For **DATA_PROCESSING**, the goal is not only to build a pipeline that runs with **Java Collections and the Stream API**, but also to understand how accurately it computes results, how long it takes, how much data it handles, and how many resources it consumes under defined operating conditions.
