# Measuring Time Intervals Between Elements

In an asynchronous event stream, the interval between two consecutive elements can reveal whether a source is emitting steadily, slowing down, or going through a load spike. For example, an order-tracking service may need to detect when updates from a shipping partner arrive too infrequently; a telemetry system may need to measure sensor data cadence; a message-processing pipeline may need to determine the wait time between arrivals.

Reactor provides time operators to observe signal cadence. For measuring intervals between elements, the commonly used operator is `elapsed()`. This operator pairs each element with the elapsed time since the previous `onNext` signal; for the first element, the elapsed time is measured from when subscription started. The result helps analyze emission cadence without manually managing timestamps for every element.

This lesson belongs to the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while using `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The content focuses on measuring time intervals at the right observation boundary, distinguishing signal intervals from business timestamps, and verifying results with virtual time.

## 1. What Does `elapsed()` Measure?

`elapsed()` transforms each element `T` into a `Tuple2<Long, T>`:

- `getT1()` is the elapsed time in milliseconds since the previous `onNext` signal.
- `getT2()` is the original emitted element.

For the first element, the starting point is when the subscription was established. For subsequent elements, the starting point is when the operator observed the previous element.

```java
Flux<String> events = Flux.just("created", "paid", "packed");

Flux<Tuple2<Long, String>> measured = events.elapsed();

measured.subscribe(tuple -> {
    Long gapMs = tuple.getT1();
    String event = tuple.getT2();
    System.out.println(event + " arrived after " + gapMs + " ms");
});
```

`Flux.just` emits elements almost instantaneously, so the measured intervals are usually tiny. In real applications, the source may be a socket, message broker, timer, or an asynchronous publisher with real latency.

The diagram below illustrates how intervals are calculated:

```text
Subscription
     |
     |---- 120 ms ---- onNext(A)
                          |
                          |---- 450 ms ---- onNext(B)
                                               |
                                               |---- 80 ms ---- onNext(C)

elapsed output:
  (120, A), (450, B), (80, C)
```

`elapsed()` measures observed time between signals at the operator's position. It does not automatically know when the event occurred in the source system, nor does it measure business processing time before the event was emitted into the pipeline.

### First Element and Empty Streams

For a non-empty `Flux`, the first tuple measures the time from subscription until the first element reaches `elapsed`. For a single-value `Mono`, the result is also one tuple representing the time from subscription to that value. If the source completes without emitting an element, no tuples are produced.

The operator does not fabricate an extra element when the source completes or errors. It attaches timing only to `onNext` signals. Consequently, the time from the last element to `onComplete` does not appear in `elapsed()` output.

## 2. Using `Tuple2` Results in a Pipeline

The output of `elapsed()` is typically mapped right away to a domain type so the rest of the pipeline does not have to work directly with `Tuple2`.

```java
record EventGap(OrderEvent event, Duration sincePrevious) {}

Flux<EventGap> gaps = orderEvents
    .elapsed()
    .map(tuple -> new EventGap(
        tuple.getT2(),
        Duration.ofMillis(tuple.getT1())
    ));
```

After converting to `Duration`, comparisons and business rules become clearer:

```java
Flux<EventGap> delayedEvents = gaps
    .filter(gap -> gap.sincePrevious().compareTo(Duration.ofSeconds(5)) > 0);
```

This pipeline keeps events whose gap from the preceding event exceeds five seconds. Note that the first element is measured against subscription time, so if you do not want to evaluate source startup wait time, you can handle the first element separately or record a marker flag during transformation.

Example handling the first element separately:

```java
Flux<EventGap> gapsAfterFirst = orderEvents
    .elapsed()
    .skip(1)
    .map(tuple -> new EventGap(
        tuple.getT2(),
        Duration.ofMillis(tuple.getT1())
    ));
```

`skip(1)` discards the first tuple, so the remaining tuples reflect only intervals between consecutive elements. This approach fits when the goal is measuring inter-event cadence and startup wait before the first event is irrelevant.

## 3. Where to Place `elapsed()` in a Pipeline?

Operator placement determines which interval is observed. Consider two pipelines:

```java
Flux<EventGap> sourceGaps = eventSource
    .elapsed()
    .publishOn(Schedulers.parallel())
    .map(this::process);

