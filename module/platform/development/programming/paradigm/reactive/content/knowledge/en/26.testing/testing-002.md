# StepVerifier: Verifying Data, Ordering, and Terminal Signals

A reactive publisher does not execute fully just because a test called a method that creates a `Mono` or `Flux`. Most publishers only begin work upon subscription. A test therefore needs to act as a subscriber, request data, and verify what is actually emitted. `StepVerifier` in Reactor Test provides a way to describe that scenario in order: subscribe, receive elements, check values, observe errors or completion, and actively cancel when needed.

`StepVerifier` is especially useful for checking three core aspects of a pipeline:

- **Data:** the publisher emits the right values and the right count.
- **Ordering:** elements arrive in the order required by the pipeline's contract.
- **Terminal signals:** the publisher completes normally, emits a specific error, or is cancelled by the subscriber.

In the Reactive Programming module, exercises use `Mono`, `Flux`, combining operators, schedulers, and backpressure. `StepVerifier` lets you verify those contracts at the signal level instead of just calling `block()` and comparing a final value.

## 1. How a StepVerifier Scenario Works

A basic scenario has three parts:

1. Create the publisher under test.
2. Create a `StepVerifier` for that publisher and declare the expected signals.
3. Call a `verify...()` method to actually subscribe and run the scenario.

Example:

~~~java
Flux<Integer> numbers = Flux.just(1, 2, 3);

StepVerifier.create(numbers)
    .expectNext(1, 2, 3)
    .verifyComplete();
~~~

`create` prepares a test subscriber. `expectNext` verifies each element in order. `verifyComplete` performs the subscription, waits for the terminal signal, and verifies that the publisher completes. If an element is missing, out of order, an extra element is emitted, or an error is emitted instead of completion, the test fails.

Merely creating a `StepVerifier` without calling `verify`, `verifyComplete`, `verifyError`, or the corresponding terminal method does not execute the scenario.

## 2. Adding Reactor Test to the Project

In Maven, add the `reactor-test` dependency with test scope. Use the same Reactor Core version managed by the Spring Boot BOM or your project's dependency management:

~~~xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

With Gradle:

~~~kotlin
testImplementation("io.projectreactor:reactor-test")
~~~

The Java examples below use JUnit 5, Reactor Core, and Reactor Test. A test typically needs the following imports:

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.StepVerifierOptions;
~~~

## 3. Verifying Values with expectNext and assertNext

`expectNext` is suitable when you want to compare values by equality. It accepts one or more values and checks them sequentially:

~~~java
@Test
void emitsValuesInOrder() {
    Flux<String> names = Flux.just("An", "Bình", "Chi");

    StepVerifier.create(names)
        .expectNext("An")
        .expectNext("Bình", "Chi")
        .verifyComplete();
}
~~~

You can group elements into a single call or split them into multiple steps to clarify the meaning of each stage. The order in `expectNext` is the mandatory signal order.

For objects, use `assertNext` when you need to check multiple properties:

~~~java
record Order(String id, String status, long total) {}

@Test
void emitsExpectedOrder() {
    Mono<Order> order = Mono.just(
        new Order("ORD-42", "CONFIRMED", 150_000)
    );

    StepVerifier.create(order)
        .assertNext(actual -> {
            assertEquals("ORD-42", actual.id());
            assertEquals("CONFIRMED", actual.status());
            assertEquals(150_000, actual.total());
        })
        .verifyComplete();
}
~~~

The Consumer passed to `assertNext` runs when the corresponding element arrives. If an assertion fails, the test reports an error at that verification step. For a simple boolean condition, `expectNextMatches` is often more concise:

~~~java
StepVerifier.create(Mono.just(21))
    .expectNextMatches(value -> value > 0 && value % 3 == 0)
    .verifyComplete();
~~~

`consumeNextWith` also accepts a Consumer to handle an element, though its name emphasizes that the consumer inspects or consumes the value itself. Use `assertNext` when you want to make clear that asserting is the primary purpose of the step.

## 4. Verifying Element Count

`expectNextCount(n)` verifies and consumes exactly `n` elements without comparing individual element values:

~~~java
StepVerifier.create(Flux.range(1, 5))
    .expectNextCount(5)
    .verifyComplete();
~~~

This method is suitable when count matters more than content. It does not verify order or values. If you need to verify both count and data, use `expectNext`, `assertNext`, or record the elements and inspect the collection.

