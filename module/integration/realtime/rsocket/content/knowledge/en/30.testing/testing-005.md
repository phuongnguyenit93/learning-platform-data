# Creating Test Sources with TestPublisher

When testing a reactive stream, checking output values alone is sometimes not enough. We also need to control exactly when the source emits elements, when it completes, when it emits an error, and how many elements the subscriber has requested. Real data sources such as a database change stream or a message broker are hard to drive with that level of precision in unit tests.

Reactor Test provides **TestPublisher** to create a Publisher controlled by the test. A test can emit data step by step, terminate with completion or an error, and then assert whether the subscriber requested data or cancelled the subscription. Combining TestPublisher with StepVerifier lets you test reactive pipelines deterministically without opening RSocket connections or running a real broker.

In the RSocket module, this approach is useful when testing services that produce request-stream or request-channel flows, process events, enforce backpressure, or release resources when a client cancels a stream.

## 1. What Problem Does TestPublisher Solve?

Suppose a service tracks order status via Flux<OrderEvent>. The event source comes from a repository or broker. A test needs to verify:

- The service forwards the right events and preserves order.
- Events are processed only when demand exists.
- Source errors are propagated or mapped according to the contract.
- When the client cancels the stream, the service cancels the upstream subscription.
- When the source completes, the output stream terminates cleanly.

If you use a real source, the test depends on a database, broker, timing, or background threads. TestPublisher lets the test emit signals at the exact desired step and observe how the pipeline reacts.

Distinguishing the two common tools:

| Tool | Role |
|---|---|
| TestPublisher | Test-controlled signal source |
| StepVerifier | Subscriber verifying signals, demand, errors, completion, and cancellation |

TestPublisher does not verify pipeline results by itself. It only acts as the source; StepVerifier subscribes to the output publisher and defines the expected sequence of behaviors.

## 2. Adding the Reactor Test Dependency

In a Gradle project, the Reactor Test library is normally declared in test scope:

~~~groovy
dependencies {
    testImplementation("io.projectreactor:reactor-test")
}
~~~

If the project manages versions via Spring Boot dependency management or the Reactor BOM, do not specify a separate version unless project policy requires it. With Maven, declare the reactor-test dependency with test scope.

The examples below use JUnit 5, Reactor Core, and Reactor Test. Domain class names such as OrderEvent or OrderEventService are application-defined examples.

## 3. Creating a TestPublisher and Obtaining a Flux

Create a test source with TestPublisher.create(), then obtain the Flux that the service consumes:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.publisher.TestPublisher;

TestPublisher<String> source = TestPublisher.create();
Flux<String> events = source.flux();
~~~

TestPublisher can also provide a Mono via the mono() method when the test needs to simulate a source of at most one element:

~~~java
TestPublisher<String> source = TestPublisher.create();
Mono<String> result = source.mono();
~~~

TestPublisher can be passed directly as a Publisher, or converted to a Flux/Mono to use Reactor operators. In production code, never let TestPublisher appear inside a service; inject a Publisher/Flux interface from dependencies and instantiate TestPublisher only in tests.

## 4. Controlling next, complete, and error Signals

TestPublisher provides these main operations:

| Method | Behavior |
|---|---|
| next(value...) | Emits one or more elements without terminating the source |
| complete() | Emits the completion signal |
| error(exception) | Terminates the source with an error |
| emit(value...) | Emits elements and then completes the source |
| flux() | Returns a Flux view of the source |
| mono() | Returns a Mono view of the source |

Example emitting data step by step:

~~~java
TestPublisher<Integer> source = TestPublisher.create();

source.next(10);
source.next(20, 30);
source.complete();
~~~

To emit elements and complete in a single operation, use emit:

~~~java
source.emit(10, 20, 30);
~~~

Do not call emit when the test needs to keep the stream open to emit more items or verify cancellation. To test an error, use error:

~~~java
source.error(new IllegalStateException("source unavailable"));
~~~

Complete and error are terminal signals. Once a source has terminated, do not continue emitting items as if it were still a live stream.

## 5. Writing Your First Test with StepVerifier

StepVerifier subscribes to the publisher when verify executes. Use then to emit signals from TestPublisher after the verifier's subscription has started:

~~~java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

class TestPublisherBasicsTest {

    @Test
    void shouldEmitValuesAndComplete() {
        TestPublisher<Integer> source = TestPublisher.create();

        StepVerifier.create(source.flux())
            .then(() -> source.next(10))
            .expectNext(10)
            .then(() -> source.next(20, 30))
            .expectNext(20, 30)
            .then(() -> source.complete())
            .verifyComplete();
    }
}
~~~

This sequence means:

1. StepVerifier subscribes to the Flux.
2. then invokes source.next(10).
3. expectNext verifies the first element.
4. The test emits two more elements and the verifier checks their exact order.
5. The test emits complete and verifyComplete confirms no further elements remain.

Placing signal emission inside then prevents the test from emitting data prematurely before the subscriber is registered.

## 6. Using TestPublisher as a Service Dependency

Example of a service receiving events from a repository and keeping only valid events:

~~~java
import reactor.core.publisher.Flux;

public interface OrderEventRepository {
    Flux<OrderEvent> watch(String orderId);
}

public class OrderEventService {

    private final OrderEventRepository repository;

    public OrderEventService(OrderEventRepository repository) {
        this.repository = repository;
    }

    public Flux<OrderEvent> watch(String orderId) {
        return repository.watch(orderId)
            .filter(OrderEvent::isVisible);
    }
}
~~~

In the test, mock the repository to return the Flux from TestPublisher:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

class OrderEventServiceTest {

    @Test
    void shouldForwardVisibleEventsInOrder() {
        OrderEventRepository repository = mock(OrderEventRepository.class);
        TestPublisher<OrderEvent> source = TestPublisher.create();
        when(repository.watch("ORD-42")).thenReturn(source.flux());

        OrderEventService service = new OrderEventService(repository);
        OrderEvent accepted = visibleEvent(1);
        OrderEvent hidden = hiddenEvent(2);
        OrderEvent next = visibleEvent(3);

        StepVerifier.create(service.watch("ORD-42"))
            .then(() -> source.next(accepted, hidden, next))
            .expectNext(accepted, next)
            .then(() -> source.complete())
            .verifyComplete();

        source.assertWasRequested();
    }
}
~~~

mock, visibleEvent, and hiddenEvent are test helpers. TestPublisher emits a known sequence of events, while StepVerifier verifies the service forwards only matching events.

## 7. Hot and Cold TestPublisher

TestPublisher.create() creates a hot source: signals are delivered to currently active subscribers. If signals are emitted before any subscriber exists, do not expect a subscriber that registers later to receive those earlier signals.

TestPublisher.createCold() creates a cold source that buffers signals emitted before subscription and delivers them once a subscriber attaches. This mode is useful when preparing data before starting verification:

~~~java
TestPublisher<String> source = TestPublisher.createCold();
source.next("first", "second");
source.complete();

StepVerifier.create(source.flux())
    .expectNext("first", "second")
    .verifyComplete();
~~~

Choose the source mode matching the behavior you want to simulate. Use create() to drive a hot source and emit signals after the subscriber is ready. Use createCold() when the test needs to buffer pre-staged signals. Do not assume createCold fully models every replay/caching semantic of a broker; if you need to test multi-subscriber replay, check the real source's exact semantics and write dedicated tests.

## 8. Testing Demand and Backpressure

StepVerifier can start with zero demand. This lets you confirm the service has not requested data upstream before downstream expresses demand:

~~~java
import static org.mockito.Mockito.when;

// Assumes repository and service are already initialized in the test fixture.
TestPublisher<OrderEvent> source = TestPublisher.create();
when(repository.watch("ORD-42")).thenReturn(source.flux());

StepVerifier.create(service.watch("ORD-42"), 0)
    .then(() -> source.assertWasNotRequested())
    .thenRequest(1)
    .then(() -> source.next(visibleEvent(1)))
    .expectNextCount(1)
    .thenCancel()
    .verify();

source.assertWasRequested();
~~~

This example assumes the service passes demand straight through operators that do not prefetch. If the pipeline uses publishOn, flatMap, or a prefetching operator, upstream may receive a request before downstream asks for the first item. In that case, test demand according to the operator's semantics rather than concluding the pipeline is broken just because the source was requested.

You can use TestPublisher assertions to observe demand:

- assertWasRequested(): the source received at least one request.
- assertWasNotRequested(): the source has not received any request.
- assertMinRequested(n): total demand received is at least n.
- assertMaxRequested(n): total demand does not exceed n.
- assertNoRequestOverflow(): no sign of emitting beyond demand under the source's compliant mode.

Demand is cumulative. When checking an exact count, account for the initial request, subsequent requests, and any prefetching from intermediate operators.

## 9. Testing Cancellation

When a client cancels a subscription, cancellation should propagate back to the source unless the pipeline deliberately decouples subscriptions. TestPublisher lets you verify the source received cancel:

~~~java
import static org.mockito.Mockito.when;

// Assumes repository and service are already initialized in the test fixture.
TestPublisher<OrderEvent> source = TestPublisher.create();
when(repository.watch("ORD-42")).thenReturn(source.flux());

