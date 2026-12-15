# Choosing a Primitive Stream Based on Source Data in Java

## 1. Objective

The Java Stream API has three specialized **primitive streams** for handling primitive numeric values:

- `IntStream` — elements of type `int`.
- `LongStream` — elements of type `long`.
- `DoubleStream` — elements of type `double`.

They have existed since Java 8 and remain supported in modern Java. When the data source or computation consists primarily of primitive numbers, these specialized streams generally reduce **boxing/unboxing** compared to `Stream<Integer>`, `Stream<Long>`, and `Stream<Double>`, while providing `sum()`, `average()`, `summaryStatistics()`, `min()`, `max()`, and `range(...)` on the appropriate types.

**Selection principle:** Start from the **actual data type of the source** and the **target output value range**, then pick the stream with the right representation and operations. Do not pick `IntStream` for all numbers merely for concise syntax; do not convert everything to `DoubleStream` solely to compute an average; do not replace `BigDecimal` with `double` when exact decimals are required.

| Data source / requirement | Recommended | Typical starting point | Reason |
| --- | --- | --- | --- |
| `int[]` array | `IntStream` | `Arrays.stream(ints)` | No boxing of array elements |
| `long[]` array | `LongStream` | `Arrays.stream(longs)` | Preserves values in the `long` range |
| `double[]` array | `DoubleStream` | `Arrays.stream(doubles)` | `double` floating-point arithmetic |
| `List<Integer>`, non-null | `IntStream` if primarily numeric | `list.stream().mapToInt(Integer::intValue)` | Unboxes at the boundary |
| `List<Long>`, non-null | `LongStream` | `list.stream().mapToLong(Long::longValue)` | Preserves `long` width |
| `List<Double>`, non-null | `DoubleStream` | `list.stream().mapToDouble(Double::doubleValue)` | `double` computation |
| List of objects with `int`, `long`, `double` fields | Choose stream matching the extracted field | `orders.stream().mapToLong(Order::cents)` | Computes over numeric field |
| Numeric strings to parse | `Stream<String>` then `mapToInt`/`mapToLong`/`mapToDouble` | `tokens.stream().mapToInt(Integer::parseInt)` | Separates parsing from source |
| Consecutive index sequence | `IntStream` or `LongStream` | `IntStream.range(0, n)` | Avoids allocating an array or list |
| Exact decimal currency or arbitrary-precision integers | `Stream<BigDecimal>` / `Stream<BigInteger>` | `amounts.stream()` | No corresponding primitive stream exists |
| Textual data needing object-level operations | `Stream<String>` | `names.stream()` | Primitive streams cannot replace reference types |

This article uses current APIs; complete examples target **Java 17+** (using `record`, available in modern Java). Primitive streams and most core conversions have been available since Java 8.

## 2. Why Is `Stream<Integer>` Not Equivalent in Performance to `IntStream`?

`Stream<Integer>` holds **references to `Integer` objects**; `IntStream` operates on primitive `int` values from the API perspective. When summing or averaging many elements, `IntStream` can avoid unnecessary intermediate boxing and unboxing.

Example:

```java
List<Integer> values = List.of(2, 3, 5);

// Stream<Integer>: involves boxing via Integer type.
int first = values.stream().reduce(0, Integer::sum);

// IntStream: after the unboxing boundary, processes primitive int.
int second = values.stream().mapToInt(Integer::intValue).sum();
```

Both approaches return `10` in this example. The snippet assumes `List` is imported and uses Java 17+. In simple cases, switching to primitive streams is not guaranteed to be faster across every JVM or dataset: benchmark appropriately when performance matters.

**Important limit:** Even when the source uses `int`, **the sum can exceed `int`**. `IntStream.sum()` returns `int` and does not automatically widen to `long`. When the sum requires greater width, convert early to `LongStream` before summing:

```java
long correct = java.util.stream.IntStream.of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum();
// 2147483648L
```

Do not use `IntStream.sum()` if the mathematical sum can exceed `int`. Conversely, `LongStream.sum()` can still overflow `long` on sufficiently large inputs; in such cases consider `Math.addExact`, `BigInteger`, or an appropriate business rule.

## 3. Primitive Array Sources: Use `Arrays.stream` / `XxxStream.of`

For `int[]`, `long[]`, and `double[]` arrays, `java.util.Arrays.stream` provides matching overloads returning primitive streams:

```java
int[] quantities = {2, 3, 5};
long[] visitCounts = {2_000_000_000L, 3_000_000_000L};
double[] weights = {1.25, 2.50, 3.75};

int totalQuantity = Arrays.stream(quantities).sum();        // 10
long totalVisits = Arrays.stream(visitCounts).sum();        // 5_000_000_000L
double totalWeight = Arrays.stream(weights).sum();          // 7.5
```

This illustrative snippet requires `import java.util.Arrays;` in a Java program.

Equivalent options when literal values are known upfront:

```java
IntStream numbers = IntStream.of(2, 3, 5);
LongStream visits = LongStream.of(2_000_000_000L, 3_000_000_000L);
DoubleStream measures = DoubleStream.of(1.25, 2.5, 3.75);
```

These are illustrative declarations requiring `import java.util.stream.*`. A Stream object can be consumed **only once**, so create a new Stream for each calculation or assertion.

**Common pitfall when using `Stream.of` with primitive arrays:**

```java
int[] source = {10, 20, 30};

long wrongCount = Stream.of(source).count();   // 1, because this is Stream<int[]>
long rightCount = Arrays.stream(source).count(); // 3
```

`Stream.of(source)` treats the entire `int[]` array as **a single object element**, because `int[]` is not `Integer[]`. It does not flatten into three numbers. Choose `Arrays.stream(source)` or `IntStream.of(source)`.

`Arrays.stream(ints, fromInclusive, toExclusive)` also lets you stream a slice of an array. Java validates the slice indices rather than silently clamping invalid bounds.

For `byte[]`, `short[]`, or `char[]`, **there are no** `Arrays.stream(...)` overloads returning `ByteStream`, `ShortStream`, or `CharStream`. Java defines only the three primitive streams `int`, `long`, and `double`. To process those other arrays, you can use `IntStream.range(0, array.length)` followed by `map(i -> array[i])`; for `byte`, decide whether values are signed or unsigned (e.g., `Byte.toUnsignedInt`).

## 4. Wrapper Collection Sources: Convert at a Clear Boundary

Java collections such as `List<Integer>` and `Set<Long>` hold wrapper objects because Java generics do not accept primitive type arguments. When numeric processing is needed, convert with the appropriate method:

```java
List<Integer> ages = List.of(18, 20, 21);
int ageSum = ages.stream().mapToInt(Integer::intValue).sum(); // 59

List<Long> bytesByFile = List.of(1_000L, 2_000L);
long totalBytes = bytesByFile.stream()
        .mapToLong(Long::longValue).sum(); // 3000

List<Double> measurements = List.of(1.5, 2.5);
double mean = measurements.stream()
        .mapToDouble(Double::doubleValue)
        .average()
        .orElseThrow(); // 2.0
```

This illustrative snippet requires `import java.util.*;` and targets Java 17+.

Corresponding APIs on `Stream<T>`:

| Method | Return type | When to use |
| --- | --- | --- |
| `mapToInt(ToIntFunction<? super T>)` | `IntStream` | `int` numeric fields, quantities, scores |
| `mapToLong(ToLongFunction<? super T>)` | `LongStream` | `long` values, durations, sizes, potentially large sums |
| `mapToDouble(ToDoubleFunction<? super T>)` | `DoubleStream` | Floating-point quantities and approximate calculations |

**Watch out for null:** `List.of(...)` since Java 9 forbids null elements; however, many other collections allow `null`. `Integer::intValue`, `Long::longValue`, and `Double::doubleValue` throw `NullPointerException` upon encountering null. Do not blindly discard null if it carries business meaning. Choose one of three policies: reject the data, skip intentionally, or substitute a documented fallback value.

Example of **skipping null under an explicit policy**:

```java
List<Integer> nullable = Arrays.asList(2, null, 3);

int total = nullable.stream()
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .sum(); // 5
```

If null means "not yet entered" or "corrupted data", raise an error or count missing entries before computing. `filter(Objects::nonNull)` is not a universal default.

## 5. Domain Object Sources: Choose by Field and Result Range

Consider a list of `Order` items containing a unit price in **cents** (`long`) and a quantity (`int`). We want the total amount:

```java
record Order(long unitPriceCents, int quantity) {}

List<Order> orders = List.of(
        new Order(1500L, 2),
        new Order(250L, 4)
);

long totalCents = orders.stream()
        .mapToLong(o -> Math.multiplyExact(
                o.unitPriceCents(), (long) o.quantity()))
        .reduce(0L, Math::addExact);
// 4000L
```

This is a **snippet ready to place into a Java 17+ program** with matching imports. `Order` is a Java record. We choose `LongStream` because the result domain is `long` integers (cents), whereas `int` might be too narrow for high transaction volumes.

`Math.multiplyExact` and `Math.addExact` catch `long` overflow with `ArithmeticException`; if the project must handle totals beyond `long`, adopt an appropriate big-number model. When the domain requires exact decimal values rather than integer cents, choose `BigDecimal` and `Stream<BigDecimal>`.

Choices based on field types:

```java
int itemCount = orders.stream()
        .mapToInt(Order::quantity)
        .sum();

long amountCents = orders.stream()
        .mapToLong(Order::unitPriceCents)
        .sum();
```

These two illustrative expressions compute **two different metrics**: total unit quantity and sum of **unit prices**, not total order revenue. Do not pick `mapToLong(Order::unitPriceCents).sum()` to compute revenue when quantity also needs to be multiplied.

When input is a `Map<K, Integer>`, traverse `entrySet().stream().mapToInt(Map.Entry::getValue)` to extract values; unboxing the returned `Integer` requires the same null policy as collections.

## 6. Numeric Range Sources: `range` and `rangeClosed`

To generate consecutive increasing integers without a pre-existing collection, use the factory methods:

```java
int sum1To4 = IntStream.range(1, 5).sum();      // 1+2+3+4 = 10
int sum1To5 = IntStream.rangeClosed(1, 5).sum(); // 1+2+3+4+5 = 15

long count = LongStream.range(0, 1_000_000L).count(); // 1_000_000L
```

| API | Start bound | End bound | Example input |
| --- | --- | --- | --- |
| `IntStream.range(a, b)` | Includes `a` | Excludes `b` | `range(1, 5)` yields `1,2,3,4` |
| `IntStream.rangeClosed(a, b)` | Includes `a` | Includes `b` | `rangeClosed(1, 5)` yields `1,2,3,4,5` |
| `LongStream.range(a, b)` | Includes `a` | Excludes `b` | When bounds or indices require `long` |
| `LongStream.rangeClosed(a, b)` | Includes both | Includes both | Closed `long` interval |

**There is no** standard `DoubleStream.range(...)`: floating-point sequences with arbitrary step sizes suffer rounding issues. When indices are genuinely needed to compute floating-point values, generate `IntStream.range(...)` followed by `mapToDouble(i -> ...)`, with clearly defined precision and bounds.

For very large sources, choose `LongStream.range` when bounds exceed `int`. Avoid infinite ranges or unbounded `iterate` if the computation must terminate; `range`/`rangeClosed` are finite and make boundaries explicit. Do not automatically enable parallel for small ranges: splitting overhead can outweigh benefits.

## 7. Text and Parsed Data: Parse After Validation

When data arrives from strings, CSV files, or external sources, elements are initially `String`. Validate/normalize per business rules before converting to primitives:

```java
List<String> quantities = List.of("2", "10", "5");

int total = quantities.stream()
        .map(String::trim)
        .mapToInt(Integer::parseInt)
        .sum(); // 17
```

- `Integer.parseInt` throws `NumberFormatException` if the string cannot be parsed as an `int`.
- If values require `long`, use `Long.parseLong` and `mapToLong`.
- If values are approximate floating-point numbers, use `Double.parseDouble` and `mapToDouble`, while accounting for `NaN` / `Infinity` and input formatting.
- If data represents decimal currency requiring exactness, use `new BigDecimal(String)` and `Stream<BigDecimal>`.

**Do not use a naive `filter(...)` to "clean out parse errors"** if dropping records skews totals or ratios. In production data, errors typically need to be logged with their position and input value, or the whole batch must fail per contract.

If reading from `Files.lines(...)`, that Stream holds an I/O resource: use **try-with-resources** to close the file upon completion. Apply `mapTo...` only after handling splitting, formatting, encoding, and error policies.

### Unicode Text: `String.chars()` vs. `String.codePoints()`

Both methods return `IntStream`, yet **they do not represent the same unit**:

- `String.chars()` yields **UTF-16 `char` code units**, which may expose individual surrogates of a single Unicode code point.
- `String.codePoints()` yields **Unicode code points**; valid surrogate pairs are combined into a single `int` element.

Java 17+ example (constructing a supplementary character by code point to avoid font/encoding issues):

```java
String text = "A" + new String(Character.toChars(0x1F33F)) + "B";

long codePointCount = text.codePoints().count(); // 3
long utf16UnitCount = text.chars().count();       // 4
```

`0x1F33F` is the Unicode code point for 🌿. Code point count is **not** synonymous with grapheme cluster count (user-perceived characters) for all strings; combining marks or joined emoji sequences can still span multiple code points. Choose processing based on text requirements, not merely the `IntStream` return type.

## 8. Converting Between Primitive Streams and Object Streams When Needed

| Conversion | Current API | Result |
| --- | --- | --- |
| `Stream<Integer>` → `IntStream` | `mapToInt(Integer::intValue)` | `int` values |
| `Stream<Long>` → `LongStream` | `mapToLong(Long::longValue)` | `long` values |
| `Stream<Double>` → `DoubleStream` | `mapToDouble(Double::doubleValue)` | `double` values |
| `IntStream` → `LongStream` | `asLongStream()` | Lossless widening of `int` to `long` |
| `IntStream` → `DoubleStream` | `asDoubleStream()` | Every `int` is represented exactly in `double` |
| `LongStream` → `DoubleStream` | `asDoubleStream()` | Can lose precision on large integers |
| `IntStream` → `Stream<Integer>` | `boxed()` | Boxing, used when APIs require objects |
| `LongStream` → `Stream<Long>` | `boxed()` | Boxing |
| `DoubleStream` → `Stream<Double>` | `boxed()` | Boxing |
| `IntStream` → `Stream<R>` | `mapToObj(intFunction)` | Creates an object from each `int` |

Example:

```java
List<Integer> sorted = IntStream.of(3, 1, 2)
        .boxed()
        .sorted()
        .toList(); // [1, 2, 3]

List<String> labels = IntStream.rangeClosed(1, 3)
        .mapToObj(i -> "item-" + i)
        .toList(); // [item-1, item-2, item-3]
```

`Stream.toList()` exists since Java 16 and returns an unmodifiable List. Use `boxed()` when passing to an API requiring `Stream<Integer>`, obtaining `List<Integer>`, or using object collectors; avoid boxing too early while still performing numeric computations.

**`long` → `double` warning:** `double` has 53 bits of significand precision; large `long` values cannot all be represented exactly. Therefore, never convert IDs, money, large counters, or timestamps to `double` if every unit must be preserved.

**About collectors:** `IntStream`, `LongStream`, and `DoubleStream` provide `collect(supplier, accumulator, combiner)` with primitive functional interfaces, rather than accepting `Stream<T>`'s `collect(Collector<T,A,R>)`. If a `Collector<Integer,...>` that only works on objects is needed, use `boxed()` at a clear boundary; for ordinary sums and statistics, primitive methods already exist.

## 9. Choosing Terminal Operations That Match Data Semantics

Primitive streams offer several terminal operations:

| Requirement | IntStream | LongStream | DoubleStream |
| --- | --- | --- | --- |
| Sum | `sum(): int` | `sum(): long` | `sum(): double` |
| Average | `average(): OptionalDouble` | `average(): OptionalDouble` | `average(): OptionalDouble` |
| Minimum / maximum | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| Element count | `count(): long` | `count(): long` | `count(): long` |
| Summary statistics | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` |
| Primitive array output | `toArray(): int[]` | `toArray(): long[]` | `toArray(): double[]` |

**Empty source:**

```java
int total = IntStream.empty().sum();                // 0
long count = IntStream.empty().count();             // 0L
boolean noAverage = IntStream.empty().average().isEmpty(); // true
boolean noMax = IntStream.empty().max().isEmpty();         // true
```

`OptionalInt`, `OptionalLong`, and `OptionalDouble` represent "present or absent" **without boxing**. `average()` on all three primitive streams returns `OptionalDouble`, even when all inputs are integers, because an average need not be an integer.

For real data, do not automatically fall back to `orElse(0)` for an empty average if "no data" differs from "average equals 0". Use `isPresent()`, `orElseThrow(...)`, or a domain-defined sentinel per application contract.

`summaryStatistics()` is convenient when the same pipeline needs count/sum/min/max/average. When count is 0, do not interpret `getMin()`/`getMax()` as valid measurements: check `getCount() > 0` before interpreting extrema.

## 10. Complete Java 17+ Program

Create the file **`PrimitiveChoiceDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;
import java.math.*;

