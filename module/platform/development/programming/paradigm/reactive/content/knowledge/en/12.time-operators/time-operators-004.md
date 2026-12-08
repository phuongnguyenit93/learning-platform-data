# debounce: Waiting for a Quiet Period Before Emitting a Value

In an event stream, multiple values can arrive in rapid succession over a short period. A user types characters into a search box, drags a slider, resizes a window, or updates a filter. If every change triggers a query or an expensive computation, the application may generate a lot of work whose intermediate results are no longer needed.

**Debounce** solves that scenario by waiting for a quiet period after each value. Every new value arriving during the wait interval resets the timer. Only the latest value is emitted when no subsequent value appears before the wait interval ends. This is useful when you care about the final state after a burst of changes rather than every intermediate step.

In Project Reactor, `Flux.sampleTimeout` expresses this pattern using a companion timing publisher for each element. The current `Flux` API describes this operator as emitting the latest value when no subsequent element arrives within the window defined by its companion publisher. When the source completes, the last pending element is also emitted along with the completion signal. Therefore, when writing Reactor code, use `sampleTimeout` for debounce behavior instead of assuming a `debounce(Duration)` method exists.

## 1. How Does the Quiet Period Work?

Suppose the quiet period is set to 300 milliseconds. When a value arrives, a 300-millisecond timer starts. If another value arrives before the timer expires, the old timer is cancelled and a new timer starts from the latest value. When the latest value's timer expires without a new value arriving, that value is emitted downstream.

```text
Time:            0      100    180                 480       780
Input events:    --A-----B------C-------------------D---------|
                  |      |      |                   |
                  timer  timer  timer               timer
                  reset  reset  reset               waits full 300 ms

Output events:   ----------------C-------------------D---------|
```

In the first burst, A and B are superseded by newer values before the wait period finishes. C is emitted after no new value arrives for 300 milliseconds. D is likewise emitted after its own quiet period. If the source completes while the final value is still pending, `sampleTimeout` emits that final value upon completion.

Debounce is commonly referred to as *trailing-edge debounce*: it retains the last value of a burst of changes. The emission condition is not based on element count, but on elapsed time since the most recent element.

## 2. Using sampleTimeout in Reactor

A simple example is reducing the number of search queries as a user types continuously:

```java
Duration quietPeriod = Duration.ofMillis(300);

Flux<String> debouncedQueries = queryChanges
    .map(String::trim)
    .sampleTimeout(query -> Mono.delay(quietPeriod));
```

Each query creates a `Mono.delay(quietPeriod)` as its timing publisher. If a new query arrives before the current timing publisher emits a signal, the old window is invalidated and the old value is not emitted. When the newer query's timing publisher finishes without another query following it, that query is emitted.

To call a search service after debouncing, the pipeline can be chained as follows:

```java
Flux<SearchResult> results = queryChanges
    .map(String::trim)
    .sampleTimeout(query -> Mono.delay(Duration.ofMillis(300)))
    .distinctUntilChanged()
    .switchMap(query -> query.isBlank()
        ? Flux.empty()
        : searchService.search(query));
```

`sampleTimeout` reduces the number of queries sent to the service. `distinctUntilChanged` skips consecutive unchanged values. `switchMap` switches to a new search publisher when a new debounced query appears; an earlier active search publisher is cancelled according to the source's cancellation capability. When the user clears all input, the blank query still passes through the debounce step, and then `switchMap` returns `Flux.empty()` while cancelling the previous search.

Debounce delays emission time without altering the value. Choose the wait duration according to the desired user experience: too short may still trigger many queries; too long makes the UI feel sluggish after the user stops interacting.

## 3. Distinguishing debounce from sample and throttle

Time-based operators all reduce the number of output elements, but they answer different questions:

| Mechanism | Value Kept | When Emitted | Example Use Case |
| --- | --- | --- | --- |
| Debounce (`sampleTimeout`) | Latest value in a continuous burst | After no new value arrives during the quiet period | Searching after the user stops typing |
| `sample(Duration)` | Latest value in each fixed sampling window | On a periodic time cadence | Refreshing charts periodically |
| `sampleFirst(Duration)` | First value in each window | Immediately upon receiving the first value, then ignores values in the window | Limiting to the first action in an interval |
| `delayElements(Duration)` | Every value | Keeps all values, delaying each one | Slowing down emission rate |

