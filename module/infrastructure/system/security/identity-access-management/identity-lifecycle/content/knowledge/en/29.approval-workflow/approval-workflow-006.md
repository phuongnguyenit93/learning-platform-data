# Multi-Level Approval in IAM: Secure Multi-Stage Approval Before Provisioning

**Multi-level approval** is a process in which **a request to grant or change access** must be reviewed by multiple **authorized** actors sequentially, in parallel, or under an approved combining rule. Each level holds a distinct responsibility: **confirming business need, application/resource permissions, Separation of Duties (SoD), risk tier, scope, and usage timeframe**. Access is granted only when *all mandatory approval conditions* for that request are satisfied and the request remains valid at provisioning time.

For example, employee Lan requests the `ProductionOperator` role on the production cluster. Her manager confirms business need, the resource owner confirms the cluster and permitted operations, and Security evaluates privilege, SoD, and authentication policies. A single manager click of `Approve` does **not** substitute for the remaining two decisions. Once all approvals pass, the system must still verify that Lan is **active**, has not changed roles or departed, and has no role conflicts; only then does SCIM/API/PAM provision access and perform **readback** at the target.

This lesson sits in the **Approval workflow** chapter of the **Identity and Access Management (IAM)** identity lifecycle module following **Joiner–Mover–Leaver (JML)**. It links **HRIS, IdP, SSO, SCIM, RBAC/ABAC, PAM, service accounts, auditing, and minimizing residual access**. The goal is distinguishing approval patterns, building trustworthy routing, blocking self-approval, managing timeouts/delegation, and ensuring **Approved ≠ Provisioned ≠ Verified**.

> **Principle:** Approval is **a governance decision on a specific request**, not proof that access was granted or properly enforced. Nor must **revoking access whose basis ended due to Mover/Leaver** wait for a new access-grant request to be approved.

## 1. Why Is Multi-Level Approval Needed?

One person rarely holds full visibility across every dimension of an IAM decision. Managers understand employee assignments yet not necessarily technical permissions; application owners know resource scope yet do not manage HR status; Security holds authority to assess privilege risk, yet should not unilaterally attest to a project's business need.

| Actor/level | Primary responsibility | Typical evidence |
| --- | --- | --- |
| **Line manager / sponsor** | Is there a valid business need? | HR assignment, project, contractor sponsor. |
| **Application/resource owner** | Are this role, action, tenant, and resource scope suitable? | Role catalog, application/resource ID. |
| **Data owner** | Is viewing or exporting specific sensitive data allowed? | Classification, purpose, retention, and scope. |
| **Security / IAM governance** | Do least privilege, SoD, MFA, and privilege escalation pass policy? | Entitlement inventory, role hierarchy, risk rules. |
| **PAM/production approver** | Should admin privileges activate on the resource/ticket for a short window? | Incident/change ticket, JIT scope, and timeframe. |
| **Compliance/risk reviewer** | Does the request need dedicated regulatory controls? | Risk assessment, exception approval. |

**Multi-level does not mean multiple rubber-stamp clicks.** Baseline access defined and approved via policy may **auto-provision** when a Joiner qualifies. Conversely, tenant-wide admin or restricted data access may require manager, owner, and Security with independent authority.

### 1.1. Authority Differs from Job Title

A Director is not automatically authorized to approve `GlobalAdmin` for a different unit's system. An application owner can approve App A, not App B. Approval rights must bind to **role/resource/tenant/effective time**, with clear ownership and evidence.

### 1.2. Approval Decision, Grant Execution, and Effective Access

~~~text
Case A:
Approval: FINAL_APPROVED
Provisioning: FAILED
Target User/Group: NOT PRESENT
Actual access: DENIED

Case B:
Approval: REJECTED
Existing direct grant: STILL PRESENT
Local session: ACTIVE
Actual access: MAY STILL BE PERMITTED
~~~

Case B is not a reason to skip approval: it indicates **target entitlement drift**, requiring independent investigation and revocation. Workflows must track **approval status, provisioning status, and verification status** separately.

## 2. Request Input Data

Requests may be submitted by beneficiaries, managers, or automation; data must suffice to approve **the exact subject** and revalidate before provisioning.

| Field | Meaning |
| --- | --- |
| `requestId`, `version` | Immutable request identifier and version. |
| `requesterIdentityId` | Who submitted the request. |
| `beneficiaryIdentityId` | Who will actually receive access, which may differ from requester. |
| `targetApplication`, `tenant`, `resourceRef` | Affected system and resource. |
| `role/permission/action` | Requested permission, not merely display names. |
| `businessJustification`, `ticketRef` | Why needed, which approved assignment. |
| `validFrom`, `validUntil` | Validity window; privileges should expire where appropriate. |
| `riskClassification`, `dataClassification` | Basis for route selection and added controls. |
| `approverRoute`, `policyVersion` | Levels and aggregation conditions. |
| `HR/JML event` | Employment relationship and effective timestamp. |
| `provisioning/verification refs` | Correlates decisions with target actions and outcomes. |

Example:

~~~text
Beneficiary: person-2048
Target: production-platform
Resource: cluster-vn-2/service-catalog
Action: service:restart
Duration: 45 minutes, per ticket INC-2026-482
Required approvals: manager -> (resource owner AND Security)
Extra conditions: privileged MFA; no SoD conflict; JIT
~~~

Every decision must bind to the **entire scope and request version**. Approving read access to one report is **not** approving full data export or admin access.

### 2.1. Requester Is Not Necessarily the Beneficiary

A manager can request access for an employee; someone might also submit on behalf of a colleague. To prevent abuse, check self-approval against the **beneficiary** and other actors per policy—never solely comparing the clicker with the requester field.

