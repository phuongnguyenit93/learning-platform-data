# Manager Approval in IAM: Manager Approval in the Identity Lifecycle

An employee has just transferred from Support to Finance and requests read access to financial reports. The IAM system routes the request to their direct manager. The manager clicks **Approve**, yet the target application still has not granted the permission due to a SCIM sync error. In another case, the former manager approves a request after the employee's department transfer date; Support permissions are restored even though they are no longer needed. Sometimes the approver is the requester themselves, or overly broad administrative privileges are granted simply because a manager agreed.

These scenarios show that an **Approve** button alone does not make an access control process secure. **Manager approval** must answer **who has authority to decide business need, exactly what permission is being approved, within what scope, at what point in time**, and how that decision is translated into **effective access**.

In **Identity and Access Management (IAM)**, **Manager approval** is a step in an **approval workflow** where an authorized manager confirms or rejects the **business need** for an access request, account provisioning, entitlement change, or policy exception. The approval outcome is **a governance fact**, and does not itself replace security policy checks, resource ownership, Separation of Duties (SoD), provisioning, or application-level authorization.

This lesson belongs to the **Approval workflow** chapter of the **Identity Lifecycle** module. Its content connects manager approval with **Joiner–Mover–Leaver (JML)**, from identity verification and initial access provisioning to reviewing and revoking access upon role changes or organizational departure. The practical sections tie into **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, reconciliation**, and the goal of reducing **residual access**.

> **Overarching Principle:** A manager approves business need **for a clearly bounded request**. The system grants access only when **the right approver, right policy, right subject, right resource/scope, and right lifecycle state** align, and marks completion only after obtaining **evidence of actual state** in the target system.

## 1. What Is Manager Approval?

A manager approval process may apply when:

- A new hire needs work permissions beyond default birthright access.
- An active employee requests an additional application or role.
- A Mover employee requests access for a new role.
- A contractor needs an access extension or sponsor change.
- A user requests temporary access to sensitive data.
- A manager is asked to certify a subordinate's access in an access review.
- An access exception is evaluated alongside the application owner or Security.
- Special privileges require business-need confirmation before PAM/PIM allows activation.

### 1.1. What Does a Manager's Decision Mean?

At the business level, a manager can typically confirm:

1. Whether the requester is performing work that requires this type of access.
2. Whether the request falls within the team's scope of responsibility.
3. Whether the purpose, duration, and priority are reasonable.
4. Whether application licensing or cost is acceptable.
5. Who is accountable for monitoring the access after provisioning.

A manager **does not automatically** have authority to decide that data belonging to any department may be accessed, that an SoD policy may be bypassed, or that a Global Administrator role should be granted permanently.

### 1.2. Distinguishing Approval, Authorization, and Provisioning

| Activity | Question | Typical outcome |
|---|---|---|
| **Manager approval** | Is the business need approved by an authorized manager? | `APPROVED` / `REJECTED` for the specific request. |
| **Resource owner approval** | Does the resource owner consent to access to resources they manage? | Decision per data/resource ownership. |
| **Security/policy validation** | Does the request satisfy least privilege, SoD, risk, tenant, and policy? | Eligible / ineligible to grant access. |
| **Provisioning** | Has the account, role, or group been created/modified/removed at the target? | Job and recorded status at connector/target. |
| **Authorization** | When a real API request arrives, is the subject allowed to perform the action on the resource? | ALLOW/DENY at the enforcement point. |
| **Reconciliation** | Does desired access match observed access? | MATCH/MISMATCH/UNKNOWN. |

**Being approved by a manager does not mean the application immediately permits access.** Conversely, an application currently allowing access does not prove the permission was ever validly approved.

## 2. Role Separation: Requester, Manager, Owner, Sponsor, and Security

An access request may involve multiple actors. Responsibilities must be clearly defined so no single role is misconstrued as "able to approve everything."

| Role | Typical responsibility | Boundary |
|---|---|---|
| **Requester** | Submits the request, explains need and duration. | Must not self-approve own requests when policy forbids. |
| **Beneficiary / subject** | Person or principal receiving the access. | May differ from requester if a manager submits on behalf of an employee. |
| **Line manager** | Confirms business need and subordinate's scope. | Not the owner of all data. |
| **Application owner** | Defines application roles and usage conditions. | Does not automatically represent HR regarding reporting lines. |
| **Data/resource owner** | Approves access to data/resources they are accountable for. | Must not grant roles violating IAM policy. |
| **Sponsor** | Accountable for contractors or external relationships. | Must be verified and time-bound. |
| **Security/compliance approver** | Evaluates risk, SoD, and policy exceptions. | Must not turn every exception into permanent access. |
| **PAM/PIM approver** | Approves privileged activation per role/scope. | Does not replace enforcement at the target. |
| **IAM workflow engine** | Selects approvers, tracks state, enforces rules. | Must not blindly trust unverified inputs. |
| **Target system** | Grants/removes and enforces actual permissions. | May contain direct grants outside the workflow. |

### 2.1. Example Requiring Two Approval Layers

A Finance employee requests read access to HR records containing sensitive data:

- The manager confirms **the job genuinely requires** this data.
- The HR data owner confirms **the permitted data scope**.
- Security policy verifies SoD conflicts, tenant boundaries, and data classification.
- IAM/connector provisions access **only for the approved scope and duration**.
- The HR system still evaluates authorization per resource.

A Finance manager cannot unilaterally override HR controls simply by clicking Approve if policy also requires the data owner.

### 2.2. Multiple Approvals Are Not Arbitrary Button Clicks

The workflow should explicitly declare:

- **Sequential:** manager approves first, then routes to resource owner.
- **Parallel / all-of:** both manager and owner must approve.
- **Any-of:** one of the designated authorized approvers suffices, only when policy permits.
- **Conditional:** adds Security only when risk, scope, or SoD requires.
- **Quorum:** multiple individuals selected from a board, with clear vote count and conflict rules.

Do not collapse distinct decisions into a single Boolean `approved=true` field without knowing **who, at which step, and for what purpose**.

## 3. Determining Which Manager Has Authority

### 3.1. Manager Relationships Must Have an Authoritative Source

Reporting relationships are typically defined in the **HRIS** or authoritative workforce source. Some directories/IdPs carry manager attributes synced from the HRIS; those may be **replicas**, not the original authority.

Example:

```json
{
  "subjectId": "person-1045",
  "managerId": "person-0090",
  "relationshipType": "LINE_MANAGER",
  "source": "hris",
  "sourceVersion": 71,
  "effectiveFrom": "2026-12-01T09:00:00+07:00",
  "observedAt": "2026-12-01T09:00:05+07:00"
}
```

This is an illustrative structure. Fields such as `sourceVersion` or `relationshipType` depend on architecture; the core rule is not to rely solely on a display name or email.

### 3.2. Binding via Stable Identifiers

Manager selection should rely on a governed **stable identity ID** rather than:

- Person name (can collide).
- Email (can change or be reused).
- A `managerName` string typed by the requester.
- A group the requester has permission to modify.
- Directory accounts not linked to an organizational identity.

Example:

```text
Beneficiary: person-1045
  -> HRIS manager reference: person-0090
  -> IAM account mapping: account-manager-0090
  -> Verified IdP subject: (issuer, sub)
  -> Workflow assignment: manager-approval-task-271
```

A valid SAML assertion/OIDC ID Token authenticates **who clicked Approve**, but the system must still match that identity against **who holds authority in the workflow**.

### 3.3. Checking Manager Eligibility Conditions

A selected manager must satisfy policy rules, which may include:

1. The manager identity is ACTIVE and the account is not locked for a reason that revokes authority.
2. The reporting relationship matches the request's effective timestamp.
3. The manager belongs to an organization/tenant authorized to decide.
4. Is not the requester/beneficiary if self-approval is forbidden.
5. Has no SoD conflict for the resource/action under review.
6. Uses an authentication/step-up method appropriate for the sensitivity level.
7. Authority has not been invalidated by a Mover/Leaver event or expired delegation.

Being a direct manager **does not automatically mean the manager understands or is permitted to approve every role**.

## 4. Non-Trivial Manager Relationship Scenarios

### 4.1. New Hire Without a Manager Yet

A Joiner might not yet have a manager assigned in the HR source, or the sync has not reached IAM.

**Do not auto-approve** because no manager was found. The workflow should:

- Hold in an explicit pending state.
- Route to the HR/IGA team to verify the source.
- Use an alternate approval route **defined by policy**, if one exists.
- Never use a manager from self-reported profile data to grant sensitive access.

### 4.2. Manager Absent, On Leave, or Departed

If the manager is absent:

- A pre-designated **delegate** may be used.
- Escalation to an upper-level manager or another owner may occur per procedure.
- Restrict the delegate's scope and duration.
- Record who approved under delegation, on whose behalf, and why.
- Verify the delegate still holds sufficient authority at approval time.

**Exceeding SLA must not default from PENDING to APPROVED** for sensitive access requests.

### 4.3. Multiple Managers or Matrix Management

A contractor or employee working across multiple projects may have:

- A line manager from HRIS.
- A project manager.
- A partner-side sponsor.
- A resource owner.
- A functional manager.

Policy must match the **relationship type** to the **access type**. For example, project access may require the project owner; baseline account setup may require the line manager/sponsor.

### 4.4. Circular Relationships and Duplicate Records

If the graph has `A.manager=B` and `B.manager=A`, upward escalation algorithms can loop infinitely or put an inappropriate person in the chain. Ensure:

- Cycle detection and depth limits.
- Handling of non-existent or non-ACTIVE manager IDs.
- Prevention of conflicting multiple manager records.
- Keeping an `UNKNOWN` outcome requiring verification instead of guessing arbitrarily.
- Ensuring escalation chains never loop so the **requester becomes their own approver**.

## 5. When Is Manager Approval Needed?

Not every permission should wait for a manager. A sound policy classifies requests by **sensitivity, automation eligibility, and accountability**.

| Request | Example | Viable handling approach |
|---|---|---|
| **Birthright access** | Email/baseline tools per verified job role. | Can be auto-granted if policy is pre-approved; does not necessarily require per-request manager approval. |
| **Requestable standard access** | Team report-reading role. | Manager confirms business need, checks scope. |
| **Cross-department access** | Finance requests reading HR data. | Manager + data owner; possibly Security. |
| **Privileged access** | Production deployment or IAM administration. | Eligible role + PAM/JIT + step-up + approval/SoD. |
| **Temporary project access** | Read data for 14 days. | Project-scoped approval, TTL, auto-revoke. |
| **Contractor extension** | Extend until contract end date. | Sponsor/manager and check against contract expiry. |
| **Emergency access** | Break-glass during an outage. | Dedicated monitored process; do not wait for routine manager if unfeasible. |
| **Access review** | Manager confirms access currently held by subordinates. | Periodic attestation and remediation. |

### 5.1. Do Not Use Manager Approval as a "Shield" for Overly Broad Roles

If the catalog only offers a `global-admin` role, requiring a manager to click Approve does not fix **overprivilege**. Designs must split roles, bound tenant/project/actions, and enforce SoD. Managers should only approve **least privilege** needed for the task.

### 5.2. Distinguishing Initial Grant from Reconfirmation

- **Initial approval:** decision to grant a new entitlement.
- **Change approval:** decision to alter scope, action, duration, or role.
- **Extension approval:** extending access duration with re-evaluation.
- **Certification/attestation:** confirming whether existing access remains justified.
- **Exception approval:** permitting policy deviation under defined conditions and duration.

A `KEEP` attestation does not override Security when SoD detects a new conflict. An approval for an old scope does not automatically cover an expanded role/scope.

## 6. Required Data in an Access Request

A clear request should contain:

1. **Request ID:** unique to prevent duplicate processing.
2. **Requester ID:** who submitted it.
3. **Beneficiary ID:** who receives access, which may differ from requester.
4. **Requested entitlement:** role/group/permission/action.
5. **Target:** application, resource, tenant, project, environment.
6. **Purpose/business justification:** why it is needed.
7. **Requested duration:** start/end dates or TTL.
8. **Risk/classification:** sensitivity tier per catalog.
9. **Policy/rule version:** rules used to select the approval path.
10. **Approver assignment:** manager/owner, relationship, and authority.
11. **Requested-at and effective-at:** request submission and effective timestamps.
12. **Related ticket/case:** if required by business processes.
13. **Current entitlements:** used to check duplicates, SoD, and privilege creep.
14. **Source/version:** where manager data and lifecycle state were read from.

### 6.1. YAML Access Request Example

```yaml
requestId: iam-access-20261201-0142
requesterId: person-1045
beneficiaryId: person-1045
requestType: GRANT
target:
  application: finance-reporting
  tenantId: tenant-a
  resourceScope: finance-project-42
entitlement:
  role: report-reader
reason: "Responsible for monthly data consolidation"
requestedPeriod:
  startsAt: "2026-12-01T09:00:00+07:00"
  endsAt: "2026-12-31T17:00:00+07:00"
policy:
  id: report-access-approval
  version: v7
managerResolution:
  source: hris
  managerId: person-0090
  sourceVersion: 71
workflowStatus: PENDING_MANAGER_APPROVAL
```

This is an **illustrative schema**, not the configuration of a specific engine. IDs and dates are simulated. The requester must not determine `managerId` or `policy.version` values used for authorization; the workflow must fetch them from trusted sources.

### 6.2. Validation Before Routing to the Manager

IAM should verify:

- The beneficiary is verified and account mapping is unambiguous.
- The tenant and target exist, and the subject fits the organization.
- The role is requestable per catalog/policy.
- Maximum requested duration is not exceeded.
- Resource/role has an owner and classification.
- The request does not duplicate an active grant or similar pending request.
- Lifecycle state and effective timestamp allow opening a workflow.
- The manager relationship has a valid source and version.

Malformed requests or missing facts should enter **`INVALID`/`NEEDS_INFORMATION`**, not be sent for Approval hoping issues will sort themselves out later.

## 7. State Machine of an Approval Workflow

A workflow must maintain explicit **states** so "manager clicked" is never conflated with "access granted."

### 7.1. Proposed States

| State | Meaning |
|---|---|
| `DRAFT` | Request is being prepared, not yet submitted. |
| `SUBMITTED` | Submitted and fields requiring version locking are frozen. |
| `VALIDATING` | Checking identity, policy, scope, and facts. |
| `PENDING_MANAGER_APPROVAL` | Awaiting decision from a valid manager. |
| `PENDING_OWNER_APPROVAL` | Manager approved; awaiting owner/resource approver if required. |
| `PENDING_SECURITY_REVIEW` | Requires risk/SoD/exception review. |
| `APPROVED_FOR_PROVISIONING` | All necessary conditions met; eligible to provision access. |
| `REJECTED` | Disapproved decision recorded. |
| `CANCELLED` | Cancelled by requester or workflow per policy. |
| `EXPIRED` | Wait deadline exceeded; must refresh/close per rules. |
| `PROVISIONING` | Connector/target is applying the change. |
| `VERIFYING` | Reading back target state. |
| `FULFILLED` | Actual permissions match scope with evidence. |
| `FAILED` | Failure requiring remediation or rollback. |
| `UNKNOWN` | Insufficient evidence to confirm state. |
| `REVOKED` | Permissions revoked and verified per scope. |

This is a **suggested model**, not a universal state standard. Real systems may name or group states differently, but must avoid an ambiguous `SUCCESS` state.

### 7.2. Illustrative State Transitions

```mermaid
flowchart TD
    A["SUBMITTED"] --> B["VALIDATING"]
    B -->|Missing info| C["NEEDS_INFORMATION / CANCELLED"]
    B -->|Valid| D["PENDING_MANAGER"]
    D -->|Reject| E["REJECTED"]
    D -->|Timeout| F["EXPIRED / ESCALATION"]
    D -->|Approve| G{"Owner / Security needed?"}
    G -->|Yes| H["PENDING_OTHER_APPROVALS"]
    H -->|Reject| E
    H -->|Required approvals complete| I["APPROVED_FOR_PROVISIONING"]
    G -->|No| I
    I --> J["PROVISIONING"]
    J -->|Target failure| K["FAILED / RETRY"]
    J -->|Applied| L["VERIFYING"]
    L -->|Confirmed| M["FULFILLED"]
    L -->|Mismatch / Unknown| K
    M -->|Expiry / JML| N["REVOKE + READBACK"]
```

**There is no default edge** `PENDING_MANAGER -> FULFILLED`. The workflow must keep **decision** separate from **provisioning/effective access**.

### 7.3. Invariants to Enforce

- A **`REJECTED` or `CANCELLED`** request must never provision due to a stale callback.
- An **`EXPIRED`** request must never automatically become `APPROVED`.
- An approval applies strictly to the **request revision** and scope viewed.
- Never transition to `APPROVED_FOR_PROVISIONING` if a required owner approval step is missing.
- `FULFILLED` state occurs only after target confirmation and full scoped readback.
- A newly effective Mover/Leaver event can **invalidate or force re-evaluation** of pending requests.
- When uncertain whether the target applied the change, report `UNKNOWN` or open a finding rather than blindly replaying non-idempotent operations.

