# Unbounded Sources and Non-Terminating Aggregations

In reactive applications, many data sources have no natural endpoint. A stream may receive events from sensors, message brokers, WebSockets, or timers throughout the lifetime of the application. For such sources, familiar aggregations like counting all elements, collecting into a list, or computing a final result cannot emit a result if the source never completes.

To design pipelines properly, you must distinguish aggregations that wait for completion from aggregations that emit incremental results, and choose how to split the stream into finitely bounded batches or windows. Project Reactor provides operators such as `reduce`, `collectList`, `scan`, `bufferTimeout`, and `windowTimeout` to express these strategies.

This lesson belongs to the **Batching and Windowing** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the examples here connect batching/windowing with `Mono`, `Flux`, operators, schedulers, error handling, and Java pipeline testing.

The code snippets use Project Reactor. Names like `eventSource`, `metrics`, or `Order` represent application components; add the corresponding imports and domain types when bringing them into a project.

## Learning objectives

After this lesson, you will be able to:

- Explain why an aggregation waiting for a completion signal will not emit a result on an unbounded source.
- Distinguish `reduce`, `count`, and `collectList` from `scan` and per-window aggregations.
- Recognize the risk of unbounded memory retention when collecting data from long-lived streams.
- Split an unbounded source into batches or windows using count and time limits.
- Bound a source with `take` or a stopping condition when a final aggregated result is needed.
- Test unbounded sources, timed batches, and incremental aggregations using `StepVerifier`.

## 1. What does an unbounded source mean in Reactive Streams?

A Publisher is considered unbounded in a processing context when it has no `onComplete` signal during the operational period the application cares about. The source may emit data continuously, periodically, or only sporadically.

Common example:

~~~java
Flux<Long> ticks =
    Flux.interval(Duration.ofSeconds(1));
~~~

`Flux.interval` generates a value periodically and continues until the subscription is cancelled or an error occurs. Some other real-world sources:

`Flux.interval` is a clock-driven source: it does not automatically shift its emission cadence to wait for a consumer. If a tick arrives when the subscriber has no corresponding demand, Reactor may signal an overflow error instead of buffering ticks indefinitely. Therefore, when using time-driven sources in real pipelines, ensure consumers keep up or choose a buffer/drop policy suitable for the business rules.

- A consumer receiving messages from a topic with continuous traffic.
- A WebSocket forwarding state updates or user events.
- Sensors emitting samples throughout a device's uptime.
- Feeds of price updates, telemetry, or event logs.
- A system-health monitoring stream running for the entire application lifetime.

An unbounded source does not have to emit data every millisecond. It may pause for a while and then resume. The key point is that the application cannot rely on the source completing on its own to finish work.

Reactive Streams still applies the same contract: the Publisher emits `onNext` according to demand, and may then emit `onError` or `onComplete`. For an unbounded source, `onComplete` may never occur within the subscription's lifetime. The Subscriber can still cancel the subscription to stop consuming.

## 2. Why do completion-waiting aggregations not emit results?

Many aggregations need to know they have received all data before determining the final result. They typically retain state while the source emits, but only emit the result upon receiving `onComplete`.

### count: counting all elements

~~~java
Mono<Long> total =
    eventSource().count();
~~~

`count` increments a counter as it receives each element. On a finite source, it emits the total count when the source completes. On an unbounded source, the counter keeps increasing, yet the `Mono` emits no result because `onComplete` has not arrived.

The counter itself has fixed size, so accumulated state does not necessarily grow with the number of elements. However, the absence of a final result can still leave callers waiting indefinitely if they expect the `Mono` to complete.

### collectList: holding all elements before emitting

~~~java
Mono<List<Event>> allEvents =
    eventSource().collectList();
~~~

`collectList` keeps elements in a list and only emits the list after the source completes. If the source is unbounded, the list keeps growing and the `Mono` never emits a result. This is both a non-termination issue and an out-of-memory (heap exhaustion) risk.

