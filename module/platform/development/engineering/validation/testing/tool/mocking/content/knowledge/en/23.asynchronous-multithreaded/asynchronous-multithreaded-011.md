# Reactive Publishers and When Dedicated Reactive Testing Tools Are Needed

## 1. Why Is Mockito's `verify(...)` Insufficient for Testing Reactive Code?

In Java applications using Reactor or Spring WebFlux, a service often does not return an already-computed value directly. Instead, it returns a **Publisher**: a description of a data source and the signals that will be emitted once subscribed. In Project Reactor, the two common types are `Mono<T>` (at most one item) and `Flux<T>` (zero to many items).

Example of a risk-scoring port:

```java
interface RiskScorePort {
    Mono<RiskScore> scoreFor(String requestId, long amountVnd);
}
```

We can stub the port with Mockito:

```java
when(riskScorePort.scoreFor("REQ-7", 100_000L))
        .thenReturn(Mono.just(new RiskScore(20)));
```

Yet **this stub does not prove** the service's publisher emits the right value, emits the right error, completes, or cancels properly. And the statement:

```java
verify(riskScorePort).scoreFor("REQ-7", 100_000L);
```

only proves **a Java method call** occurred on the mock, not that a subscriber received `onNext`, `onError`, or `onComplete` signals. This is especially critical when the service uses `map`, `flatMap`, `filter`, `timeout`, `retry`, or runs on a different scheduler.

**The right way to combine both tools:** Mockito is used to **isolate collaborators and control the publishers they return**; a dedicated reactive testing tool such as **Reactor Test's `StepVerifier`** is used to **attach a subscriber, control demand, and verify the sequence of signals** produced by the SUT's publisher.

This lesson belongs to the **Asynchronous and Multithreaded** chapter of the test double and Mockito practice module. The goal is not merely having a mock return `Mono.just(...)`, but distinguishing *method calls* from *asynchronous signal streams* and picking the right test level.

## 2. Understanding a Reactive Publisher's Contract

Under the Reactive Streams model, a publisher delivers data through a subscriber and subscription. Key signals:

| Signal/operation | Meaning | Common test question |
| --- | --- | --- |
| `onSubscribe(subscription)` | Subscriber receives the ability to request items and cancel | Did the test actually subscribe? |
| `request(n)` | Subscriber requests up to `n` additional items | Does the source respect backpressure? |
| `onNext(value)` | Emits a value; must not emit `null` | Are the values and order right? |
| `onError(error)` | Terminates with an error | Are the error type and message right? |
| `onComplete()` | Terminates normally | Does the stream complete at the right moment? |
| `cancel()` | Subscriber cancels the subscription | Does the source stop or release resources upon cancel? |

A valid publisher emits no further `onNext` after a terminal signal; `onError` and `onComplete` are mutually exclusive terminations. `Mono<T>` emits at most one `onNext`, while `Flux<T>` can emit many items.

```mermaid
flowchart TD
    A["Create Publisher: build pipeline"] --> B["Subscriber subscribes"]
    B --> C["onSubscribe + request(n)"]
    C --> D{"Source emits signals"}
    D -->|0..n items| E["onNext(value)"]
    E --> D
    D -->|Success| F["onComplete"]
    D -->|Failure| G["onError(error)"]
    C -->|Subscriber cancels| H["cancel"]
```

**Important:** Creating `Mono<Decision> result = service.decide(...)` usually only assembles the pipeline; it is **not yet proof** the pipeline executed. *Cold* publishers generally begin work upon subscription. Conversely, *hot* publishers may emit data independently of individual subscribers.

### 2.1. Cold and Hot Are Not the Same

- **Cold publisher:** Each subscriber typically gets its own execution/data stream. For example `Mono.defer(...)` or `Flux.fromIterable(...)`; subscribing twice can trigger the work twice.
- **Hot publisher:** The stream may be shared across subscribers; late subscribers can miss earlier signals depending on source type, replay/buffer settings, and subscription timing.
- **Not every `Mono` is lazy in the same way:** `Mono.just(value)` captures an already-created value **at assembly time**, whereas `Mono.defer(supplier)` runs its supplier only when a subscriber subscribes.

Tests must therefore identify *when* the SUT calls a collaborator. If the SUT calls `port.fetch()` before building `Mono.defer(...)`, the call happens at assembly time; if placed **inside** `defer`, the call moves to subscription time. Do not infer from a `Mono` return type that every Java operation inside the method is automatically asynchronous or lazy.

