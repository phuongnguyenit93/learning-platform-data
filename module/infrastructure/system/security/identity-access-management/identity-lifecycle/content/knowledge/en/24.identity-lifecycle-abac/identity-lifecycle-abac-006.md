# Policy Conditions in ABAC: Context- and Lifecycle-Driven Access Rules

In **Attribute-Based Access Control (ABAC)**, a **policy condition** is an expression or set of expressions specifying **when an access rule applies or permits an action** based on trusted attributes. Instead of asking only “which role does the user hold?”, a condition can ask: **which unit does the user belong to, which unit does the resource belong to, what action is requested, how sensitive is the resource, is the account active, and is the authentication session strong enough?**

For example, an employee with the `ReportReader` role is allowed to read financial reports **only when** the employee is active, belongs to the same data unit as the report, and the report does not exceed the classification level they are authorized to view. The employee still holds the role, yet if they change departments, the condition can flip from **true** to **false** without necessarily overhauling the entire role system. Conversely, if a stale attribute source is not updated, the policy may continue allowing unintended access.

This lesson belongs to the **ABAC** chapter of the **IAM (Identity and Access Management) Identity Lifecycle** module under **Joiner–Mover–Leaver (JML)**. It connects policy conditions with **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. The goal is to write accurate conditions, evaluate authoritative input data, handle missing/failing values, test policies, and verify that access decisions are enforced at the actual resource.

> **Core Principle:** A policy condition **is not merely an `if` statement that can arbitrarily trust user-supplied data**. It is part of an authorization decision that must define **attribute sources, data types, effective times, policy combining order, and enforcement points**. A successful SSO login does not automatically make all conditions true.

## 1. What Is a Policy Condition and Where Does It Fit?

An access request can be modeled with four groups of information:

| Group | Conceptual Symbol | Examples |
| --- | --- | --- |
| **Subject attributes** | `S` | `identityId`, `employmentStatus`, `department`, `roles`, `clearance`, `managerId`. |
| **Resource attributes** | `R` | `resource.ownerId`, `department`, `classification`, `tenantId`, `state`. |
| **Action attributes** | `A` | `read`, `update`, `approve`, `delete`, `export`. |
| **Environment/context attributes** | `E` | Request timestamp, verified device state, risk level, MFA assurance level, network zone. |

A policy condition typically tests one or more relationships among `S`, `R`, `A`, and `E`.

~~~text
allow(subject, action, resource, environment)
  = subject.employmentStatus == "ACTIVE"
    AND action == "read"
    AND subject.department == resource.department
    AND subject.clearance >= resource.classification
    AND environment.authAssurance >= "REQUIRED_ASSURANCE"
~~~

This is **conceptual pseudocode**, not the syntax of a standard ABAC engine. In real implementations, comparing `clearance` and `classification` must rely on an **explicitly defined classification hierarchy**, never alphabetical string ordering. `authAssurance` must also come from a trusted source, carry agreed semantics, and match policy criteria.

### 1.1. Condition vs. Policy, Rule, and Authorization Decision

| Concept | Role | Example |
| --- | --- | --- |
| **Policy** | Set of rules/conditions governing access. | “Only active Finance employees may view reports of their own unit.” |
| **Rule / statement** | A portion of a policy with an applicability effect and specific conditions. | Rule for `report:read`. |
| **Target / applicability** | Determines whether the rule/policy applies to the request. | Considers only resources of type `FinancialReport`. |
| **Condition** | Expression evaluating data to decide whether the request meets a requirement. | `subject.department == resource.department`. |
| **Effect / decision** | Rule/policy outcome per engine semantics. | `Permit`, `Deny`, or another engine-specific state. |
| **Enforcement** | Application/gateway/API actually allowing or blocking the action. | API rejects `GET /reports/123` with 403 when unauthorized. |

In some policy languages, **target** and **condition** are separated; in others, both sit inside one boolean expression. **Never treat an `allow if ...` example as mandatory syntax across all ABAC products.**

### 1.2. Policy Conditions Do Not Replace Identity Proofing

The expression `subject.department == "Finance"` is meaningful only when `subject` has been **properly linked from account to identity** and `department` comes from an **HRIS/approved governance source**. If the client sends an HTTP header `X-Department: Finance` and the app trusts it directly, someone can spoof the attribute to bypass controls.

**A syntactically valid condition using untrusted data is still a security vulnerability.**

## 2. Architecture for Evaluating Policy Conditions

In a common separation of responsibilities, we distinguish:

| Component | Acronym | Responsibility |
| --- | --- | --- |
| **Policy Administration Point** | PAP | Manages and approves policies, versions, owners. |
| **Policy Decision Point** | PDP | Evaluates policies/conditions to produce an authorization decision. |
| **Policy Information Point** | PIP | Supplies/queries attributes for evaluation. |
| **Policy Enforcement Point** | PEP | Blocks requests or permits actions based on trusted decisions. |

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User/Client
    participant PEP as API / PEP
    participant PDP as Policy Engine / PDP
    participant PIP as Trusted Attribute Sources / PIP
    participant DB as Resource/Data Store
    U->>PEP: GET /reports/123 + credential
    PEP->>PEP: Authenticate request and identify subject
    PEP->>DB: Fetch protected metadata of report 123
    DB-->>PEP: tenant, department, classification
    PEP->>PDP: Subject, resource, action, environment
    PDP->>PIP: Query needed attribute sources, policy version
    PIP-->>PDP: Employment, roles, assurance, freshness
    PDP->>PDP: Evaluate condition and combine policies
    PDP-->>PEP: Permit / Deny / NotApplicable / Indeterminate*
    alt Decision permitted and obligations met
        PEP->>DB: Query data within allowed scope
        DB-->>PEP: Permitted report
        PEP-->>U: Report contents
    else Not permitted or unable to decide safely
        PEP-->>U: 403 or appropriate safe response
    end
~~~

The asterisk `*` notes that **NotApplicable/Indeterminate** are result types in models like XACML; **not every ABAC engine uses those exact four values**. The PEP must have **fail-safe rules** when a decision cannot be reached, especially for sensitive resources.

### 2.1. The PDP Is Not Necessarily a Remote Service

A PDP can be:
- A policy library running inside the application.
- A centralized authorization service.
- An engine at an API gateway or service mesh.
- A data control system enforced at the query/resource layer.
- Multi-layer logic in a large architecture.

What matters is **which component holds decision authority, which attributes it relies on, and which PEP enforces it**. A “Permit” result in a simulation tool is worthless if the real endpoint bypasses it.

### 2.2. Default Deny Principle

If no allowing rule is found, or the system cannot reliably fetch essential data, many architectures apply **deny by default**. However, exact semantics of `Deny`, `NotApplicable`, and `Indeterminate` depend on the policy engine and combining algorithm.

**Never write logic** saying: “if the PDP does not respond, allow so the app keeps running.” For privileged access or sensitive data, that is a severe **fail-open** bug. Emergency operational continuity must use an approved, scope-bounded, audited **break-glass** path.

