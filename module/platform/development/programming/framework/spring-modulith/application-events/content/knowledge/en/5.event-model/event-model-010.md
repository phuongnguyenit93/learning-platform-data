# Event Origin and Source in Spring Modulith

When designing a system communicating via application events, knowing **what event occurred** is only half the problem. You must also determine: **where does the event originate, which module has authority to confirm it, what triggers the business logic, and when is publishing the event permitted?**

For example, a customer submitting an order request is the **trigger**, whereas the `OrderPlaced` event must be confirmed by order-placement business logic inside the `orders` module. Neither a controller, an email module, nor a message broker consumer should assert that an order was created successfully before `orders` actually creates it.

This lesson belongs to the **Event Model** chapter of Spring Modulith Application Events and focuses on **event origin/source**: business authority, triggers, publication points, transactions, tracing metadata, adapters receiving external messages, listeners, reliability, and testing.

## 1. Three Meanings of "Origin / Source"

The phrase *event origin* carries three distinct meanings that must be separated:

1. **Business authority:** the module or aggregate authorized to confirm that the fact occurred.
2. **Trigger:** the actor or action initiating the use case, such as an HTTP request, scheduled job, another application event, or broker message.
3. **Publication point:** the location in code calling `ApplicationEventPublisher.publishEvent(...)` or an equivalent Spring mechanism.

These layers often differ within a single use case.

| Layer | Example | Question |
| --- | --- | --- |
| Business authority | `orders` module | Who has authority to assert the order was placed? |
| Trigger | `POST /orders` | What caused the business logic to start? |
| Publication point | `PlaceOrderService` | Which code turns the outcome into an event? |
| Dispatch infrastructure | Spring `ApplicationEventPublisher` | How does the event reach listeners? |
| Consumers | `billing` and `notifications` | Who needs to react to that fact? |

**The publisher is where the announcement is emitted, not necessarily the actor that initiated the request.** HTTP may trigger order placement, yet the `orders` module still owns the `OrderPlaced` fact.

### Event Origin Differs from Event Sourcing

*Event sourcing* is a persistence approach that stores state as a sequence of events. In this lesson, event origin refers to **the owner and emission point of a business event**. Spring Modulith application events do not require Event Sourcing: you can persist aggregates with JPA and publish events after valid domain state transitions.

## 2. Business Authority Belongs to the Fact-Owning Module

Consider an e-commerce application:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── PlaceOrder.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── Order.java
│       ├── OrderRepository.java
│       └── PlaceOrderService.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       └── StockService.java
├── billing
│   └── internal
│       └── OrderPlacedListener.java
└── notifications
    └── internal
        └── OrderPlacedListener.java
