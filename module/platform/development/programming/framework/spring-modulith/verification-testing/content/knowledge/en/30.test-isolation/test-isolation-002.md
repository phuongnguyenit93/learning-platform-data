# Isolating Databases and Transactions in Spring Modulith Testing

## 1. Why Does Database Isolation Determine Module Test Reliability?

In a Spring Modulith application, a test can start the right module using `@ApplicationModuleTest` and still produce wrong results because **databases and transactions are not properly isolated**. For instance, test A writes a `PAID` order via an asynchronous listener; test B reuses the same order ID and checks for the `PAID` status. Test B can pass even if B's own listener is disabled, because A's data is still sitting in the database.

Conversely, a test can time out even when listener logic is correct: the fixture only called `saveAndFlush(...)` inside an uncommitted transaction so a listener on another thread cannot see the record, or `@TransactionalEventListener(AFTER_COMMIT)` is not triggered because the test's event-publishing transaction was rolled back.

**Database and transaction isolation** means designing each scenario so that it:

1. Starts from **a data state created by itself**, deterministic and free from interference by other scenarios.
2. Uses **clear commit/rollback boundaries** so reading threads/transactions see data when needed.
3. Prevents its data, locks, or background tasks from breaking other scenarios.
4. Finishes with **controlled cleanup or isolation**, even when errors or timeouts occur.
5. Still observes outcomes through **valid module APIs**, instead of accessing internal repositories of other modules.

This topic belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit aims at verifying architectural boundaries with `ApplicationModules` and cross-module dependency rules; practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies as well as regressions.

After this lesson, you will be able to explain the difference between a test-managed transaction and an application transaction; choose among rollback, commit, cleanup, or isolated databases; build fixtures for after-commit event listeners; detect stale reads and race conditions; and design a module test suite that runs reliably standalone, in the full suite, or in CI.

## 2. Four Scopes Commonly Confused with Each Other

| Scope | What does it control? | What it does **not** automatically guarantee |
| --- | --- | --- |
| `@ApplicationModuleTest` | Which modules/beans are bootstrapped in the Spring context. | A clean database, or a fresh transaction per listener. |
| Spring TestContext cache | Whether an `ApplicationContext` is reused. | Deleting committed rows, clearing messages, or resetting a broker. |
| `@Transactional` on a test | Test-managed transaction and Spring Test rollback/commit behavior. | Rolling back other transactions committed by async listeners or `REQUIRES_NEW`. |
| Testcontainers or a dedicated database | Provides DB/test environment infrastructure with an appropriate scope. | Resetting data per method if the container is reused. |

A fresh context can still connect to **the same PostgreSQL test database**. A rolled-back test method can still leave **committed side effects** in another transaction. Similarly, a fresh Postgres container per class reduces cross-contamination *between classes* but does not automatically clean state *between methods* in that class.

```mermaid
flowchart TD
    A["A module test"] --> B["Spring ApplicationContext"]
    A --> C["Test-managed transaction"]
    A --> D["Database / broker / cache"]
    B --> E["Bean and listener scope"]
    C --> F["Rollback or commit of the test thread"]
    D --> G["Physical data and side effects"]
    E --> H["Test isolation"]
    F --> H
    G --> H
```

**Principle:** choose an isolation technique based on the **actual source of state causing interference**, not just the annotations visible on the test class.

## 3. A Cross-Module Scenario to Follow

Suppose there are two modules:

- `payments` publishes the public event `PaymentCaptured(orderId, transactionId, amount)` after recording a payment.
- `orders` has a listener that handles that event and transitions the order from `AWAITING_PAYMENT` to `PAID`.

The `orders` module owns its repository, aggregate, and order status; contract tests for the module read outcomes via `OrderQueries`.

```mermaid
sequenceDiagram
    participant Test as @ApplicationModuleTest
    participant Fixture as Order fixture
    participant DB as Database
    participant Event as Scenario / Event
    participant Listener as Orders listener
    participant Query as OrderQueries

    Test->>Fixture: Create new order ID, AWAITING_PAYMENT
    Fixture->>DB: INSERT and COMMIT fixture
    Test->>Query: Check baseline
    Query->>DB: SELECT by orderId
    DB-->>Test: AWAITING_PAYMENT
    Test->>Event: publish PaymentCaptured
    Event-->>Listener: Dispatch after appropriate tx phase
    Listener->>DB: UPDATE order = PAID
    Listener->>DB: COMMIT writer
    Test->>Query: Poll new status
    Query->>DB: SELECT by orderId
    DB-->>Test: PAID
```

This sequence is *one desired execution path*; it does not guarantee that every listener runs after commit or asynchronously. Depending on annotations and configuration, a listener may run synchronously in the current transaction, on another thread, or only in a specific transaction phase.

## 4. How Do Test-Managed Transactions Differ from Application Transactions?

When Spring TestContext sees `@Transactional` on a test method, it typically starts a **test-managed transaction** before the test and **rolls it back** by default when the test ends, unless intentionally configured to commit. Application operations with matching propagation running on the same thread can participate in that transaction.

