# Structural Testing, Module Testing, and System Testing

A Spring Modulith application can pass every unit test while still violating module boundaries. It can also pass architectural verification yet publish wrong events, or behave properly inside individual modules yet fail when a user executes a business flow spanning multiple modules. **Structural testing, module testing, and system testing** are designed to catch different classes of defects. They complement one another in a modular monolith.

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Across this topic, we build skills in verifying architectural boundaries using `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing, and placing mandatory checks into a **CI quality gate** to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish three verification levels based on **what they verify**, rather than annotation names or test execution speed.
2. Write an architectural verification test using `ApplicationModules.of(...).verify()`.
3. Use `@ApplicationModuleTest` to test a module's contract, including emitted events and event reactions.
4. Design a system test entering through an HTTP endpoint and verifying cross-module side effects.
5. Recognize when to add database, transaction, asynchronous, and event-replay tests.
6. Arrange test levels in CI to catch errors fast while still blocking integration-boundary regressions.

## 2. Three Testing Levels Answer Three Different Questions

Suppose an e-commerce application has `orders` and `inventory` modules. When a customer places an order, `orders` generates an order ID and publishes `OrderPlaced`; `inventory` receives the event to record a stock reservation request.

The three questions to answer are:

- **Structural testing (architecture/structure verification):** Is `inventory` allowed to reference `orders`'s event contract? Does it access classes in `orders.internal`? Are there cyclic dependencies?
- **Module testing (module test):** When invoking the use case in `orders`, is the `OrderPlaced` event valid? When `inventory` receives the event, does it record the reservation request properly, including when delivered repeatedly?
- **System testing (system test):** When a client calls the ordering HTTP API, are Spring components wired properly and is the cross-module outcome across `orders`–`inventory` observed as required?

| Criterion | Structural testing | Module testing | System testing |
|---|---|---|---|
| Focus | Structure and dependency rules | Behavior of one application module | Flow from application entry point across multiple components |
| Subject observed | Packages, types, modules, dependencies | Beans, use cases, events, state within module scope | HTTP/APIs, events, persistence, and integration outcomes |
| Tools in Spring Modulith | `ApplicationModules.verify()` | `@ApplicationModuleTest`, `PublishedEvents`, `Scenario` | `@SpringBootTest`, MockMvc or real HTTP tests; integration assertions |
| Needs a Spring context? | No need to boot an application context | Yes, module-scoped Spring TestContext | Typically full application context or real runtime environment |
| Strengths | Catches invalid dependencies even when features still run | Isolates business ownership and pinpoints defects near their source | Catches wiring, coordination, infrastructure, and user-flow issues |
| Does not guarantee on its own | Correct business/transaction outcomes | Whole flow across all modules works | All architectural dependency rules are respected |

The term "system test" can be used broadly or narrowly depending on the team. In this lesson, system test means **testing a complete flow at the application's usage boundary**, with required components running together. Tests using `MockMvc` verify the full Spring MVC pipeline inside the JVM without testing real networking or deployment containers. End-to-end tests over real HTTP cover a broader scope.

> **Remember:** Passing one level of testing provides evidence only for the conditions it checked. A green architecture test does not confirm data committed. A green module test does not prove external APIs work. A green system test does not automatically mean code avoids internal packages.

## 3. Running Example: Placing an Order and Recording a Stock Reservation

We use a small example so all three test levels can be compared without building an entire e-commerce platform. The Spring Boot application has two application modules under default detection:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderController.java
│   ├── OrderService.java
│   └── events
│       ├── package-info.java
│       └── OrderPlaced.java
└── inventory
    ├── package-info.java
    ├── ReservationStatus.java
    └── internal
        ├── ReservationLog.java
        └── OnOrderPlaced.java
```

Design rules:

1. `orders` owns the order-placement use case and publishes events.
2. `orders.events` is a **named interface** exposing the `OrderPlaced` contract.
3. `inventory` depends only on `orders::events` and does not read `orders`'s internal classes.
4. In this example, `inventory` stores requested reservation quantities by `orderId` in memory to illustrate event handling. **It does not yet manage actual stock counts, transactions, or database concurrency**.
5. The HTTP API in `orders` lets system tests travel from the client side to the consumer's reaction.

