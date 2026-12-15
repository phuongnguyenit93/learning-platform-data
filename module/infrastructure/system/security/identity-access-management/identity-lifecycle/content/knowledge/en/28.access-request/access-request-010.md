# Tracking Access Requests in the IAM Identity Lifecycle

## 1. What Is Access Request Tracking?

**Access request tracking** is the process of recording and observing the **status, accountable owner, approval history, execution progress, and verification outcomes** of a request to grant, modify, renew, or revoke access. Its purpose goes beyond telling users "where the ticket is"—it supplies evidence that **access was processed for the right person, right resource, right policy, and right time**.

For example, employee Linh submits a request to read Project P1 reports. Her manager agrees; the data owner approves; IAM dispatches a SCIM group addition; the SaaS app reports success; and reconciliation confirms Linh actually holds `project_p1_viewer`. Those events **do not happen simultaneously**, and every milestone requires its own status.

In **Identity and Access Management (IAM)** under the **Joiner–Mover–Leaver (JML)** model, requests arise during:

- **Joiner:** granting baseline or project access for new hires.
- **Mover:** requesting new access on role transfer while removing obsolete access.
- **Leaver:** requesting revocation, account termination, and session/credential cleanup.
- **Time-bound exceptions:** granting temporary access for projects, incidents, or handovers.
- **Audits:** verifying who requested, who approved, how long access lasted, and when it was revoked.

**Core Principle:** *Approved* does not mean *Provisioned*; *Provisioned* does not mean *Verified*; and *Expired* on a ticket does not mean actual permissions were revoked.

## 2. Why Track Requests Step by Step?

A simple `status=DONE` ticket cannot explain situations like:

1. Manager approved, yet the resource owner has not decided.
2. Parties approved, yet the SCIM connector errored.
3. Connector returned HTTP 200, yet the app has not updated roles.
4. Access landed on two systems while the third timed out.
5. Request was canceled, yet a stale provisioning job kept running in a queue.
6. User resigned, yet an old access request got retried.
7. Temporary access expired, yet sessions/tokens and local roles remained.

Good tracking answers **five questions**:

| Question | Answer the System Must Provide |
|---|---|
| **Who requested?** | Requester, beneficiary, identity, and authoritative source |
| **What was requested?** | Resource, application, entitlement, scope, timing, and rationale |
| **Who decides?** | Approver, policy, SoD, approval status |
| **Which step is it in?** | Workflow state, per-target states, owner, and SLA |
| **Is it effective yet?** | Actual permission state and readback/reconciliation evidence |

### 2.1. User Experience and Security Controls

Requesters need clear progress labels: `Awaiting Manager`, `Provisioning`, `Verifying`, or `Needs More Info`. IAM teams need deeper telemetry: target IDs, event IDs, retry counts, connector errors, expirations, and policy versions.

**Never display internal sensitive secrets**—such as bearer tokens, passwords, session cookies, sensitive HR details, or admin credentials—on tracking screens.

## 3. Distinguishing Requests, Approvals, Entitlements, and Tasks

An access request encompasses multiple logical objects.

| Concept | Meaning | Example |
|---|---|---|
| **Request** | Business intent needing approval/execution | "Grant P1 report view to Linh" |
| **Request item** | One permission or target to process | `reports-saas:project_p1_viewer` |
| **Approval** | Decision from an authorized party | Data owner consents through Nov 30 |
| **Provisioning task** | Technical command executing access | SCIM PATCH adding user to Group P1 |
| **Entitlement assignment** | Permission assigned in IAM or target | Linh holds `project_p1_viewer` role |
| **Effective access** | Actually usable permissions | API permits reading P1 reports |
| **Verification evidence** | Proof the target holds desired state | GET membership + role readback |
| **Revocation task** | Command terminating access on expiry/Leaver | Remove member and invalidate sessions |
| **Audit event** | Immutable trace of state transitions | `APPROVED` at 09:20 by owner |

**A request is a workflow; an entitlement is a permission state.** A person can derive entitlements from multiple sources, and canceling one request does not automatically permit deleting shared access if another valid basis remains.

### 3.1. One Request Can Cover Multiple Permissions

A request to "join Project P1" may require:

- Project management app account.
- Documentation viewer group.
- Read-only reporting role.
- Collaborator tenant membership.
- Matching MFA or device requirements.

Each target needs **its own task/status**, rather than marking everything complete when one API succeeds.

## 4. Request Types to Categorize

| Request Type | Meaning | What Tracking Must Watch |
|---|---|---|
| **`NEW_ACCESS`** | Grant new access | Approval, effective date, scope |
| **`MODIFY_ACCESS`** | Adjust role or scope | Grant new **and** revoke obsolete parts |
| **`EXTEND_ACCESS`** | Extend existing access | Duration limits, fresh rationale, approval |
| **`REVOKE_ACCESS`** | Revoke an entitlement | Cutoff milestone and verification |
| **`DISABLE_ACCOUNT`** | Lock account | Do not confuse with deletion and session termination |
| **`RESTORE_ACCESS`** | Restore valid access | Check lock reason, proofing, SoD |
| **`TEMPORARY_PRIVILEGE`** | Activate time-bound privilege | PAM/JIT, MFA, approval, TTL |
| **`EMERGENCY_ACCESS`** | Urgent access | Guardrails, monitoring, post-review |
| **`BULK_ACCESS_CHANGE`** | Mass changes | Impact list, batch progress, blast radius |
| **`ACCESS_REVIEW_REMEDIATION`** | Remediate per access review | Reviewer evidence, execution/reconciliation |

Never lump every action into `GRANT`: **revocation requests** follow different priorities and SLA rules from new grants.

## 5. Participants and Responsibilities

| Role | Responsibility |
|---|---|
| **Requester** | Creates request, supplies rationale, tracks progress |
| **Beneficiary** | Person or workload actually gaining/losing access |
| **Manager** | Confirms business need within delegated authority |
| **Resource/Data Owner** | Decides access to owned resources |
| **Application Owner** | Ensures provisioning capability, verifies target roles |
| **IGA/IAM Workflow** | Orchestrates policy, approvals, SoD, and overall state |
| **Security/PAM** | Approves or monitors privileges and exceptions |
| **Provisioning Connector** | Executes commands to SCIM/APIs/directories/PAM |
| **Reconciliation Service** | Reads actual state, identifies discrepancies |
| **Auditor** | Audits evidence and expirations per granted read permissions |

### 5.1. Requester Can Differ From Beneficiary

A manager may request for an employee; a service owner may request for a bot. Every record must distinguish:

- `requested_by`: who submitted.
- `subject_id` or `beneficiary_id`: who receives or loses access.
- `approved_by`: who decided.
- `executed_by` or `connector_id`: which task executed.

**Never assume the requester is the beneficiary.** Conflating them causes misprovisioned access or obscures approval accountability.

## 6. Request Tracking Architecture in IAM

```mermaid
flowchart TD
    U["Requester / Manager / Self-service portal"] --> API["Access Request API"]
    HR["HRIS / Sponsor / Service catalog"] --> IAM["IAM / IGA Workflow"]
    API --> IAM
    IAM --> POL["RBAC / ABAC / PBAC / SoD"]
    IAM --> APR["Approval Engine / Owner"]
    APR --> IAM
    IAM --> EVT["Request Event Log / Outbox"]
    EVT --> Q["Provisioning Queue"]
    Q --> SCIM["SCIM / Directory / App API / PAM"]
    SCIM --> APP["Target Applications / IdP / Vault"]
    APP --> REC["Readback / Reconciliation"]
    REC --> IAM
    IAM --> DB["Request + Item + Task States"]
    IAM --> NTF["Notifications / Escalation"]
    DB --> DASH["User / Operations Dashboards"]
    REC --> AUD["Audit / Security Monitoring"]
    EVT --> AUD
```

