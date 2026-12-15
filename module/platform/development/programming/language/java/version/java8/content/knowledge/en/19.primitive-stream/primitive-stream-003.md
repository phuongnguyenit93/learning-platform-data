# sum, average, and summaryStatistics in Java Primitive Streams

## 1. Lesson Objectives

When processing numeric data with Java Streams, the three fundamental aggregation operations are:

- **`sum()`:** computes the sum.
- **`average()`:** computes the arithmetic mean; returns an `OptionalDouble` because the Stream might have no elements.
- **`summaryStatistics()`:** computes count, sum, minimum, maximum, and average **simultaneously** for a numeric Stream.

These three operations exist on `IntStream`, `LongStream`, and `DoubleStream`; they are Java 8 APIs **still supported and used in modern Java versions**. The content below uses Java 17+ examples to leverage current syntax while clearly indicating which APIs have been available since Java 8.

After this lesson, you will know how to: choose the right Stream type, understand return types, handle empty Streams, avoid integer overflow and floating-point precision pitfalls, convert from `Stream<T>` to a primitive stream, and pick the efficient approach when multiple metrics are required.

## 2. What Is a Primitive Stream?

Instead of representing every element as a wrapper object (`Integer`, `Long`, `Double`), Java provides three specialized Stream types for primitive values:

| Type | Elements | Common sources | Strengths |
| --- | --- | --- | --- |
| `IntStream` | `int` | `IntStream.of(...)`, `Arrays.stream(int[])`, `mapToInt(...)`, `range(...)` | Avoids boxing and provides direct integer arithmetic |
| `LongStream` | `long` | `LongStream.of(...)`, `Arrays.stream(long[])`, `mapToLong(...)` | Represents integers larger than `int` |
| `DoubleStream` | `double` | `DoubleStream.of(...)`, `Arrays.stream(double[])`, `mapToDouble(...)` | Floating-point numeric computation |

Examples:

```java
IntStream.of(2, 4, 6);
LongStream.of(10L, 20L);
DoubleStream.of(1.5, 2.5);
```

*The lines above are illustrative expressions; in a program, you must import classes from `java.util.stream` and consume the Stream with a terminal operation.*

A `List<Integer>` does not have a built-in `sum()` method. You need to convert `Stream<Integer>` to `IntStream`:

```java
List<Integer> numbers = List.of(2, 4, 6);
int total = numbers.stream().mapToInt(Integer::intValue).sum();
```

*This snippet goes inside a method/program with appropriate imports; `List.of` is available since Java 9.* `mapToInt` transitions from an object stream to a primitive stream, enabling terminal operations for `int`. If a wrapper element is `null`, unboxing will throw `NullPointerException`; missing data must be handled intentionally.

## 3. Signatures and Return Types to Remember

| API | `sum()` returns | `average()` returns | `summaryStatistics()` returns |
| --- | --- | --- | --- |
| `IntStream` | `int` | `OptionalDouble` | `IntSummaryStatistics` |
| `LongStream` | `long` | `OptionalDouble` | `LongSummaryStatistics` |
| `DoubleStream` | `double` | `OptionalDouble` | `DoubleSummaryStatistics` |

All three methods are **terminal operations**: they trigger the intermediate pipeline and finish consuming the Stream. Use only **one** terminal operation on a given Stream instance. To compute multiple metrics via separate operations, create a new Stream from the same source, or use `summaryStatistics()` to obtain multiple metrics **in a single pass**.

Common points of confusion:

- `IntStream.sum()` returns **`int`** and can overflow.
- `IntSummaryStatistics.getSum()` returns **`long`**, which can hold sums larger than the `int` limit. This **does not** guarantee that every sum cannot overflow `long`.
- `LongStream.sum()` and `LongSummaryStatistics.getSum()` both return **`long`**; both share the `long` limit.
- All three `average()` variants always return **`OptionalDouble`**, even when the input Stream contains integers.
- The `getAverage()` getters on all three statistics classes return **`double`** directly, using `0.0` when no elements exist; to distinguish an empty dataset, check `getCount()`.

## 4. Overview Example with `IntStream`

Save the file `PrimitiveIntDemo.java`:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.OptionalDouble;

