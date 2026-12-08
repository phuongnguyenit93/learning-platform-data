# Interval Sources and Timers

In the `REACTIVE_PROGRAMMING` module, we learn how to organize asynchronous event streams following the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. A reactive source can emit data on a time cadence rather than waiting for an external source to send each element. Reactor provides `Flux.interval` to generate a periodic sequence of ticks and `Mono.delay` to emit a single signal after a waiting period.

Timer sources are useful for polling, state refresh cadences, heartbeats, delaying a processing step, and testing time-dependent behavior. When using them, it is important to understand when the first tick is emitted, which scheduler executes it, how cancellation stops the timer, and what happens if downstream processes slower than the emission cadence.

## 1. `Flux.interval`: Emitting Periodic Ticks

`Flux.interval(Duration period)` creates a Publisher that emits `Long` values periodically. The first value is `0L`, followed by `1L`, `2L`, and so on. With the overload taking only `period`, the first tick is scheduled after an interval equal to that period.

```java
Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));

ticks.take(5).subscribe(tick ->
    log.info("Heartbeat {}", tick)
);
```

This snippet emits five ticks with indices from `0` to `4`, after which `take(5)` completes the stream and cancels the upstream subscription. Creating the `ticks` variable only assembles the Publisher; the timer starts per subscription.

An initial wait time and a recurring period can be specified separately:

```java
Flux<Long> ticks = Flux.interval(
    Duration.ofSeconds(3),  // wait 3 seconds before the first tick
    Duration.ofSeconds(10)  // then emit every 10 seconds
);
```

This overload is useful when you want to delay the first execution while maintaining a different recurring cadence. If you need the first tick scheduled immediately, you can use an initial delay of `Duration.ZERO`; execution still follows the scheduler and does not mean the callback runs synchronously inside the assembly statement.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant I as Flux.interval
    S->>I: subscribe
    Note over I: Wait initialDelay
    I-->>S: onNext(0)
    Note over I: Wait period
    I-->>S: onNext(1)
    Note over I: Wait period
    I-->>S: onNext(2)
    S->>I: cancel
    Note over I: Cancel scheduled task
```

## 2. `Mono.delay`: One-Shot Timer

`Mono.delay(Duration delay)` creates a `Mono` that emits a single `0L` value after the wait duration and then sends `onComplete`.

```java
Mono<Long> timer = Mono.delay(Duration.ofSeconds(5));

timer.subscribe(ignored -> log.info("Wait duration elapsed"));
```

`Mono.delay` is suitable for a single delay or as a trigger signal for a subsequent processing step. For example, you can wait a short interval before executing the next operation:

```java
Mono<Config> config = Mono.delay(Duration.ofMillis(500))
    .then(configRepository.load());
```

In this example, `then` subscribes to the `configRepository.load()` Publisher after the timer `Mono` completes. If `load()` returns a `Mono<Config>`, its result is emitted downstream. Keep in mind that the `configRepository.load()` expression is invoked when the pipeline is assembled; if invoking that method itself has a side effect that should be delayed, wrap it with `Mono.defer`:

```java
Mono<Config> config = Mono.delay(Duration.ofMillis(500))
    .then(Mono.defer(configRepository::load));
```

`Mono.delay` does not pass the elapsed time value; it emits a `0L` signal to indicate that the timer has finished. If actual elapsed time is needed, measure using `Instant` or `System.nanoTime()` at appropriate points rather than interpreting tick indices as a precise clock.

## 3. Distinguishing Periodic Sources and Delay Operators

Reactor has multiple time-related APIs, but they represent different behaviors:

| API | Meaning | When to Use |
|---|---|---|
| `Flux.interval(period)` | Generates new ticks periodically | Heartbeats, polling, periodic cadences |
| `Mono.delay(duration)` | Emits one signal after a delay | One-shot timer, delaying a next step |
| `delayElements(duration)` | Delays emitting each element of an existing source | Slowing down the emission pace of existing data |
| `delaySubscription(duration)` | Delays when the upstream source is subscribed to | Starting upstream work only after a waiting period |
| `timeout(duration)` | Emits an error if the source fails to emit the required signal within the limit | Setting a wait-time limit |

For example, `delayElements` does not create independent ticks. It delays each existing element:

```java
Flux<String> messages = Flux.just("A", "B", "C")
    .delayElements(Duration.ofSeconds(1));
```

By contrast, `Flux.interval` creates ticks based on the scheduler's clock even without any input elements. `delaySubscription` delays starting the source:

```java
Mono<Data> data = remoteClient.fetch()
    .delaySubscription(Duration.ofSeconds(2));