```

Under Spring Modulith's default detection, direct subpackages of the application package are application modules. A module's root package forms its default public API; `internal` keeps implementation details hidden.

| Owning Module | State and Decisions | Events Emitted by Module |
| --- | --- | --- |
| `orders` | Order lifecycle: place, cancel, confirm | `OrderPlaced`, `OrderCancelled` |
| `inventory` | Available stock, reservations, releases | `StockReserved`, `StockReleased` |
| `billing` | Invoices and billing document status | `InvoiceIssued` |
| `notifications` | Notification delivery status | `NotificationSent` when publishing is genuinely needed |

If `orders` asks `inventory` to reserve stock, `orders` **must not emit** `StockReserved` itself just because it sent the command. Only `inventory` holds the authority and data to decide whether reservation succeeded.

### Commands Describe Intent; Events Describe Facts

| Business Statement | Message | Executing / Confirming Party |
| --- | --- | --- |
| Create an order | Command `PlaceOrder` | `orders` executes |
| The order has been placed | Event `OrderPlaced` | `orders` confirms |
| Reserve three items | Command `ReserveStock` | `inventory` executes |
| Three items were reserved | Event `StockReserved` | `inventory` confirms |
| Send confirmation email | Command `SendConfirmation` | `notifications` executes |
| Email was sent successfully | Event `ConfirmationSent` | `notifications` confirms |

A command can be rejected; receiving a command does not prove a success event occurred.

## 3. One Business Operation Can Have Multiple Triggers

Different entry points can feed into **the same use case**:

| Trigger | Example | Sensible Organization |
| --- | --- | --- |
| HTTP API | User clicks "Place Order" | Controller calls `orders`' public/application service |
| Scheduled job | Auto-cancel expired orders | Job calls `orders`' use case |
| Message broker | ERP sends order creation request | Adapter validates and calls `orders`' application service |
| Application event | `PaymentCaptured` triggers order confirmation | Listener calls `orders`' use case; `orders` decides whether to emit `OrderConfirmed` |
| CLI/batch | Importing orders from a file | Import adapter calls the same use case |

```mermaid
flowchart TB
    H[HTTP API]
    J[Scheduled Job]
    X[External Message Adapter]
    L[Internal Event Listener]
    S[orders Application Service]
    D[orders Domain Model]
    P[ApplicationEventPublisher]
    E[OrderPlaced]
    B[billing Listener]
    N[notifications Listener]
    H --> S
    J --> S
    X --> S
    L --> S
    S --> D
    S -->|Valid state| P
    P --> E
    E -.-> B
    E -.-> N
```

**Never** let each controller, scheduled job, and message adapter emit `OrderPlaced` directly on its own. If each entry point defines different success conditions, the same event name ends up carrying contradictory truths.

Placing logic inside a single use case in the owning module ensures every entry point shares validation, transactions, and event emission rules.

## 4. Choosing the Event Publication Point

Three common options:

| Location | When Appropriate | Things to Watch Out For |
| --- | --- | --- |
| Domain aggregate records domain events | Rich domain; events tightly tied to invariants | Keep aggregates independent of Spring infrastructure |
| Application service calls publisher | Use case flow and transactions should stay explicit | Ensure all entry points route through the same service |
| Adapter converts external messages | System receives external integration events/commands | Adapters must not confirm domain events without business processing |

In many Spring Modulith projects, a clean choice is **aggregates decide state transitions, while application services manage transactions and publishing**.

### 4.1. Public Event as a Record

```java
// com.example.shop.orders.OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {}
```

Meaning:

- `eventId`: identifies one created event; enables per-event tracing/idempotency.
- `orderId`: business key of the originating aggregate.
- `occurredAt`: timestamp when the event was recorded, **not automatically the transaction commit time**.
- `correlationId`: links operations across a flow, assuming a consistent propagation strategy.

Records have non-reassignable fields, making them well suited as cross-module messages. Never put mutable JPA entities or entities with lazy associations into public events.

### 4.2. Application Service Publishing an Event After State Transition

```java
// com.example.shop.orders.PlaceOrder.java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrder(
        UUID customerId,
        String sku,
        int quantity,
        UUID correlationId
) {}
```

```java
// com.example.shop.orders.internal.PlaceOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.PlaceOrder;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrder command) {
        // Order is an aggregate in the orders module.
        Order order = Order.place(
                command.customerId(),
                command.sku(),
                command.quantity()
        );

        orders.save(order);

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                Instant.now(clock),
                command.correlationId()
        ));

        return order.id();
    }
}
```

This example uses assumed `Order` and `OrderRepository` types that must be implemented in a real project. You must also configure a `Clock` bean, such as `Clock.systemUTC()`, and appropriate business validation.

Meaningful sequence:

1. Caller submits command; `OrderPlaced` cannot yet be asserted.
2. The `Order` aggregate performs a valid state transition.
3. The repository writes the change inside the transaction.
4. The application service publishes `OrderPlaced`.
5. The transaction ends; post-commit listeners run only if commit succeeds.

**Technical note:** In this code, `publishEvent(...)` executes **before the transaction commits**. A regular synchronous `@EventListener` may run immediately at publish time while data is still uncommitted. To ensure listeners react only to committed state, choose the appropriate listener mechanism.

### 4.3. Domain Aggregate Holding Pending Events

A rich domain design can let the aggregate record events right where invariants are checked:

```java
// Pseudocode inside the Order domain aggregate.
void confirm() {
    if (!canConfirm()) {
        throw new IllegalStateException("Cannot confirm order");
    }
    status = OrderStatus.CONFIRMED;
    pendingEvents.add(new OrderConfirmed(id, ...));
}
```

The application layer or infrastructure then collects pending events and publishes them. That keeps the origin of truth close to the domain while keeping the aggregate unaware of `ApplicationEventPublisher`.

Spring Data also provides `@DomainEvents` and `@AfterDomainEventPublication` to publish and clear aggregate-registered events during supported repository operations. If you choose Spring Data's mechanism, understand exactly which callbacks emit events and avoid **manually publishing the same event a second time**, which causes duplicates.

## 5. Event Origin and Transactions Must Be Consistent

Suppose an order is created and `OrderPlaced` is published inside a transaction. If the transaction rolls back, `billing`'s listener must not treat the order as durably persisted.

| Listener | Typical Execution Point | Consequence |
| --- | --- | --- |
| `@EventListener` | Synchronous at publish time by default | Can see uncommitted data; listener errors can affect the source transaction |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT` | Processes after successful commit; events outside transactions do not run by default |
| `@ApplicationModuleListener` | After commit, asynchronous, in a new transaction | Suitable for other modules' reactions that may complete later |

