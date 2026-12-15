# The Problem of Stateful Intermediate Transformations

Some transformations on a Stream need to remember previously encountered data. Examples include grouping transactions into batches, computing running totals, creating moving averages, or calling a service for multiple elements with a bounded number of concurrent tasks. Operations like `map` and `filter` process each element independently and therefore cannot directly express these problems.

**Gatherer** extends Stream with a kind of intermediate transformation that can maintain state, buffer data, emit zero or more results per element, and perform an action when the data source finishes. The `java.util.stream.Gatherers` class provides five built-in transformations. This API was standardized in **JDK 24** under JEP 485; the examples in this article use the stable API of JDK 24 and later and cross-reference Java SE 26. No preview flag is needed to use it.

## 1. When Does a Transformation Need State?

A stateful intermediate transformation retains information from previous elements to decide how to process the next element. This requirement can be recognized through several problem patterns:

| Need | Example | Desired Result |
|---|---|---|
| Group by a fixed count | Split 8 records into batches of 3 records each | `[1,2,3]`, `[4,5,6]`, `[7,8]` |
| Look back at a recent data window | Compute the average of the last 3 measurements | A sliding window per element |
| Accumulate while keeping each milestone | Track total balance after each transaction | `10, 25, 18, 40` |
| Need only a single final aggregated result | Sum or concatenate the contents of the entire source | One result after processing completes |
| Transform multiple elements using waiting tasks | Call a service to fetch details for each product ID | Results in source order, with bounded concurrent tasks |

Loops and temporary variables can solve each of these problems. However, when the transformation belongs between steps of a Stream pipeline, that approach often forces breaking up the pipeline, collecting data into an intermediate collection, or writing a custom processing class. `Stream.gather(...)` allows expressing this step directly as an intermediate operation.

### Position of `gather` in a Pipeline

~~~mermaid
flowchart LR
    A["Data source"] --> B["filter / map"]
    B --> C["gather(Gatherers...)"]
    C --> D["further map / filter"]
    D --> E["Terminal operation"]
~~~

`gather` is a **stateful intermediate operation**: it returns a new Stream and is executed when the terminal operation begins traversing the pipeline. The output of a Gatherer is still a Stream, so it can be followed by `map`, `filter`, `limit`, `toList`, or another terminal operation.

## 2. The Five Built-in Transformations

The transformations are invoked through the `Gatherers` class:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
~~~

| API | Transformation Shape | What Is the State Data Used For? |
|---|---|---|
| `windowFixed(size)` | Multiple elements into one group | Hold elements until the window size is reached |
| `windowSliding(size)` | Multiple elements into overlapping groups | Keep the most recent data window and shift after each element |
| `fold(initial, folder)` | Multiple elements into one result | Update an accumulator until the source ends |
| `scan(initial, scanner)` | Each element produces an accumulated result | Maintain the accumulated value and emit each prefix |
| `mapConcurrent(maxConcurrency, mapper)` | Each element produces one result | Coordinate concurrent transformations using virtual threads |

The first four directly solve grouping or accumulating problems based on element history. `mapConcurrent` is a built-in transformation for executing a mapper concurrently with a bound; it is not a prefix accumulator or data window.

## 3. `windowFixed`: Grouping into Fixed Windows

`Gatherers.windowFixed(windowSize)` splits elements in encounter order into groups of a fixed size. Each element belongs to exactly one group.

~~~java
List<List<Integer>> batches =
        Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

System.out.println(batches);
~~~

Output:

~~~text
[[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

The last group may have fewer elements than the requested size. If the source is empty, no windows are emitted.

### Practical Problem: Batch Transaction Processing

Suppose a system receives transaction IDs in order and needs to send batches of 100 transactions to a downstream processing step:

~~~java
List<List<Transaction>> batches =
        transactions.stream()
                .gather(Gatherers.windowFixed(100))
                .toList();
~~~

Each element of `batches` is a group of up to 100 transactions. If you want to process each batch immediately, you can place the processing step after the Gatherer instead of holding all results in a list:

~~~java
transactions.stream()
        .gather(Gatherers.windowFixed(100))
        .forEach(batch -> batchProcessor.process(batch));
~~~

The window lists emitted by the API are **unmodifiable**. Do not call `add`, `remove`, or `clear` on them. If the next step needs to modify a list, make a modifiable copy, such as `new ArrayList<>(batch)`.

The `windowSize` parameter must be greater than 0; a value less than 1 throws `IllegalArgumentException`. The API documentation also notes that windows may be allocated contiguously and eagerly for performance reasons. Choosing an unnecessarily large window size can increase memory usage during evaluation.

## 4. `windowSliding`: Sliding Windows over Recent Data

`Gatherers.windowSliding(windowSize)` creates overlapping groups. When a new element arrives, the window drops the oldest element and appends the new element at the end.

~~~java
List<List<Integer>> windows =
        Stream.of(1, 2, 3, 4, 5, 6)
                .gather(Gatherers.windowSliding(3))
                .toList();

System.out.println(windows);
~~~

Output:

~~~text
[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6]]
~~~

With a window size of 3, each subsequent result shifts by one element. If the source is empty, there are no windows. If the total number of elements in the source is smaller than the window size, the API emits a single window containing all available elements.

### Practical Problem: Sensor Moving Average

A monitoring system might want to smooth temperature readings using the average of the last three measurements:

~~~java
record Reading(double temperature) {}

List<Double> movingAverages =
        Stream.of(20.0, 22.0, 21.0, 24.0, 23.0)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToDouble(Double::doubleValue)
                        .average()
                        .orElseThrow())
                .toList();

System.out.println(movingAverages);
~~~

Approximate output:

~~~text
[21.0, 22.333333333333332, 22.666666666666668]
~~~

Each window is converted into an average value using `map`. This calculation occurs after the Gatherer has created the groups, so the averaging logic does not need to manage element history itself.

`windowSliding` also returns unmodifiable lists. The API documentation makes no guarantees about the concrete implementation type or serializability of these lists. When collecting all windows with `toList()`, keep in mind that the terminal operation will retain all window results in memory.

## 5. `fold`: Accumulating into a Single Final Result

`Gatherers.fold(initial, folder)` performs an ordered accumulation. The `initial` Supplier creates the starting value; the `folder` function receives the current accumulator and the next element, then returns the new state.

~~~java
List<Integer> totals =
        Stream.of(10, 20, 30, 40)
                .gather(Gatherers.fold(
                        () -> 0,
                        (current, value) -> current + value
                ))
                .toList();

System.out.println(totals);
~~~

Output:

~~~text
[100]
~~~

If no exception occurs during processing, `fold` emits only one element. For an empty source, the initial value is emitted as the result of the fold:

~~~java
List<Integer> emptyTotal =
        Stream.<Integer>empty()
                .gather(Gatherers.fold(() -> 0, Integer::sum))
                .toList();

// [0]
~~~

### Using `fold` to Build a Report

Example of joining log lines into a single string:

~~~java
String report =
        Stream.of("started", "validated", "completed")
                .gather(Gatherers.fold(
                        StringBuilder::new,
                        (builder, event) -> builder
                                .append(event)
                                .append(System.lineSeparator())
                ))
                .map(StringBuilder::toString)
                .findFirst()
                .orElse("");

System.out.println(report);
~~~

In this example, `StringBuilder::new` creates a fresh accumulator for each Gatherer execution. The `folder` function updates the accumulator and returns that same object. Once the fold finishes, the result is converted to a String and continues through the Stream pipeline.

`fold` is suitable when only the final aggregated result is needed. Because it is an intermediate transformation, the result remains an element in the Stream; it can be processed further before the terminal operation. If the goal is simply to obtain a single final value without needing an intermediate Stream, consider terminal operations such as `reduce` or `collect`.

## 6. `scan`: Emitting Each Accumulated Value

`Gatherers.scan(initial, scanner)` also maintains an accumulated value, but differs from `fold` in how it emits results: after each input element, it emits the new accumulated value. This is a **prefix scan** operation.

~~~java
List<Integer> runningTotals =
        Stream.of(10, -3, 5, 8)
                .gather(Gatherers.scan(
                        () -> 0,
                        Integer::sum
                ))
                .toList();

