# How to Clarify Dependencies Using Facades or Events

When building a Spring Modulith application, the problem is not **forbidding modules from collaborating**, but clarifying **which module needs to know whose contract**, why it needs to know, and whether that happens synchronously or via events. Two common options are:

- **Facade (public API):** module B exposes a stable business interface; module A calls that interface to receive an immediate result. The Java dependency edge **A → B still exists**, yet it is explicit, verifiable, and stays out of B's internal details.
- **Event:** the publishing module announces a business fact that has occurred, and interested modules register reactions. This can eliminate a direct call, yet **the Java type dependency direction depends on where the event type is defined and where it is used**. Events do not automatically make all modules independent.

This lesson belongs to the **Dependency rules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The course's goal is practicing boundary verification with `ApplicationModules` and dependency rules, using `@ApplicationModuleTest`, event testing, database testing, and integration testing, and putting CI quality gates in place to prevent invalid dependencies and regressions. Here, we compare facades and events using a shared order-placement/stock-reservation scenario, build Java examples, and verify the results with Spring Modulith.

## 1. What Does "Clarifying" a Dependency Mean?

Suppose there are two application modules:

- **`orders`** owns the order creation workflow and order state.
- **`inventory`** owns stock quantities, reservations, and warehouse data.

In the application graph, the notation **`orders → inventory`** means Java code in `orders` references types or members defined by `inventory`: fields, constructors, parameters, return types, `extends`/`implements`, method calls, or annotations containing class literals.

```mermaid
flowchart LR
    O["orders<br/>consumer"] -->|"uses Java API"| I["inventory<br/>provider"]
```

This arrow is **the source-code dependency direction**, not necessarily the event-flow direction or runtime bean-invocation direction. If `orders` calls an interface owned by `inventory`, Java needs to know that interface; this is an intentional dependency and **not inherently wrong**.

A relationship becomes hard to manage when:

1. A uses classes in `B.internal` instead of B's public API.
2. A and B reference each other's types back and forth, forming a **dependency cycle**.
3. A looks up bean names, class names, or resources via strings, hiding runtime relationships.
4. Two modules share each other's internal entities, repositories, or schemas, causing cascading refactoring ripple effects.
5. Readers cannot tell whether a call is a **command/query needing an immediate result** or merely an **event notification**.

Facades and events solve **different** problems. Do not pick one simply because the code looks shorter or because `verify()` is currently failing.

## 2. Starting Example: Bidirectional Dependency and Internal Leakage

Suppose the `orders` module directly calls an implementation inside `inventory.internal`:

```java
// orders/OrderWorkflow.java — anti-pattern example
package com.example.shop.orders;

import com.example.shop.inventory.internal.ReservationCoordinator;

public class OrderWorkflow {
    private final ReservationCoordinator reservations;

    public OrderWorkflow(ReservationCoordinator reservations) {
        this.reservations = reservations;
    }

    public void place(OrderDraft order) {
        reservations.reserve(order);
    }
}
```

And code in `inventory` accepts the entire order model:

```java
// inventory/internal/ReservationCoordinator.java — anti-pattern example
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderDraft;

public class ReservationCoordinator {
    public void reserve(OrderDraft order) {
        // Inventory has to understand orders's OrderDraft model.
    }
}
```

Assume `OrderDraft` is a public class defined by `orders`. Two edges appear:

```mermaid
flowchart LR
    O[orders] -->|"uses ReservationCoordinator in internal"| I[inventory]
    I -->|"OrderDraft parameter"| O
```

This is a **cycle `orders ↔ inventory`**, and at the same time `orders` reaches into `inventory`'s internal package. Even though Java still compiles if the classes are public, crossing application module boundaries remains an architectural problem.

**Refactoring goal:** `orders` only knows the reservation contract published by `inventory`. `inventory` does not need to import `orders.OrderDraft` and can change its repository or reservation strategy without changing the external contract.

## 3. Facade: Exposing a Clear Business Gateway

A *facade* is an API surface describing a module's **business capability**, rather than exposing how the module works internally. In this context, it can be a Spring bean interface owned by module B with an implementation inside `B.internal`.

