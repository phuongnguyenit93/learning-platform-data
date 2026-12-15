# Request Status in Access Requests: Tracking From Proposal to Effective Access

**Request status** indicates **which stage an access request is in, how far processing has progressed, which actor or system must act next, and whether the outcome has been verified**. In Identity and Access Management (IAM), requests begin when an employee asks for application access, additional roles, temporary privileges, or revocation of unneeded permissions.

For example, employee An submits request `AR-2048` to read financial reports. Her manager approves at 09:10, yet the reporting app has not received the entitlement because a connector is failing. **An approved request does not mean An has been granted access**, let alone prove An **can actually read the right data**. Accurate statuses must reflect that gap so requesters, approvers, and operations are never misled.

This lesson belongs to the **Access request** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The module centers on the **Joiner–Mover–Leaver (JML) identity lifecycle**: verifying identities, creating accounts and granting access, reviewing on role changes, and revoking when relationships end—connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. Request status management bridges **approval workflows** and **target-level access evidence**.

After this lesson, you will be able to design an Access Request state machine, distinguish request status from approval and entitlement statuses, define valid transitions, handle multi-target systems, manage errors/retries/cancellations/expirations, track SLAs, resolve late events, and reconcile outcomes across JML.

## 1. Why Manage Request Status?

In large organizations, access requests pass through multiple parties:

- **Requester** describes the justification and access scope.
- **Beneficiary** receives access (may match the requester or be another identity).
- **Direct manager, app owner, data owner, or Security** checks conditions and approves.
- **IAM/IGA workflow** evaluates policies, dispatches provisioning jobs, and tracks results.
- **IdP, directory, SCIM connector, or app API** modifies accounts, groups, roles, or entitlements.
- **Target system** reflects observable state and live access capability.
- **Audit team** traces basis, timestamps, and outcomes.

Having only `Pending` and `Done` causes serious issues:

| Situation | If Only "Done" Exists | Consequence |
| --- | --- | --- |
| Approver consented | Marked done before calling connector | User assumes access already works |
| SCIM API accepted request asynchronously | Treated as completely provisioned | SaaS permissions may not have changed yet |
| One of three targets failed | Reported overall success | Partial or missing access goes unnoticed |
| Request canceled mid-provisioning | Unclear which permissions landed | Residual access after cancellation |
| Role provisioned yet token/session stale | Entitlement exists in directory | User locked out or retains old privileges |
| Employee resigned while request pending | Old approval still executes | Access re-granted post-Leaver |
| Connector unresponsive | Arbitrarily marked failed or succeeded | Retries duplicate grants or drop remediation |

**The goal of request status is telling the truth about progress and verification**, not polishing a ticket tracker UI.

## 2. Request Status Is Not Account Status

Four distinct objects must be separated:

| Object | Example Statuses | Question It Answers |
| --- | --- | --- |
| **Access Request** | `SUBMITTED`, `AWAITING_APPROVAL`, `PROVISIONING`, `FULFILLED` | Where is the grant/change/revoke workflow? |
| **Approval Decision** | `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED` | What did authorized reviewers decide? |
| **Account / Entitlement** | `ACTIVE`, `DISABLED`, `PRESENT`, `REMOVED` | Does the account/permission exist at the target? |
| **Effective Access** | `ALLOWED`, `DENIED`, `UNKNOWN` | Can the subject perform the action on the actual resource? |

Example:

```text
Request AR-2048:
  Request status       = PROVISIONING
  Manager approval     = APPROVED
  Application approval = APPROVED
  IdP group assignment = PRESENT
  SaaS application role= UNKNOWN
  Effective API access = UNKNOWN
```

Here, there is **no basis** to claim "access fully granted." The IdP holding a new group does not prove the SaaS applied the role; the SaaS holding the role does not prove all APIs or resources enforce the right scope.

### Request Status and Grant Status Have Different Lifecycles

An **access request** may have finished last month while the resulting **grant** remains active or expires today. Never flip a historical access request from `FULFILLED` to `REJECTED` simply because access was later legitimately revoked. Instead, create/record a **linked revocation event or revocation request** and manage grant lifecycles independently.

Example:

- `AR-2048`: report-read request → `FULFILLED` at 09:20.
- `GRANT-881`: resulting permission → `ACTIVE` from 09:20 to 18:00.
- `RV-301`: expiration revocation job → `PROVISIONING` then `FULFILLED`.
- `GRANT-881`: permission → `REVOKED` after verification.

History accurately shows **the grant request succeeded**, followed by **proper scheduled revocation**, instead of overwriting history into misleading states.

## 3. Status Model for an Access Request

No single status enum is mandated across all IAM products. Below is a **reference model** adaptable to policies and platforms.

| Status | Meaning | Operational Significance |
| --- | --- | --- |
| `DRAFT` | Draft | Not formally submitted; editable per permissions |
| `SUBMITTED` | Submitted | Request ingested and assigned a tracking ID |
| `VALIDATING` | Validating | Checking identity, eligibility, scope, SoD, and inputs |
| `NEEDS_INFO` | Needs information | Awaiting requester clarification/valid supporting docs |
| `AWAITING_APPROVAL` | Awaiting approval | Pending one or more authorized decisions |
| `APPROVED` | Approved | Valid granting basis at decision step; **does not prove access provisioned** |
| `REJECTED` | Rejected | Approval or policy forbids executing request |
| `PROVISIONING` | Provisioning | Connector or operator applying changes |
| `VERIFYING` | Verifying | Reading back account/entitlement or probing approved path |
| `FULFILLED` | Fulfilled and verified | **Mandatory** targets reached desired state with evidence |
| `PARTIAL` | Partially fulfilled | Some targets succeeded; mandatory targets remain incomplete |
| `FAILED` | Failed | Workflow could not complete per criteria; requires handling |
| `CANCELLED` | Canceled | Workflow stopped validly; any partial side effects handled |
| `EXPIRED` | Expired | Can no longer execute from stale approval/request |

**This list is a reference convention**, not standard values of SCIM, OAuth/OIDC, ITSM, or any specific IdP. Standardize **per-status semantics**, transition permissions, and multi-target aggregation rules.

