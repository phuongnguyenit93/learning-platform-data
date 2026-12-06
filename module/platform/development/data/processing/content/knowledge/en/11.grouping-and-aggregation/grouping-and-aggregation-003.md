# Computing Average from Sum and Count

## 1. Why Keep Both Sum and Count?

In the **DATA_PROCESSING** module, pipelines commonly read and normalize data, filter eligible records, and then use Java Collections or the Stream API to **group and aggregate**. A frequent output is an average value: average order value by region, average handling time by request type, or average exam score by course.

Computing an average looks like a simple division, but the result is correct only when three questions are answered:

1. **Which values are summed?** For example, amounts of confirmed orders, duration from receipt to completion, or values of individual deliveries?
2. **Which records are counted?** Orders, customers, events, or non-null values? How are cancelled orders, malformed records, and retry duplicates handled?
3. **Are the sum and count computed over the exact same set?** If the numerator filters by status while the denominator counts all raw source rows, the division does not reflect the business metric.

For a set of valid records, the arithmetic mean is defined as:

\[
\overline{x}=\frac{S}{N}
=\frac{\sum_{i=1}^{N}x_i}{N},\quad N>0
\]

Where **S** is the sum of eligible values and **N** is the count of valid observation units. If `N = 0`, the average is **undefined**. Do not report `0` automatically, because “no orders to measure” differs from “orders exist with an average of 0”.

**Keeping the `(sum, count)` pair** is an essential design pattern: it lets you verify the calculation, merge results across subgroups, perform distributed aggregation, store streaming state, and recompute averages without averaging already-rounded values.

## 2. Lock Down Mean Semantics Before Computing

Business example:

> “Compute the **average order value by region** across a closed set of valid orders. Each order ID must be counted at most once; cancelled orders are excluded; amounts are recorded in VND (dong) and must be valid.”

Illustrative contract:

| Component | Rule |
| --- | --- |
| Unit of observation (grain) | **One order** by `orderId` in a closed snapshot |
| Grouping | `region` normalized against the reference catalog at the same version |
| Measured value | Validated `amountDong` of the order; integer in VND |
| Eligible set | Valid and **not cancelled** orders, each `orderId` appearing exactly once |
| Sum | Sum `amountDong` of eligible orders within the same region |
| Count | Count **the exact orders that contributed to the sum** |
| Result | `averageDong = sumDong / count`; round only at presentation |
| Empty group | `count = 0`, sum is 0, **average = undefined** |
| Point in time and version | Snapshot, filter rules, cancellation handling, currency, and region catalog must be fixed |

If you want to measure “**average spend per customer**”, the denominator must be the customer count per definition; if you want to measure “**value per delivery**”, the denominator must be the count of valid deliveries. You cannot keep the order-count calculation and just rename the metric. One customer placing multiple orders makes “average per order” and “average per customer” diverge.

### 2.1. Running Data Example

Raw data for a reporting period contains these rows:

| Source row | orderId | Region | amountDong | Status | Handling |
| ---: | --- | --- | ---: | --- | --- |
| 1 | DH01 | HCM | 100000 | Valid | Accept |
| 2 | DH02 | HCM | 300000 | Valid | Accept |
| 3 | DH03 | HCM | 200000 | Valid | Accept |
| 4 | DH04 | HN | 400000 | Valid | Accept |
| 5 | DH05 | HN | 600000 | Valid | Accept |
| 6 | DH06 | HN | 500000 | Cancelled | Exclude from metric |
| 7 | DH02 | HCM | 300000 | Redelivery identical to row 2 | Deduplicate, do not double-count |
| 8 | DH08 | DN | Missing | Violates required amount contract | Quarantine for error handling |

After input validation and deduplication, there are **7 distinct orders**, one of which lacks an amount and must be quarantined; **6 orders have valid amounts**, consisting of **5 non-cancelled orders** and **1 cancelled order**. Both the sum and count for the metric come exclusively from the **5 eligible orders**.