For example, `sample(Duration.ofSeconds(1))` can emit one value per second if a new value arrived in the window. It does not wait for a quiet second after each event; sampling ticks keep running on a fixed period. `sampleFirst` keeps the first element and drops subsequent elements within the window. Debounce continually resets the emission point whenever a new value arrives.

```text
Input:            --A-B-C------D-E----------F----|

Debounce:         --------C----------E----------F|
sample (periodic):-----C----------E----------F----|
sampleFirst:      --A------------D----------F----|
```

The diagram illustrates the conceptual differences; the exact timing of `sample(Duration)` depends on when the scheduler and sampling windows start. Do not swap one operator for another simply because both reduce element counts.

## 4. Debounce Is Not Timeout

`timeout` monitors whether a source emits a signal within an allowed duration. If the duration expires with no signal, the pipeline times out and typically terminates with an error or switches to a fallback publisher. Debounce serves the opposite purpose: it intentionally waits for a quiet period to decide when to emit the latest value.

| Question | Appropriate Operator |
| --- | --- |
| Must an error be raised if no signal arrives within the allowed time? | `timeout` |
| When multiple consecutive values arrive, emit only the last after a quiet period? | `sampleTimeout` |
| Want to emit the latest value on a regular cadence? | `sample(Duration)` |
| Want to emit the first value immediately and ignore others for an interval? | `sampleFirst(Duration)` |

Do not use debounce to detect an idle connection or an unresponsive service. That case requires `timeout`, heartbeats, or an appropriate monitoring mechanism.

## 5. Choosing the Quiet Period and Time Unit

The debounce duration is a business parameter. For a search box, 200–400 milliseconds is often a good starting point to experiment with; for slider dragging, a shorter interval or combining with a drag-end event may be chosen; for autosave, the wait interval may be longer to avoid writing data after every keystroke.

```java
Duration searchQuietPeriod = Duration.ofMillis(300);
Duration autosaveQuietPeriod = Duration.ofSeconds(2);

Flux<String> searchTerms = searchInput
    .sampleTimeout(value -> Mono.delay(searchQuietPeriod));

Flux<Document> documentsToSave = documentChanges
    .sampleTimeout(change -> Mono.delay(autosaveQuietPeriod));
```

There is no single value that fits all sources. Consider:

- Average event frequency and burstiness.
- Cost of downstream work and limits of the called service.
- Delay acceptable to the user after stopping interaction.
- Whether skipping intermediate states is safe for the business domain.

Debounce only emits when at least one element has arrived. If the source completes without ever emitting an element, the result remains empty. If the source completes while a pending element is waiting, `sampleTimeout` emits the final element along with `onComplete`; thus a short finite source may emit its final value immediately upon completion rather than waiting the full debounce interval.

## 6. Scheduler Determines Where Timers Run

`Mono.delay` uses Reactor's default time scheduler. If scheduler control is needed, a scheduler can be passed into `Mono.delay`:

```java
Scheduler timer = Schedulers.parallel();
Duration quietPeriod = Duration.ofMillis(300);

Flux<String> debounced = queryChanges
    .sampleTimeout(value -> Mono.delay(quietPeriod, timer));
```

The scheduler here serves to measure time intervals. It does not automatically move all downstream processing onto another thread as desired. If subsequent work needs to move to a different scheduler, use `publishOn` at the appropriate position; if you need to control where the source subscription starts, consider `subscribeOn`.

Do not create a new scheduler per event. If the application creates a custom scheduler, manage and dispose it according to the application lifecycle. With Reactor's default schedulers, there is no need to manually close shared schedulers.

Debounce duration is relative time measured by the scheduler. It is not a guarantee that the callback will run at the exact 300th millisecond: CPU load, scheduling latency, and thread allocation can make the observed time later. Use it to coalesce events by quiet periods, not as a hard real-time clock.

