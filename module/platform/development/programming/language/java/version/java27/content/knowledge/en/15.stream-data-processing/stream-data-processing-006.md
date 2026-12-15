# Primitive Streams and Reducing Boxing Overhead

In Java 27, the Stream API has two groups for working with data: `Stream<T>` for objects and **primitive streams** consisting of `IntStream`, `LongStream`, and `DoubleStream`. When processing many numbers to filter, transform, sum, find the maximum, or compute statistics, using primitive streams at the right points can curb the creation and handling of wrapper objects such as `Integer`, `Long`, and `Double`.

This lesson belongs to the **Stream Data Processing** chapter, module **JAVA_VERSION_JAVA27 — Java 27 and Related Topics**. It focuses on APIs that are stable in Java SE 27 and remain relevant to modern applications. The goal is not to claim that primitive streams are always faster than every loop or every `Stream<T>`, but to understand **boxing/unboxing boundaries**, choose the right pipeline, and measure before optimizing.

After this lesson, you can:

- Distinguish `Stream<Integer>` from `IntStream` in types, APIs, and ability to avoid boxing.
- Create primitive streams from primitive arrays, numeric ranges, and object data.
- Convert using `mapToInt`, `mapToLong`, `mapToDouble`, `boxed`, and `mapToObj` at the right moments.
- Perform `sum`, `average`, `min`, `max`, `reduce`, and `summaryStatistics` without wrapping every numeric value in unnecessary objects.
- Recognize issues with `null`, integer overflow, floating-point numbers, and unfounded performance assumptions.

## 1. What Are Boxing and Unboxing?

Java has primitive types `int`, `long`, `double` and corresponding wrapper types `Integer`, `Long`, `Double`.

**Boxing** converts a primitive value into a wrapper; **unboxing** extracts the primitive value back from a wrapper:

```java
int quantity = 12;

Integer wrapped = quantity;  // Autoboxing: int -> Integer.
int restored = wrapped;      // Unboxing: Integer -> int.

System.out.println(restored); // 12
```

In the language model, a wrapper has object identity, can be stored in generic collections, and can be `null`. Primitive `int` cannot be `null` and suits direct arithmetic operations. Boxing many values in a pipeline can increase allocations, reference storage, memory accesses, and garbage collection activity; **the actual impact depends on the JVM/JIT, dataset size, and workload**.

```java
Integer missing = null;

// At runtime this throws NullPointerException when unboxing null:
// int value = missing;
```

Because Java generics do not accept primitives as standard type arguments, you cannot declare `Stream<int>` or `List<int>`. When you want a Stream to process `int` values directly, use `IntStream`.

## 2. Three Primitive Streams in Java 27

| Stream | Element Type | Corresponding Wrapper | Typical Transformations | Useful Terminal Operations |
|---|---|---|---|---|
| `IntStream` | `int` | `Integer` | `map(IntUnaryOperator)`, `filter(IntPredicate)` | `sum()`, `average()`, `min()`, `max()` |
| `LongStream` | `long` | `Long` | `map(LongUnaryOperator)`, `filter(LongPredicate)` | `sum()`, `average()`, `min()`, `max()` |
| `DoubleStream` | `double` | `Double` | `map(DoubleUnaryOperator)`, `filter(DoublePredicate)` | `sum()`, `average()`, `min()`, `max()` |
| `Stream<T>` | Object reference | Not fixed | `map(Function)`, `filter(Predicate)` | `collect(...)`, `reduce(...)`, `toList()` |

Intermediate methods on primitive streams such as `map` and `filter` use **specialized functional interfaces** (`IntUnaryOperator`, `IntPredicate`, etc.). The result after those transformations remains a primitive stream rather than wrapping each number into `Integer` or `Long` just to pass it to the next lambda.

Despite the name Stream, **no intermediate collection is required to be created after each `filter` or `map`**. A pipeline consists of a source, lazy intermediate transformations, and a terminal operation. A Stream is consumed once; to run a second terminal operation, create a new pipeline from the source.

## 3. Comparing `Stream<Integer>` with `IntStream`

