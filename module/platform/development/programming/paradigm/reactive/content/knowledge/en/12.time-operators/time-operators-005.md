# throttle and sample: Selecting Values by Time Cadence

In an event stream, a source may emit more values than an application needs to display or process. For example, a stock-price monitoring UI may receive hundreds of updates per second while only needing to refresh the screen a few times per second. A service receiving changes from a search box may only need to issue a query after the user stops typing. In these situations, we need to select values over time and decide which intermediate values can be skipped.

Project Reactor provides the operators `sample`, `sampleFirst`, and `sampleTimeout` to address different needs. In many other reactive libraries, the corresponding behaviors are commonly called `throttleLast`, `throttleFirst`, and `debounce`. Naming across libraries is not completely uniform, so understand the value-selection rules rather than relying solely on operator names.

This lesson belongs to the **Time** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the time-based operators in this lesson are applied alongside `Mono`, `Flux`, schedulers, error handling, and Java pipeline testing.

The examples use Project Reactor. Names such as `marketFeed`, `queryChanges`, `log`, or `Event` represent application components; replace them with your project's actual types and beans.

## Learning Objectives

After this lesson, you can:

- Explain how `sample` selects the latest value at periodic sampling intervals.
- Distinguish `sample` from `sampleFirst` and understand behaviors commonly known as `throttleLast` and `throttleFirst`.
- Use `sampleTimeout` to emit a value only after a period with no new events.
- Choose a scheduler and time interval appropriate for the processing purpose.
- Explain why sampling operators drop some values and do not replace backpressure.
- Test sampling cadences and value-dropping behavior using `StepVerifier`.

## 1. Why Sample by Time?

Suppose a source emits temperature readings continuously:

~~~java
Flux<Temperature> readings = sensor.readings();
~~~

If the sensor emits 100 samples per second while the UI only needs to update twice per second, sending every sample to the UI can waste bandwidth and rendering work. We can select one representative value within each time interval:

~~~java
Flux<Temperature> displayReadings =
    readings.sample(Duration.ofMillis(500));
~~~

`sample` picks the latest value received at each sampling tick. If multiple samples arrive within 500 ms, older samples in the same interval are skipped and only the latest value is emitted at the sampling tick. If no new value arrives during an interval, the operator does not fabricate a dummy element.

Sampling is useful when the latest state is more valuable than the full update history. For example:

- A monitoring UI only needs the latest status periodically.
- A dashboard needs to reduce the frequency of chart updates.
- A telemetry stream can drop intermediate samples when the goal is observing trends.
- An aggregator needs one most-recent value at periodic points in time.

Do not sample if every event must be processed—such as payment transactions, balance changes, audit events, or device control commands. In those cases, dropping an event can produce incorrect business results.

## 2. sample: Emitting the Latest Value on a Periodic Cadence

`sample(Duration)` samples on a fixed time interval. On each tick, the operator emits the latest value it has received since the previous sampling tick:

~~~java
Flux<PriceUpdate> sampledPrices =
    marketFeed()
        .sample(Duration.ofMillis(250));
~~~

With a 250 ms sampling interval, there are roughly four sampling ticks per second. If values 101, 102, and 103 arrive within one interval, the latest value at the tick—103—is selected. The two earlier values are not forwarded downstream.

You can picture the flow as follows:

~~~text
Source events:   A  B C     D E F G       H
                 |  | |     | | | |       |
Sampling ticks:  ^          ^             ^
Emitted values:  C          G             H
~~~

The diagram illustrates: at each tick, `sample` takes the latest value received before that tick. The actual timing of ticks depends on the scheduler and when subscription began.

### Using a Sampler Publisher

Besides `Duration`, Reactor can sample based on a `Publisher` emitting tick signals:

~~~java
Flux<MetricSnapshot> snapshots =
    metricEvents()
        .sample(Flux.interval(Duration.ofSeconds(1)));
~~~

`Flux.interval` emits a signal every second. Each sampler signal asks `sample` to emit the latest pending value from `metricEvents`, if any exists. This is useful when the sampling cadence comes from another source, such as a scheduling trigger or synchronization signal.

The sampler only determines when sampling happens. It does not produce data values on behalf of the primary source and does not slow down the primary source. If the source emits faster than the sampling cadence, intermediate values are intentionally dropped.

### Choosing a Scheduler for the Sampling Cadence

With the `Duration` overload, Reactor uses the default scheduler for time operations. When you need control over where ticks are emitted, use the overload accepting a `Scheduler`:

~~~java
Flux<MetricSnapshot> snapshots =
    metricEvents()
        .sample(
            Duration.ofSeconds(1),
            Schedulers.parallel()
        );
~~~

Choose a scheduler matching the application's characteristics and time-management model. In tests, Reactor's virtual scheduler lets you control time without real waiting. Do not use a scheduler blocked by long synchronous work to emit sampling ticks, because ticks may fall behind schedule.

## 3. sampleFirst: Keeping the First Element in Each Window

`sample` picks the latest element at each periodic tick. `sampleFirst` works by a different rule: when a window is open, the first element to arrive is emitted immediately; subsequent elements are then dropped until the time window ends.

~~~java
Flux<ClickEvent> acceptedClicks =
    clickEvents()
        .sampleFirst(Duration.ofSeconds(1));
~~~

This is the behavior commonly called `throttleFirst`. If a user clicks repeatedly, the application accepts the first click within a one-second window and drops subsequent clicks for the remainder of the window.

Example:

~~~text
Incoming events:   A B C       D E       F G H
                   | | |       | |       | | |
Windows:           [----1s----][----1s----][--->
Emitted values:    A           D         F
~~~

In this example, A opens the first window and is emitted immediately. B and C are dropped. When the next window opens, D is the first element so it is emitted; E is dropped. F opens the following window.

`sampleFirst` is suitable when you need to limit the frequency of accepting an action while still responding immediately on the first occurrence:

- Blocking repeated button clicks within a short interval.
- Reducing the handling frequency of mouse events or UI interactions.
- Taking only the first sample of a dense burst of events.
- Rate-limiting outbound requests when the first event requires immediate response.

Do not use `sampleFirst` if the requirement is to always retain the latest state. In that case `sample` is usually more appropriate.

## 4. sampleTimeout: Emitting Only After the Stream Temporarily Quiets

`sampleTimeout` applies a wait duration to each element. When an element arrives, the operator creates a corresponding timeout `Publisher`. If a new element arrives before that `Publisher` signals, the old element is discarded. Only an element that is not superseded throughout the wait period is emitted.

~~~java
Flux<String> stableQueries =
    queryChanges()
        .sampleTimeout(
            query -> Mono.delay(Duration.ofMillis(300))
        );
~~~

This behavior is commonly called `debounce` or `throttleWithTimeout`. With a search box, a user may type continuously: each new character causes the previous character's wait timer to be cancelled. Only when the user stops typing for a full 300 ms is the final content emitted to the search-service call step.

~~~text
Time:            0ms   100ms  180ms            480ms
Value:           "r"   "re"   "rea"             |
Wait timer:      start cancel start -------- expires
Emitted value:                               "rea"
~~~

In the diagram, `r` and `re` are superseded before their wait period expires. `rea` is emitted after no new value arrives for 300 ms.

`sampleTimeout` differs from `sample(Duration)` in that the wait period is recalculated per element. `sample` uses a periodic cadence independent of when individual events arrive; `sampleTimeout` waits for a quiet period after the most recent event.

You can use a wait duration that varies per element:

~~~java
Flux<SearchResult> stableResults =
    searchRequests()
        .sampleTimeout(request ->
            Mono.delay(
                request.isUrgent()
                    ? Duration.ofMillis(50)
                    : Duration.ofMillis(300)
            )
        )
        .flatMap(searchService::search);
~~~

This example illustrates choosing the wait duration based on properties of each request. Ensure the function creating the timeout `Publisher` does not perform blocking I/O and is safe to invoke for every element.

## 5. Comparing sample, sampleFirst, and sampleTimeout

All three operators can reduce the number of emitted elements, but when and how they select values differ:

| Operator | Selection Rule | Emission Time | Common Name in Other Libraries |
|---|---|---|---|
| `sample(Duration)` | Latest value within the sampling interval | On a periodic cadence | `throttleLast` or `sample` |
| `sampleFirst(Duration)` | First value in the window | Immediately when the first element arrives | `throttleFirst` |
| `sampleTimeout(Function)` | Value not superseded within its wait period | After the stream has been quiet long enough | `debounce` or `throttleWithTimeout` |

For example, given the same burst of events A, B, and C arriving close together:

- `sample` may emit C at the next sampling tick.
- `sampleFirst` emits A immediately when the window opens and drops B and C within that window.
- `sampleTimeout` emits C after no new events arrive for the wait duration.

The term `throttle` can be used differently across RxJava, Reactor, and UI libraries. When porting code between libraries, compare the element-selection policy and emission timing rather than mechanically renaming operators.

## 6. Time Intervals, Boundaries, and Schedulers

Time operators depend on a scheduler and when subscription begins. A 500 ms interval is a duration measured by the clock the scheduler uses, not a time position extracted from payload timestamps.

This produces several consequences:

- Two subscribers subscribing to the same cold `Flux` at different times may have sampling cadences starting at different times.
- If the source emits an event at the exact moment a sampling tick occurs, processing order depends on the order signals are executed by the scheduler.
- A busy or blocked scheduler can cause time signals to be processed late.
- Time operators are based on processing time; they do not automatically sort events by event timestamp.
- If event-time windows are needed, handle timestamps and watermarks at an appropriate layer instead of assuming `sample(Duration)` understands business time.

With data sources whose timestamps arrive late or out of order, `sample(Duration)` still selects based on when the operator receives elements. For instance, an event carrying an older timestamp that arrives late can still become the latest value sampled at the next tick.

### Combining with publishOn

Downstream processing can be moved to another scheduler:

~~~java
Flux<PriceView> views =
    marketFeed()
        .sample(Duration.ofMillis(250))
        .publishOn(Schedulers.parallel())
        .map(this::toPriceView);
~~~

`sample` reduces the number of elements forwarded on the sampling cadence; `publishOn` shifts downstream processing onto the `parallel` scheduler. The two operators solve different tasks: one selects data over time, the other coordinates execution. Adding `publishOn` can introduce queues and prefetching; consider memory and latency when stacking multiple asynchronous boundaries.

## 7. Sampling and Backpressure

Sampling is not synonymous with backpressure. Backpressure is the mechanism where a `Subscriber` signals demand via `request(n)` so the `Publisher` respects consumption capacity. `sample`, `sampleFirst`, and `sampleTimeout` selectively filter which values are forwarded over time.

If the source can honor demand, Reactor operators coordinate requests according to the Reactive Streams contract and the operator's internal policy. However, dropping output values does not mean an external hot source has been slowed down. A callback or hardware device can still continue emitting data at its own pace.

Distinguish four needs:

- **Need only the latest state:** `sample` can reduce the number of updates forwarded.
- **Accept only the first event in a window:** `sampleFirst` can drop subsequent events during that interval.
- **Process only after events stop arriving:** `sampleTimeout` fits debouncing.
- **Must not lose data:** do not use sampling for business streams requiring completeness; use backpressure, bounded queues, or storage and acknowledgment at the source.

Sampling operators are not buffers that guarantee every event will be processed later. Discarded values will not reappear downstream. If every event carries business value, design storage or complete processing ahead of the display or aggregation stage.

## 8. Handling Completion, Errors, and Cancellation

Time operators still obey the Publisher–Subscriber lifecycle:

- If the source emits an error, the error propagates downstream through the pipeline.
- If the source completes, the operator terminates according to its rules; do not assume every pending value is emitted without checking the last-value emission policy of the overload in use.
- When downstream cancels the subscription, the operator cancels the timing work and upstream subscription it manages.
- If a sampler `Publisher` completes or emits an error, termination behavior is propagated according to the contract of the `sample` operator in use.

With `sample(Duration)`, some overloads let you specify how the final value is handled when the source completes. If business requirements demand emitting the last value even if it has not fallen on a sampling tick, check the `emitLast` overload in your project's Reactor version and test the completion case. Do not rely on a generic assumption about the final value when switching overloads or library versions.

With `sampleTimeout`, each event can create a timeout `Publisher`. When a new event arrives, the prior wait timer is replaced. Test the case where the source completes while a wait timer is still pending if business logic depends on emitting the final value.

## 9. Testing Time Operators

Do not use `Thread.sleep` in unit tests to wait for real time intervals. `StepVerifier` supports virtual time to advance the test clock quickly and reproducibly.

### Testing sample with a Controllable Sampler

You can use `TestPublisher` as both the data source and the sampler to drive ticks explicitly:

~~~java
TestPublisher<Integer> source = TestPublisher.create();
TestPublisher<Long> clock = TestPublisher.create();

Flux<Integer> sampled =
    source.flux().sample(clock.flux());

StepVerifier.create(sampled)
    .then(() -> {
        source.next(10, 20);
        clock.next(1L);
    })
    .expectNext(20)
    .then(() -> {
        source.next(30);
        clock.next(2L);
    })
    .expectNext(30)
    .then(source::complete)
    .verifyComplete();
~~~

Values 10 and 20 arrive before the first tick, so `sample` emits 20. At the second tick, the latest value is 30, so it is emitted. `TestPublisher` helps verify element-selection rules without depending on a real clock.

### Testing sampleFirst

~~~java
StepVerifier.create(
        Flux.range(1, 5)
            .sampleFirst(Duration.ofSeconds(1))
    )
    .expectNext(1)
    .verifyComplete();
~~~

`Flux.range` emits five elements synchronously. The first element opens the one-second window and is emitted; the remaining elements arrive within the same window and are dropped. This test verifies the window's first-element selection behavior.

### Testing sampleTimeout with Virtual Time

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.just("r", "re", "rea")
            .concatWith(Flux.never())
            .sampleTimeout(value ->
                Mono.delay(Duration.ofSeconds(1))
            )
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(1))
    .expectNext("rea")
    .thenCancel()
    .verify();