**Blocks represent logical roles**; one IGA product may combine portal, workflow, and connectors. What matters is **correlating events to a single request** and protecting state from unguarded concurrent mutations.

### 6.1. Three Status Layers to Separate

1. **Workflow status:** what the request awaits and who owns the next step.
2. **Fulfillment status:** how provision/revoke tasks progressed per target.
3. **Access status:** whether actual access exists/ceased, is unexpired, or remains unverified.

Dashboards can present friendly labels, yet **underneath, never collapse these three layers into one `approved` or `done` boolean**.

## 7. Access Request State Machine

No single state-naming convention applies across all systems. The model below is a **reference**, adaptable to request types and product capabilities.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit request
    DRAFT --> CANCELLED: Creator cancels
    SUBMITTED --> VALIDATING: Check context
    VALIDATING --> NEEDS_INFO: Missing data
    NEEDS_INFO --> VALIDATING: Supplemented
    VALIDATING --> APPROVAL_PENDING: Eligible
    VALIDATING --> REJECTED: Unacceptable policy violation
    APPROVAL_PENDING --> APPROVED: Approvals met
    APPROVAL_PENDING --> REJECTED: Reviewer denies
    APPROVAL_PENDING --> CANCELLED: Valid cancellation
    APPROVED --> SCHEDULED: Wait for effective date
    APPROVED --> FULFILLING: Effective now
    SCHEDULED --> FULFILLING: Effective date reached
    FULFILLING --> VERIFYING: Mandatory tasks applied
    FULFILLING --> PARTIAL_FAILURE: Partial error
    PARTIAL_FAILURE --> FULFILLING: Retry / remediation
    VERIFYING --> FULFILLED_VERIFIED: Readback passed
    VERIFYING --> PARTIAL_FAILURE: Drift / unverified
    FULFILLED_VERIFIED --> EXPIRY_DUE: Expiry reached
    EXPIRY_DUE --> REVOKING: Start revocation
    REVOKING --> REVOKED_VERIFIED: Revocation readback passed
    REVOKING --> PARTIAL_FAILURE: Revoke failed
    REJECTED --> [*]
    CANCELLED --> [*]
    REVOKED_VERIFIED --> [*]
```

### 7.1. Distinguishing Final States From Incomplete States

| State | What Is Proven? | What Is Not Yet Proven |
|---|---|---|
| `SUBMITTED` | Request ingested | Complete info or valid access |
| `APPROVAL_PENDING` | Awaiting reviewer | Whether it will be approved |
| `APPROVED` | Approval chain satisfied | Access provisioned at target |
| `SCHEDULED` | Planned for future effective time | Access currently active |
| `FULFILLING` | Connectors executing | All targets applied |
| `VERIFYING` | Reading back access | Final evidence obtained |
| `FULFILLED_VERIFIED` | Access matches within tested scope | All tokens/sessions elsewhere match |
| `PARTIAL_FAILURE` | Target/task failed or unproven | Entire request void |
| `REVOKING` | Removing access | Access vanished |
| `REVOKED_VERIFIED` | Revocation met within evidence scope | Out-of-scope systems handled |

### 7.2. Grant and Revoke Workflows Need Not Share One State Machine

For dedicated `REVOKE_ACCESS` requests, paths may run `SUBMITTED → VALIDATED → REVOKING → REVOKED_VERIFIED`, skipping `APPROVED` when **policy permits event-driven revocation**. Urgent Leavers should never wait on normal grant approvals.

This is a **design model**, not a standard SCIM or ITSM status list.

## 8. Transition Invariants

A solid state machine enforces rules that must never break.

| State Transition | Minimum Conditions |
|---|---|
| `DRAFT → SUBMITTED` | Valid beneficiary, target, entitlement, reason, and scope |
| `SUBMITTED → VALIDATING` | Requester/identity and tenant resolved |
| `VALIDATING → APPROVAL_PENDING` | Data and policy ready to decide, zero blockers |
| `APPROVAL_PENDING → APPROVED` | All mandatory approvals valid and unexpired |
| `APPROVED → FULFILLING` | Effective date, JML state, policy, and SoD remain valid |
| `FULFILLING → VERIFYING` | Tasks yielded applied outcomes for readback |
| `VERIFYING → FULFILLED_VERIFIED` | Exact entitlement/subject/tenant verified on required targets |
| `EXPIRY_DUE → REVOKING` | Deadline arrived or valid revoke command issued |
| `REVOKING → REVOKED_VERIFIED` | Actual access removed within verification scope |
| Any pending grant → `CANCELLED`/`SUPERSEDED` | Grant disallowed; associated jobs blocked |

**Never jump from `APPROVED` to `FULFILLED_VERIFIED` merely because a connector returned HTTP 200** while deployment or reconciliation remains incomplete.

### 8.1. Avoid Using Status as a Single Flag

A 3-target request can show:

- App A: `VERIFIED`.
- App B: `RETRY_PENDING`.
- App C: `DENIED_BY_TARGET`.

Overall status may read `PARTIAL_FAILURE`, while retaining **per-target details** instead of rewriting succeeded tasks as "failed."

## 9. Data Model Required for Request Tracking

Logical tables/resources typically include:

- **AccessRequest:** request ID, type, requester, beneficiary, justification, desired effective time, expiration.
- **RequestItem:** entitlement ID, target system, tenant, resource scope, grant/revoke/extend.
- **ApprovalStep:** approval tier, owner, timestamp, decision, delegation.
- **ExecutionTask:** connector, operation, target object ID, retry count, last error.
- **VerificationRecord:** observed state, readback source, timestamp, scope.
- **RequestEvent:** timestamped state transitions with actor/cause.
- **Exception:** blocker, owner, severity, remediation deadline, compensating control.

### 9.1. Request JSON Example

```json
{
  "request_id": "AR-2026-01042",
  "request_type": "NEW_ACCESS",
  "requested_by": "I-3201",
  "beneficiary_id": "I-1042",
  "source_relationship_id": "W-1042",
  "target_tenant": "tenant-company",
  "justification": "View Project P1 reports",
  "submitted_at": "2026-11-23T02:15:00Z",
  "requested_effective_at": "2026-12-01T00:00:00Z",
  "expires_at": "2027-01-01T00:00:00Z",
  "overall_status": "APPROVAL_PENDING",
  "request_version": 3,
  "items": [
    {
      "item_id": "ARI-1042-1",
      "target_system": "reports-saas",
      "entitlement_id": "project-p1-viewer",
      "resource_scope": "project:P1",
      "operation": "GRANT",
      "approval_status": "PENDING",
      "fulfillment_status": "NOT_STARTED",
      "verification_status": "NOT_VERIFIED"
    }
  ]
}
```

All IDs, organizations, and timestamps are **synthetic**. Never put passwords, PATs, access tokens, refresh tokens, private keys, or credentials into request payloads/audits.

### 9.2. Distinguish Three Timestamps

- `requested_effective_at`: when access is requested to begin.
- `approved_at`: when approval completed.
- `applied_at` and `verified_at`: when the target reported application and when verified.

A request approved Nov 23 effective Dec 1 must **stay in `SCHEDULED`**, never provisioning business roles early.

## 10. Request IDs, Correlation IDs, and Idempotency Keys

Distributed tracking needs accurate identifiers across layers.

| Identifier | Purpose | Example |
|---|---|---|
| `request_id` | Identifies business request | `AR-2026-01042` |
| `item_id` | Identifies each entitlement in request | `ARI-1042-1` |
| `approval_step_id` | Identifies an approval step | `APR-511` |
| `task_id` | Distinguishes tasks per target | `TASK-799` |
| `correlation_id` | Correlates logs, events, connectors, APIs | `trace-821` |
| `idempotency_key` | Prevents duplicate retry processing | `ar-1042-grant-reports-p1-v3` |
| `source_event_id` | Links JML/HRIS/PAM events | `hr-mover-555` |
| `source_version` | Detects updated source data | `version=37` |
| `target_account_id` | Pinpoints actual target account | `saas-user-1042` |
| `policy_version` | Approval/authorization policy basis | `IAM-ACCESS-V8` |

### 10.1. Why Not Use Email as a Key?

Emails and usernames change or get recycled. One person can hold multiple SaaS accounts, tenants, and contract relationships. Using email as an idempotency key or sole target ID risks **matching the wrong person and provisioning another account**.

Rely on **stable identity IDs, reconciled target IDs, and tenants** per data contract.

### 10.2. Idempotency Does Not Guarantee Policy Remains Valid

A task holding a valid idempotency key may be **obsolete** after Mover/Leaver. Before retrying grants, check **current** JML and policy status; never replay stale work merely because a key lacks completion.

## 11. Tracking Submission and Input Validation

Upon submission, store an **initial snapshot** and validate inputs before requesting approvals.

### 11.1. Minimum Data

1. Valid requester and beneficiary identities.
2. Entitlement/resource/tenant in a governed catalog.
3. Action type: grant, revoke, change, extend.
4. Business justification and work-relationship source.
5. Policy-compliant start/end dates.
6. Owning person/group and approver flow.
7. Approval/SoD prerequisites and privilege limits.
8. Active policy at submission time.

### 11.2. When Data Is Missing

Transition to `NEEDS_INFO` specifying:

- Missing fields.
- Accountable party.
- Response deadline.
- Whether SLA pauses or continues per rules.
- Change history and reasons.

**Never silently edit entitlements or widen request scope** while supplementing details. Changing `report:read` to `report:admin` requires **re-evaluating policy and approvals**.

## 12. Tracking Validation: Is the Access Policy-Compliant?

Validation answers "does the request qualify to enter decision-making?", not final approval.

Checks typically cover:

- Relationship status from HRIS/VMS/sponsor.
- Account/tenant IDs and exact identity links.
- Valid entitlement owner and scope.
- Existing access vs. duplicate grant handling.
- Requested duration and maximum caps.
- **RBAC/ABAC/PBAC:** role, project, tenant, resource type.
- **Separation of Duties (SoD):** conflicting roles or transactions.
- Sensitive data, privileged roles, or MFA/JIT mandates.
- Whether the subject is locked, revoked, or Leaver.

### 12.1. Duplicate Access Is Not Always an Error

If a user already holds the exact entitlement from **another active assignment**, handle the new request as `ALREADY_ENTITLED` or link as supplemental basis per design. Never blindly double-provision and mark complete if actual **scope, expiry, or grant source** differs from desired.

### 12.2. Revalidate Before Granting

An employee may be active at submission yet resign before provisioning day. Never use a **submission-time status snapshot** to skip live JML checks.

## 13. Tracking Multi-Tier Approvals

Requests may require approvals from managers, resource owners, security, or privileged approvers.

```mermaid
sequenceDiagram
    autonumber
    actor R as Requester
    participant W as IAM Workflow
    participant M as Manager
    participant D as Data Owner
    participant S as Security / SoD
    participant P as Provisioning
    participant T as Target
    R->>W: Submit request
    W->>W: Validate identity, target, policy
    W->>M: Approval step 1
    M-->>W: Approved
    W->>D: Approval step 2
    D-->>W: Approved
    W->>S: Check SoD / privileged policy
    S-->>W: Eligible / approved
    W->>W: Recheck effective date and JML
    W->>P: Grant request item
    P->>T: SCIM / API / PAM
    T-->>P: Applied response
    P->>T: Read back entitlement
    T-->>P: Observed state
    P-->>W: VERIFIED or exception
    W-->>R: Status + permitted information