Flux<EventGap> downstreamGaps = eventSource
    .publishOn(Schedulers.parallel())
    .elapsed()
    .map(this::process);
```

In the first pipeline, `elapsed()` sits before `publishOn`, so it measures intervals as signals cross the boundary between `eventSource` and `elapsed`. Any queueing and scheduling delay inside `publishOn` happens after the measurement point.

In the second pipeline, `elapsed()` sits after `publishOn`, so it measures intervals between signals as observed downstream after passing through queues and the scheduler. The measured gaps may include thread-switching overhead, queueing, and scheduling latency.

Choose placement based on the question you need to answer:

- To measure event cadence arriving from the source: place `elapsed()` immediately after the source.
- To measure signal cadence entering a specific processing stage: place the operator right before that stage.
- To observe cadence after a scheduler switch: place it after the corresponding `publishOn`.
- To measure intervals between results after filtering or merging: place it after the operator that alters the stream of elements.

For instance, placing `elapsed()` after `filter` measures intervals between the elements remaining after filtering. Filtered-out elements do not appear, and their elapsed time is folded into the interval between the retained elements. Placing it before `filter` measures intervals across all incoming events, including those later discarded.

## 4. Choosing a Scheduler for Measurement

Reactor provides the `elapsed(Scheduler)` overload to specify the scheduler used as the time source for measurement. The no-argument overload uses Reactor's default scheduler (`Schedulers.parallel()`).

```java
Flux<Tuple2<Long, Event>> measured = eventSource
    .elapsed(Schedulers.parallel());
```

Passing an explicit scheduler is useful when you need clock control in tests or want measurements aligned with an application-managed scheduler. Distinguish the scheduler used for timing from the scheduler executing downstream callbacks: `elapsed(scheduler)` selects the clock for measurement, whereas `publishOn` and `subscribeOn` control where pipeline stages execute.

Example separating the two roles:

```java
Flux<EventGap> gaps = eventSource
    .elapsed(Schedulers.parallel())
    .map(tuple -> new EventGap(
        tuple.getT2(),
        Duration.ofMillis(tuple.getT1())
    ))
    .publishOn(Schedulers.boundedElastic())
    .map(this::persistGap);
```

Here, `elapsed`'s scheduler provides the clock for measurement; `publishOn` moves persistence work onto a scheduler suited for blocking tasks. These two roles should not be confused.

## 5. Distinguishing Intervals from Absolute Timestamps

`elapsed()` and `timestamp()` can both return `Tuple2<Long, T>`, but the meaning of the first element differs:

| Operator | Time Value | Question Answered |
|---|---|---|
| `elapsed()` | Milliseconds since the previous `onNext` signal; for the first element, since subscription. | How far apart are two signals? |
| `timestamp()` | Timestamp when the signal was observed, in epoch milliseconds. | When was the signal observed? |
| `timed()` | Wraps the element in `Timed<T>`, providing interval, timestamp, and time since subscription. | Need multiple timing metrics for the same signal? |

Example using `timestamp()`:

```java
Flux<Tuple2<Long, Event>> stamped = eventSource.timestamp();

stamped.subscribe(tuple -> {
    Instant observedAt = Instant.ofEpochMilli(tuple.getT1());
    Event event = tuple.getT2();
    audit(event, observedAt);
});
```

This timestamp is when Reactor observes the signal at the operator's location. It is not necessarily when the event was created in the source system. If the event already carries `occurredAt`, keep that timestamp separate to distinguish business occurrence time from ingestion time.

### Using `timed()` for Complete Timing Information

`timed()` emits `Timed<T>`, providing timing properties with clearer semantics than a tuple:

```java
Flux<Timed<Event>> timedEvents = eventSource.timed();

