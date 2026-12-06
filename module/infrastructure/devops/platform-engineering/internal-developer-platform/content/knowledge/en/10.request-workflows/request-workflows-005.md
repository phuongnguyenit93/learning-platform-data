# Designing States: Pending Approval, Running, Succeeded, Failed, and Cancelled

A developer submits a request to "Provision PostgreSQL for Service" on an **Internal Developer Platform (IDP)**. The UI shows "Accepted," yet the actual resource does not exist yet. The request might still be waiting for the budget owner's approval, sitting in a worker queue, running a configuration step, failing during service catalog registration, or being cancelled mid-flight by the user. If all of these cases merely show "Pending" or "Done," users do not know whether to wait, revise the request, or contact the platform team; operations also struggles to recover when errors occur.

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, the IDP is designed as **an internal product** enabling developers to create services, provision resources, and deploy along a **golden path**. The service catalog, templates, self-service API, and guardrails establish trustworthy inputs; **the state model** describes what is happening after submission, who can act on it, and which outcomes have actually been verified.

This topic in the **Request Workflows** chapter focuses on designing a clear **state machine** for self-service requests, especially the **pending approval, running, succeeded, failed, and cancelled** states. The article uses "Provision PostgreSQL" as a running example. State names and APIs in the examples are **design proposals**, not mandatory standards for every IDP product.

## 1. Why Do Self-Service Requests Need a State Machine?

A request can traverse multiple systems: portal, API gateway, service catalog, IAM/policy engine, approval service, orchestrator, worker, and cloud provider. These systems do not finish work simultaneously.

A state machine establishes **a contract between users, the platform, and operations**:

| Question | What the State Machine Must Answer |
|---|---|
| Has the request reached the system? | Has a `requestId` and an explicit intake status |
| Does the request need an approver? | `PENDING_APPROVAL`, reason, approver role, deadline |
| Has work started yet? | `QUEUED` is distinct from `RUNNING` |
| When can success be reported? | Only after **post-execution conditions (postconditions)** pass |
| Where did the error occur? | `FAILED` with failed step, error type, retryability, and resource state |
| Does clicking cancel stop it immediately? | `CANCEL_REQUESTED` or `CANCELLING` indicates cancellation progress |
| Can it be retried? | Per-step retry policy, attempt count, idempotency key |
| How is it traced? | Transition history, actor, version, and correlation ID |

**An accepted request does not mean the resource was successfully created.** For instance, HTTP `202 Accepted` only states that the server accepted the request for processing or queued it for review; subsequent status must be polled or notified separately.

## 2. Distinguishing Request State, Job State, and Resource State

There are three related yet distinct lifecycles:

1. **Request:** the user's business intent, permissions/approvals, progress, and overall outcome of the action.
2. **Job/workflow:** the automated execution consisting of multiple steps, which may start later or retry specific steps.
3. **Resource:** the actual infrastructure resource in Kubernetes/cloud, with its own states such as provisioning, ready, degraded, or deleted.

| Example | Request | Job | Resource |
|---|---|---|---|
| User just submitted an approval-required request | `PENDING_APPROVAL` | No executable job yet | Does not exist yet |
| Request authorized, waiting for worker | `QUEUED` | `QUEUED` | Does not exist yet |
| Cloud creating DB, connectivity not yet verified | `RUNNING` | `RUNNING` | `PROVISIONING` |
| DB ready, but catalog registration failed | `RUNNING` or ultimately `FAILED` | Catalog step failed | Database may already exist |
| System fully verified everything | `SUCCEEDED` | All steps complete | `READY` at verification time |
| User requests cancel while DB is provisioning | `CANCEL_REQUESTED` | Processing stop/compensation | May be `PROVISIONING` or `DELETING` |

Collapsing all three into a single `status` field could cause a catalog-write error to display "Database not created" even though infrastructure is already incurring costs. **Request status conveys business outcome; resource status describes infrastructure state at observation time.**

In detailed designs, you can store `request.status`, `job.status`, `resource.lifecycleStatus`, and `cleanupStatus` separately, then derive a user-friendly **summary status**.

## 3. Proposed State Set

The five core states are not enough to describe every real-world stage. Additional states prevent misunderstandings when a request is not yet allowed to run or is mid-cancellation.

