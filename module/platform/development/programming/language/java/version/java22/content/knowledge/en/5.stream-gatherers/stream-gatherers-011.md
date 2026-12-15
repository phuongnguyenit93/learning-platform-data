# Evaluating Memory and Early Termination for Large or Infinite Streams

## Why Care About Memory and Early Termination?

A Stream can represent very large datasets, continuously generated data, or an infinite stream. Adding a `Gatherer` enables maintaining state across elements, creating windows, accumulating results, or executing multiple tasks concurrently. These capabilities are useful, yet they raise two critical questions:

1. How much data does the Gatherer need to retain in memory while processing each element?
2. Once downstream has enough results, can the pipeline stop reading upstream or will it keep consuming data?

Stream Gatherers became an official API in JDK 24 via JEP 485. The examples in this lesson use `Stream.gather`, `Gatherer`, and `Gatherers` according to the current stable API, without Java 22 or Java 23 preview syntax.

## Distinguishing Gatherer Memory from Pipeline Memory

`Stream.gather(...)` is a stateful intermediate operation. It can hold internal state, yet the pipeline itself remains lazy: intermediate operations do not process elements until a terminal operation begins consuming the stream.

When evaluating memory, separate at least four parts:

```text
Data source
     |
     v
Gatherer state (A)
     |
     v
Elements emitted downstream
     |
     v
Terminal operation / result storage

Total memory also depends on in-flight tasks,
results waiting for encounter order, and intermediate structures.
```

A Gatherer with a tiny state can still lead to high memory consumption if the terminal operation stores every result. Conversely, a pipeline running indefinitely on an infinite stream can maintain steady memory if the Gatherer keeps only bounded state and the terminal operation processes and discards each result.

A useful way to estimate is:

\[
M_{total} \approx M_{source} + M_{gatherer} + M_{in\text{-}flight} + M_{downstream} + M_{overhead}
\]

This is a mental model, not an exact measurement formula. The API makes no guarantees about internal implementation or exact byte allocations for each Gatherer.

## Memory Cost of Built-In Gatherers

### `windowFixed(size)`

`windowFixed(size)` groups elements into consecutive, non-overlapping windows. Each window contains at most `size` elements; the last window may have fewer elements if upstream finishes.

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[1, 2, 3], [4, 5, 6], [7, 8]]
```

Algorithmically, the Gatherer only needs to accumulate one current window before emitting it downstream. Therefore, the accumulating state is bounded by `size`. However, the API documentation notes that windows may be allocated contiguously and eagerly for performance reasons; choosing an excessively large window size for a small stream can cause significant memory consumption during evaluation.

If `toList()` is used, all emitted windows remain retained in the resulting list. Given `n` input elements and window size `k`, the number of windows is roughly `ceil(n / k)`, while total element references across results remain roughly `n`. Thus, a Gatherer with bounded state does not mean the final result has bounded memory.

### `windowSliding(size)`

`windowSliding(size)` creates overlapping windows. Each new window retains the elements of the previous window, drops the oldest element, and adds the next element.

```java
List<List<Integer>> windows = Stream.of(10, 20, 30, 40, 50)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [[10, 20, 30], [20, 30, 40], [30, 40, 50]]
```

The Gatherer must remember at most one window of `size` elements to build the next result. If the stream has fewer elements than the window size, the Gatherer emits only one window containing all available elements; an empty stream creates no windows.

Like `windowFixed`, the API documentation allows implementations to allocate windows contiguously and eagerly. Do not assume that the resulting lists share a backing buffer or occupy only one copy of the data. If all windows are retained via `toList()`, the same input element can appear in multiple result windows; output references can grow proportionally to the number of windows multiplied by the window size.

### `scan(initial, accumulator)`

`scan` performs a prefix scan: after each element, it emits the new accumulated result. The state retained depends on the data type and accumulator logic.

```java
List<Long> totals = Stream.of(2L, 3L, 5L, 7L)
        .gather(Gatherers.scan(() -> 0L, Long::sum))
        .toList();

