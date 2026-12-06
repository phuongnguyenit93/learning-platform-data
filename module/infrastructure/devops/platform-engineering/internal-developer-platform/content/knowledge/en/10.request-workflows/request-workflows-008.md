# Determining When Cancellation Is Possible and When Compensation Is Required

A developer uses an **Internal Developer Platform (IDP)** to provision PostgreSQL for a service. Right after submitting the request, they realize they picked the wrong environment and click **Cancel**. At that moment, the job might still sit in a queue, be calling a cloud API, have just created the database, or have already configured access permissions and registered the resource in the service catalog. The same **Cancel** button requires very different actions depending on the exact stage.

If work has caused no side effects yet, the platform can block it from starting. Once resources exist, stopping the worker does not erase changes already made. Sometimes **compensation** is needed to revoke grants, delete a newly created resource, or release quota; other times, safely undoing is impossible because the resource holds data or already serves other consumers.

In the **`DEVOPS_INTERNAL_DEVELOPER_PLATFORM`** module, the IDP is an **internal product** letting developers create services, provision resources, and deploy along **golden paths**. The **Request Workflows** chapter must specify when users may cancel, when the platform simply halts subsequent steps, when it must compensate committed effects, and when it must escalate to supervised remediation. Although examples use PostgreSQL provisioning, the principles apply across the service catalog, templates, self-service APIs, guardrails, and other workflows.

## 1. Four Concepts to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Cancel request** | An authorized user asks not to finish a submitted intent | Cancelling a request awaiting budget owner approval |
| **Stop execution** | Halt starting new steps; attempt to stop in-flight steps if technically feasible | Skipping network setup after the user clicks Cancel |
| **Compensate** | Execute a new action to reduce or reverse effects of already-succeeded steps | Revoking access grants and deleting a DB created by this job |
| **Deprovision** | A separate new request to delete/reclaim a handed-over resource with its own lifecycle | Deleting a `SUCCEEDED` database per data management procedures |

**Cancelling does not equal undoing.** Signaling a worker to stop only prevents steps the worker still controls. A request that already sent a cloud API call may still finish creating the resource even if the worker exits. Conversely, a compensating action like deleting a database is a **new mutation**—it can fail or cause harm, rather than rewinding time.

Within a single database transaction, `ROLLBACK` restores uncommitted changes of **that specific transaction**. Infrastructure provisioning spans cloud APIs, Kubernetes, IAM, secret managers, and the service catalog—none of which share an atomic transaction. Consequently, multi-step workflows need **Saga/compensating actions** or *forward recovery* procedures.

## 2. Identifying Decision Points by Request State

Good design relies on **durably persisted state and actual effects**, rather than which button happened to render in the portal.

| State | Can Accept Cancel? | Compensation Needed? | Sensible Behavior |
|---|---|---|---|
| `PENDING_APPROVAL` | Usually yes | No, if no provisioning effects occurred | Close approval, invalidate callbacks, mark `CANCELLED` |
| `QUEUED`, worker definitely hasn't claimed | Yes | Possibly release quota/target reservation | Block new claims, release reservation, record `CANCELLED` |
| `RUNNING` before any side-effect step | Yes | Usually none beyond setup cleanup | Set stop flag, exit at safe checkpoint |
| `RUNNING` with cloud API in-flight | Can accept | Unknown until reconciled | Mark `CANCEL_REQUESTED`, verify provider outcome |
| `RUNNING` after creating new resource | Can accept | Usually yes, if safe to reclaim | Compensate in order and verify outcome |
| `RUNNING` after modifying real data | May be restricted | Compensation may be unsafe/infeasible | Halt new steps, route to authorized handling |
| `SUCCEEDED` | Usually cannot cancel completed request | Use separate deprovision workflow | Never rewrite history to `CANCELLED` |
| `FAILED` | Do not launch an uncontrolled parallel cancel | Depends on remaining effects | Track separate cleanup/recovery |
| `CANCEL_REQUESTED` / `CANCELLING` | Retrying same cancel intent is valid | Assessing/compensating | Return current state; do not spawn duplicate cleanup |
| `CANCELLED` | Terminal per published criteria | Do not re-compensate | Preserve outcome and evidence; reject stale events trying to restart |

This table is a **reference contract**. For workflows with significant impact or user data, organizations must define cancellation rights, points of no return, approval requirements, and operational ownership.

### 2.1. Safe Cancellation Points

A workflow can be divided into milestones:

- **Pre-admission:** request is still validating inputs/permissions; no job emitted. Client may abandon; if a record was saved, enforce clear cancel rules.
- **Pending approval:** no provisioning job exists; cancellation simply invalidates the approval request.
- **Queued, unstarted:** block worker claims via conditional state update; safely release reservations.
- **Between two steps:** worker checks `cancellationRequested` before starting the next step.
- **Mid-provider call:** cancel directly only if the provider API supports it and outcomes are verifiable; otherwise wait/reconcile.
- **After a step committed side effects:** evaluate compensation rather than merely halting execution.
- **After handover:** treat as separate resource lifecycle management or deprovisioning.

