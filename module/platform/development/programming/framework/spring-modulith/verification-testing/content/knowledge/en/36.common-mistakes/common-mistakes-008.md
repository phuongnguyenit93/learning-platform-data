# Using Shared Mutable Fixtures

In the **Common Mistakes** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, one anti-pattern that makes Spring Modulith tests unreliable is **multiple tests sharing the same mutable fixture** (*shared mutable fixture*). The first test mutates an object or database row; the next test assumes it receives fresh initial data, yet actually reads leftover state. As a result, the exact same `@ApplicationModuleTest` can pass when run in isolation, fail when run as part of the suite, or break depending on execution order and scheduling.

This is a **test data isolation** problem, not merely “the builder populated a wrong field.” This lesson focuses on spotting **object aliasing**, **residual state inside a cached Spring context**, **shared database records**, **late-running async workers**, and **parallel test execution**; and designing independent fixtures while preserving module boundary, event, database, and CI verifications.

## 1. Symptoms and Nature of a Shared Mutable Fixture

A fixture can be a Java object, a JPA entity, a SQL dataset, an event queue, or the state of a fake gateway. **Sharing** becomes a bug when one test can mutate something that another test assumes is unchanged initial input.

Business example in `orders`:

```text
Initial fixture:
  orderId = A
  status  = CONFIRMED
  total   = 120.00

Payment test:
  pay(A) -> status of the same object changes to PAID

Order-confirmation check test:
  expects a CONFIRMED order
  actually receives the same object A, now PAID
  -> assertion fails / transition rejected
```

Common symptoms:

- Test A passes and test B passes when run individually; running A before B makes B fail.
- Test B fails due to `status == PAID` even though the fixture builder is named `confirmedOrder`.
- `PublishedEvents` lacks `OrderPaid`, because the service rejected an order **already PAID in a previous test**, not because the publisher forgot to emit the event.
- H2/Testcontainers retains rows with hardcoded IDs, causing `DataIntegrityViolationException` or queries accidentally reading stale rows.
- An `@Async` listener updates a store **after the test already cleaned up**, polluting the next test.
- Tests running under JUnit parallel execution fail while sequential runs usually stay green.

### 1.1. `final` Does Not Mean Immutable State

```java
static final Order SHARED =
        OrderFixtures.confirmedOrder();
```

`final` only prevents reassigning the `SHARED` reference; if `Order` is mutable, anyone holding that reference can still call `SHARED.markPaid()`. Likewise, a `record` containing a `List<Order>` does not automatically provide deep immutability: the list or its mutable elements can still change if not copied and protected.

**Distinction:** sharing immutable `String`, `BigDecimal`, or enum values is fine. The issue is sharing **mutable instances**, collections holding mutable instances, or external stores whose data gets overwritten.

### 1.2. Three Levels of State Leakage

| Where state is held | Examples | Why it leaks to other tests |
| --- | --- | --- |
| **JVM / class** | `static final Order`, `static List`, singleton fake | Multiple tests observe the same object/collection |
| **Spring Test context** | In-memory `@Repository`, cached/singleton beans, embedded event store | Other test classes can reuse the context and beans if cache keys match |
| **Out-of-process infrastructure** | DB row, Redis key, queue, outbox, email sink | Data persists even after Java objects and contexts are destroyed |

Do not assume creating a fresh test class instance resets the fixture: JUnit instantiating a new test class **does not mean** Spring singleton beans or databases were cleaned.

## 2. Reproducing Aliasing: Two Variables, One Mutable Order

To demonstrate the root cause without depending on Spring, create a simple aggregate. It serves only this fixture lesson; a real repository might use JPA, while the example below uses in-memory storage.

File `src/main/java/com/example/shop/orders/OrderStatus.java`:

```java
package com.example.shop.orders;

public enum OrderStatus {
    CONFIRMED,
    PAID
}
```

File `src/main/java/com/example/shop/orders/Order.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

public final class Order {

    private final UUID id;
    private final UUID customerId;
    private final BigDecimal total;
    private OrderStatus status = OrderStatus.CONFIRMED;

    public Order(UUID id, UUID customerId, BigDecimal total) {
        this.id = Objects.requireNonNull(id, "id");
        this.customerId =
                Objects.requireNonNull(customerId, "customerId");
        this.total = Objects.requireNonNull(total, "total");

        if (total.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Order total must be positive");
        }
    }

    public void markPaid() {
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                    "Only CONFIRMED orders can be paid");
        }
        status = OrderStatus.PAID;
    }

    public UUID id() {
        return id;
    }

    public UUID customerId() {
        return customerId;
    }

    public BigDecimal total() {
        return total;
    }

    public OrderStatus status() {
        return status;
    }
}
```

