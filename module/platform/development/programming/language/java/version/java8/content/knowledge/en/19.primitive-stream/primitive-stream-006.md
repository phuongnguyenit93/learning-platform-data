# IntSummaryStatistics, LongSummaryStatistics, and DoubleSummaryStatistics in Java Primitive Streams

The three classes `IntSummaryStatistics`, `LongSummaryStatistics`, and `DoubleSummaryStatistics` in the `java.util` package are fundamental statistics aggregators for the primitive numeric streams `IntStream`, `LongStream`, and `DoubleStream`. They allow obtaining **count, sum, minimum, maximum, and average** in **a single reduction**, rather than creating multiple independent streams to compute each metric.

These APIs appeared in Java 8 and **are still used in modern Java**; the examples below use Java 8-compatible APIs and can be compiled and run on JDK 17+. The focus is on properly understanding the contract, data types, empty-stream behavior, and precision limits.

## 1. When Should `summaryStatistics()` Be Used?

If you only need the sum, use `IntStream.sum()`; if you only need min/max, use `min()`/`max()`. However, when multiple metrics are needed from **the same dataset**, `summaryStatistics()` gathers all of them in a single stream consumption:

~~~java
IntSummaryStatistics stats = IntStream.of(2, 4, 6).summaryStatistics();

long count = stats.getCount();     // 3
long sum = stats.getSum();         // 12
int min = stats.getMin();          // 2
int max = stats.getMax();          // 6
double average = stats.getAverage(); // 4.0
~~~

This is an illustrative snippet; import `java.util.IntSummaryStatistics` and `java.util.stream.IntStream` when placing it into a program. The variable is named `stats` because the result is **an object containing five metrics**, not a single number.

Useful point: each stream is normally consumed **only once**. You cannot call `count()` and then `min()` on the same terminated stream. You can create a new stream from the source if needed, but when all metrics are desired, `summaryStatistics()` makes the intent clearer.

## 2. Exact Comparison of the Three Classes

| Feature | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` |
| --- | --- | --- | --- |
| Typical source | `IntStream` | `LongStream` | `DoubleStream` |
| Returned from terminal | `IntStream.summaryStatistics()` | `LongStream.summaryStatistics()` | `DoubleStream.summaryStatistics()` |
| `getCount()` | `long` | `long` | `long` |
| `getSum()` | **`long`** | `long` | `double` |
| `getMin()` / `getMax()` | `int` | `long` | `double` |
| `getAverage()` | `double` | `double` | `double` |
| `accept(value)` | `int` | `long` | `double` |
| `combine(other)` | Merges statistics of the same class | Merges statistics of the same class | Merges statistics of the same class |

**Most common confusion:** `IntSummaryStatistics.getSum()` returns **`long`**, not `int`. For instance, the sum of two positive integers near the `int` limit can exceed `Integer.MAX_VALUE` while still fitting in `long`. However, `LongSummaryStatistics.getSum()` is still `long` and therefore **can overflow long**. `DoubleSummaryStatistics` uses floating-point numbers and follows IEEE 754 rounding rules.

All `getCount()` methods return `long`. All three `getAverage()` methods return `double`, even when the input data consists of integers; avoid manually writing `sum / count` with integer division, which can truncate the fractional part and also requires handling a zero divisor.

## 3. Usage Mechanics with Primitive Streams

### 3.1. `IntSummaryStatistics`

~~~java
IntSummaryStatistics scores =
    IntStream.of(10, 20, 30, 40).summaryStatistics();
// count = 4, sum = 100L, min = 10, max = 40, average = 25.0
~~~

Choose this when each element fits in `int`: small counts, scores, or event counts within the `int` range. `getSum()` is widened to `long`; nevertheless, count and sum still have capacity limits per their numeric types.

### 3.2. `LongSummaryStatistics`

~~~java
LongSummaryStatistics sizes =
    LongStream.of(1_000_000_000L, 2_000_000_000L, 3_000_000_000L)
              .summaryStatistics();
// count = 3, sum = 6_000_000_000L
// min = 1_000_000_000L, max = 3_000_000_000L
// average = 2_000_000_000.0
~~~

Choose this when an **element** can exceed the `int` range (byte sizes, large numeric IDs where arithmetic makes sense, durations, or large counters). `LongSummaryStatistics` does not promote the sum to `BigInteger`: if the sum exceeds `Long.MAX_VALUE` or falls below `Long.MIN_VALUE`, addition can overflow.

### 3.3. `DoubleSummaryStatistics`

~~~java
DoubleSummaryStatistics rates =
    DoubleStream.of(2.5, 3.5, 6.0).summaryStatistics();
// count = 3, sum = 12.0, min = 2.5, max = 6.0, average = 4.0
~~~

Choose this when the data is genuinely `double`: ratios, measurements, or values with fractional parts. Note that `double` represents finite real numbers in binary with **limited precision**; some decimal numbers cannot be represented exactly. `getSum()` and `getAverage()` may vary in their low-order bits due to summation/grouping order, especially when running in parallel or summing values of vastly different magnitudes.

In current JDK implementations, summation may use **compensated summation** to reduce error compared to naive addition, but there is no guarantee of producing an exact mathematical sum or bit-identical results across all pipelines. For currency or requirements demanding exact decimal precision, consider `BigDecimal` with an appropriate rounding policy instead of `DoubleSummaryStatistics`.

## 4. Empty Streams: Default Values Are Not Real Data

When a stream has no elements, all three statistics objects are still returned, **not `Optional.empty()`**. Their values are as follows:

| Getter on empty source | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` |
| --- | --- | --- | --- |
| `getCount()` | `0L` | `0L` | `0L` |
| `getSum()` | `0L` | `0L` | `0.0` |
| `getMin()` | `Integer.MAX_VALUE` | `Long.MAX_VALUE` | `Double.POSITIVE_INFINITY` |
| `getMax()` | `Integer.MIN_VALUE` | `Long.MIN_VALUE` | `Double.NEGATIVE_INFINITY` |
| `getAverage()` | `0.0` | `0.0` | `0.0` |

