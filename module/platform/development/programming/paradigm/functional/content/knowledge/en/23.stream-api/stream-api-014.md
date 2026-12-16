# Primitive Streams, Boxing, and Converting Between Forms

In Java, the two snippets below both sum integers, yet their **type models and execution costs** differ:

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = List.of(1, 2, 3, 4); // Java 9+.
int first = values.stream().mapToInt(Integer::intValue).sum();
int second = IntStream.of(1, 2, 3, 4).sum();

System.out.println(first);  // 10
System.out.println(second); // 10
```

`values.stream()` is a `Stream<Integer>`: elements have the **reference** type `Integer`. Conversely, `IntStream` specializes in primitive `int`s, with operations like `mapToLong`, `sum`, and `summaryStatistics` designed to avoid allocating wrapper objects for every element.

Choosing the right Stream flavor is not just performance tuning. It affects **callback types**, `null` handling, aggregations, conversions, and common arithmetic bugs.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is understanding Streams in functional style: transformation chains, higher-order functions, lazy evaluation, data unmutated by standard `map`/`filter`, and reasoning about side effects. We clearly separate what **types guarantee** from engineering decisions about correctness, precision, ordering, and cost.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish `Stream<Integer>`, `Stream<Long>`, `Stream<Double>` from `IntStream`, `LongStream`, and `DoubleStream`.
2. Explain **boxing**, **unboxing**, and why primitive streams avoid certain wrapper allocations.
3. Create primitive streams from `range`, primitive arrays, object collections, and individual values.
4. Correctly use `mapToInt`, `mapToLong`, `mapToDouble`, `mapToObj`, `boxed`, and conversions among primitive streams.
5. Distinguish `map` from `flatMap`/`flatMapToInt` when callbacks return another Stream.
6. Select specialized callbacks such as `IntUnaryOperator`, `ToIntFunction<T>`, or `IntFunction<R>`.
7. Understand outputs of `sum`, `average`, `min`, `max`, `summaryStatistics`, `toArray`, and data collection ops.
8. Avoid confusing absent values in `OptionalInt`/`OptionalDouble` with a numeric result of `0`.
9. Spot risks of `null`, `int`/`long` overflow, narrowing conversions, and `double` precision loss.
10. Weigh when primitive streams are worthwhile, when to return to object Streams, and how to test pipelines.

## 2. Three Primitive Streams and Their Corresponding Types

The Java Stream API has one general reference Stream type and three specialized primitive stream types:

| Flavor | Element | Representative operations | Corresponding Optional |
| --- | --- | --- | --- |
| `Stream<T>` | Object/reference `T` | `map`, `filter`, `collect` | `Optional<T>` |
| `IntStream` | `int` | `sum`, `average`, `mapToLong` | `OptionalInt` |
| `LongStream` | `long` | `sum`, `average`, `asDoubleStream` | `OptionalLong` |
| `DoubleStream` | `double` | `sum`, `average`, `mapToInt` | `OptionalDouble` |

Reading the types:

```java
import java.util.stream.*;

Stream<Integer> boxed = Stream.of(1, 2, 3);
IntStream integers = IntStream.of(1, 2, 3);
LongStream longs = LongStream.of(1L, 2L, 3L);
DoubleStream decimals = DoubleStream.of(1.5, 2.5, 3.5);
```

`IntStream`, `LongStream`, and `DoubleStream` carry **primitive numeric values** in their pipeline APIs. They have no generic type parameters like `IntStream<Integer>`.

### Why Is There No `Stream<int>`?

Java generics require **reference types** in type-argument positions. Because `int` is primitive, the syntax:

```java
// Invalid: Java forbids primitives as generic type arguments.
// Stream<int> numbers;
```

does not compile. `Stream<Integer>` uses wrappers, whereas `IntStream` is the specialized API.

### Why Only Three Primitive Streams?

Java has several primitive types like `boolean`, `byte`, `short`, `char`, and `float`, yet the specialized Stream API provides mainly `IntStream`, `LongStream`, and `DoubleStream`. For instance, `byte` data can be represented as `int` during processing; that **does not mean** every conversion skips range validation.

## 3. What Are Boxing and Unboxing?

**Boxing** converts a primitive value to its wrapper object; **unboxing** extracts the primitive from its wrapper:

```java
int primitive = 42;
Integer wrapped = primitive; // Autoboxing.
int again = wrapped;         // Auto-unboxing.
```

In an object Stream, `Integer` elements carry object semantics. When computations need arithmetic addition, numeric comparisons, or `intValue()`, Java must extract the primitive value.

```java
import java.util.stream.Stream;

int result = Stream.of(10, 20, 30)
    .map(x -> x + 1)            // Integer -> Integer, involves boxing/unboxing.
    .reduce(0, Integer::sum);  // Final primitive result.

System.out.println(result); // 63
```

With a primitive stream:

```java
import java.util.stream.IntStream;

int result = IntStream.of(10, 20, 30)
    .map(x -> x + 1)   // int -> int.
    .sum();

System.out.println(result); // 63
```

In the second case, the arithmetic pipeline **needs no `Integer` wrapper per intermediate result**. This reduces allocations and wrapper conversion overhead, especially on large datasets.

**Never claim** primitive streams allocate zero objects: the pipeline itself, lambdas, accumulators, or auxiliary structures can still be objects. The primary win is avoiding **boxing/unboxing every element at steps where primitives work**.

### Unboxing `null` Throws an Error

```java
Integer maybeNumber = null;

// Throws NullPointerException at runtime:
// int number = maybeNumber;
```

Primitive streams **cannot represent `null` elements**. When converting `Stream<Integer>` to `IntStream`, define a missing-data policy—never blindly call `mapToInt` hoping every value is present.

## 4. Creating `IntStream`, `LongStream`, and `DoubleStream`

### From Explicit Values

```java
import java.util.stream.*;

int a = IntStream.of(2, 4, 6).sum();       // 12
long b = LongStream.of(10L, 20L).sum();    // 30
double c = DoubleStream.of(1.5, 2.5).sum(); // 4.0
```

### From Integer Ranges

```java
import java.util.stream.IntStream;

int fromZero = IntStream.range(0, 5).sum();
int inclusive = IntStream.rangeClosed(1, 5).sum();