public class PrimitiveIntDemo {
    public static void main(String[] args) {
        int[] scores = {3, 6, 9, 12};

        int sum = Arrays.stream(scores).sum();
        OptionalDouble average = Arrays.stream(scores).average();
        IntSummaryStatistics stats =
                Arrays.stream(scores).summaryStatistics();

        System.out.println("sum = " + sum);
        System.out.println("average = " + average.orElseThrow());
        System.out.println("count = " + stats.getCount());
        System.out.println("min = " + stats.getMin());
        System.out.println("max = " + stats.getMax());
        System.out.println("statsSum = " + stats.getSum());
        System.out.println("statsAverage = " + stats.getAverage());
    }
}
```

Compile and run:

```bash
javac PrimitiveIntDemo.java
java PrimitiveIntDemo
```

Output:

```text
sum = 30
average = 7.5
count = 4
min = 3
max = 12
statsSum = 30
statsAverage = 7.5
```

The input has four numbers, summing to 30 with an average of 30 / 4 = 7.5. `getCount()` has type `long`, `getMin()`/`getMax()` have type `int`, `getSum()` has type `long`, and `getAverage()` has type `double`.

The three `Arrays.stream(scores)` calls create **three new Stream objects**. If replaced with a single variable `IntStream source = Arrays.stream(scores)` followed by `source.sum()` and `source.average()`, the second call would fail because the Stream has already been consumed. For large datasets needing all metrics, a single `summaryStatistics()` call both expresses intent clearly and avoids traversing the source multiple times.

## 5. Example with `LongStream` and `DoubleStream`

Save `PrimitiveLongDoubleDemo.java`:

```java
import java.util.Arrays;
import java.util.DoubleSummaryStatistics;
import java.util.LongSummaryStatistics;

public class PrimitiveLongDoubleDemo {
    public static void main(String[] args) {
        long[] views = {3_000_000_000L, 4_000_000_000L};
        LongSummaryStatistics longStats =
                Arrays.stream(views).summaryStatistics();

        System.out.println("longSum = " + longStats.getSum());
        System.out.println("longAverage = " + longStats.getAverage());
        System.out.println("longCount = " + longStats.getCount());

        double[] timings = {1.5, 2.5, 4.0, 8.0};
        DoubleSummaryStatistics doubleStats =
                Arrays.stream(timings).summaryStatistics();

        System.out.println("doubleSum = " + doubleStats.getSum());
        System.out.println("doubleAverage = " + doubleStats.getAverage());
        System.out.println("doubleMin = " + doubleStats.getMin());
        System.out.println("doubleMax = " + doubleStats.getMax());
    }
}
```

```bash
javac PrimitiveLongDoubleDemo.java
java PrimitiveLongDoubleDemo
```

```text
longSum = 7000000000
longAverage = 3.5E9
longCount = 2
doubleSum = 16.0
doubleAverage = 4.0
doubleMin = 1.5
doubleMax = 8.0
```

`longSum` holds 7 billion, exceeding the `int` range. `longAverage` displays `3.5E9`, scientific notation for `3_500_000_000.0`. The numbers `1.5`, `2.5`, `4.0`, and `8.0` are represented exactly in binary, so the `DoubleStream` output in this example is exact.

**Choosing the right type:** monetary data can be represented as `long` in the smallest currency unit if the range is wide enough, or `BigDecimal` for decimal arithmetic requiring exact precision. `DoubleStream` is suited for floating-point measurements and scientific statistics, but is **not** the default choice for monetary math requiring zero rounding error.

## 6. Distinguishing `sum()`, `average()`, and `summaryStatistics()`

### 6.1. `sum()`: When Only the Sum Is Needed

For example, `IntStream.of(4, 5, 6).sum()` returns `15`.

For integer Streams, `sum()` is a specialized reduction for addition. It expresses intent better than `reduce(0, Integer::sum)` when the requirement is simply to sum. For `DoubleStream.sum()`, the computation is **not necessarily bit-for-bit identical** to `reduce(0.0, Double::sum)` because the JDK is permitted to use compensated summation and alternative summation orders to reduce rounding error.

When the source is `IntStream` but the sum is expected to exceed the `int` limit, convert to `LongStream` **before summing**:

```java
long safeSum = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum();
```

The result of the expression above is `2_147_483_648L`. Casting **after** calling `IntStream.sum()` cannot fix an already-overflowed value.

### 6.2. `average()`: Handling the No-Data Case

`average()` returns `OptionalDouble`:

```java
OptionalDouble avg = java.util.stream.IntStream.of(10, 20, 30)
        .average();
