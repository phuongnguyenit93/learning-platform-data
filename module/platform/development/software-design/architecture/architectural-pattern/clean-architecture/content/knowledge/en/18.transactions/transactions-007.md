# Designing Rollback and Avoiding Treating External Service Side Effects as Locally Rollbackable

## 1. Where Are the Limits of Rollback?

In Clean Architecture, a use case orchestrates a business goal; database adapters, payment gateways, email providers, and other services are outer-ring details. When a step fails, the system must determine **which changes can actually be rolled back**, which changes have already been accepted by another system, and which business actions must be taken to bring the workflow to a safe state.

A database transaction can roll back **uncommitted changes within that transaction itself**. It cannot recall an email already sent, undo a charge already captured at a payment provider, delete a reservation already confirmed by another service, or make a message already processed by a consumer disappear.

Therefore, a business process spanning multiple systems cannot be designed under the assumption that:

~~~text
BEGIN
  update database
  call payment API
  send email
  if error then ROLLBACK everything
~~~

The `ROLLBACK` command has meaning only for transactional resources participating in the same transaction manager. External side effects require **retries, idempotency, compensation, reconciliation, or a workflow with intermediate states**. Compensation is a new business action, not turning back time in an external system.

This lesson belongs to the **Transactions** chapter of Clean Architecture, focusing on designing rollback and recovery when a business goal spans a database alongside independent services. The emphasis is on keeping policies in the core, expressing steps through use cases and ports, and having adapters carry out external communication under testable contracts.

### Learning Objectives

After this lesson, learners can:

1. Distinguish local rollback, retry, compensation, cancellation, and reconciliation.
2. Identify external side effects that cannot be rolled back by the calling application's transaction.
3. Design a saga/state machine for a multi-service process with succeeding/failing steps.
4. Use outbox/inbox and idempotency keys to tolerate duplicate messages, timeouts, and crashes.
5. Choose between forward recovery and compensation based on error type and actual state.
6. Test failure windows, including cases where an external service performed the effect but the caller did not receive the result.

## 2. Distinguishing Recovery Mechanisms

The terms "rollback," "undo," and "retry" are often used interchangeably, yet they carry distinct meanings:

| Mechanism | What Does It Do? | Scope and Limitations |
| --- | --- | --- |
| **Rollback** | Cancels uncommitted changes inside a transaction | Applies only to resources participating in that transaction |
| **Retry** | Re-executes a failed or indeterminate step | Safe when the step is idempotent or has an idempotency key; blind retries can create duplicate effects |
| **Forward recovery** | Continues completing the goal by retrying or handling missing steps | Suitable when the goal remains valid and state can be verified |
| **Compensation** | Performs a business action to offset an already committed effect | Does not necessarily reverse the prior effect identically; may incur fees or require manual steps |
| **Cancellation** | Transitions the workflow to a cancelled state per policy | Does not mean already-executed side effects disappear |
| **Reconciliation** | Compares states across systems when outcomes are unclear or out of sync | Requires sources of truth, correlation IDs, and discrepancy-handling procedures |

Examples:

- A SQL statement updating seat count followed by an error before commit: **rollback** can restore the seat count to its prior state.
- A payment provider captured funds but the HTTP response was lost: the capture cannot be rolled back by Enrollment Service's database transaction; you must query status by ID or issue a refund if business rules require it.
- An email was sent: the email cannot be recalled from the inbox. A correction or cancellation email can be sent instead.
- Inventory Service reserved a seat: Enrollment Service can request **release reservation** as a compensation, though releasing is also a new operation that can fail.

### 2.1. Compensation Is Not a Perfect Inverse

Some effects have a counterpart operation, yet their semantics and consequences still differ:

| Executed Effect | Possible Compensating Action | Why It Is Not a True Rollback |
| --- | --- | --- |
| Hold seat at Inventory | Release reservation | The seat may have expired or another state may have arisen |
| Authorize funds | Void authorization | The bank/provider may take time to release the hold |
| Capture funds | Refund | There may be fees, processing time, and a separate refund transaction |
| Send email | Send correction notice | The original email still exists and may have been read |
| Publish message | Publish compensating message or cancellation event | Consumers may already have triggered downstream effects |

**Do not model compensation mechanically as `undo(previousCommand)`.** Name it after the real business action: `releaseReservation`, `voidAuthorization`, `refundCapturedPayment`, `cancelEnrollment`.

## 3. Running Scenario: Enrollment and Tuition Collection Across Multiple Services

Suppose a learning platform needs to confirm an enrollment that collects tuition. The components are independently deployed:

- **Enrollment Service** owns enrollment state and orchestrates the workflow.
- **Seat/Inventory Service** owns course capacity and reservations.
- **Payment Provider** handles authorize, capture, void, and refund.
- **Notification Service** sends emails or push notifications.

Business commitment to the user:

> Only display an enrollment as **confirmed** once the system has secured a seat and processed payment according to policy.

Assume the flow consists of:

1. Create an enrollment workflow in a processing state.
2. Reserve a seat at Inventory.
3. Authorize the payment amount.
4. Capture the payment amount per payment policy.
5. Confirm the enrollment in Enrollment Service.
6. Send a notification after confirmation has committed.

