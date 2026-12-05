# Builders for Aggregates and Commands

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verify architectural boundaries with `ApplicationModules`, test modules with `@ApplicationModuleTest`, events, databases, and integrations; maintain CI quality gates against invalid dependencies and regressions.

## 1. Why Are Two Kinds of Builders Needed?

In a Spring Modulith application, an order-placement test case typically involves **two objects on opposite sides of a boundary**:

- A **Command** represents the caller's intent: "Place 2 units of SKU-001 for customer C-001".
- An **Aggregate** represents the state and consistency rules of the `orders` module: whether the order exists, has a valid quantity, is `DRAFT` or `PLACED`, and whether transition timestamps are valid.

If tests create both via a single generic builder with dozens of arbitrary setters, it becomes very easy to mix up **the input under test** with **the resulting state**. For instance, a "successful order placement" test might initialize an aggregate already in `PLACED` and merely check a getter; the test stays green even if the application service never handles the command or publishes an event.

Good builders keep test data concise, readable, and repeatable, while **never bypassing the invariants enforced by production code**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish a *command test-data builder* from an *aggregate state builder*, both in the objects they produce and their level of validation.
2. Write builders with valid defaults, meaningful customization methods, and `build()` always returning a new instance.
3. Use a command builder to test valid inputs, invalid inputs, and boundary cases without accidentally mutating internal state.
4. Use an aggregate builder to construct valid states through constructors/factories and **domain transitions**.
5. Integrate builders into unit tests, `@ApplicationModuleTest`, event tests, database tests, and cross-module flows while keeping dependencies strictly on published APIs.
6. Spot anti-patterns: shared fixtures with mutable state, meaningless fake data, builders coupled to another module's repository, and CI quality gates missing tests.

## 2. Two Builders Answering Two Different Questions

| Criterion | Command builder | Aggregate builder |
| --- | --- | --- |
| Object created | `PlaceOrderCommand`, input DTO/record | `Order`, the state model owned by `orders` |
| Primary question | "What is the caller sending?" | "What valid state is the module in?" |
| Default values | A valid, business-representative command | A valid aggregate in a well-defined state |
| Invalid cases | May need to produce invalid inputs to test validation | Should not bypass invariants to create invalid happy-path states |
| Behavior on `build()` | Creates new input data | Invokes domain factories and transitions to reach the target state |
| Persists to database? | No | No — persistence belongs to test setup/integration |
| Publishes events? | No | No — events must come from real module behavior |
| Calls `inventory.internal`? | No | No |

**Design rule:** a command builder may be configured to produce an **intentionally invalid input**; an aggregate builder should normally only produce **valid states**. If you need to test corrupted persisted data, build a dedicated validation/migration fixture instead of turning the general aggregate builder into an invariant-breaking tool.

### Data Flow to Protect

```mermaid
flowchart LR
    CB["Command builder in test"] --> CMD["PlaceOrderCommand"]
    CMD --> SVC["OrderPlacementService in orders"]
    SVC --> INV["inventory.StockQuery API"]
    SVC --> AGG["Order aggregate + invariants"]
    AGG --> REPO["OrderRepository owned by orders"]
    SVC --> EVT["OrderPlaced event"]
    AB["Aggregate builder in test"] --> AGG2["Order in valid state"]
    AGG2 --> UNIT["State-transition unit test"]
```

In this diagram, the command builder prepares **input to invoke the service**; the aggregate builder prepares the **Given state** when testing a domain operation. The two test paths complement each other without needing to merge into one monolithic builder.

## 3. Sample Business Model of the `orders` Module

This lesson uses a self-contained retail example. `orders` depends on the published `inventory.StockQuery` API to check availability; it does not directly use `inventory.internal.StockJpaRepository`.

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── PlaceOrderCommand.java
│   │   ├── Order.java
│   │   ├── OrderStatus.java
│   │   ├── OrderRepository.java
│   │   ├── OrderPlaced.java
│   │   └── OrderPlacementService.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/StockJpaRepository.java
└── test/java/com/example/shop/
    ├── ModuleArchitectureTest.java
    └── orders/
        ├── PlaceOrderCommandBuilder.java
        ├── OrderAggregateBuilder.java
        ├── OrderDomainTest.java
        ├── OrderPlacementServiceTest.java
        └── OrderModuleTest.java
```

In this layout, `orders` and `inventory` are two application modules under Spring Modulith's default detection from the root package `com.example.shop`. Types inside the `inventory.internal` subpackage are not automatically part of the published API. A real project might use `@ApplicationModule`, named interfaces, or custom module detection; always verify the active rules before concluding a dependency is allowed.

### 3.1. A Command Is Input; Not Yet an Existing Order

Example `src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId,
        String customerId,
        String sku,
        int quantity
) {}
```

This record intentionally **does not validate in its constructor**. That allows constructing a command with `quantity = 0` or `sku = null` to verify whether the application/domain layer rejects the request.

**Note:** in a real system, validation may reside in the record constructor, Bean Validation, an API adapter, or the application service. If a command **does** validate upon instantiation, negative tests must assert failure during `build()`/construction rather than trying to circumvent validation. Where validation lives is a design decision, not a single universal rule for every application.

### 3.2. The Aggregate Protects State

Sample state transitions for `Order`:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Order.draft(...)
    DRAFT --> PLACED: place(at)
    PLACED --> CANCELLED: cancel(at)
```

