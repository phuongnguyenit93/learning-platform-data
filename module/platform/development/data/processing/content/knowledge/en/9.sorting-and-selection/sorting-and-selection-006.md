# Finding the Minimum or Maximum Element

> **Sorting and Selection · DATA_PROCESSING** — In a pipeline of normalization, filtering, transformation, joining, grouping, and aggregation, you sometimes do not need to sort the entire dataset: you only need the **minimum** or **maximum** element under a criterion. Java Collections and the Stream API offer `min`, `max`, and `Comparator` for this. In real data systems, however, results are right only when you clarify **which attribute is compared, which records are eligible, how ties are broken, how missing data is handled, and how recovery works when events change**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **extreme value** (`MIN(amount)`) from the **record achieving the extremum** (*argmin/argmax*: which record has the smallest/largest amount).
2. Implement min/max selection using Java `Stream.min`, `Stream.max`, and a `Comparator` with deterministic tie-breaking rules.
3. Properly handle empty sets, `null`/wrong-type data, `BigDecimal` amounts, `Instant` timestamps, and multi-criteria comparison orders.
4. Find extrema **globally** or **per group** without `sorted()` across the entire dataset.
5. Understand how the order **normalize → filter → join → group → select extremum** affects report correctness.
6. Apply extremum rules across batch, streaming, and distributed processing—including state, windows, late data, updates/deletes, backpressure, and result verification.

## 2. Value Extremum or Record Extremum?

Suppose a list of paid orders contains:

| orderId | region | amount (VND) |
|---|---|---:|
| O-101 | Bắc | 150000 |
| O-102 | Nam | 90000 |
| O-104 | Bắc | 150000 |
| O-105 | Nam | 250000 |
| O-106 | Nam | 10000 |
| O-107 | Bắc | 70000 |
| O-108 | Nam | 10000 |

The **minimum value** is `10000`; the **maximum value** is `250000`. Yet there are two candidates for the **record with the smallest amount**: `O-106` and `O-108`. To return **one record**, the system needs a tie-breaking rule, such as "if amounts match, pick the lexicographically smallest `orderId`."

The following questions are distinct:

- **`min(amount)`:** what is the smallest amount? → `10000`.
- **`argmin(amount)`:** which order has the smallest amount? → depends on tie-breaking; here `O-106`.
- **`argmax(amount)`:** which order has the largest amount? → `O-105`.
- **All tied minimum records:** which orders have amount `10000`? → `O-106` and `O-108`.
- **Minimum per region:** in Bắc it is `O-107` (`70000`); in Nam it is `O-106` (`10000`).

A selection operation cannot be described completely with just "min" or "max"; you must state the **candidate set**, **comparison attribute**, **order**, and **tie policy**.

### Results Before and After Filtering Can Differ

Suppose we add order `O-103` with `status=CANCELLED` and `amount=300000`. Taking `max` before filtering status returns the **cancelled** order `O-103`. If the business asks for "the largest **paid** order," filter `PAID` first, yielding `O-105` at `250000`.

```mermaid
flowchart LR
    A["Source orders"] --> B["Normalize / validate"]
    B --> C["Filter status = PAID"]
    C --> D{"Candidate set empty?"}
    D -->|No| E["min / max by Comparator"]
    D -->|Yes| N["Result: no candidate"]
    E --> F["Extremum record + key + tie rule"]
    F --> G["Reconcile and emit output"]
```

## 3. `Comparator` Is the Selection Contract

In Java, `Comparator<T>` compares two objects:

- **Negative** if the first object comes **before** the second.
- **0** if the two objects are equal **under the comparison criterion**.
- **Positive** if the first object comes **after** the second.

`Stream.min(comparator)` picks the smallest element **under the comparator**; `Stream.max(comparator)` picks the largest element **under the comparator**. Critically, the comparator must be consistent, especially regarding sign antisymmetry and transitivity. Never write a comparator by subtracting two large integers, because subtraction can overflow:

```java
// Avoid: can overflow int, producing wrong order.
Comparator<Integer> unsafe = (a, b) -> a - b;

// Prefer:
Comparator<Integer> safe = Integer::compare;
```

### 3.1. Comparing a Single Attribute

```java
Comparator<Order> byAmount =
    Comparator.comparing(Order::amount);

Optional<Order> cheapest = orders.stream().min(byAmount);
Optional<Order> mostExpensive = orders.stream().max(byAmount);
```

`BigDecimal` implements `Comparable`; `Comparator.comparing` compares numeric values via `compareTo`. Distinguish `BigDecimal.compareTo` from `equals`: `new BigDecimal("1.0")` and `new BigDecimal("1.00")` compare equal in value while `equals` can return `false` due to differing scales.

If multiple records share `amount`, a comparator on **amount alone** does not specify which candidate gets picked. On an ordered stream you might observe a particular candidate on sample data, yet you should not treat data encounter order as a contract when running in parallel or distributed environments.

### 3.2. Tie-Breaking Rules Must Be Explicit

In this lesson, the business rule is:

- **Minimum:** pick the smallest `amount`; if tied, pick the smallest `orderId`.
- **Maximum:** pick the largest `amount`; if tied, **still** pick the smallest `orderId`.

Thus, to use `max` with the rule "smallest ID wins ties," the ID criterion must be **reversed** inside the comparator passed to `max`:

```java
Comparator<Order> MIN_ORDER = Comparator
    .comparing(Order::amount)
    .thenComparing(Order::orderId);

Comparator<Order> MAX_ORDER = Comparator
    .comparing(Order::amount)
    .thenComparing(Order::orderId, Comparator.reverseOrder());
```

When amounts are equal, `min(MIN_ORDER)` picks the smaller ID; `max(MAX_ORDER)` also picks the smaller ID. If a single comparator `comparing(amount).thenComparing(orderId)` were used for both, `max` would pick the **largest ID** on tied amounts—a different policy.

**Note on key uniqueness:** for the result to be a deterministic **record**, `orderId` must be unique within the candidate set. If multiple versions share the same `orderId` with differing attributes, the comparator can still return `0` for two distinct records; resolve duplicates/versions or add another stable tie-breaker before taking extrema.

### 3.3. `reversed()` Reverses Every Criterion

`comparator.reversed()` reverses the **entire order**, including tie-breaking criteria. For example, `MIN_ORDER.reversed()` lets larger values win and on ties **larger IDs win**. Never call `reversed()` carelessly if the requirement is "max amount, smallest ID."

### 3.4. One Record or All Tied Records?

If the contract requires **listing all orders with the smallest amount**, find the minimum value first and then filter again over the **same snapshot**:

```java
Optional<BigDecimal> minimum = paid.stream()
    .map(Order::amount)
    .min(BigDecimal::compareTo);

List<Order> allCheapest = minimum
    .map(value -> paid.stream()
        .filter(order -> order.amount().compareTo(value) == 0)
        .toList())
    .orElseGet(List::of);
```

This typically requires **two passes** over a replayable dataset. For single-pass input streams, retain optimal candidates in state or use a single-pass algorithm. Retaining **all** tied records can consume significant memory if millions of records share the same value.

## 4. Java Stream `min`/`max` and Empty Results

`Stream.min` and `Stream.max` return `Optional<T>`:

```java
Optional<Integer> minimum = List.of(9, 3, 7).stream()
    .min(Integer::compareTo); // Optional containing 3

Optional<Integer> none = Stream.<Integer>empty()
    .min(Integer::compareTo); // Optional.empty()
```

An empty set **has no minimum or maximum element**. Do not invent `0`, `Long.MAX_VALUE`, or a dummy order as a business answer unless the contract permits it. Fabricated defaults can mislead downstream consumers into believing a real transaction existed.

