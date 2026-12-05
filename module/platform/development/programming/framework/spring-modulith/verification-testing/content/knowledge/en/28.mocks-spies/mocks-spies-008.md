# Mocking Repositories Destroys Persistence Evidence

## 1. Test Passes When `save()` Was Called, Yet the Database May Still Be Empty

Look at a very common assertion:

~~~java
verify(orderRepository).save(any(OrderEntity.class));
~~~

If `orderRepository` is a **Mockito mock**, the assertion proves only that `OrderService` called a method named `save` on a mock with a matching argument. It **does not prove** that:

- The JPA provider was invoked.
- Hibernate generated a valid `INSERT` statement.
- Tables, columns, relationships, and converters are mapped properly.
- Values were written to the database rather than sitting only in the persistence context.
- Database unique constraints or foreign keys work.
- The transaction committed instead of rolling back when the test ended.
- A fresh query can read back the right data.
- Events emitted after business logic match durable data.

Those things can be verified only with a **real repository implementation and persistence infrastructure** at an appropriate test layer.

In the **SPRING_MODULITH_VERIFICATION_TESTING** course, the goal is developing skills to verify Spring Modulith architectural boundaries with `ApplicationModules` and inter-module dependency rules; practicing `@ApplicationModuleTest`, events, databases, and integration testing; and combining CI quality gates to prevent invalid dependencies and regressions. This lesson belongs to the **Mocks and Spies** chapter, specifically addressing **"Mocking Repositories Destroys Persistence Evidence."**

**Core message:** Mocking a repository is **not wrong in every situation**. It can make perfect sense in a **unit test** checking only orchestration. It becomes a problem when a test claims to verify **persistence, transactions, JPA mappings, or database constraints**, while the path to the database has been replaced with a mock.

### After This Lesson, You Will Be Able To

1. Distinguish evidence for **`save` invocation**, **managed entity state**, **flush**, **commit**, and **read-back data**.
2. Choose when `@Mock OrderRepository` suffices and when the real `OrderRepository` must stay.
3. Write `@ApplicationModuleTest(STANDALONE)` for `orders`, mocking only cross-module APIs.
4. Use `@DataJpaTest` to verify JPA mappings, constraints, and queries against a test database.
5. Write commit/rollback tests via Spring-managed services, avoiding the `@Transactional`-on-test trap.
6. Distinguish `save()`, `saveAndFlush()`, `EntityManager.flush()`, `clear()`, and transaction completion.
7. Verify events with `PublishedEvents` without inferring listeners completed.
8. Protect module boundaries with `ApplicationModules.verify()` and coordinate test layers in CI.

## 2. "Saved" Is a Sequence of States, Not a Boolean

The phrase "the order was saved" needs precision:

| Evidence layer | Question to answer | Appropriate method |
| --- | --- | --- |
| **Invocation** | Did the code call `save(entity)`? | Mockito `verify(repository).save(...)`. |
| **State in persistence context** | Is the entity managed or tracked by Hibernate? | JPA test with `EntityManager`, checking state in transaction. |
| **Flush** | Were changes synchronized to the database via SQL? | `saveAndFlush`, `EntityManager.flush()`, SQL/constraint assertions. |
| **Commit** | Did the transaction holding the changes complete successfully? | Spring-managed service, real transaction, test holds no outer rollback transaction. |
| **Read-back** | Can a separate query read back the exact row/fields? | Real repository or JDBC in an independent transaction/persistence context. |
| **Durability/failure recovery** | Across restarts, concurrency, and connection failures, does data satisfy the contract? | Integration/system tests with a suitable database and failure scenarios. |

A `save` call does not equal `flush`; `flush` does not equal `commit`; and a `commit` on an in-memory test database still does not prove every characteristic of a production database.

~~~mermaid
flowchart TD
    A["OrderService.place(...)"] --> B["OrderRepository.save(entity)"]
    B --> C["JPA Persistence Context"]
    C --> D["Flush SQL"]
    D --> E{"Transaction outcome"}
    E -->|"COMMIT"| F[("Database row committed")]
    E -->|"ROLLBACK"| G["Change not committed"]
    F --> H["Independent read verifies state"]
    M["Mockito mock repository"] -. "Stops here" .-> B
~~~

This diagram outlines a typical JPA transaction. Depending on ID generation, cascades, and providers, SQL may execute at different times. Do not rely on a fixed SQL timing unless ID generation and flush mode are explicitly specified.

## 3. Test Boundaries Determine Which Repositories Are Mocked

A dependency plays different roles depending on **test scope**:

| Test layer | System under test | The module's own repository |
| --- | --- | --- |
| **Service unit test** | A single `OrderService` object, no Spring. | **Can be mocked** to control/observe orchestration; makes no database claims. |
| **Domain policy unit test** | Plain Java `OrderPolicy`. | Usually needs no repository. |
| **JPA slice** | Entity mappings, repository queries, database constraints. | **Keep real** via `@DataJpaTest`. |
| **Spring Modulith module test** | `orders` module behavior, transactions, database, and events. | **Keep real** when persistence is part of the goal. |
| **Multi-module integration** | `orders` collaborating with `customers`/other modules. | Keep real repositories involved in the contract under test. |
| **Application/system test** | Full application via API/broker. | Use real persistence infrastructure or a representative test environment. |

**The boundary to mock in a module test is normally another module's public API or an external I/O port**, not the repository of the module you are protecting.

In the example below, `orders` uses `customers.api.CustomerEligibility` to verify customers. `CustomerEligibility` can be mocked when testing `orders` in isolation; `orders.internal.OrderRepository` must be real so the test can verify data.

## 4. Running Example: The orders and customers Modules

Suppose the Spring Boot application root package is `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── customers
│   ├── api
│   │   ├── CustomerEligibility.java
│   │   └── package-info.java
│   └── internal
│       ├── CustomerEligibilityService.java
│       └── CustomerRepository.java
└── orders
    ├── OrderService.java
    ├── OrderRejectedException.java
    ├── package-info.java
    ├── events
    │   ├── OrderPlaced.java
    │   └── package-info.java
    └── internal
        ├── OrderEntity.java
        ├── OrderStatus.java
        └── OrderRepository.java
~~~

Business requirements:

1. Customers must be verified by public API `customers.api.CustomerEligibility`.
2. `orders` accepts only positive amounts and non-blank `clientReference`.
3. Each `clientReference` must be **unique** per the example contract.
4. When eligible, save `OrderEntity` with `OrderStatus.ACCEPTED`.
5. Publish `OrderPlaced` containing `orderId`, `customerId`, amount, and `eventId`.
6. If an error occurs before commit, the `orders` module transaction must roll back.

~~~mermaid
flowchart LR
    T["@ApplicationModuleTest orders"] --> S["orders.OrderService (REAL)"]
    S --> C["customers.api.CustomerEligibility (MOCK)"]
    S --> R["orders.internal.OrderRepository (REAL)"]
    S --> P["ApplicationEventPublisher (REAL)"]
    R --> DB[("Test database")]
    P --> EV["PublishedEvents"]
    R2["customers.internal.CustomerRepository"] -. "Not loaded in STANDALONE" .-> C
~~~

The diagram's aim is **verifying real `orders` persistence without starting `customers`'s implementation**.

### 4.1. Public API and Named Interface of customers

File `customers/api/CustomerEligibility.java`:

~~~java
package com.example.shop.customers.api;

import java.util.UUID;

public interface CustomerEligibility {
    boolean canPlaceOrder(UUID customerId);
}
~~~

File `customers/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.customers.api;
~~~

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "customers :: api"
)
package com.example.shop.orders;
~~~

