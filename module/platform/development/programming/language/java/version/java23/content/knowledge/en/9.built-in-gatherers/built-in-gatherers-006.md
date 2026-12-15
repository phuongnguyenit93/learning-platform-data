# Sliding Windows with `Gatherers.windowSliding`

> Applicability: JDK 24 and later. Stream Gatherers were finalized under JEP 485 in Java 24. On JDK 25–27, `Stream.gather(...)` and `Gatherers.windowSliding(...)` are stable APIs, with no need to enable `--enable-preview`.

`Gatherers.windowSliding(int windowSize)` divides elements of a stream into windows with overlapping elements. After the first window, each subsequent window drops the oldest element of the previous window and appends the next element from the stream. The gatherer preserves element encounter order and emits a `Stream<List<T>>` for downstream steps to continue processing.

This is a suitable approach for computing moving averages, detecting trends across consecutive patterns, comparing adjacent groups of transactions, or analyzing event sequences by element count. Window size is measured in element count, not time.

## 1. How It Works

Example with eight numbers and a window size of three:

```java
Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
      .gather(Gatherers.windowSliding(3))
      .toList();
```

Output:

```text
[[1, 2, 3],
 [2, 3, 4],
 [3, 4, 5],
 [4, 5, 6],
 [5, 6, 7],
 [6, 7, 8]]
```

Consecutive windows share two elements. Moving from `[1, 2, 3]` to `[2, 3, 4]`, element `1` leaves the window and element `4` is added. The process continues until no new elements remain.

`windowSliding` is a many-to-many intermediate operation. It does not terminate the pipeline. Operations such as `map`, `filter`, `toList`, or `forEach` can still be chained after `gather(...)`.

## 2. Complete Runnable Example

The following example runs directly on JDK 24 and later:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindowDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowSliding(3))
                .toList();

        windows.forEach(System.out::println);
    }
}
```

Output:

```text
[10, 20, 30]
[20, 30, 40]
[30, 40, 50]
```

The pipeline's data type changes at each step:

| Expression | Result Type |
| --- | --- |
| `Stream.of(10, 20, 30, 40, 50)` | `Stream<Integer>` |
| `.gather(Gatherers.windowSliding(3))` | `Stream<List<Integer>>` |
| `.toList()` | `List<List<Integer>>` |

The parameter `3` requests windows of at most three elements. With a source of at least three elements, each window is emitted once three elements have been received. Each time a new element arrives, the window slides by one position.

## 3. Handling Empty Streams and Streams Shorter Than the Window

`windowSliding` has specific behavior for edge cases:

| Input | `windowSize` | Result |
| --- | ---: | --- |
| Empty stream | `3` | No windows: `[]` |
| `[10, 20]` | `3` | One window containing all elements: `[[10, 20]]` |
| `[10, 20, 30]` | `3` | One full-sized window: `[[10, 20, 30]]` |
| `[10, 20, 30, 40]` | `3` | Two windows: `[[10, 20, 30], [20, 30, 40]]` |
| `[10, 20, 30]` | `1` | Each element is a separate window |

If the stream is non-empty and has fewer elements than `windowSize`, the gatherer emits exactly one short window containing all elements. When the stream has at least `windowSize` elements, windows are full-sized and slide one position at a time; the gatherer does not emit additional short trailing windows after the last full window.

The parameter must be greater than or equal to `1`. If `windowSize` is less than `1`, the method throws `IllegalArgumentException` immediately when creating the gatherer.

## 4. Calculating the Number of Windows

Let `n` be the number of input elements and `k` be a valid `windowSize`. The number of emitted windows is:

\[
W(n,k)=
\begin{cases}
0 & n=0 \\
1 & 0<n<k \\
n-k+1 & n\ge k
\end{cases}
\]

For example, with `n = 8` and `k = 3`, there are `8 - 3 + 1 = 6` windows. With `n = 2` and `k = 3`, there is only one short window containing two elements.

For an infinite stream, the number of windows is also infinite if the pipeline continues consuming the entire source. You can place a short-circuiting operation such as `limit(...)` after `gather(...)` to take only the required number of windows:

```java
List<List<Long>> firstFiveWindows = Stream.iterate(1L, n -> n + 1)
        .gather(Gatherers.windowSliding(3))
        .limit(5)
        .toList();
```

This pipeline only needs to emit the first five windows. `limit` placed after `gather` bounds the number of output windows; if `limit` is placed before `gather`, it bounds the number of input elements and therefore changes the number of windows that can be produced.

## 5. Comparison with `Gatherers.windowFixed`

`windowFixed` and `windowSliding` both group elements in encounter order into `List` instances, but their window movement differs:

| Characteristic | `windowFixed(3)` | `windowSliding(3)` |
| --- | --- | --- |
| Splitting style | Non-overlapping groups | Overlapping groups, sliding one element each time |
| Elements reused | No | Yes, the last two elements of the previous window remain in the next |
| Input `1..8` | `[[1,2,3], [4,5,6], [7,8]]` | `[[1,2,3], [2,3,4], [3,4,5], [4,5,6], [5,6,7], [6,7,8]]` |
| Final group when source exceeds size | May be shorter than `windowSize` | Does not emit short trailing windows |

Choose `windowFixed` when you need to split data into independent batches, such as sending record groups in batches. Choose `windowSliding` when each result needs the context of preceding elements, such as computing a moving average or comparing trends across consecutive intervals.

## 6. Computing a Moving Average

After creating windows, you can use `map` to turn each window into an aggregated value. Example of computing the average of three consecutive measurements:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class MovingAverageDemo {
    public static void main(String[] args) {
        List<Double> averages = Stream.of(10.0, 20.0, 30.0, 40.0, 50.0)
                .gather(Gatherers.windowSliding(3))
                .filter(window -> window.size() == 3)
                .map(window -> window.stream()
                        .mapToDouble(Double::doubleValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println(averages);
    }
}
```

