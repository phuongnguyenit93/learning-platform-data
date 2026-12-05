# Verifying publications

In Spring Modulith, a module can publish an application event to signal that a business change occurred. Another module registers a listener to react to that event. When testing, merely confirming that the producer method ran is not enough: you need to know whether the event was published at the right time, whether the intended listener received it, whether the listener's behavior completed, and whether the publication was tracked properly.

Spring Modulith provides `Scenario` for writing event-flow tests: trigger an action or publish an event, wait for a follow-up event or an application state change, and verify the result. Combining `Scenario` with `@ApplicationModuleTest` tests publications inside a clearly scoped module context. For tests that inspect emitted events, `PublishedEvents` lets you query the events recorded during the test.

Within `SPRING_MODULITH_APPLICATION_EVENTS`, verifying publications also requires distinguishing internal listener publications from broker externalization, and distinguishing event publication from successful listener processing. The Event Publication Registry tracks the lifecycle of listener publications; it does not on its own prove that all downstream consumer business logic succeeded.

## Objectives

After this article, you will be able to:

- Determine whether a publication needs verification at the producer, listener, or externalization boundary.
- Use `@ApplicationModuleTest` and `Scenario` to test asynchronous event flows.
- Wait for follow-up events or state changes instead of fixed sleeps.
- Verify published events with `PublishedEvents`.
- Test `AFTER_COMMIT` semantics and behavior on transaction rollback.
- Distinguish event publication, listener invocation, and publication completion marking.
- Test multiple listeners, duplicate events, listener failures, and publication recovery.
- Define appropriate test scopes for the Event Publication Registry and broker externalization.

## 1. Publications span multiple stages

Calling `ApplicationEventPublisher.publishEvent(event)` is only the start of the flow. Depending on how listeners are configured, Spring may invoke listeners synchronously on the publishing thread or hand work off asynchronously. A listener may update a database, emit a follow-up event, or call an external service.

A typical flow:

1. The producer mutates business data and publishes an event.
2. Spring dispatches the event to listeners with compatible types.
3. Each listener executes the behavior owned by its module.
4. A listener may emit a resulting event for another module to process next.
5. The Event Publication Registry records publications to listeners and each publication's completion status if the registry is configured.
6. If the event is externalized, an adapter sends the payload to the broker according to transport configuration.

```mermaid
flowchart TD
    A[Producer mutates business data] --> B[ApplicationEventPublisher]
    B --> C[Event is published]
    C --> D[Listener A]
    C --> E[Listener B]
    D --> F[Behavior A completes]
    E --> G[Behavior B completes]
    D --> H[Resulting event if any]
    C --> I[Event Publication Registry]
    H --> J[Next listener]
    C --> K[Externalization if selected]
    K --> L[Broker adapter]
```

These stages answer different questions. A producer can publish an event successfully while a listener fails. Listener A may finish while Listener B is still processing. The externalizer may send a message to the broker successfully before an external consumer receives or handles it. Tests must choose the right stage as evidence for the expected outcome.

## 2. Choosing the type of publication test

Not every test needs to boot the whole application. Choose scope by question:

| Goal | Appropriate testing approach |
|---|---|
| Producer emits the right event type and payload | Unit test or `PublishedEvents` in a module test |
| Listener performs the right behavior after an event | `@ApplicationModuleTest` and `Scenario` |
| Listener runs only after transaction commit | Integration test with real transactions and `Scenario` |
| Rollback does not trigger `AFTER_COMMIT` listeners | Transaction rollback test asserting no side effects |
| Multiple modules collaborate via events | Module integration test with appropriate bootstrap mode |
| Publications are tracked and recovered | Test with a persistent Event Publication Registry |
| Message is delivered to the broker | Adapter integration test with a real broker or Testcontainers |

