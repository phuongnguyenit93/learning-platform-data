# Using Events to Replace Direct Method Calls

In a Spring Boot application with multiple application modules, a use case might start by calling services of other modules directly:

```text
orders -> inventory.reserve(...)
orders -> notifications.send(...)
orders -> analytics.track(...)
```

This synchronous call pattern can be right when the caller **needs an immediate result**. Yet if `orders` merely wants to announce that an order request was accepted, knowing the concrete implementations of `inventory`, `notifications`, and `analytics` directly couples the orders module to responsibilities that are not its own.

**Spring Modulith** supports modular design and communication via **business events**. A producer announces what happened; consumers subscribe to react through a published event contract. As a result, producers do not need to know specific consumers, while Spring Modulith verifies **dependency direction**, public/internal API boundaries, module tests, and event flows.

However, **using events does not automatically eliminate coupling, make processing asynchronous, or guarantee delivery or "exactly once" semantics**. Transactions, retries, idempotency, state observability, and regression testing still require explicit design.

This lesson belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is replacing direct calls with events when appropriate, verifying boundaries with `ApplicationModules.verify()`, writing `@ApplicationModuleTest` and event, database, and integration tests, and putting checks into a **CI quality gate** to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish when a **synchronous call via public API** is appropriate versus when to consider **publishing a business event**.
2. Convert a direct producer → consumer link into **event contract** communication while preserving crisp module boundaries.
3. Read **type/module dependency direction** accurately compared to **runtime information flow**.
4. Use `@NamedInterface` and `@ApplicationModule(allowedDependencies = ...)` to expose events and restrict consumer dependencies.
5. Write `ApplicationModules.of(...).verify()` to block implementation-package access, out-of-policy dependencies, and module cycles.
6. Use `@ApplicationModuleTest` with `PublishedEvents` to prove the producer emits the right event type and payload.
7. Write consumer module tests proving **handling outcomes** without needing to run the real producer.
8. Explain the differences among `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`, particularly around commits and async execution.
9. Identify risks around lost events, duplicate handling, ordering, idempotency, and eventual consistency.
10. Build a test matrix and CI quality gate for architectural, event, database, and integration contracts.

## 2. What Is Wrong with Direct Calls?

Suppose `orders` accepts an order request and proactively calls two other modules:

```java
package com.acme.shop.orders;

// INTENTIONALLY COUPLED pattern, not a recommended design.
import com.acme.shop.inventory.internal.InventoryReservationService;
import com.acme.shop.notifications.internal.EmailSender;
import java.util.UUID;

class CoupledOrderService {

    private final InventoryReservationService reservations;
    private final EmailSender emails;

    CoupledOrderService(
            InventoryReservationService reservations,
            EmailSender emails) {
        this.reservations = reservations;
        this.emails = emails;
    }

    void submit(UUID orderId, UUID productId, int quantity) {
        reservations.reserve(orderId, productId, quantity);
        emails.sendOrderReceived(orderId);
    }
}
```

In this hypothetical example, `InventoryReservationService` and `EmailSender` reside in the `internal` packages of their target modules. They are assumed Java `public` so the example compiles, yet they are **not public module APIs**.

There are at least three problems:

- **Broken boundaries:** `orders` accesses internal implementations of `inventory` and `notifications`.
- **Behavioral coupling:** accepting an order may depend on email delivery or inventory reservation even when the business does not need them completed before returning a response.
- **Hard to evolve:** to change notifications or add analytics, developers must modify the `orders` producer.

### 2.1. Not Every Direct Call Is Wrong

If business rules dictate **an order must never be confirmed before verifying warehouse availability**, `orders` may need a **synchronous public API on `inventory`** to query immediately. For example:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface AvailabilityQuery {
    boolean canReserve(UUID productId, int quantity);
}
```

Calling `AvailabilityQuery` through a public API with a valid dependency direction is **not an anti-pattern merely because it is synchronous**.

What matters is **timing and responsibility**:

- Must the producer wait for the consumer's reply to make its immediate decision?
- Is the consumer reacting to a past fact or executing a command the producer is waiting on?
- If the consumer temporarily fails, does the domain allow a `PENDING` status and retry?
- If a side effect finishes later, through which channel will users observe the outcome?

Events generally fit **announcing something that happened**, not disguising an RPC call that demands an immediate answer.

## 3. Comparing Direct Calls and Event-Based Collaboration

| Aspect | Direct Call via API | Event Publishing and Listeners |
|---|---|---|
| Producer–consumer relationship | Caller knows an API to invoke | Producer knows the event contract, not specific listeners |
| Dependency direction | Caller → API-providing module | Consumer → module exposing event type (when owned by producer) |
| Immediate result | Easily expressed via return/exception | No built-in return value back to producer |
| Response latency | Usually in the same call chain | Synchronous or asynchronous depending on mechanism |
| Consumer failure | Can directly affect call chain | Depends on listener type, transaction, retry, and dispatch |
| Adding new consumers | Producer may have to call extra APIs | Consumers can be added without modifying producer if contract fits |
| Consistency | Can coordinate synchronously in one transaction when appropriate | Potentially eventual consistency; must manage commit timing |
| Testing | Caller unit/module tests + integration | Producer event tests + consumer tests + transaction/integration |
| Key risks | Coupling, latency, cascading failures | Contract drift, duplication, ordering, stale state, and delivery |

**Core point:** events are a **communication design choice**. They reduce direct dependencies from producer to consumer implementations, yet do not make every interaction completely independent.

## 4. Running Example: orders and inventory

Let us build a Spring Boot application with:

- `orders`: accepts order requests and emits `OrderSubmitted`.
- `inventory`: receives the event and records that an inventory action was requested.
- `notifications`: can be added later as another consumer of the same contract.

Package layout:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderSubmission.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── ReservationStatus.java
│   └── internal
│       ├── ReservationProjection.java
│       └── OnOrderSubmitted.java
└── notifications
    ├── package-info.java
    └── internal
        └── OnOrderSubmitted.java
```