Two programs summing from 1 to 5:

```java
import java.util.stream.IntStream;
import java.util.stream.Stream;

int sumObject = Stream.of(1, 2, 3, 4, 5)
        .filter(n -> n % 2 != 0)
        .map(n -> n * n)
        .reduce(0, Integer::sum);

int sumPrimitive = IntStream.of(1, 2, 3, 4, 5)
        .filter(n -> n % 2 != 0)
        .map(n -> n * n)
        .sum();

System.out.println(sumObject);    // 35
System.out.println(sumPrimitive); // 35
```

The business results are identical, yet there are differences:

- `Stream.of(1, 2, 3, 4, 5)` is a `Stream<Integer>`, because each `int` must conform to generic type `Integer`.
- `map` and `reduce` in the object pipeline operate on `Integer` values, which can trigger boxing/unboxing conversions.
- `IntStream.of(...)` holds `int` elements; `map`, `filter`, and `sum` process primitive values.
- In this summation example, `IntStream.sum()` expresses intent directly and avoids unnecessary intermediate numeric wrappers in the pipeline.

Do not treat a micro-example as proof of speed. The JIT compiler can optimize various operations; benchmark on real application workloads before drawing conclusions.

## 4. Creating Primitive Streams from Existing Sources

### 4.1. Direct Number Sequences with `of`

```java
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

int points = IntStream.of(4, 6, 8).sum();
long bytes = LongStream.of(100L, 200L, 300L).sum();
double total = DoubleStream.of(1.5, 2.0, 3.25).sum();

System.out.println(points); // 18
System.out.println(bytes);  // 600
System.out.println(total);  // 6.75
```

The `of` methods accept primitive values (or the corresponding array via varargs) without requiring a `List<Integer>` first.

### 4.2. Index Ranges with `range` and `rangeClosed`

```java
int openEnd = IntStream.range(1, 5).sum();        // 1 + 2 + 3 + 4.
int closedEnd = IntStream.rangeClosed(1, 5).sum(); // 1 + 2 + 3 + 4 + 5.

System.out.println(openEnd);   // 10
System.out.println(closedEnd); // 15
```

`range(startInclusive, endExclusive)` excludes the endpoint; `rangeClosed(startInclusive, endInclusive)` includes the endpoint. `LongStream` provides the same two methods for `long`.

Example iterating indices of a list without creating an index `List<Integer>`:

```java
var products = java.util.List.of("A", "B", "C");

IntStream.range(0, products.size())
        .forEach(i -> System.out.println(i + ": " + products.get(i)));
```

Output in encounter order of the range above:

```text
0: A
1: B
2: C
```

`forEach` in this sequential pipeline prints in traversal order. If switched to a parallel stream, `forEach` does not guarantee order; use `forEachOrdered` when display order matters, or separate processing from output.

### 4.3. Primitive Arrays with `Arrays.stream`

```java
import java.util.Arrays;

int[] scores = {70, 80, 95};
long[] sizes = {1_000L, 2_000L};
double[] rates = {1.2, 1.5, 1.8};

int scoreSum = Arrays.stream(scores).sum();         // IntStream.
long sizeSum = Arrays.stream(sizes).sum();          // LongStream.
double rateSum = Arrays.stream(rates).sum();        // DoubleStream.
```

Primitive arrays store numeric values without a separate wrapper per element. This is often the right starting point when large data consists purely of numbers.

**Note:** the source array is not copied merely by calling `Arrays.stream(...)`; do not modify the source array while a pipeline is processing it.

### 4.4. Other Primitive Sources

Some modern APIs return primitive streams directly:

```java
IntStream letters = "ABC".codePoints(); // Stream of Unicode code points.
System.out.println(letters.sum());      // 198 (65 + 66 + 67).
```

`String.codePoints()` returns an `IntStream`; `String.chars()` also returns an `IntStream` but yields UTF-16 code units. The two methods differ semantically for Unicode characters outside the Basic Multilingual Plane and should not be used interchangeably by habit.

## 5. `mapToInt`, `mapToLong`, and `mapToDouble`: Switching Right When Numbers Are Needed