double shown = avg.orElse(0.0);
```

*This snippet uses `OptionalDouble` with `import java.util.OptionalDouble`.* `shown` evaluates to `20.0`.

Choose default values based on business logic: `0.0` is a valid number, so if "no data" differs from "average is 0", use `isPresent()`/`ifPresent(...)` or keep the `OptionalDouble` longer instead of rushing to substitute 0.

**Do not call `OptionalDouble.getAsDouble()`** without knowing whether a value is present; on an empty optional, it throws `NoSuchElementException`. In Java 10+, no-arg `orElseThrow()` also retrieves the value or throws; the Java 17+ examples use this method.

### 6.3. `summaryStatistics()`: Multiple Metrics in One Pass

Each statistics class provides:

| Getter | Meaning |
| --- | --- |
| `getCount()` | Number of elements actually processed, type `long` |
| `getSum()` | Sum: `long` for `IntSummaryStatistics`/`LongSummaryStatistics`, `double` for `DoubleSummaryStatistics` |
| `getMin()` | Minimum; corresponding numeric type |
| `getMax()` | Maximum; corresponding numeric type |
| `getAverage()` | Arithmetic mean, type `double` |

`IntSummaryStatistics`, `LongSummaryStatistics`, and `DoubleSummaryStatistics` also provide `accept(value)` to add data and `combine(other)` to merge statistics. However, with Streams, let `summaryStatistics()` manage accumulation; do not manually share a single statistics object across threads.

`summaryStatistics()` is convenient when count/min/max/sum/average are **all** needed. If you only need sum or average, use `sum()` or `average()` directly for concise intent.

## 7. Empty Streams: Very Important Differences

For an empty primitive stream:

| Operation | `IntStream` | `LongStream` | `DoubleStream` |
| --- | --- | --- | --- |
| `sum()` | `0` | `0L` | `0.0` |
| `average()` | `OptionalDouble.empty()` | `OptionalDouble.empty()` | `OptionalDouble.empty()` |
| `summaryStatistics().getCount()` | `0` | `0` | `0` |
| `summaryStatistics().getSum()` | `0L` | `0L` | `0.0` |
| `summaryStatistics().getAverage()` | `0.0` | `0.0` | `0.0` |
| `summaryStatistics().getMin()` | `Integer.MAX_VALUE` | `Long.MAX_VALUE` | `Double.POSITIVE_INFINITY` |
| `summaryStatistics().getMax()` | `Integer.MIN_VALUE` | `Long.MIN_VALUE` | `Double.NEGATIVE_INFINITY` |

`getMin()`/`getMax()` on empty statistics are **sentinel values**, not evidence that actual data had such min/max values. Before using min/max for business decisions, check `getCount() > 0`.

Save `PrimitiveEmptyDemo.java`:

```java
import java.util.IntSummaryStatistics;
import java.util.OptionalDouble;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveEmptyDemo {
    public static void main(String[] args) {
        OptionalDouble average = IntStream.empty().average();
        IntSummaryStatistics stats =
                IntStream.empty().summaryStatistics();

        System.out.println("intSum = " + IntStream.empty().sum());
        System.out.println("averagePresent = " + average.isPresent());
        System.out.println("count = " + stats.getCount());
        System.out.println("statsAverage = " + stats.getAverage());
        System.out.println("min = " + stats.getMin());
        System.out.println("max = " + stats.getMax());
        System.out.println("longSum = " + LongStream.empty().sum());
        System.out.println("doubleSum = " + DoubleStream.empty().sum());
    }
}
```

```bash
javac PrimitiveEmptyDemo.java
java PrimitiveEmptyDemo
```

```text
intSum = 0
averagePresent = false
count = 0
statsAverage = 0.0
min = 2147483647
max = -2147483648
longSum = 0
doubleSum = 0.0
```

**Why doesn't `summaryStatistics().getAverage()` return an Optional?** Because `summaryStatistics()` itself always returns a statistics object, even when there are no elements. To detect the absence of data, check `count` before reading the average.

Note that `IntStream.min()`/`max()` and the corresponding methods on `LongStream`/`DoubleStream` are terminal operations **returning the corresponding Optional** directly on the Stream. They differ from `stats.getMin()` and `stats.getMax()`, which are getters on the statistics object.

## 8. Converting `Stream<T>` to a Primitive Stream for Real Data

Input is often a collection of domain objects. For example, evaluating test scores of students who passed a threshold. Save `StudentScoreDemo.java` (Java 17+):

```java
import java.util.IntSummaryStatistics;
import java.util.List;

