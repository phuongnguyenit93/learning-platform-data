# Checking Events After Saving an Aggregate

An order is saved successfully, yet the billing module never receives the `OrderPlaced` event. In another scenario, a test records that `StockReserved` was published, yet the reservation transaction subsequently rolls back. If a team only asserts “an event exists” right after `repository.save(...)`, it may falsely conclude that **the data committed and all consumers finished processing**.

In a Spring Modulith application, at least three distinct moments must be separated:

1. **The aggregate records a domain event** when a domain behavior occurs.
2. **Spring Data publishes the event** when the repository executes a domain-event-publishing operation, typically `save(...)`.
3. **A transactional listener processes the event** at a specific transaction phase, such as after the producer's transaction commits successfully.

These three moments are related but **not identical**. Publishing an event inside a transaction does not make the event “committed”; saving an aggregate does not guarantee the event was handled; a listener failing after commit cannot automatically roll back changes already committed by the producer.

The lesson **“Checking Events After Saving an Aggregate”** belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. We will design an Inventory module that persists an aggregate and emits `StockReserved`, verify publication with `@ApplicationModuleTest` and `PublishedEvents`, test rollback/commit against PostgreSQL, and extend to event listeners, the event publication registry, idempotency, dependency verification via `ApplicationModules.verify()`, and CI quality gates.

> **Principle:** Ask clearly whether the test is proving **the aggregate changed**, **the event was published**, **the transaction committed**, or **the consumer completed its side effect**. Each claim requires its own evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a domain event is and why aggregates record events rather than calling consumer modules directly.
2. Use `AbstractAggregateRoot`, or `@DomainEvents`/`@AfterDomainEventPublication`, to publish events when a Spring Data repository saves an aggregate.
3. Distinguish `repository.save()`, `EntityManager.flush()`, **commit**, and `AFTER_COMMIT` listeners.
4. Write `@ApplicationModuleTest` tests asserting event types, counts, and payloads via `PublishedEvents`.
5. Design rollback tests proving **no post-commit side effects** occur when a transaction fails.
6. Verify database state after saving an aggregate, both on success and on errors or duplicate requests.
7. Restrict cross-module event references via `@NamedInterface`, `allowedDependencies`, and `ApplicationModules.verify()`.
8. Test asynchronous consumers, replay, duplicate delivery handling, and CI quality gates.

## 2. Domain Events Belong to Business Decisions

A **domain event** expresses a domain fact that happened in the model: `StockReserved`, `OrderPlaced`, `PaymentCaptured`, `SeatHoldExpired`. It should neither serialize an entire JPA entity nor act as a technical imperative like `CallPaymentServiceNow`.

For instance, Inventory has two actions:

- `reserve(sku, quantity)`: attempts to hold stock per inventory policy.
- `release(reservationId)`: releases a hold when permitted.

If `reserve` succeeds, the `StockReservation` aggregate can record `StockReserved`. This event lets the `fulfillment` module schedule picking **without Inventory importing Fulfillment's listeners or repositories**.

| Component | Responsibility |
| --- | --- |
| `StockReservation` aggregate | Records domain state and domain events of the decision just made |
| `InventoryReservations` API | Allows callers to request stock holds through a public contract |
| `StockReservationRepository` | Persists Inventory's aggregates |
| Spring Data event publication | Collects registered events from the aggregate and publishes them on supported repository calls |
| Transaction manager | Commits or rolls back database changes belonging to the transaction |
| `StockReserved` consumer | Reacts per contract at the chosen transaction phase/timing |

### 2.1. Events Differ from Commands and Queries

| Message kind | Example | Meaning |
| --- | --- | --- |
| **Command** | `ReserveStock("SKU-1", 2)` | Requests Inventory to decide on a hold; may be rejected |
| **Query** | `GetStockAvailability("SKU-1")` | Requests information published by Inventory |
| **Domain event** | `StockReserved(reservationId, ...)` | Announces the accepted reservation fact under published semantics |

A good event uses **past tense** and has a clear owner. Never emit `StockReserved` when you have only checked availability without deciding to reserve. Conversely, clarify whether “reserved” means **the aggregate reached an accepted in-transaction state** or **the transaction durably committed**. Consumers need consistent semantics.

### 2.2. Do Not Treat an Event as a Shared Entity

Avoid:

```java
// Anti-pattern: exposes internal domain/persistence model.
public record StockReserved(StockReservationJpaEntity entity) {}
```

Replace with a small, meaningful payload:

```java
package com.example.shop.inventory.events;

import java.util.UUID;

public record StockReserved(
    UUID reservationId,
    UUID requestId,
    String sku,
    int quantity
) {}
```

That way consumers need not know about ORM, lazy loading, transaction state, or Inventory's internal entities. As event schemas evolve, define which fields form part of the public contract and how backward compatibility with older consumers is maintained.

## 3. Application Graph and Event Flow

Example application:

```text
com.example.shop/
├── ShopApplication.java
├── ordering/
│   ├── package-info.java
│   └── internal/PlaceOrderService.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── ReservationReceipt.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockRow.java
│           ├── StockJpaRepository.java
│           ├── StockReservation.java
│           └── StockReservationRepository.java
└── fulfillment/
    ├── package-info.java
    └── internal/
        ├── StockReservedListener.java
        └── PickingTaskRepository.java
```

In this model, `ordering` invokes Inventory's command, while `fulfillment` listens to events published by Inventory.

```mermaid
flowchart LR
    O["ordering"] -->|"calls reserve"| A["inventory::reservations"]
    A --> I["Inventory internal<br/>aggregate + repository"]
    I -->|"registers and publishes"| E["inventory::events<br/>StockReserved"]
    F["fulfillment listener"] -->|"imports StockReserved"| E
```

**Notice the arrow directions:** At runtime, events flow from Inventory to Fulfillment. Yet for **source-code dependencies**, Fulfillment imports `StockReserved`, so Fulfillment depends on `inventory::events`—not Inventory depending on `fulfillment.internal.StockReservedListener`.

Keep `StockReserved` in an exposed package as the contract, while `StockReservation`, entities, repositories, and locking rules stay inside Inventory. A modular monolith may share one physical datasource while still preserving **logical ownership of tables and invariants**.

## 4. Event Lifecycle When Saving an Aggregate

Consider an aggregate that registers `StockReserved` and is saved:

```mermaid
sequenceDiagram
    participant C as Ordering / Caller
    participant I as Inventory Service
    participant A as StockReservation
    participant R as Spring Data Repository
    participant DB as Database
    participant P as Event Publisher
    participant L as AFTER_COMMIT Listener
    C->>I: reserve(command)
    I->>DB: Conditional stock decrement
    I->>A: create(...), registerEvent(StockReserved)
    I->>R: save(aggregate)
    R->>DB: Persist aggregate (per JPA/flush)
    R->>P: Publish registered domain events
    Note over P,L: Publication may happen before commit
    I-->>C: Result once transaction finishes
    alt Transaction commits successfully
        DB-->>L: Trigger post-commit listener
        L->>L: Handle per contract
    else Transaction rolls back
        Note over L: AFTER_COMMIT listener is not triggered by this transaction
    end
```

This diagram is a **conceptual model**. When JPA issues SQL `INSERT` depends on flush strategy; exact Spring Data and Spring transaction callback ordering depends on the concrete repository/listener setup. The key lesson is that **publishing a domain event during `save` is not proof the database committed**, and `AFTER_COMMIT` ties reactions to a successful commit outcome.

### 4.1. Four Verification Checkpoints

| Checkpoint | Observable via | Not yet proven |
| --- | --- | --- |
| Aggregate registered the event | Aggregate unit test or checking registration | Repository saved or event published |
| Repository published the event | `PublishedEvents` or publisher spy | Transaction committed or consumer finished |
| Transaction committed | Query from a fresh transaction/connection after use case | Async consumer succeeded |
| Consumer completed side effect | Consumer DB rows/state, event integration test | Other consumers also succeeded |

Design tests to target the exact checkpoint. An assertion on `PublishedEvents` right after `save` proves **publication** only—it does not verify **transactional durability** or **delivery to external systems**.

## 5. Two Ways Spring Data Supports Domain Events

Spring Data extracts domain events from aggregates via `@DomainEvents` and notifies after publication via `@AfterDomainEventPublication`. The standard convenience class in Spring Data Commons is extending `AbstractAggregateRoot<T>`, which already handles registration and event exposure.

### 5.1. Approach A — `AbstractAggregateRoot`

```java
// inventory/internal/persistence/StockReservation.java
package com.example.shop.inventory.internal.persistence;

import com.example.shop.inventory.events.StockReserved;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;
import org.springframework.data.domain.AbstractAggregateRoot;

@Entity
@Table(name = "inventory_reservation")
public class StockReservation
        extends AbstractAggregateRoot<StockReservation> {

    @Id
    @Column(name = "reservation_id")
    private UUID id;

    @Column(name = "request_id", nullable = false, unique = true)
    private UUID requestId;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected StockReservation() {}

    private StockReservation(
        UUID id, UUID requestId, String sku, int quantity
    ) {
        this.id = id;
        this.requestId = requestId;
        this.sku = sku;
        this.quantity = quantity;
    }

    public static StockReservation create(
        UUID id, UUID requestId, String sku, int quantity
    ) {
        var reservation = new StockReservation(
            id, requestId, sku, quantity
        );
        reservation.registerEvent(new StockReserved(
            id, requestId, sku, quantity
        ));
        return reservation;
    }

    public UUID getId() {
        return id;
    }
}
```

`registerEvent(...)` **records** the event on the aggregate without publishing immediately. When a Spring Data repository executes a supported method such as `save(aggregate)`, Spring Data's domain-event mechanism collects registered events and publishes them through the application event infrastructure. `AbstractAggregateRoot` also clears the event list after publication.

**Do not mix** `registerEvent(...)` with `ApplicationEventPublisher.publishEvent(...)` for the same fact unintentionally: that easily publishes duplicates.

### 5.2. Approach B — Custom `@DomainEvents`

When avoiding inheritance from `AbstractAggregateRoot`, an aggregate can manage its own event list:

```java
// Illustrative excerpt inside an aggregate class.
private final transient List<Object> pendingEvents = new ArrayList<>();

void record(Object event) {
    pendingEvents.add(event);
}

@DomainEvents
Collection<Object> eventsToPublish() {
    return List.copyOf(pendingEvents);
}

@AfterDomainEventPublication
void clearPublishedEvents() {
    pendingEvents.clear();
}
```

Corresponding imports: `java.util.ArrayList`, `java.util.Collection`, `java.util.List`, `org.springframework.data.domain.DomainEvents`, and `org.springframework.data.domain.AfterDomainEventPublication`. This is an **excerpt** to place inside an aggregate wired to a Spring Data repository. Do not combine both approaches “just to be safe.”

### 5.3. Event Publication Is Tied to Repository Calls

In Spring Data repositories supporting domain events, methods like `save(…)`, `saveAll(…)`, `delete(…)`, and `deleteAll(…)` trigger domain-event extraction. **Never assume** every database mutation publishes domain events:

- Modifying a managed JPA entity and letting dirty checking flush **without calling a repository method**: does not automatically trigger Spring Data's domain-event publication like `save(...)`.
- Native SQL `UPDATE` or `@Modifying @Query` writing straight to a table: bypasses aggregate event registration and repository `save` for that aggregate.
- `JdbcTemplate.update(...)`: does not inspect `@DomainEvents`.
- Database trigger changes: also never publish Java domain events automatically.

Whenever a use case must emit domain events, design an **explicit mutation and publication path**. Never assume “JPA saved the row” guarantees Spring Data published the aggregate's events.

### 5.4. `@AfterDomainEventPublication` Is Not `AFTER_COMMIT`

`@AfterDomainEventPublication` lets the aggregate clear/mark events once collected and published via the repository event infrastructure. It **does not** prove the database transaction committed, nor does it guarantee consumers handled the event.

Here is the core distinction:

```text
@AfterDomainEventPublication             → after publication from aggregate via Spring Data
@TransactionalEventListener(AFTER_COMMIT) → listener invoked after transaction commit
```

If the transaction rolls back after events were pulled from the aggregate, retrying with **the exact same aggregate instance** may find its pending events already cleared. Design retries/use cases intentionally rather than relying on an object from a failed transaction; for guaranteed delivery workflows, consider a durable publication mechanism.

## 6. Schema and Repository Design for the Example

Inventory has a stock table and a reservation table. Minimal PostgreSQL migration:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_stock_nonnegative CHECK (available >= 0)
);

CREATE TABLE inventory_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_reservation_stock
        FOREIGN KEY (sku) REFERENCES inventory_stock(sku),
    CONSTRAINT ck_reservation_positive CHECK (quantity > 0)
);
```

This schema supports **an illustrative single step of decrementing stock and recording a reservation**. A real reservation system may need status, expiration, release flows, a ledger, warehouses/tenants, idempotency rules, and matching constraints. Declaring `request_id UNIQUE` alone does not define what to return when a client retries the same request.

### 6.1. Internal Repositories

```java
// inventory/internal/persistence/StockReservationRepository.java
package com.example.shop.inventory.internal.persistence;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface StockReservationRepository
        extends JpaRepository<StockReservation, UUID> {}
