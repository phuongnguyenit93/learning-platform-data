# Boundary and Invalid Data

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — hone skills for verifying Spring Modulith application boundaries with `ApplicationModules`, module dependency rules, `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates.

## 1. The Problem: Happy Paths Are Green While Bugs Appear Right at the Boundaries

The `orders` module accepts order requests. Unit tests with quantity 2 always PASS. In deployment, however, the API accepts `quantity = 0` or `quantity = 11` even though business rules allow only 1 through 10; a request with a whitespace-only SKU slips through to `inventory`; or an `OrderPlaced` message missing an order ID causes a listener to write corrupt data.

These issues will not be caught merely by cloning happy-path fixtures into dozens of random variants. You must deliberately choose **boundary data** and **invalid data** to verify:

- Minimum/maximum limits and *off-by-one* bugs.
- `null`, empty, whitespace-only values, duplicate identifiers, or missing required fields.
- Impossible aggregate states and illegal state transitions.
- Contracts between application modules: what must be rejected at the boundary, and what must not happen after rejection?
- Database constraints and untrusted data/events arriving from external systems.

**Critical goal:** a *negative test* should normally **PASS** when the system rejects bad data properly. Do not confuse "invalid input" with "the test must be red". A test must FAIL when the system accepts bad data, triggers unauthorized side effects, or returns an error violating the contract.

After this lesson, you will be able to:

1. Divide input domains into **equivalence partitions** and pick boundary points intentionally.
2. Distinguish invalid commands, invalid aggregates, invalid event payloads, and invalid database rows.
3. Write JUnit 5 parameterized tests with `@ParameterizedTest`, `@ValueSource`, `@NullAndEmptySource`, or `@MethodSource`.
4. Assert both the **exception** and **absence of side effects**: no inventory call, no order saved, and no event published when input is rejected.
5. Verify error handling in `@ApplicationModuleTest`, database constraints, and event consumers while respecting module APIs.
6. Combine these behavioral tests with `ApplicationModules.verify()` and CI quality gates to catch both regressions and illegal architectural dependencies.

## 2. Classification: How Does Boundary Data Differ from Invalid Data?

Suppose an order request allows quantities **from 1 to 10, inclusive**.

| Value | Classification | Expected outcome |
| --- | --- | --- |
| `1` | Lower **valid** boundary | Allowed to proceed to stock lookup |
| `2` | Representative interior valid value | Allowed to proceed |
| `10` | Upper **valid** boundary | Allowed to proceed |
| `0` | Just below lower boundary, **invalid** | Rejected before any side effects |
| `-1` | Invalid, negative | Rejected |
| `11` | Just above upper boundary, **invalid** | Rejected |
| `Integer.MAX_VALUE` | Invalid, extreme value | Rejected without arithmetic overflow |

For integer quantities, the set `0, 1, 10, 11` hits both key boundary pairs. `-1` and extremes may be needed when the code performs arithmetic, casts, or risks overflow. You do not need to run every integer from -1,000 to 1,000 to catch a bug in `quantity <= 10`.

### 2.1. Equivalence Partitioning

An equivalence partition is a group of inputs that we **expect** the code to handle through the same branch or rule. For quantity:

```text
                Invalid       Valid        Invalid
... -2  -1  0 | 1  2 ... 9  10 | 11  12 ...
              ^ ^          ^  ^
              0 1         10 11
```

Pick a representative from each region plus points right next to the boundary. Add more partitions if business rules introduce other thresholds, for instance:

- Available stock 5: `quantity = 5` and `6` separate "sufficient" from "out of stock".
- Free shipping starting at 500,000 VND: values just below, equal to, and above the threshold.
- Request expires after 30 minutes: timestamps right before, equal to, and right after the cutoff.

**Do not infer thresholds from the framework.** The numbers 1, 10, 5, and 30 minutes in this lesson are **assumed example contracts**; in real projects, derive rules from business specifications or API documentation.

### 2.2. Matrix of Common Data Categories

| Input type | Valid/boundary data to consider | Invalid data to consider |
| --- | --- | --- |
| Integers | Minimum, maximum, one interior value | Minimum-1, maximum+1, negative, extremes, arithmetic overflow |
| Required strings | Single valid character, maximum allowed length | `null`, `""`, whitespace, too long, malformed format |
| UUID/ID | Existing ID, non-existent ID | `null`, malformed string at HTTP boundary, duplicate ID |
| Collections | Empty if allowed, single element, max size | `null` if forbidden, exceeds limit, duplicate elements |
| Enum/status | Supported values and valid transitions | Unknown value in payload, transition violating state machine |
| Time | Before cutoff, at cutoff, after cutoff | Reversed timestamps, wrong timezone/precision |
| Monetary amounts | 0 if allowed, minimum, maximum, scale | Negative, over limit, uncontracted scale/rounding |
| Events/messages | Complete payload, valid schema/version | Missing ID, invalid quantity, bad schema, duplicate/out-of-order |
| DB data | Rows satisfying NOT NULL, CHECK, FK, UNIQUE | Rows violating each specific constraint |

Not every field needs every row of this table. Pick only the partitions truly tied to the **scenario and risk** you need to guard.

## 3. Framing Questions with Given–When–Then

Before writing invalid fixtures, write down expectations:

```text
Scenario: reject quantity = 0 in orders

Given:
  PlaceOrderCommand(valid orderId, "SKU-001", quantity = 0)
  Fake StockQuery capable of recording calls
  Fake OrderStore capable of recording saved records
  Fake event publisher capable of recording events
When:
  OrderPlacementService.place(command)
Then:
  Throws validation error per contract
  StockQuery is not called
  No Order is saved
  No OrderPlaced event is published
```

Place it beside another scenario:

```text
Scenario: quantity = 10 is valid, but inventory only has 9

Given:
  Valid command with quantity = 10
  StockQuery returns false
When:
  OrderPlacementService.place(command)
