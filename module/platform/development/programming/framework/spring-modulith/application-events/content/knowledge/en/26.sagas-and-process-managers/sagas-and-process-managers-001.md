# What Is a Saga

A saga is a design pattern for coordinating a multi-step business process in which each step can commit independently. Instead of holding a single transaction across multiple modules or services, a saga splits the process into local transactions. When a step fails after earlier steps have already committed, the system executes compensation actions or a predefined recovery branch.

Sagas commonly appear in processes such as order placement, payment processing, inventory reservation, shipping, service provisioning, or credit limit allocation. Each step is owned by a module or service. The steps coordinate via application events, messages, or API calls according to an explicit contract.

In Spring Modulith, application events provide the mechanism for modules to publish business signals and react to signals from other modules. They can be used to build choreography or connect with a process manager. Spring Modulith supports module boundaries and event publication tracking; the framework itself does not provide a built-in saga engine, does not automatically persist the state of an entire workflow, and does not automatically generate compensation actions.

## 1. Why Sagas Are Needed

A standard database transaction can guarantee that multiple changes commit or roll back together within a single transaction boundary. However, a process involving multiple modules or services often spans beyond that boundary.

For example, an order may require the following steps:

1. Create the order.
2. Reserve inventory.
3. Confirm payment.
4. Create a shipment request.
5. Mark the order as ready.

If all steps reside in a single database and a single transaction, a traditional transaction can be considered. However, if inventory reservation, payment, and shipping belong to modules or services with their own transactions, you cannot assume a single ACID transaction will roll back everything.

A saga splits the workflow into local transactions:

- Each module commits the changes it owns.
- Upon completion, the module publishes an event describing the business outcome.
- The next step is triggered based on the event or a process manager's decision.
- If the workflow cannot continue, the system performs compensation for completed steps according to business rules.

This allows the workflow to progress without locking resources across multiple services. In return, the system must manage intermediate state, duplicate or out-of-order events, timeouts, and compensation actions.

## 2. Order Saga Example

Suppose a customer places an order involving inventory reservation, payment, and shipping. A happy-path flow might look like this:

~~~mermaid
flowchart TD
    A["OrderPlaced"] --> B["Reserve inventory"]
    B --> C["InventoryReserved"]
    C --> D["Authorize payment"]
    D --> E["PaymentAuthorized"]
    E --> F["Create shipment request"]
    F --> G["ShipmentCreated"]
    G --> H["OrderConfirmed"]
~~~

If payment is declined after inventory has been reserved, the system needs to release that reserved inventory. If creating the shipment request fails after payment has been authorized, the workflow may need to void the payment authorization and release the inventory.

~~~mermaid
flowchart TD
    A["OrderPlaced"] --> B["InventoryReserved"]
    B --> C{"Payment authorized?"}
    C -->|Yes| D["Create shipment"]
    C -->|No| E["Release inventory"]
    D -->|Succeeded| F["OrderConfirmed"]
    D -->|Failed| G["Void payment authorization"]
    G --> H["Release inventory"]
    E --> I["OrderCancelled"]
    H --> I
~~~

Compensation actions do not necessarily restore the system to its exact original physical state. For example, a captured payment may require a refund rather than deleting the transaction; a shipment already handed over to a carrier may require a recall process. Compensation is a new business action with its own outcomes and failures.

## 3. Local Transactions and Compensation

Each saga step should have a local transaction with a clear boundary. That transaction updates data owned by the module and records the outcome of the step. Upon commit, the module publishes an event to announce the result.

| Step | Local transaction | Possible compensation |
|---|---|---|
| Create order | Save order in PENDING state | Cancel order |
| Reserve inventory | Create reservation | Release reservation |
| Authorize payment | Create payment authorization | Void authorization |
| Capture payment | Record payment collection | Refund according to policy |
| Create shipment | Create shipment request | Cancel or request shipment recall |

Not every step has symmetric compensation. Sending a notification email may not be reversible. Audit log entries should not be deleted. Some steps can use forward recovery: fixing the condition and continuing the workflow instead of compensating.

Before designing a saga, define the following for each step:

- Conditions to start and conditions to complete.
- Which data is committed in the local transaction.
- Which event announces the outcome.
- Which compensation can be performed and what its limitations are.
- Which actions cannot be undone.
- Which cases require human intervention.

Do not refer to compensation as a database rollback. A rollback discards uncommitted changes within a transaction; compensation is a new business action to handle the effects of already committed transactions.

## 4. Choreography and Orchestration

There are two common ways to organize a saga flow.

**Choreography** lets participants react to each other's events. The Order module publishes `OrderPlaced`; the Inventory module receives the event and publishes `InventoryReserved`; the Payment module receives `InventoryReserved` and publishes `PaymentAuthorized`; the Shipping module receives `PaymentAuthorized` and continues.

