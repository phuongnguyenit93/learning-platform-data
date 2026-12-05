# Transaction and Publication Timing Contracts

## 1. An Event Being Published Does Not Mean the Transaction Committed

An ordering service commonly writes data and publishes a domain event so another module can perform follow-up work:

```java
@Transactional
public void submitOrder(...) {
    repository.save(order);
    events.publishEvent(new OrderSubmitted(...));
}
```

Reading those two lines, it is easy to assume:

> When the listener sees `OrderSubmitted`, the order record has definitely been committed.

That conclusion is **not automatically true**.

At the moment `publishEvent(...)` is called, `submitOrder(...)`'s transaction may still be open. An ordinary synchronous `@EventListener` can be invoked immediately, before the transaction commits. If a subsequent exception causes the transaction to roll back, the listener may have already executed side effects such as sending emails or calling external HTTP services.

Even after switching the listener to `@TransactionalEventListener(phase = AFTER_COMMIT)`, critical questions remain:

- If there is no active transaction, does the listener run?
- If the database commit succeeds yet the listener fails, can the order still be rolled back?
- If the JVM stops right after commit, is the publication persisted for retry?
- If the listener runs again, how do you avoid sending notifications or writing data twice?
- If a test method is annotated with `@Transactional` and rolls itself back, does the test actually verify `AFTER_COMMIT` behavior?

The lesson **"Transaction and Publication Timing Contracts"** belongs to the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. We will use knowledge of transactions, `@ApplicationModuleTest`, event testing, databases, and integration testing to verify precisely **when a side effect is permitted to happen**, while protecting dependency rules between application modules via `ApplicationModules` and the CI quality gate.

**Core thesis:** a publication contract does not merely answer *which event is published*, but also *when it is published, inside which transaction, who handles it, and how failures recover*.

## 2. Terminology to Distinguish Before Writing Tests

| Concept | Meaning | Not Equivalent To |
| --- | --- | --- |
| **Publish domain event** | Code calls `ApplicationEventPublisher.publishEvent(...)` | Database committed or consumer finished processing |
| **Synchronous listener** | Ordinary handler invoked during the publish call on the same thread, under default multicaster config | Handler always runs after commit |
| **Transaction synchronization** | Callback bound to a transaction lifecycle | A durable queue surviving JVM crashes |
| **BEFORE_COMMIT** | Listener invoked during the phase before transaction commit | Commit is guaranteed to succeed |
| **AFTER_COMMIT** | Listener invoked after the transaction commits successfully | Delivery to broker is durable/exactly once |
| **AFTER_ROLLBACK** | Listener runs when the transaction rolls back | Prior external side effects automatically undo themselves |
| **AFTER_COMPLETION** | Listener runs when the transaction completes, commit or rollback | Knowing the outcome without checking further |
| **Event publication registry** | Mechanism tracking publications to transactional listeners when installed/configured | Distributed transaction between DB and Kafka |
| **Idempotency** | Repeated handling without duplicating business impact | Never receiving the event again |

The word "publication" is sometimes used in two senses. In this lesson:

1. **Domain publication:** publishing an event to Spring's application event infrastructure.
2. **External publication:** forwarding an event via an adapter to Kafka, RabbitMQ, HTTP webhooks, or external systems.

The two actions can follow one another, yet they are **not in the same transaction by default**.

## 3. Contract Card for a Transactional Use Case

Suppose the `orders` module receives a submit command and the `notifications` module sends confirmation.

| Component | Example Contract |
| --- | --- |
| **Command owner** | `orders` module |
| **Transaction owner** | `OrderSubmissionService.submit(...)` opens/joins the order-writing transaction |
| **Data to persist** | An `OrderRecord` owned by `orders` |
| **Publish condition** | Valid input, available stock, order creation accepted |
| **Event** | `orders.OrderSubmitted` in `orders`'s public API |
| **Condition for consumer side effects** | Only after the order-writing transaction commits successfully |
| **On transaction rollback** | Do not send notifications for the rolled-back order |
| **On post-commit consumer failure** | Cannot rewind the source commit; must record error and retry/remediate |
| **On duplicate event delivery** | Do not produce duplicate notification effects per idempotency contract |
| **Database tests** | Verify committed/rolled-back records per scenario |
| **Event tests** | Distinguish "event published" from "`AFTER_COMMIT` listener executed" |
| **Architecture gate** | `notifications` depends only on `orders`'s event API, never reading internal repositories |

The rows above are **assumed requirements for the example application**. A system might intentionally run a listener synchronously within a transaction or use a custom outbox. In that case, write a different contract; never blindly apply `AFTER_COMMIT` to every event.

## 4. Timeline of a Transaction and Publication

For a `@Transactional` service and an after-commit listener, the typical sequence is:

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as Orders service
    participant DB as Orders database
    participant P as Event publisher
    participant L as After-commit listener
    C->>S: submit(...)
    Note over S,DB: Transaction starts
    S->>DB: save(order)
    S->>P: publishEvent(OrderSubmitted)
    Note over P,L: AFTER_COMMIT listener registers synchronization
    S-->>C: method returns through transaction proxy
    Note over S,DB: Transaction manager flushes and commits
    DB-->>S: commit succeeds
    S->>L: post-commit callback
    Note over L: If async, work may continue on another thread
```

This diagram illustrates the **logical flow**; it does not guarantee callback ordering across every listener or transaction manager. Timing of `@Async`, event registries, and external adapters also depends on actual configuration.

On the rollback branch:

```mermaid
flowchart TD
    A["Start transaction"] --> B["Write order"]
    B --> C["publishEvent inside transaction"]
    C --> D{"Transaction outcome"}
    D -->|Commit succeeds| E["AFTER_COMMIT fires"]
    D -->|Rollback| F["AFTER_COMMIT does not fire"]
    E --> G["Listener triggers external side effect"]
    F --> H["Order rolled back; ensure no bogus side effects"]
```

**The trap:** an ordinary synchronous `@EventListener` can run right at step C, before knowing branch D. Therefore, never use it for irreversible side effects and rely solely on database rollback for correctness.

## 5. `@EventListener` vs. `@TransactionalEventListener`

### 5.1. Ordinary Listener: Runs When the Event Is Published

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class ImmediateOrderObserver {

    @EventListener
    void on(OrderSubmitted event) {
        // Under the default synchronous multicaster, this callback runs
        // right inside the publish thread, before the source commits.
    }
}
```

Under the default event multicaster configuration, such a listener typically runs synchronously on the publishing thread. If the listener throws an unchecked exception, it can propagate back to the publisher and mark the source transaction for rollback. However, if the multicaster is customized with an async executor or the listener has special configuration, thread and exception behavior can differ.

**Do not equate `@EventListener` with "always after commit."**

