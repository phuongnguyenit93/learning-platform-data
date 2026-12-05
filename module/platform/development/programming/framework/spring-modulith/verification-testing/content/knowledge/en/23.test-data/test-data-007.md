# Isolating Data Across Scenarios

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verify Spring Modulith architectural boundaries with `ApplicationModules` and module dependency rules; use `@ApplicationModuleTest`, event, database, integration tests, and CI quality gates to prevent illegal dependencies and regressions.

## 1. Two Scenarios That Pass Alone Can Still Break Each Other

In a retail application, Test A creates order `O-1` and emits `OrderPlaced`; Test B verifies that an out-of-stock order request creates **no** new order or event. Both tests PASS individually. When running together on CI, Test B sees an `OrderPlaced` event and FAILS. The cause is not the out-of-stock business logic: the event from Test A lingered inside a shared recorder or message broker.

Other variations appear when:

- Two tests insert the same `orderId` into the database and hit a unique-key error.
- Test B truncates the entire `orders` table during cleanup, wiping rows Test A is actively using.
- Two `@ApplicationModuleTest` classes share a Spring context containing a test bean backed by a mutable list.
- Test A publishes an asynchronous event whose listener finishes writing only after Test B has already begun.
- A test expects an empty DB, yet the runner executed an earlier test that left rows behind.

This is the failure to **isolate data across scenarios**. It goes beyond avoiding a shared `static Order`: even when every test creates fresh Java objects, tests can still contend over **databases, brokers, caches, files, Spring singletons, and external resources**.

After this lesson, you will:

1. Define a data isolation contract at the **scenario level**, not merely at the object level.
2. Create scenario-owned fixtures, identifiers, and expected outcomes; distinguish shareable immutable data from mutable state that must be isolated.
3. Choose among rollbacks, ID-scoped cleanup, dedicated schemas/containers, and external-system namespaces.
4. Run `@ApplicationModuleTest`, event, and database/integration tests without assuming each test gets its own Spring context/DB.
5. Explain the limits of `@Transactional`, `@DirtiesContext`, `@Sql`, JUnit parallel execution, and Testcontainers.
6. Preserve module boundaries via published APIs, combining behavioral tests with `ApplicationModules.verify()` and CI required checks.

## 2. Isolation Contract: Each Scenario Has a Self-Contained Given–When–Then

An independent scenario can run alone, before or after other tests, or in parallel (when infrastructure supports it) without **its conclusion changing due to another test's data**.

```text
Scenario A:
  Given: only the orders/stock/events needed for A
  When:  A's business action
  Then:  observe only outcomes tied to A
  Cleanup: only resources owned by A

Scenario B:
  Given: only the orders/stock/events needed for B
  When:  B's business action
  Then:  observe only outcomes tied to B
  Cleanup: only resources owned by B
```

**Isolation does not mean every test must boot its own JVM or container.** A database instance can be shared to save cost as long as each scenario's data, transactions, and cleanup are explicitly managed. Conversely, "using a dedicated container" is still not enough if tests accidentally share the same external service or static recorder.

### 2.1. Four Conditions of a Self-Contained Scenario

| Condition | Verification question | Example |
| --- | --- | --- |
| **Ownership** | Who creates and is responsible for deleting/rolling back state? | Test A creates `orderId` `A`, never deletes `orderId` `B` |
| **Identity/namespace** | How is this scenario's data distinguished from other scenarios? | Distinct UUIDs, `eventId`/`correlationId`, or separate schemas |
| **Lifecycle** | When does state exist from start to finish? | Setup → action → outcome observation → cleanup |
| **Observability** | Do assertions filter strictly for this scenario's data? | Query `WHERE order_id = :id`, rather than counting the whole table |

Add one foundational condition: **`Given` must be domain-valid**. Giving every test its own ID will not rescue a `CANCELLED` `Order` missing its required transition history.

### 2.2. Comparing Three Easily Confused Concepts

| Concept | Question answered | What it does NOT guarantee |
| --- | --- | --- |
| Fresh object fixture | Does the test get a fresh `Order` object? | Isolated DB/broker state |
| Thread safety | Can a collection/bean withstand concurrent access? | That Test B won't read Test A's data |
| Scenario data isolation | Does each test have scoped Given, observed state, and cleanup? | That production code has no races or deadlocks |

A shared `ConcurrentHashMap` may be thread-safe, yet if every test uses key `"default"`, results still collide. You need per-scenario namespaces/identities, not merely synchronization locks.

## 3. Map Resources Before Writing Fixtures

When writing `orders` module tests, mark every source of state that can outlive a test method:

| Resource | How can it be shared? | Common isolation measure |
| --- | --- | --- |
| Java aggregates/builders | `static` fields, objects inside shared collections | Factory creating fresh objects per test |
| Spring singleton beans | Cached `ApplicationContext` | Stateless stubs; per-test/properly reset stateful fakes |
| JPA persistence context | Managed entities / transaction first-level cache | Explicit transactions, `flush`/`clear` when testing real persistence |
| Database tables | Multiple tests sharing a `DataSource`/schema | Unique IDs, rollback, ID-scoped cleanup, separate schemas/containers |
| Outbox/event publication | Unprocessed rows or retries from an earlier test | Unique `eventId`s, scenario-filtered observation, scoped receipt/publication cleanup |
| Message brokers | Shared topics, consumer groups, queues | Test namespaces/consumer isolation, event correlation, settle before cleanup |
| Redis/cache | Shared keys | Unique prefix/key, delete exact keys |
| File system | Shared temp paths | `@TempDir` or per-scenario directories |
| System clock/properties | JVM-wide timezone or global flags | Inject `Clock`; avoid global mutation |
| External HTTP/services | Shared stub server or environment data | Scenario-scoped stubs, coordinated resets |

