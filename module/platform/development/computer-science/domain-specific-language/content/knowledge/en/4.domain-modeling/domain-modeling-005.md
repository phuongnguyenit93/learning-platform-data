# State Transitions in a Domain Model

In a software system, a domain object typically goes through multiple stages during its lifecycle. An order is created, confirmed, paid, shipped, and completed. A support ticket is opened, assigned, worked on, and closed. An account can be pending verification, active, locked, or closed.

Each stage represents a state of the object at a point in time. When a valid event or request occurs, the object can move from its current state to another state. The rules defining which state may transition to which state, under what conditions, and accompanied by what actions are called **state transitions**.

In a domain model, state transitions describe the lifecycle and protect business rules. When expressing those rules using a domain-specific language (DSL), the development team can read, check, and manage workflows in business terms instead of scattering state checks throughout the codebase.

## 1. What Are States and State Transitions?

### 1.1. State

A **state** describes the current condition of an object or part of a system, based on characteristics that are meaningful to the problem domain.

For example, an order may have the following states:

- **Draft:** the order is being drafted.
- **PendingPayment:** the order has been submitted and is awaiting payment.
- **Paid:** payment has been confirmed.
- **Shipped:** goods have been handed over to the carrier.
- **Delivered:** goods have been delivered successfully.
- **Cancelled:** the order has been cancelled.

A state is not merely a string or a database column. It is a meaningful domain concept that governs which behaviors are permitted on the object.

For instance, an order in `Draft` may allow adding or removing products. An order in `Shipped` generally no longer allows modifying the product list the way it did while drafting. If the system only stores a `status` value without defining associated rules, that status does not yet form a complete lifecycle model.

### 1.2. State Transition

A **transition** is a rule-governed change from a source state to a target state when an appropriate trigger or event occurs.

A transition typically has the following components:

| Component | Meaning | Order Example |
|---|---|---|
| Source state | Required current state | PendingPayment |
| Trigger | Command or event initiating processing | Confirm payment received |
| Guard condition (*guard*) | Condition that must hold for the transition to be allowed | Received amount covers full order value |
| Action | Work to perform when the transition succeeds | Record payment timestamp |
| Target state | State after the transition | Paid |
| Emitted domain event | Event describing what happened | OrderPaid |

For example, an order transitions from `PendingPayment` to `Paid` only when the system confirms full payment has been received. If the amount is short or payment details are invalid, the transition is not executed.

A transition can be summarized concisely as:

~~~text
PendingPayment --[PaymentConfirmed and sufficient amount]--> Paid
~~~

The arrow indicates transition direction. The part in square brackets indicates the condition or trigger required for the transition to occur.

### 1.3. State Machine Model

A set of states and transitions between them can be represented by a finite-state machine (FSM).

In its basic form, a state machine consists of:

- A set of possible states.
- An initial state.
- A set of events or inputs that can trigger transitions.
- Rules for transitioning from one state to another.
- Zero, one, or more terminal states.

A simple state machine can be notated as:

\[
M = (S, E, T, s_0, F)
\]

Where:

- \(S\) is the set of states.
- \(E\) is the set of events or inputs.
- \(T\) is the set of transition rules.
- \(s_0\) is the initial state.
- \(F\) is the set of final states, if the domain has a concept of termination.

A rule in \(T\) can be described as a triple of source state, event, and target state. When guards or actions are present, the rule carries the corresponding information.

This model helps answer a crucial question: from the current state, which states does the system allow reaching upon receiving a specific input?

## 2. Why Are State Transitions Important in a Domain Model?

### 2.1. Describing an Object's Lifecycle

Many domain objects do not remain in a fixed state. They are created, changed, completed, or cancelled over a lifecycle.

If the lifecycle is expressed only indirectly through multiple Boolean flags and scattered conditions, readers struggle to tell what stage an object is in and what the next valid step might be. A state model makes those stages explicit.

For example, a support ticket may pass through:

~~~text
Open -> Assigned -> InProgress -> Resolved -> Closed
~~~

From this model, the team can determine when a ticket is assigned, who is allowed to work on it, what condition permits marking it resolved, and when it gets closed.

### 2.2. Protecting Business Rules

Business rules often depend on current state. Not every operation is valid at all times.