With the default structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlacementService.java
│   └── package-info.java
└── inventory
    ├── StockReservationFacade.java
    ├── ReservationRequest.java
    ├── ReservationOutcome.java
    ├── StockReserved.java
    └── internal
        ├── DefaultStockReservationFacade.java
        └── StockRepository.java
```

`orders` and `inventory` are two application modules under Spring Modulith's default detection. Under closed modules, types in the `inventory` root package form the default API; `inventory.internal` should only be used internally by `inventory`, aside from explicitly exposed packages.

### 3.1. Express Requests/Responses in the Provider Module's Language

The `inventory` module publishes input and output data **containing no domain types owned by `orders`**:

```java
// inventory/ReservationRequest.java
package com.example.shop.inventory;

public record ReservationRequest(
        String sku,
        int quantity,
        String externalReference
) {}
```

```java
// inventory/ReservationOutcome.java
package com.example.shop.inventory;

public record ReservationOutcome(
        boolean accepted,
        String reservationId
) {}
```

`externalReference` is merely a correlation identifier supplied by the caller. It does not force `inventory` to import `orders.OrderDraft`. In a real application, define accepted values, uniqueness, retry policies, and the lifecycle of this identifier.

### 3.2. Publish the Facade in the API Package

```java
// inventory/StockReservationFacade.java
package com.example.shop.inventory;

public interface StockReservationFacade {
    ReservationOutcome reserve(ReservationRequest request);
}
```

This is a **synchronous contract**: the caller wants to know immediately whether the stock reservation request is accepted. The names `reserve`, `ReservationRequest`, and `ReservationOutcome` express the business responsibility far better than giving A access to `StockRepository` or `InventoryEntity`.

### 3.3. Hide the Implementation in `inventory.internal`

```java
// inventory/internal/DefaultStockReservationFacade.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.ReservationOutcome;
import com.example.shop.inventory.ReservationRequest;
import com.example.shop.inventory.StockReservationFacade;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class DefaultStockReservationFacade implements StockReservationFacade {

    @Override
    public ReservationOutcome reserve(ReservationRequest request) {
        if (request.quantity() <= 0 || request.sku().isBlank()) {
            return new ReservationOutcome(false, null);
        }

        // Contract illustration only: production must check inventory,
        // record reservation atomically, and handle retries.
        return new ReservationOutcome(true, UUID.randomUUID().toString());
    }
}
```

`@Service` registers the internal implementation as a bean. `orders` does not need to know `DefaultStockReservationFacade`; Spring can inject that bean via the `StockReservationFacade` interface. The implementation class can be package-private because external callers only use the public API type.

**Note:** the illustrative code is not a production-ready stock reservation algorithm: returning `accepted = true` does not prove quantities were decremented or locked in a database. Repositories, transactions, and concurrency/reservation tests aligned with real business logic are required.

### 3.4. The `orders` Module Uses the Facade

```java
// orders/OrderPlacementService.java
package com.example.shop.orders;

import com.example.shop.inventory.ReservationOutcome;
import com.example.shop.inventory.ReservationRequest;
import com.example.shop.inventory.StockReservationFacade;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {
    private final StockReservationFacade inventory;

    public OrderPlacementService(StockReservationFacade inventory) {
        this.inventory = inventory;
    }

    public boolean canStartOrder(
            String orderId, String sku, int quantity) {
        var request = new ReservationRequest(sku, quantity, orderId);
        ReservationOutcome outcome = inventory.reserve(request);
        return outcome.accepted();
    }
}
```

**After refactoring:**

```mermaid
flowchart LR
    O["orders<br/>OrderPlacementService"] -->|"StockReservationFacade"| API["inventory API"]
    API -->|"implemented by"| IMPL["inventory.internal<br/>DefaultStockReservationFacade"]
```

For the application module graph, both `API` and `IMPL` belong to **the same `inventory` module**; the significant cross-module edge is **`orders → inventory`**. There is no longer an `inventory → orders` edge from the example contract, so the old cycle is broken, **provided all other reverse references have actually been removed**.

A facade **does not erase dependencies**: `orders` still must compile against `inventory`'s `StockReservationFacade`, `ReservationRequest`, and `ReservationOutcome` types. The facade makes the dependency **meaningful, properly published, and verifiable**.

## 4. Constraining Facades with `allowedDependencies` and Named Interfaces

If `orders` should only use `inventory`'s API, declare it in its root package:

```java
// orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