## 3. Writing Conditions from Subject Attributes

Subject attributes describe the subject requesting access. In the IAM lifecycle, those with direct impact typically include:

| Attribute | Common Authoritative Source | Reference Condition | Risk When Stale/Wrong |
| --- | --- | --- | --- |
| `identityId` | IAM identity registry | Binds the right subject to the account. | Confusing two people sharing email/username. |
| `employmentStatus` | HRIS or reliably synced contractor source. | `employmentStatus == ACTIVE`. | Leaver still uses apps if status updates slowly. |
| `department` | HRIS/organizational source. | `subject.department == resource.department`. | Mover still views old department's data. |
| `businessUnit` | HRIS, org structure system. | Restricts access by unit. | Different legal entities/tenants mixed in scope. |
| `jobAssignment` | HRIS/IGA from active assignments. | Checks current duties. | Missing concurrent or expired assignments. |
| `managerId` | HRIS/management source. | Policy-based manager relationship. | Former manager still approves requests for transferred staff. |
| `roles` | IAM/IGA/app entitlement source. | Checks baseline roles. | Direct roles and inherited roles out of sync. |
| `clearance` | Classification/authorization system with owner. | `clearanceLevel >= classificationLevel`. | Granting above sensitivity limit. |
| `accountState` | IdP and applications. | Account must be active and unlocked. | Signing in via old session despite IdP disable. |
| `authAssurance` | IdP/SSO or session authority. | Sufficient MFA/step-up level. | Client self-asserts MFA completed. |

### 3.1. Job Titles Are Not Permissions

A condition like `jobTitle == "Manager"` is usually too broad. Job titles can overlap across units, fail to capture actual approval scope, and change in HRIS out of sync with access grants.

Instead, specify:
1. Which **business role/assignment** holds authority.
2. Which **unit and scope** are managed.
3. Which **actions** should be permitted.
4. Which **SoD and approvals** apply.
5. Which **effective dates** permit usage.
6. Which **AuthN conditions** are required, e.g., step-up.

### 3.2. People with Multiple Assignments

An employee may work simultaneously on two approved projects. The simple condition:

~~~text
subject.department == resource.department
~~~

can block legitimate access if `subject.department` records only the primary unit. In that case, policy may need:

~~~text
exists assignment in subject.activeAssignments:
    assignment.projectId == resource.projectId
    AND assignment.effectiveFrom <= now
    AND (assignment.effectiveUntil is absent OR now < assignment.effectiveUntil)
    AND assignment.approved == true
~~~

Assignment data must come from an authoritative source. Never add an “approved projectId” by trusting a client request parameter.

## 4. Writing Conditions from Resource Attributes

**Resource attributes** must be fetched from resource data or a trusted registry, not solely from the path requested by the user.

| Resource Attribute | Example | Reference Condition |
| --- | --- | --- |
| `tenantId` | `tenant-vn` | Subject and resource must be in an allowed tenant. |
| `department` | `Finance` | Only same-unit/authorized users may view. |
| `classification` | `CONFIDENTIAL` | Requires appropriate clearance. |
| `ownerId` | `person-2048` | Allows owner to perform approved operations. |
| `projectId` | `project-alpha` | User must have a valid project assignment. |
| `state` | `DRAFT`, `APPROVED` | Modify resource only in allowed states. |
| `createdBy` | Creator ID | Used to check maker–checker/SoD. |
| `legalHold` | `true` | Blocks deletion when legal preservation applies. |
| `region` | `VN` | Constrains scope per data storage/processing policy. |

### 4.1. IDOR/BOLA: Conditions Must Bind to the Right Resource

Suppose the API is:

~~~http
GET /api/reports/123 HTTP/1.1
Authorization: Bearer <access-token>
~~~

A critical bug is checking only `role == ReportReader` and returning whichever report ID the user passes in. **Object-level authorization** must read the metadata of the **actual report 123** and evaluate the corresponding tenant/owner/scope. If the client changes `123` to `124` from another unit, policy must still block it.

Never rely solely on `resource.department` sent by the client in a JSON body. The PEP must fetch/verify attributes from the object's true protected source.

### 4.2. Check Entire Datasets, Not Just Single Screens

If an API returns a list:

~~~text
GET /api/reports?sort=latest
~~~

policy must apply to **each resource or query scope**. Checking only a general condition “user has Reader role” without restricting rows can leak reports outside the tenant/department.

This can be enforced via **query-time predicates**, row-level security, or server-side filtering, provided you verify:
- Filters are actually applied before data leaves the system.
- Pagination, search, export, and counts/aggregates do not leak data.
- Caches and background jobs preserve the requester's scope.
- Every equivalent endpoint enforces the exact same policy.

## 5. Conditions Based on Action and Environment

### 5.1. Actions Are More Than GET/POST

HTTP methods are usually technical signals, whereas **business actions** carry permission semantics:

| Business Action | Possible HTTP Used | Specific Condition |
| --- | --- | --- |
| `report:read` | `GET` | Subject allowed to view this resource/scope. |
| `report:update` | `PATCH` or `PUT` | Resource still in an editable state. |
| `payment:create` | `POST` | Creator has valid duty and unit. |
| `payment:approve` | `POST` | Authorized approver, distinct from creator if SoD requires. |
| `data:export` | `POST`/job | Data classification, purpose, and export volume valid. |
| `identity:disable` | `PATCH`/workflow | Actor has admin rights and IAM/JML basis. |

Never assume `GET` is always harmless read-only or `POST` always creates. Action definitions and enforcement should follow **API contracts and business operations**.

### 5.2. Environment Attributes

Some conditions depend on:
- **Actual timestamp** and work schedules.
- **Device** with appropriate management/attestation.
- **Network zone** per trusted infrastructure signals.
- **Authentication assurance** from IdP/SSO.
- **Risk level** computed and attested by an assessment system.
- **Transaction amount** and business status.
- **Emergency mode** under dedicated procedures.

~~~text
allowExport =
    subject.active
    AND action == "data:export"
    AND subject.exportApproval.valid
    AND resource.classification <= subject.clearance
    AND environment.devicePosture == "COMPLIANT"
    AND environment.authentication.isRecentAndStrong
    AND request.exportPurpose in approvedPurposes
~~~

Field names are illustrative. `request.exportPurpose` is trustworthy only after being **approved or verified by workflow**; a user-typed `"audit"` string is not enough to elevate privileges.

### 5.3. Time, Timezones, and Effective Windows

A temporal condition must specify clearly:
- Whether `effectiveFrom` is inclusive.
- Whether `effectiveUntil` is an exclusive or inclusive cutoff.
- Which system clock is trusted.
- Timezone conversion, DST, and time formats.
- Whether a termination record has reached its effective timestamp.

A common reference convention is the **half-open interval**:

~~~text
isActiveAt(now) =
    effectiveFrom <= now
    AND (effectiveUntil is absent OR now < effectiveUntil)
~~~

