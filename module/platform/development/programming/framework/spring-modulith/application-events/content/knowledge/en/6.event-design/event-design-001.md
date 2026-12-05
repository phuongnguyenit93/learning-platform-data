# Naming Events in Spring Modulith Design

## 1. Naming an event is designing a business contract

When the **Orders** module publishes the `OrderConfirmed` event, the **Notifications** module can begin preparing notifications, the **Fulfillment** module can prepare shipping tasks, and the **Reporting** module can update reports. Receiving modules do not need to call into Orders' internal code to learn the confirmation result.

This mechanism is part of **SPRING_MODULITH_APPLICATION_EVENTS**: organizing inter-module communication using application events to reduce coupling and protect business boundaries. However, a poorly named event causes consumers to misinterpret the same information. For example, `OrderProcessed` might be understood as the order having been created, paid, packed, or delivered.

Therefore, **an event name must describe a sufficiently specific business fact that has already occurred and is guaranteed by the publishing module**. This is a public contract: consumers are entitled to rely on what the event's name and documentation assert, but must not infer additional business steps that have not yet completed.

This lesson belongs to the **Event Design** section. The focus is on the process of choosing and reviewing event names when writing Java/Spring Modulith code, from selecting business nouns and verbs to handling ambiguous names, failure events, public names across modules, and renaming when consumers already exist.

### Expected outcomes

After this lesson, you will be able to:

- Turn a business requirement into an event name expressing **a fact that has occurred**.
- Distinguish event names from command names, state names, technical callbacks, and consumer actions.
- Choose sufficiently precise business milestones and vocabulary to avoid misunderstandings across modules.
- Apply a consistent naming convention across Java, packages, and integration contracts.
- Identify cases where arbitrary renaming should be avoided because the event is already an API between modules.
- Evaluate event names using examples, checklists, and tests for publishing conditions.

## 2. The first rule: name what has happened

A common naming structure in Java is:

```text
<BusinessSubject><PastTenseOrPastParticiple>
```

Examples:

| Event name | Assertion communicated by the event |
| --- | --- |
| `OrderPlaced` | The order has been placed by the customer as defined by the system |
| `OrderConfirmed` | The order has been confirmed by the system |
| `PaymentAuthorized` | The transaction has been approved at the authorization step |
| `PaymentCaptured` | The fund capture operation has been confirmed by the payment system |
| `InventoryReserved` | The requested quantity of goods has been successfully reserved |
| `InvoiceIssued` | The invoice has been issued |
| `ShipmentDispatched` | The shipment has been handed over to the carrier/shipping stage |
| `SubscriptionCancelled` | The subscription has been cancelled according to business policy |

A type name can use `PascalCase`, and the verb part usually expresses the outcome in the past tense. This is a **readability convention**, not a Java language or Spring Modulith constraint. What matters is that the name is consistent with the domain's vocabulary (*ubiquitous language*) and sufficiently precise.

Try phrasing the name as a completed statement:

> `InventoryReserved` means the required inventory quantity has been successfully reserved for a specific request.

If the statement is genuinely true after the event is published, the name is well-founded. If the inventory has only **been requested for reservation**, the name `InventoryReserved` is premature.

### Do not rely on the `Event` suffix to create semantics

Both `OrderConfirmed` and `OrderConfirmedEvent` can be valid type names. However, `OrderEvent`, `ProcessOrderEvent`, and `DataChangedEvent` remain ambiguous even with the `Event` suffix.

A convention should establish consistency across the entire module. For instance, a team might use `OrderConfirmed` for all domain events and only add `Event` to infrastructure notifications if genuinely needed. Avoid mixing `OrderConfirmed`, `PaymentCapturedEvent`, and `ShipmentDispatchedMessage` when those suffixes do not carry distinct technical meanings.

## 3. Distinguishing events, commands, states, and listener actions

The following four naming forms can coexist, yet they represent different concepts:

| Type | Question | Example | Owner |
| --- | --- | --- | --- |
| **Command** | “What should be done?” | `ConfirmOrder` | Module handling the confirmation request |
| **State** | “What state is it in?” | `OrderStatus.CONFIRMED` | Order aggregate |
| **Event** | “What has happened?” | `OrderConfirmed` | Orders module |
| **Consumer action** | “After learning that fact, what do I do?” | `sendConfirmationEmail()` | Notifications module |

Three principles follow from this:

1. **Events do not command consumers.** `SendConfirmationEmail` is a command/task; the publisher should publish `OrderConfirmed` when the business fact is that the order has been confirmed.
2. **An event is not simply a state field.** `CONFIRMED` is merely a current value, whereas `OrderConfirmed` records a milestone that occurred. If the order is later cancelled, `OrderConfirmed` remains a historical fact.
3. **An event should not be named after a technical callback that has no business meaning.** `OrderRepositorySaved` is no substitute for `OrderPlaced` or `OrderConfirmed`.

A name like `OrderConfirmationRequested` **can** be a valid event if the system has successfully recorded a confirmation request and the fact that “the request was received” itself has business meaning. However, it is not synonymous with `OrderConfirmed` and does not allow consumers to assume the request has been approved.

~~~mermaid
flowchart TD
    A["Command: ConfirmOrder"] --> B{"Are confirmation conditions valid?"}
    B -->|"No"| C["Reject / business response"]
    B -->|"Yes"| D["Orders transitions state to CONFIRMED"]
    D --> E["Event: OrderConfirmed"]
    E --> F["Notifications: schedule notification"]
    E --> G["Fulfillment: prepare processing"]
~~~

## 4. A six-step process for choosing an event name

Naming before clearly defining the business semantics often leads to generic names like `OrderUpdated`. The following process helps move from a business story to a verifiable name.

### Step 1 — Identify the module that owns the fact

Ask yourself: **which module has the authority to confirm what happened?**

- `OrderConfirmed`: the Orders module.
- `PaymentCaptured`: the Payments module or a payment integration module that has verified the result.
- `InventoryReserved`: the Inventory module.
- `ShipmentDelivered`: the Shipping/Fulfillment module, depending on actual domain organization.

A consumer should only react to events owned by the publisher. For example, the Notifications module should not publish `OrderConfirmed` merely because it sent a confirmation email; it does not have the authority to decide order state.

### Step 2 — Choose the exact business milestone

You need to know the **before** state, the action or condition **causing the transition**, and the **after** state.

Example order lifecycle:

~~~text
DRAFT --(customer submits order)--> PLACED
PLACED --(accepted)--> CONFIRMED
CONFIRMED --(fully delivered)--> COMPLETED
~~~

If `OrderPlaced` is already published when the customer submits the order, do not reuse `OrderPlaced` for the step where the order is approved. These two events are distinct milestones that can carry different meanings for Inventory, Payments, and Notifications.

### Step 3 — Write a sentence following the “has happened” template

Verification template:

> “After [business condition] succeeds, [subject] has [outcome], so the [owner] module publishes [EventName].”

Example:

> “After the payment gateway confirms capture succeeded, the transaction has been captured, so Payments publishes `PaymentCaptured`.”

If there is no evidence that capture succeeded, do not publish that event, even if an HTTP request was sent or a timeout occurred.

### Step 4 — Choose nouns and verbs from the ubiquitous language

- **Nouns** are typically `Order`, `Payment`, `Invoice`, `Shipment`, `Subscription`.
- **Verbs/outcomes** are `Placed`, `Confirmed`, `Captured`, `Issued`, `Dispatched`, `Cancelled`.
- Use English consistently if the codebase's class names are in English; Vietnamese documentation explains the business domain without constantly changing class names.
- If the domain has multiple kinds of orders or multiple concepts sharing the same name, add a **meaningful** qualifier such as `PurchaseOrderApproved`, `ReturnRequestApproved`.

There is no need to name every event using a technical noun like `Entity` or `Record`. Readers should immediately recognize the **business object** in the name.

