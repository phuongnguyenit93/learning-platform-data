# Mocking the Event Publisher and Evidence Boundaries

## 1. One verify Call Does Not Prove the Entire Event Flow

In a Java unit test, we often see:

~~~java
verify(publisher).publishEvent(any(OrderPlaced.class));
~~~

This assertion has value: it confirms the code under test called `ApplicationEventPublisher.publishEvent(...)` on a **mock** with an `OrderPlaced` instance. However, it **does not** by itself prove that:

- Spring dispatched the event to any listener.
- An `@EventListener` or `@TransactionalEventListener` ran.
- The source transaction **committed** rather than rolled back.
- An `AFTER_COMMIT` listener executed after data became durable.
- An asynchronous `@ApplicationModuleListener` completed.
- The Event Publication Registry recorded or marked a publication complete.
- Kafka/RabbitMQ/HTTP received an integration event.
- An external system produced a single side effect without duplicating on retries.

That is the **evidence boundary** of mocking an event publisher: the test proves **publication intent** at the level of a Java method call, not the end-to-end event delivery and processing mechanism.

In Spring Modulith, this distinction is vital because an event can serve as a contract between application modules; publishing typically occurs inside a transaction, while receiving modules may process post-commit, asynchronously, and with potential retries. A test mocking the publisher observes **only one link in the chain**.

This lesson belongs to the **Mocks and Spies** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** course. The course aims to verify architectural boundaries with `ApplicationModules`, inter-module dependency rules, `@ApplicationModuleTest`, databases, events, and integrations, combining them into CI quality gates to prevent invalid dependencies and regressions.

### Learning Objectives

After this lesson, you will be able to:

1. State accurately what `verify(publisher).publishEvent(...)` **does and does not** prove.
2. Write unit tests using `@Mock ApplicationEventPublisher`, `ArgumentCaptor`, and Mockito verification to check type/payload/publication conditions.
3. Avoid the pitfall of the two overloads `publishEvent(Object)` and `publishEvent(ApplicationEvent)`.
4. Choose `@ApplicationModuleTest` + `PublishedEvents` instead of mocking the publisher when verifying events emitted **through real Spring infrastructure**.
5. Distinguish published events, transaction commits, post-commit listeners, the publication registry, and broker integration events.
6. Design **commit/rollback** tests with proper controls and avoid false assertions on `PublishedEvents`.
7. Use `@MockitoBean` at the right module/I/O boundaries without mocking the publisher to patch wiring/architecture issues.
8. Build test suites covering producers, receivers, contracts, persistence, retry/idempotency, and CI.

## 2. The Ladder of Evidence: Each Test Proves Only What It Observes

| Level | Tool/setup | What can be claimed | What is NOT yet proven |
| --- | --- | --- | --- |
| **1. Method invocation** | Unit test, `@Mock ApplicationEventPublisher`, `verify`. | SUT called the mock method the expected number of times/with expected arguments. | Spring event dispatch, DB, listeners, commits. |
| **2. Event published in Spring context** | `@ApplicationModuleTest` + `PublishedEvents`. | The real Spring publisher received the matching event. | Transaction committed, external module listeners processed it. |
| **3. Source commit/rollback** | Spring-managed service + real datasource, `TransactionTemplate` when needed. | Source data committed/rolled back per scenario. | Async listeners or brokers finished. |
| **4. Phased listener** | Real `@TransactionalEventListener(AFTER_COMMIT)` and a committing test. | Listener in context received event after commit; skipped on rollback. | External I/O succeeded and durable retries work. |
| **5. Publication lifecycle** | Spring Modulith Event Publication Registry with an appropriate store. | Per-target publication recorded/transitioned as expected. | Broker/provider produced exactly one business effect. |
| **6. Adapter/wire integration** | Test broker, fake HTTP server, Testcontainers, contract assertions. | Payload, routing, serialization/acks in the test environment. | The whole distributed system is always exactly-once. |
| **7. Business outcome** | Durable state, idempotency keys, provider evidence. | A specific business invariant held after retries/recovery. | Every failure mode outside test scope is proven. |

**No single annotation replaces all levels.** In a unit test, checking the publisher call is completely reasonable, provided the test name and claims do not overstate it. In a module integration test requiring real events, switch to the appropriate observation tool.

### 2.1. A Processing Flow Split Into Distinct Milestones

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders.OrderService
    participant DB as Orders Database
    participant Pub as ApplicationEventPublisher
    participant Rec as PublishedEvents
    participant Tx as Transaction manager
    participant Listener as AFTER_COMMIT listener
    participant GW as External gateway
    Client->>Orders: place(order)
    Orders->>DB: save(order)
    Orders->>Pub: publishEvent(OrderPlaced)
    Pub-->>Rec: Observe published event
    Orders-->>Tx: Method completes
    alt Transaction commits
        Tx->>DB: COMMIT
        Tx-->>Listener: AFTER_COMMIT callback
        Listener->>GW: Send / persist side effect
    else Transaction rolls back
        Tx->>DB: ROLLBACK
        Note over Listener,GW: AFTER_COMMIT callback is skipped
    end
~~~

This diagram simplifies Spring mechanics to clarify the milestones; synchronous `@EventListener` listeners can execute **immediately during `publishEvent`**. `AFTER_COMMIT` listeners wait for commit. The `PublishedEvents` observer must not be read as certifying every downstream step.

## 3. Spring's Event Publisher Has Two Overloads

`ApplicationEventPublisher` declares:

~~~java
void publishEvent(ApplicationEvent event);
void publishEvent(Object event);
~~~

Depending on the Spring Framework version, one overload may be implemented via a default method or equivalent mechanism, yet from Java's perspective **these are two candidate signatures at call sites**.

If the event is a plain record:

~~~java
public record OrderPlaced(UUID orderId) {}

publisher.publishEvent(new OrderPlaced(orderId));
~~~

Java selects **`publishEvent(Object)`**, because `OrderPlaced` does not extend `ApplicationEvent`. If an event subclasses `ApplicationEvent`, Java picks the more specific overload.

With Mockito, avoid overly ambiguous assertions:

~~~java
// Avoid when exact overload selection matters.
verify(publisher).publishEvent(any());
~~~