### 3.1. Status Groups

Grouped by management phase:

- **Preparing/gathering data:** `DRAFT`, `SUBMITTED`, `VALIDATING`, `NEEDS_INFO`.
- **Decision-making:** `AWAITING_APPROVAL`, `APPROVED`, `REJECTED`.
- **Executing:** `PROVISIONING`, `VERIFYING`, `PARTIAL`.
- **Workflow termination:** `FULFILLED`, `REJECTED`, `CANCELLED`, `EXPIRED`, and `FAILED` if defined as terminal by policy.

**`FAILED` is not always permanently terminal.** Some systems allow retrying failed requests; others require a new attempt or fresh request after fixing errors. **Separate authorized retries** from sneaking a previously rejected request back into execution.

## 4. Reference State Machine

```mermaid
flowchart TD
    D[DRAFT] --> S[SUBMITTED]
    S --> V[VALIDATING]
    V --> N[NEEDS_INFO]
    N --> V
    V --> A[AWAITING_APPROVAL]
    V --> R[REJECTED by policy]
    A --> P[APPROVED]
    A --> R
    P --> G[PROVISIONING]
    G --> C[VERIFYING]
    C --> F[FULFILLED]
    G --> H[PARTIAL]
    C --> H
    G --> X[FAILED]
    C --> X
    H --> G
    X -.->|Authorized retry| G
    S --> K[CANCELLED]
    N --> K
    A --> K
    P --> K
    A --> E[EXPIRED]
    N --> E
    P --> E
```

Intentionally simplified diagram:

1. **Canceling after provisioning dispatch** requires stopping work/rollback or dedicated revocation tasks—not just flipping the label to `CANCELLED`.
2. If policy, identity, or entitlement changes post-approval, the workflow must **revalidate** before executing.
3. A multi-approver request stays in `AWAITING_APPROVAL` even after **one approver approves** while others remain pending.
4. If one target succeeds and another fails, overall status should be `PARTIAL`, never `FULFILLED`.
5. Never flip a `REJECTED` request to `APPROVED` due to worker retries or replayed stale events.

### Terminal State Principles

A **terminal** state prevents normal continuation of the request. For instance, `REJECTED`, `CANCELLED`, or `EXPIRED` must never revert to `PROVISIONING`. If appeals, scope edits, or resubmissions are allowed, issue a **new linked request version** or use a strictly authorized and audited reopen flow.

For `FAILED`, define precisely whether it is terminal or retryable. Regardless of naming, **never retry once approval has expired, the subject became a Leaver, or the entitlement basis ended**.

## 5. State Transitions Require Valid Events and Authorized Actors

Do not let clients call `PATCH status=FULFILLED` arbitrarily. Every transition must be driven by **a valid event, an authorized actor, and pre-transition invariants**.

| Transition | Event/Basis | Who or What May Execute? |
| --- | --- | --- |
| `DRAFT → SUBMITTED` | Requester confirms content | Authorized requester |
| `SUBMITTED → VALIDATING` | Workflow ingests request | IAM/IGA workflow |
| `VALIDATING → NEEDS_INFO` | Missing mandatory data | Workflow/authorized owner |
| `NEEDS_INFO → VALIDATING` | Info supplemented and resubmitted | Requester and workflow |
| `VALIDATING → AWAITING_APPROVAL` | Complete data, eligible for review | Policy/validation service |
| `AWAITING_APPROVAL → APPROVED` | All mandatory approvals valid | Approval orchestration |
| `AWAITING_APPROVAL → REJECTED` | Denial decision or policy block | Authorized approver/decision service |
| `APPROVED → PROVISIONING` | Revalidation passed and job dispatched | Provisioning orchestrator |
| `PROVISIONING → VERIFYING` | Mandatory tasks processed, awaiting verification | Connector/workflow |
| `VERIFYING → FULFILLED` | Mandatory target states verified | Verification/reconciliation service |
| `PROVISIONING → PARTIAL` | Partial results, some targets unmet | Orchestrator from target outcomes |
| `AWAITING_APPROVAL → EXPIRED` | Decision deadline passed | Policy-driven workflow scheduler |
| `… → CANCELLED` | Valid cancellation, no pending work or side effects handled | Request owner/controlled workflow |

**Never expose an API letting arbitrary users mutate statuses directly**, especially `APPROVED` and `FULFILLED`. Those states govern access and audit reporting and must be protected like administrative operations.

### Invariants: Rules That Must Always Hold

A reliable state machine maintains invariants:

- `APPROVED` occurs only when all **mandatory** approvals are valid with zero blocking denials.
- Never dispatch provisioning if the account/identity is locked or ineligible.
- `FULFILLED` occurs only once all **mandatory** targets are verified in their desired states.
- `REJECTED` and `EXPIRED` never accidentally trigger provisioning via stale events.
- Executed work never loses traceability just because a request was canceled.
- Every transition logs actor, timestamp, reason, and version.
- Never assign status blindly by **callback arrival order** when callbacks can reorder or duplicate.

## 6. Validation: Pre-Approval Checks

The `VALIDATING` state checks far more than JSON schema completeness. IAM must confirm **the request makes sense and has sufficient basis for review**.

Key checks:

1. **Identity:** Who are requester and beneficiary? Mapped to stable identity IDs?
2. **Standing:** Are HR, contractor, partner, or workload relationships active?
3. **Resource and scope:** Do the application, role, tenant, environment, and data exist?
4. **Entitlement catalog:** Is the permission defined, owned, and risk-classified?
5. **Existing access:** Does the beneficiary already hold equivalent access? Need deduplication or scope expansion?
6. **SoD:** Does the new permission create maker–checker, admin–audit, or other role conflicts?
7. **Timing:** Does requested duration sit within policy bounds?
8. **Task basis:** Are required tickets/changes/tasks or privileged justifications present?
9. **Policy:** Is the action barred by tenant, HR, data classification, or privileged governance rules?
10. **Completeness:** Are trusted attributes/sources and data versions sufficient to decide?

