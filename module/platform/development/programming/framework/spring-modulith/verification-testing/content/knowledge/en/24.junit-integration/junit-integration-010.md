# Multi-Layer Assertions in One Test: Verifying Behavior from API to Event

## 1. "Multi-Layer" Means Multiple Pieces of Evidence for **One** Contract

Inside a business module, a single command can produce multiple observable outcomes. For example, `OrderService.place(orderId, sku, quantity)` accepts an order and simultaneously:

1. Returns the matching order ID and accepted details.
2. Saves an order record in state owned by the `order` module.
3. Queries the `inventory` module's stock API with the exact SKU and quantity.
4. Publishes **one** `OrderPlaced` event carrying the same order ID, SKU, and quantity.

A test that only checks "does not throw" or "returns a non-null UUID" misses bugs such as saving the wrong quantity, calling inventory with the wrong SKU, or publishing two events for one order. Conversely, writing a **separate test per assertion** and letting them share data created by a prior test case introduces execution-order dependencies.

**Multi-layer assertions in one test** verify **multiple independent postconditions belonging to the same stimulus and the same observable business transaction**. "Layer" here means *layer of evidence*, not necessarily Java classes, JUnit `@Nested` classes, or Spring's physical tiers.

```mermaid
flowchart LR
    T[Test: single orderId] --> S["Act: OrderService.place(...)"]
    S --> R["L1: API outcome"]
    S --> D["L2: order state"]
    S --> B["L3: InventoryAvailability call"]
    S --> E["L4: OrderPlaced published"]
    R --> C["Single contract: accepts exactly one order"]
    D --> C
    B --> C
    E --> C
```

The lesson **"Multi-Layer Assertions in One Test"** belongs to the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module: building skills to verify architectural boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, and maintaining CI quality gates to block invalid dependencies and regressions. The focus here is **assertion design and failure diagnosis within a single test case**, rather than reviewing all JUnit mechanics or bootstrap modes.

### Expected Outcomes

After this lesson, you will be able to:

- Select assertions that jointly prove **one contract**, avoiding turning one test into a test of everything.
- Distinguish **API/outcome**, **state/persistence**, **boundary interaction**, and **event publication** assertions.
- Use JUnit Jupiter's `assertAll(...)`, AssertJ's `assertSoftly(...)`, and the **hard precondition → soft/grouped postconditions** pattern semantically.
- Write `@ApplicationModuleTest` classes with `@MockitoBean` and `PublishedEvents`, using correlation IDs and independent cleanup.
- Properly verify negative branches: **exceptions, untouched state, no out-of-module calls or only expected calls, and no published events**.
- State limitations accurately: `PublishedEvents` proves **publication**, not that the event-receiving module completed; use `Scenario` when an *eventual outcome* is needed.
- Keep the `ApplicationModules.verify()` architecture gate and real DB tests as **appropriate separate evidence**, without overstuffing assertions into every test.

## 2. Evidence Matrix: What Bugs Does Each Assertion Catch?

For the "valid order and stock available → accept order" use case, define the evidence layers upfront:

| Layer | Observable Contract | Typical Assertion | Bugs Caught |
| --- | --- | --- | --- |
| **L1 — API/outcome** | Command returns the exact result for this order | `assertThat(receipt.orderId()).isEqualTo(id)` | Wrong ID returned, wrong SKU/quantity, inconsistent result |
| **L2 — module state** | Order is actually stored in `order`-owned state | `assertThat(store.findById(id)).contains(expected)` | Forgot to save, saved wrong payload, saved under wrong ID |
| **L3 — boundary** | Call to `inventory` uses right arguments and call count | `then(inventory).should().available(sku, quantity)` | Wrong API/arguments called, skipped inventory check |
| **L4 — event** | Exactly one `OrderPlaced` with matching ID and payload | `events.ofType(...).matching(...), hasSize(1)` | Not published, duplicate events, wrong correlation/payload |
| **L5 — after-commit consumer** *(when needed)* | Event-receiving module actually finishes processing | `Scenario.forEventOfType(...).matching(...).toArriveAndVerify(...)` | Listener not loaded, uncommitted tx, async error, or wrong consumer state |
| **Architecture** *(separate test)* | Module dependencies obey rules | `ApplicationModules.of(...).verify()` | Dependency cycle, illegal internal access, violated dependency rules |

**Not every test needs every layer.** If a test is proving validation fails immediately at the API, the vital assertions are the exception + **no side effects**; there is no reason to spin up a database or real consumer just to inflate assertion counts. When testing a real repository, L2 must read state from the real repository/DB — **never** substitute a mock and claim persistence was verified.

### Guidelines for Keeping Assertions Together vs. Splitting Tests

Keep in **one test** when:

- They share the same **stimulus**/transaction ID, and the assertions describe postconditions of that exact stimulus.
- Each assertion can read the produced result or snapshot **without depending on another assertion running first**.
- On failure, readers see **one inconsistent business contract**.

Split into **separate tests** when:

- A different stimulus is needed (e.g., out-of-stock order instead of in-stock order).
- A different Spring context/`BootstrapMode` or infrastructure is required (mock inventory vs. real inventory, in-memory store vs. Testcontainers).
- You must wait on a consumer event flow with entirely different commit and cleanup boundaries.
- A batch of assertions only checks brittle internal details outside the public contract.