Compare **normalized instants**; never perform arbitrary datetime string comparisons across timezones. Business rules like “access ends at end of local day” must be converted to an explicit timestamp per defined calendar/timezone and tested.

## 6. Operators and Condition Expression Structures

In many policy engines, conditions are built from comparisons and logic. Specific syntax varies by policy language, yet modeling principles remain similar.

| Type | Illustrative Expression | Warning |
| --- | --- | --- |
| **Equals** | `subject.tenantId == resource.tenantId` | Ensure matching namespace/data type. |
| **Membership** | `"FinanceReader" in subject.roles` | Roles may be directly assigned or effective via hierarchy. |
| **Conjunction** | `condA AND condB` | Both must hold. |
| **Disjunction** | `condA OR condB` | One weak branch can broaden permissions unexpectedly. |
| **Negation** | `NOT condA` | If attribute is missing/unknown, do not treat as `false` and invert to `true`. |
| **Ordered comparison** | `amount <= approvedLimit` | Matching numeric type/currency unit and limit source. |
| **Set overlap** | `intersects(user.projects, resource.allowedProjects)` | Requires active/approved membership conditions. |
| **Existential** | `exists activeAssignment matching resource.projectId` | Handles lists of multiple assignments. |
| **Temporal** | `start <= now < end` | Compare instants, handle expiration accurately. |
| **Relationship** | `subject.id == resource.createdBy` | Resource must have a trusted, verified owner/creator. |

### 6.1. `AND` and `OR` Can Create Vulnerabilities Without Parentheses

Goal: allow only **active** users to read reports when they are the owner **or** belong to an approved unit.

~~~text
# Potentially wrong if AND/OR precedence differs from author's assumption:
active AND isOwner OR sameDepartment

# Safer and clearer intent:
active AND (isOwner OR sameDepartment)
~~~

If the first expression is parsed as `(active AND isOwner) OR sameDepartment`, a departed employee might still be permitted because `sameDepartment` evaluates true from stale data.

**Never rely on implicit operator precedence** across mixed operators. Write explicit parentheses, test all branches, and understand engine semantics.

### 6.2. `NOT` and Missing Values: Avoid Unintended Permission Grants

A condition like:

~~~text
NOT subject.suspended
~~~

can be dangerous if the source omits `suspended`, the library converts missing into `false`, and `NOT false` becomes `true`. For requirements needing a trusted state, define semantics explicitly:

~~~text
subject.suspended == false
AND subject.statusSource == trustedIdentityRegistry
AND subject.statusFreshEnough == true
~~~

This is conceptual pseudocode; missing/unknown handling must follow the engine contract. **Unknown, missing, and false are not automatically equivalent.**

### 6.3. Comparing Data Classification Hierarchies

Do not write:

~~~text
"SECRET" >= "CONFIDENTIAL"
~~~

using alphabetical ordering to evaluate clearance. Instead, use an **authoritative taxonomy**:

~~~text
CLASSIFICATION_RANK = {
  PUBLIC: 0,
  INTERNAL: 1,
  CONFIDENTIAL: 2,
  RESTRICTED: 3
}

subject.clearanceRank >= resource.classificationRank
~~~

This is an **illustrative taxonomy**; each organization must define its own levels, scopes, and training/authorization requirements. Some classification labels also carry **compartments** or access-purpose conditions that cannot be reduced to a single integer.

## 7. Attribute Sources: Sound Conditions Cannot Rely on Spoofed Data

For every field in a condition, define the **source of truth**, sync workflow, edit permissions, and effective timestamp.

| Attribute | Typical Good Source | Source Never to Trust Blindly |
| --- | --- | --- |
| Employment status | HRIS/contractor master verified by IAM. | Browser-editable cookies. |
| Tenant and identity mapping | IAM identity registry and account bindings. | Self-entered email domain. |
| Department, cost center | HRIS/designated organizational source. | Ownerless freeform profile text. |
| Role, entitlement | IGA/application permission registry. | Role list inside request body. |
| Assurance/MFA level | App-verified IdP session context. | Untrusted `X-MFA: true` HTTP header. |
| Resource owner/tenant | Controlled database/resource catalog. | Client-sent `ownerId` on GET resource. |
| Device posture | Verified device management/risk engine. | Self-asserted `compliant=true` string. |
| Time | Trusted backend clock. | User's local device clock. |
| Approval | Workflow with actor, validity, scope, audit. | A request comment saying “approved.” |

### 7.1. Attribute Lineage

A condition `department == resource.department` can look “true” yet be wrong if the department in the IdP is an out-of-date HRIS copy. Trace the lineage:

~~~text
HRIS employment/assignment
  -> IAM/IGA authoritative identity attributes
  -> IdP/Directory synchronization
  -> OIDC/SAML claims or PIP attribute lookup
  -> PDP decision input
  -> PEP enforcement
  -> Application readback / audit
~~~

Each step needs an **owner, source authentication mechanism, version/update timestamp, mapping, and sync-failure behavior**. A validly signed SSO claim proves the IdP issued the claim as of then; it **does not prove the attribute is still the latest** per HRIS.

### 7.2. `(iss, sub)` Pair and Target Accounts

In OIDC, subject `sub` is scoped within issuer `iss`. For applications federated with multiple IdPs/tenants, verify the **`(iss, sub)`** pair or equivalent account binding, rather than deciding solely by email.

Example:
- IAM identity: `person-2048`.
- IdP issuer/subject: `(https://login.example.invalid/workforce, idp-sub-991)`.
- SCIM User.id at ERP: `erp-user-88`.
- Target resource tenant: `tenant-vn`.

The policy condition `subject.tenantId == resource.tenantId` is valid only after the **subject identity is bound to the right tenant and ERP account**.

## 8. Evaluation Outcomes: Permit, Deny, NotApplicable, Indeterminate

Some ABAC engines/approaches, notably **XACML**, represent outcome types such as:

| Outcome | Interpretation | Example |
| --- | --- | --- |
| **Permit** | A policy or rule set under the combining algorithm allows. | Sufficient role, department, and MFA. |
| **Deny** | A rule/policy denies per engine semantics. | Account disabled or wrong tenant. |
| **NotApplicable** | Policy/rule does not apply to the request. | Reporting rule does not apply to payroll resources. |
| **Indeterminate** | Error or missing info prevents valid evaluation. | Unable to load essential HR status. |

**These four names are XACML model examples**, not a mandatory interface for Cedar, OPA/Rego, or every authorization library. A specific engine may return a boolean or another error structure.

### 8.1. From `NotApplicable` to Default Deny

If all rules are not applicable, a system designed with default deny **does not grant access**. Yet policy engines with different combining algorithms may handle `NotApplicable` differently. Clarify:
- Which rules are included in the decision?
- Is there a default rule that applies?
- What is the combining algorithm?
- Which statuses does the PEP accept?
- Are valid exceptions/break-glass paths defined?

Never write a PEP that “denies only when receiving literal `Deny`, and treats everything else as `Allow`.” `Indeterminate` must be handled safely without accidentally opening access.

