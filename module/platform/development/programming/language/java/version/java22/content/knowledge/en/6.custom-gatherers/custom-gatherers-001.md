# Input, State, and Output Type Parameters of Gatherer

## Custom Gatherers

In the `JAVA_VERSION_JAVA22` module — learning features introduced in Java 22 that remain useful in modern Java — `Gatherer` is an extension to the Stream API worth continuing to use. Stream Gatherers appeared as a preview feature in JDK 22, had a second preview round in JDK 23, and were finalized as an official API in JDK 24 under JEP 485. Therefore, the examples in this article use the stable API from JDK 24 and later; enabling preview features is not required when running on these JDKs.

`Gatherer<T, A, R>` describes an intermediate operation that can receive elements from a stream, maintain state when needed, and emit elements to the next step. One input element can produce zero output elements, one output element, or multiple output elements. A Gatherer can also hold data and emit results only after reading all input.

The three type parameters of `Gatherer` define three distinct roles:

```java
public interface Gatherer<T, A, R> {
    // T: the type of input elements
    // A: the type of intermediate state
    // R: the type of output elements
}
```

| Parameter | Meaning | Question to answer during design |
| --- | --- | --- |
| `T` | The type of each element that the Gatherer receives from the source stream | What kind of data do I receive on each processing step? |
| `A` | The type of intermediate state that the Gatherer uses to remember information between processing steps | What do I need to store to process the next element? |
| `R` | The type of each element that the Gatherer sends to the next step | What kind of data will the resulting stream contain? |

`T` and `R` can be the same or different. `A` is usually an internal implementation detail; it does not necessarily appear in the resulting stream.

## 1. T — input element type

`T` is the element type passed to the integration function (`integrator`). If the source stream is `Stream<Employee>`, a Gatherer that processes those elements directly typically has `T` as `Employee`.

For example, a Gatherer that receives strings and emits string lengths can be declared with `T` as `String` and `R` as `Integer`:

```java
static Gatherer<String, Void, Integer> textLength() {
    return Gatherer.of((state, text, downstream) ->
        downstream.push(text.length())
    );
}

List<Integer> lengths = Stream.of("Java", "Gatherer", "Stream")
    .gather(textLength())
    .toList();

// [4, 8, 6]
```

Here, `text` has type `String`, while the value sent downstream has type `Integer`. The Gatherer does not need to hold data between elements, so the state parameter is `Void`.

When calling `Stream.gather`, the input type of the Gatherer must be able to accept the stream's elements. The API signature allows the Gatherer to accept `T` or a supertype of `T` via `Gatherer<? super T, ?, R>`.

## 2. A — intermediate state type

`A` is the type of the state object that the Gatherer uses to remember information between calls to `integrator`. The state can hold counters, previous elements, seen sets, buffers, or accumulated data.

The state is created by `initializer()`. Each input element is then processed along with the current state. When a Gatherer runs in parallel and has an appropriate combiner, each input partition can have its own state; those states are combined after the partitions finish processing.

The following example creates a Gatherer that computes a running total. `A` is `long[]`, using a single array element to store the current sum; `R` is `Long`, the type of value emitted after each addition:

```java
static Gatherer<Integer, long[], Long> runningTotal() {
    return Gatherer.ofSequential(
        () -> new long[1],
        (state, value, downstream) -> {
            state[0] += value;
            return downstream.push(state[0]);
        }
    );
}

List<Long> totals = Stream.of(2, 3, 4)
    .gather(runningTotal())
    .toList();

// [2, 5, 9]
```

On each integration, `state[0]` is updated and the new value is sent downstream. The order of accumulation affects the result, so the example uses `ofSequential` and does not provide a combining function.

### When state is not needed

If the transformation does not need to remember information between elements, use `Void` for `A` and the `Gatherer.of` overload that accepts an integrator directly. The `textLength()` example above is a stateless Gatherer.

When declaring the return type of a factory, you can use `?` to hide the state type from calling code:

```java
static <T, R> Gatherer<T, ?, R> mapGatherer(
        Function<? super T, ? extends R> mapper) {
    return Gatherer.of((state, element, downstream) ->
        downstream.push(mapper.apply(element))
    );
}
```

`Void` expresses that the Gatherer does not use state; `?` expresses that calling code does not need to know the concrete state type. The two forms serve different purposes.

## 3. R — output element type

`R` is the element type passed downstream via `Gatherer.Downstream<? super R>`. The stream returned from `gather` has elements of type `R`.

A Gatherer can emit multiple `R` values during a single integration, emit no values during that step, or wait until `finisher()` to emit results. Therefore, `R` should not be understood as the return type of a single `integrator` invocation; `integrator` controls emitting zero, one, or multiple `R` elements.

The `textLength()` example has `T = String`, `A = Void`, `R = Integer`. The `runningTotal()` example has `T = Integer`, `A = long[]`, `R = Long`. Both examples show that the input type, state type, and output type are independent of one another.

A built-in Gatherer also clearly demonstrates the role of `R`. `Gatherers.windowFixed(3)` takes individual `Integer` elements and emits windows of type `List<Integer>`:

```java
Gatherer<Integer, ?, List<Integer>> windows = Gatherers.windowFixed(3);

List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5)
    .gather(windows)
    .toList();

// [[1, 2, 3], [4, 5]]
```

The internal state type of the built-in Gatherer is hidden with `?`; the output type is still explicitly shown as `List<Integer>`.

## 4. How the three type parameters connect to the four Gatherer functions

A Gatherer is described by four functions. They work together to manage state and data flow:

| Function | Function type | Role |
| --- | --- | --- |
| `initializer()` | `Supplier<A>` | Creates the initial state. |
| `integrator()` | `Integrator<A, T, R>` | Receives state `A`, an element `T`, and downstream; updates state or emits `R` elements. |
| `combiner()` | `BinaryOperator<A>` | Combines two `A` states into one `A` state during parallel processing. |
| `finisher()` | `BiConsumer<A, Downstream<? super R>>` | Performs the final action, optionally emitting additional `R` elements after input ends. |

Sequential processing flow can be visualized as follows:

1. `initializer()` creates a state `A`.
2. For each element `T`, `integrator()` receives the state and that element. It can update `A`, send one or more `R` elements downstream, or send nothing.
3. When upstream ends, `finisher()` can use the final state to emit additional `R` elements.

`combiner()` is used when the Gatherer supports parallel processing. The runtime can split the input into partitions, create separate state for each partition, integrate data, and then combine the states before finishing. Therefore, the combiner must genuinely merge intermediate results according to the semantics of the transformation. If a correct combining operation cannot be defined, use a sequential Gatherer.

### Example with combiner and finisher

The following Gatherer finds the maximum value and emits only a single element once all input has been processed. The `MaxState` state stores the largest value seen so far. The combiner merges two states by taking the larger value; the finisher emits the final result.

```java
static final class MaxState {
    boolean hasValue;
    int value;

    void accept(int candidate) {
        if (!hasValue || candidate > value) {
            hasValue = true;
            value = candidate;
        }
    }
}

static Gatherer<Integer, MaxState, Integer> maximumOnce() {
    return Gatherer.of(
        MaxState::new,
        (state, value, downstream) -> {
            state.accept(value);
            return true;
        },
        (left, right) -> {
            if (right.hasValue) {
                left.accept(right.value);
            }
            return left;
        },
        (state, downstream) -> {
            if (state.hasValue) {
                downstream.push(state.value);
            }
        }
    );
}

List<Integer> maximum = Stream.of(3, 8, 2, 7)
    .parallel()
    .gather(maximumOnce())
    .toList();

// [8]
```

In this example, `T` and `R` are both `Integer`, while `A` is `MaxState`. The integrator only updates state and does not emit results immediately. The combiner can merge two states because taking the maximum can be grouped in multiple ways and still yield the same result. The finisher emits one value after the states have been merged. If you only need to find the maximum value of a stream in a real application, `Stream.max` is usually a simpler choice; this example is meant to illustrate the roles of `A`, `combiner()`, and `finisher()`.

## 5. Distinguishing the two boolean values

`Integrator.integrate` and `Downstream.push` both return `boolean`, but they answer two different questions:

- `downstream.push(result)` returns `true` if downstream is still accepting elements; it returns `false` if downstream will accept no more elements.
- `integrate(state, element, downstream)` returns `true` if the Gatherer wants to continue receiving input elements; it returns `false` if the Gatherer wants to stop integrating.

For a Gatherer that can stop once downstream has enough data, it is usually best to return the result of `push` directly, as in the string transformation or running total examples. When the integrator returns `false`, the runtime treats it as if there are no more input elements to pass to that integrator. `Downstream.isRejecting()` indicates on a best-effort basis that the next step is already known not to want more data.

## 6. Choosing how to create a Gatherer

The factory methods make it clear whether a Gatherer is stateful and whether it supports parallel combining:

| Factory | Use case |
| --- | --- |
| `Gatherer.of(integrator)` | Stateless Gatherer, no separate finisher needed; can run in parallel. |
| `Gatherer.of(integrator, finisher)` | Stateless Gatherer that needs a final action; can run in parallel. |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Stateful Gatherer that can define how to combine states to support parallelism. |
| `Gatherer.ofSequential(initializer, integrator)` | Stateful Gatherer, processed sequentially, no separate finisher needed. |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Stateful Gatherer, processed sequentially, needs a final action. |

Overloads without a finisher use the default finisher, which performs no additional action at the end of the stream. Sequential overloads use the default combiner, indicating that the Gatherer is evaluated only sequentially.

## 7. Common design mistakes

- **Using `R` as the state type:** `R` is the element type emitted downstream; data remembered between integrations belongs in `A`.
- **Assuming one `T` always produces exactly one `R`:** an integrator can emit zero, one, or multiple results, and the finisher can also emit results.
- **Sharing state across runs:** create state via `initializer()` instead of placing mutable data in a `static` variable or sharing it across pipelines. In parallel execution, each partition needs its own state.
- **Providing an incorrect combiner:** a combiner must merge two intermediate states without corrupting the result. Do not add a combiner just to enable parallelism if the transformation depends on order.
- **Retaining `state` or `downstream`:** do not store these references for use outside the duration of the corresponding callback invocation. A Gatherer must not retain or share them across threads.
- **Confusing the meaning of the `boolean` values:** the result of `push` tells whether downstream still accepts data; the result of `integrate` tells whether the Gatherer still wants to receive input.

When chaining Gatherers with `andThen`, the output type `R` of the preceding Gatherer becomes the input type that the following Gatherer must accept. The state type of each Gatherer remains independent and can be hidden with `?`.

## Conclusion

When reading `Gatherer<T, A, R>`, identify in turn the incoming data (`T`), the information that must be kept between processing steps (`A`), and the outgoing data (`R`). Then choose how to initialize state, integrate elements, combine states, and finish so that they match the ordering and parallelism capabilities of the transformation. This distinction helps you design Gatherers with clear types and avoid confusing internal state with the resulting stream's data.

## References

- [Gatherer — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Downstream — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Gatherers — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html)
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
