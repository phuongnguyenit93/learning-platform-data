# LongStream.mapMulti and LongMapMultiConsumer

`LongStream.mapMulti` is a Stream method specialized for the primitive `long` type. For each source value, the mapper can emit zero, one, or many `long` values into the resulting Stream through a `LongConsumer`. This method fits when you need to expand a long integer into multiple values, iterate over nested numeric data, or emit results using loops and conditions.

Distinguish `LongStream.mapMulti` from `Stream<T>.mapMultiToLong`. Both create a `LongStream`, but the first takes input that is already `long`; the second takes source elements that are objects of type `T` and emits `long` values.

## 1. What Is LongStream.mapMulti?

`LongStream.mapMulti` was added in Java 16. It is an intermediate operation that replaces each source `long` element with zero, one, or many output `long` elements.

Method signature:

```java
LongStream mapMulti(LongMapMultiConsumer mapper)
```

`LongMapMultiConsumer` is a functional interface in the `java.util.stream` package. Its abstract method has the form:

```java
void accept(long value, LongConsumer downstream)
```

Where:

- `value` is the current `long` value from the source Stream.
- `downstream` is a `LongConsumer` used to emit the resulting `long` values.
- Each call to `downstream.accept(result)` produces one element in the resulting `LongStream`.
- The mapper returns no value; it emits results via the Consumer.

You can read this signature as a rule: accept a long integer and use the Consumer to emit the corresponding long integers.

## 2. Roles of LongMapMultiConsumer and LongConsumer

The two interfaces are related but perform two different roles:

| Component | Package | Role |
|---|---|---|
| `LongMapMultiConsumer` | `java.util.stream` | Mapper receiving a source `long` and a result-emitting Consumer |
| `LongConsumer` | `java.util.function` | Receives one output `long` value via `accept(long)` |

A corresponding lambda has the form:

```java
(value, downstream) -> {
    downstream.accept(value);
}
```

The first parameter is the source data. The second parameter is the result-emitting channel. The name `downstream` is just a variable name; you can name it `emit`, `output`, or `consumer`.

Because both input and output are `long`, `LongStream.mapMulti` has no generic type parameter `R` like `Stream<T>.mapMulti`. Therefore, no type witness such as `.<Long>mapMulti` is needed when calling this method.

## 3. Emitting Zero, One, or Many long Values

The number of `accept` calls determines how many output elements a source element contributes:

| How the mapper handles it | Result |
|---|---|
| Do not call `downstream.accept` | Emit no elements |
| Call `downstream.accept` once | Emit one element |
| Call `downstream.accept` multiple times | Emit multiple elements |

For example, emitting only positive values:

```java
import java.util.stream.LongStream;

long[] positives = LongStream.of(-5L, 0L, 12L, 30L, -2L)
    .mapMulti((number, emit) -> {
        if (number > 0) {
            emit.accept(number);
        }
    })
    .toArray();
```

Result:

```text
[12, 30]
```

Negative values and zero do not call `emit.accept`, so they do not appear in the result. This example illustrates emitting zero or one value from each source element.

If the sole goal is keeping positive values, `filter` usually expresses intent more clearly:

```java
import java.util.stream.LongStream;

long[] positives = LongStream.of(-5L, 0L, 12L, 30L, -2L)
    .filter(number -> number > 0)
    .toArray();
```

## 4. A Single Source Value Emitting Multiple long Values

`LongStream.mapMulti` is useful when each source value needs to be expanded into a sequence of long integers. For example, each positive number `count` emits the sequence from 1 to `count`:

```java
import java.util.stream.LongStream;

long[] expanded = LongStream.of(3L, 2L, 4L)
    .mapMulti((count, emit) -> {
        for (long value = 1L; value <= count; value++) {
            emit.accept(value);

            if (value == count) {
                break;
            }
        }
    })
    .toArray();
```

Result:

```text
[1, 2, 3, 1, 2, 1, 2, 3, 4]
```

Source value `3L` emits three numbers, `2L` emits two numbers, and `4L` emits four numbers. If `count` is less than 1, the loop does not execute so the mapper emits no results.