When `orders` references API types in `inventory`, that is a **permitted** edge. Conversely, if `orders` imports `inventory.internal.StockRepository` or a module outside the allowed list, `ApplicationModules.verify()` can detect the boundary violation within the analyzed Java relationships.

`allowedDependencies` is an **allow policy**; the string `"inventory"` itself creates no new edge. Actual edges come from type/bytecode references.

For a module with multiple API groups, you can expose the facade in a dedicated package using a named interface:

```java
// inventory/api/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.api;
```

After **moving all needed public types** (`StockReservationFacade`, `ReservationRequest`, `ReservationOutcome`) into `inventory.api` and updating imports accordingly, `orders` can declare:

```java
// orders/package-info.java — named interface variant
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.orders;
```

The two `package-info.java` snippets above are **alternatives**, not configurations meant to coexist unchanged with the root-package API example. Named interfaces define the **exposed surface**, whereas `allowedDependencies` defines the **surface callers may use**. Neither automatically breaks a cycle if the implementation still imports the caller's model.

## 5. Events: Publishing What Happened Instead of Calling Receivers

Facades usually fit requests like **"do this work and tell me the result immediately"**. Events fit announcements like **"this business fact happened; interested modules react"**.

In Spring, `ApplicationEventPublisher` lets a module publish an event without knowing listener classes in advance:

```java
// inventory/StockReserved.java
package com.example.shop.inventory;

public record StockReserved(
        String reservationId,
        String externalReference,
        String sku,
        int quantity
) {}
```

`StockReserved` is **owned by `inventory`**, because `inventory` is what confirms the reservation. The payload carries the values consumers need; do not put `inventory.internal.InventoryEntity` into the event.

In `inventory`'s implementation, after a request succeeds:

```java
// inventory/internal/DefaultStockReservationFacade.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.ReservationOutcome;
import com.example.shop.inventory.ReservationRequest;
import com.example.shop.inventory.StockReservationFacade;
import com.example.shop.inventory.StockReserved;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultStockReservationFacade implements StockReservationFacade {
    private final ApplicationEventPublisher events;

    DefaultStockReservationFacade(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Override
    public ReservationOutcome reserve(ReservationRequest request) {
        if (request.quantity() <= 0 || request.sku().isBlank()) {
            return new ReservationOutcome(false, null);
        }

        // Illustration: production must record a successful reservation
        // in the proper transaction before publishing the corresponding event.
        String reservationId = UUID.randomUUID().toString();
        events.publishEvent(new StockReserved(
                reservationId,
                request.externalReference(),
                request.sku(),
                request.quantity()
        ));
        return new ReservationOutcome(true, reservationId);
    }
}
```

This is an **event-publishing variant** replacing the implementation in Section 3.3, not a second class created alongside it in the same package. You must still ensure publishing `StockReserved` reflects **an actually confirmed reservation**; an event is not proof of transactionality when the example code has not wired a repository yet.

The `orders` module can listen to notifications published by `inventory`:

```java
// orders/internal/StockReservedListener.java
package com.example.shop.orders.internal;

import com.example.shop.inventory.StockReserved;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class StockReservedListener {

    @EventListener
    void on(StockReserved event) {
        // Use externalReference to update the corresponding order.
        // Real behavior requires a repository and idempotency control.
    }
}
```

Distinguish **the two directions**:

```mermaid
flowchart LR
    O["orders"] -->|"uses StockReservationFacade and StockReserved"| I["inventory"]
    I -.->|"StockReserved event to listener"| O
```

- **Java type edge:** `orders → inventory`, because `orders` uses the interface/record owned by `inventory`.
- **Runtime event flow:** `inventory` publishes; `orders`'s listener receives.

The two arrows **are not opposing Java edges**. Having `orders` process an event defined by `inventory` does not force `inventory` to import any class from `orders`. Hence, provided no other reverse references exist, this example **does not reintroduce a Java cycle**.

## 6. An Event-Only Design Can Flip the Dependency Direction