Under default module detection by direct subpackages, `orders` should import only `customers.api`. Never inject `customers.internal.CustomerRepository` into `orders` for testing convenience; that violates the boundary and is not legitimized by Mockito.

## 5. Entities and Repositories Have Real Persistence Invariants

File `orders/internal/OrderStatus.java`:

~~~java
package com.example.shop.orders.internal;

public enum OrderStatus {
    ACCEPTED,
    CANCELLED
}
~~~

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "shop_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_shop_orders_client_reference",
        columnNames = "client_reference"))
public class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Column(name = "client_reference",
            nullable = false, length = 64)
    private String clientReference;

    @Column(name = "total", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal total;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    protected OrderEntity() {} // Constructor for JPA.

    public OrderEntity(UUID id,
                       UUID customerId,
                       String clientReference,
                       BigDecimal total) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.clientReference = Objects.requireNonNull(clientReference);
        this.total = Objects.requireNonNull(total);
        this.status = OrderStatus.ACCEPTED;
    }

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public String getClientReference() { return clientReference; }
    public BigDecimal getTotal() { return total; }
    public OrderStatus getStatus() { return status; }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;
import java.util.UUID;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByClientReference(
            String clientReference);
}
~~~

In this sample, many things can be verified only by a real database/JPA provider:

- `@Table(name = "shop_orders")` and column names.
- Whether `@Enumerated(EnumType.STRING)` stores `ACCEPTED` properly.
- Whether `BigDecimal` with `precision=19, scale=2` preserves values as expected.
- Whether `nullable=false` is enforced in the running schema.
- Whether unique constraint `uk_shop_orders_client_reference` actually exists.
- Whether `findByClientReference(...)` generates an accurate query.

**Mocking `OrderRepository` performs none of these checks.**

> Sample code scope: production needs Flyway/Liquibase migrations, currency rules, indexes, tenancy, concurrency, timezones, auditing, and versioning as required. `@UniqueConstraint` only generates DDL automatically when schema generation is enabled; if production uses migrations, tests must run those migrations to prove real constraints exist.

## 6. Service Using Real Transactions and Event Publication

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal total,
        Instant occurredAt
) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `orders/OrderRejectedException.java`:

~~~java
package com.example.shop.orders;

import java.util.UUID;

public class OrderRejectedException extends RuntimeException {
    public OrderRejectedException(UUID customerId) {
        super("Customer not eligible: " + customerId);
    }
}
~~~

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final CustomerEligibility customers;
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(CustomerEligibility customers,
                        OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.customers = customers;
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public UUID place(UUID orderId,
                      UUID customerId,
                      String clientReference,
                      BigDecimal total) {
        createOrderAndPublish(
                orderId, customerId, clientReference, total);
        return orderId;
    }

    @Transactional
    public void placeAndFail(UUID orderId,
                             UUID customerId,
                             String clientReference,
                             BigDecimal total) {
        createOrderAndPublish(
                orderId, customerId, clientReference, total);

        // Solely for demonstrating rollback in tests.
        throw new IllegalStateException("Simulated failure");
    }

    private void createOrderAndPublish(UUID orderId,
                                       UUID customerId,
                                       String clientReference,
                                       BigDecimal total) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(clientReference, "clientReference");
        Objects.requireNonNull(total, "total");

        if (clientReference.isBlank() ||
                clientReference.length() > 64 ||
                total.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order input");
        }

        if (!customers.canPlaceOrder(customerId)) {
            throw new OrderRejectedException(customerId);
        }

        orders.save(new OrderEntity(
                orderId, customerId, clientReference, total));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, customerId,
                total, Instant.now()));
    }
}
~~~

`OrderService` is the **system under test**. `CustomerEligibility` is the cross-module collaborator. `OrderRepository` and the publisher are real infrastructure of the `orders` module.

Notes:

1. Both public methods are called **through the Spring bean/proxy** in module tests. The private `createOrderAndPublish` helper runs inside the already-open transaction. Do not self-invoke another `@Transactional` method on `this` expecting a new proxy transaction.
2. `orders.save(...)` may not flush SQL immediately; when `place` returns successfully through the proxy, the transaction normally has committed.
3. An unchecked exception in `placeAndFail` causes the source transaction to roll back per Spring's default configuration.
4. `publisher.publishEvent` runs **inside** the source transaction; observing the published event does not mean a post-commit listener processed it.
5. `placeAndFail` is a pedagogical example. In production, test real failure scenarios or use fixtures rather than adding a public API that intentionally throws.

## 7. Anti-Pattern: Module Test Mocks the Repository and Claims to Verify Persistence

Here is an **anti-pattern** test:

~~~java
@ApplicationModuleTest
class MisleadingOrderPersistenceTests {

    @Autowired OrderService service;

    @MockitoBean CustomerEligibility customers;

    // Wrong target: replacing the very repository under verification.
    @MockitoBean OrderRepository repository;

    @Test
    void storesOrder() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        when(customers.canPlaceOrder(customerId))
                .thenReturn(true);

        service.place(
                orderId, customerId,
                "client-ref-001", new BigDecimal("100000.00"));

        verify(repository).save(any(OrderEntity.class));
    }
}
~~~

This test can pass even when:

- The `shop_orders` table does not exist.
- The `client_reference` mapping is broken.
- The unique constraint was dropped from migrations.
- The entity uses the wrong column type.
- The transaction never commits.
- The database contains no row for that `orderId`.

`@MockitoBean OrderRepository` replaces the repository bean with a Mockito mock in the Spring Test context. When `OrderService` calls `save`, the mock records an invocation **without running any JPA implementation**. The test measures only orchestration, yet the name `storesOrder` makes an overly broad claim.

### 7.1. Verifying save Does Not Prove Exact Arguments When Using any()

~~~java
verify(repository).save(any(OrderEntity.class));
~~~

This line also fails to assert whether `OrderEntity` carries the right `customerId`, `clientReference`, `total`, or `status`.

To test orchestration alone, you can use `ArgumentCaptor<OrderEntity>` and assert fields; yet even with accurate payloads, there is **still no persistence evidence**. Another database test remains mandatory when data durability is contractual.

### 7.2. The Bottleneck: The Test Stops Short of JPA

~~~mermaid
flowchart LR
    S["Real OrderService"] --> M["OrderRepository Mockito mock"]
    M --> V["verify(save) PASS"]
    D[("Real database")] -. "No calls reach DB" .-> M
    C["JPA mappings/constraints"] -. "Never executed" .-> M
~~~

Adding more `verifyNoMoreInteractions`, `InOrder`, or `times(1)` **does not reopen the path from the mock to the database**.

## 8. When Mocking a Repository Is Right: Orchestration Unit Tests