| Request Status | Exact Meaning | What the User Should See |
|---|---|---|
| `RECEIVED` | API recorded initial request; evaluation incomplete | "Request received" |
| `VALIDATING` | Checking schema, permissions, policy, catalog, quota | "Validating conditions" |
| **`PENDING_APPROVAL`** | Eligible to request approval; not yet cleared to issue provisioning job | "Pending approval" with reason and deadline |
| `QUEUED` | Authorized/approved; job recorded for execution | "Waiting for system execution" |
| **`RUNNING`** | Worker claimed the job and is executing steps | "In progress" and current step |
| **`SUCCEEDED`** | All mandatory postconditions verified | "Completed" and resource link |
| **`FAILED`** | Unable to complete request after retry/recovery policy | "Failed" with error and cleanup status |
| `CANCEL_REQUESTED` | System received cancel request; stop not yet confirmed | "Cancellation requested" |
| `CANCELLING` | Worker stopping stoppable steps and handling partial effects | "Cancelling and cleaning up" |
| **`CANCELLED`** | Cancellation met published completion criteria | "Cancelled" and remaining impact if any |
| `REJECTED` | Failed permission/policy checks or denied by approver | "Rejected" with reason |
| `EXPIRED` | Approval deadline elapsed or request no longer valid | "Expired" |

Products may use different names like `AWAITING_APPROVAL`, `IN_PROGRESS`, or `COMPLETED`. More important than naming are **each state's definition, entry/exit criteria, valid transitions, and consequences**.

### 3.1. State Groupings

- **Intermediate:** `RECEIVED`, `VALIDATING`, `PENDING_APPROVAL`, `QUEUED`, `RUNNING`, `CANCEL_REQUESTED`, and `CANCELLING`.
- **Terminal:** `SUCCEEDED`, `FAILED`, `CANCELLED`, `REJECTED`, and `EXPIRED` under this example contract.

A request in a terminal state **never reverts to `RUNNING`** due to a late callback or queue message redelivery. To rerun, use a controlled **attempt/recovery workflow**, or create a new request linked to the old one. If a product permits `FAILED → RETRYING` within the same request, it must redefine terminal semantics, attempt versioning, and reporting metrics to avoid confusion.

## 4. Standard State Machine Diagram

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Unauthorized / hard guardrail
    VALIDATING --> PENDING_APPROVAL: Approval needed
    VALIDATING --> QUEUED: Auto-allowed

    PENDING_APPROVAL --> QUEUED: Approved + revalidation passes
    PENDING_APPROVAL --> REJECTED: Approval denied
    PENDING_APPROVAL --> EXPIRED: Timed out
    PENDING_APPROVAL --> CANCELLED: Cancelled before execution

    QUEUED --> RUNNING: Worker claims job
    QUEUED --> CANCELLED: Cancelled before start

    RUNNING --> SUCCEEDED: Postconditions pass
    RUNNING --> FAILED: Retries / recovery exhausted
    RUNNING --> CANCEL_REQUESTED: Authorized user requests cancel
    CANCEL_REQUESTED --> CANCELLING: Worker confirms cancel progress
    CANCEL_REQUESTED --> SUCCEEDED: Completed before stoppable
    CANCELLING --> CANCELLED: Cancel / cleanup criteria met
    CANCELLING --> FAILED: Cleanup incomplete per policy

    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
~~~

The path from `CANCEL_REQUESTED` to `SUCCEEDED` is a **race condition case**: the resource finished and postconditions passed before cancellation took effect. Never return `CANCELLED` merely because the user clicked the cancel button.

This diagram illustrates a relatively simple workflow. With multi-level approvals, parallel sub-jobs, or long compensation steps, you can add **substates** and **step statuses** while keeping the top-level request states easy for users to understand.

### 4.1. State Transition Table

| From State | Event | Guard Condition | To State |
|---|---|---|---|
| `RECEIVED` | `StartValidation` | Request durably persisted | `VALIDATING` |
| `VALIDATING` | `AdmissionDenied` | Deterministic reason; provisioning forbidden | `REJECTED` |
| `VALIDATING` | `ApprovalRequired` | Eligible for review; no executable job yet | `PENDING_APPROVAL` |
| `VALIDATING` | `AdmissionAllowed` | IAM, policy, quota/conditions pass | `QUEUED` |
| `PENDING_APPROVAL` | `ApprovalGranted` | Valid approver, unexpired approval, unchanged request, re-check passes | `QUEUED` |
| `PENDING_APPROVAL` | `ApprovalDenied` | Authorized person denies | `REJECTED` |
| `PENDING_APPROVAL` | `ApprovalTimeout` | Deadline genuinely elapsed without valid decision | `EXPIRED` |
| `PENDING_APPROVAL` | `CancelAccepted` | Caller authorized to cancel | `CANCELLED` |
| `QUEUED` | `JobClaimed` | Valid worker holds lease/claim | `RUNNING` |
| `QUEUED` | `CancelAccepted` | No worker started mutating effects | `CANCELLED` |
| `RUNNING` | `PostconditionsVerified` | Complete verification evidence | `SUCCEEDED` |
| `RUNNING` | `RetriesExhausted` | Cannot complete; partial effects recorded | `FAILED` |
| `RUNNING` | `CancelRequested` | Authorized cancellation request | `CANCEL_REQUESTED` |
| `CANCEL_REQUESTED` | `CancellationStarted` | Worker acknowledges stop signal | `CANCELLING` |
| `CANCEL_REQUESTED` | `AlreadyCompleted` | Completion wins consistent write order | `SUCCEEDED` |
| `CANCELLING` | `CleanupVerified` | Cancel criteria met; remaining impact known | `CANCELLED` |
| `CANCELLING` | `CleanupFailed` | Cleanup failed within published limits | `FAILED` with specific `cleanupStatus` |