## 3. Boundaries of Mockito vs. Reactor Test

| What you want to verify | Mockito | Reactor Test `StepVerifier` |
| --- | --- | --- |
| Port was queried with exact request ID and amount | `verify(port).scoreFor(id, amount)` | Not its primary role |
| Simulate port returning a result | `when(...).thenReturn(Mono.just(...))` | Not needed when testing the SUT |
| Simulate port returning an error | `thenReturn(Mono.error(...))` | Inspects the pipeline's error signal |
| Publisher emits the right value | A standalone `verify(...)` is **insufficient** | `expectNext(...)`, `assertNext(...)` |
| Publisher terminates normally | Cannot verify directly | `verifyComplete()` |
| Publisher terminates with error | Cannot verify directly | `expectError(...)` / `expectErrorMatches(...)` |
| Order of multiple `onNext` items | `InOrder` checks mock calls, not signals | `expectNext(...)` in sequence |
| Backpressure/demand | Cannot test thoroughly via simple mocks | `thenRequest(...)`, initial request of 0 |
| Subscription cancellation | `verify(...)` does not replace cancellation tests | `thenCancel()`, paired with `doOnCancel(...)` |
| Virtual time | `Mockito.timeout(...)` does not speed up schedulers | `StepVerifier.withVirtualTime(...)` |

**Tool selection rule:** Mockito answers "how was the collaborator called?", whereas reactive tools answer "what sequence of signals did the subscriber actually observe?". When both are part of the contract, use **both**, while avoiding verifying every implementation detail.

## 4. Preparing Dependencies for the Example

The illustrative examples use **Java 17, JUnit Jupiter, Mockito 5, and Project Reactor 3.x**:

```text
Production:
  io.projectreactor:reactor-core

Test:
  io.projectreactor:reactor-test
  org.junit.jupiter:junit-jupiter
  org.mockito:mockito-core
  org.mockito:mockito-junit-jupiter
```

With Spring WebFlux, `reactor-core` is typically included via the starter, yet `reactor-test` still needs to be on the test classpath. Projects should manage compatible versions via a BOM/dependency management rather than arbitrarily mixing incompatible Reactor and Spring versions.

In JUnit Jupiter, `@ExtendWith(MockitoExtension.class)` manages `@Mock` fields. `StepVerifier` comes from `reactor.test.StepVerifier`, not Mockito.

## 5. Business Example: Approval Decision Based on Risk Score

Suppose the system has these illustrative rules:

- `requestId` must be non-blank; `amountVnd` must be positive.
- `RiskScorePort` returns a publisher carrying a `RiskScore` between 0 and 100.
- Score 0–30: `APPROVED`; 31–70: `MANUAL_REVIEW`; 71–100: `REJECTED`.
- The port emitting `Mono.empty()` counts as missing data and becomes an `IllegalStateException`.
- If the port emits `onError`, the service propagates the error to the subscriber instead of silently returning an approval decision.
- **Only when subscribed** does the service validate input and call the port. This is an intentional design choice so the lesson can observe laziness.

These score thresholds are hypothetical data for the lesson, not real credit or payment underwriting rules.

### 5.1. Risk Score Record

Create `src/main/java/com/example/risk/RiskScore.java`:

```java
package com.example.risk;

public record RiskScore(int value) {
    public RiskScore {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("Risk score must be 0..100");
        }
    }
}
```

### 5.2. Port and Domain Outcome

Each `public` declaration lives in a matching Java file inside package `com.example.risk`.

```java
// RiskScorePort.java
package com.example.risk;

import reactor.core.publisher.Mono;

public interface RiskScorePort {
    Mono<RiskScore> scoreFor(String requestId, long amountVnd);
}
```

```java
// ReviewDecision.java
package com.example.risk;

public enum ReviewDecision {
    APPROVED,
    MANUAL_REVIEW,
    REJECTED
}
```

The port returns `Mono<RiskScore>` rather than a synchronous object. Its real adapter might use HTTP/`WebClient`, a gRPC wrapper, or another event source; unit tests do not need to open those connections.

### 5.3. SUT Implementing Logic with Reactor Operators

Create `src/main/java/com/example/risk/ReviewDecisionService.java`:

```java
package com.example.risk;

import java.util.Objects;

import reactor.core.publisher.Mono;

public final class ReviewDecisionService {
    private final RiskScorePort riskScorePort;

    public ReviewDecisionService(RiskScorePort riskScorePort) {
        this.riskScorePort =
                Objects.requireNonNull(riskScorePort, "riskScorePort");
    }

    public Mono<ReviewDecision> decide(String requestId, long amountVnd) {
        // defer: call the port and validate inputs at subscription time.
        return Mono.defer(() -> {
            if (requestId == null || requestId.isBlank()
                    || amountVnd <= 0) {
                return Mono.error(
                        new IllegalArgumentException("Invalid risk request"));
            }

            return riskScorePort.scoreFor(requestId, amountVnd)
                    .switchIfEmpty(Mono.error(
                            new IllegalStateException("Risk score is missing")))
                    .map(score -> {
                        if (score.value() <= 30) {
                            return ReviewDecision.APPROVED;
                        }
                        if (score.value() <= 70) {
                            return ReviewDecision.MANUAL_REVIEW;
                        }
                        return ReviewDecision.REJECTED;
                    });
        });
    }
}
```

Operator-by-operator breakdown:

| API | Role in SUT | What the test must check |
| --- | --- | --- |
| `Mono.defer(...)` | Defers supplier execution until subscription | Port is not called merely by assembling the publisher |
| `Mono.error(...)` | Turns invalid input into an **error signal** | `expectError(IllegalArgumentException.class)` |
| `riskScorePort.scoreFor(...)` | Obtains Publisher from collaborator | Mockito stubs data; verify call if needed |
| `switchIfEmpty(...)` | Rejects empty streams | `Mono.empty()` becomes the specified error |
| `map(...)` | Transforms `RiskScore` into `ReviewDecision` | `expectNext(...)` with the expected decision |

Note: `Mono.error(...)` is **not the same** as throwing a synchronous exception from `decide(...)`. The caller receives a `Mono`, and the subscriber later sees `onError`. Calling `assertThrows(() -> service.decide(...))` generally fails to test this behavior because the method returns the `Publisher` normally before subscription.

## 6. Complete Unit Test: Mockito and `StepVerifier`

Create `src/test/java/com/example/risk/ReviewDecisionServiceTest.java`:

```java
package com.example.risk;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReviewDecisionServiceTest {
    @Mock RiskScorePort riskScorePort;

    private ReviewDecisionService service;

    @BeforeEach
    void setUp() {
        service = new ReviewDecisionService(riskScorePort);
    }

    @ParameterizedTest(name = "[{index}] score={0} -> {1}")
    @CsvSource({
            "0,APPROVED",
            "30,APPROVED",
            "31,MANUAL_REVIEW",
            "70,MANUAL_REVIEW",
            "71,REJECTED",
            "100,REJECTED"
    })
    void mapsRiskScoreToDecision(
            int score,
            ReviewDecision expected) {

        // Arrange: port returns a publisher carrying the scenario's data.
        when(riskScorePort.scoreFor("REQ-7", 100_000L))
                .thenReturn(Mono.just(new RiskScore(score)));

        // Act + Assert: StepVerifier subscribes and inspects each signal.
        StepVerifier.create(service.decide("REQ-7", 100_000L))
                .expectNext(expected)
                .verifyComplete();

        // Mock verification happens AFTER the pipeline terminates.
        verify(riskScorePort).scoreFor("REQ-7", 100_000L);
    }

    @Test
    void assemblingPublisherAloneDoesNotCallPort() {
        // No stubbing, because we intentionally do NOT subscribe.
        Mono<ReviewDecision> pipeline =
                service.decide("REQ-7", 100_000L);

        verifyNoInteractions(riskScorePort);
        // Holding the pipeline variable does not execute it.
    }

    @Test
    void emptyRiskPublisherBecomesErrorSignal() {
        when(riskScorePort.scoreFor("REQ-8", 200_000L))
                .thenReturn(Mono.empty());

        StepVerifier.create(service.decide("REQ-8", 200_000L))
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "Risk score is missing".equals(error.getMessage()))
                .verify();
    }

    @Test
    void providerErrorPropagatesAsOnError() {
        when(riskScorePort.scoreFor("REQ-9", 250_000L))
                .thenReturn(Mono.error(
                        new IllegalStateException("Provider offline")));

        StepVerifier.create(service.decide("REQ-9", 250_000L))
                .expectErrorMatches(error ->
                        error instanceof IllegalStateException
                        && "Provider offline".equals(error.getMessage()))
                .verify();
    }

    @Test
    void invalidInputFailsOnSubscriptionWithoutCallingPort() {
        StepVerifier.create(service.decide(" ", 100_000L))
                .expectError(IllegalArgumentException.class)
                .verify();

        verifyNoInteractions(riskScorePort);
    }

    @Test
    void resubscribingColdPipelineCallsPortAgain() {
        when(riskScorePort.scoreFor("REQ-10", 100_000L))
                .thenReturn(Mono.just(new RiskScore(20)));

        Mono<ReviewDecision> pipeline =
                service.decide("REQ-10", 100_000L);

        StepVerifier.create(pipeline)
                .expectNext(ReviewDecision.APPROVED)
                .verifyComplete();
        StepVerifier.create(pipeline)
                .expectNext(ReviewDecision.APPROVED)
                .verifyComplete();

        verify(riskScorePort, org.mockito.Mockito.times(2))
                .scoreFor("REQ-10", 100_000L);
    }
}
```