System.out.println(fromZero);  // 10: 0 + 1 + 2 + 3 + 4
System.out.println(inclusive); // 15: 1 + 2 + 3 + 4 + 5
```

- `range(startInclusive, endExclusive)` **excludes the upper bound**.
- `rangeClosed(startInclusive, endInclusive)` **includes the upper bound**.
- `LongStream` also provides `range` and `rangeClosed` for `long`.
- `DoubleStream` has no corresponding `range` in the standard API; to build `double` sequences, define explicit generation and step rules.

Never generate decimal sequences by repeatedly adding `0.1` assuming exact precision. For discrete steps, generate `IntStream.range` and map to `double` using an explicit rule:

```java
double[] fractions = IntStream.rangeClosed(0, 4)
    .mapToDouble(n -> n / 10.0)
    .toArray();

// [0.0, 0.1, 0.2, 0.3, 0.4] in double representation.
```

### From Primitive Arrays

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] scores = {70, 80, 90};

IntStream stream = Arrays.stream(scores);
int total = stream.sum(); // 240
```

`Arrays.stream(int[])` returns `IntStream`; overloads exist for `long[]` and `double[]`:

```java
long[] ids = {1L, 2L, 3L};
double[] rates = {0.5, 1.5};

long idSum = Arrays.stream(ids).sum();
double rateSum = Arrays.stream(rates).sum();
```

### Common Mistake: `Stream.of(int[])`

```java
import java.util.stream.Stream;

int[] scores = {70, 80, 90};

// Stream.of(scores) is Stream<int[]> with one element: the whole array.
long arraysCount = Stream.of(scores).count(); // 1
```

To stream **individual numeric elements**, use `Arrays.stream(scores)` or `IntStream.of(scores)`:

```java
int total = java.util.stream.IntStream.of(scores).sum(); // 240
```

This is a critical distinction between a **primitive array as a single object** and a **stream of primitives inside that array**.

### Generating Sequences with `iterate` and `generate`

```java
import java.util.stream.IntStream;

int[] powersOfTwo = IntStream.iterate(1, n -> n * 2)
    .limit(5)
    .toArray();

// [1, 2, 4, 8, 16]
```

`IntStream.iterate` and `IntStream.generate` create unbounded streams unless limited. Here `limit(5)` stops computation. Never create an infinite stream and pass it to a terminal like `sum()` without a termination bound.

## 5. Converting `Stream<Integer>` to `IntStream`: `mapToInt`

This is a common conversion when data arrives from collections or wrapper-returning APIs:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> scores = Arrays.asList(10, 20, 30);

int total = scores.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(total); // 60
```

`scores.stream()` has type `Stream<Integer>`, and:

```java
.mapToInt(Integer::intValue)
```

uses a `ToIntFunction<Integer>` to produce an `IntStream`. In this lambda/method reference, each `Integer` becomes an `int`.

### Reading Callback Signatures Properly

On `Stream<T>`, the method:

```java
IntStream mapToInt(ToIntFunction<? super T> mapper);
```

expects a callback from `T` to `int`. On `Stream<Integer>`, an equivalent expression is:

```java
int total = scores.stream()
    .mapToInt(x -> x)
    .sum();
```

Java auto-unboxes `Integer` to `int` because `ToIntFunction.applyAsInt` returns primitive `int`.

### `null` Needs an Explicit Policy

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

List<Integer> values = Arrays.asList(10, null, 30);

int sumOfPresent = values.stream()
    .filter(Objects::nonNull)
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(sumOfPresent); // 40
```

Here `filter(Objects::nonNull)` expresses the policy **skip missing values**. Yet not every business rule permits skipping:

- If `null` means “unrecorded”, skipping may be valid.
- If `null` means “corrupt data”, **report an error explicitly** before summing.
- If `null` should become a default value, state and test that policy explicitly.

Never silently treat `null` as `0` when `0` carries distinct business meaning.

## 6. Converting `Stream<T>` to Primitives from Object Properties

Many programs start not with `Stream<Integer>`, but with `Stream<T>` of domain objects:

```java
import java.util.Arrays;
import java.util.List;

final class Product {
    private final String sku;
    private final int quantity;

    Product(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    String sku() { return sku; }
    int quantity() { return quantity; }
}

List<Product> products = Arrays.asList(
    new Product("A", 2),
    new Product("B", 3),
    new Product("C", 5)
);

int totalQuantity = products.stream()
    .mapToInt(Product::quantity)
    .sum();

System.out.println(totalQuantity); // 10
```

Instead of `map(Product::quantity)` creating a `Stream<Integer>`, `mapToInt(Product::quantity)` creates an `IntStream` directly.

### A Meaningful Type Chain

```text
Stream<Product>
   |
   | mapToInt(Product::quantity)
   v
IntStream
   |
   | filter(q -> q > 2)
   v
IntStream
   |
   | sum()
   v
int
```

Each arrow carries a type contract:

- `Product::quantity`: `Product → int`.
- `filter` on `IntStream`: `int → boolean`.
- `sum`: terminal aggregation returning `int`.

This is typed higher-order function composition without writing loops managing accumulator variables at the call site.

## 7. Converting Back to Object Streams: `boxed` and `mapToObj`

### `boxed()`: Using the Corresponding Wrapper

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> numbers = IntStream.rangeClosed(1, 5)
    .boxed()
    .collect(Collectors.toList());

System.out.println(numbers); // [1, 2, 3, 4, 5]
```

`IntStream.boxed()` creates `Stream<Integer>`; `LongStream.boxed()` creates `Stream<Long>`; `DoubleStream.boxed()` creates `Stream<Double>`.

Boxing has legitimate reasons when needed:

- Placing results into `List<Integer>`, `Set<Integer>`, or `Map<K,Integer>`.
- Calling a generic API requiring `Stream<T>`.
- Composing with object-returning pipelines.
- Using collectors defined only for reference Streams.

Still, avoid calling `boxed()` right before `mapToInt(Integer::intValue)` when no intermediate step actually needs wrappers.

### `mapToObj`: Turning Each Number Into an Arbitrary Object

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> labels = IntStream.rangeClosed(1, 3)
    .mapToObj(n -> "Code-" + n)
    .collect(Collectors.toList());

System.out.println(labels); // [Code-1, Code-2, Code-3]
```

