# Empty Streams, Final Groups, and Short-Circuiting Operations

When using `Stream.gather()`, the result depends not only on the input elements, but also on how the Gatherer maintains state and when it emits results. Three scenarios that must be checked carefully are a source with no elements, a source ending when the final group has not reached full size, and a pipeline stopping before reading the entire source.

These situations arise frequently when splitting data into batches, computing running totals, finding the first element matching a condition, or processing infinite sources. Without understanding a Gatherer's termination behavior, a program can miss the final group, wait forever for an unemitted result, or misjudge how many elements were consumed.

In Java 23, Stream Gatherers were still in their second Preview under JEP 473. As of Java 24, JEP 485 standardized `Stream.gather()`, `Gatherer`, and the implementations in `Gatherers`. The rules and examples below use the stable API present in modern JDKs.

## 1. What Happens When the Source Stream Is Empty?

A Gatherer can emit results immediately upon receiving elements, buffer elements while waiting for more data, or only emit a result in `finisher()` when upstream finishes. Therefore, an empty source does not mean every Gatherer produces the same result.

| Gatherer | Result on Empty Source | Reason |
| --- | --- | --- |
| `windowFixed(size)` | Empty Stream | No elements to form a window |
| `windowSliding(size)` | Empty Stream | No elements to form a window |
| `scan(initial, scanner)` | Empty Stream | No input elements to produce a prefix value |
| `fold(initial, folder)` | One element equal to the initial value | Finisher emits the final accumulated state |
| `mapConcurrent(max, mapper)` | Empty Stream | Mapper is never invoked because there are no input elements |

Example:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> fixed = Stream.<Integer>empty()
        .gather(Gatherers.windowFixed(3))
        .toList();

List<Integer> scanned = Stream.<Integer>empty()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

List<Integer> folded = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

System.out.println(fixed);   // []
System.out.println(scanned); // []
System.out.println(folded);  // [0]
```

The easiest point to confuse is `scan()` vs. `fold()`. Both accept an initial value, yet `scan()` emits a new value after each input element. It does not emit the initial value on its own. `fold()` retains the accumulated value and emits a single final result during the finishing stage, so an empty source still produces the initial value.

If `findFirst()` is used instead of `toList()`, the difference remains:

```java
var scanResult = Stream.<Integer>empty()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .findFirst();

var foldResult = Stream.<Integer>empty()
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .findFirst();

System.out.println(scanResult); // Optional.empty
System.out.println(foldResult); // Optional[0]
```

Predicate-checking terminal operations also have their own rules on an empty source: `anyMatch()` returns `false`; `allMatch()` and `noneMatch()` return `true`. The predicate is never called because there are no elements to test. This is a logical rule of Stream, not a behavior specific to Gatherer.

## 2. The Final Group of `windowFixed()`

`Gatherers.windowFixed(size)` splits elements into consecutive, non-overlapping groups. Each complete window is emitted as soon as it reaches the requested size. When upstream ends normally, if there are remaining elements that do not fill a full window, the Gatherer emits the final group with those remaining elements.

Example with a window size of 3:

```java
List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(batches);
```

Output:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

The `[7, 8]` group is still emitted even though it has only two elements. This is the specified behavior of `windowFixed()`, not a data error or a missing group.

Some edge cases:

| Input | `windowFixed(3)` |
| --- | --- |
| `[]` | `[]` |
| `[1]` | `[[1]]` |
| `[1, 2]` | `[[1, 2]]` |
| `[1, 2, 3]` | `[[1, 2, 3]]` |
| `[1, 2, 3, 4]` | `[[1, 2, 3], [4]]` |
| `[1, 2, 3, 4, 5, 6, 7]` | `[[1, 2, 3], [4, 5, 6], [7]]` |

The window lists returned by the API are `unmodifiable`. If you need to edit their contents, copy the window into a mutable list:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<ArrayList<Integer>> editableBatches = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowFixed(2))
        .map(ArrayList::new)
        .toList();
```

Do not choose an excessively large `windowSize` if the source is small or its size is unknown. The API notes that windows may be allocated contiguously and eagerly during evaluation, increasing temporary memory usage.

## 3. The Final Group of `windowSliding()`