Under **default** detection, direct subpackages under the application's root package are typically application modules. If a project customizes module detection, verify against the actual model produced by Spring Modulith.

### 4.1. Dependency Graph After Replacing Direct Calls

```mermaid
flowchart LR
    Inventory["inventory"] -->|"references Java event type"| Contract["orders::events"]
    Notifications["notifications"] -->|"references Java event type"| Contract
    Orders["orders"] -.->|"publishes event, imports no consumer"| Contract
```

Especially important arrows:

- `inventory` depends on **contract `orders::events`** because its listener takes `OrderSubmitted` as a parameter.
- `notifications` can likewise consume that contract.
- `orders` never has to import `inventory.internal.OnOrderSubmitted` or `notifications.internal.EmailSender`.

In this default model, the event type is **owned by the publishing module**. If events are placed in a neutral contract module, the dependency graph shifts; verify according to the chosen structure.

### 4.2. Runtime Direction Differs from Dependency Direction

```mermaid
sequenceDiagram
    participant Client
    participant Orders as orders.OrderSubmission
    participant Events as Spring Event Publisher
    participant Inventory as inventory listener
    participant Notifications as notifications listener

    Client->>Orders: submit(productId, quantity)
    Orders->>Events: publish OrderSubmitted
    Events-->>Inventory: dispatch event
    Events-->>Notifications: dispatch event
    Orders-->>Client: orderId
```

**Runtime data flow** goes from orders to inventory/notifications. **Type dependencies** in consumer code point back toward the contract published by orders.

That is why switching from direct service calls to events **can invert type-level dependency direction**. Draw both graphs during architectural reviews.

## 5. Event Contracts Must Express Business Meaning Clearly

A good event describes **a meaningful fact that occurred**, not simply a wrapped method name.

In the demo, `OrderSubmitted` means "an order request passed input validation." We intentionally **do not** claim the order was saved to a database or inventory was reserved, because the demo code has no such steps yet.

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

### 5.1. Event Payloads Are Public Contracts

| Element | Meaning in Example | Must Be Clarified for Production |
|---|---|---|
| `orderId` | Accepted request ID | Is it a persistent ID or transient ID? Used as idempotency key? |
| `productId` | Product identifier | Enough for consumers to fetch needed data without reading internal tables? |
| `quantity` | Requested quantity | Unit of measure, validity rules, and multi-line order handling |
| Name `OrderSubmitted` | Request was accepted | Committed in DB or merely passed input validation? |
| Emission timing | Decided by producer | Before commit, inside transaction, or after commit? |
| Reprocessing | Decided by system and consumers | Idempotency, retries, ordering, and external errors |

Never name an event `OrderCompleted` if at publish time the order has not yet gone through the steps the business calls "completed."

### 5.2. Events Are Not Disguised Commands

Compare two statements:

- **Command:** "Reserve 2 units for order A and tell me immediately if it succeeded."
- **Event:** "Order request A for 2 units was accepted."

Commands emphasize **work to be done** and usually target an executor. Events emphasize **something that happened** and may have multiple subscribers.

If a producer publishes an "event" yet waits synchronously for a listener to run and answer before continuing, it may be **RPC in disguise**. That is not always technically wrong, yet it sacrifices part of the decoupling benefit and requires explicit error/timeout semantics.

## 6. Exposing the Event Contract with @NamedInterface

In Spring Modulith, `orders.events` is a subpackage of application module `orders`. Under the default model, subpackages are not automatically public API for other modules.

Add `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Then the inventory module can intentionally depend on `orders::events` rather than all of `orders`'s implementation.

File `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

If notifications exists:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.notifications;
```

The `orders::events` syntax comprises the **application module name** and the exposed **named interface name**. It is not a Spring bean name and does not register event listeners.

### 6.1. Two Independent Conditions for a Valid Dependency

For inventory to import `OrderSubmitted`:

1. The type belongs to an **exposed module interface**, here `orders::events`.
2. Source module `inventory` is permitted to depend on that interface via `allowedDependencies`.

Conversely:

```java
// Invalid because it lies outside the permitted orders::events interface:
import com.acme.shop.orders.internal.OrderRepository;
```

Even if `OrderRepository` is Java `public`, it does not automatically become public module API. `allowedDependencies = "orders::events"` certainly grants no permission to use internal implementations.

### 6.2. Do Not Widen APIs Just to Make Verification Pass

A bad fix is moving all of orders's repositories/entities into `orders.events` or putting `@NamedInterface` on `orders.internal`. That can silence architecture test errors while coupling consumers to storage details.

**Expose only types that are truly long-lived contracts.** When a consumer needs additional data, evaluate business semantics and update payloads/APIs properly instead of opening implementation packages.

## 7. Writing a Producer That Knows Nothing About Consumers

In the database-free demo, `OrderSubmission` simply validates input and publishes an event.

File `orders/OrderSubmission.java`:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderSubmission {

    private final ApplicationEventPublisher events;

    public OrderSubmission(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID submit(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        UUID orderId = UUID.randomUUID();

        events.publishEvent(new OrderSubmitted(
            orderId,
            productId,
            quantity
        ));

        return orderId;
    }
}
```

Relationships in this code:

- `OrderSubmission` depends on `OrderSubmitted` owned by **orders itself**.
- `ApplicationEventPublisher` belongs to Spring Framework.
- **No Java dependency** exists from `orders` to `inventory` or `notifications`.
- The producer dictates neither listener class names nor how consumers store data.

This reduces reasons to modify orders whenever a new consumer wants to react to the same event contract.

### 7.1. A Warning on Result Semantics

`submit(...)` returns `orderId` after calling `publishEvent(...)`. In this example:

- The ID was generated in memory.
- The event was handed to Spring Events in the current context.
- **No repository was called** and no transaction persisted an order.

