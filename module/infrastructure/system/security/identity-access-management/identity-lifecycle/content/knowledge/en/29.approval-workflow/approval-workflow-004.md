# Resource Owner Approval – Access Approval by the Resource Owner

## Learning Objectives

After this lesson, learners will be able to:

- Explain **resource owner approval** in **Identity and Access Management (IAM)**, distinguishing the resource owner's decision from user authentication, manager approval, and account provisioning.
- Identify **resource owner, application owner, data owner, manager, requester, approver, IAM/IGA operator, Policy Decision Point (PDP), and Policy Enforcement Point (PEP)**; understand each role's responsibilities.
- Design a **resource ownership registry** trustworthy enough to route requests to the right authorized person, including delegation, absent owners, and ownership changes.
- Model access requests by **subject, resource, action, scope, tenant, environment, justification, time window, approval chain**, and constraints.
- Apply **least privilege, Segregation of Duties (SoD), maker–checker, deny by default**, and self-approval controls.
- Describe the lifecycle **submitted → evaluated → pending approval → approved/rejected → provisioned → verified → revoked/expired** and handle timeouts, retries, concurrency, and stale requests.
- Explain relationships among approvals, **Joiner–Mover–Leaver (JML)**, **IdP/SSO**, **SCIM**, **RBAC/ABAC**, privileged access, service accounts, and auditing.
- Build audit data, reconciliation criteria, negative test suites, and exception-handling processes to minimize **residual access**.

## 1. What Is Resource Owner Approval?

**Resource owner approval** is the step where an **authorized owner of a resource reviews and approves or denies a request to grant/manage access to that resource** according to organizational purpose, scope, and policy.

For example: a sales employee requests read access to Finance's revenue dataset. Their direct manager can confirm the employee has a business need; however, **Finance's data owner** is the one accountable for assessing whether the request matches **data sensitivity, scope, sharing policies, and usage accountability**.

Approval does not automatically mean the system has granted access. In a secure workflow:

1. Verify identity and employment/relationship status.
2. Identify the exact resource and requested permission.
3. Evaluate policy, role eligibility, SoD, and risk tier.
4. Route to the **authorized resource owner**.
5. Record the approval or rejection decision along with scope and time limit.
6. If permitted, provisioning or JIT activation implements the permission at the target system.
7. **Reconciliation/PEP** verifies actual permissions match the decision; continues to revoke upon expiry, Mover, or Leaver.

**Core Point:** approval is **an access governance condition**, not a substitute for policy evaluation or API-level enforcement.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, resource owner approval links HRIS data, identity proofing, and entitlement records to the **Joiner–Mover–Leaver** lifecycle. It ensures access across **IdP, SSO, SCIM, applications, cloud, RBAC/ABAC, and service accounts** is granted solely within valid scope, then reconciled and revoked rather than accumulating indefinitely.

### 1.1. What Does Approval NOT Mean?

| Activity | Purpose | Why is it distinct from resource owner approval? |
| --- | --- | --- |
| **Authentication** | Proves who is signing in | Valid sign-in does not prove a need to read data |
| **Identity proofing** | Verifies real-world/profile identity | Does not decide which resources that person may use |
| **Manager approval** | Confirms business need, duties, or budget | Managers are not automatically owners of target data |
| **Resource owner approval** | Decides whether request fits resource ownership rules | Does not itself activate a role on the target system |
| **Security/SoD review** | Checks security policy, conflicts of duty, and risk | Owners cannot unilaterally override a security DENY |
| **Provisioning** | Executes creating accounts, groups, entitlements | Technical execution may be delayed or fail |
| **Authorization enforcement** | Blocks/allows each operation at the resource | Can deny even if previously approved |
| **Access certification** | Reviews existing access | Periodic or event-driven review; does not replace initial approval |

## 2. Roles and Boundaries of Responsibility

| Role | Primary responsibility | Should not be permitted by default |
| --- | --- | --- |
| **Requester** | States need, resource, action, rationale, and duration | Self-approving own access |
| **Beneficiary / Subject** | Identity actually receiving access; may differ from requester | Self-escalating by altering target subject in request |
| **Line manager** | Confirms job role, duties, and required timeframe | Approving on behalf of resource owner outside authority |
| **Resource owner** | Accountable for deciding who uses the resource and at what scope | Bypassing security deny/SoD or configuring access beyond policy |
| **Data owner** | Decides data usage purpose, classification, and sharing | Granting infrastructure privileges unless owning infrastructure |
| **Application/system owner** | Defines system operational duties and application scope | Representing all data owners without delegation |
| **Delegated approver** | Approves for owner within delegated scope and timeframe | Expanding delegated authority or self-delegating |
| **Security/IAM/IGA** | Policies, SoD, routing, workflow, monitoring, and reconciliation | Legitimizing requests just to push workflows through |
| **Provisioning connector** | Applies changes to targets via API/SCIM | Picking entitlement scopes outside the decision |
| **PDP/PEP** | Evaluates and enforces current authorization | Accepting approval as a trump card over all policies |
| **Auditor/reviewer** | Verifies chain of request, approval, and impact | Editing stored approval history |

### 2.1. Resource Owners Are Not Necessarily HR Managers

Suppose user **Lan** in Operations requests access to the customer database owned by Product:

- The Operations manager knows whether Lan is assigned to the project.
- The Product data owner knows data scope, classification, and sharing limits.
- The Database system owner knows the technical impact of creating a DB account.
- Security checks sensitive-data conditions, SoD, or privileged access rules.
- IAM/IGA coordinates so independent grants do not accumulate without clear accountability.

**One or multiple approval steps** may be needed depending on access type and policy. Do not default to requiring every role when unnecessary, as that introduces avoidable delay.

### 2.2. Who Holds Ultimate Accountability?

The **accountable resource owner** is responsible for decisions regarding resource usage rights. However, this authority is bounded by **security, legal, privacy policies, and Segregation of Duties**. An owner can deny access even after manager consent, and cannot grant permissions forbidden by organization-wide policy.

## 3. Resource Ownership Registry – Authoritative Source for Routing

Reliable resource owner approval cannot be implemented if the system does not know **who owns which resource**, at what scope, and in what current state.

A **resource ownership registry** may contain:

| Field | Example | Meaning |
| --- | --- | --- |
| **resourceId** | `fin-dataset-2026` | Stable resource identifier |
| **resourceType** | `DATASET`, `APPLICATION`, `CLOUD_ROLE` | Resource type and access control mechanism |
| **tenant / environment** | `tenant-a`, `production` | Ownership boundary |
| **ownerIdentityId** | `person-502` | Recognized owner |
| **ownerTeamId** | `finance-data-owners` | Accountable group if permitted |
| **ownerEffectiveFrom / Until** | Timestamp with timezone | Ownership validity period |
| **classification** | `CONFIDENTIAL` | Data tier and approval conditions |
| **approvalPolicyId/version** | `finance-access/v4` | Routing and evaluation rules |
| **delegateReferences** | `delegation-71` | Scoped delegations |
| **lifecycleStatus** | `ACTIVE`, `RETIRED` | Resource status |
| **lastVerifiedAt** | Timestamp | Most recent verification |
| **sourceSystem / version** | Catalog, CMDB, resource registry | Verification source and version |

**Resource names or owner emails should not be the sole durable key.** Names can change and emails can be reused. Use IDs managed by trusted sources along with version/ownership links.

### 3.1. Owners Can Change

Finance transfers management of a resource from one group to another. If a workflow opened before the transfer event, the approval task still sits in the former owner's inbox.

The system must specify:

1. Which ownership was active when the request was created?
2. Which ownership must be checked **when the approver clicks Approve**?
3. When ownership changes, must pending decisions be rerouted?
4. Is an approval from a former owner still valid to grant access after handover?

For sensitive permissions, **recheck authority at decision time and before provisioning**. Never allow a former owner who lost authority to approve new access simply because the request was created earlier.

### 3.2. Resources Without an Owner

If the registry lacks a trusted owner:

- Do not automatically pick the first user with an Admin role as approver.
- Do not default the requester or manager to resource owner.
- Put the request in **`OWNER_UNRESOLVED`** state or block provisioning.
- Route ownership resolution through an approved process with an accountable team.
- Resume the workflow only when ownership is verified or a valid exception exists.

**Lacking an owner does not mean skipping owner approval.**

## 4. Identifying and Delegating Approvers

Someone is permitted to approve when **identity, active ownership or delegation, resource scope, and decision type** all match.

### 4.1. Individual Owners, Group Owners, and Delegated Owners

- **Named owner:** specific identity designated by the registry.
- **Owner group:** accountable group; policy defines who in the group may decide and whether quorum applies.
- **Delegated approver:** person delegated for a specific duration, resource, and permission tier.
- **Fallback/escalation owner:** person/group stepping in when the owner is absent or overdue per policy.

Not everyone sitting in a chat group `finance-owners` is permitted to Approve. Check **membership in a trusted identity system and authority applicable to the resource**.

### 4.2. Delegation Record Example

~~~json
{
  "delegationId": "delegation-71",
  "delegatorIdentityId": "person-502",
  "delegateIdentityId": "person-609",
  "resourceIds": ["fin-dataset-2026"],
  "allowedApprovalKinds": ["READ_ACCESS"],
  "allowedRiskTiers": ["LOW", "MEDIUM"],
  "validFrom": "2026-12-01T00:00:00+07:00",
  "validUntil": "2026-12-15T23:59:59+07:00",
  "reason": "owner-on-leave",
  "status": "ACTIVE"
}
~~~

This is **illustrative JSON**, not a mandatory schema of a specific IGA product.

At approval time, verify **the delegator actually owns the resource, the delegate is ACTIVE, the delegation is unexpired/unrevoked, and permission kind and risk tier fall within scope**.

### 4.3. Delegation Does Not Expand Authority

A delegate authorized to approve `READ_ACCESS` must not escalate themselves to `OWNER_ADMIN` or grant production wildcards. Delegates also must not **sub-delegate** unless explicitly governed.

An owner who became Leaver or was replaced may no longer hold authority; delegations tied to that owner must also be evaluated and revoked per policy.

## 5. What Data Must an Access Request Contain?

Resource owners need **precise enough information to decide**, not an Approve button for a vague request.

### 5.1. Request Data Model

| Attribute | Example | Why needed |
| --- | --- | --- |
| **requestId** | `access-req-884` | Unique tracking, idempotency |
| **requesterIdentityId** | `person-1042` | Who opened the request |
| **beneficiaryIdentityId** | `person-1042` | Who actually receives access |
| **resourceId** | `fin-dataset-2026` | Specific resource |
| **resourceVersion** | `32` | Detects owner/classification changes |
| **action/entitlement** | `dataset.read` | Exact permission |
| **scope** | `tenant-a`, Finance only | Avoids granting beyond need |
| **environment** | `production` | Distinguishes dev/prod |
| **purpose/justification** | `quarterly-report` | Business rationale |
| **requestedFrom/Until** | Time window with timezone | Prevents unbounded access |
| **relationshipId** | `employment-1042-A` | Identifies employment relationship |
| **riskTier** | `HIGH` | Determines approval chain and controls |
| **approvalPolicyVersion** | `finance-access/v4` | Applicable rules |
| **sourceTicket** | `CHG-2041` | Links change context |
| **requestStatus** | `PENDING_RESOURCE_OWNER` | Workflow state |

### 5.2. Illustrative JSON

~~~json
{
  "requestId": "access-req-884",
  "requesterIdentityId": "person-1042",
  "beneficiaryIdentityId": "person-1042",
  "relationshipId": "employment-1042-A",
  "resource": {
    "resourceId": "fin-dataset-2026",
    "resourceVersion": 32,
    "tenantId": "tenant-a",
    "environment": "production"
  },
  "entitlement": "dataset.read",
  "requestedScope": {
    "ownerDepartment": "Finance",
    "exportAllowed": false
  },
  "justification": "quarterly-report",
  "requestedFrom": "2026-12-01T09:00:00+07:00",
  "requestedUntil": "2026-12-15T18:00:00+07:00",
  "riskTier": "MEDIUM",
  "approvalPolicyVersion": "finance-access/v4"
}
~~~

All values above merely **illustrate structure**. In real products, sources for `resourceVersion`, `riskTier`, actor, and scope must be verified; never treat frontend JSON as verified authorization data.

### 5.3. How Should Ambiguous Requests Be Handled?

A request to "grant Lan full Finance access" fails to specify:

- Which Finance resources?
- Read, write, approve, delete, or role grant?
- Which tenant's/legal entity's data?
- Production or test?
- Full data export permitted?
- For how long, tied to which assignment?

Secure policy should **request additional info, require selecting a pre-defined role, or reject**, rather than interpreting it into a broad administrative group.

## 6. Approval Is a Precondition, Not Enforced Access

An approval can serve as **evidence of a provisioning precondition**: the owner consents to a subject using a resource/action within the stated scope and timeframe.

Remaining steps include:

~~~text
Valid request
  -> Resource owner decides
  -> Security/SoD policy permits
  -> IAM/IGA creates desired entitlement
  -> Connector provisions role/account
  -> Target confirms applied state
  -> PEP evaluates and enforces access per action
  -> Reconciliation checks observed access
~~~

### 6.1. Approval Cannot Override an Explicit DENY

Suppose a user has a security block, yet the resource owner still clicks Approve. PDP/IGA must reject provisioning or refuse execution because the security block outranks approval.

Illustrative policy:

~~~text
PERMIT access.grant WHEN
    request.approvedByCurrentResourceOwner
    AND request.approvalIsForExactScope
    AND subject.lifecycleStatus == ACTIVE
    AND subject.hasVerifiedIdentityLink
    AND requestedEntitlement.isAllowedByPolicy
    AND request.hasNoSoDConflict
    AND request.withinTimeWindow
    AND NOT subject.securityBlocked
ELSE DENY
~~~

This is pseudocode, not standard PBAC/ABAC syntax.

### 6.2. Approval and Target Application State

If a SCIM/API connector reports success, that still does not prove the role was applied with exact scope, and APIs may cache prior permissions.

Distinguish:

- **APPROVED:** owner consented within request scope.
- **PROVISIONING:** applying change.
- **PROVISIONED:** target system reported applied.
- **VERIFIED:** readback or effectiveness check confirmed accuracy.
- **ACTIVE_ACCESS:** permission currently active within permitted window.
- **REVOKED/EXPIRED:** grant path no longer valid.
- **EXCEPTION:** unverifiable state, assigned to an owner.

## 7. Workflow Architecture with IAM/IGA, PDP/PEP, and SCIM