public class StudentScoreDemo {
    record Student(String name, int score) {}

    public static void main(String[] args) {
        List<Student> students = List.of(
                new Student("An", 78),
                new Student("Binh", 92),
                new Student("Chi", 88),
                new Student("Dung", 59)
        );

        IntSummaryStatistics passed = students.stream()
                .filter(student -> student.score() >= 60)
                .mapToInt(Student::score)
                .summaryStatistics();

        System.out.println("passed = " + passed.getCount());
        System.out.println("total = " + passed.getSum());
        System.out.println("min = " + passed.getMin());
        System.out.println("max = " + passed.getMax());
        System.out.println("average = " + passed.getAverage());
    }
}
```

```bash
javac StudentScoreDemo.java
java StudentScoreDemo
```

```text
passed = 3
total = 258
min = 78
max = 92
average = 86.0
```

Step-by-step explanation:

1. `filter(...)` keeps scores 78, 92, and 88; score 59 is filtered out.
2. `mapToInt(Student::score)` creates an `IntStream` from the `int score` field without creating an intermediate `Stream<Integer>`.
3. `summaryStatistics()` computes count, sum, min, max, and average in **the same pipeline**.
4. We receive a single statistics object; there is no need to manually maintain `total`, `min`, and `max` variables outside the Stream.

`record` syntax has been stable since Java 16, so this example targets Java 17+. The `filter`, `mapToInt`, and `summaryStatistics` APIs have existed since Java 8 and are not deprecated.

If the data is already `long[]`/`double[]`, use `Arrays.stream(...)`. If it is `List<Long>`/`List<Double>`, use `mapToLong(Long::longValue)` or `mapToDouble(Double::doubleValue)` respectively. Do not accidentally call `map(...)` to map wrappers and expect `sum()` on `Stream<T>`: `sum()` exists only on primitive streams.

## 9. Integer Overflow: `IntStream.sum()` vs. `IntSummaryStatistics.getSum()`

`int` in Java ranges from -2,147,483,648 to 2,147,483,647. When a sum exceeds this range, `int` addition wraps around according to Java integer arithmetic rules; `sum()` does not throw an exception to warn you. Converting to `long` **before** reduction is a common technique when summing many `int` values.

Save `PrimitiveOverflowDemo.java`:

```java
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveOverflowDemo {
    public static void main(String[] args) {
        int wrapped = IntStream.of(Integer.MAX_VALUE, 1).sum();

        long statsSum = IntStream.of(Integer.MAX_VALUE, 1)
                .summaryStatistics().getSum();

        long widened = IntStream.of(Integer.MAX_VALUE, 1)
                .asLongStream().sum();

        long longWrapped = LongStream.of(Long.MAX_VALUE, 1L).sum();

        System.out.println("intSum = " + wrapped);
        System.out.println("statsSum = " + statsSum);
        System.out.println("longSum = " + widened);
        System.out.println("longOverflow = " + longWrapped);
    }
}
```

```bash
javac PrimitiveOverflowDemo.java
java PrimitiveOverflowDemo
```

```text
intSum = -2147483648
statsSum = 2147483648
longSum = 2147483648
longOverflow = -9223372036854775808
```

Three conclusions from the example:

- `IntStream.sum()` returns `int`, so it overflowed.
- `IntSummaryStatistics.getSum()` accumulates `int` into a `long` state, and `asLongStream().sum()` widens elements to `long` before adding; both yield the exact `2_147_483_648L` in this case.
- `long` also has limits and can still overflow. If a sum risks exceeding `Long.MAX_VALUE`, consider `BigInteger`, overflow-checked addition (`Math.addExact`), or explicit boundary controls.

Do not assume every statistic in `IntSummaryStatistics` is "completely overflow-proof": the API does not check `count`/`sum` for overflow. Additionally, `double` arithmetic exhibits different error modes, analyzed in the next section.

A practical example: `IntStream.rangeClosed(1, 1_000_000).sum()` exceeds the `int` limit. Use `IntStream.rangeClosed(1, 1_000_000).asLongStream().sum()` if you want `500_000_500_000L`.

## 10. `double` Precision, `NaN`, and Infinity

`DoubleStream` processes IEEE 754 `double` values. Many decimal numbers, such as `0.1`, cannot be represented with absolute precision in binary. Therefore:

- Floating-point sums/averages may have **rounding errors**. Do not compare results using strict equality when business logic allows tolerance.
- `DoubleStream.sum()` and `DoubleSummaryStatistics.getSum()` may use compensated summation to improve accuracy, but **do not guarantee exact decimal results**.
- Grouping/summation order, especially in parallel streams, can affect the low-order bits of the result. Do not rely on two different reduction strategies producing the exact same bit pattern.
- If `Double.NaN` is present, the sum can become `NaN`; `DoubleSummaryStatistics` handles min/max with `NaN` according to the API contract. With positive/negative infinities, sum/average may be infinity or `NaN`.
- `+0.0` and `-0.0` are floating-point values with special properties. `DoubleSummaryStatistics.getMin()/getMax()` distinguish zero signs using `Double.compare` rules; do not infer behavior from simple `<`/`>` comparisons alone.

Example with finite data and easily verifiable output; save `PrimitiveDoubleDemo.java`:

```java
import java.util.DoubleSummaryStatistics;
import java.util.stream.DoubleStream;