In a unit test **without starting Spring**, the repository is a port of the `OrderService` class. Mocking lets you control responses and inspect passed data quickly.

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.orders.internal.OrderStatus;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTests {

    @Mock CustomerEligibility customers;
    @Mock OrderRepository repository;
    @Mock ApplicationEventPublisher publisher;

    @Test
    void preparesExpectedEntityForRepository() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        String reference = "reference-123";
        var amount = new BigDecimal("100000.00");

        when(customers.canPlaceOrder(customerId))
                .thenReturn(true);

        var service = new OrderService(
                customers, repository, publisher);

        service.place(orderId, customerId, reference, amount);

        var captor = ArgumentCaptor.forClass(OrderEntity.class);
        verify(repository).save(captor.capture());

        var submitted = captor.getValue();
        assertThat(submitted.getId()).isEqualTo(orderId);
        assertThat(submitted.getCustomerId())
                .isEqualTo(customerId);
        assertThat(submitted.getClientReference())
                .isEqualTo(reference);
        assertThat(submitted.getTotal())
                .isEqualByComparingTo(amount);
        assertThat(submitted.getStatus())
                .isEqualTo(OrderStatus.ACCEPTED);

        verify(publisher).publishEvent(
                org.mockito.ArgumentMatchers.any(OrderPlaced.class));
    }
}
~~~

**Valid conclusion from this unit test:** the service constructs an entity with accurate data, asks the repository to save it, and asks the publisher to emit an event. **Invalid:** "the row was saved/committed in the database" or "the `AFTER_COMMIT` listener ran."

The service's `@Transactional` **does not open a transaction** in a unit test because the service was instantiated with `new`, not through a Spring proxy. The test uses Mockito `@Mock`, not Spring Test bean overrides.

### 8.1. Testing the Negative Path in Unit Tests

~~~java
@Test
void rejectedCustomerDoesNotRequestPersistence() {
    UUID customerId = UUID.randomUUID();
    when(customers.canPlaceOrder(customerId))
            .thenReturn(false);

    var service = new OrderService(
            customers, repository, publisher);

    assertThatThrownBy(() ->
            service.place(
                    UUID.randomUUID(),
                    customerId,
                    "reference-456",
                    new BigDecimal("100000.00")))
            .isInstanceOf(OrderRejectedException.class);

    verifyNoInteractions(repository, publisher);
}
~~~

This snippet belongs in `OrderServiceUnitTests`, needing static imports `assertThatThrownBy` and `verifyNoInteractions`. It protects the contract **do not request save/publish** when the customer is rejected. Still, it remains evidence only of method invocations on mocks.

## 9. Right Module Test: Keep the JPA Repository Real, Mock Cross-Module APIs

In `@ApplicationModuleTest`, the default bootstrap mode is `STANDALONE`: only the module containing the test is loaded. The `CustomerEligibility` implementation in `customers` may not be loaded; use `@MockitoBean` to supply a fake public collaborator. **Never declare `@MockitoBean OrderRepository`**.

~~~java
package com.example.shop.orders;

import com.example.shop.customers.api.CustomerEligibility;
import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderRepository;
import com.example.shop.orders.internal.OrderStatus;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderModulePersistenceTests {

    @Autowired OrderService service;

    // Real Spring Data JPA bean.
    @Autowired OrderRepository repository;

    // Replace only the public collaborator outside the orders module.
    @MockitoBean CustomerEligibility customers;

    @Test
    void acceptedOrderIsStoredAndEventIsPublished(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        String reference = "ref-" + UUID.randomUUID();
        var amount = new BigDecimal("100000.00");

        when(customers.canPlaceOrder(customerId))
                .thenReturn(true);

        service.place(orderId, customerId, reference, amount);

        verify(customers).canPlaceOrder(customerId);

        // Query the real repository, rather than verifying save on a mock.
        assertThat(repository.findById(orderId))
                .get()
                .satisfies(order -> {
                    assertThat(order.getCustomerId())
                            .isEqualTo(customerId);
                    assertThat(order.getClientReference())
                            .isEqualTo(reference);
                    assertThat(order.getTotal())
                            .isEqualByComparingTo(amount);
                    assertThat(order.getStatus())
                            .isEqualTo(OrderStatus.ACCEPTED);
                });

        assertThat(repository.findByClientReference(reference))
                .isPresent();

        // Real publisher; event is observed in the module test.
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.customerId())
                            .isEqualTo(customerId);
                    assertThat(event.total())
                            .isEqualByComparingTo(amount);
                });
    }
}
~~~

The test uses a Spring Test context, real `OrderService`, real Spring Data JPA repository, and real `ApplicationEventPublisher`. It verifies **read-back data** plus an `OrderPlaced` with accurate payload instead of merely checking a `save` call.

Execution prerequisites: module test starter, Spring Data JPA, datasource, transaction manager, and `shop_orders` schema must be configured. With Spring Framework 6.2+ (such as Spring Boot 3.4+), `@MockitoBean` is the matching annotation; older Boot versions may need `@MockBean` per version.

### 9.1. Why Not Mock the Event Publisher?

If a module test wants to verify real events, do not replace `ApplicationEventPublisher` with a Mockito mock. `PublishedEvents` observes Spring's event emission, whereas `verify(mockPublisher).publishEvent(...)` proves only a Java call.

**Yet `PublishedEvents` also has limits:** it does not by itself prove the transaction committed, that external module listeners ran, or that the Event Publication Registry completed a publication. Producer tests and listener/registry integration tests protect different layers.

## 10. Distinguishing Same-Transaction Reads from Post-Commit Reads

JPA maintains a **first-level cache/persistence context**. If a test stays inside the same transaction and `EntityManager`, `findById(id)` can return a **managed entity** without issuing a fresh database query. An assertion like:

~~~java
repository.save(entity);
assertThat(repository.findById(id)).isPresent();
~~~

does not necessarily prove SQL flushed, much less that the transaction committed.

To strengthen evidence, you can:

1. `flush()` changes so the database executes SQL/constraints.
2. `clear()` the persistence context before re-querying, preventing returns from the first-level cache.
3. End the transaction successfully and read from **another transaction** when proving commit.
4. When real SQL/schema guarantees matter, verify via JDBC or dedicated database tests rather than relying solely on object state.

### 10.1. @DataJpaTest: Force Flush, Clear, Then Read Back

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class OrderRepositoryJpaTests {

    @Autowired OrderRepository repository;
    @PersistenceContext EntityManager entityManager;

    @Test
    void writesSqlAndReloadsMappedEntity() {
        UUID id = UUID.randomUUID();
        String reference = "ref-" + UUID.randomUUID();

        repository.save(new OrderEntity(
                id, UUID.randomUUID(), reference,
                new BigDecimal("12345.60")));

        entityManager.flush();
        entityManager.clear();

        var reloaded = repository.findById(id).orElseThrow();
        assertThat(reloaded.getClientReference())
                .isEqualTo(reference);
        assertThat(reloaded.getTotal())
                .isEqualByComparingTo("12345.60");
        assertThat(reloaded.getStatus())
                .isEqualTo(OrderStatus.ACCEPTED);
    }
}
~~~

`flush` forces Hibernate to synchronize SQL to the DB within the active transaction; `clear` forces JPA to reload rather than returning the stale managed entity.

**Important:** `@DataJpaTest` is transactional by default and **rolls back after each test**. This test proves SQL/mapping/read-back **within the transaction**, not that the row survives after the test ends.

### 10.2. @DataJpaTest Does Not Test the Whole Module