Example in `notifications`:

```java
// com.example.shop.notifications.internal.OrderNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationService notifications;

    OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendConfirmationOnce(
                event.eventId(),
                event.orderId()
        );
    }
}
```

`NotificationService.sendConfirmationOnce(...)` is an assumed business implementation in the notifications module that must protect against duplicate sends and persist delivery status.

```mermaid
sequenceDiagram
    actor U as User
    participant A as orders Service
    participant DB as Database
    participant P as ApplicationEventPublisher
    participant N as notifications Listener
    U->>A: PlaceOrder
    A->>DB: Save Order in transaction
    A->>P: publishEvent(OrderPlaced)
    Note over A,P: Event published before commit
    alt Commit succeeds
        A->>DB: Commit
        P-->>N: Trigger AFTER_COMMIT
        N->>N: Send confirmation in separate processing
    else Rollback
        A->>DB: Rollback
        Note over P,N: AFTER_COMMIT listener does not run
    end
```

The diagram depicts lifecycle semantics rather than guaranteeing strict ordering between the HTTP response and the asynchronous listener.

**Two common pitfalls:**

- Recording `occurredAt` before commit **does not turn that timestamp into proof of commit**. If you need the actual commit time, design for it separately.
- `@TransactionalEventListener` by default requires an active transaction. If published outside a transaction, the listener normally does not run unless `fallbackExecution` is enabled. Self-invocation bypassing the Spring proxy can also stop `@Transactional` from taking effect as expected.

## 6. One Event Can Trigger a New Business Origin

Reacting to an event can lead the receiving module to execute its own business logic and produce a new event.

For example:

1. `orders` publishes `OrderPlaced` after order placement.
2. `billing` listens to `OrderPlaced` and issues an invoice.
3. Once the invoice is issued, `billing` publishes `InvoiceIssued`.
4. `notifications` listens to `InvoiceIssued` and sends the invoice email.

```mermaid
flowchart LR
    O[orders] -->|OrderPlaced| BL[billing listener]
    BL --> BS[billing service]
    BS -->|InvoiceIssued| NL[notifications listener]
```

**The business origin of `InvoiceIssued` is `billing`**, even though the initial trigger came from placing an order. To trace causal relationships, propagate metadata:

- **Correlation ID:** shared identifier across the entire business chain.
- **Causation ID:** points to the command/event that directly caused the next event.

