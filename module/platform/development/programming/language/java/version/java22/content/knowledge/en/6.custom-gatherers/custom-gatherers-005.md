# Designing Sequential Gatherers with Gatherer.ofSequential

Stream Gatherers allow defining custom intermediate transformations in the Stream API. When a transformation needs to remember information between elements and depends on processing order, we can design a sequential gatherer using @@BT@@Gatherer.ofSequential(...)@@BT@@.

@@BT@@Gatherer.ofSequential@@BT@@ is suitable for tasks such as computing running totals, grouping data into batches, removing consecutive duplicates, or processing a sequence of events in order. The gatherer maintains its own state within a single pipeline execution, updates state as it receives each element, and can emit final results when the source ends.

Stream Gatherers were in preview in Java 22 and Java 23; the API was finalized in Java 24 under JEP 485. The examples below use the stable API in @@BT@@java.util.stream@@BT@@, without needing to enable preview features.

## 1. When is a sequential Gatherer needed?

Transformations such as @@BT@@map@@BT@@ and @@BT@@filter@@BT@@ process each element with simple rules. When the logic needs to remember previous data, we need state.

Examples:

- Computing a running total and emitting the total after each element.
- Grouping consecutive elements into batches and emitting one result per batch.
- Detecting when a value changes compared to the immediately preceding element.
- Processing events in arrival order, where the current state depends on the previous state.

If the state cannot be split into independent parts and then combined back accurately, the gatherer should be designed as sequential. @@BT@@Gatherer.ofSequential@@BT@@ expresses this choice directly: the gatherer has an initializer and an integrator, and may additionally have a finisher, but has no combiner to merge states from parallel branches.

The examples in this article are code snippets placed inside a Java class. For a complete class, commonly used imports include `java.util.List`, `java.util.Objects`, `java.util.function.BiConsumer`, `java.util.function.Supplier`, `java.util.stream.Gatherer`, and `java.util.stream.Stream`.

## 2. Structure of Gatherer.ofSequential

A gatherer has the generic type:

@@BT@@@@BT@@@@BT@@java
Gatherer<T, A, R>
@@BT@@@@BT@@@@BT@@

Where:

- @@BT@@T@@BT@@: input element type from the Stream.
- @@BT@@A@@BT@@: internal state type of the gatherer.
- @@BT@@R@@BT@@: element type that the gatherer emits downstream.

@@BT@@Gatherer.ofSequential@@BT@@ has the main overloads:

@@BT@@@@BT@@@@BT@@java
Gatherer<T, A, R> ofSequential(
    Supplier<A> initializer,
    Gatherer.Integrator<A, T, R> integrator
)

Gatherer<T, A, R> ofSequential(
    Supplier<A> initializer,
    Gatherer.Integrator<A, T, R> integrator,
    BiConsumer<A, Gatherer.Downstream<? super R>> finisher
)
@@BT@@@@BT@@@@BT@@

The first overload is for gatherers that need no additional action when the source ends. The second overload allows processing the remaining state after the integrator has received all elements, such as emitting a final incomplete batch.

Three components in an example with a finisher:

| Component | Function type | Responsibility |
|---|---|---|
| Initializer | @@BT@@Supplier<A>@@BT@@ | Creates a new state for an execution |
| Integrator | @@BT@@Gatherer.Integrator<A, T, R>@@BT@@ | Receives elements, updates state, and pushes results downstream |
| Finisher | @@BT@@BiConsumer<A, Downstream<? super R>>@@BT@@ | Processes remaining state when the source ends |

A sequential gatherer does not need a combiner. Therefore, it cannot split state into multiple parts to run the integrator in parallel and then merge the results.

## 3. Example: grouping numbers into batches and summing them

Suppose a stream of numbers needs to be divided into consecutive batches of fixed size. Whenever enough elements for a batch are received, the gatherer emits the sum of that batch. If the source ends when the last batch does not have enough elements, the finisher emits the remaining sum.

We need to store two pieces of information in the state:

- @@BT@@count@@BT@@: number of elements received in the current batch.
- @@BT@@sum@@BT@@: sum of elements in the current batch.

### Declaring the state

@@BT@@@@BT@@@@BT@@java
static final class BatchState {
    int count;
    long sum;
}
@@BT@@@@BT@@@@BT@@

The state is a mutable object used only while the gatherer processes a single Stream execution. Do not store this state in a static variable or share it across multiple pipelines.

### Defining the gatherer

@@BT@@@@BT@@@@BT@@java
static Gatherer<Integer, BatchState, Long> sumBatches(int batchSize) {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }

    return Gatherer.<Integer, BatchState, Long>ofSequential(
        BatchState::new,

        (state, value, downstream) -> {
            state.sum = Math.addExact(state.sum, value.longValue());
            state.count++;

            if (state.count < batchSize) {
                return true;
            }

            long completedSum = state.sum;
            state.sum = 0;
            state.count = 0;

            return downstream.push(completedSum);
        },

        (state, downstream) -> {
            if (state.count > 0) {
                downstream.push(state.sum);
            }
        }
    );
}
@@BT@@@@BT@@@@BT@@

How it works:

1. @@BT@@BatchState::new@@BT@@ creates a new state, with @@BT@@count@@BT@@ and @@BT@@sum@@BT@@ initially equal to 0.
2. Each time the integrator receives an @@BT@@Integer@@BT@@, it adds the value to @@BT@@sum@@BT@@ and increments @@BT@@count@@BT@@.
3. If the batch does not yet have enough elements, the integrator returns @@BT@@true@@BT@@ to continue receiving data.
4. When the batch reaches the full size, the gatherer saves the sum to emit, resets the state to empty to begin the next batch, and calls @@BT@@downstream.push(completedSum)@@BT@@.
5. When the source ends, the finisher emits the sum of the final batch if that batch still has elements.

@@BT@@Math.addExact@@BT@@ is used to detect @@BT@@long@@BT@@ overflow rather than silently producing an incorrect result. If the sum exceeds the @@BT@@long@@BT@@ range, the addition throws an @@BT@@ArithmeticException@@BT@@.

### Using in a Stream

@@BT@@@@BT@@@@BT@@java
List<Long> batchTotals = Stream.of(4, 7, 2, 9, 1, 5, 3)
    .gather(sumBatches(3))
    .toList();

System.out.println(batchTotals); // [13, 15, 3]
@@BT@@@@BT@@@@BT@@

Progression:

| Batch | Elements received | Result |
|---|---|---:|
| 1 | 4, 7, 2 | 13 |
| 2 | 9, 1, 5 | 15 |
| 3 | 3 | 3 |

The first two batches are emitted as soon as three elements are collected. The last batch has only one element, so it is emitted in the finisher. If the source is empty, the state has no elements and the finisher emits no results.

## 4. Roles of Integrator and Downstream

The integrator is where each element is processed. It receives three parameters:

@@BT@@@@BT@@@@BT@@java
(state, element, downstream) -> {
    // update state
    // optionally push results downstream
    return true;
}
@@BT@@@@BT@@@@BT@@

@@BT@@state@@BT@@ is the state created by the initializer. @@BT@@element@@BT@@ is the current input element. @@BT@@downstream@@BT@@ represents the next step in the pipeline.

The @@BT@@downstream.push(result)@@BT@@ method passes a result downstream and returns a boolean:

- @@BT@@true@@BT@@: downstream still accepts data.
- @@BT@@false@@BT@@: downstream wants no more data; the integrator should return @@BT@@false@@BT@@ to request stopping elements from upstream.

If the integrator has not emitted a result yet, it usually returns @@BT@@true@@BT@@ to continue processing. You should not always return @@BT@@true@@BT@@ after a @@BT@@push@@BT@@ call returns @@BT@@false@@BT@@, because doing so prevents the gatherer from propagating downstream's stop request upstream.

### Integrating multiple results from one element