Here the result is `Stream<String>`; there is no reason to allocate an intermediate `Integer` before constructing strings.

### `map` on `IntStream` Cannot Change to Arbitrary Types

```java
import java.util.stream.IntStream;

// Invalid: IntStream.map requires an int -> int callback.
// IntStream.of(1, 2).map(n -> "Code-" + n);

// Valid:
String[] labels = IntStream.of(1, 2)
    .mapToObj(n -> "Code-" + n)
    .toArray(String[]::new);
```

**Rule:** `map` on a primitive stream **keeps the same primitive type**. To switch to an object Stream, use `mapToObj`; to switch to another primitive type, use `mapToLong` or `mapToDouble` per API.

## 8. Converting Among the Three Primitive Streams

Common type conversions:

```mermaid
flowchart TB
  O["Stream<T>"] -->|"mapToInt"| I["IntStream"]
  O -->|"mapToLong"| L["LongStream"]
  O -->|"mapToDouble"| D["DoubleStream"]
  I -->|"boxed"| BI["Stream<Integer>"]
  L -->|"boxed"| BL["Stream<Long>"]
  D -->|"boxed"| BD["Stream<Double>"]
  I -->|"asLongStream / mapToLong"| L
  I -->|"asDoubleStream / mapToDouble"| D
  L -->|"asDoubleStream / mapToDouble"| D
  D -->|"mapToInt"| I
  D -->|"mapToLong"| L
```

Arrows do not imply **every conversion preserves all information**. Narrowing conversions or converting large integers to `double` can lose precision or data.

### `int → long`

```java
import java.util.stream.IntStream;

long total = IntStream.of(1_000_000_000, 1_000_000_000, 1_000_000_000)
    .asLongStream()
    .sum();

System.out.println(total); // 3000000000
```

`asLongStream()` widens `int` to `long`. Every `int` value is represented exactly in `long`.

When transforming values at the same time:

```java
long total = IntStream.of(3, 4, 5)
    .mapToLong(n -> (long) n * n)
    .sum();

System.out.println(total); // 50
```

Note casting `(long) n` **before multiplying** so multiplication runs in `long`. Writing `n * n` and casting afterward can overflow `int` before widening.

### `int → double`

```java
double total = IntStream.of(2, 4, 6)
    .asDoubleStream()
    .average()
    .getAsDouble(); // Used only because this stream is known non-empty.

System.out.println(total); // 4.0
```

Any `int` value converts exactly to `double` because the entire `int` range fits inside `double`'s exact integer range.

### `long → double` Can Lose Precision

```java
import java.util.stream.LongStream;

long large = 9_007_199_254_740_993L; // 2^53 + 1.

double converted = LongStream.of(large)
    .asDoubleStream()
    .findFirst()
    .getAsDouble(); // Used only because this stream is known non-empty.

// converted cannot represent the original long value exactly.
```

`double` preserves exact integers only up to absolute values of `2^53`, whereas `long` spans a far wider range. When identifiers or large monetary amounts require exactness, **never convert `long` to `double` merely for convenient `average`/`sum`**.

### Narrowing `double/long → int` Needs a Policy

```java
import java.util.stream.LongStream;

int[] safe = LongStream.of(1L, 2L, 3L)
    .mapToInt(Math::toIntExact)
    .toArray();

// [1, 2, 3]
```

`Math.toIntExact` throws `ArithmeticException` if a `long` lies outside `int` range. This is far safer than `(int) value` when business rules forbid silent truncation.

For `double`, decide on **rounding**, **truncation**, **rejecting NaN/infinity**, and **range checks**. Example illustrating a strict policy:

```java
import java.util.stream.DoubleStream;

static int requireExactInt(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        throw new IllegalArgumentException(
            "Value cannot be represented as an exact int"
        );
    }
    return (int) value;
}

int[] integers = DoubleStream.of(1.0, 2.0, 3.0)
    .mapToInt(value -> requireExactInt(value))
    .toArray();
```

The helper above is written to be **placed inside a Java class**. Use `(int) value` directly only when narrowing and truncation/clamping are genuinely intended; primitive casts discard fractional parts and saturate out-of-range values per Java language rules without throwing errors.

## 9. Specialized Functional Interfaces Behind Each Map

Method names tell us **the callback type** Java expects:

| Pipeline | Method | Typical functional interface |
| --- | --- | --- |
| `Stream<T> → Stream<R>` | `map` | `Function<? super T, ? extends R>` |
| `Stream<T> → IntStream` | `mapToInt` | `ToIntFunction<? super T>` |
| `Stream<T> → LongStream` | `mapToLong` | `ToLongFunction<? super T>` |
| `Stream<T> → DoubleStream` | `mapToDouble` | `ToDoubleFunction<? super T>` |
| `IntStream → IntStream` | `map` | `IntUnaryOperator` |
| `IntStream → LongStream` | `mapToLong` | `IntToLongFunction` |
| `IntStream → DoubleStream` | `mapToDouble` | `IntToDoubleFunction` |
| `IntStream → Stream<R>` | `mapToObj` | `IntFunction<? extends R>` |
| `LongStream → IntStream` | `mapToInt` | `LongToIntFunction` |
| `DoubleStream → LongStream` | `mapToLong` | `DoubleToLongFunction` |

This ties directly to **target typing** of Java lambdas:

```java
import java.util.function.IntUnaryOperator;
import java.util.function.ToIntFunction;

ToIntFunction<String> length = String::length;
IntUnaryOperator square = n -> n * n;

int result = java.util.stream.Stream.of("a", "java")
    .mapToInt(length)
    .map(square)
    .sum();

System.out.println(result); // 1 + 16 = 17
```

When the pipeline switches from `Stream<String>` to `IntStream`, the expected lambda type of the next stage changes too. Whenever the compiler flags a lambda error, check **the Stream type produced by the preceding step**.

### Why Do Primitive Specializations Exist?

`IntUnaryOperator` has SAM `int applyAsInt(int operand)`. It takes and returns `int` without requiring an `Integer` wrapper in its signature. Similarly, `IntPredicate` has `boolean test(int)` and `IntConsumer` has `void accept(int)`.

