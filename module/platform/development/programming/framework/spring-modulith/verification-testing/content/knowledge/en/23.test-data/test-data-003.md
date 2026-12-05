# Minimal Data for a Scenario

> **Chapter:** Test data  
> **Learning Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verify Spring Modulith architectural boundaries with `ApplicationModules` and inter-module dependency rules; practice `@ApplicationModuleTest`, events, databases, integration tests, and CI quality gates.

## 1. Why Does More Test Data Sometimes Make a Test Less Reliable?

A developer writes a test "place an order when stock is available", yet the `Given` section creates 10 customers, 30 products, multiple warehouses, promo codes, payment histories, and five old orders. The test fails because an unrelated promotion record expired. Whoever fixes it has to investigate irrelevant data before realizing the scenario really only needed **one valid command and one "in stock" response from the `inventory` module**.

Conversely, another test "return only active orders" prepares **only a single active order**. A broken implementation — returning every order without filtering by status — still PASSES the test. The data here is small, yet **insufficient to distinguish correct behavior from broken behavior**.

Therefore, "minimal" does not mean **always the fewest records possible**. The goal is **the smallest dataset sufficient to reproduce the business condition, trigger the branch under test, and distinguish the right result from plausible bugs**.

After this lesson, you will:

1. Turn a test requirement into a `Given–When–Then` scenario with minimal yet sufficient input data.
2. Decide when you need **0, 1, 2, or more** objects/rows/events based on assertions and risk.
3. Design builders/fixtures with meaningful defaults without dragging in data and dependencies from other modules.
4. Choose tailored test data for unit tests, `@ApplicationModuleTest`, event tests, database tests, and integration tests.
5. Control IDs, clocks, transactions, cleanup, and test isolation so results are reproducible between local runs and CI.
6. Keep structural verification via `ApplicationModules.verify()` independent of business data, while ensuring quality gates catch both architectural mistakes and behavioral regressions.

## 2. Defining "Minimal Sufficient Data"

A test dataset is **minimal sufficient** when it satisfies all four conditions simultaneously:

| Condition | Question | Consequence |
| --- | --- | --- |
| **Sufficient to execute** | Are any entities, required fields, foreign-key links, or collaborator beans missing? | Does not FAIL due to incomplete setup data |
| **Invariant-valid** | Are statuses, quantities, timestamps, and relationships valid in the domain? | Test exercises feasible situations, unless intentionally testing invalid data |
| **Sufficiently discriminating** | If the implementation fails in a likely way, will the assertion catch it? | No false PASS caused by overly simplistic data |
| **Noise-free** | Would removing an unrelated record/field/setup rob the test of value? | Reduces causes of out-of-scope failures |

You can think of it as a formula:

```text
Minimal sufficient data = data required for valid preconditions
                        + contrast data to distinguish behavior
                        + data mandated by real infrastructure
                        - any fixture that serves no assertion
```

This is a **design principle**, not a row-counting formula. Sometimes a database test needs two rows to be meaningful; a concurrency test may even need two transactions and explicit synchronization.

### 2.1. "Sufficient" Is Determined by the Assertion, Not Fixture Size

Examples:

- **Testing lookup by exact ID:** one row with the matching ID may suffice for the happy path; pair it with a separate "ID not found" case using an empty table or a different ID.
- **Testing status filtering:** at least two rows with different statuses catch code missing `WHERE status = ...`.
- **Testing customer isolation:** two customers/tenants with lookalike data catch missing partition predicates.
- **Testing unique constraints:** one existing row plus a colliding insert triggers the conflict meaningfully.
- **Testing event publication:** one service call paired with observing the event it emits suffices for the happy path; building an event yourself and asserting on that same object does not test the publisher.
- **Testing static architecture:** zero business rows needed — only classes, module metadata, and a JUnit test calling `verify()`.

## 3. Scenario Card: Write the Goal Before Creating Data

Before initializing fixtures, jot down a brief "scenario card":

```text
ID: ORD-PLACE-001
Goal: A valid order placement request creates exactly one placed order.
Given:
  - orderId = fixed UUID for the test
  - sku = SKU-001, quantity = 2
  - inventory.StockQuery.available("SKU-001", 2) returns true
  - orders store has no record with a duplicate ID
When:
  - Call OrderPlacementService.place(command)
Then:
  - Store receives exactly one Order in PLACED state
  - One OrderPlaced event is published with matching orderId/SKU/quantity
Not needed:
  - Payment, shipping, coupon, other tenants, or full product catalog data
```

Each section plays a distinct role:

| Section | What must be explicit |
| --- | --- |
| `Given` | Minimal state and collaborators to reach the behavior under test |
| `When` | A single action invoked through the appropriate API/module |
| `Then` | Observable outcomes capable of distinguishing right from wrong |
| `Not needed` | Data/infrastructure that can be omitted without weakening assertions |
| `Boundary owner` | Which module owns state; which module only supplies an API response |

**Avoid two common pitfalls:** putting the expected outcome into `Given` (pre-creating a `PLACED` order and "testing placement"), or preparing dozens of records "to look like production" even though the scenario never uses them.

### 3.1. A Diagram for Classifying Inputs

```mermaid
flowchart LR
    SC["One scenario"] --> G["Minimal Given"]
    G --> CMD["Valid command/input"]
    G --> STATE["State of module under test"]
    G --> DEP["External module contract"]
    CMD --> ACT["When: invoke real behavior"]
    STATE --> ACT
    DEP --> ACT
    ACT --> OUT["Then: state/output/event"]
    OUT --> DIFF["Distinguishes broken implementation?"]
    DIFF -->|"No"| ADD["Add targeted contrast data"]
    DIFF -->|"Yes"| KEEP["Keep fixture lean, isolated"]
```

## 4. Boundary Between `orders` and `inventory` Data

Example system layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── PlaceOrderCommand.java
│   ├── Order.java
│   ├── OrderPlaced.java
│   └── OrderPlacementService.java
└── inventory/
    ├── StockQuery.java
    └── internal/
        └── StockJpaRepository.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/
    ├── OrderScenarioFixtures.java
    ├── OrderPlacementServiceTest.java
    └── OrderModuleTest.java
```

Under Spring Modulith's default conventions, `orders` and `inventory` are direct application modules beneath the root package. `orders` is allowed to use the `inventory.StockQuery` API if dependency policy permits; it should not directly import repositories inside `inventory.internal` merely to prepare fixtures.

**Data ownership rule:** an `orders` scenario testing stock lookup uses responses from `StockQuery`; it does not insert 20 rows into `inventory`'s internal database. If the goal is to test real integration between the two modules, the test must deliberately set up each module's state via APIs, fixtures owned by the respective module, or dedicated test infrastructure.

| Test level | `inventory` data setup inside `orders` tests |
| --- | --- |
| Service unit test | A fake `StockQuery` returning true/false by input |
| `@ApplicationModuleTest` for `orders` | Test-only `StockQuery` bean; no inventory repository needed |
| Cross-module integration | Real stock state sufficient to satisfy/exhaust a reservation, with transactions and cleanup |
| Structural verification | No stock seeding required; analyzes dependencies between classes/modules |

## 5. A Small Production Model to Illustrate Scenarios

The examples below intentionally keep the domain **just small enough** to focus on test data. In a real system, the domain would add persistence mappings, transactions, payment, and idempotency.

In the `inventory` module, published API:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

In the `orders` module, command and event:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String sku, int quantity
) {}
```

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId, String sku, int quantity
) {}
```

Minimal state aggregate:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;

public record Order(UUID id, String sku, int quantity, OrderStatus status) {

    public Order {
        Objects.requireNonNull(id, "id");
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        Objects.requireNonNull(status, "status");
    }
}
```

```java
package com.example.shop.orders;

public enum OrderStatus {
    PLACED, CANCELLED
}
```

An order storage port owned by `orders`:

```java
package com.example.shop.orders;

interface OrderStore {
    void save(Order order);
}
```

Service coordinating modules through the API:

```java
package com.example.shop.orders;

import java.util.Objects;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final StockQuery stock;
    private final OrderStore orders;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(StockQuery stock, OrderStore orders,
                                 ApplicationEventPublisher events) {
        this.stock = stock;
        this.orders = orders;
        this.events = events;
    }

    public Order place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");
        if (command.orderId() == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order command");
        }

        if (!stock.available(command.sku(), command.quantity())) {
            throw new IllegalStateException("Out of stock");
        }

        Order placed = new Order(command.orderId(),
                command.sku(), command.quantity(), OrderStatus.PLACED);
        orders.save(placed);
        events.publishEvent(new OrderPlaced(
                placed.id(), placed.sku(), placed.quantity()));
        return placed;
    }
}
```

This service solely illustrates **inputs, data setup, and observable side effects**. It does not yet handle duplicate order IDs, transaction atomicity between save and publish, concurrent stock changes, or event delivery guarantees. Those rules require dedicated scenarios and design; never assume basic examples already test them.

## 6. Creating a Small, Meaningful Command Fixture