**Missing data does not equate to rejection due to user risk**, nor is it **an excuse to grant immediately**. Depending on the gap, keep in `NEEDS_INFO`, `VALIDATING`, or reject per policy—categorize causes to prevent misprovisioning.

### Two Distinct Paths: Information Requests vs. Rejection

- **`NEEDS_INFO`:** remediable without altering core intent (e.g., missing scope notes or ticket ID).
- **`REJECTED`:** policy or approver concludes access is disallowed (e.g., unpermitted SoD conflict).

Never leave requests in `NEEDS_INFO` **indefinitely** or use it to silently bypass Deny. Enforce timeouts and clear next-step guidance.

## 7. Approval: Multiple Approvers and Aggregate Status

Requests may require different approval steps depending on risk:

| Permission Type | Potential Approval Basis | Example |
|---|---|---|
| Policy-permitted baseline access | Auto-approval post-validation | `employee-portal.read` for ACTIVE Joiner |
| Team-scoped data access | Manager or data owner | Team internal reports |
| Risky application role | Application owner | `crm.export` |
| Financial privileges | Manager and business owner, SoD check | `payment.approve` |
| Privileged access | System owner, Security, JIT/PAM per policy | Production deploy in change window |
| Workload API grant | API owner and workload owner | `billing.write` for service principal |

Example request with two mandatory approvals:

```yaml
requestId: AR-2048
requestStatus: AWAITING_APPROVAL
approvals:
  - step: manager
    required: true
    status: APPROVED
    approverIdentityId: iam-manager-17
  - step: data-owner
    required: true
    status: PENDING
    approverIdentityId: iam-owner-29
```

**One completed approval does not move the request to `APPROVED` while another mandatory approval remains pending.**

Verify **the approver retains authority at decision time**, not merely when the request was created. Under SoD, requesters or beneficiaries may be barred from self-approving.

### Approvals Bind to the Exact Approved Scope

If an approver approves **read-only** for 7 days, IAM must never interpret that as **read-write** for 30 days. Material edits to entitlement, target, scope, expiry, risk tier, or beneficiary normally mandate **revalidation and re-approval** per policy.

Good approvals capture **a snapshot of scope, policy version, and decision window**, not merely a boolean `approved=true`.

## 8. Approved Differs From Provisioned and Fulfilled

This is the most commonly confused boundary in the entire workflow.

| Milestone | What Can Be Claimed | What Cannot Be Assumed |
|---|---|---|
| `APPROVED` | Valid current approval exists for specific scope | Access exists in IdP or application |
| `PROVISIONING` | Grant/change work is in flight | Target has applied changes |
| Connector HTTP 200/202 | Endpoint accepted/processed request per contract | Access is effective across all nodes/sessions |
| `VERIFYING` | System is reading back target state | All mandatory permissions completed |
| `FULFILLED` | Mandatory targets meet designed verification criteria | Access lasts forever or needs no review |
| Grant `ACTIVE` | Recorded as effective in grant lifecycle | Every API path permits; PEP/policy checks still apply |

Example timeline:

```text
09:00 SUBMITTED
09:02 VALIDATING
09:05 AWAITING_APPROVAL
09:10 APPROVED
09:11 PROVISIONING
09:12 VERIFYING
09:14 FULFILLED
```

If SaaS role assignment fails, the sequence must report `PARTIAL` or `FAILED` based on target states—never jump to `FULFILLED` solely because approval succeeded.

### Asynchronous Provisioning

SCIM or applications may return acceptance responses while propagating permissions to other nodes later. Some SaaS apps cache roles or sessions. Workflows must understand **connector response semantics** and required readback conditions.

**Never infer "provisioned" from generic HTTP status codes.** Inspect the specific object, version/ETag if available, account, and target entitlement per product contract.

## 9. Multi-Target Requests: Aggregate Status and Child Statuses

One business role may map to an IdP group, a SaaS app role, and an internal dashboard permission. A single aggregate status conceals partial discrepancies.

Example request `AR-2048` spanning three targets:

```yaml
requestId: AR-2048
type: GRANT_ACCESS
beneficiaryIdentityId: iam-user-1042
overallStatus: PARTIAL
targets:
  - targetId: corporate-idp
    operation: ADD_GROUP
    entitlement: reports-readers
    state: VERIFIED
    required: true
  - targetId: reports-saas
    operation: ADD_APP_ROLE
    entitlement: report-viewer
    state: PENDING_RETRY
    required: true
  - targetId: audit-dashboard
    operation: ENABLE_VIEW
    entitlement: finance-reports
    state: VERIFIED
    required: true
```

**Compute `overallStatus` from child results via explicit rules.** Examples:
- **`FULFILLED`:** all mandatory targets/actions verified.
- **`PARTIAL`:** actual successes exist yet mandatory targets remain incomplete or unverified.
- **`PROVISIONING` / `VERIFYING`:** in progress, not ready to conclude.
- **`FAILED`:** cannot complete per rules; requires intervention or new attempt.

For **optional** targets, define how failures affect overall status. Never silently ignore an optional target if it carries security impact; emit warnings and track open work.

### Granular Target-Level States

| Target-Level State | Meaning |
|---|---|
| `NOT_STARTED` | Job not yet dispatched |
| `QUEUED` | Job created, awaiting worker |
| `DISPATCHED` | Sent to connector or target |
| `ACKNOWLEDGED` | Target received request; not yet complete |
| `APPLIED` | Target confirmed mutation per API semantics |
| `VERIFIED` | Expected state read back/verified |
| `PENDING_RETRY` | Needs controlled retry |
| `BLOCKED` | Halted by policy or unmet prerequisite |
| `FAILED` | Categorized processing failure |
| `UNKNOWN` | Insufficient evidence of actual target state |

**`UNKNOWN` is neither `FAILED` nor `SUCCESS`.** A post-dispatch timeout may occur **after the target already provisioned access**. Retrying without idempotency or readback risks duplicate grants or drift.

## 10. Status Data Must Support Auditing, Not Only UI

Designs can pair a **current state snapshot** with an **immutable event history**.

