# JEP 461 and the Path to the Official Stream Gatherers API in JDK 24

## Current Status

Stream Gatherers is a stable part of Java SE starting in JDK 24. In Java 24 and later, you can use `Stream.gather(...)`, `Gatherer`, and `Gatherers` directly without enabling preview features. The Java SE 26 API documentation still notes that `Gatherer`, `Stream.gather`, and the factory methods in `Gatherers` were introduced in version 24 (`Since: 24`).

This lesson uses the official syntax from JDK 24 onward. The preview milestones in JDK 22 and 23 are mentioned only to explain how the API matured and to clarify version requirements when choosing a runtime environment.

## Roadmap from JEP 461 to the Official API

| JDK Version | JEP | Status | Significance |
|---|---|---|---|
| JDK 22 | JEP 461 – Stream Gatherers | First Preview | Introduced an extension point for developer-defined intermediate operations into the Stream API. |
| JDK 23 | JEP 473 – Stream Gatherers (Second Preview) | Second Preview | Retained the design of the first preview round to continue gathering feedback and usage experience. |
| JDK 24 | JEP 485 – Stream Gatherers | Final / Official | Finalized the API and made it a standard Java SE API. |

JEP 461 addressed the need to extend the Stream API with custom intermediate transformations. JEP 473 continued testing that design. JEP 485 brought the feature into the official release of JDK 24. Therefore, when developing modern applications, rely on the stable API of JDK 24 and later rather than guides using the JDK 22 or 23 previews.

The main types and methods live in the `java.util.stream` package:

- `Gatherer<T, A, R>`: describes an intermediate transformation.
- `Stream.gather(Gatherer)`: applies a gatherer to a stream and returns a new stream.
- `Gatherers`: provides five commonly used built-in gatherers.

## Why Does the Stream API Need Gatherers?

The Stream API already has many useful intermediate operations such as `map`, `filter`, `flatMap`, and `mapMulti`. However, a fixed set of operations cannot concisely express every data transformation. Some problems require remembering previously seen elements, grouping multiple elements together, producing cumulative results step by step, or stopping input consumption when a condition is met.

Common examples:

- Splitting records into batches for writing to a database.
- Creating sliding windows to compute over a group of adjacent elements.
- Computing a running total or cumulative state after each element.
- Removing consecutive duplicate elements.
- Executing multiple independent tasks concurrently with a limit on the number of running tasks.

Before Gatherers, these scenarios often required combining multiple operations, collecting data into a collection and processing it with a loop, or writing a custom abstraction. A gatherer lets you encapsulate the transformation into a reusable intermediate operation that composes with other steps in the pipeline.

## What Is a Gatherer?

A gatherer is an intermediate operation that transforms an input stream into an output stream. It can:

- Transform one input into one output, multiple outputs, or no output.
- Group multiple inputs into one output, or into multiple output groups.
- Maintain state so that the current element depends on previously processed elements.
- Emit results incrementally or perform a final action when the input ends.
- Stop processing early when no more input needs to be read.
- Support parallel processing if there is a way to combine the states of partitions.

Using it in a pipeline is straightforward:

~~~java
List<List<Integer>> batches =
    Stream.of(10, 20, 30, 40, 50, 60, 70)
          .gather(Gatherers.windowFixed(3))
          .toList();
~~~

Result:

~~~text
[[10, 20, 30], [40, 50, 60], [70]]
~~~

Because `gather` is an intermediate operation, it still returns a `Stream`. Pipeline execution still takes place when a terminal operation such as `toList`, `findFirst`, or `forEach` is invoked.

### Three Type Parameters of Gatherer

The general declaration of the interface is:

~~~java
Gatherer<T, A, R>
~~~

| Parameter | Role | Example |
|---|---|---|
| `T` | Input element type | `Integer` |
| `A` | Intermediate state type managed by the gatherer | `ArrayList<Integer>` or a custom State class |
| `R` | Output element type | `List<Integer>` |

The state `A` can be mutated during processing. It is usually hidden from calling code via a wildcard, such as `Gatherer<Integer, ?, Integer>`.

### Four Components That Form a Gatherer

A gatherer can be described by four functions. Depending on the problem, some functions can use default implementations.

| Component | Purpose |
|---|---|
| `initializer()` | Creates a new state for an execution or a partition. |
| `integrator()` | Receives an input element, updates the state, and may push results to the next step. |
| `combiner()` | Combines two intermediate states during parallel processing. |
| `finisher()` | Performs a final action or emits additional results after all input has been read. |

Among these, the integrator is mandatory. It accepts three arguments: the current state, the input element, and the `Downstream` object.

~~~java
(state, element, downstream) -> {
    // Update state if needed.
    // Call downstream.push(value) to emit a result.
    return true; // Continue accepting input elements.
}
~~~

`downstream.push(value)` passes a result to the next step and returns a `boolean` indicating whether the next step still wants to receive results. The integrator also returns a `boolean`: `true` to continue reading input, `false` to end integration. When early termination on its own is not needed, you can use `Gatherer.Integrator.ofGreedy(...)` to indicate an integrator that processes all input unless the downstream rejects further elements.

