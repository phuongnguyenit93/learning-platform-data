# Stop Signals from Integrator and Handling Downstream Rejecting Further Data

## Custom Gatherers in Modern Java

Stream Gatherers allow building custom intermediate operations in the Stream API. The feature was finalized in JDK 24 under JEP 485; the examples in this article use the official API from JDK 24 onward, without needing to enable preview.

When a Gatherer sends results to the next step, it needs to know whether downstream is still accepting data. At the same time, the Gatherer itself may decide it has processed enough input data and does not want to receive the next element. These two situations are related, yet are represented by two `boolean` values on two different methods:

- `Downstream.push(R)` performs the operation of sending an output element to the next step and returns whether downstream can still accept more elements.
- `Integrator.integrate(A, T, Downstream)` indicates whether the integrator wants to continue receiving input elements.

Distinguishing the two signals helps a Gatherer stop at the right time, avoid unnecessary processing, and avoid sending data after the next step has rejected it.

## 1. Two boolean signals with different meanings

| API | `true` value | `false` value |
| --- | --- | --- |
| `downstream.push(result)` | Downstream can still accept more elements. | Downstream accepts no more elements; subsequent calls to `push` will also return `false`. |
| `integrate(state, element, downstream)` | The Gatherer wants to continue receiving the next input element. | The Gatherer stops integrating; the runtime treats it as if there are no more input elements to pass to that integrator. |

`push` describes the acceptance state of the subsequent step. `integrate` describes the current Gatherer's decision to continue or stop. These two values should not be treated as if they were the same signal.

Note: `push` returning `false` does not necessarily mean the element from the current call was not forwarded. This value indicates that downstream will accept no more elements after that call; therefore, understand it as a signal about the ability to send further elements.

One way to visualize it:

```text
Input element T
       |
       v
Integrator.integrate(state, T, downstream)
       |
       +---- may call downstream.push(R)
       |              |
       |              +-- true  -> downstream can still accept data
       |              +-- false -> downstream rejects further data
       |
       +---- returns true  -> integrator wants to receive the next T
       +---- returns false -> integrator ends receiving input
```

If a Gatherer only transforms or forwards elements, the result of `push` is usually returned directly from the integrator. If the Gatherer has its own stopping condition, it must combine that condition with the result of `push`.

## 2. Stopping decided by the integrator itself

An integrator can actively stop when the goal of the transformation has been reached. For example, a Gatherer can emit elements up to and including one that satisfies a condition, then stop immediately afterward. This is short-circuiting initiated by the Gatherer's logic, independent of whether downstream is still accepting data.

The following example creates a Gatherer that emits elements up through the first element satisfying `stopAfter`. The element that satisfies the condition is still sent downstream:

```java
import java.util.List;
import java.util.Optional;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

static <T> Gatherer<T, Void, T> takeThrough(
        Predicate<? super T> stopAfter) {

    Gatherer.Integrator<Void, T, T> integrator =
        Gatherer.Integrator.of((state, element, downstream) -> {
            // Try sending the current element to keep the stopping element in the result.
            if (!downstream.push(element)) {
                return false;
            }

            // If the current element meets the condition, do not receive further input.
            return !stopAfter.test(element);
        });

    return Gatherer.of(integrator);
}

List<Integer> result = Stream.of(2, 4, 6, 7, 8, 10)
    .gather(takeThrough(value -> value >= 7))
    .toList();

// [2, 4, 6, 7]
```

There are two paths returning `false` in the example:

1. `downstream.push(element)` returns `false`: the next step has refused to accept more results, so the Gatherer stops.
2. `stopAfter.test(element)` returns `true`: the Gatherer has sent the stopping element and actively terminates receiving input.

If you want to exclude the element triggering the stopping condition from the result, check the predicate before calling `push`:

```java
static <T> Gatherer<T, Void, T> takeWhile(
        Predicate<? super T> keep) {

    return Gatherer.of(
        Gatherer.Integrator.of((state, element, downstream) ->
            keep.test(element) && downstream.push(element)
        )
    );
}
```

With `takeWhile(value -> value < 7)`, the element `7` is not sent downstream and the integrator returns `false` at that element. In practice, prefer `Stream.takeWhile` when the semantics of the standard operation already meet the requirement; the custom Gatherer example here illustrates how to control the two stop signals.

When an integrator can stop on its own based on state or input value, create it using `Gatherer.Integrator.of(...)`. This type informs the runtime that the integrator can short-circuit and the boolean result of `integrate` must be examined.