```mermaid
flowchart TD
    T["A JUnit scenario"] --> F["Fresh domain fixtures"]
    T --> ID["Scenario-owned IDs"]
    T --> S["Spring module collaborators"]
    T --> DB["Database rows / transaction"]
    T --> E["Event / broker / listener"]
    F --> R["State assertions"]
    ID --> R
    S --> R
    DB --> R
    E --> R
    R --> C["Scoped cleanup"]
```

**Design rule:** add a resource to a test only when needed to prove a specific risk. Unit tests rejecting bad quantities need no database or broker; transaction integration tests cannot replace a real DB with an in-memory `List<Order>`.

## 4. End-to-End Example: `orders` and `inventory`

Suppose a Spring Boot application in package `com.example.shop`:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── PlaceOrderCommand.java
│   │   ├── Order.java
│   │   ├── OrderStore.java
│   │   ├── OrderPlaced.java
│   │   └── OrderPlacementService.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/
│           └── StockJpaRepository.java
└── test/java/com/example/shop/
    ├── ModuleArchitectureTest.java
    └── orders/
        ├── ScenarioData.java
        ├── OrderPlacementServiceTest.java
        ├── OrderModuleScenarioTest.java
        └── OrderDatabaseIsolationIT.java
```

Under default module detection, `orders` and `inventory` are direct application modules under the application package. The `orders` module may query stock via `inventory.StockQuery` when dependency policy permits; it has no need to access `inventory.internal.StockJpaRepository` to create test data.

### 4.1. Minimal Production Contracts

`inventory` API:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

Command sent to `orders`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String sku, int quantity
) {}
```