timedEvents.subscribe(timed -> {
    Event event = timed.get();
    Duration gap = timed.elapsed();
    Instant observedAt = timed.timestamp();
    Duration sinceSubscription = timed.elapsedSinceSubscription();

    recordTiming(event, gap, observedAt, sinceSubscription);
});
```

The fields distinguish:

- `elapsed()`: time from the previous signal to the current signal; for the first element, from subscription.
- `timestamp()`: time the signal was observed as an `Instant`.
- `elapsedSinceSubscription()`: total time elapsed from subscription to the current signal.

If you only need the interval in milliseconds, `elapsed()` is usually sufficient, lightweight, and simple. If you simultaneously need interval, timestamp, and elapsed time since subscription, `timed()` expresses that intent more clearly.

## 6. Measuring Event Cadence in Practical Scenarios

### Detecting Silence Gaps Between Events

A service may log unusually large gaps between messages:

```java
Flux<GapAlert> alerts = messageStream
    .elapsed()
    .filter(tuple -> tuple.getT1() > 10_000)
    .map(tuple -> new GapAlert(
        tuple.getT2().sourceId(),
        Duration.ofMillis(tuple.getT1())
    ));
```

The pipeline emits an alert when the interval between two observed signals exceeds ten seconds. If the source stops emitting for a long period and then completes, `elapsed()` does not automatically emit an alert for that trailing silence. When you need to detect the absence of signals within a time limit, consider `timeout` or a dedicated monitoring timer.

### Approximating Arrival Rate

When elements arrive steadily, the average gap can estimate arrival rate. For example, an average gap of 20 ms corresponds to roughly 50 elements per second. However, do not conclude steady throughput from a single measurement; real streams often have bursts and idle periods.

Simple cumulative statistics can be built:

```java
record GapStats(long count, long totalMillis, long maxMillis) {
    GapStats add(long gap) {
        return new GapStats(
            count + 1,
            totalMillis + gap,
            Math.max(maxMillis, gap)
        );
    }

    double averageMillis() {
        return count == 0 ? 0.0 : (double) totalMillis / count;
    }
}

Flux<GapStats> stats = eventStream
    .elapsed()
    .map(Tuple2::getT1)
    .scan(new GapStats(0, 0, 0), GapStats::add);
```

In this example, `scan` emits updated statistics after each measured gap. `count` includes the first interval from subscription to the first element. If you only want statistics for inter-element gaps, insert `skip(1)` before mapping the tuple to milliseconds.

For reliable operational metrics, aggregate statistics over time windows or batches and track medians, percentiles, and maximum values. Averages can hide rare but severe latency spikes.

### Comparing Business Occurrence Time with Ingestion Time

Suppose each event has an `occurredAt` created by the source system and an adapter attaches `receivedAt` on arrival. You can use `timestamp` to record observation time and estimate transit latency:

```java
Flux<ObservedEvent> observed = eventStream
    .timestamp()
    .map(tuple -> new ObservedEvent(
        tuple.getT2(),
        Instant.ofEpochMilli(tuple.getT1())
    ));
```

Then, if the source clock and receiving system clock are suitably synchronized, `receivedAt - occurredAt` can estimate transport delay. State clock-synchronization assumptions explicitly; otherwise, differences may reflect clock skew rather than network latency.

`elapsed()` is better suited for measuring signal cadence observed at a point in a pipeline. `timestamp()` is better suited for recording observation timestamps. Source-supplied timestamps should be preserved separately for business-time analysis.

## 7. Distinguishing `elapsed`, `delayElements`, `timeout`, and `interval`

These time operators have similar-sounding names but serve different purposes:

| Operator | Effect | Does It Measure Current Intervals? |
|---|---|---|
| `elapsed()` | Pairs each element with the time since the previous signal. | Yes. |
| `delayElements(duration)` | Delays delivering each element downstream. | No; it changes when elements are observed. |
| `timeout(duration)` | Emits an error if no next signal arrives within the allowed limit. | No; it enforces a wait limit. |
| `interval(period)` | Generates a stream of numbers on a periodic cadence. | No; it creates a new cadence. |
| `timestamp()` | Attaches the observation timestamp to each element. | No; it records an absolute point in time. |

Example of `delayElements`:

```java
Flux<Event> slowed = eventStream
    .delayElements(Duration.ofMillis(200));
```

Each element is delayed before moving downstream. If `elapsed()` is placed after `delayElements`, measurements reflect both the source cadence and the delay added by the operator. If the goal is observing the original cadence, place `elapsed()` before `delayElements`.

Example of `timeout`:

```java
Flux<Event> monitored = eventStream
    .timeout(Duration.ofSeconds(15));
