# Separating Setup, Stimulus, and Verification in JUnit and Spring Modulith

## 1. One Test Case, Three Phases with Clear Responsibilities

In the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, separating phases is not merely about prettier test code: it pinpoints whether **a bug lies in preconditions, the business operation, or postconditions** when verifying modules, events, and integrations. The module also uses `ApplicationModules` to protect module boundaries and CI quality gates; that structural verification is a separate objective and must not be mixed into business assertions.

A concrete scenario: the `order` module receives a request for 2 items. If inventory permits, the service must return a receipt, save the order, and publish `OrderPlaced`.

| Phase | Question | In the `order` Test |
| --- | --- | --- |
| **Setup (Given / Arrange)** | What must be true **before** the action? | Generate unique `orderId`, choose SKU/quantity, define stock API response, prepare fixtures |
| **Stimulus (When / Act)** | What does the user/system **do once**? | Call `orders.place(id, sku, quantity)` or instruct `Scenario.stimulate(...)` to execute |
| **Verification (Then / Assert)** | Which contract must hold **after** the action? | Matching receipt, order saved, stock API called properly, `OrderPlaced` has same ID |
| **Cleanup** *(end of lifecycle)* | Which side effects must be retracted? | Delete data for `orderId`/roll back; await background work when needed |

```mermaid
flowchart LR
    S["SETUP: unique UUID + mock inventory"] --> A["STIMULUS: single place() call"]
    A --> V["VERIFICATION: receipt, store, boundary, event"]
    V --> C["CLEANUP: delete by UUID"]
```

**Practical rule:** Looking at a test method, a reader must immediately spot the **Act** line. If they cannot tell because `@BeforeEach` already invoked business logic, assertions re-trigger events, or another test prepared the data, that is a sign to refactor.

In this lesson, `SPECIAL_NOTE` is empty; the focus is designing the three phases to match `menuLevel2` scope, without expanding into an introductory tour of every Spring annotation.

## 2. Setup: Create Preconditions, Do Not "Pre-Execute Half the Scenario"

**Setup may create fixtures**, including inserting required reference data into a database. However, it should never silently execute **the exact behavior under test** and render subsequent assertions meaningless.

Example of proper setup for the `order` module:

```java
UUID id = UUID.randomUUID();
String sku = "SKU-READY";
int quantity = 2;

given(stock.available(sku, quantity)).willReturn(true);
```

What to avoid:

```java
@BeforeEach
void arrangeEverything() {
    given(stock.available("SKU-READY", 2)).willReturn(true);
    orders.place(UUID.randomUUID(), "SKU-READY", 2); // WRONG ROLE
}
```

Here `orders.place(...)` creates a record and publishes an event **before the test case**. Afterward, an assertion `events.ofType(OrderPlaced.class).hasSize(1)` could observe the event from setup instead of the real stimulus, or leftover setup state could break test independence. This snippet is an **anti-pattern**, not code for CI.

### What Belongs in `@BeforeEach`?

| Use `@BeforeEach` When | Keep **Directly in the Test** When |
| --- | --- |
| Resetting a mutable fake **per invocation** with a clear lifecycle | Preparing this specific case's SKU/quantity/ID |
| Initializing a **pure** Java fixture shared structurally | Stubbing behavior unique to a `success`/`out-of-stock` branch |
| Cleaning up dedicated test resources managed properly | Performing setup that directly shapes concrete assertions |
| Clearing mocks/fakes if the framework does **not** reset automatically | Calling the use case under test — this is the stimulus |

Spring Modulith **1.4** attaches `@TestInstance(PER_CLASS)` to `@ApplicationModuleTest`. Therefore, a mutable field such as `UUID currentOrderId` can persist across methods. Spring TestContext also caches the singleton `ApplicationContext`. **Never assume each `@BeforeEach` gets a fresh context/bean**. Prefer **local `UUID` variables** inside the test; if using a fixture field, reset it cleanly per invocation and consider parallel execution.