Generic `any()` can cause Java to pick the most specific overload via overload resolution rather than the overload production called, leading to confusing "Wanted but not invoked" failures.

Prefer a typed matcher:

~~~java
verify(publisher).publishEvent(any(OrderPlaced.class));
~~~

Or use `ArgumentCaptor<OrderPlaced>` and inspect the payload. For an `OrderPlaced` record, the parameter type passed to `publishEvent` is clearly `Object`. **Never use `any(ApplicationEvent.class)` to match record payloads that do not extend `ApplicationEvent`.**

### 3.1. The Publisher Is a Spring Abstraction, Not a Broker

`ApplicationEventPublisher` is merely Spring `ApplicationContext`'s **in-process application event publishing** interface. Calling it is not equivalent to:

- A Kafka record receiving an offset.
- An HTTP POST reaching an external service.
- An outbox row being committed.
- A consumer acknowledging delivery.

To externalize events, you need an **adapter/event externalization configuration** and a dedicated integration test verifying real transport or a test harness.

## 4. Architectural Example: orders Publishes Events, notifications Receives Them

Suppose a Spring Boot application has root package `com.example.shop` and two application modules `orders` and `notifications`:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── package-info.java
│   ├── events
│   │   ├── OrderPlaced.java
│   │   └── package-info.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── notifications
    ├── package-info.java
    ├── OrderNotificationListener.java
    └── NotificationGateway.java
~~~

Design goals:

1. The `orders` module handles order placement commands, persistence, and publishing `OrderPlaced`.
2. The `notifications` module depends on the **published event API** of `orders`, without injecting `OrderRepository` or internal `OrderService`.
3. The `notifications` module listens post-commit and sends notifications via a gateway under its own responsibility.
4. Unit tests of `OrderService` may mock the publisher; module tests of `orders` **do not mock the publisher**.
5. Listener tests in `notifications` or integration tests use real event infrastructure, and may mock **`NotificationGateway`** when isolating I/O.

~~~mermaid
flowchart LR
    OT["orders.OrderService"] --> OR["orders.internal.OrderRepository"]
    OT --> PUB["ApplicationEventPublisher"]
    PUB --> EV["orders.events.OrderPlaced"]
    EV --> NL["notifications.OrderNotificationListener"]
    NL --> NG["notifications.NotificationGateway"]
    MT["Unit test orders"] -. "mock publisher" .-> PUB
    IT["@ApplicationModuleTest orders"] --> OT
    IT --> PE["PublishedEvents"]
~~~

## 5. Publishing Events as an Intentional Module API

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(occurredAt);
    }
}
~~~

The event is an immutable record carrying only necessary data. Never put `OrderEntity`, JPA proxies, or internal repositories into event payloads just to make unit test verification easy.

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

In an application with module root package `com.example.shop.orders`, the `events` named interface exposes the event package to consumers. If consumers should depend only on events:

File `notifications/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events")
package com.example.shop.notifications;
~~~

Thus `notifications` can consume `OrderPlaced` via the exposed API, while being forbidden from directly using `orders.internal.OrderRepository`.

**The producer module does not depend on listeners:** `orders` imports only the event class it owns and `ApplicationEventPublisher`. Producer `STANDALONE` tests do not need mock listeners from receiving modules.

## 6. Real Entity and Repository of the orders Module

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.Objects;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;
    private UUID customerId;

    protected OrderEntity() {} // For JPA.

    public OrderEntity(UUID id, UUID customerId) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
    }

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

This is the persistence layer of the **`orders` module**. In pure unit tests, we can mock the repository. In `@ApplicationModuleTest` needing real data verification, we must use the real repository/datasource.

## 7. Real OrderService and Two Paths: Commit vs. Rollback

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId, UUID customerId) {
        saveAndPublish(orderId, customerId);
    }

    @Transactional
    public void placeAndFail(UUID orderId, UUID customerId) {
        saveAndPublish(orderId, customerId);

        // Failure after save and publish, before the outer transaction commits.
        throw new IllegalStateException("Simulated rollback");
    }

    private void saveAndPublish(UUID orderId, UUID customerId) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");

        orders.save(new OrderEntity(orderId, customerId));
        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId,
                customerId, Instant.now()));
    }
}
~~~

**Note:** both public methods have `@Transactional` and are invoked **through the Spring-managed proxy bean** in module tests. The private `saveAndPublish` helper executes once the public method's transaction has started. If a unit test constructs `new OrderService(...)`, there is no proxy; `@Transactional` does not start a transaction.

`placeAndFail` exists **solely to illustrate rollback**. In production code, never create a public endpoint that intentionally throws just to enable tests; test genuine business failure scenarios or use appropriate fixtures.

## 8. Unit Test: Mocking the Publisher to Verify Publication Intent

When only protecting `OrderService` orchestration, a unit test needs no Spring context:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class OrderPublisherUnitTests {

    @Mock OrderRepository repository;
    @Mock ApplicationEventPublisher publisher;

    @Test
    void asksPublisherToPublishOrderPlacedWithCorrectPayload() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        var service = new OrderService(repository, publisher);

        service.place(orderId, customerId);

        ArgumentCaptor<OrderPlaced> captor =
                ArgumentCaptor.forClass(OrderPlaced.class);

        // For the OrderPlaced record, Java resolves publishEvent(Object).
        verify(publisher).publishEvent(captor.capture());

        OrderPlaced event = captor.getValue();
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.customerId()).isEqualTo(customerId);
        assertThat(event.eventId()).isNotNull();
        assertThat(event.occurredAt()).isNotNull();
    }
}
~~~

This test has value: if the service emits the wrong `orderId` or forgets to call the publisher, it fails. Yet in this test:

- `OrderRepository` is a mock, so `save` does not write to a JPA database.
- `ApplicationEventPublisher` is a mock, so no real Spring event dispatch happens.
- `@Transactional` on the service **has no effect** because it was instantiated with `new`.
- No external module listeners, event registry, or brokers are configured.

**The test name should say `asksPublisherToPublish...` rather than `deliversEventToNotifications...`** because that is all that is genuinely verified.

### 8.1. Checking That the Repository Was Also Asked to Save

If the unit test wants to confirm orchestration performs both save and publish:

~~~java
verify(repository).save(any(OrderEntity.class));
verify(publisher).publishEvent(any(OrderPlaced.class));
~~~

Import `OrderEntity` and `ArgumentMatchers.any`. Even when both calls occur, the test still **does not prove data committed**. Do not use `InOrder(repository, publisher)` if method call order is not contractual; and if you need to prove **publish only after commit**, `InOrder` across two mocks is not enough either.

### 8.2. Counting Invocations Within Unit Test Scope

~~~java
verify(publisher, times(1))
        .publishEvent(any(OrderPlaced.class));
~~~

In Mockito, `verify(publisher).publishEvent(...)` already defaults to `times(1)` for matching method/arguments. That **does not forbid** the publisher from receiving another event type or another `OrderPlaced` for a different order if unchecked.

If the business contract requires exactly one `OrderPlaced` per command, use an event captor and specific assertions. Never infer "exactly-once message delivery to all consumers" from a `times(1)` check in one process.

## 9. Invalid Branch Unit Test: No Event Published

Because the service validates `orderId` and `customerId` before saving/publishing, you can write:

~~~java
@Test
void invalidOrderIdDoesNotUseRepositoryOrPublisher() {
    var service = new OrderService(repository, publisher);
    UUID customerId = UUID.randomUUID();

    assertThatThrownBy(() -> service.place(null, customerId))
            .isInstanceOf(NullPointerException.class)
            .hasMessage("orderId");

    verifyNoInteractions(repository, publisher);
}
~~~

Add this snippet to `OrderPublisherUnitTests`, with static imports:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verifyNoInteractions;
~~~

**This is a genuine negative contract:** invalid data must be rejected before any side effects. `verifyNoInteractions` only asserts no method invocations hit **those two mocks** at the moment of assertion; it says nothing about HTTP clients, DBs, or listeners absent from the unit test.

If code changes to validate after `repository.save`, this test catches the unwanted behavior. If the contract places validation at an outer API layer instead, test it at the right layer so you do not force a responsibility onto the service that it was not assigned.

## 10. When the Mock Publisher Throws an Exception

`publishEvent(...)` is a `void` method, so use `doThrow` to simulate it throwing:

~~~java
@Test
void publisherFailurePropagatesFromService() {
    var service = new OrderService(repository, publisher);
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    doThrow(new IllegalStateException("Simulated publisher failure"))
            .when(publisher)
            .publishEvent(any(OrderPlaced.class));

    assertThatThrownBy(() ->
            service.place(orderId, customerId))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Simulated publisher failure");

    verify(repository).save(any(OrderEntity.class));
}
~~~

Add static imports `Mockito.doThrow`, `Mockito.any`, `assertThatThrownBy`, and import `OrderEntity` as above. You **cannot** write `when(publisher.publishEvent(...))` because the method returns `void`.

What this test proves:

1. The service does not catch/swallow `IllegalStateException` from the mock publisher.
2. `save` on the mock repository ran before the mock publisher threw.

What it **does not prove**:

- Database rollback when event publishing fails (no real database/transaction).
- Which phase a real listener might throw that exception in.
- Whether Spring attempted a durable publication write or how retries behave.

In Spring, a **synchronous `@EventListener`** can throw immediately while `publishEvent` runs; `AFTER_COMMIT` listeners and `@ApplicationModuleListener`s have different timing and lifecycles. A mock throwing directly inside `publishEvent` **does not faithfully simulate all of those mechanisms**.

## 11. Anti-Pattern: Mocking the Publisher in a Module Integration Test

When the goal is proving `OrderPlaced` is emitted through real Spring infrastructure, the following setup is an unsuitable choice:

~~~java
@ApplicationModuleTest
class OrderEventTests {

    @MockitoBean
    ApplicationEventPublisher publisher;

    @Autowired OrderService service;

    @Test
    void looksLikeAnEventTest() {
        service.place(UUID.randomUUID(), UUID.randomUUID());
        verify(publisher).publishEvent(any(OrderPlaced.class));
    }
}
~~~

This is an **anti-pattern example**, not a recommended module test. `@MockitoBean` replaces/adds a mock in the Spring context; how Spring resolves `ApplicationEventPublisher` also involves special `ApplicationContext` dependencies, so do not rely on this setup as a general verification pattern across versions/contexts.

Even if `OrderService` injects the mock and the test passes, it proves only that **the bean called the mock**. Event infrastructure may be bypassed, `PublishedEvents` can no longer observe the real emission path, listeners do not run, and the registry is untested.

**Fix:** remove the mock publisher, run real `OrderService` inside `@ApplicationModuleTest`, and use `PublishedEvents` for the producer; mock **cross-module collaborators or I/O ports** if the test needs to isolate other behavior.

### 11.1. No Need to Mock External Module Listeners

`orders` only publishes `OrderPlaced`. In `@ApplicationModuleTest(STANDALONE)` under `orders`, listener beans in `notifications` are normally not bootstrapped. Thus there is no reason to declare `@MockitoBean NotificationListener` to "keep the test independent."

When you want to test the listener, write **tests in the `notifications` module** or an integration test loading both modules and real event infrastructure.

## 12. @ApplicationModuleTest + PublishedEvents: Stronger Evidence

A module test for `orders` can keep the service, JPA repository, and publisher real:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationModuleTests {

    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    @Test
    void persistsOrderAndPublishesEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        service.place(orderId, customerId);

        assertThat(repository.findById(orderId))
                .get()
                .satisfies(order ->
                        assertThat(order.getCustomerId())
                                .isEqualTo(customerId));

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.customerId()).isEqualTo(customerId);
                    assertThat(event.eventId()).isNotNull();
                    assertThat(event.occurredAt()).isNotNull();
                });
    }
}
~~~

Prerequisites: the project has Spring Modulith test support, Spring Data JPA, a test datasource, a transaction manager, and matching schema. Place the test class in the `orders` package so Spring Modulith determines the scope. Omit `@Transactional` on the test class if you need the service to **commit its own transaction** and also test post-commit listeners.

**Evidence obtained:**

- Real `OrderService` and `OrderRepository` run inside a module-scoped Spring context.
- Order data can be queried via JPA after the service call.
- `PublishedEvents` observes the event emitted via the real publisher.
- The event has the right type, `orderId`/`customerId`, and required metadata.

**Evidence not yet obtained:** whether the `notifications` listener received it, the registry marked it completed, a broker received it, or the customer received a notification. `STANDALONE` intentionally excludes other modules from the context.

### 12.1. Avoid Asserting Across All Context Events

Avoid:

~~~java
assertThat(events.ofType(OrderPlaced.class)).hasSize(1);
~~~

if the test environment has other flows generating `OrderPlaced` independently. When testing a single command, filter by **its unique order ID**:

~~~java
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, orderId))
        .hasSize(1);
~~~

This reduces noise from fixtures, other listener tests, or auxiliary events. Still, each test must manage its own transactions, context, and data isolation properly.

## 13. Rollback Case: publishEvent Was Called, Yet AFTER_COMMIT Does Not Run

A dangerous misconception:

> "If a transaction rolls back, the event was never published, so `PublishedEvents` must be empty."

In our example service:

~~~java
@Transactional
public void placeAndFail(UUID orderId, UUID customerId) {
    saveAndPublish(orderId, customerId);
    throw new IllegalStateException("Simulated rollback");
}
~~~

`publisher.publishEvent(new OrderPlaced(...))` was **called before the exception was thrown**. Rolling back afterward cannot "erase" the Java call that already occurred. Thus:

- A Mockito mock publisher can record an invocation even when the transaction rolls back.
- `PublishedEvents` may already have recorded the event published in the context.
- Database writes in the source transaction are rolled back (assuming no independent transaction intervened).
- `@TransactionalEventListener(AFTER_COMMIT)` listeners do not execute for that transaction.
- Synchronous `@EventListener` listeners may **already have run** during publish; if they sent HTTP requests/emails immediately, a DB rollback does not undo external side effects.

### 13.1. Three Claims to Check Separately

| Claim | Post-publish rollback scenario | Tool |
| --- | --- | --- |
| Was `publishEvent` ever called? | **Yes**, per the example code. | Unit `verify` or `PublishedEvents` observing the publish call. |
| Did order data commit? | **No** if Spring transaction rollback works properly. | Query repository/datasource after transaction. |
| Did `AFTER_COMMIT` listeners run? | **No** for the rolled-back transaction. | Listener probe/integration test with a committing positive control. |

Do not use a single `verify(publisher)` assertion to infer all three claims. In particular, **never assert `PublishedEvents.isEmpty()` solely because of rollback** when the code published the event before failing.

### 13.2. Testing Rollback with a Real Database

Add to `OrderPublicationModuleTests`:

~~~java
@Test
void rolledBackOrderDoesNotPersist(
        PublishedEvents publishedEvents) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    assertThatThrownBy(() ->
            service.placeAndFail(orderId, customerId))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Simulated rollback");

    assertThat(repository.existsById(orderId)).isFalse();

    // DO NOT infer the event was never published.
    // publishedEvents may still see OrderPlaced for this orderId.
    // AFTER_COMMIT callbacks must be tested with a real listener.
}
~~~

Add static import `assertThatThrownBy`. The `publishedEvents` parameter is shown as a reminder about event observation; it can be removed from the test signature if not queried. **The only thing proven in this test is rollback of the order row**.

## 14. Testing AFTER_COMMIT Listeners with a Real Test Probe

To prove a post-commit listener **does not run on rollback** and **does run on commit**, register a test-only bean listening to `OrderPlaced` via `@TransactionalEventListener`. Do not mock the publisher.

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@Import(OrderCommitProbeTests.ProbeConfiguration.class)
class OrderCommitProbeTests {

    @Autowired OrderService service;
    @Autowired OrderRepository repository;
    @Autowired CommitProbe probe;

    @Test
    void committedOrderInvokesAfterCommitListener() {
        UUID orderId = UUID.randomUUID();

        service.place(orderId, UUID.randomUUID());

        assertThat(repository.existsById(orderId)).isTrue();
        assertThat(probe.sawCommit(orderId)).isTrue();
    }

    @Test
    void rolledBackOrderDoesNotInvokeAfterCommitListener() {
        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                service.placeAndFail(orderId, UUID.randomUUID()))
                .isInstanceOf(IllegalStateException.class);

        assertThat(repository.existsById(orderId)).isFalse();
        assertThat(probe.sawCommit(orderId)).isFalse();
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfiguration {
        @Bean CommitProbe commitProbe() {
            return new CommitProbe();
        }
    }

    static class CommitProbe {
        private final Set<UUID> committed =
                ConcurrentHashMap.newKeySet();

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_COMMIT)
        public void on(OrderPlaced event) {
            committed.add(event.orderId());
        }

        boolean sawCommit(UUID orderId) {
            return committed.contains(orderId);
        }
    }
}
~~~

**Why is this probe valuable?** It registers a **real listener** in the test context that records only `AFTER_COMMIT` callbacks. The paired control tests prove both the positive condition (callback runs on commit) and the negative condition (skipped on rollback). If you had only a rollback test expecting no callback, it could pass simply because the listener was never registered — the positive control catches that mistake.

`CommitProbe` uses a thread-safe `Set` and unique order IDs to minimize interference across cached Spring contexts. The example assumes the default synchronous `@TransactionalEventListener` with **no `@Async`**; when the real listener is asynchronous, await conditionally.

**Crucial requirement:** do not wrap the test class in an auto-rolling-back `@Transactional`, because `OrderService` may join the test transaction and prevent `AFTER_COMMIT` callbacks from firing between assertions.

### 14.1. Class-Level @Transactional Changes All Evidence

If you use:

~~~java
@ApplicationModuleTest
@Transactional
class MisleadingCommitTest {
    // Spring Test may roll back the test transaction after the method.
}
~~~

`service.place(...)` usually joins the outer transaction and does not commit when the method returns. Asserting that a listener was not yet invoked at that point **does not prove** the phase is configured properly.

When tests need to control transaction boundaries, use `TransactionTemplate`, `TestTransaction`, or an `@Transactional` service called through a Spring proxy **with no enclosing test transaction**.

## 15. Comparing @EventListener, @TransactionalEventListener, and @ApplicationModuleListener

| Listener type | Typical timing | When published then rolled back | What tests need |
| --- | --- | --- | --- |
| Synchronous `@EventListener` | Immediately in the publish call under the default synchronous multicaster. | **May already have run**; exceptions can propagate back to the publisher. | Real Spring event dispatch and behavior assertions. |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Before transaction commit. | Can run if transaction reaches before-commit; not `AFTER_COMMIT`. | Real transaction, phase checks. |
| `@TransactionalEventListener(AFTER_COMMIT)` | After successful commit. | Does not run. | Commit-vs-rollback positive/negative controls. |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | After rollback. | Can run on rollback. | Explicitly controlled transactions. |
| `@ApplicationModuleListener` | Spring Modulith meta-annotation for transactional event handling, typically async and in a new transaction. | Normally does not process after source transaction rollback. | Load receiver, real commit, await callbacks/side effects. |

Account for custom `ApplicationEventMulticaster`, `@Async`, `fallbackExecution`, and framework version: they can alter timing and dispatch. **Never use a Mockito mock publisher to verify these semantics.**

### 15.1. Sample Receiver Using @ApplicationModuleListener

File `notifications/NotificationGateway.java`:

~~~java
package com.example.shop.notifications;

import java.util.UUID;

public interface NotificationGateway {
    void sendOrderConfirmation(UUID orderId, UUID eventId);
}
~~~

File `notifications/OrderNotificationListener.java`:

~~~java
package com.example.shop.notifications;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationGateway gateway;

    OrderNotificationListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        gateway.sendOrderConfirmation(
                event.orderId(), event.eventId());
    }
}
~~~

In `notifications` tests, you can use `@MockitoBean NotificationGateway` to **avoid sending real emails**, while the listener and event mechanism execute for real. That proves the listener calls the gateway during an event flow, though you still need separate adapter/provider tests to prove emails are actually delivered.

If `NotificationGateway` has a real implementation, ensure tests isolate it by exact bean name/qualifier or replace it at the port. In `notifications` module tests, the source event can be triggered using `Scenario` or a test fixture publishing inside a transaction; **never call `listener.on(event)` directly and claim `AFTER_COMMIT` was tested**.

## 16. Scenario/Awaitility: Waiting for Listener Outcomes, Not Just Method Calls

`@ApplicationModuleListener` normally runs asynchronously; a test like:

~~~java
publisher.publishEvent(event);
verify(gateway).sendOrderConfirmation(orderId, eventId);
~~~

can fail because the listener has not executed yet, or pass once the gateway was called while downstream DB completion is still unfinished.

When testing the real receiver, prefer waiting on **business state**:

~~~java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(notificationRepository
                    .existsByOrderId(orderId))
                    .isTrue();
        });
~~~

This is an **integration test snippet**, requiring a real repository, Awaitility/`Duration` imports, test data, and an event published in a committed transaction. Spring Modulith also provides `Scenario` to express stimulate-event-and-wait in module tests.

If the goal is merely checking the listener calls the gateway with the right payload, Mockito `verify(..., timeout(...))` can work in receiver tests, provided you accurately state the evidence is only that **the gateway was called**:

~~~java
verify(gateway, timeout(2_000))
        .sendOrderConfirmation(orderId, eventId);
~~~

`timeout` can return as soon as the first invocation satisfies the condition; it **does not** prove no duplicate call occurs afterward. For retries/recovery, idempotency and integration assertions are needed.

## 17. Event Publication Registry: Invisible to a Mock Publisher

Spring Modulith includes an Event Publication Registry to record publications targeting transactional event listeners and track whether they have completed. Depending on configuration and the event publication store used, the registry can support recovering incomplete publications.

When a test only uses:

~~~java
@Mock ApplicationEventPublisher publisher;

verify(publisher).publishEvent(any(OrderPlaced.class));
~~~

no real `ApplicationContext` dispatches the event, so there is **no evidence** about:

- Which target listeners were discovered.
- Whether a publication record was created in the same source transaction.
- Whether rollback deleted/refrained from committing the related record.
- Whether the listener ran and succeeded to mark completion.
- Whether a failed publication stays incomplete and gets retried/recovered.

### 17.1. States to Separate

~~~mermaid
flowchart TD
    A["ApplicationEventPublisher.publishEvent"] --> B{"Transaction outcome"}
    B -->|"Rollback"| R["No AFTER_COMMIT delivery"]
    B -->|"Commit"| C["Publication durable per store/config"]
    C --> D["Target listener receives event"]
    D -->|"Success"| E["Publication marked complete"]
    D -->|"Failure"| F["Publication remains incomplete"]
    F --> G["Recovery / resubmit"]
    G --> D
~~~

This diagram is a **conceptual model**, not a claim that every application automatically has a durable store or automatic retries. Durability depends on starters, the registry, the transaction manager, the publication store type, and the project's resubmission configuration.

### 17.2. What Should a Registry Test Cover?

An integration test with a real persistent registry should cover at least:

1. **Commit control:** publish an event in a committing transaction, target is recorded; when the listener completes, publication is marked complete.
2. **Listener failure:** a target listener throws; the corresponding publication remains incomplete per store/config contract.
3. **Source rollback:** publish an event and roll back the transaction; records tied to the source transaction are not durably persisted if storage is transactionally enlisted properly.
4. **Recovery:** trigger the configured resubmission mechanism and verify completion while confirming side effects are not duplicated.
5. **Multi-target:** one event delivered to multiple targets tracks each target's state independently.

Do not assume "one event = one publication row" when multiple listeners exist. **Publication lifecycles are per target**, whereas the business event ID serves as another correlation/replay/idempotency key.

### 17.3. Do Not Infer Registry Behavior from a Unit Test

Even when `verify(publisher, times(1))` passes, the registry might have zero targets, multiple targets, fail to write to the store, or hit listener errors. Those facts **cannot be inferred from a method invocation**.

## 18. Integration Events: Sending to Kafka/HTTP Requires Dedicated Transport Tests

An application event `OrderPlaced` can be turned into an **integration event** for another service through an adapter or event externalization:

~~~mermaid
flowchart LR
    A["orders.OrderService"] --> B["publishEvent(OrderPlaced)"]
    B --> C["Spring Modulith event handling"]
    C --> D["Outbound externalization adapter"]
    D --> E["OrderPlacedMessageV1 JSON"]
    E --> F["Kafka / AMQP / HTTP"]
    F --> G["External consumer"]
~~~

Tests mocking `ApplicationEventPublisher` cut off the chain at step 1 and **never reach the outbound adapter**. `PublishedEvents` tests prove the internal event exists, **not** mapping, routing, serialization, or transport.

An outbound integration test must verify:

| Component | What to verify |
| --- | --- |
| **Selection** | Which events are externalized and which remain internal. |
| **Mapping** | Converting internal `OrderPlaced` to the right versioned public message DTO. |
| **Routing** | Right topic/exchange/URL, right partition key/correlation ID. |
| **Serialization** | JSON/Avro/Protobuf schema, explicit timezone/UUID/currency handling. |
| **Transaction/commit** | No external delivery emitted for rolled-back business actions per design. |
| **Failure/retry** | Broker/network errors do not lose publications needing retry. |
| **Idempotency** | Consumers can handle duplicates with a stable event ID. |

**Never equate** `ApplicationEventPublisher.publishEvent` with calling a Kafka producer. Keep the publisher real and use a Testcontainers broker or suitable fake transport; when testing a mapper/adapter in isolation, mock the **transport gateway**, not the producer's event bus.

## 19. "Exactly Once" Is Three Different Questions

| Question | Can be verified with |
| --- | --- |
| Did `OrderService` call the publisher once in a unit test? | `verify(publisher, times(1))`. |
| Did `OrderService` emit one `OrderPlaced` for the order ID in a module test? | `PublishedEvents.ofType(...).matching(...).hasSize(1)`. |
| Does the consumer create only one business effect even if the event is redelivered? | Database unique constraints, idempotency markers, provider/reconciliation integration tests. |

Even when the producer emits **once**, an event-driven system can re-run a listener because:

- The transactional listener processed the side effect yet failed before completion was recorded.
- The broker redelivered the message after a consumer restart.
- A network timeout left the sender unsure whether the external request succeeded.
- Event Publication Registry replay/recovery fired.

Events need a stable `eventId` across retries/replays; consumers store markers or pass idempotency keys to providers. **Mockito verification in a single test process does not cover distributed lifecycles.**

### 19.1. When Should You Mock the Gateway in the Receiver?

In an isolated `notifications` test, `@MockitoBean NotificationGateway` makes sense when verifying the listener receives the right `orderId` and `eventId` and handles exceptions/retries. However, it only asserts **intent to send** via the Java gateway. To prove real email/HTTP delivery, test the adapter with a fake server or provider sandbox.

The distinction mirrors this entire lesson: **mocking a boundary stops your evidence right at that boundary**.

## 20. @MockitoBean, @Mock, and @MockitoSpyBean in Event Testing

| Tool | Scope | Right when | Warning |
| --- | --- | --- | --- |
| `@Mock ApplicationEventPublisher` | Pure unit test, no Spring context. | Only need to verify publish call/payload. | No Spring dispatch, DB, or transactions. |
| `@MockitoBean ExternalGateway` | Spring Test context. | Isolating external I/O in producer/receiver tests. | Does not verify gateway implementation. |
| `@MockitoBean ApplicationEventPublisher` | Spring context. | Rarely truly needed; unsuitable for Spring end-to-end event tests. | Can distort event routing and produce misleading conclusions. |
| `@MockitoSpyBean Listener` | Spring context with real bean. | Observing a specific real listener when genuinely necessary. | Real behavior/side effects still run; does not replace commit/registry assertions. |
| `PublishedEvents` | Spring Modulith module test. | Observing real emitted events. | Does not prove listener completion. |
| `Scenario` + DB side effects | Spring Modulith module/integration test. | Awaiting event reactions and durable outcomes. | Needs proper transaction/fixture setup. |

### 20.1. Spring Framework Version and Bean Overrides

`@MockitoBean` and `@MockitoSpyBean` belong to Spring Framework 6.2+ (such as Spring Boot 3.4+). Older Spring Boot projects use `@MockBean`/`@SpyBean` from Boot's test package; the legacy annotations are deprecated starting in Boot 3.4 in favor of Framework APIs.

In `@ApplicationModuleTest(STANDALONE)`, a cross-module public API mock can be created when its implementation is not bootstrapped thanks to `@MockitoBean`'s default **REPLACE_OR_CREATE** mechanism. Conversely, `@MockitoSpyBean` requires an **existing real bean** to wrap and cannot cure an unloaded external module.

Do not write `@MockitoBean(enforceOverride = true)` when the goal is specifically creating a mock for a bean absent under `STANDALONE`; that option requires a target bean to exist to override.

## 21. Verifying Architectural Boundaries with ApplicationModules

Mocking the publisher does not protect module architecture. Suppose `notifications` imports `orders.internal.OrderRepository` instead of only consuming `orders.events.OrderPlaced`: a Mockito test could still pass, yet module dependencies are violated.

Architecture gate:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` checks cycles, access to unexposed packages, and `allowedDependencies` rules under Spring Modulith's model. It does **not** check whether events published, listeners processed, or Kafka received messages. Thus architecture tests and event behavior/integration tests must coexist.

