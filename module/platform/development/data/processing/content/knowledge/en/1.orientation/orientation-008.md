# Distinguishing Java Stream from event stream processing systems

> **Orientation · DATA_PROCESSING** — The word **stream** appears in both `java.util.stream.Stream` and event processing systems such as Kafka Streams, Apache Flink, or Spark Structured Streaming. They can express the same **filtering, transformation, grouping, joining, and aggregation** operations, yet differ in data sources, execution lifecycle, event time, state, fault tolerance, and scaling. Understanding this distinction helps you choose the right architecture before designing a data pipeline.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what `Stream<T>` in Java is, when a pipeline executes, and why `parallelStream()` is not synonymous with a distributed system.
2. Describe an event stream processing system: event sources, partitioning, continuous execution, state, time windows, and output sinks.
3. Apply the same **normalize → filter → transform → group/aggregate** business logic to a finite dataset using the Java Stream API, then identify the components that must be added when the source is an unbounded event stream.
4. Distinguish **event time**, **processing time**, late-arriving data, duplicates, backpressure, replay, and failure recovery.
5. Choose between the Java Stream API, batch, or a streaming engine based on latency needs, data size, and operational requirements.

## 2. Same Name "Stream", Different Layers of Responsibility

### 2.1. Java Stream API: a way to write transformations over an element source

`java.util.stream.Stream<T>` (introduced in Java 8) is an **API for processing a sequence of elements** inside a Java program. The source can be a `List`, array, result set, on-demand generator, or custom provider. A pipeline typically consists of:

```text
Source
  → map / filter / flatMap / distinct / sorted / ...  [intermediate]
  → collect / reduce / count / forEach / ...          [terminal]
```

Intermediate operations like `filter` and `map` are typically **lazy**: they describe the computation, while element traversal actually begins when a *terminal operation* is invoked. A `Stream` object can be used for **only a single execution**; to traverse again, create a new stream from the source.

`Stream` does not necessarily load all elements into RAM at once: processing can proceed element-by-element depending on the source and operators. However, `sorted`, certain grouping collectors, and other intermediate steps may still need to buffer substantial data. The Java Stream API **does not on its own provide** a message broker, offset storage, checkpoints, event-time windows, or distributed pipeline recovery.

A Java stream can even be **theoretically infinite**, such as `Stream.generate(...)`; however, for the program to terminate, you usually need a short-circuiting operation like `limit(n)` or a terminal operation that exits early. Therefore, the accurate definition is not "Java Stream only processes bounded data", but rather: **Java Stream is a mechanism for traversing and transforming elements within a process, not a platform for operating continuous event streams**.

### 2.2. Event Stream Processing Systems: a continuous operational architecture

An event processing application typically receives new data from topics/logs, CDC, message queues, or continuous change sources; applies business logic; and updates results over time. Depending on platform and configuration, the system may provide:

- **Sources and read positions**: topics/partitions, offsets, or resume positions after failures.
- **Keyed data**: `orderId`, `customerId`, `region` for distributing work, joining, and storing state.
- **Time semantics**: event time, processing time, windows, late-event policies.
- **Long-lived state**: per-key/window totals, join state, deduplication tracking; snapshots, checkpoints, or changelogs depending on the engine.
- **Load and error coordination**: handling slow consumers, retries, progress recovery, and output synchronization.
- **Sinks**: another topic, database, dashboard, or repeatedly updated summary table.

Not every platform provides identical guarantees; some capabilities also depend on connectors and configuration. The core point is that the system must **keep operating across many arrivals of data**, rather than simply executing a single `collect()` over an existing collection.

### 2.3. Quick Comparison Table