## 3. Sequential, Parallel, and Hybrid Flows

### 3.1. Sequential Approval

~~~mermaid
flowchart TD
    R["Submit request"] --> M["Manager: business need"]
    M -->|Approve| O["Resource owner: resource scope"]
    M -->|Reject| X["REJECTED"]
    O -->|Approve| S["Security: risk + SoD"]
    O -->|Reject| X
    S -->|Approve| F["FINAL_APPROVED"]
    S -->|Reject| X
    F --> C["Pre-provision revalidation"]
    C --> P["Provisioning, then readback"]
~~~

Pros: each level can rely on prior level outcomes; cons: **cumulative latency**, and downstream tasks may never launch if an upstream approver is away. Pre-defined timeouts/escalations are needed—**never turn timeouts into Approve**.

### 3.2. Parallel Approval

~~~mermaid
flowchart TD
    R["Submit request"] --> B["Parallel review stage"]
    B --> M["Manager"]
    B --> O["Resource owner"]
    B --> S["Security"]
    M --> J["Aggregate ALL_REQUIRED"]
    O --> J
    S --> J
    J -->|All valid Approves| F["FINAL_APPROVED"]
    J -->|One mandatory Reject| X["REJECTED"]
    F --> P["Provision after revalidation"]
~~~

Tasks dispatch concurrently; an **AND** condition succeeds only when **all mandatory branches** complete validly. Owner Approve does not allow provisioning while Security remains pending.

### 3.3. Hybrid Approval

Business need may be confirmed first, followed by **resource owner and Security** reviewing in parallel; **data owner** is invoked only when the resource is classified as restricted.

~~~mermaid
flowchart TD
    R["Request"] --> M["Manager"]
    M -->|Approve| B["Owner and Security in parallel"]
    B --> O["Owner review"]
    B --> S["Security review"]
    O --> J["AND join"]
    S --> J
    J --> K{"Restricted dataset?"}
    K -->|Yes| D["Data owner review"]
    K -->|No| F["Final policy check"]
    D -->|Approve| F
    F --> A["Approved -> Provisioning"]
~~~

Routes must derive from **verified risk classification/resource catalogs**, not client-asserted parameters like `skipSecurity=true`.

### 3.4. Quorum, AND, OR, k-of-n

| Type | Success condition | Pitfall to avoid |
| --- | --- | --- |
| **ALL / AND** | Every **mandatory** approver approves. | Never collapse into majority vote. |
| **ANY / OR** | One of the approvers **authorized for the same tier** agrees. | Never use to bypass an independent Security tier. |
| **k-of-n** | At least `k` valid independent people out of `n` agree. | Never count two accounts of one person as two votes. |
| **Veto** | One level can reject the entire request per policy. | Never let quorum override a mandatory veto. |

For example, a requirement for **Manager AND Security** cannot be satisfied simply because "2 out of 3 managers approved." Quorum is meaningful **only within a stage permitted by policy**.

## 4. Risk- and Permission-Based Approval Routing

| Request | Reference route | Additional conditions |
| --- | --- | --- |
| Baseline app access for Joiner. | Auto-approve per policy when eligible. | HR active/`effectiveAt`, exact tenant and role. |
| Read internal data per assignment. | Manager or resource owner per risk. | Data scope and owner. |
| Restricted-classification data. | Manager AND Data owner, optionally Security. | Purpose, retention, access expiry. |
| Production config-changing role. | Manager → Owner AND Security. | JIT/PAM, step-up, SoD, scope/time. |
| IAM `GlobalAdmin`. | Privileged owner + Security governance/independent approval. | No self-assignment; avoid broad standing admin. |
| Workload secret access. | Service owner + secret owner, plus Security per risk. | Trust binding, credential lifecycle. |
| SoD violation exception. | Designated exception authority. | Compensating controls, expiration, review. |

Routes are **examples only**, not a mandatory stage count for every enterprise. Real deployments must define them via **risk matrices**, authority, and owner-managed entitlement catalogs.

### 4.1. Prevent Users from Downgrading Risk to Bypass Levels

`requestedRoleId` is a request input, whereas risk must come from an **authoritative catalog**. If a client sends `risk=LOW` to route through a manager instead of Security, the system must refuse to trust that value.

### 4.2. Resolving Approvers from Trusted Sources

- Manager from **active HRIS/relationships**.
- Application owner from **application catalog**.
- Data owner from **data catalog**.
- Security reviewer from **IAM/IGA policy registry**.
- PAM approver from **privileged workflow and authorized on-call roster**.
- Workload owner/sponsor from **service identity registry**.

Missing managers, departed owners, or conflicting records must enter an **approved routing review/escalation**, rather than picking someone arbitrarily and auto-granting.

## 5. No-Self-Approval, Identity Binding, and SoD

### 5.1. Do Not Check Email Alone

One person may own accounts `lan@example.invalid` and `lan-admin@example.invalid`. If linked to the same IAM identity, they are **not two independent approvers**. Compare **authoritative person/identity IDs**, not usernames or account IDs alone.

Illustrative predicate:

~~~text
canApprove(actor, task) =
    actor.identityVerified
    AND actor.accountActive
    AND actor.authority.includes(task.target, task.role, task.tenant)
    AND actor.identityId != task.beneficiaryIdentityId
    AND independentApprovalRequirementsSatisfied(actor, task)
    AND task.state == PENDING
    AND actor.delegationOrAppointmentStillValid
~~~

Not a standard IAM formula. Specific policies may additionally forbid the requester from self-approving, approvers from deciding their own exceptions, or two independent levels sharing the same actor.