StepVerifier.create(service.watch("ORD-42"), 0)
    .thenRequest(1)
    .then(() -> source.next(visibleEvent(1)))
    .expectNextCount(1)
    .thenCancel()
    .verify();

source.assertCancelled();
~~~

This is a critical check for RSocket request-stream. When a client sends CANCEL or cancels the application subscription, the server needs to stop the corresponding publisher and free listeners, consumers, or held resources.

If the service caches or shares a single upstream across multiple subscribers, one subscriber cancelling will not necessarily cancel the shared source. In that case, test the pipeline's ref-count/sharing policy instead of expecting the source to be cancelled whenever one subscriber leaves.

## 10. Testing Completion and Errors

A source can terminate normally:

~~~java
import static org.mockito.Mockito.when;

// Assumes repository and service are already initialized in the test fixture.
TestPublisher<OrderEvent> source = TestPublisher.create();
when(repository.watch("ORD-42")).thenReturn(source.flux());

StepVerifier.create(service.watch("ORD-42"))
    .then(() -> source.emit(visibleEvent(1), visibleEvent(2)))
    .expectNextCount(2)
    .verifyComplete();
~~~

Or terminate with an error:

~~~java
import static org.mockito.Mockito.when;

// Assumes repository and service are already initialized in the test fixture.
TestPublisher<OrderEvent> source = TestPublisher.create();
when(repository.watch("ORD-42")).thenReturn(source.flux());
RuntimeException failure = new RuntimeException("event source failed");

StepVerifier.create(service.watch("ORD-42"))
    .then(() -> source.next(visibleEvent(1)))
    .expectNextCount(1)
    .then(() -> source.error(failure))
    .expectErrorMatches(error -> error == failure)
    .verify();
~~~

If the service uses onErrorResume to turn an error into a fallback, verify the exact fallback per the contract:

~~~java
import static org.mockito.Mockito.when;

// Assumes repository and service are already initialized in the test fixture.
TestPublisher<OrderEvent> source = TestPublisher.create();
when(repository.watch("ORD-42")).thenReturn(source.flux());

StepVerifier.create(service.watchWithFallback("ORD-42"))
    .then(() -> source.error(new IllegalStateException("offline")))
    .expectNext(fallbackEvent())
    .verifyComplete();
~~~

Do not merely assert that an error occurred. Check the error type, message, or domain error code as required, and verify whether the service translates errors at the right layer.

## 11. Using TestPublisher to Test Operators and Ordering

A test-controlled source helps construct targeted scenarios:

- Valid items interleaved with invalid items to verify filters.
- Multiple consecutive items to verify ordering.
- Step-by-step slow emissions to test concatMap or flatMap.
- Errors occurring after several elements to verify partial-result behavior.
- Non-completing sources to test long-lived streams and cancellation.

Example verifying that a service emits responses only as each asynchronous task completes:

~~~java
import static org.mockito.Mockito.when;

TestPublisher<OrderCommand> commands = TestPublisher.create();
TestPublisher<OrderResult> firstResult = TestPublisher.create();

when(processor.process(commandA)).thenReturn(firstResult.mono());

StepVerifier.create(service.process(commands.flux()))
    .then(() -> commands.next(commandA))
    .then(() -> firstResult.next(resultA))
    .expectNext(resultA)
    .thenCancel()
    .verify();
~~~

This example is an outline for a service using concatMap; an actual test must stub the processor for each command and assert the next command is processed only when pipeline semantics permit.

## 12. Testing Publishers That Violate Reactive Streams

Under Reactive Streams, a Publisher must respect demand and must not emit null. In certain defensive tests, you may need to simulate a contract-violating source to see how a pipeline or adapter behaves.

TestPublisher.createNoncompliant(...) creates a source with one or more selected Violations. For example, REQUEST_OVERFLOW allows the test to emit onNext beyond demand:

~~~java
TestPublisher<Integer> source =
    TestPublisher.createNoncompliant(
        TestPublisher.Violation.REQUEST_OVERFLOW
    );
~~~

Use a non-compliant source only when the test intentionally verifies behavior against a misbehaving upstream. For normal business tests, use compliant TestPublisher.create() so you do not emit signals that a real compliant publisher is forbidden from producing.

A non-compliant test should state clearly what violation is simulated, the expected reaction, and the limits of the conclusion. Do not use it to claim a pipeline handles every possible class of broken publisher.

## 13. Checking Subscription and Source State

TestPublisher provides assertions to inspect subscription lifecycle:

| Assertion | Purpose |
|---|---|
| assertSubscribers() | Confirms the source has subscribers |
| assertNoSubscribers() | Confirms no subscribers remain |
| assertCancelled() | Confirms the subscription was cancelled |
| assertNotCancelled() | Confirms no cancellation occurred |
| assertWasRequested() | Confirms the source received demand |
| assertWasNotRequested() | Confirms the source has not received demand |