Illustrative aggregate snapshot:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record Order(
        UUID id, String sku, int quantity, Instant placedAt
) {
    public Order {
        Objects.requireNonNull(id, "orderId");
        Objects.requireNonNull(placedAt, "placedAt");
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

Persistence port owned by `orders`:

```java
package com.example.shop.orders;

interface OrderStore {
    void save(Order order);
}
```

Event from `orders`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant placedAt) {}
```

Service under test:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.util.Objects;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final StockQuery stock;
    private final OrderStore orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderPlacementService(
            StockQuery stock,
            OrderStore orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.stock = stock;
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    public Order place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");
        // Validate before querying external modules or causing side effects.
        if (command.orderId() == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("invalid command");
        }

        if (!stock.available(command.sku(), command.quantity())) {
            throw new IllegalStateException("out of stock");
        }

        Order placed = new Order(
                command.orderId(),
                command.sku(),
                command.quantity(),
                clock.instant()
        );
        orders.save(placed);
        events.publishEvent(
                new OrderPlaced(placed.id(), placed.placedAt())
        );
        return placed;
    }
}
```

**Scope of the example:** the service does not address transaction atomicity between save and publish, duplicate commands, stock reservation, event delivery/retry, or idempotency. Those require dedicated production design and integration tests. This lesson uses this small service solely to illustrate **per-scenario data scoping**.

## 5. Creating a `ScenarioData` Object per Test

Each test needs data identifiable as **its own**. Never use a `static mutable fixture` or mint a brand-new UUID every time you compare expected vs. actual.

`src/test/java/com/example/shop/orders/ScenarioData.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

final class ScenarioData {

    private final UUID orderId;
    private final String sku;
    private final int quantity;

    private ScenarioData(UUID orderId, String sku, int quantity) {
        this.orderId = orderId;
        this.sku = sku;
        this.quantity = quantity;
    }

    static ScenarioData newOrder() {
        return new ScenarioData(UUID.randomUUID(), "SKU-001", 2);
    }

    ScenarioData withQuantity(int value) {
        return new ScenarioData(orderId, sku, value);
    }

    PlaceOrderCommand command() {
        return new PlaceOrderCommand(orderId, sku, quantity);
    }

    UUID orderId() {
        return orderId;
    }
}
```

This is an **immutable test helper**:

- `newOrder()` assigns a new ID **once per scenario**.
- `withQuantity(...)` returns a new helper preserving the same `orderId` because it varies input **within the same scenario**.
- `command()` returns a fresh command record, always carrying the defined ID.
- Tests instantiate `ScenarioData` inside each method; no mutable instance is shared across tests.

### 5.1. Fixed IDs or Random IDs?

| Purpose | Suitable choice |
| --- | --- |
| Pure unit test, no persistence | Named fixed UUIDs, easy to read and reproduce |
| Multiple tests sharing a DB/schema | Unique ID per scenario, or reliable schema/transaction isolation |
| Duplicate command/event test | **Intentionally reuse the exact same ID** inside that scenario |
| Two independent entities test | Two distinct IDs |
| Tests needing deterministic results | Derive ID from scenario key; ensure keys never collide within data scope |

`UUID.randomUUID()` lowers the chance of ID collisions on shared DBs, yet **never replaces cleanup**. Nor does it automatically create full determinism: on failure, log/capture the ID and use **a single ID variable throughout Given–When–Then**.

### 5.2. Never Use Fake Tenant IDs to Dodge Isolation

In multi-tenant applications, a tenant ID is a **security/business boundary**, not merely a test label. You may allocate a separate tenant per scenario when test infrastructure supports it, while still verifying real authorization and tenant filtering. Never tack `tenantId = testName` onto production objects just to simplify test cleanup; use real business schemas or test-layer isolation infrastructure.

## 6. Unit Tests: Isolate Objects, Spies, and Results per Method

Unit tests of `OrderPlacementService` can create collaborators **inside each method**, using neither a DB nor a Spring context.

`src/test/java/com/example/shop/orders/OrderPlacementServiceTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import com.example.shop.inventory.StockQuery;

class OrderPlacementServiceTest {

    private static final Instant FIXED_AT =
            Instant.parse("2026-01-01T09:00:00Z");

    private static Clock testClock() {
        return Clock.fixed(FIXED_AT, ZoneOffset.UTC);
    }

    @Test
    void scenarioAPlacesOnlyItsOwnOrder() {
        ScenarioData scenario = ScenarioData.newOrder();
        List<Order> saved = new ArrayList<>();
        List<Object> published = new ArrayList<>();
        StockQuery hasStock = (sku, quantity) -> true;
        OrderStore repo = saved::add;
        ApplicationEventPublisher events = published::add;
        OrderPlacementService service = new OrderPlacementService(
                hasStock, repo, events, testClock());

        Order placed = service.place(scenario.command());

        assertEquals(scenario.orderId(), placed.id());
        assertEquals(FIXED_AT, placed.placedAt());
        assertEquals(1, saved.size());
        assertEquals(scenario.orderId(), saved.get(0).id());
        assertEquals(1, published.size());
        OrderPlaced event = assertInstanceOf(
                OrderPlaced.class, published.get(0));
        assertEquals(scenario.orderId(), event.orderId());
    }

    @Test
    void scenarioBOutOfStockHasNoOwnSideEffects() {
        ScenarioData scenario = ScenarioData.newOrder()
                .withQuantity(6);
        List<Order> saved = new ArrayList<>();
        List<Object> published = new ArrayList<>();
        StockQuery noStock = (sku, quantity) -> false;
        OrderPlacementService service = new OrderPlacementService(
                noStock, saved::add, published::add, testClock());

        assertThrows(IllegalStateException.class,
                () -> service.place(scenario.command()));

        assertTrue(saved.isEmpty());
        assertTrue(published.isEmpty());
    }
}
```

The two tests cannot see each other's `saved` or `published` lists because each call creates **two separate lists and two separate service instances**. `FIXED_AT` is an immutable `Instant`, so sharing it is safe.

### 6.1. Why Not Use One `static List<Order>` and Call `clear()`?

With a shared list, Test A could append right after Test B called `clear()`; parallel runs race immediately. Even sequentially, an aborted test can leave stale entries behind. The cleaner solution is **never sharing a mutable recorder**.

### 6.2. Never Let Another Scenario's Data Leak into Assertions

A fragile test:

```java
// Wrong if the repository or fake store holds shared data:
assertEquals(1, allOrders.size());
```

In tests with shared storage, filter by `scenario.orderId()` or a test-owned namespace. If you truly want to assert "only one order exists system-wide", that strong assumption demands a completely clean, exclusive environment — never infer it from one test's fixture inside a shared-DB suite.

## 7. `@ApplicationModuleTest`: Spring Contexts Can Be Cached

JUnit Jupiter defaults to a fresh test instance per test method, whereas Spring Test routinely **caches `ApplicationContext`** across tests with matching configurations. Singleton beans with mutable fields survive across test methods.

In `@ApplicationModuleTest` for `orders`, favor stateless collaborators whenever the goal is verifying Spring wiring and event publication.

### 7.1. Test-Only Config Holding No Global Recorder

`src/test/java/com/example/shop/orders/OrderModuleScenarioConfig.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import com.example.shop.inventory.StockQuery;

@TestConfiguration(proxyBeanMethods = false)
class OrderModuleScenarioConfig {

    @Bean
    @Primary
    StockQuery stockQuery() {
        return (sku, quantity) ->
                "SKU-001".equals(sku) && quantity <= 5;
    }

    @Bean
    @Primary
    OrderStore orderStore() {
        // Do not store Orders across tests:
        // this suite targets wiring/events, not DB persistence.
        return order -> {};
    }

    @Bean
    @Primary
    Clock fixedClock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T09:00:00Z"),
                ZoneOffset.UTC
        );
    }
}
```

`StockQuery` is `inventory`'s published API. The test neither imports `inventory.internal.StockJpaRepository` nor mutates external module state. Beans in `@TestConfiguration` live strictly in test scope; when a project already defines matching bean names/implementations, configure bean replacement/`@Primary` appropriately to avoid ambiguity.

### 7.2. Isolated Data per Module Scenario

`src/test/java/com/example/shop/orders/OrderModuleScenarioTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderModuleScenarioConfig.class)
class OrderModuleScenarioTest {

    @Autowired
    OrderPlacementService service;

    @Test
    void acceptedScenarioPublishesItsOrderId(
            PublishedEvents published) {
        ScenarioData scenario = ScenarioData.newOrder();

        Order result = service.place(scenario.command());

        assertThat(result.id()).isEqualTo(scenario.orderId());
        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                    assertThat(event.orderId())
                            .isEqualTo(scenario.orderId()));
    }

    @Test
    void rejectedScenarioDoesNotPublishOrderPlaced(
            PublishedEvents published) {
        ScenarioData scenario = ScenarioData.newOrder()
                .withQuantity(6);

        assertThrows(IllegalStateException.class,
                () -> service.place(scenario.command()));

        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

The two scenarios have **distinct `orderId`s** and keep no mutable order/event recorder inside the singleton test config. Spring Modulith's `PublishedEvents` observes events collected by the framework for that test; never accumulate events across methods in a `static List<Object>`.

Note that `anySatisfy` proves **at least one matching event**, not that the exact count is one. If exact-once publication is required, add a count assertion using the API of your Spring Modulith version.

### 7.3. When You Must Inspect State on a Fake Spring Bean

If a module test needs to assert `OrderStore.save(...)` was called, do not replace the no-op repo with a singleton `ArrayList<Order>` shared uncontrolled across tests.

Options:

1. **Dedicated unit test:** construct a local fake `OrderStore` inside each method — easiest to isolate and read.
2. **Spring module test:** use a mock/test double with lifecycle and reset managed by the test framework, verified before enabling parallel execution.
3. **Persistence test:** use a real repository with transaction/row isolation.

`@DirtiesContext` can be used when a context genuinely must be rebuilt due to special configuration state, but it is expensive. It **does not automatically wipe databases, brokers, static variables, external caches, or files**. Never rely on it as a default bandage for fixture leaks.

## 8. Database: Namespace by ID, or Isolate by Transaction/Schema

### 8.1. A Shared Database Does Not Mean Shared Scenario Data

Suppose tests share one PostgreSQL instance from Testcontainers. At the **infrastructure** level, the container is shared; at the **data** level, each scenario owns its own rows.

Illustrative migration:

```sql
CREATE TABLE customer_orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    placed_at TIMESTAMPTZ NOT NULL
);
```

A save/read test can allocate a fresh `orderId`, write its own row, and delete that exact ID:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class OrderDatabaseIsolationIT {

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsAndReadsOnlyItsOwnRow() {
        UUID orderId = UUID.randomUUID();
        Instant at = Instant.parse("2026-01-01T09:00:00Z");

        try {
            jdbc.update(
                "INSERT INTO customer_orders "
                + "(id, sku, quantity, placed_at) VALUES (?, ?, ?, ?)",
                orderId, "SKU-001", 2, Timestamp.from(at)
            );

            Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM customer_orders WHERE id = ?",
                Integer.class,
                orderId
            );
            assertEquals(1, count);
        } finally {
            jdbc.update(
                "DELETE FROM customer_orders WHERE id = ?", orderId);
        }
    }
}
```

