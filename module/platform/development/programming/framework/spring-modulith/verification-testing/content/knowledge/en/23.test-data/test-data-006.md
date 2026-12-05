# Never Use Shared Mutable Fixtures

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verify Spring Modulith boundaries with `ApplicationModules` and module dependency rules; practice `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent illegal dependencies and regressions.

## 1. The Problem: Tests PASS Alone Yet FAIL in the Full Suite

Suppose the `orders` module has two tests:

- Test A cancels a placed order.
- Test B verifies a new order is in the `PLACED` state.

To save a few lines, the test author declares `static final Order PLACED_ORDER` and uses the same object in both tests. Test A calls `cancel()`, mutating the object's state. Test B runs afterward and sees `CANCELLED` instead of `PLACED`. When Test B runs by itself, the static variable is freshly initialized and the test PASSES again.

This is the **shared mutable fixture** bug. It is dangerous because:

1. One test can leave behind mutated state that corrupts another test.
2. Outcomes depend on **execution order** or how JUnit schedules tests across threads.
3. Tests easily turn green on a laptop yet red on CI, or vice versa.
4. Developers may blame domain logic, the Spring context, or the database when **test setup** is actually at fault.
5. Unstable results create pressure to disable `@ApplicationModuleTest`, skip integration tests, or weaken quality gates.

**Core lesson:** You may **share immutable data**, but never share **mutable state** across tests without clear isolation boundaries.

### Objectives

After this lesson, you will be able to:

1. Spot shared mutable fixtures across Java objects, builders, collections, Spring singleton beans, event recorders, and databases.
2. Distinguish `static final` (constant reference) from a **genuinely immutable object**.
3. Design test-data factories/builders that always return fresh instances per test, using defensive copies when needed.
4. Understand the scopes of JUnit `@TestInstance`, `@BeforeEach`, parallel execution, and Spring Test `ApplicationContext` caching.
5. Test `@ApplicationModuleTest` and `PublishedEvents` without relying on state leaking from earlier tests.
6. Set up isolation for databases, IDs, event listeners, files, and external resources.
7. Keep `ApplicationModules.verify()` alongside behavioral quality gates reliable on CI.

## 2. "Shared" and "Mutable" Are Two Independent Axes

Not every `static` field is bad, and not every recreated object is automatically safe.

| Data | Shared across tests? | Mutable? | Assessment |
| --- | --- | --- | --- |
| `static final UUID ORDER_ID` | Yes | No, `UUID` is immutable | Usually safe for **in-memory unit tests** |
| `static final Instant FIXED_TIME` | Yes | No | Safe for assertions |
| `static final String SKU` | Yes | No | Safe |
| `static final Order PLACED_ORDER`, mutated by `Order.cancel()` | Yes | Yes | **Dangerous** |
| `static final List<Order> ORDERS = new ArrayList<>()` | Yes | Yes | **Dangerous** |
| `List.of(...)` holding immutable elements | Yes | No, per list/element API | Safe to share |
| `List.of(mutableOrder)` | Yes | Elements remain mutable | Cannot be considered deeply immutable |
| `new OrderFixtures.placed()` inside each test | No | Yes, but owned solely by that test | Usually safe |
| Spring singleton `@Bean` holding a mutable `ArrayList`/`HashMap` | Yes across cached contexts | Yes | Prone to state leakage |
| Shared database container | Yes | Writable | Safe only when state is isolated |

### 2.1. `final` Does Not Make an Object Immutable

Java:

```java
final List<String> names = new ArrayList<>();
names.add("first");  // Valid: only forbids reassigning the names reference.
```

Similarly:

```java
static final Order ORDER = OrderFixtures.placed();
ORDER.cancel(Instant.parse("2026-01-01T09:10:00Z")); // Still mutates state.
```

`final` here locks the **reference**, not the fields or objects that the reference points to.

### 2.2. Shallow Immutability vs. Deep Immutability

A Java `record` with a `List` field does not automatically become deeply immutable:

```java
record CartSnapshot(List<String> skus) {}

List<String> source = new ArrayList<>();
source.add("SKU-001");
CartSnapshot snapshot = new CartSnapshot(source);
source.add("SKU-002");  // snapshot.skus() sees the change too.
```

If you need a stable snapshot of test data, defensively copy inside the constructor:

```java
import java.util.List;

record CartSnapshot(List<String> skus) {
    CartSnapshot {
        skus = List.copyOf(skus);
    }
}
```

`List.copyOf` prevents adding/removing elements and detaches the list from its source, yet **does not freeze mutable objects held inside the list**. For instance, `List<Order>` still holds `Order`s on which someone can call `cancel()`. The solution is using immutable elements/snapshot DTOs or creating proper domain copies.

## 3. A Stateful Domain Example Showing Leakage Bugs

Illustrative application at `com.example.shop`:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── Order.java
│   ├── OrderStatus.java
│   └── OrderPlacementService.java
├── inventory/
│   ├── StockQuery.java
│   └── internal/StockJpaRepository.java
└── billing/
    └── ...

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/
    ├── OrderFixtures.java
    ├── OrderFixtureIsolationTest.java
    └── OrderModuleTest.java
```

Under Spring Modulith's default module detection, `orders`, `inventory`, and `billing` are direct application modules beneath the root package. `orders` is allowed to interact with `inventory` via the published `StockQuery` API when policy permits; it needs no knowledge of `inventory.internal.StockJpaRepository`.

### 3.1. Status Enum

`src/main/java/com/example/shop/orders/OrderStatus.java`:

```java
package com.example.shop.orders;

public enum OrderStatus {
    DRAFT, PLACED, CANCELLED
}
```

### 3.2. Mutable Aggregate Enforcing Invariants