### Step 5 — Eliminate assumptions or unconfirmed actions

Ask:

- Does this name accidentally claim payment is complete when it was only authorized?
- Does it describe a consumer task rather than a publisher fact?
- Does it overstate the outcome after a timeout or a “pending” result?
- Does it lead consumers to think all other modules have finished processing?

If yes, rename it or split it into events for different milestones.

### Step 6 — Test the name with at least two consumers

Suppose Orders publishes `OrderConfirmed`. Ask a Fulfillment developer and a Reporting developer what they understand from it. If both understand “Orders has accepted the order” and do not assume the order has been shipped or paid, the name has high reusability.

A name like `StartShippingEvent` might make sense to Shipping but is meaningless to Reporting; it also makes Orders dictate Shipping's work. Use `OrderReadyForFulfillment` only when **ready for fulfillment** is a business milestone defined by Orders, with clear criteria.

## 5. Recommended naming conventions for teams

The following conventions can be included in a module's code review standards:

| Rule | Prefer | Avoid | Reason |
| --- | --- | --- | --- |
| Java type name | `OrderConfirmed` | `order_confirmed` | Follows PascalCase convention |
| Occurred milestone | `PaymentCaptured` | `CapturePayment` | Distinguishes event from command |
| Specific meaning | `InvoiceIssued` | `InvoiceProcessed` | Avoids ambiguous verbs |
| Clear subject | `SubscriptionCancelled` | `Cancelled` | Does not omit the business noun |
| No consumer coupling | `OrderConfirmed` | `SendOrderMail` | Publisher does not control listeners |
| No transport coupling | `InventoryReserved` | `KafkaInventoryReserved` | Event is a business contract |
| No ORM details | `CustomerAddressChanged` | `CustomerRowUpdated` | Avoids leaking persistence |
| No cryptic abbreviations | `PaymentCaptured` | `PmtCptdEvt` | Easy to read and search |
| Name must match publish condition | `RefundCompleted` when refund is finished | `RefundCompleted` immediately upon request | Prevents incorrect consumer processing |

### Should you add the `Event` suffix?

If the team prefers, either `OrderConfirmedEvent` or `OrderConfirmed` can be used. What needs to be agreed upon is:

- The suffix does not replace the part of the name that expresses the fact.
- A suffix can help distinguish types when a codebase already has classes with similar names, but it should not be used to mask package boundaries.
- Once modules already import public type names, changing conventions wholesale can create unnecessary migration work. Prioritize consistency, practical benefit, and contract compatibility.

### Should you use `Created`, `Updated`, or `Deleted`?

These names are **not syntactically wrong**. They may be sufficient if the event is genuinely for technical auditing or a broad data-change event. However, for business communication between modules, try to describe the specific occurrence more precisely:

- `OrderCreated` may merely mean creating a row or initializing a draft order; `OrderPlaced` clearly states the customer placed the order.
- `CustomerUpdated` does not indicate whether the customer's address, email, or status changed; `CustomerAddressChanged` is clearer when that is the milestone to react to.
- `InvoiceDeleted` may be a data operation; in many accounting workflows, the appropriate business concept may be `InvoiceVoided`, depending on actual policy.

Do not rename something into a “business-sounding” phrase if the team has not yet precisely defined the publishing condition. Ask the domain owner to choose the right terminology.

## 6. Renaming table by real-world scenario

