# Actions and Events

In the domain model of a **Domain-Specific Language (DSL)**, actions and events describe two different aspects of business behavior. An **action** expresses an actor or system component requesting or performing something. An **event** records that something meaningful in the domain has occurred. Actions aim to bring about change; events describe a fact after a change or a business condition has arisen.

Clearly distinguishing these two concepts helps a DSL express workflows intelligibly, determine the right moment to check rules, and organize reactions across domain components. For instance, in a sales system, `placeOrder` is the action of placing an order, whereas `OrderPlaced` is the event indicating an order has been placed successfully. An action may be rejected; an event should only be emitted when the occurrence it describes has actually happened.

## 1. Actions and Events in a Domain Model

A domain model describes important concepts, rules, and behaviors of a business area. Within that model:

- Actions express intent or operations that modify state, request a decision, or initiate a workflow.
- Events express meaningful occurrences that have taken place in the domain and may be of interest to other components.

Examples in an ordering domain:

| Concept | Example | Meaning |
|---|---|---|
| Action | `placeOrder` | Customer requests placing an order |
| Event | `OrderPlaced` | An order has been placed successfully |
| Action | `cancelOrder` | User requests cancelling an order |
| Event | `OrderCancelled` | The order has moved to cancelled status |
| Action | `authorizePayment` | System requests payment authorization |
| Event | `PaymentAuthorized` | Payment has been authorized |

Action names typically use imperative verbs or verb phrases because they describe work to be done. Event names typically use past-tense phrases or statements of an accomplished fact because they describe confirmed outcomes or changes. This naming convention helps readers immediately recognize each declaration's role in the DSL.

## 2. Distinguishing Actions, Commands, and Events

In system design, the words *action*, *command*, and *event* are sometimes used closely together, yet they are not strictly synonymous.

- **Command:** a message expressing intent asking the system to perform an action. Example: `PlaceOrder` requests placing an order.
- **Action:** the operation or business logic that handles that intent. Example: validating the customer, verifying items, and creating the order.
- **Event:** a fact recorded after something has occurred. Example: `OrderPlaced` confirms the order has been created.

A command can be rejected for failing to satisfy rules. For example, `PlaceOrder` can be rejected if the cart is empty or the customer is ineligible to purchase. In that case, the system returns an error or appropriate rejection result; it must not emit `OrderPlaced` as though the order existed.

General flow:

```mermaid
flowchart LR
    A[Command: PlaceOrder] --> B[Action handles request]
    B --> C{Business rules valid?}
    C -->|No| D[Reject and return error]
    C -->|Yes| E[Update order state]
    E --> F[Emit event: OrderPlaced]
    F --> G[Interested components react]
```

An event is not a command in disguise. `OrderPlaced` does not mean "please place the order"; it means "the order has been placed." Components receiving the event may execute follow-up actions, such as requesting inventory reservation or sending a confirmation email.

## 3. Structure of an Action

When describing an action in a DSL, clearly define the following elements:

1. **Name and purpose:** what the action does in business language.
2. **Actor or calling context:** who or which component is allowed to request the action.
3. **Inputs:** data needed for processing, such as order ID, line items, or cancellation reason.
4. **Preconditions (precondition/guard):** conditions that must hold before the action is accepted.
5. **Processing rules:** how domain concepts are validated, computed, and coordinated.
6. **State changes:** which state is updated if the action succeeds.
7. **Outputs:** returned data, business errors, or emitted events.

For example, the `cancelOrder` action may require that the order exists, the caller has cancellation permission, and the order has not yet been delivered. If conditions hold, the system transitions the order status to `Cancelled` and emits `OrderCancelled`. If the order is already delivered, the action is rejected per domain rules.

An action does not always have to mutate data. An action such as `calculateShippingFee` may simply compute and return a result. What matters is that the name, inputs, conditions, and outputs accurately express the business purpose.

## 4. Structure of an Event

An event should describe a clear fact with enough data for recipients to understand what happened. An event declaration typically contains:

- **Event name:** expresses something that occurred, e.g., `OrderPlaced`.
- **Domain object identifier:** indicates which order, customer, or object the event relates to.
- **Business payload:** values needed to interpret the event, such as total amount, customer ID, or cancellation reason.
- **Timestamp:** when the event was recorded.
- **Tracking metadata:** event ID, version, or correlation ID when the system requires tracing and coordination.

For example, `OrderPlaced` can carry `orderId`, `customerId`, `totalAmount`, and `occurredAt`. Event consumers can use those fields to update reports or send notifications without guessing which order the event refers to.

Events should be treated as data describing a past fact. Once published, an event's contents should not be edited to rewrite history. If incorrect information is discovered, the system should record a compensating/correcting event or follow a clearly defined remediation workflow. Doing so ensures components that already received the event do not hold conflicting views of the same occurrence.

## 5. How Actions Produce Events

An action typically checks conditions, applies changes in the domain, and then emits one or more events to announce the outcome. Event emission must reflect the actual outcome of the action.

