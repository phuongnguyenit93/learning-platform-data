# Designing Compensating Actions and Tracking Eventually Consistent State

## 1. When a Workflow Cannot Complete in One Transaction

A learner registering for a course may pass through multiple systems: reserving a seat, collecting payment, confirming Enrollment, and sending a receipt. Each system has its own database and transaction. If seat reservation succeeds but payment fails, the application must release the seat. If payment was collected but Enrollment cannot be confirmed, it must issue a refund and release the seat.

A single database transaction cannot be held open across multiple services for several minutes. Instead, the workflow executes **local transactions** and uses **compensating actions (compensation)** to handle failures at later steps. State across systems may be temporarily inconsistent; the goal is to drive the process to a well-defined and observable final outcome.

In **Clean Architecture**, the Application owns workflow orchestration and process state; the Domain defines valid business actions; outbound adapters call payment/seat services and persist state/outbox. The Domain does not call refund APIs or message brokers directly.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish transaction rollback from compensation in a Saga.
2. Design a compensation plan based on steps that have genuinely completed.
3. Durably track workflow state across multiple local transactions.
4. Handle retries, duplicate events, timeouts, and unknown outcomes.
5. Know when to choose compensation, forward recovery, or manual intervention.
6. Expose eventually consistent state without making false promises about atomicity.
7. Test failure paths, compensation, and crash recovery.

## 2. Rollback and Compensation Are Two Different Mechanisms

| | Rollback | Compensation |
| --- | --- | --- |
| Scope | Single local transaction | One or more already-committed transactions |
| Timing | Before the transaction finishes | After one or more steps have succeeded |
| Mechanism | Database restores uncommitted changes | Executes a new business action to undo/mitigate prior effects |
| Atomicity | Guaranteed by the database transaction manager within the transaction | Not globally atomic; can fail and must be retried |
| Example | Writing Enrollment fails, rolling back insert | Payment captured, so create a refund transaction |

Compensation is not a perfect "undo." A captured charge can be returned via a new refund transaction; the original charge history still exists. A sent email cannot be recalled; a correction notice can be sent. A reserved seat can be released, though someone else may book that seat afterward.

Therefore, Saga design must define the **business meaning of compensation**, preconditions, failure modes, and outcomes when full restoration is impossible.

## 3. Example: Course Registration Across Multiple Services

Suppose the workflow consists of:

1. Reserve a seat in the course.
2. Capture tuition payment.
3. Confirm Enrollment in the learning system.
4. Send receipt.

Failure handling plan:

| Failing Step | Already Succeeded | Next Action |
| --- | --- | --- |
| Reserve seat | No prior side effects | Reject registration |
| Capture payment | Seat reserved | Release seat |
| Confirm Enrollment | Seat reserved and payment captured | Refund payment, then release seat |
| Send receipt | Enrollment confirmed | Retry sending receipt; do not cancel registration solely because email failed |

This table represents **business policy**, not a universal technical rule for all systems. For instance, if the product allows charging first and confirming later, forward recovery may be chosen instead of a refund. Decide based on user contracts, legal obligations, and dependent service capabilities.

### 3.1. Success Flow and Compensation Flow

~~~mermaid
flowchart TD
  A["Start Saga"] --> B["Reserve seat"]
  B -->|Succeeded| C["Capture payment"]
  B -->|Failed| R["REJECTED"]
  C -->|Succeeded| D["Confirm Enrollment"]
  C -->|Failed| X["Release seat"]
  D -->|Succeeded| E["COMPLETED"]
  D -->|Failed| F["Refund payment"]
  F -->|Succeeded| X
  F -->|Failed / retries exhausted| M["REQUIRES_ATTENTION"]
  X -->|Succeeded| G["COMPENSATED"]
  X -->|Failed / retries exhausted| M
  E --> H["Send receipt with separate retry"]
~~~

Sending the receipt is a post-processing task. If it fails, Enrollment can still remain in COMPLETED; notification status is tracked separately. Do not reverse a valid transaction just because a non-essential side effect failed.

## 4. Saga and Its Place in Clean Architecture

