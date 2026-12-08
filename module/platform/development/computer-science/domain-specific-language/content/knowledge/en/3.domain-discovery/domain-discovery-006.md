# Events and States

When modeling a domain with a Domain-Specific Language (DSL), two fundamental concepts are **event** and **state**. An event describes something that has happened or has just been recorded in the domain; a state describes the current situation of an object at a point in time. For example, `OrderPlaced` is an event indicating an order was placed, while `PendingPayment` may be the current state of that order.

Clearly distinguishing these two concepts helps the DSL accurately represent domain processes and behavior. Events are typically inputs that trigger processing or mutate data. States indicate which stage an object is in, which actions are permitted, and which conditions must be satisfied before advancing to the next stage. In a process-modeling DSL, event and state models often combine into a state machine or an event-driven processing flow.

## 1. Events in the Business Domain

An event is a domain-meaningful occurrence that happens at a point in time and may be of interest to the system or users. Events are typically named in the past tense, such as `OrderPlaced`, `PaymentReceived`, `ShipmentDispatched`, or `AccountSuspended`.

An event may be emitted by a user, an external system, a device, a recurring schedule, or the result of the application's own processing. Examples:

- A customer submits an order request.
- A payment gateway confirms receipt of funds.
- A warehouse records that a shipment has been dispatched.
- The system detects that a contract term has expired.
- A staff member approves an application.

An event expresses what has already happened, rather than merely describing an intent or a command to execute. `PaymentReceived` means payment has been recorded; `ReceivePayment` would be a request or command asking the system to process payment. This distinction matters because a request can be rejected or fail, whereas an event confirms an outcome that occurred.

### 1.1. Structure of an Event

An event typically contains the following information:

- **Identifier:** a unique ID identifying one occurrence of the event.
- **Event type:** a name conveying meaning, such as `PaymentReceived`.
- **Related object:** the order, account, contract, or entity affected.
- **Event payload:** values needed to describe what happened, such as amount and transaction ID.
- **Timestamp:** when the event occurred or was recorded by the system.
- **Source:** the user, service, device, or system that produced the event.
- **Correlation context:** a request ID, transaction session, or workflow ID linking the event to other events.

For example, a payment event can be represented as data:

```json
{
  "eventId": "evt-1042",
  "type": "PaymentReceived",
  "orderId": "order-582",
  "amount": 1250000,
  "currency": "VND",
  "occurredAt": "2026-11-15T08:30:00+07:00",
  "source": "payment-gateway"
}
```

This is an illustrative structure. A DSL may offer more concise syntax, yet still needs to specify which fields are required, data types, units, time zones, and how invalid data is handled.

### 1.2. Events and Commands

A command expresses a request to perform an action; an event expresses a result or fact that has occurred. A command can be accepted or rejected. If accepted and processed successfully, it may produce one or more events.

| Concept | Meaning | Example |
|---|---|---|
| Command | Request the system to do something | `PlaceOrder` |
| Event | Record that something has happened | `OrderPlaced` |
| State | Current situation of an object | `PendingPayment` |
| Query | Request to read information | `GetOrderStatus` |

For example, a customer sends a `PlaceOrder` command. The system validates data and inventory. If the order is valid, the system records an `OrderPlaced` event; the order's state may then transition to `PendingPayment`. If inventory is insufficient, the command may be rejected and no `OrderPlaced` event is emitted.

A DSL can represent both commands and events, but it should not use the same name or semantics for both. If readers cannot tell whether a statement is a request or a notification of an already-occurred outcome, understanding the processing flow becomes difficult.

## 2. States of Domain Objects

A state describes the current situation of an object at a given time. It is usually determined from recorded data and processed events. An order can be in states `Draft`, `PendingPayment`, `Paid`, `Shipped`, `Delivered`, or `Cancelled`.

States help the system answer questions such as:

- What stage of the process is the object currently in?
- Which actions are allowed at this stage?
- Which conditions must be met to advance to the next stage?
- Is the object finished or awaiting processing?

Not every attribute of an object is a state in a state machine. Customer name, shipping address, and notes are descriptive data. `PendingPayment` and `Shipped` are process states because they determine stages and valid transitions. In some domains, attribute values can also determine state—for example, a negative account balance leading to state `Overdrawn`.

