# window: Splitting a Source into Inner Streams

In reactive processing, many problems require splitting a large data stream into smaller parts to process in batches, over time intervals, or by a boundary signal. For example, a system receives continuous order events and wants to aggregate every 100 events; a monitoring service wants to compute metrics per minute; or a log pipeline wants to group records until encountering a delimiter. Reactor provides the **window** operator family to split one publisher into multiple inner publishers.

The key point is that `window` returns an outer stream containing inner streams. For `Flux<T>`, the result has the conceptual type `Flux<Flux<T>>`: each element of the outer stream is a `Flux<T>` representing one window. Unlike `buffer`, which typically emits a collection after finishing collecting, `window` allows consuming elements in a window as a separate stream. This nested organization is useful, but it requires managing subscriptions, processing order, demand, and the lifecycle of each window.

## 1. What is a Window?

A window is a group of elements selected from a source according to an opening and closing rule. The rule can be based on element count, time, or a publisher emitting boundary signals.

For example, a source emits:

~~~text
1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8
~~~

Splitting into windows of at most three elements produces:

~~~text
Window 1: 1 -> 2 -> 3
Window 2: 4 -> 5 -> 6
Window 3: 7 -> 8
~~~

The final window may have fewer elements than the maximum size because the source has completed. `window` does not require every window to be full.

In Reactor:

~~~java
Flux<Flux<Integer>> windows = Flux.range(1, 8)
    .window(3);
~~~

`windows` is the outer publisher. Each of its elements is an inner publisher containing at most three integers. Creating the `windows` variable only assembles the pipeline; windows are emitted when there is a subscription and data flows through the source.

## 2. Distinguishing window from buffer

`window` and `buffer` both split a stream into groups, but their result types and consumption models differ.

| Aspect | window | buffer |
| --- | --- | --- |
| Result type | Flux<Flux<T>> | Flux<List<T>> or corresponding collection |
| Inner data | An inner publisher | A collected collection |
| When processing can happen | Can subscribe and process elements while the window is open | Typically receives the collection when the buffer closes |
| Memory | Can process element by element in streaming fashion if inner publisher is consumed promptly | Must retain buffer elements until emitting the collection |
| How to process | Compose inner publisher with flatMap, concatMap, or another operator | Process the emitted collection |

Buffer example:

~~~java
Flux<List<Integer>> batches = Flux.range(1, 8)
    .buffer(3);
~~~

The result consists of collections `[1, 2, 3]`, `[4, 5, 6]`, `[7, 8]`.

Window example:

~~~java
Flux<List<Integer>> batches = Flux.range(1, 8)
    .window(3)
    .concatMap(window -> window.collectList());
~~~

This snippet also produces lists with the same contents as the buffer example, but each window is first represented by an inner publisher. `collectList` collects that window's elements into a list when the window completes.

If the goal is simply creating a small list for batch database writes, `buffer` can be simpler. If you need to process elements individually inside the window, compose an inner stream, or control how each window is consumed, `window` offers greater flexibility. Using `window(...).collectList()` will still hold data in memory just like `buffer`; using `window` alone does not automatically guarantee low memory.

## 3. Count-based windows

### Non-overlapping windows

`window(maxSize)` opens windows for groups of at most `maxSize` elements. When a window reaches the count, it closes and the next window is created for subsequent elements.

~~~java
Flux<Flux<OrderEvent>> windows = orderEvents
    .window(100);
~~~

Each window receives at most 100 `OrderEvent`s. This is suitable when you want to process a fixed number of events per group, such as validating a batch, writing in batches, or computing per-group totals.

### Splitting windows with a custom opening interval

The `window(maxSize, skip)` overload specifies both the window size and the interval between opening consecutive windows. `maxSize` is the maximum number of elements in a window; `skip` is the number of source elements between two window openings.

~~~java
Flux<Flux<Integer>> windows = Flux.range(1, 10)
    .window(5, 3);
~~~

Because a new window opens every three elements while each window keeps up to five elements, the windows overlap:

~~~text
Window 1: 1, 2, 3, 4, 5
Window 2:       4, 5, 6, 7, 8
Window 3:             7, 8, 9, 10
Window 4:                   10
~~~

