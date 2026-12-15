# Exercises: Batching, Consecutive Deduplication, and Windowed Event Aggregation

A custom Gatherer allows defining your own Stream intermediate operation when built-in operations do not accurately express how data needs to be grouped, filtered, or aggregated. This lesson builds three stateful gatherers: batching elements, removing adjacent duplicate values, and aggregating events by time windows.

Stream Gatherers were introduced as a preview feature in Java 22 and became an official API starting in Java 24 via JEP 485. The examples below use `Gatherer`, `Gatherer.Integrator`, and `Gatherer.Downstream` from `java.util.stream` in JDK 24 and later. This is the current API; no preview syntax or incubator modules from earlier Java versions are required.

## 1. When do you need to write your own Gatherer?

The Stream API has familiar intermediate operations like `map`, `filter`, `flatMap`, `distinct`, and terminal operations like `reduce`, `collect`. However, some problems need to keep state across elements, may emit multiple results while reading data, or need to perform a final operation when upstream ends.

Examples:

- **Batching:** read elements one by one and emit a list after every N elements; at the end of the stream, still emit the final batch if it has fewer than N elements.
- **Consecutive deduplication:** for the sequence `A, A, B, B, A`, emit only `A, B, A`. The value `A` reappearing after `B` is kept.
- **Windowed aggregation:** group events whose timestamps fall within the same time interval, then emit the count and total amount of the window when moving to the next window or when data ends.

`distinct()` cannot replace a consecutive-deduplication gatherer: `distinct()` removes any value ever seen before, whereas the problem here only compares against the immediately preceding element. `Collectors.groupingBy()` also differs from ordered batching because it groups by key and usually produces results after a terminal operation.

## 2. Model of a custom Gatherer

`Gatherer<T, A, R>` has three type parameters:

| Type | Meaning |
| --- | --- |
| `T` | Type of input elements from upstream. |
| `A` | Type of intermediate state managed by the gatherer; usually a mutable object. |
| `R` | Type of elements that the gatherer emits downstream. |

A gatherer is described by up to four functions:

1. **Initializer** creates a new state for each pipeline execution.
2. **Integrator** receives the state, the next element, and `Downstream`; it updates state, can emit zero, one, or multiple results, and returns whether to continue receiving elements.
3. **Combiner** combines two independent states when the gatherer supports parallel processing.
4. **Finisher** performs the final operation once upstream has completed, typically used to emit remaining buffered data.

Basic data flow:

```mermaid
flowchart TD
    Init[Initializer creates state A] --> Input[Receive element T]
    Input --> Integrator[Integrator updates state]
    Integrator --> Push{Results to emit?}
    Push -->|Yes| Downstream[downstream.push R]
    Push -->|No| Continue{Continue reading?}
    Downstream --> Continue
    Continue -->|Yes| Input
    Continue -->|No or end of input| Finisher[Finisher processes remaining state]
    Finisher --> Output[Complete Gatherer]
```

In an integrator, `downstream.push(value)` returns `true` if downstream still accepts results and `false` if downstream has rejected further data. The boolean return value from the integrator has a similar meaning for upstream: `false` requests stopping integration of subsequent elements. Therefore, when emitting a result in the integrator, you can often return the result of `downstream.push(...)` directly.

### Using the `Gatherer.ofSequential` factory method

For a gatherer that has state but no safe way to merge two states, `Gatherer.ofSequential(...)` is the direct choice. It takes an initializer, an integrator, and optionally a finisher. There is no combiner, so this gatherer is executed sequentially.

```java
return Gatherer.<T, State, R>ofSequential(
    State::new,
    Gatherer.Integrator.of((state, element, downstream) -> {
        // Update state and emit results if needed.
        return true;
    }),
    (state, downstream) -> {
        // Emit remaining data when upstream completes.
    }
);
```

`Gatherer.Integrator.of(...)` is used for integrators that may actively return `false` to finish early. If the integrator always processes all input and never short-circuits on its own, you can use `Gatherer.Integrator.ofGreedy(...)`. The examples below use `of(...)` because they need to forward the status from `downstream.push(...)`.

## 3. Exercise 1: Batching a stream into fixed batches

### Requirements

Write `batchesOf(batchSize)` that takes a stream and emits `List<T>` instances:

- Each full batch has exactly `batchSize` elements.
- Preserve encounter order.
- If the final batch has fewer elements, still emit that batch when upstream ends.
- If input is empty, emit no batches.
- `batchSize` must be greater than 0.

Example with `batchSize = 3`:

<text color="secondary" size="sm">Input</text>

`[1, 2, 3, 4, 5, 6, 7]`

<text color="secondary" size="sm">Output</text>

`[[1, 2, 3], [4, 5, 6], [7]]`

### Solution

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;

final class Batching {
    private Batching() {}

    private static final class BatchState<T> {
        final List<T> values = new ArrayList<>();
    }

    private static <T> List<T> immutableSnapshot(List<T> source) {
        return Collections.unmodifiableList(new ArrayList<>(source));
    }

    static <T> Gatherer<T, ?, List<T>> batchesOf(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be greater than 0");
        }

        return Gatherer.<T, BatchState<T>, List<T>>ofSequential(
            BatchState::new,
            Gatherer.Integrator.of((state, element, downstream) -> {
                state.values.add(element);

                if (state.values.size() < batchSize) {
                    return true;
                }

                List<T> completedBatch = immutableSnapshot(state.values);
                state.values.clear();
                return downstream.push(completedBatch);
            }),
            (state, downstream) -> {
                if (!state.values.isEmpty()) {
                    List<T> finalBatch = immutableSnapshot(state.values);
                    state.values.clear();
                    downstream.push(finalBatch);
                }
            }
        );
    }
}
```

The integrator adds elements to the buffer. Once the count is reached, it creates an independent snapshot, clears the buffer to prepare for the next batch, and emits the snapshot downstream. The finisher processes the remaining elements after upstream completes. The snapshot uses an unmodifiable copy so downstream cannot accidentally modify the gatherer's internal data; this approach still allows input elements to be `null`.

### Usage

```java
import java.util.List;
import java.util.stream.Stream;

final class BatchUsage {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
            .gather(Batching.batchesOf(3))
            .toList();

        System.out.println(batches);
        // [[1, 2, 3], [4, 5, 6], [7]]
    }
}
```

**Checks to verify:** a 6-element input must produce exactly two batches; a 7-element input must emit a single-element final batch; an empty input returns an empty list; `batchesOf(0)` and negative sizes must throw `IllegalArgumentException`.

## 4. Exercise 2: Removing consecutive duplicate elements

### Requirements

Write `distinctConsecutive()` that emits an element only if it differs from the most recently emitted element. Compare using `Objects.equals` to support arbitrary objects and `null` values.

Example:

`["A", "A", "B", "B", "A", "C", "C"]`

becomes:

`["A", "B", "A", "C"]`

### Solution

```java
import java.util.Objects;
import java.util.stream.Gatherer;

final class ConsecutiveDistinct {
    private ConsecutiveDistinct() {}

    private static final class LastValueState<T> {
        boolean hasPrevious;
        T previous;
    }

    static <T> Gatherer<T, ?, T> distinctConsecutive() {
        return Gatherer.<T, LastValueState<T>, T>ofSequential(
            LastValueState::new,
            Gatherer.Integrator.of((state, element, downstream) -> {
                if (downstream.isRejecting()) {
                    return false;
                }

                if (state.hasPrevious && Objects.equals(state.previous, element)) {
                    return true;
                }

                state.hasPrevious = true;
                state.previous = element;
                return downstream.push(element);
            })
        );
    }
}
```

The state only needs to hold the previous element and a flag indicating whether any element has been received yet. The `hasPrevious` flag is necessary because `null` can also be a valid element. If the current element equals the previous element, the integrator emits nothing. If it differs, it updates state and emits the current element.

`downstream.isRejecting()` indicates that downstream already knows it needs no more data. This check helps stop reading upstream early when possible; it is a best-effort hint, whereas `push` remains the operation that determines whether an element is accepted.

### Usage

```java
import java.util.List;
import java.util.stream.Stream;

