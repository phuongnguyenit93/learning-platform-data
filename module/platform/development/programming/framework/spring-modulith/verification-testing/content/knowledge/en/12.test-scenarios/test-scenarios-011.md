# Scenario State and Scope Across Tests

## 1. What Does "Scenario State" Include?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, learners use `ApplicationModules.verify()` to protect architectural boundaries and `@ApplicationModuleTest`, `Scenario`, event tests, database tests, and integration tests to catch regressions in CI.

In the **Scenario** chapter, the topic **"Scenario state and scope across tests"** raises a very practical question:

> When test A has published an event, updated the database, or mutated a Spring bean, does test B start from a completely fresh system?

**Not necessarily.** You must distinguish multiple layers of state that have **different lifecycles**. A JUnit test method finishing does not mean every Spring component, DB, thread pool, event registry, or external system is reinitialized.

For example, two tests both verify that `OrderPaid` leads to `ShipmentReady`. Test A creates a shipment for `orderId = A`. If data is not cleaned up properly, test B may:

- Mistakenly read A's shipment, especially if the query does not filter by ID;
- Hit a unique constraint violation by reusing the same ID;
- Observe A's delayed event arriving from an asynchronous listener;
- Falsely pass because a singleton bean still holds a `ready = true` flag;
- Time out because test A still holds DB connections, locks, or unfinished tasks.

This is **test-state leakage**: state from one test accidentally affects another. To identify and fix it, you must determine **where the state lives** and **who owns cleaning it up**.

## 2. Four Layers of State to Distinguish

| State Layer | Example | Lifecycle to Understand | How to Isolate |
| --- | --- | --- | --- |
| **1. Scenario / event observation** | Stimulus, predicate, matcher, `PublishedEvents` injected into the test method | Used to determine outcomes within the test's scope; may observe async events, including from other threads depending on configuration | Initialize Scenario per test; use correlation IDs; control parallel test execution |
| **2. Spring `ApplicationContext`** | Singleton repository, cache, service, in-memory map, mock, executor | TestContext can **cache and reuse the context** across test methods/classes sharing the same configuration | Clean bean state, reset fixtures; use `@DirtiesContext` only when genuinely necessary |
| **3. Database / transaction** | `shipments`, `orders`, outbox, event publication registry tables | Committed data persists independently of the test method and Spring context lifecycles | Unique IDs, properly committed Given, key-scoped cleanup, isolated test schema/database |
| **4. Tasks and external systems** | `@ApplicationModuleListener`, thread pools, brokers, HTTP stubs, files, external caches | May continue processing after JUnit returns or live outside test transactions | Wait for true completion conditions, reset stubs, separate integration tests, restrict parallelism when needed |

**Rule of thumb:** resolve state leakage **at the right layer**. Refreshing `ApplicationContext` does not wipe an external database. Deleting a DB row does not cancel a running async task. Generating a new `UUID` does not reset a global singleton counter.

```mermaid
flowchart TB
    subgraph T["Test method A"]
        A1["Scenario A / PublishedEvents A"] --> A2["Publish OrderPaid(A)"]
    end
    subgraph S["Spring TestContext cache"]
        C1["Reusable ApplicationContext"]
        C2["Singleton beans, caches, executor"]
    end
    subgraph D["Shared infrastructure"]
        D1[("Database / event registry")]
        D2["Async workers / external services"]
    end
    A2 --> C1
    C1 --> C2
    C2 --> D1
    C2 --> D2
    subgraph U["Test method B"]
        B1["Scenario B / PublishedEvents B"] --> B2["Publish OrderPaid(B)"]
    end
    B2 --> C1
    D1 -. "Leftover data from A" .-> B2
    D2 -. "Delayed event from A" .-> B1
```

The diagram illustrates the risk; it **does not mean every test necessarily shares one context**. Spring derives the cache key from context configuration; tests with different configurations may get different contexts, yet still share **the same database or broker**.

## 3. `Scenario` Is a Per-Test DSL, Not Long-Lived Business State Storage

Spring Modulith injects `Scenario` via **test method parameters**:

```java
@ApplicationModuleTest
class ShippingTests {

    @Test
    void preparesFirstShipment(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitForEventOfType(ShipmentReady.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }

    @Test
    void preparesAnotherShipment(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitForEventOfType(ShipmentReady.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }
}
```

