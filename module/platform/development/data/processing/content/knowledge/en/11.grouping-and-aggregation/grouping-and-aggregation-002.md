# Counting, Summing, Extrema, and Group Statistics

A sales system might ask: “Yesterday, **how many payment transactions** were there, what was the **total amount**, what were the **smallest and largest transactions**, what was the **average per transaction**, and **how many distinct customers** transacted in each segment?” These questions share a single principle: **define the grouping key, select eligible valid records, and maintain statistical measures for each group**.

However, these metrics do not share the same semantics: `count` counts elements, `sum` adds values, `min/max` pick extrema, `avg` divides the sum by the observation count, while `countDistinct` requires identifying unique values. Results can be wrong if you group by the wrong date/timezone, a join duplicates records, or events are redelivered without deduplication.

This lesson belongs to the **Grouping and Aggregation** chapter of the **DATA_PROCESSING** module. It applies **Java Collections and the Stream API** to normalization, filtering, transformation, joining, grouping, and aggregation, while distinguishing execution over bounded datasets (batch), continuous data (streaming), and distributed processing, accounting for **state, time windows, backpressure, errors, and result verification**.

## 1. Grouping Keys Determine the Meaning of Every Statistic

Before writing formulas, define **what a group is**. For example, revenue can be calculated as:

| Metric | Grouping key | Question answered |
| --- | --- | --- |
| Total revenue | No grouping dimension, evaluated over a specific input scope | What is the total across the entire set of eligible transactions? |
| Daily revenue | `businessDay` | How much money was made each day in the business timezone? |
| Revenue by day and segment | `(businessDay, segment)` | Within each day, how much did each segment contribute? |
| Revenue by customer | `(tenantId, customerId)` | How much did each customer within each tenant contribute? |
| Transaction count per window | `(windowStart, paymentMethod)` | Within each 5-minute interval, which payment methods were used? |

Two transactions with the same `businessDay` and `segment` belong to the same group even if their `eventId` and `orderId` differ. Conversely, the same `customerId` can fall into different daily groups.

```mermaid
flowchart LR
    A["Payment event source"] --> B["Normalize and validate"]
    B --> C["Deduplicate, business filter"]
    C --> D["Join segment, determine businessDay"]
    D --> E["groupBy(businessDay, segment)"]
    E --> F["count, sum, min, max, avg, distinct"]
    F --> G["Verify and write output"]
    B -->|Contract violation| X["Quarantine / audit"]
    C -->|Valid but out of metric scope| Y["Excluded / metric"]
```

**A grouping key is not a record identity key.** An `eventId` detects duplicate event deliveries; an `orderId` identifies an order; a `GroupKey` aggregates multiple events/orders into metrics. If you need to count **orders** rather than **events**, you must have a rule governing how many payment events an order can generate.

### Normalizing Before Building Keys

- Parse `eventTime` with offset into an `Instant`, then convert to `LocalDate` in `Asia/Ho_Chi_Minh` if reporting by Vietnam date.
- Normalize enum/segment codes per contract; do not assume all identifiers are case-insensitive.
- When joining `customerId -> segment`, pick the **snapshot or effective version** appropriate for the metric; ensure the reference table is unique by key.
- Filter by the exact time range and `status`, and deduplicate before summing revenue; if the source emits adjustments/revisions, pick a consistent state or ledger entry model.

For example, `2026-11-28T17:05:00Z` is **00:05 on Nov 29 in Vietnam time**; using the date part of the UTC string as `businessDay` places it in the wrong group even though `sum` runs properly.

## 2. Fundamental Measures on a Group

Suppose group `g` consists of unique, valid, eligible records with monetary values `x1, x2, ..., xn`. We define:

| Measure | Formula / meaning | Implementation notes |
| --- | --- | --- |
| **Count** | `n` = number of records in group | Count the **unit under consideration**: event, transaction, or order |
| **Sum** | `S = x1 + x2 + ... + xn` | Preserve unit and precision; for money use `BigDecimal` |
| **Min** | Smallest value in a non-empty set | No valid `min` exists when a group is empty |
| **Max** | Largest value in a non-empty set | If you need which record achieved the extremum, track its key and tie-breaking rule |
| **Average** | `mean = S / n` when `n > 0` | Divide over the exact set summed; specify scale/rounding |
| **Count distinct** | Number of unique values of a field | Differs from `count` when one customer has multiple transactions |