```

If no signal arrives within the configured limit, the pipeline emits a timeout error. `elapsed()` only reports elapsed time when the next element arrives; it does not emit an error simply because a gap is large.

Example of `interval`:

```java
Flux<Long> heartbeat = Flux.interval(Duration.ofSeconds(1));
```

`interval` creates a periodic cadence source, commonly used for heartbeats or polling. `elapsed` observes the cadence of an existing source; `interval` produces a new time source.

## 8. Measured Intervals Are Affected by the Pipeline

Intervals between signals at an operator can differ from intervals between events at the source. Common contributing factors include:

- **Backpressure:** a demand-respecting source may wait for the subscriber to request more elements, shifting observed cadence to match consumption speed.
- **Buffers and prefetching:** elements may be prefetched and wait in queues; measurements after a queue include that wait time.
- **Schedulers:** thread switches can add scheduling latency and resource contention.
- **Filtering or aggregating operators:** placing `elapsed` after these steps measures the cadence of the remaining transformed elements.
- **Synchronous processing:** a slow downstream callback can affect when the next element is observed in sequential pipelines.

Therefore, document the measurement point in metric names. For example, `source.interarrival.ms` and `after-enrichment.interarrival.ms` are two distinct measurements, even though both use `elapsed()`.

### Do Not Use `elapsed()` to Measure Per-Element Processing Time

Suppose each element goes through a processing function taking 100 ms. `elapsed()` after the source measures gaps between elements arriving at the measurement point; it does not measure when the mapper starts and finishes for each individual element.

To measure processing duration per element, record start and end points around the processing step:

```java
Flux<ProcessedEvent> processed = eventStream.map(event -> {
    long started = System.nanoTime();
    try {
        return process(event);
    } finally {
        long durationNanos = System.nanoTime() - started;
        processingTimer.record(durationNanos, TimeUnit.NANOSECONDS);
    }
});
```

`System.nanoTime()` is suited for measuring durations within the same JVM because it uses a monotonic clock for computing differences. Avoid `System.currentTimeMillis()` for measuring short durations whenever possible, since the system clock can be adjusted.

For asynchronous processing returning a `Mono` or `Flux`, wrap the measurement around the inner publisher using operators like `doOnSubscribe` and `doFinally`, or use a reactive-aware timing abstraction so duration is measured from subscription through completion, error, or cancellation. Do not measure only the time to construct the publisher inside the mapper, because asynchronous work completes later.

## 9. Measuring Total Stream Completion Time

`elapsed()` does not emit a total duration value when the source completes. To measure the lifetime of an entire subscription, record the start time upon subscription and compute duration in `doFinally`:

```java
Flux<Event> measuredLifetime = Flux.defer(() -> {
    long started = System.nanoTime();

    return eventSource.doFinally(signalType -> {
        long duration = System.nanoTime() - started;
        subscriptionTimer.record(duration, TimeUnit.NANOSECONDS);
        log.info("Subscription finished with {}", signalType);
    });
});
```

`Flux.defer` creates a separate start mark per subscription. `doFinally` is invoked when the subscription ends via complete, error, or cancel, so the measurement covers the full observed subscription lifecycle.

If you only need the time from subscription until a `Mono` emits a value, you can use `timed()` or `elapsed()` on the `Mono`. If you need time until the terminal signal even when empty or cancelled, measure the lifecycle with `doFinally` as shown above.

## 10. Testing Intervals with Virtual Time

Do not use `Thread.sleep` in tests to create spacing between elements. It makes tests slow, sensitive to machine load, and hard to verify accurately. Reactor Test provides `StepVerifier.withVirtualTime` to control time without real waiting.

Example testing `elapsed()` with `Flux.interval`:

```java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .take(3)
            .elapsed()
    )
    .thenAwait(Duration.ofSeconds(3))
    .assertNext(tuple -> {
        assertEquals(1_000L, tuple.getT1());
        assertEquals(0L, tuple.getT2());
    })
    .assertNext(tuple -> {
        assertEquals(1_000L, tuple.getT1());
        assertEquals(1L, tuple.getT2());
    })
    .assertNext(tuple -> {
        assertEquals(1_000L, tuple.getT1());
        assertEquals(2L, tuple.getT2());
    })
    .verifyComplete();