Example `src/main/java/com/example/shop/orders/OrderStatus.java`:

```java
package com.example.shop.orders;

public enum OrderStatus {
    DRAFT, PLACED, CANCELLED
}
```

Example domain aggregate `Order.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Order {

    private final UUID id;
    private final String customerId;
    private final String sku;
    private final int quantity;

    private OrderStatus status = OrderStatus.DRAFT;
    private Instant placedAt;
    private Instant cancelledAt;

    private Order(UUID id, String customerId, String sku, int quantity) {
        this.id = Objects.requireNonNull(id, "id");
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.customerId = customerId;
        this.sku = sku;
        this.quantity = quantity;
    }

    public static Order draft(UUID id, String customerId,
                              String sku, int quantity) {
        return new Order(id, customerId, sku, quantity);
    }

    public void place(Instant at) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only DRAFT can be placed");
        }
        placedAt = Objects.requireNonNull(at, "placedAt");
        status = OrderStatus.PLACED;
    }

    public void cancel(Instant at) {
        if (status != OrderStatus.PLACED) {
            throw new IllegalStateException("Only PLACED can be cancelled");
        }
        Instant cancellation = Objects.requireNonNull(at, "cancelledAt");
        if (cancellation.isBefore(placedAt)) {
            throw new IllegalArgumentException("Cancellation before placement");
        }
        cancelledAt = cancellation;
        status = OrderStatus.CANCELLED;
    }

    public UUID id() { return id; }
    public String customerId() { return customerId; }
    public String sku() { return sku; }
    public int quantity() { return quantity; }
    public OrderStatus status() { return status; }
    public Instant placedAt() { return placedAt; }
    public Instant cancelledAt() { return cancelledAt; }
}
```

Key invariants:

- `quantity > 0`, `customerId` and `sku` are non-blank.
- `DRAFT`: neither `placedAt` nor `cancelledAt` is set.
- `PLACED`: `placedAt` is set; `cancelledAt` is not set.
- `CANCELLED`: both timestamps are set, and `cancelledAt` is not before `placedAt`.

This is an **illustrative state machine for this lesson**, not a built-in Spring Modulith class. For other domains, transitions and invariants must match the real business domain.

## 4. Writing a Command Builder: Sensible Defaults, Clear Overrides

Place the builder at `src/test/java/com/example/shop/orders/PlaceOrderCommandBuilder.java` so it never becomes production API:

```java
package com.example.shop.orders;

import java.util.UUID;

final class PlaceOrderCommandBuilder {

    private UUID orderId =
            UUID.fromString("11111111-1111-1111-1111-111111111111");
    private String customerId = "C-001";
    private String sku = "SKU-001";
    private int quantity = 2;

    private PlaceOrderCommandBuilder() {}

    static PlaceOrderCommandBuilder aPlaceOrder() {
        return new PlaceOrderCommandBuilder();
    }

    PlaceOrderCommandBuilder withOrderId(UUID value) {
        this.orderId = value;
        return this;
    }

    PlaceOrderCommandBuilder withCustomerId(String value) {
        this.customerId = value;
        return this;
    }

    PlaceOrderCommandBuilder withSku(String value) {
        this.sku = value;
        return this;
    }

    PlaceOrderCommandBuilder withQuantity(int value) {
        this.quantity = value;
        return this;
    }

    PlaceOrderCommand build() {
        return new PlaceOrderCommand(
                orderId, customerId, sku, quantity
        );
    }
}
```

### 4.1. Using It in Tests

```java
PlaceOrderCommand normal =
        PlaceOrderCommandBuilder.aPlaceOrder().build();

PlaceOrderCommand manyItems =
        PlaceOrderCommandBuilder.aPlaceOrder()
                .withQuantity(5)
                .build();

PlaceOrderCommand invalidQuantity =
        PlaceOrderCommandBuilder.aPlaceOrder()
                .withQuantity(0)
                .build();
```

The builder starts from **business-meaningful defaults**; each test overrides only the input it intends to examine. `invalidQuantity` is explicitly named as an **intentionally invalid input**, rather than being mixed into happy-path defaults.

### 4.2. Rules to Keep Command Builders Interference-Free

1. **Every call to `aPlaceOrder()` returns a fresh builder.** Never share a `static final PlaceOrderCommandBuilder` across the test suite, because `withX` methods mutate builder state.
2. **`build()` returns a new object.** Because the record is immutable across its fields, it can be passed into tests without setters.
3. **No side effects.** A command builder must never call a database, broker, Spring context, or another module's API.
4. **Clear domain-oriented defaults.** `SKU-001`, `C-001`, and quantity 2 are easier to read than random strings or arbitrary numbers.
5. **No uncontrolled randomness.** Fixed IDs suit unit tests; when persisting multiple commands into a parallel test DB, use `withOrderId(UUID.randomUUID())` or a dedicated ID generator, and log the ID for reproducibility.
6. **Do not duplicate every check inside the builder when testing validation.** If the command constructor itself enforces invariants, test validation directly on the constructor.