### 21.1. Do Not Directly Inject a Receiving Module's Listener "To Verify Easily"

A producer service like:

~~~java
class OrderService {
    private final NotificationService notifications;
}
~~~

just so the producer can call `notifications.send(...)` and let Mockito verify it increases direct coupling. When business only needs event notification, publishing `OrderPlaced` reduces coupling. Avoid warping architecture just to get an easy-to-verify mock.

## 22. Common Fallacies

### 22.1. "verify publishEvent = event delivered"

~~~java
verify(publisher).publishEvent(any(OrderPlaced.class));
~~~

**False conclusion:** only proves a call hit the mock. Use `PublishedEvents`, listener/registry tests, and broker integration tests at the needed layers.

### 22.2. "Publisher was called, so it definitely committed"

The publisher can be called **inside an uncommitted transaction**. Rolling back after publish does not undo the Java call. Assert commits with a real database and transaction tests.

### 22.3. "PublishedEvents is empty if the transaction rolled back"

**Not a general rule.** If code published before rolling back, `PublishedEvents` can observe the event. Checking that `AFTER_COMMIT` listeners did not run is what belongs to canceled commits.

### 22.4. "Producer test proves the consumer finished"

`orders`'s `@ApplicationModuleTest(STANDALONE)` usually does not load `notifications`. Receiver/integration tests are needed.

