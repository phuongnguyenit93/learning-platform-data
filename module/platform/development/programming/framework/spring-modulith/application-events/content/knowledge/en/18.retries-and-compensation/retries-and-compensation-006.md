# Business compensation

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules coordinate through business events, reducing direct dependencies and protecting business boundaries. A publisher announces what happened; a listener reacts to the event within its own module's scope. When a workflow spans multiple modules and multiple transactions, there are situations where one step has completed but the next step fails. In those cases, the original database transaction cannot roll back all changes already committed in other modules.

**Business compensation** is the way to bring a distributed workflow to an acceptable business state through new actions with their own business meaning. For example, if an order has reserved inventory but payment fails, the system can request releasing the reserved inventory and transition the order to a needs-attention state. Releasing inventory is a new business operation that can itself fail and must be tracked like any other step.

## 1. What problem does compensation solve?

A local transaction can guarantee that multiple changes in the same database commit or roll back together. However, a workflow across Order, Inventory, and Payment typically consists of multiple independent transactions:

1. Order creates the order and publishes an event requesting stock reservation.
2. Inventory reserves stock and publishes a confirmation event.
3. Payment collects the funds.
4. Order transitions the order to a paid state.

Suppose step 2 succeeds but step 3 fails. The order-creation transaction and the stock-reservation transaction may already have committed. No database rollback command can automatically undo those two transactions as if they had never happened. The system must emit business actions to release inventory and update order status.

This scenario is commonly handled with the **Saga** pattern. Each step of a saga executes in the local transaction of the module owning that data. If the workflow cannot proceed, compensating steps run to bring the system to an appropriate final state.

| Concept | Meaning |
| --- | --- |
| Local transaction | Unit of commit or rollback within a single module or single resource transaction. |
| Saga | Sequence of business steps coordinated across multiple local transactions. |
| Compensating action | A new business operation intended to address the consequences of an already completed step. |
| Compensating event | Message indicating that a compensating action needs to run or has completed. |
| Saga state | Overall state of the workflow, including forward progress and compensation progress. |

Compensation is not restoring data to an exact prior snapshot. For instance, a refund does not erase the charge event; it creates an additional auditable financial transaction. An inventory release does not erase reservation history; it records that stock has been returned to availability.

## 2. Choosing compensating actions by business meaning

Compensating actions must be decided by the module that owns the business capability. The Order module should not directly update Inventory's reservation table or Payment's transaction table. Order only publishes an appropriate request or event; Inventory and Payment validate conditions and perform operations on the data they manage.

Examples of forward and compensating action pairs:

| Forward step | Possible compensating action | Key consideration |
| --- | --- | --- |
| Reserve stock | Release reservation | Release only the reservation belonging to the right order and specific reservation attempt. |
| Capture payment | Issue refund | Refunds may need their own workflow and do not necessarily settle instantaneously. |
| Schedule delivery | Cancel delivery schedule | If delivery is already underway, a return workflow may be required instead of cancellation. |
| Grant access | Revoke access | Consider side effects that already occurred while access was active. |
| Issue voucher | Cancel or adjust voucher | May need an adjusting document to preserve the audit trail. |

Not every action can be fully reversed. An email already sent cannot be recalled from the recipient's inbox; a displayed notification cannot make the user forget its contents. In those cases, compensation might mean sending a correction notice, logging the discrepancy, or triggering another support process.

Before implementing, answer three questions: what business commitment did the forward action create; which module has authority to modify that commitment; and what compensating action brings the workflow to a valid state? The answers should be reflected in the state model and event APIs, not buried inside an exception handler block.

## 3. Coordinating compensation with application events

With event-driven coordination (choreography), each module reacts to an event and publishes the next event. Order does not call Inventory or Payment directly; participating modules communicate through event contracts.

An illustrative flow:

~~~mermaid
sequenceDiagram
    participant O as Order
    participant I as Inventory
    participant P as Payment

    O->>I: ReserveInventoryRequested
    I->>I: Reserve stock in local transaction
    I-->>O: InventoryReserved
    O->>P: ChargePaymentRequested
    P->>P: Perform payment capture
    P-->>O: PaymentFailed
    O->>O: Mark workflow as compensating
    O-->>I: ReleaseInventoryRequested
    I->>I: Release reservation
    I-->>O: InventoryReleased
    O->>O: Mark order as compensated