The builder in this example is a **per-test mutable builder**, not a thread-safe shared factory. If a team prefers an immutable builder, each `withX` can return a copy at the cost of a bit more code; what matters is never sharing mutable state across tests.

## 5. Writing an Aggregate Builder: Creating State via Domain Behavior

An aggregate builder should not look like `withStatus(OrderStatus.CANCELLED)` paired with arbitrary timestamp assignment. It must construct state using **constructors/factories and valid state transitions**.

Place it at `src/test/java/com/example/shop/orders/OrderAggregateBuilder.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

final class OrderAggregateBuilder {

    private enum Target { DRAFT, PLACED, CANCELLED }

    private UUID id =
            UUID.fromString("11111111-1111-1111-1111-111111111111");
    private String customerId = "C-001";
    private String sku = "SKU-001";
    private int quantity = 2;

    private Instant placedAt = Instant.parse("2026-01-01T09:00:00Z");
    private Instant cancelledAt = Instant.parse("2026-01-01T09:05:00Z");
    private Target target = Target.DRAFT;

    private OrderAggregateBuilder() {}

    static OrderAggregateBuilder anOrder() {
        return new OrderAggregateBuilder();
    }

    OrderAggregateBuilder withId(UUID value) {
        id = value;
        return this;
    }

    OrderAggregateBuilder withSku(String value) {
        sku = value;
        return this;
    }

    OrderAggregateBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    OrderAggregateBuilder asDraft() {
        target = Target.DRAFT;
        return this;
    }

    OrderAggregateBuilder asPlacedAt(Instant at) {
        placedAt = at;
        target = Target.PLACED;
        return this;
    }

    OrderAggregateBuilder asCancelledAt(Instant at) {
        cancelledAt = at;
        target = Target.CANCELLED;
        return this;
    }

    Order build() {
        Order order = Order.draft(id, customerId, sku, quantity);
        if (target == Target.PLACED || target == Target.CANCELLED) {
            order.place(placedAt);
        }
        if (target == Target.CANCELLED) {
            order.cancel(cancelledAt);
        }
        return order;
    }
}
```

Examples of usage:

```java
Order draft = OrderAggregateBuilder.anOrder().build();

Order placed = OrderAggregateBuilder.anOrder()
        .asPlacedAt(Instant.parse("2026-01-01T09:00:00Z"))
        .build();

Order cancelled = OrderAggregateBuilder.anOrder()
        .asCancelledAt(Instant.parse("2026-01-01T09:05:00Z"))
        .build();
```

Calling `asCancelledAt(...)` means **constructing an order that walked through DRAFT → PLACED → CANCELLED**, not mutating an enum field directly. If `cancelledAt` precedes `placedAt`, `build()` raises a domain exception from `Order.cancel(...)`. If quantity is invalid, `Order.draft(...)` rejects it.

**Separation of responsibilities:** the builder picks the test scenario; the **aggregate** enforces the invariants. The builder should not copy all of the aggregate's validation logic and risk the two drifting apart.

### 5.1. Tests Proving the Aggregate Builder Produces Valid State

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class OrderDomainTest {

    @Test
    void createsPlacedOrderWithConsistentHistory() {
        Instant at = Instant.parse("2026-01-01T09:00:00Z");

        Order placed = OrderAggregateBuilder.anOrder()
                .asPlacedAt(at)
                .build();

        assertEquals(OrderStatus.PLACED, placed.status());
        assertEquals(at, placed.placedAt());
        assertNull(placed.cancelledAt());
    }

    @Test
    void createsCancelledOrderThroughTransitions() {
        Order cancelled = OrderAggregateBuilder.anOrder()
                .asCancelledAt(Instant.parse("2026-01-01T09:05:00Z"))
                .build();

        assertEquals(OrderStatus.CANCELLED, cancelled.status());
        assertNotNull(cancelled.placedAt());
        assertFalse(cancelled.cancelledAt().isBefore(cancelled.placedAt()));
    }

    @Test
    void rejectsImpossibleTimelineEvenInFixtureBuilder() {
        Instant tooEarly = Instant.parse("2026-01-01T08:59:00Z");

        assertThrows(IllegalArgumentException.class,
                () -> OrderAggregateBuilder.anOrder()
                        .asCancelledAt(tooEarly)
                        .build());
    }

    @Test
    void builderCallsProduceIndependentAggregateInstances() {
        assertNotSame(
                OrderAggregateBuilder.anOrder().build(),
                OrderAggregateBuilder.anOrder().build()
        );
    }
}
```

### 5.2. A Note on Builders with Intermediate Transitions

`OrderAggregateBuilder` here retains `target` and timestamps to construct the final state. If many consecutive complex states are needed, a builder can expose scenario-named methods like `givenPlacedOrder()` or `givenReservedOrder()`. However, avoid turning a builder into a second workflow engine independent of the domain. When branching grows, split into small named fixtures and reuse existing domain factories/methods.

## 6. Command Builders and Aggregate Builders Do Not Replace Each Other

An application service test case has the structure:

```text
Given:
    PlaceOrderCommandBuilder produces valid input
    StockQuery stub reports available stock
