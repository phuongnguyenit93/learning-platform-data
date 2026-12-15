# Access Requests in IAM and the Joiner–Mover–Leaver Identity Lifecycle

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain what an **access request** is and distinguish it from **access proposals**, **approval**, **actual provisioning**, **effective access checks**, and **access revocation**.
2. Identify required request details: **beneficiary, account/tenant, application, entitlement, action, resource scope, business purpose, duration, approver**, and evidence.
3. Design a self-service request flow incorporating **eligibility**, **least privilege**, **separation of duties (SoD)**, risk, ownership, and **Joiner–Mover–Leaver (JML)** state.
4. Distinguish **birthright access**, job-role-based requestable access, time-bound project access, **JIT/PAM** privileged access, contractor access, and **non-human identity** access.
5. Understand how IGA/IAM coordinates with **HRIS, IdP, SSO, SCIM, directory groups, RBAC, ABAC**, and target applications to enforce approved access.
6. Handle duplicate requests, stale approvals, missing accounts, rejected/canceled requests, connector timeouts, asynchronous provisioning, version conflicts, and mis-targeted provisioning.
7. Design **readback, reconciliation, auditing, notifications, SLAs, and access reviews** to prevent privilege accumulation and **residual access** after Mover, Leaver, or grant expiration.
8. Analyze real-world scenarios and test both valid access grants and attempts to bypass approvals or policies.

## 1. What Is an Access Request?

In an **Identity and Access Management (IAM)** system, an **access request** is a controllable, traceable request to **grant, modify, renew, or revoke access** for an identity/account on a specific resource.

Example: Employee Lan needs to view revenue reports for Project A for 14 days to reconcile figures. Lan submits a request to be added to the `ProjectReportReader` role with **Project A scope**, clear start and end dates. The system must verify Lan is still a valid employee, whether the permission fits her duties, who is authorized to approve, and whether any conflicts exist—only then should it provision the application and read back the result.

**Submitting an access request does not mean the requester is entitled to receive the access.** Someone may create a valid ticket, yet the outcome remains `REJECTED` if criteria are unmet or the owner declines.

Nor should **successful approval** be equated with **successful provisioning**. An approver clicking approve merely confirms the decision to permit access within the reviewed scope; a connector may fail, the target may reject the write, or tokens/applications may not yet reflect the new permission.

### 1.1. Concepts to Distinguish

| Concept | Meaning | Evidence |
|---|---|---|
| **Access request** | Proposal to change access, with subject and purpose | Request ID, requester, target, entitlement |
| **Eligibility check** | Whether the beneficiary qualifies to request or hold the access | Lifecycle, role, sponsor, policy |
| **Access approval** | Authorized party/source accepts the request content and scope | Approver, policy version, decision |
| **Access grant** | Record of access granted per valid decision | Grant ID, role/permission, scope, validity |
| **Provisioning** | Writing account/group/entitlement changes to the target | Connector operation and outcome |
| **Effective access** | Target actually permits the corresponding operations | Target readback, runtime authorization |
| **Access review** | Periodic confirmation that existing access is still needed | Reviewer decision, action, and evidence |
| **Access revoke** | Removing entitlements/roles/credentials/sessions per policy | Updated state and verification of no access |

A request may be valid yet unapproved; approved yet unprovisioned; provisioned yet not effective due to sync delays; or effective yet subject to early revocation if the user changes roles or leaves.

### 1.2. Where Do Access Requests Fit in the IAM Lifecycle?

The **Joiner–Mover–Leaver** model provides authoritative identity state:

- **Joiner:** baseline permissions granted by policy and additional permissions requiring request/approval.
- **Mover:** grants access appropriate for the new position and revokes old access no longer eligible; may include requests for new duties.
- **Leaver:** terminates access at the effective milestone; blocks new requests from becoming a workaround to reactivate accounts.
- **Temporary/project:** time-bound or Just-in-Time activated access to reduce standing privilege.

An access request is **one source of access demand**, not the sole source. HR events can trigger birthright access automatically; PAM can grant JIT access per policy; SCIM/connectors execute changes; and the application's authorization engine determines whether runtime access is permitted.

## 2. Principles for Designing Secure Access Requests

A sound access request process must at minimum satisfy:

1. **Accurate beneficiary identification:** map the identity ID to the exact account and tenant, not just display email.
2. **Specific permissions:** select entitlements from an owned catalog with clear explanations of effect.
3. **Minimal scope:** action, resource, project/branch/tenant, and duration sufficient for the task.
4. **Verifiable purpose:** project ticket, task, work relationship, or business need.
5. **Current eligibility:** verify employee/contractor is active, account can be provisioned, and no security hold applies.
6. **Policy and SoD:** block conflicting duties or entitlements exceeding eligibility.
7. **Authorized approval:** approvers hold authority over the target entitlement and remain independent when required.
8. **Immutability of approved content:** if role/scope/duration changes after approval, re-evaluate rather than reusing stale approval.
9. **Controlled execution:** least-privilege connectors, accurate target account updates, and safe retry handling.
10. **Readback and audit:** verify effective access and automatically revoke or re-evaluate when conditions lapse.

A request missing critical data **must not be auto-completed by picking the broadest role or an arbitrary approver**.

### 2.1. Four Dimensions of Least Privilege

| Dimension | Design Question | Example |
|---|---|---|
| Subject | Who actually needs it? | Lan on her individual account, not a shared account |
| Action | What needs to be done? | `report.read` instead of `report.admin` |
| Resource | On which boundary? | Project A instead of all projects |
| Time | Until when? | 14 days instead of indefinite |

Conditions for MFA, device, network, risk tier, and SoD can be added via ABAC. A "read-only" permission is not automatically low-risk if the data involves sensitive customers or bulk export.

## 3. Actors and Responsibilities in the Process

| Role | Responsibility | What It Must Not Do |
|---|---|---|
| **Requester** | Submits request, states reason, beneficiary, and duration | Treat request submission as approval |
| **Beneficiary** | Person/account receiving access | Default to someone else receiving access without reason |
| **Manager/sponsor** | Confirms business need and HR/contract relationship | Approve in place of data owner without authority |
| **Application/data owner** | Decides entitlement, scope, and risk level | Bypass mandatory SoD checks |
| **Risk/SoD reviewer** | Evaluates conflicts, exceptions, and high privileges | Grant bypasses without evidence |
| **IAM/IGA policy engine** | Checks policy, routing, version, audit | Assign permissions beyond the decision |
| **Provisioning connector** | Writes changes to the exact target | Pick accounts based on ambiguous email |
| **IdP/Directory** | Manages authentication, groups, and accounts | Assume knowledge of all internal app permissions |
| **Target application owner** | Verifies effective roles/accounts and target errors | Attach out-of-band roles unrecorded |
| **Auditor/Security** | Audits evidence, drift, anomalies | Alter logs to legitimize grants |

A user may create **a request on behalf of another**, such as a manager submitting for a new hire. Both **requester** and **beneficiary** must be recorded separately, constrained by authorized delegation rules so a requester cannot grant access to unmanaged accounts.

### 3.1. Business Owners Differ From Technical Owners

