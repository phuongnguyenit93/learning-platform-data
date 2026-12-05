# Verifying That Events Are Not Published When a Transaction Rolls Back

## 1. Clarifying What Needs to Be Proven

In a Spring Modulith application, the requirement "an event must not be published when the transaction rolls back" usually has this business meaning:

> If the order creation transaction fails, downstream modules must not treat that order as successfully created and must not execute side effects intended only for committed orders.

To test accurately, distinguish **three technical occurrences**:

1. Business code **calls** `ApplicationEventPublisher.publishEvent(event)`.
2. A `@TransactionalEventListener(phase = AFTER_COMMIT)` or `@ApplicationModuleListener` **is allowed to run after commit**.
3. The **Event Publication Registry** durably persists a publication to track delivery to each transactional listener.

**Key point:** `publishEvent(...)` is invoked **immediately as code executes**, even in the middle of a transaction. Spring does not un-call a Java method invocation when a transaction rolls back. Therefore, a test using `PublishedEvents` can still observe the emitted event even if the source transaction fails. What Spring guarantees through the transactional listener mechanism is that `AFTER_COMMIT` listeners **do not run** if the source transaction rolls back. For a registry storing publications in the same source transaction, the corresponding publication records also **are not committed**.

| Test question | Outcome when published inside a transaction that rolls back |
| --- | --- |
| Did a `publishEvent` call occur? | **Yes**, if code reached that call site. |
| Can `PublishedEvents` record the event? | **Yes**; it observes publication calls, not commit outcomes. |
| Can a default synchronous `@EventListener` run? | **Yes**, immediately when the event is dispatched. |
| Does `@TransactionalEventListener(AFTER_COMMIT)` run? | **No** when the transaction rolls back. |
| Does `@TransactionalEventListener(AFTER_ROLLBACK)` run? | **Yes**, if the event was published inside the transaction and the listener is valid. |
| Does JPA data written in the source transaction remain? | **No**, assuming rollback succeeded and no separate transaction existed. |
| Does a publication written by the registry in the source transaction persist durably? | **No** after rollback, with proper persistence/transaction configuration. |

This lesson belongs to the **Event publication** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module. The tests below verify architectural boundaries with `ApplicationModules`, `@ApplicationModuleTest` behavior, transactions, databases, and CI quality gate integration to prevent invalid dependencies and regressions.

### Learning Objectives

After this lesson, you can:

- Express rollback requirements as **verifiable assertions**, avoiding confusion between publishing an event and handling an event.
- Write tests where rollback genuinely occurs using `TransactionTemplate` or `@Transactional` services.
- Verify that `AFTER_COMMIT` listeners do not execute while `AFTER_ROLLBACK` listeners are invoked.
- Use `PublishedEvents` with accurate semantics and avoid flawed "no event" assertions.
- Combine database state and the Event Publication Registry to check durable side effects.
- Distinguish source-module tests, receiving-module tests, architecture tests, and integration tests.

## 2. How Different Listener Types React to Rollback

`ApplicationEventPublisher` is Spring Framework's event mechanism. A `record` or POJO can be published without extending `ApplicationEvent`. Transactions are bound to services and `PlatformTransactionManager`; calling `publishEvent` **neither starts nor ends a transaction**.

| Listener | Timing under default configuration | When source transaction rolls back |
| --- | --- | --- |
| `@EventListener` | Synchronously at publish time. | Already invoked; non-transactional external side effects may have occurred. |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Before commit. | Not invoked if the transaction is marked rollback before the commit phase; if it already ran and commit later fails, external side effects may still have occurred. |
| `@TransactionalEventListener(AFTER_COMMIT)` | After successful commit. | Not invoked. |
| `@TransactionalEventListener(AFTER_ROLLBACK)` | After rollback. | Invoked. |
| `@TransactionalEventListener(AFTER_COMPLETION)` | After transaction completion. | Invoked, including on rollback. |
| `@ApplicationModuleListener` | Spring Modulith combining transactional event handling, async, and new transaction. | Not triggered via the `AFTER_COMMIT` path if the source rolls back. |