```

In the snippet above, the `remoteClient.fetch()` call still executes when the expression is assembled. If you need to delay calling the Publisher-creating method as well, use:

```java
Mono<Data> data = Mono.defer(remoteClient::fetch)
    .delaySubscription(Duration.ofSeconds(2));
```

## 4. Timer Scheduler

`Flux.interval` and `Mono.delay` use Reactor's default timer scheduler (`Schedulers.parallel()` by default). You can pass a dedicated scheduler when you need control over the execution environment:

```java
Scheduler timerScheduler = Schedulers.newSingle("heartbeat-timer");

Flux<Long> ticks = Flux.interval(
    Duration.ofSeconds(1),
    timerScheduler
);
```

An application-created scheduler must have its lifecycle managed and be disposed when no longer used:

```java
timerScheduler.dispose();
```

In long-running applications, manage schedulers at the component or application-configuration level, avoiding creating a new scheduler per request and forgetting to release it.

A timer scheduler provides a target time for ticks, not a hard real-time guarantee. When threads are busy, the machine is under heavy load, or callbacks block threads, execution may lag behind the configured period. Do not use `interval` as a precision clock for strict deadlines or device control requiring hard real-time accuracy.

The scheduler passed to `interval` determines where the timer task emits ticks. If downstream callbacks perform blocking work, do not let them occupy the timer thread. You can shift downstream processing to an appropriate scheduler using `publishOn`:

```java
Flux.interval(Duration.ofSeconds(1))
    .publishOn(Schedulers.boundedElastic())
    .concatMap(tick -> blockingService.refreshStatus(tick))
    .subscribe();
```

`publishOn` moves subsequent signals onto the chosen scheduler. `concatMap` processes each Publisher returned from `refreshStatus` sequentially, avoiding concurrent refresh executions. If one refresh takes longer than the emission period, ticks may accumulate in internal queues or cause the periodic source to exceed demand; rate control and overflow policies must be accounted for. `boundedElastic` is suitable for bounded blocking tasks, whereas CPU-bound tasks should use a scheduler suited to their processing profile.

## 5. Backpressure with Timer Sources

`Flux.interval` generates ticks in real time. It cannot postpone a tick that has arrived just because downstream is busy. If a tick arrives when the subscription lacks sufficient demand to receive it, the interval source may terminate with an overflow error. This differs from a source that can wait for demand before producing an element.

Suppose a timer emits every 100 ms while downstream takes 500 ms to process one tick. Over time, emission rate will outpace consumption rate. You must choose a policy suited to what each tick means:

**Drop ticks when downstream is busy:**

```java
Flux.interval(Duration.ofMillis(100))
    .onBackpressureDrop(tick ->
        log.debug("Dropping tick {} because downstream is not ready", tick)
    )
    .concatMap(this::processTick)
    .subscribe();
```

**Keep only the latest pending tick:**

```java
Flux.interval(Duration.ofMillis(100))
    .onBackpressureLatest()
    .concatMap(this::processTick)
    .subscribe();
```

For heartbeats or state refreshes, dropping intermediate ticks may be acceptable because the goal is to perform one up-to-date refresh. For periodic jobs where every single tick must execute, drop/latest policies can lose business executions; in those cases, use a scheduling mechanism with durable queueing or dedicated orchestration.

A bounded buffer can be used to absorb short bursts:

```java
Flux.interval(Duration.ofMillis(100))
    .onBackpressureBuffer(32)
    .concatMap(this::processTick)
    .subscribe();
```

When the 32-element limit is exceeded, this overload's default policy is to terminate with an overflow error. A buffer only absorbs rate differences temporarily; it does not slow down the timer's emission rate. Measure dropped tick counts, overflow errors, and processing durations to choose an appropriate period.

## 6. Cancellation and Timer Lifecycle

Each subscription to `Flux.interval` or `Mono.delay` has its own scheduled timer task. When downstream cancels the subscription, Reactor cancels the corresponding timer task to stop emitting signals for that subscription.

For example, `take(3)` automatically cancels the source after receiving three ticks:

```java
Flux<Long> firstThreeTicks = Flux.interval(Duration.ofSeconds(1))
    .take(3);
```

If an application holds the `Disposable` returned by `subscribe()`, it can cancel manually:

```java
Disposable subscription = Flux.interval(Duration.ofSeconds(1))
    .subscribe(this::handleTick);

// When the component no longer needs the heartbeat:
subscription.dispose();
```

Cancelling a subscription stops the timer belonging to that subscription. It does not dispose an application-shared scheduler. A shared scheduler should only be disposed when its owning component reaches the end of its lifecycle and no subscriptions remain using it.

## 7. Testing Time with Virtual Time

Testing timer sources with `Thread.sleep` makes tests slow and prone to flakiness under machine load. Reactor Test provides `StepVerifier.withVirtualTime` to advance a simulated clock without waiting in real time.

```java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
```

`withVirtualTime` sets up the virtual scheduler before the supplier creates the Publisher. Therefore, construct the timer source inside the supplier rather than creating it outside and passing it in. `thenAwait` advances the simulated clock by three seconds; the test receives three ticks and verifies that the source completes.

Testing a one-shot timer:

```java
StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofSeconds(5))
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectNext(0L)
    .verifyComplete();
