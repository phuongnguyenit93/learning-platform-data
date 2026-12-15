# mapMultiToLong and LongConsumer for Long Integer Results

`Stream.mapMultiToLong` is a specialized variant of `mapMulti` when output values have the primitive `long` type. The mapper receives the source element along with a `LongConsumer`; each call to `accept(long)` emits a `long` value into the resulting `LongStream`. A single source element can emit zero, one, or many values.

This method fits when you need to extract multiple long integers from an object, iterate over child values, or emit quantities such as byte sizes, record counts, large numeric identifiers, and epoch timestamps. Because the result is a `LongStream`, the pipeline can use specialized arithmetic operations without boxing each value into `Long`.

## 1. What Is mapMultiToLong?

`mapMultiToLong` is a method on `Stream<T>`, added in Java 16. The method takes a mapper of type `BiConsumer` and returns a `LongStream`.

General signature:

```java
LongStream mapMultiToLong(
    BiConsumer<? super T, ? super LongConsumer> mapper
)
```

The components have the following meanings:

- `T` is the element type of the source Stream.
- The mapper receives the source element of type `T` as its first parameter.
- The second parameter is a `LongConsumer`, used to emit `long` values.
- Each call to `accept(long)` produces one element in the resulting `LongStream`.
- The mapper does not return `long` directly; it sends each value through the Consumer.

Skeleton example:

```java
import java.util.stream.LongStream;
import java.util.stream.Stream;

Stream<String> source = Stream.of("batch-A", "batch-B");

LongStream result = source.mapMultiToLong((batch, emit) -> {
    emit.accept(1_000_000_000L);
    emit.accept(2_000_000_000L);
});
```

Each source element emits two `long` values. If the mapper does not call `emit.accept`, the current source element contributes no values to the result.

## 2. LongConsumer and the accept(long) Method

`LongConsumer` is a functional interface in `java.util.function`, representing an action that accepts a primitive `long` value.

```java
@FunctionalInterface
public interface LongConsumer {
    void accept(long value);
}
```

In the mapper of `mapMultiToLong`, the second parameter has type `LongConsumer`. Parameter names can be `emit`, `output`, or `consumer`:

```java
import java.util.List;

List<String> files = List.of("report.csv", "archive.zip");

long[] sizes = files.stream()
    .mapMultiToLong((file, emit) -> {
        emit.accept(file.length());
    })
    .toArray();
```

In this example, `String.length()` returns `int`; Java widens that value to `long` when passing it to `LongConsumer.accept`. With real data that is already `long`, values are passed directly without going through a `Long` wrapper.

You can call `accept` multiple times in the same mapper execution:

```java
import java.util.List;

List<String> files = List.of("report.csv", "archive.zip");

long[] metrics = files.stream()
    .mapMultiToLong((file, emit) -> {
        emit.accept(file.length());
        emit.accept(file.length() * 1_000L);
    })
    .toArray();
```

Each filename emits two numbers. The result is still `long[]`, because the intermediate operation returns a `LongStream`.

## 3. Emitting Zero, One, or Many long Values

The number of `accept` calls determines how many output elements each source element contributes:

| How the mapper handles it | Number of output elements |
|---|---:|
| Do not call `emit.accept` | 0 |
| Call `emit.accept` once | 1 |
| Call `emit.accept` multiple times | Multiple |

For example, each data packet contains counts of bytes sent and bytes received. We emit only positive values:

```java
import java.util.List;

record NetworkSample(String host, long bytesSent, long bytesReceived) {}

List<NetworkSample> samples = List.of(
    new NetworkSample("api-1", 5_000_000_000L, 8_000_000_000L),
    new NetworkSample("api-2", 0L, 2_500_000_000L),
    new NetworkSample("api-3", 1_200_000_000L, 0L)
);

long[] byteCounts = samples.stream()
    .mapMultiToLong((sample, emit) -> {
        if (sample.bytesSent() > 0) {
            emit.accept(sample.bytesSent());
        }

        if (sample.bytesReceived() > 0) {
            emit.accept(sample.bytesReceived());
        }
    })
    .toArray();
```

Result:

```text
[5000000000, 8000000000, 2500000000, 1200000000]
```

Each sample can emit zero, one, or two values. Fields that are zero do not call the Consumer and thus do not appear in the resulting array. Values larger than `int` limits are preserved because the mapper emits `long`.

If you only need to keep or discard an already existing value, `filter` usually expresses the intent more clearly. `mapMultiToLong` fits when one source element can produce multiple values or needs to inspect fields/child data to emit long integers.