Examples:

- An unpaid order cannot be shipped.
- A transaction that has not collected funds cannot be refunded.
- An unresolved support ticket cannot be closed if the workflow requires result confirmation.
- An account cannot be activated when required information has not been verified.

If every part of the application checks these conditions independently, implementations easily duplicate and diverge. When a rule changes, some processing paths can be missed.

Placing transition rules at the component responsible for the object's lifecycle ensures all operations obey the same model.

### 2.3. Clarifying Valid and Invalid Behaviors

A transition model defines both what is permitted and what is forbidden. This is useful information for developers, testers, operators, and domain experts.

For example, if an order is already in `Delivered`, another `Ship` command must be rejected. If an order is in `Cancelled`, a `Pay` command may no longer be valid. Rejection cases are also part of the domain contract.

### 2.4. Supporting Testing and Auditing

When transitions are explicitly described, the team can build tests for every path, every condition, and every rejected case. The system can also log transitions to explain why an object is in its current state.

Transition history is valuable in domains requiring auditability, such as finance, orders, records management, or approvals. Logs should capture required details such as previous state, next state, timestamp, actor, and reason, per domain requirements.

## 3. Distinguishing States, Commands, and Events

These three concepts are related but not synonymous.

### 3.1. State Is the Current Condition

State answers the question: **What stage is the object currently in?**

Example: an order is currently in the `PendingPayment` state.

### 3.2. A Command Is a Request to Perform an Action

A **command** expresses the intent of a user or system component to request an action. A command may succeed or be rejected depending on current state and business rules.

Examples:

- `SubmitOrder`: request to submit an order.
- `CancelOrder`: request to cancel an order.
- `ConfirmPayment`: request to confirm payment.

A command does not assert that the action has already occurred. Receiving `CancelOrder` does not mean the order has definitely been cancelled.

### 3.3. An Event Is Something That Has Happened

A **domain event** describes a fact that has occurred and is meaningful to the domain.

Examples:

- `OrderSubmitted`: the order has been submitted.
- `OrderCancelled`: the order has been cancelled.
- `PaymentReceived`: the system has received payment.

Events are typically emitted after business rules are checked and the state change is accepted. Other components can subscribe to events to perform follow-up work.

The processing flow can be visualized as follows:

~~~text
Command
   |
   v
Check state and conditions
   |
   v
Execute transition
   |
   +----> Update state
   |
   +----> Emit Domain Event
~~~

For example, a user sends a `CancelOrder` command. The order object checks whether its current state permits cancellation. If valid, it transitions to `Cancelled` and emits `OrderCancelled`. If invalid, the command is rejected and `OrderCancelled` is not emitted.

External events such as `PaymentProviderConfirmed` can be received and processed to drive a transition in the domain. Clearly distinguish which events are inputs and which events are outputs emitted by the domain itself, avoiding naming that misleads readers.

## 4. Types of Conditions and Actions in Transitions

### 4.1. Guard Conditions (Guards)

A guard is an expression that must evaluate to true for a transition to be allowed. Guards typically inspect the object's data, the actor's permissions, or the outcome of a business rule.

For example, transitioning an order from `Draft` to `PendingPayment` may require:

- The order has at least one product.
- The shipping address is valid.
- The order value is greater than zero.
- The submitter has permission to submit the order.

A guard should have clear semantics. If the condition fails, the system should return an understandable domain error—such as "order has no items"—rather than returning only a generic technical error.

### 4.2. Actions on Transition

An action is work executed when a transition succeeds. Actions can be grouped into:

- Modifying the object's internal data.
- Recording the timestamp or actor performing the action.
- Creating a domain event.
- Issuing a request for an external component to perform follow-up work.

Not every action should execute directly inside the domain object. Calling payment services, sending emails, or calling shipping APIs usually belongs to the application layer or an integration component. The domain object should protect rules and express changes belonging to itself.

For example, when an order's payment is confirmed, the object can transition to `Paid` and emit `OrderPaid`. An event handler can receive `OrderPaid` and ask the warehouse system to prepare the shipment.

### 4.3. Entry and Exit Actions

Some state machine models support actions when an object enters (*entry action*) or exits (*exit action*) a state.

Examples:

- Upon entering `InProgress`, record the processing start timestamp.
- Upon exiting `InProgress`, record the processing duration.
- Upon entering `Closed`, lock editing of the ticket content.

These actions should be used deliberately. If they produce external side effects or can fail independently of state persistence, design appropriate error handling and retry mechanisms.

### 4.4. Automatic and Triggered Transitions

Some transitions occur because a user or system sends a command, such as a customer requesting order cancellation. Other transitions can occur due to time or automatic conditions, such as a request expiring after a timeout period.

For time-based transitions, determine:

- Where the time baseline is measured from.
- Time zones and daylight saving time handling if relevant.
- Which system is responsible for triggering.
- What happens if the scheduler runs late or runs repeatedly.
- How to ensure the same transition is not erroneously applied multiple times.

A scheduler typically dispatches a command or event to the domain model. Transition rules must still be validated by the authority owning state changes.

## 5. Example Order Lifecycle Model

Consider a sales system with a simple order lifecycle. An order is created in `Draft`. When the customer submits the order, the system validates information and moves to `PendingPayment`. After receiving full payment, the order moves to `Paid`. When goods are handed over to the carrier, the order moves to `Shipped`. Once delivery is confirmed successful, the order moves to `Delivered`.

An order may also be cancelled at certain stages prior to delivery. Exact rules depend on business policy—for example, permitting cancellation while awaiting payment or after payment if the warehouse has not yet dispatched the shipment.

### 5.1. Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: SubmitOrder
    Draft --> Cancelled: CancelOrder
    PendingPayment --> Paid: PaymentConfirmed
    PendingPayment --> Cancelled: CancelOrder
    Paid --> Shipped: ShipmentDispatched
    Paid --> Cancelled: CancelApproved
    Shipped --> Delivered: DeliveryConfirmed
    Delivered --> [*]
    Cancelled --> [*]
~~~

The diagram illustrates a lifecycle with multiple branches. In a real system, transitioning from `Paid` to `Cancelled` may require a refund workflow or confirmation from the warehouse. The diagram shows only states; detailed conditions and actions must be described separately.

### 5.2. Transition Table

| Current State | Trigger or Event | Condition | Next State |
|---|---|---|---|
| Draft | SubmitOrder | Has items and a valid shipping address | PendingPayment |
| Draft | CancelOrder | Order belongs to requester | Cancelled |
| PendingPayment | PaymentConfirmed | Full amount received and transaction valid | Paid |
| PendingPayment | CancelOrder | No confirmed payment exists | Cancelled |
| Paid | ShipmentDispatched | Warehouse confirmed dispatch | Shipped |
| Paid | CancelApproved | Policy permits cancellation and refund obligations handled | Cancelled |
| Shipped | DeliveryConfirmed | Carrier confirmed successful delivery | Delivered |

This table helps surface business questions that must be answered before implementation:

- Can an order be resubmitted after cancellation?
- If payment arrives after the order was cancelled, how is it handled?
- Is cancellation allowed once goods have been handed over to the carrier?
- Can a delivered order transition to another state?
- Who has authority to confirm each transition?

Do not guess answers to cases that affect business policy. They must be agreed upon with the domain owner.

### 5.3. Expressing with an Illustrative DSL

A DSL can describe a state machine using specialized syntax. The following example only illustrates the idea; it is not the standard syntax of a specific library:

~~~text
stateMachine OrderLifecycle {
    initial Draft

    state Draft
    state PendingPayment
    state Paid
    state Shipped
    state Delivered final
    state Cancelled final

    transition SubmitOrder {
        from Draft
        to PendingPayment
        guard order.hasItems && order.hasValidShippingAddress
        emit OrderSubmitted
    }

    transition PaymentConfirmed {
        from PendingPayment
        to Paid
        guard payment.amount == order.total
        emit OrderPaid
    }

    transition ShipmentDispatched {
        from Paid
        to Shipped
        guard shipment.isAcceptedByCarrier
        emit OrderShipped
    }

    transition DeliveryConfirmed {
        from Shipped
        to Delivered
        emit OrderDelivered
    }
}
~~~

In this example:

- `state` declarations list valid states.
- `initial` specifies the starting state.
- `final` marks terminal states of the lifecycle.
- `from` and `to` specify the source and target states.
- `guard` holds the condition permitting the transition.
- `emit` describes the domain event emitted when the transition succeeds.

