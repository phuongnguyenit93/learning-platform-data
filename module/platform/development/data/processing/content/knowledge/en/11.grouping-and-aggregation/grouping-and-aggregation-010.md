# Aggregating Over Empty Sets and Missing Values

In **DATA_PROCESSING** pipelines, grouping and aggregation operations such as `count`, `sum`, `average`, `min`, and `max` commonly generate revenue reports, transaction counts, sensor measurements, or time-windowed statistics. Yet the meaning of the result differs dramatically across **having no records**, **having records whose target value is missing**, and **having records whose value is genuinely 0**.

For instance, a regional revenue report displaying **0 VND** might mean that the region recorded no sales. However, if the system has not received data yet or every amount is `null`, reporting 0 is an unfounded claim. This issue surfaces at every stage of a pipeline: after normalization and filtering, after exploding records into multiple elements, during joins with external sources, when grouping with Java Collections/Stream API, and when merging batch partitions, streaming windows, or distributed workers.

This lesson in the **Grouping and Aggregation** chapter explains how to define semantics for empty sets and missing data, implement them cleanly in Java, contrast them with SQL, bound state/resources, and verify that the pipeline never silently turns “unknown” into “zero”.

## 1. Four Scenarios That Must Be Distinguished

Suppose we need total `amount` by `region`. Consider four cases:

| Region | Records in group | `amount` values | Status |
|---|---:|---|---|
| VN | 3 | `100, null, 50` | Has valid values **and** missing values |
| SG | 1 | `null` | Has records, yet **every amount is missing** |
| JP | 1 | `0` | Has a **valid value of 0** |
| TH | 0 | No records | **Group does not exist** in observed input |

If we sum the known numbers:

- VN sums to **150** across **2** valid values; the third record is still missing `amount`.
- SG has no eligible amounts to compute a meaningful sum from actual data.
- JP sums to **0**, because one valid value of 0 was observed.
- TH has no records; `groupingBy` on raw data will not automatically create a TH group.

A bare `sum=0` cannot distinguish the last three cases on its own. To keep results auditable, store **group record count**, **valid value count**, and **missing value count** alongside the sum.

### Result Classification Table

| Group status | `rowCount` | `knownCount` | `missingCount` | Meaning |
|---|---:|---:|---:|---|
| `NO_ROWS` | 0 | 0 | 0 | No records belonging to the group within observed data scope |
| `ALL_MISSING` | > 0 | 0 | Equal to `rowCount` | Records exist, yet the aggregated field has no populated values |
| `PARTIAL_MISSING` | > 0 | > 0 | > 0 | Partial valid values exist; the sum is only the **known partial sum** |
| `COMPLETE` | > 0 | Equal to `rowCount` | 0 | Every record in the group has a valid value; total can be reported for the committed scope |

This table assumes each examined record has one amount field and type errors were already separated during validation. If records were rejected or filtered prior to grouping, track those counts too; you cannot use post-filter `rowCount` to claim the original source had no data.

## 2. Mathematical Aggregation Over Empty Sets

An aggregation applies an operator across multiple elements. Some operations have an **identity element**, whereas others have no natural value on an empty set.

| Aggregation | Non-empty set | Empty set: mathematical result / return type |
|---|---|---|
| Element count `count` | Number of elements | **0** |
| Sum `sum` | Sum of all numbers | **0** if empty sum is defined by the additive identity |
| Product `product` | Product of all numbers | **1** if empty product is defined by the multiplicative identity |
| Average `average` | Sum / count | **Undefined** because denominator is 0 |
| Minimum `min` | Smallest element | **No value**, unless the problem domain defines a special sentinel |
| Maximum `max` | Largest element | **No value**, unless the problem domain defines a special sentinel |
| Median `median` | Middle value after sorting | **Undefined** with zero elements |
| Ratio `numerator / denominator` | Quotient of two quantities | **Undefined** when denominator is 0, unless business rules specify publication handling |

For addition:

~~~text
sum([])               = 0
sum([100, 50])        = 150
sum([0])              = 0
count([])             = 0
average([])           = undefined (cannot divide by 0)
~~~

**Distinguish two layers:**

1. At the **algorithmic** layer, the identity value `0` lets you combine slices even when one partition has zero elements.
2. At the **business reporting** layer, “0 observed transactions” does not prove “actual revenue is 0”, especially when sources are incomplete or data is missing.

Therefore, an accumulator can start with sum `0`, while outputs should retain **data completeness status** and **observation scope** instead of blindly publishing 0 as a final answer.

### Why Does Identity Matter in Distributed Systems?

An aggregation that supports efficient splitting and re-merging usually relies on an associative combine operation with an identity element—a *monoid* structure. For non-overflowing integer addition:

~~~text
(A + B) + C = A + (B + C)
A + 0 = 0 + A = A
~~~

When a partition has zero records, a local sum of 0 merges cleanly with other sums without altering arithmetic. Still, **whether that partition had any data cannot be inferred from sum 0 alone**; carry counts or metadata as well.

## 3. What Counts as “Missing Data”?

