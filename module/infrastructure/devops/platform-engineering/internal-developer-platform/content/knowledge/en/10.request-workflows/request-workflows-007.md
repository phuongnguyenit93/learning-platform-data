# Managing Request Deadlines and Condition Changes While Waiting

In an **Internal Developer Platform (IDP)**, developers can request new services, provision resources, or deploy applications via the service catalog, templates, and self-service API. Some requests run immediately along the **golden path**, while many must wait for approval, an available worker, or infrastructure readiness. During that wait, access permissions, quotas, budgets, security policies, or the target resource itself may change.

Consider a request to "Provision `medium` PostgreSQL for `billing-api` on `staging`": at 09:00, the requester has permissions, quota is sufficient, and the budget owner is notified. At 09:45, the service is transferred to another owning team. At 09:55, the approver clicks **Approve**. If the IDP relies on the 09:00 check to provision the resource at 10:05, it may execute an operation that is **no longer permitted**. Conversely, if the request expires yet the UI still displays "Pending," users will not know whether they must submit a new request.

This lesson in the **Request Workflows** chapter explains how to design **deadlines**, **validity conditions**, and **re-evaluation rules** for self-service requests. The goal is for the IDP to operate like **an internal product**: users know when action is needed, the platform team protects infrastructure, and the system always yields transparent, traceable outcomes.

## 1. Two Questions That Must Be Solved Together

Every pending request must answer:

1. **Is the request still valid in terms of time?** Have the approval window, job start deadline, quota reservation period, and wait thresholds elapsed?
2. **Are the execution conditions still true?** Does the requester still have permission, does the service still exist, does current policy allow it, are budget/quota still sufficient, and is the target configuration still valid?

A time-only check is insufficient. A request may be **unexpired yet stripped of permissions**; conversely, it may **still comply with policy yet be past the allowed start window**.

| Situation at Re-Check | Deadline | Current Conditions | Sensible Action |
|---|---|---|---|
| Just approved, everything still valid | Unexpired | Met | Proceed through admission gate |
| Not yet approved, approval deadline passed | Expired | May still pass | Close pending approval, record `EXPIRED` |
| Approved, but service owner changed | Unexpired | Permissions no longer met | Halt, reject, or require establishing new permissions |
| Approved, but quota was consumed | Unexpired | Provisioning precondition unmet | Hold for handling/bounded retry or report error per contract |
| Policy changed and requires an extra approver | Unexpired | Insufficient approval evidence | Move to **re-approval** workflow |
| Permissions valid, but start deadline passed | Start expired | Met | Do not issue a new job |
| Job started before deadline, then exceeded expected runtime | Start deadline passed | Assess actual state | Apply separate **execution deadline**; never assume request never ran |

**Principle:** a deadline is a **verifiable execution condition**, not merely a time label in the UI.

## 2. Distinguishing Types of Deadlines

Many design bugs begin by storing a single `expiresAt` field without specifying **what** it expires.

| Deadline Type | Meaning | What to Do on Expiration? |
|---|---|---|
| **Approval deadline** (`approvalDueAt`) | Cutoff for an authorized person to approve/deny under the current flow | Close the wait loop; reject late approvals |
| **Start deadline** (`startBefore`) | Cutoff for a new job to begin mutating execution | Prevent unstarted jobs from provisioning |
| **Completion deadline** (`finishBefore`) | Target milestone or hard bound to finish workflow | Inspect progress/effects, apply published timeout/recovery |
| **Reservation expiration** (`reservationExpiresAt`) | How long quota/target reservations remain held | Renew under control or release; never assume quota remains |
| **Approval evidence validity** (`approvalValidUntil`) | Until when a recorded approval may still authorize execution | Re-approve if continuation is needed past this point |
| **Permission/policy check validity** (`decisionValidUntil`) | Freshness limit of an evaluated admission result | Reload trusted sources and re-evaluate |
| **Resource lifetime** (`resourceExpiresAt`) | When a database/namespace/preview environment TTL expires | Dedicated resource decommissioning flow per permissions and data retention |
| **Lookup/idempotency retention** | How long clients can query requests or retry with the same key | Apply retention/key rules per API contract |

**Never conflate these deadlines.** For instance, a preview request might have to **start within 15 minutes**, while a successfully created environment stays **alive for 48 hours**. Using one `expiresAt` for both request and resource makes it easy for workflow authors to accidentally tear down a preview right after provisioning.

### 2.1. Warning SLOs Differ from Hard Deadlines

A request sitting in `QUEUED` for over 5 minutes may breach an operational SLO without **necessarily expiring**. Separate:

- **Warning threshold:** e.g., `queueWarningAfter=5m`. Exceeding it notifies/alerts and triggers investigation.
- **Hard bound:** e.g., `startBefore=10:15Z`. If not validly claimed before this timestamp, the system blocks starting the job.
- **Remediation window:** if a job partially created resources, allow enough time to clean up; expiration does not mean deleting state from the system.

