# ABAC Decisions in IAM Identity Lifecycle Management

## Learning Objectives

After completing this lesson, learners can:

1. Explain that an **ABAC decision** is an access authorization decision based on trusted attributes of **subject, resource, action, and environment**.
2. Distinguish **authentication**, **authorization decision**, and **policy enforcement**; point out the roles of **PEP, PDP, PIP, and PAP**.
3. Construct decision requests and policies considering **Joiner–Mover–Leaver (JML)** state, tenant, access purpose, permissions, authentication level, and resource conditions.
4. Interpret outcomes such as **Permit, Deny, NotApplicable, Indeterminate** in the context of a policy engine supporting them; understand why only a **valid Permit** may execute.
5. Handle **missing, wrong-source, expired, inconsistent attributes**, policy conflicts, decision obligations, and **fail closed** behavior.
6. Combine **RBAC, directory groups, IdP/SSO, SCIM, and ABAC** without blindly trusting token claims or long-cached roles.
7. Design safe enforcement across APIs, services, databases, and automated tasks, preventing IDOR/BOLA, TOCTOU, cross-tenant breaches, and server-side check bypasses.
8. Reconcile, test, and audit decisions to detect **residual access** after Mover, Leaver, or security incidents.

## 1. What Is an ABAC Decision?

**Attribute-Based Access Control (ABAC)** is an access control model in which decisions to allow or deny an action are evaluated from **attributes and policies** rather than solely checking a fixed role.

A typical request carries four information groups:

- **Subject:** who or which principal is requesting? E.g., identity/account ID, user type, department, lifecycle state, authentication level.
- **Action:** what operation is intended? E.g., read, create, approve, export, edit permissions.
- **Resource:** which object is affected? E.g., an invoice, an HR file, a deployment, an API.
- **Environment:** what is the current context? E.g., timestamp, access channel, device posture, risk level, production environment.

An **ABAC decision** is the result returned after the policy engine evaluates those attributes against active rules. Decisions may be represented simply as **ALLOW/DENY**, or by a richer model such as **Permit/Deny/NotApplicable/Indeterminate** depending on the engine and policy standard deployed.

Example: employee An holds the `InvoiceApprover` role and is allowed to approve invoices. However, invoice 52 was created by An herself. SoD policy states the invoice creator cannot self-approve. The decision must be **Deny** even though An's account signed in via IdP and owns the approver role.

### 1.1. A Structured Decision

Conceptually represented as:

```text
Decision = Evaluate(
    SubjectAttributes,
    ResourceAttributes,
    ActionAttributes,
    EnvironmentAttributes,
    ApplicablePolicies
)

If all active allowing conditions pass
and no corresponding blocking constraint holds:
    Decision = Permit
Otherwise:
    Decision = Deny / NotApplicable / Indeterminate
    depending on engine semantics and policy set
```

This is a mental model, **not a standard algorithm usable as-is**. Clearly define which policies apply, missing-data handling, and multi-policy combining rules.

### 1.2. Authentication Is Not Authorization

| Question | Primary Control | Example |
|---|---|---|
| Who is requesting? | Identity correlation, authentication | Token issued by trusted IdP to An |
| Is the authentication method strong enough? | MFA, passkey, reauthentication | Recent MFA for money transfer order |
| Is the account still valid? | Identity lifecycle, account status | An has not Leavered or been suspended |
| Has permission for the operation? | RBAC/permission, ABAC policy | An holds `invoice.approve` |
| May act on this specific resource? | Resource ownership/scope policy | Invoice belongs to branch An may approve |
| Is the context appropriate? | Environment/risk policy | Within time limits, device meets posture |
| Is the request actually executed? | Policy Enforcement Point (PEP) | Backend invokes business logic only after Permit |

**A validly signed token does not prove every permission remains valid.** The token may have been issued before the user changed roles, had their account disabled, or before resource attributes changed.

## 2. Decision-Making Architecture: PAP, PIP, PDP, PEP

In an ABAC model, logical components can be separated into:

| Component | Full Name | Responsibility |
|---|---|---|
| **PAP** | Policy Administration Point | Authors, approves, versions, and distributes policies |
| **PIP** | Policy Information Point | Supplies attributes from authoritative or trusted sources |
| **PDP** | Policy Decision Point | Evaluates policies over request context, returns result |
| **PEP** | Policy Enforcement Point | Blocks/allows real operations per decision and handles mandatory obligations |

Additional layers may manage request context, policy repositories, attribute resolvers, auditing, and monitoring. Deployment architectures can use in-service libraries, centralized authorization services, or hybrid models.

```mermaid
flowchart LR
    U["Subject / Client"]
    PEP["PEP / API Gateway / Service"]
    PDP["PDP / Policy Decision"]
    PIP["PIP / Attribute Sources"]
    PAP["PAP / Policy Governance"]
    HR["HRIS / Contractor Source"]
    IAM["IAM / IGA / IdP"]
    DB["Resource Database"]
    APP["Business Operation"]
    AUD["Audit / Decision Logs"]

    U -->|"Request"| PEP
    PEP -->|"Decision request"| PDP
    PDP -->|"Attribute queries"| PIP
    PIP --> HR
    PIP --> IAM
    PIP --> DB
    PAP -->|"Approved policies"| PDP
    PDP -->|"Decision + obligations"| PEP
    PEP -->|"Permit + obligations satisfied"| APP
    PEP -->|"Enforcement outcome"| AUD
    PDP -->|"Decision metadata"| AUD
```

### 2.1. The PEP Must Not Turn Indeterminate into Permit

The PEP is the final enforcement gate on the access path. Without a **valid Permit** under the policy model, the PEP must not allow access simply because:

- The PDP timed out.
- The PIP returned an error or omitted data.
- No policy was found.
- The token has not expired.
- The application wants to avoid disrupting users.
- The frontend hid or showed the action button.

For sensitive systems, common safe behavior is **deny by default/fail closed** when a reliable decision cannot be made. If the organization has an incident fallback policy or read-only mode, that behavior must be explicitly designed and tested—not falling back to “Allow all.”

### 2.2. Decision and Enforcement Are Not One and the Same

The PDP may return `Permit` for a resource under policy yet does not directly execute database queries or approve transactions. The PEP must:

1. Identify the exact principal and requested action.
2. Fetch the real resource; never trust client-supplied attributes.
3. Send appropriate context to the PDP.
4. Check the decision and all mandatory obligations.
5. Execute or deny in the backend.
6. Record evidence of the enforcement outcome, not only the theoretical decision.

If any direct call path bypasses the PEP, **the PDP's decisions cannot protect that path**.

## 3. Four Attribute Groups in an ABAC Decision

### 3.1. Subject Attributes

Subject attributes can include:

| Attribute | Illustrative Trusted Source | Purpose |
|---|---|---|
| `identityId` | Identity registry / IAM | Links stably to a person or workload |
| `accountId` | IdP or target application | Identifies the specific target account in use |
| `lifecycleState` | HRIS/contractor source via IAM | Blocks access on Leaver/suspension |
| `department` | Governed HRIS | Filters eligibility or permission scope |
| `employmentType` | HRIS/contractor system | Distinguishes employee, contractor, guest |
| `approvedRoles` | IGA/role registry | Checks approved roles/permissions |
| `allowedTenantIds` | IAM/app authorization | Constrains environment/tenant |
| `authnAssurance` | Verified IdP | Determines authentication level |
| `authTime` | Trusted authentication event | Evaluates freshness when needed |
| `riskState` | Security/risk engine | Adds anomalous-behavior controls |

Use only attributes established by authoritative sources or verified via appropriate mechanisms. For instance, `department=Finance` sent by the client in a JSON body is not proof the user belongs to Finance.

### 3.2. Resource Attributes

A resource can carry:

- `resourceId` and `resourceType`.
- `tenantId` or owning organization.
- `ownerIdentityId`.
- `branchId`, `projectId`, or business scope.
- `classification`: public, internal, confidential, restricted.
- `status`: draft, submitted, approved, archived.
- `createdByIdentityId` to evaluate SoD.
- `dataRetentionState` or legal hold flag where relevant to policy.

Trusted sources are normally the **resource's owning database or service**, not fields filled in by the requesting user.

### 3.3. Action Attributes

Actions can be permission names such as:

```text
employee.profile.read
invoice.create
invoice.approve
invoice.export
payment.execute
role.assign
policy.update
deployment.release
```

An HTTP request should not be inferred into permissions solely from its method. For example, `POST /invoices/{id}/approve` differs in impact from `POST /invoices/{id}/comment`, even though both use POST. Actions must map to specific business capabilities and enforcement points.

### 3.4. Environment Attributes

Context can include:

- Server-side timestamp.
- Production/staging environment and request origin.
- Device posture from a trusted device management system.
- Login risk level.
- Regional or network policies where appropriate basis exists.
- Official incident/maintenance status.
- Authentication freshness of the action.
- Time conditions of a temporary grant or work schedule.

**IP addresses or locations are not strong enough proof of identity.** They are contextual signals that can be altered or unreliable depending on networks, proxies, and collection methods.

## 4. Attribute Sources, Trustworthiness, and Freshness

An ABAC decision is trustworthy only when **attributes come from the right sources and remain valid**. A well-written policy fed bad attributes can yield dangerous decisions.

### 4.1. Attribute Ownership Table

| Attribute | Owner | Accountability on Drift |
|---|---|---|
| Employment status | HR / contractor owner | Fix source and emit valid lifecycle event |
| Account enabled/disabled | IdP/app owner | Update and read back at target |
| Role/entitlement | IGA and application owner | Approval, provisioning, access review |
| Tenant/resource owner | Application database owner | Ensure accurate resource data |
| Device posture | MDM/EDR owner | Assess device and validity |
| Authn assurance/time | IdP/authentication service | Issue accurate, verifiable claims |
| ABAC policy | Policy owner/PAP | Approve, version, test, roll back |
| Session/token state | Issuer/application | Revocation/expiry and runtime evidence |

If an employee Leaver is effective yet a cache still holds `lifecycleState=ACTIVE` from the morning, the PDP can decide wrongly without **freshness rules or invalidation**.

### 4.2. Distinguishing Missing, Unknown, and False

In ABAC decisions, `false` can be a valid value, whereas `unknown` means **insufficient evidence**.

Example:

```text
subject.accountEnabled = false
    → Known for certain the account is disabled.

subject.accountEnabled = unknown
    → Could not retrieve account state.

subject.accountEnabled = true
    → Evidence shows account is enabled per source/time.
```

Never treat `unknown` as `true` to avoid disrupting users. For high-risk policies, failing to prove an active account must result in **not permitting** or handling under a defined Indeterminate state.

### 4.3. Attribute Freshness

Freshness can be measured from update time and observation time:

```text
attribute.value = ACTIVE
attribute.source = IAM_IDENTITY_REGISTRY
attribute.observedAt = 2026-12-01T08:00:00Z
evaluationAt = 2026-12-01T11:00:00Z

attributeAge = 3 hours
```

If policy accepts lifecycle data only within a short window, the PDP must refresh from a suitable source or deny when unverifiable.

There is no single data-age threshold across all attributes. For instance, branch lists might change daily, whereas account compromise/Leaver demands much faster response. **Freshness must match decision sensitivity** and ensure real updates.

## 5. Building an ABAC Decision Request

Suppose employee An wants to approve invoice `INV-105`. The app authenticates An via IdP, then constructs context for the PDP.

An **illustrative internal** request, not the standard format of every PDP:

```json
{
  "requestId": "AUTHZ-REQ-10021",
  "subject": {
    "identityId": "IDN-2048",
    "accountId": "APP-U-742",
    "lifecycleState": "ACTIVE",
    "roles": ["InvoiceApprover"],
    "allowedBranchIds": ["BR-A"],
    "authentication": {
      "assurance": "STRONG_MFA",
      "authTime": "2026-12-01T09:55:00Z"
    }
  },
  "action": {
    "id": "invoice.approve"
  },
  "resource": {
    "id": "INV-105",
    "type": "Invoice",
    "tenantId": "TENANT-VN",
    "branchId": "BR-A",
    "createdByIdentityId": "IDN-3001",
    "status": "SUBMITTED"
  },
  "environment": {
    "serverTime": "2026-12-01T10:00:00Z",
    "requestChannel": "WEB",
    "riskClass": "NORMAL"
  }
}
```

In practice, **the client must never supply and dictate `lifecycleState`, `roles`, `allowedBranchIds`, or `resource.branchId`**. The backend/attribute resolver derives them from verified tokens, IGA, HR sources, or ownership-backed databases.

### 5.1. Example PDP Response

```json
{
  "requestId": "AUTHZ-REQ-10021",
  "decision": "Permit",
  "policyId": "invoice-approval-v4",
  "policyVersion": "4.2",
  "evaluatedAt": "2026-12-01T10:00:00Z",
  "obligations": [
    {
      "id": "audit.invoice-approval",
      "required": true
    }
  ],
  "reasonCodes": [
    "ACCOUNT_ACTIVE",
    "ROLE_MATCH",
    "BRANCH_MATCH",
    "SEPARATE_CREATOR",
    "AUTHN_FRESH_ENOUGH"
  ]
}
```

This is only an example of an **internal PDP–PEP contract**. An XACML-standardized PDP uses a different response structure; an embedded policy engine may return only a boolean.

The PEP executes only when:

- Decision is `Permit` under a valid policy.
- Mandatory obligations are satisfied.
- Principal/resource/action match the decided request.
- No context change causes serious TOCTOU before commit.
- Business preconditions and resource-level authorization still hold.

