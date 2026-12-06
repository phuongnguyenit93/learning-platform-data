# Using Virtual Time for Timeouts, Retries, and Periodic Sources

Reactor pipelines often depend on time: requests have timeouts, retries use backoff, heartbeats emit periodically, or a `Flux.interval` source generates events on a schedule. If you test these pipelines with a real clock, tests can wait for seconds or minutes, becoming slow and unstable when the machine is under load.

Reactor Test provides **virtual time** to advance the test clock on demand. Instead of waiting for real wall-clock time to elapse, the test drives a virtual scheduler to execute due tasks. `StepVerifier.withVirtualTime(...)` combined with `VirtualTimeScheduler` makes testing timeouts, retries, and periodic sources fast, deterministic, and free of `Thread.sleep`.

Virtual time controls only tasks scheduled on the schedulers it manages. It does not make TCP, WebSocket, the Netty event loop, databases, or arbitrary threads run faster. Therefore, you must distinguish testing Reactor time-based logic from integration testing a real RSocket transport.

## 1. Why Is Virtual Time Needed?

Suppose a service emits a result only after 30 seconds:

```java
Mono<String> response = Mono.delay(Duration.ofSeconds(30))
    .thenReturn("ready");
```

A test using real time must wait a full 30 seconds for a single passing case. If you test a 10-second timeout, retry backoff of 1 + 2 + 4 seconds, and heartbeats every second for 2 minutes, total test duration grows rapidly.

Virtual time lets the test jump directly to the point under inspection:

```text
Real time:
0s ------------------------------ 30s
       test must wait 30 seconds

Virtual time:
0s -- advanceTimeBy(30s) --> 30s
       scheduler executes due tasks
```

Key benefits:

- Test timeouts and backoff without long waits.
- Verify the exact timing of retries or periodic emissions.
- Reduce flakiness caused by scheduling and machine load.
- Verify cancellation and completion after a deterministic number of cycles.
- Keep time-based tests deterministic, readable, and maintainable.

## 2. Key Components to Know

| Component | Role |
|---|---|
| `reactor-test` | Provides Reactor testing utilities such as `StepVerifier` and `VirtualTimeScheduler`. |
| `StepVerifier` | Subscribes to a publisher, issues demand, and verifies signals against a script. |
| `StepVerifier.withVirtualTime(...)` | Sets up a test environment with a virtual scheduler before the publisher is assembled. |
| `VirtualTimeScheduler` | Scheduler whose clock is controlled by the test. |
| `thenAwait(Duration)` | Advances virtual time and runs tasks due within that interval. |
| `expectNoEvent(Duration)` | Advances time and fails if any signal occurs during that interval. |
| `advanceTimeBy(...)` | Directly advances `VirtualTimeScheduler` by a duration. |
| `advanceTimeTo(...)` | Advances the scheduler to a specific virtual timestamp. |

Add the `reactor-test` dependency in test scope. With Spring Boot dependency management, let the BOM keep Reactor aligned with Reactor Core:

```kotlin
dependencies {
    testImplementation("io.projectreactor:reactor-test")
}
```

With Maven:

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

## 3. Crucial Principle: Create the Publisher Inside the Supplier

`StepVerifier.withVirtualTime` takes a `Supplier` that creates the publisher. The publisher must be constructed **after the virtual scheduler has been installed** so timed operators pick up the virtual scheduler.

Correct:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofHours(1)))
    .expectSubscription()
    .thenAwait(Duration.ofHours(1))
    .expectNext(0L)
    .verifyComplete();
```

Do not assemble a timed publisher beforehand and pass the already-created instance:

```java
Mono<Long> delayed = Mono.delay(Duration.ofHours(1));

// Unsuitable for virtual time: the scheduler may have been captured
// before StepVerifier installed the virtual scheduler.
StepVerifier.withVirtualTime(() -> delayed)
    .thenAwait(Duration.ofHours(1))
    .expectNext(0L)
    .verifyComplete();
