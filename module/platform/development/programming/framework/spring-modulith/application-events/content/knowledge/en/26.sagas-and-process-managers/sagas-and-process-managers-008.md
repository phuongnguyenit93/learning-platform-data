# Failed Sagas

## Objectives

A business workflow can span multiple modules and multiple independent transactions. For example, placing an order requires reserving inventory, capturing payment, creating a shipment request, and then confirming the order. Each step may commit successfully, yet a subsequent step may fail. Because these steps do not share a single database transaction, the system cannot simply issue one rollback to restore every module to its starting state.

A **failed saga** occurs when a step in the saga workflow cannot complete as planned, or when a compensating action also encounters an error. The system must decide whether to keep retrying the current step, switch to an alternative business branch, compensate already-completed steps, or move the workflow into a state requiring intervention.

After this lesson, you will be able to:

- Identify failure modes in sagas and process managers.
- Choose forward recovery or compensation according to business state.
- Persist saga state durably and coordinate steps through application events.
- Design retries, timeouts, idempotency, and handling for ambiguous outcomes.
- Handle failed compensations, manual intervention, and recovery after restarts.
- Test, observe, and operate sagas in a Spring Modulith application.

## 1. Why a Saga Can Fail

Suppose an order workflow has these steps:

1. The Order module creates the order in the `PENDING` state.
2. The Inventory module reserves stock.
3. The Payment module collects payment.
4. The Shipping module creates a shipment order.
5. The Order module transitions the order to `CONFIRMED`.

Each module applies its changes inside a local transaction. If inventory reservation and payment succeed, yet the shipping service refuses to create the shipment, the workflow has already produced side effects in multiple places. The system must decide whether to retry creating the shipment, switch shipping methods, or refund payment and release stock.

Common causes of failure:

- **Transient errors:** timeouts, connection drops, deadlocks, or temporary dependency outages.
- **Data/contract errors:** malformed message schemas, missing identifiers, unsupported event versions.
- **Business rejections:** out of stock, insufficient payment limit, or unserviceable shipping address.
- **Ambiguous outcomes:** the request reached the external system, but the response was lost; it is unknown whether the side effect occurred.
- **Compensation failures:** refunding payment or releasing stock also fails.
- **Orchestration failures:** the process manager crashes between persisting state and emitting the next command/event.

Not every exception shares the same handling strategy. Retrying a timeout may make sense; endlessly retrying an out-of-stock rejection will not conjure inventory. Conversely, treating a timeout as a definite failure may trigger a refund when the payment was never collected—or trigger a double charge if retried carelessly.

## 2. Saga Model and Failure States

A saga is a sequence of local transactions, each completing independently and potentially incurring a corresponding compensating action. A saga does not provide a distributed ACID transaction spanning all modules. It coordinates long-running progress and accepts intermediate states.

A saga should persist at least:

- `saga_id`: stable identifier for the entire workflow.
- `saga_type` and `saga_version`: workflow type and orchestration logic version.
- `business_key`: business key such as the order ID.
- `current_step`: step currently awaiting or being processed.
- `status`: overall saga status.
- `completed_steps`: steps confirmed completed.
- `correlation_id`, `causation_id`: links messages and events within the same workflow.
- `deadline`, `attempts`, `last_error`: control and diagnostic data.

Abbreviated state machine example:

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> RESERVING_INVENTORY
    RESERVING_INVENTORY --> AUTHORIZING_PAYMENT: InventoryReserved
    RESERVING_INVENTORY --> RETRY_WAIT: Transient failure
    RETRY_WAIT --> RESERVING_INVENTORY: Retry due
    RESERVING_INVENTORY --> REJECTED: Out of stock
    AUTHORIZING_PAYMENT --> CREATING_SHIPMENT: PaymentAuthorized
    AUTHORIZING_PAYMENT --> COMPENSATING_INVENTORY: Payment rejected
    CREATING_SHIPMENT --> COMPLETED: ShipmentCreated
    CREATING_SHIPMENT --> COMPENSATING_PAYMENT: Permanent failure
    COMPENSATING_PAYMENT --> COMPENSATING_INVENTORY: Refund completed
    COMPENSATING_INVENTORY --> COMPENSATED: Inventory released
    COMPENSATING_PAYMENT --> COMPENSATION_FAILED: Refund failed
    COMPENSATING_INVENTORY --> COMPENSATION_FAILED: Release failed
    COMPENSATION_FAILED --> MANUAL_REVIEW: Escalated