Specialization avoids generic wrapper overhead, yet does not force callbacks to be pure. An `IntConsumer` can still log, update caches, or mutate shared variables.

## 10. Filter, map, and flatMap on Primitive Streams

### Filter Preserves the Stream Flavor

```java
import java.util.stream.IntStream;

int[] evenSquares = IntStream.rangeClosed(1, 5)
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toArray();

// [4, 16]
```

`IntStream.filter` accepts `IntPredicate`, while `IntStream.map` accepts `IntUnaryOperator`. No per-element boxing happens here.

### `IntStream.flatMap`: One Number Produces Multiple Numbers

```java
import java.util.stream.IntStream;

int[] expanded = IntStream.of(1, 3, 2)
    .flatMap(n -> IntStream.range(0, n))
    .toArray();

// [0, 0, 1, 2, 0, 1]
```

`IntStream.flatMap` takes `int → IntStream`. It creates a substream for each input value and concatenates their elements. The API closes substreams per `flatMap` contract.

### `Stream<T>.flatMapToInt`: Multiple Numbers from One Object

```java
import java.util.Arrays;
import java.util.List;

final class Batch {
    private final int[] quantities;

    Batch(int... quantities) {
        this.quantities = quantities.clone();
    }

    int[] quantities() {
        return quantities.clone();
    }
}

List<Batch> batches = Arrays.asList(
    new Batch(2, 3),
    new Batch(5)
);

int total = batches.stream()
    .flatMapToInt(batch -> Arrays.stream(batch.quantities()))
    .sum();

System.out.println(total); // 10
```

Here:

\[
Stream<Batch> \to IntStream
\]

`flatMapToInt` takes `Batch → IntStream`, not `Batch → int`. It fits when an object holds **multiple** numbers to flatten into one sequence.

If extracting only **one number** per object, `mapToInt` is simpler and clearer.

## 11. Terminal Operations for Primitive Streams

Primitive streams provide direct aggregations without needing wrapper `reduce`:

```java
import java.util.stream.IntStream;

int sum = IntStream.of(3, 5, 7).sum();            // 15
long count = IntStream.of(3, 5, 7).count();        // 3
double average = IntStream.of(3, 5, 7)
    .average().getAsDouble();                      // 5.0
int min = IntStream.of(3, 5, 7).min().getAsInt(); // 3
int max = IntStream.of(3, 5, 7).max().getAsInt(); // 7
```

Calling `getAsDouble()`/`getAsInt()` above is safe only because **these example streams are non-empty**. On potentially empty data, inspect `OptionalDouble`/`OptionalInt` as shown next.

### Each Terminal Operation Consumes One Stream

Never reuse the same stream variable after a terminal operation:

```java
import java.util.stream.IntStream;

IntStream numbers = IntStream.of(1, 2, 3);
int total = numbers.sum(); // 6

// Wrong: this stream has already been consumed.
// long count = numbers.count();
```

To compute multiple metrics in **one traversal**, use `summaryStatistics` or an appropriate collector.

### Not Every Aggregation Has the Same Return Type

| Operation on `IntStream` | Return type |
| --- | --- |
| `sum()` | `int` |
| `count()` | `long` |
| `average()` | `OptionalDouble` |
| `min()`, `max()` | `OptionalInt` |
| `findFirst()`, `findAny()` | `OptionalInt` |
| `reduce(identity, op)` | `int` |
| `reduce(op)` | `OptionalInt` |
| `summaryStatistics()` | `IntSummaryStatistics` |
| `toArray()` | `int[]` |

Similarly, `LongStream` uses `OptionalLong` for `min/max/find` and `OptionalDouble` for `average`; `DoubleStream` uses `OptionalDouble` across those lookups.

## 12. `OptionalInt` and `OptionalDouble`: Absent Result Is Not 0

On an empty Stream, there is no minimum, maximum, or average in the ordinary sense:

```java
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt max = IntStream.empty().max();
OptionalDouble avg = IntStream.empty().average();

System.out.println(max.isPresent()); // false
System.out.println(avg.isPresent()); // false
```

`sum()` on an empty Stream returns `0` because addition has identity `0`. Yet `average()` has no mean for an empty set, so it returns `OptionalDouble.empty()`.

### Explicitly Handle the Missing-Data Policy

```java
import java.util.OptionalDouble;
import java.util.stream.IntStream;

OptionalDouble mean = IntStream.of(10, 20).average();

if (mean.isPresent()) {
    System.out.println(mean.getAsDouble()); // 15.0
} else {
    System.out.println("No data to compute average");
}
```

Or use `orElse` when a fallback is permitted by business rules:

```java
double displayValue = IntStream.empty()
    .average()
    .orElse(0.0);
```

This **does not turn the average of an empty set into mathematical 0**. It merely states that for display or contract purposes, the program falls back to `0.0`.

### `OptionalInt` Is Not `Optional<Integer>`

They share similar usage yet differ in API:

```java
java.util.OptionalInt primitive = java.util.OptionalInt.of(42);
java.util.Optional<Integer> boxed = java.util.Optional.of(42);

int a = primitive.getAsInt();
int b = boxed.get();
```

There is no reason to convert between them just to read a number, unless a target API demands the object `Optional`.

## 13. `summaryStatistics`: Computing Multiple Metrics in One Pass

`IntStream.summaryStatistics()` produces an `IntSummaryStatistics` containing count, sum, min, max, and average:

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics stats = IntStream.of(10, 20, 30, 40)
    .summaryStatistics();

System.out.println(stats.getCount());   // 4
System.out.println(stats.getSum());     // 100
System.out.println(stats.getMin());     // 10
System.out.println(stats.getMax());     // 40
System.out.println(stats.getAverage()); // 25.0
```

This avoids building four identical Streams to compute `count`, `sum`, `min`, and `max` separately. Notably, `IntSummaryStatistics.getSum()` returns `long` and accumulates in `long`, unlike `IntStream.sum()` which returns `int`; this widens the sum range, though `long` also has limits.

Corresponding types:

- `IntSummaryStatistics` for `IntStream`.
- `LongSummaryStatistics` for `LongStream`.
- `DoubleSummaryStatistics` for `DoubleStream`.

### Note on Empty Streams

`IntSummaryStatistics` reports `getCount() == 0` and `getSum() == 0` when empty, yet `getMin()` and `getMax()` hold sentinel accumulator initial values; never display them as real extrema when `count == 0`.

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics empty = IntStream.empty().summaryStatistics();

if (empty.getCount() == 0) {
    System.out.println("No min/max values");
}
```

