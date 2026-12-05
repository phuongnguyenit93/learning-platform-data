# What Is a Process Manager?

In an event-driven system, a business workflow may require multiple modules to participate and complete across several steps. For example, when a customer places an order, the system must reserve items in inventory, authorize payment, create a shipment request, and then mark the order as completed. Each step can run at a different time, can fail, and may require undoing part of the work already performed.

A **process manager** is a component that coordinates a multi-step business workflow over time. It receives events describing outcomes that have occurred, stores the current state of the workflow, decides the next step, and sends a request to the module responsible for executing that step. Upon receiving the result, the process manager updates its state and continues coordinating until the workflow completes, is cancelled, or requires intervention.

In a Spring Modulith application, application events allow modules to exchange events such as `OrderPlaced`, `InventoryReserved`, or `PaymentAuthorized`. The process manager uses these events to track progress. It does not replace the business responsibilities of individual modules: the Inventory module still decides how to reserve stock, the Payment module still decides how to process payments, and the process manager manages the sequence and state of the overall workflow.

## 1. Why a Process Manager Is Needed

A simple workflow can finish within a single transaction and a single service call. However, when a workflow spans multiple modules or systems, each step has its own transaction, latency, and failure modes. You cannot hold a database transaction open for several minutes while waiting on inventory, a payment gateway, and a shipping carrier.

For example, an order workflow:

1. The order is created.
2. Inventory reserves the product quantities.
3. Payment is confirmed.
4. The shipping carrier receives a shipment request.
5. The order transitions to a completed state.

Steps can fail. Inventory might be out of stock; the payment gateway might decline; the shipping system might be temporarily unavailable. If a later step fails, the system must know which steps succeeded and what compensation actions must be performed.

If each listener directly emits events for the next step without a shared place storing state, coordination logic easily becomes fragmented. When you need to add a step, change ordering, handle timeouts, or recover after a restart, the development team has to trace through many listeners and conditional branches. A process manager centralizes those decisions into a stateful workflow model.

## 2. Definition and Core Responsibilities

A process manager is a *stateful coordinator*. It typically has the following responsibilities:

- Receiving the initiating event and creating a process instance.
- Correlating subsequent events with the right process instance.
- Persisting the current state, data needed for the next step, and state version.
- Deciding the next command or action based on business rules.
- Tracking success, failure, and timeout outcomes.
- Issuing compensation commands when the workflow cannot continue.
- Preventing duplicate processing and handling out-of-order events.
- Concluding the workflow or transitioning to a state requiring human intervention.

A process manager should not perform a participant's work on its behalf. It does not directly reserve stock by modifying the Inventory module's tables, nor does it write payment status directly into the Payment module's database. It sends requests through published contracts and waits for outcomes from the module that owns that behavior.

A well-designed process manager stores enough information to answer: which workflow is running, which step it is on, which outcomes have been received, who it is waiting on, what the next retry is, and why the workflow stopped.

## 3. Process Managers in the Saga Pattern

A saga is a way of structuring a distributed business operation into a sequence of local transactions. Each participant updates the data it owns and emits an outcome event. If a step cannot complete, the saga can run compensation actions to bring the system to an acceptable business state.

A process manager is commonly the mechanism for coordinating an orchestration-style saga. It holds state and decides which participant is called next. Not every process manager has to be a saga: a process manager can also coordinate workflows that do not require compensation, such as a multi-step approval process. Conversely, a saga can be coordinated via choreography without a central process manager.

```mermaid
flowchart TD
    A[OrderPlaced] --> B[Process manager]
    B --> C[ReserveInventory command]
    C --> D[Inventory module]
    D --> E[InventoryReserved event]
    E --> B
    B --> F[AuthorizePayment command]
    F --> G[Payment module]
    G --> H[PaymentAuthorized event]
    H --> B
    B --> I[CreateShipment command]
    I --> J[Shipping module]
    J --> K[ShipmentCreated event]
    K --> B
    B --> L[OrderFulfillmentCompleted]
```

The process manager receives incoming events, updates process state, and emits the next command. Participating modules retain ownership of their data and logic. This preserves clear module boundaries within a modular monolith and also provides a foundation for extracting participants into separate services when needed.

## 4. Choreography and Orchestration

Two common approaches for coordinating steps in a saga are choreography and orchestration.

**Choreography** lets participants react to each other's events. For example, the Orders module emits `OrderPlaced`; the Inventory module listens to the event and emits `InventoryReserved`; the Payment module listens to `InventoryReserved` and emits `PaymentAuthorized`; the Shipping module listens to the payment event and starts shipping.