A **Saga** is a sequence of local transactions in which each step has an outcome and a continuation/compensation policy. There are two common coordination styles:

- **Orchestration:** a Process Manager/Saga Coordinator holds state and issues commands for each step.
- **Choreography:** participants react to each other's events; no central coordinator directs every step.

For workflows with multiple compensation branches, timeouts, and visible status, orchestration is usually easier to observe. Choreography fits simple flows with few branches; when multiple subscribers emit additional events on their own, causal relationships can become hard to trace.

~~~mermaid
flowchart TB
  IN["HTTP / CLI / Message Adapter"]
  UC["Application Use Case"]
  SM["Registration Saga / Process Manager"]
  STORE["Workflow State + Inbox + Outbox"]
  WORKER["Command Dispatcher"]
  SEAT["Seat Service Adapter"]
  PAY["Payment Service Adapter"]
  ENR["Enrollment Repository"]
  IN --> UC
  UC --> SM
  SM --> STORE
  STORE --> WORKER
  WORKER --> SEAT
  WORKER --> PAY
  WORKER --> ENR
  SEAT --> STORE
  PAY --> STORE
  ENR --> STORE
~~~

The Application defines ports and state transitions. Adapters implement persistence, brokers, schedulers, and API clients. Every external service is called exclusively through interfaces owned by the inner layers.

## 5. Durable Workflow State Model

Do not keep Saga progress solely in request or worker memory. Processes can restart, messages can be redelivered, and workflows can span hours. Persist enough state to resume from the last committed point.

~~~ts
// src/application/registration-saga-state.ts
export type SagaStatus =
  | "RUNNING"
  | "COMPENSATING"
  | "COMPLETED"
  | "REJECTED"
  | "COMPENSATED"
  | "REQUIRES_ATTENTION";

export type StepStatus =
  | "PENDING"
  | "SUCCEEDED"
  | "FAILED"
  | "UNKNOWN"
  | "COMPENSATED";

export type StepRecord = Readonly<{
  status: StepStatus;
  attempts: number;
  idempotencyKey: string;
  externalReference?: string;
  lastErrorCode?: string;
  nextRetryAt?: string;
  updatedAt: string;
}>;

export type RegistrationSagaState = Readonly<{
  sagaId: string;
  enrollmentId: string;
  tenantId: string;
  status: SagaStatus;
  version: number;
  reserveSeat: StepRecord;
  capturePayment: StepRecord;
  confirmEnrollment: StepRecord;
  refundPayment: StepRecord;
  releaseSeat: StepRecord;
  failureCode?: string;
  createdAt: string;
  updatedAt: string;
}>;
~~~

Version supports optimistic concurrency. Attempts, externalReference, and lastErrorCode help workers resume/reconcile and operations investigate. Not every project needs these exact fields; choose based on recoverability and audit requirements.

### 5.1. Meaning of Each Status

| Status | Meaning |
| --- | --- |
| RUNNING | Forward steps are in progress |
| COMPENSATING | Original goal cannot continue; executing compensating actions |
| COMPLETED | Primary business outcome has succeeded |
| REJECTED | Rejected before any side effects requiring compensation occurred |
| COMPENSATED | Side effects requiring compensation have been handled per policy |
| REQUIRES_ATTENTION | Automatic recovery exhausted limits or human decision is required |

Do not use a single boolean success flag to represent the entire workflow. COMPENSATED does not mean registration succeeded; it means the system handled the effects of a failed workflow. If a refund is still pending at the provider, the workflow stays in COMPENSATING rather than being marked COMPENSATED.

## 6. Determining Compensation Based on Completed Steps

When confirming Enrollment definitively fails, the Saga knows:

- The seat has been reserved.
- Payment has been captured.
- Enrollment has not been confirmed.

Therefore, the compensation plan is **refund first, release seat second**. If the refund has not succeeded yet, you should not release the seat and report the workflow as fully compensated; policy may require holding the seat for a period or escalating to manual handling.

~~~ts
// src/application/registration-saga-transitions.ts
import type { RegistrationSagaState } from "./registration-saga-state";

export type SagaCommand =
  | { type: "REFUND_PAYMENT"; sagaId: string; idempotencyKey: string }
  | { type: "RELEASE_SEAT"; sagaId: string; idempotencyKey: string };