// [2, 5, 10, 17]
```

When the accumulator is a `long`, the Gatherer needs only one accumulated value, meaning fixed-size state. If the accumulator retains a `List` of every seen element, state grows with stream length. Therefore, the cost of `scan` cannot be judged solely from the operation name; you must inspect the data structure returned by the accumulator.

`scan` emits one result per input element. If downstream only needs the first few prefixes, `limit` or `findFirst` can stop the pipeline early. Using `toList()` on a large stream saves every prefix, and output memory grows with element count.

### `fold(initial, folder)`

`fold` accumulates the entire input in order and emits a single result only when upstream completes. It fits accumulations lacking a suitable combiner or having order dependencies.

```java
long total = Stream.of(2L, 3L, 5L, 7L)
        .gather(Gatherers.fold(() -> 0L, Long::sum))
        .findFirst()
        .orElse(0L);

// 17
```

With a `long` accumulator, state is fixed in size. But if `folder` continuously appends elements to a list, state grows with input size. Furthermore, `fold` does not emit intermediate results for downstream to process incrementally.

An essential point for infinite streams: `fold` requires upstream to finish before it can emit a result. Therefore, placing `findFirst()` after `fold` will not make an operation on an infinite stream terminate; `findFirst` is waiting for a result that the Gatherer produces only after consuming all of upstream.

### `mapConcurrent(maxConcurrency, mapper)`

`mapConcurrent` executes the mapper concurrently using virtual threads and preserves the stream's encounter order. The `maxConcurrency` parameter limits the number of tasks executing simultaneously.

```java
List<String> firstNames = names.stream()
        .gather(Gatherers.mapConcurrent(8, this::lookupDisplayName))
        .limit(20)
        .toList();
```

Limiting concurrency helps control the number of active tasks, but it does not mean the entire pipeline has constant memory. Each task can hold its own input, I/O resources, and result; later-finishing results may have to wait for earlier ones to maintain encounter order. If the mapper creates large objects or retains unbounded data itself, memory can still grow.

When downstream needs no more elements, `mapConcurrent` attempts to cancel running tasks on a best-effort basis. Do not rely on every task stopping instantaneously; the mapper should behave safely if a task finishes late or cannot be canceled immediately.

### Quick Comparison Table

| Gatherer | Logical State Required | When Results Are Emitted | Behavior on Infinite Streams |
|---|---|---|---|
| `windowFixed(k)` | At most one accumulating window of `k` elements, aside from results retained downstream. | Every `k` elements; a partial trailing window is emitted on normal upstream completion. | Can emit windows continuously; `limit` after the Gatherer can stop after a finite number of windows. |
| `windowSliding(k)` | One window of at most the `k` most recent elements, aside from results retained downstream. | Once `k` elements are available, then after each new element. | Can emit windows continuously; `limit` after the Gatherer can stop early. |
| `scan` | One accumulator; size depends on accumulator type. | After each element. | Can emit results continuously; `limit` or `findFirst` can stop early. |
| `fold` | One accumulator; can be fixed or grow with input. | Only when upstream completes. | Emits no results if upstream never ends. |
| `mapConcurrent(c)` | In-flight tasks and waiting results; concurrent tasks bounded by `c`. | When results can be emitted in encounter order. | Can process continuously; downstream short-circuiting requests best-effort cancellation of running tasks. |

This describes logical state and observable behavior, not guarantees on byte counts or internal allocation layouts. Specifically, `windowFixed` and `windowSliding` carry an API note regarding contiguous and eager window allocation.

## Short-Circuiting in a Stream Pipeline

Short-circuiting is the ability to stop consuming upstream once enough results exist to satisfy the request. Several key operations:

| Operation | Stopping Condition |
|---|---|
| `limit(n)` | `n` output elements have been received. |
| `findFirst()` | The first element in encounter order is found. |
| `findAny()` | Any matching element is found. |
| `anyMatch(predicate)` | At least one element satisfies the predicate. |
| `allMatch(predicate)` | One element fails the predicate. |
| `noneMatch(predicate)` | One element satisfies the predicate. |

Having a short-circuiting operation is necessary, but not sufficient, for a pipeline over an infinite stream to terminate. A Gatherer might need to consume many elements before emitting a result, or an operation before the Gatherer might require the entire input.

For example, `sorted().limit(10)` on an infinite stream cannot emit the first ten elements because `sorted` must inspect the entire input before determining order. Similarly, `fold(...).findFirst()` cannot finish on an infinite stream because `fold` emits its result only when upstream completes.

## `limit` Placement Changes the Meaning

Placing `limit` before or after a Gatherer limits two different quantities:

```java
// At most 100 INPUT elements are seen by the Gatherer.
source.limit(100)
      .gather(Gatherers.windowFixed(10))
      .toList();