This is a structural example; the events and listeners are defined later. Each method sets up its **own stimulus, matcher, and terminal operation**. Never store a `Scenario.When<?>` in a `static` field and reuse it across tests: it holds configuration for one specific trigger, not a suite-wide shared state machine.

In `Scenario`:

- `publish(...)` or `stimulate(...)` is the **stimulus**.
- `andWaitForEventOfType(...)` and `andWaitForStateChange(...)` are **observation criteria**.
- `matching(...)` and state predicates filter **outcomes of the current scenario**.
- `toArrive...()` or `andVerify(...)` is the **terminal operation** executing and verifying the scenario.
- `andCleanup(...)` registers post-scenario cleanup when side effects occur.

**Do not misunderstand** injecting a `Scenario` in test B as a mechanism that erases all data created by test A. `Scenario` only helps define and execute the scenario; databases or singleton beans must still be cleaned up or isolated by the test.

## 4. `PublishedEvents` and Event Observation Scope

`@ApplicationModuleTest` also lets you inject `PublishedEvents` or `AssertablePublishedEvents` as a test method parameter to assert on **Spring application events recorded during the test**:

```java
@Test
void observesEvent(PublishedEvents events) {
    // Trigger business logic inside this test.
    var matching = events.ofType(ShipmentReady.class)
            .matching(ShipmentReady::orderId, orderId);

    assertThat(matching).hasSize(1);
}
```

This is a **short pattern**: `orderId` and the stimulus must be defined in the actual method. `PublishedEvents` returns matching events **at query time**, rather than waiting asynchronously. With `@ApplicationModuleListener`, use `Scenario` to wait for events or state before asserting.

### 4.1. Never Treat Event Type as an Isolation Key

Two tests can both publish `ShipmentReady`. If you only write:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentReady.class)
        .toArrive();
```

the test may accept **an event of the same type not belonging to the order under test**, especially if another test's task finishes late or multiple tests run in parallel.

Always filter by business key:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentReady.class)
        .matchingMappedValue(ShipmentReady::orderId, orderId)
        .toArriveAndVerify(event ->
                assertThat(event.status()).isEqualTo("READY"));
```

`UUID.randomUUID()` avoids key collisions; matching by ID is what **proves the observed event belongs to this test's stimulus**. Generating unique IDs without filtering events can still lead to false passes.

### 4.2. Configuring `thread-bound-published-events`

Spring Modulith exposes the property:

```properties
spring.modulith.test.thread-bound-published-events=true
```

According to the configuration documentation, **the default value is `false`**. When set to `true`, `Scenario` and `PublishedEvents` are restricted to observing events from **the thread running the test and child threads spawned by that thread**.

Consider carefully:

- **When `false`:** observation is not constrained by parent/child thread relationships under this option. Parallel tests require correlation IDs to avoid capturing each other's events.
- **When `true`:** it can filter out events from unrelated threads, yet an `@Async` listener running on a **pre-existing thread pool** is not necessarily a "child thread spawned from the test thread". Tests might fail to observe valid events and time out.
- This property **does not replace matching by `orderId`** and is not a switch guaranteeing every async flow is automatically isolated.
- Depending on your Spring Modulith version and executor setup, verify with a small test before enabling it suite-wide.

**Baseline recommendation:** keep tests independent with correlation IDs and isolated data first; change thread binding only when you clearly understand the application's executor model. Do not use this property to hide noise from shared fixtures or shared state.

## 5. Context Caching: Why Do Singletons Persist Between Two Tests?

The Spring TestContext framework **caches `ApplicationContext`** by configuration. Tests sharing the same cache key can share **the same singleton beans**, even though JUnit Jupiter creates a new test class instance per method by default.

Example of a bean holding in-memory state:

```java
package com.acme.shipping;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Component;

@Component
class InMemoryShipmentView {

    private final ConcurrentMap<UUID, String> statuses =
            new ConcurrentHashMap<>();

    void markReady(UUID orderId) {
        statuses.put(orderId, "READY");
    }

    boolean isReady(UUID orderId) {
        return "READY".equals(statuses.get(orderId));
    }

    void clear(UUID orderId) {
        statuses.remove(orderId);
    }
}
```