`src/main/java/com/example/shop/orders/Order.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Order {

    private final UUID id;
    private final String sku;
    private final int quantity;
    private OrderStatus status = OrderStatus.DRAFT;
    private Instant placedAt;
    private Instant cancelledAt;

    private Order(UUID id, String sku, int quantity) {
        this.id = Objects.requireNonNull(id, "id");
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public static Order draft(UUID id, String sku, int quantity) {
        return new Order(id, sku, quantity);
    }

    public void place(Instant at) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only DRAFT may be placed");
        }
        placedAt = Objects.requireNonNull(at, "placedAt");
        status = OrderStatus.PLACED;
    }

    public void cancel(Instant at) {
        if (status != OrderStatus.PLACED) {
            throw new IllegalStateException("Only PLACED may be cancelled");
        }
        Instant when = Objects.requireNonNull(at, "cancelledAt");
        if (when.isBefore(placedAt)) {
            throw new IllegalArgumentException("Cancellation before placement");
        }
        cancelledAt = when;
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

This model implements the `DRAFT → PLACED → CANCELLED` state machine. This is an **illustrative domain for the lesson**, not a state machine imposed by Spring Modulith. In a real codebase, transitions and cancellation rules must match actual business logic.

## 4. Anti-Pattern: One Mutable Aggregate Across Multiple Tests

### 4.1. Bad Example to Recognize

The snippet below is an **anti-pattern** — do not copy it into your main test suite:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class BadSharedOrderTest {

    // Wrong: final only locks the reference; the Order instance remains mutable.
    private static final Order SHARED_PLACED = placedOrder();

    private static Order placedOrder() {
        Order order = Order.draft(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                "SKU-001", 2);
        order.place(Instant.parse("2026-01-01T09:00:00Z"));
        return order;
    }

    @Test
    void cancellationChangesTheSharedFixture() {
        SHARED_PLACED.cancel(Instant.parse("2026-01-01T09:10:00Z"));
        assertEquals(OrderStatus.CANCELLED, SHARED_PLACED.status());
    }

    @Test
    void expectsFixtureStillPlaced() {
        // May PASS when run alone and FAIL if cancellation test ran first.
        assertEquals(OrderStatus.PLACED, SHARED_PLACED.status());
    }
}
```

**Never treat this example's execution order as deterministic.** JUnit Jupiter does not guarantee a default execution order among test methods; **order dependence itself** is the bug to fix. If two tests run in parallel, data races occur too.

The problem is not the class name, assertion, or `Instant`. It is **one mutable object held simultaneously by multiple tests**.

### 4.2. Why "Reset After Every Test" Is Not a Great Solution

If `@AfterEach` resets status back to `PLACED` via a test-only setter, the team opens a path bypassing domain invariants and must guarantee cleanup always runs in every situation.

When running in parallel, two tests can **use the same object concurrently** before cleanup ever executes. Resetting in `@BeforeEach` also fails when tests share a single static object.

For small, cheap domain objects, the simpler fix is **never sharing the object**.

## 5. Solution: Factories Returning a Fresh Aggregate on Every Call

`src/test/java/com/example/shop/orders/OrderFixtures.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

final class OrderFixtures {

    static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");
    static final Instant PLACED_AT =
            Instant.parse("2026-01-01T09:00:00Z");
    static final Instant CANCELLED_AT =
            Instant.parse("2026-01-01T09:10:00Z");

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

    static Order draftWithId(UUID id) {
        return Order.draft(id, "SKU-001", 2);
    }
}
```

Key properties:

- `ORDER_ID` and timestamps are safe to share because `UUID` and `Instant` are immutable.
- `draft()`, `placed()`, and `cancelled()` **create a fresh object** on every invocation.
- Fixtures go through `Order.place()` and `Order.cancel()`, honoring domain transitions instead of assigning status via reflection/setters.
- Fixed identifiers work for **in-memory unit tests**. When persisting multiple orders into a shared DB, pass distinct IDs or apply matching isolation.
- Factory methods only **construct data** — never starting a Spring context, calling repositories, sending events, or connecting to a database.

### 5.1. Order-Independent Unit Tests

`src/test/java/com/example/shop/orders/OrderFixtureIsolationTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderFixtureIsolationTest {

    @Test
    void cancellationOnlyChangesThisTestsOrder() {
        Order order = OrderFixtures.placed();

        order.cancel(OrderFixtures.CANCELLED_AT);

        assertEquals(OrderStatus.CANCELLED, order.status());
        assertEquals(OrderFixtures.CANCELLED_AT, order.cancelledAt());
    }

    @Test
    void aNewPlacedFixtureHasItsOriginalState() {
        Order order = OrderFixtures.placed();

        assertEquals(OrderStatus.PLACED, order.status());
        assertEquals(OrderFixtures.PLACED_AT, order.placedAt());
        assertNull(order.cancelledAt());
    }

    @Test
    void twoCallsCreateIndependentInstances() {
        Order first = OrderFixtures.placed();
        Order second = OrderFixtures.placed();

        assertNotSame(first, second);
        assertEquals(first.id(), second.id());

        first.cancel(OrderFixtures.CANCELLED_AT);
        assertEquals(OrderStatus.CANCELLED, first.status());
        assertEquals(OrderStatus.PLACED, second.status());
    }
}
```

The two instances in the last test share the **same ID** yet are **two independent in-memory builds of the same scenario**. That works well to prove state is not shared. If you `INSERT` both into a table keyed by ID, reusing the same ID becomes invalid. Pick IDs appropriate to the test tier.

### 5.2. Vary One Parameter Instead of Cloning Every Fixture

When you need a different SKU/quantity, write a parameterized factory method:

```java
static Order draft(UUID id, String sku, int quantity) {
    return Order.draft(id, sku, quantity);
}
```

This is a **method you can add to `OrderFixtures`**, not a standalone Java file. Do not create a singleton `Order` and mutate its fields across tests just to save object allocations.

## 6. Stateful Builders: Never Reuse a Mutable Builder Across Tests

Aggregates are not the only mutable helpers. A typical test-data builder uses `withX(...)` methods that mutate internal fields:

```java
final class OrderDraftBuilder {

    private java.util.UUID id = OrderFixtures.ORDER_ID;
    private String sku = "SKU-001";
    private int quantity = 2;

    static OrderDraftBuilder anOrder() {
        return new OrderDraftBuilder();
    }

    OrderDraftBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    OrderDraftBuilder withId(java.util.UUID value) {
        id = value;
        return this;
    }

    Order build() {
        return Order.draft(id, sku, quantity);
    }
}
```

Proper usage:

```java
Order small = OrderDraftBuilder.anOrder()
        .withQuantity(1)
        .build();

Order large = OrderDraftBuilder.anOrder()
        .withQuantity(10)
        .build();
```

**Do not** declare `static final OrderDraftBuilder COMMON_BUILDER` where Test A calls `withQuantity(10)` and Test B assumes the default quantity is still 2. The builder was mutated and introduces order-dependent bugs.

Even if `build()` always returns a new object, **if the builder shares mutable fields**, later objects inherit defaults altered by earlier tests.

### 6.1. When Does an Immutable Builder Make Sense?

An immutable builder returning a fresh builder copy on each `withX` also prevents cross-test mutation. Still, if the builder holds references to mutable `List`/`Map` instances or mutable aggregates, defensive copying is still required.

For most unit tests, the clearest pattern is:

```java
Order order = OrderDraftBuilder.anOrder()
        .withQuantity(3)
        .build();
```

Each test calls `anOrder()` right inside `Given`. Never turn test-data builders into global registries.

## 7. Collection Fixtures: Share Structure Safely, Never Mutable Elements

### 7.1. Anti-Pattern with an Order List

```java
// Wrong: both the static List and the Order inside it can be mutated.
static final List<Order> ALL_ORDERS =
        new ArrayList<>(List.of(OrderFixtures.placed()));
```

One test could call `ALL_ORDERS.clear()`, while another assumes the list has one element. Or a test leaves the list intact and calls `ALL_ORDERS.get(0).cancel(...)` — here **even `List.copyOf` will not save you**, because the element itself remains mutable.

### 7.2. Factory Returning a Fresh Collection Every Time

```java
static List<Order> placedOrders() {
    return new ArrayList<>(List.of(
            OrderFixtures.placed(),
            OrderFixtures.placed()
    ));
}
```

This is an illustrative method for a test fixture class. It returns a new list containing new elements. Because both items share the sample `ORDER_ID`, use this **only** in unit tests that do not treat them as two distinct entities in the same repository/DB. If a test checks pagination, lookup by ID, or unique constraints, pass **distinct IDs** for each item.

### 7.3. Immutable Snapshots for Read-Only Data

For read-only datasets, use immutable DTOs containing immutable values:

```java
import java.util.List;
import java.util.UUID;

record OrderLine(String sku, int quantity) {}

record OrderView(UUID id, List<OrderLine> lines) {
    OrderView {
        lines = List.copyOf(lines);
    }
}
```

Because `OrderLine` contains `String` and `int` (immutable as used), `OrderView` can act as a safer shared read-only reference than a list of mutable aggregates. If you ever add a `Date` or `ArrayList` field to `OrderLine`, re-evaluate deep immutability.

## 8. JUnit Lifecycle: Fresh Test Instances by Default Do Not Isolate Everything

JUnit Jupiter defaults to the `PER_METHOD` lifecycle: each test method gets its own test-class instance. This helps isolate **instance fields** initialized per test object. However:

- `static` fields remain shared across the JVM.
- Spring singleton beans can be shared whenever the context is cached.
- Files, databases, brokers, queues, containers, and system properties remain global or external to the test instance.
- `@TestInstance(PER_CLASS)` lets instance fields persist across multiple test methods.
- Parallel execution exposes shared-state bugs much more frequently.

### 8.1. Creating Fresh Data in `@BeforeEach` Is Sound

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderBeforeEachTest {

    private Order placedOrder;

    @BeforeEach
    void setUp() {
        placedOrder = OrderFixtures.placed();
    }

    @Test
    void startsInPlacedState() {
        assertEquals(OrderStatus.PLACED, placedOrder.status());
    }
}
```

Under the default `PER_METHOD` lifecycle, each test instance owns its own `placedOrder` and `@BeforeEach` creates a fresh object. If only one test uses the fixture, placing `OrderFixtures.placed()` directly inside the test method is often even clearer.

### 8.2. `PER_CLASS` and `@BeforeEach` Do Not Prevent Races

When using:

```java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SomeTest {
    private Order order;
    // Multiple test methods share the same "order" instance field.
}
```

Instance fields are shared across methods. JUnit has specific rules around parallel execution with `PER_CLASS`, yet if configuration enables concurrent execution or callbacks/async tasks run outside JUnit, mutating the same field still races. Never rely on `@BeforeEach` to reset a shared field while another test may be using it.

Unless you genuinely need `PER_CLASS` (such as special lifecycle management for an expensive non-thread-safe resource), keep `PER_METHOD` and store mutable data in local variables.

### 8.3. Parallel Execution: Thread-Safe Does Not Mean Test-Independent

Suppose you swap a `HashMap` for a `ConcurrentHashMap` in a singleton fake repository. Structural map races disappear, yet Test A still leaves behind records that Test B reads outside its `Given` setup.

**Thread safety** protects concurrent access to a data structure. **Test isolation** ensures one test is unaffected by another test's actions. You need both whenever a resource is intentionally shared; even better, avoid sharing mutable state whenever possible.

## 9. Spring `@ApplicationModuleTest`: Context Caching Can Outlive a Test

Spring Test Framework **caches `ApplicationContext`** instances across tests with matching context configurations. When Spring Modulith's `@ApplicationModuleTest` uses a Spring Test context, singleton beans inside that context are reused.

That helps performance enormously, yet creates risk if a test bean holds mutable state:

```java
@TestConfiguration(proxyBeanMethods = false)
class BadSharedStateConfig {