| Proposed name | Clarification needed | Suggested name once clarified |
| --- | --- | --- |
| `OrderProcessing` | Has the order been accepted or merely queued? | `OrderAcceptedForProcessing` or `OrderQueued` |
| `OrderCompleted` | Does “completed” mean delivered or file closed? | `ShipmentDelivered` or `OrderClosed` if the domain confirms that meaning |
| `PaymentSuccess` | Auth, capture, or settlement? | `PaymentAuthorized`, `PaymentCaptured`, `PaymentSettled` |
| `StockUpdated` | Was inventory reserved, deducted, or released? | `InventoryReserved`, `InventoryDeducted`, `InventoryReleased` |
| `CustomerEvent` | What did the customer do? | `CustomerRegistered`, `CustomerEmailChanged` |
| `CreateShipment` | Is it just commanding shipment creation? | `OrderReadyForFulfillment` if conditions are genuinely met |
| `InvoiceSaveEvent` | Just saving data or issuing the invoice? | `InvoiceIssued` if already issued |
| `PaymentFailed` | Declined or just timed out with unknown outcome? | `PaymentDeclined` when declination is confirmed |
| `SendEmailDone` | Queued, accepted by email provider, or actually delivered? | `EmailQueued`, `EmailAcceptedByProvider`, or `EmailDelivered` based on evidence |
| `RetryOrderEvent` | Retry is a technical operation—what is being retried? | Keep the original event and retry publication; only create a new business event if a new fact occurred |

A new name is only valid when the **actual meaning of the event** matches the name. The table above is a guide for analysis, not an automatic string-based renaming rule.

## 7. End-to-end example: naming order payment milestones

Suppose a customer buys a product through the flow: place order, request payment, payment gateway authorizes, capture funds, reserve inventory, and ship.

~~~mermaid
flowchart TD
    A["Orders: OrderPlaced"] --> B["Payments: PaymentInitiated"]
    B --> C{"Payment provider confirms?"}
    C -->|"Authorized"| D["Payments: PaymentAuthorized"]
    D --> E["Payments: PaymentCaptured"]
    C -->|"Declined"| F["Payments: PaymentDeclined"]
    E --> G["Orders: OrderPaid"]
    G --> H["Inventory: InventoryReserved"]
    H --> I["Fulfillment: ShipmentPrepared"]
    I --> J["Fulfillment: ShipmentDispatched"]
~~~

The diagram illustrates only one possible journey. Do not assume every payment provider or every business goes through these exact milestones, or that all of them are always processed automatically in sequence.

### Which name reflects which module's fact?

- `OrderPlaced` belongs to Orders and describes order placement.
- `PaymentInitiated` belongs to Payments and only asserts that a payment request has been initiated/recorded.
- `PaymentAuthorized` and `PaymentCaptured` are **two different milestones** in the payment workflow.
- `OrderPaid` can belong to Orders if Orders defines “paid” based on confirmed payment data; it is not automatically synonymous with `PaymentSettled`.
- `InventoryReserved` belongs to Inventory and only asserts inventory reservation, not delivery.
- `ShipmentDispatched` should only be published when the shipping handover is genuinely complete as defined by Fulfillment.

If there is only a single payment milestone that the business considers “funds collected successfully,” you can simplify the events, but you must clearly document **what that single milestone is**.

### Three similarly named events with different meanings

```text
PaymentRequested    : payment processing request has been recorded
PaymentAuthorized   : funds/authorization confirmed according to provider rules
PaymentCaptured     : capture confirmed successful by the provider
```

If a Logistics listener prepares shipment upon hearing `PaymentRequested`, it could ship goods before the customer has paid. Thus, naming conventions help protect business invariants, not just make code look pretty.

## 8. Where should event types be placed in Spring Modulith?

With the default module detection convention, a module typically corresponds to a direct subpackage under the application's root package. Event types intended for other modules should belong to the **module's public API** or a clearly declared named interface.

Example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java             # public contract
│   └── internal
│       ├── OrderApplicationService.java
│       ├── Order.java
│       └── OrderRepository.java
├── notifications
│   └── internal
│       └── OrderConfirmedListener.java
└── fulfillment
    └── internal
        └── OrderConfirmedListener.java
```

The type name `com.example.shop.orders.OrderConfirmed` indicates **the module that owns the contract**. There is no need to place the class in `orders.internal` and have Notifications import it; doing so makes the consumer depend on another module's implementation detail.

If the team prefers placing events in an `orders.events` package, this package can be exposed using Spring Modulith's `@NamedInterface` in `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Then `OrderConfirmed` resides in a public package named `events`. Package organization must align with the actual module configuration; not every subpackage automatically belongs to Spring Modulith's public API.

