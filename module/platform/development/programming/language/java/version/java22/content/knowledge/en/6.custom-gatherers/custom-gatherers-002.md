# Initializer, Integrator, Combiner, and Finisher in the Processing Lifecycle

`Gatherer` is an intermediate operation of the Stream API that enables building stateful stream transformations capable of emitting multiple results per input element. A custom Gatherer is typically described by four functions: `initializer`, `integrator`, `combiner`, and `finisher`. These four functions work together to create state, process elements, combine states during parallel execution, and finalize results.

Gatherers first appeared as a preview feature in Java 22 via JEP 461, continued in preview in Java 23 via JEP 473, and became an official API starting in Java 24 via JEP 485. This article uses the stable API from Java 24 onward, suited for modern Java; the examples do not require `--enable-preview`.

## 1. Lifecycle of a Gatherer

A Gatherer transforms elements of type `T` from an input stream into elements of type `R` in an output stream. If the transformation needs to remember data between processing steps, it uses intermediate state of type `A`.

```text
                 initializer()
                       |
                       v
                state of type A
                       |
                       v
 input T ---> integrator(state, T, downstream)
                       |
               +-------+-------+
               |               |
          push output R    update state A
               |               |
               +-------<-------+
                       |
          end of input / early stop
                       |
             combiner(state, state)
                 (if parallel)
                       |
                       v
              finisher(state, downstream)
                       |
                       v
                output of type R
```

In sequential processing, you can picture one state being initialized, receiving elements one by one via the integrator, and then being passed to the finisher. During parallel processing, the library may split the input into independent partitions. Each partition has its own state; after integration completes, the states are merged using the combiner before being finalized by the finisher.

| Component | Responsibility | When it is used |
| --- | --- | --- |
| `initializer()` | Creates a new intermediate state of type `A`. | When starting an evaluation or a partition that needs state. |
| `integrator()` | Receives state and an input `T`, updates state or sends output `R` downstream. | For each input element until input runs out or the integrator requests to stop. |
| `combiner()` | Merges two states from two partitions into one state. | When the Gatherer is evaluated in parallel. |
| `finisher()` | Performs final work, optionally emitting additional output from state. | After upstream completes; in parallel, after states have been combined. |

These functions can be supplied through the `Gatherer.of(...)` or `Gatherer.ofSequential(...)` factories. Not every Gatherer needs all four custom functions: the default functions express that the transformation needs no state, does not support parallelism, or has no separate finishing step.

## 2. Initializer: creating state for an evaluation

`initializer()` returns a `Supplier<A>`, used to create the state that the integrator will read and update. State can be a mutable object such as an `ArrayList`, a counter, a statistical accumulator, or a specialized data structure.

For example, a Gatherer that computes the sum and count of elements can use a simple state:

```java
static final class AverageState {
    long count;
    long sum;
}

static Gatherer<Integer, AverageState, Double> average() {
    return Gatherer.of(
            AverageState::new,
            (state, value, downstream) -> {
                state.count++;
                state.sum += value;
                return true;
            },
            (left, right) -> {
                left.count += right.count;
                left.sum += right.sum;
                return left;
            },
            (state, downstream) -> {
                if (state.count > 0) {
                    downstream.push((double) state.sum / state.count);
                }
            }
    );
}
```

In this example, `AverageState::new` creates a new state. For a sequential stream, the Gatherer needs one state for the evaluation. For a parallel stream, each partition is processed independently and needs its own state so that integrators do not concurrently mutate the same mutable object.

Do not create the state once outside and return the same object on every initializer call:

```java
import java.util.function.Supplier;

// Avoid: every call returns the same mutable object.
AverageState shared = new AverageState();
Supplier<AverageState> unsafeInitializer = () -> shared;
```

Always create a new state inside the initializer. Do not store state in a shared field of the Gatherer, do not let state escape the callback lifecycle, and do not share state across partitions.

### 2.1. When state is not needed

If each element can be processed independently without remembering prior data, use the stateless form. You can create a Gatherer from just an integrator:

```java
import java.util.Locale;

static Gatherer<String, ?, String> uppercase() {
    return Gatherer.of((state, value, downstream) ->
            downstream.push(value.toUpperCase(Locale.ROOT))
    );
}
```