Similarly, `collectMap`, `collectMultimap`, and `collectSortedList` must also gather data before producing a final result. If the number of elements or keys is unbounded, memory can grow over time.

### reduce: keeping an accumulator while waiting for completion

~~~java
Mono<Long> totalValue =
    eventSource()
        .map(Event::value)
        .reduce(0L, Long::sum);
~~~

`reduce` updates an accumulator as each element arrives. In this example, the accumulator is just a `long`, so the accumulated state has fixed size. Even so, `reduce` still emits the final sum only when the source completes.

The distinction to keep in mind is **accumulated memory** vs. **result emission timing**. `reduce` with a small accumulator can use constant memory yet still never emit a `Mono` if the source does not complete. If the accumulator is a growing `List` or `Map`, it also carries the risk of unbounded memory growth.

### sort and operations requiring visibility of the whole source

~~~java
Flux<Event> sorted =
    eventSource().sort(Comparator.comparing(Event::timestamp));
~~~

To sort the entire source, the operator must collect elements before knowing the final order. On an unbounded source, it cannot emit a completely sorted sequence and can hold an ever-growing amount of data.

Operations such as `last` or `collectSortedList` likewise require a completion signal to determine the final result. When dealing with long-lived sources, examine whether the requirement truly needs a result over the entire history or only over a finite interval.

## 3. Comparison table: terminal vs. streaming aggregations

| Operator | How it works | On an unbounded source |
|---|---|---|
| count | Counts every element, emits one number when the source completes | Does not emit a final result |
| collectList | Holds every element and then emits a List | Does not emit, and memory grows with data |
| collectMap / collectMultimap | Groups data into a Map | Does not emit; Map can grow unboundedly |
| reduce | Updates an accumulator, emits result on completion | Can keep fixed memory, yet does not emit a result |
| collectSortedList / sort | Collects everything and then sorts | Cannot emit a complete result; memory grows |
| last | Only knows the last element when the source completes | Does not emit the last element |
| scan | Emits accumulated state after each element | Can emit continuously while source and downstream run |
| bufferTimeout | Emits a batch when count or timeout is reached | Can emit batches repeatedly |
| windowTimeout | Emits inner Publishers on count or time boundaries | Can emit windows repeatedly |

Operators like `count`, `collectList`, and `reduce` are often called terminal aggregations because their results are emitted when the source ends. `scan` and windowed aggregations let the application observe partial results while the source is still running.

Do not conclude that every operator with "aggregate" in its concept is unusable with unbounded sources. Check whether the operator requires `onComplete` to emit a result or can emit incrementally along other boundaries.

## 4. scan: emitting accumulated results after each element

`scan` differs from `reduce` in when it emits results. `scan` emits the accumulated state after each element, so it can produce a continuous result stream from a long-lived source:

~~~java
Flux<Long> runningTotals =
    eventSource()
        .map(Event::value)
        .scan(0L, Long::sum)
        .skip(1);
~~~

`scan` with a seed emits the initial value first, and then emits the accumulator after each element. `skip(1)` removes the seed if downstream only wants totals after data has arrived.

Example with source emitting values `2`, `3`, `5`:

| Incoming element | Emitted running total |
|---:|---:|
| 2 | 2 |
| 3 | 5 |
| 5 | 10 |

With an unbounded source, `scan` can keep emitting new totals after each element without waiting for source completion. Still, the accumulator state must be designed carefully:

- Fixed-size accumulators such as a count, a sum, or a few bounded stats typically maintain stable memory.
- Accumulators storing full history, such as appending every element to a `List`, still grow memory without bound.
- A fixed-width numeric value can still overflow over a long period; choose the numeric type and overflow policy carefully.
- `scan` does not automatically slow down an external source. Demand and consumption speed still need to be managed per the contract and system capacity.

`scan` fits when continuous state updates are needed, such as session revenue, received event count, or error counters. If statistics per minute or per event group are needed, windowing usually bounds accumulator scope more clearly.