```text
HTTP PlaceOrder, correlationId=C-100
  -> OrderPlaced, eventId=E-1, correlationId=C-100
    -> InvoiceIssued, eventId=E-2,
       causationId=E-1, correlationId=C-100
      -> InvoiceEmailSent, eventId=E-3,
         causationId=E-2, correlationId=C-100
```

This is an **application convention**; Spring Modulith does not automatically add `causationId`/`correlationId` fields to every event record. Applications define and propagate them as needed.

### Preventing Event Loops

An anti-pattern is a listener receiving `OrderPlaced` and publishing `OrderPlaced` again, or `orders`/`billing` bouncing events back and forth without real state changes. That causes infinite loops, endless retries, or duplicate data.

When handling an event, emit a follow-up event only if:

1. The receiving module's use case genuinely performed a meaningful state transition.
2. The new event falls under the receiving module's confirmation authority.
3. The handler enforces idempotency rules and never re-emits the same fact when the state is already complete.

## 7. External Sources: An Adapter Is Only an Entry Point

Suppose a payment gateway sends a `payment_succeeded` webhook. That is an external system notification; it does not automatically mean the internal system has recorded a valid payment.

Distinguish:

- **External event:** provider reporting transaction success under its own contract.
- **Internal domain event:** `payments` module validated the message, verified the transaction, updated valid state, and then emitted `PaymentRecorded`.

```mermaid
flowchart LR
    W[Payment Webhook] --> A[payments adapter]
    A --> V[Verify signature and duplicates]
    V --> S[payments application service]
    S --> D[Update valid state]
    D --> E[PaymentRecorded]
    E --> O[orders listener]
```

The adapter must verify signatures, reconcile transaction IDs, deduplicate messages, and handle out-of-order arrivals per the provider's contract. Only `payments` owns the truth about internal payment state.

If an application merely forwards an external event without business processing, name the event accurately after its origin—such as `ProviderPaymentSucceeded`—to avoid implying "internally accounted for" when no internal validation occurred.

## 8. Metadata Helps Trace Event Origins

Commonly useful fields:

| Metadata | Meaning | Notes |
| --- | --- | --- |
| `eventId` | ID of a single event | Generated once when the event is formed |
| `aggregateId`/`orderId` | Related business entity | Use a stable key |
| `eventType` | Event category | Often inferable from the class |
| `occurredAt` | Timestamp when the event was recorded | Can use `Clock` for testing |
| `sourceModule` | Module emitting the event | Optional when the event type makes it clear |
| `correlationId` | Links a chain of operations | Requires propagation convention across adapters/listeners |
| `causationId` | Event/command directly causing a new event | Helpful in tracing |
| `schemaVersion` | Data contract version | Especially useful when externalizing events |

Never place raw `HttpServletRequest`, `SecurityContext`, `EntityManager`, or entities with lazy relationships inside public events. Those objects are tied to threads/transactions and often become invalid when listeners run asynchronously.

Setting `sourceModule="orders"` does not by itself prove `orders` checked invariants properly. **Business authority is enforced by architecture and use cases**; metadata supports observability.

## 9. A Valid Origin Alone Does Not Guarantee Reliable Delivery

Distinguish four stages:

1. **Formation:** the owning module records `OrderPlaced`.
2. **Publish:** `ApplicationEventPublisher` dispatches the event inside Spring.
3. **Processing:** each module's listener reacts and runs its own business logic.
4. **Tracking/recovery:** recording pending, succeeded, or resubmittable publications.

Spring Modulith provides the **Event Publication Registry** to track publications to transactional listeners when an appropriate persistence store (such as JDBC, JPA, or MongoDB) is configured. The registry helps identify incomplete events and supports recovery/resubmission according to application policy.

| Question | Responsibility |
| --- | --- |
| Was the order really placed? | `orders` and the source transaction |
| Which listeners were targeted? | Configured application events/registry infrastructure |
| Has the invoice been created? | `billing` and its side effects |
| What if the event is delivered twice? | Listeners must be idempotent |
| How are incomplete publications handled? | Application operational/recovery policies |

