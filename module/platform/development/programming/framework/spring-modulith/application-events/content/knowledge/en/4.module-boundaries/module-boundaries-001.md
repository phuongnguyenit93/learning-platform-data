# Defining Boundaries in Spring Modulith

## 1. What is a boundary and why must it be defined before using application events?

In Spring Modulith, a **module boundary** defines which business area **owns which responsibilities, which data, which behaviors**, and **which interaction points are allowed to be exposed** to the rest of the application. A good boundary makes it possible to change the internal rules of one module with minimal impact on other modules.

For example, in a retail application:

- `orders` decides whether an order can be confirmed or cancelled.
- `inventory` decides whether stock is available and whether a stock reservation is valid.
- `notifications` decides the content and delivery method for notifications.
- `reporting` builds metrics from business events.

In a modular monolith architecture, modules usually still run within **a single Spring Boot process** and may share the same database infrastructure. However, sharing a process **does not mean every module can directly access classes, repositories, or database tables belonging to another module**. A boundary is an architectural commitment regarding ownership and coordination.

For the `SPRING_MODULITH_APPLICATION_EVENTS` learning service, the ultimate goal is to organize inter-module communication using **application events** to reduce coupling and protect business boundaries. Therefore, defining boundaries must happen before deciding where to place `ApplicationEventPublisher`, listeners, event contracts, or retry mechanisms.

A boundary can be viewed along five dimensions:

| Dimension | Question to answer | Example |
| --- | --- | --- |
| **Business capability** | What decisions is the module responsible for making? | `orders` manages the order lifecycle |
| **Data ownership** | Which module is allowed to directly create and update the data? | `inventory` manages stock quantities and reservations |
| **Public API** | What behavior can other modules request directly? | `InventoryService.reserve(...)` |
| **Published events** | Which business facts does the module announce as having occurred? | `OrderConfirmed` |
| **Consistency and failures** | Which changes must succeed together, and which changes can happen later? | Confirming an order requires reserving stock; sending an email can happen after commit |

A boundary **is not merely a package name**, a database table, or a group of controllers. Package names are how boundaries are expressed in Java code; the boundary itself must be justified by the business domain.

## 2. Business analysis to find boundaries

### 2.1. Start from behavior rather than technical layers

Suppose the system has an ordering workflow:

1. The customer adds products to an order.
2. The system checks order rules and stock reservation availability.
3. The customer pays; the system records the payment result.
4. The order transitions to the confirmed state once the required conditions are satisfied.
5. The system sends an email and updates reports.

If you split modules into `controllers`, `services`, and `repositories` at the module level, a small change to orders will cut across multiple technical modules and create cross-dependencies. A more useful approach is to identify **business capabilities that have their own language, rules, and lifecycle**.

```mermaid
flowchart TB
    Customer[Customer confirms purchase] --> Orders[orders: order lifecycle]
    Orders -->|Request stock reservation via API| Inventory[inventory: inventory]
    Orders -->|Coordinate payment per design| Payments[payments: payment transactions]
    Orders -->|OrderConfirmed event| Notifications[notifications: send notifications]
    Orders -->|OrderConfirmed event| Reporting[reporting: sales metrics]
```

The diagram above is an illustrative design option and does not prescribe a single synchronous flow for every system. Depending on product requirements, payment may be confirmed via a callback and the order workflow may be a state machine spanning multiple transactions.

### 2.2. Five questions to determine ownership

For each concept such as `Order`, `StockReservation`, or `Payment`, answer:

**1. Who has the authority to decide valid states?**

If the rule for transitioning from `DRAFT` to `CONFIRMED` belongs to the order domain, `orders` must own the confirmation behavior. The email-sending module should not mutate the order status on its own upon receiving an event.

**2. Who is responsible for upholding business invariants?**

For example, preventing a reservation from exceeding the available stock quantity is an invariant of `inventory`. If the `orders` module directly modifies the `available_quantity` column, inventory rules become scattered and difficult to control.