    @Bean
    RecordingOrderStore recordingOrderStore() {
        return new RecordingOrderStore(); // Singleton by default.
    }
}
```

If `RecordingOrderStore` holds an `ArrayList<Order>` that tests autowire and append to, subsequent tests see earlier tests' data even though JUnit creates fresh test-class instances.

### 9.1. Better Approach: Stateless Collaborators When Persistence Is Not Under Test

Suppose `orders` has an application service that saves, checks stock, and emits events. Define `inventory`'s API:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

Persistence port owned by `orders`:

```java
package com.example.shop.orders;

interface OrderStore {
    void save(Order order);
}
```

Command and event:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(UUID orderId, String sku, int quantity) {}
```

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant placedAt) {}
```

Application service (minimal model):

```java
package com.example.shop.orders;

import java.time.Clock;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final StockQuery stock;
    private final OrderStore store;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderPlacementService(StockQuery stock, OrderStore store,
                                 ApplicationEventPublisher events, Clock clock) {
        this.stock = stock;
        this.store = store;
        this.events = events;
        this.clock = clock;
    }

    public Order place(PlaceOrderCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }
        Order order = Order.draft(
                command.orderId(), command.sku(), command.quantity());

        if (!stock.available(order.sku(), order.quantity())) {
            throw new IllegalStateException("Out of stock");
        }

        order.place(clock.instant());
        store.save(order);
        events.publishEvent(new OrderPlaced(order.id(), order.placedAt()));
        return order;
    }
}
```

In this example, `orders` knows only `inventory.StockQuery`, never touching `inventory.internal`. Transactions, databases, and event delivery guarantees need separate design/testing; the service solely illustrates isolation at the module test level.

### 9.2. Test-Only Config Holding No Mutable Collections

`src/test/java/com/example/shop/orders/OrderModuleFixtureConfig.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import com.example.shop.inventory.StockQuery;

@TestConfiguration(proxyBeanMethods = false)
class OrderModuleFixtureConfig {

    @Bean
    @Primary
    StockQuery stockQuery() {
        // Stateless stub: same input -> same output, holds no state.
        return (sku, quantity) ->
                "SKU-001".equals(sku) && quantity <= 5;
    }

    @Bean
    @Primary
    OrderStore orderStore() {
        // When test does not check persistence, hold no shared memory.
        return order -> {};
    }

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(OrderFixtures.PLACED_AT, ZoneOffset.UTC);
    }
}
```

`@Primary` gives precedence in some setups; if a project already has other bean definitions or hits bean-name conflicts, choose test bean replacement mechanics appropriate for your Spring Boot version and real context. Never place this test config inside `src/main/java`.

### 9.3. `@ApplicationModuleTest` with Locally Constructed Objects

`src/test/java/com/example/shop/orders/OrderModuleTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderModuleFixtureConfig.class)
class OrderModuleTest {

    @Autowired
    OrderPlacementService service;

    @Test
    void publishesEventForThisTestsOrder(PublishedEvents published) {
        UUID id = UUID.fromString(
                "11111111-1111-1111-1111-111111111111");
        PlaceOrderCommand command =
                new PlaceOrderCommand(id, "SKU-001", 2);

        Order placed = service.place(command);

        assertThat(placed.status()).isEqualTo(OrderStatus.PLACED);
        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(id);
                    assertThat(event.placedAt())
                            .isEqualTo(OrderFixtures.PLACED_AT);
                });
    }

    @Test
    void outOfStockDoesNotPublishPlacement(PublishedEvents published) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                UUID.fromString("22222222-2222-2222-2222-222222222222"),
                "SKU-001", 6);

        assertThrows(IllegalStateException.class,
                () -> service.place(command));

        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

Each test creates its own command; the test config provides **stateless** collaborators without holding a global `List<Order>`. `PublishedEvents` observes events within the test (per framework and version semantics), rather than being a developer-managed `static List<Object>` shared across methods.

`anySatisfy` proves only **at least one matching event**, not **exactly one event**. If the contract requires an exact count, add a count assertion using the API supported by your Spring Modulith version.

**Preconditions:** the project needs Spring Modulith test support, JUnit Jupiter, a Spring Boot context, and properly configured beans. This example does not verify real database side effects because `OrderStore` is a no-op; write a dedicated integration test to check persistence.

### 9.4. When You Truly Need a Stateful Fake Repository

If a test needs to inspect saved data, there are three options by goal:

1. **Pure unit test:** create a fresh fake `OrderStore` as a local variable per method; usually the simplest approach.
2. **Module test:** use a lifecycle-managed or properly reset test double and **never run tests sharing that state in parallel**, or use context isolation if genuinely needed.
3. **Persistence/integration test:** use a real repository/database with transaction/schema/ID isolation.

Do not slap `@DirtiesContext` onto every test to patch a stateful singleton fake. That annotation forces closing/rebuilding contexts, slowing suites down, and still **does not reset static variables, out-of-transaction database rows, brokers, or files**. Eliminate mutable shared state first.