Elements in the overlapping region appear in multiple windows. This is intentional behavior of the overlap configuration, not a duplicate-emission bug. Account for repeated processing costs if each window performs side effects.

If `skip` is greater than `maxSize`, there will be gaps between windows:

~~~java
Flux<Flux<Integer>> windows = Flux.range(1, 12)
    .window(2, 4);
~~~

The windows receive:

~~~text
Window 1: 1, 2
Gap:          3, 4
Window 2:             5, 6
Gap:                   7, 8
Window 3:                         9, 10
Gap:                                      11, 12
~~~

Elements in a gap do not belong to any window and do not appear in the operator's output. Therefore, only use a gap configuration when business logic allows ignoring those elements or when another pipeline processes them.

| Relationship between skip and maxSize | Result |
| --- | --- |
| skip == maxSize | Contiguous windows, no overlap and no gap |
| skip < maxSize | Overlapping windows; an element can belong to multiple windows |
| skip > maxSize | Gaps present; some elements do not belong to any window |

## 4. Time-based windows

With a continuously emitting source, the number of elements in a window can vary widely. Instead of closing windows after a fixed count, they can be closed by time.

`window(Duration timespan)` creates windows over consecutive time intervals:

~~~java
Flux<Flux<Metric>> windows = metrics
    .window(Duration.ofSeconds(10));
~~~

Each window represents a 10-second interval according to Reactor's timer scheduler. A window closes when the interval expires; the next window opens periodically. A window may contain many, few, or zero elements if the source does not emit during that interval.

The operator's clock is processing time on the scheduler, not automatically a business timestamp attached to each event. If an event arrives late while carrying a timestamp belonging to a previous interval, `window(Duration)` still classifies it by the moment it enters the pipeline. Event-time problems with watermarks and late-event handling require a different model or a stream-processing engine supporting those semantics.

### Overlapping or gapped time windows

The `window(timespan, openWindowEvery)` overload decouples each window's duration from the period for opening new windows:

~~~java
Flux<Flux<Metric>> windows = metrics
    .window(
        Duration.ofSeconds(10),
        Duration.ofSeconds(5)
    );
~~~

A new window opens every 5 seconds and lasts for 10 seconds. Because a new window opens before the old one closes, two windows overlap for 5 seconds. A metric arriving in the overlapping region can be routed into both open windows.

If the opening interval is larger than the window duration, there are periods where no window is open; elements arriving during those periods belong to no window. Therefore:

| Time configuration | Behavior |
| --- | --- |
| openWindowEvery == timespan | Contiguous, non-overlapping windows |
| openWindowEvery < timespan | Overlapping windows; an element can appear in multiple windows |
| openWindowEvery > timespan | Gaps present; elements arriving in gaps belong to no window |

When using time windows, specify time zones, timer precision, scheduler, and handling of boundary-adjacent elements. For business data that must be grouped by source timestamp, do not use callback processing time as a substitute timestamp.

## 5. Combining count and time limits

`windowTimeout(maxSize, maxTimeSpan)` closes a window when either condition is reached: enough elements or maximum time elapsed. This is useful when you want batches not to grow too large while also not making sparse data wait too long.

~~~java
Flux<Flux<AuditEvent>> windows = auditEvents
    .windowTimeout(200, Duration.ofSeconds(2));
~~~

A window closes after receiving 200 events or after at most two seconds. If events arrive slowly, the timer still emits smaller windows for downstream to process. If events arrive quickly, the count limit closes the window before two seconds elapse.

This is a common choice for batch I/O: bounding the number of records per write and bounding the latency of waiting to fill a batch. Consider payload sizes, write duration, connection pool limits, and downstream concurrency. `maxSize` bounds element count, not directly the byte size of the batch.

## 6. Splitting windows by a boundary signal

Not every window is defined by count or a timer. Another source can emit signals marking boundaries, such as session-change events, file delimiters, or signals marking the start/end of a business cycle.