Then:
  Throws "out of stock" error, not a validation error
  StockQuery is called once
  No order is saved and no event is published
```

**These two errors need distinct outcomes:** invalid input must stop **before calling external modules**; valid input whose business condition is unmet must reach the `StockQuery` contract before being rejected.

```mermaid
flowchart TD
    IN["PlaceOrderCommand"] --> V{"Valid input?"}
    V -->|"No"| REJ["Validation error"]
    REJ --> NO["0 stock calls / 0 saves / 0 events"]
    V -->|"Yes"| Q["inventory.StockQuery (public API)"]
    Q --> S{"Enough stock?"}
    S -->|"No"| OUT["Out-of-stock error"]
    OUT --> NO2["0 saves / 0 events"]
    S -->|"Yes"| SAVE["Save Order"]
    SAVE --> PUB["Publish OrderPlaced"]
```

## 4. A Small Java Model for Practice

Suppose a Spring Boot application has `com.example.shop.ShopApplication` and two application modules in packages `orders` and `inventory`:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── PlaceOrderCommand.java
│   │   ├── Order.java
│   │   ├── OrderStatus.java
│   │   ├── OrderStore.java
│   │   ├── OrderPlaced.java
│   │   └── OrderPlacementService.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/StockJpaRepository.java
└── test/java/com/example/shop/
    ├── ModuleArchitectureTest.java
    └── orders/
        ├── OrderBoundaryTest.java
        ├── OrderModuleBoundaryTest.java
        └── OrderBoundaryTestConfig.java
```

This is an illustrative model, not classes pre-generated by Spring Modulith. Under default application module detection, `inventory.internal` is internal implementation inside `inventory`, while `inventory.StockQuery` is the public API usable by other modules when dependency policy permits.

### 4.1. Input Commands Can Carry Unvalidated Data

In `src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId,
        String sku,
        int quantity
) {}
```

This record intentionally **does not validate in its constructor** to illustrate an application service validating data arriving across an input boundary. In a real system, validation may reside in a controller/Bean Validation, the record constructor, or a domain factory. If the constructor itself rejects bad data, negative tests must assert at the **actual point of rejection** instead of trying to bypass validation to force tests into the service.

### 4.2. The Aggregate Still Guards Its Own Invariants

In `OrderStatus.java`:

```java
package com.example.shop.orders;

public enum OrderStatus {
    PLACED, CANCELLED
}
```

In `Order.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record Order(UUID id, String sku, int quantity, OrderStatus status) {

    public Order {
        if (id == null) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity < 1 || quantity > 10) {
            throw new IllegalArgumentException("quantity must be 1..10");
        }
        if (status == null) {
            throw new IllegalArgumentException("status is required");
        }
    }
}
```

Every call constructing an `Order` through this constructor must satisfy invariants. That matters because an API command may be invalid, whereas **an aggregate accepted into the domain should never exist in an invalid state**.

Other types in `orders`:

```java
package com.example.shop.orders;

interface OrderStore {
    void save(Order order);
}
```

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String sku,
        int quantity
) {}
```

`OrderPlaced` does not self-validate in this example so we can also illustrate a malformed event payload arriving from an external/legacy source. In normal publishing flow, only a validated service constructs this event; listeners/adapters receiving untrusted payloads still need an appropriate rejection strategy.

`inventory` API:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

### 4.3. Application Service Validates Inputs Before Any Side Effects

```java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final StockQuery stock;
    private final OrderStore store;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(StockQuery stock, OrderStore store,
                                 ApplicationEventPublisher events) {
        this.stock = stock;
        this.store = store;
        this.events = events;
    }

    public Order place(PlaceOrderCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }

        // Domain constructor validates id, sku, and quantity completely.
        Order order = new Order(
                command.orderId(), command.sku(),
                command.quantity(), OrderStatus.PLACED
        );

        if (!stock.available(order.sku(), order.quantity())) {
            throw new IllegalStateException("Out of stock");
        }

        store.save(order);
        events.publishEvent(new OrderPlaced(
                order.id(), order.sku(), order.quantity()
        ));
        return order;
    }
}
```

The sequence is chosen intentionally: **validate → query stock → save → publish**. If the `Order` constructor throws `IllegalArgumentException`, `StockQuery` is never called. This example omits transactions, idempotency, outbox handling, or recovering when save succeeds and publish fails; those risks belong to separate integration scenarios and require matching design and tests.

## 5. JUnit 5: Testing All Four Boundary Points with Parameterized Tests

Create `src/test/java/com/example/shop/orders/OrderBoundaryTest.java`. A test harness records side effects that must not occur:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.context.ApplicationEventPublisher;
import com.example.shop.inventory.StockQuery;

class OrderBoundaryTest {

    private static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");

    private record Harness(
            OrderPlacementService service,
            AtomicInteger stockCalls,
            List<Order> saved,
            List<Object> published
    ) {}

    private Harness harness(boolean stockAvailable) {
        AtomicInteger stockCalls = new AtomicInteger();
        List<Order> saved = new ArrayList<>();
        List<Object> published = new ArrayList<>();

        StockQuery stock = (sku, quantity) -> {
            stockCalls.incrementAndGet();
            return stockAvailable;
        };
        OrderStore store = saved::add;
        ApplicationEventPublisher events = published::add;

        return new Harness(
                new OrderPlacementService(stock, store, events),
                stockCalls, saved, published
        );
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 10})
    void acceptsBothValidQuantityBoundaries(int quantity) {
        Harness h = harness(true);
        PlaceOrderCommand command =
                new PlaceOrderCommand(ORDER_ID, "SKU-001", quantity);

        Order result = h.service().place(command);

        assertEquals(quantity, result.quantity());
        assertEquals(1, h.stockCalls().get());
        assertEquals(1, h.saved().size());
        assertEquals(1, h.published().size());
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1, 11, Integer.MAX_VALUE})
    void rejectsQuantityOutsideTheAllowedRange(int quantity) {
        Harness h = harness(true);
        PlaceOrderCommand command =
                new PlaceOrderCommand(ORDER_ID, "SKU-001", quantity);

        assertThrows(IllegalArgumentException.class,
                () -> h.service().place(command));

        assertEquals(0, h.stockCalls().get());
        assertTrue(h.saved().isEmpty());
        assertTrue(h.published().isEmpty());
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void rejectsMissingOrBlankSku(String sku) {
        Harness h = harness(true);

        assertThrows(IllegalArgumentException.class,
                () -> h.service().place(
                        new PlaceOrderCommand(ORDER_ID, sku, 2)));

        assertEquals(0, h.stockCalls().get());
        assertTrue(h.saved().isEmpty());
        assertTrue(h.published().isEmpty());
    }

    @Test
    void rejectsMissingIdBeforeLookingUpStock() {
        Harness h = harness(true);

        assertThrows(IllegalArgumentException.class,
                () -> h.service().place(
                        new PlaceOrderCommand(null, "SKU-001", 2)));

        assertEquals(0, h.stockCalls().get());
        assertTrue(h.saved().isEmpty());
        assertTrue(h.published().isEmpty());
    }

    @Test
    void rejectsNullCommand() {
        Harness h = harness(true);
        assertThrows(IllegalArgumentException.class,
                () -> h.service().place(null));
        assertEquals(0, h.stockCalls().get());
        assertTrue(h.saved().isEmpty());
        assertTrue(h.published().isEmpty());
    }

    @Test
    void insufficientStockIsNotAnInputValidationError() {
        Harness h = harness(false);

        assertThrows(IllegalStateException.class,
                () -> h.service().place(
                        new PlaceOrderCommand(ORDER_ID, "SKU-001", 10)));

        assertEquals(1, h.stockCalls().get());
        assertTrue(h.saved().isEmpty());
        assertTrue(h.published().isEmpty());
    }
}
```