For example, a place-order action might execute these steps:

1. Receive an order placement request with customer info and item list.
2. Verify the customer can place orders and the item list is non-empty.
3. Compute the total amount and create the order in `Placed` status.
4. Record the `OrderPlaced` event with the order ID and relevant details.
5. Return a success result to the caller.

If validation fails, the action ends with a business error and emits no success event. If the state update succeeds yet publishing the event fails due to an infrastructure error, the system needs a mechanism guaranteeing the state change and event are handled consistently. In distributed systems, the Transactional Outbox pattern is commonly used: save the domain change and an outbox event record in the same database transaction, then let a separate process forward the event.

Never emit a success event before the action is confirmed. Emitting `OrderPlaced` before saving the order—when the save subsequently fails—can cause other components to send notifications or reserve inventory for an order that was never created.

## 6. Example Action and Event Model in a DSL

The DSL below illustrates an order-management domain model. Exact syntax may differ depending on the language being built; the goal is clearly showing actions, conditions, state transitions, and events.

```text
domain OrderManagement {
    aggregate Order {
        state Draft, Placed, Paid, Cancelled

        action place(customerId, items) {
            require customer.isActive(customerId)
            require items.count > 0

            transition Draft -> Placed
            emit OrderPlaced(
                orderId,
                customerId,
                items,
                totalAmount,
                occurredAt
            )
        }

        action cancel(reason) {
            require state in [Draft, Placed]
            require reason is not empty

            transition state -> Cancelled
            emit OrderCancelled(orderId, reason, occurredAt)
        }

        action markPaid(paymentId) {
            require state == Placed

            transition Placed -> Paid
            emit OrderPaid(orderId, paymentId, occurredAt)
        }
    }
}
```

In this example:

- `place`, `cancel`, and `markPaid` are allowed actions on `Order`.
- `require` describes business conditions that must be satisfied.
- `transition` describes valid state changes.
- `emit` publishes an event after the action succeeds.
- `OrderPlaced`, `OrderCancelled`, and `OrderPaid` are events describing accomplished outcomes.

This declaration clarifies both behaviors and key outcomes of the domain object. A DSL processor can analyze conditions, check state transitions, and generate code or configuration to enforce those rules.

## 7. Reacting to Events

An event may interest multiple components. A DSL can express reactions using declarations like `on`, `when`, or a similar construct. The event handler typically inspects event data and triggers an appropriate action.

For example, after an order is placed, the inventory system can receive `OrderPlaced` and request stock reservation. Once inventory confirms, it emits `InventoryReserved`; the payment module receives this event and initiates payment authorization.

```text
on OrderPlaced(event) {
    action requestInventoryReservation(
        orderId = event.orderId,
        items = event.items
    )
}

on InventoryReserved(event) {
    action requestPaymentAuthorization(
        orderId = event.orderId,
        amount = event.totalAmount
    )
}

on PaymentAuthorized(event) {
    action markOrderPaid(
        orderId = event.orderId,
        paymentId = event.paymentId
    )
}
```

Here, the event is an input describing something that occurred; the action inside the handler is the next piece of work to execute. Maintaining this boundary keeps workflows readable and reduces direct coupling between components. The event emitter does not need to know everything every subscriber will do with the event.

One event can trigger multiple independent handlers. For example, `OrderPlaced` can simultaneously trigger inventory reservation, email notification, and analytics updates. If handlers have ordering dependencies, model that order explicitly using intermediate events or an orchestration workflow rather than relying on arbitrary subscriber execution order.

## 8. Domain Events and Integration Events

Two common kinds of events are:

**Domain events** express a meaningful occurrence within the business model. Examples: `OrderPlaced`, `CreditLimitExceeded`, or `SubscriptionRenewed`. These events use the domain's language and help business rules coordinate.

**Integration events** are published across system or service boundaries to notify external parties of an occurrence. For example, the order service may publish `OrderPlacedIntegrationEvent` for the warehouse service or analytics system. Public schemas usually require versioning and may differ from internal event objects.

Not every domain event needs to become an integration event. An internal event serving only a rule within the same domain may not need external publication. When converting domain events to integration events, select only data that needs sharing, avoiding exposing internal structures or unnecessary sensitive information.

## 9. Events and Domain Object State

State describes the current condition of an object; an event describes an occurrence that changed or informs that condition.

For example, `Order` has a current state of `Paid`. Its history may include `OrderPlaced` and `OrderPaid`. Current state answers "where is the order right now?", whereas the event sequence answers "what has the order been through?"

```mermaid
flowchart LR
    A[Draft] -->|OrderPlaced| B[Placed]
    B -->|OrderPaid| C[Paid]
    B -->|OrderCancelled| D[Cancelled]
    A -->|OrderCancelled| D
```

A state model helps a DSL determine which actions are allowed at each moment. For example, `markPaid` is valid only when the order is in `Placed`; `cancel` is disallowed after delivery completes if domain rules forbid it.