```

### 13.1. Sequential and Parallel

- **Sequential approval:** manager decides first, data owner second.
- **Parallel approval:** multiple owners receive simultaneously; policy decides whether **all**, quorum, or any single member must approve.
- **Conditional approval:** involves Security/PAM only when the role is privileged.
- **Delegated approval:** authorized delegate decides for an absent approver.

Specifications must clarify **who can decide, thresholds, and when a rejection ends the flow**.

### 13.2. SoD and Self-Approval

Requesters seeking admin privileges must not self-approve when policy requires two independent parties. Verify actual approver identities—including under delegation or group approvals—rather than comparing display names.

### 13.3. Approval Expiration

Approvals lose validity if entitlement, beneficiary, tenant, scope, or risk changes. If a request undergoes material post-approval edits, **invalidate affected approvals and require re-approval** rather than preserving `APPROVED` for altered content.

## 14. Who Holds the Request and What Are Step SLAs?

Tracking must expose **current owner** and **deadline**. Example:

| Stage | Primary Owner | Configurable Reference SLA |
|---|---|---|
| Validation | IAM workflow or support team | Submission to validation outcome |
| Manager approval | Assigned manager | Policy decision deadline |
| Resource owner approval | Data/Application owner | Resource review deadline |
| Privileged review | Security/PAM | SoD/MFA/JIT evaluation |
| Provisioning | Connector/target owner | Time to apply at target |
| Verification | Reconciliation owner | Post-update reconciliation window |
| Revocation | IAM/security and target owner | Time until access ceases |
| Exception remediation | Assigned owner | Remediation deadline by risk tier |

**SLA numbers must be organizationally approved**; no single figure fits all access requests. Typically separate routine grants from **Leaver revocations or high-risk privileges**.

### 14.1. Clock Milestones

- `submitted_at`: tracking begins.
- `stage_entered_at`: current step begins.
- `due_at`: completion deadline.
- `paused_at` and `pause_reason`: when pausing is permitted.
- `escalated_at`: escalated timestamp.
- `completed_at`: finished per explicit criteria.

Never **auto-pause SLAs** whenever setting `NEEDS_INFO` just to polish metrics. Enforce strict pause criteria and auditing.

## 15. Reminders, Escalation, and Avoiding Spam

When requests stall too long, workflows can:

1. Send reminders to the current approver.
2. If overdue, notify the approver's manager or authorized backup owner.
3. For privileged/Leaver tasks, alert Security or incident queues.
4. Support pre-approved delegation/backup approvers.
5. Log escalation timestamps and new accountable owners.

### 15.1. Escalation Is Not Auto-Approval

**Overdue does not mean approved.** For grant requests, the safe default is **do not grant** without mandatory approval. Any policy exceptions require explicit rules, owners, and auditing.

### 15.2. Useful Event-Driven Notifications

| Event | Recipient | Appropriate Details |
|---|---|---|
| `REQUEST_SUBMITTED` | Requester/beneficiary | ID, scope, initial state |
| `APPROVAL_REQUIRED` | Approver | Purpose, role, scope, expiration |
| `NEEDS_INFO` | Requester | Missing fields, owner, deadline |
| `APPROVED` | Requester | Approved, **does not promise active access yet** |
| `PROVISIONING_FAILED` | IAM/target owner | Task ID, redacted error, priority |
| `ACCESS_VERIFIED` | Beneficiary | Active target/role and expiration |
| `EXPIRING_SOON` | Beneficiary/owner | Expiration date and renewal instructions |
| `REVOCATION_FAILED` | Security/owner | Access may remain live; act immediately |

Avoid sending users error logs containing secrets or unnecessary internal account IDs.

## 16. Approved Differs From Provisioned and Verified

This is the single most critical distinction in access request tracking.

```text
SUBMITTED
   |
   v