This example spans multiple services, so each service can only roll back **its own local transaction**. A step already committed in Inventory or Payment Provider is not rolled back when Enrollment Service issues `ROLLBACK`.

### 3.1. Defining States Observable by the User

Do not have only two states `success/failed`. When external outcomes are unclear, the workflow must have a way to express them:

| State | Meaning |
| --- | --- |
| `pending_reservation` | Requesting a seat hold |
| `pending_authorization` | Seat held; verifying/authorizing payment |
| `pending_capture` | Authorization succeeded; capturing funds |
| `compensating` | Some succeeded step needs compensation |
| `needs_reconciliation` | Timeout or anomaly makes true state unknown |
| `confirmed` | Business confirmation conditions have completed |
| `cancelled` | Workflow has been cancelled per policy and required compensations completed |

If the UI shows "success" as soon as the request begins, users may believe they have a seat and have paid when the system has only created a workflow. Use a **processing** state until completion evidence exists.

### 3.2. Workflow Invariants

| Code | Invariant | Protection Scope |
| --- | --- | --- |
| **W1** | One operation ID represents only one business enrollment request | Enrollment Service and idempotency storage |
| **W2** | One reservation is created/released strictly under its reservation ID | Inventory Service |
| **W3** | A payment operation does not capture multiple times on retry | Payment Provider/adapter and idempotency key |
| **W4** | Enrollment transitions to `confirmed` only with evidence that reservation and payment satisfy policy | Enrollment Service |
| **W5** | An event emitted by a service has a durable record alongside the local change that produced it | Local transaction + outbox |
| **W6** | Stale, duplicate, or out-of-order events must not arbitrarily move the workflow backward | State machine, inbox, and version |
| **W7** | Compensation affects only the exact operation/reservation/payment owned by the workflow | Correlation ID, state, and pre-compensation checks |

Invariants belonging to each service must be protected by the service owning that data. Enrollment Service cannot directly edit Inventory's tables to "restore" capacity; it must ask Inventory to execute a valid operation.

## 4. Why an External Service Cannot Be Rolled Back

A local transaction can protect multiple statements on the same transactional resource:

~~~sql
BEGIN;
UPDATE enrollments SET status = 'confirmed' WHERE id = :id;
INSERT INTO outbox(message_id, event_type, payload)
VALUES (:message_id, 'EnrollmentConfirmed', :payload);
COMMIT;
~~~

If the `INSERT` errors before commit, the database can roll back both the update and the insert. However, when calling:

~~~ts
await paymentProvider.capture(paymentId);
await emailProvider.send(receipt);
~~~

those two services do not automatically join Enrollment Service's database transaction. Having the caller throw an exception after the provider has processed the call does not make the provider "forget" the operation.

### 4.1. Failure Window When Calling an External Service

~~~mermaid
sequenceDiagram
    participant App as Enrollment Service
    participant DB as Enrollment DB
    participant Pay as Payment Provider
    App->>DB: BEGIN + update status
    DB-->>App: OK (uncommitted)
    App->>Pay: Capture payment
    Pay-->>App: Capture succeeded
    App->>DB: Subsequent UPDATE/INSERT
    DB--xApp: Write error or lost connection
    App->>DB: ROLLBACK
    Note over Pay,DB: Payment already captured;<br/>DB rollback does not refund
~~~

This creates an **inconsistency between two systems** if there is no recovery step. Keeping the transaction open longer does not solve the problem; it only holds connections/locks while waiting on the network and still cannot roll back across the provider.

### 4.2. A Timeout Is an Unknown Outcome, Not a Default Failure

When a client calls a payment API and times out, there are at least three possibilities:

1. The request never reached the provider.
2. The provider received it but has not processed it.
3. The provider captured successfully, but the response was lost.

Treating a timeout as "capture failed" and sending a new capture command with a different ID can charge twice. Treating a timeout as "success" and confirming enrollment can confirm without collecting payment.

**Unknown outcomes must be reconciled**, not arbitrarily converted into success or failure. Use the same idempotency key to retry when the provider supports it, or query status by payment operation ID.

## 5. Modeling the Workflow as a Saga

A **Saga** is a sequence of local transactions; each step commits in the service owning the data, then signals the next step. If the workflow cannot continue, the saga can run **compensation** for completed steps.

~~~mermaid
flowchart TD
    Start["Enrollment request"]
    Start --> Local["Enrollment local transaction<br/>create Pending + outbox ReserveSeat"]
    Local --> Seat{"Inventory reservation"}
    Seat -->|"Rejected"| CancelSeat["Record Cancelled"]
    Seat -->|"Reserved"| Auth["Authorize payment"]
    Auth --> AuthResult{"Clear outcome?"}
    AuthResult -->|"Declined"| Release["Compensation: Release seat"]
    AuthResult -->|"Unknown/timeout"| Reconcile["Needs reconciliation<br/>query/retry same key"]
    AuthResult -->|"Authorized"| Capture["Capture payment"]
    Capture --> CaptureResult{"Outcome"}
    CaptureResult -->|"Captured"| Confirm["Local transaction:<br/>Confirmed + outbox notification"]
    CaptureResult -->|"Explicitly declined"| Void["Void authorization"]
    CaptureResult -->|"Unknown/timeout"| Reconcile
    Void --> Release
    Release --> Cancel["Cancelled once released"]
    Confirm --> Notify["Notification worker sends after commit"]