final class DistinctUsage {
    public static void main(String[] args) {
        List<String> result = Stream.of("A", "A", "B", "B", "A", "C", "C")
            .gather(ConsecutiveDistinct.distinctConsecutive())
            .toList();

        System.out.println(result); // [A, B, A, C]
    }
}
```

**Checks to verify:** two equal elements separated by a different value must both be kept; a single-element input still emits that element; an empty input emits nothing; adjacent `null` elements emit only a single `null`.

## 5. Exercise 3: Aggregating events by time window

### Requirements and conventions

A system receives transaction events. Each event has a timestamp and a numeric amount. Aggregate the event count and total amount over fixed time windows, for example one window per minute.

To keep the solution understandable and give it deterministic semantics, the exercise establishes the following conventions:

- Windows are **tumbling windows**: non-overlapping, each event belongs to exactly one window.
- Windows are half-open `[startInclusive, endExclusive)`; an event at the exact start timestamp belongs to the new window.
- Window boundaries are aligned to the Unix epoch at millisecond resolution.
- Input must be sorted non-decreasingly by window start time. Late events belonging to an older window will be rejected.
- Emit only windows with at least one event; do not create empty windows during intervals with no data.
- When upstream ends, the finisher emits the last accumulating window.

Example with a one-minute window:

| Timestamp | Amount |
| --- | ---: |
| 10:00:02 | 100 |
| 10:00:35 | 50 |
| 10:01:05 | 70 |
| 10:01:50 | 30 |

The result consists of two windows: `[10:00, 10:01)` with 2 events and total 150; `[10:01, 10:02)` with 2 events and total 100.

### Solution

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.stream.Gatherer;

final class EventWindows {
    private EventWindows() {}

    record Event(Instant timestamp, long amount) {
        Event {
            Objects.requireNonNull(timestamp, "timestamp");
        }
    }

    record WindowSummary(
        Instant startInclusive,
        Instant endExclusive,
        long eventCount,
        long totalAmount
    ) {}

    private static final class WindowState {
        Instant windowStart;
        long eventCount;
        long totalAmount;

        WindowSummary snapshot(long widthMillis) {
            return new WindowSummary(
                windowStart,
                windowStart.plusMillis(widthMillis),
                eventCount,
                totalAmount
            );
        }

        void clear() {
            windowStart = null;
            eventCount = 0;
            totalAmount = 0;
        }
    }

    static Gatherer<Event, ?, WindowSummary> tumblingSum(Duration width) {
        Objects.requireNonNull(width, "width");
        long widthMillis = width.toMillis();

        if (widthMillis <= 0 || !width.equals(Duration.ofMillis(widthMillis))) {
            throw new IllegalArgumentException(
                "width must be a positive Duration with millisecond resolution"
            );
        }

        return Gatherer.<Event, WindowState, WindowSummary>ofSequential(
            WindowState::new,
            Gatherer.Integrator.of((state, event, downstream) -> {
                if (downstream.isRejecting()) {
                    return false;
                }

                Objects.requireNonNull(event, "event");
                long eventMillis = event.timestamp().toEpochMilli();
                long startMillis = Math.multiplyExact(
                    Math.floorDiv(eventMillis, widthMillis),
                    widthMillis
                );
                Instant bucketStart = Instant.ofEpochMilli(startMillis);

                if (state.windowStart == null) {
                    state.windowStart = bucketStart;
                } else if (bucketStart.isBefore(state.windowStart)) {
                    throw new IllegalArgumentException(
                        "Late event: input must be sorted by time window"
                    );
                } else if (bucketStart.isAfter(state.windowStart)) {
                    WindowSummary completed = state.snapshot(widthMillis);
                    state.clear();

                    if (!downstream.push(completed)) {
                        return false;
                    }

                    state.windowStart = bucketStart;
                }

                state.eventCount = Math.addExact(state.eventCount, 1);
                state.totalAmount = Math.addExact(state.totalAmount, event.amount());
                return true;
            }),
            (state, downstream) -> {
                if (state.windowStart != null) {
                    WindowSummary finalWindow = state.snapshot(widthMillis);
                    state.clear();
                    downstream.push(finalWindow);
                }
            }
        );
    }
}
```

The integrator computes the window start time using floor division on epoch milliseconds. While an event remains in the current window, it updates the count and total amount. When a new window is encountered, it takes a snapshot of the old window's result, clears state, and then pushes the result; if downstream rejects, the integrator returns `false` to stop. The finisher emits the remaining window when upstream ends.

`Math.addExact` helps detect overflow in the counter or total amount instead of silently producing an incorrect result. `Math.multiplyExact` also checks multiplication when aligning window boundaries.

### Usage

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;

