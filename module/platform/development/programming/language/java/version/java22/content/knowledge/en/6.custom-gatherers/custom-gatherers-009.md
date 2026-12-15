# Verifying Empty Sources, Incomplete Windows, Early Stopping, Exceptions, and Parallel Execution

## 1. Why verify edge cases?

A custom Gatherer often works properly on ordinary sample data yet can fail when the Stream is empty, trailing elements are insufficient to form a group, downstream stops accepting results, or the pipeline runs in parallel. These bugs typically surface in `initializer`, `integrator`, `finisher`, and `combiner` because each function has a distinct timing and responsibility.

`Gatherer<T, A, R>` is an intermediate operation: it receives elements of type `T`, uses state of type `A` if needed, and emits elements of type `R` downstream. The API has four components:

| Component | Responsibility | What to verify |
|---|---|---|
| `initializer()` | Creates a new state for an evaluation or partition. | Is the initial state valid when there are no elements? |
| `integrator()` | Processes one element, updates state, and may call `downstream.push`. | Does it properly handle the last element, downstream rejection, and stopping conditions? |
| `combiner()` | Merges two states when the Gatherer is evaluated in parallel. | Does merging states produce a result equivalent to sequential processing? |
| `finisher()` | Performs the final step when upstream ends; may emit buffered data. | Does it handle empty state or remainders properly? |

Stream Gatherers were introduced in Java 22 as preview, continued in preview in Java 23, and became an official API starting in Java 24 via JEP 485. The examples in this article use the stable API from Java 24 onward, without requiring preview to be enabled.

## 2. Empty source case

An empty source does not invoke the integrator because there are no elements to process. If the Gatherer has state, `initializer()` creates the initial state and `finisher()` may receive that state to finalize. Therefore, the finisher must handle the situation where no elements have been accumulated.

Example of a Gatherer that finds the maximum value and only emits a result if at least one element was received:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static final class MaxState {
    boolean hasValue;
    int max;
}

static Gatherer<Integer, MaxState, Integer> maximum() {
    return Gatherer.ofSequential(
            MaxState::new,
            (state, value, downstream) -> {
                if (!state.hasValue || value > state.max) {
                    state.hasValue = true;
                    state.max = value;
                }
                return true;
            },
            (state, downstream) -> {
                if (state.hasValue) {
                    downstream.push(state.max);
                }
            });
}

public static void main(String[] args) {
    var emptyResult = Stream.<Integer>empty()
            .gather(maximum())
            .findFirst();

    var normalResult = Stream.of(4, 9, 2, 7)
            .gather(maximum())
            .findFirst();

    System.out.println(emptyResult);  // Optional.empty
    System.out.println(normalResult); // Optional[9]
}
```

`hasValue` distinguishes an empty state from a state holding the value `0`. Do not use a sentinel value such as `0` to represent "no elements yet" if valid data can be negative or equal to `0`.

If the Gatherer has no final work, you can use the default finisher. If you write a custom finisher, check the state before reading or emitting results. An empty Stream also does not imply that a default element must be emitted; that depends on the contract the Gatherer intends to provide.

## 3. Incomplete final window or batch

A grouping Gatherer usually emits a group only once it reaches full size. When upstream ends, the remainder may be incomplete. There are two common policies:

- Emit the incomplete trailing portion as a smaller group.
- Discard the incomplete trailing portion because business rules accept only full groups.

The policy must be expressed explicitly in `finisher()`. The example below chooses to emit the remainder:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static <T> Gatherer<T, List<T>, List<T>> batches(int batchSize) {
    if (batchSize < 1) {
        throw new IllegalArgumentException("batchSize must be greater than 0");
    }

    return Gatherer.ofSequential(
            ArrayList<T>::new,
            (buffer, element, downstream) -> {
                buffer.add(element);

                if (buffer.size() < batchSize) {
                    return true;
                }

                boolean keepGoing = downstream.push(
                        Collections.unmodifiableList(new ArrayList<>(buffer)));
                buffer.clear();
                return keepGoing;
            },
            (buffer, downstream) -> {
                if (!buffer.isEmpty()) {
                    downstream.push(
                            Collections.unmodifiableList(new ArrayList<>(buffer)));
                }
            });
}

public static void main(String[] args) {
    var fullAndPartial = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
            .gather(batches(3))
            .toList();

    var shorterThanBatch = Stream.of(10, 20)
            .gather(batches(3))
            .toList();

    var empty = Stream.<Integer>empty()
            .gather(batches(3))
            .toList();

    System.out.println(fullAndPartial);   // [[1, 2, 3], [4, 5, 6], [7, 8]]
    System.out.println(shorterThanBatch); // [[10, 20]]
    System.out.println(empty);            // []
}
```

