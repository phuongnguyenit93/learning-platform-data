# Characteristics of Continuous Data Without a Fixed End

> **Event Streams · DATA_PROCESSING** — A batch data pipeline typically reads a finite input set, processes it, and finishes. Conversely, an **event stream** is designed to ingest continuously generated events: after the record just received, another record may appear, and there is no fixed ending point to assert that "all data has been received." This property directly affects how we **normalize, filter, transform, join, group, and aggregate**. Java Collections and Stream API help express operations on data within a single JVM, but to process continuous events in real systems, we also have to address **event time, windows, state, arrival order, late/duplicate data, checkpoints, backpressure, recovery, and result verification**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a **stream unbounded by a known finite input set** (*unbounded stream*) is and distinguish it from a batch, file, or collection with an ending point.
2. Identify characteristics of an event stream: **uneven arrival**, potentially **out of business-time order**, **redelivered**, **late**, updated, or cancelled; processing progress constantly changes.
3. Distinguish **event time**, **ingestion time**, **processing time**, and offset/sequence, and understand why they serve different purposes.
4. Determine when **windows** and **watermarks** are needed, and when results are provisional, finalized by policy, or require correction.
5. Distinguish **stateless** from **stateful** operations; anticipate state growth and TTL requirements.
6. Understand **backpressure**, queue lag, retry, replay, idempotency, checkpoints, and the scope of delivery guarantees.
7. Write a Java 17 example simulating two batches of events from a continuing stream, using Collections/Stream API for normalization, deduplication, filtering, grouping, windowed aggregation, and reconciliation.
8. Connect batch, micro-batch, streaming, and distributed processing; choose an appropriate way to bound data scope without assuming the stream has ended.

## 2. Bounded Data and Data Without a Fixed End

### 2.1. A Batch Has a Defined Input Set

For example, a job reads exactly two files `orders-a.jsonl` and `orders-b.jsonl` of snapshot `S1`, then aggregates revenue. Once the manifest is finalized, we know:

- Which files or data ranges are **in the batch**.
- When the **end of the source set** has been reached.
- The number of rows read, error/duplicate rows, and rows included in the report.
- When the result is complete **for that snapshot and contract**.

This **does not mean every batch is small or stateless**. A very large batch job can still require state, shuffle, checkpoints, and distributed processing. The main difference here is that **the input scope of the run is fixed**.

### 2.2. An Event Stream Continues Receiving Data

For example, a sales system emits events whenever an order changes:

```text
09:00:30  OrderPaid(E01, O101, 100000)
09:01:10  OrderPaid(E02, O102,  80000)
09:04:10  OrderPaid(E03, O103,  50000)
... may continue receiving events later
09:06:00  OrderPaid(E08, O108,  50000)
09:07:20  OrderPaid(E09, O109,  30000)
... no "last" record known in advance
```

Here, the stream is **unbounded by a predefined complete source set**. A consumer may run for months while still waiting for the next event. At a given observation point, we can see a **finite slice** of the stream, but that slice does not turn the entire stream into a completed batch.

**Note:** a broker does not necessarily store data forever. A log may have **finite retention**, partitions may be compacted/cleaned, and consumers may stop intentionally. "A stream without a fixed end" describes the **data ingestion model**, not a promise that every historical event remains available to read.

### 2.3. Do Not Confuse Three Concepts

| Concept | Meaning | Does it inherently know "there is no more data"? |
|---|---|---|
| Java `List<Order>` | Dataset already loaded in memory | Yes, once the list is traversed |
| `java.util.stream.Stream<Order>` | Element processing abstraction in Java | **Depends on the source**; may traverse a finite set or be created from a continuous generator |
| Event stream in a broker/engine | Sequence of occurring events, read by progress and potentially long-lived | No, if the source is designed to operate continuously |

Java's `Stream API` is **not synonymous** with a real-time event processing system. `stream().filter(...).map(...).collect(...)` describes operations over a Java Stream; it does not by itself provide durable offsets, event-time watermarks, cross-process checkpoints, state stores, or transactional sinks.

## 3. What Information Should an Event Carry?

A business event should typically be described by **content + identity + time + source/version**, rather than only the value to aggregate.

Conceptual example:

```json
{
  "eventId": "E105",
  "eventType": "OrderPaid",
  "orderId": "O105",
  "customerId": "C02",
  "orderVersion": 3,
  "amountVnd": "120000",
  "occurredAt": "2026-11-01T09:05:20Z",
  "sourceSystem": "order-service",
  "schemaVersion": 2
}
```

Which fields are actually required depends on the business contract, but we must distinguish:

| Component | Role | Common Mistake |
|---|---|---|
| `eventId` | Prevent reprocessing the same logical event, investigate replay | Treating each offset as a business eventId |
| `orderId` | Identify the affected entity | Collapsing all changes on one order as a "duplicate" |
| `orderVersion` | Select the newer state if the source guarantees increasing versions | Choosing "whichever arrived later" instead of version |
| `eventType`/`status` | Know whether it is creation, payment, update, or cancellation | Summing every event type into revenue |
| `occurredAt` | Time when the business event occurred | Substituting `processedAt` when data arrives late |
| `sourceSystem` and `schemaVersion` | Interpret keys and payload from the right source | Mixing IDs from multiple sources that may collide |
| `sourcePosition` | Track read progress, support recovery | Treating position as a global order across all partitions |

For example, `OrderPaid` and `RefundIssued` are **two different business events**. A refund record may use an independent `refundId` to offset the paid amount; you cannot apply `distinct(orderId)` and discard one of them.