Explaining the results:

1. Each `@ParameterizedTest` invocation configures the mock for its input score; `MockitoExtension` manages mocks per invocation.
2. `StepVerifier.create(...)` **subscribes**, causing `Mono.defer(...)` in the SUT to run, call the port, and transform the data.
3. `expectNext(expected)` checks the value delivered to the subscriber, while `verifyComplete()` requires the publisher to **terminate normally** without emitting extra items.
4. `verify(riskScorePort)` only checks that the port received the right request ID/amount; it does not replace signal assertions.
5. The `Mono.empty()` and `Mono.error(...)` tests check **two distinct error termination paths**. Both require `StepVerifier` instead of `assertThrows` at pipeline assembly time.
6. The non-subscribing test confirms the SUT's `Mono.defer` design. Do not stub the mock for that test, or strict stubs may flag the unused stub as unnecessary.
7. The double-subscription test demonstrates that **this example's cold publisher** runs its supplier twice. That is not a universal rule for hot sources or `cache()`d publishers.

## 7. Why Are `assertThrows` and `block()` Not Always Enough?

Compare:

```java
// Usually WRONG for Mono-returning APIs: not subscribed yet.
assertThrows(IllegalArgumentException.class,
        () -> service.decide(" ", 100_000L));
```

In the example, the SUT uses `Mono.defer`, so the method call only returns a publisher; the error is emitted **upon subscription**. Proper check:

```java
StepVerifier.create(service.decide(" ", 100_000L))
        .expectError(IllegalArgumentException.class)
        .verify();
```

`block(Duration.ofSeconds(...))` can be used in some unit tests or blocking boundaries to await a `Mono`, yet:

- `block()` does not clearly express completion signals or intermediate steps.
- With multi-item `Flux` streams, `blockFirst()`/`blockLast()` can miss invalid items or errors mid-stream.
- Blocking inside reactive production code or on a non-blocking event-loop can cause errors or degrade throughput.
- A test checking only a single result via `block()` does not prove backpressure, cancellation, or time-based behavior.

Therefore, when verifying **signal-stream contracts**, `StepVerifier` expresses intent more clearly and covers richer scenarios.

## 8. Testing Time with `withVirtualTime` Instead of `Thread.sleep`

A publisher may delay results, retry after a backoff, or time out. A test like:

```java
Thread.sleep(2_000);  // Avoid: slow, flaky, does not synchronize signals.
```

does not reliably prove the event finished. For operators using replaceable Reactor schedulers, `StepVerifier.withVirtualTime(...)` executes in **virtual time** without waiting real hours.

### 8.1. Example with `Mono.delay`

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofHours(2)).thenReturn("READY"))
    .expectSubscription()
    .expectNoEvent(Duration.ofMinutes(119))
    .thenAwait(Duration.ofMinutes(1))
    .expectNext("READY")
    .verifyComplete();
