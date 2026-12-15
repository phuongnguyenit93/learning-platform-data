# `Gatherers.fold` for Accumulating and Emitting Results Upon Completion

`Gatherers.fold` is a stateful gatherer used to read stream elements in encounter order, update an accumulated value, and emit the result only after upstream completes. It fits when you need to turn many input elements into a single result while keeping that operation inside the `Stream` pipeline so subsequent intermediate operations can still be chained afterward.

Stream Gatherers was introduced as a preview feature in Java 22 and finalized as an official API starting in Java 24 via JEP 485. `Gatherers.fold` currently belongs to `java.util.stream.Gatherers` with `Since: 24`; therefore, the examples in this lesson use the standard API from JDK 24 onward without enabling preview features.

## 1. What Problem Does `fold` Solve?

A stream can contain many elements while an application needs only a single aggregated result after reading all the data. Examples:

- Joining all transaction IDs into a report string.
- Accumulating events in order to produce a final state.
- Iterating through records and building a multi-field summary object.
- Producing a result from an order-dependent fold that has no suitable combiner for splitting and merging partial results.

Terminal operations like `reduce` and `collect` already solve many aggregation tasks. The difference with `fold` is that it produces an **intermediate operation**: its output is still a `Stream`, usually containing a single result element. Consequently, you can chain `map`, `filter`, `flatMap`, or another gatherer after the fold completes.

For instance, `reduce` returns a terminal value directly:

```java
int total = Stream.of(10, 20, 30)
    .reduce(0, Integer::sum);
```

Whereas `fold` turns the accumulated result into a stream for continued processing:

```java
long total = Stream.of(10, 20, 30)
    .gather(Gatherers.fold(() -> 0L, (sum, value) -> sum + value))
    .findFirst()
    .orElseThrow();
```

In this example, the final result is `60L`.

## 2. Structure and Operation of `Gatherers.fold`

Method signature in current Java SE:

```java
public static <T, R> Gatherer<T, ?, R> fold(
    Supplier<R> initial,
    BiFunction<? super R, ? super T, ? extends R> folder
)
```

Meaning of the two parameters:

| Parameter | Role |
| --- | --- |
| `initial` | `Supplier` that creates the initial accumulated value for each gatherer execution. |
| `folder` | Function that takes the current accumulated value and the next input element, and returns the new accumulated value. |

`T` is the input element type, while `R` is both the accumulated result type and the output element type. These two types do not need to be the same. For example, the input stream can be `Stream<Order>` while the fold result is `SalesSummary`.

Processing proceeds sequentially:

1. When the pipeline executes, `initial.get()` creates the initial state.
2. For each upstream element, `folder` receives the current state and that element.
3. The `R` value returned by `folder` becomes the state for the next step.
4. When upstream ends, `fold` emits the final state to the next operation.

```mermaid
flowchart TD
    Start[Start pipeline execution] --> Init[initial.get creates state R]
    Init --> Next[Receive next element T]
    Next --> Folder[folder applies current R and T]
    Folder --> State[Update new state R]
    State --> More{More upstream elements?}
    More -->|Yes| Next
    More -->|No| Emit[Emit one final result R]
    Emit --> Downstream[Downstream operation continues processing]
```

Crucially, `fold` does not emit intermediate states after each element. It holds state throughout traversal and emits only one result when upstream finishes. Assuming no exceptions occur during processing, this gatherer emits exactly one element, even when upstream is empty (in which case the element is the initial value).

## 3. Basic Example: Accumulating a Sum

The following example sums integers into a `long` value:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FoldSumExample {
    public static void main(String[] args) {
        long total = Stream.of(10, 20, 30, 40)
            .gather(Gatherers.fold(
                () -> 0L,
                (sum, value) -> sum + value
            ))
            .findFirst()
            .orElseThrow();

        System.out.println(total); // 100
    }
}
```

In this code:

- `() -> 0L` creates the initial value.
- `(sum, value) -> sum + value` updates the sum after each element.
- `gather(...)` puts the fold result back into the pipeline as a `Stream<Long>`.
- `findFirst()` retrieves the single element emitted by `fold`.

If you only need a simple arithmetic sum, `mapToLong(...).sum()` or `reduce(...)` is usually more concise. This example illustrates `fold`'s accumulation model; the benefits of `fold` become clearer when the result must stay inside the pipeline or the fold is stateful and order-dependent.

## 4. Practical Example: Building a String Report After Reading All Data

Suppose an application needs to build a report line from order IDs in their order of appearance. A `StringBuilder` can be used as the accumulated state:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FoldReportExample {
    public static void main(String[] args) {
        String report = Stream.of("ORD-101", "ORD-102", "ORD-103")
            .gather(Gatherers.fold(
                StringBuilder::new,
                (builder, orderId) -> {
                    if (!builder.isEmpty()) {
                        builder.append(", ");
                    }
                    return builder.append(orderId);
                }
            ))
            .map(StringBuilder::toString)
            .findFirst()
            .orElseThrow();

        System.out.println(report);
        // ORD-101, ORD-102, ORD-103
    }
}
```

`StringBuilder::new` creates a new builder for the execution. `folder` appends the order ID to the builder and returns the same builder as the next state. Because the builder is emitted downstream only after upstream finishes, `map(StringBuilder::toString)` can convert it to an immutable string for further use.

Avoid writing `result + element` for repeated string concatenation on large datasets: each concatenation can allocate a new string and copy the accumulated content. A mutable accumulator such as `StringBuilder` avoids allocating new strings at every step.