**How to read this test:**

- `@ValueSource(ints = {1, 10})` tests both **valid** ends of the range.
- `{0, -1, 11, Integer.MAX_VALUE}` tests **invalid** regions that the code must filter out before checking stock.
- `@NullAndEmptySource` combined with `@ValueSource(strings = {" ", "\t"})` covers `null`, empty, and whitespace-only SKUs.
- Missing-ID and `null`-command tests cover two distinct boundaries.
- Out-of-stock is a **business rejection** of valid input: `stockCalls = 1`, unlike `stockCalls = 0` for validation rejection.
- `saved.isEmpty()` and `published.isEmpty()` assert **no side effects**, preventing a test that only checks an exception while the service already persisted the order beforehand.

### 5.1. When Do You Need `@MethodSource`?

When a scenario involves multiple interacting fields, a clearly named `@MethodSource` can be easier to maintain than multiple standalone `@ValueSource` annotations. For example:

```java
// Place inside OrderBoundaryTest, adding imports:
// import java.util.stream.Stream;
// import org.junit.jupiter.params.provider.Arguments;
// import org.junit.jupiter.params.provider.MethodSource;

static Stream<Arguments> invalidCommands() {
    return Stream.of(
        Arguments.of("missing id",
            new PlaceOrderCommand(null, "SKU-001", 2)),
        Arguments.of("blank sku",
            new PlaceOrderCommand(ORDER_ID, " ", 2)),
        Arguments.of("zero quantity",
            new PlaceOrderCommand(ORDER_ID, "SKU-001", 0)),
        Arguments.of("above maximum",
            new PlaceOrderCommand(ORDER_ID, "SKU-001", 11))
    );
}

@ParameterizedTest(name = "{0}")
@MethodSource("invalidCommands")
void rejectsInvalidCommandWithoutSideEffects(
        String reason, PlaceOrderCommand command) {
    Harness h = harness(true);
    assertThrows(IllegalArgumentException.class,
            () -> h.service().place(command));
    assertEquals(0, h.stockCalls().get());
    assertTrue(h.saved().isEmpty());
    assertTrue(h.published().isEmpty());
}
```

This is an **extension inside the test class above**, not a standalone Java file; add the noted imports when applying it. Case names like "missing id" make CI reports tell you **which data partition** failed instead of just showing an invocation index.

### 5.2. Valid Boundaries Must Produce Right Behavior, Not Just "Do Not Throw"

A weak test looks like:

```java
assertDoesNotThrow(() -> service.place(validCommand));
```

It only proves no exception occurred; it fails to verify state, save counts, and events. When testing `quantity = 1` and `10`, assert that the quantity is preserved and side effects match the contract. Conversely, for invalid data, do not merely assert the exception; assert **no side effects occurred**.

## 6. Where Should Validation Live? API, Command, Aggregate, and Database

The same `quantity` rule can be guarded at several layers, each with different goals and failure modes:

| Layer | Input | Responsibility | Appropriate test |
| --- | --- | --- | --- |
| HTTP/API adapter | JSON, path/query params, body | Check syntax, format, Bean Validation, 4xx responses | Controller/API test |
| Application service | Typed Java command | Reject invalid commands before calling external modules/saving/publishing | Unit/`@ApplicationModuleTest` |
| Aggregate/value object | Constructor, factory, transitions | Preserve domain invariants even when callers bypass HTTP | Domain unit test |
| Database | SQL insert/update, schema | Enforce `NOT NULL`, `CHECK`, `UNIQUE`, `FK`, and storage consistency | DB integration test |
| Event/message consumer | Payload from module or external system | Check schema/version/semantics; do not process bad payloads | Consumer/integration test |

Never use one layer as an excuse to drop all others. Having `@NotBlank` on an HTTP DTO alone is insufficient if the service is also invoked by a scheduler or an event listener.

### 6.1. Bean Validation Does Not Automatically Run on Plain Record Construction

A DTO at the API boundary might declare:

```java
package com.example.shop.orders;

import java.util.UUID;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record PlaceOrderRequest(
        @NotNull UUID orderId,
        @NotBlank String sku,
        @Min(1) @Max(10) int quantity
) {}
```