However, a standard Spring transaction is bound to an execution thread/context. A listener running on another executor or a service using `Propagation.REQUIRES_NEW` can participate in a **different transaction** from the test's transaction.

| Transaction Type | Who starts it? | When does it end? | Covered by test rollback? |
| --- | --- | --- | --- |
| **T-test** | Spring Test via `@Transactional` on the test. | At the end of the test or via explicit test transaction control. | Yes, for changes remaining in T-test. |
| **T-fixture** | Service/`TransactionTemplate` creating data. | When the method/proxy/template completes. | Only if it actually joins T-test; no if committed independently. |
| **T-publisher** | Use case publishing the event. | Follows the use case's transaction or the one it joins. | Depends on its relationship to T-test. |
| **T-listener** | Handler/application service of the listener. | When the handler's write transaction commits/rolls back. | No if it is an independent committed transaction. |
| **T-reader** | API reading state. | Follows the configured read transaction. | Not necessarily; it may see a different snapshot than the writer. |

### 4.1. Synchronous Test Pattern Where Rollback Works Well

For synchronous repository verification within the **same transaction**, rollback is usually a sensible choice:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Transactional
class OrderRepositoryMappingTests {

    @Test
    void storesOrderAggregate() {
        Order order = Order.awaitingPayment("ORDER-LOCAL-1");
        repository.save(order);

        assertThat(repository.findById(order.getId())).isPresent();
        // Changes in T-test typically roll back after the test.
    }
}
```

`Order`, `repository`, and the identifier style are hypothetical application examples; the code must live in a test belonging to the module that owns the repository. With JPA infrastructure, this test primarily verifies behavior within the current transaction; to verify **real commits and independent readers**, integration tests with separate transaction boundaries are needed.

### 4.2. Pattern to Avoid: Wrapping the Whole Method in One Long Transaction

A test like the one below can fail when the listener requires `AFTER_COMMIT`:

```java
@ApplicationModuleTest
@Transactional
class AfterCommitMistakeTests {

    @Test
    void mayNeverTriggerAfterCommitListener(Scenario scenario) {
        Order order = repository.save(Order.awaitingPayment("ORDER-X"));
        scenario.publish(new PaymentCaptured(order.getId(), "TX-X"))
                .andWaitForStateChange(
                        () -> queries.statusOf(order.getId()),
                        status -> status.filter(s -> s == OrderStatus.PAID)
                                        .isPresent());
    }
}
```

This snippet is an **illustrative anti-pattern**, without asserting exactly how every version of `Scenario.publish(...)` shares T-test. The question to verify is whether the transaction publishing the event **actually commits** so that the `AFTER_COMMIT` listener runs. If the event is published into a test transaction that rolls back at the end of the method, the handler may never get a chance to execute. Nor can you assume an async listener can read an uncommitted order.

### 4.3. `@Commit` and `@Rollback(false)` Are Not "Free" Solutions

Spring Test allows configuring a test-managed transaction to **commit** instead of rolling back, e.g., using `@Commit` or `@Rollback(false)`. This is occasionally needed for a special transaction scenario, but it creates real data in a shared database.

**Consequence:** if a test commits to trigger `AFTER_COMMIT`, you must have a strategy to clean up data and publications afterward. Do not put `@Commit` broadly on every test just to make listeners run, because it can make the suite order-dependent and cause constraint conflicts.

## 5. Distinguishing `save`, `flush`, and `commit`

These three operations are not synonymous:

- `save(...)` in JPA/Spring Data may put an entity into the managed state or schedule writes according to the persistence mechanism.
- `flush()` forces pending managed changes to be synchronized to the database within the current transaction.
- `commit` ends the transaction successfully, making changes visible according to the database's isolation semantics.

```java
repository.save(order);
repository.flush(); // SQL may execute, while the transaction remains open.
// Do not infer that another thread can already see the new record.
```

Under common isolation levels such as `READ_COMMITTED`, other transactions generally do not see uncommitted changes. Therefore, a fixture that called `saveAndFlush(...)` without committing can cause the listener's query to miss the order, leading to timeouts or exceptions.

**Do not use sleep to "wait for flush to become commit."** Only when the transaction boundary finishes properly is the write work actually committed.

## 6. Each Scenario's Fixture Should Commit Explicitly

A suitable fixture for an event-driven test should **create a dedicated order** and finish its transaction before the stimulus is published. Example test fixture API:

```java
import java.math.BigDecimal;
import java.util.UUID;