| Field | Purpose |
|---|---|
| `requestId` | Unique request identifier |
| `requestType` | `GRANT` / `MODIFY` / `REVOKE` / `TEMPORARY_ACCESS` per catalog |
| `requesterIdentityId` | Who initiated? |
| `beneficiaryIdentityId` | Who receives/loses access? |
| `resourceRef / entitlementRef` | Which permission, app, and scope? |
| `taskRef / justification` | Business basis without excessive sensitive data |
| `status / statusVersion` | Current status and version guarding stale updates |
| `approvalSnapshot` | Who approved, what scope, when? |
| `policyVersion` | Which policy evaluated the request? |
| `effectiveFrom / validUntil` | Access validity window |
| `targetStates` | Per-connector/target outcomes |
| `requestedAt / approvedAt / appliedAt / verifiedAt` | Distinct milestone timestamps |
| `lastTransitionActor` | Who/what transitioned the status? |
| `failureCode / retryCount / nextAction` | Aids remediation |
| `correlationId / idempotencyKey` | Links workflow, callbacks, retries, and audits |

**Design-illustrative** snapshot example:

```yaml
requestId: AR-2048
requestType: GRANT_ACCESS
requesterIdentityId: iam-user-1042
beneficiaryIdentityId: iam-user-1042
entitlement: report-viewer
target: reports-saas
scope: org-17
reasonRef: TASK-492
status: VERIFYING
statusVersion: 6
policyVersion: access-policy-v15
requestedAt: "2026-12-01T02:00:00Z"
approvedAt: "2026-12-01T02:10:00Z"
provisioningStartedAt: "2026-12-01T02:11:00Z"
appliedAt: "2026-12-01T02:12:00Z"
verifiedAt: null
validUntil: "2026-12-08T17:00:00Z"
nextAction: READ_BACK_TARGET
correlationId: workflow-98c1
```

This is **not a standard IGA/SCIM vendor schema**. Never store secrets, access tokens, passwords, or full HR files in request metadata.

### Avoid Overwriting History

If records store only `status=FULFILLED`, investigators lose sight of prior rejections, info requests, or retry counts. Maintain an **append-only event log or governed audit trail**, e.g.:

```json
{
  "eventId": "evt-7782",
  "requestId": "AR-2048",
  "eventType": "TARGET_VERIFICATION_SUCCEEDED",
  "fromStatus": "VERIFYING",
  "toStatus": "FULFILLED",
  "actorType": "SYSTEM",
  "actorId": "iam-reconciliation",
  "observedAt": "2026-12-01T02:14:00Z",
  "policyVersion": "access-policy-v15",
  "statusVersionBefore": 6,
  "statusVersionAfter": 7,
  "correlationId": "workflow-98c1"
}
```

Events and snapshots must stay consistent—never show `FULFILLED` in audit logs while the request remains `PROVISIONING` without explanation or reconciliation.

## 11. State Transition APIs: Authority, Versioning, and Idempotency

Multiple workers, approvers, and connectors may update a request concurrently. Blindly overwriting status causes **lost updates** and out-of-order processing.

### Version-Control Pattern

Suppose `statusVersion=6`. Two workers read version 6. Worker A completes verification and increments to 7; Worker B holding stale data must be blocked from overwriting version 7 back to `PROVISIONING`.

Use **optimistic concurrency / compare-and-swap**:

```text
transitionRequest(requestId, expectedVersion, event):
    current = loadRequestForUpdate(requestId)

    require(current.version == expectedVersion)
    require(actorAllowedForEvent(event.actor, event.type))
    require(isTransitionAllowed(current.status, event.type))
    require(preconditionsStillValid(current, event))

    nextState = reduceState(current, event)
    atomically:
        appendAuditEvent(event, current.status, nextState.status)
        updateSnapshotWithNewVersion(nextState)

    enqueueSideEffectsThroughReliableOutboxIfNeeded()
    return nextState
```

This is pseudocode. Distributed architectures may require **transactional outboxes, queues, deduplication, and reconciliation**, as atomic transactions cannot span IAM and external SaaS platforms.

### Idempotency Prevents Duplicate Grants

Workers retry after timeouts. If group addition succeeded yet the callback was lost, blind retries can duplicate assignments or misconfigure access.

Bind logical operations to an **idempotency key** such as `requestId + targetId + entitlement + operation + operationVersion` or target-supported keys; post-timeout, **inspect real state** before retrying. Never treat idempotency keys as security credentials.

### Late Events Must Not Re-Enable Access

Example:

1. 09:00 — request approved, queued for provisioning.
2. 09:05 — HR emits valid Leaver; account disabled.
3. 09:06 — stale callback from old request reports "approval complete."
4. 09:07 — worker receives callback and attempts provisioning.

The worker **must revalidate current JML state** and halt the job rather than trusting stale approvals. Event/version checks catch late callbacks, while **live authoritative source lookups** catch changed conditions.

## 12. Retries and Failures: Recoverable vs. Business Failures

Connector errors do not all share the same recovery path.

| Cause | Example | Handling |
|---|---|---|
| **Transient transport error** | Timeout, brief disconnect | Controlled retry/backoff; readback before repeating |
| **Rate limit** | Target API throttles calls | Respect `Retry-After`, backoff, and queuing |
| **Unauthorized connector** | Service principal lacks permission | Stop futile retries; fix connector credentials/permissions via process |
| **Invalid entitlement** | Missing role or broken mapping | Fix catalog/mapping; may require re-approval |
| **Identity mismatch** | Missing target user or multiple matches | Never auto-match by name/email; route to exception |
| **Policy/SoD conflict** | Access forbidden under updated policy | Never retry to bypass Deny |
| **Approval expired** | Approval timed out before dispatch | Halt and request fresh decision if still needed |
| **Unknown target outcome** | Timeout post-dispatch | Readback and reconcile; never assume not applied |
| **Permanent unsupported operation** | SaaS lacks API grant support | Controlled manual process or report inability to complete |

**Business errors and policy Denies are not technical errors for automatic retry.** Classify `errorCode`, `retryable`, `requiresReapproval`, and `owner` per failure.