~~~

In this example, Enrollment Service acts as the **saga orchestrator**: it stores workflow state and dispatches commands to services. Inventory and Payment still manage their own transactions. There is no global database transaction spanning all steps.

### 5.1. Orchestration vs. Choreography

| Coordination Style | Characteristics | When Appropriate |
| --- | --- | --- |
| **Orchestration** | A workflow coordinator tracks state and decides the next step | Multi-step flows with timeouts/compensation needing clear progress tracing |
| **Choreography** | Services react to each other's events without a central coordinator | Simple workflows with few steps and relatively loose dependencies |

Orchestration does not mean the coordinator owns every service's data. It only owns **coordination state** and transition decisions. Choreography does not automatically remove complexity; when there are many events and failure branches, control flow can become harder to observe.

### 5.2. The State Machine Must Guard Against Out-of-Order Events

For example, a `PaymentCaptured` event arriving after `EnrollmentCancelled` can signal a workflow race or a late provider outcome. You must not simply ignore the event because the current status is no longer `pending_capture`: money may have been captured and require a refund or reconciliation.

The state machine must distinguish:

- Already-processed duplicate event: produce no second effect.
- Stale event no longer valid: log/mark as stale according to contract.
- Late event carrying a real financial effect: transition to the appropriate recovery branch.
- Event with unknown operation or version: quarantine/dead-letter and alert; do not guess.

## 6. Compensating in Order and According to Business Semantics

When earlier steps have committed, a later failure may require compensation. For example:

| Succeeded Step | If Next Step Explicitly Fails | Possible Compensation |
| --- | --- | --- |
| Reserve seat | Payment authorization declined | Release seat |
| Authorize payment | Capture permanently declined | Void authorization, then release seat |
| Capture payment | Cannot complete enrollment and policy requires cancellation | Refund payment, release seat, record cancelled status |
| Send confirmation email | Later discovered enrollment must cancel | Send correction/cancellation notice; cannot recall old email |

**Compensation ordering depends on business constraints.** In the example, voiding authorization before releasing the seat avoids freeing the seat while an authorization hold is still active. If payment was captured, a refund may need confirmation or a pending state before ending the workflow.

Not every step has a compensation. Some actions can only be **recorded and adjusted with a notice**. For instance, an already-sent email has no `undoEmail` command.

### 6.1. Compensation Can Fail

If a release-seat request times out, the workflow must not mark `cancelled` as though the seat were freed. It must stay in `compensating` or `needs_reconciliation`, retry with the same reservation ID, query Inventory, and alert if overdue.

Similarly, a refund may be pending or rejected. "Requested refund" differs from "refund completed." Each compensation should have:

- A stable action ID.
- Request state and confirmation outcome.
- Bounded retries, backoff, and dead-letter/manual handling.
- A way to reconcile with the authoritative source.
- An audit trail for automated and manual actions.

### 6.2. Forward Recovery or Compensation?

Not every failure requires cancelling the workflow:

| Failure / Condition | Typical Appropriate Approach |
| --- | --- |
| Queue temporarily unreachable | Retry / forward recovery |
| Payment provider timeout, capture status unknown | Reconcile first; do not rush to refund/void |
| Payment explicitly declined before capture | Compensate by releasing reservation |
| Notification provider temporarily failing | Retry sending notification; do not cancel confirmed enrollment |
| Payment captured but local event not yet processed | Retry/reconcile to record outcome; refund only if policy forces cancellation |
| Reservation expired before payment completed | Check true state; possibly void/refund and move to cancelled |

**Forward recovery** keeps the original goal and proceeds when the error is recoverable. **Compensation** changes business state toward a new goal (cancel, release, refund). Choose based on verified state and policy, not merely on the appearance of an exception.

## 7. Idempotency Is Prerequisite for Safe Retries

A message may be delivered multiple times. A worker may crash after the provider processed a call but before recording the result. Therefore, design for **at-least-once delivery + idempotent handling**, rather than assuming every message arrives once.

### 7.1. Using Stable Keys per Operation and Step

Example keys:

~~~text
reserve-seat:<operationId>
authorize-payment:<operationId>
capture-payment:<operationId>
void-authorization:<operationId>
refund-payment:<operationId>
release-seat:<operationId>
send-confirmation:<operationId>
~~~

Each key represents **one unique business intent**. Retrying the same step must reuse the key; a new refund or a new capture with different semantics needs its own ID per policy. Never generate a fresh UUID on every retry because the provider will treat it as a new command.

### 7.2. Idempotency at the Provider and at the Consumer

If the provider supports idempotency keys, send the key on every retry of the same operation. If the provider does not support them, the adapter needs a query/reconciliation API or must store an operation ID and handle unknown outcomes safely; **you cannot guarantee exactly-once purely with a local table**.

At the consumer, an inbox table can have a unique key `(consumer_name, message_id)`. The consumer checks and marks the message **in the same transaction as local changes**. Thus, duplicate messages do not apply local changes twice.