The min/max values in the table are **sentinels when no elements have been recorded**, not "the minimum/maximum of actual data." Do not display them as "actual min" when `count == 0`.

Example:

~~~java
IntSummaryStatistics empty = IntStream.empty().summaryStatistics();
if (empty.getCount() == 0) {
    System.out.println("No statistical data");
} else {
    System.out.println("Min = " + empty.getMin());
}
~~~

Similarly, `getAverage() == 0.0` **does not prove** the dataset is empty: it could be the genuine average of `[-2, 2]`. To distinguish "no data", always check `getCount()`, or use `IntStream.min()`/`LongStream.max()` returning `OptionalInt`/`OptionalLong` if only a single metric is needed.

## 5. Applying to Object Streams with `Collectors.summarizing*`

In real systems, the source is often a `Stream<Product>` or `Stream<Order>` rather than a pre-existing Primitive Stream. There are two main approaches:

**Approach A — Convert to primitive then take statistics:**

~~~java
IntSummaryStatistics qtyStats = products.stream()
    .mapToInt(Product::getQuantity)
    .summaryStatistics();
~~~

**Approach B — Collect directly with a collector:**

~~~java
IntSummaryStatistics qtyStats = products.stream()
    .collect(Collectors.summarizingInt(Product::getQuantity));
~~~

Both snippets are **illustrative, not standalone programs**; assume `Product`, `products`, and `getQuantity()` already exist. Remember to import `java.util.IntSummaryStatistics` and `java.util.stream.Collectors`.

The built-in collectors corresponding to the three types are:

~~~java
Collectors.summarizingInt(Product::getQuantity)    // IntSummaryStatistics
Collectors.summarizingLong(Product::getFileSize)   // LongSummaryStatistics
Collectors.summarizingDouble(Product::getRating)   // DoubleSummaryStatistics
~~~

They can be used inside `groupingBy` to produce **per-group statistics**, for example:

~~~java
Map<String, DoubleSummaryStatistics> byCategory =
    products.stream().collect(
        Collectors.groupingBy(
            Product::getCategory,
            Collectors.summarizingDouble(Product::getRating)
        ));
~~~

