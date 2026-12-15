# Boxing, Unboxing, and Numeric Processing Cost in Primitive Streams (Java 8)

> **Scope:** `IntStream`, `LongStream`, `DoubleStream`, and conversions with `Stream<Integer>`, `Stream<Long>`, and `Stream<Double>`. These APIs were introduced in Java 8 and are **still applicable in modern Java**. The focus is on accurately understanding boxing/unboxing, its impact on memory and numeric computation, and how to properly benchmark performance. The Java snippets use Java 8-compatible APIs and run on JDK 17+.

## 1. Essential Distinction: Primitive Values vs. Wrapper Objects

In Java, `int` is a **primitive type**, whereas `Integer` is a **reference type** (wrapper). The same applies to `long/Long` and `double/Double`.

- **Boxing:** converting a primitive value to its wrapper, e.g., `int` → `Integer`.
- **Unboxing:** extracting the primitive value from a wrapper, e.g., `Integer` → `int`.
- **Autoboxing / auto-unboxing:** the compiler automatically inserts the appropriate conversions into expressions and method calls; this does not guarantee zero runtime cost.

```java
int primitive = 42;
Integer wrapped = primitive; // Autoboxing: equivalent to Integer.valueOf(primitive)
int again = wrapped;         // Unboxing: equivalent to wrapped.intValue()

Integer missing = null;
// int broken = missing;      // Throws NullPointerException if executed.
```

Superficially both variables hold "42", but their models differ:

| Property | `int` | `Integer` |
| --- | --- | --- |
| Nature | 32-bit signed primitive value | Wrapper object/reference |
| Can hold `null`? | No | Yes |
| Arithmetic operations | Directly on the primitive type | Usually requires unboxing to perform operations |
| Use in generics `List<T>` / `Stream<T>` | Cannot use `T=int` directly | Uses `Integer` |
| Storage | Depends on variable location and JVM optimizations | Has a reference; objects may be allocated/retained depending on context |

**Do not assume every autoboxing operation necessarily allocates a new object.** Wrappers can be cached, and modern JVMs can optimize away some allocations via escape analysis/scalar replacement. Actual cost depends on code, data, and runtime configuration. Nevertheless, a structure like `List<Integer>` remains a collection **of references to `Integer`**, unlike `int[]` which stores `int` values directly.

### Where Does Autoboxing Appear in Streams?

```java
Stream<Integer> boxedStream = Stream.of(1, 2, 3);
// Stream<T> requires T to be a reference type, so ints become Integers.

int total = boxedStream
        .mapToInt(Integer::intValue)
        .sum(); // 6
```

`Stream<Integer>` processes reference elements of type `Integer`. Calling `mapToInt(Integer::intValue)` converts the elements back to `int`; if the source is already a list of wrappers, you cannot "erase" the prior wrapper storage cost merely by unboxing in a later step.

## 2. Why Does Java Have `IntStream`, `LongStream`, and `DoubleStream`?

`Stream<T>` uses generics, and Java generics do not accept primitive types `int`, `long`, or `double` directly as type arguments. Java provides three **primitive specializations** of Stream:

| Primitive stream | Element type | Notable terminal operations |
| --- | --- | --- |
| `IntStream` | `int` | `sum()`, `average()`, `min()`, `max()`, `summaryStatistics()` |
| `LongStream` | `long` | `sum()`, `average()`, `min()`, `max()`, `summaryStatistics()` |
| `DoubleStream` | `double` | `sum()`, `average()`, `min()`, `max()`, `summaryStatistics()` |

These pipelines use primitive-specialized functional interfaces such as `IntPredicate`, `IntUnaryOperator`, `IntConsumer`, and `ToIntFunction<T>` instead of requiring `Integer` at every step.

Example comparing the same summation:

```java
// Processes wrapper types; reduce may involve wrapper/primitive conversions.
int boxedTotal = Stream.of(1, 2, 3, 4, 5)
        .reduce(0, Integer::sum);

// Primitive pipeline preserves int type from source to terminal.
int primitiveTotal = IntStream.of(1, 2, 3, 4, 5)
        .sum();
// Both yield 15.
```

For bulk numeric processing, `IntStream` can avoid boxing at many points along the pipeline. This is a design rationale worth considering, **not a guarantee that every program using `IntStream` is faster** than a `for` loop or a boxed pipeline under all conditions.

**Numeric type note:** The Java Stream API has no specialized `FloatStream`, `ByteStream`, `ShortStream`, or `CharStream`. For `byte`, `short`, and `char`, many calculations can be widened to `int` and processed with `IntStream`. Conversions must account for signedness/width rules and data semantics.