System.out.println(runningTotals);
~~~

Output:

~~~text
[10, 7, 12, 20]
~~~

The initial value `0` is used to compute the first prefix, but is not itself emitted as a standalone element. With a source of 4 elements, the example produces 4 accumulated values. If the source is empty, no prefix values are emitted.

### Practical Problem: Balance After Each Transaction

Given a list of balance changes, you can produce the sequence of balances after each transaction:

~~~java
List<Long> balances =
        Stream.of(500L, -120L, 80L, -30L)
                .gather(Gatherers.scan(
                        () -> 0L,
                        Long::sum
                ))
                .toList();

// [500, 380, 460, 430]
~~~

The output can continue to be filtered or transformed, for example finding balance milestones below a threshold:

~~~java
List<Long> lowBalances =
        Stream.of(500L, -120L, 80L, -430L, 100L)
                .gather(Gatherers.scan(() -> 0L, Long::sum))
                .filter(balance -> balance < 100L)
                .toList();

// [30]
~~~

`scan` is suitable for dashboards, processing progress, account balances, cumulative counts, and calculations where every intermediate state is meaningful. If only the final total is needed, `fold` produces fewer intermediate results.

## 7. `mapConcurrent`: Bounded Concurrent Transformation

`Gatherers.mapConcurrent(maxConcurrency, mapper)` executes the mapper concurrently up to the configured maximum number of tasks, using virtual threads. The API preserves the Stream's encounter order in the output, even if tasks complete in a different order.

~~~java
List<ProductDetails> details =
        productIds.stream()
                .gather(Gatherers.mapConcurrent(
                        8,
                        catalogClient::fetchDetails
                ))
                .toList();
~~~

This example limits concurrent product detail fetches to at most 8 in flight. If the request for the third product ID completes before the second, the emitted results still follow the order of `productIds`.

This transformation is useful for work involving waiting time such as HTTP calls, reading data from another service, or querying external sources. It helps increase the number of in-flight requests without manually building an executor and task queue for a simple map step.

Points to note:

- `maxConcurrency` must be greater than 0; if less than 1, the API throws `IllegalArgumentException`.
- The mapper must not be `null`.
- Results preserve encounter order, not task completion order.
- When downstream no longer needs results, in-flight tasks are cancelled on a best-effort basis.
- If a mapper completes abnormally for a result that needs to be emitted downstream, the corresponding exception is rethrown as a `RuntimeException`; the remaining tasks are requested to cancel.
- The concurrency limit should match the target service's quota and load capacity.

The mapper may run concurrently across multiple virtual threads. Avoid updating a shared mutable variable inside the mapper without proper synchronization. It is better for each mapper invocation to create and return its own result, then use subsequent Stream steps to aggregate.

## 8. Choosing the Right Transformation

You can quickly choose based on the desired output shape:

| Question | Use API |
|---|---|
| Need to split data into non-overlapping batches? | `windowFixed(size)` |
| Need overlapping groups looking back at the last N elements? | `windowSliding(size)` |
| Need only a single final accumulated result? | `fold(initial, folder)` |
| Need the accumulated value after every element? | `scan(initial, scanner)` |
| Need to call a mapper concurrently with bounded tasks and preserved result order? | `mapConcurrent(maxConcurrency, mapper)` |

### How Do `fold`, `scan`, and `reduce` Differ?

| API | Operation Type | Output |
|---|---|---|
| `Stream.reduce(...)` | Terminal operation | One final result, no Stream left to chain |
| `Gatherers.fold(...)` | Stateful intermediate operation | One aggregated element inside a Stream |
| `Gatherers.scan(...)` | Stateful intermediate operation | One accumulated element per input element |

If you only need the final value, a terminal reduction is usually simpler. If you want to pass the aggregated result through additional Stream steps, `fold` keeps it in the pipeline. If you need to observe every accumulated milestone, choose `scan`.

## 9. Ordering, Parallelism, and Memory

### Processing Order

The window operations rely on encounter order: the order in which elements are supplied by the Stream source. `fold` is an ordered accumulation; `scan` produces prefixes in that order. Do not make the source unordered if results depend on element history or order.