~~~mermaid
flowchart LR
    U["Requester / Beneficiary"] --> PORTAL["Access request portal"]
    HR["HRIS / Identity Registry"] --> PIP["PIP: JML, manager, roles"]
    CAT["Resource catalog / Owner registry"] --> PIP
    PORTAL --> WF["Workflow engine"]
    PIP --> WF
    WF --> PDP["PDP: Eligibility / SoD / Risk"]
    PDP --> ROUTE["Owner resolution + approval routing"]
    ROUTE --> OWNER["Resource owner / Delegate"]
    OWNER --> WF
    WF --> PROV["Provisioning: SCIM / API / Directory"]
    PROV --> APP["Target application / Resource"]
    APP --> PEP["PEP: Resource authorization"]
    WF --> AUD["Audit / Decision log"]
    PROV --> REC["Reconciliation"]
    APP --> REC
    REC --> AUD
    PEP --> AUD
~~~

The diagram shows logical roles without mandating that every enterprise deploy a standalone workflow service or PDP. What matters is that **data sources, owner authority, policy decisions, provisioning actions, and evidence** are unambiguously linked.

### 7.1. Checkpoints at Each Boundary

1. **Submit request:** authenticate requester; verify beneficiary is not spoofed.
2. **Resolve owner:** read registry with provenance and freshness; never accept approver emails from the request.
3. **Evaluate eligibility:** check JML status, tenant, `workerType`, role, SoD, and classification.
4. **Owner decision:** verify authorized actor, approval scope, and expiry.
5. **Provisioning:** recheck current state; never grant from a stale approval.
6. **Enforcement:** block out-of-scope resource/action/scope operations even if role was granted.
7. **Reconciliation:** verify actual entitlements and check for residual access.
8. **Audit:** store chain from request to decision and observed state.

## 8. State Machine of Resource Owner Approval

A workflow may have states:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit
    SUBMITTED --> VALIDATING: Validate subject/resource/policy
    VALIDATING --> REJECTED: Invalid / policy DENY
    VALIDATING --> OWNER_UNRESOLVED: No valid owner
    OWNER_UNRESOLVED --> VALIDATING: Ownership resolved
    VALIDATING --> PENDING_OWNER: Approver resolved
    PENDING_OWNER --> REJECTED: Owner denies
    PENDING_OWNER --> EXPIRED: Timeout / no valid decision
    PENDING_OWNER --> APPROVED: Owner approves exact scope
    APPROVED --> REVALIDATING: Before provisioning
    REVALIDATING --> REJECTED: Identity/policy/resource changed
    REVALIDATING --> PROVISIONING: Still eligible
    PROVISIONING --> FAILED: Target error
    FAILED --> PROVISIONING: Controlled retry
    PROVISIONING --> VERIFYING: Connector reported success
    VERIFYING --> ACTIVE: Observed entitlement correct
    VERIFYING --> EXCEPTION: Mismatch / cannot verify
    ACTIVE --> REVOKING: Expiry / Mover / Leaver
    REVOKING --> REVOKED: Observed no unauthorized access
    REVOKING --> EXCEPTION: Failed revoke
    REJECTED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

This is an **illustrative state machine**, not a mandatory standard. Specific products may separate manager, owner, security review, or JIT activation steps.

### 8.1. Safety Invariants

- Never transition `PENDING_OWNER → ACTIVE` while skipping authorization and provisioning steps.
- A `REJECTED` or `EXPIRED` request never turns into `APPROVED` solely from technical retries.
- An approval must never apply to a **different beneficiary, resource, action, or tenant**.
- Old approvals must not be reused to re-grant access after `REVOKED` when policy requires a new request.
- If a request is edited to **expand scope or duration**, the old approval no longer covers the expansion.
- Mark `VERIFIED` only with evidence from the target system, not from UI state.
- Provisioning errors must preserve **approval and request IDs** for controlled remediation, without granting extra arbitrary permissions.

### 8.2. APPROVED Differs from ACTIVE

Owner approved, yet the connector has not provisioned the role: the user **lacks access** at the target. Conversely, the target holds a role from manual out-of-band assignment: that may be **unauthorized access** despite having no approval. Reconciliation must detect both.

## 9. Segregation of Duties and Preventing Self-Approval

**Segregation of Duties (SoD)** prevents one person or group from controlling conflicting steps simultaneously.

### 9.1. Maker–Checker

A common control pattern:

- **Maker:** person creating the request.
- **Checker:** authorized person reviewing and approving.
- **Provisioner:** service or person executing permissions per decision.
- **Auditor:** reviewing party, independent of provisioning actions where needed.

Never assume a single identity can simultaneously **create, approve, provision, and delete audit logs** for its own admin privileges.

### 9.2. Common Conflicts

| Situation | Risk | Control |
| --- | --- | --- |
| Requester = resource owner | Self-approving special permissions | Route to independent approver/higher authority |
| Approver = beneficiary | Approver directly benefits from access | Block or require independence per policy |
| Delegator and delegate share conflict | Circular delegation bypassing SoD | Chain validation and review |
| Approver can edit owner registry | Self-granting approval authority | SoD, ownership-change approval, and audit |
| Resource owner both creates and approves financial transactions | Missing check on conflicting duties | Business SoD at the resource |
| Requester swaps beneficiary post-approval | Approval reused for someone else | Bind approval to immutable beneficiary |
| Role-granting admin self-approves admin grant | Non-independent privilege elevation | PAM/IGA approval and separate evidence |

**Not every request forbids an owner from requesting read access to data they own**, but self-approvable cases must be **explicitly defined by risk-based policy**, never left to the workflow skipping checks.

### 9.3. Transaction-Level SoD, Not Just Role-Level

For example, an invoice creator must not approve that very invoice. Even when both roles were validly granted, the PEP must check:

~~~text
DENY payment.approve WHEN
    payment.createdByIdentityId == currentActor.identityId
~~~

This is an illustrative business policy. Resource owner approval for a role cannot disable transaction-specific SoD controls.

## 10. Risk-Based Approval Routing

Not every permission requires the same number of approvers.

| Access type | Example | Suggested workflow |
| --- | --- | --- |
| **Low risk** | Reading internal documents classified open to employees | May auto-approve under policy pre-approved by owner |
| **Medium risk** | Reading project-scoped internal datasets | Manager or resource owner depending on governance |
| **High risk** | Exporting sensitive data, editing production configs | Resource owner + security/SoD review and time-bound |
| **Privileged** | Cloud admin, production DBA, IAM `role.grant` | JIT, step-up, owner approval, and PAM controls |
| **Regulated/sensitive** | Data under strict protection rules | Data owner, purpose/need-to-know, and compliance controls per policy |
| **Non-human** | Service principal accessing secrets/APIs | Resource owner + workload owner, expiry/audience/scope |
| **Emergency** | Break-glass incident response | Accountable exception process, TTL, monitoring, post-review |

Rows represent **design patterns**, not mandates of a specific standard or enterprise. Organizations must define risk tiers, auto-approvable permissions, and control sequences.

### 10.1. Sequential and Parallel Approvals

- **Sequential:** manager approves need first, resource owner approves access afterward.
- **Parallel:** data owner and security evaluate concurrently; grant only when all mandatory decisions pass.
- **Conditional:** sensitive permissions trigger additional DPO/security or PAM owner steps.
- **Quorum:** a specific set of approvers must vote per policy, e.g., 2 of 3; never let one person approve for the whole group by default.

Workflows must define **combining rules**: does one DENY veto, can overdue approvers be skipped, and does a departed approver's vote remain valid?

### 10.2. Pre-Approved Access Models

A resource owner may pre-approve a **role/access package template** so qualifying requests are auto-granted. This is **policy/access-package approval**, not assuming every future requester is eligible.

Auto-provisioning must still validate membership, JML, risk, scope, SoD, expiry, and record evidence specifying which **approved package version** authorized the grant.

## 11. Owner Decisions Must Bind to Exact Scope

An approval must not be just a boolean `true`.

### 11.1. Illustrative Decision Contract