```

These are illustrative domain states, not a mandatory Spring Modulith enum. A system may use different states or split step state and overall saga state into separate fields. States must make clear whether the workflow is progressing, awaiting retry, compensating, or requiring human decision-making.

### Step State vs. Saga State

Do not store only a single `failed` flag. A step can fail transiently and succeed on retry while the saga continues. A step can be rejected by business rules and trigger compensation. A compensation can fail while the saga is already on the recovery path.

Distinguish these states:

| State | Meaning |
| --- | --- |
| `RUNNING` | The saga is progressing through steps. |
| `WAITING_RETRY` | Current step hit a retryable error and is waiting until due. |
| `COMPENSATING` | The saga is executing compensating actions. |
| `COMPENSATED` | Required compensating actions have completed. |
| `REJECTED` | The workflow ended due to a business outcome rejecting the request. |
| `COMPLETED` | All required steps have completed. |
| `COMPENSATION_FAILED` | At least one compensating action did not complete per policy. |
| `MANUAL_REVIEW` | An authorized operator must investigate or decide the next step. |

`REJECTED` and `COMPENSATED` are not necessarily identical. An order can be rejected before any side effect requiring compensation occurs; another order may have to be cancelled after stock was reserved and payment was captured.

## 3. Choosing Forward Recovery or Compensation

When a step fails, the process manager must decide whether to move forward or unwind via compensating actions.

### Forward Recovery

Forward recovery continues driving the saga toward completion by retrying or choosing an alternative branch. It fits when:

- The error is potentially self-healing.
- An alternative provider, shipping method, or resource can be selected.
- Business rules allow waiting for the dependency to recover.
- Already-performed side effects remain valid and do not need reversal.

For example, the shipping service goes down temporarily. The saga keeps the authorized payment intact and retries after a wait interval. If the deadline expires, the saga may switch to an alternative carrier according to policy.

### Compensation

Compensation is a new business action aimed at bringing the system to an acceptable state after part of the workflow has already completed. Examples:

- Releasing reserved stock.
- Refunding payment or voiding a payment authorization.
- Cancelling a created shipment order.
- Sending a correction notice if an earlier notification cannot be recalled.

Compensation is not a technical rollback. An already-sent email cannot be deleted from a recipient's inbox; a captured payment may require a new refund transaction; an external service might not support a reverse operation. Therefore, compensation must be defined by business semantics and have its own state, ID, and retries.

### Selection Rules

| Scenario | Typically appropriate handling |
| --- | --- |
| Short dependency timeout before deadline | Retry the current step. |
| First provider unavailable, alternative exists | Forward recovery to an alternative provider. |
| Out of stock before payment capture | End on the rejection branch; no refund needed if no charge occurred. |
| Payment captured, shipment impossible | Cancel workflow and run refund/release compensations in business order. |
| Unclear whether external request produced side effects | Query using idempotency key or transaction status before retrying/compensating. |
| Compensation hits transient failure | Retry compensation while keeping saga in `COMPENSATING`. |
| Compensation cannot complete automatically | Move to `MANUAL_REVIEW`, preserve audit trail, and alert. |

Never start compensation solely because of a client timeout. Determine the prior step's outcome by querying status or retrying with the same idempotency key. Otherwise, a succeeded transaction could be mistakenly undone, or a side effect could be executed twice.

## 4. Orchestration and Choreography When Handling Failures

Two common ways to structure sagas are orchestration and choreography.

**Orchestration:** a process manager holds saga state, decides the next step, and sends commands to the corresponding modules. Upon receiving outcomes, it updates state and continues or compensates. This clarifies execution flow and suits workflows with many error branches.

**Choreography:** each module emits an event after completing its work; other modules react to that event and emit subsequent events. There is no central coordinator, so flow emerges from subscribers. This fits short workflows with few branches; when a workflow has many compensation steps and deadlines, observing overall state becomes harder.

| Aspect | Orchestration | Choreography |
| --- | --- | --- |
| Next-step decision | Process manager | Subscribers reacting to events |
| Saga state | Stored centrally per saga | Distributed across module states; may need an aggregated read model |
| Compensation branches | Easy to express in a state machine | Can grow into complex event chains |
| Dependencies | Modules receive commands from orchestrator | Modules depend on each other's event contracts |
| Observability | Progress viewable by saga ID | Requires linking traces/correlation across modules |

In Spring Modulith, the process manager can be a dedicated component/module receiving application events and emitting commands via APIs or event contracts. Spring Modulith provides communication mechanisms and publication tracking; the saga's state machine, persistence, and compensation policy remain application design responsibilities.

## 5. Persisting Process Manager State Durably

The process manager must not hold state solely in in-memory variables. If the application restarts after reserving inventory but before sending the payment command, it must know which saga is on which step to resume.

Conceptual schema example:

```sql
CREATE TABLE saga_instance (
    saga_id          UUID PRIMARY KEY,
    saga_type        VARCHAR(120) NOT NULL,
    saga_version     INTEGER NOT NULL,
    business_key     VARCHAR(160) NOT NULL,
    status           VARCHAR(32) NOT NULL,
    current_step     VARCHAR(80),
    deadline_at      TIMESTAMP WITH TIME ZONE,
    correlation_id   VARCHAR(160),
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    version           BIGINT NOT NULL
);