// At most 10 OUTPUT windows are retained.
source.gather(Gatherers.windowFixed(10))
      .limit(10)
      .toList();
```

With `windowFixed(10)`, the second pipeline needs at most 100 input elements to produce ten windows. For a Gatherer that can emit multiple outputs per input, the number of inputs consumed can differ; do not substitute an output limit with an input limit when the two meanings are not equivalent.

## Example: Processing the First Three Windows of an Infinite Stream

### With Fixed Windows

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindowShortCircuit {
    public static void main(String[] args) {
        AtomicLong consumed = new AtomicLong();

        List<List<Long>> firstWindows = Stream.iterate(1L, n -> n + 1)
                .peek(ignored -> consumed.incrementAndGet())
                .gather(Gatherers.windowFixed(4))
                .limit(3)
                .toList();

        System.out.println(firstWindows);
        System.out.println("Input consumed: " + consumed.get());
    }
}
```

Output:

```text
[[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]]
Input consumed: 12
```

The source stream is infinite, yet `limit(3)` caps the number of output windows. Each window needs four elements, so the pipeline only needs to consume twelve elements before stopping. `toList()` retains only three windows without accumulating the entire stream.

### With Sliding Windows

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindowShortCircuit {
    public static void main(String[] args) {
        AtomicLong consumed = new AtomicLong();

        List<List<Long>> firstWindows = Stream.iterate(1L, n -> n + 1)
                .peek(ignored -> consumed.incrementAndGet())
                .gather(Gatherers.windowSliding(4))
                .limit(3)
                .toList();

        System.out.println(firstWindows);
        System.out.println("Input consumed: " + consumed.get());
    }
}
```

Output:

```text
[[1, 2, 3, 4], [2, 3, 4, 5], [3, 4, 5, 6]]
Input consumed: 6
```

To build the first window, the Gatherer needs four elements. Each subsequent window needs only one additional element, so three windows require six input elements in total.

## Early Termination Directly Inside a Custom Gatherer

In addition to downstream short-circuiting like `limit` and `findFirst`, a custom Gatherer can decide not to accept further elements. `Gatherer.Integrator.integrate(...)` returns:

- `true`: continue accepting input elements.
- `false`: the Gatherer wants no more elements and requests stopping upstream processing.

`Gatherer.Downstream.push(value)` returns `false` when downstream no longer accepts elements. You can pass this return value directly as the integrator's result to stop once downstream is rejecting.

The following example emits only the first element reaching a threshold and then requests stopping upstream:

```java
import java.util.Optional;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class StopAtThreshold {
    static Gatherer<Long, Void, Long> stopAt(long threshold) {
        return Gatherer.ofSequential(
                (state, element, downstream) -> {
                    if (element >= threshold) {
                        downstream.push(element);
                        return false;
                    }

                    return true;
                },
                (state, downstream) -> { }
        );
    }

    public static void main(String[] args) {
        Optional<Long> first = Stream.iterate(1L, n -> n + 1)
                .gather(stopAt(100L))
                .findFirst();

        System.out.println(first.orElseThrow());
    }
}
```

The result is `100`. When the integrator encounters a value meeting the threshold, it pushes that value downstream and returns `false`; upstream does not need to generate subsequent elements.

`Gatherer.Downstream.isRejecting()` indicates whether downstream is known to be rejecting further elements. This is only best-effort information; it can be used to skip expensive work before constructing an output, but it does not replace checking the return value of `push`. When an integrator needs the ability to short-circuit, use a regular `Gatherer.Integrator`; `Gatherer.Integrator.Greedy` is defined as an integrator that consumes all input and cannot short-circuit on its own.

## Processing Results Without Accumulating Everything

If the goal is to analyze a long or infinite stream, process each result as it arrives rather than collecting everything into a collection:

```java
Stream.iterate(1L, n -> n + 1)
        .gather(Gatherers.windowSliding(60))
        .forEach(window -> {
            double average = window.stream()
                    .mapToLong(Long::longValue)
                    .average()
                    .orElse(0.0);

            // Process and discard the result immediately without collecting every window into a List.
            System.out.println(average);
        });