## 10. Event Fixtures: Payloads Can Be Immutable, Recorders and Consumer State Are Not

An immutable domain event:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant placedAt) {}
```

Two tests can share immutable constants `ORDER_ID`/`PLACED_AT`, while creating a new event instance whenever modeling a **new event**:

```java
static OrderPlaced placedEvent() {
    return new OrderPlaced(
            OrderFixtures.ORDER_ID,
            OrderFixtures.PLACED_AT
    );
}
```

**Important caveat:** a record is only shallowly immutable if its component types are immutable too; `UUID` and `Instant` qualify. If an event holds `List<MutableLineItem>`, revisit defensive copying and object ownership.

### 10.1. Never Use a Static Event Recorder Across Multiple Tests

Bad example:

```java
static final List<Object> PUBLISHED = new ArrayList<>();
ApplicationEventPublisher publisher = PUBLISHED::add;
```

Test A publishes an event; Test B asserts "no events" and FAILS due to leftover data. If an asynchronous listener continues running after Test A finishes, even `PUBLISHED.clear()` can race.

Instead:

- In **unit tests**, create `List<Object> published = new ArrayList<>()` inside each method and inject a publisher using that list.
- In `@ApplicationModuleTest`, use framework-provided `PublishedEvents` rather than managing a static collector yourself.
- With brokers/integration tests, use a scenario-specific correlation/consumer group/queue or event ID alongside final-state verification.
- For consumer idempotency, deliver the **same logical event ID** twice within **the same test**; never accidentally share receipt/dedup stores across tests.

### 10.2. Event Dedup Tests and State

If a consumer holds state like `Set<UUID> processedEventIds`, Test A processing event ID E1 affects Test B if both share that set and reuse E1. Test B's event is treated as a duplicate even though Scenario B needs "first-time receipt".

A sound design gives each consumer test a fresh dedup store/state, or gives DB tests isolated receipt rows with proper cleanup/transactions. Production dedup still needs durable constraints and proper atomicity — a per-test fake `HashSet` **does not** prove duplicate safety across multiple running instances.

## 11. Database Fixtures: Same Container Does Not Mean Isolated State

Sharing Testcontainers or a single `DataSource` can be great for speed. However, the database inside **remains mutable state**:

- Test A inserts `orders.id = O1` and skips cleanup.
- Test B uses constant fixture `O1` and hits a primary-key error.
- Test C counts all rows instead of only its scenario's rows, so its outcome depends on prior tests.
- Two parallel tests writing the same `O1` trigger lock/rollback conflicts.

This is a test-data isolation bug, not automatically an application transaction or JPA bug.

### 11.1. Common Isolation Strategies

| Strategy | Best when | What to verify |
| --- | --- | --- |
| Per-test unique IDs | Shared DB/schema with non-overlapping datasets | Clean up exact IDs; avoid accidental full-table queries |
| `@Transactional` rollback in test | All side effects stay inside the test transaction | Async listeners/`REQUIRES_NEW`/external calls may not roll back |
| `@Sql` setup/cleanup | Small, scenario-stable SQL datasets | Correct execution phase, transaction mode, no interference with other tests |
| Per-test or per-class schema/database | Strong isolation for concurrent integration tests | Migrations applied, startup cost |
| Shared Testcontainers infrastructure | Saves DB startup time | **Data isolation must still be designed explicitly** |
| Truncate tables before each test | Dedicated exclusive test DB only | Unsafe when parallel tests share the same schema |

Never "fix" collisions by unconditionally running `DELETE FROM customer_orders` before every test. If another test runs concurrently, a full-table delete wipes out the other test's `Given` state.

### 11.2. JDBC Test Example Using Unique IDs and Scoped Cleanup

Suppose the project has a PostgreSQL schema from migrations:

```sql
CREATE TABLE customer_orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(16) NOT NULL
);
```

Illustrative integration test:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class OrderJdbcIsolationTest {

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void onlyUsesItsOwnOrderRow() {
        UUID id = UUID.randomUUID();

        try {
            jdbc.update(
                "INSERT INTO customer_orders(id, sku, quantity, status) "
                        + "VALUES (?, ?, ?, ?)",
                id, "SKU-001", 2, "PLACED"
            );

            Integer count = jdbc.queryForObject(
                "SELECT count(*) FROM customer_orders WHERE id = ?",
                Integer.class, id
            );
            assertEquals(1, count);
        } finally {
            jdbc.update("DELETE FROM customer_orders WHERE id = ?", id);
        }
    }
}
```

**Preconditions:** this test requires Spring JDBC, `DataSource`, and the table migration. It illustrates **unique IDs and scoped cleanup**, not production repository querying because the SQL sits in the test. When testing repository behavior, invoke production methods with contrast data.

Using `UUID.randomUUID()` here prevents collisions when multiple tests share a DB; unlike pure unit tests, knowing the exact UUID upfront is unnecessary as long as the same `id` variable flows through `Given–When–Then`. Log the test ID per security policy on failure for reproducibility. If a database transaction is marked rollback-only, cleanup inside `finally` can also fail; choose rollback or a separate cleanup transaction suited to your database/test harness.

### 11.3. When Deterministic IDs Are Needed, Isolate Their Scope

A `static final UUID ORDER_ID` is safe in unit tests without persistence. In DB tests, use constants only when **one scenario owns that dataset exclusively** and every run has explicit isolation, such as a dedicated schema or effective rollback. For data shared across methods, prefer per-method/per-scenario IDs or fresh generation.

## 12. Event Listeners, Transactions, and Asynchronous Execution

With `@ApplicationModuleListener` or any asynchronous listener, state can still change **after the test method publishes an event**. Failure modes:

1. Test A publishes an event and finishes before the listener completes.
2. Test B starts, clears the same table, or resets a fake consumer.
3. The leftover listener from A writes into state that B is asserting on.
4. CI FAILS intermittently because scheduling differs from local machines.

Never solve this with a fixed `Thread.sleep(100)`: it may pass on a fast laptop and fail on busy CI runners.

### 12.1. Observable Completion Boundaries

In event tests, distinguish three outcomes:

| Test question | Appropriate evidence |
| --- | --- |
| Did `orders` publish the event? | `PublishedEvents` or captured publisher in test |
| Did the `billing` listener receive and handle it? | Consumer assertion/receipt/logical state keyed by event ID |
| Did the side effect commit in the database? | Real DB/state query after completion condition is met |

If the consumer runs asynchronously, wait on a **final condition** with a timeout (such as a test-scoped latch, bounded polling, or an appropriate test utility). A unique event ID or correlation ID filters for the exact scenario's data.

### 12.2. Never Use Global Test State to "Wait" for Events

A `static volatile boolean handled` tells a test "some listener ran" yet easily retains stale values from an earlier run. Even if reset at test start, a lingering listener from a previous test can flip it right after the reset.

Prefer:

- Giving each test its own expected event ID or correlation ID.
- Observing receipts/results tied to that ID.
- Ensuring listener completion/transaction boundaries settle before cleanup.
- Separating destinations/consumer groups/namespaces or using supported isolation when running broker/shared-DB tests in parallel.

This is a runtime problem. `ApplicationModules.verify()` cannot prove listeners do not leak state; it checks static dependency rules.

## 13. Temp Directories, Caches, Clocks, and System Properties Are Fixtures Too

Shared mutable fixtures are not limited to Java objects.

### 13.1. Files and Temporary Directories

Never hardcode a single path like `/tmp/orders-test.json` across parallel tests. One test can overwrite another test's file or delete it mid-read.

JUnit Jupiter provides `@TempDir`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class OrderFileFixtureTest {

    @TempDir
    Path directory;

    @Test
    void writesOnlyItsOwnFixture() throws Exception {
        Path file = directory.resolve("order.txt");
        Files.writeString(file, "SKU-001");
        assertEquals("SKU-001", Files.readString(file));
    }
}
```

Each test creates files inside an extension-managed temporary directory, avoiding global paths. When tests depend on external filesystems or custom cleanup, verify resource lifetime per JUnit and platform semantics.

### 13.2. Clocks and Time Zones

Sharing `static final Instant FIXED_AT` or `Clock.fixed(...)` is safe because those time values never change. Never call `TimeZone.setDefault(...)` or mutate JVM-wide timezone system properties in one test and leave other tests affected.

When production code needs "now", inject `Clock`:

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-01-01T09:00:00Z"),
        ZoneOffset.UTC
);
```

In tests, pass explicit `ZoneId`/`Locale` when formatting or cutoffs depend on locality. Mutating global timezone state requires cleanup and disabling parallel runs — not a good default for testing time.

### 13.3. Caches and External Services

Redis keys, HTTP stub state, fake broker queues, and singleton caches can all act as shared mutable fixtures. When testing cache/queue behavior:

- Namespace/key entries per scenario.
- Reset/clean up exact keys or use isolated instances.
- Never depend on data left behind by an earlier test or prior CI run.
- Avoid flushing an entire Redis/broker instance shared across tests or environments.
- Keep test environments isolated from production, with no real sensitive data.

## 14. Hunting Down Shared-State Leaks When a Suite Is Flaky

The classic symptom is "PASSES alone, FAILS in the suite". Investigate in order:

1. **Record the first failing test and assertion**, along with command, JDK, resolved versions, and test report.
2. **Run the failing test alone** to compare with the full suite and see if initial state differs.
3. Search for mutable `static` fields, singleton builders, shared collections, and Spring test beans with mutable fields.
4. Inspect `@TestInstance(PER_CLASS)` and how `@BeforeEach`/`@AfterEach` create or reset state.
5. Inspect databases, event listeners, files, caches, system properties, and resources outside the test instance.
6. Check JUnit parallel settings and task/CI parallelism — do not blame parallelism when the root cause is shared mutable state.
7. **Create fresh/isolated fixtures** and re-run multiple times, in different orders, and with parallelism enabled in a matching environment.
8. Run the full suite and structural tests; verify gates remain discovered and surface failures to CI.

### 14.1. Symptom Matrix

| Symptom | Likely cause | Evidence / fix |
| --- | --- | --- |
| Test B FAILS only after Test A | Static aggregate, static list, bean state | Check object identity/mutation; build fresh via factory |
| Test PASSES in single class, FAILS in module suite | Spring singleton/context cache or leftover DB row | Inspect bean lifecycle, transactions, and cleanup |
| Test FAILS randomly under parallel runs | Shared builder, map/list, DB rows, files | Isolate per test; do not merely add global locks |
| Event test receives an "extra" event | Static recorder or broker message from another test | Filter by event/correlation ID; scope cleanup |
| DB test fails with unique violation on same UUID | Constant fixture ID on shared DB | Unique ID per scenario or schema/rollback isolation |
| Test still FAILS after `@DirtiesContext` | State lives outside the Spring context | Check statics, DB, brokers, files |
| Time/expiration assertions drift | Global clock/timezone/`Instant.now()` | Inject `Clock.fixed`; avoid global mutation |
| Suite passes only after wiping entire DB upfront | Setup/cleanup depends on external state | Use per-test transactions/schemas/IDs |
| Gradle caches a PASS yet rerun FAILS | External inputs/state unisolated or misconfigured caching | Diagnose with `--rerun-tasks`; check state/cache inputs |
| CI stays green while key tests were skipped | Missing filter/task or ignored failure | Read test reports; fix required gates |