Handling options:

| Context | Usage | Meaning |
|---|---|---|
| Result may not exist | Return `Optional<Order>` | Caller decides to display "no data" |
| Set must be non-empty | `orElseThrow(...)` | Contract violation if empty |
| API needs presence/absence | `isPresent()` / `ifPresent(...)` | No fabricated element |
| Per-group report | Group exists only when valid candidates exist | Missing groups may need filling from an external catalog |

For `null` values, `Stream.min/max` and comparators generally **do not tolerate arbitrary nulls**: a comparator can throw, and the selected result should not be `null`. **Validate or filter/quarantine per contract** beforehand. `Comparator.nullsFirst`/`nullsLast` orders missing keys, yet **does not decide** whether a record missing a price should be accepted at all.

### When to Use `Collections.min` and `Collections.max`?

When you already have a non-empty `Collection<T>`:

```java
Integer min = Collections.min(List.of(9, 3, 7));
Integer max = Collections.max(List.of(9, 3, 7));
```

`Collections.min/max` returns the value directly and **throws `NoSuchElementException`** on an empty collection. The Stream API returns `Optional`, convenient when a stream after `filter` may have zero candidates left. Both choose extrema under the defined comparison order; they differ in API, data source, and empty-set policy.

## 5. Do You Need a Full Sort to Find an Extremum?

No. When only a single minimum or maximum element is needed:

- A single pass of `min` or `max` takes **O(n) time** and keeps only one candidate (ignoring source, comparator, and allocation overhead).
- `sorted().findFirst()` typically sorts elements; general sorting over n elements takes **O(n log n)** and may buffer substantial intermediate data.
- If **both min and max** are needed, scan twice on a collection or use a combined accumulator tracking both candidates in one pass.
- If **Top-K** is needed (e.g., 10 largest transactions), that is **multi-element** selection—usually implemented with a heap or `sorted().limit(k)` depending on scale, stability, and data source. Do not confuse Top-K with a single `max`.

To display the entire list sorted by amount, `sorted` fits; just to record "the day's largest order," full sorting is usually unnecessary.

## 6. Java 17 Example: Global and Per-Region Extrema

