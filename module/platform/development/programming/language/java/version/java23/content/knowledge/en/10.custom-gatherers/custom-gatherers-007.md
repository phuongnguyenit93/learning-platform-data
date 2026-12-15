# Creating Sequential or Combinable Gatherers

> Applicability: JDK 24 and later. Stream Gatherers were finalized under JEP 485 in Java 24. On JDK 25–27, `Gatherer`, `Stream.gather(...)`, and the factory methods on `Gatherer` are stable APIs requiring no `--enable-preview`.

`Gatherer<T, A, R>` is an application-defined intermediate operation for transforming an input stream into an output stream. It can emit zero, one, or many elements per input element; it can also maintain state across processing steps, buffer data before emitting results, or stop reading inputs once a condition is satisfied.

When built-in operations such as `map`, `filter`, `flatMap`, and `Gatherers` cannot express a domain rule, you can build a custom Gatherer. The first decision to make is whether the algorithm needs to read data with a single sequential state or can split inputs into parts and combine partial states accurately.

## 1. The Three Type Parameters of a Gatherer

The general declaration of the API is:

```java
Gatherer<T, A, R>
```

| Type | Meaning | Examples |
| --- | --- | --- |
| `T` | Input element type | `Order`, `Integer`, `String` |
| `A` | Intermediate state type managed by the Gatherer | `LastValue<T>`, `MaxState`, `ArrayList<T>` |
| `R` | Element type emitted to the next stage | `T`, `Integer`, `List<T>` |

For instance, a Gatherer that receives `Integer`, keeps the maximum value in a `MaxState`, and emits an `Integer` has the type `Gatherer<Integer, MaxState, Integer>`.

The state `A` is typically a separate mutable object per evaluation or per parallel partition. Never use a shared `static` variable to hold state across multiple Gatherer runs.

## 2. Four Functions That Make Up a Gatherer

A Gatherer is described by four functions. Depending on the problem, some functions can use defaults:

| Function | Function type | Responsibility |
| --- | --- | --- |
| `initializer()` | `Supplier<A>` | Creates the initial state |
| `integrator()` | `Integrator<A, T, R>` | Receives each input element, updates state, and may emit results downstream |
| `combiner()` | `BinaryOperator<A>` | Merges two states when the Gatherer is evaluated in parallel |
| `finisher()` | `BiConsumer<A, Downstream<? super R>>` | Performs the final step after all inputs are read; may emit additional results |

Sequential processing flow can be visualized as follows:

```text
initializer() -> state
                   |
input element -> integrator(state, element, downstream)
                   |             |
                   |             +-> downstream.push(result)
                   |
             repeat until input ends
                   |
finisher(state, downstream)
```

`Downstream` is the bridge to the next stage in the pipeline. Call `downstream.push(value)` to pass an element outward. The method returns `true` if downstream is still accepting more elements, and `false` if downstream has stopped accepting more.

`integrator` also returns a boolean. Return `true` to continue receiving input elements; return `false` to short-circuit and process no further inputs. When an integrator emits data, it should return the result of `downstream.push(...)` directly when it wants to stop immediately once downstream no longer needs data.

## 3. Creating a Sequential Gatherer with `ofSequential`

Use `Gatherer.ofSequential(...)` when the result for the current element depends on state accumulated from prior elements and there is no valid way to merge two independent states.

The following example removes consecutive duplicate elements. It keeps the first element of each run of identical values, while still preserving a value if it reappears after a different value:

```java
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class SequentialGathererDemo {
    private static final class LastValue<T> {
        private boolean hasValue;
        private T value;
    }

    static <T> Gatherer<T, LastValue<T>, T> distinctAdjacent() {
        return Gatherer.ofSequential(
                LastValue::new,
                Gatherer.Integrator.of((state, element, downstream) -> {
                    boolean emit = !state.hasValue
                            || !Objects.equals(state.value, element);

                    state.hasValue = true;
                    state.value = element;

                    return !emit || downstream.push(element);
                })
        );
    }

    public static void main(String[] args) {
        var result = Stream.of("A", "A", "B", "A", "A", "C", "C")
                .gather(distinctAdjacent())
                .toList();

        System.out.println(result);
    }
}
```

Output:

```text
[A, B, A, C]
```

`LastValue` stores the most recent value and a flag indicating whether any element has been read yet. This flag is necessary because `null` can also be a valid element; comparing only against a default `null` would fail to distinguish the initial state from an actual `null` element.

`ofSequential(initializer, integrator)` automatically uses `defaultCombiner()`. That marks the Gatherer as sequential-only. Even if `.parallel()` is called on the input stream, this Gatherer is not split into multiple partitions for parallel execution because two partitions cannot know the previous partition's last element to deduplicate at the boundary.

If an action is needed after reading all inputs, use the overload with a `finisher`:

```java
// Overload pattern: State and integrator are specific to the problem's implementation.
Gatherer.ofSequential(
        State::new,
        integrator,
        (state, downstream) -> {
            if (state.hasPendingValue) {
                downstream.push(state.pendingValue);
            }
        }
);
```

A finisher is suitable when a Gatherer needs to hold back the last element, close an incomplete batch, or emit an aggregate result once the stream has finished reading.

## 4. Creating a Combinable Gatherer with `of`

A Gatherer can process in parallel when the algorithm can:

1. Create an independent state for each input partition.
2. Process each partition without accessing another partition's state.
3. Combine two completed states into a single state equivalent to processing the data in proper order.

Finding the maximum value is an example of a combinable problem. Each partition independently finds its local maximum; the combiner picks the maximum of the two local results.

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class CombinableGathererDemo {
    private static final class MaxState {
        private boolean hasValue;
        private int value;

        void accept(int candidate) {
            if (!hasValue || candidate > value) {
                hasValue = true;
                value = candidate;
            }
        }

        MaxState merge(MaxState other) {
            if (other.hasValue) {
                accept(other.value);
            }
            return this;
        }
    }

    static Gatherer<Integer, MaxState, Integer> maximum() {
        return Gatherer.<Integer, MaxState, Integer>of(
                MaxState::new,
                Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
                    state.accept(element);
                    return true;
                }),
                (left, right) -> left.merge(right),
                (state, downstream) -> {
                    if (state.hasValue) {
                        downstream.push(state.value);
                    }
                }
        );
    }

    public static void main(String[] args) {
        int largest = Stream.of(5, 4, 2, 1, 6, 12, 8, 9)
                .parallel()
                .gather(maximum())
                .findFirst()
                .orElseThrow();

        System.out.println(largest);
    }
}
```

Output:

```text
12
```

In this example:

- `initializer` creates a fresh `MaxState` for each execution or partition.
- `integrator` updates the maximum of the current partition. It does not emit intermediate results.
- `combiner` receives two accumulated states and merges them by taking the maximum. This merge is associative, so the result does not depend on how partitions are split.
- `finisher` emits the single maximum value after all states have been merged. If the stream is empty, no value is emitted.

`Gatherer.of(initializer, integrator, combiner, finisher)` creates a Gatherer capable of parallel evaluation. This does not force the runtime to use multiple threads in every case; it simply means the Gatherer supplies a combination rule so the library can split and merge work.

## 5. Conditions for a Correct Combiner

The combiner is the hardest part of designing a parallel Gatherer. You cannot arbitrarily merge two state objects and assume the result is correct. The combining function must preserve the semantics of the entire transformation.

So that the runtime can group merges into arbitrary tree structures while preserving the result, the combiner must be semantically associative:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Associativity lets the runtime combine partitions in different tree shapes without changing the outcome. For ordered data, the combiner receives the left state from the earlier input segment and the right state from the later input segment; if the algorithm is order-dependent, it must preserve the left/right roles. Not every problem requires commutativity, but you must not reverse two partitions if the result depends on encounter order.

For example, `max(left, right)` is both associative and commutative. String concatenation is associative but not commutative: `"ab" + "cd"` differs from `"cd" + "ab"`. For string concatenation, the combiner can still combine in parallel as long as it always appends the left part before the right part.

Problems that depend on ordered element history—such as adjacent deduplication, stateful parsing, or transition detection—may need to store boundary metadata to build a valid combiner. If you cannot prove that combining is equivalent to sequential processing, use `ofSequential(...)`.

## 6. Choosing the Right Factory Method

| Factory | State | Parallel capability | When to use |
| --- | --- | --- | --- |
| `Gatherer.ofSequential(integrator)` | Stateless (`Void`) | No | Sequential transformation, no finisher needed |
| `Gatherer.ofSequential(integrator, finisher)` | Stateless (`Void`) | No | Stateless, but needs a final action |
| `Gatherer.ofSequential(initializer, integrator)` | Stateful | No | Stateful, no valid combiner |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Stateful | No | Stateful and needs to emit results at the end |
| `Gatherer.of(integrator)` | Stateless (`Void`) | Yes | Stateless, can process each element independently |
| `Gatherer.of(integrator, finisher)` | Stateless (`Void`) | Yes | Stateless and needs a final action |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Stateful | Yes | Local state with a valid merge function |

For a Gatherer that needs no state, `Gatherer.of(integrator)` is a concise choice. Here is an example illustrating a transformation equivalent to `map`:

```java
static <T, R> Gatherer<T, ?, R> mapWithGatherer(
        java.util.function.Function<? super T, ? extends R> mapper) {
    return Gatherer.of(
            (unused, element, downstream) ->
                    downstream.push(mapper.apply(element))
    );
}
```

In practice, use `Stream.map(...)` for ordinary mapping. The example above only illustrates a stateless Gatherer; custom Gatherers are useful when you need an intermediate operation more complex than standard Stream operations.

Any captured `mapper` function must satisfy non-interference and must not depend on mutable state that changes while the pipeline runs. `Gatherer.of(integrator)` does not automatically make a lambda with side effects safe under parallel execution.

## 7. `Integrator.of` and `Integrator.ofGreedy`

Every integrator returns a boolean. Two factory methods clarify the contract:

- `Gatherer.Integrator.of(...)` is used when the integrator can proactively short-circuit by returning `false`.
- `Gatherer.Integrator.ofGreedy(...)` is used when the integrator always wants to keep reading input; it only forwards the signal that downstream no longer accepts elements. The runtime can rely on this property for optimizations because the integrator will not stop early on its own.

The maximum example earlier used `ofGreedy` because it must read the entire input to know the largest value. Conversely, a Gatherer searching for the first element matching a condition can emit the result and return `false` to stop early; that case uses `Integrator.of(...)`.

When an integrator emits an element, it must respect the return value of `downstream.push(...)`. If downstream returns `false`, it must not continue emitting further elements. `Downstream.isRejecting()` can be used as a hint to know whether the next stage has already rejected data, though it is a best-effort check; the return value of `push` remains the direct signal for the current emission.

## 8. Rules for Managing State and Downstream

To ensure a Gatherer works correctly in both sequential and parallel pipelines, follow these rules:

- Each call to `initializer` must create a fresh, independent state. Never return the same shared mutable object across multiple partitions.
- Do not store `state` or `downstream` references beyond the execution of the function that received them; do not pass them to another thread.
- Once a state has been passed to `combiner` or `finisher`, the runtime will never pass that state back to `integrator`.
- The combiner must return a valid merged state. After two states are combined, continue using only the resulting state.
- The finisher runs only after the Gatherer's input has been processed; it may emit additional results downstream.
- The `initializer()`, `integrator()`, `combiner()`, and `finisher()` methods must return functions with consistent semantics across calls.
- Do not use external side effects to pass data between partitions. Put necessary information into state and combiner.

A state does not need to be thread-safe if each partition owns its own state and the combiner runs only after two partitions finish accumulating. However, objects referenced inside the state still need proper management if shared externally.

## 9. Composing Gatherers with `andThen`

Gatherers can be chained into a larger Gatherer using `andThen(...)`. The output of the first Gatherer becomes the input to the second Gatherer:

```java
Gatherer<Integer, ?, Integer> increment =
        Gatherer.of(Gatherer.Integrator.ofGreedy(
                (unused, value, downstream) -> downstream.push(value + 1)
        ));