Missing data is more than just Java `null`:

| Case | Example | Possible right interpretation |
|---|---|---|
| Absent field | JSON `{"id":"E1"}` without `amount` | Schema did not supply an amount |
| Explicit null | JSON `{"id":"E1","amount":null}` | Value unknown or cleared per convention |
| Empty string | CSV with blank cell or `""` | May represent missing per CSV spec, or invalid data |
| Wrong type | `{"amount":"abc"}` | Parse/validation error, not the number 0 |
| Invalid value | `amount=-10` when contract requires non-negative | Requires business/schema error classification |
| Entire record never arrived | Expected file/event not yet received | Cannot be detected merely by scanning present records |
| Unmatched join | `LEFT JOIN` finds no reference row | Missing on the join side, distinct from a real null reference attribute |
| Special floating-point values | `NaN`, `+Infinity` in float processing | Needs policy to drop, quarantine, or handle separately |

Normalization decisions belong at the ingress boundary. Never automatically map `null → 0` for `amount` if 0 is a distinct valid business value. Likewise, do not treat every parse error as “skip record”, which makes missing-data rates vanish from reports.

**Crucial example:** two distinct events both have `amount=0`. They are still **two valid records**, so `count=2` and `sum=0`. By contrast, two records with `amount=null` give `rowCount=2`, `knownCount=0`, and an unknown sum. The monetary total of that group cannot be inferred merely because the machine finished scanning two records.

## 4. Java Stream API: What Do Operators Return on Empty Sets?

Java has no single convention across all aggregations. Know the **return type of each API**:

| Java expression | Empty set | Key detail to remember |
|---|---|---|
| `Stream.empty().count()` | `0L` | Counts stream elements |
| `IntStream.empty().sum()` | `0` | Additive identity |
| `LongStream.empty().sum()` | `0L` | Can overflow on large data |
| `DoubleStream.empty().sum()` | `0.0` | Floating-point precision caveats |
| `IntStream.empty().average()` | `OptionalDouble.empty()` | No samples to average |
| `IntStream.empty().min()` | `OptionalInt.empty()` | No minimum exists on empty set |
| `IntStream.empty().max()` | `OptionalInt.empty()` | No maximum exists on empty set |
| `Stream.<BigDecimal>empty().reduce(BigDecimal.ZERO, BigDecimal::add)` | `BigDecimal.ZERO` | Identity provided, returns sum 0 |
| `Stream.<BigDecimal>empty().reduce(BigDecimal::add)` | `Optional.empty()` | No identity, no element to return |
| `Stream.empty().collect(Collectors.counting())` | `0L` | Zero elements after collector |
| `Stream.<Integer>empty().collect(Collectors.averagingInt(x -> x))` | `0.0` | **Differs from** `IntStream.average()` |
| `Stream.empty().collect(Collectors.toList())` | Empty list | Does not invent business data |

### Two Averaging APIs with Different Semantics

~~~java
import java.util.List;
import java.util.OptionalDouble;
import java.util.stream.Collectors;

List<Integer> empty = List.of();

OptionalDouble averageWithStream =
        empty.stream().mapToInt(Integer::intValue).average();

double averageWithCollector =
        empty.stream().collect(
                Collectors.averagingInt(Integer::intValue));

System.out.println(averageWithStream.isEmpty()); // true
System.out.println(averageWithCollector);        // 0.0
~~~

`Collectors.averagingInt` returns `0.0` when empty per its API contract; never use that value directly to report “average equals 0” when data is empty. To express “no average”, retain `count` and publish average only when `count > 0`, or use `OptionalDouble` where appropriate.

### Sentinel Values in Summary Statistics

`IntSummaryStatistics` tracks `count`, `sum`, `min`, `max`, and `average`. When empty, `count=0`, `sum=0`, `average=0.0`, while `min=Integer.MAX_VALUE` and `max=Integer.MIN_VALUE` are **technical sentinels**. Never expose those two sentinels on a dashboard as actual min/max values.

~~~java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics stats =
        IntStream.empty().summaryStatistics();

System.out.println(stats.getCount());   // 0
System.out.println(stats.getSum());     // 0
System.out.println(stats.getAverage()); // 0.0
System.out.println(stats.getMin());     // Integer.MAX_VALUE
System.out.println(stats.getMax());     // Integer.MIN_VALUE
~~~

Always check `getCount()>0` before turning `min`, `max`, or `average` from summary statistics into business metrics.

## 5. Nulls in Java: Summing Known Values Deliberately

A `Stream<BigDecimal>` can contain nulls if source inputs were not checked. Calling addition directly on null triggers `NullPointerException`:

~~~java
// Unsafe if source contains null:
BigDecimal sum = source.stream()
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

A **deliberate** way to sum present values:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

List<BigDecimal> amounts = java.util.Arrays.asList(
        new BigDecimal("100"), null, new BigDecimal("50"));

long knownCount = amounts.stream()
        .filter(Objects::nonNull)
        .count();

long missingCount = amounts.size() - knownCount;

