# Initializer Creates Private State for Each Computation

## Objectives

After this lesson, you will be able to:

- Explain the role of `initializer()` in a custom `Gatherer`.
- Distinguish between when a gatherer is created and when state is created during pipeline execution.
- Write a `Supplier` that returns fresh state for each pipeline evaluation.
- Understand why a parallel gatherer may need multiple states and a combiner.
- Avoid sharing mutable state across runs or across threads.

## Status of the Gatherer API

Stream Gatherers were introduced as a preview feature in JDK 22 via JEP 461 and continued in preview in JDK 23 via JEP 473. JEP 485 finalized the API in JDK 24. Since JDK 24, `Gatherer`, `Gatherer.of(...)`, `Gatherer.ofSequential(...)`, and `Stream.gather(...)` are stable APIs; code using these APIs does not require `--enable-preview`.

This lesson focuses on `initializer()` in a custom gatherer. It is essential when a transformation needs to remember processed data, such as a running total, element count, maximum element, or temporary buffer. The content applies to current JDKs with stable Stream Gatherers; examples follow the Java SE 27 API contract.

## `Gatherer<T, A, R>` and State `A`

A gatherer transforms an input stream into an output stream. The three type parameters describe:

| Parameter | Meaning |
|---|---|
| `T` | Input element type. |
| `A` | Intermediate state type used by the gatherer to track processing progress. This state can be mutable and is usually hidden from calling code. |
| `R` | Output element type. |

For example, `Gatherer<Integer, AverageState, Double>` accepts integers, stores the sum and count in `AverageState`, and emits the average as a `Double`.

A gatherer can be described by four cooperating functions:

| Component | Function type | Role |
|---|---|---|
| `initializer()` | `Supplier<A>` | Creates a new state for a single evaluation or a single partition. |
| `integrator()` | `Integrator<A, T, R>` | Receives the state and an element, updates the state, and may push results downstream. |
| `combiner()` | `BinaryOperator<A>` | Merges two states when the gatherer supports parallel processing. |
| `finisher()` | `BiConsumer<A, Downstream<? super R>>` | Performs the final step and may emit remaining results after inputs are exhausted. |

In this lesson, `initializer()` is the focus: it returns a `Supplier<A>`, meaning a function that can be invoked to obtain state. When state is mutable, the supplier must create a new object on each invocation, such as `AverageState::new` or `() -> new ArrayList<>()`.

The integrator receives three arguments: the current state, the input element, and `Downstream`. It can update the state and call `downstream.push(...)` to emit results. Returning `true` means it can continue receiving elements; `false` requests that the gatherer stop receiving further input.

## When Is the Initializer Called?

Creating a gatherer and attaching it to a stream does not mean the state has already been created. `gather(...)` is an intermediate operation, so the pipeline is evaluated when a terminal operation such as `toList()`, `forEach(...)`, or `count()` runs.

For sequential processing, the conceptual lifecycle of one evaluation is:

1. The terminal operation begins evaluating the pipeline.
2. The Stream implementation calls `initializer().get()` to obtain the initial state.
3. For each input element, `integrator()` receives the current state and updates it.
4. When inputs are exhausted, `finisher()` is called if the gatherer has a finishing step.
5. With an initializer that creates fresh state properly, the state from that evaluation is never reused for the next independent evaluation.

For parallel gatherers, partition states are merged after the integrator has finished processing each corresponding part. A state that has been passed to the combiner or finisher will not be passed back to the integrator.

```mermaid
flowchart TD
    A[Create Gatherer] --> B[Attach Gatherer to pipeline]
    B --> C[Terminal operation starts]
    C --> D[initializer.get creates fresh state]
    D --> E[Integrator updates state per element]
    E --> F{More elements?}
    F -->|Yes| E
    F -->|No| G[Finisher handles final part]
    G --> H[Evaluation ends]
```

Key takeaway: state is created when the pipeline executes, not when the gatherer factory method is called. Therefore, you can reuse the same `Gatherer` instance across multiple independent streams, and each evaluation will still have its own state.

## Example: Computing an Average with Per-Run State