JPA slice tests focus on entities, repositories, queries, and persistence config. They **do not replace** `@ApplicationModuleTest`, which runs `OrderService`, business transactions, and Spring events. Both layers complement each other.

## 11. save(), saveAndFlush(), and Commit: Truth Table

| Operation | What can it do? | What it does NOT automatically prove |
| --- | --- | --- |
| `repository.save(entity)` | Makes the entity managed/performs persist or merge per Spring Data. | SQL was sent, constraints checked, or committed. |
| `repository.saveAndFlush(entity)` | Saves then requests flushing the persistence context. | Transaction committed or data survives rollback. |
| `entityManager.flush()` | Synchronizes pending changes as SQL in the transaction. | Commit succeeded or non-DB side effects completed. |
| `entityManager.clear()` | Detaches managed entities from the persistence context. | Commit; it only prevents the next read from hitting the first-level cache. |
| `TransactionTemplate.execute(...)` succeeds | The template-managed transaction finished per propagation/config. | Every external side effect necessarily succeeded. |
| Calling an `@Transactional` method via proxy succeeds | For a transaction opened by the method, commit normally completes before returning. | Async listeners or brokers completed. |
| `verify(mockRepo).save(...)` | A matching invocation occurred. | **Any** of the JPA/database properties above. |

### 11.1. When Do Constraint Violations Appear?

With unique constraints, errors may surface **at flush or commit**, not necessarily at `save`. Hence this is insufficient:

~~~java
repository.save(first);
repository.save(second);
// No assertions or flush: unknown whether the constraint was checked.
~~~

Use a real repository, real schema, force flush when needed, and assert the exception or outcome **in an appropriate transaction**. Never treat a non-throwing `save` as proof the DB accepted the data.

## 12. Unique Constraints: Mock Repositories Easily Miss Regressions

Suppose the contract mandates no two orders share the same `clientReference`. A bug in a production migration accidentally drops the unique index. A Mockito test:

~~~java
verify(repository, times(2)).save(any(OrderEntity.class));
~~~

cannot detect that regression. The mock **has no index** to enforce and does not behave like a database.

### 12.1. JPA Test Catching Duplicates on Flush

~~~java
@Test
void databaseRejectsDuplicateClientReference() {
    String reference = "dup-" + UUID.randomUUID();

    repository.saveAndFlush(new OrderEntity(
            UUID.randomUUID(), UUID.randomUUID(),
            reference, new BigDecimal("100.00")));

    assertThatThrownBy(() ->
            repository.saveAndFlush(new OrderEntity(
                    UUID.randomUUID(), UUID.randomUUID(),
                    reference, new BigDecimal("200.00"))))
            .isInstanceOf(
                    org.springframework.dao.DataIntegrityViolationException.class);
}
~~~

This is an additional method in `OrderRepositoryJpaTests`, needing static import `assertThatThrownBy`. Spring Data typically translates DB constraint errors into `DataIntegrityViolationException`; the exact exception type can depend on JPA provider, dialect, and failure point (flush/commit). If tests run against a database different from production, calibrate assertions to the real contract and verify schemas/migrations rather than pinning to vendor implementation details.

**Do not continue querying with the same `EntityManager` after a constraint violation** in this test; the JPA transaction may already be marked rollback-only. To test recovery logic, use a separate transaction and clear boundaries.

### 12.2. Risks of Check-Then-Insert

A service may check:

~~~java
if (repository.findByClientReference(reference).isPresent()) {
    throw new DuplicateOrderReferenceException();
}
repository.save(entity);
~~~

Yet under concurrency, two transactions can both read "not present" before both insert. Thus database unique constraints and transaction isolation remain essential; a mock repository can be stubbed to return empty to both and completely miss the race.

If you need explicit business error mapping, translate exceptions at the right transaction boundary and test against a matching database. **Never rely on mocked `findBy...` to prove duplicate prevention under concurrent requests.**

## 13. Rollback: verify(save) Can Still PASS Even When the Row Never Commits

In `OrderService.placeAndFail`, the sequence is:

~~~text
transaction BEGIN
  orders.save(new OrderEntity(...))
  publisher.publishEvent(new OrderPlaced(...))
  throw IllegalStateException
transaction ROLLBACK
~~~

In a unit test:

~~~java
var service = new OrderService(customers, repository, publisher);
service.placeAndFail(orderId, customerId, reference, amount);
~~~

because `repository` is a mock and there is no Spring transaction proxy, `verify(repository).save(...)` still passes, yet the test **has no concept of database rollback**.

### 13.1. Module Test Verifying Real Database Rollback

Add a method to `OrderModulePersistenceTests`:

~~~java
@Test
void failureAfterSaveRollsBackOrder(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    String reference = "rollback-" + UUID.randomUUID();

    when(customers.canPlaceOrder(customerId))
            .thenReturn(true);

    assertThatThrownBy(() ->
            service.placeAndFail(
                    orderId, customerId, reference,
                    new BigDecimal("100000.00")))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Simulated failure");

    // save was called, yet the transaction rolled back.
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(repository.findByClientReference(reference))
            .isEmpty();

    // PublishedEvents may still have observed OrderPlaced,
    // because publishEvent ran BEFORE the exception.
    // Do not assert events is empty solely due to rollback.
}
~~~

Add import `assertThatThrownBy`. In this test, the `events` parameter is unused directly; you may remove it if not observing events. This checks **real rollback** when `OrderService` is Spring-managed, backed by a transaction manager and real repository, with **no outer test transaction**.

### 13.2. Rollback Does Not Erase the Fact That "Publisher Was Called"

`PublishedEvents` in a module test may record an event published **before transaction rollback**. Conversely, `@TransactionalEventListener(AFTER_COMMIT)` does not execute if the source transaction rolls back. Tests must distinguish:

1. **Publisher invocation:** was `publishEvent` called?
2. **DB outcome:** commit or rollback?
3. **Listener phase:** did `AFTER_COMMIT` execute?
4. **Business side effect:** did the receiving module write/email/charge?

Do not use a single `verify(save)` or `PublishedEvents` assertion to infer all four.

## 14. @Transactional on Tests: The "Saved" Yet Uncommitted Trap

Suppose you write:

~~~java
@ApplicationModuleTest
@Transactional
class TransactionalOrderTests {

    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    @Test
    void orderExistsWithinOpenTestTransaction() {
        service.place(orderId, customerId, reference, amount);
        assertThat(repository.existsById(orderId)).isTrue();
    }
}
~~~

This is an **illustrative snippet** (needing full fields/fixtures), not a valid commit test. Spring Test normally opens a transaction around the test and **rolls back when the test ends**. `OrderService.place` may join that same transaction; when `existsById` runs, the row/managed entity is visible yet **uncommitted**.

### 14.1. What Does a Test Need to Prove Commit?

- Do not blindly wrap the test in an outer `@Transactional`.
- Call public `@Transactional` methods through the **Spring-managed proxy**.
- Let the service transaction **complete before running verification queries**.
- When isolation is needed, read from a new transaction or independent connection.
- Include a rollback control test using the same datasource/schema.

In `OrderModulePersistenceTests` in Section 9, we deliberately **did not add `@Transactional` to the test class or method**. Once `service.place` returns normally, the transaction opened by the service has usually committed; the repository query afterward executes as a fresh call.

