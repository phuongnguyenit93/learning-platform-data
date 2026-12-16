# counting, summing, averaging, and Summary Statistics

## 1. From Data Lists to Meaningful Numbers

In Java applications, data often arrives as a collection of records: invoice lines, orders, visits, sensor readings, or transactions. After filtering data, we want to answer questions such as:

- How many records are there?
- What is the total quantity or revenue?
- What is the average value?
- Can minimum, maximum, sum, average, and count be collected **in a single pass**?
- How do statistics break down by groups such as product category or payment status?

The Java Stream API provides built-in collectors for these operations: `Collectors.counting`, `summingInt`, `summingLong`, `summingDouble`, `averagingInt`, `averagingLong`, `averagingDouble`, `summarizingInt`, `summarizingLong`, and `summarizingDouble`.

A small example:

```java
import java.util.List;
import java.util.stream.Collectors;

record Sale(String category, int quantity, long amountVnd) {}

List<Sale> sales = List.of(
    new Sale("book", 2, 200_000),
    new Sale("pen", 3, 30_000),
    new Sale("book", 1, 120_000)
);

long rows = sales.stream()
    .collect(Collectors.counting());       // 3

long units = sales.stream()
    .collect(Collectors.summingLong(Sale::quantity)); // 6

double averageVnd = sales.stream()
    .collect(Collectors.averagingLong(Sale::amountVnd)); // 116666.666...
```

All three aggregations are expressed as **value collection operations** instead of writing a loop with counter or sum variables at the call site.

This lesson belongs to the **Collector** chapter in the **FUNCTIONAL_PROGRAMMING** module, supporting functional thinking: pure functions, immutable data, higher-order functions, composition, reasoning about side effects, Functor/Monad concepts, and trade-offs when applying functional style in Java. We use **Java 17** for examples, while explaining APIs introduced in Java 9 and Java 12.

**Overarching message:** Collectors help *describe aggregations* and can hide accumulation state inside Stream-managed structures, yet they do not automatically solve **invalid data, numeric overflow, currency precision, deep immutability, or I/O transactions**.

### Learning Objectives

After this lesson, you should be able to:

1. Choose the right counting, summing, averaging, and summarizing collector for the numeric domain.
2. Know the exact **result type** and **value for an empty Stream**.
3. Use `summarizingInt/Long/Double` and read `*SummaryStatistics` safely.
4. Compose these collectors inside `groupingBy`, `partitioningBy`, `mapping`, `filtering`, and `teeing`.
5. Distinguish element-level statistics from grouped statistics and business rules.
6. Recognize integer overflow, floating-point error, `NaN`, null values, and currency pitfalls.
7. Explain the roles of supplier, accumulator, combiner, and finisher during parallel execution.
8. Design complete, immutable, testable reports without relying on global state.

## 2. What Is a Collector: A Fold Capable of Merging Partial Results

A collector describes how to turn multiple input elements into **one aggregated result**. With `Stream<T>`, the typical syntax is:

```java
R result = stream.collect(collector);
```

Conceptually, a collector has four components:

| Component | Function |
| --- | --- |
| **Supplier** | Creates a new accumulator |
| **Accumulator** | Accepts an element and updates the accumulator |
| **Combiner** | Merges two accumulators, crucial for parallel streams |
| **Finisher** | Converts the accumulator into the public result |

In addition, a collector has a set of **characteristics** describing properties such as `CONCURRENT`, `UNORDERED`, or `IDENTITY_FINISH`. Never infer these characteristics from a collector's name without checking its contract.

```text
Stream Elements
          │
          ▼
     Supplier creates A
          │
          ▼
 Accumulator updates A   (may be internal mutable state)
          │
          ▼
Combiner merges A's       (when needed)
          │
          ▼
Finisher converts A → R
          │
          ▼
        Result R
```

In **functional design**, a mutable accumulator created privately and controlled during computation does not automatically turn the external API into a caller-state-mutating operation. However, when the collector's result itself is a mutable object, **ownership and usage contracts of the result** must still be defined.

### 2.1. `collect` Differs from `forEach` Mutating a Shared Variable

```java
// Approach with state living outside the pipeline:
final long[] count = {0};
sales.forEach(sale -> count[0]++);

// Approach describing the aggregation:
long countByCollector = sales.stream()
    .collect(Collectors.counting());
```

Both can count accurately in a single thread on a small list. Yet the `forEach` version mutates state outside the callback, easily breaking when switching to a parallel stream. Standard collectors let the Stream coordinate accumulation/combination under its own contract.

That **does not mean** every collector is safe if callers mutate the source concurrently or that every returned result is immutable. You must still ensure a stable input and appropriate result data types.

## 3. Overview Table of Standard Statistical Collectors

| Collector | Mapper | Result type | Empty Stream |
| --- | --- | --- | --- |
| `counting()` | Not needed | `Long` | `0L` |
| `summingInt(ToIntFunction<T>)` | `T → int` | `Integer` | `0` |
| `summingLong(ToLongFunction<T>)` | `T → long` | `Long` | `0L` |
| `summingDouble(ToDoubleFunction<T>)` | `T → double` | `Double` | `0.0` |
| `averagingInt(ToIntFunction<T>)` | `T → int` | `Double` | `0.0` |
| `averagingLong(ToLongFunction<T>)` | `T → long` | `Double` | `0.0` |
| `averagingDouble(ToDoubleFunction<T>)` | `T → double` | `Double` | `0.0` |
| `summarizingInt(ToIntFunction<T>)` | `T → int` | `IntSummaryStatistics` | count 0, sum 0, average 0.0 |
| `summarizingLong(ToLongFunction<T>)` | `T → long` | `LongSummaryStatistics` | count 0, sum 0L, average 0.0 |
| `summarizingDouble(ToDoubleFunction<T>)` | `T → double` | `DoubleSummaryStatistics` | count 0, sum 0.0, average 0.0 |

**Warning about min/max on empty sets:** `IntSummaryStatistics.getMin()` returns `Integer.MAX_VALUE` and `getMax()` returns `Integer.MIN_VALUE` when zero elements exist. Similarly for `Long`; `Double` typically returns `Double.POSITIVE_INFINITY` for min and `Double.NEGATIVE_INFINITY` for max. These are **initial sentinel values**, not meaningful extrema for empty data. Always check `getCount() > 0` before interpreting min/max.

### 3.1. `counting` Returns `Long`, Not `Integer`

```java
Long count = sales.stream()
    .collect(Collectors.counting());
```

Java can unbox to `long`:

```java
long count = sales.stream()
    .collect(Collectors.counting());
```

When placed inside `groupingBy`, each group maps to `Long`. Do not declare `Map<String,Integer>` for `groupingBy(..., counting())`.

### 3.2. `summingInt` and `summingLong` Differ in Numeric Range

```java
int totalInt = sales.stream()
    .collect(Collectors.summingInt(Sale::quantity));

long totalLong = sales.stream()
    .collect(Collectors.summingLong(Sale::quantity));
```

Use `summingLong` for larger counts if the sum might exceed `int`. However, **`long` is still finite**: the result can overflow past its limit and standard collectors do not guarantee throwing on overflow. For money or strict numeric domains, design an explicit policy.

## 4. `Collectors.counting()`: Counting Elements Flowing Through the Pipeline

Syntax:

```java
import java.util.stream.Collectors;

long count = sales.stream()
    .collect(Collectors.counting());
```

It counts **the number of elements the Stream delivers to the collector**, not distinct objects by identity, not unique transactions, and not the sum of a numeric field.

Example:

```java
long bookLines = sales.stream()
    .filter(line -> line.category().equals("book"))
    .collect(Collectors.counting());

// bookLines = 2.
```

After `filter`, the collector sees only rows passing the predicate. If business logic wants **unit count**, sum `quantity`; if it wants **unique orders**, define uniqueness by `orderId` and apply `distinct` or grouping.

### 4.1. `Stream.count()` Is Often Shorter When Only a Count Is Needed

```java
long first = sales.stream().count();

long second = sales.stream()
    .collect(Collectors.counting());
```

Both produce the same count on the same data snapshot, yet `Stream.count()` is a **dedicated counting terminal operation** and is usually cleaner when no downstream collector nesting is needed.