Explicitly state whether a deadline applies to **submission**, **approval**, **start**, or **completion**. "Request expires after 1 hour" is too ambiguous to implement.

## 3. Defining Time Consistently

A deadline contract should specify:

1. **Origin timestamp:** `submittedAt`, `approvalRequestedAt`, `approvedAt`, or `startedAt`.
2. **Duration:** e.g., 60 minutes from entering `PENDING_APPROVAL`.
3. **Absolute timestamp:** `approvalDueAt` computed by the server and stored as a timezone-aware timestamp.
4. **Boundary rule:** when `now >= approvalDueAt`, the approval is considered overdue.
5. **Authoritative clock:** use server/state-store time for decisions, never browser time.
6. **Display timezone:** store and exchange timestamps in UTC ISO 8601; the portal converts to the user's local timezone.

Example:

~~~yaml
# Illustrative timestamps, in UTC.
submittedAt: "2026-12-01T09:00:00Z"
approvalRequestedAt: "2026-12-01T09:00:30Z"
approvalDueAt: "2026-12-01T10:00:30Z"
startBefore: "2026-12-01T10:15:00Z"
finishBefore: "2026-12-01T10:45:00Z"
resourceTtlHoursAfterReady: 48
~~~

In this example, if the approver clicks Approve at **10:00:30Z or later**, the decision is late under the rule above. If the server validly recorded the approval earlier, the downstream workflow must still satisfy `startBefore` and all other constraints.

**Never rely on the approver's device clock** for boundary decisions. Clock skew, network latency, and out-of-order callbacks can produce conflicting outcomes. Decision timestamps must be determined at the state store when applying conditional transitions.

### 3.1. Duration and Deadline Are Not Identical

In applications, a **duration** typically uses a monotonic clock to measure a local wait or timeout; a durably stored **deadline** is an absolute timestamp checked by multiple processes across restarts. Never store a process-local monotonic clock as a shared deadline.

Synchronize server clocks, guard sensitive operations against clock skew, and maintain one consistent decision source—usually the state store. In long database transactions, choose the semantically right time function: in PostgreSQL, `now()` is **transaction start time**, whereas `statement_timestamp()` reflects statement start time. Align whichever timestamp is used across transactions and concurrency policies.

## 4. State Machine for Pending Requests

An action's state set may include:

| Status | Definition | Can Executable Job Be Issued? |
|---|---|---|
| `PENDING_APPROVAL` | Awaiting approver decision before `approvalDueAt` | No |
| `REVALIDATING` | Event/condition arrived to proceed; re-checking context | Not yet |
| `REAPPROVAL_REQUIRED` | Existing approval evidence is insufficient for new policy/context | Not yet |
| `QUEUED` | Passed admission; execution intent saved | May be claimed by worker if start deadline still valid |
| `RUNNING` | Worker validly claimed and is executing | Already running; check timeouts/guardrails as needed |
| `EXPIRED` | Request deadline passed before permitted to start | No |
| `REJECTED` | Permissions/policy forbid or approver denied | No |
| `FAILED` | Workflow failed per contract; error/partial effects recorded | Do not create new job via unconditional retry |
| `SUCCEEDED` | Required postconditions proven | No |
| `CANCELLED` | Cancellation completion criteria met | No |

`REVALIDATING` and `REAPPROVAL_REQUIRED` are **suggested states**. Some platforms keep `PENDING_APPROVAL` as the primary state and add `approvalStatus`/`blockedReason`. Either model works if the API clearly defines it, enforces valid transitions, and makes outcomes clear to users.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> REVALIDATING: Valid approval before deadline
    PENDING_APPROVAL --> EXPIRED: Past approvalDueAt
    PENDING_APPROVAL --> REJECTED: Approver denies
    PENDING_APPROVAL --> CANCELLED: Valid cancel

    REVALIDATING --> QUEUED: Permissions, policy, quota, deadline pass
    REVALIDATING --> REAPPROVAL_REQUIRED: New policy needs extra approval evidence
    REVALIDATING --> REJECTED: Permissions lost / hard guardrail violated
    REVALIDATING --> EXPIRED: Past startBefore
    REVALIDATING --> REVALIDATING: Dependency temporarily unavailable, retry

    REAPPROVAL_REQUIRED --> REVALIDATING: New valid approval within deadline
    REAPPROVAL_REQUIRED --> EXPIRED: Granted deadline elapsed
    REAPPROVAL_REQUIRED --> CANCELLED: Valid cancel

    QUEUED --> RUNNING: Worker claims before startBefore + guard passes
    QUEUED --> EXPIRED: Missed start window
    RUNNING --> SUCCEEDED: Postconditions met
    RUNNING --> FAILED: Error or timeout after reconciliation
    RUNNING --> CANCELLED: Cancel and cleanup verified

    SUCCEEDED --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