### 14.2. TransactionTemplate Clarifies Boundaries

A pattern for verifying persistence independently:

~~~java
@Autowired TransactionTemplate tx;
@Autowired OrderRepository repository;

@Test
void committedEntityIsVisibleFromSeparateRead() {
    UUID id = UUID.randomUUID();
    String reference = "tx-" + UUID.randomUUID();

    tx.executeWithoutResult(status ->
            repository.save(new OrderEntity(
                    id, UUID.randomUUID(), reference,
                    new BigDecimal("10.00"))));

    // Write transaction finished successfully.
    Boolean present = tx.execute(status ->
            repository.existsById(id));

    assertThat(present).isTrue();
}
~~~

This is a snippet from a Spring/JPA integration test with a `TransactionTemplate` bean, not placed inside an outer `@Transactional` test. If an outer transaction actually exists, the template's default `REQUIRED` propagation **joins** that transaction instead of creating a separate commit. Explicit transaction manager/propagation configuration is required to draw valid conclusions.

### 14.3. TestTransaction and @Commit Must Be Used Intentionally

In Spring Test, `TestTransaction` lets you control the end of a test-managed transaction; `@Commit` or `@Rollback(false)` alters default behavior. Use them when checking specific commit boundaries, while cleaning up test data and avoiding cross-test state dependencies.

`@DataJpaTest` normally rolls back to isolate tests; that is **great for JPA slices**, yet never mistake an assertion inside that transaction for proof of a durable commit.

## 15. Rejection Branch: No Save, No Event

A negative test can live entirely inside the module context, mocking only the cross-module public API:

~~~java
@Test
void rejectedCustomerCreatesNoOrderAndNoEvent(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    String reference = "denied-" + UUID.randomUUID();

    when(customers.canPlaceOrder(customerId)).thenReturn(false);

    assertThatThrownBy(() ->
            service.place(orderId, customerId, reference,
                    new BigDecimal("100000.00")))
            .isInstanceOf(OrderRejectedException.class);

    verify(customers).canPlaceOrder(customerId);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(repository.findByClientReference(reference))
            .isEmpty();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId))
            .isEmpty();
}
~~~

This method adds to `OrderModulePersistenceTests` and needs `assertThatThrownBy`. In the example service, the rejection check runs **before** `repository.save` and `publisher.publishEvent`, so both the row and event must be absent. That does **not** establish a universal rule that "when a transaction rolls back, `PublishedEvents` is always empty": if code already published before failing, the observer may still see the event.

### 15.1. Invalid Data Must Not Touch Collaborators

~~~java
@Test
void invalidAmountDoesNotUseExternalModuleOrDb(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();

    assertThatThrownBy(() ->
            service.place(orderId, UUID.randomUUID(),
                    "ref-invalid", BigDecimal.ZERO))
            .isInstanceOf(IllegalArgumentException.class);

    verifyNoInteractions(customers);
    assertThat(repository.existsById(orderId)).isFalse();
    assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, orderId)).isEmpty();
}
~~~

Add static imports `verifyNoInteractions` and `assertThatThrownBy`. The interaction check prevents calling the external module on invalid input, while the real repository confirms the corresponding persistence result.

## 16. SQL Mappings and Migrations Cannot Be Verified by Mocks

Entity annotations:

~~~java
@Column(name = "client_reference",
        nullable = false, length = 64)
private String clientReference;
~~~

do not guarantee the production schema has matching columns/indexes/constraints. When a project manages schemas with Flyway or Liquibase, annotations can drift from migrations while mocked tests stay green.

**Illustrative** PostgreSQL DDL matching the entity:

~~~sql
CREATE TABLE shop_orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    client_reference VARCHAR(64) NOT NULL,
    total NUMERIC(19, 2) NOT NULL,
    status VARCHAR(32) NOT NULL,
    CONSTRAINT uk_shop_orders_client_reference
        UNIQUE (client_reference)
);
~~~

This SQL explains the contract; it is not a migration created in the workspace. Adjust it for your real database/tenant/migrations. `@UniqueConstraint` affects generated DDL only when schema generation is enabled.

### 16.1. DDL Generation Can Hide Broken Migrations

Tests running with:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: create-drop
~~~

can generate schemas from entity annotations and pass even if a production migration lacks a unique index. For integration stages guarding migrations, **run real migrations** and consider:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
~~~

This config is purely illustrative and must match your real datasource and migration tool. `validate` does not check every constraint/index; test uniqueness, nullability, precision, and foreign keys explicitly when critical.

### 16.2. SQL Logs Do Not Prove Commit

An `insert into shop_orders...` log line proves SQL was generated/sent at some point, not that the transaction committed. If Hibernate flushes and then rolls back, SQL can still appear in logs. Tests must inspect state **past the transaction boundary**; enable SQL logs only as a diagnostic aid.

## 17. Test Databases Should Be Representative of Production

`@DataJpaTest` with H2 is convenient and fast, yet differs from PostgreSQL/MySQL/Oracle:

| Difference | Risk |
| --- | --- |
| `UUID`, `JSONB`, native enums, arrays | Entities/queries pass in H2 yet fail on production DB. |
| Collation/case sensitivity, unique constraints | Two strings compare as duplicate/distinct differently. |
| Numeric scale/rounding | `BigDecimal` values are not stored as expected. |
| Native SQL and dialects | Syntax errors or incompatible functions. |
| Isolation, locks, and deadlocks | Race conditions appear only against real DBs. |
| Triggers, generated columns, migrations | Auto-generated schemas lack production behavior. |

H2 can suffice for basic smoke/JPA mappings. When tests protect schemas, native queries, unique constraints, locking, or transaction semantics, include integration tests on a production-representative database.

### 17.1. Testcontainers Example for Module Tests

In Spring Boot 3.1+ with `@ServiceConnection` support, you can use:

~~~java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class OrderPostgresModuleTests {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @MockitoBean CustomerEligibility customers;
    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    @Test
    void persistsUsingRealPostgres() {
        // Stub public CustomerEligibility; call service.place(...).
        // Read back via real repository/JDBC after transaction commit.
        // Assert real PostgreSQL schema and constraints.
    }
}
~~~

This is a **test skeleton**, not a runnable class without adding imports, fixtures, Testcontainers modules, datasource, and schema/migrations. Match the image version to production. For older Boot without `@ServiceConnection`, use `@DynamicPropertySource` or compatible datasource configuration.

**Testcontainers is unnecessary in every unit test.** Pure domain rules should still run fast; pick a real database when vendor behavior affects the contract.

## 18. JDBC Read-Back Avoids JPA First-Level Cache Dependency

If a test calls `repository.findById` within the **same persistence context**, JPA can return a managed entity without querying the DB. One cross-check after the write transaction commits is `JdbcTemplate`:

~~~java
@Autowired JdbcTemplate jdbc;

@Test
void committedOrderIsVisibleInSqlQuery() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    String reference = "jdbc-" + UUID.randomUUID();

    when(customers.canPlaceOrder(customerId)).thenReturn(true);
    service.place(orderId, customerId, reference,
            new BigDecimal("100.00"));

    Integer rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM shop_orders WHERE id = ?",
            Integer.class,
            orderId);

    assertThat(rows).isEqualTo(1);
}
~~~