BigDecimal sumKnown = amounts.stream()
        .filter(Objects::nonNull)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(knownCount);   // 2
System.out.println(missingCount); // 1
System.out.println(sumKnown);     // 150
~~~

**Note:** `sumKnown=150` in the example is strictly the sum of known values. If the report requires **exact total revenue across all records**, 150 cannot be considered final yet because one record is missing its amount. Mark it `PARTIAL_MISSING` or await repair/reconciliation per policy.

Handling options for missing values vary:

| Policy | Effect | When appropriate |
|---|---|---|
| **Skip null when summing, keep counters** | Gives partial known sum without hiding missingness | Exploratory stats and provisional reports |
| **Quarantine missing records** | Prevents invalid data from entering primary results | Money, audits, or required fields |
| **Fail entire group/batch** | Enforces strict completeness contract | Financial reports requiring 100% completeness |
| **Replace null with 0** | Produces a computable sum yet can distort meaning | Only when schema explicitly defines null as 0 |
| **Impute statistically** | Helpful in analytics/ML | Must disclose estimation method, uncertainty, and never pass off as raw measurements |

Never mix **skipping** with **zero-filling** when computing averages: `[100, null, 50]` has a known-value average of `75` (divided by 2), whereas `[100, 0, 50]` averages `50` (divided by 3). Neither equals “the true average of all three records” while the third value remains unknown.

## 6. Java 17: Complete Model Retaining Data Completeness Status

Below is a Java 17 example you can place in `MissingValueAggregation.java` and run standalone. It demonstrates all four cases from Section 1 while separating the **algorithmic additive identity 0** from the **reportable known sum**.

Illustrative contract:

- `region` is a required key, non-null and non-blank. Bad region values must be validated/quarantined at ingress.
- `amount` may be null to represent an unavailable amount; the record is still counted.
- Do not coerce null to 0.
- `TH` is an **expected reporting group** with zero records in the input.
- When values are present, `knownSum` can be published with status `PARTIAL_MISSING` if nulls remain; do not label it `FINAL_TOTAL` in that case.
- Average is computed only over **known values**, rounded to two decimal places using `HALF_UP` for illustration.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public final class MissingValueAggregation {

    record Sale(String id, String region, BigDecimal amount) {
        Sale {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            if (id.isBlank() || region.isBlank()) {
                throw new IllegalArgumentException(
                        "id and region are required");
            }
            // amount may be null under this example's contract.
        }
    }

    enum Completeness {
        NO_ROWS, ALL_MISSING, PARTIAL_MISSING, COMPLETE
    }

    record Summary(
            long rowCount,
            long knownCount,
            long missingCount,
            BigDecimal sumIdentity,
            Optional<BigDecimal> knownSum,
            Optional<BigDecimal> averageOfKnown,
            Optional<BigDecimal> minKnown,
            Optional<BigDecimal> maxKnown,
            Completeness completeness) {}

    static Summary summarize(List<Sale> group) {
        List<BigDecimal> knownValues = group.stream()
                .map(Sale::amount)
                .filter(Objects::nonNull)
                .toList();

        long rows = group.size();
        long known = knownValues.size();
        long missing = rows - known;

        // Additive identity. Equals 0 even when knownValues is empty.
        BigDecimal sum = knownValues.stream()
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Do not publish a monetary sum when no numbers were observed.
        Optional<BigDecimal> knownSum = known == 0
                ? Optional.empty()
                : Optional.of(sum);

        Optional<BigDecimal> average = known == 0
                ? Optional.empty()
                : Optional.of(sum.divide(
                        BigDecimal.valueOf(known),
                        2,
                        RoundingMode.HALF_UP));

        Optional<BigDecimal> min =
                knownValues.stream().min(BigDecimal::compareTo);

        Optional<BigDecimal> max =
                knownValues.stream().max(BigDecimal::compareTo);

        Completeness status = rows == 0
                ? Completeness.NO_ROWS
                : known == 0
                        ? Completeness.ALL_MISSING
                        : missing > 0
                                ? Completeness.PARTIAL_MISSING
                                : Completeness.COMPLETE;

        return new Summary(
                rows, known, missing, sum,
                knownSum, average, min, max, status);
    }

    static String display(Optional<BigDecimal> value) {
        return value.map(BigDecimal::toPlainString).orElse("N/A");
    }

    public static void main(String[] args) {
        List<Sale> sales = Arrays.asList(
                new Sale("E1", "VN", new BigDecimal("100")),
                new Sale("E2", "VN", null),
                new Sale("E3", "VN", new BigDecimal("50")),
                new Sale("E4", "SG", null),
                new Sale("E5", "JP", BigDecimal.ZERO));

        Map<String, List<Sale>> byRegion = sales.stream()
                .collect(Collectors.groupingBy(Sale::region));

        // Report target includes regions absent from the input.
        for (String region : List.of("VN", "SG", "JP", "TH")) {
            Summary s = summarize(
                    byRegion.getOrDefault(region, List.of()));

            System.out.printf(
                    "%s: status=%s, rows=%d, known=%d, missing=%d,"
                    + " identitySum=%s, knownSum=%s, avgKnown=%s%n",
                    region, s.completeness(),
                    s.rowCount(), s.knownCount(), s.missingCount(),
                    s.sumIdentity().toPlainString(),
                    display(s.knownSum()),
                    display(s.averageOfKnown()));
        }
    }
}
~~~