## 6. A Realistic ABAC Decision Rule

Suppose a user wants `invoice.approve`. Approved business conditions:

1. Identity remains active; account is enabled.
2. Holds `InvoiceApprover` role or approved matching permission.
3. Invoice belongs to a tenant and branch the user is allowed to manage.
4. Invoice has `SUBMITTED` status.
5. Approver is not the invoice creator.
6. Authentication satisfies assurance and freshness requirements.
7. No risk signal or mandatory hold forbids access.

```text
permitApproveInvoice(subject, action, resource, environment) =
    subject.lifecycleState == ACTIVE
    AND subject.accountState == ENABLED
    AND subject.permissions CONTAINS invoice.approve
    AND action == invoice.approve
    AND resource.tenantId IN subject.allowedTenantIds
    AND resource.branchId IN subject.allowedBranchIds
    AND resource.status == SUBMITTED
    AND resource.createdByIdentityId != subject.identityId
    AND environment.authnAssurance >= REQUIRED_ASSURANCE
    AND environment.authnAge <= MAX_AUTH_AGE
    AND environment.securityHold == false
```

**Pseudocode is not a standard policy language.** Precisely define how assurance levels compare, how time is read, and how `unknown` attributes are handled. A system must not allow access simply because several conditions are `true` while critical attributes remain unverified.

### 6.1. Example Matrix

| Scenario | Desired Outcome | Reason |
|---|---|---|
| Active account, right role, invoice in right branch | Permit if all other conditions pass | Satisfies policy |
| Account Leavered | Deny | Lifecycle no longer valid |
| Right role, invoice in different tenant | Deny | Blocks cross-tenant access |
| Right role, invoice created by self | Deny | SoD |
| Resource already approved | Deny | Cannot re-approve per business rules |
| MFA too old | Do not Permit; require step-up via approved flow | Authentication freshness |
| Unable to query branchId | Indeterminate or non-Permit per engine model | Missing decision data |
| No matching policy | NotApplicable or non-Permit per engine evaluation | No basis to grant access |
| IdP token unexpired yet account disabled | Deny | Current account state takes precedence |
| Device posture flagged compromised | Deny/hold per policy | Risk guard |

Do not conflate the **final HTTP status code** with PDP status; for instance, the PEP can turn Deny into 403, re-authentication requirements into 401/redirect, or return an appropriate service error when the PDP is unavailable.

## 7. Permit, Deny, NotApplicable, and Indeterminate

Some policy languages/engines, notably **XACML**, represent decisions across four logical types:

- **Permit:** policy allows under applicable conditions and combining algorithm.
- **Deny:** policy denies under applicable conditions and combining algorithm.
- **NotApplicable:** policy or rule does not apply to the request, not an allowance.
- **Indeterminate:** unable to evaluate reliably due to error or missing information; some specs distinguish further sub-variants of Indeterminate.

**This is the interpretation of a rich decision system, not a rule that all ABAC engines must return these exact four strings.** For example, a service might normalize internal outputs to `ALLOW`, `DENY`, and `ERROR`.

### 7.1. NotApplicable Does Not Mean “Allow by Default”

If a policy governs only invoices yet the request is `payroll.export`, that policy may return `NotApplicable`. That does not grant payroll export rights. Another policy may apply, or the top-level PEP must deny whenever **no valid Permit exists**.

### 7.2. Indeterminate Should Not Turn into Permit

If the PDP cannot read An's Leaver status, it does not know whether An remains eligible. For a financial approval operation, the safe outcome is **do not execute** until evidence or an approved fallback exists.

An error from a PIP timeout should be logged differently from **Deny due to policy violation** so operations can fix the right problem, yet neither **opens access**.

### 7.3. Distinguishing Business Denial from Technical Failure

| Situation | Possible PDP Result | PEP Reaction |
|---|---|---|
| User lacks permission | Deny | Reject; may return 403 |
| Wrong tenant | Deny | Reject and avoid leaking cross-tenant info |
| No applicable policy | NotApplicable | Reject under system default-deny |
| PIP timed out | Indeterminate | Do not execute, alert/investigate |
| Invalid policy config | Indeterminate or deployment error | Halt rollout, roll back, or fail closed |
| Permitted yet mandatory audit obligation failed | Permit with unmet obligation | PEP must not treat action as completed |
| Stronger MFA needed | Not Permitted under current policy | Initiate proper step-up flow; recheck afterward |

A model may decide `Deny` instead of `Indeterminate` on missing attributes if policy explicitly says “missing means deny.” What matters is **deterministic semantics, auditability, and never opening unintended permissions**.

## 8. Combining Multiple Policies (Policy Combining)

In real systems, a request can be subject to multiple rules:

- Org-wide policy: account must be active.
- Application policy: requires `invoice.approve`.
- Tenant policy: stay within tenant bounds.
- Resource policy: creator cannot self-approve.
- Risk policy: requires strong and recent MFA.
- Exception policy: JIT grant still active.

### 8.1. Why Do Order and Combining Algorithms Matter?

If one policy returns Permit because the account holds a role, while another Denies because the user is a Leaver, the system needs explicit rules ensuring **Deny/guards** apply as intended.

Some policy models support algorithms such as:

| Combining Type | Idea | Caution |
|---|---|---|
| **Deny-overrides** | Denials can take precedence per specific semantics | Must account for Indeterminate per spec, not just a naive OR |
| **Permit-overrides** | Permits can take precedence per specific semantics | Unsuitable if expecting lifecycle denies to always hold |
| **First-applicable** | Uses the first matching rule/policy | Rule ordering becomes a security factor |
| **Only-one-applicable** | Decides only when exactly one policy applies per matching semantics | Requires policy-scope management to avoid ambiguity |
| **Custom combining** | Organization-built custom logic | Must be reviewed, tested, versioned, and proven safe |

These algorithm names are used in specific engines/standards; **never assume every tool handles errors and conflicts identically**.

### 8.2. Separating Unbypassable Guards

An easily governed architecture may require **mandatory guards** before evaluating business permissions:

```text
Mandatory guards:
    identity lifecycle must be active
    target account must be enabled
    tenant binding must be valid
    credential/session must be valid
    risk hold must not forbid access

Business authorization:
    permission matches action
    resource scope matches
    SoD and business state permit
    authentication assurance sufficient

Permit only when:
    all mandatory guards PASS
    and business authorization PASS
```

This is an illustrative policy organization pattern; not every ABAC engine implements two-tier guards as shown. If exceptions exist, exceptions **should not automatically bypass Leaver lifecycle denies** unless an authoritative reactivation workflow exists.

### 8.3. Avoiding Policy Shadowing

An overly broad rule like `Permit action == "invoice.*"` can shadow detailed rules for `invoice.approve` under an unsuitable combining algorithm. When adding new policies, run regression tests on existing requests and edge cases, especially requests where one policy Permits while another Denies.