The example creates eight orders, including one `CANCELLED`. Amounts use `BigDecimal` to avoid `double` precision errors; data already has parsed types and region codes. This is a fixed sample set: production apps must validate, normalize, and deduplicate beforehand.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class MinMaxOrderDemo {
    record Order(
        String orderId,
        String region,
        String status,
        BigDecimal amount,
        Instant occurredAt
    ) {
        Order {
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(region);
            Objects.requireNonNull(status);
            Objects.requireNonNull(amount);
            Objects.requireNonNull(occurredAt);
            if (orderId.isBlank() || region.isBlank()
                    || amount.signum() <= 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record Extremes(Order minOrder, Order maxOrder) {}

    static final Comparator<Order> MIN_ORDER = Comparator
        .comparing(Order::amount)
        .thenComparing(Order::orderId);

    static final Comparator<Order> MAX_ORDER = Comparator
        .comparing(Order::amount)
        .thenComparing(Order::orderId, Comparator.reverseOrder());

    static Order chooseMin(Order a, Order b) {
        return MIN_ORDER.compare(a, b) <= 0 ? a : b;
    }

    static Order chooseMax(Order a, Order b) {
        return MAX_ORDER.compare(a, b) >= 0 ? a : b;
    }

    static Extremes combine(Extremes a, Extremes b) {
        return new Extremes(
            chooseMin(a.minOrder(), b.minOrder()),
            chooseMax(a.maxOrder(), b.maxOrder())
        );
    }

    static Order order(
        String id, String region, String status,
        String amount, String occurredAt
    ) {
        return new Order(id, region, status,
            new BigDecimal(amount), Instant.parse(occurredAt));
    }

    public static void main(String[] args) {
        List<Order> input = List.of(
            order("O-101", "Bắc", "PAID", "150000", "2026-11-01T02:01:00Z"),
            order("O-102", "Nam", "PAID", "90000", "2026-11-01T02:02:00Z"),
            order("O-103", "Bắc", "CANCELLED", "300000", "2026-11-01T02:03:00Z"),
            order("O-104", "Bắc", "PAID", "150000", "2026-11-01T02:04:00Z"),
            order("O-105", "Nam", "PAID", "250000", "2026-11-01T02:05:00Z"),
            order("O-106", "Nam", "PAID", "10000", "2026-11-01T02:06:00Z"),
            order("O-107", "Bắc", "PAID", "70000", "2026-11-01T02:07:00Z"),
            order("O-108", "Nam", "PAID", "10000", "2026-11-01T02:08:00Z")
        );

        List<Order> paid = input.stream()
            .filter(order -> "PAID".equals(order.status()))
            .toList();

        // Find extrema across the entire PAID set.
        Optional<Order> globalMin = paid.stream().min(MIN_ORDER);
        Optional<Order> globalMax = paid.stream().max(MAX_ORDER);

        // Simultaneously find min and max per region.
        // toMap uses immutable Extremes values and a pure merge function.
        Map<String, Extremes> byRegion = paid.stream().collect(
            Collectors.toMap(
                Order::region,
                order -> new Extremes(order, order),
                MinMaxOrderDemo::combine
            )
        );

        System.out.printf("input=%d paid=%d regions=%d%n",
            input.size(), paid.size(), byRegion.size());

        globalMin.ifPresent(o -> System.out.printf(
            "GLOBAL_MIN %s %s%n",
            o.orderId(), o.amount().toPlainString()));

        globalMax.ifPresent(o -> System.out.printf(
            "GLOBAL_MAX %s %s%n",
            o.orderId(), o.amount().toPlainString()));

        byRegion.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                "REGION %s | min=%s:%s | max=%s:%s%n",
                entry.getKey(),
                entry.getValue().minOrder().orderId(),
                entry.getValue().minOrder().amount().toPlainString(),
                entry.getValue().maxOrder().orderId(),
                entry.getValue().maxOrder().amount().toPlainString()
            ));
    }
}
```

**Expected output:**

```text
input=8 paid=7 regions=2
GLOBAL_MIN O-106 10000
GLOBAL_MAX O-105 250000
REGION Bắc | min=O-107:70000 | max=O-101:150000
REGION Nam | min=O-106:10000 | max=O-105:250000
```

Both tie rules are exercised in the data:

- `O-106` and `O-108` both have `10000`, so **global min** and Nam min pick `O-106` due to the smaller ID.
- `O-101` and `O-104` both have `150000`, so **Bắc max** picks `O-101` because ties still favor the smaller ID.
- `O-103` has `300000` yet is `CANCELLED`, so it is excluded from the `PAID` max.

### Why Does `combine` Suit Per-Group Aggregation?

`Extremes` holds **two candidate records**: minimum and maximum. Two subsets can be combined by comparing their respective candidates. When the comparator defines a consistent order with a unique tie-breaker, the result is **independent of how subsets are split or merged**. That property is vital for parallel and distributed execution.

The `byRegion` map holds only one `Extremes` value per region, so aggregated state grows with the **number of regions**, not the number of records. `paid.toList()` in the example buffers records for illustration. On large sources, stream sequentially and update the per-group accumulator without loading every order into a `List`.

`chooseMin/chooseMax` return references to unmodified records. `Order` is a Java `record` with immutable fields (`String`, `BigDecimal`, `Instant`), fitting the example; if data uses mutable objects, ensure they cannot mutate during comparison or after selection.

## 7. Other Options in Java Collections and Stream API

### 7.1. Finding Only the Extreme Value, Not the Record

```java
Optional<BigDecimal> smallestAmount = paid.stream()
    .map(Order::amount)
    .min(BigDecimal::compareTo);

Optional<BigDecimal> largestAmount = paid.stream()
    .map(Order::amount)
    .max(BigDecimal::compareTo);
```

This returns the **amount**, not `orderId` or region. If the source record must be displayed, run `min/max` directly on `Order` or retain the required keys and metadata.

### 7.2. Using `Collectors.minBy/maxBy` per Group

```java
Map<String, Optional<Order>> minPerRegion = paid.stream().collect(
    Collectors.groupingBy(
        Order::region,
        Collectors.minBy(MIN_ORDER)
    )
);
```

Each group's value is an `Optional<Order>`. With `groupingBy` over existing elements, groups appear only when at least one element exists, yet the `Optional` return type reflects that the downstream collector could theoretically receive zero elements. If both min and max are needed, compute two maps or use an `Extremes` accumulator as in the main example.

### 7.3. Using `reduce`

```java
Optional<Order> min = paid.stream().reduce(
    MinMaxOrderDemo::chooseMin
);
```

`reduce(BinaryOperator<T>)` also returns `Optional` when empty. For consistent results across split inputs, the selection operator must be associative under a deterministic comparator. Avoid mutating a shared object across merge steps.

### 7.4. Do Not Misuse `findFirst` or `findAny`

`findFirst` returns the first element in **encounter order** on ordered sources, not the smallest element. `findAny` can return any element, especially in parallel runs. Only use `sorted(comparator).findFirst()` when you **deliberately want to sort** and accept the cost. When only an extremum is needed, `min`/`max` states intent better.

## 8. Selecting Extrema by Time and Multiple Attributes

Selection is not always by money. Other common requirements:

| Requirement | Criterion | Suggested tie-breaker |
|---|---|---|
| Earliest arriving order | Smallest `occurredAt` | Smallest `orderId` |
| Latest arriving order | Largest `occurredAt` | Smallest `orderId` |
| Largest order by value | Largest `amount` | Smallest `orderId` |
| Record with fewest items | Smallest `itemCount` | Smallest `orderId` |
| Customer with highest total spend | **Sum amount per customer** first, then `max` | Smallest `customerId` |

Example picking the **earliest** event in the set:

```java
Comparator<Order> byEventTimeThenId = Comparator
    .comparing(Order::occurredAt)
    .thenComparing(Order::orderId);

Optional<Order> earliest = paid.stream()
    .min(byEventTimeThenId);
```

For "highest-spending customer," do not take `max` directly over individual orders. First **group by customer and sum `amount`**, then take the maximum over the grouped results. This changes the element grain from `Order` to `CustomerTotal`.

### String Comparison and Locale

`String.compareTo` compares lexicographically by character code values, which does not always match natural-language ordering expected by users. In this lesson, IDs like `O-101` follow a consistent format, so `compareTo` is suitable for tie-breaking. When sorting human names or place names in Vietnamese, use a pinned, tested collation/`Collator` rule per product requirements.

### Missing Values, `NaN`, and Numeric Bounds

- For money, use `BigDecimal` and reject invalid data before comparing; never substitute `0` for missing amounts.
- If using `double`, specify handling for `NaN`, infinities, and `-0.0`. `Double.compare` defines a total order, yet that order may not match business intent.
- When comparing `Instant` records, distinguish **event time** from system processing time. Late records can carry very early event times.
- If multiple currencies exist, convert using a contracted rate/timestamp or group by `currency`. Never compare `amount=100` USD and `amount=200` VND by raw numbers and call the latter larger in financial value.

## 9. Batch: Snapshot Extrema and Rerun Determinism

In batch processing, the system typically operates on a finite record set. Correct selection relies on the **data snapshot and reference tables**:

1. Pin `sourceSnapshotId`, date range, and data contract version.
2. Normalize and validate attributes used for comparison.
3. Deduplicate by business key and published versioning rules.
4. Filter and join strictly per the report definition.
5. Find global or per-group min/max using a fixed comparator and tie-breaker.
6. Write outputs alongside group keys, source version, result timestamp, and reconciliation evidence.

If a job reruns on the **same snapshot** and rules, extremum outputs must match. If source data updates mid-read, or a comparator checks only amount while ties exist, results can fluctuate. Thus, never rely on an implicit `List` "first-arrival order" tie-breaker when publishing critical figures.

**Outputs must be safe to rewrite**: for example, a unique key `(snapshotId, region, metricName)` with `UPSERT` or controlled replacement, instead of blindly `INSERT`-ing extra min/max rows on every retry.

### Comparison with SQL

In SQL, `MIN(amount)` and `MAX(amount)` return **values**. They do not automatically select the full row of the **extremum record**. To pick one exact record per tie-breaking rule, use `ROW_NUMBER() OVER (PARTITION BY region ORDER BY amount ASC, order_id ASC)` and filter `row_number=1` for min; for max with smallest ID, use `ORDER BY amount DESC, order_id ASC`.

Whether in SQL or Java, apply the exact same `PAID` filter, reference data, and tie rules so results reconcile.

## 10. Streaming: Min/Max Over Continuous Event Streams

On a finite list, `min/max` finishes once iteration ends. In streaming, events can **keep arriving endlessly**, so "min/max of the entire stream" cannot be treated as final without a defined scope.

Common scopes:

- **Cumulative min/max:** since application start or a recoverable checkpoint, updating whenever a better candidate appears.
- **Tumbling-window min/max:** e.g., every five minutes, computed over events with event time in `[09:00,09:05)`.
- **Sliding-window min/max:** a ten-minute window sliding every minute; one event can contribute to multiple windows.
- **Keyed min/max:** e.g., each `(region, windowStart)` keeps one min/max candidate pair.

```mermaid
flowchart LR
    S[("Event log")] --> P["Normalize / validate"]
    P --> F["Filter PAID"]
    F --> T["Assign event time and window"]
    T --> K["keyBy(region, windowStart)"]
    K --> M[("State: minOrder, maxOrder")]
    M --> O["Update / publish result"]
    O --> D[("Report table or topic")]
```

### 10.1. Event Time, Watermarks, and Late Events

An event occurring at `08:59` yet arriving at `09:07` belongs to window `[08:55,09:00)` if business logic uses **event time**. A **watermark** lets the system gauge event-time progress, while the late-events policy decides whether to accept the event, update emitted results, or quarantine it. A watermark is not a guarantee that older events will never arrive later.

If a late event has a smaller amount than the previous min, the system may need to emit **a new result version**. The sink should support updates keyed by `(region, windowStart)` and distinguish versions so multiple "official" reports are not created unintentionally.

### 10.2. Min/Max Is Easy on Inserts, Hard on Deletes

For **append-only events**, per-group extremum state updates by comparing the old and new candidates:

```text
newMin = minByComparator(currentMin, arrivingOrder)
newMax = maxByComparator(currentMax, arrivingOrder)
```

Yet if the current min order is **cancelled or updated to a higher amount**, storing only the single min value is **insufficient** to know the next-smallest candidate. For instance, if the current min is `10000` and remaining candidates are `20000` and `30000`, removing `10000` requires promoting `20000`, which state holding only `10000` does not know.

To support updates/deletes, a system can retain multiple candidates with counts, an ordered tree or multiset, detailed per-ID state tables, or recompute from logs/snapshots. Which fits best depends on key scale, update frequency, TTL, and engine storage capabilities.

**Key difference from `SUM`:** addition generally has a direct inverse when subtracting an updated value. For `MIN/MAX`, there is no general formula to recover the next candidate from **just a single stored extremum**. This makes state representation critical.

### 10.3. Replay, Idempotency, and State

Events may be replayed when a consumer recovers from failure. Pure `min/max` over immutable records usually leaves the extremum unchanged on replay, yet **do not assume** the whole pipeline is safe because:

- If an event has multiple versions or cancellations, state updates must honor versions and remove stale candidates.
- If the same ID arrives with conflicting payloads, the comparator and valid-record policy must resolve it explicitly.
- If emitting a "max changed" notification on each replay, the sink could receive duplicate alerts even when the final min/max stays unchanged.
- State, offsets, checkpoints, and outputs must be managed consistently with the system's guarantees.

`java.util.stream.Stream` does not provide checkpoints, watermarks, replay, or durable state. Those belong to the streaming engine, broker, and sink adapters.

## 11. Distributed Processing and Associative Merging

Suppose an order set is split across multiple partitions. Each worker computes local min and max using the **same comparator**. Results can be merged:

\[
\min(A \cup B) = \min(\min(A), \min(B))
\]

\[
\max(A \cup B) = \max(\max(A), \max(B))
\]

In these expressions, `min`/`max` must use identical comparison order and tie rules. **Candidate selection** is associative if the comparator defines a complete, stable order over valid records. This is why `chooseMin`/`chooseMax` in the example can merge local results cleanly.

| Design | Benefit | What to control |
|---|---|---|
| Local min/max then merge | Avoids shipping all records to one node | Comparator and tie-breaker must be identical |
| Group by `region` | Computes extrema separately per region | Partition key, skew, and group count |
| Windowed min/max | Small state for append-only streams | Late events, TTL, updates/deletes, checkpoints |
| Keep all tied candidates | Lists every extremum record | Memory grows if many records tie |
| Update results in sink | Near-real-time reporting | Upsert, idempotency, result versioning |

**Do not confuse parallel with distributed:** `parallelStream()` processes elements across threads inside one JVM; distributed systems also require data distribution, worker recovery, checkpoints, networking, and load control.

When data arrives faster than it can be processed, the system needs **backpressure**, bounded batching, queue-lag monitoring, and state-key caps. For min/max across many groups, memory scales with `(region, windowStart)` count; closed window state must be evicted per late-event and retention policies.

## 12. Verifying Results: From Sample Data to Production

Selecting min/max is simple in concept yet easy to get wrong if the candidate set or comparison rules are unclear. Verification should cover:

1. **Candidate scope:** input count, valid count, post-filter count, join-dropped count, and candidates actually fed into min/max.
2. **Empty and single-element sets:** empty returns `Optional.empty()`; a single element is simultaneously min and max.
3. **Extremum invariant:** for selected `minOrder`, no valid record has `MIN_ORDER.compare(candidate, minOrder) < 0`. Likewise, for max no record has `MAX_ORDER.compare(candidate, maxOrder) > 0`.
4. **Tie cases:** two equal-amount records pick the right `orderId` per policy; test both min and max.
5. **Order permutation invariance:** reversing the `List` or splitting across partitions and merging must yield the exact same extremum.
6. **Missing/invalid data:** null amounts, negative money, or unparseable values must be rejected/quarantined per contract before comparison.
7. **Currency units:** never directly compare differing currencies without an explicit conversion rule.
8. **Time semantics:** check event-time window boundaries, late events, and updates to published extrema.
9. **Duplicates and updates:** same-ID records must not be chosen arbitrarily across versions; cancelling a min/max candidate must trigger correct recomputation.
10. **Outputs:** persist group key, extremum record ID, comparison value, version/snapshot, and publication state.

### Reconciling the Example Data

```text
input_count = 8
status_PAID_count = 7
status_CANCELLED_count = 1

input_count = status_PAID_count + status_CANCELLED_count
            = 7 + 1 = 8

group_Bắc_count = 3
group_Nam_count = 4
SUM(group_counts) = 3 + 4 = 7 = status_PAID_count

global_min = 10000 (O-106; O-108 tied in price but larger ID)
global_max = 250000 (O-105)

group_Bắc: min 70000 (O-107), max 150000 (O-101)
group_Nam: min 10000 (O-106), max 250000 (O-105)
```

**Arithmetic invariant:** `globalMin.amount ≤ order.amount ≤ globalMax.amount` for every order in `PAID`. However, this invariant **does not verify tie-breaking rules**; verify the selected IDs too.

### Cross-Checking with Independent Computations

On small sets, cross-check two approaches:

- Use `stream().min(MIN_ORDER)` and `stream().max(MAX_ORDER)`.
- Sort a copy using the corresponding comparator and inspect the first/last elements.
- For groups, compute min/max with `Collectors.minBy/maxBy` and compare against the `Extremes` accumulator.

Independent cross-checks expose reversed comparators or wrong tie selections. At large scale, compare representative aggregates and monitor latency, records processed, memory, and checkpoint health.

## 13. Common Mistakes

- **Treating `findFirst` as min:** the first element is not necessarily the smallest.
- **Calling `sorted()` for a single extremum:** wastes effort sorting everything when a single scan suffices.
- **Taking max before filtering:** selects `CANCELLED` or malformed records.
- **Comparing money as strings:** `"900"` and `"1000"` have lexicographic order opposite numeric order; parse to proper types.
- **Using `double` for money:** many decimals cannot be represented accurately; guard `NaN` if doubles must be used.
- **Forgetting empty sets:** `Optional.empty()` is not a Stream API failure.
- **Arbitrary tie-breaking:** outputs vary with input order or distributed execution.
- **Reversing the whole comparator when only flipping the primary criterion:** accidentally alters tie rules.
- **Counting post-join rows blindly in one-to-many joins:** candidate records duplicate, skewing other metrics.
- **Confusing `MIN/MAX` with `TOP-K` or `COUNT(DISTINCT)`:** output and state requirements differ.
- **Storing only the single min when deletes/updates exist:** cannot identify the second-smallest replacement.
- **Not versioning streaming outputs:** late events can change max while the sink displays stale records.
- **Using name instead of ID as tie-breaker:** collation or data edits make selection non-reproducible.

## 14. Questions and Practice Exercises

1. On `List<Integer>` `[8, 2, 9, 2, 5]`, use `min` and `max` to get extreme values. What happens if the list is empty?
2. Write a comparator for `Product(code, price, updatedAt)` that picks the **lowest-priced** product, breaking ties by **smallest code**.
3. Change the example's maximum tie rule to "if amounts tie, pick the **largest** ID." Update the comparator and predict `max Bắc`.
4. Why does `max` by `amount` on individual orders fail to answer "which customer has the highest **total spend**?" Propose the required `groupingBy` step.
5. If an element has `amount=null`, would you include it in comparison order or quarantine it? Write the contract and rationale.
6. Prove with a two-partition example that local min/max can combine into global min/max when tie-breaking is deterministic.
7. A window holds values `[10, 20, 30]`; if the event with value `10` is cancelled, is storing only `min=10` enough to determine the new min? What else must be kept?
8. An event occurs before 09:00 yet arrives after 09:05. How do you pick the right window min by **event time**, and how does the late-events policy affect published results?
9. Contrast **one smallest record** against **all tied smallest records** in terms of API, memory, and presentation.
10. Write an automated check that shuffles the input list 100 times and verifies the min/max ID never changes when the comparator has a unique tie-breaker.

**Key takeaway:** `min` and `max` select **one extreme element** without sorting the entire dataset. Clearly define the **candidate set, comparison types and units, comparator, tie-breaking rules, empty-set handling, and error policy**. When scaling from Java Collections/Stream API to batch, streaming, or distributed processing, add snapshots, key/window state, checkpoints, late-event handling, backpressure, updates/deletes, and verification so selection remains accurate, stable, and explainable.
