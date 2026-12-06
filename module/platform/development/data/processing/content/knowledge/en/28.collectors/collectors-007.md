# Counting, Summing, Averaging, and Statistics

A **DATA_PROCESSING** pipeline reads sales events, normalizes product codes, filters out non-reportable records, eliminates redeliveries, joins reference data, and groups revenue by category. Users want to know **how many valid transactions occurred**, the **total amount**, **average value**, **minimum/maximum**, and sometimes metrics like variance. In Java 17, built-in `Collector`s such as `counting()`, `summingLong()`, `averagingLong()`, and `summarizingLong()` express these operations concisely.

However, a syntactically valid formula is not necessarily business-accurate. `counting()` counts **elements forwarded to the collector**, without automatically recognizing duplicate records. `summingLong()` adds `long` values without automatically guarding against overflow. `averagingLong()` returns a `double`, which is not an exact decimal representation for all monetary amounts. If one group has 2 transactions and another has 20 transactions, the **average of the two group averages** is not the average of all 22 transactions. In streaming or distributed processing, retries, time windows, and partial-result merges introduce additional correctness requirements.

This lesson belongs to the **Collector** chapter in the **DATA_PROCESSING** module. We will study how to count, sum, average, and summarize with Java Collections and the Stream API; distinguish record counts from committed business effects; choose numeric types; verify results; and apply these patterns to batch, streaming, distributed execution, state, backpressure, and output publication boundaries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Stream.count()`, `Collectors.counting()`, `Collectors.counting()` as a downstream collector, and `COUNT(DISTINCT)` by business key.
2. Use `summingInt`, `summingLong`, `summingDouble`, and primitive Streams to sum in consistent units.
3. Use `averagingInt`, `averagingLong`, and `averagingDouble`; explain empty inputs, rounding, precision, and weighted averages.
4. Read `IntSummaryStatistics`, `LongSummaryStatistics`, and `DoubleSummaryStatistics` from `summarizingInt/Long/Double`.
5. Combine `groupingBy`, `partitioningBy`, `mapping`, `filtering`, `collectingAndThen`, and `teeing` appropriately.
6. Design a custom collector with `supplier`, `accumulator`, `combiner`, and `finisher` to check overflow and emit immutable statistics.
7. Distinguish exact from approximate statistics; recognize that variance, percentiles, and distinct counts do not come automatically from `summarizingLong`.
8. Merge partial results via `(sum,count,min,max)` instead of combining averages, protecting key, currency, and window scope.
9. Write a complete Java 17 program with event-ID deduplication, per-category statistics, and baseline reconciliation.
10. Test collectors under empty inputs, negative values, duplicates, numeric bounds, parallel/retry execution, and late-arriving data.

## 2. Before Counting: Define the Dataset Being Summarized

Consider eight **deliveries** in a batch, including one heartbeat and one redelivery:

| Delivery | Event ID | Kind | Currency | Category | Amount (cents) | Role |
|---:|---|---|---|---|---:|---|
| 1 | E-01 | SALE | USD | PHONE | 1,200 | Valid |
| 2 | E-02 | SALE | USD | BOOK | 500 | Valid |
| 3 | H-01 | HEARTBEAT | — | — | 0 | Control event |
| 4 | E-03 | SALE | USD | PHONE | 300 | Valid |
| 5 | E-04 | SALE | USD | LAPTOP | 2,500 | Valid |
| 6 | E-05 | CORRECTION | USD | PHONE | -100 | Assumed valid adjustment delta |
| 7 | E-03 | SALE | USD | PHONE | 300 | Redelivery, same ID/payload |
| 8 | E-06 | SALE | USD | BOOK | 200 | Valid |

Different quantities:

```text
Source read attempts                    = 8
SALE/CORRECTION attempts after filter   = 7
Unique business events                  = 6
Filtered heartbeats                     = 1
Deduplicated redeliveries               = 1
Sum of unique valid events              = 4,600 cents
Average per unique event                = 4,600 / 6 cents
```

Placing `counting()` **before** deduplication yields 7 instead of 6. Placing it on the raw source yields 8. No collector knows on its own what "valid transaction" means: the pipeline must define the **counting unit**, source, filters, dedup key, corrections, and window scope upfront.

### 2.1. Counting Unit and Denominator Must Be Explicit

| What You Want to Count | Input Fed to Count | Caveat |
|---|---|---|
| Broker deliveries | Every record-receive callback | Retries inflate this count |
| Successfully parsed records | Only records passing parse/validation | May still contain duplicates |
| Unique events | Set deduplicated by stable identity | Same `orderId` may have different revisions |
| Valid `SALE` transactions | Events filtered by `kind` and policy | Do not conflate with `CORRECTION` |
| Group contributions | Events having effects per group/window | One event can contribute to multiple sliding windows |
| Published result rows | Output facts or aggregate rows | Group count differs from event count |
| Committed events | Durable ledger/markers per transaction | Never substitute attempt logs/metrics |

### 2.2. Do Not Count Malformed Records as Zero-Dollar Transactions

If `amountCents` fails to parse, turning it into `0` and passing it through `counting()` makes transaction counts look complete while understating totals. Decide **STOP / SKIP / QUARANTINE** per contract and summarize only accepted records. If a group still has quarantined items, the report may require a `PROVISIONAL` label or blocking `FINAL`.

## 3. Quick Selection Table for Collector APIs

| Need | Collector / API | Result Type | Notes |
|---|---|---|---|
| Count entire Stream | `stream.count()` | `long` | Terminal; may short-circuit from known source size |
| Count as downstream | `Collectors.counting()` | `Long` | Useful inside `groupingBy` |
| Sum `int` | `Collectors.summingInt(mapper)` | `Integer` | Can overflow `int` |
| Sum `long` | `Collectors.summingLong(mapper)` | `Long` | Can overflow `long` |
| Sum `double` | `Collectors.summingDouble(mapper)` | `Double` | Floating-point error, NaN/Infinity |
| Average integers | `averagingInt/Long(mapper)` | `Double` | Returns `0.0` when empty |
| Average floating-point | `averagingDouble(mapper)` | `Double` | Sensitive to order and precision |
| Count/sum/min/max/avg | `summarizingInt/Long/Double(mapper)` | `*SummaryStatistics` | Reads multiple metrics in one collect |
| Group count | `groupingBy(classifier, counting())` | `Map<K,Long>` | Counts elements reaching each group's collector |
| Group sum | `groupingBy(classifier, summingLong(...))` | `Map<K,Long>` | Must preserve consistent currency/unit |
| Group statistics | `groupingBy(classifier, summarizingLong(...))` | `Map<K,LongSummaryStatistics>` | Statistics object is mutable |
| Count two boolean branches | `partitioningBy(predicate, counting())` | `Map<Boolean,Long>` | Always includes both boolean keys |
| Combine two collects | `teeing(c1,c2,merger)` | Per merger | Java 12+, still holds both states |

`Long`/`Double` wrappers appear because generic `Collector`s return reference types. For a single standalone count or sum, `LongStream.count()` or `mapToLong(...).reduce(...)` can be cleaner than building a Map.

## 4. Counting with `Stream.count()`

```java
long allRecords = source.stream().count();

long saleAttempts = source.stream()
        .filter(e -> "SALE".equals(e.kind()))
        .count();
```

`count()` returns the number of elements in the Stream after preceding operations; it ignores numeric element values. On a `List` with known size and size-preserving operations, Java 17 may compute the count without executing intermediate callbacks.

### 4.1. Do Not Measure Effects Using `peek`

```java
// WRONG: there is no guarantee peek executes for every element.
long count = source.stream()
        .peek(row -> writeRevenue(row))
        .count();
```

When a source is `SIZED` and operations do not alter cardinality, `count()` can skip traversal so `writeRevenue` never runs. Even when callbacks run, they lack transactions, idempotency, and recovery. Committed counts must come from **durable ledgers/results**, not `peek` or `logger.info` call counts.

### 4.2. Counting After Filtering

```java
long positiveSales = accepted.stream()
        .filter(e -> e.amountCents() > 0L)
        .count();
```

Note: if `CORRECTION -100` is accepted yet you count only positive amounts, the result is no longer "all business events." Name it `positiveSales` rather than an ambiguous `transactionCount`.

### 4.3. Counting Distinct Elements Differs from Total Elements

```java
long distinctIds = accepted.stream()
        .map(Event::eventId)
        .distinct()
        .count();