export type Transition = Readonly<{
  state: RegistrationSagaState;
  commands: readonly SagaCommand[];
}>;

export function onEnrollmentConfirmationFailed(
  state: RegistrationSagaState,
  reason: string,
  now: string,
): Transition {
  if (
    state.status !== "RUNNING" ||
    state.confirmEnrollment.status !== "FAILED" ||
    state.capturePayment.status !== "SUCCEEDED" ||
    state.reserveSeat.status !== "SUCCEEDED"
  ) {
    return { state, commands: [] };
  }

  const next: RegistrationSagaState = {
    ...state,
    status: "COMPENSATING",
    failureCode: reason,
    refundPayment: {
      ...state.refundPayment,
      status: "PENDING",
      updatedAt: now,
    },
    version: state.version + 1,
    updatedAt: now,
  };

  return {
    state: next,
    commands: [{
      type: "REFUND_PAYMENT",
      sagaId: state.sagaId,
      idempotencyKey: state.refundPayment.idempotencyKey,
    }],
  };
}

export function onRefundSucceeded(
  state: RegistrationSagaState,
  now: string,
): Transition {
  if (
    state.status !== "COMPENSATING" ||
    state.reserveSeat.status !== "SUCCEEDED" ||
    state.capturePayment.status !== "SUCCEEDED" ||
    state.confirmEnrollment.status !== "FAILED" ||
    state.refundPayment.status !== "PENDING"
  ) {
    return { state, commands: [] };
  }

  const next: RegistrationSagaState = {
    ...state,
    refundPayment: {
      ...state.refundPayment,
      status: "SUCCEEDED",
      updatedAt: now,
    },
    releaseSeat: {
      ...state.releaseSeat,
      status: "PENDING",
      updatedAt: now,
    },
    version: state.version + 1,
    updatedAt: now,
  };

  return {
    state: next,
    commands: [{
      type: "RELEASE_SEAT",
      sagaId: state.sagaId,
      idempotencyKey: state.releaseSeat.idempotencyKey,
    }],
  };
}

export function onReleaseSeatSucceeded(
  state: RegistrationSagaState,
  now: string,
): Transition {
  if (
    state.status !== "COMPENSATING" ||
    state.refundPayment.status !== "SUCCEEDED" ||
    state.releaseSeat.status !== "PENDING"
  ) {
    return { state, commands: [] };
  }

  return {
    state: {
      ...state,
      status: "COMPENSATED",
      releaseSeat: {
        ...state.releaseSeat,
        status: "COMPENSATED",
        updatedAt: now,
      },
      version: state.version + 1,
      updatedAt: now,
    },
    commands: [],
  };
}
~~~

This snippet illustrates pure transitions; time is passed in for testability and can come from the Application's Clock. In production, state transitions must check version/step correlation when persisting. Handlers emit the next command only when the current state matches. Stale or out-of-order messages must never arbitrarily move the workflow backward.

After releasing the seat succeeds, the next transition marks releaseSeat = COMPENSATED and status = COMPENSATED. If releasing fails transiently, stay in COMPENSATING, increment attempts, and schedule a retry.

Each compensation attempt should store attempts, error code, and nextRetryAt. Use exponential backoff with jitter and a business deadline; do not retry forever. When retries are exhausted or the deadline passes, transition to REQUIRES_ATTENTION, preserve the failing step, and create an alert/case for staff. Staff follow-up must be an audited action; close the Saga only after reconciling real state at the provider and internal systems.

## 7. Compensation Must Be Idempotent

Compensating commands may be delivered multiple times due to timeouts, crashes, or broker redelivery. Each operation needs a stable idempotency key, for example:

- saga-123:reserve-seat
- saga-123:capture-payment
- saga-123:refund-payment
- saga-123:release-seat

Never generate a new idempotency key for each retry of the same operation. Payment providers and seat services must store results by key or expose a lookup API so repeated calls do not create duplicate refunds/releases.

### 7.1. Compensation Is a New Business Action