### Event names and Java package names do not have the same job

The **class** name answers “what fact just happened?” The **package** name answers “who owns the fact, and where is the API located?” Both are needed to express boundaries.

For example, an event does not need to be renamed `OrdersOrderConfirmed` if the `orders` package already establishes the context. However, if two contexts both have an `OrderConfirmed` with different meanings, using separate packages/namespaces is necessary; do not force them to share a single contract just because they share a simple name.

## 9. Java event model with a business-reflective name

Example for the “order has been confirmed” event:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Separate three layers of identification:

- **Type name** `OrderConfirmed`: the kind of business fact.
- **`eventId`**: identifier for a specific event occurrence; redelivering that exact event must preserve the same ID.
- **`orderId`**: identifier of the related aggregate; one Order can publish multiple event types across different business milestones.

`occurredAt` records when the publisher recorded the event. It is useful for tracing, though it does not by itself guarantee processing order across asynchronous listeners. When per-aggregate ordering is truly required, design an appropriate version/sequence mechanism aligned with the state owner.

All fields should have clear definitions: `confirmedAmount` is the amount finalized at the confirmation milestone, and should not be used as an always-synchronized current total. The payload is data about a fact at the time of publication; avoid passing full JPA entities or mutable objects to other modules.

## 10. Names must match the publishing point and transaction

Look at the publisher:

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (order.isConfirmed()) {
            return; // No new state transition.
        }

        order.confirm(); // May reject if domain conditions are not yet valid.
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(), order.getId(), Instant.now(clock)
        ));
    }
}
```

The example assumes types `Order`, `OrderRepository`, and a `Clock` bean already exist. `Order.confirm()` is responsible for checking business rules before changing state. The publisher only creates `OrderConfirmed` after the domain confirmation call succeeds.

**Key point to remember:** `events.publishEvent(...)` runs inside the open transaction, so calling publish does not yet mean the transaction has committed. If consumers need to react **after Orders' state has committed**, you can use a transactional event listener in the `AFTER_COMMIT` phase or `@ApplicationModuleListener`.

Example listener in Notifications:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderConfirmed;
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
        notifications.scheduleIfAbsent(event.orderId(), event.eventId());
    }
}
```

`@ApplicationModuleListener` supports running the listener asynchronously, after commit, and in its own transaction. `scheduleIfAbsent` is an illustrative method that must be implemented according to Notifications' rules, with idempotency protection and appropriate delivery status tracking.

If Orders rolls back, a post-commit transactional listener should not process `OrderConfirmed` as a committed fact. If Orders commits but Notifications fails, the name `OrderConfirmed` remains accurate: a notification failure does not alter the fact that the order was confirmed.

### Do not name an event after the listener's outcome

A listener receives `OrderConfirmed` to **schedule** an email. Do not call the incoming event `OrderConfirmationEmailSent` because that name asserts an action that has not happened yet. Only when Notifications actually completes a milestone can it publish an event from its own domain, such as `OrderConfirmationEmailQueued` or `OrderConfirmationEmailAcceptedByProvider`, with clear publishing criteria.

## 11. Event names in error handling, retries, and republication

An event is a business assertion; publication is a technical process. The two concerns have different names:

| Entity | Example | Corresponding question |
| --- | --- | --- |
| Domain event | `OrderConfirmed` | Has the order been confirmed? |
| Publication record | A publication awaiting processing by Notifications | Has that consumer finished processing the event? |
| Retry attempt | Redelivery attempt for `OrderConfirmed` | Does the failed publication need to be retried? |
| Consumer state | `Notification.status = PENDING` | What step is the Notifications module at? |

**Do not create a new event named `OrderConfirmedRetry` just because a consumer failed to process it.** Reprocess the publication of the **same** event, keep the original `eventId`, and protect the consumer against duplicate delivery.