**Preconditions for this example:** the project needs a `DataSource`, Spring JDBC, the migration, and a database driver supporting `UUID` and timestamps. This test illustrates ownership/cleanup, **not that production repositories/queries work**, because the SQL sits in the test. When testing a repository, call the production method with proper contrast data.

`try/finally` reduces the chance of leftover rows, yet does not guarantee cleanup succeeds if the connection/transaction failed or the process terminated abruptly. CI still needs a test DB environment capable of clean reinitialization after aborted runs.

### 8.2. Picking the Right Isolation Strategy

| Strategy | How it works | Limits to know |
| --- | --- | --- |
| Per-scenario ID | `UUID.randomUUID()` or namespaced deterministic ID | Still needs cleanup; assertions must filter by ID |
| Test transaction rollback | `@Transactional` on Spring test when operations share the transaction | `REQUIRES_NEW`, async listeners, or external services may not roll back |
| `@Sql` before/after test | Sets up/cleans up exact rows/objects | Static SQL scripts reuse IDs and can collide under parallel execution |
| Dedicated schema | Each test class/scenario gets its own schema | Must run migrations and configure schema/search path |
| Dedicated container/database | Truly separated database resources | Startup cost; does not isolate external brokers/caches |
| DB snapshot/restore | Resets state between tests | Expensive and can race if tests share the DB |

When a test must verify a **real commit**, a `@Transactional` test rolling back at the end of the method can mask what you want to check. Use a committing test or read in a new transaction paired with explicit cleanup. Conversely, when testing repository logic within one transaction, rollback tests are often convenient and sufficient.

### 8.3. `@Transactional` Does Not Isolate the Entire System

In Spring Test, transactions managed for `@Transactional` test methods normally roll back at test end (unless configured to commit). However:

- Code using `REQUIRES_NEW` can commit independently.
- Async listeners run on another thread and do not join the test-managed transaction.
- HTTP/brokers/Redis/files sit outside that database transaction.
- Code querying the DB on another thread/connection cannot see uncommitted rows.
- Tests checking **post-commit** state need a different strategy from rollback tests.

Never slap `@Transactional` onto every integration test assuming all state is now isolated.

### 8.4. `@Sql` and Per-Scenario Datasets

`@Sql` is handy when you need stable DB state such as "one placed order and one cancelled order". However, two static SQL scripts running in two parallel tests can collide on primary keys.

When using `@Sql` on a test class:

```java
@Sql(
    scripts = "/test-data/orders/scenario-placed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Sql(
    scripts = "/test-data/orders/scenario-cleanup.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
```

This illustrative annotation snippet requires importing `org.springframework.test.context.jdbc.Sql` and placing it on a real test class/method. The cleanup script must delete **only the IDs inserted by setup**, never full-table `DELETE FROM customer_orders`. With parallel tests and scripts sharing IDs, use dedicated schemas/transactions or switch to dynamic per-scenario ID setup.

### 8.5. Testcontainers Only Provides Infrastructure

Testcontainers launches a DB/broker with a specific image/version in test environments, yet **never automatically cleans rows, topics, queues, or caches across scenarios**. Even when containers are shared per class or suite, manage fixtures via IDs, schemas/namespaces, or rollbacks.

When production DB engine behavior matters (constraints, locking, isolation, SQL dialects), run a compatible engine/version instead of assuming an in-memory DB behaves identically.

