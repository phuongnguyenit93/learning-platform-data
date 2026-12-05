# Fixtures Accurately Representing Module State

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — hone skills for verifying Spring Modulith architecture boundaries with `ApplicationModules` and module dependency rules; practice `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates.

## 1. Why Must a Fixture Reflect the **Module's State**?

Suppose a retail application has two application modules: `orders` manages the order lifecycle; `inventory` manages available stock quantities. A test in `orders` needs data for a "placed order". The test author creates an object with `status = PLACED` but without a placement timestamp, with quantity 0, and without going through any state transition rules. The test might PASS if it only checks a getter, yet that data **does not represent a real order that the module allows to exist**.

In another scenario, a fixture in `orders` directly accesses `inventory.internal.StockJpaRepository` to set up stock. The business tests may run, but the data preparation teaches test code to cut across module boundaries, introducing coupling and undermining the architectural goal.

A **fixture that accurately represents module state** is not merely an object containing a few Java type-valid values. It must describe:

1. **Business state** at a well-defined point in time.
2. **Invariants** owned and enforced by the module.
3. **Valid transition paths** leading to that state, if the test requires domain realism.
4. **Data ownership boundaries**: which module has the authority to create, mutate, and observe each piece of state.
5. **Test conditions**: initial state, triggering action, and expected assertions.

After this lesson, you will be able to design fixtures for unit tests, `@ApplicationModuleTest`, event tests, and persistence/integration tests, and verify that they align with `ApplicationModules.verify()` and CI quality gates.

## 2. Distinguishing Fixtures from Arbitrary Data and Expected Outcomes

A **fixture** is a set of data, objects, fake beans, or states intentionally prepared so that a test runs under well-defined conditions. It is the **input and context** of the test, not the pass/fail conclusion itself.

| Concept | Example in `orders` module | Role |
| --- | --- | --- |
| Object fixture | An `Order` in a valid `DRAFT` state | Initializes domain state |
| State fixture | A `PLACED` `Order` with a valid `placedAt` | Context prior to the next action |
| Dependency stub | A fake `StockQuery` returning "in stock" | Controls the response from the `inventory` module |
| Database fixture | A placed `customer_orders` record in the test DB | Verifies persistence, queries, and transactions |
| Event fixture | An `OrderPlaced` payload with defined ID and timestamp | Tests event contracts or listeners |
| Assertion | "After the cancel command, status is `CANCELLED`" | Expected outcome, **not** a fixture |

Even a record with every field populated is not enough to be a good fixture. For example, having a non-null `placedAt` while `status = DRAFT` can violate a state invariant. Conversely, a fixture with minimal default values can be excellent if it accurately reflects the scenario under test.

### 2.1. Thinking in Given–When–Then

```text
Given:
  Order is PLACED, stock has been checked according to the contract
When:
  Customer cancels the order
Then:
  Order transitions to CANCELLED, cancellation time is recorded;
  event is published if required by the business contract
```

For that scenario, the appropriate fixture is a **valid placed order**. Starting with a `CANCELLED` fixture from the outset would prevent the test from verifying the `PLACED → CANCELLED` transition.

## 3. Starting from the State Model Owned by the Module

To illustrate throughout, consider a simple state machine belonging to the `orders` module:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create order
    DRAFT --> PLACED: Order placed successfully
    PLACED --> CANCELLED: Cancel order
    note right of DRAFT
      No placement timestamp yet
    end note
    note right of PLACED
      Has placedAt
      No cancelledAt yet
    end note
    note right of CANCELLED
      Has placedAt and cancelledAt
    end note
```

This model is a **learning example**, not a default state machine provided by Spring Modulith. In a real system, a team might have `PENDING_PAYMENT`, `RESERVED`, `SHIPPED`, or different cancellation rules. Fixtures must derive their states and invariants from the **project's actual domain contract**, rather than inventing statuses just to inflate test counts.

### 3.1. Invariant Matrix for Fixture Design

| Status | `placedAt` | `cancelledAt` | Valid creation path | Fixture used to test |
| --- | --- | --- | --- | --- |
| `DRAFT` | `null` | `null` | Valid order creation | Placement, out-of-stock handling, quantity validation |
| `PLACED` | Non-`null` | `null` | `DRAFT → PLACED` | Cancellation, querying placed orders, event publishing/consuming |
| `CANCELLED` | Non-`null` | Non-`null`, not earlier than `placedAt` | `DRAFT → PLACED → CANCELLED` | Disallowing duplicate cancellation or idempotency behavior per policy |