### 7.3. Pseudocode for Idempotent Event Handling

~~~ts
interface InboxTx {
  hasProcessed(messageId: string): Promise<boolean>;
  markProcessed(messageId: string): Promise<void>;
  getWorkflowForUpdate(operationId: string): Promise<Workflow | null>;
  saveWorkflow(workflow: Workflow): Promise<void>;
  appendOutbox(command: OutgoingCommand): Promise<void>;
}

interface InboxUnitOfWork {
  transaction<T>(work: (tx: InboxTx) => Promise<T>): Promise<T>;
}

async function recordSeatReserved(
  uow: InboxUnitOfWork,
  event: SeatReserved,
): Promise<void> {
  await uow.transaction(async tx => {
    if (await tx.hasProcessed(event.messageId)) return;

    const workflow = await tx.getWorkflowForUpdate(event.operationId);
    if (!workflow) {
      // A real system may quarantine orphan events for reconciliation.
      await tx.markProcessed(event.messageId);
      return;
    }

    if (workflow.status === "reserving_seat") {
      await tx.saveWorkflow({
        ...workflow,
        status: "authorizing_payment",
        reservationId: event.reservationId,
        version: workflow.version + 1,
      });
      await tx.appendOutbox({
        type: "AuthorizePayment",
        operationId: workflow.operationId,
        idempotencyKey: `authorize-payment:${workflow.operationId}`,
      });
    }

    // Inbox and state/outbox commit together.
    await tx.markProcessed(event.messageId);
  });
}
~~~

This is **illustrative pseudocode** and needs branches for out-of-order, orphan, and late events according to the actual state machine. The core point: writing workflow state, writing outbox commands, and marking the inbox must share the same local transaction. If commit fails, the message can be reprocessed.

## 8. Transactional Outbox: Persist Intent First, Send Afterward

The outbox resolves the failure window between **writing local data** and **sending a message**:

~~~text
Local transaction:
  UPDATE workflow SET status = 'pending_reservation'
  INSERT outbox(ReserveSeatRequested)
  COMMIT

Background relay:
  SELECT unsent outbox
  publish ReserveSeatRequested
  mark as published
~~~

If the transaction rolls back, there is no new workflow and no outbox command. If commit succeeds but the relay crashes before publishing, the outbox record remains for retry. If publishing succeeds but the relay crashes before marking, the message may be published again; consumers must be idempotent.

~~~mermaid
sequenceDiagram
    participant UC as Use case
    participant DB as Local DB + Outbox
    participant Relay as Outbox relay
    participant Bus as Message broker
    UC->>DB: BEGIN
    UC->>DB: UPDATE workflow
    UC->>DB: INSERT outbox command
    UC->>DB: COMMIT
    Relay->>DB: Read pending outbox
    Relay->>Bus: Publish message
    Bus-->>Relay: Ack
    Relay->>DB: Mark published
    Note over Relay,Bus: Crash after publish before mark<br/>can produce duplicate message
~~~

**An outbox does not create exactly-once delivery.** It guarantees that the intent to send is stored durably alongside local changes. The system still needs stable message IDs, consumer inbox/dedup, retries, and backlog monitoring.

### 8.1. The Outbox Is Not Where Compensation Decisions Are Made

The outbox only stores commands/events to be sent. It does not decide when to refund, release a seat, or cancel an enrollment. **The workflow state machine** decides the next step; the outbox turns that decision into a durable message for an adapter/worker to execute.

## 9. Placing Workflows and Ports into Clean Architecture

A structure you can use:

~~~text
src/
  enrollment/
    domain/
      enrollment-workflow.ts
      workflow-policy.ts
    application/
      start-enrollment.ts
      handle-seat-event.ts
      handle-payment-event.ts
      ports/
        workflow-unit-of-work.ts
        payment-commands.ts
        seat-commands.ts
  adapters/
    persistence/
      sql-workflow-unit-of-work.ts
      sql-outbox.ts
      sql-inbox.ts
    messaging/
      outbox-relay.ts
      seat-event-consumer.ts
      payment-event-consumer.ts
    external/
      payment-provider-adapter.ts
      seat-service-adapter.ts
  bootstrap/
    composition-root.ts
~~~

**Domain** describes valid states and transitions. **Application** orchestrates use cases and owns ports. **Persistence adapters** implement local transactions, outbox/inbox. **External adapters** translate internal contracts into payment/seat provider requests. **Composition root** wires all implementations.

### 9.1. Keeping HTTP and Provider SDKs Out of the Domain

Ports can describe capabilities in business terms:

~~~ts
export interface PaymentOperations {
  authorize(input: {
    operationId: string;
    amountMinor: string;
    currency: string;
    idempotencyKey: string;
  }): Promise<"authorized" | "declined" | "unknown">;

  capture(input: {
    operationId: string;
    authorizationId: string;
    idempotencyKey: string;
  }): Promise<"captured" | "declined" | "unknown">;

  voidAuthorization(input: {
    authorizationId: string;
    idempotencyKey: string;
  }): Promise<"voided" | "already_voided" | "unknown">;
}