| Region | Included amounts (VND) | Sum S (VND) | Count N | Average S/N (VND/order) |
| --- | --- | ---: | ---: | ---: |
| HCM | 100000, 300000, 200000 | 600000 | 3 | 200000.00 |
| HN | 400000, 600000 | 1000000 | 2 | 500000.00 |
| DN | No eligible orders | 0 | 0 | Undefined |
| **Overall** | 5 orders | **1600000** | **5** | **320000.00** |

Note that **DN** has no eligible records; it appears in the report only if explicitly joined with the **full region catalog**. A standard `groupingBy` only produces groups that have data. If the DN row is displayed, keep `N = 0` and average undefined—do not render it as 0 VND/order.

### 2.2. Why Not Take the Average of Averages?

Two regions have averages of **200000** and **500000** respectively. The unweighted mean of the two ratios is:

\[
\frac{200000+500000}{2}=350000
\]

The figure **350000 VND/order is wrong** when asking for the average across **all valid orders**, because HCM has 3 orders while HN has only 2. You must add **sums and counts** first:

\[
\overline{x}_{all}
=\frac{S_{\text{HCM}}+S_{\text{HN}}}{N_{\text{HCM}}+N_{\text{HN}}}
=\frac{600000+1000000}{3+2}
=320000
\]

You can also express this as a weighted average:

\[
\overline{x}_{all}
=\frac{3\cdot 200000+2\cdot 500000}{3+2}
=320000
\]

Combining **already-computed averages** via a weighted formula works only if you retain **original counts**, precision has not been lost to rounding, and the groups are disjoint. The safest and easiest approach to verify is to **merge `(S, N)`**.

## 3. The `(S, N)` Pair Is a Mergeable Aggregation Unit

For each region `g`, store the state:

\[
A_g=(S_g,N_g)
\]

When encountering a valid order with value `v`, update:

\[
(S_g,N_g)\longrightarrow(S_g+v,\ N_g+1)
\]

When combining two **non-overlapping** sets of records, merge:

\[
(S_1,N_1)\oplus(S_2,N_2)
=(S_1+S_2,\ N_1+N_2)
\]

The identity element is `(0, 0)`. When addition is performed **exactly**, this combination operation is associative and commutative: `(A ⊕ B) ⊕ C = A ⊕ (B ⊕ C)`. Therefore, a pipeline can group by batch, partition, or window and merge states, as long as **no record is counted twice**.

~~~mermaid
flowchart TD
    A["Normalized, filtered, deduplicated records"] --> B["Split into non-overlapping sets"]
    B --> C["Branch 1: sum S1, count N1"]
    B --> D["Branch 2: sum S2, count N2"]
    C --> E["Merge state: S1+S2, N1+N2"]
    D --> E
    E --> F{"N > 0?"}
    F -- "Yes" --> G["Average = S/N, round on output"]
    F -- "No" --> H["Undefined / N/A"]
~~~

**Sum and count form additive state**; an average alone cannot merge groups of different sizes. Any duplicate addition, missed record, or row-multiplying join corrupts both S and N even if the final division is arithmetically sound.

### 3.1. Meaning of Count

`N` must be the number of **observation units** that actually contributed to S, not blindly `list.size()` before filtering. Several distinct counts may exist:

- `raw_rows`: physical rows read, including redeliveries.
- `unique_orders`: distinct `orderId`s after deduplication.
- `valid_orders`: orders passing quality rules.
- `eligible_orders`: valid, non-cancelled orders included in the average.
- `invalid_rows`: rows quarantined or rejected per contract.

Do not arbitrarily substitute `eligible_orders` with `raw_rows` or `valid_orders`. If an order emits multiple events, calling `Stream.count()` per event measures “event count”, not “order count”.

## 4. Missing Values, Zeros, and Zero Denominators

Suppose `amountDong` from JSON can be omitted, null, empty string, or wrong type. Business rules must decide whether they may be treated as **0 VND**. In this example, amount is mandatory; missing or malformed values go to the error branch rather than silently becoming 0.

