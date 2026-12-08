# TestPublisher: Actively Emitting Signals and Violation Scenarios

When testing a reactive pipeline, real data sources are often hard to control. A database, HTTP client, or message broker can emit data on its own schedule, making tests depend on the network, timing, or environment state. For many operators, we need to actively decide when the source emits elements, when it completes, when it errors, and when it receives cancellation.

TestPublisher in Reactor Test is a test publisher that lets tests actively send those signals. It helps create a controllable data source, observe subscribers, and verify how a pipeline responds to demand. Beyond the Reactive Streams–compliant mode, TestPublisher also offers modes that intentionally violate certain rules to test adapters or operators against misbehaving sources.

TestPublisher is commonly combined with StepVerifier: TestPublisher drives the upstream side, while StepVerifier verifies the signals observed downstream. Separating these two roles keeps tests focused on pipeline behavior rather than depending on an external source.

## 1. What Problem Does TestPublisher Solve?

A test publisher lets a test decide precisely:

- When a subscriber is registered.
- When the source emits one or more elements.
- When the source completes with onComplete.
- When the source terminates with onError.
- Whether the subscriber has requested data yet.
- Whether the subscriber has cancelled the subscription yet.
- Whether the pipeline reacts properly when the source emits out of contract.

For example, an event-filtering pipeline may need to verify that it emits no output before the source actually sends data. If using Flux.just, all elements are predefined and the test can hardly separate subscription timing from emission timing. TestPublisher lets the source stay idle and then emit data at the exact moment the test commands.

TestPublisher does not replace StepVerifier. The two tools address opposite sides of the same test:

| Tool | Primary Role |
|---|---|
| TestPublisher | Controls upstream signals and observes requests/cancellation |
| StepVerifier | Registers a subscriber and verifies downstream signals in order |
| PublisherProbe | Checks whether a branch publisher was subscribed to, requested, or cancelled |
| VirtualTimeScheduler | Controls virtual time for delay, interval, and timeout |

When a test needs to emit data manually step by step, choose TestPublisher. When a test only needs to verify an existing publisher, use StepVerifier directly.

## 2. Dependencies and Imports

In a Reactor project, add the reactor-test module in test scope. If Spring Boot dependency management manages the Reactor version, let the BOM keep versions aligned:

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>

Common imports:

    import reactor.core.publisher.Flux;
    import reactor.core.publisher.Mono;
    import reactor.test.StepVerifier;
    import reactor.test.publisher.TestPublisher;
    import java.util.ArrayList;
    import java.util.List;
    import java.util.concurrent.atomic.AtomicInteger;

    import static org.junit.jupiter.api.Assertions.assertEquals;

Do not add reactor-test as a runtime application dependency just to construct test sources. TestPublisher belongs to test infrastructure.

## 3. Creating a TestPublisher and Obtaining a Publisher View

Create a controllable test source:

    TestPublisher<String> source =
        TestPublisher.create();

    Flux<String> events = source.flux();

source is the controller object held by the test. events is the publisher consumed by the production pipeline. Separating the two variables ensures the test interacts with the source only through the TestPublisher API.

If the pipeline expects at most one element, you can use the Mono view:

    TestPublisher<User> source =
        TestPublisher.create();

    Mono<User> user = source.mono();

Do not emit multiple values for a Mono. Use next(value) to emit one value and complete() to finish, or use emit(value) to emit and complete.

TestPublisher.create() creates a hot source: signals reach only subscribers currently registered at emission time. If the test emits before the pipeline subscribes, elements are not automatically buffered for later subscribers.

A cold source can be created with TestPublisher.createCold(). A cold source records emitted signals so each subscriber receives that sequence upon registration. Choose hot or cold according to the semantics your pipeline needs to test; do not accidentally rely on cold-source replay if the production source is hot.

## 4. Controlling Signal Emission Timing

Example testing an uppercase transformation pipeline:

    TestPublisher<String> source =
        TestPublisher.create();

    Flux<String> upperCase =
        source.flux()
            .map(String::toUpperCase);

    StepVerifier.create(upperCase)
        .then(() -> source.next("reactor"))
        .expectNext("REACTOR")
        .then(() -> source.next("publisher"))
        .expectNext("PUBLISHER")
        .then(source::complete)
        .verifyComplete();

StepVerifier subscribes first. Each then step performs an action on TestPublisher, and expectNext steps verify the corresponding output. The source completes only when the test calls complete().