Annotations only declare constraints. `new PlaceOrderRequest(null, "", 0)` **does not throw automatically** because of annotations; a Validator must be invoked or an adapter/framework must trigger validation (such as `@Valid` on a controller parameter with Spring Validation configured).

A pure Bean Validation unit test can use `jakarta.validation.Validator`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;

class PlaceOrderRequestValidationTest {

    @Test
    void invalidRequestHasThreeConstraintViolations() {
        try (var factory = Validation.buildDefaultValidatorFactory()) {
            Validator validator = factory.getValidator();
            var violations = validator.validate(
                    new PlaceOrderRequest(null, " ", 0));

            assertEquals(3, violations.size());
        }
    }
}
```

This example requires a Bean Validation provider (such as Hibernate Validator) on the test runtime classpath. Error messages, validation groups, and violation ordering can vary across providers/configurations; tests should prefer verifying **the field and violation type** if the API contract needs stronger guarantees than count alone. If a project uses validation groups or custom constraints, adjust the "3 violations" assertion accordingly.

### 6.2. Do Not Turn Syntax-Error Tests into Business-Rule Tests

With JSON `{"quantity":"not-a-number"}`, failure can occur during **deserialization** before Bean Validation runs. With `quantity = 0` after successful parsing, failure comes from **constraint/domain validation**. Both cases may return 4xx, yet they need distinct diagnostics and assertions.

API tests should verify response codes and error shapes per the project's HTTP contract. Never assume every application returns `400` for every business error: HTTP status codes and error formats must be decided at the adapter/controller layer.

## 7. Invalid Aggregate State: Never Use Valid Fixtures to Circumvent Invariants

An aggregate in `PLACED` state with `quantity = 0` is invalid data in this example. Aggregate tests should verify that constructors/domain methods reject such states:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderInvariantTest {

    @Test
    void orderCannotExistWithZeroQuantity() {
        UUID id = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");

        assertThrows(IllegalArgumentException.class,
                () -> new Order(id, "SKU-001", 0, OrderStatus.PLACED));
    }

    @Test
    void orderAcceptsUpperBoundary() {
        Order order = new Order(
                UUID.randomUUID(), "SKU-001", 10, OrderStatus.PLACED);
        assertEquals(10, order.quantity());
    }
}
```

These tests verify **domain invariants**, whereas `OrderBoundaryTest` in Section 5 verifies **command flow and side effects**. The two test layers do not completely overlap.

### 7.1. Invalid Fixtures Must Be Named and Used for Their Intended Purpose

A test builder can produce invalid inputs:

```java
static PlaceOrderCommand invalidZeroQuantity() {
    return new PlaceOrderCommand(
            UUID.fromString("11111111-1111-1111-1111-111111111111"),
            "SKU-001", 0);
}
```

This is a reasonable input fixture for a **negative command test**, yet you should never add `OrderAggregateBuilder.asPlacedWithQuantityZero()` using reflection/setters to construct an `Order` disallowed by its constructor. When testing corrupt legacy data, use a dedicated test dataset at the persistence/migration layer and assert detection/rejection/repair as required.

## 8. Time Boundaries: Exactly at the Cutoff

Boundary data is not limited to integers. Suppose an **illustrative rule**: a `PLACED` order may be cancelled within **30 minutes from `placedAt`**, inclusive of the cutoff instant.

| Cancellation request time | Expected |
| --- | --- |
| `placedAt + 30 minutes - 1 nanosecond` | Allowed |
| `placedAt + 30 minutes` | Allowed, assuming inclusive contract |
| `placedAt + 30 minutes + 1 nanosecond` | Rejected |
| Before `placedAt` | Should likely be rejected as invalid timeline data |

An illustrative value/policy class:

```java
package com.example.shop.orders;

import java.time.Duration;
import java.time.Instant;

public final class CancellationWindow {

    private static final Duration WINDOW = Duration.ofMinutes(30);

    private CancellationWindow() {}

    public static boolean allows(Instant placedAt, Instant requestedAt) {
        if (placedAt == null || requestedAt == null) {
            throw new IllegalArgumentException("timestamps are required");
        }
        if (requestedAt.isBefore(placedAt)) {
            return false;
        }
        return !requestedAt.isAfter(placedAt.plus(WINDOW));
    }
}
```

Unit test:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class CancellationWindowTest {

    private static final Instant PLACED_AT =
            Instant.parse("2026-01-01T09:00:00Z");

    @Test
    void exactCutoffIsStillAllowed() {
        assertTrue(CancellationWindow.allows(
                PLACED_AT, PLACED_AT.plus(Duration.ofMinutes(30))));
    }

    @Test
    void oneNanosecondAfterCutoffIsRejected() {
        Instant after = PLACED_AT
                .plus(Duration.ofMinutes(30))
                .plusNanos(1);
        assertFalse(CancellationWindow.allows(PLACED_AT, after));
    }

    @Test
    void timeBeforePlacementIsRejected() {
        assertFalse(CancellationWindow.allows(
                PLACED_AT, PLACED_AT.minusSeconds(1)));
    }
}
```

At the unit level, use fixed `Instant` values and avoid calling `Instant.now()`. If the policy depends on "now", inject `Clock` so tests can use `Clock.fixed(...)`. For databases, timestamp column precision might only be microseconds or milliseconds; do not assert that a single nanosecond survives storage/querying intact unless both schema and driver support it. Verify real precision at the integration level.

## 9. `@ApplicationModuleTest`: Boundary Data Within Module Scope

Unit tests exercise code directly. When you need to verify Spring bean wiring in `orders` and events published through Spring infrastructure, use `@ApplicationModuleTest`. Place the test class in `com.example.shop.orders` so Spring Modulith identifies the target module.

### 9.1. Test-Only Collaborators Without a Real Database

`src/test/java/com/example/shop/orders/OrderBoundaryTestConfig.java`:

```java
package com.example.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import com.example.shop.inventory.StockQuery;