`mapConcurrent` can execute the mapper concurrently while still preserving encounter order in the output. This allows the next step to receive results in input order even while tasks may complete out of order.

### Parallel Streams Do Not Automatically Run Every Gatherer in Parallel

A Gatherer can have its own state, accumulator, integrator function, state combiner function, and finisher function. To process a Gatherer by splitting the source into partitions and merging them, a semantically valid combiner is required. A Gatherer using the default combiner is evaluated only sequentially. Therefore, calling `parallel()` on the source does not guarantee that every Gatherer operation will be partitioned and run in parallel.

`mapConcurrent` is a case with its own concurrency mechanism: the mapper is executed using virtual threads bounded by `maxConcurrency`. There is no need to turn the entire Stream into a parallel stream just to use this concurrency limit.

### Memory Management

- `windowFixed` and `windowSliding` need to buffer data to form windows; avoid choosing a size larger than required.
- Returned windows are unmodifiable lists. Do not rely on their concrete implementation type or serializability.
- Using `toList()` holds all results in memory. For large sources, consider processing each window downstream rather than collecting all of them.
- `fold` emits only one aggregated result, whereas `scan` emits a result for every element. If prefix history is not needed, use `fold` to avoid holding intermediate accumulated values in the final collection step.
- With `mapConcurrent`, do not set `maxConcurrency` too high relative to service quotas, connection limits, or the memory required per task.

## 10. Composing Gatherers in a Pipeline

Because a Gatherer is an intermediate operation, steps can be chained before and after it. For example: create windows of 3 measurements, compute the average of each window, and keep only values above a threshold:

~~~java
List<Reading> readings = List.of(
        new Reading(20.0), new Reading(22.0),
        new Reading(21.0), new Reading(24.0),
        new Reading(26.0)
);

List<Double> highAverages =
        readings.stream()
                .map(Reading::temperature)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToDouble(Double::doubleValue)
                        .average()
                        .orElseThrow())
                .filter(average -> average >= 23.0)
                .toList();
~~~

Multiple Gatherers can also be composed using `andThen` to create a combined Gatherer. For instance, if two Gatherers have compatible output/input types, `first.andThen(second)` connects the output of the first step to the next. This composition expresses a chain of transformations as a single unit, without changing the stateful semantics of each step.

## 11. When Is a Custom Gatherer Needed?

The built-in operations cover common needs: fixed windows, sliding windows, final accumulation, prefix scan, and concurrent mapping. If a problem requires different stateful rules—such as deduplicating consecutive elements, emitting results upon encountering group boundaries, or stopping source consumption when a threshold is reached—you may need to define a custom `Gatherer`.

A custom Gatherer typically defines four components:

| Component | Role |
|---|---|
| `initializer()` | Create private state for a single execution |
| `integrator()` | Accept an input element, update state, and optionally emit results downstream |
| `combiner()` | Merge two states when the transformation supports parallel processing |
| `finisher()` | Emit remaining results or perform final actions when the source ends |

The integrator can return `false` to signal that no further input elements are needed. This supports short-circuiting, though it must be designed carefully if the source or pipeline may be partitioned. Do not write a custom Gatherer just to replace one of the five built-in operations that already meets the requirement.

## 12. Usage Checklist

- [ ] Use JDK 24 or later; do not enable preview for Stream Gatherers.
- [ ] Determine whether the desired output is disjoint batches, sliding windows, a final total, prefixes, or concurrent mapping.
- [ ] Choose the right window size and handle cases where the source is empty or shorter than the window size.
- [ ] Do not directly mutate window lists returned by the API.
- [ ] Use a Supplier to create a fresh initial state for each evaluation.
- [ ] Choose `fold` when only the final aggregated result is needed and `scan` when every accumulated milestone is needed.
- [ ] Do not assume `parallel()` automatically partitions every Gatherer; check state-combining capability.
- [ ] Configure `mapConcurrent` according to target service limits and do not share unsynchronized mutable state in the mapper.
- [ ] Avoid collecting all windows or large results into a single collection when they can be processed incrementally downstream.

## References

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Stream.gather — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [Package java.util.stream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