`@TransactionalEventListener` defaults to `phase = AFTER_COMMIT` and `fallbackExecution = false`. If an event is published outside a transaction, the default listener is **not triggered**, whether delivery happens before or after another transaction. Enabling `fallbackExecution = true` runs the listener when no transaction exists; that is a business decision, not a trick for fixing rollback tests.

### Timeline Illustration

~~~mermaid
sequenceDiagram
    participant API as Client
    participant Order as orders.OrderService
    participant DB as Database
    participant Pub as ApplicationEventPublisher
    participant Regular as @EventListener
    participant Commit as AFTER_COMMIT
    participant Rollback as AFTER_ROLLBACK

    API->>Order: placeAndFail(orderId)
    Note over Order,DB: Start source transaction
    Order->>DB: INSERT order
    Order->>Pub: publishEvent(OrderPlaced)
    Pub->>Regular: Handle synchronously
    Note over Pub,Commit: Register callbacks by transaction phase
    Order-->>API: Throw RuntimeException
    API->>DB: Transaction ROLLBACK
    DB-->>Rollback: AFTER_ROLLBACK callback
    Note over Commit: AFTER_COMMIT is not invoked
    Note over DB: Order INSERT is not committed
~~~

The diagram abstracts proxy/transaction manager details. The `publishEvent` call occurred, yet listeners intended only for committed data are never invoked.

## 3. Example: orders and inventory Modules

Assume a Spring Boot application with `ShopApplication` in `com.example.shop`. Under default package detection, `orders` and `inventory` are two application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   ├── OrderPlaced.java
│   │   └── package-info.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── inventory
    ├── StockReservationListener.java
    └── package-info.java
~~~

### 3.1. The Event as a Public Contract

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt) {
    public OrderPlaced {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(occurredAt);
    }
}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

`eventId` identifies the business event so consumers can safely handle reprocessing; `orderId` identifies the order. The payload contains neither `OrderEntity` nor internal repositories of the source module.

### 3.2. Sample Entity and Repository

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.util.UUID;

@Entity
public class OrderEntity {

    @Id
    private UUID id;

    protected OrderEntity() {}

    public OrderEntity(UUID id) {
        this.id = id;
    }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
~~~

These two types are **implementation details of the `orders` module**, even though declared `public` in Java so code in another package of the same module can use them. `inventory` must not directly import these persistence types.

### 3.3. Service Publishes Event Before Failing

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
import java.util.UUID;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId) {
        persistAndPublish(orderId);
    }

    @Transactional
    public void placeAndFail(UUID orderId) {
        persistAndPublish(orderId);
        throw new IllegalStateException("Simulated business failure");
    }

    private void persistAndPublish(UUID orderId) {
        orders.save(new OrderEntity(orderId));
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, Instant.now()));
    }
}
~~~

This example intentionally throws `IllegalStateException` **after** calling `publishEvent`; because it is an unchecked exception, `@Transactional`'s default rollback rule rolls back the transaction. Both public methods are called on a Spring-managed bean so the transaction proxy applies.

In a real system, code handles validation, unique constraints, idempotency, and order state. Here a simulated exception illustrates the exact situation: **published yet not committed**.

### 3.4. Listener Receiving Event After Commit

File `inventory/StockReservationListener.java`:

~~~java
package com.example.shop.inventory;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class StockReservationListener {

    private final StockReservationService reservations;

    StockReservationListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveFor(event.orderId(), event.eventId());
    }
}
~~~

`StockReservationService` is an internal bean of `inventory` to be implemented in a real application. `@ApplicationModuleListener` has post-commit, asynchronous, and separate-transaction semantics. When `placeAndFail` rolls back, this listener is **not triggered** via the `AFTER_COMMIT` path.