## 9. Obligations, Advice, and How the PEP Enforces Them

In some policy frameworks, the PDP can return **obligations** (requirements that must be fulfilled when enforcing a decision) and **advice** (non-mandatory guidance per engine semantics).

Examples:

- Write immutable audit for approval operations.
- Mask sensitive data before returning results.
- Mandate step-up via a defined mechanism.
- Tag the decision for monitoring systems.
- Limit the number of exportable records.

**A Permit decision accompanied by an unfulfilled mandatory obligation is never grounds to skip that obligation and proceed.**

### 9.1. Distinguishing Enforceable Obligations from Advisory Hints

| Result from PDP | What PEP Must Handle |
|---|---|
| Permit, no obligations | Check preconditions and execute |
| Permit, obligation “audit before commit” | Write audit per contract or do not commit |
| Permit, obligation “mask PII fields” | Perform safe masking before responding |
| Permit, advice “show notice” | Display notice if appropriate, never replacing guards |
| Deny with reason code | Reject, log appropriately |
| Indeterminate | Do not execute, report error/alert |
| Permit yet PEP does not understand mandatory obligation | Do not execute or handle per approved error rules |

Mandatory force and execution order depend on the **PDP–PEP contract**. For data-modifying operations, obligations and business logic must consider transactions/atomicity to avoid “payment approved yet audit logging failed.”

## 10. End-to-End Decision Flow

```mermaid
sequenceDiagram
    actor U as User / Client
    participant APP as API + PEP
    participant IDP as IdP / Trusted Token
    participant PIP as Attribute Services
    participant PDP as PDP
    participant DATA as Resource Database
    participant AUD as Audit / Monitoring

    U->>APP: Request: approve invoice 105
    APP->>IDP: Verify token / session per architecture
    IDP-->>APP: Principal + authentication evidence
    APP->>DATA: Load invoice 105 within trusted tenant
    DATA-->>APP: Resource attributes
    APP->>PDP: Subject + Action + Resource + Environment
    PDP->>PIP: Supplement lifecycle, grants, risk if needed
    PIP-->>PDP: Attributes with source/version
    PDP->>PDP: Select policy + evaluate + combine
    PDP-->>APP: Decision, obligations, version
    alt Permit and obligations satisfied
        APP->>DATA: Revalidate/commit controlled transaction
        DATA-->>APP: Business result
        APP-->>U: Success
    else Not Permit
        APP-->>U: Reject or appropriate error
    end
    APP->>AUD: Decision + enforcement outcome
```

Systems may deploy the PDP within the same service or distributed across a network. The diagram emphasizes that **resources must be loaded reliably**, decisions must be used by the PEP, and enforcement outcomes must leave evidence.

### 10.1. TOCTOU Risk

**Time-of-check/time-of-use (TOCTOU)** occurs when data changes between the PDP check and when the business action commits.

Example:

1. PDP sees invoice `SUBMITTED` and An allowed to approve.
2. Someone else cancels the invoice before An commits.
3. Backend still executes approve based on the stale state.

Mitigations include transactions, optimistic locking, row locks, revalidation, or binding to resource versions. Exact mechanisms depend on database and business needs.

Similarly, if HR emits a Leaver between authorization and committing an ultra-sensitive task, the architecture must define when status is rechecked and acceptable validity windows.

## 11. ABAC Decisions Across RBAC, IdP, SSO, and SCIM

### 11.1. RBAC Is an Input, Not a Competitor to ABAC

RBAC answers **which roles a user holds**, while ABAC combines roles with resource/action/context to reach the final decision.

```text
RBAC:
    An has role InvoiceApprover
    → Has permission invoice.approve

ABAC:
    Account active?
    Invoice in right tenant/branch?
    Is An the creator?
    Invoice in Submitted state?
    MFA fresh enough?
    Any security hold?

Decision:
    Permit or non-Permit per current policy
```

This combination reduces the need to create thousands of roles for every branch, working hour, or resource sensitivity level. Still, avoid both **role explosion** and **attribute explosion** through catalogues and ownership.

### 11.2. IdP and SSO Do Not Evaluate Every Resource Independently

The IdP authenticates and may supply tokens carrying subject, role, or group claims. SAML/OIDC conveys authentication results and suitable attributes. However:

- IdP generally lacks full `invoice.branchId`, `invoice.createdBy`, or current transaction state.
- Apps must verify tokens against issuer/audience/signature and relevant conditions.
- Claims may reflect a snapshot at token issuance time.
- Permissions in a JWT should not be treated as always fresh after Mover/Leaver.
- Successful MFA **does not grant permissions on its own**.

### 11.3. SCIM Manages Accounts/Groups, Not a Universal ABAC Decision Engine

SCIM Users/Groups sync accounts, `active` states, and memberships where targets support them. SCIM does not standardize all application permissions, attribute resolvers, or PDPs.

For instance, changing `SCIM User.active=false` helps apps recognize disabled accounts, yet **application runtime must still block requests per policy**. If old JWTs or sessions remain unrevoked, separate mechanisms are needed to curb residual access windows.

### 11.4. Directory Groups and Nested Memberships

Users can gain permissions from direct groups, nested groups, and app roles. An ABAC engine can use `roles` or `groups` as attributes, yet must know:

1. Which engine expands nested groups?
2. Are groups inside claims subject to count limits?
3. Can group names change, or are stable IDs used?
4. Are group-to-permission mappings approved?
5. Are removed members reflected in caches/PDPs promptly?
6. Are there direct grants absent from the directory?

**Removing a group in the IdP does not prove all permissions in applications are gone.**

## 12. ABAC Decisions and the Joiner–Mover–Leaver Lifecycle

### 12.1. Joiner: Meet Conditions Before Permit

When a new employee joins, HRIS emits a Joiner event. IAM/IGA verifies identity proofing, account correlation, effective dates, worker type, roles, and baseline permissions.

ABAC decisions must prevent a **pre-provisioned yet unactivated** account from gaining access via early-issued tokens/roles.

Example:

```text
subject.lifecycleState = PREJOINER
subject.accountState = DISABLED
subject.roles = [EmployeePortalViewer]
action = employee.portal.read

Decision = Deny
Reason = NOT_ACTIVE_YET
```

Even though the role exists, the lifecycle guard forbids access. Once HR confirms the start date, IAM activates the account per policy, syncs permissions, and applications can evaluate Permit.

### 12.2. Mover: Decisions Must Reflect New Permissions

When An transfers from Sales to Finance:

- Sales roles can be revoked.
- New Finance roles are granted per approval.
- Resource scope shifts to the new branch/legal entity.
- Old tokens, app-local roles, and caches may retain Sales attributes.
- Some project rights from separate sources may remain valid; evaluate per grant provenance.