**3. Does data change together for the same reason, or is it only accessed together by coincidence?**

An order and its order items usually change within the same lifecycle. An email delivery record has an independent lifecycle: it may be retried multiple times after the order has been confirmed. That is a sign it should have its own boundary.

**4. If an internal rule changes, who actually needs to know?**

Changing the available stock calculation formula should not require modifying `notifications`. If changing the internal structure of an order entity forces changes across multiple listeners, the contract is exposing too many details.

**5. Does another module need to request a decision, or does it only need to know something has happened?**

If an immediate answer is required: use the public API of the module that owns the behavior. If it only needs to react to something that has already happened: consider an application event. This distinction is the basis for choosing the communication point.

### 2.3. Create an ownership table before writing code

| Module | Owns | API it may expose | Events it may publish | What other modules should not do on their own |
| --- | --- | --- | --- | --- |
| `orders` | Orders, line items, states, and confirmation rules | `OrderOperations` | `OrderConfirmed`, `OrderCancelled` | Directly update `OrderRepository` |
| `inventory` | Stock and reservations | `InventoryOperations` | `StockReserved`, `StockReservationExpired` | Directly modify stock or reservation tables |
| `payments` | Payment instructions, results, and refunds | `PaymentOperations` | `PaymentCaptured`, `PaymentFailed` | Modify payment status in the DB |
| `notifications` | Content templates, delivery history, and notification delivery results | May not need a cross-module API | `NotificationDelivered` if another party genuinely needs to know | Directly read order entities or mutate orders |
| `reporting` | Projections, read models, and reporting metrics | Report query API | Events only when the business genuinely requires them | Directly write source business data |

These API and event names are examples only. Do not create all of them unless there is an actual need. The value of the table lies in establishing **final decision-making authority** over each behavior and data change.

## 3. Distinguishing business boundaries, Java packages, and transactions

These three concepts are related but not equivalent:

- **Business boundary:** who governs the rules, data, and business outcomes.
- **Source code boundary:** which classes, interfaces, or events are allowed to be referenced from another module.
- **Transaction boundary:** the set of data operations that must commit or roll back together.

In a modular monolith, a single transaction can span public API calls across two modules when sharing the same transaction manager; that does not erase their boundaries of responsibility. Conversely, two modules participating in the same transaction is no reason for them to access each other's internal repositories.

| Scenario | Boundary decision to clarify |
| --- | --- |
| Order confirmation must guarantee that part of the stock has been reserved | Which module owns stock reservation, and which call/transaction upholds the invariant? |
| Sending an email may fail after the order is already valid | `notifications` owns its own retry logic and delivery status |
| Payment returns a result via a callback from the payment gateway | `payments` owns the payment result; `orders` coordinates state via a clear contract |
| Reports are updated a few seconds later | `reporting` can update its read model from events, accepting eventual consistency |

If multiple tasks must succeed together before returning a result, consistency and transactions need careful analysis. Turning every step into an asynchronous listener could lead to confirming an order while stock reservation has not succeeded. Conversely, sending a notification does not need to prolong the order confirmation transaction.

## 4. Expressing boundaries with Spring Modulith structure

### 4.1. Application modules by business package

Spring Modulith typically recognizes **direct sub-packages** of the root application package as application modules by default. For an application `com.example.shop`, the organization might look like this:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderOperations.java           # API of orders
│   ├── OrderManagement.java           # internal implementation / bean
│   ├── events
│   │   ├── package-info.java          # named interface: events
│   │   ├── OrderConfirmed.java
│   │   └── OrderCancelled.java
│   └── internal
│       ├── Order.java
│       └── OrderRepository.java
├── inventory
│   ├── InventoryOperations.java       # API of inventory
│   └── internal
│       ├── Reservation.java
│       └── ReservationRepository.java
├── notifications
│   ├── package-info.java
│   └── internal
│       ├── OrderNotificationListener.java
│       └── DeliveryAttemptRepository.java
└── reporting
    └── internal
        └── OrderReportingListener.java