When:
    OrderPlacementService.place(command) is invoked
Then:
    Service creates a DRAFT aggregate and transitions it to PLACED
    The orders repository receives a valid aggregate
    OrderPlaced event is published
```

Here you **do not** construct a `PLACED` order with the aggregate builder and pass it into the service, because the service itself is what must be tested for creating the new state and publishing the event.

Conversely, for a unit test of `Order.cancel(...)`, you need the **aggregate builder `asPlacedAt(...)`** to prepare a placed order; there is no need to go through a command/application service or boot a Spring context.

| Test case | Suitable builder | Why |
| --- | --- | --- |
| API receives command missing SKU | Command builder, `withSku(null)` | Tests input validation |
| Place order with quantity 0 | Command builder, `withQuantity(0)` | Tests rejection path |
| Service places order successfully | Default command builder | Tests domain state and event created by service |
| Cancel a placed order | Aggregate builder, `asPlacedAt(...)` | Needs valid starting state |
| Cancel an order a second time | Aggregate builder, `asCancelledAt(...)` | Tests state-transition rules |
| Repository reads a PLACED order | Aggregate builder then repository save, or SQL fixture | Tests persistence with valid state |
| Consumer handles OrderPlaced | Separate event fixture | Tests event contract, not the publisher service |

## 7. Writing an Application Service Along Spring Modulith Boundaries

In the `inventory` module, expose an interface in the root package:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

In `orders`, define the module's own persistence port:

```java
package com.example.shop.orders;

interface OrderRepository {
    void save(Order order);
}
```

Illustrative service at `src/main/java/com/example/shop/orders/OrderPlacementService.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.util.Objects;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final StockQuery stockQuery;
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderPlacementService(StockQuery stockQuery,
                                 OrderRepository repository,
                                 ApplicationEventPublisher events,
                                 Clock clock) {
        this.stockQuery = stockQuery;
        this.repository = repository;
        this.events = events;
        this.clock = clock;
    }

    public Order place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");

        // Domain factory enforces input invariants before calling inventory.
        Order draft = Order.draft(command.orderId(),
                command.customerId(), command.sku(), command.quantity());

        if (!stockQuery.available(draft.sku(), draft.quantity())) {
            throw new IllegalStateException("Out of stock");
        }

        draft.place(clock.instant());
        repository.save(draft);
        events.publishEvent(new OrderPlaced(draft.id(), draft.placedAt()));
        return draft;
    }
}
```

Event published by the `orders` module:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant placedAt) {}
```

**Critical boundary:** the service depends on `com.example.shop.inventory.StockQuery`, with no knowledge of `inventory.internal.StockJpaRepository`. `OrderRepository` belongs to `orders`, not to another module's repository.

**Scope of the example:** saving to the repository and publishing the event illustrate ordering at the application-service level; they do not yet address transaction boundaries, an outbox/event publication registry, idempotency, or event publication failure after saving. When atomicity or recovery guarantees are needed, design transactions and matching integration tests; a builder cannot replace those mechanisms.

## 8. Unit Testing with Builders: Change One Variable, Verify One Rule

Use a simple repository spy, a fake `StockQuery`, and `Clock.fixed` for deterministic results:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import com.example.shop.inventory.StockQuery;

class OrderPlacementServiceTest {

    private static final Instant NOW =
            Instant.parse("2026-01-01T09:00:00Z");

    private static Clock fixedClock() {
        return Clock.fixed(NOW, ZoneOffset.UTC);
    }

