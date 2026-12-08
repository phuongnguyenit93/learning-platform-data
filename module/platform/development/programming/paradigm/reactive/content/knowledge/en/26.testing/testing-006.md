# Virtual Time for `delay`, Debounce, `timeout`, and `retry`

Reactive pipelines often depend on time: delaying data emission, keeping only the latest value after a quiet window, ending an operation if it waits too long, or retrying after transient errors. If you test these behaviors using the real clock and `Thread.sleep`, tests become slow, sensitive to machine load, and hard to verify at exact time boundaries.

Reactor Test provides **virtual time** to control the clock used by time-based operators. A test can advance the clock by several seconds in very little real time, confirm no signal occurred before a deadline, and then jump to the exact milestone to verify `onNext`, `onError`, or `onComplete`. This is especially useful for `delay`, debounce, `timeout`, and retry with backoff.

This topic belongs to the **Testing** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing Mono, Flux, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. The goal of this lesson is to master the test clock, place pipelines at the right moment for virtualization, and verify time boundaries without waiting on the real clock.

## How Does Virtual Time Work?

Normally, operators such as `Mono.delay`, `Flux.interval`, `delayElements`, `timeout`, and some retry strategies use a scheduler to schedule future tasks. Schedulers rely on the real clock, so tests must wait for the configured duration.

`StepVerifier.withVirtualTime` creates a `VirtualTimeScheduler`, installs it into the default schedulers Reactor uses for pipelines created within the test scope, and lets the test advance the clock on demand. Instead of waiting five seconds, a test can call `thenAwait(Duration.ofSeconds(5))` to jump the virtual clock to that point.

```text
Real clock                           Virtual clock
──────────                           ─────────────
Wait 1 second                        advance +1 second
Wait 2 more seconds                  advance +2 seconds
Wait 5 more seconds                  advance +5 seconds
Test takes at least 8 seconds        test runs almost instantaneously
```

Virtual time controls only tasks scheduled via a scheduler controlled by the test. It does not automatically fast-forward blocking calls, `Thread.sleep`, real I/O operations, or custom clocks created directly by the application. For reliable time testing, inject schedulers/clocks as replaceable dependencies and avoid hard-coding real-clock waits in business logic.

## Important Rule: Create the Pipeline Inside the Supplier

`StepVerifier.withVirtualTime` accepts a `Supplier<Publisher<T>>`. Create the entire pipeline containing time-based operators inside this supplier:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(5))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectNext(0L)
    .verifyComplete();
```

The supplier is invoked only after the virtual scheduler has been installed. As a result, `Mono.delay` picks up the virtual scheduler instead of the real scheduler.

Avoid creating the time-based Publisher beforehand and passing an already constructed variable into `withVirtualTime`:

```java
// Avoid: the pipeline may have already captured the real scheduler before virtual time was installed.
Mono<Long> source = Mono.delay(Duration.ofSeconds(5));

StepVerifier.withVirtualTime(() -> source)
    .thenAwait(Duration.ofSeconds(5))
    .expectNext(0L)
    .verifyComplete();
```

Some operators select their scheduler only at subscription time, yet you should not rely on that implementation detail. The safe rule is to create the source and attach all time-dependent operators inside the supplier. This also applies to `Retry` specs or inner Publishers whose scheduler is captured upon creation.

### Basic Structure of a Virtual Time Test

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() -> Mono.delay(Duration.ofSeconds(3)))
    .expectSubscription()
    .expectNoEvent(Duration.ofSeconds(2))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .verifyComplete();
```

- `expectSubscription()` confirms the subscription before checking a no-signal window.
- `expectNoEvent(duration)` advances virtual time over that interval and fails if any unexpected signal appears.
- `thenAwait(duration)` advances virtual time without requiring the interval to have no signals.
- `expectNext(...)`, `expectError(...)`, and `verifyComplete()` verify signals once the clock reaches the target milestone.

`expectNoEvent` counts subscription itself as an event, so typically place `expectSubscription()` before it. Use `thenAwait` when you only want timers to advance to the next milestone without asserting complete silence during the interval.

## Testing `delay` and `delayElements`

