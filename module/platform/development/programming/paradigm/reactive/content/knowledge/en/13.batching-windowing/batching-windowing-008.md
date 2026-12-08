# Overlapping Windows, Gaps, and Window Closing Conditions

In an event stream, it is sometimes necessary to split data into consecutive groups for batch processing, computing statistics, or pattern detection. A *window* is an inner publisher containing a segment of elements from the source stream. Unlike `buffer`, which collects elements into a collection and then emits that collection, `window` emits inner publishers so downstream can process data in each window reactively.

When creating windows, two things must be decided: when a new window opens and when the current window closes. If a new window opens before the old window closes, windows overlap and a single element can appear in multiple windows. If a new window only opens some distance after the previous window has ended, there are gaps between them and some elements belong to no window. Reactor supports these rules via `window` operators by size, time, predicate, or boundary publisher.

## 1. Window creates nested Flux streams

Given a `Flux<T>` source, the `window` operator returns a `Flux<Flux<T>>`: the outer publisher emits inner publishers, each representing one window:

```java
Flux<Flux<Integer>> windows = Flux.range(1, 10)
    .window(3);
```

`window(3)` splits the stream into windows of at most three elements. You can process each window by attaching an operator to the inner publisher:

```java
Flux<List<Integer>> batches = Flux.range(1, 10)
    .window(3)
    .concatMap(window -> window.collectList());
```

The result consists of lists `[1, 2, 3]`, `[4, 5, 6]`, `[7, 8, 9]`, and `[10]`. The final window is still emitted even though it has fewer than three elements because the source completed.

`window` is appropriate when you want to process elements in a streaming way inside each group, such as counting events, calling a service per group, or combining data by window. If you only need a `List<T>` after collecting, `buffer` can be simpler. With `window`, each window is a publisher, so you can continue applying reactive operators and managing backpressure for elements within the window.

## 2. Size and step determine overlap or gap

Reactor has the `window(maxSize, skip)` overload. `maxSize` is the maximum number of elements in each window; `skip` is the number of source elements between two consecutive window openings. These two values determine the relationship between windows:

- `skip == maxSize`: contiguous windows, with no overlap and no gaps.
- `skip < maxSize`: a new window opens before the previous one closes, creating overlap.
- `skip > maxSize`: the previous window closes before the next one opens, creating gaps.

| Configuration | Behavior | Consequence |
| --- | --- | --- |
| `window(3, 3)` | Opens a new window every three elements | Contiguous windows |
| `window(3, 2)` | Opens a new window every two elements; each holds up to three | Overlap of one element |
| `window(2, 4)` | Opens a new window every four elements; each holds up to two | Skips two elements between windows |

### Contiguous windows

```java
Flux.range(1, 8)
    .window(3, 3)
    .concatMap(window -> window.collectList());
```

```text
Source:     1  2  3  4  5  6  7  8
Window 1:  [1  2  3]
Window 2:           [4  5  6]
Window 3:                    [7  8]
```

Each element belongs to exactly one window. The final window has two elements because the source ends before reaching three.

### Overlapping windows

When `maxSize` is greater than `skip`, a single element can belong to multiple windows:

```java
Flux.range(1, 8)
    .window(3, 2)
    .concatMap(window -> window.collectList());
```

```text
Source:     1  2  3  4  5  6  7  8
Window 1:  [1  2  3]
Window 2:        [3  4  5]
Window 3:              [5  6  7]
Window 4:                    [7  8]
```

Here, a new window starts every two source elements, while each window holds at most three elements. Values `3`, `5`, and `7` appear in two windows. This is intentional behavior, useful when computing over consecutive segments with shared regions, such as a moving average over groups of three samples.

### Gapped windows

When `skip` is greater than `maxSize`, some elements fall outside every window:

```java
Flux.range(1, 10)
    .window(2, 4)
    .concatMap(window -> window.collectList());
```

```text
Source:     1  2  3  4  5  6  7  8  9  10
Window 1:  [1  2]
Gap:             3  4
Window 2:                 [5  6]
Gap:                            7  8
Window 3:                                [9  10]
```

Elements `3`, `4`, `7`, and `8` are not placed into any window. This is useful when you only want to sample a periodic slice of data and intentionally ignore what lies in between. If business rules require not losing any element, choose `skip <= maxSize` or a different grouping strategy.

## 3. Time-based windows

When group boundaries are determined by time instead of element count, you can use the `Duration` overloads:

```java
Flux<Flux<Event>> perMinute = eventStream
    .window(Duration.ofMinutes(1));
```

`window(Duration)` opens consecutive time windows of equal length. A window closes when the duration expires; the next window opens for the following interval. The source's emission rate does not determine window size: a window can contain many, few, or zero events.

The overload taking both duration and opening period allows creating time-based overlaps or gaps:

```java
// 10-second windows, opening a new window every 5 seconds: 5-second overlap.
Flux<Flux<Metric>> overlapping = metrics.window(
    Duration.ofSeconds(10),
    Duration.ofSeconds(5)
);

// 5-second windows, opening a new window every 10 seconds: 5-second gap.
Flux<Flux<Metric>> gapped = metrics.window(
    Duration.ofSeconds(5),
    Duration.ofSeconds(10)
);
```