### 3.1. Events and Current State Are Different

An **event** records something that happened; **materialized state** is the result built from a sequence of events according to a contract. With a versioned snapshot model:

```text
O101 / version 1: PAID 100000
O101 / version 2: PAID 120000
O101 / version 3: CANCELLED
```

If the report is "revenue of orders currently PAID," when version 2 arrives we must **subtract the old contribution of 100000 and add the new 120000**, and version 3 must **retract the contribution**. You must not add all three as three independent orders.

If the source is an **increase/decrease ledger of events**, individual entries must be applied rather than keeping only the highest version. Identifying the source model is a prerequisite for stateful processing.

## 4. Six Important Characteristics of Event Streams

### 4.1. No Fixed Total Element Count

A report of "total orders so far" can keep changing as new events arrive. When a finite result is needed, we must define:

- Scope **up to an offset/snapshot**.
- A **time window**.
- A business period **closed by policy**.
- Or a **provisional result** that may be corrected.

There is no concept of automatically "`collect`ing an entire live unbounded stream to completion."

### 4.2. Uneven Arrival Rate

A stream may be idle for minutes and then receive tens of thousands of events at once. Arrival rate and processing rate can differ:

\[
\lambda_{\text{in}} = \text{incoming events/second},
\qquad
\mu_{\text{out}} = \text{events/second processed}.
\]

If `λ_in` exceeds `μ_out` for a sustained period, **backlog/queue grows** if the system retains unprocessed events; growth also depends on buffering, dropping, and retry policies. Capacity should not be planned based solely on daily averages.

### 4.3. Arrival Order May Differ from Occurrence Order

An `OrderPaid` with event time `09:02` may **reach the consumer after** an event with event time `09:06` due to network delays, retries, different producers, or different partitions. Event-time calculations must not depend on data arriving on time.

Even a broker with monotonically increasing offsets usually guarantees **ordering only within a single partition** according to system semantics; there is no global order across all partitions without a dedicated protocol.

### 4.4. Redelivery and Reprocessing Are Normal

In an **at-least-once** model, a record may be redelivered after a consumer failure. The same `eventId` can appear at two log positions or in two reads. Simply adding money on every receipt can multiply revenue.

Redelivery with **the same payload** and data with **the same ID but a different payload** are two different cases: the second must be detected as a source conflict, not silently dropped.

### 4.5. Data Can Arrive Late or Be Corrected

An order from yesterday synced today must be placed in the proper **event time** period if the contract requires it. An update/cancellation can cause published figures to **decrease** rather than only increase.

Therefore, some aggregations are **correctable** (*retraction/update*), unlike merely appending numbers on every event.

### 4.6. State and Resources Can Grow Unboundedly Without a Policy

If you keep every seen `eventId` in a `HashSet` without cleanup, memory grows with unique events. If you group by every `customerId` "since the beginning of time," the number of state keys grows with customer count. If you join two streams without a time bound, unmatched records can accumulate.

Appropriate **windows, TTL, retention, snapshots, compaction, storage backends, or scope limits** are required. State cleanup also affects correctness during replay or late events; it is not purely a memory optimization.

## 5. Three Time Axes and Processing Progress

Given an event:

```text
occurredAt  = 2026-11-01T09:02:00Z  (occurred)
receivedAt  = 2026-11-01T09:07:00Z  (ingested by system)
processedAt = 2026-11-01T09:08:00Z  (processed by consumer)
```

| Field | Question Answered | Usage |
|---|---|---|
| **Event time** (`occurredAt`) | When did the transaction actually occur? | Business grouping/windowing |
| **Ingestion time** (`receivedAt`) | When did the source/broker receive it? | Measuring ingestion lag, system observability |
| **Processing time** (`processedAt`) | When did the worker process it? | Measuring throughput, operational SLA |
| **Source offset/sequence** | Up to which position has the consumer read? | Resume, checkpoint, work distribution |

**Do not infer one axis from another.** When backfilling last week's data, processing time is today; using it to assign revenue dates will place revenue in the wrong period.

To measure delay:

```java
Duration ingestDelay = Duration.between(
    event.occurredAt(), event.receivedAt());

Duration processingDelay = Duration.between(
    event.receivedAt(), event.processedAt());
```

The example above assumes `event` has corresponding `Instant` fields. Clock skew at the source can produce negative durations; flag errors/metrics instead of silently altering business timestamps without a contract.

### 5.1. UTC Offset and Time Zones

For daily reporting in Vietnam, an event occurring at `2026-11-01T17:10:00Z` belongs to **2026-11-02** in `Asia/Ho_Chi_Minh`. Do not take the date portion of a `Z` string as the business day.

```java
Instant occurredAt = Instant.parse("2026-11-01T17:10:00Z");
LocalDate businessDay = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate(); // 2026-11-02
```

When working with regions that observe DST, a local day may not be exactly 24 hours long. Therefore, day boundaries should be computed from `LocalDate.atStartOfDay(zone)` to the start of the next day and then converted to `Instant`, rather than hardcoding `24 hours`.

## 6. Producing Finite Results from an Ongoing Stream

A **window** is a way to partition an event set by time or session conditions to produce results with a defined scope.

### 6.1. Tumbling Window

Contiguous, non-overlapping windows, e.g., every 5 minutes:

```text
[09:00, 09:05)
[09:05, 09:10)
[09:10, 09:15)
...
```

An event at exactly `09:05:00` belongs to the **second** window, not the first. Use **half-open intervals `[start,end)`** to avoid double counting at boundaries.

### 6.2. Sliding Window