### Bounded Retries and Latency Monitoring

Set retry caps, backoff, request deadlines, and SLA-breach alerts. Prevent infinite worker loops hammering targets or causing unwanted mutations.

When automated recovery is exhausted, transition to `FAILED` or `PARTIAL` with **next action**, team assignment, and clear recovery path. Never mark complete just to meet ticket closure targets.

## 13. Canceling Requests: Cancel Is Not Undo

Users may cancel requests when access is no longer needed. Yet **cancellation timing** dictates what the system must do.

| Timing | Appropriate Handling |
|---|---|
| `DRAFT` | Discard draft per policy |
| `SUBMITTED` / `NEEDS_INFO` | Stop review/validation; zero provisioning |
| `AWAITING_APPROVAL` | End approval wait; ignore late callbacks |
| `APPROVED`, pre-dispatch | Mark unprovisionable, block queued jobs |
| `PROVISIONING` | Determine where execution occurred; safely cancel or compensate |
| `VERIFYING` | Access may already exist; run revocation if unneeded |
| `FULFILLED` | Cannot "cancel" grant history; open revocation or change request |

**Cancellation is not atomic** with external SaaS apps. Once provisioning jobs dispatch, clicking Cancel cannot guarantee the target did not apply the change immediately after.

Use intermediate states like `CANCELLING` or **compensation/revocation** tasks to:

1. Block new dispatches.
2. Identify every target that received work.
3. Check whether permissions landed.
4. Remove entitlements created by this request **only if no other valid basis remains**.
5. Verify targets, and only then confirm cancellation scope completed.

**Never blindly delete permissions still required by other roles.** Revocation must consult **grant provenance** and recompute desired state, particularly for multi-source entitlements.

## 14. Request Expiry, Grant Expiry, and Approval Expiry

Three distinct expirations are frequently conflated:

| Type | What Expires? | System Action |
|---|---|---|
| **Request expiry** | Can no longer continue old workflow | Stop new dispatches; close/mark per process |
| **Approval expiry** | Consent decision no longer valid basis | Revalidate/re-approve if request still needed |
| **Grant expiry** | Temporary access exceeded permitted duration | Revoke entitlement, sessions/credentials as needed, verify |

For instance, JIT access is approved at 08:00 for use from 09:00 to 10:00. Approval may expire if unactivated by 09:30; once granted, **the grant still needs revocation at 10:00**, even though the historical access request stays `FULFILLED`.

Keep separate timestamps:

```text
submittedAt      = 08:00
approvedAt       = 08:05
approvalValidTo  = 09:30
grantValidFrom   = 09:00
grantValidUntil  = 10:00
provisionedAt    = 09:01
verifiedAt       = 09:02
revokedAt        = 10:00
revokeVerifiedAt = 10:01
```

**When revocation is sent differs from when access actually stops working.** Systems with strict SLAs on high privileges must measure latency through verified cutoff, not merely when a scheduler flipped status to `EXPIRED`.

## 15. SLAs, Notifications, and Step Ownership

Statuses help only when stakeholders know **who owns the next step** and how much time remains.

| Status | Next Owner | Appropriate Notification |
|---|---|---|
| `NEEDS_INFO` | Requester | Missing details, how to supply, reply deadline |
| `AWAITING_APPROVAL` | Assigned approver | Review request, scope, risk, deadline |
| `APPROVED` | IAM/Provisioning | Approved, provisioning underway; do not promise active access |
| `PROVISIONING` | Connector/platform team | In-flight work, target, and any errors |
| `VERIFYING` | Reconciliation/service owner | Reading back state; completion not yet guaranteed |
| `PARTIAL` | Failed target owner and IAM | Succeeded targets, failed targets, safe workarounds |
| `FAILED` | Assigned support/owner | Root cause, remediation, whether a new request is needed |
| `FULFILLED` | Beneficiary/owner | Access scope, effective time, expiry, usage guidance |
| `REJECTED` | Requester | Appropriate reason and appeal/resubmit path if any |
| `CANCELLED` / `EXPIRED` | Requester/IAM | Request halted; separate notice on any active grant handling |

### Track Multiple SLA Clocks

Separate:

- **Time to validation:** `Submitted` to input verification.
- **Approval lead time:** `Awaiting Approval` to final decision.
- **Provisioning latency:** `Approved`/dispatch to target applied.
- **Verification latency:** applied to verified state.
- **End-to-end fulfillment time:** submitted to fulfilled.
- **Revocation latency:** cutoff time until access ceases.

If pausing SLAs during `NEEDS_INFO`, explicitly record **pause reason and duration**. Never bounce statuses back and forth to game SLA metrics or hide overdue requests.

### User Experience

Use distinct UI language:

- **Request submitted** — no decision yet.
- **Awaiting manager approval** — not yet granted.
- **Approved, provisioning access** — decision made, access not yet guaranteed.
- **Provisioned on two of three systems, one pending** — partial.
- **Completed and verified** — completion criteria met.

Avoid showing "Access granted" the instant an approver clicks consent unless the platform **genuinely provisioned and verified** per published standards.

## 16. Request Status and Joiner

For **Joiners**, accounts may be pre-staged before day one. Access Requests must distinguish **prepared**, **approved**, and **effective**.

Example:

| Date | Event | Appropriate Status/Behavior |
|---|---|---|
| Nov 25 | HR confirms hire starts Dec 1 | Create baseline role request/proposal |
| Nov 26 | Manager approves role | `APPROVED`, yet unusable for data before effective date |
| Nov 30 | Pre-hire account provisioning | `PROVISIONING` or account prepared; entitlements still closed |
| Dec 1 09:00 | `effectiveAt` reached | Activate scoped permissions, verify |
| Dec 1 09:05 | Required targets verified | `FULFILLED` for defined targets |

**A pre-Joiner approved request does not authorize early access.** If pre-provisioning is supported, track account preparation state and grant activation time separately so "account created" is never confused with "access open."

Baseline roles/entitlements can automate via HR policy, yet still require **source provenance, audit records, and effective-condition checks**.

## 17. Request Status and Mover

