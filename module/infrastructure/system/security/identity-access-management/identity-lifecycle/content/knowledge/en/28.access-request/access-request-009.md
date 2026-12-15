# Canceling Access Requests in Access Request and Identity Lifecycle Management

## 1. What Is Request Cancellation and Why Does It Matter?

**Access request cancellation/withdrawal** is the action of halting further processing of a **request to grant, modify, or expand access** when it is no longer needed, submitted in error, loses business justification, or is no longer sustained by an authorized party. It is a core part of **Access Request Management** in **Identity and Access Management (IAM)**.

For example, employee Minh submits a request for `finance-report-exporter` on Project Orion. Before the manager approves, the project is reassigned, so Minh clicks "Cancel Request." The system must halt related approval steps, record who canceled and why, and **prevent any permissions arising from that request from being granted**. However, if the request was already approved and a connector is provisioning access, a simple UI "cancel" action may **not suffice to prevent permissions from appearing on the target application**.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, access requests tie into the **Joiner–Mover–Leaver (JML)** identity lifecycle: creating identities and initial permissions, updating roles and access upon job changes, and revoking access upon departure or contract end. Cancellation must coordinate with **IGA, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reconciliation** to avoid leaving residual access.

**Lesson Objectives:** After completing this lesson, you will be able to distinguish cancellation from rejection/approval/revocation, design state lifecycles, determine who can cancel at each stage, resolve race conditions with provisioning, handle multi-target requests, secure cancellation APIs, and verify that **no unintended access is granted or persists from a canceled request**.

> **Key Point:** "Request canceled" is a **workflow state**. It does not prove by itself that changes to **target accounts/entitlements**, sessions, or tokens were prevented or reversed. Once provisioning jobs start, track both **execution state** and **actual permissions**.

## 2. Distinguishing Cancel, Withdraw, Reject, Expire, Revoke, and Rollback

Terms like "cancel," "withdraw," "reject," "expire," and "revoke" are used inconsistently across products. A system must define explicit **business meanings and technical effects**.

| Term | Target Object | Typical Occurrence | Guarantee Required |
| --- | --- | --- | --- |
| **Cancel/Withdraw request** | In-flight request | Requester no longer needs access or mis-submitted | Stop unexecuted steps; handle running provisioning |
| **Reject/Deny request** | Request approval decision | Approver or policy declines | Do not grant access from rejected request; log reason |
| **Expire request** | Request unfinished before deadline | Info-gathering or approval timed out | Stop workflow continuation, block late execution |
| **Revoke access** | Granted permission, group membership, account, credential, or session | Need ended, Mover, Leaver, incident | Actual access removed and verified at target |
| **Rollback/Compensation** | Executed or in-flight provisioning mutations | Mid-flight cancel, partial failure | Conditional reversal respecting permission ownership |
| **Delete request record** | Stored request data | Post-retention when no longer kept | Never replaces cancel/revoke; never erases audits |
| **Disable account** | Account at target/IdP | Leaver or security block | Prevents account use per platform capabilities |
| **Logout/session termination** | Login session | User signs out or admin forces termination | Does not automatically remove roles or entitlements |

Some systems define **Withdraw** as "sender pulls back pre-approval" and **Cancel** as the general operation. Products do not have to adopt those exact names; here, **request cancellation** covers stopping a request **per state and policy**.

**Important:** once a request is `FULFILLED`, "canceling the request" cannot substitute for **access revocation**. Systems should require an independent revocation flow or **convert the cancel action into a linked, verified revocation task**, rather than relabeling history to `CANCELLED`.

### Three Questions Before Canceling

1. **What state is the request in?** Pending approval, approved yet unprovisioned, provisioning, partially granted, or fulfilled?
2. **Who is authorized to cancel?** Requester, beneficiary, manager/sponsor, approver, owner, or IAM operator?
3. **Has the system already altered permissions?** Were groups added, licenses assigned, privileged roles activated, accounts created, tokens/credentials issued, or sessions started?

Without answering question 3, there is **no basis** to claim "no access was granted" post-cancellation.

## 3. What Information Does an Access Request Contain?

To cancel safely, an access request requires **stable identifiers and data correlating workflow to provisioning**. Example business structure:

| Field | Meaning |
| --- | --- |
| `requestId` | Immutable request key |
| `requestType` | New grant, extension, role change, temporary, or privileged |
| `requesterIdentityId` | Person/automation submitting the request |
| `beneficiaryIdentityId` | Intended recipient; may differ from requester |
| `targetAccountId` | Account on target app, if correlated |
| `targetSystemId` and `tenantId` | Affected system/tenant |
| `entitlementId`, `resourceScope` | Exact role/permission/resource |
| `businessJustification` | Need, related project/ticket/contract |
| `requestedFrom`, `requestedUntil` | Desired access window |
| `workflowState` | Request and approval state |
| `executionState` | State of target provisioning operations |
| `requestVersion` | Version guarding concurrent edits or stale reads |
| `sourceEventId`, `lifecycleGeneration` | Link to JML event when applicable |
| `approvers`, `policyVersion` | Approval decisions and policy version |
| `cancelRequestedBy`, `cancelReason`, `cancelRequestedAt` | Cancellation audit trail |
| `linkedRevocationId` | Revocation task when access was already provisioned |
| `targetOperationIds` | Provisioning commands and reconcilable results |

**The requester is not always the beneficiary.** Managers request for employees; HRIS automation submits policy-driven birthright access. A beneficiary may lack permission to self-cancel mandatory corporate access, and a requester may lack authority to cancel owner-governed access after fulfillment.

**Never use email or display name as the primary key** for cancellation or revocation: those values change or get recycled. Always use verified `requestId`, identity IDs, entitlement IDs, and target account/resource IDs.

## 4. Who Is Authorized to Cancel a Request?

Cancellation rights are an **authorization decision**, not a UI button attribute. API callers must be authenticated and checked against **the specific request**, tenant, state, and policy.

| Actor | Appropriate Cancellation Authority | Limits to Enforce |
| --- | --- | --- |
| **Requester** | Withdraw self-created pending requests | Cannot by default cancel others' requests or granted access |
| **Beneficiary** | Decline optional access, withdraw per policy | Cannot cancel mandatory organizational access |
| **Manager/sponsor** | Cancel sponsored request when need/contract changes | Must hold active manager/sponsor relationship |
| **Approver** | Reject or terminate request per policy | Never use "cancel" to bypass approval/audit trails |
| **Application/data owner** | Halt a request due to improper scope or risk | Strictly within owned applications/resources |
| **IAM/IGA operator** | Intervene on stuck requests or incidents | Scoped admin rights, reason codes, audit, and SoD |
| **JML Automation** | Cancel open requests on Leaver/contract expiry | Affect only exact identity and lifecycle generation |
| **PAM operator** | Cancel privileged activation requests per procedure | Does not automatically revoke active sessions unless executed separately |

### Authorization Principles