### 2.1. Current State and History

Current state is the active status at the time of observation. History is the collection of events or changes that occurred previously. Two orders might both be in state `Paid` yet have different histories: one paid by card, the other by bank transfer.

Current state is usually suited for quick display or checking the next allowed action. History is necessary when explaining why an object reached that state, auditing changes, or reconstructing a processing sequence. A system may store both current state and event history.

### 2.2. Single State and Composite State

An object may hold a single state at any given time—for example, an order is in only one of `Draft`, `PendingPayment`, `Paid`, or `Cancelled`. However, real systems often track multiple independent aspects. An order may be paid yet not packed; payment has state `Settled`, while fulfillment has state `Preparing`.

When multiple aspects have independent lifecycles, model them as separate state machines or separate state attributes rather than creating an oversized list of combined states such as `PaidAndPreparing`, `PaidAndShipped`, `UnpaidAndPreparing`, etc. Separating them reduces combinatorial explosion and clarifies each process's responsibility.

## 3. Relationship Between Events and States

Events and states relate through a fundamental rule: an event processed in the context of the current state can produce a new state. However, not every event changes state. An event like `CustomerViewedOrder` might only be logged for analytics, whereas `PaymentReceived` can transition an order from `PendingPayment` to `Paid`.

This relationship can be described by a state transition function:

\[
S_{t+1} = \delta(S_t, E_t, C_t)
\]

Where:

- \(S_t\) is the state before processing.
- \(E_t\) is the received event.
- \(C_t\) is the context or data required for evaluation.
- \(\delta\) is the state transition rule.
- \(S_{t+1}\) is the state after processing.

If an event is invalid in the current state, the system may reject processing, place the event in a holding queue, or apply a recovery policy. The handling behavior must be defined in the DSL semantics.

Example:

| Current State | Event | Next State |
|---|---|---|
| `Draft` | `OrderSubmitted` | `PendingPayment` |
| `PendingPayment` | `PaymentReceived` | `Paid` |
| `Paid` | `ShipmentDispatched` | `Shipped` |
| `Shipped` | `DeliveryConfirmed` | `Delivered` |
| `Draft` | `OrderCancelled` | `Cancelled` |
| `PendingPayment` | `OrderCancelled` | `Cancelled` |

This table is part of a state model. It shows which transitions are permitted. For example, `DeliveryConfirmed` should not move an order from `PendingPayment` to `Delivered` if the process requires payment and shipping to occur in order.

## 4. Finite-State Machines

A Finite-State Machine (FSM) is a model consisting of a finite set of states and transitions between them. A state machine typically includes:

- The set of possible states.
- An initial state.
- Events or conditions that trigger transitions.
- Rules determining the next state.
- One or more terminal states, if the process has an end point.

State machines help a DSL describe object lifecycles visually and clearly. Authors can declare states and transitions instead of scattering conditional branches throughout application code.

Example order lifecycle diagram:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: OrderSubmitted
    PendingPayment --> Paid: PaymentReceived
    PendingPayment --> Cancelled: OrderCancelled
    Draft --> Cancelled: OrderCancelled
    Paid --> Shipped: ShipmentDispatched
    Shipped --> Delivered: DeliveryConfirmed
    Delivered --> [*]
    Cancelled --> [*]
```

The diagram shows `Delivered` and `Cancelled` as terminal states in the illustrative workflow. A real system might add states for refund, delivery failure, or return requests. During design, determine whether a terminal state can be reopened and which events are allowed afterward.

### 4.1. Initial and Terminal States

The initial state is the state an object receives when created or when the process starts. A terminal state indicates the process has finished with a defined outcome. A process can have multiple terminal states, such as `Completed`, `Rejected`, and `Cancelled`.

Do not assume that every state whose name sounds final is immutable. A `Cancelled` order might be reopened under a special policy; an `Approved` application might be revoked if new information emerges. If such transitions exist, the DSL needs to declare the conditions and permissions explicitly.

### 4.2. Guarded Transitions

An event may be valid only when a guard condition is satisfied. For example, `ShipmentDispatched` is accepted only when the order is paid and the warehouse has confirmed sufficient reserved stock.

```text
transition Paid -> Shipped
    on ShipmentDispatched
    when inventory.reserved == order.itemCount