### 5.2. Distinguishing Approval SoD and Entitlement SoD

- **Approval SoD:** requester, beneficiary, owner, and security reviewer must be independent per rule.
- **Entitlement SoD:** existing and requested permissions for the beneficiary must not form a conflicting combination.

Someone approved across multiple levels for `PaymentApprover` can still be blocked if they already hold `PaymentCreator` and policy forbids the pair. Inspect **role hierarchies, direct grants, and effective permissions**, not just directly assigned roles.

### 5.3. Transaction-Level SoD

Approving a payment additionally requires `approverIdentityId != payment.createdByIdentityId` if maker–checker policy mandates it. **Approval to hold a role** does not replace checking **creator ≠ approver per transaction**.

### 5.4. Workflow Operators Also Hold Privileges

Anyone allowed to edit routing policies, skip the Security stage, swap beneficiaries post-Approve, create delegations, or override `FINAL_APPROVED` holds **highly sensitive privileges**. Those actions require owners, independent reviews, audits, and protection against self-elevation.

## 6. State Machine: Approval Differs from Provisioning

A clear workflow defines valid states and transitions.

| Approval state | Meaning | Must NOT infer |
| --- | --- | --- |
| `DRAFT` | Request not yet submitted. | Already approved. |
| `SUBMITTED` | Request version frozen and route computed. | Eligibility confirmed. |
| `PENDING_APPROVAL` | Mandatory stages remain undecided. | Ready to provision due to one Approve vote. |
| `NEEDS_INFORMATION` | Awaiting additions or request edit. | Default Approve. |
| `FINAL_APPROVED` | All approval requirements met. | Target granted access. |
| `REJECTED` | Denied per policy. | Old entitlements vanish automatically. |
| `CANCELLED` | Request cancelled. | Old provisioning jobs safely stopped without checking. |
| `EXPIRED` | Request/decision validity expired. | Auto-granted on timeout. |
| `SUPERSEDED` | Request replaced by newer version. | Old-version approvals still cover new version. |

Example post-approval flow:

~~~text
FINAL_APPROVED
  -> PRE_PROVISION_REVALIDATION
  -> PROVISIONING
  -> PENDING_RECONCILIATION
  -> VERIFIED

Failure branches:
  PRE_PROVISION_REVALIDATION -> BLOCKED_FOR_REVIEW
  PROVISIONING              -> REMEDIATION_REQUIRED
  PENDING_RECONCILIATION    -> REMEDIATION_REQUIRED
~~~

**Approved ≠ Provisioned ≠ Verified.** When SCIM returns 5xx, the workflow may be approved yet **lack access**. Conversely, when a target holds an old direct grant, rejecting a request does not remove that pre-existing access.

### 6.1. Handling Reject, Cancel, and Request More Information

A mandatory Reject typically means the request **is not granted**; unneeded tasks must be closed or cancelled per policy. If editing and resubmitting is permitted, create a **new `requestVersion`** and re-evaluate impacted approvals. **Never let a late Approve revive a Rejected request.**

## 7. Request Versioning, Snapshots, and Policy Changes

### 7.1. Approvals Must Bind to the Payload Approvers Saw

~~~text
Request V1:
  role: ReportReader
  scope: tenant-vn
  duration: 7 days
Manager: APPROVE V1

Request V2:
  role: ReportAdmin
  scope: all-tenants
  duration: 365 days

Invalid:
  Using V1 approval to grant V2.
~~~

Store **`requestVersion` or a payload fingerprint** covering beneficiary, target, action, resource, scope, timeframe, purpose, and risk category. Changes expanding permissions must **invalidate or re-route** per policy.

### 7.2. Routing Policies Are Versioned Too

When Security reclassifies a role from medium to high while a request is pending, the workflow needs an approved strategy: **re-route under the new policy, invalidate/reapprove, or retain prior policy with pre-grant risk revalidation** per organizational requirements. What is forbidden is **silently dropping a mandatory Security stage** or granting privileges after risk changed.

### 7.3. Pre-Provision Revalidation

Before calling SCIM/API/PAM, check:
- Does the beneficiary still hold an **active employment/contractor sponsor relationship**?
- Did role, department, project, or resource owner change?
- Did a **Mover/Leaver** invalidate the request's basis?
- Did other newly granted rights introduce an **SoD conflict**?
- Is there an existing direct grant, or is the target account locked?
- Are scope/time windows still valid?
- Do approvals still match the current request version and required policy?

**Approval at T0 does not guarantee the entitlement remains valid at T1**. This is a critical layer for reducing mis-provisioning in IAM lifecycles.

## 8. Delegation, Alternate Approvers, and Escalation

### 8.1. When an Approver Is Absent

Governed options:
- Pre-registered **alternate approver**, matching role and scope.
- **Delegation** with explicit `validFrom`, `validUntil`, and permission scope.
- **Escalation** to a reviewer whose authority is permitted by policy.
- **Reassignment** by workflow administrator, with justification and audit.

Never assume a manager authorized to approve Group A can delegate someone else to approve `GlobalAdmin` enterprise-wide.

### 8.2. Delegation Does Not Expand Authority

~~~text
delegateCanApprove =
    delegation.isActiveAt(now)
    AND delegation.scope.includes(task.role, task.resource, task.tenant)
    AND delegator.wasAuthorizedForTask
    AND delegate.identityActive
    AND delegate != beneficiary
    AND noApprovalSoDConflict
~~~

Prevent circular delegation, unauthorized sub-delegation, one person approving multiple "independent" levels via two accounts, or using expired delegations.

### 8.3. Escalation Is Not Implicit Approval