CREATE TABLE saga_step (
    saga_id          UUID NOT NULL,
    step_name        VARCHAR(80) NOT NULL,
    status           VARCHAR(32) NOT NULL,
    attempt_count    INTEGER NOT NULL DEFAULT 0,
    command_id       UUID,
    completed_at     TIMESTAMP WITH TIME ZONE,
    last_error_code  VARCHAR(120),
    last_error       TEXT,
    PRIMARY KEY (saga_id, step_name)
);
```

This schema is illustrative only. You can add tables for transition history, compensation steps, scheduled retries, and an inbox. The `version` column supports optimistic locking so two concurrent messages do not overwrite each other's saga state.

Each time an outcome arrives, the process manager should:

1. Locate the saga by `saga_id` or a clearly mapped business key.
2. Verify the event matches the current step and expected version.
3. Deduplicate the event/command ID.
4. Update step and saga state inside a transaction.
5. Write the next command/event to an outbox in the same transaction when durable dispatch is needed.
6. Commit, then let the dispatcher send the message.

Never update saga state in one transaction and directly dispatch a command over the network without a durability mechanism. If the process stops between the two operations, the saga may stall or send duplicate commands. An outbox persists the outbound command in the same transaction as the process manager's state change.

## 6. Integrating Sagas with Spring Modulith Application Events

Modules can emit events describing the outcome of each step:

```java
public record InventoryReserved(
        UUID eventId,
        UUID sagaId,
        UUID orderId,
        String reservationId,
        Instant occurredAt) {}

public record PaymentRejected(
        UUID eventId,
        UUID sagaId,
        UUID orderId,
        String reasonCode,
        Instant occurredAt) {}
```

Events should carry `sagaId`, `eventId`, `correlationId`, and information needed for the process manager to correlate outcomes with the right workflow. Do not make event-emitting modules aware of the process manager's full internal state.

Example orchestration-style process manager:

```java
@Component
class OrderSagaProcessManager {

    private final SagaRepository sagas;
    private final SagaCommandOutbox commands;

    OrderSagaProcessManager(
            SagaRepository sagas,
            SagaCommandOutbox commands) {
        this.sagas = sagas;
        this.commands = commands;
    }