```

The supplier passed to `withVirtualTime` constructs the pipeline after the virtual scheduler is installed. The three elements from `interval` appear one second apart; because the first element is also measured from subscription, the first interval is one second.

If you want to skip the interval from subscription to the first element, add `skip(1)` after `elapsed()` and assert only the remaining two intervals. When testing a pipeline with an explicitly passed scheduler, ensure that scheduler is also the controlled virtual scheduler; if a different real scheduler is used, `thenAwait` cannot control that scheduler's clock.

Cases to test:

- The first element is measured from subscription time.
- Subsequent elements report intervals matching virtual time.
- Empty sources emit no tuples and complete normally.
- Erroring sources propagate errors without producing dummy tuples for terminal signals.
- `skip(1)` drops the first interval cleanly when only inter-element gaps matter.
- Placing `elapsed` before or after `publishOn`, `filter`, and `delayElements` produces measurements matching the intended boundary.

## 11. Real-World Scenario: Monitoring Shipping Update Cadence

A system receives vehicle location updates from a shipping partner. The service needs to detect when a vehicle stops sending data for an unusually long time and record update cadence to analyze integration quality.

A pipeline can measure intervals before data enrichment:

```java
Flux<PositionGap> positionGaps = positionEvents
    .elapsed()
    .map(tuple -> new PositionGap(
        tuple.getT2().vehicleId(),
        tuple.getT2().position(),
        Duration.ofMillis(tuple.getT1())
    ));

Flux<PositionGap> slowUpdates = positionGaps
    .filter(gap -> gap.sincePrevious().compareTo(Duration.ofSeconds(30)) > 0);
```

If each vehicle has its own logical stream, group by `vehicleId` before measuring so intervals are computed per vehicle. Measuring directly on a stream merging many vehicles allows events from other vehicles to shorten intervals between elements and hide the fact that a specific vehicle has gone silent.

Example of grouping:

```java
Flux<VehicleAlert> alerts = positionEvents
    .groupBy(PositionEvent::vehicleId)
    .flatMap(vehicleStream -> vehicleStream
        .elapsed()
        .skip(1)
        .filter(tuple -> tuple.getT1() > 30_000)
        .map(tuple -> new VehicleAlert(
            vehicleStream.key(),
            tuple.getT2(),
            Duration.ofMillis(tuple.getT1())
        ))
    );
```

This snippet illustrates per-group measurement. In systems with many or constantly changing vehicles, manage group counts, group lifecycles, and state cleanup. In addition, `elapsed()` only emits an alert when the next element arrives after the silence. If you need an alert immediately once 30 seconds pass without a new event, combine a timer or per-group `timeout`.

## 12. Checklist for Measuring Time Intervals

- Decide whether to measure from subscription to the first element or only between consecutive elements.
- Place `elapsed()` at the exact boundary to observe: before or after filter, buffer, scheduler, or processing steps.
- Use `getT1()` as milliseconds and `getT2()` to retrieve the original element.
- Convert to `Duration` early if business logic compares durations.
- Use `timestamp()` when an absolute observation time is needed; use payload timestamps when business occurrence time is needed.
- Use `timed()` when interval, timestamp, and time since subscription are all needed together.
- Do not confuse measuring intervals with delaying (`delayElements`), detecting timeouts (`timeout`), or generating cadences (`interval`).
- Do not use `elapsed()` to measure per-element processing time or total subscription lifetime.
- Use `System.nanoTime()` or appropriate timing tools for processing duration; use `doFinally` to measure lifecycle through complete, error, or cancel.
- Use `StepVerifier.withVirtualTime` to test timing without relying on `Thread.sleep`.
- When measuring a stream merging multiple entities, consider grouping by key before measuring so cadences of different entities are not mixed.

When placed at the right boundary with clear understanding of each reference point, `elapsed()` offers a straightforward way to observe the emission cadence of a `Flux` or `Mono`. Combining it with `timestamp`, `timed`, schedulers, and virtual-time testing distinguishes inter-signal latency, observation time, and processing time in a reactive pipeline.