In this example:

1. `initializer` creates an empty buffer.
2. `integrator` adds each element to the buffer.
3. When the buffer reaches `batchSize`, the integrator emits an unmodifiable copy, clears the buffer, and continues. This copy approach preserves `null` elements if the input data type allows them.
4. When upstream ends, `finisher` emits the remaining buffer if it is non-empty.

With an empty source, the finisher receives an empty buffer and emits nothing. With a source shorter than the batch size, the finisher emits a single small batch. If business rules do not accept partial batches, simply omit `downstream.push` in the finisher; the remainder will then be discarded.

## 4. Early stopping via the integrator's `false` return value

`Gatherer.Integrator.integrate` returns `boolean`:

- `true`: the Gatherer wants to receive the next element.
- `false`: treat it as if there are no more input elements to pass to the integrator.

This is the Gatherer's short-circuit mechanism. The following example emits the first number greater than or equal to a threshold and then stops:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static Gatherer<Integer, Void, Integer> firstAtLeast(int threshold) {
    return Gatherer.ofSequential((unused, value, downstream) -> {
        if (value >= threshold) {
            downstream.push(value);
            return false;
        }

        return true;
    });
}

public static void main(String[] args) {
    var found = Stream.of(2, 5, 8, 12, 20)
            .gather(firstAtLeast(10))
            .toList();

    var notFound = Stream.of(2, 5, 8)
            .gather(firstAtLeast(10))
            .toList();

    var empty = Stream.<Integer>empty()
            .gather(firstAtLeast(10))
            .toList();

    System.out.println(found);    // [12]
    System.out.println(notFound); // []
    System.out.println(empty);    // []
}
```

When `12` is encountered, the integrator emits `12` and returns `false`, so `20` is not passed to the integrator. If no matching element exists or the source is empty, the Gatherer emits no results.

The `false` return value is neither an exception nor a signal to skip only the current element and continue. It requests terminating integration of subsequent elements. If you want to skip the current element while continuing, return `true` without calling `downstream.push`.

## 5. Distinguishing self-stopping integrator from downstream-requested stop

`downstream.push(result)` also returns `boolean`:

- `true`: downstream is still ready to accept more results.
- `false`: downstream does not want to accept more results.

If the integrator can continue processing, propagate this signal by returning the result of `downstream.push`:

```java
static Gatherer<String, Void, String> normalize() {
    return Gatherer.ofSequential((unused, value, downstream) -> {
        String normalized = value.strip().toLowerCase();
        return downstream.push(normalized);
    });
}
```

This example does not decide to stop on its own based on data. It stops only when downstream wants no more results, such as when a downstream stage already has enough elements due to `limit` or a short-circuiting terminal operation.

Compare with the Gatherer in section 4: `firstAtLeast` stops on its own when a business condition is met, regardless of whether downstream still wants more. When both conditions are needed, combine them explicitly in the integrator.

Do not retain references to `Gatherer.Downstream` or state for use after the current integrator/finisher method exits. These are objects scoped to the current invocation, not callbacks to store or transfer to another thread.

## 6. Exception handling in a Gatherer

Gatherer functions can throw unchecked exceptions. For example, invalid data can cause an integrator to throw `IllegalArgumentException`:

```java
static Gatherer<String, Void, String> nonBlankStrings() {
    return Gatherer.ofSequential((unused, value, downstream) -> {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("String must not be blank");
        }

        return downstream.push(value.strip());
    });
}

