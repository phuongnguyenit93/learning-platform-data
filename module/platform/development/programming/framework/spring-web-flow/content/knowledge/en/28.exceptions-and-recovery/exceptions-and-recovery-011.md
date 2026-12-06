# Compensating External Side Effects That Occurred Before Failure

In the **Exceptions and Recovery** chapter, some errors arise after the application has already modified an external system. For example, the inventory service reserved a room successfully yet the payment gateway declined the transaction; or payment was confirmed yet recording the order in the database failed. Rolling back a database transaction cannot automatically undo side effects that already happened in other systems.

With **SPRING_WEB_FLOW**, a flow can orchestrate the steps of a multi-screen journey and display recovery states. To handle external side effects, the application needs compensating actions and business state durable enough to continue recovering after errors, timeouts, or restarts. A common design pattern for this problem is the Saga pattern.

## 1. Why Is Rollback Not Enough?

A DB transaction only controls resources participating in its corresponding transaction manager. When a service calls an HTTP API, payment gateway, email service, or separate inventory system, those operations do not automatically join the DB transaction.

Suppose a room booking workflow executes sequentially:

1. Reserve a room in the inventory system.
2. Ask the payment gateway to authorize the amount.
3. Record the confirmed booking in the DB.

If steps 1 and 2 succeed yet step 3 fails, the DB can roll back local changes, yet the room remains reserved and the payment may remain authorized. The application must call other APIs to release the room and void the payment authorization.

| Mechanism | Scope of Effect | What It Can Guarantee |
|---|---|---|
| DB transaction rollback | Changes within the current DB transaction. | DB changes are rolled back by the transaction manager. |
| Compensation | A previously completed external side effect. | Sends a new business operation to bring the system to an acceptable state. |
| Retry | An incomplete step or compensating action. | Re-attempts the operation if it is safe to run multiple times. |

Compensation is not an instant distributed rollback. It is a new business operation that can fail, take time, or only restore an equivalent state. For instance, refunding money does not erase the fact that money was once charged; sending an apology email cannot recall the first email.

## 2. Sagas and Compensation Order

A saga breaks a large workflow into smaller business steps. Each step typically has a primary action and, when possible, a corresponding compensating action. If a later step fails, the coordinator executes compensating actions for earlier succeeded steps, usually in reverse order.

Room booking example:

| Order | Primary Action | Compensating Action |
|---|---|---|
| 1 | Reserve room in inventory system. | Release the reservation hold ID. |
| 2 | Authorize payment amount. | Void payment authorization. |
| 3 | Confirm booking in DB. | If already committed, a separate booking cancellation operation is needed; you cannot merely roll back the old transaction. |

If step 3 fails prior to commit, the coordinator compensates step 2 then step 1: void payment authorization, then release the room. If funds were already captured rather than merely authorized, the compensating action may be a refund, which is often asynchronous and carries its own status.

```mermaid
flowchart TD
    A[Start booking saga] --> B[Reserve room]
    B --> C{Room reserved?}
    C -->|No| X[Return error or retry]
    C -->|Yes| D[Authorize payment]
    D --> E{Authorized?}
    E -->|No| R1[Release room]
    E -->|Yes| F[Record booking in DB]
    F --> G{DB commit succeeded?}
    G -->|Yes| H[Complete]
    G -->|No| R2[Void payment authorization]
    R2 --> R1
    R1 --> I[Mark compensated or needs retry]
```

Compensation order usually runs opposite to execution order to unwind the closest dependencies first. However, exact ordering must follow business rules and each system's requirements; not every side effect is reversible.

## 3. Designing Safely Retriable Compensating Actions

Every primary and compensating operation should carry a stable identifier, such as `sagaId`, `stepId`, and `idempotencyKey`. When a timeout occurs, the application may not know whether the target API processed the request. Resending the request with the same idempotency key lets the target system return the prior outcome instead of producing another side effect.

A saga step record can store these fields:

| Field | Meaning |
|---|---|
| `sagaId` | Unique identifier for one business journey. |
| `stepName` | Step name, e.g., `RESERVE_ROOM` or `AUTHORIZE_PAYMENT`. |
| `status` | `PENDING`, `SUCCEEDED`, `COMPENSATION_PENDING`, `COMPENSATED`, or `FAILED`. |
| `requestKey` | Idempotency key used when calling the target system. |
| `externalReference` | Hold ID or transaction ID returned by the external system. |
| `attemptCount` | Number of attempts for the primary or compensating action. |
| `lastError` | Safely sanitized error code and diagnostic info. |
| `updatedAt` | Last update timestamp for retries and monitoring. |

Do not store state solely in `flowScope`. Flow scope is useful for data within a single flow execution, but it is insufficient as a durable saga log if the user closes the browser, the HTTP session expires, or the application restarts. Saga state and critical external references must live in a DB or other durable store.

## 4. Coordinator and Compensating Action Example

The following example illustrates a coordinator keeping reference IDs of each side effect. Repositories and clients are application-implemented components; detailed error mapping, timeouts, and state persistence are omitted to focus on the sequence.

```java
public SagaResult executeBooking(String bookingId, String sagaId) {
    String reservationId = null;
    String paymentAuthorizationId = null;

    try {
        reservationId = inventoryClient.reserve(
                bookingId, sagaId + ":reserve");
        sagaStore.markSucceeded(sagaId, "RESERVE_ROOM", reservationId);

        paymentAuthorizationId = paymentClient.authorize(
                bookingId, sagaId + ":authorize");
        sagaStore.markSucceeded(
                sagaId, "AUTHORIZE_PAYMENT", paymentAuthorizationId);

        // Same DB transaction: update booking and saga completion status.
        bookingCommandService.confirmAndCompleteSaga(bookingId, sagaId);
        return SagaResult.completed(bookingId);

    } catch (Exception failure) {
        sagaStore.markCompensationStarted(sagaId, failure);

        boolean paymentReversed = true;
        boolean roomReleased = true;

        if (paymentAuthorizationId != null) {
            try {
                paymentReversed = paymentClient.voidAuthorization(
                        paymentAuthorizationId, sagaId + ":void-payment");
            } catch (Exception compensationFailure) {
                sagaStore.recordCompensationError(
                        sagaId, "VOID_PAYMENT", compensationFailure);
                paymentReversed = false;
            }
        }

        if (reservationId != null) {
            try {
                roomReleased = inventoryClient.release(
                        reservationId, sagaId + ":release-room");
            } catch (Exception compensationFailure) {
                sagaStore.recordCompensationError(
                        sagaId, "RELEASE_ROOM", compensationFailure);
                roomReleased = false;
            }
        }

        if (paymentReversed && roomReleased) {
            sagaStore.markCompensated(sagaId);
            return SagaResult.failedAndCompensated(sagaId);
        }

        sagaStore.markCompensationPending(sagaId);
        return SagaResult.compensationPending(sagaId);
    }
}
```

This is an illustrative skeleton, not a complete production coordinator. `confirmAndCompleteSaga` must update the booking and saga completion status in the same DB transaction; if only one commits, the system can misinterpret the outcome. In a real system, persist state after each step, distinguish business errors from infrastructure failures, enforce call timeouts, handle indeterminate results, and enqueue incomplete compensating actions for retry. Never rely solely on local variables `reservationId` or `paymentAuthorizationId`, since the process can crash between two statements.

The `voidAuthorization` and `release` APIs must support idempotency or allow querying state before executing. If a compensating action succeeded yet the response dropped, the next retry must recognize the resource was already released without throwing a secondary error.

## 5. Distinguish Authorize, Capture, Void, and Refund

For payments, the choice of compensating action depends on transaction state:

| Payment State | Appropriate Action When Cancelling |
|---|---|
| Payment request not yet sent | No payment gateway action needed. |
| Authorized, not yet captured | Send void/cancel authorization request if supported by gateway. |
| Captured | Create a refund request; refunds may take time to process and can fail. |
| Outcome unknown due to timeout | Query transaction by idempotency key or external reference before deciding void, refund, or retry. |

Never blindly issue a refund when an authorize request timed out. The payment gateway may have authorized or even captured the transaction even though the client never got the response. Query status from the target system using the unique request key before choosing the next action.

For side effects like sending email or SMS, sent content usually cannot be recalled. Compensation might mean sending a correction notice, opening a support ticket, or logging an incident for staff handling. Design business workflows to defer irreversible actions until after high-failure steps, when consistent with product requirements.

## 6. Coordinating Sagas with Spring Web Flow

Spring Web Flow manages user experience and navigation. The coordinator/service manages business steps, durable state, and compensating actions. The flow can display outcomes based on the coordinator's result:

```xml
<view-state id="reviewBooking">
    <transition on="confirm" to="executeBooking" />
</view-state>

<action-state id="executeBooking">
    <evaluate expression="bookingSagaAction.execute(flowRequestContext)" />
    <transition on="completed" to="bookingCompleted" />
    <transition on="compensated" to="bookingFailed" />
    <transition on="compensationPending" to="recoveryPending" />
</action-state>

<end-state id="bookingCompleted" view="booking/confirmation" />
<view-state id="bookingFailed" />
<view-state id="recoveryPending" />
```

`bookingSagaAction` is an application-registered action; it invokes the coordinator and emits events matching the result. The XML snippet illustrates mapping outcomes to states and must be wired to your application's specific beans/actions and exception-handling mechanisms.

The three outcomes have distinct meanings:

- `completed`: the primary workflow succeeded and state was committed.
- `compensated`: the primary operation failed, and already executed side effects were successfully compensated.
- `compensationPending`: at least one compensating action is incomplete; the system must keep retrying or escalate to manual handling.

Do not display the same message for `compensated` and `compensationPending`. When compensation is pending, honestly inform the user that the request is being processed, show a support reference code, and provide a way to track status. Avoid claiming full cancellation before the payment gateway or inventory system confirms.

## 7. Do Not Hold a DB Transaction Open While Calling External Systems

An error-prone implementation opens a DB transaction, calls multiple remote APIs, waits for responses, and only then commits. This holds database connections and potentially locks throughout slow network calls or unresponsive external systems.

Instead, each local step should use a short transaction to record the step's state or result. Network calls happen outside long transactions; upon receiving a response, the service opens a short transaction to write the next state. Design for recovering the gap between an external call and the DB state update.

A useful pattern is the transactional outbox:

1. In one DB transaction, store saga state and an outbox command to send.
2. After commit, a worker reads the command and calls the external system.
3. Upon receiving the result, the worker writes the external reference and step status in a new transaction.
4. If the worker crashes or the response drops, the command can be re-sent with the same idempotency key.

An outbox prevents losing external call intents once the DB commits, but it does not create exactly-once delivery on its own. Consumers and target APIs still need idempotency to handle duplicate deliveries.

## 8. Retries, Timeouts, and Indeterminate Outcomes

A timeout does not always mean the operation failed. The request may never have reached the target system, may have been processed while the response was lost, or may still be running. Classify the situation before retrying:

| Situation | Handling Approach |
|---|---|
| Transient error and known not yet executed | Bounded retry with backoff and jitter. |
| Succeeded yet response lost | Look up by idempotency key; record existing result. |
| Still processing | Poll status or receive callback/webhook; never create a new request with a different key. |
| Clear business rejection | Stop retrying the primary action and start compensating prior succeeded steps if needed. |
| Compensating action temporarily failed | Mark `COMPENSATION_PENDING`, schedule retry. |
| Compensating action cannot auto-recover | Route to manual-handling queue and alert operations. |