```

This counts distinct IDs by `equals/hashCode`, retaining state proportional to distinct values. It does **not** check for identical IDs carrying conflicting payloads. If a business correction carries a new ID, keep it; if you deduplicate by `orderId`, you risk dropping valid corrections.

## 5. `Collectors.counting()`: Downstream Counting

`counting()` shines when each group needs its own count:

```java
Map<String, Long> countByCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.counting()));
```

Using the six unique events from Section 2:

| Category | Count |
|---|---:|
| BOOK | 2 |
| LAPTOP | 1 |
| PHONE | 3 |

Variables `accepted` and `Event` in short snippets are defined completely in Section 16's runnable demo.

### 5.1. Does Sum of `groupingBy` Counts Always Equal `count()`?

```java
long global = accepted.stream().count();
long grouped = countByCategory.values().stream()
        .mapToLong(Long::longValue)
        .sum();
```

When **each event belongs to exactly one category** and no overflow occurs, `global == grouped`. That equality breaks when:

- An event is `flatMap`ped into multiple joined pairs;
- An event contributes to multiple sliding windows;
- An event is filtered in one branch and not another;
- A null category fails or routes differently under another policy;
- Grouped partial results are merged twice due to task retries.

Never treat this equality as a universal invariant across all pipelines.

### 5.2. `groupingBy` and Null Keys

By the JDK contract for `Collectors.groupingBy`, the classifier must never return `null` for an element. If `category` is missing, **validate/QUARANTINE** or map to `UNKNOWN` when allowed by contract rather than returning null and expecting Map handling.

### 5.3. When You Only Need a Total Count

```java
long count = accepted.size(); // When accepted is already a stable List.
```

Do not construct a Map only to sum its counts when grouping is not needed. Pick the simplest API matching the input and contract.

## 6. Summing: `summingInt`, `summingLong`, `summingDouble`

```java
long totalCents = accepted.stream()
        .collect(Collectors.summingLong(Event::amountCents));

Map<String, Long> sumByCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.summingLong(Event::amountCents)));
```

For our example:

```text
PHONE  = 1200 + 300 - 100 = 1400 cents
BOOK   = 500 + 200         = 700 cents
LAPTOP = 2500              = 2500 cents
TOTAL  = 1400 + 700 + 2500 = 4600 cents
```

### 6.1. Choosing the Right Numeric Type for the Data Domain

| Numeric Domain | Common Mapper | Issue to Handle |
|---|---|---|
| Small quantities in `int` | `summingInt` | `int` overflow |
| Money in cents or large counts | `summingLong` | `long` overflow |
| Approximate measurements | `summingDouble` | Floating-point error, NaN, Infinity |
| Decimal money / high precision | `BigDecimal` with `reducing` or custom collector | Scale, rounding, currency |
| Integers exceeding `long` | `BigInteger` | Higher memory/CPU, needs verification |

Numeric choice also depends on **units**. Never add USD cents with VND, or milliseconds with seconds, without an explicit conversion policy.

### 6.2. Avoid Overflow Before Entering the Collector

```java
// Dangerous if quantity * unitPriceCents runs in int arithmetic:
// .collect(summingLong(x -> x.quantity() * x.unitPriceCents()));

// If both fields are int, cast to long before multiplying:
.collect(Collectors.summingLong(
        x -> (long) x.quantity() * x.unitPriceCents()));
```

Even casting to `long` may not suffice if the true product exceeds `long`. To catch overflow:

```java
long lineCents = Math.multiplyExact(
        (long) quantity,
        (long) unitPriceCents);
```

This snippet assumes `quantity` and `unitPriceCents` are defined; it illustrates arithmetic safety checks. **`summingLong` does not use `Math.addExact`** to detect overflow automatically.

### 6.3. Integer Summation with Overflow Detection

```java
long checkedTotal = accepted.stream()
        .mapToLong(Event::amountCents)
        .reduce(0L, Math::addExact);
```

When sums stay within `long`, this catches intermediate overflow instead of silently wrapping. Under parallel reduction, partial summation groupings can differ; **a final mathematical sum that fits in `long` does not guarantee every intermediate partial sum fits in `long`**. If strict order-independence is required despite large canceling values, use `BigInteger` or a sufficiently wide type and check range at the output boundary.

### 6.4. `summingDouble` Is Not the Default Tool for Money

`double` represents binary floating-point numbers, so many decimal fractions like `0.1` have no exact representation. Addition order can also alter the least-significant digits. `Collectors.summingDouble` uses compensated summation in the JDK, yet still does not make binary floats exact decimal money; NaN/Infinity and extreme magnitude differences require dedicated handling.

For money, normally use **integer minor units** or `BigDecimal` with explicit scale and rounding. For approximate telemetry, `double` is appropriate when bounded error is acceptable.

## 7. Averaging: Statistical Meaning Must Come Before API

The arithmetic mean of `n` values:

\[
\bar{x} = \frac{\sum_{i=1}^{n} x_i}{n}
\]

Java provides:

```java
double meanCents = accepted.stream()
        .collect(Collectors.averagingLong(Event::amountCents));

Map<String, Double> averageByCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.averagingLong(Event::amountCents)));
```

Across the six valid events:

| Group | Count | Sum (cents) | Average (cents/event) |
|---|---:|---:|---:|
| PHONE | 3 | 1,400 | 466.666… |
| BOOK | 2 | 700 | 350 |
| LAPTOP | 1 | 2,500 | 2,500 |
| **Overall** | **6** | **4,600** | **766.666…** |

**Repeating decimals** like `466.666…` need a rounding rule for display. `averagingLong` returns `Double`; do not assume it stores exact decimals or applies a business-approved monetary rounding rule.

### 7.1. The Average of Averages Is Usually Wrong

Taking the unweighted mean of the three category averages yields:

```text
(466.666… + 350 + 2500) / 3 ≈ 1105.56
```

That is the **equal-weighted average of three categories**, not the **average per event**. Each group has a different record count.

For the true overall mean:

```text
globalAverage = SUM(groupSum) / SUM(groupCount)
              = 4600 / 6
              ≈ 766.67 cents/event
```

Averaging averages **can** be valid only when every group has equal size, or when business logic specifically defines an equal-weighted category mean; name the metric clearly.

### 7.2. Weighted Average

Given each group `g` with mean `avg_g` and weight `n_g`:

\[
\bar{x}=\frac{\sum_g n_g\bar{x}_g}{\sum_g n_g}
=\frac{\sum_g \mathrm{sum}_g}{\sum_g \mathrm{count}_g}
\]

In distributed processing, retaining **`(sum,count)`** for merging directly computes the record-weighted average without computing intermediate averages and trying to merge them.

### 7.3. Monetary Averages with `BigDecimal`

Computing an average from reconciled `sumCents` and `count`:

```java
Optional<BigDecimal> averageCents =
        count == 0L
        ? Optional.empty()
        : Optional.of(
            BigDecimal.valueOf(sumCents).divide(
                BigDecimal.valueOf(count),
                2,
                RoundingMode.HALF_UP));
```

`HALF_UP` here is an **illustrative rounding mode**, not mandatory for every domain; many financial systems use `HALF_EVEN` or specific rules. Keeping `2` decimal places in **cents** is likewise a display/measurement choice; decide whether fractional precision must be preserved further.

Never call `new BigDecimal(double)` when expecting an exact decimal literal: it preserves the exact binary `double` value rather than the decimal text the author likely intended. For canonical decimals, parse `BigDecimal` from strings or `BigDecimal.valueOf(...)` per contract.

## 8. Empty Cases: `0` Can Differ from "No Data"

On an empty source:

```java
long count = Stream.<Long>empty()
        .collect(Collectors.counting());           // 0

long sum = Stream.<Long>empty()
        .collect(Collectors.summingLong(Long::longValue)); // 0

double avg = Stream.<Long>empty()
        .collect(Collectors.averagingLong(Long::longValue)); // 0.0
```

These are the **identity values of the collectors**, not proof that "revenue was zero." In a dashboard, if the source is offline or lacks a complete snapshot, surface `NO_DATA`/`INCOMPLETE` instead of silently publishing zero revenue.

### 8.1. Key Present, Zero Records After Filtering

`groupingBy` combined with `Collectors.filtering` can retain a group from the raw source whose downstream receives **0 records**:

```java
Map<String, Long> positiveCountByCategory =
        accepted.stream().collect(Collectors.groupingBy(
            Event::category,
            Collectors.filtering(
                e -> e.amountCents() > 0L,
                Collectors.counting())));
