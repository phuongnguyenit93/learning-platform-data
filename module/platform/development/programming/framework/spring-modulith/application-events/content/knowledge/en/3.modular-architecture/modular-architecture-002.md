# Separating Responsibilities by Module in Spring Modulith

An application can have many packages and services and still be hard to maintain if every part reads the same entities, modifies the same database tables, or calls each other in cycles. **Separating responsibilities by module** means clearly defining *who owns which rules, who is permitted to modify which data, and what contract the rest of the system uses to interact with that responsibility*.

In Spring Modulith, this division helps build a **modular monolith**: business modules run together in a single Spring Boot application, yet maintain internal boundaries clear enough to develop, test, and evolve relatively independently. In particular, **application events** allow a module to publish notifications about a business fact that has occurred, so interested modules can react on their own without the publisher depending directly on their implementations.

This lesson focuses on decisions around **defining responsibilities**; event publishers, listeners, post-commit processing, the registry, and retries are placed in the context of designing module boundaries.

## 1. What does "module responsibility" mean?

A module is more than just a Java directory. A module with well-defined responsibility typically has three components:

1. **Business capability:** the module serves a specific business need, such as ordering, inventory management, or billing.
2. **Owned rules and state:** the module decides when business operations are valid and manages the data needed to make those decisions.
3. **Interaction contract:** the module exposes a small API or stable events for other parts to use, hiding its internal implementation.

For example, the `orders` module can be responsible for creating orders, checking order status, and enforcing cancellation rules. The `inventory` module is responsible for calculating available stock and deciding whether stock can be reserved. Both may share the same physical database, but **that does not mean they should share ownership of every table, repository, or entity**.

### Modules by business capability vs. packages by layer

A technical-layer split typically looks like this:

```text
com.example.shop
├── controllers
│   ├── OrderController.java
│   └── InventoryController.java
├── services
│   ├── OrderService.java
│   └── InventoryService.java
├── repositories
│   ├── OrderRepository.java
│   └── InventoryRepository.java
└── entities
    ├── Order.java
    └── Stock.java
```

Classes that execute the same business capability sit in distant packages. Determining "who is allowed to modify `Order`?" becomes harder, and a single `services` package tends to accumulate ever more dependencies.

In a modular monolith, prefer grouping by business capability:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── Orders.java                   # Public API
│   ├── PlaceOrder.java               # Public command
│   ├── OrderPlaced.java              # Public event
│   └── internal
│       ├── DefaultOrders.java        # Use case implementation
│       ├── Order.java                # Internal domain model
│       └── OrderRepository.java      # Internal persistence
├── inventory
│   ├── InventoryOperations.java      # Public API
│   └── internal
│       ├── Stock.java
│       └── StockRepository.java
├── billing
│   └── internal
│       ├── IssueInvoiceOnOrderPlaced.java
│       └── InvoiceRepository.java
└── notifications
    └── internal
        └── SendConfirmationOnOrderPlaced.java