Never define "cancellable" purely by elapsed time. Two jobs both running for 30 seconds may be at completely different stages: one with zero side effects, the other migrating live data irreversibly.

## 3. When Is Compensation Required?

Consider compensation whenever **one or more steps already produced side effects** and the request will not continue: user cancellation, unrecoverable failure, or policy shifts forcing termination.

Any step has three possible outcomes:

1. **Not executed:** zero impact; skip compensation.
2. **Completed and safely compensable:** run a new action to undo the effect, with pre/post checks and proper permissions.
3. **Uncertain / unsafe to compensate:** reconcile or escalate to manual handling; never assume success or clean deletion.

### 3.1. Decision Matrix for Steps with Side Effects

| Committed Effect | Safe to Auto-Compensate? | Example Handling |
|---|---|---|
| Unconsumed quota/target reservation | Usually yes | Release exact reservation ID |
| Empty namespace owned by job, tagged with request | Conditionally | Verify owner/no workloads, then delete namespace |
| New database, no user data and not handed over | Conditionally | Revoke credentials, verify request ownership, delete if policy permits |
| Temporary IAM role grant for service | Usually yes | Revoke **only grants created by the job**, leaving pre-existing rights intact |
| New secret version created | Conditionally | Disable/revoke that exact version; never delete shared secret |
| New resource registered in catalog | Conditionally | Mark retired / remove new link once resource is handled |
| Approval email/notification sent | Cannot "un-read" | Send follow-up update if needed; keep audit |
| Schema migration on real data | Rarely guaranteed | Supervised data recovery / forward-fix plan |
| Writes to external system without undo | Cannot guarantee compensation | Business handling, reconciliation, separate approvals |
| Production deployment receiving traffic | Version rollback maybe, data maybe not | Controlled traffic shift / rollback; evaluate data impact |

**Never equate "step has an undo function" with "always safe to undo."** A newly created database might already be in use by another team; a namespace might hold workloads; a secret might already be consumed; an IAM grant might have been altered by another process. Before compensating, verify **identity, ownership, scope, latest state, and safety conditions**.

### 3.2. Backward Compensation, Forward Recovery, and Manual Remediation

**Compensation** fits when a side effect can be reversed deterministically and safely—for example, revoking a freshly created access grant.

**Forward recovery** fits when finishing the remaining step is safer than undoing—for example, when a database provisioned properly but `register-catalog` failed transiently: retrying `register-catalog` may be safer than deleting and recreating the database.

**Manual remediation** fits when provider outcomes are unknown, data already exists, or effects span other consumers. Record remaining resources, accountable owner, target deadline, and evidence. Never run risky automatic deletes just to paint a clean dashboard status.

## 4. Designing the Cancellation and Compensation State Machine

Clicking "Cancel" must never transition directly `RUNNING → CANCELLED`. Separate **cancellation requested** from **stopped and effects resolved**.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> CANCELLED: Cancel accepted, no executable job
    PENDING_APPROVAL --> QUEUED: Approved and revalidated

    QUEUED --> STOPPING: Cancel wins worker-claim race
    QUEUED --> RUNNING: Worker claims job

    RUNNING --> SUCCEEDED: Postconditions verified
    RUNNING --> FAILED: Failure needs recovery
    RUNNING --> CANCEL_REQUESTED: Authorized cancel request

    CANCEL_REQUESTED --> SUCCEEDED: Completion committed before stop
    CANCEL_REQUESTED --> STOPPING: Worker sees cancellation
    STOPPING --> CANCELLED: No side effects; reservations released
    STOPPING --> COMPENSATING: Side effects require undo
    STOPPING --> MANUAL_REMEDIATION: Cannot stop or safely compensate
    COMPENSATING --> CANCELLED: Required compensation verified
    COMPENSATING --> MANUAL_REMEDIATION: Compensation unsafe or failed

    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    MANUAL_REMEDIATION --> [*]
~~~

`MANUAL_REMEDIATION` is an illustrative state for cases needing human intervention—it could be a distinct state or `FAILED` paired with `cleanupStatus=NEEDS_ATTENTION`. **Never claim clean cancellation** if compensation did not finish. Likewise, cleanup may continue asynchronously past request termination under separate governance; publish the exact scope guaranteed by `CANCELLED`.

### 4.1. Guarded Transition Table