@TestConfiguration(proxyBeanMethods = false)
class OrderBoundaryTestConfig {

    @Bean
    @Primary
    StockQuery stockQuery() {
        // Stock boundary for this scenario: up to 5 units of SKU-001.
        return (sku, quantity) ->
                "SKU-001".equals(sku) && quantity <= 5;
    }

    @Bean
    @Primary
    OrderStore orderStore() {
        // This test observes service/events, not persistence.
        return order -> {};
    }
}
```

Because this `@TestConfiguration` lives in the test source set, it is neither a production module nor a way for `orders` to call `inventory.internal`. When a project already defines matching beans, check bean replacement/`@Primary` behavior according to your Spring Boot version and real test context setup to avoid configuration conflicts.

### 9.2. Testing Both Sides of the Stock Threshold

`src/test/java/com/example/shop/orders/OrderModuleBoundaryTest.java`:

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
@Import(OrderBoundaryTestConfig.class)
class OrderModuleBoundaryTest {

    private static final UUID ORDER_ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");

    @Autowired
    OrderPlacementService service;

    @Test
    void fiveItemsCanBePlacedAndPublishAnEvent(
            PublishedEvents published) {
        Order order = service.place(
                new PlaceOrderCommand(ORDER_ID, "SKU-001", 5));

        assertThat(order.quantity()).isEqualTo(5);
        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(ORDER_ID);
                    assertThat(event.quantity()).isEqualTo(5);
                });
    }

    @Test
    void sixItemsAreOutOfStockAndPublishNoPlacementEvent(
            PublishedEvents published) {
        assertThrows(IllegalStateException.class,
                () -> service.place(
                        new PlaceOrderCommand(ORDER_ID, "SKU-001", 6)));

        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

In this example, `5` and `6` **are both valid quantities in the `orders` module** (since the limit is 1..10), yet the `inventory.StockQuery` response flips at threshold 5. Thus:

- `5` → service places the order, event is published.
- `6` → application service rejects due to insufficient stock; no `OrderPlaced` emitted.
- `11` → rejected **before calling `StockQuery`**, because it violates `orders`'s quantity rule.

**Important note:** `PublishedEvents` verifies events actually published within the test scope; it does not prove an external module's asynchronous listener processed them or that the database committed. In the negative example, `isEmpty()` proves no `OrderPlaced` was observed by the test; if multiple event types exist, clarify which event types the contract forbids or allows.

## 10. Invalid Event Payloads: Producers and Consumers Have Different Responsibilities

A conforming `orders` producer might never emit `OrderPlaced(quantity = 0)` because it validates first. Still, a message broker/HTTP adapter may receive messages from an older version, an external system, or a corrupted payload. The **consumer boundary** needs its own defensive strategy:

| Event input | When to test? | Expected behavior to define |
| --- | --- | --- |
| `quantity = 1` | Valid contract at lower boundary | Consumer processes normally |
| `quantity = 10` | Valid contract at upper boundary | Processed normally if policy applies |
| `quantity = 0` | Semantically invalid payload | Reject/quarantine/dead-letter per policy; never write corrupt state |
| `orderId = null` | Missing identifier | Produces no invalid side effects |
| Duplicate event ID | System uses at-least-once delivery | Idempotent per contract |
| Out-of-order events | Stream has versions/sequences | Never overwrite newer state with older state |
| Unsupported schema version | Forward/backward compatibility | Return error or route to specialized handling per policy |

An invalid event fixture can be built right inside **consumer tests**:

```java
package com.example.shop.billing;

import java.util.UUID;
import com.example.shop.orders.OrderPlaced;

final class BillingEventFixtures {

    private BillingEventFixtures() {}

    static OrderPlaced invalidZeroQuantity() {
        return new OrderPlaced(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                "SKU-001",
                0
        );
    }
}
```

The test invokes the real consumer and asserts **nothing is recorded** upon receiving bad data. Example plain-Java consumer:

```java
package com.example.shop.billing;

import com.example.shop.orders.OrderPlaced;

final class BillingOrderHandler {

    private final BillingSink sink;

    BillingOrderHandler(BillingSink sink) {
        this.sink = sink;
    }

    void handle(OrderPlaced event) {
        if (event == null || event.orderId() == null
                || event.sku() == null || event.sku().isBlank()
                || event.quantity() < 1 || event.quantity() > 10) {
            throw new IllegalArgumentException("Invalid OrderPlaced");
        }
        sink.record(event.orderId());
    }
}

interface BillingSink {
    void record(java.util.UUID orderId);
}
```

```java
package com.example.shop.billing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class BillingOrderHandlerTest {

    @Test
    void rejectsInvalidEventWithoutRecordingBilling() {
        List<UUID> recorded = new ArrayList<>();
        BillingOrderHandler handler =
                new BillingOrderHandler(recorded::add);

        assertThrows(IllegalArgumentException.class,
                () -> handler.handle(
                        BillingEventFixtures.invalidZeroQuantity()));

        assertTrue(recorded.isEmpty());
    }
}
```

This is a consumer **unit test**, not an `@ApplicationModuleListener`/message-broker integration test. In Spring Modulith, when using `@ApplicationModuleListener` or post-transaction/asynchronous delivery, also test retries, transaction boundaries, committed state, and dead-lettering or skipping retries for intentionally malformed payloads. Never use `Thread.sleep(100)` to "guess" that a listener finished.

**Module boundary:** `billing` may reference `orders.OrderPlaced` because it is a published event contract, assuming dependency policy permits. It must never import `orders.internal.OrderJpaRepository` to mutate `orders` data directly.

## 11. Database Constraints: Invalid Rows Must Be Rejected at the Storage Layer

Even when services validate thoroughly, a migration script, batch job, or legacy integration can write straight to the database. Persistence constraints must be tested for critical invariants.

**Illustrative** PostgreSQL schema example:

```sql
CREATE TABLE customer_orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(16) NOT NULL,
    CONSTRAINT ck_orders_sku_nonblank CHECK (length(trim(sku)) > 0),
    CONSTRAINT ck_orders_quantity CHECK (quantity BETWEEN 1 AND 10),
    CONSTRAINT ck_orders_status CHECK (status IN ('PLACED', 'CANCELLED'))
);
```

This schema differs from earlier domain examples that include timestamps; the focus here is testing **sku, quantity, status, and ID**. Real projects must use their active migrations/schema rather than creating an alternative test-only table that diverges from production.

### 11.1. Testing the Quantity Constraint with an Invalid Row

Suppose `DataSource`, Spring JDBC, and migrations are configured in the test environment:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class OrderDatabaseConstraintIT {

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void databaseRejectsZeroQuantity() {
        UUID uniqueId = UUID.randomUUID();

        assertThrows(DataIntegrityViolationException.class,
                () -> jdbc.update(
                    "INSERT INTO customer_orders "
                    + "(id, sku, quantity, status) VALUES (?, ?, ?, ?)",
                    uniqueId, "SKU-001", 0, "PLACED"
                ));
    }
}
```

