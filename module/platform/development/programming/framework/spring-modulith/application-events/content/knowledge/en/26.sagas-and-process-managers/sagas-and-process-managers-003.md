# Business Event Chains

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events allow modules to publish business facts so other modules can react without calling one another directly. A business workflow rarely ends after a single event. Confirming an order may lead to reserving stock, collecting payment, issuing an invoice, and shipping; each step produces a new event. That chain of events must be designed so the system can resume after failures, recognize completed work, and run compensating steps when the workflow cannot proceed.

Sagas and process managers provide a way to structure workflows spanning multiple transactions. The event chain is the medium for communicating outcomes across steps. To keep the workflow reliable, you need to explicitly define the current state, which events are accepted, what comes next, when waiting times out, and how to recover when messages are duplicated or arrive out of order.

## 1. What Is a Business Event Chain?

A business event chain is a sequence of events expressing outcomes that occur across a workflow, often spanning multiple modules or services. Each event describes a fact that has happened, such as:

- `OrderPlaced`: the order has been created.
- `PaymentAuthorized`: the payment has been authorized.
- `InventoryReserved`: the inventory has been reserved.
- `ShipmentDispatched`: the shipment has been dispatched.
- `OrderCompleted`: the order workflow has completed.

An event can trigger a listener to update state, emit the next event, or request an action in another module. Steps do not have to run within the same request or transaction. A step might finish in milliseconds, minutes, or longer.

Key distinctions:

| Concept | Meaning | Example |
|---|---|---|
| Event | A fact that has occurred | `PaymentAuthorized` |
| Command | A request for a component to perform an action | `ReserveInventory` |
| State transition | A change in the workflow's state | `PAYMENT_AUTHORIZED → INVENTORY_PENDING` |
| Compensation | A business action to offset a completed step | `VoidPayment` or `ReleaseInventory` |
| Timeout | A time-based event indicating a step waited past its deadline | `PaymentAuthorizationTimedOut` |

Event names should express outcomes that occurred. Command names should express requested actions. Never emit `PaymentAuthorized` before the payment gateway actually confirms authorization; if only the request has been sent, a better name is `PaymentAuthorizationRequested` or a corresponding request state.

## 2. When Do You Need a Saga or Process Manager?

A local database transaction fits when all changes can commit or roll back inside a single transaction boundary. When a workflow spans multiple modules owning their own data, multiple services, or external systems, you cannot assume a single ACID transaction covers the entire operation.

A saga splits the workflow into multiple local steps. Each step commits independently and emits an event reporting its outcome. If a step fails, the saga can retry or run compensation actions for previously completed steps.

A process manager is the component that holds state and coordinates the next step based on received events. It answers the questions:

- Which workflow instance is being processed?
- What state is the workflow currently in?
- Is the newly received event valid in this state?
- Which command must be emitted next?
- Has the wait deadline expired?
- On failure, should it retry, compensate, or escalate to manual handling?

A saga can be implemented using choreography or orchestration. A process manager is typically the orchestration implementation when an explicit coordinator is needed.

## 3. Choosing Choreography or Orchestration

### Choreography

In choreography, each module listens to events it cares about and decides the next step itself. There is no central process manager controlling the entire chain.

Example:

1. The Order module emits `OrderPlaced`.
2. The Payment module receives the event, processes payment, and emits `PaymentAuthorized` or `PaymentFailed`.
3. The Inventory module receives `PaymentAuthorized`, reserves stock, and emits `InventoryReserved` or `InventoryReservationFailed`.
4. The Shipping module receives `InventoryReserved` and creates a shipment.

The advantage is that modules have fewer dependencies on a central coordinator. This suits short chains with few branches and relatively stable rules.

When a workflow has many branches, timeouts, retries, completion conditions, and compensations, choreography can scatter control flow. To understand a workflow, operators must trace across multiple listeners in multiple modules.

### Orchestration

In orchestration, a process manager tracks workflow state and emits commands asking modules to perform the next step.

Example:

1. The Order process manager receives `OrderPlaced`.
2. It persists `PAYMENT_PENDING` state and sends `AuthorizePayment`.
3. It receives `PaymentAuthorized`, transitions to `INVENTORY_PENDING`, and sends `ReserveInventory`.
4. It receives `InventoryReserved`, transitions to `SHIPPING_PENDING`, and sends `CreateShipment`.
5. It receives `ShipmentCreated` and transitions to `COMPLETED`.

A process manager clarifies control flow, error branches, and timeouts. In return, it becomes a component that must be carefully persisted, monitored, and scaled.

