# The Next Command

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events let modules communicate using events describing what has happened. When a business workflow spans multiple modules or systems, a saga or process manager must decide the next step based on the current state and the outcome just received. That step is typically represented as a **command** sent to the module or service responsible for executing it.

"The next command" is the orchestration decision of the process manager: reading saga state, checking whether the incoming event is valid for that state, and then producing the appropriate command or concluding the workflow. This decision must be recoverable after failures, protected against duplicate processing, and respectful of business boundaries between modules.

## 1. Distinguishing Events and Commands

Both events and commands can travel over an application event bus or a message broker, but their semantics differ:

| Concept | Meaning | Example |
|---|---|---|
| Event | A fact that happened; interested consumers may react | `OrderPlaced`, `InventoryReserved` |
| Command | A request for a handler to perform an action | `ReserveInventory`, `CapturePayment` |
| Reply/result event | The published outcome of a command | `InventoryReserved`, `PaymentCaptured` |
| Timeout signal | Indicates that a step has waited past its deadline | `PaymentCaptureTimedOut` |

Events usually use past tense because they describe something that already happened. Commands express an action to be performed and have an explicit target handler. A command can be rejected, fail, or complete; its outcome is reflected via a corresponding event or reply.

A process manager should not emit a command merely upon receiving any event. It must verify which saga the event belongs to, whether the current state is awaiting the corresponding outcome, and which next step is allowed. Late or duplicate events must not cause the workflow to regress or trigger extra side effects.

## 2. Role of Sagas and Process Managers

A saga is a multi-step business workflow where each step runs in its own local transaction. When a step cannot proceed, the saga can issue compensating actions to return the system to an acceptable business state. A saga does not create an overarching ACID transaction across multiple services.

A process manager is the component that orchestrates the workflow. It persists progress state, receives events from steps, decides the next command, and tracks deadlines or failures. In an orchestration implementation, the process manager actively decides the next step. In choreography, modules react to each other's events without a central coordinator.

Example order workflow:

~~~mermaid
flowchart TD
    A["OrderPlaced"] --> B["ReserveInventoryCommand"]
    B --> C{"Inventory result"}
    C -->|Reserved| D["CapturePaymentCommand"]
    C -->|Rejected| X["CancelOrderCommand"]
    X --> X2["OrderCancelled"]
    D --> E{"Payment result"}
    E -->|Captured| F["ArrangeShipmentCommand"]
    E -->|Declined| G["ReleaseInventoryCommand"]
    F --> H{"Shipment result"}
    H -->|Arranged| I["CompleteOrderCommand"]
    I --> I2["OrderCompleted"]
    H -->|Failed| J["RefundPaymentCommand"]
    J --> J2["PaymentRefunded"]
    J2 --> G
    G --> G2["InventoryReleased"]
~~~

Each module owns its own behavior. Inventory decides whether stock can be reserved; Payment decides whether funds can be captured; Shipping decides whether a shipment can be arranged. The process manager coordinates these outcomes and chooses the next command without directly accessing any module's internal repository.

## 3. Persisting Saga State to Decide the Next Step

A process manager must persist at least the following information:

- **sagaId:** unique identifier for a single workflow execution.
- **businessKey:** business identifier used to look up the saga, such as `orderId`.
- **state:** current state of the workflow.
- **version:** state version for concurrent update control.
- **correlationId:** links events and commands belonging to the same workflow.
- **pendingCommandId:** command currently awaiting an outcome, if any.
- **deadline:** expiration time for the awaited step.
- **createdAt / updatedAt:** creation and update timestamps.
- **completedAt:** completion timestamp if the saga has finished.
- **failureReason:** failure cause or reason for switching to compensation.

Example states:

| State | Meaning |
|---|---|
| `WAITING_FOR_INVENTORY` | Requested inventory reservation, awaiting outcome |
| `WAITING_FOR_PAYMENT` | Inventory reserved, awaiting payment outcome |
| `WAITING_FOR_SHIPMENT` | Payment succeeded, awaiting shipment creation |
| `WAITING_FOR_COMPLETION` | Requested order completion, awaiting confirmation |
| `WAITING_FOR_CANCELLATION` | Requested order cancellation, awaiting confirmation |
| `COMPENSATING` | Executing compensating steps |
| `COMPLETED` | Workflow completed |
| `REJECTED` | Workflow rejected after required cancellation steps completed |
| `COMPENSATED` | Compensating steps completed |
| `FAILED_MANUAL_REVIEW` | Cannot recover automatically, requires manual handling |