```

By default, Spring Modulith detects direct packages beneath the application package as **application modules**. In the structure above, `orders`, `inventory`, `billing`, and `notifications` are modules; contents under `internal` are treated as implementation details under default boundary rules.

**Note:** A module-based architecture can still use controllers, services, repositories, and entities *inside each module*. We change the primary organizing unit from "technical class type" to "business capability."

## 2. Determine boundaries from business logic, not table names

A practical approach is to start with use cases and ask:

- Who has the authority to decide whether this business condition is true or false?
- Which state has a **single owner** responsible for enforcing consistency?
- When this rule needs to change, which parts must the team edit?
- Which parts **must return an immediate result**, and which parts can be processed afterward?
- If a downstream task fails, must the originating business operation also fail?

Consider an e-commerce application:

| Module | Owned responsibility | Example invariants | Should not own |
| --- | --- | --- | --- |
| `orders` | Order lifecycle, creating/canceling orders, order status | Delivered orders cannot be canceled via the standard workflow | Physical inventory counts, sending emails, issuing invoices |
| `inventory` | Available stock, reserving/releasing items | Cannot reserve more quantity than available stock | Order cancellation rules, email templates |
| `billing` | Invoices, recording billing documents | An order has invoices matching invoicing rules | Directly modifying order status |
| `notifications` | Notification channels and delivery history | Do not send duplicate notifications already completed | Deciding whether placing an order succeeded |

When a use case spans multiple responsibilities, **do not lump everything into one module by default**. Instead, identify the coordinating module and how the modules exchange results.

For example: a customer places an order and stock must be reserved before returning success. `orders` coordinates the request and calls the `inventory` API to get the reservation outcome. After the order is successfully recorded, `orders` can publish `OrderPlaced` for `billing` and `notifications` to handle follow-up work.

### A module can have multiple use cases

You do not need to create a new module for every HTTP endpoint. "Create order," "change shipping address," and "cancel order" can all belong to `orders` because they work on order state and lifecycle rules. Conversely, "issue invoice" has its own data model and rules, so it belongs to `billing`.

Module size should not be decided solely by class count. **Internal business cohesion** and **external coupling** matter more.

## 3. Identify the data owner and modification rights

Suppose the `billing` module receives an order-placed event. An easy but dangerous shortcut is injecting `OrderRepository` from `orders.internal`, loading `Order`, and directly changing the order status to mark invoicing complete.

That blurs ownership: `billing` inadvertently dictates order lifecycle rules, while `orders` loses control over updates to its own data.

A better organization:

- `orders` is the sole place that enforces rules and changes **order status**.
- `billing` stores and changes the **invoice status** it owns.
- If `orders` needs to know that an invoice was issued, `billing` publishes `InvoiceIssued`; `orders` decides the appropriate reaction according to its own rules.
- If another module needs order details, use a **public read API** or a snapshot included in the event; never sneak reads through an internal repository.

Tables for two modules can be deployed in the same database and the same JVM. **Ownership boundaries are business and source-code boundaries**, not necessarily server boundaries. Giving each module its own schema is merely an enforcement strategy, not a mandatory Spring Modulith requirement.

### Data access permission matrix

| Data | Read | Modify |
| --- | --- | --- |
| Orders | `orders`; other modules via public API/events as needed | Only logic owned by `orders` |
| Stock quantities | `inventory`; other modules via exposed API | Only logic owned by `inventory` |
| Invoices | `billing`; other modules via API/events | Only logic owned by `billing` |
| Notification history | `notifications`; other modules via API if needed | Only logic owned by `notifications` |

This is an **architectural convention** that must be enforced through encapsulation, dependency checks, and reviews; Spring Modulith cannot automatically infer table ownership from business semantics.

## 4. Design a small public API and internal implementation

In Spring Modulith's default package model:

- Types in the **module's root package** (e.g., `com.example.shop.orders`) form the public API allowed to be referenced by other modules.
- Types in **subpackages** such as `com.example.shop.orders.internal` are considered internal implementation unless intentionally exposed with a mechanism like `@NamedInterface`.
- A module should not import another module's internal classes even when Java's `public` modifier would allow it at compile time.

Example contract for placing an order:

```java
// com.example.shop.orders.PlaceOrder
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrder(UUID customerId, String sku, int quantity) {
    public PlaceOrder {
        if (customerId == null || sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }
    }
}
```

```java
// com.example.shop.orders.Orders
package com.example.shop.orders;

import java.util.UUID;

public interface Orders {
    UUID place(PlaceOrder command);
}
```

External modules see the `Orders` interface and `PlaceOrder` DTO without needing to know about the `Order` domain entity or how the repository stores data.

The implementation is placed under the internal namespace:

```java
// com.example.shop.orders.internal.DefaultOrders
package com.example.shop.orders.internal;

