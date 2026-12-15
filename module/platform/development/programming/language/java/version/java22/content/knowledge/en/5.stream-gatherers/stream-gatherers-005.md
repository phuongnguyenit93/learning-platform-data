# Gatherers.windowSliding for Sliding Windows and Consecutive Data

## 1. What Is a Sliding Window?

In many problems, a single element alone is not enough to make a decision. We need to inspect a group of consecutive elements, compute an aggregate value for that group, and then advance the group by one element to continue the analysis.

For example, given the number sequence `10, 12, 15, 13, 18` and a window size of `3`, the sliding windows are:

```text
[10, 12, 15]
     [12, 15, 13]
          [15, 13, 18]
```

Two consecutive windows share two elements. On each shift, the oldest element is dropped and the next element is added. This is how moving averages are calculated, nearby measurements are compared, upward or downward trends are detected, or sequences of consecutive events are analyzed.

`Gatherers.windowSliding(int windowSize)` brings this operation to the Stream API. It groups elements in encounter order into overlapping groups of the specified size.

## 2. API Status and Current Usage

Stream Gatherers was introduced in Java 22 as a preview feature via JEP 461, continued in preview in Java 23 via JEP 473, and became an official API in Java 24 via JEP 485. `Gatherers.windowSliding` is now a stable API in the `java.util.stream` package.

The examples in this lesson use Java 24 or later and do not require `--enable-preview`. The preview phase in Java 22/23 is purely historical development context, not a configuration that modern projects should use.

## 3. Basic Syntax

`windowSliding` takes a positive integer as the window size and returns a `Gatherer`:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class SlidingWindowExample {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(10, 12, 15, 13, 18)
                .gather(Gatherers.windowSliding(3))
                .toList();

        System.out.println(windows);
        // [[10, 12, 15], [12, 15, 13], [15, 13, 18]]
    }
}
```

Because `Stream.gather(...)` is an intermediate operation, the result is still a Stream. You can chain `map`, `filter`, `peek`, `limit`, `toList`, `forEach`, or other terminal operations.

Each window contains consecutive elements in the Stream's encounter order. For a Stream with an encounter order such as `List.stream()`, this order is typically the order of elements in the list. If data must be analyzed chronologically, ensure the source is already sorted by timestamp before creating windows.

## 4. How the Window Slides

Suppose the input has `N` elements and the window size is `W`:

- When `N == 0`, no windows are emitted.
- When `0 < N < W`, there is only one window containing all `N` elements.
- When `N >= W`, there are `N - W + 1` windows, each containing exactly `W` elements.
- `W` must be greater than or equal to `1`; if `W < 1`, the method throws `IllegalArgumentException`.
- When `W == 1`, each input element produces a window containing only that element.

Example with eight elements:

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowSliding(3))
        .toList();

// [1, 2, 3]
// [2, 3, 4]
// [3, 4, 5]
// [4, 5, 6]
// [5, 6, 7]
// [6, 7, 8]
```

There are six windows because `8 - 3 + 1 = 6`. The first element appears only in the first window; the last element appears only in the last window; middle elements can appear in multiple windows.

### 4.1. When the Stream Is Shorter Than the Window Size

Contrary to the common assumption that undersized windows are discarded, `windowSliding` emits a single window containing all elements if the Stream is non-empty but shorter than `windowSize`:

```java
List<List<Integer>> windows = Stream.of(4, 5)
        .gather(Gatherers.windowSliding(4))
        .toList();

System.out.println(windows); // [[4, 5]]
```

If the Stream is empty, the result is an empty list:

```java
List<List<Integer>> windows = Stream.<Integer>empty()
        .gather(Gatherers.windowSliding(4))
        .toList();

System.out.println(windows); // []
```

This is useful when processing small datasets: the program still receives a group of the available data to analyze. However, if business rules require every group to have a full `W` samples, check `window.size() == W` before computing.

### 4.2. Using with Infinite Streams

Because `gather` is an intermediate operation, you can chain `limit` downstream to take only the first few windows from an infinite source:

```java
List<List<Integer>> firstWindows = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.windowSliding(3))
        .limit(4)
        .toList();

System.out.println(firstWindows);
// [[1, 2, 3], [2, 3, 4], [3, 4, 5], [4, 5, 6]]
```

