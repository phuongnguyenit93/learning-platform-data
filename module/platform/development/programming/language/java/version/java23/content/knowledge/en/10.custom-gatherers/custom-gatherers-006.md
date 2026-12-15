# Custom Gatherers

## Combiner and Conditions for Parallel State Merging

`Gatherer<T, A, R>` can process a stream in parallel when the gatherer provides a **combiner capable of correctly merging two independently accumulated states**. In a parallel pipeline, Java splits the input into partitions, creates separate state for each partition, runs the integrator on each part, and then uses the combiner to merge the states before calling the finisher.

The Gatherer API has been stable since **Java 24** via [JEP 485](https://openjdk.org/jeps/485). Therefore, the examples in this article work on JDK 24 and later, including Java 27, without enabling preview flags. Java 22 and 23 were only preview milestones in its development history; do not use preview flags from those versions for current projects.

### Four Components of a Gatherer

A gatherer has three type parameters:

- `T`: input element type.
- `A`: internal state type used to remember data between integrations.
- `R`: element type emitted downstream.

Four functions cooperate to perform the transformation:

| Component | Function type | Responsibility |
|---|---|---|
| `initializer` | `Supplier<A>` | Creates a new state for a single evaluation or a single partition. |
| `integrator` | `Gatherer.Integrator<A, T, R>` | Receives state and an input element, updates state, and may emit results via `Downstream`. |
| `combiner` | `BinaryOperator<A>` | Merges two independently processed states into one state. |
| `finisher` | `BiConsumer<A, Downstream<? super R>>` | Performs the final step and may emit additional results when upstream finishes. |

Not every gatherer needs all four functions. A stateless gatherer can use a factory method accepting only an integrator; a sequential-only gatherer can use `Gatherer.ofSequential(...)`. For a stateful gatherer, initializer and integrator are foundational; the combiner determines whether work can be split in parallel; the finisher is only needed when state must be processed after the last element.

### How Does Combiner Enable Parallel Processing?

If no custom combiner is provided, `Gatherer` uses `Gatherer.defaultCombiner()`. This default combiner marks the gatherer as sequential-only. Therefore, calling `.parallel()` on a stream **does not automatically turn a sequential gatherer into a parallel gatherer**.

When a custom combiner is present, the library can process the pipeline through the following conceptual steps:

1. Split the input source into partitions.
2. Call `initializer` to create an independent state for each partition.
3. Run `integrator` on the elements belonging to each corresponding partition.
4. Once two partitions finish integrating, call `combiner` to merge their states.
5. Continue combining intermediate states if there are more partitions.
6. Call `finisher` on the final merged state to emit the final results.

Thus, a combiner does not receive two regular input elements. It receives **two independently accumulated states**, typically two distinct mutable objects created by the initializer.

### Conditions for a Correct Combiner

A combiner is only useful if the merged result is equivalent to processing all elements sequentially according to the gatherer's exact semantics. Check the following conditions:

**1. Each partition must have its own state.**

If `A` is a mutable state, the initializer must create a new object each time it is called. Do not return the same `ArrayList`, `HashMap`, `StringBuilder`, or shared mutable object across multiple partitions. The integrator modifies only the state passed into that call; do not store state in static variables or a shared mutable area.

**2. The combiner must preserve enough information to merge two data segments.**

Each partition's state must store enough data for the combiner to produce a state equivalent to processing both input segments sequentially. If state keeps only an insufficient intermediate value, merging can be wrong.

For example, you cannot compute an overall average by averaging two partition averages if the partitions have different numbers of elements. Keep both `sum` and `count`, add each field when combining, and compute `sum / count` only in the finisher.

**3. Merging must work associatively across any grouping.**

The library may build different combination trees depending on how the source is split. Therefore, the combiner must be semantically *associative*: merging `(a with b)` and then with `c` must yield the same result as merging `a` with `(b with c)`. If the result changes depending on how partitions are grouped, a parallel pipeline may return a different result from a sequential pipeline.

**4. Preserve order if the transformation depends on encounter order.**

For ordered streams, the combiner must merge the left part's state before the right part's state. For example, string concatenation must yield `left + right`, not `right + left`. If the operation does not depend on order, such as summation or finding a maximum, merge order may not affect the result.

**5. Handle empty states.**

An initial state representing a partition with no elements must combine properly with a state from a partition that has data. For addition, `0` is the identity state; for string concatenation, the empty string is the identity. If state uses sentinels or more complex structures, the combiner must explicitly handle the case where one side has accumulated no elements.

**6. Do not rely on side effects or execution order across partitions.**

Partitions may be processed on different threads. Do not use `integrator` to update an external variable without appropriate synchronization; even with synchronization, side effects do not automatically become part of the gatherer's result. Put accumulated data inside the state and let the combiner merge states.

### Example: Summing Squares per Partition

The following example creates a gatherer that accepts `Integer`, accumulates the sum of squares into a `long[]` state, and emits a single `Long` value upon completion.

```java
import java.util.stream.Gatherer;
import java.util.stream.IntStream;

public class ParallelGathererExample {

    static Gatherer<Integer, long[], Long> sumSquares() {
        return Gatherer.of(
            // Initializer: each partition gets its own array.
            () -> new long[1],

            // Integrator: add the element's square to the partition's state.
            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                state[0] += (long) value * value;
                return true;
            }),

            // Combiner: add the right state into the left state.
            (left, right) -> {
                left[0] += right[0];
                return left;
            },

            // Finisher: emit a single aggregated result.
            (state, downstream) -> {
                downstream.push(state[0]);
            }
        );
    }

    public static void main(String[] args) {
        long result = IntStream.rangeClosed(1, 4)
            .boxed()
            .parallel()
            .gather(sumSquares())
            .findFirst()
            .orElseThrow();

        System.out.println(result);
    }
}
```

Output:

```text
30
```

The elements `1, 2, 3, 4` are transformed into `1, 4, 9, 16`. Each partition computes its own partial sum. The combiner adds the partial sums together; the final result is `1 + 4 + 9 + 16 = 30`.

Addition is associative and order-independent, so how partitions are split does not alter the result. `left` and `right` are two separate states; the combiner updates `left` and returns it. Under the Gatherer contract, a state passed to the combiner will never be passed back to the integrator.

### Example of Order-Preserving State Merging

Not every merge is order-independent. If a gatherer accumulates strings, the combiner must append the left state before the right state:

```java
static Gatherer<String, StringBuilder, String> joinInOrder() {
    return Gatherer.of(
        StringBuilder::new,
        Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
            state.append(element);
            return true;
        }),
        (left, right) -> {
            left.append(right);
            return left;
        },
        (state, downstream) -> {
            downstream.push(state.toString());
        }
    );
}
```

For a stream with encounter order `A, B, C, D`, the result must be `ABCD` even when processed across multiple partitions. A combiner that swaps the two states would produce out-of-order output. String concatenation is associative, though not commutative: `AB` differs from `BA`.

### Example of an Incorrect Combiner: Average of Averages

Suppose one partition contains two values `10, 20`, and the other contains `100`. The average of the first partition is `15`, and the second is `100`. Averaging those two results yields `57.5`, whereas the average of all three elements is `130 / 3`, approximately `43.33`.

The problem is that each average value does not store the count of elements that produced it. The proper state must retain both sum and count:

```java
static final class AverageState {
    long sum;
    long count;
}

static Gatherer<Integer, AverageState, Double> average() {
    return Gatherer.of(
        AverageState::new,
        Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
            state.sum += value;
            state.count++;
            return true;
        }),
        (left, right) -> {
            left.sum += right.sum;
            left.count += right.count;
            return left;
        },
        (state, downstream) -> {
            if (state.count != 0) {
                downstream.push((double) state.sum / state.count);
            }
        }
    );
}
```

The combine step adds `sum` and `count`, both of which are associative. The finisher computes the average only after all states have been merged. For an empty stream, the finisher emits no result, so a downstream like `findFirst()` receives `Optional.empty()`.

### `of(...)`, `ofSequential(...)`, and Default Combiner

There are two commonly used factory methods when creating a stateful gatherer:

| Factory | Processing capability | When to use |
|---|---|---|
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Parallelizable | There is a semantically valid way to merge partition states. |
| `Gatherer.ofSequential(...)` | Sequential only | State depends on order and cannot be safely merged. Has overloads taking initializer, integrator, and optionally finisher. |

If you implement `Gatherer` directly without overriding `combiner()`, the implementation uses `defaultCombiner()`, meaning it runs sequentially only. For a stateful gatherer with no valid merge strategy, use one of the `Gatherer.ofSequential(initializer, integrator)` or `Gatherer.ofSequential(initializer, integrator, finisher)` overloads. `Gatherer.of(initializer, integrator, combiner, finisher)` is the overload for when a custom combiner is provided.

Stateless gatherers can use `Gatherer.of(integrator)` or the overload with a finisher; these factories create stateless gatherers that can process in parallel without needing state merging. They are separate overloads from the stateful factories because their state parameter is `Void`.

### Short-Circuiting and `Integrator.ofGreedy`

`integrator` returns a `boolean`:

- `true`: the gatherer wants to keep receiving input elements.
- `false`: the gatherer short-circuits and wants no more elements.

If the integrator may stop on its own based on the data, use `Gatherer.Integrator.of(...)`. If the integrator always processes all provided input and never initiates short-circuiting itself, use `Gatherer.Integrator.ofGreedy(...)` to communicate this to the library and enable optimizations.

When processing in parallel, a later partition may have already processed downstream elements before an earlier partition signals a stop. If an earlier partition short-circuits, outputs and states belonging to later data segments may be discarded. Therefore, do not place irreversible side effects inside an integrator and do not rely on how many times the integrator is called when a stream runs in parallel.

### Gatherer Has No `CONCURRENT` or `UNORDERED` Characteristics

`Collector` has `Collector.Characteristics.CONCURRENT` and `UNORDERED`, whereas `Gatherer` does not declare these two characteristics. Gatherer's parallel model relies on **private state per partition followed by merging via a combiner**. Providing a combiner must never be interpreted as allowing multiple threads to concurrently mutate the same state.

If you need to run independent mapping tasks concurrently, consider the built-in `Gatherers.mapConcurrent(maxConcurrency, mapper)`. That is a dedicated gatherer for executing a mapper with bounded concurrency; it does not replace a combiner for custom stateful accumulation.

### Cost and When to Use Parallel

Having a combiner only makes a gatherer eligible for parallel processing; it does not guarantee faster execution. Splitting the source, allocating states, and merging states all incur overhead. If each element requires only a tiny computation or the source splits poorly, sequential execution may be more efficient.

Consider parallel execution when:

- The data source splits efficiently into partitions.
- Work inside the integrator is substantial enough to offset coordination overhead.
- Each partition's state is relatively small.
- The combiner is lightweight, allocates little, and does not re-traverse all processed data.
- Combiner results have been tested across various partition splits, including empty or very small partitions.

If you cannot prove the combiner preserves semantics, use a sequential gatherer. Do not add a combiner just so `.parallel()` takes effect.

### History and Current Status

| JDK | JEP | Status |
|---|---|---|
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | First preview of Stream Gatherers. |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Second preview. |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | API finalized and became a stable feature. |
| Java 25–27 | Java SE API | `Gatherer`, `Gatherer.of`, `Gatherer.ofSequential`, and `Stream.gather` remain stable APIs; no preview flags needed. |

### Compiling and Running

The examples in this article use the stable API available since Java 24. They can be compiled on JDK 24 or later without enabling preview:

```bash
javac --release 24 ParallelGathererExample.java
java ParallelGathererExample
```

If using JDK 27, replace `24` with `27` to compile against the JDK 27 language level and API. `Gatherer` belongs to module `java.base`, so no extra module flags are needed.

### References

- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Integrator.Greedy — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html)
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Stream.gather — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473)
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461)