**When does `counting()` shine?** When used as a downstream of `groupingBy`, `partitioningBy`, or one branch of `teeing`:

```java
Map<String, Long> countsByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.counting()
    ));
```

### 4.2. How to Count Distinct Elements?

```java
List<String> statuses = List.of("paid", "paid", "pending");

long rows = statuses.stream()
    .collect(Collectors.counting()); // 3

long uniqueStatuses = statuses.stream()
    .distinct()
    .count(); // 2
```

`distinct` uses element equality, not a special counting feature of Collector. When counting unique `orderId`s, state **which ID is used and any normalization rules** before `distinct`.

### 4.3. Empty Source Returns 0

```java
long emptyCount = java.util.stream.Stream.<Sale>empty()
    .collect(Collectors.counting());

// 0L
```

A count of `0` by itself does not tell whether **the source legitimately had no records** or **a DB query failed**. Source errors belong to a separate handling layer and must not be masked by defaulting to a count of 0.

## 5. `summingInt`: Summing Fields of Type `int`

Type signature:

```java
static <T> Collector<T, ?, Integer> summingInt(
    java.util.function.ToIntFunction<? super T> mapper
)
```

This describes the signature; in use, `import java.util.stream.Collector;` and invoke via `Collectors.summingInt`.

Example:

```java
int totalUnits = sales.stream()
    .collect(Collectors.summingInt(Sale::quantity));

// 2 + 3 + 1 = 6.
```

The mapper can be a more complex lambda:

```java
record Task(String team, int estimatedHours, boolean done) {}

List<Task> tasks = List.of(
    new Task("alpha", 2, true),
    new Task("beta", 3, false),
    new Task("alpha", 5, true)
);

int finishedHours = tasks.stream()
    .filter(Task::done)
    .collect(Collectors.summingInt(Task::estimatedHours));

// 7.
```

`filter` defines **which elements are included**, while `summingInt` defines **which quantity is summed**. Separating the two makes rules easy to read.

### 5.1. Sum Over an Empty Stream Is 0

```java
int sum = List.<Task>of().stream()
    .collect(Collectors.summingInt(Task::estimatedHours));

// sum == 0
```

Algebraically, 0 is the **additive identity** in the chosen numeric domain. This explains why the sum of an empty set is 0, though it does not mean an empty business report should always display "0 work hours" instead of "no data".

### 5.2. `int` Overflow Does Not Automatically Become an Error

```java
int overflowed = List.of(
    Integer.MAX_VALUE,
    1
).stream().collect(Collectors.summingInt(n -> n));

// int result wraps around per Java rules; do not use as a safe sum.
```

This is a **representation-domain** issue, not a syntax issue. If sums can grow large, choose `summingLong` by widening the mapper to `long`, or use overflow-checked addition if even `long` bounds could be exceeded.

## 6. `summingLong`: Large Quantities, Integer-Unit Money, and Limits

```java
long quantityTotal = sales.stream()
    .collect(Collectors.summingLong(
        line -> (long) line.quantity()
    ));
```

`summingLong` returns `Long`, unboxed to `long` here. It fits integral quantities needing a wide range.

### 6.1. When Storing Money in Integer VND

In the example, `amountVnd` is already the line total:

```java
long revenueVnd = sales.stream()
    .collect(Collectors.summingLong(Sale::amountVnd));

// 200000 + 30000 + 120000 = 350000.
```

Using `long` for VND helps avoid binary floating-point error for whole-unit addition within the `long` range. Yet that **does not guarantee overflow freedom**; define the maximum values the application allows.

### 6.2. Watch Out for Multiplying Before Summing

Suppose records hold only **unit price and quantity**:

```java
record Line(int quantity, long unitPriceVnd) {}

long revenue = lines.stream()
    .collect(Collectors.summingLong(line ->
        (long) line.quantity() * line.unitPriceVnd()
    ));
```

Multiplication can overflow `long` before the value reaches the collector. To catch row-level overflow:

```java
long revenueCheckedLines = lines.stream()
    .collect(Collectors.summingLong(line ->
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceVnd()
        )
    ));
```

Still, **the sum itself can overflow `long`** inside `summingLong`. Check both steps when money requires strict exactness. We will build solutions with `Math.addExact` or `BigDecimal` in later sections.

### 6.3. Difference Between `summingLong` and `mapToLong(...).sum()`

```java
long usingCollector = sales.stream()
    .collect(Collectors.summingLong(Sale::amountVnd));

long usingPrimitive = sales.stream()
    .mapToLong(Sale::amountVnd)
    .sum();
```

Both return the `long` sum on the sample data. `mapToLong(...).sum()` is usually clearer when **only a sum is needed**, while `summingLong` is convenient when **nested downstream**. Avoid assuming one is always faster without benchmarking on real load.

## 7. `summingDouble`: Summing Floating-Point Numbers and Precision Limits

```java
record Measurement(String sensor, double value) {}

List<Measurement> measurements = List.of(
    new Measurement("S-1", 1.25),
    new Measurement("S-1", 2.50),
    new Measurement("S-2", 0.75)
);

double total = measurements.stream()
    .collect(Collectors.summingDouble(Measurement::value));

// For this data: 4.5.
```

`summingDouble` returns `Double`. It is necessary when the field being summed is `double`, such as measurements, ratios, or weights.

### 7.1. Floating-Point Addition Is Not Strictly Associative

In real arithmetic:

```text
(a + b) + c = a + (b + c)
```

Yet in `double`, rounding error can cause different groupings to yield different results:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0 (typical under IEEE 754)
```

When a collector merges partitions in a different order (especially in parallel), **the bit pattern of the floating-point sum can change**. `Collectors.summingDouble` may apply error compensation internally, yet it does not turn `double` addition into exact arithmetic.

### 7.2. Sorting by Magnitude Can Improve Accuracy, Though Not Always

When summing numbers of vastly different magnitudes, summation order affects precision. Javadoc notes that values sorted in ascending magnitude order often yield a more accurate sum. Even so:

- Sorting has a cost and may affect business ordering needs.
- `NaN` and infinities require their own policy.
- Sorting cannot make `double` exact for integers or replace decimals for money.

### 7.3. `NaN` and Infinities Must Be Validated

```java
List<Double> values = List.of(
    1.0,
    Double.NaN,
    2.0
);

double sum = values.stream()
    .collect(Collectors.summingDouble(x -> x));

// sum is NaN for this source.
```

A `NaN` value does not mean "no data" and must not silently be treated as zero. If the business domain forbids such values, check:

```java
static boolean finite(double x) {
    return Double.isFinite(x);
}
```

Then decide whether to return a validation error or filter them out per contract. Use `filter(Double::isFinite)` only when **dropping invalid records is permitted**; many applications must reject the whole batch or report exact errors.

## 8. `averagingInt`: Average of `int` Values

```java
double meanUnits = sales.stream()
    .collect(Collectors.averagingInt(Sale::quantity));

// (2 + 3 + 1) / 3 = 2.0
```

Even though the mapper returns `int`, the collector returns **`Double`**, because an average can be non-integral.

```java
double mean = List.of(1, 2).stream()
    .collect(Collectors.averagingInt(n -> n));

// 1.5
```

### 8.1. Empty Stream Returns `0.0`

```java
double emptyAverage = java.util.stream.Stream.<Integer>empty()
    .collect(Collectors.averagingInt(n -> n));

// 0.0
```

This value is **a collector contract**, not a mathematical claim that the mean of an empty set is 0. Mathematically, the mean is **undefined** with zero elements.

If the UI must distinguish "mean truly equals 0" from "no data", relying on `averagingInt` alone is not enough. Keep `count` too or use `summarizingInt`.

### 8.2. Average Is Per Record, Not Automatically Weighted

Suppose three lines have quantities `2, 3, 1`. `averagingInt(Sale::quantity)` computes **average units per line**, not average units per order if one order has multiple lines.

Similarly, a plain mean of unit prices is not the **quantity-weighted average unit price**. A weighted average needs total weight and total weighted value.

## 9. `averagingLong`: Average from a `long` Field

```java
double averageRevenuePerLine = sales.stream()
    .collect(Collectors.averagingLong(Sale::amountVnd));