### 5.2. Transactional Listener: Binds Callbacks to Phases

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class CommittedOrderObserver {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderSubmitted event) {
        // Runs only in the callback after successful commit
        // of the transaction bound to the publication.
    }
}
```

`@TransactionalEventListener` registers handling against the Spring-managed transaction lifecycle. The default phase is **`AFTER_COMMIT`**; writing it explicitly makes the contract clear to readers.

When **no transaction is active**, the listener is **not invoked** by default unless `fallbackExecution = true` is set. Enabling fallback means the listener can run outside "after-commit" semantics, so do not use it to "patch over" a caller forgetting a transaction when the business contract requires a real commit.

### 5.3. Four Important Phases

| Phase | Relative Timing | Valid Use Cases | Pitfalls to Avoid |
| --- | --- | --- | --- |
| `BEFORE_COMMIT` | Before commit, while still able to influence outcome | Validation/preparing data needed in same transaction | Never send "guaranteed success" emails before commit |
| `AFTER_COMMIT` | After transaction commits successfully | Triggering notifications, indexing, externalization | Exceptions here do not roll back the source commit |
| `AFTER_ROLLBACK` | After transaction rolled back | Auditing/cleanup per failure contract | Do not assume external side effects sent out-of-JVM undo themselves |
| `AFTER_COMPLETION` | When transaction finishes, commit or rollback | Telemetry/cleanup that must always run | Do not treat every completion as success |

**`BEFORE_COMMIT` does not guarantee commit will succeed:** the database can reject the commit or another synchronization can fail. **`AFTER_COMMIT` does not guarantee side effects completed:** if the listener is async or sends to a broker, further work happens after the callback.

## 6. Running Example: Orders, Inventory, and Notifications

Sample application:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java
│   ├── OrderSubmitted.java
│   ├── OrderSubmissionService.java
│   └── internal/
│       └── persistence/
│           ├── OrderRecord.java
│           └── OrderRepository.java
├── inventory/
│   ├── InventoryAvailability.java
│   └── internal/
│       └── StockAdapter.java
└── notifications/
    ├── package-info.java
    └── internal/
        ├── OrderNotificationListener.java
        └── NotificationPort.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── orders/OrderPublicationContractTest.java
└── orders/TransactionPhaseContractTest.java
```

Under standard default module detection, `orders`, `inventory`, and `notifications` are application modules. `orders.internal.persistence` belongs to `orders`; `inventory.internal` belongs to `inventory`. Module names and API exposure must be verified against the live model if the project customizes module detection.

### Intentional Dependency Diagram

```mermaid
flowchart LR
    O["orders · write DB + publish event"] -->|inventory API| I["inventory"]
    N["notifications · consumer"] -->|OrderSubmitted public event| O
    O -.->|No direct call| N
    N -.->|No import| R["orders.internal.OrderRepository"]
```

The key point is that `orders` publishes events without directly depending on `notifications`. Consumers reference the source module's public event type.

### 6.1. Spring Boot Root

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 6.2. Public API of the `inventory` Module

```java
// src/main/java/com/example/shop/inventory/InventoryAvailability.java
package com.example.shop.inventory;

public interface InventoryAvailability {

    boolean hasStock(String sku, int quantity);
}
```

`orders` is permitted to use this API. In `STANDALONE` module tests, `inventory.internal.StockAdapter` does not need to start; you can provide `@MockitoBean InventoryAvailability` when testing source module rules.

### 6.3. Public Event of the `orders` Module

```java
// src/main/java/com/example/shop/orders/OrderSubmitted.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderSubmitted(
    UUID eventId,
    String orderId,
    String sku,
    int quantity,
    Instant occurredAt
) {
}
```

Placing the event in `orders`'s base package lets consuming modules reference the public API under default conventions. `eventId` identifies a **logical event**; `orderId` identifies the aggregate. Both keys serve distinct purposes for retries/deduplication.

### 6.4. Entity and Repository Owned by `orders`

```java
// src/main/java/com/example/shop/orders/internal/persistence/OrderRecord.java
package com.example.shop.orders.internal.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderRecord {

    @Id
    private String id;

    private String sku;
    private int quantity;

    protected OrderRecord() {
    }

    public OrderRecord(String id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

```java
// src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java
package com.example.shop.orders.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderRecord, String> {
}
```

A JPA entity is not itself a Spring singleton bean. Spring Data creates a proxy for `OrderRepository` when JPA/repository registration and `EntityManagerFactory` are properly configured.

**Ownership:** both types live inside `orders`'s internals and do not become APIs that `notifications` may inject merely because both modules share a database.

## 7. Transaction Boundary in the Source Service

Real service in the `orders` module:

```java
// src/main/java/com/example/shop/orders/OrderSubmissionService.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.orders.internal.persistence.OrderRecord;
import com.example.shop.orders.internal.persistence.OrderRepository;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderSubmissionService {

    private final InventoryAvailability inventory;
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    public OrderSubmissionService(
            InventoryAvailability inventory,
            OrderRepository repository,
            ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public String submit(
            String orderId, String sku, int quantity) {

        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid order input");
        }

        if (!inventory.hasStock(sku, quantity)) {
            throw new IllegalStateException(
                "Stock unavailable: " + sku);
        }

        repository.save(
            new OrderRecord(orderId, sku, quantity));

        events.publishEvent(
            new OrderSubmitted(
                UUID.randomUUID(),
                orderId,
                sku,
                quantity,
                Instant.now()));

        return "SUBMITTED:" + orderId;
    }
}
```

**Practical realities about this snippet:**

1. `@Transactional` takes effect when the method is called **through a Spring-managed proxy** with a proper transaction manager. Calling `this.submit(...)` from another method on the same bean can bypass the default transaction proxy.
2. `repository.save(...)` may not flush/commit to the database immediately upon returning. In JPA, SQL/constraints may only be checked on flush or commit.
3. `events.publishEvent(...)` is invoked **inside the transaction**, before knowing whether commit succeeds.
4. This service **does not guarantee exactly-once** for two identical HTTP commands. `UUID.randomUUID()` generates a new ID per execution; business idempotency is needed if required by the use case.
5. The example does not yet include payments, inventory reservation, or a durable event outbox. Never interpret `SUBMITTED` as "paid."
6. Production requires schemas/migrations, unique order ID policies, constraint error handling, and proper timestamps/clocks.

The difference between **save called**, **flush executed**, and **commit completed** is the root cause of many flawed event tests.

## 8. Post-Commit Listener in the Receiving Module

Inside `notifications`, you can use `@TransactionalEventListener` to process only committed orders:

```java
// src/main/java/com/example/shop/notifications/internal/OrderNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderNotificationListener {

    private final NotificationPort notifications;

    OrderNotificationListener(NotificationPort notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderSubmitted event) {
        notifications.sendSubmissionConfirmation(
            event.eventId(), event.orderId());
    }
}
```

Internal interface of the receiving module:

```java
// src/main/java/com/example/shop/notifications/internal/NotificationPort.java
package com.example.shop.notifications.internal;

import java.util.UUID;

public interface NotificationPort {

    void sendSubmissionConfirmation(
        UUID eventId, String orderId);
}
```

In a real application, a `NotificationPort` implementation is needed. Listener tests can supply a fake or Mockito bean; production adapters might call an email provider or messaging. Out-of-JVM adapter behavior is not verified merely by the listener receiving an event.

With `AFTER_COMMIT`, the port call only begins once the synchronized transaction commits successfully. However, if `sendSubmissionConfirmation(...)` fails, **the order is already committed and will not roll back**. The contract must define how failures are logged, retried, dead-lettered, or surfaced.

### 8.1. Variant Using `@ApplicationModuleListener`

Spring Modulith provides a combined annotation for application module listeners:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationModuleListener {

    private final NotificationPort notifications;

    OrderNotificationModuleListener(NotificationPort notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        notifications.sendSubmissionConfirmation(
            event.eventId(), event.orderId());
    }
}
```