A 10-minute window sliding every 5 minutes:

```text
[09:00, 09:10)
[09:05, 09:15)
[09:10, 09:20)
...
```

One event can belong to **multiple windows**. When reconciling total orders across all sliding windows, you cannot assume the sum equals the unique event count.

### 6.3. Session Window

A session splits when the gap between events exceeds a threshold, such as **30 minutes of inactivity**. Session windows depend on event distribution per key; a late event can **merge two previously separate sessions**. Hence state and emission policies are more complex than for tumbling windows.

### 6.4. Windows Do Not Terminate the Stream

Window `[09:00,09:05)` has boundaries, yet **the overall event stream continues**. The system may process infinitely many consecutive windows. A window may also need updating after emission if late data is allowed.

Do not confuse "window emitted" with "guaranteed no historical event belonging to that window can ever arrive again."

## 7. Watermarks, Triggers, and Late-Event Policies

A streaming engine needs to know **until when** it should emit or clean up state for an event-time window. A **watermark** is a mechanism reporting estimated event-time progress: at mark `W`, the system **expects** data with older event times to have arrived sufficiently according to configured assumptions/delays.

Hypothetical example:

```text
Current watermark W = 09:05:00Z

Arriving events:
  E08 eventTime=09:06:00Z  → on time for window [09:05,09:10)
  E07 eventTime=09:02:00Z  → late relative to W
```

**A watermark is not a physical guarantee that older events cannot arrive.** Late events can still appear after the watermark has passed their timestamp.

### 7.1. Triggers and Result States

A system can:

1. **Emit provisionally** current counts every minute.
2. **Emit when the watermark passes the window end**.
3. **Emit updates/corrections** when receiving late events within the allowed lateness.
4. **Close and clean up state** after retention/allowed lateness.

Application states such as `PROVISIONAL`, `FINAL`, `CORRECTED` must be defined by the **product contract**. The label `FINAL` does not mean "impossible to change due to future business corrections"; a separate correction version may be needed.

### 7.2. Three Policies for Handling Late Events

| Policy | Description | Consequence |
|---|---|---|
| **Drop + record metric/side output** | Do not modify published results | Easy to operate, but may miss data |
| **Allow updates within grace period** | Update window and write a new result version | Requires longer state retention and sinks supporting upsert/retraction |
| **Backfill/recompute history** | Incorporate late events in a new generation | Can ensure more accurate history if source suffices, higher cost |

No single choice fits all problems: real-time monitoring dashboards and accounting reports have different requirements. Measure both the **count and monetary value** of late events, not just total count.

### 7.3. Watermarks Across Multiple Partitions

If a source has multiple partitions, event-time speed can vary across them. A partition that stops emitting events can **hold back** the combined watermark if the engine waits for all partitions; an idle-partition policy prevents waiting indefinitely, though it must be configured and verified per engine.

Do not take `max(eventTime)` from one partition and treat it as a safe watermark for **all** partitions. Behavior depends on watermark merging and source guarantees.

## 8. Stateless vs. Stateful Transformations

| Operation | Needs to remember previous records? | Example |
|---|---|---|
| `map` | Usually no | Normalize field names of each event |
| `filter` | Usually no | Keep only `status=PAID` |
| Validate payload | Usually no, if per-record independent | Check amount and timestamp |
| `groupBy` + `SUM` | **Yes** | Sum revenue by window and region |
| `min/max` per group | **Yes** | Maintain extreme candidate per group |
| `dedup(eventId)` | **Yes** | Remember processed IDs within dedup horizon |
| Stream–stream join | **Yes** | Wait for matching payment to order within time range |
| Multi-event pattern detection | **Yes** | Three consecutive failed payments |

A real pipeline typically combines them:

```mermaid
flowchart LR
    A["Broker / event log"] --> B["Parse + validate"]
    B -->|Invalid| Q["Quarantine / error metrics"]
    B --> C["Dedup eventId / business key"]
    C --> D["Filter + normalize"]
    D --> E["Enrichment / join reference"]
    E --> F["Key by (region, window)"]
    F --> S[("Window state: count, sum")]
    S --> T["Watermark / trigger"]
    T --> O["Upsert output + version"]
```

### 8.1. State Is a Resource with a Lifecycle

When keeping counts "since startup," state can live for a very long time. When computing "every 5 minutes," state can be cleaned up once the window is considered complete **under the late-event policy**.

Unlike processing a finite `List`, you cannot assume every map/`Set` will be freed immediately after `collect`. You must decide:

- Which **key**, namespace/window creates state.
- Whether to use **JVM heap**, local disk, or a durable state backend.
- When to **expire/compact/evict** and how replay behaves afterward.
- Whether state is **checkpointed/changelogged** for recovery.
- Key count limits and memory footprint, especially under high-cardinality keys.

### 8.2. Stream Joins May Require State on Both Sides

For example, `OrderCreated` arrives before `PaymentCaptured` or vice versa. The system must hold unmatched records **up to the time boundary** specified by the contract. If each side has multiple events for the same key, the join can be 1:N/N:M and multiply row counts. With late data, results previously considered unmatched may need to change.

This cannot be replaced by an independent `map` per event.

## 9. Java 17: Simulating a Stream Without an End

The goal of this example is to **read two finite batches of events as two slices of a continuing stream**, without pretending a single Java program has become a streaming engine.

Specification:

- `eventId` distinguishes logical events; redelivered events with the same payload are detected via a `Map`.
- `occurredAt` is an `Instant` parsed from a timestamp with offset; customer ID and status are normalized.
- Only `PAID` counts toward revenue; `CANCELLED` is valid but filtered out.
- Snapshot `customerId → region` is `C01→Bắc` and `C02→Nam`; `C99` is unmatched.
- Aggregated by **5-minute UTC tumbling windows**, keyed by `(windowStart, region)`.
- Two watermarks are **manually driven for illustration**: `09:05` after chunk 1, `09:10` after chunk 2. This is **not a production watermark algorithm**.
- Events with event time **before the current watermark** are treated as **late and do not update windows**. This is **a demo policy only**; production may issue corrections.
- Every `Map`/`List` resides in one JVM and is not durable. `published` holds output for sample-data reconciliation; production needs versioned sinks and cleanup rather than keeping all outputs in RAM forever.

### 9.1. Data Batches

| Batch | Event | Status | Time (UTC) | Amount (VND) | Result |
|---|---|---|---|---:|---|
| 1 | E01 / C01 | PAID | 09:00:30 | 100000 | Window 09:00 / Bắc |
| 1 | E02 / C02 | PAID | 09:01:10 | 80000 | Window 09:00 / Nam |
| 1 | E03 / C01 | PAID | 09:04:10 | 50000 | Window 09:00 / Bắc |
| 1 | E04 / C01 | CANCELLED | 09:03:10 | 30000 | Business filter |
| 1 | E05 / C02 | PAID | 09:05:20 | 120000 | Window 09:05 / Nam |
| 1 | E06 / C99 | PAID | 09:04:30 | 50000 | Unmatched |
| 2 | E02 (redelivery) | PAID | 09:01:10 | 80000 | Duplicate, not counted |
| 2 | E07 / C01 | PAID | 09:02:00 | 70000 | Late relative to watermark 09:05, not counted |
| 2 | E08 / C02 | PAID | 09:06:00 | 50000 | Window 09:05 / Nam |
| 2 | E09 / C01 | PAID | 09:07:20 | 30000 | Window 09:05 / Bắc |
| 2 | E10 / C02 | PAID | 09:06:10 | `"bad"` | Reject invalid amount |
| 2 | E11 / C02 | PAID | 09:09:50 | 40000 | Window 09:05 / Nam |
| 2 | E12 / C01 | PAID | 09:10:15 | 60000 | Window 09:10 / Bắc; still open |

### 9.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Stream;