Two views to distinguish:

```mermaid
flowchart LR
    subgraph CompileTime["Module dependency in source code"]
        Inventory["inventory"] -->|"references OrderPlaced"| Events["orders::events"]
    end
```

```mermaid
sequenceDiagram
    participant Client
    participant Controller as orders.OrderController
    participant Service as orders.OrderService
    participant Bus as Spring Events
    participant Consumer as inventory.OnOrderPlaced
    participant Log as ReservationLog

    Client->>Controller: POST /orders
    Controller->>Service: place(productId, quantity)
    Service->>Bus: publish OrderPlaced
    Bus->>Consumer: dispatch event
    Consumer->>Log: record(orderId, quantity)
    Service-->>Controller: orderId
    Controller-->>Client: 200 OK + orderId
```

The first diagram shows **type dependencies**: the consumer depends on the producer's event contract. The second shows **runtime messaging**: the event flows from producer to consumer. Do not confuse the arrow directions between the two diagrams.

## 4. Preparing Minimal Application Code

The following examples assume Java 17 or higher, Spring Boot, Spring Modulith, Spring Web, JUnit 5, AssertJ, and Spring Modulith test libraries compatible with your actual Spring Boot version. Each public type is placed in its appropriately named Java file. The in-memory store is solely for illustration; do not use it as a production order/inventory persistence mechanism.

### 4.1. Application Class

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 4.2. Exposing a Named Interface for orders Events

File `com/acme/shop/orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `com/acme/shop/orders/events/OrderPlaced.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

`OrderPlaced` is the contract stating that **order placement occurred under the example's conditions**. Because the example does not yet persist orders, do not interpret it as proof of a committed record. In a real application, event names and emission timing must match business state; if a request was only accepted and could still be rejected, a name like `OrderPlacementRequested` may fit better.

### 4.3. Producer: orders

File `com/acme/shop/orders/OrderService.java`:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(orderId, productId, quantity));
        return orderId;
    }
}
```

A minimal HTTP entry point, file `com/acme/shop/orders/OrderController.java`:

```java
package com.acme.shop.orders;

import java.util.UUID;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/orders")
    public UUID place(
            @RequestParam UUID productId,
            @RequestParam int quantity) {
        return orders.place(productId, quantity);
    }
}
```

The endpoint accepts query/form parameters and returns the order ID as JSON per default Spring Web configuration. We have not added security, detailed HTTP error handling, or a database yet, as those features require additional testing per product design.

### 4.4. Consumer: inventory

File `com/acme/shop/inventory/package-info.java` restricts dependencies:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

Define a read API for outcomes inside `inventory`, file `ReservationStatus.java`:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface ReservationStatus {
    int quantityRecordedFor(UUID orderId);
}
```

A simple store, file `inventory/internal/ReservationLog.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.ReservationStatus;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ReservationLog implements ReservationStatus {

    private final ConcurrentHashMap<UUID, Integer> reservations =
        new ConcurrentHashMap<>();

    void recordOnce(UUID orderId, int quantity) {
        reservations.putIfAbsent(orderId, quantity);
    }

    @Override
    public int quantityRecordedFor(UUID orderId) {
        return reservations.getOrDefault(orderId, 0);
    }
}
```

Synchronous listener, file `inventory/internal/OnOrderPlaced.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    private final ReservationLog reservations;

    OnOrderPlaced(ReservationLog reservations) {
        this.reservations = reservations;
    }

    @EventListener
    void on(OrderPlaced event) {
        reservations.recordOnce(event.orderId(), event.quantity());
    }
}
```

Notable points:

- `inventory` knows only the `OrderPlaced` type belonging to named interface `orders::events`.
- `orders` references no classes from `inventory`, avoiding any reverse dependency between the two modules.
- The `@EventListener` in the example uses Spring's default synchronous dispatch. Therefore, within the same context, the listener's reaction completes before `publishEvent(...)` returns, unless a custom event multicaster is configured.
- `putIfAbsent` illustrates **not overwriting the same `orderId`**. It does not prove real stock reservation, does not deduct stock by `productId`, and does not verify durable idempotency across restarts. Those requirements need separate design and tests.

