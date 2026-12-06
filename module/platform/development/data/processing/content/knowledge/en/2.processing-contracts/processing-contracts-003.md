# Choosing the Processing Unit: Record, Group, Batch, or Window

In a data pipeline, the first question is not only **which transformation to apply** but also **how much data a step needs to see at once to produce a correct result**. The processing unit is the scope of data a step treats as a meaningful input: a single record, records sharing a key, a bounded batch, or events within a window. This is a **processing contract** decision because it directly affects when results can be finalized, what state must be kept, how failures are retried, and how complete the output is.

In the **DATA_PROCESSING** module, this choice appears across normalization, filtering, transformation, grouping, joining, and aggregation. Java Collections and the Stream API work well for **bounded datasets**. When sources continuously emit events, you also need state management, event time, windows, checkpoints, and backpressure; `java.util.stream.Stream` on its own is not a streaming engine with watermarks or state-recovery guarantees.

## 1. The Four Processing Units and Their Boundaries

| Unit | Scope boundary | Typical outcomes | When is output emitted? | State/resource considerations |
|---|---|---|---|---|
| **Record** | Each element independently | Cleaning, normalization, filtering, mapping | As soon as the record is processed | Minimal state; watch per-record errors and ordering preservation |
| **Group** | Elements sharing a business key | Total spend per customer, order reconciliation, keyed joins | When the group is known complete, or as provisional updates | Number of keys, group size, key skew, group completeness |
| **Batch** | A finite number of elements by count, size, or flush cadence | Bulk DB writes, bulk API requests, snapshot calculations | When the batch fills, source ends, or flush timer fires | Batch size, latency, memory, retries, and partial-failure duplicates |
| **Window** | A time span or event count defined by rules | Revenue every 5 minutes, error count per minute, sliding metrics | When the window can be published per the contract | Event time, late events, state, and result update policy |

**Group** answers *which records belong to the same entity?*; **batch** answers *how many records are processed/shipped in one go?*; **window** answers *which records fall into the same time or count scope?* These criteria are **not mutually exclusive**. For instance, you can normalize per record, sum **by customer within each 5-minute window**, and then write finalized results **in batches of 500 rows**.

A common confusion: batching 1,000 events together for faster writes **does not mean** summing the revenue of those 1,000 events has business meaning. Changing batch size from 1,000 to 2,000 changes that sum; whereas totals by day or by customer must remain identical for the same valid input data.

## 2. Defining the Contract Before Choosing the Unit

Before implementing `map`, `groupingBy`, buffers, or windows, document:

1. **Input and identity:** schema, record identity keys (`eventId`, `orderId`), group keys, timestamp field, measurement units, validation rules.
2. **Output:** does one input yield 0, 1, or many outputs? Is the output a final record, a cumulative result, or a replaceable update?
3. **Data sufficiency condition:** is a single row enough to decide, do we need all rows for a key, do we wait for snapshot end, or wait past a time boundary?
4. **Ordering and duplicates:** is the step order-dependent? Which idempotency key prevents replays from inflating results?
5. **Latency and resources:** maximum wait time, memory per key/window, batch size, state retention limits.
6. **Errors and recovery:** where invalid records go, how partially failed batches are handled, when offsets or checkpoints commit, and whether late events update or get dropped.

For example: “revenue per customer every 5 minutes based on order placement time” specifies **customer key + event-time window**, not just `groupingBy(customerId)`, and certainly cannot be replaced by a 5,000-order batch. “Write at most 500 orders per API call” specifies a **batch** to optimize I/O; it does not require waiting for every order of a customer.

## 3. Per Record: Independent Processing, Early Response

Choose record-level processing when deciding the output for an element **requires no inspection of other elements**. Common operations include string normalization, schema validation, unit conversion, derived field computation, and stateless filtering. The contract must clarify whether filtering turns one input into **0 or 1 output**, while `flatMap` can turn it into **0..n outputs**.

Java 17 example representing money as integer cents (`long`) to avoid `double` precision errors:

```java
import java.time.Instant;
import java.util.List;

record RawOrder(String orderId, String customerId,
                long amountCents, Instant eventTime) {}

record CleanOrder(String orderId, String customerId,
                  long amountCents, Instant eventTime) {}

class RecordProcessing {
    static List<CleanOrder> normalize(List<RawOrder> input) {
        return input.stream()
            .filter(o -> o != null
                && o.orderId() != null
                && o.customerId() != null
                && o.eventTime() != null
                && o.amountCents() > 0)
            .map(o -> new CleanOrder(
                o.orderId().strip(),
                o.customerId().strip().toUpperCase(java.util.Locale.ROOT),
                o.amountCents(),
                o.eventTime()))
            .filter(o -> !o.orderId().isEmpty() && !o.customerId().isEmpty())
            .toList();
    }
}
```