If a manager task breaches SLA, send reminders, route to an authorized alternate, or mark `EXPIRED`. **Never treat timeouts as Approve votes** for privileges, sensitive data, or SoD exceptions. If a system supports auto-approval for low-risk rights, that must be an **explicit policy** with conditions, not a timeout trick.

## 9. Multi-Level Approval in Joiner

**Joiner** is the stage where a new identity is verified and granted accounts/access per employment relationship. HRIS/contractor sources and IAM enrollment supply identity, assignments, and effective dates.

~~~mermaid
flowchart TD
    HR["HRIS Joiner"] --> IAM["Verify identity + employment + startDate"]
    IAM --> B["Compute baseline least-privilege access"]
    B --> Q{"Extra/privileged entitlement?"}
    Q -->|No| AUTO["Baseline policy-controlled provisioning"]
    Q -->|Yes| M["Manager business need approval"]
    M --> O["Owner resource/data approval"]
    O --> S{"Security stage required?"}
    S -->|Yes| SEC["Security/SoD approval"]
    S -->|No| CHECK["Pre-provision validation"]
    SEC --> CHECK
    CHECK --> P["Provision approved entitlements"]
    AUTO --> V["Target readback + audit"]
    P --> V
~~~

The diagram shows success paths; all Rejects and missing conditions must **block provisioning**.

### 9.1. Baseline Access Differs from Special Access

Common apps and necessary read permissions may be granted under **pre-approved policy** when a Joiner qualifies. Admin rights or sensitive data may require manager, application/data owner, and Security. Do not enforce three levels merely to pad approval statistics.

### 9.2. Approval Before Start Date

Accounts may be prepared, MFA enrolled, and approvals completed prior to day one. Yet privileged permissions must respect `effectiveFrom`, account status, and policy. If HRIS cancels the contract before the start date, the request must not provision merely because approvals finished. **Revalidation at execution time is required.**

## 10. Multi-Level Approval in Mover

Movers typically retain the same IAM identity/IdP account while changing roles, departments, or duties. A common mistake is routing only **new permissions** without revoking **old permissions**.

| Action | Example | Handling |
| --- | --- | --- |
| **KEEP** | `AllEmployees`. | Retain if assignment remains valid. |
| **REMOVE** | `OpsProductionOperator`. | Revoke on schedule, read back access. |
| **GRANT** | `FinanceReportReader`. | Approve via owner/risk, grant after SoD check. |
| **REVIEW** | `CloudAdmin` role, JIT grant, or temp project. | Verify owner, expiry, and genuine need. |

### 10.1. Revoking Old Access Does Not Wait for Approving New Access

~~~text
Mover event
  ├─ REVOKE TRACK:
  │   -> Identify Operations access lacking basis
  │   -> Deprovision per effectiveAt
  │   -> Readback actual access
  └─ GRANT TRACK:
      -> Request Finance access
      -> Multi-level approval per risk
      -> Revalidate / provision / verify
~~~

**Do not wait for the Finance manager to Approve before removing obsolete production admin**, unless a separate approved handover exception specifies clear scope and duration.

### 10.2. Avoiding SoD Conflicts During Transition

If Lan moves from payment creator to approver, verify no window leaves both `PaymentCreator` and `PaymentApprover` active against policy. One solution is **removing the old role and verifying** before activating the new role upon full approval, depending on continuity needs and compensating controls.

## 11. Multi-Level Approval in Leaver

When an authoritative HR source confirms **Leaver** at its effective timestamp, IAM must execute offboarding per policy **without waiting for a new access-grant approval request**.

### 11.1. Distinguishing Default Revocation from Exceptions

- HRIS/contractor source establishes relationship termination.
- IAM blocks AuthN and revokes target accounts/entitlements per process.
- If an access extension exception is needed, submit **a separate request** with proper owner, scope, deadline, and approvals.
- Data/ownership handover may require review, yet must not delay **blocking Leaver sign-in and privileges** per SLA.

### 11.2. Access Paths to Inspect

| Path | Check |
| --- | --- |
| IdP/SSO | Account blocked at exact timestamp. |
| SCIM User/Group | Target user disabled, memberships/roles revoked. |
| Local/privileged accounts | No longer able to log in via non-IdP paths. |
| PAM/JIT eligibility and active sessions | Special privileges no longer usable. |
| OAuth access/refresh tokens, PATs, API keys | Active credentials handled per policy. |
| Role hierarchy, nested groups, direct grants | No indirect residual access. |
| Audit/reconciliation | Target genuinely blocks mandatory permissions. |

A request **`Approved for offboarding`** merely records a decision/orchestration step—**it does not prove every access path was disabled**.

## 12. Privileged Approval: PAM/JIT and Two Rounds of Decisions

Privileged access may involve:
1. **Eligibility approval:** user is permitted to **request** a privilege type.
2. **Activation approval:** privilege is permitted to **activate right now** for a ticket/scope/duration.

Different approvers may confirm the two types. Eligibility is **grounds to be considered**, not an active admin session.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Engineer
    participant P as PAM/JIT
    participant IAM as IAM policy
    participant O as Resource owner
    participant S as Security
    participant IDP as IdP/MFA
    participant T as Target
    U->>P: Request service:restart on service X, 45 min
    P->>IAM: Check identity, eligibility, ticket, SoD
    IAM-->>P: Required route and scope
    P->>O: Owner approve
    O-->>P: Approve service X
    P->>S: Security approve if mandatory
    S-->>P: Approve per policy
    P->>IDP: Step-up authentication
    IDP-->>P: Valid assurance
    P->>T: Activate narrow scope with expiration
    T-->>P: Readback
    P->>T: Deactivate/revoke at expiry
    T-->>P: Verify actual access denied