**Design rule:** A test case may contain multiple assertions, yet it should have **one clear business reason to fail**: the postcondition of the exact scenario named by the test.

## 3. JUnit `assertAll`: Collecting Multiple Failures **After** Acting

JUnit Jupiter provides `Assertions.assertAll(String heading, Executable...)`. All `Executable`s run to collect failures; if multiple assertions fail, JUnit reports them under `MultipleFailuresError`. A normal assertion error in the first branch does **not** stop subsequent branches from running. Unrecoverable errors, such as `OutOfMemoryError`, are exceptions that may halt immediately.

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.assertj.core.api.Assertions.assertThat;

record OrderSummary(String sku, int quantity, boolean accepted) {}

OrderSummary actual = new OrderSummary("SKU-A", 3, false);

assertAll("Order placement result contract",
    () -> assertThat(actual.sku()).isEqualTo("SKU-A"),
    () -> assertThat(actual.quantity()).isEqualTo(2),
    () -> assertThat(actual.accepted()).isTrue()
);
```

This is an **illustrative snippet meant for inside a test**, intentionally containing two failing expectations: quantity expects `2` while actual is `3`, and `accepted` expects `true` while actual is `false`. With `assertAll`, learners see **both failures** in a single run instead of only the first error. When placing this code inside a Java method, the `OrderSummary` record must be declared at an appropriate type scope.

### When to Call `assertAll`

The sequence should be:

```text
Arrange → Act exactly once → capture observable outcomes
        → [hard precondition when truly mandatory]
        → assertAll(L1, L2, L3, L4)
        → test-case-specific cleanup
```

Never place side-effecting calls like `orders.place(...)` inside **each** lambda of `assertAll`:

```java
// WRONG: executes the order command twice.
assertAll("Wrong: multiple Acts",
    () -> assertThat(orders.place(id, "SKU-A", 2)).isNotNull(),
    () -> assertThat(orders.place(id, "SKU-A", 2)).isNotNull()
);
```

If the second call publishes a duplicate event or throws a duplicate-ID error, the bug comes from **how the test was written**, not necessarily business logic. **Act once, then inspect from multiple angles.**

### Hard Preconditions and Soft/Grouped Postconditions

Do not use `assertAll` to continue running assertions that dereference an object that might be null. For example:

```java
OrderRecord stored = store.findById(id).orElse(null);

// Risky: stored may be null and throw a contextless NPE.
assertAll("Wrong: unguarded dereference",
    () -> assertThat(stored.sku()).isEqualTo(sku),
    () -> assertThat(stored.quantity()).isEqualTo(quantity)
);
```

There are two proper approaches depending on what you want reported:

```java
// Approach A: hard precondition — if record is missing, stop with a clear reason.
OrderRecord stored = store.findById(id)
        .orElseThrow(() -> new AssertionError(
                "Missing orderId=" + id));

assertAll("Stored record fields",
    () -> assertThat(stored.sku()).isEqualTo(sku),
    () -> assertThat(stored.quantity()).isEqualTo(quantity)
);
```

Or **avoid dereferencing** and compare the `Optional` directly against the full value object:

```java
assertThat(store.findById(id))
        .as("L2: order %s must be saved with expected payload", id)
        .contains(new OrderRecord(id, sku, quantity));
```

Approach B fits especially well inside an outer `assertAll`: if the record is missing, the state branch fails clearly while event/boundary branches still run to surface extra diagnostics.

### Nested `assertAll`: Grouping by Evidence Layer

```java
assertAll("Single order placement outcomes",
    () -> assertAll("L1 — receipt",
        () -> assertThat(receipt.orderId()).isEqualTo(id),
        () -> assertThat(receipt.quantity()).isEqualTo(quantity)),
    () -> assertAll("L4 — event",
        () -> assertThat(event.orderId()).isEqualTo(id),
        () -> assertThat(event.sku()).isEqualTo(sku))
);
```

This snippet uses variables already in scope in the test case. The benefit is **group headings** showing which layer drifted from the contract; avoid nesting too deeply just for decoration. Statements inside a single lambda run sequentially: if one statement throws an exception, **remaining statements in that lambda** are skipped while sibling lambdas at the outer level still execute.

## 4. `assertAll` or AssertJ `assertSoftly`?

If the project already uses AssertJ, you can replace grouped assertions with `SoftAssertions.assertSoftly(...)` to write sequential assertions and report all failures at the end of the block.

```java
import static org.assertj.core.api.SoftAssertions.assertSoftly;