## 8. Execution Flow from Request to Effective Access

### 8.1. Sequence Diagram

```mermaid
sequenceDiagram
    participant E as Employee / Requester
    participant IAM as IAM / IGA Workflow
    participant HR as HRIS / Identity source
    participant M as Manager
    participant O as Resource Owner / Security
    participant T as Target / SCIM API
    participant AUD as Audit / Reconciliation

    E->>IAM: Submit access request(role, scope, reason, TTL)
    IAM->>HR: Resolve subject, manager, lifecycle state
    HR-->>IAM: Stable IDs, relationship, source version
    IAM->>IAM: Validate policy, SoD, request revision
    IAM->>M: Request decision for exact scope
    M->>IAM: Approve / Reject (authenticated)
    IAM->>IAM: Revalidate manager authority + request version
    opt Additional approval required
        IAM->>O: Owner/Security approval request
        O-->>IAM: Decision
    end
    alt All approvals valid and policy permits
        IAM->>T: Provision scoped account/entitlement
        T-->>IAM: Operation result
        IAM->>T: Readback effective state
        T-->>IAM: Observed permission
        IAM->>AUD: Final result with evidence
    else Denied / expired / invalid
        IAM->>AUD: Reason and decision, no new grant
    end
```

Every step may be asynchronous, yet must preserve **request ID, policy version, effective timestamps, and consistency**. When permissions change between request and approval, the workflow must decide whether to revalidate, invalidate, or re-route per policy.

### 8.2. What Happens After the Manager Clicks Approve?

Once an Approve decision is received:

1. Verify the approver's **authentication** and permission on this task.
2. Check that the task is still in an approvable state.
3. Verify **request revision** and confirm role/scope/TTL were not unexpectedly altered.
4. Check the latest manager relationship per freshness rules.
5. Check lifecycle status of both beneficiary and approver.
6. Check SoD/approval matrix and any remaining required steps.
7. Only when all conditions pass, proceed to provisioning.
8. Read back actual permissions at the target after provisioning.
9. Record audit logs for each stage and the final outcome.

This distinguishes manager approval **as a business decision** from the system's **action of granting access**.

## 9. Authorization of the Approve Action

The **Approve** operation itself is a sensitive action requiring authorization.

### 9.1. A Conceptual Policy

```text
PERMIT accessRequest.approve if:
    actingPrincipal is authenticated by a trusted source
    AND task.status == PENDING_MANAGER_APPROVAL
    AND actingPrincipal.id == task.authorizedManagerId
    AND authorizedManagerId still holds authority per policy
    AND task.requestRevision == currentRequestRevision
    AND task.tenantId == actingPrincipal.authorizedTenant
    AND beneficiary.lifecycleState permits the request
    AND selfApprovalNotAllowed
    AND approvalNotExpired
    AND requiredAssuranceSatisfied
```

This is pseudocode. The **PDP/PEP** must obtain attributes like `authorizedManagerId` from the workflow/HRIS, never trusting emails or IDs submitted by the user in the request body.

### 9.2. Illustrative HTTP Endpoint

```http
POST /api/access-requests/iam-access-20261201-0142/decisions HTTP/1.1
Content-Type: application/json

{
  "decision": "APPROVE",
  "expectedRevision": 3,
  "comment": "Matches reporting job requirements"
}
```

**There is no client-supplied `approverId` field**. The backend derives the acting principal from the verified session/token and checks against task authorization. A forged `X-Manager: true` header must not grant approval privileges.

### 9.3. Preventing Replay and Double Approval

- Each task has an ID and revision.
- Decisions are persisted via transaction or compare-and-set on the current state.
- An already decided request cannot be approved again simply because a user double-clicked.
- Duplicate webhooks/callbacks must be handled **idempotently**.
- Callbacks from external systems require source authentication, integrity verification, and object binding.
- Stale decision events must not overwrite newer request revisions.

An approval API returning HTTP 200 while updating an expired task can create a vulnerability if state transitions are not enforced.

## 10. Separation of Duties and Preventing Self-Approval

### 10.1. Self-Approval Scenarios to Address

- Requester equals beneficiary and is also listed as manager in corrupted data.
- Manager submits a request **on behalf of a subordinate** and simultaneously tries to self-approve.
- Requester has permission to edit the manager field or approver assignment.
- Admin grants access to themselves and confirms via a secondary account.
- Delegate is the requester/beneficiary.
- Manager is the data owner, but the request requires an independent approver.
- User holds multiple identities/accounts and attempts cross-account approval.

SoD policies must compare the **underlying human identity ID and relationships**, not just account usernames. One person holding both `user01` and `adm-user01` is still the same person.

### 10.2. Common Rules

```text
DENY approve if:
  approverHumanId == beneficiaryHumanId

DENY approve when policy requires independence and:
  approverHumanId == requesterHumanId

DENY grant GlobalAdmin if:
  privileged owner/Security approval is missing

DENY approve if:
  approver is no longer ACTIVE / lacks authority
```

These are **examples**, not a blanket ban on every manager submitting on behalf of a subordinate and approving. Organizations must define independence rules by request type and risk, and test them explicitly.

### 10.3. Approval Delegation Must Not Break SoD

If a manager delegates to someone else:

- The delegate must have a verified identity.
- Delegation scope may be restricted by access type, team, and duration.
- Must not exceed the delegator's original authority.
- Must not violate SoD simply by routing through a delegate.
- When the manager/delegate becomes Leaver or delegation expires, approval authority ends.
- Audit logs record both **acting approver** and **delegating authority**.

A delegate may approve on a manager's behalf **under policy**, but does not automatically become a resource owner or Security approver.

## 11. Manager Approval in the Joiner Lifecycle

### 11.1. Before the Start Date

A new hire may already have an HRIS record and account for enrollment. In that case:

- HRIS/identity source verifies the person and manager.
- IAM computes **birthright access** by role/effective date.
- Permissions beyond birthright may require manager approval.
- If pre-provisioned before start date, clear **provisioned-but-not-active** policies are needed.
- SSO sign-in or account existence does not automatically mean all permissions are active.

### 11.2. Joiner Scenario

Suppose a new hire starts on Dec 01, 2026:

```text
Nov 25: HRIS creates record, manager verified.
Nov 26: Manager approves role report-reader.
Dec 01 09:00: Employee becomes ACTIVE per policy.
After effective time: Connector grants/activates scoped role.
After provisioning: Target readback confirms access.
```

An approval before the start date **may be valid for preparation**, but privileges must not activate early if policy forbids it.

### 11.3. Key Joiner Tests

| Test | Condition | Expected |
|---|---|---|
| `JNR-01` | Joiner's manager lacks clear authority. | No auto-approve. |
| `JNR-02` | Manager approves exact role, scope, TTL. | Decision saved against right revision. |
| `JNR-03` | Approval finishes before start date. | No premature business access against policy. |
| `JNR-04` | Subject lacks sufficient proofing. | Sensitive role not granted solely from approval. |
| `JNR-05` | SCIM creates User successfully, but role is missing. | Must not report `FULFILLED`. |
| `JNR-06` | Two accounts share the same email. | Map by stable ID; no mis-provisioning. |
| `JNR-07` | Manager responds after request is cancelled. | Stale decision creates no grant. |

## 12. Manager Approval in the Mover Lifecycle

**Mover** is a sensitive scenario because the old manager, new manager, and old access can overlap during transition.

### 12.1. Which Manager Approves When an Employee Transfers Teams?

Suppose Lan moves from Support → Finance at 09:00 on Dec 01:

- Before 09:00, the HRIS line manager may be the Support manager.
- From 09:00 onward, the new manager is the Finance manager.
- Requests for **Finance access** must route per policy and the active authoritative source.
- An approval submitted by the old manager after losing authority **is not automatically valid**.
- Pending requests for old Support access may require cancellation/re-evaluation.

The organization must define a clear policy: is authority locked at submission time or must it be **re-verified at decision time**? For sensitive access and Movers, revalidation is usually required. Do not unconditionally use an approver snapshotted from last week.

### 12.2. Mover Event Example

```json
{
  "eventId": "mover-2026-077",
  "subjectId": "person-lan",
  "oldDepartment": "SUPPORT",
  "newDepartment": "FINANCE",
  "oldManagerId": "person-support-manager",
  "newManagerId": "person-finance-manager",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "sourceVersion": 88
}
```

When the event takes effect:

1. IAM recalculates target roles/entitlements.
2. Revokes or adjusts approval requests for old access.
3. Re-routes new access requests to the appropriate manager/owner.
4. Handles active old permissions and session/claim caches.
5. Grants new access **only after approvals and policy conditions**.
6. Reconciliation at the target proves no residual Support access remains.

