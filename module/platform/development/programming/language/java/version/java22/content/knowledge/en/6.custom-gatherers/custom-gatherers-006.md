# Designing Parallelizable Gatherers and Combining State in Order

## Objectives

After this lesson, you will be able to:

- Describe the roles of `initializer`, `integrator`, `combiner`, and `finisher` in a `Gatherer`.
- Determine when a gatherer can run on a parallel stream.
- Design a `combiner` function to merge per-partition states while preserving encounter order.
- Recognize when state-merging overhead makes parallel processing no longer beneficial.

## API Version to Use

Stream Gatherers were introduced as a preview feature in Java 22 and standardized as an official API starting in JDK 24 under JEP 485. Therefore, the examples in this article use `Gatherer`, `Stream.gather()`, and `Gatherers` from the stable API of JDK 24 and later; enabling preview with `--enable-preview` is not required.

A `Gatherer<T, A, R>` is an intermediate operation that transforms input elements of type `T` into zero, one, or multiple output elements of type `R`. Type `A` is the intermediate state that the gatherer uses to remember data between element processing steps. A gatherer can process state immediately as elements are read or hold data to emit results at the end of the stream.

Parallel execution capability depends on how the gatherer combines state. Calling `parallel()` on a stream does not automatically turn a sequential gatherer into a parallel gatherer.

## Four Components of a Gatherer

| Component | Role | Question to answer during design |
|---|---|---|
| `initializer()` | Creates the initial state of type `A`. | What dedicated state does each partition evaluation need? |
| `integrator()` | Receives a `T` element, updates state, and may push `R` results downstream. | What needs to be recorded or emitted for each element? |
| `combiner()` | Merges two states created while processing different partitions. | How can the merged result be equivalent to processing the entire data segment in the exact order? |
| `finisher()` | Performs the final step after all input has been processed; may emit additional results. | Is there remaining data to emit or finalize? |

In a stateful gatherer, the four components coordinate as follows:

1. `initializer()` creates a new state.
2. `integrator()` processes elements in the assigned data range one by one and updates that state.
3. During parallel execution, `combiner()` merges the states of partitions after they have been processed.
4. `finisher()` receives the final state and emits any remaining results downstream.

`Gatherer.of(initializer, integrator, combiner, finisher)` creates a gatherer capable of parallel execution. If there is no valid state-merging operation, use `Gatherer.ofSequential(...)` to explicitly specify that the gatherer runs only sequentially.

## Why must the combiner be designed carefully?

A parallel stream can split a data source into multiple partitions. Each partition is processed with its own state, and then the states are merged. This approach avoids multiple threads concurrently modifying a single shared state object.

For example, a source with encounter order contains:

```text
[10, 20, 30, 40, 50, 60]
```

The framework can split the source into contiguous segments as follows:

```text
Left partition:  [10, 20, 30]
Right partition: [40, 50, 60]
```

Each partition has its own state. `combiner()` must merge the state representing the earlier segment with the state representing the later segment. Swapping the two sides can cause out-of-order results even if each partition was processed correctly.

A merge operation suitable for a parallel stream must meet two requirements:

- **Consistent results when partitioning changes:** the framework may merge pairwise results in various tree shapes. Therefore, the merge must be *associative*: `(a merge b) merge c` must be equivalent to `a merge (b merge c)`.
- **Preserve encounter order when order matters:** for an ordered source, data from the earlier segment must precede data from the later segment. The merge does not have to be *commutative*; appending the right list after the left list is an example of an associative but non-commutative merge.

If the source has no encounter order or the pipeline calls `unordered()`, the application cannot rely on a fixed global order. When results depend on order, keep the source ordered and do not strip the encounter order constraint.

## Example: creating adjacent element pairs

We will build a gatherer that receives numbers and emits each pair of adjacent elements. With input `[10, 20, 30, 40, 50]`, the desired output is:

```text
[[10, 20], [20, 30], [30, 40], [40, 50]]
```

The key point lies in the pair `[20, 30]`: if the two elements belong to two different partitions, the gatherer must still be able to construct the pair spanning the partition boundary.

### Implementing the gatherer

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;

public class OrderedPairs {

    static <T> Gatherer<T, ArrayList<T>, List<T>> adjacentPairs() {
        return Gatherer.<T, ArrayList<T>, List<T>>of(
            // Each partition receives an independent ArrayList.
            ArrayList::new,

            // Accumulate elements into the partition's state.
            (state, element, downstream) -> {
                state.add(element);
                return true;
            },

            // Append the right segment after the left segment.
            (left, right) -> {
                left.addAll(right);
                return left;
            },

            // Create pairs only after the complete state is assembled.
            (state, downstream) -> {
                for (int i = 0; i + 1 < state.size(); i++) {
                    List<T> pair = List.of(state.get(i), state.get(i + 1));
                    if (!downstream.push(pair)) {
                        break;
                    }
                }
            }
        );
    }