// 350000.0 / 3 ≈ 116666.666666...
```

The mapper returns `long`; the result is `Double`. This is a statistic for display or rough analysis, **not automatically suitable as an accounting ledger amount**.

### 9.1. Averaging `long` Can Lose Precision

`double` cannot exactly represent every large `long` integer. Thus even when inputs are exact integer money in `long`, **returning a `Double` average** can introduce rounding.

When monetary calculations require accounting rules, use decimals and an explicit rounding mode:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal total = new BigDecimal("350000");
BigDecimal avg = total.divide(
    BigDecimal.valueOf(3),
    2,
    RoundingMode.HALF_UP
);

// avg = 116666.67 under a 2-decimal-place policy.
```

In this whole-VND example, showing two decimal places only **illustrates the division rule**; an application might round to whole dong or store an unrounded ratio under another policy.

## 10. `averagingDouble`: Floating-Point Mean and Metric Semantics

```java
double mean = measurements.stream()
    .collect(Collectors.averagingDouble(Measurement::value));

// (1.25 + 2.50 + 0.75) / 3 = 1.5
```

`averagingDouble` inherits `double` issues: summation order, rounding error, `NaN`, infinities, missing data, and large counts.

### 10.1. Do Not Confuse "No Result" with "Average 0"

```java
double meanEmpty = List.<Measurement>of().stream()
    .collect(Collectors.averagingDouble(Measurement::value));

// 0.0
```

If a sensor has no samples, `0.0` could be mistaken for a sensor measuring exactly zero. Pair count and average and return a type expressing `None`/`OptionalDouble` for the mean when count = 0.

### 10.2. Do Not Automatically Infer Time-Weighted Average

With sensors sampling at varying frequencies, the mean of readings is not the **time-weighted** mean if samples cover different intervals. Define weights and intervals to match business requirements.

## 11. `summarizingInt`: Count, Sum, Extrema, and Mean in One Collection

When a report needs multiple metrics from **the same mapper**, use `summarizingInt`:

```java
import java.util.IntSummaryStatistics;
import java.util.stream.Collectors;

IntSummaryStatistics statistics = sales.stream()
    .collect(Collectors.summarizingInt(Sale::quantity));

System.out.println(statistics.getCount());   // 3
System.out.println(statistics.getSum());     // 6
System.out.println(statistics.getMin());     // 1
System.out.println(statistics.getMax());     // 3
System.out.println(statistics.getAverage()); // 2.0
```

The `IntSummaryStatistics` object exposes:

| Method | Return type | Meaning |
| --- | --- | --- |
| `getCount()` | `long` | Number of collected values |
| `getSum()` | `long` | Sum of collected `int` values |
| `getMin()` | `int` | Minimum value if data exists |
| `getMax()` | `int` | Maximum value if data exists |
| `getAverage()` | `double` | Average, returning 0.0 when count = 0 |

**Important:** `IntSummaryStatistics.getSum()` is `long`, not `int`. This avoids sum overflow for appropriate element counts and values, though the sum can still overflow `long` if large enough.

### 11.1. Why Use a Single `summarizingInt`?

Compared to running `counting`, `summingInt`, `minBy`, `maxBy`, and `averagingInt` separately across five Streams, one summarizing collector gathers all required metrics **in a single pass consuming the pipeline**.

This is especially helpful when data can only be read once or earlier filter/map steps are costly. Still, if only a sum is needed, `summingInt` or `mapToInt(...).sum()` is simpler.

### 11.2. `IntSummaryStatistics` Is a Mutable Object

`IntSummaryStatistics` has `accept(int)` and `combine(IntSummaryStatistics)` methods. It is **not an immutable record**:

```java
IntSummaryStatistics statistics = new IntSummaryStatistics();

statistics.accept(3);
statistics.accept(7);

// Now count = 2, sum = 10.
```

If an API returns `statistics` directly where callers expect immutable data, a caller could invoke `accept` and mutate the report. When stable data is required, **copy metrics into a fresh snapshot record** before returning.

## 12. `summarizingLong`: Summarizing `long` Fields

```java
import java.util.LongSummaryStatistics;

LongSummaryStatistics summary = sales.stream()
    .collect(Collectors.summarizingLong(Sale::amountVnd));

System.out.println(summary.getCount());   // 3
System.out.println(summary.getSum());     // 350000
System.out.println(summary.getMin());     // 30000
System.out.println(summary.getMax());     // 200000
System.out.println(summary.getAverage()); // ≈ 116666.666...
```

`LongSummaryStatistics.getSum()` returns `long`; if the sum exceeds `long` bounds, do not assume the collector throws automatically. `getAverage()` returns `double`, carrying representation error for large sums/counts.

### 12.1. When to Use `summarizingLong`?

- Durations measured in millis/nanos within a safe long range.
- Visit counts, byte counts, large integer counts.
- Money **only when** the application enforces value bounds and overflow policies.
- Reports simultaneously needing count/sum/min/max/average on the same field.

If an **exact VND total beyond `long`** is needed, consider `BigInteger` or `BigDecimal` with an explicit rounding/conversion strategy.

## 13. `summarizingDouble`: Summarizing Floating-Point Values

```java
import java.util.DoubleSummaryStatistics;

DoubleSummaryStatistics summary = measurements.stream()
    .collect(Collectors.summarizingDouble(Measurement::value));

System.out.println(summary.getCount());   // 3
System.out.println(summary.getSum());     // 4.5
System.out.println(summary.getMin());     // 0.75
System.out.println(summary.getMax());     // 2.5
System.out.println(summary.getAverage()); // 1.5
```

`DoubleSummaryStatistics` also provides `accept(double)` and `combine(DoubleSummaryStatistics)`, so it too is a **mutable** accumulator.

### 13.1. `NaN` Affects Summary Statistics

If given a `Double.NaN`, min/max/sum/average can become `NaN` per double handling contracts. Do not treat a `NaN` statistic as "no data"; `count` may still be greater than zero.

### 13.2. Precision of `getAverage()`

The average is computed using floating-point arithmetic and can incur rounding. Do not compare arbitrary real-data results with `==`; for floating-point tests, define an **acceptable tolerance in measurement units**, except in exact power-of-two cases.

### 13.3. Meaningful Min/Max Cannot Be Inferred When Count = 0

An empty `DoubleSummaryStatistics` holds infinity sentinel values to support merging. Prefer a wrapper with a `count` field and `OptionalDouble` for extrema when reporting to UI or APIs.

## 14. An Immutable Statistics Record at the Application Boundary

If you do not want to return mutable `IntSummaryStatistics` externally, convert it into a snapshot record:

```java
import java.util.IntSummaryStatistics;
import java.util.OptionalInt;

record UnitStatistics(
    long count,
    long sum,
    double average,
    OptionalInt minimum,
    OptionalInt maximum
) {
    UnitStatistics {
        if (count < 0) {
            throw new IllegalArgumentException("negative count");
        }
    }
}

static UnitStatistics freeze(IntSummaryStatistics stats) {
    long count = stats.getCount();

    return new UnitStatistics(
        count,
        stats.getSum(),
        stats.getAverage(),
        count == 0
            ? OptionalInt.empty()
            : OptionalInt.of(stats.getMin()),
        count == 0
            ? OptionalInt.empty()
            : OptionalInt.of(stats.getMax())
    );
}
```

Usage:

```java
UnitStatistics report = sales.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.summarizingInt(Sale::quantity),
        StreamReport::freeze
    ));
```

Here `StreamReport` is the class containing the static `freeze` method. If writing inside the same class, you can write `stats -> freeze(stats)` instead.

**Advantage:** the resulting data is a record holding only primitives and `OptionalInt` (immutable), never leaking the mutable accumulator. Min/max fields can be **empty** instead of exposing sentinel values when zero records exist.

### 14.1. What Does `collectingAndThen` Do?

`Collectors.collectingAndThen(downstream, finisher)` takes the result of another collector and applies a final transformation:

```text
Stream<Sale>
    │ summarizingInt(Sale::quantity)
    ▼
IntSummaryStatistics (mutable accumulator/result)
    │ freeze
    ▼
UnitStatistics (snapshot)
```

The finisher must not expose mutable references if the API contract promises immutability.

### 14.2. Other Constraints Still Apply

