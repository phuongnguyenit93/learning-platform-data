# Saga State

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate via business events, reducing direct coupling and protecting business boundaries. When a workflow spans multiple modules and multiple transactions, the system needs to know which step the workflow is on, which steps have completed, which step is waiting, and when to switch to compensation. **Saga state** persists that business progress so the workflow can resume after delayed events, listener failures, or application restarts.

A saga is not merely a sequence of events published one after another. It is a business workflow with identity, steps, transition conditions, and a final outcome. State must be persisted durably and mutated according to explicit rules; relying solely on in-memory variables inside listeners will cause the application to lose coordination capability when a process stops.

## 1. Why a Saga Needs State

Suppose an order workflow involves three modules:

1. Order creates an order and requests Inventory to reserve stock.
2. Inventory reserves stock and emits a confirmation.
3. Order requests Payment to capture funds.
4. Payment confirms payment and Order completes the order.

Each module has its own transaction. Between steps, the workflow might wait for milliseconds or minutes. A listener might process an event and crash before the next step is emitted; an event might arrive twice; or the payment step might time out even though the provider received the request. You cannot infer the overall state solely from a single event in memory.

Saga state answers these questions:

- Which workflow is being tracked and which order does it belong to?
- Which steps have been requested, are in progress, have completed, or have failed?
- Is a newly received event valid for the current step?
- Should it proceed forward, retry, or compensate?
- Has the workflow completed, been compensated, or does it require operator intervention?

For example, after Inventory confirms reservation, the saga may sit in `WAITING_FOR_PAYMENT`. If `PaymentFailed` arrives, the saga transitions to `COMPENSATING` and emits a request to release the reservation. Only when `InventoryReleased` is received and confirmed does the saga transition to `COMPENSATED`.

## 2. Distinguishing Saga State and Publication State

The Spring Modulith Event Publication Registry tracks the delivery of an event to a transactional listener. A saga stores the business state of the entire workflow. The two types of state are related, but neither replaces the other.

| State | Scope | Example |
| --- | --- | --- |
| Publication incomplete/completed | One delivery of an event to a specific listener. | Whether the listener handling `OrderConfirmed` has been confirmed complete. |
| Saga state | The entire multi-step, multi-module business workflow. | Whether the order is awaiting payment, compensating, or completed. |
| Step state | A specific step within the saga. | Whether the reservation was requested, reserved, or released. |

A `completed` publication only indicates that the listener processed the message according to the registry's mechanism. It does not prove the saga reached its final goal. For example, a listener may receive `PaymentFailed`, update the saga to `COMPENSATING`, and emit a compensation request; the `PaymentFailed` publication is `completed` while the saga is still waiting for Inventory to release stock.

Conversely, an `incomplete` publication does not tell you the overall state of the saga. It is a signal that delivery to the listener has not yet been confirmed complete and requires investigation or recovery. Therefore, you must observe both the publication registry and the saga state table.

## 3. Overall State Model

There is no mandatory set of state names for all sagas. Choose states that clearly reflect business progress and separate in-flight states from terminal outcomes. A reference model:

| State | Meaning | Allowed transitions to |
| --- | --- | --- |
| `STARTED` | The saga has been created and coordination has begun. | `WAITING_FOR_INVENTORY`, `FAILED` |
| `WAITING_FOR_INVENTORY` | Reservation request sent and awaiting outcome. | `WAITING_FOR_PAYMENT`, `COMPENSATING`, `REQUIRES_ATTENTION` |
| `WAITING_FOR_PAYMENT` | Stock has been reserved; awaiting payment outcome. | `COMPLETED`, `COMPENSATING`, `REQUIRES_ATTENTION` |
| `COMPENSATING` | Forward progress halted; executing required compensating actions. | `COMPENSATED`, `REQUIRES_ATTENTION` |
| `COMPLETED` | All mandatory forward steps have completed. | Terminal state |
| `COMPENSATED` | Required compensating actions completed per business rules. | Terminal state |
| `FAILED` | Workflow failed before creating commitments needing compensation or ended per failure policy. | Terminal state or manual domain handling |
| `REQUIRES_ATTENTION` | Cannot continue safely on its own; requires investigation or intervention. | `COMPENSATING`, `COMPLETED`, `COMPENSATED`, or manual handling state |