**Orchestration** uses a process manager as the place that decides the next step. Participants receive commands, execute business logic, and emit outcome events back to the process manager.

| Criterion | Choreography | Orchestration with a process manager |
|---|---|---|
| Next-step decision | Lives inside participants/listeners | Centralized in the process manager |
| Overall workflow state | May be scattered across participants | Stored in the process instance |
| Simple flows | Fewer coordination components | Adds a coordinator and state |
| Heavily branched flows | Easily becomes hard to trace across chained events | Can be modeled clearly with a state machine |
| Changing step order | May require editing many listeners | Typically more localized in coordination logic |
| Coupling points | Participants depend on each other's event contracts | Participants depend on command/event contracts with the process manager |
| Progress observability | Requires aggregating from multiple places | State can be inspected at the process instance |

Choreography fits short flows with few branches where participants react independently. A process manager is valuable when a workflow has many steps, conditions, timeouts, compensations, or requirements to query overall progress.

Do not funnel every event into a single process manager. Centralizing too many unrelated workflows into one coordinator creates a large component that is hard to deploy and becomes a bottleneck for change. Create process managers scoped to a business workflow with clear boundaries and a clear lifecycle.

## 5. Process Instances and State Machines

Each time a business workflow begins, the process manager creates a **process instance**. The instance has its own ID and links to the initiating aggregate or business entity, such as `orderId`.

A process instance typically stores:

| Field | Meaning |
|---|---|
| `processId` | Unique identifier of the workflow execution |
| `businessKey` | Related business ID, e.g., `orderId` |
| `state` | Current state of the workflow |
| `version` | Version for detecting concurrent updates |
| `createdAt` | Start timestamp |
| `updatedAt` | Most recent update timestamp |
| `deadlineAt` | Wait deadline for the current step, if any |
| `lastError` | Normalized error information for investigation |
| `completedAt` | End timestamp if finished |

Example state machine for an order workflow:

```mermaid
stateDiagram-v2
    [*] --> WAITING_FOR_INVENTORY
    WAITING_FOR_INVENTORY --> WAITING_FOR_PAYMENT: InventoryReserved
    WAITING_FOR_INVENTORY --> REJECTED: InventoryRejected
    WAITING_FOR_PAYMENT --> WAITING_FOR_SHIPMENT: PaymentAuthorized
    WAITING_FOR_PAYMENT --> COMPENSATING_INVENTORY: PaymentRejected
    COMPENSATING_INVENTORY --> REJECTED: InventoryReleased
    WAITING_FOR_SHIPMENT --> COMPLETED: ShipmentCreated
    WAITING_FOR_SHIPMENT --> COMPENSATING_PAYMENT: ShipmentFailed
    COMPENSATING_PAYMENT --> COMPENSATING_INVENTORY: PaymentRefunded
    COMPENSATING_INVENTORY --> CANCELLED: InventoryReleased
```

Each event is valid only in specific states. For example, `PaymentAuthorized` should only transition an instance in `WAITING_FOR_PAYMENT` to `WAITING_FOR_SHIPMENT`. If the event arrives when the instance is already `CANCELLED`, the process manager must apply an explicit policy: ignore as duplicate, record a late event, or trigger a compensation workflow. Never transition state merely because an event has a matching name.

## 6. Distinguishing Events and Commands

An event describes something that has happened or been confirmed, such as `InventoryReserved`. A command describes an action a participant is being asked to perform, such as `ReserveInventory`.

| Concept | Example | Meaning |
|---|---|---|
| Event | `OrderPlaced` | The order has been created |
| Command | `ReserveInventory` | Ask the Inventory module to reserve stock |
| Event | `InventoryReserved` | Inventory succeeded in reserving stock |
| Command | `AuthorizePayment` | Ask the Payment module to authorize payment |
| Event | `PaymentRejected` | Payment was declined |
| Compensation command | `ReleaseInventory` | Ask Inventory to release reserved stock |

An event may have multiple subscribers. A command typically has one owner responsible for executing it. If Spring application events are used to carry commands, maintain command type conventions and ensure only the participant owning that command handles it. For operations that call a module API directly within the same application, you can use the module's public interface instead of broadcasting a command as an event.

Do not name commands as if the outcome had already occurred. `PaymentAuthorized` is an event; `AuthorizePayment` is a command. Keeping this distinction clear helps the process manager know when it is requesting an action and when a participant has confirmed an outcome.

