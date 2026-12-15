# Hands-on Guide to the Official Gatherer API in Java 24 and Later

Stream Gatherers extend the Stream API with intermediate transformations that can maintain state, group multiple elements into chunks, emit accumulated results, or execute mapping functions concurrently. Instead of leaving the pipeline to write custom loops for these problems, we can place a `Gatherer` in the middle of the pipeline using `Stream.gather(...)`, and then continue with `filter`, `map`, `toList`, or other Stream operations.

The hands-on scope of this guide covers the five built-in JDK Gatherers: `windowFixed`, `windowSliding`, `fold`, `scan`, and `mapConcurrent`. This is an official API as of Java 24 under JEP 485. Java 22 (JEP 461) and Java 23 (JEP 473) were only preview stages before the feature was finalized; source code targeting JDK 24 or later does not require `--enable-preview`.

## 1. Setting Up the Environment and Invoking Gatherers

The primary types reside in the `java.util.stream` package:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;
```

`Gatherers` is a utility class containing built-in factory methods. `Gatherer<T, A, R>` describes a transformation that accepts elements of type `T`, may use an internal state of type `A`, and emits elements of type `R`. The state type is often hidden in the return type with `?`, because consumers only need to select the appropriate Gatherer and place it in the pipeline.

`gather` is declared on `Stream<T>`. If the data is in an `IntStream`, `LongStream`, or `DoubleStream`, convert it to an object stream using `boxed()` before using a Gatherer, then convert back to a primitive type if a downstream step requires it:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

List<List<Integer>> windows = IntStream.rangeClosed(1, 8)
        .boxed()
        .gather(Gatherers.windowFixed(3))
        .toList();
```

Basic syntax:

```java
Stream<R> result = source.gather(Gatherers.windowFixed(3));
```

`gather` is a stateful intermediate operation. It returns a new `Stream`; data processing only begins when the pipeline has a terminal operation such as `toList`, `count`, `findFirst`, or `forEach`. Therefore, a Gatherer can be chained with other Stream operations:

```java
List<Integer> batchSizes = Stream.of(10, 20, 30, 40, 50)
        .gather(Gatherers.windowFixed(2))
        .map(List::size)
        .toList();
// [2, 2, 1]
```

## 2. Quick Overview of the Five Built-in Gatherers

| Gatherer | Transformation Shape | When to Use |
| --- | --- | --- |
| `windowFixed(n)` | Multiple elements into consecutive groups, at most `n` elements each | Split data into fixed-size batches for processing or batch sending |
| `windowSliding(n)` | Multiple elements into overlapping windows | Compute moving averages, check trends over consecutive intervals |
| `fold(initial, folder)` | Multiple elements into one final result | Perform ordered aggregation or produce a single result of a different type than the input |
| `scan(initial, scanner)` | Each element produces an accumulated value | Track balances, running totals, or state after each event |
| `mapConcurrent(maxConcurrency, mapper)` | Map each element with a bounded number of concurrent tasks | Call services or perform I/O-waiting work per element |

Both `windowFixed` and `windowSliding` accept a window size greater than 0. `fold` and `scan` take a `Supplier` that creates the initial value and a `BiFunction` that updates the result. `mapConcurrent` takes a concurrency limit and a mapping function.

## 3. Splitting Data into Batches with `windowFixed`

`windowFixed(n)` groups elements in encounter order into chunks of at most `n` elements. When the number of elements is not divisible by `n`, the final window is still emitted with the remaining elements. An empty stream produces no windows.

For example, a system receives temperature readings and wants to process them in batches of three records:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Integer> temperatures = List.of(18, 20, 19, 22, 24, 23, 25, 21);

List<List<Integer>> batches = temperatures.stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(batches);
// [[18, 20, 19], [22, 24, 23], [25, 21]]
```

You can continue processing each batch without writing a manual grouping loop:

```java
List<Double> batchAverages = temperatures.stream()
        .gather(Gatherers.windowFixed(3))
        .map(batch -> batch.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElseThrow())
        .toList();

System.out.println(batchAverages);
// [19.0, 23.0, 23.0]
```

In this example, the last window has two elements, so its average is `(25 + 21) / 2 = 23.0`. If business logic only accepts full batches of three elements, you can filter out the final window after grouping:

```java
List<List<Integer>> completeBatches = temperatures.stream()
        .gather(Gatherers.windowFixed(3))
        .filter(batch -> batch.size() == 3)
        .toList();
