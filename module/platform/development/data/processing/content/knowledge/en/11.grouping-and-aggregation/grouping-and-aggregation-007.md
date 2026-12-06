# Partitioning Data into Conditional Sets

> **Chapter:** Grouping and Aggregation  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; extend from batch to streaming, distributed processing, state, time windows, backpressure, error handling, and result verification.

A sales system receives millions of events daily. Operations needs to split them into groups: **paid** and **unpaid** transactions, transactions by **region**, by **5-minute time windows**, or by **multiple criteria simultaneously** such as region and status. From those groups, the system computes counts, revenue, refunds, and error rates.

The phrase “partitioning data into conditional sets” sounds simple, yet each partitioning scheme carries a different contract. A transaction may belong to **exactly one group**, **multiple groups simultaneously**, or **no group at all**. Without defining that contract, the same dataset can be double-counted, dropped, or mis-aggregated, especially when the pipeline involves filtering, joining, deduplication, and parallel processing.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish data filtering, two-way partitioning, key-based grouping, and multi-condition classification.
2. Identify when groups must be **mutually exclusive** and **collectively exhaustive**, and when a record may belong to multiple groups.
3. Use `filter`, `Collectors.partitioningBy`, `Collectors.groupingBy`, `Collectors.mapping`, `Collectors.counting`, and `Collectors.reducing` in Java.
4. Design consistent grouping keys after parsing, normalization, deduplication, and join steps.
5. Aggregate counts, revenue, and refunds accurately, avoiding data loss from `null`, overlapping conditions, or double counting.
6. Group by event time/window and explain state, late-event handling, backpressure, and reprocessing in batch, streaming, and distributed processing.
7. Test partition completeness, merge determinism, and result reconcilability.

## 2. Four Concepts to Distinguish

Suppose the input is a set or sequence of records `D`, and `P(x)` is a true/false predicate on record `x`.

| Operation | Meaning | How can each record appear in the result? |
| --- | --- | --- |
| **Filter** | Keep only records satisfying `P` | 0 or 1 time in the filtered stream |
| **Partition by one condition** | Split `D` into two branches `P` and `¬P` | Exactly 1 branch if the predicate always yields a valid Boolean |
| **Group by key** | Place each record into the group with key `key(x)` | Exactly 1 group if each record produces one valid key |
| **Multi-label grouping** | Evaluate multiple independent predicates `P₁, P₂, ...` | 0, 1, or many groups, per policy |

With a Boolean condition defined for every record:

\[
D_{\mathrm{true}}=\{x\in D\mid P(x)\}, \quad
D_{\mathrm{false}}=\{x\in D\mid \neg P(x)\}.
\]

The two sets must be **disjoint** and their union equals all of `D`. When counting by record occurrences (even if identical content appears multiple times):

\[
N_{\mathrm{true}}+N_{\mathrm{false}}=N_{\mathrm{input}}.
\]

This equation holds only when each record is evaluated once, the predicate is deterministic, and no other step adds or removes records. In pipelines with `flatMap`, one-to-many joins, deduplication, or quarantine, specify the **boundary** where the formula applies rather than comparing row counts from different stages.

### Grouping Is Key-Based, Not Necessarily Sorting

`groupingBy` puts records sharing the same key into a group; it **does not sort the groups by default**. With `HashMap`, key iteration order is unspecified. If a report requires regions ordered by descending revenue, compute totals first and then sort the output with an explicit comparator.

### “Eligible” Does Not Always Mean “Valid”

A record failing `amount >= 100` can still be **completely valid**. It simply does not belong to the high-value transactions set. Conversely, `amount = null` or the string `"1,250"` without locale info may be **missing** or **malformed**, needing quality-contract handling before threshold comparisons. Never route `INVALID` into the “under 100” branch just because parsing failed.

## 3. Mutually Exclusive Partitions, Overlapping Sets, and Unassigned Data

Consider six illustrative transactions:

| ID | Region | Status | Amount |
| --- | --- | --- | ---: |
| o1 | HCM | PAID | 100.00 |
| o2 | HN | PAID | 50.00 |
| o3 | HCM | CANCELLED | 70.00 |
| o4 | HCM | REFUNDED | 20.00 |
| o5 | HN | PAID | 40.00 |
| o6 | HCM | PAID | 60.00 |

### 3.1. Two-Way Partitioning

The predicate `status == PAID` creates two branches:

- `true`: o1, o2, o5, o6 (4 transactions).
- `false`: o3, o4 (2 transactions).

No record appears in both branches; total records remain 6. Yet the `false` branch mixes **two different categories**: cancelled and refunded. If you need separate counts for each, group by `status` or use a multi-category classifier.

### 3.2. Grouping by a Unique Key

`key(order) = region` creates two groups:

- `HCM`: o1, o3, o4, o6 (4 records).
- `HN`: o2, o5 (2 records).

Each record maps to exactly one region **provided `region` is valid and has one deterministic value**. If `region` is missing, the system must decide: keep a separate `UNASSIGNED` group, quarantine, or exclude from regional grouping; never guess `HCM` just to make counts match.