~~~json
{
  "decisionId": "decision-4882",
  "requestId": "access-req-884",
  "approverIdentityId": "person-502",
  "approvalAuthorityRef": "resource-owner:fin-dataset-2026:v32",
  "decision": "APPROVE",
  "approvedBeneficiaryIdentityId": "person-1042",
  "approvedResourceId": "fin-dataset-2026",
  "approvedEntitlement": "dataset.read",
  "approvedTenantId": "tenant-a",
  "approvedScope": {
    "ownerDepartment": "Finance",
    "exportAllowed": false
  },
  "approvedUntil": "2026-12-15T18:00:00+07:00",
  "decisionAt": "2026-11-30T15:10:00+07:00",
  "approvalPolicyVersion": "finance-access/v4",
  "reasonCode": "BUSINESS_NEED_VERIFIED"
}
~~~

Illustrative data. Production requires integrity controls, actor authentication, and access restrictions.

### 11.2. Scope-Narrowing Decisions

An owner may receive a request for `dataset.read + export` for 90 days, yet approve only **read without export for 14 days**. If the workflow supports **counter-offers/partial approval**, it must:

- Explicitly display that approved scope differs from the initial request.
- Store decision and scope immutably rather than silently editing the original request.
- Provision **only the approved portion**.
- Handle acceptance or reconfirmation if policy requires.
- Reject if the target system cannot express the narrowed scope.

**Never treat "owner clicked APPROVE" as authorizing every permission that appeared anywhere in the request.**

### 11.3. Conditional Approval

If the owner notes "Approve if MFA is used," the MFA requirement must be **modeled and enforced by the PEP/PAM**, not left in a comment ignored by connectors.

Conditions such as **time window, classification, approval ticket, assurance, device health, network zone, rate limit, or export restriction** require enforcement points and evidence.

## 12. Checking Authority at Decision Time

A request may wait for days; meanwhile, the owner might change roles, become a Leaver, or the resource might change classification.

When the approver clicks Approve, the workflow should check:

1. **Actor is authenticated** via IdP/SSO with sufficient assurance if required.
2. `approverIdentityId` is a recognized identity, not merely email/username.
3. Actor is currently a valid owner/delegate for the resource.
4. Delegation is within time bounds, scope, risk tier, and not revoked.
5. Request is not expired, cancelled, or carrying a conflicting decision.
6. Resource is still ACTIVE, with tenant and classification matching approval conditions.
7. Beneficiary retains an eligible employment relationship, with no security block.
8. Approval does not violate SoD or hierarchical approval rules.
9. Requested entitlements remain valid under the active policy version.
10. Decision is persisted via an **atomic state transition** to prevent double-clicks.

### 12.1. Do Not Trust Email Links as Proof of Authority

Emails may contain deep links to requests. Links open the UI, but **must not serve as proof of an authenticated approver**; if anyone holding the link could approve, leaked or forwarded emails would enable bypass.

Require login, verify authority server-side, and apply appropriate CSRF/replay protection.

### 12.2. Stale Approvals After Ownership Change

If the former owner approved while still owner, yet provisioning had not run before an ownership transfer, policy may require **revalidation or re-approval**. Validity must be determined by **timing, ownership transition, and risk level**—neither blindly invalidating all historical approvals nor keeping them valid forever.

## 13. Approval Evidence and Audit Trail

A governance workflow must leave a verifiable chain of evidence:

~~~text
Access request
    -> Requester / Beneficiary identity
    -> Resource ownership snapshot
    -> Policy/risk/SoD evaluation
    -> Approver identity + authority
    -> Decision + approved scope + expiry
    -> Provisioning job / target account
    -> Observed entitlement / enforcement evidence
    -> Revocation / expiration evidence
~~~

### 13.1. Decision Metadata to Capture

| Group | Sample info | Purpose |
| --- | --- | --- |
| **Request** | `requestId`, `requesterId`, `beneficiaryId`, `resourceId`, role, scope, time | Reconstruct what was asked |
| **Authority** | `ownerRegistryVersion`, `delegationId`, `approverId` | Why this person was allowed to approve |
| **Policy** | `policyId`/version, `riskTier`, SoD result | Why the workflow required this approval |
| **Decision** | APPROVE/DENY, reason, timestamp, approved scope | Content of decision |
| **Provisioning** | `taskId`, connector, `targetAccount`, `appliedAt` | What was granted and where |
| **Reconciliation** | desired vs. observed, `verifiedAt`, exception | Detects discrepancies |
| **Revocation** | revoke request, target result, session/token status | Evidence access ceased |
| **Log protection** | actor, integrity, access/review events, retention | Investigation and tamper prevention |

Do not log raw tokens, passwords, OTPs, private keys, or unnecessary full personal data in approval logs. Audits must be **protected from parties with conflicting interests** and adhere to retention policies.

### 13.2. Audit Logs Do Not Prove Target Access

A line reading `OWNER_APPROVED` proves **the owner's decision**. It does not prove `SCIM_PATCH_SUCCEEDED`, much less `TARGET_PERMISSION_VERIFIED`.

To conclude provisioning or revocation succeeded, reconcile **observed state** at the target plus session/token status where relevant.

### 13.3. Modifying Approval History

Recorded decisions should exhibit **logical immutability**. If an erroneous approval is discovered, emit a **`CANCELED`/`REVOKED`/`SUPERSEDED`** event with source and rationale; never secretly overwrite the old approval and treat it as the sole history.

## 14. SLA, Reminders, and Escalation

Resource owners may be busy, on leave, or departed. Workflows must handle delays **without opening wrong access**.

### 14.1. Processing SLAs

An organization may classify:

- Standard access: deadlines by business days and priority.
- Sensitive data access: stricter review, potentially multi-party.
- Emergency privileged access: short deadline, dedicated escalation or break-glass.
- Unresolved ownership workflow: deadline to resolve **ownership**, not auto-approve.

Specific durations are **internal rules**; no universal SLA applies to every system.

### 14.2. On Overdue Tasks

- Send secure reminders avoiding exposure of sensitive data over email.
- Escalate to an **authorized delegate/fallback approver** per the registry.
- Transition to `EXPIRED` or `OWNER_UNRESOLVED` if no authority can be found.
- Allow requester to edit/cancel requests, while **never bypassing mandatory approvals**.
- Audit reminder counts, reroutes, SLAs, and handlers.

**Timeout does not mean APPROVED.** If policy permits auto-approval for a low-risk permission set, that must be a **rule pre-approved by the owner**, not a side effect of an unanswered inbox.

## 15. Workflow Integrity and Failure Handling

System errors are often mistaken for business decisions:

| Situation | Must NOT infer | Proper handling |
| --- | --- | --- |
| Failed to email approver | Owner denied | Retry notification, keep request in proper state |
| Owner sign-in failure | Decision DENY on resource access | Log authentication error separately |
| PIP/owner registry timeout | Manager automatically approved | Block or raise ownership exception |
| Two approvers click simultaneously | Grant twice for two permissions | Atomic decision, idempotency |
| Connector returns HTTP timeout | Definitely not granted | Query target and use idempotent retry |
| SCIM returns success, yet target role wrong | Access VERIFIED | Readback and reconciliation |
| Request cancelled mid-provisioning | Old grant command completing is valid | Version guard and compensating revoke |
| Resource deleted/ownership changed | Old approval always remains valid | Revalidate resource and policy |
| Approver Leaver | Inbox left for former owner to approve | Reroute to new authorized owner |
| IAM outage during privileged session | Approved means any action permitted | Fail-safe or controlled break-glass |

### 15.1. Idempotency and Event Ordering