`FAILED` and `COMPENSATED` are not synonymous. `FAILED` describes a failed workflow outcome; `COMPENSATED` describes that previously created commitments were resolved through required compensating actions. A saga may experience a payment failure and end as `COMPENSATED` after successfully releasing inventory.

Do not use a single boolean flag such as `completed` or `failed` for the whole workflow. A single flag cannot express waiting on a module, retrying, compensating, or needing intervention.

## 4. Tracking Individual Step State

The overall state tells you where the saga stands, but when a workflow has many steps or branches, you must store individual step states as well. For example:

| Step | Possible states | Data to track |
| --- | --- | --- |
| Reserve inventory | `REQUESTED`, `SUCCEEDED`, `FAILED`, `COMPENSATED` | `reservationId`, `eventId`, timestamps, and latest error |
| Charge payment | `REQUESTED`, `SUCCEEDED`, `FAILED`, `UNKNOWN` | `paymentTransactionId`, `idempotencyKey`, provider outcome |
| Release inventory | `NOT_REQUIRED`, `REQUESTED`, `SUCCEEDED`, `FAILED` | `reservationId`, `compensationId`, attempt count |
| Refund payment | `NOT_REQUIRED`, `REQUESTED`, `SUCCEEDED`, `FAILED`, `UNKNOWN` | `paymentTransactionId`, `refundId`, reconciliation outcome |

The `UNKNOWN` state is useful when an external system's outcome is unclear. For example, a charge request times out; a timeout does not prove the provider did not charge the customer. Never automatically issue a new charge request with a different key simply because no response arrived. Query the transaction status or retry with the same idempotency key per the provider's contract.

Each step should have a stable identifier, state, start/end timestamps, and necessary error information. For retryable steps, persist attempt counts or attempt history at a level useful for operations. You do not need to copy full event payloads into the saga table if only identifiers and coordination data are required.

## 5. State Machine and Transition Conditions

Every incoming event must be evaluated against the current state and business conditions. Do not let listeners unconditionally overwrite saga state for any event they receive.

Example transitions:

~~~mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> WAITING_FOR_INVENTORY: request inventory reservation
    WAITING_FOR_INVENTORY --> WAITING_FOR_PAYMENT: InventoryReserved
    WAITING_FOR_INVENTORY --> COMPENSATING: cannot continue
    WAITING_FOR_PAYMENT --> COMPLETED: PaymentCaptured
    WAITING_FOR_PAYMENT --> COMPENSATING: PaymentFailed
    COMPENSATING --> COMPENSATED: all compensation steps completed
    COMPENSATING --> REQUIRES_ATTENTION: compensation cannot self-recover
    REQUIRES_ATTENTION --> COMPENSATING: controlled compensation resume
    REQUIRES_ATTENTION --> COMPENSATED: manual handling confirmed
    COMPLETED --> [*]
    COMPENSATED --> [*]
~~~

A valid transition typically needs to verify:

- Does the event's `sagaId` point to an existing saga?
- Does the event type match the currently awaited step?
- Does the event have the matching `orderId`, `reservationId`, or `paymentTransactionId`?
- Has the event already been applied?
- Is the aggregate or step version newer than the persisted version?
- Is the saga already in a terminal state or compensating such that a forward event arrived late?

If conditions are not met, act according to an intentional policy: ignore an already-processed duplicate event, record an early event for later processing, route to an investigation queue, or mark `REQUIRES_ATTENTION`. Never silently turn an invalid event into a success state.

## 6. Saga Identity and Data

Each saga needs a unique, stable `sagaId` throughout its lifecycle. Events emitted during the workflow should carry `sagaId` so the process manager finds the right instance. In addition, events commonly need `eventId`, a business key, `stepId`, or `aggregateVersion` for deduplication and ordering.

Example events:

~~~java
public record InventoryReserved(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    UUID reservationId,
    long orderVersion,
    Instant occurredAt
) {}

public record PaymentCaptured(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    UUID paymentTransactionId,
    Instant occurredAt
) {}
~~~

A saga record might store:

| Field | Purpose |
| --- | --- |
| `sagaId` | Primary identifier of the workflow. |
| `businessKey` | Links to `orderId` or the main business entity. |
| `state` | Current overall state. |
| `stateVersion` | Version for concurrent update control. |
| `currentStep` | Step currently awaited or being coordinated. |
| `startedAt`, `updatedAt` | Tracks lifetime and latency. |
| `deadlineAt` | Business deadline to detect stalled workflows. |
| `lastErrorCode` | Most recent error code for investigation. |

Do not store credentials, tokens, or sensitive payment details inside saga state. Store only necessary transaction identifiers and references to protected storage.

## 7. Process Manager Coordinating the State Machine

The process manager is the component that holds workflow state and decides which event to publish next. Unlike a listener handling a single isolated event, the process manager knows which step the saga is on and uses received outcomes to pick the next step.

For example, when `InventoryReserved` arrives, the process manager verifies the saga is in `WAITING_FOR_INVENTORY`, stores `reservationId`, and moves to `WAITING_FOR_PAYMENT`. It then publishes `ChargePaymentRequested`. When `PaymentCaptured` arrives, the process manager confirms the matching saga and payment transaction and transitions to `COMPLETED`.

A listener in Spring Modulith can delegate events to the process manager:

~~~java
@Component
@RequiredArgsConstructor
class OrderSagaEventListener {

    private final OrderSagaProcessManager processManager;

    @ApplicationModuleListener
    void on(InventoryReserved event) {
        processManager.handle(event);
    }

    @ApplicationModuleListener
    void on(PaymentCaptured event) {
        processManager.handle(event);
    }
}
~~~

The process manager updates state inside a transaction:

~~~java
@Service
@RequiredArgsConstructor
class OrderSagaProcessManager {

    private final OrderSagaRepository sagas;
    private final ApplicationEventPublisher events;

    @Transactional
    public void handle(InventoryReserved event) {
        OrderSaga saga = sagas.findById(event.sagaId())
            .orElseThrow(() -> new SagaNotFoundException(event.sagaId()));

        if (saga.isAlreadyApplied(event.eventId())) {
            return;
        }

        if (!saga.isWaitingForInventory()
                || !saga.matchesOrder(event.orderId())) {
            saga.recordUnexpectedEvent(event.eventId());
            return;
        }

        saga.recordInventoryReservation(
            event.reservationId(),
            event.orderVersion()
        );
        saga.moveToWaitingForPayment();

        events.publishEvent(new ChargePaymentRequested(
            UUID.randomUUID(),
            saga.getSagaId(),
            saga.getOrderId()
        ));
    }
}
~~~

The methods on `OrderSaga` and the repository in this example are illustrative APIs to be implemented according to your application's persistence model. The core principle is checking state, recording the applied event, transitioning state, and publishing the next-step request within an appropriate transaction boundary.

The process manager should not directly update tables belonging to Inventory or Payment. It publishes commands/events asking the data-owning module to perform the work and awaits the outcome event. That way, the state machine coordinates the workflow while keeping domain ownership in each module.

## 8. Durable State Persistence and Concurrency Handling

A saga can outlive a single request or application instance. State must be stored in a database or another durable store. When the application restarts, the process manager loads pending sagas and continues handling subsequent events.

Multiple events may target the same saga concurrently. For example, a timeout and `PaymentCaptured` might arrive almost simultaneously. If both handlers read `WAITING_FOR_PAYMENT` and write new state, one update could overwrite the other. Protect state transitions using optimistic locking, transaction isolation, or an appropriate locking mechanism.

Example with JPA:

~~~java
@Entity
class OrderSaga {

    @Id
    private UUID sagaId;

    @Version
    private long stateVersion;

    @Enumerated(EnumType.STRING)
    private SagaState state;
}
~~~