**Invalid** scenarios (such as `DRAFT` with a `cancelledAt`) may also need testing — but they must be explicitly labeled as **invalid-state fixtures for validation/migration testing**, never mixed with standard business-flow fixtures.

### 3.2. Data Ownership Boundaries

- `orders` owns the order ID, ordered quantity, status, and order state-transition timestamps.
- `inventory` owns stock data, reservation mechanisms, repositories, and inventory transactions.
- `orders` may query `inventory.StockQuery` (the published API), and does **not** need to know how `inventory` stores stock.
- The `OrderPlaced` event is cross-boundary data; event fixtures must reflect the **published contract** of the emitting module, without carrying internal entities.

The goal is to prepare **the exact state owned by the module under test**, while external conditions are expressed through module contracts or set up in an intentional integration test.

## 4. Minimal Domain Code: Building State via Behavior, Not Arbitrary Field Edits

The Java snippets below form a **self-contained illustrative model** whose class names, time rules, and persistence can be adapted for a real codebase. In `src/main/java/com/example/shop/orders/OrderStatus.java`:

```java
package com.example.shop.orders;

public enum OrderStatus {
    DRAFT, PLACED, CANCELLED
}
```

Illustrative domain entity at `src/main/java/com/example/shop/orders/Order.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Order {

    private final UUID id;
    private final String sku;
    private final int quantity;
    private OrderStatus status;
    private Instant placedAt;
    private Instant cancelledAt;

    private Order(UUID id, String sku, int quantity) {
        this.id = Objects.requireNonNull(id);
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.sku = sku;
        this.quantity = quantity;
        this.status = OrderStatus.DRAFT;
    }

    public static Order draft(UUID id, String sku, int quantity) {
        return new Order(id, sku, quantity);
    }

    public void place(Instant at) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft can be placed");
        }
        placedAt = Objects.requireNonNull(at);
        status = OrderStatus.PLACED;
    }

    public void cancel(Instant at) {
        if (status != OrderStatus.PLACED) {
            throw new IllegalStateException("Only a placed order can be cancelled");
        }
        Instant cancellationTime = Objects.requireNonNull(at);
        if (cancellationTime.isBefore(placedAt)) {
            throw new IllegalArgumentException("Cancellation precedes placement");
        }
        cancelledAt = cancellationTime;
        status = OrderStatus.CANCELLED;
    }

    public UUID id() { return id; }
    public String sku() { return sku; }
    public int quantity() { return quantity; }
    public OrderStatus status() { return status; }
    public Instant placedAt() { return placedAt; }
    public Instant cancelledAt() { return cancelledAt; }
}
```

In this example, `Order` preserves invariants via its constructor and state-transition methods. The code intentionally **has no setters** for `status`, `placedAt`, or `cancelledAt`. As a result, test fixtures cannot simply create a "placed order" by assigning the status while forgetting the timestamp.

**Scope of the example:** stock checking is not inside `Order.place(...)`; it belongs to an application service coordinating through the `inventory` API. A production system may add persistence, payment, idempotency, and event publication as required.

## 5. Test Fixture Factory: Creating Valid States Through a Single Path

Place `OrderFixtures` in the **test source set** of the `orders` module itself:

```text
src/
├── main/java/com/example/shop/
│   ├── orders/
│   │   ├── Order.java
│   │   └── OrderStatus.java
│   └── inventory/StockQuery.java
└── test/java/com/example/shop/orders/
    ├── OrderFixtures.java
    └── OrderStateTest.java
```

Example `src/test/java/com/example/shop/orders/OrderFixtures.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

final class OrderFixtures {

    static final UUID ORDER_ID =
            UUID.fromString("11111111-1111-1111-1111-111111111111");
    static final Instant PLACED_AT =
            Instant.parse("2026-01-01T09:00:00Z");
    static final Instant CANCELLED_AT =
            Instant.parse("2026-01-01T09:05:00Z");

    private OrderFixtures() {}

    static Order draft() {
        return Order.draft(ORDER_ID, "SKU-001", 2);
    }

    static Order placed() {
        Order order = draft();
        order.place(PLACED_AT);
        return order;
    }

    static Order cancelled() {
        Order order = placed();
        order.cancel(CANCELLED_AT);
        return order;
    }

    static Order draft(UUID id, String sku, int quantity) {
        return Order.draft(id, sku, quantity);
    }
}
```

