# Compensating Actions

In a business workflow spanning multiple modules, each step may commit in its own transaction. For example, the order module creates an order, the inventory module reserves items, the payment module collects funds, and the shipping module creates a shipment request. If a later step fails, the earlier step's transaction has already committed, so a single database rollback cannot revert the entire system to its initial state.

Sagas address this scenario with compensating actions. Each business step can have a corresponding compensating action to bring the system to an acceptable state according to business rules. A process manager tracks progress, decides when to start compensation, and emits subsequent requests. In Spring Modulith, application events enable modules to coordinate without calling one another's implementations directly.

## Objectives

After this lesson, you will be able to:

- Explain why compensation is a new business action rather than a transaction rollback.
- Identify compensating actions for each completed step in a saga.
- Design saga state and a process manager to track compensation progress.
- Emit events or commands to the module that owns a compensating action.
- Ensure compensation is idempotent, uses bounded retries, and handles late-arriving outcomes.
- Test successful, failed, duplicate, and manual-intervention compensation scenarios.
- Observe compensation progress through event IDs, saga IDs, states, and attempt counts.

## 1. How Compensation Differs from Rollback

A rollback undoes changes within the same transaction before that transaction commits. Compensation occurs after one or more steps have already committed, potentially across multiple independent modules or systems. Compensation does not erase history that already occurred; it creates a new action to adjust the business outcome.

For example, when an order already has reserved stock and confirmed payment, creating the shipment fails. The system may need to release the reserved stock and issue a refund. Those two actions are not database transaction rollbacks in the inventory or payment gateway. They are new transactions that can themselves fail and must be tracked separately.

| Aspect | Transaction rollback | Compensating action |
|---|---|---|
| Timing | Before transaction commit | After one or more steps have committed |
| Scope | The transaction and enlisted resources | One or more independent modules/systems |
| Mechanism | Database discards uncommitted changes | Executes a new business action |
| Atomicity | Within transaction boundaries | Not atomic across the entire saga |
| Outcome | Transaction is not committed | Can succeed, fail, or require intervention |
| History | Uncommitted changes are discarded | Both original action and compensation are recorded |

It is not always possible to restore the exact original state. An already-sent email cannot be unsent; delivered goods cannot simply vanish; exchange rates or prices may have changed. Therefore, the goal of compensation is to reach a valid business state—for instance, creating a refund, issuing a credit note, or opening a return workflow.

## 2. Identifying Compensating Actions from Business Semantics

Before writing the process manager, list the forward steps of the saga and the effects each step produces. For each effect, define the compensating action, preconditions, required data, and cases that cannot be compensated automatically.

Example order workflow:

| Forward step | Committed effect | Possible compensating action |
|---|---|---|
| Create order | Order in `PENDING` state | Cancel order or move to `CANCELLED` |
| Reserve inventory | Available quantity is held | Release reservation |
| Confirm payment | Funds captured or authorized | Issue refund or void authorization |
| Create shipment | Shipment order created | Cancel shipment if carrier allows |
| Send notification | Email or SMS dispatched | Send adjustment notice if needed; old message cannot be recalled |

Do not derive compensating actions simply by inverting method names. `reserveStock()` may be compensated with `releaseReservation()`, whereas `chargePayment()` may require `refundPayment()` rather than deleting a transaction. Compensating actions must obey the rules of the system that owns the effect.

For each step, answer:

- What effect did the step produce, and where was that effect committed?
- What conditions permit compensation?
- Can it be compensated in full or only partially?
- Can the compensating action be executed safely multiple times?
- Is there a deadline or external condition after which compensation is no longer available?
- If compensation fails, can it be retried, replaced with an alternative, or escalated to an operator?

## 3. Compensation Ordering

A common rule is to compensate completed steps in the reverse order of execution. If a saga reserved inventory, collected payment, and created a shipment, a later failure might cancel the shipment first, refund payment next, and finally release inventory. Reverse ordering helps unwind dependencies created while moving forward.