`Order` intentionally exposes `markPaid()` that mutates state. `BigDecimal` is immutable, whereas `Order.status` is not. Two references pointing to the same `Order` observe the same mutated status.

A JUnit test proving aliasing **deterministically**, without relying on test execution order:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class MutableFixtureAliasingTests {

    @Test
    void twoReferencesToOneFixtureShareMutation() {
        Order shared = new Order(
                UUID.randomUUID(),
                UUID.randomUUID(),
                new BigDecimal("120.00"));

        Order testAView = shared;
        Order testBView = shared;

        assertThat(testAView).isSameAs(testBView);
        assertThat(testBView.status())
                .isEqualTo(OrderStatus.CONFIRMED);

        testAView.markPaid();

        // No need to run test B: same instance already proved.
        assertThat(testBView.status()).isEqualTo(OrderStatus.PAID);
    }
}
```

This test **passes to prove the state-leakage mechanism**, not as a regression test for the payment use case. If a fixture is a `static final Order`, the same effect can span multiple methods and classes sharing the reference.

### 2.1. Order-Dependent Failure Pattern

```java
@Disabled("Only for demonstrating anti-pattern; do not run in CI")
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class BrokenSharedOrderFixtureTests {

    private static final Order SHARED = new Order(
            UUID.randomUUID(),
            UUID.randomUUID(),
            new BigDecimal("120.00"));

    @Test
    @org.junit.jupiter.api.Order(1)
    void firstTestPaysSharedOrder() {
        SHARED.markPaid();
        assertThat(SHARED.status()).isEqualTo(OrderStatus.PAID);
    }

    @Test
    @org.junit.jupiter.api.Order(2)
    void secondTestAssumesFreshConfirmedOrder() {
        // Intentionally fails when the first test already mutated SHARED.
        assertThat(SHARED.status())
                .isEqualTo(OrderStatus.CONFIRMED);
    }
}
```

The snippet above sits in package `com.example.shop.orders`, with JUnit imports `Disabled`, `TestMethodOrder`, `MethodOrderer`, `Test`, AssertJ, `UUID`, and `BigDecimal`. `@Disabled` on the **class** keeps this broken example out of CI; remove the annotation when actively demonstrating it. **`@TestMethodOrder` only helps reproduce the symptom**—it is not a fix. Even if you reorder tests so both pass, shared state remains hazardous and can break across full-suite or parallel runs.

## 3. Often-Overlooked Sources of Sharing in JUnit and Spring Test

### 3.1. Static Fields and `@BeforeAll`

```java
private static Order order;

@BeforeAll
static void createFixtureOnce() {
    order = OrderFixtures.confirmedOrder();
}
```

`@BeforeAll` runs once per test class by default. If multiple methods call `order.markPaid()`, they mutate the same instance. `@BeforeAll` is appropriate for preparing **immutable data or expensive lifecycle-managed infrastructure**, not for holding a mutable aggregate where each method needs clean initial state.

### 3.2. `@TestInstance(PER_CLASS)` and Unreset Fields

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PaymentTests {
    private Order order = OrderFixtures.confirmedOrder();
}
```

When using `PER_CLASS`, JUnit shares a single **test class instance** across methods. The `order` field is not automatically reset before each test. With the default `PER_METHOD`, instance fields of the test class are recreated per method, yet **static fields** and **Spring singleton beans** can still be shared.

### 3.3. `@BeforeEach` Does Not Automatically Reset State

A dangerous snippet:

```java
private static final Order SHARED =
        OrderFixtures.confirmedOrder();

@BeforeEach
void setup() {
    orders.save(SHARED);
}
```

Each method calls `save(SHARED)` again, **yet it is still the same object** that may have already flipped to PAID. `@BeforeEach` does not magically revert the object back to CONFIRMED. Create a fresh instance **inside** `@BeforeEach` or inside the test itself, then clean up by ID.

### 3.4. Spring Context Cache / Singleton Repositories

`@ApplicationModuleTest` uses the Spring TestContext Framework; tests with matching context configurations can **reuse the `ApplicationContext`** and the singleton beans inside it. An in-memory `@Repository` bean holding a map retains its entries unless reset; a subsequent test can observe rows inserted by an earlier test.

This distinction is critical:

| Item recreated | Usually recreated per method? | Means Spring singletons reset? |
| --- | --- | --- |
| JUnit `PER_METHOD` test instance | Yes | **No** |
| Local variable `Order order = …` | Yes | Unrelated |
| `static Order` | No | No |
| Spring `@Repository` bean in cached context | Not necessarily | **No** |
| External database | Not necessarily | **No** |