In `src/test/java/com/example/shop/orders/OrderScenarioFixtures.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

final class OrderScenarioFixtures {

    static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");

    private OrderScenarioFixtures() {}

    static PlaceOrderCommand validCommand() {
        return new PlaceOrderCommand(ORDER_ID, "SKU-001", 2);
    }

    static PlaceOrderCommand withQuantity(int quantity) {
        return new PlaceOrderCommand(ORDER_ID, "SKU-001", quantity);
    }
}
```

Why only two factory methods?

- `validCommand()` represents the most common **happy path**.
- `withQuantity(...)` makes the single variation needed for quantity boundary cases.
- Does not pre-build Customer, Product, Coupon, Warehouse, or Payment when the service only needs `orderId`, `sku`, and `quantity`.
- Does not place fixtures in `src/main/java`; this is **test-only code**.
- Returns a fresh record on every call; avoids sharing mutable objects across tests.

A fixed ID keeps unit tests readable and reproducible. When the same fixture is written to a shared database by multiple tests, give each case a distinct ID or use appropriate isolation/cleanup.

### 6.1. Do Not Confuse Default Data with Data "Right for Every Test"

`validCommand()` is a **starting point**, not a "super-fixture" sufficient for every scenario. If a test involves multiple warehouses, multiple customers, or replayed requests, it must add the exact relevant inputs. A clean way to scale is adding factory methods named after **business intent** rather than adding 20 meaningless configuration fields to every test.

For example, if a test checks stock for a different SKU, construct a dedicated command with `sku = "SKU-OUT"`. Do not change the global default SKU just to serve one negative case.

## 7. Unit Test Scenarios: 0 Records Can Be Enough

Testing the service needs no DB when only verifying out-of-stock rejection. Minimal state:

- One valid command.
- One fake `StockQuery` returning false.
- One fake store recording `save` calls.
- One fake event publisher recording published events.
- **0** database records and **0** Spring context beans.

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import com.example.shop.inventory.StockQuery;

class OrderPlacementServiceTest {

    @Test
    void outOfStockDoesNotPersistOrPublish() {
        StockQuery noStock = (sku, quantity) -> false;
        List<Order> saved = new ArrayList<>();
        OrderStore store = saved::add;
        List<Object> published = new ArrayList<>();
        ApplicationEventPublisher publisher = published::add;

        OrderPlacementService service =
                new OrderPlacementService(noStock, store, publisher);

        assertThrows(IllegalStateException.class,
                () -> service.place(OrderScenarioFixtures.validCommand()));

        assertTrue(saved.isEmpty());
        assertTrue(published.isEmpty());
    }
}
```

**What must be verified:** not just the exception, but **no persistence** and **no event published**. Adding a fake inventory table or several old orders would add zero strength to this test's assertions.

### 7.1. Invalid Command: No Need to Even Query Another Module

Keep a recording fake:

```java
@Test
void zeroQuantityIsRejectedBeforeStockLookup() {
    List<String> lookedUp = new ArrayList<>();
    StockQuery stock = (sku, quantity) -> {
        lookedUp.add(sku);
        return true;
    };
    List<Order> saved = new ArrayList<>();
    List<Object> published = new ArrayList<>();
    OrderPlacementService service = new OrderPlacementService(
            stock, saved::add, published::add);

    assertThrows(IllegalArgumentException.class,
            () -> service.place(OrderScenarioFixtures.withQuantity(0)));
    assertTrue(lookedUp.isEmpty());
    assertTrue(saved.isEmpty());
    assertTrue(published.isEmpty());
}
```

This is **an additional test method inside `OrderPlacementServiceTest`**; imports and package remain as in the prior example. The dataset has zero persisted orders: the goal is to verify validation blocks invalid commands before any side effects.

### 7.2. Happy Path: One Command + One Response Suffices

```java
@Test
void oneValidCommandProducesOneOrderAndOneEvent() {
    StockQuery hasStock = (sku, quantity) -> true;
    List<Order> saved = new ArrayList<>();
    List<Object> published = new ArrayList<>();
    OrderPlacementService service = new OrderPlacementService(
            hasStock, saved::add, published::add);

    PlaceOrderCommand command = OrderScenarioFixtures.validCommand();
    Order result = service.place(command);

    assertEquals(OrderStatus.PLACED, result.status());
    assertEquals(1, saved.size());
    assertSame(result, saved.get(0));
    assertEquals(1, published.size());
    OrderPlaced event = assertInstanceOf(
            OrderPlaced.class, published.get(0));
    assertEquals(command.orderId(), event.orderId());
    assertEquals(command.sku(), event.sku());
    assertEquals(command.quantity(), event.quantity());
}
```

**Why is this enough?** Assertions check final state, save count, and event data emitted by the real service. Nothing in the test's business requirement needs customer records, invoices, shipping addresses, or stock caches.

**Limitation:** this test does not check real transactions or a real database. `orders.save` in a unit test is a spy, so it cannot prove data committed or that the event reached another module's listener.

## 8. A Scenario Needing Two Rows — Because One Row Causes a False Positive

Suppose the `orders` module needs a query: "return placed orders, excluding cancelled orders".

A test with **only a `PLACED` order**:

```text
Given: [Order A (PLACED)]
When:  findPlacedOrders()
Then:  [Order A]
```

A buggy implementation `SELECT * FROM customer_orders` still PASSES because every existing order happens to be `PLACED`. To **catch a missing filter predicate**, you need at least one contrast row:

```text
Given: [Order A (PLACED), Order B (CANCELLED)]
When:  findPlacedOrders()
Then:  [Order A] and does not contain Order B
```

From this follows a rule: **for filtering, sorting, tenant isolation, uniqueness, or exclusion logic, test data usually needs at least one "should be included" element and one "should be excluded" element.**

### 8.1. Minimal SQL Dataset to Test Filtering

Suppose the application migration defines a `customer_orders` table with columns `id`, `sku`, `quantity`, and `status`. Illustrative SQL fixture:

```sql
INSERT INTO customer_orders(id, sku, quantity, status)
VALUES
  ('11111111-1111-1111-1111-111111111111', 'SKU-001', 2, 'PLACED'),
  ('22222222-2222-2222-2222-222222222222', 'SKU-002', 1, 'CANCELLED');