## 5. Bounding a source before using a terminal aggregation

If business logic genuinely needs a single final result, establish a finite boundary before the aggregation. You can bound by count, time, or business condition.

### take(n): aggregating the first N elements

~~~java
Mono<List<Long>> firstHundred =
    Flux.interval(Duration.ofMillis(100))
        .take(100)
        .collectList();
~~~

`take(100)` lets at most one hundred elements through, then cancels the upstream subscription and completes downstream. `collectList` can therefore emit a finite list.

### take(Duration): aggregating within a time span

~~~java
Mono<Long> countForFiveSeconds =
    Flux.interval(Duration.ofMillis(100))
        .take(Duration.ofSeconds(5))
        .count();
~~~

After the bounded duration, `take` terminates the stream and `count` emits the number of received elements. This is a finite aggregation window measured from subscription start, not a count of the source's entire lifetime.

### takeUntil(predicate): terminating at a boundary event

~~~java
Mono<List<SessionEvent>> session =
    eventSource()
        .takeUntil(event -> event.type() == EventType.SESSION_CLOSED)
        .collectList();
~~~

Upon encountering a `SESSION_CLOSED` event, `takeUntil` emits that boundary element as well and then completes. `collectList` can emit all events in the session once the boundary appears.

This only terminates if the boundary event actually arrives or the source completes on its own. If no boundary arrives, the aggregation keeps waiting. In production systems, add a timeout or cancellation policy to handle abandoned sessions.

Bounding a source is not merely a technical trick. It should reflect business scope: a page of results, a transaction session, an observation window, or a processing run.

## 6. bufferTimeout: splitting an unbounded source into finite batches

When data needs to be processed in groups, `bufferTimeout(maxSize, maxTime)` creates a new `List` and emits a batch when the maximum count is reached or the wait time expires.

~~~java
Flux<List<Long>> batches =
    Flux.interval(Duration.ofMillis(100))
        .bufferTimeout(10, Duration.ofSeconds(1));
~~~

In this example, a batch is emitted when ten elements accumulate or when a one-second window ends. Because the source keeps running, the operator can emit many batches throughout the subscription's lifetime.

The two batch-closing conditions serve different purposes:

- **maxSize:** prevents a single batch from containing too many elements when the source emits quickly.
- **maxTime:** prevents holding a batch too long when the source emits slowly or sparsely.

If the source completes before a batch is full, the partial final batch can be emitted at termination. With a non-completing unbounded source, batches continue to be emitted based on count or time conditions.

### Choosing batch size

Large batches can reduce the overhead of repeated service calls or database writes, but increase the latency of waiting for enough elements and the memory held per batch. Small batches respond faster but can increase overhead.

You can estimate a batch's payload:

\[
\text{Batch payload} \approx
\text{max element count} \times
\text{average size per element}
\]

For example, if a batch holds at most 100 events and each event takes around 2 KB, the batch payload is roughly 200 KB, excluding object and `List` overhead. When multiple subscriptions or multiple pending batches exist, calculate the total memory that may be held concurrently.

### Processing each batch

~~~java
Flux<WriteResult> writes =
    Flux.interval(Duration.ofMillis(20))
        .bufferTimeout(50, Duration.ofMillis(500))
        .concatMap(batch -> repository.saveAll(batch));
~~~

This example collects up to 50 events or waits up to 500 ms before saving by batch. `concatMap` processes batches sequentially, subscribing to process the next batch only after the previous batch's Publisher completes. If using `flatMap` to process multiple batches in parallel, bound concurrency and account for queued batches.

`bufferTimeout` builds lists in memory. If the repository is slower than batch creation, batches can queue up downstream. Monitor demand, queues, latency, and bound concurrency; splitting into batches does not by itself resolve rate mismatches.

`maxSize` bounds the number of elements in each `List`, not the total number of batches waiting across all pipeline stages. If downstream is persistently slower than upstream, you still need to bound concurrency, prefetch, and queued work.