The `break` statement after emitting the final value ensures the loop ends before the next increment could overflow the loop counter when `count` equals `Long.MAX_VALUE`. In real applications, you still need to bound the number of emitted results to avoid generating excessively large amounts of data.

## 5. Emitting Results Based on Multiple Conditions

A source value can produce multiple results according to business branches. For example, each positive number emits itself; if the value is small enough to double safely, also emit the doubled value:

```java
import java.util.stream.LongStream;

long[] results = LongStream.of(-2L, 0L, 2L, 3L)
    .mapMulti((number, emit) -> {
        if (number > 0) {
            emit.accept(number);
        }

        if (number > 0 && number <= Long.MAX_VALUE / 2) {
            emit.accept(number * 2);
        }
    })
    .toArray();
```

Result:

```text
[2, 4, 3, 6]
```

The branches are checked independently. For `2L`, the mapper emits `2L` then `4L`; for `3L`, the mapper emits `3L` then `6L`. The condition bounds the multiplication to prevent signed integer overflow.

The order of results in each group follows the order of `emit.accept` calls. If you swap the order of the emission statements, the corresponding output order changes as well.

## 6. Example: Emitting Divisors of Each Source Number

You can expand each number into its divisors:

```java
import java.util.stream.LongStream;

long[] divisors = LongStream.of(6L, 10L, 7L)
    .mapMulti((number, emit) -> {
        if (number <= 0) {
            return;
        }

        for (long candidate = 1L; candidate <= number; candidate++) {
            if (number % candidate == 0) {
                emit.accept(candidate);
            }

            if (candidate == number) {
                break;
            }
        }
    })
    .toArray();
```

Result:

```text
[1, 2, 3, 6, 1, 2, 5, 10, 1, 7]
```

Each source number emits its divisors in ascending order. Number `6L` emits four values, `10L` emits four values, and prime number `7L` emits two values, `1L` and `7L`.

This is an example illustrating multi-element emission with a loop. For very large source numbers, testing every candidate from 1 to that number can take considerable time. Choose an algorithm suited to your application's data bounds and performance requirements.

## 7. Comparing LongStream.mapMulti with map, filter, and flatMap

These operations have different output shapes:

| Operation | Result from one source element | Purpose |
|---|---|---|
| `map` | Exactly one `long` | Convert one number into another |
| `filter` | Zero or one `long` | Keep or discard the current number |
| `flatMap` | Zero, one, or many `long` | Convert into a nested `LongStream` and flatten |
| `mapMulti` | Zero, one, or many `long` | Emit numbers directly via `LongConsumer` |

Use `map` when each number always produces exactly one number:

```java
import java.util.stream.LongStream;

long[] doubled = LongStream.of(1L, 2L, 3L)
    .map(number -> number * 2L)
    .toArray();
```

Use `filter` when only keeping numbers that satisfy a condition:

```java
import java.util.stream.LongStream;

long[] largeValues = LongStream.of(10L, 500L, 2_000L, 8_000L)
    .filter(value -> value >= 1_000L)
    .toArray();
```

Use `flatMap` when the transformation naturally returns a nested `LongStream`:

```java
import java.util.stream.LongStream;

long[] expanded = LongStream.of(2L, 3L)
    .flatMap(count -> LongStream.rangeClosed(1L, count))
    .toArray();
```

The same result can be written with `mapMulti`:

```java
import java.util.stream.LongStream;

long[] expanded = LongStream.of(2L, 3L)
    .mapMulti((count, emit) -> {
        for (long value = 1L; value <= count; value++) {
            emit.accept(value);

            if (value == count) {
                break;
            }
        }
    })
    .toArray();
```

Choose `flatMap` when a nested Stream is the natural representation and you want to compose Stream operations on each group. Choose `mapMulti` when loops or conditional branches describe the emission logic more directly and readably.

Do not assume `mapMulti` is always faster than `flatMap`. Performance depends on output count, mapper logic, JDK version, and subsequent operations. Choose the clear expression; optimize based on representative measurements only when there is a specific performance requirement.

## 8. Distinguishing LongStream.mapMulti and Stream.mapMultiToLong

Both methods can produce a `LongStream`, but they are used when source data types differ:

| Method | Source type | Mapper receives | Result type |
|---|---|---|---|
| `LongStream.mapMulti` | `LongStream` | `long` and `LongConsumer` | `LongStream` |
| `Stream<T>.mapMultiToLong` | `Stream<T>` | `T` and `LongConsumer` | `LongStream` |

Example using `LongStream.mapMulti` when the source already consists of long integers:

```java
import java.util.stream.LongStream;

long[] expanded = LongStream.of(10L, 20L)
    .mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(value + 5L);
    })
    .toArray();
```

Example using `Stream<T>.mapMultiToLong` when the source consists of objects:

```java
import java.util.List;

record StorageNode(String name, long usedBytes, long freeBytes) {}

List<StorageNode> nodes = List.of(
    new StorageNode("node-A", 5_000_000_000L, 3_000_000_000L),
    new StorageNode("node-B", 7_500_000_000L, 2_500_000_000L)
);

long[] capacities = nodes.stream()
    .mapMultiToLong((node, emit) -> {
        emit.accept(node.usedBytes());
        emit.accept(node.freeBytes());
    })
    .toArray();
```

In the first example, source elements are already `long`, so `LongStream.mapMulti` is used. In the second example, source elements are `StorageNode`, so `Stream<StorageNode>.mapMultiToLong` is used to emit `long` values. Both can continue with `sum()`, `toArray()`, or other long-integer operations.

## 9. LongStream and Primitive Specialization

`LongStream` works directly with the primitive `long` type. In `LongStream.mapMulti`, the output Consumer is `LongConsumer`, so calls to `accept(long)` do not need to box each value into `Long`.

Comparison:

| Processing style | Consumer | Stream type |
|---|---|---|
| `Stream<Long>.mapMulti` | `Consumer<Long>` | `Stream<Long>` |
| `LongStream.mapMulti` | `LongConsumer` | `LongStream` |

Example using a wrapper Stream:

```java
import java.util.List;

List<Long> values = List.of(1L, 2L, 3L);

List<Long> expanded = values.stream()
    .<Long>mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2L);
    })
    .toList();
```

Example using a primitive stream:

```java
import java.util.stream.LongStream;

long[] expanded = LongStream.of(1L, 2L, 3L)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2L);
    })
    .toArray();
```

Primitive specialization can avoid boxing while emitting and processing output values. However, if data starts from `List<Long>`, creating a `LongStream` may require unboxing; if the final result requires `List<Long>`, `boxed()` will create wrappers. Consider the entire pipeline rather than just a single operation.

## 10. Operations Available After mapMulti

Because `LongStream.mapMulti` returns a `LongStream`, you can continue with long-integer operations:

| Operation | Purpose |
|---|---|
| `sum()` | Computes sum and returns `long` |
| `average()` | Computes average and returns `OptionalDouble` |
| `min()` / `max()` | Finds minimum/maximum value and returns `OptionalLong` |
| `count()` | Counts elements |
| `summaryStatistics()` | Collects count, sum, min, max, and average |
| `toArray()` | Collects results into `long[]` |
| `boxed()` | Converts to `Stream<Long>` when downstream APIs require objects |

Example summing used and free storage capacity:

```java
import java.util.List;

record StorageNode(String name, long usedBytes, long freeBytes) {}

List<StorageNode> nodes = List.of(
    new StorageNode("node-A", 5_000_000_000L, 3_000_000_000L),
    new StorageNode("node-B", 7_500_000_000L, 2_500_000_000L)
);

long totalBytes = nodes.stream()
    .mapMultiToLong((node, emit) -> {
        emit.accept(node.usedBytes());
        emit.accept(node.freeBytes());
    })
    .sum();
```

The sum of the emitted values is `18_000_000_000L`. There is no need to create `Long[]` or `List<Long>` just to sum the values.

You can obtain multiple metrics at once using `summaryStatistics()`:

```java
import java.util.LongSummaryStatistics;
import java.util.stream.LongStream;

LongSummaryStatistics statistics = LongStream.of(
        5_000_000_000L,
        3_000_000_000L,
        7_500_000_000L,
        2_500_000_000L
    )
    .summaryStatistics();
```