```

If a category has only negative corrections, the group still appears with `count=0`. If `filter` runs **before** `groupingBy`, that category disappears from the Map completely.

| Pipeline | Group With Only Filtered-Out Events |
|---|---|
| `stream.filter(p).collect(groupingBy(k,counting()))` | Typically **no key** |
| `stream.collect(groupingBy(k,filtering(p,counting())))` | **Key present**, value `0` if group was created |

This distinction matters for reports requiring every category to appear. If a category **is absent from the input altogether**, `groupingBy` does not synthesize an empty bucket; join against a complete reference catalog to emit zero buckets per contract.

## 9. `summarizingInt`, `summarizingLong`, and `summarizingDouble`

When you need `count, sum, min, max, average` for the same quantity, use `summarizingLong` instead of collecting five times:

```java
LongSummaryStatistics stats = accepted.stream()
        .collect(Collectors.summarizingLong(Event::amountCents));

long n = stats.getCount();
long sum = stats.getSum();
long min = stats.getMin();
long max = stats.getMax();
double average = stats.getAverage();
```

Corresponding statistics classes:

| Collector | Result Type | Field Types Used |
|---|---|---|
| `summarizingInt` | `IntSummaryStatistics` | `long` count, `long` sum, `int` min/max, `double` avg |
| `summarizingLong` | `LongSummaryStatistics` | `long` count/sum/min/max, `double` avg |
| `summarizingDouble` | `DoubleSummaryStatistics` | `long` count, `double` sum/min/max/avg |

`IntSummaryStatistics` uses `long` to accumulate the sum of `int` inputs. `LongSummaryStatistics` stores sum as `long` and can overflow; `DoubleSummaryStatistics` uses binary floating-point and requires accounting for NaN/Infinity and precision.

### 9.1. Per-Category Statistics

```java
Map<String, LongSummaryStatistics> byCategory =
        accepted.stream().collect(Collectors.groupingBy(
                Event::category,
                TreeMap::new,
                Collectors.summarizingLong(Event::amountCents)));
```

Using Section 2's dataset:

| Group | Count | Sum | Min | Max | Avg |
|---|---:|---:|---:|---:|---:|
| BOOK | 2 | 700 | 200 | 500 | 350 |
| LAPTOP | 1 | 2,500 | 2,500 | 2,500 | 2,500 |
| PHONE | 3 | 1,400 | -100 | 1,200 | 466.666… |

A negative min on PHONE **can be valid** when a `CORRECTION` event is a legitimate negative delta. If the goal is "smallest original order amount," never mix `SALE` and `CORRECTION` and label the result "min order"; filter the set per business semantics.

### 9.2. Why `SummaryStatistics` Does Not Mean "All Statistics"

These classes provide mainly five metrics: `count`, `sum`, `min`, `max`, and `average`. They **do not provide**:

- Median or percentiles (p50/p95/p99);
- Mode;
- Variance/standard deviation;
- `COUNT(DISTINCT)`;
- Top-k;
- Confidence intervals, error bounds, or unequal weights.

Those metrics require dedicated collectors, algorithms, and state—especially when merging across partitions.

### 9.3. Empty Inputs Have Sentinel Min/Max Values

```java
LongSummaryStatistics empty = Stream.<Long>empty()
        .collect(Collectors.summarizingLong(Long::longValue));

System.out.println(empty.getCount());   // 0
System.out.println(empty.getSum());     // 0
System.out.println(empty.getAverage()); // 0.0
System.out.println(empty.getMin());     // Long.MAX_VALUE
System.out.println(empty.getMax());     // Long.MIN_VALUE
```

Never publish `Long.MAX_VALUE` as the "minimum" of an empty set. Always **check `count == 0` first** and convert min/max to `OptionalLong.empty()` or a `NO_DATA` state in your API.

### 9.4. `SummaryStatistics` Objects Are Mutable

The summary statistics classes expose `accept` and `combine` methods designed for accumulation. If a result Map is handed to consumers able to call `accept`, they can alter stats post-collect. Before publishing, convert them into **immutable records** holding count/sum/min/max/average and corresponding version/visibility metadata rather than exposing mutable internal accumulators.

## 10. Floating-Point Numbers, NaN, Infinity, and Interpretation

```java
DoubleSummaryStatistics latencyStats = latencies.stream()
        .collect(Collectors.summarizingDouble(
                Double::doubleValue));
```

`latencies` here represents a validated `Double` collection of latencies. Distinguish:

- **NaN** is not a normal latency value; it propagates into sum, average, and min/max per API rules.
- **Positive/negative infinity** makes sums non-finite and is not a normal valid measured latency.
- Summation order of `double` values can alter rounding.
- `-0.0` and `+0.0` have subtle comparison differences in some operations.
- `DoubleSummaryStatistics` still merely summarizes numbers reaching it; it does not detect duplicate deliveries from retries.

A typical policy for latency metrics rejects/quarantines non-finite values **before** collecting:

```java
double seconds = observedSeconds;
if (!Double.isFinite(seconds) || seconds < 0.0) {
    throw new IllegalArgumentException(
            "Non-finite or negative duration");
}
```

In a best-effort telemetry dashboard, bad values may increment a separate data-quality counter; in time-based billing, invalid values cannot be silently dropped without an explicit contract.

## 11. `groupingBy`: Keeping the Right Grouping Key

A `Map<String,Long>` keyed by category alone is invalid if inputs mix USD and VND; include the unit in the key:

```java
record GroupKey(String currency, String category) {}

Map<GroupKey, LongSummaryStatistics> byGroup =
        accepted.stream().collect(Collectors.groupingBy(
                e -> new GroupKey(e.currency(), e.category()),
                Collectors.summarizingLong(Event::amountCents)));
```

Keys may also include `businessDay`, `windowStart/end`, `logicVersion`, or `referenceVersion` per contract. Never merge two currencies under the same category without FX conversion rules and rate versions.

### 11.1. Two-Level Grouping

```java
Map<String, Map<String, LongSummaryStatistics>> nested =
        accepted.stream().collect(Collectors.groupingBy(
                Event::currency,
                Collectors.groupingBy(
                        Event::category,
                        Collectors.summarizingLong(
                                Event::amountCents))));
```

This structure is handy when querying `currency → category`, though it allocates more Maps and increases group structure overhead. Choose between a composite record key and nested maps based on consumer access patterns rather than assuming one is universally optimal.

### 11.2. Map Order Is Not Business Order

Default `groupingBy(classifier,downstream)` makes no guarantee on Map iteration order. For deterministic display:

```java
Map<String, Long> ordered = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                TreeMap::new,
                Collectors.counting()));
```

`TreeMap` carries sorting/tree overhead. Another option is aggregating in a `HashMap` and sorting entries with a comparator at the output boundary. Never rely on hash iteration order to pick a "top category."

## 12. `partitioningBy` and Downstream Filtering

To count `SALE` vs. non-`SALE` events:

```java
Map<Boolean, Long> salePartition = accepted.stream()
        .collect(Collectors.partitioningBy(
                e -> "SALE".equals(e.kind()),
                Collectors.counting()));
```

This is a **boolean** split: the collector always creates both `true` and `false` keys per contract. For more than two kinds, use `groupingBy(Event::kind,counting())`.

### 12.1. Downstream `mapping`

```java
Map<String, List<Long>> amountsByCategory =
        accepted.stream().collect(Collectors.groupingBy(
                Event::category,
                Collectors.mapping(
                        Event::amountCents,
                        Collectors.toList())));
```

`mapping` extracts `amountCents` **within each group**. This materializes a `List<Long>` per category, adding boxing and O(N) memory. When only statistics are needed, `summingLong` or `summarizingLong` keeps far smaller state.

### 12.2. Downstream `filtering` vs. Pre-Grouping `filter`

```java
Map<String, Long> positives =
        accepted.stream().collect(Collectors.groupingBy(
                Event::category,
                Collectors.filtering(
                        e -> e.amountCents() > 0L,
                        Collectors.counting())));
```

Here a category whose only event is a negative correction still appears with `0` once the classifier creates the group. With `accepted.stream().filter(...).collect(groupingBy(...))`, that category is absent if zero records survive the filter.

The difference between a **zero group** and an **absent group** should be reflected explicitly in reports.

## 13. `teeing`: Merging Two Collectors into One Result

Java 12+ provides `Collectors.teeing` to feed each element into two downstream collectors and combine their two results:

```java
record CountAndTotal(long count, long totalCents) {}