- **Default deny** if the actor is in the wrong tenant or lacks a valid relationship to the request.
- **State conditions cancellation authority**: pre-approval withdrawal does not automatically cover revoking an active assignment.
- **Separation of Duties (SoD)**: admins should not be able to self-elevate, self-approve, and arbitrarily cancel request evidence.
- **Never trust `requesterId` in request bodies**: derive the actor from verified sessions/tokens; read beneficiary and owner from stored records.
- **Security priority:** during Leaver/incidents, authoritative cancellation must not fail because the individual requester lost login rights; use properly authorized machine-to-machine workflows.

For example, `POST /access-requests/req-52/cancel` must never allow Alice to cancel Bob's request merely by guessing `req-52`. That would be **Broken Object-Level Authorization (BOLA/IDOR)**.

## 5. Access Request State Lifecycle

A simplistic model with only `PENDING` and `CANCELLED` struggles with asynchronous provisioning. Separate **request workflow state** from **target execution state**, and explicitly define terminal states.

### Illustrative State Machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit
    DRAFT --> CANCELLED: Cancel draft
    SUBMITTED --> PENDING_APPROVAL: Enter approval
    PENDING_APPROVAL --> REJECTED: Reject
    PENDING_APPROVAL --> CANCELLED: Withdraw pre-grant
    PENDING_APPROVAL --> APPROVED: Approve
    PENDING_APPROVAL --> EXPIRED: Time out
    APPROVED --> SCHEDULED: Wait for effective date
    APPROVED --> PROVISIONING: Start execution
    SCHEDULED --> PROVISIONING: Schedule due
    APPROVED --> CANCEL_REQUESTED: Cancel before/during execution
    SCHEDULED --> CANCEL_REQUESTED: Cancel schedule
    PROVISIONING --> FULFILLED: All targets complete
    PROVISIONING --> PARTIAL: Some targets fail
    PROVISIONING --> CANCEL_REQUESTED: Cancel while running
    PARTIAL --> CANCEL_REQUESTED: Cancel remainder
    CANCEL_REQUESTED --> CANCELLED: Verified zero unintended grants
    CANCEL_REQUESTED --> CANCELLATION_PARTIAL: Unable to halt/revoke all
    CANCELLATION_PARTIAL --> CANCELLED: Remediate and readback
    FULFILLED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

This is a **suggested state machine**, not a mandatory enum for all IAM/IGA tools. Products may use `WITHDRAWN`, `TERMINATED`, `CANCELLED_AFTER_APPROVAL`, or split sub-workflows. What matters is that **final semantics** never contradict actual permissions.

### Distinguishing Workflow State and Execution State

| Workflow State | Accompanying Execution States | Primary Meaning |
| --- | --- | --- |
| `PENDING_APPROVAL` | `NOT_STARTED` | No basis to grant access yet |
| `APPROVED` | `NOT_STARTED` or `QUEUED` | Approval decided; may not be executed yet |
| `PROVISIONING` | `RUNNING` | Side effects may already exist on a target |
| `CANCEL_REQUESTED` | `QUEUED`, `RUNNING`, or `UNKNOWN` | Attempting to stop/cancel or remediate granted access |
| `CANCELLATION_PARTIAL` | `SOME_GRANTED` or `UNVERIFIED` | Insufficient proof of zero residual access |
| `CANCELLED` | `NONE_GRANTED` or `COMPENSATED_VERIFIED` | Committed cancellation scope achieved |
| `FULFILLED` | `ALL_GRANTED_VERIFIED` | Access granted; needs revocation if later unneeded |

**Never force `FULFILLED → CANCELLED` to "erase old requests."** Once fulfilled, keep `FULFILLED` history and launch a **linked revoke workflow** with its own state. Even if an organization labels that action "cancel access," UI/APIs must distinguish **revoking granted access** from withdrawing a request.

## 6. Cancellation Conditions by Stage

| Stage | What Can Be Done? | What to Verify |
| --- | --- | --- |
| **DRAFT** | Delete/cancel requester's draft | Zero provisioning tasks created |
| **SUBMITTED/PENDING_APPROVAL** | Withdraw/cancel request; stop reminders | No concurrent approval/execution just completed |
| **APPROVED, NOT_STARTED** | Unschedule and block provisioning workers | No dequeued job about to run |
| **SCHEDULED** | Cancel before `effectiveAt` | Scheduler will not emit jobs post-cancel |
| **PROVISIONING** | Mark `CANCEL_REQUESTED`, block unstarted steps, inspect running steps | May need compensating revocation for landed access |
| **PARTIAL** | Cancel unfinished steps and address succeeded steps | Avoid accidentally revoking access owned by other requests |
| **FULFILLED** | Cannot "withdraw" pre-grant; open revoke/change request | Handle actual permissions and sessions/tokens |
| **REJECTED/EXPIRED/CANCELLED** | Idempotent no-op or return terminal state per API contract | Zero new side effects or resurrected access |

An **approved** request is not always **provisioned** yet. In some platforms, approval and provisioning happen almost immediately; rely on an **execution ledger** rather than assuming `APPROVED` has zero side effects.

### Is Canceling Mandatory Access Permitted?

Some permissions are **birthright access** or mandated by corporate policy—e.g., employees needing intranet portal access to complete HR tasks. When access is mandatory, requesters may lack authority to self-cancel; route the need to **updating business conditions** or admin policy rather than allowing arbitrary opt-out. Decisions depend on authoritative sources and organizational rules.

## 7. Canceling Before Approval: Simple Yet Still Requires Controls

In `PENDING_APPROVAL`, the goal is **halting the workflow** without creating access.

Safe sequence:

1. Authenticated user calls `CancelRequest(requestId, reason)`.
2. IAM reads the request within the right tenant and checks actor authorization.
3. Verify current version to prevent races with concurrent approval.
4. Conditionally transition to `CANCELLED` if certain **zero provisioning jobs exist**.
5. Log audit and `AccessRequestCancelled` event with new version.
6. Stop approval reminders, reject subsequent approval calls, and close linked tickets per rules.
7. Notify only requester/beneficiary/approvers who genuinely need to know.
8. Reconcile to ensure no provisioning job sits queued or runs from a stale snapshot.

### Canceling Does Not Erase Approval History

If an approver already received notices or viewed the request, retain request history per retention policy. Audits may need who viewed, approved, or attempted post-cancel approval. **Never delete request rows from the database just to clear an inbox**; transition state and filter them from "action needed" lists.

### Delayed Notifications

An approver may click an old email link after the requester canceled. Approval APIs must check **the latest state** and reject the action, never trusting stale notifications or UI pages loaded minutes earlier.

## 8. Canceling After Approval Yet Before Provisioning

This stage causes frequent confusion: **approval exists**, yet target access may not exist yet due to schedules or queues.

Example timeline:

```text
09:00  Request R-104 approved
09:01  IAM enqueues operation G-77 to add User to Group
09:02  Requester sends cancel R-104
09:03  Worker dequeues G-77
09:04  SCIM provider returns 200
```

If the worker reads only the `G-77` payload created at 09:01 without **re-checking whether the request remains valid at 09:03**, the system grants access after cancellation. To prevent this:

- Cancellation must **persistently update state and version** before confirming to the requester.
- Workers check **live state, request version, and eligibility** immediately before executing side effects.
- Enqueued but unstarted jobs can be **skipped** with reason `CANCELLED_REQUEST`.
- If the worker already started, cancel transitions to **`CANCEL_REQUESTED`** and awaits actual outcomes; never assume an in-flight HTTP call can be "pulled back."
- Only after ensuring zero grants landed can the workflow transition to `CANCELLED`.

**Merely deleting a queue message is insufficient** if a consumer already popped the job, retries sit in a dead-letter queue, or another connector created work. Block at both **decision source** and execution point.

## 9. Canceling While Provisioning Runs: Race Conditions and Uncertain Outcomes

A race condition occurs when cancellation and granting access shared state without guaranteed ordering.

```mermaid
sequenceDiagram
    autonumber
    participant U as Requester
    participant A as Access Request API
    participant DB as Workflow DB
    participant W as Provisioning Worker
    participant T as Target App/SCIM
    U->>A: Cancel R-104
    A->>DB: Record CANCEL_REQUESTED and new version
    W->>DB: Re-read request + operation lease
    alt Worker not permitted to start
        W->>W: Skip grant and log audit
        W-->>DB: Operation CANCELLED_NOT_EXECUTED
    else Operation already sent to target
        W->>T: Grant may complete
        T-->>W: Success/timeout/unknown
        W->>DB: Record observed outcome or UNKNOWN
        A->>T: Coordinate readback/compensation if warranted
    end
    A->>DB: Compute final state from observed access
    A-->>U: CANCELLED or CANCELLATION_PARTIAL
```

An HTTP call may **have been processed on the server** even if the client timed out. Therefore, cancellation must never claim "no access granted" simply because no response arrived. When uncertain, mark **`UNKNOWN`/`UNVERIFIED`** and perform target-ID readback.

### Preventing Lost Updates With Versioning

Suppose Approval and Cancel run simultaneously:

- Approval reads request version 8 and prepares to transition to `APPROVED`.
- Cancel also reads version 8 and wants to transition to `CANCELLED`.

If both write blindly, the later write overwrites the earlier history. Use **optimistic concurrency/CAS** or appropriate transactions:

```sql
-- Illustrative SQL for workflow DB, not SCIM API
UPDATE access_request
SET workflow_state = 'CANCEL_REQUESTED',
    version = version + 1,
    cancelled_by = :actor_id,
    cancel_requested_at = :now
WHERE request_id = :request_id
  AND version = :expected_version
  AND workflow_state IN ('APPROVED', 'SCHEDULED', 'PROVISIONING');
```

If zero rows update, reload state to see if it was already canceled, completed, or incremented, and respond per API contract. **Never update solely by `requestId` while skipping state and authority guards.**

### Races After the Final Check

Even if a worker verifies `ACTIVE` before calling the target, cancellation can arrive **between that check and the HTTP grant**. Strong guarantees require **leases/fencing tokens, serialization, or transactionally locked `RUNNING` states** plus monitored compensation. One atomic transaction cannot span unrelated SaaS APIs that lack distributed transaction support.

## 10. Canceling Multi-Target Requests: Partial Cancellation

A single request can spawn **multiple operations**:

```text
Access Request R-530: "Join Project Orion"
  O-01: Create User in Project Portal        -> SUCCEEDED
  O-02: Add to Group readers                 -> SUCCEEDED
  O-03: Assign analytics license             -> QUEUED
  O-04: Grant report-exporter role in SaaS   -> RUNNING
  O-05: Send notification                    -> NOT_STARTED
```

When canceled in this state:

1. Block O-03/O-05 if unstarted and lacking other obligations.
2. Determine whether O-04 had side effects; may transition to `UNKNOWN`.
3. For O-01/O-02, decide whether **compensation** is needed based on grant provenance and dependencies.
4. Check actual Users/Groups/licenses/roles on every provider.
5. Never close as `CANCELLED` if access from **that request** persists when policy requires revocation.
6. If one target cannot be remediated immediately, record `CANCELLATION_PARTIAL` with owner, deadline, and risk mitigation.

**Never reverse everything by deleting a shared User.** That User might have existed beforehand or serve other valid grants; compensation must inspect **grant provenance** and dependencies to avoid breaking valid access outside the canceled request.

### Per-Line-Item Decisions

If a request contains three entitlements and the requester wants to cancel **only one**, the model must support **partial withdrawal** or guide creating a new request per policy. Never run "cancel all" because the UI dropped an `itemId`.

## 11. Cancel and Compensation: Reversing Exactly What Happened

**Compensation** is **conditional reversal/undo** when a distributed workflow has partially executed. It is not an atomic database rollback; targets may have issued tokens, sent emails, or triggered irreversible actions.

| Side Effect Already Occurred | Possible Compensation | Security/Business Caveat |
| --- | --- | --- |
| Created new User solely for request | Disable/delete per policy and ownership | Never delete if account is used by other valid flows |
| Added member to Group | Remove member if grant belonged solely to canceled request | Check other requests/policies needing that membership |
| Assigned application role | Revoke role via target admin API | Direct grants or other groups may keep same privilege |
| Granted privileged activation | Deactivate/revoke and end privileged session | Old PAM sessions/tokens may persist in TTL window |
| Issued token or credential | Revoke/rotate per provider capability | Cannot "un-issue copies" by deleting local DB rows |
| Emailed access invite link | Invalidate invite/link/time-bound token | Cannot recall delivered emails |
| Created user-authored resources | Assess data, business rollback if allowed | Never delete others' data due to canceled access request |
| Approved invoice/executed transaction | Use dedicated business remediation flow | Canceling access request does not reverse completed business actions |

### Provenance Principle

Before removing a grant, ask **whether it pre-existed the request**, was granted by another request, represents birthright access, and who owns the source decision. Request `R-101` may have added a user to `finance-readers`, while `R-102` independently requires that group. If canceling `R-101` blindly removes membership, `R-102` breaks unintentionally.

**Reconciling toward live desired state** is safer than "reversing every historical operation." Remove/revoke only when **no other valid basis remains**. Reference counting can assist certain mappings, yet never replaces policy and authoritative sources.

## 12. Events, Queues, Outboxes, and Idempotency

Access Request systems typically integrate **workflow engines, message queues, provisioning connectors, and target SaaS apps**. Cancellation must be modeled as a durable event with business ordering and safe replayability.

A resilient architecture can use:

- **Request state/version** persisted at the workflow authority.
- **Transactional outbox** committing request state and cancel event in one DB transaction.
- **At-least-once delivery** with **idempotent consumers** for redelivered messages.
- **Per-operation IDs and lease/fencing tokens** to reject stale jobs.
- **Saga/compensation orchestration** for partially executed tasks.
- **Reconciliation** comparing desired vs. observed state after timeouts/lag.
- **Dead-letter/retry policies** handling transient faults without re-granting old rights.

```mermaid
flowchart LR
    R["Cancel API"] --> DB["Request DB + version"]
    DB --> O["Transactional outbox"]
    O --> Q["Message broker"]
    Q --> W["Provisioning worker"]
    W -->|Check latest request + fencing| DB
    W -->|Conditional grant/revoke| T["Target: SCIM/PAM/SaaS"]
    T --> OBS["Observed state"]
    OBS --> REC["Reconciliation"]
    REC --> DB
    DB --> A["Audit + notifications"]
```