## 7. Limits and Consequences of Skipping Intermediate Values

Debounce is a transformation that intentionally discards elements. If a burst brings 20 values within 200 milliseconds and the quiet period is 300 milliseconds, downstream typically receives only the last value of that burst. Earlier values are not stored to be emitted sequentially later.

This fits search state, filter selections, or cursor positions where only the latest state is meaningful. It is not suitable when every event must be processed—such as financial transactions, payment commands, audit events, or inventory changes. For those streams, use queues, buffers, batches, or durable brokers matching the data contract.

`sampleTimeout` has an overload accepting `maxConcurrency` to cap the number of concurrently active timing publishers. However, when this limit is reached, Reactor may drop new elements until a timeout finishes. That alters sampling behavior and can lose the latest value the application expects. Only use this overload after evaluating source rate and drop policy; do not treat it as a free memory limit.

If payloads hold resources that must be released when discarded, consider an appropriate Reactor discard hook to clean up resources. Do not hold external resources inside payloads and assume every element will reach the subscriber.

## 8. Combining Debounce with Error Handling and Cancellation

Debounce does not recover from errors on its own. If the source emits `onError`, the error propagates through the pipeline; if the timing publisher encounters an error, the pipeline cannot treat that window as a successful wait either. Error handling can be placed at a position matching the desired scope:

```java
Flux<String> queries = queryChanges
    .sampleTimeout(value -> Mono.delay(Duration.ofMillis(300)))
    .onErrorResume(error -> {
        log.warn("Unable to process search input stream", error);
        return Flux.empty();
    });
```

The snippet above converts errors from the entire debounce pipeline into an empty completion. If the business logic needs to report errors to the caller, preserve the error signal or translate it into a domain error instead of silently ignoring it.

When downstream cancels the subscription, Reactor cancels the subscription to the source and active timing publishers according to each publisher's capabilities. If a user navigates away or a request ends, this avoids continuing to wait on timers and performing unnecessary work. If downstream uses `switchMap`, the publisher processing the old query can also be cancelled when a new debounced query arrives.

## 9. Testing Debounce with Virtual Time

There is no need to wait hundreds of real milliseconds in unit tests. `StepVerifier.withVirtualTime` lets you advance a virtual clock to verify emission timing:

```java
StepVerifier.withVirtualTime(() ->
        Flux.concat(
            Flux.just("r", "re", "rea"),
            Mono.delay(Duration.ofMillis(400))
                .thenMany(Flux.just("react"))
        ).sampleTimeout(value -> Mono.delay(Duration.ofMillis(300)))
    )
    .thenAwait(Duration.ofMillis(300))
    .expectNext("rea")
    .thenAwait(Duration.ofMillis(100))
    .expectNext("react")
    .verifyComplete();
```

The first three values arrive immediately at the start, so `r` and `re` are superseded; `rea` is emitted after 300 milliseconds of quiet. The value `react` arrives at the 400-millisecond mark. The source completes right after, so the final value is emitted upon completion according to `sampleTimeout` behavior.

When testing, also cover these cases:

1. Multiple elements arrive before the timer expires: only the last element is emitted.
2. Gap between two elements exceeds the quiet period: both are emitted.
3. Source completes while an element is still pending: the final element is emitted upon completion.
4. Empty source: no elements are emitted.
5. Source errors or downstream cancels: verify terminal signals and termination of related work.

## 10. Choosing Debounce When Final State Matters More Than Change History

Use debounce when consecutive events represent newer versions of the same intent and downstream work only needs the latest version after the user or source stops changing for a period of time. In Reactor, `sampleTimeout(value -> Mono.delay(quietPeriod))` directly expresses this rule. Choose the wait duration based on user experience and system cost, combine with `distinctUntilChanged` to skip repeated values, and use `switchMap` when switching to the latest work.

Before applying it, confirm that dropping intermediate values is safe. Debounce does not slow down the producer to process every element and does not replace backpressure or durable storage. When every event carries business meaning, preserve the full stream and choose a different throttling/buffering strategy. When only the state after a quiet period matters, debounce reduces redundant work and keeps reactive pipelines cleaner.
