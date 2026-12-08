# Testing

## Layering Operator, Component, and Integration Tests

A reactive pipeline can be correct at each individual operator and still fail when combined with a service, database, or HTTP server. For example, `flatMap` may transform data accurately, yet the service calls the wrong repository; the repository may return a Publisher of the right type, yet the transaction is not maintained across the chain of operations; an endpoint may return the right data, yet fail to terminate when the client closes the connection.

To control these risks, layer your tests according to the boundary that needs verification:

- **Operator testing:** verifies whether a small pipeline emits the expected elements, errors, completion, demand, and cancellation.
- **Component testing:** verifies that a service or adapter coordinates its Publishers and dependencies properly.
- **Integration testing:** verifies that multiple real components work together across boundaries such as HTTP, R2DBC, transactions, or brokers.

In Project Reactor, `StepVerifier`, `TestPublisher`, and `PublisherProbe` help verify signal contracts. JUnit, Mockito, WebTestClient, and Testcontainers supplement tooling for the service and integration layers. Each layer should test its proper boundary so that tests stay fast, stable, and point to failures where they can be fixed.

### 1. Map of Testing Layers

A practical way to organize tests is to start with small pipelines and gradually widen the scope:

~~~text
Operator testing
  Source -> operators -> output signals
       |
       v
Component testing
  Service -> Publishers from mocked dependencies
       |
       v
Integration testing
  HTTP / Service / Repository / Real database
~~~

| Layer | Scope | Dependencies | Common Tools | Key Question |
| --- | --- | --- | --- | --- |
| Operator | A small pipeline or custom operator | Controllable Publisher | `StepVerifier`, `TestPublisher`, `PublisherProbe` | Are signals and demand rules right? |
| Component | A service, handler, or adapter | Mock/fake for external dependencies | JUnit, Mockito, `StepVerifier` | Does the component call the right dependencies and coordinate the flow properly? |
| Integration | Multiple components across real boundaries | Real or containerized server, database, or broker | `WebTestClient`, Testcontainers, `StepVerifier` | Do configuration, protocols, and resource lifecycles work together? |

There is no need to put every case into integration tests. An operator bug should be reproduced with a small pipeline; a service coordination rule should be verified with controllable dependencies; test against real systems only when the contract between components is what needs to be verified.

### 2. Operator Testing with StepVerifier

`StepVerifier` subscribes to a Publisher and lets you describe the expected sequence of signals. It is the primary tool for testing `Mono` and `Flux` without writing a custom subscriber.

Example testing `map`, `filter`, and completion:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> result =
    Flux.just(1, 2, 3, 4)
        .filter(value -> value % 2 == 0)
        .map(value -> value * 10);

StepVerifier.create(result)
    .expectNext(20, 40)
    .verifyComplete();
~~~

The test verifies the two remaining elements after filtering, the values after mapping, and the completion signal. If the pipeline emits extra elements, misses elements, or terminates with an error, the verification step fails.

With `Mono`, you can verify both the value-emitting case and empty completion:

~~~java
StepVerifier.create(Mono.just("reactive"))
    .expectNext("reactive")
    .verifyComplete();

StepVerifier.create(Mono.<String>empty())
    .verifyComplete();
~~~

A `Mono` can emit at most one element. Therefore, tests must clearly distinguish `Mono.empty()` from `Mono.error(...)`; the two cases can lead to different business behavior.

### 3. Testing Error Signals and Recovery

A Publisher has two terminal signals: `onComplete` and `onError`. Cancellation is a request from the subscriber via the Subscription to stop consuming. A subscription can only end in one of the ways consistent with its lifecycle. When testing errors, verify the specific error type or exception class rather than merely asserting that "an error occurred."

~~~java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> result =
    Mono.<String>error(new IllegalArgumentException("invalid id"))
        .onErrorResume(
            IllegalArgumentException.class,
            error -> Mono.just("fallback")
        );

StepVerifier.create(result)
    .expectNext("fallback")
    .verifyComplete();
~~~

The example verifies that the original error is recovered into a fallback value and downstream completes normally. If you want to verify that an error still propagates outward:

~~~java
StepVerifier.create(
        Mono.error(new IllegalStateException("database unavailable"))
    )
    .expectError(IllegalStateException.class)
    .verify();
~~~