This is an **alternative** to the listener in the previous example, **not two listeners to register simultaneously**. Keeping both classes active in production would send **two notifications** per event.

In standard Spring Modulith versions, `@ApplicationModuleListener` combines after-commit listener behavior with asynchronous execution and a fresh transaction for handling; check your project's exact API/version. Key prerequisites remain: the source must have a proper transaction, async/listener infrastructure must be active, and outcomes must be asserted under eventual consistency.

**Do not interpret this annotation as an end-to-end exactly-once guarantee.** Registries, backends, retries, and consumer idempotency remain separate design concerns.

## 9. A Subtle Bug: Writing to the Database in an After-Commit Callback

Consider this listener:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(OrderSubmitted event) {
    notificationRepository.save(
        new NotificationRecord(event.orderId()));
}
```

This is an **illustrative snippet** with an assumed repository/entity. The issue is that the source transaction has already committed. Some transactional resources may still be bound to the thread during the after-commit callback, yet new writes **must not be assumed to be committed by the already-finished transaction**.

When you need to write new state after commit, open an independent transaction via Spring's proxy mechanism.

Example:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationResultWriter {

    private final NotificationResultRepository repository;

    public NotificationResultWriter(
            NotificationResultRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(OrderSubmitted event) {
        repository.save(
            new NotificationResult(
                event.eventId().toString(),
                event.orderId()));
    }
}
```

`NotificationResultRepository` and `NotificationResult` are types in `notifications` **assumed to be declared**; the snippet demonstrates only transaction boundaries, not a standalone runnable file. The listener calls another bean:

```java
@Component
class RecordingAfterCommitListener {

    private final NotificationResultWriter writer;

    RecordingAfterCommitListener(
            NotificationResultWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderSubmitted event) {
        writer.record(event);
    }
}
```

The final snippet omits package/imports because it only illustrates the listener call. Crucially, `record(...)` is a **public method on another Spring bean**, invoked through its proxy; `REQUIRES_NEW` must not be bypassed by self-invocation.

### Why Does a New Transaction Matter?

- The order-writing transaction has already committed.
- Recording notification state is a separate unit of work.
- If this work fails, the order does **not** revert to uncommitted.
- Retries/deduplication must ensure re-processing does not create duplicate records.

Even a new transaction does not merge two database transactions into one atomic transaction. If business rules demand all-or-nothing across both sides, change the boundary design rather than just slapping on `REQUIRES_NEW`.

## 10. An After-Commit Callback Can Run Asynchronously

With `@Async` or `@ApplicationModuleListener` having async semantics:

```mermaid
sequenceDiagram
    participant ORD as Orders transaction
    participant DB as Database
    participant EX as Async executor
    participant L as Notifications listener
    ORD->>DB: commit
    DB-->>ORD: commit OK
    ORD->>EX: schedule after-commit work
    ORD-->>ORD: caller may continue/receive response
    EX->>L: handle(OrderSubmitted)
    L-->>EX: succeeds or fails
```

**Do not write tests like:**

```java
orders.submit("ORD-9", "SKU-1", 1);
verify(notificationPort).sendSubmissionConfirmation(...);
```

and expect the assertion to always pass when the listener runs on another thread. Returning from `submit(...)` only proves the synchronous portion and source transaction passed through the proxy; async work may still be running.

Instead, wait for an **observable business condition** with a bounded timeout, for example:

```java
// Pseudocode inside an integration test that already has
// a notificationPort mock and a genuinely committed event.
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        verify(notificationPort)
            .sendSubmissionConfirmation(eventId, "ORD-9"));
```

`await()` is an Awaitility API, and `eventId` must be obtained by the test from data/events. This snippet is illustrative, not a standalone runnable test. Spring Modulith Test also offers the `Scenario` utility to stimulate behavior and wait for matching events/state on supported versions.

Do not use `Thread.sleep(1000)` as your primary synchronization: it may happen to pass locally while turning flaky on slower CI runners. For async handling, always define **timeouts, success states, and observable failures**.

## 11. What Does `PublishedEvents` Prove and Not Prove?

In `@ApplicationModuleTest`, `PublishedEvents` lets you verify events published by the behavior under test.

A source module test:

```java
// src/test/java/com/example/shop/orders/OrderPublicationContractTest.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class OrderPublicationContractTest {

    @Autowired
    OrderSubmissionService orders;

    @MockitoBean
    InventoryAvailability inventory;

    @Test
    void submitsAndPublishesDomainEvent(
            PublishedEvents events) {
        given(inventory.hasStock("SKU-1", 2))
            .willReturn(true);

        String result =
            orders.submit("ORD-1", "SKU-1", 2);

        assertThat(result).isEqualTo("SUBMITTED:ORD-1");

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.sku())
                    .isEqualTo("SKU-1");
                assertThat(event.quantity())
                    .isEqualTo(2);
                assertThat(event.eventId()).isNotNull();
                assertThat(event.occurredAt()).isNotNull();
            });
    }

    @Test
    void rejectsInvalidInputBeforePublication(
            PublishedEvents events) {
        assertThatThrownBy(() ->
            orders.submit("ORD-2", "SKU-1", 0))
            .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderSubmitted.class))
            .isEmpty();
    }
}
```

**Running requirements:** because `OrderSubmissionService` uses a real JPA repository in the same module, the module test needs compatible JPA infrastructure, a DataSource, schemas/migrations, and fixtures. `@MockitoBean InventoryAvailability` only replaces the external module API, **not `orders`'s repository**.

`@MockitoBean` exists from Spring Framework 6.2 onward; on older Spring Boot stacks, use the compatible `@MockBean`. Avoid arbitrarily mixing annotation/mock override mechanisms.

### Explicit Boundaries

| Assertion | What It Protects | What It Does Not Protect |
| --- | --- | --- |
| `PublishedEvents.ofType(...)` non-empty | Service called publish with matching event | Post-commit listener ran |
| Payload assertions | Domain event carries right data | JSON/Kafka schema compatibility |
| No event on validation failure | No domain publication on error branch | Side effects from another earlier call |
| Repository holds record after success call | Data was persisted under test setup | Broker received the event |
| Listener test shows outcome after commit | Consumer processes when source transaction commits | Exactly-once across crashes/retries |
| Publication registry test | Registry persists/tracks properly when configured | End-to-end delivery without loss/duplication in all cases |

**Especially important:** `PublishedEvents` records events when published. It is **not a certificate that the transaction committed**. An event can be published inside a transaction that subsequently rolls back, and tests within scope may still observe the publication call.

## 12. Tests with `@Transactional` Roll Back by Default: The `AFTER_COMMIT` Trap

Consider this scenario:

```java
@ApplicationModuleTest
@Transactional
class MisleadingCommitTest {

    @Autowired
    OrderSubmissionService orders;

    @MockitoBean
    InventoryAvailability inventory;

    @Test
    void assertsPublicationButNotCommit(
            PublishedEvents events) {
        given(inventory.hasStock("SKU-1", 1))
            .willReturn(true);

        orders.submit("ORD-TX-1", "SKU-1", 1);

        assertThat(events.ofType(OrderSubmitted.class))
            .isNotEmpty();
    }
}
```