APPROVED                  <- Business/SoD/owner decision
   |
   v
PROVISIONING              <- Connector dispatching action
   |
   v
APPLIED                   <- Target confirms mutation
   |
   v
VERIFIED                  <- Readback/authorization evidence
   |
   v
ACTIVE_UNTIL_EXPIRY       <- Access effective within window
   |
   v
REVOKE_REQUESTED
   |
   v
REVOKED_VERIFIED
```

### 16.1. HTTP Success Is Not Enough

A SCIM PATCH updating a Group returning `200 OK` or `204 No Content` only proves **the API processed the request per its contract**. Effective access can still depend on role mapping, local groups, session caches, issued tokens, and async propagation.

### 16.2. Do Not Notify "Access Granted" Prematurely

At `APPROVED`, portals should say **"Request approved; provisioning access."** Only after `VERIFIED` within scope should it announce **"Access granted in System X."** If targets remain incomplete, display succeeded vs. pending parts clearly.

## 17. Tracking Execution Tasks Across Multiple Targets

A single request can spawn multiple tasks; track **status, attempts, and evidence per task**.

Example project-onboarding request:

| Task | Target | Operation | Status | Note |
|---|---|---|---|---|
| T1 | Directory | Add group `project-p1` | `VERIFIED` | Membership read back |
| T2 | Report SaaS | Assign role `p1-viewer` | `APPLIED` | Role not yet read back |
| T3 | Wiki | Add viewer | `RETRY_PENDING` | API timeout |
| T4 | IdP | Evaluate MFA policy | `NOT_APPLICABLE` | No IdP change needed |

Overall status: **`PARTIALLY_FULFILLED` / `VERIFYING`** per model. Never mark the entire request `DONE` just because T1 succeeded.

### 17.1. Recommended Task States

```text
QUEUED -> DISPATCHED -> ACKNOWLEDGED -> APPLIED -> VERIFYING -> VERIFIED
                                  |             |               |
                                  v             v               v
                               FAILED       RETRY_PENDING     DRIFT_FOUND
```

Add `SCHEDULED` for future-effective actions. For jobs canceled by Leaver/new policy, mark `SUPERSEDED` and ensure **they cannot retry**.

### 17.2. Separate Retry Count From Business Status

A task with `attempts=5` can still succeed after readback. Store **attempt history**, redacted responses, and retry reasons to diagnose connector reliability.

## 18. SCIM Provisioning and Readback

SCIM 2.0 typically supports `Users` and `Groups`; exact capabilities vary by provider. Tracking must distinguish IAM requests from SCIM operations.

### 18.1. Example: Provisioning via Group Membership

An approved task granting `project-p1-viewer` to `target-user-1042` may send:

```http
PATCH /scim/v2/Groups/group-project-p1 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        { "value": "target-user-1042" }
      ]
    }
  ]
}
```

This applies only when the provider supports `Groups` and PATCH. The API may error, respond asynchronously, or update without immediately surfacing application permissions.

### 18.2. What Must Readback Verify?

- Exact Group `group-project-p1`, right tenant.
- Member matches **target user ID**, not just email.
- Group → app role mapping remains valid.
- Account is not disabled or blocked by policy.
- Scope `project:P1` and expiry do not exceed the request.
- If local permissions exist outside SCIM, reconcile those sources.

**Never assume `GET /Groups` alone proves app permissions:** some SaaS apps store direct roles or use separate caches.

### 18.3. Targeted Member Removal

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-1042\"]"
    }
  ]
}
```

Avoid `remove path=members` when removing a single user so you do not wipe the whole member list. Upon timeout, **read back state** before retrying.

## 19. Tracking in the Joiner Lifecycle

**Joiner** combines access requests with baseline role auto-provisioning.

Illustrative flow:

1. HRIS emits `JOINER_APPROVED` with `identity_id` and start date.
2. IAM verifies identity, creates accounts, or correlates existing ones.
3. IGA computes baseline roles from assignment, source, and live policy.
4. Valid default roles may use **policy-driven approval** per rules; sensitive roles need separate approval.
5. Requests/tasks are created per application.
6. Prior to effective date, requests stay `SCHEDULED`.
7. On effective date, connectors provision accounts and entitlements.
8. IdP/MFA supports authentication; apps enforce their own authorization.
9. Readback and reconciliation verify new permissions.
10. Notify user **access is ready** only once outcomes pass.

### 19.1. Do Not Grant Access via Pre-Provisioning

An account created early for email/hardware prep does not automatically gain production data access. Tracking must separate **account created**, **account enabled**, **role granted**, and **access verified**.

### 19.2. Canceled Joiner

If a candidate declines to join, unexecuted grant tasks must move to `SUPERSEDED`/`CANCELLED`. If an account already landed, run revocation workflows per rules. Block stale jobs from retrying and granting post-cancel.

## 20. Tracking in the Mover Lifecycle

**Mover** is a role/department/project change that can demand **granting new access and revoking old access** in one coordinated flow.

Example user moving from Project P1 to P2:

| Stage | Before | After |
|---|---|---|
| HR assignment | P1 | P2 |
| Desired role | `p1-viewer` | `p2-viewer` |
| Grant task | None | Add `p2-viewer` if approved |
| Revoke task | None | Remove `p1-viewer` if unjustified |
| SoD | P1 roles | Check overlapping P1/P2 access |
| Verification | Prior P1 access | P2 present; P1 absent if revoked |

### 20.1. Do Not Mark Mover Complete When Only Granting Succeeded

Mover requires **both directions**:

```text
desired_roles = roles_from_current_valid_assignments(identity)
observed_roles = read_effective_roles_across_targets(identity)

grant_candidates = desired_roles - observed_roles
revoke_candidates = observed_roles - desired_roles
```

If P2 is provisioned yet P1 lingers against policy, keep **`PARTIAL_FAILURE`/`REVOKE_PENDING`**. Never close as complete just because the user opened the new app.

### 20.2. Time-Bound Handover

If business permits retaining P1 for three days, record an **approved exception, `expires_at`, owner, and scheduled revoke task**. Track until **revocation is verified**, never stopping permanently at approval.

## 21. Tracking in the Leaver Lifecycle

**Leaver** tracking ties directly to **residual access** risk. Account locking may succeed at the IdP while SaaS sessions, PATs, SSH keys, or direct roles persist.

### 21.1. Typical Tasks to Track

1. Ingest authoritative Leaver event and effective timestamp.
2. Disable IdP or block new authentications.
3. Revoke IdP sessions and refresh tokens as capable.
4. Disable/deprovision target accounts via SCIM/APIs.
5. Remove groups, roles, direct entitlements.
6. Handle local sessions, PATs, API keys, SSH keys, PAM leases.
7. Check service accounts managed by the user to **transfer ownership**, not blindly delete workloads.
8. Reconcile access on critical targets.
9. Open incidents/exceptions for rights unrevoked within SLA.

