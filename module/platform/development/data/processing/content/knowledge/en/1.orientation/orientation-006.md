# Bounded data and unbounded data

In a data processing system, one question must be answered before choosing an algorithm: **does the dataset have a definite endpoint, or will data continue to arrive?** The answer directly affects how sources are read, when results are published, how state is stored, how errors are handled, and how aggregations are verified.

For example, a CSV file containing 10,000 orders from yesterday is a **bounded dataset**. Conversely, `order-paid` events emitted by a sales application whenever a payment occurs form an **unbounded data stream**: at the present moment we only know the events that have arrived so far, and cannot say the entire stream has finished. Even so, we can still compute revenue for each time interval by defining windows, finalization times, and update policies for late-arriving events.

In the **DATA_PROCESSING** module, both kinds of data can go through **normalization, filtering, transformation, grouping, joining, and aggregation**. Java Collections and the Stream API are the starting point for understanding these transformations. When data arrives continuously or is processed across multiple machines, we must add mechanisms for **state, time windows, backpressure, errors, and result verification**.

## 1. Where do bounded and unbounded data differ?

**Bounded data** is a collection of records with defined boundaries for a processing run. The system can know when it has finished reading all inputs: for instance, a finalized file, a table snapshot at a specific timestamp, or all transactions of a closed date range.

**Unbounded data** is a stream of records with no known natural endpoint in advance. The source may keep generating new records: payment events, sensor data, access logs, database changes, or broker messages. The stream may temporarily have no events; **silence does not mean completion**.

| Criterion | Bounded data | Unbounded data |
| --- | --- | --- |
| Input boundary | Has a defined start and end for the job | Has a read start point; the end of the entire stream is unknown |
| Mental model | A batch/snapshot of `N` records | A sequence of events continuing to appear over time |
| When results are computed | Can wait until the entire set is read before aggregating | Usually needs to update or emit results multiple times |
| State | Can be held temporarily in RAM if size permits, or written as intermediates | Typically must maintain state across arrivals, with checkpoints and cleanup |
| Time | Can process the set by a selected range | Must distinguish event time, arrival time, and processing time |
| Key risks | Overly large batch, mid-run failure, incomplete source data | Out-of-order, late arrival, duplicates, backlog, unbounded state growth |
| Verification | Reconcile inputs and outputs after the batch finishes | Verify each window, each checkpoint, and subsequent updates |

**Bounded does not mean small.** A multi-terabyte file is still bounded, yet may require chunked reading or distributed processing. **Unbounded does not mean high-throughput.** A sensor sending only one record per hour is still a source with no predetermined endpoint.

### Boundaries Depend on How the Problem Is Framed

The same source can be viewed in two ways:

- An event topic running for years is an **unbounded source**, whereas a query to "read events from offset 100 to offset 5,000" produces a **bounded set**.
- An actively updated orders table is a continuously changing source; a **consistent snapshot** of the table at 00:00 creates a bounded set for that day's job.
- A closed CSV file is bounded; a directory where a new file lands every minute can become a continuous data source over the system's full lifecycle.
- A "today's revenue" report is scoped to a date, yet is **not necessarily complete** at 15:00: more data can keep arriving, or orders may arrive late.

Therefore, before saying "processing is done", clearly define **which slice is done, under what boundaries, and whether results can still be revised**.

## 2. Do Not Confuse Data Boundedness with Batch, Streaming, and Distributed Execution

The following three concepts are related but sit on different axes of classification:

- **Bounded/unbounded:** the boundary of the dataset or data source under consideration.
- **Batch/streaming:** how work is organized over time. Batch processes a selected set/batch; streaming receives and processes events as data arrives, potentially updating incrementally.
- **Single-machine/distributed:** how computation is laid out across one or multiple processes/nodes.

| Scenario | Boundedness | Reasonable execution mode |
| --- | --- | --- |
| Run end-of-day report on a finalized transaction file | Bounded | Single-machine or distributed batch |
| Recompute historical data across an offset range with start/end | Bounded | Batch or streaming engine running to the end of the range |
| Dashboard updating revenue as new orders are paid | Unbounded | Streaming, incremental updates |
| Every 5 minutes process newly arrived events | Unbounded source, small bounded batches | Micro-batch |
| Compute event totals by customer across multiple machines | Can be bounded or unbounded | Distributed, combined with batch or streaming |