A real DSL must clearly define syntax, data types, how domain attributes are referenced, and how execution works. Do not treat this illustrative example as directly executable syntax.

### 5.4. Representation in Java Code

For a small lifecycle, states can be represented using an `enum` and transition behaviors placed inside the domain object:

~~~java
public enum OrderStatus {
    DRAFT,
    PENDING_PAYMENT,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
~~~

The order object provides business methods instead of letting every component assign status arbitrarily:

~~~java
public class Order {
    private OrderStatus status = OrderStatus.DRAFT;

    public void submit() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be submitted"
            );
        }

        if (items.isEmpty() || shippingAddress == null) {
            throw new IllegalStateException(
                "Order requires items and a shipping address"
            );
        }

        status = OrderStatus.PENDING_PAYMENT;
        registerEvent(new OrderSubmitted(id));
    }

    public void confirmPayment(Money receivedAmount) {
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException(
                "Order is not waiting for payment"
            );
        }

        if (!receivedAmount.equals(total)) {
            throw new IllegalArgumentException(
                "Received amount does not match order total"
            );
        }

        status = OrderStatus.PAID;
        registerEvent(new OrderPaid(id));
    }
}
~~~

This is an abbreviated example illustrating rule encapsulation. A real application needs to define fields, currency types, domain errors, event storage mechanisms, and appropriate transactions.

The advantage of this approach is that state changes through behaviors with business meaning. External components do not need to know internal details to request submitting an order or confirming payment.

## 6. Organizing Transitions in the Domain Model

### 6.1. Placing State Change Authority in the Right Place

In Domain-Driven Design (DDD), an Aggregate is a consistency boundary for a group of domain objects. The Aggregate Root is responsible for protecting the aggregate's invariants.

If state belongs to an aggregate's lifecycle, important transitions should generally be executed via Aggregate Root behaviors. This ensures all changes pass through the same rule-checking point.

For example, `Order` can be the Aggregate Root and own order status. A controller should not directly set `Order.status` to `Paid` upon receiving an HTTP request. Instead, the application layer calls a business method such as `confirmPayment`, and `Order` checks the transition conditions itself.

Not every state in a system needs to belong to one large aggregate. If two objects have independent lifecycles and do not require atomic updates together, forcing them into the same aggregate can increase coupling and reduce scalability.

### 6.2. Protecting Invariants

An **invariant** is a condition that must always hold for the domain model at consistency boundaries.

Examples:

- A delivered order must have successful delivery details.
- A paid order must hold a reference to a valid payment transaction.
- A cancelled order must never transition to `Shipped`.
- Product quantity in an order must not be negative.

A guard checks conditions for a specific transition. Invariants apply more broadly, ensuring the object's state and data stay consistent after permitted behaviors.

A transition might satisfy its guard yet still violate an invariant if data updates are incompletely designed. Therefore, both types of rules must be identified.

### 6.3. Avoiding Arbitrary State Assignment

An error-prone design allows status to be assigned from any class:

~~~java
order.setStatus(OrderStatus.DELIVERED);
~~~

This assignment does not state how the order was delivered, whether conditions were met, or which domain event should be emitted. It also permits skipping mandatory intermediate steps.

Expose meaningful behaviors instead:

~~~java
order.confirmDelivery(deliveryConfirmation);
~~~

The method can check the current state, verify delivery details, update related data, and record a domain event. If administrative overrides are ever required for exceptional data fixes, model the permission and reason for that operation explicitly.

### 6.4. Separating Domain Rules from Technical Orchestration

The application layer is usually responsible for orchestrating a use case:

1. Receive a command from the UI or API.
2. Load the aggregate to process.
3. Invoke the domain behavior.
4. Persist changes inside a transaction.
5. Publish or forward events after the transaction succeeds.

The domain object is responsible for deciding whether that behavior is valid and what the new state must be. Infrastructure is responsible for persistence, messaging, and service integration.

This separation keeps the domain model focused on business rules without depending directly on HTTP, databases, or external service providers.

## 7. Handling Complex Cases

### 7.1. Invalid Transitions

When a command does not match the current state, the system must reject it or handle it according to a defined business rule.