This snippet belongs to a module test with a datasource and `JdbcTemplate`, outside an auto-rollback outer transaction. `UUID` binding may need driver/dialect adaptation. The JDBC query executes SQL rather than returning an entity from JPA's first-level cache.

**Important:** if the JDBC query runs inside the **same uncommitted transaction**, it can still see pending data. Evidence strength depends on **read timing and transaction isolation**, not merely swapping `findById` for `SELECT`.

## 19. Queries, Converters, and Lazy Loading Also Vanish in Mocks

A real repository can also hit:

- Derived query `findByClientReference` using the wrong property or mapping.
- `@OneToMany`/`@ManyToOne` cascade/orphan removal behaving unexpectedly.
- `LazyInitializationException` when accessing associations outside transactions.
- Projections/DTOs failing to map aliases and data types.
- Native queries using the wrong dialect or case sensitivity.
- N+1 queries, locks, and isolation issues.

If a test merely writes:

~~~java
when(repository.findByClientReference(reference))
        .thenReturn(Optional.of(expectedOrder));
~~~

it returns the test-supplied object without executing query derivation, SQL, or converters.

### 19.1. JPA Slice Verifying Real Queries

~~~java
@Test
void queriesPersistedOrderByClientReference() {
    String reference = "query-" + UUID.randomUUID();
    UUID id = UUID.randomUUID();

    repository.saveAndFlush(new OrderEntity(
            id, UUID.randomUUID(), reference,
            new BigDecimal("42.00")));
    entityManager.clear();

    assertThat(repository.findByClientReference(reference))
            .get()
            .extracting(OrderEntity::getId)
            .isEqualTo(id);
}
~~~

This is a method of `OrderRepositoryJpaTests` from Section 10. Repository and `EntityManager` are real beans; the test executes a real query instead of returning a stubbed `Optional`.

## 20. @MockitoSpyBean on a Repository Is Rarely a Good Choice Either

`@MockitoBean OrderRepository` replaces the real repository with a mock, eliminating persistence. Yet `@MockitoSpyBean OrderRepository` is also generally **unnecessary** when persistence is the goal.

~~~java
@ApplicationModuleTest
class OrdersWithSpyRepository {
    @MockitoSpyBean OrderRepository repository;
}
~~~

A spy wraps a real bean; unstubbed methods usually run real JPA operations. That can cause side effects **during stubbing**:

~~~java
when(repository.findByClientReference(reference))
        .thenReturn(Optional.empty());
~~~

On a spy, a real query can execute when `when(spy.method())` is evaluated. `doReturn(...).when(spy).method(...)` avoids running the real method during setup on a plain spy, yet simultaneously **blocks the very query** you need to verify. Spring Data repositories are also backed by proxies/transaction advice, making spy stubbing complex.

**Recommendation:** in persistence tests, use the real repository **without spying**, querying rows and constraints directly. In orchestration unit tests, use `@Mock` within proper scope. Do not switch to a spy just to get `verify(repository.save)` inside a Spring context.

## 21. Events and Persistence Are Two Independent Kinds of Evidence

`OrderService.place` does two things: requests saving an order and publishes `OrderPlaced`. In unit tests, mocking repository/publisher confirms only **two calls**. In module tests, you need:

1. Query the real repository/JDBC to know data persisted per contract.
2. Use `PublishedEvents` to know the event was emitted through Spring infrastructure.
3. Test transaction commit/rollback separately when events bind to the source transaction.
4. Test `AFTER_COMMIT` listeners separately when receiving-module side effects are the goal.

**An event published inside a transaction before rollback** can still be observed by `PublishedEvents`. It does not prove the row committed. Conversely, a committed order row does not prove another listener ran or that the Event Publication Registry completed per-target publications.

### 21.1. AFTER_COMMIT Tests Need Positive/Negative Controls

When the contract requires "process orders only after commit," include:

- **Commit case:** call the Spring-managed service, order row commits; `AFTER_COMMIT` listener receives the event.
- **Rollback case:** publish event then throw; row does not commit; `AFTER_COMMIT` listener does not receive it.
- **Positive control:** prove the listener is registered and genuinely runs in the commit case; testing only negative rollback can pass when the listener is completely absent.

For async `@ApplicationModuleListener`, use `Scenario`/Awaitility and side-effect/registry assertions. `verify(mockRepository).save` covers zero percent of listener completion.

## 22. Mock Cross-Module Collaborators, Never Internal Repositories

In the `orders` module test, the public dependency:

~~~java
import com.example.shop.customers.api.CustomerEligibility;
~~~

is replaced with:

~~~java
@MockitoBean CustomerEligibility customers;
~~~

This fits because `@ApplicationModuleTest(STANDALONE)` does not load `customers`'s real implementation. In Spring Framework 6.2+, `@MockitoBean` defaults to **REPLACE_OR_CREATE**, allowing mock bean creation for absent collaborators. Do not use `enforceOverride = true` when the goal is creating a mock without a real bean.

When testing real integration between both modules, choose:

~~~java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersWithRealCustomersTests {

    @Autowired OrderService service;
    @Autowired OrderRepository orders;
    @Autowired CustomerFixture customerFixture;

    @Test
    void eligibleCustomerFromRealModuleCreatesOrder() {
        UUID customerId =
                customerFixture.createEligibleCustomer();
        UUID orderId = UUID.randomUUID();

        service.place(orderId, customerId,
                "real-" + UUID.randomUUID(),
                new BigDecimal("100.00"));

        assertThat(orders.existsById(orderId)).isTrue();
    }
}
~~~

`CustomerFixture` is a **hypothetical test fixture you must implement**, not a built-in Spring Modulith API. In this integration test, do not mock `CustomerEligibility`, because you need to verify real beans, wiring, and cross-module contracts. Keeping `OrderRepository` real continues protecting persistence.

### 22.1. Mocking Another Module's Repository Does Not Cure Invalid Dependencies

If `orders` directly injects `customers.internal.CustomerRepository` and a test declares `@MockitoBean CustomerRepository` so the context starts, the illegal dependency still exists. Fix the architecture with the `customers :: api` public/named interface, then run `ApplicationModules.verify()`.