| Input | Meaning | Effect on S and N per example contract |
| --- | --- | --- |
| Valid amount equal to 0 | Valid order, value 0 | **S += 0, N += 1** |
| Missing amount | Missing required field | Quarantine; exclude from S/N and report source error |
| amount = null | Explicit null, violates contract | Quarantine; do not default to 0 |
| amount = empty string | Cannot parse as valid number | Quarantine or reject |
| Cancelled order | Excluded by metric policy | **Do not add to S and do not increment N** |
| Redelivered same event/order | Duplicate per source rules | Do not double-count |

For example, with 2 valid orders of `0` and `100`: `S = 100`, `N = 2`, average `50`. Dropping the zero-amount order because it seems “empty” makes the result wrong at 100.

### 4.1. `COUNT(*)` vs. `COUNT(column)` in SQL

SQL distinguishes:

~~~sql
SELECT
    region,
    SUM(amount_dong) AS sum_amount,
    COUNT(*) AS row_count,
    COUNT(amount_dong) AS non_null_amount_count,
    AVG(amount_dong) AS avg_non_null
FROM orders
GROUP BY region;
~~~

`COUNT(*)` counts all rows; `COUNT(amount_dong)` and `AVG(amount_dong)` typically ignore SQL NULLs; `SUM(amount_dong)` also typically ignores NULLs. Consequently, `SUM(amount_dong) / COUNT(*)` can yield a different result from `AVG(amount_dong)` when nulls exist.

If the contract forbids missing amounts, it is best to **validate and route invalid records before aggregation**. If the business truly wants the average of non-null values, define the measurable set explicitly and use that same set for both S and N. Never let the difference between `COUNT(*)` and `COUNT(column)` silently dictate business logic.

### 4.2. Empty Groups and Division by Zero

Do not compute `0 / 0` and do not emit `NaN` as a valid display ratio. In Java you can return `Optional<BigDecimal>`, or in reporting systems use a nullable field alongside `count = 0`. For a group with no data, the initial state is `S = 0`, `N = 0`; division is performed only when `N > 0`.

In SQL, you can use `NULLIF(count, 0)` to avoid division by zero when explicitly generating rows for empty groups. In Java, check the denominator before calling `BigDecimal.divide`.

## 5. Java 17: Single-Pass Grouping Keeping Sum and Count

The snippet below demonstrates grouping by `region`, using **BigInteger** for integer total amounts to avoid `long` overflow on large order volumes, `long` for count with overflow checks, and **BigDecimal** for division. The average is rounded only at display time.