```

You can also verify that the timer has not emitted before the deadline:

```java
StepVerifier.withVirtualTime(
        () -> Mono.delay(Duration.ofSeconds(5))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(4))
    .expectNoEvent(Duration.ofMillis(500))
    .thenAwait(Duration.ofMillis(500))
    .expectNext(0L)
    .verifyComplete();
```

Virtual time only controls schedulers compatible with the simulation mechanism. If code creates its own custom scheduler that is not replaced by virtual time, or calls system clock APIs directly, that part may still run in real time. Design timer components so a scheduler can be passed in when testing is needed.

## 8. Practical Example: Bounded Polling

A service may need to check the status of a job until it finishes or times out. Use `Flux.interval` to establish the polling cadence, `take` to cap the number of attempts, and `takeUntil` to stop when the completion condition is met:

```java
Mono<JobStatus> pollUntilFinished(String jobId) {
    return Flux.interval(
            Duration.ZERO,
            Duration.ofSeconds(2)
        )
        .onBackpressureDrop()
        .concatMap(tick -> jobClient.getStatus(jobId), 1)
        .takeUntil(JobStatus::isFinished)
        .last();
}
```

`Duration.ZERO` requests that the first check be scheduled immediately, with subsequent checks spaced two seconds apart. `onBackpressureDrop` drops ticks arriving while the previous check has not completed; `concatMap` with prefetch 1 keeps client calls sequential. `takeUntil` retains the first status matching the condition and cancels the interval source. `last()` converts the resulting `Flux` into a `Mono` containing the final status. This tick-dropping policy is appropriate when catching up on every missed polling interval is unnecessary.

This example assumes `getStatus` always emits a `JobStatus` and can complete. In a real system, add an overall timeout or maximum retry/attempt count to prevent infinite polling:

```java
Mono<JobStatus> pollUntilFinished(String jobId) {
    return Flux.interval(Duration.ZERO, Duration.ofSeconds(2))
        .onBackpressureDrop()
        .concatMap(tick -> jobClient.getStatus(jobId), 1)
        .takeUntil(JobStatus::isFinished)
        .last()
        .timeout(Duration.ofMinutes(2));
}
```

`timeout` here caps the total wait time of the resulting `Mono`. If no final status arrives within the limit, downstream receives a timeout error signal. If per-request time limits are needed for individual status requests, place a timeout inside the Publisher created for each polling attempt.

## 9. Common Mistakes When Working with Timers

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `interval` emits the first tick immediately | By default the first emission arrives after one period | Use the overload with an explicit `initialDelay` |
| Using `interval` for blocking work | Timer thread gets occupied; ticks may lag or overflow | Shift downstream processing to an appropriate scheduler |
| Assuming timers wait for demand | Ticks arriving without demand can cause overflow | Choose drop/latest/bounded buffer or adjust design |
| Using an unbounded buffer to retain all ticks | Queue size and latency can grow continuously | Set a bound and an overflow policy |
| Creating a custom scheduler without disposing it | Thread resources remain held after component shutdown | Manage the scheduler alongside component lifecycle |
| Testing with `Thread.sleep` | Slow and flaky tests | Use `StepVerifier.withVirtualTime` |
| Polling without a stopping condition | Subscriptions and timers can run indefinitely | Use a termination condition, `take`, or `timeout` |

## 10. Selection Process

When adding time behavior to a pipeline, determine:

1. **Do you need a one-time wait or a periodic cadence?** Use `Mono.delay` for a one-shot timer and `Flux.interval` for a stream of ticks.
2. **When should the first tick appear?** Choose an overload with `initialDelay` to state the initial wait time explicitly.
3. **Is downstream work blocking?** Choose the timer scheduler and move blocking work to an appropriate scheduler.
4. **What happens if downstream is slow?** Choose a drop, latest, or bounded-buffer policy matching what a tick represents.
5. **When must it stop?** Use `take`, a termination condition, `timeout`, or cancellation from the subscription owner.
6. **Can it be tested without waiting on a real clock?** Use `StepVerifier.withVirtualTime` and construct the Publisher inside the supplier.

`Flux.interval` and `Mono.delay` bring time into the Publisher–Subscriber model through signals that compose with Reactor operators. By specifying scheduler, backpressure, cancellation, and deadlines clearly, timers become a controllable and testable part of a reactive pipeline.