```

Meaning: after subscription, the publisher must emit no signal for the first 119 minutes; after 1 more virtual minute, it must emit `"READY"` and complete. Zero real hours are spent sleeping.

### 8.2. Virtual-Time Testing When a Dependency Is a Mockito Mock

You can configure an `Answer` returning a publisher created **when the mock is actually invoked**:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

when(riskScorePort.scoreFor("REQ-SLOW", 100_000L))
        .thenAnswer(invocation ->
                Mono.delay(Duration.ofHours(2))
                    .map(tick -> new RiskScore(20)));

StepVerifier.withVirtualTime(() ->
        service.decide("REQ-SLOW", 100_000L))
    .expectSubscription()
    .thenAwait(Duration.ofHours(2))
    .expectNext(ReviewDecision.APPROVED)
    .verifyComplete();

verify(riskScorePort).scoreFor("REQ-SLOW", 100_000L);
```

This is an **extension snippet to place inside the test class in section 6** after adding imports. Because the service uses `Mono.defer`, when the virtual-time verifier subscribes, it calls `riskScorePort.scoreFor(...)`. Only then does the `Answer` create `Mono.delay(...)`, so its timer uses the virtual-time-managed scheduler.

**Common trap:** If you pre-create a publisher with a timer **before** calling `withVirtualTime` and merely return it inside the supplier, the scheduler may already be bound too early. Ensure publishers with time operators are constructed **inside `withVirtualTime`'s supplier** or at subscription time.

Virtual time does not mean all asynchronous code is fast-forwarded: it primarily affects replaceable Reactor schedulers. Real HTTP calls, `Thread.sleep`, custom executors, OS clocks, or third-party library schedulers do not automatically obey virtual time.

## 9. Backpressure: When You Need to Test Requested Item Counts

With a `Flux` or multi-item `Publisher`, final values alone do not show how emission is paced. If the contract requires emitting items according to subscriber demand, use `thenRequest(...)`:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.just("A", "B", "C"), 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext("A")
        .thenRequest(2)
        .expectNext("B", "C")
        .verifyComplete();
```

Here `0` is the initial demand: the subscriber has requested no items yet. The test requests 1, then 2 more, asserting item order and completion. This is a simple example of Reactive Streams semantics. For custom sources, a bug emitting `onNext` beyond demand may require deeper testing with `TestSubscriber`/`StepVerifier` and Reactive Streams compliance tools, depending on Reactor version and requirements.

**Do not use Mockito `verify(publisher).subscribe(...)` as a substitute.** A `subscribe` call does not prove the source honors `request(n)` or follows signal rules.

## 10. Cancellation: Testing Unsubscription Instead of Waiting Forever

A publisher may never complete, or a consumer may only want the first few items. Ending such a test with `verifyComplete()` will hang or time out. `StepVerifier` provides `thenCancel()`:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofHours(1))
            .doOnCancel(() -> cancelled.set(true)))
    .expectSubscription()
    .thenAwait(Duration.ofHours(1))
    .expectNext(0L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
```

`assertTrue` here requires `import org.junit.jupiter.api.Assertions.assertTrue` when placed in a test class. The test verifies the subscriber cancels actively after the first item and the pipeline's cancel hook runs, without forcing an infinite stream to emit `onComplete`.

Some cancellation scenarios require checking whether an adapter actually closes connections or frees resources; that is not proven solely by `doOnCancel(...)` on a fake `Flux`. When real resources are involved, write an integration test at the proper layer.

## 11. When to Use `TestPublisher` and Other Dedicated Reactive Tools?

`StepVerifier` excels at testing the **outbound signals** of a publisher. When a test needs fine-grained control over **when signals enter** a pipeline, Reactor Test also provides `TestPublisher`.

For example, suppose an SUT takes an upstream `Flux<String>` and uppercases it:

```java
import reactor.test.publisher.TestPublisher;
import reactor.test.StepVerifier;

TestPublisher<String> upstream = TestPublisher.create();

StepVerifier.create(upstream.flux().map(String::toUpperCase))
        .then(() -> upstream.next("a", "b").complete())
        .expectNext("A", "B")
        .verifyComplete();
```

Here `then(...)` runs after the verifier has subscribed; the test actively emits two values and completes the source. Use `TestPublisher` when you need to exercise multiple emissions, mid-stream errors, abrupt completion, or pre/post-subscription signal timing. Reactor also offers `TestPublisher` modes to deliberately simulate non-compliant sources; use those only when testing defensive handling against buggy publishers, not as default valid-source behavior.

Choose tools by layer and library:

| Need | Preferred tool | Notes |
| --- | --- | --- |
| Stub collaborator returning `Mono/Flux` | Mockito `thenReturn(Mono/Flux)` or `thenAnswer` | Supplies indirect input; does not assert signals |
| Assert Reactor `onNext`/`onError`/`onComplete` | `StepVerifier` | Acts as a real verifying subscriber |
| Test timers, retry/backoff using Reactor schedulers | `StepVerifier.withVirtualTime` | Construct timer operators inside the appropriate supplier |
| Test demand and cancellation | `StepVerifier.thenRequest/thenCancel` | Cannot be inferred from `verify(mock)` alone |
| Actively push signals into upstream | `reactor.test.publisher.TestPublisher` | Controls emissions after test subscribes |
| Test Spring WebFlux HTTP routing, status, JSON | `WebTestClient` | Tests HTTP layer; does not replace operator unit tests |
| Test WebClient adapter against mock server | MockWebServer/WireMock or compatible mock server | Tests HTTP/transport structure without hitting real APIs |
| Reactive libraries other than Reactor | That library's test tool or compatible bridge | Do not assume every `Publisher` is `Mono/Flux` |

`StepVerifier.create(...)` accepts any compatible `org.reactivestreams.Publisher`. JDK's `java.util.concurrent.Flow.Publisher` is a separate interface and requires an appropriate adapter to work with Reactor Test. `RxJava`, Mutiny, and other libraries have their own testing utilities despite sharing reactive concepts.

## 12. Multithreading Notes: When Is `verify` Safe?

When code runs on another scheduler, when the test calls `Mockito.verify(...)` matters:

```java
Mono<ReviewDecision> pipeline = service.decide("REQ-7", 100_000L);
// Verifying right here can fail because there is no subscription yet.
```

Or:

```java
pipeline.subscribe();     // May return before async work completes.
verify(riskScorePort).scoreFor("REQ-7", 100_000L);
```

The second snippet can also race if the port call happens on another thread after subscription. Use the test subscriber/verifier to synchronize with the terminal signal:

```java
StepVerifier.create(pipeline)
        .expectNext(ReviewDecision.APPROVED)
        .verifyComplete();

verify(riskScorePort).scoreFor("REQ-7", 100_000L);
```

This pattern assumes the pipeline has **a single** subscription path and the port was stubbed beforehand. Waiting for publisher completion removes the basic race between the test and the publisher's terminal signal. However, if the SUT intentionally triggers a fire-and-forget side effect outside the awaited stream, main-publisher completion **does not by itself prove** that off-stream task finished. Designs should wire required side effects into the pipeline itself or expose an observable synchronization handle.

Do not perform stubbing or verification on **the same mock from multiple unsynchronized threads**. Mockito supports mock invocations coming from other threads in many scenarios, yet you should not assume concurrent mock configuration operations are safe. Set up stubs before Act; verify after related tasks finish.

### 12.1. Avoid `Thread.sleep(...)` and Misusing `Mockito.timeout(...)`

- `Thread.sleep(...)` guesses how long tasks take and easily flakes on CI.
- `verify(mock, timeout(1000)).method(...)` only **waits for an invocation**; it does not prove the emitter sent the right signal sequence or completed.
- `StepVerifier` verifies the signal contract; when a real-time bound is needed, use `expectComplete().verify(Duration.ofSeconds(3))`.
- If a dependency hangs or a publisher never terminates, consider `thenCancel()` or an explicit timeout configuration so tests never hang indefinitely.

Example:

```java
StepVerifier.create(service.decide("REQ-7", 100_000L))
        .expectNext(ReviewDecision.APPROVED)
        .expectComplete()
        .verify(Duration.ofSeconds(3));
```

This extension needs `import java.time.Duration;` and an appropriate stub before invoking the service. The three-second bound is a **test safety limit**, not a simulation of the system's SLA policy.

## 13. Common Mistakes and How to Fix Them