Example recording a group of elements:

~~~java
StepVerifier.create(Flux.just("red", "green", "blue"))
    .recordWith(ArrayList::new)
    .expectNextCount(3)
    .consumeRecordedWith(actual ->
        assertEquals(List.of("red", "green", "blue"), actual)
    )
    .verifyComplete();
~~~

`recordWith` begins collecting elements into a collection created by the supplier. `consumeRecordedWith` passes the recorded collection to a callback for inspection. This approach is useful when verifying an entire dataset or aggregating results after receiving enough elements.

## 5. Testing Order When Order Is Part of the Contract

If business logic requires results in input order, tests should verify that exact order:

~~~java
Flux<String> processed = Flux.just("A", "B", "C")
    .concatMap(value -> Mono.just(value + "-done"));

StepVerifier.create(processed)
    .expectNext("A-done", "B-done", "C-done")
    .verifyComplete();
~~~

`concatMap` subscribes to and completes inner publishers sequentially, so the output order follows the source order. If replaced with `flatMap` using asynchronous inner publishers, results may arrive in completion order rather than input order. Do not write tests requiring an order that the operator does not guarantee.

When order does not matter but the result set must be right, you can record elements and compare sets:

~~~java
StepVerifier.create(Flux.just("A", "B", "C"))
    .recordWith(ArrayList::new)
    .expectNextCount(3)
    .consumeRecordedWith(actual ->
        assertEquals(Set.of("A", "B", "C"), Set.copyOf(actual))
    )
    .verifyComplete();
~~~

Use unordered comparison only when the contract truly does not mandate order. `Set` deduplicates elements, so if occurrence counts also matter, compare sorted collections or use a frequency-counting structure.

## 6. Verifying Completion and Empty Streams

`verifyComplete()` requires the publisher to complete normally. With `Mono.empty()`, the publisher emits no `onNext` but must still emit `onComplete`:

~~~java
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();
~~~

If the publisher is supposed to have a value, add a value expectation before `verifyComplete`:

~~~java
StepVerifier.create(Mono.just("ready"))
    .expectNext("ready")
    .verifyComplete();
~~~

These two tests verify two different contracts: a publisher completing empty and a publisher emitting exactly one value before completing. Do not use `expectNextCount(0)` in place of `verifyComplete`; that step only states that zero elements are consumed at that position, while the test still needs to verify the terminal signal.

## 7. Verifying Errors and Exception Content

An errored publisher does not complete normally. `StepVerifier` provides several ways to verify the exception type and content:

~~~java
StepVerifier.create(
        Mono.error(new IllegalArgumentException("invalid order"))
    )
    .expectError(IllegalArgumentException.class)
    .verify();
~~~

If you need to check the message:

~~~java
StepVerifier.create(
        Mono.error(new IllegalArgumentException("invalid order"))
    )
    .expectErrorMessage("invalid order")
    .verify();
~~~

`expectErrorMatches` allows using a predicate:

~~~java
StepVerifier.create(
        Mono.error(new IllegalStateException("database unavailable"))
    )
    .expectErrorMatches(error ->
        error instanceof IllegalStateException
            && error.getMessage().contains("database")
    )
    .verify();
~~~

When multiple assertions on the exception are needed, use `expectErrorSatisfies`:

~~~java
StepVerifier.create(
        Mono.error(new IllegalArgumentException("quantity must be positive"))
    )
    .expectErrorSatisfies(error -> {
        assertInstanceOf(IllegalArgumentException.class, error);
        assertTrue(error.getMessage().contains("quantity"));
    })
    .verify();
~~~

The `expectError...` methods already describe the expected terminal signal; call `verify()` to run the scenario. Do not call `verifyComplete()` after an error expectation.

## 8. Verifying Data Before an Error Occurs

A pipeline may emit some elements before emitting an error. Tests must verify both the emitted data and the terminal error:

~~~java
Flux<Integer> source = Flux.concat(
    Flux.just(10, 20),
    Flux.error(new IllegalStateException("source failed"))
);

StepVerifier.create(source)
    .expectNext(10, 20)
    .expectErrorMessage("source failed")
    .verify();
~~~

This scenario ensures that the two elements appear before the error. If the source errors immediately from the start, the test fails at `expectNext`. If the source completes instead of erroring, the test also fails.

