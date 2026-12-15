# `Downstream.push`, Rejection Signals, and Short-Circuiting

When writing a custom `Gatherer`, `Downstream.push(...)` sends results to the next stage in the Stream pipeline and returns a crucial signal: whether the next stage will still accept more elements. The integrator must translate this signal into the decision of whether to continue reading input elements or stop.

Stream Gatherers became a stable API in Java 24 via JEP 485. Java 22 (JEP 461) and Java 23 (JEP 473) were merely two preview phases before the API was finalized. On JDK 24 and later, use `Stream.gather(...)`, `Gatherer`, and `Gatherer.Downstream` as standard Java APIs without enabling `--enable-preview`.

## 1. Two Boolean Signals with Different Meanings

An integrator has the general form:

```java
boolean integrate(
    A state,
    T element,
    Gatherer.Downstream<? super R> downstream
)
```

It can process the input element, update state, and send zero, one, or many results via `downstream.push(...)`. There are two boolean values to distinguish:

| Signal | Who returns it? | Meaning |
| --- | --- | --- |
| `downstream.push(result)` | Downstream | `true` if the next stage can still accept more results; `false` if it accepts no more. |
| Return value of `integrate(...)` | Integrator | `true` if the Gatherer wants to process the next input element; `false` if the Gatherer wants to stop receiving input. |

The two signals are related but not identical. Downstream can reject results, forcing the Gatherer to stop reading input. In addition, the Gatherer itself can decide to stop because a domain condition has been met, even when downstream is still willing to accept more results.

## 2. Contract of `Downstream.push(...)`

`push(element)` attempts to pass an element to the next stage in the pipeline:

- Returns `true` when downstream still accepts more elements.
- Returns `false` when downstream no longer accepts any elements.
- Once one call returns `false`, subsequent calls on the same downstream will also return `false`.

Some later stages may terminate early, such as `limit(...)` having received enough elements or a terminal operation like `findFirst()` already having a result. When that happens, downstream rejects the next element, and the Gatherer needs to propagate the stop signal back toward the source.

For a transformation producing one output from one input, the right way is usually to return the result of `push` directly:

```java
Gatherer<Integer, ?, Integer> duplicateValue() {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) ->
            downstream.push(element * 2)
    );
}
```

If `push` returns `false`, the integrator also returns `false`. The Stream implementation will not pass any further source elements to that integrator.

## 3. Example: Emit the Final Element and Then Stop on a Custom Condition

Suppose we want to emit numbers from the start of a stream up through the first element greater than or equal to a threshold. The element hitting the threshold is still emitted; after that, the Gatherer stops.

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static Gatherer<Integer, ?, Integer> throughInclusive(int stopAt) {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) -> {

            // First push the current element downstream.
            boolean downstreamAcceptsMore = downstream.push(element);

            // Stop if downstream rejects or the Gatherer reached the threshold.
            return downstreamAcceptsMore && element < stopAt;
        }
    );
}

List<Integer> result = Stream.of(1, 2, 3, 4, 5, 6)
    .gather(throughInclusive(4))
    .toList();

System.out.println(result); // [1, 2, 3, 4]
```

At element `4`, `push(4)` still returns `true` because downstream is still accepting results. However, the condition `element < stopAt` is `false`, so the integrator returns `false` and does not read `5` or `6`. This is a stop decision made by the Gatherer itself.

If downstream rejects earlier—for example, if the pipeline has `.limit(2)` afterward—`push` returns `false`; the `&&` expression makes the integrator return `false` even before its own threshold is reached.

## 4. Propagating Signals from `.limit(...)` Back to the Source

The following example shows the Gatherer stopping source consumption as soon as downstream has received two elements:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger visited = new AtomicInteger();

List<Integer> firstTwo = Stream.iterate(1, n -> n + 1)
    .peek(ignored -> visited.incrementAndGet())
    .gather(throughInclusive(100))
    .limit(2)
    .toList();

System.out.println(firstTwo);       // [1, 2]
System.out.println(visited.get());  // 2
```

`limit(2)` accepts two results. When the Gatherer sends the second result, downstream reports that it needs no more elements. The integrator returns `false`, so the infinite source does not continue generating a third element. `peek` here is used solely to observe how many source elements passed through in the example; do not rely on side effects in `peek` for business logic.

## 5. Common Mistake: Ignoring the Return Value of `push`

The following code violates proper coordination with downstream:

```java
Gatherer<Integer, ?, Integer> ignoresRejection() {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) -> {
            downstream.push(element); // Ignores false
            return true;               // Still requests more input
        }
    );
}
```

If the downstream pipeline has called `.limit(2)`, subsequent `push` calls are all rejected. Yet the integrator always returns `true`, so the Gatherer keeps consuming inputs and doing work that no longer produces useful results. With an infinite source, the pipeline may never terminate.

Propagate the signal directly when each input produces one output:

```java
return downstream.push(element);
```

If there is a custom stop condition after emitting the current element:

```java
boolean accepted = downstream.push(element);
return accepted && !shouldStop(element);
```

When an integrator emits multiple results for one input, exit the loop immediately as soon as any `push` call returns `false`:

```java
for (Integer output : outputs) {
    if (!downstream.push(output)) {
        return false;
    }
}
return true;
```

## 6. When Emitting No Result, You Can Still Continue