## 4. Example: Flattening Lists of Long Integers

A record may contain a list of `long` sizes or counts. We can concatenate the nested lists into a single `LongStream`:

```java
import java.util.List;

record StorageNode(String name, List<Long> objectSizes) {}

List<StorageNode> nodes = List.of(
    new StorageNode("node-A", List.of(4_000_000_000L, 2_500_000_000L)),
    new StorageNode("node-B", List.of(8_000_000_000L)),
    new StorageNode("node-C", List.of())
);

long[] allSizes = nodes.stream()
    .mapMultiToLong((node, emit) -> {
        for (long size : node.objectSizes()) {
            emit.accept(size);
        }
    })
    .toArray();
```

Result:

```text
[4000000000, 2500000000, 8000000000]
```

The mapper iterates over each node's list of sizes and emits each value through `LongConsumer`. A node with an empty list emits no elements. Output order follows the order of nodes in the source Stream and the order of elements in each list.

Because `objectSizes()` returns `List<Long>`, the for-each loop reads each `Long` and unboxes it to `long` when calling `emit.accept`. If the data could contain nulls, check for null before unboxing.

## 5. Example: Emitting Epoch Timestamps

Epoch millisecond timestamps are commonly represented as `long`. An event may have a start time and several related milestones. We can emit the valid milestones:

```java
import java.util.List;

record JobTimeline(
    String jobId,
    long startedAt,
    long completedAt,
    long lastHeartbeat
) {}

List<JobTimeline> jobs = List.of(
    new JobTimeline("J-01", 1_800_000_000_000L, 1_800_000_003_000L, 1_800_000_002_000L),
    new JobTimeline("J-02", 1_800_000_010_000L, 0L, 1_800_000_012_000L)
);

long[] timestamps = jobs.stream()
    .mapMultiToLong((job, emit) -> {
        emit.accept(job.startedAt());

        if (job.completedAt() > 0) {
            emit.accept(job.completedAt());
        }

        if (job.lastHeartbeat() > 0) {
            emit.accept(job.lastHeartbeat());
        }
    })
    .toArray();
```

Each job always emits its start time; completion time and heartbeat are emitted only if they have valid values under the application's convention. The result remains long integers, suitable for subsequent interval calculations or time-based sorting.

Note: the value `0` here is the example's data convention to represent an absent timestamp. In real systems, explicitly model absent timestamps—for example with `OptionalLong` or a separate status field—rather than assuming every application uses epoch zero this way.

## 6. Continuing Processing with LongStream Operations

`mapMultiToLong` returns a `LongStream`, so specialized operations for `long` can be used directly:

| Operation | Purpose |
|---|---|
| `sum()` | Computes the sum and returns `long` |
| `average()` | Computes the average and returns `OptionalDouble` |
| `min()` / `max()` | Finds minimum/maximum value and returns `OptionalLong` |
| `count()` | Counts elements |
| `summaryStatistics()` | Collects count, sum, min, max, and average |
| `toArray()` | Collects results into `long[]` |
| `boxed()` | Converts to `Stream<Long>` when downstream APIs require objects |

Example summing bytes sent and received:

```java
long totalBytes = samples.stream()
    .mapMultiToLong((sample, emit) -> {
        if (sample.bytesSent() > 0) {
            emit.accept(sample.bytesSent());
        }

        if (sample.bytesReceived() > 0) {
            emit.accept(sample.bytesReceived());
        }
    })
    .sum();
```

With the data in section 3, the total is `16_700_000_000L`. There is no need to create `Long[]` or `List<Long>` just to sum the values.

To obtain multiple statistical metrics at once:

```java
import java.util.LongSummaryStatistics;

LongSummaryStatistics statistics = samples.stream()
    .mapMultiToLong((sample, emit) -> {
        if (sample.bytesSent() > 0) {
            emit.accept(sample.bytesSent());
        }

        if (sample.bytesReceived() > 0) {
            emit.accept(sample.bytesReceived());
        }
    })
    .summaryStatistics();
```

With the same data, the statistics cover four elements, with sum `16_700_000_000`, minimum `1_200_000_000`, and maximum `8_000_000_000`. If the Stream is empty, `sum()` returns `0`, while `average()`, `min()`, and `max()` return their respective empty Optionals.

## 7. Watch Out for Overflow When Summing long Values

The `long` type has a larger range than `int`, yet it still has limits. `LongStream.sum()` performs addition on `long`; if the sum exceeds `Long.MAX_VALUE` or falls below `Long.MIN_VALUE`, the result can overflow and wrap around according to signed integer representation. The method does not throw an overflow error on its own.

