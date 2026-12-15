# Applying Primitive Stream Improvements in Java

## Objective

Java provides three specialized primitive stream types: **IntStream**, **LongStream**, and **DoubleStream**. They process primitive values directly, support arithmetic operations, and avoid unnecessary boxing/unboxing when working with large amounts of data.

Since Java 9, primitive streams have gained useful operations for processing ordered data and creating streams with a stopping condition:

- **takeWhile(predicate)**: takes the beginning of the stream while consecutive elements satisfy the condition.
- **dropWhile(predicate)**: discards the beginning of the stream while consecutive elements satisfy the condition.
- **iterate(seed, hasNext, next)**: creates a stream from a starting value, continuing to generate elements while the condition remains true.

These methods are available on all three: **IntStream**, **LongStream**, and **DoubleStream**. They remain current APIs in Java 17+.

## 1. What Is a Primitive Stream?

A primitive stream is a Stream pipeline specialized for a primitive numeric type:

| Interface | Data type | Examples |
|---|---|---|
| **IntStream** | **int** | quantities, ages, indices, counts |
| **LongStream** | **long** | numeric IDs, timestamps, large sums |
| **DoubleStream** | **double** | measurements, scores, averages |

These interfaces belong to the Java Stream API and extend the mechanics of **BaseStream**. They provide intermediate operations such as **filter**, **map**, **peek**, **limit**, **skip**, **takeWhile**, **dropWhile**, and terminal operations such as **forEach**, **sum**, **average**, **min**, **max**, **count**, **reduce**, and **summaryStatistics**.

Primitive streams are especially useful when most of the data is numeric. For example, **IntStream.map(IntUnaryOperator)** accepts and returns **int**; the pipeline does not need to wrap each value into an **Integer** merely to apply a numeric transformation.

### Comparison with Stream<Integer>

```java
Stream<Integer> boxed = Stream.of(1, 2, 3, 4);
int total = boxed.mapToInt(Integer::intValue).sum();

IntStream primitive = IntStream.of(1, 2, 3, 4);
int primitiveTotal = primitive.sum();
```

Both approaches can compute the sum. With **IntStream**, the data type in the pipeline is **int**, so there is no need to box each value into **Integer** and then unbox it for calculation.

Boxing may still be necessary when integrating with APIs expecting objects, storing into collections, or returning results as objects. The goal is to use primitive streams for the numeric processing phase where appropriate, and convert types only at the necessary boundary.

## 2. Creating Primitive Streams and Numeric Operations

There are several ways to create primitive streams:

```java
IntStream fromValues = IntStream.of(2, 4, 6);
IntStream fromRange = IntStream.range(1, 5);
IntStream inclusiveRange = IntStream.rangeClosed(1, 5);

LongStream longValues = LongStream.of(10L, 20L, 30L);
DoubleStream decimalValues = DoubleStream.of(1.5, 2.5, 3.5);
```

Difference between **range** and **rangeClosed**:

- **range(start, end)** goes from **start** up to before **end**.
- **rangeClosed(start, end)** includes both **start** and **end**.

For example, **IntStream.range(1, 5)** produces values 1, 2, 3, 4; while **IntStream.rangeClosed(1, 5)** produces 1, 2, 3, 4, 5.

Useful terminal operations:

| Method | Result |
|---|---|
| **sum()** | Sum of the elements |
| **average()** | **OptionalDouble** containing the average if the stream is non-empty |
| **min()**, **max()** | **OptionalInt**, **OptionalLong**, or **OptionalDouble** depending on the stream type |
| **count()** | Number of elements as **long** |
| **summaryStatistics()** | Statistics object with count, sum, min, max, and average |

Example:

```java
IntSummaryStatistics stats = IntStream.rangeClosed(1, 5)
        .summaryStatistics();

System.out.println(stats.getCount());
System.out.println(stats.getSum());
System.out.println(stats.getMin());
System.out.println(stats.getMax());
System.out.println(stats.getAverage());
```

The respective statistic values are 5, 15, 1, 5, and 3.0. When computing average or min/max, handle the empty-stream case because these methods return the corresponding Optional type.

## 3. Java 9 Improvement: takeWhile

**takeWhile(predicate)** is an intermediate operation that takes elements from the beginning of the stream until the first element that does not satisfy the condition is encountered.

On primitive streams, the predicate uses the matching primitive type:

- **IntStream.takeWhile(IntPredicate)**
- **LongStream.takeWhile(LongPredicate)**
- **DoubleStream.takeWhile(DoublePredicate)**

Example:

```java
IntStream.of(1, 2, 3, 4, 5, 1, 2)
        .takeWhile(n -> n < 4)
        .forEach(System.out::println);
```

Output:

```text
1
2
3
```

When value 4 is encountered, **n < 4** is false, so **takeWhile** stops taking elements. The trailing values 5, 1, 2 are not considered for inclusion in the result, even though 1 and 2 satisfy the condition.

### How Does takeWhile Differ from filter?

**filter(predicate)** checks every element and keeps all elements that satisfy the condition. **takeWhile(predicate)** takes only the contiguous leading segment that satisfies the condition.

With data **1, 2, 3, 4, 5, 1, 2** and condition **n < 4**:

- **takeWhile** returns **1, 2, 3**.
- **filter** returns **1, 2, 3, 1, 2**.

Use **takeWhile** when the condition marks the end boundary of an ordered segment of data, such as reading values within a threshold before hitting a stop marker.

## 4. Java 9 Improvement: dropWhile

**dropWhile(predicate)** discards consecutive elements at the start of the stream while they satisfy the condition. Once the first non-matching element is encountered, that element and all remaining elements are kept.

Signatures on primitive streams:

- **IntStream.dropWhile(IntPredicate)**
- **LongStream.dropWhile(LongPredicate)**
- **DoubleStream.dropWhile(DoublePredicate)**

Example:

```java
IntStream.of(1, 2, 3, 4, 5, 1, 2)
        .dropWhile(n -> n < 4)
        .forEach(System.out::println);
```

Output:

```text
4
5
1
2
```

Element 4 is the first element failing **n < 4**. Therefore, Java discards 1, 2, 3 and keeps 4 along with all subsequent elements, including the trailing 1 and 2 at the end of the stream.

### How Does dropWhile Differ from filter?

With the same data and condition:

- **dropWhile(n -> n < 4)** discards the prefix 1, 2, 3 and returns **4, 5, 1, 2**.
- **filter(n -> n >= 4)** checks all data and returns **4, 5**.

Use **dropWhile** when you want to skip an unneeded opening segment, such as discarding records before a start marker and then processing the rest in order.

### Edge Cases

- If the first element fails the condition, **dropWhile** keeps the entire stream unchanged.
- If all elements satisfy the condition, **dropWhile** returns an empty stream.
- With **takeWhile**, if the first element fails the condition the result is empty; if all elements match, the entire stream is taken.

## 5. Java 9 Improvement: iterate with a Stopping Condition

Before Java 9, **iterate(seed, next)** generated an infinite stream by repeatedly applying **next**. To cap the element count, it typically had to be combined with **limit**.

Java 9 added a three-parameter overload for all primitive streams:

- **IntStream.iterate(int seed, IntPredicate hasNext, IntUnaryOperator next)**
- **LongStream.iterate(long seed, LongPredicate hasNext, LongUnaryOperator next)**
- **DoubleStream.iterate(double seed, DoublePredicate hasNext, DoubleUnaryOperator next)**

Parameters:

1. **seed**: the first value of the stream.
2. **hasNext**: condition checking whether a value should be admitted into the stream.
3. **next**: function generating the next value.

The **hasNext** condition is checked before an element is placed into the stream. It is also checked for **seed**. If the condition is false right from the start, the stream is empty. When the condition becomes false for a value, that value is not included and element generation stops.

Example with **LongStream**:

```java
LongStream.iterate(1L, n -> n <= 16, n -> n * 2)
        .forEach(System.out::println);
```

Output:

```text
1
2
4
8
16
```

After emitting 16, **next** produces the next value 32. The predicate check **32 <= 16** returns false, so 32 does not appear in the stream and generation terminates.

### Comparing Conditional iterate and iterate with limit

With a doubling sequence:

```java
LongStream.iterate(1L, n -> n * 2)
        .limit(5)
        .forEach(System.out::println);
```

The code above takes exactly 5 elements. Meanwhile, the three-parameter overload stops based on value:

```java
LongStream.iterate(1L, n -> n <= 16, n -> n * 2)
        .forEach(System.out::println);
```