~~~

This diagram simplifies **in-flight cancellation**: real implementations typically need `CANCEL_REQUESTED`/`CANCELLING` before `CANCELLED`. Never jump straight from `RUNNING → CANCELLED` on button click before workers/providers stop and cleanup is verified.

### 4.1. Which State Does Each Deadline Govern?

- **Past `approvalDueAt`** while `PENDING_APPROVAL`: transition to `EXPIRED`.
- **Past `startBefore`** while `QUEUED` or not yet cleared to start: reject new claims, mark `EXPIRED`, and release reservations per rules.
- **Past `finishBefore`** while `RUNNING`: trigger inspection, stop/retry/cleanup; never casually mark `EXPIRED` as if infrastructure were untouched.
- **Already `SUCCEEDED`**: never revert to `EXPIRED` just because a request deadline passes; resources have their own lifecycle/TTL.

A system may name the terminal state `TIMED_OUT` instead of `FAILED` with a timeout error code. Publish its exact semantics and cleanup status without erasing side-effect history.

## 5. Conditions That Can Change While Waiting

An admission decision made at 09:00 relies on a **context snapshot** at that moment. The snapshot is useful for auditing, but does not automatically authorize execution at 10:00.

| Changed Condition | Authoritative Source | Action Required on Change |
|---|---|---|
| **Requester's permissions revoked** | IAM/IdP and service catalog ownership | Stop before provisioning; require authorized user to resubmit or regain access |
| **Service changed owner or tenant** | Versioned service catalog | Re-evaluate requester, approver, and resource scope |
| **Policy updated** | Policy engine / published version | Apply version transition rules; active hard guardrails must pass |
| **Quota consumed or reservation expired** | Quota/reservation service | Atomically re-reserve or report insufficient quota |
| **Price estimate or budget changed** | Cost/budget service | Recalculate required approval level |
| **Target resource already exists** | Provider API, inventory, and catalog | Check ownership/config, block duplicate or reconcile |
| **Template/golden path changed version** | Template registry | Verify whether pinned template is still permitted to run |
| **Data classification elevated** | Owned metadata, data governance | Enforce new guardrails; may forbid or require fresh approval |
| **Environment locked during incident** | Operational/environment state | Temporarily block or reject new deployments |
| **Approver lost authority** | IAM/approval service | Do not rely on evidence no longer meeting policy |

Avoid forcing re-approval on every minor change. Categorize **which changes affect permissions and risk**, **which only need technical re-checks**, and **which have zero impact on the request**.

### 5.1. Three Decision Outcomes During Re-Evaluation

**Continue (`CONTINUE`).** Request is unexpired, requester still has permissions, current policy allows it, approvals remain sufficient, and preconditions hold. The system can proceed to prepare the job.

**Require re-approval (`REAPPROVAL_REQUIRED`).** The request content may remain valid, yet requires additional authorized sign-off—for instance, budget exceeds a new threshold, data steward changed, or policy added an approver group. Never assume old approvals cover new risks.

**Stop or deny (`DENY`/`EXPIRED`).** Caller lost permissions, a hard guardrail fails, request expired, or target is disallowed. A prior approval **cannot override** new permission/policy failures.

Beyond these three lies **transient evaluation failure (`INDETERMINATE`)**, such as an unresponsive IAM service. Do not automatically `CONTINUE` and do not issue a permanent `DENY`; retry until an appropriate deadline.

## 6. What Data Must Be Frozen vs. Re-Checked?

Good design separates **immutable intent** from **dynamic context**.

| Information Type | Management Approach | Example |
|---|---|---|
| **Submitted intent** | Stored immutably, normalized, and hashed | `serviceId`, `environment`, `plan`, `resourceName` |
| **Action/template version** | Store version chosen by request; verify still allowed to run | `postgresql-standard-v3` |
| **Approval evidence** | Bound to request digest, scope, approver, deadline, and policy | Approved `medium` plan for `staging` |
| **Permissions/ownership** | Re-read from IAM/catalog before execution | Does requester still manage `billing-api`? |
| **Quota and pricing** | Recompute/reserve at state-owning source | 4 GiB RAM free, current cost |
| **Security guardrails** | Apply active policy per org rules | Database must be private |
| **Target state** | Cross-check inventory/provider and reservations | Has another request taken the DB name? |

If a user wants to change `plan=medium` to `plan=large` while waiting, treat it as **a change of intent** requiring a new request version/digest, fresh policy evaluation, and invalidation of mismatched approvals. Never patch the payload of an already-approved request in place.

### 6.1. When Policy Changes Versions

There is no single policy-migration rule for every IDP; decide explicitly:

1. **New hard guardrails:** must apply to block unexecuted mutations if mandated by org rules.
2. **New approval requirements:** can transition to `REAPPROVAL_REQUIRED` if the request remains eligible for review.
3. **Non-impacting changes:** retain existing approvals once verified they cover all required conditions.
4. **Revoked template:** never run an unapproved template version; upgrade to a newer template only after compatibility checks and approved scope.
5. **Already-running jobs:** never assume automatic rollback is possible. Define dynamic checkpoints and safe handling if policy shifts mid-execution.

Record `evaluatedPolicyVersion`, `evaluatedAt`, reason codes, and a minimal snapshot of evaluated attributes—but **never treat that snapshot as permanent execution authority**.

## 7. At Which Boundaries Should Re-Evaluation Occur?

Suitable checkpoints for a typical workflow:

~~~text
T0. Preflight (user opens form)
    -> Advisory info; may become stale before submit.

T1. Admission (API accepts request)
    -> Authentication, authorization, schema, policy.
    -> May move to PENDING_APPROVAL; no provisioning job yet.

T2. Approval recorded and request about to enter queue
    -> Check deadlines, approvals, IAM, owner, active policy.
    -> Atomically reserve quota/target; create executable job if met.

T3. Worker about to execute sensitive side effect
    -> Check startBefore, job/admission still valid,
       reservation, and mandatory dynamic guards.

T4. Multi-step job running
    -> At key checkpoints, check relevant guardrails
       and handle timeouts/cancellations/cleanup per contract.

T5. Post-provisioning
    -> Verify postconditions, save results and catalog.
~~~

Checking at T2/T3 **does not replace concurrency controls**. Two requests can both read 4 GiB of free quota when each needs 3 GiB. Use atomic reservations/updates, unique constraints, and compensation instead of SELECT-then-assume.

### 7.1. Reserve Quota Early or Right Before Execution?

Weigh two strategies:

- **Reserve at request intake:** reduces post-approval quota failure risk, yet locks capacity throughout approval waits and starves other demand. Requires leases/TTL, separate quota pools, and clean release.
- **Reserve after approval:** avoids locking quota while undecided, yet requests risk losing quota while waiting and failing to execute.

For long approval waits, **reserving right before execution** usually cuts waste. If users need guaranteed quota holds, publish duration, renewal rules, and expiration handling. Never promise "resources are guaranteed" without reliable reservations.

## 8. Race Condition: Approver Clicks Approve Right at Expiration

Consider two concurrent processes:

~~~text
09:59:59.900  Approval API checks req_701 is PENDING_APPROVAL.
10:00:00.000  approvalDueAt arrives.
10:00:00.050  Deadline worker updates request to EXPIRED.
10:00:00.100  Approval API tries to update request to REVALIDATING.
~~~

If both simply read and update unconditionally, the request can "resurrect" from `EXPIRED`. Use **one state store with atomic updates**, combining guards with time checks.

### 8.1. Conditional Updates

Simplified PostgreSQL example:

~~~sql
-- Record approval only if request is still pending and before deadline.
UPDATE self_service_requests
SET status = 'REVALIDATING',
    status_version = status_version + 1,
    updated_at = statement_timestamp()
WHERE request_id = :request_id
  AND status = 'PENDING_APPROVAL'
  AND approval_due_at > statement_timestamp()
  AND status_version = :expected_version;
~~~

The application must inspect the **updated row count**. If zero, reload status, identify which condition failed, and respond accordingly—never overwrite `EXPIRED` with an unguarded `UPDATE`.

The deadline worker needs matching guards:

~~~sql
UPDATE self_service_requests
SET status = 'EXPIRED',
    status_version = status_version + 1,
    updated_at = statement_timestamp()
WHERE request_id = :request_id
  AND status = 'PENDING_APPROVAL'
  AND approval_due_at <= statement_timestamp();
~~~

In production, verify the approver, approval validity, and request status within the same **consistency boundary** as the write. If request state and approval evidence live in separate services, implement proper event/idempotency protocols and reconciliation rather than assuming two illustrative SQL statements form a cross-service transaction.

### 8.2. Deadline Workers Can Run Late

A cron/scheduler scanning every minute might mark a request with `approvalDueAt=10:00` as `EXPIRED` at 10:01. That does not make an approval sent at 10:00:30 valid. **Expiration takes effect at the deadline**, independent of when the cleanup job runs.

Both the approval endpoint and worker claims must enforce the deadline directly. Schedulers only assist with **sweeping state, emitting notifications, and releasing resources**, never acting as the sole deadline guard.

### 8.3. Duplicate and Out-of-Order Events

The same `ApprovalGranted` callback may arrive twice. An `ApprovalExpired` event may arrive after the request already reached `QUEUED`. The system needs:

- Event IDs and idempotent consumers to avoid recording duplicate approvals/jobs.
- State versions/optimistic concurrency or equivalent mechanisms.
- Valid transition rules: never let a late callback move `EXPIRED` back to `QUEUED`.
- Transition history with actor, reason code, and trusted timestamp.
- Outbox or equivalent when persisting requests and publishing broker events.