```

```java
// inventory/internal/persistence/StockJpaRepository.java
package com.example.shop.inventory.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface StockJpaRepository extends JpaRepository<StockRow, String> {

    @Modifying
    @Query(value = """
        UPDATE inventory_stock
           SET available = available - :qty
         WHERE sku = :sku AND available >= :qty
        """, nativeQuery = true)
    int decrementIfEnough(
        @Param("sku") String sku,
        @Param("qty") int quantity
    );
}
```

`StockRow` is an internal JPA entity mapped to `inventory_stock` with key `sku` and property `available`; implement this class when applying the example. `@Modifying` and `UPDATE ... WHERE available >= :qty` illustrate a conditional stock update. To evaluate real concurrency, you still must run tests on the production engine/isolation level.

### 6.2. Inventory Module APIs

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReserveStock(
    String sku, int quantity, UUID requestId
) {
    public ReserveStock {
        if (sku == null || sku.isBlank() ||
            quantity <= 0 || requestId == null) {
            throw new IllegalArgumentException("Invalid reservation request");
        }
    }
}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

The API types do not expose `StockRow`, the `StockReservation` JPA entity, or repositories. For consumers, what matters is **a meaningful reservation result and documented errors**, not table storage details.

## 7. Service Persisting the Aggregate and Publishing Events via Repository

Implementing a simple use case:

```java
// inventory/internal/StockReservationService.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.internal.persistence.StockJpaRepository;
import com.example.shop.inventory.internal.persistence.StockReservation;
import com.example.shop.inventory.internal.persistence.StockReservationRepository;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReservationReceipt;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockReservationService implements InventoryReservations {

    private final StockJpaRepository stock;
    private final StockReservationRepository reservations;

    StockReservationService(
        StockJpaRepository stock,
        StockReservationRepository reservations
    ) {
        this.stock = stock;
        this.reservations = reservations;
    }

    @Override
    @Transactional
    public ReservationReceipt reserve(ReserveStock command) {
        int affected = stock.decrementIfEnough(
            command.sku(), command.quantity()
        );
        if (affected != 1) {
            throw new IllegalStateException("Insufficient stock or SKU does not exist");
        }

        UUID reservationId = UUID.randomUUID();
        var aggregate = StockReservation.create(
            reservationId, command.requestId(),
            command.sku(), command.quantity()
        );

        reservations.save(aggregate);
        return new ReservationReceipt(reservationId);
    }
}
```

Key steps:

1. Check and decrement stock inside the transaction via a conditional update.
2. Create the `StockReservation` aggregate and **register** the `StockReserved` event in the factory.
3. Call `reservations.save(aggregate)` so Spring Data persists it and runs publication.
4. The service's transaction **commits when the method completes normally**, or rolls back on error per transaction policy.

This is a learning model, **not a complete production implementation**. For example, it does not yet handle duplicate request IDs by returning the prior receipt, lacks release/expiration, and does not define full business error codes. If `request_id` collides, `UNIQUE` may roll back the transaction; production code must decide how to map errors or implement idempotency.

### 7.1. Why Put `@Transactional` on the Service?

If `decrementIfEnough(...)` succeeds and `reservations.save(...)` subsequently fails, **stock must never remain decremented without a reservation**. A shared transaction lets the database roll back both operations when using the same transaction manager/resource and a rollback-triggering exception.

If the database already committed and an asynchronous consumer later fails, producer rollback **no longer applies** to the consumer's state. That becomes a post-commit event-handling problem requiring retries and reconciliation.

### 7.2. Direct SQL Updates Can Bypass Events

Anti-pattern:

```java
@Modifying
@Query(value = """
    UPDATE inventory_reservation SET quantity = :newQuantity
    WHERE reservation_id = :id
    """, nativeQuery = true)
int updateQuantity(UUID id, int newQuantity);
```

This update writes straight to the table and **is not** a Spring Data `save(aggregate)` call that extracts pending domain events. If adjusting a reservation must emit `StockReservationChanged`, design an explicit domain-event path rather than expecting a SQL update to publish it automatically.

### 7.3. Repository Save Is Not Necessarily Database Commit

In Spring Data JPA, `save(...)` may call `persist` or `merge`; actual SQL may be sent at flush time or earlier depending on ID generation and flush mode. Either way, **the transaction can still roll back after the event has been published**.

Keep these distinct:

```text
registerEvent                         → records pending event on the aggregate
repository.save                       → repository operation and domain-event publication
EntityManager.flush                   → sends SQL changes, not necessarily committed
transaction commit                    → durably commits transaction
listener AFTER_COMMIT                 → reacts after a successful commit
```

Do not use `saveAndFlush()` as a substitute for `commit`; `flush` does not mean commit.

## 8. Pure Aggregate Testing: Events Are Registered

Before starting Spring or a database, you can unit-test factory/aggregate behavior. Because the event list in `AbstractAggregateRoot` is designed as domain-event infrastructure internals, **there is no need to reach into Spring Data internals just to test it**. One clean option is asserting aggregate state in unit tests and using module tests (next section) to verify events actually publish on save.

If the aggregate enforces domain rules such as positive quantities or valid state transitions, pure Java tests should verify:

- Factories only construct valid aggregates.
- Domain commands enforce clear pre/postconditions.
- No “success” event is created when a domain decision is rejected.
- Events carry accepted IDs, SKUs, and quantities—never JPA proxies.

Skeleton example:

```java
@Test
void reservationFactoryKeepsBusinessValues() {
    var id = UUID.randomUUID();
    var requestId = UUID.randomUUID();
    var reservation = StockReservation.create(id, requestId, "SKU-1", 2);

    assertThat(reservation.getId()).isEqualTo(id);
    // Test actual event publication using repository + PublishedEvents.
}
```

This unit test **does not prove the event was published**; it only verifies model values. Do not call it an “event integration test” when neither an event publisher nor a repository participates.

## 9. `@ApplicationModuleTest` and `PublishedEvents`

Spring Modulith supports event testing within application-module scope. When placed under package `com.example.shop.inventory`, `@ApplicationModuleTest` boots the Inventory module per the bootstrap mode, while `PublishedEvents` lets tests inspect application events published during execution.

### 9.1. A Publication Test with Explicit Assertions

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.events.StockReserved;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.jdbc.Sql;

@ApplicationModuleTest
@Sql(
    scripts = "/fixtures/inventory/stock-five.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryEventModuleTests {

    @Autowired InventoryReservations inventory;
    @Autowired PublishedEvents events;
    @Autowired JdbcTemplate jdbc;

    @Test
    void publishesEventForSavedReservation() {
        UUID requestId = UUID.randomUUID();

        var receipt = inventory.reserve(
            new ReserveStock("SKU-EVENT", 2, requestId)
        );

        var published = events.ofType(StockReserved.class)
            .matching(event ->
                event.reservationId().equals(receipt.reservationId())
                    && event.requestId().equals(requestId)
                    && event.sku().equals("SKU-EVENT")
                    && event.quantity() == 2
            );

        assertThat(published).hasSize(1);
        assertThat(available("SKU-EVENT")).isEqualTo(3);
    }

    private int available(String sku) {
        return jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
    }
}
```