### 8.2. Deny-Overrides and Permit-Overrides

Some engines provide **policy combining algorithms** like deny-overrides or permit-overrides. Example of two rules:

~~~text
Rule A: role FinanceReader -> Permit
Rule B: employmentStatus != ACTIVE -> Deny
~~~

If both apply to a Leaver, deny-overrides can yield Deny; permit-overrides may have different semantics. You cannot determine the final result by reading each rule in isolation.

**The organization must choose and test combining rules** so a “has role” rule never overrides mandatory guards like “account must be active, right tenant, resource in scope.” In complex policies, mandatory conditions should sit at a layer that broader permits cannot accidentally bypass.

## 9. Combining RBAC and ABAC in the Same Decision

**RBAC** groups permissions by role; **ABAC** refines decisions with subject, resource, and context data. Both can coexist:

~~~text
ALLOW only when:
  subject.accountActive
  AND rolePermissions(subject.roles).contains("report:read")
  AND subject.tenantId == resource.tenantId
  AND subject.department in resource.allowedDepartments
  AND authentication.assurance >= report.requiredAssurance
~~~

### 9.1. Role Hierarchy Does Not Bypass ABAC Scope

Suppose:
- `FinanceEditor >= FinanceReader`.
- `FinanceReader` holds permission `report:read`.
- Lan is assigned `FinanceEditor`.
- Lan belongs to `Finance-VN`, while the report belongs to `Finance-SG`.

Lan inherits `report:read`, yet the **department policy condition** can still deny the SG report. A senior role must never be interpreted as access to all resources sharing that permission.

### 9.2. Conditional Role Assignment vs. Runtime Conditions

Two common approaches:

1. **Provisioning-time condition:** IAM grants a role only when the user holds a valid assignment at grant time.
2. **Request-time condition:** the application/PDP checks conditions on **each request or specified session**, even when the role is already granted.

| Aspect | Provisioning-Time | Request-Time |
| --- | --- | --- |
| Decision data | HR/IGA state at grant time. | Subject/resource/context at access time. |
| Efficiency | Reduces runtime checks. | Constrains accurately by current context. |
| Risk | Permissions may linger if HR/role changes before connectors run. | PDP/PIP/caching can fail or add latency. |
| Example | Finance employee assigned `ReportReader`. | Reads only reports of matching department and tenant. |

**Combining both** is often necessary: grant minimal permissions in IAM, then enforce context at the resource. A runtime condition does not make keeping unjustified roles acceptable.

### 9.3. API Policies Must Be Enforced on Real Access Paths

A “policy” that merely hides buttons in the frontend is not enough. Users can still invoke APIs directly. PEPs must run at trusted server/gateway/resource layers, covering **batch, export, scheduled jobs, and secondary APIs** that produce the same business effect.

## 10. SoD, Business Relationships, and Policy Conditions

**Segregation of Duties (SoD)** requires separating conflicting responsibilities. ABAC conditions can examine **who created** vs. **who is approving** a transaction.

### 10.1. Per-Transaction Maker–Checker

~~~text
allowApprovePayment =
    subject.hasPermission("payment:approve")
    AND subject.accountActive
    AND resource.status == "PENDING_APPROVAL"
    AND resource.createdByIdentityId != subject.identityId
    AND resource.amount <= subject.approvalLimit
    AND subject.tenantId == resource.tenantId
    AND environment.authentication.recentAndStrong
~~~

`createdByIdentityId != subject.identityId` prevents **self-approval**. `createdBy` must be recorded by the system at transaction creation, not an editable client field. Approval limits need explicit currency/units and scopes.

**This does not replace static SoD or dynamic SoD** if policy also prohibits holding conflicting roles simultaneously or activating them in the same session. Both **role governance** and **transaction-level conditions** may be needed.

### 10.2. Manager Access Requires an Actual Relationship

A naive condition:

~~~text
subject.role == "Manager"
~~~

could allow viewing every employee's file. A more appropriate condition may require:

~~~text
subject.hasPermission("employee:review")
AND resource.employeeId in verifiedDirectOrDelegatedReports(subject.identityId)
AND resource.tenantId == subject.tenantId
AND delegation.isActiveAt(now)
~~~

In practice, policy must distinguish management tiers, direct/indirect reporting lines, time-bound delegations, sensitive data, and employee status. **Do not turn the HR org chart into blanket default access to all subordinates' data.**

## 11. Joiner Lifecycle: Conditions When a New Identity Activates

In **Joiner**, having an HRIS identity does not mean an account is eligible for every application. Typical conditions include:
- Identity verified/bound to the right account.
- Employment or sponsor relationship has taken effect.
- IdP/target account created and in the right state.
- MFA/authenticator enrollment meets policy.
- Role/assignment approved, free of SoD conflicts.
- Accurate resource/tenant/scope.

~~~mermaid
flowchart TD
    HR["HRIS / sponsor: Joiner event"] --> IAM["IAM: identity verification + effective dates"]
    IAM --> IDP["IdP: account + MFA"]
    IAM --> PROV["SCIM/API provisioning"]
    IDP --> SSO["SSO: verified authentication context"]
    PROV --> TARGET["Application User/Group/Role"]
    SSO --> PDP["ABAC PDP: policy conditions"]
    TARGET --> PDP
    PDP --> PEP["API PEP: allow/deny"]
    PEP --> AUD["Readback + audit"]
~~~

### 11.1. Pre-Start Date Condition Example

An employee has `effectiveFrom = 2026-12-01T00:00:00+07:00`. If they access on 25/11, the condition:

~~~text
now >= effectiveFrom
AND subject.accountActive
AND subject.onboardingComplete
~~~

may not yet be satisfied. That is a **correct policy denial**, not a bug to fix by removing `effectiveFrom`. If the business needs pre-start onboarding, define **narrow pre-start permissions** for needed resources and specific windows rather than opening all of production.

### 11.2. SCIM Does Not Automatically Convey All ABAC Attributes

**SCIM** standardizes Users/Groups and certain schemas/extensions, yet does not guarantee all applications support attributes such as clearance, device posture, risk, resource owner, or approval. Applications may need a separate PIP/API or additional mappings for conditions.

If `department` syncs from HRIS via IAM → SCIM, check the **target field, owner, freshness, and sync-failure behavior**. Never assume a successfully created User means conditions already have sufficient trusted data.

## 12. Mover: Policy Conditions Help Curb Old Rights Without Replacing Deprovisioning

**Mover** changes department, duties, position, or scope while identity/account may stay the same. Conditions can adjust permissions as soon as new attributes take effect—**if fresh data reaches the PDP/PEP in time**.

Example:
- Lan moves from `Operations` to `Finance`.
- Previously allowed to read Operations dashboards via `department == resource.department`.
- After effectiveAt, `subject.department` changes to Finance.
- PDP must deny Operations dashboards even if Lan still holds an SSO session.

### 12.1. Stale Attribute Risks