Assumption: the input is already a snapshot with validated currency, unique `orderId`s, and no missing/type-mismatched rows. The code still validates certain invariants before processing and filters out cancelled orders per contract; source reading, schema fixes, deduplication, and quarantine sit upstream.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class MeanFromSumCount {
    private MeanFromSumCount() {}

    public record Order(
            String orderId,
            String region,
            long amountDong,
            boolean canceled) {}

    public record Totals(BigInteger sumDong, long count) {
        public Totals {
            Objects.requireNonNull(sumDong, "sumDong");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        public Optional<BigDecimal> averageDong() {
            if (count == 0) return Optional.empty();
            return Optional.of(new BigDecimal(sumDong).divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP));
        }

        public Totals merge(Totals other) {
            return new Totals(
                    sumDong.add(other.sumDong()),
                    Math.addExact(count, other.count()));
        }
    }

    private static final class Accumulator {
        private BigInteger sum = BigInteger.ZERO;
        private long count = 0;

        void add(Order order) {
            sum = sum.add(BigInteger.valueOf(order.amountDong()));
            count = Math.addExact(count, 1L);
        }

        Accumulator merge(Accumulator other) {
            sum = sum.add(other.sum);
            count = Math.addExact(count, other.count);
            return this;
        }

        Totals finish() {
            return new Totals(sum, count);
        }
    }

    public static SortedMap<String, Totals> summarize(List<Order> orders) {
        Objects.requireNonNull(orders, "orders");
        Set<String> seenIds = new HashSet<>();
        Set<String> knownRegions = Set.of("HCM", "HN", "DN");

        // The conditions below must be guaranteed by ingestion.
        // If duplicates exist, resolve by eventId/revision in an earlier step.
        for (Order o : orders) {
            Objects.requireNonNull(o, "order");
            if (o.orderId() == null || o.orderId().isBlank()
                    || o.region() == null
                    || !knownRegions.contains(o.region())
                    || o.amountDong() < 0) {
                throw new IllegalArgumentException("Invalid order: " + o);
            }
            if (!seenIds.add(o.orderId())) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + o.orderId());
            }
        }

        SortedMap<String, Totals> result = orders.stream()
                .filter(o -> !o.canceled())
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collector.of(
                                Accumulator::new,
                                Accumulator::add,
                                Accumulator::merge,
                                Accumulator::finish)));

        return Collections.unmodifiableSortedMap(result);
    }

    public static void main(String[] args) {
        List<Order> cleanOrders = List.of(
                new Order("DH01", "HCM", 100000, false),
                new Order("DH02", "HCM", 300000, false),
                new Order("DH03", "HCM", 200000, false),
                new Order("DH04", "HN", 400000, false),
                new Order("DH05", "HN", 600000, false),
                new Order("DH06", "HN", 500000, true));

        SortedMap<String, Totals> result = summarize(cleanOrders);
        result.forEach((region, totals) -> System.out.println(
                region + " -> sum=" + totals.sumDong()
                        + ", count=" + totals.count()
                        + ", average=" + totals.averageDong()
                            .map(BigDecimal::toPlainString).orElse("N/A")));

        Totals all = result.values().stream()
                .reduce(new Totals(BigInteger.ZERO, 0L), Totals::merge);
        System.out.println(
                "ALL -> sum=" + all.sumDong()
                + ", count=" + all.count()
                + ", average=" + all.averageDong()
                    .map(BigDecimal::toPlainString).orElse("N/A"));

        Totals dn = result.getOrDefault(
                "DN", new Totals(BigInteger.ZERO, 0L));
        System.out.println("DN average: " + dn.averageDong()
                .map(BigDecimal::toPlainString).orElse("N/A"));
    }
}
~~~

Expected output:

~~~text
HCM -> sum=600000, count=3, average=200000.00
HN -> sum=1000000, count=2, average=500000.00
ALL -> sum=1600000, count=5, average=320000.00
DN average: N/A
~~~

In the code, `Collector.of` creates an **(S, N)** accumulator per group. `Accumulator.merge` combines sub-branch states so the logic can work when reducing in parallel across disjoint partitions. The accumulator is internally mutable, **but the same instance is never shared across workers**; the collector does not declare the `CONCURRENT` characteristic.

`Math.addExact` detects counter overflow instead of silently wrapping. `BigInteger` prevents overflow when summing amounts across many orders, while `BigDecimal.divide(..., 2, HALF_UP)` executes **after complete summation**. In this example amounts are in dong; two decimal places is purely a display policy for the average metric. Actual settlement or monetary splitting may require different rounding rules defined by the business.

### 5.1. Why Not Store Average in the Accumulator?

Suppose 3 HCM orders and 2 HN orders have been processed. If you keep only each group's average and discard counts, there is no way to know how many orders each average represents. Storing `(sum, count)` permits exact merging; `average` is strictly derived from state.

Even when you have both averages and counts, **rounding group averages before weighting** introduces error. Merge the raw sums and counts first, then divide once at the end.

A shorter Stream alternative is `Collectors.teeing`:

~~~java
// Illustrative for small datasets where count and sum fit in long:
record SumCount(long sum, long count) {}

SumCount summary = cleanOrders.stream()
        .filter(o -> !o.canceled())
        .collect(Collectors.teeing(
                Collectors.summingLong(Order::amountDong),
                Collectors.counting(),
                SumCount::new));
~~~

This snippet only illustrates collecting two statistics together; `summingLong` can **overflow `long`** if the total is too large. For financial or high-volume data, use an appropriately sized type such as `BigInteger` and maintain invariant checks. Perform division only after both `sum` and `count` are finalized.