This factory uses state type `Void` and the default initializer. There is no need to create an empty state object yourself. This is the appropriate form for stateless transformations; if the transformation is simply a one-to-one mapping, `Stream.map(...)` is usually simpler.

## 3. Integrator: processing each element and controlling flow

`integrator()` returns a `Gatherer.Integrator<A,T,R>`. The `integrate` method takes three arguments:

- `state`: the current state created by the initializer or combiner.
- `element`: the next `T` element from upstream.
- `downstream`: the object representing the next stage in the pipeline, receiving outputs of type `R`.

An integrator can update state, emit zero results, one result, or multiple results for a single input. Therefore, a Gatherer can perform transformations that are difficult to express with simple `map`, `filter`, or `flatMap`.

The example below emits only even numbers:

```java
static Gatherer<Integer, ?, Integer> evenNumbers() {
    return Gatherer.of((state, value, downstream) -> {
        if (value % 2 != 0) {
            return true; // Skip this element, continue reading input.
        }

        return downstream.push(value);
    });
}
```

The return value of the integrator is `boolean`:

- `true`: the Gatherer can continue receiving the next element.
- `false`: the integrator does not want to receive any more elements; the library treats it as if there are no more elements to pass to the integrator.

`downstream.push(output)` also returns a `boolean`. `true` indicates that downstream can still accept further output; `false` indicates that downstream will accept no more elements. If the integrator cannot continue when downstream rejects output, propagate that status by returning `false`, as in the example above.

`downstream.isRejecting()` indicates on a best-effort basis that downstream already knows for certain it does not want more elements. For the same `Downstream` instance, once this method returns `true`, it should not return `false` on subsequent calls. This is a signal to avoid performing unnecessary work, not a guarantee that downstream can always predict rejection in advance.

### 3.1. One input can produce multiple outputs

An integrator is not limited to a single `push` call per input. For example, each integer can produce both its original value and its square:

```java
static Gatherer<Integer, ?, Integer> originalAndSquare() {
    return Gatherer.of((state, value, downstream) ->
            downstream.push(value)
                    && downstream.push(value * value)
    );
}
```

If downstream rejects the first output, the `&&` expression short-circuits and the integrator returns `false`. If downstream accepts the first output but rejects the second, the integrator also returns `false`. This propagates the stop signal upstream.

### 3.2. When to use `Integrator.Greedy`?

If an integrator never decides to stop early on its own and always consumes input until downstream rejects, that contract can be expressed with `Gatherer.Integrator.Greedy`. This information helps the library optimize because it knows the integrator does not short-circuit on its own.

```java
static Gatherer<Integer, ?, Integer> increment() {
    Gatherer.Integrator.Greedy<Void, Integer, Integer> integrator =
            Gatherer.Integrator.ofGreedy(
                    (state, value, downstream) -> downstream.push(value + 1)
            );

    return Gatherer.of(integrator);
}
```

Declare an integrator as greedy only when it truly consumes all input passed to it, except when downstream does not want any more output. If the integrator has its own stopping condition, use a regular `Integrator` and return `false` at the right time.

## 4. Combiner: merging state during parallel processing

`combiner()` returns a `BinaryOperator<A>`, taking two states and producing one combined state. This is the part that determines whether a Gatherer can be evaluated in parallel or only sequentially.

When a stream runs in parallel, the library can split the input into partitions. Each partition has its own state, and the integrator processes elements within that partition. When two partitions finish, the combiner receives the two corresponding states and merges them. Subsequent merges can combine multiple partitions into a final state.

The example in the initializer section uses `AverageState`. The combiner adds `count` and `sum` from the right state into the left state and returns the merged state:

```java
(left, right) -> {
    left.count += right.count;
    left.sum += right.sum;
    return left;
}
```

Once two states have been passed to the combiner, they are never passed back to the integrator. The state returned by the combiner may be merged further with another state or passed to the finisher.

### 4.1. Conditions for a correct combiner

The combiner must preserve the semantics of the transformation when combining results from partitions. If the operation depends on encounter order, the states must be merged in a way that preserves that order. You cannot arbitrarily concatenate or add two states if doing so would produce a different result from sequential processing.

For aggregating counts and sums like `AverageState`, merging is associative, so partition states can be combined. For transformations that need to remember boundaries between adjacent elements, state and combiner must be designed more carefully.