`@DirtiesContext` can instruct Spring to close/evict the context after a test within a configured scope, yet it typically slows down suites and **does not automatically wipe out-of-process databases/queues**. Do not reach for it as the first fix when fresh fixtures and accurate cleanup solve the problem.

### 3.5. `@Nested` and Shared Fixture Helpers

`@Nested` only organizes tests. If the outer class holds a mutable `Order` or a fixture helper returns a singleton, nested tests can still share state depending on lifecycle. Likewise, an “Object Mother”:

```java
static Order confirmedOrder() {
    return SHARED_CONFIRMED_ORDER; // Wrong when SHARED is mutable.
}
```

looks like a factory while actually returning **the exact same reference**. Verify `assertThat(a).isNotSameAs(b)` for mutable objects.

## 4. Fundamental Fix: A Fixture Factory Returning a Fresh Object Every Time

A good fixture factory may share **data creation rules**, but never **mutable instances**.

File `src/test/java/com/example/shop/orders/OrderFixtures.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public final class OrderFixtures {

    // Sharing immutable values is safe.
    private static final BigDecimal DEFAULT_TOTAL =
            new BigDecimal("120.00");

    private OrderFixtures() {
    }

    public static Order confirmedOrder() {
        return confirmedOrder(
                UUID.randomUUID(), UUID.randomUUID());
    }

    public static Order confirmedOrder(
            UUID orderId, UUID customerId) {
        return new Order(orderId, customerId, DEFAULT_TOTAL);
    }
}
```

Guarantees:

- Each call returns **a `new Order`**, never a cached/shared instance.
- The factory holds no mutable `static List<Order>` and mutates no global registry.
- The default total is an immutable `BigDecimal`.
- Tests can explicitly supply `orderId` and `customerId` when correlating events or DB rows.
- The method name `confirmedOrder` states the expected **initial** state for the payment use case.

### 4.1. Unit Test Protecting the Fixture Itself

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class OrderFixtureIsolationTests {

    @Test
    void eachCallProducesIndependentOrder() {
        Order first = OrderFixtures.confirmedOrder();
        Order second = OrderFixtures.confirmedOrder();

        assertThat(first).isNotSameAs(second);
        assertThat(first.id()).isNotEqualTo(second.id());
        assertThat(first.status())
                .isEqualTo(OrderStatus.CONFIRMED);
        assertThat(second.status())
                .isEqualTo(OrderStatus.CONFIRMED);

        first.markPaid();

        assertThat(first.status()).isEqualTo(OrderStatus.PAID);
        assertThat(second.status())
                .isEqualTo(OrderStatus.CONFIRMED);
    }
}
```

This check is **independent of Spring and the DB**, so if someone changes the factory to return a singleton, the failure surfaces much closer to the root cause than a multi-second `Scenario` timeout.

### 4.2. Watch Copy Depth with `List` and `record`

This code:

```java
List<Order> copied = List.copyOf(sourceOrders);
```

creates a list that cannot be modified via `add/remove`, yet the `Order` elements inside **remain the same mutable instances**. `List.copyOf` does not deep-copy elements. If tests need independent aggregates, **construct fresh `Order` instances from template values** per test rather than copying only the container.

Do not mechanically clone JPA entities with the same ID/version: that can make the persistence layer think the row already exists, causing merge/unique collisions. With JPA, a “fresh fixture” also requires **proper identity and transaction scope**.

### 4.3. `Supplier` and Builders Must Instantiate at Call Time

If you want to defer fixture creation:

```java
Supplier<Order> freshOrder = OrderFixtures::confirmedOrder;

Order one = freshOrder.get();
Order two = freshOrder.get();

assertThat(one).isNotSameAs(two);
```

This test snippet requires `java.util.function.Supplier` and AssertJ. Avoid closing over an already-created object:

```java
Order shared = OrderFixtures.confirmedOrder();
Supplier<Order> notFresh = () -> shared;
```

The second lambda **returns the exact same object every time**; wrapping in `Supplier` does not automatically create fresh data.

## 5. Verification Module Test: Independent Fixtures and Accurate Events

To see how shared fixtures break **Spring Modulith verification & testing**, add an in-memory repository and the payment use case. Because this test uses neither a DB nor async listeners, failures narrow directly to fixture/repository state.

### 5.1. Repository and Service in the `orders` Module

File `src/main/java/com/example/shop/orders/OrderRepository.java`:

```java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(UUID orderId);
    void deleteById(UUID orderId);
}
```

File `src/main/java/com/example/shop/orders/InMemoryOrderRepository.java`:

```java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
class InMemoryOrderRepository implements OrderRepository {