```

Comments in the diagram explain the file roles. To protect boundaries more strictly, concrete implementations of `orders` such as `OrderManagement` should be placed inside `orders.internal` rather than the API package; that way, another module only sees the public contract designed for use. The complete structure can be adapted to the actual context.

For example, `OrderOperations` is an API in the root `orders` package:

```java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderOperations {
    void confirm(UUID orderId);
}
```

Classes inside `orders.internal` implement the interface, enforce rules, and access the repository of **`orders` itself**. Other modules do not need to know whether `OrderRepository` works with JPA, JDBC, or another persistence mechanism.

### 4.2. Exposed API and internal parts

By default convention, types in the module's root package can be part of its public API; sub-packages are considered internal, except those exposed via a **named interface**. Therefore, categorize them intentionally:

| Location | Purpose | Should other modules depend on it? |
| --- | --- | --- |
| `orders.OrderOperations` | Public contract to request behavior | Yes, if the feature requires it |
| `orders.events.OrderConfirmed` | Event contract exposed via a named interface | Yes, through `orders::events` |
| `orders.internal.OrderRepository` | Persistence detail | No |
| `orders.internal.Order` | Internal model/aggregate | No |
| `orders.internal.OrderPolicy` | Internal business rule | No |

Java's `public` modifier is only an access level in the programming language. A `public` class in `orders.internal` can still be an **API disallowed from cross-module usage** under the Spring Modulith architectural model.

### 4.3. Exposing event contracts with `@NamedInterface`

Suppose `notifications` needs to receive the order-confirmed event. `orders` exposes the package containing the event as a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

```java
// orders/events/OrderConfirmed.java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {
}
```

The named interface `events` has the full name **`orders::events`** when used in dependency declarations. Events here serve as contracts between modules, so they need clear naming, stable data types, and no dependencies on internal entities.

`notifications` can declare its allowed dependencies:

```java
// notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.notifications;
```

This states that `notifications` is allowed to depend on the `events` named interface of `orders`; it does **not** grant access to `orders.internal`. When a module needs another public contract, that dependency must be designed or declared intentionally instead of opening up all internal details.

### 4.4. Verifying boundaries with the module model

Spring Modulith provides an API to build the module model and verify architectural constraints:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

Based on the module structure and configuration, verification can detect invalid dependency types, such as references to internal components or cyclic relationships between modules. It also helps catch violations of `allowedDependencies` declarations. This is a check of **source code relationships**; it does not by itself prove that transactions or retries operate properly in business terms.

## 5. Defining communication boundaries: direct API or event?

Once you know which module owns a behavior, determine the **communication point** between the two modules. There is no "the more events the better" rule; the choice must be grounded in business meaning and consistency requirements.

| Question | Direct API/module call | Publish an application event |
| --- | --- | --- |
| Does the caller need the result immediately? | Usually appropriate | Usually inappropriate if the listener is post-commit/asynchronous |
| Is an immediate pass/fail decision needed within the processing flow? | Can clearly express results/exceptions | Requires an asynchronous workflow with its own state and feedback |
| Does the receiver only need to know what happened? | May create unnecessary coupling | Appropriate |
| Are multiple parties reacting independently? | Caller must know each party or an orchestrator | One event can have multiple listeners |
| Can processing happen after commit? | Not necessarily | `@TransactionalEventListener` or `@ApplicationModuleListener` are candidates |
| Are retries needed when the receiver hits transient errors? | Depends on the call and retry mechanism | Can be combined with the event publication registry and idempotency |

### 5.1. Example requiring a synchronous result

If an order cannot be confirmed unless enough stock has been reserved, the `orders` module can ask `inventory` to execute `reserve(...)` through its exposed API:

```java
public interface InventoryOperations {
    ReservationResult reserve(UUID orderId, UUID productId, int quantity);
}
```

`InventoryOperations` and `ReservationResult` are public types of the `inventory` module in the example. Deciding whether a reservation succeeds must belong to `inventory`. `orders` simply relies on the returned result to proceed or reject the order.

Choosing a synchronous call does not automatically guarantee data consistency: you must determine the appropriate transaction, locking/update contention handling, isolation level, and failure rules. If coordinating multiple resources or external services, a local transaction may not suffice; in that case, a multi-step workflow with intermediate states may be required.

### 5.2. Example that only needs to announce what happened

After an order is validly confirmed, `orders` can publish `OrderConfirmed`. Interested modules decide on their own what to do:

```java
// In the application service of orders (illustrative snippet)
@Transactional
public void confirm(UUID orderId) {
    var order = repository.findById(orderId).orElseThrow();
    order.confirm();

    events.publishEvent(new OrderConfirmed(
        UUID.randomUUID(), orderId, Instant.now()
    ));
}
```

Here `events` is an injected `ApplicationEventPublisher`; `repository` and `order` belong to `orders`'s internals. Listeners in `notifications` must not directly call `repository` or reference `Order` to do their job.

```java
// notifications/internal/OrderNotificationListener.java
@Component
class OrderNotificationListener {