```text
09:00  ABAC request: An / sales.report.read / BR-A → Permit.
10:00  HR event: An Mover to Finance.
10:01  IGA removes Sales permissions no longer valid.
10:02  Old token still holds Sales group if not refreshed/revoked.
10:03  PDP/PIP uses current data to Deny Sales access.
10:05  Reconciliation verifies effective access at app.
```

Timeline is illustrative. An architecture checking **only token snapshots** might not deny immediately at 10:03. Design invalidation or fresh permission checks for sensitive resources, and document limits where infeasible.

### 12.3. Leaver: Guards Must Prioritize Blocking

When Leaver takes effect, the identity/account is no longer eligible for access. Decisions must reflect source state without waiting for every old role to finish deleting.

```text
IF subject.lifecycleState == TERMINATED
   OR subject.accountState == DISABLED
THEN:
   no Permit for interactive business access
```

This is a **policy-level** guard; server-side processes may handle retention/auditing on the organization's behalf, yet the departed human principal must not keep accessing via old sessions.

Additionally, Leaver workflows must disable IdP/app accounts, revoke SSO/sessions/tokens, remove entitlements, and handle privileged credentials. **An ABAC deny does not replace deprovisioning** if paths exist that bypass the PDP.

### 12.4. Rehire

If a departed person returns, do not reuse stale events or matching emails to re-grant permissions. IAM must verify identity correlation, new Joiner conditions, proofing/MFA, and desired roles. The PDP must receive the **new lifecycle version**, avoiding caches or grants from the previous employment term.

### 12.5. Contractors and Guests

Contractors may reach contract expiration even while their account remains active in the IdP. Policies must reference **authoritative contractor/sponsor sources**, exact effective dates, and tenants. Federated guest identities may authenticate cleanly at a partner IdP yet **have zero rights automatically** once an internal sponsor withdraws access.

## 13. ABAC Decisions in Multi-Tenant and Ownership Relationships

### 13.1. Blocking Cross-Tenant Access

In multi-tenant SaaS apps, someone holding `Manager` in tenant A must not automatically edit tenant B resources.

Policies must bind:

- Tenant of the principal/account or grant.
- Tenant of the resource fetched from the database.
- Tenant of the verified request context.
- Which tenant the role/permission belongs to.
- Cross-tenant delegation relationships if any exist.

```text
ALLOW only if:
    principal.identityLifecycle == ACTIVE
    AND principal.tenantGrants CONTAINS resource.tenantId
    AND principal.permissionGrantsFor(resource.tenantId)
        CONTAINS action
    AND otherResourceConditionsAreSatisfied
```

Never use a client-supplied query parameter `tenantId=A` as proof the resource actually belongs to A.

### 13.2. IDOR/BOLA Is an ABAC Enforcement Failure

A user holding `project.read` might swap `projectId` in a URL to read someone else's project. If the backend checks only action permission without checking ownership/scope, **Broken Object Level Authorization (BOLA)** still occurs.

Controls:

1. Resolve principal from trusted session/token.
2. Load resource with safe tenant binding.
3. Evaluate subject–resource relationship.
4. Deny if out of scope.
5. Audit appropriately and avoid disclosing existence of unauthorized resources.

### 13.3. Manager–Data Relationships

A policy may allow managers to view direct reports' records. Yet **direct manager** is a dynamic relationship from HR or an owned application, never taken from a client-sent `managerId` header.

For complex relationship queries (org trees, project ownership, delegates), ABAC models can integrate **relationship-based checks**. Avoid guessing relationships merely from sharing a Department.

## 14. ABAC Decisions for Service Accounts and Workload Identities

Not all subjects are human. CI/CD runners, microservices, batch jobs, and integration clients can use **managed identities, workload federation, mTLS, or short-lived tokens**.

Example:

```text
subject.type = WORKLOAD
subject.principalId = invoice-export-job
subject.environment = PRODUCTION
subject.ownerTeam = FINANCE_DATA_PLATFORM
action = invoice.export_approved
resource.classification = INTERNAL
environment.runtimeAttested = true

Permit when:
    workload is validly governed
    token/audience matches target service
    workload holds appropriate entitlement
    resource belongs to allowed dataset
    environment/risk policy passes
```

**Never apply the assumption “workload has HR employmentStatus ACTIVE”** to machine-to-machine principals. Instead, non-human identities require dedicated lifecycles and ownership.

### 14.1. When a Workload Maintainer Leaves

If the engineer owning a job leaves the organization, do not automatically disable all service principals and halt production. Instead:

- Revoke the engineer's personal permissions.
- Confirm a new owner team.
- Rotate secrets/certificates if exposure risk exists.
- Review workload permissions/scope.
- Keep the workload running or decommission per authorized decision.
- Audit all credentials still issued to the old principal.

An ABAC policy can check `ownerTeam.status=ACTIVE` for workloads, with dedicated sources and semantics.

### 14.2. Confused Deputy and Token Audience

A service can be tricked into acting on behalf of an unauthorized client (**confused deputy**). When the PEP calls the PDP, clearly specify:

- Who the real subject is: end user, workload, or both in delegated access.
- Which action is being requested.
- Which target resource/tenant is involved.
- Whether the token has the right audience and scope.
- Whether the service is authorized to act **on behalf of** that subject.

Never equate a service account's strong privileges with the rights of any caller sending requests through it.

## 15. Pseudocode for Implementing ABAC Decisions in a Backend

A Java/Spring application can use an authorization library or external PDP, yet must maintain **PEPs at sensitive operational points**. The example below is Java-oriented pseudocode, **not a Spring Security library or API that compiles as-is**.

```java
public Invoice approveInvoice(long invoiceId, AuthenticatedPrincipal principal) {
    // Load resource via safe tenant-isolation mechanism.
    Invoice invoice = invoiceRepository.findForAuthorization(invoiceId)
        .orElseThrow(ResourceNotFoundException::new);

    DecisionContext ctx = DecisionContext.builder()
        .subject(attributeService.resolveTrustedSubject(principal))
        .action("invoice.approve")
        .resource(invoice.toTrustedAuthorizationAttributes())
        .environment(contextService.currentServerContext())
        .build();

    Decision decision = policyDecisionPoint.evaluate(ctx);

    if (!decision.isPermit()) {
        authorizationAudit.recordDeniedDecision(ctx, decision);
        throw new AccessDeniedException("Not authorized");
    }

    // Obligations and business state must be handled properly.
    obligationExecutor.enforceRequired(decision.obligations());

    // Recheck invariants before commit.
    return invoiceService.approveWithTransactionAndRevalidation(
        invoice, principal, decision
    );
}
```

### 15.1. Common Enforcement Mistakes