All three methods `draft()`, `placed()`, and `cancelled()` return a **fresh instance** on every call; never share a single mutable `Order` singleton across tests. The latter two state-building methods invoke **real domain behavior**, so when transition rules change, the fixture fails loudly instead of silently producing an invalid object.

Fixed IDs and timestamps keep assertions predictable in **isolated unit tests**. When multiple fixtures are persisted to the same database or run in parallel, use distinct IDs per test case or proper cleanup/isolation; hardcoding the same ID across a shared DB can cause unique constraint violations.

### 5.1. Unit Tests Proving the Fixture Represents Valid State

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class OrderStateTest {

    @Test
    void draftHasNoTransitionTimestamps() {
        Order order = OrderFixtures.draft();

        assertEquals(OrderStatus.DRAFT, order.status());
        assertNull(order.placedAt());
        assertNull(order.cancelledAt());
    }

    @Test
    void placedHasPlacementTimeButNoCancellationTime() {
        Order order = OrderFixtures.placed();

        assertEquals(OrderStatus.PLACED, order.status());
        assertEquals(OrderFixtures.PLACED_AT, order.placedAt());
        assertNull(order.cancelledAt());
    }

    @Test
    void cancelledRetainsValidTransitionHistory() {
        Order order = OrderFixtures.cancelled();

        assertEquals(OrderStatus.CANCELLED, order.status());
        assertEquals(OrderFixtures.PLACED_AT, order.placedAt());
        assertEquals(OrderFixtures.CANCELLED_AT, order.cancelledAt());
    }

    @Test
    void cannotCancelDraft() {
        Order draft = OrderFixtures.draft();

        assertThrows(IllegalStateException.class,
                () -> draft.cancel(Instant.parse("2026-01-01T09:05:00Z")));
        assertEquals(OrderStatus.DRAFT, draft.status());
    }

    @Test
    void createsIndependentMutableInstances() {
        assertNotSame(OrderFixtures.placed(), OrderFixtures.placed());
    }
}
```

This tests domain state without booting a Spring context. It catches stale or invalid fixtures right when code changes, before larger module tests fail in harder-to-diagnose ways.

### 5.2. Avoiding "Overly Clever Fixtures"

A factory with a dozen arbitrary parameters such as `status`, `placedAt`, `cancelledAt`, and `quantity` easily produces nonsensical combinations. Prefer:

- Methods named after **meaningful states**, such as `draft()`, `placed()`, and `cancelled()`.
- Consistent defaults; expose customization only for inputs that genuinely matter to the test.
- Separate helper methods for **invalid** scenarios when testing validators or migrations.
- No network calls, database access, or Spring context startup inside a simple object factory.

When tests require many variants, use a builder, but still force the builder through domain validation/invariants instead of allowing direct assignment of critical fields.

## 6. Choosing Fixtures by Goal: Unit, Module, Event, and Integration

A single state may require different representations at different test levels. There is no "one-size-fits-all fixture" suitable for every layer.

| Test type | Appropriate fixture | What not to over-mock or over-setup |
| --- | --- | --- |
| Domain unit test | `OrderFixtures.placed()` creating objects via valid transitions | Do not spin up a DB/context just to test `Order.cancel(...)` |
| `@ApplicationModuleTest` | Valid objects + fake beans for external module dependencies | Do not pull `inventory.internal` code into `orders` tests |
| Event test | Command/input producing real events; sample payloads for contract checks | Do not merely instantiate an event and conclude the service published it |
| JPA/repository test | Records matching real schema, migrations, and constraints | Do not treat in-memory objects as proof the DB persisted them properly |
| Cross-module integration test | Each module's state prepared via allowed APIs/fixtures | Do not bypass module boundaries via another module's internal repository |
| End-to-end test | Stable data with isolated environments and identifiers | Do not depend on pre-existing real user data |

The key point is that **state correctness and infrastructure realism** must match the question the test is asking. Testing a domain method does not need an entire database; testing transactions requires an appropriate persistence environment.

## 7. `@ApplicationModuleTest`: Controlling External State via Module APIs

Suppose `inventory` publishes the following contract:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

The `orders` module uses this contract rather than calling a repository in `inventory.internal`. A minimal application service:

```java
package com.example.shop.orders;