### 12.3. Reapproval When Scope Expands

A request is approved to view **internal** Finance reports. Afterward, the requester changes it to export **RESTRICTED** reports. This change can increase risk.

The system must:

- Increment the request revision.
- Invalidate the old approval or require reapproval per policy.
- Select the right new approver/owner/security route.
- Check SoD and new thresholds.
- Never use an old-scope approval as a license for broader scope.

### 12.4. Mover Matrix

| Case | Expected |
|---|---|
| Old manager no longer holds authority at approval time. | Decision rejected/rerouted per policy. |
| New manager approves valid Finance access. | Only scoped Finance access is provisioned. |
| Old Support role remains in app via direct grant. | Mismatch detected and removed per lifecycle. |
| Old Support approval arrives late post-Mover. | Does not restore old grant. |
| Support group remains via nested membership. | Check effective access, not just direct groups. |
| New and old access create an SoD conflict. | Workflow/policy blocks prohibited combination. |
| New manager not yet synced. | `Pending`/`UNKNOWN` with owner handling; do not guess manager. |

## 13. Manager Approval in the Leaver Lifecycle

When the beneficiary becomes a Leaver:

- Pending requests to **grant new access** must be cancelled or invalidated per policy.
- Old approvals must not be used to re-provision access.
- Accounts and entitlements must be revoked at the IdP, applications, and targets.
- Sessions/tokens/credentials are handled by their respective mechanisms.
- Pending access reviews/manager approvals must not reopen the account.
- Workloads and business assets owned by that person are handed over via a separate workflow.

### 13.1. Approval Cannot Override a Leaver Event

Example:

```text
09:00  HRIS confirms Leaver(person-1045), version 105.
09:02  IAM requests deprovisioning across applications.
09:04  Manager clicks Approve on a request created yesterday.
09:05  Connector retries a pre-Leaver role-grant message.
```

If the workflow does not recheck lifecycle state, the role might be re-granted even though the account had to be blocked.

**Safety Condition:** provisioning must verify **current desired state, event version, and beneficiary eligibility** before granting access; stale requests must never override Leaver.

### 13.2. When the Manager Is the Leaver

If the manager themselves departs:

- Pending tasks must be rerouted under control.
- Old manager's sessions and approval permissions are revoked.
- Decisions after the effective timestamp are rejected.
- Delegations designated by the departed manager must be re-evaluated for validity per policy.
- Approved-but-unprovisioned requests may require revalidation if authority changes affect permissions.

### 13.3. Rehire

A returning person may match an old record's email/account; historical approvals must not automatically restore all permissions. Require:

1. Verifying identity linkage/re-enrollment per policy.
2. Updating current manager relationship, org, and role.
3. Recalculating desired entitlements.
4. Reusing an old approval only if policy explicitly allows and proves continued fitness (sensitive access normally requires re-review).
5. Reading back target permissions and detecting historical grants.

## 14. Approval Delegation, Substitution, and Escalation

### 14.1. Scoped Delegation

A delegation record may contain:

```yaml
delegationId: delegate-20261201-005
delegatorId: person-0090
delegateId: person-0112
approvalTypes:
  - STANDARD_APP_ACCESS
tenantId: tenant-a
validFrom: "2026-12-01T08:00:00+07:00"
validUntil: "2026-12-05T17:00:00+07:00"
maxRiskLevel: STANDARD
reason: "Manager on leave"
status: ACTIVE
```

Illustrative structure. Delegation must be created/recorded via an authoritative source, not a string chosen by the requestor.

### 14.2. Rules for Delegates

- Delegates must not approve outside the delegator's scope.
- Never use expired or revoked delegations.
- Reject a delegate who is the beneficiary if SoD forbids.
- Manager changes or Leaver events may invalidate delegations.
- Preserve history of who actually approved and under which delegation.
- Prevent infinite delegation chains and circular delegations.
- For high-risk roles, policy may forbid delegation or require dedicated approvers.

### 14.3. SLA and Escalation

The workflow may send reminders as deadlines approach and escalate upon SLA breach:

```text
PENDING_MANAGER (24 hours)
  -> Reminder to manager

PENDING_MANAGER (48 hours)
  -> Escalation to skip-level manager or workflow owner
     per policy and SoD

PENDING_MANAGER (72 hours)
  -> Expire / manual review / alternate approver
     never auto-APPROVE unless explicitly permitted by policy
```

These timeframes are **examples**, not standard SLAs. Avoid escalations that inadvertently transfer decision authority to someone lacking authority over the resource.

### 14.4. Reject, Withdraw, and Resubmit

A request may be:

- **Reject:** manager does not confirm need.
- **Withdraw:** requester pulls back before provisioning.
- **Cancel:** workflow cancels due to lifecycle/policy.
- **Expire:** decision deadline passed.
- **Return for information:** clarification or scope revision needed.

Upon resubmission, the request requires a **new revision or ID and a new decision** per policy; never reuse prior approvals if content changed.

## 15. Short-Lived Approvals and JIT Privileged Access

### 15.1. Managers Do Not Unilaterally Grant Global Admin

For production privileges, a manager may confirm business need, while additional controls typically include:

- Eligible role/assignment in IAM or PAM/PIM.
- Approval from privileged owner/Security per policy.
- Session assurance/MFA and step-up.
- Scope by tenant, subscription, namespace, or target.
- Short TTL matched to the task.
- SoD preventing self-approval.
- Readback and access blocking upon expiration.

**JIT/PAM** is the mechanism activating privileges just in time; **manager approval** is a governance condition that may sit within that process.

### 15.2. Example Privileged Approval Policy

```text
PERMIT activate production-deploy-role if:
  subject.lifecycleState == ACTIVE
  AND subject is assigned eligible role
  AND managerBusinessNeedApproval is still valid
  AND privilegedOwnerApproval is still valid
  AND changeTicket matches scope and duration
  AND session satisfies step-up
  AND no SoD violation
  AND requestedTTL <= approvedMaxTTL
```

These conditions are illustrative. Not every PAM deployment requires manager approval on every activation, but if policy mandates it, it must be checked.

### 15.3. Approval Validity Differs from Access TTL

For example:

- Manager approves request at 09:00.
- The approval is valid to **execute provisioning within 2 days**.
- Once provisioned, the entitlement is granted for **14 days**.
- A JIT session may be active for only **30 minutes**.

These three timeframes are **distinct**. An unexpired approval does not mean a JIT session runs indefinitely; conversely, an active entitlement does not allow bypassing resource access policies.

## 16. Manager Approval Combined with RBAC/ABAC/PBAC

### 16.1. RBAC: Manager Approves Scoped Roles

A role may look like:

```text
role: project-editor
permissions:
  - project.read
  - project.update

assignment:
  subjectId: person-1045
  tenantId: tenant-a
  projectId: project-42
  validUntil: 2026-12-31
```

The manager approves `project-editor` **only within `project-42`**. If provisioning assigns this role tenant-wide, that is a **scope escalation** bug even though the role name matches.

### 16.2. ABAC: Approval Is a Governance Attribute, Not a Policy Bypass

Example:

```text
ALLOW report.read when:
  subject.ACTIVE
  AND subject.tenantId == resource.tenantId
  AND subject.department == resource.ownerDepartment
  AND subject.roles contains report-reader
  AND approvedEntitlement is still valid
  AND resource.classification matches clearance
```

A manager Approve does not make `subject.department` match another department's resource, change resource classification, or bypass SoD.

### 16.3. PBAC: Policies Selecting Approval Routes

**Policy-Based Access Control (PBAC)** can formalize rules:

- Baseline access auto-granted by standard role.
- Standard access requires manager approval.
- Cross-department access requires manager **and** resource owner.
- Privileged access requires PAM/PIM owner + step-up and TTL.
- Leaver access is denied even if an approval still exists.

The workflow must store the **policy version** that selected the route and re-evaluate when security-relevant attributes change substantially.

### 16.4. Approved Access Differs from Effective Access

Effective access can arise through:

- Groups assigned from directory/IdP.
- Direct app roles.
- Per-resource/project permissions.
- Nested groups.
- Delegated privileges.
- Active JIT/PAM roles.
- Separate tokens, local accounts, or service credentials.

Manager approval typically grants one entitlement via one channel. **Reconciliation must inspect those other paths too** if the goal is preventing residual access.

## 17. IdP/SSO: Authenticating Approvers and Beneficiaries

### 17.1. SSO Authenticates the Actor

An approver may access the workflow portal via **SAML/OIDC SSO**. The system must:

- Verify assertion/token issuer and audience per protocol.
- Bind the subject to a stable identity ID and tenant.
- Check that the account/session is still active.
- Require MFA/step-up for high-risk decisions.
- Check authorization on the specific **approval task**.
- Never accept a manager ID or admin role solely from headers/client input.