Business owners decide **which work the permission supports and who should receive it**. Technical owners decide **how it is implemented and verified** in directories/applications.

A manager who knows Lan needs to view reports is not automatically authorized to approve `PayrollExporter`. The access request must locate the proper **data owner** or **application owner** via catalog and policy rather than defaulting all approvals to the manager.

## 4. Automated vs. Approval-Based Access Requests

Not every permission requires a ticket or human approver.

### 4.1. Birthright Access

**Birthright access** consists of baseline permissions granted automatically when an identity qualifies per an authoritative source—for example, active employees reading handbooks and submitting IT tickets.

For birthright access, the system might **not have an individual access request**, yet it still requires policy version, source data, grant timestamp, and audit evidence to explain why the access exists.

### 4.2. Requestable Access

Non-birthright permissions can be placed in an **access catalog** for users to request. Examples:

- Reading project reports.
- Editing a team repository.
- Accessing datasets classified as sensitive.
- Using software with limited licenses.
- Joining an operations support group.
- Accessing a test environment within a defined scope.

Different permissions may require different approvers or be **auto-approved** when policy verifies eligibility, zero SoD/risk conflicts, and no manual approval requirement.

### 4.3. Privileged/JIT Access

Permissions like `production.admin`, `secrets.read`, `iam.role.assign`, or `payment.approve` may demand enhanced checks, step-up MFA, PAM/JIT, short expiry, dual control, or session auditing.

**Short duration does not make an overly broad permission low-risk in every case.** An admin credential can cause severe impact within seconds; **JIT (just-in-time)** must be combined with **JEA (just-enough administration)**.

### 4.4. Self-Service Is Not Self-Approval

Self-service simply means **users can create and track requests in a unified portal**. Whether a request is automatically accepted depends on policy/approval, not skipping checks.

## 5. Access Catalog: What Is the User Requesting?

If users must type an undocumented role string, they easily pick overly broad roles or target the wrong app. A well-structured **access catalog** lets users select governed permissions.

### 5.1. Metadata for a Requestable Entitlement

| Field | Purpose |
|---|---|
| `entitlementId` | Stable identifier for the governed permission |
| `displayName` | Understandable portal name |
| `description` | Tasks/actions enabled |
| `applicationId` and `tenantId` | Target system and tenant |
| `resourceType` / `resourceScopeModel` | Resource kind and scoping model |
| `sensitivity` / `riskClass` | Risk classification |
| `businessOwner` / `technicalOwner` | Accountability |
| `eligibilityPolicyId` | Who may request it |
| `approvalPolicyId` | Approval workflow |
| `sodConflictSet` | Potentially conflicting roles/permissions |
| `maximumDuration` | Maximum grantable duration |
| `requiresStepUp` | Requires strong or recent authentication |
| `targetMapping` | Group, role, permission, or license at target |
| `reviewFrequency` | Recertification cadence |
| `catalogState` | Active, deprecated, retired |

### 5.2. Catalog JSON Example

```json
{
  "entitlementId": "ENT-PROJECT-REPORT-READER",
  "displayName": "Read Project Reports",
  "description": "Read authorized reports for a single project",
  "applicationId": "PROJECT_ANALYTICS",
  "resourceScopeModel": "PROJECT_ID",
  "riskClass": "MODERATE",
  "businessOwner": "PROJECT-DATA-OWNER",
  "approvalPolicyId": "project-report-v4",
  "eligibilityPolicyId": "active-project-assignee-v2",
  "maximumDurationDays": 30,
  "requiresStepUp": false,
  "targetMapping": {
    "grantType": "APPLICATION_ROLE",
    "roleId": "ProjectReportReader"
  },
  "catalogState": "ACTIVE"
}
```

This schema is **only an internal example**, not a standard SCIM or IdP structure. The catalog may live in IGA, IAM, a database, or an application's own authorization system.

### 5.3. Visibility Does Not Imply Self-Granting

A self-service portal may display entitlements so users understand available functions, while **requestable** and **eligible** status are evaluated separately.

For instance, a Finance employee might view `PayrollExporter` in the catalog to see its approval path, yet remain ineligible if their role does not involve payroll data or SoD forbids it.

Do not automatically **hide all ineligible items** while stripping away appeal paths; denial reasons can be shown without leaking sensitive data, alongside a channel to contact the owner.

## 6. Mandatory Content of an Access Request

A request must store enough detail to **evaluate accurately, execute reliably, and audit completely**.

### 6.1. Typical Data Fields

| Field | Why Needed |
|---|---|
| `requestId` | Unique tracking |
| `requestType` | `GRANT`, `REVOKE`, `CHANGE_SCOPE`, `EXTEND`, `ELEVATE`... |
| `requesterIdentityId` | Who created the request |
| `beneficiaryIdentityId` | Who receives the access |
| `beneficiaryAccountId` | Account at target, which may not yet exist |
| `targetApplicationId` / `targetTenantId` | Prevents wrong system/tenant |
| `entitlementId` | Entitlement in the catalog |
| `resourceScope` | Project, branch, environment limits |
| `businessJustification` | Task or rationale |
| `ticketOrProjectRef` | Link to business demand |
| `validFrom` / `validUntil` | Access usage window |
| `riskClass` / `policyVersion` | Policy at evaluation time |
| `approverIds` / `approvalState` | Authority and approval status |
| `sourceLifecycleVersion` | Guards against delayed HR events |
| `requestVersion` | Distinguishes edited request contents |
| `targetProvisioningState` | Execution state in the app |
| `readbackEvidence` | Proof of effective access |
| `revocationPlan` | How access terminates |

A request may also need cost center, license availability, sponsor, or contract end date depending on the entitlement.

### 6.2. Access Request Example

```json
{
  "requestId": "AR-2026-01482",
  "requestType": "GRANT",
  "requesterIdentityId": "IDN-2048",
  "beneficiaryIdentityId": "IDN-2048",
  "targetApplicationId": "PROJECT_ANALYTICS",
  "targetTenantId": "corp-vn",
  "entitlementId": "ENT-PROJECT-REPORT-READER",
  "resourceScope": {
    "projectIds": ["PROJECT-A"]
  },
  "businessJustification": "Reconcile closing figures for Project A",
  "ticketOrProjectRef": "TASK-8821",
  "validFrom": "2026-12-01T02:00:00Z",
  "validUntil": "2026-12-15T02:00:00Z",
  "requestVersion": 1,
  "sourceLifecycleVersion": 52,
  "status": "SUBMITTED"
}
```

This example depicts **an internal data contract**. In production, the sender supplies justification and scope, while **identity/account mapping, policy, `riskClass`, and lifecycle version must be retrieved/verified by trusted systems**, never trusting raw client-supplied JSON.

### 6.3. Do Not Conflate Accounts With Identities

One identity may hold:

- A standard IdP account.
- A separate administrative account.
- Accounts across two tenants.
- A SaaS application account.
- A partner guest account.

Requests must pinpoint the **exact target account** rather than treating email as a unique key. If the target ID is missing or ambiguous, route to `CORRELATION_REVIEW`; do not provision into the first matching account.

### 6.4. Scope Must Be Bound by Authoritative Data

A user might send `projectId=PROJECT-A`, but the system must verify which tenant owns the project, the user's work assignment, who the owner is, and whether policy permits the request.