Not every input produces an output. For a filtering Gatherer, if the current element does not satisfy the condition, there is no reason to stop the stream:

```java
static Gatherer<Integer, ?, Integer> positiveOnly() {
    return Gatherer.of(
        (Void unused, Integer element,
         Gatherer.Downstream<? super Integer> downstream) -> {
            if (element <= 0) {
                // Emit no result, but subsequent inputs may still match.
                return true;
            }

            return downstream.push(element);
        }
    );
}
```

The rule is: if `push` is not called, the integrator decides for itself whether it wants to process the next input. If `push` is called, examine its return value and typically propagate `false` upstream when downstream rejects.

## 7. What Is `isRejecting()` Used For?

`downstream.isRejecting()` indicates whether downstream **is known to** no longer want elements. This is best-effort information:

- If it returns `true`, downstream is already known to be rejecting; this state will not revert to `false` on the same instance.
- If it returns `false`, that does not guarantee the next `push` call will succeed. The default implementation of this method returns `false`, even when it does not know whether downstream will accept more.
- The return value of `push` is the direct signal for the current emission. Always handle the return value of `push`.

Inside the integrator, the simplest and most accurate approach is to propagate the result of `push` upstream. If the integrator already does this properly, it will not be called again after downstream rejects; therefore, checking `isRejecting()` at the beginning of each integration call is usually unnecessary.

`isRejecting()` is more useful inside a finisher. The finisher may run after the integrator has finished, even if the integrator returned `false`. If downstream already rejected during integration, the finisher can skip expensive computations or avoid producing extra results.

## 8. Example: Finisher Checks Downstream Before Emitting the Final Summary

The Gatherer below emits a running total after each input, then emits the final total in the finisher:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static Gatherer<Integer, long[], Long> runningValuesAndFinalSum() {
    return Gatherer.ofSequential(
        () -> new long[1],
        Gatherer.Integrator.of(
            (long[] sum, Integer element,
             Gatherer.Downstream<? super Long> downstream) -> {
                sum[0] += element;
                return downstream.push(sum[0]);
            }
        ),
        (long[] sum, Gatherer.Downstream<? super Long> downstream) -> {
            // Avoid emitting the final total and doing extra work when downstream has stopped.
            if (!downstream.isRejecting()) {
                downstream.push(sum[0]);
            }
        }
    );
}

System.out.println(
    Stream.of(1, 2, 3)
        .gather(runningValuesAndFinalSum())
        .toList()
); // [1, 3, 6, 6]

System.out.println(
    Stream.of(1, 2, 3, 4)
        .gather(runningValuesAndFinalSum())
        .limit(2)
        .toList()
); // [1, 3]
```

In the second pipeline, the second `push` call is rejected by downstream because `limit(2)` already has enough elements. The integrator returns `false`; afterward, the finisher is still invoked. `isRejecting()` indicates that downstream has rejected, so the finisher skips emitting the final total.

If the finisher emits multiple elements, check the result of each `push` call and stop the loop when `false` is returned. `isRejecting()` can help skip expensive preparation before the loop, but it does not replace checking each `push`.

## 9. Choosing the Right Integrator Type

`Gatherer.Integrator.of(...)` is used for an integrator that can return `false` to stop early. `Gatherer.Integrator.ofGreedy(...)` marks an integrator that will consume all inputs; a greedy integrator can only forward the signal that downstream wants no more results.

Therefore:

- Use `Integrator.of(...)` if the Gatherer has its own stop condition, such as stopping when hitting a threshold.
- Use `Integrator.ofGreedy(...)` if the integrator is guaranteed not to self-short-circuit and only needs to forward signals from downstream.
- Do not mark an integrator as greedy if it can return `false` based on business conditions.

## 10. Checklist When Writing a Gatherer

- [ ] Every call to `downstream.push(...)` handles its return value.
- [ ] When `push` returns `false`, the integrator returns `false` and does not attempt to emit more results.
- [ ] When the Gatherer meets its own stop condition, the integrator returns `false` even if the latest `push` returned `true`.
- [ ] When emitting no result for the current input, return `true` only if you still need to inspect the next input.
- [ ] The finisher checks `isRejecting()` before expensive work that may no longer be needed.
- [ ] A loop emitting multiple results in the finisher stops when `push` returns `false`.
- [ ] Only use `Integrator.ofGreedy(...)` when the integrator has no custom stop condition.
- [ ] Only add a combiner when states can be merged semantically; otherwise, use a sequential gatherer.

## Status and References

Stream Gatherers were finalized in Java 24 via JEP 485. On JDK 24 and later, the examples in this article require no preview flags. JEP 461 (Java 22) and JEP 473 (Java 23) are only relevant when reading or maintaining legacy preview code.

- [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485): official release starting in Java 24.
- [Oracle JDK 24 Release Notes – Stream Gatherers](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): confirms Stream Gatherers inclusion in the Java 24 library.
- [Java SE 27 API – Gatherer.Downstream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): contract of `push` and `isRejecting`.
- [Java SE 27 API – Gatherer.Integrator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html): meaning of integrator boolean return values and `ofGreedy`.
- [Java SE 27 API – Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): lifecycle of initializer, integrator, combiner, finisher, and short-circuit rules.
- [Dev.java – The Gatherer API](https://dev.java/learn/api/streams/gatherers/): propagating signals from downstream, handling rejection, and using `isRejecting()` in finishers.