~~~

The values are emitted synchronously in rapid succession, so the wait timers for `r` and `re` are superseded. `concatWith(Flux.never())` keeps the source open after the burst; `rea` is the last pending value and is emitted after virtual time advances by one second. `StepVerifier` then cancels the subscription. The test does not wait a real-world second.

When writing time tests, construct the pipeline inside the `withVirtualTime` supplier so the virtual scheduler is installed before time operators are initialized. Avoid holding a pre-constructed `Flux` if it has already captured a real scheduler.

## 10. Choosing an Operator by Scenario

| Scenario | Choice | Reason |
|---|---|---|
| Dashboard needs latest value every 250 ms | `sample(250 ms)` | Takes the latest value on a periodic cadence |
| Ignore repeated actions, but respond immediately the first time | `sampleFirst(1 s)` | Emits first then locks the window for one second |
| Search when user stops typing for 300 ms | `sampleTimeout(300 ms)` | Emits only after a quiet period |
| Must process every transaction completely | Do not use sampling | Every element carries business significance |
| Need to throttle producer to consumer capacity | Backpressure / `request` | Sampling does not tell the source to slow down |

Before choosing, answer:

1. Does the application need the first value, the latest value, or the last value after a quiet period?
2. Does the time window start on a fixed cadence or when an element arrives?
3. Is dropping intermediate elements acceptable?
4. Is time measured by event arrival time or by business timestamp?
5. If the source completes before the next tick, must the final value be emitted?
6. When downstream cancels, must both the source and timing work be cancelled?