You can emit multiple elements at once:

    TestPublisher<String> batchSource =
        TestPublisher.create();

    StepVerifier.create(
            batchSource.flux().map(String::trim)
        )
        .then(() -> batchSource.next(" one ", " two ", " three "))
        .expectNext("one", "two", "three")
        .then(batchSource::complete)
        .verifyComplete();

next emits elements without terminating the source. emit emits the passed elements and then completes:

    TestPublisher<String> emitSource =
        TestPublisher.create();

    StepVerifier.create(emitSource.flux())
        .then(() -> emitSource.emit("A", "B", "C"))
        .expectNext("A", "B", "C")
        .verifyComplete();

Distinguishing these two calls is critical when testing operators that wait for source completion, such as collectList, reduce, or then.

## 5. Testing Demand and Backpressure

Reactive Streams requires a subscriber to call request(n) before a publisher emits up to n elements. StepVerifier can start with zero demand to test the exact timing of data requests:

    TestPublisher<Integer> source =
        TestPublisher.create();

    StepVerifier.create(source.flux(), 0)
        .expectSubscription()
        .then(() -> source.assertWasNotRequested())
        .thenRequest(1)
        .then(() -> source.assertWasRequested())
        .then(() -> source.next(10))
        .expectNext(10)
        .thenRequest(1)
        .then(() -> source.next(20))
        .expectNext(20)
        .then(source::complete)
        .verifyComplete();

Test flow:

1. StepVerifier subscribes without requesting elements yet.
2. The test verifies TestPublisher has not received demand.
3. StepVerifier requests one element.
4. The test verifies the source has received a request.
5. The source emits one element and the verifier receives exactly one element.
6. The verifier requests another element and the test emits the next value.

TestPublisher enforces demand in default mode. If the test calls next beyond the requested count, TestPublisher can raise an assertion failure right at the emission call. This is a helpful signal indicating the test is violating the protocol.

Demand propagates through the entire pipeline. If an operator prefetches or buffers internally, the request count observed at TestPublisher can exceed the count StepVerifier requested directly. When testing an operator like flatMap, understand its prefetch and concurrency behavior before asserting exact request counts.

## 6. Checking Cancellation

Cancellation is part of the contract. When downstream no longer needs data, the cancel request must propagate upstream to free resources if the source supports it.

For example, take(1) must cancel the source after the first element:

    TestPublisher<Integer> source =
        TestPublisher.create();

    StepVerifier.create(
            source.flux().take(1)
        )
        .then(() -> source.next(7))
        .expectNext(7)
        .verifyComplete();

    source.assertCancelled();

take(1) completes downstream after one element and cancels the upstream subscription. assertCancelled() confirms TestPublisher observed the cancellation.

You can check cancellation when the verifier explicitly cancels:

    TestPublisher<String> source =
        TestPublisher.create();

    StepVerifier.create(source.flux())
        .thenCancel()
        .verify();

    source.assertCancelled();

In real tests, clearly identify who owns the subscription and when cancellation occurs. An operator may cancel upstream when downstream completes, times out, or switches branches; do not test cancellation only via thenCancel().

## 7. Testing Errors and Terminal Signals

TestPublisher can actively terminate with an error:

    TestPublisher<String> source =
        TestPublisher.create();

    Flux<Integer> lengths =
        source.flux()
            .map(String::length);

    StepVerifier.create(lengths)
        .then(() ->
            source.error(
                new IllegalStateException("source failed")
            )
        )
        .expectErrorMessage("source failed")
        .verify();

You can verify the exact exception type:

    TestPublisher<String> typedErrorSource =
        TestPublisher.create();

    StepVerifier.create(typedErrorSource.flux())
        .then(() -> typedErrorSource.error(
            new IllegalArgumentException("invalid event")
        ))
        .expectError(IllegalArgumentException.class)
        .verify();

A publisher has only one valid terminal signal: onComplete or onError. After a terminal signal has been emitted, the source must not emit onNext or another terminal signal to the same subscriber.

To test error-recovery operators, emit an error from TestPublisher and verify the fallback publisher:

    TestPublisher<String> source =
        TestPublisher.create();

    Flux<String> recovered =
        source.flux()
            .onErrorResume(error ->
                Flux.just("fallback")
            );

    StepVerifier.create(recovered)
        .then(() -> source.error(
            new IllegalStateException("offline")
        ))
        .expectNext("fallback")
        .verifyComplete();