```

These two rows are sufficient to **distinguish a status-filtered query from an unfiltered one**. They do not represent full production data. A real project must include required columns, foreign keys, and appropriate migrations.

### 8.2. Persistence Test Using Two Intentional Rows

Assume the project has a `DataSource`, Spring JDBC, and a migration creating the table. First, here is the **production code** containing the query logic under test, at `src/main/java/com/example/shop/orders/PlacedOrderQuery.java`:

```java
package com.example.shop.orders;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class PlacedOrderQuery {

    private final JdbcTemplate jdbc;

    PlacedOrderQuery(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<UUID> findPlacedIds() {
        return jdbc.query(
            "SELECT id FROM customer_orders WHERE status = ? ORDER BY id",
            (rs, rowNum) -> rs.getObject("id", UUID.class),
            "PLACED"
        );
    }
}
```

Then the test **calls the production method itself** instead of writing its own status-filtering SQL inside the test:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.jdbc.Sql;

@ApplicationModuleTest
@Sql(scripts = "/test-data/orders/two-orders.sql",
     executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
@Sql(scripts = "/test-data/orders/cleanup.sql",
     executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
class PlacedOrderQueryModuleTest {

    @Autowired
    PlacedOrderQuery query;

    @Test
    void returnsOnlyPlacedOrders() {
        List<UUID> ids = query.findPlacedIds();

        assertEquals(List.of(UUID.fromString(
            "11111111-1111-1111-1111-111111111111")), ids);
    }
}
```

**Why are two rows enough?** If a developer accidentally drops `WHERE status = ?` in `PlacedOrderQuery`, the `CANCELLED` row shows up in the result and the assertion FAILS. With only a single `PLACED` row, that bug could slip past.

This example uses `UUID` and JDBC `UUID.class` retrieval; it suits databases/drivers supporting UUID columns (such as PostgreSQL). Projects using other ID types must adjust the mapping. The test runs only when the Spring context is configured with JDBC, DataSource, and migrations. If the goal is solely testing the query, an appropriate slice/integration test may be used instead of `@ApplicationModuleTest`.

### 8.3. Never Rewrite Production Logic Inside the Assertion

An anti-pattern is having the test run `SELECT ... WHERE status = 'PLACED'` itself and compare results, while **never calling** `PlacedOrderQuery.findPlacedIds()`. That only proves the SQL written inside the test is valid, not that production code filters properly. Put contrast data in `Given`, invoke the real method in `When`, and assert results in `Then`.

## 9. When a Scenario Genuinely Needs More Than Two Records

Do not impose a rigid rule like "every test uses only one row". Ask which bug you want to catch:

| Scenario | Minimal meaningful dataset | Reason |
| --- | --- | --- |
| Empty result | **0** matching rows | Verifies empty-set handling without phantom data |
| Lookup existing ID | **1** row with matching ID | Verifies mapping/lookup happy path |
| ID not found | **0** rows or one row with a different ID | Catches wrong-row returns |
| Filter `PLACED` | **2** rows: PLACED and CANCELLED | Catches missing filter condition |
| Tenant isolation | **2** rows with identical attributes but different tenants | Catches missing tenant predicate |
| Ascending sort | **2** rows deliberately inserted in reverse order | Catches missing sorting |
| Multi-page pagination | At least `pageSize + 1` rows | Catches page boundaries and dropped rows |
| Unique constraint | One existing keyed row + duplicate insert | Triggers conflict |
| Aggregate sum/count | Enough rows that the result cannot be hardcoded from a single element | Distinguishes aggregation from returning one item |
| Event duplicate | Two deliveries of the same event ID | Verifies idempotency per contract |
| Event ordering | At least **2** events with distinct sequences | Verifies ordering if required by domain |
| Concurrency | At least two competing operations/transactions | Tests isolation/locking, not merely row count |

For instance, when testing a page size of 10, **11 rows** is far more meaningful than 1 row; yet when testing "no orders exist", adding 11 rows only adds noise. Size fixtures around **behavioral boundaries**, not a fixed arbitrary number.

## 10. `@ApplicationModuleTest`: Minimal Data and Minimal Spring Context

The unit tests in Section 7 test the service directly. When verifying Spring bean wiring and event publication within the `orders` module scope, use `@ApplicationModuleTest`. There is no need to start `inventory`'s database if `orders` only depends on `StockQuery`.

### 10.1. Test Configuration for a Single Scenario

In `src/test/java/com/example/shop/orders/OrderScenarioConfig.java`:

```java
package com.example.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import com.example.shop.inventory.StockQuery;

@TestConfiguration(proxyBeanMethods = false)
class OrderScenarioConfig {

    @Bean
    @Primary
    StockQuery stockQuery() {
        return (sku, quantity) ->
            "SKU-001".equals(sku) && quantity <= 3;
    }

    @Bean
    @Primary
    OrderStore orderStore() {
        // This module test focuses on returned state and events.
        return order -> {};
    }
}
```

The stub encodes **a single rule**: SKU-001 is available up to 3 units. It does not set up dozens of products, prices, and warehouses because the scenario does not need them. If the Spring context already has multiple beans of the same type or uses a different replacement mechanism, adjust `@Primary`/test configuration to fit the real project; never put stubs in production code.

### 10.2. Using `PublishedEvents` to Assert Real Events

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderScenarioConfig.class)
class OrderModuleTest {