A record does not automatically verify that `count`, `sum`, `average`, and `min`/`max` are **consistent** if someone calls the constructor with mismatched values. In the example, `freeze` extracts fields from a consistent statistics object; a public API may need a private factory or constructor validating additional invariants.

## 15. `IntStream.summaryStatistics()` and `Collectors.summarizingInt()`

Java primitive streams provide direct statistics methods:

```java
IntSummaryStatistics first = sales.stream()
    .mapToInt(Sale::quantity)
    .summaryStatistics();

IntSummaryStatistics second = sales.stream()
    .collect(Collectors.summarizingInt(Sale::quantity));
```

Both produce the same metrics on the sample dataset. Choose by context:

- Already have an `IntStream`: `summaryStatistics()` is direct.
- Using `Stream<T>` with a mapper from `T`: `Collectors.summarizingInt` is convenient.
- Nesting inside `groupingBy` or `teeing`: `Collectors.summarizingInt` composes cleanly as a downstream.

Similarly:

```java
LongSummaryStatistics longStats = sales.stream()
    .mapToLong(Sale::amountVnd)
    .summaryStatistics();

DoubleSummaryStatistics doubleStats = measurements.stream()
    .mapToDouble(Measurement::value)
    .summaryStatistics();
```

No need to force every simple sum into a generic Collector if a primitive API expresses it directly.

## 16. `groupingBy` + `counting`: Counting Records by Key

`Collectors.groupingBy(classifier, downstream)` groups data by a classifier function and applies a dedicated collector to each group.

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> linesByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.counting()
    ));

// "book" -> 2L, "pen" -> 1L.
```

`Sale::category` is the **classifier**; `Collectors.counting()` is the **downstream collector**.

### 16.1. Results Are Not Ordered by Default

Default `groupingBy` returns a Map without **promising an implementation class or iteration order**. If the result is used to export a report ordered by category, specify an ordering mechanism:

```java
Map<String, Long> sortedCategoryCounts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        java.util.TreeMap::new,
        Collectors.counting()
    ));
```

`TreeMap` sorts by natural ordering for `String`. If first-seen order is desired, `LinkedHashMap::new` can be used in the three-argument overload:

```java
Map<String, Long> insertionOrderCounts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        java.util.LinkedHashMap::new,
        Collectors.counting()
    ));
```

**Note on parallel:** Do not extrapolate full ordering guarantees or group-merge performance from one observed iteration printout. When ordering is a business contract, specify it explicitly and test it.

### 16.2. Classifier Returning `null` Is Not Treated as a Valid Group Automatically

In standard Java Stream implementations, `groupingBy` rejects a classifier returning `null` and can throw `NullPointerException`. If a missing category is valid in the domain, normalize beforehand to a named value (e.g., `"UNKNOWN"`) or use a non-null domain type; do not assume the resulting Map will contain a null group.

## 17. `groupingBy` + `summingLong`: Sum by Category

```java
Map<String, Long> revenueByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountVnd)
    ));

// "book" -> 320000L
// "pen"  -> 30000L
```

When naming variables, avoid confusion:

- `counting()`: number of **lines** in the category.
- `summingInt(Sale::quantity)`: number of **product units**.
- `summingLong(Sale::amountVnd)`: **total monetary amount**.

A report may need all three, yet each should have a distinct name proving which business question it answers.

### 17.1. Filtering Before Grouping

```java
Map<String, Long> largeRevenueByCategory = sales.stream()
    .filter(sale -> sale.amountVnd() >= 100_000)
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountVnd)
    ));
```

Categories with zero rows passing the filter **do not appear** in the resulting Map. If the UI must also show groups with a 0 total, see downstream `Collectors.filtering` or join with a reference category list.

## 18. `groupingBy` + `averagingInt`: Average per Group

```java
Map<String, Double> averageUnitsByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.averagingInt(Sale::quantity)
    ));

// "book" -> 1.5
// "pen"  -> 3.0
```

Each value is **average quantity per line** in that category. Do not equate this with "average quantity per order", since an order can have multiple lines.

### 18.1. Every Present Group Has at Least One Element Under Direct Grouping

With `groupingBy(classifier, averagingInt(...))` without downstream filtering, each key exists because at least one element was classified into it. There are no empty groups in the resulting Map of a normal pipeline.

Yet when using **`Collectors.filtering` downstream**, a key can exist with a collector receiving **zero elements**, in which case the average returns `0.0`. This matters when interpreting reports.

## 19. `groupingBy` + `summarizingLong`: All Five Metrics per Group

```java
Map<String, LongSummaryStatistics> statsByCategory =
    sales.stream()
        .collect(Collectors.groupingBy(
            Sale::category,
            Collectors.summarizingLong(Sale::amountVnd)
        ));

LongSummaryStatistics bookStats = statsByCategory.get("book");

System.out.println(bookStats.getCount());   // 2
System.out.println(bookStats.getSum());     // 320000
System.out.println(bookStats.getMin());     // 120000
System.out.println(bookStats.getMax());     // 200000
System.out.println(bookStats.getAverage()); // 160000.0
```

This is a concise way to build grouped summary reports. However, `LongSummaryStatistics` can be mutated via `accept`/`combine`; if the Map is returned across an API requiring immutability, convert to a snapshot record:

```java
record RevenueStats(
    long count,
    long sumVnd,
    long minVnd,
    long maxVnd,
    double averageVnd
) {}

Map<String, RevenueStats> snapshotByCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.collectingAndThen(
            Collectors.summarizingLong(Sale::amountVnd),
            s -> new RevenueStats(
                s.getCount(),
                s.getSum(),
                s.getMin(),
                s.getMax(),
                s.getAverage()
            )
        )
    ));
```

In this example, every group comes directly from rows with a category so count > 0. If switched to a group using downstream filtering, **min/max when count=0** must be represented with Optional rather than sentinel values.

## 20. `partitioningBy` + Statistical Collector: Exactly Two Boolean Branches

`Collectors.partitioningBy(predicate, downstream)` splits the source into two groups by the boolean result of the predicate.

```java
record Ticket(String id, boolean resolved, int hours) {}

List<Ticket> tickets = List.of(
    new Ticket("T-1", true, 2),
    new Ticket("T-2", false, 5),
    new Ticket("T-3", true, 3)
);

Map<Boolean, Long> counts = tickets.stream()
    .collect(Collectors.partitioningBy(
        Ticket::resolved,
        Collectors.counting()
    ));

// true -> 2L; false -> 1L.
```

Unlike `groupingBy`, `partitioningBy` provides both boolean keys in the result per collector contract, even when one branch is empty.

```java
Map<Boolean, Double> averages = tickets.stream()
    .collect(Collectors.partitioningBy(
        Ticket::resolved,
        Collectors.averagingInt(Ticket::hours)
    ));
```

If the false branch is empty, its average is `0.0`. When building UI, inspect count alongside average to tell zero average apart from no tickets.

### 20.1. `partitioningBy` Fits Two Mutually Exclusive Classes

For instance resolved/unresolved, valid/invalid, paid/unpaid. When there are three or more business states, using an enum and `groupingBy` is usually much more natural.

## 21. `mapping`: Transforming Elements Before Feeding Downstream

`Collectors.mapping(mapper, downstream)` changes the data type received by the inner collector:

```java
Map<String, Long> quantityByCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.mapping(
            Sale::quantity,
            Collectors.summingLong(Integer::longValue)
        )
    ));
```

Here:

1. `groupingBy` chooses the group by category.
2. `mapping` turns `Sale` into `Integer` quantity.
3. `summingLong` converts `Integer` to long and sums.

This case has a shorter version:

```java
Map<String, Long> simpler = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::quantity)
    ));
```

Both produce total quantity per group. **There is no need to add `mapping` when the downstream already accepts a mapper**. `mapping` is more useful with downstreams such as `toSet`, `toList`, or aggregations expecting a different input type.

### 21.1. A Genuinely Clear Case for `mapping`

```java
Map<String, java.util.Set<Integer>> quantitiesByCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.mapping(
            Sale::quantity,
            Collectors.toSet()
        )
    ));
```

Here each group holds **distinct** quantities, unlike total quantity. Do not confuse `toSet` with `counting`: it deduplicates by element equality.

## 22. Downstream `filtering`: Keeping Groups While Dropping Elements from Statistics

Java 9 added `Collectors.filtering`. This differs from using `stream.filter(...)` **before** grouping.

```java
record Payment(
    String category,
    boolean paid,
    long amountVnd
) {}