This illustrates a **stateless transformation across records**. In real systems, filtered-out invalid records should be counted, tagged with reasons, and routed to an error channel if the contract requires investigation; never silently lose data by default. If you need to detect duplicate `orderId` occurrences, that step is **no longer record-independent** because it must consult state or previously seen data.

**What to verify:** the same valid record always produces the same output; normalization rules are deterministic; outputs preserve trace identifiers; ordering is promised only if the source and execution mode support it. `parallelStream()` may boost throughput, but it does not make an order-dependent operation safe.

## 4. By Group: All Data for a Key Is Related

Choose group-level processing when the result depends on records sharing the **same business key**: total spend per customer, latest record per account, joining order headers with line items, or reconciling declared counts against actual line counts. Group keys must be stable, normalized beforehand, and have explicit rules for `null`/missing keys.

For **bounded** inputs, `Collectors.groupingBy` can aggregate by key:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class GroupProcessing {
    static Map<String, Long> totalByCustomer(List<CleanOrder> orders) {
        return orders.stream().collect(Collectors.groupingBy(
            CleanOrder::customerId,
            Collectors.reducing(0L, CleanOrder::amountCents, Math::addExact)
        ));
    }
}
```

Given `(KH01, 12_000)`, `(KH02, 5_000)`, `(KH01, 8_000)`, the output is `KH01 → 20_000`, `KH02 → 5_000` (in cents). `Math.addExact` explicitly throws on `long` overflow; for very large sums, use `BigDecimal` or a numeric type with sufficient range.

**Choosing grouping does not automatically answer “is the group complete?”** In a fully read file, you can conclude completeness at EOF **if** the file represents the committed complete dataset. In an unbounded stream, a key may recur indefinitely; accumulating in an unbounded `Map<key, aggregate>` causes state to grow without limit. You need group-closing boundaries, windows, TTLs, end markers, or periodic update emission rules.

When using `groupingBy` on large datasets, memory grows with the number of keys and per-key stored values. If you only need totals, use *reduce* as above rather than collecting a `List` of all elements. In distributed systems, records sharing a key must be partitioned compatibly, and partial merges must yield the exact same result; very “hot” keys can cause load imbalance.

**Specifically for joins**, grouping by key only organizes data. You must also specify 1–1, 1–n, or n–n cardinality and how unmatched rows are handled. If both sides contain multiple records per key, a Cartesian join per key multiplies rows; never assume “one row per key”.

## 5. By Batch: Operational and Performance Boundaries

A batch is a finite set shipped or processed together, typically to amortize DB/API call overhead and control pacing. A common policy is: **flush when N records accumulate, after at most T time, or at end of source**. Batch size N is a resource limit, not necessarily a business boundary.

The function below illustrates splitting a bounded source into batches of at most `maxBatchSize`. `List.copyOf` takes an immutable snapshot before reusing the buffer:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

class BatchProcessing {
    static <T> void forEachBatch(
            List<T> input, int maxBatchSize, Consumer<List<T>> sink) {
        if (maxBatchSize <= 0) {
            throw new IllegalArgumentException("maxBatchSize must be positive");
        }

        List<T> buffer = new ArrayList<>(maxBatchSize);
        for (T item : input) {
            buffer.add(item);
            if (buffer.size() == maxBatchSize) {
                sink.accept(List.copyOf(buffer));
                buffer.clear();
            }
        }
        if (!buffer.isEmpty()) {
            sink.accept(List.copyOf(buffer));
        }
    }
}
```

For example, `forEachBatch(orders, 500, dao::upsertOrders)` makes sense **if** `upsertOrders` accepts a list and supports idempotent rewrites. With 1,050 records, the three batches have sizes 500, 500, and 50; the trailing batch is not forgotten. This illustrates *batching over a bounded dataset*, without time-based flushing, retries, or unbounded-source control.

In a streaming pipeline, you must define a max wait time for partial batches; flushing only at 500 events can stall a record indefinitely on sparse streams. When the sink is slower than the source, use bounded buffers and **backpressure**, or throttle upstream consumption. An unbounded buffer turns slowness into an out-of-memory crash.

When a batch write fails after partial success, retrying the entire batch can cause duplicate writes. The contract must specify how to handle this: atomic transactions, `upsert` by stable key, idempotency keys, or per-element status tracking. Commit source offsets/checkpoints only after processing state is safely persisted per system guarantees. **A 500-record batch** does not automatically mean **a 500-record atomic transaction**.