~~~mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS
    participant IAM as IAM/IGA
    participant IDP as IdP / Claim
    participant APP as Application / PDP
    HR->>IAM: Mover: Operations -> Finance, effectiveAt
    IAM->>IDP: Update authoritative attributes/groups
    Note over IDP,APP: Old sessions/tokens may still hold department=Operations
    APP->>APP: If trusting stale claims -> may ALLOW incorrectly
    IAM->>APP: Sync / invalidation / policy update
    APP->>APP: Re-evaluate with current attributes
    APP-->>HR: Reconcile old permissions blocked (via audit/workflow)
~~~

The diagram is conceptual. Not every application syncs attributes directly through the IdP; runtime PIPs, SCIM, or caches may be used. What matters is **defining maximum lifetime for old attributes**, invalidation mechanisms, and completion criteria.

### 12.2. Desired State and Residual Access

A Mover must compute:
- **KEEP:** permissions still needed by another active assignment.
- **REMOVE:** groups, roles, entitlements, and conditions no longer valid.
- **GRANT:** new permissions passing policy, approval, and SoD.

**A condition denying after department change is a useful safeguard**, yet **old roles/SCIM groups should not remain indefinitely**. If legacy groups/roles still grant rights in apps not sharing the same PDP, the user can still access elsewhere.

### 12.3. Multi-Assignment and Handover

If Lan continues time-bound approved Operations duties, conditions should check the **specific assignment, scope, and expiration** instead of keeping `department=Operations` pinned on the main profile. This avoids corrupting HR source data and lowers over-provisioning risk.

Handovers need an owner, duration, scope, SoD review, and post-expiration checks. For sensitive access, permit overlap only when policy allows.

## 13. Leaver: Employment Status Conditions and Access Revocation

When HRIS confirms a **Leaver** is effective, ABAC can enforce a mandatory condition:

~~~text
subject.lifecycleStatus == "ACTIVE"
AND subject.accountEnabled == true
AND now < subject.authorizedAccessEnd
~~~

This is a **necessary control when properly enforced**, yet **insufficient** to complete offboarding. Applications might not invoke the PDP once a session exists; old tokens may carry an `ACTIVE` claim; local accounts/API keys may operate independently of the IdP.

### 13.1. Access Paths That Must Be Checked

| Access Path | Risk | Control and Evidence |
| --- | --- | --- |
| **New login via IdP** | Account not disabled. | Verify IdP state, policy-compliant auth denial. |
| **Existing application session** | App does not re-evaluate account status. | Session revocation/re-auth and access-block verification where supported. |
| **Access/refresh token** | Token or refresh remains valid. | TTL, revocation/introspection/denylist where available, and resource server validation. |
| **Local account/password** | Bypasses SSO. | Disable/revoke at target per policy. |
| **Direct role/group grant** | Some systems do not share the same ABAC condition. | SCIM/API/manual deprovisioning and readback. |
| **Privileged account** | Secondary accounts, admin, or PAM sessions unrevoked. | Inventory/binding and dedicated privileged-access workflow. |
| **API key/secret** | Machine-to-machine paths or personal tokens still work. | Credential inventory and appropriate revocation. |

**Common mistake:** querying `GET /Users?filter=active eq false`, seeing the account inactive, and closing the ticket while API tokens still work. **User status, policy evaluation, and actual access are three distinct pieces of evidence.**

### 13.2. Do Not Turn Data Incidents into Access Grants

If a Leaver event is effective yet the PIP cannot fetch `employmentStatus`, an Indeterminate/unknown result can occur. Never let the PEP infer “not visibly disabled means active.” For sensitive paths, designs must guarantee **default-deny/fail-safe** whenever mandatory conditions cannot be verified.

## 14. Sessions, IdP/SSO, and Attribute Freshness

**SSO** (SAML/OIDC) authenticates users and can pass claims. **ABAC** uses those attributes in authorization, yet must examine **claim freshness and semantics**.

### 14.1. Token Claims Are a Snapshot

An OIDC ID token may contain information issued by the OP to the RP at a point in time. That **does not mean claims update after every HRIS change**. An access token may also carry snapshot groups/scopes for an API. If a resource server accepts self-validated JWTs until `exp` without runtime permission rechecks, Mover/Leaver changes may **not take effect immediately**.

Organizations must define:
- Token/session lifetime.
- When authorization re-checks attributes from fresh sources.
- Whether introspection, revocation, cache invalidation, or back-channel notifications exist.
- Which claims are trusted for sensitive decisions.
- Which actions require step-up or fresh state checks.

### 14.2. Authentication Conditions vs. Authorization Conditions

An IdP may apply **conditional access** to decide whether to permit login/MFA based on device or risk. The application has **ABAC policy conditions** to decide whether to allow viewing reports or approving payments. Both layers relate, yet do not replace each other.

Example:
- IdP authenticated successfully with phishing-resistant MFA.
- User belongs to Finance-VN.
- Report belongs to Finance-SG.
- Application still **Denies** due to data scope mismatch.

**Secure login does not prove all resources are accessible.** Conversely, someone with a valid role who has not completed mandatory MFA may still be denied sensitive operations.

### 14.3. Claim Mapping and Source Precedence

If an IdP claim says `department=Finance` while the app PIP holds `department=Operations`, policies need a **source precedence rule** or safe evaluation halt. Never arbitrarily pick the “more permissive” value just so the user can proceed. Synchronized sources require owners, versions, effectiveAt, and reconciliation.

## 15. Service Accounts, Workload Identities, and Policy Conditions

**Non-human identities** such as service accounts, jobs, apps, and workloads have different lifecycles from employees. They can use OAuth client credentials, certificates, workload federation, or managed identities to call APIs.

Example of a `billing-etl` job allowed to read report data when:

~~~text
subject.kind == "WORKLOAD"
AND subject.workloadId == "billing-etl"
AND subject.ownerTeam == "finance-platform"
AND subject.accountState == "ACTIVE"
AND action == "data:read"
AND resource.dataset in approvedDatasets("billing-etl")
AND environment.runtimeIdentityVerified
AND environment.environment == "production"
~~~

In the example, `runtimeIdentityVerified` must come from an actual trusted mechanism (such as workload identity federation and a token verified by the resource server), not a client-sent flag. `approvedDatasets` must come from approved permissions.

### 15.1. Owner Change Does Not Automatically Mean Workload Lockout

When an engineer owning a service undergoes Mover/Leaver:
1. Update/hand over authoritative ownership.
2. Revoke old personal administrative rights.
3. Assess credentials the departed person knew/could access; rotate/revoke as needed.
4. Retain the workload's roles and policy conditions if the service is still needed, while reviewing least privilege.
5. When the workload retires, deprovision identity, credentials, groups, and permissions; read back.

Do not write a condition `ownerEmployee.active == true` that disables an entire job when one person leaves **unless business policy requires it**. Better to manage an accountable owner team/sponsor, maintain handover workflows, and alert on orphaned service identities.

### 15.2. Do Not Mechanically Apply Human MFA to Workloads