**Never trust queue arrival order as business order.** An older `APPROVED` event can arrive after `CANCELLED`. Consumers must verify **live version and state** before issuing grants.

### Idempotent Cancel API

If a requester clicks "Cancel" twice over slow networks, the second click must not trigger two conflicting revocations. APIs can use client-supplied `Idempotency-Key` and/or server-generated `requestId + cancelOperationId` with policy-defined retention. **`Idempotency-Key` is not a mandatory SCIM header** and represents an Access Request API contract.

If the request is already `CANCELLED` for the same reason, return the equivalent terminal state; if `FULFILLED`, never flip it to `CANCELLED` due to a late retry.

## 13. Cancellation and Joiner Events

**Joiner** starts with identity verification and registration, HRIS/contract confirmation, IAM account creation, and initial permissions—covering both **automatic/birthright access** and **requested access**.

### Canceling Requested Access Before Start Date

A manager requests supplemental app access for a pre-start hire. Before the effective date, plans change. Cancellation must stop that grant, including jobs scheduled for `effectiveAt`. If a user account was already created for onboarding preparation, **do not auto-delete the account** while it serves other valid requests.

### Joiner Canceled as a No-Show

When HRIS confirms a candidate **did not join**, this is not merely a "Cancel Access Request" button; it is an **authoritative source state change** requiring canceling all related grant requests, blocking scheduled activations, and handling pre-created accounts/credentials.

**Never let self-service cancellation substitute for HRIS updates.** If an employee self-cancels an app request while remaining `ACTIVE`, never infer they left the company. Conversely, when HRIS confirms a no-show, never wait for individual requesters to log in and click cancel.

### Preventing Duplicate Accounts Post-Cancellation

An account creation request times out and gets canceled; an admin sees no result and submits a new one. Without correlation by `identityId`, provider ID, and event version, two accounts can be created. Before re-creating, look up and verify **whether the earlier account actually exists**.

## 14. Canceling Requests in Mover

**Mover** happens when employees change position, team, manager, project, or legal entity. Pending requests can become **invalid** even before expiration.

Example:

```text
10:00  Request R-701: grant CRM_CUSTOMER_EXPORT for Sales
10:05  HRIS Mover: employee transfers to Finance at 12:00
10:10  Sales manager cancels R-701
10:12  Stale approval email still sits in inbox
12:00  IGA computes new Finance desired access
```

System requirements:

1. Cancel or invalidate pending requests incompatible with the **new job code/scope**.
2. Block stale approvals from issuing grants past the Mover effective time.
3. For already-granted old access, **revoke per new role desired access**, not just cancel requests.
4. Run **SoD** checks when old and new rights overlap.
5. Gate handover exceptions with owner, scope, `expiresAt`, and dedicated approval.
6. Refresh or invalidate sessions/tokens carrying stale claims within accepted risk windows.

**Do not blindly cancel every request merely because a manager changed** if the access still fits duties and policy; instead, re-evaluate new approvers/sponsors and authority. Cancellation rules depend on business context and timing, not any single field changing.

## 15. Leaver and Contract Expiration: Canceling Open Requests Is Not Enough

For **Leavers**, prioritize **blocking existing access**. Canceling open requests only prevents new permissions from those pending items.

A Leaver workflow may include:

1. Ingest **HRIS/contract event** from authoritative source with `identityId`, version, `effectiveAt`.
2. Cancel or invalidate **all open requests** for that beneficiary matching the lifecycle generation.
3. Disable corresponding **scheduled grants, pending privileged activations, and queued provisioning jobs**.
4. Disable/block accounts and auth in **IdP/Directory**, including access granted outside access requests.
5. Revoke app access via **SCIM/API/PAM**, covering direct and inherited roles.
6. Handle **sessions, refresh tokens, access tokens, API keys, PATs, SSH keys, vault access** per platform capabilities and risk.
7. Reconcile final target states; record `PARTIAL` with owner and deadline if access lingers.

**Never mark Leaver complete solely because all requests moved to `CANCELLED`.** Long-standing rights from `FULFILLED` requests, default groups, local accounts, and non-SSO credentials may remain.

### B2B Guests

Contractor A can keep signing in to **Company A's home IdP** after their contract for **Company B's** resources expires. B must cancel pending requests, disable local guest accounts, and revoke entitlements per **B's contract registry/sponsor**, never waiting for A to disable the home account.

### Rehire

When a former employee returns, IAM must check **lifecycle generation**, re-verify identity, and compute new access. Retries of old canceled requests must never grant admin roles during the new rehire era. **Never auto-restore historical requests** just because an account or email reappears.

## 16. Canceling Privileged and PAM/JIT Requests

**Privileged Access Management (PAM)** and **Just-in-Time (JIT)** flows use requests for temporary admin rights. Canceling privileged requests carries higher security impact than routine read requests.

| Privileged State | Cancellation Request | Corresponding Action |
| --- | --- | --- |
| Unapproved | Sender withdraws request | Stop approval; create no eligibility/activation |
| Eligibility approved | Cancel eligibility request | Remove eligibility if backed solely by canceled request |
| Upcoming activation window | Cancel JIT schedule | Prevent activation and subsequent token issuance |
| Active activation | End access immediately | **Deactivate/revoke session/role**, not just cancel workflow |
| Unexpired privileged session | Emergency cancellation | Terminate session/credential per PAM/target capability |
| Admin actions already executed | Post-facto cancellation | Does not undo executed actions; investigate/remediate per business |

For example, an engineer requests `prod-deploy-admin` for 45 minutes, gets approved, and activates for 10 minutes. Clicking "Cancel Request" must be unambiguous: **halt request** vs. **terminate active privileged session**. Updating only ticket status leaves the active role open for the full 45 minutes. High privileges should expose an explicit **"Terminate Privileged Access"** action or workflow tied directly to PAM/targets.

**Upon detecting abuse or Leaver, security controls must prioritize immediate revocation** without waiting for requester withdrawal. This path requires appropriate admin privileges, auditing, and safeguards against abusing it to disrupt peers' legitimate access.

## 17. Canceling Service Account and Workload Identity Requests

Requests do not serve interactive humans alone. Projects request permissions for **service accounts, CI/CD pipelines, Kubernetes workloads, or managed identities**.

### Bind Requests to Real Workloads

A service request should store:

- `serviceId`, accountable owner, and backup owner.
- `workloadIdentity`, issuer/subject/audience if federated.
- Environment, resource scope, API actions, and duration.
- Change ticket, approvers, policy version, and created credentials/trusts.
- Dependent deployment or job state to gauge operational impact of canceling.

For example, a pipeline requests `orion-prod-deployer` yet the project delays deployment. If unprovisioned, cancellation halts the request. If a cloud role was provisioned or tokens remain valid, **remove trust/assignments, handle short-lived credentials as possible, and verify API calls from the workload are denied**.

### Owner Leaver Is Not Workload Leaver