### Statistics Objects Are Not Immutable Value Objects

`IntSummaryStatistics` is a **mutable stateful accumulator** (with `accept` and `combine` methods). The Stream API manages it during aggregation; afterward, if passing metrics into an immutable core, extract a **snapshot** holding the needed fields.

Thus, using primitive streams for computation does not mean every returned object is immutable.

## 14. `sum` and Integer Overflow Risk

`IntStream.sum()` returns `int`, not `long`. This can overflow:

```java
import java.util.stream.IntStream;

int overflowed = IntStream.of(
    1_500_000_000,
    1_500_000_000
).sum();

// Result overflows under int arithmetic; not 3000000000.
```

If the domain can exceed `Integer.MAX_VALUE` in the **sum**, widen values to `long` before summing:

```java
long safeTotalForThisInput = IntStream.of(
    1_500_000_000,
    1_500_000_000
).asLongStream().sum();

System.out.println(safeTotalForThisInput); // 3000000000
```

If each element must be multiplied before adding, widen **before multiplication**:

```java
long totalSquares = IntStream.of(50_000, 60_000)
    .mapToLong(n -> (long) n * n)
    .sum();

System.out.println(totalSquares); // 6100000000
```

Writing `map(n -> n*n).asLongStream()` **cannot fix** overflow that already happened in `int` during `map`.

### `LongStream.sum()` Can Also Overflow

`long` has a wider range than `int` yet remains finite. If exact sums over massive values are required, use `BigInteger`:

```java
import java.math.BigInteger;
import java.util.stream.LongStream;

BigInteger exactTotal = LongStream.of(
    Long.MAX_VALUE,
    Long.MAX_VALUE
).mapToObj(BigInteger::valueOf)
 .reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(exactTotal);
// 18446744073709551614
```

Here we **intentionally convert to an object Stream** because `BigInteger` is not primitive and addition needs arbitrary precision. That is the right decision for **correctness**, even though it allocates objects.

### Money Needs More Than Avoiding Boxing

For VND or currencies with integer minor units, integer arithmetic works well, yet still needs overflow bounds and rounding rules. With multiple currencies, FX rates, or decimal fractions, `BigDecimal` or a dedicated money model may be needed. Never pick `DoubleStream` merely because its `average` is convenient.

## 15. `DoubleStream` and Floating-Point Error

`double` uses binary floating-point representation, so many decimal fractions cannot be represented exactly. Example:

```java
import java.util.stream.DoubleStream;

double total = DoubleStream.of(0.1, 0.2).sum();

System.out.println(total);
// Yields close to 0.3, yet never use == to test general floating-point
// calculations assuming exact decimal arithmetic.
```

The same floating-point calculation does not necessarily yield **identical result bits** when addition grouping changes. Because floating-point arithmetic is not strictly associative:

\[
(a+b)+c \quad\text{can differ from}\quad a+(b+c).
\]

In parallel processing, accumulators can combine partitions in different orders. Therefore evaluate `double` aggregations within acceptable error tolerances rather than applying real-number algebra as a bit-for-bit guarantee.

### NaN, Infinity, and Measurement Data

`DoubleStream` can contain `Double.NaN` and `Double.POSITIVE_INFINITY`:

```java
import java.util.stream.DoubleStream;

double[] validMeasurements = DoubleStream.of(
    1.2, Double.NaN, 3.4, Double.POSITIVE_INFINITY
).filter(Double::isFinite)
 .toArray();

// [1.2, 3.4]
```

`filter(Double::isFinite)` expresses a policy **dropping non-finite values**. However, NaN/infinity can indicate sensor faults or failures needing reporting; not every system is permitted to discard them silently.

### Floating-Point Checks Should Use an Appropriate Tolerance

```java
static boolean approximatelyEqual(
        double actual,
        double expected,
        double tolerance) {
    return Math.abs(actual - expected) <= tolerance;
}
```

This helper fits only when values and tolerance are well-matched to the problem domain; for very large or tiny numbers, **relative tolerance**, NaN/infinity handling, or another comparison strategy may be required.

When **exact money** is needed, prefer decimal representations or exact integer minor units instead of floating-point tolerances.

## 16. Collecting Data: Primitive Array or Wrapper List?

Primitive streams support `toArray()` directly:

```java
import java.util.stream.IntStream;

int[] squares = IntStream.rangeClosed(1, 4)
    .map(n -> n * n)
    .toArray();

// [1, 4, 9, 16]
```

`IntStream.toArray()` returns `int[]`, not `Integer[]`.

When an API needs `List<Integer>`:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> squares = IntStream.rangeClosed(1, 4)
    .map(n -> n * n)
    .boxed()
    .collect(Collectors.toList());

System.out.println(squares); // [1, 4, 9, 16]
```

When an API needs `Integer[]`:

```java
Integer[] boxedArray = IntStream.of(1, 2, 3)
    .boxed()
    .toArray(Integer[]::new);
```

### Why Is `IntStream.collect(Collectors.toList())` Invalid?

`Collectors.toList()` is a collector for `Stream<T>`, whereas `IntStream.collect` uses **a specialized contract**:

```java
<R> R collect(
    Supplier<R> supplier,
    ObjIntConsumer<R> accumulator,
    BiConsumer<R, R> combiner
);
```

It has no overload taking `Collector<? super Integer,...>` like `Stream<T>.collect`. Thus, to use general collectors like `Collectors.groupingBy` or `Collectors.toList`, convert back to `Stream<Integer>` via `boxed()` or `mapToObj`.

### Accumulating Directly Without Boxing Every Element

```java
import java.util.stream.IntStream;