import com.example.shop.orders.Orders;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.PlaceOrder;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrders implements Orders {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;

    DefaultOrders(OrderRepository repository, ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public UUID place(PlaceOrder command) {
        // Order and OrderRepository belong to the orders module, are not public,
        // and must be implemented according to the actual data model.
        Order order = Order.place(
            command.customerId(),
            command.sku(),
            command.quantity()
        );

        repository.save(order);

        publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.id(),
            Instant.now()
        ));

        return order.id();
    }
}
```

This snippet illustrates class organization: `Order` and `OrderRepository` are **hypothetical** domain/persistence components of the module and must be implemented in a real project. Illustrative snippets are not standalone runnable projects.

Placing the `Orders` interface in the root package creates a clear entry point; placing `DefaultOrders` and the repository under `internal` hides implementation decisions. Spring Modulith can check whether other modules illicitly import internal types.

### Do not expose entire entities just for "reuse convenience"

If `Orders.place(...)` returns an `Order` with JPA relationships and public setters, callers may start depending on persistence details and mutating state unexpectedly. Small, stable return values like `UUID` or `OrderResult` generally protect boundaries better.

The wider the public API, the more call sites you must evaluate when making changes.

## 5. Distribute responsibilities with Commands and Events

When a module needs to coordinate with another module, choose the style based on the **semantics** and **consistency guarantees** of the business flow.

A **Command** is a request to perform an action, with an accountable recipient that may reject it. An **Event** is a fact that has already happened, observable by multiple parties without the publisher needing to know the listeners.

| Scenario | Communication style | Why |
| --- | --- | --- |
| `orders` needs to know whether stock can be reserved before confirming an order | Call API/command `inventory.reserve(...)` | Must have the result to decide success |
| `orders` has created an order and other modules want to know | Publish event `OrderPlaced` | This is a fact owned by `orders` |
| `billing` wants to trigger notifications after an invoice is issued | Publish event `InvoiceIssued` | `billing` does not need to know the list of notification channels |
| Customer requests to cancel an order | Command `CancelOrder` | Must validate permissions and state |
| A module needs to query current order status | Public query API `Orders.find(...)` | This reads current state, not an action or event |

**Not all cross-module communication should be events.** Forcing a command that requires a response into an asynchronous event often causes the API to report success prematurely or requires building complicated waiting mechanisms.

Conversely, if `orders` calls `BillingService`, `EmailService`, and `AnalyticsService` directly every time an order is saved, the ordering module is forced to know about secondary workflows. Events eliminate that dependency.

### Relationship diagram

```mermaid
flowchart LR
    C["HTTP / PlaceOrder"] --> O["orders<br/>Owns order status"]
    O -->|"ReserveStock command<br/>needs result"| I["inventory<br/>Owns stock"]
    O -->|"OrderPlaced event"| B["billing<br/>Owns invoices"]
    O -->|"OrderPlaced event"| N["notifications<br/>Owns sending notifications"]