## 9. Sample Deadline Contract for a Self-Service Action

Suppose **"Provision PostgreSQL for `billing-api` on `staging`"** requires budget owner approval.

~~~yaml
# Pseudoconfiguration: explains contract, not a specific tool's schema.
action:
  id: database.postgresql.provision
  version: 2
  template: postgresql-standard-v3
  execution: asynchronous

request:
  allowStartWithinMinutes: 75
  approval:
    requiredWhen: "environment == staging && plan == medium"
    dueWithinMinutes: 60
    approverRole: service-budget-owner
    forbidSelfApproval: true
    bindToRequestDigest: true
  execution:
    finishWithinMinutesFromSubmission: 105
    timeoutsRequireReconciliation: true

admission:
  check:
    - authenticatedCaller
    - serviceOwnership
    - hardGuardrails
    - currentPolicy
    - quotaAndTarget
    - requestDeadline
    - approvalEvidence
  onChangedOwnership: deny
  onPolicyNowRequiresMoreApproval: requireReapproval
  onHardGuardrailViolation: deny
  onQuotaTemporarilyUnavailable: retryUntilStartDeadline
  onIndeterminatePolicy: blockAndRetryWithinDeadline

worker:
  claimOnlyBeforeStartDeadline: true
  recheckDynamicGuardsBeforeSideEffects: true
  resourceIdentityStableAcrossRetries: true
  cleanupOnTimeoutOrCancellation: controlled

resource:
  ttlHoursAfterReady: 48

audit:
  record:
    - requestId
    - requestDigest
    - approvalDueAt
    - startBefore
    - evaluatedPolicyVersion
    - lastValidatedAt
    - decisionAndReason
    - approvalEvidenceId
    - jobId
    - correlationId
~~~

This model separates **60 minutes to approve**, **75 minutes to start**, **105 minutes to finish** (from submission), and **48 hours to retain the resource once ready**. Numbers are illustrative; tune them to SLOs, risk, and operational capacity.

If the approval window is extended by 30 minutes, check whether `startBefore` and `finishBefore` remain sensible. Never shift all deadlines automatically just because one time field changed.

## 10. Designing Self-Service APIs to Surface Deadlines Clearly

On request creation, the API should return a **tracking ID** and the deadlines users need to know.

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 0f317bfc-2897-4eac-9c56-45b688e12210
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium"
}
~~~

Hypothetical response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_701
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_701",
  "status": "PENDING_APPROVAL",
  "statusUrl": "/v1/requests/req_701",
  "submittedAt": "2026-12-01T09:00:00Z",
  "deadlines": {
    "approvalDueAt": "2026-12-01T10:00:00Z",
    "startBefore": "2026-12-01T10:15:00Z",
    "finishBefore": "2026-12-01T10:45:00Z"
  },
  "approval": {
    "reasonCode": "STAGING_COST_APPROVAL",
    "approverRole": "service-budget-owner"
  }
}
~~~

`202 Accepted` only confirms request intake, **not that resource provisioning has started**. Users poll `GET /v1/requests/req_701` for status. Lookup permissions must rely on current identity/ownership, not merely knowing the ID.

### 10.1. When Conditions Have Changed

If `billing-api` changes owner while waiting, the result may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "requestId": "req_701",
  "status": "REJECTED",
  "reason": {
    "code": "OWNERSHIP_CHANGED",
    "message": "Permission to request resources for this service has changed.",
    "nextAction": "Check the current owner and submit an appropriate request."
  },
  "decision": {
    "lastValidatedAt": "2026-12-01T09:55:00Z",
    "policyVersion": "policy-12"
  },
  "isTerminal": true
}
~~~

A `REJECTED` request remains queryable to understand why, yet GET `200` does not mean the background task succeeded. HTTP `200` here confirms **the status query succeeded**.

### 10.2. When Re-Approval Is Required

If a new policy requires additional confirmation from the data owner:

~~~json
{
  "requestId": "req_702",
  "status": "REAPPROVAL_REQUIRED",
  "reason": {
    "code": "ADDITIONAL_DATA_APPROVAL_REQUIRED",
    "message": "Current policy requires additional approval for this configuration."
  },
  "approval": {
    "requiredRoles": ["service-budget-owner", "data-owner"],
    "receivedRoles": ["service-budget-owner"],
    "newDueAt": "2026-12-01T10:30:00Z"
  },
  "jobId": null
}
~~~

A new deadline must be granted **by an authorized policy decision**, not auto-generated because a request waited long. If `newDueAt` exceeds `startBefore`, the system must either adjust start bounds together or clarify that the start window will expire even while waiting for approval.

### 10.3. Should Extensions Be Allowed?