A workload proving possession of a private key can authenticate strongly, yet **does not equate to human MFA**. Policy conditions should use subject-appropriate signals: `humanAuthAssurance` for humans; `workloadAttestation/trustBinding` for workloads where supported.

## 16. Designing Testable Policy Conditions

A policy condition must be **tested like security logic**, not just run against one test account. Test suites should cover positive, negative, missing, stale, boundary, conflict, and JML transitions.

### 16.1. Sample Policy: Reading Internal Reports

Suppose a reference policy:

~~~text
PERMIT report:read IF
  subject.type == HUMAN
  AND subject.employmentStatus == ACTIVE
  AND subject.tenantId == resource.tenantId
  AND "ReportReader" in subject.effectiveRoles
  AND (
       subject.department == resource.department
       OR hasValidDelegatedReportAccess(subject, resource, now)
  )
  AND subject.clearanceRank >= resource.classificationRank
  AND environment.authAssurance >= requiredAssurance(resource)
  AND attributesAreTrustedAndFresh(subject, resource, environment)
OTHERWISE DENY or UNRESOLVED according to the chosen policy model
~~~

The helpers are **illustrative logical functions**, not standard APIs of XACML, OPA/Rego, or Cedar. In practice, explicitly define output decisions, combining order, and PEP behavior.

### 16.2. Test Matrix

| Test | Distinguishing Input | Expected Result | Why It Matters |
| --- | --- | --- | --- |
| **T1 — valid** | Active user, matching tenant/department, sufficient role and MFA. | Permit. | Normal flow. |
| **T2 — wrong tenant** | Sufficient role, different tenant. | Deny. | Prevents cross-tenant access. |
| **T3 — missing role** | Same department, lacks role. | Deny. | ABAC does not silently bypass RBAC. |
| **T4 — Mover** | Department changed, report belongs to old unit. | Deny, barring valid delegation. | Prevents residual access. |
| **T5 — Leaver** | Employment status terminated. | Deny. | Offboarding control. |
| **T6 — missing status** | PIP returns no employment status. | Do not Permit; handle error safely. | Never treat unknown as active. |
| **T7 — weak MFA** | Assurance does not meet resource requirement. | Deny/step-up per policy. | AuthN control. |
| **T8 — expired delegation** | `now == effectiveUntil` with half-open interval. | Deny. | Time boundary. |
| **T9 — two assignments** | One valid assignment matching report, one expired. | Only valid scope Permitted. | Prevents over-granting/wrong revocation. |
| **T10 — data classification** | Clearance lower than resource. | Deny. | Protects sensitive data. |
| **T11 — stale token** | Old claim conflicts with new HRIS/PIP. | Do not continue false Permit; handle per freshness policy. | Prevents post-Mover/Leaver access. |
| **T12 — direct API** | Endpoint called outside frontend/portal. | Same decision as UI. | PEP must be server-side. |
| **T13 — batch/export** | Request aggregates multiple resources across scopes. | Only in-scope data or deny per design. | Blocks bulk data leakage. |
| **T14 — service identity** | Workload lacks human MFA yet has trust binding. | Follows separate workload policy. | Avoids conflating subject types. |

### 16.3. Property Tests and Regressions

Beyond concrete input tests, enforce **safety properties**:
- Adding a mandatory access-restricting condition must not **increase** the permitted request set unless combining policy intentionally changed with approval.
- Changing `employmentStatus` from ACTIVE to TERMINATED must not create a new Permit path outside defined exceptions.
- A user must not access another **tenant's** resource merely by changing a resource ID.
- If subject clearance decreases, access to high-classification resources must not increase.
- Expiration time conditions must flip outcomes accurately at the boundary.
- When adding a new resource attribute, missing schema or null must not automatically produce Permit.

**Regression tests** must run whenever policies, role mappings, data schemas, IdP claims, HRIS synchronization, or authorization libraries change, because an attribute-source change can alter condition results even when policy code stays unchanged.

## 17. Policies as Data: JSON and Pseudocode Examples

Many engines store policies as code, DSL, or structured JSON. The example below is an **illustrative internal schema**, not a specific product's standard format:

~~~json
{
  "policyId": "finance-report-read-v7",
  "version": 7,
  "effect": "PERMIT_IF_ALL",
  "target": {
    "resourceType": "FinancialReport",
    "action": "report:read"
  },
  "conditions": [
    { "attribute": "subject.accountActive", "op": "eq", "value": true },
    { "left": "subject.tenantId", "op": "eqAttribute", "right": "resource.tenantId" },
    { "attribute": "subject.effectiveRoles", "op": "contains", "value": "ReportReader" },
    { "left": "subject.department", "op": "eqAttribute", "right": "resource.department" },
    { "left": "subject.clearanceRank", "op": "gteAttribute", "right": "resource.classificationRank" }
  ],
  "metadata": {
    "owner": "finance-data-owner",
    "effectiveAt": "2026-12-01T00:00:00+07:00",
    "auditCategory": "SENSITIVE_DATA_ACCESS"
  }
}
~~~

### 17.1. Rego Policy Example for Conceptual Learning

A small example using **reference Rego style** to illustrate conditions for a normalized request:

~~~rego
package example.finance

default allow := false

allow if {
    input.subject.account_active == true
    input.subject.tenant_id == input.resource.tenant_id
    input.action == "report:read"
    "ReportReader" in input.subject.effective_roles
    input.subject.department == input.resource.department
    input.subject.clearance_rank >= input.resource.classification_rank
}
~~~

**Limitations of the example:** it describes only boolean policy logic and omits policy ownership, input validation, attribute freshness, JML effective dates, SoD, time, step-up, audit, and API enforcement paths. It does not verify identity or tokens; the app must construct `input` from trusted sources and enforce results. Exact syntax depends on Rego/OPA version and deployment conventions.

### 17.2. Safe Evaluation Flow Pseudocode

~~~text
function authorize(request):
    subject = authenticateAndResolveVerifiedIdentity(request)
    if subject cannot be resolved safely:
        return DENY

    resource = loadAuthoritativeResourceAttributes(request.resourceId)
    action = mapEndpointToBusinessAction(request)
    environment = collectVerifiedRuntimeSignals(request)

    attrs = attributeProvider.load(subject, resource, environment)
    if requiredAttributesMissingOrUntrusted(attrs):
        recordDecision("INDETERMINATE_OR_DENY", reason="ATTRIBUTES_UNAVAILABLE")
        return DENY

    if attributesPastFreshnessLimit(attrs):
        recordDecision("INDETERMINATE_OR_DENY", reason="STALE_ATTRIBUTES")
        return DENY

    decision = policyEngine.evaluate(
        subject=attrs.subject,
        resource=attrs.resource,
        action=action,
        environment=attrs.environment,
        policyVersion=activeApprovedVersion()
    )

    if decision is not explicitly PERMIT:
        recordDecision(decision, reason="POLICY_NOT_PERMITTED")
        return DENY

    applyRequiredObligationsOrDeny(decision)
    enforceResourceAndRowScope(resource, attrs)
    recordDecision("PERMIT", reason="POLICY_SATISFIED")
    return ALLOW