| Transition | Mandatory Guard | Consequence |
|---|---|---|
| `PENDING_APPROVAL → CANCELLED` | Request unapproved / no job issued, actor authorized to cancel | Close approval, invalidate callbacks, release related reservations |
| `QUEUED → STOPPING → CANCELLED` | Worker hasn't claimed; cancel wins claim race and reservation release verified | No new job runs; terminates only after cleanup |
| `RUNNING → CANCEL_REQUESTED` | Cancel authorized, non-terminal, valid request version | Durably record cancel intent; do not assume worker stopped |
| `CANCEL_REQUESTED → STOPPING` | Worker acknowledges signal and hits checkpoint | Halt new steps, inspect committed side effects |
| `STOPPING → COMPENSATING` | Side effects exist and valid compensation plan exists | Run controlled compensating steps |
| `STOPPING → CANCELLED` | No side effects, setup cleanup verified | Complete cancellation |
| `COMPENSATING → CANCELLED` | All mandatory compensation postconditions verified | Record compensation results and history |
| `COMPENSATING → MANUAL_REMEDIATION` | Compensation unsafe or incomplete | Preserve effect state, open support task |
| `CANCEL_REQUESTED → SUCCEEDED` | Commit order proves completion before cancel took effect | Report true outcome; use a new action to deprovision |

Platform teams must enforce these guards in **both server and workers**. Hiding the Cancel button in the portal does not shield the API from direct cancel calls or late callbacks.

## 5. End-to-End Example: Provisioning PostgreSQL via the Golden Path

Suppose the IDP executes `database.postgresql.provision` through these steps:

| Order | Execution Step | Side Effect | Planned Compensation | Safety Conditions |
|---|---|---|---|---|
| 1 | `reserve-quota` | Holds quota/target | `release-reservation` | Exact reservation ID; no active job using it |
| 2 | `create-database` | Creates database | `delete-created-database` | Exact resource ID, owner, and request; no protected data |
| 3 | `configure-access` | Grants access rights | `revoke-job-grants` | Revoke **only grants created by this job** |
| 4 | `store-credential-reference` | Creates secret version/metadata | `revoke-created-secret-version` | Version unreplaced / not shared |
| 5 | `register-resource` | Adds catalog entry | `unregister-created-record` | Record created by job; keep historical audit metadata |
| 6 | `verify-ready` | Checks database and links | No new side effects if read-only | Report `SUCCEEDED` when all postconditions pass |

Typically, compensating a completed chain runs **in reverse dependency order**: retire the catalog link appropriately, revoke secrets/permissions, delete newly created resources if safe, then release reservations. Order is not a rigid formula—for instance, block new connections before deleting a DB, and possibly mark the catalog record `DECOMMISSIONING` so operators can still find the resource during cleanup.

### 5.1. Cancelling Before Side Effects

~~~text
09:00 Client submits request req_8001.
09:01 Request enters QUEUED, not yet claimed by worker.
09:02 User submits cancel request.
09:02 Backend atomically blocks worker claim and persists cancel intent.
09:02 Worker/cleanup service releases and verifies quota reservation.
09:03 Backend records CANCELLED after verification; worker ignores stale event.
~~~

No database needs deletion. **Releasing the reservation** must still be idempotent; never leave quota locked indefinitely by treating lightweight cleanup as unimportant.

### 5.2. Cancelling After Database Creation

~~~text
09:00 Job J1 starts.
09:01 Cloud receives CreateDatabase with operation token T1.
09:02 Cloud creates resource R1; worker persists resource ID.
09:03 User submits Cancel.
09:03 API records CANCEL_REQUESTED; worker halts new steps.
09:04 Worker inspects R1's actual state and deletion policy.
09:05 Worker revokes newly created grants/secrets if any, deletes R1 if safe.
09:06 Worker verifies R1 is reclaimed and quota returned.
09:06 Request transitions to CANCELLED.
~~~

If the cloud created `R1` while the worker lost the response, the system must **reconcile by stable operation token/ID before deleting or deciding compensation is unnecessary**. Never assume "call timed out, so no resource exists."

### 5.3. Cancelling After Database Handover

Once a request is `SUCCEEDED` and the database may hold user data, `cancel` no longer expresses the right intent. Instead, the IDP should provide **"Deprovision PostgreSQL"** as a dedicated action checking owner, backups/retention, dependencies, access rights, and deletion approvals. That is **deprovisioning**, not compensating an in-flight request.

Schema or deployment rollbacks also do not necessarily restore data to its prior state. When live data is touched, dedicated recovery procedures and business accountability are required.

## 6. Saga: A Model for Managing Multi-Step Effects

A **Saga** splits a workflow into independent steps/transactions; each step records its outcome and may pair with a compensating action. When a step fails or a cancel signal arrives, the orchestrator decides whether to **continue, retry, compensate, or escalate**, based on actual state.

~~~mermaid
flowchart TD
    A["Start: request authorized and policy passes"] --> B["Reserve quota"]
    B --> C["Create database"]
    C --> D["Configure access and secret"]
    D --> E["Register catalog"]
    E --> F["Verify postconditions"]
    F -->|Pass| G["SUCCEEDED"]
    B -->|Failure or cancel| H["Release reservation"]
    C -->|Failure or cancel| I["Reconcile provider operation"]
    D -->|Failure or cancel| I
    E -->|Failure or cancel| I
    F -->|Failure| I
    I --> J{"Compensation safe?"}
    J -->|Yes| K["Revoke access/secret, retire catalog, delete owned DB"]
    K --> L{"Cleanup verified?"}
    L -->|Yes| H
    L -->|No| M["MANUAL_REMEDIATION + alert"]
    J -->|No / unknown| M
    H --> N["CANCELLED or FAILED with cleanup result"]