    @Test
    void placesValidCommandAndPublishesEvent() {
        AtomicReference<Order> saved = new AtomicReference<>();
        OrderRepository repo = saved::set;
        StockQuery available = (sku, quantity) -> true;
        List<Object> published = new ArrayList<>();
        ApplicationEventPublisher publisher = published::add;

        OrderPlacementService service = new OrderPlacementService(
                available, repo, publisher, fixedClock()
        );
        PlaceOrderCommand cmd =
                PlaceOrderCommandBuilder.aPlaceOrder().build();

        Order result = service.place(cmd);

        assertEquals(OrderStatus.PLACED, result.status());
        assertEquals(NOW, result.placedAt());
        assertSame(result, saved.get());
        assertEquals(1, published.size());
        OrderPlaced event = assertInstanceOf(
                OrderPlaced.class, published.get(0)
        );
        assertEquals(cmd.orderId(), event.orderId());
        assertEquals(NOW, event.placedAt());
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingInventory() {
        List<String> queried = new ArrayList<>();
        StockQuery stock = (sku, quantity) -> {
            queried.add(sku);
            return true;
        };
        AtomicReference<Order> saved = new AtomicReference<>();
        List<Object> published = new ArrayList<>();
        OrderPlacementService service = new OrderPlacementService(
                stock, saved::set, published::add, fixedClock()
        );
        PlaceOrderCommand invalid =
                PlaceOrderCommandBuilder.aPlaceOrder()
                        .withQuantity(0)
                        .build();

        assertThrows(IllegalArgumentException.class,
                () -> service.place(invalid));
        assertTrue(queried.isEmpty());
        assertNull(saved.get());
        assertTrue(published.isEmpty());
    }

    @Test
    void rejectsOutOfStockWithoutSavingOrPublishing() {
        StockQuery unavailable = (sku, quantity) -> false;
        AtomicReference<Order> saved = new AtomicReference<>();
        List<Object> published = new ArrayList<>();
        OrderPlacementService service = new OrderPlacementService(
                unavailable, saved::set, published::add, fixedClock()
        );

        PlaceOrderCommand cmd =
                PlaceOrderCommandBuilder.aPlaceOrder()
                        .withQuantity(5)
                        .build();

        assertThrows(IllegalStateException.class,
                () -> service.place(cmd));
        assertNull(saved.get());
        assertTrue(published.isEmpty());
    }
}
```

In these three tests, the command builder changes only the condition under test. Neither a database nor a Spring context is needed to prove input rejection, out-of-stock rejection, and publishing one event in this sample implementation.

### 8.1. Why Use `Clock.fixed`?

If tests let the service read system time and then assert against another `Instant.now()`, results easily drift by milliseconds or depend on CI machine speed. `Clock.fixed` keeps timestamps consistent across the aggregate and the event, making tests repeatable locally and on CI.

### 8.2. Never Assert Merely That "`build()` Does Not Throw"

A good test does not stop at:

```java
assertNotNull(PlaceOrderCommandBuilder.aPlaceOrder().build());
```

A test must verify **behavior of the system under test**, such as "quantity 0 is rejected before querying inventory" or "a valid command emits `OrderPlaced` with the matching ID and timestamp". Builders support Given, never replacing Then.

## 9. Module Testing with `@ApplicationModuleTest` and Builders

When verifying Spring bean wiring and events within the `orders` module scope, use `@ApplicationModuleTest`. The test class should reside in the package of the module under test so Spring Modulith identifies the module properly.

### 9.1. Test-Only Collaborators

Example `src/test/java/com/example/shop/orders/OrderModuleFixtureConfig.java`:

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
class OrderModuleFixtureConfig {

    @Bean
    @Primary
    StockQuery stockQuery() {
        return (sku, quantity) -> "SKU-001".equals(sku)
                && quantity <= 5;
    }

    @Bean
    @Primary
    OrderRepository orderRepository() {
        // Sample module test verifies returned state and events, not persistence.
        return order -> {};
    }

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T09:00:00Z"),
                ZoneOffset.UTC
        );
    }
}
```

These are **test-only** beans. In a project that already defines implementations of `StockQuery`, the repository, or `Clock`, using `@Primary`/`@Import` requires considering the actual bean definitions; the application may need mocking/bean replacement rather than duplicate definitions. Never place these stub configurations into production code just to make a test run.

### 9.2. Command Builder Triggers Behavior; Events Are Observed

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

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
    void placesOrderAndPublishesEvent(PublishedEvents published) {
        PlaceOrderCommand command =
                PlaceOrderCommandBuilder.aPlaceOrder()
                        .withQuantity(2)
                        .build();

        Order placed = service.place(command);

        assertThat(placed.status()).isEqualTo(OrderStatus.PLACED);
        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(command.orderId());
                    assertThat(event.placedAt()).isEqualTo(placed.placedAt());
                });
    }
}
```

`PublishedEvents` from Spring Modulith test support observes events published during the test. Asserting that an event was published **does not mean** an asynchronous listener in another module succeeded; verifying consumer side effects/transactions requires an appropriate integration test.

**Key point:** the aggregate builder must not be used to pre-construct a `PLACED` order and claim the service "placed the order". The module test must invoke `OrderPlacementService.place(command)` to test actual state transitions and event publication.

## 10. Aggregate Builders in State-Transition Tests

When testing order cancellation, Given must be a `PLACED` aggregate:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class OrderCancellationTest {

    @Test
    void cancelsPlacedOrder() {
        Order placed = OrderAggregateBuilder.anOrder()
                .asPlacedAt(Instant.parse("2026-01-01T09:00:00Z"))
                .build();

        Instant cancellation =
                Instant.parse("2026-01-01T09:10:00Z");
        placed.cancel(cancellation);

        assertEquals(OrderStatus.CANCELLED, placed.status());
        assertEquals(cancellation, placed.cancelledAt());
    }

    @Test
    void cannotCancelDraft() {
        Order draft = OrderAggregateBuilder.anOrder()
                .asDraft()
                .build();

        assertThrows(IllegalStateException.class,
                () -> draft.cancel(
                        Instant.parse("2026-01-01T09:10:00Z")
                ));
        assertEquals(OrderStatus.DRAFT, draft.status());
    }
}
```