```

The `when` condition decides whether the transition is allowed. If the condition is not satisfied, the system must define the response: reject the event, defer processing, or emit a business result such as `ShipmentBlocked`. Do not silently ignore the event, or operators will struggle to understand why the process is stuck.

### 4.3. Transition Actions

A transition may trigger side actions, such as recording payment timestamp, creating a packing request, or sending a notification. The DSL should separate transition conditions, state changes, and side effects so they can be verified and controlled.

```text
transition PendingPayment -> Paid
    on PaymentReceived
    do record payment.transactionId
    do emit OrderPaid
```

In this example, the `PaymentReceived` event triggers the transition. The system records the transaction ID and emits the domain event `OrderPaid`. If side actions invoke external services, specify error handling and prevent repeated execution when the same event is processed multiple times.

## 5. Representing Events and States in a DSL

A DSL can use declarative syntax to describe event types, data structures, states, and transitions. Exact syntax depends on users and language goals, but the model must convey the meaning of each component.

Hypothetical DSL example:

```text
event PaymentReceived {
    orderId: OrderId
    transactionId: TransactionId
    amount: Money
    receivedAt: Instant
}

state OrderLifecycle {
    initial Draft

    Draft {
        on OrderSubmitted -> PendingPayment
        on OrderCancelled -> Cancelled
    }

    PendingPayment {
        on PaymentReceived -> Paid
        on OrderCancelled -> Cancelled
    }

    Paid {
        on ShipmentDispatched -> Shipped
    }

    Shipped {
        on DeliveryConfirmed -> Delivered
    }

    terminal Delivered
    terminal Cancelled
}
```

The snippet shows how to declare event types, associated data, and per-state transitions. This is illustrative syntax to explain concepts, not the syntax of a specific tool. A complete DSL needs to define identifiers, data types, invalid states, access permissions, and how unsupported events are handled.

### 5.1. Typing Event Data

Event data should be strongly typed. For example, `amount` should have a monetary type rather than a unitless floating-point number; `receivedAt` should have an instant/timestamp type rather than an arbitrary string. Data types catch errors before execution and prevent unit mismatches in comparisons or calculations.

Certain fields should be immutable once an event is recorded. If a `PaymentReceived` event's amount were edited after storage, the history would no longer reflect what happened. When adjustments are needed, the system can emit a new event such as `PaymentCorrected` or `RefundIssued`, linked to the original transaction.

### 5.2. Event Naming and Versioning

Event names should express something that occurred, carry stable domain meaning, and avoid depending on database table or class names. `CustomerAddressChanged` conveys domain meaning better than a technical name like `CustomerRowUpdated`.

If event schemas are persisted long-term or passed across multiple services, changing fields can break consumers. The DSL or accompanying platform should support schema versioning, compatibility rules, and data migration for older events when needed.

## 6. Event Processing Models

Events can be used in several ways. Selecting a model affects how the DSL stores data, computes state, and handles errors.

### 6.1. Processing Events to Update State

In a simple model, the system receives an event and updates the object's current state. For example, upon receiving `PaymentReceived`, the order changes from `PendingPayment` to `Paid`. After updating, the system may store only the new state and related fields.

This model is easy to implement and fast to query for current state. However, without storing history, explaining why the order became `Paid` can be difficult. Many systems therefore also store logs or an event history.

### 6.2. Event Sourcing

Event sourcing is a way of organizing data where the sequence of recorded events is the primary source of truth for an object's state. Current state is reconstructed by sequentially applying events to an initial state or a snapshot.

For example, an order's history might consist of:

```text
OrderPlaced
PaymentReceived
ShipmentDispatched
DeliveryConfirmed
```

Applying this sequence in valid order produces the current state `Delivered`. Snapshots can be saved periodically to avoid replaying the entire history every time state is read.

Event sourcing is useful when auditing, explaining history, or reconstructing point-in-time state is needed. It also increases requirements for event schema management, ordering, compatibility, and storage. Not every event-oriented DSL needs event sourcing; using events to trigger processing does not imply storing all data as immutable event streams.

### 6.3. Event-Driven Architecture

Event-driven architecture organizes software components to communicate by publishing and consuming events. The event producer does not necessarily know which components will process it. For example, the order service emits `OrderPlaced`; the warehouse service consumes it to reserve inventory, while the notification service consumes it to send confirmation.

A DSL can describe which events are emitted, which components or rules subscribe, filter conditions, and triggered actions. Event contracts and handling for slow consumers, failures, or duplicate event delivery must be defined.

## 7. Time, Ordering, and Consistency

Events carry temporal information, yet occurrence time and system receipt time can differ. A device might emit an event at 10:00 while network delay causes the system to receive it at 10:03. Therefore, the model should distinguish `occurredAt` (occurrence time) from `receivedAt` (receipt time) if the business needs both.

### 7.1. Event Ordering

Within a single object, event order can determine valid states. `PaymentReceived` typically must be processed before `ShipmentDispatched`. However, distributed systems can receive events out of order due to latency or retries.

You can use per-object sequence numbers, aggregate versions, timestamps with handling rules, or reordering buffers. Do not assume clocks across machines are perfectly synchronized. The DSL should specify which ordering is business-significant and how late events are handled.

### 7.2. Duplicate Events and Idempotency

A messaging system may resend an event when it does not receive an acknowledgment. Thus, the same event can arrive multiple times. If processing `PaymentReceived` repeatedly records funds twice, the system becomes incorrect.

Idempotent processing means handling the same message again produces no unintended extra side effects. A common approach is using `eventId` or a business key to detect already-processed events. A DSL can allow declaring deduplication policies or require the runtime to guarantee idempotency.

### 7.3. Late or Invalid Events

A late event may no longer fit the current state. For example, `PaymentReceived` arrives after the order was cancelled. The system needs policies such as rejecting it, placing it in a manual review queue, triggering a refund workflow, or logging an exception.

Invalid events can also stem from malformed schemas, missing identifiers, or incompatible data. Distinguish format errors, validation errors, transition violations, and integration failures so each can be handled appropriately.

## 8. Invariants and State Validity

An **invariant** is a condition that must always hold true in every valid state of the domain. Examples:

- A delivered order must have completed delivery details.
- A refunded payment transaction must no longer be treated as fully collected.
- A closed account must not initiate new transactions.
- Shipped item quantity must not exceed reserved or allocated quantity per policy.

A DSL can declare invariants at the object level or per state. Validators should verify invariants after every transition or at appropriate transaction boundaries. If an event causes an invariant violation, the system must reject the transition or move the object into a predefined error-handling state.

Invariants strengthen the domain model because they describe what must always be true, whereas guard conditions specify conditions for one particular transition. For instance, "an order must contain at least one item" can be an invariant; "only transition to `Shipped` when paid" is a transition guard.

## 9. Events and States Across Different Domains

The same techniques apply across many domains, though event names and meanings must originate from the specific domain.

| Domain | Example Events | Example States |
|---|---|---|
| Sales | `OrderPlaced`, `PaymentReceived` | `PendingPayment`, `Paid` |
| Account management | `AccountVerified`, `PasswordReset` | `Unverified`, `Active`, `Locked` |
| Human resources | `LeaveRequested`, `LeaveApproved` | `Draft`, `PendingApproval`, `Approved` |
| Logistics | `PackagePickedUp`, `DeliveryAttempted` | `AwaitingPickup`, `InTransit`, `Delivered` |
| Data processing | `FileUploaded`, `ValidationCompleted` | `Received`, `Validating`, `Ready` |

These names are illustrative examples. When designing a DSL, the development team should work with domain experts to confirm the naming and meaning of each event, state, and transition. A term can mean different things across organizations or workflows.

## 10. Process for Modeling Events and States

You can build the model systematically:

1. **Select the domain object:** identify the object with a lifecycle to describe, such as an order, application, or account.
2. **Identify significant occurrences:** list events that alter the situation or carry meaning for the workflow.
3. **Name states:** define meaningful stages and distinguish them from ordinary data attributes.
4. **Draw transitions:** indicate which events can move the object from its current state to a new state.
5. **Add guards and invariants:** document guard conditions, limits, and rules that must always hold.
6. **Define effects:** describe side actions or new events emitted after transitions.
7. **Handle exceptions:** decide behavior when events are out of order, duplicated, late, or invalid.
8. **Test paths:** verify normal paths, rejection branches, cancellations, recovery, and boundary cases.

Throughout this process, use real examples and the language of business practitioners. A state diagram is useful only when states and events accurately reflect how work happens.

## 11. Comprehensive Example: Application Processing Workflow

Suppose an organization uses a DSL to describe the lifecycle of a registration application. An application starts in `Draft`, is submitted for review, may require additional information, and is either approved or rejected.

```text
event ApplicationSubmitted {
    applicationId: ApplicationId
    submittedAt: Instant
}