| Criterion | Java `Stream<T>` | Event stream processing system |
|---|---|---|
| **Nature** | Programming API inside the JVM | Engine/library and architecture for continuous event processing |
| **Source** | Collections, arrays, files, generators, Java-provided sources | Event topics/logs, CDC, queues, event streams, or change tables |
| **When execution starts** | Terminal operation triggers the pipeline | Running job/application receives events as they appear |
| **Lifecycle** | Typically finishes when the source is exhausted; can traverse infinite sources | Typically long-running, state updated per event |
| **State** | Variables, `Map`, collectors within a single process | Per-key/window state, persistable and recoverable |
| **Event time** | Manually coded from data fields | May natively support event time, watermarks, windows, late events |
| **Errors / recovery** | Application-managed | May include checkpoints, offsets, replay, fault-tolerance mechanisms |
| **Scaling** | Sequential or parallel within one JVM | Can partition and scale across multiple processes/nodes |
| **Durability** | API does not automatically persist results or sources | Can combine durable logs and state backends; configuration-dependent |
| **Output** | A value, collection, or side effect after traversal | Continuous updates, multiple emissions, writes to sinks |

**Do not compare them as mutually exclusive alternatives.** Inside a Java streaming application, you can still use the Java Stream API to transform a small batch of received elements. Conversely, calling `.stream()` on a list of records fetched from Kafka or JDBC **does not turn the application into a fault-tolerant streaming system**.

## 3. Shared Problem Example: Revenue by Region in 5-Minute Windows

An e-commerce platform wants to track **paid order count and revenue by region in every 5-minute window**. Each event contains:

| Field | Meaning |
|---|---|
| `eventId` | Unique event identifier to detect duplicate deliveries |
| `region` | Normalized region, e.g., `Bắc`, `Nam` |
| `status` | Business status: `PAID`, `CANCELLED`, ... |
| `amount` | `BigDecimal` monetary amount; never use `double` for money |
| `occurredAt` | When the event occurred in business domain, stored as `Instant` |

Suppose the dataset uses business time zone `Asia/Ho_Chi_Minh`:

| Arrival order | Event | Occurrence time (+07:00) | Region | Status | Amount |
|---:|---|---|---|---|---:|
| 1 | E01 | 09:00 | Bắc | PAID | 120000 |
| 2 | E02 | 09:01 | Nam | PAID | 80000 |
| 3 | E03 | 09:02 | Bắc | PAID | 30000 |
| 4 | E04 | 09:03 | Bắc | CANCELLED | 70000 |
| 5 | E02 | 09:01 | Nam | PAID | 80000 |
| 6 | E05 | 08:59 | Bắc | PAID | 20000 |

In row 5, `E02` is resent; row 6 is an **event that occurred early but arrived late** relative to the others. Example rules: accept only `PAID`, keep one copy per `eventId`, and group by the event's **occurrence time** rather than arrival order.

### 3.1. Java 17: processing an already-available set of events