With `@MockitoBean` on Spring Framework 6.2+, Spring Test manages mocks according to its reset policy (defaulting to reset after tests); even so, **each test case should still stub the responses it needs**. Do not rely on stubbing from another method.

### Setup Helpers: Names Must Express Intent

```java
private void stockAllows(String sku, int quantity) {
    given(stock.available(sku, quantity)).willReturn(true);
}

private void stockRejects(String sku, int quantity) {
    given(stock.available(sku, quantity)).willReturn(false);
}
```

These are **setup helpers for a test class that already has a `stock` field**, not production APIs. Good helpers read like contracts; a helper named `prepare()` that mocks, calls services, and verifies all at once blurs the three-phase boundary.

## 3. Stimulus: One Business Action, Never Repeated Inside Assertions

The stimulus is the starting point of the **behavior under verification**. With regular JUnit:

```java
// WHEN — exactly one business call:
OrderReceipt receipt = orders.place(id, sku, quantity);
```

Common mistakes:

```java
// WRONG: calls the command twice, potentially publishing 2 events / colliding orderId.
assertThat(orders.place(id, sku, quantity).orderId()).isEqualTo(id);
assertThat(orders.place(id, sku, quantity).quantity()).isEqualTo(quantity);
```

The fix is **capturing the return value from a single call**, then asserting properties on that snapshot and related side effects. This rule matters even more when the use case sends emails, writes to a DB, or emits events: re-running the command just to read a field triggers a second stimulus.

### When to Use `Scenario.stimulate(...)`?

When a command leads to an **eventual outcome** in an event-receiving module, Spring Modulith provides `Scenario`:

```java
scenario.stimulate(() -> orders.place(id, sku, quantity))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(NotificationRecorded.class)
        .matching(event -> event.orderId().equals(id))
        .toArriveAndVerify(event -> assertThat(event.orderId()).isEqualTo(id));
```

This is a **template for a test that has a consumer and a transaction manager**, not standalone runnable if the project only has the `order` module. The stimulus phase is defined in `stimulate(...)`, while **actual scenario execution starts when calling the terminal operation** such as `toArriveAndVerify(...)`. `andWaitAtMost(...)` configures waiting; it is not a second use-case call.

**Distinguish `scenario.publish(event)` and `scenario.stimulate(() -> service.command())`**:

- `publish(...)` makes **event publication** the stimulus; it fits testing the **consumer** while intentionally bypassing producer event-creation logic.
- `stimulate(...)` calls the **real use case** to verify both the command's behavior and downstream outcomes; use this when you need to confirm service validation.

`Scenario` creates a transaction around stimulus execution to test `AFTER_COMMIT` listeners, yet does **not** replace a broker/transport integration test when the system uses real Kafka/RabbitMQ.

## 4. Verification: Separate Evidence from Action

After the stimulus, the question is no longer "was a method called?" but "**do the contracts of the outcomes and side effects hold?**"

```java
// THEN — example inside a test method already holding receipt, store, stock, events.
var stored = store.findById(id);
var published = events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, id);

assertAll("Accepted order contract",
    () -> assertThat(receipt).isEqualTo(
            new OrderReceipt(id, sku, quantity)),
    () -> assertThat(stored).contains(
            new OrderRecord(id, sku, quantity)),
    () -> then(stock).should().available(sku, quantity),
    () -> assertThat(published).hasSize(1)
);
```

Three notable design points:

1. **One correlation ID** across receipt, store, and event. Do not assert "there is *some* event" when the test case must verify **this order's** event.
2. **Observe before asserting**: capture `stored` and `published` snapshots after Act, avoiding domain-state mutations inside `assertAll` lambdas.
3. **Distinct evidence**: check return value, state, boundary call, and event; do not write four variations checking the same receipt field.

