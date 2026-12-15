# Stream.gather and Differences Between Gatherer, Collector, and map or flatMap

## 1. What Problem Do Stream Gatherers Solve?

The Stream API comes with many useful transformations such as `map`, `filter`, `flatMap`, `distinct`, `sorted`, and `limit`. However, some operations need to remember state across multiple elements, group a batch of elements into a single result, emit intermediate results after each accumulation step, or stop processing once enough data has been seen. Chaining basic Stream operations can sometimes make code verbose, force manual state management outside the pipeline, or require terminating the Stream and starting a new pipeline.

`Gatherer` adds a customizable kind of *intermediate operation*. It receives elements from the input Stream, can hold internal state, emits zero, one, or more elements to the next step, and can perform final work when the upstream ends. `Stream.gather(Gatherer)` attaches this operation into the pipeline and returns a new Stream.

A Gatherer fits well when transformation logic depends on multiple elements or needs control over how results are emitted. For simple one-to-one element transformations or expanding one element into a substream, `map` and `flatMap` remain more readable choices.

## 2. API Status: Use the Official Release from Java 24 Onward

Stream Gatherers was introduced as a preview feature in Java 22 via JEP 461, continued in a second preview in Java 23 via JEP 473, and became an official API in Java 24 via JEP 485. Since Java 24, `Stream.gather`, `Gatherer`, and `Gatherers` no longer require enabling preview features.

This lesson focuses on the current stable API. The examples can be compiled with JDK 24 or later without `--enable-preview`. The fact that Java 22 introduced this feature in preview is only historical context; do not use old preview syntax or instructions as the current implementation approach.

## 3. Calling `Stream.gather`

`Stream.gather` is an intermediate operation. It accepts a `Gatherer` and returns a Stream containing the elements emitted by the Gatherer:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherExample {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(batches);
        // [[1, 2, 3], [4, 5, 6], [7, 8]]
    }
}
```

`windowFixed(3)` groups elements into batches of at most three elements. The last batch is still emitted even if it has fewer than three elements. The result of `gather` is still a Stream, so you can continue chaining `map`, `filter`, `flatMap`, `toList`, or another terminal operation.

The Stream pipeline remains lazily evaluated: the gatherer operation runs only when a terminal operation triggers the pipeline. Like other intermediate operations, a Stream cannot be consumed more than once.

## 4. A Gatherer Is Composed of Four Functions

A `Gatherer<T, A, R>` has three type parameters:

- `T`: the input element type.
- `A`: the intermediate state type managed by the Gatherer.
- `R`: the element type emitted downstream.

A Gatherer is described by four functions working together:

| Function | Role | Question to Answer |
|---|---|---|
| `initializer()` | Creates the initial state for an execution or a partition. | What state needs to be stored? |
| `integrator()` | Receives each input element, updates the state, and may emit results via `Downstream`. | When receiving this element, what gets updated and what gets emitted? |
| `combiner()` | Combines two intermediate states when the Gatherer supports parallel processing. | Can two independently processed parts be merged into a single valid state? |
| `finisher()` | Runs when the upstream ends; can emit any remaining buffered data. | Are there any results that can only be produced at the end? |

`initializer`, `combiner`, and `finisher` have default implementations. If `defaultCombiner()` is used, the Gatherer is evaluated strictly sequentially. To allow a Gatherer to be processed in parallel, you must provide a combiner whose semantics match partitioning and merging state.

`Gatherer.Downstream` is where results are sent to the next step. `downstream.push(value)` returns a `boolean`: `false` signals that the downstream no longer wants to receive results, allowing the integrator to stop early by returning `false`. This is part of the Gatherer short-circuiting mechanism.

## 5. Creating a Stateful Gatherer

The following example removes consecutive duplicate strings. If a value reappears after a different value, it is still kept. To decide whether to emit the current element, the Gatherer must remember the previous element.

```java
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ConsecutiveDistinctExample {
    static Gatherer<String, ?, String> distinctConsecutive() {
        class State {
            String previous;
            boolean hasPrevious;
        }

        return Gatherer.ofSequential(
                State::new,
                (state, element, downstream) -> {
                    if (state.hasPrevious && Objects.equals(state.previous, element)) {
                        return true;
                    }

                    state.previous = element;
                    state.hasPrevious = true;
                    return downstream.push(element);
                });
    }

    public static void main(String[] args) {
        var result = Stream.of("A", "A", "B", "B", "A", "C", "C")
                .gather(distinctConsecutive())
                .toList();

        System.out.println(result); // [A, B, A, C]
    }
}
```

Here:

1. `State::new` creates a dedicated state for each evaluation of the Gatherer.
2. The integrator compares the current element with the previous element.
3. If the two values are equal, the integrator does not emit the element and continues reading upstream by returning `true`.
4. If they differ, the integrator updates the state and calls `downstream.push(element)`.

The example uses `Gatherer.ofSequential` because the logic is designed strictly for an ordered sequence of elements. It does not declare a combiner, so it will not run in parallel even if the input Stream calls `parallel()`. Do not add a dummy combiner just to enable parallelism; splitting data into partitions can lose information about the last element of the previous partition and produce incorrect results.

## 6. Built-In Gatherers in `Gatherers`

Java provides the utility class `Gatherers` with several common operations. They are appropriate when the desired behavior is already available and you do not need to implement a Gatherer yourself.

### 6.1. `windowFixed`: Fixed-Size Grouping

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[1, 2, 3], [4, 5, 6], [7, 8]]
```