public static void main(String[] args) {
    try {
        var result = Stream.of(" Java ", "Gatherer", "   ")
                .gather(nonBlankStrings())
                .toList();
        System.out.println(result);
    } catch (IllegalArgumentException exception) {
        System.err.println("Cannot process data: " + exception.getMessage());
    }
}
```

When the third element is invalid, the terminal operation fails and throws the exception to the caller. The program does not receive a complete result list from `toList()`. Any side effects that occurred prior to the error, if any, are not automatically rolled back.

If error handling is part of the business logic, you can choose one of the following approaches:

- Throw an exception to reject the entire pipeline.
- Emit a result type representing success/failure, such as `Result<T>` or `Optional<T>`, and let downstream decide.
- Skip the invalid element and continue by emitting nothing while returning `true`, if skipping matches requirements.

Do not catch all `RuntimeException`s and silently skip them. Doing so can hide programming bugs such as `NullPointerException`, `IndexOutOfBoundsException`, or corrupted state. If calling an API with checked exceptions inside a lambda, convert them according to appropriate conventions, such as wrapping `IOException` into `UncheckedIOException`, and handle them where the terminal operation runs.

In a parallel pipeline, one partition may already have performed side effects before another partition throws an exception. Do not rely on side-effect ordering or assume an exception will instantaneously cancel all running work.

## 7. Parallel execution and the role of the combiner

A Gatherer can be evaluated in parallel when it provides an appropriate combiner. In that case, the Stream can split the source into partitions, create independent state for each partition, run the integrator on each part, and then use the combiner to merge states. The finisher runs on the combined state.

If you use `Gatherer.ofSequential(...)` or leave the combiner as `Gatherer.defaultCombiner()`, the Gatherer is evaluated only sequentially. Calling `.parallel()` on the source Stream does not make that Gatherer parallel by itself.

The following example computes the maximum value using a Gatherer with a combiner:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static final class ParallelMaxState {
    boolean hasValue;
    int max;
}

static Gatherer<Integer, ParallelMaxState, Integer> parallelMaximum() {
    return Gatherer.of(
            ParallelMaxState::new,
            (state, value, downstream) -> {
                if (!state.hasValue || value > state.max) {
                    state.hasValue = true;
                    state.max = value;
                }
                return true;
            },
            (left, right) -> {
                if (!left.hasValue) return right;
                if (!right.hasValue) return left;

                if (right.max > left.max) {
                    left.max = right.max;
                }
                return left;
            },
            (state, downstream) -> {
                if (state.hasValue) {
                    downstream.push(state.max);
                }
            });
}

public static void main(String[] args) {
    var result = Stream.of(5, 12, 3, 28, 7, 19)
            .parallel()
            .gather(parallelMaximum())
            .findFirst();

    System.out.println(result); // Optional[28]
}
```

The combiner picks the state with the larger value. The `max` operation is associative and independent of merge grouping, so the result stays correct when data is split into multiple partitions. Each partition's state is created separately; the combiner only merges two finished states.

With an empty source, the final state has `hasValue == false`, so the finisher emits nothing and `findFirst()` returns `Optional.empty()`.

## 8. Why can't every Gatherer run in parallel?

A Gatherer that processes elements in consecutive order may need to know the last element of the left partition before processing the first element of the right partition. Examples include:

- Removing consecutive duplicates.
- Grouping batches with a trailing remainder.
- Sliding windows across the boundary of two partitions.
- Computing prefix sequences where each result depends on the entire preceding portion.

To parallelize properly, the combiner must carry sufficient boundary information to merge the two parts. Simply concatenating two buffers or adding two counters is not always correct. If you cannot express a merge that preserves the result, use `ofSequential`.