## 9. Two Scenarios Sharing a DB: How to Avoid Misreading Results

Suppose Test A persists order `A` in `PLACED` and Test B persists order `B` in `CANCELLED`. An assertion like:

```java
// Likely wrong in a shared-DB test suite:
assertEquals(1, jdbc.queryForObject(
    "SELECT COUNT(*) FROM customer_orders",
    Integer.class));
```

The total row count changes whenever another test runs. The right question is:

```java
Integer ownRows = jdbc.queryForObject(
    "SELECT COUNT(*) FROM customer_orders WHERE id = ?",
    Integer.class,
    myScenarioOrderId);
assertEquals(1, ownRows);
```

**Note:** this asserts scenario-owned state, not a production repository test. For a feature like "return all `PLACED` orders", invoke the real repository with sufficient contrast data. Never rewrite a test query to `WHERE id = ?` if the feature under test is a *global* query.

### 9.1. Isolation Must Not Strip Tests of Bug-Catching Power

Sometimes a test needs **two distinct records inside the same scenario** to catch a missing filter:

```text
Scenario FIND-PLACED:
  Row A: status=PLACED
  Row B: status=CANCELLED
  When: OrderQuery.findPlacedOrders()
  Then: only A, not B
```

Both rows should **belong to the same scenario**, carrying unique IDs and cleaned up together. Isolation does not mean creating only one row: data must be **minimal yet sufficient to distinguish right behavior from wrong**.

### 9.2. Distinguish Scenario IDs from Business IDs

Avoid adding a `testScenarioId` column to production tables purely to ease test cleanup when the domain has no need for it. Instead:

- Generate unique business IDs for each test's records.
- Use dedicated test schemas/databases when complex multi-row joins are involved.
- Use temporary test tables or test-harness metadata if your test architecture supports it.
- For tenant security, never invent "fake tenants" to bypass real access policies.

## 10. Events: Isolating Data Across Producer, Broker, and Consumer

An event can traverse several stages:

```mermaid
flowchart TD
    S["Scenario A: orderId=A, eventId=EA"] --> P["orders publishes OrderPlaced"]
    P --> R["Publication registry/outbox if configured"]
    R --> B["Broker or event infrastructure"]
    B --> C["billing consumer"]
    C --> DB["Receipt/side effect for EA"]
    DB --> AS["Assertion sees only EA/A"]
    AS --> CL["Clean up exact EA/A after completion"]
```

In a producer `@ApplicationModuleTest`, checking `PublishedEvents` for an event carrying the scenario's `orderId` is often enough. In a listener integration test, however, assert **the event finished processing and side effects match the exact ID**, not merely "it was published".

### 10.1. Event Identity and Correlation

A logical event has a stable `eventId`:

- When the broker redelivers the same event, **preserve `eventId`** so the consumer detects duplicates.
- When Scenario B triggers a new logical event, use a **different `eventId`**.
- Correlation IDs link a business flow and help filter logs/outputs per test.
- Never use correlation IDs as a dedup key across all events in a workflow.

If the current event contract contains only `orderId`, track scenarios by `orderId` as in the `OrderPlaced` example. When adding `eventId`/correlation to contracts, review backward compatibility and how the publication registry/broker assigns IDs; never conflate those IDs solely because both are UUIDs.

### 10.2. Cleaning Up the Scenario's Own Events

Example strategies:

| Context | Sound isolation | What to avoid |
| --- | --- | --- |
| Unit publisher | Local `List<Object>` per method | `static List<Object> PUBLISHED` |
| `@ApplicationModuleTest` | `PublishedEvents` and unique input IDs | Inferring from an earlier test's events |
| Consumer unit test | Fresh dedup/receipt fake per test | Singleton processed-ID set across tests |
| Broker integration | Test topic/queue/group/namespace or correlation filtering | Shared consumer state asserting "global queue is empty" |
| Event DB/outbox | Dedicated event IDs/receipt rows, scoped cleanup | Wiping all publication state while other tests run |

### 10.3. Async Listeners: Wait for a **Completion Condition**, Not Fixed Time

When using `@ApplicationModuleListener` or post-commit listeners, Test A may finish before the consumer writes to the DB. If Test B starts and clears A's data, lingering side effects from A can surface inside B.

Tests should:

1. Emit an event carrying a scenario-owned ID.
2. Wait on an observable condition tied to that ID: receipt, row, or business state.
3. Enforce a finite timeout and fail clearly if the condition never materializes.
4. Clean up only after final state has settled.
5. Account for redelivery, delays, and contention per the real contract.

Replace `Thread.sleep(100)` with bounded polling or a test utility like Awaitility **if the dependency is already available**; timeouts are not fixes for broken listeners. When testing publication-registry rollbacks/retries, run the real infrastructure/transactions instead of a fake event publisher.

### 10.4. Idempotency Tests: Intentionally Repeat an ID *Inside One Scenario*

A duplicate-delivery test must send the same `eventId` **twice**, because that triggers deduplication. This does not contradict isolation:

```text
Scenario DUPLICATE-EVENT-001:
  Given: receipt store does not yet contain EA
  When: deliver EA, then deliver EA again
  Then: business side effect occurs exactly once

Scenario NEW-EVENT-002:
  Given: separate receipt store without EB
  When: deliver EB
  Then: event EB is processed independently
```

The mistake is reusing a receipt store that already contains `EA` from an **earlier scenario**, making the new test mistake a fresh event for a duplicate.

## 11. JUnit Lifecycle and Parallel Tests: Limits of Each Mechanism