### Delaying a Single Value with `Mono.delay`

`Mono.delay(duration)` emits a `long` after the specified duration and then completes. It is a common timer source in examples and also the building block for many time-based operators.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class DelayTest {
    @Test
    void emitsOnlyAfterThreeVirtualSeconds() {
        StepVerifier.withVirtualTime(() -> Mono.delay(Duration.ofSeconds(3)))
            .expectSubscription()
            .expectNoEvent(Duration.ofSeconds(2))
            .thenAwait(Duration.ofSeconds(1))
            .expectNext(0L)
            .verifyComplete();
    }
}
```

The test confirms there is no `onNext` during the first two seconds; after advancing one more second, the Mono emits `0L`. The test does not have to wait three real-world seconds.

### Delaying Each Element with `delayElements`

`delayElements` delays the emission of each element of a Flux by a duration:

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DelayElementsTest {
    @Test
    void delaysEachElementOnVirtualClock() {
        StepVerifier.withVirtualTime(() ->
                Flux.just("A", "B", "C")
                    .delayElements(Duration.ofSeconds(1))
            )
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(3))
            .expectNext("A", "B", "C")
            .verifyComplete();
    }
}
```

With the default scheduler, each element is emitted according to `delayElements`'s timer. You can split time advancement into smaller steps to inspect each milestone:

```java
StepVerifier.withVirtualTime(() ->
        Flux.just("A", "B").delayElements(Duration.ofSeconds(2))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(2))
    .expectNext("A")
    .thenAwait(Duration.ofSeconds(2))
    .expectNext("B")
    .verifyComplete();
```

When testing a delaying operator, verify both order and emission timing. If you only call `thenAwait` long enough and check all elements at once, the test may miss timing skew between elements.

### Delaying Subscription with `delaySubscription`

`delaySubscription` delays when subscription to the source takes place. This differs from `delayElements`: the source is not subscribed to until the wait period ends.

```java
StepVerifier.withVirtualTime(() ->
        Mono.just("ready")
            .delaySubscription(Duration.ofSeconds(4))
    )
    .expectSubscription()
    .expectNoEvent(Duration.ofSeconds(3))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext("ready")
    .verifyComplete();
```

If the source has side effects upon subscription, `delaySubscription` delays those side effects as well. Distinguish when a Publisher is constructed from when subscription actually begins.

## Testing Debounce in Reactor with `sampleTimeout`

Debouncing emits a value when no newer value arrives within a quiet window. This is useful for search boxes: when a user types continuously, send a query only after they pause briefly.

In Reactor, the operator commonly used for debouncing is `Flux.sampleTimeout` with a timer Publisher per element. Do not confuse the API name with RxJava, where the operator is named `debounce`.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<String> searchTerms = inputEvents()
    .sampleTimeout(term -> Mono.delay(Duration.ofMillis(300)));
```

Each element creates a 300 ms timer. If a new element arrives before the previous element's timer expires, the old timer is cancelled and the old value is not emitted. The latest value is emitted once its quiet window completes.

### Testing a Debounced Event Sequence

Create three events at 0 ms, 100 ms, and 400 ms. With a 200 ms debounce window, the first event is superseded by the second; the second event is emitted at 300 ms. The third event is emitted at 600 ms if the source stays open long enough.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class DebounceTest {
    @Test
    void emitsLatestValueAfterQuietWindow() {
        StepVerifier.withVirtualTime(() ->
                Flux.concat(
                    Mono.just("A"),
                    Mono.delay(Duration.ofMillis(100)).thenReturn("B"),
                    Mono.delay(Duration.ofMillis(300)).thenReturn("C"),
                    Mono.delay(Duration.ofMillis(300)).then(Mono.<String>empty())
                ).sampleTimeout(value -> Mono.delay(Duration.ofMillis(200)))
            )
            .expectSubscription()
            .thenAwait(Duration.ofMillis(300))
            .expectNext("B")
            .thenAwait(Duration.ofMillis(300))
            .expectNext("C")
            .thenAwait(Duration.ofMillis(100))
            .verifyComplete();
    }
}
```