The example omits imports to focus on annotation meaning; running it requires a test database and schema as before.

In a Spring Test-managed `@Transactional` test, the test transaction typically **rolls back after the method finishes**. A `@Transactional` service using default `REQUIRED` propagation can join the **test's transaction**, never committing when `orders.submit(...)` returns.

Consequently:

1. The test sees the event in `PublishedEvents`.
2. No successful commit has occurred at assertion time.
3. `AFTER_COMMIT` listeners may **not run** because the test transaction rolls back.
4. Order data written inside the test transaction can be rolled back.
5. A green test proves only the **publication call**, not the "notification after commit" contract.

That is why a test checking publication conditions and a test checking transaction phases must **separate their goals**.

### 12.1. Controlling Commits with `TestTransaction`

When using Spring Test-managed transactions and needing a real commit inside a test, Spring Test provides `TestTransaction`:

```java
// Inside a @Transactional test method
// with an active test transaction.
orders.submit("ORD-TX-2", "SKU-1", 1);

TestTransaction.flagForCommit();
TestTransaction.end(); // Ends/commits the current test transaction.

// Only after this point inspect AFTER_COMMIT callbacks,
// database state, or eventual consumer side effects.
```

`TestTransaction` belongs to `org.springframework.test.context.transaction.TestTransaction`. The snippet assumes all beans are present, stock mocks are stubbed, and the method runs inside a Spring Test-managed transaction. If the listener is asynchronous, **wait for completion conditions** after `end()`.

**Data warning:** when committing for real in a test, default rollback no longer cleans up for you. Use independent fixtures and explicit cleanup so tests do not leak state across classes/tests.

`TestTransaction.flagForRollback()` is also useful when explicitly ending a test transaction with rollback and verifying `AFTER_COMMIT` callbacks were **not** invoked.

## 13. Deterministically Testing Phases with `TransactionTemplate`

To verify `AFTER_COMMIT` semantics without relying on emails or async listeners, we can register **a synchronous test listener** recording events into an in-memory probe.

This is a dedicated transaction-phase test; it does **not** prove Kafka, emails, or the publication registry. It protects two things:

- Publishing an event inside a transaction **does not cause `AFTER_COMMIT` callbacks to run before commit**.
- Rollback **does not trigger** `AFTER_COMMIT` callbacks.

### 13.1. Complete Phase-Level Test

```java
// src/test/java/com/example/shop/orders/TransactionPhaseContractTest.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class TransactionPhaseContractTest {

    @Autowired
    PlatformTransactionManager transactionManager;

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    AfterCommitProbe probe;

    @MockitoBean
    InventoryAvailability inventory;

    @BeforeEach
    void clearProbe() {
        probe.clear();
    }

    @Test
    void invokesListenerOnlyAfterSuccessfulCommit() {
        var transactions =
            new TransactionTemplate(transactionManager);

        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(event("ORD-10"));

            // Still inside the transaction:
            assertThat(probe.ids()).isEmpty();
        });

        // executeWithoutResult returns after transaction completion;
        // probe is a synchronous transactional listener.
        assertThat(probe.ids())
            .containsExactly("ORD-10");
    }

    @Test
    void doesNotInvokeAfterCommitListenerOnRollback() {
        var transactions =
            new TransactionTemplate(transactionManager);

        assertThatThrownBy(() ->
            transactions.executeWithoutResult(status -> {
                publisher.publishEvent(event("ORD-11"));
                throw new IllegalStateException(
                    "Rollback deliberately");
            }))
            .isInstanceOf(IllegalStateException.class);

        assertThat(probe.ids()).isEmpty();
    }

    private static OrderSubmitted event(String orderId) {
        return new OrderSubmitted(
            UUID.randomUUID(),
            orderId,
            "SKU-1",
            1,
            Instant.parse("2026-01-01T00:00:00Z"));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfiguration {

        @Bean
        AfterCommitProbe afterCommitProbe() {
            return new AfterCommitProbe();
        }
    }

    static class AfterCommitProbe {

        private final List<String> observed =
            new CopyOnWriteArrayList<>();

        @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
        public void on(OrderSubmitted event) {
            observed.add(event.orderId());
        }

        List<String> ids() {
            return List.copyOf(observed);
        }

        void clear() {
            observed.clear();
        }
    }
}
```

**Requirements to run:**

1. A suitable `PlatformTransactionManager` exists in the test context, e.g., from JPA/DataSource configured for `orders`.
2. The static nested `@TestConfiguration` is loaded as a bean by Spring Boot Test.
3. `AfterCommitProbe` uses a **synchronous** `@TransactionalEventListener`, not an async `@ApplicationModuleListener`; thus asserting immediately after `TransactionTemplate` is valid.
4. To ensure `TransactionTemplate` starts/ends its own transaction, the test class must **not** carry an outer Spring Test transaction (e.g., `@Transactional` on class/method). With an outer transaction, the template's `REQUIRED` propagation may simply join without committing.
5. Never share the same mutable probe across parallel tests without controlling state. `@BeforeEach` resets are only safe when methods do not concurrently touch the shared bean.

This test demonstrates observing **phases**. It does not prove a committed transaction persisted a real order; that requires repository/database assertions.

### Why Not Choose `Thread.sleep(...)`?

The probe runs synchronously after commit, so guessing millisecond delays is unnecessary. When testing a real async production listener, write a separate test awaiting eventual state rather than altering this probe's synchronicity in an uncontrolled attempt to "look realistic."

## 14. Testing Real Database Commits and Rollbacks

The phase test above does not replace a persistence integration test. To verify the contract:

> After a successful submit, the order exists in the database; if the transaction rolls back, the order does not exist and the `AFTER_COMMIT` listener produces no side effects.

We need a test with:

- Real `OrderRepository` and `OrderRecord` entity.
- A `PlatformTransactionManager` managing the same DataSource.
- Controlled schemas/migrations and fixtures.
- Explicit transaction termination.
- Assertions re-reading data **after** commit or rollback from a fresh transaction.
- A test listener/probe or adapter receiving observable side effects.

### 14.1. PostgreSQL Testcontainers: Infrastructure Skeleton

```java
// src/test/java/com/example/shop/orders/OrdersDatabaseContractTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class OrdersDatabaseContractTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void verifiesCommittedOrderAndEventContract() {
        // Inject real service/repository/probe.
        // Submit via @Transactional service proxy.
        // Assert record exists in a fresh transaction.
        // Assert AFTER_COMMIT listener was invoked as required.
    }
}
```

This is a **configuration skeleton**, not a complete integration test. You must add Spring Data JPA, PostgreSQL driver, Testcontainers dependencies, migrations/schema for the `orders` table, module beans, and concrete assertions. `@DynamicPropertySource` supplies only JDBC properties—it **does not create schemas**, and `@ApplicationModuleTest` only selects business module scope.

