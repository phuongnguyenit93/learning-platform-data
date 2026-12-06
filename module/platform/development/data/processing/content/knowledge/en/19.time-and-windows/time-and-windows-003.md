# Fixed Non-Overlapping Windows (Tumbling Window)

> **Chapter:** Time and Windows  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain a **tumbling window** as contiguous, equal-length, non-overlapping time intervals; distinguish it from sliding windows and session windows.
2. Assign an event to exactly one window based on **event time**, `[start, end)` boundaries, duration, and *alignment origin*.
3. Distinguish event time, ingestion time, and processing time, and understand why event arrival order can differ from business time order.
4. Write Java 17 code using `Instant`, `Math.floorDiv`, `BigDecimal`, and Java Collections to group, sum amounts, and count transactions in 5-minute windows.
5. Distinguish **results computed over a complete batch** from streaming results involving **watermarks**, late events, state retention, and re-emission/update policies.
6. Design partial aggregation and merging across chunks/partitions while controlling deduplication, record updates, effective time, memory, and backpressure.
7. Verify data at window boundaries, completeness, record counts, aggregated totals, and determinism on replay.

## 2. Why Group Data by Time Windows?

Suppose a system continuously receives payment transactions and needs to compute **the total paid amount per customer every 5 minutes**. Grouping only by `customerId` merges data across the entire day or entire history. Grouping only by day prevents observing fluctuations at a multi-minute granularity.

**Time windows** turn a long stream of events into subsets with well-defined time scopes. For 5-minute tumbling windows aligned to 10:00:

```text
UTC Time →
10:00             10:05             10:10             10:15
  |-----------------|-----------------|-----------------|
  [10:00, 10:05)   [10:05, 10:10)   [10:10, 10:15)
         W0                W1                W2
```

Each valid event is assigned to **exactly one** window according to the windowing timestamp. No two windows contain the same timestamp, and there are no gaps between consecutive windows.

A record at **10:04:59.999** belongs to `W0`; a record at exact **10:05:00.000** belongs to `W1`. The boundary at 10:05 counts toward the new window.

For revenue reporting, the output typically takes the form:

```text
(windowStart, windowEnd, customerId)
    → (sumAmount, transactionCount)
```

A tumbling window specifies only **the time range**. The aggregation (`SUM`, `COUNT`, `MIN`, top-K...), grouping keys (`customerId`, region...), filter conditions (`PAID`), and publication mode must still be defined separately.

## 3. Three Kinds of Time That Must Not Be Equated

| Concept | Meaning | Example |
|---|---|---|
| **Event time** | When the business action actually occurred, recorded in the event | Payment occurred at 10:03 |
| **Ingestion time** | When the system received or ingested the event into the source | Broker received event at 10:06 |
| **Processing time** | When a worker is processing the event | Task processed event at 10:08 |

An event can occur at 10:03, reach the broker at 10:06, and be processed at 10:08. If a report requires **revenue by payment time**, group by event time; if it requires **messages processed by the system per minute**, a processing-time window may be more appropriate.

**There is no natural rule that "later-arriving events belong to later windows."** That holds only when a contract intentionally chooses receipt/processing time as the windowing timestamp. Under event-time windows, an event arriving at 10:08 with `eventTime=10:03` still belongs to `[10:00,10:05)`; the system must handle its late arrival.

### Choosing a Timestamp as Part of the Contract

- Does the event timestamp exist, and does it have an unambiguous offset/zone?
- Is the source clock trustworthy? If a device sets a future timestamp, a validation policy is needed.
- Is precision in seconds, milliseconds, or nanoseconds?
- Can event time be modified in a new revision?
- Must reports reproduce identically on replay or when processing speed changes?

**Example:** two runs over the same data that call `Instant.now()` at processing time to assign windows can yield different outputs. If the goal is a reproducible business report, extract event time from validated source data and apply the exact same windowing rule.

## 4. Mathematical Definition of a Tumbling Window

Let:

- `D`: fixed window duration, e.g. `D=5 minutes=300 seconds`.
- `O`: alignment *origin*, e.g. `1970-01-01T00:00:00Z`.
- `t`: event timestamp on the same time axis.

Window index:

\[
k=\left\lfloor\frac{t-O}{D}\right\rfloor.
\]

Boundaries:

\[
\mathrm{start}(t)=O+kD,\qquad
\mathrm{end}(t)=\mathrm{start}(t)+D.
\]

The event belongs to the **half-open** interval:

\[
t\in[\mathrm{start}(t),\,\mathrm{end}(t)).
\]

Use **floor**, not round-to-nearest. Computing the index with integer division truncating toward zero for **pre-epoch** timestamps can assign negative timestamps to the wrong window; Java provides `Math.floorDiv` to handle this properly.

Example with UTC epoch alignment and `D=300 seconds`:

| Event time (UTC) | Assigned window |
|---|---|
| `2026-11-29T09:59:59.999Z` | `[09:55,10:00)` |
| `2026-11-29T10:00:00Z` | `[10:00,10:05)` |
| `2026-11-29T10:04:59.999Z` | `[10:00,10:05)` |
| `2026-11-29T10:05:00Z` | `[10:05,10:10)` |
| `2026-11-29T10:09:59.999Z` | `[10:05,10:10)` |
| `2026-11-29T10:10:00Z` | `[10:10,10:15)` |

