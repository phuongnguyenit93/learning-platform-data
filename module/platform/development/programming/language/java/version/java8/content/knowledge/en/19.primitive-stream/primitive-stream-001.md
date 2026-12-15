# IntStream, LongStream, and DoubleStream in Java

**Parent topic:** Primitive Stream. This article explains the three primitive streams still fully supported in modern Java: `IntStream`, `LongStream`, and `DoubleStream`. They were introduced in Java 8; the Java examples run on JDK 17 and later. Methods added in later versions are explicitly noted so they are not confused with the Java 8 API.

## 1. What Is a Primitive Stream and Why Is It Needed?

`Stream<T>` is a stream of references to objects of type `T`. Generics cannot accept primitive types such as `int`, `long`, or `double`; therefore, `Stream<Integer>` is not `IntStream`. Java has three specializations that work directly with primitive numbers:

| Stream | Element type | Corresponding wrapper type | Typical use |
| --- | --- | --- | --- |
| `IntStream` | `int` | `Integer` | Scores, counts, element indices |
| `LongStream` | `long` | `Long` | Large counts, integer timestamps, sums exceeding the `int` range |
| `DoubleStream` | `double` | `Double` | Measurements, floating-point statistics, averages |

All three reside in `java.util.stream`, extend `BaseStream`, and preserve the Stream API pipeline model: **source → intermediate operations → terminal operation**. Methods such as `filter`, `map`, `sorted`, and `limit` are typically lazy; they perform work when a terminal operation such as `sum`, `average`, `count`, or `toArray` is invoked.

**Benefits:** reduces the need for boxing (`int` → `Integer`) and unboxing (`Integer` → `int`) in numeric pipelines; provides built-in specialized terminal operations such as `sum()`, `average()`, and `summaryStatistics()`. However, actual performance depends on data and the JVM/JIT; do not conclude that primitive streams are always faster than a `for` loop without benchmarking.

There is no `FloatStream`, `ByteStream`, or `BooleanStream` in the Java Stream API. For `byte`, `short`, and `char`, many arithmetic operations can use `IntStream`; `float` can be widened to `double` if business requirements allow it, or other structures can be used when type/precision must be preserved.

**Lifecycle rule:** like object streams, a primitive stream is consumed **only once**. Calling `sum()` and then `average()` on the same stream instance is invalid; to compute two independent operations, recreate the stream from the source or use `summaryStatistics()` in a single pass.

## 2. Creating Primitive Streams

### 2.1. Common Sources

| Creation method | `IntStream` | `LongStream` | `DoubleStream` |
| --- | --- | --- | --- |
| Known values | `IntStream.of(1, 2, 3)` | `LongStream.of(1L, 2L)` | `DoubleStream.of(1.5, 2.5)` |
| Empty | `IntStream.empty()` | `LongStream.empty()` | `DoubleStream.empty()` |
| Primitive array | `Arrays.stream(int[])` | `Arrays.stream(long[])` | `Arrays.stream(double[])` |
| Builder | `IntStream.builder()` | `LongStream.builder()` | `DoubleStream.builder()` |
| Iterate from seed | `IntStream.iterate(seed, op)` | `LongStream.iterate(seed, op)` | `DoubleStream.iterate(seed, op)` |
| From supplier | `IntStream.generate(supplier)` | `LongStream.generate(supplier)` | `DoubleStream.generate(supplier)` |

For example, `IntStream.generate(() -> 1).limit(3)` generates three 1s. `iterate(seed, next)` and `generate(...)` can produce infinite streams; before `sum`, `toArray`, or `forEach` that require traversing all elements, an appropriate limit or stopping condition must be applied.

Since Java 9, `iterate(seed, hasNext, next)` was added to create finite sequences by condition; `takeWhile` and `dropWhile` also exist since Java 9. These are APIs still applicable today, though they were not in the original Java 8 release.

### 2.2. Integer Ranges: `range` and `rangeClosed`

`IntStream` and `LongStream` support:

- `range(startInclusive, endExclusive)`: includes from start **up to before** end.
- `rangeClosed(startInclusive, endInclusive)`: includes **both** start and end when start is not greater than end.
- `DoubleStream` **does not have** these two `range` factories. When a stepped sequence of floating-point numbers is needed, you can generate an index sequence with `IntStream.range(...)` and map it to `double`, while accounting for rounding errors.