File `inventory/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.inventory;
~~~

The `inventory` module only needs the public event type. This allows `ApplicationModules` boundary verification independently of transaction outcomes.

## 4. Module Test: Rollback Does Not Invoke AFTER_COMMIT

To accurately test transaction behavior within the module scope, create a **test-only probe** with a regular listener, an after-commit listener, and an after-rollback listener. This probe runs synchronously by default so tests have deterministic assertions without relying on timeouts.

Place the test class in package `com.example.shop.orders`, where Spring Modulith detects the module under test. The example assumes Spring Data JPA, a test datasource, a transaction manager, and the `spring-modulith-starter-test` dependency.

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.event.EventListener;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@Import(OrderRollbackModuleTests.ProbeConfig.class)
class OrderRollbackModuleTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;
    @Autowired ListenerProbe probe;

    @BeforeEach
    void reset() {
        probe.reset();
    }

    @Test
    void rollbackDoesNotDeliverToAfterCommitListener(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() -> orders.placeAndFail(orderId))
                .isInstanceOf(IllegalStateException.class);

        // INSERT data in the source transaction rolled back.
        assertThat(repository.existsById(orderId)).isFalse();

        // Synchronous listener received the event when publishEvent was called.
        assertThat(probe.immediate.get()).isEqualTo(1);

        // AFTER_COMMIT did not execute.
        assertThat(probe.afterCommit.get()).isZero();

        // Rollback callback actually ran.
        assertThat(probe.afterRollback.get()).isEqualTo(1);

        // This is the RIGHT result: publishEvent was called before rollback.
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }

    @Test
    void successfulCommitDeliversToAfterCommitListener(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        orders.place(orderId);

        assertThat(repository.existsById(orderId)).isTrue();
        assertThat(probe.immediate.get()).isEqualTo(1);
        assertThat(probe.afterCommit.get()).isEqualTo(1);
        assertThat(probe.afterRollback.get()).isZero();
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfig {
        @Bean
        ListenerProbe listenerProbe() {
            return new ListenerProbe();
        }
    }

    static class ListenerProbe {
        final AtomicInteger immediate = new AtomicInteger();
        final AtomicInteger afterCommit = new AtomicInteger();
        final AtomicInteger afterRollback = new AtomicInteger();

        void reset() {
            immediate.set(0);
            afterCommit.set(0);
            afterRollback.set(0);
        }

        @EventListener
        public void onEvent(OrderPlaced event) {
            immediate.incrementAndGet();
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void committed(OrderPlaced event) {
            afterCommit.incrementAndGet();
        }

        @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
        public void rolledBack(OrderPlaced event) {
            afterRollback.incrementAndGet();
        }
    }
}
~~~

### Why Is This Test Valuable?

- **Rollback branch:** The test proves `placeAndFail` genuinely published the event before the transaction failed, yet did not persist committed order data and did not trigger `AFTER_COMMIT`.
- **Commit branch:** The control test confirms the `AFTER_COMMIT` probe **does run** when the source commits. If you only checked `afterCommit == 0` in the rollback branch, an unregistered listener would also produce zero, creating a false positive.
- **Synchronous listener:** The `immediate == 1` count proves `@EventListener` is not automatically shielded by transaction rollback.
- **PublishedEvents:** The `hasSize(1)` assertion in the rollback branch is intentional. It distinguishes **publish was invoked** from **delivered after commit**.

Do not annotate this test class with `@Transactional`. If Spring Test opens an outer transaction that rolls back at the end of the test, the service may join the test transaction instead of committing independently; assertions after the service returns will not reflect the expected real phases.

Because the probe is registered in the test context, avoid sharing it across parallel tests. Fixtures use `UUID.randomUUID()` so database queries do not collide with other tests. In a real project, configure the JPA schema/test database and isolate fixtures according to your overall testing strategy.

## 5. Direct Verification with TransactionTemplate

If you only want to study rollback mechanics without building `OrderService`, you can drive transactions directly from the test:

~~~java
@ApplicationModuleTest
class TransactionPhaseTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager txManager;
    @Autowired ListenerProbe probe;

    @Test
    void afterCommitDoesNotRunWhenRollingBack(
            PublishedEvents publishedEvents) {
        UUID id = UUID.randomUUID();
        var tx = new TransactionTemplate(txManager);

        tx.executeWithoutResult(status -> {
            publisher.publishEvent(
                    new OrderPlaced(UUID.randomUUID(), id, Instant.now()));
            status.setRollbackOnly();
        });

        assertThat(probe.afterCommit.get()).isZero();
        assertThat(probe.afterRollback.get()).isEqualTo(1);
        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
    }
}
~~~

This is an **illustrative test skeleton**; import the `ListenerProbe` bean from the previous section along with the corresponding Java/Spring/AssertJ imports. `TransactionTemplate` is called in a test **with no enclosing transaction**, because its default propagation is `REQUIRED`. If an outer test transaction already exists, `TransactionTemplate` may join it and fail to create an independent rollback phase.

`TransactionTemplate` is well suited for controlled commit and rollback tests:

~~~java
var tx = new TransactionTemplate(txManager);

tx.executeWithoutResult(status -> {
    publisher.publishEvent(event);
    status.setRollbackOnly();  // Intentional rollback.
});

// Synchronous AFTER_ROLLBACK callback has already completed.
// AFTER_COMMIT callback never ran.
~~~

In real tests, include a **commit control branch** to verify that the listener is registered and executes when a transaction succeeds.

### 5.1. The Spring Test Rollback Trap

~~~java
@ApplicationModuleTest
@Transactional
class MisleadingTests {
    // Each test may be rolled back after the test finishes.
}
~~~

When Spring Test manages the test transaction, `AFTER_COMMIT` callbacks may never run because the test automatically rolls back at the end. If the goal is to test real commits, use a test without an outer `@Transactional`; or use `TestTransaction.flagForCommit()` and `TestTransaction.end()` inside Spring-managed transactional tests.

## 6. Do Not Write "No PublishedEvents" Assertions for Late Rollbacks

This is an anti-pattern:

~~~java
assertThatThrownBy(() -> orders.placeAndFail(orderId))
        .isInstanceOf(IllegalStateException.class);

// Wrong for code that called publishEvent before throwing:
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, orderId))
        .isEmpty();
~~~

An empty assertion is only valid if **the code never called publish**. For example, validation rejects the request **before** the publish call:

~~~java
@Transactional
public void place(UUID id, boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("Invalid order");
    }

    repository.save(new OrderEntity(id));
    events.publishEvent(
            new OrderPlaced(UUID.randomUUID(), id, Instant.now()));
}
~~~

With `valid=false`, an empty `PublishedEvents` is right because execution never reached the call site. However, when a transaction can roll back **after** publishing, requiring "publish was never called" must be solved with a different design; `@Transactional` does not enforce it automatically.

If the domain requires "only deliver events after commit," use `@TransactionalEventListener(AFTER_COMMIT)`, `@ApplicationModuleListener`, or appropriate outbox/registry infrastructure. Those mechanisms control **delivery/processing**, rather than rewriting execution history of the `publishEvent` call.

## 7. Registry: No Durable Publication Remains After Rollback

The Spring Modulith Event Publication Registry tracks publications to **each transactional listener** when configured with persistence. For one event and two matching transactional listeners, there can be **two publications**, one per target. When an event is published inside a source transaction:

1. The registry writes the corresponding publications within that transaction.
2. If the transaction **commits**, publication records persist durably to track processing/completion.
3. If the transaction **rolls back**, records written **in the same transaction** roll back; no durable publication remains for that event.

A passing `PublishedEvents` test does not prove the registry persisted anything. To test durability, you need an **integration test** with the registry starter, datasource/transaction manager, matching schema, and real listeners in the application context.

### 7.1. Integration Prerequisites

Example using JDBC persistence for the registry:

~~~groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
~~~

This Gradle snippet assumes Spring Boot/JPA or JDBC, a database driver, Spring Modulith version management, the registry schema, and a transaction manager are already present. The starter only provides infrastructure; it does not supply every database configuration an application needs.

### 7.2. Rollback Integration Test with Commit Control

The sample below uses a **test-only event** and a transactional listener that intentionally throws an exception **after commit**. Because the listener fails, the commit branch leaves an incomplete publication that is easy to observe. The rollback branch must leave no corresponding publication.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Import(RegistryRollbackTests.FailingListenerConfig.class)
class RegistryRollbackTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager txManager;
    @Autowired EventPublicationRegistry registry;

    public record ProbeEvent(UUID eventId) {}

    @Test
    void rollbackLeavesNoDurablePublication() {
        UUID eventId = UUID.randomUUID();
        var tx = new TransactionTemplate(txManager);

        tx.executeWithoutResult(status -> {
            publisher.publishEvent(new ProbeEvent(eventId));
            status.setRollbackOnly();
        });

        assertThat(registry.findIncompletePublications())
                .noneMatch(publication ->
                        publication.getEvent() instanceof ProbeEvent event
                                && event.eventId().equals(eventId));
    }

    @Test
    void commitLeavesPublicationWhenListenerFails() {
        UUID eventId = UUID.randomUUID();
        var tx = new TransactionTemplate(txManager);

        try {
            tx.executeWithoutResult(status ->
                    publisher.publishEvent(new ProbeEvent(eventId)));
        } catch (IllegalStateException expected) {
            // Test listener intentionally throws after commit.
            // How exceptions propagate depends on the transaction manager.
        }

        assertThat(registry.findIncompletePublications())
                .anyMatch(publication ->
                        publication.getEvent() instanceof ProbeEvent event
                                && event.eventId().equals(eventId));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FailingListenerConfig {
        @Bean
        FailingListener failingListener() {
            return new FailingListener();
        }
    }

    static class FailingListener {
        @TransactionalEventListener
        public void on(ProbeEvent event) {
            throw new IllegalStateException("Simulated downstream failure");
        }
    }
}
~~~

This integration test template should be adapted to your Spring Modulith version and actual persistence/serializer configuration. The test registers a synchronous `AFTER_COMMIT` listener, rather than an asynchronous `@ApplicationModuleListener`, to avoid races in assertions. For events serialized in the registry, ensure the test record can round-trip with the configured serializer.

**Why is a commit control test needed?** If registry configuration is missing or the listener was never registered, a "no publication after rollback" test would still pass falsely because no record was ever created. The failing-listener commit branch proves the registry genuinely sees the event and persists the corresponding publication.

If the application uses `DELETE` completion mode, **completed** publications may be deleted. In this example, the listener intentionally fails so the commit branch retains an incomplete publication; never treat "not found" as generic proof of success.

### 7.3. If Tests Involve Asynchronous Listeners

`@ApplicationModuleListener` executes asynchronously, so asserting immediately after `publishEvent` or commit can run **before the listener starts or finishes**. When testing **no side effects after rollback**, a finite wait window only provides evidence within that observation window, not eternal proof that the listener will never run. Combine durable publication checks, synchronous test callbacks, and downstream data assertions for reliable signals.

When waiting for successful outcomes, use Spring Modulith's `Scenario` or Awaitility with a sensible timeout:

~~~java
await().atMost(Duration.ofSeconds(10))
       .untilAsserted(() ->
               assertThat(reservations.existsByOrderId(orderId))
                       .isTrue());
~~~

This is solely an **assertion snippet** once Awaitility and the corresponding test beans/repositories are configured.

## 8. What Happens with a Standard @EventListener?

Suppose a synchronous listener sends an HTTP request:

~~~java
@EventListener
void on(OrderPlaced event) {
    shippingGateway.requestShipment(event.orderId());
}
~~~

If `publishEvent` runs mid-transaction and the transaction rolls back, the outgoing HTTP request is **not undone** by database rollback. Even a synchronous listener writing to the database via `REQUIRES_NEW` may commit its own changes before the source transaction rolls back.

For side effects meaningful only after an order commits, choose a post-commit mechanism:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    shippingGateway.requestShipment(event.orderId());
}
~~~

This reduces the risk of triggering downstream work from failed transactions. Still, if the source commits and the listener subsequently errors or the process crashes, you cannot simply roll back source data. Consider the registry/outbox, recovery, and idempotency.

### Post-Commit Database Writes Need a New Transaction

In the `AFTER_COMMIT` phase, source transaction resources may remain bound to the thread even though commit finished. If the listener needs to **write new database records**, it is usually best to call a separate bean with its own transaction:

~~~java
@Service
class ReservationWriter {
    private final ReservationRepository reservations;

    ReservationWriter(ReservationRepository reservations) {
        this.reservations = reservations;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserve(UUID orderId) {
        reservations.save(new Reservation(orderId));
    }
}
~~~

This is an illustrative snippet: imports and `ReservationRepository`/`Reservation` definitions are omitted. The `reserve` method must be invoked **through the Spring proxy**; calling `this.reserve(...)` inside the same bean may not apply `@Transactional` as expected.

## 9. Rollback Protection Does Not Equal Exactly-Once Processing

When the source transaction rolls back, `AFTER_COMMIT` listeners do not run. When the transaction **commits**, listeners can still fail or be re-invoked by recovery mechanisms. The Event Publication Registry helps track incomplete publications, yet does not guarantee "exactly once" delivery for all side effects.

For example, an email is sent and the process crashes before the registry marks completed. After restart, the publication is retried, and the email may be sent again. Therefore:

- Generate a stable `eventId` in the source module and preserve it across resubmissions.
- Use idempotency keys with external systems when supported.
- For database updates, persist a `processed_event` marker and side effect in the same transaction, backed by an appropriate unique constraint.
- Do not catch and swallow listener exceptions if you want the registry to record failures for retry.
- Verify both **database state** and **registry publications**; do not merely assert that a listener method was called.

A multi-module system can have one event yet multiple **publications per target listener**. When counting publications, filter by event/target; never use registry row counts as the number of times code called `publishEvent`.

## 10. Verifying Architecture with ApplicationModules

Rollback tests verify runtime behavior. Add an architectural quality gate to prevent the `inventory` module from directly depending on internal entities or repositories of `orders`:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` checks the module dependency rules enforced by Spring Modulith, such as cyclic dependencies, access to unexposed types, and `allowedDependencies`. In the example, `inventory` uses `orders.events.OrderPlaced` through a valid named interface; direct access to `orders.internal.OrderRepository` will be flagged.