// Project-defined interface, not part of Spring Modulith.
public interface OrderFixture {
    UUID createAwaitingPaymentAndCommit(
            BigDecimal expectedAmount, String currency);
}
```

It can be implemented with `TransactionTemplate`, placed in the test-support code of **the module that owns the data**:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

final class JpaOrderFixture implements OrderFixture {

    private final OrderRepository orders;
    private final TransactionTemplate transactionTemplate;

    JpaOrderFixture(
            OrderRepository orders,
            PlatformTransactionManager transactionManager) {
        this.orders = orders;
        this.transactionTemplate =
                new TransactionTemplate(transactionManager);
        this.transactionTemplate.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    @Override
    public UUID createAwaitingPaymentAndCommit(
            BigDecimal expectedAmount, String currency) {

        return transactionTemplate.execute(status -> {
            UUID id = UUID.randomUUID();
            OrderEntity order = OrderEntity.awaitingPayment(
                    id, expectedAmount, currency);
            orders.save(order);
            return id;
        });
    }
}
```

The classes `OrderRepository`, `OrderEntity`, and factory `awaitingPayment(...)` are **illustrative application definitions**, not runnable code without a proper domain model and test configuration. Place the fixture in the `orders` module or valid test support; **do not** let tests in another module import `orders.internal.OrderRepository` directly.

`PROPAGATION_REQUIRES_NEW` creates an independent transaction, suspending any outer transaction if present and supported by the transaction manager. After the callback succeeds, the new transaction commits before the template returns. If the callback throws an exception, the new transaction rolls back. This solves the need for **committed fixture data**, at the cost that the data **will not be automatically undone** by an outer test method's rollback.

### 6.1. When Is `REQUIRES_NEW` Not Needed?

If the test method does not hold a transaction and calls a fixture bean annotated with `@Transactional` through a Spring proxy, the default `REQUIRED` propagation typically starts a transaction and commits when the method finishes. That can be a simpler and cheaper option.

Only use `REQUIRES_NEW` when there is a well-understood need for an independent transaction: it may hold an extra connection while suspending an outer transaction, increasing the risk of connection pool exhaustion under concurrent load. If multiple transaction managers exist, select the right manager for the database being seeded.

### 6.2. Registering a Fixture in `@ApplicationModuleTest`

A test fixture class in `src/test/java` is not always component-scanned. You can define an explicit configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@TestConfiguration(proxyBeanMethods = false)
class OrdersFixtureConfiguration {

    @Bean
    OrderFixture orderFixture(
            OrderRepository orders,
            PlatformTransactionManager transactions) {
        return new JpaOrderFixture(orders, transactions);
    }
}
```

The configuration class must have **valid access** to the `orders` module's own repository. Import it into the test via `@Import(OrdersFixtureConfiguration.class)` when needed. Do not expose a test-only fixture in the production public API just to simplify injection.

## 7. Writing a `Scenario` Test with Explicit Baseline and Commit

Assume the `payments` module publishes a public event while a listener in `orders` updates the order. The following types belong to the **example domain** provided by the project, placed in separate Java files:

```java
// com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID orderId, String transactionId,
        BigDecimal amount, String currency) {}
```

```java
// com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        OrderStatus status,
        BigDecimal capturedAmount,
        String transactionId,
        String currency) {

    public boolean capturedSuccessfully() {
        return status == OrderStatus.PAID
                && capturedAmount != null
                && capturedAmount.signum() > 0
                && transactionId != null && !transactionId.isBlank()
                && currency != null && !currency.isBlank();
    }
}
```

```java
// com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

Test in the `orders` module:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
@Import(OrdersFixtureConfiguration.class)
class OrdersDatabaseIsolationTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries orderQueries;

    @Test
    void paymentEventChangesOnlyItsOwnCommittedOrder(
            Scenario scenario) {

        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.createAwaitingPaymentAndCommit(
                amount, "VND");

        // Verify the baseline in a query independent of the seed step.
        assertThat(orderQueries.paymentOf(orderId))
                .get()
                .extracting(OrderPaymentView::status)
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);

        // Do not wrap the entire test in a long-lived rolled-back transaction.
        scenario.publish(new PaymentCaptured(
                        orderId, "TX-802", amount, "VND"))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> orderQueries.paymentOf(orderId),
                        view -> view.filter(
                                OrderPaymentView::capturedSuccessfully)
                                .isPresent())
                .andVerify(view -> {
                    OrderPaymentView paid = view.orElseThrow();

                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(paid.transactionId()).isEqualTo("TX-802");
                    assertThat(paid.capturedAmount())
                            .isEqualByComparingTo(amount);
                    assertThat(paid.currency()).isEqualTo("VND");
                });
    }
}
```

This test is only an *illustrative skeleton*: you must provide the listener, transaction service, query adapter, and database in the test context. Event types, DTOs, and fixtures must be imported from your project's packages; `Duration.ofSeconds(8)` is neither a fixed default nor a universal recommendation.

Key points to note:

1. **Each scenario generates a fresh `orderId`.** Do not share a single ID across the test class.
2. **The fixture commits before the event is triggered.** The listener thread can query an order that actually exists.
3. **The test checks the baseline.** If the state is already `PAID` before the event, that is a setup defect, not a passing scenario.
4. **`Scenario` waits for state via a read API.** A fresh query is executed on each supplier invocation.
5. **The predicate verifies business meaning.** `Optional.of(AWAITING_PAYMENT)` is not sufficient.
6. **Assertions verify correlation.** Exact matching of the scenario's order ID, transaction ID, amount, and currency.
7. **Side effects must be cleaned/isolated after the listener completes**, rather than blindly relying on test rollback.

### 7.1. Why Shouldn't Tests Call Another Module's Repository Directly?

A consumer test should not import `orders.internal.OrderRepository` merely to observe state. A public query API defines what valid consumers are allowed to read, without coupling the test to the owning module's JPA entities, schema, and implementation details.

Inside the `orders` module itself, testing internal repositories/mappings is valid when the goal is persistence verification; however, a cross-module contract test should inspect state through the allowed API surface. This is also why DB isolation and Modulith architecture must be verified **in parallel**.

## 8. After-Commit Listeners and Dedicated Write Transactions

When a listener is designed to run after commit:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class PaymentCapturedListener {

    private final OrderPaymentService orders;

    PaymentCapturedListener(OrderPaymentService orders) {
        this.orders = orders;
    }

    @Async
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(PaymentCaptured event) {
        orders.markPaid(event);
    }
}
```