| Mistake | Why It Is Wrong | Prevention |
|---|---|---|
| Hiding buttons only in frontend | Clients can call APIs directly | Enforce server/API-side checks |
| Letting clients freely send `department`/`role` | Untrusted attributes | Resolve from IdP/IAM/HR |
| Checking once at login | Permissions can change mid-session | Risk-appropriate freshness/reevaluation |
| Applying the same policy across all tenants | Risk of crossing tenants | Bind tenant in resources and grants |
| Ignoring resource instance | IDOR/BOLA | Object/scope-level authorization |
| Treating PDP timeout as Permit | Fail open | Fail closed with clear error handling |
| Skipping obligations | Bypasses audit/masking policy | Enforce or deny |
| Leaving async workers/batches unprotected | Bypasses HTTP PEP | PEPs in services and consumers |
| Caching decisions solely by user ID | Confuses actions/resources/tenants | Complete cache keys and TTLs |
| Not rechecking at commit | TOCTOU | Transactions, locks/versions, and revalidation |

### 15.2. Policy Pseudocode

```text
function evaluateInvoiceApprove(ctx):
    if not attributesAreTrustedAndFresh(ctx):
        return INDETERMINATE("ATTRIBUTE_UNAVAILABLE_OR_STALE")

    if ctx.subject.lifecycleState != ACTIVE:
        return DENY("IDENTITY_NOT_ACTIVE")

    if ctx.subject.accountState != ENABLED:
        return DENY("ACCOUNT_DISABLED")

    if ctx.resource.tenantId not in ctx.subject.allowedTenantIds:
        return DENY("TENANT_SCOPE_MISMATCH")

    if "invoice.approve" not in ctx.subject.effectivePermissions:
        return DENY("MISSING_PERMISSION")

    if ctx.resource.branchId not in ctx.subject.allowedBranchIds:
        return DENY("BRANCH_SCOPE_MISMATCH")

    if ctx.resource.createdByIdentityId == ctx.subject.identityId:
        return DENY("SOD_SELF_APPROVAL")

    if ctx.resource.status != SUBMITTED:
        return DENY("RESOURCE_STATE_INVALID")

    if not assuranceIsSufficient(ctx):
        return DENY("REAUTHENTICATION_REQUIRED")

    return PERMIT(withObligation("AUDIT_APPROVAL"))
```

This function uses sequential checks for clarity. It does not fully represent policy combining, request signing, distributed transactions, event versioning, or specific frameworks. Missing-attribute errors may be represented differently per engine, yet **access must never be granted when mandatory grounds are missing**.

## 16. Policy as Code: Illustrative Sample and Change Governance

Policies need versions, owners, and dedicated test suites rather than implicit conditions scattered across services.

An **illustrative internal** configuration document:

```yaml
policyId: invoice-approval-abac-v4
owner: FINANCE-CONTROL
technicalOwner: AUTHORIZATION-PLATFORM
effect: Permit
target:
  resourceType: Invoice
  action: invoice.approve
subjectRequirements:
  identityLifecycle: ACTIVE
  accountEnabled: true
  effectivePermission: invoice.approve
resourceRequirements:
  tenantWithinSubjectGrant: true
  branchWithinApprovedScope: true
  status: SUBMITTED
  forbidSelfApproval: true
environmentRequirements:
  requiredAssurance: STRONG_MFA
  maxAuthenticationAgeMinutes: 5
  denyWhenSecurityHold: true
attributeTrust:
  lifecycleSource: IAM_IDENTITY_REGISTRY
  roleSource: IGA_OR_APPLICATION_GRANTS
  resourceSource: INVOICE_DATABASE
  timeSource: SERVER
combining:
  mandatoryGuards: all-must-pass
  fallback: Deny
obligations:
  - audit-approval-before-commit
metadata:
  version: "4.2"
  riskClass: HIGH
  reviewRequiredForChange: true
```

**This is not XACML, OPA/Rego, Cedar, Spring Security, or a specific product's syntax.** For real execution, translate into an appropriate policy language/engine, verify semantics, and test deny/unknown cases.

### 16.1. Workflow to Promote Policies to Production

1. Define business goal, access targets, and scope.
2. Identify attribute owners and trusted sources.
3. Design unbypassable guards.
4. Define semantics for Permit/Deny/NotApplicable/Indeterminate.
5. Select policy combining and execution obligations.
6. Write positive/negative tests, including Mover/Leaver and multi-tenant.
7. Run tests with non-sensitive data or test environments.
8. Assess impact across roles, tenants, accounts, and workloads.
9. Review/approve, version, and deploy with monitoring.
10. Maintain safe rollback or fail closed on policy defects.

### 16.2. Never Use a Broad Override to Patch an Error

If a policy blocks a valid user due to missing `branchId`, fix the attribute source/resolution and compatible policy. Never add `Permit if user.isEmployee` to bypass all scopes just so the user can get in.

Every exception must constrain **principal, resource, action, duration, and reason**, with authoritative approval.

## 17. Caching, Latency, and Decision Consistency

### 17.1. Why Cache?

The PDP may need to call HR/IAM, directories, resource databases, and risk engines, adding request latency. Caching policies, attributes, or decisions lowers load yet introduces **residual access** risks.

For instance, if `employeeStatus` is cached for 6 hours, a Leaver at 17:00 may still look ACTIVE to the PDP until the cache expires.

### 17.2. Cache Classification

| Cache | Data | Risk |
|---|---|---|
| Policy cache | Active rule/version set | Policy edited while nodes keep old copy |
| Subject attribute cache | Lifecycle, department, groups | Leaver/Mover not yet reflected |
| Resource attribute cache | Owner, tenant, status | Stale resource-based permissions |
| Decision cache | Permit/Deny results | Reused across different actions/resources/tenants |
| Token/session claims | Roles/scopes at issuance time | Does not reflect recent revocations |
| Directory/SCIM sync | Target memberships/roles | Source writes not yet active at runtime |

### 17.3. Safe Cache Keys

A decision cache cannot key solely on `identityId`. A logical key may depend on:

```text
subjectIdentityId
subjectAccountId
tenantId
actionId
resourceId
resourceVersion
policyVersion
grantVersion
lifecycleVersion
assuranceContext
relevantEnvironmentContext
```

Not all fields must live in every physical key, yet designs must prevent **cross-resource, cross-tenant, cross-policy reuse**. For rapidly changing attributes, it is sometimes best **not to cache Permit decisions** or to cache very briefly alongside invalidation.

### 17.4. Event Invalidation

Upon receiving Mover, Leaver, account compromise, or grant revocation:

1. Update source of truth and version per workflow.
2. Distribute invalidation events to PDP/app caches.
3. Recompute desired permissions.
4. Revoke or restrict tokens/sessions as needed.
5. Read back effective access in applications.
6. Log exceptions if notifications drop or targets fail to respond.

Late or retried events must never resurrect Permit decisions built on old lifecycle states.

### 17.5. When PDP/PIP Is Unavailable

For high-risk actions, fail closed is usually appropriate. For lower-sensitivity functions, organizations may design bounded degraded modes based on sufficiently fresh verified data. However, **fallback must never mean permitting everything** or assuming stale caches remain perpetually valid.

Assurance levels must be documented in policy, chaos-tested, and approved by owners.