This example checks downstream observable signals. If you need to confirm the fallback branch was subscribed to, combine with PublisherProbe to observe the branch publisher.

## 8. Testing Operators That Wait for Source Completion

Some operators do not emit their final result until the source completes. TestPublisher lets you hold the source open to confirm the pipeline does not emit prematurely:

    TestPublisher<Integer> source =
        TestPublisher.create();

    Mono<List<Integer>> collected =
        source.flux().collectList();

    StepVerifier.create(collected)
        .then(() -> source.next(1, 2, 3))
        .then(source::assertWasRequested)
        .then(source::complete)
        .expectNext(List.of(1, 2, 3))
        .verifyComplete();

collectList accumulates elements until the source completes. The test receives the list only after complete(). This pattern suits finite sources; do not use collectList on infinite streams.

With reduce, you can verify the accumulated value is emitted only after completion:

    TestPublisher<Integer> source =
        TestPublisher.create();

    Mono<Integer> total =
        source.flux().reduce(0, Integer::sum);

    StepVerifier.create(total)
        .then(() -> source.next(2, 3, 5))
        .then(source::complete)
        .expectNext(10)
        .verifyComplete();

## 9. Non-Compliant TestPublisher

Production publishers should comply with Reactive Streams. However, an application adapter or operator sometimes must integrate with external libraries whose publisher compliance is not guaranteed. TestPublisher provides a non-compliant mode to intentionally simulate protocol violations.

Create a non-compliant source with createNoncompliant and enable only the violations the test needs:

    TestPublisher<Integer> source =
        TestPublisher.createNoncompliant(
            TestPublisher.Violation.REQUEST_OVERFLOW
        );

This mode allows the test to emit more elements than granted demand. It is useful for testing adapters or protective layers against over-emitting sources.

Available violations depend on the reactor-test version. Common scenarios to test include:

| Violation | Behavior to Simulate |
|---|---|
| REQUEST_OVERFLOW | Source emits elements exceeding the requested count |
| ALLOW_NULL | Source attempts to emit null, violating Reactive Streams rules |
| DEFER_CANCELLATION | Source delays reacting to cancellation to simulate tasks that do not stop immediately |

Check the enum in the Reactor version used by your project before choosing violations. Do not invent violation names that do not exist in that version.

Non-compliant mode intentionally breaks part of the contract. Do not use it as a regular source for happy-path tests and do not interpret post-violation behavior as a Reactive Streams guarantee. The goal is verifying that your application's adapter or operator handles abnormal situations according to its chosen policy.

## 10. Testing Buffering When Downstream Has No Demand

The onBackpressureBuffer operator can request data from upstream and hold a number of elements in a buffer when downstream has no demand yet. A compliant TestPublisher can control the source in this situation:

    TestPublisher<Integer> source =
        TestPublisher.create();

    Flux<Integer> guarded =
        source.flux()
            .onBackpressureBuffer(4);

    StepVerifier.create(guarded, 0)
        .expectSubscription()
        .then(() -> source.next(1, 2))
        .thenRequest(2)
        .expectNext(1, 2)
        .then(() -> source.complete())
        .verifyComplete();

onBackpressureBuffer requests from upstream per its policy and holds elements for downstream while demand is absent. This example tests buffering with respect to downstream demand; the source still receives demand from the operator, so this is not a test of a source emitting beyond requests.

To test a source actually emitting beyond demand, use createNoncompliant with REQUEST_OVERFLOW at the adapter boundary under test. For example, if the application's adapter commits to turning that violation into an IllegalStateException, place the adapter between TestPublisher and StepVerifier and verify that exact exception. The concrete outcome belongs to the adapter's contract; Reactive Streams does not prescribe a universal recovery mechanism for a publisher that violates request(n).

When testing a custom adapter, define the expected output contract when upstream over-emits: reject, emit a domain error, record a metric, or apply a bounded buffer policy. Then write assertions for that exact contract. Do not assert a generic outcome across all pipelines because behavior after an upstream specification violation is not guaranteed by Reactive Streams.

## 11. Testing a Source Emitting Null

Reactive Streams forbids null in onNext. In Java, null can sneak in from legacy APIs or unvalidated adapters. TestPublisher can simulate this situation:

    TestPublisher<String> source =
        TestPublisher.createNoncompliant(
            TestPublisher.Violation.ALLOW_NULL
        );

    Flux<String> pipeline =
        source.flux()
            .map(String::trim);

    StepVerifier.create(pipeline)
        .then(() -> source.next((String) null))
        .expectError(NullPointerException.class)
        .verify();