CountAndTotal both = accepted.stream().collect(
        Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Event::amountCents),
                CountAndTotal::new));
```

`both.count()` is 6 and `both.totalCents()` is 4600 on Section 2's dataset.

### 13.1. When Is `teeing` Appropriate?

`teeing` shines when two collectors compute two independent aggregations that must be combined into one result. However, if you need `count,sum,min,max,avg` of **the same numeric field**, `summarizingLong` is usually simpler:

```java
LongSummaryStatistics stats = accepted.stream()
        .collect(Collectors.summarizingLong(
                Event::amountCents));
```

`teeing` does not magically share a single accumulator or avoid intermediate objects: each downstream collector maintains its own state, so measure carefully on hot paths with high volume.

### 13.2. `collectingAndThen` to Build an Immutable DTO

```java
record PublicStats(long count, long totalCents, double averageCents) {}

PublicStats published = accepted.stream().collect(
        Collectors.collectingAndThen(
                Collectors.summarizingLong(Event::amountCents),
                s -> new PublicStats(
                        s.getCount(),
                        s.getSum(),
                        s.getAverage())));
```

Unlike returning mutable `LongSummaryStatistics` directly, `PublicStats` is an immutable record. Still, constructing the record **is not committing or publishing**; it remains an in-RAM result object.

## 14. `COUNT(DISTINCT)` Is Not Equivalent to `counting()`

```java
long distinctCategories = accepted.stream()
        .map(Event::category)
        .distinct()
        .count();

Map<String, Long> eventsPerCategory = accepted.stream()
        .collect(Collectors.groupingBy(
                Event::category,
                Collectors.counting()));
```

`distinctCategories` equals 3, whereas the sum of `eventsPerCategory` equals 6. They measure different quantities.

### 14.1. Business-Key Distinctness Requires Retention

Counting distinct customers might look like:

```java
long customers = events.stream()
        .map(EventWithCustomer::customerId)
        .distinct()
        .count();