Guards are conditions **that the server must verify during the state transition**, not mere display hints. For example, an `ApprovalGranted` callback must not move a request to `QUEUED` if the requester's permissions were revoked while waiting.

## 5. Details of the Pending Approval State

### 5.1. When Does a Request Enter `PENDING_APPROVAL`?

The request has passed baseline checks: identity, schema, basic permissions, and hard guardrails. Policy allows **reviewing for approval**, but additional authority is needed for the specific configuration.

For example, a `small` PostgreSQL in `dev` can go straight to `QUEUED`; a `medium` instance in `staging` exceeding the automatic budget threshold enters `PENDING_APPROVAL`. A request for a public DB when policy forbids it must go to `REJECTED`—never turn it into "waiting for someone to approve bypassing a ban."

A request awaiting approval should contain:

| Field | Example | Purpose |
|---|---|---|
| `requestId` and `actionId` | `req_5005`, `database.postgresql.provision` | Identifies the request |
| `requestDigest` | Hash of normalized content | Binds approval to exact reviewed config |
| `policyVersion` | `policy-2026-12` | Reconstructs why approval was needed |
| `approvalReasonCodes` | `STAGING_COST_THRESHOLD` | Explains why it is waiting |
| `requiredApproverRoles` | `service-budget-owner` | Routes to the right person |
| `approvalDeadline` | ISO 8601 timestamp with timezone | Enforces expiration |
| `approvalStatus` | `PENDING`, `APPROVED`, `DENIED`, `EXPIRED` | Tracks decision independently |
| `requestedBy` and `serviceId` | Identity from IdP/catalog | Audit and authorization |

Never let the requester pass `approved=true` in the API to skip the wait state. Approvers must be authenticated and authorized for the **type of risk** under review: budget, data access, production change, or operational exception.

### 5.2. Conditional Approval and Expiration

A valid approval must bind to a specific request and may require **multiple signatures/approvals**. Specify whether any one approver suffices or all distinct roles must approve. For sensitive changes, forbid **self-approval**.

Before transitioning `PENDING_APPROVAL → QUEUED`, the system should:

1. Verify the request is still `PENDING_APPROVAL`, not cancelled or expired.
2. Authenticate the approver and verify approval rights, enforcing separation of duties.
3. Verify the approval matches request ID/digest, action, target, and deadline.
4. Re-check the requester's permissions, active policy, quota, and key preconditions.
5. Persist the approval decision, transition state, and emit the continuation event consistently.

If policy changes while waiting, **re-approval** may be required. If IAM/policy sources fail temporarily, keep the request unstarted and report a secondary status like `approvalBlockedReason=POLICY_UNAVAILABLE` rather than letting it run.

### 5.3. Denials, Expirations, and Cancellations While Pending

- **Denied:** `REJECTED` with a publishable reason; no job created.
- **Expired:** `EXPIRED` after the deadline; late approval callbacks cannot auto-reactivate it.
- **User cancelled:** `CANCELLED` when no infrastructure mutation has occurred. Close notification/approval tasks separately without running provisioning cleanup.

An expired approval request should never auto-transition to runnable. If users still need the resource, they can submit a new request or use a designed renewal/re-approval flow.

## 6. Details of `QUEUED` and `RUNNING`

`QUEUED` means admission permitted execution and the system durably persisted the request/job or execution intent. It **does not assert that a worker has started**. You can store `queuedAt`, queue position (if reliably computable), and wait reasons such as worker capacity limits.

`RUNNING` starts when a worker validly **claims** the job. The worker executes template steps:

~~~text
1. Confirm admission and dynamic permissions/guardrails requiring re-check
2. Reserve quota and resource name if not already reserved at admission
3. Call cloud API to create database
4. Wait until actual database status is READY
5. Apply standard network policy, IAM, and backups
6. Register resource in the service catalog
7. Verify postconditions and complete request
~~~

A job can be `RUNNING` while its current step is `WAITING_PROVIDER` or `RETRYING_STEP`. These should remain **step/attempt details** to avoid exploding the set of public request states.