~~~

**Compensation has no atomic guarantee.** A compensating step can also time out, fail, or be invoked twice. Persist step outcomes and reconcile actual resources.

### 6.1. Contract for Each Step

Every step in a template should define at least:

| Attribute | Meaning |
|---|---|
| `stepId` and `operationId` | Stable identifiers across retries |
| `forwardAction` | Mutation to perform |
| `preconditions` | Permissions, policy, and state before running |
| `sideEffectRecord` | Provider ID, owner, resource ref, version, timestamp |
| `cancellableBefore` | Final checkpoint stoppable without compensation |
| `compensatingAction` | Compensating action if supported |
| `compensationPreconditions` | Safety conditions for compensation (owner, empty data, unhanded-over, etc.) |
| `postconditions` | Proof that forward or compensating step succeeded |
| `retryPolicy` | Retry/backoff/jitter and limits |
| `timeoutPolicy` | When to reconcile, when to error |
| `onUnsafeCompensation` | Retain resource and escalate to authorized handling |

Without `sideEffectRecord`, workers struggle to identify exactly which resources they created, especially after restarts. Never look up resources purely by user-entered name before deleting, as names can collide or ownership may have shifted.

### 6.2. Illustrative YAML Contract

~~~yaml
# Conceptual specification, not a directly runnable schema for an IDP tool.
action:
  id: database.postgresql.provision
  version: 1
  template: postgresql-standard-v1
  execution: asynchronous

cancelPolicy:
  authorizedRoles:
    - request-owner
    - service-owner
    - platform-operator
  allowWhen:
    - PENDING_APPROVAL
    - QUEUED
    - RUNNING
  terminalWhen:
    - SUCCEEDED
    - FAILED
    - CANCELLED
  receiptState: CANCEL_REQUESTED
  executionState: CANCELLING
  verifyCleanupBeforeCancelled: true
  onUnsafeCleanup: MANUAL_REMEDIATION

steps:
  - id: reserve-quota
    effect: quota-reservation
    compensate: release-own-reservation
    verify: reservation-released
  - id: create-database
    effect: create-resource
    operationToken: "stable-per-request-and-step"
    compensate: delete-own-new-database
    compensationGuards:
      - provider-identity-verified
      - resource-owned-by-request
      - not-handed-over
      - no-protected-user-data
    onGuardFailure: MANUAL_REMEDIATION
  - id: configure-access
    effect: create-job-scoped-grants
    compensate: revoke-only-created-grants
  - id: register-catalog
    effect: register-resource
    compensate: retire-job-created-record

observability:
  include:
    - requestId
    - jobId
    - stepId
    - operationId
    - sideEffectRef
    - compensationStatus
    - reasonCode
    - correlationId
~~~

A real implementation must detail how each guard is evaluated, trusted data sources, step ordering, and state persistence. Never let clients self-assert `safeToDelete=true` to bypass compensation guards.

## 7. Cancel API Design: Acceptance Does Not Mean Completion

Suppose request `req_8001` is `RUNNING`. An authenticated user sends:

~~~http
POST /v1/requests/req_8001/cancel
Authorization: Bearer <access-token>
Idempotency-Key: 3bb8cd13-d8f4-46ed-a99b-f587b3bc66b8
Content-Type: application/json

{
  "reason": "Selected staging environment by mistake"
}
~~~

The backend verifies permissions on **the request and target resource**, current state, cancellation rules, and idempotency. If valid, the asynchronous response can be:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_8001
Content-Type: application/json

{
  "requestId": "req_8001",
  "status": "CANCEL_REQUESTED",
  "cancellation": {
    "status": "PENDING",
    "requestedAt": "2026-12-01T09:03:00Z"
  },
  "statusUrl": "/v1/requests/req_8001"
}
~~~

`202 Accepted` **only confirms receipt of the cancel request**. The portal/CLI continues polling `GET /v1/requests/req_8001` to see where the job stopped, which compensation steps ran, and which resources still need handling.

### 7.1. While Compensating

~~~json
{
  "requestId": "req_8001",
  "status": "CANCELLING",
  "cancellation": {
    "status": "COMPENSATING",
    "currentStep": "delete-created-database",
    "completedSteps": ["revoke-access", "retire-catalog-record"],
    "updatedAt": "2026-12-01T09:05:00Z"
  },
  "cleanup": {
    "status": "IN_PROGRESS",
    "affectedResourceRefs": ["cloud://postgres/pg-8001"]
  }
}
~~~

### 7.2. When Cancellation Succeeds and Is Verified