```

This is an **illustrative snippet** using an `EventWithCustomer` type not declared in the full demo; it demonstrates distinct counting by a business key. Exact distinctness keeps state scaling with unique keys. For unbounded streaming, define windows, retention, and a state backend rather than growing a global `HashSet` forever.

### 14.2. In Distributed Processing

If partition A sees customers `{C1,C2}` and partition B sees `{C2,C3}`, summing `distinctCount(A)+distinctCount(B) = 4`, whereas global distinct count is **3**. For exact counts, merge **ID sets** or partition consistently by key. Approximate sketches like HyperLogLog save RAM at the cost of bounded error; never substitute them when exact counts are contracted.

### 14.3. Committed Counts Differ from Attempt Counts

`Collectors.counting()` over in-RAM records **does not** prevent redeliveries after crashes. When writing events to a sink, use idempotency keys, checkpoints, transactions, and scoped source progress to ensure each valid event takes effect once.

## 15. Custom Collector: Overflow-Checked Statistics and Immutable Output

When built-in collectors fall short—for example, needing:

- `Math.addExact` to fail fast instead of silent overflow;
- Retaining `sum,count,min,max`;
- Representing the mean as a `BigDecimal` with a published rounding rule;
- Returning an immutable result instead of mutable `LongSummaryStatistics`;
- Distinguishing **no observations** from an average of `0`;

you can build a custom collector using `Collector.of(supplier, accumulator, combiner, finisher)`.

### 15.1. Four Components of a Collector

| Component | Conceptual Signature | Responsibility |
|---|---|---|
| **supplier** | `() -> A` | Create a fresh, initially empty accumulation state |
| **accumulator** | `(A,T) -> void` | Fold one input `T` into state `A` |
| **combiner** | `(A,A) -> A` | Merge two partial states; critical for parallel execution |
| **finisher** | `A -> R` | Produce final result `R`, such as an immutable record |

`A` is the accumulation state (usually mutable, owned by the collector). `T` is input. `R` is output. Having a mutable accumulator does **not** violate non-interference: the collector creates and manages its own accumulator without mutating source collections or external global state.

### 15.2. Mandatory Invariants When Merging

Suppose two partitions have:

```text
A = (nA, sumA, minA, maxA)
B = (nB, sumB, minB, maxB)
```

Combined result:

```text
n   = nA + nB
sum = sumA + sumB
min = min(minA, minB)  // For non-empty partitions.
max = max(maxA, maxB)
avg = sum / n          // Computed only when n > 0.
```

An empty partial is the **identity**: merging it with another partial must leave observable values unchanged. These rules underlie parallel collectors and map-side combiners.

**Never** merge `(averageA + averageB)/2` when `nA != nB`. And never initialize empty `min` or `max` to `0`: if all observations are positive, an empty partition's min is not `0`; if all are negative, an empty partition's max is not `0`.

### 15.3. Precision and Ordering

Mathematically, integer addition, `min`, and `max` are associative. Yet `long` is finite:

- Using `+` wraps silently on overflow.
- Using `Math.addExact` may detect overflow in one partial sum depending on addition order even if the final mathematical sum fits in `long`.
- If exact results are required **regardless of partitioning/merge order**, use `BigInteger` for `sum/count` and validate range at the output boundary.

Provided inputs and partial sums stay within bounds, a `Math.addExact` collector is accurate and catches overflows early.

### 15.4. Avoid Attaching `CONCURRENT` Arbitrarily

An accumulator holding unsynchronized `long count,sum,min,max` fields is **not** concurrent. Using `Collector.of(...)` without `CONCURRENT` lets the framework create separate partial accumulators and merge them with `combiner`, even on parallel Streams. Never add `Collector.Characteristics.CONCURRENT` just to "go faster"; that lets multiple threads update the same container simultaneously and causes data races unless the accumulator is thread-safe.

Likewise, `IDENTITY_FINISH` is valid only when the accumulator itself is the output type and the finisher can be skipped; when converting a mutable accumulator into an immutable record, **never** declare `IDENTITY_FINISH`.

## 16. Complete Java 17 Example: Counting, Summing, Averaging, Statistics, and Verification

Save the following self-contained program as `CollectorStatisticsDemo.java` and run with Java 17. No external dependencies are needed.

Flow:

1. Read eight records, including one heartbeat and one redelivery.
2. Filter control events per contract, normalize currency/category, and build immutable `Event`s.
3. Deduplicate by `eventId`; differing payloads for the same ID throw an error.
4. Apply `counting`, `summingLong`, `averagingLong`, and `summarizingLong` per category.
5. Apply a custom collector checking overflow, computing `BigDecimal` averages, and handling empty inputs.
6. Compare sequential and parallel results and verify the source remains unmutated.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.OptionalLong;
import java.util.TreeMap;
import java.util.LongSummaryStatistics;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class CollectorStatisticsDemo {
    record RawEvent(
            String eventId, String kind, String currency,
            String category, long amountCents
    ) {}

    record Event(
            String eventId, String kind, String currency,
            String category, long amountCents
    ) {}

    // Immutable output: empty must not be misread as min=MAX_VALUE.
    record ExactStats(
            long count,
            long sumCents,
            OptionalLong minCents,
            OptionalLong maxCents,
            Optional<BigDecimal> averageCents
    ) {}

    static String upperRequired(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }

    static boolean isBusinessEvent(RawEvent raw) {
        Objects.requireNonNull(raw, "raw event");
        String kind = upperRequired(raw.kind(), "kind");
        if ("HEARTBEAT".equals(kind)) {
            if (raw.amountCents() != 0L) {
                throw new IllegalArgumentException(
                        "HEARTBEAT must have zero amount");
            }
            return false;
        }
        return true;
    }

    static Event validateAndNormalize(RawEvent raw) {
        String id = upperRequired(raw.eventId(), "eventId");
        String kind = upperRequired(raw.kind(), "kind");
        if (!"SALE".equals(kind) && !"CORRECTION".equals(kind)) {
            throw new IllegalArgumentException(
                    "Unsupported event kind: " + kind);
        }

        String currency = upperRequired(
                raw.currency(), "currency");
        String category = upperRequired(
                raw.category(), "category");

        // Demo aggregates a single currency. Production can
        // group by (currency, category) or use versioned FX rates.
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException(
                    "Currency outside this demo: " + currency);
        }
        if ("SALE".equals(kind) && raw.amountCents() < 0L) {
            throw new IllegalArgumentException(
                    "SALE amount must not be negative");
        }
        return new Event(
                id, kind, currency, category, raw.amountCents());
    }

    // Accumulator belongs to one collector thread at update time.
    static final class CheckedAccumulator {
        private long count;
        private long sum;
        private long min;
        private long max;

        void accept(long cents) {
            // Compute in temporaries; do not mutate state on overflow.
            long nextCount = Math.addExact(count, 1L);
            long nextSum = Math.addExact(sum, cents);
            if (count == 0L) {
                min = cents;
                max = cents;
            } else {
                min = Math.min(min, cents);
                max = Math.max(max, cents);
            }
            count = nextCount;
            sum = nextSum;
        }

        CheckedAccumulator combine(CheckedAccumulator other) {
            if (other.count == 0L) {
                return this;
            }
            if (count == 0L) {
                count = other.count;
                sum = other.sum;
                min = other.min;
                max = other.max;
                return this;
            }
            long mergedCount = Math.addExact(count, other.count);
            long mergedSum = Math.addExact(sum, other.sum);
            long mergedMin = Math.min(min, other.min);
            long mergedMax = Math.max(max, other.max);

            count = mergedCount;
            sum = mergedSum;
            min = mergedMin;
            max = mergedMax;
            return this;
        }

        ExactStats finish() {
            if (count == 0L) {
                return new ExactStats(
                        0L, 0L,
                        OptionalLong.empty(),
                        OptionalLong.empty(),
                        Optional.empty());
            }
            BigDecimal average = BigDecimal.valueOf(sum).divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP);
            return new ExactStats(
                    count,
                    sum,
                    OptionalLong.of(min),
                    OptionalLong.of(max),
                    Optional.of(average));
        }
    }

    static Collector<Event, CheckedAccumulator, ExactStats>
            exactStatistics() {
        return Collector.of(
                CheckedAccumulator::new,
                (acc, event) -> acc.accept(event.amountCents()),
                CheckedAccumulator::combine,
                CheckedAccumulator::finish);
    }

    static Map<String, ExactStats> byCategory(
            java.util.stream.Stream<Event> events
    ) {
        return events.collect(Collectors.groupingBy(
                Event::category,
                TreeMap::new,
                exactStatistics()));
    }

    static void assertExpected(
            List<Event> unique,
            Map<String, ExactStats> stats
    ) {
        if (unique.size() != 6
                || stats.size() != 3) {
            throw new AssertionError("Unexpected unique/group count");
        }
        ExactStats phone = stats.get("PHONE");
        ExactStats book = stats.get("BOOK");
        ExactStats laptop = stats.get("LAPTOP");
        if (phone == null || phone.count() != 3
                || phone.sumCents() != 1400L
                || phone.minCents().orElseThrow() != -100L
                || phone.maxCents().orElseThrow() != 1200L
                || book == null || book.count() != 2
                || book.sumCents() != 700L
                || laptop == null || laptop.count() != 1
                || laptop.sumCents() != 2500L) {
            throw new AssertionError("Wrong grouped statistics");
        }
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
                new RawEvent("E-01", "SALE",
                        "usd", " Phone ", 1200L),
                new RawEvent("E-02", "SALE",
                        "USD", "BOOK", 500L),
                new RawEvent("H-01", "HEARTBEAT",
                        "-", "-", 0L),
                new RawEvent("E-03", "SALE",
                        "USD", "PHONE", 300L),
                new RawEvent("E-04", "SALE",
                        "USD", "LAPTOP", 2500L),
                new RawEvent("E-05", "CORRECTION",
                        "USD", "PHONE", -100L),
                new RawEvent("E-03", "SALE",
                        "USD", "phone", 300L),
                new RawEvent("E-06", "SALE",
                        "USD", "book", 200L)
        );

        // RawEvent and String are immutable; List.copyOf suffices to
        // verify the demo never mutates source structure or content.
        List<RawEvent> before = List.copyOf(source);

        List<Event> normalized = source.stream()
                .filter(CollectorStatisticsDemo::isBusinessEvent)
                .map(CollectorStatisticsDemo::validateAndNormalize)
                .toList();

        Map<String, Event> uniqueById = normalized.stream()
                .collect(Collectors.toMap(
                        Event::eventId,
                        Function.identity(),
                        (older, newer) -> {
                            if (!older.equals(newer)) {
                                throw new IllegalStateException(
                                        "Conflicting eventId: "
                                        + older.eventId());
                            }
                            return older;
                        },
                        LinkedHashMap::new));
        List<Event> unique = new ArrayList<>(uniqueById.values());

        Map<String, Long> counts = unique.stream()
                .collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.counting()));

        Map<String, Long> sums = unique.stream()
                .collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.summingLong(
                                Event::amountCents)));

        Map<String, Double> averages = unique.stream()
                .collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.averagingLong(
                                Event::amountCents)));

        Map<String, LongSummaryStatistics> builtin =
                unique.stream().collect(Collectors.groupingBy(
                        Event::category,
                        TreeMap::new,
                        Collectors.summarizingLong(
                                Event::amountCents)));

        Map<String, ExactStats> checked =
                byCategory(unique.stream());
        Map<String, ExactStats> parallel =
                byCategory(unique.parallelStream());

        ExactStats total = unique.stream()
                .collect(exactStatistics());
        ExactStats empty = java.util.stream.Stream.<Event>empty()
                .collect(exactStatistics());

        assertExpected(unique, checked);
        if (!source.equals(before)
                || source.size() != 8
                || normalized.size() != 7
                || unique.size() != 6
                || !counts.equals(Map.of(
                        "PHONE", 3L,
                        "BOOK", 2L,
                        "LAPTOP", 1L))
                || !sums.equals(Map.of(
                        "PHONE", 1400L,
                        "BOOK", 700L,
                        "LAPTOP", 2500L))
                || Math.abs(
                        averages.get("PHONE") - 1400.0 / 3.0)
                        > 1e-9
                || builtin.get("BOOK").getSum() != 700L
                || !checked.equals(parallel)
                || total.count() != 6L
                || total.sumCents() != 4600L
                || empty.count() != 0L
                || empty.averageCents().isPresent()) {
            throw new AssertionError(
                    "Collectors produced inconsistent results");
        }

        System.out.println("sourceUnchanged="
                + source.equals(before));
        System.out.println("readAttempts=" + source.size());
        System.out.println("businessAttempts="
                + normalized.size());
        System.out.println("uniqueEvents=" + unique.size());
        System.out.println("duplicateAttempts="
                + (normalized.size() - unique.size()));
        System.out.println("totalCount=" + total.count());
        System.out.println("totalSumCents=" + total.sumCents());
        System.out.println("totalAverageCents="
                + total.averageCents().orElseThrow()
                        .toPlainString());

        checked.forEach((category, s) ->
                System.out.println(category
                        + " count=" + s.count()
                        + " sum=" + s.sumCents()
                        + " min=" + s.minCents().orElseThrow()
                        + " max=" + s.maxCents().orElseThrow()
                        + " averageCents="
                        + s.averageCents().orElseThrow()
                                .toPlainString()));
        System.out.println("parallelMatches="
                + checked.equals(parallel));
        System.out.println("emptyAveragePresent="
                + empty.averageCents().isPresent());
    }
}
```

Expected output, sorted by `TreeMap` category order:

```text
sourceUnchanged=true
readAttempts=8
businessAttempts=7
uniqueEvents=6
duplicateAttempts=1
totalCount=6
totalSumCents=4600
totalAverageCents=766.67
BOOK count=2 sum=700 min=200 max=500 averageCents=350.00
LAPTOP count=1 sum=2500 min=2500 max=2500 averageCents=2500.00
PHONE count=3 sum=1400 min=-100 max=1200 averageCents=466.67
parallelMatches=true
emptyAveragePresent=false
```

### 16.1. Verified Invariants

- Source has **8 read attempts**; filtering out the heartbeat leaves 7 business attempts; deduplicating leaves 6 unique IDs.
- Replayed `E-03` with matching ID and normalized content does not increase totals.
- BOOK has 2 events totaling 700; LAPTOP 1 totaling 2500; PHONE 3 totaling 1400.
- Overall **single-currency USD** total is 4600; the `4600/6` average prints as `766.67` cents/event per the example's rounding.
- The custom collector returns an immutable result and matches between `stream` and `parallelStream` on small non-overflowing data.
- Collecting an empty Stream yields `count=0` and **absent** average instead of pretending the mean is 0.
- The input `List<RawEvent>` is never mutated.

### 16.2. Understanding `BigDecimal` in the Example