This is a useful check for pipelines with incremental processing, such as reading multiple records before hitting a connection error. Clearly define whether the application allows consumers to see partial results or must buffer data before emitting to guarantee atomicity at the API layer.

## 9. Verifying Subscription and Demand

`StepVerifier.create(publisher, initialRequest)` lets you set initial demand. Set demand to 0 to check that the publisher has not yet been requested to emit elements; then use `thenRequest(n)` to request more:

~~~java
StepVerifier.create(Flux.range(1, 5), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
~~~

`expectSubscription()` confirms that the subscription has been established and allows subsequent actions in the scenario. `thenRequest(2)` requests two more elements. After receiving three elements across two requests, the test cancels the publisher.

This example verifies the relationship between demand and the number of consumed elements. If you need to prove that a custom publisher obeys backpressure, add tests for batched requests, cancellation, and invalid request cases per Reactive Streams. Do not use `Thread.sleep` to guess that a publisher has not emitted yet; control demand directly.

## 10. Verifying Cancellation

Cancellation is a subscriber action, not a terminal signal. Use `thenCancel()` to cancel the subscription:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .doOnCancel(() -> cancelled.set(true))
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L, 1L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
~~~

In this test, the timer source is created inside the supplier passed to `withVirtualTime` so that the virtual scheduler is installed before the publisher creates the timer. `thenCancel` cancels the subscription; `doOnCancel` confirms that the cancellation request reached the hook location. The test should not call `verifyComplete()` because cancellation is not completion.

Cancellation in the pipeline also does not prove that underlying external I/O has stopped. If you need to verify that an adapter called `cancel` on an HTTP client, database driver, or callback registration, use a fake/test double to check that call, and maintain a separate integration test if you need to confirm real transport behavior.

## 11. Testing Time with Virtual Time

Publishers using timers such as `delayElements`, `interval`, `timeout`, or `take(Duration)` can make tests slow if waiting in real time. `StepVerifier.withVirtualTime` lets you advance virtual time without waiting on the real clock:

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
~~~

`thenAwait` advances virtual time and gives the publisher a chance to emit signals. It does not assert that no signals appeared during that interval.

If you want to verify that a publisher emits no signals during a time window, use `expectNoEvent`:

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(5))
    )
    .expectSubscription()
    .expectNoEvent(Duration.ofSeconds(4))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .verifyComplete();
~~~

`expectNoEvent` treats subscription as an event. Therefore, call `expectSubscription()` before using it to check a subsequent no-signal window. Distinguish between:

- `expectNoEvent(duration)`: verifies that no signals occur during the time interval.
- `thenAwait(duration)`: advances time and continues the scenario without asserting silence.

### Creating the Publisher Inside the Supplier

With `withVirtualTime`, assemble publishers that use default schedulers inside the supplier:

~~~java
StepVerifier.withVirtualTime(() ->
    Flux.interval(Duration.ofSeconds(1))
        .take(2)
)
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L, 1L)
    .verifyComplete();
~~~

If you create `Flux.interval` before calling `withVirtualTime`, the publisher may have already captured the real scheduler instead of the virtual scheduler. This makes the test depend on real time or behave contrary to expectations. A publisher using an explicit custom scheduler also does not automatically switch to the virtual scheduler; in that case, pass a controllable scheduler or test that boundary separately.

## 12. Setting a Timeout for verify

`verifyComplete()`, `verify()`, and their variants wait for the scenario to finish. If the publisher fails to emit a terminal signal, the test may wait indefinitely. You can bound test execution time with `verify(Duration)`:

~~~java
StepVerifier.create(Mono.never())
    .expectSubscription()
    .thenCancel()
    .verify(Duration.ofSeconds(1));
~~~

This is a timeout for test verification. It differs from the `timeout` operator inside a pipeline:

- `verify(Duration)` limits how long the test waits for the scenario to finish.
- `timeout(Duration)` alters publisher behavior by emitting an error or switching to a fallback when the source fails to emit in time.

Do not use a test timeout as a substitute for testing business timeouts. Conversely, a short test timeout can make tests flaky on CI under heavy load; choose a reasonable limit and use virtual time for time-based logic.

## 13. Naming Scenarios for Failure Diagnosis

When a test has many steps, naming the scenario makes failure messages easier to pinpoint:

~~~java
StepVerifier.create(
        Flux.just("accepted", "stored"),
        StepVerifierOptions.create()
            .scenarioName("order events are emitted in order")
    )
    .expectNext("accepted")
    .as("acceptance event")
    .expectNext("stored")
    .as("storage event")
    .verifyComplete();
~~~

`scenarioName` names the overall scenario; `as` attaches a description to the immediately preceding expectation. Descriptions should clearly state the condition under test, such as "emits the saved order" or "fails when inventory is missing," making test reports easy to read.

There is no need to write long names for every small test. Use scenario names when a test has multiple branches, many signals, or expectations that are easily confused.

## 14. A Complete Test for a Reactive Service

Suppose a service filters confirmed orders and emits only their IDs:

~~~java
record OrderSummary(String id, String status) {}

class OrderService {
    Flux<String> confirmedOrderIds(Flux<OrderSummary> orders) {
        return orders
            .filter(order -> "CONFIRMED".equals(order.status()))
            .map(OrderSummary::id);
    }
}
~~~

A test can verify data, ordering, and completion:

~~~java
@Test
void emitsOnlyConfirmedOrderIdsInSourceOrder() {
    OrderService service = new OrderService();

    Flux<OrderSummary> input = Flux.just(
        new OrderSummary("O-1", "CONFIRMED"),
        new OrderSummary("O-2", "PENDING"),
        new OrderSummary("O-3", "CONFIRMED")
    );

    StepVerifier.create(service.confirmedOrderIds(input))
        .expectNext("O-1", "O-3")
        .verifyComplete();
}
~~~

The test does not need to call `block()` or subscribe manually. `StepVerifier` owns the subscription, receives signals, and fails if the output breaks the contract. When the service has a repository, scheduler, or external source, you can replace dependencies with controllable publishers to test service logic; use separate integration tests for drivers and transports.

## 15. Common Pitfalls

- **Forgetting to call verify:** creating expectations without subscribing means the publisher never runs.
- **Checking only the final value:** skipping intermediate elements or signal order can leave a pipeline buggy while the test still passes.
- **Using expectNextCount to assert order:** this method checks only count, not content.
- **Calling verifyComplete when expecting an error:** terminal expectations do not match; use `expectError...().verify()`.
- **Treating cancellation as completion:** use `thenCancel().verify()` for cancellation scenarios.
- **Using Thread.sleep for timers:** tests become slow and flaky; use virtual time when the publisher uses a compatible scheduler.
- **Creating timers before withVirtualTime:** the publisher may capture the real scheduler and ignore the virtual clock.
- **Using expectNoEvent before expectSubscription:** the initial subscription also counts as an event.
- **Asserting order with flatMap without an ordering guarantee:** choose an operator with an ordering contract or check the result set if order does not matter.
- **Omitting a timeout on tests that could hang:** use an appropriate `verify(Duration)` or configure a default suite timeout.
- **Confusing verify timeout with publisher timeout:** the two mechanisms serve different purposes.
- **Testing only doOnCancel and concluding I/O has stopped:** verify the adapter/driver or write an integration test for the I/O layer.
- **Using overly broad assertions:** checking generic error types or counts can miss wrong failures; verify exceptions and data according to the contract.

## 16. Checklist Before Finishing a StepVerifier Test

Before considering a test sufficient, ask yourself:

1. Did the test subscribe to the publisher via a `verify...()` method?
2. Are element values and counts verified properly?
3. Is order part of the contract, and does the test verify it accordingly?
4. Is the expected terminal signal complete, error, or cancellation?
5. If there is an error, does the test check the appropriate type, message, or cause?
6. If testing demand, are the initial request and subsequent requests explicitly controlled?
7. If there are timers, can virtual time be used?
8. Are publishers using default schedulers created inside the `withVirtualTime` supplier?
9. Does the test have a reasonable wait timeout?
10. Is the test verifying reactive signals, or is an integration test needed to verify database/network side effects?

`StepVerifier` describes a test subscriber using a chain of expectations. `expectNext`, `assertNext`, and `expectNextCount` verify data; expectation sequence verifies signal order; `verifyComplete` and `expectError...().verify()` verify terminal signals; `thenCancel` tests cancellation; `thenRequest` controls demand; virtual time tests timer-based publishers without waiting on the real clock. A good test captures the exact contract consumers rely on, including data, order, and how the pipeline ends. When you need to verify effects on a database, HTTP client, or driver, add integration tests rather than inferring from publisher signals.