| Criterion | Choreography | Orchestration |
|---|---|---|
| Flow control | Distributed across module listeners | Centralized in the process manager |
| Suitable for | Short workflows with few branches | Long workflows with many states and conditions |
| Observability | Must trace multiple events and listeners | Can inspect workflow state in one place |
| Dependencies | Modules depend on event contracts | Process manager depends on command/event contracts |
| Compensation | Modules react according to agreed rules | Process manager decides compensating actions |
| Primary risk | Control flow becomes hard to see as complexity grows | Coordinator can become a bottleneck or accumulate excessive logic |

There is no single right choice for every system. Choose based on the actual workflow complexity and your team's operational capabilities.

## 4. Designing Saga State

A saga needs durable state so it can resume after a process manager restart. Do not store progress only in in-memory variables or block a thread waiting for responses from another service.

Example order workflow:

| State | Input event or outcome | Next action |
|---|---|---|
| `STARTED` | `OrderPlaced` | Send `AuthorizePayment` |
| `PAYMENT_PENDING` | `PaymentAuthorized` | Send `ReserveInventory` |
| `PAYMENT_PENDING` | `PaymentFailed` | Transition to `FAILED` |
| `INVENTORY_PENDING` | `InventoryReserved` | Send `CreateShipment` |
| `INVENTORY_PENDING` | `InventoryReservationFailed` | Send `VoidPayment` |
| `SHIPPING_PENDING` | `ShipmentCreated` | Transition to `COMPLETED` |
| `COMPENSATING` | `PaymentVoided` | Transition to `COMPENSATED` |
| `COMPENSATING` | `CompensationFailed` | Transition to `MANUAL_REVIEW` |

State must capture enough information for the process manager to decide the next action. Depending on the workflow, you can also store:

- Saga ID and business/aggregate ID.
- Current state and state version.
- Steps already completed.
- Processed event IDs.
- Start, update, and deadline timestamps.
- Attempt count, most recent error, and failure reason.
- Minimal data needed to continue or compensate.

Do not store entire object graphs from modules in the saga record. Store only coordination data and necessary identifiers; domain data remains owned by each module.

## 5. Defining Chain Boundaries and Identifiers

Each workflow execution needs a stable identifier, often called `sagaId` or `processId`. This identifier is distinct from `eventId` and `aggregateId`:

- **`eventId`:** identifies a specific message/event, used to prevent duplicate processing.
- **`sagaId`:** identifies a single long-running workflow execution.
- **`aggregateId`:** identifies the business entity the event relates to, such as `orderId`.
- **`correlationId`:** links messages belonging to the same business flow or originating request.
- **`causationId`:** indicates which event/command directly caused the current message.

A single order may have multiple distinct sagas, such as a payment saga and a return/refund saga. Therefore, do not assume `orderId` is always sufficient to serve as `sagaId`.

Example event metadata:

~~~java
public record EventMetadata(
    UUID eventId,
    UUID sagaId,
    UUID correlationId,
    UUID causationId,
    long sequence,
    Instant occurredAt
) {}
~~~

This is an illustrative structure. Real-world contracts may place metadata in an envelope or header instead of repeating it in every event payload. What matters is that consumers can correlate the event to the right workflow and detect duplicate or out-of-order events.

## 6. State Transition Rules

A process manager should handle events through an explicit state machine. Each state accepts only a defined set of events, and each valid event leads to a deterministic state transition.

Example:

~~~text
PAYMENT_PENDING + PaymentAuthorized
    -> INVENTORY_PENDING
    -> emit ReserveInventory

PAYMENT_PENDING + PaymentFailed
    -> FAILED

INVENTORY_PENDING + InventoryReserved
    -> SHIPPING_PENDING
    -> emit CreateShipment

INVENTORY_PENDING + InventoryReservationFailed
    -> COMPENSATING
    -> emit VoidPayment
~~~

When receiving an event that is invalid for the current state, the process manager needs an explicit policy:

- Previously processed event: safely ignore based on `eventId`.
- Event arriving earlier than expected step: park for waiting, retry, or trigger reconciliation.
- Event unrelated to the saga: reject or quarantine.
- Structurally valid event that contradicts current state: record for investigation rather than arbitrarily transitioning state.
- Event arriving after the saga has ended: process according to defined late-event rules.

Avoid scattered `if`/`else` chains without state checks and atomicity. If two process manager instances receive an event for the same saga concurrently, they must not both apply the same transition and emit two unintended duplicate commands.

## 7. Atomically Persisting State and Emitting Commands