StringBuilder joined = IntStream.of(1, 2, 3)
    .collect(
        StringBuilder::new,
        (builder, n) -> {
            if (builder.length() > 0) builder.append(",");
            builder.append(n);
        },
        (left, right) -> {
            if (right.length() > 0) {
                if (left.length() > 0) left.append(",");
                left.append(right);
            }
        }
    );

System.out.println(joined); // 1,2,3
```

This illustrates `IntStream.collect` using a mutable accumulator **local to the aggregation**. When running in parallel, the combiner must merge partial pieces accurately. If only simple string joining is needed, a clearer version is:

```java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

String joined = IntStream.of(1, 2, 3)
    .mapToObj(Integer::toString)
    .collect(Collectors.joining(","));

System.out.println(joined); // 1,2,3
```

The second option creates strings per element because **the output genuinely is strings**, not out of careless numeric boxing.

## 17. `mapToObj`, `boxed`, and `Collectors` in Business Data

Suppose we need an order-quantity report by rule:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<Integer> quantities = Arrays.asList(1, 2, 2, 3, 3, 3);

Map<Integer, Long> frequency = quantities.stream()
    .collect(Collectors.groupingBy(
        number -> number,
        Collectors.counting()
    ));

System.out.println(frequency.get(3)); // 3
```

Here we need a **Map with `Integer` keys**, so an object Stream is natural.

If data starts in an `IntStream`, box right where the collector needs it:

```java
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

Map<Integer, Long> frequency = IntStream.of(1, 2, 2, 3, 3, 3)
    .boxed()
    .collect(Collectors.groupingBy(
        number -> number,
        Collectors.counting()
    ));
```

Using primitive streams for every single stage is not an end in itself. **Output contracts** may demand Maps, Lists, or domain objects; boxing there is intentional.

### With Object Lists, You Can Group Directly

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Item(String category, int quantity) {} // Java 16+.

List<Item> items = List.of(
    new Item("A", 2),
    new Item("B", 3),
    new Item("A", 4)
);

Map<String, Integer> totals = items.stream()
    .collect(Collectors.groupingBy(
        Item::category,
        Collectors.summingInt(Item::quantity)
    ));

System.out.println(totals.get("A")); // 6
```

`Collectors.summingInt` accepts a `ToIntFunction<Item>`, aggregating numbers from objects without constructing a separate `IntStream` beforehand. Still, map values remain `Integer` per the collector contract.

This example uses `record` and `List.of`, requiring **Java 16+**. Core Stream API features in `java.util.stream` have existed since **Java 8**.

## 18. Lazy Evaluation and Single-Use Streams

Streams are not collections pre-populated with results. Intermediate operations like `map`, `mapToInt`, `filter`, and `boxed` **build a pipeline lazily**, after which a terminal operation triggers traversal.

```java
import java.util.stream.IntStream;

IntStream prepared = IntStream.rangeClosed(1, 3)
    .map(n -> {
        System.out.println("Computing " + n);
        return n * 2;
    });

// No "Computing ..." lines have been printed by the lines above.

int total = prepared.sum();
// Now the pipeline is traversed and prints for processed elements.

System.out.println(total); // 12
```

The logging lambda above solely observes evaluation timing. In production pipelines, keep callbacks **free of external state interference**: ordering, counts, and optimizations vary by terminal operation and execution strategy.

### A `Stream` Is Not an Arbitrarily Reusable Collection

```java
int[] data = {2, 4, 6};

int total = java.util.Arrays.stream(data).sum();
long count = java.util.Arrays.stream(data).count();
```

Two calls to `Arrays.stream(data)` create **two independent streams**, which is valid. If you assign one stream to a variable and call `sum`, you cannot reuse that variable to call `count` afterward.

### Side Effects in Pipelines Cause Confusion

Never use `peek` for state updates that **must be guaranteed to happen**. Some terminal operations optimize away intermediate steps when the outcome is already determined, and parallel pipelines differ in ordering.

To log, persist, or call services, place side effects at **controlled boundaries**, rather than hiding them inside callbacks assumed pure by business logic.

## 19. Parallel Streams, Ordering, and Accumulator Responsibilities

Primitive streams also support `parallel()`:

```java
import java.util.stream.IntStream;

long total = IntStream.rangeClosed(1, 1_000_000)
    .parallel()
    .asLongStream()
    .sum();

System.out.println(total); // 500000500000
```

Here `long` addition does not overflow on the sample range; standard aggregation handles combining elements. Yet **parallel is not always faster**: splitting overhead, coordination, memory, cache effects, and workload shape all matter.

### Never Arbitrarily Share a Mutable Accumulator

Dangerous example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = new ArrayList<>();

// Unsafe: ArrayList mutated concurrently across threads.
// IntStream.range(0, 10_000).parallel()
//     .forEach(values::add);
```

Instead of mutating a shared collection, use terminal operations with proper aggregation and combining contracts:

```java
int[] values = IntStream.range(0, 10_000)
    .parallel()
    .toArray();
```

### Associativity and Arithmetic

Parallel reductions require associative combining operators per contract. 32-bit modulo `int` addition is associative under `int` overflow semantics, yet **may not give the required mathematical value**. `double` addition is not strictly associative over real numbers due to floating-point rounding.

Do not assume “parallel produces bit-identical results” merely because an operation **looks like** addition. When strict correctness or reproducibility matters, pick appropriate numeric types, ordering, and algorithms.

### `findFirst` and `findAny`

`findFirst` preserves the first element in encounter order if ordered; `findAny` picks any matching element, especially useful when order is unneeded in parallel pipelines.

Use `findAny` when business rules genuinely do not care which matching element is picked; never use it assuming it returns the same element as `findFirst`.

## 20. Performance: When Do Primitive Streams Help?

The most noticeable gains appear on **numeric-heavy hot paths**, especially when:

- Data starts as `int[]`, `long[]`, or `double[]`.
- The pipeline consists purely of arithmetic/filter/map/aggregate steps.
- Datasets are large and boxing/unboxing counts would be substantial.
- The final output is a number, primitive array, or statistics.
- All stages stay primitive without hopping back to wrappers prematurely.

Example:

```java
int[] measurements = {10, 20, 30, 40};

long total = java.util.Arrays.stream(measurements)
    .filter(n -> n >= 20)
    .asLongStream()
    .sum();

System.out.println(total); // 90
```

