# `Stream.gather()` and Its Position in the Pipeline

The Stream API has familiar operations such as `filter()`, `map()`, and `flatMap()`. They work well for many element-wise transformations, but make it difficult to directly express operations that need to remember previous elements, group multiple elements together, produce step-by-step accumulated results, or process a bounded number of concurrent tasks.

`Stream.gather()` adds an extension point to the pipeline. This method accepts a `Gatherer` and returns a new `Stream`. A Gatherer can read multiple input elements, maintain internal state, emit zero, one, or multiple elements, and perform work when the input source finishes. Because `gather()` is an intermediate operation, it can sit between `filter()`, `map()`, and other intermediate operations before the pipeline reaches a terminal operation.

In Java 23, Stream Gatherers were still in their second Preview under JEP 473. The feature was standardized in Java 24 under JEP 485. On JDK 24 and later, `Stream.gather()`, `Gatherer`, and the `Gatherers` class are stable APIs, with no need to enable preview.

## 1. Position of `gather()` in a Stream Pipeline

A Stream pipeline consists of three parts:

1. **Source**: the data source, such as `Collection.stream()`, `Stream.of(...)`, or a stream created from a file.
2. **Intermediate operations**: operations that return a new Stream, such as `filter()`, `map()`, `sorted()`, and `gather()`.
3. **Terminal operation**: the operation that initiates processing and produces the final result, such as `toList()`, `count()`, `reduce()`, or `forEach()`.

`gather()` sits in the second part. It receives data that has passed through upstream steps and forwards the Gatherer's output to downstream steps.

According to the API specification, `gather()` is a *stateful intermediate operation*: it may require state across input elements to decide when and what data to emit. This differs from ordinary `map()`, which typically transforms each element independently.

```text
Source
  |
  v
filter() / map() / upstream steps
  |
  v
gather(Gatherer)       <- accepts T, emits R
  |
  v
map() / filter() / downstream steps
  |
  v
Terminal operation
```

The API signature has the form:

```java
default <R> Stream<R> gather(Gatherer<? super T, ?, R> gatherer)
```

If the Stream before `gather()` has element type `T`, the Gatherer receives elements of type `T` and produces a new Stream with element type `R`. Therefore, the pipeline's data type can change at the `gather()` step.

`gather()` is declared on `Stream<T>`. Primitive streams such as `IntStream`, `LongStream`, and `DoubleStream` do not have this method directly. If you need to use a Gatherer with a primitive stream, you can convert it to an object stream via `boxed()` and continue the pipeline:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

List<List<Integer>> pairs = IntStream.of(1, 2, 3, 4)
        .boxed()
        .gather(Gatherers.windowFixed(2))
        .toList();
```

For example, `windowFixed(2)` transforms a `Stream<Integer>` into a `Stream<List<Integer>>`: each output element is a group of integers rather than an individual integer.

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowFixed(2))
        .toList();

System.out.println(batches);
```

Output:

```text
[[1, 2], [3, 4], [5, 6]]
```

After `gather()`, subsequent operations receive a `List<Integer>` on each turn. For instance, you can compute the sum of each group:

```java
List<Integer> batchTotals = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowFixed(2))
        .map(batch -> batch.stream()
                .mapToInt(Integer::intValue)
                .sum())
        .toList();

System.out.println(batchTotals);
```

Output:

```text
[3, 7, 11]
```

This is an important distinction: `gather()` does not terminate the pipeline with an aggregated value. It creates a new Stream for subsequent operations to continue processing.

## 2. Why Does the Position of `gather()` Change the Result?

Steps in a pipeline are applied in order. A Gatherer only receives the elements forwarded to it by upstream steps. Moving `filter()` from before `gather()` to after `gather()` changes the dataset that the Gatherer groups.

### Filtering First, Then Grouping

```java
List<List<Integer>> result = Stream.of(1, 2, 3, 4, 5, 6)
        .filter(number -> number % 2 == 0)
        .gather(Gatherers.windowFixed(2))
        .toList();

System.out.println(result);
```

Processing flow:

```text
[1, 2, 3, 4, 5, 6]
       |
       v filter even numbers
[2, 4, 6]
       |
       v windowFixed(2)
[[2, 4], [6]]
```

The result is `[[2, 4], [6]]`. The last element forms an under-sized window, which is still emitted.

### Grouping First, Then Filtering Within Each Group

```java
List<List<Integer>> result = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowFixed(2))
        .map(batch -> batch.stream()
                .filter(number -> number % 2 == 0)
                .toList())
        .toList();

System.out.println(result);
```

Output:

```text
[[2], [4], [6]]
```

Here, the Gatherer receives all six elements and creates three windows first. The downstream `map()` then filters the numbers within each window. Both pipelines use the same filter and the same Gatherer, but their meaning differs because their positions differ.

When designing a pipeline, determine whether the Gatherer should process raw data, filtered data, or transformed data. This decision directly affects group boundaries, accumulated state, and the number of output elements.

## 3. How Do `Gatherer` and `Gatherers` Differ?

`Gatherer<T, A, R>` is the interface describing an intermediate operation. The three type parameters have the following meanings:

| Parameter | Meaning |
| --- | --- |
| `T` | Input element type accepted by the Gatherer |
| `A` | Internal state type the Gatherer may use to remember data across processing steps |
| `R` | Output element type forwarded down the pipeline |

A Gatherer can be built from four components:

- `initializer()`: creates the initial state for an execution.
- `integrator()`: accepts each input element, updates state, and can emit data downstream.
- `combiner()`: combines two intermediate states when the operation supports parallel processing.
- `finisher()`: performs a final action when upstream finishes, optionally emitting additional results from remaining state.

Not every Gatherer needs to implement all four components manually. Factory methods on `Gatherer` provide ways to construct a Gatherer from the needed components. If you only need common operations, prefer the built-in implementations in the `Gatherers` class.

`Gatherers` is a utility class containing factory methods for built-in Gatherers. In JDK 26, this class provides five operations: `windowFixed()`, `windowSliding()`, `fold()`, `scan()`, and `mapConcurrent()`.

## 4. Built-in Gatherers in Modern JDK

### `windowFixed(int windowSize)` — Grouping by Fixed Windows

`windowFixed()` divides elements into consecutive groups of a fixed size. Groups do not overlap. If the source has no elements, no windows are created. If the remaining elements at the end are fewer than the window size, the final group is still emitted with the remaining elements.

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(windows);
```

Output:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

Common applications:

- Splitting a list into small batches for batch submission.
- Aggregating metrics across consecutive groups of records.
- Splitting data into chunks for processing or paginated display.

The `windowSize` parameter must be greater than or equal to 1; if less than 1, the API throws `IllegalArgumentException`. The returned window lists are unmodifiable. You should not assume a specific implementation type for these lists.

The API also notes that windows may be allocated contiguously and eagerly during evaluation. Choosing a very large window size can significantly increase memory usage.

### `windowSliding(int windowSize)` — Grouping by Sliding Windows

`windowSliding()` creates windows with overlapping elements. After each window, the oldest element is dropped and the next element is appended.

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
```

Output:

```text
[[1, 2, 3],
 [2, 3, 4],
 [3, 4, 5],
 [4, 5, 6],
 [5, 6, 7],
 [6, 7, 8]]
```

Unlike fixed windows, sliding windows fit cases where each result depends on a consecutive slice of data of fixed length:

- Computing moving averages of a numeric series.
- Detecting trends across a recent number of events.
- Comparing adjacent groups of records.

If the source has fewer elements than `windowSize`, the Gatherer creates only one window containing all elements of the source. If the source is empty, no window is created. The output lists are also unmodifiable lists. Choosing an overly large window can increase memory consumption during pipeline evaluation.

### `scan(Supplier<R> initial, BiFunction<R, T, R> scanner)` — Emitting Accumulated Results Step by Step

`scan()` performs a *prefix scan*: after each input element, the Gatherer updates the accumulated value and emits the new value downstream. Unlike `reduce()`, it retains intermediate results instead of returning only the final result.

```java
List<Integer> runningTotals = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

System.out.println(runningTotals);
```

Output:

```text
[5, 8, 10, 14]
```

The value `0` is the initial state and is not emitted as a separate element. Each input produces a new accumulated value.

`scan()` is suitable for:

- Computing running totals over time.
- Computing the balance after each transaction.
- Producing a sequence of states or cumulative values to display progress.

### `fold(Supplier<R> initial, BiFunction<R, T, R> folder)` — Folding the Entire Source into One Result

`fold()` accumulates elements in encounter order into a single final result. If processing raises no exception, this Gatherer emits only one element. This operation is suitable when you need an order-dependent aggregation or do not have a suitable state-combining function for parallel processing.

```java
List<Integer> folded = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

System.out.println(folded);
```

Output:

```text
[14]
```

Comparing `scan()` and `fold()`:

| Characteristic | `scan()` | `fold()` |
| --- | --- | --- |
| Updates state after each element | Yes | Yes |
| Emits result after each element | Yes | No |
| Typical number of output elements | One result per input | One final result |
| Purpose | Track intermediate accumulated values | Produce a single final folded value |

`fold()` remains an intermediate operation: its result is a Stream that can continue through `map()`, `filter()`, or a terminal operation. If you only need the final value and do not need to continue the pipeline, `reduce()` may be a more direct choice.

### `mapConcurrent(int maxConcurrency, Function<T, R> mapper)` — Transforming Multiple Elements Concurrently

`mapConcurrent()` applies the `mapper` function to input elements with a maximum concurrency specified by `maxConcurrency`. The API uses virtual threads and preserves result order according to the Stream's encounter order.

```java
List<ProductDetails> details = productIds.stream()
        .gather(Gatherers.mapConcurrent(4, this::loadProductDetails))
        .toList();
```

This example allows up to four product detail loading operations to run concurrently. Results are still passed down the pipeline in the order of `productIds`.

`mapConcurrent()` is useful when each element needs an independent operation, typically service calls or I/O with waiting time. The `maxConcurrency` parameter must be at least 1. Bounding the number of concurrent tasks helps control pressure on external services or databases.

Do not confuse `mapConcurrent()` with `parallelStream()`:

- `mapConcurrent()` executes the mapper concurrently using virtual threads with a specific task limit and preserves output order.
- `parallelStream()` delegates pipeline execution to the Stream parallel processing framework; it does not mean each mapper runs on a virtual thread.
- `mapConcurrent()` does not inherently make a CPU-bound calculation faster; the benefit is clearer when the mapper has I/O waiting time.

If downstream no longer needs results, in-flight tasks are cancelled on a best-effort basis. You should not treat this cancellation as a guarantee that all external tasks have stopped immediately.

## 5. Combining Multiple Gatherers in a Pipeline

A Gatherer can be combined with another Gatherer using `andThen()`. The second Gatherer receives the output of the first Gatherer. This syntax helps express a chain of transformations as a reusable intermediate operation.

Example: compute a running total, then group the totals into chunks of two results.

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> groupedTotals = Stream.of(1, 2, 3, 4, 5)
        .gather(
                Gatherers.scan(() -> 0, Integer::sum)
                        .andThen(Gatherers.windowFixed(2))
        )
        .toList();

System.out.println(groupedTotals);
```

Output:

```text
[[1, 3], [6, 10], [15]]
```

You can write the same logic using two consecutive `gather()` calls:

```java
Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .gather(Gatherers.windowFixed(2))
        .toList();
```

Both styles have the same meaning. A Stream implementation may fuse consecutive `gather()` calls into a combined operation, though the API does not require every implementation to perform this optimization.

## 6. `gather()` as an Intermediate Operation: Laziness and Short-Circuiting

Like other intermediate operations, `gather()` does not consume the source immediately when called. The pipeline only begins processing when a terminal operation is invoked. This allows combining a Gatherer with downstream steps such as `limit()`, `findFirst()`, or `findAny()`.

A Gatherer may buffer data temporarily before emitting results. For example, `windowFixed(3)` must receive three elements to form a complete window, except for the final window when the source finishes. Thus, an input element does not necessarily produce an output element immediately.

Some Gatherers can also short-circuit: the integrator signals that no further input needs to be processed. This is useful when turning an infinite source into a finite stream or when the required result has been found. However, not all Gatherers short-circuit in the same way; you must consider the specific behavior of the Gatherer being used and the terminal operation at the end of the pipeline.

Example with fixed windows:

```java
List<List<Integer>> firstTwoBatches = Stream.iterate(1, number -> number + 1)
        .gather(Gatherers.windowFixed(3))
        .limit(2)
        .toList();

