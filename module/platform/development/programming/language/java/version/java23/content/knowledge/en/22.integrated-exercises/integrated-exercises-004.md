# Processing Data Streams with Gatherer on JDK 24 and Later

## Exercise Objectives

In this exercise, you will build a custom intermediate operation to group Stream elements into fixed-size batches. Each batch is an immutable list; the final batch is still emitted if fewer elements remain than the requested batch size. You will use a Gatherer to process a stream, test empty inputs and partial trailing batches, and then compare sequential execution with parallel execution.

After completing this exercise, you will be able to:

- Explain the roles of the initializer, integrator, combiner, and finisher.
- Write a stateful Gatherer that emits a batch as soon as enough elements arrive.
- Use downstream to push results to the next stage and stop when downstream stops accepting elements.
- Explain why batching along global stream boundaries requires special handling when a Stream runs in parallel.
- Test empty streams, exact-multiple batches, partial trailing batches, and invalid batch sizes.
- Recognize when to use the built-in Gatherers.windowFixed instead of custom code.

## 1. Java Version and API Status

Gatherer was introduced as a Preview feature before becoming a stable API:

| Version | JEP | Status |
|---|---:|---|
| JDK 22 | JEP 461 — Stream Gatherers | First Preview |
| JDK 23 | JEP 473 — Stream Gatherers (Second Preview) | Second Preview |
| JDK 24 | JEP 485 — Stream Gatherers | Finalized, stable API |
| JDK 25–27 | — | Continues as a stable API |

This exercise uses the official API from **JDK 24 and later**, cross-referenced with Java SE 27 documentation. The types Gatherer, Gatherer.Integrator, Gatherer.Downstream, Gatherers, and the Stream.gather method reside in module java.base, package java.util.stream. Neither --enable-preview nor extra modules are required.

If a project still runs on JDK 22 or 23, the examples in this exercise will not compile as a stable API. In that case, you must use the corresponding Preview version and Preview flags for that JDK; do not carry old Preview configurations forward to JDK 24 and later.

## 2. Problem Statement: Grouping Data into Batches

Suppose the system receives records in order:

~~~text
1, 2, 3, 4, 5, 6, 7, 8
~~~

With a batch size of 3, the desired output is:

~~~text
[[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

The final batch may be partial. If the stream is empty, no batch is produced. If the number of elements is divisible by the batch size, no extra empty batch is produced.

This is a many-to-one operation that is stateful because it must remember elements waiting to complete a batch. With the standard Stream API, you might write an explicit loop outside the pipeline; Gatherer allows encapsulating this logic into an intermediate operation and composing it with other Stream operations.

## 3. The Four Components of a Gatherer

A Gatherer is defined by up to four functions:

| Component | Role type | Responsibility in batching |
|---|---|---|
| Initializer | Supplier<A> | Creates a new buffer for one evaluation or one partition |
| Integrator | Gatherer.Integrator<A,T,R> | Accepts an input element, updates the buffer, and emits a batch when full |
| Combiner | BinaryOperator<A> | Merges two states when the Gatherer is permitted to run in parallel |
| Finisher | BiConsumer<A, Downstream<? super R>> | Emits any remaining partial batch when upstream finishes |

In the signature Gatherer<T,A,R>:

- T is the input element type.
- A is the intermediate state type.
- R is the output element type.

For this exercise, T is Integer, A is ArrayList<Integer> holding elements awaiting a full batch, and R is List<Integer>.

The integrator receives state, element, and downstream. It returns true if it wants to continue receiving elements, or false if it wants to stop integrating. downstream.push(result) returns false when the downstream stage will not accept further results; propagate that status out of the integrator to support short-circuiting.

The finisher runs only after upstream finishes. This is where a trailing partial batch is emitted. If the buffer is empty, the finisher emits nothing.

The combiner is only relevant when the Gatherer supports parallel evaluation. The combiner must merge two states in a way that preserves the transformation's semantics. You cannot blindly do left.addAll(right) for every Gatherer: merging states must preserve element ordering and output boundaries.

## 4. Writing a Sequential Gatherer with a Bounded Buffer

The first version uses Gatherer.ofSequential. It emits each batch as soon as enough elements accumulate, so the buffer only ever holds up to batchSize elements. Omitting a combiner means this Gatherer is evaluated strictly sequentially.

Create GathererBatchingExercise.java with the following content:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererBatchingExercise {

    static <T> Gatherer<T, ArrayList<T>, List<T>> batchSequential(
            int batchSize) {
        requirePositive(batchSize);

        return Gatherer.<T, ArrayList<T>, List<T>>ofSequential(
                () -> new ArrayList<>(batchSize),
                (buffer, element, downstream) -> {
                    buffer.add(element);

                    if (buffer.size() < batchSize) {
                        return true;
                    }

                    List<T> batch = immutableCopy(buffer);
                    buffer.clear();
                    return downstream.push(batch);
                },
                (buffer, downstream) -> {
                    if (!buffer.isEmpty()) {
                        downstream.push(immutableCopy(buffer));
                    }
                }
        );
    }

    static <T> Gatherer<T, ArrayList<T>, List<T>> batchParallelAtEnd(
            int batchSize) {
        requirePositive(batchSize);

        return Gatherer.<T, ArrayList<T>, List<T>>of(
                ArrayList::new,
                (state, element, downstream) -> {
                    state.add(element);
                    return true;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                (state, downstream) -> {
                    for (int from = 0; from < state.size();) {
                        int length = Math.min(batchSize, state.size() - from);
                        int to = from + length;

                        if (!downstream.push(
                                immutableCopy(state.subList(from, to)))) {
                            break;
                        }

                        from = to;
                    }
                }
        );
    }

    private static <T> List<T> immutableCopy(List<T> values) {
        return Collections.unmodifiableList(new ArrayList<>(values));
    }

    private static void requirePositive(int batchSize) {
        if (batchSize < 1) {
            throw new IllegalArgumentException(
                    "batchSize must be greater than zero");
        }
    }

    private static void checkEquals(
            String label, Object expected, Object actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    label + ": expected " + expected + " but got " + actual);
        }
        System.out.println(label + " = " + actual);
    }

    private static void checkInvalidSize() {
        try {
            batchSequential(0);
            throw new AssertionError("batch size 0 must be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalid batch size = PASS");
        }
    }

    public static void main(String[] args) {
        List<Integer> source = List.of(1, 2, 3, 4, 5, 6, 7, 8);
        List<List<Integer>> expected = List.of(
                List.of(1, 2, 3),
                List.of(4, 5, 6),
                List.of(7, 8)
        );

        List<List<Integer>> sequential = source.stream()
                .gather(batchSequential(3))
                .toList();
        checkEquals("sequential", expected, sequential);

        List<List<Integer>> parallel = source.parallelStream()
                .gather(batchParallelAtEnd(3))
                .toList();
        checkEquals("parallel", expected, parallel);

        List<List<Integer>> empty = Stream.<Integer>empty()
                .gather(batchSequential(3))
                .toList();
        checkEquals("empty", List.of(), empty);

        List<List<Integer>> exact = Stream.of(1, 2, 3, 4, 5, 6)
                .gather(batchSequential(3))
                .toList();
        checkEquals(
                "exact",
                List.of(List.of(1, 2, 3), List.of(4, 5, 6)),
                exact);

        List<List<Integer>> partial = Stream.of(1, 2)
                .gather(batchSequential(3))
                .toList();
        checkEquals("partial", List.of(List.of(1, 2)), partial);

        List<List<Integer>> builtIn = source.stream()
                .gather(Gatherers.windowFixed(3))
                .toList();
        checkEquals("built-in windowFixed", expected, builtIn);

        checkInvalidSize();
        System.out.println("All checks passed.");
    }
}
~~~

### Reading the Execution Flow

1. requirePositive rejects zero or negative batch sizes as soon as the Gatherer is constructed.
2. The initializer creates a new ArrayList with an initial capacity equal to the batch size.
3. The integrator appends the current element to the buffer.
4. If the buffer is not yet full, the integrator returns true to request the next element.
5. When the buffer is full, the code creates an immutable copy, clears the buffer, and pushes the batch downstream.
6. If downstream returns false, the integrator also returns false to stop upstream.
7. When upstream finishes, the finisher emits the remainder if the buffer is non-empty.

immutableCopy creates a copy before the buffer is cleared. If you pushed the buffer directly downstream and then called clear(), emitted batches would share a reference to a mutated list, corrupting the results. An immutable copy keeps each batch's data stable. Creating the copy this way also permits null input elements; if using List.copyOf, keep in mind that null elements will throw NullPointerException.

## 5. Using a Gatherer in a Stream Pipeline

The main method above applies the Gatherer as an intermediate operation:

~~~java
List<List<Integer>> batches = source.stream()
        .gather(batchSequential(3))
        .toList();
~~~

Output:

~~~text
[[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

gather is an intermediate operation, so the pipeline remains lazy. The Gatherer executes only when a terminal operation like toList() is invoked. Each batch is pushed downstream immediately upon reaching three elements; it does not wait for the entire source to finish before emitting batches.

It can be combined with other intermediate operations:

~~~java
List<List<Integer>> evenBatches = source.stream()
        .filter(number -> number % 2 == 0)
        .gather(batchSequential(2))
        .toList();
~~~

Output:

~~~text
[[2, 4], [6, 8]]
~~~

Batching happens after filter, so only the elements surviving the filter count toward the batch size.

## 6. Why Parallel Batches Cannot Be Merged Naively

Suppose the source has elements 1 through 8 in order, with batch size 3. A parallel stream might split the source into partitions:

~~~text
Left partition:   [1, 2, 3, 4]
Right partition:  [5, 6, 7, 8]
~~~

If each partition emits a batch as soon as it reaches three elements, the left partition emits [1, 2, 3] and the right partition emits [5, 6, 7]; the two leftovers are 4 and 8. Merging the two leftovers afterward cannot fix the batches already emitted. The result would violate the batch boundaries of the global encounter order:

~~~text
Wrong: [[1, 2, 3], [5, 6, 7], [4, 8]]
Right: [[1, 2, 3], [4, 5, 6], [7, 8]]
~~~

Therefore, a combiner that merely concatenates leftover buffers is not enough to make sequential batching correct in a parallel stream. Output already sent downstream cannot be retracted when partitions are combined.

There are two practical choices:

- Use a sequential Gatherer with a bounded buffer if you need early emission and bounded memory.
- If you truly need parallel evaluation with batches matching the global encounter order, retain partition state until the combiner finishes merging, and only then emit batches in the finisher. This uses memory proportional to the total number of elements.

## 7. A Variant with a Combiner for Parallel Streams

The batchParallelAtEnd variant provides initializer, integrator, combiner, and finisher via Gatherer.of. The integrator only accumulates elements into state; it does not emit batches early. The combiner concatenates left state with right state. After all partitions are combined, the finisher splits the combined state into batches.

The combiner performs list concatenation. For an ordered stream, partitions are combined in encounter order, so left.addAll(right) preserves element order. State must be independent per partition; never use a static ArrayList or one shared across integrators. Once a state is passed into the combiner, the right-hand state must not be reused as an active accumulator.

### Trade-offs of the Parallel Variant

This variant can be evaluated in parallel because it supplies a combiner, yet it holds all elements in state until the finisher runs. If the source has n elements, accumulated state memory is O(n), not counting the output batch copies. It also does not emit batches early and is unsuitable for infinite streams.

This example teaches combiner semantics, not a recommendation that parallel is always faster. For simple batching, the cost of splitting partitions and concatenating lists can outweigh parallel processing benefits. Benchmark your actual workload before choosing.

Do not call unordered() if batches must strictly follow input order. With an unordered stream, there is no global encounter order to define stable batch boundaries. If order does not matter, define an explicit grouping rule instead of relying on accidental partition boundaries.

## 8. Test Results

The complete code above checks:

| Case | Input | Expected result |
|---|---|---|
| Sequential | 1 to 8, batch size 3 | [[1, 2, 3], [4, 5, 6], [7, 8]] |
| Parallel ordered | 1 to 8, batch size 3 | [[1, 2, 3], [4, 5, 6], [7, 8]] |
| Empty | No elements | [] |
| Exact | 1 to 6, batch size 3 | [[1, 2, 3], [4, 5, 6]] |
| Partial | 1, 2, batch size 3 | [[1, 2]] |
| Built-in | 1 to 8, Gatherers.windowFixed(3) | [[1, 2, 3], [4, 5, 6], [7, 8]] |
| Invalid size | batch size 0 | IllegalArgumentException |

Expected console output:

~~~text
sequential = [[1, 2, 3], [4, 5, 6], [7, 8]]
parallel = [[1, 2, 3], [4, 5, 6], [7, 8]]
empty = []
exact = [[1, 2, 3], [4, 5, 6]]
partial = [[1, 2]]
built-in windowFixed = [[1, 2, 3], [4, 5, 6], [7, 8]]
invalid batch size = PASS
All checks passed.
~~~

The tests confirm that a partial trailing batch is emitted in the finisher, an empty source produces no batches, and an element count divisible by the batch size produces no empty trailing batch.

## 9. Compiling and Running

Save the full code to GathererBatchingExercise.java. Use JDK 24 or later. If JDK 27 is installed, you can compile targeting API level 24:

~~~bash
javac --release 24 GathererBatchingExercise.java
java GathererBatchingExercise
~~~

Or compile directly for the current JDK:

~~~bash
javac GathererBatchingExercise.java
java GathererBatchingExercise
~~~

Do not add --enable-preview. If the compiler reports that Gatherer, Gatherers, or Stream.gather cannot be found, check java -version and javac -version; your JDK may be older than 24, or JAVA_HOME and PATH may point to two different JDK installations.

## 10. Comparison with Gatherers.windowFixed

JDK 24 provides Gatherers.windowFixed(int) to group elements into fixed-size chunks. It already handles empty and partial windows, returns unmodifiable lists, and throws IllegalArgumentException when the size is less than 1.

| Criterion | Custom batchSequential | Custom batchParallelAtEnd | Gatherers.windowFixed |
|---|---|---|---|
| Emit batch when full | Yes | No, waits for finisher | Managed by API |
| Partial trailing batch | Emitted by finisher | Emitted by finisher | Yes |
| Empty source | No batches | No batches | No batches |
| Parallel evaluation | No; uses ofSequential | Has combiner | Built-in API |
| State memory | O(batchSize) | O(n) | Managed by implementation |
| Custom metadata or flush rules | Extensible | Extensible | Limited to API-provided behavior |

In real applications, prefer Gatherers.windowFixed when the requirement is strictly fixed-size windows. Write a custom Gatherer when you need custom logic, such as:

- Closing a batch upon hitting a group boundary or key change.
- Emitting a batch when reaching a size threshold or satisfying a business condition.
- Attaching metadata such as sequence numbers, flush timestamps, or flush reasons.
- Applying filtering, validation, or transformation rules during accumulation.

JDK 27 documentation notes that windowFixed may allocate windows eagerly and contiguously for efficiency. An excessively large window size on a small stream can increase memory usage during operation evaluation. Do not pick an arbitrarily large window size.

## 11. Extension Exercises

### Exercise A: Batch by Consecutive Key

Given input:

~~~text
("A", 10), ("A", 11), ("B", 20), ("B", 21), ("A", 12)
~~~

Create a Gatherer that emits a batch whenever the key changes. Expected result:

~~~text
[("A", 10), ("A", 11)]
[("B", 20), ("B", 21)]
[("A", 12)]
~~~

Hint: state should hold the current key and a buffer. When an element with a different key arrives, emit the old buffer first, then start a new buffer. The finisher emits the final buffer. Because group boundaries depend on encounter order, start with ofSequential.

### Exercise B: Time-Based Batching

Extend the logic to flush when batchSize is reached or when a time condition is checked upon receiving the next element. Clarify whether this uses event time, processing time, or application observation time; a Gatherer does not spin up a background timer to flush when upstream stops emitting elements.

### Exercise C: Sliding Windows

Try replacing Gatherers.windowFixed(3) with Gatherers.windowSliding(3):

~~~java
List<List<Integer>> sliding = source.stream()
        .gather(Gatherers.windowSliding(3))
        .toList();
System.out.println(sliding);
~~~

With inputs 1 through 8, the full windows overlap:

~~~text
[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6], [5, 6, 7], [6, 7, 8]]
~~~

Unlike fixed batching, each element can appear in multiple windows. Consider storage and copying costs when window sizes are large.

## 12. Principles When Designing a Gatherer

- Initialize fresh state for each evaluation; never use static or cross-pipeline shared mutable state.
- Push only copies or immutable data if the state will continue to be mutated.
- Use the finisher for remaining buffered elements or actions that must happen once when upstream ends.
- Return false from the integrator when downstream rejects further elements or when your algorithm intentionally short-circuits.
- Only supply a combiner if you can define state combination consistent with whole-stream semantics.
- For ordered streams, preserve encounter order in the combiner when batch boundaries depend on order.
- Do not assume parallel() makes a sequential Gatherer parallel; a Gatherer with the default combiner still evaluates sequentially.
- Do not accumulate the entire stream into state if the source may be infinite or bounded memory is required.
- Prefer built-in Gatherers such as windowFixed, windowSliding, fold, scan, or mapConcurrent when they meet requirements.
- Measure performance before choosing parallel; partitioning and combining state incur overhead.

## Conclusion

Gatherer extends Stream with an intermediate operation capable of holding state, emitting multiple results, and performing final work when upstream finishes. For sequential batching, the initializer creates a buffer, the integrator emits a batch when full, and the finisher emits any remainder; this keeps memory at O(batchSize). For parallel batching preserving encounter order, the combiner must merge state in order, and the example here defers emission until the finisher, trading off O(n) memory. When ordinary fixed-size windows suffice, Gatherers.windowFixed from JDK 24 is the cleaner and more stable choice.

## References

- [JEP 461 — Stream Gatherers (Preview), JDK 22](https://openjdk.org/jeps/461)
- [JEP 473 — Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
- [JEP 485 — Stream Gatherers (Final), JDK 24](https://openjdk.org/jeps/485)
- [Java SE 27 API — Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 27 API — Gatherer.Integrator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Java SE 27 API — Gatherer.Downstream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Java SE 27 API — Gatherers](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Java SE 27 API — Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 27 — Stream Gatherers](https://docs.oracle.com/en/java/javase/27/core/stream-gatherers.html)