| Progress Field | Example | Benefit |
|---|---|---|
| `currentStep` | `configure-network` | Users know what is happening |
| `attempt` | `2` | Ops knows a retry is underway |
| `startedAt`, `updatedAt` | UTC timestamps | Calculates processing duration |
| `nextRetryAt` | Present only on transient errors | Explains why it is waiting |
| `providerResourceRef` | Authorized ID or reference | Reconciles resources |
| `correlationId` | `trace_1035` | Links logs/traces with request |

**Do not auto-transition `RUNNING → FAILED` just because the first HTTP call timed out.** The external API may have created the resource while the response got lost. Workers must retry safely using stable identifiers, reconcile with the provider, and transition to failure only after verifying state per policy.

## 7. Success Must Be Tied to Postconditions

`SUCCEEDED` is a **verifiable commitment**, not merely "script exit code = 0."

For provisioning PostgreSQL, postconditions might include:

1. Database created in the right tenant, environment, plan, and in a ready state.
2. Network rules, access permissions, secret management, and backups applied.
3. Resource tagged with `serviceId`, owner, governance labels, and quota/cost allocation.
4. Matching entry exists in the **service catalog** with a link for users to view the resource.
5. Connection/secret references created with proper access control, without leaking passwords in responses or logs.
6. All mandatory steps have verification evidence, and the request result links back to the job.

For example, if the cloud returns "created" while the database is not yet ready, the request remains `RUNNING`. If the database is ready but mandatory catalog registration failed, do not report `SUCCEEDED` yet; retry/reconcile and determine whether to eventually move to `FAILED` or compensate per contract.

### 7.1. Example Success Result

~~~json
{
  "requestId": "req_5005",
  "status": "SUCCEEDED",
  "isTerminal": true,
  "result": {
    "resourceId": "pg_billing_report_dev",
    "catalogUrl": "/catalog/resources/pg_billing_report_dev",
    "environment": "dev",
    "connectionRef": "catalog://resources/pg_billing_report_dev",
    "credentialRef": "secret://billing-api/dev/report-db"
  },
  "finishedAt": "2026-12-01T09:10:00Z"
}
~~~

This is an illustrative payload. `credentialRef` is a **reference** to the secret manager, not a password value; opening a connection still depends on the user's active permissions.

## 8. Failed: Stating Error, Recoverability, and Remaining Impact

`FAILED` must answer "what did not finish" and "what already exists." Two distinct failure shapes exist:

- **Provisioning never succeeded:** the cloud create step definitively failed; there may be no side effects.
- **Partial provisioning:** the database was created, but network, backup, or catalog configuration failed. Real resources, costs, or data now exist and need handling.

Thus, `FAILED` does not mean "everything was rolled back." Cleanup status must be represented separately.

| Error Field | Role |
|---|---|
| `error.code` | Stable code, e.g., `CATALOG_REGISTRATION_FAILED` |
| `error.message` | Safe, actionable message |
| `error.step` | Failing step, e.g., `register-catalog` |
| `error.retryable` | Whether supported retry mechanisms apply |
| `error.correlationId` | Support investigation ID |
| `cleanupStatus` | `NOT_REQUIRED`, `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED` |
| `affectedResources` | References to remaining resources, appropriately permissioned |
| `resolution` | Retry step, resume reconciliation, contact operations |

Example:

~~~json
{
  "requestId": "req_5006",
  "status": "FAILED",
  "isTerminal": true,
  "failedStep": "register-catalog",
  "error": {
    "code": "CATALOG_REGISTRATION_FAILED",
    "message": "Unable to register resource in the catalog.",
    "retryable": false,
    "correlationId": "corr_5006"
  },
  "cleanupStatus": "PENDING",
  "affectedResources": [
    {"resourceRef": "cloud://postgres/pg-billing-5006"}
  ],
  "nextAction": "Monitor cleanup progress or contact the platform team."
}
~~~

`retryable=false` in the example indicates **the user should not retry creating a new resource via the current endpoint**; operations can still recover via a dedicated recovery workflow. If cleanup is incomplete, even a `FAILED` request requires separate post-processing tracking to avoid orphaned resources.

### 8.1. When to Retry?

- **Transient errors:** timeouts, provider `429`/`503`, catalog connectivity blips. Retry with backoff, jitter, and attempt limits.
- **Non-self-recoverable errors:** missing permissions, policy changes, invalid input, forbidden config. Do not retry indefinitely.
- **Uncertain-impact errors:** the cloud may have provisioned the resource while the response was lost. Reconcile using a stable ID/token before calling create again.