However, not every saga requires strict sequential reversal. If effects are independent, some compensating actions can run in parallel. If one compensating action depends on the outcome of another, the process manager must represent that relationship explicitly. Rules must come from domain and data dependencies, not a blanket assumption that every compensation runs in reverse order.

Simple example:

```mermaid
flowchart TD
    A[Create order] --> B[Reserve inventory]
    B --> C[Collect payment]
    C --> D[Create shipment]
    D -->|Succeeded| E[Saga completed]
    D -->|Failed| F[Start compensation]
    F --> G[Cancel shipment if created]
    G --> H[Refund payment]
    H --> I[Release inventory]
    I --> J[Close saga after compensation]
```

If a forward step never succeeded, do not compensate an effect that never occurred. The process manager must rely on recorded state rather than blindly sending compensation for every step in the diagram.

## 4. Persisting Saga State and Compensation Progress

The process manager must persist state durably so it can resume after an application restart. A saga record typically includes `sagaId`, aggregate or order identifier, overall state, current step, start timestamp, update timestamp, and error details. Each step should have its own state so the process manager knows which effects occurred and which compensating actions completed.

A reference state model:

| Saga state | Meaning |
|---|---|
| `RUNNING` | Executing forward steps |
| `COMPENSATING` | Running one or more compensating actions |
| `COMPLETED` | All required forward steps completed |
| `COMPENSATED` | Required effects were compensated successfully |
| `COMPENSATION_FAILED` | Compensation failed and may still be retried or handled further |
| `MANUAL_INTERVENTION_REQUIRED` | Cannot recover automatically under current policy |

Individual step states may include `PENDING`, `SUCCEEDED`, `COMPENSATION_PENDING`, `COMPENSATING`, `COMPENSATED`, and `COMPENSATION_FAILED`. Never store only a boolean `failed` flag: the process manager must distinguish a failed forward step, a step that produced an effect, a pending compensation, and a completed compensation.

Conceptual data structure example:

```text
SagaInstance
  sagaId
  businessId
  status
  currentStep
  version
  startedAt
  updatedAt
  failureReason

SagaStep
  sagaId
  stepName
  forwardStatus
  compensationStatus
  externalReference
  attemptCount
  lastError
```

Store `externalReference` such as reservation ID, payment ID, or shipment ID. When compensating, the module owning the effect typically needs this identifier to release or reverse the exact resource. Do not rely on reconstructing identifiers from current data, as that data may have changed.

## 5. Process Manager Coordinating Compensation with Application Events

In Spring Modulith, a process manager can be a bean in the workflow-owning module. It listens to outcome events from participating modules, updates saga state, and emits the next event or command. Participating modules retain ownership of the logic executing their actions.

Example event contracts:

```java
import java.util.UUID;

public record PaymentDeclined(
    UUID sagaId,
    UUID orderId,
    String reason
) {}

public record InventoryReleaseRequested(
    UUID sagaId,
    UUID orderId,
    UUID reservationId,
    String compensationId
) {}

public record InventoryReleased(
    UUID sagaId,
    UUID orderId,
    String compensationId
) {}
```

`InventoryReleaseRequested` is a request for a module to perform an action. In a small application, an application event with a clearly defined single consumer can be used. If you need immediate feedback or single-destination command routing, consider a public module API. Either way, the inventory module remains responsible for deciding how to release the reservation.

The process manager receives a failed payment outcome and starts compensation:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
class OrderSagaProcessManager {

    private final OrderSagaRepository sagas;
    private final ApplicationEventPublisher events;