### 22.5. "Mocking the publisher makes module tests more reliable"

In tests needing real events, mocking the publisher shrinks evidence. Mock cross-module public dependencies when needed; keep event infrastructure real.

### 22.6. "verifyNoMoreInteractions proves no other events exist"

`verifyNoMoreInteractions(publisher)` checks only unverified interactions **at that instant** on the mock. It proves nothing about async callbacks or brokers emitting events later.

### 22.7. "InOrder save → publish proves after-commit"

Method call order does not equal transaction commit. Use `AFTER_COMMIT` listeners with positive/negative controls and a real repository.

### 22.8. "Published once = one side effect"

Consumers can retry/replay. Idempotency must be designed and tested where side effects are written.

### 22.9. "@MockitoSpyBean listener solves delivery testing"

A spy listener still runs real logic and may trigger real I/O; verifying invocations proves neither completion nor registry updates. Mock the gateway in receiver tests and test flows/side effects at the right layer.

### 22.10. "An event record is automatically an integration contract"

Internal events are not always fit as public messages. Externalization requires mapping/version/schema/transport tests.

## 23. Test Matrix for CI Quality Gates

| Gate | Goal | Tools | Bugs caught |
| --- | --- | --- | --- |
| **Unit producer** | Right payload and publisher call when valid. | `@Mock ApplicationEventPublisher`, captor/verify. | Missing publish, wrong IDs passed. |
| **Unit negative** | Invalid input neither saves nor publishes. | `verifyNoInteractions`, exception assertions. | Side effects before validation. |
| **Module producer** | Saves order, emits real event. | `@ApplicationModuleTest`, JPA, and `PublishedEvents`. | Wrong data, missing events, in-test duplicates. |
| **Transaction rollback** | Never commits order on failure. | Spring proxy and real datasource. | Broken rollback behavior. |
| **AFTER_COMMIT phase** | Callback runs on commit, skipped on rollback. | Test-only transactional listener with positive control. | Wrong listener phase or non-committing test transaction. |
| **Receiver module** | Processes event and calls gateway with right payload. | `@ApplicationModuleTest`, `Scenario`, `@MockitoBean` gateway. | Mapping bugs, unhandled events. |
| **Publication Registry** | Accurate incomplete/completed/recovery states. | Real JDBC/JPA store and integration scenarios. | Lost publications, wrong completion, broken retries. |
| **Adapter contract** | Public message/routing/headers/schema are right. | Mapper tests, fake server/Testcontainers broker. | Incompatible wire contracts. |
| **Idempotency** | Replays do not duplicate effects. | DB constraints/markers, provider sandbox. | Duplicate emails/reservations/charges. |
| **Architecture** | Producer does not depend on consumer; receiver uses only event API. | `ApplicationModules.verify()`. | Internal imports, cycles, wrong `allowedDependencies`. |
| **Boot/wiring smoke** | App has real beans/registrations. | `DIRECT_DEPENDENCIES` or `@SpringBootTest`. | Mocks hiding missing runtime beans/configs. |