The groups do not overlap. If the Stream is empty, there are no groups. The last group may be shorter than `windowSize`. Each group list is unmodifiable; do not directly modify the elements of a window after receiving it.

### 6.2. `windowSliding`: Overlapping Grouping

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

Each subsequent window retains the previous elements except the oldest one, then appends the next element. If the entire Stream is shorter than the window size, there is only one window containing all input elements. Choose a reasonable window size because storing windows can consume significant memory.

### 6.3. `scan`: Emitting Cumulative Results After Each Element

`scan` is a prefix scan: starting from an initial value, it applies an accumulation function with each element and emits the new value after every step.

```java
List<Integer> runningTotals = Stream.of(2, 3, 4, 5)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

System.out.println(runningTotals); // [2, 5, 9, 14]
```

Unlike `reduce`, `scan` preserves all intermediate sums as a Stream. You can continue filtering or transforming each running total before terminating the pipeline.

### 6.4. `fold`: Folding All Input into a Final Result

`fold` performs an ordered fold and emits a single result after processing the input. It is useful for calculations that depend on order or lack a suitable combiner:

```java
var folded = Stream.of("Java", " ", "Gatherers")
        .gather(Gatherers.fold(StringBuilder::new,
                StringBuilder::append))
        .findFirst()
        .map(StringBuilder::toString);

System.out.println(folded.orElse("")); // Java Gatherers
```

`fold` is an ordered operation and does not replace `collect` in every situation. When the goal is to build a resulting collection or map, `Collector` usually expresses the intent more clearly.

### 6.5. `mapConcurrent`: Bounded Concurrent Mapping

`mapConcurrent(maxConcurrency, mapper)` runs the mapper concurrently using virtual threads up to the specified maximum concurrency. The output still preserves the Stream's encounter order:

```java
List<String> pages = urls.stream()
        .gather(Gatherers.mapConcurrent(8, this::downloadPage))
        .toList();
```

This example assumes `downloadPage` is a method that performs I/O and returns page content. `maxConcurrency` must be greater than 0. This is a built-in Gatherer for cases requiring a concurrency limit; it does not mean every Gatherer automatically runs in parallel.

## 7. Distinguishing Gatherer and Collector

Both APIs can manage state, use a combiner, and support parallel processing, but they sit at two different positions in a Stream pipeline.

| Criterion | `Gatherer` | `Collector` |
|---|---|---|
| Role | Intermediate operation | Describes a terminal reduction strategy |
| Stream method | `stream.gather(gatherer)` | `stream.collect(collector)` |
| Result | A new Stream for the pipeline to continue processing | A final result value such as `List`, `Map`, a metric, or an aggregated object |
| Per-element function | `integrator()` can emit multiple results via `Downstream` | `accumulator()` updates the result container |
| Final state | `finisher()` can emit additional elements downstream | `finisher()` transforms the accumulated container into the final result |
| Early stop | Integrator can return `false` | Collector is not an intermediate short-circuit mechanism |
| Combining | `combiner()` allows splitting and merging Gatherer state when suitably implemented | `combiner()` merges reduction result containers |

Example using a Collector to gather orders into a list:

```java
List<String> names = orders.stream()
        .map(Order::customerName)
        .collect(Collectors.toList());
```

After `collect`, the pipeline has ended and the `names` variable holds the final result. In contrast, `gather` returns a Stream:

```java
List<List<Order>> batches = orders.stream()
        .gather(Gatherers.windowFixed(100))
        .filter(batch -> !batch.isEmpty())
        .toList();
```

Here, the Gatherer transforms a Stream of orders into a Stream of order batches; `filter` and `toList` can still be chained afterward.

`Collector` has four components: `supplier`, `accumulator`, `combiner`, and `finisher`. They are quite similar to `Gatherer` in creating and combining state, but the accumulator only updates a container. A Gatherer integrator also has the ability to emit zero, one, or more results downstream while the pipeline is still running.

