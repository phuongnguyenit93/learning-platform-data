# Stateless Components and Avoiding Shared Side Effects

A custom Gatherer should describe each element's transformation using functions with predictable behavior that do not depend on external shared mutable variables. When state is needed to process a sequence of elements, place that state in the `A` type parameter created by `initializer()`. Organizing code this way gives each pipeline run and each parallel partition its own state area, preventing data corruption and unpredictable results.

**The Gatherer API has been stable since Java 24 via JEP 485 and continues in JDK 27.** The examples in this article use the current `java.util.stream.Gatherer` API without requiring `--enable-preview`. The phrase "stateless components" in this article refers to functional components that do not hold shared mutable state; a Gatherer can still maintain its own private accumulated state when the algorithm needs it.

## 1. Distinguishing Stateless Gatherers and Stateful Gatherers

`Gatherer<T, A, R>` has three type parameters:

| Parameter | Meaning |
|---|---|
| `T` | Input element type from the upstream stream |
| `A` | Intermediate state type, which may be mutable; usually an internal detail of the Gatherer |
| `R` | Element type pushed to the downstream stream |

A Gatherer is composed of up to four functions:

- `initializer()` creates intermediate state for a single evaluation or a single partition.
- `integrator()` receives state, an input element, and `Downstream`; it can update state and push zero, one, or many results downstream.
- `combiner()` merges two intermediate states when processing is split across parallel partitions.
- `finisher()` performs the final step once input processing is complete, such as pushing remaining data in a buffer.

The `initializer()`, `integrator()`, `combiner()`, and `finisher()` accessors must return functions with equivalent semantics across different invocations. Function objects may be reused; therefore, do not turn an accessor call into a way of allocating a callback with shared state or dependence on previous calls.

Stateless Gatherers typically use `Void` for `A` and the `Gatherer.of(Integrator)` factory. The JDK recognizes the default initializer as a marker that the Gatherer retains no intermediate state. For stateful Gatherers, `A` describes where the evaluation's state lives; state is created by the initializer, not placed in a shared mutable field of the Gatherer object.

Key distinctions:

- **Stateless functional components:** `integrator`, `combiner`, and `finisher` do not rely on external mutable variables to determine results; they receive necessary data and state via parameters.
- **Per-execution state:** if an algorithm needs to remember previous elements, a counter, or a buffer, it can mutate the `A` object passed into the callback.
- **Shared state:** `static` variables, mutable fields on a reused Gatherer instance, or mutable objects accessed concurrently by multiple callbacks or partitions. These are sources of race conditions and schedule-dependent outcomes.

Thus, "stateless" does not mean every Gatherer must omit `A`. The goal is to isolate state per evaluation and keep components independent of a shared mutable area.

## 2. Creating a Stateless Gatherer with `Gatherer.of`

The following example creates a Gatherer that converts strings to lowercase. Each element is processed independently; no counter, buffer, or accumulated state is required:

```java
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Gatherer;

final class TextGatherers {
    private TextGatherers() {
    }

    static Gatherer<String, Void, String> lowercase() {
        return Gatherer.of(
                (Void unused, String value,
                 Gatherer.Downstream<? super String> downstream) ->
                        downstream.push(value.toLowerCase(Locale.ROOT))
        );
    }

    static <T, R> Gatherer<T, Void, R> map(
            Function<? super T, ? extends R> mapper) {
        Objects.requireNonNull(mapper, "mapper");
        return Gatherer.of(
                (Void unused, T element,
                 Gatherer.Downstream<? super R> downstream) ->
                        downstream.push(mapper.apply(element))
        );
    }
}
```

Using the Gatherer:

```java
import java.util.List;
import java.util.stream.Stream;

final class UseTextGatherer {
    public static void main(String[] args) {
        List<String> result = Stream.of("Java", "Gatherer", "Stream")
                .gather(TextGatherers.lowercase())
                .toList();

        System.out.println(result);
    }
}
```

Output:

```text
[java, gatherer, stream]
```

`A` is `Void` because the Gatherer needs no state storage. `unused` is just a parameter matching the `Integrator` signature; it is neither read nor written. `downstream.push(...)` passes the result to the next stage and returns `false` when downstream stops accepting more elements. Hence, the integrator returns this value directly to inform the pipeline whether it can keep receiving input or must stop.

The `Gatherer.of(Integrator)` factory creates a stateless Gatherer and allows parallel processing. However, that is only safe when the integrator and the functions it calls also do not depend on shared mutable state. For example, `map(mapper)` above requires `mapper` to behave consistently without writing to a shared collection or counter.

## 3. Avoiding Shared Mutable State in Callbacks

The following snippet looks convenient because it both transforms data and records seen elements:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;