Useful steps include `expectError(Class)`, `expectErrorMatches(...)`, and `expectErrorMessage(...)`. Choose the assertion level matching the contract: checking the exception type is usually more resilient than depending on the exact full message text.

### 4. Testing Demand and Backpressure

For a Publisher compliant with Reactive Streams, the subscriber receives elements only according to requested demand. `StepVerifier.create(publisher, initialRequest)` lets you start with a defined demand and then increase demand with `thenRequest(n)`.

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.range(1, 5), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
~~~

The test starts with zero demand, requests two elements, then requests one more element, and finally cancels the subscription. This helps verify that the pipeline does not emit data exceeding the subscriber's demand.

Do not check only the final element count when backpressure is an important part of the contract. Check when requests occur, how many elements are emitted after each request, and what happens when cancellation occurs.

### 5. Testing Cancellation and Cleanup

Cancellation commonly occurs when a client disconnects, a timeout happens, or downstream no longer needs data. For sources holding resources, verify that cancelling the subscription triggers appropriate cleanup.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertTrue;

AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofMillis(100))
            .doOnCancel(() -> cancelled.set(true))
    )
    .expectSubscription()
    .thenAwait(Duration.ofMillis(100))
    .expectNext(0L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
~~~

`doOnCancel` only observes cancellation; for real resources, verify closing connections, stopping listeners, or releasing handles according to the source API.

Cancellation does not roll back side effects that have already completed. Tests should verify only what can be guaranteed: preventing further work when the source supports it, invoking cleanup, and emitting no further data after the subscriber has cancelled.

### 6. Using TestPublisher to Control the Source

`TestPublisher` lets a test actively emit `onNext`, `onError`, or `onComplete`. It is useful when testing a pipeline under scenarios that are hard to reproduce with a real source, such as elements arriving in batches, an error occurring after several elements, or a source that has not completed yet.

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.TestPublisher;

TestPublisher<Integer> source = TestPublisher.create();

Flux<Integer> result =
    source.flux()
        .map(value -> value * 10)
        .filter(value -> value >= 20);

StepVerifier.create(result)
    .then(() -> source.next(1, 2))
    .expectNext(20)
    .then(() -> source.next(3))
    .expectNext(30)
    .then(source::complete)
    .verifyComplete();
~~~

The test actively emits batches and verifies downstream signals after each batch. It does not depend on timers or the network, making it easy to reproduce.

You can emit an error after an element:

~~~java
TestPublisher<String> source = TestPublisher.create();

StepVerifier.create(source.flux())
    .then(() -> source.next("first"))
    .expectNext("first")
    .then(() -> source.error(new IllegalStateException("source failed")))
    .expectErrorMessage("source failed")
    .verify();
~~~

Do not use `TestPublisher` to replace every real source. It tests how the pipeline reacts to signals; driver, HTTP client, or database behavior still needs to be tested at the integration layer.

### 7. Using PublisherProbe to Verify Which Branch Was Chosen

Some pipelines have a fallback branch or a branch invoked only under specific conditions. Checking only the output value is sometimes insufficient to prove that the desired branch was actually subscribed to. `PublisherProbe` lets you observe subscription, requests, and cancellation on a wrapped Publisher.

~~~java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

PublisherProbe<String> fallback =
    PublisherProbe.of(Mono.just("cached value"));

Mono<String> result =
    remoteClient.fetch()
        .onErrorResume(error -> fallback.mono());

StepVerifier.create(result)
    .expectNext("cached value")
    .verifyComplete();

fallback.assertWasSubscribed();
fallback.assertWasRequested();
~~~

The example assumes `remoteClient.fetch()` emits an error. The test verifies that the fallback was subscribed to and received demand. If the remote call succeeds, the fallback should not be subscribed to; in that case, `assertWasNotSubscribed()` can verify the unchosen branch.

`PublisherProbe` is especially useful for `switchIfEmpty`, `onErrorResume`, and conditional branches. It checks the actual execution path of the pipeline without adding mutable counters to production code.

### 8. Testing Time with Virtual Time

Operators like `delay`, `interval`, `timeout`, and `retry` with backoff can make tests slow if waiting on the real clock. `StepVerifier.withVirtualTime` lets you advance simulated time:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
~~~

The pipeline must be created inside the supplier passed to `withVirtualTime` so the virtual scheduler is installed before the time operators are assembled. If the Publisher is created before the supplier, an operator may have already captured the real scheduler.

Virtual time only controls operators that use a scheduler replaced by the test mechanism or a virtual scheduler passed directly. It does not fast-forward `Thread.sleep`, blocking I/O, or timers from a library outside Reactor. For business code reading the current time, inject `java.time.Clock` to control timestamps separately from the scheduler.

### 9. Component Testing: Service with Mocked Dependencies

Component testing focuses on a service or handler. External dependencies such as repositories and HTTP clients can be mocked so the test controls emitted values, errors, and completion timing.

Example of a service transforming an Order into an OrderView:

~~~java
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    Mono<OrderView> findView(String id) {
        return repository.findById(id)
            .map(order -> new OrderView(order.id(), order.status()));
    }
}
~~~