The snippet above is illustrative. Instead of storing a list of objects for each category, it directly aggregates count/sum/min/max/average of ratings. `Collectors.summarizingInt`, `summarizingLong`, and `summarizingDouble` are all current Java 8 APIs.

**Which approach to choose?** `mapToInt(...).summaryStatistics()` is straightforward when you only want one global statistics summary. `Collectors.summarizingInt(...)` is convenient inside `groupingBy`, `partitioningBy`, or when building a collector pipeline for an object Stream. You do not need to create three primitive streams just because three types exist; choose based on the property being summarized.

## 6. Complete Java Example with Verifiable Output

Save the code below to **`PrimitiveStatisticsDemo.java`**. The `Measurement` class holds three properties of types `int`, `long`, and `double`, along with a grouping key; we demonstrate both the primitive stream API and collectors.

~~~java
import java.util.Arrays;
import java.util.DoubleSummaryStatistics;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.Locale;
import java.util.LongSummaryStatistics;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveStatisticsDemo {

    static final class Measurement {
        private final String area;
        private final int units;
        private final long bytes;
        private final double score;

        Measurement(String area, int units, long bytes, double score) {
            this.area = area;
            this.units = units;
            this.bytes = bytes;
            this.score = score;
        }

        String getArea() {
            return area;
        }

        int getUnits() {
            return units;
        }

        long getBytes() {
            return bytes;
        }

        double getScore() {
            return score;
        }
    }

    public static void main(String[] args) {
        List<Measurement> data = Arrays.asList(
                new Measurement("east", 2, 1_000_000_000L, 2.5),
                new Measurement("west", 4, 2_000_000_000L, 3.5),
                new Measurement("east", 6, 3_000_000_000L, 6.0)
        );

        IntSummaryStatistics units = data.stream()
                .mapToInt(Measurement::getUnits)
                .summaryStatistics();

        LongSummaryStatistics sizes = data.parallelStream()
                .mapToLong(Measurement::getBytes)
                .summaryStatistics();

        DoubleSummaryStatistics scores = data.stream()
                .mapToDouble(Measurement::getScore)
                .summaryStatistics();

        IntSummaryStatistics usingCollector = data.stream()
                .collect(Collectors.summarizingInt(
                        Measurement::getUnits
                ));

        Map<String, DoubleSummaryStatistics> byArea = data.stream()
                .collect(Collectors.groupingBy(
                        Measurement::getArea,
                        Collectors.summarizingDouble(
                                Measurement::getScore
                        )
                ));

        IntSummaryStatistics emptyInt =
                IntStream.empty().summaryStatistics();
        LongSummaryStatistics emptyLong =
                LongStream.empty().summaryStatistics();
        DoubleSummaryStatistics emptyDouble =
                DoubleStream.empty().summaryStatistics();

        IntSummaryStatistics left = new IntSummaryStatistics();
        left.accept(2);
        left.accept(4);
        IntSummaryStatistics right = new IntSummaryStatistics();
        right.accept(6);
        left.combine(right);

        DoubleSummaryStatistics withNaN =
                DoubleStream.of(1.0, Double.NaN, 2.0)
                            .summaryStatistics();
        DoubleSummaryStatistics signedZeros =
                DoubleStream.of(-0.0, 0.0)
                            .summaryStatistics();

        System.out.println("int: count=" + units.getCount()
                + " sum=" + units.getSum()
                + " min=" + units.getMin()
                + " max=" + units.getMax()
                + " avg=" + units.getAverage());

        System.out.printf(Locale.ROOT,
                "long: count=%d sum=%d min=%d max=%d avg=%.1f%n",
                sizes.getCount(), sizes.getSum(),
                sizes.getMin(), sizes.getMax(), sizes.getAverage());

        System.out.println("double: count=" + scores.getCount()
                + " sum=" + scores.getSum()
                + " min=" + scores.getMin()
                + " max=" + scores.getMax()
                + " avg=" + scores.getAverage());

        System.out.println("collector sum="
                + usingCollector.getSum());
        System.out.println("east: count="
                + byArea.get("east").getCount()
                + " avg=" + byArea.get("east").getAverage());

        System.out.println("emptyInt: count="
                + emptyInt.getCount()
                + " min=" + emptyInt.getMin()
                + " max=" + emptyInt.getMax()
                + " avg=" + emptyInt.getAverage());

        System.out.println("emptyLong: count="
                + emptyLong.getCount()
                + " minIsLongMax="
                + (emptyLong.getMin() == Long.MAX_VALUE));

        System.out.println("emptyDouble: min="
                + emptyDouble.getMin()
                + " max=" + emptyDouble.getMax()
                + " avg=" + emptyDouble.getAverage());

        System.out.println("combined: count="
                + left.getCount()
                + " sum=" + left.getSum());

        System.out.println("NaN: minIsNaN="
                + Double.isNaN(withNaN.getMin())
                + " sumIsNaN="
                + Double.isNaN(withNaN.getSum()));

        System.out.println("signedZeros: min="
                + signedZeros.getMin()
                + " max=" + signedZeros.getMax());
    }
}
~~~