### 3.3. Overlapping Conditions

If two independent labels are defined:

- `isHcm(order)`: transaction is in HCM.
- `isPaid(order)`: transaction is paid.

Transactions o1 and o6 satisfy **both**. Summing the HCM label count and the PAID label count double-counts those two records; that sum cannot serve as the unique transaction total.

A similar real-world case: one customer can simultaneously hold `VIP`, `newCustomer`, and `highRisk` tags. That is a **multi-label** problem, not a partition. If the business requires “each customer belongs to exactly one segment”, define **precedence rules or mutual exclusion**.

### 3.4. Belonging to No Group

Under three predicates `amount > 100`, `region == HN`, and `status == REFUNDED`, transaction o3 (HCM, CANCELLED, 70) belongs to none. In multi-label grouping, “zero groups” can be valid. In an exhaustive partition, this indicates either a design bug or a missing `OTHER` bucket definition.

## 4. Preparing Data Before Partitioning into Groups

Grouping is typically a stage after validation, parsing, normalization, and sometimes deduplication. The grouping stage contract should specify:

| Concern | Question to resolve | Why |
| --- | --- | --- |
| Grouping key | Do `" hcm "` and `"HCM"` represent the same region? | If yes, normalize before `groupingBy` |
| Missing values | Should `region=null` be quarantined or placed in `UNASSIGNED`? | `groupingBy` rejects classifiers returning `null` |
| Source statuses | What do `PAID`, `CANCELLED`, `REFUNDED` mean? | Never conflate cancelled, refunded, and unpaid |
| Duplicates | Have retries sharing `eventId` been deduplicated? | Counting both multiplies counts and revenue |
| Units | Are amounts in the same currency and scale? | Never sum USD and VND as plain numbers |
| Joins | Can one transaction match multiple reference rows? | One-to-many joins multiply records before grouping |
| Time | Group by event time or processing time? | Switching timestamps shifts windows and numbers |
| Output | Keep individual rows or only counts/sums? | Impacts memory, reconciliation, and reprocessing |

**An important rule:** normalization does not mean filling missing values by guessing. If `customerRegion` is merely inferred from a customer profile, retain an `INFERRED` flag and let reports distinguish observed regional figures from inferred ones.

## 5. Using Java Collections and the Stream API

### 5.1. `filter`: Taking a Subset

```java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();
```

`filter` returns only matching records. If you also need statistics on the non-matching branch, running a second filter scans the data twice; `partitioningBy` splits in **a single collect pass**.

### 5.2. `partitioningBy`: Splitting into Two Sets

```java
Map<Boolean, List<Order>> paidVsOther = orders.stream()
    .collect(Collectors.partitioningBy(
        order -> order.status() == Status.PAID
    ));

List<Order> paid = paidVsOther.get(true);
List<Order> other = paidVsOther.get(false);
```

`partitioningBy` always creates a map with both Boolean keys `true` and `false`, even if one branch is empty. The predicate should genuinely represent two sides of **one decision**. When three business states matter, Boolean is too coarse.

### 5.3. `groupingBy`: Multiple Groups by Key

```java
Map<String, List<Order>> byRegion = orders.stream()
    .collect(Collectors.groupingBy(Order::region));
```

By default `groupingBy` collects elements into a `List` per classifier key, without guaranteeing map type or key iteration order. With normalized, non-`null` `region` values, each transaction falls into exactly one group.

To count rows per region without keeping the full lists:

```java
Map<String, Long> counts = orders.stream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

`groupingBy` also accepts a *downstream collector* such as `mapping`, `reducing`, `summarizingInt`, `toSet`, or a custom collector for direct aggregation.

### 5.4. `mapping`: Keeping Only Needed Information

```java
Map<String, List<String>> idsByRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.mapping(Order::id, Collectors.toList())
    ));
```

Do not retain full objects when only ID lists are needed; conversely, if you later need to audit amounts, storing only IDs is insufficient if the original source becomes unavailable. Choose output structures based on storage, auditing, and ownership needs.

### 5.5. Multi-Dimensional `groupingBy` with Composite Keys

```java
record RegionStatus(String region, Status status) {}

Map<RegionStatus, Long> counts = orders.stream()
    .collect(Collectors.groupingBy(
        order -> new RegionStatus(order.region(), order.status()),
        Collectors.counting()
    ));