event MoreInformationRequested {
    applicationId: ApplicationId
    reason: Text
}

event InformationProvided {
    applicationId: ApplicationId
    documentIds: List<DocumentId>
}

event ApplicationApproved {
    applicationId: ApplicationId
    reviewerId: UserId
}

event ApplicationRejected {
    applicationId: ApplicationId
    reason: Text
}

state ApplicationLifecycle {
    initial Draft

    Draft {
        on ApplicationSubmitted -> UnderReview
    }

    UnderReview {
        on MoreInformationRequested -> AwaitingInformation
        on ApplicationApproved -> Approved
        on ApplicationRejected -> Rejected
    }

    AwaitingInformation {
        on InformationProvided -> UnderReview
    }

    terminal Approved
    terminal Rejected
}
```

The model expresses business events and primary states. In practice, the DSL needs additional conditions such as ensuring required documents are present before transitioning to `UnderReview`, verifying reviewer permissions, and ensuring rejection reasons are non-empty.

Invariants and guard conditions can be declared as:

```text
invariant Application {
    Approved implies reviewerId is not null
    Rejected implies rejectionReason is not empty
}

transition Draft -> UnderReview
    on ApplicationSubmitted
    when documents.containsAll(requiredDocuments)
```

When additional information is requested, the state moves to `AwaitingInformation`. After the applicant supplies documents, the `InformationProvided` event returns the application to `UnderReview`. Returning to review does not create a new application; it continues the lifecycle of the same object.

If the system receives `ApplicationApproved` while the application is in `Draft`, that transition is invalid under the model. The runtime must reject it, log an error, or route the request to an exception workflow. This rule protects the consistency of the application lifecycle.

## 12. Testing and Observing Event Models

Event and state models need testing for both valid paths and forbidden transitions. A useful test suite verifies:

- The initial state is assigned properly on object creation.
- Valid events move the object to the expected state.
- Invalid events do not alter state.
- Guard conditions block transitions when unsatisfied.
- Invariants remain true after every accepted transition.
- Duplicate events do not trigger repeated side effects.
- Out-of-order events are handled according to declared policies.
- Event history contains sufficient detail to explain the current state.

Entire paths can be tested with input event sequences and expected states:

```text
given state Draft
when OrderSubmitted
then state is PendingPayment