**Signing in via SSO successfully does not mean permission to Approve any request.**

### 17.2. Risk-Based Authentication Context

A sensitive access request may demand:

- Recent authentication or step-up.
- Managed device per policy.
- Approval through a session meeting defined assurance levels.
- An active, unrevoked session.

Claims such as SAML `AuthnContext` or OIDC `acr`/`amr`/`auth_time` may be used only if the IdP and workflow agree on semantics and source. Never treat any arbitrary claim string as proof of "strong enough MFA."

### 17.3. Do Not Rely Solely on Email

In multi-IdP organizations or multi-tenant SaaS:

- Approver identity is normally linked by **issuer + stable subject identifier + tenant**.
- Emails can change or collide across two issuers.
- Manager relationships must map to verified identities.
- Partner-side approvers require clear sponsor/federation trust policies.

The goal is preventing **manager impersonation** and **cross-tenant approval**.

## 18. SCIM, Directories, and Executing Approvals

### 18.1. How Does Approval Trigger Provisioning?

A common flow:

1. Policy confirms all required approvals are valid.
2. IAM creates the **desired entitlement** and a provisioning job with a correlation ID.
3. Connector/SCIM updates User/Group or role at the target.
4. Target system returns the operation response.
5. IAM **reads back actual account/role/group state**.
6. Where needed, verifies effective authorization at the API/resource.
7. Only after satisfactory evidence marks `FULFILLED`.
8. On error, opens a finding, retries under control, or rolls back per policy.

### 18.2. SCIM Is Not an Approval Engine

**SCIM (System for Cross-domain Identity Management)** helps synchronize Users/Groups in products that implement it. SCIM does not decide which manager holds approval authority, nor does it guarantee all roles and sessions are removed post-Mover/Leaver.

Example of a successful SCIM response:

```text
HTTP success from target
  != Manager approval still holds authority
  != Correct role scope
  != Access effective on every API
  != Old sessions/tokens blocked
```

### 18.3. Asynchronous States

A request may be in:

- `APPROVED_FOR_PROVISIONING`: eligible to grant, not yet applied.
- `PROVISIONING`: dispatching or awaiting target.
- `VERIFYING`: target reported success, reading back.
- `FULFILLED`: accurate desired state verified.
- `FAILED`: error with remediation steps.
- `UNKNOWN`: timeout/lacking read permission; uncertain whether target applied the change.

**`UNKNOWN` must never turn into `FULFILLED`** simply because connector retries exhausted.

### 18.4. Preventing Double Provisioning and Duplicate Grants

A user clicking Request twice or a connector receiving the same message twice must not create:

- Two duplicate accounts.
- Two erroneous role assignments.
- An expired role re-granted as a new grant.
- Wrong-scoped grants from an old request revision.

Require idempotency keys tied to request/operation, target state checks, and reconciliation when responses are lost.

## 19. Manager Approval for Contractors and Service Accounts

### 19.1. Contractors and Sponsors

Contractors may not sit in standard HRIS line-manager hierarchies. IAM must:

- Identify the sponsor or contractually accountable owner.
- Verify contract/engagement duration.
- Restrict accounts and permissions to the assignment.
- Define who approves extensions and when data owners are required.
- Revoke upon contract expiry, sponsor departure, or task completion.
- Never extend access automatically merely because a sponsor approved previously.

A sponsor authorized solely for Project A does not automatically approve permissions for Project B.

### 19.2. Service Accounts Lack Human Line Managers

A **machine identity** may require privileges to read secrets or deploy production, without having an HR manager.

Appropriate processes may use:

- Workload/service owner.
- Owner team or platform security.
- Resource owner of the API, vault, or cloud project.
- Change management approval or policy-as-code.
- Workload and credential lifecycle.

Never invent fake employees to give manager approvals to bots. **Principal type** (`HUMAN`/`WORKLOAD`) must select different approval routes per policy.

### 19.3. Workloads Created by a Departed (Leaver) Person

When an owner engineer leaves the company:

1. Revoke the engineer's **personal** permissions and approval rights.
2. Confirm the workload remains valid and identify the new owner team.
3. Hand over administrative ownership of the service principal to the new owner.
4. Review secrets/tokens the engineer could previously read.
5. Keep valid workloads running under managed identities.
6. Deprovision service accounts only when the workload reaches end of life with proper authority.

A former employee's manager approval should not remain the sole basis for long-term workload permissions after ownership changed.

## 20. Approval Validity: Versioning, Timing, and Permission Changes

### 20.1. Binding Decisions to What Was Viewed

A decision record should bind to:

```json
{
  "requestId": "iam-access-20261201-0142",
  "requestRevision": 3,
  "approverId": "person-0090",
  "approverRole": "LINE_MANAGER",
  "decision": "APPROVE",
  "entitlement": "report-reader",
  "target": "finance-reporting",
  "tenantId": "tenant-a",
  "resourceScope": "finance-project-42",
  "validUntil": "2026-12-31T17:00:00+07:00",
  "managerRelationVersion": 71,
  "policyVersion": "v7",
  "decidedAt": "2026-12-01T09:15:00+07:00"
}
```

Illustrative data. Depending on design, a **hash of the canonical request** may be added to detect content edits between the manager opening the form and saving the decision.

### 20.2. TOCTOU in Approval Workflows

**Time-of-check to time-of-use (TOCTOU)**: policy verified manager authority when dispatching the task, yet the reporting relationship changed before the manager clicked Approve or before the target granted the role.

Example:

```text
08:00  Manager A assigned to approve Finance access.
09:00  Employee undergoes Mover, switches to Manager B.
09:10  A clicks Approve via old link.
09:11  Connector grants Finance role.
```

If policy requires the current manager, step 09:10 or 09:11 must recheck authority. The old decision should be rejected or rerouted; never use a stale assignment to grant new access.

### 20.3. Snapshot vs. Latest-State

Two valid strategies depending on policy:

- **Snapshot at submission:** preserves approver authority/scope as of submission time. Appropriate only when policy accepts it and JML change risks are addressed.
- **Revalidate at decision/provisioning:** checks authority/subject/role at approval time and right before granting. Typically necessary for sensitive access.

The system should **explicitly document its strategy**, rather than letting behavior depend on poorly understood caches.

### 20.4. Rule Against Escalating Scope Using Old Approvals

If a request changes any risk-affecting factor below, **re-approval** must be considered:

- Role changes from reader to editor/admin.
- Tenant or resource scope expands.
- Duration lengthens.
- Moves from test to production.
- Resource classification increases.
- Different beneficiary.
- Material change in policy owner/approval chain.

Never retain `approved=true` while silently altering the request payload.

## 21. Securing Notifications, Approval Links, and External Integrations

### 21.1. Emails/Notifications Are Merely Alerts

A manager may receive an email or chat message containing a link to the task. **The link must not constitute full authorization proof**.

Recommended practices:

- Require login via IdP/SSO before making a decision.
- Verify role/manager relationship server-side.
- Use request IDs that do not disclose sensitive data.
- Protect single-use action tokens if used; bound TTL and prevent replay.
- Never put passwords or decision tokens in URLs, browser history, or logs.
- Minimize beneficiary data displayed to business need.
- Support revoking notification links when tasks are cancelled or manager changes.

### 21.2. Preventing Phishing and Notification Spoofing

An email resembling a workflow alert does not prove the request is authentic. Approvers should access a trusted portal and inspect role, target, scope, duration, and context rather than deciding from a sparse notification.

When supporting direct email/chat approvals, enforce **action authentication, anti-spoofing/anti-replay, and exact approver mapping**. Never treat an arbitrary webhook URL or replying "OK" as a valid decision.

### 21.3. CSRF and Session Security

Approve/reject endpoints require architecture-appropriate protections:

- Backend authentication and authorization.
- CSRF protection if relying on cookies/browsers.
- Session timeouts and risk-based MFA freshness.
- Idempotency, anti-replay, and request revision checks.
- Avoid state-changing GET requests; use intentional actions.
- Audit unauthorized attempts without logging secrets.

## 22. Auditing and Evidence for Manager Approval

### 22.1. Events to Record

- Request created, revision edited, or cancelled.
- Selected manager, relationship source, and version.
- Task dispatched, reminded, delegated, or escalated.
- Acting approver sign-in and decision execution.
- Approve/Reject decision, timestamp, and rationale.
- SoD check, policy version, authentication assurance if relevant.
- Additional approvals from resource owner/Security.
- Provisioning jobs, connector responses, and readbacks.
- Grant expiry/revocation and handling of residual access.
- `UNKNOWN` exceptions, manual reviews, and remediation.