```mermaid
flowchart TD
    A["Data source"] --> B{"Is there an end boundary for the input under consideration?"}
    B -->|"Yes"| C["Bounded dataset"]
    B -->|"No"| D["Unbounded stream"]
    C --> E["Batch / chunked reading / distributed"]
    D --> F["Event-by-event or micro-batch processing"]
    E --> G["Filter, transform, join, group, aggregate"]
    F --> G
    G --> H["Results, state, verification"]
```

This diagram is a guide for choosing, not a rigid restriction: a streaming engine can still process bounded inputs; a batch system can continuously run new batches. Technology choice should be based on **acceptable latency, data volume, correctness requirements, and operational cost**.

## 3. One Aggregation, Two Ways to Compute

Suppose a sales system needs to compute **paid revenue per 5-minute interval**, counting only valid transactions, each with a distinct `eventId` to prevent double-counting.

**Bounded-set approach:** take the list of events within a defined range, normalize `eventTime`, deduplicate events, filter for status `PAID`, group by 5-minute windows, and sum. Once the entire set is read, we have one result for that input set.

**Continuous approach:** each arriving event is validated; if valid and not yet processed, update the total of the window containing `eventTime`. The system can emit a provisional total immediately, yet must decide when the window is considered complete and how to handle late-arriving events.

For example, the same event stream is **received** in this order (Vietnam time):

| Arrival order | `eventId` | Event time | Amount | 5-minute window |
| --- | --- | --- | ---: | --- |
| 1 | `E1` | 10:01 | 100.000 VND | `[10:00, 10:05)` |
| 2 | `E2` | 10:04 | 200.000 VND | `[10:00, 10:05)` |
| 3 | `E3` | 10:06 | 300.000 VND | `[10:05, 10:10)` |
| 4 | `E4` | 10:03 | 50.000 VND | `[10:00, 10:05)` |
| 5 | `E2` (resent) | 10:04 | 200.000 VND | Not added a second time |

`E4` arrives after `E3` even though its event time is earlier. Record `E2` appears twice. If amounts were summed in arrival order without considering `eventTime` and `eventId`, the result would be wrong.

The correct result when counting each event once is **350.000 VND** for `[10:00, 10:05)` and **300.000 VND** for `[10:05, 10:10)`, totaling **650.000 VND**. Intervals like `[10:00, 10:05)` **include** 10:00 and **exclude** 10:05, avoiding an event being counted in both windows.

### The Processing Operations Remain the Same

| Step | With bounded batch | With unbounded stream |
| --- | --- | --- |
| Normalize | Convert numbers, status codes, timestamps for the entire batch | Normalize each event upon arrival |
| Filter | `filter` valid data and target statuses | Drop or quarantine events failing rules |
| Transform | Build key `(windowStart, customerGroup)` | Build the same key for each event |
| Join | Join with reference table at selected snapshot | Look up current table or join two streams by time |
| Group and aggregate | `groupingBy`/`reduce` and emit results | Update per-key totals in persisted state |
| Verify | Reconcile the entire batch upon completion | Reconcile each window, each update, and upon replay |

The major difference is **when you are allowed to conclude a group is complete**. With batch, you can conclude after reading the finalized dataset. With an unbounded stream, a past time interval may still receive events carrying an `eventTime` inside that interval.

## 4. Java 17: From Bounded-Set Aggregation to Incremental Updates