```

This rule is especially critical for `Mono.delay`, `Flux.interval`, `delayElements`, `delaySubscription`, `timeout`, and retry backoff. Assemble the entire pipeline inside the supplier, including operators using default schedulers.

`Mono.defer(...)` is also useful because it defers creating the inner publisher until subscription time:

```java
Mono<String> lazyOperation = Mono.defer(() ->
    Mono.delay(Duration.ofSeconds(5))
        .thenReturn("done"));
```

However, `defer` does not replace the requirement to construct the pipeline inside `withVirtualTime`'s supplier. Keep both when you need control over both assembly time and execution time.

## 4. Testing a Delayed Publisher

Example where a source emits only after 10 seconds:

```java
@Test
void emitsAfterTenVirtualSeconds() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofSeconds(10)))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(10))
        .expectNext(0L)
        .verifyComplete();
}
```

`thenAwait` advances the virtual clock by 10 seconds. The scheduler runs tasks whose deadlines fall within that window, so `Mono.delay` emits its value without waiting 10 real seconds.

To verify no value is emitted before the deadline:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(10)))
    .expectSubscription()
    .expectNoEvent(Duration.ofSeconds(9))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .verifyComplete();
```

`expectNoEvent` also counts subscription as an event. Therefore, call `expectSubscription()` before calling `expectNoEvent(...)`; otherwise the test can fail immediately upon subscribing.

## 5. How Do `thenAwait` and `expectNoEvent` Differ?

Both steps advance virtual time, but they assert different things:

| Step | Behavior | When to Use |
|---|---|---|
| `thenAwait(duration)` | Advances the virtual clock and runs due tasks; does not assert publisher silence. | When moving to a timestamp before checking the next signal. |
| `expectNoEvent(duration)` | Advances the virtual clock and fails if any signal occurs in that interval. | When proving timeout/retry/tick has not fired yet. |
| `then(...)` | Runs a synchronous assertion or side effect at the current step. | Checking attempt counters, mock invocations, or test state. |

Example proving timeout has not occurred at 2 seconds, then occurs at 3 seconds:

```java
StepVerifier.withVirtualTime(() ->
        Mono.never().timeout(Duration.ofSeconds(3)))
    .expectSubscription()
    .expectNoEvent(Duration.ofSeconds(2))
    .thenAwait(Duration.ofSeconds(1))
    .expectError(TimeoutException.class)
    .verify();
```

Here `expectNoEvent` proves the first two seconds have no signals; `thenAwait` moves the clock to the deadline. After the deadline, `timeout` emits an error.

## 6. Testing `timeout`

`timeout` emits `TimeoutException` if upstream fails to emit the required signal within the allowed duration. With `Mono`, that typically means no `onNext`/terminal signal arrives before the deadline.

```java
@Test
void timesOutWhenResponseIsTooSlow() {
    StepVerifier.withVirtualTime(() ->
            Mono.delay(Duration.ofSeconds(8))
                .map(ignored -> "response")
                .timeout(Duration.ofSeconds(3)))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectError(TimeoutException.class)
        .verify();
}
```

The source would respond after 8 seconds, but the timeout is set to 3 seconds. When the deadline hits, `timeout` cancels upstream and emits an error. The test verifies both the timing and error type without real waiting.

### Timeout with Fallback

If the API uses a fallback publisher, test the replacement value:

```java
@Test
void returnsFallbackWhenResponseTimesOut() {
    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .timeout(
                    Duration.ofSeconds(2),
                    Mono.just("cached")))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectNext("cached")
        .verifyComplete();
}
```

The fallback is subscribed to only when the timeout triggers. If the fallback also depends on time, it must use a virtualized or injected scheduler.

### Testing Timeout and Cancellation

`timeout` typically cancels upstream when the deadline expires. You can verify cancellation via `doFinally` or `doOnCancel`:

```java
@Test
void cancelsTheSlowUpstreamAfterTimeout() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() ->
            Mono.<String>never()
                .doOnCancel(() -> cancelled.set(true))
                .timeout(Duration.ofSeconds(4)))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(4))
        .expectError(TimeoutException.class)
        .verify();

    assertThat(cancelled).isTrue();
}
```

This test verifies that timeout not only emits an error but also cancels the waiting source. For publishers wrapping an external non-Reactor API, cancellation only takes effect if the adapter actually propagates cancellation down to the underlying resource.

## 7. Explicit Scheduler for Timeout

Overloads accepting a scheduler let an application control which scheduler tracks deadlines:

```java
Mono<Reply> withTimeout(
        Mono<Reply> response,
        Duration timeout,
        Scheduler timerScheduler) {

    return response.timeout(timeout, timerScheduler);
}
```

In production, `timerScheduler` can be an application-appropriate scheduler. In tests, pass a `VirtualTimeScheduler`:

```java
@Test
void usesInjectedVirtualSchedulerForTimeout() {
    VirtualTimeScheduler clock = VirtualTimeScheduler.create();
    try {
        Mono<String> result = withTimeout(
            Mono.never(),
            Duration.ofSeconds(5),
            clock);

        StepVerifier.withVirtualTime(
                () -> result,
                () -> clock)
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(5))
            .expectError(TimeoutException.class)
            .verify();
    } finally {
        clock.dispose();
    }
}
```

In this example the `result` publisher is constructed beforehand, yet `timeout` uses the explicitly injected `clock` scheduler; the `StepVerifier` supplier returns both that publisher and that same scheduler. For operators using default schedulers, you still must assemble the pipeline inside the supplier as in previous examples.

## 8. Testing Retry Backoff

`Retry.backoff(maxRetries, minBackoff)` waits an increasing delay between resubscriptions. With `minBackoff = 1s`, the base delays are 1 second, 2 seconds, 4 seconds, and so on up to the configured cap. Default jitter randomizes wait intervals; in exact-timing tests, set `.jitter(0)`.

Example of an operation failing twice before succeeding:

```java
@Test
void retriesWithExponentialBackoff() {
    AtomicInteger attempts = new AtomicInteger();
    VirtualTimeScheduler clock = VirtualTimeScheduler.create();

    try {
        StepVerifier.withVirtualTime(
                () -> Mono.defer(() -> {
                    int attempt = attempts.incrementAndGet();
                    if (attempt < 3) {
                        return Mono.error(
                            new IOException("temporary failure"));
                    }
                    return Mono.just("ok");
                }).retryWhen(
                    Retry.backoff(2, Duration.ofSeconds(1))
                        .jitter(0)
                        .onRetryExhaustedThrow((spec, signal) ->
                            signal.failure())
                        .scheduler(clock)),
                () -> clock)
            .expectSubscription()
            .then(() -> assertThat(attempts).hasValue(1))
            .thenAwait(Duration.ofSeconds(1))
            .then(() -> assertThat(attempts).hasValue(2))
            .thenAwait(Duration.ofSeconds(2))
            .expectNext("ok")
            .verifyComplete();
    } finally {
        clock.dispose();
    }

    assertThat(attempts).hasValue(3);
}
```

Test timeline:

| Virtual Time | Action |
|---:|---|
| 0 seconds | Attempt 1 fails. |
| 1 second | Retry 1, attempt 2 fails. |
| 3 seconds | Retry 2, attempt 3 succeeds. |

`maxRetries = 2` means at most two retries after the initial subscription, for three total attempts. If the publisher fails all three times, the final outcome is an error.

### Testing Retry Exhaustion