```

This code runs continuously on an infinite stream, so the terminal operation never returns. However, if `processAverage` does not retain all received windows or results, the Gatherer only needs to keep the current window's state along with objects currently being processed. In real applications, `processAverage` also needs appropriate queue bounds and backpressure if it sends data to a slower system.

Avoid the following patterns when the source can be very large or infinite:

```java
// Does not terminate on an infinite stream; attempts to retain all results.
List<List<Long>> allWindows = Stream.iterate(1L, n -> n + 1)
        .gather(Gatherers.windowSliding(60))
        .toList();

// Also does not terminate: fold emits a result only when upstream completes.
Optional<Long> result = Stream.iterate(1L, n -> n + 1)
        .gather(Gatherers.fold(() -> 0L, Long::sum))
        .findFirst();
```

On an infinite stream, `toList()`, `count()`, or `fold` waiting for upstream completion will never finish. A non-short-circuiting terminal operation may run forever; while that does not necessarily grow memory if results aren't retained, it never produces a final return value either.

## Impact of Parallel Streams

A Gatherer can be designed for parallel processing by supplying a valid combiner. During parallel execution, multiple intermediate states may be created for partitions and later merged. Consequently:

- Per-partition state can cause total memory to scale with the number of partitions.
- The combiner may need to hold two states simultaneously during merging.
- Downstream short-circuiting might not halt every already-started task immediately; some extra work may complete before the stop signal reaches all partitions.
- Not every Gatherer can be combined accurately. Do not add a combiner unless you have proven the result is equivalent to sequential processing.

For problems requiring exact and predictable early termination, start with a sequential stream. Switch to parallel only after benchmarking performance and verifying combiner semantics, result ordering, and memory overhead.

## Checklist for Designing Gatherers for Large Data

1. **Identify minimal state.** Keep only the data needed for the next result; prefer a ring buffer or bounded structure when the problem permits.
2. **Place limits in the right spot.** `source.limit(n)` limits input count; `.gather(...).limit(n)` limits output count.
3. **Check emission timing.** `scan` emits each prefix; `window*` needs enough elements for the first window; `fold` waits for upstream completion.
4. **Check the terminal operation.** `findFirst`, `anyMatch`, and `limit` can short-circuit; `toList`, `count`, and `forEach` do not automatically bound element counts.
5. **Avoid unbounded accumulation downstream.** An O(1)-state Gatherer cannot save a pipeline if downstream stores every result.
6. **Account for in-flight work.** With `mapConcurrent`, choose `maxConcurrency` based on resources and target service capacity.
7. **Handle cancellation.** Concurrent tasks may only cancel on a best-effort basis; avoid irreversible side effects in a mapper without handling late-completing results.
8. **Measure on realistic data.** Use Java Flight Recorder, a profiler, or benchmarks to measure allocation, heap, GC pauses, and throughput; never deduce byte counts solely from a Gatherer signature.

## Conclusion

To process large or infinite streams safely, design both the Gatherer's state and how results are consumed. `windowFixed`, `windowSliding`, and `scan` can emit data incrementally; `fold` emits only when the source ends; `mapConcurrent` caps running tasks yet still carries overhead for waiting results and in-flight tasks. Use `limit`, `findFirst`, or an integrator returning `false` when enough data has been seen, and avoid terminal operations that store all results unnecessarily.

## References

- [JEP 485 — Stream Gatherers (JDK 24)](https://openjdk.org/jeps/485)
- [Java SE 27 API — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Java SE 27 API — `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 27 API — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Java SE 27 API — `Stream.gather`, `limit` and short-circuit operations](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java 25 Core Libraries Guide — Stream Gatherers](https://docs.oracle.com/en/java/javase/25/core/stream-gatherers.html)