public class PrimitiveChoiceDemo {
    record Order(long unitPriceCents, int quantity) {}

    public static void main(String[] args) {
        // Primitive arrays: choose stream matching element type.
        int[] scores = {70, 85, 95};
        long[] visits = {2_000_000_000L, 3_000_000_000L};
        double[] measurements = {1.25, 2.50, 3.75};

        System.out.println("scoreSum=" + Arrays.stream(scores).sum());
        System.out.printf(Locale.ROOT, "scoreAverage=%.2f%n",
                Arrays.stream(scores).average().orElseThrow());
        System.out.println("visitSum=" + Arrays.stream(visits).sum());
        System.out.println("measurementSum=" + Arrays.stream(measurements).sum());

        // Collection of Integer: unbox once at the start of numeric pipeline.
        List<Integer> ages = List.of(18, 20, 21);
        System.out.println("ageSum=" +
                ages.stream().mapToInt(Integer::intValue).sum());

        // Object source with long field: convert according to target sum domain.
        List<Order> orders = List.of(
                new Order(1500, 2),
                new Order(250, 4)
        );
        long totalCents = orders.stream()
                .mapToLong(o -> Math.multiplyExact(
                        o.unitPriceCents(), (long) o.quantity()))
                .reduce(0L, Math::addExact);
        System.out.println("totalCents=" + totalCents);

        // Generate numeric range and box only when List<Integer> is needed.
        System.out.println("rangeSum=" + IntStream.range(1, 5).sum());
        System.out.println("boxed=" +
                IntStream.of(3, 1, 2).boxed().sorted().toList());

        // Stream.of(int[]) creates only 1 element of type int[].
        System.out.println("arrayWrappedCount=" + Stream.of(scores).count());

        // Code points differ from UTF-16 code units.
        String text = "A" + new String(Character.toChars(0x1F33F)) + "B";
        System.out.println("codePoints=" + text.codePoints().count());
        System.out.println("utf16Units=" + text.chars().count());

        // Nulls in wrapper collection: skipped only because this example chooses that policy.
        List<Integer> nullable = Arrays.asList(2, null, 3);
        System.out.println("filteredNullSum=" + nullable.stream()
                .filter(Objects::nonNull)
                .mapToInt(Integer::intValue)
                .sum());

        // Widen int -> long before summing to avoid int overflow.
        System.out.println("widenedSum=" +
                IntStream.of(Integer.MAX_VALUE, 1).asLongStream().sum());
        System.out.println("emptyAverage=" +
                IntStream.empty().average().isEmpty());

        // Exact decimals: use Stream<BigDecimal>.
        System.out.println("decimalExact=" +
                Stream.of("0.10", "0.20")
                        .map(BigDecimal::new)
                        .reduce(BigDecimal.ZERO, BigDecimal::add));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac PrimitiveChoiceDemo.java
java PrimitiveChoiceDemo
```

Standard output:

```text
scoreSum=250
scoreAverage=83.33
visitSum=5000000000
measurementSum=7.5
ageSum=59
totalCents=4000
rangeSum=10
boxed=[1, 2, 3]
arrayWrappedCount=1
codePoints=3
utf16Units=4
filteredNullSum=5
widenedSum=2147483648
emptyAverage=true
decimalExact=0.30
```

Verification notes:

1. The `int[]` array sums to 70 + 85 + 95 = 250, averaging 83.33 when formatted to two decimal places with `Locale.ROOT`.
2. The `long[]` array represents the sum 5,000,000,000, above `int`'s maximum value. The `double[]` array sums to 7.5.
3. `List<Integer>` uses `mapToInt(Integer::intValue)` and sums to 59.
4. Two orders yield `1500×2 + 250×4 = 4000` cents; the code uses `Math.multiplyExact` and `Math.addExact` to catch overflow.
5. `IntStream.range(1, 5)` excludes 5, so the sum is 10. `boxed().sorted().toList()` returns the object list `[1, 2, 3]`.
6. `Stream.of(scores).count()` equals 1 because it is a `Stream<int[]>`. To count the three numbers, use `Arrays.stream(scores).count()`.
7. `String.codePoints()` counts 3 code points while `chars()` counts 4 code units because a non-BMP Unicode character uses a surrogate pair.
8. The list with null is intentionally filtered before unboxing, giving 2 + 3 = 5.
9. `Integer.MAX_VALUE + 1` exceeds `int`, yet `asLongStream()` converts before adding, producing 2147483648.
10. The average of an empty Stream has no value, so `isEmpty()` is true. `BigDecimal` from strings sums accurately to `0.30`.

## 11. Correctness: Integral Overflow, Floating-Point, and Business Domain

### 11.1. Integer Sums

`IntStream.sum()` returns `int` and can overflow. `LongStream.sum()` returns `long` and can also overflow. Choose `LongStream` when widening from `int`, use `Math.addExact` when overflow must be detected, or `BigInteger` when the result exceeds `long`.

Example avoiding `int` overflow:

```java
long expected = IntStream.of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum(); // 2147483648
```

Do not call `mapToLong(i -> i)` after `int` addition has already happened: widen **before** aggregating. For monetary totals, choose an appropriate unit and type such as `long` cents or `BigDecimal` based on domain rules, never `double` merely for convenience.

### 11.2. Floating-Point Sums

`DoubleStream` fits approximate measurements, scientific data, or signals where `double` is the source's true type. Binary floating-point numbers cannot represent every decimal fraction exactly, and reduction order (especially in parallel) can affect results. `sum()` may use compensated summation to improve accuracy, yet **it does not turn `double` into an exact decimal type**.

- Check inputs for `Double.NaN`, `POSITIVE_INFINITY`, and `NEGATIVE_INFINITY` as required.
- Do not assume floating-point `sum()` matches a mathematical formula bit-for-bit across all orderings.
- In test assertions involving `double`, pick tolerances suited to the data domain.
- For money or exact decimals, use `BigDecimal` constructed from **exact strings** and `Stream<BigDecimal>`; avoid `new BigDecimal(0.1)` expecting an exact decimal 0.1.

### 11.3. Nulls, Missing Data, and Object Data

Primitive streams have no `null` elements. Missing values in wrapper-based inputs must be handled **before unboxing**. Never silently use `0` or `Double.NaN` to stand for null unless explicitly contracted: 0 may be a valid measurement, and NaN has floating-point semantics distinct from "not entered".

## 12. Performance and Choosing in Real Applications

**Choose a primitive stream when:**

- Input is `int[]`, `long[]`, `double[]`, or numeric calculations operate on primitive fields.
- A pipeline is long with multiple `filter`/`map`/`sum`/`average` steps on primitive numbers.
- You want to avoid unnecessary boxing/unboxing or use specialized statistics.

**Keep an object stream when:**

- Complex objects, object-based grouping, nullable values, or specific null policies must be handled.
- Data consists of `BigDecimal`/`BigInteger` or requires arbitrary-precision reduction.
- Target APIs require `Stream<T>`, `Collector<T,...>`, or object types not representable by primitives.
- Converting to primitives would lose information, lose precision, or add unnecessary complexity.

**Execution notes:**

- Streams are **lazy** in intermediate operations; `sum()`, `count()`, `average()`, and `toArray()` are terminal operations. Never reuse the same Stream instance afterward.
- Intermediate operations like `mapToInt` usually do not execute until a terminal operation runs; if code uses `peek` for logging or relies on side effects, call counts are not guaranteed.
- `parallel()`/`parallelStream()` is not guaranteed to be faster, especially for small sources; callbacks must be stateless and non-interfering, and realistic benchmarking is needed before optimizing.
- `Arrays.stream(array)` does not copy the array upfront. Do not mutate the source array concurrently while consuming the Stream.
- `Stream.toList()` returns an unmodifiable list in Java 16+; if a mutable list is needed, construct an appropriate container explicitly.

## 13. Common Mistakes When Choosing Primitive Streams

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Stream.of(intArray)` to iterate elements | Creates a one-element `Stream<int[]>` | `Arrays.stream(intArray)` / `IntStream.of(intArray)` |
| Using `IntStream.sum()` for sums exceeding `int` | Overflow | `asLongStream()` before summing, or wider type |
| Choosing `DoubleStream` for exact decimal money | Representation error | `Stream<BigDecimal>` |
| `mapToInt(Integer::intValue)` on collection with nulls | `NullPointerException` | Define a null policy before unboxing |
| Calling `sum()` then `average()` on the same Stream | Stream already consumed | Create a new Stream or use `summaryStatistics()` |
| Assuming `chars()` counts Unicode code points | Wrong on surrogate pairs | `codePoints()` when code points are needed |
| Thinking `range(1,5)` includes 5 | Off-by-one | `rangeClosed(1,5)` when the end bound is included |
| Converting large `long` to `double` expecting exact preservation | May lose precision bits | Keep `long` / `BigInteger` |
| Defaulting to `average().orElse(0)` | Conflates empty with mean 0 | Keep `OptionalDouble` or an explicit policy |
| Using `parallel` on every source | Can be slower and harder to control | Measure performance, prefer clarity |
| Writing `Arrays.stream(byte[])` | No matching overload exists | Use an index range or appropriate byte handling |

## 14. Source-Based Practice Exercises

**Exercise 1.** Given `int[] prices = {120, 300, 40}`, you want the sum as `long`. What do you choose?

Answer:

```java
long sum = Arrays.stream(prices).asLongStream().sum(); // 460L
```

Even for small inputs, choosing `long` is appropriate if the return contract specifies a large integer total.

**Exercise 2.** Given `List<Product> products` where `Product` has `int stock()`, you want total inventory:

```java
long totalStock = products.stream()
        .mapToInt(Product::stock)
        .asLongStream()
        .sum();
```

This is an **illustrative snippet**, assuming `Product` and `products` are defined. The total is widened to `long` before summing.

**Exercise 3.** Given `List<String> values = List.of("1.50", "2.75")`, you want an **exact decimal** sum. What do you choose?

```java
BigDecimal result = values.stream()
        .map(BigDecimal::new)
        .reduce(BigDecimal.ZERO, BigDecimal::add); // 4.25
```

This is an illustrative snippet assuming `java.math.BigDecimal` and `java.util.*` are imported. Do not use `DoubleStream` when decimal precision is required.

**Exercise 4.** What does `IntStream.range(0, 3).boxed().toList()` yield? **`[0, 1, 2]`**. `range` excludes the end bound.

**Exercise 5.** Why does `List.of(1, 2, 3).stream().mapToInt(Integer::intValue).average()` return `OptionalDouble`? Because an average may be a floating-point number, and an empty source has no value and must be represented distinctly.

**Exercise 6.** Given `long[] counts`, should you convert to `Stream<Long>` and then `mapToLong` solely to compute the sum? Generally **no**; `Arrays.stream(counts).sum()` is more direct and avoids a boxing/unboxing round-trip.

## 15. Quick Decision Checklist

1. **Is the source already `int[]`, `long[]`, or `double[]`?** Start with `Arrays.stream(...)` of the same type.
2. **Is the source a wrapper collection?** Convert with `mapToInt`, `mapToLong`, or `mapToDouble` for math; handle nulls first.
3. **Is the source domain objects?** Pick the stream based on the **field to compute and result range**, not the entity wrapper itself.
4. **Need a numeric range?** Use `IntStream.range/rangeClosed` or `LongStream.range/rangeClosed` depending on bound width.
5. **Need Unicode text processing?** `codePoints()` for code points; `chars()` for UTF-16 units; do not confuse with graphemes.
6. **Need exact sums?** Check `int`/`long` overflow, `double` limits, `BigDecimal`, and `BigInteger`.
7. **Need Optional on empty?** `average()`, `min()`, and `max()` return primitive Optionals; define an empty policy.
8. **Need objects at output?** Use `boxed()` or `mapToObj` at the boundary without unnecessary boxing.
9. **Verified each Stream is used only once and source data is not mutated during traversal?**
10. **Need benchmarks?** Only optimize parallelism/boxing with realistic volume and benchmark evidence.

## Official References

- [Oracle JDK 26 — IntStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)
- [Oracle JDK 26 — LongStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html)
- [Oracle JDK 26 — DoubleStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html)
- [Oracle JDK 26 — Stream<T>, mapToInt/mapToLong/mapToDouble](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle JDK 26 — Arrays.stream overloads](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html)
- [Oracle JDK 26 — String.chars and String.codePoints](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html)
