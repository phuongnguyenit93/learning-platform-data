# Racing Data Sources, Timers, and Cancellation Signals

In a reactive pipeline, a result may come from multiple sources: a primary service, a backup replica, a cache, or a timer. Applications often need to decide which source wins, when to stop waiting, and what happens to the remaining work. Project Reactor provides operators such as `firstWithSignal` and `timeout` to coordinate these signals. Subscription cancellation stops consuming losing sources once a result is no longer needed.

This lesson belongs to the **Time** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in terms of asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The content focuses on racing data Publishers, timers, and cancellation in Project Reactor.

## Racing Between Signals

A Publisher does more than emit data. It can emit `onNext`, terminate normally with `onComplete`, or terminate with `onError`. When multiple Publishers participate in a race, you must define which signal type counts as the winning condition.

For example, an application needs to fetch a user profile from a primary service and a backup replica. Three scenarios can occur:

- The primary service returns data first: the primary result is used.
- The backup service returns data first: the backup result is used.
- One source emits an error or completes empty before the other has data: the outcome depends on the operator's signal-selection policy.

A racing operator does not infer the business meaning of data on its own. It simply applies the signal-selection rule you specify.

## Choosing the First Signal with Mono.firstWithSignal

`Mono.firstWithSignal(...)` selects the `Mono` that emits a signal first. That signal can be:

- `onNext(value)`: the Publisher emits a value.
- `onComplete`: the Publisher completes without a value.
- `onError(error)`: the Publisher terminates with an error.

For example, two services returning the same result type:

~~~java
Mono<Profile> fastestProfile = Mono.firstWithSignal(
    primaryProfileService.fetch(userId),
    replicaProfileService.fetch(userId)
);
~~~

The Publisher that emits the first signal determines the result of `fastestProfile`. Once one source wins, the remaining sources are cancelled via the operator's cancellation mechanism.

An important point to note is that **the first signal is not synonymous with the first valid value**. If the primary service completes empty before the replica emits data, `firstWithSignal` can complete empty immediately. If the primary service emits an error first, that error can end the race even if the replica was about to return data.

An example illustrating the empty case clearly:

~~~java
Mono<String> result = Mono.firstWithSignal(
    Mono.<String>empty(),
    Mono.just("value from replica")
);
~~~

The empty source emits `onComplete` immediately, so the race can finish without emitting the string from the replica. If the business requirement is to pick the **first value**, use a value-oriented policy instead of treating every terminal signal as a winning outcome.

## Choosing the First Value with Mono.firstWithValue

When you have multiple `Mono`s and only an actual value counts as success, `Mono.firstWithValue(...)` fits better than `firstWithSignal`. It chooses the source that emits `onNext` first; a source completing empty or emitting an error does not immediately win while other sources may still return data.

~~~java
Mono<Profile> fastestAvailableProfile = Mono.firstWithValue(
    primaryProfileService.fetch(userId),
    replicaProfileService.fetch(userId),
    cacheProfileService.fetch(userId)
);
~~~

If no source emits a value, the final outcome will be an error rather than a fabricated value. Therefore, the calling layer still needs to define how to handle the case where all sources are empty or fail.

You can keep the difference in mind:

| Operator | Winning Condition | When Appropriate |
|---|---|---|
| `Mono.firstWithSignal(...)` | First signal: value, empty completion, or error | Need to react immediately to any termination of a source |
| `Mono.firstWithValue(...)` | First `onNext` value | Need the first successful value across multiple sources |

Do not use `firstWithValue` merely to mask errors. If all sources fail, the application must record and handle the failure according to its own policy. When sources can validly return empty, clarify whether empty is a valid business outcome or should be converted into another state.

## Racing a Data Source Against a Timer with timeout

A request often has a wait-time limit. If the source does not emit a signal within the specified duration, the application must terminate the request or switch to a fallback source.

With `Mono`, you can use `timeout(Duration)`:

~~~java
Mono<Profile> profile = profileService.fetch(userId)
    .timeout(Duration.ofSeconds(2));
~~~

If the source emits neither a value nor a completion signal before the deadline, `timeout` emits `TimeoutException`. If the source completes empty before the deadline, the result remains an empty completion; `timeout` does not turn a normal empty result into an error.

A fallback Publisher can be supplied when time runs out:

~~~java
Mono<Profile> profile = profileService.fetch(userId)
    .timeout(
        Duration.ofSeconds(2),
        Mono.defer(() -> cacheProfileService.fetch(userId))
    );