Unit tests fit checking event construction logic and payloads. Spring-context tests fit verifying listener registration, transactions, and asynchronous execution. Broker integration tests must verify topology, serialization, and acknowledgements; mocking the publisher does not prove the broker actually received the message.

## 3. Using `@ApplicationModuleTest` with `Scenario`

`@ApplicationModuleTest` bootstraps the module under test and its dependencies according to the bootstrap mode. `Scenario` provides a DSL to describe a flow: publish an event or trigger an action, wait for another event or state change, and verify the result.

Example where module `orders` publishes `OrderCompleted`, and a listener in module `inventory` emits `InventoryUpdated` after updating a projection:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired
    Scenario scenario;

    @Test
    void publishesInventoryUpdateAfterOrderCompletion() {
        var orderId = OrderId.of("order-42");

        scenario.publish(new OrderCompleted(orderId))
            .andWaitForEventOfType(InventoryUpdated.class)
            .toArrive()
            .andVerify(event ->
                assertThat(event.orderId()).isEqualTo(orderId)
            );
    }
}
```

The example assumes `orders` can bootstrap the required listener via the dependency graph and `InventoryUpdated` is the resulting event emitted by that listener. API names and domain types are illustrative; adhere to your application's actual packages and contracts. If the listener lives in another module, pick a bootstrap mode that includes that module or place the test in the appropriate module.

`Scenario` lets tests wait for asynchronous events instead of assuming listeners ran as soon as `publishEvent` returned. Bounded waiting fails tests clearly if an event never arrives, while avoiding fixed `Thread.sleep` calls that make suites flaky and slow.

## 4. Triggering an action instead of publishing an event directly

When you want to verify actual producer behavior, have the test call the module's public API. That API updates business state and publishes events just as in production.

```java
@ApplicationModuleTest
class OrderCompletionScenarioTests {

    @Autowired
    Scenario scenario;

    @Autowired
    OrderManagement orders;

    @Test
    void completingOrderTriggersInventoryUpdate() {
        var order = OrderTestData.confirmedOrder();

        scenario.stimulate(() -> orders.complete(order.id()))
            .andWaitForEventOfType(InventoryUpdated.class)
            .toArrive()
            .andVerify(event ->
                assertThat(event.orderId()).isEqualTo(order.id())
            );
    }
}
```

`stimulate` fits when an application action must run before waiting for an event. It lets a test cover both producer and listener in one scenario. Fixture data must be in a valid state and created in the context/database used by the test.

Using `scenario.publish(event)` starts from a ready-made event and focuses on consumer reaction. Using `scenario.stimulate(...)` starts from a business action and covers the path up to publication. Choose the starting point based on the scope under verification, avoiding an overly broad test checking unrelated responsibilities.

## 5. Waiting for state changes when there is no resulting event

Not every listener emits a follow-up event. A listener may update a projection, write an audit log, or change repository state. `Scenario` supports waiting for an observable state to change and then verifying that value.

```java
@ApplicationModuleTest
class OrderProjectionScenarioTests {

    @Autowired
    Scenario scenario;

    @Autowired
    OrderProjectionRepository projections;

    @Test
    void updatesProjectionAfterCompletion() {
        var orderId = OrderId.of("order-42");

        scenario.publish(new OrderCompleted(orderId))
            .andWaitForStateChange(() -> projections.findByOrderId(orderId))
            .andVerify(result ->
                assertThat(result)
                    .isPresent()
                    .get()
                    .extracting(OrderProjection::status)
                    .isEqualTo(OrderStatus.COMPLETED)
            );
    }
}
```

The wait should observe a value that changes unambiguously and has a timeout. Avoid suppliers returning a constantly changing value such as the current timestamp; that can cause the test to finish even before the listener performs the intended work. Best practice is observing concrete domain or projection state.

If the initial state already satisfies the condition, adjust the fixture so the wait genuinely observes a transition. Otherwise, the test may pass before the listener runs and fail to prove the publication caused the side effect.

## 6. Verifying published events with `PublishedEvents`

In some tests, what needs checking is that the producer emitted the right event with the right data, without necessarily waiting for consumer processing. Spring Modulith provides `PublishedEvents` to query events published within the test scope.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderEventContractTests {

    @Autowired
    OrderManagement orders;

    @Test
    void publishesOrderCreatedEvent(PublishedEvents events) {
        var order = orders.create(new CreateOrderCommand("SKU-42", 2));

        var published = events.ofType(OrderCreated.class);

        assertThat(published)
            .anySatisfy(event ->
                assertThat(event.orderId()).isEqualTo(order.id())
            );
    }
}
```