Use **limit** when the number of elements to take is known upfront. Use **iterate(seed, hasNext, next)** when the stopping condition depends on the generated value, such as generating powers up to a threshold, building a date sequence until an end date, or generating numbers until a limit is exceeded.

The three-parameter overload returns a sequential ordered stream. The **next** function should create a new value from its argument and not mutate its argument.

## 6. Corresponding Usage Across IntStream, LongStream, and DoubleStream

The three primitive streams share corresponding operations; the main difference is the primitive type and functional interfaces they accept:

| Operation | IntStream | LongStream | DoubleStream |
|---|---|---|---|
| Predicate | **IntPredicate** | **LongPredicate** | **DoublePredicate** |
| Next-element generator | **IntUnaryOperator** | **LongUnaryOperator** | **DoubleUnaryOperator** |
| takeWhile | **takeWhile(IntPredicate)** | **takeWhile(LongPredicate)** | **takeWhile(DoublePredicate)** |
| dropWhile | **dropWhile(IntPredicate)** | **dropWhile(LongPredicate)** | **dropWhile(DoublePredicate)** |
| Conditional iterate | **iterate(int, IntPredicate, IntUnaryOperator)** | **iterate(long, LongPredicate, LongUnaryOperator)** | **iterate(double, DoublePredicate, DoubleUnaryOperator)** |

Example with **IntStream**:

```java
IntStream.iterate(1, n -> n <= 5, n -> n + 1)
        .map(n -> n * n)
        .forEach(System.out::println);
```

The output is 1, 4, 9, 16, 25. **iterate** generates numbers from 1 to 5; **map** squares each value.

Example with **DoubleStream**:

```java
DoubleStream.of(1.5, 2.0, 2.5, 0.5, 3.0)
        .takeWhile(value -> value < 3.0)
        .forEach(System.out::println);
```

The output includes 1.5, 2.0, 2.5, and 0.5. The element 0.5 is still taken because **takeWhile** operates on encounter order, without sorting the data. Upon reaching 3.0, the condition is false and the stream stops taking elements.

## 7. Converting Between Object Streams and Primitive Streams

In real-world applications, data often starts from objects or collections. Conversion methods help move into primitive streams for computation:

- **mapToInt(ToIntFunction)** creates an **IntStream**.
- **mapToLong(ToLongFunction)** creates a **LongStream**.
- **mapToDouble(ToDoubleFunction)** creates a **DoubleStream**.
- **boxed()** converts a primitive stream to **Stream<Integer>**, **Stream<Long>**, or **Stream<Double>**.
- **mapToObj(...)** converts primitive values into objects.
- **asLongStream()** and **asDoubleStream()** support converting from **IntStream** to the corresponding primitive streams.

Example reading numeric strings:

```java
int total = Stream.of("12", "7", "5")
        .mapToInt(Integer::parseInt)
        .sum();

System.out.println(total);
```

Output:

```text
24
```

**mapToInt** converts each string into an **int**. Then **sum** computes the total directly on the primitive stream.

If a downstream API requires a collection, **boxed()** can be used:

```java
List<Integer> values = IntStream.rangeClosed(1, 5)
        .boxed()
        .toList();
```

**Stream.toList()** was added in Java 16, so this example runs on Java 17+. If older versions must be supported, use a collector appropriate for the target version.

## 8. Ordering, Parallel Streams, and Performance

**takeWhile** and **dropWhile** have semantics grounded in the stream's encounter order:

- On an ordered stream, they process the longest prefix satisfying the predicate.
- On an unordered stream, there is no defined prefix. The result may be any subset of elements matching the predicate, including the empty set.

Therefore, only call **unordered()** when the application does not need to preserve order and accepts these semantics. Do not add **unordered()** purely for speedup if correctness depends on the initial prefix.

On an ordered parallel stream, **takeWhile** and **dropWhile** can be costly because the implementation must identify the prefix boundary according to encounter order. When data is not huge or order matters, a sequential pipeline is often more predictable. When order does not matter, you may consider an unordered stream after verifying the result remains valid.

Stream operations are lazy: intermediate operations such as **filter**, **map**, **takeWhile**, and **dropWhile** do not perform full computation until a terminal operation runs. A stream can also be consumed only once; do not reuse the same stream after **sum**, **forEach**, or another terminal operation.

### Choosing the Right Primitive Stream