## 5. Level One: Structural Testing

### 5.1. Questions to Verify

Structural testing examines **source-code dependency relationships** and the architectural rules chosen by the application. It prevents architecture from eroding gradually as new features arrive.

For this example, invariants include:

- `inventory` does not import `orders.internal.*`.
- `inventory` references only exposed contracts such as `orders::events` per `allowedDependencies`.
- No module cycle `orders -> inventory -> orders` exists.
- A type that is `public` in Java visibility yet located in another module's internal package does not automatically become valid API.

### 5.2. Writing an Architecture Test with ApplicationModules

Create a test file under the root package, such as `com.acme.shop.ModuleArchitectureTests`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application; `verify()` enforces the architectural rules supported by Spring Modulith. This is **architectural verification executed via JUnit**, not a test of the order-placement use case, and it does not require calling `SpringApplication.run(...)`.

Example violation: a class inside `inventory` uses `orders.internal.OrderRepository`. If that type is declared `public`, the code compiles, yet Spring Modulith treats the reference as reaching into an **internal** part of `orders`. A unit test for that class can still pass because mocked data looks valid.

**An actual dependency in compiled code is required**, such as a field, constructor parameter, or method call. Adding an unused import alone may not emit enough type metadata for analysis to detect.

### 5.3. An Architecture Test Cannot Predict Everything

`verify()` does not conclude:

- Whether an HTTP endpoint returns status 200 and accurate data;
- Whether an event has the right payload and was processed successfully by consumers;
- Whether database commits, rollbacks, locking, or constraints work properly;
- Whether dynamic dependencies via reflection, string configuration, or SQL are safely designed.

Additionally, results depend on **the detected module model**. If a project customizes module detection or named interfaces, ensure verification uses that exact configuration.

## 6. Level Two: Module Testing with @ApplicationModuleTest

### 6.1. How Do Module Tests Differ from Unit Tests?

Plain Java unit tests typically instantiate objects manually and use fake/mock collaborators. `@ApplicationModuleTest` boots a **Spring TestContext focused on an application module**, testing beans, configuration, and collaborative behavior within that scope.

This test type sits between unit tests and full-system tests: it uses real Spring integration while intentionally scoping the focal module.

Common bootstrap modes:

| Mode | Application module scope in test | Suitable example |
|---|---|---|
| `STANDALONE` (default) | Module under test | Testing producer `orders` independently of consumer `inventory` |
| `DIRECT_DEPENDENCIES` | Module under test plus directly depended modules | When a module needs real beans from another allowed module |
| `ALL_DEPENDENCIES` | Module under test plus transitively depended modules | Module test flows requiring deeper dependency layers |

Bootstrap mode selects module scope to **construct the test context**; it does not guarantee databases, brokers, or all infrastructure beans are ready. Configure test doubles or infrastructure to match your verification goal.

### 6.2. Testing Producer orders: The Right Event Was Emitted