The example below runs standalone on Java 17+. It uses a `List` as input, `filter` to drop non-eligible statuses, `toMap` to deduplicate by `eventId`, and `groupingBy` with `reducing` to aggregate.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class JavaStreamRevenueDemo {
    record PaymentEvent(String eventId, String region, String status,
                        BigDecimal amount, Instant occurredAt) {}
    record WindowKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    static PaymentEvent event(String id, String region, String status,
                              String amount, String occurredAt) {
        return new PaymentEvent(id, region, status,
            new BigDecimal(amount), Instant.parse(occurredAt));
    }

    // 5-minute windows aligned to epoch. Window start is a UTC Instant.
    static Instant windowStart(Instant eventTime) {
        long sizeSeconds = 5 * 60;
        return Instant.ofEpochSecond(
            Math.floorDiv(eventTime.getEpochSecond(), sizeSeconds) * sizeSeconds);
    }

    public static void main(String[] args) {
        List<PaymentEvent> input = List.of(
            event("E01", "Bắc", "PAID", "120000", "2026-11-01T02:00:00Z"),
            event("E02", "Nam", "PAID", "80000", "2026-11-01T02:01:00Z"),
            event("E03", "Bắc", "PAID", "30000", "2026-11-01T02:02:00Z"),
            event("E04", "Bắc", "CANCELLED", "70000", "2026-11-01T02:03:00Z"),
            event("E02", "Nam", "PAID", "80000", "2026-11-01T02:01:00Z"),
            event("E05", "Bắc", "PAID", "20000", "2026-11-01T01:59:00Z")
        );

        List<PaymentEvent> paid = input.stream()
            .filter(e -> "PAID".equals(e.status()))
            .toList();

        // Demo policy: the first occurrence of eventId is kept.
        Map<String, PaymentEvent> unique = paid.stream().collect(
            Collectors.toMap(PaymentEvent::eventId, Function.identity(),
                (first, duplicate) -> first, LinkedHashMap::new));

        Map<WindowKey, Totals> report = unique.values().stream().collect(
            Collectors.groupingBy(
                e -> new WindowKey(windowStart(e.occurredAt()), e.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    e -> new Totals(1L, e.amount()),
                    (a, b) -> new Totals(a.count() + b.count(),
                                         a.revenue().add(b.revenue()))
                )
            )
        );

        DateTimeFormatter formatter = DateTimeFormatter
            .ofPattern("uuuu-MM-dd HH:mm XXX")
            .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

        System.out.printf("input=%d paid=%d unique=%d windows=%d%n",
            input.size(), paid.size(), unique.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<WindowKey, Totals> e) -> e.getKey().start())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                formatter.format(e.getKey().start()),
                e.getKey().region(), e.getValue().count(),
                e.getValue().revenue().toPlainString()));
    }
}
```

Expected output:

```text
input=6 paid=5 unique=4 windows=3
2026-11-01 08:55 +07:00 | Bắc | 1 | 20000
2026-11-01 09:00 +07:00 | Bắc | 2 | 150000
2026-11-01 09:00 +07:00 | Nam | 1 | 80000
```

Verification explanation: **6 input records − 1 CANCELLED record − 1 duplicate E02 event = 4 revenue-counted events**. Total revenue across the three groups is `20000 + 150000 + 80000 = 250000`. Event `E05` arrived last in the list yet was placed into window `08:55–09:00` because `occurredAt = 08:59`.

These steps demonstrate that **Java Stream API can certainly compute results over data carrying event-time fields**. However, the program only outputs the report **after receiving the entire list**, does not watch for new messages, and has no offsets, checkpoints, provisional emission rules, or state persistence across runs. If new data continues to arrive, the author must implement ingestion, state maintenance, and result updates manually.

> **Limitation of the example:** Uses only the "keep first record per `eventId`" policy to illustrate deduplication in a bounded set. If the same `eventId` has two different versions or an order is updated/cancelled, versioning rules and retraction/adjustment of old values must be defined; if multiple `eventId`s belong to one `orderId`, deduplicating by `eventId` alone does not stop an order from being counted twice. In streaming, the seen-ID list also needs a retention bound or dedicated management mechanism.

### 3.2. If events arrive every second, what else does the pipeline need?

An event stream processing system might organize the same problem like this:

```mermaid
flowchart LR
    P["App emitting payment events"] --> B[("Event topic / log")]
    B --> R["Read events and track offsets"]
    R --> V["Validate, normalize, filter PAID"]
    V --> D["Deduplicate by business key"]
    D --> K["Partition by region"]
    K --> W["Assign event time and 5-min window"]
    W --> S[("State: order count & sum by window")]
    S --> O["Publish / update results"]
    O --> T[("Topic or report table")]
```

An **architectural pseudocode** representation (not Java Stream API and not runnable syntax of any single product):

```text
source("payment-events")
  .normalizeAndValidate()
  .filter(status == "PAID")
  .deduplicateBy(eventId, retentionPolicy)
  .assignEventTime(occurredAt)
  .keyBy(region)
  .tumblingWindow(size = 5 minutes, lateEventPolicy = ...)
  .aggregate(count = COUNT, revenue = SUM(amount))
  .sinkUpsert(key = (windowStart, region))