## 3. Key Conversion Gateways in a Pipeline

### 3.1. Creating a Primitive Stream from a Primitive Source

```java
int[] values = {1, 2, 3, 4, 5};

IntStream byArray = Arrays.stream(values);
IntStream byOf = IntStream.of(1, 2, 3, 4, 5);
IntStream byRange = IntStream.range(1, 6);          // 1..5, excluding 6
IntStream byClosed = IntStream.rangeClosed(1, 5);  // 1..5, including 5
```

The lines above illustrate **four separate ways to create a stream**; each stream is consumed once by a terminal operation. `Arrays.stream(int[])` and `IntStream.of(int...)` produce an `IntStream` directly. `range` is suited for numeric/index sequences; avoid building a `List<Integer>` solely to hold consecutive integers.

A type pitfall:

```java
long one = Stream.of(values).count();     // 1: Stream<int[]> containing one array.
long five = Arrays.stream(values).count(); // 5: IntStream containing five ints.
```

`Stream.of(int[])` **does not** flatten an `int[]` array into `Stream<Integer>`. If you need to go from an array to a wrapper stream, use `Arrays.stream(values).boxed()`.

### 3.2. `boxed()`: Primitive → Wrapper Stream

```java
IntStream ints = IntStream.rangeClosed(1, 3);
Stream<Integer> objects = ints.boxed(); // Stream<Integer>: 1, 2, 3
```

`boxed()` also exists on `LongStream` and `DoubleStream`, yielding `Stream<Long>` and `Stream<Double>` respectively. Place `boxed()` near the **boundary where objects are actually needed**, such as passing a `List<Integer>`, using a reference-type collector, or merging with an object source.

```java
List<Integer> ids = IntStream.rangeClosed(1, 3)
        .boxed()
        .collect(Collectors.toList());
// ids = [1, 2, 3] (Collectors.toList is a Java 8 API)
```

Note: `boxed()` does not guarantee allocating a new object for every value; the runtime may cache or optimize. What the type system guarantees is that after this call the pipeline has type `Stream<Integer>`, and downstream APIs operate on reference types.

### 3.3. `mapToInt`, `mapToLong`, `mapToDouble`: Object → Primitive

```java
List<Integer> ids = Arrays.asList(1, 2, 3);
int total = ids.stream()
        .mapToInt(Integer::intValue)
        .sum(); // 6

List<String> names = Arrays.asList("Java", "Stream", "API");
int lengthSum = names.stream()
        .mapToInt(String::length)
        .sum(); // 4 + 6 + 3 = 13
```

The `names` case is notable: the source consists of `String` objects, yet **the mapper returns `int`**; we can keep a primitive pipeline from that transformation to the terminal operation without creating intermediate `Integer` objects.

Choose a mapper returning a sufficiently wide type if the result may exceed the `int` limit:

```java
long totalLength = names.stream()
        .mapToLong(String::length)
        .sum();
```

### 3.4. `mapToObj`: Primitive → Object Without Necessarily Going Through a Wrapper

```java
List<String> labels = IntStream.range(1, 4)
        .mapToObj(n -> "item-" + n)
        .collect(Collectors.toList());
// [item-1, item-2, item-3]
```

`mapToObj` invokes `IntFunction<? extends U>` to produce an object of type `U`. This is an **intentional conversion to the needed object type**; in this example `U=String`, so there is no need to "box `int` into `Integer` before creating the `String`" per the API contract.

### 3.5. Widening Primitives Before Summing

```java
long total = IntStream.of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum(); // 2_147_483_648L
```

`asLongStream()` converts each `int` to `long` in the pipeline; it is appropriate for avoiding 32-bit sum overflow when the result fits within `long`. You must widen **before** the terminal `sum()`: if `IntStream.sum()` has already overflowed, assigning the result to a `long` afterward will not recover the true value.

## 4. Complete Example: Observing Conversions and Numeric Results

This program demonstrates separate branches: primitive sum, boxing to a List, unboxing back when summing, squaring/statistics, handling `null`, widening `int` to `long`, and the array-source pitfall.