Since `OrderSubmissionService` requires `InventoryAvailability` from `inventory`, a `STANDALONE` test may need `@MockitoBean InventoryAvailability` or an integration mode loading real dependencies. If the goal is `orders`'s transaction, mocking the stock API makes sense; if real inventory locking/transactions are needed, expand the test to the appropriate integration level.

### 14.2. "Save Was Called" Differs from "Committed"

An assertion like:

```java
verify(repository).save(any(OrderRecord.class));
```

does not prove a record exists after commit when `repository` is a Mockito mock. Similarly, reading an entity within the same persistence context before flushing may confirm in-memory state without confirming database constraints were satisfied.

When testing SQL/JPA, keep the real repository/`EntityManager`, commit or flush per test goal, clear the persistence context when needed, and read state from an appropriate transaction. Data must be cleaned up after tests that commit.

## 15. Why `AFTER_COMMIT` Does Not Mean "Reliable Delivery"

Suppose:

1. The transaction saving `OrderRecord` commits successfully.
2. The `AFTER_COMMIT` listener prepares to send an email.
3. The JVM crashes before sending or before confirming the outcome.
4. The database has the order, yet no email was sent.

Merely using `@TransactionalEventListener` **does not create a durable queue**. The post-commit failure window is part of the operational contract and requires a recovery strategy.

Options depending on requirements:

| Strategy | Strengths | Limitations |
| --- | --- | --- |
| Post-commit listener without persistence | Simple for non-critical or recomputable side effects | Work can be lost if the process stops |
| Spring Modulith event publication registry with suitable backend | Tracks outstanding publications and supports resubmission per config | Does not guarantee external services process exactly once |
| Transactional outbox | Writes outbox in same transaction as business data; worker sends later | Needs polling/CDC/retries, dedup, and operations |
| Direct message broker | Provides routing/retention/consumer groups | No automatic atomic commit with source database |
| Synchronous API call before commit | Caller receives early response | Out-of-DB side effects cannot roll back if DB commit fails |

No option completely eliminates consumer retries and idempotency. The key is choosing the **required reliability level** and writing integration tests for that exact contract.

## 16. Spring Modulith Event Publication Registry: Understanding Responsibilities Accurately

Spring Modulith provides an **Event Publication Registry** for publications to transactional event listeners when configured with supporting modules and an appropriate persistence backend.

Conceptually:

```mermaid
flowchart TD
    E["Domain event published inside transaction"] --> R["Registry records publication to process"]
    R --> C{"Source transaction"}
    C -->|Rollback| X["Data/publication roll back together"]
    C -->|Commit| W["Publication eligible/awaiting handling"]
    W --> L["Listener processes"]
    L -->|Success| D["Mark publication completed"]
    L -->|Failure/crash| U["Outstanding publication needs recovery"]
    U --> Q["Resubmit per configured policy"]
    Q --> L
```

This diagram is **conceptual**. Exact details of recording publications, when completion is marked, resubmission mechanisms, and supported backends depend on the Spring Modulith version, installed starters/modules, and application configuration.

### Things to Verify Instead of Assuming

- Is the registry actually enabled with a durable backend?
- Does the publication record participate in the source transaction as required?
- When a listener throws an exception, what happens to outstanding/completed state?
- After a restart, is there a mechanism resubmitting outstanding publications, and how is it triggered?
- Does resubmission preserve event identity and payload?
- Are consumers idempotent when the same event is redelivered?
- If marking completed fails after a side effect succeeded, does that cause duplicates?
- With Kafka externalization, does tracking cover a specific **acknowledgement** or only the send callback?

**The registry is not a distributed transaction** between the source database and email/Kafka. It manages publications according to framework semantics, yet actual delivery contracts still require tests at the observation points users care about.

## 17. Four Failure Windows to Put into Your Test Plan

| Failure Timing | Possible Order State | Possible Notification State | Contract to Protect |
| --- | --- | --- | --- |
| **Before commit** | Rolled back | Must not produce post-commit side effects | `AFTER_COMMIT` listener does not run |
| **Commit fails** | Does not exist / commit incomplete | Must not send | Constraint/DB error handling |
| **After commit, before listener** | Committed | Not yet processed | Publications must be tracked/retried if durability is required |
| **After side effect, before marking completed** | Committed | May already be sent | Duplicate handling must be safe/idempotent |

These windows are the root cause of many "order created without email" or "one order received two emails" incidents. Happy-path-only tests asserting "listener called once" leave all four windows unprotected.

### 17.1. When a Post-Commit Listener Fails, Exceptions Cannot Rewind the Source

Do not write business logic assuming that catching an exception from a post-commit listener will roll back the database order. The transaction is already complete. If sending notifications is a **mandatory condition for returning success**, the design may need a different boundary or an explicit intermediate state such as `PENDING_NOTIFICATION`.

Eventual consistency must be modeled transparently in APIs and UIs, not merely arise as an accidental side effect of `@Async`.

## 18. Idempotency: Post-Commit Handlers Can Be Called Again

Systems providing **at-least-once delivery** or resubmitting incomplete listener executions mean an event can be processed multiple times.

Suppose `OrderSubmitted` carries `eventId`. A consumer can use a `processed_events` table or unique constraint to record execution:

```text
processed_events
  event_id         VARCHAR / UUID  PRIMARY KEY
  processed_at     TIMESTAMP
  consumer_name    VARCHAR
```

Conceptual pattern:

1. Receive event.
2. Check/claim `eventId` via transaction/unique constraint to prevent races.
3. If already processed, skip **duplicate side effects**.
4. If not processed, apply data changes in an appropriate transaction.
5. Mark completion atomically enough for internal data.
6. For external DB-less side effects like email/HTTP, design idempotency keys or deduplicating adapters.

**It is unsafe** to rely solely on:

```java
if (!processedIds.contains(eventId)) {
    sendEmail();
    processedIds.add(eventId);
}
```

in a singleton `HashSet`. That approach breaks across JVM crashes, multiple instances, concurrent execution, or failures occurring between `sendEmail()` and `add(...)`.

### Event Identity vs. Business Identity

- `eventId`: one logical event; must stay **stable when retrying the same event**.
- `orderId`: aggregate/business key.
- `requestId`/idempotency key: if present, represents a retried command.

Two submit commands with the same `orderId` in the demo code can generate two distinct `eventId`s. If the contract says "each order can be submitted only once", you need a unique business key/constraint and command idempotency tests in `orders`, not just `eventId` deduplication in `notifications`.

## 19. Transaction Propagation: `REQUIRES_NEW`, `REQUIRED`, and Self-Invocation

### 19.1. `REQUIRED` Usually Joins an Existing Transaction

`OrderSubmissionService.submit(...)` uses `@Transactional` with default propagation `REQUIRED`. When called from an active transaction (such as a Spring Test-managed transaction), it usually **joins that transaction**.

This explains why a service method returns without committing yet: the proxy merely finished a call nested inside an outer transaction.

### 19.2. `REQUIRES_NEW` Creates a Separate Transaction