Having `requestId` and `idempotencyKey` helps limit duplicate grants on retry. However, **idempotency alone does not stop an old task from running after a user becomes a Leaver**.

Also require:

- **State/version guards** before recording decisions and before provisioning.
- Comparing event versions or `effectiveAt` from authoritative sources.
- Blocking replay of cancelled or expired decisions/handoffs.
- **Revoke/compensation** if access was granted after the request ceased to be valid.
- Closing workflows only after reconciliation verifies the outcome.

## 16. Resource Owner Approval in the Joiner Lifecycle

In **Joiner**, HRIS or contract sources confirm the employment relationship, identity proofing verifies identity, and the IdP creates accounts, yet **access to a specific resource must still be granted per corresponding policy and approval**.

### 16.1. Joiner Flow

1. HRIS supplies `identityId`, `relationshipId`, `workerType`, manager, and `effectiveAt`.
2. IGA links identity to accounts and computes eligible access packages.
3. Low-risk permissions may be auto-granted if the resource owner pre-approved the policy/package.
4. Sensitive permissions require requests specifying resource, action, tenant, scope, purpose, and duration.
5. Resource owner authority is verified prior to decision.
6. SoD/security reviews complete if required by policy.
7. SCIM/API/Directory connectors grant permissions no earlier than the valid timestamp.
8. Application PEP checks permissions per action; reconciliation verifies target state.

### 16.2. Preboarding Differs from Production Access

An employee gets an IdP account on Nov 25 but starts work on Dec 01. The owner may pre-approve to prepare provisioning, yet approval **does not mean production access opens immediately**.

~~~text
approvedAt = 2026-11-25T14:00:00+07:00
grantFrom  = 2026-12-01T09:00:00+07:00
grantUntil = 2026-12-15T18:00:00+07:00

Before grantFrom: DENY production access.
After grantUntil: entitlement must expire/revoke.
~~~

A preboarding portal may carry tightly restricted access under separate policy. Never confuse a created account with approved and active access.

### 16.3. Cancellation or Start-Date Delay

If a candidate declines the offer, the workflow must cancel pending/approved unexecuted grants, block old tasks via version guards, remove granted access, and verify at target apps. If the start date shifts, assess whether revalidation or reapproval is needed.

**Never reuse a cancelled Joiner's approval to auto-grant access in a subsequent hiring event.**

## 17. Resource Owner Approval in the Mover Lifecycle

**Mover** changes duties, position, department, project, legal entity, or manager. The user may remain ACTIVE while losing need for old resources.

~~~text
Before Mover:
  role = SupportAgent
  access = CRM-CustomerRecords/read
  approval = CRM Resource Owner

After Mover:
  role = FinanceAnalyst
  desired access = Finance-Reports/read
  approver = Finance Data Owner
  CRM access = revoke
~~~

### 17.1. Do Not Reuse Approvals from Old Resources

Approval from the CRM owner does not grant Finance Reports. Finance requests must route to the right owner, tenant, and scope even when the user already has a valid SSO account.

### 17.2. Unexpired Approval Does Not Prove Continuing Need

If role/project changed, an approval may be **unexpired on paper** yet lack business basis. IGA should:

- Recompute desired entitlements from current relationships.
- Review approvals bound to the old role/project/manager.
- Remove `EXTRA_ACCESS`, handle local roles and SaaS groups.
- Cancel pending unprovisioned requests when conditions no longer hold.
- Revoke or re-evaluate sessions/tokens as needed.
- Require new approvals for new resources.
- Reconcile state across each target.

### 17.3. Changing Manager Does Not Mean Changing Resource Owner

The new manager confirms the user's new duties, whereas data usage rights are governed by an independent owner. Never route requests to the manager instead of the owner when policy mandates owner review.

## 18. Resource Owner Approval in the Leaver Lifecycle

**Leaver** requires blocking actual access paths when employment/contract ends.

~~~mermaid
flowchart TD
    HR["HRIS: Leaver effectiveAt"] --> IAM["IGA: determine revoke scope"]
    IAM --> PEND["Cancel pending/unapplied approved grants"]
    IAM --> PROV["SCIM/API/Directory: disable and remove roles"]
    IAM --> PEP["PDP/PEP: block current permissions"]
    IAM --> SESS["IdP/PAM/SaaS: session and token controls"]
    PEND --> REC["Audit + reconciliation"]
    PROV --> REC
    PEP --> REC
    SESS --> REC
    REC --> Q{"Scoped access paths blocked?"}
    Q -->|"Not yet"| EX["Exception + owner + escalation"]
    Q -->|"Verified"| DONE["Close Leaver"]
    EX --> REC
~~~

### 18.1. Approved Before Leaver, Provisioned After Leaver

Suppose the owner clicks Approve at 17:59; relationship ends at 18:00; connector executes at 18:03.

If the worker checks only `approvalStatus=APPROVED`, it may grant access to a Leaver. Check **lifecycle status and version at provisioning time**, block stale tasks, or run compensation if the command already fired.

### 18.2. Residual Access Layers

- Locking the IdP account does not terminate every established application session.
- Disabling a user via SCIM does not revoke every issued credential.
- Cloud IAM roles, VPN, SSH keys, or local admins may remain independent.
- PAM JIT grants and privileged sessions may still be active.
- Access tokens holding old roles may still be valid; APIs need appropriate status-check policies.

**Owner approval does not exempt a Leaver.** Access after the end date must rely on a newly authorized relationship/process, not old approvals.

### 18.3. Multiple Employment Relationships

A person ends a contract in legal entity A yet retains a valid contract in B. Determine **which relationship granted access to the resource** to revoke accurately. Never rely solely on email or a single `TERMINATED` flag from one source to wrongly delete valid remaining access.

## 19. Resource Owner Approval and RBAC/ABAC/PBAC

### 19.1. RBAC: Role Definitions Can Change

Role `FinanceReader` might initially allow only viewing invoices, then get edited to allow exports. The original approval for READ **does not necessarily cover the new permission**.

For sensitive permissions, store role ID, version, permission scope, and track role definition changes. Never let one owner approval turn into a wildcard grant when role mappings expand.

### 19.2. ABAC: Approval Is One Condition

~~~text
PERMIT dataset.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.tenantId == resource.tenantId
    AND subject.hasApprovedRole("Analyst")
    AND approval.validFor(
        subject.identityId,
        resource.id,
        "dataset.read",
        now
    )
    AND NOT subject.securityBlocked
ELSE DENY
~~~

This pseudocode illustrates that **approval is an authorization input**. The PEP must still evaluate resource ownership, classification, scope, and current policy.

### 19.3. PBAC: Versions and New Requirements

Policy v3 might require only the owner; policy v4 adds a security review for CONFIDENTIAL data. An approval from v3 **does not automatically satisfy all v4 requirements**. Require revalidation against the active policy prior to provisioning or high-risk actions.

## 20. IdP, SSO, SCIM, and Effective Authorization

| Component | Role | Does NOT guarantee |
| --- | --- | --- |
| **IdP/SSO/OIDC/SAML** | Authenticates and provides sessions/tokens | That the owner approved resource access |
| **IGA/workflow** | Collects needs, routing, reviews, approvals | That the role was provisioned accurately |
| **SCIM/API/Directory** | Provisions/deprovisions accounts or groups | That all tokens, sessions, and local roles are revoked |
| **RBAC/ABAC/PBAC** | Defines permission logic | That actual actions are blocked without a PEP |
| **PEP** | Blocks or executes actions per policy | That audit/approval chains are stored accurately if another source fails |
| **Reconciliation** | Compares desired and observed access | Does not block access itself if runtime still permits |