Reactor provides `window` overloads accepting a boundary publisher, as well as `windowWhen` for cases with a window-opening publisher and a corresponding closing publisher. For instance, a boundary publisher emits a signal whenever the current window should end and the next window should begin:

~~~java
Flux<Flux<LogEntry>> windows = logEntries
    .window(rolloverSignals);
~~~

This example assumes `rolloverSignals` is a publisher emitting boundary signals according to the source contract. Check the semantics of the specific overload regarding when the first window opens and how completion or error of the boundary publisher is handled. Do not treat boundary signals as data elements of the main source; they control how groups are split.

With dynamic windows, ensure opening/closing publishers have well-defined lifecycles. If a closing publisher never emits, a window can stay open longer than expected. If opening signals arrive too fast, the number of active windows can grow and create resource pressure.

## 7. Consuming inner publishers

Because `window` emits an inner publisher for each window, the pipeline must consume those inner publishers. There are three common ways:

### Sequential processing with concatMap

~~~java
Flux<BatchResult> results = events
    .window(100)
    .concatMap(window ->
        window.collectList()
            .flatMap(batchService::persist)
    );
~~~

`concatMap` subscribes to and processes each window in order. The next window is processed after the publisher handling the current window completes. This is useful when batch order must be preserved or when the database should receive only one batch at a time.

### Processing multiple windows concurrently with flatMap

~~~java
Flux<BatchResult> results = events
    .window(100)
    .flatMap(
        window -> window.collectList()
            .flatMap(batchService::persist),
        4
    );
~~~

The `concurrency` parameter limits how many window-processing publishers are subscribed concurrently under `flatMap` semantics. This can increase throughput when batches are independent, though results may be emitted in completion order rather than window order. Ensure the `persist` operation is safe to run in parallel and the connection pool has sufficient capacity.

### Processing concurrently while preserving result emission order

~~~java
Flux<BatchResult> results = events
    .window(100)
    .flatMapSequential(
        window -> window.collectList()
            .flatMap(batchService::persist),
        4
    );
~~~

`flatMapSequential` can subscribe to inner publishers concurrently while emitting results in the original source order. If an earlier batch is slow, results from later batches may have to wait in a queue to preserve order.

Choose the operator based on business requirements: `concatMap` for sequential processing, `flatMap` for concurrency when order does not matter, and `flatMapSequential` when concurrency is needed while preserving downstream order. Concurrency limits do not replace buffer limits or overload policies.

## 8. Do not neglect inner windows

A common design mistake is subscribing to the outer stream without consuming the inner publishers:

~~~java
events.window(100)
    .subscribe(window -> log("New window opened"));
~~~

This snippet only observes that windows are emitted, without subscribing to process elements inside each window. In a real pipeline, compose inner publishers with `flatMap`, `concatMap`, `flatMapSequential`, or another suitable operator.

Avoid calling `subscribe` manually inside the outer `subscribe` callback:

~~~java
// Avoid: manually creating detached subscriptions for each inner window.
events.window(100)
    .subscribe(window -> window.subscribe(this::process));
~~~

Writing it this way creates nested subscriptions whose errors, cancellation, and ordering are hard for the caller to manage. If the outer subscription is cancelled, manually created inner subscriptions are not necessarily managed according to the lifecycle you expect. Use flattening operators so Reactor coordinates the relationship between outer and inner publishers.

## 9. Window and backpressure

`window` introduces two levels of publishers:

- The outer level emits windows.
- The inner level emits elements belonging to each window.

Subscribers need demand to receive windows from the outer level and demand on each inner publisher to receive elements. Therefore, consuming windows requires considering both the number of active windows and the number of pending elements within each window.

Several risks need to be controlled:

- Unsubscribed inner windows: elements are not consumed as expected and can increase buffer pressure.
- Too many concurrent windows: especially with overlap or fast window-opening sources, many inner publishers may coexist.
- Slow inner consumers: window data may have to wait in queues; limit concurrency and buffers.
- Collecting an entire window into a collection: `collectList` holds all elements of the window in memory until the inner publisher completes.
- Repeated side effects from overlap: an element belonging to multiple windows may be processed multiple times.
- Push sources that do not support demand: adapters still need buffer, drop, latest, or an appropriate overload policy.