~~~

When the deadline expires without the primary source emitting a signal, Reactor cancels the primary source subscription and subscribes to the fallback Publisher. `Mono.defer` postpones invoking the fallback factory until the fallback branch is actually subscribed to. This helps when constructing the fallback has side effects or must read state at the exact moment of switching.

`timeout` directly expresses the requirement "this source must respond within the deadline". Compared to manually composing `Mono.delay` with a racing operator, `timeout` states the intent clearly and handles cancelling the overdue source.

## Manually Pairing a Timer with a Data Source

Sometimes a timer represents more than just a timeout error. It can represent a business branch: when time expires, return a default status, emit an alert, or switch to a fallback mode.

`Mono.delay(Duration)` creates a `Mono<Long>` that emits a value after a specified duration. You can map the timer signal to a domain result and race it against the data source:

~~~java
Mono<LoadResult> data = repository.load();

Mono<LoadResult> deadline = Mono.delay(Duration.ofSeconds(3))
    .thenReturn(LoadResult.timedOut());

Mono<LoadResult> result = Mono.firstWithSignal(data, deadline);
~~~

In this example, the timer emits `LoadResult.timedOut()` after three seconds. Both the data source and the timer are subscribed to; whichever branch emits a signal first wins, and the other branch is cancelled.

If `data` completes empty or errors before the timer fires, that signal also wins because `firstWithSignal` is used. If you only want valid data to win, use `firstWithValue` with Publishers of compatible result types and clearly define behavior when no source emits a value.

Do not implement a timer with a blocking call such as `Thread.sleep` inside `map` or `fromCallable`. `Mono.delay` represents wait time via a scheduler, allowing the subscription to be cancelled without tying up a thread just to sleep.

## Timeout Between Elements of a Flux

With `Flux`, `timeout(Duration)` is typically used to detect intervals with no elements. The timer applies from subscription time and resets whenever the next element arrives. Thus, this is an **idle timeout**: the pipeline errors if upstream stays silent too long between two elements.

~~~java
Flux<Event> events = eventSource.events()
    .timeout(Duration.ofSeconds(5));
~~~

If the source emits events two seconds apart, the stream continues normally. If any gap between two events exceeds five seconds, `timeout` emits `TimeoutException` and cancels upstream.

A fallback Publisher can replace the stream when events fail to arrive on time:

~~~java
Flux<Event> events = eventSource.events()
    .timeout(
        Duration.ofSeconds(5),
        fallbackEventSource.events()
    );
~~~

Distinguish idle timeout from an overall deadline:

- Idle timeout bounds wait time between elements; each new element starts the next wait window.
- Overall deadline bounds the total duration of an operation, even if it continues emitting elements steadily.

If total duration must be bounded, model the deadline separately. Do not assume `Flux.timeout(Duration)` automatically limits the total lifetime of an actively emitting stream. When you only need to stop emitting after a duration and complete normally, consider `take(Duration)`; when exceeding the deadline must be an error, use a timer/deadline Publisher and an appropriate termination rule.

## Cancellation When One Branch Wins

In a race, once one branch wins, the remaining branches are no longer needed. Reactor sends a `cancel` signal to the subscriptions of the losing Publishers. For sources that support cancellation, this can:

- Abort an in-flight HTTP request and release the connection.
- Stop a scheduled timer.
- Cancel a query or read operation that supports cancellation.
- Close resources tied to the subscription.

Cancellation is a cooperative signal. It asks the Publisher to stop sending further signals and release resources if possible. It does not guarantee that an already-running blocking API halts instantaneously, nor does it roll back side effects already sent to an external system.

For example, a request to a payment service may have already been processed before cancellation arrives. Cancelling the subscription only stops waiting for or consuming the result on the reactive side; it does not prove the transaction did not occur. Critical operations need idempotency, transaction IDs, and independent reconciliation mechanisms.

Diagram illustrating a race where a data branch wins before the deadline:

~~~mermaid
sequenceDiagram
    participant C as Subscriber
    participant R as Data Source
    participant T as Timer
    C->>R: subscribe
    C->>T: subscribe
    R-->>C: onNext(value)
    C--xT: cancel
    Note over C,T: Timer is no longer needed
~~~

If the timer wins first, the behavior reverses: the data source is cancelled and the pipeline emits a timeout error or the configured fallback result.

## Intentional Error Handling and Fallbacks