In applications, data typically consists of **business objects**, such as `Order`, `Employee`, or `Product`. You do not need to convert the source into a `List<Integer>` before computing.

```java
import java.util.List;

record Order(String id, int quantity, long amountCents, boolean paid) {}

List<Order> orders = List.of(
        new Order("A", 2, 12_500L, true),
        new Order("B", 4, 30_000L, false),
        new Order("C", 3, 22_000L, true)
);

int soldUnits = orders.stream()
        .filter(Order::paid)
        .mapToInt(Order::quantity)
        .sum();

long revenueCents = orders.stream()
        .filter(Order::paid)
        .mapToLong(Order::amountCents)
        .sum();

System.out.println(soldUnits);     // 5
System.out.println(revenueCents);  // 34500
```

The first pipeline stays as `Stream<Order>` during status filtering, then switches straight to `IntStream` via `mapToInt`. The lambda or method reference `Order::quantity` returns `int`, avoiding an intermediate `Stream<Integer>`. Similarly, `mapToLong` uses `long` suited for currency represented in smallest units.

A less direct option:

```java
// Creates an Integer wrapper pipeline before converting back to int:
int units = orders.stream()
        .map(Order::quantity)
        .mapToInt(Integer::intValue)
        .sum();
```

If the goal is total quantity, prefer `mapToInt(Order::quantity).sum()`. Only use `map(...)` returning wrappers when object operations are genuinely required.

### 5.1. From an Existing `Stream<Integer>` to `IntStream`

Sometimes data **already** resides in a `List<Integer>`:

```java
List<Integer> weights = List.of(5, 10, 15);

int sum = weights.stream()
        .mapToInt(Integer::intValue)
        .sum();

System.out.println(sum); // 30
```

Here, `mapToInt` must **unbox** each `Integer` read from the list. A primitive stream can prevent boxing in **subsequent numeric steps**, but it cannot turn an already-boxed source into a primitive array without conversion.

If the data is a `List<Integer>` that may contain `null`, `Integer::intValue` will throw `NullPointerException`:

```java
List<Integer> nullable = java.util.Arrays.asList(2, null, 4);

int filtered = nullable.stream()
        .filter(java.util.Objects::nonNull)
        .mapToInt(Integer::intValue)
        .sum();

System.out.println(filtered); // 6
```

**Skipping** `null` is appropriate only if business rules allow it; in systems requiring complete data, reject bad input rather than silently dropping it.

## 6. Transformations and Reductions Without Boxing

Primitive streams still support familiar operations such as `filter`, `map`, `distinct`, `sorted`, `limit`, `skip`, `takeWhile`, `dropWhile`, and `flatMap`.

```java
int[] squaredEvens = IntStream.rangeClosed(1, 8)
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .toArray();

System.out.println(java.util.Arrays.toString(squaredEvens));
// [4, 16, 36, 64]
```

The `toArray()` result is `int[]`, **not** `Integer[]`. For `LongStream` and `DoubleStream`, `toArray()` returns `long[]` and `double[]` respectively.

### 6.1. `sum()` and `reduce()`

```java
int sum = IntStream.of(1, 2, 3, 4).sum(); // 10.

int product = IntStream.of(2, 3, 4)
        .reduce(1, (left, right) -> left * right); // 24.
```

`reduce(identity, operator)` applies a combining operation on primitive values without allocating numeric wrappers at each step. With parallel streams, the reduction operator must satisfy **associativity** and have no side effects. Integer addition and multiplication are associative under modular primitive arithmetic (unless explicitly checking overflow), whereas subtraction is unsuitable as a parallel reduce operator if results must be independent of grouping splits.

### 6.2. `min()`, `max()`, `average()`, and Specialized `Optional` Types

```java
var highest = IntStream.of(12, 28, 17).max();
var mean = IntStream.of(12, 28, 17).average();

System.out.println(highest.orElseThrow()); // 28.
System.out.println(mean.orElseThrow());    // 19.0.
```

Return types:

| Operation | `IntStream` | `LongStream` | `DoubleStream` |
|---|---|---|---|
| `min()`, `max()` | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| `average()` | `OptionalDouble` | `OptionalDouble` | `OptionalDouble` |
| `sum()` | `int` | `long` | `double` |
| `count()` | `long` | `long` | `long` |

Because a stream can be empty, `min`/`max`/`average` return optional types. Do not call `getAsInt()` or `getAsDouble()` without knowing a result exists; use `isPresent()`, `orElse(...)`, or `orElseThrow()` per business rules.

```java
System.out.println(IntStream.empty().average().isEmpty()); // true.
System.out.println(IntStream.empty().sum());               // 0.
```

`sum()` returning a default `0` on an empty stream **does not** mean `average()` also equals 0. The average of an empty set is not considered a defined value by the API.

### 6.3. `summaryStatistics()`: Multiple Statistics in One Pass

When you simultaneously need count, sum, minimum, maximum, and average, do not create five separate pipelines:

```java
import java.util.IntSummaryStatistics;

IntSummaryStatistics stats = IntStream.of(10, 20, 30, 40)
        .summaryStatistics();

System.out.println(stats.getCount());   // 4.
System.out.println(stats.getSum());     // 100.
System.out.println(stats.getMin());     // 10.
System.out.println(stats.getMax());     // 40.
System.out.println(stats.getAverage()); // 25.0.
```

`IntSummaryStatistics` uses `long` to store the sum, keeping sums within range past `int` limits in many cases. `LongSummaryStatistics` still stores its sum as `long` and **can overflow** if additions exceed `long` bounds. `DoubleSummaryStatistics` also exists for `DoubleStream`.

Do not use `min`/`max` from an empty statistics object without checking `getCount()`: on an empty set, initial extrema values are sentinels and do not represent real elements.

## 7. Converting Between Primitive Stream Types

`IntStream` offers direct widening conversions:

```java
long totalLong = IntStream.of(1, 2, 3)
        .asLongStream()
        .sum();

double totalDouble = IntStream.of(1, 2, 3)
        .asDoubleStream()
        .sum();

System.out.println(totalLong);   // 6.
System.out.println(totalDouble); // 6.0.
```

`mapToLong` and `mapToDouble` also allow converting types while computing:

```java
long squaredSum = IntStream.of(40_000, 50_000)
        .mapToLong(n -> (long) n * n)
        .sum();

System.out.println(squaredSum); // 4100000000.
```

Casting to `long` **before multiplication** is crucial. Writing `n * n` in `int` and casting afterward can already overflow during multiplication.

Converting from `long` to `double` can lose precision if values are larger than what `double` can represent exactly. Keep **avoiding boxing** separate from **preserving arithmetic precision**; they are two independent requirements.

## 8. `boxed()` and `mapToObj()`: Converting to Objects at the Right Time

Not every problem should end as a primitive. When you need to store results in `List<Integer>` or turn numbers into structured objects, convert intentionally at the appropriate boundary.

### 8.1. `boxed()`

```java
import java.util.List;

List<Integer> ids = IntStream.rangeClosed(1, 5)
        .boxed()
        .toList();

System.out.println(ids); // [1, 2, 3, 4, 5].
```

`boxed()` converts `IntStream` to `Stream<Integer>`; `LongStream.boxed()` produces `Stream<Long>`, and `DoubleStream.boxed()` produces `Stream<Double>`. In Java 27, the `List` returned by `Stream.toList()` cannot be modified.

If the final result requires `Integer` objects, boxing is **necessary at that boundary**, not a bug. The goal is avoiding repeated boxing across intermediate steps where it is unneeded.

### 8.2. `mapToObj()` to Construct Objects

```java
record Row(int index, String label) {}

List<Row> rows = IntStream.range(0, 3)
        .mapToObj(i -> new Row(i, "Row " + i))
        .toList();

System.out.println(rows);
// [Row[index=0, label=Row 0], Row[index=1, label=Row 1], Row[index=2, label=Row 2]]
```

`mapToObj` lets you turn primitive values into any object type, not just the corresponding wrapper. Use `boxed()` when you need wrappers, and `mapToObj(...)` when creating domain objects.

