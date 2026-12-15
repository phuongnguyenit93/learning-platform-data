# Built-in Gatherers in the Stream API

`Gatherer` extends the Stream API by allowing an intermediate step to transform an input stream into an output stream. A gatherer can maintain state across elements, emit zero or more results per element, group multiple elements into a single result, or perform an action when the input stream finishes. Java provides five commonly used built-in gatherers in the `java.util.stream.Gatherers` class.

Historically, Stream Gatherers were in their second preview in Java 23 (JEP 473) and finalized in Java 24 (JEP 485). Therefore, when developing on Java 24 or later, use the stable `Gatherer`, `Gatherers`, and `Stream.gather()` APIs; there is no need to enable `--enable-preview`. The status note in the metadata describes the Java 23 phase, while the examples below use the stabilized API.

## Recognizing the Three Components

- `Gatherer<T, A, R>` describes the transformation: `T` is the input element type, `A` is the internal state type (which can be hidden with `?`), and `R` is the output element type.
- `Gatherers` is a utility class containing the built-in implementations.
- `Stream.gather(Gatherer)` applies a gatherer as an intermediate operation in a pipeline. The result is still a `Stream`, so it can be chained with `map`, `filter`, `toList`, or other operations.

Minimal example:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> batches = Stream.of(10, 20, 30, 40, 50, 60, 70)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[10, 20, 30], [40, 50, 60], [70]]
```

## The Five Built-in Gatherers

### `windowFixed(int windowSize)` — Split into Fixed-Size Groups

This gatherer groups elements in encounter order into chunks of at most `windowSize` elements. The final group is still emitted even if it does not reach full size; an empty stream produces no groups.

```java
List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[1, 2, 3], [4, 5, 6], [7, 8]]
```

Suitable when you need to split data into batches for batch writes, send each group to a downstream processing step, or paginate a list. `windowSize` must be greater than 0; otherwise, the method throws `IllegalArgumentException`.

### `windowSliding(int windowSize)` — Create a Sliding Window

Each subsequent window retains the elements of the previous window, drops the oldest element, and appends the next element. Thus, the windows share overlapping elements.

```java
List<List<Integer>> windows = Stream.of(10, 20, 30, 40, 50)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [[10, 20, 30], [20, 30, 40], [30, 40, 50]]
```

This is a suitable choice for computing moving averages, analyzing sequences of events over consecutive intervals, or detecting trends in ordered data. If the stream is empty, no windows are produced; if there are fewer elements than `windowSize`, the gatherer produces a single window containing all available elements. `windowSize` must also be greater than 0.

### `fold(Supplier<R> initial, BiFunction<? super R, ? super T, ? extends R> folder)` — Fold the Entire Stream into One Result

`fold` maintains an accumulated value and updates it for each element in encounter order. When processing finishes, the gatherer emits a single result. If the input stream is empty, the initial value is used as the result.

```java
String path = Stream.of("orders", "2026", "11")
        .gather(Gatherers.fold(
                () -> "",
                (result, part) -> result.isEmpty()
                        ? part
                        : result + "/" + part))
        .findFirst()
        .orElse("");

// orders/2026/11
```

`fold` is useful when the folding operation depends on order or when a suitable `combiner` function cannot be defined. Because this is a sequential ordered fold, you should not choose it expecting automatic benefits from parallel processing. For simple, associative aggregations that only need the final result, `Stream.reduce` or `collect` usually expresses the intent more clearly.

### `scan(Supplier<R> initial, BiFunction<? super R, ? super T, ? extends R> scanner)` — Emit Accumulated Values Step by Step

`scan` also maintains an accumulated value, but differs from `fold` in that it emits a result after each input element. The initial value serves as the starting point for computation and is not emitted separately.

```java
List<Integer> runningTotals = Stream.of(120, 80, -30, 50)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