```

The arrows above represent **interaction flows**. In terms of source-code dependencies, listeners in `billing` and `notifications` need to know the public `OrderPlaced` type owned by `orders`. `orders` does not need to import those listeners.

## 6. Public events: the contract between publisher and subscribers

An event should contain a **specific business fact**, use a past-tense name, and carry an appropriate amount of data.

```java
// com.example.shop.orders.OrderPlaced
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
```

This is an event in the public API package of `orders`. `eventId` supports tracing/message-level idempotency; `orderId` is the business key; `occurredAt` records when the event occurred.

Distinguish three kinds of data:

1. **Identity:** who/which entity changed, e.g., `orderId`.
2. **Essential snapshot:** attributes meaningful at the moment the event occurred, if listeners need them and should not look up mutable current state.
3. **Internal details:** JPA entities, repositories, mutable aggregate structures, implementation-only fields; never put these in public events.

An event containing only `orderId` is not automatically the best choice in every system. If consumers need the price **at the time the order was placed**, querying the current order days later might return updated prices or information. In such cases, consider including an agreed-upon data snapshot in the event and managing its schema accordingly.

Avoid naming an event `SendEmailEvent` if all you really want is to command sending an email. A name like `OrderPlaced` expresses a fact that multiple subscribers can interpret independently.

### Publisher decoupled from listeners

`DefaultOrders` only calls:

```java
publisher.publishEvent(new OrderPlaced(
    UUID.randomUUID(),
    order.id(),
    Instant.now()
));
```

Do not inject `BillingService` or `NotificationService` just to dispatch downstream work. When adding a new subscriber, the `orders` module generally does not need to change.

Keep in mind that `publishEvent` **dispatches an in-process Spring application event**; by default it neither sends a message over Kafka/RabbitMQ nor proves that the transaction has committed.

## 7. Listeners belong in the module that owns the task

The `notifications` module receives and handles the relevant event on its own:

```java
// com.example.shop.notifications.internal.SendConfirmationOnOrderPlaced
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SendConfirmationOnOrderPlaced {

    private final NotificationService notificationService;

    SendConfirmationOnOrderPlaced(NotificationService notificationService) {
        this.notificationService = notificationService;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notificationService.sendOrderConfirmationOnce(
            event.eventId(),
            event.orderId()
        );
    }
}
```

Here, `NotificationService` is an **internal** service of the notifications module; `sendOrderConfirmationOnce` is an implementation contract responsible for preventing duplicate sends. When delivering to external email providers or external APIs, add appropriate state tracking or idempotency keys.

Similarly, the `billing` module can write another listener for the same `OrderPlaced` event to create an invoice, without `notifications` needing to know `billing` exists.

**Ownership rule:** whichever module owns a listener owns **the rules and side effects of that listener**. Email-sending code lives in `notifications`; invoice-generation code lives in `billing`; the publisher only emits the `OrderPlaced` fact.

### Choosing the right event timing

| Spring mechanism | Typical behavior | When appropriate |
| --- | --- | --- |
| `@EventListener` | Usually synchronous at `publishEvent` time; may share the transaction and affect the publisher on exception | Simple internal handling requiring synchronous execution |
| `@TransactionalEventListener` | By default reacts after successful commit of the current transaction | Performing side effects only after source data is committed |
| `@ApplicationModuleListener` | Combines post-commit listening, asynchronous execution, and running in a new transaction | Cross-module tasks that can finish after the main operation |

With `@TransactionalEventListener`, events published outside a transaction do not trigger the listener unless `fallbackExecution` is configured. With `@ApplicationModuleListener`, ensure appropriate async and transaction infrastructure is configured for your application.

In the order placement example: slow or failed email delivery **should not roll back** an already committed order. `@ApplicationModuleListener` is typically a good fit. However, if reserving stock is mandatory **before** confirming the order, have `inventory` handle a command and return a result immediately, or manage an asynchronous workflow with an order status such as `PENDING_STOCK`.

## 8. Transactions: strong consistency inside a module, eventual consistency across modules

A module should protect invariants **on the data it owns** within an appropriate transaction. When other modules react after commit, you cannot casually treat the entire chain of tasks as a single atomic transaction.

Example:

```mermaid
sequenceDiagram
    actor Customer as Customer
    participant Orders as orders
    participant DB as Database
    participant Events as Spring events
    participant Billing as billing
    participant Notify as notifications

    Customer->>Orders: PlaceOrder
    Orders->>DB: Save order (orders transaction)
    Orders->>Events: publishEvent(OrderPlaced)
    Orders->>DB: Commit
    Orders-->>Customer: orderId
    par Post-commit listeners
        Events-->>Billing: OrderPlaced
        Billing->>Billing: Create invoice (separate transaction)
    and
        Events-->>Notify: OrderPlaced
        Notify->>Notify: Send confirmation
    end