```java
@Test
void stopsAfterConfiguredRetries() {
    AtomicInteger attempts = new AtomicInteger();
    VirtualTimeScheduler clock = VirtualTimeScheduler.create();

    try {
        StepVerifier.withVirtualTime(
                () -> Mono.defer(() -> {
                    attempts.incrementAndGet();
                    return Mono.error(new IOException("offline"));
                }).retryWhen(
                    Retry.backoff(2, Duration.ofSeconds(1))
                        .jitter(0)
                        .onRetryExhaustedThrow((spec, signal) ->
                            signal.failure())
                        .scheduler(clock)),
                () -> clock)
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(3))
            .expectError(IOException.class)
            .verify();
    } finally {
        clock.dispose();
    }

    assertThat(attempts).hasValue(3);
}
```

When retries are exhausted, Reactor may emit a retry-exhausted error depending on the operator and error-unwrapping setup; if the application needs to assert on the final exception, verify the exact type and causal chain for your Reactor version.

## 9. Why Use `Mono.defer` When Counting Retries?

Retry works by resubscribing to the publisher. If an operation is created only once before subscription, the test may miscount executions or fail to simulate a fresh request for each attempt.

Correct example:

```java
Mono<Response> operation = Mono.defer(() -> {
    int attempt = attempts.incrementAndGet();
    return clientCall(attempt);
});
```

On every subscription, the lambda inside `defer` runs again. This lets the test observe the attempt count and issue a fresh request per retry.

Do not generate the idempotency key inside `defer` if retries must represent the same business command. Create the key outside, keep the command stable, and recreate only the sending publisher:

```java
TransferCommand command = createCommandWithOneStableKey();

Mono<Receipt> operation = Mono.defer(() -> send(command))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(200)));
```

That way, each attempt can create a new transport request while still carrying the same idempotency key. This matters when an RSocket timeout happens after the server may already have executed the side effect.

## 10. Testing `Flux.interval` and Periodic Sources

`Flux.interval(period)` emits an incrementing sequence periodically. It is commonly used for heartbeats, polling, refreshes, or periodic event sources.

```java
@Test
void emitsThreePeriodicTicks() {
    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofSeconds(1)).take(3))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectNext(0L, 1L, 2L)
        .verifyComplete();
}
```

The first tick of `Flux.interval(period)` arrives after one period. With a one-second period and `take(3)`, values 0, 1, and 2 arrive at seconds 1, 2, and 3; after the third tick, `take(3)` cancels the source and completes.

### Verifying Intervals Between Ticks

```java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(2)).take(2))
    .expectSubscription()
    .expectNoEvent(Duration.ofSeconds(1))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .expectNoEvent(Duration.ofSeconds(1))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(1L)
    .verifyComplete();
```

The test proves no tick occurs during the first second and ticks appear every two virtual seconds.

## 11. Periodic Sources with Injected Schedulers

In application code, avoid hardcoding schedulers if you need to control time in tests. Inject a `Scheduler` into the component:

```java
public final class HeartbeatSource {

    private final Scheduler scheduler;

    public HeartbeatSource(Scheduler scheduler) {
        this.scheduler = scheduler;
    }

    public Flux<Long> ticks(Duration period) {
        return Flux.interval(period, scheduler);
    }
}
```

The test creates a dedicated virtual scheduler:

```java
@Test
void heartbeatUsesInjectedClock() {
    VirtualTimeScheduler clock = VirtualTimeScheduler.create();
    try {
        HeartbeatSource source = new HeartbeatSource(clock);

        StepVerifier.withVirtualTime(
                () -> source.ticks(Duration.ofSeconds(5)),
                () -> clock)
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(15))
            .expectNext(0L, 1L, 2L)
            .thenCancel()
            .verify();
    } finally {
        clock.dispose();
    }
}
```

Injecting the scheduler makes the component testable and avoids coupling to a global scheduler. In Spring, you can provide a `Scheduler` bean for production and substitute `VirtualTimeScheduler` in test configuration.

## 12. `advanceTimeBy` and `advanceTimeTo`