## 3. Downstream refuses to accept more results

Downstream is the next stage in the pipeline. This stage may no longer need data because a subsequent operation already has enough results. Common examples are:

- `findFirst()` or `findAny()` has found the element to return.
- `anyMatch()` has found an element matching the condition.
- `allMatch()` has found an element not matching the condition.
- `limit(n)` has received the requested number of elements.
- Another Gatherer further down has finished receiving input.

When downstream accepts no more results, `push` returns `false`. If the current Gatherer has nothing left to do once downstream reports no longer accepting data, propagate that signal to the integrator by returning `false`:

```java
static <T> Gatherer<T, Void, T> forward() {
    return Gatherer.of(
        Gatherer.Integrator.of((state, element, downstream) ->
            downstream.push(element)
        )
    );
}

Optional<Integer> first = Stream.of(10, 20, 30, 40)
    .gather(forward())
    .findFirst();

// Optional[10]
```

`findFirst()` needs only the first element. Once downstream has its result, it can refuse to accept further data. `forward()` returns the result of `push` directly, so the Gatherer can stop integrating input when there are no more results to forward.

If the integrator ignores the result of `push` and always returns `true`, it asks to continue processing input even though downstream is no longer accepting results. This can create unnecessary work, especially when each element requires an expensive transformation.

## 4. Checking state with Downstream.isRejecting()

`Downstream.isRejecting()` indicates on a best-effort basis that downstream is already known not to want more elements. This method is useful when a Gatherer can avoid an expensive computation before calling `push`.

```java
static <T, R> Gatherer<T, Void, R> mapGatherer(
        Function<? super T, ? extends R> mapper) {

    return Gatherer.of(
        Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
            // Skip transformation if downstream is already known to reject data.
            if (downstream.isRejecting()) {
                return false;
            }

            // If rejection state is not yet known, try pushing and use the actual result.
            return downstream.push(mapper.apply(element));
        })
    );
}
```

There are three points to remember about `isRejecting()`:

1. This is best-effort information. `true` indicates downstream is already known to be rejecting; `false` only means it is not yet known whether downstream is rejecting.
2. The default implementation of the method returns `false`. Therefore, do not interpret `false` as a guarantee that the next `push` call will definitely succeed.
3. For the same downstream object, once the method has returned `true`, do not expect it to revert to `false`.

`push` remains the definitive result of a specific send operation. If `isRejecting()` returns `false`, perform `push` when there is a result to send and inspect its return value.

In the example above, the mapper is executed after the check to avoid computation when downstream is already rejecting. `Integrator.ofGreedy` is appropriate because the integrator does not stop on its own based on input values or state; it only reflects that downstream is no longer accepting data.

## 5. When to use Integrator.ofGreedy()

The API has two ways to create an integrator with different semantics:

| Factory | Guarantee | Suitable cases |
| --- | --- | --- |
| `Integrator.of(...)` | The integrator may actively return `false` to short-circuit. The runtime must inspect the result of `integrate`. | `takeWhile`, `takeThrough`, finding the first element with custom logic, or a Gatherer with its own managed input limit. |
| `Integrator.ofGreedy(...)` | The integrator never initiates short-circuiting itself; it consumes input and can only reflect that downstream wants no more data. | Forwarding, mapping, or per-element processing with no custom stopping condition. |

`Integrator.Greedy` is a semantic contract for runtime optimization. When an integrator is of this type, the implementation can assume it does not actively short-circuit and does not need to check the return value of `integrate`. Therefore, do not use `ofGreedy` for algorithms that may stop upon encountering a value, reaching a counter, or completing an internal condition.

Example of an integrator that forwards all elements and only reflects downstream status:

```java
static <T> Gatherer<T, Void, T> relayAll() {
    Gatherer.Integrator.Greedy<Void, T, T> integrator =
        Gatherer.Integrator.ofGreedy(
            (state, element, downstream) -> downstream.push(element)
        );

    return Gatherer.of(integrator);
}
```

When you need to stop according to a custom condition, switch to `Integrator.of`:

```java
Gatherer.Integrator<Void, Integer, Integer> stopAtTen =
    Gatherer.Integrator.of((state, value, downstream) -> {
        if (!downstream.push(value)) {
            return false;
        }

        return value < 10;
    });
```