Let's build a gatherer that accepts `Integer`, accumulates the sum and count, and emits the average at the end. State is created in the initializer:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class AverageGathererDemo {
    static final class AverageState {
        long sum;
        long count;
    }

    static Gatherer<Integer, AverageState, Double> average() {
        return Gatherer.ofSequential(
            AverageState::new,
            (state, element, downstream) -> {
                state.sum += element;
                state.count++;
                return true;
            },
            (state, downstream) -> {
                if (state.count > 0) {
                    downstream.push((double) state.sum / state.count);
                }
            }
        );
    }

    public static void main(String[] args) {
        Gatherer<Integer, AverageState, Double> average = average();

        var first = Stream.of(10, 20, 30)
                          .gather(average)
                          .toList();

        var second = Stream.of(2, 4)
                           .gather(average)
                           .toList();

        System.out.println(first);  // [20.0]
        System.out.println(second); // [3.0]
    }
}
```

`AverageState::new` is the initializer. Each time the framework needs state, the supplier invokes the constructor to create a new `AverageState`. The first evaluation has sum `60` and count `3`; the second starts with fresh state, having sum `6` and count `2`. If state were shared, the second result would be affected by the elements from the first run.

In this example:

- `AverageState` is the state type `A`.
- `AverageState::new` is the initializer `Supplier<A>`.
- The second lambda is the integrator: updates `sum`, `count`, and returns `true` to continue receiving inputs.
- The third lambda is the finisher: emits one result when the stream ends and there is at least one element.
- `ofSequential(...)` creates a sequential gatherer, which is appropriate because we have not provided a combiner to merge states.

For an empty stream, `count` remains 0 so the finisher emits no result; the resulting list is `[]`. In real applications, choose the sum type and guard against overflow based on the data domain. The example uses `long` for illustration, though the sum of a very large dataset could still exceed `long` range.

## Why Not Create State Outside the Initializer?

A common mistake is creating a mutable state when constructing the gatherer and letting every run share that same state:

```java
import java.util.function.Supplier;

// Avoid: every evaluation receives the same object.
AverageState shared = new AverageState();
Supplier<AverageState> unsafeInitializer = () -> shared;

// Prefer: each invocation creates a new state.
Supplier<AverageState> safeInitializer = AverageState::new;
```

The `unsafeInitializer` supplier does not actually initialize fresh state; it merely returns the same `shared` reference. If the gatherer is reused, data from the previous run remains in the state. If the gatherer runs in parallel, multiple partitions could access the same mutable object simultaneously, leading to race conditions and wrong results. `safeInitializer` invokes the constructor every time and returns independent state.

You do not need `synchronized` or `ThreadLocal` as a substitute for a proper initializer. State is explicitly passed to the integrator and managed by the Stream implementation according to the gatherer lifecycle.

## Initializer in Parallel Execution

The initializer is not necessarily called only once for an entire computation. When a gatherer has a combiner and the stream is processed in parallel, the library may split data into partitions. Each partition is processed with its own state, and intermediate states are later merged using the combiner.

```mermaid
flowchart TD
    A[Parallel Stream] --> B[Partition A]
    A --> C[Partition B]
    B --> D[Initializer creates state A]
    C --> E[Initializer creates state B]
    D --> F[Integrator processes partition A]
    E --> G[Integrator processes partition B]
    F --> H[Combiner merges two states]
    G --> H
    H --> I[Finisher]
    I --> J[Downstream]