### 8.3. Knowing When You Need `Collectors`

`IntStream` has no `collect(Collectors.toList())` form like `Stream<T>`. If you need an object-based collector, convert via `boxed()` or `mapToObj()`:

```java
import java.util.Set;
import java.util.stream.Collectors;

Set<Integer> values = IntStream.of(1, 2, 2, 3)
        .boxed()
        .collect(Collectors.toSet());
```

Here boxing makes sense because the result `Set<Integer>` actually stores wrapper values. If you only need to **count distinct values** or compute statistics, `IntStream.distinct().count()` keeps the pipeline primitive all the way to the terminal operation:

```java
long distinctCount = IntStream.of(1, 2, 2, 3)
        .distinct()
        .count();
System.out.println(distinctCount); // 3.
```

Do not infer that `distinct` never allocates extra memory; deduplication requires supporting structures depending on implementation. Primitive pipelines avoid **API-level requirements** to box each element at boundaries, yet the JVM and library may still need memory to execute specific operations.

## 9. Aggregating by Group Without Creating an Intermediate `Stream<Integer>`

A real-world task often requires numeric statistics over a set of objects, such as total quantity by region. There is no need to do `map(Order::quantity)` and collect a wrapper list before aggregating.

```java
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Order(String region, int quantity) {}

List<Order> orders = List.of(
    new Order("HN", 2),
    new Order("HCM", 5),
    new Order("HN", 3)
);

Map<String, IntSummaryStatistics> byRegion = orders.stream()
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.summarizingInt(Order::quantity)
        ));

System.out.println(byRegion.get("HN").getSum());  // 5.
System.out.println(byRegion.get("HCM").getCount()); // 1.
```

`Collectors.summarizingInt` uses a `ToIntFunction<Order>` to extract `int` values during grouping. This remains a **`Stream<Order>`** pipeline because it processes business records and builds a statistics map; it avoids creating an extra `Stream<Integer>` or `List<Integer>` solely to hold quantities.

Other specialized collectors include `summingInt`, `summingLong`, `summingDouble`, `averagingInt`, and `averagingLong`. They are helpful when source data is objects and the final output is grouped. When only a single total is needed, `mapToInt(...).sum()` is usually simpler.

## 10. Integer Overflow: Avoiding Boxing Does Not Guarantee Correctness

`IntStream.sum()` returns `int`. If the sum exceeds `Integer.MAX_VALUE` or falls below `Integer.MIN_VALUE`, `int` addition experiences **overflow** per Java arithmetic rules:

```java
int overflow = IntStream.of(Integer.MAX_VALUE, 1).sum();
System.out.println(overflow); // -2147483648.
```

To sum multiple `int` values into a `long`, **widen the type before summing**:

```java
long safeForThisInput = IntStream.of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum();

System.out.println(safeForThisInput); // 2147483648.
```

`LongStream.sum()` is also bounded by `long`. For sums that can exceed `Long.MAX_VALUE`, choose a business approach like `BigInteger` or other exact arithmetic, accepting objects when truly necessary.

If you want to **detect overflow** rather than allow wraparound, you can use `Math.addExact` in a sequential reduction, though testing and reduction order semantics must be clear—especially if switching to parallel streams:

```java
try {
    int checked = IntStream.of(Integer.MAX_VALUE, 1)
            .reduce(0, Math::addExact);
    System.out.println(checked);
} catch (ArithmeticException ex) {
    System.out.println("int overflow detected");
}
```

Type `long` **is not automatically suitable for every monetary value** if calculation magnitudes can exceed range or require variable decimal precision. Choose arithmetic with suitable precision from the start.

## 11. `DoubleStream` and Floating-Point Precision Error

`DoubleStream` processes `double` without allocating unnecessary `Double` wrappers, but IEEE 754 floating-point numbers **do not represent all decimal fractions exactly**:

```java
double result = DoubleStream.of(0.1, 0.2).sum();
System.out.println(result); // The double result may not represent 0.3 exactly.
```