Save verbatim to **`PrimitiveBoxingDemo.java`**:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class PrimitiveBoxingDemo {
    public static void main(String[] args) {
        int[] raw = {1, 2, 3, 4, 5};

        // Keep the primitive pipeline and widen to long when summing.
        long sumPrimitive = Arrays.stream(raw).asLongStream().sum();

        // Convert to Integer only when a List<Integer> is needed.
        List<Integer> boxed = Arrays.stream(raw)
                .boxed()
                .collect(Collectors.toList());

        // Source is already List<Integer>; unbox when performing arithmetic.
        long sumAfterUnboxing = boxed.stream()
                .mapToInt(Integer::intValue)
                .asLongStream()
                .sum();

        int sumOfSquares = IntStream.rangeClosed(1, 5)
                .map(n -> n * n)
                .sum();

        OptionalDouble average = Arrays.stream(raw).average();
        IntSummaryStatistics stats = Arrays.stream(raw).summaryStatistics();

        // Same data, different arithmetic width.
        int overflowed = IntStream.of(Integer.MAX_VALUE, 1).sum();
        long widened = IntStream.of(Integer.MAX_VALUE, 1)
                .asLongStream()
                .sum();

        // Unboxing null throws NPE; filter out nulls before mapToInt.
        List<Integer> nullable = Arrays.asList(7, null, 9);
        int withoutNull = nullable.stream()
                .filter(Objects::nonNull)
                .mapToInt(Integer::intValue)
                .sum();

        // An int[] is a single element in Stream<int[]>.
        long arrayAsSingleObject = Stream.of(raw).count();
        long arrayAsPrimitiveElements = Arrays.stream(raw).count();

        // Convert to object at the exact point where String is actually needed.
        List<String> labels = IntStream.range(1, 4)
                .mapToObj(n -> "item-" + n)
                .collect(Collectors.toList());

        System.out.println("Primitive sum: " + sumPrimitive);
        System.out.println("Boxed list: " + boxed);
        System.out.println("Unboxed sum: " + sumAfterUnboxing);
        System.out.println("Squares sum: " + sumOfSquares);
        System.out.println("Average: " + average.orElse(Double.NaN));
        System.out.println("Statistics: count=" + stats.getCount()
                + ", sum=" + stats.getSum()
                + ", min=" + stats.getMin()
                + ", max=" + stats.getMax());
        System.out.println("Int overflow sum: " + overflowed);
        System.out.println("Long sum: " + widened);
        System.out.println("Non-null sum: " + withoutNull);
        System.out.println("Stream.of(int[]) count: " + arrayAsSingleObject);
        System.out.println("Arrays.stream(int[]) count: " + arrayAsPrimitiveElements);
        System.out.println("Labels: " + labels);

        if (sumPrimitive != 15 || sumAfterUnboxing != 15
                || !boxed.equals(Arrays.asList(1, 2, 3, 4, 5))
                || sumOfSquares != 55
                || average.orElse(Double.NaN) != 3.0
                || stats.getCount() != 5 || stats.getSum() != 15
                || stats.getMin() != 1 || stats.getMax() != 5
                || overflowed != Integer.MIN_VALUE
                || widened != 2147483648L || withoutNull != 16
                || arrayAsSingleObject != 1 || arrayAsPrimitiveElements != 5
                || !labels.equals(Arrays.asList("item-1", "item-2", "item-3"))) {
            throw new AssertionError("Unexpected result");
        }
        System.out.println("Checks passed.");
    }
}
```

Run with JDK 17+; the `--release 8` flag confirms the code uses only Java 8-compatible syntax and APIs:

```bash
javac --release 8 PrimitiveBoxingDemo.java
java PrimitiveBoxingDemo
```

**Example stdout (run on OpenJDK 24):**

```text
Primitive sum: 15
Boxed list: [1, 2, 3, 4, 5]
Unboxed sum: 15
Squares sum: 55
Average: 3.0
Statistics: count=5, sum=15, min=1, max=5
Int overflow sum: -2147483648
Long sum: 2147483648
Non-null sum: 16
Stream.of(int[]) count: 1
Arrays.stream(int[]) count: 5
Labels: [item-1, item-2, item-3]
Checks passed.
```

**How to read the output:**

- `sumPrimitive` and `sumAfterUnboxing` are both **15**: boxing/unboxing does not itself alter the integer result of valid arithmetic; the difference lies in data types and *potential* overhead.
- `boxed` actually has type `List<Integer>`, whereas `raw` is `int[]`.
- `average` returns `OptionalDouble` because an empty source has no average; `summaryStatistics` gives `count/sum/min/max` equal to **5/15/1/5**.
- `overflowed` becomes **-2147483648** due to `int` addition overflow; `widened` becomes **2147483648** because it converts to `LongStream` before summing.
- `withoutNull` returns **16** after excluding `null`; calling `Integer::intValue` on `null` would throw `NullPointerException`.
- `arrayAsSingleObject` is **1** because `Stream.of(raw)` contains one element of type `int[]`; `arrayAsPrimitiveElements` is **5** because `Arrays.stream(raw)` streams the five integers.

The program intentionally creates **fresh** streams for each computation; a Stream that has executed a terminal operation (`sum`, `collect`, `count`, etc.) cannot be reused.

## 5. Where Does Numeric Processing Cost Come From?

### 5.1. Boxing Cost

For a source with many `int` values, a pipeline that creates wrappers may need to represent each value as an `Integer` instead of a primitive. Depending on the case, costs may include:

1. **Object creation/retention:** some wrappers may need to be allocated; GC may have to manage live objects.
2. **Memory footprint and references:** `List<Integer>` typically holds an array of references plus wrapper objects; `int[]` stores `int` values contiguously in the array, which can save memory and improve data locality.
3. **Indirection:** reading an `Integer` element typically requires dereferencing a reference and then reading the value; `int[]` accesses the primitive directly at the index.
4. **Unboxing and null checks:** when an API expects `int`, wrapper values must be unboxed; if `null`, an error occurs.

These are **potential sources of cost**, not a rigid formula that "every boxing = one allocation + one cache miss." The JVM has caches and various optimizations. Results depend on data, wrapper usage, hot paths, JDK/JIT version, and measurement environment.

### 5.2. Lambda and Stream Overhead Also Matter

An `IntStream` pipeline avoids per-element boxing caused by `Stream<Integer>`, yet still incurs pipeline construction, dispatch, traversal, and intermediate-operation overhead. HotSpot may inline or fuse multiple steps, but the degree of optimization is not guaranteed by the API.

With few elements, a simple `for` loop can be competitive with or faster than a Stream pipeline. With large volumes, primitive pipelines sometimes show a clear advantage over boxed pipelines; however, **there is no absolute performance ranking** based solely on API names.

### 5.3. When Boxing Is Reasonable

Do not "avoid wrappers at all costs." `Integer` remains necessary or natural in situations such as:

- Public APIs/collections accepting `List<Integer>`, `Map<Integer, ...>`, or `Stream<Integer>`;
- Results that need to distinguish **no value** via `null` at a defined boundary (with careful null handling);
- Outputs requiring objects with behavior or generic APIs;
- Other business processing costs dominate conversion overhead, and measurements show optimization is negligible.

A generally sound design is to **keep numbers as primitives for as long as computation requires, then box when entering APIs that need objects**; avoid pointless `boxed().mapToInt(...).boxed()` round-trips.

## 6. Correctness Matters More Than Speed

### 6.1. Nulls When Unboxing

```java
List<Integer> numbers = Arrays.asList(5, null, 7);