```

The diagram shows **logical relationships**, and timing gaps may occur between the HTTP response and asynchronous listeners; do not interpret the arrows as strict real-time guarantees.

Consistent states can briefly coexist as follows:

- `orders`: order created and committed successfully.
- `billing`: invoice pending or being processed.
- `notifications`: email being sent or queued for retry.

This is **eventual consistency**. If the product requires all steps to finish before returning success, redesign the flow and contracts instead of defaulting to async events for everything.

### What if a listener fails?

Suppose the order committed, but connecting to the invoicing system fails. After commit, the publisher cannot "erase" the successful order transaction simply because a secondary listener failed. The `billing` module must manage retries and error states; operational flows need error visibility for recovery.

This establishes a new responsibility boundary: `orders` is responsible for the fact that the order was placed, while `billing` is responsible for reliably turning that fact into an invoice.

## 9. Improving reliability with the Event Publication Registry

Default application events are interactions within a single Java process. If the application crashes between the source transaction committing and a listener finishing, relying solely on in-memory callbacks can lose follow-up work.

Spring Modulith provides the **Event Publication Registry** to track publications for transactional event listeners. When configured with suitable persistence (such as JDBC, JPA, or MongoDB), the framework records pending publications, marks them completed upon success, and allows identifying incomplete publications that need recovery.

For separating responsibilities, the registry helps preserve independence between `orders` and `billing`: the publisher does not have to directly retry `billing` on failure; instead, event delivery can be managed through the publication infrastructure.

However, using a listener annotation alone **is not enough** to achieve durable delivery guarantees. The application must configure registry storage, the necessary schema/transactions, and policies for resubmission, monitoring, and error handling.

### Three distinct responsibilities

| Part | Responsible for |
| --- | --- |
| Event-publishing module | Publishing the event only when the business fact is valid and safeguarding the source transaction |
| Event publication infrastructure | Tracking events to be delivered to listeners, recording completion/failure states, and supporting recovery |
| Event-listening module | Executing its business logic, ensuring idempotency, and keeping errors traceable |

**Delivery durability does not replace idempotency.** A listener can finish its external task successfully yet fail before marking the publication complete; on redelivery, the event may arrive a second time.

For example, `billing` should have a unique constraint on `orderId` or an equivalent business key. The listener should treat "invoice already exists" as a safe outcome instead of creating a duplicate record.

For emails, exact-once delivery also depends on the provider and protocol: you must manage notification keys, delivery states, and accept that duplicate sends cannot always be completely eliminated if the provider does not support idempotency.

### Do not confuse application events with a message broker

- **Application events** communicate between components inside the same Spring application context.
- **Event Publication Registry** supports tracking and recovery for framework-managed publications.
- **Externalization/message brokers** send events to external systems like Kafka or RabbitMQ and require corresponding configuration and contracts.

Good module separation does not force turning every module into a microservice. Staying in the same process is often simpler; clear boundaries reduce the cost of future changes.

## 10. Verify boundaries with Spring Modulith

Encapsulation rules are effective when **verified automatically**, especially as the number of modules and developers grows.

Spring Modulith provides the `ApplicationModules` API to build the module model and check architectural constraints such as dependencies on internal packages or module dependency cycles.

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check works when the code actually follows the chosen package structure. For instance, if `billing` imports `com.example.shop.orders.internal.OrderRepository`, the module boundary check should detect the violation under default boundaries.

In addition, `@ApplicationModuleTest` can load an appropriate context for a single module during testing. For event publishing flows, `PublishedEvents` helps verify that the module emitted events of the expected type and contents:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired Orders orders;

    @Test
    void placingOrderPublishesEvent(PublishedEvents events) {
        UUID customerId = UUID.randomUUID();

        UUID orderId = orders.place(
            new PlaceOrder(customerId, "BOOK-001", 2)
        );

        assertThat(events.ofType(OrderPlaced.class)
                         .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
    }
}
```

This test example assumes the `orders` module has test persistence configured and sufficient seed data for placing an order to succeed. It verifies that **the publisher emits the right event**, not that post-commit listeners completed or that the registry can recover from a crash. To verify end-to-end reliability, write additional tests for transaction rollbacks, listener failures, retries, and idempotency.

### Testing questions you should answer

1. If a command is rejected or the `orders` transaction rolls back, is the post-commit listener prevented from firing erroneously?
2. If `notifications` or `billing` fails after commit, does the created order remain intact?
3. If the same `OrderPlaced` event is processed twice, are duplicate invoices or notifications avoided?
4. If `billing` accesses internal `orders` APIs, does the architectural test catch it?
5. If there are no listeners for an event, is the publisher's business logic still correct?
6. Is there a way to observe incomplete publications so operations knows to recover them?

These questions measure **real independence** between modules rather than just counting packages.

## 11. Step-by-step module separation in an existing system

You do not need to migrate the entire codebase to the new architecture at once. A practical workflow:

### Step 1 — Map use cases

List key business behaviors, related data objects, and where rules live—for example, `PlaceOrder`, `ReserveStock`, `IssueInvoice`, `SendConfirmation`.

### Step 2 — Assign a single owner to each rule

Who decides "delivered orders cannot be canceled"? `orders`. Who decides "whether sufficient stock is available to reserve"? `inventory`. Who decides "whether an order has a valid invoice yet"? `billing`.

If multiple modules can decide the same invariant, re-evaluate boundaries or designate a coordinating entry point.

### Step 3 — Shift dependencies to public APIs