## 11. Practice Exercise

A monitoring UI receives continuous price updates for a stock ticker. The source may emit 200 updates per second. The UI only needs to display the latest price four times per second. Another screen needs to detect the first price jump in every two-second interval. An alert feature only sends a notification if the price stops changing for 500 ms.

Design the three pipelines:

~~~java
Flux<PriceUpdate> dashboard =
    priceFeed.sample(Duration.ofMillis(250));

Flux<PriceUpdate> firstJumpPerWindow =
    priceFeed.sampleFirst(Duration.ofSeconds(2));

Flux<PriceUpdate> stableAlerts =
    priceFeed.sampleTimeout(update ->
        Mono.delay(Duration.ofMillis(500))
    );
~~~

Then answer:

1. Which price does `dashboard` receive if 50 updates arrive within one 250 ms interval?
2. How does `firstJumpPerWindow` respond when multiple consecutive jumps occur within two seconds?
3. Which price does `stableAlerts` emit if the price keeps changing every 100 ms?
4. Why can the three pipelines above drop intermediate values without slowing down a hot source's emission rate?
5. If every price update must be saved for auditing, how should the storage stream and display stream be separated?
6. Write a `StepVerifier` test covering at least one `sample` tick and one subscription cancellation case.

An appropriate design can share the same event source across multiple branches, but each branch must have an explicit consumption policy. The storage branch must retain complete data; the display branch can sample to reduce update frequency; the alerting branch can debounce to avoid firing notifications continuously while prices are still fluctuating.

## Conclusion

`sample` emits the latest value on a periodic cadence, `sampleFirst` emits the first value in a window and drops subsequent ones, and `sampleTimeout` waits for a quiet period before emitting an unsuperseded value. These operators are useful when an application needs to reduce updates and can accept dropping intermediate data. They filter data by time, whereas backpressure regulates demand between `Publisher` and `Subscriber`. Understanding that distinction helps you choose the right policy for dashboards, UI events, telemetry, and time-processing pipelines in Reactor.