You can provide `POST /v1/requests/{requestId}/extend` where permitted, while checking:

- Who is authorized to request or approve an extension?
- Is extension allowed in `PENDING_APPROVAL`, `REAPPROVAL_REQUIRED`, or `QUEUED`?
- Are there maximum caps, extension counts, or reservation budgets?
- Must permissions, policy, quota, and approval evidence be re-evaluated?
- Can an `EXPIRED` request be extended, or must a new request be submitted?

**Do not allow extending from `EXPIRED` by default.** If reopening is supported, make it an explicit conditional transition with dedicated auditing rather than patching `expiresAt` in place and hiding history.

## 11. Workers Must Enforce Deadlines at Start and During Execution

### 11.1. Claiming a Job Before `startBefore`

When a worker pulls a job from a queue, it must verify:

1. The job belongs to a request that passed admission and required approvals.
2. State permits claiming; the request is neither cancelled nor expired.
3. `now < startBefore` according to the authoritative clock.
4. Permissions, policy, quota reservation, and target remain valid as required.
5. Claim/lease is recorded atomically so two workers cannot both claim and mutate.

If the deadline has passed, the worker **must not provision resources just because a message sat in the queue**. It logs the reason, transitions the request per the state machine, and releases reservations when safe.

### 11.2. Exceeding `finishBefore` While Running

Do not conclude no resource exists simply because the clock crossed a deadline:

~~~text
10:14:50 Worker validly starts creating database before startBefore.
10:15:00 startBefore passes; job still RUNNING.
10:45:00 finishBefore arrives.
10:45:02 Cloud API has not responded yet; it may have created the database.
~~~

Timeout handling should:

1. Record that the deadline elapsed and stop issuing **unsafe new steps**.
2. Query the provider/workflow via stable resource ID or idempotency token.
3. Decide whether to keep waiting, retry, request cancel, or enter recovery.
4. Record `FAILED`/`TIMED_OUT` or recovery status per contract, including `cleanupStatus`.
5. Never delete resources that might hold data purely on the assumption "the request timed out."

Many systems offer a **cleanup grace period** after timeout; that window is for resolving partial side effects, **not extending permission to run new provisioning steps**.

### 11.3. Permission Changes While a Job Is Running

For long workflows, mid-flight permission revocation needs an explicit policy. One approach is re-checking at **sensitive mutation boundaries**: before opening networking, issuing secrets, modifying IAM, or promoting to production. If a new hard guardrail trips, halt the next step and transition to recovery safely.

Not every permission change can undo already-committed effects; reflect this in **audit** and **cleanup/reconciliation** instead of rewriting request history as "never ran."

## 12. Pseudocode for Managing Deadlines and Dynamic Conditions

The model below illustrates combining deadlines with admission. It is not directly runnable code.

~~~text
onApprovalReceived(requestId, approver, evidence):
    request = loadRequestForConditionalTransition(requestId)

    if request.status != PENDING_APPROVAL:
        return currentState(request)

    if serverNow() >= request.approvalDueAt:
        expireIfStillPending(requestId)
        return EXPIRED

    if not verifyApproverAndEvidence(approver, evidence, request.digest):
        return rejectApproval("INVALID_APPROVAL")

    recordApprovalOnce(evidence)
    transitionConditionally(request, REVALIDATING)
    scheduleRevalidation(requestId)

revalidateBeforeQueue(requestId):
    request = loadRequest(requestId)

    if request.isTerminal:
        return request.status
    if serverNow() >= request.startBefore:
        return expireIfNotStarted(requestId)

    context = loadCurrentIAMCatalogPolicyQuota(request)
    if context.unavailable:
        return blockAndRetryBeforeStartDeadline(requestId)

    if not authorizeRequest(request, context):
        return reject(requestId, "PERMISSION_REVOKED")
    if hardGuardrailFails(request, context):
        return reject(requestId, "CURRENT_POLICY_DENIED")

    approvals = evaluateRequiredApprovals(request, context)
    if not approvalsCoveredByCurrentEvidence(approvals, request):
        return markReapprovalRequired(requestId)

    reservation = reserveQuotaAndTargetAtomically(request, context)
    if reservation.failed:
        return handleNoQuotaOrTargetConflict(requestId)

    return saveExecutableJobAndOutboxConditionally(
        requestId, reservation, currentPolicyVersion
    )

workerClaim(jobId):
    job, request = loadJobAndRequest(jobId)
    if not canClaimAccordingToStateAndDeadline(request, serverNow()):
        return rejectClaimAndReconcile(jobId)

    verifyDynamicGuardsAndReservation(job, request)
    claimWithLeaseAndVersion(jobId)
    executeStepsIdempotentlyWithTimeoutAndReconciliation()
~~~

The pseudocode simplifies storing approvals and state in one transaction, handling concurrent requests, fallback policies, and distributed quotas. In production, protect every **read-then-write** with transactions, CAS/versions, unique constraints, or equivalent safeguards.