In the first example, the second window starts before the first window closes, so events in the overlapping interval can appear in both windows. In the second example, between one window closing and the next opening there is an interval belonging to no window; events arriving during that interval are not included in any window.

| Window length | Opening period | Relationship |
| --- | --- | --- |
| 10 seconds | 10 seconds | Contiguous |
| 10 seconds | 5 seconds | 5-second overlap |
| 5 seconds | 10 seconds | 5-second gap |

Time windows are coordinated by a scheduler. If precise testing is needed, use a virtual scheduler and `StepVerifier.withVirtualTime`; do not rely on long `Thread.sleep` calls to wait for windows to close.

## 4. Closing windows by size or timeout

In many systems, a batch should be emitted when enough elements arrive, yet should not wait indefinitely if data arrives slowly. `windowTimeout(maxSize, maxTime)` closes a window when either condition is met: `maxSize` elements are reached or `maxTime` elapses:

```java
Flux<List<Event>> batches = eventStream
    .windowTimeout(100, Duration.ofSeconds(2))
    .concatMap(window -> window.collectList());
```

If 100 events arrive before two seconds, the window closes by size. If only 12 events arrive within two seconds, the window closes by timeout and the 12-event group is processed. This mechanism balances batch efficiency and data waiting latency.

```text
Size condition:
Events:        ● ● ● ● ● ● ● ●
Limit:         4 elements
Windows:      [● ● ● ●] [● ● ● ●]
Closed by:     size       size

Time condition:
Events:        ● ● ●       ●
Time:          |-----------2 seconds-----------|
Window:       [● ● ●       ●]
Closed by:                               timeout
```

In real applications, choose `maxSize` and `maxTime` according to payload limits, processing cost, and output latency. A size that is too large causes batches to hold too much data; a duration that is too long makes events wait; a duration that is too short can create many tiny batches.

## 5. Closing windows by element condition

Window boundaries are not always count or time. A stream may contain events marking the end of a group, such as `END_OF_TRANSACTION`, `END_OF_MESSAGE`, or a separator line. `windowUntil(predicate)` closes the window when the predicate matches:

```java
Flux<Flux<String>> messages = lines.windowUntil(
    line -> line.equals("END")
);
```

With the default `cutBefore = false`, the element making the predicate true is included in the current window and then the window closes. Example:

```text
Source:             A  B  END  C  D  END  E
windowUntil:       [A  B  END] [C  D  END] [E]
```

If you want the boundary element to start the next window, use the `windowUntil(predicate, true)` overload:

```java
Flux<Flux<String>> messages = lines.windowUntil(
    line -> line.equals("END"),
    true
);
```

Then, the element matching the predicate is cut to the beginning of the next window:

```text
Source:                   A  B  END  C  D  END  E
windowUntil(cutBefore):  [A  B] [END  C  D] [END  E]
```

Choose boundary element placement based on the data format. If `END` is the trailer of a record, the default is usually right. If it is the header of the next record, `cutBefore = true` may express it better.

`windowWhile(predicate)` has a different meaning: it keeps consecutive elements matching the predicate in a window and closes the window when encountering an element that does not match. The non-matching element is dropped from all windows:

```java
Flux<Flux<Integer>> positiveRuns = values.windowWhile(value -> value > 0);
```

```text
Source:             1  2  0  3  4  0  5
windowWhile(> 0):  [1  2]    [3  4]    [5]
Dropped elements:         0        0
```

`windowUntil` and `windowWhile` fit when data has content-based boundaries. Remember that `windowWhile` does not emit the separator elements; if those elements also need processing, split or store them in another branch before applying it.

## 6. Closing windows with a boundary publisher

For dynamic boundaries, you can open windows using one publisher and close each window using another. `windowWhen` accepts a publisher emitting window-opening signals and a function creating the corresponding closing publisher:

```java
Flux<Flux<Event>> sessions = eventStream.windowWhen(
    sessionStarts,
    start -> sessionEndsFor(start)
);
```

Each signal from `sessionStarts` opens a window. The publisher returned by `sessionEndsFor` decides when that window closes. This is useful for user sessions, transaction intervals, or event groups whose boundaries are emitted by a separate control stream.

Because windows can coexist concurrently, specify clearly which events belong to which windows and whether an event may belong to multiple windows. If the opening publisher emits faster than closing publishers finish, the number of active windows can grow. Design appropriate limits and termination policies to avoid leaving windows open indefinitely when a closing signal never arrives.

## 7. Source completion, error, or cancellation while windows are open

The source's lifecycle affects all active windows:

- **Source completes:** open windows are terminated; the final window may contain fewer elements than the limit.
- **Source emits error:** the error is propagated to active window publishers and the outer stream terminates with error.
- **Downstream cancels:** the subscription to the source is cancelled up the chain; unconsumed windows also terminate along with the cancellation lifecycle.
- **Boundary never arrives:** for windows closed by predicate or control publisher, define a timeout or fallback condition if a window could stay open too long.