JUnit Jupiter creates **one test class instance per test method** (`PER_METHOD`) by default. This isolates instance fields, yet does not automatically isolate:

- `static` fields.
- Spring singletons / cached contexts.
- Database schemas, brokers, Redis, files, system properties.
- External processes or a shared backend.

### 11.1. When Is `@BeforeEach` Enough?

Example:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class FreshScenarioPerMethodTest {

    private ScenarioData scenario;

    @BeforeEach
    void setUp() {
        scenario = ScenarioData.newOrder();
    }

    @Test
    void receivesItsOwnScenarioId() {
        assertNotNull(scenario.orderId());
    }
}
```

Under default `PER_METHOD`, this field belongs to the method's instance. Still, multiple tests can share a DB/queue, so isolation at those external resources remains necessary. If only one method uses a scenario, declaring a local variable directly inside the test is often clearer.

### 11.2. `PER_CLASS` and Parallel Execution

`@TestInstance(TestInstance.Lifecycle.PER_CLASS)` shares the test instance across multiple methods. If mutable fields exist, pay close attention to resets and concurrency. Even when test methods do not run in parallel under a given configuration, **never rely on execution order** to share `Given` state across tests.

`@Execution(SAME_THREAD)` or `@ResourceLock` can coordinate concurrency inside one JUnit engine, yet provides zero isolation against **other CI processes**, external containers, or application listeners running on separate threads. These tools reduce contention when a resource must unavoidably be shared; they do not replace cleanup and namespacing.

### 11.3. Sequential Execution Does Not Cure Leaked Data

Reducing parallelism is a diagnostic tool: if a failure vanishes sequentially, contention is likely. Still, a DB row left behind by an earlier test will break a later test even with zero concurrent threads.

**Stronger criterion:** every scenario prepares its own `Given`, asserts by ownership, and can run repeatedly in any order without an earlier test setting the stage.

## 12. File, Cache, and HTTP Fixtures Need Their Own Identities Too

### 12.1. `@TempDir` for Files

Never write every test to `/tmp/order-result.json`, where tests overwrite or delete each other's files. Use `@TempDir`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class OrderExportTest {

    @TempDir
    Path outputDir;

    @Test
    void fileBelongsOnlyToThisTest() throws Exception {
        Path file = outputDir.resolve("order.csv");
        Files.writeString(file, "orderId,sku\nA,SKU-001\n");
        assertEquals(
                "orderId,sku\nA,SKU-001\n",
                Files.readString(file)
        );
    }
}
```

This test isolates the file path instead of using a global filename. When testing a real file-writing service, inject the output directory or valid test configuration instead of only asserting content written by the test itself.

### 12.2. Redis/Caches

If a module uses a cache, keys should carry proper business scope. In tests:

- Use test-specific prefixes/namespaces where supported by infrastructure.
- Delete only keys created by the scenario.
- Never call `FLUSHALL` on a shared Redis instance.
- When testing cache invalidation, call the production method and inspect outcomes through properly scoped APIs/caches.

### 12.3. Mock HTTP Servers

An HTTP stub server can retain request counts or stub mappings from earlier tests. Tests need explicit server/stub lifecycles, request matching keyed by scenario ID, and resets only when no other test is active. Never reset a global server while another test is awaiting a response.

### 12.4. Clocks and System Properties

Constant `Instant`s and `Clock.fixed(...)` are immutable fixtures safe to share. However, `TimeZone.setDefault(...)` or `System.setProperty(...)` mutates global JVM state: one test changes conditions for others. Prefer injecting `Clock`/configuration into components instead of mutating globals; if forced to mutate globals, restore them cleanly and disable concurrent execution.

## 13. Design Data Around the **Test Goal**, Not Merely the Resource

Isolation must not make tests shallow:

| Scenario | Given to create | What to observe | Appropriate isolation |
| --- | --- | --- | --- |
| Invalid quantity | One invalid command + local fakes | No `StockQuery` call, no save/event | Unit method scope |
| Successful order placement | One valid command + `StockQuery` true | Order/event with matching ID | Local fakes or stateless module test |
| Out of stock | Valid command + `StockQuery` false | No save/event | Local fakes or module test |
| DB status filter | One `PLACED` and one `CANCELLED` | Production query excludes `CANCELLED` | Two rows in same scenario, distinct IDs |
| Entity ID assignment | One command + real repository | ID saved and queried back | Transaction/DB namespace |
| Duplicate event consumer | Same `eventId` delivered twice | One side effect | Scenario-isolated receipt state |
| Async event listener | Unique event/correlation ID | Side effect finishes for exact ID | Broker/DB scope + wait condition |
| Transaction concurrency | Two operations contending for state | No invariant violation | Two transactions, real isolation/locks |
| Architectural verification | Zero business data needed | Dependency/module rules PASS | Independent JUnit structural test |

A "filter `PLACED` orders" test needs **two contrast records within the same scenario**. If you start with a clean DB and insert only `PLACED`, a broken implementation missing the filter still PASSES. Data isolation must never come at the expense of bug detection.

## 14. Structural Verification Is a Gate Independent of Business Data

In Spring Modulith, verifying boundaries:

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

This test needs not a single `Order` or database fixture. It analyzes static dependencies, such as whether `orders` touches `inventory.internal.StockJpaRepository` or violates `allowedDependencies`.

**Two distinct layers:**

- `ApplicationModules.verify()` protects **static architectural boundaries**.
- Unit/module/event/database tests protect **behavior and state**, including isolation across scenarios.