    private final ConcurrentMap<UUID, Order> data =
            new ConcurrentHashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(UUID orderId) {
        return Optional.ofNullable(data.get(orderId));
    }

    @Override
    public void deleteById(UUID orderId) {
        data.remove(orderId);
    }
}
```

This repository intentionally stores **`Order` references** without defensive copying. It suffices to illustrate mutable fixture bugs, but **does not** simulate JPA dirty checking, transactions/rollbacks, or multiple application instances.

File `src/main/java/com/example/shop/orders/OrderPaid.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaid(
        UUID orderId,
        BigDecimal amount) {
}
```

File `src/main/java/com/example/shop/orders/OrderPaymentService.java`:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    public void pay(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Unknown order: " + orderId));

        order.markPaid();
        orders.save(order);
        publisher.publishEvent(
                new OrderPaid(order.id(), order.total()));
    }
}
```

Contract of the example: **a CONFIRMED order can be paid once** → status becomes PAID and **one `OrderPaid`** event is emitted. A second payment attempt is rejected with **no new event published**. This is a synchronous/demo service; JPA production setups need transactions and an appropriate publication mechanism.

### 5.2. Proper Test: Fresh Fixture, Pre/Post Assertions, Cleanup

File `src/test/java/com/example/shop/orders/OrderPaymentModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPaymentModuleTests {

    @Autowired
    OrderRepository orders;

    @Autowired
    OrderPaymentService payments;

    @Test
    void paysIndependentConfirmedOrder(PublishedEvents events) {
        Order fixture = OrderFixtures.confirmedOrder();
        UUID orderId = fixture.id();

        try {
            orders.save(fixture);
            assertThat(orders.findById(orderId).orElseThrow()
                    .status()).isEqualTo(OrderStatus.CONFIRMED);

            payments.pay(orderId);

            assertThat(orders.findById(orderId).orElseThrow()
                    .status()).isEqualTo(OrderStatus.PAID);

            assertThat(events.ofType(OrderPaid.class)
                    .matching(event ->
                            orderId.equals(event.orderId())))
                    .hasSize(1)
                    .allSatisfy(event ->
                            assertThat(event.amount())
                                    .isEqualByComparingTo(
                                            new BigDecimal("120.00")));
        } finally {
            orders.deleteById(orderId);
        }
    }

    @Test
    void secondPaymentIsRejectedWithoutAnotherEvent(
            PublishedEvents events) {
        Order fixture = OrderFixtures.confirmedOrder();
        UUID orderId = fixture.id();

        try {
            orders.save(fixture);
            payments.pay(orderId);

            assertThatThrownBy(() ->
                    payments.pay(orderId))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage(
                            "Only CONFIRMED orders can be paid");

            assertThat(events.ofType(OrderPaid.class)
                    .matching(event ->
                            orderId.equals(event.orderId())))
                    .hasSize(1);
        } finally {
            orders.deleteById(orderId);
        }
    }
}
```

In each test:

1. `OrderFixtures.confirmedOrder()` returns a **new instance** and fresh `orderId`.
2. `save` inserts data into the repository without relying on state from prior tests.
3. The Arrange assertion verifies **before Act** that status is CONFIRMED.
4. `PublishedEvents` filters `OrderPaid` specifically by `orderId`, avoiding confusion with events from other fixtures.
5. `finally` cleans up by ID whether the happy path succeeds or an assertion fails.

The second test **intentionally** pays twice within **the same test** to verify idempotency/transition rules; that is not a shared-fixture anti-pattern because all state changes belong to **one test with clear ownership**.

### 5.3. What This Test Does Not Yet Prove

`InMemoryOrderRepository` uses a `ConcurrentHashMap` that may live across context caching, yet per-ID cleanup isolates synchronous tests. However, this does not prove:

- A real database committed or rolled back properly.
- An `AFTER_COMMIT` listener received the event after commit.
- An `@Async` consumer completed.
- An order can be paid at most once when **multiple application instances** run concurrently.

Those contracts require separate verification. Do not use a fixture-isolation test result to draw firm conclusions about production concurrency or durability.

## 6. Shared Database Data: Rollback Is Not a “Silver Bullet”

Moving to JPA or SQL tests, a shared mutable fixture can become **a row read and written by multiple tests**. Even when each test uses a fresh Java object, tests can still collide on **the same business ID or unique key** in the database.

### 6.1. Saving the Same ID Does Not Create an Independent Fixture

```java
UUID FIXED_ORDER_ID = UUID.fromString(
        "00000000-0000-0000-0000-000000000042");

orderRepository.save(newOrderWithId(FIXED_ORDER_ID));
```