## 6. Mistakes That Break Averages Even When Division Is Right

### 6.1. Mismatched Record Sets for Numerator and Denominator

For instance, summing **non-cancelled** orders while counting all orders including cancelled ones:

~~~java
long wrongCount = orders.size();
// While sum is computed after filter(o -> !o.canceled()).
~~~

Including DH06 in `N` keeps sum at 1600000 but makes `N = 6`, yielding an average around 266666.67. This is a **data semantics bug**. The exact same eligibility predicate must be applied before **both summation and counting**.

### 6.2. Deduplication and Multiplying Joins

If DH02 is redelivered once with the same 300000 value, HCM's sum becomes 900000 and count becomes 4 if both are counted. HCM's average becomes **225000** instead of 200000. Duplicates distort both the denominator and the numerator.

With a one-to-many join, a single order can match two regional history rows and get counted twice after `groupBy`. Before averaging per order, ensure **each eligible order contributes at most one `(amount, 1)` pair**. If the reference table holds multiple versions, join by effective time or finalized version and check row counts.

### 6.3. Dividing Before Merging, Rounding Too Early

Suppose a group has 3 values: `100000`, `100000`, and `100001` dong. Sum `S = 300001`, `N = 3`; the true average is `100000.333...`, displayed at two decimals as **100000.33**. Computing partial averages and rounding them before merging discards the needed fractional precision.

When working with integers, `sum / count` in Java (if both operands are integral) performs **integer division** and truncates the fractional part. Use `BigDecimal` or an appropriate numeric type when higher precision is required.

### 6.4. Integer Overflow and Floating-Point Precision

`long` can overflow when adding enough numbers; `double` introduces representation errors because many decimal fractions cannot be stored exactly in binary. For money, use the smallest currency unit as an integer with overflow checks or `BigDecimal/BigInteger`. For sensor data or scientific statistics accepting tolerances, `double` may be used provided precision and distributed error-tolerance policies are documented.

### 6.5. Confusing Simple Averages with Weighted Averages

Some metrics are already **ratios over sample sets**: on-time delivery rate, error rate, conversion rate. When combining regions, add the **numerators and denominators of each ratio** first; do not average the regional percentages. Likewise, “average handling time across all requests” is not the simple mean of per-team averages if teams handle different request volumes.

### 6.6. Undefined Handling of Negative Values and Adjustments

A refund line can carry `amountDong < 0` in a transaction ledger. If the metric measures original order value, a refund may be **a separate event type** requiring linkage to the order; if the metric measures *net amount*, negatives may be valid. The Java example above rejects negatives per a **non-negative order value contract**, not a universal rule applicable to every metric.

## 7. From Collections to Batch, Streaming, and Distributed Processing

### 7.1. Batch: Splitting into Batches Then Merging State

In bounded batch, you can read partitions of data, compute `(S_g, N_g)` per region, and merge by key. With a fixed snapshot and exact arithmetic, changing batch sizes **does not alter the result**.

For example, the HCM group is split into two batches:

- Batch A: `100000, 300000` → `(400000, 2)`.
- Batch B: `200000` → `(200000, 1)`.
- Merge: `(400000, 2) ⊕ (200000, 1) = (600000, 3)` → **200000**.

If each batch divided independently and averaged the two batch averages, we would get `200000` and `200000`, which coincidentally matches the true result; that **does not prove the method is right**. Changing the numbers or batch sizes exposes the discrepancy. Always merge `(S, N)` state.

### 7.2. Streaming: Updating and Retracting Contributions

In streaming, aggregation state keyed by `(region, window)` can store `sum` and `count`. Each valid event increments sum and count **once**; state must be tied to checkpoints/offsets so restarts do not recount the same event. If the engine delivers events at-least-once, deduplicate by `eventId` or use end-to-end exactly-once within supported source, state, and sink boundaries.

If order DH02 was recorded at 300000 and a valid amendment changes it to **360000**, do not add another 360000 as a new order. For a metric tracking **current order state**, apply the adjustment:

\[
(S,N)\longrightarrow(S-300000+360000,\ N)
\]