Suppose the workflow is "an order is submitted" and inventory processes it afterward. `orders` can publish an event **owned by `orders`** without directly calling `inventory`'s API:

```java
// orders/OrderSubmitted.java
package com.example.shop.orders;

public record OrderSubmitted(
        String orderId,
        String sku,
        int quantity
) {}
```

```java
// orders/OrderSubmissionService.java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderSubmissionService {
    private final ApplicationEventPublisher events;

    public OrderSubmissionService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void submit(String orderId, String sku, int quantity) {
        // Production: persist SUBMITTED status within the business transaction.
        events.publishEvent(new OrderSubmitted(orderId, sku, quantity));
    }
}
```

`inventory` processes the event:

```java
// inventory/internal/OrderSubmittedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderSubmittedListener {

    @EventListener
    void on(OrderSubmitted event) {
        // Request stock reservation based on event details.
        // Needs a clear mechanism for outcome feedback and error handling.
    }
}
```

In this option, **`inventory → orders`** because the listener has a parameter of type `orders.OrderSubmitted`. If `orders` **no longer** uses any type owned by `inventory`, there is no `orders → inventory` edge from the code snippets above.

```mermaid
flowchart LR
    I["inventory listener"] -->|"OrderSubmitted parameter"| O["orders event API"]
    O -.->|"emits event for inventory to process"| I
```

**Mandatory condition:** do not simultaneously have `orders` inject `inventory.StockReservationFacade` without rechecking the graph. If `orders → inventory` is kept, adding the `inventory → orders` listener can create a **two-module cycle**. Events do not erase an edge that still exists elsewhere.

**Business trade-off:** when `submit(...)` returns, the reservation has not necessarily succeeded yet. The order may need states like `PENDING_STOCK`, `RESERVED`, or `REJECTED`, along with notification/reconciliation mechanisms. If users must know definitively whether "stock is available or not" before confirming an order, synchronous communication via a facade is usually a better fit for that decision point.

## 7. Events Are Not Asynchronous or Durable by Default

`ApplicationEventPublisher.publishEvent(...)` is Spring's application event publishing API. With standard `@EventListener` methods and the default multicaster, listener invocation can happen **synchronously**, right inside the publishing thread. Therefore:

- **Replacing a direct call with an event does not automatically defer work**, does not automatically improve latency, and does not automatically isolate listener exceptions from the original call.
- `@TransactionalEventListener` can align execution timing with transactions, such as `phase = AFTER_COMMIT`. Without an active matching transaction, such listeners may not fire unless fallback behavior is configured.
- Spring Modulith provides `@ApplicationModuleListener` for cross-module event handling in an asynchronous, transaction-aware style; you still need to understand configuration, consistency, and failure behavior for your specific version/components.
- **Publishing internal events does not imply a message broker**, nor does it automatically guarantee at-least-once delivery or persistent event storage across all configurations.

Example of a listener that must execute **after the publisher's transaction commits**:

```java
// Alternative listener variant replacing @EventListener when AFTER_COMMIT is needed.
package com.example.shop.orders.internal;

import com.example.shop.inventory.StockReserved;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class CommittedStockReservedListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(StockReserved event) {
        // Invoked only when the event is published inside an active transaction
        // and that transaction commits; consider real error/retry handling.
    }
}
```

This is an **alternative listener option**, not a suggestion to register both Section 5's listener and this one simultaneously for the same task (which could duplicate processing). If the facade does not execute inside a transaction, this `@TransactionalEventListener` example may **not receive the event** under default configuration.

In flows backed by a database, proper design must establish:

1. **When is state written and committed?** Do not publish a "stock reserved" announcement while the transaction can still roll back without controlling the consequences.
2. **Are event publications persisted for reprocessing?** Spring Modulith offers an Event Publication Registry when properly integrated/configured, yet you must not assume it is enabled by default or guarantees "exactly once".
3. **Is the listener idempotent?** Retries or replays can deliver duplicate events; use keys or deduplication rules based on `reservationId`.
4. **What if the consumer fails?** Provide logging/monitoring, retries, recovery paths, or failure states so business workflows do not get stuck.
5. **When does the caller need a response?** Never use fire-and-forget for a decision that needs an immediate answer.