Place the test in package `com.acme.shop.orders`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired OrderService orders;

    @Test
    void publishesExpectedOrderEvent(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.place(productId, 2);

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void rejectsInvalidQuantity() {
        assertThatThrownBy(
            () -> orders.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);
    }
}
```

Here, `PublishedEvents` observes **events emitted** within the test scope. `@ApplicationModuleTest` defaults to focusing on `orders`, so consumers in `inventory` need not be in the context. That fits cleanly when the goal is verifying the producer contract.

The question this test answers: "Does `orders` publish exactly one `OrderPlaced` for valid input and reject invalid input?". The question it **does not** answer: "Did `inventory` record the reservation successfully?".

### 6.3. Testing Consumer inventory: Event Produces Expected State

Consumer tests must verify **actual side effects**. Place the test in package `com.acme.shop.inventory`:

```java
package com.acme.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ReservationStatus reservations;

    @Test
    void recordsEventOnceForTheSameOrder() {
        UUID orderId = UUID.randomUUID();
        OrderPlaced placed =
            new OrderPlaced(orderId, UUID.randomUUID(), 2);

        publisher.publishEvent(placed);
        publisher.publishEvent(placed);

        assertThat(reservations.quantityRecordedFor(orderId))
            .isEqualTo(2);
    }
}
```

With the synchronous `@EventListener` and in-memory `ReservationLog` example, assertions can check state immediately after `publishEvent(...)` finishes. The test demonstrates that **the same `orderId` is not overwritten** in the log.

However, to prove there was only **a single effect** on duplicate delivery, a final value of 2 is not sufficient for every implementation: if a consumer added 2 twice to another record and overwrote it, this assertion might miss it. In a real application, check reservation row counts, before/after stock levels, and proper uniqueness/idempotency constraints.

The consumer test also does not need to invoke `orders`'s use case: it publishes the input event directly. That is a major strength of module testing — **each module can verify the contracts it consumes**, without requiring the full producer to run.

### 6.4. Module Tests Do Not Replace Architecture Tests

Even when both `orders` and `inventory` module tests pass, the codebase might still contain another dependency reaching into an internal package that these tests did not exercise. Conversely, `ApplicationModules.verify()` can pass while a producer emits events with the wrong quantity.

Thus both layers must remain independent test suites:

- **Structural:** "Is this link allowed to exist?"
- **Module:** "Inside the chosen boundary, do business rules and contracts behave properly?"

## 7. Level Three: System Testing Through the HTTP Entry Point

### 7.1. Characteristics of System Tests

System tests begin from an external action, such as `POST /orders`, and observe outcomes when multiple modules run together. For our example, a valid request must:

1. Be routed by Spring MVC to `OrderController`.
2. Call `OrderService.place(...)` to generate an order ID and publish the event.
3. Be dispatched by Spring Events to `inventory`'s listener.
4. Create a reservation entry in `ReservationLog`.
5. Return the order ID to the client.

### 7.2. Example: @SpringBootTest + MockMvc

Place the test in package `com.acme.shop`:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.acme.shop.inventory.ReservationStatus;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CheckoutSystemTests {

    @Autowired MockMvc mvc;
    @Autowired ReservationStatus reservations;

    @Test
    void httpOrderRequestReachesInventoryModule() throws Exception {
        UUID productId = UUID.randomUUID();

        String response = mvc.perform(
                post("/orders")
                    .param("productId", productId.toString())
                    .param("quantity", "2"))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();

        UUID orderId = UUID.fromString(
            response.replace("\"", "").trim()
        );

        assertThat(reservations.quantityRecordedFor(orderId))
            .isEqualTo(2);
    }
}
```

This test uses Spring Boot's **mock servlet environment** to verify Spring MVC routing, beans from both `orders` and `inventory`, and the synchronous listener within one context. It assumes no security filter blocks the endpoint and HTTP converters are default. The response is parsed as a string UUID; in production APIs, assert JSON structure and HTTP contracts explicitly.

**Scope limitation:** this system test proves an **in-JVM** HTTP flow backed by in-memory storage. It does not verify production databases, transactions, or networking. If the application uses asynchronous listeners, asserting immediately can make the test flaky; await state/events using an appropriate mechanism.

### 7.3. When to Use Real HTTP?

`MockMvc` is convenient when testing Spring MVC routing, serialization, validation, and service flow within the context. When you need to test network ports, servlet filters, cookies, proxies, TLS, real client serialization, or deployment containers, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an HTTP client.

Each step up increases observation scope and cost. Do not turn every simple validation case into a system test when unit/module tests already cover it thoroughly.

## 8. Distinguishing Integration Tests from System Tests

In practice, "integration test" refers to a test verifying collaboration between **two or more components**: JPA with a database, producer with consumer, HTTP adapter with service, and so forth. A system test usually spans a broader scope, observing a **functional flow from the application consumer's perspective**.

Examples:

| Scenario | Suitable scope | Reason |
|---|---|---|
| `OrderService.place(...)` rejects quantity 0 | Unit or module test | Local logic |
| `orders` emits proper `OrderPlaced` | Module test | Producer contract |
| `inventory` persists an idempotency key in PostgreSQL | Database integration test of `inventory` | SQL/constraints/transactions are the focus |
| `orders` emits event and `inventory` listener updates data | Module integration or multi-module integration test | Module collaboration contract |
| HTTP `POST /orders` leads to expected inventory state | System test | Behavior across endpoint and modules |
| External client calls deployed service across network, broker, and DB | End-to-end/system test in production-like environment | Must verify infrastructure/deployment wiring |

Directory names like `integration-test` or annotations like `@SpringBootTest` do not by themselves define the test level. Look at **the trigger point, components actually executed, and asserted conditions**.

## 9. Event Testing: When Are PublishedEvents and Scenario Useful?

In inter-module event communication, there are at least three distinct outcomes:

1. **Published:** the producer emitted an event object with the right type and payload.
2. **Delivered/handled:** the listener received it and executed handling logic.
3. **Persisted/committed:** persisted results committed and remain observable after the transaction.

`PublishedEvents` fits the first level. Consumer tests or integration tests check the second. Confirming the third generally requires database and transaction tests.

### 9.1. With Synchronous Listeners

Standard `@EventListener` executes synchronously under Spring's default event multicaster. `InventoryModuleTests` in Section 6 could assert state immediately after publishing because `OnOrderPlaced` updated `ReservationLog` on the same call thread.

However, if the event multicaster is configured asynchronously, or the listener uses a different annotation, processing timing conclusions must be reconsidered. Tests must never rely on a vague assumption that "publishing finished means handling finished."

### 9.2. With Post-Commit or Asynchronous Listeners

With Spring Modulith's `@ApplicationModuleListener`, listeners can execute post-commit in a separate transaction and asynchronously. In that case:

- The producer needs a real transaction so the event has a well-defined commit point.
- The consumer must be included in the test context scope.
- Tests must wait for **an observable outcome**, avoiding `Thread.sleep(...)` with guessed durations.
- When a database is used, assert database state after the consumer completes.

Spring Modulith Test's `Scenario` can express stimulating an action and waiting for a resulting event or state. Below is **illustrative guidance code** (not a standalone test because it assumes domain types and listeners already exist):

```java
// Assumption: OrderAccepted, StockReserved, and required beans already exist.
// Test must be configured to include both producer and consumer.
@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher publisher;

@Test
void waitsForReservationResult() {
    UUID orderId = UUID.randomUUID();

    scenario
        .stimulate(() -> publisher.publishEvent(new OrderAccepted(orderId)))
        .andWaitForEventOfType(StockReserved.class)
        .matching(StockReserved::orderId, orderId)
        .toArriveAndVerify(event ->
            assertThat(event.orderId()).isEqualTo(orderId));
}
```

This snippet illustrates **condition-based waiting** in an asynchronous flow; it does not enable retries or guarantee events always succeed in production. Always verify APIs and configuration against your project's actual Spring Modulith version.

### 9.3. Error Handling, Retries, and Idempotency

When a listener fails midway, the system can reach a state where the producer committed while the consumer did not finish. Spring Modulith provides an **event publication registry** to track and reprocess publications in suitable configurations, though that does not replace the consumer's own business policy.

If events can be redelivered, a consumer needs enough information to identify already-processed records, such as an `eventId` or suitable business key. Tests should verify:

- Redelivering the same event causes no unintended duplicate side effects.
- If a consumer fails before commit, partial data violating consistency rules is not persisted.
- Retry mechanisms bring the system to the desired state without corrupting data.

Which test layer to use depends on the property verified: pure idempotency logic can be unit tested; durable uniqueness needs DB integration tests; full retry flows need broader integration tests.

## 10. Databases and Transactions Should Not Be Tested Only with Mocks

The `ReservationLog` example currently uses `ConcurrentHashMap`. This cleanly demonstrates the event contract, yet fails to prove behaviors a real e-commerce application must uphold:

- Preventing two concurrent transactions from overselling stock.
- Preventing duplicate reservation records for the same idempotency key.
- Rolling back accurately when business logic fails.
- Ensuring committed data survives restarts.
- Verifying migrations, unique constraints, foreign keys, and isolation actually work.