Assume `src/test/resources/fixtures/inventory/stock-five.sql` contains:

```sql
-- Fixture for a dedicated test DB/schema.
DELETE FROM inventory_reservation;
DELETE FROM inventory_stock;
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-EVENT', 5);
```

Preconditions for this test:

- Spring Modulith test dependencies and `PublishedEvents` are present in the project's framework version.
- Migrations created the schema; Inventory has real implementations and a configured datasource.
- The test class **does not place `@Transactional` at the test level**; the service owns its transaction and finishes before returning.
- Fixtures and cleanup are isolated so they do not wipe rows of parallel tests.
- `PublishedEvents` observes published application events; it **does not** mean downstream listeners have finished.

Across API versions, event-filtering method names or return types may vary slightly; align dependencies with your BOM and verify method signatures when adapting examples. The test intent stays constant: **exactly one event matching the right reservation, request, SKU, and quantity**.

### 9.2. Verifying “No Event” When Rejected Early

```java
@Test
void rejectedReservationDoesNotPublishSuccessEvent() {
    assertThatThrownBy(() -> inventory.reserve(
        new ReserveStock("SKU-EVENT", 6, UUID.randomUUID())
    )).isInstanceOf(IllegalStateException.class);

    assertThat(events.ofType(StockReserved.class)).isEmpty();
    assertThat(available("SKU-EVENT")).isEqualTo(5);
}
```

This requires importing `assertThatThrownBy` from AssertJ and uses the same `available = 5` fixture. In the current implementation, the command rejects **before constructing the aggregate or calling `save(...)`**, so no success event is registered or published. This is a valid place for `PublishedEvents.isEmpty()`.

### 9.3. A Published Event Can Still Belong to a Rolled-Back Transaction

Do not mechanically apply that assertion to a scenario where **the failure occurs after saving the aggregate**. If `repository.save(...)` already published the domain event inside the transaction, `PublishedEvents` may record it even though the transaction subsequently rolls back. What you must verify instead:

- Producer tables retain no invalid changes after rollback.
- Listeners **running only `AFTER_COMMIT`** produce no side effects for rolled-back transactions.
- Publication/retry mechanisms are configured properly for transaction states.

Therefore, **publication tests** and **commit/rollback outcome tests** should be distinct test cases to avoid false conclusions.

## 10. Verifying DB State After Saving the Aggregate

An event test checking only payloads can pass even when the repository persisted bad data. For Inventory, also verify:

| Condition | Action | DB postcondition |
| --- | --- | --- |
| `5` units available | Reserve `2` | Stock is `3`, new reservation has `quantity = 2` |
| `5` units available | Reserve `6` | Stock is `5`, no new reservation |
| Duplicate `request_id` | Retry request | Per idempotency policy, no duplicate reservation |
| Insert fails after stock decrement | Call reserve and inject failure | Stock decrement rolls back, no partial row left |
| Two requests compete for last stock | Two independent transactions | Cannot both confirm when combined demand exceeds stock |

### 10.1. Reading Data After the Transaction Completes

With JPA, an entity inside the persistence context can display updated values **before commit**. To verify durable persistence:

1. Invoke the Spring bean API from a test **without an enclosing test-managed transaction** when testing real service commits.
2. Let the transactional call complete or throw.
3. Read results via `JdbcTemplate` or a new transaction/persistence context.
4. Assert row counts, column values, and invariants—not just `verify(mockRepository).save(...)`.

`flush()` forces SQL out and catches flush-time constraints, yet **does not replace commit**. Commit-time failures need tests where transactions genuinely complete.

### 10.2. Verifying No Duplicate Reservations Were Created

The following check fits when the fixture starts from a seeded test DB with no prior reservation for that request:

```java
Integer count = jdbc.queryForObject(
    """
    SELECT count(*) FROM inventory_reservation
    WHERE request_id = ?
    """,
    Integer.class,
    requestId
);
assertThat(count).isEqualTo(1);
```

Do not assert only `eventCount = 1` if idempotency of the reservation command is also under test. Events may be re-published by retries or consumer redesigns; guaranteeing **no double reservation** is an invariant of the Inventory module and database.

## 11. Rollback After Publication: Checking the Right Checkpoint

Scenario to catch:

```text
Transaction T starts
    Inventory.reserve(...)
       ├── UPDATE inventory stock
       ├── INSERT reservation aggregate via repository.save(...)
       └── publish StockReserved inside transaction
    Next: a downstream business step throws an error
Transaction T rolls back
    → No decremented stock, no saved reservation remains
    → No valid AFTER_COMMIT listener processes T's event
```

In this case, the test should not assert `PublishedEvents` is always empty, because the event **may have been published prior to rollback**. To verify presence or absence of **post-commit effects**, use a listener observing the `AFTER_COMMIT` phase.

### 11.1. Using `TransactionTemplate` to Force Rollback

A test block compatible with `InventoryEventModuleTests`:

```java
@Autowired PlatformTransactionManager transactionManager;

@Test
void outerRollbackRestoresInventoryState() {
    var transaction = new TransactionTemplate(transactionManager);
    UUID requestId = UUID.randomUUID();

    assertThatThrownBy(() -> transaction.executeWithoutResult(status -> {
        inventory.reserve(new ReserveStock("SKU-EVENT", 2, requestId));
        throw new IllegalStateException("Simulated failure after saving aggregate");
    })).isInstanceOf(IllegalStateException.class);

    assertThat(available("SKU-EVENT")).isEqualTo(5);

    Integer count = jdbc.queryForObject(
        "SELECT count(*) FROM inventory_reservation WHERE request_id = ?",
        Integer.class, requestId
    );
    assertThat(count).isZero();
}
```

Imports required: `org.springframework.transaction.PlatformTransactionManager`, `org.springframework.transaction.support.TransactionTemplate`, and `assertThatThrownBy`. When the service uses `@Transactional` with default propagation `REQUIRED`, the service call **joins the transaction opened by `TransactionTemplate`** if sharing the same transaction manager. Throwing at the end of the callback rolls back the entire transaction.