An integrator can call @@BT@@downstream.push(...)@@BT@@ multiple times for a single input element. This is useful when one element contains multiple values that need to be separated. If any push call returns false, the gatherer must stop emitting further results and return false from the integrator.

### Do not retain Downstream outside the invocation

@@BT@@Downstream@@BT@@ may only be used during the corresponding integrator or finisher invocation. Do not store the downstream reference in state, a static variable, or a task that runs later. State must also not be retained or shared across threads outside the lifecycle allowed by the API.

## 5. Roles of Initializer and Finisher

### Initializer creates a new state

The initializer is a @@BT@@Supplier<A>@@BT@@. It is called to create the state for a gatherer execution:

@@BT@@@@BT@@@@BT@@java
() -> new BatchState()
@@BT@@@@BT@@@@BT@@

A new state should be created each time the initializer is called. If you return the same shared mutable object for multiple runs, data from a previous run can leak into the next run and cause hard-to-detect bugs.

You can use a dedicated state class to give names to data fields and keep update logic centralized. For small state, an array or collection can also be used, though a dedicated class is usually easier to read and maintain.

### Finisher processes remaining data

The finisher runs after the gatherer has processed the input elements provided by upstream. It receives the final state and downstream, and can emit additional results.

In the batch-summing example, the finisher checks @@BT@@count@@BT@@:

@@BT@@@@BT@@@@BT@@java
(state, downstream) -> {
    if (state.count > 0) {
        downstream.push(state.sum);
    }
}
@@BT@@@@BT@@@@BT@@

If there are no remaining elements, the finisher does nothing. If there is an incomplete batch, the finisher emits the sum of that batch. For other gatherers, the finisher can flush a buffer, emit final statistics, or finalize an accumulated result.

If the gatherer needs no final action, use the @@BT@@ofSequential(initializer, integrator)@@BT@@ overload without a finisher.

## 6. Why is there no Combiner?

A gatherer can support parallelism if it has a combiner to merge states from different data partitions. @@BT@@Gatherer.ofSequential@@BT@@ does not accept a combiner; it uses Gatherer's default combiner, which only allows sequential evaluation.

This is appropriate when:

- Results depend on element arrival order.
- The state has no equivalent merge operation across parts.
- Splitting data would alter the semantics of the transformation.
- Processing needs to remain simple and easy to verify.

For example, computing a running total requires keeping the sum of all previous elements. If the source is split into multiple partitions, each partition has its own local sum. To run in parallel while still producing the exact prefix sum, an extra combining and offset-compensation step for each partition would have to be designed. @@BT@@ofSequential@@BT@@ avoids assuming that state can be combined trivially.

If the problem can combine state correctly and benefits from running in parallel, consider @@BT@@Gatherer.of(initializer, integrator, combiner, finisher)@@BT@@. The combiner must preserve the exact semantics of the transformation; simply summing state or concatenating collections is not always sufficient.

Even if the source Stream is created with @@BT@@parallelStream()@@BT@@, do not expect a sequential gatherer to be parallelized. Choose the factory based on state characteristics, not on wanting to enable a parallel stream.

## 7. Another sequential example: emitting only when the value changes

Another case is removing consecutive duplicate values. We need to remember the last emitted element:

@@BT@@@@BT@@@@BT@@java
static final class DistinctState<T> {
    boolean hasPrevious;
    T previous;
}

static <T> Gatherer<T, DistinctState<T>, T> distinctConsecutive() {
    return Gatherer.ofSequential(
        DistinctState<T>::new,
        (state, value, downstream) -> {
            if (state.hasPrevious && Objects.equals(state.previous, value)) {
                return true;
            }

            state.previous = value;
            state.hasPrevious = true;
            return downstream.push(value);
        }
    );
}
@@BT@@@@BT@@@@BT@@

Usage:

@@BT@@@@BT@@@@BT@@java
List<String> result = Stream.of("A", "A", "B", "B", "B", "C", "A", "A")
    .gather(distinctConsecutive())
    .toList();