`@Version` detects competing updates. When an optimistic lock conflict occurs, the handler can retry reading and re-evaluating the event against the new state. Never blindly retry the same mutation if state has already changed; re-evaluate transition conditions.

When using multiple databases or multiple process manager instances, ensure state updates and event-emission decisions are coordinated durably. Spring Modulith's transactional event publication tracks event delivery to internal transactional listeners; configure a persistent publication repository and compatible transaction manager to match your requirements. Persisting saga state and publications must share an appropriate transaction boundary so you never end up with transitioned state and a lost next event.

## 9. Duplicates, Early Events, and Late Events

In an event-driven system, events may be redelivered, arrive out of order, or arrive after the saga has ended. The process manager must handle each case explicitly.

| Scenario | Suggested handling |
| --- | --- |
| Duplicate already-applied event | Detect via `eventId` or step key; exit idempotently. |
| Event arriving earlier than awaited step | Park as a controlled pending event or retry after prerequisite completes. |
| Late event after saga `COMPLETED` | Do not roll state backward; log or ignore per policy. |
| Forward event arriving while `COMPENSATING` | Do not resume forward step; verify whether the event created a commitment needing extra compensation. |
| Outcome event with mismatched business key | Route to investigation; do not apply to another saga. |
| Conflicting outcomes | Arbitrate using state version and business rules. |

For early events, storing the full payload for deferred processing is not always necessary. If the event can be replayed from a durable source, you can trigger a retry or use a pending inbox. If storing as pending, enforce an age limit, state tracking, and a wakeup mechanism once the prerequisite finishes.

Once a saga is in a terminal state, late events must not automatically move it back to `IN_PROGRESS`. If business rules allow starting a new workflow, create a new saga with a new `sagaId` and link it to the previous workflow via business key or `causationId`.

## 10. Saga Timeouts and Deadlines

A saga can stall when a receiving module does not respond or an outcome event never arrives. Each waiting step should have a deadline aligned with its business SLA. On expiration, the process manager can emit a timeout event or run a scheduled sweep for overdue sagas.

A timeout does not prove the external step failed. For example, a payment request may have been accepted by the provider while the response was lost. Before switching to compensation or resending a charge command, query the transaction status or use a stable idempotency key.

A timeout workflow can:

1. Find waiting sagas whose deadline has passed.
2. Re-read `stateVersion` to avoid acting on a saga that was just updated.
3. Check whether the step may have already completed in the module or external system.
4. Transition state to a retry branch, forward continuation, or `COMPENSATING` per policy.
5. Record the timeout reason and emit the next event/command inside a transaction.

Do not use one uniform timeout for every step. Reserving stock may require a much faster response than a refund from a payment gateway. Deadlines must reflect dependency characteristics and business tolerance.

## 11. Compensation and Saga State

When a forward step fails after earlier steps created commitments, the process manager moves the saga to `COMPENSATING`. This state indicates the workflow is executing compensating actions; it is not yet the final outcome.

For example, if inventory was reserved but payment failed, the saga may store:

| Step | State |
| --- | --- |
| Reserve inventory | `SUCCEEDED` |
| Charge payment | `FAILED` |
| Release inventory | `REQUESTED` |
| Overall saga | `COMPENSATING` |

When `InventoryReleased` arrives, the process manager marks the compensation step as succeeded. Only when all required compensating actions complete does the saga move to `COMPENSATED`. If releasing inventory fails and cannot be safely retried, transition to `REQUIRES_ATTENTION` and retain details for operator handling.

Do not erase forward step history when compensating. A refund or reservation release is a new business action that may need auditing. Retaining a trace of both forward and compensating steps aids investigation and reconciliation.

## 12. Recovery After Restarts and Retries

When the application restarts, the process manager needs to locate sagas not yet in a terminal state, pending steps, and steps past their deadline. From persisted state, it can keep waiting for events, safely re-dispatch commands, or route to investigation.

The Event Publication Registry helps find and recover incomplete publications to transactional listeners according to your Spring Modulith version's configuration and API. The registry does not store the saga's state machine itself, does not replace the saga table, and does not decide the next business step. The process manager still owns its own state management.