Retries must have attempt limits, increasing backoff intervals, and a dead-letter or error queue mechanism to avoid infinite loops. Never retry authentication errors, invalid data, or business rejections as if they were network glitches.

## 9. Tracking and Recovering After Application Restart

A saga can outlive a single HTTP request or user session. Thus recovery state must survive outside flow memory. Persist:

- Saga ID and root business ID.
- Overall status: `RUNNING`, `COMPENSATING`, `COMPENSATION_PENDING`, `COMPENSATED`, `COMPLETED`, or `MANUAL_INTERVENTION`.
- Per-step status, external reference, and idempotency key.
- Attempt count, last attempt time, next retry time, and last error.
- Correlation trace linking Web Flow, service, worker, and target system logs.

When the application restarts, a worker can find sagas still in `RUNNING` or `COMPENSATION_PENDING`, query external system status, and resume missing steps. If the user's flow execution no longer exists, the user can still open a status page using a reference code and see the persisted saga outcome.

Never store card details, secrets, access tokens, or sensitive auth data in flow scope, logs, or saga records. Store only external references and minimal data needed to look up/compensate; protect access to status pages.

## 10. Testing Compensating Actions

Tests must cover failures after every step that created an external side effect, not just the happy path:

| Scenario | What to Verify |
|---|---|
| Room hold fails | Payment not called; flow goes to error branch. |
| Room held, authorize fails | Room released using exact reservation reference. |
| Room held and payment authorized, DB commit fails | Void authorization then release room in compensation order. |
| Void temporarily fails | Saga enters `COMPENSATION_PENDING`; retry uses same idempotency key. |
| Timeout during authorize | Status queried before resending authorize or voiding. |
| Compensation response lost | Retry does not release or refund twice. |
| Process stops mid-steps | After restart, worker reads saga record and resumes recovery. |
| Email sent before error | Does not pretend email was recalled; records effect and sends correction notice if business requires. |

Mock servers or fake clients can simulate timeouts, error responses, and dropped responses after side effects occurred. Beyond coordinator unit tests, write integration tests verifying durable saga state persistence and accurate worker step retries.

## 11. Common Mistakes

| Symptom | Cause to Check |
|---|---|
| DB rolls back yet room remains held | Forgot to invoke compensation for succeeded reservation. |
| Duplicate refunds or resource releases | Compensating action lacked an idempotency key or failed to check compensated status. |
| Saga stuck after app restart | State lived only in flow scope or memory variables, with no durable saga log. |
| Timeout caused system to create a second transaction | Retried with a new key without querying prior request outcome. |
| Displays "cancelled" while compensation is still failing | Flow failed to distinguish `COMPENSATED` from `COMPENSATION_PENDING`. |
| Holds DB connections during slow API calls | Transaction wrapped network calls or user wait time. |
| Email cannot be recalled | Irreversible side effect happened; needs correction notice or support process. |

When investigating, reconstruct the saga timeline by `sagaId`: which steps started, which got success confirmations, which external references were issued, which compensating actions ran, and which responses remain unknown. From there decide whether to retry, query status, or escalate to manual resolution.

## 12. Practice Exercise

Build a saga for a room booking workflow with room reservation, payment authorization, and booking persistence.

1. Create a durable saga record with overall status and per-step status.
2. Call the inventory service to reserve a room with a stable idempotency key; store the reservation reference once confirmed.
3. Call the payment service to authorize; store the authorization reference and step status.
4. Call the DB service to confirm the booking in a short transaction.
5. Intentionally fail the DB step; verify the coordinator voids authorization first and then releases the reservation.
6. Force one compensating command to time out; verify the saga enters `COMPENSATION_PENDING` and the worker retries safely.
7. Simulate process shutdown mid-compensation; restart the worker and recover from the saga record.
8. Have Spring Web Flow display distinct outcomes for completed, compensated, and pending recovery.

You finish the exercise when you can explain why DB rollback cannot reverse external APIs, design compensation in the proper order, and prove the system can retry/recover without creating duplicate side effects.