Gatherer<Integer, ?, String> toText =
        Gatherer.of(Gatherer.Integrator.ofGreedy(
                (unused, value, downstream) -> downstream.push("value=" + value)
        ));

Gatherer<Integer, ?, String> incrementThenText = increment.andThen(toText);

var result = Stream.of(1, 2, 3)
        .gather(incrementThenText)
        .toList();
```

The result is `[value=2, value=3, value=4]`. An equivalent way is two consecutive `gather(...)` calls. `andThen` is useful when you want to encapsulate a sequence of transformations into a reusable intermediate operation.

## 10. When Should You Create a Custom Gatherer?

Before writing a Gatherer, check whether the pipeline can be expressed using standard operations or built-in Gatherers:

- Use `map`, `filter`, `flatMap`, `mapMulti` for common transformations.
- Use `Gatherers.windowFixed`, `windowSliding`, `scan`, `fold`, or `mapConcurrent` if they already meet the requirement.
- Use `Gatherer.ofSequential(...)` when the algorithm has encounter-order-dependent state and no valid combiner.
- Use `Gatherer.of(...)` with a combiner when you can prove the state merge preserves result semantics.

Do not add a Gatherer merely to replace a simple `map` or `filter`. Custom Gatherers shine when you need to emit multiple elements from one input, group multiple inputs into a result, retain state between elements, short-circuit based on state, or create a reusable, composable transformation within a pipeline.

## 11. Status by Java Version

| JDK | JEP | Stream Gatherers Status |
| --- | --- | --- |
| 22 | [JEP 461](https://openjdk.org/jeps/461) | First preview |
| 23 | [JEP 473](https://openjdk.org/jeps/473) | Second preview |
| 24 | [JEP 485](https://openjdk.org/jeps/485) | Stable; API added to Java SE |
| 25–27 | — | Continues as a stable API |

Java 23 was the second preview of Stream Gatherers. Starting in JDK 24, `Gatherer`, `Gatherer.Integrator`, `Gatherer.Downstream`, `Stream.gather(...)`, and `Gatherers` are official APIs. Therefore, code targeting JDK 24 or later can use the examples in this article without the `--enable-preview` flag.

## References

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Stream — Java SE 27 API (`gather`)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [JDK 24 Release Notes — Stream Gatherers](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html)