    private final NotificationService service;

    OrderNotificationListener(NotificationService service) {
        this.service = service;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        service.sendOrderConfirmed(event.eventId(), event.orderId());
    }
}
```

The example uses `@ApplicationModuleListener` to express an asynchronous listener that runs after commit and in its own transaction according to Spring Modulith semantics. A real project must provide the corresponding dependencies, imports, and async/transaction configuration. `NotificationService` must be defined inside `notifications` so it does not create a reverse dependency back to `orders`.

```mermaid
sequenceDiagram
    participant Customer as Customer
    participant Orders as orders
    participant Inventory as inventory
    participant DB as Transaction / database
    participant Notice as notifications

    Customer->>Orders: confirm(orderId)
    Orders->>Inventory: reserve(...) via public API
    Inventory-->>Orders: ReservationResult
    alt Stock reservation succeeded
        Orders->>DB: Update order
        Orders->>Orders: publish OrderConfirmed
        DB-->>Orders: Commit succeeded
        Orders-->>Customer: Order confirmed
        Orders-->>Notice: Deliver event after commit
        Notice->>Notice: Send notification
    else Unable to reserve stock
        Orders-->>Customer: Reject or ask to modify order
    end
```

The diagram intentionally separates the responsibility of deciding confirmation conditions from post-commit work. The actual order may differ if payment or stock reservation occurs across a multi-transaction workflow; the principle remains that the email-sending listener must not determine order validity.

## 6. Designing event contracts that respect boundaries

### 6.1. Which module owns the event?

The module that **publishes and owns the business fact** is normally where the event is defined. `OrderConfirmed` belongs to `orders` because only `orders` has the authority to determine when an order is confirmed. If `notifications` defines `SendOrderConfirmationRequested` and asks `orders` to publish it in an email-specific internal format, the dependency direction can become inverted and the publisher has to know too much about how it is consumed.

An event contract should have:

- **A name describing what happened:** `OrderConfirmed`, `StockReserved`, `PaymentCaptured`.
- **Business identifier:** `orderId`, `reservationId`, or `paymentId` depending on context.
- **Event identifier:** `eventId` if deduplication and replay handling are needed.
- **Business timestamp:** `occurredAt` if auditing or ordering evaluation is needed.
- **Minimum necessary data:** only the fields consumers genuinely need, without copying the entire entity.

There is no single mandatory schema for all events; the fields above are suggestions to pick from according to specific requirements.

### 6.2. Do not let events leak the internal model

**Design prone to coupling:**

```java
// Illustration of what to avoid in a cross-module API
public record OrderConfirmed(OrderJpaEntity order) {
}
```

Listeners may accidentally rely on lazy associations, persistence metadata, or fields that `orders` will change in the future. An entity can also mutate after the event is published, making the event's meaning unstable.

**Design that reduces coupling:**

```java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {
}
```

If the receiving module needs additional information to compose an email, consider adding an **explicitly published business data snapshot** in the event (for instance, `customerEmail` if permitted) or providing an appropriate public read API. Do not force the receiving module to read `orders`'s internal tables. Adding fields to the payload must balance privacy, payload size, stability, and backward lookup capabilities.

### 6.3. Contracts must remain stable over time

Changing an event's content can affect every listener even though the publisher never calls them directly. Therefore, when modifying a contract, evaluate:

1. Which listeners depend on the event's name and fields?
2. Does this change the **meaning** of "confirmed", or only add data?
3. Could incomplete publications or persisted events hold the old representation?
4. If externalized to a broker, how do consumers and other systems handle schema versions?
5. Should a new event be published, or can the existing contract be extended without breaking compatibility?

In an internal application, updating source code simultaneously may be simpler than in a multi-service environment, yet persisted events retained for recovery can still impose data compatibility requirements.

## 7. Boundaries from the perspective of transactions, retries, and recoverability

### 7.1. Post-commit events protect business semantics

A standard `@EventListener` is invoked synchronously at the moment the event is published by default. If invoked inside a transaction, the listener can run **before the transaction commits**. When a listener sends an email or makes an external HTTP call, that side effect does not automatically roll back alongside the database transaction.

For events that should only take effect after the business transaction commits, consider `@TransactionalEventListener(phase = AFTER_COMMIT)` or `@ApplicationModuleListener`. The latter helps organize asynchronous inter-module communication with Spring Modulith semantics. They are well suited for tasks that can complete after the main call returns.

However, running after commit only addresses **timing**. It does not guarantee the listener will always succeed and cannot prevent system failures after the source data has already committed.

### 7.2. The publication registry tracks processing responsibility

When you need to track events delivered to transactional listeners, Spring Modulith provides the **event publication registry**. When configured with an appropriate persistence backend, the registry records incomplete publications and completion status per listener.

For example, the same `OrderConfirmed` event has two listeners:

| Publication | Receiving module | Hypothetical status |
| --- | --- | --- |
| Event E → notification listener | `notifications` | Completed |
| Event E → reporting listener | `reporting` | Incomplete due to transient error |

`reporting` failing must not alter `orders`'s ownership of the confirmed outcome. `reporting` is responsible for its metrics, retry behavior, and the consistency of the projections it manages. Depending on configuration, the registry supports inspecting and resuming incomplete publications; you should not assume automatic replay is configured merely because the application uses Spring Modulith.

### 7.3. Each receiving module must control duplicate processing

A listener may have successfully sent a request to an external system but failed before the publication was marked completed. Upon retry, the listener may receive the same event again. Therefore, **idempotency** must be designed within the receiving module's scope of responsibility.

One illustration for `notifications`:

```text
on OrderConfirmed(eventId, orderId):
    if eventId has already been processed successfully:
        return
    record or claim processing ownership for eventId using a concurrency-safe mechanism
    send notification, preferring an idempotency key if supported by the provider
    persist the success outcome in data owned by notifications