In Spring Modulith, the **Event Publication Registry** can help track publications to transactional listeners and incomplete publications when an appropriate persistence mechanism is configured. The system can perform retries/republication according to the capabilities and configuration of the version in use. The registry does not by itself guarantee exactly-once delivery, because a consumer can still receive the event again after completing partial processing.

If Payments needs to announce that a transaction was **declined for a business reason**, `PaymentDeclined` can be a separate event. If an HTTP call times out and it is unknown whether the transaction succeeded or failed, do not publish `PaymentFailed` as a definitive assertion before reconciling the outcome.

The name `PaymentFailed` is only appropriate when the team clearly defines which final outcome constitutes failure and has evidence that that outcome occurred. Similarly, `ShipmentDeliveryFailed` needs to distinguish a failed delivery attempt from an entire order being undeliverable.

## 12. Handling meaning changes, renaming, and versioning

Once an event is subscribed to by other modules, its name, payload, and publishing conditions become an API. Renaming a Java class changes imports and can affect serialized data of stored publications.

### When only documentation clarification is needed

`OrderPlaced` is published after Orders successfully accepts an order. The team adds a new consumer to build reports without changing the business milestone. You can keep the name unchanged and clarify the contract documentation, fields, and tests.

### When milestones must be split

Initially, the system used `OrderCompleted` for when an order was packed. Later, the business added a delivery step and “completed” came to mean delivered. Keeping the same name for two different meanings will break existing listeners.

You can choose:

- `OrderPacked` when packing is complete.
- `ShipmentDelivered` when delivery is confirmed successful.
- `OrderCompleted` only when Orders' completion criteria are met and publicly defined.

Transitioning should include analyzing existing consumers, the retention period of old publications, stored event data, serialization, and an appropriate migration strategy. Do not mechanically rename via find-and-replace and assume the contract has been safely migrated.

### Event names and versioning in integration events

For internal-only events, stable business names and schema management are generally preferred over appending version suffixes to every type. If events are published to Kafka/a broker for external systems, a convention such as `order.confirmed.v1` in the message type or metadata may be useful depending on the integration contract; **transport schema version differs from business meaning**.

Do not create `OrderConfirmedV2` just to add a field in Java if compatibility mechanisms can still be maintained. However, when **the meaning of the business milestone changes**, review the contract—you may need a different name rather than merely bumping a version number.

## 13. Naming generic events and audit events

Not every event requires rich domain semantics. An audit system may need to record every state change:

```java
public record OrderStatusChanged(
        UUID eventId,
        UUID orderId,
        String previousStatus,
        String newStatus
) {}
```

The name `OrderStatusChanged` describes a generic change and can suit auditing or a read model. However, if Fulfillment needs to know “paid,” do not force it to compare `newStatus.equals("PAID")` and infer all the rules itself. A specific event like `OrderPaid` usually conveys the right meaning for business logic depending on that milestone.

You can use two different event types if there are genuinely two purposes:

- A generic event for auditing or data synchronization.
- A specific business event for meaningful communication with other modules.

This is a design choice, not a requirement to publish **two events for every change**. The key is to avoid unnecessary duplication and clearly define which publisher owns each contract.

### Domain events differ from technical events

A technical event like `DatabaseConnectionLost` can be used for monitoring, whereas `OrderConfirmed` is a business fact. Do not place both in the same namespace meant for “domain events” if their consumers and policies differ.

Likewise, do not rename `OrderConfirmed` to `KafkaOrderConfirmed` just because the transport mechanism changes. Spring application events are in-process by default; if externalization outside the application is needed, additional integration mechanisms can be used while still preserving the semantic name.

## 14. Testing the correctness of event names

A name is only valuable when code publishes the event at the right moment. Tests should verify **both the business conditions and the published event**:

| Scenario | Expectation |
| --- | --- |
| Order is eligible for confirmation and transaction commits | An `OrderConfirmed` corresponding to the successful confirmation is present |
| Order is invalid | `OrderConfirmed` is not published as an occurred fact |
| Calling `confirm` a second time without state change | No new confirmation event is published |
| Two concurrent confirmation requests | Concurrency control protects the invariant, avoiding duplicate business events |
| Transaction rolls back | `AFTER_COMMIT` listener does not process the rolled-back confirmation |
| Publication is redelivered | Listener is idempotent and does not duplicate side effects |
| Event arrives late after `OrderCancelled` | Consumer does not infer current state solely from the old event |
| Name or trigger changes | Cross-module contract tests are updated alongside a migration strategy |

One way to verify module boundaries is with Spring Modulith:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void dependenciesStayWithinModuleAPIs() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Architecture tests help detect certain kinds of boundary violations (for example, a consumer importing an internal type). However, they **do not** prove that `OrderConfirmed` is only published when confirmation succeeds. Business and integration tests are also required.

For post-commit and asynchronous processing, use tests that wait for **the eventual condition with a finite timeout**. Do not assume the listener has finished as soon as `publishEvent` returns. If a test is wrapped in a self-rolling-back transaction, `AFTER_COMMIT` listeners may not execute.

## 15. Practice exercises: naming from business descriptions

### Exercise 1 — Course enrollment system

Workflow:

1. A student submits an enrollment request.
2. The platform accepts the enrollment.
3. Payment is confirmed.
4. The student is granted access.
5. The student completes the course.

Names such as `EnrollmentRequested`, `EnrollmentAccepted`, `PaymentCaptured`, `CourseAccessGranted`, and `CourseCompleted` can be proposed, **but only use each name when the milestone matches the description**. Write for each name: owning module, publishing condition, and one thing consumers must not infer.

### Exercise 2 — Fixing ambiguous names

Given the list:

```text
UpdateOrderEvent
PaymentDoneEvent
NotifyCustomerEvent
InventoryUpdatedEvent
ShipmentProcessEvent
```

For each name, identify: is this a command or an event? What actually happened? Which consumers care? Then propose one or more new names based on identified milestones, avoiding guesswork renaming.

### Exercise 3 — Should a “failed” event be published?

A provider returns an HTTP timeout when the system calls payment capture. Discuss why `PaymentCaptureFailed` **cannot be concluded** solely from a timeout; propose a state to track the unknown result and a reconciliation mechanism. When the provider returns a definite rejection, what event name is more appropriate?

### Exercise 4 — Adding a new consumer

Orders publishes `OrderConfirmed` for Notifications. Now the team wants the Loyalty module to award points once the order is paid. Should Loyalty rely on `OrderConfirmed`? What is the condition for awarding points? Is an event from Payments or `OrderPaid` from Orders needed? The answer must be grounded in business semantics, not the desire to reuse an existing name.

## 16. Checklist for reviewing event names

Before merging a new event contract, reviewers can use the following list:

- [ ] The name expresses a business fact **that has occurred**, without commanding consumers.
- [ ] It has a clear business noun/subject.
- [ ] The verb/outcome is used consistently with domain terminology.
- [ ] The publishing milestone is specific, expressible as “published only when…” and testable against that statement.
- [ ] The publisher is the module that owns the fact; consumers do not import internal repositories/entities.
- [ ] Does not conflate “requested,” “processing,” “approved,” and “completed.”
- [ ] The name does not couple itself to email, broker, retry, or implementation details outside the business fact.
- [ ] The payload contains only necessary information and clearly states the meaning of the data at publication time.
- [ ] Rollback, duplicate delivery, and late processing conditions are properly understood.
- [ ] If consumers already exist, name/meaning changes have been assessed for compatibility and migration.

**Key takeaway:** `OrderConfirmed` does not mean “please confirm the order,” “the order is still currently confirmed,” or “the email was sent.” It means: **Orders confirmed the order at a defined business milestone**. A clear event name helps Spring Modulith keep modules loosely coupled, while post-commit transactions, the registry, retries, idempotency, and testing ensure that message is processed reliably.