If the real system uses an idempotent cancellation policy rather than throwing on repeated cancellation, the builder and assertions must match that contract. Do not copy the illustrative state machine verbatim as a universal rule for every domain.

## 11. Builders and Event Data: Distinguishing Producer Tests from Consumer Tests

When `OrderPlaced` exists, three distinct tests typically need different data:

| Goal | Given data | What to assert |
| --- | --- | --- |
| Service publishes event | `PlaceOrderCommandBuilder` creates valid command | Invoke real service; observe `OrderPlaced` published |
| Listener consumes event | Dedicated contract-valid `OrderPlaced` fixture | Consumer handles payload properly with expected side effects |
| End-to-end via broker | Command + configured DB/broker fixtures | Event is delivered and processed under real transaction/retry rules |

A dedicated event fixture can look like:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

final class OrderEventFixtures {

    private OrderEventFixtures() {}

    static OrderPlaced orderPlaced() {
        return new OrderPlaced(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                Instant.parse("2026-01-01T09:00:00Z")
        );
    }
}
```

**Avoid:** creating an event from a fixture inside a publisher test and merely asserting on the fields of the object you built; that proves nothing about whether `OrderPlacementService` ever published anything.

For asynchronous listeners, never rely on `Thread.sleep(100)`. Choose an observable completion condition and a waiting mechanism with a reasonable timeout. When going through a message broker, account for duplicate delivery, event ordering, retries, and idempotency per the actual design.

## 12. Builders Meeting the Database: Who Is Responsible for Saving?

An aggregate builder produces a valid `Order` in memory. However, **it does not by itself prove** JPA mappings, unique constraints, transactions, migrations, or database consistency.

An integration test can choose:

1. **Aggregate builder → `repository.save(...)`:** used to verify mappings/persistence on a valid aggregate without going through the application service.
2. **Command builder → application service → repository:** used to verify the full business flow and persistence across proper boundaries.
3. **`@Sql`/direct datasets:** used when testing queries, migrations, legacy data recovery, or intentionally invalid database states to verify code rejects them; document clearly because SQL can bypass domain validation.

Example resource layout:

```text
src/test/
├── java/com/example/shop/orders/
│   ├── PlaceOrderCommandBuilder.java
│   ├── OrderAggregateBuilder.java
│   └── OrderPersistenceIT.java
└── resources/test-data/orders/
    ├── placed-order.sql
    └── cleanup.sql
```

For `OrderPersistenceIT`, verify that the aggregate is persisted with `status = PLACED` and the expected `placed_at`, then query it back through the real repository. SQL fixtures should only represent valid states for happy paths; invariant-violating fixtures belong in dedicated validation tests.

### 12.1. Data Independence Between Tests

- Create a fresh builder per test; never share a `static mutable builder` or mutable aggregate.
- When tests write to a DB, use distinct UUIDs across concurrent cases or ensure reliable rollback/cleanup.
- Tests must not depend on JUnit execution order or rows left behind by an earlier test.
- Use a database engine and migrations matching production when testing transactions, locking, and constraints.
- Resources outside the test transaction (asynchronous events, external brokers) may **not** roll back alongside the test DB; provide separate cleanup or idempotency mechanisms.

**Never hardcode real personal data** inside command/aggregate builders. Use synthetic or properly anonymized customer names, SKUs, emails, and addresses per organizational policy.

## 13. Module Boundaries: Builders Must Not Expose Implementation

A common anti-pattern is placing `OrderTestBuilder` in production sources or letting an `orders` test builder know about `inventory.internal.StockJpaRepository` just to "ensure stock exists".

In Spring Modulith, the `inventory` module owns its internal repositories and publishes APIs like `StockQuery`. Therefore:

- `orders` unit tests: use a `StockQuery` fake/stub against the public API.
- `@ApplicationModuleTest` for `orders`: import test-only beans for `StockQuery` and allowed collaborators.
- Cross-module integration tests: set up each module's state via intentional APIs/test setups rather than making internal repositories public just for test convenience.
- Architectural tests: run `ApplicationModules.verify()` to detect illegal module relationships.

At `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void boundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Architectural tests verify static dependencies recognized by Spring Modulith; they do not verify that builders construct valid state. Business tests verify invariants and behavior; they do not replace architectural verification. Both are required for overall quality.

### 13.1. Test-Only Code Must Live in the Right Source Set

`PlaceOrderCommandBuilder`, `OrderAggregateBuilder`, `OrderEventFixtures`, and `OrderModuleFixtureConfig` belong in `src/test/java`. If multiple Maven/Gradle build modules share test helpers, organize them via Gradle `java-test-fixtures` or a Maven test-scoped artifact; **production code must never depend on test fixtures**.

Do not create `com.example.shop.testing` under `src/main/java` just so all modules can import it: under default module detection, that package could be recognized as an unintended application module.

## 14. Designing a Test Matrix from Builders

Instead of generating unbounded data, choose variants that **protect real rules**:

| Case | Builder | Override from defaults | Expectation |
| --- | --- | --- | --- |
| C-01 | Command | None | Order placed; `PLACED` state and right event |
| C-02 | Command | `withQuantity(0)` | Rejected before calling inventory; nothing saved/published |
| C-03 | Command | `withSku(null)` | Rejected due to missing SKU input |
| C-04 | Command | `withQuantity(5)`, stock available | Placed with exact quantity |
| C-05 | Command | `withQuantity(6)`, stock available up to 5 | Rejected as out of stock per stub |
| A-01 | Aggregate | `asDraft()` | `DRAFT`, both timestamps `null` |
| A-02 | Aggregate | `asPlacedAt(t)` | `PLACED`, with `placedAt = t` |
| A-03 | Aggregate | `asCancelledAt(t2)` | `CANCELLED`, with transition history |
| A-04 | Aggregate | `asCancelledAt(tBeforePlacement)` | `build()` rejected by invariant |
| I-01 | Command or aggregate | Fresh ID, placed state | DB saves/reads exact state |
| E-01 | Command + service | Fixed ID/time | Real publisher emits exact `OrderPlaced` |

In C-05, the stub must enforce a **quantity threshold** so the difference between 5 and 6 actually matters; if the fake always returns `true`, that case does not truly test the out-of-stock rule. In practice, the matrix should focus on meaningful boundary values and negative paths rather than every random permutation.

### 14.1. Builders Are Part of Tests, So They Can Be Wrong Too

A builder with outdated defaults can break dozens of tests when business rules evolve, or worse: keep all tests PASSING in an obsolete invalid state because builders bypass validation.

To mitigate this:

- Centralize standard default values in one clearly named place.
- Keep builders small, with no DB/HTTP/event dependencies.
- Use production constructors/domain methods to validate aggregates.
- Write a few small unit tests verifying the fixture builders themselves, especially for complex states.
- When an invariant changes, update both builders and **assertions** to reflect the business rule rather than tweaking defaults solely to turn tests green.

## 15. CI Quality Gate: Builders Assist, Never Replace Verification

A sound flow:

```mermaid
flowchart TD
    SRC["Commit / Pull request"] --> COMP["Compile production and tests"]
    COMP --> ARCH["ApplicationModules.verify(): module boundaries"]
    ARCH -->|"FAIL"| FAIL["CI FAIL"]
    ARCH -->|"PASS"| UNIT["Unit tests: builders + domain invariants"]
    UNIT --> MOD["@ApplicationModuleTest: command + event"]
    MOD --> INT["Database / integration tests"]
    INT --> PASS["All required checks pass"]
    UNIT -->|"FAIL"| FAIL
    MOD -->|"FAIL"| FAIL
    INT -->|"FAIL"| FAIL
```

Typical commands with Maven:

```bash
# Run architectural test separately, then full configured lifecycle.
./mvnw -B -Dtest=ModuleArchitectureTest test
./mvnw -B verify
```

Or Gradle:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

Maven `verify` runs Failsafe integration tests only when the plugin/lifecycle is configured; Gradle `check` runs custom integration tasks only when wired into the task graph. In multi-project builds, ensure commands target the right subproject containing the tests.

Read Surefire/Gradle reports to verify that **`ModuleArchitectureTest`, `OrderDomainTest`, `OrderPlacementServiceTest`, `OrderModuleTest`**, and required integration tests actually ran. Never use `-DskipTests`, Gradle `-x test`, `ignoreFailures`, or GitHub Actions `continue-on-error` to fabricate a green build.

### 15.1. Negative Gate Check to Prevent Boundary Regressions

1. On a test branch, make a production class in `orders` reference a `public` type in `inventory.internal`.
2. Verify Java compilation may PASS; `ApplicationModules.verify()` must FAIL if policy/module detection works as intended.
3. Confirm the CI job/required check FAILS; never merge the violation.
4. Fix the caller to use `inventory.StockQuery` or an appropriate reviewed API.
5. Run structural and behavioral suites; confirm PASS and that builders still reflect the domain.

**Note:** some builds may lack test dependencies, JUnit Jupiter activation, or correct module scanning scope; if the structural test does not execute, fix discovery before declaring the architecture valid.

## 16. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| A single generic builder with arbitrary `withStatus`, `withPlacedAt`, `withCancelledAt` | Impossible aggregate states get created | Use domain transitions via an aggregate builder |
| Using aggregate builder to craft expected output without calling the service | Application behavior goes untested | Use a command builder to invoke the real service |
| Builder auto-saves to DB | Unit tests silently depend on infrastructure | Separate object builders from persistence setup |
| Builder publishes events | Publisher tests pass even when service emits nothing | Invoke the service and assert via `PublishedEvents` |
| Shared `static mutable builder` | Test ordering/race conditions cause flakiness | Create a new builder per test |
| Uncontrolled random IDs/times | Hard to reproduce failures and write assertions | Use a fixed Clock, intentional IDs, or logged fresh UUIDs |
| Aggregate builder bypasses validation | Tests execute on impossible states | Always invoke domain factories and methods |
| Blocking invalid inputs in the builder when testing service validation | Code under test is never reached | Command builder creates intentionally invalid input; assert at the right validation layer |
| `orders` unit test imports `inventory.internal` | Coupling to another module's internals | Stub via `StockQuery` |
| Placing fixture builders in `src/main/java` | Leaks APIs/test data into production | Keep in `src/test/java` or a test-fixtures artifact |
| Tests from two builders reuse the same ID in parallel DB runs | Unique key collisions/cross-test cleanup interference | Use distinct IDs, transaction isolation, or cleanup |
| Running only structural tests, skipping unit/module/integration | Business/data regressions go unnoticed | Require CI checks for both groups |