final class UnsafeGatherer {
    private static final List<String> SEEN = new ArrayList<>();

    static Gatherer<String, Void, String> recordAndPass() {
        return Gatherer.of((unused, value, downstream) -> {
            SEEN.add(value); // Shared mutable state
            return downstream.push(value);
        });
    }
}
```

If the stream runs in parallel, multiple integrators can call `SEEN.add` simultaneously. `ArrayList` does not support such concurrent writes, so race conditions or corrupted data can occur. Even if replaced with a synchronized collection, the program still depends on thread scheduling order, changing observable results across runs. The static list also retains data from previous pipelines, causing separate uses of the Gatherer to interfere with each other.

Do not attempt to fix this merely by wrapping the collection in `synchronized` or using `AtomicInteger`. Synchronization may eliminate some race conditions, but it does not make update order deterministic, does not isolate data across runs, and can introduce contention that negates parallel speedups.

Let the Gatherer produce only the transformation's results:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

final class PassThroughExample {
    static Gatherer<String, Void, String> passThrough() {
        return Gatherer.of(
                (unused, value, downstream) -> downstream.push(value));
    }

    public static void main(String[] args) {
        List<String> values = Stream.of("a", "b", "c")
                .gather(passThrough())
                .toList();
    }
}
```

If you need to log, audit, or update an external system, perform that at a terminal step designed for side effects after clearly specifying ordering and error handling requirements. If the goal is merely collecting elements, use `toList()`, `collect()`, or an appropriate collector instead of writing each element to an external variable from the integrator.

## 4. When State Is Needed, Put It in `A`

Some transformations genuinely need to remember received data. For example, grouping elements into fixed-size batches and emitting the final batch if incomplete. The `pending` state must mutate during processing, yet it belongs strictly to a single Gatherer evaluation.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;

final class BatchGatherers {
    private BatchGatherers() {
    }

    private static final class BatchState<T> {
        private final List<T> pending = new ArrayList<>();
    }

    static <T> Gatherer<T, BatchState<T>, List<T>> batches(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        return Gatherer.<T, BatchState<T>, List<T>>ofSequential(
                BatchState::new,
                (state, element, downstream) -> {
                    state.pending.add(element);
                    if (state.pending.size() < batchSize) {
                        return true;
                    }

                    List<T> completed = Collections.unmodifiableList(
                            new ArrayList<>(state.pending));
                    state.pending.clear();
                    return downstream.push(completed);
                },
                (state, downstream) -> {
                    if (!state.pending.isEmpty()) {
                        List<T> remainder = Collections.unmodifiableList(
                                new ArrayList<>(state.pending));
                        downstream.push(remainder);
                    }
                }
        );
    }
}
```

Usage:

```java
import java.util.List;
import java.util.stream.Stream;

final class UseBatchGatherer {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5)
                .gather(BatchGatherers.batches(2))
                .toList();

        System.out.println(batches);
    }
}
```

Output:

```text
[[1, 2], [3, 4], [5]]
```

In this example, `BatchState::new` creates a new buffer. The integrator mutates only the buffer received via `state`; it does not write to a field on the Gatherer or an outer-scope collection. The finisher emits the remainder when upstream finishes. An unmodifiable copy of each batch prevents downstream from accidentally mutating the internal buffer.

`ofSequential(...)` is appropriate here because batch boundaries depend on encounter order and the example does not supply a valid combiner to merge two partition buffers while preserving exact batch semantics. It forces just the gathering step to run sequentially, rather than pretending parallel execution is safe via a shared collection.

If an algorithm needs state and can split inputs into independent partitions, supply all four functions to `Gatherer.of(initializer, integrator, combiner, finisher)`. The initializer creates separate state per partition; the combiner merges states once two partitions finish processing. The combiner must preserve transformation semantics when input splits change. If no valid merge can be constructed, choose `ofSequential`.

Example illustrating local counting state that can be merged safely:

```java
import java.util.stream.Gatherer;

final class CountGatherers {
    private CountGatherers() {
    }

    private static final class CountState {
        private long count;
    }

    static <T> Gatherer<T, CountState, Long> countElements() {
        return Gatherer.of(
                CountState::new,
                (state, element, downstream) -> {
                    state.count++;
                    return true;
                },
                (left, right) -> {
                    left.count += right.count;
                    return left;
                },
                (state, downstream) -> downstream.push(state.count)
        );
    }
}
```

Each partition has its own `CountState`. The combiner sums two local results and returns an aggregated state; no thread has to concurrently write to a global counter. Addition is associative, so how partitions are grouped does not alter the outcome. In application code that simply counts elements, prefer `Stream.count()`; this example illustrates the state and combiner lifecycle of a custom Gatherer.

```java
import java.util.List;
import java.util.stream.Stream;