~~~mermaid
flowchart LR
    O["Order module"] -->|"OrderPlaced"| I["Inventory module"]
    I -->|"InventoryReserved"| P["Payment module"]
    P -->|"PaymentAuthorized"| S["Shipping module"]
    S -->|"ShipmentCreated"| O
~~~

The advantage of choreography is that each module retains ownership of its own logic without needing a central coordinator. However, when there are many branches, timeouts, and compensations, the control flow can become difficult to see. A new module subscribing to an event can alter system-wide behavior if contracts and ownership are unclear.

**Orchestration** uses a process manager or saga coordinator that stores workflow state and decides the next step. Participants execute commands or application services and return outcome events.

~~~mermaid
flowchart TD
    E["OrderPlaced"] --> M["Order Saga Manager"]
    M -->|"ReserveInventory"| I["Inventory module"]
    I -->|"InventoryReserved / InventoryRejected"| M
    M -->|"AuthorizePayment"| P["Payment module"]
    P -->|"PaymentAuthorized / PaymentRejected"| M
    M -->|"CreateShipment"| S["Shipping module"]
    S -->|"ShipmentCreated / ShipmentFailed"| M
    M -->|"Confirm / Compensate"| O["Order state"]
~~~

Orchestration makes state and step ordering explicit, making it suitable for workflows with many branches or compensations. In return, the process manager becomes a coordination point that must be carefully managed. It should not own the business data of participants or perform their internal work on their behalf.

| Criterion | Choreography | Orchestration |
|---|---|---|
| Flow control | Distributed across events | Centralized in the process manager |
| Visibility of full workflow | Harder with many participants | Easier to track overall state |
| Dependencies | Participants depend on event contracts | Participants receive commands and emit outcomes |
| Compensation | Each participant reacts to events | Process manager decides compensation steps |
| Best suited for | Short workflows with few branches | Long workflows with many steps, timeouts, and error branches |

Both approaches can be combined. A process manager can orchestrate the high-level steps, while individual modules use internal events to complete their own work.

## 5. What Is a Process Manager?

A process manager is a component that maintains the state of an in-flight workflow and decides the next action based on received events. It correlates multiple steps using a stable saga identifier.

A process manager typically needs to store:

| Field | Purpose |
|---|---|
| sagaId | Unique identifier of a workflow execution |
| businessId | Business identifier such as orderId |
| state | Current state of the saga |
| completedSteps | Steps already completed |
| pendingStep | Step currently awaiting an outcome |
| correlationId | Links logs and events within the same workflow |
| deadline | Expiration time for a step or the entire workflow |
| version | Controls concurrent updates |
| failureReason | Most recent failure reason |
| updatedAt | Timestamp of state update |

Saga state should not be kept only in memory. If the process stops or the application is redeployed, the process manager must be able to recover in-flight workflows from persistent storage.

A saga state can use an explicit enum such as `STARTED`, `INVENTORY_PENDING`, `INVENTORY_RESERVED`, `PAYMENT_PENDING`, `PAYMENT_AUTHORIZED`, `SHIPPING_PENDING`, `COMPLETED`, `COMPENSATING`, `COMPENSATED`, and `FAILED`. The names and number of states depend on the domain; what matters is that state transitions follow deterministic rules.

## 6. Organizing Sagas in Spring Modulith

Spring Modulith provides application events so modules communicate through contracts rather than calling internal implementations directly. A module can publish an event after its local transaction commits; other modules receive the event via listeners at the module boundary.

Example events:

~~~java
public record OrderPlaced(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    Instant occurredAt
) {}

public record InventoryReserved(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    UUID reservationId
) {}

public record InventoryRejected(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    String reason
) {}

public record PaymentAuthorized(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    UUID authorizationId
) {}
~~~

Events carry `sagaId` so the process manager can correlate outcomes back to the right execution. `eventId` identifies the event emission and remains stable across retries; `orderId` identifies the business entity.

A listener can use `@ApplicationModuleListener` to handle events asynchronously after the publishing transaction commits:

~~~java
@Component
class OrderSagaManager {

    private final SagaRepository sagas;
    private final OrderWorkflowCommands commands;

    OrderSagaManager(
            SagaRepository sagas,
            OrderWorkflowCommands commands) {
        this.sagas = sagas;
        this.commands = commands;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!sagas.startIfAbsent(
                event.sagaId(),
                event.orderId(),
                event.eventId())) {
            return;
        }

        commands.reserveInventory(
            event.sagaId(),
            event.orderId()
        );
    }

    @ApplicationModuleListener
    void on(InventoryReserved event) {
        var saga = sagas.find(event.sagaId())
            .orElseThrow();

        if (!saga.acceptInventoryReserved(event.eventId())) {
            return;
        }

        commands.authorizePayment(
            event.sagaId(),
            event.orderId()
        );
    }
}
~~~

