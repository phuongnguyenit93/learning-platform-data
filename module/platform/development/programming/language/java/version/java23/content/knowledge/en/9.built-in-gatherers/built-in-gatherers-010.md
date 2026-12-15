# Comparing Gatherer with `map`, `flatMap`, and `Collector`

`map`, `flatMap`, `Gatherer`, and `Collector` all participate in Stream data processing, but solve different problems. `map()` transforms each element into a new element; `flatMap()` turns each element into a sub-Stream and flattens those Streams; `Gatherer` allows building a more general intermediate operation that can maintain state, buffer data, emit multiple results, or run a finishing step; `Collector` aggregates all data into a single final result at the terminal operation.

The key to choosing is determining whether you need to transform a data stream to continue the pipeline, or aggregate the stream into one result. For simple transformations, built-in Stream operations are usually clearest. When you need a stateful intermediate operation or complex emission logic, `Gatherer` is the right choice. When you need a final aggregated result such as a `List`, `Map`, sum, or summary statistics, use `collect()` with a `Collector`.

## Status and Versions

Stream Gatherers went through two previews before being finalized:

| Java Version | JEP | Status |
|---|---|---|
| Java 22 | JEP 461 — Stream Gatherers | First preview |
| Java 23 | JEP 473 — Stream Gatherers | Second preview |
| Java 24 | JEP 485 — Stream Gatherers | Official, no longer preview |
| Java 25, 26, and 27 | — | Stable API inherited from Java 24 |

`Gatherer`, `Gatherers`, and `Stream.gather()` belong to `java.base`, package `java.util.stream`; the API has been available since Java 24. Code using them on JDK 24 or later does not require `--enable-preview`. Java 23 only had the preview version, so current examples in this article use the stabilized API from Java 24.

## Quick Overview of Differences

| Criterion | `map()` | `flatMap()` | `Gatherer` | `Collector` |
|---|---|---|---|---|
| Role | Intermediate operation | Intermediate operation | Intermediate operation | Used with terminal `collect()` |
| Input per step | One element `T` | One element `T` | One element `T` plus state if needed | One element `T` plus accumulator |
| Output | One element `R` per input element | Zero or more elements `R` after flattening | Zero, one, or more elements `R` via downstream | One final result of type `R` |
| State across elements | No state managed by the operation | No state managed by the operation | May have state `A` | Has accumulator `A` |
| Buffering data | Not the purpose of `map` | Not the purpose of `flatMap` | Can buffer to emit results later | Accumulates data into a container |
| End of processing | Continues downstream per element | Continues downstream per sub-element | Can run `finisher` to emit remaining data | Runs `finisher` to return the final result |
| Common use cases | One-to-one conversion | One-to-many expansion | Stateful intermediate logic, windows, scan, buffering, custom transformations | Grouping, building collections, statistics, reduction |

`Gatherer` is not a mandatory replacement for `map()` and `flatMap()`. It is a more general abstraction for intermediate operations. `Collector` has a function structure similar to Gatherer at the naming level, but its position in the pipeline and output semantics are completely different.

## `map()`: One Element In, One Element Out

`map()` applies a `Function<T, R>` to each element. The number of elements in the Stream is essentially preserved; only the element type or value changes.

```java
import java.util.List;

record Product(String name, int price) { }

List<Product> products = List.of(
        new Product("Keyboard", 50),
        new Product("Mouse", 20),
        new Product("Monitor", 200)
);

List<String> names = products.stream()
        .map(Product::name)
        .toList();
```

Output:

```text
[Keyboard, Mouse, Monitor]
```

Each `Product` is converted into a `String`. There is no need to manage state manually or write a custom Gatherer for such a one-to-one operation.

One point to remember: if the mapper returns `null`, the Stream can still contain `null` as an element. `map()` does not automatically filter out null values. If you need to drop elements, combine with `filter(Objects::nonNull)` or express the transformation rule explicitly.