## 7. Example Event and Command Contracts

Contracts can be immutable Java records containing only the data required for a participant to act or report an outcome:

```java
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    String customerId,
    List<OrderLine> lines,
    Instant occurredAt
) {}

public record OrderLine(
    UUID productId,
    int quantity,
    BigDecimal unitPrice
) {}

public record ReserveInventoryCommand(
    UUID processId,
    UUID orderId,
    List<OrderLine> lines,
    Instant requestedAt
) {}

public record InventoryReserved(
    UUID eventId,
    UUID processId,
    UUID orderId,
    String reservationId,
    Instant occurredAt
) {}

public record InventoryRejected(
    UUID eventId,
    UUID processId,
    UUID orderId,
    String reasonCode,
    Instant occurredAt
) {}
```

`processId` links the event to the exact workflow execution. `orderId` is the business key for domain lookups. `eventId` identifies a specific event and must remain stable across retries. `reasonCode` should be an error code with stable semantics, avoiding reliance on free-form messages or exception strings.

In larger systems, contracts may also need `correlationId`, `causationId`, `schemaVersion`, and trace metadata. Include only fields with clear semantics that consumers actually use.

## 8. Processing Flow in Spring Modulith

In a modular monolith, a process manager can be a module or application service that listens to public events from participating modules. Participants receive commands via module APIs or clearly routed event contracts, then emit outcome events.

One way to organize responsibilities:

1. The Orders module commits the order and publishes `OrderPlaced`.
2. The process manager receives the event and creates a process instance in the `WAITING_FOR_INVENTORY` state.
3. The process manager emits `ReserveInventoryCommand` or invokes a port on the Inventory module.
4. Inventory executes stock reservation in its own transaction and emits `InventoryReserved` or `InventoryRejected`.
5. The process manager receives the outcome, checks state, and emits the next command.
6. The workflow continues to a terminal state such as `COMPLETED`, `REJECTED`, or `CANCELLED`.

Module diagram:

```mermaid
flowchart LR
    O[Orders module] -->|OrderPlaced| P[Process manager]
    P -->|ReserveInventory| I[Inventory module]
    I -->|InventoryReserved / InventoryRejected| P
    P -->|AuthorizePayment| Pay[Payment module]
    Pay -->|PaymentAuthorized / PaymentRejected| P
    P -->|CreateShipment| S[Shipping module]
    S -->|ShipmentCreated / ShipmentFailed| P
```

Spring Modulith helps enforce module boundaries and supports application event publication. `@ApplicationModuleListener` can be used for asynchronous listeners with appropriate transaction boundaries depending on configuration and version. The Event Publication Registry tracks publications and recovers incomplete publications according to the persistence implementation.

Spring Modulith does not automatically provide a general-purpose saga/process manager engine simply by adding annotations. The application must still define process state, transitions, correlation, timeouts, compensation, and persistence. If a workflow requires a dedicated workflow engine, evaluate the appropriate tool rather than cramming every capability into listeners.

## 9. Minimal Process Manager Example

The following example illustrates receiving an initiating event, persisting process state, and publishing a command. The entity/repository/command contracts are application-defined components; this is an architectural skeleton, not a built-in Spring Modulith saga engine API.

```java
@Component
class OrderProcessListener {

    private final OrderProcessManager processManager;

    OrderProcessListener(OrderProcessManager processManager) {
        this.processManager = processManager;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        processManager.start(event);
    }
}

@Service
class OrderProcessManager {

    private final OrderProcessRepository processes;
    private final ApplicationEventPublisher events;

    OrderProcessManager(
        OrderProcessRepository processes,
        ApplicationEventPublisher events
    ) {
        this.processes = processes;
        this.events = events;
    }

    @Transactional
    public void start(OrderPlaced event) {
        if (processes.existsByOrderId(event.orderId())) {
            return;
        }

        var process = OrderProcess.waitingForInventory(
            UUID.randomUUID(),
            event.orderId(),
            event.eventId()
        );
        processes.save(process);

        events.publishEvent(new ReserveInventoryCommand(
            process.id(),
            event.orderId(),
            event.lines(),
            Instant.now()
        ));
    }
}
```

This example assumes `OrderPlaced` contains or allows retrieving the order lines to reserve. In production code, `existsByOrderId` needs a database unique constraint so two concurrent initiating events do not create two process instances. Emitting the command in the same transaction must be durably guaranteed via appropriate event publication persistence/outbox; do not trigger external side effects before the process state is committed.