If test A calls `markReady(idA)` without cleaning up, test B can see that entry via the same singleton in the context cache. Re-instantiating the **JUnit test instance** does not reset the singleton map.

### 5.1. Clean by Key, Do Not Wipe the Entire Shared Map

```java
@Test
void checksInMemoryState(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId))
            .andCleanup(() -> shipmentView.clear(orderId))
            .andWaitForStateChange(() -> shipmentView.isReady(orderId))
            .andVerify(ready -> assertThat(ready).isTrue());
}
```

This snippet assumes a listener in **the same context** updates `shipmentView`, instead of a JDBC repository. `shipmentView` must be injected into the test. Cleaning only `orderId` avoids deleting data currently in use by another test.

**Avoid** writing `shipmentView.clearAll()` inside `@AfterEach` when multiple tests in a suite run concurrently against the same context: one test could wipe another test's data mid-wait.

### 5.2. When to Use `@DirtiesContext`?

Spring provides `@DirtiesContext` to mark a context as mutated in a way that **is no longer safe to reuse**:

```java
@DirtiesContext(methodMode = DirtiesContext.MethodMode.AFTER_METHOD)
@Test
void changesGlobalBeanConfiguration() {
    // Test intentionally mutates singleton state lacking a safe reset API.
}
```

That context is evicted from the cache and rebuilt when needed. **Do not apply `@DirtiesContext` to every test** because bootstrapping Spring Boot/Modulith, migrations, and infrastructure connections can be expensive.

More importantly: **`@DirtiesContext` is not a `TRUNCATE` database command**. Nor does it erase messages sent to a broker or state in external systems. Prefer targeted cleanup; `@DirtiesContext` is reserved for contexts that are truly dirtied.

## 6. `Scenario` Transactions Do Not Follow Test Rollback as Many Expect

This is the largest source of state leakage in database-backed module tests.

Spring Modulith specifies that `Scenario.publish(...)` and `Scenario.stimulate(...)` execute the stimulus in a **new transaction**, even when the test method already has a transaction. That ensures `@TransactionalEventListener` and `@ApplicationModuleListener` receive proper commit timing.

Consequence:

> **Data committed by the stimulus does not automatically roll back with JUnit's outer transaction.** Changes made by listeners running in separate transactions also require separate management.

Misleading example:

```java
@Transactional
@Test
void assumesEverythingRollsBack(Scenario scenario) {
    scenario.publish(new OrderPaid(orderId))
            .andWaitForStateChange(() -> shipmentQuery.findByOrderId(orderId))
            .andVerify(found -> assertThat(found).isPresent());
}
```

`@Transactional` on the test only manages the **test-managed transaction** per Spring TestContext rules, usually rolling back after the test. It **does not** undo commits that already occurred in the independent transaction of `Scenario` or a listener. The test above also only checks record existence, without verifying target status or cleanup.

### 6.1. Given May Be Invisible to Async Listeners

If fixtures are inserted inside an uncommitted test transaction, a listener running in another thread/transaction may read `Optional.empty()`:

```java
@Transactional
@Test
void fixtureMayBeInvisible(Scenario scenario) {
    orders.insert(new OrderRow(orderId, "PAID"));

    scenario.publish(new OrderPaid(orderId))
            .andWaitForEventOfType(ShipmentReady.class)
            .toArrive();
}
```

This is an **illustrative anti-pattern**; `orders` and `OrderRow` are hypothetical business types. Under normal isolation, the listener cannot see uncommitted rows and may fail or time out.

When a committed Given is required, create fixtures in an independent transaction before the stimulus:

```java
transactions.executeWithoutResult(tx ->
        orders.insert(new OrderRow(orderId, "PAID")));

scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentReady.class)
        .matching(e -> e.orderId().equals(orderId))
        .toArrive();
```

Note that `TransactionTemplate` with its default `REQUIRED` propagation can **join an enclosing transaction if one exists**. The snippet above assumes no outer `@Transactional`. If you must be inside a transaction, configure `REQUIRES_NEW` appropriately or structure setup to commit first. Afterward, clean up the committed fixture too.

## 7. Complete Example: Two Independent Tests Sharing the Shipping Module

The example below checks the same contract across **two separate tests**: after `OrderPaid(orderId)`, the listener creates a `READY` shipment record. The organization must guarantee both tests pass in **any execution order** and across repeated runs.