- Use **IntStream** for computations within the **int** range.
- Use **LongStream** when sums, counters, or values may exceed the **int** range.
- Use **DoubleStream** for floating-point calculations.
- Watch out for integer overflow: **IntStream.sum()** can overflow the **int** range; switch to **LongStream** if sums may grow large.
- **double** arithmetic has binary representation rounding error; avoid exact equality comparisons for floating-point computations when high precision is required.

## 9. Complete Java Example

The following example combines Java 9 operations across all three primitive streams and conversion from an object stream. The code uses **Stream.toList()**, so it requires Java 17+.

Create file **PrimitiveStreamImprovements.java**:

```java
import java.util.List;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;
import java.util.stream.Stream;

public class PrimitiveStreamImprovements {
    public static void main(String[] args) {
        List<Integer> prefix = IntStream.of(1, 2, 3, 4, 5, 1, 2)
                .takeWhile(n -> n < 4)
                .boxed()
                .toList();
        System.out.println("takeWhile: " + prefix);

        List<Integer> remaining = IntStream.of(1, 2, 3, 4, 5, 1, 2)
                .dropWhile(n -> n < 4)
                .boxed()
                .toList();
        System.out.println("dropWhile: " + remaining);

        int filteredSum = IntStream.of(1, 2, 3, 4, 5, 1, 2)
                .filter(n -> n >= 4)
                .sum();
        System.out.println("filter sum: " + filteredSum);

        System.out.print("iterate: ");
        LongStream.iterate(1L, n -> n <= 16, n -> n * 2)
                .forEach(n -> System.out.print(n + " "));
        System.out.println();

        double average = DoubleStream.of(1.5, 2.0, 2.5, 0.5, 3.0)
                .takeWhile(value -> value < 3.0)
                .average()
                .orElse(0.0);
        System.out.println("double average: " + average);

        int parsedSum = Stream.of("12", "7", "5")
                .mapToInt(Integer::parseInt)
                .sum();
        System.out.println("parsed sum: " + parsedSum);
    }
}
```

Compile and run:

```bash
javac PrimitiveStreamImprovements.java
java PrimitiveStreamImprovements
```

Exact stdout:

```text
takeWhile: [1, 2, 3]
dropWhile: [4, 5, 1, 2]
filter sum: 9
iterate: 1 2 4 8 16
double average: 1.625
parsed sum: 24
```

## 10. Common Mistakes

1. **Confusing takeWhile with filter**: **takeWhile** stops at the first non-matching element; **filter** continues checking the rest.
2. **Confusing dropWhile with an inverted filter**: **dropWhile** only discards the matching prefix, then keeps every remaining element.
3. **Assuming data is already sorted**: streams do not sort automatically. The while operations rely on encounter order, not numeric magnitude.
4. **Forgetting the condition applies to the seed in iterate**: if **hasNext(seed)** is false, the stream is empty.
5. **Using two-parameter iterate and forgetting a bound**: **iterate(seed, next)** still creates an infinite stream; use **limit** or the three-parameter overload with a stopping condition.
6. **Using the wrong predicate type**: **IntStream** takes **IntPredicate**, **LongStream** takes **LongPredicate**, **DoubleStream** takes **DoublePredicate**.
7. **Unnecessary boxing**: converting to **boxed()** too early loses the benefit of primitive processing. Keep the pipeline primitive until objects are genuinely needed.
8. **Not handling empty streams**: **average()**, **min()**, and **max()** return Optional; handle the absent-result case.
9. **Forgetting overflow**: using **IntStream.sum()** when the sum may exceed **int** bounds causes overflow. Use **LongStream** when the value range demands it.
10. **Assuming unordered still preserves prefixes**: on an unordered stream, **takeWhile** and **dropWhile** results do not guarantee a prefix like an ordered stream.

## Conclusion

Primitive streams let you process numeric data directly with **int**, **long**, and **double**, reducing boxing and offering specialized arithmetic operations. Since Java 9, **takeWhile**, **dropWhile**, and the **iterate(seed, hasNext, next)** overload clearly express taking/dropping prefixes and generating data with a stopping condition.

When applying them, choose the appropriate primitive stream, understand the difference between while operations and filter, manage encounter order, handle Optionals, and respect numeric ranges. Keep the pipeline primitive during computation and convert to objects only when downstream APIs or data structures truly require it.