## `flatMap()`: One Element In, Many Elements After Flattening

`flatMap()` uses a function that turns each input element into a sub-Stream. The elements of each sub-Stream are concatenated into the resulting Stream in encounter order when the Stream is ordered.

```java
import java.util.List;

record LineItem(String sku, int quantity) { }
record Order(String id, List<LineItem> items) { }

List<Order> orders = List.of(
        new Order("O-100", List.of(
                new LineItem("A", 2),
                new LineItem("B", 1)
        )),
        new Order("O-101", List.of(
                new LineItem("C", 4)
        ))
);

List<LineItem> allItems = orders.stream()
        .flatMap(order -> order.items().stream())
        .toList();
```

The result is a flat Stream of three `LineItem` instances, no longer grouped by `Order`.

`flatMap()` fits when each element can expand into a collection of sub-elements, such as orders into line items, text lines into words, directories into files, or an object into a list of results. The sub-Stream returned by the mapper is closed after its elements are placed into the resulting Stream; if the mapper returns `null`, it is treated as an empty Stream.

If you need to emit a small number of elements by calling a `Consumer` multiple times, `mapMulti()` is also an option available since Java 16. It avoids creating a sub-Stream for each element like `flatMap()`. When logic requires state, buffering, or emitting data at the end of the stream, `mapMulti()` still cannot replace a Gatherer.

## `Gatherer`: A General Intermediate Operation

`Gatherer<T, A, R>` describes a transformation from an input Stream of type `T` to an output Stream of type `R`, with intermediate state of type `A` if needed. A Gatherer can:

- Maintain no state or maintain state across multiple elements.
- Emit zero, one, or multiple output elements for a single input element.
- Buffer input elements before emitting results.
- Emit additional results when upstream finishes.
- Signal downstream that no more elements are needed to stop consuming input.
- Support sequential or parallel processing if equipped with a valid combiner.

Examples of suitable problems include grouping elements into fixed or sliding windows, prefix accumulation, deduplicating consecutive elements, bounding concurrent tasks, or building a custom intermediate operation based on specific business rules.

### Four Components of a Gatherer

A Gatherer can be described by four functions:

| Component | Responsibility |
|---|---|
| `initializer()` | Creates new state for an execution or partition |
| `integrator()` | Receives state and an input element; updates state and pushes zero, one, or more elements to `Downstream` |
| `combiner()` | Merges two states when the Gatherer supports parallel execution |
| `finisher()` | Performs a final action when upstream ends, optionally emitting remaining buffered data downstream |

Inside the integrator, `downstream.push(value)` sends an element to the next step and returns `false` if downstream no longer wants to receive more data. The integrator also returns a Boolean: `false` means the Gatherer does not need to receive any more input elements. This allows a Gatherer to short-circuit early.

Not every Gatherer needs all four functions because factory methods provide defaults for certain roles. `Gatherer.of(...)` with initializer, integrator, combiner, and finisher allows defining a parallelizable Gatherer; `Gatherer.ofSequential(...)` creates a sequential-only Gatherer. Only provide a combiner when partition states can be combined while preserving output semantics.

### Example: Removing Consecutive Duplicate Values

Suppose a source emits status events like `OPEN, OPEN, ACTIVE, ACTIVE, CLOSED`. We only want to emit a status when it changes. This is a stateful transformation: it must remember the previous element.

```java
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ConsecutiveDistinctDemo {
    static <T> Gatherer<T, ?, T> distinctConsecutive() {
        class State {
            boolean hasPrevious;
            T previous;
        }

        return Gatherer.<T, State, T>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    boolean changed = !state.hasPrevious
                            || !Objects.equals(state.previous, element);

                    state.hasPrevious = true;
                    state.previous = element;

                    return !changed || downstream.push(element);
                }
        );
    }

    public static void main(String[] args) {
        var result = Stream.of(
                        "OPEN", "OPEN", "ACTIVE", "ACTIVE", "CLOSED")
                .gather(distinctConsecutive())
                .toList();

        System.out.println(result);
    }
}
```