**Limitation:** `verify()` does not open transactions, run services, publish events, or verify listeners executed after commit. It complements module and integration tests rather than replacing them.

## 11. Edge Cases to Include in Tests

| Scenario | Expectation and test |
| --- | --- |
| Validation fails **before publishing** | `PublishedEvents` has no event; no committed data. |
| Exception thrown after `publishEvent` ran | `PublishedEvents` may contain the event; `AFTER_COMMIT` does not run; DB rolls back. |
| Transaction only marked `rollbackOnly` | Treated as rollback even if code throws no exception at the end of the callback. |
| Error in `BEFORE_COMMIT` listener forces rollback | `AFTER_COMMIT` listener does not run; before-commit listener may have caused external side effects. |
| Transaction commits successfully | `AFTER_COMMIT` listener runs, source DB keeps data; downstream side effects verified separately. |
| Test has outer `@Transactional` | Do not conclude commit occurred if Spring Test rolls back at test end; use `TransactionTemplate` or `TestTransaction` properly. |
| Registry starter not configured | "No publication after rollback" test passes falsely; include a commit control branch. |
| Listener runs async | Synchronize with condition-based waits/state observation; avoid immediate assertions or fixed sleeps. |
| Event published **outside** a transaction | Default `@TransactionalEventListener` does not run; do not treat that as proof of rollback handling. |
| Multiple target listeners | Check publications individually per target; do not treat one target completing as all completing. |