`PublishedEvents` focuses on events published during the test. It does not prove that async listeners finished, that listener transactions committed, or that publications in the registry were marked completed. When those outcomes need verification, combine with `Scenario`, repository assertions, or dedicated registry tests.

When asserting event counts or payloads, filter by the exact event type and the scenario's identifying data. If the test context is reused, ensure the event recording mechanism is scoped to the test lifecycle so events from other scenarios do not skew assertions.

## 7. Testing that listeners run only after commit

`@ApplicationModuleListener` combines asynchronous listeners with transaction-bound semantics, typically running after the publishing transaction commits successfully. This prevents listeners from acting on data whose source transaction ultimately rolls back.

A test should distinguish two cases:

- Transaction commits: the listener is allowed to run and side effects appear.
- Transaction rolls back: `AFTER_COMMIT` listeners must not run for that publication.

Example testing the commit branch:

```java
@ApplicationModuleTest
class AfterCommitPublicationTests {

    @Autowired
    OrderManagement orders;

    @Autowired
    OrderProjectionRepository projections;

    @Test
    void appliesProjectionAfterCommit() {
        var order = orders.createAndCommit(new CreateOrderCommand("SKU-42", 1));

        org.awaitility.Awaitility.await()
            .atMost(java.time.Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(projections.findByOrderId(order.id())).isPresent()
            );
    }
}
```

This example assumes `createAndCommit` is invoked through a transaction proxy and commits before assertions wait on the listener. If the test method itself runs in an uncommitted transaction, `AFTER_COMMIT` listeners may not have triggered when assertions execute. Test transaction configuration must reflect the application's actual commit boundaries.

For rollback, use a dedicated test service that publishes inside a transaction and explicitly rolls back. Then verify the listener's side effects do not appear. Do not simply call `publishEvent` outside a transaction and draw conclusions about `AFTER_COMMIT` semantics; without an active transaction, behavior can differ from the case under test.

## 8. Testing multiple listeners receiving the same event

A single event may interest multiple modules. Each listener has its own publication and processing outcome. Tests should verify each responsibility rather than checking just one representative side effect.

For example, `OrderConfirmed` is used by the inventory module to reserve stock and by the notifications module to create a notification:

```java
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.ALL_DEPENDENCIES
)
class OrderFanOutScenarioTests {

    @Autowired
    Scenario scenario;

    @Autowired
    InventoryReservationRepository reservations;

    @Autowired
    NotificationRepository notifications;

    @Test
    void notifiesAllRelevantModules() {
        var orderId = OrderId.of("order-42");

        scenario.publish(new OrderConfirmed(orderId))
            .andWaitForStateChange(() ->
                new FanOutState(
                    reservations.existsFor(orderId),
                    notifications.existsFor(orderId)
                )
            )
            .andVerify(state -> {
                assertThat(state.inventoryReserved()).isTrue();
                assertThat(state.notificationCreated()).isTrue();
            });
    }
}
```

`FanOutState` is an application-defined test record. The test must bootstrap the participating listener modules; `ALL_DEPENDENCIES` is only appropriate if those modules lie in the dependency closure of the module under test. Otherwise, split into per-module tests or design a clear test context rather than forcing a module to depend on unrelated modules.