~~~

The PaymentFailed event does not directly modify Inventory data. Order decides the workflow needs compensation and emits ReleaseInventoryRequested. Inventory validates the request, releases its own reservation, and emits InventoryReleased. Upon receiving confirmation, Order updates the overall state.

In a workflow with multiple completed steps, compensating actions generally run in reverse order of forward step dependencies. If step C depends on B's result, and B depends on A, compensation usually starts at C, then B and A. Still, exact ordering must follow business rules: can any compensating actions run in parallel, must one wait for another's result, and what happens if a compensating step fails?

With choreography, each listener must clearly understand which events can arrive early, late, or repeatedly. When a workflow has many branches, conditions, and compensating steps, an orchestration module can manage saga state and emit commands/events to participating modules. Whether choosing choreography or orchestration, data ownership still belongs to the module executing the business action.

## 4. Designing event contracts for compensation

Events should carry enough identifiers to link the forward step, compensating step, and entire saga. Example:

~~~java
public record ReleaseInventoryRequested(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    UUID reservationId,
    String reason
) {}

public record InventoryReleased(
    UUID eventId,
    UUID sagaId,
    UUID orderId,
    UUID reservationId
) {}
~~~

Where:

- **eventId** identifies a specific message and supports deduplication.
- **sagaId** correlates steps belonging to the same distributed workflow.
- **orderId** is the business key to look up the order.
- **reservationId** pinpoints the exact reservation to release, avoiding releasing a different reservation by mistake.
- **reason** records the compensation reason at a level sufficient for processing and auditing.

If an order can reserve stock multiple times, `orderId` alone is not enough to identify the target of compensation. The contract needs `reservationId` or an equivalent identifier. If a compensating action needs to reference a payment transaction, use `paymentTransactionId` rather than passing only the amount.

Event names should clearly describe what occurred or the business request. Distinguish result-notification events like `InventoryReleased` from action-request commands like `ReleaseInventoryRequested`. This distinction helps readers tell whether a listener is reacting to a fact that occurred or receiving a task to perform.

## 5. Implementing a compensation handler in Spring Modulith

The Inventory module owns reservations and provides a listener to handle release requests. The listener modifies only Inventory's data, then publishes the result. The example below omits imports and repository details:

~~~java
@Component
@RequiredArgsConstructor
class ReleaseInventoryHandler {

    private final InventoryService inventory;
    private final ApplicationEventPublisher events;

    @ApplicationModuleListener
    void on(ReleaseInventoryRequested request) {
        inventory.releaseReservation(
            request.reservationId(),
            request.orderId(),
            request.sagaId()
        );

        events.publishEvent(new InventoryReleased(
            UUID.randomUUID(),
            request.sagaId(),
            request.orderId(),
            request.reservationId()
        ));
    }
}
~~~

The service validates and modifies the reservation within a local transaction. One implementation approach is checking whether the reservation is already released, verifying it belongs to the right `orderId`, and updating state via a valid transition. If the reservation has already been released for this exact request, a repeat call can succeed without producing additional effects.

~~~java
@Service
@RequiredArgsConstructor
class InventoryService {

    private final ReservationRepository reservations;

    @Transactional
    public void releaseReservation(
            UUID reservationId,
            UUID orderId,
            UUID sagaId) {

        Reservation reservation = reservations.findById(reservationId)
            .orElseThrow(() -> new ReservationNotFoundException(reservationId));

        if (!reservation.belongsTo(orderId)) {
            throw new ReservationOwnershipMismatchException(reservationId);
        }

        if (reservation.isReleasedFor(sagaId)) {
            return;
        }

        if (!reservation.canBeReleased()) {
            throw new ReservationCannotBeReleasedException(reservationId);
        }

        reservation.releaseFor(sagaId);
    }
}
~~~

In the example, if the reservation does not exist, belongs to another order, or cannot be released due to business state, the service throws a dedicated exception. The system must classify these errors: transient infrastructure errors can be retried; data errors or business conflicts may require intervention or a different handling branch. Do not turn every exception into an infinite retry.