`Gatherers.windowSliding(size)` creates windows with overlapping elements. Once `size` elements have been seen, each subsequent element produces a new window by dropping the oldest element and adding the new element.

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
```

Output:

```text
[[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6]]
```

Unlike `windowFixed()`, when the source has at least one full window, `windowSliding()` only emits full-sized windows. It does not emit shorter trailing tails such as `[5, 6]` or `[6]` after the final window.

If the entire source is shorter than `windowSize`, the API produces a single window containing all available elements. For example:

```java
List<List<Integer>> shortInput = Stream.of(10, 20)
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(shortInput); // [[10, 20]]
```

This rule can be summarized as follows:

- Empty source: no windows.
- Source has fewer than `windowSize` elements: one window containing the entire source.
- Source has at least `windowSize` elements: emits only full windows, sliding one element at a time in encounter order.

If business logic also requires an under-sized final window after full windows have been emitted, choose `windowFixed()` or write an appropriate custom Gatherer. Do not assume `windowSliding()` automatically emits short tails.

## 4. `scan()` and `fold()` When the Source Ends

Both Gatherers maintain accumulated state, but the timing of result emission differs.

### `scan()` Emits Each Prefix Value

```java
List<Integer> totals = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

System.out.println(totals); // [5, 8, 10, 14]
```

Each input element produces a new result. When the source ends, `scan()` does not need to emit any extra value in its finisher. If upstream ends before yielding any elements, the output is an empty Stream.

### `fold()` Emits Only the Final Result

```java
List<Integer> total = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

System.out.println(total); // [14]
```

`fold()` emits a single element after accumulating the entire input. If the source is empty, the accumulated value remains the one supplied by `initial`, so the result is `[0]` in this example.

This difference affects short-circuiting operations. `scan(...).findFirst()` can return after the first element because a prefix has already been emitted. `fold(...).findFirst()` must wait for upstream to finish so the Gatherer can produce the final result. If upstream is an infinite Stream, `fold()` cannot complete this way.

## 5. `limit()` and Short-Circuiting Terminal Operations

Because `gather()` is an intermediate operation, it does not consume data on its own when declared. Downstream steps can request fewer results than the entire source.

Some common short-circuiting operations:

| Operation | Kind | When It Stops |
| --- | --- | --- |
| `limit(n)` | Intermediate | Once `n` elements have been passed downstream |
| `takeWhile(predicate)` | Intermediate | Upon encountering the first element not matching the predicate |
| `findFirst()` | Terminal | Upon finding the first element in encounter order |
| `findAny()` | Terminal | Upon finding a matching element |
| `anyMatch(predicate)` | Terminal | When the predicate is true for an element |
| `allMatch(predicate)` | Terminal | Upon encountering the first element failing the predicate |
| `noneMatch(predicate)` | Terminal | Upon encountering the first element matching the predicate |

Example using an infinite source with `windowFixed()`:

```java
List<List<Integer>> firstTwoBatches = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.windowFixed(3))
        .limit(2)
        .toList();

System.out.println(firstTwoBatches);
```

Output:

```text
[[1, 2, 3], [4, 5, 6]]
```

The pipeline only needs two windows, so it does not have to read the entire infinite source. With sequential processing, the Gatherer must receive three elements for each window before it can emit that window.

With a sliding window, to receive two windows of size 3, the Gatherer needs four input elements:

```java
List<List<Integer>> firstTwoWindows = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.windowSliding(3))
        .limit(2)
        .toList();

System.out.println(firstTwoWindows);
// [[1, 2, 3], [2, 3, 4]]
```

Point to remember: `limit(2)` limits the number of output elements; it does not mean the Gatherer only needs to read two input elements. A Gatherer may need to group or buffer multiple elements before emitting a result. With a parallel pipeline, the implementation may also pre-process more elements due to partitioning the source; do not use side effects to assume an exact number of source reads.

## 6. Short-Circuiting Inside a Custom Gatherer

Beyond downstream short-circuiting operations, a Gatherer can stop accepting input itself. `Gatherer.Integrator` returns a `boolean`:

- Returning `true`: continue accepting the next input element.
- Returning `false`: signal that the Gatherer needs no more elements; upstream processing is short-circuited.

Example of a Gatherer that emits only the first element meeting a threshold and then stops:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

class Demo {
    static Gatherer<Integer, ?, Integer> firstAtLeast(int threshold) {
        return Gatherer.of((Void state, Integer value,
                            Gatherer.Downstream<? super Integer> downstream) -> {
            if (value >= threshold) {
                downstream.push(value);
                return false; // No further input elements requested.
            }
            return true;
        });
    }

    public static void main(String[] args) {
        List<Integer> result = Stream.iterate(1, n -> n + 1)
                .gather(firstAtLeast(5))
                .toList();

        System.out.println(result); // [5]
    }
}
```