public class UnboundedEventStreamDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText, String occurredAtText
    ) {}

    record Event(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason) implements ParseResult {}

    record WindowKey(Instant start, String region) {}
    record WindowResult(WindowKey key, Totals totals) {}

    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }

    static String normalize(String text) {
        return text == null ? null
            : text.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");
        String id = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Rejected(id, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null
                || !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null)
            return new Rejected(id, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime
                .parse(raw.occurredAtText().strip()).toInstant();
            return new Accepted(new Event(
                id, orderId, customerId,
                Status.valueOf(status), amount, occurredAt));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String eventId, String orderId, String customerId,
        String status, String amount, String time
    ) {
        return new RawEvent(
            eventId, orderId, customerId, status, amount, time);
    }

    static final class Simulator {
        private static final long WINDOW_SECONDS = 5 * 60;

        private final Map<String, String> regions;
        private final Map<String, Event> seenByEvent = new HashMap<>();
        private final Map<WindowKey, Totals> open = new HashMap<>();
        private final List<WindowResult> published = new ArrayList<>();
        private Instant watermark = Instant.MIN;

        long received, invalid, duplicates, late;
        long filtered, unmatched, included;

        Simulator(Map<String, String> regions) {
            this.regions = Map.copyOf(regions);
        }

        // Partition on UTC epoch marks; floorDiv handles negative timestamps too.
        static Instant windowStart(Instant time) {
            long startSeconds =
                Math.floorDiv(time.getEpochSecond(), WINDOW_SECONDS)
                    * WINDOW_SECONDS;
            return Instant.ofEpochSecond(startSeconds);
        }

        void accept(RawEvent raw) {
            received++;
            ParseResult result = parse(raw);
            if (result instanceof Rejected) {
                invalid++;
                return;
            }
            Event e = ((Accepted) result).event();

            Event previous = seenByEvent.putIfAbsent(e.eventId(), e);
            if (previous != null) {
                if (!previous.equals(e)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + e.eventId());
                }
                duplicates++;
                return;
            }

            // Demonstrates policy of dropping late events and recording metrics.
            if (e.occurredAt().isBefore(watermark)) {
                late++;
                return;
            }
            if (e.status() != Status.PAID) {
                filtered++;
                return;
            }
            String region = regions.get(e.customerId());
            if (region == null) {
                unmatched++;
                return;
            }

            WindowKey key = new WindowKey(
                windowStart(e.occurredAt()), region);
            open.merge(
                key,
                new Totals(1L, e.amount()),
                Totals::merge
            );
            included++;
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MUST_NOT_MOVE_BACKWARDS");
            }
            watermark = next;

            List<WindowKey> ready = open.keySet().stream()
                .filter(k -> !k.start()
                    .plusSeconds(WINDOW_SECONDS)
                    .isAfter(watermark))
                .sorted(Comparator
                    .comparing(WindowKey::start)
                    .thenComparing(WindowKey::region))
                .toList();

            for (WindowKey key : ready) {
                Totals totals = open.remove(key);
                published.add(new WindowResult(key, totals));
                System.out.printf(
                    "EMIT %s | %s | count=%d | revenue=%s%n",
                    key.start(), key.region(), totals.count(),
                    totals.revenue().toPlainString());
            }
        }

        void printSummary() {
            long accounted = Stream.concat(
                    published.stream().map(WindowResult::totals),
                    open.values().stream())
                .mapToLong(Totals::count)
                .sum();

            BigDecimal revenue = Stream.concat(
                    published.stream().map(WindowResult::totals),
                    open.values().stream())
                .map(Totals::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            System.out.printf(
                "received=%d invalid=%d duplicates=%d late=%d " +
                "filtered=%d unmatched=%d included=%d " +
                "emittedWindows=%d openWindows=%d%n",
                received, invalid, duplicates, late,
                filtered, unmatched, included,
                published.size(), open.size());

            System.out.printf(
                "accounted=%d totalRevenue=%s%n",
                accounted, revenue.toPlainString());
        }
    }

    public static void main(String[] args) {
        Simulator simulator = new Simulator(
            Map.of("C01", "Bắc", "C02", "Nam"));

        // Just two slices; in reality the event source continues.
        List<RawEvent> chunk1 = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                "2026-11-01T09:00:30Z"),
            row("E02", "O102", "C02", "PAID", "80000",
                "2026-11-01T09:01:10Z"),
            row("E03", "O103", "C01", "PAID", "50000",
                "2026-11-01T09:04:10Z"),
            row("E04", "O104", "C01", "CANCELLED", "30000",
                "2026-11-01T09:03:10Z"),
            row("E05", "O105", "C02", "PAID", "120000",
                "2026-11-01T09:05:20Z"),
            row("E06", "O106", "C99", "PAID", "50000",
                "2026-11-01T09:04:30Z")
        );

        List<RawEvent> chunk2 = List.of(
            row(" e02 ", "O102", "C02", " paid ", "80000",
                "2026-11-01T09:01:10Z"),
            row("E07", "O107", "C01", "PAID", "70000",
                "2026-11-01T09:02:00Z"),
            row("E08", "O108", "C02", "PAID", "50000",
                "2026-11-01T09:06:00Z"),
            row("E09", "O109", "C01", "PAID", "30000",
                "2026-11-01T09:07:20Z"),
            row("E10", "O110", "C02", "PAID", "bad",
                "2026-11-01T09:06:10Z"),
            row("E11", "O111", "C02", "PAID", "40000",
                "2026-11-01T09:09:50Z"),
            row("E12", "O112", "C01", "PAID", "60000",
                "2026-11-01T09:10:15Z")
        );

        chunk1.forEach(simulator::accept);
        simulator.advanceWatermark(
            Instant.parse("2026-11-01T09:05:00Z"));

        chunk2.forEach(simulator::accept);
        simulator.advanceWatermark(
            Instant.parse("2026-11-01T09:10:00Z"));

        simulator.printSummary();
    }
}
```

### 9.3. Expected Output

```text
EMIT 2026-11-01T09:00:00Z | Bắc | count=2 | revenue=150000
EMIT 2026-11-01T09:00:00Z | Nam | count=1 | revenue=80000
EMIT 2026-11-01T09:05:00Z | Bắc | count=1 | revenue=30000
EMIT 2026-11-01T09:05:00Z | Nam | count=3 | revenue=210000
received=13 invalid=1 duplicates=1 late=1 filtered=1 unmatched=1 included=8 emittedWindows=4 openWindows=1
accounted=8 totalRevenue=530000
```

### 9.4. Why Is This Output Correct?

- **Window 09:00–09:05**: Bắc has `E01 + E03 = 150000`, Nam has `E02 = 80000`. When the watermark advances to `09:05`, the two groups are emitted.
- **Window 09:05–09:10**: Nam has `E05 + E08 + E11 = 120000 + 50000 + 40000 = 210000`, Bắc has `E09 = 30000`. They are emitted when the watermark advances to `09:10`.
- **Window 09:10–09:15**: Bắc has `E12 = 60000` and **remains open**; there is no `EMIT` line for it yet.
- `E02` is redelivered in batch 2 with the same normalized content and `eventId`, so it is **not double-counted**.
- `E07` occurred at `09:02` but arrived after the watermark reached `09:05`: the demo treats it as **late** and does not add `70000`. Another system could accept it and emit a correction if policy requires.
- `E10` has an invalid amount; `E04` is `CANCELLED`; `E06` lacks a reference region. None of these three are added to revenue.
- `accounted=8` consists of events included in the **4 emitted groups** plus the **1 still-open group**; `totalRevenue=530000` is strictly the total under the chosen data policy.

### 9.5. Reconciliation

```text
received
  = invalid + duplicates + late + filtered + unmatched + included
  = 1 + 1 + 1 + 1 + 1 + 8
  = 13

included
  = SUM(closedWindow.count) + SUM(openWindow.count)
  = (2 + 1 + 1 + 3) + 1
  = 8

revenueInClosedWindows
  = 150000 + 80000 + 30000 + 210000
  = 470000

revenueInOpenWindows
  = 60000

totalRevenue
  = 470000 + 60000
  = 530000 VND