This is an **illustrative snippet** using a project's own JPA entity/repository, not the in-memory `OrderRepository` from Section 5. If another test already used `FIXED_ORDER_ID`, `save` may update/merge an existing entity or hit a unique constraint depending on entity mapping. Do not assume two new Java objects sharing the same ID represent two independent rows.

Beyond primary keys, unique constraints on `email`, `orderNumber`, `paymentReference`, or `sku` can also collide across tests. Generate **unique per-test business keys** or seed through a mechanism with real isolation.

### 6.2. What Does a `@Transactional` Test Actually Roll Back?

In Spring Test, a `@Transactional` test normally rolls back changes participating in the **test-managed transaction** when the method ends. However, that **does not**:

- Delete test data committed via a separate transaction.
- Roll back work done by an `@Async` listener on another thread.
- Clean up Redis/broker messages or files outside the DB.
- Undo an independently committed `@Transactional(propagation = REQUIRES_NEW)` transaction.
- Reset sequences, caches, scheduled work, or singleton state in the JVM.

Especially when tests use `@Sql` or setup scripts, identify which transaction each script runs in and where cleanup actually happens; never assume “having the annotation means auto-clean.”

### 6.3. `@DataJpaTest` Checking Persisted State

Template in a project with a real `OrderEntity` and `OrderJpaRepository`:

```java
@DataJpaTest
class OrderJpaFixtureTests {

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    OrderJpaRepository orders;

    @Test
    void readsNewOrderAfterFlushAndClear() {
        OrderEntity order = OrderEntity.confirmed(
                UUID.randomUUID());

        entityManager.persistAndFlush(order);
        entityManager.clear();

        OrderEntity loaded = orders.findById(order.getId())
                .orElseThrow();

        assertThat(loaded.getStatus())
                .isEqualTo(OrderStatus.CONFIRMED);
    }
}
```

This is an **integration template**: `OrderEntity` and the repository are types the application provides, while `DataJpaTest`/`TestEntityManager` imports depend on your Spring Boot version's packages. `flush()` surfaces certain constraint errors right in Arrange; `clear()` avoids retrieving the cached entity from the first-level cache. **`flush()` is not a commit**: other threads/connections cannot necessarily see the row, and the end-of-test rollback in `@DataJpaTest` can still erase the change.

### 6.4. `@Sql` and Responsible Cleanup

With SQL fixtures:

```java
@Sql(
    scripts = "/fixtures/confirmed-order.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
@Sql(
    scripts = "/fixtures/cleanup-order.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
@Test
void paysSeededOrder() {
    // Query, precondition check, Act, Assert.
}
```

The SQL paths here are **examples only**, not an assertion that those files exist in your project. Import from `org.springframework.test.context.jdbc.Sql`. Cleanup scripts must avoid wiping another test's data: prefer isolated schemas/databases, dedicated namespace keys, or deleting by test-owned IDs. Never run an unbounded `DELETE FROM orders` on a shared database.

If tests actually run in parallel against a single DB, two tests seeding `order_number='ORDER-001'` can still collide even when both have `@Sql` teardown. **Unique test data + transaction/schema isolation** matters more than post-test cleanup alone.

## 7. Events, `Scenario`, and Async Listeners: Early Cleanup Is Also Mutation

A harder-to-spot state leak happens when test A finishes while its async callback is **still running**:

```mermaid
sequenceDiagram
    participant A as Test A
    participant L as Async Listener
    participant S as Shared Store
    participant B as Test B

    A->>L: publish OrderPaid(orderA)
    A->>S: remove(orderA) in finally
    A-->>B: Test A ends
    B->>S: seed/read fresh fixture
    L->>S: late write for orderA
    Note over B,S: Store gets stale data back after cleanup
```

If A and B share a fixed ID, a late listener can overwrite the very row B is reading. Even with unique UUIDs, late state still pollutes assertions that count **all events of a type** or query **without filtering by ID**.

### 7.1. Distinguishing Event Emission from Completion

`PublishedEvents` confirms an event was published inside the test context, yet does not prove on its own:

- The `@Async` listener finished.
- The listener's transaction committed.
- An external repository/outbox persisted the result.
- No late callbacks remain that will mutate the fixture after cleanup.

Similarly, `Scenario` observing one expected outcome does not automatically prove **all** other callbacks finished. When there are multiple listeners or retries, establish completion milestones for every relevant piece of work.

### 7.2. `Scenario` with a Dedicated Correlation ID

Suppose the `billing` module has a real listener receiving `orders.OrderPaid` and publishing `InvoiceCreated(orderId)`; a test **in the `billing` module** can wait via:

```java
@ApplicationModuleTest
class BillingListenerModuleTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Test
    void eachEventUsesItsOwnOrderId(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() ->
                        publisher.publishEvent(
                                new OrderPaid(
                                        orderId,
                                        new BigDecimal("120.00"))))
                .andWaitForEventOfType(InvoiceCreated.class)
                .matching(event ->
                        orderId.equals(event.orderId()))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId())
                                .isEqualTo(orderId));
    }
}
```

This is a **consumer contract test template**; it requires JUnit, Spring Modulith, `ApplicationEventPublisher`, `UUID`, `BigDecimal`, and the real `InvoiceCreated`/listener in the `billing` project. Do not invent `InvoiceCreated` if the consumer's contract is purely a DB update; in that case use `andWaitForStateChange(…)` querying the repository by `orderId`.

Fixture-related highlights:

1. The event carries a fresh `orderId` for **each test**.
2. `matching` filters specifically for the outcome of that stimulus.
3. If the listener writes to a singleton store, cleanup is safe only after knowing **the required work has completed**.
4. When retries or multiple listeners exist, add proper synchronization/quiescence rather than relying on sleep durations.

### 7.3. Do Not Use `Thread.sleep` to “Ensure Cleanliness”

```java
Thread.sleep(500); // Does not guarantee all callbacks have finished.
store.clear();      // May delete another test's data.
```

Instead, use state/event conditions with finite timeouts, `Future`/`CountDownLatch`, or a drainable test-specific executor. Clean up by **the test's own ID**; never call store-wide `clear()` if tests run in parallel or share one context.

### 7.4. Transaction-Bound Listeners Sharpen the Distinction

If a consumer uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, the publisher needs a transaction that **commits successfully**, rather than holding an unfinished `@Transactional` test open and waiting for the callback inside the method. That causes timeouts even when the listener is registered properly.

Do not explain an after-commit timeout as “another test mutated the fixture” without evidence. **Shared mutation**, **missing listener**, **uncommitted transaction**, and **wrong predicate** are distinct root causes that can look identical.

## 8. Parallel Execution: From Order-Dependence to Race Conditions

When JUnit parallel execution is enabled, two tests can concurrently mutate the same singleton or DB row. Even when data starts in a valid state, outcomes become thread-schedule dependent.

### 8.1. Why Check-Then-Act Is Unsafe

```java
// Pseudocode in a shared fake repository:
if (!orders.containsKey(orderId)) {
    orders.put(orderId, OrderFixtures.confirmedOrder(
            orderId, customerId));
}
```

Two threads can simultaneously observe `containsKey == false`. If the fixture has a shared ID/key, both believe they own the data. One test can pay the order while the other is still validating its CONFIRMED state.

Distinguish clearly:

- **Test isolation:** each test owns its own `orderId`/row.
- **Concurrent business correctness:** do concurrent requests on the same `orderId` prevent double payment via constraints/transactions/locking?

Do not use shared fixtures to accidentally “test concurrency”; write a dedicated concurrency test with synchronization barriers and contract assertions.

### 8.2. JUnit Proving Cross-Thread Mutation with a Latch