**CI strategy:** Fast unit and architecture tests run on every pull request; module tests with a test database should also run frequently if cost permits. Registry, broker, and external adapter tests can live in a dedicated integration stage, while serving as mandatory gates for contract, transaction, and reliability changes.

### 23.1. Negative Test Results Need Controls

If a test claims a listener does not run on rollback, include a case where the **listener actually runs on commit**. Otherwise, the test can pass merely because the listener was never registered, the phase was misconfigured, or the context lacked the module. This is the vital "positive control" principle when testing **absence of side effects**.

### 23.2. Anti-Flakiness Rules

- Use distinct order IDs/event IDs in every test.
- Never measure with fixed `Thread.sleep` when async callbacks exist.
- Wait on observable conditions using `Scenario` or Awaitility.
- Manage mock resets, database data, event stores, and brokers separately; Mockito resets **do not clear state outside mocks**.
- Do not run tests in parallel if they share contexts/mocks/registries without isolation design.
- Do not wrap tests needing real commits in auto-rollback `@Transactional`.

## 24. Debugging Procedure When "Events Never Reach the Listener"

A step-by-step diagnostic checklist:

1. **Did the producer hit the right branch?** A unit test can `verify(publisher)` or capture the payload.
2. **Was it emitted through a real Spring context?** Run `@ApplicationModuleTest` and check `PublishedEvents`; remove `@MockitoBean ApplicationEventPublisher`.
3. **Did the transaction commit?** Query the database afterward and confirm no test transaction rolled it back.
4. **Is the listener loaded?** Check `STANDALONE`/dependencies or test the receiver; verify bean registration.
5. **Which phase?** Synchronous `@EventListener`, `AFTER_COMMIT`, or async `@ApplicationModuleListener`? Any `fallbackExecution` or custom multicaster?
6. **Did the listener run and fail?** Inspect exceptions, logs/test side effects; await async properly.
7. **Does the Registry have the target/store?** Verify persistence configuration and incomplete/completed states post-transaction.
8. **Did the external adapter externalize?** Check event selection, mapping, routing, and wire-level send.
9. **Did the consumer deduplicate or hit schema errors?** Check contract version, idempotency, and recovery.
10. **Is the architecture valid?** Run `ApplicationModules.verify()`; never fix with internal mocks.