A common bug occurs when the process manager updates state in the database and then sends a command to a broker in a separate operation. If the database commits but sending the command fails, the saga gets stuck in the new state with no next step. If sending the command succeeds but the database rolls back, the command may execute even though the process manager still thinks the previous step has not finished.

To prevent uncontrolled dual-writes, saga state and message emission intent should be persisted in the same local transaction whenever possible. A transactional outbox can be used for outbound commands/events going to a broker; a relay sends outbox records after the transaction commits.

Within the same transaction, the process manager can:

1. Lock or check the version of the saga record.
2. Check whether `eventId` has already been processed.
3. Verify the event is valid for the current state.
4. Update the state and version.
5. Record `eventId` in the inbox or processed-event table.
6. Write the next command to the outbox.
7. Commit.

The relay may resend a command if it does not receive an acknowledgement. Therefore, command consumers still need idempotency. A transactional outbox reduces dual-write risk between the database and the broker, but it does not create a distributed transaction across the publisher, broker, and all consumers.

## 8. Deduplication and Handling Out-of-Order Events

Event systems typically have at-least-once semantics on one or more hops. Consumers must assume an event can be redelivered. The event ID must be recorded durably in the same transaction as the state change and protected side effects.

An inbox table can store:

| Field | Purpose |
|---|---|
| `event_id` | Unique key preventing duplicate processing |
| `saga_id` | Links to the workflow |
| `event_type` | Event classification |
| `received_at` | Receive timestamp |
| `processing_status` | `RECEIVED`, `PROCESSED`, `FAILED`, or equivalent status |

If events carry a per-aggregate or per-saga sequence, the process manager can detect out-of-order arrivals. Timestamps are not always sufficient for ordering because clocks across systems can drift and messages can be redelivered.

Strategies for handling out-of-order events:

- Store the event in the inbox in a waiting state if a preceding step has not arrived yet.
- Perform bounded retries when expected delay is short.
- Ask the owning module for its current snapshot/state to reconcile.
- Quarantine conflicting events for operator review.
- Use sequence/version numbers to discard stale events or detect gaps.

Never discard an event simply because it arrived late. A late event may contain an important business outcome or signal that a step completed after a timeout.

## 9. Timeouts and Durable Timers

Sagas frequently wait on responses from external services. Blocking a thread or using `sleep` is unsuitable for long-running workflows. Instead, store deadlines in saga state and use a scheduler or durable timer mechanism to emit timeout events.

Example:

- `PaymentAuthorizationRequested` at 10:00.
- Deadline set to 10:02.
- If `PaymentAuthorized` or `PaymentFailed` arrives before the deadline, cancel the timer.
- If the deadline expires with no outcome, emit `PaymentAuthorizationTimedOut`.
- The process manager checks current state before applying the timeout transition.

Timers should include `sagaId`, the awaited step, deadline, and a token/version so an obsolete timer does not affect a fresh retry. A scheduled timeout event may arrive after the saga has already completed; the handler must check state and safely ignore stale timeouts.

A timeout does not prove the external system failed. The external system may have finished while the response was delayed or lost. Before compensating, determine whether the original action might have succeeded and whether a lookup/reconciliation API exists.

## 10. Compensation: Business Compensating Actions

A saga does not roll back transactions committed in other systems. It uses compensating actions to bring the business state to an acceptable outcome.

Examples:

| Completed step | Possible compensating action |
|---|---|
| Payment authorized | Void authorization |
| Payment captured | Issue refund |
| Inventory reserved | Release reservation |
| Shipment created | Cancel shipment if carrier allows |
| Invoice issued | Issue regulatory credit note / adjustment |

Compensation does not necessarily reverse the original action completely. A refund may incur fees or take time; a shipment may have already left the warehouse and be non-cancellable. Therefore, model compensation as an independent business step with its own state and outcomes.

Key principles:

- Every compensating action must be idempotent.
- Record which steps have been compensated and which remain pending.
- Maintain separate retries and timeouts for compensation.
- Do not mark a saga `COMPENSATED` before mandatory compensating steps finish.
- If compensation fails persistently, transition to `MANUAL_REVIEW` and supply data for operators to resolve.
- Retain action history for audit and reconciliation.

Not every failure requires compensation. Transient errors can retry the current step. Only compensate when business rules determine the workflow cannot continue or has exceeded permitted limits.

## 11. Order Event Chain Example

Suppose a workflow consists of payment, inventory reservation, and shipping. The process manager orchestrates via commands; modules return outcome events.