```

In real systems, the **choice and ordering** of deduplication, order state updates, joins, timestamp assignment, and sinks must be defined according to the data model and engine capabilities. The pseudocode highlights the operational pieces absent from the earlier `List.stream()` example.

## 4. Event Time, Windows, and Late-Arriving Data

Distinguish three timestamps:

| Concept | Meaning | Example for `E05` |
|---|---|---|
| **Event time** | When the event actually happened in the business domain | `08:59` |
| **Ingestion time** | When the system received the event | Potentially after `09:03` |
| **Processing time** | When an operator actually processed the event | Also potentially after `09:03` |

If grouped by **processing time**, `E05` could fall into a window after `09:00`. If grouped by **event time**, it belongs to `[08:55, 09:00)`. Bracket notation `[a, b)` means **inclusive start, exclusive end**: an event at exactly `09:00:00` belongs to the new window.

```text
Event time:
08:55            09:00            09:05
  |----- E05 ------|-- E01 E02 E03 --|
  |  window A      |  window B       |

Actual processing order: E01 → E02 → E03 → E04 → E02(dup) → E05(late)
```

Systems can use a **watermark** to track event-time progression: essentially, the engine estimates the timestamp before which most events have already arrived. A watermark is **not an absolute guarantee** that no older events exist; whether a late record is counted, updates a previously emitted result, or goes to an error stream depends on policy and engine. In particular, once `08:55–09:00` revenue is published, `E05` arriving late can trigger an **update/retraction** or be dropped, depending on reporting requirements and configuration.

**Windows** come in several types:

- **Tumbling window:** divides time into fixed non-overlapping intervals, e.g., `[09:00,09:05)`, `[09:05,09:10)`.
- **Sliding window:** windows may overlap, e.g., a 10-minute window sliding every minute; an event can participate in multiple windows.
- **Session window:** groups nearby events into sessions, closing when no activity occurs for a specified gap duration.

The Java Stream API does not include built-in watermarks, late-event policies, or checkpointed window state. You can code them yourself, yet once you must manage many open windows, read offsets, and state recovery, it is usually time to consider a dedicated streaming framework or engine.

## 5. State Is the Core Difference for Long-Running Execution

In the Java Stream example, `Map<WindowKey, Totals>` is created in a single run. When the program exits or the process dies, in-RAM results vanish unless written to storage.

In streaming, state must persist across many events and usually across restarts. Examples of state:

| State | Key | Value | Risk to manage |
|---|---|---|---|
| Window totals | `(region, windowStart)` | `count`, `revenue` | Uncleaned windows grow memory |
| Deduplication | `eventId` or business key | Processed marker, version | Unbounded state growth without retention/TTL |
| Stream–profile join | `customerId` | Current reference record | Profile updates, event ordering, effective timestamp |
| Progress tracking | Partition/offset or checkpoint metadata | Resumable position | Missing or duplicate reads on crash/restart |

Some engines hold state in memory, others use local state stores or hybrid RAM/disk backends; state is recovered via checkpoints, snapshots, or changelogs depending on the platform. Do not assume "streaming" means all data resides in RAM. **Distribution** is another dimension: multiple processes/nodes can partition data and state by key; this differs from `parallelStream()` using threads inside one JVM.

### Why Key Partitioning Matters

To sum a region's revenue consistently, events sharing the aggregation key must be routed so that key's state is updated accurately. Repartitioning/shuffling brings records with the same key to the place computing the sum, at a network cost. When one region has massive traffic, that key can create a hot spot; you may need partition tuning, partial pre-aggregation, or a different aggregation strategy depending on the calculation.

To **join** a payment stream with customer profiles, the engine may need to retain reference data or state from both sides, handle update events, and decide which customer record version applies at each point in time. Stream–table joins and stream–stream joins do not necessarily share the same time semantics; read the engine's exact documentation and capabilities before deploying.

## 6. Errors, Replays, Deduplication, and Processing Guarantees

Continuous event processing must account for three situations: records arriving **duplicated**, **out of order**, or **replayed after a failure**.

| Guarantee level | General meaning | Potential impact |
|---|---|---|
| **At-most-once** | An event may be dropped on failure; the system does not attempt replay under this mode | Revenue may undercount |
| **At-least-once** | Events are processed at least once upon successful recovery; may reprocess | Revenue may inflate if double-counted |
| **Exactly-once** | Engine prevents duplicate effects across supported and configured sources, state, and sinks | Must verify scope of guarantee; do not assume every external API is once-only |

Example: `E02` was added to state, yet the process crashed before committing read progress. Upon restart, `E02` may be delivered again. Unconditionally incrementing `count` and `revenue` corrupts the report. Remedies depend on the system: deduplicating by business key with appropriate retention, atomically updating state and offsets, or **idempotent** sink writes (writing the same key again creates no duplicate rows or extra additions).

**Checkpointing** and **replay** serve related yet distinct roles: checkpoints save computation state at a point in time, while replay re-reads events from a history-retaining source. Source progress must align with state and sink; persisting only offsets or only an in-memory `Map` is insufficient to guarantee zero duplicates or zero loss.

If a source emits a status change from `PAID` to `REFUNDED`, a **paid orders** problem must define whether that is a new event stream or a revenue revision. A simple `filter(PAID)` followed by `SUM` does not automatically subtract previously added amounts. For data with updates/cancellations, you may need upserts, retractions, or a transaction ledger model, depending on revenue definitions.

## 7. Backpressure, Latency, and Resources

With Java Stream over a `List`, processing speed primarily depends on element count, algorithm, memory, and CPU; the application actively calls a terminal operation to process the dataset. With continuous event sources, input rates can **exceed consumer capacity** for extended periods.

- **Backpressure/flow control** limits data delivery rates or in-flight volume when downstream slows down; implementations vary across engines, brokers, connectors, and reactive libraries.
- **Queue/consumer lag** indicates how many events are queued and how far behind the source the system is. Distinguish offset lag from event-time lag.
- **State growth** occurs when keys/windows accumulate without eviction or when join conditions hold too many buffered events.
- **Checkpoints, disk I/O, and network shuffle** can impact latency; high throughput does not always imply low latency.

A Java program can use `parallelStream()` to process elements across threads in the same JVM. That **does not** create checkpoints, persist offsets, provide watermarks, or turn one machine into a distributed cluster. For pipelines with shared state, side effects, or I/O, parallelizing can also introduce race conditions and performance issues; prefer side-effect-free operators and measure empirically.

### How Do Java `Flow` and Reactive Streams Differ?

Java 9 introduced `java.util.concurrent.Flow.Publisher`, `Subscriber`, `Subscription`, and `Processor`. They support asynchronous pub/sub and **demand-based backpressure** when properly implemented. Reactive libraries build pipelines on similar mechanics.

Even so, **Flow/Reactive Streams differ from `java.util.stream.Stream`**, and these interfaces by themselves do not provide durable brokers, watermarks, or checkpoints of a streaming engine. Technologies can be combined, while keeping each layer's responsibilities distinct. **Kafka Streams**, though a library running inside a Java application, belongs to **event stream processing** because it builds on Kafka topics, offset tracking, and state stores for continuous data; having "Streams" in its name does not make it the Java Stream API.

## 8. How Do Batch, Streaming, and Distributed Processing Relate?

Three concepts are often mixed up:

| Perspective | Question to answer | Example |
|---|---|---|
| **Batch** | When is a bounded dataset processed? | End-of-day read of file/SQL, using Java Stream to compute revenue |
| **Streaming** | How should results update as events keep arriving? | Updating revenue every minute by event time/window |
| **Distributed** | Across how many processes/machines are compute, data, and state split? | Multiple nodes processing topic partitions |

Batch can run distributed; streaming can run on one machine or many. An application can use **batch to reconcile** end-of-day figures while using streaming for near-real-time visibility. No technology removes the need to define input contracts, handle errors, and verify outputs.

With the same normalization, filtering, transformation, join, and aggregation operations, you also need a **time contract**: can end-of-day reports be amended when late records arrive; are provisional results needed before windows close; how must subsequent `PAID` status changes be accounted for? These questions shape architecture far more than which Java API you invoke.

## 9. Choosing the Right Implementation

| Need | Typically suitable direction | What to verify |
|---|---|---|
| A few thousand elements already in RAM needing filter/map/group | Java Collections and Stream API | Correctness, memory, deterministic output |
| Large files or database tables, end-of-day reports | Streaming/chunked batch reads, SQL/batch engine, or Java Stream if resources fit | I/O, group count, completion latency, data snapshot |
| Continuous events, windowed totals every few minutes | Streaming engine or stateful stream-processing app | Event time, late events, checkpoints, sink, replay |
| Asynchronous notifications inside a single Java process | `Flow`/reactive where appropriate | Demand control, cancellation, errors, required durability |
| Workload exceeds one machine, needs key partitioning | Distributed engine suited to batch/streaming | Partitions, skew, shuffle, state, recovery |

Before choosing a technology, answer in order: **is the input a bounded set or continuously arriving events; what latency is acceptable; event time or processing time; are state/windows and result revisions needed; can events be lost or duplicated on crash; how large are the data and key space?** The answers form the requirements for selecting a solution, rather than inferring from the word "Stream".

## 10. Verifying Correctness from Batch to Streaming

The same aggregation formula must retain **consistent business semantics** when moved from Java Stream to an event processing engine. Verify across layers:

1. **Record contract**: `eventId`/`orderId`, `occurredAt`, time zone, region codes, statuses, and money have clear types, units, and normalization rules.
2. **Per-step counts**: for the sample dataset, `input=6`, `paid=5`, `unique=4`, `windows=3`.
3. **Window boundaries**: test records right at `08:59:59` and `09:00:00` to ensure they land in different windows.
4. **Late and out-of-order events**: emit `E05` last, measure and compare results by event time; verify late-event policy on the real engine.
5. **Duplicates and updates**: replay `E02`; test status or amount revisions, verify compensating adjustments and deduplication retention duration.
6. **Recovery**: restart right before/after sink writes and before/after checkpoints; verify state, offsets, outputs, and idempotency.
7. **Load and operations**: monitor throughput, consumer lag, event-time lag, watermarks, state size, checkpoint duration, retries, data errors, and dead-letter counts.

### Thought Exercises

1. Is `Stream.generate(...).limit(100).count()` a real-time streaming system? Why or why not?
2. You have a `List<PaymentEvent>` and compute `groupingBy` very quickly. Why can you still not claim the application supports replay and checkpointing?
3. Event `E05` arrives after `09:03` yet occurred at `08:59`. How do results differ between processing time and event time? How do watermarks affect this?
4. If `E02` is replayed after a crash, is an in-RAM `Map` of totals enough to prevent duplicate counting? How must read progress and output writes be managed?
5. An application uses `parallelStream()` on 16 cores. What is still missing for distributed processing across multiple machines?
6. If a system only needs one official report per day, is deploying a streaming engine mandatory? Which criteria guide that decision?

**Key takeaway:** The Java Stream API helps write concise, clear data transformations inside a single Java process; an event stream processing system sustains processing as events arrive continuously, with added requirements for **time, state, windows, backpressure, recoverability, and output correctness**. Whether building batch, streaming, or distributed pipelines, choose based on data contracts and operational requirements, and verify identical business logic at every layer.