| Symptom | Cause | Check/fix |
| --- | --- | --- |
| Test only creates `Mono` and assumes it ran | Publisher was never subscribed | Use `StepVerifier.create(...)` |
| `verify(port)` passes, yet subscriber receives nothing | Mockito only saw the call; publisher may be empty or hung | Assert `expectNext` and terminal signal |
| `assertThrows(() -> service.decide(...))` misses the error | Error is in `onError`, not thrown synchronously | Use `expectError(...)` |
| Test returns `Mono.empty()` when `onNext` is expected | No data emitted from port | Check fallback and empty contract |
| Creating `Mono.just(null)` | Reactive Streams forbids `null` in `onNext` | Use `Mono.empty()` or `Mono.error(...)` |
| `verify(...)` fails intermittently after `subscribe()` | Work on another thread hasn't finished yet | Wait for completion via verifier before `verify` |
| `retry` test takes several minutes | Using real wall-clock time | Use `withVirtualTime` when schedulers support it |
| `withVirtualTime` does not fast-forward | Operator/scheduler created too early or using external executor | Build publisher inside supplier; inspect schedulers |
| `verifyComplete()` hangs on infinite stream | Stream has no completion | Use `thenCancel()` or contract-bounding operators |
| Calling `verifyNoMoreInteractions(...)` everywhere | Couples tests to operator/service internals | Verify only contractual interactions |
| Mocking the publisher directly and verifying `subscribe` | Test does not exercise real signals | Have mock port return real `Publisher`, use `StepVerifier` |
| Subscribing twice triggers two port calls | Cold pipeline with `defer` re-executes | Understand subscription semantics; avoid accidental double subscription |
| Stubbing `when(...).thenReturn(...)` without subscribing | Unused stub can be flagged by strict stubs | Remove stubs from assembly-only tests |

## 14. Practice Exercises

1. **Distinguish assembly from subscription.** For an SUT using `Mono.defer`, call `decide(...)` without subscribing. Check `verifyNoInteractions(riskScorePort)`. Then use `StepVerifier` to receive the decision and verify the port was called.
2. **Boundary scores.** Write a `@ParameterizedTest` with scores 30, 31, 70, and 71; stub `Mono.just(new RiskScore(score))` and assert each `ReviewDecision` with `expectNext(...).verifyComplete()`.
3. **Empty vs. error.** Stub `Mono.empty()` in one test and `Mono.error(new IllegalStateException("offline"))` in another. Write two `StepVerifier` assertions and explain why the exception class might match while the cause differs.
4. **Cold publisher.** Subscribe to the same `Mono` from `service.decide(...)` twice and check that the port is called twice. Discuss what changes if the pipeline uses `cache()` or a hot source.
5. **Virtual time.** Use `Mono.delay(Duration.ofHours(2))` and `StepVerifier.withVirtualTime(...)` to verify the value arrives after two virtual hours without using `Thread.sleep`.
6. **Backpressure.** With `Flux.just("A", "B", "C")` and initial request 0, request 1 then 2 items via `thenRequest(...)`, asserting exact order.
7. **Cancelling an infinite source.** Use `Flux.interval(...)` and `thenCancel()`; verify the `doOnCancel(...)` callback runs. Why not use `verifyComplete()`?
8. **Split tests by layer.** If a Spring WebFlux controller returns `Mono<ResponseEntity<...>>`, choose `StepVerifier` for transformation logic and `WebTestClient` for HTTP status/JSON. Explain why `verify(repository).find...` alone is insufficient.

### Self-Assessment Checklist

- [ ] I understand a `Publisher` is a subscribed signal stream, not merely a synchronous return value.
- [ ] I know the difference between **creating a pipeline** and **subscribing**.
- [ ] I distinguish cold/hot publishers and do not assume every `Mono` is lazy in the same way.
- [ ] I use Mockito to stub ports and verify only meaningful interactions.
- [ ] I use `StepVerifier` to assert `onNext`, `onError`, and `onComplete`.
- [ ] I test empty and error signals according to the SUT's semantics.
- [ ] I know how to use `withVirtualTime` for Reactor-scheduler-based operators.
- [ ] I know how to test backpressure/cancellation when required by the contract.
- [ ] I do not rely on `Thread.sleep` to synchronize asynchronous tests.
- [ ] I know when `TestPublisher`, `WebTestClient`, or an HTTP mock server is needed instead of Mockito alone.

**Key takeaway:** Mockito can simulate ports returning `Mono` or `Flux` and verify **method invocations**, but that alone does not verify **the signal stream** observed by a subscriber. For reactive logic, use `StepVerifier` to drive subscriptions and assert values, errors, and completion; add `withVirtualTime`, `thenRequest`, `thenCancel`, or `TestPublisher` when timing, backpressure, or emission control are part of the contract. Combining the right tools keeps unit tests stable, free of `Thread.sleep`, and resilient to refactoring.