    @Autowired
    OrderPlacementService service;

    @Test
    void publishesAnEventMatchingThisCommand(PublishedEvents events) {
        PlaceOrderCommand command = OrderScenarioFixtures.validCommand();

        Order order = service.place(command);

        assertThat(order.status()).isEqualTo(OrderStatus.PLACED);
        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(command.orderId());
                    assertThat(event.sku()).isEqualTo(command.sku());
                    assertThat(event.quantity()).isEqualTo(command.quantity());
                });
    }
}
```

The `anySatisfy(...)` assertion in the example proves **at least one matching event exists**. If the contract requires *exactly one* event, the test must additionally assert the count of published `OrderPlaced` events using the count/iterator API compatible with the project's Spring Modulith version. Do not infer "exactly one" from `anySatisfy` alone.

The goal of this test is **module context + publishing behavior**. It does not prove an external module's listener processed the event or that data actually committed. For that scenario, add an integration test at the appropriate level.

### 10.3. One Scenario Should Not Receive 30 Fake Test Beans

If the real application injects many dependencies, minimal fixtures do not mean bypassing Spring's need to wire beans. They mean providing only **the beans required to build the context and the behaviors that need control for the scenario**, without dumping useless configuration or booting the entire application when only the `orders` module is needed.

## 11. Event Testing: One Event or Two Events?

Suppose the `billing` module listens to `OrderPlaced`. Different test types require different datasets:

| Goal | Minimal event fixture | Outcome to observe |
| --- | --- | --- |
| Producer publishes event | Do not manually construct the event; invoke command through service | Real event emitted with right payload |
| Consumer processes one event | **1** valid event | Listener side effect is accurate |
| Idempotent consumer | **2 deliveries of the same event ID** | Side effect applied only per idempotency contract |
| Consumer distinguishes event types | Accepted event + unrelated event to ignore | Does not misprocess wrong type |
| Out-of-order handling | At least **2** events with versions/sequences | Processed per the system's version/sequence strategy |

An event fixture can be simple:

```java
package com.example.shop.orders;

final class OrderEventFixtures {

    private OrderEventFixtures() {}