~~~json
{
  "requestId": "req_8001",
  "status": "CANCELLED",
  "isTerminal": true,
  "cancellation": {
    "status": "SUCCEEDED",
    "finishedAt": "2026-12-01T09:06:00Z"
  },
  "cleanup": {
    "status": "SUCCEEDED",
    "remainingResourceRefs": []
  }
}
~~~

If cleanup still has undeletable resources, **never return the payload above**. Return `MANUAL_REMEDIATION`/`FAILED` with `cleanup.status=NEEDS_ATTENTION`, affected resource references, and an operational task. You may define a status like `CANCELLED_WITH_RESIDUALS` if clearly documented, but never hide remaining impact.

### 7.3. Common Errors and Responses

| Scenario | Reference HTTP | What the User Needs to Know |
|---|---|---|
| Unauthorized to cancel | `403 Forbidden` | Workflow unchanged |
| Request already `SUCCEEDED` | `409 Conflict` | Use separate deprovision action to reclaim |
| Request already `CANCEL_REQUESTED` | `200` or `202`, return current status | Do not start a second cancel flow |
| Request unstarted and cancelled immediately | `200` or `202` per contract | May quickly reach `CANCELLED` |
| Cannot determine provider outcome | `202` and reconciling status | Do not claim cancellation finished |
| Cancel API temporarily unavailable | `503 Service Unavailable` | Retry with same key, keep request ID |
| Request ID missing / out of view scope | `404` or `403` per policy | Do not leak other services' data |

Cancelling is a **mutating operation**, so use POST or an authenticated/authorized command endpoint—never let `GET` unexpectedly stop work. Retries of the same cancel command must be handled **idempotently**.

## 8. Arbitrating Races Between Cancellation, Completion, and Worker Claims

A classic bug: the user clicks cancel right as the worker finishes, and both processes write status. If the backend updates `status` solely by `requestId`, the final state could show `CANCELLED` while a live database keeps running.

### 8.1. Using State Guards and Optimistic Concurrency

Illustrative SQL when accepting cancellation from `RUNNING`:

~~~sql
UPDATE self_service_requests
SET status = 'CANCEL_REQUESTED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

Worker attempting completion:

~~~sql
UPDATE self_service_requests
SET status = 'SUCCEEDED',
    status_version = status_version + 1,
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'RUNNING'
  AND status_version = :expected_version;
~~~

The application **checks the actual updated row count**. Only one update at a given version can win. If the worker sees `CANCEL_REQUESTED`, it inspects status and handles stopping/reconciliation; if the request already reached `SUCCEEDED`, the cancel call returns the appropriate outcome without rewriting history.

Cancelling while `QUEUED` and worker `claim` need the **same arbitration**. The system must never simultaneously declare "cancelled before running" and allow a worker to start provisioning from an old message.

### 8.2. Duplicate Events, Late Arrivals, and Lost Worker Leases

- `CancelRequested` events may arrive **multiple times**; consumers check `eventId`, status/version, and cleanup state.
- A worker can lose its lease while a cloud operation keeps running; **losing a lease does not mean the provider call stopped**.
- A new worker may resume compensation using only the **old operation ID and side-effect ledger**, without duplicating mutations.
- Late `ProvisionSucceeded` callbacks must be reconciled against true state and commit order; never push `CANCELLED` back to `RUNNING`.
- Use an outbox or equivalent to persist state transitions and event emission within one consistency boundary.

## 9. Compensation Also Needs Idempotency, Retries, and Reconciliation

Compensation typically triggers right when systems are already failing or disconnected. Thus compensation must be **at least as fault-tolerant as the forward workflow**.

### 9.1. Record Effects Before Forgetting

Every mutating step needs a durable record:

~~~yaml
# Example recording a step that created a resource.
requestId: req_8001
jobId: job_9001
stepId: create-database
operationId: req_8001.create-database.v1
forwardStatus: SUCCEEDED
providerResourceRef: cloud://postgres/pg-8001
resourceOwner: billing-api
createdByRequestId: req_8001
compensation:
  action: delete-created-database
  status: PENDING
  attempt: 0
  lastErrorCode: null
~~~

If a worker crashes **after the cloud created the resource but before saving the result**, the system cannot treat an empty `forwardStatus` as proof of no resource. Search by **provider idempotency token, trusted tags/identity**, and record the reconciliation outcome.

### 9.2. Compensation Retry Rules

- Use **stable identifiers** per request/step/resource; never generate a new operation per retry.
- Auto-retry only **transient** errors like `429`/`503` or network drops when outcome verification exists.
- Apply backoff, jitter, attempt limits, and a recovery deadline.
- Before deleting, verify **the exact resource**, current ownership, dependent objects/data, and guardrails.
- If the provider returns "resource not found," verify appropriately; once confirmed the compensation goal is achieved, mark compensation complete instead of failing forever.
- If impact is uncertain or deletion risks data loss, escalate to `NEEDS_ATTENTION` with owner and evidence—**never retry blindly**.