```

The reconciliation above matches **13 simulated deliveries**. In a real stream, there is no final `receivedTotal` for **all future events**; instead, reconcile by **source position, time range, reporting period, window/generation**, or a finalized log/snapshot segment.

### 9.6. Intentional Limitations of the Demo Code

- `chunk1` and `chunk2` are **two finite sets**, merely simulating two reads from a live source. Do not interpret this as Kafka Streams, Flink, or a streaming engine.
- Watermarks are invoked **manually**; the code does not infer event-time progress from partitions, handle idle sources, or allow late-event updates.
- `seenByEvent` retains **every valid eventId**, including late/filtered/unmatched ones; in a long-lived stream memory will grow. Production requires a state backend, deduplication TTL/horizon, or durable unique constraints matching the SLA.
- `published` is a `List` for reconciliation; in a real system, window results are written to a sink keyed by `(windowStart, region, resultVersion)` and state is cleaned up per contract.
- Windows contain only **keys that received events**. If zero-order regions/windows must be displayed, you must join against a region catalog and business window schedule.
- Sample data consists of **independent payment events**; there are no modifications to the same `orderId`. If a source emits **multi-version order snapshots**, deduplicating by `eventId` alone is insufficient: winning state, updates, and retractions must be managed.
- The example runs sequentially in one JVM. `HashMap` here is not thread-safe; it does not automatically recover offsets, state, or output after a crash.
- There is no handling for non-VND currencies, refunds, reference versions, or other event-time time zones; those requirements require additional schema, joins, and verification.

## 10. Why Is Stream-Wide `collect`/`sorted` Unsuitable for Unbounded Sources?

A finite set can use:

```java
List<Order> result = orders.stream()
    .filter(Order::isPaid)
    .sorted(Comparator.comparing(Order::occurredAt))
    .toList();
```

With a source that truly keeps generating events without an end, trying to **collect all elements** before producing output cannot finish under normal conditions. Requiring a **global sort** of all events by event time likewise has no "final record" to terminate on.

Common alternatives:

- Process each event with independent `map`/`filter` operations.
- Group by **key + window**, retaining only required aggregates.
- Maintain cumulative `min`/`max` via keyed state, accepting that results evolve as new events arrive.
- Maintain **Top-K** with a bounded structure per key/window instead of all events.
- Take a **snapshot/finite segment** of the stream and run batch/historical analysis when complete results up to a clear cutoff are needed.

**Not every Stream API operation is impossible on a continuous source.** Bounded-consumption operations such as `limit(100)` can terminate after the requested element count, yet `limit(100)` **does not define which 100 records by event time** if the source lacks suitable ordering.

## 11. Backpressure and Load Regulation in Continuous Streams

Suppose a source emits **5,000 events/second** while the consumer steadily processes **3,000 events/second**. Without dropping or throttling mechanisms, the backlog tends to grow by roughly **2,000 events/second** while these conditions persist.

After 10 minutes, theoretical backlog growth can be around:

\[
(5000 - 3000)\times600 = 1{,}200{,}000\ \text{events}.
\]

This is an **idealized calculation example**, not accounting for retries, load variations, buffering, and storage overhead; it shows why "continuous reading" needs rate control rather than just a `while(true)` loop.

### 11.1. What Is Backpressure?

**Backpressure** is a mechanism allowing downstream to signal that it **cannot keep accepting data at the current rate**, enabling upstream or buffers to slow down, defer, balance load, or adjust behavior according to system capacity.

Operational measures can include:

1. Using a buffered broker/log and consumers with proper poll/ack/offset mechanisms.
2. Bounding concurrency of in-flight events, batch sizes, queue capacity, and sink requests.
3. Optimizing `map/filter`, pre-aggregating by key before shuffle or join when the contract permits.
4. Scaling workers/partitions **within the constraints of the key/state architecture**.
5. Monitoring `consumer lag`, event-to-output latency, watermark lag, checkpoint duration, memory, and disk.
6. Prioritizing **no loss of critical events**; if dropping/sampling is necessary, establish transparent policies, metrics, and business impact.

**Buffers are not infinite.** If the source stays faster than processing capacity long enough, adding RAM or queue depth only postpones the problem. Data can still exceed retention, miss SLAs, or bloat state excessively.

### 11.2. Key Skew and Fan-Out

A very hot `customerId` can concentrate data onto one worker. A join between two streams with many records per key can generate a huge number of output pairs. When measuring load, inspect not only **input event counts** but also **post-join row counts**, state key counts, and output counts.

## 12. Delivery, Checkpoints, and Recoverability

### 12.1. Common Models

| Model | General Meaning | Consequence to Watch |
|---|---|---|
| **At-most-once** | Within the defined scope, events may be lost without active redelivery | Must evaluate acceptable data loss |
| **At-least-once** | Events are not lost under committed guarantees, but may be processed more than once | Dedup/idempotency, conflict checks |
| **Exactly-once** | Resulting effects are guaranteed once **within a specific implementation scope** | Verify source, state, checkpoint, and sink all participate |

No delivery label alone guarantees that **every external HTTP API or system** is invoked exactly once. For example, a streaming engine with exactly-once internal state can still call an external payment API multiple times without an idempotency key or proper transaction/outbox.

### 12.2. Why Must Checkpoints Tie State to Read Progress?

A consumer processed `E01` and added `100000` to state. Immediately afterward, the process crashes. If the offset was not saved consistently with state:

- **State updated, old offset:** replaying `E01` may add it again.
- **New offset, old state:** `E01` may be skipped without having contributed.
- **Consistent state and offset recovery:** the system can resume under the engine's guarantees.

State checkpoints and source progress must be coordinated; external sinks also need compatible guarantees if results were written before the crash.

### 12.3. Duplicates and Conflicts

Deduplication by `eventId` is only accurate if the source guarantees `eventId` uniquely identifies a logical event. There are three cases:

- **Same ID, same normalized payload:** replay; do not add a second time.
- **Same ID, different payload:** conflict; quarantine/withhold publication per contract.
- **Different ID, same orderId/version:** may duplicate a business version; requires a policy at the **business key level**, not just eventId.

The TTL of dedup state determines the deduplication horizon. An event replayed **after the TTL expires** may be treated as new; if duplicate counting must never happen, add durable constraints or trace mechanisms beyond RAM.

## 13. Batch, Micro-Batch, and Streaming Solving the Same Problem

| Aspect | Batch | Micro-batch | Per-event Streaming |
|---|---|---|---|
| **Input** | Set finalized by run/snapshot | Consecutive continuous finite slices | Ongoing source, processed as events arrive |
| **End point** | Yes for a run | Yes for each micro-batch, not necessarily for the whole source | None by default for the whole source |
| **Output latency** | Scheduled and job-duration bound | Depends on micro-batch interval | Potentially lower, depends on pipeline and sink |
| **State** | Per run/chunk, checkpointable | Can persist across micro-batches | Usually continuous keyed/window state |
| **Late events handling** | Backfill/correction by run | Window policies and updates across batches | Watermark/window/side output/retraction |
| **Reconciliation** | By manifest, snapshot, run | By batch/offset/window | By position, window, result version |
| **Distribution** | Shuffle, partition, retry | Batch-wise distribution | Key partitioning, state backend, checkpoint |

**Micro-batching does not make the overall source finite.** One micro-batch can finish, only to be followed by the next micro-batch. When assessing correctness, verify whether **state and source positions are maintained consistently across batches**.

### 13.1. Combining Historical Snapshots with CDC/Live Streams

A system often needs:

```mermaid
flowchart TB
    A["Snapshot at source mark H"] --> B["Batch/rebuild into staging"]
    C["CDC / live log after H"] --> D["Catch-up + dedup/version"]
    B --> E["State/materialized view V2"]
    D --> E
    E --> F["Source + group reconciliation"]
    F --> G["Atomic publish generation"]