The following program uses the same simulated event list to illustrate both ways of computing. The **batch** part uses Java Collections and the Stream API (`groupingBy`, `reducing`). The **incremental update** part simulates an event-by-event processing loop upon arrival using `Map.merge` and a deduplicating `Set`.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class FiniteVsContinuousDemo {
    record PaidEvent(String id, Instant eventTime, BigDecimal amountVnd) {}

    static PaidEvent event(String id, String timeUtc, String amount) {
        return new PaidEvent(id, Instant.parse(timeUtc), new BigDecimal(amount));
    }

    static Instant windowStart(Instant eventTime) {
        long windowMs = Duration.ofMinutes(5).toMillis();
        long startMs = Math.floorDiv(eventTime.toEpochMilli(), windowMs)
                       * windowMs;
        return Instant.ofEpochMilli(startMs);
    }

    public static void main(String[] args) {
        // Five arrivals, where E2 is duplicated; E4 arrives out of chronological order.
        List<PaidEvent> arrivals = List.of(
            event("E1", "2026-11-28T03:01:00Z", "100000"),
            event("E2", "2026-11-28T03:04:00Z", "200000"),
            event("E3", "2026-11-28T03:06:00Z", "300000"),
            event("E4", "2026-11-28T03:03:00Z", "50000"),
            event("E2", "2026-11-28T03:04:00Z", "200000")
        );

        // A. BATCH: finalize input list, deduplicate by eventId, then aggregate.
        Map<String, PaidEvent> unique = new LinkedHashMap<>();
        arrivals.forEach(e -> unique.putIfAbsent(e.id(), e));

        Map<Instant, BigDecimal> batchTotals = unique.values().stream()
            .collect(Collectors.groupingBy(
                e -> windowStart(e.eventTime()),
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, PaidEvent::amountVnd, BigDecimal::add
                )
            ));

        // B. STREAMING SIMULATION: update whenever a new event arrives.
        Set<String> seenIds = new HashSet<>();
        Map<Instant, BigDecimal> runningTotals = new TreeMap<>();
        for (PaidEvent e : arrivals) {
            if (!seenIds.add(e.id())) {
                continue; // eventId already processed; do not count revenue twice
            }
            Instant start = windowStart(e.eventTime());
            runningTotals.merge(start, e.amountVnd(), BigDecimal::add);
            // In reality: emit new results and checkpoint state per policy.
        }

        DateTimeFormatter formatter = DateTimeFormatter
            .ofPattern("yyyy-MM-dd HH:mm")
            .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

        for (var entry : runningTotals.entrySet()) {
            System.out.printf("%s | %s VND%n",
                formatter.format(entry.getKey()),
                entry.getValue().toPlainString());
        }
        System.out.println("Số lần nhận: " + arrivals.size());
        System.out.println("Số sự kiện duy nhất: " + seenIds.size());
        System.out.println("Batch và cập nhật tăng dần khớp: "
            + batchTotals.equals(runningTotals));
    }
}
```

Expected output:

```text
2026-11-28 10:00 | 350000 VND
2026-11-28 10:05 | 300000 VND
Số lần nhận: 5
Số sự kiện duy nhất: 4
Batch và cập nhật tăng dần khớp: true
```

**Key points about the example:** `arrivals` is a bounded list used to **simulate** event arrivals. The `for` loop helps observe how state updates per event; it **does not automatically become a continuously running streaming system**. In real systems, the source may be a message broker; state must be persisted durably, checkpointed, memory-bounded, and recovered after failures. The `Set` of `eventId`s also cannot grow without bound; a tracking policy and deduplication retention window matching replay guarantees are needed.

The example assumes a duplicate `eventId` represents the exact same event. If the same ID arrives with different payloads, real systems should detect **data conflicts** for investigation or quarantine instead of silently accepting the first record. Transaction statuses, refunds, and post-payment changes also require explicit business rules before adding revenue.

### Is the Java Stream API Continuous Data Streaming?

No. `Stream` in `java.util.stream.Stream` is merely an **abstraction for a pipeline of operations on elements** such as `filter`, `map`, and `reduce`; it does not provide a broker, checkpoints, watermarks, or event-driven output updates. For example:

```java
List<Integer> numbers = List.of(2, 4, 6, 8);
int sum = numbers.stream().mapToInt(Integer::intValue).sum(); // 20
```

A Java Stream can also represent a potentially non-terminating sequence, such as `Stream.iterate(0, n -> n + 1)`. However, calling a terminal operation like `collect()` on such an unbounded sequence runs forever and consumes resources. Using `.limit(5).toList()` collects a **bounded slice**. This is still not a distributed event processing system. `parallelStream()` only organizes parallel execution inside a JVM, and does not replace the partitioning, recovery, and backpressure of a streaming platform.

## 5. Three Types of Time Determine Result Semantics

When processing continuously arriving events, distinguish:

| Time type | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred in the business domain | Customer paid at 10:03 |
| **Ingestion time** | When the system ingested the event | Broker received at 10:06 |
| **Processing time** | When the program executes processing on the event | Worker processed at 10:08 |

If you need revenue **by payment time**, window by `eventTime`, not by when the worker processes it. If you need to measure ingestion infrastructure load, `ingestionTime` or `processingTime` may be the appropriate time axis.

Events can **arrive out of order** due to disconnects, retries, offline sync, network transit, or source delays. An event occurring at 10:03 may arrive at 10:09, after the system has already seen an event from 10:07. Thus, the assumption "once an event at 10:07 is seen, all events before 10:07 are complete" is generally **unsafe**.

### Time Windows

An unbounded data stream has no global endpoint, but can be partitioned into **time-bounded slices** for aggregation:

| Window type | How it divides time | Suitable scenario |
| --- | --- | --- |
| **Tumbling** | Contiguous non-overlapping intervals: `[10:00, 10:05)`, `[10:05, 10:10)` | Revenue every 5 minutes |
| **Sliding/hopping** | Overlapping intervals, e.g., 10 minutes recomputed every 1 minute | Monitoring load over the last 10 minutes |
| **Session** | Groups nearby events, closing the session after inactivity past a threshold | Grouping user activity by session |

```mermaid
flowchart LR
    A["10:00"] --> B["10:05"] --> C["10:10"] --> D["10:15"]
    E["Window 1: 10:00–10:05"] --- B
    F["Window 2: 10:05–10:10"] --- C
    G["Window 3: 10:10–10:15"] --- D
