# Stateless and Stateful Intermediate Transformation Models

Stream Gatherers extends the Stream API by allowing custom intermediate transformations to be built. A gatherer receives elements one by one from a source, can maintain state across elements, and pushes zero, one, or more results to the next step of the pipeline.

Stream Gatherers was introduced as a preview feature in Java 22, continued in preview in Java 23, and became a stable API in Java 24 under JEP 485. When working on modern Java, use the finalized API in the `java.util.stream` package; no preview feature flags are required. This lesson focuses on the two transformation models: stateless and stateful.

## 1. Where Does a Gatherer Sit in a Stream Pipeline?

A Stream pipeline typically consists of a data source, intermediate transformations, and a terminal operation:

```mermaid
flowchart LR
    A["Data source"] --> B["Intermediate operations"]
    B --> C["Gatherer"]
    C --> D["Subsequent steps"]
    D --> E["Terminal operation"]
```

Standard intermediate transformations such as `map`, `filter`, and `flatMap` cover many needs. However, sometimes logic needs to coordinate multiple elements, emit results in groups, maintain a counter, or compute a cumulative value. Before Gatherers, encapsulating such an intermediate transformation was often hard to reuse or forced moving to a terminal operation.

A Gatherer is an abstraction for defining that intermediate logic. Calling `Stream.gather(gatherer)` inserts the gatherer into the pipeline, just like calling `map` or `filter`.

A gatherer can:

- Receive one element and emit one transformed element.
- Drop an element or emit multiple elements.
- Aggregate multiple input elements into one result.
- Hold state across element arrivals.
- Terminate early when downstream no longer wants to receive data.

## 2. The Stateless Model

A *stateless* transformation processes each element independently. The result for the current element does not depend on elements that passed through earlier. Familiar examples include uppercasing strings, converting units, or filtering elements by a condition.

The code snippets in this lesson focus on the pipeline portion; when placing them into a complete Java file, import the types used, such as `java.util.List`, `java.util.Locale`, `java.util.function.Predicate`, `java.util.stream.Gatherer`, `java.util.stream.Gatherers`, and `java.util.stream.Stream`.

With the standard Stream API, you can use `map`:

```java
List<String> names = Stream.of("an", "binh", "chi")
    .map(name -> name.toUpperCase(Locale.ROOT))
    .toList();
```

Gatherer allows you to encapsulate a similar intermediate transformation into a reusable component. The following example defines a gatherer that converts each string to uppercase:

```java
static Gatherer<String, ?, String> toUpperCaseGatherer() {
    return Gatherer.of((unused, value, downstream) ->
        downstream.push(value.toUpperCase(Locale.ROOT))
    );
}

List<String> names = Stream.of("an", "binh", "chi")
    .gather(toUpperCaseGatherer())
    .toList();
```

Here:

- `Gatherer.of(...)` creates a gatherer that needs no accumulated state.
- `unused` is the unused state parameter in the stateless model.
- `value` is the current input element.
- `downstream.push(...)` sends the result to the next step and returns a `boolean` indicating whether downstream still wants to receive elements.

If you only need a one-to-one mapping, `map` is usually shorter and easier to read. A gatherer is helpful when you want to encapsulate an intermediate transformation rule that can emit multiple results, coordinate with downstream, or compose with other gatherer logic.

### Example: Filtering with a Stateless Gatherer

You can define a gatherer that emits only elements matching a condition:

```java
static <T> Gatherer<T, ?, T> filtering(Predicate<? super T> predicate) {
    return Gatherer.of((unused, value, downstream) -> {
        if (!predicate.test(value)) {
            return true;
        }
        return downstream.push(value);
    });
}

List<Integer> evenNumbers = Stream.of(1, 2, 3, 4, 5, 6)
    .gather(filtering(number -> number % 2 == 0))
    .toList();
```

The result is `[2, 4, 6]`. Each element is checked independently; the gatherer does not need to remember previous elements.