Example:

```java
IntStream.range(2, 6).toArray();       // [2, 3, 4, 5]
IntStream.rangeClosed(2, 6).toArray(); // [2, 3, 4, 5, 6]
LongStream.range(0L, 3L).toArray();    // [0, 1, 2]
```

The three lines above are **illustrative snippets inside a method**, requiring imports for `IntStream` and `LongStream`. The comment results describe the returned arrays. If you only need the sum or count of a very large range, do not call `toArray()` to load every element into memory.

### 2.3. Primitive Streams from Objects

When the source is a `List<Order>`, use `mapToInt(Order::quantity)`, `mapToLong(Order::amount)`, or `mapToDouble(Order::weight)` after `list.stream()`. The methods `String.chars()` and `String.codePoints()` also return an `IntStream`, but they differ in Unicode handling: `chars()` produces UTF-16 code units, whereas `codePoints()` produces Unicode code points. A supplementary character outside the BMP occupies two UTF-16 units, so element counts can differ.

## 3. Intermediate Operations: Similar Pattern with Specialized Functional Interfaces

| Task | `IntStream` | Notes |
| --- | --- | --- |
| Filter elements | `filter(n -> n % 2 == 0)` | Accepts `IntPredicate` |
| Transform same type | `map(n -> n * 2)` | Accepts `IntUnaryOperator`, returns `IntStream` |
| One to many | `flatMap(n -> IntStream.of(n, -n))` | Function produces `IntStream` |
| Remove duplicates | `distinct()` | Keeps distinct values |
| Sort | `sorted()` | In natural numeric order |
| Limit/skip | `limit(10)`, `skip(10)` | Used for slicing |
| Prefix handling | `takeWhile(...)`, `dropWhile(...)` | Available since Java 9 |
| Map to object | `mapToObj(n -> "id-" + n)` | Returns `Stream<String>` |
| Boxing | `boxed()` | Returns `Stream<Integer>` |

`LongStream` and `DoubleStream` have corresponding operations using `LongPredicate`, `DoublePredicate`, `LongUnaryOperator`, `DoubleUnaryOperator`, `LongConsumer`, and `DoubleConsumer`. Do not confuse `IntStream.map` with `Stream<T>.map`: `IntStream.map` **only** returns `IntStream`; when you want to produce objects, call `mapToObj`, and when you want to convert to another primitive numeric type, call `mapToLong` or `mapToDouble`.

Typical lambdas should be **stateless** and **non-interfering**: do not modify the source collection being traversed and avoid side effects on shared state. `peek` is primarily useful for debugging observation, not as a mechanism guaranteed to execute business logic on every element.

## 4. Terminal Operations and Return Types