If commands are represented as Spring application events, ensure only the Inventory module registers a handler for that command type. If commands are module API calls, place the interface at the module boundary and invoke it through a port. Choose the communication style based on asynchronous requirements and acceptable coupling.

## 10. Handling Outcome Events and Transitions

When a participant emits `InventoryReserved`, the process manager looks up the instance by `processId`, checks the current state, and transitions to waiting for payment:

```java
@ApplicationModuleListener
void on(InventoryReserved event) {
    processManager.inventoryReserved(event);
}

@Transactional
public void inventoryReserved(InventoryReserved event) {
    var process = processes.findById(event.processId()).orElseThrow();

    if (process.state() != WAITING_FOR_INVENTORY) {
        handleUnexpectedOrDuplicate(process, event);
        return;
    }

    process.recordReservation(event.reservationId());
    process.moveTo(WAITING_FOR_PAYMENT);

    events.publishEvent(new AuthorizePaymentCommand(
        process.id(),
        process.orderId(),
        process.paymentAmount()
    ));
}
```

`recordReservation`, `moveTo`, and `paymentAmount` are behaviors on the application-designed process entity. Updating state and creating the publication for the command must be coordinated in the same transaction or through an outbox to avoid two failure modes: state transitioned while the command was lost, or the command was sent even though state rolled back.

Each transition should be a conditional business decision. Never update state by arbitrarily assigning values from a payload. Always verify which process the event belongs to, which states are permitted to accept that event, and whether the event has already been processed.

## 11. Durable State Persistence

A process manager must survive restarts and deployments. Do not keep state only in instance fields, a `Map`, or an in-memory `ConcurrentHashMap`. Persist process instances in a database or an appropriate durable store.

A simple table might have this structure:

```sql
CREATE TABLE order_process (
    process_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    state VARCHAR(64) NOT NULL,
    reservation_id VARCHAR(128),
    payment_id VARCHAR(128),
    shipment_id VARCHAR(128),
    version BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    deadline_at TIMESTAMP,
    completed_at TIMESTAMP
);
```

This is an illustrative schema; add domain columns and indexes as appropriate. The unique `order_id` ensures one order has only one process instance according to the example's rules. `version` supports optimistic locking when multiple listeners or workers may update the same instance.

JPA `@Version` can be used:

```java
@Entity
class OrderProcess {

    @Id
    private UUID id;

    @Column(nullable = false, unique = true)
    private UUID orderId;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private OrderProcessState state;
}
```

Optimistic locking detects when two transactions update the same instance concurrently. On conflict, the application must retry the read/transition according to policy and re-check whether the event is still valid. Never blindly retry a transition that another process execution already completed.

## 12. Correlation and Workflow Identifiers

An event may relate to multiple workflows or be emitted multiple times. The process manager needs to locate the right instance to handle. Common identifiers include:

- `processId`: identifies the workflow execution.
- `businessKey`: business identifier such as `orderId`.
- `eventId`: unique identifier of the event.
- `correlationId`: links messages belonging to the same business flow or request chain.
- `causationId`: indicates which event/command directly caused the current message.

Do not confuse `correlationId` with `processId`. One correlation may span multiple processes or event types; one process ID identifies a specific workflow run. Choose clear correlation keys in contracts and persist them in process state or event metadata where needed.

When an event lacks `processId`, the process manager can look up by business key. If the business key is not unique over time or a single business entity can launch multiple workflows, include a workflow type or sequence to prevent miscorrelating events.

## 13. Idempotency and Duplicate Events

Application events can be reprocessed when a listener fails, a publication is recovered, or a message is redelivered by a broker. The process manager must be idempotent so the same event does not apply a state transition twice or emit unintended duplicate commands.

An Inbox table can record processed events:

```sql
CREATE TABLE process_inbox (
    process_id UUID NOT NULL,
    event_id UUID NOT NULL,
    received_at TIMESTAMP NOT NULL,
    PRIMARY KEY (process_id, event_id)
);
```

Within the handling transaction, the process manager writes `event_id` into the Inbox alongside the state transition and the next command's publication. If the event ID already exists, ignore the duplicate side effect. Writing the Inbox record and updating process state must be atomic; if split across transactions, an event could be marked processed even though the transition failed, or the transition could run twice on retry.

In addition to the Inbox, the state machine must also guard states. For example, if the process is already in `WAITING_FOR_PAYMENT`, a duplicate `InventoryReserved` must not emit `AuthorizePaymentCommand` again. These two layers reinforce each other: the Inbox detects duplicate event IDs; state transitions protect business invariants.