### 21.2. Prioritize Revocation Without Waiting for Grant Approvals

For verified Leavers, IAM can typically execute **authorized lifecycle events** without normal role-grant approval chains. Still verify **exact identity, relationship, and scope**: someone ending Contract A while Contract B remains active may retain B-scoped permissions.

### 21.3. When Is Leaver Marked Verified?

Once appropriate evidence passes per control scope. Example:

- `IdP account disabled: VERIFIED`.
- `SaaS role removed: VERIFIED`.
- `PAM session terminated: VERIFIED`.
- `Legacy SSH key removal: UNVERIFIED`.

Overall status **is not fully complete** while critical paths remain `UNVERIFIED`; assign an owner, deadline, and compensating controls.

## 22. Short-Lived Requests, Renewals, and Expiration

Temporary access must be tracked end-to-end across **both granting and revocation**.

### 22.1. Time-Bound Access Lifecycle

```mermaid
flowchart LR
    A["Request + approval"] --> B["Scheduled start"]
    B --> C["Grant + verify"]
    C --> D["Active until expiry"]
    D --> E{"Renewal approved?"}
    E -->|Yes pre-expiry| F["Reevaluate policy + new expiry"]
    F --> D
    E -->|No| G["Revoke at expiry"]
    G --> H["Readback + revoked verified"]
```

### 22.2. Do Not Auto-Renew

If a user requests extending access, `EXTEND_ACCESS` must evaluate:

- Active work relationship.
- Genuine ongoing need and duration.
- Whether resource/role changed.
- Whether approver retains authority.
- Live SoD, MFA, and risk tier.
- Maximum duration and JIT/PAM policies.

**Expired rights lacking valid renewal approvals must be revoked per policy.**

### 22.3. Request Expiry Differs From Target Expiry

An IAM `expires_at` field does not guarantee the SaaS app supports native expiry. Where absent, IAM must **schedule revocation tasks**, monitor, and read back results. If timers/jobs fail, reconciliation must still catch them.

## 23. Privileged Requests and Emergency Access

Requests for `production_admin` or `database_owner` may need:

- Multi-party approvals per SoD.
- Step-up MFA or phishing-resistant auth.
- PAM/JIT instead of standing privilege.
- Fix ticket/purpose and host/DB scope.
- Short TTL and session brokering/recording per policy.
- Alerting and post-review.
- Tracking until **permissions/credentials/sessions cease**.

### 23.1. PAM Tracking Milestones

| Milestone | Explanation |
|---|---|
| `ELIGIBILITY_APPROVED` | User eligible to request privilege, not yet active |
| `CHECKOUT_REQUESTED` | Session/credential requested |
| `ACTIVATED` | Privilege actually activated |
| `SESSION_OPENED` | Access session began |
| `SESSION_CLOSED` | Broker reported session ended |
| `CREDENTIAL_ROTATED` | Secret rotated at target per mechanism |
| `PRIVILEGE_REVOKED_VERIFIED` | Actual permissions verified removed or expired |

**Session closure does not automatically invalidate previously disclosed static credentials.** Rotate or revoke at the target where appropriate.

### 23.2. Break-Glass

Emergency access must use **pre-governed channels** with limits, auditing, alerts, and post-incident reviews. Never turn "urgent" into **auto-approving all admin rights** or skipping subject verification.

## 24. Canceling Requests, Request Edits, and Superseded Jobs

Senders may want to cancel or edit requests across stages.

| Stage | Behavior to Address |
|---|---|
| `DRAFT` | Editable/cancelable per creator permissions |
| `APPROVAL_PENDING` | Cancellation terminates unfinished approvals |
| `APPROVED`/`SCHEDULED` | Cancellation must block scheduled grant jobs |
| `FULFILLING` | May have partially landed; inspect and spawn compensating revoke |
| `FULFILLED_VERIFIED` | Do not merely flip ticket to `CANCELLED`; needs revocation request |
| `REVOKING` | Never abort revocation just because a user clicks "Cancel" against policy |

### 24.1. Canceling Requests Differs From Reversing Access

If a user cancels after SCIM added a group, determine **whether any basis remains**. If none, spawn and verify a revoke task. If another valid request backs the role, do not delete it mistakenly.

### 24.2. Versioning Content Edits

If a requester changes an entitlement from `viewer` to `admin`:

- Increment `request_version`.
- Log changed fields.
- Invalidate stale approvals.
- Re-run validation/SoD.
- Cancel old-version grant tasks if unexecuted.
- Never treat a new request as approved via an old ID.

## 25. Retries, Idempotency, and Out-of-Order Events

IAM relies on multiple queues and APIs prone to **timeouts, duplicate events, and out-of-order delivery**.

### 25.1. Example: Stale Grant After Leaver

```mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS
    participant IAM as IAM Workflow
    participant Q as Task Queue
    participant APP as Target SaaS
    HR->>IAM: Joiner approved, version 10
    IAM->>Q: GRANT role P1, source v10
    Q->>APP: SCIM add member
    APP--xQ: Timeout / unknown
    HR->>IAM: Leaver, version 11
    IAM->>APP: Revoke access / disable
    IAM->>Q: Mark grant v10 SUPERSEDED
    Q->>IAM: Retry grant v10?
    IAM-->>Q: DENY retry; desired state changed
    IAM->>APP: GET and reconcile
    APP-->>IAM: Observed entitlement
    IAM->>IAM: VERIFIED or escalation
```

### 25.2. Requirements for Safe Retries

1. **Idempotency key** identifying the exact task, avoiding redundant sends.
2. **Source version** detecting stale events.
3. **Policy version and live desired state** deciding if execution remains allowed.
4. **Readback before retry** when timeouts leave outcomes uncertain.
5. Jittered backoff, attempt limits, and deadlines.
6. Explicit `RETRY_PENDING`, `FAILED`, `SUPERSEDED` states.
7. Never re-grant post-Leaver simply because an old task sat in a queue.
8. Credential-free auditing of attempts and outcomes.

### 25.3. Technical Retries vs. Re-Opening Approvals

An API retry for a **still-valid approved request** may not require user resubmission. Yet if scope/role/beneficiary changed, **re-evaluate** per policy rather than assuming old approvals hold.

## 26. Event Logs and Derived Aggregate State

Large systems may use **governed event logs** recording every state transition and deriving **current state** from history.

Example event stream:

```text
2026-11-23T02:15Z REQUEST_SUBMITTED
2026-11-23T02:16Z REQUEST_VALIDATED
2026-11-23T02:20Z MANAGER_APPROVED
2026-11-23T02:28Z DATA_OWNER_APPROVED
2026-12-01T00:00Z PROVISIONING_STARTED
2026-12-01T00:00Z TARGET_CHANGE_APPLIED
2026-12-01T00:01Z TARGET_READBACK_VERIFIED
2027-01-01T00:00Z EXPIRY_TRIGGERED
2027-01-01T00:00Z REVOCATION_STARTED
2027-01-01T00:01Z REVOCATION_VERIFIED
```

### 26.1. Never Overwrite History

If an admin flips `FAILED` to `VERIFIED` without recording who, why, and what evidence, the system **lacks auditability**. Log event/state transitions with:

- Actor or service identity.
- Before/after transition.
- Timestamp and correlation ID.
- Policy/source version.
- Reason or redacted error code.
- References to evidence and approvals.

### 26.2. Protect Event Logs Against Tampering

Per audit requirements, use append-only storage, segregated permissions, retention, and tamper detection. No need to claim any store is "mathematically immutable"; the core focus is **protecting integrity, historical traceability, and accurate state recovery**.