| Method | `IntStream` | `LongStream` | `DoubleStream` |
| --- | --- | --- | --- |
| `sum()` | `int` | `long` | `double` |
| `average()` | `OptionalDouble` | `OptionalDouble` | `OptionalDouble` |
| `count()` | `long` | `long` | `long` |
| `min()`/`max()` | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| `findFirst()`/`findAny()` | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| `summaryStatistics()` | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` |
| `toArray()` | `int[]` | `long[]` | `double[]` |

`sum()` on an empty stream returns the zero of the corresponding type, whereas `average()`, `min()`, `max()`, and `findFirst()` return an empty Optional when there is no result. Use `isPresent`, `ifPresent`, `orElse`, or `orElseThrow` depending on business policy. Do not conflate "no value" with "a valid value equal to 0".

`summaryStatistics()` computes count, min, max, sum, and average in a single pass. When multiple metrics from the same source are needed, this is usually clearer than calling `sum()` and then `average()` on a stream that has already been consumed.

In addition to numeric operations, all three support `reduce`, `anyMatch`, `allMatch`, `noneMatch`, `forEach`, and `forEachOrdered`. The `collect(supplier, accumulator, combiner)` method on primitive streams uses specialized parameter types; **do not** call `IntStream.collect(Collectors.toList())` directly. If you need a generic `Collector`, use `boxed()` or `mapToObj(...)` to obtain a `Stream<T>`.

## 5. Complete Java Example: Integers, Large Integers, and Floating-Point Numbers

Create the file **`PrimitiveStreamsDemo.java`**:

```java
import java.util.Arrays;
import java.util.stream.Collectors;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveStreamsDemo {
    public static void main(String[] args) {
        int[] scores = {12, 8, 17, 3, 8};

        int oddSum = Arrays.stream(scores)
                .filter(n -> n % 2 != 0)
                .sum();

        int[] sortedUnique = Arrays.stream(scores)
                .distinct()
                .sorted()
                .toArray();

        double average = Arrays.stream(scores)
                .average()
                .orElseThrow();

        System.out.println("Odd sum: " + oddSum);
        System.out.println("Sorted unique: "
                + Arrays.toString(sortedUnique));
        System.out.println("Average: " + average);

        System.out.println("Range: "
                + Arrays.toString(IntStream.range(2, 6).toArray()));
        System.out.println("Closed: "
                + Arrays.toString(IntStream.rangeClosed(2, 6).toArray()));

        long longSum = LongStream.of(
                3_000_000_000L, 4_000_000_000L).sum();
        System.out.println("Long sum: " + longSum);

        double doubleAverage = DoubleStream.of(1.5, 2.0, 2.5)
                .average()
                .orElseThrow();
        System.out.println("Double average: " + doubleAverage);

        String labels = IntStream.range(1, 4)
                .mapToObj(n -> "id-" + n)
                .collect(Collectors.joining(", "));
        System.out.println("Labels: " + labels);
    }
}
```

Run with JDK 17+:

```bash
javac --release 17 PrimitiveStreamsDemo.java
java PrimitiveStreamsDemo
```

**Exact stdout:**

```text
Odd sum: 20
Sorted unique: [3, 8, 12, 17]
Average: 9.6
Range: [2, 3, 4, 5]
Closed: [2, 3, 4, 5, 6]
Long sum: 7000000000
Double average: 2.0
Labels: id-1, id-2, id-3
```

Explanation:

1. Each computation from `scores` creates a new stream via `Arrays.stream(scores)`. Do not invoke two terminal operations on the same stream instance.
2. Filtering odd numbers in `12, 8, 17, 3, 8` leaves only 17 and 3, summing to 20; `distinct().sorted()` produces `3, 8, 12, 17`.
3. The average of the scores is 48/5 = 9.6; `average()` returns `OptionalDouble`, so in this non-empty source example `orElseThrow()` can be used.
4. `IntStream.range(2,6)` excludes bound 6; `rangeClosed(2,6)` includes 6.
5. Both 3 billion and 4 billion fit in `long`, and their sum exceeds the `int` range; include the `L` suffix for large numeric literals.
6. `mapToObj` converts primitive `int` values to `String` so the `joining` collector can be used.

## 6. Converting Between Primitive Streams and Object Streams

| From | To | Method |
| --- | --- | --- |
| `Stream<T>` | `IntStream` | `mapToInt(ToIntFunction<T>)` |
| `Stream<T>` | `LongStream` | `mapToLong(ToLongFunction<T>)` |
| `Stream<T>` | `DoubleStream` | `mapToDouble(ToDoubleFunction<T>)` |
| `IntStream` | `Stream<Integer>` | `boxed()` |
| `LongStream` | `Stream<Long>` | `boxed()` |
| `DoubleStream` | `Stream<Double>` | `boxed()` |
| `IntStream` | `Stream<R>` | `mapToObj(IntFunction<R>)` |
| `LongStream`/`DoubleStream` | `Stream<R>` | `mapToObj(...)` |
| `IntStream` | `LongStream` | `asLongStream()` or `mapToLong(...)` |
| `IntStream` | `DoubleStream` | `asDoubleStream()` or `mapToDouble(...)` |
| `LongStream` | `DoubleStream` | `asDoubleStream()` or `mapToDouble(...)` |
| `LongStream`/`DoubleStream` | `IntStream` | `mapToInt(...)` with an appropriate conversion rule |

`Stream<Integer>.map(i -> i)` still returns `Stream<Integer>`. To sum using `IntStream`, use `mapToInt(Integer::intValue)`. When real data contains `null`, unboxing via `Integer::intValue` throws `NullPointerException`; handle missing data before converting.

Create the file **`PrimitiveConversionsDemo.java`**:

```java
import java.util.List;
import java.util.stream.IntStream;