~~~

**Reaching the 45-minute limit** does not itself prove tokens/sessions stopped working. PAM and targets must control permission/credential validity, re-evaluate, or terminate as supported.

### 12.1. Break-Glass Is a Separate Flow

When IdP/PAM is unavailable, organizations may need pre-designed break-glass: separately protected accounts/credentials, minimal scope, alerts/audits, and post-incident review. **Never turn approver timeouts into automatic `GlobalAdmin`** or disable MFA/auditing system-wide.

## 13. Multi-Level Approval for Service Accounts

**Service accounts/workload identities** do not necessarily have HRIS managers. Approvers must come from the **service/workload owner registry**, resource/data owners, and security authorities.

Example: workload `billing-etl` requests read access to restricted data:

| Level | What must be confirmed |
| --- | --- |
| Service owner | Job and business purpose still needed; valid owner/team. |
| Data owner | Valid dataset, tenant, fields, and purpose. |
| Security | Credential/trust binding, risk, least privilege, and timeframe. |
| Platform operator | Deploys solely per approved request; does not self-approve on others' behalf. |

Workloads may use managed identities, workload identity federation, mTLS, or other credentials instead of human SSO. Never apply **human MFA** mechanically to jobs. When a human owner undergoes Mover/Leaver, **hand over ownership and remove personal admin access**, rather than deleting a production-critical workload.

### 13.1. Do Not Let Automation Self-Grant Access

A pipeline may submit a request and a provisioning bot may execute it, yet that bot **does not automatically hold authority to approve `GlobalAdmin` for itself**. Separate **submitter, approver, and executor**, and govern permissions of the approval/provisioning systems themselves.

## 14. Connecting IdP, SSO, SCIM, RBAC/ABAC, and Tickets

~~~mermaid
flowchart TD
    HR["HRIS / JML"] --> IAM["IAM/IGA request + policy"]
    USER["Requester / beneficiary"] --> IAM
    IAM --> ROUTE["Approval engine"]
    ROUTE --> M["Manager"]
    ROUTE --> O["Resource/data owner"]
    ROUTE --> S["Security"]
    M --> A["Aggregate decisions"]
    O --> A
    S --> A
    A --> CHECK["Pre-provision eligibility + SoD"]
    CHECK --> PROV["SCIM / API / PAM / manual"]
    PROV --> IDP["IdP groups/app assignment"]
    PROV --> APP["Target account/roles/grants"]
    IDP --> SSO["SSO AuthN"]
    SSO --> APP
    APP --> PEP["RBAC/ABAC enforcement"]
    PEP --> V["Target readback + audit"]
    V --> IAM
~~~

- **IdP/SSO** proves sign-in and may supply trusted claims.
- **SCIM** synchronizes Users/Groups, though it does not standardize every privileged role.
- **RBAC/ABAC** decides actions on specific resources.
- **Approval engine** verifies authority and grant conditions.
- **PAM** manages privileged eligibility/activation/sessions where supported.
- **Reconciliation** compares desired access against actual access.

An approver with strong MFA **does not automatically hold permission to approve every role**; login success is **authentication**, while approval authority is **authorization for the approve operation**.

### 14.1. ITSM Tickets Do Not Replace IAM Evidence

A ticket marked "Approved" may reflect business approval yet omit resource owner or Security approvals, or fail to bind to `requestVersion`/scope. IAM must store **actor, authority, policy, target, decision, and timestamp** for every stage.

## 15. Illustrative Request Data JSON

Below is an **illustrative internal schema**, not a standard SCIM/OIDC/ITSM format:

~~~json
{
  "requestId": "AR-2026-1042",
  "requestVersion": 3,
  "correlationId": "IAM-MOVER-2048",
  "requesterIdentityId": "person-104",
  "beneficiaryIdentityId": "person-2048",
  "target": {
    "applicationId": "production-platform",
    "tenant": "tenant-vn",
    "resourceRef": "cluster-vn-2/service-catalog",
    "roleRef": "ScopedRestartOperator",
    "action": "service:restart"
  },
  "validity": {
    "from": "2026-12-02T10:00:00+07:00",
    "until": "2026-12-02T10:45:00+07:00"
  },
  "approvalPolicy": {
    "id": "privileged-jit-v5",
    "version": 5,
    "route": "MANAGER_THEN_OWNER_AND_SECURITY",
    "stages": [
      {
        "stageId": "business",
        "authority": "MANAGER",
        "decision": "APPROVE",
        "actorIdentityId": "person-300",
        "decisionRequestVersion": 3
      },
      {
        "stageId": "risk",
        "requiredAuthorities": ["RESOURCE_OWNER", "SECURITY"],
        "join": "ALL_REQUIRED",
        "status": "PENDING"
      }
    ]
  },
  "sourceLifecycleEventId": "HR-MOVER-2026-088",
  "state": {
    "approval": "PENDING_APPROVAL",
    "provisioning": "NOT_STARTED",
    "reconciliation": "NOT_STARTED"
  }
}
~~~

A production system also needs **immutable audit events, actor authentication, idempotency, approval time, reason, version hash, and error handling**. Never log secrets or tokens in approval records.

### 15.1. Store Events, Not Just a Boolean

~~~text
REQUEST_SUBMITTED
ROUTE_EVALUATED(policyVersion, stageIds)
TASK_ASSIGNED(stageId, approverAuthority)
DECISION_RECORDED(stageId, actor, decision, requestVersion)
REQUEST_REVALIDATED(lifecycleState, SoD, risk, scope)
FINAL_APPROVAL_REACHED
PROVISIONING_STARTED(target, idempotencyKey)
PROVISIONING_RESULT(success/failure, targetAccountId)
TARGET_READBACK(desired, actual, timestamp)
REQUEST_VERIFIED(evidenceRef)
~~~