| Forward Action | Possible Compensation | Limitation |
| --- | --- | --- |
| Reserve seat | Release seat | Seat may have expired or been reallocated |
| Capture payment | Refund payment | Refund may be pending, fail, or require bank processing |
| Create Enrollment | Cancel Enrollment | May require preserving history rather than deleting records |
| Send email | Cannot recall email | Send correction notice if needed |
| Grant access | Revoke access | User may have already accessed data before revocation |

Do not assume every step has an inverse operation. For irreversible actions, choose one of these approaches:

- **Forward recovery:** continue completing the process along another valid path.
- **Compensating communication:** send a correction notice or instructions.
- **Manual intervention:** create a task for staff to resolve.
- **Business acceptance:** record the irreversible effect and apply published policy.

## 8. Handling Timeouts and Unknown Outcomes

A timeout does not mean an operation failed. Suppose a worker calls the payment provider to capture funds, the provider succeeds, but the response is lost. If the Saga treats the timeout as a failure and sends a refund, it may refund a charge that internal state has not recorded; if it retries capture with a new key, it may charge twice.

Safe procedure:

1. Call the provider with a stable idempotency key.
2. On timeout, mark the step as UNKNOWN; do not treat it as FAILED yet.
3. Query the provider by idempotency key or external reference.
4. If the provider confirms success, record SUCCEEDED and continue.
5. If the provider confirms it was never executed, retry with the same key per policy.
6. If still undetermined, keep the workflow waiting or move to REQUIRES_ATTENTION; never guess the outcome.

Especially for compensation, query the outcome before resending if the provider does not guarantee idempotency. A refund that succeeded with a lost response must never turn into a second refund.

## 9. Persisting State and Commands in the Same Local Transaction

A transition often both updates workflow state and needs to emit the next command. If state updates succeed but the process crashes before publishing the command, the Saga gets stuck. If the command publishes before saving state, a worker may process the command before the Saga has recorded that step.

Write **workflow state + outbox command + inbox receipt** in the same local transaction:

~~~mermaid
sequenceDiagram
  participant B as Broker
  participant H as Result Handler
  participant DB as Local Database
  participant O as Outbox Dispatcher
  B->>H: PaymentRefunded(eventId)
  H->>DB: Begin transaction
  H->>DB: Check inbox / deduplicate
  H->>DB: Update Saga state
  H->>DB: Insert ReleaseSeat command into outbox
  H->>DB: Record inbox eventId
  H->>DB: Commit
  O->>DB: Claim pending command
  O->>B: Publish ReleaseSeat
~~~

Steps:

1. Check whether eventId has already been processed.
2. Load Saga state and verify current step/version.
3. Compute transition and next command.
4. Save state with optimistic concurrency.
5. Write command to outbox and inbox receipt in the same transaction.
6. Commit; dispatcher delivers command with at-least-once semantics.

If the transaction rolls back, the state transition, inbox receipt, and command are all uncommitted. If publishing repeats, the worker receives the same command ID/idempotency key and handles it safely.

Inbox checks must prevent race conditions. Two workers might simultaneously read that an event does not exist and both process it. Use a unique constraint on (consumerId, eventId) and an atomic insert/claim inside the transaction; if the insert conflicts, treat the event as a duplicate. Do not perform check-then-insert outside a transaction.

When saving state, use compare-and-swap by version. If the expected version no longer matches, roll back the transaction, reload fresh state, and re-evaluate the event; never overwrite another worker's transition.

## 10. Tracking Eventually Consistent State

Users and operations staff need to know where a workflow stands. Do not merely return HTTP 202 and leave clients guessing. Expose a meaningful status updated from durable state.

~~~ts
export type RegistrationProgress = Readonly<{
  sagaId: string;
  enrollmentId: string;
  status:
    | "PROCESSING"
    | "COMPLETED"
    | "REJECTED"
    | "COMPENSATING"
    | "COMPENSATED"
    | "REQUIRES_ATTENTION";
  currentStep?: string;
  lastUpdatedAt: string;
  nextRetryAt?: string;
  publicMessageCode: string;
}>;
~~~

Mapping internal states to public statuses:

| Internal Status | Shown to User | Action |
| --- | --- | --- |
| RUNNING | Processing registration | Can refresh status |
| COMPLETED | Registration succeeded | Display Enrollment |
| REJECTED | Unable to register | Show safe business reason |
| COMPENSATING | Processing related transactions | Do not ask user to resubmit command |
| COMPENSATED | Registration incomplete; compensating steps handled | Show result and guidance |
| REQUIRES_ATTENTION | Support intervention required | Provide reference code |

currentStep, internal error codes, provider references, and retry details may be sensitive; public APIs should return only approved fields. Operations staff can have a dedicated projection with diagnostic and audit information.

### 10.1. Eventual Consistency Does Not Mean Immediate Consistency

While the Saga is running, the Seat Service may have reserved a seat while the Enrollment Service has not yet confirmed. This intermediate state is acceptable if the business has clearly defined:

- Which intermediate states are allowed to exist?
- How long is each reservation TTL?
- How long will the user see "processing"?
- When does the workflow retry, compensate, or escalate to staff?
- What conditions permit publishing COMPLETED or COMPENSATED?

Do not return "success" merely because a command was sent. Only announce COMPLETED when the final business step has been confirmed and state has committed.

Eventual consistency does not happen automatically just by using a Saga. It depends on messages being redelivered, providers supporting lookup/idempotency, compensation completing or having manual intervention procedures, and invariants holding throughout the wait window. Clearly state time limits and outcomes if a dependency never recovers.

### 10.2. Monitoring and Alerting

Track these metrics:

- Saga counts by status and workflow age.
- Retried step counts, failed compensation counts, and REQUIRES_ATTENTION workflows.
- Pending outbox age and latency from event to transition.
- Timeout/unknown outcome rate per dependency.
- Average duration from start to COMPLETED/COMPENSATED.

Each operational log/event should carry sagaId, correlationId, step, attempt, and a standardized error code. Never log tokens, sensitive payment data, or full personal payloads.

## 11. When to Compensate vs. When to Forward Recover?

| Scenario | Usually Appropriate Direction |
| --- | --- |
| Payment fails after reserving seat | Release seat |
| Enrollment confirmation fails after capture | Refund then release seat, per policy |
| Email provider transiently fails after Enrollment completes | Retry email separately |
| Refund provider times out with unknown outcome | Reconcile by idempotency key first |
| Refund is permanently rejected | REQUIRES_ATTENTION and manual handling/forward recovery |
| An irreversible step has occurred | Evaluate compensating communication or business recovery |

Compensation is not the default reaction to every technical failure. If a dependency is temporarily down but state can still safely proceed, retry/forward recovery may be more appropriate. Conversely, if business preconditions can no longer be met, continuing forward steps can amplify unwanted side effects.

## 12. Testing Sagas and Compensation

Tests must cover the happy path, failures at every step, duplicate deliveries, timeouts with unknown outcomes, and failures inside compensation itself.

| Test Type | What to Verify |
| --- | --- |
| State transition unit | Each valid event produces the right state/commands; out-of-state events create no side effects |
| Compensation unit | Only completed steps are compensated, and in the right order |
| Idempotency test | Retried commands do not capture/refund/release twice |
| Workflow integration | State and outbox commands commit together or roll back together |
| Recovery test | Restarting worker resumes from persisted state |
| Unknown outcome test | Timeouts lead to reconciliation rather than assuming failure |
| Operational test | Exhausted retries move cleanly to REQUIRES_ATTENTION with audit |

### 12.1. Unit Test: Refund First, Release Seat Second

~~~ts
import { it, expect } from "vitest";
import {
  onEnrollmentConfirmationFailed,
  onRefundSucceeded,
  onReleaseSeatSucceeded,
} from "../src/application/registration-saga-transitions";
import type {
  RegistrationSagaState,
  SagaStatus,
  StepRecord,
  StepStatus,
} from "../src/application/registration-saga-state";