// Fails when null is present:
// int total = numbers.stream().mapToInt(Integer::intValue).sum();

int total = numbers.stream()
        .filter(Objects::nonNull)
        .mapToInt(Integer::intValue)
        .sum();
// total == 12
```

Dropping `null` is a **business decision**, not a mandatory default: some systems must raise a data error, some replace missing values with 0, and others track missing values separately. Do not silently filter out nulls if doing so distorts the meaning of the result.

### 6.2. Integer Overflow Occurs in Primitive Streams Too

```java
int wrong = IntStream.of(Integer.MAX_VALUE, 1).sum();
// -2147483648 due to 32-bit overflow.

long correctForTheseInputs = IntStream.of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum();
// 2147483648
```

`IntStream.sum()` returns `int`, whereas `LongStream.sum()` returns `long`. `IntSummaryStatistics.getSum()` returns `long`, though `long` also has limits and does not guarantee avoiding every overflow case. If you need addition that **throws on overflow**, consider `Math.addExact` on `long`; for sums larger than `long`, consider `BigInteger` or another data model.

**Distinction:** casting after the operation `(long) intSum` does not fix an `intSum` that has already overflowed. You must cast or widen **before the addition occurs**.

### 6.3. Floating-Point Numbers and Precision

`DoubleStream` avoids boxing between floating-point steps, but still obeys IEEE `double` floating-point rules:

- Not every decimal fraction can be represented exactly in binary.
- Floating-point addition can yield different results when grouping or order changes due to rounding; ideal real-number algebraic laws do not always hold bit-for-bit.
- Do not use `double` to store and sum monetary values requiring exact decimal precision; choose an integer minor-unit model or `BigDecimal` with an explicit rounding policy.

Primitive streams optimize numeric representation, **they do not alter the mathematical limits of `int/long/double`**.

### 6.4. Empty Streams and Specialized Optionals

`IntStream.min()` / `max()` return `OptionalInt`; `IntStream.average()` returns `OptionalDouble`. Unlike `Optional<Integer>` and `Optional<Double>`, these specialized optional wrappers hold primitive values directly per the API.

```java
OptionalDouble avg = IntStream.empty().average();
if (avg.isPresent()) {
    System.out.println(avg.getAsDouble());
} else {
    System.out.println("No elements to compute average");
}
```

Do not call `getAsInt()` or `getAsDouble()` on an empty optional. `sum()` of an empty stream is 0 by the additive identity, but that **does not mean** the data contained an element equal to 0.

## 7. Practical Pipeline Selection

### Case A — Source is `int[]` and numeric computation is needed

```java
int[] samples = {2, 4, 6, 8};