`Math.addExact` guards `long sum` inside each accumulator. When computing the average, `BigDecimal.valueOf(sum).divide(count,2,HALF_UP)` performs decimal division with rounding **after summation finishes**. To retain **exact fractional means**, store `(BigInteger sum, BigInteger count)` rather than losing precision through early rounding.

### 16.3. Important Limitations

1. The code demonstrates a finite batch inside one JVM; there is no broker, database transaction, checkpoint, sink, DLQ, or real publication.
2. `uniqueById` lives only in RAM; production requires durable deduplication covering the replay horizon.
3. All data uses USD so a global total is meaningful. Multi-currency data requires separate totals or versioned FX conversion.
4. `CORRECTION -100` is assumed to be an upstream-validated delta; production needs ID/revision tracking and original transaction reconciliation.
5. Although sum/count overflow is checked, a particular partial split can still overflow `long` even when the final mathematical sum fits. Use arbitrary-precision integers to avoid this.
6. `averageCents` is rounded to **2 decimal places in cents** purely for illustrative formatting.
7. `LongSummaryStatistics` and `Collectors.averagingLong` appear in the demo to compare standard APIs; they do not share the custom collector's overflow checks or empty semantics.
8. Never use an 8-record dataset to benchmark throughput, GC, or parallel speedups.
9. Parallel execution of this collector must not share `CheckedAccumulator` across threads arbitrarily; do not declare `CONCURRENT`.
10. The program omits `NaN` because amounts are `long`, omits variance/percentiles, and includes no time windows or external side effects.

## 17. When Are Variance, Standard Deviation, or Percentiles Needed?

Count, sum, min/max, and mean describe only **part** of a distribution. Two systems can share an average latency of 100 ms while one stays tightly around 90–110 ms and the other serves most requests fast with occasional 10-second spikes. Evaluating tail latency requires percentiles, histograms, or fuller distributions.

### 17.1. Variance and Standard Deviation

For observations `x_i` and mean `\bar{x}`:

\[
\mathrm{Variance}_{population}=
\frac{\sum_i (x_i-\bar{x})^2}{n}
\]

Common sample variance:

\[
\mathrm{Variance}_{sample}=
\frac{\sum_i (x_i-\bar{x})^2}{n-1},\qquad n>1
\]

They **differ in denominator**. For `n=0`, mean/variance are undefined statistically; for `n=1`, sample variance is undefined. Never silently return `0` for "no data" if consumers must distinguish them.

### 17.2. Welford's Algorithm and Merging State

To compute variance in streaming fashion without storing an entire `List<Double>`, use Welford's online algorithm tracking:

```text
n     : observation count
mean  : running mean
M2    : sum of squared deviations used for variance
```

Updating with one observation:

```text
n'     = n + 1
delta  = x - mean
mean'  = mean + delta / n'
delta2 = x - mean'
M2'    = M2 + delta * delta2
```

Merging two non-empty partials A and B:

```text
n = nA + nB
delta = meanB - meanA
mean = meanA + delta * nB / n
M2 = M2A + M2B + delta^2 * nA * nB / n
```

These are mathematical formulas (implement carefully with numeric types, overflow guards, and floating-point precision). They show that **variance also has mergeable state**, though distinct from `LongSummaryStatistics`. Avoid naive `sum(x*x) - sum(x)^2/n` when values are large and closely clustered, as catastrophic cancellation loses precision.

### 17.3. Percentiles, Medians, and Top-K

- **Exact median/quantiles** generally require order/distribution state, costing memory or external I/O on large datasets.
- **Histograms** count samples per bucket, suitable for many metrics while limiting percentile resolution to bucket width.
- **Sketches** such as t-digest or KLL give estimates with algorithm/config-dependent error bounds and need carefully designed merges.
- **Top-k** can use a bounded priority queue instead of sorting everything, provided comparators and tie-breakers are explicit.

Never label approximate outputs "exact." And cluster-wide percentiles **are not the average of worker p95s**.

## 18. Batch Processing: Per-Work-Unit Statistics and Correct Merging

A batch spans multiple files or source partitions:

```mermaid
flowchart LR
    A[Source unit 0] --> P0[Validate + dedup + partial stats]
    B[Source unit 1] --> P1[Validate + dedup + partial stats]
    C[Source unit 2] --> P2[Validate + dedup + partial stats]
    P0 --> M[Merge committed partial stats]
    P1 --> M
    P2 --> M
    M --> V[Reconcile count/sum/min/max]
    V --> O[Publish snapshot]
```

Each partial should carry metadata:

```text
unitId
sourceSnapshot/sourceFingerprint
logicVersion/referenceVersion
groupKey/currency
count, sum, min, max
attemptId/commitMarker
checksum/validationState
```

When a mapper retries, the system must **merge only one committed attempt per unit**. If a reducer adds a partial twice because the same file was recomputed, the `Collector` happily adds both and corrupts the business result.

### 18.1. Example Merging COUNT/SUM

```text
Unit A: (count=2, sum=500)
Unit B: (count=3, sum=900)
Unit C: (count=1, sum=-100)

Merge = (count=6, sum=1300)
Average = 1300/6
```

These numbers illustrate merging only, not Section 2's dataset. If one partial is in USD and another in VND, merging them directly is **invalid** unless converted under an explicit contract.

### 18.2. When Data Is Split Across Event IDs

If the same event ID can appear in multiple partitions/files, local deduplication **is insufficient** for accurate global counts. Partition by ID before deduplicating, use a shared ledger, or use an exact state merger. Never patch final `count` by subtracting an "estimated duplicate count" when exactness is required.

### 18.3. Resources and State Size

With `N` records and `K` group keys, partial `SUM/COUNT` keeps state around `O(K)` instead of a `List` of `N` records. Exact event-ID deduplication, however, can cost `O(distinctIds)`. With high cardinality or distributed jobs, enforce memory budgets, spill/partitioning, and retention policies rather than dropping needed state and emitting wrong results.

## 19. Streaming: Windowed Statistics, Watermarks, and Revisions

In streaming, `java.util.stream.Stream` does not provide watermarks, checkpoints, broker offsets, or keyed state. A streaming runtime typically tracks accumulators keyed by:

```text
(businessKey, currency, windowStart, windowEnd, logicVersion)
```

For one window:

```text
W = [10:00,10:05)
EARLY    revision=1, count=2, sum=300, avg=150
ON_TIME  revision=2, count=3, sum=450, avg=150
LATE     revision=3, count=4, sum=500, avg=125
FINAL    revision=4, count=4, sum=500, avg=125
```

These are **four revisions** of the same statistical window, not four separate groups to sum:

```text
Wrong: 300 + 450 + 500 + 500 = 1750
Right for final full-value UPSERT: sum=500, count=4, avg=125
```

### 19.1. Watermarks Do Not Deduplicate

An event replayed inside an open window increments `count` and `sum` a second time unless dedup state or idempotency stops it. Conversely, valid events arriving after `FINAL` follow side-output/quarantine/backfill policies rather than silently mutating a closed window's collector.

### 19.2. Allowed Lateness and Finality

If `FINAL` fires at `watermark >= windowEnd + allowedLateness`, the pipeline may emit `FINAL` only when watermarks across **all relevant partitions** advance properly. One lagging or wrongly marked idle partition can prematurely finalize results. Historical fixes must use explicit revisions, corrections, or backfills.

### 19.3. State Cleanup and Transactions

Do not evict `count,sum,dedup IDs` immediately upon `ON_TIME` firing if policy still permits late updates. And never treat a `"window emitted"` log line as proof of publication: align sink commits, transaction/changelog versions, and state/source progress.

### 19.4. Averaging Across Sliding Windows

One event can belong to multiple sliding windows. Each window's `count` counts events in **that window**, not globally unique events. Summing counts across overlapping windows counts shared events multiple times—**expected for window memberships**, though wrong if mistaken for a global distinct event count.

## 20. Parallel and Distributed Processing: A Valid Merge Alone Is Not Enough

`parallelStream()` splits data across multiple accumulator states:

```text
Task A -> (countA,sumA,minA,maxA)
Task B -> (countB,sumB,minB,maxB)
Task C -> (countC,sumC,minC,maxC)
Combiner -> result
```

Correctness requires:

1. **Supplier** allocates independent state for each partial accumulator.
2. **Accumulator** never mutates sources or global `HashMap`s.
3. **Combiner** merges two partials obeying identity and associativity.
4. **Finisher** wraps immutable outputs when publishing.
5. **Input** is already deduplicated at the required scope; collectors do not prevent replay.
6. **Each partial commits once** under the batch/distributed engine protocol.
7. **Currency, window, and logic version** are part of the grouping key.