export interface SeatOperations {
  reserve(input: {
    operationId: string;
    courseId: string;
    learnerId: string;
    idempotencyKey: string;
  }): Promise<"reserved" | "unavailable" | "unknown">;

  release(input: {
    reservationId: string;
    idempotencyKey: string;
  }): Promise<"released" | "already_released" | "unknown">;
}
~~~

These are **application ports** for workers/adapters, not necessarily called directly from domain entities. The `unknown` value is intentional: timeouts or indeterminate outcomes must not be folded into `declined`. Adapters are responsible for translating network errors, responses, and provider statuses into this contract.

If the business requires refunding after capture, declare a separate `refundCapturedPayment` with amount, currency, capture ID, and idempotency key; do not rename `voidAuthorization` to "rollback payment." Refund has its own lifecycle and outcomes.

## 10. Workers Call External Services Outside Local Transactions

A worker reads commands from the outbox and calls the provider. Do not hold a database transaction open while waiting on the network:

~~~ts
interface PaymentProvider {
  capture(input: {
    paymentReference: string;
    idempotencyKey: string;
  }): Promise<
    | { kind: "captured"; captureId: string }
    | { kind: "declined"; reasonCode: string }
    | { kind: "unknown" }
  >;
}

interface PaymentResultRecorder {
  recordCaptureResult(input: {
    operationId: string;
    idempotencyKey: string;
    result:
      | { kind: "captured"; captureId: string }
      | { kind: "declined"; reasonCode: string }
      | { kind: "unknown" };
  }): Promise<void>;
}

async function handleCaptureCommand(
  command: {
    operationId: string;
    paymentReference: string;
    idempotencyKey: string;
  },
  provider: PaymentProvider,
  recorder: PaymentResultRecorder,
): Promise<void> {
  // Call remote API outside Enrollment Service's DB transaction.
  const result = await provider.capture({
    paymentReference: command.paymentReference,
    idempotencyKey: command.idempotencyKey,
  });

  // Record the outcome and next event/command in a local transaction.
  await recorder.recordCaptureResult({
    operationId: command.operationId,
    idempotencyKey: command.idempotencyKey,
    result,
  });
}
~~~

If the provider captures successfully but `recordCaptureResult` fails, the command can be reprocessed. **The same idempotency key** enables the provider to return the result of the same operation or prevent a second capture if the provider honors its contract. If the provider lacks support, a query API by reference and a reconciliation process are required before issuing a new command.

### 10.1. Classifying Remote Outcomes

| Outcome | Meaning | Reaction |
| --- | --- | --- |
| `captured` | Evidence of successful capture | Record outcome, advance workflow per state machine |
| `declined` | Provider confirmed capture did not execute | Handle decline branch and required compensation |
| `unknown` | Timeout, unclear response, or provider indeterminate | Keep waiting state, query/retry with the same key |

Do not use a blanket `catch { return "declined"; }` for all exceptions. DNS errors, timeouts, 5xx errors, and business declines have different meanings.

## 11. Payment: Authorize, Capture, Void, and Refund Are Not the Same

Payments typically involve multiple steps:

- **Authorize:** provider verifies and may place a hold on limit/funds, without necessarily settling final transfer.
- **Capture:** requests collecting the authorized funds; depending on the payment method, this may be the actual debit step.
- **Void authorization:** cancels an uncaptured authorization or cancels the remaining voidable portion per provider policy.
- **Refund:** requests returning already-captured funds; may be slow, incur fees, and does not erase capture history.

~~~mermaid
stateDiagram-v2
  [*] --> NotStarted
  NotStarted --> Authorized: authorize succeeded
  NotStarted --> Declined: authorize declined
  Authorized --> Captured: capture succeeded
  Authorized --> Voided: void succeeded
  Captured --> RefundPending: refund requested
  RefundPending --> Refunded: provider confirmed
  RefundPending --> RefundNeedsReview: timeout/declined/unknown
  Authorized --> AuthorizationUnknown: authorize outcome unknown
  Captured --> CaptureNeedsReconciliation: capture response unknown
~~~

If capture succeeds but enrollment cannot complete per policy, refund is **a new transaction**. The learner can see that funds are pending refund, and should not be told the money is back in their account before the provider confirms it.

### 11.1. Never Compensate a Payment Whose Outcome Is Unknown

If capture times out, it is unknown whether funds were collected. Sending a refund immediately may fail because no capture exists; sending another capture with a new key may charge twice. The right workflow is:

1. Keep the workflow in `needs_reconciliation` or an equivalent payment state.
2. Query the provider using the payment/capture reference and idempotency key.
3. If the provider confirms captured, record the result and then proceed or refund per policy.
4. If the provider confirms not captured/declined, take the decline branch or void the authorization.
5. If still indeterminate after the deadline, route to a manual processing/reconciliation queue.

## 12. Email, Notifications, and Non-Recallable Side Effects

Confirmation emails should be triggered **after the Enrollment `confirmed` state has committed**, typically via an `EnrollmentConfirmed` outbox event. The notification worker can retry if the provider fails transiently.

However:

- If an email is sent and the worker crashes before marking the message processed, the email may be sent again.
- If an email sends successfully and the workflow must later cancel due to a late failure, the old email cannot be recalled.
- A correction/cancellation email can be sent and logged, but that is **a new notification**, not an email rollback.
- Do not send an "enrollment confirmed" email while status is still `pending_capture` or `needs_reconciliation`.