### 9.3. Conditional Reverse-Order Compensation

Never delete a database before blocking new client connections or verifying data that must be retained. A safer order is:

1. Mark the resource as decommissioning in the catalog so no new dependencies attach.
2. Block new access and revoke **grants/secrets created by the job**.
3. Verify the newly created database still belongs to the request and lacks protected data or dependencies.
4. Delete the database if eligible; verify provider deletion confirmation.
5. Update/retire the catalog record per policy without erasing audit logs.
6. Return quota/reservations, updating cost/cleanup and terminal status.

For resources with complex dependencies, **ordering must follow the dependency graph and safety conditions**, not merely reversing a flat technical step list.

## 10. When Automatic Compensation Is Forbidden

Pause and escalate to an authorized human when safety cannot be guaranteed. Warning signs include:

| Indicator | Why Dangerous? | Handling |
|---|---|---|
| Resource contains user data | Deletion can cause data loss | Retain, evaluate retention/backups, ask for decision |
| Resource was handed over to another service | Ownership/dependencies changed | Inspect catalog/IAM and usage scope |
| Provider did not report create outcome | Resource may exist unobserved | Reconcile by operation ID; avoid blind create/delete |
| Secret already used by another system | Revocation can disrupt out-of-scope consumers | Analyze impact, plan replacement |
| Data migration lacks recovery path | Code rollback won't restore data | Recovery plan approved by data owner |
| Deletion touches shared resources | One compensation hits multiple teams | Block auto-compensation; escalate to resource governance |
| Ownership evidence untrusted or changed | Might delete a resource belonging elsewhere | Do not delete; verify rights/resource |
| Legal/retention hold requires preservation | Violates data policies | Preserve data and follow authorized process |

**"Do not auto-compensate" does not mean "abandon."** Maintain request ID, cleanup status, assignee, alerts, remediation guide, and SLA. If the product offers a "Force Delete" button, make it a **separate administrative action**, never silently bypassing cancellation guardrails.

## 11. Orchestrator Pseudocode Example

~~~text
cancelRequest(requestId, authenticatedActor, idempotencyKey):
    request = authorizeCancelAndLoad(requestId, authenticatedActor)

    if request.status in [CANCELLED, CANCEL_REQUESTED, CANCELLING]:
        return currentCancellationResponse(request)

    if request.status in [SUCCEEDED, FAILED]:
        return conflict("USE_RESOURCE_LIFECYCLE_OR_RECOVERY_ACTION")

    if request.status == PENDING_APPROVAL:
        atomicallyCloseApprovalAndCancel(requestId, idempotencyKey)
        return currentCancellationResponse(requestId)

    if request.status == QUEUED:
        if markQueueCancellationBeforeClaimAtomically(requestId):
            scheduleReservationReleaseOnce(requestId)
            return currentCancellationResponse(requestId)
        # Worker may have just claimed: reload state.

    if request.status == RUNNING:
        requestCancellationConditionally(requestId, idempotencyKey)
        signalWorkerForSafeCheckpoint(requestId)
        return accepted("CANCEL_REQUESTED")

workerAtCheckpoint(jobId):
    job = loadVerifiedJob(jobId)
    if not job.cancellationRequested:
        continueNextStep()

    stopStartingNewSideEffects()
    ledger = loadSideEffectLedger(job.requestId)

    for step in reverseDependencyOrder(ledger):
        outcome = reconcileForwardEffect(step)
        if outcome == NOT_APPLIED:
            continue
        if outcome == UNKNOWN:
            markNeedsAttention(step, "UNKNOWN_PROVIDER_OUTCOME")
            break
        if not compensationGuardsPass(step, currentTrustedContext()):
            markNeedsAttention(step, "COMPENSATION_UNSAFE")
            break
        compensateWithStableOperationId(step)
        verifyCompensationPostconditions(step)

    if allRequiredCleanupVerified(job.requestId):
        transitionConditionally(job.requestId, "CANCELLED")
    else:
        transitionToManualRemediationWithEvidence(job.requestId)
~~~

The pseudocode outlines **logic** and does not automatically solve cross-cloud/API transactions. For `PENDING_APPROVAL`, properly close callbacks; for `QUEUED`, arbitrate the cancel/claim race; for `RUNNING`, wait for active provider calls to settle or reconcile outcomes before compensating. Real systems need permissions, locking/CAS, unique constraints, retries, outbox, deadlines, and reconciliation.

## 12. Defining Success Criteria for Cancellation and Compensation

Never use "worker process exited" to confirm `CANCELLED`. Require **cancellation postconditions**:

1. No new provisioning steps may start for the cancelled request.
2. All previously issued provider operations are recorded or in explicit reconciliation.
3. Resources created **solely by the request** are reclaimed or documented as uncompensable exceptions.
4. Access grants, secrets, and reservations created by the job are handled per plan.
5. The catalog no longer advertises unhanded-over resources as ready for use.
6. Audit captures requester of cancel, reason, timestamps, compensation steps, executor, and outcome.
7. Returned status accurately reflects handled work and remaining residuals.