Within the same job, attempts can be stored individually; the request stays `RUNNING` while a step retries within bounds. Only move to `FAILED` once recovery strategies are exhausted or unsafe to continue. If a product lets users restart a `FAILED` request, provide an explicit recovery command with authorization and idempotency checks; **do not silently turn a repeated POST into a new job**.

## 9. Cancelled: Cancelling a Request Differs from Deleting a Resource

**Cancellation** is a conditional operation, not an instant deletion.

| When Cancel Is Clicked | Recommended Handling | Possible Outcome |
|---|---|---|
| `PENDING_APPROVAL` | Close approval loop, invalidate pending callbacks | `CANCELLED` |
| `QUEUED`, worker hasn't claimed | Mark/revoke claim eligibility, release reservations appropriately | `CANCELLED` |
| `RUNNING`, before mutating step | Request stop at a safe checkpoint | `CANCEL_REQUESTED → CANCELLING → CANCELLED` |
| `RUNNING`, resource partially created | Halt next steps and run compensation if safe | `CANCELLING` then `CANCELLED` or `FAILED` |
| `RUNNING`, non-interruptible task | Keep `CANCEL_REQUESTED`, verify actual outcome | May become `SUCCEEDED` if finished before stop |
| `SUCCEEDED` | Do not cancel a completed request by rewriting history | Return conflict; use a separate "Delete/Deprovision resource" action |
| `FAILED` / `CANCELLED` | Do not re-trigger job from cancel callbacks | Keep terminal state, return current status |

### 9.1. Two Phases of Cancellation

**Phase 1 — Accepting cancellation:** an authorized user sends a cancel command; the server writes `CANCEL_REQUESTED` via a controlled update and notifies the worker. The response means "cancellation request received," **not a guarantee it has stopped**.

**Phase 2 — Verifying stop/compensation:** the worker checks checkpoints, provider state, and committed side effects; it reclaims whatever is safe and policy-permitted. Transition to `CANCELLED` only after meeting cancellation criteria.

Some resources containing user data or shared with other systems **cannot be auto-deleted** on cancel. If policy requires retaining them for manual handling, `cleanupStatus` and owner must reflect that; never claim "cleaned up" without proof.

### 9.2. Resolving the Race Between Completion and Cancellation

Suppose the worker just verified `SUCCEEDED` at the exact moment the user sends `CancelRequest`. If both write `status` unconditionally, the result depends on network ordering and could end up `CANCELLED` while an active database sits running.

The fix is **conditional, versioned state transitions**:

- If `RUNNING → SUCCEEDED` commits first, the subsequent cancel request receives a conflict error or the completed state.
- If `RUNNING → CANCEL_REQUESTED` commits first, the worker sees the cancel signal and follows published logic; if work passed the point of no return, status must still reflect the actual result instead of forcing `CANCELLED`.
- Any late event/callback only applies if **the current state permits that transition**.

## 10. Safely Storing and Updating State in a Distributed System

A durable state machine should be managed by **one state-owning component** or store enforcing atomic update rules. Queues and workers emit events or transition proposals; they never arbitrarily overwrite `status`.

### 10.1. Minimum Data

~~~yaml
# Illustrative internal payload, not a product-specific schema.
request:
  id: req_5005
  actionId: database.postgresql.provision
  actionVersion: 1
  requestedBy: user-104
  serviceId: billing-api
  environment: dev
  status: RUNNING
  statusVersion: 7
  policyVersion: policy-2026-12
  requestDigest: sha256:example-only
  approval:
    required: false
    status: NOT_REQUIRED
  job:
    id: job_7005
    attempt: 2
    currentStep: configure-network
  cancellation:
    requested: false
  cleanup:
    status: NOT_REQUIRED
  timestamps:
    createdAt: "2026-12-01T09:00:00Z"
    startedAt: "2026-12-01T09:06:10Z"
    updatedAt: "2026-12-01T09:07:40Z"
~~~

Keep `statusVersion` to support **optimistic concurrency control**. `requestDigest` binds the request and approval to normalized content. Job ID and provider resource ID must stay stable across retries; never create a new request whenever a queue redelivers an event.

### 10.2. Conditional and Versioned Transitions

Illustrative SQL example:

~~~sql
-- Worker attempts RUNNING -> SUCCEEDED after checking postconditions.
UPDATE self_service_requests
SET status = 'SUCCEEDED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

The application checks the **affected row count**. If zero, a cancel, error, or concurrent process changed the state; the worker reloads current state and acts per the state machine. Never overwrite blindly with an unguarded `UPDATE ... WHERE request_id = ...`.

An example accepting cancellation:

~~~sql
UPDATE self_service_requests
SET status = 'CANCEL_REQUESTED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