`OrderWorkflowCommands` and `SagaRepository` in this example are application-defined abstractions, not built-in Spring Modulith APIs. Commands can be dispatched via module APIs or messaging adapters depending on the architecture. When sending commands to a broker, appropriate durable persistence and retry mechanisms are needed so commands are not lost between updating saga state and dispatching the command.

This example only illustrates the first two state transitions. A real-world application must handle rejection outcomes, compensation, timeouts, duplicates, late-arriving events, and command dispatch failures. Do not treat this abbreviated snippet as a complete saga implementation.

## 7. Safe State Persistence and Transitions

Each outcome event may be delivered multiple times. The process manager must check the current state before applying a state transition. For example, if the saga is already in `PAYMENT_AUTHORIZED`, a late `InventoryReserved` must not restart the payment step.

State updates should be performed inside transactions with concurrency control. Optimistic locking with `version` or appropriate locks can be used when multiple instances process events for the same saga concurrently.

A state transition typically requires:

1. Looking up the saga by `sagaId`.
2. Verifying that the event belongs to the saga and the current step.
3. Checking whether `eventId` has already been processed.
4. Validating that the current state permits the transition.
5. Recording the processed event and the new state in the same transaction.
6. Persisting the request to dispatch the next command durably.
7. Committing and letting the adapter send the command/event afterward.

If steps 5 and 6 do not share the same storage boundary, the process may save the new state and crash before dispatching the command. Upon restart, the saga believes it has moved forward while the participant never received the request. An outbox can be used for the next command or event so updating saga state and recording the outbound message commit together.

Do not use a single boolean like `completed` to represent an entire multi-step workflow. State must be granular enough to know which steps have finished, who is currently being awaited, and what compensation is needed if a failure occurs.

## 8. Compensation and Cancellation Flows

The process manager must know which steps have completed and their corresponding compensations. When a step fails, it determines the compensation actions in the appropriate order.

For example, if inventory was reserved and payment was authorized, but creating the shipment failed:

1. Mark the saga in the `COMPENSATING` state.
2. Request to void the payment authorization.
3. Wait for the event confirming the void or record a failure.
4. Request to release the inventory reservation.
5. Wait for the event confirming the release.
6. Mark the order `CANCELLED` or escalate for manual handling if a compensation fails.

Compensation itself can also fail. Never mark a saga `COMPENSATED` merely because a compensation request was sent. You must receive the outcome of each action and have appropriate retries, timeouts, alerts, or intervention workflows.

Some business operations should not be compensated automatically. For example, a refund may require approval; a shipment that has already left the warehouse may require a recall process. The process manager should transition to `NEEDS_ATTENTION` and record the reason when it cannot recover safely on its own.

## 9. Timeouts and Long-Waiting Steps

A participant may never emit an outcome event due to a system error, a lost message, or a workflow waiting on a third party. A saga needs deadlines per step or for the overall workflow.

When a deadline expires, the process manager can:

- Send a status check request to the participant.
- Retry the command if the command is idempotent.
- Switch to the compensation branch.
- Mark the saga as `NEEDS_ATTENTION` for human handling.
- Emit an alert if the step has high business impact.

Do not treat the absence of an event as proof that the participant failed. The event might simply be delayed or sitting in a backlog. Before compensating, consider querying the participant's current state to avoid compensating a step that actually succeeded whose outcome event arrived late.

Timeouts should be persisted alongside saga state. An in-memory timer is insufficient for workflows that may span across restarts. A scheduler scanning overdue sagas, durable jobs, or an operationally managed scheduling service can be used.

## 10. Correlation, Ordering, and Late-Arriving Events

Every saga event should carry `sagaId` and `businessId`. A correlation ID helps stitch traces across multiple modules or services. Distinguish between correlation ID and event ID: a saga has many event IDs but shares the same `sagaId`/correlation ID.

Events can arrive in duplicate or out of order. The process manager must determine:

- Does the event have the right `sagaId` and `businessId`?
- Does the event belong to the currently awaited step?
- Has the event ID already been processed?
- Does the event carry a version or sequence number older than the current state?
- Has the saga already completed or been cancelled?

Unmatched events can be classified as `duplicate`, `stale`, or `unexpected`. Never silently apply an arbitrary state transition. Cases that cannot be classified automatically require structured logging and alerts.

If an event arrives late after the saga has already compensated, the process manager must follow an explicit policy. For example, if `InventoryReserved` arrives after the saga already sent `ReleaseInventory`, the system must verify the actual reservation and ensure the inventory is ultimately released. A stale event must never automatically move the saga back onto the success path.