If the notification provider supports idempotency, use a stable notification key. If not, accept or mitigate duplicate risk by design, such as recording delivery attempts, using template/message IDs, checking delivery status, and crafting notifications tolerant of redelivery.

## 13. Failure Windows to Design For

| Failure Window | Possible Resulting State | Safe Reaction |
| --- | --- | --- |
| Local DB commit fails before sending command | No committed workflow/outbox | Retry creating operation with idempotency key |
| Outbox relay publishes successfully then crashes before marking | Message may be redelivered | Consumer inbox / idempotent handler |
| Inventory reserve succeeds but response is lost | Seat may already be held | Retry with same reservation key or query reservation |
| Payment authorize succeeds but event not recorded | Authorization may exist | Query/retry with same payment operation ID |
| Payment capture succeeds, local DB not updated | Funds may be captured, workflow still pending | Reconcile by provider reference; do not capture with a new key |
| Compensation release seat times out | Unknown whether seat is freed | Stay compensating, retry/query with same reservation ID |
| Refund requested but not completed | Funds may be refund-pending | Do not mark refunded before provider confirms |
| Email sent successfully but ack lost | Email may have been sent | Retry/dedup if supported; accept correction notice if needed |
| Late event arrives after workflow changed state | External effect may have occurred late | Check operation/version; late-result and compensation branch |
| Worker stopped for several hours | Outbox/backlog grows | Alerting, bounded retries, and operational procedures |

### 13.1. Late Success Must Be Handled Explicitly

A dangerous case: payment capture times out so the workflow starts compensation, but later the provider emits a successful `PaymentCaptured` event. If the handler ignores it because the workflow is `cancelled`, the system may keep the money without an enrollment; if it blindly confirms enrollment, it may use an expired reservation.

Persist **operation ID, step ID, provider reference, and version/state transitions**. When a late success arrives:

- Verify whether the reservation is still valid and whether the workflow can continue.
- If it can continue, perform forward recovery and record the state explicitly.
- If it cannot continue, create the corresponding refund/compensation.
- If outcomes conflict or cannot be verified, transition to `needs_reconciliation` and emit an alert.

Do not let late events silently mutate the state machine.

## 14. Testing Compensation and Recovery

Unit tests with fakes can verify that the state machine chooses the right actions; integration tests must verify that adapters and services implement idempotency/transactions properly. No single fake proves an external provider has exactly-once semantics.

### 14.1. Testing Next-Step Selection Policy

Pure TypeScript example:

~~~ts
type WorkflowStatus =
  | "reserving_seat"
  | "authorizing_payment"
  | "capturing_payment"
  | "voiding_authorization"
  | "releasing_seat"
  | "confirmed"
  | "cancelled"
  | "needs_reconciliation";

type WorkflowEvent =
  | { type: "SeatReserved"; reservationId: string }
  | { type: "SeatRejected" }
  | { type: "AuthorizationApproved"; authorizationId: string }
  | { type: "AuthorizationDeclined" }
  | { type: "CaptureSucceeded"; captureId: string }
  | { type: "CaptureDeclined" }
  | { type: "RemoteOutcomeUnknown" }
  | { type: "AuthorizationVoided" }
  | { type: "SeatReleased" };

type WorkflowAction =
  | { type: "AuthorizePayment" }
  | { type: "CapturePayment" }
  | { type: "VoidAuthorization" }
  | { type: "ReleaseSeat" }
  | { type: "PublishEnrollmentConfirmed" }
  | { type: "PublishEnrollmentCancelled" }
  | { type: "ReconcileRemoteOperation" };

type Transition = {
  status: WorkflowStatus;
  actions: readonly WorkflowAction[];
};

function transition(
  current: WorkflowStatus,
  event: WorkflowEvent,
): Transition {
  if (event.type === "RemoteOutcomeUnknown") {
    const remoteStepIsInFlight =
      current === "reserving_seat" ||
      current === "authorizing_payment" ||
      current === "capturing_payment" ||
      current === "voiding_authorization" ||
      current === "releasing_seat";
    if (!remoteStepIsInFlight) {
      throw new Error("UNEXPECTED_UNKNOWN_REMOTE_OUTCOME");
    }
    return {
      status: "needs_reconciliation",
      actions: [{ type: "ReconcileRemoteOperation" }],
    };
  }

  if (current === "reserving_seat" && event.type === "SeatReserved") {
    return {
      status: "authorizing_payment",
      actions: [{ type: "AuthorizePayment" }],
    };
  }
  if (current === "reserving_seat" && event.type === "SeatRejected") {
    return {
      status: "cancelled",
      actions: [{ type: "PublishEnrollmentCancelled" }],
    };
  }
  if (
    current === "authorizing_payment" &&
    event.type === "AuthorizationApproved"
  ) {
    return {
      status: "capturing_payment",
      actions: [{ type: "CapturePayment" }],
    };
  }
  if (
    current === "authorizing_payment" &&
    event.type === "AuthorizationDeclined"
  ) {
    return {
      status: "releasing_seat",
      actions: [{ type: "ReleaseSeat" }],
    };
  }
  if (
    current === "capturing_payment" &&
    event.type === "CaptureSucceeded"
  ) {
    return {
      status: "confirmed",
      actions: [{ type: "PublishEnrollmentConfirmed" }],
    };
  }
  if (
    current === "capturing_payment" &&
    event.type === "CaptureDeclined"
  ) {
    return {
      status: "voiding_authorization",
      actions: [{ type: "VoidAuthorization" }],
    };
  }
  if (
    current === "voiding_authorization" &&
    event.type === "AuthorizationVoided"
  ) {
    return {
      status: "releasing_seat",
      actions: [{ type: "ReleaseSeat" }],
    };
  }
  if (current === "releasing_seat" && event.type === "SeatReleased") {
    return {
      status: "cancelled",
      actions: [{ type: "PublishEnrollmentCancelled" }],
    };
  }

  // Events invalid for the current state must be handled explicitly,
  // not silently forced into another workflow state.
  throw new Error("INVALID_WORKFLOW_TRANSITION");
}
~~~