This example **proves database state rolls back**, without directly proving that `AFTER_COMMIT` listeners stayed silent; we add that test next.

### 11.2. Creating an `AFTER_COMMIT` Probe Listener

You can register a test-only probe bean. For example:

```java
@TestConfiguration
static class EventProbeConfig {

    @Bean
    AfterCommitProbe afterCommitProbe() {
        return new AfterCommitProbe();
    }
}

static class AfterCommitProbe {

    private final List<UUID> committed = new CopyOnWriteArrayList<>();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(StockReserved event) {
        committed.add(event.reservationId());
    }

    boolean saw(UUID reservationId) {
        return committed.contains(reservationId);
    }

    void reset() {
        committed.clear();
    }
}
```

Additional imports needed: `org.springframework.boot.test.context.TestConfiguration`, `org.springframework.context.annotation.Bean`, `java.util.List`, `java.util.UUID`, `java.util.concurrent.CopyOnWriteArrayList`, `org.springframework.transaction.event.TransactionalEventListener`, `org.springframework.transaction.event.TransactionPhase`. Register the config via `@Import(EventProbeConfig.class)` on the test class and inject `AfterCommitProbe`.

A test can then:

1. Reset the probe in `@BeforeEach`.
2. Start a transaction via `TransactionTemplate`.
3. Save the aggregate, register `StockReserved`, and intentionally throw before commit.
4. Assert DB state is unchanged and `probe.saw(reservationId)` is `false`.
5. In another test, let the transaction commit; assert the probe **did** observe that reservation ID.

The probe uses a synchronous listener to minimize timing noise; in integration tests with real asynchronous listeners, await results using conditions and timeouts. Across multiple test methods, reset probe state cleanly so tests do not leak across runs.

### 11.3. Why Default-Rollback Test Transactions Often Mislead

If you annotate the entire `@ApplicationModuleTest` class with `@Transactional`, Spring Test rolls back the transaction after each test. An `AFTER_COMMIT` listener **will not run**, even though `PublishedEvents` recorded the event. That behavior can be **completely correct**.

To verify post-commit listeners, run tests without an enclosing test transaction, or deliberately use `TestTransaction.flagForCommit()` and `TestTransaction.end()`. Whenever real commits occur, clean up committed data via a dedicated strategy.

## 12. Cross-Module Consumers and `@ApplicationModuleListener`

The Fulfillment module can react once Inventory reserves stock:

```java
// fulfillment/internal/StockReservedListener.java
package com.example.shop.fulfillment.internal;

import com.example.shop.inventory.events.StockReserved;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class StockReservedListener {

    private final PickingTaskRepository tasks;

    StockReservedListener(PickingTaskRepository tasks) {
        this.tasks = tasks;
    }

    @ApplicationModuleListener
    void on(StockReserved event) {
        tasks.createIfAbsent(
            event.reservationId(), event.sku(), event.quantity()
        );
    }
}
```

`PickingTaskRepository` and `createIfAbsent(...)` represent an **assumed** internal port/implementation in Fulfillment. Running this code requires concrete schemas and beans. The key point is that the listener **never edits `inventory_reservation`**; it creates Fulfillment-owned data in response to a public event.

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for inter-module event handling with transactional/asynchronous semantics depending on framework version and configuration. When using it, verify dependencies, transaction managers, executors, the event publication registry, and retry policies. Do not equate it with the synchronous `@TransactionalEventListener` probe from the previous section.

### 12.1. What Happens If the Consumer Fails After Commit?

Once the producer transaction has committed:

- Inventory's reservation already exists durably.
- Fulfillment's listener may hit a database error, lost connection, or crash mid-execution.
- Throwing an exception in the listener **does not roll back** Inventory's committed transaction.
- The system needs recording, retries, and idempotency so the consumer can recover.

Do not replace event listeners with an overarching `@Transactional` across the entire flow assuming every resource magically becomes a distributed transaction.

### 12.2. Two-Level Consumer Testing

**Fulfillment module test:** publish a `StockReserved` event under appropriate transaction conditions and inspect `PickingTaskRepository`/the `picking_task` table. For post-commit transactional listeners, publishing outside a transaction may not trigger the listener by default; a transaction that **actually commits** is required.

**Inventory → Fulfillment integration test:** invoke `InventoryReservations.reserve(...)` via its API, let the service commit, await listener completion if asynchronous, and assert exactly one matching picking task exists. This test must boot the participating modules/infrastructure, not just `STANDALONE` Inventory.

## 13. Event Publication Registry, Retries, and Delivery Guarantees

In high-reliability applications, a listener can fail **after the producer has committed**. Spring Modulith provides an **Event Publication Registry** (configured with an appropriate persistence module) to record publications targeting transactional listeners, track completion, and support re-submitting incomplete publications.

Never assume that merely adding `@ApplicationModuleTest` or `@ApplicationModuleListener` means **every event is durably persisted** and delivered to consumers exactly once. Verify:

- Whether event-publication persistence dependencies (JDBC/JPA/etc.) are added and configured.
- Whether the publication registry schema is properly migrated/created.
- When and in which transaction the registry persists records relative to the producer transaction.
- Which listeners are tracked and when completion is recorded.
- Which retry/resubmission policies are enabled and how restart recovery triggers.
- Whether consumers behave **idempotently** when events are redelivered.

### 13.1. Three Distinct Guarantee Claims

| Claim | Meaning | What must be tested |
| --- | --- | --- |
| **Event was published** | Event passed through the JVM event publisher | `PublishedEvents`, listener spies |
| **Publication was persisted** | Stored durably per transaction/config | Registry/persistence tests across commit and rollback |
| **Consumer succeeded** | Side effect committed cleanly with duplicate protection | Consumer DB integration tests, retries/idempotency |

These are **progressive** forms of evidence; one never substitutes for another.

### 13.2. “Exactly-Once” Is an Easily Misunderstood Promise

When events can be retried, a consumer can receive the same `reservationId` again. Design **idempotent business effects**:

```sql
CREATE TABLE picking_task (
    task_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL
);
```

A unique constraint on `reservation_id` helps prevent creating two picking tasks for the same reservation. The consumer must still handle unique conflicts gracefully per semantics, and ensure other side effects (emails, HTTP calls, messages) do not duplicate accidentally either.

**At-least-once delivery + idempotent consumers** is usually a more practical goal than claiming every consumer executes exactly once. You cannot prove end-to-end exactly-once semantics across multiple resources from a `PublishedEvents` assertion of size 1.