Timeouts, primary-source errors, and empty results are three distinct states. Fallbacks can be expressed per state:

~~~java
Mono<Profile> profile = primaryProfileService.fetch(userId)
    .timeout(
        Duration.ofSeconds(2),
        Mono.defer(() -> replicaProfileService.fetch(userId))
    )
    .switchIfEmpty(
        Mono.defer(() -> cacheProfileService.fetch(userId))
    )
    .onErrorResume(ServiceUnavailableException.class,
        error -> staleProfileCache.fetch(userId));
~~~

The pipeline above expresses three decisions:

1. If the primary source does not emit a signal within two seconds, switch to the backup replica.
2. If the resulting Publisher completes empty, read from cache.
3. If an error indicates service unavailability, use the stale cache according to defined policy.

Operator order matters. `timeout` handles only exceeding the time limit; `switchIfEmpty` handles empty completion; `onErrorResume` handles errors. In real applications, avoid creating fallback loops or hiding data errors. Log or emit metrics for which branch was used and preserve root-cause information for diagnostics.

## Testing Time Without Real Waiting

`StepVerifier.withVirtualTime` allows testing timer-based pipelines without waiting in real time. Publishers must be constructed inside the `withVirtualTime` supplier so the virtual scheduler is installed before pipeline assembly.

Testing an unresponsive `Mono` source:

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never().timeout(Duration.ofSeconds(3)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectError(TimeoutException.class)
    .verify();
~~~

Testing fallback after timeout:

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never().timeout(
            Duration.ofSeconds(2),
            Mono.just("cache")
        ))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(2))
    .expectNext("cache")
    .verifyComplete();
~~~

Testing a data source winning and the timer being cancelled:

~~~java
AtomicBoolean timerCancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() -> {
        Mono<String> data = Mono.delay(Duration.ofSeconds(1))
            .thenReturn("data");
        Mono<String> timer = Mono.delay(Duration.ofSeconds(5))
            .doOnCancel(() -> timerCancelled.set(true))
            .thenReturn("deadline");
        return Mono.firstWithSignal(data, timer);
    })
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(1))
    .expectNext("data")
    .verifyComplete();

assertTrue(timerCancelled.get());
~~~

In the last example, the data source emits after one second, ahead of the five-second timer. The losing timer receives cancellation; the test verifies that behavior via `doOnCancel`. This verifies that background resources and tasks are stopped once a result is available.

When testing `Flux.timeout`, test both steady emission and silence exceeding the threshold. With virtual time, you can use `thenAwait` to advance the test clock without sleeping in tests. If the pipeline uses a custom scheduler, make sure that scheduler is also compatible with virtual time or inject the scheduler so tests can control it.

## Common Mistakes When Coordinating Timers and Data Sources

| Practice | Problem | Fix |
|---|---|---|
| Using `firstWithSignal` when only a value counts as success | Empty `onComplete` or `onError` can win before a value arrives | Use `firstWithValue` or normalize results by business rules |
| Using `Thread.sleep` to implement a timeout | Occupies a thread and cannot cancel the timer reactively | Use `Mono.delay` or `timeout` |
| Treating `Flux.timeout(Duration)` as an overall deadline | A steadily emitting stream can run longer than that duration | Distinguish idle timeout from overall deadline |
| Assuming cancellation rolls back side effects | External systems may have already executed the operation | Use idempotency and reconciliation |
| Creating a fallback with side effects at pipeline assembly | Work may run even when the fallback branch is not chosen | Use `Mono.defer` or `Flux.defer` |
| Testing only the winning result without checking losing branches | Background timers or requests may still hold resources | Use `doOnCancel` and assert cancellation |

## Guidelines for Designing Races

Before combining data sources with timers or backup sources, determine:

1. Is the winning condition the first signal or the first value?
2. Is empty completion a valid outcome or should the race keep waiting for other sources?
3. Should an error from one source terminate the entire race?
4. On timeout, should the application emit an error, return a default value, or subscribe to a backup source?
5. Do losing branches support cancellation and resource cleanup?
6. Is the timeout limiting the first response, idle gaps between elements, or an overall deadline?
7. Do tests verify output signals, timing, and cancellation?

Racing operators and timers help pipelines respond to the fastest data source, bound wait times, and stop work that is no longer needed. By properly distinguishing first signal from first value, idle timeout from overall deadline, and cancellation from rollback, you can build reactive streams that are more predictable and safer.