### 22.2. Sample Audit Record

```json
{
  "eventType": "MANAGER_APPROVAL_DECISION",
  "eventId": "evt-approval-0851",
  "requestId": "iam-access-20261201-0142",
  "requestRevision": 3,
  "beneficiaryId": "person-1045",
  "actingApproverId": "person-0090",
  "authorityType": "LINE_MANAGER",
  "managerSourceVersion": 71,
  "decision": "APPROVE",
  "policyId": "report-access-approval",
  "policyVersion": "v7",
  "target": "finance-reporting",
  "entitlement": "report-reader",
  "resourceScope": "finance-project-42",
  "decidedAt": "2026-12-01T09:15:00+07:00",
  "nextState": "APPROVED_FOR_PROVISIONING",
  "correlationId": "iam-workflow-corr-2209"
}
```

A single record proves **the decision was recorded**, not that **the role was granted at the target**. Correlation to provisioning and effective access evidence is required.

### 22.3. Protecting Personal Data

Workflows may contain business justifications, reporting lines, department transfers, and contract status. Enforce:

- Access controls on who may view and export approval history.
- Show managers only the information genuinely needed to decide.
- Never place raw SAML assertions, ID Tokens, access tokens, or session cookies in logs.
- Redact sensitive data in notifications and support screenshots.
- Protect audit logs from unauthorized deletion/modification by approvers.
- Enforce retention and deletion policies.

### 22.4. Request Closure Evidence

A request may require the chain:

```text
requestId
  -> approvalTaskIds + decisions
  -> approved policy/scope/version
  -> provisioningOperationIds
  -> targetAccountId/roleGrantId
  -> target readback + observedAt
  -> effective authorization verification
  -> final workflow status
```

If any vital link is missing, document coverage limitations. **Decision auditing is not effective-access auditing.**

## 23. Reconciliation: Valid Approval but Incorrect Actual Access

### 23.1. Desired vs. Actual

**Desired state** is the access IAM computes from identity, role, policy, valid approvals, and current lifecycle. **Actual state** is the access observed at the directory, IdP, and target applications.

| Case | Approval | Actual target | Conclusion |
|---|---|---|---|
| Right-scoped role provisioned and read back. | Valid. | Right scope. | MATCH. |
| Manager approved; target did not grant. | Valid. | Missing role. | MISMATCH; not FULFILLED. |
| Manager rejected, yet app still has direct grant. | REJECTED. | Role active. | Unauthorized access/finding. |
| Old Mover role remains after new manager approves new role. | New access approval valid. | Old access remains. | Residual privilege. |
| Cannot read SaaS admin role due to missing API permissions. | Possibly valid. | UNKNOWN. | Insufficient evidence. |
| Manager approved, but Leaver took effect. | Decision no longer eligible to provision. | Must not provision. | Cancel/revalidate; if granted, revoke. |

### 23.2. UNKNOWN Differs from MATCH

If the connector times out after dispatching a command, it is possible that:

- The target granted access, but the response was lost.
- The target did nothing.
- The target partially applied changes.
- The role was granted with the wrong scope binding.

Do not retry granting a new role indefinitely or report completion. Require readback, idempotency, and reconciliation against current desired state.

### 23.3. Do Not Auto-Restore Access Revoked by Leaver

A past approved request must never be used to "fix drift" by re-granting access after the subject became a Leaver. Reconciliation engines must prioritize **authoritative current lifecycle state** and current policy over historical approvals.

## 24. Implementation in Java: Workflow and Authorization Checks

The following examples are **pseudocode/Java skeletons**, not a specific IAM framework or library.

### 24.1. Data Types

```java
enum ApprovalDecision { APPROVE, REJECT }
enum RequestState {
    SUBMITTED,
    PENDING_MANAGER_APPROVAL,
    PENDING_OWNER_APPROVAL,
    APPROVED_FOR_PROVISIONING,
    REJECTED,
    CANCELLED,
    EXPIRED,
    PROVISIONING,
    VERIFYING,
    FULFILLED,
    FAILED,
    UNKNOWN
}

record AccessRequest(
    String id,
    long revision,
    String beneficiaryId,
    String role,
    String tenantId,
    String resourceScope,
    RequestState state
) {}

record ManagerAssignment(
    String managerId,
    String source,
    long sourceVersion,
    boolean currentlyAuthorized
) {}
```

Business attributes here are simplified. Production requires validation, timestamps, policy versions, identity linkage, status lifecycles, historical records, and error handling.

### 24.2. Decision Processing Logic

```text
decideManagerTask(principal, requestId, expectedRevision, decision):
    approver = verifyAuthenticatedPrincipal(principal)
    request = loadRequestForUpdate(requestId)

    require(request.state == PENDING_MANAGER_APPROVAL)
    require(request.revision == expectedRevision)

    beneficiary = identitySource.getCurrentSubject(
        request.beneficiaryId
    )
    require(beneficiary.eligibleForRequest(request))

    authority = managerResolver.resolveCurrentAuthority(
        beneficiary.id, request.requestType
    )
    require(authority.isValidAndFresh)
    require(approver.humanId == authority.authorizedHumanId)
    require(!violatesSeparationOfDuties(approver, request))
    require(approverSessionSatisfiesPolicy(principal, request))
    require(!request.isExpired)

    appendImmutableDecisionEvidence(
        request, approver, authority, decision
    )

    if decision == REJECT:
        transitionAtomically(request, REJECTED)
    else:
        routeToNextRequiredApprovalOrProvisioning(request)

    publishOutcomeWithIdempotentOutbox()
```

Notes:

- `verifyAuthenticatedPrincipal` never relies on client-asserted IDs.
- `loadRequestForUpdate` suggests transactions/compare-and-set to avoid double decisions.
- `resolveCurrentAuthority` must follow snapshot/revalidation policies and HRIS availability.
- `publishOutcomeWithIdempotentOutbox` is an event governance pattern, not mandatory for every technology.
- If any required fact is missing, never assume the approval is valid.

### 24.3. Provisioning Worker Must Recheck Desired State

```text
provisionApprovedRequest(requestId):
    request = loadRequest(requestId)
    require(request.state == APPROVED_FOR_PROVISIONING)

    currentIdentity = identitySource.getCurrentState(
        request.beneficiaryId
    )
    currentPolicy = policyService.getApplicableVersion()
    require(currentIdentity.eligibleAndNotLeaver)
    require(approvalsStillValidFor(request, currentPolicy))

    desired = calculateDesiredGrant(
        currentIdentity, request.entitlement, request.scope
    )
    require(desired.isAllowed && desired.matchesApprovedScope)

    operation = connector.applyIdempotently(desired)
    actual = connector.readBack(desired.target)

    if actual.matches(desired):
        markFULFILLEDWithEvidence()
    else if actual.isKnownMismatch:
        markFAILEDAndOpenFinding()
    else:
        markUNKNOWNAndEscalate()
```

This is **reference logic** and omits full timeout, rollback, or multi-target transaction handling. Ensure the workflow never replays grant messages after Leaver, even if an earlier approval was valid.

### 24.4. Do Not Write Code Like This

```java
// UNSAFE example: client asserts manager identity and authority.
boolean approve(String managerIdFromBody, boolean isManager) {
    return isManager;
}
```

A secure endpoint never trusts `isManager` from the browser; it derives the principal from verified authentication, checks authority against the task/HRIS, and validates SoD, policy, revision, and lifecycle.

## 25. Testing Manager Approval

A thorough test suite must cover **happy paths**, **negative paths**, **time boundaries**, **manager/JML changes**, **request integrity**, **provisioning**, and **effective access**.