List<Payment> payments = List.of(
    new Payment("book", false, 100_000),
    new Payment("book", false, 200_000),
    new Payment("pen", true, 30_000)
);
```

### 22.1. Filtering Before `groupingBy`

```java
Map<String, Long> paidOnly = payments.stream()
    .filter(Payment::paid)
    .collect(Collectors.groupingBy(
        Payment::category,
        Collectors.summingLong(Payment::amountVnd)
    ));

// Only "pen" -> 30000.
// "book" does not exist in the Map.
```

### 22.2. Filtering in Downstream

```java
Map<String, Long> paidWithinEveryCategory =
    payments.stream().collect(Collectors.groupingBy(
        Payment::category,
        Collectors.filtering(
            Payment::paid,
            Collectors.summingLong(Payment::amountVnd)
        )
    ));

// "book" -> 0L
// "pen"  -> 30000L
```

Both approaches are valid under their respective contracts:

- Filtering **before grouping**: completely excludes groups with no matching elements.
- Filtering **after classifier** via downstream `filtering`: the group can still appear, with the downstream processing zero elements and returning its identity value, such as `0L`.

### 22.3. Averaging After Downstream Filtering

```java
Map<String, Double> paidAverage =
    payments.stream().collect(Collectors.groupingBy(
        Payment::category,
        Collectors.filtering(
            Payment::paid,
            Collectors.averagingLong(Payment::amountVnd)
        )
    ));

// "book" -> 0.0 even with zero paid transactions.
// "pen"  -> 30000.0
```

If this feeds a report, pair it with a paid count to distinguish **no data** from **average equals 0**. One clean way is using `teeing`.

## 23. `teeing` (Java 12+): Combining Two Collectors into One Result

`Collectors.teeing(downstream1, downstream2, merger)` passes **the same elements** to two child collectors, then merges both results with a merger function.

```text
                         Stream<T>
                             │
              ┌──────────────┴─────────────┐
              ▼                            ▼
       downstream 1                 downstream 2
       counting()                 summingLong(...)
              │                            │
              ▼                            ▼
             Long                         Long
              └──────────────┬─────────────┘
                             ▼
                       merger(a,b)
                             │
                             ▼
                        Report
```

Example:

```java
record CountAndRevenue(
    long lineCount,
    long totalVnd
) {}

CountAndRevenue report = sales.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        CountAndRevenue::new
    ));

// CountAndRevenue[lineCount=3, totalVnd=350000]
```

Both downstreams receive the same `Sale` elements. `CountAndRevenue::new` is the merger taking `Long` count and `Long` total, unboxed into the record's `long` fields.

### 23.1. `teeing` Expresses Dataset Consistency

Calling `counting()` and `summingLong()` separately on two rebuilt pipelines risks accidentally using mismatched filters. `teeing` makes explicit that **the exact same element set** participates in both count and sum.

### 23.2. Pairing Count with Average to Detect Empty Data

```java
import java.util.OptionalDouble;

record AverageReport(
    long count,
    OptionalDouble average
) {}

AverageReport averageReport = measurements.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.averagingDouble(Measurement::value),
        (count, mean) -> new AverageReport(
            count,
            count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(mean)
        )
    ));
```

When count = 0, `average` is `OptionalDouble.empty()` rather than a misleading `0`. Note: if data contains `NaN`, count can be > 0 while average is `NaN`; handle per data policy.

### 23.3. When Is `teeing` Unnecessary?

If you want count/sum/min/max/average of **a single mapper**, `summarizingInt/Long/Double` is simpler and usually more appropriate than nesting multiple `teeing` layers.

## 24. Nested Downstream Collectors: Do Not Sacrifice Readability

You can combine `groupingBy` with `teeing`:

```java
Map<String, CountAndRevenue> byCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Sale::amountVnd),
            CountAndRevenue::new
        )
    ));
```

This abstraction is fairly clear: each category yields line count and revenue. If seven metrics were needed, multiple nested `teeing` layers would become hard to debug.

**Design rule:** When nested collectors hurt readability, extract a named helper with a clear contract, or use a dedicated custom Collector/accumulator instead of building an expression dozens of parentheses deep.

Helper example:

```java
static java.util.stream.Collector<
    Sale, ?, CountAndRevenue
> countAndSumRevenue() {
    return Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountVnd),
        CountAndRevenue::new
    );
}
```

At the call site, **invoke the collector-creating method** to pass a `Collector` value into `groupingBy`:

```java
Map<String, CountAndRevenue> byCategory =
    sales.stream().collect(Collectors.groupingBy(
        Sale::category,
        Reports.countAndSumRevenue()
    ));
```

Remember: `groupingBy` takes **a Collector value**, not a method reference to a factory returning a Collector. Hence `Reports.countAndSumRevenue()` is valid, whereas `Reports::countAndSumRevenue` does not match `groupingBy`'s downstream parameter.

## 25. Synthesis Problem: Sales Report by Category

Let's design a pipeline returning:

- Line count.
- Total quantity.
- Total revenue in integer VND.
- Grouped by category.
- Without mutating input data.
- Without silently losing accuracy when arithmetic exceeds limits.

Input:

```java
record SaleLine(
    String orderId,
    String category,
    int quantity,
    long unitPriceVnd
) {}

List<SaleLine> lines = List.of(
    new SaleLine("O-01", "book", 2, 100_000),
    new SaleLine("O-02", "pen", 3, 10_000),
    new SaleLine("O-03", "book", 1, 120_000)
);
```

Assume data is validated prior to calculation:

- `orderId` and `category` are non-null, non-blank.
- `quantity` is a positive integer.
- `unitPriceVnd` is non-negative.
- All data is a stable snapshot, with no other thread mutating it mid-flight.

### 25.1. Initial Version Using Built-in Collectors

```java
Map<String, Long> countByCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.counting()
    ));

Map<String, Long> unitsByCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.summingLong(SaleLine::quantity)
    ));

Map<String, Long> revenueByCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.summingLong(line ->
            Math.multiplyExact(
                line.unitPriceVnd(),
                (long) line.quantity()
            )
        )
    ));
```

Result:

| Category | Lines | Units | Revenue VND |
| --- | ---: | ---: | ---: |
| book | 2 | 3 | 320000 |
| pen | 1 | 3 | 30000 |

Simple to write, yet it takes **three passes** and `long` summing can still overflow. If data is large and all three metrics belong to the same business decision, you can use a record and a single reduction.

### 25.2. Named Result Record

```java
record CategoryMetrics(
    long lineCount,
    long units,
    long revenueVnd
) {}
```

The record holds three primitive `long`s, is easy to compare by value equality, and has no nested mutable references. However, this constructor does not validate non-negativity on its own; maintain invariants at creation/validation or add a compact constructor contract.

### 25.3. Pure Functions Transforming/Merging Metrics with Overflow Checks

```java
static CategoryMetrics metricsOf(SaleLine line) {
    return new CategoryMetrics(
        1,
        line.quantity(),
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceVnd()
        )
    );
}

static CategoryMetrics combineMetrics(
    CategoryMetrics left,
    CategoryMetrics right
) {
    return new CategoryMetrics(
        Math.addExact(left.lineCount(), right.lineCount()),
        Math.addExact(left.units(), right.units()),
        Math.addExact(left.revenueVnd(), right.revenueVnd())
    );
}
```

Both functions leave inputs unchanged, return a new record, and express a policy to **fail with `ArithmeticException` on overflow**. If overflow is a routine business case, the application layer should use a structured error type or `BigInteger`/`BigDecimal` to avoid overflow within the defined domain.

### 25.4. Using `reducing` with a Named Merge Function

```java
static java.util.stream.Collector<
    SaleLine, ?, CategoryMetrics
> categoryMetricsCollector() {
    return Collectors.reducing(
        new CategoryMetrics(0, 0, 0),
        Reports::metricsOf,
        Reports::combineMetrics
    );
}

Map<String, CategoryMetrics> report =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Reports.categoryMetricsCollector()
    ));