Do not assume a completion order among independent listeners. If business rules require one listener to run only after another finishes, model that relationship via a resulting event or process manager and test the ordering against that contract.

## 9. Testing listener failures and incomplete publications

With a persistent Event Publication Registry, publications to listeners are recorded and only marked completed when the listener finishes according to the configured semantics. If a listener throws an exception that is not handled inside the listener, the publication can remain incomplete for recovery.

A failure test should verify:

1. The event was published and a publication was created for the listener under test.
2. The listener was actually invoked and failed according to the scenario.
3. The publication is not falsely marked completed.
4. Once the root cause is removed, resubmission can re-run the listener.
5. Business effects are not duplicated if the first attempt created a partial side effect before failing.

Do not merely check that an exception was logged and treat that as proof the registry works. Configure the registry with an appropriate store and observe publication state through public APIs or repositories provided by your Spring Modulith version. Avoid coupling directly to internal table names or implementation schemas unless they are part of a published contract.

`IncompleteEventPublications` provides capabilities to find and resubmit incomplete publications. In recovery tests, verify end-to-end behavior: the listener fails, the publication remains incomplete, then resubmission runs and the listener completes. Use bounded waits and an isolated test store so publications from other tests do not interfere.

If a listener catches an exception and returns normally, the registry may treat the listener as completed. This can be the right behavior when the listener intentionally persisted the failure to a dead-letter handler; however, if the publication should be retried, the exception must propagate according to policy.

## 10. Distinguishing event publication from externalization

An event can be published internally while simultaneously being selected for externalization. Testing internal publication verifies events and listeners in the application context; testing externalization verifies payloads are mapped and sent through an adapter.

| What to verify | Test evidence |
|---|---|
| Producer emits the right application event | `PublishedEvents` or `Scenario.publish/stimulate` |
| Internal listener is triggered | Side effects or resulting events via `Scenario` |
| Listener runs only after commit | Transaction integration test |
| Publication is tracked | Persistent Event Publication Registry |
| Externalizer sends the right payload | Adapter test and broker integration test |
| Broker receives message | Broker confirm/consume in broker tests |
| External consumer completes processing | Acknowledgement or business state from consumer |

Mocking `KafkaTemplate`, `RabbitTemplate`, or a transport publisher can verify the adapter calls the expected API with the right target and payload. It does not prove the broker stored the message, the routing key matched a binding, or the consumer processed it. When those factors are in scope, use a real broker or Testcontainers.

## 11. Testing events that must not be published

Some rules require a producer not to emit an event when business preconditions are not met, such as an order rejected prior to confirmation. Tests should check both business state and the absence of the related event.

```java
@ApplicationModuleTest
class RejectedOrderPublicationTests {

    @Autowired
    OrderManagement orders;

    @Test
    void doesNotPublishConfirmationForRejectedOrder(PublishedEvents events) {
        orders.reject(new CreateOrderCommand("UNKNOWN-SKU", 1));

        assertThat(events.ofType(OrderConfirmed.class)).isEmpty();
    }
}
```

This example assumes `reject` does not publish `OrderConfirmed` and `PublishedEvents` records events only within the current test scope. With asynchronous listeners or potentially delayed events, do not use a brief wait and conclude with certainty that an event will never appear. Absence checks work best at synchronous producer boundaries; verifying the absence of async side effects requires final state, a bounded observation window, and an explicit contract.

## 12. Testing duplicate events and idempotency

Events can be redelivered when a listener fails, a publication is resubmitted, or a broker redelivers a message. Tests should publish the same event ID multiple times and verify that the listener does not duplicate business effects.