**An `approved=true` flag does not reveal who approved, under what authority, or whether access was provisioned at the right scope.**

## 16. Pseudocode for Computing Safe Final Approval

~~~text
function recordDecision(requestId, stageId, actorId, decision, expectedVersion):
    request = loadRequestWithConcurrencyControl(requestId)

    require request.version == expectedVersion
    require request.state == PENDING_APPROVAL
    require stageId belongs to active approval route
    require decision in {APPROVE, REJECT, NEEDS_INFORMATION}

    actor = loadVerifiedIdentity(actorId)
    require actor.active
    require actor.authorizedFor(stageId, request.role, request.target, request.tenant)
    require actor.satisfiesApprovalSoD(request)
    require actor.authenticationAssuranceMeetsPolicy
    require actor.delegationIfAnyIsCurrentlyValid

    require actor has no existing counted vote for this distinct-person requirement
    recordImmutableDecisionEvent(request, stageId, actor, decision)

    if decision == REJECT and stageHasMandatoryVeto(stageId):
        closeOutstandingTasks(request)
        transition(request, REJECTED)
        return

    if decision == NEEDS_INFORMATION:
        pauseOrInvalidateTasksAccordingToPolicy(request)
        transition(request, NEEDS_INFORMATION)
        return

    if not allRequiredStagePredicatesSatisfied(request.route):
        return PENDING_APPROVAL

    latest = loadCurrentLifecycleAndEntitlements(request.beneficiary)
    require request.payloadMatchesApprovedSnapshot
    require latest.identityActiveAndEligible
    require latest.resourceAndScopeStillValid
    require latest.noSoDConflictAfterProposedGrant
    require policyVersionRequirementsStillSatisfied

    transition(request, FINAL_APPROVED)
    enqueueProvisioningOnce(
        requestId,
        request.version,
        idempotencyKeyFor(requestId, request.version)
    )
    return FINAL_APPROVED
~~~

Pseudocode describes architecture only; production requires real IAM frameworks/libraries, transactions/outbox, audit integrity, network failure handling, and race controls. Specifically, **never run remote provisioning commands inside a long database transaction** without a recovery strategy for connector timeouts.

## 17. Concurrency, Idempotency, and Race Risks

| Race condition | Risk | Control |
| --- | --- | --- |
| Beneficiary becomes Leaver right as manager Approves. | Granting access after relationship terminated. | Revalidate JML before granting. |
| Two people Approve almost simultaneously. | Two workers provision the same role/account. | Atomic finalization, version checks, idempotency. |
| Request scope edited after one stage approved. | Reusing approval for broader access. | Snapshot hash/version, invalidate/re-route. |
| Security Rejects while manager Approves late. | Request "resurrected." | Terminal state transition and task cancellation. |
| Delegation expires mid-decision submission. | Vote accepted from expired authority. | Recheck authority when persisting decision. |
| Role risk policy raised prior to provisioning. | Missing mandatory stage. | Policy revalidation or reapproval. |
| SCIM times out yet target created account. | Retry creates duplicates. | Idempotency, target readback, reconcile. |
| Mover remove and grant execute concurrently. | SoD conflict or removing wrong rights. | Desired-state planner and sequencing. |

### 17.1. Four Distinct Time Limits

1. **Approval-task SLA**: how long reviewers should take to decide.
2. **Decision validity**: until when an approval may be used for provisioning.
3. **Entitlement effective window**: start and end dates of active permissions.
4. **Credential/session expiry**: when targets stop accepting tokens or sessions.

An approval for `GlobalAdmin` **does not remain valid for months** simply because the decision record sits in the database. Enforce expiration/revalidation per risk and policy.

### 17.2. Safe Retries

Bind an `idempotencyKey` to request/version/target/action. If a worker times out, inspect **target account/group/role state** before retrying. Never assume HTTP 5xx means no side effect occurred, and never assume HTTP 200 means access is actually effective.

## 18. Auditing, Accountability, and Data Protection

| Evidence group | Questions it must answer |
| --- | --- |
| **Identity binding** | Who are the real requester, beneficiary, and approvers? |
| **Approver authority** | Why was each person authorized to approve that role/resource? |
| **Request snapshot** | Which exact revision/version did they approve? |
| **Routing policy** | Why were these levels mandatory? |
| **Decision events** | Who Approved/Rejected, when, and via any delegation? |
| **SoD/risk review** | Were self-approval, privileges, and conflicts checked? |
| **Finalization** | When were all required conditions met? |
| **Provisioning** | Which target did the connector modify, and did it succeed or fail? |
| **Target readback** | Does actual access match desired access? |
| **Revocation/expiry** | Did temporary access actually cease on schedule? |
| **Remediation** | On discrepancy, who handled it and what is its status? |

Audits of sensitive permissions require retention policies, view/edit access controls, integrity protection, and monitoring of admins altering policies. Never put passwords, OTPs, private keys, full tokens, or unnecessary PII in logs.

### 18.1. Independent Evidence

~~~text
APPROVAL EVIDENCE:
  Manager approved request V3
  Resource owner + Security approved required stage
  No self-approval or authority gap
  Pre-grant eligibility/SoD valid

PROVISIONING EVIDENCE:
  Target connector command linked request V3
  Account/entitlement readback matches approved scope
  Unauthorized actions denied by target
  Expiration/revocation control registered and verified when due
~~~

**Without provisioning evidence, you cannot conclude the workflow finished at the target application.**