If the order is cancelled and policy excludes cancelled orders from the average, **retract** the old contribution: `S -= 300000` and `N -= 1` (or apply the newly recognized value per state rules). If an order moves from HCM to HN, subtract its contribution from HCM and add it to HN to keep system totals consistent.

In **event-time windows**, late events can modify `sum/count` of an earlier window. Watermarks and allowed-lateness rules govern when provisional/final results are emitted, but do not replace deduplication keys or update policies. Published outputs must support upserts or emit adjustments per contract.

### 7.3. Distributed Processing: Order-Independent Merging

In distributed processing, each worker can compute partial `(S, N)` and send results to a per-region aggregator. With integers or `BigInteger`, addition is **exact and associative**, so changing merge order does not alter S or N. However, you must guarantee **each record belongs to exactly one source partition** or perform deduplication; associativity does not protect against duplicated inputs.

If one partition computes `sum=1000000,count=2` and another computes `sum=600000,count=3`, the global state is `(1600000,5)` and the average is 320000. With `double`, differing addition orders can introduce slight numerical variations; for currency, prefer exact arithmetic and round only after merging.

**Backpressure:** if downstream lags, bound unacknowledged records and keep state/checkpoints consistent. A sink failure after incrementing `sum/count` but before committing offsets can cause double addition on replay; the system must recover both state and source position from the same checkpoint or compensate/deduplicate. Never advance read progress past a failed batch and silently drop missing contributions.

## 8. Verifying Sums, Counts, and Averages

A strong test suite goes beyond checking division results. It verifies valid datasets, duplicate handling, intermediate state, and merge invariants.

### 8.1. Test Case Matrix

| Scenario | Expected result |
| --- | --- |
| Three HCM orders and two HN orders as in example | HCM: `(600000,3)`, HN: `(1000000,2)`, overall: `(1600000,5)` |
| Duplicate delivery of DH02 | Neither S nor N increases after dedup |
| Cancelled order | Contributes neither to S nor to N |
| Valid order with amount = 0 | **N increases by 1**, S stays unchanged |
| Missing/null/invalid amount type | Quarantine/reject per contract; do not default to 0 |
| DN group with no orders | `(0,0)` if displayed; average is **undefined** |
| Splitting data into multiple batches | Post-merge result matches single-pass calculation |
| Reversed source ordering | Sum and count unchanged for valid data |
| Revision increasing amount, same orderId | Adjust S by delta, N unchanged |
| Order changing region | Subtract contribution from old region, add to new region |
| Retry after crash | Does not double-add an event/order |
| Large monetary values | No silent overflow; proper type or overflow detection |
| Non-terminating average | Divided with finalized precision and rounding at the end |
| Distributed run with varying partition counts | Identical S/N; display tolerance per contract if floating point |

### 8.2. Invariants to Reconcile

- `N_g >= 0` for each group; count reflects the exact eligible observation units.
- The sum of counts across **disjoint, exhaustive** groups equals total eligible orders: `sum_g N_g = N_eligible`.
- The sum of amounts across groups equals the total amount across the eligible set: `sum_g S_g = S_eligible`.
- Average is derived from **S/N** when N is positive; when N is 0, no valid average is emitted.
- Upon redelivering the same event/record, committed state remains unchanged if deduplication is required by contract.
- Upon updates/retractions, changes in global sum and count match old and new contributions.
- Compare results by business key and **both S and N**, not solely by rounded averages. Different pairs like `(100,1)` and `(200,2)` both average to 100 despite differing data volumes.

### 8.3. Illustrative Java Tests

~~~java
// Place inside a test method with the same records/classes as Section 5.
var result = MeanFromSumCount.summarize(cleanOrders);

if (!result.get("HCM").sumDong().equals(
        java.math.BigInteger.valueOf(600000))) {
    throw new AssertionError("Wrong HCM sum");
}
if (result.get("HCM").count() != 3L) {
    throw new AssertionError("Wrong HCM count");
}