Never allow a request to create `scope=ALL_TENANTS` just because a UI field was left blank or the server failed to validate out-of-catalog values.

## 7. Processing Flow From Request to Effective Access

```mermaid
flowchart TD
    A["Create access request"]
    B["Resolve identity, target account, and entitlement"]
    C{"Authoritative data & valid lifecycle?"}
    D["Check least privilege, SoD, risk, duration"]
    E{"Policy allows auto-approve?"}
    F["Route to valid owner/approver"]
    G{"Valid approval?"}
    H["Re-verify lifecycle, policy, and request version"]
    I["Provision group/role/account at target"]
    J["Readback and verify effective access"]
    K{"Readback passed?"}
    L["Notify, audit, store grant & review/revoke schedule"]
    X["Reject / review / exception"]
    Y["Owner-assigned retry or remediation"]
    A --> B
    B --> C
    C -->|"No"| X
    C -->|"Yes"| D
    D --> E
    E -->|"Yes"| H
    E -->|"No"| F
    F --> G
    G -->|"No"| X
    G -->|"Yes"| H
    H --> I
    I --> J
    J --> K
    K -->|"Passed"| L
    K -->|"Failed"| Y
    Y --> J
```

The diagram illustrates the main flow. A single request may have multiple line items, multiple target systems, multiple approvals, or require **cancellation/review** at any point. Never retry infinitely or skip revalidation conditions.

### 7.1. Five Critical Checkpoints

1. **At submission:** Are identity, requested permission, and scope valid?
2. **Before approval:** Does the approver hold proper authority, and have SoD/risk changed?
3. **Before provisioning:** Are account/lifecycle/policy/expiry still compliant?
4. **After provisioning:** Does the target application actually reflect the approved group/role/permission?
5. **During active use:** Is access still needed, the account active, and the grant unexpired?

**Do not check only once at submission**, because between submission and provisioning the user may become a Mover, Leaver, or be locked due to an incident.

## 8. Access Request State Machine

| Illustrative State | Explanation |
|---|---|
| `DRAFT` | User is drafting |
| `SUBMITTED` | Request and version recorded |
| `VALIDATING` | Checking identity, target, eligibility, scope |
| `PENDING_APPROVAL` | Awaiting one or more decisions |
| `APPROVED` | All required approvals are valid |
| `REJECTED` | Not approved |
| `CANCELLED` | Canceled according to rules |
| `EXPIRED_BEFORE_FULFILLMENT` | Request/approval expired before provisioning |
| `PROVISIONING` | Executing on the target |
| `APPLIED_UNVERIFIED` | Target reported execution, not yet sufficiently verified |
| `GRANTED_VERIFIED` | Role/entitlement read back and effective conditions verified |
| `PARTIALLY_FULFILLED` | Subset of line items/systems completed |
| `REVOKE_PENDING` | Expired or eligibility lost |
| `REVOKED_VERIFIED` | Revocation verified within scope |
| `EXCEPTION_OPEN` | Error or uncertain state requiring an owner |
| `CLOSED` | Workflow completed and evidence stored |

These states represent an **illustrative internal workflow**, not standard attributes defined by SCIM/SAML/OIDC.

### 8.1. State Transition Flow

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> PENDING_APPROVAL: Needs human approver
    VALIDATING --> APPROVED: Auto-approve by policy
    VALIDATING --> REJECTED: Ineligible
    PENDING_APPROVAL --> APPROVED: Sufficient valid decisions
    PENDING_APPROVAL --> REJECTED: Denied
    PENDING_APPROVAL --> CANCELLED: Canceled
    APPROVED --> PROVISIONING: Revalidation PASS
    APPROVED --> EXPIRED_BEFORE_FULFILLMENT: Expired / lost eligibility
    PROVISIONING --> APPLIED_UNVERIFIED
    APPLIED_UNVERIFIED --> GRANTED_VERIFIED: Readback PASS
    APPLIED_UNVERIFIED --> EXCEPTION_OPEN: Error / unknown state
    EXCEPTION_OPEN --> GRANTED_VERIFIED: Remediation/readback PASS
    GRANTED_VERIFIED --> REVOKE_PENDING: Expiry, Mover, Leaver
    REVOKE_PENDING --> REVOKED_VERIFIED: Revoke/readback PASS
    REVOKED_VERIFIED --> CLOSED
    REJECTED --> CLOSED
    CANCELLED --> CLOSED
    EXPIRED_BEFORE_FULFILLMENT --> CLOSED
    CLOSED --> [*]
```

The system must handle **cancellation mid-provisioning** and late callbacks. An approval from an older request version must never legitimize entitlements/scopes altered in a newer version.

### 8.2. Approval Invalidated When Content Changes

Suppose an owner approves:

```text
Request v1:
    Role: ProjectReportReader
    Project: A
    End: Dec 15
    Approved: YES

User edits request to v2:
    Role: ProjectReportEditor
    Project: A + B
    End: Dec 31