```java
@ApplicationModuleTest
class DuplicatePublicationTests {

    @Autowired
    Scenario scenario;

    @Autowired
    InventoryReservationRepository reservations;

    @Test
    void handlesDuplicateEventIdIdempotently() {
        var event = new OrderConfirmed(
            EventId.of("event-100"),
            OrderId.of("order-42")
        );

        scenario.publish(event)
            .andWaitForStateChange(() ->
                reservations.countFor(event.orderId())
            )
            .andVerify(count -> assertThat(count).isEqualTo(1));

        scenario.publish(event)
            .andWaitForStateChange(() ->
                reservations.countFor(event.orderId())
            )
            .andVerify(count -> assertThat(count).isEqualTo(1));
    }
}
```

The test must ensure both publications are actually processed and the listener uses the event ID as an idempotency key backed by a unique constraint or equivalent mechanism. Simply asserting the reservation count after the first delivery does not prove the second delivery ran; if needed, also verify an invocation counter or deduplication record.

## 13. Using isolated fixtures and contexts

Publication tests can be affected by events from other tests if contexts, databases, or event recorders are shared without proper resets. Each test should create its own event IDs and business IDs, and clean up data or use suitable transaction fixtures.

Guidelines:

- Use unique identifiers for events and aggregates in each scenario.
- Never depend on test execution order.
- Avoid mutable singletons acting as shared event recorders across tests.
- Set explicit timeouts for asynchronous events.
- Use only the bootstrap mode required, minimizing out-of-scope beans and listeners.
- When testing the registry, use a test-dedicated database/store.
- Ensure tests do not leave incomplete publications behind to pollute subsequent tests.

With `@ApplicationModuleTest`, choosing `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` controls which modules are bootstrapped. Producer tests may only need the module owning the event; listener tests need the module containing the listener; fan-out tests need the participating modules. Context scope should mirror the actual dependency graph.

## 14. Common pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Asserting only that producer method didn't error | Does not prove the event was published | Use `PublishedEvents` or `Scenario` |
| Asserting immediately after async publish | Listener may not have run yet | Wait for event or state change with `Scenario` |
| Using fixed `Thread.sleep` | Slow and flaky tests | Use Awaitility or Scenario timeouts |
| Confusing event published with listener completed | Wrong conclusions about business state | Assert side effects or resulting events |
| Confusing registry completion with external consumer finished | Misses broker/consumer failures | Test each stage independently |
| Testing rollback without real transactions | Does not prove `AFTER_COMMIT` | Use transaction tests with explicit commit/rollback |
| Omitting registry persistence in failure tests | Cannot verify recovery after restart | Use a real registry store and integration tests |
| Listener swallowing exceptions in failure tests | Publication may be marked completed | Define terminal error handling explicitly or let exceptions propagate |
| Testing multiple modules without matching dependency graph | Missing beans or wrong dependencies in context | Pick appropriate bootstrap mode and test package |
| Failing to test idempotency on resubmission | Retries create duplicate side effects | Republish the same event ID and assert a single effect |

## 15. Publication verification workflow

```mermaid
flowchart TD
    A[Identify publication to verify] --> B{Testing producer or listener?}
    B -->|Producer| C[Stimulate action or call publish]
    B -->|Listener| D[Publish event in Scenario]
    C --> E[Verify event with PublishedEvents]
    D --> F[Wait for resulting event or state change]
    E --> G{Need transaction checks?}
    F --> G
    G -->|Yes| H[Test commit and rollback]
    G -->|No| I[Verify side effects]
    H --> J{Failures and recovery?}
    I --> J
    J -->|Yes| K[Verify incomplete registry, resubmit, and idempotency]
    J -->|No| L[Complete assertions]
    K --> L
    L --> M[If externalized, test adapter/broker separately]
```

Verifying publications requires identifying the exact evidence for each stage: the event was emitted, the listener reacted, the transaction committed, the publication completed, or the message reached the broker. Use `Scenario` to test asynchronous flows, `PublishedEvents` to verify emitted events, the Event Publication Registry to test incomplete publications and recovery, and broker integration tests when verifying externalization. This separation ensures tests conclude only what they genuinely observe.

## References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith — PublishedEvents API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