The statistics cover four elements, with sum `18_000_000_000`, minimum `2_500_000_000`, and maximum `7_500_000_000`. If the Stream is empty, `sum()` returns `0L`, while `average()`, `min()`, and `max()` return their respective empty Optionals.

## 11. Watch Out for Overflow in long Calculations

The `long` type has a larger range than `int`, yet it still has limits. Addition, subtraction, and multiplication on `long` do not automatically check for overflow. If a result exceeds `Long.MAX_VALUE` or falls below `Long.MIN_VALUE`, the value can overflow according to signed integer representation.

For example, `LongStream.sum()` adds on `long` and does not automatically throw an exception when the sum exceeds the representable range. If the total needs exact precision beyond this limit, switch to calculating with `BigInteger`:

```java
import java.math.BigInteger;
import java.util.stream.LongStream;

BigInteger exactTotal = LongStream.of(Long.MAX_VALUE, 1L)
    .mapToObj(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);
```

`BigInteger` accurately preserves totals larger than `Long.MAX_VALUE`. If individual source values already exceed the `long` range, an appropriate data type must be used from the start; `mapMultiToLong` cannot recover precision lost during casting.

For multiplications, check bounds beforehand if data can be large. You can use methods such as `Math.multiplyExact` or `Math.addExact` when you want to detect overflow via `ArithmeticException` rather than accepting a wrapped result.

## 12. Comparing with flatMapToLong

`flatMapToLong` fits when the mapper naturally returns a `LongStream` for each source element. With the list of node sizes, you can write:

```java
import java.util.List;

record StorageNode(String name, List<Long> objectSizes) {}

List<StorageNode> nodes = List.of(
    new StorageNode("node-A", List.of(4_000_000_000L, 2_500_000_000L)),
    new StorageNode("node-B", List.of(8_000_000_000L))
);

long[] allSizes = nodes.stream()
    .flatMapToLong(node ->
        node.objectSizes().stream().mapToLong(Long::longValue)
    )
    .toArray();
```

The same data can be flattened using `mapMultiToLong`:

```java
long[] allSizes = nodes.stream()
    .mapMultiToLong((node, emit) -> {
        for (long size : node.objectSizes()) {
            emit.accept(size);
        }
    })
    .toArray();
```

Choose `flatMapToLong` when the transformation naturally produces a `LongStream` and you want to compose operations on the nested Stream. Choose `mapMultiToLong` when iterating over child collections with loops or multiple conditional branches expresses the logic more clearly.

With `LongStream.mapMulti`, the same rule applies when the source is already `long`: choose `flatMap` if there is a natural nested `LongStream`; choose `mapMulti` if a loop and Consumer express direct emission better.

`mapMulti` generally fits small output counts per source element. If an element can emit a very large or unbounded amount of data, consider a nested Stream via `flatMap`. Do not assume one method is always faster than the other; performance depends on data, the mapper, the JDK, and subsequent operations.

## 13. Converting from LongStream to Objects When Needed

If arithmetic operations are complete and the next step requires objects, you can use `mapToObj` or `boxed()`.

Example creating labels for each value:

```java
import java.util.stream.LongStream;

String[] labels = LongStream.of(4_000_000_000L, 8_000_000_000L)
    .mapMulti((size, emit) -> {
        emit.accept(size);
        emit.accept(size / 2L);
    })
    .mapToObj(size -> "bytes=" + size)
    .toArray(String[]::new);
```

If you only need a list of `Long`, use `boxed()`:

```java
import java.util.List;
import java.util.stream.LongStream;

List<Long> boxedValues = LongStream.of(1L, 2L, 3L)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * 2L);
    })
    .boxed()
    .toList();
```

Convert to objects only when reference types are needed by the next API or data model. If the pipeline only performs arithmetic calculations, keeping `LongStream` avoids unnecessary boxing.

## 14. Emission Order and Parallel Streams

Within a single mapper execution, `emit.accept` calls run in program order. For a Stream with encounter order, results are combined in the order of source elements and the order of Consumer calls within each mapper.

Example:

```java
import java.util.stream.LongStream;

long[] values = LongStream.of(1L, 2L)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number + 10L);
    })
    .toArray();
```