In the example table, metrics are computed over a **multiset** (a set allowing duplicates): two distinct valid events with the same amount are both counted in `count` and `sum`.

Example group with three transactions:

```text
amountVnd = [50_000, 50_000, 150_000]
count = 3
sum = 250_000 VND
min = 50_000 VND
max = 150_000 VND
avg = 83_333.33 VND / transaction (rounded to 2 decimals)
```

If the first two transactions belong to customer `C1` and the third to `C2`, then `distinctCustomers = 2`, not 3. Meanwhile, **the number of distinct monetary amounts** is also 2, but that is a different metric because a different field was chosen for distinct counting.

### 2.1. How Does Count Differ from Count Distinct?

In Java:

```java
long paymentEventCount = events.stream().count();
long uniqueCustomerCount = events.stream()
    .map(Event::customerId)
    .distinct()
    .count();
```

Use `distinct()` only when **equality** of values matches business semantics. In a multi-tenant system, `customerId=C1` in `T1` may differ from `C1` in `T2`; the distinct key must then be `(tenantId, customerId)`.

**Do not count customers by calling `distinct()` on the entire event object**: two different events from the same customer still have different `eventId`s, so both will remain.

### 2.2. How Does Sum Differ from Average?

An average must use the right denominator. Given group A with 2 transactions totaling 100,000 VND and group B with 8 transactions totaling 800,000 VND:

```text
avg(A) = 50_000
avg(B) = 100_000
overall avg = (100_000 + 800_000) / (2 + 8) = 90_000 VND
```

**The average of the two group averages** is `(50_000 + 100_000)/2 = 75_000`, which is **not** the overall average because the two groups have different transaction counts. When aggregating across groups or workers, combine **`(sum, count)`** and divide only at the final step.

### 2.3. Min/Max May Require the Record and a Tie-Breaking Policy

If you want to find the “largest transaction in each group”, returning only `maxAmount` does not tell you which `eventId` produced it. Use a secondary key to handle **ties at the extremum**:

```java
var biggest = groupEvents.stream()
    .max(Comparator.comparing(Event::amountVnd)
        .thenComparing(Event::eventId));
```

With this comparator, on a tie in amount, `max` picks the lexicographically larger `eventId`—it **does not automatically pick the earliest event**. If you want the earliest event, write the appropriate comparator and document it in the contract.

## 3. Null Values, Negative Numbers, Precision, and Units

Aggregations are meaningful only when inputs are well-defined.

| Scenario | What to decide explicitly | Why it matters |
| --- | --- | --- |
| No records in group | `count=0`, `sum=0` may be a convention; `min/max/avg` are undefined | Do not replace an empty `min/max` with 0, as it skews extrema |
| `null` amount | Quarantine, omit from metric, or compute separately per contract | `null` does not implicitly mean 0 |
| Negative amount | May be an error or a valid refund depending on the model | E.g., non-negative money contracts must quarantine rather than silently subtract |
| `double` values | Binary representation error; addition order affects result | Revenue typically uses `BigDecimal` or integers in the smallest currency unit |
| Multiple currencies | Must group by currency or convert using versioned rates | Summing VND and USD directly is meaningless |
| Timestamp without timezone | Cannot reliably derive business day | Parse with offset or clear source rules |
| Huge groups | `Map` state can exceed RAM | Needs partitioning, disk spill, or distributed processing |

In SQL, `COUNT(*)` counts all rows; `COUNT(amount)` typically counts only non-`NULL` values. Java's Stream API does not implicitly apply this SQL semantic: `stream.count()` counts elements, and to count only populated amounts you must filter intentionally. Never compare two metrics with **different denominators** and assume there is a discrepancy.

With `BigDecimal`, an average may be non-terminating:

```java
BigDecimal average = sum.divide(
    BigDecimal.valueOf(count), 2, RoundingMode.HALF_UP
);
```

This code is valid only when `count > 0`. The `HALF_UP` rounding mode and two decimal places are an **illustrative policy**, not a universal default for every report. If the business requires different precision, round only at the agreed layer.

## 4. Java 17: Accumulating Multiple Statistics in One Grouping Pass