## 11. Sagas Within a Modulith Application and Distributed Sagas

Spring Modulith typically organizes multiple modules inside a single application. Modules can use application events and the Event Publication Registry to track event delivery across listeners within the application. An internal saga can coordinate multiple modules without requiring an external message broker.

When a saga spans multiple applications or services, events must be externalized through a broker or adapter. In that setup, each application owns its own local transactions, publications, and consumer acknowledgements. The saga coordinator may live in a dedicated service or be partitioned by domain, depending on scale and ownership.

Distinguish three kinds of state:

- Event publication state: whether the framework has delivered the event to the corresponding listener.
- Message delivery state: whether the broker has delivered the message and the consumer has acknowledged it.
- Saga business state: which step the business workflow is currently at and what action comes next.

The Event Publication Registry does not replace a saga state store. Consumer acknowledgement also does not prove that the entire saga has completed. Each type of state must be stored and observed in the component that owns it.

## 12. Testing Sagas

Saga testing should focus on state transitions, duplicates, mid-workflow failures, and compensation. Do not test only the happy path.

Scenarios worth testing:

- The initial event creates the right saga instance and first command.
- A valid outcome event transitions the saga to the next step.
- A duplicate event does not produce duplicate commands or side effects.
- An event with a mismatched `sagaId` or `businessId` is rejected cleanly.
- Out-of-order events do not move the saga into an invalid state.
- A participant rejecting a step triggers the right compensation.
- Successful compensation transitions the saga to the appropriate terminal state.
- Failed compensation transitions the saga to `NEEDS_ATTENTION`.
- Timeouts are detected after an application restart.
- Unsent outbox commands resume sending after process recovery.
- Two instances concurrently processing the same saga do not lose updates.
- Outcome events arriving after saga cancellation are handled according to the late-event policy.

Test the process manager with mocked repositories and command ports in unit tests, then use integration tests with real publication persistence and messaging mechanisms to verify communication boundaries. You can use test fixtures describing a sequence of input events and the expected saga state after each step.

## 13. Observing and Operating Sagas

A saga can run anywhere from a few seconds to many hours or days. Dashboards should display active saga counts, the longest-waiting step, completion rates, compensation rates, and the number of sagas requiring intervention.

Useful metrics:

- Saga count by state.
- Age of the saga and age of the currently waiting step.
- Timeout count by step type.
- Success/failure rate per participant.
- Successful and failed compensation counts.
- Counts of `duplicate`, `stale`, or `unexpected` events.
- Number of sagas in the `NEEDS_ATTENTION` state.

Logs should include `sagaId`, `businessId`, `eventId`, `eventType`, `currentState`, `nextAction`, `participant`, `correlationId`, and the transition timestamp. Do not write sensitive payloads or secrets to logs.

Controlled operational actions should exist to inspect history, retry a step, request compensation, or manually close a saga. These operations must record the operator, timestamp, reason, and outcome. Never edit state directly in the database without auditing and a recovery procedure.

## 14. Common Design Mistakes

**Using a single transaction for an entire distributed workflow.** A transaction cannot automatically roll back independent systems. Split into local transactions and define compensations.

**Treating compensation as a rollback.** Compensation is a new business action that can fail or be only partially reversible. Track its outcome separately.

**Failing to persist saga state durably.** Restarts can lose in-flight workflows. Persist state, deadlines, and transition history.

**Using choreography for highly branched workflows without documentation.** Event flows become hard to reason about. Consider a process manager when centralized coordination is needed.

**Letting the process manager own participant data.** The coordinator becomes a dumping ground for multiple modules' business logic. Ask participants to perform actions through module APIs or commands and emit outcome events.

**Lack of idempotency.** Duplicate event delivery can reserve inventory or charge money multiple times. Use event IDs, `sagaId`, and appropriate unique constraints.

**Ignoring timeouts and late-arriving events.** Workflows can wait forever or mistakenly compensate a step that already succeeded. Persist deadlines and check participant state before irreversible actions.

**Treating the Event Publication Registry as a saga engine.** The registry tracks publication delivery; the process manager must still manage the state machine, compensation, timeouts, and business rules itself.

## Conclusion

A saga is a way to structure a multi-step business workflow using independent local transactions and compensation actions when progress cannot continue. Choreography distributes control across events; orchestration uses a process manager that persists state and decides the next step.

In Spring Modulith, application events and the Event Publication Registry provide the foundation for inter-module communication and publication recovery. The application still needs to build durable saga state, idempotency, timeouts, compensation, concurrency control, and operational observability. When each module retains ownership of its business domain and the process manager only coordinates progression, multi-step workflows can recover cleanly without breaking module boundaries.