**@ApplicationModuleListener** is a convenient way to handle cross-module events asynchronously in a separate transaction using Spring Modulith's mechanism. If using **@TransactionalEventListener** directly, choose an appropriate transaction phase, such as AFTER_COMMIT, and clearly define the transaction for the compensating logic. Test against the real configuration to verify commit boundaries and how publications are completed.

## 6. Saga and compensating step states

Do not store only a boolean flag like `failed`. A workflow needs to distinguish forward-step failure, compensation requested, compensation completed, and compensation failed requiring handling. For example, an order's overall status might include:

| Status | Meaning |
| --- | --- |
| IN_PROGRESS | Forward steps are currently executing. |
| COMPENSATING | Workflow has decided to compensate; one or more compensating actions are pending. |
| COMPENSATED | Mandatory compensating actions have completed per business rules. |
| COMPENSATION_FAILED | A compensating action cannot proceed automatically and needs investigation or intervention. |
| COMPLETED | Forward workflow completed successfully. |

Individual step states must also be tracked. For example, a saga may have released stock while still waiting for a refund. In that case, overall status cannot yet be COMPENSATED if business rules require both compensating actions to finish.

State transitions require explicit guards. For example, transition from COMPENSATING to COMPENSATED only when all required compensating actions are confirmed. A late-arriving event must not revert a completed saga back to an earlier state. Store a state version or guard transitions inside a transaction to handle races between listeners.

## 7. Retrying compensating actions and handling errors

Compensation is itself a business step that can fail. Inventory may be unable to reach its database; Payment may temporarily refuse connections during a refund; the shipping service may not yet have received the cancellation request. Therefore, never assume that publishing a compensating event means the workflow has been recovered.

Distinguish at least three outcome groups:

1. **Success:** the compensating action committed and the listener can confirm completion.
2. **Transient error:** dependency connection loss, timeout, or infrastructure failure; can be retried after a wait.
3. **Business or data error:** reservation is already in an unreleasable state, transaction does not exist, or request mismatches; requires a business handling branch or intervention.

A retry policy should have an attempt limit, progressive wait intervals, jitter where appropriate, and alerts when thresholds are exceeded. When retries are no longer appropriate, transition the compensating step to a needs-investigation state and preserve enough error information for operators to handle it. Do not delete failed compensation requests, as they serve as a record of unfulfilled business obligations.

The Spring Modulith Event Publication Registry helps track publications to transactional listeners and identify publications not yet marked completed. When a listener fails due to an exception, the publication remains incomplete for recovery or resubmission according to the configuration and API of the version in use. The registry supports event redelivery; it does not decide on its own how a business error should be compensated, does not replace saga state, and does not provide a complete business retry policy.

An important point: if a listener succeeds technically but discovers that the compensation request is invalid, the listener should not silently exit as if compensation succeeded. Record the business outcome explicitly, emit a compensation-failure event, or update the compensating step's state so the saga transitions to the appropriate handling branch. Publication completion only confirms that the listener processed the message; it does not by itself prove the saga's overall business goal was achieved.

## 8. Idempotency and handling duplicate events

Publications can be redelivered after timeouts, listener errors, or restarts. A compensating action must therefore be idempotent: receiving the same request multiple times produces the same business result as processing it once.

Common practices include:

- Use `eventId` or a stable business key to identify the compensation request.
- Save a processed marker within the same transaction as the business update.
- Place a unique constraint on an identifier pair such as `sagaId` and `compensationStepId`.
- Check current state before mutating, such as whether the reservation has already been released for this saga.
- With external providers, pass an idempotency key if the API supports it and store the returned transaction ID.

For example, if `ReleaseInventoryRequested` is delivered twice, Inventory must not add available quantity back twice. A unique key on `reservationId` and compensation action type, or a conditional state transition, prevents duplicate effects.

Do not rely solely on process memory to record processed events. After a restart, memory is lost and the event may be redelivered. Deduplication markers must be durably persisted within the same transaction boundary as the data changes they protect.

## 9. Ensuring consistency when emitting compensating events

A common mistake is updating saga state to COMPENSATING and then publishing the compensating event in two non-atomic operations. If the database commits but the application crashes before publishing, the saga gets stuck without the receiving module knowing what to do. If publishing happens before commit, the listener may receive a request based on uncommitted state.