Under Spring semantics, the listener runs only after the commit phase of the transaction that published the event, if an eligible transaction exists; without a transaction, the listener is not invoked by default (unless `fallbackExecution` is intentionally enabled). `@Async` requires async support to be enabled and the handler to be invoked through Spring.

A service managing the write transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPaymentService {

    private final OrderRepository orders;

    OrderPaymentService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void markPaid(PaymentCaptured event) {
        OrderEntity order = orders.findById(event.orderId())
                .orElseThrow();

        order.markPaid(
                event.transactionId(),
                event.amount(),
                event.currency());
        // Managed JPA entity is flushed/committed when the transaction ends.
    }
}
```

This example assumes the repository, entity, and domain methods are implemented by the application. `REQUIRES_NEW` expresses the intent of **an independent write transaction**. For an async listener with no active transaction, `REQUIRED` propagation can also start a new transaction; `REQUIRES_NEW` specifically clarifies the responsibility of an after-commit handler executing on the same thread while transaction resources may still be bound to that thread.

Call the service through a Spring-proxied bean so the transaction interceptor applies. A `@Transactional` method called via self-invocation inside the same object generally does not receive proxy-mode transaction management as intended.

### 8.1. What Happens If the Listener Rolls Back?

Suppose `order.markPaid(...)` throws an exception or hits a DB constraint failure. Transaction T-listener rolls back; the event may have been published or its publication recorded, yet the `PAID` state **is not committed**. When the scenario waits for `PAID`, it may time out. That is why logs and observability must distinguish **event published**, **handler invoked**, **writer committed**, and **reader saw state**.

If the project enables the Spring Modulith Event Publication Registry, incomplete publication statuses can help investigate reprocessing under the configured mechanism; the registry does not automatically roll back another module's transactions or guarantee exactly-once business side effects.

## 9. Isolated Data Yet Still "Invisible": Transaction Visibility

Test isolation is not just about cleaning up old data. A test must also observe **newly committed data**. Common causes of visibility issues:

| Symptom | Possible Cause | What to Verify |
| --- | --- | --- |
| Listener does not see newly created order. | Fixture not committed; separate read transaction cannot see the row. | Has T-fixture finished? |
| Primary DB already shows `PAID`, yet supplier still sees old state. | JPA first-level cache, snapshot isolation, query cache. | Does the reader start a fresh read? |
| Read model API still shows `AWAITING_PAYMENT`. | Projection/replica updates asynchronously. | What is the API's consistency contract? |
| Test queries the wrong order. | Shared ID or mismatched correlation ID. | Do the event and query share the same `orderId`? |
| State is already `PAID` before the event. | Previous fixture/test polluted the data. | Was the baseline asserted? |
| Async thread finished writing yet test still times out. | Wrong predicate, stale object, transaction snapshot. | What value is the supplier actually returning? |

### 9.1. JPA First-Level Cache Can Make the Supplier Stale

Anti-pattern:

```java
OrderEntity cached = repository.findById(orderId)
        .orElseThrow();

scenario.publish(event)
        .andWaitForStateChange(
                cached::isPaid,
                paid -> paid);
```

Even after the listener commits in another transaction, `cached` is the same Java object. No matter how many times the supplier is invoked, it will not automatically refresh.

A better approach is a **query service** returning a fresh DTO/snapshot for that ID:

```java
scenario.publish(event)
        .andWaitForStateChange(
                () -> orderQueries.paymentOf(orderId),
                view -> view.filter(
                        OrderPaymentView::capturedSuccessfully)
                        .isPresent());