### 20.1. Tokens Holding Old Roles

After approval revocation, SSO tokens or sessions may retain old groups/roles. If APIs only check token expiration, residual access can persist. For sensitive resources, require **current entitlement checks, token/session invalidation, short TTLs, or revocation/introspection** as supported by the platform.

### 20.2. JIT Provisioning Must Not Bypass Approval

A SaaS app may create an account upon first SSO sign-in. If JIT auto-assigns a Finance role based on email domain, it bypasses owner approval. Check **issuer + subject, identity link, eligibility, lifecycle status, and approved access packages**.

### 20.3. Evidence from the Target

`SCIM PATCH succeeded` does not mean the API immediately enforces it, nor does it prove a narrower scope took effect. Always **read back target permissions**, and verify the PEP with specific actions/resources when required.

## 21. Privileged Access, JIT, and Resource Owner Approval

Production admin or IAM `role.grant` permissions are high risk. Separate:

- **Eligibility:** user is eligible to request access.
- **Owner decision:** approves specific target/action/purpose/time.
- **Security/SoD review:** checks conflicts and extra conditions.
- **JIT activation:** opens access for a short window.
- **PAM/session control:** credential brokering, auditing, recording where appropriate.
- **Expiry/revocation:** ends grant and handles sessions, tokens/credentials.

### 21.1. JIT Request Example

~~~text
Requester: SRE-1042
Target: prod-db-07
Action: db.schema.migrate
Scope: application database only
Resource owner: Production DB Owner
Ticket: CHG-2041
Window: 22:00-22:30
Additional controls: MFA, approval, PAM session, audit
~~~

Illustrative data. Owner consent for a migration on one DB **does not permit using full-privilege DBA credentials across all databases**.

### 21.2. JIT Expired Yet Session Remains Open

Expiration of a 30-minute grant does not guarantee SSH/RDP/DB sessions or background processes terminate. Enforce session controls, time checks, target permission revocation, and reconciliation. **Session recording is evidence, not an automatic revocation tool**.

### 21.3. Break-Glass

In emergencies, a pre-defined process may be used with an incident ID, authenticated actor, narrow scope, TTL, monitoring, auditing, and owner post-review. Never pretend it is routine owner approval.

## 22. Service Accounts, Workload Identities, and Resource Owners

Service accounts, bots, CI/CD pipelines, and managed identities require **purpose, owner, expiry, and scope**, even without interactive human sign-ins.

### 22.1. Two Types of Owners

- **Workload owner:** team accountable for running the pipeline/service.
- **Resource owner:** person/team authorized to permit access to the resource.

A service principal wanting to read production secrets may need both review levels per policy. Never assume the pipeline creator owns the secret.

### 22.2. Illustrative Workload Access Request

~~~json
{
  "requestId": "svc-access-204",
  "principalType": "WORKLOAD",
  "beneficiaryPrincipalId": "pipeline-prod-deploy",
  "workloadOwnerTeam": "platform-operations",
  "resourceId": "cloud-prod-cluster-01",
  "requestedActions": [
    "deployment.read",
    "deployment.create"
  ],
  "audience": "deployment-api",
  "environment": "production",
  "validUntil": "2027-01-31T23:59:59Z",
  "purpose": "production-release"
}
~~~

Illustrative JSON. Workload principals may use short-lived OIDC federation yet still require **cloud/API permissions and corresponding approvals**. Never grant wildcards simply because credentials have short TTLs.

### 22.3. Owner Mover/Leaver

When the service maintainer leaves or changes roles, hand over ownership, remove old personal access, review tokens/secrets/trusts, evaluate active approvals, and reconcile actual access.

Do not immediately delete a production workload solely because its former owner became a Leaver; however, never leave workloads **orphaned or using a departed person's credentials**.

## 23. Reading, Exporting, Sharing, and Deleting Data Are Distinct Actions

| Action | Meaning | Impact on approval |
| --- | --- | --- |
| **dataset.read** | Read data within scope | Owner may approve reading |
| **dataset.export** | Take data outside viewing scope | May require separate conditions |
| **dataset.share** | Open to another identity or tenant | Must check recipient, scope, and privacy |
| **dataset.delete** | Delete data | May require SoD/additional approval |
| **dataset.grant** | Grant permissions to others | Check grant rights and ownership |
| **dataset.admin** | Manage system-wide settings | Privileged/JIT workflow |

**Approving READ does not include EXPORT, DELETE, or SHARE.** The PEP must check the actual action, not just role names.

If a resource's classification changes from `INTERNAL` to `CONFIDENTIAL`, active approvals may need re-review under the new policy; never let an old scope silently cover higher-sensitivity data.

## 24. Backend Workflow Implementation Patterns

The backend must obtain **actor identity from security context**, querying resource registries and request state from trusted sources. Never trust client-supplied `approverId`, `role=OWNER`, or `approved=true`.

### 24.1. Request Approval Pseudocode

~~~text
decide(authenticatedActor, requestId, requestedDecision):
    request = requestStore.lockAndLoad(requestId)

    require request.status == PENDING_OWNER
    require request.isWithinDecisionDeadline
    require requestedDecision in [APPROVE, DENY]

    owner = resourceRegistry.readCurrent(request.resourceId)
    require owner.resourceIsActive
    require owner.mayDecide(
        authenticatedActor.identityId,
        request.entitlement,
        request.riskTier,
        now
    )

    require authenticatedActor.isActive
    require sodPolicy.allowsDecision(authenticatedActor, request)
    require request.resourceVersionAndScopeStillValid
    require approvalPolicy.currentRulesSatisfied(request)

    event = writeImmutableDecisionAndTransitionAtomically(
        request.id, authenticatedActor, requestedDecision,
        request.scope, owner.version, approvalPolicy.version
    )

    if requestedDecision == APPROVE:
        outbox.enqueueGrantWithStateGuard(request.id)

    return event.decisionReference
~~~

Pseudocode is not a framework API. Decisions and state transitions should use proper **transactions/outbox**, preventing logging `APPROVED` without transitioning state on a partial write failure.

### 24.2. Java/Spring Service Skeleton

~~~java
// Illustrative pattern, not standalone runnable code.
@Service
class ResourceApprovalService {
    private final RequestRepository requests;
    private final OwnershipRegistry owners;
    private final ApprovalPolicy policy;
    private final Outbox outbox;

    @Transactional
    public DecisionResult decide(
            AuthenticatedActor actor,
            String requestId,
            OwnerDecision decision) {

        AccessRequest req = requests.findForUpdate(requestId);

        if (!req.isPendingOwner() || req.isExpired()) {
            return DecisionResult.denied("INVALID_STATE");
        }

        OwnerAuthority authority =
                owners.readCurrent(req.resourceId());

        if (!policy.mayApprove(actor, req, authority)) {
            return DecisionResult.denied("UNAUTHORIZED_APPROVER");
        }

        if (!req.isStillEligibleForCurrentPolicy()) {
            return DecisionResult.denied("REVALIDATE");
        }

        requests.saveDecisionAndTransition(req, actor, decision);
        outbox.append(req.id(), decision);
        return DecisionResult.recorded(req.id());
    }
}
~~~

Classes/services are hypothetical. Implementations must add authentication, CSRF, SoD, delegation expiry, error handling, database locking, validation, auditing, and retries fitting the architecture. **Never treat annotations or standalone transactions as proof against all race conditions.**

### 24.3. Connector Worker

The worker receiving an `APPROVED` event should recheck:

- Request is not `CANCELLED`/`REVOKED`/`EXPIRED`;
- Beneficiary lifecycle status;
- Resource still exists with matching owner and classification per policy;
- Scope/role was not escalated;
- Approvals and security gates remain valid;
- Event version is not older than newer states;
- Grant TTL/target identity match.

Only then apply via SCIM/API/Directory, read back results, and record observed state. If state changed after applying, run a **compensating revoke** and raise an exception.

## 25. Race Conditions, Idempotency, and Approval Replay

### 25.1. TOCTOU Between Approve and Provision

~~~text
09:00 Owner approves dataset.read
09:01 IAM queues provisioning task
09:02 Security blocks identity
09:03 Connector processes old task
09:04 Without revalidation: access is still granted
~~~

This is **Time-of-check to time-of-use (TOCTOU)**. Checking at Approve time does not suffice for provisioning later.

### 25.2. Preventing Replay

- Bind decisions to `requestId`, beneficiary, resource, action, tenant, scope, and expiry.
- Enforce atomic state transitions, preventing two Approve clicks from triggering multiple grants.
- Use idempotency keys when calling APIs that may retry.
- Never use `EXPIRED`/`REVOKED`/`CANCELLED` approvals to re-provision.
- Verify version guards before processing queued events.
- If a request expands from `READ` to `EXPORT`, require a new decision.

### 25.3. Bulk Approval

Bulk approvals can be useful, yet must validate **each individual request** for its own approver, SoD, target, scope, policy, and expiry. Never let one blanket decision expand permissions beyond the reviewed items.

## 26. Revocation, Expiration, and Recertification

An approval does not mean access lasts forever. It can lose validity when:

- Duration expires or the project concludes.
- Owner withdraws approval.
- Mover changes role/department.
- Leaver or security block occurs.
- A new SoD conflict arises.
- Resource changes owner, tenant, or classification.
- Workload is decommissioned or loses its owner.

### 26.1. Three Distinct States

~~~text
APPROVAL_REVOKED
    != TARGET_ENTITLEMENT_REMOVED
    != EFFECTIVE_ACCESS_DENIED
~~~

When an owner withdraws approval, remediate target permissions, sessions/tokens where needed, and run **reconciliation**.

### 26.2. Access Certification

Periodically or on triggers, owners must review granted access: is the user still appropriate, does the purpose still exist, is scope wider than needed, are there out-of-band local permissions, and does the service account still have an owner?

**Certification inspects current effective access**, not merely an old approval record. Unneeded permissions must be revoked and verified.

## 27. Controlled Exceptions and Break-Glass

Urgent requests may lack time to obtain standard owner approval. Break-glass processes must be defined **before an incident**, including:

- Mandatory incident/ticket and justification.
- Authenticated principal with appropriate MFA/step-up.
- Narrow scope/action/target/TTL.
- Separate exception activation rights, never self-created by requester.
- Monitoring, recording/target auditing where appropriate.
- Notification to resource owner and security.
- Post-review, revocation, reconciliation, and reporting.

Never turn **a busy owner or normal deadline** into an excuse for bypass, and never log `APPROVED_BY_OWNER` for emergency decisions not made by the owner.

## 28. Reconciliation: Proving Actual Access

| Approval/desired state | Observed at target | Conclusion |
| --- | --- | --- |
| Approved READ, unexpired | READ on right resource/tenant | **MATCH** |
| Approved READ | READ and EXPORT | **EXTRA_ACCESS** |
| Approved READ | READ missing | **MISSING_ACCESS** |
| DENIED | Target has READ | **UNAUTHORIZED_ACCESS** |
| PENDING | Target granted role | **PREMATURE_PROVISIONING** |
| EXPIRED/REVOKED | Permission still exists | **RESIDUAL_ACCESS** |
| Approved, target unavailable | Actual rights unknown | **UNKNOWN**, do not mark `VERIFIED` |
| Owner changed | Request still assigned to old owner | **ROUTING_DRIFT** |
| Beneficiary Leaver | Provision job grants new role | **LIFECYCLE_VIOLATION** |

### 28.1. Data to Cross-Check

- HRIS/identity registry: relationships, active status, and `effectiveAt`.
- Ownership registry: owner/delegate, resource/classification/tenant.
- Approval engine: decision, scope, policy version, expiry.
- SCIM/Directory/API: actual user/account/role.
- IdP/SSO: sessions/tokens and claim mappings.
- PAM/cloud/PEP: active privileges, active sessions.
- Audit/SIEM: correlation IDs, exceptions, and remediation.

A workflow should **close as `VERIFIED`** only with evidence within the required scope, not solely because a connector sent a command.

## 29. Operational Metrics for Approvals

| Metric | Meaning |
| --- | --- |
| **Owner coverage** | Percentage of resources with an active owner |
| **Correct routing rate** | Requests routed to the right authorized person |
| **Decision latency / SLA** | Time from request to owner decision |
| **Unresolved owner rate** | Resources lacking clear owner or delegation |
| **Self-approval prevented** | SoD blocks on self-grant attempts |
| **Stale approval count** | Approvals invalidated by owner/role/JML/policy changes |
| **Approval-to-verified latency** | From decision until target matches |
| **Post-approval extra access** | Actual permissions exceeding approved scope |
| **Expired access still active** | Residual access past expiry/revocation |
| **Mover/Leaver pending grants** | Pending tasks or mis-grants post-JML |
| **Workload owner coverage** | Service principals with owner/purpose |
| **Break-glass review completion** | Exceptions reviewed post-incident |
| **Audit completeness** | Full actor, resource, decision, policy, outcome trail |

A system with a high count of `APPROVED` requests is not necessarily healthy. Quality is shown by **right owner, right scope, right timing, right enforcement, and timely revocation when no longer valid**.

## 30. Composite Scenario: Finance Data

### 30.1. Joiner: Scoped Access Approval

**Minh** joins Analytics on Dec 01, 2026 and needs to read the Finance dataset for 14 days.

- HRIS confirms identity/`effectiveAt`.
- Manager confirms project need.
- Finance Data Owner approves `dataset.read` for `tenant-a`, no export.
- IGA validates policy/SoD; SCIM grants scoped role.
- PEP blocks export even though user signed in via valid SSO.
- Reconciliation confirms no `FinanceAdmin`/`EXPORT`.

### 30.2. Mover: Old Role Must Not Be Retained

Minh transfers to Operations. Even though the Finance approval has not expired, IGA re-evaluates need, revokes the old role, and routes new Operations resource requests to the Operations owner. Old tokens may contain the Finance role, so APIs must enforce appropriate current-permission checks.

### 30.3. Leaver: Stale Queued Task

Contractor An receives Approve at 17:58, contract ends at 18:00, and connector runs at 18:03. **State guards** block granting the role; if a race let it execute, the system revokes, opens an exception, and verifies the target.

### 30.4. Owner Handover

While a request is `PENDING`, a new data owner is appointed. The workflow reads the new `ownerRegistryVersion`, terminates the former owner's authority for new decisions, reroutes, and preserves audit records of the transition.

### 30.5. Security Block

The resource owner Approved, yet the subject has a security block. IGA does not provision, PEP returns DENY, and audits distinguish **historically valid approval** from **currently disallowed access**.

## 31. Negative Test Matrix