A traditional `for` loop can be even faster or clearer in some cases. The Stream API is a **pipeline expression**, not a guarantee to outperform loops.

### When Should You Not Force Primitive Streams?

- Output requires `Map<K,V>` or multi-field domain objects.
- Data carries `null` with important business meaning.
- High-precision types like `BigDecimal` or `BigInteger` are required.
- The pipeline is I/O-bound rather than CPU-bound over many numbers.
- Boxing affects only a handful of elements trivially.
- Converting back and forth hurts readability with no measured gain.

### Measure Instead of Guessing

Proper benchmarks must account for:

1. **JVM warm-up** and JIT compilation.
2. **Consuming actual results** to avoid dead-code elimination.
3. Distinguishing **allocations/GC** from CPU time.
4. Using tools like **JMH** for reliable benchmarks instead of single `System.nanoTime()` calls.
5. Testing **realistic volumes and data distributions**, including filter selectivity, collection sizes, and callback complexity.

Reducing boxing does not mean primitive Streams allocate zero objects; evaluate the entire pipeline and end-to-end work.

## 21. Application Example: From Order Lines to Report

Suppose a sales report needs two outputs: total quantity and labels per product. Quantity math uses a primitive stream; label formatting uses an object Stream.

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.stream.Collectors;

final class OrderLine {
    private final String sku;
    private final int quantity;