This is an **illustrative state machine slice**, not covering late success, post-capture refunds, duplicate events, or all compensation failures. A real system needs to define full transitions, versions, timeouts, and reconciliation branches.

### 14.2. State Machine Unit Tests

~~~ts
import { describe, expect, it } from "vitest";

describe("workflow compensation decisions", () => {
  it("releases seat when payment authorization is declined", () => {
    expect(transition("authorizing_payment", {
      type: "AuthorizationDeclined",
    })).toEqual({
      status: "releasing_seat",
      actions: [{ type: "ReleaseSeat" }],
    });
  });

  it("voids authorization before releasing seat if capture is declined", () => {
    expect(transition("capturing_payment", {
      type: "CaptureDeclined",
    })).toEqual({
      status: "voiding_authorization",
      actions: [{ type: "VoidAuthorization" }],
    });
  });

  it("does not treat timeout as decline", () => {
    expect(transition("capturing_payment", {
      type: "RemoteOutcomeUnknown",
    })).toEqual({
      status: "needs_reconciliation",
      actions: [{ type: "ReconcileRemoteOperation" }],
    });
  });

  it("rejects event invalid for current state", () => {
    expect(() => transition("confirmed", {
      type: "AuthorizationDeclined",
    })).toThrow("INVALID_WORKFLOW_TRANSITION");
  });
});
~~~

### 14.3. Integration Tests and Failure Injection

In a test environment with a database and controllable simulated services, verify:

1. DB commits workflow/outbox then relay crashes before publish; after restart, the command is still dispatched.
2. Inventory reserved the seat but response was lost; retrying with the same key returns the same reservation without deducting another seat.
3. Payment capture succeeds but Enrollment DB fails to write; retry/reconcile does not capture a second time.
4. Payment explicitly declines; seat release is requested and the workflow becomes `cancelled` only after release confirmation.
5. Void authorization times out; workflow remains `compensating/needs_reconciliation` without pretending void succeeded.
6. Consumer receives the same message twice; inbox/unique key prevents duplicate local processing.
7. `PaymentCaptured` arrives late after the cancel branch; workflow enters the defined refund/reconcile branch.
8. Email sends successfully but ack is lost; retry does not send wrong-state notifications, and duplicate behavior is observed/controlled.

Tests must verify **state at each service owner**, not only the orchestrator API response. A 500 response does not tell you whether payment was captured or the reservation was released.

## 15. Observing and Operating the Workflow

A saga can live for minutes or days, so logging a single exception line is insufficient. Store and observe:

- `operationId` / saga ID across services.
- IDs for reservation, authorization, capture, refund, messages, and idempotency keys.
- Current state, version, transition timestamps, and service owner.
- Retry count, last failure, workflow deadline, and time when reconciliation is needed.
- Outbox/inbox backlog, dead-letter messages, pending compensations, and pending refunds.
- Manual interventions, operator, reason, and outcome.

Never log card details, secrets, access tokens, or sensitive personal data. Use provider-issued references/tokens instead of storing raw payment details.

### 15.1. When Is Manual Intervention Needed?

Route the workflow to an operations queue when:

- The provider cannot return a final status after multiple queries.
- Compensation repeatedly fails or has exceeded its SLA deadline.
- Events conflict on operation ID, amount, currency, or reservation.
- A refund is rejected by the provider with no automatic recovery path.
- There are signs that financial state and enrollment state cannot self-reconcile.

The `needs_reconciliation` state must be visible to operations with a handling runbook, not a place to "park and forget" without alerts.

## 16. Common Design Mistakes