~~~mermaid
sequenceDiagram
    participant O as Order Module
    participant P as Payment Module
    participant I as Inventory Module
    participant S as Shipping Module
    participant M as Order Process Manager

    O->>M: OrderPlaced
    M->>P: AuthorizePayment
    P-->>M: PaymentAuthorized
    M->>I: ReserveInventory
    I-->>M: InventoryReserved
    M->>S: CreateShipment
    S-->>M: ShipmentCreated
    M->>O: CompleteOrder
    O-->>M: OrderCompleted
~~~

If inventory reservation fails after payment was authorized, the process manager can request voiding the authorization:

~~~mermaid
sequenceDiagram
    participant M as Order Process Manager
    participant I as Inventory Module
    participant P as Payment Module

    M->>I: ReserveInventory
    I-->>M: InventoryReservationFailed
    M->>P: VoidPayment
    P-->>M: PaymentVoided
    M->>M: Mark saga COMPENSATED
~~~

Both diagrams are conceptual flow examples. Exact command/event names and ordering must follow business policy. Production designs must also define what happens if `VoidPayment` fails or an inventory result arrives late.

## 12. Process Managers in a Spring Modulith Application

Spring Modulith provides application events, listeners, and the publication registry to organize communication between modules within the same application. You can build the process manager as a module that owns workflow state, listens to events from other modules, and emits the next commands or events.

A clean structure:

- The Orders module owns order state.
- The Payments module owns payments.
- The Inventory module owns reservations.
- The Shipping module owns shipments.
- The Order Process module owns saga orchestration state.

The process manager should not directly access the internal repositories of Payments, Inventory, or Shipping. It communicates through event/command contracts to preserve module boundaries.

Spring Modulith does not automatically provide a full saga engine for every workflow. The application still has to design the state machine, process manager persistence, timers, compensation, idempotency, and reliable command dispatch. The publication registry helps track application event delivery within the application; an outbox/adapter must be designed for messages leaving to a broker or external services.

Listeners can be implemented using Spring listeners aligned with your transaction model. The following example only illustrates how a process manager receives an event; state persistence and command emission must run inside a transaction with an appropriate outbox or publication mechanism:

~~~java
@Component
class OrderProcessManager {

    private final SagaRepository sagas;
    private final ApplicationEventPublisher events;

    OrderProcessManager(
        SagaRepository sagas,
        ApplicationEventPublisher events
    ) {
        this.sagas = sagas;
        this.events = events;
    }

    @Transactional
    public void on(PaymentAuthorized event) {
        OrderSaga saga = sagas.findById(event.sagaId())
            .orElseThrow();

        if (saga.isTerminal()) {
            return;
        }

        if (saga.hasProcessed(event.eventId())) {
            return;
        }

        saga.paymentAuthorized(event.eventId());
        events.publishEvent(
            new ReserveInventory(
                saga.id(),
                saga.orderId(),
                event.eventId()
            )
        );
    }
}
~~~

This code is a conceptual illustration and needs concurrency handling and unique-constrained persistence of processed events. Publishing an application event inside the same transaction only provides the desired guarantees when listeners, the publication registry, and the transaction manager are configured appropriately. If `ReserveInventory` must go out to a broker, ensure the send intent is persisted durably alongside saga state, such as via an outbox.

## 13. Recovering When the Process Manager Restarts

A process manager must be able to restart and resume in-flight workflows. Saga state must be persisted durably rather than depending on instance memory.

When the application restarts:

1. Read sagas not yet in a terminal state.
2. Restore active deadlines or timers.
3. Identify commands written to the outbox that have not yet been relayed.
4. Resume scheduled retries according to policy.
5. Accept late-arriving events and check state before applying them.
6. Route overdue or conflicting sagas to an investigation queue.

You do not need to load every active saga into memory. Query by state, deadline, or partition key to process in batches. Limit concurrency so recovery does not create traffic spikes against the database and broker.

## 14. Observing and Operating Event Chains

A saga workflow needs end-to-end observability. Isolated logs from individual modules are insufficient to tell which step a saga is stuck on.

Track these metrics:

| Metric | Meaning |
|---|---|
| Active saga count | Number of currently running workflows |
| Saga age | Elapsed time since workflow start |
| Duration by outcome | Time to completion, failure, or compensation |
| Saga by state | Count of workflows in each state |
| Timeout count | Number of steps exceeding their deadline |
| Compensation success/failure | Outcomes of compensating actions |
| Duplicate event count | Frequency of duplicate event deliveries |
| Out-of-order event count | Number of events arriving out of sequence |
| Outbox/inbox backlog | Work waiting to be dispatched or processed |
| Manual review count | Number of sagas requiring human intervention |