    OrderLine(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    String sku() { return sku; }
    int quantity() { return quantity; }
}

List<OrderLine> lines = Arrays.asList(
    new OrderLine("BOOK", 2),
    new OrderLine("PEN", 5),
    new OrderLine("CASE", 3)
);

IntSummaryStatistics quantityStats = lines.stream()
    .mapToInt(OrderLine::quantity)
    .summaryStatistics();

List<String> labels = lines.stream()
    .map(line -> line.sku() + ": " + line.quantity())
    .collect(Collectors.toList());

System.out.println(quantityStats.getSum()); // 10
System.out.println(quantityStats.getMax()); // 5
System.out.println(labels); // [BOOK: 2, PEN: 5, CASE: 3]
```

**Why two pipelines?** Both computations serve distinct goals. The source `List<OrderLine>` can be traversed multiple times; each `stream()` call builds a fresh pipeline.

From this, note a design principle:

- Use `mapToInt` when **stepping out of object models briefly for numeric arithmetic**.
- Use `map` when **converting an object into another object or display label**.
- Use `summaryStatistics` when needing **multiple numeric metrics in one pass**.
- Do not pass a mutable accumulator into an immutable core; extract a separate value object if stability is needed.

### Large Total Quantities

If summing many lines could exceed `int` range, substitute:

```java
long totalQuantity = lines.stream()
    .mapToInt(OrderLine::quantity)
    .asLongStream()
    .sum();
```

You still must verify `long` bounds per contract at huge scales, yet this widening prevents `int` overflow for totals fitting `long`.

## 22. Common Mistakes and Misconceptions

| Misconception / bug | Reality | Improvement |
| --- | --- | --- |
| “`IntStream` is just `Stream<Integer>` renamed” | Different interfaces, APIs, and element types | Check the type at each stage |
| “`Stream<int>` is valid” | Java generics reject primitive type arguments | Use `IntStream` or `Stream<Integer>` |
| “`Stream.of(intArray)` streams each number” | Creates `Stream<int[]>` holding one array element | Use `Arrays.stream(intArray)` |
| “`boxed()` is free” | May allocate wrappers and add conversion cost | Box only when target APIs need it |
| “`IntStream` allocates zero objects” | Pipeline/accumulators can still allocate | Evaluate total cost |
| “`map` on `IntStream` can return strings” | `IntStream.map` takes `int → int` | Use `mapToObj` |
| “`List.copyOf` and primitive streams treat null identically” | Primitive streams forbid null; wrapper sources can hold it | Define null policy before unboxing |
| “`sum()` is always accurate enough” | `int` and `long` can overflow | Widen in time or use `BigInteger` |
| “`map(n -> n*n).asLongStream()` avoids overflow” | `int` multiplication overflows before widening | `mapToLong(n -> (long)n*n)` |
| “`long → double` is always exact” | Loses precision for large integers | Keep `long` or exact numeric types |
| “The average of an empty set is 0” | `average()` returns an empty Optional | Handle absence explicitly |
| “`summaryStatistics` is an immutable object” | It is a stateful mutable accumulator | Snapshot values if immutability is needed |
| “Calling `sum` then `count` on one stream” | Streams are consumed once | Open fresh streams or use summary statistics |
| “`peek` always runs so it fits mandatory logging” | Optimizations can skip unneeded stages | Place effects at boundaries |
| “`parallel()` is always faster” | Has overhead, ordering, and effect interactions | Benchmark workloads and verify associativity |
| “`Collectors.toList()` works directly on `IntStream`” | Primitive `collect` has a different signature | Use `boxed().collect(...)` or specialized collectors |
| “Every number should become primitive” | Some domains need `BigDecimal`, nulls, or objects | Choose by data meaning and API |

## 23. Process for Selecting and Converting Stream Types

When designing a Java pipeline, follow this sequence:

**Step 1 — Identify source data.** `int[]` array, `List<Integer>`, or `List<Product>`? Source type sets the starting Stream flavor.

**Step 2 — Identify the real target type.** A `long` sum, `int[]` array, `List<String>`, or `Map<K,V>`? Never pick boxing before knowing the output.

**Step 3 — Set a missing-value policy.** If the source is `Stream<Integer>` possibly holding `null`, decide whether to skip, reject, or substitute.

**Step 4 — Pick appropriately typed callbacks.** `mapToInt` when extracting one `int`, `flatMapToInt` when one element yields multiple ints, `mapToObj` when turning numbers into objects.

**Step 5 — Check numeric ranges.** Could the sum overflow `int`? Does multiplication happen before or after widening? Could `double` lose precision?

**Step 6 — Pick the terminal operation.** `sum`, `average`, `summaryStatistics`, `toArray`, or a collector, matching goal and Stream flavor.

**Step 7 — Keep pipelines readable.** Avoid bouncing `Stream<Integer> → IntStream → Stream<Integer>` without clear purpose.

**Step 8 — Check laziness and single-use.** Is the source re-iterable? Is there a terminal operation? Any hidden side effects?

**Step 9 — Test edge cases.** Empty streams, source `null`s, huge numbers, `NaN`, long sequences, ordering, and parallel parity.

**Step 10 — Measure before optimizing.** Prioritize correctness and business contracts first; change designs for speed only after reliable benchmarks.

## 24. Practice Exercises

### Exercise 1 — `Stream<Integer>` or `IntStream`?

Given two declarations:

```java
var a = java.util.stream.Stream.of(1, 2, 3);
var b = java.util.stream.IntStream.of(1, 2, 3);
```

What Stream flavor is each variable? On which can `sum()` be called directly?

**Answer:** `a` is `Stream<Integer>`, `b` is `IntStream`. `sum()` exists on `IntStream`, not as a terminal operation on `Stream<Integer>`. You can convert with `a.mapToInt(Integer::intValue).sum()`.

### Exercise 2 — Primitive Array as One Element or Many Elements?

```java
int[] data = {4, 5, 6};
long a = java.util.stream.Stream.of(data).count();
long b = java.util.Arrays.stream(data).count();
```

What are `a` and `b`?

**Answer:** `a == 1` because `Stream.of(data)` holds one array object; `b == 3` because `Arrays.stream(data)` creates a three-element `IntStream`.

### Exercise 3 — When to Use `mapToObj`?

You have `IntStream.of(10, 20)` and want strings `"Price 10"`, `"Price 20"`. Use `map` or `mapToObj`?

**Answer:** `mapToObj(n -> "Price " + n)` because the result type is `String`; `IntStream.map` only returns `int`.

### Exercise 4 — Avoiding Overflow in the Right Place

Compute the sum of squares of `50_000` and `60_000`, returning `long`. Why is `map(n -> n*n).asLongStream().sum()` dangerous?

**Answer:** `n*n` runs in `int` and can overflow before widening to `long`. Use `mapToLong(n -> (long)n*n).sum()`; result `6_100_000_000L`.

### Exercise 5 — Empty Stream and Optional

What does `IntStream.empty().average()` return? Should it be treated mathematically as `0.0`?

**Answer:** Returns `OptionalDouble.empty()`. An empty Stream has no average; use `orElse(0.0)` only when the caller defines an explicit fallback policy.

### Exercise 6 — Skip Null or Report Error?

`List<Integer> values = Arrays.asList(5, null, 7);`. What can happen in `values.stream().mapToInt(Integer::intValue).sum()`?

**Answer:** Unboxing the null element throws `NullPointerException`. Use `filter(Objects::nonNull)` if skipping missing data fits the contract; if null is an error, validate and report instead of silently dropping it.

### Exercise 7 — Converting to List

From `IntStream.rangeClosed(1, 3)`, write how to create `List<Integer>`.

**Answer:**

```java
java.util.List<Integer> numbers =
    java.util.stream.IntStream.rangeClosed(1, 3)
        .boxed()
        .collect(java.util.stream.Collectors.toList());
```

Result contains `1, 2, 3`. Boxing is appropriate because `List<Integer>` requires wrappers.

### Exercise 8 — `mapToInt` or `flatMapToInt`?

Each `Batch` object holds an `int[] quantities` array. To concatenate all quantities across batches into a single `IntStream`, which method on `Stream<Batch>` should you use?

**Answer:** `flatMapToInt(batch -> Arrays.stream(batch.quantities()))`, because one batch yields **multiple** `int` values. `mapToInt` yields only one `int` per batch.

### Exercise 9 — `LongStream` to `DoubleStream`

Why can converting `9_007_199_254_740_993L` to `double` lose precision?

**Answer:** That value exceeds `2^53`, whereas `double` has finite integer precision. `LongStream.asDoubleStream()` cannot represent all `long` values exactly; keep integer or exact numeric types when losing bits is unacceptable.

### Exercise 10 — One Stream or Multiple Metrics?

You need count, sum, min, and max from a list of numbers. Can you call `sum` and then `count` on the same `IntStream` variable? What is the proper approach?

**Answer:** No; terminal operations consume the stream. Use `summaryStatistics()` to compute multiple metrics in one pass, or create a fresh stream per operation when warranted.

### Exercise 11 — Does Parallel Turn Callbacks Pure?

Is `IntStream.range(...).parallel().forEach(n -> sharedList.add(n))` safe with an `ArrayList`?

**Answer:** No. `ArrayList` is mutated concurrently without synchronization, risking lost data or errors. Use a proper collector/`toArray`, or a coordination structure with an explicit thread-safety contract.

### Exercise 12 — Choosing the Semantically Right API

You have monetary values as `BigDecimal` and need exact addition. Should you convert everything to `double` to use `DoubleStream.sum()`?

**Answer:** No, if the domain requires decimal precision. Use `Stream<BigDecimal>.reduce(BigDecimal.ZERO, BigDecimal::add)` or an appropriate money model. Correctness matters more than keeping pipelines primitive.

## 25. Summary

**Primitive streams** (`IntStream`, `LongStream`, `DoubleStream`) process primitive numeric values directly with specialized callbacks and terminal operations. Compared to `Stream<Integer>`/`Stream<Long>`/`Stream<Double>`, they avoid much intermediate boxing/unboxing and supply built-in `sum`, `average`, `summaryStatistics`, and `toArray` returning primitive arrays.

Choose conversions by **semantics and type contracts**: `Stream<T>.mapToInt` to extract numbers; `IntStream.mapToObj` to build objects; `boxed` when generic APIs require wrappers; `asLongStream` or `mapToLong` to widen before computations that could overflow `int`. Yet converting `long` to `double` can lose precision, `sum` can overflow, `OptionalDouble.empty()` is not a mean of 0, and primitive streams cannot hold `null`.

In functional design, use primitive streams to express numeric pipelines cleanly, keep transformations pure where possible, isolate effects outside pipelines, and respect lazy evaluation. **Choose Stream flavors to clarify data and preserve correctness first, then optimize performance through measurement**—not every boxing step is wrong, nor should every numeric calculation be forced into primitives.