```

Approval v1 must not be reused to provision v2. If edits affect **role, scope, beneficiary, tenant, privilege level, or duration**, re-evaluation and re-approval per policy are mandatory. Approvals can be bound to **`requestVersion` or an immutable request content hash**.

## 9. Designing Authorized Approvals

### 9.1. Approval Types

| Type | When Used | Caution |
|---|---|---|
| **Auto-approval** | Low privilege, clear eligibility, sufficient policy | Never bypass SoD/lifecycle |
| **Manager approval** | Confirms employee's business need | Manager is not by default the data owner |
| **Application owner approval** | Required to accept system role | Must understand entitlement impact |
| **Data owner approval** | Accessing sensitive datasets | Scope, purpose, expiry, and data handling |
| **Security/risk approval** | Exceptions, admin, SoD conflicts | Never turn exceptions into defaults |
| **Multi-stage approval** | Multiple independent responsibilities | Do not skip tiers once the first approver approves |
| **Dual control** | High privilege or very sensitive changes | Two decisions must be independent per policy |
| **Emergency approval** | Urgent incidents with dedicated procedures | TTL, alerting, auditing, post-review |

### 9.2. "Self-Approval" Is a Risk

If a request for `iam.role.assign` is created by a user who holds approval rights for that request type, **self-approval** and duty separation must be evaluated. Not every case where requester equals beneficiary is prohibited; the issue is **a requester self-approving sensitive access for themselves** without controls.

Policy may require the approver to **differ from beneficiary/requester**, sit outside a controlling chain, or require an additional tier. Exact conditions depend on risk and org structure.

### 9.3. Manager Chains Are Not Infallibly Reliable

Reporting lines can shift due to Mover events; approval routing built on stale snapshots can target the wrong person. Query manager/sponsor relationships from authoritative HR or governed delegation systems with timestamps and versions.

When an approver leaves or transfers teams, pending requests must be **re-routed** per policy. Never auto-assign an unauthorized approver merely to close a workflow quickly.

### 9.4. Delegated Approval

Approvers may delegate authority to someone else for a defined window. To stay secure:

- Specify delegated entitlement scope, tenant, and time window.
- Delegating principal must hold actual authority.
- Delegate cannot exceed the source's authority.
- SoD and self-approval prohibitions still apply.
- Audit both delegator and the acting decision-maker.

**Delegating approval authority does not mean transferring application access.** Those are two separate grant types.

## 10. Eligibility, SoD, and Risk Evaluation

### 10.1. Eligibility: Is the Beneficiary Qualified?

Checks may rely on:

- HRIS/contractor source shows active and within effective dates.
- Account is not disabled/suspended.
- Reliable identity proofing and correlation.
- Worker type, department, job function, location when genuinely needed.
- Active project assignment/sponsor.
- Valid tenant/organization.
- Role/entitlement permitted for that account type.
- Requested duration does not exceed contract end or policy.
- No security hold or higher-priority revocation decision.

**Do not trust a self-entered `department` attribute from the requester.** It can be used as a signal to verify, but authoritative sources must drive the decision.

### 10.2. SoD: Is the Permission Combination Dangerous?

For example, requesting `payment.approve` while holding `payment.create` can create an SoD conflict, particularly if a user can create and approve the same transaction.

A thorough check evaluates:

1. Direct role/permission assignments at the target.
2. Permissions inherited via nested groups/role hierarchies.
3. New permissions if the request is approved.
4. Whether overlapping scopes cause a conflict.
5. Static rules and transaction-level rules.
6. Approved exceptions, expiration, and monitoring controls.

Do not compare role names alone: a differently named role may carry the exact same conflicting permissions.

### 10.3. Risk When Requesting Sensitive Permissions

Requests for `data.export_all`, `secrets.read`, or `cloud.admin` may require:

- Business owner/risk owner approval.
- Rationale tied to a ticket/incident.
- Sufficiently strong MFA/step-up.
- Short duration and JIT.
- Specific resource scope.
- PAM/session recording where appropriate.
- No auto-provisioning when verification data is missing.
- Post-grant review and alerting.

An "urgent" request raises **processing priority**, not lower verification standards.

### 10.4. Distinguishing Data Failures From Rejections

If HRIS employment status cannot be retrieved or the target app returns an error, the result should be **REVIEW_REQUIRED/UNKNOWN**, not definitive proof of eligibility or ineligibility.

For high-risk privileges, missing data must never be turned into `APPROVED` or `GRANTED` simply to avoid disruption.

## 11. Access Expiration, JIT, and Renewal Requests

### 11.1. Principle of Validity Strictly Within Permitted Bounds

Timestamps should be stored with **timezone offsets or UTC**, with clear boundaries:

```text
validFrom <= trustedServerNow < validUntil
```

A request ending at `validUntil` must terminate at that exact timestamp if the system enforces **[from, until)**. Do not add "until end of day" when the approval specifies an exact minute.

### 11.2. Time Limits Across Multiple Sources

Suppose a contractor's contract ends on Dec 15, while the access request ends Dec 31. Policy should not grant access past the contract end date without an authorized decision.

```text
Desired grant must satisfy:
    request window
    approved window
    contract/employment eligibility
    assignment/project eligibility
    account lifecycle
    security hold / explicit revocation

Effective window is bounded by the earliest loss
of any mandatory condition.
```

`validUntil` is the **maximum bound per the request**, not a guarantee against early revocation.

### 11.3. Renewal Is a New Request or Re-Evaluated Version

Someone needing 7 more days can submit an `EXTEND` request. Considerations include:

- Reason for extension and remaining unfinished work.
- Whether permissions/scope changed.
- Total cumulative duration used.
- Current SoD, role, eligibility, and contract dates.
- Currently effective approvers/approval policy.
- Any compromise, Leaver, or revocation events.
- Maximum extension count limits and re-review requirements.

**Never resurrect a grant revoked due to compromise** merely by modifying an expiration date column in the database.

## 12. Request Flow Across the IdP/SSO/SCIM Ecosystem

```mermaid
sequenceDiagram
    actor U as Requester
    participant IGA as IGA / Request Portal
    participant HR as HRIS / Sponsor
    participant OWN as App/Data Owner
    participant IDP as IdP / Directory
    participant SCIM as SCIM / Target Connector
    participant APP as Application / Authorization
    participant AUD as Audit / Reconciliation

    U->>IGA: Request beneficiary, entitlement, scope, duration
    IGA->>HR: Check lifecycle, manager/sponsor, validity
    HR-->>IGA: Trusted source attributes
    IGA->>IGA: Eligibility, policy, SoD, and risk checks
    IGA->>OWN: Approval for exact entitlement/scope
    OWN-->>IGA: Approved/Rejected + decision evidence
    IGA->>IGA: Re-check requestVersion and latest lifecycle
    IGA->>IDP: Provision group/role where appropriate
    IGA->>SCIM: Provision User/Group/entitlement if supported
    SCIM-->>IGA: Target API result
    IGA->>APP: Read back actual role/permission and scope
    APP-->>IGA: Readback/effective access evidence
    IGA->>AUD: Grant, policy, approval, provisioning, and exceptions
    IGA-->>U: Notify actual outcome