    static OrderPlaced placed() {
        PlaceOrderCommand command = OrderScenarioFixtures.validCommand();
        return new OrderPlaced(
                command.orderId(), command.sku(), command.quantity());
    }
}
```

A producer test must never **call `OrderEventFixtures.placed()` and then assert on that created object**; it must invoke the real publisher. A consumer test can use an event fixture to supply input directly. The two test directions are distinct and do not substitute for each other.

### 11.1. Asynchronous Execution and Transaction Boundaries

In applications using `@ApplicationModuleListener` or asynchronous delivery, "publish then sleep 100 ms" tests are routinely flaky. Use observable completion conditions (state records, event markers, latches, or appropriate test utilities) with a sensible timeout. Distinguish clearly between:

- Event **published** in the source module.
- Listener **received** the event.
- Listener's side effect/database transaction **committed**.

An event fixture with a valid payload does not by itself guarantee all three steps.

## 12. Minimal Dataset for Database Integration Tests

Database tests should add only the rows, schemas, and real dependencies the condition requires. However, **minimal does not mean skipping migrations or constraints**. If a test aims to verify mappings, foreign keys, transactions, or PostgreSQL queries, the database/test infrastructure must reflect that behavior.

### 12.1. Scoped Setup and Cleanup

The filter test example in Section 8 has two rows:

```text
src/test/resources/
└── test-data/orders/
    ├── two-orders.sql
    └── cleanup.sql
```

`two-orders.sql` contains only two orders in distinct states. `cleanup.sql` should delete **only the exact IDs created by the test**, avoiding `DELETE FROM customer_orders` that wipes shared data used by other tests running in parallel.

```sql
DELETE FROM customer_orders
WHERE id IN (
  '11111111-1111-1111-1111-111111111111',
  '22222222-2222-2222-2222-222222222222'
);
```

When running parallel tests against the same database, two tests reusing the same ID can still collide even with cleanup. Use transaction isolation, separate schemas, separate containers, or non-colliding IDs; pick the mechanism matching the test scope.

### 12.2. Never Let Fixtures Bypass Domain Invariants

When production enforces the state machine `DRAFT → PLACED → CANCELLED` and requires a timestamp for `PLACED`, an SQL fixture with `status = PLACED` and missing `placed_at` is an impossible state. A happy-path integration test should create records compliant with both schema and invariants, via domain/repository code or intentional SQL.

Only use invariant-breaking fixtures when testing:

- Validators detecting corrupt legacy data.
- Migrations repairing invalid records.
- Constraints rejecting invalid inserts.

Such cases need **distinct test names** and rejection/repair assertions; never mix them with standard fixtures.

### 12.3. Measure Effectiveness by the Bug You Want to Catch

For `findPlacedOrders`, two rows suffice because they separate filtered from unfiltered queries. For foreign-key tests, you need a parent row or a missing key depending on the case. For optimistic locking tests, you must create real version contention across multiple transactions; simply seeding dozens of rows without contention still fails to test locking.

## 13. Identifiers and Time: Keeping Data Small Yet Reproducible

Even a lean fixture set can be flaky if IDs collide or outcomes depend on system clock time.

### 13.1. Fixed IDs for Unit Tests, Unique IDs for Parallel Integration

- Isolated unit tests: a fixed UUID like `1111...` keeps assertions and logs easy to read.
- Parallel DB tests: give each test its own ID or dedicated database/schema.
- Replay/idempotency scenarios: **intentionally reuse the same ID** across two requests to trigger the duplicate condition; random IDs would defeat the test.

### 13.2. Fixed Time by Use Case

If the domain uses order creation time or expiration, inject `Clock` and use `Clock.fixed(...)` in tests:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-01T09:00:00Z"),
        ZoneOffset.UTC);
```

This beats generating 15 random timestamps because assertions can state exact boundaries for `issuedAt`, `expiresAt`, or `cancelledAt`. If time zones are the target under test, use at least two meaningful zones with explicit expected results rather than relying on the runner's default time zone.

### 13.3. Data Minimization Is Also a Security Requirement

Never pull production dumps or real customer information into tests just to get a "realistic" dataset. Use synthetic or properly anonymized data per policy, in small quantities, with only necessary fields. Secrets, real shipping addresses, tokens, and personal accounts have no place in repository fixtures.

## 14. A Checklist for Trimming Fixtures Before PR Review

When a test sets up lots of data, apply this process:

1. **Underline the most important assertion.** What bug is the test meant to catch?
2. List **the fields/records/beans actually touched** on the path to that assertion.
3. Identify **mandatory invariants and relationships**: foreign keys, statuses, quantities, authorization.
4. Remove one extra fixture and re-run: if assertions retain their discriminating power, drop it.
5. Try a **counterexample**: would a plausible buggy implementation make the test FAIL? If not, add exactly one contrast case.
6. Check which module owns each piece of state; never call another module's internal repository merely for convenience.
7. Verify cleanup/idempotency if the test writes to a DB or emits events.
8. Keep the test readable: looking at `Given` alone should reveal what state the scenario constructs.