A good combiner must satisfy:

1. Each state is created independently from the initializer.
2. Merging the left and right states produces a result equivalent to sequential processing under the Gatherer's contract.
3. The merge is associative so the result does not depend on how the Stream splits partitions.
4. Neither state nor downstream is retained beyond the method call duration.
5. No global mutable state is shared across partitions.

Parallel does not guarantee faster execution. If the combiner is expensive, the source is small, or per-element work is too light, the overhead of splitting and merging states may exceed the benefit.

### 8.1. Early stopping in parallel pipelines

When an integrator returns `false` in one partition, that partition receives no more elements. Other partitions may already have started processing or emitted results. Under the Gatherer contract, during parallel evaluation, results and state located after the short-circuiting partition may be discarded when states are merged.

Therefore, early stopping in a parallel Gatherer is not a guarantee that no element after the stopping condition was ever processed. If the logic has side effects such as writing files, sending emails, or updating a database, do not rely on execution order or assume only one partition touched the data. For requirements like "encounter the first element in encounter order and perform no work whatsoever after it," a sequential Gatherer is usually easier to reason about.

## 9. Greedy Integrator and short-circuiting

`Gatherer.Integrator.Greedy` is a variant for an integrator that commits never to request stopping on its own. It can only return `false` when downstream refuses to accept more results. You can create it with `Gatherer.Integrator.ofGreedy(...)`.

```java
var integrator = Gatherer.Integrator.ofGreedy(
        (Void state, String value, Gatherer.Downstream<? super String> downstream) ->
                downstream.push(value.strip()));
```

Use greedy only when the integrator always wants to process the next element and has no business condition that would make it return `false`. If the Gatherer needs to stop on its own after a number of elements, on encountering a sentinel, or on reaching a threshold, use a regular integrator. Incorrectly declaring an integrator as greedy can cause the implementation to optimize based on an invalid assumption.

## 10. Checklist for verifying custom Gatherers

Before using a Gatherer in an application, check the following cases:

| Case | Question to answer | Expected outcome |
|---|---|---|
| Empty source | Does the finisher read uninitialized data in state? | No error; emits results per contract, usually emitting nothing. |
| Single-element source | Are incomplete groups handled properly? | Emits or discards the remainder according to the chosen policy. |
| Source shorter than batch/window | Does the finisher process the remaining buffer? | No lost data or unintended extra emissions. |
| Exact multiple of size | Does the integrator clear/reset the buffer at the right time? | Each group appears exactly once. |
| Source with remainder | Does the finisher emit the final slice exactly once? | No duplicate final group or dropped elements. |
| Downstream stops | Does the integrator relay `false` from `push`? | Stops processing once downstream has rejected. |
| Custom stopping condition | Does the integrator return `false` at the right moment? | Receives no more elements after the stopping condition. |
| Invalid data | Where are exceptions handled? | Pipeline fails clearly or emits an error type per contract. |
| Parallel | Does the combiner merge state accurately and associatively? | Result matches sequential execution. |
| Mutable state | Is state shared across runs or partitions? | Each initialization gets its own state. |

Be sure to test an empty Stream, a single-element Stream, a Stream with exactly one group, a Stream with multiple groups, and a Stream with a remainder. For parallel Gatherers, compare sequential and parallel results across multiple data sizes, including an empty source and data fitting in a small single partition.

## 11. References

- [Java SE 26 API: Gatherer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html) — contract of initializer, integrator, combiner, finisher, and parallel processing rules.
- [Java SE 26 API: Gatherer.Integrator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — return values of integrator and `of`/`ofGreedy` factory methods.
- [Java SE 26 API: Gatherer.Downstream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — contract of `push` and capacity to accept further results.
- [Oracle Java SE 26: Stream Gatherers](https://docs.oracle.com/en/java/javase/26/core/stream-gatherers.html) — examples of creating Gatherers, early stopping, and parallel processing.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — official status starting in Java 24.