var all = result.values().stream().reduce(
        new MeanFromSumCount.Totals(java.math.BigInteger.ZERO, 0L),
        MeanFromSumCount.Totals::merge);
if (all.count() != 5L || !all.sumDong().equals(
        java.math.BigInteger.valueOf(1600000))) {
    throw new AssertionError("Wrong global totals");
}
if (!all.averageDong().orElseThrow().equals(
        new java.math.BigDecimal("320000.00"))) {
    throw new AssertionError("Wrong global average");
}
~~~

This snippet must sit inside a method that defines `cleanOrders` as in the main example. In real projects, use JUnit and test boundary cases, duplicates, zeros, empty groups, non-terminating divisions, and error recovery. These checks illustrate **correctness criteria** for aggregation rather than a full production QA suite.

## 9. Output Contract Template and Decisions to Lock Down

An output structure may include:

| Field | Meaning |
| --- | --- |
| `region` | Normalized grouping key |
| `sum_amount_dong` | Total amount of eligible orders |
| `eligible_order_count` | Number of orders that contributed to the sum |
| `average_amount_dong` | Value derived from sum/count, nullable when N = 0 |
| `source_snapshot`, `rule_version` | Data and rules used to produce the metric |
| `as_of` | Timestamp of the closed source/state |
| `quality_status` | Data reconciliation status before publication |

Illustrative YAML representation for internal alignment (for illustration only):

~~~yaml
metric: average_order_amount_by_region
grain: one_current_order_per_order_id
group_by: [region]
source_snapshot: orders-2026-W47-close
eligible_when: "validated && !canceled"
value: amountDong
unit: "VND per order"
sum_field: sum_amount_dong
count_field: eligible_order_count
mean_formula: "sum_amount_dong / eligible_order_count"
rounding: "HALF_UP, 2 decimals, once after division"
zero_denominator: null
duplicate_policy: "dedup by orderId and authoritative revision"
correction_policy: "retract previous contribution, apply new"
rule_version: "avg-order-v1"
~~~

In practice, clarify which order states are authoritative, source completeness expectations, how returns/refunds affect amounts, and historical data access permissions. Whenever formulas or filter predicates change, version the rules and evaluate backfilling prior results.

## 10. Self-Check Practice

Group A has 2 requests handled in 10 and 20 minutes; group B has 3 requests handled in 30, 40, and 50 minutes. Include only completed, non-duplicate requests.

**Question 1.** Compute `(S,N)` for each group.

- A: `S_A = 10 + 20 = 30` minutes, `N_A = 2`, average **15 minutes/request**.
- B: `S_B = 30 + 40 + 50 = 120` minutes, `N_B = 3`, average **40 minutes/request**.

**Question 2.** What is the overall average across both groups?

\[
\overline{x}=\frac{30+120}{2+3}=30\ \text{minutes/request}
\]

Do not use `(15 + 40)/2 = 27.5` minutes because groups A and B have different request counts.

**Question 3.** If a request in group B is redelivered twice due to retries, should N increase by two? — **No**, if the metric tracks unique requests. Deduplicate by authoritative event/request key before aggregating.

**Question 4.** Is a newly completed request with a duration of 0 minutes counted? — **Yes**, if 0 is valid under the duration definition; increment N by one while S stays unchanged.

**Question 5.** Group C has no completed requests; is its average 0 minutes? — **No**; count is 0 so the average is undefined and can be displayed as N/A.

**Question 6.** After publication, a group B request is corrected from 50 to 45 minutes. If the metric reflects current state, how must it be updated? — `S_B` decreases by 5, `N_B` stays 3; B's new average is `115/3 = 38.333...` minutes, displayed as **38.33** if the contract rounds to two decimals. Persist revisions/adjustments per publication policy.

When designing a **grouping and aggregation** stage, confirm **exactly which record set the sum–count pair measures, how duplicates/nulls/cancellations are handled, empty-group semantics, rounding timing, and how states merge across batches or partitions**. Carrying `(S,N)` all the way to the output boundary keeps averages accurate, verifiable, and safe across batch, streaming, and distributed systems.