```

### 12.1. What Do IdP and SSO Do?

The **IdP** manages authentication, credentials/MFA, and often group/application assignments. **SSO (SAML/OIDC)** transmits authentication outcomes and configured claims to applications.

A user signing in successfully via SSO **does not mean** a request for a specific app or dataset has been approved. Conversely, an approved request whose IdP account is not yet activated must still prevent unauthorized sign-in against lifecycle rules.

### 12.2. What Does SCIM Do?

**SCIM 2.0** primarily manages `User` and `Group` resources on target systems. It supports creating accounts, updating `User.active`, and adding/removing Group memberships. However:

- **SCIM does not standardize every permission and role across all SaaS apps.**
- Business roles may need mapping from Groups or separate APIs.
- SCIM `Group.members` does not automatically mean the app updated active sessions/tokens.
- HTTP 2xx from a SCIM connector does not prove correct effective access.
- Identity/account/group mappings must be verified per tenant.

### 12.3. RBAC and ABAC During Provisioning

A request may be approved for the RBAC **role** `ReportReader`. Yet when the user views data, ABAC or resource policies must still check:

- User/account is active.
- `report.read` permission is valid.
- Resource belongs to the approved project/tenant.
- Grant is unexpired.
- MFA/device/risk posture satisfies policy.
- No active holds or denies exist.

**Approving a request does not replace runtime authorization checks.**

## 13. Provisioning Entitlements After Approval

One approval can trigger several dependent actions:

1. Create or link the target account if permitted by policy.
2. Assign an application license if needed.
3. Add the account to a directory/IdP group.
4. Assign a role/permission directly via the application's API.
5. Update scope/tenant/project assignments.
6. Create an expiring grant and revocation schedule.
7. Notify entitlement readiness once readback passes.
8. Log evidence and exceptions if incomplete.

### 13.1. Example: Provisioning Membership via SCIM

When the target manages permissions via SCIM Groups and supports PATCH:

```http
PATCH /scim/v2/Groups/scim-group-410 HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        {"value": "scim-user-2048"}
      ]
    }
  ]
}
```

This is an **illustrative command**, not a guarantee all applications support it. `scim-user-2048` must be the User resource ID on the **target SCIM server**, not an HR ID or email. After updating, read back the Group, sync app permissions, and verify effective scope/roles.

### 13.2. If the App Does Not Support Scoping via SCIM

An application might only support global roles in SCIM or lack SCIM entirely. If a request was approved only for Project A, yet the API role grants **all projects**, it must not be treated as properly scoped fulfillment.

Enforce scope using app policy/ABAC or a narrower entitlement; if the approved boundary cannot be guaranteed, **reject, request re-approval, or govern as a controlled exception** rather than silently elevating access.

### 13.3. Requests With Multiple Line Items

Suppose Lan requests two permissions: `project.read` and `project.export`. Read is approved, export is denied. The workflow must record **per-line-item decisions**, never granting both just because they share a ticket.

Overall state can be `PARTIALLY_APPROVED` or `PARTIALLY_FULFILLED`. Notifications must state clearly which permissions were granted, which remain pending, and which were denied.

## 14. Readback: How Do We Know Access Was Provisioned Properly?

**Readback** is querying state back from the **target system** after provisioning to prove the outcome. For sensitive entitlements, a connector's 200/204 response alone is insufficient.

### 14.1. Verification Levels

| Level | Evidence |
|---|---|
| `REQUEST_APPROVED` | Owner/policy approved the request |
| `PROVISIONING_REQUESTED` | Connector dispatched the request |
| `TARGET_APPLIED` | Target API returned a processing status |
| `TARGET_STATE_VERIFIED` | Read back membership/role/scope |
| `EFFECTIVE_ACCESS_VERIFIED` | App/API enforces correctly in tested/observed scope |
| `SESSION_OR_TOKEN_UPDATED` | Session/token refreshed/updated as needed |
| `EXCEPTION_OPEN` | Insufficient evidence, assigned to an owner |

Not all applications expose the same runtime testing mechanisms. If a target lacks an effective-access readback API, **explicitly report the achieved assurance level** rather than marking unverified layers as verified.

### 14.2. Desired vs. Actual Comparison Table

| Approved Request | Actual at Target | Conclusion |
|---|---|---|
| `ProjectReportReader`, Project A, 14 days | Role + scope + expiry match | Can be marked verified within scope |
| Read Project A only | App assigned all projects | **Overprovisioned**; must fix/block |
| Export not allowed | App added `report.export` | **Excess permission** |
| Reader role | App returned 2xx but GET lacks role | `APPLIED_UNVERIFIED` or exception |
| Role in app | Old token/SSO lacks role yet | Grant applied, UX/runtime not yet converged |
| Canceled request | Connector still added group via late retry | **Stale fulfillment**; must revoke |
| Beneficiary is Leaver | App just got activated | **Severe lifecycle violation**; must block |

### 14.3. Do Not Verify Using Dangerous Live Operations

Never perform real financial transactions or download sensitive production data to "test" an entitlement. Use **read-only authorization checks**, test endpoints, dry-runs, sandboxes, or enforcement engine evidence where supported. Verification must not produce business side effects outside approved scope.

## 15. Change or Revoke Access Requests

Access requests are not limited to `GRANT`.

### 15.1. On-Demand Revocation

A manager may request removing Lan's project access when Lan leaves the project. This request must:

- Identify the exact beneficiary/account/entitlement.
- Verify the requester has authority to manage that permission.
- Understand which sources currently own the grant.
- Revoke the specific scope without deleting valid access from another source.
- Handle stale tokens/sessions if warranted by risk.
- Perform readback and audit the result.

**Revoking project-derived access does not always mean deleting the entire role**, if the same role remains validly granted by another source. Use grant provenance or effective assignment computation.

### 15.2. Scope Changes

Suppose a prior request covered `PROJECT-A` and the user moves to `PROJECT-B`. This scope change requires evaluation:

- Revoke `PROJECT-A` access if no longer needed.
- Grant `PROJECT-B` access after approval.
- Never replace with `ALL_PROJECTS`.
- Check app-local caching/roles.
- Record decisions and effective timestamps in both directions.

### 15.3. Canceling a Request Before Access Takes Effect

If a user cancels while pending approval, the workflow must prevent provisioning. If the connector has already dispatched a command, determine whether the target applied it and **compensate with a revocation operation** when needed.

Never assume marking `CANCELLED` in the portal automatically rolls back an in-flight provisioning job.

## 16. Access Requests in Joiner–Mover–Leaver

### 16.1. Joiner: Separating Birthright and Additional Access

A Joiner event may create an IdP account and baseline job-role access. Additional permissions—such as finance, customer data, or project access—may require separate requests.

Flow:

1. HR confirms the new hire, effective date, and manager.
2. IAM reconciles identity/account and proofing.
3. Grant birthright access per policy without individual tickets if standardized.
4. Access beyond birthright is requested via the catalog/approval flow.
5. Before the start date or before proofing is completed, prevent unauthorized access per policy.
6. Perform post-provisioning readback and record all grant sources.

### 16.2. Mover: Removing Old Access While Evaluating New Access

Example: Binh transfers from Sales → Finance:

```text
Before Mover:
    crm.read_sales
    sales.report.export

Requested new access:
    finance.invoice.read
    finance.report.read

No longer eligible:
    sales.report.export
    crm.read_sales (if no longer needed)