State names should reflect what the process manager is awaiting or has confirmed. Avoid a generic boolean flag like **done**, because it cannot express which steps have completed and which are still pending.

State must be persisted durably. When the application restarts, the process manager loads pending sagas and resumes from persisted state. Never hold progress solely in in-memory variables or an unrecoverable callback chain.

## 4. Next-Command Decision Table

A state transition table is a clear way to review orchestration logic. For the order example, you can define:

| Current state | Received event | Next command or action | New state |
|---|---|---|---|
| `NEW` | `OrderPlaced` | `ReserveInventoryCommand` | `WAITING_FOR_INVENTORY` |
| `WAITING_FOR_INVENTORY` | `InventoryReserved` | `CapturePaymentCommand` | `WAITING_FOR_PAYMENT` |
| `WAITING_FOR_INVENTORY` | `InventoryRejected` | `CancelOrderCommand` | `WAITING_FOR_CANCELLATION` |
| `WAITING_FOR_CANCELLATION` | `OrderCancelled` | Emit no command; end rejected | `REJECTED` |
| `WAITING_FOR_PAYMENT` | `PaymentCaptured` | `ArrangeShipmentCommand` | `WAITING_FOR_SHIPMENT` |
| `WAITING_FOR_PAYMENT` | `PaymentDeclined` | `ReleaseInventoryCommand` | `COMPENSATING` |
| `WAITING_FOR_SHIPMENT` | `ShipmentArranged` | `CompleteOrderCommand` | `WAITING_FOR_COMPLETION` |
| `WAITING_FOR_COMPLETION` | `OrderCompleted` | Emit no command; end succeeded | `COMPLETED` |
| `WAITING_FOR_SHIPMENT` | `ShipmentFailed` | `RefundPaymentCommand` | `COMPENSATING` |
| `COMPENSATING` | `PaymentRefunded` | `ReleaseInventoryCommand` | `COMPENSATING` |
| `COMPENSATING` | `InventoryReleased` | Emit no command; end compensated | `COMPENSATED` |
| Any waiting state | `StepTimedOut` | Retry, query status, or compensating command per policy | Depends on outcome |

This table serves as the workflow's orchestration contract. Each row should specify which event is accepted, transition conditions, the generated command, and behavior when an event does not match. For complex workflows, express transitions with a state machine rather than deeply nested `if`/`else` branches.

Not every event produces a new command. If the event is a duplicate of an already-processed outcome, the process manager can ignore it after confirming duplication. If an event arrives out of order, it can be recorded for reconciliation, wait for a missing event, or route to an error branch. Never emit the next command based solely on event type without checking saga state.

## 5. Designing Commands with Clear Identifiers and Recipients

A command should be an immutable DTO describing the action to execute and carrying the minimum data the handler needs.

~~~java
public record ReserveInventoryCommand(
    UUID commandId,
    UUID sagaId,
    UUID correlationId,
    UUID causationId,
    UUID orderId,
    Instant issuedAt
) {}
~~~

Each identifier field has a specific role:

- **`commandId`** uniquely identifies the request to perform the action.
- **`sagaId`** links the command to the orchestration execution.
- **`correlationId`** links the entire chain of events and commands.
- **`causationId`** references the event that led to this command.
- **`orderId`** is the business key of the order.
- **`issuedAt`** supports tracking when the command was issued.

A command needs a recipient or destination determined via routing/configuration. Do not broadcast a command to every listener like an event if only one module is responsible for handling the action. If multiple handlers need to learn about what happened, publish an outcome event after the command is processed.

The command ID must remain stable across resends of the same request. If the process manager generates a new command ID on every retry, the handler will struggle to recognize the same business intent and risks reserving stock or charging funds multiple times. Generate the command once during the state transition and store its ID alongside the outbox or pending-command record.

## 6. Processing an Event and Emitting the Next Command Atomically

A critical principle is that updating saga state and recording the next command must be atomic within the same data transaction. If the process manager saves the new state but crashes before sending the command, the saga can stall. If the command is sent first and the transaction rolls back, the handler may perform an action that the process manager never recorded.