Expected output (shortened line wrapping for readability):

~~~text
VN: status=PARTIAL_MISSING, rows=3, known=2, missing=1,
    identitySum=150, knownSum=150, avgKnown=75.00
SG: status=ALL_MISSING, rows=1, known=0, missing=1,
    identitySum=0, knownSum=N/A, avgKnown=N/A
JP: status=COMPLETE, rows=1, known=1, missing=0,
    identitySum=0, knownSum=0, avgKnown=0.00
TH: status=NO_ROWS, rows=0, known=0, missing=0,
    identitySum=0, knownSum=N/A, avgKnown=N/A
~~~

In actual `printf` output, each region prints on **a single line**; lines are wrapped here solely for readability.

**Meaning of the two sum fields:**

- `sumIdentity` serves internal algorithms; for SG and TH it returns `0` because there are no numbers to add.
- `knownSum` is optional: present only when at least one valid amount exists. For VN, 150 is **not yet a complete total** because `completeness=PARTIAL_MISSING`. For JP, 0 is a genuine number because `knownCount=1`.

If a strict business rule permits publishing totals **only when `completeness=COMPLETE`**, add a `reportableTotal` returning `Optional.empty()` for VN, SG, and TH alike. Document that policy explicitly in the output contract.

The example intentionally uses `BigDecimal` instead of `double` for money; production precision and rounding must follow the system's currency rules. If source amounts have invalid syntax, parse/validate upfront rather than silently turning parse errors into null and erasing the root cause.

## 7. No Group vs. Empty Group Are Not the Same Result

One of the most important behaviors of `groupingBy`:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

// Completely empty input:
Map<String, Long> counts = List.<String>of().stream()
        .collect(Collectors.groupingBy(
                String::toString, Collectors.counting()));

// counts.isEmpty() == true; NO "VN" key with value 0.
~~~

`Collectors.groupingBy` creates only groups **that actually had elements pass through the pipeline**. A key that never appears has no entry in the Map unless your program explicitly populates it. Thus:

~~~text
{}                   -> no groups created
{"VN": 0}            -> VN group exists with published aggregate 0
{"VN": null}         -> VN group exists with null value, needs contract interpretation
{"VN": 0, "SG": 0}   -> two groups present with total 0
~~~

Only when you know the **expected group catalog** (e.g., list of 63 provinces at a data version, region catalog, or all active products) can you emit entries for missing groups. Distinguish:

- Empty group **permitted to report 0** because zero records were confirmed in a complete snapshot.
- Group with no data yet **because the source is incomplete**, which must not report 0 as final.
- Group outside the valid catalog, which should not be fabricated.

### Null Grouping Keys Are a Separate Issue

In Java:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record Row(String region, long amount) {}

List<Row> rows = List.of(new Row(null, 100));

// Throws NullPointerException in groupingBy collector
// because the classifier returns null:
var byRegion = rows.stream()
        .collect(Collectors.groupingBy(Row::region));
~~~

`HashMap` permits a null key, whereas Java's `Collectors.groupingBy` rejects classifiers returning null. Do not just write `groupingBy(row -> row.region())` hoping for an automatic “null group”. Missing key fields must be **validated** and routed separately, or intentionally mapped to a typed value like `RegionKey.Unknown`. Be cautious with raw strings like `"UNKNOWN"`, as they can collide with a real region code of the same name.

## 8. Comparing Semantics with SQL

SQL handles `NULL` differently from Java primitive Streams. Consider the table:

| region | amount |
|---|---:|
| VN | 100 |
| VN | NULL |
| VN | 50 |
| SG | NULL |
| JP | 0 |

Query:

~~~sql
SELECT
    region,
    COUNT(*) AS row_count,
    COUNT(amount) AS known_count,
    SUM(amount) AS sum_known,
    AVG(amount) AS avg_known,
    MIN(amount) AS min_known,
    MAX(amount) AS max_known
FROM sales
GROUP BY region
ORDER BY region;
~~~

Under standard SQL semantics:

| region | COUNT(*) | COUNT(amount) | SUM(amount) | AVG(amount) |
|---|---:|---:|---:|---:|
| JP | 1 | 1 | 0 | 0 |
| SG | 1 | 0 | NULL | NULL |
| VN | 3 | 2 | 150 | 75 |

`COUNT(*)` counts **rows**, including rows with `amount=NULL`. `COUNT(amount)` counts only rows where `amount` is not null. `SUM/AVG/MIN/MAX(amount)` ignore nulls, yet when **zero non-null values exist**, `SUM/AVG/MIN/MAX` return `NULL`. That is why `SUM(amount)` for SG is `NULL`, unlike Java's `sumIdentity=0`.

### SQL on a Completely Empty Table