final class UseCountGatherer {
    public static void main(String[] args) {
        List<Long> counts = Stream.of("a", "b", "c", "d")
                .parallel()
                .gather(CountGatherers.countElements())
                .toList();

        System.out.println(counts); // [4]
    }
}
```

## 5. Safety Rules for Integrator and Downstream

`Integrator.integrate(state, element, downstream)` returns a `boolean` indicating whether it wants to keep receiving input elements:

- Return `true` when it can still process the next element.
- Return `false` when the Gatherer has finished its work or downstream no longer accepts data.
- If an element is filtered out and no output is pushed, usually return `true` to keep processing inputs.
- If pushing output, check and propagate the result of `downstream.push(...)` when output rejection must halt processing.

`Downstream` belongs strictly to the current callback invocation. Do not store it in a field, pass it to another thread, or retain references to the state passed into a callback after the callback finishes. This is a constraint of the Gatherer API, not merely a style convention.

If downstream has already stopped accepting elements, `downstream.isRejecting()` allows the integrator to stop work early, avoiding computation that will no longer produce consumed results. Once `false` is returned, the pipeline treats the integrator as having no further elements to receive. Therefore, never use an integrator to perform an external task that the program requires to execute once for every element; short-circuiting may leave part of the input unprocessed.

## 6. Side Effects and Non-Interference

Streams are lazy: intermediate operations run only when a terminal operation begins traversing the pipeline. Pipelines can stop early when downstream needs no more data. The Stream implementation may also skip certain stages or callbacks if it can prove doing so does not change the returned result. Consequently, never rely on side effects in an integrator, mapper, or finisher as a guarantee of observing every element.

Practical principles:

1. **Do not modify the source being traversed.** Never add or remove elements in the source collection from an integrator. Doing so violates non-interference and can cause exceptions or wrong results.
2. **Do not write to shared mutable variables.** Avoid `static List`, `Map`, counters, or mutable service objects accessed across callbacks.
3. **Do not rely on callback execution order.** An ordered Stream can preserve output order, yet it does not guarantee that integrators for individual elements run on the same thread or in exact chronological order in a parallel pipeline.
4. **Do not retain state or downstream outside the callback.** Use them only during the function invocation; do not store them in fields or publish them to other threads.
5. **Separate I/O tasks from transformations.** Calling databases, sending messages, writing files, or making HTTP requests inside an integrator makes pipelines hard to retry, hard to test, and prone to partial side effects if the pipeline short-circuits or fails.
6. **Prefer immutable results at boundaries.** When emitting batches or aggregate objects, create an independent copy before pushing downstream.
7. **Choose the right concurrency model.** Use `of` with a proper combiner when state can be merged; use `ofSequential` for order-dependent logic without a valid combiner.

If intentional side effects are needed, perform them in an appropriate terminal operation such as `forEach` or `forEachOrdered`, or after collecting results. `forEach` does not preserve encounter order in a parallel stream; `forEachOrdered` preserves order but can limit parallelism. Either way, you still need to define exception handling, retries, and idempotency for the external operation.

## 7. Checklist When Designing a Custom Gatherer

- Does the Gatherer actually need state? If not, use `Gatherer<T, Void, R>` and `Gatherer.of(Integrator)`.
- If state is needed, does the initializer create a new object rather than returning a mutable singleton?
- Does the integrator mutate only the passed-in state, rather than static variables or shared fields?
- Are captured mapper/predicate functions stateless and free of source or shared-state mutation?
- If the Gatherer is parallel, does the combiner merge correctly across all valid input splits?
- If there is no valid combiner, did you use `ofSequential`?
- Does the callback propagate the result of `downstream.push` and respect rejecting state?
- Are references to state or downstream retained after the callback finishes? If so, redesign.
- Are results still accurate for empty streams, downstream short-circuiting, repeated runs, or switching between sequential and parallel?
- Are side effects moved to a terminal stage or a separate processing step?

## Conclusion

Components of a custom Gatherer should behave consistently and avoid shared mutable state. Stateless Gatherers use `Void` with `Gatherer.of(Integrator)`; Gatherers needing to accumulate data place state in `A` created by the initializer. For parallel processing, each partition needs its own state and the combiner must merge properly; when merging cannot preserve semantics, use `ofSequential`. Do not use integrators to write to global variables, modify the stream source, or perform side effects expected to run for every element.

## References

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Java SE 27 API — `Gatherer<T, A, R>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 27 API — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Java SE 27 API — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Java SE 27 API — `Stream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 27 API — package `java.util.stream`, Non-interference, Stateless behaviors and Side-effects](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html)
- [JEP 461 — Stream Gatherers (Preview), JDK 22](https://openjdk.org/jeps/461)
- [JEP 473 — Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