A transactional outbox closes this gap: inside the same transaction, the process manager updates the saga and writes the command to the outbox. A separate dispatcher reads the outbox and sends the command after the transaction commits. Once the broker confirms according to the configured mechanism, the dispatcher marks the record as sent. If the process crashes between sending and marking, the command may be resent; the handler must still be idempotent.

~~~mermaid
sequenceDiagram
    participant E as Event listener
    participant P as Process manager
    participant DB as Database
    participant O as Outbox dispatcher
    participant B as Broker
    E->>P: InventoryReserved
    P->>DB: Read saga and check state
    P->>DB: Update WAITING_FOR_PAYMENT
    P->>DB: Write CapturePaymentCommand to outbox
    DB-->>P: Commit
    O->>DB: Read unsent command
    O->>B: Publish command
    B-->>O: Publisher confirm
    O->>DB: Mark command sent
~~~

Example service handling the inventory reservation outcome:

~~~java
@Service
class OrderSagaProcessManager {

    private final OrderSagaRepository sagas;
    private final ProcessedEventRepository processedEvents;
    private final CommandOutbox outbox;
    private final Clock clock;

    OrderSagaProcessManager(
            OrderSagaRepository sagas,
            ProcessedEventRepository processedEvents,
            CommandOutbox outbox,
            Clock clock) {
        this.sagas = sagas;
        this.processedEvents = processedEvents;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public void onInventoryReserved(InventoryReserved event) {
        if (!processedEvents.claim(event.eventId())) {
            return;
        }

        OrderSaga saga = sagas.findById(event.sagaId())
            .orElseThrow(() -> new SagaNotFoundException(event.sagaId()));

        if (saga.state() != SagaState.WAITING_FOR_INVENTORY) {
            saga.recordUnexpectedEvent(event.eventId());
            sagas.save(saga);
            return;
        }

        UUID commandId = UUID.randomUUID();

        saga.waitForPayment(commandId, clock.instant());
        sagas.save(saga);

        outbox.append(new CapturePaymentCommand(
            commandId,
            saga.id(),
            saga.correlationId(),
            event.eventId(),
            saga.orderId(),
            clock.instant()
        ));
    }
}
~~~

This is illustrative code; the repository, inbox, and outbox must be implemented to participate in the same transaction. The `claim` method must rely on a unique constraint or equivalent mechanism so two concurrent consumers cannot both claim handling of the same event. If the event was already processed, the method returns without creating a new command.

If saga state is not what was expected, apply an explicit policy: record the unexpected event, check for duplicates, or move the workflow into a reconciliation state. Never silently transition state or emit the next command when preconditions are not met.

## 7. Connecting with Spring Modulith Application Events

In a Spring Modulith application, a process manager can receive application events via a listener. Example:

~~~java
@Component
class OrderSagaEventHandler {

    private final OrderSagaProcessManager processManager;

    OrderSagaEventHandler(OrderSagaProcessManager processManager) {
        this.processManager = processManager;
    }