If the contract defines `CANCELLED` as **no unresolved mandatory side effects**, transition only after those checks pass. If the organization permits a terminal state **with residuals**, clearly expose `remainingResources`, `cleanupStatus`, and accountable owners.

### 12.1. Sample Outcome With Residual Effects

~~~json
{
  "requestId": "req_8002",
  "status": "MANUAL_REMEDIATION",
  "cancellation": {
    "requested": true,
    "reasonCode": "COMPENSATION_UNSAFE"
  },
  "cleanup": {
    "status": "NEEDS_ATTENTION",
    "remainingResourceRefs": ["cloud://postgres/pg-8002"],
    "blockedStep": "delete-created-database",
    "reason": "Resource already holds data requiring review before deletion."
  },
  "support": {
    "correlationId": "corr_8002",
    "ownerTeam": "platform-engineering"
  }
}
~~~

Sensitive info in `remainingResourceRefs` must be filtered per viewer permissions. `GET` should return this business state with HTTP `200 OK` when the query succeeds; do not turn cleanup state into an HTTP error on GET.

## 13. Observing, Auditing, and Operating Cleanup

The IDP should track latency from cancel click to halt, compensation step counts, and residual resources.

| Metric | Question to Answer |
|---|---|
| Cancel request rate by action/template | Where do users commonly misconfigure, or are forms misleading? |
| `CANCEL_REQUESTED → CANCELLED` latency p50/p95 | Does cancellation take too long? |
| Cancellation rate before job start | How many requests stop with zero side effects? |
| Share requiring compensation | Do workflows mutate too early or lack stop checkpoints? |
| Compensation success/failure rate per step | Which compensating step is unreliable? |
| Requests `NEEDS_ATTENTION` / past cleanup deadline | Are orphaned or lingering resources piling up? |
| Residual resources remaining after cancellation | Is quota/cost protection working? |
| Races between `SUCCEEDED` and `CANCEL_REQUESTED` | Are state guards and cancel button UX clear? |
| Retries/duplicate events handled safely | How well does idempotency hold up? |
| Mean compensation duration per resource type | Which operations/providers need tuning? |

In logs/audits, store `requestId`, `jobId`, actor, action, policy/template version, transitions, step ID, provider operation ID, resource ref, compensation status, timestamps, and correlation ID. **Never log passwords, tokens, secret keys, or unfiltered full payloads.**

Provide a platform dashboard highlighting requests stuck in `CANCELLING`, resources with `cleanupStatus=PENDING/FAILED`, compensation retries exceeding thresholds, and exceptions awaiting humans. Alerts must include an owner and event trace link—never a bare "cleanup failed" line.

## 14. Designing the Cancellation User Experience

**Before cancelling**, the portal should show actual status: "Not started," "Provisioning," "Resource already created," or "Cannot cancel via current flow." Show expected impacts like releasing reservations or evaluating newly created resources for cleanup.

**Right after clicking Cancel**, if a job is running, display:

> "Cancellation request received. The system is checking committed changes and will clean up any resources that can be safely reclaimed. You can track progress using your request ID."

**While compensating**, show the active step and last update time. On completion, clearly distinguish "Cancelled and reclaimed," "Stopped with resources needing attention," and "Request completed before cancellation took effect." Never display "Cancelled" before evidence exists.

**For CLI/API**, cancel must return `requestId`, status, and status URL for automation polling; never force clients to submit a new provisioning request to inspect progress. When users want to remove a `SUCCEEDED` resource, guide them to the right **deprovision action** in the service catalog.

## 15. Testing Cancellation and Compensation Boundaries

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| Cancel `PENDING_APPROVAL` | `CANCELLED` | No executable job; late approval callbacks ignored |
| Cancel `QUEUED` before worker claim | `CANCELLED` | Worker creates no resource; reservation released |
| Cancel and worker claim concurrently | Only one branch wins guard | Never both report clean cancel and provision resource |
| Cancel `RUNNING` before first side effect | Stops at checkpoint, cleans up prep | No new resources |
| Cancel with cloud create in-flight | `CANCEL_REQUESTED` and reconcile | Does not infer no resource from timeout |
| Cloud create succeeds, callback lost | Reconcile by stable token/ID | No duplicate or orphaned DB |
| New, empty resource, matching owner | Compensate if policy allows | Provider confirms deletion, quota returned |
| DB holds protected data | `MANUAL_REMEDIATION` | Not auto-deleted; owner and alert recorded |
| IAM grant created by job | Revoke exact grant | Pre-existing permissions unaffected |
| Shared secret version | Never blindly delete | Verify version/dependencies |
| Compensation API returns `503` | Retry with backoff | Never deletes/revokes unrelated objects |
| Compensation worker crashes mid-way | Resume from side-effect ledger | Never double-compensate |
| Requester lacks cancel permission | Rejected | Request unchanged |
| `SUCCEEDED` and cancel occur concurrently | Result decided by CAS/version | Terminal state not overwritten |
| Client sends cancel twice with same key | Same cancel flow | No competing cleanup runs |
| Stale event arrives after `CANCELLED` | Stays terminal | Does not revert to `RUNNING` |
| Job `FAILED` with remaining DB | Separate cleanup/recovery | Not treated as zero side effects |
| Catalog compensation stuck before DB deletion | Catalog reflects actual state | Resource never lost from tracking |
| Quota reservation release fails | Track `cleanupStatus` | Does not claim release succeeded |
| Resource changed owner mid-run | Block auto-deletion | Never mutates wrong team's resource |