These are just two transitions; `PENDING_APPROVAL` and `QUEUED` can move directly to `CANCELLED` via separate branches. All write paths must share the same rules, reasons, and access controls.

### 10.3. Persisting State and Emitting Events

If the system persists requests in a database and publishes events to a broker:

1. In one transaction, write `request.status`, `statusVersion`, and a **transition/outbox event** record.
2. Commit the transaction, then an outbox publisher delivers the event to the broker.
3. Consumers use `eventId`/version to ignore duplicate or out-of-order events.
4. Workers execute idempotently and check an authoritative state source before mutating steps.

Transactional outbox narrows the gap between "request updated" and "change notified." It does **not** guarantee exactly-once delivery at the broker or cloud API; consumers and provisioning steps still require separate deduplication.

### 10.4. Transition History

Record **who, when, from where, why**:

~~~json
{
  "eventId": "evt_9008",
  "requestId": "req_5005",
  "from": "PENDING_APPROVAL",
  "to": "QUEUED",
  "version": 4,
  "trigger": "APPROVAL_GRANTED",
  "actorType": "approval-service",
  "reasonCode": "BUDGET_APPROVED",
  "occurredAt": "2026-12-01T09:05:00Z",
  "correlationId": "corr_5005"
}
~~~

You can keep an append-only history table plus a current-state snapshot. Logs must be protected against unauthorized alteration/deletion and **must never contain tokens, passwords, or secrets**.

## 11. Designing the Self-Service API for Status and Cancellation

The API should expose a stable lookup URL per request, for example:

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 9c5c3ef8-d469-49ca-b15e-a90e99c78736
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium"
}
~~~

When approval is required:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_5005
Content-Type: application/json

{
  "requestId": "req_5005",
  "status": "PENDING_APPROVAL",
  "statusUrl": "/v1/requests/req_5005",
  "approval": {
    "reasonCode": "STAGING_COST_THRESHOLD",
    "approverRole": "service-budget-owner",
    "deadline": "2026-12-02T09:00:00Z"
  }
}
~~~

While the worker is running, calling `GET /v1/requests/req_5005`:

~~~json
{
  "requestId": "req_5005",
  "status": "RUNNING",
  "statusVersion": 7,
  "progress": {
    "currentStep": "configure-network",
    "completedSteps": 3,
    "totalSteps": 6,
    "attempt": 2
  },
  "startedAt": "2026-12-01T09:06:10Z",
  "updatedAt": "2026-12-01T09:07:40Z"
}
~~~

If an authorized user cancels:

~~~http
POST /v1/requests/req_5005/cancel
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reason": "No longer need this staging environment"
}
~~~

Illustrative response while `RUNNING`:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "req_5005",
  "status": "CANCEL_REQUESTED",
  "message": "Cancellation request received; checking job to stop safely."
}
~~~

If the request already reached `SUCCEEDED` before cancellation was accepted, the API can return `409 Conflict` and suggest a separate **"Deprovision resource"** action. If it is already `CANCEL_REQUESTED`, resending cancel can return the same status without spawning duplicate cancellation flows.

### 11.1. Key Fields to Display by Status

| Status | Key Data on Portal and CLI |
|---|---|
| `PENDING_APPROVAL` | Reason, approver role, deadline, approval step progress, cancel permission |
| `QUEUED` | Request/job ID, enqueued timestamp, status link |
| `RUNNING` | Current step, start time, retry count, cancellability |
| `SUCCEEDED` | Created resource, owner, catalog URL, usage instructions |
| `FAILED` | Error code, failed step, retryability, cleanup status, support ID |
| `CANCEL_REQUESTED` / `CANCELLING` | Cancel received, stop/cleanup progress, possible remaining impact |
| `CANCELLED` | Stopped per published criteria, cleanup and remaining resources if any |

The portal can use backoff polling or authenticated server-sent events/webhooks to receive updates. Clients must tolerate duplicate or out-of-order events using `statusVersion` or reliable timestamps/sequences. Avoid "regressing" the UI from `SUCCEEDED` back to `RUNNING` when an old event arrives late.

## 12. Timeouts, Retries, and Stuck Requests

A state machine loses value if intermediate states can linger indefinitely without an owner. Distinguish these timeout types:

| Type | Starts When? | What to Do on Expiration? |
|---|---|---|
| **Approval timeout** | Request enters `PENDING_APPROVAL` | `EXPIRED` or published escalation policy |
| **Queue timeout** | Request enters `QUEUED` | Alert, investigate workers/capacity; do not assume job failed if it may be running |
| **Step timeout** | A step inside `RUNNING` begins | Check real impact, controlled retry, or recovery |
| **Workflow deadline** | Job starts or request accepted per contract | Mark overdue, follow retry/cleanup/failed after determining state |
| **Cancellation timeout** | Cancel request accepted | Alert, escalated cleanup, and document remaining resources |