## 8. Facades and Events Solve Two Different Axes

| Criterion | Facade / synchronous API | Event / business notification |
| --- | --- | --- |
| Primary intent | Ask B to perform work or answer a question | Announce a fact that already happened |
| Does caller need to know B? | Usually yes: A uses B's facade type | Publisher does not need to know listener classes |
| Type dependency direction | A → B when A uses B's interface/DTOs | Consumer → module owning **the event type** |
| Immediate result | Can return `ReservationOutcome` or throw an error | Usually receives no consumer outcome at publication time |
| Transactions / latency | Requires synchronous call consistency design | Must decide sync/async listeners, after-commit, retries |
| Participants | Suits one specific business capability | Suits multiple consumers interested in the same fact |
| Typical risks | Oversized facades, leaked repositories/entities, two-way cycles | Forgetting event-type dependency direction, duplicate handling, eventual consistency |
| Testing focus | API contract, outcomes, and DB transactions | Publish/consume, payload, execution timing, idempotency |

**Neither option is universally better.** A system often needs both: facades for mandatory checks before completing an action, and events for downstream effects such as sending emails, updating read projections, or post-commit notifications.

## 9. Common Mistakes When "Clarifying" Dependencies

### 9.1. Calling Every Public Service a Facade

A good facade speaks **business language** and exposes only appropriate operations. If `InventoryFacade` exposes `getRepository()`, `getEntityManager()`, `findAllEntities()`, or returns internal entities directly, it merely moves the leak to a different address.

A facade should hide storage details. The `inventory` module must retain the freedom to change JPA entities, queries, and internal transactions without forcing `orders` to change.

### 9.2. Wrapping B's Internal Classes with a "Facade Inside A"

For example, `orders.InventoryHelper` calls `inventory.internal.StockRepository`. The helper class may centralize code in one place, yet **the `orders → inventory.internal` edge still exists**, and `verify()` still has grounds to fail. A consumer-side wrapper **does not make an internal API valid**.

A facade must be **a contract intentionally published by B** or an adapter built on B's published API, not a detour into B's implementation.

### 9.3. Events Carrying the Publisher's Internal Types

```java
// Anti-pattern: event API exposes an internal type of inventory.
public record StockReserved(
        com.example.shop.inventory.internal.InventoryEntity entity
) {}
```

Listeners in other modules are forced to know `InventoryEntity`, creating coupling to internal models, breaking easily during JPA refactors, and risking boundary violations. Events need **stable, business-meaningful payloads** such as `reservationId`, `sku`, and `quantity`, rather than carrying entire aggregates/entities out of convenience.

### 9.4. Turning Events into Disguised Remote Procedure Calls

Publishing `ReserveStockRequested` and waiting for a listener to return a value immediately without a proper request/reply mechanism is effectively trying to rebuild a synchronous command on top of an event bus. When an immediate result is genuinely needed, a **facade** is more direct and easier to manage for transactions, timeouts, and errors.

### 9.5. Combining Events and APIs to Form a Cycle

If `orders` calls `inventory.StockReservationFacade`, while `inventory` listens to `orders.OrderSubmitted`, **`orders → inventory → orders`** can still exist. Calling the architecture "event-driven" does not make the cycle vanish.

### 9.6. Replacing Java Imports with Reflection or Bean Names

`Class.forName("...inventory.internal.StockRepository")` or `context.getBean("inventoryRepository")` may hide a type reference from some static checks while preserving runtime coupling to B's implementation. That is not a boundary solution; it only makes bugs harder to detect.

## 10. Quick Selection Guide by Scenario

| Business scenario | Design direction to consider | Reason |
| --- | --- | --- |
| Checkout must reject immediately if stock cannot be reserved | Facade `inventory.StockReservationFacade` | Needs a synchronous result to decide |
| After reservation, multiple modules need to update read models or send notices | `inventory.StockReserved` | Publisher owns the event; consumers react autonomously |
| Order is submitted, and reservation can happen later in a stateful process | `orders.OrderSubmitted`, inventory-side listener | Decouples workflow with events; accepts intermediate state |
| Two modules import each other's internal entities/repositories | Expose contracts from proper owner, translate DTOs at boundary | Breaks cycle, avoids implementation coupling |
| Only an order correlation ID is needed in inventory | `externalReference` in B's request | Avoids forcing B to use A's domain types |
| Multiple interchangeable implementations of the same capability are needed | Facade interface with implementation managed by B | DI swaps implementations while consumer uses stable contract |
| A listener might process the same event again | Payload with stable ID, idempotent handler | Prevents double data updates on retry |