### 7.1. Test Dependency and Schema

Spring Modulith test starter (Maven):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Illustrative schema created by migrations:

```sql
CREATE TABLE shipments (
    order_id VARCHAR(36) PRIMARY KEY,
    status   VARCHAR(32) NOT NULL
);
```

In a real project, Spring Boot needs a datasource, JDBC/JPA, and an appropriate transaction manager. Test databases should be initialized from migrations so they never depend on local developer data.

### 7.2. Input Event — Public API of the Order Module

`com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

The event resides in the root package of `order` (public API under the default Spring Modulith module model). If the contract is placed in a subpackage, use an appropriate named interface/API declaration; avoid disallowed internal imports.

### 7.3. Shipping Read Model

`com/acme/shipping/ShipmentView.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShipmentView(UUID orderId, String status) {}
```

`com/acme/shipping/ShippingReadModel.java`:

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ShippingReadModel {

    private final JdbcTemplate jdbc;

    ShippingReadModel(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertReady(UUID orderId) {
        jdbc.update(
                "INSERT INTO shipments (order_id, status) VALUES (?, ?)",
                orderId.toString(), "READY");
    }

    Optional<ShipmentView> findByOrderId(UUID orderId) {
        List<ShipmentView> found = jdbc.query(
                "SELECT order_id, status FROM shipments WHERE order_id = ?",
                (rs, index) -> new ShipmentView(
                        UUID.fromString(rs.getString("order_id")),
                        rs.getString("status")),
                orderId.toString());

        return found.stream().findFirst();
    }

    void deleteByOrderId(UUID orderId) {
        jdbc.update(
                "DELETE FROM shipments WHERE order_id = ?",
                orderId.toString());
    }
}
```

`findByOrderId` returns `Optional.empty()` when no row exists yet. This works well with polling; each call reads the current state instead of holding an immutable pre-stimulus snapshot.

### 7.4. Async After-Commit Listener

`com/acme/shipping/ShippingHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ShippingReadModel shipments;

    ShippingHandler(ShippingReadModel shipments) {
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        shipments.insertReady(paid.orderId());
    }
}
```

`@ApplicationModuleListener` handles events after commit, asynchronously, and in a new transaction. Tests **must wait for observable DB state**, rather than assuming `publish` returning means the listener committed.

### 7.5. Test Class with Two Independent Methods

`src/test/java/com/acme/shipping/ShippingIsolationTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class ShippingIsolationTests {

    @Autowired ShippingReadModel shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void createsReadyShipmentForFirstIndependentOrder(Scenario scenario) {
        verifyReadyShipment(UUID.randomUUID(), scenario);
    }

    @Test
    void createsReadyShipmentForAnotherIndependentOrder(Scenario scenario) {
        verifyReadyShipment(UUID.randomUUID(), scenario);
    }

    private void verifyReadyShipment(UUID orderId, Scenario scenario) {

        // GIVEN: no pre-existing data for the current ID.
        assertThat(shipments.findByOrderId(orderId)).isEmpty();

        // WHEN: publish exactly one stimulus for the current ID.
        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() -> transactions.executeWithoutResult(tx ->
                        shipments.deleteByOrderId(orderId)))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> shipments.findByOrderId(orderId),
                        found -> found.isPresent()
                                && "READY".equals(
                                        found.orElseThrow().status()))
                .andVerify(found -> {
                    ShipmentView shipment = found.orElseThrow();
                    assertThat(shipment.orderId()).isEqualTo(orderId);
                    assertThat(shipment.status()).isEqualTo("READY");
                });
    }
}
```

**Why are these two tests independent?**

1. Each test receives its own `Scenario` parameter in its method, without storing the DSL in a `static` field.
2. Each test generates an independent `UUID.randomUUID()`, never reusing IDs or entities created by another test.
3. `assertThat(...).isEmpty()` verifies the **precondition for the current ID**, catching stale data or ID collisions early.
4. `Scenario.publish(...)` emits the input event **exactly once**.
5. The predicate waits until the record actually reaches `READY`, distinguishing "inserted" from "completed".
6. `andCleanup(...)` deletes only the record for **the current `orderId`**, inside an appropriate transaction.
7. Neither test depends on running before the other. You can reorder, repeat, or run a single test in isolation.