## 3. The Stateful Model

A *stateful* transformation needs to remember information from previously processed elements to decide how to process the next element. State can be a counter, a running sum, a window of elements, or a temporary data structure.

Examples:

- Computing the running total of numbers.
- Grouping elements into fixed-size batches.
- Creating sliding windows to analyze a sequence of events.
- Emitting a result only after receiving a certain number of elements.

This model differs from a stateless transformation in that the output does not depend solely on the current element. The gatherer needs a state area to store information throughout processing.

### Computing a Running Total with Gatherers.scan

Java provides built-in gatherers in the `Gatherers` class. `Gatherers.scan` maintains an accumulated value and emits a result after each element:

```java
List<Integer> runningTotals = Stream.of(1, 2, 3, 4, 5)
    .gather(Gatherers.scan(
        () -> 0,
        (total, value) -> total + value
    ))
    .toList();

System.out.println(runningTotals); // [1, 3, 6, 10, 15]
```

For each input element, the gatherer updates the sum and emits the new total. The accumulated state is maintained across integrator invocations. The result of the third element depends on the two preceding elements, making this a stateful transformation.

### Grouping Elements into Fixed Windows

`Gatherers.windowFixed(size)` groups consecutive elements into lists of a fixed size:

```java
List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
    .gather(Gatherers.windowFixed(3))
    .toList();

System.out.println(batches);
// [[1, 2, 3], [4, 5, 6], [7]]
```

The gatherer holds received elements in the current window until the size is reached, then emits a list and starts the next window. The final window may contain fewer elements than the requested size if the source ends partway through.

Another option is `Gatherers.windowSliding(size)`, which creates overlapping sliding windows. For example, with size 3, the full windows contain elements at positions 1–3, 2–4, 3–5, and so on. This approach fits well when computing over a neighborhood of data, such as a moving average or event-sequence analysis.

## 4. Components of a Gatherer

The `Gatherer` interface models the lifecycle of an intermediate transformation. A complete gatherer has four components:

| Component | Role |
|---|---|
| Initializer | Creates the initial state for an execution |
| Integrator | Receives each element, updates state, and may push results downstream |
| Combiner | Combines two partial states when the pipeline processes in parallel |
| Finisher | Executes a final step once the source is exhausted and may emit final results |

The integrator is the core part. It receives the state, the current element, and the `Downstream` object. It returns `true` to continue receiving elements or `false` to signal that no further elements need to be processed from upstream.

A stateless gatherer can use the `Gatherer.of(integrator)` factory, as shown in the examples above. A stateful gatherer can be created using different factories depending on execution requirements:

- `Gatherer.ofSequential(initializer, integrator)` is for gatherers that hold state but execute sequentially. Neither a combiner nor a finisher needs to be supplied.
- `Gatherer.of(initializer, integrator, combiner, finisher)` allows defining the full lifecycle, including how to combine state during parallel processing.

### Example: Defining a Custom Running-Total Gatherer

The following example uses a single-element array as state to store the sum. Because the gatherer is created with `ofSequential`, elements are processed in order:

```java
static Gatherer<Integer, long[], Long> runningTotalGatherer() {
    return Gatherer.ofSequential(
        () -> new long[] { 0L },
        (state, value, downstream) -> {
            state[0] = Math.addExact(state[0], value.longValue());
            return downstream.push(state[0]);
        }
    );
}

List<Long> totals = Stream.of(10, 20, 5)
    .gather(runningTotalGatherer())
    .toList();

System.out.println(totals); // [10, 30, 35]
```

The `long[]` array is a mutable state object. The integrator adds the current element to the total and pushes the new total downstream. `Math.addExact` causes addition to throw an `ArithmeticException` if the sum exceeds the `long` range, rather than silently overflowing.