```

Window intervals typically use **`[start, end)`** notation so each event belongs to exactly one tumbling window. For sliding windows, one event **can belong to multiple windows by design**; do not apply the "each event enters only one window" rule to all window types.

### Watermarks and Late Events

A **watermark** represents the progress of event time that the engine believes has been sufficiently processed up to a point, under specific policies and assumptions. For instance, a simple policy might estimate the watermark as the maximum `eventTime` seen minus **2 minutes**; if the max seen is 10:08, the watermark is roughly 10:06. Once the watermark passes the end of `[10:00, 10:05)`, the engine can finalize a result for that window according to configured rules.

This is **not absolute proof that no older events remain**. When an event with `eventTime = 10:03` arrives after the watermark, the system must have a clear policy, such as:

1. **Drop or quarantine overly late events:** simple, though it can undercount results; track counts and get business sign-off.
2. **Allow lateness within a bound:** keep windows open longer and emit updated results when valid late events arrive.
3. **Recompute / reconcile:** write provisional results, then run a batch over raw data to correct published tables if needed.

Actual watermarks depend on the engine, partitions, and data sources; idle partitions that stop emitting events can also affect watermark progression. Numbers like "2-minute lag" or "retain 10 extra minutes" are **policy examples** only, chosen based on source behavior and product correctness requirements.

## 6. State Is the Key to Continuous Aggregation

In batch, `groupingBy` can construct all groups in a single pass. In streaming, to update revenue for `(window, customer_group)`, the engine must **remember the previous total**. That is *state*.

Common forms of state:

- **Aggregation state:** sums, counts, min/max, statistical structures per key and window.
- **Deduplication state:** set of processed IDs or keys to prevent double-counting on source redelivery.
- **Join state:** events from both sides waiting for matching records, or cached reference data.
- **Progress/checkpoint state:** offsets, consumption positions, and snapshots sufficient to recover after a process crash.

Suppose thousands of new customers arrive every minute. If state is retained for **every key and every window forever**, memory/storage grows without bound. Therefore, every piece of state needs a lifecycle: created as needed, updated, checkpointed, closed per watermark/lateness policy, and **evicted upon retention expiration**. Deduplication TTL must be long enough relative to replay horizons; too short a TTL can cause old events to be counted again.

### Joining Continuous Data Is More Complex Than Batch Joins

Batch can join `orders` against a snapshot of `customers` by `customerId`. In streaming, you must decide:

- Join order events against the **current lookup table** or the customer table version **at the time the order occurred**? If customer segments change, the two choices yield different historical results.
- When joining **two event streams**, the two sides may not arrive simultaneously. You need a time condition, such as matching events within 10 minutes of each other, along with rules for unmatched records.
- If a join produces multiple matches for one key, downstream revenue sums can be **multiplied**. Define uniqueness and one-to-one vs. one-to-many relationships before aggregating.

These decisions directly impact correctness, state size, and when results can be published.

## 7. Backpressure: What Does a System Do When Data Arrives Faster Than It Can Process?

With batch, you can estimate batch size and plan resources. With continuous sources, traffic bursts occur. If a system receives **10,000 events/second** but can only process **7,000 events/second** for an interval, the backlog grows by roughly **3,000 events/second** during that interval, assuming no loss, drops, or load changes. Unbounded queue growth causes high latency or out-of-memory failures.

**Backpressure** is a mechanism allowing downstream processors to signal or enforce rate limits upstream, preventing data from being pushed faster than it can be accepted. Depending on infrastructure, you can combine:

- **Bounding queued items and concurrent tasks**, rather than using unbounded in-RAM queues.
- **Pausing/throttling broker reads** when consumers fall behind; monitoring read lag and backlog depth.
- **Buffering on durable storage**, allowing catch-up after bursts subside, with explicit capacity limits and retention policies.
- **Scaling workers/partitions** during sustained load, while accounting for sink limits and key distribution.
- **Deliberate throttling or shedding** for data types that tolerate loss; financial transactions must generally not be handled by silently dropping events.

Choose buffer sizes and worker counts based on measured metrics: throughput, queue depth, event-to-output latency, CPU/memory, sink write rate, and retry counts. **Increasing buffer size only delays the failure** if arrival rate exceeds processing capacity over a sustained period.

## 8. Errors, Replays, and Reliable Results

Long-running continuous streams can encounter parse errors, duplicate events, network drops, worker restarts, or sink write failures. You must define where progress is persisted so the system knows **where to resume**.

| Mechanism or scenario | Impact on results | Required handling |
| --- | --- | --- |
| Retry of the same event | May add revenue twice | `eventId` key, idempotent writes, or suitable transactional mechanism |
| Crash after writing results but before committing offset | Events may be replayed on recovery | Ensure replays do not duplicate, or coordinate source–sink commits |
| Crash before checkpointing state | Some in-RAM updates may be lost | Restore state from checkpoint and replay unrecorded portion |
| Malformed schema or invalid data | Blocks pipeline or corrupts metrics | Validate, log error reason, quarantine record, and provide reprocessing |
| Event arrives late after result publication | Dashboard stale relative to complete data | Updates/upserts, allow lateness, or compensating reconciliation |

Common delivery/processing guarantees are **at-most-once** (may lose data, no replay under this delivery mode), **at-least-once** (may redeliver, must deduplicate at result level), and **exactly-once effects** (external effects are applied once when source, state, and sink coordinate properly). You cannot infer "exactly once" from a Java loop or because a processing function executes once in normal cases.

For aggregated results, design a result key such as `(windowStart, customerGroup, metricVersion)` and **upsert** on recomputation, rather than unconditionally running `INSERT` for a new row. For updatable windows, consumers must also know how to replace old values or process adjustment records.

## 9. Distribution Enables Scale but Increases Coordination Demands

When data exceeds a single machine's capacity, the system can split the source into **partitions** and distribute tasks across multiple workers. Independent operations like parse/filter/map split easily; **groupBy/join** typically require routing records with the same key to the same place or coordinating state across machines.

```mermaid
flowchart LR
    I["Event stream"] --> P["Partition by key"]
    P --> A["Worker A: key group 1"]
    P --> B["Worker B: key group 2"]
    P --> C["Worker C: key group 3"]
    A --> S["Summary table / serving store"]
    B --> S
    C --> S