**Limitation:** the listener in this example writes to a single table, so querying `READY` is a strong enough signal to clean up after commit. If a handler performs additional async work **after** writing `READY`, switch to a stronger completion signal or wait for those tasks before cleanup. When multiple tables/foreign keys exist, cleanup must delete all side effects in proper order.

## 8. Cleanup Must Cover All Committed Data

`Scenario.andCleanup(...)` registers post-scenario cleanup, even when wait conditions or assertions fail. However, you must recognize three categories of data:

| Category | Example | Cleanup Suggestion |
| --- | --- | --- |
| **Committed Given** | `OrderRow` or `ProductRow` created before stimulus | `@AfterEach`, transactional cleanup helper, or database fixture reset |
| **Committed Stimulus** | `placeOrder` service saves order and emits event | `andCleanup(...)` using result/ID or post-test helper |
| **Committed Listener** | Shipment, stock reservation, projection, event publication entry | Wait for completion signal, then delete by aggregate ID or reset test DB |

Multi-table cleanup example:

```java
scenario.publish(new OrderPaid(orderId))
        .andCleanup(() -> transactions.executeWithoutResult(tx -> {
            shipmentItems.deleteByOrderId(orderId);
            shipments.deleteByOrderId(orderId);
            orders.deleteById(orderId);
        }))
        .andWaitForStateChange(
                () -> shipmentQuery.isReady(orderId))
        .andVerify(ready -> assertThat(ready).isTrue());
```

`shipmentItems`, `shipments`, `orders`, and `shipmentQuery` here are project-defined beans. Deletion order depends on foreign-key constraints; never wipe entire tables when tests run in parallel.

### 8.1. Ways Cleanup Itself Can Fail

- The listener had not committed yet when an outcome event appeared; cleanup deletes too early or hits locks.
- `DELETE` statements violate foreign keys due to wrong deletion order.
- Cleanup runs inside an outer transaction already marked rollback-only.
- Given fixtures were created **before Scenario**, yet an error occurred before registering `andCleanup`, so the helper never runs.
- The listener retries after cleanup, recreating deleted rows.

Resolution depends on scope: wait on a strong enough final state, use an appropriate `TransactionTemplate`, isolate test databases, or add `@AfterEach`/infrastructure resets.

### 8.2. Never Blindly Wipe the Event Publication Registry

If the application uses Spring Modulith's **Event Publication Registry**, publication records may be persisted in the database with completed/failed/pending statuses depending on version and config. They do not vanish automatically when a test method finishes.

In isolated tests, consider dedicated databases/schemas and controlled resets. Never truncate the entire publication table in an environment shared with other tests; doing so can erase retry state for still-running tasks.

## 9. Delayed Events and Parallel Tests: A Subtle Source of Interference

Suppose:

- Test A publishes `OrderPaid(A)` and waits for `ShipmentReady(A)`.
- Listener A is busy, so A's event arrives late.
- Test B starts while listener A is still running.
- Test B publishes `OrderPaid(B)`, and both events share the `ShipmentReady` class.

```mermaid
sequenceDiagram
    participant TA as Test A
    participant TB as Test B
    participant EA as Listener A
    participant EB as Listener B
    TA->>EA: OrderPaid(A)
    TA-->>TA: Timeout or test ends
    TB->>EB: OrderPaid(B)
    EA-->>TB: ShipmentReady(A) arrives while B is running
    Note over TB: If filtered only by type, B may falsely pass
    EB-->>TB: ShipmentReady(B) arrives later
```

`@ApplicationModuleTest` **does not automatically create a fresh executor/DB per test**. Spring contexts are cached by configuration, and already-scheduled tasks can continue running while another test executes.

Countermeasures:

1. **ID matchers**: `matchingMappedValue(ShipmentReady::orderId, orderId)`.
2. **Isolated data**: random IDs, uniquely named fixtures, no fixed keys like `orderId = 1`.
3. **Meaningful completion conditions**: when using a DB, wait for committed `READY` rather than a pre-commit event.
4. **Key-scoped cleanup**: never call `deleteAll()` on data shared with parallel tests.
5. **Do not parallelize by default** for tests touching global resources that cannot be isolated; consider JUnit's `@ResourceLock` for genuinely shared resources.
6. **Check threads/executors** and `spring.modulith.test.thread-bound-published-events` when event cross-talk occurs.