A bean using:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordNotification(...) {
    // Write notification state in a separate transaction.
}
```

can execute an independent unit of work, even when called from a post-commit listener. However:

- If connection pools/resources are exhausted, the new transaction can still fail.
- If the listener sends email and then records state, crashing in between can cause duplicates on retry.
- A new transaction does not make out-of-JVM side effects atomic with the database.
- Plain self-invocation can bypass Spring proxies so the annotation does not apply.

### 19.3. Never Slap On Annotations Without Testing Boundaries

Having `@Transactional` on a method does not guarantee every call passes through a proxy. Test observable transaction outcomes and review:

- Is the class/method Spring-managed?
- Is the method invoked through a Spring bean proxy?
- Does the chosen transaction manager match the right DataSource/resource?
- Does propagation join another transaction?
- Are async threads involved where thread-local transactions do not propagate automatically?

The contract lies in **commit/rollback behavior**, not the presence of an annotation in source code.

## 20. Exceptions, Checked Exceptions, and Rollback Rules

Spring transactions by default roll back on unchecked exceptions (`RuntimeException` and `Error`); checked exceptions may not trigger rollback unless configured (depending on version settings).

Example:

```java
@Transactional(rollbackFor = PaymentRejectedException.class)
public void placeOrder(...) throws PaymentRejectedException {
    // If PaymentRejectedException is a checked exception,
    // rollbackFor states explicit rollback intent.
}
```

`PaymentRejectedException` is an illustrative type in the example. In some frameworks/versions or global configurations, default rollback rules may be customized; always verify against real configuration.

**Dangerous situation:** business code catches an exception, logs it, and returns "success" while the transaction still commits. Or a synchronous listener already sent an email before the service throws an unchecked exception rolling back the database.

Your test plan should cover:

- Business exception thrown **before publish**: no event emitted.
- Exception thrown **after publish but before commit**: `AFTER_COMMIT` listener does not run.
- Commit fails on unique constraint: `AFTER_COMMIT` listener does not run.
- Post-commit listener fails: order stays committed, publication/retry state managed per contract.
- Checked exception: rollback/commit obeys declared rules.

Do not assert only exception types; assert **post-transaction data** and related side effects.

## 21. Post-Commit Events and Module Boundaries

Why does this topic belong in **Architectural contracts** rather than just transaction programming?

Because publication timing determines **the responsibilities of two modules**:

- `orders` owns the order-creation transaction and the `OrderSubmitted` API.
- `inventory` exposes the stock-checking API; `orders` must not import `inventory.internal`.
- `notifications` owns notification side effects and knows only `orders.OrderSubmitted`.
- A post-commit notification failure must not make `orders` reach into `notifications`'s internal repository.
- If publication recovery is required, the recovery component must have a clear owner/module and backend.

### 21.1. Declaring Allowed Dependencies

Example:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

And on the receiving module:

```java
// src/main/java/com/example/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.notifications;
```

These names assume the default module model. `allowedDependencies` specifies **permitted architectural relationships**, without registering beans or controlling transactions.

Code dependency direction:

```text
orders -> inventory.InventoryAvailability       (synchronous API call)
notifications -> orders.OrderSubmitted          (consumes public event)
orders -X-> notifications.internal.*            (no direct dependency)
notifications -X-> orders.internal.persistence  (no accessing owner DB)
```

### 21.2. Architecture Verification

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` catches boundary/dependency violations modeled by Spring Modulith, such as internal package access, cycles, and violated `allowedDependencies`. It does not require starting a full `ApplicationContext`.

However, it **does not prove** post-commit listeners ran, registries saved publications, SQL committed, or Kafka delivered messages. Therefore, architecture tests must accompany module tests and integration tests.

## 22. Verifying the Receiving Module Side

An `@ApplicationModuleTest` located in package `notifications` usually bootstraps the receiving module. Its goal is verifying:

1. The production listener is actually registered with the contracted phase.
2. An event inside a **committed** transaction leads to notification output.
3. An event inside a **rolled-back** transaction produces no post-commit side effects.
4. Asynchronous work finishes before assertions.
5. Failures/duplicate deliveries are handled safely.

### 22.1. Contract Tests Must Not Mistake Test Doubles for Real Listeners

If you mock `OrderNotificationListener` itself, you only verify Mockito setup, never executing listener code. Instead:

- Keep the real listener.
- Mock/fake `NotificationPort` when targeting listener behavior.
- Ensure a transaction manager exists when testing commit phases.
- If email/Kafka adapters need verification, keep real adapters or use dedicated test servers/brokers.

### 22.2. Example Listener Test Structure

```java
// Sketch of a test containing the real listener in notifications.
// Needs PlatformTransactionManager, NotificationPort test double,
// and compatible async/event configuration.
@ApplicationModuleTest
class NotificationHandlingContractTest {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    PlatformTransactionManager transactionManager;

    @MockitoBean
    NotificationPort notifications;

    @Test
    void sendsOnlyAfterTransactionCommits() {
        new TransactionTemplate(transactionManager)
            .executeWithoutResult(status ->
                events.publishEvent(orderSubmitted("ORD-20")));

        // If @ApplicationModuleListener is async:
        // use await()/Scenario to wait for notificationPort invocation.
        // Verify orderId/eventId and negative rollback case.
    }
}
```

This is a **sketch**: `orderSubmitted(...)` is an assumed test factory; the snippet omits imports, transaction/JPA setup, and concrete assertions intentionally for learners to complete in a real application. Do not claim this is immediately runnable as-is.

If `notifications` lacks a repository/transaction manager under `STANDALONE` scope without configured test infrastructure, supply appropriate transaction infrastructure or design an integration test with required real dependencies. `@ApplicationModuleTest` does not automatically create a transaction manager merely because a listener uses `@ApplicationModuleListener`.

## 23. Differences Between "Published", "Committed", "Handled", and "Delivered"

A trustworthy test must name the exact guarantee level:

| Level | Observable Signal | Suitable Test |
| --- | --- | --- |
| **Published** | Domain event emitted in Spring context | `PublishedEvents` |
| **Committed** | Source transaction committed; re-read data persists | Repository/JPA integration; transaction management |
| **Eligible for handling** | `AFTER_COMMIT` listener qualified to run | Phase test/probe |
| **Handled** | Real listener completes business action | Listener/module integration + state/port assertions |
| **Persistently recorded for retry** | Registry/outbox shows outstanding/completed state | Backend publication integration |
| **Sent/acknowledged by broker** | Producer receives adapter-contract result | Kafka/RabbitMQ integration |
| **Consumed** | Consumer actually processes and persists state | Consumer integration/E2E |
| **Exactly-once business effect** | No duplicate impact across retry/duplicate scenarios | Idempotency tests + persistence/unique constraints |

This table also makes clear why **a single check** cannot replace the whole chain.

For example, green `PublishedEvents` + green `OrderRepository.findById` does not prove `notifications` sent notifications. Conversely, a mocked email called inside a synchronous listener does not prove the source database committed.

## 24. Transactional Event Externalization to Kafka/RabbitMQ

When events go out to a broker, additional contracts are needed:

- Which topic/exchange/routing key?
- How are event name, schema version, payload, and aggregate ID mapped?
- Does the adapter run before or after commit?
- Is there a publication registry/outbox to recover from crash windows?
- What does producer acknowledgement mean?
- When are consumer offsets committed relative to database side effects?
- Are retries, dead-letter queues, and idempotency handled?