Do not use a shared mutable variable inside the integrator as a substitute for a combiner. Doing so creates data races between threads and breaks partition independence.

### 4.2. No combiner means sequential-only processing

If a Gatherer does not provide a custom combiner, it uses `Gatherer.defaultCombiner()` by default. The default combiner marks the Gatherer as sequential-only.

When you know upfront that a transformation cannot combine states properly, declare that intent explicitly with `Gatherer.ofSequential(...)`:

```java
static Gatherer<Integer, List<Integer>, List<Integer>> fixedWindows(int size) {
    if (size <= 0) {
        throw new IllegalArgumentException("size must be positive");
    }

    return Gatherer.ofSequential(
            ArrayList::new,
            (buffer, value, downstream) -> {
                buffer.add(value);

                if (buffer.size() == size) {
                    List<Integer> window = List.copyOf(buffer);
                    buffer.clear();
                    return downstream.push(window);
                }

                return true;
            },
            (buffer, downstream) -> {
                if (!buffer.isEmpty()) {
                    downstream.push(List.copyOf(buffer));
                }
            }
    );
}
```

The Gatherer above holds elements forming a window in `buffer`. Once `size` elements are collected, the integrator sends an immutable copy downstream and clears the buffer. If the stream ends while the buffer is not yet full, the finisher sends the last window with fewer elements.

Windowing depends on element order and group boundaries. There is no combiner designed to merge partition buffers while preserving exact sequential windows, so the example chooses `ofSequential`. Calling this Gatherer on a parallel stream does not turn it into parallel processing.

## 5. Finisher: finalizing state and emitting final results

`finisher()` receives the final state and downstream. The finisher runs after the Gatherer has processed all input; in parallel processing, the finisher receives the state after partitions have been combined.

The finisher is commonly used to:

- Emit buffered data that has not yet met the condition to be emitted in the integrator.
- Produce a final aggregate result from state, such as sum, average, min/max, or a report.
- Package state into one or more final outputs.
- Perform a finishing step that can only be done once it is known no more input will arrive.

For example, in the `average()` Gatherer, the average is emitted only after all input has been read:

```java
(state, downstream) -> {
    if (state.count > 0) {
        downstream.push((double) state.sum / state.count);
    }
}
```

If the input is empty, the state has `count == 0`, so no result is emitted. Choosing whether to emit a default value, `OptionalDouble`, or no output is a Gatherer design decision.

The finisher has type `BiConsumer<A, Downstream<? super R>>`, so it does not return a result directly via `return`. It emits results using `downstream.push(...)`. The finisher must not retain the state or downstream for use after the callback finishes.

If no final action is needed, the Gatherer uses `Gatherer.defaultFinisher()`. The default finisher indicates that the Gatherer has no end-of-stream hook; the library may skip calling it.

## 6. Complete example: statistical summary with all four components

The example below creates a Gatherer that accepts `Double` values and computes count, sum, minimum, maximum, and average. The result is emitted exactly once in the finisher. Because it has a combiner that can merge per-partition statistics, the Gatherer can run on a parallel stream.

```java
import java.util.DoubleSummaryStatistics;
import java.util.List;
import java.util.stream.Gatherer;

record Summary(long count, double sum, double min,
               double max, double average) { }

static Gatherer<Double, DoubleSummaryStatistics, Summary> summarize() {
    return Gatherer.of(
            // 1. Initializer: create separate state for each evaluation/partition.
            DoubleSummaryStatistics::new,

            // 2. Integrator: feed each input into the state.
            (stats, value, downstream) -> {
                stats.accept(value);
                return true;
            },

            // 3. Combiner: merge statistics from two partitions.
            (left, right) -> {
                left.combine(right);
                return left;
            },

            // 4. Finisher: emit the final aggregated result.
            (stats, downstream) -> {
                if (stats.getCount() > 0) {
                    downstream.push(new Summary(
                            stats.getCount(),
                            stats.getSum(),
                            stats.getMin(),
                            stats.getMax(),
                            stats.getAverage()
                    ));
                }
            }
    );
}

public static void main(String[] args) {
    List<Double> values = List.of(2.0, 4.0, 6.0, 8.0);

    List<Summary> summaries = values.parallelStream()
            .gather(summarize())
            .toList();

    System.out.println(summaries);
}
```