public class PrimitiveConversionsDemo {
    public static void main(String[] args) {
        List<Integer> values = List.of(2, 4, 6);

        int total = values.stream()
                .mapToInt(Integer::intValue)
                .sum();

        List<Integer> boxed = IntStream.rangeClosed(1, 3)
                .boxed()
                .toList();

        System.out.println("Unboxed sum: " + total);
        System.out.println("Boxed list: " + boxed);
    }
}
```

Run `javac --release 17 PrimitiveConversionsDemo.java` and `java PrimitiveConversionsDemo`:

```text
Unboxed sum: 12
Boxed list: [1, 2, 3]
```

`boxed()` creates `Integer` wrappers at the boundary where an object collection is needed. `Stream.toList()` exists since Java 16 and returns an unmodifiable list; if you need a mutable `ArrayList`, use `boxed().collect(Collectors.toCollection(ArrayList::new))` with appropriate imports.

### 6.1. Numeric Conversions Do Not Always Preserve Data

- `IntStream.asLongStream()` widens `int` to `long`, preserving every value.
- `IntStream.asDoubleStream()` represents every `int` value exactly in `double`.
- `LongStream.asDoubleStream()` can lose precision when `long` is large (beyond the range of consecutive integers exactly representable in `double`, around `2^53`). Do not use this conversion for IDs or values requiring exact bit-level fidelity.
- `DoubleStream.mapToInt(x -> (int) x)` is not rounding: Java casting truncates the fractional part toward 0, converts `NaN` to 0, and saturates finite values outside the `int` range to the bounds. Choose an explicit rounding/rejection policy when needed.
- Converting financial figures that require exact decimal precision to `double` can introduce errors; consider `BigDecimal` or integer minor units combined with overflow checks.

## 7. Business Example: Total Units, Revenue, and Average Weight

Primitive streams are frequently useful with lists of records/entities and summation/measurement operations.

Create the file **`PrimitiveBusinessDemo.java`**:

```java
import java.util.List;

public class PrimitiveBusinessDemo {
    record OrderLine(int quantity, long unitPriceCents, double weightKg) {}