**Mover** occurs when an employee changes department, role, or project. IAM must **recompute required access**, not merely add new roles.

Suppose An transfers from Sales to Audit. A workflow may include:

1. Request removing unsupported `crm-sales-editor`.
2. Request granting `audit-reader` per approval.
3. SoD checks between old and new roles.
4. Adjusting IdP groups and SaaS application roles.
5. Handling stale tokens/sessions carrying Sales claims.
6. Reading back state and verifying old permissions no longer operate.

### Mover Can Spawn Multiple Child Requests

| Child Request | Type | Status | Meaning |
|---|---|---|---|
| `AR-310-A` | `REVOKE` Sales entitlement | `FULFILLED` | Sales access revoked and verified |
| `AR-310-B` | `GRANT` Audit entitlement | `PROVISIONING` | Provisioning Audit |
| `AR-310-C` | `INVALIDATE` privileged session | `VERIFYING` | Confirming old session no longer valid |

If the parent workflow reports "Mover completed" immediately after **new access provisioning**, it misses **residual old permissions**. Parent status must reflect full JML goals, including revocation and session handling.

### Preventing SoD Conflicts During Transitions

For transaction-creation vs. approval roles, **revoke old rights before activating new roles**. Running both child requests in parallel unchecked can briefly grant conflicting roles simultaneously.

Model explicit dependencies like `REVOKE_VERIFIED` before `GRANT_DISPATCHED`, rather than firing two disconnected tickets.

## 18. Request Status and Leaver

**Leaver** demands heightened vigilance: a previously approved access request can turn into **re-granting risk** if processed late.

Once HR or an authoritative source confirms termination:

1. **Close/block pending access requests** whose basis has lapsed.
2. Inspect and cancel dispatch of queued provisioning jobs.
3. Disable accounts/block sign-in in IdP/directories per policy.
4. Revoke entitlements, groups, direct grants, privileged roles, and app accounts.
5. Revoke/block sessions, refresh tokens, access tokens, and credentials as capable.
6. Track **per-target revocation** separately, not just the Leaver ticket status.
7. Reconcile effective access and manage unverified systems.

**A Leaver workflow cannot close solely because "IdP disable succeeded."** Apps may retain local accounts, active sessions, or unexpired self-contained tokens. Define **mandatory completion outcomes** per system and risk tier.

### Leaver Policy Blocks Even Approved Requests

Example:

```text
09:00  AR-401 APPROVED to add CRM role
09:05  HR confirms Leaver effectiveAt=09:05
09:06  Connector prepares to run AR-401
09:06  Revalidation sees beneficiary no longer eligible
09:06  AR-401 halted; grant not dispatched
09:07  Offboarding proceeds with revocation and reconciliation
```

If access was partially provisioned prior to Leaver, never simply flip the request to `CANCELLED` and abandon it. Run compensation/revocation and verify results. Verify sources via **persistent identity IDs** to avoid locking the wrong person sharing a name or email.

### Rehire Does Not Resume Old Requests

When someone returns, IAM must re-evaluate the new identity and relationship under current policy. Never reopen sensitive `EXPIRED` or `CANCELLED` requests from prior employment simply because usernames match.

## 19. Workloads and Service Accounts Also Have Access Requests

Requests may seek OAuth client permissions, service principal roles, API key scopes, or deploy rights for CI/CD runners.

Here, **the beneficiary is a workload identity**, while **requester/approver are typically accountable human administrators**.

| Attribute | Example | Meaning |
|---|---|---|
| `beneficiaryIdentityId` | `svc-report-sync-prod` | Machine identity receiving access |
| `ownerTeam` | `analytics-platform` | Accountable team |
| `requestedPermission` | `reports.write` | Scope to grant |
| `resourceScope` | `reporting-api/org-17` | Valid API/tenant |
| `environment` | `production` | Environment |
| `credentialType` | Workload federation / secret / certificate | Client auth method |
| `validUntil` | Per grant requirement | Duration limit |
| `approvalRef` | `APR-WK-22` | API and workload owner approvals |

**Do not use employee lifecycles as a kill switch for every service account.** When an application lead Moves or Leaves, revoke personal access, **transfer workload ownership**, evaluate/rotate secrets they knew, and avoid disrupting legitimate services.

However, unowned machine access or access persisting after workload retirement is **orphaned access**. Track grant request status, live grants, credentials, and dedicated decommission workflows.

## 20. Securing the Access Request Workflow

**State transitions themselves are sensitive operations** because they can trigger access provisioning.

| Risk | Mitigation |
|---|---|
| Requester sets `APPROVED` themselves | API authorization; state machine accepts events only from authorized actors |
| Self-approving own access | SoD, approver resolution, and authority checks |
| Small approved scope broadened at provision | Bind approval to resource/entitlement/duration snapshot |
| Terminal state reversed by stale callback | Versioning, idempotency, transition guards |
| HR data failure defaults to `ACTIVE` | Query authoritative sources; handle `UNKNOWN` fail-safe |
| Spoofed beneficiary or target | Subject auth, trusted identity/resource mappings |
| Overly broad connector privileges | Least-privilege service principal, owner, and auditing |
| Request leaks PII, secrets, or internal info | Data minimization, redaction, and role-based ACLs |
| Approval edited post-decision | Immutable audits, signatures/integrity controls where fitting |
| Expired request still processed by worker | Revalidate time, policy, JML state pre-dispatch |
| User cancels yet access still provisioned | Cancel/compensation/revocation and readback |
| Email notice leaks arbitrary sensitive links | Validate redirects and enforce portal auth/authz |

### Policy Decisions Must Be Independent of Displayed Status

Even if the UI says `APPROVED`, the provisioning API must block granting if **approval expired**, the actor lacks authority, policy changed, or SoD fails. Never treat client-submitted status strings as authorization proof.

Similarly, a machine provisioning service must hold only the scoped permissions granted on each target—never one unbounded global-admin credential used for every request.

## 21. Auditing and Observability: What Must Be Explainable?

A mature Access Request system must answer:

- Who submitted the request? For whom? For what task?
- Which permission, on which target and scope, with what duration?
- Who approved or denied, and on what basis?
- Which policies and identity/HR data were used?
- When were provisioning jobs dispatched, and how did targets respond?
- Are any targets `UNKNOWN`, `PARTIAL`, or awaiting manual handling?
- Was access actually verified?
- When canceled/expired/Leaver, which permissions were revoked and when did they stop working?
- Did retries, late callbacks, or re-approvals alter scope?

Logs require **actor, source, event time, observed time, previous/next status, `statusVersion`, `correlationId`, and reason code**. Never log passwords, tokens, client secrets, session cookies, MFA codes, or full HR dossiers in request logs.

### Operational Metrics

| Metric | Tracking Objective |
|---|---|
| Request share by status | Spot step-level bottlenecks |
| p50/p95 time to approval | Measure reviewer delays |
| p50/p95 time to verified fulfillment | Measure time to usable access |
| `PARTIAL` and `UNKNOWN` rate | Identify unreliable connectors |
| Approved yet unprovisioned past SLA | Spot "approved without access" |
| `EXPIRED` requests still dispatched | Catch expiration-check bugs |
| Late/duplicate callbacks properly ignored | Race/replay resilience |
| High retries or frequent target errors | Integration health |
| Residual access post-`CANCELLED` or Leaver | Access risk control |
| Expired temp rights lacking verified revoke | Offboarding/JIT quality |
| Blocked SoD conflicts or unauthorized transitions | Workflow policy effectiveness |
| Completed requests with full evidence | Audit readiness |

A dashboard counting only "Completed tickets" is insufficient. Separate **approval completion**, **technical provisioning**, **verified entitlements**, and **effective access** by risk tier.

## 22. End-to-End Scenario: Reporting Access Across Three Systems

Suppose employee An requests `finance-report-reader` for a project ending Dec 8. IAM maps this business entitlement to an IdP group, a SaaS app role, and an internal dashboard view.

| Time | Event | Overall Status | Notes |
|---|---|---|---|
| 09:00 | An submits `AR-2048` | `SUBMITTED` | Scope and duration recorded |
| 09:01 | Identity, role, and SoD checks | `VALIDATING` | Eligibility verified |
| 09:03 | Needs manager and data owner approval | `AWAITING_APPROVAL` | Two mandatory approvals |
| 09:10 | Both consent to exact scope | `APPROVED` | No access yet |
| 09:11 | Start provisioning three targets | `PROVISIONING` | Async jobs |
| 09:12 | IdP and dashboard succeed; SaaS times out | `PARTIAL` | Do not assume SaaS unprovisioned |
| 09:14 | Readback shows SaaS applied role | `VERIFYING` | Checking mandatory targets |
| 09:16 | All targets verified | `FULFILLED` | Notify access and expiry |
| Dec 8 | Grant reaches deadline | Grant request stays `FULFILLED` | Grant lifecycle spawns revocation job |
| Dec 8 | Access removed and verified | Revoke workflow `FULFILLED` | Grant `REVOKED` |

### Incident A: Timeout Yet Access Landed

SaaS processed the role command before the connection timed out. If the worker assumes timeout = "not provisioned" and creates a duplicate grant, duplicate access or un-auditable drift arises. **Readback and idempotency** resolve this cleanly.

### Incident B: Canceled After One Target Provisioned

An cancels at 09:13. IdP already added the group and dashboard opened access. The workflow must halt pending work, inspect landed grants, and **revoke unsupported items** rather than merely labeling `CANCELLED` in UI.

### Incident C: Mover Arrives Before Completion

At 09:13 HR confirms An moved to a role barred from financial reports. Initial approval loses validity. The workflow must revalidate, block unexecuted jobs, and revoke landed rights. **Never let an old `APPROVED` status override current policy.**

### Incident D: Leaver Post-Approval

If An resigns while SaaS is offline, the request must not "succeed" when the connector recovers next week. Process latest identity status and prioritize offboarding rather than resurrecting entitlements.

## 23. Safe Orchestration Pseudocode

The following illustrates state reasoning, **not a complete production implementation**:

```text
onAccessRequestSubmitted(requestId):
    request = loadRequest(requestId)
    require(request.status == SUBMITTED)

    validation = validateTrustedIdentityAndScope(request)
    if validation.requiresMoreInformation:
        transition(request, NEEDS_INFO, validation.reason)
        return

    if validation.deniedByPolicy:
        transition(request, REJECTED, validation.reason)
        return

    approvals = resolveRequiredApprovals(request, validation.policyVersion)
    transition(request, AWAITING_APPROVAL, approvals)

onApprovalCompleted(requestId, decision):
    request = loadRequest(requestId)
    if request.status != AWAITING_APPROVAL:
        ignoreStaleOrUnauthorizedEventWithAudit()
        return

    verifyApproverAuthorityAndApprovedScope(decision, request)
    recordApprovalImmutably(decision)

    if anyRequiredApprovalRejects():
        transition(request, REJECTED)
    else if allRequiredApprovalsCurrentAndValid():
        transition(request, APPROVED)

beforeProvisioning(requestId):
    request = loadRequest(requestId)
    require(request.status == APPROVED)
    require(not requestExpired(request))
    require(approvalsStillValidForCurrentScope(request))

    lifecycle = readLatestTrustedLifecycle(request.beneficiaryIdentityId)
    require(lifecycleAllowsGrant(lifecycle, request))
    require(noNewPolicyOrSoDBlocker(request))

    transition(request, PROVISIONING)
    enqueueTargetOperationsWithIdempotencyKeys(request)

onTargetOperationResult(requestId, target, result):
    deduplicateAndValidateCallback(target, result)
    updateTargetStatusWithVersionCheck(requestId, target, result)

    if result.isAmbiguous:
        scheduleTargetReadback(target)
    else:
        recomputeAggregateStatusFromRequiredTargets(requestId)

onTargetVerification(requestId):
    request = loadRequest(requestId)
    if allRequiredTargetsVerified(request):
        transition(request, FULFILLED)
    else if someTargetsAppliedOrVerified(request):
        transition(request, PARTIAL)
    else:
        keepProcessingOrRaiseFailureWithOwner(request)
```