The example above illustrates a mapper dereferencing a null value. In a real adapter, validate and convert null inputs into a clear semantic error at the integration boundary rather than letting null propagate deep into the pipeline.

Do not use ALLOW_NULL to legitimize nulls in reactive applications. This violation exists strictly to test non-compliant sources.

## 12. Testing Deferred Cancellation

An external library may receive a cancel request without stopping work immediately. That happens when a task is inside a non-interruptible section or the API polls a cancellation flag only at a later point.

DEFER_CANCELLATION lets you simulate a source that delays acting on cancellation. Use it to verify whether an adapter:

- Stops emitting results into business logic that no longer has subscribers.
- Avoids releasing resources prematurely while work is still using them.
- Records cancellation state to prevent further processing once the source checks the flag.
- Completes lifecycle cleanup properly even when the external operation does not stop immediately.

When testing this scenario, do not assume cancel() can undo a request already sent to a server or a side effect already executed. Cancellation is a subscription lifecycle control signal; the ability to halt physical work depends on the source.

## 13. Checking Subscriber Count and Requests

TestPublisher has assertions to verify that subscribers connected and demand was sent:

    TestPublisher<String> source =
        TestPublisher.create();

    Flux<String> pipeline =
        source.flux().filter(value -> !value.isBlank());

    StepVerifier.create(pipeline, 0)
        .expectSubscription()
        .then(() -> source.assertSubscribers(1))
        .then(() -> source.assertWasNotRequested())
        .thenRequest(1)
        .then(() -> source.assertWasRequested())
        .then(() -> source.next("ready"))
        .expectNext("ready")
        .then(source::complete)
        .verifyComplete();

Other useful assertions depending on version include verifying no subscribers, cancelled, terminated, or overflowed. Choose assertions that reflect what the test actually needs to prove; do not assert internal implementation details unless the public contract requires them.

For instance, if an operator should subscribe to the source only when a downstream subscriber exists, check assertSubscribers(1) after the subscribe step. If the pipeline uses share() or retry, upstream subscriber counts can differ from downstream subscriber counts; clearly document the boundary being observed.

## 14. Testing Retry with a Controllable Source

TestPublisher can emit an error and then verify that a retry operator resubscribes upstream. Because TestPublisher is hot by default and a single source may not permit multiple subscriptions depending on configuration, use a publisher factory that creates a new source per subscription when testing retries.

Example using Flux.defer to supply a fresh TestPublisher per subscription:

    AtomicInteger attempts = new AtomicInteger();
    List<TestPublisher<String>> sources =
        new ArrayList<>();

    Flux<String> retried =
        Flux.defer(() -> {
            attempts.incrementAndGet();
            TestPublisher<String> source =
                TestPublisher.create();
            sources.add(source);
            return source.flux();
        })
        .retry(1);

    StepVerifier.create(retried)
        .then(() -> sources.get(0)
            .error(new IllegalStateException("temporary")))
        .then(() -> {
            assertEquals(2, attempts.get());
            sources.get(1).next("recovered");
            sources.get(1).complete();
        })
        .expectNext("recovered")
        .verifyComplete();

This pattern shows retry creating a new subscription and the factory providing a new source. In real tests, coordinate steps around when the new source is created; if the pipeline retries on an asynchronous scheduler, use an appropriate synchronization signal or test hook to avoid reading the list before the new publisher is created.

With backoff or delayed retry policies, you can combine StepVerifier.withVirtualTime and VirtualTimeScheduler. TestPublisher controls signals, while virtual time controls waiting durations.

## 15. Combining TestPublisher with Buffering Operators

When testing buffer, window, onBackpressureBuffer, or publishOn, distinguish:

- Downstream demand sent by StepVerifier.
- Prefetch requested upstream by the operator.
- Elements currently held in the internal queue.
- Elements emitted by TestPublisher.

For example, an operator may pre-request a batch to improve throughput. Therefore, StepVerifier not having requested elements yet does not necessarily mean TestPublisher has received no request; an intermediate operator may have prefetched.

If you want to verify the demand contract directly at the subscriber boundary, test the publisher directly with StepVerifier without placing prefetching operators in between. If you want to test the operator, verify the operator's semantics and place assertions at the right boundary.

Do not call assertWasNotRequested after an operator that proactively prefetches and conclude the operator is buggy. First verify whether the operator is allowed to pre-request by design.