This test is meaningful only when all other columns are valid, the ID does not collide, and the database actually defines `ck_orders_quantity`. `DataIntegrityViolationException` is a broad exception category: in real projects, verify the root cause is specifically the **quantity constraint** (for example via constraint name or SQLState for your database engine), preventing a false PASS caused by an unrelated unique/not-null failure.

Classes named `*IT` may **not be picked up by Maven Surefire by default**. With Maven Failsafe, configure `integration-test`/`verify` and corresponding reporting; with Gradle, wire the integration test task/source set into `check` or your workflow. You may name it `*Test` if intentionally running DB tests under Surefire. Never claim DB constraints are verified if the test runner never executes the test.

### 11.2. Other Boundary Database Cases

| Constraint | Minimal data | Assertion |
| --- | --- | --- |
| `NOT NULL` on `sku` | Row with `sku = NULL`, other fields valid | Insert rejected by exact constraint |
| `CHECK quantity BETWEEN 1 AND 10` | Quantities 0 and 11, each in an independent insert | DB rejects both; 1 and 10 succeed |
| `CHECK trim(sku) nonblank` | `sku = '   '` | DB rejects |
| `UNIQUE/PRIMARY KEY` | One existing row, insert same ID | Rejected as duplicate key |
| `FOREIGN KEY` | Child row referencing non-existent parent ID | DB rejects |
| Status enumeration | `status = 'UNKNOWN'` | DB rejects per constraint |
| Timestamp ordering | `cancelled_at < placed_at` if schema defines a matching CHECK | DB rejects per real rule |

Any DB test accepting valid boundary values needs controlled cleanup/rollback. On PostgreSQL, a failing statement aborts the current transaction; never run a batch of invalid inserts expecting to continue in the same transaction without rolling back or resetting. Keep each case isolated enough to pinpoint the failing constraint.

### 11.3. Never Equate H2 with PostgreSQL

If production runs PostgreSQL, constraint, case-sensitivity, timestamp-precision, locking, or SQL-dialect tests should run on a matching environment such as a managed database test container. In-memory DBs can help for fast checks, yet never guarantee production parity.

## 12. Duplicate Data, Concurrency, and Idempotency Are Boundaries Too

Not every invalid data case is a negative number or `null`. Duplicate identifiers and race conditions produce subtler edge cases:

### 12.1. Same Request ID Submitted Twice

When the system mandates idempotency:

```text
Given: orderId = A, same valid command
When:  submit command A twice
Then:  system handles per policy:
       does not create two orders / does not record side effects twice
```

The minimal dataset can be **two calls with the same ID**, not two arbitrary records with different IDs. However, the sample `OrderPlacementService` in Section 4 **does not implement idempotency yet**, so do not expect such a test to PASS until matching repository/constraint and deduplication logic are designed.

### 12.2. Two Transactions Competing for the Same Stock

```text
Stock remaining = 1
Transaction T1 orders 1
Transaction T2 orders 1
Expectation per policy: do not oversell available stock
```

Merely using a fake `StockQuery` returning true for both cannot prove inventory concurrency safety. You need an integration test with real transaction isolation/locking/reservation logic and deterministic coordination of two competing transactions. The boundary data here is **the final inventory state and concurrent execution schedule**, not merely input quantities.

### 12.3. Distinguishing Invalid Data from Unmet Business Conditions

`quantity = 11` is **invalid input** under `orders` limits. `quantity = 10` when inventory has only 9 is **valid input whose business condition is unmet**. A solid test distinguishes them by error type, call sequence, and side effects.

## 13. Ensuring Invalid Fixtures Do Not Make Tests Flaky

Invalid fixtures must be **isolated, intentional, and reproducible**, rather than generating random data hoping to hit an error branch.

### 13.1. Vary Invalid Inputs Along One Dimension at a Time

Instead of creating a command with `id = null`, `sku = ""`, `quantity = -10` and asserting "some error occurred", each validation test should vary **one field** when proving a specific rule. A combined multi-field invalid test is useful for APIs returning aggregate validation errors, but does not replace rule-specific tests.

### 13.2. Side-Effect-Free Object/Record Factories

```java
package com.example.shop.orders;

import java.util.UUID;

final class InvalidOrderCommands {

    private static final UUID ID = UUID.fromString(
            "11111111-1111-1111-1111-111111111111");

    private InvalidOrderCommands() {}

    static PlaceOrderCommand zeroQuantity() {
        return new PlaceOrderCommand(ID, "SKU-001", 0);
    }

    static PlaceOrderCommand missingSku() {
        return new PlaceOrderCommand(ID, null, 2);
    }

    static PlaceOrderCommand aboveMaxQuantity() {
        return new PlaceOrderCommand(ID, "SKU-001", 11);
    }
}
```