    @ApplicationModuleListener
    @Transactional
    void on(InventoryReserved event) {
        SagaInstance saga = sagas.findForUpdate(event.sagaId())
                .orElseThrow(() -> new UnknownSagaException(event.sagaId()));

        if (saga.hasProcessed(event.eventId())) {
            return;
        }

        if (!saga.isWaitingFor("RESERVE_INVENTORY")) {
            saga.recordOutOfSequence(event.eventId());
            return;
        }

        saga.markStepCompleted("RESERVE_INVENTORY", event.reservationId());
        saga.moveTo("AUTHORIZE_PAYMENT");
        sagas.save(saga);

        commands.appendAuthorizePayment(saga);
    }
}
```

This example uses application-defined abstractions. In real implementations, `hasProcessed` must be backed by a unique constraint/inbox, `findForUpdate` or optimistic locking must handle concurrency, and `commands.appendAuthorizePayment` must write to the outbox within the same transaction. Do not assume these methods are built-in Spring Modulith APIs.

### Role of the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications to managed listeners and listener completion status. `@ApplicationModuleListener` supports asynchronous post-commit processing per Spring Modulith semantics. Incomplete publications can be detected and resubmitted according to application-configured mechanisms.

The registry improves reliability of delivering application events to the process manager or internal listeners. However, it does not replace the `saga_instance` table, transition history, deadlines, or compensation state. A publication marked completed only indicates that the listener completed handling that publication; it does not mean the entire saga succeeded.

If the process manager persists saga state successfully yet fails to emit the next command, an outbox or equivalent mechanism is needed so the next step is not lost. If a listener receives the same event again after a crash window, the process manager must be idempotent. Keep three types of state distinct:

- Publication status: whether the listener has processed the application event.
- Saga status: which step the business workflow is currently at.
- Step/compensation status: whether each action has completed, is retrying, or has failed.

## 7. Retries, Timeouts, and Ambiguous Outcomes

Retries fit potentially recoverable errors. A common policy uses exponential backoff with jitter:

\[
  delay_n = \min(delay_{max}, delay_{base} \times 2^{n-1}) + jitter
\]

Each step needs an attempt limit or deadline. For unclassified errors, you can retry within a safe budget and then escalate to `MANUAL_REVIEW` or quarantine for investigation. Never retry indefinitely, because a broken dependency can tie up resources and grow the backlog endlessly.

### A Timeout Does Not Mean Failure

When the process manager sends `CapturePayment` and waits past the deadline, at least three possibilities exist:

1. The request never reached the payment service.
2. The payment service received it but has not executed the transaction yet.
3. The payment service captured the payment successfully, but the response was lost.

If you send a new command with a new ID, funds may be captured a second time. Use a stable `commandId`/idempotency key for the same action and provide a status-lookup API. When retrying, reuse the same key or query the outcome before deciding how to proceed.

### Deadlines and Timers

Sagas typically have business deadlines, such as holding inventory for 15 minutes or awaiting payment confirmation for 10 minutes. Timers should be persisted alongside saga state or use a scheduler recoverable after restarts. Do not rely solely on an in-memory `ScheduledExecutorService` if losing a timer could leave workflows hanging forever.

When a timer expires, the process manager must verify the saga is still awaiting the right step and has not completed. Stale timers can arrive late after the saga has already transitioned; handlers must be idempotent and check version/state before triggering compensation.

### Circuit Breakers and Load Shedding

When a dependency fails continuously, a circuit breaker can temporarily stop new requests to avoid worsening the outage. Combine concurrency limits, backoff, and bounded queues. A circuit breaker does not replace saga state; waiting sagas must still be tracked and resumed once the dependency recovers.

## 8. Failed Compensation

Compensation is also a business step and can encounter timeouts, rejections, or data errors. For example, the payment service captured funds, yet the refund API is currently down. You cannot mark a saga `COMPENSATED` just because a refund request was issued.

A handling strategy:

1. Keep the saga in `COMPENSATING` and record the compensation step as `RETRY_WAIT`.
2. Retry using the same compensation ID/idempotency key.
3. Query target system state if the request outcome is uncertain.
4. Once retries/deadlines are exhausted, transition to `COMPENSATION_FAILED` or `MANUAL_REVIEW`.
5. Alert the business-owning team, retain the full audit trail, and provide controlled operational actions.

Never erase error states or fake success to close a saga. An incomplete compensation workflow is a business liability that must remain tracked until resolved.

### Reverse-Order Compensation

If steps succeed in order A, B, C and step D fails, a saga often compensates in reverse order C, B, A when actions have dependencies. However, business rules must dictate the exact order. Sometimes a shipment order must be cancelled before issuing a refund; other times inventory must be released first to avoid holding resources.

Each compensation needs:

- A stable ID linking back to the saga and original step.
- Execution preconditions and the current state of the side effect.
- An idempotency key for safe retries.
- Outcome, error code, and attempt history.
- Rules for when compensation cannot reverse the effect completely.

### Manual Intervention

Some situations require an authorized human operator: partial refunds, contacting partners, substituting items, accepting risk, or posting accounting adjustments. Operational tools should display the saga ID, business key, completed steps, incurred side effects, latest error, and permitted actions.

Every manual action must record the operator, timestamp, reason, before/after data, and external system reference IDs. Enforce separate permissions for retry, replay, skipping a step, and confirming compensation, as these actions can produce real side effects.

## 9. Idempotency, Duplicates, and Event Ordering

Application events may be redelivered after a listener committed but before the publication registry recorded completion. Broker externalization can also deliver duplicate messages. The process manager must tolerate duplicates for both events and commands.

Safeguards:

- Use a unique `eventId` per event and a stable `commandId` per step request.
- Use an inbox/processed-message table with a unique key `(consumer_name, message_id)`.
- Write the inbox record and update saga state in the same transaction.
- Write the command outbox in the same transaction as the state transition.
- Use optimistic locking or row locks to prevent two concurrent events from updating the same saga.
- Verify the current step and saga version before applying an event.
- Propagate `sagaId`, `correlationId`, and `causationId` across the message chain.

Out-of-order events must be handled according to semantics. If an event arrives before saga creation finishes, store it in a waiting inbox for lookup or bounded retry. If an event belongs to an already-completed step, deduplicate or log it as stale. If an event reports an outcome contradicting current state, route to investigation rather than overwriting blindly.

Do not rely on timestamps as the sole ordering signal when clock skew is possible. Use saga version, aggregate version, or source-generated sequences. For independent steps, parallel completion can be allowed, provided the process manager explicitly defines convergence conditions and failure handling when one branch fails.

## 10. Versioning and Evolving Process Managers

A saga may live for minutes, hours, or days. During that span, new application versions may be deployed. A saga started by V1 logic may continue receiving events while V2 code is running.

Therefore:

- Persist `saga_version` when creating an instance.
- Keep handlers backward-compatible for in-flight sagas or provide explicit state migrations.
- Do not change the meaning of steps/events used by active instances without a transition strategy.
- Version command/event contracts and retain the ability to read historical messages as long as needed.
- Test in-flight workflows across deployment versions.

If incompatible state machine changes are necessary, keep processing older sagas with V1 handlers until completion, or migrate state in an audited, verified step. Never automatically switch every running saga to new logic if doing so breaks compensation order.

## 11. Observing and Operating Sagas

Because sagas are long-running workflows, track state by business key and saga ID rather than relying only on per-service logs.

Useful metrics:

- Counts of sagas in `RUNNING`, `WAITING_RETRY`, `COMPENSATING`, `COMPENSATION_FAILED`, and `MANUAL_REVIEW`.
- Age of the oldest saga and count of sagas past deadlines.
- Average/p95 duration per step.
- Retry count, retry success rate, and ambiguous outcome count.
- Succeeded/failed compensation counts and age of incomplete compensations.
- Duplicate event/command counts, out-of-order event counts, and optimistic locking errors.
- Incomplete publications in the Event Publication Registry and age of the oldest publication.

Logs/traces should include `saga_id`, `saga_type`, `saga_version`, `business_key`, `step_name`, `event_id`, `command_id`, `correlation_id`, `attempt`, and `compensation_id`. Never log tokens, payment details, or sensitive payloads. Consider building a timeline view showing each transition and participating module outcome.

Set alerts aligned with business risk. A stalled payment saga may demand earlier alerting than a delayed email saga. Track both counts and ages of states; even a small backlog stuck for days can indicate a serious problem.

## 12. Testing Failed Sagas

Saga testing should focus on transitions, crash windows, and compensating actions rather than only the happy path.

| Scenario | What to verify |
| --- | --- |
| All steps succeed | Saga moves to `COMPLETED`; each command executes its side effect once. |
| Transient failure then success | Retries with backoff; saga resumes on the right step. |
| Business rejection on a step | Selects rejection or compensation branch per policy. |
| Timeout after side effect occurred | Lookup/idempotency avoids duplicate execution or wrongful compensation. |
| Process manager restart | Saga resumes from committed state without losing outbound commands. |
| Duplicate event delivery | Inbox and state transitions prevent applying twice. |
| Out-of-order events | Does not advance to wrong step; event is parked, retried, or investigated per policy. |
| Transient compensation error | Saga remains in compensating state and retries safely. |
| Unrecoverable compensation error | Moves to manual review, preserves audit trail, and alerts. |
| Concurrent updates on same saga | Lock/version prevents state overwrites. |
| New process manager version deployed | Running sagas continue under a compatible version. |

Example transition test:

```java
@Test
void paymentRejectionStartsInventoryCompensation() {
    SagaInstance saga = sagaWaitingForPayment();
    sagaRepository.save(saga);

    processManager.on(new PaymentRejected(
            paymentEventId,
            saga.id(),
            saga.orderId(),
            "LIMIT_EXCEEDED",
            Instant.now()));

    assertThat(sagaRepository.get(saga.id()).status())
            .isEqualTo(SagaStatus.COMPENSATING);
    verify(commandOutbox).appendReleaseInventory(saga.id());
}
```

This example illustrates test intent; actual tests should reload the aggregate from the repository after transaction commit and verify that outbox entries and state transitions commit atomically. Include database-backed integration tests to verify unique constraints, optimistic locking, rollbacks, and restart recovery.

With Spring Modulith, test publications to the process manager and listener status in the Event Publication Registry. When using post-commit listeners, tests must commit transactions explicitly; default test transaction rollbacks may prevent listeners from firing. Registry tests do not replace testing the saga's state machine and compensation logic.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating a saga as a distributed transaction | Assumes full rollback when side effects already committed elsewhere. | Model local transactions and compensations. |
| Retrying every error indefinitely | Failing dependency grows backlog; business errors never terminate. | Classify errors, enforce deadlines, and cap retry budgets. |
| Compensating immediately on timeout | Side effect may have succeeded; wrongful reversal. | Query status and use idempotency keys. |
| Storing state only in memory | Restarts lose in-flight workflows. | Persist saga/step state and timers. |
| Saving state then publishing commands directly | Crash between operations leaves saga stuck. | Use an outbox inside the state-transition transaction. |
| Non-idempotent compensation | Multiple refunds or resource releases. | Stable IDs, inbox, and unique constraints. |
| Marking compensated right after sending request | Reports success before target system confirms. | Wait for confirmation and track each compensation's state. |
| Not versioning sagas | New deployments mishandle older running instances. | Store saga version and maintain/migrate handlers carefully. |
| Monitoring only exceptions | Cannot tell which workflows are stuck or which side effects remain. | Build dashboards by saga ID, step, deadline, and compensation. |

## 14. Implementation Sequence

When building failure handling for sagas in Spring Modulith:

1. List all steps, local transactions, side effects, and corresponding compensations.
2. Classify transient errors, non-retryable errors, business rejections, and ambiguous outcomes.
3. Choose forward recovery or compensation per scenario; define deadlines and retry budgets.
4. Persist saga state, step state, saga version, and transition history.
5. Attach saga ID, event ID, command ID, and correlation metadata to messages.
6. Write inbox entries and state transitions in the same transaction; write next commands via an outbox.
7. Pair application events with the Event Publication Registry while keeping saga state and compensation state separate.
8. Make compensation idempotent, with separate retries and a manual review branch.
9. Test duplicates, ambiguous timeouts, restarts, concurrency, compensation failures, and version migrations.
10. Monitor saga age, step latency, retries, compensation backlog, and cases requiring human intervention.

Saga failures are a normal part of distributed workflows. When every step has durable state, retries are bounded, compensation is modeled as its own business workflow, and the process manager can recover after restarts, a Spring Modulith application can handle multi-module workflows transparently and reliably in production.