Do not jump from step 1 straight to "Kafka is broken" or "Spring Modulith lost the event." Each layer has its own verification step.

## 25. Practical Exercise

A Spring Modulith system has:

- `checkout`: saves `CheckoutEntity` then publishes `CheckoutCompleted`.
- `loyalty`: post-commit listener crediting reward points in the database.
- `notifications`: async listener sending email via `EmailGateway`.
- `integration`: externalizes `CheckoutCompleted` as a `v1` message to a broker.

The team currently has this test:

~~~java
@ExtendWith(MockitoExtension.class)
class CheckoutTests {
    @Mock CheckoutRepository repository;
    @Mock ApplicationEventPublisher publisher;

    @Test
    void checkoutIsDelivered() {
        var service = new CheckoutService(repository, publisher);
        service.complete(checkoutId);

        verify(publisher).publishEvent(
                any(CheckoutCompleted.class));
    }
}
~~~

### Questions

1. What does this test actually prove? Is the name `checkoutIsDelivered` appropriate?
2. To verify the event payload carries the exact `checkoutId`, `amount`, and `eventId`, how should Mockito be used?
3. If `CheckoutCompleted` is a plain record, why should untyped `any()` be avoided?
4. Does `verify(publisher, times(1))` prove loyalty points are credited only once?
5. If `complete` calls the publisher and then the transaction rolls back, is `PublishedEvents` guaranteed to be empty?
6. To know an `AFTER_COMMIT` listener does not run on rollback, what kind of test is needed?
7. To know `notifications` calls `EmailGateway` with accurate data after commit, where should the test live?
8. When testing the `checkout` module, should you declare `@MockitoBean ApplicationEventPublisher`?
9. To prove a `CheckoutCompletedV1` message reaches the broker on the right topic/schema, what test fits?
10. If `notifications` imports `checkout.internal.CheckoutRepository`, which test catches the issue?