```

An access request for a Finance role **does not automatically revoke Sales access**. The Mover workflow must recompute desired state, handle old permissions, sessions/tokens, and SoD. In particular, if the user retains Sales export alongside Finance approval rights, accumulation risk must be assessed.

### 16.3. Leaver: In-Flight Requests Must Be Blocked

Once HR/contractor sources confirm an effective Leaver:

- Block pending or queued grant requests.
- Revoke existing grants, including those with future expiration dates.
- Disable IdP and app-local accounts per policy.
- Revoke sessions/tokens/API keys/credentials as applicable.
- Prevent late approval/provisioning callbacks from re-enabling the account.
- Log evidence and exceptions if immediate revocation fails.

**No approval takes precedence over an effective Leaver state** without a separate, valid identity reactivation process.

### 16.4. Rehire Does Not Restore Old Requests

A returning employee may reuse an old identity ID or retained account. Yet requests/roles/approvals from the prior employment must be re-evaluated against the new position, contract, and policy.

An `APPROVED` request saved from last year must not grant `production.admin` to a rehire merely because the account shares an email address.

### 16.5. Contractors and Guests

Contractors may involve:

- A contract with `effectiveEnd` managed by a contractor system.
- A sponsor responsible for validating requests.
- A B2B tenant or partner IdP.
- Project permissions strictly bounded by the contract window.

Contractor requests must adhere to **contract expiration and sponsor authority**. Successful partner federated login does not guarantee the user is still sponsored for internal app privileges.

## 17. Service Account and Workload Identity Requests

**Non-human identities (NHI)** such as CI/CD runners, bots, batch jobs, and microservices also require permissions. However, they should not be treated like human employees routed through identical manager approval screens.

### 17.1. Key Differences in Workload Requests

Workload requests typically need:

- Workload/service principal ID.
- Accountable owner team and sponsor.
- Environment and tenant.
- API audience/scope, resource, and actions.
- Business purpose/pipeline path.
- Credential mechanism (managed identity, workload federation, mTLS, etc.).
- Usage duration or deployment lifecycle.
- Risk assessment and approval from the service/API owner.

For example, `invoice-export-job` only needs `invoice.export_approved` on the approved dataset. Never grant `iam.role.assign` or `secrets.read_all` just to make a pipeline pass.

### 17.2. Do Not Tie Workload Credentials to Individual Employees

When the job creator leaves, reassign ownership, inspect secrets/certificates, permissions, and dependencies; do not blindly disable critical jobs if the team still has a valid mission. Conversely, never keep a Leaver's personal credentials as the workload's authentication mechanism.

### 17.3. Short-Lived Tokens Do Not Replace Entitlement Reviews

A workload can continuously fetch short-lived OAuth tokens. If the service principal's entitlements are overly broad or remain active after project completion, short token TTLs **do not eliminate overprivilege risk**. Requests and reviews must govern both roles/scopes and credential lifetimes.

## 18. Preventing Concurrency Errors, Duplicate Requests, and Late Events

### 18.1. Duplicate Requests

Users may double-click Submit or queues may redeliver messages. If workflows are not idempotent, the system can create multiple grants/approvals or unintended memberships.

Define a business uniqueness key such as:

```text
requestId
requestVersion
beneficiaryIdentityId
targetApplicationId
targetTenantId
entitlementId
resourceScope
effectiveWindow
```

Combining everything into a single database key is not always necessary, but **correlation and deduplication rules** are essential.

### 18.2. Late Approvals

Example:

```text
09:00  Request v1 for Project A submitted.
09:30  User cancels request.
10:00  Approver approves from a stale email notification.
10:01  Provisioning worker receives APPROVED callback.
```

Trusting the callback alone could provision canceled access. Verify **the request remains in an approvable state, matches the version, and meets current lifecycle** before transitioning state and before writing to the target.

### 18.3. Mover/Leaver Intervening Between Approval and Provisioning

```text
11:00  Manager approves Sales access.
11:10  HR emits effective Mover to Finance.
11:11  Sales request sits in provisioning queue.
11:12  Connector prepares to add user to Sales group.
```

Provisioning must re-evaluate eligibility, approval scope, and lifecycle immediately prior to writing. If Sales access is no longer valid, do not add the group merely because the 11:00 approval was once valid.

### 18.4. Stale Callbacks and Compare-and-Set

A job may act on request version 3 while the workflow has already moved to version 4 or `CANCELLED`. Guard **state transitions + versions** with transactions/optimistic locking and prevent stale callbacks from regressing state.

### 18.5. Orchestration Pseudocode

```text
function processApprovedAccessRequest(requestId):
    req = loadCurrentRequest(requestId)

    if req.status != APPROVED:
        return NO_OP_OR_REVIEW

    identity = resolveTrustedIdentity(req.beneficiaryIdentityId)
    target = resolveVerifiedTargetAccount(identity, req.target)

    if target is missingOrAmbiguous:
        return OPEN_CORRELATION_REVIEW

    lifecycle = loadLatestAuthoritativeLifecycle(identity)

    if not lifecycle.isEligibleAtCurrentTime:
        return CANCEL_AND_AUDIT("LIFECYCLE_NOT_ELIGIBLE")

    policy = loadCurrentApprovedEntitlementPolicy(req.entitlementId)

    if not approvalMatchesImmutableRequest(req):
        return REEVALUATE_APPROVAL

    if not policy.allows(identity, req.scope, req.validWindow):
        return DENY_OR_REVIEW_POLICY_CHANGE

    if wouldViolateSodOrRiskGuard(identity, req.entitlementId):
        return DENY_OR_ESCALATE

    if req.statusOrVersionChangedSinceLoad:
        return RESTART_WITH_FRESH_STATE

    applyProvisioningIdempotently(req, target)
    verifyTargetEntitlementAndScope(req, target)
    auditAndNotifyActualOutcome(req)