If event/database tests PASS while the structural test is skipped, you cannot claim module boundaries are valid. If the structural test PASSES while two scenarios share DB rows and trample each other, that is still a test-data bug.

### 14.1. Never Cross Module Boundaries to Build Fixtures

The `orders` module should not import `inventory.internal.StockJpaRepository` merely to seed data for unit/module tests. Use a fake `StockQuery` via the published API. When real integration with `inventory` is required, set up state via public contracts or test infrastructure owned by `inventory` with explicit isolation.

Never expose all of `inventory.internal` via `@NamedInterface` or loosen `@ApplicationModule(allowedDependencies = ...)` solely for convenient test setup.

### 14.2. Negative Architectural Probe

On a test branch, add an illegal import from `orders` production code to a `public` type in `inventory.internal`. Under default package detection/policy, Java may compile while `ApplicationModules.verify()` must FAIL and the CI required check must FAIL.

Restore the code to use `inventory.StockQuery` and re-run structural and behavioral suites. Never merge illegal dependencies. This probe validates the architectural gate, which is **distinct from** cross-scenario data isolation tests.

## 15. CI: Testing Isolation Under Real Conditions

A pipeline must surface isolation bugs rather than hiding them by skipping tests or permanently serializing everything without investigating root causes.

```mermaid
flowchart TD
    PR["Commit / Pull request"] --> C["Compile main and tests"]
    C --> A["ApplicationModules.verify(): structural"]
    A -->|"FAIL"| F["CI FAIL"]
    A --> U["Unit: local scenario fixtures"]
    U --> M["@ApplicationModuleTest: stateless beans"]
    M --> E["Event tests: own IDs & completion"]
    E --> D["DB/integration: isolation & cleanup"]
    D --> G["Required checks PASS"]
    U -->|"FAIL"| F
    M -->|"FAIL"| F
    E -->|"FAIL"| F
    D -->|"FAIL"| F
```

### 15.1. Maven and Gradle Commands

With Maven Wrapper and JUnit Jupiter/Surefire configured:

```bash
# Confirm structural test executes.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run configured lifecycle for the project's tests.
./mvnw -B verify
```

With Gradle Wrapper where `test` has `useJUnitPlatform()`:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

Maven and Gradle commands are **two build-tool alternatives**. `mvn verify` runs `*IT` only when Maven Failsafe/matching lifecycle plugins are configured. `gradle check` runs custom `integrationTest` tasks only when wired into the task graph; multi-project builds must target the subproject containing the tests.

### 15.2. Re-Run to Diagnose, Never as the Sole Standard

```bash
# Maven: run one test alone, then full suite.
./mvnw -Dtest=OrderPlacementServiceTest test
./mvnw -B test

# Or Gradle:
./gradlew test --tests 'com.example.shop.orders.OrderPlacementServiceTest'
./gradlew test --rerun-tasks
```

If an isolated test PASSES yet the full suite FAILS, investigate leftover state before increasing timeouts. Repeated runs or enabling parallelism in a controlled test environment help expose races. Not every integration test has to run in parallel: tests targeting an exclusive resource can be serialized and clearly documented.

### 15.3. What Must CI Reports Show?

- `ModuleArchitectureTest` actually executed, not skipped.
- Unit tests build isolated state with zero execution-order dependence.
- `@ApplicationModuleTest` asserts events keyed by scenario ID.
- DB/integration tests provide logs, valid migrations/schema, and cleanup/rollback strategies.
- Failures exit non-zero, and required checks block merges.
- No `-DskipTests`, Gradle `-x test`, `ignoreFailures`, `continue-on-error: true`, or shell commands swallowing errors.

Maven test reports usually live under `target/surefire-reports`; if Failsafe is configured, also check `target/failsafe-reports`. On Gradle, inspect `build/test-results/<task>` and `build/reports/tests/<task>`. Exact paths depend on multi-project/custom task setups.

## 16. When Tests Remain Flaky: Diagnostic Matrix

| Symptom | Possible shared source of failure | How to isolate |
| --- | --- | --- |
| Test B FAILS only after Test A | Static fixture, fake singleton, leftover DB row | Compare isolated vs. full-suite runs; locate state outside B |
| Module test receives an extra event | Shared recorder, async listener, unprocessed publication | Use unique event/order IDs; inspect lifecycles |
| Two DB tests both fail with duplicate key | Shared fixed ID, broken cleanup | Unique per-scenario IDs/schemas; verify test ownership |
| Test deletes another test's data | Whole-table `TRUNCATE`/`DELETE` on shared DB | Delete by ID or use stronger isolation |
| Test FAILS only under parallel execution | Two flows mutating the same resource | Check transaction/consumer/resource namespaces |
| Test PASSES with `@DirtiesContext` then FAILS again later | Unisolated bean state or lingering external state | Inspect DB/brokers/statics/caches instead of relying solely on context refresh |
| Listener from earlier test writes late | Async completion not awaited | Wait on state/receipt keyed by event ID before cleanup |
| Redis/HTTP tests mix up responses | Shared keys or stub mappings | Namespace and reset within proper scope |
| Timezone differs on CI | Global JVM timezone/state | Inject explicit `Clock`/ZoneId/Locale |
| Test stays green even when repository drops filter | Missing contrast data | Include both expected and excluded rows |
| CI build is green while integration tests never ran | Missing task/engine/filter | Read test reports; fix quality gates |

**Diagnostic sequence:** confirm the intended test ran → identify `Given` and resources owned by the test → search for state outliving the method → check async actions/transactions → fix isolation → re-run affected tests and full suite.