When the engineer who created a service account leaves, **request ownership** must transfer; never delete a production workload serving active business tasks simply because its former owner became a Leaver. Conversely, if the workload itself is decommissioned, cancel pending grants **and revoke actual permissions**, including tokens, secrets, certificates, and IAM trusts.

**Never treat the Cancel button as a secret-management tool.** Issued credentials must be revoked/rotated via secret managers, cloud IAM, or issuers rather than "withdrawn" via request statuses.

## 18. Batch, Multi-User, and Parent–Child Cancellations

Systems may let managers submit bulk requests for 50 employees, or one parent request containing multiple line items across targets. Clarify:

- **Cancel parent:** stops all unfinished child requests, or just closes the summary wrapper?
- **Cancel child:** halts one specific entitlement without touching siblings?
- **Cancel for beneficiary:** in multi-user requests, can one recipient be removed?
- **Cancel approval task:** does canceling one approver's step cancel the entire request?
- **Cancel scheduler:** stops a single activation or all future occurrences?

Illustrative layout:

```text
Parent R-900 "Onboard team Orion"
  R-901 user A -> Project Portal login    : FULFILLED
  R-902 user A -> report-export           : PENDING_APPROVAL
  R-903 user B -> project-reader          : PROVISIONING
  R-904 user C -> privileged-admin        : SCHEDULED
```

Canceling the parent yields: `R-902 CANCELLED`, `R-903 CANCEL_REQUESTED`, `R-904 CANCELLED`, while `R-901 FULFILLED` enters revocation if policy demands. **Never set parent to `CANCELLED` to mask a `PARTIAL` child.** Report aggregate `PARTIALLY_CANCELLED` or equivalent per contract.

**Never turn parent-cancel rights into unrestricted permission to edit every child beneficiary's resources.** Every child enforces its own actor, tenant, scope, and policy boundaries—especially for privileges.

## 19. Canceling Requests Does Not Erase Existing Access: SCIM, IdP, SSO

IAM systems typically span two tiers:

1. **Workflow:** who requested, who approved, request progress, whether canceled.
2. **Target access:** actual Users/Groups, roles, account states, sessions, and credentials across IdP/apps.

Common components:

| Component | Action on Cancel | What Cannot Be Inferred |
| --- | --- | --- |
| **IGA/Access request** | Stop unfinished grant decisions, audit | All target roles removed |
| **SCIM client/provider** | Halt unexecuted POST/PATCH; compensate if User/Group added | SCIM has a generic "cancel request" endpoint |
| **IdP/SSO** | Prevent planned account or group grants from this request | Workflow cancellation logs out all sessions |
| **Directory/LDAP** | Drop queued group-add ops; read back memberships | DN/Group caches updated instantaneously |
| **Application API** | Stop role assignments or revoke direct grants if needed | Removing SCIM group removes direct grants |
| **PAM/PIM** | Stop or end eligible/active privileges and sessions | Canceled approval invalidates issued tokens |
| **Resource server/PEP** | Evaluate live access per policy and target state | Validly signed token automatically reflects request cancel |

**SCIM v2** provides User/Group management per service provider contract; **there is no generic standard SCIM "Cancel Access Request" operation**. If IAM dispatched a PATCH adding a member, cancellation must orchestrate **SCIM membership removal**, and only when no other valid source demands that role.

### Compensation Example With SCIM Groups

Suppose request `R-310` solely granted Group `sp-group-orion` to User `sp-user-723`, then got canceled mid-flight. If readback confirms membership came **solely from the canceled request** with no other policy retaining it, the client can send:

```http
PATCH /scim/v2/Groups/sp-group-orion HTTP/1.1
Authorization: Bearer <CONNECTOR_TEST_TOKEN>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"sp-user-723\"]"
    }
  ]
}
```

**Illustrative** request, never use real tokens. Check provider `PATCH` support, schemas, and Group/User IDs; handle errors; and **GET/readback** to verify membership/entitlement. **Never send `PATCH active=false` for the whole User just to cancel one role request** while other valid permissions remain.

### SSO Sessions Are Not Request Status

Users may stay logged into SSO after canceling a request; that is fine if baseline access remains valid. What must be blocked is **access stemming from the canceled request**. Conversely, if privileged access landed and tokens/sessions carry those claims, apply appropriate revocation/TTL/runtime authorization controls.

## 20. Designing Cancellation APIs

An Access Request service may expose a dedicated endpoint such as:

```http
POST /api/access-requests/req-104/cancel HTTP/1.1
Authorization: Bearer <REQUESTER_SESSION_TOKEN>
Content-Type: application/json
Idempotency-Key: cancel-req-104-v9
If-Match: "9"

{
  "reasonCode": "NO_LONGER_REQUIRED",
  "reason": "Project reassigned"
}
```

This is an **illustrative application API**, not an endpoint defined by SCIM/OIDC/SAML. `If-Match`, `Idempotency-Key`, and body field names are **system design choices**.