Factory names reflect **the failure they are meant to trigger**. Never embed DB inserts, HTTP calls, or event publication inside factories: side effects belong in `When` or controlled test setup. Keep fixtures in `src/test/java`; do not move them into main sources just so other modules can share them.

### 13.3. UUIDs, Clocks, and Cleanup

- Pure unit tests can use fixed UUIDs for clear assertions.
- Concurrent database tests need unique IDs or proper schema/transaction isolation; reusing a fixed UUID can cause a unique constraint failure **unrelated** to the invalid input under test.
- For time, use `Instant.parse(...)`, `Clock.fixed(...)`, and explicit time zones instead of wall-clock time.
- Cleanup should delete only the exact IDs created by the test; avoid whole-table `DELETE` on shared DBs.
- Event/broker tests can leave side effects outside the test transaction; provide dedicated cleanup or idempotency.
- Never put real customer data, tokens, or sensitive production data inside invalid fixtures.

## 14. Module Boundary Verification Remains a Separate Gate

Input validation, aggregate invariants, and DB constraints **do not** replace Spring Modulith architectural verification.

Place `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void architecturalBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

For structural verification:

- **No seeded orders or inventory needed**: `verify()` inspects static code/module relationships, not runtime command handling.
- `orders` uses the `inventory.StockQuery` API rather than `inventory.internal.StockJpaRepository`.
- Verify that JUnit actually executes `ModuleArchitectureTest` and `ApplicationModules` discovers all target modules.
- An intentional dependency on a `public` type inside `inventory.internal` should FAIL the test under default module policy as shown here.

Conversely, `verify()` PASSING does not prove quantity 0 is rejected, bad events are ignored, or DB constraints work. Always combine **both structural and behavioral/integration tests**.

### 14.1. Negative Architectural Probes Differ Fundamentally from Invalid Input Tests

| Experiment | What is the invalid input? | Which gate should fail? |
| --- | --- | --- |
| Validation negative test | `PlaceOrderCommand(quantity = 0)` | **Test PASSES** when service rejects properly |
| Aggregate invariant test | `new Order(..., quantity = 0)` | **Test PASSES** when constructor rejects |
| DB constraint test | SQL insert row with quantity 0 | **Test PASSES** when database rejects per constraint |
| Event consumer test | `OrderPlaced(quantity = 0)` | **Test PASSES** when consumer handles bad payload per policy |
| Architectural negative probe | `orders` code references `inventory.internal` | **`ModuleArchitectureTest` FAILS**; build/CI must FAIL |

This is an easy place to get confused during reviews: a **successful negative data test** and a **successful negative architectural probe** have opposite pass/fail outcomes by design.

## 15. CI: What to Check When Adding Boundary Data?

A reliable quality gate layers checks as follows:

```mermaid
flowchart TD
    PR["Pull request"] --> COMP["Compile source + tests"]
    COMP --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"FAIL"| RED["CI FAIL"]
    ARCH -->|"PASS"| UNIT["JUnit: boundary/invalid commands"]
    UNIT --> MOD["@ApplicationModuleTest: stock boundaries + events"]
    MOD --> DB["DB constraints / event consumers / integration"]
    DB --> OK["Required checks PASS"]
    UNIT -->|"FAIL"| RED
    MOD -->|"FAIL"| RED
    DB -->|"FAIL"| RED