Beyond `StepVerifier`, you can drive `VirtualTimeScheduler` directly. This is useful when verifying internal state or interactions with a component that is awkward to express purely as an expectation chain.

```java
@Test
void advancesSchedulerDirectly() {
    VirtualTimeScheduler clock = VirtualTimeScheduler.create();
    AtomicInteger ticks = new AtomicInteger();

    try {
        Disposable subscription = Flux.interval(
                Duration.ofSeconds(1), clock)
            .subscribe(ignored -> ticks.incrementAndGet());

        clock.advanceTimeBy(Duration.ofSeconds(3));
        assertThat(ticks).hasValue(3);

        clock.advanceTimeTo(Duration.ofSeconds(5));
        assertThat(ticks).hasValue(5);

        subscription.dispose();
    } finally {
        clock.dispose();
    }
}
```

`advanceTimeBy` adds a duration to the current time; `advanceTimeTo` moves to an absolute timestamp on the virtual clock. As time advances, the scheduler runs due tasks according to deadline order and its scheduling rules.

Always dispose subscriptions and schedulers in a `finally` block when created manually by the test. This prevents live tasks or schedulers from affecting other tests.

## 13. Using `withVirtualTime` with a Scheduler Supplier

`withVirtualTime` has an overload taking a scheduler supplier and an initial request. This overload is useful when a component uses an injected scheduler:

```java
VirtualTimeScheduler clock = VirtualTimeScheduler.create();

StepVerifier.withVirtualTime(
        () -> service.periodicUpdates(),
        () -> clock,
        0)
    .expectSubscription()
    .thenRequest(1)
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(firstUpdate)
    .thenCancel()
    .verify();
```

`initialRequest = 0` lets the test control demand explicitly. `thenRequest(1)` asks for one element, which is useful when testing periodic sources together with backpressure. For default sources that do not need demand checks, you can use the simpler overload.

Make sure the publisher and scheduler supplier point to the same scheduler. If the component uses a different scheduler, the virtual clock in `StepVerifier` will not control those tasks.

## 14. Virtual Time and Backpressure

Virtual time does not bypass Reactive Streams demand. A source can reach a deadline yet still emit no `onNext` if downstream has not requested elements. That is proper backpressure behavior.

Example of an interval source with zero initial request:

```java
VirtualTimeScheduler clock = VirtualTimeScheduler.create();

StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofSeconds(1), clock),
        () -> clock,
        0)
    .expectSubscription()
    .thenRequest(1)
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .thenRequest(1)
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(1L)
    .thenCancel()
    .verify();
```

The example grants demand before each tick so the source does not emit while the subscriber is unready. With `Flux.interval`, if a tick fires while downstream has no demand, the operator can signal `OverflowException` instead of buffering unbounded ticks. When testing backpressure, explicitly specify expectations for demand, buffering, dropping, or overflow.

## 15. Combining Timeout and Retry

In applications, each attempt can have its own timeout, followed by retry with backoff. The placement of `timeout` affects semantics:

```java
Mono<Response> perAttemptTimeout = callRemote()
    .timeout(Duration.ofSeconds(2))
    .retryWhen(Retry.backoff(2, Duration.ofSeconds(1)).jitter(0));
```

Here each resubscription has a two-second timeout. Conversely:

```java
Mono<Response> overallDeadline = callRemote()
    .retryWhen(Retry.backoff(2, Duration.ofSeconds(1)).jitter(0))
    .timeout(Duration.ofSeconds(5));
```

Here the timeout wraps the entire retry chain, establishing a total deadline for the whole operation. The two arrangements are not equivalent.

You can test each case using virtual time:

```java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(2))
            .retryWhen(Retry.max(2)
                .onRetryExhaustedThrow((spec, signal) ->
                    signal.failure())))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(6))
    .expectError(TimeoutException.class)
    .verify();
```

With retry backoff, calculate total wait time and per-attempt timeouts before choosing the `thenAwait` duration. Never guess deadlines; write out the timeline so the test is easy to verify.