import java.time.Instant;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final StockQuery stockQuery;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(StockQuery stockQuery,
                                 ApplicationEventPublisher events) {
        this.stockQuery = stockQuery;
        this.events = events;
    }

    public Order place(Order draft, Instant at) {
        if (!stockQuery.available(draft.sku(), draft.quantity())) {
            throw new IllegalStateException("Out of stock");
        }
        draft.place(at);
        events.publishEvent(new OrderPlaced(draft.id(), at));
        return draft;
    }
}
```

The event published by `orders`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant placedAt) {
}
```

This service example only illustrates coordination and event publication. Systems with persistence, transactions, and event delivery guarantees will need to control those aspects through additional design and tests.

### 7.1. Placing the Inventory Stub in the Right **Test Scope**

In `src/test/java/com/example/shop/orders/StockAvailableTestConfig.java`:

```java
package com.example.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import com.example.shop.inventory.StockQuery;

@TestConfiguration(proxyBeanMethods = false)
class StockAvailableTestConfig {

    @Bean
    @Primary
    StockQuery stockQuery() {
        return (sku, quantity) ->
                "SKU-001".equals(sku) && quantity <= 5;
    }
}
```

The stub expresses a **condition at the module boundary**: "according to the inventory API, up to 5 units of SKU-001 are available in this scenario". It does **not** directly mutate internal state of `inventory`. Tests that need to prove stock is actually deducted or reservations are persisted properly must run `inventory` integration tests or an appropriate cross-module flow.

### 7.2. Module Test: Initial Fixture Is `DRAFT`, Outcome Must Be `PLACED`

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(StockAvailableTestConfig.class)
class OrderModuleTest {

    @Autowired
    OrderPlacementService service;

    @Test
    void placesDraftAndPublishesEvent(PublishedEvents events) {
        Order draft = OrderFixtures.draft();

        Order placed = service.place(draft, OrderFixtures.PLACED_AT);

        assertThat(placed.status()).isEqualTo(OrderStatus.PLACED);
        assertThat(placed.placedAt()).isEqualTo(OrderFixtures.PLACED_AT);
        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId())
                            .isEqualTo(OrderFixtures.ORDER_ID);
                    assertThat(event.placedAt())
                            .isEqualTo(OrderFixtures.PLACED_AT);
                });
    }
}
```

This test illustrates how `@ApplicationModuleTest` initializes the module scope and how Spring Modulith test support collects published events via `PublishedEvents`. Bean wiring, Spring Modulith version, and real project dependencies may require adjustments for the context to start.

**Why is this fixture right?** Given = `DRAFT`; When = invoke **real behavior** of `OrderPlacementService`; Then = `PLACED` and an `OrderPlaced` event with consistent ID/timestamp. If you took `OrderFixtures.placed()` and called `service.place(...)`, the test would fail because of a second transition — a mistake in choosing the initial state, not a flaw in Spring Modulith.

### 7.3. Testing Out-of-Stock Without Touching the Inventory DB

In a service unit test, you can control the response from the `StockQuery` contract:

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
    void outOfStockKeepsDraftAndPublishesNothing() {
        StockQuery noStock = (sku, quantity) -> false;
        List<Object> published = new ArrayList<>();
        ApplicationEventPublisher publisher = published::add;
        OrderPlacementService service =
                new OrderPlacementService(noStock, publisher);

        Order draft = OrderFixtures.draft();

        assertThrows(IllegalStateException.class,
                () -> service.place(draft, OrderFixtures.PLACED_AT));
        assertEquals(OrderStatus.DRAFT, draft.status());
        assertNull(draft.placedAt());
        assertTrue(published.isEmpty());
    }
}
```

The goal of this test is **unchanged state** when business logic rejects the operation. The appropriate initial fixture remains `DRAFT`. If you want to test an idempotency rule or "duplicate request", add the specific business scenario and a dedicated ID/request key rather than assuming every service handles duplicates the same way.

## 8. Event Fixtures: Contract Snapshots Differ from Really Published Events

An event fixture is useful when testing serialization or a listener in isolation:

```java
package com.example.shop.orders;

final class OrderEventFixtures {

    private OrderEventFixtures() {}

    static OrderPlaced placed() {
        return new OrderPlaced(
                OrderFixtures.ORDER_ID,
                OrderFixtures.PLACED_AT
        );
    }
}
```

There are **two types of assertions** to distinguish:

1. **Contract/consumer test:** construct `OrderEventFixtures.placed()` and pass it to a listener/serializer; assert that the consumer handles the assumed payload properly.
2. **Publisher/module test:** invoke real module behavior and then use `PublishedEvents` or an equivalent mechanism to verify **the event was actually published**.