A small JUnit snippet with a deterministic synchronization point:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class SharedOrderConcurrencyTests {

    @Test
    void concurrentReaderSeesMutationOfSameFixture()
            throws Exception {
        Order shared = OrderFixtures.confirmedOrder();
        CountDownLatch paid = new CountDownLatch(1);
        var pool = Executors.newSingleThreadExecutor();

        try {
            var observed = pool.submit(() -> {
                if (!paid.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out");
                }
                return shared.status();
            });

            shared.markPaid();
            paid.countDown();

            assertThat(observed.get(5, TimeUnit.SECONDS))
                    .isEqualTo(OrderStatus.PAID);
        } finally {
            paid.countDown();
            pool.shutdownNow();
        }
    }
}
```

Place the test in package `com.example.shop.orders` or import `Order`, `OrderFixtures`, and `OrderStatus` accordingly. `CountDownLatch` establishes a happens-before edge to observe the **mutated** state without relying on `sleep`. This test **passes to illustrate shared mutation**; it does not prove a production service is thread-safe.

### 8.3. Does `@ResourceLock` Fix the Root Cause?

JUnit's `@ResourceLock("shared-repository")` can coordinate tests that honor the same lock during parallel execution. It can be necessary for a resource that truly cannot be isolated, yet:

- It does not turn a `static Order` into a fresh fixture.
- It does not stop an async worker outside the test's lifecycle from mutating after the method's lock is released.
- It does not protect separate processes, other CI jobs, or databases outside that JUnit engine.
- It can mask order-dependence between tests even while serializing them.

Prefer **fresh fixtures + unique IDs + scope-accurate cleanup**. Use `@ResourceLock` only as an **intentional** mechanism for truly shared resources, documenting its reason and limits.

## 9. State-Leakage Debugging Workflow and Resolution Checklist

Do not slap on a “flaky” label and raise timeouts before comparing **fixture state** at three checkpoints.

### 9.1. Collecting Reproducible Evidence

| Step | Evidence to collect | Meaning |
| --- | --- | --- |
| **1. Isolation** | Does test B pass/fail on its own? | Depends on suite or external state? |
| **2. Pair A→B** | Does running A before B make B fail? | Suggests order-based state leak |
| **3. Fixture identity** | `System.identityHashCode(order)` and `order.id()` | Distinguishes same Java object from same business ID |
| **4. Before/after Act** | `status`, totals, IDs, bean instance | Identifies who mutated it |
| **5. Spring context** | Is the `ApplicationContext`/repository bean reused? | Context cache and singleton scope |
| **6. External store** | Query row/unique key before seeding, after cleanup | Finds leftover DB records |
| **7. Worker** | Listener start/finish, timeout, transaction commit | Did cleanup run before async completion? |
| **8. Parallel mode** | Runner, count, command, failure rate | Distinguishes races from ordering |

`System.identityHashCode` is only useful as a trace **within one JVM/run**, not as a persistent identifier across runs. `order.id()` is a business key, not proof two objects share the same reference. If objects A and B have **the same UUID yet different instances**, the cause may be a **DB key collision**, not Java aliasing.

### 9.2. Root-Cause Remediation Procedure

1. **If same Java instance:** replace `static mutable` or singleton-returning factories with a `new Order` per call.
2. **If a Spring bean retains state:** reset/clean up by test-owned IDs or design a fake with proper lifecycle; do not force production scope to prototype solely for tests.
3. **If a DB row is reused:** generate unique keys, seed independent data, define transactions, and clean up FKs/child rows properly.
4. **If an async callback runs late:** wait for completion/quiescence and manage executors before cleanup; use correlation IDs.
5. **If tests depend on execution order:** remove `@TestMethodOrder` used to mask failures, then prove each test runs independently.
6. **If concurrency is actually being tested:** write a dedicated test with barriers and atomicity invariants; do not use parallel suite execution as a concurrency harness.
7. **If test fails precondition:** assert the fixture is CONFIRMED before Act; if it is right yet still fails, inspect the service/event/transaction.
8. **After fixing:** re-run the isolated test, the A/B pair, the full suite, and relevant parallel modes; record real results.

### 9.3. Checklist Before Merging a Fixture Helper

- [ ] Factory returns a **fresh instance** every call for mutable objects.
- [ ] Factory name expresses the business state required by the use case.
- [ ] Unique IDs/unique keys per test, or proven isolated scopes.
- [ ] No hidden mutable `static` fields in helpers/`@BeforeAll`.
- [ ] `@BeforeEach` never re-saves **the same already-mutated object**.
- [ ] Tests do not rely on execution order or data created by other tests.
- [ ] For JPA, FKs, unique constraints, flush/commit, and fresh readbacks are verified.
- [ ] Cleanup affects only test-owned data; async listeners finished before cleanup.
- [ ] `PublishedEvents` assertions filter by exact event type and correlation ID.
- [ ] Parallel tests never concurrently mutate an uncontrolled shared row/queue/fake state.

**Value of the checklist:** it does not automatically guarantee every test is bug-free, yet it helps reviewers catch a major source of flakiness **before** it breaks CI.

## 10. CI, Architectural Verification, and Practice Exercises

Fixture isolation does not replace Spring Modulith's core quality gates:

| Gate | Goal | Related failures |
| --- | --- | --- |
| **Fixture unit test** | Factory creates a fresh object with proper state on each call | Static/shared instance, mutable defaults |
| **Module test** | `@ApplicationModuleTest` with independent data | State leak causing service rejections, missing events |
| **Event assertion** | `PublishedEvents` with right type/count/ID | Wrong event or reading another test's event |
| **Consumer `Scenario`** | Listener handles stimulus properly and completes | Shared state, late async writes, wrong predicate |
| **JPA/database integration** | Rows/relationships/commits isolated across test cases | Unique collisions, incomplete rollback coverage |
| **Parallel test run** | Tests independent of thread scheduling/order | Races on shared fixtures/stores |
| **Architecture verification** | `ApplicationModules.verify()` | Illegal API imports, dependency cycles |

### 10.1. Keeping `ApplicationModules.verify()` Independent

Architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the root `@SpringBootApplication` in package `com.example.shop` of the example. This test **does not check fixtures**: it verifies dependencies and the module rules supported by Spring Modulith. When needing test data from another module, never let production code import `inventory.internal.*` just for seeding convenience and drop `verify()`; use public APIs or valid test-support boundaries instead.

### 10.2. Illustrative Run Commands and CI Observation Principles

When permitted to execute in a Maven project:

```bash
./mvnw -Dtest=OrderFixtureIsolationTests,OrderPaymentModuleTests test
```

Or Gradle:

```bash
./gradlew test --tests "com.example.shop.orders.OrderFixtureIsolationTests" --tests "com.example.shop.orders.OrderPaymentModuleTests"
```

These are **reference commands, not executed while authoring this lesson**. Record actual commands executed and outputs when investigating. JUnit parallel execution depends on JUnit/build tool configuration; do not assume a standard command enables parallelism. When a bug reproduces only in the full suite, capture test order/filtering, profiles, worker count, and leftover data.

Do not sprinkle `@DirtiesContext` indiscriminately or disable parallelism repository-wide merely to hide mutable fixtures. Use them only after proving a resource genuinely requires serialization/recreation, then re-measure test isolation.

### 10.3. Practice Exercises

1. **Prove aliasing:** run `MutableFixtureAliasingTests` and explain why two differently named variables both observe `PAID` after a single mutation.
2. **Reproduce via ordering:** remove `@Disabled` on `BrokenSharedOrderFixtureTests` during active practice and observe the second test fail; record which data is shared.
3. **Fix the fixture:** replace `static final Order` with `OrderFixtures.confirmedOrder()` inside each test; remove `@TestMethodOrder` and prove tests run independently.
4. **Factory regression:** intentionally modify the factory to return a singleton, run `OrderFixtureIsolationTests`, and see the `isNotSameAs` assertion catch it.
5. **Context cache:** add a singleton in-memory repository and seed the same fixed ID in two tests; record pre/post state and fix with unique IDs/cleanup.
6. **Mutable collection:** create `List.copyOf` from a list holding mutable `Order`s, mutate an original element, and explain why shallow copying fails to protect state.
7. **JPA:** seed the same unique key from two tests, distinguishing `save`, `flush`, `commit`, and test-managed transaction rollback.
8. **Async:** have a listener write a result after the test exits, use a bounded latch/`Scenario` to reproduce the late write, then fix lifecycle/cleanup.
9. **Parallel:** have two tasks mutate the same order using `CountDownLatch` as a synchronization point instead of `Thread.sleep`; explain the difference between fixture isolation and business concurrency.
10. **CI gate:** run module tests, fixture unit tests, and `ApplicationModules.verify()` independently, writing a report clearly separating fixture failures from dependency failures with distinct evidence.

### 10.4. Useful Flakiness Report Template

```text
Failure: payment module test rejects CONFIRMED order
Test under investigation: <class#method>
Run mode: isolated / full-suite / parallel
Observed orderId: <uuid>
Fixture Java identity: <identityHashCode within this JVM>
Status before Arrange: <status or not-present>
Status after Arrange: <status>
Status before Act: <status>
Repository/context reused: yes / no / unknown
Unfinished async jobs: <count or unknown>
DB row existed before seed: yes / no / unknown
First failure fingerprint: <exception/assertion>
Reproduction counts: <failures>/<runs>
Confirmed root cause: <evidence, not guess>
Fix: <new fixture/unique ID/cleanup/transaction>
Validation: <actual reruns if executed>
```

Do not log PII or secrets in fixtures. If a field has not been measured, record **unknown** instead of guessing “no.”

### Conclusion

The mistake of **using shared mutable fixtures** is not reusing helpers, but accidentally reusing **state** across tests. `static final`, `@BeforeAll`, `PER_CLASS`, the Spring context cache, JPA databases, and async workers can all retain or mutate data across test boundaries. The primary fix is **creating fresh objects, issuing unique correlation keys, asserting preconditions before Act, cleaning up only test-owned state, and synchronizing asynchronous work**. Keep `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, DB integration tests, and `ApplicationModules.verify()` as independent gates to catch regressions at their true source, instead of making a flaky suite appear “green” by reordering tests or extending sleep durations.

## References

- [JUnit 5 User Guide — Test Instance Lifecycle](https://junit.org/junit5/docs/current/user-guide/#writing-tests-test-instance-lifecycle)
- [JUnit 5 User Guide — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution)
- [Spring Framework Reference — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework Reference — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