The registry does not automatically provide **exactly-once** guarantees for external non-DB tasks, make listeners idempotent, or automatically send application events to Kafka/RabbitMQ. Externalizing events to a broker requires designing the corresponding integration adapter and data contract.

### Idempotency at Both Origin and Receiver

- **Origin:** if the same business request arrives again with an idempotency key, avoid duplicating state transitions and business events when the contract requires it.
- **Receiver:** redelivered events from retries/resubmissions must not cause duplicate side effects; for example, `billing` maintains a unique constraint on `orderId`.
- **Infrastructure:** records publications and aids recovery, without replacing business checks on either side.

A unique `eventId` does not automatically make processing idempotent. Listeners must record/check deduplication keys and prevent race conditions using transactions, unique constraints, or external idempotency support.

## 10. Wrong-Origin Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Controller emits `OrderPlaced` before calling service | No proof order creation succeeded | Controller calls the use case; `orders` emits when valid |
| `notifications` emits `OrderPlaced` for `billing` | Wrong module owning the fact | `orders` emits; consumers handle their own consequences |
| HTTP, batch, and webhook each publish separately | Entry points enforce inconsistent emission rules | Centralize logic in the application service |
| Sync listener runs side effects before commit | Can act on uncommitted state or roll back the source | Choose post-commit transactional listeners where appropriate |
| Using both `@DomainEvents` and manual publish for one event | Risk of emitting duplicates | Pick one emission strategy and assert emission counts |
| External webhook directly emits unverified internal domain events | Vulnerable to spoofing, invalid state, duplicate messages | Authenticate, reconcile, then invoke the owning module |
| Event holds a mutable JPA entity | Internal coupling, post-transaction lazy-loading errors | Use immutable public events/DTOs |
| Listening and unconditionally re-emitting the event | Loops and duplicate side effects | Emit only on new state transitions |
| Assuming the registry prevents redelivery | Retries can still redeliver events | Enforce idempotency and unique constraints |
| Treating `occurredAt` as commit time | Misinterprets timestamps | Clarify time semantics in the contract |

A great sanity check for any event model: **"If a listener sees this event, what is it entitled to believe happened?"** The answer must rest on the owning module and transaction lifecycle, not just the class name.

## 11. Testing Accurate Origin and Emission Timing

Tests must prove **the right condition, right event, right count, and right owning module**, beyond merely checking that a publisher was called.