## 16. Applying This to RSocket Request-Response

An RSocket requester can apply timeouts at the application layer:

```java
Mono<OrderReply> findOrder(
        RSocketRequester requester,
        OrderQuery query,
        Scheduler timerScheduler) {

    return requester.route("orders.find")
        .data(query)
        .retrieveMono(OrderReply.class)
        .timeout(Duration.ofSeconds(2), timerScheduler);
}
```

In unit tests, you can replace the remote call with a simulated publisher such as `Mono.never()` or `Mono.delay(...)`, then pass a `VirtualTimeScheduler`. This tests the application-layer timeout policy without opening a socket.

```java
@Test
void requestWrapperAppliesDeadline() {
    VirtualTimeScheduler clock = VirtualTimeScheduler.create();
    try {
        Mono<String> response = Mono.<String>never()
            .timeout(Duration.ofSeconds(2), clock);

        StepVerifier.withVirtualTime(
                () -> response,
                () -> clock)
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(2))
            .expectError(TimeoutException.class)
            .verify();
    } finally {
        clock.dispose();
    }
}
```

When testing `RSocketRequester` directly over TCP/WebSocket, internal client/runtime timers may belong to a separate scheduler or event loop. `VirtualTimeScheduler` does not automatically control all of those internal timers. Check the specific API/version and use integration tests with bounded real timeouts for transport behavior.

## 17. Testing RSocket Business Heartbeats and Periodic Sources

An application may emit business heartbeats over an RSocket route:

```java
Flux<Heartbeat> heartbeatStream(Scheduler scheduler) {
    return Flux.interval(Duration.ofSeconds(10), scheduler)
        .map(sequence -> new Heartbeat(sequence, Instant.now()));
}
```

If you also need to test timestamps, do not call `Instant.now()` directly because it reads the real clock, not the virtual clock. Inject a separate `Clock`:

```java
Flux<Heartbeat> heartbeatStream(
        Scheduler scheduler, Clock clock) {
    return Flux.interval(Duration.ofSeconds(10), scheduler)
        .map(sequence -> new Heartbeat(sequence, clock.instant()));
}
```

Tests can use `Clock.fixed(...)` to verify fixed timestamps, or a test clock that advances alongside the virtual scheduler when business logic inspects elapsed timestamps. A virtual scheduler controls task execution; it does not alter `System.currentTimeMillis()` or `Instant.now()`.

In addition, protocol-level RSocket `KEEPALIVE` is managed by the runtime. Testing a `Flux.interval` business heartbeat does not prove actual `KEEPALIVE` frames are sent on schedule. Write separate runtime/transport tests when you need to verify protocol keepalives.

## 18. Schedulers That Are Not Virtualized Automatically

`withVirtualTime` can replace Reactor's default schedulers for timed operators when the publisher is assembled at the right moment. However, not every asynchronous operation in an application runs on those schedulers.

Cases to watch out for:

- `Schedulers.newSingle(...)`, `newParallel(...)`, or `newBoundedElastic(...)` created before virtual time starts.
- Schedulers backed by a custom `ExecutorService` or thread pool.
- Netty event loops and internal transport timers.
- Direct calls to `ScheduledExecutorService`.
- `Thread.sleep`, `System.currentTimeMillis()`, or `Instant.now()`.
- External database drivers, HTTP clients, or SDKs with their own timers.

A good solution is to inject `Scheduler`, `Clock`, or a time abstraction into components under test. For external dependencies that cannot accept an injected clock or scheduler, use fakes/mocks in unit tests and keep bounded real-time integration tests.

## 19. Avoiding Hanging Tests

Virtual time does not guarantee every test finishes on its own. A `Flux.never()` publisher still never completes if the test neither cancels nor applies a timeout. An unbounded retry can keep rescheduling forever if the test provides no termination condition.