### 13.3. Durability Test Scenarios

1. Producer rolls back before commit → no reservation committed and no stray durable publication.
2. Producer commits → publication recorded/observable per configuration.
3. Consumer fails mid-processing → publication remains incomplete in registry (if enabled) with a retry path.
4. Consumer succeeds → publication marked completed per configured semantics.
5. Same event delivered again → business side effect applied only once.
6. Application restarts after failure → recovery depends on persistent registry design, not in-memory queues alone.

## 14. Events After `save()` When an Aggregate Updates Multiple Times

An aggregate may undergo multiple domain transitions before a single save. If each domain method registers an event:

```text
aggregate.adjustQuantity(2)   → registers QuantityAdjusted
aggregate.confirm()           → registers ReservationConfirmed
repository.save(aggregate)    → Spring Data publishes registered events
```

Tests must verify **whether both events truly represent published business facts**. Never assume only one event fires just because `repository.save` was called once.

### 14.1. Conversely, What Can Multiple Saves Publish?

After repository publication, `AbstractAggregateRoot` clears pending events. Unless new events are registered, calling `save` again on the same aggregate does not automatically re-publish old events. Still:

- Another listener or flow may register new events or call `save` along another path.
- A transaction rollback after publication does not “put pending events back.”
- Retrying the entire use case can create a new aggregate/event.

Therefore, anchor assertions on **request IDs, aggregate IDs, and payloads**, and design idempotency, rather than merely counting total events on a Spring context shared across multiple tests.

### 14.2. Calling `deleteById(...)` Is Not Equivalent to `delete(entity)`

Spring Data domain-event publication relies on aggregate instances passed to supported repository operations. Methods such as `deleteById(...)` lack an aggregate instance from which to collect pending events, so **never assume every deletion method publishes domain events**.

When a domain flow requires `ReservationCancelled`, execute the cancellation decision in the aggregate/service, register the event, and use a repository path that supports publication—or publish explicitly by design.

### 14.3. Direct SQL Updates and Dirty Checking

With JPA dirty checking, a transaction can update an entity without an explicit `repository.save(...)` call. If the application relies on Spring Data's `@DomainEvents` hook, **dirty checking alone does not trigger repository publication**. Verify the exact execution path of the use case.

One alternative is invoking `ApplicationEventPublisher` directly in the application service after making the domain decision; if so, agree on timing and avoid double-publishing alongside aggregate registration. Another alternative is an outbox/publication registry coupled to the transaction. No single style fits every app; be explicit about **who publishes**, **when**, and **in which transaction**.

## 15. Real Database Setup for Module Event Tests

To verify both events and aggregate state under realistic persistence, an engine matching production is more trustworthy than H2—especially with native SQL, unique/check constraints, and isolation.

### 15.1. PostgreSQL via Testcontainers

Skeleton example when the project uses Spring Boot with `@ServiceConnection` (3.1+):

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresEventTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // @Autowired InventoryReservations inventory;
    // @Autowired PublishedEvents events;
    // @Autowired JdbcTemplate jdbc;
    // Add fixtures and @Test methods verifying commit/rollback + events.
}
```

`postgres:16-alpine` is an **example**; match versions/extensions and migrations to production. You need Spring Modulith test, Spring Boot test, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL modules, and a container runtime. **Testcontainers boots the database engine; it does not create the schema automatically**: Flyway/Liquibase or managed migrations must run before tests.

Without `@ServiceConnection`, provide datasource settings via `@DynamicPropertySource`; pick one consistent wiring style.

### 15.2. Fixtures and Cleanup

A sufficient fixture for event tests:

```sql
-- Example file in test resources, for an isolated test DB.
DELETE FROM inventory_reservation;
DELETE FROM inventory_stock;
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-EVENT', 5);
```

To keep tests reliable:

- Every test starts with deterministic stock/records.
- When sharing a database across parallel tests, avoid whole-table `DELETE`s; partition by SKU/request or use separate schemas/databases.
- `AFTER_COMMIT` listener tests require the service to **genuinely commit**; do not wrap every test in a default-rollback test-managed transaction.
- Seeds for worker threads/concurrency must commit before workers read.
- Clean up **committed** side effects from independent listener transactions explicitly rather than relying on test-thread rollback.

### 15.3. When Using H2

H2 can run basic JPA/transaction tests, yet does not prove identical semantics to PostgreSQL—especially for native SQL, JSONB, partial indexes, isolation, or locking. Never alter production migrations just to make H2 tests pass. Pair fast H2/mock tests with a PostgreSQL Testcontainers suite for transaction- and persistence-sensitive events.

## 16. Architectural Verification: Events Must Not Leak Internals

Suppose `ordering` is permitted to call the reservation API and `fulfillment` is permitted to listen to events:

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.fulfillment;
```

Event types live in `inventory.events` exposed via `@NamedInterface("events")`; aggregates/repositories live in `inventory.internal.persistence`. Hence:

| Source-code dependency | Assessment | Reason |
| --- | --- | --- |
| `ordering → inventory.reservations.InventoryReservations` | Valid | Matches API and `allowedDependencies` |
| `fulfillment → inventory.events.StockReserved` | Valid | Event is published |
| `fulfillment → inventory.internal.persistence.StockReservation` | Invalid | Consumer imports internal JPA aggregate |
| `ordering → inventory.internal.persistence.StockReservationRepository` | Invalid | Caller violates data ownership |
| `ordering → inventory.events.StockReserved` | Disallowed by sample config | Ordering is only allowed `inventory::reservations` |
| `inventory → fulfillment.internal.PickingTaskRepository` | Invalid | Producer depends on consumer implementation, invites cycles |

### 16.1. Using `ApplicationModules.verify()`

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void publishedEventsRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With proper Spring Modulith setup, `verify()` enforces typical structural rules: no dependency cycles, no access to closed-module internals, and respecting `allowedDependencies`.

It **does not prove** `StockReserved` published after `repository.save`, does not verify committed data, does not guarantee listeners succeeded, and does not catch raw SQL strings querying another module's tables. Therefore, run **architecture tests** alongside **module/database/event tests**.

### 16.2. Why Using `StockReservation` as an Event Payload Is Error-Prone

If `StockReserved` carries the `StockReservation` JPA entity:

- Fulfillment becomes coupled to Inventory's internal entity names and mappings.
- Listeners can hit lazy-loading errors after the persistence context closes.
- Schema/ORM refactors inside Inventory break Fulfillment.
- The event ceases to be a stable Published Language.

Small event DTOs like `StockReserved(UUID, UUID, String, int)` enable modules to communicate without sharing aggregates. Payload tests and dependency verification reinforce each other.