System.out.println(firstTwoBatches);
```

Output:

```text
[[1, 2, 3], [4, 5, 6]]
```

The pipeline only needs to produce two windows to satisfy `limit(2)`. The infinite source does not need to be consumed completely.

In contrast, `fold()` only emits a result after upstream has finished processing. Therefore, placing `limit(1)` after `fold()` does not mean only one input element is processed; the Gatherer still needs to complete the fold to produce the single result.

## 7. Parallel Processing and Gatherer State

`Stream.gather()` preserves the execution mode of the input Stream. However, whether the pipeline can actually execute the Gatherer in parallel depends on the Gatherer's ability to combine state.

For a custom Gatherer:

- `initializer()` creates separate state for each processing partition.
- `integrator()` processes elements in a chunk of data and updates the corresponding state.
- `combiner()` must properly combine two states if parallel processing is to be supported.
- `finisher()` finalizes the state after data has been processed.

If a Gatherer uses the default combiner, it is evaluated only sequentially. Calling `.parallel()` on the Stream does not automatically generate a valid combiner for the Gatherer. Designing a combiner incorrectly can lose order, merge state improperly, or produce results that are not equivalent to sequential execution.

For Gatherers with mutable state such as `ArrayList`, the library manages separate states when partitioning data and combines them according to the Gatherer's contract. You do not need to manually share the same mutable state across threads. You must not retain or expose references to the state or `Gatherer.Downstream` outside the execution scope of the corresponding functions.

`mapConcurrent()` is a special case: it manages mappers running concurrently on virtual threads with a bounded task count while preserving result order. There is no need to add `.parallel()` just to enable concurrency for this mapper.

## 8. When Should Built-in Gatherers Be Used?

| Need | Suitable API |
| --- | --- |
| Split data into non-overlapping groups | `Gatherers.windowFixed(size)` |
| Create groups with overlapping elements | `Gatherers.windowSliding(size)` |
| Compute accumulated values after each element | `Gatherers.scan(initial, scanner)` |
| Fold the entire source into one ordered result | `Gatherers.fold(initial, folder)` |
| Run a mapper concurrently with a task limit | `Gatherers.mapConcurrent(maxConcurrency, mapper)` |
| Need a custom intermediate operation not covered by the APIs above | Create a custom `Gatherer` |

Before writing a custom Gatherer, check whether `filter()`, `map()`, `flatMap()`, `mapMulti()`, `reduce()`, or `collect()` already meets the need. A Gatherer is valuable when logic requires state across elements, many-to-many transformation, grouping, short-circuiting, or a specialized intermediate step that can compose into a pipeline.

## 9. Status Across Java Versions

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 461 | First preview of Stream Gatherers |
| Java 23 | JEP 473 | Second preview |
| Java 24 | JEP 485 | Official feature, stable API |
| Java 25 and later | — | Continue using the stable API, no preview flag required |

If you need to test with JDK 23, preview must be enabled when compiling and running:

```shell
javac --enable-preview --release 23 Main.java
java --enable-preview Main
```

With JDK 24 and later, use the stable API without enabling preview:

```shell
javac Main.java
java Main
```

Modern examples should use the API standardized in Java 24. Do not copy Java 23 preview instructions into a new project if the project is running on JDK 24 or later.

## References

- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview status in Java 23.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — official specification in Java 24.
- [Stream (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html) — signature, position, and stateful intermediate operation characteristics of `Stream.gather()`.
- [Gatherer (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html) — the `T`, `A`, `R` model, initializer, integrator, combiner, finisher functions, and Gatherer composition.
- [Gatherers (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html) — specification of the five built-in Gatherers and the constraints of each operation.