```

This pseudocode intentionally avoids choosing a single fixed transaction strategy. Whether to record the marker before or after calling the email provider, and how to handle locks and retries, depends on the guarantees of the external system; **simply checking first and then sending** is not enough to protect against two concurrent listeners. What matters at the boundary level is that the table/marker tracking processed events belongs to `notifications`, not inside `orders`'s repository.

### 7.4. When does a boundary require a dedicated workflow?

If a business process spans multiple transactions or external systems—such as "only complete the order after the payment provider confirms success"—events alone do not replace a state machine, timeouts, compensation, or retry policies.

In that case, you need to identify the module that **orchestrates workflow state** and the contracts between steps. For example, `orders` owns the `AWAITING_PAYMENT`, `CONFIRMED`, and `CANCELLED` states; `payments` owns payment transaction state and publishes `PaymentCaptured`. A listener in `orders` can react to advance the state machine, while explicitly handling duplicates, late-arriving events, and state transition conditions. This is a necessary business decision that cannot be solved merely by switching from method calls to events.

## 8. Verifying boundaries before scaling the system

### 8.1. Criteria for evaluating whether boundaries are sound

Sound boundaries typically exhibit the following signs:

| Symptom | Boundary problem | Direction for adjustment |
| --- | --- | --- |
| Changing an order rule requires editing multiple modules | Business logic is scattered | Consolidate decisions in the owning module and expose a stable contract |
| A listener imports `orders.internal.*` | Internal code leakage | Use an event payload or a public API/named interface |
| Two modules update the same table without clear ownership | Easy to break invariants and hard to trace | Assign write ownership to one module; others interact via contracts |
| `orders` calls `notifications`, and `notifications` calls back into `orders.internal` | Cyclic dependency or overly tight coupling | Reverse or decouple communication direction, expose proper contracts, separate post-commit work |
| Every received event forces the module to update inside the source transaction immediately | Immediate invariants and eventual consistency are not distinguished | Review synchronization points and decision-making ownership |
| An event contains many entities and ad-hoc fields | Contract depends on internal data structures | Design events around business facts and consumer needs |
| A listener failure leaves no visibility into what needs reprocessing | Lack of publication observability and recovery strategy | Use an appropriate registry/backend, logging, retries, and idempotency |

### 8.2. Verification across three layers

**Layer 1 — Structural verification:** Use `ApplicationModules.of(...).verify()` to detect source code dependencies that violate boundaries or form cycles based on the module configuration.

**Layer 2 — Behavioral verification:** Test valid order placement, insufficient stock, transaction rollback, and post-commit events. Confirm which module makes decisions and which modules only react.

**Layer 3 — Operational verification:** Simulate listener failures, incomplete publications, retries, and duplicate event deliveries. Confirm that side effects are contained within the owning module and that operators can observe failures.

`@ApplicationModuleTest` is a useful tool for testing individual modules with an appropriately scoped context. Transaction and failure recovery tests still need to be designed against the actual backend and infrastructure, since structural verification alone does not catch runtime business defects.

## 9. Common anti-patterns when splitting modules

### 9.1. Splitting modules by technical layer

```text
controllers/
services/
repositories/
events/
```

If each directory above becomes an application-wide module, every business flow cuts across multiple technical modules and it becomes unclear who owns the data. Organizing by `orders`, `inventory`, `payments`, and `notifications` keeps controllers, services, and repositories grouped with their related business domain.

### 9.2. Using events as ownerless commands

An event named `PleaseSendEmail` published by `orders` forces `orders` to know about the email delivery solution. If the requirement is simply "the order is confirmed", an `OrderConfirmed` event represents a fact owned by `orders`, while `notifications` decides the notification policy on its own. However, in a system with an explicit command model, an **email-sending request** can still be a valid contract if workflow ownership and the receiving party are clearly defined; the issue is defining meaning and ownership, not merely naming.

### 9.3. Letting multiple modules write to a shared entity

If `reporting` modifies the `Order` object to mark that revenue has been counted, reporting begins to indirectly govern order state. A safer approach is for `reporting` to store processed markers in its own data, or request a state change through `orders`'s public business API if that is genuinely an order-level decision.

### 9.4. Over-splitting modules until everything is events

If every minor calculation becomes its own module and modules only communicate via events, tracing execution flows and guaranteeing consistency can become harder. Boundaries should correspond to **genuine business autonomy**, not a fixed class-to-module ratio. A single module may contain multiple internal packages and services serving one coherent set of rules.

### 9.5. Treating a shared kernel as a dumping ground

A `shared` package containing entities, repositories, and business utilities from all modules creates hidden coupling and erodes ownership. Share only types that are genuinely stable and carry no independent business decisions; inter-module contracts should be exposed by the module that owns them, backed by architectural dependency verification.

## 10. Hands-on exercise: defining boundaries

**Context:** An e-commerce platform needs to add a feature that sends a notification when an order has been paid successfully. Currently, `OrderService` directly calls `EmailService`, `ReportService`, and updates the `payments` table. When the email provider goes down, the order confirmation transaction fails.

**Requirement:** Redesign the boundaries with Spring Modulith so that an email-sending failure does not wipe out committed payment/order results, while also enabling inspection and reprocessing of failed notifications.

**Step 1 — Identify ownership.** `payments` manages payments and announces payment outcomes; `orders` manages order state; `notifications` manages email delivery; `reporting` manages metrics. Determine who has authority to mutate each state.

**Step 2 — Map the dependency flow.** Which synchronous APIs are genuinely needed when deciding order state? Which events simply represent things that have already happened? Compare `PaymentCaptured` and `OrderConfirmed`, and avoid using the two events interchangeably if they carry different business meanings.

**Step 3 — Define contracts.** Place events in their owning module, use immutable payloads, and do not return JPA entities. If imports from other modules are needed, expose an appropriate named interface.

**Step 4 — Separate post-commit work.** `notifications` and `reporting` process committed outcomes. Consider `@ApplicationModuleListener` for asynchronous work, along with appropriate transaction and infrastructure configuration.

**Step 5 — Design failure handling and retries.** Each receiving module stores processing state that it owns. When incomplete publications need tracking, configure the event publication registry with an appropriate backend; build idempotency for duplicate events.

**Step 6 — Verify.** Run module dependency verification, test source transaction rollback, simulate an email provider outage, and replay the same event. Observe that orders and payments still obey business rules while notifications are processed independently.

### Sample decision table

| Question | Reference decision |
| --- | --- |
| Who publishes `PaymentCaptured`? | `payments`, when a transaction is recorded as successful according to its rules |
| Who decides the order transitions to `CONFIRMED`? | `orders`, based on the payment outcome and order conditions |
| Who publishes `OrderConfirmed`? | `orders`, when the valid confirmed state is established |
| Who sends the email? | `notifications`, upon receiving the appropriate business contract |
| Who updates reports? | `reporting`, within its own projection data |
| Who controls resending the email? | `notifications`, coordinating an appropriate registry/retry mechanism and idempotency protection |

In this exercise, you must clearly choose the **state transition condition**: you can use a direct API or an event-reactive workflow with a state machine if the payment flow is asynchronous. There is no requirement to turn every interaction into an event; the goal is to make responsibilities and communication contracts explicit and verifiable.

## 11. Checklist before locking in a boundary

- [ ] Each module has a business responsibility describable in a few sentences.
- [ ] Every data type and key invariant has a clearly defined owning module.
- [ ] APIs requiring an immediate result are distinguished from events that only announce what happened.
- [ ] Internal classes do not become cross-module dependencies.
- [ ] Event contracts are exposed by the module owning the business fact, contain sufficient data, and avoid leaking entities.
- [ ] Work that must complete within the same transaction is separated from post-commit tasks.
- [ ] Listeners own their own data, retries, duplicate handling, and observability as needed.
- [ ] `@NamedInterface`/`allowedDependencies` are used intentionally to declare allowed dependencies.
- [ ] The Spring Modulith module model can be verified; business and failure scenarios have appropriate tests.

Once these questions are answered, application events become a communication channel with clear meaning: **the publisher announces a fact it owns, and receiving modules react within their own scope of responsibility**. Those boundaries form the foundation for post-commit processing, event publication tracking, retries, and reliable observability in Spring Modulith.