## 18. Auditing Requirements for ABAC Decisions

### 18.1. Decision Logs Differ from Access Logs

An access log states **who called which endpoint and which status code the API returned**. A decision log should explain **which policy decided, which data was used, why it was not Permitted or why Permitted, and how the PEP enforced it**.

Illustrative audit record example:

```json
{
  "eventType": "ABAC_DECISION_EVALUATED",
  "requestId": "AUTHZ-REQ-10021",
  "identityId": "IDN-2048",
  "accountId": "APP-U-742",
  "tenantId": "TENANT-VN",
  "action": "invoice.approve",
  "resourceReference": "INV-105",
  "decision": "Deny",
  "reasonCodes": ["SOD_SELF_APPROVAL"],
  "policyId": "invoice-approval-abac-v4",
  "policyVersion": "4.2",
  "attributeSourceVersions": {
    "iamLifecycle": 42,
    "appGrants": 10,
    "invoiceResource": 7
  },
  "pdpResult": "EVALUATED",
  "pepEnforcement": "DENIED",
  "correlationId": "REQ-44821",
  "evaluatedAt": "2026-12-01T10:00:00Z"
}
```

Data is illustrative. Real logs should carry event timestamp, duration, error category, service ID, policy version, and attribute sources as permitted for audit goals.

### 18.2. Never Log Secrets or Excessive Sensitive Content

Keep out of normal logs:

- Access/refresh tokens, session cookies, passwords, recovery codes.
- Detailed HR profiles or identity document images.
- Sensitive resource values when a reference ID suffices.
- Full risk details or complete transaction payloads when unneeded for audit.

Record **reason codes** rather than full records or raw user inputs. Protect logs against unauthorized modification/deletion and restrict read access by need.

### 18.3. Do Not Leak Too Much Information in Responses

The PEP may log `RESOURCE_TENANT_MISMATCH` internally, yet public responses should avoid revealing that a resource belongs to another tenant or person.

Examples:
- Unauthenticated user: 401 or appropriate auth flow.
- Authenticated yet unauthorized: 403, or 404 resource-hiding policy where appropriate.
- PDP error/attribute unavailable: service error per contract without exposing PIP/token internals.
- Step-up needed: redirect to valid re-authentication flow rather than granting temporary access.

HTTP status codes depend on architecture; they are not the sole canonical set of PDP outcomes.

## 19. Metrics and Observability

| Metric | Meaning |
|---|---|
| **Permit/Deny decision rate** | Outcome trends by policy/tenant/action |
| **NotApplicable rate** | Are requests missing matching policy coverage? |
| **Indeterminate/error rate** | Are PIP/PDP or policy datasets failing? |
| **Attribute freshness violation rate** | Rate of insufficient freshness |
| **PDP decision latency P50/P95/P99** | Evaluation latency, crucial for APIs |
| **PEP enforcement coverage** | How many sensitive entry points check authorization |
| **Cross-tenant denial rate** | Detects out-of-tenant requests |
| **SoD denial count** | Requests blocked for conflict of duties |
| **Stale Permit incident count** | Cases where old permissions were still accepted |
| **Mover revocation latency** | From role change until app/runtime blocks old rights |
| **Leaver residual access count** | Requests still ALLOWED past Leaver cutoff |
| **Policy rollout regression rate** | Authorization bugs after policy releases |
| **Obligation enforcement failure rate** | Mandatory obligations failing |
| **Emergency override usage** | Volume of controlled bypasses |
| **Audit evidence completeness** | Decisions carrying policy version, reason, and enforcement outcome |

Metrics must note **denominator, action type, risk tier, tenant, and coverage**. A high Deny rate does not guarantee safety: a buggy policy might be blocking legitimate users.

### 19.1. High-Priority Alerts

- A Leaver account receives Permit at an API.
- A general role receives Permit for `iam.role.assign`.
- New policy causes a sudden spike in Permits for restricted resources.
- Failing or stale PIP causes frequent Indeterminate on sensitive tasks.
- Decision cache permits cross-tenant access.
- Old token keeps executing actions past Mover revocation cutoff.
- An audit/masking obligation fails yet the action completes.
- A workload account is used to view out-of-scope HR data.
- An emergency override runs past expiration.
- Policy engine experiences version distribution drift across nodes.

Alerts need owners, severity, runbooks, and post-fix verification states.

## 20. Testing ABAC Decisions

### 20.1. Core Test Matrix

| Case | Expected Result |
|---|---|
| Active account, right permission, matching tenant and scope | Permit if all conditions pass |
| Account has role yet already Leavered | Do not Permit |
| Account suspended | Do not Permit per lifecycle policy |
| Pre-Joiner account before effective date | Do not Permit |
| Mover lost Sales rights, old token keeps Sales claim | Do not Permit per designed fresh-authz mechanism |
| Resource belongs to another tenant | Deny |
| Resource created by requester, action approve | Deny if forbidden by SoD |
| Unable to retrieve lifecycleState | Indeterminate/do not Permit |
| No applicable policy | NotApplicable/do not Permit |
| PDP timeout | Fail closed, error and audit |
| Resource data stale after status changed | Revalidate, do not commit wrongly |
| Permit with mandatory obligation PEP cannot fulfill | Do not execute |
| Valid token, missing action permission | Deny |
| Right permission, wrong branch scope | Deny |
| MFA insufficiently fresh for sensitive action | Do not Permit, require valid step-up |
| JIT grant expired | Deny |
| Service account token has wrong audience | Deny |
| Client modifies JSON body with `department=Finance` | Does not alter decision due to untrusted source |
| Direct API call bypasses UI | Backend PEP still enforces |
| User-only cache returns Permit for another resource | Test must detect and prevent |
| Role just revoked in entitlement system | Runtime obeys defined revocation policy |

### 20.2. Positive Tests and Negative Tests

**Positive tests** confirm authorized users perform exact permitted actions in scope. **Negative tests** confirm unauthorized users, wrong tenants, wrong resource owners, insufficient MFA, or Leavers are blocked.

Both are required. A test suite checking only “admin succeeds” can miss BOLA or privilege escalation bugs.

### 20.3. Property-Based / Decision Table Testing

For policies with many attributes, build a **decision table**:

```text
AccountActive PermissionMatch TenantMatch SoDAllowed MFAFresh | Expected
true          true            true        true       true     | Permit
false         true            true        true       true     | Deny
true          false           true        true       true     | Deny
true          true            false       true       true     | Deny
true          true            true        false      true     | Deny
true          true            true        true       false    | Deny/StepUp
unknown       true            true        true       true     | No Permit
```

Test **missing/null attributes, abnormal values, inconsistent policy versions, boundary timestamps, concurrency, and JML state transitions**.

### 20.4. Safe Testing in Production

When deploying new policies, shadow evaluation can **compare new policy decisions against enforcing policies** without **automatically applying shadow results**. Clearly identify protected real data and never run “Permit all” experiments on real resources for convenience.