## 17. Designing Tests for Asynchronous Consumers

When Fulfillment's listener runs asynchronously, an assertion right after `reserve()` can execute **before** the consumer finishes. Tests must not conclude “event not received” just because an immediate query of `picking_task` returns zero rows.

### 17.1. Condition-Based Integration Test

Scenario:

1. Start PostgreSQL and run migrations for Inventory/Fulfillment plus the required event infrastructure.
2. Seed `inventory_stock` with `available = 5`; `picking_task` has no new reservations.
3. Call `InventoryReservations.reserve(...)` and capture `reservationId`.
4. After the service commits, **await until** `picking_task` contains one matching record.
5. Assert the picking task's SKU and quantity match the event.
6. Replay the same event via a supported test hook; assert no second picking task is created.

If using Awaitility in the project, skeleton:

```java
await().atMost(Duration.ofSeconds(5)).untilAsserted(() -> {
    Integer count = jdbc.queryForObject(
        "SELECT count(*) FROM picking_task WHERE reservation_id = ?",
        Integer.class, reservationId
    );
    assertThat(count).isEqualTo(1);
});
```

This snippet requires `org.awaitility.Awaitility.await`, `java.time.Duration`, and the test's fixture/`jdbc` fields; **Awaitility is not automatically included** just by using Spring Modulith. Without Awaitility, use an equivalent project-approved timeout polling helper. Avoid fixed `Thread.sleep(2000)` calls, which are both slow and flaky.

### 17.2. Choosing Bootstrap Modes by Goal

| Goal | Test approach | Notes |
| --- | --- | --- |
| Inventory emits event after save | `@ApplicationModuleTest` in Inventory | `PublishedEvents`, DB state; no need for all of Fulfillment |
| Fulfillment handles event | `@ApplicationModuleTest` in Fulfillment | Needs listener, event fixture, and proper transaction phase |
| Full Inventory → Fulfillment flow | Integration test booting involved modules | Verifies commit, async execution, consumer DB, retries |
| Architecture of both modules | `ApplicationModules.verify()` | No database required |

`BootstrapMode.STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` adjust which modules boot—they **do not replace databases**, **do not make listeners synchronous**, and do not manage external transactions needed for event tests.

## 18. Common Pitfalls

| Symptom | Likely cause | How to check / fix |
| --- | --- | --- |
| `PublishedEvents` sees no event | Aggregate modified via dirty checking without calling publishing repo method | Check `registerEvent` + `repository.save` path or explicit publisher |
| Test sees event yet DB lacks reservation | Transaction rolled back after publication | Separate publication from commit; read DB after transaction |
| `@Transactional` test never fires `AFTER_COMMIT` listener | Test-managed transaction rolls back by default | Test real commits or intentionally use `TestTransaction` |
| Listener runs yet writes nothing to DB | Post-commit callback lacks a valid write transaction | Check new transaction config or `@ApplicationModuleListener` behavior |
| Two events emitted for one reservation | Using both `registerEvent` and `publishEvent`, or retry duplication | Standardize on one publication path and add idempotency |
| No event after native SQL update | SQL bypasses Spring Data's aggregate event mechanism | Publish explicitly in the owning use case |
| Consumer fails with lazy loading error | Event carries an internal JPA entity | Switch to immutable published DTOs |
| `saveAndFlush` used to “guarantee post-commit events” | Confusing flush with commit | Test transaction boundaries and listener phases |
| Event test passes alone, fails in suite | Shared fixtures, races, overlapping async consumers | Reset data, use unique IDs, await conditions |
| Mock tests pass, production loses events | Mocked repository skips Spring Data event publication | Add module tests using real repositories |
| Listener fails yet reservation stays | Consumer runs after producer commit | Design retries, recovery, and idempotent side effects |
| `verify()` passes yet cross-table SQL exists | Dependency hidden in JDBC string | Review SQL/DB privileges and integration tests |
| Publication registry writes nothing | Missing persistence dependency/schema or config | Test registry against a migrated database |
| H2 passes, PostgreSQL fails | Dialect, constraint, isolation, or migration differences | Test production-type engine via Testcontainers |

### 18.1. Ordered Debugging Checklist

When an event “disappears” after saving an aggregate:

1. Did the aggregate **register** the event in the right domain method?
2. Did the use case call a Spring Data repository method that **publishes domain events**?
3. Is the repository a real Spring Data proxy rather than a mock/fake bypassing publication interceptors?
4. Did the transaction start through a Spring proxy, and using which transaction manager?
5. Was the event **published**, followed by a transaction rollback?
6. Does the listener use `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener`?
7. Does the listener require `AFTER_COMMIT`, and did the test let the transaction genuinely commit?
8. Does the listener run synchronously or asynchronously? Does the test await the right condition?
9. If the listener failed, is a publication registry/retry active, or was the event lost in memory?
10. Is the consumer idempotent with DB constraints preventing duplicate side effects?

Never blindly add extra `publishEvent(...)` calls across layers before finding the missing link; doing so easily turns a “missing event” bug into a “duplicate event” bug.

## 19. Hands-On Exercise: Events After Saving a Booking

Suppose a ticketing system has `booking`, `payment`, and `notification`:

- Booking creates a `Booking` aggregate, persists it via `BookingRepository`, and publishes `BookingPlaced`.
- Payment listens to create a payment request owned by Payment.
- Notification listens to send a booking confirmation.
- If Booking does not commit, a “booking placed” event must **never** be acted upon as a committed fact.

### 19.1. Requirements

1. Create a `Booking` aggregate extending `AbstractAggregateRoot<Booking>` or using `@DomainEvents` manually—**pick one mechanism only**.
2. When `Booking.place(...)` succeeds, register `BookingPlaced(bookingId, customerId, occurredAt)` without any JPA entity fields.
3. Place `BookingPlaced` in `booking.events` and expose `@NamedInterface("events")`.
4. Configure Payment with `allowedDependencies = "booking::events"` and never import `booking.internal.BookingRepository`.
5. Write an `@ApplicationModuleTest` for Booking using `PublishedEvents`: assert one event with the matching `bookingId` on successful save.
6. Create a fixture causing the use case to reject before save; assert zero `BookingPlaced` events and zero new bookings.
7. Write a rollback test failing after save but before commit: assert no booking persisted and no `AFTER_COMMIT` listener side effect.
8. With a real commit: test the consumer creating one payment request, awaiting completion if asynchronous.
9. Replay the same `BookingPlaced` event: payment requests for that `bookingId` must stay at one.
10. Add `ApplicationModules.verify()` and a CI gate covering architecture, database, and event integration.

### 19.2. Design Hints