long total = Arrays.stream(samples)
        .filter(n -> n > 2)
        .asLongStream()
        .sum(); // 18
```

Keep the pipeline primitive; no boxing to `Integer` is needed.

### Case B — Source is `List<Integer>`

```java
List<Integer> samples = Arrays.asList(2, 4, 6, 8);

long total = samples.stream()
        .mapToLong(Integer::longValue)
        .sum(); // 20
```

The source already contains wrappers. `mapToLong` converts directly to primitive `long` for subsequent calculation without creating an intermediate `List<Long>`. This snippet assumes non-null elements.

### Case C — Source is objects, needing computation on a numeric property

```java
List<String> labels = Arrays.asList("one", "two", "three");

long totalChars = labels.stream()
        .mapToLong(String::length)
        .sum(); // 3 + 3 + 5 = 11
```

`String` is already an object; there is no need to start with `IntStream`—simply switch to a primitive stream when a transformation produces numbers.

### Case D — Grouping, sorting, or collecting objects is needed

```java
Map<Integer, Long> frequencies = IntStream.of(1, 2, 2, 3)
        .boxed()
        .collect(Collectors.groupingBy(
                Integer::intValue,
                Collectors.counting()));
// {1=1, 2=2, 3=1}; Map iteration order is not guaranteed.
```

At the `Map<Integer,Long>` boundary, both key and value types must be objects in Java generics. Boxing at this point is justified; if the problem only needs a sum, avoid creating an unnecessary Map.

### Case E — Avoiding a boxing-then-unboxing round-trip

```java
// Redundant conversion round-trip when only a sum is needed:
int wasteful = IntStream.range(1, 1000)
        .boxed()
        .mapToInt(Integer::intValue)
        .sum();