```

Each emitted window is an unmodifiable `List`. If you need to edit the contents of a window, create a copy such as `new ArrayList<>(batch)`. The JDK does not guarantee a specific implementation type or serializability for these lists. Large window sizes can also require significant memory because the implementation is permitted to allocate window storage eagerly.

## 4. Computing over Overlapping Windows with `windowSliding`

`windowSliding(n)` creates windows of size `n`; when advancing to the next window, the Gatherer drops the oldest element and adds the next element. This is a sliding window pattern commonly used for moving averages, price fluctuations, or trend checks across consecutive samples.

```java
List<Integer> temperatures = List.of(18, 20, 19, 22, 24, 23, 25, 21);

List<List<Integer>> windows = temperatures.stream()
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
// [[18, 20, 19], [20, 19, 22], [19, 22, 24],
//  [22, 24, 23], [24, 23, 25], [23, 25, 21]]
```

To compute the moving average of the three most recent readings:

```java
List<Double> movingAverages = temperatures.stream()
        .gather(Gatherers.windowSliding(3))
        .map(window -> window.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElseThrow())
        .toList();

System.out.println(movingAverages);
// [19.0, 20.333333333333332, 21.666666666666668,
//  23.0, 24.0, 23.0]
```

Be sure to distinguish the rules of sliding windows from fixed windows:

- If the stream is empty, there are no windows.
- If the entire stream has fewer elements than the window size, `windowSliding` emits exactly one window containing all of those elements.
- If the stream has at least `n` elements, only full windows of `n` elements are emitted; trailing elements do not produce shorter windows.

For example, `Stream.of(1, 2).gather(Gatherers.windowSliding(3))` produces `[[1, 2]]`, whereas `Stream.of(1, 2, 3, 4).gather(Gatherers.windowSliding(3))` produces `[[1, 2, 3], [2, 3, 4]]`. This rule differs from `windowFixed`, which always emits a final partial window.

## 5. Producing a Single Final Result with `fold`

`fold(initial, folder)` receives elements one by one, updates an aggregate value, and emits only one final result. The initial value is created by a `Supplier`; the `folder` function takes the current result and the next element and returns the new result.

Example of summing transaction amounts:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Long> amounts = List.of(120L, 80L, -30L, 50L);

long netAmount = amounts.stream()
        .gather(Gatherers.fold(() -> 0L, Long::sum))
        .findFirst()
        .orElse(0L);

System.out.println(netAmount); // 220
```

Because `fold` emits a single result, `findFirst()` is one way to retrieve that value. You can use `toList()` if you want to keep the result as a single-element list. If the input is empty, the initial value acts as the result of the fold.

`fold` can also change the data type from input to output. For example, converting a stream of numbers into a string:

```java
String csv = List.of(12, 25, 31).stream()
        .gather(Gatherers.fold(
                () -> "",
                (text, value) -> text.isEmpty()
                        ? Integer.toString(value)
                        : text + "," + value))
        .findFirst()
        .orElse("");

System.out.println(csv); // 12,25,31
```

`fold` is appropriate when the final result depends on processing order or when there is no safe way to combine two partial results. If you only need an associative reduction, such as summing integers with addition, `reduce` or `collect` can express the intent more directly. The advantage of `fold` is that it remains an intermediate step: after folding, the pipeline can continue with `map`, `filter`, or another Gatherer.

## 6. Emitting Every Accumulated Value with `scan`

`scan(initial, scanner)` also updates an accumulated value, but differs from `fold` in that it emits a result after each input element. The initial value is only used to start the computation; it is not emitted on its own as the first element.

Example of tracking the account balance after each transaction:

```java
List<Long> changes = List.of(120L, 80L, -30L, 50L);

List<Long> balances = changes.stream()
        .gather(Gatherers.scan(() -> 1_000L, Long::sum))
        .toList();

System.out.println(balances);
// [1120, 1200, 1170, 1220]
```

With an initial value of `1000`, the Gatherer adds the first transaction and emits `1120`, then continues emitting `1200`, `1170`, and `1220`. If you also need to display the opening balance, you can prepend it to the result stream using `Stream.concat`:

```java
import java.util.stream.Stream;

List<Long> balancesIncludingOpening = Stream.concat(
        Stream.of(1_000L),
        changes.stream().gather(Gatherers.scan(() -> 1_000L, Long::sum)))
        .toList();

System.out.println(balancesIncludingOpening);
// [1000, 1120, 1200, 1170, 1220]
```

`scan` is suitable for balance charts, running totals, in-flight counts, or any pipeline that requires the state after each event. If you only need the final total, use `fold` to avoid creating unnecessary intermediate values.

## 7. Bounded Concurrent Mapping with `mapConcurrent`