when PaymentReceived
then state is Paid

when ShipmentDispatched
then state is Shipped
```

In addition to testing, the system should provide observability such as event logs, current state, transition history, dwell time in each state, and reasons transitions were rejected. This information helps locate stuck workflows, spot late events, and explain application behavior.

When logging or displaying traces, control personal data and sensitive information. Logs should record identifiers and enough detail for traceability without necessarily copying all confidential fields inside event payloads.

## 13. DSL Design Principles for Events and States

An effective DSL for modeling events and states should follow several principles:

- **Domain-driven naming:** events describe what happened; states describe the current stage or condition.
- **Separate commands from events:** requesting an action and announcing an outcome are two distinct concepts.
- **Explicit data typing:** specify types, units, timestamps, and required payload fields.
- **Explicit transitions:** declare the event, source state, target state, and guard conditions.
- **Protect invariants:** specify conditions that must always hold and when they are checked.
- **Manage side effects:** describe triggered actions and how errors, retries, or duplicates are handled.
- **Define temporal semantics:** distinguish occurrence time from receipt time, and specify ordering and late-event handling.
- **Support schema evolution:** manage event versions so components remain compatible as the model evolves.
- **Explainable history:** provide auditability to understand why an object is in its current state.

Events tell what happened; states tell what situation an object is in following those occurrences. A DSL connects both concepts through transition rules, guards, and invariants to describe the lifecycle of domain objects. When models use business vocabulary and clear semantics for ordering, data, errors, and side effects, programs become easier to read, test, and predict.