Guidelines:

1. Identify the terminal signal: complete, error, or cancel.
2. For infinite streams, use `take(n)` or `thenCancel()`.
3. Bound retries in tests or control the stopping condition.
4. Use `verify(Duration)` to set a real-time watchdog for the test itself.
5. Do not use `block()` or `Thread.sleep()` inside virtual-time chains.
6. Dispose manually created schedulers and cancel subscriptions when the test finishes.

Example of testing an infinite stream:

```java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectNext(0L, 1L, 2L, 3L, 4L)
    .thenCancel()
    .verify(Duration.ofSeconds(1));
```

`verify(Duration.ofSeconds(1))` acts as a real-time watchdog so the test does not hang forever. It does not alter the virtual clock and does not mean the test waited one second per tick.

## 20. Testing Cancellation of Periodic Sources

When a subscriber cancels a `Flux.interval`, the source must stop emitting ticks for that subscriber. You can verify this with `doFinally`:

```java
@Test
void periodicSourceStopsAfterCancellation() {
    AtomicBoolean cancelled = new AtomicBoolean();

    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofSeconds(1))
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        cancelled.set(true);
                    }
                }))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(2))
        .expectNext(0L, 1L)
        .thenCancel()
        .verify();

    assertThat(cancelled).isTrue();
}
```

This verifies publisher cleanup. If the publisher wraps a socket or external resource, verify cancellation propagates down to that resource with an appropriate integration test.

## 21. Testing Retries Without Unintended Duplicate Side Effects

Virtual time helps test resubscription counts and delays between retries, but does not by itself make business operations safe under redelivery. For RSocket commands with side effects, tests should verify stable idempotency keys:

```java
@Test
void retriesTheSameLogicalCommand() {
    UUID key = UUID.randomUUID();
    TransferCommand command = new TransferCommand(key, "A", "B", 100);
    List<UUID> receivedKeys = new CopyOnWriteArrayList<>();
    AtomicInteger attempts = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                receivedKeys.add(command.idempotencyKey());
                if (attempts.incrementAndGet() == 1) {
                    return Mono.error(new IOException("lost response"));
                }
                return Mono.just(new TransferReceipt("tx-1"));
            }).retryWhen(
                Retry.backoff(1, Duration.ofSeconds(1))
                    .jitter(0)))
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(1))
        .expectNextCount(1)
        .verifyComplete();

    assertThat(receivedKeys).containsExactly(key, key);
}
```

In this test, the second request represents a retry of the same logical command and therefore carries the same key. In integration tests, the server must also be verified to execute the side effect once and return the stored result when receiving the duplicate key.

## 22. Common Mistakes When Using Virtual Time

| Mistake | Why It Happens | Fix |
|---|---|---|
| Creating `Mono.delay`/`Flux.interval` before the supplier | The publisher may already have captured a real scheduler at assembly time. | Build the entire pipeline inside the `withVirtualTime` supplier. |
| Calling `expectNoEvent` right at the start | Subscription counts as an event. | Call `expectSubscription()` first. |
| Thinking `thenAwait` asserts no signals occurred | `thenAwait` only advances time and runs tasks. | Use `expectNoEvent` when asserting silence. |
| Retry backoff with jitter | Deadlines are no longer fixed. | Set `.jitter(0)` in exact-timing tests. |
| Custom scheduler created ahead of time | Virtual time does not replace that scheduler. | Inject the scheduler and pass `VirtualTimeScheduler`. |
| Using `Thread.sleep` | Sleep uses the wall clock and blocks threads. | Use `thenAwait`, `expectNoEvent`, or `advanceTimeBy`. |
| Calling `Instant.now()` in tests | System clock does not follow virtual time. | Inject `Clock` or separate real-time assertions. |
| Uncancelled infinite stream | Publisher has no completion condition. | Use `take(n)` or `thenCancel()`. |
| Calling `verify()` on a non-terminating publisher | The test may wait forever. | Produce a terminal signal or use `verify(Duration)`. |
| Assuming virtual time drives TCP/Netty | Transport has its own schedulers and event loops. | Use fake publishers for unit tests and bounded real-time integration tests for transport. |
| Creating a global scheduler and not resetting | Other tests may reuse the clock or leftover tasks. | Prefer dedicated schedulers; dispose/reset per lifecycle. |