The result is `[1, 11, 2, 12]`.

When using a parallel Stream, mappers for different source elements may run concurrently. If the source has an encounter order, order-preserving operations like `toArray()` still collect results in encounter order. However, do not rely on when mappers start or finish to perform side effects in business order.

Avoid updating a shared array or mutable collection inside the mapper. Emit numbers via `LongConsumer` and let the pipeline or terminal operation gather the results. If the terminal operation is `forEach` on a parallel Stream, the action may be called in arbitrary order; use `forEachOrdered` if the final action needs to run in encounter order.

## 15. Lazy Evaluation and Consumer Usage Scope

`LongStream.mapMulti` is an intermediate operation. The mapper executes only when a terminal operation consumes the pipeline, such as `sum()`, `count()`, `toArray()`, or `summaryStatistics()`.

A terminal operation may short-circuit, such as `findFirst()` or `anyMatch(...)`. However, do not assume a short-circuiting operation will interrupt a multi-value-emitting loop mid-invocation inside the current mapper call. The mapper calls the Consumer synchronously; keep the number of emitted results per element reasonable.

The Consumer is passed into the mapper to emit results during the current invocation. Call `accept` immediately inside the callback; do not store the `LongConsumer` to call after the mapper finishes or pass it to an asynchronous task.

If an element can emit a very large or unbounded number of values, a nested `LongStream` via `flatMap` usually models that data source better. Do not rely on a downstream `limit()` to guarantee that a loop inside the mapper stops automatically after a fixed number of emissions.

## 16. Common Mistakes

**Confusing LongMapMultiConsumer with LongConsumer.** `LongMapMultiConsumer` is the mapper taking two parameters; `LongConsumer` is the Consumer receiving each output `long` value.

**Thinking the mapper must return long.** The mapper is a callback returning no value. Call `downstream.accept(value)` to emit numbers.

**Using a type witness like on a generic Stream.** `LongStream.mapMulti` has no type parameter `R`, so do not write `.<Long>mapMulti`. Both input and output types are `long`.

**Using mapMulti when only filtering is needed.** If you only keep or discard the current value, `filter` is usually shorter and easier to read.

**Using mapMulti when each element produces exactly one number.** If each input always produces one output, `map` usually expresses it more clearly.

**Ignoring overflow.** Multiplications and `sum()` on `long` can still overflow. Use `Math.addExact`, `Math.multiplyExact`, or `BigInteger` when requirements need to detect or avoid overflow.

**Boxing early and then unboxing again.** Avoid converting to `Stream<Long>` if subsequent steps only need operations on `LongStream`.

**Assuming mapMulti is always faster than flatMap.** Choose based on suitable expression and benchmark on realistic data when optimization is needed.

**Keeping the Consumer to call after the callback.** Emit results immediately during the mapper execution and do not use the Consumer as an asynchronous callback.

## 17. Key Takeaways

- `LongStream.mapMulti` accepts `LongMapMultiConsumer` and returns `LongStream`.
- `LongMapMultiConsumer.accept(long, LongConsumer)` receives the source value along with the Consumer that emits output values.
- Each call to `LongConsumer.accept(long)` produces one element; do not call it to emit zero elements; call it multiple times to emit multiple numbers.
- Use `LongStream.mapMulti` when the source is already `long` and the expansion logic uses loops or conditional branches.
- Use `Stream<T>.mapMultiToLong` when the source consists of objects but the output is one or more `long` values.
- Use `map` for one-to-one relationships, `filter` for filtering, and `flatMap` when the mapper naturally creates a nested `LongStream`.
- `LongStream` keeps primitive values and supports specialized arithmetic operations.
- Pay attention to overflow, lazy evaluation, encounter order, and thread safety in parallel execution.
- Use `BigInteger` if exact calculations beyond the `long` range are needed; use `boxed()` or `mapToObj` when the next step requires objects.

When both input and output are long integers, `LongStream.mapMulti` together with `LongMapMultiConsumer` provides a way to emit zero, one, or many values directly within a primitive Stream pipeline, keeping data-expansion logic clear without creating a nested Stream for every element.