If the total could exceed the `long` range, choose a representation suited to your requirements, such as summing with `BigInteger`:

```java
import java.math.BigInteger;
import java.util.List;

List<Long> values = List.of(
    Long.MAX_VALUE,
    1L
);

BigInteger exactTotal = values.stream()
    .map(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);
```

In this example, `BigInteger` accurately retains a sum larger than `Long.MAX_VALUE`. If individual source values already exceed the `long` range, an appropriate data type must be used from the start; `mapMultiToLong` cannot recover precision lost during casting.

## 8. Comparing mapMultiToLong, mapMulti, and mapToLong

These methods have different output shapes:

| Method | Mapper emits/returns | Resulting Stream type |
|---|---|---|
| `mapMulti` | `Consumer<R>` accepting object of type `R` | `Stream<R>` |
| `mapMultiToLong` | `LongConsumer` accepting `long` | `LongStream` |
| `mapToLong` | Mapper returns exactly one `long` | `LongStream` |

Use `mapToLong` when each source element always produces exactly one long integer:

```java
long[] sizes = nodes.stream()
    .mapToLong(node -> node.objectSizes().stream()
        .mapToLong(Long::longValue)
        .sum())
    .toArray();
```

Use `mapMultiToLong` when a source element can emit zero or many values:

```java
long[] allSizes = nodes.stream()
    .mapMultiToLong((node, emit) -> {
        for (long size : node.objectSizes()) {
            emit.accept(size);
        }
    })
    .toArray();
```

If you use `mapMulti` to emit `Long` objects, the output type is `Stream<Long>`:

```java
List<Long> allSizes = nodes.stream()
    .<Long>mapMulti((node, emit) -> {
        for (long size : node.objectSizes()) {
            emit.accept(size);
        }
    })
    .toList();
```

When subsequent steps compute sum, min, max, or arithmetic statistics, `mapMultiToLong` is usually more suitable because it keeps results in `LongStream`. If the target API needs `Long` objects, you can use `mapMulti` or convert from `LongStream` with `boxed()`.

## 9. Comparing with flatMapToLong

`flatMapToLong` fits when the mapper naturally returns a `LongStream` for each source element. With the list of node sizes, you can write:

```java
import java.util.List;

List<Long> allSizes = nodes.stream()
    .flatMapToLong(node ->
        node.objectSizes().stream().mapToLong(Long::longValue)
    )
    .boxed()
    .toList();
```

If the result needs to be a `long[]` array, drop the `boxed()` step and call `toArray()` directly:

```java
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

Choose `flatMapToLong` when the transformation naturally produces a `LongStream` and you want to compose operations on the nested Stream. Choose `mapMultiToLong` when iterating over child collections with loops or conditional branches expresses the logic more clearly.

`mapMultiToLong` generally fits small output counts per source element. If an element can emit a very large or unbounded amount of values, consider `flatMapToLong` with a nested Stream. Do not assume one method is always faster than the other; performance depends on data, the mapper, the JDK, and subsequent operations.

## 10. Why Use LongConsumer Instead of Consumer<Long>?

`Consumer<Long>` accepts a `Long` wrapper object, while `LongConsumer` accepts a primitive `long` value directly.

| Aspect | `Consumer<Long>` | `LongConsumer` |
|---|---|---|
| Accepted type | `Long` | `long` |
| Corresponding Stream type | `Stream<Long>` | `LongStream` |
| Boxing at output | May occur when converting `long` to `Long` | No boxing needed to call `accept(long)` |
| Specialized arithmetic operations | Requires conversion or unboxing | Built into `LongStream` |

Example using `Consumer<Long>`:

```java
import java.util.List;

List<String> ids = List.of("customer-100", "customer-200");

List<Long> lengths = ids.stream()
    .<Long>mapMulti((id, emit) -> {
        emit.accept((long) id.length());
    })
    .toList();
```

Example using `LongConsumer`:

```java
import java.util.List;
import java.util.stream.LongStream;

List<String> ids = List.of("customer-100", "customer-200");

LongStream lengths = ids.stream()
    .mapMultiToLong((id, emit) -> {
        emit.accept(id.length());
    });
```

Primitive specialization can reduce boxing and unboxing in the pipeline. However, if the data source is a `Long` collection, reading elements may still require unboxing; if the terminal operation requires `List<Long>`, `boxed()` will recreate wrappers. Evaluate the entire pipeline rather than just one isolated operation.

## 11. Converting from LongStream to Objects When Needed

If arithmetic operations are complete and the next step requires objects, you can use `mapToObj` or `boxed()`.

Example creating labels for each size:

```java
import java.util.List;