Participants also need idempotency for commands. If the process manager sends `ReserveInventoryCommand` twice due to a confirmation timeout, the Inventory module should recognize the same `processId`/command ID and avoid reserving stock twice.

## 14. Handling Out-of-Order and Late Events

Asynchronous systems do not guarantee that all events arrive in the order they were created, especially across multiple partitions, retries, or multiple listeners. The process manager must determine which events are valid in the current state.

For example, `PaymentAuthorized` might arrive after the process timed out and started cancelling the order. Ignoring the event in that case could leave an authorized payment unrefunded. The process manager must persist state and apply a late-event policy: issue a refund command, open a compensation flow, or transition to a state requiring intervention.

Common handling strategies:

- Validate legal transitions before updating state.
- Attach a sequence/version to events if a participant emits multiple ordered outcomes.
- Park events that cannot be handled immediately in a pending state when a preceding event is missing.
- Distinguish duplicates, stale events, and unexpected events.
- Record logs/audits for rejected or late events.

Do not automatically discard every out-of-order event. For events with financial or resource impact, define compensation rules so incurred obligations are not missed.

## 15. Timeouts and Scheduled Reminders

A participant may fail to reply: a message may be lost, a consumer may be down, an external system may be unresponsive, or an outcome may have errored. The process manager needs a deadline for the step it is awaiting.

For example, after sending `AuthorizePaymentCommand`, the process moves to `WAITING_FOR_PAYMENT` and sets `deadlineAt`. A scheduler or durable timeout mechanism scans overdue processes and emits `PaymentAuthorizationTimedOut` or directly requests a compensation step.

Timeouts must be persisted durably. Do not rely solely on `Thread.sleep` or an in-memory timer, as an application restart wipes the schedule. With multiple instances, the scheduler must claim work safely or use distributed coordination/locking to prevent multiple nodes from firing the same timeout.

A timeout does not prove the participant failed. The response may simply be late. Before compensating, define how outcomes arriving after the deadline are handled. For payments, for instance, a timeout might cause the process to start cancellation while the payment gateway still confirms success later. Support inquiry/status checks or compensation when the final outcome appears.

## 16. Compensation and Compensating Actions

In a saga, a single database transaction cannot be rolled back across multiple participants. Instead, the process manager asks participants to execute compensating actions to reach an acceptable business state.

Examples:

| Succeeded action | Possible compensating action |
|---|---|
| Reserve inventory | Release reserved inventory |
| Collect payment | Refund payment or create a refund request |
| Create shipment | Cancel shipment if carrier still permits |
| Grant access | Revoke access or record an adjustment |

Compensation does not necessarily restore the exact original physical state. For example, a refund may be a new transaction that takes time to settle; a shipment that has left the warehouse may no longer be cancellable. Therefore, a compensating action is an independent business operation that can fail and also needs retries/idempotency.

The process manager should record completed steps and their corresponding compensation progress. Never issue compensation commands based on guesswork; only compensate actions that were confirmed or actions with uncertain outcomes investigated according to policy.

## 17. Completion and Terminal States

A process manager needs clearly defined terminal states. Examples:

- `COMPLETED`: all mandatory steps have completed.
- `REJECTED`: the workflow was declined before any action requiring compensation occurred.
- `CANCELLED`: compensation steps completed and the workflow was cancelled.
- `COMPENSATION_FAILED`: a compensating action failed and requires retry or intervention.
- `MANUAL_INTERVENTION`: the workflow requires an operator decision.

Terminal states should not accept further normal transitions. However, the system still needs to handle late or duplicate messages safely. Audit events can still be recorded even after the process is terminal to support investigation and deciding follow-up actions.

Do not lump every error case into `FAILED`. Separating business rejections, transient technical errors, timeouts, and compensation failures helps dashboards and operational procedures reflect the true state.

## 18. Transaction Boundaries and Command/Event Reliability

A critical risk is that the process manager updates state without sending the next command, or sends the command while the state-update transaction rolls back.

Examples:

- The process manager commits `WAITING_FOR_PAYMENT` but the application crashes before sending `AuthorizePaymentCommand`: the workflow stalls.
- The command reaches the Payment module, yet the transaction saving process state rolls back: the participant performs work while the process manager still believes it never sent the command.

To close this gap, coordinate state updates and publication persistence within the same database transaction, using the Event Publication Registry or an outbox depending on architecture. When sending via a broker, publisher confirms and retries indicate publish status per broker semantics, though timeouts can still leave uncertain outcomes. Consumers/participants need idempotency.