The self-contained example below processes a simple batch. Steps:

1. Normalize `status`, VND amount, and `eventTime`; join `customerId` with a given segment snapshot.
2. Record invalid records, duplicate deliveries, and unique valid records by `eventId`.
3. Filter valid records with `status=PAID`.
4. Group by **`(businessDay, segment)`** using `Collectors.groupingBy`.
5. A **custom `Collector`** accumulates `count`, `sum`, `min`, `max`, the set of distinct customers, and supports merging partial statistics.
6. Reconcile both **record counts and amounts** after aggregation.

Illustrative contract: each `eventId` identifies an event from one source; same ID and same normalized content is a duplicate delivery, while same ID with different content is quarantined. `CANCELLED` is valid but does not contribute to revenue. The segment snapshot has unique keys and covers all eligible customers; missing customers are quarantined. Amounts are non-negative integers in VND.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class GroupingStatisticsDemo {
    record RawEvent(String sourceRef, String eventId,
                    String customerId, String status,
                    String amountVnd, String eventTime) {}

    record Event(String eventId, String customerId, String status,
                 BigDecimal amountVnd, Instant eventTime,
                 LocalDate businessDay, String segment) {}

    record GroupKey(LocalDate day, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    record Decision(String sourceRef, String kind, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String code) {
        if (text == null || text.isBlank()) {
            throw new DataProblem(code);
        }
        return text.trim();
    }

    static Event normalize(RawEvent raw, Map<String, String> segments) {
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        String time = required(raw.eventTime(), "MISSING_TIMESTAMP");
        Instant instant;
        try {
            instant = OffsetDateTime.parse(time).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_TIMESTAMP");
        }

        String segment = segments.get(customer);
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }
        LocalDate day = instant.atZone(REPORT_ZONE).toLocalDate();
        return new Event(id, customer, status, amount,
                         instant, day, segment);
    }

    static final class Statistics {
        long count;
        BigDecimal sum = BigDecimal.ZERO;
        BigDecimal min;
        BigDecimal max;
        final Set<String> customers = new HashSet<>();

        void add(Event event) {
            BigDecimal amount = event.amountVnd();
            count++;
            sum = sum.add(amount);
            if (min == null || amount.compareTo(min) < 0) min = amount;
            if (max == null || amount.compareTo(max) > 0) max = amount;
            customers.add(event.customerId());
        }

        // Combiner allows merging states of two partial groups.
        Statistics merge(Statistics other) {
            count += other.count;
            sum = sum.add(other.sum);
            if (other.min != null
                    && (min == null || other.min.compareTo(min) < 0)) {
                min = other.min;
            }
            if (other.max != null
                    && (max == null || other.max.compareTo(max) > 0)) {
                max = other.max;
            }
            customers.addAll(other.customers);
            return this;
        }

        BigDecimal average() {
            if (count == 0) {
                throw new IllegalStateException("EMPTY_GROUP");
            }
            return sum.divide(
                BigDecimal.valueOf(count), 2, RoundingMode.HALF_UP);
        }

        int distinctCustomers() { return customers.size(); }
    }

    public static void main(String[] args) {
        // A reference snapshot where each customerId has one segment.
        Map<String, String> segments =
            Map.of("C1", "VIP", "C2", "NEW");
        List<RawEvent> received = List.of(
            new RawEvent("orders#1", "E1", "C1", "PAID", "100000",
                         "2026-11-28T16:50:00Z"),
            new RawEvent("orders#2", "E2", "C2", "PAID", "50000",
                         "2026-11-28T17:05:00Z"),
            new RawEvent("orders#3", "E3", "C1", "PAID", "150000",
                         "2026-11-29T01:00:00+07:00"),
            new RawEvent("orders#4", "E4", "C2", "CANCELLED", "70000",
                         "2026-11-29T02:00:00+07:00"),
            new RawEvent("orders#5", "E5", "C1", "PAID", "250000",
                         "2026-11-29T03:00:00+07:00"),
            new RawEvent("orders#6", "E6", "C2", "PAID", "50000",
                         "2026-11-29T03:05:00+07:00"),
            new RawEvent("orders#7", "E2", "C2", " paid ", "50000",
                         "2026-11-29T00:05:00+07:00"),
            new RawEvent("orders#8", "E7", "C9", "PAID", "10000",
                         "2026-11-29T09:00:00+07:00"),
            new RawEvent("orders#9", "E8", "C2", "PAID", "-900",
                         "2026-11-29T10:00:00+07:00"),
            new RawEvent("orders#10", "E9", "C2", "PAID", "90000",
                         "2026-11-28T12:00:00+07:00")
        );

        Map<String, Event> acceptedById = new LinkedHashMap<>();
        List<Decision> audit = new ArrayList<>();
        for (RawEvent raw : received) {
            Event event;
            try {
                event = normalize(raw, segments);
            } catch (DataProblem ex) {
                audit.add(new Decision(
                    raw.sourceRef(), "REJECTED", ex.getMessage()));
                continue;
            }

            Event previous = acceptedById.putIfAbsent(
                event.eventId(), event);
            if (previous == null) {
                audit.add(new Decision(
                    raw.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Decision(
                    raw.sourceRef(), "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Decision(
                    raw.sourceRef(), "REJECTED", "CONFLICTING_EVENT_ID"));
            }
        }

        List<Event> included = acceptedById.values().stream()
            .filter(event -> event.status().equals("PAID"))
            .toList();
        long excludedCount = acceptedById.size() - included.size();

        Map<GroupKey, Statistics> statsByGroup = included.stream()
            .collect(Collectors.groupingBy(
                event -> new GroupKey(event.businessDay(), event.segment()),
                TreeMap::new,
                Collector.of(
                    Statistics::new, Statistics::add, Statistics::merge
                )
            ));

        long acceptedCount = audit.stream()
            .filter(d -> d.kind().equals("ACCEPTED")).count();
        long duplicateCount = audit.stream()
            .filter(d -> d.kind().equals("DUPLICATE")).count();
        long rejectedCount = audit.stream()
            .filter(d -> d.kind().equals("REJECTED")).count();
        long groupedCount = statsByGroup.values().stream()
            .mapToLong(stat -> stat.count).sum();

        BigDecimal inputSum = included.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal outputSum = statsByGroup.values().stream()
            .map(stat -> stat.sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (audit.size() != received.size()
                || received.size() != acceptedCount + duplicateCount
                                      + rejectedCount
                || acceptedCount != acceptedById.size()
                || acceptedCount != included.size() + excludedCount
                || groupedCount != included.size()
                || inputSum.compareTo(outputSum) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        statsByGroup.forEach((key, stat) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s min=%s max=%s "
                + "avg=%s distinctCustomers=%d%n",
                key.day(), key.segment(), stat.count,
                stat.sum.toPlainString(), stat.min.toPlainString(),
                stat.max.toPlainString(), stat.average().toPlainString(),
                stat.distinctCustomers()
            ));
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d total=%s VND%n",
            received.size(), acceptedCount, duplicateCount, rejectedCount,
            included.size(), excludedCount, outputSum.toPlainString());
    }
}
```

Expected output (thanks to `TreeMap`, keys are sorted by date then segment):

```text
2026-11-28 | NEW | count=1 sum=90000 min=90000 max=90000 avg=90000.00 distinctCustomers=1
2026-11-28 | VIP | count=1 sum=100000 min=100000 max=100000 avg=100000.00 distinctCustomers=1
2026-11-29 | NEW | count=2 sum=100000 min=50000 max=50000 avg=50000.00 distinctCustomers=1
2026-11-29 | VIP | count=2 sum=400000 min=150000 max=250000 avg=200000.00 distinctCustomers=1
received=10 accepted=7 duplicate=1 rejected=2 included=6 excluded=1 total=690000 VND
```

**Explanation:** Out of **10 deliveries**, there are 7 unique valid events; one `E2` delivery matches on normalized values so it is not double-counted; `E7` lacks a customer reference and `E8` has a negative amount, so both are quarantined. `E4` is valid but `CANCELLED`, so it is **excluded**, not **rejected**. Six `PAID` events form four groups. On Nov 29, the `VIP` group has 150,000 and 250,000 VND, yielding `count=2`, `sum=400000`, `avg=200000.00`.

The Nov 29 `NEW` group has **two transactions but only one customer** (`C2`), so `distinctCustomers=1` while `count=2`. The four group sums total **90,000 + 100,000 + 100,000 + 400,000 = 690,000 VND**.

### 4.1. Why Is `Statistics.merge` Needed?

`Collectors.groupingBy` can use a custom collector that maintains per-group state. The `Statistics` accumulator is a **mutable object** during collection. The `add` method updates the state from a single record; `merge` combines two partial results, which is required when the collector performs partial or parallel combining.

```text
Part A: count=2, sum=150_000, min=50_000, max=100_000
Part B: count=1, sum=200_000, min=200_000, max=200_000

Merge:
count = 2 + 1 = 3
sum   = 150_000 + 200_000 = 350_000
min   = min(50_000, 200_000) = 50_000
max   = max(100_000, 200_000) = 200_000
avg   = 350_000 / 3, computed after merging
```

**Do not add two averages directly.** Likewise, to compute an exact distinct customer count after merging, the two customer sets must be **merged via set union** (`addAll`) before counting; adding two partial `distinctCustomers` counts can count the same customer multiple times.

The example uses a `HashSet` for distinct customers; this **consumes memory proportional to distinct customer count**. If a group has tens of millions of customers, consider external aggregation, storage-backed distinct tables, or approximate structures with documented error bounds.

### 4.2. Java Stream API and Reproducibility

The example uses `TreeMap` to print in order, which does not mean every `groupingBy` returns a default order: `groupingBy(keyMapper)` usually returns a `Map` type with no iteration order guarantee. For reporting outputs, choose an explicit ordering or sort keys when writing.

Do not place database writes, live balance updates, or non-idempotent side effects inside `map`, `peek`, or `Collector.accumulator`. During parallel execution or retries, operations may be re-executed; accumulators should combine cleanly and the sink layer should handle commits.

## 5. From Basic Measures to Variance, Standard Deviation, and Quantiles

Group statistics do not stop at `count/sum/min/max/avg`. Distinguish these advanced measures:

| Measure | What question does it answer? | Can it be aggregated directly from sub-statistics? |
| --- | --- | --- |
| **Variance** | How spread out are values around the mean? | Yes, if enough state such as `count`, `mean`, `M2` is stored and the proper merge formula is used |
| **Standard deviation** | Spread in the same unit as the data | Square root of variance after finalization |
| **Median** | Middle value after sorting | Cannot be determined exactly from `count/sum/min/max` alone |
| **Percentile** | E.g., `p95`: what threshold do most observations not exceed? | Needs ordering/histogram/summary; percentile definition must be explicit |
| **Top-K** | K largest values or records | Can maintain a size-K heap with a proper tie-breaking rule |
| **Approximate distinct count** | Estimate unique value count with low RAM | Uses mergeable structures accepting a documented error bound |

### 5.1. Variance: Two Definitions to Distinguish

For `n` observations with mean `mean`:

```text
Population variance = sum((x_i - mean)^2) / n       (n > 0)
Sample variance     = sum((x_i - mean)^2) / (n - 1) (n > 1)
Standard deviation  = sqrt(variance)
```

Population variance and sample variance **do not share the same denominator**. You must define clearly whether a group represents the entire population of interest or a statistical sample. A group with one observation has a population variance of 0, whereas **sample variance is undefined**.

The two-pass method (first compute mean, then sum squared deviations) is straightforward but may require buffering or rereading data. For streaming and distributed systems, online algorithms such as **Welford's** are commonly used with state `count`, `mean`, and `M2` for per-record updates. To merge two parts with observation counts `nA`, `nB`, means `meanA`, `meanB`, and sums of squared deviations `M2A`, `M2B`, the core formula is:

```text
delta = meanB - meanA
n     = nA + nB
mean  = meanA + delta * nB / n
M2    = M2A + M2B + delta^2 * nA * nB / n
```

Empty sides must be handled separately. This formula typically uses floating-point arithmetic; numerical precision and overflow/unbounded data must be evaluated prior to deployment. **Do not assume** every statistic can be combined solely by addition like `sum`.

### 5.2. Median and Percentile Require Explicit Policies

For `[10, 20, 30, 40]`, the median is typically **25** by averaging the two middle values. For `[10, 20, 30]`, the median is **20**. Libraries may use different interpolation methods for percentiles, so two systems can report slightly different `p95` values on the same dataset.

If an **exact median** is required, you must store/sort enough group data—e.g., via external sort, order-statistic structures, or an appropriate analytical engine. For streaming with many keys and high volume, approximate summaries such as **t-digest** or quantile sketches can be used, but you must document error bounds, mergeability, and behavior under updates/retractions for the chosen solution.

## 6. Batch: Group Sizes and Memory Budgets

On a sufficiently small bounded dataset, `Map<GroupKey, Statistics>` is readable and efficient. However, memory size depends on the **number of distinct groups**, not just the total event count.

For example:

- One million events across only 10 groups: `count/sum/min/max` accumulators are tiny.
- One million events across nearly one million distinct keys: a `HashMap` holding nearly one million `Statistics` objects can exhaust RAM.
- With `countDistinct` via a `HashSet` per group, the total number of stored customer keys can be huge even when the group count is small.

Options:

1. **Filter and project early:** drop unneeded fields and pass only eligible records into aggregation, while preserving error and reconciliation paths.
2. **Chunk/partial aggregation:** compute statistics per chunk then merge; this reduces I/O/network traffic when keys repeat often, though if every key is unique the final state remains large.
3. **External grouping:** write data sorted by group key to disk, scan sequentially per group, or use an engine with spill support.
4. **Partition by key:** split data into independent partitions, each with its own resource budget.
5. **Reduce distinct footprint:** if the metric permits approximation, use a verified approximate structure; never silently swap exact results for approximations without updating the contract.

Weigh **group cardinality**, state/key size, temporary disk space, latency, and worker count before choosing a strategy.

## 7. Streaming: Incremental Statistics by Key and Window

An event stream has no natural end. You cannot call `collect(groupingBy(...))` on an **unbounded infinite stream** and expect a terminal operation to finish as in batch. Streaming systems need per-key state, update semantics, and emission timing.

### 7.1. Windowed Grouping Keys

For revenue in 5-minute intervals, the key can be:

```text
GroupKey = (tenantId, windowStart, customerSegment)
windowStart = floor(eventTime / 5 minutes) * 5 minutes
window = [windowStart, windowStart + 5 minutes)
```

When an event arrives, the engine uses `eventTime` to determine the group key, then increments `count`, adds to `sum`, updates `min/max`, and possibly updates distinct state. With tumbling windows, each event belongs to exactly one window along the chosen timeline. With overlapping sliding windows, one event can contribute to **multiple windows**, so reconciliation rules must adjust accordingly.

**Event time** is when the event occurred; **ingestion time** is when it was received; **processing time** is when a worker processes it. A transaction occurring at 10:03 but arriving at 10:12 still belongs to window `[10:00, 10:05)` if the metric uses event time. Do not shift its window key to 10:10 simply for processing convenience.

### 7.2. Watermarks, Late Events, and Provisional Results

A watermark represents the engine's assumed progress of event time, assisting in closing/cleaning up window state; it **does not strictly prove that no older events remain**. The contract must specify:

- How late events may arrive, and how events past that threshold are handled.
- At which milestones results are **emitted provisionally**, **updated**, or **finalized**.
- Whether the output table is keyed by `(windowStart, segment, metricVersion)` for **upserts** when late data arrives.
- Whether a batch reconciliation/backfill mechanism exists from source data after state is evicted.

If a late event alters `sum` and `count`, `avg` must also be **recomputed from `sum/count`**. If a previously emitted window result is updated, consumers must not add both the old and new values as two independent groups.

### 7.3. When Records Are Updated or Retracted

For pipelines receiving only **immutable append-only events**, `count/sum/min/max` can be updated incrementally. However, when sources emit **revisions**, `CANCELLED`, `REFUNDED`, or require corrections to computed results, the system may need *retraction* (removing the old contribution):

| Statistic | Adding a new transaction | Removing/retracting an old transaction |
| --- | --- | --- |
| `count` | Increment by 1 | Decrement by 1 if already counted |
| `sum` | Add new amount | Subtract old amount exactly once |
| `avg` | Recompute from `sum/count` | Recompute from `sum/count` |
| `min/max` | Compare with current extremum | If removing the element holding the extremum, **cannot derive the new extremum** from old `min/max` alone |
| `distinctCount` | Add key to set | Remove key only when no other record shares that key (requires frequency counts or suitable structure) |
| `variance/percentile` | Update with suitable algorithm | Requires deletion-supporting algorithm or recomputation from retained data |

For example, a group has amounts `[50, 100, 200]`, `min=50`; when retracting 50, you cannot infer `min=100` if state stores only `min=50`. You can maintain a frequency-counted multiset, an ordered structure, source data for recomputation, or design an adjustment mechanism tailored to business characteristics.

### 7.4. Checkpointing, Deduplication, and Backpressure

If a worker writes a sum and crashes before committing offsets, the same `eventId` may be redelivered. To avoid double-adding, the system must coordinate stable event identities, deduplication state, checkpoints, and idempotent/transactional sink writes. An in-RAM Java `HashSet` **is not enough** to guarantee effectively-once semantics across restarts.

State for `countDistinct` or windows can grow with incoming data rate. When workers process slower than sources, apply **backpressure**, bounded buffers, durable storage, and/or scale capacity; never silently drop financial events to keep dashboards “updating fast”. State retention TTLs must balance replay, allowed lateness, cost, and correctness.

## 8. Distributed Processing: How to Merge Local Statistics?

A distributed pipeline can partition records by group key or compute **partial aggregations** before moving data across workers.

```mermaid
flowchart LR
    S["Deduplicated valid events"] --> A["Worker A: partial stats"]
    S --> B["Worker B: partial stats"]
    S --> C["Worker C: partial stats"]
    A --> M["Merge by GroupKey"]
    B --> M
    C --> M
    M --> V["Verify count/sum/min/max/avg/distinct"]
    V --> O["Write versioned output"]
```

| Statistic | Local state sufficient for merging | Merge operation |
| --- | --- | --- |
| Count | `count` | Sum the counts |
| Sum | `sum` in same unit | Sum the sums |
| Min/max | `min`/`max` (with empty state handling) | Take min/max across parts |
| Average | `(sum, count)` | Sum sums and counts, divide at the end |
| Variance | `(count, mean, M2)` | Merge formula accounting for mean delta |
| Exact distinct | Set of unique keys | Union sets; do not add set sizes |
| Top-K | K best candidates under consistent comparator | Merge candidates then pick top K |

Merge operations are valid only when **all contributions are partitioned and processed per contract**. If the same event is present on two workers, summing `sum` and `count` doubles it. If a join against a dimension table with duplicate keys creates two records from one transaction, downstream aggregation runs “algorithmically right” yet semantically wrong.

Additionally, `double` arithmetic can produce slightly different results when merge order changes; do not promise **bit-for-bit identical results** across arbitrary distributed execution schedules unless the arithmetic guarantees it. With revenue using `BigDecimal` and consistent scale/rounding policies, partial summation is far easier to reconcile.

### Hot-Key Bottlenecks

Partitioning by `GroupKey` routes all records of a group to one worker, potentially creating a **hot key** when one group dominates the dataset. Partial aggregation reduces shuffle volume, but for exact distinct counts and very large groups, state costs remain significant. Monitor throughput, state size, skew, checkpoint duration, and memory/disk limits.

## 9. Verifying Results with Clear Invariants

An aggregation pipeline must prove **no lost records, no double-counting, and no misgrouping**. For a closed dataset with mutually exclusive branches as in the example:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule

sum(group.count) = includedByRule
sum(group.sum) = sum(amountVnd of included events)
for each nonempty group:
    group.min <= group.max
    group.min <= group.avg <= group.max
    group.distinctCustomers <= group.count
```

`min <= avg <= max` holds if `avg` is defined over the **exact same set of numbers** and arithmetic is valid without conversion/overflow bugs; when using rounded values, validate within appropriate tolerance or rounding rules. `distinctCustomers <= count` also assumes each record has one valid customer and distinct keys are compared consistently.

In streaming, explicitly record **checkpoint/offset boundaries, windows, provisional/final status, and metric versions**. Do not reconcile the latest `received` count against totals of an already-closed earlier window. If `PENDING`, `RETRYING`, or revision conflicts exist, count formulas must include the corresponding branches.

| Test case | Expected result |
| --- | --- |
| No eligible records | No groups, or `count=0` group per contract; do not fabricate avg/min/max |
| Two records with different event IDs and same amount | Both counted and summed properly |
| Same event ID replayed with identical canonical payload | Single contribution; duplicate metric increments |
| Same event ID with conflicting payload | Quarantine/alert per contract; never silently alter total |
| Group with 1 observation | Min=max=avg equal to that value; population variance is 0 |
| Group with 2 amounts but 1 customer | Count=2, distinctCustomers=1 |
| Event near midnight with non-UTC offset | Lands in the right business-day group |
| Reference join with multiple rows per key | Detect multiplication or arbitrate version before aggregating |
| Merge partial groups with disjoint inputs | Sum, count, min/max, distinct match full-dataset calculation |
| Retract event currently holding min | Recompute min accurately; do not keep stale extremum |
| Crash/retry after sink write | Final output not double-added; audit trail and checkpoint match |
| Late event after provisional result | Update or quarantine per lateness and published version policy |

## 10. Practice Exercises

**Exercise 1 — Basic statistics.** A group has `amountVnd = [20_000, 50_000, 50_000, 80_000]`, with corresponding customers `[C1, C1, C2, C2]`. Compute `count`, `sum`, `min`, `max`, `avg`, `distinctCustomers`, and the number of distinct amount levels.

**Exercise 2 — Multi-group average.** Group A has `count=2, sum=200_000`; group B has `count=8, sum=480_000`. Compute the overall average. Explain why averaging `avg(A)` and `avg(B)` is wrong.

**Exercise 3 — Bad data and deduplication.** A file has 1,000 deliveries: 900 unique valid events, 30 duplicate deliveries, 50 records with invalid amounts, and 20 records missing references. Of the 900 valid events, 100 are `CANCELLED`. Write the two reconciliation equations and state how many records enter revenue statistics.

**Exercise 4 — Distributed merge.** Worker A computes `count=2, sum=90_000, min=30_000, max=60_000`; worker B has `count=3, sum=210_000, min=40_000, max=100_000`. Merge the measures and compute the overall average. If both workers saw `customerId=C1`, can you add the two workers' distinct customer counts?

**Exercise 5 — Updates and retractions.** A revenue group currently has `[100, 200, 300]`. One 100 record is cancelled and must be retracted. Update `count`, `sum`, `avg`, and `min/max`; explain why state storing only `(count,sum,min,max)` is insufficient to compute the new min in general.

**Exercise 6 — Continuous streams.** A dashboard updates revenue by 5-minute event-time windows. A transaction occurred at 10:03 but arrives at 10:12, after the 10:00–10:05 window has emitted metrics. Describe how to update `count/sum/avg`, when to clean up state, the upsert key, and the condition for considering the result final.

**Reference check:** Exercise 1 `count=4`, `sum=200_000`, `min=20_000`, `max=80_000`, `avg=50_000`, `distinctCustomers=2`, and **3 distinct amount levels** (20,000, 50,000, 80,000). Exercise 2 overall average `680_000/10=68_000`, not the average of `100_000` and `60_000`. Exercise 3 `1000=900+30+70`, `900=800+100`, so 800 events enter revenue. Exercise 4 `count=5`, `sum=300_000`, `min=30_000`, `max=100_000`, `avg=60_000`. Exercise 5 after retraction has `[200,300]`, `count=2`, `sum=500`, `avg=250`, `min=200`, `max=300`.

### Remember

- **Grouping keys** define metric semantics; they must be derived after normalization, filtering, deduplication, and reference joins per contract.
- **Count, sum, min, max, and average** measure different properties. Overall average must be computed from **total sum and count**, never by taking the unweighted average of group averages.
- **Count distinct** requires a unique key set or an approximate structure with documented error bounds; it is not synonymous with transaction count and cannot always be merged by adding counts.
- **Partial aggregation** combines `count/sum/min/max` efficiently, while statistics like variance/percentiles need appropriate state and algorithms; record updates/retractions may require recomputing extrema.
- In batch, streaming, and distributed processing, control **state, windows, watermarks, checkpoints, backpressure, errors, late data, and idempotency**. Results are trustworthy only when counts, sums, and statistical relationships reconcile against the same dataset and rule version.