## 23. Tiered Testing Strategy

Do not try to force virtual time onto every test. Split tests by the boundary under verification:

| Testing Layer | What to Use | Examples |
|---|---|---|
| Operator unit tests | `StepVerifier.withVirtualTime` | Timeouts, retry backoff, `Flux.interval`, delays. |
| Component unit tests with scheduler | Injected `VirtualTimeScheduler` | Heartbeat services, polling publishers, scheduled retries. |
| Clock-dependent logic unit tests | Injected `Clock` | Timestamps, expiry, business deadlines. |
| RSocket service tests | Fake/mock response publisher + virtual scheduler | Application timeouts, retry policies, idempotency keys. |
| RSocket transport integration | Real TCP/WebSocket and bounded real timeouts | SETUP, framing, cancellation, connection close, protocol keepalive. |
| End-to-end tests | Real environment or test containers | Latency, reconnect, server timeouts, and client behavior. |

Virtual time makes unit tests fast and deterministic. Integration tests still need bounded real-time checks because transports, Netty schedulers, and external infrastructure do not necessarily use Reactor's virtual scheduler.

## 24. Checklist for Time-Based Tests

Before finishing tests for timeouts, retries, or periodic sources, verify:

- Publishers using default schedulers are constructed inside the `withVirtualTime` supplier.
- Custom schedulers are injected and supplied as `VirtualTimeScheduler` in tests.
- `expectSubscription()` precedes `expectNoEvent(...)`.
- `thenAwait` is used only to advance the clock; explicit assertions verify signals.
- Retry backoff has jitter configured appropriately for deterministic tests.
- Attempt counts distinguish initial execution from retries per API semantics.
- Infinite streams use `take(n)` or `thenCancel()`.
- Manually created schedulers and subscriptions are disposed/cancelled.
- No unintended `Thread.sleep`, `block()`, or `Instant.now()` calls remain.
- Tests include `verify(Duration)` where a real-time watchdog is needed.
- Unit tests are not mistaken for testing Netty/RSocket transport internal timers.
- Retried commands with side effects preserve the same idempotency key.

## References

- [Reactor Test Reference — Testing](https://projectreactor.io/docs/core/release/reference/testing.html) — `StepVerifier`, virtual time, and testing publishers.
- [Reactor Test Javadoc — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html) — `withVirtualTime`, expectations, and verification API.
- [Reactor Test Javadoc — VirtualTimeScheduler](https://projectreactor.io/docs/test/release/api/reactor/test/scheduler/VirtualTimeScheduler.html) — controlling virtual time.
- [Reactor Core Reference — Which operator do I need?](https://projectreactor.io/docs/core/release/reference/apdx-operatorChoice.html) — time and retry operators.
- [RSocket Protocol](https://rsocket.io/about/protocol/) — interaction models and protocol-level KEEPALIVE.

## Conclusion

Virtual time lets you test time-dependent publishers without waiting on the wall clock. `StepVerifier.withVirtualTime` installs a virtual scheduler before the publisher is created; `thenAwait` advances time, while `expectNoEvent` verifies silence during an interval. Use virtual time to test `timeout`, retry backoff, and `Flux.interval`; set jitter to 0 for deterministic timelines, inject schedulers/clocks for custom components, and always end infinite streams with cancellation or item bounds. With RSocket, virtual time fits testing application-layer reactive policies; internal timers of TCP, WebSocket, and Netty still need dedicated integration tests. Combining both test types verifies both timing logic and real transport behavior.