function makeSagaState(overrides: {
  status?: SagaStatus;
  reserveSeat?: StepStatus;
  capturePayment?: StepStatus;
  confirmEnrollment?: StepStatus;
  refundPayment?: StepStatus;
  releaseSeat?: StepStatus;
} = {}): RegistrationSagaState {
  const now = "2026-12-10T10:00:00.000Z";
  const step = (name: string, status: StepStatus = "PENDING"): StepRecord => ({
    status,
    attempts: status === "SUCCEEDED" ? 1 : 0,
    idempotencyKey: "saga-123:" + name,
    updatedAt: now,
  });
  return {
    sagaId: "saga-123",
    enrollmentId: "enr-123",
    tenantId: "school-1",
    status: overrides.status ?? "RUNNING",
    version: 4,
    reserveSeat: step("reserve-seat", overrides.reserveSeat ?? "PENDING"),
    capturePayment: step("capture-payment", overrides.capturePayment ?? "PENDING"),
    confirmEnrollment: step("confirm-enrollment", overrides.confirmEnrollment ?? "PENDING"),
    refundPayment: step("refund-payment", overrides.refundPayment ?? "PENDING"),
    releaseSeat: step("release-seat", overrides.releaseSeat ?? "PENDING"),
    createdAt: now,
    updatedAt: now,
  };
}

it("requests refund before releasing seat", () => {
  const state = makeSagaState({
    status: "RUNNING",
    reserveSeat: "SUCCEEDED",
    capturePayment: "SUCCEEDED",
    confirmEnrollment: "FAILED",
  });

  const first = onEnrollmentConfirmationFailed(
    state,
    "ENROLLMENT_CONFIRMATION_FAILED",
    "2026-12-10T10:00:00.000Z",
  );

  expect(first.state.status).toBe("COMPENSATING");
  expect(first.commands.map((command) => command.type))
    .toEqual(["REFUND_PAYMENT"]);

  const second = onRefundSucceeded(
    first.state,
    "2026-12-10T10:01:00.000Z",
  );
  expect(second.state.refundPayment.status).toBe("SUCCEEDED");
  expect(second.commands.map((command) => command.type))
    .toEqual(["RELEASE_SEAT"]);
});
~~~

makeSagaState is a test fixture creating StepRecords with fixed idempotency keys. This test verifies transition ordering; additional tests are needed for invalid states, duplicate results, and seat release failure.

### 12.2. Unit Test: Duplicate Result Emits No New Commands

~~~ts
it("does not re-emit compensation when refund already succeeded", () => {
  const state = makeSagaState({
    status: "COMPENSATING",
    reserveSeat: "SUCCEEDED",
    capturePayment: "SUCCEEDED",
    confirmEnrollment: "FAILED",
    refundPayment: "SUCCEEDED",
  });

  const result = onRefundSucceeded(state, "2026-12-10T10:01:00.000Z");
  expect(result.commands).toEqual([]);
  expect(result.state).toBe(state);
});

it("marks COMPENSATED only after both refund and seat release succeed", () => {
  const state = makeSagaState({
    status: "COMPENSATING",
    reserveSeat: "SUCCEEDED",
    capturePayment: "SUCCEEDED",
    confirmEnrollment: "FAILED",
    refundPayment: "SUCCEEDED",
    releaseSeat: "PENDING",
  });

  const result = onReleaseSeatSucceeded(
    state,
    "2026-12-10T10:02:00.000Z",
  );
  expect(result.state.status).toBe("COMPENSATED");
  expect(result.state.releaseSeat.status).toBe("COMPENSATED");
  expect(result.commands).toEqual([]);
});
~~~

In implementation, handlers should deduplicate by eventId in the inbox and check step state. Checking state acts as an extra safeguard if the same outcome arrives under a different messageId.

### 12.3. Integration Test: Atomic State and Outbox

With a real database:

1. Start a transaction handling PaymentRefunded.
2. Update refundPayment to SUCCEEDED.
3. Write the ReleaseSeat command to the outbox.
4. Intentionally cause the inbox insert step to fail.
5. Verify both the state update and outbox command roll back.
6. Resend the event; verify the transition executes once and the command is persisted.

### 12.4. Recovery Test: Crash After Provider Has Processed

Simulate the payment provider capturing funds while the worker crashes before recording the outcome. When the worker restarts:

- Resend the same idempotency key or query the provider.
- Receive the exact prior external transaction reference.
- Record the step as SUCCEEDED once.
- Emit only the next command according to saved state.

Do not only mock the provider returning immediate success; tests must simulate timeouts after side effects to validate reconciliation logic.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating compensation as global rollback | False assumptions about atomicity | Treat compensation as a new business transaction |
| Compensating every step including ones that never succeeded | Unnecessary side effects | Base compensation on confirmed step state |
| Retrying with a new idempotency key | Duplicate captures/refunds/releases | Stable key per Saga and operation |
| Treating timeouts as definite failures | Wrongful compensation or duplicate transactions | Reconcile provider state |
| Not persisting Saga state | Crashes lose progress | Persist state, inbox, and outbox |
| Saving state then publishing commands outside transaction | Saga can get stuck | State + outbox in the same local transaction |
| Reporting COMPENSATED immediately when starting refund | Misleading public status | Terminal only after all required compensations finish |
| Ignoring compensation failures | Unresolved partial effects | Bounded retries, alerts, and manual recovery |
| Cancelling Enrollment because sending email failed | Wrong compensation scope | Track notifications separately |
| Reporting COMPLETED upon enqueuing commands | Users see success too early | Wait for the final business step outcome |

## 14. Review Checklist

- [ ] Every forward step has a local transaction and durably persisted outcome.
- [ ] Compensation is defined in business terms without assuming a perfect inverse.
- [ ] Only steps confirmed as succeeded are compensated.
- [ ] Compensation ordering and stop conditions are explicitly documented.
- [ ] Irreversible steps have forward recovery/manual policies.
- [ ] Saga state, inbox receipt, and command outbox are persisted atomically.
- [ ] Every operation has an idempotency key stable across retries.
- [ ] Timeouts/unknown outcomes are reconciled before deciding to compensate.
- [ ] State transitions verify version, step, and event correlation.
- [ ] Retries have backoff, limits, deadlines, and dead-letter/manual handling.
- [ ] COMPLETED/COMPENSATED are published only after true terminal conditions are met.
- [ ] Non-essential notifications have separate state and retries.
- [ ] Audit trails, correlation IDs, metrics, and overdue-workflow alerts exist.
- [ ] Unit, integration, and recovery tests cover compensation failures and crashes.

## 15. Practical Exercise

A course platform has a workflow: reserve seat → capture payment → confirm Enrollment → send receipt. Currently the code simply calls four APIs sequentially; if the third step fails, the system returns HTTP 500 without saving which earlier steps succeeded.

**Requirements:**

1. Design a Saga state containing overall status and per-step status.
2. Write the forward flow and compensation plan for failures at payment capture and Enrollment confirmation.
3. Explain why an email failure does not necessarily have to cancel Enrollment.
4. Design idempotency keys for capture, refund, and seat release.
5. Handle the case where the payment provider times out after already capturing funds.
6. Design the state + inbox + outbox transaction for each step outcome.
7. Define a public status API for PROCESSING, COMPLETED, COMPENSATING, COMPENSATED, and REQUIRES_ATTENTION.
8. Write unit tests for compensation order and duplicate results.
9. Write integration/recovery tests for state/outbox rollback and crashes after external side effects.
10. Define metrics, alerts, and staff procedures for handling refunds that cannot complete.

**Self-assessment hint:** the system must know which steps already happened before compensating. A timeout can hide a success; reconcile before retrying or refunding. Eventually consistent status must only be announced once business conditions are met, and workflows requiring assistance must be surfaced clearly.

## 16. Summary

**Compensation is a new business action to handle the effects of already-committed steps; it is not an atomic rollback across multiple services.** A Saga must persist per-step state, compensation plans, idempotency keys, and retry outcomes so it can resume after crashes.

Eventual consistency is achieved when workflows reach a defined business outcome: COMPLETED, REJECTED, or COMPENSATED; when automatic recovery is impossible, state must reflect REQUIRES_ATTENTION. With a durable state machine, state/outbox/inbox transactions, reconciliation for unknown outcomes, and failure-path testing, the Application can coordinate long-running workflows while preserving the **Dependency Rule** of Clean Architecture.