### Testing Non-Exception Rollbacks

Rollback can occur because code explicitly marks the transaction:

~~~java
tx.executeWithoutResult(status -> {
    publisher.publishEvent(event);
    status.setRollbackOnly();
});
~~~

This branch distinguishes exception-driven rollbacks from programmatic rollback requests. Both must prevent `AFTER_COMMIT` listeners from running.

## 12. CI Quality Gates for Rollback Requirements

An effective pipeline for this module should cover the following layers of protection:

| Quality gate | What it protects | Typical assertion |
| --- | --- | --- |
| **Module architecture test** | Module boundaries and dependency rules. | `ApplicationModules.of(...).verify()` passes. |
| **Module publication test** | Use case emits the right event and payload. | `PublishedEvents.ofType(...).matching(...)` has expected count. |
| **Rollback listener test** | `AFTER_COMMIT` does not run on rollback. | Probe `afterCommit == 0`, `afterRollback == 1`. |
| **Commit control test** | Listener is registered and works when source commits. | Probe `afterCommit == 1`, source data exists. |
| **Database test** | Source transaction data changes roll back. | `repository.existsById(id) == false`. |
| **Registry integration test** | No durable publication after rollback; retained on failing-listener commit branch. | Filter `findIncompletePublications()` by event ID. |
| **Async/recovery/idempotency test** | No lost publications and no duplicate side effects on retry. | Check completed/incomplete status, downstream data, processing markers. |