Compile and run from the directory containing the code (JDK 17+):

~~~bash
javac -encoding UTF-8 PrimitiveStatisticsDemo.java
java PrimitiveStatisticsDemo
~~~

Output:

~~~text
int: count=3 sum=12 min=2 max=6 avg=4.0
long: count=3 sum=6000000000 min=1000000000 max=3000000000 avg=2000000000.0
double: count=3 sum=12.0 min=2.5 max=6.0 avg=4.0
collector sum=12
east: count=2 avg=4.25
emptyInt: count=0 min=2147483647 max=-2147483648 avg=0.0
emptyLong: count=0 minIsLongMax=true
emptyDouble: min=Infinity max=-Infinity avg=0.0
combined: count=3 sum=12
NaN: minIsNaN=true sumIsNaN=true
signedZeros: min=-0.0 max=0.0
~~~

Explanation of results:

1. `IntSummaryStatistics` has `sum = 12L` and `average = 4.0`; `getSum()` is `long` even though `units` is `int`.
2. `LongSummaryStatistics` accurately computes `6_000_000_000L`, above the `int` ceiling but within `long`. `printf(Locale.ROOT, "%.1f")` prints the average in a stable format.
3. `DoubleSummaryStatistics` on `2.5, 3.5, 6.0` gives a sum of 12.0 and average of 4.0; these values are represented exactly in binary.
4. The collector from `Stream<Measurement>` yields the same sum; `groupingBy` computes separate statistics for `east` containing `2.5` and `6.0`, averaging `4.25`.
5. Empty streams produce sentinel min/max values; `count=0` is the reliable indicator not to display those min/max values as measurements.
6. `accept` followed by `combine` yields the same statistics as processing all numbers in a single stream.
7. When `NaN` is present, `getMin()` and `getSum()` can yield `NaN` per the contract; with `-0.0` and `+0.0`, min is `-0.0` and max is `+0.0`.

This example shows all three result types and both ways to produce statistics: as a terminal operation on a Primitive Stream, or as a collector on an object Stream.

## 7. Statistics Object Lifecycle: `accept`, `combine`, and Mutability

All three classes have a no-arg constructor, `accept(value)`, and `combine(other)`. By nature, they are **mutable reduction results**:

~~~java
IntSummaryStatistics a = new IntSummaryStatistics();
a.accept(10);
a.accept(20); // count=2, sum=30, min=10, max=20
IntSummaryStatistics b = new IntSummaryStatistics();
b.accept(30);
a.combine(b); // a: count=3, sum=60, min=10, max=30
~~~

This snippet only illustrates `accept`/`combine` logic; when used outside the demo program, import `java.util.IntSummaryStatistics`. `combine` **mutates the target object** (`a`) and incorporates statistics from `b`; do not assume it creates a new immutable object or resets `b`.

There is no standard `reset()` method. To start a new statistics session, create a new instance or open a new stream and call `summaryStatistics()`. A returned stats object does not automatically update when the source collection changes unless you explicitly call `accept` or `combine` on it.

### Thread-Safety When Running in Parallel

`IntSummaryStatistics`, `LongSummaryStatistics`, and `DoubleSummaryStatistics` objects are **not thread-safe for concurrent `accept` calls by multiple threads on a single instance**. However, using `summaryStatistics()` or `Collectors.summarizingInt(...)` with `parallelStream()` is completely valid: the framework manages partitioning, separate accumulators, and combining partial results per the reduction contract.