```

With Maven Wrapper and matching Surefire/JUnit Platform setup:

```bash
# Confirm architectural test is discovered.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run tests configured in the lifecycle.
./mvnw -B verify
```

With Gradle Wrapper, the `test` task needs `useJUnitPlatform()`:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

**Note:** Maven `verify` does not run `*IT` classes unless Failsafe/matching plugins are configured; Gradle `check` does not run custom integration tasks unless wired into dependencies. In multi-project builds, ensure commands target the project containing `ModuleArchitectureTest`, boundary tests, and relevant integration tests.

### 15.1. Inspect Reports, Not Just `BUILD SUCCESS`

On Maven, inspect `target/surefire-reports` and `target/failsafe-reports` if the plugin is configured. On Gradle, inspect `build/test-results/<task>` and `build/reports/tests/<task>`. Confirm:

1. `OrderBoundaryTest` and its parameterized invocations are present and not skipped.
2. `OrderModuleBoundaryTest` actually executed if required.
3. Database/integration tests are properly discovered by Surefire/Failsafe/Gradle tasks.
4. `ModuleArchitectureTest` ran; an intentional negative probe confirmed failure propagation.
5. No `-DskipTests`, `-x test`, `ignoreFailures`, `continue-on-error: true`, or shell commands swallowing exit codes.
6. The job containing required gates is marked required in branch protection/rulesets.

### 15.2. Assessing Test Strength with Counterexamples

When writing tests for `quantity <= 10`, ask: "If a developer changes the condition to `quantity < 10`, which test FAILS?" `quantity = 10` catches it. If changed to `quantity <= 11`, `quantity = 11` catches it. For null/blank validation, if a developer only checks `isEmpty()` instead of `isBlank()`, `"   "` must make the code fail validation and pass the negative test.

This is **mutation-oriented thinking**: choosing data based on plausible coding bugs. You do not need a mutation-testing tool to think this way, though advanced teams may add one later.

## 16. Anti-Patterns to Avoid

| Anti-pattern | Why it is dangerous | Fix |
| --- | --- | --- |
| Testing only `quantity = 2` | Misses boundary bugs at 0/1/10/11 | Use partitions and boundary values |
| Negative test asserts only the exception | Service may have saved/published before throwing | Assert 0 external calls/saves/events as applicable |
| Invalid command packs 5 bad fields into one test | Hard to tell which rule is actually enforced | Vary one field per case; keep multi-error tests separate if needed |
| Aggregate builder uses reflection to set `quantity = 0` | Breaks invariants differently from production paths | Test constructor/factory rejection or isolated legacy SQL cases |
| Out-of-stock test uses `quantity = 11` | Blocked by validation before reaching stock lookup | Pick a valid quantity exceeding the stock threshold |
| Event producer test creates an event then asserts on it | Never tests whether the producer published | Invoke real behavior and observe `PublishedEvents` |
| Event consumer processes invalid payloads normally | Writes corrupt state, may retry endlessly | Enforce validation and retry/quarantine policy |
| DB test PASSES via an unrelated unique key error instead of the CHECK constraint | False positive for constraint verification | Use unique IDs and verify the exact constraint |
| Using H2 to infer PostgreSQL constraint/lock behavior | SQL semantics can differ | Use a matching DB/test container |
| Time tests call `Instant.now()` arbitrarily | Flaky near cutoffs | Inject `Clock`, use fixed timestamps |
| `orders` tests import `inventory.internal` for setup | Crosses module boundaries, couples to internals | Use a `StockQuery` stub or proper module integration setup |
| CI runs tests but the job ignores failures | PR stays green when validation breaks | Preserve FAIL exit codes and required checks |

## 17. Hands-On Exercise: Designing Bug-Catching Boundary Datasets

**Context:** `ShopApplication` with `orders` and `inventory` as in Section 4, per-order quantity limit `1..10`, and sample stock `5`. Use Maven **or** Gradle matching your study repository.

### Part A — Build a Partition Matrix

1. Document the `quantity` contract from 1 to 10.
2. Select `0, 1, 2, 10, 11, Integer.MAX_VALUE` and mark each valid/invalid.
3. Select `null`, `""`, `"   "`, `"SKU-001"` for SKU; explicitly decide whether leading/trailing whitespace is allowed.
4. Separate missing ID, null command, and non-existent identifier (if lookup exists).
5. Write Given–When–Then expectations for each case before writing tests.

### Part B — Write Unit Tests and Assert No Side Effects

1. Use `OrderBoundaryTest` with a fake `StockQuery` counting calls.
2. Verify `quantity = 1` and `10` are accepted when inventory returns true.
3. Verify `0` and `11` are rejected before calling inventory.
4. Verify blank SKU and null ID neither save an order nor publish an event.
5. Verify valid `quantity = 10` when inventory returns false is rejected as a **business failure**, not a validation failure.
6. Temporarily remove `quantity > 10` on a test branch and confirm the `11` test catches the bug; restore the implementation.

### Part C — Verify Module Boundaries and Events

1. Create `OrderBoundaryTestConfig` for `@ApplicationModuleTest`, returning true up to quantity 5.
2. Test inputs `5` and `6`; assert events are published or absent per stock.
3. Create an invalid quantity-0 event payload in a consumer test; assert zero side effects recorded.
4. If the real listener uses `@ApplicationModuleListener`/a broker, add error-handling, retry, dead-letter, and transaction scenarios per policy.
5. Never import any `inventory.internal` repository from `orders`.

### Part D — Verify Database and CI

1. Create a migration with `NOT NULL`, `CHECK quantity 1..10`, and appropriate constraints.
2. Run a DB test with unique IDs: quantity 0 rejected by the exact CHECK; quantity 1 accepted and cleaned up.
3. Run structural `ModuleArchitectureTest`; confirm both modules are detected.
4. On another test branch, intentionally reference a `public` type in `inventory.internal` from production `orders`.
5. Confirm Java compilation may PASS while the architectural test FAILS and the CI required check FAILS; then fix via the public `StockQuery` API.
6. Run the full suite and inspect JUnit/DB/integration reports to confirm nothing was skipped.

### Acceptance Checklist

- [ ] Input domains are divided into clear equivalence partitions.
- [ ] Both `0/1` and `10/11` boundary pairs are tested, including valid boundaries.
- [ ] Missing/blank SKU and missing ID are tested at the right validation layer.
- [ ] Negative command tests assert both error type **and** zero side effects.
- [ ] Out-of-stock tests use valid inputs and verify `StockQuery` was called.
- [ ] Aggregate invariants reject invalid states; invalid fixtures are never reused for happy paths.
- [ ] `@ApplicationModuleTest` verifies inventory thresholds through the published API and observes events.
- [ ] Event consumers enforce policies for invalid/duplicate payloads per real contract.
- [ ] DB integration tests verify real constraints, isolate IDs/transactions, and avoid false positives.
- [ ] Structural `ApplicationModules.verify()` runs independently and catches cross-boundary imports.
- [ ] CI required checks cover structural and behavioral tests without suppressing failures.

## 18. Self-Check Questions

1. Why is testing `quantity = 2` insufficient to catch bugs at both ends of the `1..10` range?
2. Should a negative test with `quantity = 0` PASS or FAIL when the service rejects the data properly?
3. When `quantity = 11`, why should `StockQuery` not be called in this example?
4. Why does an out-of-stock test using `quantity = 11` fail to exercise the out-of-stock branch?
5. What is the difference between `@NotBlank` on a DTO and invariant checks in the `Order` constructor?
6. Why doesn't `new PlaceOrderRequest(null, "", 0)` throw automatically even though the record has Bean Validation annotations?
7. Why must we assert that nothing was saved and no event was published after validation fails?
8. When testing a time cutoff, why is testing **exactly at** the cutoff so important?
9. Is a `DataIntegrityViolationException` in a DB test enough by itself to prove `ck_orders_quantity` triggered?
10. How do Given and Then differ between an event producer test and an invalid-event consumer test?
11. Why must an invalid API command and an `orders → inventory.internal` dependency be verified by two distinct test groups?
12. How does a negative data test differ from a negative architectural quality-gate probe in JUnit PASS/FAIL status?

**Key Takeaway:** Boundary and invalid data must be selected from **each module's rules, thresholds, and rejection points**. Use `@ParameterizedTest` to cover both valid and invalid boundaries; assert zero side effects on negative paths; use `@ApplicationModuleTest`, event tests, and database tests to verify runtime boundaries. Always keep `ApplicationModules.verify()` as an independent structural gate and surface real failures to CI required checks.