With an infinite source, the Gatherer emits the first window after receiving three elements, and then emits another window after each new element. There is no short trailing window because the source never ends. The terminal operation `toList()` in the example receives only four windows thanks to `limit(4)`.

## 5. Differences Between `windowSliding` and `windowFixed`

Both Gatherers group multiple elements into lists, but their shifting rules differ:

| Criterion | `windowSliding(W)` | `windowFixed(W)` |
|---|---|---|
| Shared elements between consecutive groups | Yes, up to `W - 1` elements | No |
| Shifting behavior | Advances by one new element at a time | Advances once a full new group is collected |
| Number of groups when `N >= W` | `N - W + 1` | `ceil(N / W)` |
| Last group | Full `W` elements when `N >= W` | Can be shorter than `W` |
| Common use cases | Moving average, trend detection, comparing adjacent events | Batching, sending data in chunks, pagination |

Example with the same input `[1, 2, 3, 4, 5]` and size `3`:

```java
var sliding = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowSliding(3))
        .toList();

var fixed = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(sliding); // [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
System.out.println(fixed);   // [[1, 2, 3], [4, 5]]
```

Choose `windowSliding` when you need to compare adjacent groups with overlapping elements. Choose `windowFixed` when you need to split data into independent batches.

## 6. Computing a Moving Average of Measurement Data

A common case is computing the average of the last three measurements to smooth out transient fluctuations.

```java
import java.time.Instant;
import java.util.List;
import java.util.stream.Gatherers;

record Measurement(Instant time, double temperature) {}

public class MovingAverageExample {
    public static void main(String[] args) {
        List<Measurement> measurements = List.of(
                new Measurement(Instant.parse("2026-01-01T00:00:00Z"), 20.0),
                new Measurement(Instant.parse("2026-01-01T00:01:00Z"), 21.0),
                new Measurement(Instant.parse("2026-01-01T00:02:00Z"), 23.0),
                new Measurement(Instant.parse("2026-01-01T00:03:00Z"), 22.0),
                new Measurement(Instant.parse("2026-01-01T00:04:00Z"), 24.0)
        );

        List<Double> averages = measurements.stream()
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToDouble(Measurement::temperature)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println(averages); // [21.333..., 22.0, 23.0]
    }
}
```

The results are computed across three groups:

| Window | Temperatures | Average |
|---|---|---:|
| 1 | 20, 21, 23 | 21.33 |
| 2 | 21, 23, 22 | 22.00 |
| 3 | 23, 22, 24 | 23.00 |

The snippet assumes `measurements` is already in chronological order. `windowSliding(3)` relies solely on encounter order; it does not inspect the `time` field, does not sort timestamps, and does not guarantee equal time intervals between samples.

## 7. Detecting Consecutive Increasing or Decreasing Data

Because each window contains adjacent elements, you can test patterns over a short sequence. For example, finding three consecutive measurements with strictly increasing values:

```java
record Reading(int sequence, double value) {}

static boolean hasThreeIncreasingValues(List<Reading> readings) {
    return readings.stream()
            .gather(Gatherers.windowSliding(3))
            .anyMatch(window ->
                    window.get(0).value() < window.get(1).value()
                    && window.get(1).value() < window.get(2).value());
}
```

`anyMatch` is a short-circuiting terminal operation. Once a window satisfies the condition, the Stream can stop processing subsequent elements. There is no need to pre-build a list of all windows when you only need to know whether a matching sequence exists.

You can use the same approach to detect three consecutive decreasing measurements, two consecutive invalid states, or a notable transaction pattern. The predicate inside `anyMatch` defines the business meaning; the Gatherer merely produces the consecutive groups.

## 8. Analyzing Pairs of Adjacent Events

With `windowSize = 2`, each window represents a pair of adjacent events. This fits generating state transitions or measuring intervals between events:

```java
import java.time.Instant;
import java.time.Duration;
import java.util.List;

record Event(String name, Instant time) {}

static List<String> transitions(List<Event> events) {
    return events.stream()
            .gather(Gatherers.windowSliding(2))
            .map(pair -> pair.get(0).name() + " -> " + pair.get(1).name())
            .toList();
}

static List<Duration> gaps(List<Event> events) {
    return events.stream()
            .gather(Gatherers.windowSliding(2))
            .map(pair -> Duration.between(pair.get(0).time(), pair.get(1).time()))
            .toList();
}
```