For example, suppose a filter test currently uses 20 rows. If the goal is merely excluding `CANCELLED` orders, trim it down to 1 `PLACED` + 1 `CANCELLED` while keeping the "only A" assertion. If the goal is multi-page pagination, you cannot trim to 2 rows; you need `pageSize + 1` or enough rows to hit page boundaries.

### Symptom Matrix

| Symptom | Issue | Remedy |
| --- | --- | --- |
| Test PASSES with a single `PLACED` row even when query lacks `WHERE` | Dataset has no contrast | Add a `CANCELLED` row |
| Cancellation test pre-creates `CANCELLED` | `Given` is already the `Then` state | Create `PLACED` then invoke cancel behavior |
| Order placement test prepares unused payment/shipping/coupon data | Noise and coupling | Remove setup outside the code path under test |
| Unit test boots Spring context/DB just to validate quantity | Wrong test level | Use plain constructor/service + stub |
| `orders` test writes directly into `inventory.internal` | Violates module ownership | Use `StockQuery` or an integration setup at the proper level |
| Test uses `Thread.sleep(...)` to wait for events | Timing flakiness | Wait on observable conditions/timeouts |
| SQL fixture truncates entire table after test | Can break parallel tests | Delete only test-owned IDs or isolate the database |
| Test writes its own SQL filter in the assertion | Only tests the test's own SQL | Call the production repository/query method |
| Event test constructs an event then asserts on that event | Does not verify service publication | Call the service and observe published events |
| CI is green while critical tests did not run | Missing test discovery/gate | Inspect reports, JUnit engine, and build tasks |

## 15. Spring Modulith: Structural Gate Needs Zero Business Fixtures

Place a structural test at `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is a test with **zero minimal business data**. `verify()` analyzes module relationships and architectural rules across classes/code; it needs no seeded orders, inventory, or open database for static checks.

Still, for a PASS to mean something, ensure:

- JUnit Jupiter actually executed `ModuleArchitectureTest`, not skipped/filtered.
- `ShopApplication.class` sits in a root package covering all modules to protect.
- Classpath and `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies` metadata reflect the real project.
- An intentional illegal dependency from `orders` to `inventory.internal` is caught and FAILS the test.

**Two distinct questions:** "Are module boundaries valid?" belongs to the structural test; "Is this fixture sufficient to distinguish a broken query?" belongs to behavioral/integration tests. Never substitute one for the other.

## 16. CI: From Minimal Fixtures to a Trustworthy Quality Gate

A pipeline should run **each test tier with the right amount of data**, without loading a full DB before every structural or unit test:

```mermaid
flowchart TD
    PR["Pull request"] --> COMP["Compile production/tests"]
    COMP --> ARCH["ApplicationModules.verify(): 0 business rows"]
    ARCH -->|"FAIL"| RED["CI FAIL"]
    ARCH -->|"PASS"| UNIT["Unit tests: commands + stubs"]
    UNIT --> MOD["@ApplicationModuleTest: minimal module beans"]
    MOD --> EVT["Event tests: exact payload and delivery"]
    EVT --> DB["DB/integration: required rows/transactions"]
    DB --> GREEN["Required checks PASS"]
    UNIT -->|"FAIL"| RED
    MOD -->|"FAIL"| RED
    EVT -->|"FAIL"| RED
    DB -->|"FAIL"| RED