```

If partitioned randomly, one customer's events may land on multiple workers, requiring a combine phase for sums. Partitioning by `customerId` routes all events for the same customer to one worker, but you must guard against **hot keys** when a single customer generates most of the traffic. The system must also manage ordering within each partition, rebalancing when workers change, and checkpointing/recovering state aligned with read positions.

Java's `parallelStream()` **does not** manage these concerns. It parallelizes operations inside a single JVM; a distributed pipeline requires dedicated mechanisms for data transfer, fault tolerance, and source–sink coordination.

## 10. Choosing a Design Based on Business Requirements

Before building a pipeline, answer these questions:

| Question | Example answer | Design impact |
| --- | --- | --- |
| How fast are results needed? | Dashboard lag under 1 minute | Favor streaming/micro-batch, measure actual latency |
| Can results be revised after publication? | Updatable for 24 hours | Retain state long enough, allow late events and upserts |
| Can raw data be replayed? | Broker retains events for 7 days | Choose matching checkpoint and recovery/replay strategy |
| What does "on time" mean? | Based on `eventTime` in Vietnam time | Normalize timestamps, use event-time windows |
| Are lost or duplicate events acceptable? | Revenue must never double-count | Deduplication/idempotency, source reconciliation |
| What are data volume and key distribution? | Millions of events, many customers, hot keys | Partitioning, state backend choice, and scaling plan |
| Do reference tables change over time? | Customer segments updated daily | Specify snapshot join vs. historical point-in-time join |

A sensible option for end-of-day reporting is **batch over a finalized set** reconciled against source data. A sensible option for a near-real-time dashboard is **event-time streaming**, keeping windowed state, emitting provisional results, and running scheduled batch reconciliation if needed. Many systems use **both**: streaming for timeliness, batch for verification and historical recomputation.

## 11. Verifying When Inputs Never End

For bounded sets, invariants can be checked once the entire batch completes: received rows = valid rows + quarantined rows; sum of groups = sum of eligible events; rerunning the same input yields the same result.

For unbounded sources, verification must tie to **progress markers, windows, and result versions**:

| Verification scope | Questions to answer |
| --- | --- |
| Source / consumed offsets | How far has it read? Are there gaps, read errors, or replayed events? |
| Normalization and filtering | How many events were valid, quarantined, or excluded by business rules? |
| Deduplication | How many deliveries were detected as duplicates? Is the dedup TTL adequate? |
| Windows | Which windows are provisional, and which are finalized per watermark/policy? |
| State | When was the latest checkpoint? Does replaying after a crash corrupt totals? |
| Outputs | To which version have results been upserted? What "updated through" time does the dashboard show? |

Returning to the Java example: **5 arrivals**, **4 unique events**, **1 duplicate**, **2 windows**, total amount **650.000 VND**. The batch and incremental-update results matched because both applied the same `eventId`, `eventTime`, and window rules. In real systems, use a stored bounded interval as a reconciliation reference for streaming results; when discrepancies arise, check window policies, late-arriving data, replays, joins, and business-rule versions before concluding the aggregation algorithm is wrong.

Useful test cases also include: events right on a **window boundary** (10:05 must enter the next window), out-of-order events, duplicate events, very late events, invalid records, restarts after partial sink writes, and traffic spikes. Tests should verify **both final outputs and intermediate updates**, not merely that the program runs without errors.

## 12. Self-Practice

**Scenario A.** Every morning a system downloads a file containing all finalized orders from the previous day, computes totals by region, and writes a summary table. Is this bounded or unbounded data? If the file is huge and must be split across multiple workers, does its bounded nature change?

**Scenario B.** A device sends temperature readings whenever a new measurement occurs. A dashboard shows 10-minute averages, even when the network drops and data is backfilled 20 minutes late. Choose the window time axis, a late-data policy, and what information to display so viewers know which numbers are still provisional.

**Scenario C.** A worker wrote total revenue to the database but crashed before acknowledging the broker offset. Upon restart, the same event arrives again. Explain why a naive `SUM` addition can fail and describe one design approach to avoid double-counting.

**Reference hints:** A is bounded data even when distributed; B is an unbounded source, requiring `eventTime`, watermarks, and an allowed-lateness policy; C requires idempotent writes, deduplication, or source–state–sink transactional coordination.

### Key Takeaways

- **Bounded** means the input for the task at hand has a defined boundary; **unbounded** means the source can keep producing or sending more data.
- **Batch and streaming** describe execution over time; **distributed** describes where computation runs. They combine flexibly.
- **Filtering, mapping, joining, grouping, and aggregating** remain foundational in both models. Unbounded streams add **event time, windows, watermarks, state, backpressure, checkpoints, and replay handling**.
- A windowed result may be **provisional** before all data arrives; designs must specify finalization timing and how results are amended when late events arrive.
- **Java Stream API** is a data transformation tool in Java; it does not on its own provide the operational guarantees of a continuous or distributed event processing system.