### Both Duration and Alignment Origin Matter

Two systems both using "5-minute windows" with different origins can produce different results:

```text
Origin 10:00: [10:00,10:05), [10:05,10:10), ...
Origin 10:02: [10:02,10:07), [10:07,10:12), ...
```

To reconcile, agree on **duration, origin, timezone/time type, and timestamp precision**. Do not write `windowSize=5m` and assume every engine aligns windows identically.

## 5. Distinguishing Tumbling, Sliding, and Session Windows

| Type | Rule | How many windows does an event belong to? | Typical use cases |
|---|---|---|---|
| **Tumbling** | Contiguous, non-overlapping fixed intervals | **One** per valid timestamp | Revenue per 5 minutes, hourly event volume |
| **Sliding/Hopping** | Window size `D`, step `H`, usually `H < D` | Potentially **multiple** | 1-hour total updated every 5 minutes |
| **Session** | Grouped by activity, split when inactivity exceeds gap | Depends on session and key | User visits, action sequences |

For example, `D=10 minutes` and hop `H=5 minutes` create overlapping windows. A transaction at 10:07 falls into both `[10:00,10:10)` and `[10:05,10:15)`. With **5-minute tumbling**, the same transaction is assigned to only one 5-minute interval.

**Do not confuse "non-overlapping windows" with "no duplicate records."** If the same `eventId` is emitted twice by the source, both deliveries can still enter the same window and double `COUNT/SUM` unless the pipeline deduplicates appropriately.

## 6. Sample Revenue Problem with Out-of-Order Events

Illustrative contract:

- The source contains seven **events** with unique `eventId` across the set.
- Each event has `customerId`, `status`, `amountUsd`, and `eventTime`.
- Only `PAID` transactions are counted, after data validation.
- Amounts are non-negative `BigDecimal` USD with **exactly two decimal places**.
- 5-minute windows, UTC-epoch aligned; grouping key `(windowStart, customerId)`.
- `COUNT` counts **valid PAID payment events**, not unvalidated records or retries.
- A late-arriving record in a **complete finite batch** is still windowed by event time, not by its position in the source.

Input in **arrival order** (deliberately not ordered by time):

| Arrival order | eventId | customerId | status | USD | Event time UTC |
|---:|---|---|---|---:|---|
| 1 | `e-04` | `c-01` | PAID | 40.00 | 10:05:00 |
| 2 | `e-01` | `c-01` | PAID | 10.00 | 09:59:59.999 |
| 3 | `e-05` | `c-02` | PAID | 15.00 | 10:03:00 |
| 4 | `e-03` | `c-01` | PAID | 30.00 | 10:04:59.999 |
| 5 | `e-06` | `c-01` | PENDING | 100.00 | 10:04:00 |
| 6 | `e-02` | `c-01` | PAID | 20.00 | 10:00:00 |
| 7 | `e-07` | `c-01` | PAID | 5.00 | 10:09:59 |

All timestamps are on **2026-11-29 UTC**. Event `e-04` arrives before `e-03` despite a later event time. Event `e-06` falls in 10:00–10:05 temporally, but **contributes no revenue** because its status is `PENDING`.

Correct output:

| windowStart UTC | windowEnd UTC | customerId | sumUsd | count |
|---|---|---|---:|---:|
| 09:55 | 10:00 | `c-01` | 10.00 | 1 |
| 10:00 | 10:05 | `c-01` | 50.00 | 2 |
| 10:00 | 10:05 | `c-02` | 15.00 | 1 |
| 10:05 | 10:10 | `c-01` | 45.00 | 2 |

Reconciliation: `7 records read = 6 PAID + 1 PENDING`; total records across groups `1+2+1+2=6`; total USD `10+50+15+45=120.00`.

## 7. Complete Java 17: Window Assignment and Aggregation

