# Testing Concurrency Without Depending on Arbitrary Sleeps

Reactive pipelines often run multiple tasks at once: calling two independent services, capping active requests with `flatMap`, offloading work to another scheduler, or handling signals arriving from multiple sources. Bugs in ordering, race conditions, and cancellation often appear only when those tasks interact.

An unstable way to test this is inserting `Thread.sleep` to "wait long enough" and then checking the result. Execution duration varies by machine, CI load, scheduler, and thread state. Sleeping can make tests slow while still failing to guarantee an event occurred at the exact moment needed for verification.

With Project Reactor, you can control signals via `StepVerifier` and `TestPublisher`, control time via virtual time, and use latches or barriers with timeouts when you need to verify threads actually run concurrently. The goal is creating a deterministic ordering or synchronization point to test behavior, rather than guessing timing with arbitrary waits.

## 1. Distinguishing Time, Ordering, and Concurrency

These three aspects are often conflated in tests:

- **Time:** a signal must fire after a duration, such as `delay`, `timeout`, or `interval`.
- **Ordering:** signal A must arrive before B, or an inner Publisher is subscribed to only after the parent source emits a value.
- **Concurrency:** multiple tasks have overlapping execution windows—for example, two requests have both started before either is allowed to complete.

Each goal requires the right tool:

| What to Verify | Appropriate Tool |
|---|---|
| Values and terminal signals in order | `StepVerifier` |
| Precise timing of source signal emissions | `TestPublisher` or `Sinks.One` |
| Timers, delays, intervals, timeouts | `StepVerifier.withVirtualTime` |
| Multiple tasks actually running concurrently | `CountDownLatch`, `CyclicBarrier`, or `Phaser` with timeout |
| Limit on active inner Publishers | `flatMap` combined with controllable gates |
| Whether a fallback branch was subscribed to | `PublisherProbe` |
| Cancellation propagation to the source | `thenCancel` and cancellation-observation hooks |

A good test defines the condition to reach and the synchronization point required. It does not need to assume that "after 100 milliseconds the task has surely finished."

## 2. Verifying Signals with StepVerifier

`StepVerifier` subscribes to a Publisher and lets you declare expected signals. Verification steps execute sequentially; the test advances to the next step only after the corresponding signal has appeared.

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void kiemTraThuTuPhatDuLieu() {
    Flux<Integer> values = Flux.just(1, 2, 3)
        .map(value -> value * 10);

    StepVerifier.create(values)
        .expectNext(10)
        .expectNext(20)
        .expectNext(30)
        .verifyComplete();
}
~~~

No sleep is needed because `verifyComplete` awaits Publisher completion and verifies elements in exact order. If the pipeline emits wrong values, misses elements, emits extra elements, or ends with an error, the test fails.

Consecutive expectations can be grouped with `expectNext`:

~~~java
StepVerifier.create(Flux.just("A", "B", "C"))
    .expectNext("A", "B", "C")
    .verifyComplete();
~~~

When checking results from `flatMap`, remember that global emission order is usually not guaranteed. If business rules only require the complete set of results, use a predicate or collect and compare as a set. Assert ordering only if the operator and source contract genuinely guarantee that order.

## 3. Controlling the Source with TestPublisher

`TestPublisher` is a Publisher built for testing. The test actively decides when to emit elements, errors, or completion. Thus, you can create a specific interleaving independent of schedulers or machine speed.

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

@Test
void chuDongPhatTinHieuTheoTungBuoc() {
    TestPublisher<Integer> source = TestPublisher.create();

    Flux<Integer> doubled = source.flux()
        .map(value -> value * 2);

    StepVerifier.create(doubled)
        .then(() -> source.next(3))
        .expectNext(6)
        .then(() -> source.next(4))
        .expectNext(8)
        .then(source::complete)
        .verifyComplete();
}
~~~

Here, `StepVerifier.then` runs test-supplied actions. The test emits one element and waits for the corresponding output before emitting the next element. You can use this technique to verify:

- An inner Publisher is created only after the parent source emits a value.
- Data is buffered when downstream has not requested yet.
- An error occurs before or after a specific element.
- One branch is cancelled when another branch wins.
- The source completes empty and triggers a fallback.

`TestPublisher` fits controlling source signals in tests. It does not automatically simulate every detail of an actual HTTP client, database driver, or thread pool; replace those components with controllable fakes or adapters.

## 4. Testing Time with Virtual Time

Operators like `delayElements`, `interval`, `delay`, and `timeout` rely on schedulers. Using real time forces tests to wait in real time and can be slow or flaky on CI.

`StepVerifier.withVirtualTime` swaps default schedulers for a virtual scheduler within the test scope. When the test calls `thenAwait`, the virtual clock advances without waiting the same real-world duration.

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void intervalDuocDieuKhienBangVirtualTime() {
    StepVerifier.withVirtualTime(() ->
            Flux.interval(Duration.ofSeconds(1)).take(3)
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(3))
        .expectNext(0L, 1L, 2L)
        .verifyComplete();
}
~~~

The Publisher must be created inside the supplier passed to `withVirtualTime`. If you create `Flux.interval` before calling this method, it may have captured the real scheduler and escape virtual time control.

You can test a timeout without waiting five real seconds:

~~~java
@Test
void timeoutDuocKiemThuKhongCanSleep() {
    StepVerifier.withVirtualTime(() ->
            Flux.<String>never()
                .timeout(Duration.ofSeconds(5))
                .onErrorReturn("timed-out")
        )
        .thenAwait(Duration.ofSeconds(5))
        .expectNext("timed-out")
        .verifyComplete();
}
~~~

Virtual time suits timing logic managed by Reactor schedulers. It does not automatically control real HTTP requests, database drivers, custom executors, or APIs reading the system clock directly. For those components, inject a scheduler/clock or use controllable fakes in tests.

## 5. Distinguishing thenAwait and expectNoEvent

`thenAwait(duration)` advances time or waits a duration depending on the StepVerifier variant used. With virtual time, it advances the virtual clock. With a standard verifier, it waits in real time and should be used only when waiting is an intentional part of the contract.

`expectNoEvent(duration)` verifies that no signals appear during that window. It also counts subscription as an event, so call `expectSubscription()` beforehand.

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(2)
    )
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(500))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(1L)
    .verifyComplete();
~~~

The test above verifies that the first element has not appeared within the first 500 virtual milliseconds, and then appears at the one-second mark. Do not use `expectNoEvent` to "guess" that a background task has finished; use it when the contract truly specifies silence over a period.

## 6. Verifying Two Tasks Actually Run Concurrently

Virtual time controls timers, yet does not prove two threads actually overlap. To verify concurrency, you can use `CountDownLatch` as a synchronization gate.

In the example, two tasks finish only after both have entered processing. The test awaits the latch with a finite timeout and then opens the gate:

~~~java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertTrue;

private Mono<String> gatedCall(
        String value,
        CountDownLatch entered,
        CountDownLatch release,
        Scheduler scheduler) {

    return Mono.fromCallable(() -> {
            entered.countDown();

            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Test gate was not released");
            }

            return value;
        })
        .subscribeOn(scheduler);
}

@Test
void haiTacVuDaBatDauTruocKhiMotTacVuHoanTat() {
    CountDownLatch entered = new CountDownLatch(2);
    CountDownLatch release = new CountDownLatch(1);
    Scheduler scheduler =
        Schedulers.newBoundedElastic(2, 10, "concurrency-test");

    try {
        Mono<String> first =
            gatedCall("first", entered, release, scheduler);
        Mono<String> second =
            gatedCall("second", entered, release, scheduler);

        StepVerifier.create(Mono.zip(first, second))
            .then(() -> {
                try {
                    assertTrue(
                        entered.await(2, TimeUnit.SECONDS),
                        "Both tasks must start before opening the gate"
                    );
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new AssertionError(error);
                } finally {
                    release.countDown();
                }
            })
            .expectNextMatches(pair ->
                pair.getT1().equals("first")
                    && pair.getT2().equals("second")
            )
            .verify(Duration.ofSeconds(3));
    } finally {
        release.countDown();
        scheduler.dispose();
    }
}
~~~