```

Here `Reports` is a class holding the illustrative static methods. `Collectors.reducing(identity, mapper, op)` uses:

1. `identity` as empty metrics.
2. `mapper` converting each `SaleLine` into single-line `CategoryMetrics`.
3. `op` merging two metrics with overflow checks.

Overall invariants on sample data:

```text
book:
  lineCount  = 2
  units      = 3
  revenueVnd = 320000

pen:
  lineCount  = 1
  units      = 3
  revenueVnd = 30000
```

Because records are immutable and merging never mutates arguments, there is no need to share an external `HashMap` outside the Stream. Still, **`Math.addExact` can throw an exception**, and an aborted overflow is not a successful report; an error contract is required.

### 25.5. Note When Using `reducing` and Parallelism

For a merge to behave properly in a parallel stream, it must have an **identity element** and **associativity** within the valid data domain. Mathematical integer addition is associative, yet with `Math.addExact`, if intermediate results pass through overflow under a certain grouping, execution can throw. With **non-negative** revenue/quantities whose final sum fits in `long`, every partial sum also fits within the final sum, avoiding intermediate overflow; with large canceling positive and negative values, grouping order can affect whether intermediate overflow throws.

If exact totals with large positive/negative offsets or sums exceeding `long` are required, use `BigInteger`/`BigDecimal` rather than relying on `Math.addExact` in an order-uncontrolled parallel reduction.

## 26. Writing a Custom Collector When Many Metrics Need an Efficient Accumulator

When many statistics fields do not read cleanly with `summarizing`/`teeing`, a custom collector can be created. Make sure accumulator and combiner contracts are well understood.

The example below uses a mutable accumulator **strictly internal to the collector**, then converts to a result record:

```java
import java.util.stream.Collector;

final class MetricsAccumulator {
    private long lineCount;
    private long units;
    private long revenueVnd;

    void accept(SaleLine line) {
        long lineRevenue = Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceVnd()
        );

        lineCount = Math.addExact(lineCount, 1L);
        units = Math.addExact(units, (long) line.quantity());
        revenueVnd = Math.addExact(revenueVnd, lineRevenue);
    }

    MetricsAccumulator merge(MetricsAccumulator other) {
        lineCount = Math.addExact(lineCount, other.lineCount);
        units = Math.addExact(units, other.units);
        revenueVnd = Math.addExact(
            revenueVnd,
            other.revenueVnd
        );

        return this;
    }

    CategoryMetrics finish() {
        return new CategoryMetrics(
            lineCount,
            units,
            revenueVnd
        );
    }
}

static Collector<
    SaleLine, MetricsAccumulator, CategoryMetrics
> metricsCollector() {
    return Collector.of(
        MetricsAccumulator::new,
        MetricsAccumulator::accept,
        MetricsAccumulator::merge,
        MetricsAccumulator::finish
    );
}
```

Usage:

```java
Map<String, CategoryMetrics> report =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Reports.metricsCollector()
    ));
```

**Concurrency note:** Do not mark this collector `CONCURRENT`, because a `MetricsAccumulator` is not designed for multiple threads updating **the same instance**. In parallel mode, the Stream can use separate accumulators and invoke the combiner to merge them under the collector contract.

### 26.1. Why Must the Combiner Return an Accumulator?

The finisher form of `Collector.of` expects `BinaryOperator<A>`, taking two accumulators and **returning one resulting accumulator**. Here `merge` updates `this` by adding `other`'s metrics and returns `this`. Do not return `other` without merging or return `null`.

### 26.2. Do Not Declare `IDENTITY_FINISH`

Here the finisher converts `MetricsAccumulator` into `CategoryMetrics`, which are **two different types**. `IDENTITY_FINISH` must not be declared. That flag is valid only when the final result is the accumulator itself by contract and the finisher can be skipped.

### 26.3. Comparison with `Collectors.reducing`

| Criterion | `reducing` immutable record | Custom collector mutable internally |
| --- | --- | --- |
| Accumulator | Combines creating a new record | Mutates collector-owned object |
| Clarity | Less code with a simple merge function | More boilerplate code |
| Memory/allocation | May allocate many intermediate records | Can reduce allocations under some loads |
| Risk | Easy to keep `op` pure | Must implement combiner/ownership correctly |
| Parallelism | Depends on valid merge operator | Depends on merge correctness and characteristics |
| Public result | Immutable record | Immutable record after finisher |

Do not create a custom Collector just for "optimization style"; measure real workloads and prefer standard collectors when expressive enough.

## 27. Exact Monetary Totals: `BigDecimal` and `reducing`

When monetary amounts have fractional parts or totals exceed primitive limits, `BigDecimal` is a suitable choice. It represents decimal numbers accurately depending on how values are constructed, though **scale and rounding policies** still need to be explicit.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Collectors;

record InvoiceLine(BigDecimal amount) {}

List<InvoiceLine> invoice = List.of(
    new InvoiceLine(new BigDecimal("100.10")),
    new InvoiceLine(new BigDecimal("0.20")),
    new InvoiceLine(new BigDecimal("20.00"))
);

BigDecimal total = invoice.stream()
    .collect(Collectors.reducing(
        BigDecimal.ZERO,
        InvoiceLine::amount,
        BigDecimal::add
    ));

// total.compareTo(new BigDecimal("120.30")) == 0
```

`BigDecimal.add` returns a new value; neither `left` nor `right` is mutated. Use `new BigDecimal("0.1")` or `BigDecimal.valueOf(0.1)` under an appropriate policy; avoid `new BigDecimal(0.1)` when expecting exact decimal `0.1`, because the `double` constructor captures an approximate binary float value.

### 27.1. When Dividing for an Average

```java
import java.math.RoundingMode;

BigDecimal average = total.divide(
    BigDecimal.valueOf(invoice.size()),
    2,
    RoundingMode.HALF_UP
);
```

Check `invoice.size() > 0` before dividing. `HALF_UP` and scale 2 are just examples; business rules may require `HALF_EVEN`, rounding to 0 decimals, or storing an unrounded ratio.

### 27.2. Weighted Average Is Not `averagingLong` of Unit Prices

Suppose one line has 100 units priced at 1 and another line has 1 unit priced at 100. The mean **per line** is `(1+100)/2=50.5`, whereas the **quantity-weighted** mean price is `(100×1 + 1×100)/101≈1.9802`.

We need:

```text
weightedAverage =
    sum(quantity * unitPrice)
    -------------------------
          sum(quantity)
```

For money, use `BigDecimal`/`BigInteger` with explicit division rules. Never substitute `averagingLong(Line::unitPrice)`.

## 28. Empty Data Sources, Missing Values, and Meaningful Statistics

When aggregating data, three states are often confused:

1. **No records.**
2. **Records exist, yet all values are 0.**
3. **Records exist, yet some values are invalid or missing.**

`averaging*` returns `0.0` for case (1) and can also return `0.0` for (2). If records were silently filtered out before aggregation, case (3) can become hidden.

### 28.1. Designing a Report Type Preserving Empty State

```java
import java.util.OptionalDouble;

record MeanReport(
    long count,
    OptionalDouble average
) {}

static MeanReport measure(List<Measurement> input) {
    return input.stream().collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.averagingDouble(Measurement::value),
        (count, mean) -> new MeanReport(
            count,
            count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(mean)
        )
    ));
}
```

`MeanReport` lets the UI show "no data yet" without guessing from `0`.

### 28.2. Do Not Use `filter(Objects::nonNull)` When Data Errors Must Be Reported

You can filter out nulls to skip them if the contract permits:

```java
List<Integer> withNull = java.util.Arrays.asList(
    2, null, 5
);

long sumIgnoringMissing = withNull.stream()
    .filter(java.util.Objects::nonNull)
    .collect(Collectors.summingLong(Integer::longValue));

// 7
```

Yet this **changed the dataset meaning** from 3 records to 2 values. If null indicates bad input, report errors, count missing entries, or reject the batch instead of silently computing onward.

### 28.3. Mappers with Side Effects Can Corrupt Metrics

```java
// Do not put I/O or shared-state mutation inside a mapper:
long total = sales.parallelStream()
    .collect(Collectors.summingLong(line -> {
        audit(line); // Illustrative risk example.
        return line.amountVnd();
    }));
```

With a parallel pipeline, side effects occur in an indeterminate order, and on mid-stream failure, partial effects have already happened. **Separate auditing from numeric transformation functions** so statistics retain verifiable semantics.