~~~

**Warning:** pseudocode does not replace an authorization framework. Real systems must manage race conditions between attribute reads, decisions, and resource writes (**TOCTOU**), caching, transaction boundaries, PDP outages, audit failures, obligations, and risk-appropriate consistency. Especially for transactional mutations, state/policy checks may be needed inside the transaction itself.

## 18. Governance, Auditing, and Explaining Decisions

A policy condition is hard to audit if nobody knows who owns it, where data came from, and which version each request used.

### 18.1. Required Policy Metadata

| Field | Meaning |
| --- | --- |
| `policyId`, `version` | Stable identifier and version. |
| Owner/approver | Person or group authorized to confirm the business rule. |
| Purpose / protected resources | Types of data/actions protected by the policy. |
| Trusted attribute sources | Specific HRIS, IAM, resource catalog, IdP, or PIP. |
| Required attribute schema | Data types, mandatory flags, namespaces, null behavior. |
| Freshness/TTL | Duration attributes may be reused before refresh. |
| Combining behavior | How deny/permit/not applicable/errors are handled. |
| Effective time | Policy activation time, workflow-governed rollback. |
| Test cases / coverage | Positive, negative, stale, missing, lifecycle boundary. |
| Deployment/verification evidence | Which PEPs enforce which version, plus test/readback results. |

### 18.2. Illustrative Audit Event

~~~json
{
  "eventId": "authz-decision-2026-1218",
  "timestamp": "2026-12-01T08:20:00+07:00",
  "correlationId": "api-flow-2048-171",
  "identityRef": "person-2048",
  "targetAccountRef": "finance-user-882",
  "resourceRef": "report-123",
  "action": "report:read",
  "policy": {
    "id": "finance-report-read-v7",
    "version": 7,
    "decision": "DENY",
    "reasonCode": "DEPARTMENT_SCOPE_MISMATCH"
  },
  "attributes": {
    "subjectSourceRef": "iam-directory-sync-812",
    "resourceSourceRef": "report-catalog",
    "subjectAttributesCheckedAt": "2026-12-01T08:19:59+07:00",
    "freshness": "ACCEPTED"
  },
  "enforcement": {
    "pep": "finance-report-api",
    "result": "REQUEST_BLOCKED"
  }
}
~~~

This is **illustrative internal JSON**, not an XACML/SCIM/OIDC schema. It separates **policy decision** from **enforcement outcome**. Do not log passwords, OTPs, private keys, full access/refresh tokens, full personal profiles, or unnecessary sensitive financial data. Log read access, retention, integrity, and detail levels must follow policy.

### 18.3. Explaining “Why Deny” Without Exposing Sensitive Rules

End users can receive a generic message: “You do not have permission to perform this operation.” Authorized support staff can view internal reason codes and policy versions. Public APIs should not dump all HRIS attributes, clearances, or risk assessments simply because a client asks for an explanation.

**Explaining decisions for audit** differs from **returning entire policies and profiles in HTTP responses**.

## 19. Common Design Flaws and Fixes

| Flaw | Consequence | Fix |
| --- | --- | --- |
| Trusting client-sent `department`. | User self-expands data scope. | Attributes from verified HRIS/IdP/PIP. |
| Comparing clearance as alphabetical strings. | Wrong classification tier access. | Explicit taxonomy and typed comparison. |
| Using `NOT suspended` when attribute missing. | Missing easily becomes Permit. | Explicit missing/unknown semantics, fail-safe. |
| Writing `active AND isOwner OR sameDepartment` unparenthesized. | Leavers can still be permitted via one branch. | Group conditions and test every branch. |
| Checking only role, ignoring resource tenant. | IDOR/BOLA, cross-tenant leaks. | Object-level authorization at PEP. |
| Enforcing conditions only in UI. | APIs remain open. | Server-side enforcement on all endpoints. |
| Treating IdP login success as permission to view all data. | Confusing AuthN with AuthZ. | RBAC/ABAC at applications and resources. |
| Trusting stale SSO claims after Mover. | Accessing old department's data. | Freshness, cache invalidation, reconciliation. |
| Disabling IdP without managing target sessions/tokens. | Leavers keep access paths. | Deprovision and verify actual access. |
| Permitting on PDP/PIP timeout. | Fail-open. | Approved default deny/handling, separate break-glass. |
| Combining permit/deny without clear semantics. | Unintended permission grants. | Policy combining and conflict tests. |
| Omitting transaction-level SoD. | Creator self-approves transactions. | Check creator/approver and workflow state. |
| Ignoring multi-assignment and expiration. | Wrongly revoking active rights or retaining expired ones. | Assignment sources, effective windows, owners. |
| Treating SCIM User/Group as sufficient for all ABAC attributes. | Conditions lack data/owners. | Schema mapping, PIP, and attribute governance. |
| Blocking workloads just because human owner left. | Disrupts legitimate services. | Owner handover and separate service lifecycle. |
| Logging only “Policy Permit” without enforcement. | Does not prove actual access was enforced properly. | Decision + PEP outcome, policy version, correlation. |
| Testing only complete-data cases. | Unknown/missing/stale creates holes. | Negative/boundary/regression tests. |

## 20. End-to-End Scenario: Financial Reports and Role Transfer

**Context:** An enterprise has IdP SSO, IAM/IGA, HRIS, and the **Finance Reports** app. User Lan has IAM identity `person-2048`, application account `finance-user-882`, role `ReportReader`, and current department `Operations`. Report `report-123` belongs to `Operations`, classification `INTERNAL`.

### 20.1. Before Mover

Data:
- `subject.employmentStatus = ACTIVE`.
- `subject.department = Operations`.
- `resource.department = Operations`.
- `subject.roles` includes `ReportReader`.
- `subject.tenantId == resource.tenantId`.
- MFA/session satisfies policy.

Reference outcome: **Permit**, provided all other requirements pass and PEP enforces at the API.

### 20.2. At Mover Time

HRIS confirms Lan transfers to Finance at `2026-12-01T00:00:00+07:00`. IAM updates desired access; SCIM/group provisioning updates related roles; PIP updates department.

After the change:
- `subject.department = Finance`.
- `resource.department = Operations`.
- `subject.roles` may still contain a `ReportReader` role appropriate for Finance.
- Condition `subject.department == resource.department` becomes **false** for `report-123`.

The application must **Deny** requests to read Operations reports even though Lan remains signed in via SSO. IAM must also review old entitlements and sessions/tokens so other paths lose Operations access.

### 20.3. Failure Mode: Stale SSO Claim

If a token issued pre-Mover still holds `department=Operations` and the app trusts that claim without checking freshness, policy can return a **false Permit**. Solutions must fit the architecture:
- Shorten token acceptance lifetime or require revalidation.
- Query fresh attributes from a trusted PIP for sensitive requests.
- Use supported session/policy invalidation or revocation mechanisms.
- Track effective times, sync latency, and remediation.
- Verify via requests to old reports that access is blocked.