~~~java
IntSummaryStatistics parallel = data.parallelStream()
    .mapToInt(Measurement::getUnits)
    .summaryStatistics();
~~~

The code above is illustrative, assuming `data` and the `Measurement` class from the full example. Running in parallel **is not guaranteed to be faster** for small datasets; splitting and combining overhead can outweigh benefits. Do not pass a single shared mutable stats object into parallel `forEach` and call `accept` without safe synchronization.

When comparing sequential and parallel runs, verify metrics semantically; for `double`, sum/average may exhibit slight rounding differences, so approximate comparison may be more appropriate than `==`.

## 8. Things to Watch Out for with `double`

### 8.1. `NaN`, Infinities, and Signed Zeros

For `DoubleSummaryStatistics`:

- If any `Double.NaN` is recorded, `getMin()` and `getMax()` return `NaN`; sum and average also become non-finite per addition rules.
- If the source contains `Double.POSITIVE_INFINITY` or `Double.NEGATIVE_INFINITY`, the sum can be infinity or `NaN` (especially when both positive and negative infinities are present).
- For min/max comparisons, `-0.0` is treated as **less than** `+0.0`, even though numeric comparison `-0.0 == 0.0` evaluates to `true`.
- When the source is empty, min is `+Infinity` and max is `-Infinity`. These are default sentinel values and do not indicate actual infinities in the data.
- `getSum()` on `double` values can depend on summation order; if all elements are zero, the sign of a zero sum is not guaranteed to be preserved either.

If you do not want `NaN`/Infinity included in statistics, define and apply an explicit filtering rule. For example, `Double.isFinite(value)` (Java 8+) identifies finite values; whether to **filter** or **reject** non-finite values is a business decision, with no single default appropriate for all applications.

### 8.2. Average and Arithmetic Precision

`getAverage()` returns `double`, not an infinite-precision fraction. For `LongSummaryStatistics` on large numbers exceeding the consecutive integer precision range of `double`, the average can lose some precision due to type conversion. For `DoubleSummaryStatistics`, the implementation may adjust summation order/compensation to reduce error, yet you still cannot treat the result as exact decimal arithmetic.

For financial figures, reconciliation reports, or computations with specific rounding requirements, consider a more suitable aggregation, such as `BigDecimal` inputs with an explicitly defined `MathContext`/`RoundingMode`.

### 8.3. Average Result of 0 When Data Is Empty

For `DoubleStream.empty().summaryStatistics().getAverage()`, the result is `0.0`; this can be confused with a dataset whose actual mean is 0. Always include `count` alongside average in reports to distinguish the zero-sample case.

## 9. API Selection and Performance Notes

| Goal | Recommended approach |
| --- | --- |
| Need only an `int` or `long` sum | `mapToInt(...).sum()`, `mapToLong(...).sum()` |
| Need only the average | `average()` returning `OptionalDouble` |
| Need only min/max and want empty clearly represented | `min()`/`max()` returning `OptionalInt`, `OptionalLong`, or `OptionalDouble` |
| Need count + sum + min + max + average | `summaryStatistics()` |
| Have `Stream<T>`, need statistics on a property | `Collectors.summarizingInt/Long/Double(mapper)` |
| Need statistics per group | `groupingBy(keyMapper, summarizingX(valueMapper))` |
| Need exact decimal precision | Design custom aggregation with `BigDecimal`/appropriate rounding rules |

The typical time complexity of summary statistics is **`O(n)` time** for `n` elements. Because the result holds only a few scalar fields, memory usage is **O(1) per accumulator**, excluding the source and temporary per-worker accumulators during parallel execution. `summaryStatistics()` does not retain all elements in memory like `collect(toList())`.

If you perform three separate `min()`, `max()`, and `sum()` calls from three new streams over the same source, the program must traverse the source multiple times; if the source involves I/O or an expensive mapper, that cost is significant. Still, for a single metric, the dedicated API remains expressive and easy to optimize.