// Keep it primitive:
int betterShape = IntStream.range(1, 1000).sum();
// Both yield 499500.
```

The name `betterShape` refers to **cleaner API structure**, not a guaranteed measured speedup. The JVM may optimize away a boxed/unboxed round-trip in some contexts, but keeping types primitive throughout makes intent and type bounds explicit.

## 8. Properly Measuring Boxing Cost with JMH

If the question is "How much faster is `IntStream` than `Stream<Integer>`?", **merely reading source code is not enough**. Use OpenJDK's **JMH (Java Microbenchmark Harness)** to design controlled benchmarks.

A valid experiment should compare **under matching conditions**:

| Variable to control | How to handle it |
| --- | --- |
| Same realistic data | Same value distribution, source size, and null ratio if applicable |
| Same semantic result | Both code paths must yield the same sum; verify before measuring |
| Source creation included or excluded | Measure `int[]` vs. `List<Integer>` separately, and if needed, measure conversion cost between the two |
| JIT/warmup | Use JMH warmup, multiple iterations, and process forks |
| Prevent dead-code elimination | Return computed values from benchmark methods or use `Blackhole` per JMH guidelines |
| GC and allocation | Observe allocation/GC alongside time/throughput; do not measure CPU time alone |
| Environment | Record JDK/JVM, hardware, background load, JVM flags, and heap size |
| Parallelism | Measure parallel separately with appropriate parallelism level and source; do not assume parallel is faster by default |

**Suggested design** (two comparative benchmarks):

- `primitiveSum` reads the same `int[]` array and sums via `Arrays.stream(data).asLongStream().sum()`.
- `boxedSum` reads a pre-built `List<Integer>` source and sums via `list.stream().mapToLong(Integer::longValue).sum()`.
- If the goal is to measure **the cost of boxing from primitives into a list**, add a third benchmark covering `Arrays.stream(data).boxed().collect(Collectors.toList())`. That is a **different** measurement from merely consuming an existing list.

Do not wrap two pipelines in a single `System.nanoTime()` check and declare "N times faster"; such measurements are easily skewed by JIT compilation, warmup, OS scheduling, GC, dead-code elimination, and data-specific optimizations. JMH mitigates many biases, though well-designed benchmarks and result verification are still required.

In real applications, beyond microbenchmarks, measure **end-to-end latency, allocation, GC, and throughput** on realistic execution paths. Often the largest cost lies in I/O, parsing, data queries, or business logic rather than boxing.

## 9. Common Troubleshooting Table

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Want `Stream<int>` but compiler fails | Generic types do not accept primitives | Use `IntStream` or `Stream<Integer>` depending on the task |
| `Stream.of(intArray).count()` returns 1 | Stream contains a single `int[]` object | Use `Arrays.stream(intArray)` or `IntStream.of(intArray)` |
| `List<Integer>` with `null` throws `NullPointerException` | Unboxing during `mapToInt(Integer::intValue)` | Handle missing data intentionally |
| `IntStream.sum()` is negative despite all positive elements | `int` overflow | Widen to `LongStream` before summing; check `long` bounds |
| `Stream<Integer>.reduce(...)` looks verbose and hard to read | Using generic wrappers for simple numeric math | Consider `mapToInt(...).sum()` |
| `boxed().mapToInt(...)` just to sum | Unnecessary type round-trip | Keep the pipeline primitive when possible |
| Empty stream count/average handled incorrectly | Confusing `OptionalInt/OptionalDouble` with default numbers | Check `isPresent` or use `orElse` intentionally |
| Benchmark results fluctuate unpredictably | Warmup/JIT/GC/data source uncontrolled | Measure with JMH and cross-check in the real application |
| `parallel()` makes execution slower | Task splitting and combining overhead outweighs benefit | Use sequential as baseline, benchmark separately |
| Comparing `Integer` with `==` gives unexpected results | Comparing object references instead of values | Use `equals`/`Objects.equals`, avoid relying on wrapper caching |

## 10. Self-Check Exercises

1. Given `int[] data = {3, 4, 5}`, write a pipeline to compute the sum of squares **without using `boxed()`**. Answer: `Arrays.stream(data).map(n -> n*n).sum()` returns `50`.
2. Why does `IntStream.range(1, 4).boxed()` have type `Stream<Integer>` rather than `Stream<int>`? Answer: `Stream<T>` requires a reference type argument; `Integer` is the wrapper.
3. With `List<Integer> data = Arrays.asList(2, null, 8)`, why does `data.stream().mapToInt(Integer::intValue).sum()` fail? State an appropriate `null`-handling policy for your application.
4. Compute the result of `IntStream.of(Integer.MAX_VALUE, 1).sum()` and when `asLongStream()` is added before `sum()`. Answers are `-2147483648` and `2147483648L` respectively.
5. What does `Stream.of(new int[]{1,2,3}).count()` return? Answer: `1`, because the stream contains one array element.
6. Can we conclude that `IntStream` is always faster than a `for` loop or `Stream<Integer>` across all JDKs? Answer: no; controlled benchmarking and end-to-end verification are required.
7. When `List<Integer>` output is required, should `boxed()` be used? Yes: when the output format requires wrappers, boxing at the boundary is appropriate.
8. What does `IntStream.empty().average()` represent? Answer: `OptionalDouble.empty()`; do not treat "no data" as an average of 0 by default.

## Official and Still-Applicable References

- [Java SE 25 — `IntStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html): `boxed`, `mapToObj`, `asLongStream`, `sum`, `average`, `summaryStatistics`.
- [Java SE 25 — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `mapToInt`, `mapToLong`, object stream operations, and pipeline processing rules.
- [Java SE 25 — `LongStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/LongStream.html), [`DoubleStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/DoubleStream.html): corresponding primitive streams.
- [Oracle Java — Autoboxing and Unboxing](https://docs.oracle.com/javase/tutorial/java/data/autoboxing.html): fundamental boxing/unboxing mechanics since Java 5, still accurate for modern Java.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh): official benchmarking project explaining setup, execution, and benchmark design.

**Key takeaway:** `IntStream/LongStream/DoubleStream` help keep operations on primitives and avoid introducing wrappers in steps that **do not need** object types. Choose the right points for `boxed()`/`mapToInt()`/`mapToLong()`, manage `null` and overflow, and measure with JMH before drawing conclusions about speed.