Testing with Mockito and StepVerifier:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Order order = new Order("42", "PAID");
OrderRepository repository = mock(OrderRepository.class);
when(repository.findById("42")).thenReturn(Mono.just(order));

OrderService service = new OrderService(repository);

StepVerifier.create(service.findView("42"))
    .expectNextMatches(view ->
        view.id().equals("42") && view.status().equals("PAID")
    )
    .verifyComplete();

verify(repository).findById("42");
~~~

The test verifies both the output data and that the service calls the right repository. Because Publishers are lazy, the repository call may only take effect upon subscription; StepVerifier creates the subscription to trigger the pipeline.

You should add cases where the repository returns `Mono.empty()`, emits an error, and recovers with a cache or fallback value. Each case should reflect a specific business rule.

### 10. Mocking Publishers Correctly

When mocking a reactive method, return a Publisher matching the contract:

| Dependency Behavior | Mock Return Value |
| --- | --- |
| Record found | `Mono.just(value)` |
| Not found | `Mono.empty()` |
| Failure | `Mono.error(exception)` |
| Multiple elements | `Flux.just(a, b)` or `Flux.fromIterable(values)` |
| No data and completes only | `Mono.empty()` or `Mono<Void>` depending on the contract |

Avoid returning `null` from a mock for a method whose contract returns a Publisher. `null` is not a reactive signal and usually causes a `NullPointerException` before the pipeline can emit `onError`.

Mocks should also not simulate too many Reactor internals. If the goal is to test transformation logic, use simple Publishers. If you need to control emission timing or verify cancellation, consider `TestPublisher` instead of spawning multiple threads and timers inside mocks.

### 11. Integration Testing: Verifying Real Boundaries

Integration tests verify that components work together across boundaries that mocks cannot fully simulate. For example:

- Do the controller and HTTP codecs serialize/deserialize properly?
- Do filters, security, and exception handlers work together properly?
- Do the R2DBC driver and database execute queries, transactions, and rollbacks properly?
- Does the pool acquire/return connections properly and time out under resource exhaustion?
- Does a client disconnect lead to actual cancellation and cleanup?

For WebFlux endpoints, `WebTestClient` verifies the HTTP contract:

~~~java
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient client =
    WebTestClient.bindToController(new OrderController(orderService))
        .build();

client.get()
    .uri("/orders/42")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.id").isEqualTo("42");
~~~

`bindToController` is suitable for testing basic controllers and mappings. When you need to verify filters, security, codecs, or application configuration, bind to the application context or start the server on a random port. Then the test covers more of the real configuration.

### 12. Integrating with a Real Database

Mocking a repository cannot prove that SQL, data type mappings, transaction managers, or R2DBC drivers work properly. For these contracts, use a real database in the test environment, typically via Testcontainers.

An integration test can follow these steps:

1. Start a database container with a version compatible with the deployment environment.
2. Configure `ConnectionFactory` and the connection pool pointing to the container.
3. Run the required migrations/schema.
4. Call the real service or endpoint to write and read data.
5. Verify the result, transaction rollback, and connection release.
6. Stop the container when finished.

Example configuration skeleton with PostgreSQL Testcontainers:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderRepositoryIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.r2dbc.url", () ->
            "r2dbc:postgresql://" + database.getHost() + ":"
                + database.getFirstMappedPort() + "/"
                + database.getDatabaseName()
        );
        registry.add("spring.r2dbc.username", database::getUsername);
        registry.add("spring.r2dbc.password", database::getPassword);
    }

    @Test
    void savesAndLoadsOrder() {
        // Call the real repository/service and verify with StepVerifier.
    }
}
~~~