### `@ResourceLock` When a Resource Truly Cannot Be Isolated

For instance, two tests must mutate the same global configuration:

```java
@ResourceLock(value = "shared-carrier-stub",
              mode = ResourceAccessMode.READ_WRITE)
@Test
void usesSharedStub(Scenario scenario) {
    // Does not run concurrently with tests holding the same resource lock.
}
```

This is a **JUnit Jupiter** annotation, not Spring Modulith. Use the same lock name on all tests contending for that resource. Locks reduce concurrency, so prefer isolated fixtures/instances whenever possible.

**Note:** `@ResourceLock` only synchronizes tests honoring the same lock inside one test engine. It does not prevent external applications or separate CI processes from accessing a shared broker/DB.

## 10. Why `@DirtiesContext` Is Not the Default Solution

If a singleton bean holds state that cannot be reset, `@DirtiesContext` can rebuild the Spring context. However, it carries costs:

- Re-bootstraps the Spring context, bean creation, migrations, and infrastructure connections.
- Reduces TestContext cache efficiency.
- Can slow down the entire test suite significantly.
- **Does not** undo committed DB data or external side effects.
- Can introduce extra races if old async tasks are still running while the context shuts down.

Prioritize in order:

1. **Use stateless services** or appropriate scopes where production design allows.
2. **Use unique IDs**, resetting caches/fixtures by business key.
3. **Use cleanup** inside appropriate transactions.
4. **Use isolated test databases/schemas/containers** when all durable state must be reset.
5. **Only as a last resort**, mark `@DirtiesContext` when Spring singletons/context were genuinely mutated without a safe reset path.

A test that **passes alone but fails in the full suite** is a strong signal to check for state leakage. Still, failures can also stem from database migration ordering, CI timeouts, or config differences; never automatically blame every flaky test on context caching.

## 11. `@Transactional`, `TestTransaction`, and Fixtures: Getting Boundaries Right

Spring TestContext normally rolls back a `@Transactional` test's transaction after the method finishes. That is great for repository calls **participating in the same test-managed transaction**.

Yet there are three distinct boundaries:

1. **Test-managed transaction:** managed by Spring TestContext for `@Transactional` tests.
2. **Spring/application transaction:** opened by a service or `Scenario`, possibly using `REQUIRES_NEW`.
3. **Async listener transaction:** run by `@ApplicationModuleListener` after commit, typically on another thread.

They do not automatically merge into one overarching transaction.

When you intentionally want to commit the Given portion of a `@Transactional` test, Spring TestContext offers the `TestTransaction` API:

```java
// Illustrative only for tests actually running in a test-managed transaction.
orders.insert(new OrderRow(orderId, "PAID"));

TestTransaction.flagForCommit();
TestTransaction.end();

// From here on, Given is committed before publishing the event.
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentReady.class)
        .matching(e -> e.orderId().equals(orderId))
        .toArrive();
```

This requires importing `TestTransaction` and having a configured `PlatformTransactionManager`. After `end()`, the test-managed transaction ends; call `TestTransaction.start()` to reopen one if needed. Without an outer `@Transactional`, `TransactionTemplate` is simpler and clearer.

**Best practice:** decide explicitly *whether Given must commit*, then use as few nested transactions as possible. Never slap `@Transactional` onto a test out of habit when it must observe listeners running in other transactions.

## 12. Mocks, Clocks, Caches, and Non-Database State

Not all state leakage involves SQL.

### 12.1. Mocks Shared Through the Context

`@MockitoBean` (or the equivalent mock mechanism for your Spring Boot/Spring Framework version) replaces external module dependencies inside `@ApplicationModuleTest`. The test framework manages mock lifecycles, yet tests still need to:

- Never rely on **stubbing from another test**.
- Set up stubs inside the test itself or dedicated setup.
- Verify invocation counts scoped to the current test's `orderId`/arguments.
- Avoid sharing mutable mocks across parallel tests without an isolation strategy.

Mock only **external boundaries**; never mock the very listener or internal repository the scenario intends to verify, or tests will pass without running real business code.

### 12.2. Clocks and Time-Dependent Data