The source is created inside the supplier so the `Mono.delay` calls and `sampleTimeout` timers share the virtual scheduler. The empty delay after `C` keeps the source open until 700 ms, allowing the test to verify that `C` is emitted after the 200 ms window at 600 ms rather than relying solely on last-element flushing when the source completes.

### What to Check with Debounce

- A new value arriving before the old timer finishes must cancel the old timer.
- The latest value is emitted if no new value arrives within the debounce window.
- When the source completes, verify the policy for emitting the last element according to operator semantics.
- When the source errors, verify the error propagates downstream and is not turned into a normal value.
- If building debounce manually with `switchMap`, verify cancellation of the old timer Publisher.

Debounce is not the same as throttle. Debounce waits for a quiet period after the most recent value; throttle typically limits emission rate over a window or sampling rule. Choose the operator matching the required product behavior.

## Testing `timeout`

`timeout` emits a `TimeoutException` if the source does not emit the next signal within the specified duration. With `Mono`, the timer waits for the result; with `Flux`, timeout typically applies to the gap between signals, resetting whenever a new element arrives.

### Checking Timeout at the Exact Deadline

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class TimeoutTest {
    @Test
    void failsWhenMonoDoesNotRespondBeforeDeadline() {
        StepVerifier.withVirtualTime(() ->
                Mono.<String>never().timeout(Duration.ofSeconds(5))
            )
            .expectSubscription()
            .expectNoEvent(Duration.ofSeconds(4))
            .thenAwait(Duration.ofSeconds(1))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

`Mono.never()` emits neither a value nor a terminal signal. The test verifies there is no error in the first four seconds and that the timeout occurs when the clock reaches five seconds.

### Checking Fallback on Timeout

The overload with a fallback Publisher allows replacing a timeout error with a fallback result:

```java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(3), Mono.just("cached-result"))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext("cached-result")
    .verifyComplete();
```

A fallback must represent a meaningful outcome. If returning stale cached data, the application should include metadata or status indicating that the data may be stale. Do not return a fake value merely to hide a timed-out dependency.

### Timeout Between Flux Elements

```java
StepVerifier.withVirtualTime(() ->
        Flux.concat(
            Mono.just(1),
            Mono.delay(Duration.ofSeconds(2)).thenReturn(2),
            Mono.delay(Duration.ofSeconds(5)).thenReturn(3)
        ).timeout(Duration.ofSeconds(3))
    )
    .expectSubscription()
    .expectNext(1, 2)
    .thenAwait(Duration.ofSeconds(3))
    .expectError(TimeoutException.class)
    .verify();
```

The interval from `1` to `2` is two seconds, so it does not exceed the three-second timeout. After `2`, element `3` requires waiting five seconds; timeout triggers after three seconds with no subsequent signal. This test confirms the timer resets on each element.

Reactor's timeout limits how long the pipeline waits for signals. It does not automatically guarantee that underlying blocking operations stop; the client API or driver must support the corresponding cancellation/timeout. When testing, do not use a test timeout shorter than the pipeline timeout under test, which would cause the test harness to abort prematurely.

## Testing Retry and Backoff

Retry resubscribes to the source after an error according to a configured policy. With delayed retries, tests need to confirm the attempt count, wait intervals, and final outcome. `Retry.fixedDelay` creates a fixed pause between attempts; `Retry.backoff` increases the wait exponentially and can add jitter.

Example where the source fails twice before succeeding:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RetryVirtualTimeTest {
    @Test
    void retriesAfterTwoVirtualDelays() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Mono.defer(() -> {
                    int attempt = attempts.incrementAndGet();
                    if (attempt < 3) {
                        return Mono.error(new IllegalStateException("temporary"));
                    }
                    return Mono.just("ok");
                }).retryWhen(Retry.fixedDelay(2, Duration.ofSeconds(1)))
            )
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(2))
            .expectNext("ok")
            .verifyComplete();

        assertEquals(3, attempts.get());
    }
}
```

`Retry.fixedDelay(2, ...)` allows at most two retries after the initial attempt. The source uses `Mono.defer` so each resubscription executes fresh logic to produce a result and increments the counter. Both `defer` and `retryWhen` are created inside the supplier so the backoff scheduler is chosen after virtual time is installed.

### Verifying Retry Does Not Occur Before the Backoff Deadline

You can split time advancement into smaller steps to confirm the next attempt does not run early:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;
import static org.junit.jupiter.api.Assertions.assertEquals;

AtomicInteger attempts = new AtomicInteger();

StepVerifier.withVirtualTime(() ->
        Mono.defer(() -> {
            attempts.incrementAndGet();
            return Mono.error(new IllegalStateException("temporary"));
        }).retryWhen(Retry.fixedDelay(1, Duration.ofSeconds(4)))
    )
    .expectSubscription()
    .then(() -> assertEquals(1, attempts.get()))
    .thenAwait(Duration.ofSeconds(3))
    .then(() -> assertEquals(1, attempts.get()))
    .thenAwait(Duration.ofSeconds(1))
    .expectError(IllegalStateException.class)
    .verify();
```