    OrderSagaProcessManager(
            OrderSagaRepository sagas,
            ApplicationEventPublisher events) {
        this.sagas = sagas;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(PaymentDeclined event) {
        OrderSaga saga = sagas.findRequired(event.sagaId());

        if (!saga.beginCompensation(event.reason())) {
            return;
        }

        sagas.save(saga);
        events.publishEvent(new InventoryReleaseRequested(
            saga.id(),
            saga.orderId(),
            saga.reservationId(),
            saga.nextCompensationId("release-inventory")
        ));
    }
}
```

`beginCompensation` must be a conditional state transition: only a saga in an eligible state moves to `COMPENSATING`. If the same `PaymentDeclined` is redelivered, the handler must not emit an unintended new compensation request. You can protect this with version-based optimistic locking, a unique constraint on compensation ID, or an inbox table storing processed events.

`@ApplicationModuleListener` provides an asynchronous listener with its own transaction per Spring Modulith semantics. In this example, saga state and the next event publication are written within the same listener transaction. When the Event Publication Registry uses a store participating in that transaction, the publication can be tracked and recovered if delivery of the next event has not completed. Never emit an event and persist state in a separate, unguarded transaction; if the application crashes between the two operations, the process manager may forget that compensation needed to be sent or send duplicates without recognizing them.

## 6. Participating Module Executing the Compensating Action

The inventory module receives the request and releases the reservation itself:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
class InventoryCompensationHandler {

    private final InventoryReservations reservations;
    private final ApplicationEventPublisher events;

    InventoryCompensationHandler(
            InventoryReservations reservations,
            ApplicationEventPublisher events) {
        this.reservations = reservations;
        this.events = events;
    }

    @ApplicationModuleListener
    void release(InventoryReleaseRequested request) {
        reservations.releaseIfActive(
            request.reservationId(),
            request.compensationId()
        );

        events.publishEvent(new InventoryReleased(
            request.sagaId(),
            request.orderId(),
            request.compensationId()
        ));
    }
}
```

`releaseIfActive` is an illustrative domain API. It must handle cases where the reservation was already released earlier and guarantee that the same `compensationId` does not release stock twice. If the reservation does not exist or is already in a non-releasable state, the inventory module must return an explicit business outcome rather than assuming success.

The process manager receives the outcome:

```java
@ApplicationModuleListener
void on(InventoryReleased event) {
    OrderSaga saga = sagas.findRequired(event.sagaId());

    if (!saga.markCompensated("release-inventory", event.compensationId())) {
        return;
    }

    if (saga.allRequiredCompensationsCompleted()) {
        saga.markCompensated();
        events.publishEvent(new OrderCompensationCompleted(
            saga.id(), saga.orderId()
        ));
    }

    sagas.save(saga);
}
```

This illustrates a single compensation step. A real saga may require multiple steps, such as refunding payment and cancelling a shipment. The process manager marks `COMPENSATED` only once all mandatory actions have completed or when a business rule permits finishing with another outcome.

## 7. Compensation Must Be Idempotent

Events can be redelivered due to retries, timeouts, restarts, or publication recovery. Compensation handlers must therefore tolerate processing the same request multiple times. Releasing a reservation must not double-increment stock; issuing a refund must not create two refund transactions.

Generate a stable `compensationId` for each compensating action. The effect-owning module stores this ID along with the execution outcome. If it receives the same ID again, it returns the existing outcome rather than re-executing the effect.

Example execution tracking table:

```text
CompensationExecution
  compensationId  UNIQUE
  sagaId
  actionType
  resourceId
  status
  completedAt
  externalReference
```

Checking the ID and executing the domain change must be protected atomically inside the same transaction if the resource lives in the same database. If the action calls an external system, pass an idempotency key to the external API when supported and store the external reference for reconciliation. If the external service lacks idempotency support, include a status query step before resending any action with financial or irreversible impact.

Do not use a single event ID for all compensation steps. A saga may release stock, refund payment, and cancel a shipment; each action needs its own identity to track retries and outcomes independently. You can derive the ID from the saga ID, step name, and logical occurrence count, as long as the value stays stable across redeliveries of the same request.

## 8. Compensation Can Also Fail

Never assume a compensating action will always succeed. The payment gateway may be temporarily unreachable during a refund; a reservation may already have been consumed by another workflow; a carrier may reject shipment cancellation after handover.

The process manager needs a policy for each failure category:

| Compensation outcome | Handling approach |
|---|---|
| Succeeded | Mark step `COMPENSATED` and move to the next step |
| Transient error | Retry within bounds with backoff while keeping compensating state |
| Already executed previously | Treat as completed if the idempotency record confirms the same compensation ID |
| No longer eligible for compensation | Apply an alternative business action or escalate to manual handling |
| Data error or business violation | Record the cause; do not retry indefinitely |
| Retry budget exhausted | Transition to `MANUAL_INTERVENTION_REQUIRED` and emit an alert |

Do not mark a saga `COMPENSATED` while a compensation step is still pending or failed. The `COMPENSATION_FAILED` state should preserve the last error, attempt count, next retry timestamp, and data needed for operators to continue handling it.

If compensation cannot restore the desired state, an alternative business action may be needed: issuing store credit, creating a voucher, initiating a return request, or routing to claims handling. This is a business decision that must be defined up front; do not leave the process manager guessing how to resolve it.

## 9. Handling Late and Competing Events

In an asynchronous system, a forward outcome may arrive after the process manager has already begun compensating. For example, the payment module emits `PaymentAuthorized`, but the message is delayed; the process manager hits a timeout and begins releasing inventory. If the late event is ignored, the system could leave an authorized payment unrefunded.

Every event needs `sagaId`, an event ID, and a step identifier. The process manager must check current state before applying an outcome. If a forward outcome arrives after the saga entered `COMPENSATING`, record the effect that occurred and add the corresponding compensation if required by business rules.

Common safeguards:

- Use a version or sequence number on the saga to detect stale events and competing updates.
- Use optimistic locking or conditional updates so only one handler transitions saga state at a time.
- Persist processed event IDs to prevent duplicate handling.
- Do not rely on delivery ordering across multiple listeners or brokers unless strict ordering guarantees exist.
- Design states to accept late outcomes even when the saga has completed or already requires intervention.

A timeout does not prove the forward step failed. It only tells you the process manager did not receive an outcome within the configured window. Before compensating an effect that may have occurred, verify state with the owning module or external system when necessary. When resending a command, reuse the same idempotency key to avoid creating extra side effects.

## 10. Transactions, Publication Registry, and Reliability

Each participating module typically commits data in its own transaction. The process manager also persists saga state in its own transaction. When a handler updates state and publishes the next event, ensure state persistence and publication are recorded consistently.

The Spring Modulith Event Publication Registry tracks publication of application events to each listener. When configured with durable persistence, the registry assists in detecting and recovering incomplete publications after an application stop. It does not automatically persist full saga state, decide compensation order, or guarantee an external action executes exactly once. Those responsibilities belong to the process manager and effect-owning modules.

A common structure is persisting saga state and publication records in the same database transaction. When a handler updates saga state and publishes the next event, the registry records the publication within that transaction. This reduces the risk of state changing while the coordinating event is lost. When components span different databases or systems, an outbox/inbox or equivalent synchronization mechanism is required.

Do not treat `publishEvent` as proof that the consumer finished. The process manager must wait for outcome events like `InventoryReleased` or inspect persisted state before moving to the next compensation step. With asynchronous listeners, each publication has its own lifecycle.

## 11. Testing Compensating Actions

Saga testing must verify business ordering, persisted state, and behavior under event redelivery. Cover these scenarios:

| Scenario | What to verify |
|---|---|
| All forward steps succeed | Saga transitions to `COMPLETED`; no compensation is emitted |
| Forward step fails after prior effects | Only steps that produced effects are compensated |
| Multiple steps need compensation | Execution order obeys business dependencies |
| Same compensation request delivered twice | Effect executes only once per compensation ID |
| Compensation fails transiently | Bounded retries run and state still reflects compensating |
| Compensation fails permanently | Saga transitions to intervention-required state with error details |
| Late forward outcome arrives | Process manager records and compensates the late-arriving effect if needed |
| Process manager restarts | Saga state, attempt counts, and pending compensations recover |
| Two handlers update the same saga | Versioning/transactions prevent invalid concurrent transitions |
| External system times out after executing | Idempotency and reconciliation prevent duplicate refunds or cancellations |

In unit tests, verify state transitions and next-step decisions of the process manager. In integration tests, use the application context, repositories, and real listeners to confirm events are published and publications are tracked. For external actions, use test doubles capable of simulating timeouts both before and after the external system records the effect.

Also include restart-recovery tests. Seed a saga in the `COMPENSATING` state, persist a pending compensation, recreate the process manager, and verify the system resumes from persisted state rather than restarting the whole saga from the beginning.

## 12. Observing and Operating

The process manager has visibility into overall progress, while each module knows the details of the effects it owns. Logs and metrics must connect both perspectives.

Minimum metrics to track:

- Counts of sagas in `RUNNING`, `COMPENSATING`, `COMPENSATED`, and `MANUAL_INTERVENTION_REQUIRED`.
- Counts of pending, retrying, and budget-exhausted compensations.
- Elapsed time from compensation start to completion.
- Success rate by action type and owning module.
- Age of the oldest pending compensation.
- Counts of duplicate events, late events, and version conflicts.
- External system call counts, timeouts, and reconciliation outcomes.

Logs should include saga ID, business ID, event ID, compensation ID, step name, attempt, before/after states, and correlation ID. Avoid using saga ID or compensation ID as high-cardinality metric labels; keep those identifiers in logs and traces while using stable metric labels such as module, action type, status, and error category.

Configure alerts when a saga stays in compensating state too long, when compensation exceeds its retry budget, or when intervention-required sagas spike abnormally. Dashboards should let operators drill down from a saga to its steps, publications, and external references to see which effects occurred and which steps remain.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating compensation as a rollback | Attempts to erase history or assumes the system returns to exact prior state | Model a new business action and its outcomes |
| Compensating every step regardless of success | Sends release or refund requests with no matching effect | Compensate only steps that produced effects |
| Not persisting saga state durably | Restarts lose compensation progress | Persist saga state and individual compensation steps |
| Non-idempotent compensation | Retries issue multiple refunds or releases | Use compensation IDs and unique constraints |
| Marking saga complete too early | Some effects remain uncompensated | Finish only once all mandatory compensations complete |
| Unbounded retries | Sagas get stuck and consume resources | Bound retries, apply backoff, and escalate to manual handling |
| Ignoring late-arriving events | Forward effects persist after the saga already compensated | Check state and handle late outcomes |
| Process manager calling other module implementations directly | Creates coupling and violates domain ownership | Send events/commands via published contracts or module APIs |
| Monitoring only listener errors | Cannot tell which sagas are compensating or which effects remain | Track saga state and compensation steps |

## 14. Decision Flow

```mermaid
flowchart TD
    A[Saga receives forward step outcome] --> B{Step succeeded?}
    B -->|Yes| C[Record effect and continue saga]
    C --> D{All steps completed?}
    D -->|Yes| E[COMPLETED]
    D -->|No| F[Emit next step request]
    B -->|No| G[Record failure reason]
    G --> H[Transition to COMPENSATING]
    H --> I[Select step with effect needing compensation]
    I --> J[Emit compensation request]
    J --> K{Compensation succeeded?}
    K -->|Yes| L[Record COMPENSATED]
    K -->|No| M{Retry budget remaining?}
    M -->|Yes| N[Retry with backoff]
    N --> J
    M -->|No| O[MANUAL_INTERVENTION_REQUIRED]
    L --> P{More compensation steps?}
    P -->|Yes| I
    P -->|No| Q[Close saga after compensation]
```

Compensating actions belong in the business design from the very start of a saga. Identify each step's effects, persist the necessary state and identifiers, let the effect-owning module perform idempotent compensation, and have the process manager track outcomes until completion or manual intervention. With Spring Modulith, application events and the Event Publication Registry support inter-module communication and publication recovery; saga state, compensation rules, and reconciliation must still be designed explicitly in the application.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Microservices.io — Saga pattern](https://microservices.io/patterns/data/saga.html)
