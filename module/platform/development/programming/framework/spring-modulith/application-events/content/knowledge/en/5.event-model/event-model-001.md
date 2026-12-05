# Event Naming and Semantics in Spring Modulith

## 1. Why Is Event Naming an Architectural Decision?

In a system structured around **Spring Modulith Application Events**, a business module can notify other modules about something that just happened by publishing an *application event*. For example, the orders module publishes `OrderConfirmed`; the notifications module listens to that event to schedule sending an email, while the loyalty module listens to the same event to record reward eligibility.

When communicating via events, **the event name is part of the business contract**. It tells both the publisher and consumers precisely which fact has occurred. If the name is ambiguous, listeners may interpret it differently: one side thinks the order has been paid, while another thinks the customer has only submitted a request. As a result, the modules work technically but make incorrect business decisions.

A good name is not just "readable"; it must be tied to a **well-defined emission condition** and have a **meaning that does not vary by consumer**. Anyone reading the name `PaymentCaptured` should understand that the payment gateway has confirmed capturing the funds, not merely that a payment request was made.

This lesson belongs to the **Event Model** chapter and focuses on naming, defining semantics, and protecting event contracts within a module. The examples use Spring's `ApplicationEventPublisher` and `@ApplicationModuleListener` to illustrate how events serve as practical communication boundaries.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish event names from command, operation, state, and technical notification names.
- Write event names that describe **a business fact that has occurred**, accurately reflecting the moment of emission.
- Build a "semantic contract" for an event: preconditions/postconditions, minimum payload, scope, and valid assumptions.
- Avoid misleading names such as `OrderProcessed`, `PaymentSuccess`, or `UpdateStatusEvent`.
- Name events to fit Spring Modulith module boundaries and write tests verifying that the implementation upholds the promise of that name.

## 2. An Event Is a Fact, Not a Request for Work

In event-driven design, you must distinguish three concepts that are frequently conflated:

| Concept | Question It Answers | Example | Can It Fail? |
| --- | --- | --- | --- |
| **Command** | "What action should be performed?" | `ConfirmOrder`, `CapturePayment` | Yes; the system can reject the request |
| **Event** | "What has happened?" | `OrderConfirmed`, `PaymentCaptured` | The fact that already happened cannot be "rejected"; listener processing can fail |
| **State** | "What is the current condition?" | `Order.status = CONFIRMED` | State changes over time |

A successfully processed command typically produces a state change and may publish an event. However, not every command has to produce an event, and not every minor database update warrants its own event.

For example:

~~~text
Command: ConfirmOrder(orderId)
     |
     v
Check business conditions
     |
     +--> Invalid: reject, do not publish OrderConfirmed
     |
     +--> Valid: Order transitions to CONFIRMED
                        |
                        v
                 Event: OrderConfirmed
~~~

`ConfirmOrder` is the name of the requested action; `OrderConfirmed` is the successful outcome. You should not name an event `ConfirmOrderEvent` if the message is only published **after** the order has been confirmed, because the imperative phrasing makes listeners think they have to confirm the order instead of the publisher.

**An exception worth understanding:** `OrderConfirmationRequested` can still be a valid event if an order confirmation request was genuinely recorded as a business fact and other modules need to know about that fact. However, it does **not** assert that the order has been confirmed. Meaning is determined by what actually happened, not merely by the `Event` suffix.

## 3. Recommended Event Naming Structure

For Java code, a readable convention is:

~~~text
<Business entity/concept><Completed occurrence>
~~~

Examples:

- `OrderPlaced` — the customer has placed an order as defined by the system.
- `OrderConfirmed` — the order has passed confirmation checks and been accepted.
- `PaymentAuthorized` — the payment provider has approved the authorization step.
- `PaymentCaptured` — the funds capture operation has been confirmed as completed.
- `InventoryReserved` — a quantity of stock has been reserved for a specific request.
- `ShipmentDispatched` — the shipment has been handed over for delivery.
- `InvoiceIssued` — the invoice has been issued.
- `SubscriptionCancelled` — the subscription has been cancelled according to business rules.

In Java, use **PascalCase** and domain terminology—for instance, `record OrderConfirmed(...)`. The type name does not need an `Event` suffix if its role is already clear from the package and API. That suffix does not automatically make the meaning more precise: `OrderProcessedEvent` remains vague even with the word `Event`.