## 6. By Window: Grouping Data Within a Rule-Defined Scope

Windows are used when results have boundaries defined by **time** or **event count**. Three common time-window types:

| Window type | Rule | Example | Contract details to specify |
|---|---|---|---|
| **Tumbling** (non-overlapping) | Each event belongs to exactly one fixed interval | `[10:00, 10:05)`, `[10:05, 10:10)` | Size, alignment offset, time zone |
| **Sliding** (overlapping) | Opens a window of length W every slide S | W = 10 minutes, S = 1 minute | One event can contribute to multiple windows |
| **Session** | Groups consecutive events per key while inactivity stays below a gap threshold | Session closes after 30 minutes of inactivity | Session key, gap threshold, merging sessions on late events |

A **count window** depends on event count, such as computing a result every 100 transactions; it must specify ordering and counting scope (global vs. per key). A count window is not equivalent to an “every 5 minutes” window.

### Event-Time vs. Processing-Time

- **Event-time** is when the event actually occurred in the data (`eventTime`). Suitable for business reporting that must reflect actual occurrence periods, though it must account for late events and bad timestamps.
- **Processing-time** is when the system processes the event. Easy to emit quickly, but network delays or replays can place the same event into a different window.

For example, customer `KH01` generates orders of 150 cents at `10:01`, 200 cents at `10:03`, and 300 cents at `10:07`. With 5-minute event-time tumbling windows: `[10:00, 10:05)` totals 350 cents; `[10:05, 10:10)` totals 300 cents. Using **half-open** intervals `[start, end)` ensures an event at exactly `10:05:00` belongs only to the second window.

When **all data is already in memory**, you can bucket by timestamp using Java Collections/Stream API:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record WindowKey(String customerId, Instant startInclusive) {}

class WindowProcessing {
    static Map<WindowKey, Long> totalsPerFiveMinutes(List<CleanOrder> input) {
        long sizeMs = Duration.ofMinutes(5).toMillis();
        return input.stream().collect(Collectors.toMap(
            order -> {
                long epochMs = order.eventTime().toEpochMilli();
                long windowStartMs = Math.floorDiv(epochMs, sizeMs) * sizeMs;
                return new WindowKey(order.customerId(),
                                     Instant.ofEpochMilli(windowStartMs));
            },
            CleanOrder::amountCents,
            Math::addExact
        ));
    }
}
```

This builds composite keys `(customerId, windowStart)` and sums per key. Alignment is UTC epoch; `floorDiv` also handles pre-epoch negative timestamps properly. **Limitation:** the function only processes a pre-collected bounded dataset. It does not detect late events, emit by watermark, evict state, or recover from failures. Those require a streaming contract and runtime.

### Window Closing, Watermarks, and Late Data

In an unbounded stream, passing `10:05` on the processing clock **does not prove** all events with event-time before `10:05` have arrived. A *watermark* estimates event-time progress; once the watermark passes the window end, the system can emit results per the chosen policy. Watermarks do not strictly guarantee no older event will still arrive.

Distinguish three cases:

1. **Provisional results:** an open window updates as new events arrive; downstream consumers must know the value can change.
2. **Window-close results:** emitted per watermark/completion policy; if late updates are allowed, include window identity and version or upsert/retraction semantics.
3. **Excessively late events:** beyond configured allowed lateness, route to a side channel, drop per approved policy, or trigger batch reconciliation; measure counts and impact.

Per-window state must be bounded and evicted once updates are no longer needed. For sliding or session windows, active window counts and state merging overhead can exceed tumbling windows. Switching to `processing-time` to reduce complexity changes **result semantics** and must be approved by data consumers.

## 7. Combining Units in a Pipeline

A payment event ingestion system might follow this flow:

```text
Raw payment events
  -> [RECORD] validate schema, normalize customerId/amount/eventTime
  -> [RECORD + STATE] deduplicate seen eventIds (if contract requires)
  -> [GROUP + WINDOW] sum amount by (customerId, 5-min event-time)
  -> [BATCH] group up to 500 finalized results to upsert into data warehouse
  -> [OUTPUT] report with windowStart, windowEnd, and revision version