`Clock.systemUTC()` depends on real wall-clock time; tests near midnight or DST transitions can yield different results. If module logic depends on time, inject a controllable `Clock` in the test context. However, **mutating a mutable singleton Clock in test A** can affect test B if the context is cached. Prefer fixed clocks per context or controlled resets.

### 12.3. Static Fields and External Caches

A `static Map`, test Redis instance, filesystem paths, queues, or test HTTP stubs hold state **outside `Scenario`'s lifecycle and potentially outside the Spring context**. `@DirtiesContext` does not reset them. Use unique namespaces/keys or explicit resource resets.

### 12.4. Event Registry and Retries

With `@ApplicationModuleListener`, events can be resubmitted when the application uses the Event Publication Registry and retry/recovery mechanisms. A listener from test A could create side effects after test A finishes if processing isn't isolated.

Use idempotent business keys, unique constraints, and dedicated recovery tests. `Scenario.toArrive()` normally asserts **at least one** matching event, not that no retries remain or effects occurred exactly once.

## 13. State Leakage Diagnostic Table

| Symptom | Potentially Leaking State | How to Verify | Fix Direction |
| --- | --- | --- | --- |
| Test B passes even with listener disabled. | Delayed event from A or global map still has `READY`. | Filter by ID; inspect event payload and bean state. | Unique IDs, proper wait criteria, map cleanup. |
| Test A passes, B hits duplicate key. | Database still holds row with fixed key. | Query `order_id` before B. | Unique UUIDs, delete by ID, isolated test database. |
| Passes alone, fails in full suite. | Context cache, DB fixtures, static cache, or executor. | Reorder tests, run repeatedly, enable targeted logs. | Reduce shared state, clean up, control parallelism. |
| DB still has shipment after `@Transactional` test. | `Scenario`/listener committed separate transactions. | Inspect propagation and query DB after test. | `andCleanup(...)` or DB reset. |
| Listener cannot find Given. | Given uncommitted in test-managed transaction. | Read Given from a separate transaction. | Commit fixtures before stimulus. |
| State test times out though DB has `READY`. | Supplier holds a snapshot/cached value. | Log query per poll, inspect isolation. | Re-query in a fresh supplier with proper transaction. |
| Test B observes singleton value from A. | Spring context was reused. | Log bean identity or inspect state before B. | Reset bean by key; `@DirtiesContext` when unavoidable. |
| Cleanup causes another parallel test to fail. | Overly broad cleanup, `deleteAll()`. | Run suite in parallel, trace deleted keys. | Key-scoped cleanup, test isolation, or locks. |
| Event test passes yet DB is uncommitted. | Listener emitted event before commit. | Inspect transactions and query DB independently. | Wait for durable post-commit state. |
| Enabling thread-bound drops async events. | Listener uses a pre-created thread pool, not a descendant thread. | Check thread creation and property config. | Keep ID matchers; verify config changes carefully. |

## 14. CI Quality Gate Needs Scope-Aware State Control

A Spring Modulith pipeline should include both **architectural checks** and **behavioral checks**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is your project's Spring Boot application class. `ApplicationModules.verify()` detects internal package accesses, cyclic dependencies, and violated module constraints. It cannot detect DB data leaking between tests.

Conversely, `Scenario` proves behavior given stimuli and wait conditions, yet does not automatically detect invalid internal imports.

**Quality gate recommendations:**

- Run tests via `./mvnw test` or `./gradlew test`, per build tool.
- Validate tests via **a full-suite run**, not just running tests individually.
- Test repeatable runs and parallel execution **when infrastructure and fixtures are designed to support it**.
- Use explicit migrations/test databases; consider Testcontainers to match production engines closely.
- Use unique `UUID`/business keys instead of hardcoded fixed IDs.
- For async listeners, wait for business-meaningful final conditions instead of fixed `Thread.sleep`.
- Clean up by key, removing both committed Given data and committed side effects.
- Enable `@DirtiesContext` only on tests that genuinely dirty the context.
- Log correlation IDs and listener error details to diagnose timeouts.
- Never mask flaky tests by raising timeouts indefinitely or retrying builds until green.

### Checklist for Distinguishing Scopes