If a test merely constructs `OrderPlaced` and asserts on its fields, it does not prove `OrderPlacementService` published the event. Likewise, if the real listener runs **asynchronously** or depends on transaction boundaries, test with proper waiting conditions and explicit transaction configuration rather than relying solely on `Thread.sleep(...)`.

### 8.1. Key Conditions for Event Fixtures

- The ID inside the event must point to the relevant order if required by the contract.
- The timestamp must align with the module's transition time, rather than calling `Instant.now()` arbitrarily and comparing against constants.
- The payload must contain only officially published fields; avoid pushing internal JPA entities or repositories across boundaries.
- Duplicate events, out-of-order events, or older schema versions need **separate** fixtures if the contract and system support those scenarios.
- Distinguish "the event was published" from "the side effect in another module committed": those are two different verification outcomes.

## 9. Database Fixtures: Persisted State Must Stay Consistent with the Domain

A valid in-memory `Order` does not prove JPA mappings or database constraints are right. When testing repositories, queries, migrations, or transactions, data must be stored through the real persistence layer.

Suppose the illustrative schema has the table:

```text
customer_orders(
  id UUID PRIMARY KEY,
  sku VARCHAR,
  quantity INTEGER,
  status VARCHAR,
  placed_at TIMESTAMP WITH TIME ZONE,
  cancelled_at TIMESTAMP WITH TIME ZONE
)
```

This is an **example schema**, not a schema generated by Spring Modulith. For PostgreSQL, a fixture for a `PLACED` order can live in `src/test/resources/test-data/orders/placed.sql`:

```sql
INSERT INTO customer_orders (
    id, sku, quantity, status, placed_at, cancelled_at
) VALUES (
    '11111111-1111-1111-1111-111111111111',
    'SKU-001',
    2,
    'PLACED',
    '2026-01-01T09:00:00Z',
    NULL
);
```

In `src/test/resources/test-data/orders/cleanup.sql`:

```sql
DELETE FROM customer_orders
WHERE id = '11111111-1111-1111-1111-111111111111';
```

In DB tests, you can use Spring Test `@Sql` to load and clean up data:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.jdbc.Sql;