Every log and trace should include `sagaId`, `correlationId`, `eventId`, `eventType`, `currentState`, and `stepName`. Do not write sensitive full payloads into logs.

Dashboards should allow looking up a saga by business ID and inspecting its state transition history, received events, emitted commands, retries, timeouts, and compensations. Alerts should trigger for sagas stuck waiting too long or failing compensation.

## 15. Testing Event Chains and Sagas

Testing individual listeners in isolation is not enough. You need to verify both the state machine and failure scenarios across the entire workflow.

### Unit Tests for State Transitions

Verify each state/event pair:

- Valid events produce the right next state and command.
- Duplicate events do not produce a second command.
- Invalid events do not alter state.
- Terminal sagas are not reopened by late events outside policy.
- Compensation runs only for steps that actually completed.

### Integration Tests

Verify transactions, repositories, the publication registry, and the outbox:

- Saga state and commands are written in the same transaction.
- Rollbacks do not leave new state behind without its command.
- Relays can resend commands after restarts.
- Consumers handle duplicate commands safely.
- Events are delivered after commit per listener configuration.

### Failure Scenario Tests

Simulate:

- Payment succeeds, but the response is delayed.
- Inventory reservation fails.
- A timeout fires concurrently with the outcome event.
- The process manager restarts between two steps.
- The broker goes down while commands are being recorded.
- Events arrive duplicated or out of order.
- Compensation fails multiple times.
- A consumer performs side effects, but the acknowledgement is lost.

### End-to-End Tests

Run a happy path and major error branches. Verify final state, compensating actions, command emission counts, and event history. Do not check only that a message was sent; verify the final business outcome.

## 16. Common Design Mistakes

**Keeping saga state in memory.** Process restarts lose progress and timers. Persist state durably in a database.

**Using events instead of commands.** Events describe facts that happened; commands request actions. Distinguish both so consumers understand their responsibility.

**Missing `sagaId` or `correlationId`.** Events belonging to the same execution cannot be linked. Generate identifiers up front and propagate them across every hop.

**Emitting commands before saving state.** If sending succeeds and the database rolls back, the workflow diverges. Write state and outbox records in the same transaction.

**Assuming events arrive only once.** Retries and redeliveries create duplicates. Use event IDs with an inbox or unique constraint for deduplication.

**Treating timeouts as definite failures.** External systems may have succeeded while the response was delayed. Reconcile state before compensating.

**Non-idempotent compensation.** Retrying a compensating action could issue duplicate refunds or release resources multiple times. Each compensation step needs its own identifier and state.

**Letting the process manager know too many domain details.** This breaks module boundaries. The process manager coordinates via contracts and lets data-owning modules enforce their own domain rules.

**Lacking a manual resolution path.** Some errors cannot self-heal. Provide `MANUAL_REVIEW`, an audit trail, and controlled operational tooling.

## 17. Event Chain Design Checklist

- [ ] Business workflow and completion criteria are defined.
- [ ] Choreography or orchestration is chosen based on complexity.
- [ ] Each event describes a fact that has occurred.
- [ ] Commands and events have distinct semantics.
- [ ] `sagaId`, `eventId`, `correlationId`, and `causationId` are modeled appropriately.
- [ ] Process manager state is persisted durably.
- [ ] State transitions validate current state and version.
- [ ] State updates and command emission intents are persisted atomically.
- [ ] An inbox/processed-event store prevents duplicate processing.
- [ ] Explicit rules exist for out-of-order and late events.
- [ ] Timeouts use durable timers rather than blocking threads.
- [ ] Compensations are defined for compensable steps.
- [ ] Retries, timeouts, and compensations are bounded and observable.
- [ ] `MANUAL_REVIEW` exists for unrecoverable cases.
- [ ] Metrics, traces, and saga history exist for operations.
- [ ] Restarts, redeliveries, timeouts, and compensation failures are tested.

## 18. Principles for Organizing Event Chains

A reliable business event chain clearly communicates what happened, what state the workflow is in, and what step must run next. For short workflows, choreography can keep modules decoupled. For long workflows with many branches, timeouts, and compensations, a process manager clarifies coordination flow.

In Spring Modulith, application events and the publication registry support inter-module communication and publication tracking. To build a complete saga, the application must add durable state, a state machine, inbox/outbox tables, timers, idempotency, and compensation workflows. When these components are designed together, workflows can resume after restarts, handle duplicate or late events, and bring business state to an acceptable outcome when a step fails.