Given the events `CREATED`, `PAID`, `SHIPPED`, the transitions output is `CREATED -> PAID` and `PAID -> SHIPPED`. When calculating time gaps, the input data must be sorted by timestamp, and you need to decide how to handle duplicate or out-of-order timestamps.

## 9. Element-Count Windows Are Not Time-Based Windows

`windowSliding(W)` defines windows by **element count**, not by time duration. For instance, with `windowSliding(5)`, each window contains at most five consecutive records regardless of whether those five records span one second or one day.

If the requirement is "average over the last 10 minutes" or "group all events in each hour," `windowSliding` alone is not enough. You must also determine:

- Which timestamp is used: event time or processing time.
- How late-arriving data and out-of-order timestamps are handled.
- Whether the window advances every second, every minute, or on every new event.
- How boundary elements and intervals with no data are handled.

For finite, timestamp-sorted datasets, you can filter by a time cutoff and then use a Gatherer for fixed-count sample groups. For continuous event streams, time-based windows, watermarks, or late-arriving data require specialized logic; use a stream-processing framework or implement a custom Gatherer tailored to that time contract.

## 10. Encounter Order, Immutability, and Memory Cost

`windowSliding` creates groups according to encounter order. Therefore, being "consecutive" is only meaningful when the source's order is meaningful. Avoid calling `unordered()` before the Gatherer if results depend on preceding and succeeding elements.

Each emitted window list is *unmodifiable*. Mutating operations such as `add`, `remove`, or `set` throw `UnsupportedOperationException`:

```java
var firstWindow = Stream.of(1, 2, 3, 4)
        .gather(Gatherers.windowSliding(3))
        .findFirst()
        .orElseThrow();

// firstWindow.add(99); // UnsupportedOperationException

var editableCopy = new java.util.ArrayList<>(firstWindow);
editableCopy.add(99); // The copy can be modified.
```

Unmodifiability applies only to the window list structure; it does not make the objects inside immutable. If a window holds mutable objects, those objects can still be mutated through another reference. Window lists also do not guarantee a specific implementation type or serializability.

The Javadoc notes that windows may be allocated contiguously and eagerly for efficiency. Consequently, a large `windowSize` can use considerable memory during evaluation. If you subsequently call `toList()` to retain all windows, the application holds all results in memory as well; for large datasets, consider processing each window with `map` and aggregating or using an appropriate terminal operation instead of retaining every list.

Example keeping only the average of each window:

```java
List<Double> averages = values.stream()
        .gather(Gatherers.windowSliding(100))
        .map(window -> window.stream()
                .mapToDouble(Integer::doubleValue)
                .average()
                .orElseThrow())
        .toList();
```

The result stores only one floating-point number per window, rather than retaining all window lists in the final output.

## 11. Limitations and When to Use Another Gatherer

`windowSliding` fits when all windows have the same size and each new window advances by exactly one element. Consider other solutions if business requirements call for:

- Non-overlapping windows: use `Gatherers.windowFixed`.
- Step sizes larger than one element: write a custom Gatherer or filter windows by index after creation, depending on cost and data semantics.
- Data-dependent variable window sizes: write a custom stateful Gatherer.
- Time-based windows or termination-condition windows: build stateful logic checking timestamps/conditions, or use a dedicated stream-processing framework.
- Simply comparing two consecutive elements: `windowSliding(2)` is concise; if you only need to map each element independently, `map` remains more appropriate.

Additionally, `windowSize` must be greater than 0. Validate the parameter before constructing the pipeline if the size comes from configuration or user input:

```java
static <T> List<List<T>> slidingWindows(List<T> input, int windowSize) {
    if (windowSize < 1) {
        throw new IllegalArgumentException("windowSize must be greater than 0");
    }

    return input.stream()
            .gather(Gatherers.windowSliding(windowSize))
            .toList();
}
```

## 12. References

- [Java SE 26 API: Gatherers.windowSliding](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html#windowSliding(int)) — window rules, empty/short Stream cases, valid sizes, and list unmodifiability.
- [Java SE 26 API: Stream.gather](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — position of a Gatherer in a Stream pipeline.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — API finalization status in Java 24.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — history of the feature's introduction in Java 22.