@ApplicationModuleTest
@Sql(scripts = "/test-data/orders/placed.sql",
     executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
@Sql(scripts = "/test-data/orders/cleanup.sql",
     executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD)
class OrderPersistenceModuleTest {

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void readsAValidPlacedState() {
        UUID id = OrderFixtures.ORDER_ID;
        String status = jdbc.queryForObject(
                "SELECT status FROM customer_orders WHERE id = ?",
                String.class,
                id
        );
        assertEquals("PLACED", status);
    }
}
```

**Preconditions for this example:** the project must have Spring JDBC, a `DataSource`, matching schema/migrations, and a test database supporting the chosen data types; in a demo project without persistence, this test cannot run standalone. It illustrates the **state-preparation mechanism**, not a claim that SQL fixtures are the only or best approach.

### 9.1. What to Verify with DB Data

| Scenario | DB fixture to prepare | Assertion |
| --- | --- | --- |
| Read placed order | `PLACED` row with valid `placed_at` | Repository/query returns the exact state |
| Cancel order via service | `PLACED` row; no `cancelled_at` | After cancellation, row transitions to `CANCELLED` with timestamp |
| Quantity constraint | Input `quantity <= 0` when forbidden by schema | DB constraint or domain validation rejects it |
| Transaction rollback | Pre-transaction state and failing operation | DB reverts to the state per rollback contract |
| Duplicate ID | Row with an already-existing ID | Unique constraint/idempotency behaves as designed |
| Concurrency | Two transactions competing on a specific resource | Lock/version/concurrency policy is verified |

**Do not** insert a `CANCELLED` row missing `placed_at` when testing valid cancellation behavior. Invariant-breaking data should only be used when testing migrations/validation or corrupt-data detection expecting **rejection**.

### 9.2. When to Use Factories, Repositories, or SQL

- **Object fixtures:** great for unit tests; do not test schemas.
- **Factory + repository save:** suitable when preserving domain validation and testing mappings; watch out for transactions and entity lifecycles.
- **`@Sql`:** creates DB state independently of application services, useful for queries/migrations/legacy states; however, it can bypass domain invariants, so review the data carefully.
- **Migrations + Testcontainers/real DB:** suitable for constraints, concurrency, and database-specific queries; never assume H2 always behaves identically to PostgreSQL.

Choose the fixture mechanism based on **the risk you want to test**, not team habit.

## 10. Reliability: Fixtures Must Be Isolated and Reproducible

A fixture with the right state that still depends on a previous test or a local developer environment is still a poor fixture.

### 10.1. Never Share Mutable Objects Across Tests

**Do:** `OrderFixtures.placed()` returns a new instance on every call. **Avoid:** a `static Order SHARED_PLACED_ORDER` mutated and reused by multiple tests, especially when JUnit runs tests in parallel.

### 10.2. Managing IDs, Clocks, and Time Zones

Use a fixed `Instant` in unit tests. For logic depending on "now", inject a `Clock` and use `Clock.fixed(...)` in tests instead of assuming the CI machine's wall-clock time.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock testClock = Clock.fixed(
        Instant.parse("2026-01-01T09:00:00Z"),
        ZoneOffset.UTC
);
```

For parallel DB tests, generate unique UUIDs and pass them through fixture factories; use fixed constant IDs only when each test has proper isolation/cleanup. Time zones and database timestamp mappings must stay consistent.

### 10.3. Test Data Must Not Depend on Other Tests

Avoid:

```text
Test A inserts Order #1
Test B assumes Order #1 already exists because A ran first
Test C assumes B already deleted Order #1
```

Prefer:

```text
Each test:
  Given prepares the data it needs itself
  When runs the behavior under test
  Then asserts the expected state
  Cleanup/rollback via a reliable mechanism
```

Check rollback behavior carefully when asynchronous event listeners, separate transactions, Testcontainers, or external brokers are involved: side effects outside the test transaction may not roll back automatically.

### 10.4. Never Use Real Sensitive Production Data

CI fixtures should use synthetic or properly anonymized data. Never commit real customer emails, tokens, real shipping addresses, or production dumps containing sensitive data to the repository. Test data should be minimal, focused, and sufficient to express business rules.

## 11. Intentional Fixture Matrix: Representative Enough Without Unbounded Bloat

One way to control coverage is to ask **"which module's state is this, and which rule is being tested?"** before adding a new fixture.

| Test ID | Initial `orders` state | `inventory` state/contract | Action | Expectation |
| --- | --- | --- | --- | --- |
| O-01 | Valid `DRAFT`, quantity 2 | `available(SKU-001, 2) = true` | Place order | `PLACED`; publish `OrderPlaced` |
| O-02 | Valid `DRAFT`, quantity 2 | `available(...) = false` | Place order | Rejected; stays `DRAFT`; nothing published |
| O-03 | Valid `PLACED` | No inventory call needed for this operation in the sample model | Cancel order | `CANCELLED`, with `cancelledAt` |
| O-04 | Valid `DRAFT` | Not relevant | Cancel order | Transition error; state unchanged |
| O-05 | Valid `CANCELLED` | Not relevant | Cancel again | Rejected or idempotent per **actual policy** |
| O-06 | Schema-valid `PLACED` DB row | Not relevant | Repository read | Row maps status/timestamps accurately |
| O-07 | `DRAFT` with invalid quantity | Not relevant | Create order | Constructor/validator rejects |
| O-08 | Valid place command | Real integration with inventory | Place + inspect state | State consistent across both modules per contract |

**Note:** O-05 does not claim re-cancelling must throw in every application; the `Order.cancel(...)` example in Section 4 chose the throwing policy. If a project specifies idempotent cancellation, fixtures and assertions must follow that policy. O-08 requires real setup of both modules and the DB/broker if applicable; unit stubs cannot substitute.

### 11.1. Apply "One Happy Path + One Negative Path + One Boundary"

To start, each important business state should have:

1. One valid fixture representing the happy path.
2. One fixture or input leading to an important error path.
3. One boundary case, such as quantity 1/0, cancelling at the exact placement timestamp, out-of-stock, or duplicate records.

Avoid generating hundreds of random combinations untethered from invariants, which leaves nobody knowing which business rule broke when a test FAILS.

## 12. Spring Modulith Boundaries: Fixtures Must Not Neutralize Architectural Tests

Inside the `orders` module, use fixtures and APIs owned by `orders`. When controlling responses from `inventory`, use the published `StockQuery` or write a targeted cross-module integration test. Never directly import `com.example.shop.inventory.internal.StockJpaRepository` in `orders` business tests.

Create a structural test in the application's root package:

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

**Distinction:** `verify()` checks the static module relationships detected by Spring Modulith; it does not prove that a fixture is validly `PLACED`, that event listeners ran, that transactions rolled back, or that the data schema is valid. Conversely, behavioral tests with good fixtures do not replace `verify()`.

When designing shared fixtures, avoid:

- Moving test factories into `src/main/java` just so "any module can import them", which exposes unwanted APIs/modules.
- Exposing all of `inventory.internal` via a named interface solely so tests can prepare data for `orders`.
- Arbitrarily relaxing `@ApplicationModule(allowedDependencies = ...)` just to legitimize tests calling repositories outside the module.
- Disabling `ModuleArchitectureTest`, ignoring JUnit failures, or passing `-DskipTests` in CI.

If multiple build subprojects need to share contract fixtures, use Gradle `java-test-fixtures` or a test-scoped artifact in Maven. Still control dependency scope carefully and prevent fixtures from becoming production dependencies.

## 13. CI Quality Gate: Checking Both Structure and Data Representativeness

A solid pipeline runs **multiple independent verification levels**:

```mermaid
flowchart TD
    A["Commit / Pull request"] --> C["Compile main + test"]
    C --> S["ApplicationModules.verify(): architecture"]
    S -->|"FAIL"| F["CI FAIL"]
    S -->|"PASS"| U["Unit tests: invariants + fixture states"]
    U --> M["@ApplicationModuleTest: module behavior"]
    M --> E["Event tests: payload/publisher/listener"]
    E --> D["Database / integration tests"]
    D --> Q["All required checks PASS"]
    U -->|"FAIL"| F
    M -->|"FAIL"| F
    E -->|"FAIL"| F
    D -->|"FAIL"| F
```

Common command examples:

```bash
# Maven Wrapper: project needs matching Surefire/JUnit Platform setup.
./mvnw -Dtest=ModuleArchitectureTest test
./mvnw -B verify

# Or Gradle Wrapper, where the test task uses useJUnitPlatform().
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

`mvn verify` does not automatically run `*IT` tests unless Maven Failsafe or an equivalent lifecycle plugin is configured. `gradle check` also does not run a custom `integrationTest` task unless wired into its task dependencies. In multi-module builds, target the right subproject containing the tests.

**Do not look only at `BUILD SUCCESS`:** confirm `ModuleArchitectureTest` actually executed, `OrderStateTest` contains state assertions, `OrderModuleTest` ran, and the relevant integration tests reported results. When database tests lack a proper environment, fix the test infrastructure rather than skipping the entire suite.

### 13.1. A Negative Check to Verify the Gate

1. On a test branch, make a production class in `orders` directly depend on a `public` type inside `inventory.internal`.
2. Confirm Java compilation may PASS while `ApplicationModules.verify()` FAILS (assuming default package/policy rules apply).
3. Confirm the CI job catches the architectural violation and the required check does not pass.
4. Remove the illegal dependency and use `StockQuery` or the proper published API; run structural and behavioral tests.
5. Confirm test fixtures still produce valid states and CI returns to PASS after the fix.

Never merge violating code just to test the quality gate.

## 14. Anti-Patterns and Quick Diagnosis

| Symptom | Issue with fixture | Remedy |
| --- | --- | --- |
| `PLACED` with `placedAt == null` | Fake state impossible under invariants | Create via `Order.place(...)` or isolate legacy-data validation tests |
| `CANCELLED` with `cancelledAt` before `placedAt` | Invalid timeline | Pick consistent timestamps and add invariant tests |
| Cancellation test uses `CANCELLED` fixture | Given is already the target state | Use `PLACED` when testing `cancel()` |
| Placement test uses `PLACED` fixture | Calls transition a second time; wrong initial state | Use `DRAFT` |
| Factory returns the same mutable `Order` | Order-dependent tests and interference in parallel runs | Return a fresh object every time |
| SQL fixture bypasses constraints | Unrealistic DB test diverging from production | Use matching schema/migrations and invariant-compliant data |
| Same UUID reused across parallel DB tests | Unique key collisions or cross-test cleanup interference | Generate distinct IDs or isolate schemas/transactions |
| `orders` test writes directly into `inventory` internal DB | Crosses module ownership boundaries | Stub via `StockQuery` or place integration test at the right level |
| Test manually creates an event then asserts it exists | Does not verify the real publisher | Invoke real service behavior and observe published events |
| Uses `Thread.sleep(100)` to wait for listener | Flaky depending on environment speed | Wait on state/event conditions with a timeout |
| DB test PASSES on H2, FAILS on PostgreSQL | Different semantics/migrations/constraints | Run test DB matching production technology |
| CI runs only `verify()`, skipping behavioral tests | Architecture may pass while state/events are broken | Run all required unit/module/event/DB/integration gates |

## 15. Hands-On Exercise: Building a Fixture Suite for the `orders` Module

### Part A — Define Invariants Before Writing Factories

1. Draw the actual state machine of `orders`. For this example: `DRAFT → PLACED → CANCELLED`.
2. Document invariants for each state: timestamps, quantity, ID, and cancellation conditions.
3. Explicitly separate data owned by `orders` from data owned by `inventory`.
4. Implement `OrderFixtures.draft()`, `placed()`, and `cancelled()` going through domain methods.
5. Write unit tests verifying that fixtures satisfy invariants and return independent instances.

### Part B — Behavioral Testing with `@ApplicationModuleTest`

1. Publish `StockQuery` on `inventory`'s API; do not import internal repositories.
2. Create a `@TestConfiguration` providing a stub returning "in stock" for a specific SKU/quantity.
3. Starting from a `DRAFT` fixture, invoke real placement behavior on `orders`.
4. Assert `PLACED` status and the `OrderPlaced` event with expected ID/timestamp.
5. With an out-of-stock stub, assert the order remains `DRAFT` and no placement event is published.

### Part C — Persistence Testing

1. Apply migrations/schema to the test database.
2. Load a valid `PLACED` row using `@Sql` or a factory + repository.
3. Read back status, timestamps, and related data and verify the mapping.
4. Test a persisted transition if supported by the real service, not just row reads.
5. Re-run after cleanup with the same code and data to verify reproducibility.

### Part D — Integrating with Architecture and CI

1. Run `ModuleArchitectureTest` and verify module discovery covers the right scope.
2. Run the appropriate unit/module/event/DB tests; verify reporting per group.
3. Introduce a temporary illegal production dependency between `orders` and `inventory.internal` so the structural gate FAILS.
4. Fix the dependency via the API; run the full suite and confirm PASS.
5. Document results and the fixture matrix in the pull request so reviewers know which rule each dataset protects.

### Acceptance Checklist

- [ ] Every fixture has a clear state/case name tied to business invariants.
- [ ] Valid fixtures are constructed via validated constructors/factories/transitions, not arbitrary status assignments.
- [ ] `DRAFT`, `PLACED`, and `CANCELLED` have consistent timestamps and data in the example.
- [ ] Each test receives independent objects; DB data has proper isolation/cleanup.
- [ ] The `orders` module controls `inventory` dependencies via APIs/stubs, never via `internal` packages.
- [ ] Event fixtures and event publication tests are clearly separated.
- [ ] Persistence tests use real schemas/constraints and appropriate data.
- [ ] Both `ApplicationModules.verify()` and `@ApplicationModuleTest` are executed for their distinct roles.
- [ ] CI does not skip required tests and fails when fixtures, behavior, or architecture are broken.

## 16. Self-Check Questions

1. Why is an `Order` with `status = PLACED` and `placedAt = null` not a valid fixture?
2. Should a "successful order cancellation" test start with a `DRAFT`, `PLACED`, or `CANCELLED` fixture? Why?
3. Why is invoking domain transitions inside a factory better than setting state fields directly?
4. When two tests run in parallel, what can happen if they share a mutable fixture or the same UUID in the DB?
5. Should `orders` module tests establish "in stock" using a `StockQuery` stub or by writing directly to `inventory.internal.StockJpaRepository`?
6. What is the difference between instantiating an `OrderPlaced` yourself and proving a real service published the event?
7. When do you need SQL fixtures and a real database instead of only object factories?
8. Why does `ApplicationModules.verify()` PASSING not prove that DB/event fixtures are correct?
9. Why must negative fixtures (intentionally invalid data) be named and organized separately from happy-path fixtures?
10. When CI is green but no module/event/database tests appear in the report, what should you verify?

**Key Takeaway:** A good fixture describes **state that a module can genuinely own**, with clear invariants and transition paths, while respecting data boundaries across application modules. In Spring Modulith, use factories/domain transitions for unit tests, API stubs for `@ApplicationModuleTest`, event assertions for publishers, and schema-backed state for DB/integration tests. Combine them with `ApplicationModules.verify()` and CI quality gates to catch both illegal dependencies and business regressions.