When deciding, write down both **the intended Java graph direction** and **business consistency conditions**. A diagram without cycles that emits an event before commit and drops reservations is still a flawed design.

## 11. Verifying Architecture with `ApplicationModules.verify()`

After refactoring, create a JUnit test in the application's root package:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Verifiable Spring Modulith rules include:

1. **No dependency cycles** between application modules.
2. **No accessing internals** of other modules unless exposed as an API/named interface.
3. **Adherence to `allowedDependencies`** when modules declare permitted dependencies.

With the facade example, expect `verify()` to stop reporting the `orders ↔ inventory` cycle **provided `inventory` has removed every reverse reference** to `orders` types. Naming an interface `StockReservationFacade` does not make the test pass on its own; **the actual dependency structure** decides.

With the event-only option, `inventory`'s listener accepting `orders.OrderSubmitted` produces **`inventory → orders`**. If `orders` still imports `inventory.StockReservationFacade` in any class, the bidirectional cycle can reappear. Do not conclude "events create no dependencies" and overlook listener edges.

One more point: `verify()` analyzes architectural relationships recognized from Java/bytecode. Bean names, string reflection, SQL, broker topics, or resources can create runtime coupling not fully proven by this test. Therefore, **architecture tests must accompany runtime integration tests**.

## 12. Testing Facades with `@ApplicationModuleTest`

With `orders` depending directly on `inventory` via `StockReservationFacade`, you can test Spring wiring and synchronous behavior:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleTests {

    @Autowired
    OrderPlacementService orders;

    @Test
    void usesInventoryFacadeContract() {
        assertTrue(orders.canStartOrder("ORDER-1", "SKU-001", 2));
        assertFalse(orders.canStartOrder("ORDER-2", "SKU-001", 0));
    }
}
```

This test illustrates against the simple implementation in Section 3.3. In a real application, assertions must verify **stock is actually reserved**, remaining quantities, processing order, and out-of-stock behavior; a mocked `accepted = true` cannot be treated as proof of proper transactions.

`DIRECT_DEPENDENCIES` brings direct dependency modules per the Spring Modulith model into test scope. Use `STANDALONE` when the module is self-contained or external dependencies are explicitly mocked, and `ALL_DEPENDENCIES` when transitive dependencies are needed. **Widening the test context does not solve an architectural dependency cycle**.

In standard unit tests, you can supply a fake implementation of `StockReservationFacade` to test `OrderPlacementService` logic without starting Spring. Unit tests have narrower scope; `@ApplicationModuleTest` verifies bean integration and module-scoped configuration.

## 13. Testing Events: Publishing, Receiving, and Reacting

Event testing must verify two distinct sets of outcomes:

- **Producer test:** when a reservation succeeds, `inventory` publishes the expected `StockReserved` with agreed IDs and fields.
- **Consumer test:** when `orders` receives `StockReserved`, the matching order transitions properly, duplicate deliveries are not reapplied, and missing records or late events are handled.

Spring Modulith provides support for capturing published events in module tests, for example:

```java
// src/test/java/com/example/shop/inventory/InventoryEventsTests.java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class InventoryEventsTests {

    @Autowired
    StockReservationFacade facade;

    @Test
    void publishesStockReservedOnAcceptedReservation(PublishedEvents events) {
        var result = facade.reserve(
                new ReservationRequest("SKU-001", 2, "ORDER-1"));

        assertThat(result.accepted()).isTrue();
        assertThat(events.ofType(StockReserved.class)).hasSize(1);
    }
}
```

This example targets Spring Modulith Test versions that support injecting `PublishedEvents` into module tests. Depending on your actual version and setup, check the event-testing API and adjust tests accordingly. When running with repositories, fixtures must enable `reserve(...)` to succeed; never rely on the lesson's stub implementation to claim all DB paths are tested.

**Asserting that an event was published does not prove listeners processed it successfully.** For consumers, write a module/integration test that bootstraps the appropriate listener, triggers the event, and asserts durable state or side effects. Spring Modulith's `Scenario` testing utilities can help orchestrate and await event effects in asynchronous tests, though expected state must still be clearly asserted.

If using `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`, test **transaction boundaries, timeouts, event ordering, retries, and idempotency**. Under default test transaction rollback, an after-commit listener may not run; design test cases with real commits instead of mistaking that behavior for an event bus bug.

## 14. Testing Databases and Consistency

Facades and events typically accompany data mutations—something `verify()` **cannot prove**. Test cases the `inventory` module should cover include:

| Case | Outcome to verify |
| --- | --- |
| Two concurrent requests reserve the same last remaining stock | Do not oversell/over-reserve beyond actual inventory |
| Retry with the same `externalReference` or `reservationId` | Do not create duplicate reservations outside policy |
| Stock-reservation transaction fails/rolls back | Do not publish misleading success notifications |
| Event was published but consumer fails | Adequate retry/recovery/monitoring path exists |
| Consumer receives the same `StockReserved` again | Do not update order state twice |
| Module changes tables/columns/migrations | Facade API and relevant integration tests still pass |

When `orders` and `inventory` share a database, do not let `orders` write directly to `inventory`'s internal tables merely because both run in the same JVM. Data ownership boundaries must still be enforced through APIs, dedicated repositories, transaction contracts, and migration tests. For applications using external message brokers, add contract tests for schemas, routing, and delivery semantics.

## 15. CI Quality Gates to Keep Dependency Direction Clear

After choosing facades or events and removing cycles, integrate tests into the PR pipeline:

```text
Pull request
    ↓