## 19. Multi-Level Approval Test Matrix

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| **T1** | Sequential: manager/owner/Security all approve. | Final approval then pre-provision checks. |
| **T2** | Only manager Approves. | Pending; do not provision. |
| **T3** | Parallel AND: owner Approves, Security still pending. | Pending. |
| **T4** | Security mandatory Reject. | Rejected; do not grant. |
| **T5** | 2-of-3 quorum with two distinct people. | Stage passes if authority/SoD valid. |
| **T6** | Same person uses two accounts to cast two votes. | Must not count as two independent approvers. |
| **T7** | Beneficiary self-approves request. | Blocked. |
| **T8** | App owner of A approves `GlobalAdmin` of B. | Blocked for wrong scope. |
| **T9** | HR manager missing/departed. | Authorized fallback/routing review. |
| **T10** | Task breaches SLA. | Remind/escalate/expire; no auto-grant. |
| **T11** | Delegation expired. | Reject decision. |
| **T12** | Request changes read → admin post-approval. | Invalidate/reapprove. |
| **T13** | Beneficiary becomes Leaver while pending. | Block/cancel grant, execute JML revocation. |
| **T14** | Mover creates Maker/Checker conflict. | SoD blocks/routes to review. |
| **T15** | Two final approvals arrive concurrently. | Finalize and provision effectively once. |
| **T16** | SCIM fails post-approval. | Approved, yet provisioning failed. |
| **T17** | Target role removed, yet old token keeps admin. | Residual access; not Verified. |
| **T18** | PAM JIT reaches expiry. | Privileged actions blocked. |
| **T19** | Workload owner transfers to new person. | Route via active owner, not former manager. |
| **T20** | Direct API calls provision without approval. | Blocked without authority/approved work item. |

### 19.1. Invariants to Guarantee

- No new grant unless all **required approval predicates** pass.
- Approvals are invalid for requests with different versions/scopes.
- One person never counts twice when two independent opinions are required.
- Reject/cancel/expire never produces a grant for that request.
- Timeouts never replace mandatory approvals.
- Mover/Leaver invalidating a request must block new grants.
- `FINAL_APPROVED` still requires current eligibility, SoD, and scope checks.
- Retries never produce duplicate side effects.
- JML revocation never depends on new access approvals.
- `VERIFIED` requires proven target actual state/effective access.

## 20. End-to-End Scenario: Operations → Finance with JIT

**Context:** Lan holds IAM identity `person-2048`, an IdP account, and Operations privileges. HRIS announces Lan moves to Finance at 10:00 on Dec 02. Lan requests JIT `service:restart` on `cluster-vn-2/service-catalog` for 45 minutes to support handover incident response.

### 20.1. Request and Route

Policy mandates:
1. Manager confirms business need.
2. Resource owner and Security **both** approve independently.
3. IAM revalidates JML/SoD.
4. PAM activates exact scope/time after step-up.
5. Target verifies and revokes at expiry.

### 20.2. Decisions Before the Mover Timestamp

Manager and owner Approve at 09:00. Security sees that the Operations role loses justification at 10:00. If the JIT window is 10:15 to 11:00, a prior approval **is insufficient** to grant post-Mover access. Either a valid handover exception is required or the request is rejected/rescoped.

If Security Rejects, manager + owner cannot "outvote 2–1" to bypass the mandatory Security stage.

### 20.3. When Approved but Provisioning Runs Late

If all three Approve at 09:30 yet the worker starts provisioning at 10:05, **pre-provision revalidation** detects Lan transferred departments. Without a new exception, access is not granted; the workflow enters `BLOCKED_FOR_REVIEW` or `SUPERSEDED` per policy.

### 20.4. With a Valid Handover Exception

A re-reviewed exception:
- Permits only `service:restart` on service X.
- Holds resource owner + Security approval per risk.
- Expires in 45 minutes; no standing `GlobalAdmin`.
- PAM/JIT enforces scoped role/credentials.
- At expiry, sessions/tokens and target permissions are rechecked.

### 20.5. When Lan Becomes a Leaver

Later, Lan leaves the company. HRIS emits an effective Leaver; IdP and target accounts/roles, local privileges, PAM/JIT, and tokens/keys must be handled via deprovisioning. Do not wait for a new approval round to block access whose basis ended. **Approval decisions are checkpoints for granting new access, not replacements for revocation lifecycles.**

## 21. KPIs and Mistakes to Avoid

| KPI | Meaning | Must NOT infer |
| --- | --- | --- |
| **Approval lead time** | Submission to final decision by risk. | Faster is always safer. |
| **Stage SLA compliance** | Each stage decides on time. | Timeouts allow auto-approve. |
| **Routing correctness** | Requests reach authorized approvers. | Clicking count alone suffices. |
| **Self-approval blocked** | System detects conflicting actors. | Two different accounts mean two people. |
| **SoD detected pre-grant** | Conflicts blocked before provisioning. | Checking direct roles alone suffices. |
| **Approved-not-provisioned** | Approvals passed, yet target lacks access. | User already has access. |
| **Provisioned-without-approval** | Actual grant lacks valid decision. | Minor process bug. |
| **Revocation latency** | From loss of basis until target blocks access. | Ticket close time = actual revocation. |
| **JIT expiry verified** | Temporary grant genuinely disappears after expiry. | Looking only at IAM database expiry. |
| **Approval policy bypass** | Requests mis-assigned low scope/risk or skipping stages. | Not a security risk. |
| **Service owner coverage** | Workload requests have valid owners/sponsors. | HRIS managers always suffice. |