## 17. Hands-On Exercise: Designing Builders That Protect Both Data and Modules

**Context:** Spring Boot application `com.example.shop.ShopApplication` has `orders` and `inventory`. `orders` publishes commands/events and owns its aggregate; `inventory` publishes `StockQuery`.

### Part A — Design the Input Builder

1. Create `PlaceOrderCommand` with order ID, customer ID, SKU, and quantity fields.
2. Create `PlaceOrderCommandBuilder.aPlaceOrder()` with valid defaults.
3. Support `withQuantity(...)`, `withSku(...)`, and `withOrderId(...)`.
4. Test a valid command, quantity 0, and null SKU; document whether validation occurs in the constructor or service.
5. Ensure the builder neither accesses a database nor mutates module state.

### Part B — Design the Aggregate Builder

1. Implement the example's DRAFT → PLACED → CANCELLED state machine.
2. Enforce invariants in `Order.draft`, `place`, and `cancel`.
3. Create `OrderAggregateBuilder.anOrder()`, `asPlacedAt(...)`, and `asCancelledAt(...)`.
4. Write tests verifying valid timestamp history; attempt cancelling before placement to confirm the builder **does not bypass invariants**.
5. Verify two `build()` calls return two distinct aggregate objects.

### Part C — Verify Behavior/Module/Events

1. Create `OrderPlacementService` depending on `StockQuery`, `OrderRepository`, and `ApplicationEventPublisher`.
2. Write unit tests using the command builder and fakes for `StockQuery`/repository to verify out-of-stock, validation, and success cases.
3. Write an `@ApplicationModuleTest` in the `orders` package, importing test-only config and passing a command from the builder.
4. Assert `PLACED` state and `OrderPlaced` emitted by the **real service**.
5. Separate an event consumer test using a dedicated event fixture if the system has listeners.

### Part D — Verify Persistence/CI

1. Pick a DB test case checking that order state is persisted and queried back using a real repository or appropriate `@Sql`.
2. Configure IDs/cleanup or transaction isolation for parallel test runs.
3. Run `ApplicationModules.verify()` and cross-check `inventory`'s public API.
4. Introduce a temporary dependency violation into `inventory.internal` to confirm CI truly FAILS.
5. Fix the dependency and re-run all required checks.

### Acceptance Criteria

- [ ] Command builder creates valid inputs and **intentionally** invalid inputs.
- [ ] Aggregate builder creates only valid states through domain transitions, unless a test is specifically verifying validation failure itself.
- [ ] Default builder stays small and readable, with no repository/event/context calls.
- [ ] Unit tests cover success, validation, and out-of-stock with one clear input variation each.
- [ ] `@ApplicationModuleTest` exercises the real service and observes published events.
- [ ] DB integration tests use real schemas/constraints with proper isolation and cleanup.
- [ ] `orders` has no direct dependency on `inventory.internal`.
- [ ] Both `ApplicationModules.verify()` and behavioral tests are discovered and executed by CI.
- [ ] Both architectural errors and behavioral errors can fail required checks.

## 18. Self-Check Questions

1. Why do we need separate builders for creating `PlaceOrderCommand` and creating `Order`?
2. Why might a command builder allow `quantity = 0` in a negative test while an aggregate builder should not construct a quantity-0 order for happy paths?
3. What is the advantage of `OrderAggregateBuilder.asCancelledAt(...)` calling `place` then `cancel` compared to setting `status = CANCELLED` directly?
4. When should you use a command builder versus an aggregate builder?
5. Why does adding `saveToDatabase()` or `publishEvent()` methods to a builder blur test responsibility boundaries?
6. When testing `OrderPlacementService` rejecting an out-of-stock order, what should you assert besides the exception?
7. Does a test that uses an event fixture and asserts on the event's fields prove a real service published the event?
8. What aspect does `@ApplicationModuleTest` protect, and what aspect does `ApplicationModules.verify()` protect?
9. Why shouldn't an `orders` test fixture builder import `inventory.internal.StockJpaRepository`?
10. If CI is green but neither `ModuleArchitectureTest` nor `OrderModuleTest` appears in the report, what do you need to check?

**Key Takeaway:** A *command builder* describes **the input under test**; an *aggregate builder* describes **valid module state** and must respect domain invariants. Keep builders in test scope, use stable defaults, and avoid side effects. With Spring Modulith, pair command builders with `@ApplicationModuleTest`/event tests, aggregate builders with unit/persistence tests, keep cross-module interaction on published APIs, and always run `ApplicationModules.verify()` in CI.