## 16. TestPublisher and Shared Publishers

When testing share, publish().refCount(), or replay, pay attention to when subscribers connect. A hot TestPublisher sends signals only to current subscribers; late subscribers do not receive old signals unless a downstream operator provides replay/buffering.

Example checking a subscriber receiving signals after subscribing:

    TestPublisher<Integer> source =
        TestPublisher.create();

    Flux<Integer> shared =
        source.flux().share();

    StepVerifier.create(shared)
        .then(() -> source.assertSubscribers(1))
        .then(() -> source.next(1))
        .expectNext(1)
        .thenCancel()
        .verify();

In multi-subscriber tests, you can use two verifiers or an appropriate downstream test publisher to verify both subscribed before emitting. Do not emit signals right after creating shared, because there may not be a subscriber yet.

When testing replay, emit signals in order, complete the source if needed, then subscribe the second subscriber and verify the operator's exact replay policy.

## 17. Structuring Clean Tests and Avoiding Time Dependence

A good test should clearly show the sequence:

1. Create TestPublisher.
2. Build the production pipeline under test.
3. Subscribe StepVerifier.
4. Actively emit signals in then steps.
5. Verify elements, errors, or completion.
6. Verify request/cancel at the source if part of the contract under test.

Example:

    @Test
    void mapsEventsAndCompletesOnlyAfterSourceCompletes() {
        TestPublisher<String> source =
            TestPublisher.create();

        Flux<Integer> pipeline =
            source.flux().map(String::length);

        StepVerifier.create(pipeline)
            .then(() -> source.next("one", "four"))
            .expectNext(3, 4)
            .then(source::complete)
            .verifyComplete();
    }

Do not use Thread.sleep to wait for source emissions. It slows down tests and causes flakiness. Use then, thenAwait when actually testing time, or virtual time if the operator supports virtual schedulers.

Each test should create a new TestPublisher. Do not share a mutable test publisher across multiple tests because subscriber, terminal, and cancellation state can make later tests depend on earlier ones.

## 18. Common Misconceptions

**Emitting signals before subscribing to a hot TestPublisher.** Late subscribers do not automatically receive previously emitted signals. Subscribe the verifier first before calling next or emit.

**Confusing next with emit.** next only emits elements; emit emits elements and then completes the source.

**Forgetting to emit a terminal signal.** The test expects completion while the source never calls complete, or expects an error while the source never calls error.

**Calling next beyond demand on a compliant source.** TestPublisher checks demand by default. Control requests via StepVerifier or use non-compliant mode only in dedicated tests.

**Treating a non-compliant source as a normal publisher.** It intentionally breaks a rule. Post-violation results are not general Reactive Streams guarantees.

**Assuming TestPublisher replaces StepVerifier.** TestPublisher controls the source; StepVerifier verifies subscriber behavior.

**Assuming cancellation always halts external work instantaneously.** Test subscription cancellation and separately test the adapter's ability to stop resources.

**Asserting exact requests through a prefetching operator without accounting for prefetch.** Operators can request upstream before downstream requests directly.

**Using TestPublisher to test a real database driver.** TestPublisher fits publisher/operator logic. Cursor, transaction, and connection-pool behavior requires integration tests with the appropriate driver or database.

## 19. Checklist for Testing with TestPublisher

Before finishing a test, check:

1. Does the test need a hot or cold source?
2. Has the subscriber registered before the source emits signals?
3. Does the test explicitly control next, complete, and error?
4. Should initial demand be 0 to test backpressure?
5. Do we need to verify that upstream received requests or cancellation?
6. Does an intermediate operator prefetch or buffer in a way that changes requests?
7. Does the test verify errors and terminal signals in the right order?
8. Do we need a non-compliant source to test an adapter against misbehaving publishers?
9. Does the chosen Violation exist in the project's Reactor Test version?
10. Is post-violation behavior verified against the application's own contract rather than Reactive Streams assumptions?
11. Does the test avoid Thread.sleep and create a fresh source per run?
12. Do driver or broker behaviors need separate integration tests?

TestPublisher helps test reactive pipelines signal by signal: the test decides when to emit data, when to complete, when to error, and observes upstream requests and cancellations. In compliant mode, it verifies pipelines against the Reactive Streams contract. In non-compliant mode, it produces out-of-contract inputs to test whether integration layers defend properly. When combined with StepVerifier and intentional violations only, tests become deterministic, fast, and focused on the behavior that actually needs protection.