For example, a `ShipOrder` command sent to an order in `Draft` must be rejected. Do not silently advance the order through `Paid` and then `Shipped` just to make the command succeed.

Errors should reflect domain causes, such as:

- `OrderCannotBeShippedBeforePayment`.
- `OrderAlreadyCancelled`.
- `PaymentAmountMismatch`.

Clear error messages help the UI show appropriate guidance and help operators diagnose root causes.

### 7.2. Duplicate Commands and Idempotency

In distributed systems, a message can be redelivered due to timeouts, lost responses, or retry mechanisms. Thus, the same command may arrive multiple times.

**Idempotency** means executing an operation repeatedly produces no unintended extra effects beyond the first successful execution.

For example, if the system receives two confirmation notifications for the same payment transaction, it must not record the payment twice or trigger shipping twice.

You can use transaction identifiers, idempotency keys, or checks for already-processed events. Distinguish two cases:

- The same command is resent because no response was received.
- Two separate commands have identical content yet represent two distinct intents.

Domain rules and storage mechanisms must coordinate to handle this accurately.

### 7.3. Concurrency and Update Contention

Two requests may read the same state concurrently and both attempt to transition the object. For example, two staff members simultaneously confirm that an order has been delivered.

If both operations rely on the same stale state without concurrency control, the system can overwrite results or emit duplicate events.

Common techniques include:

- Optimistic locking using a version or updated timestamp field.
- Database transactions with an appropriate isolation level.
- Unique constraints for transaction or event IDs.
- Re-checking state inside the same update transaction.

For example, when saving an aggregate, the system updates only if the current version still equals the read version. If the version has changed, the operation must reload and process against the new state.

### 7.4. Transactions and Domain Events

A transition often needs to persist new state and record domain events consistently. If the state is saved but the event is lost, dependent components may remain unaware the transition happened. If the event is emitted while the state-saving transaction fails, receivers may act on something that was never actually committed.

The **Transactional Outbox** pattern is commonly used to solve this. The application writes the aggregate change and an outbox event record in the same database transaction. A separate process reads the outbox and dispatches events to the messaging system. Delivery may still occur more than once, so receivers still need idempotent handling.

Not every application needs an Outbox. For small systems or those without asynchronous integration needs, a simple transactional mechanism may suffice. The decision should rest on consistency and fault-tolerance requirements.

### 7.5. Rejection, Retries, and Compensation

Not every transition succeeds on the first try. An external service may be temporarily unavailable, payment may be pending confirmation, or warehouse stock may not be ready.

Distinguish among:

- **Business rejection:** invalid conditions, such as an order missing required information.
- **Transient technical error:** retryable failures, such as a timeout calling a service.
- **Indeterminate outcome:** a request was sent, but it is unknown whether the external system processed it.
- **Compensation:** another business action performed to address the consequences of an earlier step, such as issuing a refund when delivery cannot be completed.

Compensation is not always an exact reversal of the old operation. For example, a refund is a new transaction with its own meaning, not deleting the payment history that occurred.

### 7.6. Terminal States and Reopenable States

Some states end the lifecycle, such as `Delivered` or `Cancelled`. However, some domains permit reopening closed objects.

If reopening is allowed, model it as an explicit transition with a clear name, conditions, and permissions. For example, `ReopenTicket` may be allowed only within a certain time window and by authorized users.

Do not treat terminal states as absolute invariants if the business has a reopening workflow. Conversely, if the business forbids going back, the model must express that clearly.

## 8. Simple State, Composite State, and State Explosion

### 8.1. A Single State Field

An enum may suffice when an object has a linear lifecycle or only a small number of branches. For example, basic order status can be stored in a single `status` field.

However, when multiple independent aspects exist, merging all of them into one enum can create too many states.

### 8.2. The State Explosion Problem

Suppose a support ticket has three independent aspects:

- Processing progress: `Open`, `InProgress`, `Resolved`.
- Billing: `Unpaid`, `Paid`, `Refunded`.
- Priority level: `Normal`, `High`, `Critical`.

If combined into a single state, the theoretical number of combinations reaches:

\[
3 \times 3 \times 3 = 27
\]

As more aspects are added, the state count grows rapidly. This is the **state explosion** phenomenon.