After the first failure, the counter remains at one during the first three seconds. Once four seconds elapse, the retry runs; the source fails again and has no remaining retries, so the test receives the final error. Splitting time steps lets the test verify the backoff policy rather than only the final outcome.

### Retry Backoff with Jitter

`Retry.backoff` often adds jitter so multiple clients do not retry simultaneously at the exact same moment. Jitter introduces randomness, so exact-timing tests should disable jitter or inject a controllable scheduler and randomness source if supported by the API. Example checking backoff without jitter:

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Retry retryPolicy = Retry.backoff(2, Duration.ofSeconds(1))
    .maxBackoff(Duration.ofSeconds(4))
    .jitter(0d);
```

In a virtual time test, construct `retryPolicy` inside the supplier along with the pipeline. With non-zero jitter, do not assert a single exact timestamp if the policy allows a random range; instead, verify min/max bounds or disable jitter in unit tests and test distribution separately at the integration level.

Retries can repeat side effects because each attempt is a new subscription. Retry only transient errors, cap retry counts and total deadlines, and use idempotency keys for writes or payments. Virtual time verifies the retry schedule; it does not prove that repeating the operation is business-safe.

## Testing Multiple Time Operators in the Same Pipeline

A real-world pipeline may delay a source, debounce input, call a service with a timeout, and retry on transient failures. When testing, separate behaviors into small tests first, then add an integration test for the ordering and interaction among timers.

Illustrative search pipeline:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Flux<SearchResult> results = queryEvents()
    .sampleTimeout(query -> Mono.delay(Duration.ofMillis(250)))
    .flatMap(query -> searchClient.search(query)
        .timeout(Duration.ofSeconds(2))
        .retryWhen(Retry.fixedDelay(1, Duration.ofMillis(500))));
```

In the test, create `queryEvents`, `sampleTimeout`, `timeout`, and retry inside the `withVirtualTime` supplier. Then advance the clock along the timeline: input settles for 250 ms, the request waits at most two seconds for a response, and on a transient error it waits 500 ms before the next attempt.

When multiple timers coexist, write down the timeline clearly before writing expectations. Identify which timer starts on subscribe, which starts after `onNext`, which resets on new signals, and which is cancelled when upstream/downstream finishes. This prevents confusing total duration with inter-signal timeout intervals.

## Using `VirtualTimeScheduler` When an Explicit Scheduler Is Needed

`withVirtualTime` is convenient when operators use default schedulers. If the application passes a dedicated scheduler into an operator, inject that scheduler as a dependency and use `VirtualTimeScheduler` in tests.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.scheduler.VirtualTimeScheduler;

class ExplicitSchedulerTest {
    @Test
    void advancesInjectedTimer() {
        VirtualTimeScheduler timer = VirtualTimeScheduler.create();
        try {
            Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1), timer)
                .take(2);