## 27. Concurrency: Two Actors Modifying One Request

Possible races:

- Manager approves just as requester cancels.
- Data owner denies while admin overrides.
- Leaver arrives just as worker provisions.
- Two connectors simultaneously add/remove a group.
- Extension request lands as revocation job starts.

### 27.1. Optimistic Concurrency

Use `request_version` or revision numbers. Apply transitions only if the version matches what was read.

```text
transition(requestId, expectedVersion, nextState):
    current = loadRequest(requestId)

    if current.version != expectedVersion:
        return CONFLICT_RETRY_WITH_FRESH_STATE

    if not allowedTransition(current.state, nextState):
        return INVALID_TRANSITION

    if nextState grantsAccess:
        assertCurrentRelationshipAndPolicy()

    saveStateAndOutboxAtomically(current, nextState)
```

This is **pseudocode**. Production systems need transaction boundaries, event publication handling, uniqueness, and double-fulfillment guards.

### 27.2. Transactional Outbox

If the DB saves `APPROVED` yet publishing the provisioning event fails, the workflow stalls. A **transactional outbox** commits state changes and outbox events in one transaction, with a publisher retrying dispatch to reduce desynchronization.

Outboxes **do not yield end-to-end exactly-once** with SCIM/SaaS. Connectors still require deduplication and idempotency.

## 28. Eventual Consistency and Unknown States

Targets may update asynchronously, IdPs may lag syncing groups, or APIs may time out after applying changes.

### 28.1. UNKNOWN Is Not FAILED

- `UNKNOWN`: target outcome unconfirmed.
- `FAILED`: evidence confirms operation failed or state is wrong.
- `APPLIED`: target reported application.
- `VERIFIED`: readback/evidence satisfies criteria.

**Never retry infinitely right after `UNKNOWN`**, which can duplicate grants or mint extra credentials/tokens. Read back and verify target IDs.

### 28.2. Tune Polling to Target Capabilities

If a SCIM provider propagates roles with lag, IAM can **poll readback with backoff and deadline** per SLA. Never hardcode "wait 5 seconds then mark `VERIFIED`" without evidence.

### 28.3. Readback Must Not Disrupt Production

Never test `invoice:approve` by **approving a live invoice**. Use entitlement readback APIs, test environments, or non-mutating permission checks if supported. For hazardous actions, follow approved safe test procedures.

## 29. Reconciliation: From Request to Effective Access

Reconciliation compares **desired access** against **observed access** per sources and policies.

```text
Desired:
  I-1042 -> project-p1-viewer until 2027-01-01
  I-1042 -> no production_admin

Observed:
  reports-saas -> project-p1-viewer PRESENT
  cloud-console -> production_admin PRESENT

Result:
  reports-saas item = VERIFIED
  cloud-console = UNEXPECTED_ENTITLEMENT
  open security remediation
```

### 29.1. Inspect Beyond Requested Items

A user can gain out-of-band permissions via:

- Direct SaaS grants.
- Nested groups.
- Leftover roles post-Mover.
- Guest accounts in other tenants.
- PATs or API keys.
- Vault privileged credentials.
- Dynamic-group RBAC/ABAC mappings.

Reconciliation should detect **unjustified effective access** even when no new requests were submitted.

### 29.2. Revocation Must Preserve Valid Overlapping Access

If Linh holds `project-p1-viewer` from **two valid assignments**, expiring one request does not automatically require stripping the whole role. Evaluate **all active grant sources**, especially when entitlements merge into one membership.

## 30. Tracking Account and Session State Beyond the Request

**Tracking role requests** goes beyond checking one group. Usable access also depends on:

| Component | Potential Impact |
|---|---|
| **IdP session** | User already authenticated; can SSO without re-prompting |
| **Application session** | Local cookie/session with independent lifetime |
| **OIDC access/refresh token** | Can call APIs or refresh tokens per policy |
| **SAML assertion** | Already consumed to establish SP session |
| **RBAC local role** | May persist after IdP group removal |
| **ABAC attributes** | Project/tenant attributes may lag updating |
| **PAM lease** | Temporary privilege with dedicated duration and revocation |
| **API key/PAT** | Independent of SSO sessions |
| **SSH key** | May remain on hosts after IdP account lock |

**Disabling IdP does not automatically kill all app sessions**, and SCIM PATCH is not a token revocation protocol. For Leavers or sensitive access, track **the exact credential type and revocation scope**.

## 31. Audit Trail and Traceability Evidence

A complete request lets auditors trace **business rationale → policy/approvals → execution tasks → target state → revocation time**.

### 31.1. Suggested Audit Metadata

| Field | Purpose |
|---|---|
| `request_id`, `item_id`, `task_id` | Links request to technical operations |
| `actor_id`, `beneficiary_id` | Who decided / who received |
| `target_system`, `target_account_id` | Target system and account |
| `entitlement_id`, `resource_scope` | Permission and scope |
| `event_type`, `from_state`, `to_state` | State transition |
| `event_time`, `effective_at`, `expires_at` | Business and technical timestamps |
| `policy_version`, `source_version` | Decision basis |
| `approval_id`, `approver_id` | Approval evidence |
| `connector_operation_id` | Links operation to API/queue |
| `verification_ref`, `verified_at` | Readback and verification scope |
| `error_code`, `exception_owner` | Error and owner tracking |

### 31.2. Example Audit Event

```json
{
  "event_id": "ARE-2026-0132",
  "request_id": "AR-2026-01042",
  "item_id": "ARI-1042-1",
  "task_id": "TASK-799",
  "actor_type": "SCIM_CONNECTOR",
  "actor_id": "connector-reports",
  "event_type": "ENTITLEMENT_VERIFIED",
  "from_state": "VERIFYING",
  "to_state": "VERIFIED",
  "target_system": "reports-saas",
  "target_account_id": "saas-user-1042",
  "entitlement_id": "project-p1-viewer",
  "policy_version": "IAM-ACCESS-V8",
  "source_version": 37,
  "observed_state": "PRESENT",
  "verified_at": "2026-12-01T00:01:00Z",
  "correlation_id": "trace-821"
}
```

Never store full request headers carrying bearer tokens, session cookies, or sensitive data in audit logs; log only purpose-bound metadata/reference IDs.

## 32. Request Tracking Dashboards

Dashboards should serve **two distinct audiences**: requesters and operations teams.

### 32.1. Self-Service Dashboard

Display per viewer permissions:

- Request ID and access description.
- Clear status: awaiting approval, in progress, needs info, succeeded, errored.
- Current approver/tier **within permitted visibility**.
- Submission, expected, and expiration timestamps.
- Valid actions: supply info, cancel unprovisioned request, request renewal.
- Per-target outcomes for multi-target requests.

### 32.2. IAM Operations Dashboard

Can also surface:

- Queues by status and target.
- Approaching/breached SLAs.
- Error codes and retry counts per connector.
- Requests `APPROVED` yet `NOT_PROVISIONED`.
- Tasks `APPLIED` yet `UNVERIFIED`.
- Expired rights not yet `REVOKED_VERIFIED`.
- Leavers with any target `ACTIVE`/`UNKNOWN`.
- Invalid approval delegations or SoD conflicts.
- Version drift between HRIS/IGA sources and target systems.

**Never expose secrets, tokens, or sensitive HR info merely because a user can view a dashboard.**

### 32.3. Useful Filters