Backpressure does not make a huge window free. If each window has millions of elements or many windows overlap, retained data can still be very large. Choose size, duration, concurrency, and consumption strategy based on memory and latency budgets.

## 10. Example: batching order events for persistence

Suppose a service receives `OrderEvent` continuously. The database writes more efficiently in batches, yet the system does not want to wait indefinitely to fill a batch.

~~~java
Flux<WriteResult> writes = orderEvents
    .windowTimeout(100, Duration.ofSeconds(1))
    .concatMap(window ->
        window.collectList()
            .filter(batch -> !batch.isEmpty())
            .flatMap(batch -> orderEventRepository.insertBatch(batch))
    );
~~~

The pipeline splits events into windows of at most 100 elements or at most one second. When a window closes, `collectList` creates a list; `filter` drops empty batches if any; `insertBatch` performs the write operation. `concatMap` preserves batch order and processes one batch at a time.

In a real application, decide:

- Whether `insertBatch` returns `Mono<WriteResult>` or another publisher.
- What happens if a batch write fails: retry, send to dead-letter, emit error, or continue with the next batch.
- Whether idempotency keys are needed to prevent duplicate writes on retry.
- What the database limits are for batch size, transaction duration, and connection count.
- Whether concurrency greater than one is needed for throughput or event order must be preserved.
- Whether events must be durably persisted before entering the pipeline.

`windowTimeout` balances batch size and waiting latency, but does not by itself provide durability or retry semantics. If the source is a message broker, acknowledgements should be tied to batch-processing results according to broker semantics so data is not acknowledged before a successful write.

## 11. Example: computing metrics over time windows

A monitoring system might count the number of requests in each 30-second interval:

~~~java
Flux<Long> requestCounts = requestEvents
    .window(Duration.ofSeconds(30))
    .concatMap(window -> window.count());
~~~

Each inner window is counted upon closing and emits a `Long`. If an interval has no requests, depending on source semantics and the window timer, there may be empty windows with a count of 0. This can be helpful for time-series charts, though you should verify how the operator and source emit empty windows in your actual configuration.

If you need count, total latency, and max latency together, you can reduce each window into a stats object:

~~~java
Flux<RequestStats> stats = requestEvents
    .window(Duration.ofSeconds(30))
    .flatMap(window ->
        window.reduce(
            RequestStats.empty(),
            RequestStats::add
        )
    );
~~~

`reduce` keeps a single accumulator instead of collecting all events into a list. For large windows, this is usually more memory-efficient if the aggregation can be computed incrementally. Ensure `add` does not mutate an accumulator shared across subscriptions.

## 12. Testing count-based windows

`StepVerifier` can verify groups created by `window`:

~~~java
Flux<List<Integer>> batches = Flux.range(1, 7)
    .window(3)
    .concatMap(Flux::collectList);

StepVerifier.create(batches)
    .expectNext(List.of(1, 2, 3))
    .expectNext(List.of(4, 5, 6))
    .expectNext(List.of(7))
    .verifyComplete();
~~~

The test verifies two full windows and one partial final window. You can also test overlap:

~~~java
Flux<List<Integer>> overlapping = Flux.range(1, 7)
    .window(4, 2)
    .concatMap(Flux::collectList);

StepVerifier.create(overlapping)
    .expectNext(List.of(1, 2, 3, 4))
    .expectNext(List.of(3, 4, 5, 6))
    .expectNext(List.of(5, 6, 7))
    .expectNext(List.of(7))
    .verifyComplete();
~~~

The test shows that elements in the overlap region appear in multiple windows. For gaps, verify that elements falling between windows are not emitted in any list.

## 13. Testing time-based windows

Do not use `Thread.sleep` to wait for time windows to close. Reactor Test provides `StepVerifier.withVirtualTime` to control virtual time and timers. A time-based test should:

1. Create the publisher inside the `withVirtualTime` supplier so the virtual scheduler is installed before the pipeline is assembled.
2. Use `thenAwait` or `then` to advance time and emit signals according to the scenario.
3. Collect or count inner windows to verify results.
4. Verify complete, error, or cancellation consistent with the source lifecycle.