Output:

```text
[20.0, 30.0, 40.0]
```

`filter(window -> window.size() == 3)` ensures the average is computed only on full three-element windows. In this example, the source has more elements than the window size so all windows are full; the filter becomes useful when the source might be shorter than the window or when the pipeline may receive variable-length data.

## 7. Combining with Other Stream Operations

Intermediate operations can be placed before or after `gather`, but their position changes the data that the windows observe.

**Filtering before creating windows:**

```java
List<List<Integer>> positiveWindows = Stream.of(-2, 1, 2, -1, 3, 4, 5)
        .filter(value -> value > 0)
        .gather(Gatherers.windowSliding(2))
        .toList();
```

The result is `[[1, 2], [2, 3], [3, 4], [4, 5]]`. Windows are formed from the filtered sequence `[1, 2, 3, 4, 5]`; negative numbers do not participate in any window.

**Filtering after creating windows:**

```java
List<List<Integer>> windowsWithoutSmallValues = Stream.of(-2, 1, 2, -1, 3, 4, 5)
        .gather(Gatherers.windowSliding(2))
        .filter(window -> window.stream().allMatch(value -> value > 0))
        .toList();
```

Here windows are first formed from the entire input sequence. Then the pipeline keeps only windows where all elements are positive. The result is `[[1, 2], [3, 4], [4, 5]]`.

You can chain `map`, `filter`, `distinct`, or another gatherer after `windowSliding` depending on the problem. Place each operation at the position matching the data semantics: filter before if invalid elements must not enter windows; filter after if windows must be formed on the original sequence before evaluating each group.

## 8. Immutability of Window Lists

Each `List<T>` emitted by `windowSliding` is an unmodifiable list. Calling mutating methods such as `add`, `remove`, `set`, or `clear` on a window will throw `UnsupportedOperationException`.

```java
var windows = Stream.of(1, 2, 3, 4)
        .gather(Gatherers.windowSliding(2))
        .toList();

var firstWindow = windows.get(0);
// firstWindow.add(99); // UnsupportedOperationException

var mutableCopy = new java.util.ArrayList<>(firstWindow);
mutableCopy.add(99);     // Valid: modifying a separate copy
```

`Stream.toList()` also returns an unmodifiable outer list. If you need to modify a window, make a copy with `new ArrayList<>(window)`. An unmodifiable list only protects the list structure; it does not make the objects inside immutable. If an element is an object with mutable state, code can still modify that object's state through its reference.

The Javadoc does not guarantee a concrete implementation type or serializability for the window lists. Therefore, do not cast the result to an implementation such as `ArrayList` and do not rely on internal list details.

## 9. Data Ordering and Performance Notes

Windows are groups of elements in *encounter order*. With ordered sources such as `List.stream()` or `Stream.of(...)`, element order within a window and the order of windows reflect the source order. If the source lacks a defined encounter order or the pipeline explicitly drops ordering constraints with `unordered()`, do not assume temporal or positional meaning for the windows.

A sliding window is a window by element count. `windowSliding(5)` takes five consecutive elements in encounter order; it does not mean five seconds, five minutes, or five days. For data with irregular timestamps, check timestamps or build time-window logic appropriate to the domain.

The Javadoc notes that for performance reasons, windows may be allocated *contiguously and eagerly*. Choosing a large window size for a small stream can consume significant memory while the operation is evaluated. Choose a `windowSize` just large enough for the task and avoid retaining all results if you only need to process each window in a terminal operation such as `forEach`.

Additionally:

- `windowSize` must be greater than `0`; validate configuration before building the pipeline if the size comes from user input or a configuration file.
- Because windows overlap, the same element can appear in multiple results. Do not update business state multiple times simply because an element appears across different windows.
- The source and intermediate operations before `gather` determine the actual elements entering the windows. Compute windows after applying the necessary filtering and sorting steps.
- If you only need non-overlapping groups, use `windowFixed`; if you need windows over real time intervals, use timestamp-based logic rather than element count alone.

## 10. Status Across Java Versions

| JDK | JEP | Stream Gatherers Status |
| --- | --- | --- |
| 22 | [JEP 461](https://openjdk.org/jeps/461) | 1st Preview |
| 23 | [JEP 473](https://openjdk.org/jeps/473) | 2nd Preview |
| 24 | [JEP 485](https://openjdk.org/jeps/485) | Stable feature; `Gatherers` and `Stream.gather` added to Java SE API |
| 25–27 | — | Continues as a stable API, no `--enable-preview` needed |

Because this module studies improvements appearing around Java 23, remember that Gatherers in Java 23 were still preview. The stable adoption milestone is JDK 24. For modern applications, target JDK 24 or later to use the official API and avoid depending on the JDK 22/23 preview releases.

## References

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 473 — Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Stream — Java SE 27 API (`gather`)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Stream Gatherers — Java SE 25 Core Libraries Guide](https://docs.oracle.com/en/java/javase/25/core/stream-gatherers.html)