`status`, `request_type`, `owner`, `target_system`, `tenant`, `risk_tier`, `overdue`, `expires_soon`, `JML_event_type`, and `verification_status`.

## 33. KPIs and SLOs to Measure

| Metric | Meaning |
|---|---|
| **Submission-to-decision time** | Time from submit to approve/reject decision |
| **Decision-to-provision time** | Time from approval to target application |
| **Provision-to-verify time** | Wait time for readback evidence |
| **End-to-end fulfillment time** | Submit to verified access |
| **Approval backlog** | Requests waiting on approvers over time |
| **SLA breach rate** | Overdue percentage by request type/risk |
| **Partial failure count** | Unfinished multi-target requests |
| **Connector retry rate** | Technical error/load frequency on connectors |
| **Unverified entitlement count** | Applied rights lacking verification evidence |
| **Expiry revocation lag** | Revocation delay past expiration date |
| **Leaver residual-access age** | How long access could persist post-Leaver |
| **Reopened/superseded requests** | Old requests superseded by newer states |
| **SoD denial rate** | Requests blocked due to conflicts |
| **Exception age** | Time unresolved exceptions stay open |
| **User notification timeliness** | Timeliness of progress updates |

### 33.1. Do Not Optimize the Wrong Goal

Shortening approval times by **auto-approving privileged rights** inflates KPIs while raising risk. Likewise, flipping to `DONE` right after HTTP 200 lowers dashboard fulfillment times while blinding residual-access tracking.

SLOs must prioritize **accurate permissions, timely revocation, and reliable evidence** over raw closed-ticket volume.

## 34. API and Event Model for Querying Status

In integrated platforms, UIs query requests via APIs. The example below is an **illustrative contract**, not a standard SCIM endpoint or specific vendor API.

### 34.1. Querying a Request

```http
GET /api/access-requests/AR-2026-01042 HTTP/1.1
Host: iam.example.org
Authorization: Bearer <redacted-token>
Accept: application/json
```

Possible response:

```json
{
  "request_id": "AR-2026-01042",
  "overall_status": "PARTIAL_FAILURE",
  "beneficiary_id": "I-1042",
  "requested_by": "I-3201",
  "last_updated_at": "2026-12-01T00:08:00Z",
  "items": [
    {
      "item_id": "ARI-1042-1",
      "target": "reports-saas",
      "operation": "GRANT",
      "status": "VERIFIED",
      "verified_at": "2026-12-01T00:01:00Z"
    },
    {
      "item_id": "ARI-1042-2",
      "target": "wiki-saas",
      "operation": "GRANT",
      "status": "RETRY_PENDING",
      "retry_after": "2026-12-01T00:15:00Z"
    }
  ]
}
```

### 34.2. Webhook Events

Systems can emit `ACCESS_REQUEST_STATUS_CHANGED` events to notify UIs or downstream services, carrying:

- Stable `event_id` for consumer idempotency.
- `request_id`, `item_id`, and `request_version`.
- `from_state`, `to_state`, `occurred_at`.
- `correlation_id` and minimal metadata.
- Signatures/source auth and replay protection per design.

**Never let webhooks act as approval or granting authorities** without verified sources, signatures, ordering, and policy checks. Consumers must check versions and reject stale events overwriting newer states.

## 35. Fulfillment Tracking Orchestrator Pseudocode

One way to model this is giving each task a target ID, desired state, and authoritative source.

```text
function processAccessTask(taskId):
    task = loadTask(taskId)
    request = loadRequest(task.requestId)

    if task.state in {VERIFIED, SUPERSEDED}:
        return

    identity = loadCurrentAuthoritativeIdentity(request.beneficiaryId)
    policy = loadCurrentPolicy()
    desired = computeDesiredEntitlement(identity, task.target, policy)

    if task.operation == GRANT and desired != PRESENT:
        markTask(task, SUPERSEDED, "No longer authorized")
        audit(task)
        return

    if task.operation == REVOKE and desired == PRESENT:
        verifyOtherValidAssignmentsBeforeRevocation()

    target = resolveVerifiedTargetAccount(task)
    if target is UNKNOWN:
        setException(task, "TARGET_MAPPING_UNCERTAIN")
        return

    observed = readTargetState(target, task.entitlementId)

    if observed == desired:
        markTask(task, VERIFIED)
        appendEvidence(task, observed)
        return

    if task.isDue and task.retryBudgetRemaining:
        dispatchOperationIdempotently(task, desired)
        markTask(task, VERIFYING)
    else:
        escalateToOwner(task)

    audit(task)
```

This is **conceptual pseudocode**, not production-ready code. For `REVOKE` in Leaver flows, prioritize fail-safe policies so revocation tasks are never skipped merely because desired-state calculation lacked a source.

### 35.1. Additions Needed for Production

- Per-API authorization for requesters/approvers/connectors.
- Transactions, optimistic concurrency, and transactional outboxes.
- Idempotency keyed by request item/target/operation/version.
- Retries/backoff, rate limiting, and dead-letter queues.
- Classification of permanent, transient, and ambiguous errors.
- Guards against duplicate events and stale grants.
- Multi-task status aggregation rules.
- Appropriate monitoring, auditing, and privacy controls.

## 36. End-to-End Walkthrough: Granting P1, Project Transfer, and Resignation

Suppose **Linh** holds `identity_id=I-1042`, works on Project P1, and the company runs HRIS, IAM/IGA, IdP/SSO, SCIM, and ReportCenter.

### 36.1. Submitting the Request

Her manager submits `AR-2026-01042` requesting `project-p1-viewer` for Linh, effective Dec 1 and expiring Jan 1. Portal records request, beneficiary, requester, scope, justification, and timestamps.

**Tracking:** `SUBMITTED → VALIDATING`.

### 36.2. Approval

Workflow checks Linh's active relationship, catalog role, and zero SoD conflict. Manager and data owner approve.

**Tracking:** approval steps `APPROVED`, overall `SCHEDULED` since effective date has not arrived.

### 36.3. Provisioning

On the effective date, IAM sends SCIM PATCH adding `target-user-1042` to Group P1. Target confirms; reconciliation reads back the role.

**Tracking:** `FULFILLING → VERIFYING → FULFILLED_VERIFIED`. Linh receives notification that P1 access is ready, including its expiration date.

### 36.4. Mover

Mid-month, HRIS reports Linh moved to P2. IAM recomputes access and finds P1 no longer justified; creates P1 revoke and P2 grant tasks. P2 Wiki API times out after possibly applying.

**Tracking:** P1 `REVOKED_VERIFIED`, P2 ReportCenter `VERIFIED`, Wiki `UNKNOWN`/`RETRY_PENDING`. Mover stays **`PARTIAL_FAILURE`** until verified.

### 36.5. Leaver

Linh resigns before P2 expires. IAM ingests Leaver, disables IdP, revokes P2 entitlements, and handles tokens/sessions. A legacy SaaS app lacks readback for Linh's API key.

**Tracking:** IdP and SCIM `VERIFIED`; legacy API key `UNVERIFIED`, opening an owned exception with SLA. Offboarding is not reported fully verified.

### 36.6. Lesson

A single request spans **multiple business events and applications**. Storing only final status `DONE` cannot explain why Linh held P1, when she moved to P2, who approved, which task failed, or whether access truly ceased post-Leaver.