Test **simultaneously across API, request store, queue, worker, provider, and catalog**. Inject controlled crashes at key points: before cloud call, after cloud succeeds before saving result, mid-compensation, and on duplicate events. Assert against real infrastructure state, not just HTTP status codes.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Clicking Cancel sets `CANCELLED` immediately | Workers/providers keep running and resources linger | Separate cancel request, stop, compensate, and verify |
| Only sending a process kill signal | Committed cloud effects remain | Side-effect ledger and compensation |
| Deleting all resources matching a name on cancel | Risk deleting another team's data/resources | Verify provider ID, owner, and safety guards |
| Treating DB transaction rollback as cloud rollback | No shared transaction exists | Sagas, outbox, reconciliation, and compensation |
| Running compensation without recording state | Crashes lose track of what was compensated | Persistent compensation ledger |
| Retrying deletes blindly on provider timeout | Can hit altered/reused resources | Idempotency, guards, and reconciliation |
| Deleting a DB after handover to users | Data loss, retention breach | Deprovision action with dedicated controls |
| Treating `FAILED` as zero resources | Orphaned resources and rising costs | Record `remainingResourceRefs` and `cleanupStatus` |
| Allowing late callbacks after cancel | Cancelled requests resurrect | State guards, versions, event dedup |
| Compensating with global admin credentials | Excessive blast radius | Least privilege, target scoping, audit |
| No fallback when compensation is unsafe | Hung requests or reckless auto-deletes | Manual remediation with owner/SLO |
| Measuring only successful job times | Hides cleanup operational cost | Track cancel/compensation metrics |

## 17. Checklist Before Publishing an Action in the Service Catalog

When adding a template or self-service API, the platform team should align on:

1. Who is authorized to cancel requests in each state? Does cancelling require separate approval?
2. Which steps sit before/after **safe checkpoints**? Are any steps non-interruptible?
3. What side effect does each step create, in which system, and how is provider ID saved?
4. Is there a suitable compensating action per side effect? What are its safety guards?
5. Is the **business handover/commit point** defined, after which only deprovisioning applies?
6. When providers time out, which token/identity reconciles created resources?
7. Do compensating steps support idempotency, retries, timeouts, and crash recovery?
8. Are cancel/claim/completion races arbitrated by state guards/versions?
9. When safe deletion is impossible, what are the state, owner, and remediation path?
10. Which postconditions prove `CANCELLED`? Is residual cleanup exposed clearly?
11. Do portal/CLI/API display progress and next actions without leaking secrets?
12. Do audits and metrics help locate orphaned resources and failed compensations?

### Practical Exercise: Cancelling a Preview Environment

The IDP provides **"Create preview environment for pull request."** The workflow holds quota, creates a namespace, deploys workloads, creates a secret version, opens a private endpoint, and registers the preview URL in the service catalog. Previews use mock data and have a 48-hour TTL.

Analyze four scenarios:

- **A:** User cancels while `QUEUED`, before worker claim. The platform must **prevent claims and release reservations**, never running deployment steps.
- **B:** User cancels after creating an empty namespace before deploying workloads. The platform verifies the namespace belongs to the request with no protected dependencies/data, then **deletes the namespace and returns quota** per policy.
- **C:** Worker opens the private endpoint, then disconnects before saving the ID. The platform must **reconcile the endpoint by operation ID/trusted labels**, never assuming uncreated and never deleting arbitrarily by name.
- **D:** Preview is already used by another service for testing and holds data under retention. Cancel arrives after provisioning succeeded. The platform must **respect the handover point and deprovisioning workflow**, never auto-deleting data just because a cancel arrived.

From there, build a `forward step → side effect → compensation → safety guard → postcondition` table, design `POST /v1/requests/{requestId}/cancel`, sketch the state machine, and write a test for the race between `SUCCEEDED` and `CANCEL_REQUESTED`.

**Safe cancellation means knowing exactly where work can stop and what remains to be resolved.** An IDP should report "cancelled" only after meeting published criteria; for uncompensable effects, preserve data, expose status transparently, and assign work to the right owner. This keeps self-service fast and approachable without trading away resource safety, cost control, or developer experience.