## 7. windowTimeout: splitting a stream into inner Publishers

`bufferTimeout` emits `List`s. `windowTimeout` emits inner Publishers, each representing a segment of the stream. Boundaries close when the maximum count or maximum time is reached:

~~~java
Flux<Flux<Long>> windows =
    Flux.interval(Duration.ofMillis(100))
        .windowTimeout(10, Duration.ofSeconds(1));
~~~

Each inner `Flux` has its own lifecycle. When a window closes, the inner Publisher completes; the outer `Flux` continues emitting the next window as long as the source keeps running.

Each window can be aggregated individually:

~~~java
Flux<Long> sumsPerWindow =
    Flux.interval(Duration.ofMillis(100))
        .windowTimeout(10, Duration.ofSeconds(1))
        .concatMap(window ->
            window.reduce(0L, Long::sum)
        );
~~~

`reduce` inside each window only needs to wait for the finite inner Publisher to complete. Because windows close by count or time, each `reduce` can emit a separate sum while the outer source remains unbounded.

This differs from `reduce` across the whole source: a global `reduce` waits for the unbounded source to complete, whereas `reduce` inside each window only waits for a finite slice of the source.

### buffer or window?

| Criterion | bufferTimeout | windowTimeout |
|---|---|---|
| Emitted value | List<T> | Flux<T> |
| How consumed | Receives the entire collected batch | Subscribes to and processes the inner Flux |
| Memory | Holds elements in a List until emitted | Passes elements through inner Publisher; can still queue if consumer is slow |
| Best suited for | Calling batch APIs, writing multiple records at once | Building a dedicated reactive pipeline per group |
| Concurrent processing | Combine with flatMap on the List | Combine with flatMap/concatMap on the inner Flux |

Choose `buffer` when the next step needs a complete collection. Choose `window` when you want to preserve reactive processing for each group, such as filtering, transforming, or aggregating directly within each window.

Do not create windows and leave inner `Flux` streams unhandled. Consume or cancel inner Publishers according to an explicit policy; otherwise, managing demand and queues across windows can become hard to control.

## 8. Count-based vs. time-based windows

There are two common ways to define boundaries:

- **By count:** close the batch/window after receiving `n` elements.
- **By time:** close the batch/window after a specific time interval.
- **Combined:** close when whichever limit is reached first.

If you only use `buffer(n)` on an unbounded source, a batch only emits when `n` elements arrive. When the source slows down or pauses temporarily, a partial batch can sit waiting for a long time. With `bufferTimeout`, the time limit emits partial batches to reduce latency.

If you only use `window(n)`, the inner `Flux` closes once enough elements arrive. With sparse sources, an inner window can stay open long. `windowTimeout` adds a time limit so each window has a finite boundary under a time policy.

Comparison example:

~~~java
Flux<List<Event>> byCount =
    eventSource().buffer(100);

Flux<List<Event>> byCountOrTime =
    eventSource().bufferTimeout(100, Duration.ofSeconds(2));
~~~

`byCount` fits when full-size batches are prioritized and the source has steady traffic. `byCountOrTime` fits when waiting time must be bounded even under low traffic.

Time boundaries are based on the scheduler and subscription start time. If you need to group by business timestamps, such as calendar minutes in UTC or a market time zone, consider handling timestamps and calendar boundaries at the appropriate layer rather than assuming every relative time window aligns with clock minutes.

## 9. Checks that can terminate early

Not every aggregation must wait for the source to complete. Some checks can stop as soon as a decisive result is found:

- `any(predicate)` can emit `true` and terminate when the first matching element is found.
- `all(predicate)` can emit `false` and terminate when the first non-matching element is found.
- `hasElements` can emit `true` immediately upon receiving the first element.
- `next` can take the first element and cancel upstream.

Example:

~~~java
Mono<Boolean> hasCriticalEvent =
    eventSource()
        .any(event -> event.severity() == Severity.CRITICAL);
~~~