The program below computes the result in a single pass over the full set, then splits the input into two chunks to compute **partial aggregates** and merge them. Both approaches must produce the exact same table. Create `TumblingWindowExample.java` and run with Java 17.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class TumblingWindowExample {
    private static final long WINDOW_SECONDS = 300L;

    enum Status { PAID, PENDING, FAILED }

    record Payment(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record WindowKey(Instant start, String customerId)
            implements Comparable<WindowKey> {
        @Override
        public int compareTo(WindowKey other) {
            int byStart = start.compareTo(other.start());
            return byStart != 0
                ? byStart
                : customerId.compareTo(other.customerId());
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats merge(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    static Payment payment(
            String id, String customerId, Status status,
            String amount, String isoTime) {
        return new Payment(
            id, customerId, status,
            new BigDecimal(amount), Instant.parse(isoTime)
        );
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null || p.eventTime() == null
                || p.amountUsd() == null
                || p.amountUsd().signum() < 0
                || p.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static Instant windowStart(Instant eventTime) {
        // Floor by UTC seconds, accurate even when t is pre-epoch.
        long epochSeconds = eventTime.getEpochSecond();
        long startSeconds =
            Math.floorDiv(epochSeconds, WINDOW_SECONDS) * WINDOW_SECONDS;
        return Instant.ofEpochSecond(startSeconds);
    }

    static Map<WindowKey, Stats> aggregate(
            Iterable<Payment> source) {
        Map<WindowKey, Stats> result = new HashMap<>();
        for (Payment p : source) {
            validate(p); // Validate every record before filtering.
            if (p.status() != Status.PAID) {
                continue;
            }
            WindowKey key = new WindowKey(
                windowStart(p.eventTime()), p.customerId());
            result.merge(
                key, new Stats(p.amountUsd(), 1L), Stats::merge
            );
        }
        return result;
    }

    static Map<WindowKey, Stats> merge(
            Map<WindowKey, Stats> left,
            Map<WindowKey, Stats> right) {
        Map<WindowKey, Stats> merged = new HashMap<>(left);
        right.forEach((key, value) ->
            merged.merge(key, value, Stats::merge)
        );
        return merged;
    }

    static String canonical(Map<WindowKey, Stats> result) {
        StringBuilder output = new StringBuilder();
        new TreeMap<>(result).forEach((key, stats) ->
            output.append(key.start()).append("|")
                .append(key.start().plusSeconds(WINDOW_SECONDS))
                .append("|").append(key.customerId())
                .append("|").append(stats.sum().toPlainString())
                .append("|").append(stats.count()).append("\n")
        );
        return output.toString();
    }

    public static void main(String[] args) {
        // Arrival order is not eventTime order.
        List<Payment> input = List.of(
            payment("e-04", "c-01", Status.PAID, "40.00",
                "2026-11-29T10:05:00Z"),
            payment("e-01", "c-01", Status.PAID, "10.00",
                "2026-11-29T09:59:59.999Z"),
            payment("e-05", "c-02", Status.PAID, "15.00",
                "2026-11-29T10:03:00Z"),
            payment("e-03", "c-01", Status.PAID, "30.00",
                "2026-11-29T10:04:59.999Z"),
            payment("e-06", "c-01", Status.PENDING, "100.00",
                "2026-11-29T10:04:00Z"),
            payment("e-02", "c-01", Status.PAID, "20.00",
                "2026-11-29T10:00:00Z"),
            payment("e-07", "c-01", Status.PAID, "5.00",
                "2026-11-29T10:09:59Z")
        );

        Map<WindowKey, Stats> direct = aggregate(input);
        Map<WindowKey, Stats> byPartitions = merge(
            aggregate(input.subList(0, 3)),
            aggregate(input.subList(3, input.size()))
        );

        String actual = canonical(byPartitions);
        String expected = String.join("\n",
            "2026-11-29T09:55:00Z|2026-11-29T10:00:00Z|c-01|10.00|1",
            "2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-01|50.00|2",
            "2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-02|15.00|1",
            "2026-11-29T10:05:00Z|2026-11-29T10:10:00Z|c-01|45.00|2"
        ) + "\n";

        long paidEvents = input.stream()
            .filter(p -> p.status() == Status.PAID).count();
        long groupedEvents = direct.values().stream()
            .mapToLong(Stats::count).sum();

        if (!direct.equals(byPartitions)
                || !actual.equals(expected)
                || paidEvents != 6 || groupedEvents != paidEvents) {
            throw new AssertionError("WINDOW_RECONCILIATION_FAILED");
        }

        System.out.print(actual);
        System.out.println("Reconciled=true");
    }
}
```

Expected output:

```text
2026-11-29T09:55:00Z|2026-11-29T10:00:00Z|c-01|10.00|1
2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-01|50.00|2
2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-02|15.00|1
2026-11-29T10:05:00Z|2026-11-29T10:10:00Z|c-01|45.00|2
Reconciled=true
```

### Key Points in the Program

1. `Instant` represents an absolute instant; `getEpochSecond()` and `Math.floorDiv` create UTC-epoch-aligned buckets. With a 300-second window, using the floored seconds preserves the correct bucket for timestamps with nanoseconds.
2. `WindowKey(start, customerId)` identifies both the **window** and the **customer**. Omitting `start` mixes data across windows; omitting `customerId` merges different customers erroneously.
3. `validate` runs before `filter(PAID)`. A `PENDING` record violating the schema is still an invalid record and must not be silently skipped if the contract requires validating the entire input.
4. `Map.merge` updates `Stats(sum,count)` per key. `BigDecimal` adds decimal amounts accurately; `Math.addExact` detects `long` count overflow.
5. `TreeMap` is only used during output for stable row ordering. `HashMap` does not guarantee iteration order, yet iteration order is not part of `SUM/COUNT` semantics.
6. The two partitions are not split by time: the same `WindowKey` can appear in both. The `merge` step adds partials under the **same** key to produce the global result.
7. Verification compares both computations against an **independent expected answer** and checks the `PAID` event count. Two computations using the same buggy function could still match each other; a hand-calculated reference serves as an additional check.

**Example limitations:** this is a complete, finite batch without watermarks, state TTL, deduplication, corrections, checkpoints, or a late-event side output. It illustrates **event-time window assignment and aggregation**, not a full streaming engine.

## 8. Stream API: Stateful Aggregation and Collector Choice

With the Java Stream API, finite data can be grouped directly by window key:

```java
// Placed in the same class as WindowKey, Stats, Payment,
// windowStart(), and validate() from the example above.
Map<WindowKey, Stats> grouped = input.stream()
    .map(p -> {
        validate(p);
        return p;
    })
    .filter(p -> p.status() == Status.PAID)
    .collect(java.util.stream.Collectors.toMap(
        p -> new WindowKey(
            windowStart(p.eventTime()), p.customerId()),
        p -> new Stats(p.amountUsd(), 1L),
        Stats::merge
    ));
```

This snippet calls `validate` inside `map` because processing requires checking every row; in real applications, validation can be separated into a distinct stage, especially when invalid records must be routed to quarantine rather than failing the whole batch.

### `groupingBy` vs. `toMap`

- `Collectors.groupingBy` creates groups per key; if the downstream collector retains a `List` of all events, memory usage can become large.
- `Collectors.toMap` with merge function `Stats::merge` directly maintains `(sum,count)` state per key, which is usually better when only summary metrics are needed.
- `Stream.sorted` by event time is **not required** for SUM/COUNT in batch if each record already carries a timestamp and the aggregation is order-independent; sorting the whole dataset can incur high memory cost.
- `parallelStream()` can reduce across parts, yet **does not automatically provide** watermarks, event-time timers, retries, or checkpoints. Avoid mutating a shared `HashMap` inside `forEach`.

Even when retaining only `Stats` per event, the result map still holds state proportional to the number of distinct `(windowStart,customerId)` keys. For unbounded sources, you must use a state-management and window-closing strategy; `collect(toMap)` on an infinite stream can never return a final result.

## 9. Tumbling Windows in Finite Batch

A batch with a fixed scope that has read all relevant events can:

1. Parse timestamps using the published schema.
2. Normalize keys, validate amounts, and deduplicate if required.
3. Filter candidate records and assign `windowStart` via the fixed formula.
4. Compute `SUM/COUNT` by `(windowStart,customerId)`.
5. Emit all groups after processing completes, reconciling against inputs and period metrics.

If the source is very large, you do not need to load the entire `List` into RAM. You can stream records row-by-row or chunk-by-chunk, updating the keyed map; if key cardinality is huge, use partial aggregation, hash partitioning/spill, or a database. Streaming row-by-row reduces **input** memory, yet the group map can still grow with the number of windows and keys.

### Batches Receiving Out-of-Order Records

Suppose within a file an event at 10:05 precedes an event at 10:04. Event-time grouping remains accurate because buckets are assigned from **each** record's timestamp. However, if a job reads only part of the source (e.g., missing a delayed file), you cannot claim the report is complete merely because each record landed in the right bucket.

For daily re-runs, define **data snapshots/ranges**, late/backfill rules, and report versions so prior periods are adjusted under controlled governance.

## 10. Streaming: Unclosed Windows Hold Only Provisional Results

An unbounded stream has no global "all events read" state. At any point during processing, state holds **provisional** totals for a window:

```text
Keyed state:
  (windowStart, customerId) -> (sumUsd, count)

On valid PAID event:
  start = windowStart(event.eventTime)
  state[(start, customerId)] += (amountUsd, 1)
```

Additional decisions are needed:

- **When to emit metrics?** On every event, every few seconds, when the watermark crosses end, or only when the window is considered complete.
- **Is output a snapshot or a delta?** Emitting the same window multiple times may require `UPSERT`, `UPDATE_BEFORE/AFTER`, or retraction, rather than appending totals and summing them.
- **What if an event arrives late?** Update the already-emitted window or route the event to a side output?
- **When to purge state?** Must balance the ability to correct old windows against memory and retention limits.

```mermaid
flowchart TD
    A[(Event stream)] --> B["Parse + validate + dedup if needed"]
    B --> C["Assign tumbling window by eventTime"]
    C --> D{"Window still updatable?"}
    D -->|Yes| E["Update keyed state: sum, count"]
    D -->|Closed| L[(Late / reconciliation sink)]
    E --> F{"Trigger / Watermark"}
    F -->|Not reached| G["Retain state"]
    F -->|Emit threshold reached| H["Emit snapshot/version"]
    H --> I[(Upsert/Changelog sink)]
    F -->|Eligible for cleanup| J["Cleanup per policy"]
```

Streaming engines typically manage keyed state, timers, watermarks, and checkpoints; the Java Collections code in Section 7 **does not replace** those components.

## 11. Watermarks and Window Closing Time

A **watermark** communicates the progress of **event time** observed by the system; it helps infer when older timestamps are unlikely to still arrive. It is **not** a processing-time clock and not absolute proof that every older event has arrived.

Consider window `[10:00,10:05)` with an allowed lateness of **2 minutes** past the end under an illustrative policy:

| Current watermark | Interpretation under illustrative policy |
|---|---|
| `10:04:30` | Before window end 10:05; continue accumulating |
| `10:05:00` | Can emit on-time result for the ended window |
| `10:06:00` | Can accept late events for the window if policy permits; emit update |
| `10:07:00` | Reached `end + allowedLateness`; window can be cleaned up/finalized |
| `10:08:00` | Events for the old window arriving now follow the overdue policy |

Simple model:

```text
windowEnd = 10:05:00
allowedLateness = 2 minutes
emit on-time when watermark >= windowEnd
close/cleanup when watermark >= windowEnd + allowedLateness
```

**This is a sample policy**, not a universal default contract across all frameworks. Some engines differ in repeated triggers, lateness semantics, or cleanup behavior; verify the API/version of your actual engine before implementing.

### Arrival Time Differs from Watermark

An event arriving at system clock 10:08 **is not enough to conclude** it is overdue. You must check the stream's watermark, applicable window, and lateness policy. Conversely, the watermark can advance ahead of some sources' event time; configure appropriate bounds and observe the actual late-event rate.

Watermarks should **not move backward** when viewed via engine-managed progress. In multi-partition streams, slow or idle partitions affect watermark merging and when windows emit. Never take the highest timestamp from one worker as the cluster-wide watermark without an appropriate protocol and policy.

## 12. Late Data: Drop, Update, or Reconcile?

Suppose window `[10:00,10:05)` for `c-01` was emitted as `sum=50.00,count=2`. Later, a valid payment of `20.00` with event time 10:04 arrives late, yet within allowed lateness.

**If business rules permit updates:** the new total must be `70.00,count=3`. The sink might receive:

```text
UPSERT key=(windowStart=10:00, customerId=c-01)
       value=(sum=70.00, count=3, resultVersion=2)
```

If a consumer reads both snapshots `50` and `70` and **adds them together**, it produces an erroneous revenue of `120`. Hence you must define whether output is a **current-state table**, **changelog**, or **delta**.

Valid policies depending on the goal:

| Late-event policy | Meaning | Trade-offs |
|---|---|---|
| **Drop with counting** | Stop updating old periods past a threshold | Simple, but reports can undercount |
| **Side output / quarantine** | Store overdue events for reconciliation or backfill | Needs compensation workflow and new version publishing |
| **Update/retraction** | Revise emitted window results with versions | Sink/consumers must handle mutations |
| **Wait longer before finalizing** | Improve completeness before final emission | Increases latency and state volume |
| **Reopen closed period** | Recompute and publish a correction | Operational, audit, and redistribution complexity |

Do not pick an arbitrary `allowedLateness` just to reduce RAM if the system needs to capture all transactions; it is a **completeness-vs-latency** commitment that directly affects numbers.

## 13. Duplicates and Mutable Sources

A tumbling window is not a deduplicator. If `eventId=e-02` is emitted twice with the same amount and time, naive addition counts it twice in the same window. You must decide the **unit of uniqueness**: message ID, payment ID, transaction version, or a composite key.

### At What Scope Should Deduplication Happen?

- **Within one window:** `(windowStart,eventId)` may suffice when the source guarantees the same event ID never changes its event time.
- **Across the transaction scope:** by `paymentId` if records can move across windows due to corrections; per-window dedup alone cannot prevent the same payment appearing in two windows.
- **Within a bounded retention horizon:** TTL must cover the contracted replay horizon; expiring TTL early can let old duplicates be accepted again.

### Modifying Timestamp or Amount

If a payment contributed `(100.00,1)` to `[10:00,10:05)` and a new revision determines the payment actually belongs to `[10:05,10:10)` with `amount=90.00`, you must do:

```text
Old window [10:00,10:05): -(100.00, 1)
New window [10:05,10:10): +(90.00, 1)
```

Simply adding the new record to the new window **double-counts** the transaction. Doing this properly requires per-ID current-row state, before/after images, or recomputation/backfill. If the old window was already purged by TTL, apply the historical-period adjustment policy instead of mutating one side only.

In strictly **immutable append-only event** systems, per-event retraction may not be needed; however, with CDC/UPSERT/DELETE, keeping current record state and versions is mandatory if reports must reflect the latest state.

## 14. Keyed Aggregation Within a Window: groupBy, Join, and Filter

A tumbling window can contain multiple keyed groups. For instance, computing `SUM(amount)` by `(windowStart,region)` requires knowing `region` from the order or from a joined customer table.

Typical pipeline:

```text
Source → Parse/Validate → Normalize keys + timestamp
       → Dedup (if needed) → Filter PAID
       → Join/enrich region by snapshot or as-of (if needed)
       → Assign tumbling window
       → groupBy(windowStart, region)
       → sum/count → finalize → sink
```

**Do not arbitrarily reorder stages if doing so changes the record set or grouping keys.** A `status=PAID` filter independent of `region` can precede enrichment if other sinks/audits are preserved. However, if filtering depends on `customerTier` obtained from a join, reference enrichment must come first.

### When Joined Data Changes Over Time

Customer `c-01` upgrades from `SILVER` to `GOLD` at 10:05. Reports for "tier at transaction time" vs. "current tier" are two different contracts. Looking up only the current profile when recomputing the 10:00 window can wrongly shift historical revenue from SILVER to GOLD. Use versions/snapshots or temporal/as-of joins when the contract demands historical accuracy.

### Join Cardinality

A payment joining against two qualifying profiles can produce **two rows**. Summing directly doubles the money. Define rules to pick exactly one effective profile, or acknowledge a one-to-many join and design the aggregation accordingly; tumbling windows do not fix cardinality bugs.

### Empty Windows

`groupBy` creates groups only where at least one contributing record exists. If time slots **with zero transactions** must appear as `sum=0,count=0`, generate a reporting calendar of windows and **left join** metrics onto it. Do not treat "missing group" as a source read error if the contract only outputs populated groups.

## 15. Partial Aggregation and Distributed Processing

A source split across chunks/partitions can be locally aggregated and then merged:

```mermaid
flowchart LR
    P1[(Partition A)] --> A["Local aggregate by window + customer"]
    P2[(Partition B)] --> B["Local aggregate by window + customer"]
    P3[(Partition C)] --> C["Local aggregate by window + customer"]
    A --> M["Merge partials sharing WindowKey"]
    B --> M
    C --> M
    M --> F["Finalize + version"]
    F --> S[(Sink)]
```

For `Stats(sum,count)`, the merge operation:

\[
(s_1,c_1)\oplus(s_2,c_2)=(s_1+s_2,c_1+c_2)
\]

is associative and commutative under exact arithmetic when contributions do not overlap and counts do not overflow. Therefore, **two partitions sharing the same window key** can still compute in parallel; you do not have to route the whole window to a single worker upfront as long as the merge step is correct.

### Three Frequently Forgotten Conditions

1. **Identical window definition:** all workers share the same `D`, origin, event-time interpretation, and timezone/normalization. If worker A aligns to 10:00 and worker B aligns to 10:02, the same transaction lands in incompatible buckets.
2. **Identical eligibility:** all workers validate, deduplicate, and filter `PAID` by the exact same rules. One worker with a mismatched schema or error state corrupts the total.
3. **No duplicate merges:** task retries can resubmit an old partial. `SUM` is not idempotent; you must accept one effective partial per `(jobId,partitionId,batchId,attempt)` or use explicit transactions/checkpoints/idempotency.

For `AVG`, partials must carry `(sum,count)` before dividing; never add rounded averages. `COUNT(DISTINCT id)` cannot sum per-partition distinct counts if IDs span partitions. For windows with updates/retractions, state and merge protocols must support negative adjustments or group rebuilds.

## 16. SQL: Grouping by 5-Minute Windows

In PostgreSQL 14 and later, `date_bin` assigns timestamps to uniform windows from an origin. Consider a `payments` table with `event_time` of type `timestamptz` and `amount_usd` of type `numeric`:

```sql
WITH bucketed AS (
    SELECT
        customer_id,
        amount_usd,
        date_bin(
            INTERVAL '5 minutes',
            event_time,
            TIMESTAMPTZ '1970-01-01 00:00:00+00'
        ) AS window_start
    FROM payments
    WHERE status = 'PAID'
)
SELECT
    window_start,
    window_start + INTERVAL '5 minutes' AS window_end,
    customer_id,
    SUM(amount_usd) AS sum_usd,
    COUNT(*) AS payment_count
FROM bucketed
GROUP BY window_start, customer_id
ORDER BY window_start, customer_id;
```

Conditions:

- `status` and `amount_usd` have been validated per contract, and `event_time` stores timezone-aware instants.
- The input table represents valid effective payments/events without un-deduplicated retry copies.
- Uses **the same UTC origin** as Java; the client session timezone affects only `timestamptz` formatting, not the underlying instant.
- `COUNT(*)` counts every row after filtering. If `amount_usd` can be `NULL`, `SUM` and `COUNT(*)` behave differently; decide whether to reject nulls or use `COUNT(amount_usd)`.

This is a **batch query over a data snapshot**, not a solution for watermarks, late-event cleanup, or changelogs. Other database engines have different bucketing syntax; avoid copying `date_bin` without checking DB version and column types.

## 17. Timezones, Calendar Days, and DST Boundaries

The 5-minute tumbling window in the example has a **fixed absolute length of 300 seconds**, aligned to the UTC epoch. To display in Vietnam time:

```java
import java.time.ZoneId;
import java.time.Instant;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant start = Instant.parse("2026-11-29T10:00:00Z");
System.out.println(start.atZone(zone));
// 2026-11-29T17:00+07:00[Asia/Ho_Chi_Minh]
```

**Converting timezone for display** differs from **changing the window alignment origin**. When building reporting schedules in local time, design origin and offsets consistently with the goal.

### A "Local Day" Window Is Not Always 86,400 Seconds

If each window must be **one calendar day in a `ZoneId` observing Daylight Saving Time (DST)**, transition days can be 23 or 25 hours long. Never divide epoch seconds into fixed 86,400-second buckets and call that "one local day" everywhere.

For daily **calendar tumbling windows**:

```text
windowStart = LocalDate.atStartOfDay(zone).toInstant()
windowEnd   = LocalDate.plusDays(1).atStartOfDay(zone).toInstant()
```

Determine the date via `eventTime.atZone(zone).toLocalDate()` and the system's historical timezone rules. `Asia/Ho_Chi_Minh` does not currently observe DST, yet designs must stay valid when extended to DST zones.

### Machine Default Timezone Must Not Alter Data

Never rely on `ZoneId.systemDefault()` once a report specifies a business zone. Two workers on machines with different default timezones can assign the same event to two different days, especially with local-day/hour windows.

## 18. State, Memory Bounds, and Backpressure

A 5-minute window does not mean the system keeps only one window at a time. With event time and lateness, it may simultaneously hold:

- Windows currently receiving new events.
- Windows that have emitted on-time results yet remain open for late events.
- State per `customerId` **key**, not just one global sum.
- Deduplication/version metadata and lookup tables if used.

Regarding growth, basic aggregation state scales roughly as:

\[
O(\text{number of active }(\text{windowStart},\text{customerId})\text{ pairs}).
\]

With one million distinct customers and 12 retained windows, entry count can become huge even if each entry holds only `(sum,count)`. TTL, state quotas, disk-backed state/spill, and backpressure must be sized to real data.

### Resource Control Tips

| Resource | Measure |
|---|---|
| Active windows | Watermark, allowed lateness, cleanup timers, and period-closing policy |
| Keys per window | Measure cardinality, choose minimal aggregation state, consider state store |
| Memory/heap | Avoid unbounded `collect(toList())`; bound buffers and queues |
| CPU | Partial aggregation, `O(1)` amortized per-key updates, avoid full sorts |
| Sink writes | Bounded batches/upserts/changelogs; avoid emitting snapshot per event unless needed |
| Backpressure | Slow down upstream when state/sink/queues saturate; avoid unbounded pending work |
| Partition skew | Monitor hot keys, partitioning strategies, and multi-level merges |
| Checkpoints | Measure state bytes/duration; expire unneeded metadata |

**Dropping valid data or evicting state too early is not a valid performance optimization** if it breaks the report's completeness commitment.

## 19. Data Quality, Failures, and Recovery

Common failure modes:

| Situation | Potential distortion | Handling rule |
|---|---|---|
| Timestamp missing `Z` or offset | Wrong window due to implicit timezone | Parse against explicit schema; reject/quarantine when indeterminate |
| Timestamp out of allowed range | Creates windows far in past/future; unbounded state | Define valid range and side output |
| Bad amount/status row | Corrupts sum or count | Validate before filtering and aggregating |
| Duplicate `eventId` | `COUNT/SUM` doubled | Deduplicate by ID/version with proper scope and TTL |
| Window defined as `[start,end]` | Boundary events counted twice | Use `[start,end)` |
| Two workers use different origins | One event maps to two different window keys | Pin window spec/version job-wide |
| Watermark advances too early | Valid events marked late and dropped | Measure late rate, tune bound, use side output |
| Revision alters `eventTime` | Retains contribution in old window | Retract old key, add new key |
| Sink appends multiple snapshots | Consumers double-count snapshots | Versioned upsert/changelog |
| Task retries after failed checkpoint | Partial added multiple times | Idempotent merge/commit, attempt ID |
| State evicted before correction arrives | Cannot retract old contribution | TTL/replay horizon or backfill |
| No input events in a window | No zero row emitted even if consumer expects it | Generate window calendar and left-join per contract |

### Recovery Is More Than Restoring a `Map`

For streaming, group state, dedup/versions, watermarks/timers, read progress, and sink state must all remain consistent. If a sink received `sum=50` before a worker crashed prior to checkpointing, replay may re-emit it. An output snapshot keyed by `(windowStart,customerId)` with versioning/idempotency is generally safer than appending unkeyed transactional deltas.

In batch, when writing period outputs, write to staging by `jobId` and publish only after all partitions finish and reconciliation checks match. Do not treat a window's partial output as **final** merely because a worker finished one chunk.

## 20. Verifying Tumbling Window Correctness

### Core Invariants

1. For any valid timestamp `t`, there exists exactly one window `W` such that `W.start <= t < W.end`.
2. `W.end - W.start = D` for **fixed-duration** tumbling windows.
3. Two consecutive windows satisfy `end(W_i) = start(W_{i+1})`, with no overlaps and no gaps.
4. Every valid eligible record is assigned to exactly one `(windowStart,key)` group when no complex dedup/updates apply.
5. Sum of `group.count` equals the number of eligible input events after validation/deduplication.
6. Sum of `group.sum` equals the sum of amounts of all contributing events, with no duplicates or omissions.
7. Given the same snapshot, origin/zone/filter, results must remain identical when reordering inputs or changing partitioning, for commutative exact aggregations like `SUM/COUNT`.
8. When updates/retractions occur, current state must equal a **rebuild from the current records**, not simply the sum of every CDC message ever received.

### Recommended Test Cases

| Case | Data | Expected |
|---|---|---|
| Exact `start` | `10:00:00.000` | Belongs to `[10:00,10:05)` |
| Just before `end` | `10:04:59.999` | Still in first window |
| Exact `end` | `10:05:00.000` | Belongs to next window |
| Pre-epoch | `1969-12-31T23:59:59Z` | `Math.floorDiv` assigns `[23:55,00:00)` |
| Empty input | `[]` | Empty map; no phantom groups |
| One customer across windows | `10:04` and `10:05` | Two temporal groups, not summed together |
| Two customers in same window | `c-01`, `c-02` | Two groups, keys not merged |
| Arrival order != event time | `10:05` arrives before `10:03` | Batch result still follows event time |
| `PENDING` event | Valid timestamp, large amount | Contributes nothing to `PAID SUM/COUNT` |
| Invalid status or amount | `null`, wrong precision/scale | Rejected/quarantined per contract |
| Replayed event ID | Same timestamp/payload | Counted once when dedup required |
| Late event before cleanup | Window emitted on-time | Update/retraction per policy |
| Late event after cleanup | Window finalized | Side output/backfill/drop with metrics |
| Revision shifts `eventTime` | Moves from 10:04 to 10:06 | Subtract from old window, add to new window |
| Different chunks/partitions | Same dataset, varied splits | Partial + merge equals direct |
| Different worker default timezone | UTC vs VN host | Result unchanged if rules are pinned |
| Replay after sink/checkpoint error | Same window snapshot re-emitted | Results not double-counted |

### Testing Across Multiple Configurations Instead of One Example

Generate events with timestamps around multiple boundaries, including pre-epoch. With the same `D` and origin, verify:

```text
direct(allEvents)
    ==
merge(partial(chunk1), partial(chunk2), ..., partial(chunkN))
```

across varied chunk splits and completion orders. When all events are append-only and amounts use exact `BigDecimal`, this invariant should hold. If an algorithm uses "keep first arriving event" or processing time, adjust the test property because processing order becomes meaningful.

**Do not check only global USD total.** Two windows can have opposite errors that cancel out in the grand total. Compare by **windowStart, windowEnd, customerId, SUM, COUNT**, plus rejected/late/duplicate event counts.

## 21. Step-by-Step Design Process for a Tumbling Window Pipeline

1. **Define the goal:** aggregate by business occurrence time, receipt time, or processing time?
2. **Lock down the window spec:** duration `D`, origin/alignment, timezone or calendar semantics, half-open intervals, and rule version.
3. **Lock down keys and candidate set:** event types, ID/dedup key, status filters, reference data, and join cardinality.
4. **Choose state:** `(sum,count)` or another structure; decide when event lists/versions are needed for corrections.
5. **Choose publication strategy:** on-time emission, late updates, final-only, output snapshot/changelog, and sink keys/versions.
6. **Design watermarks:** progress rules, idle partitions, allowed lateness, cleanup/TTL, side outputs/backfills.
7. **Choose parallelism:** partials by `(window,key)`, global merge, keyed ownership when state is mutable, and checkpoints.
8. **Size resources:** limits for memory/state/queues, backpressure, rate limits, disk spill if needed, and retention periods.
9. **Establish reconciliation:** events read, valid, rejected, duplicated, overdue, groups, and metrics; test window boundaries.
10. **Test replay and corrections:** event-time/amount updates, retries/duplicates, checkpoints, and republishing result versions.

Design artifacts should include a **window specification**, pipeline diagram, state/sink schemas, late-event policy table, and a boundary test suite ensuring all workers and runs share the exact same window definition.

## 22. Practice Exercises

**Exercise 1 — Window assignment.** Five-minute windows aligned to 10:00 UTC. Bucket these timestamps: `09:59:59.999`, `10:00:00`, `10:04:59.999`, `10:05:00`, `10:09:59`, and `10:10:00`. Explain why closed intervals `[start,end]` are not used on both ends.

**Exercise 2 — Java 17.** Change `WINDOW_SECONDS=300` to 900 seconds and recompute the answer for `TumblingWindowExample`. Add an event at `2026-11-29T09:45:00Z` and check its bucketing. Compare direct aggregation with merging three chunks.

**Exercise 3 — Filtering and deduplication.** Three messages with `eventId=e-01` are redelivered across retries for a single real payment, alongside a `PENDING` message with an invalid amount. Design the ordering of validation, deduplication, and filtering so that money is not double-counted and source errors are not hidden.

**Exercise 4 — Watermark.** For window `[10:00,10:05)` and `allowedLateness=2 minutes`, describe behavior when the watermark is `10:04`, `10:05:30`, `10:06:59`, and `10:07:00`. If an event at 10:04 arrives past the final boundary, how should the sink handle it under one of the chosen policies?

**Exercise 5 — Event-time update.** Payment `p-01` was counted at 10:04 with amount 100.00; a new revision sets event time to 10:05:01 and amount to 90.00. List every delta by `(windowStart,customerId)`, before-image/version requirements, and how to handle it if the old window was already cleaned up.

**Exercise 6 — Distributed processing and resources.** Three workers receive events for the same customer across multiple partitions. Design local aggregation, merging by window key, protection against duplicate partial retries, and cluster-wide watermarks. Compute the maximum number of state keys with 100,000 customers and 10 simultaneously retained windows.

**Exercise 7 — SQL and timezone.** Write a query for 15-minute windows by `event_time` of type `timestamptz`, outputting labels in `Asia/Ho_Chi_Minh`. Explain why a calendar day in a DST zone should not be assumed equal to 86,400 seconds.

**Exercise 8 — End-of-period verification.** A batch reads 1,000 rows: 900 `PAID`, 80 `PENDING`, and 20 validation errors. After deduplication, 890 unique `PAID` events remain. Write the reconciliation equations across validation/dedup/filtering and distinguish events read, payments counted, and window/groups emitted.

### Takeaway

**Tumbling windows divide the time axis into fixed, non-overlapping intervals and assign each event to exactly one window according to the chosen timestamp.** Correct results require agreement on `[start,end)`, duration, origin, event time vs. processing time, grouping keys, and deduplication rules. In batch, results can be reconciled against full-source computations; streaming additionally requires watermarks, late-event policies, state TTL, retractions, checkpoints, and versioned sinks. When running in parallel or distributed mode, merge only partials sharing the same window definition and keys, while protecting outputs from replays and double-counting.