Use an event publishing mechanism with proper transaction boundaries. With Spring Modulith, the Event Publication Registry tracks publications of transactional listeners and supports persisting delivery state via the configured persistent publication repository. Configure a compatible store and transaction manager so recording publications coordinates properly with the originating transaction.

If the application uses a separate outbox, clearly define whether the outbox is responsible for emitting external messages or the registry is responsible for tracking internal listeners. Avoid creating two overlapping write and retry mechanisms without ownership rules, as they can cause the same compensating action to fire multiple times or make recovery locations unclear.

Compensating events should be emitted from the transaction updating saga state or from a durably persisted orchestration step. Once the publication is recorded, the listener can process asynchronously; upon completion, the result event advances the saga to the next state.

## 10. Testing compensation workflows

Unit tests for compensating services verify rules like reservation ownership, release eligibility, and duplicate request handling. Integration tests must verify that transactions, event dispatch, and the publication registry coordinate properly under the application configuration.

Scenarios to cover:

| Scenario | What to verify |
| --- | --- |
| Forward step succeeds | Saga advances to the next step and the result event is published. |
| Forward step fails after earlier step committed | Saga transitions to COMPENSATING and emits the right compensation request. |
| Compensation succeeds | Owning module's data is updated; confirmation event is published. |
| Compensation receives duplicate event | No second business effect is produced. |
| Compensation hits transient error | Publication or compensating step remains recoverable per policy. |
| Compensation hits business error | Saga records needs-investigation state rather than falsely reporting COMPENSATED. |
| Out-of-order events arrive | State transitions do not violate business rules. |
| Process restarts | Incomplete sagas and compensating steps can still be found. |
| Multiple compensating actions | Saga completes only when all required actions reach appropriate outcomes. |

An important test simulates a handler executing its business change, followed by a failure before the publication is marked completed. When the event is redelivered, the test must prove the listener is idempotent and does not repeat side effects.

## 11. Observing and investigating compensation

In production operations, monitor both publications and business state. A completed publication might only mean the listener processed the request and recorded that automatic compensation is impossible. Conversely, an incomplete publication may be an event-delivery failure even though the compensating action never started.

Useful metrics include:

- Number of sagas in COMPENSATING and COMPENSATION_FAILED states.
- Number of compensating steps pending, retrying, and completed.
- Age of the oldest unconfirmed compensation request.
- Compensation success rate by module and business type.
- Incomplete publication counts by target listener and lifetime duration.
- Duplicate deliveries detected and cases requiring manual intervention.

Logs and traces should carry `sagaId`, `eventId`, `orderId` or business key, `compensationStepId`, and `correlationId`. These identifiers link forward events, failures, compensation requests, and compensation outcomes. Avoid logging full payloads or sensitive payment data.

When investigating a stuck saga, identify the last committed forward step, resulting business commitments, required compensating actions, corresponding publications, and each listener's outcome. Only resubmit after confirming retries are safe and listeners have duplicate protection. If manual action is needed, record the operator, reason, timestamp, and outcome to preserve an audit trail.

## 12. Design checklist

- Every forward step and compensating action has a clear module owner.
- Compensating actions are modeled as new business operations with their own conditions and states.
- Sagas persist overall state and individual compensating step states.
- Event contracts carry `sagaId` along with identifiers of resources to compensate.
- Receiving modules update only the data they own.
- Compensating actions are idempotent and have durable deduplication markers.
- Retries distinguish transient errors from business errors, with limits and alerts.
- Event publications use a persistent store and transaction manager matching durability requirements.
- Sagas are never marked COMPENSATED while mandatory compensating actions remain incomplete.
- Integration tests cover commit, rollback, duplicates, failures, restarts, and multiple compensating steps.
- Dashboards and logs can trace a saga from forward steps to compensation outcomes.

Business compensation enables modules to coordinate recovery of distributed workflows while preserving independent data ownership. When compensating actions are designed as stateful business steps with clear event contracts, controlled retries, idempotency, and comprehensive observability, the system can handle both transient errors and cases requiring intervention without assuming multiple independent transactions can roll back as a single transaction.