assertSoftly(soft -> {
    soft.assertThat(receipt.orderId())
            .as("L1: orderId")
            .isEqualTo(id);
    soft.assertThat(receipt.sku())
            .as("L1: SKU")
            .isEqualTo(sku);
    soft.assertThat(store.findById(id))
            .as("L2: record")
            .contains(new OrderRecord(id, sku, quantity));
});
```

`assertSoftly` automatically finishes by reporting collected soft assertion errors. If you instantiate `SoftAssertions soft = new SoftAssertions()` manually, you must call `soft.assertAll()` for the test to actually fail; forgetting it can yield a **false green**.

| Criterion | JUnit `assertAll` | AssertJ `assertSoftly` |
| --- | --- | --- |
| Structure | Multiple `Executable` lambdas | One block using `soft.assertThat(...)` |
| Error aggregation | `MultipleFailuresError` and nested errors | Reports soft assertions at the end of the block |
| Mixing AssertJ, Mockito, JUnit | **Convenient**, each lambda can use any assertion API | Only calls via `soft` are collected; `verify(...)`/regular assertions still fail fast |
| Group naming | `assertAll("L1...", ...)` and nested groups | `as("L1: ...")` per assertion |
| Risks | Calling Act multiple times in lambdas; missing null guards | Forgetting `soft.assertAll()` when created manually; calling regular `assertThat(...)` instead of `soft.assertThat(...)` |

**Recommendation in Spring Modulith:** Use `assertAll` when combining **AssertJ outcomes + mock verification + `PublishedEvents`** in one test case. Use `assertSoftly` when checking **multiple fields of a single snapshot/object/state** without mixing assertion frameworks. Avoid wrapping both soft-assertion mechanisms around each other unless doing so adds real clarity.

## 5. Minimal Sample Application: One Command, Four Postconditions

The example uses **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5** with compatible BOMs. `@MockitoBean` is a Spring Framework 6.2 API. The code below requires only a Spring context and an in-memory store; **no JPA or broker is used**, keeping focus on what a module test genuinely proves.

### 5.1. File Layout

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── InventoryAvailability.java
│   └── InventoryService.java
└── order/
    ├── OrderRecord.java
    ├── OrderReceipt.java
    ├── OrderPlaced.java
    ├── OrderStore.java
    └── OrderService.java

src/test/java/com/example/shop/
├── ModuleArchitectureTests.java
└── order/
    ├── OrderContractModuleTests.java
    └── OrderInventoryIntegrationTests.java
```

In this layout, `order` and `inventory` are sibling application modules; `order` depends on the **public interface** in `inventory`'s root package. The test class `com.example.shop.order.OrderContractModuleTests` selects `order` under `@ApplicationModuleTest` rules.

### 5.2. Essential Maven Dependencies

These dependencies should be **integrated into a POM already configured with a compatible Boot parent/BOM and Modulith BOM**, not treated as a complete `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 5.3. Root Spring Boot Application

File `src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 5.4. `inventory` API: The Boundary to Verify