Run a **reconciler/watchdog** to find requests stale too long, workers missing heartbeats, expired approvals, and stuck cleanups. The watchdog must not arbitrarily transition `RUNNING → FAILED` solely from missing heartbeats if provider operations might still be running. First query the workflow/provider or move into a recovery-inspection state.

### 12.1. Retries and Attempts Should Not Corrupt Request State

For instance, if a worker fails step `configure-network` transiently on attempt 1 with 2 retries left, the request stays `RUNNING` while step details show `RETRYING` and `attempt=2`. If the next attempt succeeds, the request can still reach `SUCCEEDED`. Move to `FAILED` only when limits are exceeded or continuation is unsafe.

If an HTTP retry arrives with the same `Idempotency-Key`, the API must return **the same request ID**—never create a new request and job. Similarly, when a queue redelivers an event, the worker checks current state/job ID and **never pulls a terminal request back into running**.

## 13. Illustrative State Machine Configuration Contract

~~~yaml
# Pseudoconfiguration for design discussion, not a directly runnable schema.
workflow:
  actionId: database.postgresql.provision
  version: 1
  initialState: RECEIVED
  terminalStates:
    - SUCCEEDED
    - FAILED
    - CANCELLED
    - REJECTED
    - EXPIRED

  transitions:
    - from: VALIDATING
      event: AdmissionAllowed
      to: QUEUED
      guard: "authorized && policyAllow && quotaReserved"
    - from: VALIDATING
      event: ApprovalRequired
      to: PENDING_APPROVAL
      guard: "hardGuardrailsPass && approvalRuleMatched"
    - from: PENDING_APPROVAL
      event: ApprovalGranted
      to: QUEUED
      guard: "approvalValid && authorizationRechecked && policyRechecked"
    - from: QUEUED
      event: JobClaimed
      to: RUNNING
      guard: "trustedWorker && validLease"
    - from: RUNNING
      event: PostconditionsVerified
      to: SUCCEEDED
      guard: "allRequiredPostconditionsPass"
    - from: RUNNING
      event: RetriesExhausted
      to: FAILED
      guard: "failureCaptured && sideEffectsTracked"
    - from: RUNNING
      event: CancelRequested
      to: CANCEL_REQUESTED
      guard: "callerCanCancel"
    - from: CANCELLING
      event: CleanupVerified
      to: CANCELLED
      guard: "cancellationCriteriaMet"

  concurrency:
    statusVersionRequired: true
    outbox: true
    deduplicateEventId: true
  execution:
    idempotency: "requestId + stepId"
    cleanupTracking: required
    postconditionVerification: required
~~~

This specification omits some transitions from the diagram; during implementation, the platform team needs a **complete table and automated tests for every transition**, especially concurrent race cases.

## 14. Acceptance Criteria and Test Suite

| Scenario | Expected Outcome | Additional Check |
|---|---|---|
| Standard dev DB creation, valid permissions & quota | `VALIDATING → QUEUED → RUNNING → SUCCEEDED` | Postconditions and catalog verified |
| Staging DB requiring budget approval | `PENDING_APPROVAL` | No executable job yet |
| Valid approval, request still valid | `PENDING_APPROVAL → QUEUED` | Permissions/policy/quota re-check passed |
| Approver denies | `REJECTED` | No resource created |
| Approval expired, late callback arrives | Remains `EXPIRED` | Late event does not start job |
| Client resends same Idempotency-Key | Same request returned | No second job created |
| Worker receives duplicate `JobClaimed` event | Only one effective claim | Version/lease prevents duplicate effects |
| Provider not ready even though create returned 200 | Stays `RUNNING` | Does not report `SUCCEEDED` prematurely |
| DB exists but catalog registration failed | Retry/reconcile; possibly `FAILED` | Affected resource and cleanup recorded |
| Transient error then retry succeeds | Ultimately `SUCCEEDED` | Request ID unchanged |
| Cancel pending-approval request | `CANCELLED` | No provisioning job created |
| Cancel queued request before worker claims | `CANCELLED` if guard holds | No worker can claim afterward |
| Cancel while worker is creating DB | `CANCEL_REQUESTED → CANCELLING` | Stop step and cleanup verified |
| Cancel and completion happen concurrently | Only one wins via CAS/version | Terminal state not overwritten |
| Cleanup fails after cancel | `FAILED` or published exception state | `cleanupStatus=FAILED`, alert and owner |
| Worker loses heartbeat while provider still runs | Do not falsely fail immediately | Reconcile first before deciding |
| Stale event arrives after `SUCCEEDED` | Remains `SUCCEEDED` | Version and transition guard block it |
| Unauthorized user calls cancel API | Rejected | Request unchanged |
| Policy/IAM service fails during re-evaluation | Do not enqueue job | Transparent error/blocked reason |