- [ ] Explicitly understand the scope of `Scenario` and `PublishedEvents` per method.
- [ ] Do not reuse DSL objects or mutable `static` fixtures across tests.
- [ ] Aware that contexts can be cached and singletons do not auto-reset.
- [ ] Each test has an independent `orderId`; event matchers filter by that exact ID.
- [ ] Given data needed by listeners commits before the stimulus.
- [ ] Know which transactions commit and why JUnit rollback is insufficient.
- [ ] Have `andCleanup(...)` or an appropriately scoped DB/test-container reset strategy.
- [ ] State query supplier reads fresh data, and predicate checks target state.
- [ ] Async tasks cannot mutate data after cleanup finishes, or isolation prevents interference.
- [ ] If tests run in parallel, avoid global cleanup on shared resources.
- [ ] `thread-bound-published-events` setting is chosen based on actual executor behavior.
- [ ] Run `ApplicationModules.verify()` alongside behavioral tests.

## 15. Practice Exercises

Use the `shipping` module and test from section 7.

1. **Two tests sharing a key:** Replace `UUID.randomUUID()` with `UUID.fromString("00000000-0000-0000-0000-000000000001")` in both methods and remove cleanup. Predict which test fails on the first run and on repeated suite runs.
2. **Leaking singleton:** Write an `InMemoryShipmentView` storing `Map<UUID,String>` and have test A record `READY` without cleaning up. Explain why test B sees A's state even though JUnit creates a new test class instance.
3. **Illusory rollback:** Annotate the shipping test class with `@Transactional`. Explain why rows created by `@ApplicationModuleListener` can still persist after the test.
4. **Uncommitted Given:** The listener reads the `orders` table after commit, while Given inserts inside JUnit's transaction. Replace this with committed fixture setup so the listener sees it.
5. **Delayed event:** Test A produces `ShipmentReady(A)` late while test B waits for `ShipmentReady(B)`. Write a matcher so B cannot falsely pass from A.
6. **Key-scoped cleanup:** Write `andCleanup(...)` deleting shipment, reservation, and order rows for a specific `orderId` in foreign-key order.
7. **DirtiesContext:** Analyze when `@DirtiesContext` is needed and why it does not erase committed DB records or Kafka messages.
8. **Thread-bound:** Under a listener using a pre-existing thread pool, how might enabling `spring.modulith.test.thread-bound-published-events=true` affect event-waiting tests? Why are correlation IDs still necessary?
9. **State predicate:** A query returns `Optional.of(ShipmentView(orderId, "PENDING"))`. Why is `andWaitForStateChange(supplier)` insufficient to wait for `READY`?
10. **Parallelism:** Two tests both call `deleteAll()` inside `@AfterEach` on a shared database. Point out the race condition and propose a safer design.
11. **Event registry:** When a listener retries after a timeout, explain how test A's data might reappear even after cleanup ran; propose completion criteria or database isolation.
12. **CI and architecture:** Module `shipping` imports `com.acme.order.internal.OrderRepositoryImpl`. `Scenario` tests may still pass, yet which check catches the architectural violation?

**Answer hints:** (1) duplicate key or order-dependent false positive; (2) singleton belongs to the context cache; (3) Scenario and listener commit in separate transactions; (4) commit Given before stimulus; (5) `matchingMappedValue(ShipmentReady::orderId, orderId)`; (6) cleanup by aggregate ID and FK order; (7) refreshes only the Spring context; (8) pool threads may sit outside the test's thread hierarchy; (9) requires `status == READY` predicate; (10) avoid full-table cleanup, use unique IDs/namespaces; (11) wait for real completion and ensure idempotency; (12) `ApplicationModules.verify()`.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `Scenario`, new transactions, cleanup, `@ApplicationModuleTest`, and bootstrap modes.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `PublishedEvents`, `@ApplicationModuleListener`, and Event Publication Registry.
- [Spring Modulith — Appendix / Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): `spring.modulith.test.thread-bound-published-events` and test options.
- [Spring Modulith — Scenario API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `publish` and `stimulate`.
- [Spring Modulith — Scenario.When API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andWaitForStateChange`, `andWaitForEventOfType`, and `andCleanup`.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context caching and singleton bean reuse.
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): test rollback, transaction propagation, and `TestTransaction`.
- [Spring Framework — @DirtiesContext](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html): refreshing a mutated context.
- [JUnit Jupiter — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution): `@ResourceLock` and mechanisms protecting shared resources.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` enforcing module boundaries.