If a critical event appears, `any` can emit `true` and terminate without waiting for the unbounded source to complete. If no matching event ever appears, the `Mono` cannot emit `false` because it cannot know whether a matching event will appear later.

Similarly, `all` on an unbounded source only terminates early when it finds an element violating the condition. If every element seen so far matches the condition while the source does not complete, `all` still does not emit `true`.

You can test the case where `any` finds a matching element on a non-completing source:

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .any(value -> value == 2L)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(true)
    .verifyComplete();
~~~

The source emits `0`, `1`, and then `2` every second. Upon receiving `2`, `any` emits `true` and ends the subscription without waiting for `Flux.interval` to complete.

This point is important when designing alerts and monitoring: a negated universal condition can be confirmed by a single counterexample, whereas asserting that every element in an entire unbounded source satisfies a condition cannot be concluded in finite time.

## 10. groupBy and the risk of unbounded group growth

`groupBy` creates an inner `Flux` for each newly seen key:

~~~java
Flux<GroupedFlux<String, Event>> byDevice =
    eventSource()
        .groupBy(Event::deviceId);
~~~

If the source only has a finite, stable number of devices, `groupBy` can help process data separately per device. However, if keys have unbounded cardinality, such as every event carrying a unique ID, the number of groups can keep growing.

Each group also needs to be consumed. If the outer `Flux` emits `GroupedFlux` instances but downstream does not subscribe to and read them properly, data can be retained and create queue pressure. With unbounded sources, control key count, group lifecycle, and how inner `Flux` streams are consumed.

If you only need statistics per time interval, `windowTimeout` may fit better than `groupBy` on unbounded keys. If grouping by business keys is required, enforce key bounds or expiration policies and monitor active group counts.

## 11. Backpressure and bounding pending work

Batching and windowing create useful boundaries, but do not automatically guarantee stable memory. A pipeline can produce batches faster than storage persists them, or open windows faster than inner Publishers process them.

Coordinate these mechanisms:

- Use `request`/backpressure to regulate sources supporting Reactive Streams.
- Bound batch size with `maxSize`.
- Bound wait time with `maxTime`.
- Bound the number of batches or windows processed concurrently.
- Choose `concatMap` if sequential processing is required; choose `flatMap` with finite concurrency when parallel processing is possible.
- Set timeout, retry, and error-handling policies per batch.
- Monitor queue depth, batch processing time, active window count, and heap memory.

Example limiting the number of batches processed concurrently:

~~~java
Flux<WriteResult> results =
    eventSource()
        .bufferTimeout(100, Duration.ofSeconds(1))
        .flatMap(batch -> repository.saveAll(batch), 4);
~~~

Here `flatMap` allows at most four batch-saving Publishers to run concurrently. Four is just an example; actual values should be based on connection pools, service limits, and processing times. Setting concurrency too high can overload dependent systems and increase pending batches.

If each batch can fail independently, define the error policy: whether one failing batch stops the whole pipeline or is recorded and routed elsewhere. Do not swallow errors merely to keep the stream running, as that can drop data without operational visibility.

## 12. Testing unbounded sources and finite windows

`StepVerifier` supports virtual time to test time-driven sources without waiting on wall-clock time.

### Testing a stream-wide aggregation that emits no result

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .count()
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectNoEvent(Duration.ofSeconds(1))
    .thenCancel()
    .verify();
~~~

The interval source keeps emitting throughout the test. `count` has not received `onComplete`, so it emits no result. `StepVerifier` asserts no signal arrives during the observation window and then cancels the subscription.

### Bounding the source before count

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(100))
            .take(5)
            .count()
    )
    .expectSubscription()
    .thenAwait(Duration.ofMillis(500))
    .expectNext(5L)
    .verifyComplete();
~~~

`take(5)` makes the source finite for this pipeline. Once five elements are emitted, `count` receives completion and emits `5L`.