When replacing the in-memory log with a JPA repository, add **database integration tests** with an appropriate schema and engine. Testcontainers is one option for using PostgreSQL/MySQL closer to production than mocks or in-memory substitutes.

A strategy table:

| Rule to prove | Suggested test | Observable assertion |
|---|---|---|
| Reject requests with negative quantity | Module test or repository integration test | Validation and data constraints |
| Same event does not create two reservations | Database integration test | Single unique row per idempotency key |
| Two requests contend for last available item | Concurrency test against real database | Total reserved never exceeds available stock |
| Producer commits, consumer fails | Event/transaction integration test | Publication tracked or failure handled per design |
| HTTP success reflects persisted state | System test with real DB | State can be read back after flow completes |

In particular, `@Transactional` placed on a **test method** may roll back that transaction when the test ends. Listeners running in separate transactions may observe data differently from what the test assumes. If the goal is proving commit/rollback guarantees, design setup and read timing around actual transactions.

## 11. Choose Test Levels by Risk, Not Annotation Preference

When a new requirement arrives, start from **the property that must be protected**. A single ordering feature may require multiple tests, each answering a small, crisp question.

| Property or risk | Preferred level | Why |
|---|---|---|
| No imports from another module's `internal` package | Structural | No beans needed to inspect type dependencies |
| Total price calculation across pricing tiers and quantities | Unit | Fast, many edge cases, independent of Spring |
| Producer emits valid event and validates inputs | Module | Tests use case and Spring event publisher inside the module |
| Consumer maps event to proper action | Module | Keeps scope tight near consumer; easy diagnostics |
| Hibernate mappings, constraints, and transactions | Database integration | Needs database engine; fakes cannot substitute |
| Endpoint/controller coordinating multiple modules | System | Observes from client side; checks routing and wiring |
| Cyclic dependencies or `allowedDependencies` violations | Structural | Working behavior can still mask design defects |

There is no requirement to exercise every line of code at every level. **Allocating tests by risk** keeps the suite strong yet maintainable. For instance, write dozens of unit tests for complex pricing rules, while keeping only a handful of system tests representing critical business flows.

## 12. Scenarios Where "Tests Are Green" Yet Risks Remain

### Scenario A — Module and System Tests Green, Structure Red

A developer adds a call from `orders` to `inventory.internal.StockRepository` to check stock. Beans still wire and HTTP tests still return expected outputs. Yet the dependency reaches into another module's internal package; `ApplicationModules.verify()` must catch it.

**Lesson:** behavioral tests do not verify cross-module dependency permissions.

### Scenario B — Structure and Module Tests Green, System Test Red

`orders` emits the right event in module tests; `inventory` reacts properly when tested directly. Yet `OrderController` binds the `quantity` parameter incorrectly or Spring Security blocks the request.

**Lesson:** test the system's real entry points when product contracts flow over HTTP.

### Scenario C — Structure and In-Memory System Tests Green, DB Test Red

The HTTP flow succeeds with `ConcurrentHashMap`, yet on real PostgreSQL a unique constraint or transaction causes the insert to fail. Or concurrent requests drive stock negative.

**Lesson:** system tests with fake storage do not replace database integration tests.

### Scenario D — PublishedEvents Green, Consumer Has Not Processed

A publisher test verifies an event was published, yet the consumer sits outside the `STANDALONE` context or an async listener has not finished running. The publisher test succeeded in its own goal without providing evidence about the consumer.

**Lesson:** verify **the exact endpoint of the contract** you intend to prove.

## 13. Organizing Tests and Data to Avoid Order Dependencies

A reliable test suite runs independently even when tests share Spring context caching or a single test database.

In our example:

- Each test generates a fresh `UUID` as order ID to avoid data collisions.
- If a test alters bean config or global state, isolate or clean up appropriately.
- When using a database, seed minimal fixtures per test case with a clear rollback/cleanup strategy.
- Never rely on JUnit method execution order; one failing test must not cascade failures to others.
- If listeners are asynchronous, use condition-based waiting with sensible timeouts rather than fixed sleeps.
- Keep structural tests independent of network and database infrastructure so they deliver fast feedback even when infrastructure is unavailable.