```

However, a fresh query API **does not automatically guarantee** a fresh transaction or immunity from all caches. If the query adapter runs inside the same long-lived persistence context or reads from a lagging replica, it can still receive stale state.

### 9.2. Isolation Levels and MVCC

In many MVCC-capable databases, transactions can see different snapshots. The following summary reflects a **common model** that should be verified against your specific DB:

| Read Pattern | Can It See the Listener's New Commit? | Notes |
| --- | --- | --- |
| Fresh transaction on primary with `READ_COMMITTED`. | Usually yes, after the writer commits. | Suitable for many state polling tests. |
| Multiple queries inside one `READ_COMMITTED` transaction. | DB-dependent, though each statement typically sees commits made before that statement. | Old JPA managed entities may still be stale. |
| `REPEATABLE_READ` transaction holding a long-lived snapshot. | May not see new commits. | Polling on the same snapshot may be futile. |
| Reading an async read replica. | May see it after the primary. | Timeout budget must reflect replication lag. |
| Application uses caches/projections. | Depends on invalidation and update pipeline. | Consumer contract tests must observe the right API. |

Another anti-pattern is starting a read transaction that spans the entire `Scenario` polling loop. To read the writer's fresh commits, scope the read transaction appropriately (e.g., a reader service returning a projection per short call) instead of holding a single snapshot from baseline.

### 9.3. Reading in a New Transaction Only When Warranted

An adapter can request an independent read transaction:

```java
@Transactional(
        readOnly = true,
        propagation = Propagation.REQUIRES_NEW)
public Optional<OrderPaymentView> paymentOf(UUID orderId) {
    return orderRepository.findById(orderId)
            .map(this::toView);
}
```

This is an **example method** inside a query adapter bean, omitting the class declaration, imports, and mapping. `REQUIRES_NEW` incurs transaction/connection overhead and is not needed by default for every query; this choice fits when you must escape an old transaction/snapshot. The method must be called through a Spring proxy. With multiple datasources or caches, you still need to verify actual consistency.

## 10. Rollback, Commit, and Cleanup: Choosing a Strategy by Test Type

No single technique fits every situation.

| Test Type | Typically Sensible Data Strategy | Watch Out For |
| --- | --- | --- |
| Pure Java domain unit test | Instantiate fresh objects in each method. | No DB or Spring transaction needed. |
| Synchronous repository/JPA test | Test-transaction rollback when all writes stay in the same transaction. | May not test real commits or cross-transaction visibility. |
| Module test with `AFTER_COMMIT` listener | Explicitly committed fixture, handler writes in real transaction, ID-based cleanup. | T-test rollback does not cover T-listener. |
| Module test with `@Async` | Dedicated data, completion checkpoint, cleanup after processing. | Do not clean up while workers are still running. |
| Integration test with outbox/registry | Intentionally isolate DB and publication records. | Retries may reprocess old events after the test. |
| Integration test with real broker/DB | Appropriately scoped container, schema, or namespace; reset as needed. | Testcontainers does not automatically reset all data per method. |

### 10.1. Rollback Covers Only What Lives in the Managed Transaction

Suppose a test method has T-test, while a listener uses an independent T-listener and commits. When T-test rolls back at the end of the method, the data written by T-listener **remains**. This causes test-to-test leaks if fixtures/queries reuse IDs.

Similarly, a `TransactionTemplate` with `REQUIRES_NEW` used for seeding creates committed rows; naming it `createAndCommit()` should come with a data cleanup policy. Therefore, transaction isolation and data cleanup are parallel responsibilities.

### 10.2. Cleanup After Asynchronous Work Completes

A test may pass upon observing `PAID` while the listener still has further side effects: writing a receipt, publishing downstream events, or updating a projection. Deleting the order immediately in `@AfterEach` can break work still in progress.

A sensible workflow:

1. Tag all records and events with unique `orderId`/`transactionId` values.
2. Wait for a **sufficiently strong completion signal** for tasks within the cleanup scope.
3. Delete data respecting foreign-key order in a dedicated cleanup transaction, or tear down the isolated test environment.
4. Reset fakes/caches and handle publications/queues using mechanisms supported by the test infrastructure.
5. If a scenario times out while tasks are still running, **do not assume** calling `deleteById` immediately is safe; you may isolate the environment and leave it for investigation.

A standard rollback test does not replace these steps in an event-driven system.

## 11. `@Sql` and Data Resetting: Convenient but Limited

Spring Test supports running SQL scripts before/after tests via `@Sql`. This is useful when creating baseline data or cleaning up complex state.

```java
import org.springframework.test.context.jdbc.Sql;