Rollouts need rollback plans, monitoring for Deny/Indeterminate spikes, and controlled emergency access procedures if incidents occur.

## 21. Practice Scenario: PDP Returns Permit from Stale Attributes

**Context:** An enterprise uses IdP SSO, IGA for role management, and an internal PDP enforcing ABAC policies for a financial system. Employee Binh belonged to Sales with the `SalesReportReader` role and read access to branch A reports. At 09:00 Binh signed in, receiving a token containing the Sales group. The PDP caches department attributes for 6 hours.

At 11:00 HR emits a **Mover** to Finance. IAM removes the Sales group and grants baseline Finance roles, yet the old token still carries `SalesReportReader`. The app calls the PDP with `department=Sales` from cache while accepting `branchId=A` sent by the client in the request. The PDP returns `Permit` for `sales.report.export` even though Binh no longer has Sales export rights.

At 16:00 Binh receives an immediately effective **Leaver**. The IdP account is disabled and SCIM User in the app is set to `active=false`. However, another app-local session stays active and one API only verifies JWT signatures without checking lifecycle.

### 21.1. Analysis Questions

1. Why are groups/roles in an old token insufficient proof of current permissions?
2. What kind of risk does caching `department=Sales` for six hours create?
3. Why is client-sent `branchId=A` not a trusted attribute source?
4. Is a PDP returning `Permit` when lacking current account status a safe decision?
5. Which functions act as PIP, PDP, PEP, and PAP in the system above?
6. Upon receiving the Mover, which components require invalidation or re-evaluation?
7. Why do IdP disabled and SCIM `active=false` not prove a completed Leaver?
8. How do you handle an application that does not support instant JWT revocation?
9. If the PDP times out during financial approval, what should the PEP do?
10. What evidence is required before declaring access blocked?

### 21.2. Solution Approach

**Step 1 — Separate authentication from permissions.** A validly signed token proves issuer and integrity within validation scope, yet the Sales group is a pre-Mover snapshot. Current permissions must be verified via IGA/app policy or sufficiently fast invalidation.

**Step 2 — Address stale attributes.** Department and lifecycle attributes need owners, versions, and freshness rules. Mover must emit change events, refresh caches/PDP, and reconcile app-local roles.

**Step 3 — Protect resource scope.** The backend must load true `branchId` from the report/dataset; never trust query parameters sent by Binh. This prevents BOLA/cross-branch access.

**Step 4 — Verify account and lifecycle.** The PIP should supply the latest account/lifecycle state or sufficiently fresh verified sources. When critical evidence is missing, the outcome must be **non-Permit**, never dropping the condition.

**Step 5 — Enforce at the PEP.** The API PEP must check decisions and obligations. Any export endpoint or background job able to exercise that permission must also be protected.

**Step 6 — Handle Leaver.** Disabling IdP and SCIM is only part of it; revoke app-local sessions, API tokens, and out-of-band grants. Where JWTs lack instant revocation, shorten TTLs, use introspection/denylists/current-state checks where feasible, or document SLA limits/mitigations.

**Step 7 — Reconcile.** Record Mover/Leaver timestamps, policy versions, source attribute versions, decision reasons, and app runtime results. Mark complete only after verifying in-scope access paths or opening honestly governed exceptions.

### 21.3. True/False Exercises

1. “ABAC decisions can use subject, resource, action, and environment attributes.”
2. “The PEP is usually the component responsible for enforcing allow/deny outcomes.”
3. “PDP returning Permit means the entire business transaction committed cleanly.”
4. “PIP can fetch attributes from HR, IAM, IdP, or resource databases according to ownership.”
5. “NotApplicable in an engine like XACML automatically means allow access.”
6. “Indeterminate from a PIP error should be treated as Permit to avoid disruption.”
7. “Roles from RBAC can serve as an input attribute to ABAC.”
8. “Having `invoice.read` permission means being allowed to read every invoice across all tenants.”
9. “An unexpired access token can contain roles revoked after a Mover.”
10. “Simply hiding UI action buttons is enough to enforce ABAC.”
11. “Mandatory obligations can require the PEP to audit or mask before executing.”
12. “A decision cache keyed solely by identityId can cause cross-resource/cross-tenant leaks.”
13. “Leaver must invalidate access paths, not only change directory groups.”
14. “Client self-asserted attributes should not be used to grant sensitive permissions.”
15. “SoD may require checking who created a resource right at approval time.”
16. “A service account can also be an ABAC subject yet needs a separate lifecycle source.”
17. “PDP outcomes and PEP enforcement outcomes should be audited separately.”
18. “Missing critical resource attributes should not default to true.”
19. “Policy combining can alter final decisions when multiple policies apply.”
20. “Upon rehire, all old entitlements can be restored because identityId stays the same.”

**Answers:** 1 True; 2 True; 3 False; 4 True; 5 False; 6 False; 7 True; 8 False; 9 True; 10 False; 11 True; 12 True; 13 True; 14 True; 15 True; 16 True; 17 True; 18 True; 19 True; 20 False.

## 22. Key Principles to Remember

1. **ABAC decisions evaluate permissions using trusted attributes of subject, action, resource, and environment**, not roles alone.
2. **PAP governs policies, PIP supplies attributes, PDP decides, PEP enforces**; never have a PDP without enforcement.
3. **Authentication does not mean authorization**, and valid tokens can carry stale attributes.
4. **Permit, Deny, NotApplicable, Indeterminate carry engine-specific semantics**; without a trusted Permit, the PEP must never open access.
5. **Attribute provenance and freshness are security controls.** Missing/unknown must never default to true.
6. **Policy combining, mandatory guards, and obligations** must be defined, reviewed, and tested to prevent wrong overrides.
7. **Resource scopes and attributes must come from trusted backends**, preventing IDOR/BOLA, cross-tenant access, and self-approval.
8. **Joiner grants only after meeting conditions; Mover recomputes permissions and refreshes caches; Leaver blocks access and revokes credentials/sessions.**
9. **IdP/SSO, SCIM, RBAC, and directory groups are related layers**, yet do not replace runtime ABAC decisions.
10. **Workload identities require dedicated owners and attribute sources**, never applying human HR rules directly to machine-to-machine access.
11. **Caching and eventual consistency require versions, TTLs, invalidation, and error handling** suited to risk.
12. **Readback, auditing, and live Permit/Deny testing** provide the evidence; merely stating “policy deployed” does not prove access is controlled.

An effective **ABAC decision** system enables organizations to allow the right **subject, action, resource, scope, timing, and context**. Binding these decisions to authoritative HR/IAM sources, IdP, SSO, SCIM, RBAC/ABAC, and the **Joiner–Mover–Leaver** lifecycle lets enterprises grant access matching business needs, deny invalid access, stop privilege accumulation, and reduce **residual access**.