There is no need to force every name into a past-participle verb following the exact same English grammatical template. What matters more is that the name states the fact clearly enough. `OrderReadyForFulfillment` can be sensible if "ready for fulfillment" is a formally defined business milestone.

### Testing a Name with a Single Definition Sentence

To evaluate an event name, try writing the sentence:

> "`OrderConfirmed` is published **if and only if** an order is successfully confirmed by the system under the current confirmation policy."

If you cannot complete the sentence with a verifiable condition, the name may be too generic or the business rule has not yet been clarified.

A good event name must have consistent answers to three questions:

1. **Who owns this fact?** For example, Orders owns order confirmation.
2. **What exactly happened?** Was the order accepted, or was a request merely submitted?
3. **When does the fact take effect?** After validation and state transition, after a payment callback, or after commit?

Consumers must not arbitrarily interpret an earlier milestone as a later one just because they want to start their own work sooner.

## 4. Common Names That Easily Mislead

| Ambiguous / Misleading Name | Problem | Better Name When Business Semantics Are Clear |
| --- | --- | --- |
| `OrderEvent` | Does not say what kind of fact occurred | `OrderPlaced`, `OrderCancelled` |
| `OrderUpdated` | Does not say what changed or why it matters | `OrderAddressChanged`, `OrderConfirmed` |
| `ProcessOrder` | Command form; the goal "process" is unspecific | `OrderAcceptedForProcessing` or the actual milestone name |
| `SendEmailEvent` | Describes the consumer's work | `OrderConfirmed` so Notifications decides when to send |
| `PaymentSuccess` | "Success" could mean authorize, capture, or settle | `PaymentAuthorized` / `PaymentCaptured` per actual outcome |
| `PaymentFailed` | May conflate an explicit decline with an inconclusive timeout | `PaymentDeclined` when decline evidence exists; use an undetermined status when outcome is unknown |
| `StockChanged` | Describes data only, omitting the business cause | `InventoryReserved`, `InventoryReleased` when scoped appropriately |
| `UpdateCustomerPoints` | Commands the Loyalty module instead of reporting a fact | `OrderCompleted`, `PaymentCaptured` depending on reward criteria |
| `EntitySaved` | Reflects a persistence operation, not a domain event | `InvoiceIssued`, `SubscriptionRenewed` |
| `CompletedEvent` | Missing both subject and type of completion | `ShipmentDelivered`, `RefundCompleted` |

Good names depend on **actual business definitions**. For example, `OrderPlaced` and `OrderCreated` can both be valid, yet not necessarily synonymous. A cart automatically initialized in the database might be "created", whereas "placed" only happens when the customer actually submits the order.

Similarly, `PaymentCaptured` is not automatically synonymous with `PaymentSettled`: the payment gateway confirming capture and the funds actually settling/reconciling may be two distinct stages. Use the exact terminology of the integrated payment system.

### Distinguishing Event Names from Listener Tasks

Suppose there are three modules:

~~~mermaid
flowchart LR
    O["Orders\nOrderConfirmed"] --> E(("Event"))
    E --> F["Fulfillment\nPrepare fulfillment"]
    E --> N["Notifications\nSchedule email"]
    E --> L["Loyalty\nCalculate points"]
~~~

Orders only needs to state "the order has been confirmed." Sending an email, opening a fulfillment request, or calculating points is each consumer's own decision. If the event were named `SendOrderConfirmationEmail`, the publisher would be implicitly controlling one consumer and making the contract hard to reuse for Fulfillment or Loyalty.

## 5. Names Must Pinpoint the Right Milestone in the Business Lifecycle

Sequential events usually describe **different milestones**, not multiple names for the same occurrence.

### Order Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PLACED: OrderPlaced
    PLACED --> CONFIRMED: OrderConfirmed
    PLACED --> REJECTED: OrderRejected
    CONFIRMED --> CANCELLED: OrderCancelled
    CONFIRMED --> COMPLETED: OrderCompleted
~~~

This is an illustrative model; an application may define different steps, states, or transition rules. What must be preserved is that **each event reflects one meaningful transition**, without arbitrarily reusing a name for multiple kinds of state changes.

| Event | Promised Meaning | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `OrderPlaced` | The order request has been recorded by the system under ordering rules | That the order is paid or that stock is available to ship |
| `OrderConfirmed` | The order has passed confirmation conditions | That inventory is reserved, unless confirmation semantics include that |
| `OrderRejected` | The order request was not accepted for a business reason | That funds have been refunded, if any hold existed |
| `OrderCancelled` | Order cancellation has been successfully recorded | That all downstream side effects have been compensated |
| `OrderCompleted` | The order reached completed status under Orders' rules | That the customer read the email or every subsystem is synchronized |