In distributed environments, also address concurrency, audit transactions, transactional outboxes, API authorization, stale target data, compensation workflows, targets lacking readback, and separating **revoke** from **grant**. Never assume all target systems synchronize in one atomic transaction.

## 24. Request Status Test Matrix

| Test Case | What to Verify |
| --- | --- |
| Valid `DRAFT` submission | Moves to `SUBMITTED` with actor and timestamp |
| Missing mandatory details | `NEEDS_INFO`, zero grants created |
| Partial approvals | Remains `AWAITING_APPROVAL` |
| Single approver rejects | Provisioning does not proceed |
| Requester sends `status=APPROVED` | Blocked at API |
| Approval scoped small, connector gets broad scope | Denied or forces re-approval |
| Approval expires pre-provisioning | Access not dispatched |
| Connector returns HTTP 202 | Not marked `FULFILLED` until verified |
| One of three targets fails | `PARTIAL` or clear handling state; never reported complete |
| Duplicate callback | Zero duplicate grants or overwriting newer state |
| Stale callback arrives post-`REJECTED`/`CANCELLED` | Zero re-granting |
| Post-dispatch timeout | Readback before retry |
| User cancels after partial grant | Compensation/revocation with audit |
| Mover invalidates old access | Does not grant from stale approval |
| Leaver occurs while `APPROVED` | Halts grant and prioritizes offboarding |
| Group removed yet token retains access | Do not claim effective revocation until addressed per criteria |
| Temporary grant expires | Revocation workflow and cutoff verification |
| Target lacks API | Owned manual fulfillment with evidence |
| Permission from two grant sources | Revoked only once no other basis remains |
| Concurrent snapshot update | Version/CAS prevents lost updates |
| Failure post-dispatch | `UNKNOWN`/partial tracked rather than guessed |
| Workload owner leaves organization | Transfer owner, review credentials and grants separately |

**Test beyond status labels.** Verify behaviors across **orchestrator, connectors, target entitlements, sessions/tokens, and PEPs/APIs** at critical boundaries.

## 25. Checklist for Designing Request Status in IAM

1. Are **Access Request status**, **Approval status**, **Target status**, **Grant status**, and **Effective Access** separated?
2. Does the status set have clear semantics, owners, and **valid state transitions**?
3. Are requesters/clients prevented from setting `APPROVED` or `FULFILLED` directly?
4. Does every approval bind **beneficiary, target, scope, duration, and policy version**?
5. Are JML/SoD revalidated before dispatching provisioning?
6. Are child states tracked for every connector and mandatory target?
7. Does `FULFILLED` require **evidence of desired target state**?
8. Are timeouts, duplicate callbacks, and out-of-order events handled with idempotency/versioning?
9. Are retryable failures separated from policy Denies and expired approvals?
10. Does post-partial-grant cancellation trigger compensation/revocation?
11. Are request expiry, approval expiry, and grant expiry independent?
12. Are alerts and owners assigned for `PARTIAL`, `FAILED`, `UNKNOWN`, and SLA breaches?
13. Can Mover/Leaver halt old grant requests and remediate existing grants?
14. Are accounts, groups, roles, and tokens reconciled across IdP/SSO/SCIM/apps?
15. Do workload requests have dedicated owners, targets, scopes, and credential lifecycles?
16. Are immutable audits, reason codes, actors, and timestamps stored without leaking secrets?
17. Do users see **next steps and real outcomes** rather than a mere "Done" label?

## 26. Self-Check Questions

**Question 1.** A manager clicks Approve. Should the request jump straight to `FULFILLED`?

**Answer:** Not by default. All mandatory approvals must pass, provisioning must execute, and **outcomes must be verified on required targets**. `APPROVED` indicates decision basis, not existing entitlements.

**Question 2.** A request needs three targets; two are provisioned and verified, one fails. Which status is more accurate than `FULFILLED`?

**Answer:** **`PARTIAL`** or the product's equivalent incomplete state, with child statuses and failure owner. Never hide unachieved targets.

**Question 3.** Does a connector timeout guarantee the target did not provision access?

**Answer:** No. Timeouts can happen after the target processed the change. Readback/reconciliation and idempotency are needed before retrying.

**Question 4.** A user cancels while status is `PROVISIONING`. Is flipping status to `CANCELLED` immediately with no further action enough?

**Answer:** Not if operations already dispatched or permissions landed. Halt new work, inspect prior outcomes, and **revoke unsupported permissions** with evidence.

**Question 5.** A grant request reached `FULFILLED` last week; today the grant expires. Should the historical request become `REJECTED`?

**Answer:** No. Preserve completed grant history; record **grant expiry and revocation workflow** separately to keep audits intact.

**Question 6.** A request was `APPROVED` before the user became a Leaver. Can a worker receiving a delayed approval callback provision access?

**Answer:** No. Check live JML/eligibility, event version, and policy before dispatching. Old approvals never override Leaver status.

**Question 7.** Why doesn't a `FULFILLED` request replace periodic access reviews?

**Answer:** `FULFILLED` shows **workflow goals succeeded at verification time**, not that access stays needed forever. Roles, duties, risks, and accounts evolve; grants still require review and revocation when unjustified.

**Question 8.** Why track `statusVersion` alongside `status`?

**Answer:** To prevent **overlapping updates and out-of-order callbacks**, protecting transition validity and keeping audits consistent under concurrent workers.

## Conclusion

**Request status in Access Requests is a verifiable progress record from proposal, evaluation, approval, and provisioning through verified access.** Systems must separate **requests, approvals, entitlements, and effective access**; build state machines with invariants, owners, and guarded transitions; track per-target child states; and handle retries/cancellations/expirations via idempotency, versioning, and reconciliation. **`APPROVED` does not mean provisioned, and `FULFILLED` must rest on clear verification criteria**, not connector responses alone. Within **Joiner–Mover–Leaver**, sound status management delivers timely access, blocks stale grants after role changes or departures, and reduces **residual access** through target-by-target revocation, verification, and auditing.