### Differences Between Gatherer and Collector

These two abstractions both support grouping and transforming data, but they operate at different positions in the pipeline.

| Criterion | Gatherer | Collector |
|---|---|---|
| Operation kind | Intermediate operation | Terminal reduction |
| Invocation | `stream.gather(gatherer)` | `stream.collect(collector)` |
| Direct result | A new `Stream` | A final result |
| Purpose | Transforms a stream so subsequent steps can continue processing | Collects a stream into a collection or a single value |

Use a Collector when the goal is to produce a final result such as a `List`, `Map`, or string. Use a Gatherer when you need to add a transformation step that can be placed among other intermediate operations.

## Five Built-In Gatherers in Gatherers

The JDK provides five built-in methods in the `Gatherers` class. They solve common processing patterns without needing to implement the interface manually.

### 1. windowFixed: Splitting into Fixed-Size Groups

`windowFixed(n)` groups consecutive elements into batches of at most `n` elements. The last group may have fewer elements if the total number of elements is not divisible by the window size.

~~~java
List<List<Integer>> batches =
    Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
          .gather(Gatherers.windowFixed(3))
          .toList();
~~~

Result:

~~~text
[[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

Use cases: splitting a list of records into batches to send to an external service, writing data in batches, or processing size-bounded groups.

The window size must be greater than 0. The returned window lists are unmodifiable. The API documentation notes that windows may be allocated contiguously and eagerly; therefore, a large window size on a small stream can consume significant memory.

### 2. windowSliding: Creating Sliding Windows

`windowSliding(n)` creates groups of at most `n` elements. Each new group retains the elements of the previous group, drops the oldest element, and appends the next element.

~~~java
List<List<Integer>> windows =
    Stream.of(1, 2, 3, 4, 5)
          .gather(Gatherers.windowSliding(3))
          .toList();
~~~

Result:

~~~text
[[1, 2, 3], [2, 3, 4], [3, 4, 5]]
~~~

Use cases: computing moving averages, analyzing time series, inspecting a group of closely occurring events, or comparing adjacent data segments.

If the stream is empty, no windows are created. If the stream has fewer elements than the window size, there is only one window containing all of those elements. The window size must be greater than 0, and the resulting lists are unmodifiable.

### 3. scan: Producing Cumulative Values After Each Element

`scan(initial, scanner)` performs a prefix accumulation. It obtains the initial state from the `Supplier`, updates the state with each element, and emits the new state after every update.

~~~java
List<Integer> runningTotals =
    Stream.of(10, 20, 5)
          .gather(Gatherers.scan(() -> 0, Integer::sum))
          .toList();
~~~

Result:

~~~text
[10, 30, 35]
~~~

The initial value `0` is used as the starting state and is not emitted as a separate element. For each input, the gatherer emits the corresponding new sum.

Use cases: computing running totals, balances after each transaction, cumulative counts, or progress states per event.

### 4. fold: Folding All Input into One Result

`fold(initial, folder)` performs an ordered fold. It holds an accumulated value and updates that value as each element is read. If processing completes without an exception, the gatherer emits a single result.

~~~java
import java.util.StringJoiner;

String path =
    Stream.of("orders", "payments", "shipping")
          .gather(Gatherers.fold(
              () -> new StringJoiner(" -> "),
              StringJoiner::add
          ))
          .map(StringJoiner::toString)
          .findFirst()
          .orElse("");
~~~

Result:

~~~text
orders -> payments -> shipping
~~~

Use cases: building strings in event order or performing a fold that has no suitable combiner. `fold` is an ordered fold; if you need to emit the state after each element, use `scan`.

### 5. mapConcurrent: Bounded Concurrent Mapping of Elements

`mapConcurrent(maxConcurrency, mapper)` invokes the mapping function on multiple elements concurrently, with a maximum number of concurrent tasks specified by the application. The API uses virtual threads and preserves the stream's encounter order in the output.

~~~java
List<Customer> customers =
    customerIds.stream()
               .gather(Gatherers.mapConcurrent(8, this::loadCustomer))
               .toList();
~~~

In this example, `loadCustomer` can represent an independent customer loading operation, such as calling an external service. The value `8` limits the number of operations executing concurrently.

Use cases: calling multiple services or reading multiple independent data sources while controlling the number of in-flight requests. Choose a limit appropriate for the target service's capacity and your application's resources. Results remain in input order; the order in which tasks start or finish may differ. If the mapper throws an error when the corresponding result needs to be emitted, the API rethrows the error as a `RuntimeException` and cancels the remaining tasks.

## Creating a Custom Gatherer

When the five built-in gatherers do not meet your requirements, you can create a gatherer by implementing the interface or using the factory methods `Gatherer.of(...)` and `Gatherer.ofSequential(...)`.

The following example removes consecutive duplicate elements. It needs to remember the previous element, so it maintains an intermediate state:

~~~java
import java.util.Objects;
import java.util.stream.Gatherer;

final class GathererExamples {
    static <T> Gatherer<T, ?, T> distinctAdjacent() {
        class State {
            T previous;
            boolean hasPrevious;
        }

        return Gatherer.<T, State, T>ofSequential(
            State::new,
            Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
                if (!state.hasPrevious
                        || !Objects.equals(state.previous, element)) {
                    state.previous = element;
                    state.hasPrevious = true;
                    return downstream.push(element);
                }
                return !downstream.isRejecting();
            })
        );
    }
}
~~~