Compile code + test classes
    ↓
ModularityTests
    └── ApplicationModules.verify()
        ├── No cycles?
        ├── No internal implementation usage?
        └── Correct allowedDependencies / named interfaces?
    ↓
Unit test facade API / state transition logic
    ↓
@ApplicationModuleTest
    ├── Facade wiring + results
    └── Event publication / listeners
    ↓
Integration test database, transactions, event delivery
    ↓
Merge when all required gates PASS
```

Two key principles:

1. CI jobs must **actually run** `ModularityTests`, without `skipTests` or test filters skipping it.
2. When a developer adds a new `inventory → orders` edge, the PR must fail **even if facade and event unit tests stay green**. Conversely, if an event is emitted twice, `verify()` may pass, while integration/idempotency tests must catch it.

Never use "switching calls to events" as a reason to delete architecture tests. Which module defines the payload and which module imports the event type are part of **the architectural contract that must be protected long term**.

## 16. Practical Refactoring Workflow

Suppose `orders` currently depends on `inventory.internal` and `inventory` imports `orders.OrderDraft`:

1. **Draw the current-state graph.** Mark `orders → inventory` and `inventory → orders` edges, the classes/methods causing each edge, and accessed internal packages.
2. **Clarify business requirements.** Does `orders` need an immediate reservation result to accept an order, or only announce an order for `inventory` to process later?
3. **Choose one desired type-dependency direction.** For a facade, `orders → inventory`; for an `orders.OrderSubmitted` event consumed by `inventory`, potentially `inventory → orders` if no reverse edge remains.
4. **Design the minimal public contract.** The facade accepts `inventory`'s `ReservationRequest` and returns `ReservationOutcome`; events carry sufficient identifiers and values without internal entities.
5. **Move implementations into their proper modules.** Keep repositories, entities, and transactions inside `inventory.internal`; replace all direct implementation calls.
6. **Eliminate every misdirected Java reference.** Check fields, constructors, generics, annotations, static calls, listeners, and models; do not just delete one import.
7. **Run `ApplicationModules.verify()`.** If a cycle is still reported, trace the full loop; if internal API access is reported, recheck contract/named-interface placement.
8. **Test according to interaction style.** For facades, test synchronous outcomes and transactions; for events, test publication, consumers, retries, and delayed-processing cases.
9. **Enable CI quality gates** and protect new boundaries with `allowedDependencies` matching the real design.

You do not need to convert the entire system to events or facades in one shot. A safe approach is picking one observable business workflow, defining contracts, swapping connection points, and checking for regressions before refactoring further.

## 17. Applied Exercises

### Exercise 1 — Does a Facade Eliminate the Edge?

`orders.OrderService` switches from injecting `inventory.internal.StockRepository` to `inventory.StockReservationFacade`.

**Question:** Does the `orders → inventory` edge remain? What improved?

**Answer:** **It remains.** `orders` still uses `StockReservationFacade` owned by `inventory`. The improvement is that A no longer uses B's internal repository, the contract carries business meaning, and Spring Modulith can verify it against API/`allowedDependencies` rules.

### Exercise 2 — Which Event Creates a Reverse Java Edge?

`orders` publishes `orders.OrderSubmitted` via `ApplicationEventPublisher`. `inventory` has a listener taking an `orders.OrderSubmitted` parameter.

**Question:** What is the inter-module type dependency direction from the listener?

**Answer:** **`inventory → orders`**. The event flows from the publisher in `orders` to the listener in `inventory`, yet **the parameter type** is owned by `orders` and imported by `inventory`.

### Exercise 3 — Does Pairing an Event with a Facade Create a Cycle?

`orders` calls `inventory.StockReservationFacade`. `inventory` publishes `inventory.StockReserved`, and `orders` listens to `inventory.StockReserved`. No class in `inventory` imports any `orders` type.

**Question:** Is there an `orders ↔ inventory` type dependency cycle from these relationships?

**Answer:** **No.** All stated cross-module Java references run in the **`orders → inventory`** direction. Runtime events traveling from inventory to orders do not create a Java edge `inventory → orders`.

### Exercise 4 — Two Approaches with Different Completion Timing

The checkout page must report "out of stock" immediately before confirming payment. A colleague suggests only publishing `OrderSubmitted` and waiting for inventory to process later.

**Question:** What should be checked before agreeing?

**Answer:** Clarify requirements for **synchronous results, transactions, timeouts, and order states**. If immediate reservation confirmation is mandatory, a synchronous facade is usually more direct and easier to control. Event-only demands pending states and rejection/recovery workflows; never alter business semantics solely to break a cycle.

### Exercise 5 — Does Event Naming Erase Internal Coupling?

`inventory` publishes a record `StockReserved(InventoryEntity entity)`, where `InventoryEntity` belongs to `inventory.internal`; a listener in `orders` consumes that record.

**Question:** Is the boundary sound?

**Answer:** **No.** The public event exposes B's internal type, forcing the receiver to know the persistence model. Use stable business payloads such as `reservationId`, `sku`, and `quantity`, and do not expose entities.

### Exercise 6 — Architecture Passes Yet Behavior Is Wrong?

`ApplicationModules.verify()` passes after refactoring. However, the listener updates the order twice when the same `StockReserved` event is redelivered.

**Question:** Why didn't `verify()` prevent this, and what tests are needed?

**Answer:** `verify()` verifies **structural** boundaries, not runtime idempotency. You need integration tests for duplicate event publish/consume, DB state assertions, and deduplication logic keyed on event/reservation identifiers.

## 18. Summary

**Facades clarify synchronous dependencies:** module B owns public interfaces and DTOs, and A calls along a designed one-way direction; removing access to `B.internal` does not delete the `A → B` edge, but makes that edge **proper, stable, and verifiable**.

**Events clarify coordination around business facts:** the publisher does not need to call every consumer directly, yet a listener using the publisher's event type still creates a Java edge **consumer → event-owning module**. Choose event ownership carefully and check remaining edges to avoid forming new cycles. Events also demand careful design for transactions, delivery, retries, and idempotency.

To protect these decisions in Spring Modulith, combine **`ApplicationModules.verify()`** for boundaries and cycles, **`@ApplicationModuleTest`** for module-scoped bean wiring and behavior, **integration tests** for events/databases, and **CI quality gates** to catch regressions before merging.

## References

- [Spring Modulith — Fundamentals: Application Modules, APIs, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [ArchUnit User Guide — Dependencies and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