    @ApplicationModuleListener
    void on(InventoryReserved event) {
        processManager.onInventoryReserved(event);
    }
}
~~~

**@ApplicationModuleListener** fits handling module events after the publishing transaction commits, following Spring Modulith's asynchronous listener model. Verify the actual version and transaction/async configuration of your application. The Event Publication Registry can track publications of transactional listeners to assist in detecting and recovering incomplete publications.

Module boundaries should make clear which module owns the process manager and which modules handle commands. The process manager depends only on published event/command contracts or ports. Never access internal repositories of Inventory, Payment, or Shipping to mutate their data directly.

If a command is handled within the same application, an internal port can route the request to the target module after commit. If a command travels through a broker or another process, an outbox dispatcher sends the message to the configured destination. Either way, the command needs a clear recipient, stable identity, and outcome handling.

Do not issue commands by directly invoking multiple services inside one large transaction and expecting that to act as a saga. Saga steps need local transactions and individual outcomes so they can be retried, compensated, or recovered after a process stop.

## 8. Handling Duplicate, Late, and Out-of-Order Events

Events can be redelivered due to retries, broker redeliveries, process restarts, or lost acknowledgements. Therefore, the process manager must deduplicate using `eventId`. An inbox table or processed-event table with a unique constraint on `eventId` is a common approach.

Beyond duplicates, handle out-of-order events. For example, `PaymentCaptured` arriving while the saga is still in `WAITING_FOR_INVENTORY` may stem from message delay, misconfiguration, or an event belonging to another saga. The process manager should check `sagaId`, `correlationId`, expected state, and business key before transitioning state.

Core principles:

- Accept only events valid for the current state.
- Record processed `eventId` in the same transaction as the saga update.
- Use `version`/optimistic locking to prevent two concurrent events from overwriting state.
- For early events, store them in a pending inbox or trigger reconciliation per policy.
- For stale events arriving after saga completion, record as duplicate or late and do not automatically reopen the saga.
- Provide a mechanism to query state from the owning module when outcomes are ambiguous.

Do not assume the broker always preserves business ordering across all consumers. Partition keys, queues, and consumer concurrency can affect receive and completion order. If a workflow depends on ordering per `orderId`, include a sequence/version in events and validate it before applying.

## 9. Timeouts and the Next Command When a Step Stalls

A command may fail to return an outcome because the target module errored, a message was lost, or a dependency went down. The process manager must store a deadline for the awaited step and have a mechanism to detect expirations.

Do not hold a thread using `sleep` to wait for a timeout. Store the deadline in saga state, then use a scheduler or periodic task to query overdue sagas. When a timeout is detected, the process manager decides the next step per policy:

- Resend the same command if the failure is recoverable and the command is idempotent.
- Send a query/status request to verify the outcome before retrying if it is unclear whether the handler ran.
- Switch to a compensating command if the business workflow cannot continue.
- Move to `FAILED_MANUAL_REVIEW` if external state cannot be safely determined.

Timeout signals should carry `sagaId`, `pendingCommandId`, and a deadline version/generation. When a success outcome arrives after a timeout was handled, the process manager can recognize the timeout belonged to an earlier step and handle the late outcome according to policy.

For example, payment capture times out, yet the payment gateway may have already collected the funds. Do not immediately emit a new capture command with a different `commandId`. Query transaction status using the idempotency key or payment reference before deciding whether to retry or refund.

## 10. Command Retries and Handler Idempotency

Retrying means resending the same business intent when a failure is potentially recoverable. Handlers must be idempotent because they may receive the same command multiple times. For an inventory reservation command, the handler can store `commandId` or `sagaId` along with the processing outcome and return the stored outcome upon seeing the same command again.

An inbox table can be used:

~~~sql
CREATE TABLE handled_command (
    command_id UUID PRIMARY KEY,
    handled_at TIMESTAMP NOT NULL,
    outcome VARCHAR(40) NOT NULL
);
~~~

The handler records `commandId` and updates business data in the same transaction. If `commandId` already exists, the handler does not repeat side effects; it can re-emit the stored result event so the process manager can proceed.

Classify errors properly:

| Error category | Action |
|---|---|
| Timeout or transient connection error | Retry the same `commandId` with backoff |
| Rate limit | Wait according to the dependency's limits |
| Invalid command data | Reject, log error, and do not retry indefinitely |
| Business rule rejection | Emit a result event indicating rejection |
| Uncertain outcome | Query status before issuing any new action |
| Retry limit exceeded | Compensate or escalate to manual handling |

Never generate a new `commandId` on every resend of the same command. If a genuinely new action is decided after the saga transitions state, that is a new command and requires a new ID.

## 11. Compensation and Subsequent Commands

Compensation is a counteracting business action when a workflow cannot continue. It is not a rollback of a transaction already committed in another module. For example, if payment succeeded but shipment creation failed, the process manager can request a refund and inventory release.

A compensation chain can be orchestrated as follows:

~~~mermaid
flowchart TD
    A["ShipmentFailed"] --> B["RefundPaymentCommand"]
    B --> C{"Refund result"}
    C -->|Refunded| D["ReleaseInventoryCommand"]
    C -->|Refund failed| E["Retry refund / manual review"]
    D --> F{"Release result"}
    F -->|Released| G["Mark saga compensated"]
    F -->|Failed| H["Retry release / manual review"]
~~~

Compensation can fail and also requires retries, timeouts, idempotency, and observability. The process manager should persist the state of each compensating step so on restart it can resume from any incomplete command.

Actions cannot always be reversed cleanly. An already-sent email cannot be unsent; a handed-over shipment may require a return workflow; a payment may require a refund rather than deleting capture history. Design compensation in business terms instead of assuming every step has a technical inverse.

## 12. Ensuring Recovery and Concurrency Safety

Because a process manager is stateful, it must handle restarts, multiple instances, and concurrent events.

Essential safeguards:

- Persist saga state, pending commands, and deadlines in durable storage.
- Wrap inbox, state transition, and outbox append in a transaction.
- Use optimistic locking or suitable locks to prevent two instances from transitioning the same saga concurrently.
- Place unique constraints on `eventId` and `commandId`.
- Outbox dispatchers may run in multiple instances, but must claim records safely.
- Retain state transition history for investigation and auditing.
- Provide recovery for unsent outbox entries and waiting sagas when the application restarts.

If the process manager processes the same saga from two concurrent events, both transactions might read the same state and decide the next command. Optimistic locking lets one transaction win while the other must re-read state and apply duplicate/late-event policy. Never rely solely on in-memory state checks.

Saga history should record the input event, before/after state, generated command, timestamp, `correlationId`, and outcome. Avoid storing unnecessary sensitive payloads. This history helps explain why the process manager chose a particular command.

## 13. Observing Orchestration Decisions

When a workflow stalls, the key question is not only whether a command was sent, but also why the process manager selected that command. Record:

- `sagaId`, `businessKey`, and `correlationId`.
- Input event and `eventId`.
- State before and after transition.
- Command type, `commandId`, and destination.
- Reason for choosing the command or reason no command was emitted.
- Deadline, attempts, retries, and most recent outcome.
- Compensation state and wait duration.

Useful metrics include saga counts by state, oldest saga age per state, pending command count, outbox backlog, command retries, late events, duplicate events, and failed compensations. Do not use `sagaId`, `orderId`, or `eventId` as metric tags due to high cardinality; granular identifiers belong in logs and traces.

A dashboard can display the number of sagas waiting on Inventory, Payment, or Shipping, the age of the oldest waiting step, and the number of sagas currently compensating. Alerts should tie to business deadlines, such as payments waiting past threshold or stalled compensations.

## 14. Testing the Next Command

Testing a process manager must validate both state transition decisions and generated commands, not merely verify that a listener method was called.

Key scenarios to include:

1. **Happy path:** `OrderPlaced` leads to `ReserveInventory`; `InventoryReserved` leads to `CapturePayment`; `PaymentCaptured` leads to `ArrangeShipment`; `ShipmentArranged` completes the saga.
2. **Business rejection:** `InventoryRejected` leads to order rejection or cancellation command per policy.
3. **Payment declined:** emits `ReleaseInventoryCommand` and completes compensation.
4. **Shipment failure:** emits `RefundPaymentCommand`, then `ReleaseInventoryCommand` once refund succeeds.
5. **Duplicate event:** the same `eventId` generates no additional command or side effect.
6. **Out-of-order event:** an event mismatched with current state is recorded and does not skip steps.
7. **Timeout:** an overdue step emits the right retry, query, or compensation command.
8. **Concurrent events:** two concurrent events do not emit two conflicting commands.
9. **Restart recovery:** sagas and outbox entries resume processing after a process restart.
10. **Outbox publish ambiguity:** a command may be resent, but idempotent handlers protect side effects.
11. **Compensation failure:** the saga maintains clear state and escalates to manual handling when limits are exceeded.
12. **Contract compatibility:** older events and commands still deserialize or are handled according to versioning policy.

With Spring Modulith, you can test module boundaries to ensure the process manager uses only published contracts. Integration tests should verify that listeners, transactions, the publication registry, and the outbox work together; pure state-machine tests can cover the transition table without a real broker.

## 15. Flow for Deciding the Next Command

When handling an event in a saga, the process manager can follow this sequence:

1. Receive the event and validate event type, schema version, `sagaId`, and correlation metadata.
2. Check whether `eventId` has already been processed.
3. Read saga state and version from durable storage.
4. Verify the event is valid for the current state and pending command.
5. Compute the state transition and next command from the decision table.
6. In the same transaction, mark the event processed, update saga state, and append the command to the outbox.
7. After commit, the dispatcher sends the command to the configured recipient.
8. The handler executes idempotently and emits an outcome event.
9. The process manager continues until the saga is `COMPLETED`, `REJECTED`, or compensated.
10. Monitor timeouts, retries, late events, and sagas needing manual handling.

The next command is the result of a business decision based on saga state, incoming event, and recovery policy. When the process manager persists state durably, writes transitions and outbox entries atomically, assigns stable command identities, and relies on idempotent handlers, multi-step workflows can continue safely across errors, retries, and restarts while keeping module boundaries intact.