## 5. Empty Streams and the Initial Value

`initial` is not merely the state before the first element. If upstream is empty, the value produced by `initial` is itself the fold result emitted downstream.

```java
String result = Stream.<String>empty()
    .gather(Gatherers.fold(
        () -> "NO DATA",
        (current, value) -> current + value
    ))
    .findFirst()
    .orElseThrow();

System.out.println(result); // NO DATA
```

Therefore, with `Gatherers.fold`, the output stream contains one element holding the initial value when upstream is empty, provided execution does not throw an exception. This differs from `Stream.empty().reduce(BinaryOperator)`, which returns `Optional.empty()`.

Choose an `initial` value that fits the business meaning. For addition, `0` is typically the identity value. For string concatenation, you can use an empty string or an empty builder. For a report, you might use a summary object representing the no-data state.

`initial` is a `Supplier` because each execution requires its own state. If the accumulator is mutable, create a new instance inside the supplier; do not return a shared mutable object across multiple pipeline executions.

## 6. `fold` Emits Only the Final Result, Unlike `scan`

Both `Gatherers.fold` and `Gatherers.scan` accept an initial supplier and a state-update function, but their emission behavior differs:

| Characteristic | `Gatherers.fold` | `Gatherers.scan` |
| --- | --- | --- |
| Purpose | Produce the final aggregated result | Produce step-by-step cumulative results (prefix scan) |
| Emission timing | When upstream finishes | After each input element |
| Number of results | One result, even when upstream is empty (the initial value) | One result per input element |
| Example with `1, 2, 3` and addition | `6` | `1, 3, 6` |

Example:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

var finalTotal = Stream.of(1, 2, 3)
    .gather(Gatherers.fold(() -> 0, Integer::sum))
    .toList();

var runningTotals = Stream.of(1, 2, 3)
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .toList();

System.out.println(finalTotal);   // [6]
System.out.println(runningTotals); // [1, 3, 6]
```

Choose `fold` when downstream needs only the final result. Choose `scan` when you need to observe each intermediate accumulated state, such as balances after each transaction or running revenue totals per record.

## 7. Combining fold with Other Operations

Because `gather` is an intermediate operation, you can continue processing the result after `fold`:

```java
String summary = Stream.of("java", "stream", "gatherer")
    .gather(Gatherers.fold(
        StringBuilder::new,
        (builder, word) -> builder.append(word).append(' ')
    ))
    .map(StringBuilder::toString)
    .map(String::strip)
    .map(String::toUpperCase)
    .findFirst()
    .orElseThrow();

System.out.println(summary); // JAVA STREAM GATHERER
```

You can combine multiple gatherers using `andThen` or consecutive `gather` calls. For example, if a preceding gatherer produces intermediate cumulative values via `scan`, a subsequent `fold` can aggregate those values into a final result:

```java
var cumulativeSummary = Stream.of(1, 2, 3, 4)
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .gather(Gatherers.fold(
        () -> new StringBuilder(),
        (builder, value) -> builder.append(value).append(' ')
    ))
    .map(StringBuilder::toString)
    .findFirst()
    .orElseThrow();

System.out.println(cumulativeSummary.strip()); // 1 3 6 10
```

The output of the preceding gatherer is `1, 3, 6, 10`; `fold` receives these values one by one and emits the combined string only after upstream ends.

## 8. Processing Order, Parallel Streams, and Limitations

`Gatherers.fold` is designed for ordered folds, especially when no combiner can be provided to merge two independent accumulated states. The `folder` function is applied in the upstream's encounter order. Thus, for ordered streams, the result accurately reflects source element order.

`fold` does not supply a combiner to merge partial accumulators. Therefore, do not expect `parallel()` to split the fold into independent parts for speedup like a reduction with an appropriate combiner. If parallel computation is needed, consider `reduce` or `collect` with an associative accumulator and combiner suited to the problem.

An important consequence is that `fold` must wait for upstream to finish before emitting a result. If used on an infinite stream or a stream that never completes, downstream will never receive the final result. Even if followed by `findFirst()`, `fold` still must consume all of upstream before it can emit its own first element.

If the `folder` function throws an exception, stream processing terminates with that exception and no complete fold result is emitted. Both `initial` and `folder` must not be `null`; if either parameter is `null`, the factory method throws `NullPointerException`.

## 9. When Should You Use `Gatherers.fold`?

Use `Gatherers.fold` when:

- You need to accumulate multiple elements into a single result.
- The result needs to remain inside the pipeline to chain additional operations.
- The fold depends on encounter order or lacks a valid combiner.
- You need to maintain a structured accumulated state, such as a builder or summary object.

Prefer `reduce` or `collect` when they describe the task more clearly, especially for associative folds that need parallel support. Use `scan` if you need to emit state after each element instead of only the final result.

## 10. Key Takeaways

`Gatherers.fold(initial, folder)` creates a stateful, ordered gatherer that receives each upstream element to update state `R`. When upstream completes, it emits a single aggregated result. If the input stream is empty, the emitted result is the value produced by `initial`.

Unlike `reduce`, `fold` is an intermediate operation and lets the pipeline continue after accumulation. Unlike `scan`, `fold` does not emit intermediate states. Because it has no combiner to merge accumulators, use it for ordered folds and avoid expecting parallel stream speedups. The `Gatherers.fold` API is standard from Java 24 onward.

## References

- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Stream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [Stream Gatherers — Java Core Libraries Developer's Guide](https://docs.oracle.com/en/java/javase/26/core/stream-gatherers.html)