## 13. Traceability and Deadline Observability

Maintain a change history explaining why a request waited, got extended, was rejected, or expired.

| Field | Meaning |
|---|---|
| `requestId`, `actionId`, `requestDigest` | Identifies normalized intent |
| `submittedAt`, `approvalDueAt`, `startBefore`, `finishBefore` | Lifecycle-governing timestamps |
| `status`, `statusVersion`, `lastTransitionAt` | Current state and update ordering |
| `evaluatedAt`, `evaluatedPolicyVersion` | Policy and timestamp used for decision |
| `ownerVersion` or catalog ref | Ownership evidence at decision time |
| `approvalEvidenceId`, `approvedAt` | Approval bound to specific intent |
| `reservationId`, `reservationExpiresAt` | Quota/target reservation state |
| `reasonCode`, `previousStatus`, `actor` | Explains state transition |
| `correlationId`, `jobId`, `cleanupStatus` | Supports tracing and partial-effect handling |

Never log secret values, tokens, or unfiltered sensitive payloads. Restrict audit read access and guard history against tampering.

### 13.1. Metrics to Track

| Metric | Operational Question |
|---|---|
| Expiration rate by deadline type | Is the bottleneck in approval, queue, or execution? |
| p50/p95 time in `PENDING_APPROVAL` | Who are requests waiting on and for how long? |
| `REAPPROVAL_REQUIRED` rate and reason codes | How often do policies/ownership change mid-wait? |
| Requests rejected due to permission changes | Is IAM re-evaluation catching revocations effectively? |
| Expired or long-held reservations | Are holds artificially starving quota? |
| Worker claims blocked by `startBefore` | Do queue or worker capacities meet demand? |
| Jobs past `finishBefore` with partial resources | Should recovery/cleanup improve? |
| Scheduler delay detecting expirations | How stale is displayed status? |
| Late/duplicate approval callback rate | Should notifications or event logic improve? |
| Extension request rate | Are default deadlines realistic for users? |

Measure **approval wait time** separately from **queue time** and **worker execution time**. If an action regularly expires awaiting approval, adjust thresholds, improve approval routing, or automate low-risk cases under pre-approved policy; blanket extensions merely hide bottlenecks.

## 14. User Experience: Showing Both Deadlines and Causes

A good portal/CLI clarifies **what the user should do next**, rather than dumping raw timestamps.

| Status / Situation | Information to Display |
|---|---|
| `PENDING_APPROVAL` | Authorized approvers/group, reason, remaining time, cancel option |
| 10 minutes before approval deadline | Nudge the right approver; warn requester of expiration risk |
| `REVALIDATING` | "Re-checking permissions, policy, and quota" |
| `REAPPROVAL_REQUIRED` | Which condition changed, which extra approver is needed, new deadline if any |
| `QUEUED` near `startBefore` | How long queued, risk of expiring, and tracking link |
| `EXPIRED` | Which deadline passed, whether resubmission or extension is allowed per policy |
| `RUNNING` past expected runtime | "Checking progress/remediating"; avoid claiming failure prematurely |
| `FAILED` due to timeout | Error code, cleanup progress, potentially created resources, support path |

Display local time in UI while keeping timezone-aware timestamps in the API. For example: "Approval due: 17:00 on 01/12/2026 (GMT+7)" corresponds to `2026-12-01T10:00:00Z`. Browser countdown timers are purely visual; real enforcement lives on the server.

When a user reopens a page after expiration, the portal calls `GET` for a fresh snapshot instead of trusting a stale countdown cached in the browser.

## 15. Test Suite for Deadlines and Changing Conditions

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| Approve before `approvalDueAt`, permissions/policy pass | `REVALIDATING` then possibly `QUEUED` | One job after re-check |
| Approve exactly at `approvalDueAt` | Overdue per `now >= deadline` | No job created |
| Approve after deadline before scheduler sweep | Rejected as overdue | Request not revived |
| Expiry scheduler and approval callback race | Only one valid transition wins | Accurate `statusVersion` and audit |
| Approval callback arrives twice | Does not create two approvals/jobs | Event/request deduplication |
| Requester permissions revoked after submission | Blocked from running | Reason `PERMISSION_REVOKED` |
| Service changes owner, old approver invalid | Re-check and re-approve/reject per policy | Out-of-scope approval not reused |
| Policy adds a hard guardrail | Rejects newly violating operation | Does not provision under old policy |
| Policy adds an approver | `REAPPROVAL_REQUIRED` | Job not issued yet |
| Quota exhausted while waiting | Never exceeds quota | Safe reservation/unique target |
| Reservation expires before worker claim | Renew safely or reject claim | Stale reservation not used |
| Worker claims before `startBefore` | Can start if guards pass | Claim/lease timestamp saved |
| Worker claims at or after `startBefore` | Do not start new mutations | `EXPIRED`/accurate reason |
| Job started before `startBefore`, still running after | Do not mark `EXPIRED` for start bound | Enforce `finishBefore` separately |
| Provider times out after creating resource | Reconcile before retry/fail | No duplicate DB created |
| `finishBefore` exceeded, cleanup still running | Clear error and cleanup info | No lost resource tracking |
| Valid extension while `PENDING_APPROVAL` | Save new deadline and authorized decision | IAM/policy re-check, audit |
| Unauthorized user requests extension | Rejected | Deadline unchanged |
| `EXPIRED` request resent with same key | Returns old request per idempotency contract | Does not accidentally create new job |
| GET on expired request | Returns terminal state and next steps | Does not leak out-of-scope requests |