Upon encountering `5`, the integrator pushes the value downstream and returns `false`. The infinite source does not need to keep generating `6`, `7`, and subsequent elements.

If a Gatherer simply forwards an element downstream and has no stopping condition of its own, pass along the result of `downstream.push()`:

```java
return downstream.push(value);
```

`push()` returns `false` when downstream accepts no more elements. Returning this value allows the Gatherer to stop receiving input once subsequent steps have enough results. `Downstream.isRejecting()` can also check rejection status, though this is best-effort information; do not use it as a synchronization mechanism or for business state control.

An integrator declared as `Gatherer.Integrator.Greedy` commits to consuming all input and never proactively short-circuiting. Only use this kind when the logic genuinely never needs to stop early. If a stopping condition is needed, use a regular `Gatherer.Integrator`.

## 7. Finisher and Buffered Data

`finisher()` is where a Gatherer performs a final action when upstream finishes. It is commonly used to emit remaining buffered data that the integrator has not yet emitted as a complete result.

For example, a custom grouping Gatherer can hold elements in state, emit a full group as soon as it reaches size, and emit the remainder in the finisher. `windowFixed()` already provides this behavior, so there is no need to rewrite it if you only need fixed batches.

It is important to distinguish two termination modes:

- **Upstream ends normally:** the Gatherer gets the chance to finalize its state and emit the final group per its contract. This is when `windowFixed()` emits an under-sized final window.
- **Downstream needs no more results:** operations such as `limit()` or `findFirst()` can cause downstream to reject the next element. `Downstream.push()` may return `false`; the Gatherer should not assume it can still emit remaining buffered data.

Therefore, do not rely on always receiving an under-sized final group when the pipeline has terminated early. If business logic requires ensuring full processing and flushing the final data, use a terminal operation that consumes the entire source or design a dedicated completion workflow.

## 8. Choosing the Right Behavior for Each Case

| Need | Choice |
| --- | --- |
| Empty source produces no groups | `windowFixed()` or `windowSliding()` |
| Final fixed group is still kept even if under-sized | `windowFixed()` |
| Want only full sliding windows when the source is long enough | `windowSliding()` |
| Source shorter than window size still produces one group containing the entire source | `windowSliding()` |
| Need accumulated value after each element | `scan()` |
| Need a single final result, even when the source is empty | `fold()` |
| Need to take the first few results from an infinite source | `limit()` after an appropriate Gatherer |
| Need to stop upstream when a condition is met inside the Gatherer itself | Integrator returning `false` |
| Need to emit remaining buffered data when the source ends normally | Implement `finisher()` or use an appropriate built-in Gatherer |

Before using `limit()` or `findFirst()`, ask how many inputs the Gatherer needs to produce one output. `scan()` can emit after each element; `windowFixed(5)` must collect five elements for a full window; `fold()` waits until upstream finishes. The same downstream short-circuiting operation can therefore trigger different amounts of upstream work.

## 9. Status Across Java Versions

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 461 | First preview of Stream Gatherers |
| Java 23 | JEP 473 | Second preview |
| Java 24 | JEP 485 | Official, no preview flag required |
| Java 25 and later | — | Continues as a stable API |

If testing on JDK 23 is needed, preview must be enabled during compilation and execution. With JDK 24 and later, use the API directly without `--enable-preview`.

## References

- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — preview status in Java 23.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — feature standardized in Java 24.
- [Gatherers (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html) — official behavior of fixed windows, sliding windows, `scan`, `fold`, and `mapConcurrent`.
- [Gatherer (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html) — contract of initializer, integrator, combiner, finisher, and short-circuiting.
- [Gatherer.Downstream (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — meaning of `push()` and `isRejecting()`.
- [Stream (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html) — laziness, intermediate operations, and short-circuiting terminal operations.