```

A `record` key uses immutable components, providing `equals` and `hashCode` suitable for `HashMap`. Never use mutable key objects and mutate fields used in `hashCode` after insertion into a map.

## 6. Java 17: Complete Grouping and Aggregation Example

Example goals:

1. Data is already parsed, region-normalized, and checked for amount/`eventTime`.
2. Partition transactions into `PAID` and **non-PAID**.
3. Group by region and aggregate **total record count**, **paid count**, **paid amount**, and **refunded amount**.
4. Compute **net revenue** as `paidAmount - refundedAmount`. Cancelled transaction amounts are for audit only and do not enter revenue.
5. Also group by region and 5-minute **event-time** windows.
6. Verify outputs by key without relying on map iteration order.

The code can be saved as `ConditionalGroupingDemo.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class ConditionalGroupingDemo {
    enum Status { PAID, CANCELLED, REFUNDED }

    record Order(
        String id,
        String region,
        Status status,
        BigDecimal amount,
        Instant eventTime
    ) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(status, "status");
            Objects.requireNonNull(amount, "amount");
            Objects.requireNonNull(eventTime, "eventTime");
            if (id.isBlank() || region.isBlank()
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record WindowKey(String region, Instant start) {}

    record Summary(
        long totalCount,
        long paidCount,
        BigDecimal paidAmount,
        BigDecimal refundedAmount
    ) {
        Summary {
            Objects.requireNonNull(paidAmount, "paidAmount");
            Objects.requireNonNull(refundedAmount, "refundedAmount");
        }

        static Summary empty() {
            return new Summary(
                0, 0, BigDecimal.ZERO, BigDecimal.ZERO
            );
        }

        static Summary of(Order order) {
            return switch (order.status()) {
                case PAID -> new Summary(
                    1, 1, order.amount(), BigDecimal.ZERO
                );
                case REFUNDED -> new Summary(
                    1, 0, BigDecimal.ZERO, order.amount()
                );
                case CANCELLED -> new Summary(
                    1, 0, BigDecimal.ZERO, BigDecimal.ZERO
                );
            };
        }

        Summary plus(Summary other) {
            return new Summary(
                totalCount + other.totalCount,
                paidCount + other.paidCount,
                paidAmount.add(other.paidAmount),
                refundedAmount.add(other.refundedAmount)
            );
        }

        BigDecimal netAmount() {
            return paidAmount.subtract(refundedAmount);
        }
    }

    static WindowKey fiveMinuteWindow(Order order) {
        long seconds = order.eventTime().getEpochSecond();
        long start = Math.floorDiv(seconds, 300L) * 300L;
        return new WindowKey(
            order.region(), Instant.ofEpochSecond(start)
        );
    }

    static Map<String, Summary> summarizeByRegion(
        List<Order> orders
    ) {
        Map<String, Summary> working = orders.stream()
            .collect(Collectors.groupingBy(
                Order::region,
                Collectors.reducing(
                    Summary.empty(),
                    Summary::of,
                    Summary::plus
                )
            ));
        return Map.copyOf(working);
    }

    static Map<WindowKey, Summary> summarizeByWindow(
        List<Order> orders
    ) {
        Map<WindowKey, Summary> working = orders.stream()
            .collect(Collectors.groupingBy(
                ConditionalGroupingDemo::fiveMinuteWindow,
                Collectors.reducing(
                    Summary.empty(),
                    Summary::of,
                    Summary::plus
                )
            ));
        return Map.copyOf(working);
    }

    static void requireAmount(
        Summary summary, String expected
    ) {
        if (summary == null
                || summary.netAmount().compareTo(
                    new BigDecimal(expected)) != 0) {
            throw new AssertionError(
                "Expected net=" + expected + ", got=" + summary
            );
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("o1", "HCM", Status.PAID,
                new BigDecimal("100.00"),
                Instant.parse("2026-11-29T01:01:00Z")),
            new Order("o2", "HN", Status.PAID,
                new BigDecimal("50.00"),
                Instant.parse("2026-11-29T01:03:00Z")),
            new Order("o3", "HCM", Status.CANCELLED,
                new BigDecimal("70.00"),
                Instant.parse("2026-11-29T01:04:00Z")),
            new Order("o4", "HCM", Status.REFUNDED,
                new BigDecimal("20.00"),
                Instant.parse("2026-11-29T01:06:00Z")),
            new Order("o5", "HN", Status.PAID,
                new BigDecimal("40.00"),
                Instant.parse("2026-11-29T01:07:00Z")),
            new Order("o6", "HCM", Status.PAID,
                new BigDecimal("60.00"),
                Instant.parse("2026-11-29T01:08:00Z"))
        );

        Map<Boolean, List<Order>> partition = orders.stream()
            .collect(Collectors.partitioningBy(
                order -> order.status() == Status.PAID
            ));

        if (partition.get(true).size() != 4
                || partition.get(false).size() != 2
                || partition.get(true).size()
                    + partition.get(false).size() != orders.size()) {
            throw new AssertionError("Invalid partition");
        }

        Map<String, List<Order>> grouped = orders.stream()
            .collect(Collectors.groupingBy(Order::region));
        if (grouped.get("HCM").size() != 4
                || grouped.get("HN").size() != 2) {
            throw new AssertionError("Invalid region groups");
        }

        Map<String, Summary> regions = summarizeByRegion(orders);
        Summary hcm = regions.get("HCM");
        Summary hn = regions.get("HN");

        requireAmount(hcm, "140.00");
        requireAmount(hn, "90.00");
        if (hcm.totalCount() != 4 || hcm.paidCount() != 2
                || hn.totalCount() != 2 || hn.paidCount() != 2) {
            throw new AssertionError("Wrong summary counts");
        }

        Map<WindowKey, Summary> windows =
            summarizeByWindow(orders);

        requireAmount(windows.get(new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:00:00Z"))),
            "100.00");

        requireAmount(windows.get(new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:05:00Z"))),
            "40.00");

        requireAmount(windows.get(new WindowKey(
            "HN", Instant.parse("2026-11-29T01:00:00Z"))),
            "50.00");

        requireAmount(windows.get(new WindowKey(
            "HN", Instant.parse("2026-11-29T01:05:00Z"))),
            "40.00");

        System.out.println("PAID: " + partition.get(true).size());
        System.out.println("OTHER: " + partition.get(false).size());
        System.out.println("HCM net: " + hcm.netAmount());
        System.out.println("HN net: " + hn.netAmount());
    }
}
```

Expected output:

```text
PAID: 4
OTHER: 2
HCM net: 140.00
HN net: 90.00
```

### Explanation of Design Decisions

- `Order` is a `record` with immutable components: `String`, `enum`, `BigDecimal`, and `Instant`. The input list is created via `List.of` so its structure cannot be mutated in the example.
- `partitioningBy` returns two groups for the Boolean `status == PAID`. The `false` group includes both `CANCELLED` and `REFUNDED`; **do not label that branch “cancelled”**.
- `groupingBy(Order::region)` retains per-region lists to illustrate set splitting, whereas `groupingBy(..., reducing(...))` aggregates directly so the result does not hold all lists.
- `Summary.of` builds a single record's contribution. `CANCELLED` increments `totalCount` without adding revenue; `REFUNDED` increments refunded amounts to subtract when computing `netAmount`.
- `Summary.plus` merges two intermediate results by adding counts and `BigDecimal` amounts. This is valid for merging data chunks, assuming amounts **already share the same currency unit** per the example.
- `fiveMinuteWindow` uses epoch seconds and `Math.floorDiv` to find window starts at multiples of 300 seconds, even for timestamps before the epoch. Each record lands in exactly one **5-minute tumbling window**.
- `Map.copyOf` prevents downstream stages from mutating the result map; `Summary` itself is immutable. Nothing relies on map key iteration order.
- `BigDecimal` value assertions use `compareTo` because `equals` also checks scale (e.g., `1.0` vs `1.00`).

**Example limitations:** it does not handle event ID deduplication, multi-currency FX rates, partial refunds linked to original transactions, or rollbacks on replay. Those belong in ingestion/sink stages if required by the business. Treating `REFUNDED` as a revenue-reducing event and `CANCELLED` as generating zero revenue is **specific to this example's contract**; production systems may account differently.

## 7. Multi-Condition Classification via Priority Order

When predicates can overlap yet output must assign **one single group**, build a priority-ordered classifier.

For example, classifying transactions by review priority:

```java
enum ReviewBucket { INVALID, HIGH_VALUE, REFUND, NORMAL }

static ReviewBucket classify(Order order) {
    // In production, INVALID is caught during validation.
    if (order == null) return ReviewBucket.INVALID;

    if (order.status() == Status.REFUNDED) {
        return ReviewBucket.REFUND;
    }
    if (order.status() == Status.PAID
            && order.amount().compareTo(
                new BigDecimal("100.00")) >= 0) {
        return ReviewBucket.HIGH_VALUE;
    }
    return ReviewBucket.NORMAL;
}
```

Priority-ordered `if/else` or `switch` branches create a **mutually exclusive partition**. Under these rules, a 150 refund still lands in `REFUND` because policy prioritizes refunds ahead of high value. Reordering checks changes group assignments; precedence is a business rule, not a “code optimization” detail.

You can then group by this classifier:

```java
Map<ReviewBucket, Long> bucketCounts = orders.stream()
    .collect(Collectors.groupingBy(
        ConditionalGroupingDemo::classify,
        Collectors.counting()
    ));
```

With `groupingBy`, a bucket absent from the data typically **has no key in the map**. If a report requires all four buckets, pre-populate `0` for `ReviewBucket.values()` and overwrite with counts; never interpret `map.get(bucket) == null` as zero without an explicit convention.

### A Key Distinction: Three-Valued Logic (True / False / Unknown)

Boolean predicates have only two states. In business data, “unknown” is usually **distinct** from `false`. If `amount` is missing, `amount >= 100` should be a three-way decision such as `HIGH_VALUE`, `LOW_VALUE`, `UNKNOWN`, or the record should route to an error flow before grouping. Never silently drop missing values into `LOW_VALUE`.

## 8. Overlapping Sets: One Record with Multiple Labels

When the goal is multi-dimensional independent analysis, multi-label assignment can be right:

```java
// Uses Order and Status from the Java 17 example.
record Labeled(String label, Order order) {}

List<Labeled> labels = orders.stream()
    .flatMap(order -> {
        List<String> chosen = new java.util.ArrayList<>();
        if ("HCM".equals(order.region())) {
            chosen.add("IN_HCM");
        }
        if (order.status() == Status.PAID) {
            chosen.add("PAID");
        }
        if (order.amount().compareTo(
                new BigDecimal("100.00")) >= 0) {
            chosen.add("AMOUNT_AT_LEAST_100");
        }
        return chosen.stream()
            .map(label -> new Labeled(label, order));
    })
    .toList();

Map<String, Long> labelCounts = labels.stream()
    .collect(Collectors.groupingBy(
        Labeled::label,
        Collectors.counting()
    ));
```

Transaction o1 receives three labels: `IN_HCM`, `PAID`, and `AMOUNT_AT_LEAST_100`. `labelCounts` reports **memberships per set** and cannot be summed to obtain unique transactions.

To find unique transactions matching at least one label, count by deduplicated record identity or evaluate an OR predicate over the source set. To count records matching **all three labels**, use an AND predicate. Never confuse “total label assignments” with “total records”.

### Preventing Row Multiplication When Expanding to Multiple Labels

`flatMap` can emit 0–N rows from one input; one-to-many joins have the same effect. Therefore, every reconciliation should track:

- `inputCount`: source rows after specified upstream steps;
- `assignedUniqueCount`: unique identities appearing in at least one group;
- `assignmentCount`: total label assignments emitted;
- `unassignedCount`: unique identities assigned to zero labels;
- `overlapCount`: unique identities assigned to two or more labels.

You cannot apply `sum(groupCounts) == inputCount` to multi-label outputs; instead `assignmentCount >= assignedUniqueCount`, and `assignedUniqueCount + unassignedCount == inputCount` when inputs contain no duplicate identities and every row is evaluated once.

## 9. Nested Grouping and Composite Keys

There are two ways to represent multi-dimensional groups:

**Nested maps:**

```java
Map<String, Map<Status, Long>> byRegionAndStatus =
    orders.stream().collect(Collectors.groupingBy(
        Order::region,
        Collectors.groupingBy(
            Order::status,
            Collectors.counting()
        )
    ));
```

**Composite key:**

```java
record RegionStatus(String region, Status status) {}

Map<RegionStatus, Long> flat =
    orders.stream().collect(Collectors.groupingBy(
        order -> new RegionStatus(
            order.region(), order.status()),
        Collectors.counting()
    ));
```

Both preserve the **exact same per-`(region, status)` group information** when fed the same source and predicates. Nested maps are handy when traversing “for each region, then each status”; composite keys are simpler for building flat result tables, joins, or keyed distributed state.

Choose the representation based on the consumer. If a sink expects ordered regions and statuses, sort via comparator or build a `LinkedHashMap` explicitly rather than relying on `HashMap`'s arbitrary iteration order.

### `groupingBy` vs. `toMap`

`groupingBy(keyExtractor, downstream)` allows **multiple elements** per key and aggregates them. `Collectors.toMap(key, value)` without a merge function throws `IllegalStateException` when two elements yield the same key. In transactional data, multiple orders per region are normal; `groupingBy` fits when computing counts or sums.

If you only need `Map<String, BigDecimal>` for revenue by region, you can also use:

```java
Map<String, BigDecimal> paidTotals = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .collect(Collectors.toMap(
        Order::region,
        Order::amount,
        BigDecimal::add
    ));
```

The merge function `BigDecimal::add` explicitly handles duplicate keys. Still, the output omits regions that have only `CANCELLED`/`REFUNDED` orders; if the report requires all regions with zero amounts, pre-initialize all keys or aggregate into a structure holding counts for every status.

## 10. Preserving Aggregation Correctness

When splitting data into groups and merging in parallel, aggregation needs a proper **identity element**, **associative combine**, and **ordering policy**.

For `Summary`:

\[
S=(n,\ n_{\mathrm{paid}},\ \mathrm{paidAmount},\ \mathrm{refundedAmount}).
\]

Combining two partial summaries `S₁` and `S₂` adds component-wise:

\[
S_1 \oplus S_2 =
(n_1+n_2,\ p_1+p_2,\ a_1+a_2,\ r_1+r_2).
\]

With non-overflowing integers and exact decimals, component-wise addition is associative; partitions can be aggregated locally and merged. `Summary.empty()` is the identity element. With `double`, floating-point addition order can cause minor discrepancies from binary rounding. With `BigDecimal`, establish scale/rounding rules before comparing financial outputs.

### Never Arbitrarily Average Group Averages

Suppose group A has 2 values `[10,20]` (average 15) and group B has 1 value `[100]` (average 100). Taking `(15+100)/2 = 57.5` is wrong if you want the average over **all 3 records**.

Right calculation: `(10+20+100)/3 = 43.333...`.

Accumulators must retain `sum` and `count`, computing `sum / count` at finalization under division/scale rules. This is crucial across multiple partitions or streaming state.

### Groups with Mixed Currency Units

If inputs include `100 USD` and `100 VND`, a sum of `200` is meaningless. Either group by composite key `(region, currency)` or convert using exchange rates tied to an explicit timestamp and source before summing; conversion rules must be explainable, reproducible, and auditable.

### State Keys Must Reflect Semantics

If a `REFUNDED` event simply reflects the updated state of **the same paid order**, you must not add the old `PAID` and subtract the new `REFUNDED` as two independent events unless the model is a defined delta ledger. Before aggregating, verify whether the input is an **event log** or **current-state snapshots**, and how deduplication/corrections work.

## 11. Grouping in the Pipeline: Before or After Filter, Join, and Dedup?

A typical order:

```mermaid
flowchart TD
    A["Event source / batch"] --> B["Validate & parse"]
    B -->|Invalid| E["Quarantine + error metrics"]
    B -->|Valid| C["Normalize keys, units, timestamps"]
    C --> D["Dedup / resolve revisions"]
    D --> F["Point-in-time enrich / join"]
    F --> G["Classify / group key / partition"]
    G --> H["Aggregate or retain lists"]
    H --> I["Result snapshot + metrics"]
    I --> J["Sink / dashboard / API"]
```

This is a **reference order**; filters can be pushed earlier if the predicate is independent of skipped stages and does not drop required audit counts. However, some steps cannot be swapped:

- **Normalize keys before grouping:** if `" hcm "` and `"HCM"` are one region, grouping before normalization splits them wrongly.
- **Deduplicate before aggregating:** payment event retries must not double revenue.
- **Inspect one-to-many joins:** joining an `orderId` to multiple product lines makes sense for line-level sums, yet is wrong if counting unique orders.
- **Transform amounts before filtering on net amount:** an order of 105 with a 10% discount becomes 94.50 and no longer satisfies `net >= 100` despite gross 105.
- **Assign event-time windows before windowed aggregation:** using processing time or assigning windows after discarding detailed timestamps breaks grouping.
- **Quarantine before business grouping:** schema errors must never fall into a valid group via implicit fallbacks.

Since each stage produces a distinct data shape, use separate intermediate `record` types (`RawOrder`, `ParsedOrder`, `CanonicalOrder`, `GroupedSummary`) where possible so the compiler helps prevent mixing raw and processed data.

## 12. Batch: Memory Control and Reconciliation

In bounded batch, `groupingBy(key)` with default `toList` keeps every element per group; memory can approach `O(N)` in record count. If only totals are needed, per-key accumulators typically require memory proportional to **group key count** rather than event count.

| Requirement | Approach | Memory / characteristics |
| --- | --- | --- |
| Keep all transactions per region | `groupingBy(region)` | Keeps lists of elements; convenient for drill-down |
| Count records only | `groupingBy(region, counting())` | Maintains a counter per key |
| Sum amounts only | `groupingBy(region, reducing(...))` or `toMap` with merge | Maintains an accumulator per key |
| Multiple statistical metrics | Custom collector / `Summary` | Single pass, structured state |
| Report needs all groups including empty | Initialize key domain and populate identity | Avoids treating missing keys as zero-count groups |
| Key count too large for RAM | Hash partition / external aggregation / DB | Requires key-based state merging |

When key cardinality is huge—such as grouping across tens of millions of user IDs—even per-key accumulators can exhaust RAM. Use partitioning, disk spill, or a distributed engine.

### Count Reconciliation

For a mutually exclusive partition of `N` valid records:

\[
\sum_{\text{group }g}\operatorname{count}(g)=N.
\]

If filters apply, `N` must be **post-filter row count**, not raw source rows read. When invalid/quarantined records exist, reconcile explicitly:

```text
rawReceived
  = validAccepted
  + invalidQuarantined
  + rejectedByContract

validAccepted
  = classifiedIntoExactlyOneBucket
  + explicitlyUnassigned
```

Formulas depend on boundaries and whether records can be reprocessed; during audits, clarify whether counts measure **message deliveries**, **post-dedup records**, or **unique business identities**. Never add metrics with different denominators or units.

## 13. Streaming: Partitioning by Key and Time Window

In streaming, Java's `groupingBy` on an **unbounded** stream cannot wait for stream end to return a complete `Map`; terminal operations never finish if sources emit continuously. Streaming engines rely on **keyed state**, windows, and update emission mechanisms.

Conceptual model:

```text
Immutable event
  -> validate / normalize / deduplicate
  -> keyBy(region, status)
  -> assign event-time window (5 min)
  -> update Summary in state(key, window)
  -> watermark / trigger
  -> emit versioned snapshot or delta/retraction
```

### Event Time vs. Processing Time

- **Event time:** when the event actually happened, parsed from source data with proper timezone handling.
- **Processing time:** when the system processes it. Backpressure and retries can push this far behind event time.
- **Window:** e.g., `[01:00, 01:05)` holds events with event time from 01:00:00.000 up to just before 01:05:00.000; an event at exactly 01:05:00 belongs to the next window.

An event arriving at 01:07 does not belong to window 01:05 if its event time is 01:03. Window assignment must follow the chosen, documented clock.

### Late Events and Group Adjustments

Suppose sale `o7` has event time 01:04 but arrives after the 01:00 window has emitted. Policy must choose:

1. Drop or quarantine if past allowed lateness, counting dropped events.
2. Accept and **update** the old window, emitting a newly versioned `upsert`.
3. Emit a `retraction/delta` so consumers adjust published outputs.

If an update changes a prior transaction's `region` or `eventTime`, **subtract the contribution from the old group/window** and **add it to the new group/window**. Adding only the new value causes double counting.

### Uniqueness and State TTL

Deduplicating by `eventId` requires defining a time horizon. Once TTL evicts a key from state, a replayed event can pass through again; never promise eternal deduplication when state is bounded in time. TTL choices interact directly with retries, lateness, watermarks, and memory budgets.

### Load Regulation

Some groups appear far more frequently than others—for instance, most events landing in HCM. This is **key skew**: one partition bears heavy load and hot state. Consider local sub-splitting for partial pre-aggregation followed by merging, provided the combine operation is associative and state updates remain exact.

Backpressure can lengthen window state retention, raise emission latency, and delay reference lookups. Monitor active key counts, state bytes, open windows, event-time lag, processing lag, and error/quarantine rates.

## 14. Distributed Processing and Parallel Streams

### Java `parallelStream`

Java's Stream API supports `groupingBy` in parallel streams when the collector satisfies contract requirements; the runtime creates separate accumulators and merges them. Never mutate a shared `HashMap` inside `forEach`:

```java
// Unsafe: multiple threads mutating a plain HashMap concurrently.
Map<String, Long> shared = new java.util.HashMap<>();
orders.parallelStream().forEach(order ->
    shared.merge(order.region(), 1L, Long::sum)
);
```

A proper approach is:

```java
Map<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingBy(
        Order::region,
        Collectors.counting()
    ));
```

`Collectors.groupingByConcurrent` can reduce merging overhead in suitable cases using a concurrent map, though it may **not preserve encounter order in downstream lists**. Use it only when ordering is not part of the output contract, after verifying both performance and correctness.

### Merging Across Partitions

When each worker computes `Summary` for a data slice, proper merging takes the form:

```text
Partition A: HCM -> (count=3, paid=2, refunded=20)
Partition B: HCM -> (count=2, paid=1, refunded=0)

Merge HCM:
  count = 3 + 2 = 5
  paidCount = 2 + 1 = 3
  refundedAmount = 20 + 0 = 20
  paidAmount summed similarly
```

Never merge only display-level values such as averages or rates without denominators. With multiple currencies, include currency in the key or convert under rules tied to an explicit timestamp and version.

**Determinism:** group counts and sums stay stable even if map iteration order varies. When outputting reports, sort results by `region`, `windowStart`, or `netAmount DESC` with deterministic tie-breakers. Never let task completion order or `HashMap` traversal dictate business ordering.

### Ensuring Correctness After Failures

In distributed processing, keyed state, checkpoints, source offsets, and sinks must coordinate. If outputs are written before a checkpoint completes, recovery replays data. Sinks keyed by `(region, windowStart, ruleVersion)` for `upsert` or explicitly identified correction events prevent double-summing; however, **end-to-end exactly-once** depends on the full system, not `groupBy` alone.

## 15. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Running two independent `filter`s and summing row counts | Rows matching both conditions get counted twice | Distinguish multi-label from mutually exclusive partitions |
| Using one Boolean `isPaid` for all statuses | Loses distinction among CANCELLED, REFUNDED, and PENDING | Use an enum classifier or meaningful branches |
| `groupingBy` returning a `null` key | Runtime exception during collect | `UNASSIGNED` / quarantine policy before grouping |
| Grouping before normalizing keys | `" hcm "` and `"HCM"` split into separate groups | Canonicalize per schema first |
| Using `amount == 0` to detect missing data | Drops legitimate zero-value transactions | Distinguish missing, invalid, and zero |
| Grouping after a 1:N join and counting orders | Order count inflates with joined rows | Count distinct identities or fix join cardinality |
| Aggregating all event retries | Revenue is doubled | Deduplicate / enforce idempotency / corrections before aggregating |
| `toMap(key, value)` without merge on duplicate keys | Exception on normal datasets | `groupingBy` or `toMap` with a merge function |
| Relying on `HashMap` iteration order in reports | Non-deterministic display order | Sort outputs with explicit tie-breakers |
| Keeping huge group lists in unbounded streaming | Uncontrolled state and memory growth | Windows/TTL and bounded accumulators |
| Averaging group averages for the global average | Wrong weighting | Merge `sum` and `count` |
| Emitting a summary map and continuing to mutate it | Consumers observe silent mutations | Emit immutable, versioned snapshots |

## 16. Testing Partitioning and Aggregation

A thorough test checks **which IDs belong to which sets** before checking monetary totals.

| Scenario | Input | Required outcome |
| --- | --- | --- |
| Two Boolean branches | PAID and non-PAID | Each record in one branch; sum of counts equals input |
| Three statuses | PAID/CANCELLED/REFUNDED | Never confuse REFUNDED with CANCELLED |
| Empty group | No REFUNDED transactions | Clear convention for absent / zero group |
| Key aliases | `" hcm "` and `"HCM"` | Same group after valid normalization |
| Missing key | `region=null` | No unexpected exception or misassignment |
| Overlapping groups | One PAID in HCM | Counted in both labels if multi-label; not summed as unique count |
| Zero | PAID amount 0 | Valid PAID, not treated as missing |
| Duplicates | Two events with same eventId | Handled per dedup contract; never auto-multiplied |
| Window boundary | 01:04:59.999Z and 01:05:00Z | Land in two consecutive windows |
| Late data | 01:03 event arriving after 01:00 window emitted | Verifiable upsert/retraction/drop per policy |
| Changing group key | New rev moves HCM to HN | Subtract from old group, add to new group once |
| Parallel / replay | Same deduplicated multiset | Identical count/amount per key regardless of map order |
| One-to-many join | One order matches two line items | Do not accidentally count two orders if metric is order count |
| Mixed currencies | USD and VND | Never sum directly without unit conversion |

### Checking Reconciliation Invariants

For `ConditionalGroupingDemo`, you can additionally verify:

```java
long partitionCount = partition.values().stream()
    .mapToLong(List::size)
    .sum();

long regionCount = regions.values().stream()
    .mapToLong(Summary::totalCount)
    .sum();

long windowCount = windows.values().stream()
    .mapToLong(Summary::totalCount)
    .sum();

if (partitionCount != orders.size()
        || regionCount != orders.size()
        || windowCount != orders.size()) {
    throw new AssertionError("Lost or duplicated rows");
}
```

These three checks are valid here because each `Order` enters each partition scheme exactly once, with no invalid or unassigned keys. They do not apply verbatim when an event expands into multiple labels or multiple sliding windows.

### Verifying Associativity of `Summary.plus`

```java
Summary a = Summary.of(orders.get(0));
Summary b = Summary.of(orders.get(1));
Summary c = Summary.of(orders.get(3));

Summary left = a.plus(b).plus(c);
Summary right = a.plus(b.plus(c));

if (!left.equals(right)) {
    throw new AssertionError("Summary merge is not associative");
}
```

This is an illustrative case; for production datasets, test many combinations, large volumes, `long` bounds, and `BigDecimal` scale rules. For financial systems, define how counter overflows or out-of-range monetary values are handled prior to deployment.

## 17. Practice Exercise

An e-commerce platform receives `OrderEvent` records containing `eventId`, `orderId`, `customerId`, `region`, `status`, `amount`, `currency`, `eventTime`, and `revision`. Sources may replay events, emit new revisions, and transition status from `PAID` to `REFUNDED`. Dashboards require order counts and net revenue by region, status, and 5-minute windows; marketing requires `VIP`, `NEW`, and `HIGH_VALUE` labels.

Requirements:

1. Diagram `ingest → parse → normalize → dedup/resolve → classify → group → aggregate → sink`. Identify which stages can add or remove records.
2. Design a classifier producing **a single bucket** among `PAID`, `CANCELLED`, `REFUNDED`, `UNKNOWN`. Define required preconditions and `status=null` handling.
3. Write Java `partitioningBy` for “is paid”, `groupingBy` by `(region, status)`, and a downstream collector computing `count`, `paidAmount`, and `refundedAmount`.
4. Design multi-label marketing tagging. Explain why `VIP + NEW + HIGH_VALUE` counts cannot be summed to obtain unique customers.
5. For an HCM order with rev 1 PAID amount 100 and rev 2 REFUNDED amount 20, propose an aggregate update policy depending on whether the source emits state snapshots or deltas; state explicitly when the old contribution must be subtracted.
6. Describe 5-minute event-time window grouping, late-event handling, watermarks, TTL, and update-capable sinks.
7. Design tests for partition exhaustiveness, per-group count conservation, alias normalization, retries, duplicate events, multi-partitioning, and mixed currencies.
8. Propose observability metrics for group coverage, unassigned-region count, parse error rate, average labels per record, and processing latency.

**Completion criteria:** anyone reading the contract knows how many sets a record can belong to, which predicate takes precedence, which denominator backs each group total, which cases are quarantined, and how final totals reconcile with inputs.

## Remember

**Partitioning data into conditional sets** is a semantic decision, not just calling `filter` or `groupingBy`. Determine whether sets are mutually exclusive or overlapping, whether they cover the entire dataset, where keys originate, and where missing/invalid records are handled.

In DATA_PROCESSING, normalize keys before grouping, resolve retries/revisions before summing, use `partitioningBy` for Boolean splits, `groupingBy` for key-based groups, `flatMap` when multiple labels are genuinely needed, and accumulators with sound combine operations across batch, streaming, or distributed execution. Results must include reconciliation invariants, window/late-event policies, and explicit state boundaries so they remain verifiable and reproducible.