File `src/main/java/com/example/shop/inventory/InventoryAvailability.java`:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean available(String sku, int quantity);
}
```

Real implementation (for a different-scoped integration test):

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryService implements InventoryAvailability {

    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

The `order` module never imports `InventoryService`; it only knows the `InventoryAvailability` interface. `STANDALONE` tests replace that interface with a mock, while `DIRECT_DEPENDENCIES` tests can use the real implementation.

### 5.5. Three Value Objects of `order`

File `src/main/java/com/example/shop/order/OrderRecord.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderRecord(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderReceipt.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderReceipt(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

The three records share the same shape yet serve **different roles**:

| Type | Role |
| --- | --- |
| `OrderReceipt` | Public return value of a use-case command |
| `OrderRecord` | State stored by the `order` module for lookup |
| `OrderPlaced` | Event announcing that an order was accepted |

Matching field shapes **do not mean testing just one object is enough**: a service can easily return a valid receipt while saving a corrupt record or publishing an event with the wrong payload.

### 5.6. In-Memory Store with ID-Based Cleanup

File `src/main/java/com/example/shop/order/OrderStore.java`:

```java
package com.example.shop.order;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
public class OrderStore {

    private final ConcurrentMap<UUID, OrderRecord> records =
            new ConcurrentHashMap<>();

    public void save(OrderRecord record) {
        if (records.putIfAbsent(record.orderId(), record) != null) {
            throw new IllegalStateException("DUPLICATE_ORDER");
        }
    }

    public Optional<OrderRecord> findById(UUID id) {
        return Optional.ofNullable(records.get(id));
    }

    public void deleteById(UUID id) {
        records.remove(id);
    }
}
```

Because `OrderStore` is a Spring singleton, data can **persist across test cases** when Spring TestContext reuses the context. Each test must generate its own `UUID` and clean up its record by that ID. This in-memory store **does not verify database durability, rollbacks, or transactional concurrency**.

### 5.7. Use Case Producing Four Types of Evidence

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryAvailability inventory;
    private final OrderStore store;
    private final ApplicationEventPublisher events;

    public OrderService(InventoryAvailability inventory,
                        OrderStore store,
                        ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.store = store;
        this.events = events;
    }

    public OrderReceipt place(UUID id, String sku, int quantity) {
        if (id == null || sku == null || sku.isBlank()
                || quantity <= 0 || quantity > 3) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }

        if (!inventory.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        store.save(new OrderRecord(id, sku, quantity));
        events.publishEvent(new OrderPlaced(id, sku, quantity));

        return new OrderReceipt(id, sku, quantity);
    }
}
```

Notice the sequence **validate → query inventory → save → publish → return result**. That is the happy path, and it also defines rejection branches where *no side effects* may occur.

**Important limitation:** `OrderStore` uses a map with no transaction manager. If `publishEvent(...)` throws after `save(...)` succeeds, the record remains in the map. This example does **not** claim atomicity between persistence and event publication. In a database-backed system, use transactions/outbox/event publication registries as required; Section 9 explains how to prove those guarantees.

## 6. Core Test: Four Assertion Layers After **One** Order Command

File `src/test/java/com/example/shop/order/OrderContractModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@Tag("order")
@DisplayName("Order — multi-layer contract for a single place command")
@ApplicationModuleTest
class OrderContractModuleTests {

    @Autowired OrderService orders;
    @Autowired OrderStore store;

    @MockitoBean InventoryAvailability inventory;

    @Test
    @Tag("event")
    @DisplayName("In stock: receipt, state, inventory call, and event are consistent")
    void acceptedOrderHasConsistentOutcomesAcrossFourLayers(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        String sku = "SKU-READY";
        int quantity = 2;

        given(inventory.available(sku, quantity)).willReturn(true);

        try {
            // ACT EXACTLY ONCE.
            OrderReceipt receipt = orders.place(id, sku, quantity);

            // One observation source per evidence layer.
            var storedOrder = store.findById(id);
            var matchingEvents = events.ofType(OrderPlaced.class)
                    .matching(OrderPlaced::orderId, id);

            assertAll("Accepted order — four evidence layers",
                () -> assertAll("L1 — API/receipt",
                    () -> assertThat(receipt.orderId())
                            .as("Returned order ID")
                            .isEqualTo(id),
                    () -> assertThat(receipt.sku())
                            .as("Returned SKU")
                            .isEqualTo(sku),
                    () -> assertThat(receipt.quantity())
                            .as("Returned quantity")
                            .isEqualTo(quantity)
                ),
                () -> assertThat(storedOrder)
                        .as("L2 — record must store this exact order")
                        .contains(new OrderRecord(id, sku, quantity)),
                () -> then(inventory).should()
                        .available(sku, quantity),
                () -> assertThat(matchingEvents)
                        .as("L4 — exactly one OrderPlaced for orderId")
                        .singleElement()
                        .satisfies(event -> assertAll(
                            "OrderPlaced payload",
                            () -> assertThat(event.orderId())
                                    .isEqualTo(id),
                            () -> assertThat(event.sku())
                                    .isEqualTo(sku),
                            () -> assertThat(event.quantity())
                                    .isEqualTo(quantity)
                        ))
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    @DisplayName("Invalid quantity: throws exception with zero side effects")
    void invalidQuantityLeavesAllObservableOutputsUntouched(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();

        try {
            IllegalArgumentException error = assertThrowsExactly(
                    IllegalArgumentException.class,
                    () -> orders.place(id, "SKU-READY", 0));

            assertAll("Validation blocks action before boundary",
                () -> assertThat(error)
                        .hasMessage("INVALID_ORDER"),
                () -> assertThat(store.findById(id))
                        .as("No record created when quantity=0")
                        .isEmpty(),
                () -> then(inventory).shouldHaveNoInteractions(),
                () -> assertThat(events.ofType(OrderPlaced.class)
                        .matching(OrderPlaced::orderId, id))
                        .as("No OrderPlaced published")
                        .isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    @DisplayName("Out of stock: queries inventory, saves nothing, publishes no event")
    void unavailableStockRejectsWithoutStateOrEvent(
            PublishedEvents events) {

        UUID id = UUID.randomUUID();
        String sku = "SKU-OUT";

        given(inventory.available(sku, 1)).willReturn(false);

        try {
            IllegalStateException error = assertThrowsExactly(
                    IllegalStateException.class,
                    () -> orders.place(id, sku, 1));

            assertAll("Inventory rejects — postconditions preserved",
                () -> assertThat(error).hasMessage("OUT_OF_STOCK"),
                () -> then(inventory).should().available(sku, 1),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(events.ofType(OrderPlaced.class)
                        .matching(OrderPlaced::orderId, id)).isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }
}
```

### Why Is This a **Multi-Layer** Test Rather Than Four Arbitrary Tests Merged Together?

**One** `OrderReceipt`, **one** record, **one** boundary call, and **one** event are all tied to **the same `UUID id` and the same `(sku, quantity)` pair**. If any single outcome diverges, the contract "accepted order is consistent" is violated.

`orders.place(...)` runs **once before `assertAll`**. Lambdas only read outcomes or verify mocks/events without re-invoking the use case. `finally` cleanup by `id` runs even if an assertion fails.

In the validation-failure branch, **not calling inventory** is part of the contract: the service must validate quantity before calling the external module. In the out-of-stock branch, inventory **must be called**, yet state and events must remain empty. Therefore, never blindly reuse `shouldHaveNoInteractions()` across both branches.

**Note on mocks:** Spring Test resets `@MockitoBean` under default policies between tests, yet each test case must still stub data and verify its own interactions. `@MockitoBean` replaces the out-of-module dependency; it **does not turn `OrderService` or `OrderStore` into mocks**.

## 7. Reading `assertAll` Failures by **Evidence Layer**, Not Random Fixes

Suppose a refactor accidentally alters production code:

```java
// Hypothetical bug in OrderService.place(...):
store.save(new OrderRecord(id, sku, quantity + 1));
events.publishEvent(new OrderPlaced(id, sku, quantity + 2));
return new OrderReceipt(id, sku, quantity);
```

In Section 6's happy-path test:

- **L1**: receipt matches, stays green.
- **L2**: record has quantity `3` instead of `2`, fails.
- **L3**: inventory call still matches, stays green.
- **L4**: event carries quantity `4` instead of `2`, fails.

JUnit `assertAll` aggregates both L2 and L4 failures under one test case. If the test used fail-fast sequential assertions, you would only see L2; only after fixing L2 and re-running would you discover the bad event. That is the **greatest value** of grouped assertions: cutting down fix-and-rerun cycles across **postconditions of the same stimulus**, without altering the fact that the test **fails** whenever any layer fails.

| Failing Branch | Initial Diagnosis | What Not to Jump to Concluding |
| --- | --- | --- |
| L1 wrong; L2/L4 right | Service returned wrong data after performing right side effects | "No order was created" |
| L1 right; L2 wrong | Store/save mapping or write path is broken | "The API rejected the order" |
| L3 wrong | Interaction with `inventory` API broke contract | "Real `InventoryService` is broken" (module test uses a mock) |
| L4 missing event | Failed to publish, or published wrong type/correlation ID | "Consumer definitely did not run" |
| L4 has two events for same ID | Risk of duplicate publish; inspect service/transactions | "Listener processed twice" (source publish ≠ consumer handling) |
| All L1–L4 green | Four-layer contract verified **within module test scope** | "Persistence durably committed, broker/email succeeded" |

### `assertAll` Is **Not** an Atomic Transaction

`assertAll` merely collects assertion failures; it does not roll back side effects if a lambda fails, does not provide "all succeed or none succeed" execution, and does not synchronize snapshots across disparate data stores.

If a lambda mutates state:

```java
// AVOID: assertion 1 alters the condition for assertion 2.
assertAll("Coupling between assertion lambdas",
    () -> store.deleteById(id),
    () -> assertThat(store.findById(id)).isPresent()
);
```

these are no longer two independent observations. Keep lambdas **free of business side effects**. Cleanup belongs in `finally` or an explicit cleanup callback; Mockito verification updates internal mock bookkeeping, yet should never mutate domain data.

### Why Does State Snapshot Timing Matter for Async?

In Section 6's synchronous test, `OrderStore` is updated before `place(...)` returns, so reading `findById(id)` right after Act makes sense. In an event-driven system, a listener may write state **after** the caller returns. Taking an early snapshot and running `assertAll` causes flaky failures even when the listener eventually succeeds.

**Do not patch this with arbitrary `Thread.sleep(...)` calls**. With eventual consistency, wait for the condition via `Scenario` first, and only then run multi-layer assertions on the **completed event and state**.

## 8. Multi-Layer Assertions with Event Consumers: Assert **After the Sync Point**

An application module may publish `OrderPlaced` synchronously while `notification` processes it in `@TransactionalEventListener(AFTER_COMMIT)` or `@Async`. At that point, distinguish:

| Layer | Evidence | Can Check Directly in `order STANDALONE` Test? |
| --- | --- | --- |
| **Source publish** | `PublishedEvents.ofType(OrderPlaced.class)` | **Yes** |
| **Notification listener loaded** | Context includes the consumer module | **Not by default** |
| **Consumer processes and writes state** | Resulting event or updated state | **Must wait and assert after completion** |
| **Real email/broker delivery** | Provider acknowledgement / transport state | **Requires matching infrastructure integration test** |

In an `order` test, `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` expands only along modules that **`order` depends on**. The `notification` consumer depends inversely on `order`, so it typically requires `extraIncludes = "notification"` or an integration test inside the consumer's package.

### A `Scenario` Callback Containing Multiple Assertions

Assume you have **added** the `notification` module with:

```java
package com.example.shop.notification;

import java.util.UUID;

public record NotificationRecorded(UUID orderId, String channel) {}
```

and a `NotificationJournal` bean exposing `boolean contains(UUID orderId)`. The real listener must receive `OrderPlaced`, record in the journal, and publish `NotificationRecorded` **after finishing processing**.

The test template below illustrates only **assertion layers at the event completion point**, and does not run standalone with Section 5's minimal app: it needs the `notification` listener, `NotificationJournal`, `@EnableAsync` if async, a **transaction manager** (e.g., Spring JDBC + test-scoped H2), and ID-based cleanup.

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertAll;

import java.time.Duration;
import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.notification.NotificationJournal;
import com.example.shop.notification.NotificationRecorded;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(extraIncludes = "notification")
class OrderNotificationContractTests {

    @Autowired NotificationJournal journal;
    @MockitoBean InventoryAvailability inventory;

    @Test
    void notificationEventAndStateAgreeForSameOrder(
            Scenario scenario) {
        UUID id = UUID.randomUUID();

        scenario.publish(new OrderPlaced(id, "SKU-READY", 2))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(NotificationRecorded.class)
                .matching(event -> event.orderId().equals(id))
                .toArriveAndVerify(event -> assertAll(
                    "Consumer completed for matching orderId",
                    () -> assertThat(event.orderId()).isEqualTo(id),
                    () -> assertThat(event.channel()).isEqualTo("EMAIL"),
                    () -> assertThat(journal.contains(id)).isTrue()
                ));
    }
}
```

**Add cleanup** for the journal in a real scenario, e.g., `.andCleanup(() -> journal.remove(id))` before `forEventOfType(...)` once the journal provides `remove(UUID)`. If the consumer commits to a DB or broker, cleanup must match that committed infrastructure. A timed-out listener can still finish **after the test fails**, so simple cleanup alone does not guarantee protection against late side effects.

### Why Assert Inside `toArriveAndVerify(...)`?

`Scenario.publish(...)` publishes the event within a Scenario-managed transaction so transactional listeners get a chance to run after commit. `forEventOfType(...).matching(...)` waits for **the exact resulting event**. When the callback fires, its assertions execute at an **observable synchronization point** rather than guessing the listener finished after a fixed sleep.

Still, that sync point is only trustworthy when **the listener emits the resulting event after the postcondition being checked**. If `notification` publishes `NotificationRecorded` before writing the journal, asserting `journal.contains(id)` can race. In that case, fix the event contract or use `Scenario.forStateChange(...)` to wait for **completed state** instead of merely waiting for event arrival.

**Evidence limit:** Asserting `event.channel() == "EMAIL"` only checks **internal metadata** published by the listener; it **does not prove** an email provider sent the message or the recipient received it. Do not name this test case "end-to-end email delivered."

### Is Combining `Scenario` and `PublishedEvents` Always "More Is Better"?

No. When `Scenario` already waits for `NotificationRecorded` and verifies consumer payload/state, adding redundant assertions on the same event adds little value. Only combine with `PublishedEvents` for `OrderPlaced` when source publication is **a distinct critical contract** in the same scenario. Ask yourself: "If this assertion fails, what new information does it give me beyond the assertion next to it?"

## 9. In-Memory State, Real Databases, and Atomicity: Never Draw Conclusions Across Wrong Layers

In Section 5's example, `OrderStore` is a map; L2 proves only that **state inside a Spring bean changed**, not that a transaction committed, SQL constraints held, or another connection can read it.

When moving to Spring Data JPA/JDBC, L2 assertions should use the **real repository**:

```java
// Extended test skeleton: requires real OrderJpaRepository/entity,
// datasource, schema, and transaction manager.
UUID id = UUID.randomUUID();

OrderReceipt receipt = orders.place(id, "SKU-READY", 2);
entityManager.flush();
entityManager.clear();

assertAll("Data postconditions",
    () -> assertThat(receipt.orderId()).isEqualTo(id),
    () -> assertThat(repository.findById(id))
            .hasValueSatisfying(entity ->
                assertThat(entity.getQuantity()).isEqualTo(2))
);
```

This snippet **does not run standalone yet**, since you must define the entity/repository, imports, mappings, and replace `OrderStore` with a DB-backed implementation. Calling `flush()/clear()` strengthens SQL mapping checks and avoids reading cached entities from the persistence context, yet still **does not prove a successful commit** when the test method runs inside an uncommitted transaction.

### An Evidence Table That Uses Honest Names

| What Does the Test Have? | What Is Proven | What Is **Not** Proven Yet |
| --- | --- | --- |
| Mock repository `verify(save(...))` | Service **called** repository with expected arguments | Real repository executes valid SQL/persistence |
| In-memory `OrderStore.findById(id)` | Bean state was updated | DB durability or transaction atomicity |
| JPA `save/flush/clear/findById` in test transaction | Entity mapping/SQL roundtrip within transaction | Reading after commit from another transaction |
| Test using `TestTransaction.flagForCommit()/end()` and querying after commit | Record is visible post-commit in test infra | Broker/event publication is also atomic unless checked |
| Event publication registry/outbox verified with transaction and retries | Durability/retries per tested contract | External provider guarantees downstream delivery |

**Spring Test transaction note:** `@Transactional` on a test normally rolls back the test-managed transaction; `@TransactionalEventListener(AFTER_COMMIT)` listeners may **not run** if the transaction never commits. Never add `Thread.sleep(...)` or more assertions trying to fix a transaction that never commits. Use `Scenario` or explicitly commit within the same test case and clean up committed data.

In addition, **never wrap `assertAll` in `assertTimeoutPreemptively(...)`** when lambdas interact with a test-managed transaction. JUnit runs preemptive blocks on a different thread; Spring TestContext binds transactions to the initial thread, which can push DB operations outside the rolled-back transaction. Prefer `@Timeout(threadMode = SAME_THREAD)` or `assertTimeout(...)` when bounding execution time.

## 10. When an Assertion Belongs to the **Architecture Gate**, Not a Business Test Case

`OrderContractModuleTests` proves one `place(...)` command satisfies four postconditions; it **does not prove** the code avoids importing `inventory.internal` classes or creating module dependency cycles. `@MockitoBean` itself can keep business tests green even while the application has dependency violations in unbootstrapped code paths.

To protect structure, write a separate JUnit test requiring no Spring `ApplicationContext`:

File `src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void modulesRespectDeclaredDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces Spring Modulith structural rules on the model, including dependency cycles, API/internal boundaries, and declared `allowedDependencies`. If the project needs custom rules not expressed by the default model, add ArchUnit or custom verification checks.

**Why not call `verify()` inside every `assertAll`?**

- Architectural rules are a **contract of the module graph**, not a postcondition of **this `orderId`**.
- Re-verifying across hundreds of test cases wastes time and obscures failure reports.
- CI often filters module tests by tags; a separate `@Tag("architecture")` gate is easy to make **mandatory**.
- A business test failing due to a missing bean/context and an architecture test failing due to an illegal dependency represent **two distinct diagnostic signals**.

In Spring Modulith 1.4, `@ApplicationModuleTest` includes `verifyAutomatically` (enabled by default). That helps, yet **does not replace a CI policy with an explicit architecture gate** when test jobs filter by module or feature.

### When Should You Have Two Separate Test Tiers Instead of One Big `assertAll`?

An `order STANDALONE` test with mocked `InventoryAvailability` verifies **how `order` uses the API**; an `order DIRECT_DEPENDENCIES` test with real `InventoryService` verifies **collaboration between two modules**. Since they require different contexts, separate them:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryIntegrationTests {

    @Autowired OrderService orders;
    @Autowired OrderStore store;

    @Test
    void acceptsSkuWithRealInventoryImplementation() {
        UUID id = UUID.randomUUID();

        try {
            OrderReceipt result = orders.place(id, "SKU-READY", 2);
            assertThat(result.orderId()).isEqualTo(id);
            assertThat(store.findById(id)).isPresent();
        } finally {
            store.deleteById(id);
        }
    }
}
```

There is no `@MockitoBean` here; the real `InventoryService` from `inventory` loads via `DIRECT_DEPENDENCIES`. **Do not turn a `STANDALONE` test into a full context just to pile more assertions into a single test case.** When the goal is verifying both `order` behavior and the real `inventory` contract, a dedicated integration test makes the evidence level explicit.

## 11. Anti-Patterns of Multi-Layer Assertions

| Anti-Pattern | Why Is It Wrong or Flaky? | How to Fix |
| --- | --- | --- |
| **Each lambda calls Act again** | Creates multiple orders/events and can trigger duplicate errors | Act once before `assertAll` |
| **Packing unrelated use cases together** | A failure in one scenario is unrelated to the others | Split test cases by **behavior** |
| **Skipping preconditions** | NPE masks the "missing record" failure | Hard guard or assert `Optional` directly |
| **Assertion depends on earlier assertion** | When the first branch fails, later branches read corrupt data or get skipped | Each branch reads an independent snapshot or result |
| **Calling plain `assertThat` inside `assertSoftly`** | Those assertions fail fast instead of being soft-collected | Consistently use `soft.assertThat(...)` |
| **Creating `SoftAssertions` manually and forgetting `assertAll()`** | Test can stay green despite recorded failures | Use static `assertSoftly(...)` or call `soft.assertAll()` |
| **Asserting only the return value** | Misses skipped saves, missing events, or wrong dependency calls | Add meaningful postcondition layers |
| **Over-strict interaction assertions** | `verifyNoMoreInteractions()` everywhere breaks under valid refactors | Verify the **boundary contract**; assert absence only when meaningful |
| **Confusing `PublishedEvents` with consumer success** | Publishing source event does not prove listener handled it | Use `Scenario` + consumer module + state/result |
| **Asserting async state right after Act** | Races with listener, causing flaky tests | Wait for completion before asserting |
| **Mocking repository and calling it DB integration** | Tests only invocation, not SQL/mapping/commit | Use real repository/datasource in a dedicated test |
| **Relying on data from another test** | Couples to test order and context caching | Generate unique IDs, fixtures, and cleanup per test case |
| **Cleanup after assertions outside `finally`** | On test failure, leftover state pollutes later test cases | Use `try/finally` or proper cleanup callbacks |
| **Calling `verify()` inside every assertion group** | Repeats full-graph checks and mixes responsibilities | Dedicated architecture gate |
| **Abusing `@DirtiesContext` to mask state leaks** | Slows suite and does not erase external DB rows | Use properly scoped rollback/cleanup |

### Write Concrete Diagnostic Labels

Both assertions below fail if no event arrives:

```java
// Missing context:
assertThat(events.ofType(OrderPlaced.class)).hasSize(1);

// Includes source context and correlation ID:
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, id))
        .as("L4: exactly one OrderPlaced for orderId=%s", id)
        .hasSize(1);
```

This snippet lives **inside a test case that has `events` and `id`**, not a standalone Java file. The second approach is better because it pinpoints *which event* and *which evidence layer* were checked. When a test fails in CI, investigators do not have to guess which order's event was missing.

### A Subtle Mistake: Many Assertions Checking the Same Source

Example:

```java
assertThat(receipt.quantity()).isEqualTo(2);
assertThat(receipt).extracting(OrderReceipt::quantity)
        .isEqualTo(2);
assertThat(receipt.quantity() > 0).isTrue();
```

These three assertions largely repeat **the same field on the same object**. They are not equivalent to checking the three layers of API/state/event. Prioritize assertions with **independent observation paths** rather than padding assertion counts to make a test look "thorough."

## 12. Design Checklist and CI Strategy

### From Contract to Assertions

Before writing a test, fill out a brief table:

| Question | Example Answer for `order.place(...)` |
| --- | --- |
| What is the **single** stimulus? | Place `id=unique UUID, sku=SKU-READY, quantity=2` |
| What does success mean? | Return receipt, save one record, query inventory properly, publish one matching event |
| Correlation key? | `orderId` unifies every observation |
| How is state created/cleaned? | Write and delete record for that `id` |
| Any async/transactions outside test thread? | This `STANDALONE` test: no; consumer test: yes |
| Which assertions **add new information**? | One for receipt, one for state, one boundary, one event |
| Where are architectural violations caught? | `ModuleArchitectureTests` running `ApplicationModules.verify()` |

### CI Organized by Evidence Layer, Not Assertion Count

```mermaid
flowchart TD
    P[Pull request] --> A["Architecture gate: ApplicationModules.verify()"]
    A --> M["Module contract: L1 + L2 + L3 + L4"]
    M --> I["Integration: consumer / JPA / broker when needed"]
    I --> F["Full application smoke"]
    A -. Invalid dependency .-> X[Block merge]
    M -. Broken postcondition .-> X
    I -. Broken wiring/infra .-> X
```

The `module` tag can select `OrderContractModuleTests`, `architecture` selects `ModuleArchitectureTests`, and `integration` targets tests with real implementations/infrastructure. **Tags are filtering tools** — they do not generate assertions. If a CI task runs only `module & !integration`, the architecture gate may be skipped unless executed in its own stage. Monitor **actual executed test counts**, not just green build status.

### Focused Practice Exercises

1. **Duplicate event:** Temporarily modify `OrderService.place(...)` to publish `OrderPlaced` **twice**. Run the four-layer test and identify which assertion catches it. Why is `isNotEmpty()` alone weak?
2. **Wrong saved quantity:** Change `store.save(new OrderRecord(id, sku, quantity))` to `quantity + 1`; verify L2 fails while L1 and L3 still pass.
3. **Mock called with wrong argument:** Change `inventory.available(sku, quantity)` to `inventory.available(sku, 1)`. Observe that on the `quantity=2` test, the stub may return false and cause **Act to fail before `assertAll`**. Explain why that is still a caught regression, not a failure of grouped assertions.
4. **Grouped vs. fail-fast:** Introduce simultaneous bugs in L2 and L4. Compare output from four sequential assertions against nested `assertAll`. Evaluate useful diagnostic information, not just error count.
5. **AssertJ soft assertions:** Rewrite L1/L2 using `assertSoftly`; intentionally use regular `assertThat` on one field and observe the difference.
6. **Negative branches:** For `quantity=0`, assert `shouldHaveNoInteractions()`, empty record, and empty `PublishedEvents`. For out-of-stock, change the mock assertion to **must be called**; explain the business meaning.
7. **Async consumer:** Add the `notification` module, a transaction manager, and a real listener. Use `Scenario` to wait for `NotificationRecorded`, then assert both event/result and journal state **inside the same callback**.
8. **Real DB:** Replace in-memory `OrderStore` with a JPA repository, testing `flush/clear/findById` and a real commit scenario. Distinguish what is proven inside an open transaction versus after commit.
9. **Architecture:** Make `order` depend on `inventory.internal` and run `ApplicationModules.verify()`. Why can the multi-layer test with mocked inventory still stay green?
10. **Test-case review:** Find assertions that merely repeat the same value on the same object, or lambdas that cause side effects. Refactor so every assertion provides **new evidence**.

### Pre-Merge Checklist

| Criterion | Satisfied When |
| --- | --- |
| Test name states one behavior clearly | Does not bundle unrelated use cases |
| Act runs exactly once | Command is not repeated inside assertion lambdas |
| Unique correlation ID used | Return value, state, and event are all matched by that ID |
| Assertions grouped by postcondition | L1/L2/L3/L4 appear clearly in reports |
| Appropriate preconditions | No unguarded dereference of nullable objects causing cryptic NPEs |
| Assertions cause no side effects | Cleanup and transactions live outside assertions |
| Negative tests check absence on right branch | No inventory call before validation, yet inventory called on out-of-stock |
| Scope of mocks understood | Mock interactions are not mistaken for real-module integration tests |
| Scope of `PublishedEvents` understood | Async consumer completion is never claimed on publication alone |
| Async state synchronized | Waited for event/state before reading postconditions |
| Persistence named honestly | In-memory ≠ JPA flush ≠ commit durability |
| Order-independent tests | Fixtures and cleanup belong to the current test case |
| Independent architecture gate | Mandatory `ApplicationModules.verify()` runs in CI |

**Key takeaway:** Multiple assertions are valuable only when they check **multiple pieces of evidence for the same behavior**, not repeated reads of one field or repeated calls to the same use case. Use `assertAll`/`assertSoftly` for comprehensive failure reports, always Act once, guard mandatory preconditions, correlate by ID, and clean up state sources properly. In Spring Modulith, `PublishedEvents` proves publication, `Scenario` proves async results **after waiting**, real repositories prove persistence within transaction boundaries, and `ApplicationModules.verify()` protects architecture in a dedicated gate.

### References

- [JUnit Jupiter 5.14.4 API — Assertions.assertAll](https://docs.junit.org/5.14.4/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html)
- [JUnit User Guide — Writing Tests and Grouped Assertions](https://docs.junit.org/5.14.4/writing-tests/assertions.html)
- [AssertJ Documentation — Soft Assertions](https://assertj.github.io/doc/#assertj-core-soft-assertions)
- [Spring Modulith 1.4 — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith — Testing Published Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith 1.4 Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith 1.4 Javadoc — PublishedEvents.TypedPublishedEvents](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