### Testing count- and time-bounded batches

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(100))
            .take(5)
            .bufferTimeout(3, Duration.ofSeconds(1))
    )
    .expectSubscription()
    .thenAwait(Duration.ofMillis(500))
    .expectNext(List.of(0L, 1L, 2L))
    .expectNext(List.of(3L, 4L))
    .verifyComplete();
~~~

The first batch emits when three elements accumulate. The second batch has only two elements and is emitted when the finite source completes. This test checks both a full batch and a partial final batch.

### Testing per-window aggregation

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(100))
            .take(5)
            .windowTimeout(3, Duration.ofSeconds(1))
            .concatMap(window -> window.collectList())
    )
    .expectSubscription()
    .thenAwait(Duration.ofMillis(500))
    .expectNext(List.of(0L, 1L, 2L))
    .expectNext(List.of(3L, 4L))
    .verifyComplete();
~~~

Each window is collected separately after closing. The first window closes upon reaching three elements; the second contains the remaining two elements and completes when `take(5)` ends the source.

### Testing scan emitting running totals

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .scan(0L, Long::sum)
            .skip(1)
            .take(3)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 3L)
    .verifyComplete();
~~~

`scan` emits totals after each element. `take(3)` limits the number of results so the test completes in finite time.

When using virtual time, construct the pipeline inside the `withVirtualTime` supplier so the virtual scheduler is installed before timing operators create timers. Do not use `Thread.sleep` to synchronize tests, as that makes tests slow and sensitive to machine load.

## 13. Design workflow for aggregations on long-lived sources

When given an aggregation requirement, answer in order:

1. **Does the source terminate?** Determine whether the Publisher is finite, unbounded, or terminates only when a connection closes.
2. **When are results needed?** Do you need one final result, continuously updated state, or results per batch/window?
3. **Does the accumulator grow with data?** Counts or sums can use fixed state; lists and maps can grow without bound.
4. **What are the group boundaries?** Choose count, time, business events, or a combination of conditions.
5. **How fast does the consumer process?** Limit concurrency and pending batches/windows.
6. **What if no boundary arrives?** Set timeouts, cancellation, or operational policies for long-running sessions.
7. **How does a group failure affect things?** Decide on retry, logged skip, dead-letter storage, or terminating the pipeline.

A sound design clarifies when a result is emitted, how much data can be held in memory, and what happens if the source never completes.

## 14. Practice exercise

A transaction monitoring service receives continuous events from a message broker. Each transaction has an amount, an account ID, and a timestamp. A dashboard needs to display the total amount for each one-minute interval; a persistence service needs to write all transactions in batches of up to 200 elements or waiting at most two seconds; an alert needs to fire immediately when a transaction exceeds a threshold.

Design three processing branches:

- A dashboard branch using time-based `window` and `reduce` to compute per-minute totals.
- A persistence branch using `bufferTimeout` and bounded concurrency when writing batches.
- An alert branch using `any` or `filter` composition to react immediately when an over-threshold transaction appears.

Then answer:

1. Why does `reduce` over the entire transaction source not emit a final total if the broker sends no completion signal?
2. Why can `reduce` inside each one-minute window emit a result even while the outer source continues?
3. If `collectList` is used over the entire source, how does memory change over time?
4. When batch persistence is slower than arrival rate, what bounds need to be applied?
5. If a minute has no transactions, how should the dashboard represent that interval?
6. Once the alert finds an over-threshold transaction, why can the alert branch terminate early while the persistence branch continues?

Write `StepVerifier` tests for at least one window, one partial batch emitted when the source completes, and one alert condition satisfied before the unbounded source ends.

## Conclusion

Aggregations such as `count`, `collectList`, and `reduce` typically require `onComplete` to emit a final result, so they cannot complete on an unbounded source without a stopping boundary. `scan` emits accumulated state after each element, while `bufferTimeout` and `windowTimeout` split the stream into finite groups for separate aggregation. When designing long-lived pipelines, control the size of accumulators, batches, windows, and concurrency; bound the source when a final result is needed; and test demand, cancellation, and behavior when the source never completes.