Do not compare floating-point monetary amounts expecting exact decimal representation. For currency with a fixed smallest unit, many systems use `long` to store **the smallest unit** (e.g., cents). When complex rounding rules or decimal precision are required, `BigDecimal` can be more appropriate even though it is an object with no dedicated primitive stream.

Points to remember:

- `DoubleStream.sum()` and `average()` can be affected by summation order and rounding error; `NaN` and infinities follow API-specific rules.
- Converting `long` to `double` can lose precision at large magnitudes.
- **Reducing boxing is strictly a performance goal**; never trade business correctness for premature optimization.

## 12. When Can a Primitive Pipeline Still Incur Boxing?

The objective is **avoiding unnecessary conversions**, not claiming every pipeline containing `IntStream` performs zero allocations.

| Scenario | Behavior | Approach |
|---|---|---|
| Source `int[]` → `Arrays.stream(array)` | Input is already primitive | Keep `IntStream` across numeric steps |
| Source `List<Integer>` → `mapToInt(Integer::intValue)` | Must unbox existing elements | Convert at the start of the numeric chain |
| `IntStream` → `boxed()` | Produces a stream of wrapper objects | Convert only when the target API requires `Integer` |
| `Stream<Order>` → `map(Order::quantity)` | Yields `Integer` inside an object Stream | Prefer `mapToInt(Order::quantity)` if only calculating numbers |
| `IntStream` → `mapToObj(...)` | Creates objects on demand | Use when object results are genuinely needed |
| `IntStream` → `toArray()` | Produces `int[]` | Suitable if a primitive array is needed |
| `IntStream` → `summaryStatistics()` | One summary statistics object | Fits the purpose without boxing each value |

One way to visualize the transformation flow:

```mermaid
flowchart LR
    A["Stream<Order>"] -->|"mapToInt(Order::quantity)"| B["IntStream"]
    B -->|"filter / map"| C["IntStream"]
    C -->|"sum / average / toArray"| D["Primitive result / array"]
    C -->|"boxed()"| E["Stream<Integer>"]
    E -->|"toList / collect"| F["Object collection"]
```

Read the diagram by the principle: **stay primitive through the numeric segments of the pipeline, and convert to objects only at boundaries requiring objects**.

## 13. Stream Semantics Matter More Than Micro-Optimization

Primitive streams still follow general Stream API rules:

1. **Lazy:** intermediate operations like `filter` and `map` normally do not run until a terminal operation is invoked.
2. **Single-use:** do not reuse the same stream instance for multiple terminal operations.
3. **Avoid side effects:** transformations should be non-interfering and not depend on shared mutable state during the pipeline.
4. **Encounter order:** if the source is ordered, some operations preserve order; `forEach` on a parallel stream does not guarantee execution order.
5. **Parallel is not faster by default:** task splitting, coordination, synchronization, and locality can slow down small tasks.
6. **Infinite sources:** `iterate` or `generate` can produce unbounded pipelines; use an appropriate short-circuiting terminal operation or `limit`.

Example of a stream that cannot be reused:

```java
IntStream numbers = IntStream.rangeClosed(1, 3);
System.out.println(numbers.sum()); // 6.

// Do not reuse numbers:
// System.out.println(numbers.average().orElse(0));

// Create a new stream if another computation is needed:
System.out.println(IntStream.rangeClosed(1, 3).average().orElseThrow()); // 2.0.
```

Some terminal operations like `count()` may be implemented without traversing every element when the exact size is known. Therefore, do not rely on `peek` or side effects inside `map` to guarantee logic runs for every element.

## 14. Benchmark Properly Before Drawing Conclusions

Primitive streams often make code expressive and limit boxing in numeric computations, yet speed evaluation must consider the entire pipeline:

- **Source type:** `int[]` or `List<Integer>`? An already-boxed source still carries wrapper storage and read overhead.
- **Data size:** very small pipelines may be dominated by Stream creation/dispatch overhead; a `for` loop may be faster and simpler.
- **Transformations:** filtering, sorting, grouping, deduplicating, or pure aggregation each have distinct profiles.
- **JIT warmup and garbage collection:** one-off measurements via `System.nanoTime()` are noisy and unreliable.
- **Allocation analysis:** beyond execution time, observe allocation rate, GC pressure, and memory footprint.
- **Parallelism:** use parallel streams only when workload and data size justify split/merge overhead.