Usage:

~~~java
List<String> result =
    Stream.of("A", "A", "B", "B", "B", "C", "A")
          .gather(GathererExamples.distinctAdjacent())
          .toList();
~~~

Result:

~~~text
[A, B, C, A]
~~~

In this example:

- `State` holds the most recent element and a flag indicating whether any element has been processed yet.
- `State::new` creates a new state for the execution.
- The integrator compares the current element with the previous element using `Objects.equals`.
- If the element differs from the previous one, it updates the state and sends the element downstream.
- If the element matches the previous one, it skips that element.
- `ofSequential` indicates that this gatherer executes only sequentially because the example does not provide a way to combine two states.

This is an example of a stateful transformation. If you only need to map each element independently, prefer `map`; if you only need to emit zero or more results per element without cross-element state, consider `mapMulti`.

## Composing Multiple Gatherers

Gatherers can be placed sequentially in a pipeline or composed with `andThen`. For example, computing a running total and then splitting the results into pairs:

~~~java
Gatherer<Integer, ?, Integer> runningTotal =
    Gatherers.scan(() -> 0, Integer::sum);

List<List<Integer>> groupedTotals =
    Stream.of(2, 3, 5, 7, 11)
          .gather(runningTotal)
          .gather(Gatherers.windowFixed(2))
          .toList();
~~~

Result:

~~~text
[[2, 5], [10, 17], [28]]
~~~

You can write the two gatherers as a single composed operation:

~~~java
List<List<Integer>> groupedTotals =
    Stream.of(2, 3, 5, 7, 11)
          .gather(runningTotal.andThen(Gatherers.windowFixed(2)))
          .toList();
~~~

This composition lets you package a chain of transformations into a single reusable gatherer.

## Parallel Processing and Design Considerations

You can call `parallel()` on a stream, but that does not automatically make every gatherer run in parallel. A gatherer needs a valid combiner to merge the states of partitions. If it uses the default combiner or the `ofSequential` factory, the gatherer is evaluated strictly sequentially.

When implementing a custom gatherer that supports parallel processing, ensure that:

1. The initializer creates an independent state for each execution or partition.
2. The combiner correctly merges two intermediate states and preserves the transformation's semantics.
3. State is never arbitrarily shared across threads.
4. The finisher only emits final results consistent with the accumulated state.
5. You do not store or pass the `Downstream` object to another thread or use it beyond the duration of the integrator/finisher invocation.

Do not add a combiner just to enable parallelism. For transformations that depend heavily on order, the cost of combining state may be high or correctness cannot be guaranteed. Keep sequential execution if that is the appropriate model. Notably, `mapConcurrent` already provides bounded concurrent execution of a mapper without requiring the entire stream to become a parallel stream.

Some practical notes:

- Use `windowFixed` for non-overlapping groups; use `windowSliding` when overlapping groups are needed.
- Use `scan` when you need every cumulative state; use `fold` when you only need the final folded result.
- Windows produced by `windowFixed` and `windowSliding` are unmodifiable lists.
- Choose a reasonable window size because large windows can increase memory usage.
- With `mapConcurrent`, set the concurrency limit according to the capacity of the target service or resource.
- Do not use external side effects as a mechanism to store gatherer state; manage state through the initializer and integrator.

## Choosing the Right API for the Task

| Requirement | API to Consider |
|---|---|
| Transform each element independently | `map` |
| Filter elements | `filter` |
| Emit zero or more elements per input | `flatMap` or `mapMulti` |
| Split into fixed-size groups | `Gatherers.windowFixed` |
| Create overlapping groups | `Gatherers.windowSliding` |
| Compute cumulative state after each element | `Gatherers.scan` |
| Fold into a single result in order | `Gatherers.fold` |
| Run mapper concurrently with a limit | `Gatherers.mapConcurrent` |
| Create a custom stateful intermediate transformation | `Gatherer.of` or `Gatherer.ofSequential` |
| Collect a stream into a final result | `collect` with `Collector` |

## Required Java Version

- Use JDK 24 or later to use Stream Gatherers as an official API.
- The examples in this lesson do not require `--enable-preview`.
- JDK 22 and JDK 23 only contain preview versions of the API; experimental code from those two versions is not a stable deployment target for new applications.
- When a project must run on a JDK older than 24, review the baseline and choose a compatible implementation before using `Stream.gather`.

## References

- [JEP 461 – Stream Gatherers (Preview)](https://openjdk.org/jeps/461)
- [JEP 473 – Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473)
- [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485)
- [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html)
- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html)
- [Gatherer – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherers – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [Stream – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