Without `GROUP BY`:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(amount) AS total_amount
FROM sales
WHERE 1 = 0;
~~~

The result is **one aggregate row** with `total_rows=0` and `total_amount=NULL`. With `GROUP BY region` on zero rows, however, the result returns **zero group rows**. That is the difference between **whole-set aggregation** and **per-existing-group aggregation**.

### Be Careful with COALESCE

~~~sql
SELECT
    region,
    COALESCE(SUM(amount), 0) AS amount_defaulted
FROM sales
GROUP BY region;
~~~

`COALESCE(SUM(amount),0)` turns SG from `NULL` into `0`, erasing the distinction between “all values missing” and “observed revenue of 0”. To preserve meaning, include `COUNT(*)`, `COUNT(amount)`, `SUM(amount)`, and completeness status. Use a default of 0 only when the report/business rules explicitly **permit** that interpretation.

With a `LEFT JOIN` from a region catalog to sales data, an unmatched region produces **one result row** whose fact columns are `NULL`. Then `COUNT(*)` on the joined result is **1**, even with zero transactions. To count transactions, count a **non-null** fact key (such as `COUNT(sale.id)`) and clearly distinguish a missing join from an existing transaction with a null amount.

Database engines can differ in syntax, numeric types, rounding, and overflow; verify implementation details whenever Java and SQL must match identically.

## 9. Average: Never Take the Unweighted Average of Averages

When distributing data across partitions, averages are easy to get wrong.

Suppose:

~~~text
Partition A: 2 values [10, 20]
    sum = 30, knownCount = 2, avg = 15

Partition B: 1 value [100]
    sum = 100, knownCount = 1, avg = 100
~~~

**Wrong:** `(15 + 100) / 2 = 57.5`.

**Right:** `(30 + 100) / (2 + 1) = 130 / 3 ≈ 43.33`.

The state to merge is **`(sum, knownCount)`**, not `average` alone. When missing values exist, carry `rowCount` and `missingCount` too so you know which records were excluded from the denominator.

An accumulator can hold:

~~~text
Accumulator {
  rowCount: long,
  knownCount: long,
  missingCount: long,
  sumKnown: BigDecimal
}
~~~

Combine operation across accumulators:

~~~text
combine(A, B) = (
  A.rowCount + B.rowCount,
  A.knownCount + B.knownCount,
  A.missingCount + B.missingCount,
  A.sumKnown + B.sumKnown
)

empty = (0, 0, 0, 0)
~~~

After combining, classify completeness and compute average only if `knownCount > 0`. For monetary values, apply agreed precision and rounding at the **final step**; rounding local averages before combining introduces error.

### Java 17: Per-Partition Accumulation Followed by Merge

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record Partial(long rows, long known, BigDecimal sumKnown) {
    Partial {
        Objects.requireNonNull(sumKnown);
    }

    static Partial empty() {
        return new Partial(0, 0, BigDecimal.ZERO);
    }

    static Partial fromAmounts(List<BigDecimal> amounts) {
        Partial result = empty();
        for (BigDecimal value : amounts) {
            result = new Partial(
                    result.rows() + 1,
                    result.known() + (value == null ? 0 : 1),
                    result.sumKnown().add(
                            value == null ? BigDecimal.ZERO : value));
        }
        return result;
    }

    Partial merge(Partial other) {
        return new Partial(
                rows + other.rows(),
                known + other.known(),
                sumKnown.add(other.sumKnown()));
    }

    long missing() {
        return rows - known;
    }
}
~~~

This snippet is **a standalone Java record usable inside a class or separate file**, describing an immutable partial aggregate. The full example in Section 6 prints outputs; this record strictly expresses the distributed merge rule.

With `double`, floating-point addition is **not strictly associative** due to rounding; partition summation order can alter trailing digits. For exact monetary results, prefer integers in the smallest currency unit with overflow checks or `BigDecimal` with an explicit scale policy.

## 10. Batch: Conditions for Publishing 0 as a Final Result

Bounded batches have clear endpoints, yet **reading 0 records** does not prove business data is truly empty. An input file might not be generated yet, a source connection might fail, a query might time out, or a snapshot might be incomplete.

To publish “no transactions today, total = 0” reliably, you must:

1. **Define snapshot scope:** business date, timezone, source version, and ingestion cutoff.
2. **Verify clean source completion:** confirm an empty file was legitimately published, the query completed and read fully, or a manifest states `rowCount=0`.
3. **Reconcile branches:** rows read, rows filtered out, invalid rows, and missing amounts.
4. **Apply aggregation policy:** should an empty set display 0 or “no data”?
5. **Commit results consistently:** when writing multiple regions for a period, ensure final/complete status adheres to the system's commit protocol.

Examples:

| Scenario | Source | Result to publish |
|---|---|---|
| Valid snapshot file proving zero transactions for the day | 0 input records, complete manifest | May report `0` with status `FINAL_EMPTY` if contract allows |
| Query timed out, failed to read records | Unconfirmed scope | `UNKNOWN/FAILED`, **do not** emit 0 as real |
| Read 100 transactions, filter excludes all validly | `input=100, filtered=100` | `0` for the selected set, alongside filter counts and proper status |
| Read 100 transactions, all `amount=null` | `input=100, known=0, missing=100` | `ALL_MISSING`; sum is undefined from real data |
| 5 valid rows with amount equal to 0 | `known=5, missing=0` | Real total 0, status `COMPLETE` |