### 20.1. `groupingByConcurrent` Does Not Make Arbitrary Downstreams Thread-Safe

Concurrent collectors carry specific contracts; never share a plain `HashMap<K,LongSummaryStatistics>` across workers calling `get(...).accept(...)` without proper ownership or synchronization. Rely on the framework's concurrent collector contract rather than building ad-hoc side-effecting pipelines.

### 20.2. Floating-Point Precision and Merge Order

`summingDouble`/`averagingDouble` depend on floating-point precision, especially when partials vary widely in magnitude. For approximate stats, test within an error budget. For money, use integer cents or `BigDecimal` without mixing currencies; when `long` may overflow, consider `BigInteger`.

### 20.3. Shuffle and Skew

When grouping across machines, records sharing a group key meet or combine appropriately. One hot group concentrates state on a single reducer, driving high p99 latency even when average cluster CPU is low. Metrics like `records/s`, `shuffle bytes`, `state bytes`, and `watermark lag` pinpoint bottlenecks; they **do not replace** post-commit COUNT/SUM reconciliation.

## 21. Observability, Backpressure, and Failures: Do Not Equate Metrics with Committed Results

| Operational Metric | What It Measures | What Cannot Be Inferred |
|---|---|---|
| `source_read_attempts_total` | Times records arrived from source | Unique business effects |
| `records_validated_total` | Records passing validation | That all committed |
| `dedup_duplicates_total` | Detected duplicate attempts | Zero final discrepancy |
| `groups_in_memory` | Current state cardinality | Correct business totals |
| `collector_latency_seconds` | Computation latency | That sink published |
| `sink_commit_failures_total` | Commit failure count | Which records were lost or duplicated |
| `queue_depth_records` | Waiting record count | Exact RAM bytes |
| `outstanding_payload_bytes` | In-flight bytes | Total retained heap |
| `checkpoint_age_seconds` | Age of state checkpoint | Whether external non-transactional outputs committed |
| `reconciliation_diff` | Source-vs-result gap | Specific root cause |

A dashboard metric showing `count=10000` is not necessarily the business event count if incremented before commit or on retries. Compute authoritative figures from **committed ledgers/results**, and use operational metrics to monitor trends, SLAs, retries, and backpressure.

### 21.1. Managing Allocations

`groupingBy(..., summarizingLong(...))` keeps one `LongSummaryStatistics` per group; if K group keys is huge, state grows significantly. `Collectors.mapping(...,toList())` also retains values for all N records. Pick algorithms fitting required outputs, profile heap/GC, and bound key counts/retention; never pre-size a group Map by raw record count when actual cardinality is much smaller.

### 21.2. Backpressure Is Not `ArrayList(initialCapacity)`

In streaming when arrival rate exceeds sink commit rate, pre-sizing Lists does not bound in-flight work. Use bounded queues, byte budgets, pause/poll controls, inflight limits, retry deadlines, and durable source replay. **Never ACK the source merely because an in-RAM `LongSummaryStatistics` was updated.**

### 21.3. When Collection Fails Mid-Way

If a mapper hits bad schema, `Math.addExact` overflow, or inconsistent reference joins, the pipeline must **STOP/QUARANTINE** per contract. Never write `catch(Exception) { return 0; }` to turn monetary errors into zero-dollar transactions. If partials are uncommitted, never mark `FINAL`; if a committed prefix exists, maintain accurate progress and retry idempotently.

## 22. Verifying COUNT/SUM/AVG/Stats

Before optimizing or enabling parallelism, establish ground truth from unique valid events. In Section 2's example:

| Group | Count | Sum | Min | Max | Expected Average |
|---|---:|---:|---:|---:|---:|
| BOOK | 2 | 700 | 200 | 500 | 350 |
| LAPTOP | 1 | 2,500 | 2,500 | 2,500 | 2,500 |
| PHONE | 3 | 1,400 | -100 | 1,200 | 466.666… |
| **All USD** | **6** | **4,600** | **-100** | **2,500** | **766.666…** |

### 22.1. Invariants to Assert

- `count >= 0`, and `count == 0` clearly indicates empty.
- For any non-empty group, `min <= max` and `min <= observation <= max` for every observation in the group.
- When input is complete, currency is uniform, and each event belongs to one group: `SUM(groupCount) == globalCount` and `SUM(groupSum) == globalSum` (guarded against overflow).
- Overall mean equals `globalSum/globalCount`, not the unweighted average of group averages.
- Input replays create no duplicate business effects.
- Same ID with conflicting payload is never silently deduplicated.
- Sequential and parallel collectors agree within agreed numeric/semantic rules.
- Immutable sources are never modified during collection.
- A `PROVISIONAL` result is never marked `FINAL` while required units remain uncommitted or quarantine exceeds policy.

### 22.2. Boundary Test Matrix

| Test Case | Assertion |
|---|---|
| Empty stream | `count=0`; summary sentinel min/max; custom average `Optional.empty` |
| Single element | `count=1`; `sum=min=max=value`; `avg=value` |
| All negative numbers | `max` stays negative; identity zero never masquerades as fake max |
| Single `0` value | Real observation present, distinct from empty set |
| Mixed positive/negative corrections | Count and sum follow correction contract |
| `Long.MAX_VALUE + 1` | Standard collector overflows; custom `addExact` throws |
| Integer product exceeding `int` | Cast/`multiplyExact` prior to summing |
| `NaN`/Infinity | Validated or handled per policy, never producing fake averages |
| Duplicate same ID/payload | Single contribution after dedup |
| Duplicate ID/differing payload | Conflict/STOP |
| One-to-many join | Output rows can exceed input events |
| Multiple currencies | Separate groups or versioned conversion |
| Two partitions sharing distinct keys | Never blindly sum local distinct counts |
| Partial sum/count across workers | Merge via `(sum,count,min,max)` |
| Mapper retry after shuffle | Only one committed attempt counted |
| Early/on-time/late/final windows | Newer full-value revision supersedes older |
| Very late event | Routed per allowed-lateness policy |
| Sink commit then lost ACK | Retry adds no extra effect |
| Parallel collector execution | No races on shared mutable state |
| Incomplete source | Never marked `FINAL` merely because `count=0` |

### 22.3. Overflow Test Example

```java
try {
    long sum = java.util.stream.LongStream.of(
            Long.MAX_VALUE, 1L)
            .reduce(0L, Math::addExact);
    throw new AssertionError("Expected overflow: " + sum);
} catch (ArithmeticException expected) {
    System.out.println("overflow detected");
}
```

This test confirms `long` cannot hold the range; it does not mean built-in collectors throw automatically. If sums mathematically require wider precision, switch to `BigInteger` with a matching output contract.

## 23. Common Design Mistakes

1. **Counting before deduplication and calling it unique events.** Retries inflate numbers.
2. **Counting after joins and calling it source transactions.** Join fanout inflates cardinality.
3. **Assuming `counting()` knows business eligibility.** It counts whatever reaches it.
4. **Confusing `Stream.count()` with `peek` execution counts.** The engine may skip traversing elements.
5. **Using `summingInt` when sums exceed `int`.** Silent overflow occurs.
6. **Assuming `summingLong` calls `Math.addExact`.** It is not overflow-checked.
7. **Multiplying two `int`s before casting to `long`.** Overflow already occurred before the cast.
8. **Summing USD and VND.** Unit error despite valid arithmetic.
9. **Using `double` for money without a precision policy.** Binary representation and rounding errors.
10. **Averaging group averages.** Wrong when group sizes/weights differ.
11. **Dividing by zero on empty groups.** `averagingLong` returns `0.0` even when business mean does not exist.
12. **Publishing `Long.MAX_VALUE` as min on empty sets.** Forgetting `LongSummaryStatistics` sentinels.
13. **Expecting `summarizingLong` to compute median/variance/p95.** It provides none of these.
14. **Returning mutable `LongSummaryStatistics` directly as `FINAL` data.** Callers can mutate it.
15. **Letting the classifier return `null`.** `groupingBy` rejects null classifier keys.
16. **Grouping by category while omitting currency/window/version.** Merges incompatible scopes.
17. **Forgetting the difference between pre-grouping `filter` and downstream `filtering`.** Loses zero-count groups.
18. **Materializing `List<Long>` per group when only sum/count is needed.** Wastes state/GC.
19. **Marking an unsafe custom mutable collector `CONCURRENT`.** Causes data races.
20. **Marking `IDENTITY_FINISH` when the finisher converts to an immutable record.** Breaks collector contract.
21. **Computing averages inside partials and merging averages.** Loses count weights.
22. **Summing per-partition distinct counts across overlapping keys.** Overcounts.
23. **Keeping unbounded in-RAM dedup `HashSet`s in streaming.** Missing TTL/checkpoint/memory budget.
24. **Emitting zero buckets when the source is disconnected.** Turns missing data into fake `0`s.
25. **Mutating a global `HashMap` in a parallel Stream.** Races and unpredictable output.
26. **Assuming associative addition prevents mapper retry duplicates.** Requires commit markers/idempotency.
27. **Summing all `UPSERT` revisions as revenue.** Multiplies window figures.
28. **Increasing throughput by removing validation/overflow checks.** Produces wrong numbers faster.
29. **Using operational `processed_total` metrics instead of committed ledgers.** Attempts differ from effects.
30. **Testing only 3 happy-path records.** Misses empty, overflow, conflict, skew, latency, and replay cases.