Boundary tests near deadlines require **controllable test clocks** or proper time-injection hooks rather than long sleeps hoping to hit exact milliseconds. Inspect DB state, outbox/queue, reservations, and real resources, as HTTP responses can look right while workers still misbehave.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One `expiresAt` for approval, execution, and resource TTL | Premature deletion or overdue execution | Separate deadlines by object and event |
| Checking deadlines only in the UI | API/workers can execute past deadline | Enforce server-side at transitions and claims |
| Using client device time | Clock skew and delayed callbacks cause wrong results | Decide via authoritative server clock |
| Relying solely on cron to detect expiration | Gap before the next sweep | Check deadlines directly in API/workers |
| Skipping IAM/policy re-checks post-approval | Permissions or guardrails may have changed | Revalidate before job and at key checkpoints |
| Holding quota indefinitely without leases | Locks capacity, raises opportunity cost | Reservation TTL, renewal, and clean release |
| Checking quota without atomic reservation | Two requests fight for final quota | Atomic reservations/updates |
| Auto-extending requests lacking approvers | Masks bottlenecks and bypasses policy | Authorized, bounded, audited extensions |
| Assuming deadline expiry means no resource exists | Leaks partially created resources | Reconcile and clean up per actual effects |
| Running revoked templates from stale snapshots | Executes risky configuration | Verify allowed version prior to execution |
| Late callbacks overwriting `EXPIRED` | Expired requests restart | State guards/CAS/versions, event dedup |
| Returning `DENY` for all policy-source errors | Users think permissions are permanently lost | Separate `INDETERMINATE` and bounded retries |

## 17. Design Checklist Before Publishing an Action in the Service Catalog

For any self-service action, answer:

1. What deadlines govern **approval wait, start, completion, reservation, and resource TTL**?
2. Which timestamp anchors each deadline, who sets it, and are extensions bounded?
3. Is the exact boundary rule `now < deadline` or another relation?
4. Which policies/ownership/quotas/templates can change while waiting, and what is the **authoritative source**?
5. Which request digest, approver, scope, and validity period bind approvals?
6. When policy versions change, when are old approvals kept, re-evaluated, or rejected?
7. When must revalidation run: before queue, before worker claim, or before sensitive steps?
8. Are quota/target reservations atomic, TTL-bound, and safely released?
9. How are late scheduler sweeps, duplicate events, and near-deadline approvals arbitrated?
10. If a running job times out, how do idempotency, reconciliation, and cleanup operate?
11. Do the API and portal show reasons, deadlines, and **next actions** clearly?
12. Do audits and metrics prove decisions and catch stuck requests?

### Practical Exercise: Preview Environment Pending Approval

The platform team offers **"Create preview environment for pull request."** The standard template uses mock data, private networking, and a 48-hour resource TTL. Previews exceeding CPU thresholds may request approval; approval due in 30 minutes, start deadline 45 minutes, completion deadline 60 minutes from intake.

Analyze four cases:

- **A:** Request approved at minute 12; ownership and quota pass. **Revalidate, reserve target, and enqueue the job** if all other checks pass.
- **B:** Approver clicks Approve at minute 31. **Reject the overdue approval**, even though no job exists yet.
- **C:** Request approved at minute 20, but repository changed owner at minute 18. **Re-check permissions**, deny or require appropriate authorization flow; do not execute from stale snapshots.
- **D:** Worker validly starts at minute 40; by minute 60 the cloud operation has not answered. **Reconcile provider and actual effects** without assuming nothing was created; apply timeout/cleanup per policy.

Extend the scenario with a policy update at minute 15 requiring Security group approval for previews using a specific data type. Propose `REAPPROVAL_REQUIRED`, define a new deadline if permitted, and write tests for the race between the approval callback and the expiry scheduler.

**Pending requests do not keep their original context frozen forever.** When an IDP defines clear deadlines and **re-evaluates dynamic conditions before creating jobs**, developers get understandable statuses while the platform team blocks unauthorized, over-quota, or policy-violating actions. This model keeps self-service fast, consistent, and auditable in practice.