On batch reruns, the same snapshot and policy must yield the same output; avoid double-adding when sinks perform incremental updates. Prefer writing by period key and data version via idempotent upserts or transactions.

## 11. Streaming: Windows Without Events Do Not Automatically Emit 0

In streaming, events can arrive late and inputs may temporarily go silent. When grouping by event-time windows, engines normally allocate state only for **windows/keys triggered by arriving events or configured timers**. Therefore, do not assume every quiet minute automatically emits a row with total 0.

Example:

~~~text
10:00-10:01  2 orders (100, 50)    -> known partial sum = 150
10:01-10:02  No events             -> may produce no output at all
10:02-10:03  1 order (0)           -> valid aggregate = 0
~~~

If a dashboard requires a continuous per-minute chart, design an intentional **time tick/calendar source** or *gap-filling* step, and specify whether “no events” equates to 0.

### Late Data and Window Result Updates

Suppose window `[10:00,10:01)` published total `150` at 10:02. An order occurring at 10:00:55 arrives at 10:05 with `amount=20`. If the contract permits late events:

- The published result may need an **update to 170**.
- If the window is closed and state evicted, route the record to reconciliation or a side output per policy.
- Never merely append another `170` row without an update key/version, or readers may sum both `150` and `170`.
- A window reported as 0 due to “no events yet” must not be marked final while late data can still arrive.

If a value initially `null` is amended to `20`, the accumulator must update **`knownCount/missingCount/sum`** accordingly. In stateful pipelines supporting updates/retractions, adding 20 again without subtracting or replacing old state corrupts the sum. Never treat an update as a brand-new independent event when the business requires one final value per ID.

### Watermarks, State, and Data Age

Watermarks reflect **event-time** progress per engine policy. Coordinate:

- When **provisional** vs. **final** results are emitted.
- Allowed lateness: how long late data is accepted and corrected.
- State TTL/retention: long enough for accurate updates, yet bounded.
- Idle partitions and interrupted sources: never treat silence as proof a window is complete.
- How **empty windows** are detected and recorded.

Late backfill of missing values requires IDs, versioning, and deduplication so retries do not double-count.

## 12. Distributed Processing: Adding Partials While Preserving Missingness

In distributed execution, each worker sees only a slice of data. A partition with **zero records** produces an empty accumulator, yet that cannot prove the **entire group** has no data.

~~~text
Partition A: [100, null]  -> rows=2, known=1, missing=1, sum=100
Partition B: []           -> rows=0, known=0, missing=0, sum=0
Partition C: [50]         -> rows=1, known=1, missing=0, sum=50
                               |
                               v
                      merge by key
                      rows=3, known=2,
                      missing=1, sum=150
                      status=PARTIAL_MISSING
~~~

Determine final status only after all partitions within the **snapshot/window scope** complete or pass the defined watermark/cutoff.

### Commonly Overlooked Risks

| Risk | Consequence | Mitigation |
|---|---|---|
| Worker returns only `sum=0` without counts | Cannot tell empty partition from zero values | Transmit `rowCount/knownCount/missingCount` too |
| Averaging local averages | Wrong weights across partitions | Merge `sum` and `count`, divide at the end |
| Duplicate data after retries | Double counting and summing | Deduplicate by event ID, checkpoints, idempotent sinks |
| Join multiplies records | Inflated sums and counts | Verify join cardinality and output grain |
| Null or malformed group key | Dropped group or unexpected exception | Validate/route explicitly before `groupByKey` |
| Hot key dominates traffic | Overloaded worker, huge state | Local pre-aggregation and appropriate partitioning |
| Increasing partitions with `double` | Floating-point differences in trailing digits | Pick exact representations and tolerance policies |
| State evicted too early | Unable to update on late data | Align TTL and allowed lateness |

Not every aggregation merges as easily:

- `sum` and `count` combine via addition.
- `min/max` combine when present; accumulators must keep **`hasValue`/`Optional`** instead of mistaking sentinels for real data.
- `average` needs `sum+count`.
- `distinct count` may need key sets or approximate algorithms with documented error bounds.
- Exact `median/percentile` may require detailed data or complex summaries; you cannot sum or average local medians for a global median.

When events can be **deleted or updated**, `min/max` are harder to retract than `sum`: if the minimum value is removed, a single `min` variable cannot recover the next smallest value. You need structures tracking multiple values/frequencies or source recomputation.

## 13. Ordering Filter, Join, Grouping, and Defining “Empty Set”

In complex pipelines, a set can become empty at several points:

~~~text
[100 source records]
        |
        v
[Validate] --------> 10 invalid records
        |
        v
[90 valid records]
        |
        v
[Filter] ----------> 90 out-of-scope records
        |
        v