Example test skeleton:

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(500))
            .take(5)
            .window(Duration.ofSeconds(2))
            .concatMap(Flux::count)
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectNextCount(2)
    .verifyComplete();
~~~

This example illustrates placing a timer source and `window` under virtual time; the exact number of emitted windows should be verified against the semantics of the Reactor version, timer start timing, and whether empty windows are emitted. In actual project tests, prefer `expectNext(...)` with results determined from the configuration and add cases for events near boundaries. Do not use timing outputs from a real machine run as the oracle for time-based tests.

## 14. Notes on time and boundaries

Time-based windows depend on the timer scheduler. Factors such as scheduler load, callback latency, and subscription timing can affect when boundaries are processed. For events carrying their own timestamps, distinguish:

- Processing time: the moment an event is received and processed by the pipeline.
- Event time: the moment the event actually occurred according to the source's timestamp.
- Arrival time: the moment the event arrives at the adapter or application.

`window(Duration)` in Reactor splits according to the pipeline's timer, typically based on processing time. If an event arrives late with a timestamp belonging to a previous window, the operator does not automatically route the event back into the old window. Event-time processing requires state retention, watermarks, allowed lateness, or stream-processing tools designed for late-arriving data.

At the exact boundary between two windows, an event and a timer may be processed adjacent to each other. If business logic requires specific timestamp inclusion/exclusion rules, define boundaries clearly and test near-boundary cases using virtual time or a controlled publisher.

## 15. Common mistakes

- **Mistaking window for returning a collection:** `window` returns inner publishers; use `collectList` if a list is truly needed.
- **Not consuming inner publishers:** subscribing to the outer stream while ignoring inner windows causes data not to be processed properly.
- **Manually subscribing inside callbacks:** creates detached subscriptions, making error and cancellation management difficult; use flattening operators.
- **Using overlap without accounting for duplicate processing:** an element can belong to multiple windows and cause repeated side effects.
- **Using gaps while expecting every element to be kept:** elements in gaps belong to no window.
- **Collecting very large windows into lists:** `collectList` retains all elements on the heap; consider `reduce` or bounding size.
- **Using time windows for event-time:** timers split by pipeline processing time, not business event timestamps.
- **Not bounding concurrency:** many windows processed concurrently can exhaust connection pools or grow queues.
- **Assuming the final batch is always full:** when the source completes or errors, the final window may have fewer elements than the limit.
- **Ignoring inner publisher errors:** an error while processing one window can terminate the outer pipeline; define per-batch retry/fallback.
- **Replacing window with buffer without checking consumption semantics:** collections and inner publishers have different memory and emission-timing semantics.
- **Testing timers with sleep:** tests easily become flaky; use virtual time and controlled sources.

## 16. Workflow for choosing how to window

Before using `window`, answer these questions:

1. Are windows defined by count, time, or business signals?
2. Is overlap needed so an element participates in multiple groups?
3. Are there gaps where elements belong to no group, and can business logic accept skipping them?
4. Can the final window when the source completes be smaller than the full size?
5. Should inner windows be processed sequentially, concurrently, or concurrently while preserving result order?
6. Will inner windows be processed in streaming fashion, reduced, or collected into a collection?
7. Are window size, lifetime, concurrency, and buffers within resource budgets?
8. Does the source support backpressure or is an overflow policy needed at the adapter?
9. Is time processing time or event time? Do late events need to be handled?
10. When one window errors or is cancelled, how are resources and remaining windows managed?

`window` splits a source into inner publishers so a pipeline can process in groups while preserving the reactive model. Use `window(maxSize)` for count-based groups, `window(maxSize, skip)` when overlap or gaps are needed, `window(Duration)` for timed intervals, and `windowTimeout` when both size and wait time need to be bounded. Consume inner publishers with composition operators, choose concurrency according to ordering requirements, bound memory, and test boundaries with `StepVerifier`. By distinguishing `window` from `buffer` and processing time from event time, stream splitting in Reactor becomes predictable and well aligned with real data-processing requirements.