Test across **three layers**: unit tests for transition rules, integration tests on database/outbox/worker with duplicate and concurrent events, and end-to-end tests on test resources verifying postconditions. A test checking only HTTP status codes does not prove jobs aren't emitted twice.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one `PENDING` state for approval and queue wait | Users don't know what action is needed | Split `PENDING_APPROVAL` and `QUEUED` |
| Treating `202 Accepted` as success | Reports success before resource is ready | Only `SUCCEEDED` after postconditions |
| Letting workers freely overwrite `status` | Late events regress request state | Versioning, guards, and single state authority |
| Switching to `RUNNING` right on submit | Masks approval and queue wait times | Tie states to actual milestones |
| `FAILED` without describing partial side effects | Resource leaks, hard to support | Record affected resources and cleanup |
| Clicking cancel returns `CANCELLED` while worker runs | Users assume safe stop | Two-phase `CANCEL_REQUESTED/CANCELLING` |
| Cancelling a completed job by editing history | Resource exists while request shows cancelled | Use a separate deprovision action |
| Retries creating new requests or resources | Duplicate resources and costs | Idempotency in API and workers |
| Missing heartbeat auto-transitions to failed | Provider may still be provisioning | Reconcile external state first |
| Not recording approval/status history | Cannot audit decisions | Transition log with actor, time, policy version |
| Exposing raw technical states in portal | Confusing experience | Display user-friendly messages and next steps per state |

## 16. Measuring User Experience and Platform Operations

An IDP operated as a product must know **which state time is actually spent in**, rather than measuring only total completion time.

| Metric | Purpose |
|---|---|
| Time in `PENDING_APPROVAL` (p50/p95) | Measures human wait times and approval bottlenecks |
| Time in `QUEUED` (p50/p95) | Measures worker capacity and platform throughput |
| Time in `RUNNING` (p50/p95) | Measures template/provider and step efficiency |
| `SUCCEEDED` rate by action/template version | Evaluates golden path quality |
| `FAILED` rate by error code/step | Prioritizes top failures to fix |
| `CANCEL_REQUESTED` to `CANCELLED` rate and cancel latency | Evaluates stop and cleanup capability |
| `EXPIRED`/`REJECTED` request counts | Flags confusing policies or excessive approval gates |
| Requests stuck in intermediate states past threshold | Detects hung workflows |
| `PENDING/FAILED` cleanup counts | Tracks potentially orphaned resources |
| State transitions rejected by version/guard | Observes concurrency and late callbacks |

Publish the denominator definition for success rates (e.g., whether policy rejections are included), separate approval wait time from system runtime, and track p95 distributions rather than averages alone. Pair telemetry with developer feedback to cut manual steps and improve error messages.

### Applied Exercise: Designing a Preview Environment Lifecycle

An IDP has a **"Create preview environment for pull request"** action. Previews use a standard template, limited quota, and a 48-hour TTL; configurations exceeding auto-quota must be approved by an authorized owner.

Define states and guards for these scenarios:

1. User creates preview within standard quota: moves to `QUEUED`, then `RUNNING`, and reaches `SUCCEEDED` only once the preview URL responds and the resource is registered in the catalog with TTL.
2. Preview exceeds automatic threshold: `PENDING_APPROVAL`; no executable job runs before approval and revalidation.
3. User cancels right after the worker created the namespace but before opening the endpoint: `CANCEL_REQUESTED`, then `CANCELLING`; stop subsequent steps and reconcile namespace before confirming `CANCELLED`.
4. Worker returns success right as cancel arrives: use `statusVersion` to resolve the race; never arbitrarily overwrite `SUCCEEDED`/`CANCELLED`.
5. Preview finishes creation but TTL tagging fails: do not report `SUCCEEDED` if TTL is a mandatory postcondition; retry/clean up before determining terminal status.

Add timeouts for `PENDING_APPROVAL`, `QUEUED`, and `RUNNING`; specify when each timeout only triggers an alert versus when it permits transitioning to `FAILED` or `EXPIRED`. Then design `GET /v1/requests/{requestId}` with enough fields for users to know what to do next.

**A good state machine reflects the truth of a request at every moment.** It tells users when approval is needed, when the system is running, when resources are usable, when errors require recovery, and when cancellation is truly complete. When transition constraints, idempotency, postconditions, and audit histories are enforced consistently, an IDP can scale self-service while keeping both developer experience and infrastructure operations under control.