A better modeling approach is separating independent lifecycles into separate state machines if the business allows them to change independently. For example, payment status does not need to be baked into every ticket-processing state name.

Separating does not mean ignoring relationships between aspects. If a progress transition depends on payment, the guard must check that condition explicitly.

### 8.3. Hierarchical States

Hierarchical state machines allow grouping multiple substates under a parent state. For example, `InProgress` can contain substates such as `Assigned`, `Investigating`, and `WaitingForCustomer`.

This organization reduces duplication when multiple substates share a rule. For example, all substates of `InProgress` might allow adding processing notes.

A DSL supporting hierarchical states must clearly define inheritance rules for transitions, guards, and actions between parent and child states.

### 8.4. Parallel States

Some systems have multiple aspects active concurrently. For example, a booking workflow might wait concurrently for payment confirmation and seat confirmation from a supplier.

If two flows are genuinely independent, the model can represent them as parallel state regions. When an overall step completes only after both branches finish, combination rules must be clearly described.

Do not use parallel states just to shorten a diagram. Define how to handle cases where one branch succeeds while the other fails, expires, or is cancelled.

## 9. State Transitions in a DSL: Benefits and Limitations

### 9.1. Benefits

When a DSL expresses state transitions structurally, the development team can:

- Read object lifecycles in business terminology.
- Centralize state and transition definitions in one place.
- Validate source states, target states, and guards.
- Detect unreachable states or transitions without valid targets.
- Generate diagrams and documentation from the same definition.
- Generate test suites for transition paths.
- Compare lifecycle changes across versions.

For example, tooling can warn about a state unreachable from the initial state, or a non-final state with no path to a terminal state. Such checks catch certain modeling errors before runtime.

### 9.2. Limitations

A DSL cannot automatically determine the right business rules. Designers still must understand the domain, align on conditions, and handle edge cases.

An overly simple DSL may fail to express complex guards, hierarchical states, or conditional actions. An overly powerful DSL can turn into a general-purpose programming language with high parsing, security, and maintenance costs.

A DSL also does not replace runtime consistency mechanisms. A static model can show a transition is structurally valid, yet the system still needs to validate live data, access permissions, transactions, and concurrency conflicts.

### 9.3. When to Use a DSL for a State Machine?

A dedicated DSL or state machine library is worth considering when:

- The lifecycle has many states and transition branches.
- Rules change frequently according to business policies.
- Multiple components share the same transition model.
- Diagrams, documentation, or automated tests need to be generated.
- Domain experts need to read or review definitions.

For an object with only two or three states and a handful of behaviors, an enum and domain methods can be easier to understand with lower overhead. The goal is choosing a modeling level proportional to actual complexity.

## 10. Process for Building a State Transition Model

You can follow these steps:

1. **Choose the object or aggregate:** identify which object owns the lifecycle and holds authority to change state.
2. **Identify meaningful states:** use domain terms and avoid creating states merely to reflect technical details.
3. **Define initial and terminal states:** clarify where the object starts and when its lifecycle is considered complete.
4. **List triggering commands and events:** distinguish requests to act from events that have already occurred.
5. **Define valid transitions:** for each source state, identify reachable target states.
6. **Write guards:** state data, permission, and policy conditions that must be satisfied.
7. **Define actions and domain events:** clarify which data changes and which events are emitted.
8. **Specify rejected cases:** define domain errors for invalid transitions.
9. **Review concurrency and retries:** check duplicate messages, update contention, and integration failures.
10. **Test and document:** test valid paths, invalid paths, and boundary cases.

A transition table is often a good tool for discussing with domain experts before picking DSL syntax or writing code.

## 11. Testing State Transitions

### 11.1. Testing Valid Transitions

For each transition, verify that:

- Initial state is correct.
- Guard conditions are satisfied.
- Resulting state after transition is correct.
- Related data is updated accurately.
- Required domain events are recorded.

Example: when an order is in `PendingPayment` and receives confirmation of full payment, the result must be `Paid` with an `OrderPaid` event recorded.

### 11.2. Testing Rejected Transitions

Testing invalid cases ensures rules cannot be bypassed:

- Submitting an order with no items.
- Paying when the order is already cancelled.
- Shipping before payment.
- Cancelling an order after delivery.
- Confirming the same transaction multiple times.