An **illustrative** response when cancellation is accepted yet executes asynchronously:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "req-104",
  "workflowState": "CANCEL_REQUESTED",
  "executionState": "RECONCILING",
  "cancelOperationId": "cancel-604",
  "message": "Cancellation request accepted; verifying provisioning state."
}
```

**Do not promise `200 OK` = all targets finished.** When compensation and reconciliation are required, `202 Accepted` accurately communicates **cancellation received**, not completed. Clients can GET the request/cancel operation later for terminal status.

### Error Codes and Behaviors to Define

| Scenario | Example API Outcome | Explanation |
| --- | --- | --- |
| Valid request, zero provisioning | `200 OK` with `CANCELLED` | Terminal state verified per contract |
| Cancellation requires async work | `202 Accepted` | Accepted; does not claim access revoked |
| Caller unauthorized | `403 Forbidden` or `404 Not Found` per resource-hiding policy | Never leak cross-tenant requests |
| Unauthenticated | `401 Unauthorized` | Insufficient token/session |
| Request missing | `404 Not Found` | Do not enumerate valid IDs |
| Request already fulfilled | `409 Conflict` with revocation guidance | Cannot "cancel" granted access |
| Stale version | `412 Precondition Failed` when supporting `If-Match` | Client must refresh state |
| Invalid input | `400 Bad Request` or `422` per contract | Malformed reason code or body |
| Retry same cancel operation | Return idempotent result | Avoid duplicate grant/revoke calls |

These are **application design recommendations**, not mandatory SCIM status tables. Publish clear semantics for frontend and integration consumers.

## 21. UI and Notifications: Avoid Misleading "Canceled" Messages

Good UX conveys **actual state** without hiding in-flight provisioning activity.

### Distinguish Messages

- **"Request canceled prior to provisioning"**: show only once verified zero grants resulted.
- **"Cancellation accepted; checking provisioned access"**: accurate for `CANCEL_REQUESTED`.
- **"Cancellation incomplete; handling residual access"**: accurate for `CANCELLATION_PARTIAL`.
- **"Request already completed; submit a revocation request"**: accurate for `FULFILLED` if revoke does not auto-launch.
- **"You lack permission to cancel this request"**: proper authorization error without leaking out-of-scope details.

### Who Gets Notified?

Per policy and sensitivity: requester, beneficiary, manager/sponsor, pending approvers, app/role owners, or IAM operators. Not every past participant needs spam. For privileged requests, canceling or ending sessions may alert Security/PAM.

**Never send "access has been revoked" upon merely receiving a cancel request.** Messages must mirror `workflowState` and `executionState`, especially when providers time out.

### Email Links and Access Control

Email Cancel buttons must lead into an application enforcing real **authentication/authorization**, never performing destructive mutations via easily forwarded links. If using action tokens in links, protect against CSRF, replay, expiration, and URL/log leakage per design.

## 22. Security: Common Attacks and Failures

| Threat | Example | Mitigation |
| --- | --- | --- |
| **BOLA/IDOR** | Alice cancels Bob's request by changing the URL ID | Object-level auth by actor, tenant, owner |
| **CSRF** | External site triggers cancel using existing session cookies | CSRF tokens/`SameSite` per design; no state-changing GETs |
| **Stale approval** | Approver uses old link post-cancel | Version/state check inside approval transaction |
| **Queue replay** | Old Approved event arrives after Cancelled | Source version, fencing, and live state checks |
| **TOCTOU** | Worker checks status then grants just as cancel arrives | Leases/serialization, pre-side-effect checks, reconciliation |
| **Duplicate cancellation** | Double-click spawns two conflicting revokes | Idempotency keys and operation ledgers |
| **Wrong-target compensation** | Removing group from another person sharing email | Stable IDs, verified mappings + tenant + provenance |
| **Privilege misuse** | Admin cancels security request to conceal grant | SoD, independent audits, reason codes, approvals |
| **Cross-tenant cancel** | Tenant A token mutates Tenant B request | Enforce tenant scope in queries and authorization |
| **Rehire resurrection** | Old request retry grants role in new era | Lifecycle generations and source versions |
| **Fail open on queue/PDP error** | Cancel confirmed yet worker grants on missing check | Guard at worker/target; fail-safe per policy |
| **Log tampering** | Deleting cancel or misgrant trails | Append-only/tamper-evident audits per design |
| **PII/secret leakage** | Logging raw tokens or private justification details | Redaction, retention, and log ACLs |
| **Denial of service** | Actor spams thousands of cancels flooding queues | Rate limits, idempotency, and quotas |

**Cancellation integrity matters as much as provisioning integrity.** Tight granting controls fail if unauthorized users can cancel colleagues' requests, or if canceled requests secretly execute from stale queues.

### Never Use Client-Sent `reason` as Authorization

User-supplied cancel reasons must be validated/sanitized against XSS or log injection. They aid accountability yet **never substitute for identity, permission, and state checks**. A self-asserted `"urgent-security"` string grants zero authority to cancel someone else's privileged request.

## 23. Pseudocode: Handling Cancellation in the Workflow Service

The pseudocode below illustrates a **versioned, idempotent, asynchronous** cancellation API. Functions and enums are **examples**, not a real product API.

```text
cancelAccessRequest(requestId, authenticatedActor, reason, expectedVersion, idemKey):
    require authenticatedActor.isAuthenticated()
    require reasonIsAcceptable(reason)
    require trustedTenantContext(authenticatedActor)

    if cancellationLedger.contains(idemKey, authenticatedActor, requestId):
        return cancellationLedger.returnPreviousResult(idemKey)

    transaction:
        request = requestRepository.loadForUpdate(requestId)
        if request == NOT_FOUND:
            return NOT_FOUND_OR_FORBIDDEN

        require authorization.canCancel(
            actor=authenticatedActor,
            request=request,
            target=request.target,
            workflowState=request.workflowState
        )

        if request.version != expectedVersion:
            return STALE_VERSION

        if request.workflowState == FULFILLED:
            return REVOKE_REQUIRED

        if request.workflowState in [REJECTED, EXPIRED, CANCELLED]:
            return ALREADY_TERMINAL

        request.workflowState = CANCEL_REQUESTED
        request.cancelRequestedBy = authenticatedActor.identityId
        request.cancelReasonCode = reason.code
        request.version = request.version + 1

        cancellation = ledger.createOnce(
            requestId, idemKey,
            currentVersion=request.version
        )
        outbox.enqueue(
            eventType="ACCESS_REQUEST_CANCEL_REQUESTED",
            requestId=requestId,
            requestVersion=request.version,
            cancelOperationId=cancellation.id
        )
        audit.recordCancelDecisionWithoutSecrets(request, authenticatedActor)

    return ACCEPTED_WITH_OPERATION_ID(cancellation.id)
```

**Note:** `loadForUpdate` represents row-locking database transactions; real systems may use optimistic concurrency/CAS. Every **approval** and **provisioning** path must also verify versions/states—not only the cancel API—or an in-flight approval transaction could overwrite a confirmed cancellation.

### Why Not Transition Directly to CANCELLED

Never mark `CANCELLED` before verifying whether **enqueued/running operations** produced side effects. For requests guaranteed never to have reached provisioning, an optimization can transition straight to `CANCELLED` post-transaction; for ambiguous states, hold in `CANCEL_REQUESTED` until reconciliation finishes.

## 24. Pseudocode: Worker Guard Against Post-Cancel Provisioning

Provisioning workers must treat request state/version as a **gate against late grants**, without assuming a single early check suffices.

```text
processProvisioningOperation(operationId):
    op = operationLedger.load(operationId)
    request = requestRepository.loadCurrent(op.requestId)

    if request.lifecycleGeneration != op.lifecycleGeneration:
        markOperationSkipped("STALE_LIFECYCLE")
        return

    if request.version != op.expectedRequestVersion:
        markOperationForReevaluation("STALE_REQUEST_VERSION")
        return

    if request.workflowState in [CANCEL_REQUESTED, CANCELLED,
                                  REJECTED, EXPIRED]:
        markOperationSkipped("REQUEST_NO_LONGER_APPROVED")
        return

    if not currentlyEligibleAndApproved(request):
        markOperationSkipped("NO_CURRENT_AUTHORIZATION")
        return

    lease = operationLedger.acquireExecutionLease(op)
    if lease == NOT_GRANTED:
        return

    current = requestRepository.loadCurrent(op.requestId)
    if current.isCancellationRequestedOrNoLongerEligible():
        releaseLeaseAndSkip(op)
        return

    result = targetConnector.performWithCorrelationAndLeastPrivilege(op)
    operationLedger.recordSuccessFailureOrUnknown(op, result)

    if requestRepository.loadCurrent(op.requestId).isCancellationRequested():
        reconciliation.enqueue(op.requestId, op.targetId)

    return result