public class PrimitiveDoubleDemo {
    public static void main(String[] args) {
        DoubleSummaryStatistics stats = DoubleStream
                .of(2.0, 4.0, 6.0, 8.0)
                .summaryStatistics();

        System.out.println("count = " + stats.getCount());
        System.out.println("sum = " + stats.getSum());
        System.out.println("average = " + stats.getAverage());
        System.out.println("min = " + stats.getMin());
        System.out.println("max = " + stats.getMax());
        System.out.println("emptyAverage = " +
                DoubleStream.empty().average().isPresent());
    }
}
```

```bash
javac PrimitiveDoubleDemo.java
java PrimitiveDoubleDemo
```

```text
count = 4
sum = 20.0
average = 5.0
min = 2.0
max = 8.0
emptyAverage = false
```

For financial problems requiring exact decimal arithmetic, it is usually better to use `BigDecimal` on an object stream or represent totals as `long` in minor units. `BigDecimal` has no primitive stream; design a custom reduction such as `stream.map(Order::amount).reduce(BigDecimal.ZERO, BigDecimal::add)` when `amount` is a valid `BigDecimal`. Do not automatically round data before each addition without an explicit business rule.

## 11. `average()` with `LongStream`: Floating-Point Type and Precision

`LongStream.average()` returns `OptionalDouble`, not `OptionalLong`. Reason: the average of integers may not be an integer. However, `double` only stores about **53 bits of integer precision**; for very large `long` values, representing the average can lose low-order digits.

Example computing the average of moderate traffic counts:

```java
double average = java.util.stream.LongStream
        .of(5L, 10L, 15L)
        .average()
        .orElseThrow();
```

*This statement goes inside a method; `average` receives `10.0`.* If you need a result **exact to the smallest unit** or with a specific rounding rule, compute a wide-enough sum and count and divide appropriately (e.g., `BigDecimal` with a chosen `RoundingMode`), rather than assuming `OptionalDouble` preserves every digit of `long`.

Furthermore, `average()` computes the mean **of the elements remaining after `filter`/`map` steps**, not over the original source size. If no element matches the filter, `OptionalDouble` is empty.

## 12. Comparison with `Collectors.summarizingInt/Long/Double`

Sometimes you already have a `Stream<Student>` and want statistics without **necessarily converting** to `IntStream`. Java provides these collectors:

- `Collectors.summarizingInt(ToIntFunction<T>)` → `IntSummaryStatistics`
- `Collectors.summarizingLong(ToLongFunction<T>)` → `LongSummaryStatistics`
- `Collectors.summarizingDouble(ToDoubleFunction<T>)` → `DoubleSummaryStatistics`

These have also existed since Java 8 and remain supported. The difference is **where the numeric extraction happens**:

```java
IntSummaryStatistics a = students.stream()
        .mapToInt(Student::score)
        .summaryStatistics();

IntSummaryStatistics b = students.stream()
        .collect(java.util.stream.Collectors.summarizingInt(Student::score));