`mapConcurrent(maxConcurrency, mapper)` runs the mapping function for elements using virtual threads, with the maximum number of concurrent tasks specified by `maxConcurrency`. Results are still emitted in the stream's encounter order, even when tasks finish in a different order.

The example below simulates profile lookups with I/O latency:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Integer> customerIds = List.of(101, 102, 103, 104, 105);

List<String> profiles = customerIds.stream()
        .gather(Gatherers.mapConcurrent(3, BuiltInGatherersPractice::loadProfile))
        .toList();

System.out.println(profiles);
// [profile-101, profile-102, profile-103, profile-104, profile-105]
```

The mapping method is declared in the class containing the pipeline:

```java
private static String loadProfile(int id) {
    try {
        Thread.sleep(100); // Simulate I/O wait operation
        return "profile-" + id;
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Profile lookup interrupted", ex);
    }
}
```

In this example, at most three lookups run concurrently. A later lookup task may finish before an earlier one, but the output list preserves the original ID order. `Thread.sleep` only simulates latency; in a real application, `loadProfile` could invoke a synchronous HTTP client, read from a service, or perform a blocking I/O operation.

When applying this:

1. Choose `maxConcurrency` based on connection limits, target service quotas, memory, and system capacity. The value must be greater than 0.
2. Prefer I/O-bound tasks. Virtual threads help organize many concurrent waiting operations; they do not make a CPU-heavy calculation run faster by adding CPU cores.
3. Do not use shared mutable variables inside `mapper` if multiple calls can access them concurrently. Each mapping invocation should be independent or use appropriate synchronization.
4. Handle exceptions in the mapper according to your application's contract. If a mapper completes abnormally when a result needs to be emitted, `mapConcurrent` rethrows the error as a `RuntimeException` and cancels the remaining tasks.
5. Cancellation of running tasks is best-effort. When downstream stops consuming data early, the Gatherer attempts to cancel in-flight tasks; do not assume every external I/O call stops immediately.

`mapConcurrent` is not synonymous with `parallelStream()`. It is a Gatherer that explicitly executes the mapper concurrently on virtual threads while bounding the number of in-flight tasks. It is useful for I/O-waiting tasks that can run independently; for CPU-bound computation, measure performance and choose an appropriate parallel processing model.

## 8. Composing Gatherers with `andThen`

`Gatherer.andThen(...)` connects the output of the first Gatherer to the input of the second Gatherer. The result is a new Gatherer that can be placed in a pipeline as a single step.

For example, computing a running balance across transactions and then joining the balances into a report string:

```java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ComposeGatherersDemo {
    public static void main(String[] args) {
        Gatherer<Long, ?, Long> runningBalance =
                Gatherers.scan(() -> 0L, Long::sum);

        Gatherer<Long, ?, String> joinBalances =
                Gatherers.fold(
                        () -> "",
                        (text, balance) -> text.isEmpty()
                                ? Long.toString(balance)
                                : text + ", " + balance);

        String timeline = Stream.of(120L, 80L, -30L, 50L)
                .gather(runningBalance.andThen(joinBalances))
                .findFirst()
                .orElse("");

        System.out.println(timeline); // 120, 200, 170, 220
    }
}
```

You can write this as two separate steps using `.gather(runningBalance).gather(joinBalances)`. Both representations have the same meaning in terms of chaining transformations; use `andThen` when you want to encapsulate a sequence of Gatherers into a single reusable transformation.

## 9. Comprehensive Practice Exercise

Create a file named `BuiltInGatherersPractice.java` with the following content. The program demonstrates all five built-in Gatherers using a consistent dataset:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class BuiltInGatherersPractice {
    public static void main(String[] args) {
        List<Integer> temperatures = List.of(18, 20, 19, 22, 24, 23, 25, 21);

        var fixedWindows = temperatures.stream()
                .gather(Gatherers.windowFixed(3))
                .toList();
        System.out.println("Fixed windows: " + fixedWindows);

        var movingAverages = temperatures.stream()
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();
        System.out.println("Moving averages: " + movingAverages);

        List<Long> changes = List.of(120L, 80L, -30L, 50L);

        var balances = changes.stream()
                .gather(Gatherers.scan(() -> 1_000L, Long::sum))
                .toList();
        System.out.println("Balances: " + balances);

        long totalChange = changes.stream()
                .gather(Gatherers.fold(() -> 0L, Long::sum))
                .findFirst()
                .orElse(0L);
        System.out.println("Total change: " + totalChange);

        List<Integer> customerIds = List.of(101, 102, 103, 104, 105);
        var profiles = customerIds.stream()
                .gather(Gatherers.mapConcurrent(
                        3, BuiltInGatherersPractice::loadProfile))
                .toList();
        System.out.println("Profiles: " + profiles);
    }

    private static String loadProfile(int id) {
        try {
            Thread.sleep(100);
            return "profile-" + id;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Lookup interrupted", ex);
        }
    }
}
```