[0 selected records]
        |
        v
[Grouping/Aggregation] -> no groups if using groupingBy
~~~

“0 selected records” is not “source had no records”. For reports that must explain **why no results appeared**, track:

- Source records read (`sourceCount`).
- Records rejected for schema errors (`invalidCount`).
- Records excluded by business filters (`filteredCount`).
- Post-filter records (`selectedCount`).
- Post-join / post-explode records (`postJoinCount`), plus expansion factor if any.
- Known vs. missing values per group (`knownCount/missingCount`).
- Input completion and output commit status.

### Joins Can Introduce New Missing Values

An orders table with `region=VN` and `customerId=C1` is `LEFT JOIN`ed with a customers table. If C1 is not found, `customerTier` from the reference side becomes null. Grouping by `customerTier` without a policy can dump all such orders into “no tier” or drop them, leaving tier totals short.

Distinguish **no matching reference record** from **reference record matched with null tier**; retain join/match status if the two have different business meanings.

### Exploding Records Can Produce Empty Subsets

An order with `items=[]` produces 0 child items after `flatMap`. This differs from an order missing the `items` field, and does not prove the order amount is 0. Reconcile `parentCount`, `childCount`, zero-child parents, and null errors to sum accurately at the target grain.

## 14. Output Contract: Passing Value and Status Together

A durable output design carries enough metadata to distinguish results:

~~~json
{
  "metric": "sales_amount_by_region",
  "region": "VN",
  "period": "2026-11-29",
  "timeZone": "Asia/Ho_Chi_Minh",
  "rowCount": 3,
  "knownCount": 2,
  "missingCount": 1,
  "sumKnown": "150.00",
  "averageOfKnown": "75.00",
  "status": "PARTIAL_MISSING",
  "final": false,
  "snapshotVersion": "daily-orders-v3"
}
~~~

The JSON above is an **illustrative contract template**, not a universal standard. `sumKnown` is encoded as a string to avoid JSON number precision drift across systems with different numeric types. `final=false` because the dataset still has missing values or the source has not completed full reconciliation per contract.

Illustrative output policy table:

| Status | `sumKnown` | `reportableTotal` if completeness required | Display |
|---|---|---|---|
| `NO_ROWS` | No numbers observed | Can be 0 **only when** final snapshot is valid and contract permits | “No activity” or 0 with note |
| `ALL_MISSING` | Absent | Absent | “Missing data” |
| `PARTIAL_MISSING` | Has partial known sum | Absent / awaiting completion | “Provisional”, with missing count |
| `COMPLETE` | Present | Present | Confirmed total for scope |

**Having no result row** differs from **having a row with null** and **having a row with 0**. For APIs and dashboards, agree on all three cases. Never use `0` as a sentinel for “in progress” when real money can equal 0.

## 15. Observability, Alerting, and Resource Bounds

To keep pipelines verifiable, monitor:

| Metric | Purpose |
|---|---|
| `input_records_total` | Total records received |
| `records_valid_total`, `records_filtered_total`, `records_invalid_total` | Distinguish empty source from filtered/failed data |
| `aggregation_rows_total` | Records actually entering grouping |
| `aggregation_known_values_total` | Computable values |
| `aggregation_missing_values_total` | Null/missing values |
| `aggregation_group_count` | Distinct groups observed |
| `aggregation_empty_expected_groups` | Expected groups lacking input |
| `aggregation_partial_groups_total` | Groups with partial missing data |
| `aggregation_all_missing_groups_total` | Groups with all values missing |
| `aggregation_latency_seconds` | Time to compute/merge partials |
| `state_entries`, `state_bytes` | State size by key/window |
| `watermark_lag_seconds`, `late_events_total` | Event-time progress and lateness |
| `output_commit_failures_total` | Computed results failing to persist |
| `source_completion_status` | Whether input completed or remains partial |

Metric labels should have bounded cardinality—such as pipeline, stage, status category, and schema version. Never put `orderId` or unbounded dynamic keys into metric labels, as doing so overloads monitoring backends; use controlled traces, logs, or audit tables for record-level tracing.

### Resource Bounds

`Collectors.groupingBy` retains state per group; high group cardinality increases RAM usage. In streaming, memory also depends on **open windows**, retention, key count, and late data. Storing full element lists per group (`groupingBy(..., toList())`) scales RAM with the entire input rather than group count.

For associative aggregations, prefer **compact per-key accumulators** like `(rowCount,knownCount,sum)` whenever individual records need not be retained; pair with bounded queues, backpressure, and controlled checkpoints/spills. If updates/retractions require modifying past records, accumulators must retain enough state or source access to update accurately—never trade correctness for RAM by arbitrarily evicting active state.

## 16. Essential Test Scenarios