```mermaid
flowchart LR
    C["Client"] --> B["BookingOperations"]
    B --> A["Booking aggregate"]
    A --> R["BookingRepository.save"]
    R --> E["BookingPlaced"]
    P["Payment listener"] -->|"receives after commit"| E
    N["Notification listener"] -->|"receives after commit"| E
    P --> D[("payment_request")]
```

This is a collaboration diagram: distinguish **runtime event arrows** from publisher to consumer from **Java dependencies** of listeners onto public event types.

Expected outcome matrix:

| Test case | Publication | Commit | Payment side effect |
| --- | --- | --- | --- |
| Valid booking, save and commit | `BookingPlaced` emitted | Yes | One contract-compliant payment request |
| Invalid input, rejected before save | No success event | No new booking | None |
| Booking saved then transaction rolls back | May have published in-transaction | No | No `AFTER_COMMIT` side effect |
| Consumer fails on first try after producer commit | Published | Booking still committed | Absent initially; requires retry/recovery |
| Event processed repeatedly | May arrive more than once | Booking committed | Still only one business effect |

**Self-check question:** If `PublishedEvents` passes yet no payment request row exists, investigate **whether the listener was bootstrapped, whether the transaction committed, whether the async consumer finished, and whether retry is active**—not just Booking's repository.

### 19.3. A Dependency Self-Check

Try adding:

```java
// payment/internal/WrongListener.java -- anti-pattern.
import com.example.shop.booking.internal.BookingRepository;
```

With `booking` as a closed module and `internal` unexposed, the architecture test must catch this invalid reference. Fix it so the listener relies solely on `BookingPlaced` and genuinely required public query contracts, never Booking's internal entities or repositories.

## 20. CI Quality Gate Protecting Aggregate → Event → Consumer

A pipeline should reflect each distinct promise:

```text
Pull request
   |
   +-- Compile + unit tests
   |      -> Aggregate decides properly, payload semantically valid
   |
   +-- ModularityTests
   |      -> ApplicationModules.verify()
   |      -> No cycles, no internal imports, valid allowedDependencies
   |
   +-- @ApplicationModuleTest + real repository
   |      -> Saving aggregate truly publishes expected events
   |      -> Fixtures, DB state, non-publication cases
   |
   +-- PostgreSQL / Testcontainers + transaction tests
   |      -> Migrations, commits, rollbacks, constraints, concurrency
   |
   +-- Event integration / publication registry tests
   |      -> AFTER_COMMIT, consumer side effects, retries, idempotency
   |
   +-- All required gates pass → eligible for merge review
```

### 20.1. Which Changes Should Trigger Which Tests?

| Change | Priority tests |
| --- | --- |
| Changing aggregate creation/mutation methods | Aggregate unit tests and module event tests |
| Switching `repository.save` to native SQL | Re-verify event publication mechanism, module/integration tests |
| Renaming/changing `StockReserved` schema | Consumer contract and serialization tests |
| Changing `@Transactional` or propagation | Rollback/commit and `AFTER_COMMIT` tests |
| Switching listener sync → async | Integration tests with condition waiting, cleanup, and retries |
| Changing reservation DB schema | Migration and DB module tests on a real engine |
| Adding a new event consumer | `allowedDependencies` check and consumer idempotency tests |
| Enabling/changing publication registry | Publication persistence tests and retry/restart scenarios |

### 20.2. Operational Conditions

- CI has a supported container runtime if PostgreSQL/Testcontainers tests are mandatory.
- Migrations and test fixtures apply to a clean database or controlled baseline state.
- Never use production databases or production credentials for tests/cleanup.
- Async listener tests have explicit timeouts, report clear failures on non-completion, and do not depend on `Thread.sleep`.
- The test runner actually discovers `@Test` methods without skipping them via misconfiguration.
- Architecture, persistence, or event integration failures **fail the job** rather than merely logging warnings.
- Never silently downgrade tests from PostgreSQL to H2 when containers fail while treating verification quality as equivalent.

With Maven, `./mvnw -B test` can run JUnit/module tests alongside a separate integration stage per Surefire/Failsafe configuration; Gradle uses its corresponding tasks. Exact commands depend on build configuration—never assume all container/event tests execute until you verify test discovery and pipeline definitions.

## 21. Checklist Before Claiming “Event Was Persisted Properly”

- [ ] Domain events express business decisions and have clear owning producers.
- [ ] Aggregates record events on valid transitions and never emit success events when rejected.
- [ ] Understand the difference between `registerEvent(...)`, `repository.save(...)`, `flush`, and commit.
- [ ] If using `AbstractAggregateRoot`, do not double-publish the same fact via `ApplicationEventPublisher`.
- [ ] If using manual `@DomainEvents`, implement proper clearing after publication.
- [ ] Verify the persistence path actually triggers Spring Data's domain-event mechanism.
- [ ] Event payloads are small contracts, never leaking internal entities or repositories.
- [ ] `@NamedInterface("events")` and `allowedDependencies` constrain consumers.
- [ ] `ApplicationModules.verify()` runs in CI to catch invalid imports and cycles.
- [ ] `@ApplicationModuleTest`/`PublishedEvents` assert event **type, count, and payload** matching the request/aggregate.
- [ ] DB state is asserted after the service transaction completes, not solely after `save`/`flush`.
- [ ] Rejection-before-save tests emit zero success events and leave zero stray reservations.
- [ ] Post-publication rollback tests inspect the DB and `AFTER_COMMIT` listeners without blindly forcing `PublishedEvents` to be empty.
- [ ] Real-commit tests verify transactional listeners rather than relying solely on default-rollback tests.
- [ ] Consumers handle duplicate event deliveries safely with tested idempotent side effects.
- [ ] If using a publication registry, its schema/persistence/retries and consumer-failure scenarios are tested.
- [ ] Async listeners are awaited via explicit conditions and timeouts rather than fixed sleeps.
- [ ] PostgreSQL/Testcontainers or a production-type engine guards critical migration/transaction differences.
- [ ] Fixtures, IDs, and cleanup are independent of test ordering and parallel runs.
- [ ] CI quality gates enforce architecture, module/database, and event integration tests.

**Takeaway:** **“Event registered,” “event published,” “aggregate committed,” and “consumer processed” are four different statements.** When Spring Data saves an aggregate with pending domain events, events may publish inside the transaction prior to commit. Therefore, verify publication with `PublishedEvents`, verify durability in the database after the transaction, and verify cross-module behavior with `AFTER_COMMIT` listeners plus retry/idempotency tests. Pair those checks with `ApplicationModules.verify()` in CI so both Spring Modulith boundaries and data stay protected as the application evolves.