Here, `10` is still sent downstream, and then the integrator returns `false` to terminate. This integrator must not be declared as `Greedy`, because it initiates short-circuiting itself based on the input value.

## 6. Combining the two signals without losing data

When a single integration step can both emit results and have a stopping condition, establish a clear processing order:

1. Decide whether the current element needs to be emitted downstream.
2. If it needs to be emitted, call `push` and check the result.
3. If `push` returns `false`, stop processing input because downstream accepts no more results.
4. If downstream still accepts data, check the Gatherer's stopping condition.
5. Return `true` only when both downstream can still accept results and the Gatherer still wants to process the next element.

For a Gatherer emitting one result per element, the following expression captures the rule above when the element satisfying `stopAfter` is kept:

```java
return downstream.push(element) && !stopAfter.test(element);
```

The `&&` operator evaluates from left to right and short-circuits. If `push` returns `false`, the predicate does not need to be called. If `push` returns `true`, the predicate's result decides whether the Gatherer continues receiving input.

When one element can emit multiple results, each `push` must be checked:

```java
static <T> Gatherer<T, Void, T> duplicate() {
    return Gatherer.of(
        Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
            if (!downstream.push(element)) {
                return false;
            }

            return downstream.push(element);
        })
    );
}
```

If the first `push` returns `false`, the second send is not performed. If the second returns `false`, the integrator reflects that downstream refuses further elements. This is still a greedy integrator because it does not stop on its own based on element contents; all stop signals come from downstream.

## 7. Finisher and short-circuiting

`finisher()` is the Gatherer's final callback, used to process state at the end of input or emit final results. However, you should not rely on the finisher to emit additional data after the integrator has returned `false`.

When the integrator short-circuits, downstream has already stopped accepting further results. Java's Core Libraries documentation states clearly that values a finisher attempts to push will not be forwarded if the integrator has returned `false`. If the finisher intends to send data, it should check `downstream.isRejecting()` before doing unnecessary work and must still check the result of `push`.

If the goal is to emit an aggregated result after all input has been read, let the integrator keep returning `true` until upstream ends, and then emit the result in the finisher. Do not use `return false` to signify that a value has been computed while expecting the finisher to send more results afterward.

## 8. Short-circuiting in parallel pipelines

With a Gatherer running in parallel, the input may be split into multiple partitions. One partition may detect a stopping condition while another partition has already started or processed its elements.

Results and state belonging to a later part of the encounter order may be discarded when an earlier partition short-circuits. Therefore:

- Do not rely on side effects in the integrator to assert that strictly only elements before the stopping point were processed.
- Do not use the number of integrator invocations as part of a business result.
- If the logic requires predictable stopping order or state tightly dependent on order, consider a sequential Gatherer using `Gatherer.ofSequential(...)`.
- If running in parallel, ensure the combiner and per-partition state remain correct even when a partition stops early.

Short-circuiting is a data-flow control mechanism, not a guarantee that all work already started in other partitions will be canceled instantaneously.

## 9. Common mistakes

- **Confusing `push(false)` with `integrate(false)`:** one value describes downstream accepting no more output, while the other describes the Gatherer stopping input consumption.
- **Ignoring the result of `push`:** the Gatherer keeps processing or computing even though downstream is no longer accepting results.
- **Treating `isRejecting() == false` as a guarantee:** this is only best-effort information; `push` must still be checked.
- **Using `ofGreedy` for an integrator with its own stopping condition:** the runtime is allowed to assume the integrator does not short-circuit and ignore the result of `integrate`.
- **Sending multiple results without checking each `push`:** after the first call returns `false`, subsequent sends will also fail.
- **Trying to emit results in the finisher after short-circuiting:** downstream may already have refused further data.
- **Using side effects to observe the exact stopping point in parallel execution:** other partitions may already have processed additional data.

## Conclusion

Use the result of `Downstream.push` to know whether downstream still accepts data, and use the result of `Integrator.integrate` to decide whether the Gatherer will accept the next input element. `isRejecting()` is a best-effort hint to avoid unnecessary work; `Integrator.ofGreedy` is a contract that the integrator does not short-circuit on its own. Once you understand these three APIs clearly, a Gatherer can cooperate properly with short-circuiting operations in a Stream pipeline and stop processing at the right layer.

## References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Integrator.Greedy — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html)
- [Gatherer.Downstream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Stream Gatherers — Java SE 26 Core Libraries Guide](https://docs.oracle.com/en/java/javase/26/core/stream-gatherers.html)