An event does not necessarily change state. `FraudCheckRequested` may record that a fraud check request was sent while the order state remains unchanged. What must hold is that the event's name and semantics accurately describe the recorded occurrence.

## 10. Events in Event-Driven Architecture and Event Sourcing

**Event-Driven Architecture (EDA)** is a way of structuring systems where components exchange information via events. A component emits an event when something happens; interested components receive and react. EDA may use a message broker or other messaging mechanism, yet the essence of the model remains event-based communication.

**Event Sourcing** is a persistence approach where the sequence of events is stored as the primary source of truth. Current state is reconstructed by sequentially applying the events. This is a storage and retrieval decision, not a prerequisite for using domain events or EDA.

| Concept | Focus | Question Answered |
|---|---|---|
| Domain event | Meaningful fact in the domain | What happened in the business? |
| Event-Driven Architecture | How components coordinate | Which components need to react when something happens? |
| Event Sourcing | How state is stored and reconstructed | Which event history produced the current state? |

An application can emit domain events and use EDA while still storing current state in ordinary relational tables. Conversely, an Event Sourcing system can persist events as the primary source of truth and build projections to serve queries.

## 11. Guidelines for Designing Reliable Events

When incorporating events into a DSL, define both content and handling to avoid bugs in distributed operation.

**Clear names and semantics.** Event names must express a fact that already happened. `OrderPlaced` is clearer than `ProcessOrder` because the latter sounds like a request or action.

**Sufficient data.** Payloads should contain identifiers and facts needed by recipients. Avoid forcing every consumer to query the producer's internal database directly to make sense of an event.

**Immutability.** Once published, an event represents a historical fact. Do not mutate old payloads to reflect newer state.

**Identification and tracing.** `eventId`, `aggregateId`, `occurredAt`, version, and correlation ID help prevent duplicate processing, trace flows, and diagnose incidents.

**Idempotent handling.** In distributed systems, a consumer may receive the same event multiple times. Handlers should be designed idempotently or track processed event IDs to avoid duplicate side effects.

**Ordering and versioning.** If event ordering matters for an object, define how to guarantee ordering or detect out-of-order arrivals. When changing a public event schema, maintain a versioning and compatibility policy for older consumers.

**Errors and retries.** Specify which errors are retryable, retry limits, how failed messages move to a separate store for investigation, and recovery procedures. Do not let a failing handler stall the entire pipeline indefinitely.

## 12. Modeling Actions and Events When Designing a DSL

A practical workflow for discovering actions and events can start from natural-language business descriptions.

1. **Identify actors and goals:** determine who wants to achieve what outcome—for example, a customer wants to place an order.
2. **Separate requests from outcomes:** "place an order" is the request/action; "an order has been placed" is the event.
3. **Identify conditions:** capture permissions, current state, required inputs, and rules for accepting the action.
4. **Identify state changes:** describe state before and after the action.
5. **Name events:** choose names accurately expressing the fact created by the change or business decision.
6. **Identify recipients and reactions:** find components needing to know about the event and the follow-up actions they take.
7. **Specify payloads and failures:** define data fields, identifiers, timestamps, rejection outcomes, and handling rules when communication fails.

After modeling, the team can express these concepts through the DSL's grammar, metamodel, or API. Ensure the DSL lets authors express conditions, state transitions, emitted events, and handlers consistently. Rules such as declaring events before referencing them, verifying payload fields exist, or ensuring actions are invoked only in valid states can be checked during semantic analysis.

## 13. Common Design Mistakes

| Mistake | Why It Causes Problems | How to Address |
|---|---|---|
| Naming events as imperatives, e.g., `SendOrder` | Unclear whether it requests sending or sending completed | Use a fact-oriented name like `OrderSent` once sending occurred |
| Emitting success events before confirming the action | Consumers may react to a non-existent outcome | Publish events only after domain changes are confirmed |
| Using events to command consumers to work | Blurs intent and accomplished facts | Use commands for requests, events for outcomes |
| Including entire internal objects in payloads | Creates tight coupling and leaks unnecessary structure | Publish only data meaningful to recipients |
| Mutating already-published events | Consumers may hold divergent histories | Record compensating events or publish a new schema version |
| Assuming every event is delivered exactly once | Consumers can trigger duplicate side effects on redelivery | Design idempotent handlers and track event IDs |
| Failing to model valid states | Actions may execute at invalid times | Define transitions and guards in the domain model |

## 14. Value of Actions and Events for a DSL

Actions and events allow a DSL to express business behavior at the conceptual level instead of forcing authors to write technical plumbing. Readers can see how a request is validated, how state changes, which events are emitted, and which components react.

When clearly modeled, these declarations support many tasks: pre-runtime rule checking, handler code generation, business flow documentation, state-transition diagramming, and generating tests for success and failure scenarios. They also let developers collaborate with domain experts using a shared vocabulary.

A solid model always preserves each concept's meaning: actions express what is requested or performed; events record what has happened; state indicates the current condition. When these three concepts are expressed consistently, the DSL has a clear foundation for describing domain workflows and rules.