Integrate these tests into the project's standard CI test task, such as `./gradlew test` or `./mvnw test` if using the corresponding wrapper. Database tests must configure schema and transaction managers equivalent to production; async tests require timeouts and isolated fixtures.

Do not use a `PublishedEvents.isEmpty()` assertion to infer that rollback prevented event emission: that conclusion is **incorrect** if code invoked the publisher prior to rollback. Conversely, a test seeing only `afterCommit == 0` is insufficient if the listener was never registered; a commit control test is required.

## 13. Practice Exercise

The `payments` module executes:

~~~java
@Transactional
public void capture(UUID paymentId) {
    payments.markCaptured(paymentId);
    events.publishEvent(new PaymentCaptured(paymentId));
    fraudService.verifyOrThrow(paymentId);
}
~~~

The `accounting` module has a default `@TransactionalEventListener` to record ledger entries; the `audit` module has a standard `@EventListener` to send logs over HTTP.

Suppose `fraudService.verifyOrThrow` throws an unchecked exception causing the transaction to roll back.

**Questions:**

1. Can `PublishedEvents` observe `PaymentCaptured`?
2. Does the `accounting` listener run? Why or why not?
3. Might the `audit` listener have already sent the HTTP log?
4. Is the `PaymentCaptured` record in the Event Publication Registry committed alongside the failed transaction?
5. If a test only asserts the `AFTER_COMMIT` callback count is zero, what control test is needed?
6. If you want to guarantee zero `publishEvent` calls on the fraud-rejected path, how should you reorder or redesign the code?