            StepVerifier.create(ticks)
                .then(() -> timer.advanceTimeBy(Duration.ofSeconds(1)))
                .expectNext(0L)
                .then(() -> timer.advanceTimeBy(Duration.ofSeconds(1)))
                .expectNext(1L)
                .verifyComplete();
        } finally {
            timer.dispose();
        }
    }
}
```

The test creates `VirtualTimeScheduler` itself and passes it directly into `Flux.interval`. After subscription begins, `advanceTimeBy` controls that exact scheduler. `finally` disposes the scheduler so the test leaves no lingering resources.

This is also a good production design pattern: services accept a scheduler/clock via constructor or configuration rather than calling `Schedulers.newSingle()` inside every method. Tests can inject a virtual scheduler; the real application injects a scheduler appropriate for its lifecycle and load.

## Limitations of Virtual Time

Virtual time cannot automatically control everything in the JVM:

- `Thread.sleep`, `System.currentTimeMillis()`, and `Instant.now()` do not automatically switch to the virtual clock.
- JDBC, file I/O, blocking HTTP clients, or real thread waits still take real time.
- A scheduler created explicitly before the test installs the virtual scheduler may not be replaced.
- Schedulers from external libraries may not use the Reactor scheduler factory.
- A hot Publisher that already started emitting before the test subscribes may have missed events; virtual time does not rewind its history.
- Timers depending on a custom clock or external system require injected clock/scheduler abstractions to be testable.

If code needs to read the current time, inject Java's `Clock` instead of calling `Instant.now()` directly:

```java
import java.time.Clock;
import java.time.Instant;

final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    Instant now() {
        return Instant.now(clock);
    }
}
```

Tests can use `Clock.fixed(...)` to verify calendar-time logic without waiting. `Clock` controls calendar time (wall-clock time), whereas `VirtualTimeScheduler` controls scheduled tasks inside the pipeline; the two abstractions solve two different needs.

## Common Mistakes When Writing Virtual Time Tests

**Creating the pipeline before `withVirtualTime`.** Operators may retain the real scheduler. Create the source and attach operators inside the supplier.

**Using `Thread.sleep` in tests.** Sleeping waits on the real clock, slowing tests down and desynchronizing from the virtual scheduler. Use `thenAwait`, `expectNoEvent`, or `advanceTimeBy`.

**Forgetting subscription before `expectNoEvent`.** `expectNoEvent` also treats subscription as an event. Call `expectSubscription()` before verifying a quiet window.

**Confusing `thenAwait` with `expectNoEvent`.** `thenAwait` only advances time; `expectNoEvent` advances time and asserts no signals occur during that interval.

**Creating a separate scheduler outside the supplier.** That scheduler may remain a real scheduler. Inject `VirtualTimeScheduler` or create the scheduler inside the supplier according to how the test manages it.

**Overlooking timer resets.** `timeout` on a Flux typically measures the wait between signals, not just total time since subscription. Map out the timeline per `onNext`.

**Testing retry without counting attempts.** The final result can look right even with the wrong retry count. Use `AtomicInteger` or a fake dependency to verify the call count.

**Using random jitter while expecting a fixed timestamp.** Disable jitter in unit tests or check a valid time range rather than one exact timestamp.

**Assuming virtual time makes blocking code run instantaneously.** The virtual scheduler does not alter timing of JDBC, `Thread.sleep`, or synchronous APIs. Isolate or replace those dependencies in tests.

## Self-Check Questions

1. At what point does `StepVerifier.withVirtualTime` install the virtual scheduler, and why must the pipeline be created inside the supplier?
2. What is the difference between `thenAwait` and `expectNoEvent`?
3. Why should you call `expectSubscription()` before `expectNoEvent()`?
4. How do you test `delayElements` to confirm each element appears at the expected milestone?
5. In Reactor, which operator can implement debouncing, and why should you not confuse its API name with RxJava?
6. Does `timeout` on a Flux measure total duration or the gap between signals?
7. How do you confirm a retry occurs only after the exact backoff and the expected number of times?
8. When should you inject `VirtualTimeScheduler` instead of relying only on `withVirtualTime`?
9. Why does virtual time not make `Thread.sleep` or blocking JDBC run instantaneously?
10. How does `Clock.fixed` differ in purpose from `VirtualTimeScheduler`?

When you construct pipelines at the right moment and control the clock with virtual time, you can test delays, debouncing, timeouts, and retries quickly, pinpoint exact time boundaries, and prevent tests from depending on machine speed or real thread scheduling.