The "What Cannot Yet Be Concluded" column is critical: an event communicates a **defined fact**, not every desired consequence.

### Payment Lifecycle

~~~text
PaymentInitiated
       |
       v
PaymentAuthorized
       |
       v
PaymentCaptured
       |
       v
PaymentSettled
~~~

In practice, there are also branches for decline, expiration, authorization void, refund, and unknown outcome. A timeout calling the payment provider is **not sufficient** to publish `PaymentFailed` if you have not verified that the transaction truly failed. If `PaymentCaptureFailed` is used, you must specify what criteria are sufficient to conclude that capture failed.

For the business concept "order is paid", define the corresponding payment state precisely. Some systems consider an order "paid" after `PaymentCaptured`; others only consider it complete after another milestone. An `OrderPaid` event should exist only when Orders' condition for "paid" is met consistently.

## 6. Documenting Semantics as Part of the Event Contract

An event name is a short label; its **semantic definition** is the full contract. An event shared across modules should have unified documentation, for example:

| Contract Property | Sample Definition for `OrderConfirmed` |
| --- | --- |
| **Publisher / owner** | Orders module |
| **Published fact** | The order has been confirmed by Orders under the active set of business rules |
| **Trigger** | The confirm-order use case transitions Order from a confirmable state to `CONFIRMED` |
| **Creation time** | After validation succeeds and the state change is applied inside Orders' transaction |
| **Effective guarantee** | Post-commit listeners are processed once the confirmation transaction commits successfully |
| **Minimum payload** | `eventId`, `orderId`, `occurredAt` |
| **Facts not asserted** | That the order has shipped, email has been sent, or loyalty points have been awarded |
| **Duplicate rule** | Do not emit a new event if a repeated call causes no business change; consumers must still tolerate redelivery |
| **Typical consumers** | Fulfillment, Notifications, Loyalty |
| **Security / privacy** | Expose only data needed for the contract; never send the entire entity or sensitive data |

### An Insufficiently Rigorous Definition

> "`OrderConfirmed`: published when the user places an order so other parts can continue processing."

This sentence confuses "placing an order" with "confirming an order." If the user places an order that still awaits an inventory check, listeners could react prematurely.

### A Verifiable Definition

> "`OrderConfirmed` is published for the first successful transition of an Order to `CONFIRMED` within a business transaction. Once the transaction commits, the event announces that Orders has accepted the order; it does not assert that shipping or notification delivery has completed."

This definition helps reviewers write tests, tells consumers what assumptions they are allowed to make, and helps the development team recognize when a business rule change might break the contract.

## 7. The Event Name and Payload Data Must Tell the Same Story

Consider the event:

~~~java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

Each field carries a distinct meaning:

- `eventId`: identifier of the **event occurrence**; useful for tracing and deduplication.
- `orderId`: identifier of the related Order, which may emit multiple events over its lifecycle.
- `occurredAt`: timestamp when the publisher recorded that the event happened; does not by itself guarantee processing order across listeners.

If Fulfillment needs the total amount **locked in at confirmation time**, the event can add `confirmedTotal`. Field names should reveal their temporal meaning:

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal confirmedTotal
) {}
~~~

`confirmedTotal` is a snapshot of the value at the confirmation milestone, not a field that dynamically tracks later database updates. If the Order is modified afterward, the historical event does not become "wrong" just because the current total changed.

Never pass an entire JPA `Order` entity as the payload. An entity may contain lazy relationships, mutable state, and fields meant only for Orders internals. Publishing an entity also creates tight coupling between consumers and the publisher's persistence model.

### Distinguishing Event Type, Event Instance, and Aggregate

Suppose Order A has two events:

~~~text
OrderConfirmed(eventId = E1, orderId = A, occurredAt = T1)
OrderCancelled(eventId = E2, orderId = A, occurredAt = T2)
~~~

`OrderConfirmed` and `OrderCancelled` are **two event types**; E1 and E2 are **two event instances**; A is **one aggregate**. When retrying redelivery of E1 to a listener, E1 must be kept intact. If a new state transition of A occurs later, a new event ID is required.

`occurredAt` is used to observe business timing, not to guarantee strict ordering. If a consumer needs to order events for the same aggregate, you can add `aggregateVersion` incremented consistently by the publisher, or use an appropriate state synchronization mechanism.