Both calls are subscribed on a scheduler with at least two workers. Each call decrements `entered`, then waits on `release`. The test opens the gate only after both have entered processing. If the pipeline accidentally serializes the two calls, the latch never reaches zero within the timeout and the test fails.

The crucial point is that the timeout here only protects the test from hanging forever. The passing condition is that both tasks actually reached the latch before the gate opened, not "we waited long enough so they probably ran."

Do not block on latches on an event loop or a scheduler with too few workers. In the example, the waiting work is offloaded onto a bounded elastic scheduler with two workers, and the scheduler is disposed after the test.

## 7. Testing flatMap's Concurrency Limit

`flatMap(mapper, concurrency)` caps how many inner Publishers are subscribed to concurrently. You can test this limit using `Sinks.One` instances as completion gates for individual inner Publishers.

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void flatMapKhongVuotQuaConcurrencyDaDat() {
    Map<Integer, Sinks.One<Integer>> gates = Map.of(
        1, Sinks.one(),
        2, Sinks.one(),
        3, Sinks.one()
    );

    List<Integer> started = new CopyOnWriteArrayList<>();
    AtomicInteger active = new AtomicInteger();
    AtomicInteger maxActive = new AtomicInteger();

    Flux<Integer> result = Flux.range(1, 3)
        .flatMap(id -> Mono.defer(() -> {
            started.add(id);
            int current = active.incrementAndGet();
            maxActive.accumulateAndGet(current, Math::max);

            return gates.get(id).asMono()
                .doFinally(signal -> {
                    active.decrementAndGet();
                });
        }), 2);

    StepVerifier.create(result)
        .then(() -> assertEquals(List.of(1, 2), started))
        .then(() ->
            assertEquals(Sinks.EmitResult.OK, gates.get(2).tryEmitValue(2))
        )
        .expectNext(2)
        .then(() -> assertEquals(List.of(1, 2, 3), started))
        .then(() ->
            assertEquals(Sinks.EmitResult.OK, gates.get(1).tryEmitValue(1))
        )
        .expectNext(1)
        .then(() ->
            assertEquals(Sinks.EmitResult.OK, gates.get(3).tryEmitValue(3))
        )
        .expectNext(3)
        .verifyComplete();

    assertEquals(2, maxActive.get());
}
~~~

The two Publishers with IDs 1 and 2 are subscribed to first. Only when ID 2's gate emits a value and completes does `flatMap` subscribe to the third Publisher. The `maxActive` counter confirms active concurrent branches never exceeded two.

The test explicitly controls completion order and therefore does not depend on natural task timing. In the example, we deliberately trigger gate 2 before gate 1 to demonstrate that `flatMap` can emit results in the order inner Publishers complete.

If business requirements demand preserving source order, test with `flatMapSequential` or `concatMap` per their contracts. Do not alter tests to expect `flatMap` to always emit in input order.

## 8. Testing Cancellation Without Waiting on Time

Cancellation is an important control signal. You can use `thenCancel` to cancel the subscription at a chosen point and verify the source received cancellation:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

@Test
void cancellationDuocTruyenDenNguon() {
    TestPublisher<Long> source = TestPublisher.create();

    StepVerifier.create(source.flux())
        .thenCancel()
        .verify();

    source.assertCancelled();
}
~~~

This directly verifies cancellation behavior without sleeping to wait for a callback. For real resources like sockets or database cursors, attach a cleanup observation hook or use a fake resource exposing closed/cancelled state to check the corresponding behavior.

Do not equate cancellation with completion. When downstream cancels, the source is not required to emit `onComplete`; tests must verify cancellation via an appropriate hook or probe.