## 17. Hands-On Exercise: Isolating Three Scenarios Sharing Infrastructure

**Context:** `ShopApplication` with `orders` and `inventory`. Two order-placement scenarios share a Spring Test context; one DB integration test shares a DB container with other tests. Adjust field/entity names for your real project.

### Part A — Map Ownership for Each Scenario

1. List all inputs and mutable resources: commands, repositories, event recorders, DB rows, brokers, caches.
2. Name scenarios `PLACE-A`, `OUT-OF-STOCK-B`, and `READ-DB-C`.
3. Define each scenario's unique IDs and where its state is stored/deleted.
4. Distinguish which infrastructure is shared (**Spring context/DB container**) from which data must be separated.
5. Write `Given–When–Then` and ownership/cleanup rules for each scenario.

### Part B — Unit Tests with Local Fixtures

1. Create `ScenarioData.newOrder()` inside each test.
2. Create `List<Order> saved`, `List<Object> published`, and a new service inside each method.
3. Test A asserts one order/event matching its `orderId`.
4. Test B uses `StockQuery` returning false and asserts zero saves and zero events.
5. Reorder/repeat the tests to confirm zero shared mutable state.

### Part C — Module Tests with Spring Context Caching

1. Create `OrderModuleScenarioConfig` with stateless `StockQuery`/`OrderStore` and `Clock.fixed`.
2. Each `@ApplicationModuleTest` builds a command with a unique ID and invokes the real service.
3. Use `PublishedEvents` to verify each test's own event ID.
4. Confirm the out-of-stock test sees no events from the successful test.
5. If stateful mocks/fakes are used, document lifecycle/resets and test behavior when the Spring context is cached.

### Part D — Database and Event Integration

1. Create a schema/migration with an explicit primary key.
2. Test C inserts a row with a fresh UUID, queries by that ID, and cleans up that exact row.
3. Create another test using the same DB container with a different ID; confirm neither interferes with Test C.
4. For listeners, publish an event with its own ID/correlation and wait for the side effect matching that ID to settle before cleanup.
5. When testing duplicate delivery, send the **same logical event ID twice inside its own scenario**, never reusing dedup state from another scenario.
6. When rollback tests cannot observe commits, pick transaction/isolation settings matching the test objective.

### Part E — Architecture and CI

1. Run `ModuleArchitectureTest` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Test an invalid production dependency into `inventory.internal` on a test branch, confirming both the architectural test and CI FAIL.
3. Fix via `StockQuery` and re-run full unit/module/event/DB suites.
4. Inspect reports to confirm tests were not skipped and no gate swallows failures.
5. Document in the PR how each resource type is isolated and how to reproduce any failure.

### Acceptance Checklist

- [ ] Each scenario has a self-contained `Given–When–Then` independent of other tests.
- [ ] Each test owns its IDs and mutable fixtures; expected IDs are used consistently.
- [ ] Scoped cleanup/rollback exists without deleting parallel tests' data.
- [ ] Fresh objects/thread safety are not mistaken for DB/broker/cache isolation.
- [ ] `@ApplicationModuleTest` avoids mutable singleton test beans leaking state.
- [ ] `PublishedEvents` or event consumer assertions filter by scenario ID.
- [ ] Async listeners complete or reach observable state before cleanup runs.
- [ ] DB/integration tests use matching engines/schemas with explicit transaction strategies.
- [ ] Datasets include both positive and negative contrast rows to catch logic bugs, not mechanical minimalism.
- [ ] `orders` tests never import `inventory.internal` to seed data.
- [ ] Both structural `ApplicationModules.verify()` and behavioral tests run as CI required checks.
- [ ] Outcomes remain order-independent across equivalent environments.

## 18. Self-Check Questions

1. Is creating a `new Order` in every test enough by itself to prevent data leaks across tests? Why or why not?
2. Why can a shared `ConcurrentHashMap` still cause test coupling despite being thread-safe?
3. How do per-scenario identifiers enable isolation in database and event tests?
4. When are constant UUIDs appropriate, and when do you need fresh UUIDs or separate schemas?
5. Do `@ApplicationModuleTest` and JUnit's default per-method test instance guarantee singleton test beans are recreated per method?
6. Can a `@Transactional` test roll back side effects in an `@ApplicationModuleListener` thread or an external HTTP service?
7. Why can `@Sql` using static IDs hit unique constraints during parallel test runs?
8. Does running Testcontainers with a shared DB automatically keep every test's data clean?
9. When a delayed event arrives after Test A finishes, how can it corrupt Test B's data?
10. In integration tests, how do you distinguish "the publisher emitted an event" from "the listener committed its side effect"?
11. Why does filtering a query by scenario ID not replace testing a "find all placed orders" feature with two contrast rows?
12. Why does `ApplicationModules.verify()` PASSING not prove database tests are isolated?
13. When Test B FAILS only after A, which resources should you investigate before reaching for `@DirtiesContext` or disabling parallelism?
14. Does a CI `BUILD SUCCESS` missing `OrderModuleScenarioTest` from its report qualify as a complete quality gate?

**Key Takeaway:** Isolating data across scenarios means giving **each test ownership of its own `Given`, identifiers, mutable state, observable outcomes, and cleanup**. Spring contexts or database infrastructure may be shared safely as long as scenario state never mixes; explicitly account for transactions, event timing, brokers, caches, and parallel execution. Pair isolation in unit/`@ApplicationModuleTest`/event/DB integration tests with `ApplicationModules.verify()` and CI required checks to protect both business behavior and architectural boundaries.