Output:

```text
[OPEN, ACTIVE, CLOSED]
```

`State` stores the previous element and a flag indicating whether any element has been received yet. When a new element equals the previous one, the integrator does not call `downstream.push()` and returns `true` to keep reading upstream. When the element changes, it emits the new element. The example uses `ofSequential()` because comparing adjacent elements depends on order and lacks a valid combiner to arbitrarily merge two independent partitions.

### Built-in Gatherers

Java provides several common built-in Gatherers via `Gatherers`:

| Built-in Gatherer | Purpose | Example |
|---|---|---|
| `Gatherers.windowFixed(n)` | Group elements into fixed-size chunks; the final group may have fewer than `n` | Batch processing every 100 records |
| `Gatherers.windowSliding(n)` | Create sliding windows; each new window drops the oldest element and adds the next | Computing metrics over the last 5 events |
| `Gatherers.scan(initial, scanner)` | Emit accumulated state after each element | Running total, account balance |
| `Gatherers.fold(initial, folder)` | Accumulate and emit the final result upon completion | Joining or aggregating the entire stream into one result |
| `Gatherers.mapConcurrent(limit, mapper)` | Execute mapper concurrently using virtual threads with a task limit and preserved encounter order | Calling remote services with bounded concurrency |

Example of creating batches:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
        .gather(Gatherers.windowFixed(3))
        .toList();
```

Output:

```text
[[1, 2, 3], [4, 5, 6], [7]]
```

To create three-element sliding windows:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowSliding(3))
        .toList();
```

Output:

```text
[[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

The window lists emitted by built-in window Gatherers are unmodifiable. Check the API documentation for window size limits and memory costs if using large windows.

## `Collector`: Aggregating the Entire Stream into a Final Result

`Collector<T, A, R>` is used with `Stream.collect()` to perform mutable reduction. `T` is the input element type, `A` is the mutable accumulation container type, and `R` is the final result type. Unlike a Gatherer, a Collector does not create a new Stream for chaining more intermediate operations; it returns the final result once the terminal operation finishes.

A Collector consists of four components:

| Component | Responsibility |
|---|---|
| `supplier()` | Creates a new accumulation container |
| `accumulator()` | Incorporates an input element into the container |
| `combiner()` | Merges two accumulation containers during parallel reduction |
| `finisher()` | Transforms the intermediate container into the final result |

Example of total sales by product category:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String category, int amount) { }

List<Sale> sales = List.of(
        new Sale("Book", 100),
        new Sale("Food", 50),
        new Sale("Book", 80)
);

Map<String, Integer> totalsByCategory = sales.stream()
        .collect(Collectors.groupingBy(
                Sale::category,
                Collectors.summingInt(Sale::amount)
        ));
```

Output:

```text
{Book=180, Food=50}
```

`collect()` consumes the Stream and returns a `Map`. Afterward, you cannot chain `map()` or `gather()` onto that already-consumed Stream; if you need to process the result further, use the returned `Map` or build a new pipeline from appropriate data.

### Why Does `Collector` Have a Combiner?

With a parallel stream, the framework can split data into partitions. Each partition gets its own container; the accumulator processes elements within the partition, and then the combiner merges the sub-containers. For sequential and parallel results to be equivalent, the reduction must satisfy identity and associativity constraints. Not every order-dependent computation can be written as a valid parallel Collector.

Collector is suitable for grouping, creating collections, computing sum/min/max/average, joining strings, or producing summaries. Use a Collector when the question is: *After processing the entire Stream, what single aggregated result do I need to return?*

## Where Are `Gatherer` and `Collector` Similar, and Where Do They Differ?

Both can maintain state and share the concepts of combiner/finisher, yet they serve two different positions:

| Aspect | `Gatherer` | `Collector` |
|---|---|---|
| Position | Intermediate operation via `Stream.gather()` | Terminal operation via `Stream.collect()` |
| Primary result | A new Stream consisting of `R` elements | A single final result of type `R` |
| State | Can update state during processing and emit results step by step | Accumulates into a container and returns the final result |
| Emitting results | Integrator can emit multiple times via downstream; finisher can also emit | Finisher returns a single reduction result |
| Buffering | Can buffer part of the data before emitting | Container holds data/summary for the reduction |
| Early termination | Integrator can signal no more input needed; downstream can also short-circuit | Typically consumes all source data needed for reduction; short-circuiting is not the purpose of Collector |
| Parallel | Can run in parallel if the Gatherer has a valid combiner; `ofSequential()` does not | Supports parallel reduction if functions satisfy identity/associativity and appropriate characteristics |

A helpful mnemonic: `Gatherer` transforms the *flow* of data; `Collector` collects data to produce a *final result*. A Gatherer can be placed between `filter()` and `map()` and continue the pipeline. A Collector terminates the current pipeline.

## Can `map()` or `flatMap()` Be Written with a Gatherer?

Yes. The `Gatherer` Javadoc illustrates a Gatherer equivalent to `map()` by applying a mapper and pushing exactly one result downstream:

```java
import java.util.stream.Gatherer;

static <T, R> Gatherer<T, ?, R> mapWithGatherer(
        java.util.function.Function<? super T, ? extends R> mapper) {
    return Gatherer.of(
            (unused, element, downstream) ->
                    downstream.push(mapper.apply(element))
    );
}
```

This example shows that Gatherer is general enough to describe a one-to-one operation. However, in ordinary applications call `stream.map(mapper)`: the API is more concise and expresses intent directly. Likewise, if you only need to turn each element into a sub-Stream and flatten it, `flatMap()` already expresses that intent clearly.

Write a custom Gatherer when you need state across multiple elements, buffering, final emission, controlled upstream stopping, or a complex transformation that cannot be expressed concisely using existing intermediate operations.

## How to Choose the Right Abstraction

| Question | Choice |
|---|---|
| Each element only needs to be converted to another value? | `map()` |
| Each element can produce a sub-Stream that needs flattening? | `flatMap()`; consider `mapMulti()` if emitting only a few elements via callback |
| Need to keep state across elements or group into windows and emit onward? | `Gatherer` |
| Need to invoke a mapper concurrently with bounded concurrency in a pipeline? | `Gatherers.mapConcurrent()` |
| Need to turn a Stream into a `List`, `Map`, summary, or single final value? | `collect()` with `Collector` or an appropriate reduction |
| Need to run an accumulation while keeping every prefix? | `Gatherers.scan()` |
| Only need the final result of an accumulation? | `reduce()`, `collect()`, or `Gatherers.fold()` depending on semantics |

Before writing your own Gatherer or Collector, check `Gatherers` and `Collectors`, since the JDK already provides many common operations. For a custom Gatherer, start with `ofSequential()` if the logic depends on encounter order or lacks a valid combiner; only design a combiner when you can prove that merging states produces equivalent results.

## Compiling and Running

The Gatherer examples in this article use the stable API from Java 24. Compile with JDK 24 or later:

```bash
javac --release 24 GathererComparisonDemo.java
java GathererComparisonDemo
```

No `--enable-preview` is needed. `map()`, `flatMap()`, `mapMulti()`, and `Collector` have been stable since earlier Java releases; `Gatherer`/`Stream.gather()` are stable as of Java 24.

## References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — finalizes Stream Gatherers in Java 24.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — state model, integrator, downstream, combiner, finisher, `andThen()`, and `map()` implementation example.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — built-in Gatherers such as `fold`, `mapConcurrent`, `scan`, `windowFixed`, and `windowSliding`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — semantics of `map()`, `flatMap()`, `mapMulti()`, `gather()`, and `collect()`.
- [Collector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collector.html) — mutable reduction, four components, and parallel execution constraints.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview in Java 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview in Java 23.