System.out.println(result); // [A, B, C, A]
@@BT@@@@BT@@@@BT@@

The gatherer only removes adjacent duplicates. The value @@BT@@A@@BT@@ reappearing after @@BT@@C@@BT@@ is still kept. This does not remove all duplicate elements across the entire Stream like @@BT@@distinct()@@BT@@.

The state must update @@BT@@previous@@BT@@ and @@BT@@hasPrevious@@BT@@ before returning the result from downstream. If downstream rejects the element, the integrator propagates false to stop receiving further elements.

## 8. Considerations when designing and using

| Issue | Solution |
|---|---|
| State shared across runs | Create a new state object in the initializer |
| Final results still in buffer | Use a finisher to flush or emit the remainder |
| Downstream rejected data | Return the false result of @@BT@@downstream.push@@BT@@ |
| Transformation depends on encounter order | Use a sequential gatherer on a source with encounter order |
| Parallel processing needed | Design a semantically valid combiner and use @@BT@@Gatherer.of@@BT@@ |
| Overflow risk | Use @@BT@@Math.addExact@@BT@@ or appropriate validation rules |
| Resources or state with a dedicated lifecycle | Release and finalize properly within processing scope; do not retain downstream after the call |

Some practical principles:

- Do not store mutable state in a shared field of the gatherer.
- Do not assume the integrator is called only once or receives only one element.
- Do not ignore the boolean value returned from @@BT@@downstream.push@@BT@@.
- Keep the initializer, integrator, and finisher behaving consistently, without depending on external pipeline data in ways that cause non-deterministic results.
- Clearly define how empty sources and incomplete data at the end of the source are handled.
- If order matters, ensure the source has an encounter order and avoid stripping order with @@BT@@unordered()@@BT@@.

## 9. When to use ofSequential instead of a built-in gatherer?

Java already provides several built-in gatherers in @@BT@@Gatherers@@BT@@, such as @@BT@@scan@@BT@@, @@BT@@fold@@BT@@, @@BT@@windowFixed@@BT@@, and @@BT@@windowSliding@@BT@@. Those APIs should be used if they already meet the requirement.

Define a custom @@BT@@Gatherer.ofSequential@@BT@@ when business logic has custom state, emission rules, or final actions that built-in gatherers cannot express directly.

| Need | Choice |
|---|---|
| Standard prefix accumulation | @@BT@@Gatherers.scan@@BT@@ |
| Fixed-size windows | @@BT@@Gatherers.windowFixed@@BT@@ |
| Sliding windows | @@BT@@Gatherers.windowSliding@@BT@@ |
| Accumulating into a single final result | @@BT@@Gatherers.fold@@BT@@ |
| Custom state, sequential processing, optional final flush | @@BT@@Gatherer.ofSequential(...)@@BT@@ |
| State that can be validly merged for parallel processing | @@BT@@Gatherer.of(...)@@BT@@ |

## Conclusion

@@BT@@Gatherer.ofSequential@@BT@@ is the right choice for designing stateful intermediate transformations that must be processed sequentially. The initializer creates a dedicated state for an execution, the integrator updates state and pushes results downstream, and the finisher handles any remaining data when the source ends.

When designing a gatherer, clearly identify what the state holds, when to emit results, how to close out the final batch, and how to respond when downstream stops accepting data. If the state cannot be safely combined, keep the gatherer sequential. If parallelism is needed, you must design a combiner with correct semantics rather than just swapping the factory.

Stream Gatherers have been stable since Java 24. Using @@BT@@Gatherer.ofSequential@@BT@@ in modern JDKs requires no preview flags.

## References

- [JEP 461: Stream Gatherers (Preview), JDK 22](https://openjdk.org/jeps/461)
- [JEP 473: Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
- [JEP 485: Stream Gatherers, JDK 24](https://openjdk.org/jeps/485)
- [Java SE 24 API — Gatherer.ofSequential](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 24 API — Stream.gather](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [Oracle Java 24 — Stream Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html)