## 23. ApplicationModules.verify() Protects a Different Class of Bugs

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` inspects the module dependency graph, unexposed APIs, dependency cycles, and `allowedDependencies` per Spring Modulith. It **does not run JPA SQL or verify transaction commits**.

Two regressions must be checked independently:

- **Valid architecture, broken persistence:** no illegal imports, yet a migration lacks a unique index.
- **Valid persistence, broken architecture:** the order persists, yet `orders` accesses `customers`'s internal repository.

Neither can persistence tests replace architecture tests, nor can architecture tests replace a real repository query.

## 24. Concurrency and Idempotency: Mock save Misses Races

Suppose clients send two nearly simultaneous commands:

~~~text
Request A: orderId=1, clientReference=R
Request B: orderId=2, clientReference=R
~~~

If `OrderRepository` is a mock, both `save` invocations can be recorded with no database constraint rejecting duplicates. Even an implementation doing `findByClientReference` then `save` still has a race:

~~~text
Transaction A: SELECT R -> absent
Transaction B: SELECT R -> absent
Transaction A: INSERT R -> commit
Transaction B: INSERT R -> unique violation
~~~

### 24.1. Multiple Layers Protecting Idempotency

A production use case should consider:

1. Using a stable `clientReference` or `idempotencyKey` per logical request.
2. Enforcing a unique constraint in the database, not just check-then-insert.
3. Defining behavior when the key exists: return the same result or report duplicate.
4. Translating flush/commit exceptions at the right transaction boundary.
5. Keeping event IDs/business keys stable on replay if events are emitted.
6. Having consumer-side idempotency markers for cross-module side effects.

**This lesson's `OrderService` does not implement full idempotent retries**; it only includes a persistence unique constraint to illustrate the core issue. Never conclude "retries are safe" from `save` being called once in a test.

### 24.2. Concurrency Test Scenario with a Real Database

A valuable integration test should:

- Start **two independent transactions** and two requests with the same `clientReference`.
- Synchronize starting points to create a controlled race.
- Wait for both transactions to finish or roll back.
- Query the database afterward: only **one** row has that `clientReference`.
- Verify the losing side's outcome matches the contract (exception/response/retry).

Manage executors, datasource pools, timeouts, and cleanup to avoid flakiness. Use a production-matching database when concurrency/isolation is under protection. Mockito `times(2)` counts invocations; it has no SQL locks or unique constraints.

## 25. In-Memory Fake Repositories Are Not JPA Tests

A simple fake:

~~~java
class InMemoryOrderStore {

    private final Map<UUID, OrderEntity> values =
            new ConcurrentHashMap<>();

    void save(OrderEntity entity) {
        values.put(entity.getId(), entity);
    }

    OrderEntity get(UUID id) {
        return values.get(id);
    }
}
~~~

is a great tool for fast domain/service testing behind an appropriate abstraction. Yet fakes have no JPA dirty checking, SQL transactions, migrations, schema constraints, locks, or database dialects.

| Dependency | Orchestration unit test | Module persistence test | Integration/contract test |
| --- | --- | --- | --- |
| `customers.api.CustomerEligibility` | Mock/stub. | `@MockitoBean` when testing `orders` alone. | Real implementation, real customer data. |
| `orders.internal.OrderRepository` | Can `@Mock`/fake per abstraction. | **Real Spring Data JPA repository.** | Real repository + production-matching database/migrations. |
| `ApplicationEventPublisher` | Can mock to verify publish requests. | **Real publisher + `PublishedEvents`.** | Real listeners/registry/transport per scope. |
| Email/payment HTTP gateway | Mock public I/O port. | Mock/fake I/O when not testing adapter. | Fake server/provider sandbox and protocol assertions. |
| Domain validation/pricing | Prefer real logic. | Real logic. | Real behavior and integration invariants. |

Stateful fakes help test business rules without a DB, yet **do not rename a fake to "repository integration test"** when JPA was never exercised.

## 26. CI Quality Gate Matrix

| Gate | Objective | Mechanism | Must NOT be inferred |
| --- | --- | --- | --- |
| **Unit orchestration** | Entity prepared properly; `save`/publish requested on right branches. | Mockito `@Mock`, captor/`verify`. | DB committed. |
| **JPA slice** | Mappings, queries, numeric scale, constraints. | `@DataJpaTest`, real repository, flush/clear. | Entire module/event flow works. |
| **Module happy path** | Order saved and event published. | `@ApplicationModuleTest`, real JPA, `PublishedEvents`. | Cross-module listeners completed. |
| **Module rejection** | Rejected customer causes no save/publish. | Mock public customers API, DB/event assertions. | Real provider obeys contract. |
| **Rollback** | Runtime failure prevents transaction commit. | Spring-managed service + real database. | Event was never published. |
| **AFTER_COMMIT** | Listener runs after commit, skipped after rollback. | Phased test with positive/negative controls. | External side effects are exactly-once. |
| **Migration/schema** | Columns/indexes/constraints match production. | Real Flyway/Liquibase, validate, and integration assertions. | All DB failure modes are covered. |
| **DB dialect/concurrency** | Locks, uniqueness, native queries, isolation. | Testcontainers or production-like DB. | Zero races outside test scenarios. |
| **Provider contract** | `customers` returns data-accurate decisions. | `customers` module tests. | `orders` automatically integrates cleanly. |
| **Wiring** | Real `orders` and `customers` work together. | `DIRECT_DEPENDENCIES`/integration tests. | Brokers/transports received events. |
| **Architecture** | No internal imports, cycles, right `allowedDependencies`. | `ApplicationModules.verify()`. | SQL/commits are right. |
| **Retry/idempotency** | No duplicate rows/effects on replay. | Unique constraints + concurrency/integration tests. | Absolute system-wide exactly-once. |

CI can separate a **PR fast gate** (fast unit, architecture, JPA/module tests) from a **persistence/integration gate** (migrations, Testcontainers, listeners, brokers, concurrency) to balance speed and coverage. Gates critical to contracts or production risks must run automatically on relevant changes rather than relying on green mocked-repository tests.

## 27. Anti-Patterns: Comparison Table

| Anti-pattern | Why is it wrong? | Replace with |
| --- | --- | --- |
| Mocking repository and naming test `storesOrder`. | Only tests invocation. | Honestly named unit test or real-repository module test. |
| `verify(save(any()))` as the sole assertion. | Fails to protect fields, SQL, and commit. | Captor in unit tests; DB read-back for persistence. |
| `thenReturn(entity)` then asserting that same entity. | Test proves only its own stubbed data. | Real save/flush/read query. |
| `findById` in the same transaction and claiming commit. | First-level cache can return uncommitted entities. | Clear, or read after transaction commit. |
| Treating `saveAndFlush` as commit. | Flushes can still roll back. | Verify across transaction boundaries. |
| `@DataJpaTest` auto-rolls back yet test says `persistsAfterCommit`. | Goal contradicts setup. | Slice tests for mapping, integration tests for commit. |
| H2 test passes so claiming PostgreSQL constraints work. | Different DB dialects/schemas. | Migrations + production-like DB. |
| Check-then-insert without unique constraints. | Two transactions both read absent. | DB unique key and concurrent tests. |
| Spying repository to confirm JPA. | Real queries can run during complex stubbing/AOP. | Unspied real repository, assert state. |
| Mocking publisher in tests expecting `PublishedEvents`. | Replaces the Spring event pipeline. | Real publisher. |
| Event observed so claiming order committed. | Event may emit before rollback. | Assert DB commit and listener phases. |
| Mocking `customers.internal` so context boots. | Hides cross-boundary dependency. | Public API + `ApplicationModules.verify()`. |
| Calling `Mockito.reset` to clean the DB. | Reset does not remove rows/caches/brokers. | Real fixture/transaction cleanup. |

## 28. Debugging When Tests Pass Yet Production Has No Row

Instead of adding more `verify` calls, check in order:

1. Was the repository replaced by `@Mock`, `@MockitoBean`, `@MockBean`, or test configuration?
2. Was the service invoked through a Spring proxy or via `new` where `@Transactional` is inactive?
3. Are the right datasource and transaction manager configured? Could multi-datasource/tenant schemas query the wrong DB?
4. Is there an auto-rolling-back outer `@Transactional` on the test or `@DataJpaTest` transaction?
5. Did `save` flush/commit? Did an exception occur at commit time?
6. Do entity mappings match real migrations (enums, converters, UUIDs, precision, indexes)?
7. Is the test reading inside the same persistence context or uncommitted transaction?
8. Does production have different isolation/locking/collation from H2?
9. Did the service catch or swallow a unique/foreign-key exception?
10. Do async listeners or the Registry have separate transactions/side effects altering observed state?
11. Was an internal repository from the wrong module used, writing data somewhere unexpected?

A small reproducer test with **real repository, real schema, explicit flush/commit, and post-commit read-back** usually reveals far more than assertions counting mock calls.

## 29. Exercise: Checkout and Payment Intent

A Spring Modulith app has:

- `checkout` module creates `CheckoutEntity` and publishes `CheckoutRequested`.
- `payments` module exposes public API `PaymentAuthorization`.
- `CheckoutRepository` extends `JpaRepository`.
- Column `idempotency_key` must be unique; amount is `NUMERIC(19,2)`.
- If payment is declined or the provider fails, checkout must not commit.
- After commit, a listener creates a payment intent.

The team currently has:

~~~java
@ApplicationModuleTest
class CheckoutTests {

    @MockitoBean CheckoutRepository repository;
    @MockitoBean PaymentAuthorization authorization;
    @Autowired CheckoutService service;

    @Test
    void persistenceWorks() {
        when(authorization.isApproved(any())).thenReturn(true);
        service.checkout(/* test data */);
        verify(repository).save(any(CheckoutEntity.class));
    }
}
~~~

This is a **scenario snippet**, missing full classes/fixtures and not intended to compile verbatim.

### Questions

1. What does this test actually prove? Where is the name `persistenceWorks` wrong?
2. To verify JPA mappings and unique constraints, what test should you write?
3. What evidence is still missing from `@DataJpaTest` + `saveAndFlush`?
4. To be sure a row exists after commit, how must transactions be structured?
5. When the service calls `save` and then throws an unchecked exception, how do a mock and a real DB disagree?
6. In `@ApplicationModuleTest(STANDALONE)`, should you mock `PaymentAuthorization` or `CheckoutRepository` when checkout's DB is the goal?
7. Does `PublishedEvents` observing `CheckoutRequested` before rollback prove the `AFTER_COMMIT` listener ran?
8. If H2 passes yet production PostgreSQL raises a duplicate-key violation, what should be added?
9. Does `@MockitoSpyBean CheckoutRepository` automatically provide stronger persistence evidence?
10. If `checkout` imports `payments.internal.PaymentRepository`, which gate catches it?
11. Two requests with the same idempotency key arrive concurrently; why is `findBy...` then `save` not enough?
12. Which evidence layers must the CI pipeline distinguish?

### Suggested Answers

1. It proves only that the service called **mock `repository.save`** with a `CheckoutEntity`. No JPA or database commit happened.
2. A JPA slice or integration test with a real repository/schema and flush/query/constraint assertions; migration tests if production schema matters.
3. Flush is not commit, and `@DataJpaTest` normally rolls back at the end of the test.
4. Call the Spring-managed transactional service outside any outer test rollback transaction; wait for commit, then read in a fresh transaction/connection.
5. Mockito still records the invocation; a real database rollback leaves no row persisted.
6. Mock the **cross-module public API** `PaymentAuthorization`, keeping `CheckoutRepository` real.
7. No. Test transactions and post-commit listeners with a positive control.
8. A PostgreSQL/Testcontainers integration test running real migrations and verifying uniqueness/transaction behavior.
9. No. Spies can trigger side effects during stubbing and still do not replace state assertions.
10. `ApplicationModules.of(...).verify()` protects named interfaces/`allowedDependencies`.
11. Both transactions can simultaneously see the key as absent; a DB unique constraint and duplicate/idempotency handling are required by contract.
12. Unit, architecture, JPA, module persistence/rollback, production-like DB/migrations, event listener/registry, and wire integration.

## 30. Checklist Before Mocking a Repository

- [ ] Clearly identified whether the goal is **method invocation** or **database state**.
- [ ] Tests mocking repositories are named honestly as unit/orchestration tests.
- [ ] Understood `ArgumentCaptor` proves only that an entity with expected fields was passed to the mock.
- [ ] Never use `@MockitoBean` to replace a repository when JPA mappings/commits need verification.
- [ ] `@ApplicationModuleTest` keeps services, repositories, transaction manager, and publishers real when databases/events are in scope.
- [ ] Mock cross-module public APIs; never mock another module's internal repository to patch wiring.
- [ ] Verify tables/columns, enums, precision, null/unique/foreign-key constraints against a real DB.
- [ ] Distinguish `save`, `flush`, `clear`, `commit`, and `read-back`.
- [ ] Understand `@DataJpaTest` rolls back by default and do not treat it as proof of a durable commit.
- [ ] Understand `@Transactional` on a test can enclose the service transaction.
- [ ] When commit is required, call the service via a Spring proxy and read after transaction completion.
- [ ] Have real migration/schema tests if production does not generate DDL from annotations.
- [ ] For native queries/locking, test on a production-representative DB.
- [ ] Enforce DB unique constraints to stop races rather than relying solely on service-level existence checks.
- [ ] Happy paths, rejections, and rollbacks have explicit database assertions.
- [ ] `PublishedEvents` proves event emission only, not commits or listener completion.
- [ ] `AFTER_COMMIT` tests include both commit positive controls and rollback negative controls.
- [ ] Event Registry and consumer idempotency have integration tests when reliability is required.
- [ ] Do not spy on repositories just to verify calls in persistence tests.
- [ ] Never use Mockito resets as DB/cache/broker cleanup.
- [ ] Contexts/datasources/test fixtures never leave tests dependent on prior test state.
- [ ] `ApplicationModules.verify()` acts as an independent architecture gate.
- [ ] CI combines unit, JPA, module, migration, and integration tests proportional to risk.

**Conclusion:** `verify(mockRepository).save(entity)` is valuable when checking **a unit's method call**, yet proves neither that JPA persisted, SQL is valid, constraints are enforced, the transaction committed, nor that data can be read back. In Spring Modulith, keep the tested module's repositories **running for real** inside `@ApplicationModuleTest`; verify mappings/queries/constraints with `@DataJpaTest`; and prove commit/rollback with explicit transactions and production-representative databases where needed. Mock only cross-module APIs, use `PublishedEvents` for event publication, and keep `ApplicationModules.verify()` as an independent quality gate. Every test should deliver the **exact evidence** its business objective demands.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, module dependency mocks, and `PublishedEvents`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): public module APIs, named interfaces, and dependency verification.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, publication registry, and recovery.
- [Spring Data JPA — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html): entity state, `persist`, `merge`, and repository save.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): JPA slice tests and Spring Test contexts.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction proxies, propagation, and rollback.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): test bean overrides.
- [Testcontainers — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): real databases in integration tests.
- [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): `verify`, `ArgumentCaptor`, `times`, and mock semantics.

> Compatibility note: examples assume Java 17+, Spring Framework 6.2+, Spring Modulith, Spring Data JPA, JUnit 5, and appropriately configured datasources. Adjust migrations, database drivers, Testcontainers, and transaction settings to your actual versions. Per the STEP_4 workflow, this lesson was newly authored and has not yet undergone Gradle execution or specialist Content QA.