## 37. Critical Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| Requester requests access for someone else | Stores exact requester and beneficiary; enforces delegation policy |
| Request missing target/entitlement | `NEEDS_INFO` or validation denial |
| User inactive at submission | Zero permissions granted |
| User active at approval yet Leaver before grant | Grant job blocked/`SUPERSEDED` |
| Manager self-requests and self-approves prohibited role | SoD rejects |
| Data owner denies despite manager approval | No provisioning unless all mandatory approvals pass |
| Approver delegates to ineligible person | Delegation rejected |
| Permission edited from `viewer` to `admin` post-approval | Old approval invalidated |
| Overdue with unresponsive approver | Escalates, **never auto-approves** |
| Approval succeeds yet SCIM errors | Request does not reach `FULFILLED_VERIFIED` |
| One of three targets times out | Target statuses separated; overall partial |
| SCIM PATCH succeeds yet app role missing | `VERIFYING`/`UNVERIFIED` |
| Lacks permission to read target for verification | Marked `UNVERIFIED`, never guessed |
| Target account mapping matches multiple emails | Never mis-provisions; requires ID reconciliation |
| Future-dated effective request | `SCHEDULED`, never provisioned early |
| Temporary request expires | Spawns revocation task and verifies |
| Renewal lacks valid approval | Access not extended |
| Cancel request pre-grant | Cancels pending jobs and blocks retries |
| Cancel after one target landed | Triggers controlled compensation/revocation |
| Requester edits permission while processing | Version conflict triggers re-evaluation |
| Queue delivers duplicate event | Idempotency stops erroneous re-processing |
| Post-grant timeout after target succeeded | Readback before retrying |
| Stale Joiner grant runs post-Leaver | `SUPERSEDED`, never re-grants |
| Mover holds two valid assignments | Preserves validly backed access |
| Access comes from nested/direct group | Reconciliation catches effective access |
| Leaver disables IdP yet PAT persists | Does not mark revocation fully verified |
| PAM JIT expires yet session stays open | Tracked for separate termination and revocation |
| Worker returns `APPLIED` for wrong tenant | Verification rejects |
| Approver clicks stale email link | Authenticated and checked against request version |
| Dashboard queries unauthorized user's request | Blocked by access control |
| Duplicate/out-of-order status webhooks | Consumer validates event ID/version |
| Audit contains bearer tokens or passwords | Redacted; fails security check |
| Testing risky APIs via live business actions | Never executed; use safe test paths |
| Revocation event fires exactly at grant dispatch | Locks/versions/rechecks block policy-violating grant |
| Connector hits rate limit | Backoff/`Retry-After`, maintains SLA and state |
| Async target exceeds deadline | Alerts owner and opens exception |
| Reconciliation finds out-of-band local role | Opens remediation by access source |
| Request `APPROVED` yet `DENIED` by new policy | Re-evaluated; never forced via stale approval |

## 38. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only `status=APPROVED` | Unclear if access actually landed | Separate approval, fulfillment, and verification |
| Treating HTTP 2xx as complete | Misses un-synced roles/caches/sessions | Readback and reconciliation |
| Multi-target request sharing one status | Masks partial failures | Per-item/task statuses |
| No owner for pending steps | Requests stall unaddressed | SLAs and escalation |
| Auto-approving when overdue | Policy-violating grants | Fail closed and governed exception flow |
| Retaining approval after scope edit | Reviewer blind to new permissions | Versioning and re-approval |
| Using email as target ID | Provisioning wrong accounts | Stable identities and target correlation |
| Retrying old grants post-Leaver | Residual access reappears | Source version and desired-state rechecks |
| Only adding roles on Mover | Privilege creep | Track both grants and revocations |
| Deleting whole group to revoke one user | Breaks other users' access | Remove exact membership |
| Extending by quietly editing `expires_at` | Bypasses approval | Audited `EXTEND_ACCESS` workflow |
| Treating disabled account as zero sessions | Tokens/PATs/SSH keys linger | Track multiple credential/target layers |
| Treating `CANCELLED` ticket as revoked access | Granted permissions remain | Compensation and verification |
| Overwriting event history on status edits | Destroys audit trail | Audit events and versioning |
| Dashboard leaks sensitive reasons/credentials | Data exposure | Read access controls and redaction |
| Measuring speed by `DONE` ticket count | Incentivizes premature closures | KPIs on `VERIFIED` and revocation lag |
| Ignoring emergency/PAM actions | Residual admin access | JIT, TTL, session, and credential lifecycles |
| Reconciling from one source only | Misses direct grants | Multiple observed access and ownership sources |

## 39. Checklist for Designing a Tracking System

Before rolling out self-service access requests, IAM teams can check:

- **Identity:** Do requester and beneficiary have stable IDs, right tenants, and valid relationships?
- **Catalog:** Are entitlements, resources, scopes, owners, durations, and risk tiers explicit?
- **Workflow:** Are state machines, transition guards, and per-step owners defined?
- **Approval:** Are manager chains, resource owners, SoD, delegation, and expiry controlled?
- **Provisioning:** Does each target have task IDs, APIs, idempotency, and explicit mappings?
- **Verification:** Is GET/readback or equivalent evidence available? Who owns gaps?
- **JML:** Are effective dates, Mover/Leaver events, stale grants, and multi-assignments handled?
- **Expiration:** Are revocations scheduled and verified upon expiry?
- **SLAs:** Are resolution deadlines, escalations, Leaver priority, and exception owners clear?
- **Security:** Are request read/write authz, MFA/PAM, redaction, auditing, and anti-self-approval solid?
- **Operations:** Are retries, dead-letter queues, outboxes, versioning, and monitoring built in?
- **Evidence:** Can any request trace cleanly to actual target entitlements?

Adapt this checklist to application sensitivity and provider integration depth; no single workflow fits every organization.

## 40. Key Principles to Remember

**Request tracking governs a request from submission through provisioning, verification, expiration, and revocation.** Essential principles:

1. **Separate requests, approvals, tasks, and entitlements:** an approval does not mean access is active.
2. **Separate status by layer:** workflow, provisioning, and actual access can diverge.
3. **Track per item/target:** never mask partial failures in multi-app requests.
4. **Bind every step to stable IDs:** request ID, item ID, correlation ID, identity ID, target ID, policy/source version.
5. **Enforce authorized approvals:** managers, owners, SoD, and privileged exceptions must be governed.
6. **Never auto-approve when overdue:** escalate to resolve queues rather than bypassing policy.
7. **Never grant before effective date:** early account creation or approval does not activate roles early.
8. **Integrate JML:** Joiner grants on time, Mover grants and revokes, Leaver prioritizes blocking residual paths.
9. **Re-check before every grant/retry:** prevent stale Mover/Leaver events or edited/canceled requests from executing.
10. **Reconcile actual access:** SCIM/API success does not verify local roles, tokens, and sessions.
11. **Track both expiry and revocation:** temporary access must not live forever past ticket expiration.
12. **Maintain trustworthy audits:** record who decided, on what basis, what changed, when, and where verified.
13. **Design for retries and concurrency:** idempotency, optimistic versioning, outboxes, and readback on ambiguity.
14. **Protect request data:** never expose secrets or allow unauthorized request viewing/editing.
15. **Measure outcomes over ticket counts:** track verified access, revocation lag, drift, and risk-aligned SLAs.

**Conclusion:** An Access Request workflow is genuinely trustworthy only when the system knows **which step a request is in, who is accountable, which permissions changed, and what evidence proves it**. Connecting tracking with **HRIS, Joiner–Mover–Leaver, IdP, SSO, SCIM, RBAC/ABAC, PAM, auditing, and reconciliation** delivers accurate, timely access, enforces prompt revocation, and reduces **residual access**.