```

**This is not an atomic guarantee between workflow DB and SaaS.** Cancellation can land after the last check or mid-HTTP call. The workflow needs:

- **Execution leases/fencing** or suitable serialization where feasible.
- **Target operation IDs** and `UNKNOWN` handling on lost responses.
- **Readback** to see whether the grant landed.
- **Live-desired-state compensation**, never removing access validly held via other requests.
- **Reconciliation** and exception owners if targets lack revocation or visibility.

Rather than promising an impossible absolute "never grant post-cancel" across distributed non-transactional APIs, adopt a realistic security invariant: **detect and revoke any late grants within SLA**, while blocking usage via runtime authorization where possible.

## 25. Audit Trail and Post-Cancellation Reconciliation

When disputes arise ("I canceled yet still got access"), audits must reconstruct the **exact sequence of decisions, actions, and target states**.

### Essential Fields

| Group | Recommended Fields | Purpose |
| --- | --- | --- |
| Request | `requestId`, item IDs, target/tenant, entitlement, request version | Pinpoint exact request |
| Actor | `identityId`, actor permissions, action type, delegated authority | Prove authorized cancellation |
| Decision | Prior/new state, reason code, policy version, effective time | Explain decision |
| Approval | Approver, approval status, receipt/revocation timestamps | Detect competing approvals |
| Provisioning | Operation ID, queue/worker, attempts, connector, outcome | Trace issued grants |
| Target | Provider ID, observed groups/roles, readback timestamp | Verify real permissions |
| Compensation | Revoke job, state, owner, deadline | Remediate leftover rights |
| JML | HRIS event ID, source version, lifecycle generation | Guard against stale events |
| Security | Token/session residual checks, SoD findings | Identify lingering exposure |
| Notification | Recipients, status content, timestamp | Prevent false completion notices |

**Never log raw bearer tokens, passwords, API keys, private keys, session cookies, or full sensitive identity payloads.** Use reference IDs, redaction, and policy-governed log access. Apply minimization and retention if cancel reasons contain personal data.

### Three Evidence Layers Required

1. **Workflow evidence:** request canceled by authorized actor at exact version/state.
2. **Execution evidence:** queued/running operations skipped, completed, or compensated.
3. **Runtime observed evidence:** access from the canceled request does not exist or cannot be used against policy on target resources.

Achieving only layer 1 **does not prove** safe cancellation. For targets lacking runtime observability, explicitly report **visibility limits**, risk assessment, and accountable owners.

## 26. Monitoring, KPIs, and SLAs for Cancellation

The goal is not boosting Cancel clicks, but **preventing unwanted grants and remediating late grants**.

| Metric | Question |
| --- | --- |
| **Pre-provision cancellation success rate** | Share of pre-execution cancellations creating zero grants? |
| **Cancellation finalization latency** | Time from cancel receipt to verified `CANCELLED`? |
| **Late grants after cancel** | Were entitlements granted past recorded cancel timestamps? |
| **Compensation required rate** | How often did revocation run because granting went ahead? |
| **Compensation verified rate** | Share of revocations confirmed successful at targets? |
| **`CANCELLATION_PARTIAL` backlog** | Count and age of unresolved partial cancellations? |
| **Duplicate cancel/replay rate** | Frequency of retries or replayed stale events? |
| **Unknown target state count** | Timed-out operations lacking readback? |
| **Unauthorized cancel attempts** | Signs of BOLA/cross-tenant abuse? |
| **Cancellation-related privilege creep** | How long did residual access from canceled requests persist? |
| **Approval-after-cancel attempts** | Did approvers/automation act on stale snapshots? |
| **Orphaned test or production accounts** | Half-created accounts lacking owners/identity mappings? |

**Tie SLAs to risk.** Internal document reading vs. production admin activations demand different blocking/revocation deadlines. Privileged requests warrant faster security intervention and monitoring—never apply a blanket "24 hours for everything" regardless of risk.

### Operational Handling When Target Systems Fail

If a SCIM provider returns `429`, times out, or PAM is down, cancellation may stay `CANCELLATION_PARTIAL`. Distinguish retryable faults (`429`, `503`, timeouts) from configuration/permission faults (`400`, `403`). Use bounded retries, backoff, and alerts—and **never re-emit grants** from stale messages.

## 27. Minimum Cancellation Test Matrix

Run tests in a **sandbox with synthetic identities/entitlements**, never simulating revocations on production accounts.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| C-01 | Requester cancels draft | Draft closed; zero provisioning |
| C-02 | Requester cancels while `PENDING_APPROVAL` | Stale approvals cannot proceed |
| C-03 | Cancel before `SCHEDULED` grant is due | Scheduler never grants access |
| C-04 | Approver approves concurrently with cancel | Only one valid transition per version |
| C-05 | Worker pops queued job post-cancel | Worker skips, zero grant |
| C-06 | Cancel while SCIM PATCH runs | `CANCEL_REQUESTED`, readback, and compensation |
| C-07 | Target provisioned yet response timed out | Do not assume unprovisioned; reconcile |
| C-08 | Request already `FULFILLED` | Route to revocation; never rewrite history |
| C-09 | Request canceled twice | Idempotent, zero duplicate revokes |
| C-10 | Stale approval event arrives post-Cancelled | Never reopens/grants access |
| C-11 | Three-target request fails one target | `PARTIAL`, clear owner/deadline |
| C-12 | Cancel one line item in multi-item request | Leaves sibling items untouched |
| C-13 | Cancel group grant backed by another valid source | Preserves membership needed by other policies |
| C-14 | Cancel active privileged role grant | Triggers required PAM revocation/termination |
| C-15 | JWT/SSO session retains old permissions | Runtime check per revocation/TTL policy |
| C-16 | Leaver occurs with pending grants | Cancels new grants and deprovisions old access separately |
| C-17 | Mover arrives while approval pending | Re-evaluate eligibility; never grant old role |
| C-18 | Rehire after Leaver | Old cancel/grant events never affect new generation |
| C-19 | Guest contract expires while home IdP stays active | Target guest/entitlement blocked |
| C-20 | Workload owner departs while service runs | Transfer owner; never delete active workload |
| C-21 | Tenant A user cancels Tenant B request | Denied without leaking request existence |
| C-22 | Request triggered via external CSRF | Zero state change |
| C-23 | IAM operator lacks target scope | Cannot cancel out-of-scope requests |
| C-24 | Provider changed Group/User ID or unclear mapping | Manual review; never remove wrong account |
| C-25 | Queue replay and out-of-order events | Versioning/fencing prevents late grants |
| C-26 | Cancel API times out post-commit | Retry returns identical result without duplicate processing |
| C-27 | Compensation fails `403` | `PARTIAL` and escalation; never reports complete |
| C-28 | Provider `429`/`503` | Bounded backoff/retry |
| C-29 | Record already `REJECTED`/`EXPIRED`/`CANCELLED` | No-op or terminal state, zero grants |
| C-30 | Audit/notification failure | Handled per policy without hiding residual access |

**Result classifications:** `PASS`, `FAIL`, `SKIPPED_UNSUPPORTED`, and `BLOCKED_ENVIRONMENT`. Workflow API tests may `PASS` while **end-to-end JML still `FAILS`** if target entitlements remain unremoved. Separate conclusion layers.

## 28. Real-World Scenario: Canceling Data Export While SCIM Provisions

Suppose Company B operates a project reporting SaaS. Employee **Ha** holds `identityId=id-723`, signed in via IdP SSO, and holds `project-reader`. Ha submits `R-104` for `report-exporter`, believing a customer export is needed.

### Phase A — Request Submitted and Approved

Ha is both requester and beneficiary. Manager approves per role catalog and Orion project scope. IAM generates operation `O-55` to add the User to SCIM Group `orion-exporters`.

```text
09:00  R-104 SUBMITTED
09:05  R-104 APPROVED (v7)
09:06  O-55 QUEUED
09:07  O-55 RUNNING, SCIM request sent
```

### Phase B — Ha Cancels When Duties Shift

At 09:07, management announces the export is unneeded. Ha clicks "Cancel Request." Backend confirms Ha can cancel her own request, writes `CANCEL_REQUESTED` version 8, and publishes via outbox. UI shows **verifying**, not "access revoked."

Meanwhile, the SCIM provider processed the membership add, yet the response timed out. Worker records `UNKNOWN` instead of assuming failure.

### Phase C — Readback and Compensation

Reconciliation queries the Group by provider ID and finds Ha **is already a member** of `orion-exporters`. IAM verifies no other decision backs that membership, then sends a PATCH removing the member. Target responds, IAM reads back the Group, and probes export via app API.

If the app still allows export due to a separate **direct grant**, handle that grant per its own source and policy—never delete unrelated rights without authorization.

### Phase D — Session Handling and Auditing

Ha can still sign in and read Orion reports because `project-reader` remains valid. However, the `report:export` API must deny per policy once supplemental access is revoked. If an old access token carried the export scope, the app handles it within the accepted revocation/TTL window.

Audit links `R-104`, `O-55`, versions 7/8, canceling actor, SCIM request/timeout, readback, compensation, and API checks. Only once verified does `CANCELLED` publish per system semantics.

### Phase E — Later Mover and Leaver

If Ha later transfers projects, IAM must review **all Orion permissions**, not just `R-104`. When Ha resigns, HRIS Leaver cancels open requests while deprovisioning actual accounts, groups, sessions, and credentials. **Never cite the canceled export request history as proof all Orion or corporate access was revoked.**

This illustrates that **true cancellation orchestrates desired state and resolves every side effect**, rather than merely flipping a ticket status.

## 29. Common Mistakes When Designing Cancellation

**Mistake 1 — "Clicking Cancel guarantees zero access."** Workers may already be executing or have provisioned before cancel landed.

**Mistake 2 — "Approved requests can just be flipped to CANCELLED."** Approval and provisioning are distinct; inspect execution state.

**Mistake 3 — "Fulfilled requests can still cancel to wipe history."** Granted access needs separate revocation/modification and evidence rather than rewriting history.

**Mistake 4 — "Just purge the queue message."** In-flight consumers or retries can still dispatch grants.

**Mistake 5 — "Timeouts mean the server changed nothing."** Target SCIM/APIs may have succeeded; perform readback.

**Mistake 6 — "Compensation = delete the User."** Accounts may serve multiple valid grants or retention duties.

**Mistake 7 — "Removing the Group revokes everything."** Direct grants, nested groups, and sessions/tokens may keep access open.

**Mistake 8 — "Anyone knowing the request ID can cancel."** Enforce object-level authorization by actor, tenant, owner, and state.

**Mistake 9 — "Email cancel links don't need login since they went to the right inbox."** Links get forwarded or leaked; enforce auth and validation.

**Mistake 10 — "Multi-target requests only need one status."** Track partial states per operation/line item and terminal status.

**Mistake 11 — "Leaver only cancels pending requests."** Leaver must deprovision all live access, including fulfilled requests and non-IAM grants.

**Mistake 12 — "Mover cancels all old requests regardless of business need."** Some requests still fit the new role; re-evaluate policy and live basis.

**Mistake 13 — "Active PAM activations cancel like pending requests."** Require deactivation/session termination and target checks.

**Mistake 14 — "Canceling a service account means deleting the workload."** Machine access has dedicated owners/dependencies; evaluate live service contracts.

**Mistake 15 — "Audits only log who clicked Cancel."** Log versions, approvals, workers, target readbacks, and compensation.

**Mistake 16 — "Retrying cancellations/grants is always safe."** Require idempotency, provenance, request versions, and lifecycle generations.

## 30. Access Request Cancellation Implementation Checklist

1. **Definitions:** Does the product distinguish Cancel/Withdraw, Reject, Expire, Revoke, and Compensation?
2. **Identity:** Do requests hold stable requester/beneficiary/target account/entitlement/tenant IDs?
3. **Authorization:** Is who-can-cancel defined per state with object-level, sponsor/owner, and SoD checks?
4. **States:** Are workflow and execution states separated, with `CANCEL_REQUESTED` and `PARTIAL` where needed?
5. **Approvals:** Do approval calls validate latest version/state to block approving canceled requests?
6. **Schedules/queues:** Are scheduled grants, retries, and stale jobs blocked post-cancel?
7. **Races:** Are CAS/transactions, execution leases/fencing, and pre-operation rechecks enforced?
8. **Idempotency:** Do duplicate cancels, outbox redeliveries, or network retries avoid side effects?
9. **Partial:** Are multi-target/child requests tracked per operation and owner?
10. **Compensation:** Does the system know which grant came from which request and whether other bases retain it?
11. **Target readback:** Does it verify actual Users/Groups/roles instead of trusting HTTP status alone?
12. **SCIM:** Does it avoid assuming a SCIM cancel endpoint, using provider-capable User/Group IDs/ops?
13. **IdP/SSO:** Does it separate cancellation from logout, handling tokens/sessions when access already activated?
14. **PAM:** Are eligible/active rights and privileged sessions canceled/revoked on time and within scope?
15. **Joiner:** Do pending pre-start requests prevent early activation while handling birthright separately?
16. **Mover:** Are role-incompatible requests canceled and granted old rights revoked per desired state?
17. **Leaver:** Are generation-matched pending grants canceled and all live rights deprovisioned?
18. **Guest/contract:** Can the resource organization cancel requests and block guests even if home IdP stays active?
19. **Workload:** Does cancellation evaluate service owners, trusts, credentials, and production dependencies?
20. **Security:** Do APIs defend against CSRF, BOLA, cross-tenant abuse, replays, stale links, and log injection?
21. **UI:** Does it distinguish "cancellation accepted," "reconciling," "verified," and "incomplete"?
22. **Audits:** Do trails link request version, actor, policy, approval, worker, target ops, and final access?
23. **Reconciliation:** Do residual rights have owners, deadlines, SLAs, and runtime checks beyond SCIM readback?
24. **Testing:** Are races, post-commit timeouts, duplicates, out-of-order events, partials, Rehires, and privileged sessions tested?
25. **Closure:** Is `CANCELLED` declared only once terminal criteria pass, without hiding `UNKNOWN` or `PARTIAL`?

**Access request cancellation is a conditional workflow-halt decision, not an automatic cross-system delete command.** For unexecuted requests, lock state and block late grants. For in-flight requests, track every operation, read back targets, and compensate/revoke invalid portions. For granted access, run verifiable revocation workflows. Integrating **JML, IdP/SSO, SCIM, RBAC/ABAC, PAM, service accounts, auditing, and reconciliation** ensures **unrequested access is never newly granted, and unintended grants are detected, remediated, and verified per risk level**.