```

For projects using Maven Wrapper:

```bash
# Run structural test separately to fail fast and confirm test discovery.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Full test suite in configured lifecycle.
./mvnw -B verify
```

For Gradle Wrapper with `useJUnitPlatform()` enabled:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

These commands represent **two build-tool alternatives**, not a requirement to run both. Maven `verify` runs Failsafe integration tests only if the plugin is configured; Gradle `check` covers custom `integrationTest`/`architectureTest` tasks only when wired into it. In multi-project builds, target the right subproject containing the tests.

### 16.1. Read the Report, Not Only `BUILD SUCCESS`

Verify:

- `ModuleArchitectureTest` exists, executed, and was not skipped.
- Unit tests run with minimal yet sufficiently discriminating contrast data.
- `@ApplicationModuleTest` actually runs when designated a required gate.
- Event/DB/integration tests produce reports with suitable infrastructure.
- No `-DskipTests`, Gradle `-x test`, `ignoreFailures`, or CI `continue-on-error: true`.
- Required jobs/checks in branch protection/rulesets block merges whenever a key gate FAILS.

A green build proves only that **what executed** succeeded. It does not prove datasets can catch bugs unless contrast data and proper assertions are in place.

## 17. Hands-On Exercise: From Bloated Scenarios to Minimal Sufficient Data

**Context:** Spring Boot app `ShopApplication` with `orders` and `inventory` modules as in Sections 4–5. Pick Maven or Gradle according to your study repository.

### Part A — Trim the Order Placement Unit Test

1. Write the "place order when stock is available" scenario in `Given–When–Then` form.
2. Strip out payment, shipping, coupon, and product data unused by the service.
3. Use `OrderScenarioFixtures.validCommand()` and a fake `StockQuery` returning true.
4. Assert exactly **one** order is saved to the spy and **one** `OrderPlaced` is published with matching ID, SKU, and quantity.
5. Add a negative test with stock false and zero database rows; assert no save/event occurs.

### Part B — Spot "Small Yet Insufficient" Examples

1. Suppose a repository has `findPlacedOrders()`.
2. Prepare **one `PLACED` row** and evaluate whether an unfiltered implementation would PASS or FAIL.
3. Add **one `CANCELLED` row** as contrast data.
4. Assert the production repository returns only `PLACED_ID` and excludes `CANCELLED_ID`.
5. Explain why rewriting the SQL inside the test itself without calling the production method has no real verification value.

### Part C — Module, Event, and DB Tests at the Right Level

1. Create an `@ApplicationModuleTest` in the `orders` package using a `StockQuery` test bean.
2. Invoke the service with a valid command; check state and `PublishedEvents`.
3. Separate producer tests (invoking the service) from listener tests (supplying valid event fixtures).
4. For the database, prepare the exact row count required by the query/invariant; run migrations, isolate IDs, and clean up.
5. When testing transactions/concurrency, organize additional transactions or data for the **specific risk**, rather than using one massive seed dataset.

### Part D — Connect to the Architectural Gate

1. Run `ModuleArchitectureTest` without seeding a database; confirm both modules are within verification scope.
2. On a test branch, add a dependency from `orders` to a `public` type inside `inventory.internal`.
3. Confirm compilation may PASS while `ApplicationModules.verify()` FAILS and the CI required check also FAILS.
4. Fix via the `StockQuery` API and re-run relevant unit/module/event/DB tests.
5. Confirm CI PASSES; document a summary table mapping which fixture proves which rule.

### Acceptance Checklist

- [ ] Every scenario clearly states `Given–When–Then`, assertions, and the target bug.
- [ ] Datasets include the fields/records/beans needed for invariants and assertions, without useless setup.
- [ ] Contrast data is present whenever distinguishing filters, tenants, sorting, uniqueness, or pagination.
- [ ] Invariant-violating fixtures appear only in explicitly named negative tests with matching expectations.
- [ ] Unit tests use commands + stubs without a database when persistence is not under test.
- [ ] `@ApplicationModuleTest` loads only needed test collaborators and verifies real published events.
- [ ] DB fixtures use proper migrations/schema, cleanup/isolation, and no sensitive production data.
- [ ] `ApplicationModules.verify()` executes independently of business seeds and catches illegal dependencies.
- [ ] CI required checks cover structural and behavioral tests without swallowing failures.

## 18. Self-Check Questions

1. Why are "fewest records" and "minimal sufficient data" not the same thing?
2. When a test for `findPlacedOrders()` has only a single `PLACED` row, what kind of buggy implementation can still PASS?
3. How many DB rows does a unit test rejecting an out-of-stock order need when using a fake `StockQuery`? Why?
4. When testing tenant isolation or sorting, why is contrast data necessary?
5. What is the difference between an event fixture in a consumer test and an event actually published by a service?
6. When an `@ApplicationModuleTest` has an external module dependency, should you use an API stub or directly access the other module's internal repository?
7. Why does an SQL test that writes its own `WHERE` clause and asserts correctness fail to prove the production repository method works?
8. What does an optimistic locking scenario need beyond "many database rows"?
9. Does `ApplicationModules.verify()` need seeded orders/inventory data? Does it prove business queries are right?
10. How can you tell when a piece of fixture data is **redundant** relative to the test goal?
11. What evidence shows CI executed both the structural gate and the relevant behavioral tests?

**Key Takeaway:** Minimal data for a scenario means **the smallest dataset that still satisfies preconditions, invariants, and bug-discriminating power**. One command and one stub can suffice for a unit test; filtering/tenants/sorting typically require contrast data; DB concurrency requires real transactions; architectural verification needs zero business fixtures. Keep data aligned with module ownership, keep tests isolated and deterministic, and run `ApplicationModules.verify()` alongside behavioral tests in CI to catch both illegal dependencies and regressions.