```

The number of partitions and how many times the initializer is called are determined by how the library splits the data source. Do not write logic that depends on a specific invocation count, state creation order, or which thread executes the initializer. What matters is that each mutable state belongs strictly to one processing unit; the framework does not share that state across partitions while their integrators are running.

### Example: Parallel Accumulating Gatherer

Summation can merge partition results using addition. The example below uses `BigInteger` to avoid `long` range limits:

```java
import java.math.BigInteger;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ParallelTotalGathererDemo {
    static final class SumState {
        BigInteger total = BigInteger.ZERO;
    }

    static Gatherer<Integer, SumState, BigInteger> total() {
        return Gatherer.of(
            SumState::new,
            (state, element, downstream) -> {
                state.total = state.total.add(BigInteger.valueOf(element));
                return true;
            },
            (left, right) -> {
                left.total = left.total.add(right.total);
                return left;
            },
            (state, downstream) -> {
                downstream.push(state.total);
            }
        );
    }

    public static void main(String[] args) {
        var result = Stream.of(1, 2, 3, 4, 5, 6)
                           .parallel()
                           .gather(total())
                           .toList();

        System.out.println(result); // [21]
    }
}
```

`Gatherer.of(...)` accepts all four components. Each partition gets a `SumState` created by `SumState::new`. The integrator adds the element to that partition's state. The combiner adds the right state's total to the left state and returns the combined state. The finisher emits the final total downstream.

Merging must produce the correct result regardless of the partitioning scheme and combination order used by the framework. For big integer addition, `BigInteger.add` is associative, making it suitable for this example. For other computations, verify associativity and state mergeability before providing a combiner.

The actual number of states is not fixed; do not assume the stream has exactly two partitions as shown in the diagram. The diagram illustrates data flow, not a guarantee on thread count or initializer invocation count.

## Choosing `ofSequential` or `of`?

| Factory | Components to provide | Gatherer processing capability |
|---|---|---|
| `Gatherer.ofSequential(initializer, integrator)` | Initializer and integrator | Gatherer runs sequentially; use when state has no suitable way to merge. |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Adds finishing step | Gatherer runs sequentially and can emit a final result. |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | All four functions | Can process in parallel; combiner must merge states correctly. |

A gatherer with `defaultCombiner()` is evaluated only sequentially. Calling `.parallel()` on the stream does not automatically turn a sequential gatherer into a parallel one. Other stages in the pipeline may still be optimized by the framework according to Stream API rules, but the gatherer stage using the default combiner will not split state for parallel execution.

If the gatherer genuinely needs no state, you can use the `Gatherer.of(integrator)` or `Gatherer.ofSequential(integrator)` overload. `Gatherer.defaultInitializer()` denotes a stateless gatherer; the library may skip invoking the default initializer. Do not use the default initializer for a gatherer that needs to retain data between elements.

## Guidelines for Designing Safe State

- **Create fresh state:** the initializer must return a new object on every call when state is mutable. Do not return a singleton, `static` variable, or the same shared collection.
- **Put accumulated data in state:** totals, counters, buffers, local caches, or status flags of a computation belong in `A`, not in a mutable variable outside the gatherer.
- **Capture only immutable configuration:** you may capture batch size, thresholds, or transformation functions as long as they are not mutated while the pipeline runs.
- **Do not retain state/downstream references beyond the call:** do not store them in global fields, pass them to other threads, or use them after the integrator/finisher returns.
- **Merge properly when parallel:** the combiner must merge two intermediate results so that the result is equivalent to sequential processing as required by the gatherer. If that is not possible, use `ofSequential`.
- **Do not depend on initializer invocation count:** in a parallel pipeline, invocation count depends on partitioning; in a sequential pipeline, there is one state for that evaluation.
- **Do not reuse a consumed Stream:** you can reuse a gatherer, but each stream can only be operated on once. Create a new stream from the source for another evaluation.

## Common Mistakes

- **Calling the constructor before creating the gatherer and returning the same state:** state is not reset between evaluations. Put the constructor inside the supplier.
- **Thinking the initializer runs when `gather(...)` is called:** state is requested when the pipeline is executed, typically triggered by a terminal operation.
- **Assuming parallel has only one state:** multiple partitions may have multiple separate states; provide a combiner if you want the gatherer to run in parallel.
- **Using `ofSequential` while expecting the integrator to run in parallel:** this factory intentionally selects a sequential gatherer.
- **Writing a combiner that is not equivalent to the original computation:** results may vary depending on how partitions are combined. Only enable parallel when a valid combination exists.
- **Using mutable state to hold shared configuration:** separate immutable configuration from per-computation state.

## Conclusion

`initializer()` is where intermediate state is created for a custom Gatherer. In a sequential evaluation, the supplier creates the state that the integrator updates and the finisher handles at the end. When a gatherer supports parallel execution, the library can create multiple independent states for partitions and merge them with the combiner. Therefore, always create new mutable objects inside the supplier, never share state across runs, and only provide a combiner when intermediate results can be merged correctly. This is the stable usage of the Gatherer API from JDK 24 onward.

## References

- [Java SE 27 API — `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — four-component contract, state lifecycle, partitioning, combiner, and `of`/`ofSequential` factories.
- [Java SE 27 API — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — role of state, input element, downstream, and short-circuit boolean return value.
- [Java SE 27 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — position of gather in a Stream pipeline.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — finalizes Stream Gatherers in JDK 24.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview in JDK 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview in JDK 23.
- [The Gatherer API — Dev.java](https://dev.java/learn/api/streams/gatherers/) — explanation of per-partition state and the role of combiner in parallel streams.