Retries should distinguish:

- Transient infrastructure errors: retry with backoff and bounded attempts.
- Time-varying business conditions: wait for conditions or new events.
- Data/contract errors: investigate or fix data before continuing.
- Uncertain outcomes: reconcile status before re-sending operations with side effects.

When retrying a command, keep a stable idempotency key for the same business action. If each retry generates a new command ID and the target system lacks deduplication, a charge or reservation could be created multiple times.

## 13. Testing State Machines and Process Managers

State testing must verify both valid transitions and invalid events. Unit tests can exercise the pure state machine; integration tests must verify transactions, event dispatch, and persistence.

Scenarios to cover:

| Scenario | What to verify |
| --- | --- |
| Starting a saga | Initial state and steps are persisted properly. |
| Ordered success events | Saga advances through expected states and emits next commands. |
| Duplicate events | State and side effects are not applied a second time. |
| Out-of-order events | Event is parked, retried, or handled per policy without corrupting state. |
| Non-matching saga event | Does not mistakenly update another workflow. |
| Concurrent timeout and success | Only one valid transition commits; conflicts are handled cleanly. |
| Restart | Incomplete sagas recover from persistence. |
| Successful compensation | Transitions to `COMPENSATED` only once all mandatory compensation steps finish. |
| Failed compensation | Transitions to `REQUIRES_ATTENTION` and preserves diagnostic data. |
| Event after terminal state | Does not move the saga back to an active running state. |

Test crash windows: state and command intent are recorded, but the process stops before listener completion is acknowledged. After recovery, commands are not lost and side effects are not duplicated. Also test two competing events on the same saga to verify optimistic locking or synchronization actually protects state transitions.

## 14. Observing and Operating Sagas

Dashboards should show saga counts by state, overdue sagas, time spent in each step, retry counts, and sagas needing intervention. Watching only event counts or incomplete publications is insufficient to tell where a business workflow is stuck.

Useful metrics:

- Counts of sagas in `STARTED`, `WAITING_*`, `COMPENSATING`, `COMPLETED`, `COMPENSATED`, and `REQUIRES_ATTENTION`.
- Age of the oldest waiting saga and age per step.
- Forward completion rate, compensation rate, and intervention rate.
- Duplicate event count, late event count, and state version conflicts.
- Incomplete publication count per process manager listener.
- Duration from start to completion or compensation.

Logs and traces should include `sagaId`, `businessKey`, `eventId`, `stepId`, before/after state, and `correlationId`. During investigations, operators can reconstruct the decision chain without logging sensitive full payloads.

An operations view should show transition history, related events, the most recent error, and the expected next step. If manual actions exist—such as retrying, marking reconciled, or resuming compensation—record the operator, reason, timestamp, and outcome. Never allow arbitrary state edits without checking business invariants.

## 15. Saga State Design Checklist

- Every saga has a stable `sagaId` and a business key linking the domain entity.
- Overall state separates active, completed, failed, compensating, and intervention-needed states.
- Each step has appropriate state, identifiers, deadlines, and error details.
- Every incoming event is validated against current state, `sagaId`, and business key.
- State transitions are conditional and persisted inside a transaction.
- Duplicates and late events do not repeat side effects or regress state.
- Early events have an explicit pending/retry policy.
- Concurrent updates are guarded by optimistic locking or an appropriate mechanism.
- Timeouts are not treated as proof that an external system did not perform the action.
- Compensation is tracked as distinct business steps; `COMPENSATED` applies only once all mandatory actions complete.
- Saga state is persisted durably; the Event Publication Registry only tracks listener publications.
- Integration tests cover transitions, duplicates, ordering, timeouts, restarts, concurrency, and compensation.
- Dashboards and audit logs can trace a saga from start to final outcome.

Saga state is the foundation that enables a process manager to coordinate a multi-module workflow across independent transactions. When the state machine is modeled explicitly, persisted durably, and transitioned conditionally, the application can resume after restarts, handle duplicate or late events, and manage timeouts and compensations while preserving each module's business boundaries.