If downstream no longer wants to receive data, `downstream.push` returns `false`, and the integrator propagates that result back to the pipeline. This allows the gatherer to cooperate with short-circuiting operations downstream, such as `findFirst` or `limit`.

## 5. Differences in Parallel Processing

With a stateless gatherer, each element is processed independently, so splitting data into parts is usually straightforward. With a stateful gatherer, you must define how the state of each part is combined to preserve the correct result.

If you want a stateful gatherer to support parallel processing, the combiner must merge two partial states according to the transformation's exact semantics. Not every state can be merged arbitrarily. For instance, sums can add two partial totals; however, a transformation that depends on element order requires careful design to preserve order and produce results equivalent to sequential execution.

`Gatherer.ofSequential` explicitly expresses that the gatherer executes sequentially. Use this factory when the logic requires sequential order or there is no safe way to combine states. For parallel gatherers, implement an appropriate combiner and verify correctness on both sequential and parallel streams.

Do not choose a parallel stream merely because a gatherer supports parallel execution. Coordination overhead, data size, task independence, and result ordering all affect performance. Measure on realistic workloads.

## 6. Commonly Used Built-In Gatherers

In addition to `scan`, Java provides several useful gatherers in `Gatherers`:

| Gatherer | Model | Purpose |
|---|---|---|
| `Gatherers.scan` | Stateful | Emits cumulative results after each element |
| `Gatherers.fold` | Stateful | Accumulates all input and emits the final result |
| `Gatherers.windowFixed` | Stateful | Groups elements into fixed, non-overlapping windows |
| `Gatherers.windowSliding` | Stateful | Creates overlapping windows |
| `Gatherers.mapConcurrent` | Concurrent coordination | Maps elements using tasks with bounded concurrency |

Example using `fold` to produce a single aggregated result after processing the input:

```java
List<Integer> total = Stream.of(1, 2, 3, 4)
    .gather(Gatherers.fold(
        () -> 0,
        Integer::sum
    ))
    .toList();

System.out.println(total); // [10]
```

Unlike `scan`, `fold` emits only the final accumulated result when processing finishes. The initial value is provided by the supplier and used as the initial state for accumulation.

`mapConcurrent(maxConcurrency, mapper)` fits independent mapping work that can run concurrently, such as calling services or loading data per element. The `maxConcurrency` parameter limits the number of simultaneous tasks. Use it only when the mapper is safe to run concurrently and does not depend on execution order; consult the API documentation to understand the ordering policy and limits of your JDK version.

## 7. When Should You Use a Gatherer?

Use a Gatherer when you need to create a reusable intermediate transformation whose logic cannot be concisely expressed with built-in operations. Typical scenarios include:

- Needing to emit multiple elements from a single input element or drop elements using complex logic.
- Needing to maintain state across elements, such as running totals or data windows.
- Needing to package a transformation as a reusable component across multiple pipelines.
- Needing control over how state is initialized, updated, combined, and finalized.
- Needing concurrent mapping with bounded concurrency via the built-in gatherer.

If you only need standard mapping, filtering, sorting, or grouping, prefer the existing Stream operations or collectors. A Gatherer is an extension tool; use it when the intermediate processing model truly requires customization.

## Conclusion

Stream Gatherers enables building more flexible intermediate transformations for the Stream API. Stateless gatherers process each element independently, whereas stateful gatherers remember information across elements to produce results such as running totals or data windows. When defining a gatherer, understand the roles of initializer, integrator, combiner, and finisher, especially if you want parallel processing.

Stream Gatherers was finalized in Java 24. When working on modern JDKs, use the stable API and choose between the stateless or stateful model based on the nature of your data and pipeline requirements.

## References

- [JEP 461: Stream Gatherers (Preview), JDK 22](https://openjdk.org/jeps/461)
- [JEP 473: Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
- [JEP 485: Stream Gatherers, JDK 24](https://openjdk.org/jeps/485)
- [Java SE 24 API — Gatherer](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 24 API — Gatherers](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html)