A specific note for in-memory `ReservationLog`: a `@Component` bean has singleton scope by default in the context. If multiple tests assert **total record counts**, leftover entries from earlier tests will skew results. Our example queried by each test's fresh `orderId`, yet as tests expand you will still need proper reset or fixture isolation.

## 14. Quality Gate in CI: Multi-Level Checks to Block Regressions

Running all three test levels in CI turns architectural rules and business contracts into repeatable checks.

```mermaid
flowchart TD
    PR["Pull request / code change"]
    PR --> ARCH["Architecture verification<br/>ApplicationModules.verify()"]
    PR --> UNIT["Unit + module tests<br/>@ApplicationModuleTest"]
    UNIT --> INTEG["DB / event integration tests"]
    INTEG --> SYS["System tests<br/>HTTP/API"]
    ARCH --> GATE{"All required checks pass?"}
    SYS --> GATE
    GATE -->|Yes| REVIEW["Eligible for review/merge"]
    GATE -->|No| BLOCK["Report error and block merge"]
```

A practical organization:

1. **Fast checks:** compile, unit tests, and `ApplicationModules.verify()` to catch structural issues early.
2. **Module checks:** `@ApplicationModuleTest` for each module's business and event contracts.
3. **Integration checks:** databases, transactions, consumers, retries, and key communication mechanisms.
4. **System checks:** a focused set of high-value cross-module HTTP/API flows.
5. **Merge gating:** require essential jobs to pass before accepting changes.

If using project wrappers:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

These commands run tests configured in the corresponding phase/task, **without guaranteeing all integration or system tests execute**. Some projects isolate those into `verify`, `integrationTest`, or another task. In that case CI must invoke those exact phases/tasks.

If the CI runner needs Docker to run Testcontainers, provision the corresponding environment. Skipped tests, wrong profiles, or missing databases must never be reported as a fully verified gate.

Example quality gate strategy:

| Stage | Condition | Block merge when |
|---|---|---|
| Compile/unit | Java compiles, unit tests pass | Code error or basic logic defect |
| Architecture | `ApplicationModules.verify()` passes | Internal access, module cycle, invalid dependency |
| Module | Producer/consumer tests pass | Broken event or use case |
| DB/event integration | Transactions and data are right | Broken constraints, concurrency, or retries |
| System | Critical API flows succeed | Broken routing, wiring, or module coordination |

## 15. A Diagnostic Workflow When Tests Fail

### Step 1 — Identify Which Test Level Failed

**Architecture test failed:** inspect source and target modules, referenced types, `@NamedInterface`, and `allowedDependencies`. Do not fix it by turning every internal class into public API.

**Module test failed:** inspect inputs, loaded beans, producer/consumer contracts, and bootstrap mode. `STANDALONE` missing a dependency module's bean does not automatically prove broken architecture; you may need a valid mock or `DIRECT_DEPENDENCIES`.

**System test failed:** inspect HTTP mapping, serialization, security, context wiring, events, infrastructure, and observable state. Add lower-level tests when needed to narrow down the fault.

### Step 2 — Compare Evidence Across Levels

| Outcome | Interpretation |
|---|---|
| Architecture red, module green | Behavior in test scope runs properly, yet a design violation exists |
| Architecture green, module red | Dependency design is valid, yet module logic or context has a bug |
| Module green, system red | Defect likely sits in adapters, module coordination, environment, or untested scenario |
| System green, DB integration red | Tested flow has not proven real DB constraints/transactions |
| All three green | Modeled contracts passed verification; still evaluate untested risks |

### Step 3 — Fix the Root Cause at the Right Level

Do not widen test scope to the entire application merely to mask an improperly designed internal dependency. Do not remove architecture tests just because an endpoint returns 200. Do not fix only the event publisher test if the actual defect lies in the consumer or transaction.

After fixing, re-run the failing level along with related tests; CI continues running the full mandatory gate before merge.