## 8. Distinguishing Gatherer from `map`, `flatMap`, and `mapMulti`

`map` and `flatMap` are also intermediate operations. They are usually simpler and should be preferred when state across multiple elements is not needed.

| Operation | Input-to-Output Relationship | State Across Multiple Elements? | Suitable Use Cases |
|---|---|---|---|
| `map` | One input element produces exactly one output element | No | Converting an object to another type or representation |
| `flatMap` | One input element produces a substream; substreams are flattened | No shared state needed across elements | Expanding one element into 0..n elements |
| `mapMulti` | One input element emits 0..n elements via a consumer | No shared state needed across elements | Expanding elements imperatively without creating substreams |
| `gather` | One or more input elements can produce 0..n output elements | Optional | Grouping, scan, consecutive deduplication, buffering, early stopping, or other stateful logic |

### 8.1. `map`: One Input, One Output

```java
List<String> upperNames = names.stream()
        .map(String::toUpperCase)
        .toList();
```

Each name is converted into an uppercase string. There is no need to remember previous elements.

### 8.2. `flatMap`: One Input, Multiple Output Elements

```java
List<String> words = sentences.stream()
        .flatMap(sentence -> Arrays.stream(sentence.split("\\s+")))
        .toList();
```

Each sentence creates a Stream of words; `flatMap` flattens those substreams into a single Stream. If the mapper returns an empty Stream, the input element produces no output elements.

### 8.3. `mapMulti`: Emitting Multiple Elements Without Creating a Substream

```java
List<String> words = sentences.stream()
        .<String>mapMulti((sentence, downstream) -> {
            for (String word : sentence.split("\\s+")) {
                downstream.accept(word);
            }
        })
        .toList();
```

`mapMulti` is useful when you want to emit 0..n results per element using a loop or conditionals. It avoids creating a substream for every input element. If the logic needs to remember elements from prior invocations, emit elements when upstream ends, or have a combiner for state, consider a Gatherer.

## 9. Choosing the Right Tool for the Purpose

- **Transforming each element independently:** use `map`.
- **Expanding each element into a substream:** use `flatMap`; if you want to emit results via a loop without creating substreams, consider `mapMulti`.
- **Collecting elements into a final result such as List, Set, Map, or metrics:** use `collect` with `Collector`.
- **Creating a new intermediate Stream based on state across multiple elements:** use `gather` with `Gatherer`.
- **Needing windowing, prefix scan, or bounded concurrent mapping:** check the factory methods of `Gatherers` before writing your own.

A Gatherer does not automatically make a pipeline faster. If an operation can be clearly expressed with `map`, `filter`, or `flatMap`, use the built-in operation. When writing a stateful Gatherer, keep state dedicated to each evaluation/partition, do not expose mutable state externally, and only declare a combiner when partition results can be combined correctly.

## 10. Key Points to Remember When Implementing Your Own

1. Do not retain a reference to the state object or `Gatherer.Downstream` beyond the duration of the corresponding integrator/finisher invocation.
2. Create a fresh state in `initializer()`; do not use a mutable static variable to share state across Stream runs.
3. If the integrator returns `false`, upstream is treated as having no more elements to pass forward. Use this for intentional short-circuiting.
4. `downstream.push` can return `false`; propagate this stop signal back to the integrator instead of continuing to emit data.
5. If the Gatherer buffers elements without emitting them yet, `finisher()` must decide how to handle the remainder when upstream finishes.
6. If there is no suitable combiner, use `Gatherer.ofSequential` and accept sequential processing. Do not use `.parallel()` expecting to turn a sequential Gatherer into a parallel one.
7. If a combiner is provided, ensure that merging two states is compatible with sequential processing results and with any encounter order that must be preserved.
8. Do not directly modify window lists emitted by `windowFixed` or `windowSliding`; the API specifies them as unmodifiable.

## 11. References

- [JEP 461: Stream Gatherers (Java 22 Preview)](https://openjdk.org/jeps/461) — history of the feature's introduction.
- [JEP 473: Stream Gatherers (Second Preview, Java 23)](https://openjdk.org/jeps/473) — second preview round.
- [JEP 485: Stream Gatherers (Java 24)](https://openjdk.org/jeps/485) — finalized and official version.
- [Java SE 26 API: Stream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html) — contract of `Stream.gather`.
- [Java SE 26 API: Gatherer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html) — the four Gatherer functions, factory methods, and parallel processing rules.
- [Java SE 26 API: Gatherers](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html) — built-in Gatherers.
- [Java SE 26 API: Collector](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html) — terminal reduction contract.