### 14.2. Never "Fix" Ordering Bugs by Forcing Test Order

JUnit offers `@TestMethodOrder` and execution-order configs, yet using them to mask Test B needing data created by Test A is **test coupling**. For a real multi-step workflow, write **a single scenario test** executing Given → When → Then, or an explicit workflow integration test.

Similarly, disabling parallel execution helps isolate bugs, yet does not prove fixtures are safe. Whenever state leaks, tests can still break under any different execution order.

## 15. Connecting with Spring Modulith: Two Non-Interchangeable Safeguards

Structural verification uses `ApplicationModules`:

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

This test needs no business fixtures (`Order`/`OrderPlaced`/database). It analyzes modules and static dependencies, such as:

- Is `orders` importing `inventory.StockQuery` permitted by policy?
- Does `orders` access an unexposed type in `inventory.internal`?
- Are there module cycles or violations of `allowedDependencies`?

It does **not** catch a `static Order` mutated by Test A before Test B, leftover DB rows, or late-running listeners. Conversely, unit/module tests passing with isolated fixtures do **not** prove module boundaries are valid. You need both:

| Safeguard | What it verifies | Example bug |
| --- | --- | --- |
| `ApplicationModules.verify()` | Static dependencies/module boundaries | `orders → inventory.internal.StockJpaRepository` |
| Unit fixture tests | State isolation, invariants, transitions | Two tests sharing a mutable `Order` |
| `@ApplicationModuleTest` | Bean wiring and module-scoped behavior | Fake singleton keeping events/orders across tests |
| Event integration tests | Listeners, redelivery, transactions, final state | Old event writing into a new scenario |
| Database integration tests | Persistence isolation, constraints, rollback | Shared row IDs or whole-table cleanup |
| CI required checks | Gates actually execute and failures propagate | Skipped tests or job ignoring failures |

### 15.1. Test Fixture Helpers Must Not Expose Module Internals

Never move `OrderFixtures` into production `src/main/java` so other modules can reuse it, or expose `inventory.internal` via a named interface just for test setup. Across multiple build subprojects, use `src/test/java`, Gradle `java-test-fixtures`, or a test-scoped artifact while keeping dependency direction clean.

In `orders` tests, stub the `StockQuery` API to control inventory. When running real `inventory` integration tests, set up state through owned module contracts or explicit test infrastructure instead of sneaking imports to internal repositories.

### 15.2. Negative Architectural Probe

On a test branch, make a production class in `orders` reference a `public` type in `inventory.internal`. Under default module detection/policies, Java may compile while `ApplicationModules.verify()` must report a violation and fail the build.

**Never merge violating dependencies.** After verifying the gate, switch back to the published API and run both the structural test and full behavioral suite. This probe is independent of fixture-sharing tests.

## 16. CI: Stopping "Flaky So Skip the Test" from Becoming Policy

In CI, tests must build their **own initial state**, free from execution order, local machine state, or secret database snapshots. Build configuration must execute and propagate errors from both structural and behavioral tests.

```mermaid
flowchart TD
    PR["Pull request"] --> COMP["Compile main + test"]
    COMP --> ARCH["ApplicationModules.verify(): structural"]
    ARCH -->|"FAIL"| RED["CI FAIL"]
    ARCH --> UNIT["Unit tests: fresh objects/builders"]
    UNIT --> MOD["@ApplicationModuleTest: isolated state/events"]
    MOD --> INT["DB/event/integration: scoped IDs, cleanup"]
    INT --> GATE["Required checks PASS"]
    UNIT -->|"FAIL"| RED
    MOD -->|"FAIL"| RED
    INT -->|"FAIL"| RED
```

### 16.1. Common Maven and Gradle Commands

With Maven Wrapper, the project must configure matching Surefire/JUnit Jupiter support:

```bash
# Run architectural test separately to confirm discovery.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run configured verification lifecycle.
./mvnw -B verify
```

With Gradle Wrapper with `useJUnitPlatform()` enabled:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

`mvn verify` does not automatically run `*IT` integration tests unless Failsafe/lifecycle support is configured. `gradle check` does not automatically include custom `integrationTest` tasks unless wired in the build script. In multi-project builds, target the subprojects containing these tests.

### 16.2. How to Verify Tests Actually Ran

- Maven: inspect `target/surefire-reports`; if Failsafe is configured, also inspect `target/failsafe-reports`.
- Gradle: inspect `build/test-results/<task>` and `build/reports/tests/<task>` per task/project.
- Look for `ModuleArchitectureTest`, `OrderFixtureIsolationTest`, `OrderModuleTest`, and required database/event tests.
- Confirm tests were not merely `skipped` or tasks `NO-SOURCE`.
- Never use `-DskipTests`, `-x test`, `ignoreFailures`, `continue-on-error: true`, or `|| true` to fake green builds.
- Required status checks in branch protection/rulesets must reflect real test failures.

### 16.3. Targeted Stability Diagnostics

When suspecting shared state:

```bash
# Maven: run one class alone, then full suite to compare.
./mvnw -Dtest=OrderFixtureIsolationTest test
./mvnw -B test

# Or Gradle: target one test class, then re-run test tasks as needed.
./gradlew test --tests 'com.example.shop.orders.OrderFixtureIsolationTest'
./gradlew test --rerun-tasks
```

Re-running or temporarily reducing parallelism is a **diagnostic isolation technique**, never a substitute for true test isolation. If outcomes diverge, trace object, context, DB, event, and file state instead of simply bumping timeouts.

## 17. Hands-On Exercise: From Order-Dependent Tests to an Independent Suite