| Scenario | Input | Expected behavior |
|---|---|---|
| Completely empty set | `[]` | `count=0`, `sumIdentity=0`, no average/min/max value |
| Only null values | `[null,null]` | `rows=2`, `known=0`, `missing=2`; do not report sum 0 as real revenue |
| Valid zero value | `[0]` | `rows=1`, `known=1`, `sumKnown=0`, `average=0` |
| Mixed values and nulls | `[100,null,50]` | `known=2`, `missing=1`, known sum 150, known avg 75 |
| All filtered out | 100 source rows, 0 pass filter | Reconcile source=100/filtered=100/selected=0 |
| Absent group | No TH key | `groupingBy` omits TH unless explicitly filled |
| Null grouping key | `region=null` | Validate/quarantine or Unknown policy; no unexpected NPE in `groupingBy` |
| SQL SUM all nulls | Group SG has NULL amounts | `SUM=NULL`, `COUNT(*)=1`, `COUNT(amount)=0` |
| SQL query zero rows | `WHERE 1=0` | Non-GROUP BY returns 1 row count 0, sum NULL; GROUP BY returns 0 rows |
| Unmatched Left Join | Region has no fact rows | Do not count null-extended row as a real transaction |
| Distributed average | Partition A has 2 values, B has 1 | Merge sum/count; do not unweighted-average local averages |
| Empty partition | Partition has zero records | Identity merges cleanly, yet source status must still be verified |
| Late event | Window already emitted 150, late 20 arrives | Update/reconcile to 170 per contract |
| Null amended to number | Same event ID updates amount | Adjust known/missing/sum without double-counting |
| Source timeout | Failed to read file/broker | `UNKNOWN/FAILED` status; never publish 0 |
| Retry after sink write | Worker restarts before checkpoint | Does not double-add aggregate |
| Hot key or many windows | One key dominates traffic | State/backpressure within budget and accurate result |
| Large integers | Sum exceeds `int/long` | Overflow detected / appropriately sized type used |

**A good test suite asserts both** output numbers and metadata: `rowCount`, `knownCount`, `missingCount`, completeness, source status, and commit state. Asserting only that `sum()` returns 0 on an empty list does not prove the pipeline is right.

## 17. Common Mistakes

1. **Equating an empty set with business total 0.** An algorithmic identity does not prove data completeness.
2. **Coercing null to 0 without a contract.** Distorts averages, measured counts, and result semantics.
3. **Confusing an absent group with a zero-sum group.** `groupingBy` does not automatically generate expected groups.
4. **Using `Collectors.averagingInt` on an empty set and reporting average=0.** The API returns 0.0, yet the mathematical mean remains undefined.
5. **Exposing `SummaryStatistics` sentinel min/max values in reports.** Always guard with `count > 0`.
6. **Conflating `COUNT(*)` with `COUNT(amount)` in SQL.** One counts rows; the other counts non-null values.
7. **Applying `COALESCE(SUM(...),0)` too early.** Masks all-null groups.
8. **Passing null as a key to `Collectors.groupingBy`.** Throws exceptions; route upfront instead.
9. **Averaging local partition averages.** Wrong whenever partitions have unequal observation counts.
10. **Summing duplicates after retries or 1:N joins.** Fails to enforce grain and idempotency.
11. **Assuming streaming silence means completion.** A window may not yet satisfy watermark completion criteria.
12. **Failing to update missingness counts when records are amended.** Sum may look right while metadata stays wrong, or vice versa.
13. **Dropping error/filter branches from reconciliation.** Reporting 0 post-filter records misleads readers into thinking the source was empty.
14. **Leaving group and window counts unbounded.** State bloats, inflating latency and exhausting RAM.

## 18. Aggregation Contract Sign-Off Checklist

- [ ] Defined exact record grain and grouping keys; validated null/bad types on keys before grouping.
- [ ] Distinguished **NO_ROWS**, **ALL_MISSING**, **PARTIAL_MISSING**, and **COMPLETE** (or equivalent statuses).
- [ ] Clarified `sum(empty)` is 0 at the accumulator layer without dictating final business display.
- [ ] Specified `average/min/max` have no value on empty valid sets; verified Java API return types in use.
- [ ] Established explicit null rules: quarantine, skip with counts, fill default, or impute; never implicit.
- [ ] Tracked `rowCount`, `knownCount`, `missingCount`, and source status to interpret sums.
- [ ] Decided whether absent expected groups are materialized and how they are represented.
- [ ] Reconciled semantic differences between Java Stream API and SQL `COUNT/SUM/AVG/GROUP BY` and `LEFT JOIN`.
- [ ] For batch: snapshots/cutoffs, clean source completion, filter/error reconciliation, and commits.
- [ ] For streaming: windows, event time, watermarks, allowed lateness, retractions/upserts, and TTL.
- [ ] For distributed: merged partials via sum/count without averaging averages; controlled key skew, replays, overflow, and resources.
- [ ] Tested empty sets, all-nulls, valid zeros, partial missingness, absent groups, source failures, retries, and late data.

**Remember:** **No records**, **records with no valid values**, and **records with a valid value of 0** are three distinct facts. Java can use additive identity `0` to merge sums efficiently, yet a DATA_PROCESSING pipeline delivers trustworthy numbers only when it preserves counts, missing-data status, source completion scope, and publication policies across batch, streaming, and distributed execution.