```mermaid
flowchart LR
    O["orders DB transaction"] -->|domain publish| P["Event infrastructure"]
    P -->|after commit / registry| E["Externalization adapter"]
    E --> K["Kafka/RabbitMQ"]
    K --> C["Consumer"]
    C --> R["Consumer data/state"]
```

**Never treat a broker send as an atomic part of a JPA transaction merely because the method was called inside `@Transactional`.** When high durability is needed, design outboxes/registries/recovery and verify with integration tests.

### 24.1. Adapter Tests Must Not "Mock Away" the Broker

If the goal is solely testing domain-to-message mapping, mapper unit tests suffice.

If the goal is real Kafka:

- Use a test broker/Testcontainers and proper serializers.
- Verify keys/topics, schemas, and acknowledgements per API.
- Assert consumers read payloads and process properly.
- Test failure/retry/duplicate cases.
- Do not just `verify(kafkaTemplate).send(...)` and declare the message reached the broker.

An `orders` module test in `STANDALONE` may intentionally omit another module's externalization adapter; that is proper when testing pure domain behavior.

## 25. Common Failure Modes and Investigation Paths

| Symptom | Possible Cause | Check First |
| --- | --- | --- |
| `PublishedEvents` has event, listener does not run | Listener outside module test scope or transaction rolled back | Module bootstrap, phase, transaction tests |
| `@TransactionalEventListener` does not run when published outside a transaction | Default `fallbackExecution = false` | Is a transaction active? |
| Listener runs before DB commits | Synchronous `@EventListener` instead of `AFTER_COMMIT` | Annotations and event multicaster |
| Post-commit listener writes DB yet record vanishes | Did not open a new transaction properly | `REQUIRES_NEW` via proxy, resource lifecycle |
| Email sent yet order rolled back | Side effect ran before commit | Switch to `AFTER_COMMIT` or design compensation |
| Order committed yet email never sent | Error/crash after commit without recovery | Registry/outbox, outstanding publications |
| Email sent twice | Retry/duplicate delivery | Event ID and idempotency storage |
| Passes locally, fails in CI due to async listener | Assertion ran too early | Await eventual condition with timeout |
| `@Transactional` test misses `AFTER_COMMIT` | Test transaction rolls back by default | `TestTransaction` or `TransactionTemplate` |
| Repository save called yet DB empty | Mocked repository or rollback | Distinguish mock vs. real, transaction outcome |
| `BEFORE_COMMIT` listener ran yet transaction still rolled back | Commit can fail after callback | Never treat `BEFORE_COMMIT` as a commit guarantee |
| Kafka `send` returns future yet no message arrives | Async failure/broker config | Producer acks, serializers, topics |
| Context lacks `InventoryAvailability` | `STANDALONE` does not load inventory module | `@MockitoBean`/fake or dependency mode |
| Architecture `verify()` fails on internal import | Bad package dependency | Public API/named interfaces, allowed deps |
| Registry does not persist publications | Missing backend/config or improper transaction | Starter, schema, transactions, logs |
| Checked exception fails to roll back as expected | Different rollback rules | `rollbackFor` and transaction config |

### Layer-by-Layer Debugging Rules

1. Inspect the **original stack trace** before changing annotations.
2. Determine **whether the event was published inside or outside a transaction**.
3. Determine **ordinary vs. transactional listener**, phase, and async behavior.
4. Determine **whether the transaction actually committed or rolled back**, never inferring from return values.
5. Identify **which database or external system** holds the side effect.
6. Check whether **registries/outboxes and retries** are truly configured.
7. Check **duplicate delivery** and business idempotency.
8. Run `ApplicationModules.verify()` independently if suspecting wrong dependencies.

Never solve a transaction bug by loosening `allowedDependencies`. Conversely, replacing `@EventListener` with `@TransactionalEventListener` will not fix a direct import of `orders.internal.persistence` from another module.

## 26. Choosing the Test Level Matching the Contract

| Contract to Verify | Minimum Meaningful Test | Required Infrastructure |
| --- | --- | --- |
| Service publishes right domain event | `@ApplicationModuleTest` + `PublishedEvents` | Module context; mock external APIs where appropriate |
| `AFTER_COMMIT` never runs before commit | `TransactionTemplate` + synchronous test probe | Transaction manager |
| `AFTER_COMMIT` never runs after rollback | Rollback test + phase probe | Transaction manager |
| Order writes commit/roll back properly | JPA/repository integration | Real database/schema/transactions |
| Real listener handles after commit | Module listener test, await state/port | Listener bean, async/transaction setup |
| Publication stays outstanding when handler fails | Registry integration test | Configured registry backend |
| Kafka sends to right topic/schema | Producer/broker integration | Test broker, serializer/ack |
| Consumer does not repeat side effects | Idempotency integration test | Suitable storage/unique constraint |
| No invalid module dependencies | `ApplicationModules.verify()` | Module model; full Boot context unnecessary |

A solid test suite does not need one giant test covering everything. It has **multiple small, responsibility-aligned pieces of evidence** plus a few selected end-to-end scenarios for critical cross-module risks.

## 27. CI Quality Gates for Transaction/Publication Contracts

A pipeline can structure steps as:

1. **Architecture gate:** `ApplicationModules.of(ShopApplication.class).verify()` to block internal imports, dependency cycles, and wrong `allowedDependencies`.
2. **Module behavior gate:** `@ApplicationModuleTest` on `orders` checking publication conditions and `OrderSubmitted` payload.
3. **Transaction phase gate:** tests with `TransactionTemplate` or `TestTransaction` checking commits/rollbacks; never equating publication calls with commits.
4. **Persistence gate:** JPA/database Testcontainers, migrations, unique constraints, and transaction outcomes.
5. **Listener integration gate:** real listeners, async completion, and negative rollback cases.
6. **Reliability gate:** event publication registry/outbox, crash/failure windows, retries, and idempotency when reliability is required.
7. **External messaging gate:** broker producer/consumer, schemas, routing, and acks.
8. **Selected cross-module gate:** a few critical use cases from data persistence to consumer output.

```text
CI / Pull request
  ├── Compile + policy unit tests
  ├── ModuleArchitectureTest
  ├── Orders publication behavior tests
  ├── Transaction phase contract tests
  └── Critical API/event contract tests

CI / Integration & release gate
  ├── PostgreSQL + migration + rollback/commit tests
  ├── Listener async/retry/idempotency tests
  ├── Publication registry/outbox recovery tests
  └── Kafka/RabbitMQ producer-consumer integration
```

How pipelines are split depends on project cost and risk. Every contract **mandatory before release** must have a real running gate; permanently disabling an integration test reduces the quality gate to a name only.

### 27.1. Pull Request Review Criteria

- [ ] Transaction owner and managed resources are explicit.
- [ ] Pre-commit `@EventListener` is not used for irreversible side effects when the contract demands post-commit.
- [ ] `fallbackExecution = true` is not turned on merely to paper over missing transactions without reviewing semantics.
- [ ] Rollback tests confirm `AFTER_COMMIT` listeners produce no side effects.
- [ ] Commit tests actually observe persisted data after the transaction ends.
- [ ] Async tests await conditions with bounded timeouts, not just `Thread.sleep(...)`.
- [ ] Post-commit DB writes use a proper new transaction and active proxy.
- [ ] Publication registry/outbox is configured and tested if recovery is required.
- [ ] Retries/duplicate events cover idempotency and race conditions.
- [ ] Event payload/ID/type do not leak internal implementations or sensitive data.
- [ ] `ApplicationModules.verify()` is an independent mandatory gate.
- [ ] Real database/Kafka adapters are not mocked away in integration tests.
- [ ] Cleanup strategy exists for tests that intentionally commit data.