Besides checking the returned error, verify that state and data were not unintentionally modified.

### 11.3. Testing Guards and Boundary Cases

For guards based on amounts, time, or permissions, test values on both sides of boundaries:

- Amounts less than, equal to, and greater than the amount due.
- Timestamps before, exactly at, and after the deadline.
- Authorized users and unauthorized users.
- Complete, missing, or invalid data.

### 11.4. Testing Paths and Reachability

An object may go through multiple consecutive transitions. Test important end-to-end paths from the initial state to terminal states.

With large state machines, tooling can check for:

- Unreachable states.
- Transitions that can never fire.
- Unintended dead-end states with no outgoing paths.
- Paths that can bypass a mandatory business step.

Structural checking does not replace business testing, but it can uncover flaws in the model.

### 11.5. Testing Concurrency and Recovery

If the system receives asynchronous messages or concurrent requests, test:

- Two commands attempting the same transition concurrently.
- A message redelivered after a timeout.
- Application crash after persisting state but before publishing the event.
- External service returning delayed or duplicate responses.
- New model version processing older persisted data.

These tests verify end-to-end flow consistency, not just isolated transition functions.

## 12. Common Design Mistakes

### 12.1. Using Too Many Boolean Flags Instead of State

An object with flags like `isPaid`, `isShipped`, `isCancelled`, and `isDelivered` can produce contradictory combinations. For example, an order being both `isCancelled` and `isShipped`.

If values are mutually exclusive, an explicit state is usually easier to protect. If they are genuinely independent aspects, model each aspect separately and define relationships between them.

### 12.2. Allowing Every Transition to Every State

A generic `setStatus` method allows bypassing the lifecycle. Callers can jump directly from `Draft` to `Delivered` without payment or shipping.

Define specific business behaviors and permit only modeled transitions.

### 12.3. Mixing Business States with Technical States

Values such as `PROCESSING`, `RETRYING`, or `TIMEOUT` may describe the state of a technical job. They are not necessarily domain states of an order or account.

Mixing the two couples the domain model to implementation details. Identify which object owns each lifecycle and why a state carries business meaning.

### 12.4. Putting All External Side Effects Inside Synchronous Transitions

If a transition method simultaneously updates the object, calls payment, sends email, and calls shipping services, a network failure can leave the outcome ambiguous.

Keep domain behaviors focused on rules and internal changes. External side effects are typically coordinated via events, queues, or the application layer with proper retry and observability mechanisms.

### 12.5. Failing to Define Late-Arriving Event Handling

In distributed systems, events can arrive out of expected order. For example, a payment confirmation arrives after a cancellation command was already accepted.

The model must specify how to handle this scenario: reject, trigger a refund workflow, place in a manual review queue, or apply another policy. Do not rely on assuming messages always arrive in order.

### 12.6. Using Vague State Names

Names such as `Done`, `Active`, or `Processed` can carry multiple meanings. A state should express clearly the condition the business cares about.

For example, instead of using `Done` for everything, distinguish `Resolved` and `Closed` if those two stages carry different rules.

## 13. Self-Assessment Questions

1. How do state and state transition differ?
2. What components does a transition typically contain? What role does a guard play?
3. Distinguish between a command and a domain event using the order cancellation example.
4. Why should a controller not arbitrarily assign an aggregate's state?
5. How does an invariant differ from a transition guard?
6. When is an enum sufficient, and when should a state machine or DSL be considered?
7. What is state explosion? How can it be mitigated?
8. Why must a system handle duplicate commands and late-arriving events?
9. What consistency problem does Transactional Outbox solve?
10. Which transition paths should be tested in an order lifecycle?

## Conclusion

State transitions describe how a domain object changes across its lifecycle. A clear model specifies states, triggers, guard conditions, actions, and target states. As a result, the system can protect business rules, reject invalid behavior, and explain why an object is in its current state.

When a lifecycle has many branches or must be shared across components, a DSL or state machine tool can help centralize rule definition and validation. For small lifecycles, domain methods and enums are often sufficient. Whichever approach is chosen, authority to change state must be placed properly, invariants must be protected, and transactions, concurrency, retries, and distributed events must be handled according to real domain requirements.