## 29. Collectors, Associativity, and Parallel Data

A partitioned aggregation generally requires:

```text
merge(merge(A, B), C)
      =
merge(A, merge(B, C))
```

This is **associativity**. For a collector with a custom combiner, it is a baseline condition so results do not depend on how the Stream splits tasks.

### 29.1. Integer Merge Example

Mathematical integer addition has additive identity 0:

```text
0 + x = x
x + 0 = x
(a + b) + c = a + (b + c)
```

In Java, remember `int`/`long` are bounded. With wraparound modular integer addition, machine arithmetic still satisfies algebraic identities yet **ceases to represent the exact business sum**. With `Math.addExact`, one grouping order can throw from intermediate overflow, so restrict the domain or choose a higher-precision type.

### 29.2. `double` Example

`double` addition is not bitwise-associative. Output of `summingDouble` or `averagingDouble` can shift slightly depending on merge order in a parallel stream. This is not necessarily a bug, yet tests must use a **tolerance** for measured floating-point data.

### 29.3. Do Not Share Accumulators Across Workers Manually

```java
// Do not do this:
java.util.Map<String, Long> totals =
    new java.util.HashMap<>();

sales.parallelStream().forEach(line ->
    totals.merge(
        line.category(),
        line.amountVnd(),
        Long::sum
    )
);
```

`HashMap` is not safe for concurrent updates. Using `Collectors.groupingBy`/`groupingByConcurrent` under their proper contracts is usually right. Yet `groupingByConcurrent` has its own characteristics and requirements; it does not magically make downstream collectors or mutable data immutable.

### 29.4. `groupingByConcurrent` vs. `groupingBy`

`groupingByConcurrent` creates a `ConcurrentMap` and is a concurrent, unordered collector under its contract. It can help some parallel workloads with many groups, yet:

- It does not preserve encounter order like a sequential `LinkedHashMap`.
- Synchronization and key-distribution overhead affect performance.
- Downstream collectors and merges must be managed by the Stream per contract; never mutate an accumulator retrieved from the Map outside `collect`.
- High contention on a few hot keys can degrade throughput.

When parallelism is unnecessary or stable ordering is required, `groupingBy` is usually easier to reason about.

## 30. Different Averages Within the Same Report

From `SaleLine` rows, at least four quantities are easily conflated under the word "average":

| Exact name | Formula | Meaning |
| --- | --- | --- |
| Average quantity per line | Total quantity / line count | Items per line |
| Average revenue per line | Total revenue / line count | Monetary value per line |
| Average quantity per order | Total quantity / unique orders | Items per order |
| Quantity-weighted average unit price | Sum(quantity × price) / total quantity | True weighted average price per unit |

`averagingInt(Line::quantity)` computes only **the first kind**. It has no knowledge of "per order" and does not compute a weighted average.

### 30.1. Every Statistic Must Declare Its Sample Unit

If an order has multiple lines, `counting()` after `groupingBy(Line::category)` returns **line count**, not order count. To count unique orders by category:

```java
Map<String, Long> distinctOrdersPerCategory =
    lines.stream().collect(Collectors.groupingBy(
        SaleLine::category,
        Collectors.mapping(
            SaleLine::orderId,
            Collectors.collectingAndThen(
                Collectors.toSet(),
                set -> (long) set.size()
            )
        )
    ));
```

`toSet` deduplicates by `String.equals` on the ID, then takes the Set size. Ensure `orderId` is normalized and non-null per contract. For massive data, storing a Set of IDs can use substantial memory; consider storage-layer queries/aggregations.

## 31. Testing Collectors by Invariants Rather Than Accidental Map Order

Tests should protect **metric contracts** before protecting how the implementation traverses the Stream.

### 31.1. Sum of Group Counts Equals Row Count

If each line belongs to exactly one group:

```java
Map<String, Long> counts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.counting()
    ));

long groupedTotal = counts.values().stream()
    .mapToLong(Long::longValue)
    .sum();

// groupedTotal == sales.size().
```

With huge datasets, `long` summation can overflow; in small-domain tests, this invariant is clear.

### 31.2. Sum of Group Revenues Equals Total Source Revenue

```java
Map<String, Long> revenue = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountVnd)
    ));

long groupedRevenue = revenue.values().stream()
    .mapToLong(Long::longValue)
    .sum();

long directRevenue = sales.stream()
    .mapToLong(Sale::amountVnd)
    .sum();

// groupedRevenue == directRevenue on sample data.
```

If overflow happens, both totals can be equally wrong; an invariant holding on small numbers **does not prove** the sum is safe for all inputs.

### 31.3. `summarizingInt` Has Internal Relationships

For a non-empty summary:

```text
count ≥ 1

min ≤ max

sum = sum of source values within the chosen numeric domain

average ≈ sum / count
```

The approximate sign matters because average is returned as `double`. For small integers many tests can be exact; for large numbers use an appropriate tolerance.

### 31.4. Testing Empty Sources

```java
var emptyStats = List.<Sale>of().stream()
    .collect(Collectors.summarizingInt(Sale::quantity));

// count = 0
// sum = 0
// average = 0.0
// min/max are sentinel values; do not display as valid metrics.
```

### 31.5. Testing Floating-Point Results with Tolerance

```java
double actual = measurements.stream()
    .collect(Collectors.averagingDouble(Measurement::value));

double expected = 1.5;

boolean closeEnough =
    Math.abs(actual - expected) < 1e-12;

// true on sample data.
```

If `actual` or `expected` can be `NaN` or infinity, design the tolerance check specifically; never apply it blindly.

### 31.6. Testing Groups with Zero Accepted Items After Filtering

Using `payments` from section 22: `"book"` has only unpaid rows. Verify that downstream `filtering(..., summingLong(...))` produces group `"book"` with `0L`, while filtering before `groupingBy` omits that group.

## 32. Common Mistakes

### Mistake 1 — Thinking `counting` Counts Distinct Values

`counting` counts every element passing through the pipeline; distinct counts require an equality definition and appropriate operation.

### Mistake 2 — Assuming `summingLong` Cannot Overflow

`long` is wider than `int` yet still finite. Money or massive counts need bounds, checks, or higher-precision numeric types.

### Mistake 3 — Using `summingDouble` for Money Because It Divides Easily

Binary floating point cannot represent all decimal values exactly. Use integer minor units or `BigDecimal` per accounting policy.

### Mistake 4 — Treating Empty Average 0 as "Observed Data 0"

`averaging*` returns 0.0 when zero elements exist. When empty state matters, keep count or Optional.

### Mistake 5 — Treating Min/Max Sentinels as Real Data

Empty `IntSummaryStatistics` has special initial min/max sentinels. Always check count.

### Mistake 6 — Confusing Line Count with Total Quantity

`counting()` and `summingInt(Line::quantity)` return two different quantities. Metric names must state their units.

### Mistake 7 — Mistaking Average Unit Price per Line for Weighted Average Price

Weighted average requires total weight and total weighted value, not the arithmetic mean of line prices.

### Mistake 8 — Assuming `groupingBy` Results Follow Input Order

Default Map makes no iteration-order promise; choose a Map factory or sort output per contract.

### Mistake 9 — Filtering Before Grouping and Wondering Why Zero-Groups Vanish

`stream.filter` can remove entire categories. Downstream `Collectors.filtering` retains the category while feeding zero elements downstream.

### Mistake 10 — Treating `IntSummaryStatistics` as Immutable

It has `accept`/`combine`. If an API requires a snapshot, copy into a fresh record with no mutable references.

### Mistake 11 — Using `teeing` for Everything

`summarizingInt/Long/Double` is usually easier to read for statistics over one mapper; deeply nested `teeing` adds complexity.

### Mistake 12 — Using a Custom Collector Without a Valid Combiner

Collectors in parallel Streams must merge accumulators without dropping or duplicating data. Never mark `CONCURRENT` or `IDENTITY_FINISH` unless the implementation meets the conditions.

### Mistake 13 — Mappers Logging/Writing DB and Relying on Call Counts

Side effects in callbacks are easily disrupted by parallelism, exceptions, or pipeline changes. Separate statistics computation from I/O.

### Mistake 14 — Ignoring `NaN`, Infinity, and `null`