## 9. Using PublisherProbe to Verify Which Branch Was Subscribed

A test can receive the expected output while still taking an unintended execution branch. `PublisherProbe` helps verify whether a Publisher was subscribed to, requested, or cancelled.

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

@Test
void emptyKichHoatFallback() {
    PublisherProbe<String> fallback =
        PublisherProbe.of(Mono.just("default"));

    Mono<String> result = Mono.<String>empty()
        .switchIfEmpty(fallback.mono());

    StepVerifier.create(result)
        .expectNext("default")
        .verifyComplete();

    fallback.assertWasSubscribed();
}
~~~

Probes are useful when testing retries, fallbacks, cache branches, or conditionally selected inner Publishers. They clarify the pipeline's path without adding log statements or waiting for a period of time.

## 10. Testing Errors and Retries Using Controlled Signals

To test retries, create a source that emits errors based on invocation count instead of sleeping to simulate "late" errors:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void retryLaiKhiNguonThatBaiTamThoi() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> result = Mono.defer(() -> {
        if (attempts.incrementAndGet() < 3) {
            return Mono.error(new IllegalStateException("temporary"));
        }
        return Mono.just("ok");
    }).retry(2);

    StepVerifier.create(result)
        .expectNext("ok")
        .verifyComplete();

    assertEquals(3, attempts.get());
}
~~~

The source emits errors on the first two subscriptions and emits a value on the third. `retry(2)` re-subscribes at most twice after the initial attempt. The test verifies the exact attempt count without relying on time.

For retries with delays, combine with `withVirtualTime` to advance virtual time. If you need to verify backoff, check delay milestones and subscription counts using counters or probes.

## 11. Limitations to Keep in Mind When Testing Concurrency

Not every test can be made completely deterministic via virtual time. Virtual time controls Reactor-compatible schedulers; it does not force an arbitrary Java thread to pause or run on command.

Practical guidelines:

- Use `TestPublisher` to control the order of source signal emissions.
- Use virtual time for Reactor timers instead of waiting in real time.
- Use latches or barriers with timeouts to create synchronization points between real threads.
- Inject `Scheduler`, `Clock`, or client interfaces so tests can substitute controllable implementations.
- When using `flatMap`, assert emission order only if the operator guarantees order.
- Never use a latch without a timeout; the test can hang forever when a pipeline fails.
- Always release gates in `finally` and dispose schedulers created by the test.
- Do not use `System.gc()` or elapsed runtime measurements to infer that a task finished.
- Avoid sharing non-thread-safe mutable collections across concurrent branches.
- For rare race conditions, add stress tests or repeat multiple interleavings; a single passing run does not prove the absence of races.

If a test needs to check a race between two operations, identify the point both threads must reach before proceeding. `CyclicBarrier` or `Phaser` suits multi-phase synchronization; `CountDownLatch` suits waiting for a number of tasks to reach one point before opening a gate.

## 12. Checklist for Writing Non-Flaky Tests

Before accepting a concurrency test, check:

1. Is the test verifying time, ordering, or true overlap?
2. Can signals be controlled using `TestPublisher` or `Sinks.One`?
3. If testing timers, is the Publisher created inside `withVirtualTime`?
4. If real threads are needed, does the test use barriers/latches with finite timeouts?
5. Are gates released and schedulers disposed in `finally`?
6. Is the test assuming emission ordering from `flatMap`?
7. Does the test distinguish completion, error, and cancellation?
8. Are subscription counts or fallback branches verified with probes/counters?
9. Are all assertions based on deterministic signals or synchronization states, rather than a guessed sleep duration?

Reliable concurrency testing starts by controlling what creates interleavings. `StepVerifier` verifies signals, `TestPublisher` drives the source, virtual time controls timers, and latches and barriers synchronize real threads. When tests have clear synchronization points, finite timeouts, and proper cleanup, the test suite catches bugs in ordering, concurrency limits, and cancellation without depending on machine execution speed.