Example verifying the service subscribes to the source during verification:

~~~java
import static org.mockito.Mockito.when;

// Assumes repository and service are already initialized in the test fixture.
TestPublisher<OrderEvent> source = TestPublisher.create();
when(repository.watch("ORD-42")).thenReturn(source.flux());

StepVerifier.create(service.watch("ORD-42"))
    .then(() -> source.assertSubscribers())
    .thenCancel()
    .verify();

source.assertCancelled();
~~~

After a terminal signal or cancellation, subscriber state may be cleared according to TestPublisher semantics. Place assertions at the exact point you want to observe, usually inside then before the verifier finishes.

## 14. Combining TestPublisher with Virtual Time

TestPublisher controls data signals; it does not control the clock by itself. When testing timeouts, delays, retry backoff, or intervals, combine TestPublisher with StepVerifier.withVirtualTime and a virtual scheduler.

Example of a service applying a timeout to a stream:

~~~java
import java.time.Duration;

public Flux<OrderEvent> watchWithTimeout(String orderId) {
    return repository.watch(orderId)
        .timeout(Duration.ofSeconds(5));
}
~~~

Test using virtual time and an unemitting TestPublisher:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

// Assumes repository and service are already initialized in the test fixture.
TestPublisher<OrderEvent> source = TestPublisher.create();
when(repository.watch("ORD-42")).thenReturn(source.flux());

StepVerifier.withVirtualTime(() -> service.watchWithTimeout("ORD-42"))
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
~~~

If the service depends on TestPublisher, create the source before or inside the supplier according to subscription timing, then emit signals inside then. Ensure timed operators are constructed after the virtual scheduler is installed; creating a timed publisher before the supplier may capture a real scheduler and prevent the test from using virtual time.

Do not use Thread.sleep in reactive tests to wait for events. Driving signals with TestPublisher and time with StepVerifier virtual time keeps tests fast, deterministic, and independent of the environment.

## 15. Limitations of TestPublisher

TestPublisher is a unit-testing tool for Reactive Streams, not a replacement for integration tests:

- It does not test RSocket frames, TCP/WebSocket transport, or codec serialization.
- It does not fully model latency, packet loss, reconnects, or connection resumption.
- It does not verify Spring routing or authentication metadata.
- It does not prove a broker or database shares the exact semantics of the test source.
- It does not replace load testing or real concurrency race tests.

With RSocket, test handler/service reactive logic with TestPublisher first. Then use RSocketRequester and a real server in integration tests to verify routes, metadata, cancellation, and transport.

## 16. Common Mistakes

| Symptom | Common Cause | Fix |
|---|---|---|
| StepVerifier receives no items | Test emitted signals before subscription or hot source dropped signals | Emit inside then after verify starts |
| Test hangs waiting for complete | Called next but forgot complete or error | Emit a terminal signal or use thenCancel |
| Demand assertion differs from expected | Intermediate operator prefetches or requests in batches | Check the request semantics of each operator |
| Source shows no cancellation | Pipeline uses a shared source or detached subscription | Check ownership and compose publishers properly |
| Flaky test failures | Used delay/sleep or unsynchronized background threads | Drive signals with then and virtual time |
| Non-compliant publisher in normal tests | Source emits signals forbidden by Reactive Streams | Use create() unless specifically testing contract violations |
| Assuming TestPublisher tests transport | Test runs purely in-process | Add RSocket integration tests |

## 17. Checklist for Writing Tests with TestPublisher

Before finalizing a test, confirm:

- TestPublisher is created in tests and never leaks into production code.
- Hot or cold mode matches the scenario being simulated.
- Signals are emitted after the subscriber is ready, unless testing cold buffering.
- Tests verify both next and terminal signals.
- Demand and cancellation are checked wherever relevant to the pipeline.
- Errors are asserted against the domain contract.
- Non-compliant mode is used only in deliberate defensive tests.
- No sleep calls are used for test synchronization.
- Transport and serialization are verified in separate integration tests.

## 18. Conclusion

TestPublisher provides a reactive data source controllable from tests. Tests can emit next, complete, or error signals at exact moments, inspect demand, and verify cancellation. TestPublisher.create() fits hot sources; createCold() buffers signals prior to subscription. Paired with StepVerifier, it clearly validates data ordering, backpressure, errors, and subscription lifecycle.

For RSocket systems, use TestPublisher to test reactive logic in services and handlers, then use integration tests to verify behavior over a real transport. Splitting these two test layers properly keeps tests fast and deterministic while covering the distinct concerns of real-time connections.