final class WindowUsage {
    public static void main(String[] args) {
        List<EventWindows.Event> events = List.of(
            new EventWindows.Event(Instant.parse("2026-01-01T10:00:02Z"), 100),
            new EventWindows.Event(Instant.parse("2026-01-01T10:00:35Z"), 50),
            new EventWindows.Event(Instant.parse("2026-01-01T10:01:05Z"), 70),
            new EventWindows.Event(Instant.parse("2026-01-01T10:01:50Z"), 30)
        );

        List<EventWindows.WindowSummary> summaries = events.stream()
            .sorted(Comparator.comparing(EventWindows.Event::timestamp))
            .gather(EventWindows.tumblingSum(Duration.ofMinutes(1)))
            .toList();

        summaries.forEach(System.out::println);
    }
}
```

The output has two `WindowSummary` instances: the window starting at `10:00Z` has `eventCount = 2`, `totalAmount = 150`; the window starting at `10:01Z` has `eventCount = 2`, `totalAmount = 100`.

### Limitations of the window example

This is a time-window aggregation gatherer for sorted input. It is not a full event-time processor for late or out-of-order data. Real streaming systems typically need watermarks, late-event policies, state for multiple open windows, and mechanisms to re-emit or update results. If you need sliding windows or session windows, state storage and emission rules must also be extended.

Using `.sorted(...)` in the example keeps the exercise self-contained, though it requires collecting/sorting data before emitting results; for infinite streams, this approach is unsuitable. If the source already guarantees event-time order, you can omit the sort step and process directly.

## 6. Why do these three gatherers use `ofSequential`?

All three examples rely on mutable state and encounter order:

- Batching needs to group adjacent elements properly into batches and handle the final batch.
- Consecutive deduplication needs to know the last element of the previous segment.
- Event aggregation needs to know the currently open window and verify window ordering.

`Gatherer.ofSequential` ensures the integrator and finisher operate on a single sequential state. If using `Gatherer.of(...)` with a combiner, the application must define how to merge two independent states so the result matches processing the entire input in encounter order. An incorrect combiner can misalign batches, miss consecutive-duplicate boundaries, or aggregate windows inaccurately.

Do not add a combiner just to call `.parallel()`. Only implement a parallelizable gatherer when you can prove the correctness of partitioning, merging state, and emitting output. For these three exercises, the sequential version is easy to verify and matches the stated semantics.

## 7. Testing checklist for custom Gatherers

When finalizing a gatherer, test the following scenarios:

| Scenario | Batching | Consecutive distinct | Window aggregation |
| --- | --- | --- | --- |
| Empty input | Emits no batches | Emits no elements | Emits no windows |
| Single element | Emits a one-element batch in finisher | Emits that element | Emits the window containing it in finisher |
| Boundary | Full-size batch emitted immediately | Emits when value changes | Emits previous window on window transition |
| Final element | Incomplete batch still emitted | No flush needed | Final window emitted |
| Downstream rejects | Stops integration after push returns false | Stops integration after push returns false | Stops integration after push returns false |
| Invalid input | Batch size must be positive | No special elements forbidden | Timestamp must be valid and bucket non-decreasing |

In addition to output results, verify that state is not shared across two gatherer executions. The initializer must create a new state; do not store a shared buffer or mutable variable outside the supplier. The finisher only processes the current execution's state and must not retain a reference to `Downstream` after the callback finishes.

## 8. Key Takeaways

A custom Gatherer is a user-defined intermediate operation suited for stateful transformations that need control over when data is emitted. `Gatherer<T, A, R>` separates input, state, and output types. The initializer creates state, the integrator processes each element, downstream receives output, and the finisher emits remaining state when upstream ends. A combiner is only needed if you want to support parallel processing and can merge state accurately.

The three exercises demonstrate three common patterns: batching needs a buffer and a finisher; consecutive distinct only needs to remember the previous element; window aggregation needs state for the currently open window and a data-ordering policy. Start with `Gatherer.ofSequential` when you do not yet have a valid combiner, and only optimize for parallelism when you can prove semantics remain unchanged.

## References

- [Gatherer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Downstream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Gatherer.Integrator — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Stream — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [Stream Gatherers — Java Core Libraries Developer's Guide](https://docs.oracle.com/en/java/javase/26/core/stream-gatherers.html)