## 16. Three-Round Hands-on Exercises

### Round A — Structural Verification

1. Create `orders`, `inventory`, and the `orders::events` named interface as in Section 4.
2. Add `ModuleArchitectureTests` using `ApplicationModules.of(ShopApplication.class).verify()`.
3. Intentionally add a real reference from `inventory` to a type in `orders.internal`, ensuring the type compiles in Java.
4. Run the architecture test and read the violation report; remove the rule-breaking dependency and re-run.
5. Try adding a dependency omitted from `allowedDependencies`. Explain why a `public` type is not automatically a valid dependency.

### Round B — Module Testing

1. Write `OrdersModuleTests` with `@ApplicationModuleTest` and `PublishedEvents`.
2. Assert `OrderPlaced` carries the right `orderId`, `productId`, and `quantity`. Try quantity 0 and verify the exception.
3. Write `InventoryModuleTests`, publish the event directly, and assert the recorded quantity.
4. Send the same `orderId` repeatedly and observe `recordOnce`. Add an assertion that truly detects duplicate side effects if you migrate to database storage.
5. Explain why a passing producer test does not prove the consumer processed the event.

### Round C — System and Data Testing

1. Write `CheckoutSystemTests` using `@SpringBootTest` and `MockMvc`.
2. Send `POST /orders` with a valid quantity; assert status, parse the returned `orderId`, and verify state via `ReservationStatus`.
3. Try invalid input and verify HTTP behavior per your chosen API contract. The current example has no custom exception handler, so define expected HTTP status before writing assertions.
4. Replace the in-memory log with a database if you want to verify commits, rollbacks, idempotency, and concurrent reservations. Use Testcontainers if a production-like DB engine is required.
5. Add all three test groups to CI; intentionally break one architectural dependency and one HTTP behavior to confirm the gate catches both regression types.

**Completion criteria:** you present evidence for a dependency rule, a producer/consumer contract, and a cross-module HTTP flow; you clearly state which DB/transaction risks remain unproven by the in-memory example.

## 17. Self-Check Questions

**1. Is structural testing a type of test that does not use JUnit?**

No. Structural tests are commonly written with JUnit, yet they check relationships between modules/types rather than use-case outputs. `ApplicationModules.verify()` is an example.

**2. Does `@ApplicationModuleTest` run a complete system by default?**

No. It bootstraps a Spring context with a focal module and selected dependency scope. Modules outside test scope may not be loaded.

**3. Why can `PublishedEvents` pass while `inventory` still hasn't processed anything?**

Because `PublishedEvents` observes published events. Consumers might not be present in the context or might execute asynchronously; consumer/integration tests are needed to prove outcomes.

**4. When is a system test with `MockMvc` useful?**

When verifying Spring MVC mappings, validation, HTTP responses, wiring, and business flows across modules in the same context. It does not exercise real sockets/networking.

**5. When must database integration tests be added?**

When conclusions depend on SQL, transactions, constraints, locking, concurrency, migrations, or data durability that mocks and in-memory storage cannot adequately represent.

**6. If `ApplicationModules.verify()` fails while system tests pass, should you merge?**

Do not ignore the violation if the quality gate requires valid architecture. Working current behavior does not guarantee valid module boundaries, and invalid dependencies increase future change risk.

**7. Why can many system tests not easily replace module tests?**

System tests typically cover representative flows and provide broader failure diagnostics. Module tests check edge cases and contracts of each module in a narrow scope, surfacing faults faster.

## Conclusion

**Structural testing** keeps application modules respecting boundaries and dependency rules; **module testing** proves each module handles its use cases and event contracts properly; **system testing** observes functional flows from the application's entry point across required components. With Spring Modulith, combining `ApplicationModules.verify()`, `@ApplicationModuleTest`, `PublishedEvents`/`Scenario`, and integration tests creates complementary layers of evidence.

When the application uses databases, transactions, or asynchronous listeners, add corresponding checks instead of extrapolating from in-memory tests. Put all mandatory test groups into a **CI quality gate** to prevent invalid dependencies, catch business regressions, and sustain the modular monolith's evolvability over time.