Compile and run using JDK 24 or later:

```bash
javac BuiltInGatherersPractice.java
java BuiltInGatherersPractice
```

No extra dependencies or preview flags are needed. Expected output:

```text
Fixed windows: [[18, 20, 19], [22, 24, 23], [25, 21]]
Moving averages: [19.0, 20.333333333333332, 21.666666666666668, 23.0, 24.0, 23.0]
Balances: [1120, 1200, 1170, 1220]
Total change: 220
Profiles: [profile-101, profile-102, profile-103, profile-104, profile-105]
```

To test your understanding, try changing the window size, removing trailing elements, changing the opening balance, adjusting `maxConcurrency`, and creating a mapper that can throw an exception. Observe how each Gatherer changes the output count and how `mapConcurrent` preserves result order.

## 10. Choosing a Gatherer or a Standard Stream/Collector Operation?

A Gatherer is an intermediate operation: it transforms one stream into another, can maintain state, and emits zero, one, or more elements for each input element. A `Collector` is used at the end of a pipeline via `collect(...)` to produce a final result such as a `List`, a `Map`, or an aggregated value.

| Need | Recommended Choice |
| --- | --- |
| Filtering, one-to-one mapping, sorting, or standard deduplication | Stream operations such as `filter`, `map`, `sorted`, `distinct` |
| Grouping data into batches or sliding windows within a pipeline | `windowFixed` or `windowSliding` |
| Emitting accumulated state after each element | `scan` |
| Producing a single aggregated value and continuing the pipeline | `fold` |
| Running an I/O-blocking mapper concurrently with an explicit limit | `mapConcurrent` |
| Terminating the pipeline with a `Map`, `List`, grouping, or reduction | `collect(Collector)` |

There is no need to use a Gatherer just to replace an existing Stream operation. Choose a Gatherer when an intermediate step needs to group multiple elements, remember state across elements, emit accumulated results, or perform bounded concurrent mapping. Choose a Collector when the goal is to collect all results at the end of the pipeline.

## 11. Notes on Ordering, State, and Parallel Processing

- **The pipeline remains lazy:** A Gatherer only processes elements when a terminal operation is invoked. Avoid putting critical side effects inside lambdas and assuming they will always run if the pipeline does not consume data.
- **Encounter order is respected:** Both window Gatherers operate according to the source's element order. `mapConcurrent` still emits results in encounter order even if the mapper finishes out of order.
- **Do not mutate windows directly:** The lists emitted by `windowFixed` and `windowSliding` are unmodifiable. Copy them before modifying.
- **Choose reasonable sizes:** Large windows can consume substantial memory. For large datasets, evaluate window sizes and how the pipeline consumes results.
- **Distinguish concurrency from parallel streams:** `mapConcurrent` has its own mechanism for running the mapper concurrently. For custom Gatherers, calling `.parallel()` does not automatically guarantee parallel execution; the Gatherer must have an appropriate combiner to merge partial states.
- **Do not share mutable state arbitrarily:** `mapConcurrent` may invoke the mapper concurrently. Shared mutable variables, non-thread-safe connections, or objects reused across multiple calls must follow a clear thread-safety policy.
- **Error handling and cancellation:** A failing mapper can fail the pipeline. Cancelling running tasks when downstream no longer needs more data is only best-effort; external resources still need proper timeouts and closing mechanisms.

## 12. Version History and References

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | First preview |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Second preview |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | Official feature, no preview flag required |
| Java 25–27 | Java SE API | Stable API, included in `java.base` |

Official documentation for checking API signatures and behavior:

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — goals and finalization decisions for the feature in Java 24.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — signatures, results, preconditions, and behavior of the five built-in Gatherers.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — the `Gatherer<T, A, R>` model, state, integrator, combiner, finisher, and composition.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — the `gather(Gatherer)` method and its position in a Stream pipeline.
- [The Gatherer API — Dev.java](https://dev.java/learn/api/streams/gatherers/) — conceptual guide and practical examples.

When starting a new project, set the baseline to JDK 24 or later if you want to use Gatherers without preview dependencies. On JDK 22 or 23, the API only had its respective preview status; preview examples are not a configuration to carry forward for modern applications. If the project already uses JDK 24+, the five built-in Gatherers can be applied as standard intermediate operations of the Stream API.