    public static void main(String[] args) {
        List<List<Integer>> pairs = List.of(10, 20, 30, 40, 50)
            .parallelStream()
            .gather(adjacentPairs())
            .toList();

        System.out.println(pairs);
    }
}
```

Output:

```text
[[10, 20], [20, 30], [30, 40], [40, 50]]
```

### Component-by-component breakdown

**`initializer()`** uses `ArrayList::new` to create dedicated storage. When the framework splits the source into multiple partitions, each partition is initialized with its own list. There is no static list or list shared across threads.

**`integrator()`** adds each element to the partition's list and returns `true` to continue receiving input. The integrator does not emit pairs immediately because the last element of one partition may need to pair with the first element of the next partition.

**`combiner()`** executes `left.addAll(right)` and returns `left`. The state of the right segment is appended after the state of the left segment. List concatenation is associative, so the result stays correct when the framework merges multiple partitions in different groupings.

**`finisher()`** runs after the states have been merged. It iterates through the complete list and creates pairs at every adjacent position. Because the list contains elements across partition boundaries, pairs like `[20, 30]` are also created. `downstream.push()` returns `false` when downstream wants no more results; the finisher stops emitting elements in that case.

This example intentionally holds the entire input in memory to make state merging and partition boundary handling clear. The memory cost is O(n), and results are emitted only at the end of the stream. This is an educational example for designing a combiner, not an optimal template for every problem.

## Rules for preserving order and state independence

When designing a parallel gatherer, check the following points:

1. **Initialize separate state:** `initializer()` must create a new object every time it is called. Do not return the same static `ArrayList` or share an external mutable variable.
2. **Do not rely on thread execution order:** integrators for different partitions may run concurrently. Do not use completion timing or thread names to infer element positions in the source.
3. **Merge in the right direction:** for transformations that depend on encounter order, merge the earlier segment's state followed by the later segment's state. Do not swap the two states just to reuse a particular object.
4. **Ensure associativity:** the result must not depend on whether the framework merges `(A + B) + C` or `A + (B + C)`.
5. **Handle data across partition boundaries:** if a result requires elements on both sides of a boundary, the state must retain enough information to construct that result after merging, or the combiner must handle the overlap itself.
6. **Do not retain references to downstream or state beyond the call duration:** do not store these references in fields for later use or pass them to another thread.

A gatherer does not need a commutative combiner if the stream has an encounter order. What is required is that the merge preserves order and yields consistent results under any valid grouping of merge operations.

## When does a gatherer actually run in parallel?

| How the gatherer is created | Execution capability |
|---|---|
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Can run in parallel because a combiner is provided. |
| `Gatherer.of(integrator)` | Stateless gatherer and can run in parallel. |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Runs only sequentially. |
| Gatherer using `Gatherer.defaultCombiner()` | Runs only sequentially, even when the source stream is parallel. |

Having a combiner only makes a gatherer **capable** of running in parallel. The framework still decides the appropriate execution strategy; a parallel stream does not guarantee faster execution. If the combiner has to copy a large amount of data, merging overhead can outweigh the benefit of concurrent processing.

If the transformation depends tightly on previously accumulated state and a valid combiner cannot be created, use `Gatherer.ofSequential(...)`. The `Gatherers.fold(...)` API is also suitable for ordered reductions where a combiner cannot be built.

## Choose a built-in gatherer when the problem is already supported

Before writing your own gatherer, check the `java.util.stream.Gatherers` class:

| API | Purpose |
|---|---|
| `Gatherers.windowFixed(size)` | Groups elements into fixed-size windows; the final window may be shorter. |
| `Gatherers.windowSliding(size)` | Creates sliding windows, each subsequent window keeping prior elements except the first and adding the next element. |
| `Gatherers.scan(initial, scanner)` | Emits each accumulated result as a prefix scan of the stream. |
| `Gatherers.fold(initial, folder)` | Performs an ordered reduction and emits only the final result. |
| `Gatherers.mapConcurrent(maxConcurrency, mapper)` | Maps elements concurrently with a limit on active tasks while preserving encounter order of results. |

For example, if the goal is solely to create pairs of adjacent elements, you can use the built-in gatherer:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> pairs = List.of(10, 20, 30, 40, 50).stream()
    .gather(Gatherers.windowSliding(2))
    .toList();
```

Write a custom gatherer when you need custom transformation rules not yet addressed by existing intermediate operations or built-in gatherers. This reduces custom state-management code and avoids taking on edge cases already handled by the standard API.

## Common design mistakes

- **Omitting the combiner and calling `parallel()`:** the gatherer is still evaluated sequentially if it uses the default combiner.
- **Using a single shared mutable state:** multiple partitions may modify the same object, causing race conditions and non-deterministic results.
- **Merging two states in reverse:** results can end up out of order or corrupt elements across partition boundaries.
- **Writing a non-associative combiner:** results vary depending on how the framework groups partitions.
- **Emitting results too early:** if a result depends on elements in the next partition, emitting inside the integrator can lose information needed to handle the boundary.
- **Assuming parallel is always faster:** creating state, synchronizing threads, and merging data all have costs; measure with real data.

## Self-check

1. Why does a gatherer with `defaultCombiner()` still run sequentially even if the stream called `parallel()`?
2. In the `adjacentPairs()` example, why must `combiner()` append `right` after `left`?
3. How does associativity of the merge keep results consistent when the framework splits data into multiple partitions?
4. Why does the `adjacentPairs()` example need to keep all input until `finisher()` to construct pairs across partition boundaries?
5. When should you choose `Gatherer.ofSequential()` or a built-in gatherer instead of implementing a combiner yourself?

## References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [Stream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