For serious performance testing, use **JMH (Java Microbenchmark Harness)** and build variants processing the same dataset under identical test conditions. Prefer measuring **end-to-end** flows rather than measuring a tiny snippet in isolation and extrapolating system-wide speedup. No single speedup percentage holds across all JVMs, hardware configurations, and workloads.

You do not need to replace every loop with the Stream API. If a loop over `int[]` is simple, clear, and performs well, it remains a valid modern Java choice.

## 15. Complete Example: Order Report

Create `PrimitiveStreamDemo.java` and run directly with JDK 27:

```java
import java.util.IntSummaryStatistics;
import java.util.List;
import java.util.stream.IntStream;

public class PrimitiveStreamDemo {
    record Order(String id, int units, long cents, boolean paid) {}

    static int paidUnits(List<Order> orders) {
        return orders.stream()
                .filter(Order::paid)
                .mapToInt(Order::units)
                .sum();
    }

    static long paidRevenueCents(List<Order> orders) {
        return orders.stream()
                .filter(Order::paid)
                .mapToLong(Order::cents)
                .sum();
    }

    static IntSummaryStatistics unitStatistics(List<Order> orders) {
        return orders.stream()
                .filter(Order::paid)
                .mapToInt(Order::units)
                .summaryStatistics();
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", 2, 15_000L, true),
                new Order("B", 7, 45_000L, false),
                new Order("C", 3, 20_000L, true)
        );

        System.out.println("Units sold: " + paidUnits(orders));
        System.out.println("Revenue (smallest unit): "
                + paidRevenueCents(orders));

        IntSummaryStatistics stats = unitStatistics(orders);
        System.out.println("Paid orders count: " + stats.getCount());
        System.out.println("Average quantity: " + stats.getAverage());

        int[] squares = IntStream.rangeClosed(1, 4)
                .map(n -> n * n)
                .toArray();
        System.out.println(java.util.Arrays.toString(squares));

        var ids = IntStream.rangeClosed(1, 3)
                .boxed()
                .toList();
        System.out.println(ids);
    }
}
```

Run:

```bash
java --version
java PrimitiveStreamDemo.java
```

Output:

```text
Units sold: 5
Revenue (smallest unit): 35000
Paid orders count: 2
Average quantity: 2.5
[1, 4, 9, 16]
[1, 2, 3]
```

Key takeaway: the source data remains `Stream<Order>`, while numeric calculations switch directly to `IntStream` or `LongStream`. Only at the end when `List<Integer>` is needed is `boxed()` used. The methods `paidUnits`, `paidRevenueCents`, and `unitStatistics` each build a **fresh** pipeline over the source list without reusing a consumed Stream.

## 16. Common Mistakes

| Mistake | Consequence | Proper Approach |
|---|---|---|
| Using `Stream.of(1, 2, 3)` then repeatedly calling `map` and `reduce` as primitives | Can increase boxing/unboxing | Use `IntStream.of(...).sum()` for pure numeric work |
| Using `orders.stream().map(Order::units)` when only summing units | Unnecessary shift to an `Integer` pipeline | `mapToInt(Order::units).sum()` |
| Believing `mapToInt` eliminates wrappers already inside `List<Integer>` | Still must unbox and pays source structure cost | Use `int[]` or primitive data upfront if suitable |
| Unboxing a `null` `Integer` | `NullPointerException` | Define a `null` policy, reject or handle explicitly |
| Using `IntStream.sum()` for totals that may exceed `int` | Overflow and wrong business results | `asLongStream().sum()` if range suffices; otherwise use higher-precision arithmetic |
| Multiplying two `int` values then casting to `long` | Can overflow before the cast | `(long) a * b` |
| Assuming `DoubleStream` represents all currency amounts exactly | Floating-point precision error | Use `long` smallest units or `BigDecimal` |
| Calling `sum()` then `average()` on the same stream | Stream is already consumed | Create a new pipeline or use `summaryStatistics()` |
| Expecting `IntStream.collect(Collectors.toList())` to work | Wrong API signature | Use `boxed().collect(...)` or primitive stream terminals |
| Using `parallel()` assuming it is always faster | Splitting/merging overhead can outweigh gains | Benchmark the specific workload |
| Using `peek` to guarantee an action runs for every element | Side effects may be skipped by optimization or short-circuiting | Use an appropriate terminal operation, or keep side effects outside the pipeline |