### 21.1. Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Three levels all approved by one person via three accounts. | No genuine independence. | Person-level identity correlation and SoD. |
| Owner Approve treated as Security Approve. | Skips mandatory risk gate. | Explicit AND/routing rules. |
| Auto-approve upon SLA breach. | Grants privileges unreviewed. | Escalation/reassign per authority. |
| Changing scope post-approval while keeping old decision. | Grants access different from approved data. | Versioned immutable requests. |
| Routing based on client-asserted risk. | Easy protection downgrade. | Risk from role/resource catalog. |
| Mover/Leaver approver still credited with authority. | Decision no longer valid. | Authority revalidation/delegation. |
| Skipping HR status check before provisioning. | Grants access to Leavers. | Pre-provision JML checks. |
| Waiting for new approval before revoking old Mover rights. | Privilege accumulation. | Separate revoke/grant tracks. |
| Checking SCIM Groups only, ignoring direct grants. | Wrong SoD/effective access. | Multi-source reconciliation. |
| Ticket `Approved` treated as target provisioned. | Missing or over-scoped access. | Separate approval/provisioning/verification states. |
| JIT ends while tokens/sessions stay active. | Residual privileged access. | Revocation + readback. |
| Automation self-approves and grants `GlobalAdmin`. | Bypasses every level. | SoD/privileged approval engine governance. |

## 22. Checklist and Self-Test Exercises

### 22.1. Implementation Checklist

- [ ] Request has `requestId/version`, requester, beneficiary, identity binding, and target.
- [ ] Accurately defines entitlement/action/resource/tenant/scope/time.
- [ ] Routes by risk/owner authority, never untrusted client parameters.
- [ ] Specifies which stages are sequential, parallel, all-of, any-of, k-of-n, veto.
- [ ] Quorum never overrides mandatory stages.
- [ ] Checks self-approval, distinct-person rule, and SoD.
- [ ] Approvers, delegations, and fallbacks have valid effective time/scope.
- [ ] Approval binds to request snapshot/policy version; sensitive edits require reapproval.
- [ ] State machine handles Reject, Cancel, Needs Info, Expire, Supersede.
- [ ] Never provisions when pending or timed out.
- [ ] Pre-provision checks JML, SoD, current scope, and existing grants.
- [ ] Provisioning uses concurrency control, idempotency, and safe retry/readback.
- [ ] Approval, provisioning, and verification are independent states.
- [ ] Joiner baselines follow policy; special permissions reviewed by risk.
- [ ] Mover revokes old access independently of approving new access.
- [ ] Leaver blocks access on schedule without awaiting new approvals.
- [ ] JIT/PAM enforces step-up, scope, time limits, and session/token revocation.
- [ ] Workloads/service accounts have dedicated owner teams and approval/credential lifecycles.
- [ ] IdP/SSO, SCIM/APIs, and RBAC/ABAC stay in their proper roles.
- [ ] Audits capture actor, authority, version, decision, target, and verification evidence.
- [ ] Reconciliation verifies residual access or grants lacking approval.

### 22.2. Exercise A — Sequential and Parallel

A production request requires Manager, Owner, and Security. Design both **Manager → Owner → Security** and **Manager → (Owner AND Security)**. When Owner Rejects while Security Approves, may the system provision? Why or why not?

### 22.3. Exercise B — k-of-n and Independent Identities

A 3-approver group requires 2 votes. One person uses two accounts to vote twice. Explain why counting must use IAM identity/person rather than email/account; describe how to detect and reject it.

### 22.4. Exercise C — Mover Pending Approval

Lan requests `OpsAdmin`; manager and owner approved, Security has not. HRIS emits Mover to Finance. Do the earlier votes suffice to provision? What must be revalidated?

### 22.5. Exercise D — Leaver and Offboarding Workflow

A Leaver is awaiting a manager to approve a ticket. Why must blocking IdP/privileged accounts and deprovisioning entitlements per policy not wait? How should post-departure handover exceptions be handled?

### 22.6. Exercise E — SoD via Role Hierarchy

Beneficiary already holds `FinanceSuperUser` inheriting `payment:create` and requests `PaymentApprover`. Manager and owner Approve. What must happen in the pre-provision SoD check, and why does approval not replace maker–checker?

### 22.7. Exercise F — JIT Token Still Alive

JIT `service:restart` expires after 45 minutes, yet the access token still calls the API successfully. Distinguish **approval expiry, role activation expiry, token validity, and PEP enforcement**. What evidence is needed to mark Verified?

### 22.8. Exercise G — Scope Tampered Post-Approval

Manager approves read access to a dataset for 7 days; requester edits it to export all data for 90 days while retaining the old approval. State the requirements for snapshot hash, request version, and re-routing.

### 22.9. Exercise H — Service Owner Departs

Workload `billing-etl` needs new permissions, yet its human owner departed. Who should approve: old manager, new service owner/team, data owner, Security? Why must a running workload not be arbitrarily deleted?

### 22.10. Exercise I — Race Condition on Final Two Approvals

Two approvers submit votes concurrently, causing two workers to both see quorum met and run SCIM. Explain how to use **atomic finalization, version checks, idempotency keys, and target readbacks** to avoid duplicates.

**Key Point to Remember:** **Multi-level approval** coordinates decisions with **right authority, right scope, and independence where needed** before granting access. Manage **sequential/parallel/quorum, no-self-approval, SoD, delegation, timeouts, `requestVersion`, and risk-based routing**. In IAM **Joiner–Mover–Leaver**, new access is granted **only after mandatory approvals and revalidation**, while obsolete access is **revoked on time**. A workflow is truly complete only when **IdP/SSO, SCIM/API, PAM, and target applications** reflect desired access, proven by **readback, effective-access verification, and audit**.