Tests can therefore conclude only that **inputs were validated and an event was published**. Never write "the order saved successfully" or "stock was reserved" when the code has not done so.

## 8. Consumer Receives Events via Public Contract

Define a small API for tests to observe inventory module outcomes.

File `inventory/ReservationStatus.java`:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface ReservationStatus {
    boolean recorded(UUID orderId);
}
```

In-memory implementation, file `inventory/internal/ReservationProjection.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.ReservationStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ReservationProjection implements ReservationStatus {

    private final Set<UUID> receivedIds =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        receivedIds.add(orderId);
    }

    @Override
    public boolean recorded(UUID orderId) {
        return receivedIds.contains(orderId);
    }
}
```

Listener, file `inventory/internal/OnOrderSubmitted.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ReservationProjection projection;

    OnOrderSubmitted(ReservationProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(OrderSubmitted event) {
        projection.record(event.orderId());
    }
}
```

**Note:** `ReservationProjection` only records IDs in JVM memory; it performs no real inventory reservation. A `Set` avoids recording an ID twice within one instance, yet **does not prove durable idempotency**, multi-process handling, database concurrency, or restart recovery.

### 8.1. Producer Does Not Depend on Consumers; Consumers Still Depend on the Contract

`OnOrderSubmitted` imports `orders.events.OrderSubmitted`. That is an explicit, permitted `inventory → orders::events` type dependency.

Using events converts part of the coupling into **contract coupling**:

- Removing or changing `quantity`'s type can break consumer compilation.
- Changing the **meaning** of `quantity` while keeping `int` can compile cleanly yet break behavior.
- Renaming or altering event semantics can require updating multiple consumers.

Hence event contracts need intentional design, controlled versioning/evolution, and appropriate tests.

## 9. Is @EventListener Asynchronous by Default?

**No.** Spring Framework's `@EventListener` with the default event multicaster is typically invoked **synchronously** within the `publishEvent(...)` call chain. If a listener throws an exception, it can propagate to the producer and affect an open transaction.

So changing code from:

```java
inventory.reserve(orderId, productId, quantity);
```

to:

```java
events.publishEvent(new OrderSubmitted(
    orderId, productId, quantity
));
```

**does not automatically guarantee** that the producer returns faster or is insulated from consumer errors. Those properties depend on event multicaster/listener configuration and transaction boundaries.

### 9.1. Four Cases to Distinguish

| Mechanism | Primary Timing | Testing Characteristic |
|---|---|---|
| `@EventListener`, default synchronous multicaster | Handled immediately at publish time | Can assert consumer outcome right after publish in same context |
| `@EventListener` + async multicaster or appropriate `@Async` | Handled on another thread | Must wait for observable outcome; error handling differs from sync |
| `@TransactionalEventListener(AFTER_COMMIT)` | After associated transaction commits | Producer needs an active transaction unless fallback configured |
| `@ApplicationModuleListener` | Spring Modulith listener pattern for after-commit/async & transactional handling | Requires producer transaction, retry/idempotency setup, and async tests |

This table summarizes typical behavior; check your project's **actual Spring/Spring Modulith version and event infrastructure configuration**.

### 9.2. When Should Listeners Stay Synchronous?

A synchronous listener can fit small, cheap reactions without remote side effects when the producer **accepts** listener failure semantics in the same call chain.

However, if a consumer makes slow HTTP calls, sends emails, touches external systems, or needs isolated retries, running synchronously inside the producer's transaction creates unwanted runtime coupling and latency.

**Never choose sync vs. async from annotations alone.** Start from latency contracts, consistency needs, side-effect criticality, and failure handling.

## 10. Verifying Architecture After Switching to Events

Create an architecture test in root package `com.acme.shop`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void followsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` constructs the module model. `verify()` enforces rules supported by Spring Modulith, typically:

- No **module dependency cycles**.
- No usage of types in another module's **implementation/internal package**.
- Adherence to `allowedDependencies` and published API limits.

In our example design:

- `orders` does not import `inventory.internal.*`.
- `inventory` uses only `orders::events`.
- `notifications` (if present) likewise uses only `orders::events`.
- No orders ↔ inventory cycle arises from out-of-contract type dependencies.

### 10.1. How to Verify the Event Refactor Truly Weakened Direct Coupling

A check on a practice branch:

1. Create a `public` interface in `inventory.internal`, e.g., `LegacyInventoryReservation`.
2. Make `orders` reference that type in a real field/constructor parameter (not just an unused import).
3. Run `ModuleArchitectureTests`; expect architecture verification to report a boundary violation.
4. Remove the internal dependency and publish only `OrderSubmitted`.
5. Re-run the architecture test and confirm it passes.

Compiling cleanly in Java is insufficient to declare validity because a `public` type in `internal` remains internal at the application module level.

### 10.2. Do Not Treat a Green verify() as Proof That All Events Work

`verify()` does not automatically check whether:

- Events are published on valid inputs.
- Payloads carry the right `orderId/productId/quantity`.
- Consumers are loaded in the runtime context.
- Consumers process events and persist to the database properly.
- After-commit listeners fire after the right transaction.
- Retries/idempotency enforce required business side effects.

Those questions require dedicated **behavioral and integration tests**. Architecture tests guard structure; they are not blanket proof of every runtime contract.

## 11. Testing the Producer with @ApplicationModuleTest and PublishedEvents

In `@ApplicationModuleTest` `STANDALONE` mode, Spring TestContext focuses on the module under test. Because `orders` needs no knowledge of inventory or notifications, producer tests run without loading consumers.