```

*This snippet builds on `Student` and `students` defined in the program in section 8.* Both compute statistics on the `score` field. The first creates a primitive stream; the second collects directly from the object stream. Collectors are especially useful as downstream collectors in `groupingBy`, such as summarizing scores per classroom.

Complete program example using a collector; save `CollectorSummaryDemo.java`:

```java
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class CollectorSummaryDemo {
    record Student(String classroom, int score) {}

    public static void main(String[] args) {
        List<Student> students = List.of(
                new Student("A", 80),
                new Student("A", 100),
                new Student("B", 70)
        );

        Map<String, IntSummaryStatistics> byClass =
                students.stream().collect(
                        Collectors.groupingBy(
                                Student::classroom,
                                TreeMap::new,
                                Collectors.summarizingInt(Student::score)
                        )
                );

        byClass.forEach((name, stats) ->
                System.out.println(name + ": count=" + stats.getCount()
                        + ", sum=" + stats.getSum()
                        + ", average=" + stats.getAverage()));
    }
}
```

```bash
javac CollectorSummaryDemo.java
java CollectorSummaryDemo
```

```text
A: count=2, sum=180, average=90.0
B: count=1, sum=70, average=70.0
```

`TreeMap::new` orders output by keys `A` then `B`. When only overall statistics are needed, `mapToInt(...).summaryStatistics()` is usually more direct. When **per-group statistics** are needed, `groupingBy(..., summarizingInt(...))` avoids manually iterating each `List` after grouping.

## 13. Parallel Streams and Numeric Aggregation

`sum`, `average`, and `summaryStatistics` are terminal reductions designed by the Stream library to work on both sequential and parallel streams:

```java
long result = java.util.stream.IntStream
        .rangeClosed(1, 1_000_000)
        .parallel()
        .asLongStream()
        .sum();
```

*This is a standalone expression inside a method; `result` is `500_000_500_000L`.* For non-overflowing integers, splitting into subranges and summing partial results has the same semantics. Here we convert to `LongStream` to prevent `int` overflow.

What not to do:

```java
// Broken design in parallel: multiple threads updating a shared mutable variable.
// int[] total = {0};
// values.parallelStream().forEach(x -> total[0] += x);
```

The snippet above illustrates a **design bug**: `total[0] += x` is not atomic, so updates can be lost. Use `sum()` or `summaryStatistics()` so the library executes the reduction according to contract.

`IntSummaryStatistics`/`LongSummaryStatistics`/`DoubleSummaryStatistics` instances are **not inherently thread-safe** if shared manually by the caller for concurrent `accept(...)` calls. However, calling `parallelStream().collect(Collectors.summarizingInt(...))` is valid because the collector and splitting/combining machinery ensure correctness; do not infer from this that the same statistics instance can be freely mutated across threads.

`parallel()` is not automatically faster. For small sequences or cheap pipelines, splitting, scheduling, and combining overhead can outweigh benefits. Benchmark with realistic data, and consider floating-point sensitivity to summation order.

## 14. Common Misconceptions

| Situation | Correct understanding/fix |
| --- | --- |
| Calling `sum()` then `average()` on the **same Stream** | Stream is already consumed; create a new Stream or call `summaryStatistics()` once |
| Thinking `IntStream.sum()` returns `long` | It returns `int`; call `asLongStream()` before summing when needed |
| Thinking `summaryStatistics().getSum()` always prevents overflow | `IntSummaryStatistics` uses `long` for the sum, but `long` still has bounds |
| Calling `average().getAsDouble()` when data can be empty | Use `isPresent`/`orElse` or an explicit policy |
| Using `stats.getMin()` when count = 0 | That is a sentinel, not a real minimum |
| Calling `Collectors.summarizingInt` as a method on `IntStream` | The collector is for `Stream<T>.collect(...)`; primitive streams have `summaryStatistics()` |
| Expecting monetary accuracy from `DoubleStream.sum()` | Use `long` minor units or `BigDecimal` per business rules |
| Using `peek` with side effects to count/sum | Use a terminal reduction; `peek` is an intermediate operation with no guarantee side effects always run |
| Calling `map(Integer::valueOf)` and expecting `sum()` | `map` returns an object stream; use `mapToInt` or a primitive stream source |
| Trying to divide `int`/`long` by 2 to get an exact `average` | `average` returns `OptionalDouble`; consider rounding rules or big-number arithmetic when needed |

Separate the **result type of the operation** from the **element type of the Stream**. For integers, counts and averages often need wider types than the input data; for floating-point numbers, consider precision and special values.

## 15. Exercises with Runnable Solutions

### Exercise 1. Statistics on Qualifying Sales

Given sales figures `[10, 20, 40, 50, 5]`, keep only amounts of `10` or more and compute `count`, `sum`, `min`, `max`, and `average` using exactly **one `summaryStatistics()` call**. Explain why taking count from the statistics object is more appropriate than using the original array's length.

### Exercise 2. Average of an Empty Stream

Explain why `IntStream.empty().average()` differs from `IntStream.empty().summaryStatistics().getAverage()` in its ability to detect empty data.

### Exercise 3. Safe Sum Exceeding `int`

Compute the sum from 1 to 100,000 using `IntStream.rangeClosed(...)`, then widen to the appropriate type to preserve the exact result. Why is merely casting the result `(long) intStream.sum()` insufficient?

Save the solution in `PrimitivePractice.java`:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.OptionalDouble;
import java.util.stream.IntStream;

public class PrimitivePractice {
    public static void main(String[] args) {
        int[] sales = {10, 20, 40, 50, 5};

        IntSummaryStatistics stats = Arrays.stream(sales)
                .filter(value -> value >= 10)
                .summaryStatistics();

        OptionalDouble emptyAverage = IntStream.empty().average();

        long oneToHundredThousand = IntStream
                .rangeClosed(1, 100_000)
                .asLongStream()
                .sum();

        System.out.println("count = " + stats.getCount());
        System.out.println("sum = " + stats.getSum());
        System.out.println("min = " + stats.getMin());
        System.out.println("max = " + stats.getMax());
        System.out.println("average = " + stats.getAverage());
        System.out.println("emptyPresent = " + emptyAverage.isPresent());
        System.out.println("rangeSum = " + oneToHundredThousand);
    }
}
```