`PublishedEvents` proves the event was **published** in the test; it does not prove another module's listener handled it. To verify an async consumer, use `Scenario` and resulting events/state as in Section 7.

### Where Are the Boundaries of `assertAll`?

JUnit Jupiter's `assertAll(...)` continues running sibling assertion lambdas after one fails, then reports a `MultipleFailuresError` containing all errors. **It is not an atomic transaction**, does not roll back earlier lambdas, and does not guarantee observations from another thread happen at the same instant.

If one assertion depends on another object existing, check the precondition explicitly or assert directly on `Optional` to avoid cryptic `NullPointerException`s:

```java
assertThat(store.findById(id))
        .as("Order %s must exist", id)
        .contains(new OrderRecord(id, sku, quantity));
```

For rejection scenarios, verification must include **absence of side effects**:

| Error Branch | Exception | Inventory Boundary | State | Event |
| --- | --- | --- | --- | --- |
| Invalid quantity, early validation block | `INVALID_ORDER` | **Not called** | Not saved | No `OrderPlaced` published |
| Inventory rejects | `OUT_OF_STOCK` | **Must be called** with right SKU/quantity | Not saved | No `OrderPlaced` published |

Never reuse `then(stock).shouldHaveNoInteractions()` across **both branches**: in the out-of-stock branch, querying stock is itself a valid step of the contract.

## 5. Sample Application: `order` Consuming `inventory`'s Public API

The examples below use **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5** with compatible BOMs. This is a **module test using in-memory state**, not a database/broker integration test.

```text
src/main/java/com/example/shop/
  ShopApplication.java
  inventory/StockAvailability.java
  inventory/StockAvailabilityService.java
  order/OrderReceipt.java
  order/OrderRecord.java
  order/OrderPlaced.java
  order/OrderStore.java
  order/OrderService.java
src/test/java/com/example/shop/
  order/OrderContractTests.java
  ModuleArchitectureTests.java
```

### Required Dependencies

In a Maven project already configured with Spring Boot and Spring Modulith dependency management:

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

This is only a **dependencies excerpt**, not a full `pom.xml`. The example uses only JUnit, Mockito, Spring Test, and Spring events, so no datasource is needed at this step.

### Root Application and Inventory Boundary

`src/main/java/com/example/shop/ShopApplication.java`:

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

`src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

`src/main/java/com/example/shop/inventory/StockAvailabilityService.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class StockAvailabilityService implements StockAvailability {
    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

The `order` module imports only the **public** interface `StockAvailability`, never calling `inventory`'s implementation directly. In `STANDALONE` tests, the interface is mocked; in `DIRECT_DEPENDENCIES` tests, Spring loads the real implementation within the selected module scope.

### Three Data Types for One Command

`src/main/java/com/example/shop/order/OrderReceipt.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderReceipt(UUID orderId, String sku, int quantity) {}
```

`src/main/java/com/example/shop/order/OrderRecord.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderRecord(UUID orderId, String sku, int quantity) {}
```

`src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

**Receipt** is the API return value, **Record** is module-persisted state, and **Placed** is the domain event. Identical fields yet distinct observation sources; one correct output does not prove the other two are right.

### In-Memory Store with ID-Based Cleanup

`src/main/java/com/example/shop/order/OrderStore.java`:

```java
package com.example.shop.order;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
public class OrderStore {

    private final ConcurrentMap<UUID, OrderRecord> data =
            new ConcurrentHashMap<>();

    public void save(OrderRecord order) {
        if (data.putIfAbsent(order.orderId(), order) != null) {
            throw new IllegalStateException("DUPLICATE_ORDER");
        }
    }

    public Optional<OrderRecord> findById(UUID id) {
        return Optional.ofNullable(data.get(id));
    }

    public void deleteById(UUID id) {
        data.remove(id);
    }
}
```

`OrderStore` is a singleton bean. Context caching can preserve `data` across multiple methods, so each test case needs **its own ID and cleanup**. Writing to a map creates no SQL transaction and does not prove durable persistence.

### Business Service Implementation

`src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final StockAvailability stock;
    private final OrderStore store;
    private final ApplicationEventPublisher publisher;

    public OrderService(StockAvailability stock,
                        OrderStore store,
                        ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.store = store;
        this.publisher = publisher;
    }

    public OrderReceipt place(UUID id, String sku, int quantity) {
        if (id == null || sku == null || sku.isBlank()
                || quantity < 1 || quantity > 3) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }

        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        store.save(new OrderRecord(id, sku, quantity));
        publisher.publishEvent(new OrderPlaced(id, sku, quantity));
        return new OrderReceipt(id, sku, quantity);
    }
}
```

The service has an explicit business sequence: **validation → inventory boundary → save → event → receipt**. Tests will neither mock `OrderService` nor turn `Store.save(...)` into setup. In particular, the sample code **does not guarantee atomicity** if `publishEvent` throws after `save` completes; achieving that guarantee requires dedicated transaction/event publication design.

## 6. One `@ApplicationModuleTest` Class: Visible GIVEN–WHEN–THEN Sections

File `src/test/java/com/example/shop/order/OrderContractTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
@Tag("module")
@DisplayName("Order — separating setup, stimulus, verification")
class OrderContractTests {