**Context:** `ShopApplication` with `orders` and `inventory`, a mutable `Order` enforcing domain transitions, and a `ModuleArchitectureTest`.

### Part A — Reproduce the Shared Fixture Anti-Pattern on a Test Branch

1. Create a sample test class `BadSharedOrderTest` with `static final Order SHARED_PLACED`.
2. Write Test A calling `cancel(...)`; Test B expecting the order is still `PLACED`.
3. Run the two tests individually and together. Observe **potential order-dependence**, without assuming JUnit always executes in source order.
4. Inspect logs/reports to pinpoint the **shared object identity** as root cause rather than a module architecture error.
5. Never commit an intentionally flaky test to the required suite.

### Part B — Refactor into Fresh Fixture Factories

1. Create `OrderFixtures.draft()`, `placed()`, and `cancelled()` alongside immutable `UUID`/`Instant` constants.
2. Replace `SHARED_PLACED` with a local variable initialized via `OrderFixtures.placed()` inside each test.
3. Add a test invoking the factory twice, cancelling the first object, and asserting the second stays unchanged.
4. For collections, return a fresh list **and** fresh elements; distinguish `List.copyOf` from deep immutability.
5. When using a builder, invoke a fresh `anOrder()` in every `Given`, never reusing a singleton builder.

### Part C — Verify Context and Events in `@ApplicationModuleTest`

1. Build `OrderPlacementService` calling the `StockQuery` API.
2. Configure **stateless** test-only collaborators; never create a static recorder list.
3. Invoke the service with a fresh command in each module test.
4. Use `PublishedEvents` to assert the scenario's own event.
5. Verify the out-of-stock case publishes no event; move persistence assertions to integration tests with isolated DB state.
6. Observe behavior when the Spring context is cached, rather than assuming each test receives its own fresh context.

### Part D — Database and External-State Isolation

1. For database tests, pick one strategy: unique IDs, rollback, scoped `@Sql` cleanup, or separate schemas.
2. Run two scenarios using distinct IDs and confirm neither reads nor deletes the other's rows.
3. If asynchronous listeners exist, observe side effects by event/correlation ID and wait for completion before cleanup.
4. For file fixtures, use `@TempDir`; for `Clock`, use `Clock.fixed` instead of global timezone mutation.
5. Never put sensitive production data inside fixtures.

### Part E — Verify Structural and CI Quality Gates

1. Run `ApplicationModules.of(ShopApplication.class).verify()` inside a JUnit architectural test.
2. Test an illegal dependency into `inventory.internal` on a test branch to confirm both the architectural test and CI FAIL.
3. Restore the valid `StockQuery` dependency; re-run unit/module/event/database suites.
4. Inspect test reports to confirm tests were discovered and not skipped.
5. Document in the pull request: which shared state was eliminated, what isolation strategy is used, and proof of repeatable test PASSES.

### Acceptance Checklist

- [ ] No `static mutable Order/List/Builder` shared across independent tests.
- [ ] Shared constants are genuinely immutable, not merely marked `final`.
- [ ] Factories/builders return fresh instances per scenario; aggregates enforce invariants via domain methods.
- [ ] Collections containing mutable elements are copied or isolated properly.
- [ ] Recognition that JUnit `PER_METHOD` does not isolate statics, Spring singletons, or DB state.
- [ ] `@ApplicationModuleTest` does not rely on singleton fakes retaining prior test data.
- [ ] `PublishedEvents`/event tests do not use unisolated shared recorders.
- [ ] Database tests use proper ID/transaction/schema/cleanup isolation under parallel runs.
- [ ] Asynchronous listeners are verified by completion state and scenario IDs.
- [ ] File/clock/system-property fixtures do not mutate global state beyond test scope.
- [ ] Both `ApplicationModules.verify()` and behavioral tests run via CI required checks.
- [ ] Results remain stable when run alone, in the suite, and repeatedly under equivalent conditions.

## 18. Self-Check Questions

1. Why is `static final Order PLACED` still dangerous when `Order.cancel()` mutates status?
2. What is the difference between a `static final UUID` and a `static final ArrayList` in tests?
3. Why does `List.copyOf(List<Order>)` not guarantee deep immutability if `Order` is mutable?
4. Does JUnit `PER_METHOD` automatically reset databases or Spring singleton beans between two tests?
5. When is `@BeforeEach` sufficient, and why does it fail to protect a static object used concurrently by two tests?
6. Why can a `ConcurrentHashMap` be thread-safe yet still cause test coupling?
7. How can a `@TestConfiguration` `@Bean` containing a mutable `ArrayList` leak state when Spring caches the context?
8. Which is better for checking `orders` event publication: a static recorder or `PublishedEvents`?
9. When Test B FAILS only after Test A runs, which state scopes should you investigate first?
10. Does sharing a single database container mean test datasets are automatically isolated?
11. Why might `@DirtiesContext` fail to resolve leaked broker, DB, or static data?
12. With asynchronous listeners, how do you distinguish "event published", "listener handled", and "transaction committed"?
13. Why does `ApplicationModules.verify()` PASSING not prove fixtures are isolated, and why do passing unit tests not prove module boundaries are valid?
14. Is a `BUILD SUCCESS` run missing `OrderModuleTest` from the report enough to prove module quality?

**Key Takeaway:** Sharing **immutable constants** is normally safe; sharing **mutable aggregates, builders, collections, test beans, or external state** breeds order-dependent, flaky tests. Each scenario should own its own state, obtain fresh objects from factories, enforce scoped IDs/transactions/cleanup, and observe events via explicit completion conditions. Combine isolation in unit/`@ApplicationModuleTest`/event/DB tests with `ApplicationModules.verify()` and CI required checks to guard both business behavior and architectural boundaries.