This is an illustrative skeleton; the project needs the corresponding Testcontainers dependencies, R2DBC driver configuration, and migrations. Do not mock the parts intended to prove real database SQL or transaction behavior.

### 13. Distinguishing Integration Tests from End-to-End Tests

Integration tests usually focus on a single boundary or group of components, such as service + repository + database. End-to-end tests traverse nearly the entire system from the UI or HTTP entry point down to critical dependencies.

| Test Type | Goal | Typical Scope |
| --- | --- | --- |
| Unit/operator | Verify local rules | One pipeline or class |
| Component | Verify coordination within one component | Service + mock/fake dependencies |
| Integration | Verify contracts between real components | WebFlux + database, repository + driver |
| End-to-end | Verify business flows across the system | HTTP entry point down to database/broker/dependent services |

End-to-end tests are valuable for critical business flows, but are often slow and sensitive to the environment. Keep their count modest, while testing most error branches and edge cases at the operator or component layer.

### 14. Avoiding Non-Deterministic Reactive Tests

A non-deterministic (flaky) test may intermittently pass or fail due to threads, timing, or shared resources. Common causes:

| Cause | Why It Causes Flakiness | How to Handle It |
| --- | --- | --- |
| Using `Thread.sleep` to wait for signals | Depends on machine load and thread scheduling | Use `StepVerifier` and virtual time |
| Calling `subscribe()` manually in a test and asserting immediately | The test does not wait for the terminal signal | Use `StepVerifier.verify...()` |
| Using a shared scheduler with leaked state | Tests interfere with each other | Inject a dedicated scheduler and dispose it when done |
| Using a shared database without data isolation | Parallel tests can collide | Use isolated data, transactions, or separate containers |
| Mock returning `null` | Violates the Publisher contract | Return `Mono.empty()`, `Mono.error()`, or an appropriate Flux |
| Checking values only, ignoring the terminal signal | An error can happen after the last element | Verify `verifyComplete()` or `expectError...()` |
| Not checking cancellation/cleanup | Resources can leak after the test | Verify hooks or closed resources |

Do not use long timeouts to hide hanging tests. Identify which source failed to emit a terminal signal, which scheduler is not controlled, or which resource was not released.

### 15. Organizing the Test Suite by Contract

A maintainable test suite should name tests after the business behavior and signals being verified. For example:

- `returnsOrderWhenRepositoryFindsOne`
- `completesEmptyWhenOrderDoesNotExist`
- `mapsDatabaseFailureToServiceError`
- `usesCacheWhenRemoteLookupFails`
- `cancelsEventSourceWhenClientStopsConsuming`
- `rollsBackOrderWhenInventoryReservationFails`

Test names describe observable behavior rather than internal operator names. When the implementation changes from `flatMap` to `concatMap` while the business contract remains intact, the test stays meaningful.

Fixtures and helpers should be separated by scope. Test helpers for `StepVerifier` should not hide the elements or terminal signals under test. For integration tests, create data with unique keys and clean up explicitly so tests can be re-run independently.

### 16. Workflow for Choosing a Test Layer

When adding a reactive feature, ask these questions in order:

1. Which rule involves only an operator or small pipeline? Test it with `StepVerifier`.
2. Does the source need per-signal control or does a fallback branch need observation? Use `TestPublisher` or `PublisherProbe`.
3. Does the service coordinate dependencies, errors, and empty results properly? Write component tests with mock/fake Publishers.
4. Which behavior depends on drivers, transactions, codecs, or server configuration? Write integration tests with real components.
5. Which critical business flow needs verification across the system? Add a small number of end-to-end tests.
6. Are there timers, schedulers, demand, or cancellations that need dedicated checks?
7. Does the test verify terminal signals and cleanup rather than checking values alone?

In the REACTIVE_PROGRAMMING module, test layering helps verify pipelines from operator semantics up to application behavior. `StepVerifier` verifies signal contracts; `TestPublisher` and `PublisherProbe` control sources and branches; mocks/fakes verify service coordination; and `WebTestClient` and database containers verify integration boundaries. Choosing the right layer for each question keeps the test suite fast, easy to diagnose, and protective of commitments around data, errors, backpressure, and subscription lifecycles.