@Sql(
        scripts = "/sql/order-baseline.sql",
        executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
@ApplicationModuleTest
class OrderSqlFixtureTests {
    // Script is stored in the real project's test resources.
}
```

This snippet is an **API example**; no script is created in this lesson. You must place a real SQL file on the classpath, target the appropriate database/schema, and know which transaction the script runs in.

Depending on `@SqlConfig`, the script may join an existing transaction or run under a specified transaction mode. If the goal is **committed** fixture data, verify the actual execution/transaction mode rather than assuming `@Sql` always commits. Where a separate transaction is required, `SqlConfig.TransactionMode.ISOLATED` can be configured when appropriate and a transaction manager is available.

**Avoid overusing `TRUNCATE` before/after every test** when multiple scenarios share a database or run in parallel: one test can wipe data while another test is processing. Clean up by unique ID/namespace or isolate schemas/DBs/containers by scope instead of arbitrary global resets.

### 11.1. SQL Cleanup Must Respect Boundaries

If an application has orders, receipts, and the publication registry, cleaning only the order table can leave foreign-key violations or pending events. Test cleanup must respect the data model and event lifecycle. Do not wipe the registry table in a shared environment while other workers are tracking publications.

## 12. Testcontainers: Real Infrastructure Does Not Mean Independent Tests

Testcontainers helps spin up databases such as PostgreSQL for integration tests, allowing verification of constraints, locks, isolation, and transaction behavior close to production.

An illustrative configuration with JUnit 5 and Spring Boot supporting `@ServiceConnection`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class OrdersPostgresIntegrationTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void verifiesDatabaseIntegration() {
        // Real fixtures and assertions must be written per domain.
    }
}
```

This is a **pattern for projects with compatible Spring Boot and Testcontainers dependencies/versions**, not a mandatory requirement of Spring Modulith. `@ServiceConnection` requires Spring Boot Testcontainers support; if your project version lacks it, you can configure the DataSource via `@DynamicPropertySource` as appropriate.

A static container lives for the test class lifecycle and **can share data across methods in that class**. Dedicated fixtures/cleanup are still required. If the Spring TestContext cache retains a context/DataSource pointing to a container stopped between two classes, connection errors can occur. Therefore, align container scope with context scope instead of creating containers arbitrarily and expecting the cache to keep up.

### 12.1. Isolation Levels Using Containers/Schemas

| Strategy | Pros | Cons |
| --- | --- | --- |
| Single DB/container for the whole suite, unique IDs | Fast startup, resource reuse. | Requires cleanup and avoiding shared global state. |
| Dedicated schema per test group | Separates tables/constraints across groups, allows parallel runs. | Requires careful schema/search-path/migration setup. |
| Dedicated DB/container per class | Better isolation between classes. | More startups, higher CI cost. |
| Dedicated DB/container per method | Strong isolation level. | Slow, not a good default. |
| Managed DB snapshot/restore | Identical baseline, reproducible tests. | Requires compatible tooling and coordination with background tasks. |

There is no one-size-fits-all answer. Choose based on test count, side-effect complexity, parallelism requirements, startup overhead, and CI budget.

## 13. Database Constraints, Locks, and Parallel Execution

Test isolation is not only for preventing false positives; it also avoids spurious lock/constraint failures when CI runs concurrently.

Common sources of cross-contamination:

- Two tests use the same `transactionId` and hit a unique constraint.
- Two tests create distinct order IDs but operate on the same **SKU with limited inventory**.
- One test runs `TRUNCATE` while another test is querying.
- One test holds an open transaction and locks a row, causing another test's listener to time out.
- Two tests rely on the same sequence/state counter in assertions.
- A listener retries test A's event after test B has started.

Corresponding solutions:

1. Generate unique `orderId`, `transactionId`, and test namespaces.
2. Isolate *shared business resources*, not just primary keys.
3. Do not reset the entire database between tests running in parallel.
4. Keep transactions short; avoid waiting for async events **while holding locks**.
5. Track and release tasks/locks properly.
6. If a resource must be shared, run sequentially or provision an isolated environment.

```java
UUID orderId = UUID.randomUUID();
String transactionId = "TX-" + orderId;
String sku = "SKU-TEST-" + orderId;
```

UUIDs help avoid ID collisions but **do not replace unique constraints, optimistic locking, or transaction design** in the application. If application business logic requires contending for the same resource to test concurrency, write a dedicated test with explicit synchronization to test the race intentionally.

### 13.1. Connection Pools and `REQUIRES_NEW`

If a test holds T-test open and calls a `REQUIRES_NEW` service repeatedly, Spring needs an independent transaction and may have to borrow another connection while the outer connection remains held. Under parallel execution and a small connection pool, tests can stall/time out.

This is not a reason to avoid `REQUIRES_NEW` everywhere, but a reason **not to hold unnecessary outer transactions** in async tests and to size the connection pool according to actual concurrent load.

## 14. Reprocessed Events Are Also State That Needs Isolation

Spring Modulith includes the Event Publication Registry to track incomplete publications and support configured replay/resubmission mechanisms. If an earlier test leaves an incomplete publication behind, a replay pass can write data to the database after a later test has started.

A scenario should know:

- Are there leftover publications from another run/test?
- Does the event carry an appropriate `eventId` or business key?
- Is the listener idempotent so it does not produce duplicate side effects?
- Are replay/cleanup mechanisms running inside an isolated environment?
- When a test asserts "no second side effect," does it know **the replay attempt has completed**?

For idempotency tests, **within the same scenario** you can intentionally republish the same event. However, **across two independent scenarios**, use distinct aggregate/transaction keys. Persisted publication data in the database also needs proper cleanup or an isolated environment; starting a fresh context does not automatically empty persisted registry tables.

## 15. Defining a "Database Isolation Contract" for Each Test

Before writing a test, answer six questions:

1. **Where is the baseline?** Which rows does the test create, and what exists in caches/queues before the stimulus?
2. **Who owns the data?** Which module is allowed to write/read it, and is there a public API for consumers?
3. **Who commits?** Which transactions do the fixture, producer, listener, and reader use?
4. **Who observes?** Which query is used, and are transaction isolation and caches/replicas appropriate?
5. **Who cleans up?** After listeners/async/retries complete, at what scope does cleanup happen?
6. **Who reports on failure?** Which logs show the baseline, event ID, commit, and final state?

Example scenario specification:

| Condition | Concrete Design |
| --- | --- |
| Starting data | One new order in `AWAITING_PAYMENT`, amount = 125000 VND. |
| Identifiers | Fresh `orderId` per test; `TX-<orderId>` dedicated to the scenario. |
| Fixture transaction | Written and committed before stimulus. |
| Stimulus | `PaymentCaptured` with matching ID/amount. |
| Listener transaction | Writes `PAID` in a separate transaction, commits. |
| Reader | `OrderQueries.paymentOf(orderId)` from a valid snapshot. |
| Predicate | `PAID` and complete capture data. |
| Assertion | Matches order/transaction/amount/currency. |
| Cleanup | After related work completes, delete by ID or discard isolated environment. |
| CI | Test runs standalone, in full suite, and in parallel per policy. |

Documenting the isolation contract makes it easy to analyze why a test PASSES locally yet FAILS in CI, rather than randomly bumping timeouts or adding `@DirtiesContext`.

## 16. Verifying Architecture and Data Ownership

Good transaction isolation does not legitimize having `payments` access `orders.internal.OrderRepository`. In the spirit of Spring Modulith, a module only uses APIs exposed by other modules under allowed dependencies.

You can expose the event contract under a named interface:

```java
// com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

The `orders` module is allowed to depend on that contract:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

Depending on the system, modules may add other dependencies by design. Do not widen `allowedDependencies` just because a fixture or test failed to initialize.

Separate structural verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureVerificationTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an example application class. `verify()` catches dependencies violating module boundaries, whereas DB/transaction tests catch rollback, visibility, and side-effect bugs. **One group does not replace the other.**

## 17. Diagnosing Flaky Tests: Eliminating One Layer at a Time

| Symptom | Hypothesis | How to Check |
| --- | --- | --- |
| Test passes alone, fails in suite. | Shared data, leftover events, insufficient cleanup. | Compare IDs, baseline, registry, queues. |
| Test passes before the event is processed. | Target state left over from prior test or overly permissive predicate. | Assert baseline and correlation ID. |
| Listener reports "order not found." | Uncommitted fixture, wrong ID, or different DB/schema. | Check T-fixture commit, datasource, and ID. |
| `@TransactionalEventListener` does not run. | T-publisher did not commit/roll back, or context lacks listener. | Inspect transaction phase and bootstrap mode. |
| Primary DB shows `PAID`, API still sees old state. | JPA managed entity, snapshot, cache/replica. | Issue a fresh query from the right source/transaction. |
| Leftover rows remain after test rollback. | T-listener or `REQUIRES_NEW` fixture committed. | List independent transactions and cleanup. |
| CI hangs when many tests run in parallel. | Row locks, pool exhaustion, global resets. | Check lock waits, threads, and pool capacity. |
| Another test fails when an earlier test times out. | Async worker still running or cleanup deleted too early. | Check completion signals and event correlation. |
| Testcontainers test fails when moving to another class. | Context cache holds DataSource pointing to stopped container. | Align container and Spring context lifecycles. |
| Random unique constraint failures. | Shared IDs/transaction keys/SKUs. | Generate distinct data, avoid global fixtures. |

Investigation workflow:

1. Run the test **in isolation** and confirm the baseline.
2. Run the **whole class/suite**, comparing IDs and pre-test data.
3. Run under CI's **parallel** policy to identify shared resources.
4. Trace commit points of the fixture, publisher, and listener.
5. Compare the primary database with the value returned by the public query API.
6. Look for registries/queues/caches/workers left over from earlier scenarios.
7. Adjust timeouts only after gathering valid latency measurements.
8. Do not mask failures with sleep/retries or blanket `@DirtiesContext`.

Logs should include test name, `orderId`, `transactionId`, baseline status, final state, commit timestamps, timeouts, and related publications. Avoid logging real payment data or sensitive user information.

## 18. CI Quality Gate for Databases and Transactions

A good pipeline should verify not only that "logic passes," but also that "tests reflect real transaction behavior."

1. **Architecture gate:** `ApplicationModules.of(...).verify()` to protect module dependencies.
2. **Unit/domain tests:** invalid state transition rules must be rejected.
3. **Module tests:** `@ApplicationModuleTest` verifying listeners and state with dedicated committed fixtures.
4. **Persistence tests:** test constraints, transaction rollbacks, optimistic locking, or isolation against a real DB.
5. **Integration tests:** include real DB/container/registry/broker when needed to verify end-to-end behavior.
6. **Isolation checks:** run tests standalone and in the suite, enabling parallelism where supported.
7. **Failure evidence:** timeouts/assertions/constraints/architecture violations fail CI, along with correlation IDs and final state.

With Gradle configured to run JUnit tests in the `test` task:

```bash
./gradlew test
```

If integration tests live in a separate task, CI must run that task too. Do not assume `test` covers all integration tests in the project. If production uses a different database engine, consider running at least one test tier against that database to catch isolation and locking differences.

### 18.1. Review Checklist

- [ ] Does the test generate fresh IDs and fixtures per scenario?
- [ ] Was the baseline verified before publishing the event?
- [ ] Has the fixture's transaction committed by the time a listener on another thread reads it?
- [ ] Is there an overly long test-managed transaction blocking after-commit listeners?
- [ ] Does T-listener commit separately; could test rollback leave rows behind?
- [ ] Does the supplier get a chance to read newly committed state on each poll?
- [ ] Does the predicate verify the right state/invariant/correlation ID?
- [ ] Does cleanup wait for async/retries to finish without deleting another test's data?
- [ ] Does the container/schema/DB scope fit parallel CI execution?
- [ ] Do architecture tests still protect packages/APIs and cross-module dependencies?

## 19. Hands-on Exercises

**Exercise A — Proving the limits of rollback:** Write a `@Transactional` repository test and verify that the row rolls back after the test. Then create a fixture using `REQUIRES_NEW` and observe that the row persists when T-test rolls back. Conclude when dedicated cleanup is needed.

**Exercise B — `flush` vs. commit:** In a DB test with two transactions, the writer creates an order and calls `flush()` without committing; a reader in another transaction tries to query it. Commit the writer, open a new reader, and compare. Document your DB's isolation behavior.

**Exercise C — After-commit listener:** Publish an event inside a rolled-back test transaction to observe that `@TransactionalEventListener(AFTER_COMMIT)` may not run; then structure the stimulus with an appropriate commit and retest state.

**Exercise D — Independent fixture:** Implement `OrderFixture.createAwaitingPaymentAndCommit(...)` using `TransactionTemplate`; use a fresh UUID, verify the baseline via API, and run a scenario waiting for `PAID`. Do not let tests share a global ID variable.

**Exercise E — Stale read:** Hold an `OrderEntity` from before the event in a JPA context; compare the `cached::isPaid` supplier against a public query API returning a fresh snapshot. Explain why a timeout does not necessarily mean the listener failed.

**Exercise F — Concurrent database tests:** Have two scenarios use distinct order IDs but the same inventory SKU. Run them in parallel to observe resource contention, then isolate SKU/stock fixtures or databases/schemas.

**Exercise G — Testcontainers:** Run a module integration test with a PostgreSQL container, add a unique constraint on transaction ID, and send a duplicate event. Verify locking/idempotency and container/context cache lifecycles.

**Exercise H — Cleanup with async:** Simulate a slow listener and let the test time out; examine the consequence if cleanup deletes the row while the listener is still running. Design a completion signal or isolated environment before cleaning up.

**Exercise I — Architecture and CI:** Run module tests and `ApplicationModules.verify()` in the same pipeline. Try an invalid `payments` → `orders.internal` dependency on a learning branch, confirm the quality gate blocks it, then revert.

**Completion criteria:** Learners can explain T-test/T-fixture/T-listener/T-reader, know when rollback is safe vs. when commit/cleanup is required, build independent scenarios, read fresh state through appropriate APIs, and guard module boundaries with structural verification.

## 20. Key Takeaways and References

**Database and transaction isolation is not simply adding `@Transactional` or using Testcontainers.** It requires understanding starting state, independent transactions, commit points, reader visibility, listener side effects, and cleanup policies across the full suite and CI.

For Spring Modulith module tests, an effective approach is typically: **each scenario creates a committed fixture with its own ID; publish events via `Scenario`; wait for state via a valid query API; assert by business ID; clean up or isolate side effects after completion; and run `ApplicationModules.verify()` to check architecture**. Simple synchronous tests can still use rollback; async/after-commit tests require tighter transaction design.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and state changes.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, event publications, and retries/registry.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): test-managed transactions, rollback, commit, and `TestTransaction`.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`/`REQUIRES_NEW` and physical connections.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): commit-bound listeners and `fallbackExecution`.
- [Spring Framework — Executing SQL Scripts in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html): `@Sql` and transaction modes for fixtures.
- [Testcontainers for Java](https://java.testcontainers.org/): integrating real databases/brokers in tests.