```

This is conceptual pseudocode, not production code. Real implementations require concurrency controls, secret management, retries, circuit breakers, readback, and connector least privilege.

### 18.6. Connector Timeouts Prove Neither Failure Nor Success

If a POST/PATCH reached the application before a connection timeout, the server may have applied it. Read back the target:

- If access matches desired state, update evidence.
- If access is absent, retry within bounds after checking latest state.
- If access has wrong scope, block/remediate and open an incident if needed.
- If target is unreadable, mark `UNKNOWN`, not granted.
- If request was canceled/Leaver, prioritize **revoking** any late-created access.

## 19. Access Enforcement and Token/Session Handling

### 19.1. Why Can't a New Role Be Used Immediately?

A role/group may be added while the user still gets 403 due to:

- IdP or cloud directory sync lag.
- Unfinished SCIM connector runs.
- Application caching roles for the current session.
- Older access tokens lacking new groups/permissions.
- Unupdated resource ABAC scope.
- Unactivated target account.
- Owner approving only partial permissions.

Distinguish **request success** from **the current session holding updated claims**. Reauthentication/refresh may be required per policy, without issuing fake tokens or tampering with client-side claims.

### 19.2. Revoked Permissions Remaining in Old Token Claims

Upon Mover or Leaver events, previously issued JWTs may still carry old roles until `exp`. If APIs trust token snapshots alone, residual access persists.

Mitigations can include:

- Risk-appropriate token TTLs.
- App-local session revocation.
- Introspection or denylists where supported.
- Authorization engines checking live effective permissions.
- Event-driven cache invalidation.
- MFA/step-up and scope verification on sensitive actions.

**No single generic SCIM or IdP group-removal command automatically revokes every token and session across all applications.** Measure the limits of each target.

## 20. Access Reviews and Post-Grant Recertification

An access request approved in the past may not remain valid indefinitely. Post-grant:

- Permissions must have an owner and rationale.
- Sensitive roles are reviewed periodically or by risk.
- Project completion ends project permissions.
- Mover events trigger re-evaluation of granted roles.
- Leaver events block access at the effective timestamp.
- Exception approvals must carry expiry.
- Grants may be revoked early under risk holds.

### 20.1. Multi-Source Permissions

A principal may receive the same role via **birthright**, an **approved request**, and a **project assignment**. When the approved request expires, the role may remain valid via another source; if no valid source remains, it must be revoked.

Organizations must track **grant provenance** so workflows know which source owns each assignment, avoiding blind deletions or lingering unjustified access.

### 20.2. Historical Approval Does Not Replace Periodic Review

An owner who approved access 6 months ago may have left, or the project may have closed. Access reviews should verify **whether the user still performs that job, still needs the access, and retains the right scope**, not just whether an old approval exists.

### 20.3. Evidence From the Target System

Reliable reviews require lists of actual observable roles, groups, permissions, or effective access in the application. Approved request logs in IGA **cannot reveal out-of-band manual grants**.

## 21. Auditing Access Requests

### 21.1. Questions an Audit Trail Must Answer

1. Who requested it and for whom?
2. Which account, tenant, and application did the request target?
3. What were the entitlement, scope, and start/end dates?
4. What was the business justification and ticket?
5. Which lifecycle/manager/sponsor sources were used?
6. Under which policy/version were eligibility and SoD evaluated?
7. Who approved/rejected, when, and with what authority?
8. Was the request altered after approval?
9. Which connector executed, and on which resource ID?
10. What did target readback show, and what effective runtime access was verified?
11. Does the request have open exceptions, retries, or uncertain states?
12. When was the grant revoked, and who verified revocation?
13. Were there excess permissions, orphan accounts, or valid tokens left after Leaver?

### 21.2. Audit Record Example

```json
{
  "eventType": "ACCESS_REQUEST_FULFILLMENT_VERIFIED",
  "requestId": "AR-2026-01482",
  "requestVersion": 1,
  "requesterIdentityId": "IDN-2048",
  "beneficiaryIdentityId": "IDN-2048",
  "targetApplicationId": "PROJECT_ANALYTICS",
  "targetTenantId": "corp-vn",
  "entitlementId": "ENT-PROJECT-REPORT-READER",
  "scopeReference": "PROJECT-A",
  "policyVersion": "project-report-v4",
  "approvedBy": "PROJECT-DATA-OWNER",
  "sourceLifecycleVersion": 52,
  "connectorState": "APPLIED",
  "targetRoleReadback": "VERIFIED",
  "effectiveAccessReview": "VERIFIED",
  "grantExpiry": "2026-12-15T02:00:00Z",
  "correlationId": "IGA-JOB-9201"
}
```

This is an **illustrative schema**, not a SCIM API response. Never write passwords, OTPs, access/refresh tokens, session cookies, private keys, or identity verification documents into general logs. Minimize and retain sensitive HR/resource data per policy.

### 21.3. Separating Three Timestamps

- **Decision time:** when the request was approved/rejected.
- **Provisioning time:** when target updates executed.
- **Effective/revocation time:** when access actually took effect or ceased.

Distinguishing these milestones supports SLA analysis and identifies who retains access during synchronization gaps.

## 22. Operational Metrics and Monitoring

| Metric | Purpose |
|---|---|
| **Request volume** | Number of requests by app, type, risk level |
| **Approval turnaround P50/P95** | Time from submission to decision |
| **Provisioning latency P50/P95** | Time from approved to successful readback |
| **End-to-end fulfillment latency** | Time until a valid user receives accurate access |
| **Auto-approval coverage** | Share of requests handled automatically by policy |
| **Rejection and cancellation rate** | Tracks unsuitable or canceled requests |
| **SoD conflict rate** | Frequency of permission conflicts |
| **Overprovisioning incident count** | Grants exceeding approved scope or permissions |
| **Unverified target grants** | Requests marked applied without readback |
| **Request retry/duplicate rate** | Quality of orchestration/connectors |
| **Orphan request/approval count** | Requests lacking owners or valid approvers |
| **Expired grant still active** | Expired access still permitted by the target |
| **Mover excess entitlement count** | Residual permissions from prior roles |
| **Leaver residual access count** | Accounts/tokens retaining access after Leaver |
| **Access review completion rate** | Share of reviews closed on time |
| **Exception age and SLA breach** | Duration discrepancies remain unresolved |
| **Approval override frequency** | Detects abuse of exception paths |

KPIs require clear **denominators, timestamp definitions, target scope, and verification levels**. A 100% approval rate is not necessarily healthy: approvers may be rubber-stamping every request.

### 22.1. Alerts Worth Watching

- A user self-approving administrative access.
- Bulk `admin` requests coming from the same requester.
- Permissions added on a target without a valid request/approval.
- Provisioning completing for a canceled request.
- Mover/Leaver receiving grants from stale queued jobs.
- Target scope broader than what the owner approved.
- Auto-approval applied to high-risk entitlements against policy.
- Persistent connector 401/403/429/5xx errors causing backlogs.
- Expired roles still showing effective access.
- An already-Leaver approver generating seemingly valid `APPROVED` callbacks.
- Repeated extensions for the same account/entitlement to sustain standing privilege.

## 23. Common Design Flaws and Mitigations

| Flaw | Consequence | Mitigation |
|---|---|---|
| Free-text role entry without a catalog | Wrong grants or unclear effects | Entitlement catalog with IDs/owners |
| Requesting "all permissions" | Violates least privilege | Enforce explicit scope/action/time |
| Unauthorized approvers | Governance bypass | Route approvals by owner and policy |
| Missing SoD checks | Users accumulate conflicting privileges | Compute effective roles/permissions |
| Editing content post-approval | Privilege escalation | Immutable/versioned approvals |
| Mapping accounts by email | Locking/granting to the wrong person | Stable IDs and tenant correlation |
| Skipping lifecycle re-check at provision | Re-granting to Movers/Leavers | Fresh source/version guards |
| Checking only HTTP 2xx | False success reporting | Readback + effective access verification |
| Missing grant expiration | Indefinite permissions | Default durations and auto-revocation |
| Removing groups without token cleanup | Residual access | Session/token/runtime controls |
| Letting requests pass self-approver via API | Unauthorized self-approval | SoD and independent approvals |
| Not separating requester and beneficiary | Misassigned third-party access | Record and validate delegation |
| Failing to inventory app-local direct grants | Unmanaged access | Reconciliation and reviews |
| Failed jobs self-reporting completion | Unresolved discrepancies | Exception owners, SLAs, retries |
| Denying one item yet granting whole bundle | Overprovisioning | Per-item decisions and execution |

## 24. Testing the Access Request Process

### 24.1. Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Active user requests fitting role, owner approves | Accurate target provisioning, readback, and audit |
| Request exceeds job scope | Rejected or routed per policy |
| User self-approves admin role | Blocked when policy forbids self-approval |
| HR status unavailable | No auto-grant; review/exception |
| Request missing tenant/beneficiary mapping | Prevents mis-provisioning |
| Permission already held from another valid source | No redundant duplicate grants; clear provenance |
| User alters scope after approval | Forces re-review/re-approval |
| Bundle with one approved, one denied item | Only approved item is provisioned |
| Request canceled while connector runs | Prevents unauthorized active access |
| Approval arrives from stale request version | Rejected |
| Joiner prior to start date | Access not usable early |
| Mover loses eligibility between approval and provision | Old access not granted |
| Leaver takes effect while ticket is pending | Canceled/blocked and account handled |
| Connector timeout after PATCH | Readback, bounded retry, no blind success |
| Target API returns 2xx with broader scope than approved | Not marked `GRANTED_VERIFIED` |
| App token lacks new role yet | Distinguishes provisioning from session refresh |
| Permission expired yet app session remains | Runtime deny/revoke, open exception if needed |
| Contractor contract ends before grant end | Blocked prior to grant end |
| Workload requests unsuitable human role | Denied or routed to dedicated policy |
| Multi-tenant target shares email | Mapped via stable target account/tenant |
| Approver became a Leaver | Re-routed; stale callbacks rejected |
| Rehire request relies on old approval | Forces current policy evaluation |

### 24.2. Time-Boundary Testing

Test start timestamps, end timestamps, timezones, business calendars, delayed HR events, clock skew, grant extensions, and request version changes during callback arrival.

### 24.3. Testing Authorization on the Portal Itself

The **access request portal** itself requires authorization controls:

- Requesters cannot modify unauthorized requests belonging to others.
- Approvers cannot approve entitlements outside their portfolio.
- Beneficiaries cannot alter approved roles/scopes.
- Reviewers cannot impersonate business owners.
- Connector credentials must not leak in APIs/logs.
- Auditors can view evidence without silently granting access.
- Tenant A cannot query or mutate Tenant B's requests.
- Idempotency tokens cannot replay a revoked grant.

Test both **frontend UI** and **backend APIs**, as hiding buttons in the UI does not prevent direct API requests.

## 25. Practical Scenario: Approved Request Provisioned With Wrong Scope

**Context:** An enterprise uses HRIS, IGA, IdP SSO, SCIM, and a data analytics app. Employee Minh works on Project A and needs to read Project A reports for 14 days. Minh submits a request for `ENT-PROJECT-REPORT-READER` with scope `PROJECT-A`. The manager agrees, though actual access also requires data owner approval.

The following events occur:

- 09:00: Minh submits request version 1.
- 09:10: Manager approves the business need.
- 09:20: Minh edits the scope from `PROJECT-A` to `ALL_PROJECTS`.
- 09:30: A callback from the data owner's stale review screen records `APPROVED`.
- 09:40: SCIM connector adds Minh to Group `report-readers` on the target.
- 09:45: The app maps this Group to a role granting read access to all projects.
- 10:00: HR updates a Mover event; Minh is no longer on Project A.
- 10:10: Old SSO token still carries the `report-readers` group.
- 10:15: IGA marks the request `COMPLETED` because the connector returned 204.

### 25.1. Questions

1. Which scope was approved in request version 1?
2. Can Minh's 09:20 scope edit inherit v1 approval?
3. What must be verified before accepting the data owner callback at 09:30?
4. Did SCIM group membership guarantee Project A scope?
5. Why is a 204 from the connector insufficient to conclude completion?
6. How does the 10:00 Mover event affect Minh's access?
7. What risk can the 10:10 token containing the old group cause?
8. What audit records and exceptions should exist?
9. Can this be solved by giving an app role reading all projects and reminding the user to "only view A"?
10. If Minh genuinely needs Project B access after Mover, what should the process do?

### 25.2. Solution Approach

**Step 1 — Check request/approval version.** Manager and data owner must approve the exact **role, beneficiary, resource scope, duration, and `requestVersion`**. A callback from v1 cannot approve v2 with scope `ALL_PROJECTS`. The workflow must hold v2 for re-evaluation or reject per policy.

**Step 2 — SoD and eligibility.** Before provisioning, verify identity/account, owner approval, role/project eligibility, risk, and latest HR changes. Broadening scope may elevate risk and alter required approvers.

**Step 3 — Check target mapping.** Group `report-readers` actually maps to all projects, exceeding the request for A alone. IAM must not mark the scope as valid. Select a narrower group/role or enforce ABAC resource scoping. If the app cannot enforce the boundary, reject/re-evaluate access per policy.

**Step 4 — Handle Mover.** After 10:00, Project A eligibility may cease. IAM must remove invalid grants and evaluate new access for Project B if needed. An old approval never grants access to a different project.

**Step 5 — Tokens and sessions.** Group claims in old tokens may persist; assess how the app checks permissions at runtime, invalidate sessions/tokens, or shorten residual windows per policy.

**Step 6 — Audit and readback.** Log v1/v2 requests, who approved each version, policy checks, actual Groups/roles, scope mismatch, Mover event, token handling, and exceptions. Close only once effective permissions match or excess access is removed.

### 25.3. True/False Questions

1. "An access request is a request to change permissions, not proof that access has been granted."
2. "Once someone signs in via SSO, all their access requests are automatically eligible."
3. "An approver may approve one role/scope, and an old callback must not grant a broader scope."
4. "Birthright permissions can be granted automatically when lifecycle sources and policies qualify."
5. "Self-service means self-approval for all entitlements."
6. "Requester and beneficiary must always be the same person."
7. "An entitlement catalog should include owner, target mapping, risk, and scope."
8. "SCIM `Group.members` automatically standardizes all business permissions and resource scopes."
9. "HTTP 2xx from a connector proves all app sessions hold the right permissions."
10. "SoD must evaluate effective permissions, not just direct roles."
11. "During Mover, adding new permissions without removing old ones can cause privilege accumulation."
12. "During Leaver, a pending approved request should still be provisioned because the owner approved it."
13. "Time-bound requests should be reviewed/removed when underlying conditions lapse early."
14. "Request versions or content hashes help prevent post-approval scope modifications."
15. "Identity–account correlation should use stable IDs and tenants rather than email alone."
16. "Duplicate permissions coming from multiple valid sources require storing provenance."
17. "Upon a connector timeout, actual state must be reconciled before drawing conclusions."
18. "A valid JWT may retain a role removed after a Mover event."
19. "Service accounts can request permissions but need appropriate sponsors/owners and lifecycles."
20. "Readback only requires checking the approved ticket in IGA."
21. "A multi-item request can be partially approved/provisioned."
22. "Approving privileged access may require JIT, MFA, and dual control based on risk."

**Answers:** 1 True; 2 False; 3 True; 4 True; 5 False; 6 False; 7 True; 8 False; 9 False; 10 True; 11 True; 12 False; 13 True; 14 True; 15 True; 16 True; 17 True; 18 True; 19 True; 20 False; 21 True; 22 True.

## 26. Key Principles to Remember

1. **An access request is a controlled workflow proposing an access change**, not synonymous with approval, provisioning, or effective access.
2. **Accurately identify requester, beneficiary, account, and tenant**, using stable IDs and evidence-backed correlation.
3. **The entitlement catalog must define permissions, scope, owners, risk, approvals, expiry, and target mappings** so users request accurately.
4. **Least privilege and SoD must be checked before approval/provisioning**, not only in the UI form.
5. **Approvals bind to specific content/versions**; changing roles, resource scopes, beneficiaries, or durations requires re-approval.
6. **Self-service is not self-approval**; approvers must hold authority and satisfy separation of duties.
7. **Birthright, additional requests, JIT/PAM, and workload access have different sources/flows**, requiring tailored controls yet consistent governance.
8. **IdP/SSO authenticates, SCIM provisions Users/Groups, RBAC/ABAC decides authorization**—do not conflate layers.
9. **Joiner grants eligible access; Mover grants new and removes old; Leaver blocks requests/paths violating current state.**
10. **Never trust HTTP 2xx in place of readback**; verify target access, scope, and runtime status within observable boundaries.
11. **Time-bound access needs auto-revocation, review, and grant provenance** to avoid privilege accumulation or deleting valid access.
12. **Event versions, idempotency, and concurrency guards** stop stale requests/approvals from provisioning after cancellation or Leaver events.
13. **Audits must link request → approval → provision → effective access → revoke**, separating per-layer outcomes and exceptions.
14. **Close only once policy verification criteria are met**—never embellish metrics by flipping failed connector states to complete.

An effective **Access Request** workflow ensures those who need access receive the right permissions, for the right purpose, within the right scope, and at the right time without losing governance. When integrated with the **Joiner–Mover–Leaver Identity Lifecycle**, HRIS, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, PAM, and auditing, access requests enforce **least privilege** and reduce **residual access** across the entire ecosystem.