Do not treat closing a window due to reaching size, timer, or predicate as the same business event. If downstream needs to know why a batch was emitted, carry closing-reason metadata into the processing result, or use a business domain structure explicitly representing the batch and its closing state.

## 8. Processing each window and managing order

The outer publisher emits windows in the order they were opened. You can use `concatMap` to process each window in order and wait for the previous window's processing to complete:

```java
Flux<BatchResult> results = eventStream
    .window(100, 80)
    .concatMap(window -> window
        .collectList()
        .flatMap(batchService::process));
```

Because `maxSize` is 100 and `skip` is 80, windows overlap by 20 elements. `concatMap` preserves window processing order, which is appropriate when a later batch depends on an earlier batch's result. If batches are independent and can be processed concurrently, you can use `flatMap` with bounded concurrency:

```java
Flux<BatchResult> results = eventStream
    .window(100)
    .flatMap(window -> window
        .collectList()
        .flatMap(batchService::process),
        4
    );
```

In this case, up to four batch operations can be active simultaneously; result completion order does not necessarily preserve original window order. If you need concurrency while still preserving output order, consider `flatMapSequential`, keeping in mind that earlier-completing results may have to wait in a buffer.

With overlapping windows, the same element can be processed multiple times across different batches. If processing has side effects such as writing to a database or sending commands, ensure operations are idempotent or design an appropriate deduplication key. With gapped windows, elements outside any window will not reach batch processing; confirm that skipping them is a business requirement.

## 9. Window and buffer differ in how groups are represented

| Aspect | `window` | `buffer` |
| --- | --- | --- |
| Result | Inner publisher, e.g. `Flux<Flux<T>>` | Collection, e.g. `Flux<List<T>>` |
| Processing | Can process each element as it enters the window | Typically emits a collection after the buffer closes |
| Composition | Uses reactive operators on each window | Uses operators on the collected collection |
| Resources | Can retain inner publishers and data waiting for subscribers | Holds elements in the collection until the buffer emits |
| Best suited for | Data groups needing streaming reactive processing | Data groups needing a complete collection |

For example, `buffer(3, 2)` creates overlapping lists; `window(3, 2)` creates overlapping publishers. Both use the same size and step principles, while differing in how downstream consumes the data.

## 10. Window backpressure and resources

Windowing creates two subscription levels: a subscriber receives windows from the outer publisher, and that subscriber or the next operator subscribes to each inner publisher to receive elements. Therefore, emitted windows must be consumed, and you should avoid leaving inner publishers unsubscribed or processing too slowly while the source continues emitting.

An overlapping window causes an element to be forwarded to multiple inner publishers. This increases total downstream work and can increase data held in memory. Unbounded-concurrency `flatMap` can open many batch operations at once; set concurrency, prefetch, and buffer limits appropriate for the source rate.

If a window can stay open very long, set clear closing conditions via size, time, or boundary publisher. If downstream needs to collect a window into a collection, `collectList()` should only be used when window size is reasonably bounded. Avoid collecting an unbounded window into a large in-memory list.

## 11. Testing overlap, gaps, and closing conditions

You can use `StepVerifier` to verify the exact elements belonging to each window:

```java
StepVerifier.create(
        Flux.range(1, 8)
            .window(3, 2)
            .concatMap(window -> window.collectList())
    )
    .expectNext(List.of(1, 2, 3))
    .expectNext(List.of(3, 4, 5))
    .expectNext(List.of(5, 6, 7))
    .expectNext(List.of(7, 8))
    .verifyComplete();
```

Testing gaps:

```java
StepVerifier.create(
        Flux.range(1, 10)
            .window(2, 4)
            .concatMap(window -> window.collectList())
    )
    .expectNext(List.of(1, 2))
    .expectNext(List.of(5, 6))
    .expectNext(List.of(9, 10))
    .verifyComplete();
```

With time windows or `windowTimeout`, use `StepVerifier.withVirtualTime` to advance time and verify windows close properly upon reaching size or timeout. With `windowUntil`, test both `cutBefore` values separately; with `windowWhile`, verify non-matching elements are dropped as intended. Include tests for source completion when a window has not reached size, source error while a window is open, and downstream cancellation mid-stream.

## 12. Choosing how to open and close windows by data semantics

Start from business questions: how many elements does a group need, are new groups opened by count or time, and what condition determines that a group is complete? Use `window(maxSize, skip)` when size and step are defined by element count. Use `window(Duration)` or the overload with a separate opening period when boundaries are time-based. Use `windowTimeout` when closing by size or time, whichever comes first. Use `windowUntil`, `windowWhile`, or `windowWhen` when boundaries depend on content or a control publisher.

Overlap means an element belongs to multiple windows; a gap means some elements belong to no window. These are choices about data contracts, not merely performance details. Once chosen, test window membership, processing order, closing conditions, and behavior on source complete/error/cancel. That way, batching and windowing in Reactor meet batch-processing requirements while retaining Reactive Streams composability and flow control.