File `orders/OrderSubmissionModuleTests.java`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderSubmissionModuleTests {

    @Autowired OrderSubmission orders;

    @Test
    void publishesExpectedEvent(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.submit(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void rejectsZeroQuantityWithoutEvent(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.submit(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }

    @Test
    void rejectsNullProductWithoutEvent(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.submit(null, 1)
        ).isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

### 11.1. What Does This Test Prove?

- Valid input causes `OrderSubmission` to publish exactly **one** `OrderSubmitted`.
- The event carries the expected ID, product, and quantity.
- Invalid inputs are rejected without publishing.
- The `OrderSubmission` bean works inside orders's Spring TestContext.

### 11.2. What Does This Test Not Prove?

- Whether `inventory` received or processed the event.
- Whether `notifications` sent an email successfully.
- Whether an order record was saved/committed.
- Whether the event will be replayed if a consumer fails.
- Whether a database or broker guarantees delivery.

`PublishedEvents` is evidence that **the producer emitted**, not that **the consumer handled**. This distinction is especially critical with `@ApplicationModuleListener` or async listeners.

### 11.3. Never Assert Only Event Presence

A test checking merely "an event of that type exists" can miss duplicate emissions or wrong `quantity` values. Assert **count, payload, and non-publication cases** per the business contract.

## 12. Testing Consumers Independently of Producers

The inventory module can be tested by publishing `OrderSubmitted` directly as input. It does not need to execute orders's `OrderSubmission.submit(...)` to verify listener logic.

File `inventory/InventoryModuleTests.java`:

```java
package com.acme.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ReservationStatus status;

    @Test
    void recordsIncomingOrderEvent() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        ));

        assertThat(status.recorded(orderId)).isTrue();
    }
}
```

Conditions of this example:

- `@EventListener` uses default synchronous configuration.
- `ReservationProjection` is a Spring bean in the inventory module.
- State is in-memory only; fresh test IDs per case.

This test proves **the consumer reacts to an input event** as asserted, not that the producer emits valid payloads in every branch. Producer tests and consumer tests are **two halves of the same contract**.

### 12.1. Testing Duplicate Event Delivery

If the consumer records IDs in an in-memory `Set`, you might add a test publishing the same event twice:

```java
@Test
void recordsDuplicateIdOnlyOnceInMemory() {
    UUID orderId = UUID.randomUUID();
    OrderSubmitted event = new OrderSubmitted(
        orderId, UUID.randomUUID(), 2
    );

    publisher.publishEvent(event);
    publisher.publishEvent(event);

    assertThat(status.recorded(orderId)).isTrue();
}
```

This snippet **only proves the ID is in the set**, not "processed exactly once," because `ReservationStatus.recorded` returns neither effect count nor durable persistence results. To test duplicates seriously, design a stronger **observable outcome** (for example counting reservation rows in a database with a unique constraint) and assert that exact outcome.

That is a textbook example of **assertions needing to be strong enough to support the conclusion**.

## 13. When Switching to @ApplicationModuleListener

A production application may require inventory to begin processing only after orders data commits. Spring Framework offers `@TransactionalEventListener`; Spring Modulith provides `@ApplicationModuleListener` to support application-module listener patterns tied to transactions and async execution.

Illustrative after-commit consumer:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryAfterCommitListener {

    private final ReservationApplicationService reservations;

    InventoryAfterCommitListener(
            ReservationApplicationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        reservations.reserve(
            event.orderId(), event.productId(), event.quantity()
        );
    }
}
```

**This is an architectural fragment:** `ReservationApplicationService` is a hypothetical internal collaborator that must be implemented and tested separately. Do not keep both Section 8's `@EventListener` and this listener active for **the same business effect** unless you intentionally want two consumers.

### 13.1. Producers Need Matching Transactions

For after-commit listeners, consider a service that persists real data:

```java
@Service
class PersistedOrderSubmission {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    PersistedOrderSubmission(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID submit(UUID productId, int quantity) {
        // Validate input and create a domain-appropriate order entity.
        Order order = Order.create(productId, quantity);
        orders.save(order);

        events.publishEvent(new OrderSubmitted(
            order.id(), productId, quantity
        ));

        return order.id();
    }
}
```

This is **not a standalone copy-paste file**: `Order`, `OrderRepository`, Spring/JPA imports, and database configuration must be built for your specific project. The fragment aims to clarify:

1. The producer persists data inside a transaction.
2. The producer publishes the event while the transaction is active.
3. After-commit listeners trigger on **commit outcome**, unlike synchronous listeners running immediately.
4. Consumers must have their own transactions and retry/idempotency policies.

If you pair `@ApplicationModuleListener` with Section 7's non-transactional producer, do not assume the listener behaves like `@EventListener`. To leverage after-commit semantics properly, design real producer transactions.

### 13.2. Three States to Observe Separately

```mermaid
flowchart LR
    P["Publisher calls publishEvent"] --> C["Producer transaction commits"]
    C --> H["Consumer receives and handles"]
    H --> D["Consumer data commits"]
```

A standalone producer test proves none of the subsequent stages. If a production API returns an ID immediately after producer commit while the consumer is still working, the UI or API should reflect **`PENDING`** or an equivalent domain status.

### 13.3. Choosing Listener Type by Goal

- Use synchronous `@EventListener` for tiny, cheap reactions where the business accepts same-call-chain coupling.
- Use `@TransactionalEventListener` when execution must bind to a specific transaction phase.
- Use `@ApplicationModuleListener` when you want Spring Modulith's pattern for async/after-commit inter-module communication with matching configuration.

Do not treat the three annotations as interchangeable syntax. They have **different transaction and failure semantics**, requiring matching tests.

## 14. Transaction Rollbacks and Data Consistency

Suppose a producer publishes an event inside a transaction, and the transaction then rolls back. What happens to the event?

| Listener Mechanism | What Can Happen |
|---|---|
| Synchronous `@EventListener` | Listener may have already executed during publish, before transaction completion |
| `@TransactionalEventListener(AFTER_COMMIT)` | Listener runs only on matching commit, barring special fallback configs |
| `@ApplicationModuleListener` | After-commit/async pattern depends on producer transaction and Modulith config |
| Consumer using another database or external API | Needs dedicated transaction, compensation/idempotency, and recovery policies |

While a producer transaction is still open, sending an email or calling an external API immediately can cause irreversible side effects even if orders data later rolls back.

### 14.1. Test Transaction Boundaries Can Mislead

A Spring test annotated with `@Transactional` may run inside a test-managed outer transaction that rolls back after the test. An `AFTER_COMMIT` listener may not trigger when the test expects.

When testing after-commit events:

1. Clarify the transactions of **the production use case** and **the test**.
2. Create data with explicit commits when the contract demands it.
3. Wait for the listener on an observable condition instead of a fixed sleep.
4. Read data post-commit through an appropriate context/transaction.
5. Verify rollback branches produce **no** invalid side effects.

**Never conclude "committed successfully" from an entity sitting in an uncommitted test transaction's persistence context.**

## 15. Guaranteeing Event Processing: Publication Registry and Its Limits

If a producer commits yet a consumer fails, the application must know **which publications remain incomplete** so they can be retried. Spring Modulith provides **event publication registry** mechanisms and publication recovery features depending on version and configuration.

However, do not interpret those capabilities as a default guarantee that every event is processed **exactly once**.

A timeline needs explicit design:

```mermaid
sequenceDiagram
    participant Orders as Producer
    participant Registry as Publication registry
    participant Inventory as Consumer
    participant DB as Inventory DB

    Orders->>Registry: Track publication per configuration
    Orders-->>Inventory: Dispatch event after commit
    Inventory->>DB: Write reservation
    alt Consumer succeeds
        Inventory-->>Registry: Mark completion per registry mechanism
    else Consumer fails or times out
        Inventory--xRegistry: Completion not recorded
        Note over Registry,Inventory: Requires retry policy and failure observability
    end
```

This diagram illustrates the concept; the exact ordering of recording publications, committing, dispatching, and marking completion **depends on Spring Modulith version, repository type, and configuration**. Do not cite this diagram as a version-specific implementation specification.

### 15.1. What the Registry Can Help With

- Tracking publications targeted at listeners per configured setup.
- Distinguishing completed from incomplete publications.
- Supporting reprocessing mechanisms for incomplete publications via corresponding APIs/config.

### 15.2. What the Registry Does Not Solve Automatically

- Consumers executing side effects twice when events are replayed.
- Two consumers updating the same record concurrently and causing race conditions.
- Ordering across competing events.
- An external HTTP call succeeding before the consumer crashes prior to marking completion.
- Incompatible event schema changes.
- Effects in separate databases outside the same transaction.

Therefore **retries must be paired with idempotency**. Never rely solely on the registry to prevent duplicate side effects.

## 16. Idempotency: Events Can Arrive Multiple Times

Suppose inventory receives the same `OrderSubmitted` twice. If the listener decrements stock each time, one order reserves inventory twice.

### 16.1. Business Key

An idempotency key typically looks like:

```text
consumer = inventory
operation = reserve-on-order-submitted
businessKey = orderId

unique(consumer, operation, businessKey)
```

If one `orderId` has multiple line items, the key may need `orderLineId` or a distinct reservation ID. No single key fits every domain.

### 16.2. Unique Constraints in the Database

Illustrative schema sketch:

```sql
CREATE TABLE inventory_reservation (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_inventory_reservation_order
        UNIQUE (order_id)
);
```

This design illustrates **one reservation per order**. If the domain allows multiple product lines, you need a different unique key and table model. Do not copy this demo schema as a universal production design.

### 16.3. Atomicity Is Required, Not Check-Then-Insert

Code like:

```text
if (!existsReservation(orderId)) {
    insertReservation(orderId)
}
```

has a race condition when two threads both observe "does not exist." Use unique constraints/transactions or atomic operations. Concurrency tests must confirm only one durable effect occurs under contention.

### 16.4. What Should Real Idempotency Tests Assert?

- Deliver the same event multiple times (or invoke the handler repeatedly appropriately).
- Query the database after relevant transactions finish.
- Ensure row counts or stock quantities changed **precisely per contract**.
- Verify conflict behavior on duplicates: ignore, return existing result, or fail cleanly.
- Run concurrent delivery cases when required by the domain.

A test asserting only `ReservationStatus.recorded(orderId) == true` after two deliveries is **insufficient** to prove idempotency, because the same boolean appears even if the system deducted stock twice.

## 17. Ordering, Stale State, and Eventual Consistency

Replacing direct calls with events often introduces **lag between producer actions and consumer state** when handled asynchronously.

Suppose the producer emits:

```text
OrderSubmitted(orderId=A)
OrderCancelled(orderId=A)
```

If two listeners/events run asynchronously, do not assume consumer state always preserves intended order automatically. Design for:

- Aggregate versions or sequence numbers when ordering matters.
- Valid state transitions: once cancelled, never create a new reservation.
- Checking for **stale events** and re-delivered events.
- User-visible consistency states: `PENDING`, `RESERVED`, `REJECTED`.
- Status synchronization and post-processing query mechanisms.

### 17.1. Never Return "Completed" Too Early

If an HTTP endpoint has only published an event:

```json
{
  "orderId": "some-id",
  "status": "PENDING"
}
```

is far more honest than returning `RESERVED` before inventory has confirmed.

If the domain mandates an immediate "in stock and reserved" response, **a synchronous public API call or explicit orchestration workflow** may fit better than fire-and-forget events.

### 17.2. Avoid Assuming Distributed Transactions

Modules in the same JVM may share one database transaction in synchronous flows. Once a consumer runs async/after commit, however, the producer transaction has already ended; never assume consumer mutations belong to that same transaction.

Across multiple databases or services, apply domain-appropriate retries, idempotency, compensation, and state observability; event annotations do not provide cross-system atomicity automatically.

## 18. An Architectural Trap: Bidirectional Events Can Still Form Cycles

Suppose inventory consumes `orders::events`, and inventory then emits `StockReserved` for orders to consume:

```text
inventory -> orders::events
orders -> inventory::events
```

If each module owns its event contract and imports the other's event type, you create a **dependency cycle** even though runtime communication uses events.

```mermaid
flowchart LR
    Orders["orders"] -->|"StockReserved"| Inventory["inventory"]
    Inventory -->|"OrderSubmitted"| Orders
```

**Events do not automatically guarantee an acyclic module graph.** Solve cycles through contract and responsibility design.

### 18.1. Design Options to Consider

- Move orchestration to an **orchestrating application module** with clean one-way dependencies.
- Place truly stable event contracts in a **neutral contract module** when aligned with bounded contexts and ownership.
- Use a dedicated process/state model so modules publish without importing reverse-direction types.
- Realign dependency direction and responsibilities around the domain, rather than merely renaming packages.

Each option has trade-offs. Never turn a `shared` module into a dumping ground for every entity, repository, and service just to make `verify()` pass.

### 18.2. Re-Verify After Refactoring

After modifying boundaries:

1. Draw the updated code/type dependency graph.
2. Check which contracts are public/named interfaces.
3. Run `ApplicationModules.verify()`.
4. Write producer tests and consumer tests on each side.
5. Add integration tests for cross-event business outcomes.
6. Enforce CI gates so cycles cannot return.

## 19. Testing Asynchronous Flows with Scenario or Observable Conditions

A consumer using `@ApplicationModuleListener` may not finish before `publishEvent(...)` returns. Writing:

```java
publisher.publishEvent(event);
assertThat(database.findReservation(orderId)).isPresent();
```

immediately can create **flaky tests** when the consumer hasn't finished yet.

Spring Modulith Test supports `Scenario` to express **stimulus actions** and **wait conditions**. Illustrative pattern (assuming a `ReservationRecorded` outcome event and matching listener exist):

```java
@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher publisher;

@Test
void waitsForReservationResult() {
    UUID orderId = UUID.randomUUID();

    scenario
        .stimulate(() -> publisher.publishEvent(
            new OrderSubmitted(orderId, UUID.randomUUID(), 2)
        ))
        .andWaitForEventOfType(ReservationRecorded.class)
        .matching(ReservationRecorded::orderId, orderId)
        .toArriveAndVerify(result ->
            assertThat(result.orderId()).isEqualTo(orderId));
}
```

**This is an illustrative example, not a standalone runnable test:** you must define `ReservationRecorded`, configure event consumers/transactions, and verify the API for your Spring Modulith version.

### 19.1. Why This Beats Thread.sleep(...)

`Thread.sleep(500)` waits a fixed duration without knowing whether the consumer finished:

- Fast machines: tests waste time.
- Slow CI: tests fail from insufficient wait time.
- Broken consumer: sleeping long enough still produces no positive evidence.

Waiting on an **observable condition** with a sensible timeout makes tests resilient. Still, even when an outcome event arrives, if the contract demands committed database state, **read durable post-commit state** and assert it explicitly.

### 19.2. Keep Tests Order-Independent

With async consumers or registry recovery:

- Use fresh IDs per test case.
- Clean up DB/publication fixtures in a controlled way.
- Never depend on JUnit method execution order.
- Set infrastructure-appropriate timeouts rather than infinite waits.
- Distinguish business-logic failures from container/broker unavailability.
- Verify retries do not create duplicate side effects.

## 20. Databases and Testcontainers: Protecting Real Side Effects

Module tests with mocked repositories or in-memory state prove only behavior observable within that setup. When events mutate a database, integration tests are essential if the business relies on commits, constraints, isolation, or concurrency.

| Risk | Appropriate Check | Meaningful Assertion |
|---|---|---|
| Consumer writes wrong reservation | Database integration test | Row matches ID, quantity, and status |
| Duplicate event causes duplicate write | Unique constraint + idempotency test | One durable reservation per business key |
| Two consumers race | Concurrency integration test | No duplicate unwanted effects |
| Producer rolls back after publish | Transaction/event integration | After-commit listener makes no invalid mutation |
| Consumer fails after producer commit | Failure/retry integration | Incomplete publication recovers to right final state |
| Schema migration error | Database bootstrap/migration test | Schema and constraints match |
| Payload contract changes | Producer/consumer contract tests | Consumer understands data or fails clearly |

Testcontainers can run production-aligned PostgreSQL/MySQL infrastructure. However, **a container starting cleanly does not prove** persistence or transactions work. Put the needed assertions inside the test.

### 20.1. Tests Must Cross Real Commit Boundaries

To confirm a consumer reads committed orders:

1. Producer writes data inside a transaction.
2. Transaction genuinely commits.
3. Listener triggers in the matching phase.
4. Consumer opens its own transaction if writing data.
5. Test observes final state outside uncommitted transaction boundaries.

A `@Transactional` test that rolls back by default may not trigger after-commit listeners as production does. Never claim "after-commit works" if the test never crossed a real commit boundary.

## 21. Public APIs and Event Contracts Must Be Versioned Intentionally

An event contract is a form of public API. Once consumers depend on `OrderSubmitted`, any payload or semantic change can affect them.

Example:

```text
v1: OrderSubmitted(orderId, productId, quantity)

v2: OrderSubmitted(orderId, productId, quantity, currency)
```

Within one compiled monolith, type changes may surface compile errors early. However, if events are persisted, replayed across deployments, or externalized to other systems, old and new consumers may coexist; then you also need schema compatibility and migration strategies.

### 21.1. Decisions to Document Explicitly

- Does the event carry a **unique event ID** for tracing and deduplication?
- Does the event represent **pre-commit or post-commit** state?
- Do new fields have sensible defaults or optionality?
- May consumers fetch extra data via a separate API, or must the event be self-contained?
- When field semantics change, should you create a **new event type/version**?
- How will incomplete publications from older versions be handled?

### 21.2. Consumer Tests Should Act as Contract Tests

When producers add or alter data:

- Producer tests assert expected payloads.
- Consumer tests consume matching events and assert outcomes.
- When externalization exists, add schema/serialization/compatibility tests.
- Integration tests prove transactions, retries, and final data.

Do not use architecture tests as substitutes for semantic contracts. `verify()` checks graphs and API visibility; it **does not know "currency must be VND"** unless you write assertions for it.

## 22. Safe Migration Workflow from Direct Calls to Events

Communication refactoring should proceed step by step rather than replacing service calls with `publishEvent(...)` and deleting old tests.

**Step 1 — Clarify use case and response requirements.** If the producer needs an immediate outcome to decide its response, do not switch blindly to async events.

**Step 2 — Clarify ownership.** What event does the producer own? What side effect does the consumer own? What data is public contract?

**Step 3 — Design the event contract.** Name it around the domain, define ID/payload/semantics, publish timing, and duplicate/error policies.

**Step 4 — Expose intentionally.** Use `@NamedInterface("events")` for event subpackages; use `allowedDependencies` so consumers depend only on the exposed interface.

**Step 5 — Replace direct calls in the producer.** Remove consumer implementation imports; publish only events owned by the producer.

**Step 6 — Create consumer listeners.** Choose `@EventListener` or after-commit/async mechanisms matching transaction and latency requirements.

**Step 7 — Guard architecture.** Run `ApplicationModules.verify()`; ensure no internal imports, out-of-policy dependencies, or cycles remain.

**Step 8 — Test producer and consumer separately.** `PublishedEvents` for event producers; consumer module tests for receiver behavior.

**Step 9 — Add required integration tests.** Database, idempotency, retries, failure recovery, transactions, and concurrency where risks warrant.

**Step 10 — Put into CI quality gate.** Run mandatory test groups on the latest commit and block merges on violations.

### 22.1. Never Leave Double Processing During Migration

During transition, it is easy to accidentally leave **both** the old direct call and the new listener active:

```text
orders -> inventory.reserve(...)
orders -> publish OrderSubmitted
                 -> inventory listener -> reserve(...)
```

Triggering the same side effect twice can double-deduct stock or create duplicate reservations. During migration, keep **one primary business execution path** or enforce clear idempotency/deduplication for any parallel period.

## 23. Traceability Matrix: Contract → Test → Evidence

| ID | Contract to Protect | Test | Regression Signal |
|---|---|---|---|
| ARCH-01 | Orders uses no inventory internal types | `ApplicationModules.verify()` | Adding `inventory.internal.*` reference fails test |
| ARCH-02 | Inventory uses only `orders::events` | `verify()` + `allowedDependencies` | Inventory importing out-of-policy API fails test |
| ARCH-03 | No module cycles | `verify()` | Bidirectional type dependencies fail test |
| ORD-01 | Invalid input rejected | `OrderSubmissionModuleTests` | Producer accepts quantity = 0 |
| ORD-02 | One `OrderSubmitted` with right payload published | `PublishedEvents` test | Missing event, duplicate emission, or wrong field |
| INV-01 | Inventory receives event properly | `InventoryModuleTests` | Listener fails to update projection |
| INV-02 | Duplicate event causes no invalid durable effect | Consumer DB integration | Duplicate reservation or double stock deduction |
| TX-01 | Consumer runs only after commit when required | Transaction/event integration | Rollback still causes invalid side effect |
| REC-01 | Incomplete publications recover per policy | Failure/retry integration | Consumer failure permanently loses outcome |
| API-01 | HTTP reflects accurate status | System/API test | Returns "completed" while consumer is still pending |
| CI-01 | All required checks run on PR | CI report/required checks | Architecture/event/DB tests skipped or omitted |

This is a **verification plan**, not an execution report from a live project. When applying it, fill in actual test names, environment, counts, revision, and pipeline results.

## 24. CI Quality Gate for Event-Based Communication

Refactoring from direct calls to events can leave code compiling and unit tests passing while introducing:

- A dependency cycle because orders starts consuming inventory events.
- A listener no longer picked up by Spring component scanning.
- An event with a wrong payload.
- An uncommitted transaction triggering a listener prematurely.
- A retry producing duplicate side effects.

CI must guard each risk category with matching test suites.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Architecture: verify()"]
    PR --> MOD["Module test: PublishedEvents"]
    MOD --> CONSUMER["Consumer module tests"]
    CONSUMER --> DB["DB / transaction / retry integration"]
    DB --> SYSTEM["Selected system/API tests"]
    ARCH --> GATE{"Required checks pass<br/>with no unplanned skips?"}
    SYSTEM --> GATE
    GATE -->|Yes| REVIEW["Eligible for merge review"]
    GATE -->|No| FIX["Block merge; fix root cause"]
```

### 24.1. Common Execution Commands

When the project has wrappers:

```bash
# Maven: runs tests in the test phase
./mvnw test

# Maven: runs phases through verify per configured plugins
./mvnw verify

# Gradle: runs configured test task
./gradlew test
```

Never assume those commands automatically run the entire integration suite. Maven may split tests via Failsafe/profiles; Gradle may have an `integrationTest` task; CI must execute the exact suites defined by the team.

### 24.2. CI Evidence to Record

- Commit SHA tested.
- Modules detected in the architecture test.
- Executed, failed, and skipped counts per test group.
- Database/container/event configuration of integration tests.
- Whether failing required checks genuinely block merge.
- Unproven scope (for instance external brokers not tested, concurrent retries not tested).

A `BUILD SUCCESS` line **is insufficient** if architecture tests or consumer integration tests were excluded.

## 25. Hands-On Exercise: Replacing Direct Calls with Events

**Context:** create a Spring Boot application with `orders` and `inventory`; `notifications` is an optional extension. Start from a use case that notifies downstream after accepting an order request without requiring an immediate reservation response.

### Round A — Identify Communication to Replace

1. Diagram the direct call `orders → inventory.reserve(...)`.
2. Highlight type references reaching into inventory's implementation package.
3. Explain why a synchronous public API can still be right if the producer needs an immediate answer.
4. Select a case **not requiring an immediate reply**, eligible for event-based design.

### Round B — Design Contracts and Boundaries

1. Place `ShopApplication` in `com.acme.shop`.
2. Create `orders.events.OrderSubmitted` with `orderId`, `productId`, and `quantity`.
3. Expose `orders::events` via `@NamedInterface("events")`.
4. Constrain inventory with `@ApplicationModule(allowedDependencies = "orders::events")`.
5. Write `OrderSubmission` publishing only events without importing inventory.
6. Draw the Java type dependency graph and runtime event flow, explaining why their directions differ.

### Round C — Verify Architecture

1. Write a JUnit test calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Temporarily add a reference to `inventory.internal.LegacyReservationService` in orders production code.
3. Ensure it is a real compiled Java type reference; run verify to observe the violation.
4. Remove the internal dependency, return to event publishing, and verify it passes.
5. Try designing a reply event from inventory and analyze module cycle risks before adding it.

### Round D — Test Producer and Consumer

1. Write an `@ApplicationModuleTest` for orders.
2. Use `PublishedEvents` to assert exactly one `OrderSubmitted` with expected payload.
3. Write a negative test where quantity = 0 must reject and publish nothing.
4. Write an `@ApplicationModuleTest` for inventory, publish `OrderSubmitted` directly, and assert `ReservationStatus.recorded(orderId)`.
5. Document in-memory limits; do not claim durable idempotency from a boolean assertion.

### Round E — Transactions, Database, and Asynchrony

1. Add a real repository and `@Transactional` producer if the domain requires persisted orders.
2. Try switching the consumer to `@ApplicationModuleListener` with matching configuration.
3. Test both commit and rollback; do not rely on default test transactions and assume after-commit ran.
4. Add a unique key/idempotency check for reservations; test duplicate events and inspect database state.
5. For async consumers, use wait conditions like `Scenario` or equivalent rather than fixed sleeps.
6. If using Testcontainers, run a DB engine, schema, and constraints reflecting real risks.

### Round F — CI and Evidence Report

1. Put architecture, producer module, consumer module, and required integration tests into CI.
2. Break `inventory.internal` in orders so the architecture gate fails.
3. Break `quantity` payload so the producer test fails.
4. Disable consumer state recording so the consumer test fails.
5. Revert and confirm required checks pass on the latest revision.
6. Record: commit, detected modules, key assertions, executed/skipped tests, environment, and out-of-scope risks.

**Completion criteria:** producer imports no consumer implementations, consumer references only the named event interface, `verify()` catches forbidden dependencies, module tests prove both contract sides, and integration/CI tests guard selected transaction, idempotency, and regression requirements.

## 26. Review Questions

**1. Does using events mean a producer no longer depends on any module?**

No. The producer does not need to know consumer implementations, yet still owns event types/payloads and may depend on other APIs by design. Consumers usually depend on the producer's event contract.

**2. Why can runtime event flow and module dependency direction differ?**

Because the producer sends data to consumers at runtime, while the consumer's Java listener must import the event type published by the producer. Thus type dependency goes consumer → event contract.

**3. Are synchronous calls between modules always wrong?**

No. Calling a valid public API when the producer needs an immediate result is often right. The problem is coupling to internal implementations or picking a mechanism mismatched to the business contract.

**4. Does `@NamedInterface("events")` make events asynchronous automatically?**

No. It exposes a package/type as a named interface of an application module. Synchronicity, transactions, and delivery are separate concerns.

**5. Does `@EventListener` run after commit by default?**

No. Under standard synchronous multicaster configuration, listeners run immediately on publish. After-commit execution requires an appropriate transaction-aware mechanism.

**6. Can `@ApplicationModuleListener` be used identically to `@EventListener` in a non-transactional demo?**

Do not assume so. That listener pattern relies on transaction/after-commit semantics, so producers and tests must configure matching transactions.

**7. What does `PublishedEvents` prove?**

It observes events published in a test, helping assert type, count, and payload; it does not prove consumer listeners finished or databases committed.

**8. Why can consumers be tested without running the producer?**

Because consumers handle an input event contract. Tests can publish a valid event directly and assert consumer outcomes within the chosen context.

**9. Can an event be processed more than once?**

Yes, depending on delivery, retries, and failures. Consumers need appropriate idempotency; never claim "exactly once" from an annotation alone.

**10. Why can a reply event from inventory create a dependency cycle?**

If inventory references `orders::events` and orders references `inventory::events`, the two modules have bidirectional type dependencies. Redesign contracts/ownership or orchestration.

**11. When does Testcontainers improve event verification?**

When testing SQL, constraints, transactions, concurrency, or durable state against a production-like database. Containers do not replace proper assertions and transaction design.

**12. If CI is green yet consumer integration tests were skipped, can you conclude regressions are prevented?**

No. You must confirm required checks actually ran on the target revision; skipped tests leave gaps in evidence.

## Conclusion

**Using events to replace direct method calls** frees a producer in Spring Modulith from referencing implementations of modules that react to a business event. Consumers can rely on published **named event interfaces**, while `ApplicationModules.verify()` enforces structural rules such as forbidden internal dependencies, `allowedDependencies`, and module cycles.

The value of events endures only when **contracts and limits** are understood: events are not asynchronous by default, publishing does not mean consumers handled or databases committed, and annotations do not solve retries, ordering, idempotency, or eventual consistency alone. Combining `@ApplicationModuleTest`, `PublishedEvents`, consumer tests, database/transaction integration tests, and a **CI quality gate** protects both architectural boundaries and runtime behavior—so replacing direct calls with events genuinely reduces coupling instead of hiding failures in harder-to-observe places.