### 11.1. Verifying Published Events with Spring Modulith

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PlaceOrderEventsTest {

    @Autowired Orders orders;

    @Test
    void placingOrderPublishesOrderPlaced(PublishedEvents events) {
        UUID orderId = orders.place(
            new PlaceOrder(
                UUID.randomUUID(), "BOOK-01", 2, UUID.randomUUID()
            )
        );

        assertThat(events.ofType(OrderPlaced.class)
                         .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
    }
}
```

The example assumes a public `Orders.place(PlaceOrder)` API, proper test persistence, and valid test data. The test proves **the publisher emitted the right event**; it does not prove `AFTER_COMMIT` listeners finished. If the test transaction rolls back after the test, `PublishedEvents` observing the event also does not mean post-commit processing occurred.

### 11.2. Failure Cases to Test

| Scenario | Expectation |
| --- | --- |
| `PlaceOrder` has invalid data or is rejected | `OrderPlaced` is not created |
| Order-saving transaction rolls back | `AFTER_COMMIT` listener produces no side effects |
| HTTP and batch both invoke the operation | Both entry points enforce the exact same use-case rules |
| Command with idempotency key called repeatedly | Does not produce the same state transition twice per contract |
| Listener fails and event is retried | Does not create two invoices or two notifications |
| `billing` receives `OrderPlaced` but invoicing fails | Does not emit `InvoiceIssued` when no invoice was issued |
| Webhook has invalid signature or is duplicated | Does not confirm erroneous internal domain events |
| Events carry correlation/causation | Can trace upstream and downstream event chains |

### 11.3. Checking Boundaries

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void boundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks structural constraints supported by Spring Modulith, such as internal package imports or dependency cycles. It does not by itself prove `OrderPlaced` originated from a valid use case or that listeners run after commit; those require behavioral/transaction tests.

## 12. Observing Event Origins in Production

When a user reports "my order was created, where is the invoice?", the system must answer:

- Which event started the flow? What is its `eventId`?
- Which module published it and which aggregate changed?
- When was the event created? Did the source transaction commit?
- Which listeners succeeded, failed, or are awaiting retry?
- Which events share the `correlationId` and `causationId`?
- Have side effects like invoicing or emailing happened yet?

**Illustrative** structured log example (not a default Spring Modulith schema):

```json
{
  "eventType": "OrderPlaced",
  "eventId": "2d7df282-3c59-410c-9c94-5ce0b1d6d2d8",
  "sourceModule": "orders",
  "aggregateId": "2a3577b0-afac-4baa-83ec-02613715a9f0",
  "correlationId": "e6f966c9-bfa2-4f0a-a9ef-34c81505ca58",
  "listener": "billing.OrderPlacedListener",
  "processingStatus": "FAILED",
  "attempt": 2
}
```

Distinguish the **listener's** `processingStatus` from source business state: `OrderPlaced` can remain a committed fact even while `billing`'s listener is failing. Never dump full customer payloads or sensitive data into logs; record only the IDs and fields needed for operations.

When using the Event Publication Registry, monitor incomplete publications, alert on backlogs, and design resubmission procedures matching your storage configuration and framework version. The registry complements logging, metrics, and tracing rather than replacing them.

## 13. Exercise: Identifying Event Origins

An application has a REST API, a payment webhook, and a scheduled job. Evaluate:

**Scenario A:** The REST controller receives `POST /orders`, constructs `OrderPlaced`, and calls `publisher.publishEvent` before the service saves the order.

**Scenario B:** A webhook reports payment success; the adapter verifies the signature, deduplicates the message, and calls `payments.recordSuccess(...)`. The `payments` module updates its data and emits `PaymentRecorded`.

**Scenario C:** A job scans expired orders and invokes an application service in `orders`. The service checks each order and emits `OrderExpired` only for orders that actually transitioned to expired.

<details>
<summary>Suggested Answers</summary>

- **A is wrong:** the controller is a trigger without authority to confirm the business fact. Emission must happen from `orders`' business logic after a valid state transition, paired with proper transactions and listeners.
- **B is sound:** the external provider is the trigger; the `payments` module is the internal origin of `PaymentRecorded` after validation and state update.
- **C is sound:** the scheduler merely triggers the use case; `orders` checks state and emits events only when a new transition occurs.

</details>

**Follow-up question:** If `notifications` receives the same `OrderPlaced` twice due to a retry and sends two emails, was the event emitted by `orders` necessarily wrong? **No.** Redelivering an event can be valid; the receiving module must process idempotently using a business key/`eventId` and side-effect state.

## 14. Key Takeaways

- **Business authority**, **trigger**, and **publication point** are three distinct roles.
- Only the **fact-owning module** has authority to publish the corresponding domain event; controllers, schedulers, and external adapters should invoke that module's use cases.
- Events can be registered on aggregates and published via infrastructure, or published in application services; what matters is **valid state transitions and consistent emission paths**.
- `ApplicationEventPublisher.publishEvent(...)` does not prove transaction commit. For side effects valid only on durable data, use post-commit listeners as required.
- External events must be verified, reconciled, and translated before asserting internal business facts.
- `eventId`, `occurredAt`, `correlationId`, and `causationId` support tracing; they do not replace ownership or business rules.
- The Event Publication Registry, retries, idempotency, and publication observability make inter-module communication reliable when failures occur.

**References:**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Modules and Public Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Data Commons — Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/commons/reference/repositories/core-domain-events.html)