Do not hold a database transaction open while waiting on a participant or external system. Each step of the process manager and each participant should run short local transactions. When durable command dispatch is required, persist the send intent inside the transaction and let a dispatcher execute it after commit.

## 19. Observing and Operating Process Managers

A process manager makes workflow state queryable. You should monitor:

- Active process instances by workflow type and state.
- Age of the oldest process in each waiting state.
- Processes past deadline and timeouts processed.
- Completion, rejection, cancellation, and manual intervention rates.
- Command/participant retry counts and failed compensations.
- Duplicate, stale, or out-of-order event counts.
- End-to-end completion time and duration per step.

Logs and traces should include `processId`, business key, `eventId`, `correlationId`, before/after state, command type, participant, and attempt. Do not include sensitive payloads or unnecessary personal data in logs. Metric labels must have bounded cardinality; individual process IDs belong in logs/traces or dedicated lookup tools.

Dashboards should help operators locate stuck processes, see which participant is awaited, how many attempts have been made, and whether any compensations are running. For `MANUAL_INTERVENTION`, establish an owner, runbooks, and auditing for human decisions.

## 20. Testing Process Managers

Testing should focus on state transitions and asynchronous scenarios rather than merely asserting that a listener was invoked.

| Scenario | What to verify |
|---|---|
| Valid initiating event | Creates exactly one process instance and emits the first command |
| Duplicate initiating event | Does not create duplicate processes or commands |
| Participant success outcome | Transitions state and emits the right next command |
| Participant rejection | Transitions to the proper error or compensation branch |
| Redelivered event ID | Inbox/state guard prevents duplicate transition |
| Out-of-order event | Does not violate invariants; parked or handled per policy |
| Event arriving after timeout | Triggers late-outcome handling rules |
| Process past deadline | Timeout fires once via a safe claim mechanism |
| Compensation succeeds | Workflow reaches the appropriate terminal state |
| Compensation fails | Persists error state and retries/escalates properly |
| Two workers update same instance | Optimistic locking or claim prevents lost updates |
| Restart between two steps | Process recovers and unsent commands are safely re-dispatched |

In unit tests, test the state machine with input events and assert output state/commands. In integration tests, use a real database and appropriate event publication persistence to confirm state and publications commit together. Concurrency tests should run two independent transactions or workers to verify process instances are not duplicated or overwritten.

## 21. When to Use a Process Manager

A process manager is appropriate when:

- The workflow spans multiple modules or services and multiple transactions.
- There are multiple conditional branches, timeouts, or compensations.
- You need visibility into the overall state of each execution.
- Retries, restart recovery, and progress auditing are needed.
- Coordination rules need to evolve independently of participant logic.

Simpler choreography may be better when steps are few, independent, and do not need centralized workflow state. Do not create a process manager just to forward a single event without meaningful state or coordination rules.

If a workflow involves hundreds of steps, complex timers, subprocesses, human tasks, and advanced workflow management needs, consider a dedicated workflow engine. Spring Modulith provides module boundaries and event publication; the state machine and process persistence remain application responsibilities unless a dedicated engine is integrated.

## 22. Design Checklist

- [ ] The workflow has a clear business purpose, owner, and start/end points.
- [ ] Each process instance has a `processId` and an appropriate business key.
- [ ] The state machine defines valid transitions and terminal states.
- [ ] Events and commands are clearly separated in meaning and ownership.
- [ ] Each participant owns its own data and business logic.
- [ ] Process state is persisted durably, not kept only in memory.
- [ ] Correlation, event ID, and causation metadata are sufficient to match messages.
- [ ] Duplicate, stale, and out-of-order events have explicit policies.
- [ ] Commands and participants are idempotent under retries or redelivery.
- [ ] Timeouts are persisted durably and safe across multiple instances.
- [ ] Compensations are defined, can fail, and have their own retries.
- [ ] State updates and command publications are coordinated via transactions/outbox.
- [ ] Recovery after restarts and handling of stuck processes are in place.
- [ ] Metrics, logs, traces, and manual intervention procedures exist.
- [ ] Transitions, duplicates, timeouts, compensations, and concurrency are tested.

A process manager is the stateful coordinator for a long-running business workflow. It receives events, updates the process instance, decides the next command, and handles failures or compensations according to a state machine. In Spring Modulith, application events and the Event Publication Registry support communication and publication recovery; the application must still design state, correlation, idempotency, timeouts, and compensation rules so workflows can resume safely after errors or restarts.