**Suggested Answers:**

1. Yes. The `publishEvent` call occurred before the fraud check threw.
2. No. Its default listener phase is `AFTER_COMMIT`, whereas the source transaction rolled back.
3. Yes. Default `@EventListener` runs immediately; HTTP side effects are not undone when the database rolls back.
4. No, if registry persistence participates in the same source transaction, the publication written in that transaction also rolls back.
5. Run a use case that commits successfully to verify the `AFTER_COMMIT` listener is actually registered and executed.
6. Perform the fraud check **before** calling `publishEvent` when feasible and transaction-compatible. For errors that can occur afterward (such as commit failures), if the requirement is post-commit delivery only, use transactional listeners/registry/outbox by design; reordering code alone cannot eliminate all late rollbacks.

## 14. Evaluation Checklist

- [ ] Clearly state whether "not published" means **publisher not called**, **after-commit listener not executed**, or **no durable publication persisted**.
- [ ] Have genuine rollback tests, not just mocking an exception without a transaction.
- [ ] Rollback tests verify source data rolled back.
- [ ] Test that `AFTER_COMMIT` does not run on rollback and **does run** on successful commit.
- [ ] If observing `AFTER_ROLLBACK`, tests confirm the callback is invoked.
- [ ] Do not require `PublishedEvents` to be empty if code already published the event before rolling back.
- [ ] If business rules require never calling the publisher on validation failure, place guards before the call and test separately.
- [ ] Verify `@Transactional` configuration actually passes through a Spring proxy.
- [ ] Do not let an outer test transaction distort commit/rollback timing.
- [ ] If using Event Publication Registry, test both rollback **and** a commit control branch with a real listener.
- [ ] For external side effects, include appropriate after-commit, recovery, and idempotency mechanisms.
- [ ] Events belong to a module's public API; `ApplicationModules.verify()` runs alongside module/integration tests in CI.

**Conclusion:** When a transaction rolls back **after calling `publishEvent`**, the publish call has already happened and `PublishedEvents` can still observe it. What must be guaranteed and verified is that **after-commit transactional listeners do not run, source data does not commit, and same-transaction durable publications do not remain**. Combining rollback tests with commit control branches avoids false-green tests and protects Spring Modulith behavior across changes.