## 8. Names Live in the Module API and Become Long-Term Dependencies

An event consumed outside its module must reside in the API surface that Spring Modulith permits other modules to depend on. For example:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java         <- public contract
│   └── internal
│       ├── Order.java
│       ├── OrderRepository.java
│       └── OrderConfirmationService.java
└── notifications
    └── internal
        └── OrderConfirmedListener.java
~~~

With the default module layout, types in the root package `orders` belong to the module's API; the `internal` subpackage is implementation detail that other modules should not import. If you organize contracts in `orders.events`, you can expose that package with Spring Modulith's `@NamedInterface` so consumers can depend on it legitimately.

At the module boundary:

- The publisher owns **defining** the event and ensuring it is only published when the fact holds true.
- Consumers depend on the contract's **name + semantics + schema**, and should not depend on the publisher's entities or repositories.
- The event's name is not tied to any specific consumer: a single `OrderConfirmed` event can serve Notifications, Loyalty, or Reporting without changing the contract.

A good name enables modules to evolve independently. Conversely, an ambiguous name forces each consumer to invent its own interpretation, turning a public event into an uncontrolled source of hidden coupling.

## 9. Spring Modulith Example: Publishing an Event Exactly When the Fact Occurs

The example below assumes `Order`, `OrderRepository`, and a `Clock` bean are already defined. It illustrates creating the event when the order-confirmation use case succeeds:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher eventPublisher;
    private final Clock clock;

    public OrderConfirmationService(
            OrderRepository orders,
            ApplicationEventPublisher eventPublisher,
            Clock clock
    ) {
        this.orders = orders;
        this.eventPublisher = eventPublisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (order.isConfirmed()) {
            return; // Repeated calls do not create a new confirmation.
        }

        order.confirm(); // Domain checks conditions and transitions state.
        orders.save(order);

        eventPublisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
~~~

Here, `order.confirm()` is responsible for rejecting disallowed state transitions. If the business logic has not genuinely confirmed the order, `OrderConfirmed` must not be published.

**Transaction note:** `publishEvent(...)` is invoked while the transaction is still open. With a regular `@EventListener`, the listener may run inline on the publisher thread before commit. With a transactional listener running in the `AFTER_COMMIT` phase, processing only starts after the transaction commits successfully. If the transaction rolls back, an `AFTER_COMMIT` listener never receives confirmation of success.

This directly ties into **event name semantics**: a publisher can create the event after the state transition inside the transaction, while consumers acting on consequences should rely on a successful commit when the business requires a durable fact.

### A Consumer Using the Semantics Correctly

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final NotificationService notifications;

    OrderConfirmedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.scheduleConfirmationIfAbsent(
                event.orderId(),
                event.eventId()
        );
    }
}
~~~

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for listeners that run asynchronously after commit in their own transaction. `NotificationService.scheduleConfirmationIfAbsent(...)` is an illustrative operation to be implemented inside Notifications.

This listener does not "confirm the order"; it only reacts to an **already confirmed order**. If Notifications fails, the fact "Orders confirmed the order" remains true. The Notifications module can retry using an appropriate mechanism.

Likewise, you cannot assume `OrderConfirmed` means "the email has been sent." If you want another module to know the email was sent successfully, Notifications can publish another event with a clear meaning—such as `OrderConfirmationEmailSent`—after delivery is confirmed under its own policy.

## 10. Event Semantics During Failures, Retries, and Late Processing

The event name describes a **business fact**, whereas statuses like "sent to listener", "listener completed", or "retrying" describe the **event delivery/consumption lifecycle**. These two layers must never be merged.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders
    participant DB as Database
    participant P as Publication registry
    participant N as Notifications
    O->>DB: Order -> CONFIRMED (transaction)
    O->>P: publish OrderConfirmed
    O->>DB: COMMIT
    P-->>N: Deliver OrderConfirmed
    N--xP: Transient error while processing
    Note over P: Publication may not be complete yet
    P-->>N: Redeliver event with same eventId
    N->>N: Idempotent processing
    N-->>P: Completed
~~~

The diagram illustrates a flow when an appropriate publication storage and recovery mechanism is configured. Spring Modulith's **Event Publication Registry** helps track publications to transactional listeners and recover incomplete deliveries. By default, it does not turn every listener into exactly-once execution or automatically schedule infinite retries.

From the naming contract perspective:

- `OrderConfirmed` **does not lose its meaning** when a listener fails. Orders has committed the confirmation, while notification is a separate responsibility.
- On redelivery, the consumer sees the **same eventId** and must not duplicate side effects.
- If `OrderCancelled` happens afterward, receiving a delayed `OrderConfirmed` does not allow a consumer to infer that the order is *still* confirmed.
- Events may arrive out of order under asynchronous processing. If ordering affects decisions, the consumer needs a version, a state-machine guard, or a query for current state through an appropriate public API.

### Historical Facts Differ from Current State

Suppose:

~~~text
T1: OrderConfirmed(orderId = A)
T2: OrderCancelled(orderId = A)
T3: Notifications receives OrderConfirmed from T1 again
~~~

At T3, the statement "A was once confirmed" is still true. However, if the policy is not to send a confirmation email after an order has been cancelled, Notifications must have the information and rules to avoid sending an obsolete notification. Inferring current state solely from the name `OrderConfirmed` is wrong.

## 11. Distinguishing Domain Events, Integration Events, and Technical Events

An application can record several kinds of events. Distinguishing them helps with naming and assigning responsibility:

| Event Category | Example | Purpose | Contract Considerations |
| --- | --- | --- | --- |
| **Domain event** | `OrderConfirmed` | Expresses a significant fact within the business domain | Tied to the domain model and business rules |
| **Internal application event** | `OrderConfirmed` published in the Spring context | Passes information between parts/modules of the application | The transport mechanism does not define business meaning |
| **Integration event** | `OrderConfirmed` externalized to another system | Exposes facts to out-of-process consumers | Requires considering versioning, serialization, durability, and access control |
| **Technical/infrastructure event** | `DatabaseConnectionLost` | Monitors infrastructure or operational health | Should not be equated with business facts |

An event can be both a domain event and distributed via Spring application events. When exposing it outside the application, you may need an independent integration contract with schema versioning, externalization configuration, or dedicated mapping.

`OrderConfirmed` should not be renamed to `KafkaOrderConfirmedEvent` just because the transport technology changes. **Business domain names are transport-independent.** Technologies like Kafka, RabbitMQ, or HTTP webhooks are details of the integration layer; the contract may carry different operational requirements while still preserving the meaning of the published fact.

Spring Modulith enables internal event communication and provides publication tracking support. Using `ApplicationEventPublisher` by itself does not imply that a message has been sent to an out-of-process message broker.

## 12. Renaming and Evolving Events Without Breaking Semantics

Once consumers exist, an event contract becomes an API. Changing its name or meaning can affect source code, pending publication records, and external integrations.

### When Should You Keep the Existing Name?

For example, `OrderConfirmed` initially always has `eventId`, `orderId`, and `occurredAt`. Adding an optional field such as `confirmationChannel` may be an acceptable schema change **if** existing consumers and the serialization mechanism remain compatible. Evaluate this carefully, because adding a parameter to a Java `record` also changes its constructor and may require updating callers.

### When Do You Need to Create a New Event?

If `OrderConfirmed` previously meant "the customer just submitted the order", and after a system change it means "the order has been reviewed and approved", that is a **semantic change**, not merely adding a field. You must not keep the same name while silently changing the emission condition.

A sound approach might be:

- Define `OrderPlaced` for the milestone when the customer submits the order.
- Publish `OrderConfirmed` only when the approval step genuinely succeeds.
- Update consumers, stored data, and documentation under a compatibility plan, handling any pending legacy publications.

Renaming the type is only part of the migration; you must account for already persisted events, listeners receiving legacy payloads, and business rules tied to the previous version.

### Do Not Use Overly Generic Events to Avoid Change

An event like:

~~~java
public record OrderStatusChanged(
        UUID orderId,
        String oldStatus,
        String newStatus
) {}
~~~

can be useful for building a generic audit log or read model, but it is a poorly expressive contract when consumers need to know facts like "the order was accepted" or "the order was refunded." It forces consumers to parse status strings and deduce meaning themselves. For significant occurrences, specific events such as `OrderConfirmed` or `OrderRefunded` are usually clearer and more stable.

Not **every** state change is a domain event; updating a column for technical optimization may not be worth publishing across module boundaries.

## 13. Testing to Protect the Promise of an Event Name

Tests should not merely assert "an object of type `OrderConfirmed` was published"; they must prove that **the emission condition matches the documented semantics**.