Validation or deliberate filtering policies are required. Collector silence does not imply valid data.

### Mistake 15 — Using `collect` to Mask I/O Source Failures

If a database or file fails, a collector cannot turn that into a "zero" report. Source failures must have dedicated error handling and must not corrupt metrics.

## 33. Practice Exercises

### Exercise 1 — Distinguishing counting and summing

Given three product lines with quantities `2,3,1`. Write two operations:

- Count the number of lines.
- Compute total quantity.

Explain why the two results are `3` and `6` respectively.

### Exercise 2 — Computing Three Kinds of Averages

From `sales` in section 1, compute:

- Average quantity per line.
- Average revenue per line.
- Average revenue **by category**.

Explain why the third requires `groupingBy` instead of a single `averagingLong` over the whole source.

### Exercise 3 — Checking Empty Sources

Create `Stream.<Sale>empty()` and apply `counting`, `summingLong`, `averagingLong`, and `summarizingLong`. State the empty outputs and why `getMin()`/`getMax()` should not be shown if count = 0.

### Exercise 4 — Unit Statistics with `summarizingInt`

Use `Collectors.summarizingInt(Sale::quantity)` and print count/sum/min/max/average. Then write the `IntStream.summaryStatistics()` version to compare readability.

### Exercise 5 — Grouping with `counting`

Build `Map<String,Long>` counting lines by category. Add a new category with two lines and verify group count and total line count.

### Exercise 6 — Grouping with `summingLong`

Compute total revenue per category. Check the invariant:

```text
sum(revenueByCategory.values())
    =
sum(allLines.amountVnd)
```

State the numeric domain conditions for this equality to reflect **exact monetary totals**.

### Exercise 7 — Downstream Filtering

From `payments` in section 22, compare:

1. Filtering paid before `groupingBy`.
2. Using `groupingBy(..., filtering(Payment::paid, summingLong(...)))`.

Explain why one Map lacks key `book` while the other has `book → 0`.

### Exercise 8 — `partitioningBy`

Build `Map<Boolean,Long>` counting resolved vs. unresolved tickets. Test the case where all tickets are resolved and verify the Map still has key `false` with value zero.

### Exercise 9 — Combining with `teeing`

Write record `CountAndSum(long count, long total)`. Collect `counting` and `summingLong` and merge them. Then wrap inside `groupingBy` to get a per-category report.

### Exercise 10 — Immutable Snapshot

Convert an `IntSummaryStatistics` into a record holding `OptionalInt min/max` as in section 14. Verify that on an empty list, both Optionals are empty and no sentinel leaks.

### Exercise 11 — Integer Overflow

Write a `summingInt` example with `Integer.MAX_VALUE` and `1`. Explain what happens. Choose `summingLong` or exact addition for non-overflowing requirements.

### Exercise 12 — `BigDecimal` for Money

Sum three decimal values `100.10`, `0.20`, `20.00` using `Collectors.reducing`. Then divide by line count and round to 2 decimals. Explain why `new BigDecimal(0.1)` should not be used when an exact `0.1` decimal value is required.

### Exercise 13 — Weighted Average

There are two products: 100 units at price `1` and 1 unit at price `100`. Compute average price **per line** and **per unit**, explaining why they differ.

### Exercise 14 — Custom Collector

From section 26, rewrite `MetricsAccumulator` with `accept`, `merge`, and `finish`. Explain why `CONCURRENT` is omitted and why the combiner returns an accumulator.

### Exercise 15 — Floating-Point Error

Use `1e16`, `-1e16`, and `1.0` to observe how changing addition order changes results. State which tests require tolerance and when decimals are needed.

### Exercise 16 — Testing Parallel Execution

Run an integer statistics computation within a safe domain in both `stream()` and `parallelStream()`. Check content equality. Then explain why bitwise equality checks are unsuitable for arbitrary `double` summation.

### Exercise 17 — Designing a Report with Missing Data

A sensor dataset contains `null` or `NaN`. Propose a `Report` type with `validCount`, `invalidCount`, and `OptionalDouble mean`. Distinguish batch-rejection policies from skipping invalid values.

### Exercise 18 — Choosing the Right Algorithm

A system needs only total revenue, without count/min/max. Choose among:

- `summingLong`.
- `mapToLong(...).sum()`.
- `summarizingLong`.
- Custom collector.

Explain the choice when only a final total is needed vs. when nested inside `groupingBy`.

## 34. Self-Assessment Questions

1. What type does `Collectors.counting()` return?
2. Do `Stream.count()` and `Collectors.counting()` play the exact same role in every context?
3. What mapper type does `summingInt` accept and what result type does it return?
4. When should `summingLong` be chosen over `summingInt`?
5. Does `summingLong` detect overflow automatically?
6. Why can `summingDouble` produce different results depending on summation order?
7. How does `NaN` affect sums and averages?
8. Why does `averagingInt` return `Double`?
9. What value does `averagingLong` return on an empty source?
10. Why is an average of `0.0` not enough to prove data of `0` exists?
11. What metrics does `summarizingInt` provide?
12. What is the return type of `IntSummaryStatistics.getSum()`?
13. Does `IntSummaryStatistics.getMin()` on an empty source have business meaning?
14. Can `LongSummaryStatistics` be mutated after `collect`?
15. Why is `collectingAndThen` needed when returning an immutable snapshot?
16. How does `IntStream.summaryStatistics()` differ from `Collectors.summarizingInt` in where it is used?
17. What data does `groupingBy(classifier, downstream)` pass to `downstream`?
18. Why does `groupingBy(..., counting())` return `Map<K,Long>`?
19. Why should the Map returned by `groupingBy` not be assumed ordered?
20. What do `TreeMap::new` and `LinkedHashMap::new` change?
21. Which keys does `partitioningBy` contain if one branch has no elements?
22. When is `mapping` useful, and when is it redundant?
23. How does downstream `Collectors.filtering` differ from upstream `Stream.filter`?
24. How many child collectors does `teeing` take and how are results merged?
25. Why can `teeing` count + mean distinguish empty data?
26. When is `summarizingLong` preferable to multiple `teeing` layers?
27. Why is per-line average not equal to per-order average?
28. What quantities must be summed for a weighted average?
29. What does `BigDecimal` solve and what policy is still needed when dividing?
30. Why should money not default to `double`?
31. What roles do `supplier`, `accumulator`, `combiner`, `finisher` play in a custom Collector?
32. When is declaring `IDENTITY_FINISH` allowed?
33. Why should the example mutable collector not declare `CONCURRENT`?
34. Why does associativity matter in parallel streams?
35. What does `groupingByConcurrent` trade off regarding ordering and synchronization?
36. Why do callbacks with I/O make correctness of statistical computations harder?
37. How should missing data be counted and reported?
38. What group-sum invariants are worth testing?
39. Why can comparing averages with `==` be inappropriate?
40. When does writing a custom Collector add more complexity than value?

## 35. Summary: A Valid Collector Must Preserve Metric Semantics

Tools to remember:

```text
counting()         → Long
summingInt(f)      → Integer
summingLong(f)     → Long
summingDouble(f)   → Double
averagingInt(f)    → Double
averagingLong(f)   → Double
averagingDouble(f) → Double

summarizingInt(f)    → IntSummaryStatistics
summarizingLong(f)   → LongSummaryStatistics
summarizingDouble(f) → DoubleSummaryStatistics
```

`counting` returns **element count**, `summing` returns **the sum of a mapper**, `averaging` returns **the average over received elements**, and `summarizing` gathers **count/sum/min/max/average** in one statistics object. These collectors can serve as downstreams of `groupingBy`/`partitioningBy`, be adapted via `mapping`/`filtering`, or combined via `teeing` when multiple metrics are needed.

From a Functional Programming perspective, the major benefit of Collector is **separating aggregation intent from accumulator management**, enabling composition of data transformations without manually sharing mutable total variables outside the Stream. Still, you must explicitly specify **sample units, grouping rules, ordering, empty states, overflow handling, floating-point tolerances, and side-effect boundaries**.

**The key skill:** not just writing valid `Collectors.summingLong` or `averagingDouble` calls, but proving that **the computed number is the exact business metric being asked** — with an explicit result type, missing-data policy, precision, and invariants.