```bash
javac PrimitivePractice.java
java PrimitivePractice
```

```text
count = 4
sum = 120
min = 10
max = 50
average = 30.0
emptyPresent = false
rangeSum = 5000050000
```

Answer 1: after `filter`, only 4 entries remain, so count comes from the statistics object (not the original array length of 5). Answer 2: `OptionalDouble.empty()` explicitly indicates "no average", whereas `getAverage()` on empty stats returns `0.0` and requires checking `getCount() == 0` to detect emptiness. Answer 3: convert `int` to `long` **before summing** via `asLongStream()`; once `int` `sum` overflows, casting afterward cannot recover the sum.

## 16. Application Checklist

- Do I need only the sum, the average, or all of count/min/max/sum/average simultaneously?
- Did I pick the right stream: `IntStream`, `LongStream`, or `DoubleStream`?
- If starting from `Stream<T>`, did I use `mapToInt`/`mapToLong`/`mapToDouble` with the proper type?
- Can the Stream be empty after `filter`? Did I handle `OptionalDouble` and statistics sentinels?
- Can the sum exceed `int`/`long` limits? Should I widen **before** reduction or use big numbers?
- Does `double` data involve `NaN`/infinities/rounding errors and business rounding rules?
- Did I avoid reusing a Stream after a terminal operation?
- Do I need per-group statistics using `Collectors.summarizingInt/Long/Double`?
- Is there a real benefit to `parallel`, and did I avoid side effects and mutable shared state?

## 17. Official APIs Still Applicable

- Oracle Java SE 26, `IntStream`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html
- Oracle Java SE 26, `LongStream`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html
- Oracle Java SE 26, `DoubleStream`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html
- Oracle Java SE 26, `IntSummaryStatistics`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IntSummaryStatistics.html
- Oracle Java SE 26, `LongSummaryStatistics`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/LongSummaryStatistics.html
- Oracle Java SE 26, `DoubleSummaryStatistics`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/DoubleSummaryStatistics.html
- Oracle Java SE 26, `Collectors`, `summarizingInt/Long/Double` family: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html

**Key takeaway:** `sum()` computes totals, `average()` returns `OptionalDouble` to represent the possibility of an empty Stream, and `summaryStatistics()` aggregates multiple metrics in a single pass. Choosing the right numeric type and understanding overflow/precision matters more than shortening syntax.