The result is a list containing one `Summary` with `count = 4`, `sum = 20`, `min = 2`, `max = 8`, and `average = 5`. The stream is allowed to process partitions independently, then combine the `DoubleSummaryStatistics` instances before the finisher creates `Summary`.

`parallelStream()` only allows the pipeline to be evaluated in parallel; it does not guarantee that every Gatherer will run in parallel or run faster. For small datasets or expensive combiners, sequential processing may be more efficient.

## 7. Lifecycle rules to follow

### 7.1. State belongs to a single evaluation

State is created by the initializer or combiner. Do not create state yourself and inject it into the integrator, combiner, or finisher from another source. The library passes state through callbacks according to the Gatherer contract.

Once a state has been passed to the combiner or finisher, that state will not be passed back to the integrator. Therefore, do not continue updating an old state after it has been combined or finished.

### 7.2. Do not retain references to state or downstream

Do not capture, retain, or expose references to state or `Gatherer.Downstream` beyond the duration of the callback that receives them. Do not pass these references to another thread. If you need to keep data for later use, copy the necessary values into an application-owned structure, adhering to your application's memory safety and synchronization rules.

### 7.3. Short-circuiting may affect other partitions

When an integrator returns `false`, the library considers that no more input needs to be passed to that integrator. In parallel evaluation, some later partitions may already have been processed before the stopping condition is detected in an earlier partition. Output and state from data after the stopping point may be discarded.

Therefore, avoid placing irreversible side effects inside the integrator of a parallel Gatherer, such as writing files or sending transactions to an external system. Prefer processing data in state and emitting output via downstream.

### 7.4. Use Greedy only when not self-short-circuiting

`Gatherer.Integrator.Greedy` indicates that the integrator never initiates short-circuiting itself; it can only relay the signal that downstream will accept no more elements. When an integrator has a stopping condition based on state or input, use a regular `Integrator`.

### 7.5. Accessor functions must be semantically stable

Calls to `initializer()`, `integrator()`, `combiner()`, and `finisher()` must provide semantically equivalent functions. Do not let results depend on how many times or in what order the accessors are called.

## 8. Choosing the right factory

| Factory | When to use | Execution capability |
| --- | --- | --- |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Stateful Gatherer that can combine state properly. | Parallelizable. |
| `Gatherer.of(integrator)` | Stateless Gatherer, no separate finisher needed. | Parallelizable. |
| `Gatherer.of(integrator, finisher)` | Stateless Gatherer that needs a final action. | Parallelizable. |
| `Gatherer.ofSequential(initializer, integrator)` | Stateful Gatherer with no valid way to combine state. | Sequential only. |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Stateful Gatherer that needs a finisher and runs only sequentially. | Sequential only. |

If a transformation already exists in the Stream API, prefer standard operations such as `map`, `filter`, `flatMap`, `mapMulti`, `distinct`, or `sorted`. If you need common windowing or scanning, check the built-in factories in `Gatherers` before writing your own. A custom Gatherer is appropriate when a transformation needs custom state or output-emission rules that built-in operations do not express well.

## Key Takeaways

- `initializer` creates a new state; in parallel execution, each partition is processed independently with its own state.
- `integrator` receives state and input, updates state or sends output via `downstream.push`; returns `false` to stop receiving input.
- `combiner` merges two states. If no custom combiner is provided, the Gatherer defaults to sequential-only processing.
- `finisher` receives the final state and can send additional output after upstream ends.
- `downstream.push` returns `false` when downstream accepts no more output; the integrator should propagate the stop signal upstream.
- State and downstream must not be retained after the callback or shared arbitrarily across threads.
- Stream Gatherers were previewed in Java 22 and 23 and became an official API starting in Java 24. Modern code uses the stable API without enabling preview.

## References

- [JEP 461: Stream Gatherers (Preview, JDK 22)](https://openjdk.org/jeps/461)
- [JEP 473: Stream Gatherers (Second Preview, JDK 23)](https://openjdk.org/jeps/473)
- [JEP 485: Stream Gatherers (Final, JDK 24)](https://openjdk.org/jeps/485)
- [Java SE 27 API — `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 27 API — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Java SE 27 API — `Gatherer.Integrator.Greedy`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html)
- [Oracle Core Libraries Guide — Stream Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html)