```

The three corresponding questions are: **which rows are valid**, **which rows contribute to the same result**, and **how many rows are shipped per write**. The example uses both groups and windows: grouping only by customer loses the 5-minute boundary; windowing only by 5 minutes without customer keys mixes revenues across customers; turning the 500-row write batch into the summation unit makes results depend on performance tuning.

In distributed pipelines, partition by `(customerId, window)` so partial results combine under the right key. For sums, adding partial sums is valid if no events are lost or duplicated and overflow is guarded; for “first element” operations, ordering and tie-breaking rules must be explicit. Pass a stable result identity like `(customerId, windowStart, windowEnd)` so the sink can upsert and recover safely.

## 8. Quick Selection by Practical Scenario

| Requirement | Primary unit | Why | Mistake to avoid |
|---|---|---|---|
| Uppercase `customerId` and drop rows missing ID | Record | Each row can be decided independently | Hiding data errors when traceability is needed |
| Reconcile sum of line items for **one order** | Group by `orderId` | Needs all rows belonging to the same order | Concluding early before all order line items arrive |
| Write 20,000 rows to DB, max 500 rows/request | Batch | Bounds I/O operations | Forgetting to flush the final batch or duplicating on retry |
| Alert when errors spike in the last 10 minutes | Sliding window | Needs error count over a time span | Equating ingestion time with occurrence time |
| Compute daily revenue per store from continuous events | Group + event-time window | Needs both store key and business day | Omitting time zone, late events, and cutoff rules |
| Sum month-end closed transaction set | Group over finite snapshot batch | Bounded snapshot and keys to aggregate | Assuming a file is complete before snapshot confirmation |

**Rule of thumb:** if one record contains enough information to produce its output, prefer record-level processing. If multiple records of one entity determine the result, group by key. If the goal is bounding I/O or work per call, use batches. If results belong to a time or count scope, use windows and define closing rules. When requirements span multiple criteria, **combine** units rather than forcing a single label.

## 9. Contract Template for a Windowed Aggregation

Example contract specification before selecting a framework:

| Property | Example specification |
|---|---|
| Input | `eventId`, `customerId`, `amountCents > 0`, `eventTime` ISO-8601 UTC |
| Transformation unit | Each valid event, normalized `customerId` |
| Aggregation key | `(customerId, windowStart)` |
| Window | 5-minute tumbling, boundaries `[start, end)`, UTC event-time |
| Output | `customerId`, `windowStart`, `windowEnd`, `totalCents`, `revision` |
| Duplicate events | Deduplicate by `eventId` within the defined state retention scope |
| Closing/updating | Emit per watermark; if revising late results, increment `revision` and upsert by output key |
| Excessively late data | Route to reconciliation channel with monitoring counters |
| Sink writes | Batch up to 500 results or periodic flush; idempotent writes |
| Recovery | Checkpoint state alongside source progress; replay does not double count |

Values like *5 minutes*, *500 records*, and allowed lateness are **illustrative contract choices** that must be confirmed with business owners and infrastructure capacity; no single configuration fits all problems. `revision` is needed only if outputs can update; if only one final result is emitted, choose an immutable output contract instead.

## 10. Verifying the Chosen Processing Unit

Design tests around the properties the processing boundaries must preserve:

| Test | Input data | What to observe |
|---|---|---|
| **Order invariance** | Reorder independent orders or commutative sum elements | Equivalent results when the contract is order-independent |
| **Batch-size invariance** | Run same data with batch size 1, 100, 500 | Business result unchanged; trailing batch not lost |
| **Correct grouping** | Two interleaved keys, repeated keys | No cross-key mixing; missing keys handled per rule |
| **Window boundaries** | Events at `10:04:59.999` and `10:05:00.000` | Land in adjacent windows per `[start, end)` |
| **Late / too-late events** | Old event-time record arriving after watermark | Updated or routed to side channel per policy |
| **Replay / duplicates** | Resend same `eventId` and rerun batch after failure | No doubled amounts when idempotency is promised |
| **High load** | Many keys, one very hot key, slow sink | Memory/state bounded; backpressure engages; latency measured |
| **Bad data** | `null`, negative amount, invalid timestamp, sum overflow | Error channel and arithmetic handling match contract |

Specifically, testing **batch-size invariance** separates business logic errors from performance tuning: changing batch size may alter DB call counts and latency, but **must never change final revenue**. For windows, replay the same event set in **different arrival orders** to verify final outputs and late-update behavior.

### Self-Check Questions

1. Why might `groupingBy(customerId)` on an unbounded stream never produce a “final” result?
2. The same 10,000 events are written in batches of 100 and 1,000. Which business quantities must remain identical, and which operational metrics may differ?
3. Why might an event-time window `[10:00, 10:05)` need to accept events after 10:05 wall-clock time?
4. If you need revenue per **customer per day**, what components must the output key contain? Which time zone determines the day?
5. When writing a batch fails after the sink persisted part of it, what condition allows retrying without creating duplicates?

A good design defines **which data belongs to the same result**, **when a result is eligible for emission**, and **what happens when data arrives late, duplicated, or fails**. Only from that contract can you properly choose record, group, batch, window, or their right combination.