Remove `OrderRepository` and `Order` from cross-module call sites. Expose `Orders`, `PlaceOrder`, and read DTOs or query APIs that are genuinely needed. Move implementations into internal subpackages.

### Step 4 — Move secondary tasks to events

Tasks that only need to know "an order was placed" can listen to `OrderPlaced`. Place listeners under the module that owns the side effect. Keep synchronous command calls for preconditions that must be confirmed before completing the use case.

### Step 5 — Choose transactions and recovery

Identify what shares a transaction and what runs post-commit. For critical tasks, configure the Event Publication Registry, retry/resubmit behavior, and idempotency, while designing observable failure states.

### Step 6 — Put architectural and use-case checks in CI

Use `ApplicationModules.verify()`, module tests, and key business-flow tests. Every time a cross-module dependency is added, the team should understand the contract and its impact on module lifecycles.

## 12. Common pitfalls when separating responsibilities

| Symptom | Problem | Fix |
| --- | --- | --- |
| A `common` module holds most entities and every service uses it | No clear owner for business rules | Keep models in owning modules; put only truly shared, stable value types into a small shared kernel |
| `billing` directly updates the `orders` table | Breaks the owner's invariants | Interact via public API or events so `orders` performs its own updates |
| `orders` imports `notifications.internal.EmailSender` | Coupling to another module's implementation | Publish `OrderPlaced`; let the notifications module handle it |
| Using async events for mandatory stock reservation | Reports success before the result is known | Use a command with a response or a stateful workflow |
| Using synchronous `@EventListener` for slow emails | Extends transactions and can roll back core business logic | Use post-commit/async listeners matching required guarantees |
| Event payload contains internal JPA entities | Leaks data model and risks lazy-loading errors | Use public, immutable records/DTOs |
| Assuming a listener will run only once | Duplicate side effects on retry/crash | Design idempotency and unique keys |
| No one monitors failed publications | Post-commit work stalls unnoticed | Monitor registry state, errors, and recovery procedures |
| Separate packages exist but dependencies are untested | Boundaries erode over time | Add verification checks with Spring Modulith |

## 13. Design exercise

A system has four capabilities: placing customer orders, reserving inventory, issuing invoices, and sending notifications. Answer for yourself:

1. Which module owns order status? Which module owns stock quantity rules?
2. When placing an order **must succeed only if stock reservation succeeds**, should `orders` → `inventory` communicate via a command or an event?
3. After the order commits, which module publishes `OrderPlaced`? Does the ordering module need to know the email-sending class?
4. When an event consumer fails, can order status and invoice status differ temporarily?
5. If a listener receives the same event again after a retry, how do you prevent creating two invoices?
6. If you want to add an `analytics` module to count created orders, which files in `orders` do you have to modify?

<details>
<summary>Suggested answers</summary>

1. `orders` owns orders; `inventory` owns stock.
2. Use a command or public API with a clear outcome; if asynchronous execution is mandatory, keep the order in a pending state and do not report completion immediately.
3. `orders` publishes `OrderPlaced`. `notifications` receives the event and calls its internal email sender; `orders` does not import the email-sending class.
4. Yes. Post-commit listener processing creates a separate transaction boundary; the business design must tolerate and reflect an in-progress state.
5. Use an idempotency key, such as a unique constraint on `orderId` in `billing`, along with safe duplicate handling.
6. If the `OrderPlaced` contract already provides sufficient data, you usually only need to add a listener in `analytics` and appropriate configuration/module tests; the `orders` implementation does not need to change.

</details>

## Summary

- A well-designed module **clearly owns its business rules, data, and behavior**, rather than merely grouping similarly named classes.
- Place contract types in the **public API**; keep aggregates, repositories, and implementations in **internal packages**.
- Use **synchronous commands/APIs** when the main flow needs the result to make decisions; use **events** to announce facts to responsibilities that can react independently.
- Listeners belong to the receiving module and own its specific task; post-commit listeners clarify transaction boundaries.
- For important events, account for the **Event Publication Registry**, retries/resubmission, idempotency, and operational monitoring.
- Use **Spring Modulith `ApplicationModules`** and module tests to protect boundaries from eroding over time.

**References:**

- [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith – Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