| Scenario | Expected |
| --- | --- |
| Requester self-approves when SoD forbids | DENY |
| Manager who is not resource owner | Disallow owner decision |
| Delegation expired, or READ-only requesting ADMIN | DENY |
| Resource lacks verifiable owner | `OWNER_UNRESOLVED` |
| Owner became Leaver | Cannot approve new requests |
| Resource ownership changes while `PENDING` | Revalidate/reroute |
| Beneficiary Leaver prior to provisioning | Do not grant; audit stale task |
| Beneficiary Mover loses need | Revoke or re-review |
| READ approval used for EXPORT | DENY |
| `tenant-a` approval used for `tenant-b` | DENY |
| Approval expired, yet connector retries | Do not grant |
| Two approvers click near-simultaneously | Single valid state transition |
| Request cancelled mid-provisioning | Block or compensating revoke |
| SCIM reports success, yet role exceeds scope | `EXTRA_ACCESS` |
| Target API timeout | `UNKNOWN`; query before retry |
| Token carries old role post-revoke | PEP blocks per current policy |
| Security block after owner Approve | DENY |
| Email link forwarded to another person | Cannot approve |
| Bulk approve contains one item failing SoD | That item is not granted |
| Break-glass without incident/authority | DENY |
| Workload lacks valid owner | Do not grant or handle via authorized exception |
| JIT expired, yet session remains open | Apply session revoke/terminate policy |
| Resource registry unavailable | Never pick a guessed approver |
| Target permissions unverifiable | `UNKNOWN`; do not declare `VERIFIED` |

### 31.1. End-to-End Testing

A robust test does not stop when the UI flips to `APPROVED`. Verify:

~~~text
Authenticated request
  -> resolved accountable resource owner
  -> eligible decision + SoD
  -> immutable approved scope and expiry
  -> state/version guard
  -> provision at target
  -> observed entitlements
  -> runtime authorization
  -> expiry / Mover / Leaver revoke
  -> reconciliation evidence
~~~

## 32. Implementation Checklist

| Question | Evidence |
| --- | --- |
| Is there an owner registry by `resourceId`/tenant/environment? | Versioned ownership records |
| Is the current owner ACTIVE and within scope? | JML + owner validation |
| Are line manager, data owner, app owner distinguished? | RACI and approval policy |
| Are delegations scoped with TTL and auditing? | Delegation registry |
| Are self-approval and SoD conflicts prevented? | Policy and negative tests |
| Does the request separate beneficiary from requester? | Identity IDs |
| Are action/resource/scope/expiry detailed enough? | Immutable request |
| Are classification and risk tier checked? | Risk-based routing |
| Are unresolved/absent owners handled safely? | Escalation without auto-approve |
| Does approval include authority/policy version? | Decision artifact |
| Is owner revalidated at click time? | Server-side check |
| Are link forwarding/CSRF/replay prevented? | Authentication and binding |
| Are `APPROVED`, `PROVISIONED`, `VERIFIED` separated? | State machine, target readback |
| Does the connector recheck JML before provisioning? | State/version guard |
| Are idempotent retries and compensating revokes supported? | Outbox/queue tests |
| Do Mover/Leaver events cancel old requests? | Lifecycle event tests |
| Does approval expiry trigger actual revocation? | Scheduled revoke + reconciliation |
| Are READ/EXPORT/SHARE/ADMIN separated? | Action-level permissions |
| Is IdP/SSO not confused with approval? | Integration tests |
| Do SCIM/APIs provision exact scope and role? | Observed entitlement evidence |
| Does privileged JIT handle expired sessions? | PAM controls |
| Do workloads have owner, audience, purpose? | Non-human inventory |
| Does break-glass have post-review and time limits? | Incident evidence |
| Do audits include correlation IDs, decisions, outcomes? | Protected log |
| Is extra/residual access monitored? | KPIs, exception owner |

## 33. Common Misconceptions

1. **"Manager approved means data owner approved."** Two roles may be distinct.
2. **"Anyone with an Admin role is a resource owner."** Requires an ownership registry.
3. **"Approval only needs a boolean."** Must bind subject/resource/action/scope/expiry.
4. **"Emailing the recipient verifies authority."** Must verify server-side.
5. **"Timeout automatically grants access."** Auto-approve only if pre-permitted by policy.
6. **"Owners can self-approve any access of their own."** SoD may forbid it.
7. **"Owner consent overrides a security DENY."** Cannot bypass policy.
8. **"`APPROVED` means the role is active."** Provisioning and verification remain.
9. **"SCIM success means full scoped correctness."** Requires readback.
10. **"Unexpired approval means old access stays valid post-Mover."** Business need changed.
11. **"Disabling IdP completes Leaver."** Sessions, tokens, SaaS, and cloud still require handling.
12. **"READ includes EXPORT."** Different actions require corresponding permissions.
13. **"New owners automatically inherit all pending decisions."** Requires revalidation.
14. **"Email suffices to link accounts."** Emails can change/be reused.
15. **"Withdrawing approval automatically removes access everywhere."** Requires revocation and reconciliation.
16. **"Busy owner justifies break-glass."** Not unless emergency criteria are met.
17. **"Workloads don't need approval."** Non-human identities have owners and impact.
18. **"When JIT expires, the shell closes automatically."** Sessions/processes need separate checks.
19. **"An `APPROVED` log proves all actions are allowed."** PEP still checks every action.
20. **"Certification replaces runtime authorization."** Reviews and enforcement are separate layers.

## 34. Self-Assessment Questions

1. What governance requirement does resource owner approval solve?
2. How do line manager, application owner, and resource/data owner differ?
3. Why does an ownership registry need `resourceId`, owner `identityId`, version, and `effectiveAt`?
4. How should a workflow proceed if an owner cannot be resolved?
5. What conditions must a delegated approver satisfy?
6. Why is an email link insufficient to prove an actor has Approve authority?
7. What information does a request need for an accountable decision?
8. Does owner approval of `READ` permit provisioning `EXPORT`? Explain.
9. How do `APPROVED`, `PROVISIONED`, and `VERIFIED` differ?
10. Which workflow flaws do maker–checker and SoD prevent?
11. In Joiner, why might an account exist before permissions take effect?
12. In Mover, why can an unexpired approval still be revoked?
13. Leaver effective at 18:00, provisioning task runs at 18:03: what guard is needed?
14. Why can SCIM returning success not confirm effective access?
15. Does OIDC SSO replace owner approval?
16. A service principal requesting production secrets needs which owners checked?
17. Owner changes while a request is `PENDING`: what solution reduces wrong authority?
18. Why must requester and beneficiary be distinguished?
19. Where can TOCTOU occur between approval and provisioning?
20. How do you prevent double approval or replaying stale decisions?
21. After withdrawing approval, how do you prove access is blocked?
22. What conditions and evidence does break-glass require?
23. Write three negative tests for self-approval, wrong tenant, and Leaver.
24. List five workflow quality KPIs beyond approval speed.
25. Why can policy `DENY` veto resource owner approval?

## 35. Takeaways

**Resource owner approval** is an **authoritative decision by a resource's owner** permitting a **specific beneficiary** to access **exact resources, actions, tenants, scope, and timeframe**. Decisions must rely on a **trusted ownership registry, authenticated approver, valid delegation, policy/SoD, business need, and identity lifecycle conditions**, backed by reproducible audit trails.

In **Joiner–Mover–Leaver**, **HRIS/identity proofing** establishes identity and employment relationships, **IdP/SSO** authenticates, **IGA/approval workflows** evaluate provisioning conditions, **SCIM/API/Directory** provisions or revokes accounts/roles, **RBAC/ABAC/PBAC and PEPs** enforce permissions, and **reconciliation** verifies actual state. **`APPROVED` does not mean access is granted; an unexpired approval does not prove validity after Mover/Leaver; owners cannot override an explicit security `DENY`.** Proper designs prevent **self-approval, wrong owners, replays, race conditions, scope overreach, stale requests, and residual access**.