## 28. Practice Exercise: Analyzing Three Listener Variants

Given a `@Transactional` service:

```java
@Transactional
public void submit(...) {
    repository.save(order);
    events.publishEvent(new OrderSubmitted(...));
    // Suppose IllegalStateException may be thrown afterwards.
}
```

Three variants:

**A. Ordinary Listener**

```java
@EventListener
void on(OrderSubmitted event) {
    emailPort.send(event.orderId());
}
```

**B. Post-Commit Listener**

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT)
void on(OrderSubmitted event) {
    emailPort.send(event.orderId());
}
```

**C. Spring Modulith Async Post-Commit Listener**

```java
@ApplicationModuleListener
void on(OrderSubmitted event) {
    emailPort.send(event.orderId());
}
```

These snippets are short examples with hypothetical methods/classes/imports. Answer:

1. If the service publishes the event and then throws `IllegalStateException`, rolling back the transaction, which variant risks having already sent the email?
2. For B, if no transaction exists, does the listener run by default?
3. For C, does `submit(...)` returning guarantee the email was already sent?
4. If the email adapter fails after commit, can the database order still roll back?
5. If the process stops after commit and before the side effect, what is needed when the contract requires recovery?
6. If the same event is retried, how do you avoid sending duplicate emails?

**Hints:** (1) A under default synchronous listener config; (2) no, unless fallback execution is enabled; (3) no if handled asynchronously; (4) no; (5) registry/outbox/recovery per architecture; (6) idempotency in consumer/adapter plus stable event IDs.

## 29. Self-Check Questions

1. Does `publishEvent(...)` automatically commit the current transaction?
2. Why can an ordinary `@EventListener` cause side effects before commit?
3. Which phase does `@TransactionalEventListener` handle by default?
4. Does `BEFORE_COMMIT` guarantee the transaction will definitely commit?
5. Does `AFTER_ROLLBACK` automatically unsend emails sent earlier?
6. When no transaction exists, does `@TransactionalEventListener` run by default?
7. How does `fallbackExecution = true` affect the promise "only after commit"?
8. How does `@ApplicationModuleListener` differ from ordinary listeners in transaction/async intent?
9. Why might writing to the DB inside an `AFTER_COMMIT` callback require `REQUIRES_NEW`?
10. Why can self-invocation cause `@Transactional` to have no effect?
11. Why does green `PublishedEvents` not prove the source transaction committed?
12. If a test method is `@Transactional` and rolls back by default, does an `AFTER_COMMIT` listener run?
13. What do `TestTransaction.flagForCommit()` and `TestTransaction.end()` help test?
14. When using `TransactionTemplate`, why should you avoid accidentally having an outer test transaction?
15. Why does an async listener need timeout/condition-awaiting assertions?
16. Is Spring Modulith's event publication registry a distributed transaction with Kafka?
17. Why must a retried event retain a stable event ID?
18. Can event ID and order ID substitute for each other for every kind of idempotency?
19. Why does `@MockitoBean OrderRepository` not prove JPA commits/rollbacks?
20. If a JDBC commit fails after `BEFORE_COMMIT`, does the `AFTER_COMMIT` listener run?
21. If a post-commit listener fails, can it reverse a successful order commit?
22. Is a SQL string inside `notifications` writing to the `orders` table guaranteed to be detected by `ApplicationModules.verify()`?
23. Why does `ALL_DEPENDENCIES` not automatically create databases or guarantee transaction semantics?
24. When should you use PostgreSQL Testcontainers instead of a fake repository?
25. Which multiple evidence layers does a complete publication CI gate require?

**Suggested answers:** (1) no; (2) synchronous listeners can run inside the publish call while the transaction is still open; (3) `AFTER_COMMIT`; (4) no; (5) no; (6) no; (7) listener can run outside transactions without waiting for commit; (8) module listeners typically target async post-commit handling with a dedicated transaction depending on version; (9) the old transaction already ended; (10) calls bypass the Spring proxy; (11) records publication calls, not commits; (12) usually no; (13) explicitly committing the test transaction before assertions; (14) `REQUIRED` template may merely join the outer transaction; (15) work is not necessarily finished when the service returns; (16) no; (17) deduplication/replay; (18) no; (19) no real database executes; (20) no if commit fails; (21) no; (22) not guaranteed because SQL strings create no Java type dependency; (23) only selects module scope without configuring infrastructure; (24) when testing real SQL/mappings/commits; (25) architecture, module publication, transaction phases, persistence, listeners, registry/retry, and messaging integration based on risk.

## 30. Checklist for Designing a Publication Contract

- [ ] Clearly state who owns the source transaction and the event.
- [ ] Clearly state publication conditions and non-publication conditions.
- [ ] Specify whether listeners use `@EventListener` or `@TransactionalEventListener` and which phase.
- [ ] If after-commit is required, verify the source truly runs inside a transaction.
- [ ] Write rollback and commit tests, not just `PublishedEvents` tests.
- [ ] Know how `@Transactional` test default rollbacks and `TestTransaction` work.
- [ ] Use `REQUIRES_NEW` properly when persisting new data after commit if needed.
- [ ] Never rely on the source transaction to roll back post-commit emails/broker calls.
- [ ] Provide durability across crash windows when business requires it.
- [ ] Define idempotency and failure/retry contracts for consumers.
- [ ] Distinguish event ID, aggregate ID, and command idempotency key.
- [ ] Event type lives in the source module's public API/named interface.
- [ ] Receiving module never imports internal repositories/entities of the source module.
- [ ] Include `ApplicationModules.verify()` and `@ApplicationModuleTest` in CI.
- [ ] Include database/adapter integration tests for parts that are not mocked.
- [ ] Async tests await conditions with bounded timeouts.
- [ ] Fixtures/cleanup exist for tests that genuinely commit transactions.
- [ ] Never treat a single green test as proof of exactly-once delivery.

## 31. Summary: Three Milestones Never to Equate

Remember the order of three milestones:

1. **Publish:** code calls `ApplicationEventPublisher.publishEvent(...)`.
2. **Commit:** transaction manager successfully completes the source transaction.
3. **Handle/deliver:** listener or adapter executes post-commit work, possibly in another transaction/thread/system.

Between each milestone, rollbacks, exceptions, crashes, retries, or duplicates can occur. Therefore, a solid contract must state expected outcomes for **every failure window**, not just the happy path.

**Remember:** in Spring Modulith, use `@ApplicationModuleTest` and `PublishedEvents` to verify events are published; use `TransactionTemplate`/`TestTransaction` with database tests to verify commits and rollbacks; use transactional listeners, the event publication registry, idempotency, and integration tests to guard post-commit side effects; and use `ApplicationModules.verify()` to preserve module dependency direction. Placing all of those checks in the CI quality gate turns **transaction and publication timing contracts** into commitments that endure across refactors and operational failures.