### 25.1. Test Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `APR-01` | ACTIVE manager with valid relationship, valid request. | Saves APPROVE on right revision/scope. |
| `APR-02` | Different person with identical name/email. | DENY approval attempt. |
| `APR-03` | Authenticated manager, but task belongs to another tenant. | DENY if lacking authority. |
| `APR-04` | Requester passes `managerId` in request body. | Server ignores/rejects choice violating policy. |
| `APR-05` | Manager becomes Leaver before clicking Approve. | Reject new decision. |
| `APR-06` | Beneficiary becomes Leaver while request is pending. | Cancel/block, do not provision. |
| `APR-07` | Old manager approves after Mover to new manager. | Revalidate/reroute per policy. |
| `APR-08` | Unknown manager or conflicting data. | Pending/UNKNOWN; no auto-approve. |
| `APR-09` | Manager delegates to an active delegate. | Allow approval only within delegation scope. |
| `APR-10` | Expired delegate or delegate approving own request. | DENY. |
| `APR-11` | Request role escalates from reader to admin after approval. | Old approval insufficient; reapproval required. |
| `APR-12` | Manager approves, but data owner approval is missing. | Do not provision. |
| `APR-13` | Manager rejects. | Create no grant; state `REJECTED`. |
| `APR-14` | Task expires; old Approve link invoked. | Create no grant. |
| `APR-15` | API receives two concurrent POST Approve calls. | Only one valid decision; no duplicate grant. |
| `APR-16` | Duplicate provisioning callback. | Idempotent; no duplicate role/account. |
| `APR-17` | Target API reports success, yet readback misses role. | Do not report `FULFILLED`. |
| `APR-18` | Connector times out uncertain whether access was granted. | `UNKNOWN`; reconcile before risky retries. |
| `APR-19` | Stale Mover event arrives after Leaver. | Do not reactivate permissions. |
| `APR-20` | Manager approves `production-admin` without PAM approval. | Do not activate privileges. |
| `APR-21` | Permission TTL expired despite approval in audit log. | DENY at resource per policy. |
| `APR-22` | Service identity lacks HRIS manager. | Route via service owner; never fabricate a manager. |
| `APR-23` | Email notification forwarded to someone else. | Recipient cannot approve without authority. |
| `APR-24` | Browser replays CSRF request or action token. | Reject/prevent unintended decision. |
| `APR-25` | Right role name granted on wrong tenant/project. | Test FAIL, remediation. |
| `APR-26` | Manager reassigned due to leave. | Record acting approver/delegator and right scope. |
| `APR-27` | Manager approves an already-existing unauthorized grant. | Neither create new grant nor legitimize residual access. |
| `APR-28` | Manager loses authority after clicking but before provisioning. | Revalidate per policy; do not mis-provision. |

### 25.2. How Do Unit Tests and Integration Tests Differ?

**Unit tests** are well suited to verify:

- Manager relationship resolution by source and time.
- SoD/self-approval checks.
- Approval matrix by role/risk/tenant.
- State transitions and request revisions.
- Escalation/delegation TTLs.
- Event ordering/idempotency.
- Policy when manager is absent or PIP fails.

**Integration/E2E tests** must check:

- SSO authentication and real acting principals.
- Protected approve/reject endpoints.
- Workflow tasks routed to the right owner.
- Connector/SCIM and target readback.
- Ongoing Mover/Leaver while tasks are pending.
- Effective sessions/tokens/roles in the target application.
- Audits and notifications free of leaked data.

### 25.3. Illustrative Test Data

```yaml
testId: APPROVAL-MOVER-007
description: "Old manager cannot approve new role after Mover"
fixture:
  beneficiaryId: person-lan
  oldManagerId: person-support-manager
  currentManagerId: person-finance-manager
  moverEffectiveAt: "2026-12-01T09:00:00+07:00"
  requestRole: finance-report-reader
  requestRevision: 3
action:
  actor: person-support-manager
  attemptedDecision: APPROVE
  attemptedAt: "2026-12-01T09:10:00+07:00"
expected:
  approvalAccepted: false
  newGrantProvisioned: false
  workflowAction: REROUTE_OR_REVALIDATE
  securityAuditPresent: true
```

This is a **self-illustrative test schema**. Expected `REROUTE_OR_REVALIDATE` must be concretized by an approved policy before being used as an automated assertion.

## 26. Performance, Operations, and Resilience of Approval Workflows

### 26.1. Decision Latency Differs from Security Failures

An unresponsive manager can delay an employee getting needed access. Systems should:

- Send reasonable reminders.
- Display request status clearly.
- Provide approved escalation paths.
- Measure SLA and backlog.
- Never silently auto-approve to hit speed metrics.
- Maintain a separate controlled break-glass option for emergencies.

### 26.2. HRIS/IdP/Connector Outages

| Failure | Safe behavior |
|---|---|
| HRIS cannot verify current manager. | Reject sensitive approvals relying on untrusted lines; hold pending/exception. |
| IdP outage. | Never allow unauthenticated decisions; use approved recovery procedures if defined. |
| Notification service failure. | Keep task pending, retry notifications; do not auto-approve. |
| Connector timeout. | Reconcile target state before marking success or performing uncontrolled retries. |
| Audit sink temporarily unavailable. | Handle per risk policy; preserve reliable transaction evidence without dropping audits. |
| Workflow engine restart. | Recover tasks/decisions from durable state without issuing duplicate grants. |
| Manager Leaver during outage. | Upon recovery, revalidate authority before any pending provisioning. |

### 26.3. Risks from "Emergency Bypass"

When a manager is unavailable during a production incident:

- Use break-glass/JIT under separate policy with scope, TTL, and monitoring.
- Never grant permanent Global Admin because approval was slow.
- Never let a developer edit `approved=true` directly in the database as standard procedure.
- Post-event, review the decision, actions taken, and actual revocation.

## 27. KPIs and Decision Quality Auditing

| Metric | Meaning | Caveat to note |
|---|---|---|
| **Approval turnaround time** | Time from submission to manager decision. | Never optimize via unauthorized auto-approvals. |
| **Approval backlog** | Pending tasks by age/risk. | Distinguish missing managers from slow managers. |
| **Escalation rate** | Percentage requiring rerouting. | High rates may indicate bad manager data or overly complex flows. |
| **Self-approval prevention** | Attempts blocked accurately by SoD. | Also inspect secondary accounts/delegations. |
| **Stale manager assignment rate** | Tasks sent to managers lacking authority. | Relates to HRIS sync and Mover events. |
| **Approval-to-provision latency** | From final approval to target application. | Separate queue/connector/target delays. |
| **Provisioning verification rate** | Requests with permission readback. | Do not count HTTP success alone. |
| **Incorrect-scope grants** | Target permissions exceeding approved scope. | Prioritize remediation by risk. |
| **Post-Mover residual access** | Old permissions remaining active after Mover. | Detects privilege creep. |
| **Post-Leaver reactivation events** | Grants re-issued from old approvals/events. | Severe failure. |
| **Unknown entitlement coverage** | Target permissions unreadable/unverifiable. | Never report `MATCH` without evidence. |
| **Approval exception aging** | Temporary exceptions overdue for handling. | Requires owner and review. |

**A high approval rate does not mean good control.** 100% of requests approved in 5 minutes may indicate rubber-stamping, missing reviews, or overly broad roles. Track alongside policy, SoD, revocation, and effective access data.

## 28. End-to-End Scenario: Joiner → Mover → Leaver

### 28.1. Context

The enterprise has:

- HRIS storing personnel and manager relationships.
- IAM/IGA managing requests, approvals, and desired entitlements.
- IdP/SSO authenticating users and managers.
- SCIM connector syncing Users/Groups to SaaS.
- PAM/PIM for production admin privileges.
- Reconciliation reading actual permissions at SaaS and APIs.

Employee **Minh** joins Support, later transfers to Finance, and eventually leaves.

### 28.2. Joiner Stage

- HRIS creates identity `person-minh`, Support manager `person-manager-s`.
- Minh needs `support-ticket-reader`.
- Role is requestable; Support manager confirms business need.
- IAM checks start date and tenant A scope.
- Connector provisions role after effective time; SaaS readback matches role.
- Audit holds approval decision and target grant evidence.

**Lesson:** Approval does not replace start-date checks or target state verification.

### 28.3. Mover Stage

Minh transfers to Finance; new manager is `person-manager-f`.

- IAM revokes Support entitlements.
- An older pending Support request is invalidated/rerouted per policy.
- Minh requests `finance-report-reader` in Finance project.
- Finance manager approves; data owner approves if sensitivity exceeds standard.
- Target grants scoped new role.
- Old sessions/Support groups are checked to prevent residual access.

If the Support manager uses an old email to Approve post-Mover, the workflow must handle it per current authority rather than silently accepting.

### 28.4. Leaver Stage

Minh leaves the company:

- IAM cancels pending access requests.
- IdP blocks new sign-ins.
- SCIM/connectors disable accounts/remove entitlements per policy.
- PAM/PIM revokes personal eligible/active roles, if any.
- Target readback and API tests verify no policy-violating permissions remain.
- Documents created by Minh are retained/transferred per retention rules, not deleted arbitrarily.
- A late-arriving old approval must not re-grant the Finance role.

### 28.5. Summary Table of Desired States

| Stage | Valid manager | Desired access | Must deny |
|---|---|---|---|
| Before Joiner effective date | Support manager per authority. | Only policy-allowed enrollment/preparation. | Early active business access. |
| Support ACTIVE | Support manager. | Scoped Support reader. | Finance reports without eligibility. |
| After Mover to Finance | Finance manager per authority. | Finance reader; Support reader removed. | Old Support approval restoring access. |
| After Leaver | No new access requests for terminated subject. | No personal access outside policy. | Old sessions/tokens/grants still allowing actions. |