    @Autowired OrderService orders;
    @Autowired OrderStore store;
    @MockitoBean StockAvailability stock;

    @Test
    @Tag("event")
    void acceptsOneOrderAndReportsConsistentOutputs(
            PublishedEvents events) {

        // GIVEN — build data and configure dependency response only.
        UUID id = UUID.randomUUID();
        String sku = "SKU-READY";
        int quantity = 2;
        given(stock.available(sku, quantity)).willReturn(true);

        try {
            // WHEN — single stimulus, real service.
            OrderReceipt receipt = orders.place(id, sku, quantity);

            // THEN — observe postconditions for this exact id only.
            var saved = store.findById(id);
            var emitted = events.ofType(OrderPlaced.class)
                    .matching(OrderPlaced::orderId, id);

            assertAll("Order accepted consistently",
                () -> assertThat(receipt)
                        .isEqualTo(new OrderReceipt(id, sku, quantity)),
                () -> assertThat(saved)
                        .contains(new OrderRecord(id, sku, quantity)),
                () -> then(stock).should().available(sku, quantity),
                () -> assertThat(emitted)
                        .as("Exactly one OrderPlaced for orderId")
                        .singleElement()
                        .satisfies(event -> assertAll(
                            "OrderPlaced payload",
                            () -> assertThat(event.sku()).isEqualTo(sku),
                            () -> assertThat(event.quantity())
                                    .isEqualTo(quantity)
                        ))
            );
        } finally {
            // CLEANUP — runs even if assertions fail.
            store.deleteById(id);
        }
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingStock(
            PublishedEvents events) {

        // GIVEN
        UUID id = UUID.randomUUID();
        String sku = "SKU-READY";

        try {
            // WHEN — exception is the stimulus outcome.
            IllegalArgumentException error = assertThrowsExactly(
                    IllegalArgumentException.class,
                    () -> orders.place(id, sku, 0));

            // THEN — rejected before any side effects.
            assertAll("Validation blocks early",
                () -> assertThat(error).hasMessage("INVALID_ORDER"),
                () -> then(stock).shouldHaveNoInteractions(),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(events.ofType(OrderPlaced.class)
                        .matching(OrderPlaced::orderId, id)).isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    void rejectsUnavailableStockWithoutSavingOrPublishing(
            PublishedEvents events) {

        // GIVEN
        UUID id = UUID.randomUUID();
        String sku = "SKU-OUT";
        given(stock.available(sku, 1)).willReturn(false);

        try {
            // WHEN
            IllegalStateException error = assertThrowsExactly(
                    IllegalStateException.class,
                    () -> orders.place(id, sku, 1));

            // THEN — queried stock, yet did not write or publish.
            assertAll("Inventory rejects order",
                () -> assertThat(error).hasMessage("OUT_OF_STOCK"),
                () -> then(stock).should().available(sku, 1),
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

### Three Important Takeaways from This Test Class

**First, setup never hides the stimulus.** The class does not need `@BeforeEach`: each test creates its own ID, stubs responses per branch, and reads cleanly in Given–When–Then flow. Repeating a few setup lines keeps a test case far more **self-contained** than a shared hook packed with dozens of conditionals.

**Second, one action has multiple verifications.** `assertAll` groups outputs, state, mock boundaries, and events for **the same `orderId`**, without **calling `orders.place(...)` again**. If a test needs to publish twice to check idempotency, that is a different contract and must be stated right in the test name.

**Third, negative tests verify the right blocking phase.** For `quantity=0`, `stock` is never touched. For out-of-stock, `stock` must have been queried, yet records and events stay absent. Both share the postcondition "no order created," yet follow **different valid execution paths**.

This test has a **real Spring context only inside the `order` module** and mocks `inventory`'s API. It does not yet prove real `StockAvailabilityService`, database commits, or consumer event handling; pick the corresponding integration test when that level of confidence is needed.

## 7. For Event Flows: Separate Setup, Stimulus, and **Waiting Verification**

When the `notification` module receives `OrderPlaced` **after commit**, you cannot assume the consumer finished right when `orders.place(...)` returns. The verification phase needs a **synchronization point** based on a resulting event or state.

Suppose we extend the sample application with the `notification` module:

`src/main/java/com/example/shop/notification/NotificationRecorded.java`:

```java
package com.example.shop.notification;

import java.util.UUID;

public record NotificationRecorded(UUID orderId) {}
```

`src/main/java/com/example/shop/notification/NotificationJournal.java`:

```java
package com.example.shop.notification;

import java.util.UUID;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public class NotificationJournal {
    private final Set<UUID> handled = ConcurrentHashMap.newKeySet();

    public void record(UUID id) { handled.add(id); }
    public boolean contains(UUID id) { return handled.contains(id); }
    public void remove(UUID id) { handled.remove(id); }
}
```

`src/main/java/com/example/shop/notification/NotificationListener.java`:

```java
package com.example.shop.notification;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class NotificationListener {

    private final NotificationJournal journal;
    private final ApplicationEventPublisher publisher;

    public NotificationListener(NotificationJournal journal,
                                ApplicationEventPublisher publisher) {
        this.journal = journal;
        this.publisher = publisher;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        journal.record(event.orderId());
        publisher.publishEvent(new NotificationRecorded(event.orderId()));
    }
}
```

**Technical scope:** This is a synchronous **after-commit** listener, not email/SMS or a broker. If using `@Async`, enable `@EnableAsync` and manage executors/cleanup accordingly; never treat the resulting internal event as an external provider's delivery acknowledgement.

For `Scenario` to run with an `AFTER_COMMIT` listener, the test context needs a `PlatformTransactionManager`. In a simple example, you can add to your existing POM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

Spring Boot can create an H2 datasource and transaction manager when matching dependencies/auto-configurations are present; the listener above writes only to an in-memory journal, so no SQL schema is required. A project with a different datasource should adapt its infrastructure rather than arbitrarily adding H2.

### Event-Flow Test: One Command, Two Outcome Types

`src/test/java/com/example/shop/order/OrderToNotificationTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.mockito.BDDMockito.given;

import java.time.Duration;
import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import com.example.shop.notification.NotificationJournal;
import com.example.shop.notification.NotificationRecorded;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("integration")
@ApplicationModuleTest(extraIncludes = "notification")
class OrderToNotificationTests {

    @Autowired OrderService orders;
    @Autowired OrderStore store;
    @Autowired NotificationJournal journal;
    @MockitoBean StockAvailability stock;

    @Test
    void acceptsAndHandlesTheSameOrder(Scenario scenario) {
        // SETUP: ID and mock belong exclusively to this test case.
        UUID id = UUID.randomUUID();
        given(stock.available("SKU-READY", 2)).willReturn(true);

        // STIMULUS: defines calling the real use case.
        scenario.stimulate(
                    () -> orders.place(id, "SKU-READY", 2))
                .andCleanup(() -> {
                    store.deleteById(id);
                    journal.remove(id);
                })
                .andWaitAtMost(Duration.ofSeconds(5))
                // VERIFICATION: wait for consumer outcome.
                .forEventOfType(NotificationRecorded.class)
                .matching(event -> event.orderId().equals(id))
                .toArriveAndVerify((event, receipt) -> assertAll(
                    "Notification completed for matching order",
                    () -> assertThat(receipt.orderId())
                            .isEqualTo(id),
                    () -> assertThat(event.orderId())
                            .isEqualTo(id),
                    () -> assertThat(journal.contains(id))
                            .isTrue()
                ));
    }
}
```

The snippet above is complete **once** the consumer module and transaction manager have been added as guided. `Scenario.stimulate(...)` **does not execute the use case twice**; the command runs during scenario execution when the terminal operation `toArriveAndVerify(...)` is invoked. In Spring Modulith 1.4, `Scenario` runs the stimulus inside a transaction callback to trigger `AFTER_COMMIT` listeners, and may commit side effects even if an outer test uses `@Transactional` rollback. That is why cleanup is registered before verification and must remove **any data actually produced**.

We set `extraIncludes = "notification"` because `notification` is an **event-consuming** module for `order`, not an outgoing dependency called directly by `order`. `ALL_DEPENDENCIES` from `order` **does not automatically load modules with reverse dependencies** on `order`.

**Cleanup limitation:** `andCleanup(...)` runs when the scenario finishes or fails, yet if an `@Async` listener keeps writing state after a timeout, prior cleanup does not block late side effects. With real databases/brokers, use idempotency, correlation IDs, waiting/task isolation, and infrastructure-appropriate cleanup instead of merely removing a map entry.

### When You Only Want to Test the Consumer

If the contract to verify is "notification reacts properly upon receiving `OrderPlaced`," you can use `scenario.publish(new OrderPlaced(...))` as the stimulus. That **skips `OrderService.place(...)`**, so you must never describe the test as having verified producer validation or inventory checks.

## 8. Database Tests: Fixture Setup Differs from Stimulus Transactions

When replacing `OrderStore` with a real JPA/JDBC repository, separating phases becomes even more important because **transactions change both observation scope and cleanup**.

| Phase | Synchronous Test with `@Transactional` | Event Flow Using `Scenario` |
| --- | --- | --- |
| **Setup** | Insert isolated fixtures in the test-managed transaction or `@BeforeEach` | Prepare metadata/fixtures upfront; ensure required commits |
| **Stimulus** | Call service in current transaction; test transaction rolls back by default | `Scenario.stimulate/publish` uses a separate transaction callback to fire `AFTER_COMMIT` |
| **Verification** | `flush`/`clear` + query real repository, knowing it is still inside the open transaction | Wait for resulting event/state, then verify **committed** data appropriately |
| **Cleanup** | Rolls back with test unless another transaction committed | Clean up committed records/event registry/outbox by ID; do not expect outer rollback |

A properly phased JPA skeleton:

```java
@ApplicationModuleTest
class OrderJpaVerificationTests {

    @Autowired OrderJpaRepository repository;
    @Autowired OrderService orders;
    @Autowired EntityManager entityManager;

    @Test
    @Transactional
    void persistsAnOrderWithExpectedFields() {
        // SETUP: unique ID and mandatory reference entities.
        UUID id = UUID.randomUUID();
        // ... fixtures via real repository ...

        // STIMULUS: invoke use case exactly once.
        OrderReceipt receipt = orders.place(id, "SKU-READY", 2);

        // VERIFICATION: flush SQL and clear persistence context cache.
        entityManager.flush();
        entityManager.clear();
        assertThat(receipt.orderId()).isEqualTo(id);
        assertThat(repository.findById(id)).isPresent();
        // By default, test-managed transaction rolls back.
    }
}
```

**This is an extended skeleton and does not compile standalone against Section 5's in-memory app**: you must replace `OrderStore`/service to use JPA and define `OrderJpaRepository`, entities, datasource, transaction manager, and imports. This snippet teaches setup–stimulus–verification ordering; it does **not** prove durable commit because the test transaction has not committed.

**Do not wrap `assertTimeoutPreemptively(...)` around database stimuli** in a test-managed transaction: JUnit executes that block on a separate thread, which can detach operations from the Spring Test transaction bound to the original thread so data is not rolled back as expected. Prefer `@Timeout(threadMode = SAME_THREAD)` and separate JDBC timeouts.

## 9. Refactoring a Hard-to-Read Test and Keeping the Quality Gate at the Right Level

A "phase-mixed" test case often looks like this:

```java
// ANTI-PATTERN — do not use for real tests.
@Test
void confusingOrderTest(PublishedEvents events) {
    given(stock.available("SKU-READY", 2)).willReturn(true);
    assertThat(orders.place(UUID.randomUUID(), "SKU-READY", 2))
            .isNotNull();
    given(stock.available("SKU-OUT", 1)).willReturn(false);
    assertThat(events.ofType(OrderPlaced.class)).isNotEmpty();
    // No ID to correlate; unclear what data needs cleanup.
}
```

It looks compact, yet jams two data branches into one method, embeds Act inside an assertion, and checks "any event exists." Refactor into **two tests** as in Section 6, each creating its own ID, stubbing its branch, running one Act, asserting Then with correlation IDs, and cleaning up in `finally`.

| Symptom | Diagnostic Question | How to Fix |
| --- | --- | --- |
| Cannot point out WHEN | Did the test call the service inside `@BeforeEach` or inside `assertThat(...)`? | Move stimulus into one clear line/block |
| `PublishedEvents` has an event, unclear whose | Did it filter by this test case's `orderId`? | Filter by type + correlation ID + payload/quantity |
| A test fails only after another test ran | Context cache, singleton, shared fixture/ID? | Create own state and clean up by ID |
| Validation test calls inventory | Setup/stubbing cannot mask a production validation bug | Assert `shouldHaveNoInteractions` in verification |
| Out-of-stock never calls inventory | Was the right rejection path verified? | Assert invocation with exact SKU/quantity, then assert zero side effects |
| Event consumer test times out | Consumer module not loaded or transaction uncommitted? | Use `extraIncludes` and matching `Scenario`/transaction |
| `@Transactional` test fails despite committed data | Querying from a different transaction? | Identify transaction boundaries and committed rows |
| Repository mocked yet DB test marked green | Not testing real persistence | Use real repository + DB in a dedicated integration test |
| `@DirtiesContext` added due to data leaks | Does closing the context wipe databases or brokers? | Roll back/clean up the actual resources |

### Architectural Verification Is **Not Verification of Each Order**

An `orders.place(...)` test case can pass completely while source code still illegally depends on `inventory.internal`. Check structure with a **separate JUnit test**:

`src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces Spring Modulith structural rules (module cycles, internal access, declared `allowedDependencies` limits). In Spring Modulith 1.4, `@ApplicationModuleTest` also sets `verifyAutomatically = true` by default, yet an **independent** gate guarantees CI still checks architecture even when module test groups are filtered by tags or run selectively.

**Do not stuff `ApplicationModules.verify()` inside every `assertAll` postcondition for orders**: that is a contract of the *entire module graph*, not of a single stimulus. CI should run the architecture gate, module behavior tests, and event/DB integration tests with real infrastructure separately, each failing with distinct diagnostics.

## 10. Exercises, Checklist, and References

### Hands-On Exercises

1. **Mark the three phases:** In `OrderContractTests`, locate the start and end lines of GIVEN, WHEN, and THEN. Try moving `orders.place(...)` into `@BeforeEach` and explain why the test becomes semantically wrong.
2. **Try a mutation:** Change `OrderService` to `publisher.publishEvent(new OrderPlaced(id, sku, quantity + 1))`. Why must event assertions check payload rather than event type alone?
3. **Split one test into two:** Write an anti-pattern checking success and out-of-stock in one method, then refactor into two test cases with isolated fixtures and cleanup.
4. **Parameterized data:** Try `@ParameterizedTest @ValueSource(ints = {0, -1, 4})` to test validation. Place source arguments **before** extension-provided `PublishedEvents`, and maintain ID/mock isolation per invocation.
5. **Boundary calls:** Modify the service's out-of-stock branch to throw immediately without calling inventory. Which assertion catches it when setup and verification are kept cleanly separated?
6. **Scenario:** Add the `notification` listener from Section 7, remove `extraIncludes`, and verify why the consumer is not bootstrapped. Then include the consumer module properly in scope.
7. **Database:** Replace `OrderStore` with a JPA repository, add reference fixtures in GIVEN, invoke the use case in WHEN, and `flush/clear/query` in THEN; distinguish an uncommitted test transaction from a post-commit query.
8. **CI:** Introduce an illegal import into `inventory.internal`, run `ModuleArchitectureTests`, and compare the architectural error against the behavioral assertions in `OrderContractTests`.

### Review Checklist for a Test Case

| Question | Passing Criterion |
| --- | --- |
| Is there one easy-to-spot business stimulus? | Action is not re-invoked inside each assertion |
| Does setup create preconditions only? | Does not publish events or record business outcomes on behalf of WHEN |
| Are fixtures minimal and explicit for the test case? | Each case chooses its own ID, data, and mock responses |
| Is `@BeforeEach` overloaded? | Shared hooks do not hide case-specific behavior |
| Can test instances/contexts be safely reused? | No state passed through fields or across test methods |
| Is verification tied to a correlation ID? | Return value, state, and event share one ID |
| Do negative paths assert absence of side effects? | Distinguishes early validation blocks from inventory rejections |
| Was the event published or did the consumer finish? | `PublishedEvents` or `Scenario` matches the evidence layer |
| Did the database commit or only flush? | Assertions state transaction scope accurately |
| Does cleanup run when Then fails? | `finally` / `Scenario.andCleanup` / appropriate rollback |
| Does the independent architecture gate run in CI? | `ApplicationModules.verify()` is never skipped by tag filters |

**Key takeaway:** A readable integration test has **Given creating preconditions, When executing exactly one stimulus, and Then verifying the outcomes of that stimulus**, paired with lifecycle-appropriate cleanup. In Spring Modulith, use `@ApplicationModuleTest` to scope modules, `PublishedEvents` to observe outbound events, `Scenario` to await consumer outcomes when transactions or eventual consistency apply, and a dedicated architecture gate to guard boundaries. Separating phases makes tests **independent, trustworthy, and easy to diagnose**, not merely templated code.

### References

- [JUnit Jupiter 5.14.4 — Test Instance Lifecycle](https://docs.junit.org/5.14.4/writing-tests/test-instance-lifecycle.html)
- [JUnit Jupiter 5.14.4 — Parameterized Classes and Tests](https://docs.junit.org/5.14.4/writing-tests/parameterized-classes-and-tests.html)
- [JUnit Jupiter API — Assertions.assertAll](https://docs.junit.org/5.14.4/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 API — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 1.4 API — Scenario.When](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/Scenario.When.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