### Reference Answers

1. It proves only that `CheckoutService` **called the mock publisher** with a `CheckoutCompleted`. A more accurate name is `requestsPublicationOfCheckoutCompleted`.
2. Use `ArgumentCaptor<CheckoutCompleted>`, `verify(publisher).publishEvent(captor.capture())`, and assert each field; or verify with an expected object if immutable with clear equality.
3. Because Java picks `publishEvent(Object)` for records, whereas `any()` can resolve to the more specific `ApplicationEvent` overload and cause a mismatch.
4. No. The loyalty listener could retry after failure; idempotency and database tests on the receiver side are required.
5. No. `publishEvent` was already called before rollback, so `PublishedEvents` may observe the event even with no post-commit callback.
6. Test a real `@TransactionalEventListener(AFTER_COMMIT)` in a transactional context with a committing positive control and a rolling-back negative control.
7. In the `notifications` module or an integration test loading the listener, committing the source event, awaiting async execution, and optionally mocking **`EmailGateway`** at the I/O boundary.
8. Not when real events are the goal; keep the publisher real and use `PublishedEvents`.
9. An event externalization/adapter integration test with a test broker or fake transport, asserting DTO version, topic/route, key, headers, and payload.
10. `ApplicationModules.of(...).verify()` protects named interfaces/`allowedDependencies`; mocks do not fix invalid dependencies.

## 26. Checklist Before Mocking ApplicationEventPublisher

- [ ] Clearly stated the goal: **method invocation**, Spring event publication, transaction, listener, registry, or external delivery?
- [ ] For pure orchestration unit tests, `@Mock ApplicationEventPublisher` is an acceptable choice.
- [ ] Event records are checked with `ArgumentCaptor`/typed matchers rather than untyped `any()` causing overload mismatches.
- [ ] Verified exact type, `orderId`/`eventId`/payload, and invocation count within unit test scope.
- [ ] Invalid-input branches include negative assertions forbidding publisher calls when contractual.
- [ ] Never use a mock publisher to infer database commits, listener execution, or broker delivery.
- [ ] When writing `@ApplicationModuleTest` for a producer, keep the publisher, service, and repository real.
- [ ] Use `PublishedEvents` filtered by unique business IDs rather than counting all events in the context.
- [ ] Distinguish **called publishEvent** from **committed transaction**.
- [ ] Do not assert `PublishedEvents` is empty solely because a transaction rolled back after `publishEvent`.
- [ ] Have `AFTER_COMMIT` listener tests with both commit positive controls and rollback negative controls when phase matters.
- [ ] Do not wrap tests needing real commits in auto-rollback `@Transactional`.
- [ ] For async `@ApplicationModuleListener`, await conditionally via `Scenario`/Awaitility.
- [ ] `STANDALONE` producer tests do not need to mock cross-module receiver listeners.
- [ ] Receiver tests keep listeners real and may mock/fake **external gateways** to isolate I/O.
- [ ] When reliability is required, test the Event Publication Registry per target, incomplete/completed/recovery states, and the matching store.
- [ ] When externalizing events, test mapping/version/routing/serialization/headers with a broker or fake transport.
- [ ] Never conclude an exactly-once business effect solely from `times(1)`.
- [ ] Consumers have idempotency keys/unique markers and replay/retry tests.
- [ ] Public event APIs are exposed via named interfaces; no JPA entities leak into payloads.
- [ ] `ApplicationModules.verify()` is in CI to protect module dependencies.
- [ ] Have provider/receiver contracts and wiring integration tests unobscured by mocks.
- [ ] CI manages data, context caching, registry state, and async isolation.

**Conclusion:** Mocking `ApplicationEventPublisher` is useful when the goal is solely checking **an event-publishing call in a unit test**. Its evidence stops at the mock: no Spring dispatch, no commit guarantee, no listener completion, durable publication, or external delivery. In Spring Modulith, upgrade your tooling to fit the goal: `@ApplicationModuleTest` + `PublishedEvents` to observe real producers; transaction/listener tests to verify `AFTER_COMMIT`; registry/integration tests to protect reliability and transport; and `ApplicationModules.verify()` to preserve architectural boundaries. When every layer claims only what it actually proves, your test suite stays fast without creating a false sense of security.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and bootstrap modes.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional module listeners, event publication, registry, and recovery.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module APIs, named interfaces, and dependency rules.
- [Spring Framework — ApplicationEventPublisher API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/ApplicationEventPublisher.html): `publishEvent(ApplicationEvent)` and `publishEvent(Object)` overloads.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `BEFORE_COMMIT`, `AFTER_COMMIT`, and `AFTER_ROLLBACK` listener phases.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides in Spring Test.
- [Mockito — Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): `verify`, `ArgumentCaptor`, `any`, `doThrow`, and verification modes.

> Compatibility note: examples assume Spring Framework 6.2+, Spring Modulith, Spring Data JPA, and JUnit 5/Mockito with compatible test configurations. Repository schemas, test datasources, transaction managers, Event Publication Registry stores, brokers, and external gateways must be configured per actual project. This lesson belongs to authoring step STEP_4; Gradle execution and specialist Content QA have not yet been performed.