    public static void main(String[] args) {
        List<OrderLine> lines = List.of(
                new OrderLine(2, 1_250L, 1.25),
                new OrderLine(3, 2_000L, 1.75)
        );

        int units = lines.stream()
                .mapToInt(OrderLine::quantity)
                .sum();

        long revenueCents = lines.stream()
                .mapToLong(line -> line.quantity() * line.unitPriceCents())
                .sum();

        double averageWeight = lines.stream()
                .mapToDouble(OrderLine::weightKg)
                .average()
                .orElse(0.0);

        System.out.println("Units: " + units);
        System.out.println("Revenue cents: " + revenueCents);
        System.out.println("Average weight: " + averageWeight);
    }
}
```

Run `javac --release 17 PrimitiveBusinessDemo.java` and `java PrimitiveBusinessDemo`:

```text
Units: 5
Revenue cents: 8500
Average weight: 1.5
```

`mapToInt` extracts the `int` quantity, `mapToLong` computes `long` revenue, and `mapToDouble` extracts the floating-point measurements. `quantity() * unitPriceCents()` is promoted to `long` because one operand is `long`; even so, both `long` multiplication and addition can still overflow if values are very large. When strict overflow safety is required, use `Math.multiplyExact`/`Math.addExact` or design controlled arithmetic.

Each result is computed from a fresh `lines.stream()` because a stream cannot be reused.

## 8. Important Edge Cases

### 8.1. `int` Sum Overflow; Widen Before Adding

`IntStream.sum()` returns `int` and does not automatically widen to `long`. If an `int` sum exceeds the range, the result overflows according to Java integer arithmetic. `LongStream.sum()` also has the `long` limit; it only expands the value range rather than eliminating overflow.

Create the file **`PrimitiveEdgeCasesDemo.java`**:

```java
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveEdgeCasesDemo {
    public static void main(String[] args) {
        int overflowed = IntStream.of(Integer.MAX_VALUE, 1).sum();
        long widened = IntStream.of(Integer.MAX_VALUE, 1)
                .asLongStream()
                .sum();

        boolean hasAverage = IntStream.empty()
                .average()
                .isPresent();

        long exact = 9_007_199_254_740_993L;
        double rounded = LongStream.of(exact)
                .asDoubleStream()
                .findFirst()
                .orElseThrow();

        System.out.println("Int sum: " + overflowed);
        System.out.println("Long sum: " + widened);
        System.out.println("Empty average present: " + hasAverage);
        System.out.println("Long precision kept: "
                + ((long) rounded == exact));
    }
}
```

Run:

```bash
javac --release 17 PrimitiveEdgeCasesDemo.java
java PrimitiveEdgeCasesDemo
```

Stdout:

```text
Int sum: -2147483648
Long sum: 2147483648
Empty average present: false
Long precision kept: false
```

The two sums use two independent streams; `asLongStream()` widens **before** summing. `OptionalDouble.empty()` distinguishes an empty set from an actual average of 0. The final comparison demonstrates that when a `long` integer exceeds `2^53`, converting to `double` can lose precision bits that cannot be recovered by casting back.

### 8.2. `double`, NaN, and Signed Zeros

`DoubleStream` is based on IEEE 754 `double`:

- Most decimal fractions cannot be stored exactly in binary representation; addition can yield approximate values. `DoubleStream.sum()` may use techniques to improve accuracy, but it is still governed by floating-point rules; do not assume all floating-point results can be compared with `==`.
- Summation order can affect the result. With parallel processing, floating-point reductions may produce slight differences in low-order bits; choose a tolerance or exact algorithm suitable for the business domain.
- `DoubleStream.min()` and `max()` return `NaN` if any `NaN` is present per the API contract; they treat `-0.0` as less than `+0.0`.
- `DoubleStream.distinct()` treats `NaN` values as equal when deduplicating, whereas `-0.0` and `+0.0` are two distinct values according to `Double.compare`.
- Data containing `Infinity`, `-Infinity`, or `NaN` must be explicitly checked before aggregating metrics; `average()` or `summaryStatistics()` is no substitute for defining a missing/invalid-data policy.
- Monetary/currency values requiring exact decimal rounding rules should use `BigDecimal` or integer minor units rather than ordinary `double`.

### 8.3. Empty Streams and Specialized Optionals

`IntStream.empty().sum()` returns 0, whereas `IntStream.empty().average()` returns `OptionalDouble.empty()`. `IntStream.empty().findFirst()` returns `OptionalInt.empty()`; `LongStream.empty().max()` is `OptionalLong.empty()`. Do not call `getAsInt/getAsLong/getAsDouble` when the Optional is empty. `orElse(0)` is simple, but it can mask the case where the source has no data; choose defaults according to business logic.

## 9. Choosing the Right Tool for the Requirement

| Requirement | Consider | Notes |
| --- | --- | --- |
| Scores, counting/computing within `int` range | `IntStream` | `sum()` can still overflow |
| Summing `int` values exceeding the `int` limit | `IntStream.asLongStream().sum()` | Widen each element before the terminal operation |
| Large counts, arithmetic on `long` integers | `LongStream` | Check for `long` overflow |
| Measurements and floating-point averages | `DoubleStream` | Account for rounding error, NaN, Infinity |
| Generating an integer index sequence | `IntStream.range` or `LongStream.range` | Distinguish end-exclusive vs. end-inclusive |
| Creating `List<Integer>` from integers | `IntStream.boxed()` then `toList/collect` | Box at the point where objects are needed |
| Creating entities/strings from integers | `mapToObj(...)` | Returns `Stream<R>` |
| Multiple metrics from the same source | `summaryStatistics()` | Single consumption pass |
| Monetary calculations requiring decimal precision | `BigDecimal` or integer minor units | Do not rely on `double` for exactness |

`IntStream.average()` and `LongStream.average()` both return `OptionalDouble`, so there is **no need** to convert the entire stream to `DoubleStream` solely to compute an average.

## 10. Ordering, Parallelism, and Performance

- `parallel()` can split work, but it is not guaranteed to be faster; small sources, cheap operations, or high coordination overhead can make parallel slower than sequential. Benchmark with realistic data.
- For streams with an encounter order, `forEachOrdered` preserves order per the API contract; `forEach` in parallel does not guarantee output order. This applies to both primitive and object streams.
- Lambdas in `map`, `filter`, and reduction operations should be stateless and non-interfering. Do not mutate an `ArrayList` or shared plain counter inside `parallel().forEach(...)`, as this can introduce data races.
- `boxed()` converts to an object stream and creates wrappers; generally delay conversion until the downstream API actually requires objects.
- A primitive stream is not an "automatically vectorized array" and comes with no specific performance guarantees; the JDK may optimize depending on the pipeline. For simple logic or multi-index random access, a traditional loop is sometimes clearer and more appropriate.

## 11. Common Mistakes and How to Avoid Them

1. **Calling `Stream<Integer>.sum()`:** no such method exists; use `mapToInt(Integer::intValue).sum()` or an appropriate numeric collector.
2. **Assuming `Stream<Integer>` equals `IntStream`:** wrappers differ from primitives, and method signatures/terminal operations differ.
3. **Calling `IntStream.map(...)` to create `String`:** `map` preserves the `int` type; use `mapToObj`.
4. **Forgetting the `L` suffix on large literals:** integer values exceeding the `int` range require valid `long` literals or expressions.
5. **Confusing `range` with `rangeClosed`:** one excludes the end bound, the other includes it.
6. **Reusing a stream:** after `sum` or `average`, create a new stream if another result is needed.
7. **Creating an infinite stream then calling a full-traversal terminal operation:** use `limit` or a bounded iterative sequence.
8. **Assuming `sum` automatically prevents overflow:** widen `int` to `long` before summing, and check cases that might exceed `long`.
9. **Not handling empty Optionals:** `average`, `min`, `max`, and `findFirst` may have no result.
10. **Confusing casting `double` to `int` with rounding:** casting truncates the fractional part toward 0 and has specific rules for NaN and out-of-range values.
11. **Using `asDoubleStream` to pass `long` values requiring exactness:** this can lose precision; unsuitable for large identifiers.
12. **Using `DoubleStream` for accounting decimal calculations:** adopt `BigDecimal` or integer minor units when exactness is required.
13. **Passing `Collectors.toList()` directly to `IntStream`:** use `boxed()`/`mapToObj` first, or use `toArray()` if a primitive array is needed.
14. **Assuming `forEach` preserves order in parallel:** choose `forEachOrdered` when strictly needed, or let terminal reductions manage ordering safely.
15. **Assuming primitive streams are always faster:** measure with appropriate benchmarks; avoid unnecessary boxing, but do not optimize on guesswork.

## 12. Self-Check

1. What elements does `IntStream.range(3, 7)` contain? How does `rangeClosed(3, 7)` differ?
2. Why does `IntStream.of(Integer.MAX_VALUE, 1).sum()` not return the positive integer 2147483648?
3. Given a `List<Employee>` needing the average of `long` salaries: should you use `mapToLong(Employee::salary).average()` or `map(Employee::salary).average()`? Why?
4. What return types do `IntStream.empty().sum()` and `IntStream.empty().average()` produce, and why must they be distinguished?
5. When a `List<Integer>` is needed as an API return value, where in the pipeline should `boxed()` appear?
6. Why should very large `long` IDs not be converted to `double` and back?

**Suggested answers:** (1) 3–6 vs. 3–7; (2) `int` overflow, use `asLongStream().sum()`; (3) `mapToLong` returns `LongStream`, which has `average`; (4) 0 vs. `OptionalDouble.empty`; (5) at the end when objects are needed; (6) `double` does not represent all `long` values exactly.

**Key takeaway:** `IntStream`, `LongStream`, and `DoubleStream` are three specializations for primitive numbers that express numeric pipelines clearly and avoid unnecessary boxing. They still follow the Stream lifecycle: lazy at intermediate operations and single-use at terminal operations; choosing numeric types and handling overflow, empty results, and `double` precision must be driven by business requirements.

## Official API References Still Applicable

- `IntStream`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html
- `LongStream`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html
- `DoubleStream`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html
- `Stream<T>` and `mapToInt`/`mapToLong`/`mapToDouble`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html
- `BaseStream`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html
- `IntSummaryStatistics`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IntSummaryStatistics.html