```

Source mark `H` must be determined accurately, especially across multiple partitions, and the overlap between snapshot and CDC handled properly. **The log's high-water mark is not an event-time watermark**: a change after `H` can modify a transaction from an earlier period.

When catching up, do not let historical records arriving later overwrite newer state. For versioned snapshot sources, conditional upserts by business version can be used; for full recomputations, use staging, catch-up, and verified cutover.

## 14. Distributed Processing: Multiple Partitions Do Not Create Global Order

### 14.1. Partition Keys Affect Correctness

If all events for the same `orderId` are consistently partitioned by `orderId`, one worker can maintain per-order state more easily. If the same order appears across multiple partitions or sources, repartitioning or state coordination is needed to prevent out-of-order updates.

Within one partition offsets may increase, but **you cannot infer** a common temporal order across all events on all partitions.

### 14.2. Associativity of Accumulators

For revenue by `(region, windowStart)`, each valid record contributes the pair:

\[
(\mathrm{count},\mathrm{sumAmount}) = (1,\mathrm{amount}).
\]

Two partial results can merge:

\[
(c_1,s_1)\oplus(c_2,s_2)=(c_1+c_2,\ s_1+s_2).
\]

This associativity enables partial aggregation per partition followed by key-based merging. However, **each event must contribute only once under the contract**. If the same ID exists on two partitions and both add it before merging, mathematically valid addition still yields an incorrect business result.

For weighted averages, merge `(weightedSum, weightSum)` rather than averaging rounded averages. For exact percentiles, medians, or updates/deletes, state structures must be richer than a simple `SUM`.

### 14.3. Consistency of Published Results

When multiple workers produce outputs, a window may receive a **provisional** record, a **watermark-final** record, and a **correction**. Sinks should use stable keys like `(metric, region, windowStart)` and `resultVersion`, while managing commits so older versions cannot overwrite newer ones.

Without versioning/upsert mechanisms, dashboards may display multiple rows for "09:00–09:05 revenue" and double-sum them.

## 15. How Do You Reconcile a Still-Continuing Stream?

You cannot wait for "the whole stream" to finish. Instead, reconcile **scopes that can be finalized**:

1. **By source position:** acknowledged offsets/sequences on each partition.
2. **By event-time window:** received/accepted/dropped event counts and results per `(key, window)`.
3. **By snapshot/version:** finalized point-in-time source and reference datasets.
4. **By report generation:** results built, caught up, and published consistently.
5. **By valid records:** mutually exclusive counts `received, invalid, duplicate, late, filtered, unmatched, included`.

### 15.1. Every Dropped Record Needs a Reason

For financial data, knowing only "processed 100,000 events" is not enough. You also need:

| Metric | What to Verify |
|---|---|
| `received_count` | Actual deliveries received by source and offset mark |
| `invalid_count` | Unparseable/invalid payloads with specific error codes |
| `duplicate_count` | Replays of the same logical event |
| `conflict_count` | Same ID with differing content, not arbitrarily chosen |
| `late_count` / `late_amount` | Records arriving past watermark/TTL and their monetary impact |
| `filtered_count` | Valid records outside business metrics |
| `unmatched_count` | Missing join references, never silently vanished |
| `included_count` | Actual contributions to state |
| `open_window_keys` / `state_bytes` | Resource usage and pending windows |
| `published_versions` / `correction_count` | Tracking result versions |
| `consumer_lag` / `watermark_lag` | Lag behind source and event time |
| `checkpoint_failures` / `sink_errors` | Risk of drift after restart/retry |

The number of **late** events may be small while carrying large monetary amounts. Therefore, reconcile both monetary values and source origin of dropped records alongside counts. Sensitive data in error streams must comply with organizational retention and masking policies.

### 15.2. Deterministic Testing on a Finite Stream Segment

To test a streaming pipeline, feed a **finite sample event set** into a state transition function and compare outputs against an independent calculation. This does not make production a batch system; it makes the logic reproducibly testable.

For example, with the Java exercise:

- Reverse the order of two records in the **same window arriving before the watermark**: the final aggregate must remain identical.
- Send a `09:02` record **after the `09:05` watermark**: verify the designed late policy.
- Redeliver `E02`: no duplicate addition.
- Use `eventId=E02` with a different amount: must detect a conflict.
- Use a customer snapshot missing `C99`: count as unmatched.
- Feed an event at exactly `09:05:00`: belongs to window `09:05`, not `09:00`.
- Simulate a consumer restart: verify offset state and sink idempotency.
- Increase event rate: verify bounded queues, lag, checkpoints, and backpressure.

### 15.3. Distinguish Partial Correctness from End-to-End Correctness

A program can compute `SUM` accurately on the events it **received** and still produce a wrong report because:

- The source lost events due to retention.
- The consumer missed a partition.
- Source timestamps were wrong.
- Joins used the wrong version of a reference table.
- Late events were dropped while the report was labeled "complete."
- The sink overwrote a newer version with an older one.

Therefore, verify **source → transformation → state → output**, not just the summation function.

## 16. Common Mistakes

- **"A stream is just a long list"**: there is no fixed end to `collect` everything.
- **"Java Stream is Kafka Streams"**: the Stream API does not provide brokers, checkpoints, or watermarks.
- **"Reading up to the latest offset means having all transactions"**: late data or unemitted source events may still appear.
- **"Larger offset means newer eventTime"**: log order differs from business occurrence order.
- **"No events for 1 minute means the stream ended"**: absence of messages does not mean completion.
- **"Window ended means no more late events"**: requires watermarks and lateness policies.
- **"Watermark is proof all data has arrived"**: watermarks are progress estimates based on configuration/assumptions.
- **"Filtering events before full parse/validation is always right"**: you may lose visibility into dropped volume and data quality.
- **"`distinct` on eventId is enough for all updates"**: business versions and refunds have their own semantics.
- **"Keeping all IDs in a HashSet is harmless"**: state grows unboundedly on long-lived streams.
- **"After TTL expires, dedup still lasts forever"**: replays post-TTL can be treated as new.
- **"Summing partition sums is always right"**: wrong if the same event was summed in multiple places.
- **"Having checkpoints guarantees external APIs are called once"**: exactly-once has specific boundaries.
- **"Adding a bigger queue cures any overload"**: backlog still grows if load exceeds long-term capacity.
- **"Dropped late events need no reporting"**: impact and reasons must be measured.
- **"Published results never change"**: corrections/retractions may be necessary.
- **"One micro-batch finishing means the whole source finished"**: a micro-batch is only a finite slice.

## 17. Questions and Practice Exercises

1. Explain the difference between a finalized batch file, `List<Order>`, and a continuous event stream regarding **knowing the end point**.
2. A consumer receives no events for 10 minutes. Why cannot you conclude the entire stream is complete?
3. Event `A` occurred at 09:02 and event `B` occurred at 09:06, yet `A` arrives after `B`. Which time axis do you use to group revenue by occurrence time?
4. Given windows `[09:00,09:05)` and `[09:05,09:10)`, which window does an event at exactly 09:05:00 belong to? Why are half-open boundaries needed?
5. The current watermark is 09:05, and then an event at 09:02 arrives. State three possible policies and each policy's impact on published results.
6. Data arrives at 5,000/s while processing runs at 3,000/s for 10 minutes. How much does the idealized backlog grow? Which metrics help detect this?
7. A `HashSet<eventId>` is kept forever in RAM; what happens when the system receives billions of events? What does TTL solve and what risk does it introduce?
8. In the Java example, compute the total in `EMIT`ted windows and the amount still in open windows. Why is the total `530000`?
9. Why does `E02` in batch 2 not increase revenue? What happens if it has the same eventId but a different amount?
10. Replace `late=drop` with a policy **accepting corrections**. What additional state, result versioning, and sink contract are required?
11. Compare `OrderPaid` and `RefundIssued`. Why cannot you deduplicate by `orderId` and keep only the latest event?
12. If two partitions contain events for the same order, can a per-worker `Map` detect duplicates globally? How can you repartition or coordinate?
13. A batch job runs to recompute yesterday from the event log. What must be pinned so another run can reconcile: snapshot, time scope, reference version, offsets, and contract?
14. Explain why state checkpoints and source offsets must be consistent when a consumer crashes. Does the sink also need its own idempotency mechanism?
15. Design an operational dashboard for an event pipeline: at least eight metrics covering arrival rate, processing rate, consumer lag, watermark lag, state size, late events, duplicates, and checkpoints.
16. Describe an aggregation **that cannot be computed accurately from old `SUM/COUNT` state**, such as median or converting UTC days to local days; what additional data must be stored or replayed?

**Key takeaway:** **An event stream without a fixed end** means the source may keep generating data, so you cannot wait to "finish reading everything" before processing. Use independent transformations whenever possible; when deduplication, joins, grouping, or aggregation are required, design **keyed state with a clear lifecycle**, scope results with **windows**, publish via **watermarks and late-event policies**, and monitor **offsets, retries, checkpoints, backpressure, and data sources**. Java Collections/Stream API are useful for writing and testing per-event or slice logic, but streaming/distributed processing still requires a durable operational foundation. In **DATA_PROCESSING**, results are reliable only when normalization, filtering, transformation, joins, aggregation, and reconciliation agree on **time, keys, versions, scope, and write guarantees**.