List<String> labels = nodes.stream()
    .mapMultiToLong((node, emit) -> {
        for (long size : node.objectSizes()) {
            emit.accept(size);
        }
    })
    .mapToObj(size -> "bytes=" + size)
    .toList();
```

If you only need a list of `Long`, use `boxed()`:

```java
List<Long> boxedSizes = nodes.stream()
    .mapMultiToLong((node, emit) -> {
        for (long size : node.objectSizes()) {
            emit.accept(size);
        }
    })
    .boxed()
    .toList();
```

Convert to objects only when reference types are needed by the next API or data model. If the pipeline only performs arithmetic calculations, keeping `LongStream` avoids unnecessary boxing.

## 12. Related Primitive Variants

The Stream API has three specialized methods following the same pattern:

- `mapMultiToInt` uses `IntConsumer` and returns `IntStream`.
- `mapMultiToLong` uses `LongConsumer` and returns `LongStream`.
- `mapMultiToDouble` uses `DoubleConsumer` and returns `DoubleStream`.

Choose the type based on the data's value domain:

- Use `int` when values fit within the 32-bit integer range.
- Use `long` for counts, sizes, or timestamps that may exceed `int` limits.
- Use `double` for quantities requiring floating-point representation.

Do not force a value into `long` just to use `mapMultiToLong` if the original type or required precision is something else. Primitive specialization avoids wrappers, but it does not change the representational limits of the numeric type.

## 13. Lazy Evaluation and Usage Notes

`mapMultiToLong` is an intermediate operation. The mapper executes only when a terminal operation consumes the pipeline, such as `sum()`, `toArray()`, `count()`, or `summaryStatistics()`.

If the terminal operation can short-circuit, the pipeline may not process all source elements. Do not rely on the mapper to perform side effects that must occur once for every element.

With parallel Streams, mappers for different source elements may run concurrently. Emit results independently per element, and do not update a shared array or mutable collection from the mapper. Call `emit.accept` immediately inside the callback; do not store the `LongConsumer` to call after the mapper finishes or from an asynchronous task.

## 14. Common Mistakes

**Using Consumer<Long> when LongConsumer is expected.** `mapMultiToLong` requires `LongConsumer`. Call `emit.accept(longValue)` with a primitive value.

**Thinking the mapper must return long.** The mapper is a `BiConsumer` and returns no result. Every value must be emitted via `emit.accept`.

**Calling accept only once even when multiple values must be emitted.** One source element can call `accept` multiple times. Place the calls inside loops or corresponding branches.

**Using mapMultiToLong for a simple one-to-one transformation.** If each element always produces exactly one `long` value, `mapToLong` is usually more concise.

**Using mapMultiToLong when the mapper naturally creates a LongStream.** If a suitable nested Stream already exists, `flatMapToLong` may express the intent more clearly.

**Assuming a long sum cannot overflow.** `LongStream.sum()` does not automatically check for overflow. If the total can exceed the `long` range, use an exact calculation method like `BigInteger`.

**Boxing early and then unboxing again.** Avoid converting to `Stream<Long>` if subsequent steps only need operations on `LongStream`.

**Assuming mapMultiToLong is always faster than flatMapToLong.** Measure on realistic data and environment when optimization is needed.

## 15. Key Takeaways

- `mapMultiToLong` takes a mapper of type `BiConsumer<? super T, ? super LongConsumer>`.
- `LongConsumer.accept(long)` emits a primitive `long` value into the `LongStream`.
- Do not call `accept` so a source element produces no results; call it multiple times to emit multiple values.
- Use `mapMultiToLong` when emitting numbers with loops or multiple branches is natural and the result count per element is small.
- Use `mapToLong` for one-to-one transformations; use `flatMapToLong` when the mapper naturally produces a `LongStream`.
- `LongStream` supports `sum`, `average`, `min`, `max`, `count`, and `summaryStatistics`.
- `LongConsumer` lets you emit `long` without boxing each value into `Long` at the output.
- `long` totals can still overflow; use `BigInteger` if exact totals beyond the `long` range are needed.
- Use `boxed()` or `mapToObj` when the next step requires objects.

When output data consists of long integers and each source element can emit zero, one, or many values, `mapMultiToLong` combined with `LongConsumer` creates a clear pipeline that leverages `LongStream` operations and reduces unnecessary boxing.