// [120, 200, 170, 220]
```

You can use `scan` to compute running totals, balances after each transaction, cumulative counts, or state evolving across events. If you also need the initial value in the output, explicitly prepend it to the pipeline; `scan` only emits results after processing each element.

### `mapConcurrent(int maxConcurrency, Function<? super T, ? extends R> mapper)` — Bounded Concurrent Mapping

`mapConcurrent` invokes the mapping function for multiple elements concurrently, up to `maxConcurrency` tasks in flight. The API uses virtual threads and preserves the stream's encounter order in the output results, even when tasks complete in a different order.

```java
// Assume profileService.load(userId) performs synchronous I/O
// and returns a Profile object.
List<Profile> profiles = userIds.stream()
        .gather(Gatherers.mapConcurrent(
                8,
                userId -> profileService.load(userId)))
        .toList();
```

This gatherer is appropriate when each element requires an independent I/O-bound waiting operation, such as calling a remote service or querying data, and the application needs to bound the number of concurrent tasks. `maxConcurrency` must be greater than 0. This is a limit on concurrent in-flight tasks, not a requests-per-second rate limit; if the target system enforces a time-based quota, a separate rate-limiting mechanism is still required. When downstream no longer needs additional results, cancellation of in-progress tasks is performed on a best-effort basis. If the mapper throws an error when a result needs to be passed downstream, the error is rethrown as a `RuntimeException` and remaining tasks are cancelled.

## Choosing a Gatherer by Goal

| Need | Suitable Gatherer | Output Characteristics |
| --- | --- | --- |
| Split data into non-overlapping batches | `windowFixed(n)` | Each group has at most `n` elements; the last group may be shorter |
| Analyze consecutive segments with overlapping elements | `windowSliding(n)` | Each window shifts by one element |
| Compute a single final aggregated result in order | `fold(initial, folder)` | A single result element |
| Track the accumulated value after each element | `scan(initial, scanner)` | One result per input element |
| Map multiple elements with bounded concurrent tasks | `mapConcurrent(limit, mapper)` | One result per element, preserving stream order |

There is no need to use a gatherer for simple transformations that already have dedicated operations such as `map`, `filter`, `flatMap`, or `limit`. Built-in operations usually express intent more directly.

## Composing Gatherers and Usage Notes

You can chain multiple steps by calling `gather` sequentially or compose two gatherers using `andThen`. The two approaches below are equivalent in terms of pipeline composition:

```java
stream.gather(first).gather(second);
stream.gather(first.andThen(second));
```

Several points to check before using them in production:

- The lists emitted by `windowFixed` and `windowSliding` are unmodifiable lists. If you need to modify a window, make a copy, for example `new java.util.ArrayList<>(window)`.
- The API documentation notes that windows may be allocated contiguously and eagerly for performance reasons. An excessively large window size can consume significant memory during pipeline evaluation.
- `windowFixed`, `windowSliding`, and `mapConcurrent` all require a size or limit parameter greater than 0; validate configuration values before building the pipeline if they come from external sources.
- The initializer `Supplier` should create a fresh initial value for each pipeline evaluation. Avoid returning the same shared mutable object across runs.
- `mapConcurrent` preserves result order according to input order. If you only care about completion time and do not need that order, consider a different concurrency design suited to your requirements rather than assuming the gatherer will emit results in completion order.
- Do not assume that calling `parallel()` will make every gatherer run in parallel. Parallelism depends on how the gatherer is implemented and its state combiner function; `mapConcurrent` specifically already provides bounded concurrency for its mapper.

## References

- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html): signatures, behavior, and constraints of the five built-in gatherers.
- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html): the state, integration, combination, and finishing model of a gatherer.
- [Stream Gatherers — Java SE 25 Developer's Guide](https://docs.oracle.com/en/java/javase/25/core/stream-gatherers.html): examples of using built-in gatherers and pipeline composition.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): finalization status of the feature in Java 24.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473): second preview phase in Java 23.