**Optimizing for real data:** primitive streams avoid substantial boxing/unboxing when working with primitive numbers; creating `Stream<Integer>` solely to process large counts can incur extra object allocations and GC compared to `IntStream`. If starting from an object source, `mapToInt`/`mapToLong`/`mapToDouble` is the natural bridge.

## 10. Common Mistakes

1. **Declaring the sum of `IntSummaryStatistics` as `int`.** `getSum()` actually returns `long`; storing it in an `int` requires casting or range checking, risking data loss.
2. **Assuming `LongSummaryStatistics` never overflows.** It still accumulates into `long`. If the data range exceeds `long`, use another aggregation strategy.
3. **Treating min/max of an empty stream as real measurements.** Always check `getCount() > 0` before interpreting sentinels.
4. **Assuming an average of 0 means the set is empty.** Non-empty data can still average to 0; `count` distinguishes the two.
5. **Using `DoubleSummaryStatistics` for money without accounting for error.** `double` does not guarantee exact decimal numbers; design according to financial requirements.
6. **Ignoring `NaN`/Infinity.** Non-finite values affect min/max/sum/average per contract, sometimes masking corrupted data.
7. **Manually dividing `getSum()/getCount()` with integer math.** This risks integer truncation, division by zero, or type errors; `getAverage()` handles empty denominators and returns `double`.
8. **Sharing the same stats instance inside `parallelStream().forEach(stats::accept)`.** Mutable stats are not thread-safe; use Stream's terminal `summaryStatistics()` or `summarizingX`.
9. **Relying on `toString()` as a stable output format.** The classes implement `toString()` for debugging convenience, not as a presentation contract; format output from getters when machine readability is needed.
10. **Reusing a consumed stream.** After a terminal operation such as `summaryStatistics()`, create a new stream from the source to run another pipeline.
11. **Failing to handle null in object mappers.** `mapToInt(Item::getValue)` on a null element or unboxing a null `Integer` can throw `NullPointerException`; define clear filtering/defaulting for missing data.
12. **Treating the returned stats object as immutable.** It exposes `accept` and `combine`, so getter values can change if the same instance is mutated further.

## 11. Implementation Checklist

1. Choose the **underlying numeric type**: `int`, `long`, or `double`? Check data range and precision requirements.
2. Determine whether you need **one metric** or **all five metrics**. Choose the specific API for clear intent.
3. For object streams, pick a valid primitive mapper: `ToIntFunction`, `ToLongFunction`, or `ToDoubleFunction`; handle nulls if possible.
4. For empty streams, use `getCount()` before displaying min/max/average; do not ascribe meaning to sentinels.
5. For `double`, account for `NaN`, Infinity, `-0.0`, rounding, and parallel repeatability.
6. For integer types, consider overflow; `getSum()` on `IntSummaryStatistics` is `long`, and on `LongSummaryStatistics` it is also `long`.
7. If per-group statistics are needed, use `groupingBy` + `summarizingX` to avoid extra passes or intermediate lists.
8. When running in parallel, use Stream terminals/collectors per contract; do not manually update a shared mutable stats instance from multiple threads.
9. Test empty streams, single-element streams, negative values, equal min/max, arithmetic limits, multiple groups, and datasets containing `NaN`.
10. When outputting reports, include `count` alongside metrics and control formatting explicitly rather than relying on `toString()`.

**Key takeaway:** `IntSummaryStatistics`, `LongSummaryStatistics`, and `DoubleSummaryStatistics` provide **single-pass statistics over primitive streams**. They share the same getter interface while differing in numeric types, empty sentinels, and precision. Check `count` before interpreting min/max, choose the proper type for sums, and use `Collectors.summarizingX` when summarizing grouped objects.

## Official Documentation

- [Oracle Java SE 26 — IntSummaryStatistics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IntSummaryStatistics.html)
- [Oracle Java SE 26 — LongSummaryStatistics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LongSummaryStatistics.html)
- [Oracle Java SE 26 — DoubleSummaryStatistics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/DoubleSummaryStatistics.html)
- [Oracle Java SE 26 — Primitive Stream: IntStream, LongStream, DoubleStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 26 — Collectors.summarizingInt/Long/Double](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