| Scenario | Expectation |
| --- | --- |
| Order is in a confirmable state; rules pass | Order transitions to `CONFIRMED` and `OrderConfirmed` is published with accurate data |
| Business rules reject confirmation | `OrderConfirmed` is not published as a success outcome |
| Confirmation called repeatedly with no new state transition | No additional event representing a new confirmation is emitted |
| Orders transaction rolls back | No state change is committed; `AFTER_COMMIT` listeners do not execute |
| `@ApplicationModuleListener` fails once | Order remains confirmed; the publication can be tracked and recovered per configuration |
| Redelivery with the same `eventId` | Consumer produces no duplicate side effects |
| `OrderCancelled` occurs after `OrderConfirmed` | Consumer receiving the older event does not overwrite current state with stale data |
| Event contract changes | Verify compatibility with consumers and pending persisted payloads |

### Testing Module Boundaries

Spring Modulith provides an API to verify dependencies between modules. For example:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is an architectural check to catch module boundary violations supported by the tooling. It does not prove that events carry accurate business semantics; use case and listener tests are still required. You can use `@ApplicationModuleTest` and Spring Modulith's event testing utilities depending on your project's version.

**Post-commit test note:** if a test is wrapped in an auto-rolling-back transaction, an `AFTER_COMMIT` listener may never run. Intentionally design tests that commit and await asynchronous results using a condition with a finite timeout instead of a fixed `Thread.sleep(...)`.

## 14. Naming Practice Exercises

### Exercise 1: Reading a Business Requirement

A ticket booking system has these steps:

1. Customer clicks "Hold Seat".
2. System confirms the seat is successfully held.
3. Customer pays via the payment gateway.
4. E-ticket is issued.
5. Ticket email is sent successfully.

Propose event names for **the facts that occurred**, such as `SeatReserved`, `PaymentCaptured`, `TicketIssued`, `TicketEmailSent`. For each name, write its publication condition and specify what **must not be inferred**. Do not equate "customer clicked Hold Seat" with "seat has been successfully held."

### Exercise 2: Critiquing Legacy Names

A codebase has these events:

~~~text
OrderProcessEvent
UpdatePointsEvent
PaymentDoneEvent
CustomerChangedEvent
~~~

Answer the following:

- Which events take the form of a command?
- Which events lack a clear business milestone?
- Which conditions must be clarified with the domain owner before renaming?
- If replaced with specific events, which listeners might no longer share the same contract?

### Exercise 3: Writing a Complete Contract

For `RefundCompleted`, define the publisher, trigger, effective condition, `refundId`/`orderId`, refunded amount, occurrence timestamp, and duplicate handling. Consider whether "refund request approved" and "refund transfer completed" represent the same milestone.

### Exercise 4: Verifying with Tests

Write two business tests: one for successful order confirmation and one for rejected confirmation. The tests must assert both state and the presence/absence of the corresponding event; then add a test verifying the listener is idempotent when receiving the same event ID again.

## 15. Review Checklist Before Publishing an Event

Before making an event contract public to other modules, review:

- [ ] Does the name describe **a fact that has occurred**, rather than a command to consumers?
- [ ] Are the subject and business milestone clear enough to write an "is published if and only if..." sentence?
- [ ] Does the terminology match the ubiquitous language without mixing up "placed", "confirmed", "paid", and "completed"?
- [ ] Is the publisher the module that owns the fact and controls its emission condition?
- [ ] Does the event avoid claiming more than the confirmed business outcome?
- [ ] Is the payload small and immutable in contract terms, with identifiers/timestamps and snapshot data accurately described?
- [ ] Are consumers free from importing internal entities or repositories of the publisher?
- [ ] Have rollback, duplicates, late processing, and stale data been addressed?
- [ ] Are schema or semantic changes managed like API changes?
- [ ] Are there tests proving the publisher emits the event only when semantic conditions are met?

## 16. Key Takeaways

**An event name is a commitment to a business fact.** `OrderConfirmed` must mean the same thing whether the consumer is Fulfillment, Notifications, or Loyalty. Event publication, delivery to listeners, retries, and successful processing are distinct technical stages that do not alter the meaning of the confirmed fact.

In Spring Modulith, designing clear event names alongside public contracts lets modules communicate via application events with reduced coupling. Reliable event delivery requires pairing this with post-commit transactions, an event publication registry when appropriate, controlled retries, idempotent consumers, and tests covering emission conditions. Those mechanisms support enforcing event semantics; they do not replace defining those semantics accurately from the start.