## 17. Practice Exercises

**Exercise 1 — Summing Without `int` Overflow.** Given `int[] values = {Integer.MAX_VALUE, 10}`, write a primitive stream sum returning `long`. Explain why `Arrays.stream(values).sum()` is unsuitable.

Hint: `Arrays.stream(values).asLongStream().sum()`.

**Exercise 2 — Avoiding Intermediate Boxing.** Given `List<Employee>` and record `Employee(String name, int salary)`, compute the sum of `salary` for employees with `salary > 0` using `mapToLong`. Why is `map(Employee::salary).mapToLong(Integer::intValue)` unnecessary?

**Exercise 3 — Single Pass.** With `IntStream.of(10, 20, 30, 40)`, use `summaryStatistics()` to obtain `count`, `sum`, `min`, `max`, and `average`. Verify that `getSum()` on `IntSummaryStatistics` has type `long`.

**Exercise 4 — Boxing at the Boundary.** Create a `List<Integer>` of odd numbers in the range 1–15 using `IntStream.rangeClosed`, `filter`, `boxed`, and `toList`. Explain which step begins creating wrappers and why it is required for a generic list result.

**Exercise 5 — Design Decision.** You need to process millions of numeric values and only compute the average. Compare storing `int[]` versus `List<Integer>`. Discuss `null` handling, source mutability, memory, API ergonomics, and conversion overhead; then propose a JMH experiment to test rather than guessing a speedup percentage.

## 18. Checklist for Choosing Primitive Streams in Java 27

1. Is the data currently in `int[]`, `long[]`, `double[]`, or a wrapper collection?
2. Does the pipeline genuinely process **numbers**, or does it need **business objects**? Switch to primitives at a logical boundary.
3. Can `mapToInt`, `mapToLong`, `mapToDouble` replace a `map` producing wrappers?
4. Are `boxed()` or `mapToObj()` needed to return a collection/object? Place conversions right at the boundary requiring objects.
5. Is `null` handled before unboxing data from `Stream<Integer>`?
6. Are there risks of **integer overflow**, precision loss on casts, or `double` rounding errors?
7. When multiple statistics are needed, can `summaryStatistics()` replace multiple passes?
8. Are single-use, laziness, and side-effect-free Stream rules respected?
9. When optimizing performance, have you measured with real workloads, JMH, proper warmup, and allocation/GC metrics?

**Conclusion:** `IntStream`, `LongStream`, and `DoubleStream` express primitive numeric transformations directly and curb unnecessary boxing. The biggest benefits appear when both the source data and most of the pipeline have primitive semantics. Prioritize **correctness, clarity, and proper data types**; let benchmarks guide final optimization decisions.

## 19. Official References

- [Java SE 27 — IntStream API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html): `of`, `range`, `map`, `boxed`, `asLongStream`, `sum`, `average`, `summaryStatistics`.
- [Java SE 27 — LongStream API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/LongStream.html): operations on `long`, `mapToLong`, `sum`, and `boxed`.
- [Java SE 27 — DoubleStream API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/DoubleStream.html): operations on `double`, `average`, `sum`, and precision issues.
- [Java SE 27 — java.util.stream Package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html): pipeline rules, laziness, terminal operations, side effects, and parallelism.
- [Java SE 27 — Arrays.stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html): overloads for `int[]`, `long[]`, `double[]`.
- [Java SE 27 — IntSummaryStatistics](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/IntSummaryStatistics.html): statistics and sum data type.
- [Java SE 27 — Stream.toList](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#toList()): unmodifiable result list.