One cannot claim every IdP/application supports instant revocation; design lifetimes and controls around real capabilities.

### 20.4. Subsequent Leaver

When Lan leaves, HRIS marks her status no longer active. Mandatory conditions must Deny, and IdP blocks new logins. Yet IAM must still verify application sessions, local accounts, API tokens, and target permissions before concluding **no residual access remains**.

### 20.5. Service Owner Change

Finance Reports also runs a `report-scheduler` workload managed by an employee. When that owner leaves, the workload can keep accessing its authorized dataset if a new owner and valid policy exist, while the departed person's admin permissions/credentials are revoked. **Never mix human `employmentStatus` conditions with service identity conditions.**

## 21. Operational Metrics and Checklist

### 21.1. Metrics to Track

| Metric | Reference Measurement | Common Measurement Pitfall |
| --- | --- | --- |
| **Policy condition coverage** | Percentage of sensitive actions/resources with PEP checking approved policies. | Checking only UI or main API, skipping export/batch. |
| **Trusted attribute coverage** | Percentage of critical conditions using attributes with clear sources, owners, schemas. | Assuming every SSO claim is fresh and matches HRIS. |
| **Attribute freshness violation** | Decisions using attributes past TTL or conflicting with authoritative source. | Failing to distinguish valid caches from policy-violating staleness. |
| **Deny-on-unknown compliance** | Percentage of critical-data errors handled with non-Permit. | Skipping PDP/PIP timeout cases. |
| **Cross-tenant authorization tests** | Cases changing resource ID/tenant blocked properly. | Testing only one URL or one user. |
| **Mover revocation latency** | Time from when old rights must end until actual access is blocked. | Counting only HRIS update or connector HTTP 200. |
| **Leaver access closure** | Percentage of mandatory access paths verified blocked. | Treating IdP disable as enough. |
| **Policy regression pass rate** | Positive/negative/boundary tests passing on new version. | Running tests only for Permit cases. |
| **Decision–enforcement mismatch** | Cases where PDP Denied yet request succeeded, or wrong scope applied. | Logging decisions without measuring PEP outcomes. |
| **SoD violations detected** | Role/transaction conflicts detected in scope. | Checking only direct roles, missing transaction relations. |

There is **no single threshold** suited to all organizations. Set revocation deadlines and monitoring intensity according to **resource sensitivity, privilege level, compliance requirements, and business risk**.

### 21.2. Policy Condition Design and Operations Checklist

- [ ] Clearly define subject, resource, action, and environment; never conflate AuthN with AuthZ.
- [ ] Every essential attribute has a source of truth, owner, data type, namespace, and freshness rule.
- [ ] Identity/account binding maps to the right person and tenant; never rely solely on email or employee number.
- [ ] Resource attributes come from trusted systems; block IDOR/BOLA and cross-tenant access.
- [ ] Boolean logic uses clear parentheses so `AND/OR/NOT` never creates an allow branch lacking active status.
- [ ] Missing/null/unknown/Indeterminate never turns into Permit due to code or config bugs.
- [ ] Classification/clearance has a valid hierarchy/compartments, avoiding arbitrary string comparisons.
- [ ] Time, effectiveFrom/effectiveUntil, timezones, and expirations have boundary tests.
- [ ] Combining behavior, default deny, and PDP/PIP unavailable handling are defined.
- [ ] Both RBAC roles/permissions and ABAC scopes must hold; SoD checked at appropriate levels.
- [ ] Policies are enforced server-side/PEP across UI, API, export, batch, and real resources.
- [ ] IdP/SSO claims are verified and stale attribute/session cases are handled.
- [ ] SCIM provisioning, target permissions, and readback are kept distinct from policy condition results.
- [ ] Joiner gains access at the right milestone; Mover drops old rights while honoring other assignments; Leaver blocks all mandatory paths.
- [ ] Service/workload identities have separate owners, trust bindings, policies, and lifecycles.
- [ ] Tests cover Permit/Deny, wrong tenant, stale/missing, time boundaries, mixed assignments, overrides, SoD, and API bypass.
- [ ] Policies have versions, approvals, owners, and audits; logs omit credentials and unnecessary PII.
- [ ] Reconciliation verifies **actual effective access**, not closing tickets solely because a policy was saved or IdP disabled.

## 22. Practice Exercises

### 22.1. Scenario A — Wrong Operator Precedence

A developer writes `active AND isOwner OR sameDepartment`. An employee just Leavered, yet `sameDepartment=true` because department data has not updated. Explain why the condition could Permit and rewrite the expression with parentheses so **`active` is always mandatory**.

### 22.2. Scenario B — Missing Attribute

The PIP times out and does not return `employmentStatus`. The app uses `NOT suspended` and treats missing as `false`. Identify the fail-open bug, distinguish **unknown, false, NotApplicable, Indeterminate**, and propose a safe decision.

### 22.3. Scenario C — Report Belonging to Another Tenant

A user has `ReportReader` and full MFA. They change the path from `/reports/123` to `/reports/124` (another tenant's report). Which attributes must come from the resource store? At which step must the PEP block to prevent IDOR/BOLA?

### 22.4. Scenario D — Mover with Two Assignments

Lan transfers to Finance yet is approved to support an Operations project for 14 days. Design a condition checking **active assignment + resource project + scope + expiration** without overwriting her primary department or opening all of Operations.

### 22.5. Scenario E — Self-Approving Payments

A Manager holds the `PaymentApprover` role and previously created a transaction themselves. Write a condition using `resource.createdByIdentityId != subject.identityId`, approval limit, transaction state, and tenant; list what SoD checks are still needed outside the condition.

### 22.6. Scenario F — Stale SSO Token

The IdP received the Mover from HRIS, yet a token still carries `department=Operations`. Explain why a valid token signature does not guarantee fresh data, and propose PIP freshness/token/session controls to stop residual access.

### 22.7. Scenario G — Workload Owner Leaver

The owner of `billing-etl` leaves the company. A condition uses `ownerEmployee.active` to block all workload requests. Assess the operational impact, separate personal permissions from workload permissions, and propose owner handover/credential rotation and a suitable policy.

### 22.8. Scenario H — PDP Permits Yet Data Still Leaks

The PDP returns Permit for `report:read` for someone in Finance-VN, yet the API query does not filter by department and returns Finance-SG reports too. Point out the flaw in **PEP/resource query enforcement** and how to test real outcomes, including exports and pagination.

**Key takeaway:** **Policy conditions express the constraints of an ABAC decision**, using **subject, resource, action, and environment** attributes from authoritative sources. Safe policies handle **missing/unknown, logical precedence, time, JML state, SoD, data scope, and attribute freshness**, with a **PDP deciding and a PEP enforcing**. Within IAM, conditions cooperate with **RBAC, IdP/SSO, and SCIM**, yet never replace **provisioning/deprovisioning, session/token controls, target-application reconciliation, and audit evidence**.