| Mistake | Consequence | Better Design |
| --- | --- | --- |
| Calling payment/email inside a DB transaction and thinking rollback undoes it | External effects remain; transaction holds locks long | Commit local state/outbox, execute remote steps after commit |
| Treating timeout as certain failure | May double-capture or double-reserve on retry | Use idempotency keys and reconciliation |
| Generating a new key on every retry | Provider treats it as a new operation | Stable key per operation and step |
| Marking `cancelled` immediately when sending compensation | Compensation may not have succeeded yet | Wait for confirmation or stay in `compensating` |
| Calling refund to "undo" an uncaptured authorization | Wrong payment operation | Use void authorization when provider/policy allows |
| Treating refund as a capture rollback | Funds may settle slowly, incur fees, and have separate state | Track refund lifecycle independently |
| Ignoring late-arriving events | Funds/reservations may have changed in external service | State machine handling late success and reconciliation |
| Letting workers retry all errors forever | System load spikes, permanent errors loop endlessly | Classify transient/permanent/unknown, backoff, and dead-letter |
| Missing outbox/inbox | DB commits but message is lost or duplicate messages apply twice | Transactional outbox, inbox dedup, and idempotent handlers |
| Assuming a saga provides global atomic rollback | Wrong expectations across independent services | Each step is a local transaction; compensation is a business action |
| Sending email before workflow confirms | Users receive false success notifications | Emit notification after appropriate committed state |
| No audit/reconciliation trail | Hard to explain discrepancies in funds and reservations | Store operations/references/versions and track state |

## 17. Process for Designing Rollback and Compensation

When a use case calls multiple services, go step by step:

1. **Write the goal and success states** the user is permitted to observe.
2. **List each effect** and the service owning that data/resource.
3. **Mark whether each effect is locally rollbackable, compensatable, or irreversible.**
4. **Identify failure windows** between request, provider execution, response, local commit, and message delivery.
5. **Design a state machine** with pending, compensating, and `needs_reconciliation` states where needed.
6. **Define stable idempotency keys** per step; consumers need message dedup.
7. **Use outbox/inbox** so send intents are not lost and local messages are not processed twice.
8. **Choose forward recovery or compensation** based on verified outcomes and business policy.
9. **Keep local transactions short**; never wait on HTTP/SMTP/payment providers inside a transaction.
10. **Write failure-injection and integration tests** for crashes, timeouts, duplicates, out-of-order events, compensation failures, and late successes.
11. **Design monitoring and manual operations** for cases that cannot self-recover.

### Review Checklist

- Is rollback expected only for resources genuinely inside which transaction?
- Which external effects could have committed when the caller receives a timeout?
- Does every remote step have a stable operation ID and idempotency key?
- Do compensations have dedicated names and business semantics?
- Do compensation failures/timeouts have waiting states and reconciliation paths?
- Are explicit declines distinguished from unknown outcomes?
- Is the outbox written with local state and do consumers have inbox/idempotency?
- How are duplicate, late, and out-of-order events handled?
- Is external I/O avoided inside lock-holding transactions?
- Do users see `confirmed` only after commitment conditions truly complete?
- Are there integration tests with each service owner or provider sandbox for critical failure windows?

## 18. Practice Scenarios

### Scenario A — Capture Succeeded, Database Write Failed

Payment provider returns capture success, but Enrollment Service loses its DB connection before recording the result. Which step will you retry, which key will you use, and when is reconciliation needed?

**Hint:** keep the same capture idempotency key; query the provider by operation/reference; do not create a new capture with a new key; record/continue only after knowing the result.

### Scenario B — Payment Authorization Succeeded, Capture Declined

The reservation is held and authorization succeeded, but capture was explicitly declined. Determine the compensation order and workflow states before/after each confirmation.

**Hint:** void authorization, wait for confirmation, release reservation, wait for release confirmation, and only then end in `cancelled`. If any step is unknown, move to reconciliation.

### Scenario C — Email Sent, Enrollment Must Cancel

A confirmation email was sent before discovering the reservation was no longer valid. Can the email be rolled back? What information must the user receive and how does the system keep a trail?

**Hint:** cannot recall; send a correction/cancellation notice, record an audit trail, and update state properly.

### Scenario D — Consumer Receives Message Twice

The outbox relay published successfully but crashed before marking. The broker redelivers the message. What mechanisms prevent duplicate seat holds or captures?

**Hint:** message ID, inbox unique constraint, idempotent consumer, and stable provider keys per operation/step.

### Scenario E — Two Services with Separate Databases

Inventory already reserved, Enrollment DB commit fails. Why can local rollback not be called to return the seat? Design an appropriate state and compensation flow.

**Hint:** Inventory owns reservations; send an idempotent release command and track the `compensating` state until confirmed or reconciled.

## 19. Conclusion

**Rollback only cancels uncommitted changes in the transactional resources it controls.** When a business goal spans payment providers, Inventory, message brokers, or email services, effects already accepted by external services cannot be undone by a local `ROLLBACK`. Systems must distinguish retry, forward recovery, compensation, cancellation, and reconciliation.

Clean Architecture lets you model that process with **state machines / domain policies**, **application workflows/sagas**, business-language ports, and outer-ring adapters. Transactional outbox/inbox persists send intents and prevents duplicate local processing at the local boundary; idempotency keys allow safely retrying the same remote operation; compensation creates offsetting business actions when needed. These mechanisms do not automatically grant exactly-once delivery or distributed rollback, so they must be paired with observability, late-event handling, and testing of real failure windows.

A sound recovery design does not promise that all effects vanish on error. It ensures that **true state is known, the next step can be repeated safely, compensation is trackable, and users are never told something succeeded before the business commitment is complete**.