## 24. Practice Exercises

**Exercise 1 — Counting unit.** Using Section 2's 8-delivery dataset, explain why `source.count=8`, business attempts=7, and unique business events=6.

**Exercise 2 — `counting()`.** Write `groupingBy(category,counting())` after deduplication and give counts for `PHONE`, `BOOK`, and `LAPTOP`.

**Exercise 3 — `count()` and `peek`.** On a sized `List`, call `peek(log).count()`. Why can `log` invocations not serve as the count of business-processed elements?

**Exercise 4 — Distinct.** Contrast `distinct()` on event ID vs. `distinct()` on order ID when corrections/revisions exist. Pick the right key to avoid dropping valid events.

**Exercise 5 — Summing.** Write `summingLong(Event::amountCents)` and reconcile 4,600 cents, then write `mapToLong().reduce(0L,Math::addExact)`.

**Exercise 6 — `int` overflow.** A record has `int` fields `quantity` and `unitPriceCents` whose mathematical product exceeds `int`. Show why casting after multiplication is too late.

**Exercise 7 — Multiple currencies.** Add a record `EUR/PHONE +1,000` cents. Why is summing to `5,600` cents and calling it USD wrong? Design `GroupKey(currency,category)`.

**Exercise 8 — Averages.** Compute category means for `BOOK`, `PHONE`, `LAPTOP`, and the mean across all six events. Why does the unweighted average of the three category means differ from the global mean?

**Exercise 9 — Empty.** Run `averagingLong` and `summarizingLong` on an empty Stream. Inspect count, sum, average, min, and max, and propose how to represent `NO_DATA`.

**Exercise 10 — Precision.** Why is `averagingLong` returning `Double` insufficient for exact monetary averages? Write `BigDecimal.divide` with an approved rounding mode.

**Exercise 11 — Negative correction.** `PHONE` values are `+1200`, `+300`, `-100`. Is the negative min an error? Rename the statistic if the goal is "smallest original `SALE` amount."

**Exercise 12 — `summarizingLong`.** Write `groupingBy(category,summarizingLong(...))` and extract count, sum, min, max, and avg for `BOOK`.

**Exercise 13 — Immutable result.** Why should mutable `LongSummaryStatistics` not be published directly? Use `collectingAndThen` to wrap it in an immutable record.

**Exercise 14 — Downstream filtering.** Create a group containing only a negative correction. Compare pre-grouping `filter` with downstream `Collectors.filtering` inside `groupingBy`, explaining zero vs. absent.

**Exercise 15 — Tee.** Use `Collectors.teeing(counting(),summingLong(...),merger)` to produce `CountAndTotal`. When is `summarizingLong` simpler?

**Exercise 16 — Custom collector.** Explain the roles of `supplier`, `accumulator`, `combiner`, and `finisher` in `exactStatistics()`. Why must `CONCURRENT` not be added?

**Exercise 17 — Runnable code.** Run `CollectorStatisticsDemo` and verify `BOOK`, `LAPTOP`, `PHONE`, `totalAverageCents=766.67`, and `sourceUnchanged=true`.

**Exercise 18 — Replay.** Add three more copies of `E-03` with identical ID and payload. Should post-dedup collector stats change? What about read attempts?

**Exercise 19 — Conflict.** Change the redelivered `E-03`'s amount to `301`. Explain the deduplication exception and why silently picking first/last is forbidden.

**Exercise 20 — Parallelism.** Compare `byCategory(unique.stream())` with `byCategory(unique.parallelStream())`. Write a test verifying identical results without overflow and describe the partial-overflow caveat.

**Exercise 21 — BigInteger.** Construct inputs where partial `long` sums overflow even though the final sum fits in `long`. Design a `BigInteger` accumulator yielding results independent of merge order.

**Exercise 22 — Median/variance.** Why does `LongSummaryStatistics` omit variance and median? Explain Welford's state tuple and the difference between population and sample variance.

**Exercise 23 — Percentiles.** Two workers compute different local p95s. Why is the average of both p95s not the cluster-wide p95? Suggest histograms, sketches, or retaining exact values as needed.

**Exercise 24 — Batch.** A task writes partial count/sum, crashes before ACK, and retries producing a duplicate partial. What attempt IDs, manifests, or commit markers keep the final total right?

**Exercise 25 — Distributed distinct.** Partition A sees `{C1,C2}` and partition B sees `{C2,C3}`. Compute global distinct count and explain why adding local distinct counts fails.

**Exercise 26 — Window.** A window emits `EARLY sum=300`, `ON_TIME sum=450`, and `FINAL sum=500`. When downstream consumes full-value upserts, what is the current value?

**Exercise 27 — Late event.** A valid event arrives after the `FINAL` watermark. Can it simply be added onto the old result? Design a side-output/backfill revision per policy.

**Exercise 28 — Memory.** A job grouping by 2 million customer IDs creates 2 million statistics objects. Propose partitioning, retention, spill, or a state backend; distinguish per-group RAM from dedup-ID RAM.

**Exercise 29 — Quality gate.** 2% of records failed parsing and sit in quarantine. Can `FINAL` be published just because in-RAM aggregates finished? List metadata needed if `PROVISIONAL` is permitted.

**Exercise 30 — Comprehensive test.** Write tests covering empty, duplicate, conflict, negative correction, overflow, multi-currency, parallel, restart, and out-of-order inputs; assert per-group count/sum/min/max/avg invariants.

### Hint for Exercise 8

```text
PHONE  : count=3, sum=1400, average=466.666...
BOOK   : count=2, sum=700,  average=350
LAPTOP : count=1, sum=2500, average=2500

Global count=6, global sum=4600
Global average=4600/6=766.666... cents/event

Average of the three group averages:
(466.666...+350+2500)/3=1105.555...
=> Does not equal global average.
```

### Hint for Exercise 25

```text
Distinct(A) = 2
Distinct(B) = 2
SUM(partialDistinctCounts) = 4    // Wrong

UNION({C1,C2}, {C2,C3}) = {C1,C2,C3}
Distinct(global) = 3              // Right
```

## 25. Key Takeaways

**A Collector computes statistics over whatever dataset reaches it; it does not determine business validity by itself.** `counting` counts elements, `summingInt/Long/Double` sums according to numeric type, `averaging*` returns a `Double` mean, and `summarizing*` combines count/sum/min/max/average in one accumulator. Above all, define the **counting unit, grouping keys, currency, post-dedup event set, and correction policy** before trusting the numbers.

Multi-group averages must come from **summing sums and summing counts**; never sum or unweighted-average group means when group sizes differ. For empty inputs, never mistake sentinel min/max or `average=0.0` for "verified zero observations." For money, manage overflow, decimal precision, and rounding; for variance, quantiles, and distinct counts, use dedicated state and algorithms.

In **`DATA_PROCESSING`**, statistics also tie into **batch work units, streaming windows, keyed state, watermarks, retries, checkpoints, distributed execution, and publication**. A Collector with a valid combiner guarantees only how state merges within one pass; it **does not guarantee exactly-once effects** across crashes or multiple sinks. Maintain identities and versions, bound memory and backpressure, reconcile per-group count/sum/min/max/avg, and publish snapshots only after full source coverage, quality gates, and durable commits. **Trustworthy statistics come from the right dataset, the right merge, and the right commit boundary—not merely a concise `collect` call.**