## 29. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using manager email as the sole identifier. | Mis-approval on email change/reuse. | Stable identity ID and IdP/HRIS mapping. |
| Letting requester specify approver. | Picking an unconditionally compliant person. | Resolve from authoritative lines and policy. |
| Not checking if manager underwent Mover/Leaver. | Unauthorized person still approves. | Revalidation at effective timestamps. |
| Treating manager as owner of all data. | Bypasses data owner authority. | Approval matrix by resource/risk. |
| Enabling auto-approve on timeout. | Bypasses access control. | Escalation/expire and manual review. |
| Not blocking self-approval via secondary accounts. | SoD neutralized. | Compare underlying human ID and relationships. |
| Changing role/scope after approval. | Reusing old decision to escalate access. | Request revision and reapproval. |
| Treating manager Approve as granted role. | False completion reporting. | Provisioning + target readback. |
| Looking only at SCIM 200 response. | Missing/wrong role or stale session remains. | Reconcile actual/effective access. |
| Not handling stale events post-Leaver. | Permissions re-provisioned. | Version/effective state/idempotency. |
| Not managing delegation TTLs. | Delegate retains approval power post-expiry. | Scope, expiry, and SoD. |
| Treating every user as an HRIS employee. | Service accounts mismanaged. | Dedicated workload/service owner workflows. |
| Blocking only IdP login on Leaver. | API tokens/direct grants persist. | Revoke target credentials and verify. |
| Letting managers approve permanent Global Admin. | Overly broad standing privileges. | PAM/JIT/JEA, owner/Security, TTL. |
| Skipping backend authorization on approval tasks. | Others invoke API directly. | PEP authorization per decision. |
| Logging tokens or passwords in approval logs. | Credential and PII exposure. | Minimal logs, reference IDs, redaction. |
| Deleting resources created by Leavers. | Loss of business data. | Owner handover, appropriate retention. |

## 30. Scenario Exercises

### Scenario A — Former Manager Clicks Approve

Employee Lan transferred from Support to Finance at 09:00. The Support manager uses an email link sent at 08:00 and clicks Approve at 10:00 for a Support role with data-export permissions.

**Question:** What must the workflow do and why?

**Hint:** Verify manager authority/current lifecycle and request revision; old approval is not automatically valid if policy demands revalidation. Cancel/reroute rather than provisioning stale access and merely notifying Finance.

### Scenario B — Manager Approves, Target Provisions Wrong Scope

Manager approves `report-reader` in `project-42`. The connector grants the role tenant-wide.

**Question:** Is manager approval considered end-to-end successful?

**Hint:** The decision may be valid, while provisioning/effective access has wrong scope. Workflow must mark `FAIL`/`MISMATCH`, revoke broad access, and read back.

### Scenario C — Approver Lacks Authority Over HR Data

Finance manager approves an employee viewing HR personnel files. Policy requires HR data owner approval too, yet the workflow skips it and grants the role.

**Question:** Where is the bug?

**Hint:** The approval matrix omitted a mandatory owner step; manager confirmation of business need does not substitute for resource owner authority and data classification policy.

### Scenario D — Manager Leaver and Delegation

Manager A leaves, yet an existing delegation to employee B still has 90 days left. B uses the delegation to approve an admin permission for B themselves.

**Question:** Which conditions must be checked?

**Hint:** Delegation validity upon delegator Leaver, acting approver/beneficiary conflict, self-approval and SoD, role risk, and additional approvals.

### Scenario E — Leaver Reactivated from Old Queue

A user became Leaver, yet the queue held an Approved request from last week. The worker succeeds and re-adds the SaaS group.

**Question:** At which layer must this be fixed?

**Hint:** Check lifecycle state/version at **provision time**, not only at submit time; idempotency, stale-event handling, and reconciliation.

### Scenario F — Contractor Without a Manager

A contractor has only a project sponsor and no HRIS line manager. The workflow assigns the requester as manager to bypass the error.

**Question:** Is this approach valid?

**Hint:** No. Model verified sponsors, contractor-policy approval routes, and contract expirations; prevent self-approval.

### Scenario G — Old Approval Extends Access Forever

An entitlement is approved by the manager for 14 days. After 14 days, the system fails to remove the role because the approval record still displays `APPROVED`.

**Question:** Distinguish which timeframes?

**Hint:** Approval decision validity, entitlement duration, and session/token TTL. Revoke and read back target upon grant expiry.

### Scenario H — Tricked into Clicking Approve

A spoofed email asks a manager to reply "OK" to grant admin access to an employee. The workflow accepts the email body without verifying actor or task.

**Question:** Which points must be protected?

**Hint:** Authenticated portal/actor, request binding, task authorization, anti-replay, risk-appropriate MFA, and notification/webhook source verification.

## 31. Manager Approval Design Checklist

1. Is manager approval defined **to confirm business need**, rather than replacing authorization/SoD?
2. Does the request contain **requester, beneficiary, role, target, scope, tenant, reason, TTL**?
3. Are stable identity IDs used for manager and beneficiary instead of email/name alone?
4. Do manager relationships have an authoritative source and effective timestamps?
5. Are line manager, sponsor, project manager, application owner, and data owner clearly distinguished?
6. Does policy define which request types require manager, owner, Security/PAM?
7. Does an unresolved manager default to pending rather than auto-approve?
8. Must manager/beneficiary be ACTIVE per policy at decision/provisioning time?
9. Is **self-approval** blocked across secondary accounts and delegations?
10. Do delegations carry scope, TTL, verified source, and auditing?
11. Do escalations preserve authority and SoD without auto-granting on timeout?
12. Do Approve/Reject actions enforce **backend authentication and authorization**?
13. Are approval emails/links protected against spoofing, replay, and post-cancel/expire use?
14. Are request revisions/hashes used to block role/scope changes post-approval?
15. Are reapproval rules defined when risk, tenant, TTL, or beneficiary changes?
16. Does the state machine separate approval, provisioning, and verification?
17. Are all manager/owner/Security approvals verified before provisioning?
18. Does granted access match the exact approved **role, tenant, resource scope, duration**?
19. Are RBAC/ABAC/PBAC and SoD enforced at grant time, not merely upon clicking Approve?
20. For privileged roles, are PAM/JIT, MFA/step-up, and appropriate approvals enforced?
21. Are Joiner **effective dates** checked before enabling business access?
22. Are requests rerouted/revalidated when Mover changes the manager?
23. Are pending requests cancelled and new provisioning blocked post-Leaver?
24. Are out-of-order/duplicate events handled to prevent access reactivation?
25. Is there a dedicated sponsor workflow for contractors aligned with contract expiry?
26. Is there a dedicated owner workflow for service accounts/workloads without fake HRIS managers?
27. Is idempotency enforced for callbacks, double clicks, and provisioning retries?
28. Is `UNKNOWN` handled when targets fail to return readbacks, avoiding fake `FULFILLED` states?
29. Is SCIM/API success followed by **entitlement readback at the target**?
30. Is effective access checked via APIs/resources against old sessions/tokens when risk demands?
31. Are approver, authority, revision, policy version, timestamp, and outcome audited?
32. Do audits minimize sensitive data and protect against unauthorized modification/deletion?
33. Are SLAs/backlogs/escalations clear without trading controls for speed?
34. Is post-Mover/Leaver residual privilege measured with assigned remediation owners?
35. Do tests cover **Approve, Reject, self-approval, stale manager, expired task, cross-tenant, and failure cases**?
36. Can an approval task be traced to **scoped grants and effective access** via correlation IDs?

## Conclusion

**Manager approval** is an important step in an IAM **Approval workflow**, confirming **business need** before granting or retaining access. A secure process resolves authorized managers from trusted sources, binds decisions to the right **subject, role, resource, tenant, scope, duration, and request revision**, and enforces **SoD, delegation, escalation, and lifecycle changes**. Manager approval does not replace decisions by data owners, Security, or PAM when policy requires layered controls.

In **Joiner–Mover–Leaver**, approvals must track **manager relationships, identity status, and desired entitlements**: granting access when Joiners become eligible, rerouting or invalidating stale decisions upon Mover, and never re-granting access post-Leaver. **IdP/SSO** authenticates approvers, **SCIM/connectors** perform provisioning, **RBAC/ABAC/PBAC** define permitted boundaries, and **auditing/reconciliation with target readbacks** prove actual state. When approval decisions are properly governed and target permissions are actually granted/revoked per policy, organizations reduce **residual access** while preserving a transparent, accountable, and verifiable provisioning process.
