# Permissions in RBAC and IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners can:

1. Explain **permissions** in Role-Based Access Control (RBAC), distinguishing them from **identity, account, role, entitlement, group, policy**, and access-time authorization decisions.
2. Model permissions by **action**, **resource**, **scope**, and required conditions; avoid conflating permissions with screen names or job titles.
3. Understand **user–role** and **role–permission** relations, the role of role inheritance, and how to compute **effective permissions** under the deployed policy.
4. Design a permission catalog with stable identifiers, owners, risk levels, clear semantics, versions, and mappings to APIs, data, or business operations.
5. Apply **least privilege**, **separation of duties (SoD)**, default deny, and privilege controls to reduce over-provisioning.
6. Link permissions to the **Joiner–Mover–Leaver** lifecycle, IdP/SSO, SCIM, directory groups, PAM, and service accounts.
7. Distinguish permissions asserted in tokens from **permissions actually allowed by the backend**, handle stale caches, and revoke access on time.
8. Build auditing, reconciliation of **desired vs. actual permissions**, exception governance, and tests to detect **residual access**.

## 1. What Is a Permission in RBAC?

A **permission** is an authorization allowing **one or a defined group of operations** to be performed on **a defined resource** in a system. In RBAC, permissions are typically attached to **roles**, while users or accounts are assigned to appropriate roles. The authorization system uses these assignments along with active conditions to decide whether a request is allowed.

Examples in an invoicing system:

- `invoice.read`: read invoices within the permitted scope.
- `invoice.create`: create an invoice.
- `invoice.approve`: approve an invoice per policy.
- `invoice.export`: export invoice data.
- `invoice.refund`: perform a refund operation.

The strings above are **application-designed illustrative identifiers**, not universal RBAC standard permission names.

An employee in the `InvoiceViewer` role may receive `invoice.read`; a manager approved for `InvoiceApprover` may additionally receive `invoice.approve`. However, a role containing `invoice.approve` **is not sufficient by itself** to let a manager approve an invoice they created if the workflow enforces SoD or scope limits.

Key point:

> **Permissions describe permitted actions; roles bundle permissions by responsibility; accounts/identities are assigned roles; authorization evaluates permissions and conditions at request time.**

### 1.1. Do Not Equate Permissions with Sign-In Access

An account may sign in successfully through IdP and SSO yet still be denied every sensitive operation if it lacks the needed permissions. Conversely, a permission stored in a database on an account that has been **disabled** due to Leaver must not remain a valid access path.

Example:

```text
Authentication:
  Lan logged in via IdP + MFA.

Role assignment:
  Lan → InvoiceViewer

Role-permission assignment:
  InvoiceViewer → invoice.read

Authorization:
  Lan requests POST /invoices/42/approve
  Required permission: invoice.approve
  Result: DENY
```

A properly secured system must verify **valid authentication, account status, permission, scope, and relevant conditions**—not merely that the user has a session.

### 1.2. Common Terminology

| Term | Meaning | Example |
|---|---|---|
| **Identity** | Cross-system governed identity | `IDN-2048` |
| **Account** | Specific principal/account in IdP or application | `crm-user-781` |
| **Role** | Set of permissions tied to a function/responsibility | `InvoiceApprover` |
| **Permission** | Right to perform an operation on a resource | `invoice.approve` |
| **Entitlement** | Unit of access granted/governed by a system | App role, group, permission grant |
| **Group** | Collection of principals or nested groups | `grp-finance-approvers` |
| **Scope** | Resource/action boundaries where access applies | Unit A, Project B, team invoices |
| **Policy** | Decision rules/conditions for granting or using access | Block on Leaver, enforce SoD |
| **Effective permission** | Actual permission after evaluating roles, hierarchy, deny, scope, and conditions | Can approve invoices belonging to Unit A |

**Entitlement** is a broad governance term: an entitlement in SaaS can be a role, group, license, or standalone right. Not every entitlement is represented identically to an application permission.

## 2. Foundational RBAC Model

RBAC structures authorization paths through relations among users, roles, and permissions:

```mermaid
flowchart LR
    U["Identity / Account: Lan"]
    R1["Role: InvoiceViewer"]
    R2["Role: InvoiceApprover"]
    P1["Permission: invoice.read"]
    P2["Permission: invoice.approve"]
    P3["Permission: invoice.export"]
    RES["Resource: Invoice"]
    U -->|"User–Role Assignment"| R1
    U -->|"User–Role Assignment"| R2
    R1 -->|"Role–Permission Assignment"| P1
    R2 -->|"Role–Permission Assignment"| P1
    R2 -->|"Role–Permission Assignment"| P2
    P1 --> RES
    P2 --> RES
    P3 --> RES
```

Two common relations:

- **UA (User Assignment):** which users/accounts are assigned to which roles.
- **PA (Permission Assignment):** which permissions belong to which roles.

Conceptually:

```text
Users        = {Lan, An, Binh}
Roles        = {InvoiceViewer, InvoiceApprover}
Permissions  = {invoice.read, invoice.create, invoice.approve}

UA = {
  (Lan, InvoiceViewer),
  (An, InvoiceApprover)
}

PA = {
  (InvoiceViewer, invoice.read),
  (InvoiceApprover, invoice.read),
  (InvoiceApprover, invoice.approve)
}

effectivePermissions(Lan) = {invoice.read}
effectivePermissions(An)  = {invoice.read, invoice.approve}
```

This example shows **RBAC without hierarchy, deny rules, or extra conditions**. Real application outcomes can differ due to scope, disabled accounts, unactivated roles, expired approvals, SoD, or additional policies.

### 2.1. A Role Is Not a Department

A department is an **HR attribute**; a role is a **grouping of responsibilities/permissions** designed for access control.

For example, Finance department staff may include data-entry clerks, controllers, approvers, and report-only viewers. Assigning everyone `FinanceAllAccess` simply because they share a department easily over-provisions access.

Design permissions around **actual business capabilities**, then assign roles matching job duties, approvals, and SoD. Department attributes can help determine **who is eligible to request a role**, without automatically bypassing approval.

### 2.2. A Group Is Not a Permission

A directory group can serve as a distribution vehicle for roles or app assignments:

```text
HR / IAM:
  Lan is eligible to access the invoicing app

Directory:
  Lan belongs to grp-invoice-viewers

IdP / Provisioning:
  grp-invoice-viewers → app role InvoiceViewer

Application:
  InvoiceViewer → invoice.read
```

If the group is removed in the directory while an app-local role or old session remains active, access may not yet be revoked. Therefore, trace **group → role → permission → authorization decision**, rather than checking only a group list.

## 3. Designing Permissions by Action and Resource

A permission should describe what is permitted **clearly enough for developers, approvers, and auditors to share the exact same understanding**.

### 3.1. Actions

Common action categories:

| Category | Example Permission | Typical Risk |
|---|---|---|
| **Read** | `customer.read` | Personal data exposure |
| **Create** | `invoice.create` | Creating fraudulent transactions |
| **Update** | `customer.update` | Modifying records erroneously |
| **Delete** | `invoice.delete` | Loss of data and evidence |
| **Approve** | `invoice.approve` | Self-approving transactions |
| **Export** | `customer.export` | Bulk data exfiltration |
| **Manage access** | `iam.role.assign` | Privilege escalation |
| **Manage credentials** | `iam.credential.rotate` | Controlling another principal's access |
| **Operate infrastructure** | `deployment.release` | Production changes |
| **Audit/read security** | `audit.events.read` | Reading sensitive logs |

Do not assume `read` is low-risk in every system: reading medical records, secret keys, or customer lists can still be highly sensitive. Similarly, `export` usually needs to be separated from `read` because the impact differs.

### 3.2. Resources

A resource can be:

- An object type: Invoice, Customer, Report, Deployment.
- A specific instance: Invoice `INV-0042`.
- A set of objects: invoices belonging to Branch A.
- An API operation: an action mapped to an enforced endpoint.
- An administrative capability: assigning roles, viewing audits, managing policies.
- A batch task or special function, such as approving transactions above a threshold.

Not every permission needs a resource instance ID in its name. In practice, design **action-level permissions** and use scopes/conditions to restrict specific objects; avoid creating a `invoice.read.000001` permission per invoice when the system holds millions of invoices.

### 3.3. Capability-Based Permissions vs. Screen Names

Comparison:

| Weak Design | Problem | Better Design |
|---|---|---|
| `MENU_12` | Does not state what the permission does | `invoice.read` |
| `ADMIN` | Overly broad bundle, unclear actions | Split `user.manage`, `role.assign`, `audit.read` |
| `BUTTON_APPROVE` | Tied only to UI, easy to bypass via API | `invoice.approve` in backend |
| `FINANCE_ACCESS` | Unclear whether read, edit, or approve | `expense.read`, `expense.submit`, `expense.approve` |
| `SUPER_USER_ALL` | Fails least privilege | Specific permissions + controlled admin role |
| `ANY_RESOURCE_READ` | Can expose out-of-scope data | `report.read` with explicit scope boundaries |

A good permission is not only readable; it must also **have an enforcement contract**: which endpoint/service/data query applies, which actions are accepted, and which cases must be denied.

### 3.4. Naming Conventions

A catalog might use an illustrative convention:

```text
<resource>.<action>

customer.read
customer.update
invoice.read
invoice.create
invoice.approve
invoice.export
iam.role.assign
iam.policy.update
audit.events.read
```

There is no single mandatory RBAC naming convention across all organizations. What matters is **consistency**, never reusing the same permission ID for a new meaning with different impact, and versioning changes.

## 4. Scope and Conditions: Permission Is Not the Entire Decision

An easily overlooked question: **"Which invoices can be read?"** Having `invoice.read` without scope might cause an application to expose all invoices when the business requirement is only reading one's own department's invoices.

### 4.1. Three Layers of Authorization

1. **Is the action allowed?** For example, the role contains `invoice.read`.
2. **Is the resource within allowed scope?** For example, the invoice belongs to a branch the user manages.
3. **Does the current context meet other conditions?** For example, active identity, enabled account, sufficient MFA assurance, and no SoD conflict.

Illustrative policy:

```text
ALLOW(subject, action, invoice, context) WHEN
    subject.identityLifecycle == ACTIVE
    AND subject.accountState == ENABLED
    AND subject.effectivePermissions CONTAINS "invoice.approve"
    AND subject.allowedBranchIds CONTAINS invoice.branchId
    AND invoice.createdByIdentityId != subject.identityId
    AND invoice.status == SUBMITTED
    AND context.authenticationAssuranceMeetsPolicy
```

This is **pseudocode**, not standard syntax for a specific policy engine. Here, the permission comes from RBAC, while branch, invoice status, and creator constraints are **attribute-based/contextual**.

### 4.2. RBAC and ABAC Complement Each Other

**RBAC** is easy to govern when relatively stable jobs are modeled as roles. **ABAC** helps decide access on specific objects using attributes of the principal, resource, action, and environment.

Example:

- RBAC: `InvoiceApprover` contains `invoice.approve`.
- ABAC: may only approve invoices belonging to an assigned `branchId`, unlocked, and not created by oneself.
- Lifecycle guard: account must be active.
- MFA step-up: high-value transactions require recent authentication.
- SoD: the creator cannot self-approve a given transaction.

Do not try to encode every condition as thousands of roles like `InvoiceApprover_Branch42_AmountUnder10000_WeekdayOnly`, which risks **role explosion** and complicates auditing.

### 4.3. Scope Requires Clarity at Grant and Enforcement

Two common patterns:

- **Scoped role/permission assignment**: `InvoiceApprover` for Branch A.
- **Unscoped role assignment, scope fetched from a governed source**: `InvoiceApprover` role plus branch list confirmed by HR/IGA or the business app.

Neither pattern is safe if the scope can be tampered with by the client. The backend must retrieve scope from a trusted source and check the target object at decision time.

## 5. Role–Permission Assignment and Effective Permissions

### 5.1. Assigning Permissions to Roles

Roles should be managed as business-meaningful permission sets. Example:

| Role | Illustrative Permissions | Purpose |
|---|---|---|
| `InvoiceViewer` | `invoice.read` | View invoices within scope |
| `InvoiceCreator` | `invoice.read`, `invoice.create` | Prepare invoices |
| `InvoiceApprover` | `invoice.read`, `invoice.approve` | Approve invoices |
| `FinanceExporter` | `invoice.read`, `invoice.export` | Export reports |
| `IAMRoleReviewer` | `iam.role.read`, `iam.role.review` | Review roles and memberships |
| `IAMRoleAdministrator` | `iam.role.read`, `iam.role.assign` | Assign roles via controlled workflow |

A role can contain multiple permissions, and the same permission can belong to multiple roles. Adding `invoice.export` to `InvoiceViewer` does not just edit a catalog entry; it **elevates privileges for everyone currently holding that role**. This change requires blast-radius assessment.

### 5.2. Effective Permissions Are a Union of Grants—and More

In a basic RBAC model without denies/constraints, an account's effective permissions are the union of permissions from assigned and currently activated roles:

```text
AssignedRoles(Lan) =
  {InvoiceViewer, FinanceExporter}

Permissions(InvoiceViewer) =
  {invoice.read}

Permissions(FinanceExporter) =
  {invoice.read, invoice.export}

CandidatePermissions(Lan) =
  {invoice.read, invoice.export}
```

Moving from **CandidatePermissions** to **ALLOWED** requires additional checks on account status, session, tenant, scope, SoD, and application policies.

If an application has **explicit deny** or policy precedence rules, the deny/allow evaluation order must be clearly designed; **basic RBAC does not define a single universal deny semantics for all systems**.

### 5.3. Role Hierarchy

Some RBAC models support **role hierarchy**, where a senior role inherits permissions from junior roles along defined edges.

Example:

```mermaid
flowchart TD
    R0["InvoiceViewer"]
    R1["InvoiceCreator"]
    R2["InvoiceApprover"]
    P0["invoice.read"]
    P1["invoice.create"]
    P2["invoice.approve"]
    R1 -->|"Inherits"| R0
    R2 -->|"Inherits"| R0
    R0 --> P0
    R1 --> P1
    R2 --> P2
```

**Role hierarchy does not necessarily match the org chart / HR reporting lines.** A manager does not automatically hold every permission of subordinates across every business function.

When implementing role hierarchy, verify:

- Which owner approves permitted inheritance edges?
- Are there cycles or overly deep inheritance trees?
- Does a senior role accidentally inherit sensitive export/delete rights?
- Does SoD evaluate inherited permissions, not just direct roles?
- When changing a child role, who is affected through senior roles?
- Do the application, IdP, and IGA interpret the hierarchy identically?

### 5.4. Assigned Roles Differ from Active Roles

Some RBAC models distinguish **assigned roles** from **active roles** within a session. A user may be assigned both a data-entry role and a report-reader role yet activate only the role needed for a specific context, if the platform supports it.

This capability can support least privilege and dynamic SoD. However, not all SaaS/IdP platforms support session role activation. In systems with static group claims only, other controls are needed for sensitive role usage.

## 6. Separation of Duties: Conflicting Permissions

### 6.1. Static SoD and Dynamic SoD

**Separation of Duties (SoD)** reduces the risk of one person completing all steps of a sensitive process alone.

- **Static SoD (SSoD):** restricts **simultaneous assignment** of conflicting roles/permissions per policy.
- **Dynamic SoD (DSoD):** may permit assigning multiple roles while **forbidding simultaneous activation or use** in the same session/transaction per policy.

For example: the **creator** and **approver** of an invoice must not be the same subject in that transaction, even if across different transactions the person is permitted to perform either role under policy.

| Conflict | Risk | Control |
|---|---|---|
| `payment.create` and `payment.approve` | Self-creating and self-approving payouts | Role- or transaction-based SoD |
| `user.create` and `role.assign.admin` | Creating an account and self-granting admin | Dual control, approval, audit |
| `audit.log.manage` and `audit.log.review` | Covering tracks and self-auditing | Separating ops/audit duties |
| `source.code.merge` and `production.deploy` | Pushing unreviewed code to production | Reviews, pipeline approvals, and JIT |
| `vendor.create` and `vendor.payment.approve` | Creating fictitious vendors and paying them | Segregation + business checks |

SoD can be enforced at **role assignment**, **permission evaluation**, or **business workflow**. Blocking only two differently named roles might miss a third role containing both conflicting permissions.

### 6.2. SoD Must Evaluate Effective Permissions

If Lan holds `payment.create` from Role A and inherits `payment.approve` from Role B, checking only direct roles misses the conflict.

A safe check evaluates:

1. Directly assigned roles.
2. Inherited roles and activatable roles.
3. Actual permissions from role-to-permission mappings.
4. Direct grants outside RBAC if the app allows them.
5. Scope and business conditions.
6. Approved exceptions, time limits, and monitoring.

**SoD is not merely a UI rule on the access-request screen.** The backend must block conflicting actions where transactions occur.

### 6.3. Break-Glass and Exceptions

Special operational situations require elevated access. Use **break-glass/PAM/JIT** mechanisms with:

- Emergency reason and justification.
- Approver or dual control per policy.
- Bounded systems, permissions, and time window.
- Strong MFA and user verification.
- Session/audit logging, alerting, and post-incident review.
- Automatic revocation upon expiry.

Do not grant a permanent `SuperAdmin` role merely to resolve a one-off emergency operation.

## 7. Designing a Governable Permission Catalog

Permissions should not exist only as scattered strings in source code. Multi-application systems need a catalog and ownership clear enough for lifecycle governance.

### 7.1. Suggested Metadata

| Field | Meaning |
|---|---|
| `permissionId` | Stable identifier, unique within defined scope |
| `displayName` | Friendly name for business managers |
| `description` | Permitted action and resource |
| `applicationId` / `tenantId` | Applicable system/scope |
| `resourceType` | Resource type |
| `action` | Permitted action |
| `scopeModel` | Constraint model: own, branch, project, global... |
| `riskClass` | Sensitivity level |
| `businessOwner` | Unit accountable for permission semantics |
| `technicalOwner` | Unit implementing enforcement |
| `approvalPolicyId` | Approval policy on assignment |
| `sodConflictSet` | Conflicting permissions/roles |
| `lifecycleState` | Draft, active, deprecated, retired |
| `policyVersion` | Approved definition version |
| `enforcementPoints` | APIs/services/batches/UIs that must check it |

Illustrative catalog JSON (not a SCIM schema):

```json
{
  "permissionId": "invoice.approve",
  "applicationId": "INVOICE_SERVICE",
  "resourceType": "Invoice",
  "action": "APPROVE",
  "scopeModel": "APPROVED_BRANCHES",
  "riskClass": "HIGH",
  "businessOwner": "FINANCE-CONTROL",
  "technicalOwner": "INVOICE-PLATFORM",
  "approvalPolicyId": "finance-approver-v3",
  "sodConflictSet": ["invoice.create.same_record"],
  "requiresFreshMfa": true,
  "lifecycleState": "ACTIVE",
  "policyVersion": "permission-catalog-v5",
  "enforcementPoints": [
    "POST /api/invoices/{id}/approve"
  ]
}
```

Do not copy this schema verbatim into production without defining actual IDs, scopes, API contracts, and policies.

### 7.2. Permission Versioning

Changing a display name from `Invoice Approve` to `Approve Invoice` may just be metadata; changing `invoice.approve` to **also allow exporting an entire branch's data** is a significant expansion of privilege.

Principles:

- **Do not alter permission semantics without re-evaluating current holders.**
- If a permission expands scope significantly, consider creating a new permission.
- Record changelogs and owner approvals.
- Compute impact on all roles, groups, principals, and APIs.
- Avoid deleting old permissions before app and policy migrations finish.
- Maintain deprecated/retired states, migration schedules, and residual access checks.

### 7.3. Avoiding Permission Explosion

Creating a permission per data record or per UI button makes access hard to govern. Separate:

- **Stable capabilities**: `invoice.read`.
- **Scope/attributes**: branch, owner, transaction state.
- **Per-request conditions**: time, action type, MFA, risk.
- **Short-lived grants**: JIT/PAM or temporary approval workflows.

RBAC fits managing stable permission structures; ABAC or relationship-based policies handle dynamic data-level limits.

## 8. Granting Permissions Across the Joiner–Mover–Leaver Lifecycle

Permissions are not immutable over the lifespan of an account. **HR sources, job roles, approvals, and lifecycle states** determine when permissions are granted, modified, or revoked.

```mermaid
sequenceDiagram
    participant HR as HRIS / Contractor Source
    participant IAM as IAM / IGA
    participant R as Role & Permission Catalog
    participant IDP as IdP / Directory
    participant APP as Application / PDP-PEP
    participant AUD as Audit & Reconciliation

    HR->>IAM: Joiner/Mover/Leaver event + version + effectiveAt
    IAM->>R: Compute desired roles/permissions + SoD
    R-->>IAM: Policy/approval result
    IAM->>IDP: Provision/disable account and groups
    IAM->>APP: Provision/revoke role or entitlement
    APP-->>IAM: API result
    IAM->>APP: Read back actual effective access
    IDP-->>AUD: IdP account/group state
    APP-->>AUD: Application role/permission/session state
    IAM->>AUD: Audit and exceptions
```

### 8.1. Joiner: Baseline Permissions and Activation Conditions

In Joiner, HRIS or contractor sources send new-hire details; IAM performs identity correlation, proofing checks, and calculates needed permissions.

A sound flow:

1. Confirm identity, account, and HR engagement from authoritative sources.
2. Verify start date, worker type, position, sponsor, and required proofing.
3. Grant genuinely necessary **birthright roles/permissions** for eligible worker groups.
4. Separate additional approval-required rights from baseline access.
5. Verify SoD and MFA/device requirements before activating sensitive permissions.
6. Sync via IdP groups/SCIM/app connectors as supported.
7. Read back effective permissions in target systems before marking verified.

For example, a new employee may read the internal handbook, but **does not automatically receive permission to export financial reports or create admin accounts** simply by working at the organization.

### 8.2. Mover: Revoking Old Permissions Alongside Granting New Ones

A Mover transferring from Sales to Finance usually changes roles and permissions. Only adding Finance roles while keeping Sales roles causes **privilege accumulation**.

Example:

```text
Before Mover:
  Role = SalesReader
  Permissions = customer.read, sales.report.read

After Mover, per policy:
  Role = FinanceAnalyst
  Permissions = invoice.read, expense.report.read

Permissions to revoke:
  customer.read, sales.report.read

Permissions to grant:
  invoice.read, expense.report.read
```

In practice, shared baseline and project permissions may remain valid. IAM must compute **desired permissions across all valid sources**, distinguishing HR-rule roles, project-approved roles, and JIT grants. A Mover job should not blindly delete rights owned by other workflows, yet permissions lacking an owner/approval must be reviewed.

Risks:

- IdP group changed while app-local role did not.
- Old SAML/OIDC tokens still hold the Sales role claim.
- API caches still store pre-Mover authorization.
- Another role inherits Sales permissions even after direct membership removal.
- User holds personal API tokens issued with old scopes.

### 8.3. Leaver: Revoking Every Permission Execution Path

When Leaver takes effect, IAM must:

- Disable accounts in the IdP and apps with local login.
- Revoke UA (user–role assignments), groups, and entitlements per policy.
- Invalidate or constrain related tokens, refresh tokens, sessions, PATs/API keys/credentials.
- Review direct grants and separate privileged accounts.
- Inspect role hierarchies, nested groups, and app-local authorization.
- Block APIs from executing permissions for terminated accounts.
- Log audits and open exceptions if a system does not support instant revocation.
- Preserve data/resources per retention rules **without keeping login paths**.

**Leaver must not rely on tokens expiring naturally.** A self-contained access token can remain valid until `exp` if the resource server does not check account status or revocation. Processes must assess and minimize the residual-access window.

### 8.4. Rehire: Recompute Permissions from Scratch

When a former worker returns, accounts may be reused or newly created per policy. Do not **re-enable all old roles and permissions** merely because the email or identity ID matches.

Checks required:

1. Confirm authoritative rehire and effective timestamp.
2. Verify identity correlation and proofing/MFA as needed.
3. Reconcile retained accounts, groups, roles, and old tokens.
4. Compute desired permissions for the current position and approvals.
5. Remove special permissions no longer appropriate.
6. Read back account state and effective permissions.

## 9. How IdP, SSO, SCIM, and Directories Propagate Permissions

### 9.1. IdP Authenticates; Applications Enforce Authorization

An IdP may issue tokens/assertions containing role/group information. However, **the IdP does not necessarily understand every application's internal permissions** and does not decide which specific resources may be read.

| Component | Primary Role | Limitations to Understand |
|---|---|---|
| **HRIS** | Lifecycle and workforce data source | Does not directly decide API permissions |
| **IAM/IGA** | Policies, approvals, desired roles/entitlements | Must read back apps to verify enforcement |
| **Directory group** | Collects principals into groups | Group does not automatically equal permission |
| **IdP** | Authentication, MFA, session and claim management | Does not guarantee app-local roles are revoked |
| **SAML/OIDC SSO** | Transmits authentication results and claims | Not a universal permission catalog |
| **SCIM** | Provisions Users/Groups and select attributes | Lacks uniform authorization semantics across all apps |
| **Application authorization** | ALLOW/DENY decisions on resources | Must verify real account, scope, and permissions |
| **PAM** | Manages privileged access/admin sessions | Requires lifecycle integration and audit |

### 9.2. A SCIM Group Is Not Automatically a Permission

A SCIM Group resource may be used to assign membership in an application:

```json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:Group"
  ],
  "id": "scim-group-104",
  "displayName": "invoice-approvers",
  "members": [
    {
      "value": "scim-user-2048",
      "type": "User"
    }
  ]
}
```

The application may map this group to role `InvoiceApprover`, which carries permission `invoice.approve`. **SCIM Group does not standardize the `invoice.approve` permission itself**; that mapping lives in application configuration or the IAM connector.

When removing a User from a SCIM Group, check actual Group membership and roles/permissions in the app. A 2xx response from a connector does not mean the app invalidated tokens or sessions.

### 9.3. SAML/OIDC Group Claims Can Become Stale

For example, at 09:00 a token carries `groups=["sales-readers"]`. At 10:00 HR emits Mover; the IdP removes the Sales group. The old token may still be accepted by the app until expiration or local session refresh.

Mitigations:

- Set reasonable TTLs and risk-appropriate refresh/reevaluation mechanisms.
- Check permissions directly against an authorization service for sensitive actions.
- Invalidate app sessions/tokens on Mover/Leaver events when supported.
- Reconcile app-local roles and direct grants.
- Never trust unverified client-supplied claims as grounds for access.

**A valid JWT signature does not prove permissions are currently active.** A token may reflect an outdated permission snapshot.

## 10. Backend Permissions: Block Real Operations, Not Just UI Controls

### 10.1. Protect Every Entry Point

Hiding the "Approve" button in the UI only improves UX. A user can still call the endpoint directly via HTTP tools, send requests from the browser, or abuse another job/API.

Protect:

- Controllers/API routes.
- Services/business operations executing actions.
- Background jobs and message consumers modifying data.
- GraphQL resolvers or RPC methods.
- Scoped database queries.
- Bulk/export/import endpoints.
- Administrative tasks, admin APIs, debug endpoints, and webhooks.
- Access channels from workloads or integrations.

Both `GET /invoices` and `GET /invoices/{id}` must check scope, not just the list route.

### 10.2. Spring Security Example (Illustrative)

In Java/Spring Security apps, permissions can be represented as **GrantedAuthority** if the app maps roles/permissions to appropriate authorities.

```java
// Illustrative example; depends on actual Spring Security configuration.
@RestController
@RequestMapping("/api/invoices")
class InvoiceController {
    private final InvoiceService invoiceService;

    InvoiceController(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @PreAuthorize("hasAuthority('invoice.read')")
    @GetMapping("/{id}")
    InvoiceDto getInvoice(@PathVariable Long id) {
        return invoiceService.readAuthorizedInvoice(id);
    }

    @PreAuthorize("hasAuthority('invoice.approve')")
    @PostMapping("/{id}/approve")
    InvoiceDto approve(@PathVariable Long id) {
        return invoiceService.approveInvoiceWithPolicyChecks(id);
    }
}
```

This example **is not a complete authorization system**. Ensure:

1. Method security is enabled and enforced properly, not merely annotated.
2. `GrantedAuthority` comes from a trusted source and is mapped accurately.
3. `InvoiceService` checks **scope/ownership/SoD, invoice status, account lifecycle**, and all other conditions.
4. Internal call paths, scheduled jobs, or tasks bypassing controllers still enforce access appropriately.
5. Authorization checks and data updates prevent **time-of-check/time-of-use (TOCTOU)** issues during concurrent changes.

**Do not use `hasRole('ADMIN')` as proof that every catalog permission is checked.** `hasRole` and `hasAuthority` have different conventions/mappings depending on Spring configuration; keep role and permission authorities consistent.

### 10.3. Scope Checks in the Service Layer

Conceptual design example:

```java
// Java-oriented pseudocode; dependent services must be implemented.
@Transactional
public Invoice approveInvoice(long invoiceId, AuthenticatedPrincipal actor) {
    Invoice invoice = repository.findByIdForUpdate(invoiceId)
        .orElseThrow(NotFoundException::new);

    authorization.requireActiveIdentity(actor.identityId());
    authorization.requirePermission(actor, "invoice.approve");
    authorization.requireBranchScope(actor, invoice.getBranchId());
    authorization.requireDifferentCreator(
        actor.identityId(), invoice.getCreatedByIdentityId()
    );
    authorization.requireAssurance(actor, "FINANCE_APPROVAL");
    authorization.requireInvoiceStatus(invoice, "SUBMITTED");

    invoice.approveBy(actor.identityId());
    repository.save(invoice);
    audit.recordInvoiceApproval(actor.identityId(), invoiceId);
    return invoice;
}
```

This is design-oriented pseudocode, not compile-ready code. Real implementations must handle transaction isolation, commit-time policy checks, exceptions/rollbacks, replay resistance, and accurate auditing.

Crucial principle: **validate the actual resource after loading the record from a trusted source**, rather than trusting a client-supplied `branchId` while ignoring the database's `branchId`.

### 10.4. Preventing IDOR/BOLA

**Insecure Direct Object Reference (IDOR)** or **Broken Object Level Authorization (BOLA)** occurs when an API lets users swap a resource ID in the URL to retrieve someone else's data.

For example, someone holding `invoice.read` can read Branch A's invoices:

```http
GET /api/invoices/42
Authorization: Bearer <redacted>
```

If ID 42 belongs to Branch B, the backend must deny or return a non-disclosing response per policy. **Having an action permission does not mean having access to every resource instance.**

Check either by querying data already filtered by identity/tenant/scope, or by verifying authorization on the resource after safely loading it. Apply consistently and prevent data leakage through responses.

## 11. Permission and Role Assignment Data Model

A system may store RBAC in distinct tables:

| Logical Table | Data |
|---|---|
| `identities` | Identities governed by JML |
| `accounts` | Accounts per app/tenant and status |
| `roles` | Role catalog |
| `permissions` | Permission catalog |
| `account_roles` | Role assignments to accounts, source, validity, owner |
| `role_permissions` | Permissions assigned to roles |
| `role_hierarchy` | Inheritance relationships when present |
| `grant_approvals` | Approvals, expiry, and SoD decisions |
| `audit_events` | Permission changes and enforcement evidence |

### 11.1. Illustrative SQL Example

```sql
-- Conceptual SQL; table names/types vary by product.
SELECT DISTINCT p.permission_key
FROM account_roles ar
JOIN role_permissions rp ON rp.role_id = ar.role_id
JOIN permissions p ON p.id = rp.permission_id
WHERE ar.account_id = :account_id
  AND ar.valid_from <= :now
  AND (ar.valid_until IS NULL OR ar.valid_until > :now);
```

This query retrieves permissions only from **direct role assignments**. It does not compute role hierarchies, account status, SoD, deny policies, scopes, or app-specific overrides. Never treat it as a complete effective-authorization algorithm.

### 11.2. Storing Grant Provenance

A grant should carry minimal metadata:

```json
{
  "identityId": "IDN-2048",
  "accountId": "INVOICE-U-872",
  "roleId": "InvoiceApprover",
  "sourceType": "APPROVED_REQUEST",
  "sourceEventId": "ACCESS-REQ-4401",
  "approvedBy": "FINANCE-CONTROL",
  "validFrom": "2026-12-01T09:00:00+07:00",
  "validUntil": "2027-01-01T09:00:00+07:00",
  "scope": {
    "branchIds": ["BRANCH-A"]
  },
  "policyVersion": "finance-approver-v3"
}
```

This is an illustrative application schema, **not a standard SCIM User or Group**. Metadata answers where access originated, who approved it, when it must be revoked, and which workflow owns the grant.

### 11.3. Caution When Multiple Grant Sources Exist

An account might hold `InvoiceViewer` via birthright while also being assigned the same role through a project.

When the project ends, **removing the project grant** should not strip the role if another valid source remains. Conversely, once all sources expire, the role must be revoked.

Therefore, compute **desired assignments by source**, rather than overwriting a single Boolean `roleAssigned` and losing track of why access was granted.

## 12. Controlling Privilege Escalation and Service Accounts

### 12.1. Permissions Capable of Creating Other Permissions

Certain permissions are especially dangerous because they can **grant extra access to oneself or others**:

- `iam.role.assign`
- `iam.policy.update`
- `user.password.reset`
- `mfa.factor.rebind`
- `cloud.iam.admin`
- `secrets.read`
- `token.issue`

If an API checks only the permission without checking **which target objects and scopes may be modified**, someone holding `iam.role.assign` could assign `SuperAdmin` beyond their authority.

Verify:

1. Does the actor hold the role-management permission?
2. Are they permitted to manage **that specific target role**?
3. Are they permitted to manage the recipient's **account/tenant/unit**?
4. Does it violate SoD or self-escalation rules?
5. Does the target role require approval/step-up/PAM?
6. Is there auditing and revalidation on update?

### 12.2. Least Privilege and Just-in-Time

For high privileges, **Just-in-Time (JIT)** or **Privileged Access Management (PAM)** models can grant roles for a short window. For example, an ops engineer receives `deployment.rollback` for 30 minutes with approval and strong MFA.

Ensure:

- `validUntil` is genuinely enforced by the backend.
- Upon expiry, the role and related sessions/tokens are evaluated for revocation.
- Requests needing out-of-scope operations are denied.
- Audits clearly record the approver and purpose.
- JIT roles do not become permanent due to caching or repeated events.

### 12.3. Service Accounts and Workload Identities

**Non-human identities (NHIs)** such as CI/CD runners, microservices, or scheduled jobs also hold permissions, yet their lifecycles and authentication differ from humans.

Example:

```text
Workload: invoice-export-job
Role: InvoiceBatchExporter
Permissions:
  - invoice.read_batch
  - invoice.export_approved_reports

Does not have:
  - iam.role.assign
  - employee.password.reset
  - invoice.approve
```

A workload that only exports reports must not be given IAM admin permissions for "easy integration." Prefer managed identities, federation, or short-lived secrets in a vault per policy. When the job's maintainer leaves, **transfer ownership and review secrets/roles**; do not delete an active business job or leave a departing person's credentials in place.

### 12.4. Break-Glass Does Not Override Audit Principles

Even emergency access needs:

- Identified principal/owner.
- Specific permissions and scope.
- Approved activation conditions.
- Session monitoring and auditing.
- Expiry and revocation.
- Post-use review.

An unbounded "master permission" can undermine the entire RBAC model if abused or compromised.

## 13. Permissions and Stale Sessions/Tokens

### 13.1. Tokens Are Point-in-Time Snapshots

A SAML assertion, OIDC token, or access token may contain claims about groups, roles, or scopes at issuance time. Those claims may **not reflect the latest IAM changes**.

```text
09:00  Lan logs in; token contains role InvoiceApprover.
10:00  Mover: IAM removes role InvoiceApprover.
10:01  IdP group has changed.
10:02  API accepting old token still sees InvoiceApprover claim.
10:03  Backend must rely on revocation/reevaluation per policy,
       not blindly accept stale claims unconditionally.
```

**A valid token signature only proves the token was issued by a trusted issuer and has not been tampered with**; it does not prove the account is still active or the permissions inside remain valid right now.

### 13.2. Strategies to Reduce Residual Access

| Strategy | Benefit | Limitation |
|---|---|---|
| **Short token TTL** | Bounds age of permission snapshot | Does not block immediately before `exp` |
| **Server-side session store** | Can invalidate sessions | Depends on design and distributed sync |
| **Token introspection** | API checks if token is still active | Depends on issuer and latency |
| **Denylist/revocation registry** | Blocks specific tokens before expiry | Requires list distribution and caching |
| **Authorization service/PDP** | Evaluates permissions close to request time | Requires fresh data sources and availability |
| **Event-driven invalidation** | Reacts to Mover/Leaver/risk events | Must handle message failures, replays, retries |
| **Step-up + current role check** | Protects sensitive operations | Must enforce both authN and authZ |
| **App-local role reconciliation** | Detects unrevoked permissions | May not address runtime tokens if app is limited |

No single universal mechanism instantly revokes every token across every app. Systems must state **guarantees, lag windows, and exceptions** for sensitive permissions.

### 13.3. Permission Caching and Event Versions

If an API caches effective permissions per account for 30 minutes, a Leaver could still be mistaken as active in cache without lifecycle guards or invalidation.

Manage:

- Policy and grant timestamps/versions.
- Cache keys scoped with tenant/account; never mix data across users.
- Event invalidation on role assignment/removal.
- Refresh mechanisms from authoritative sources.
- Fail-closed rules for high-risk actions when permissions cannot be verified.
- Reconciliation when cache and database disagree.

**A cache miss must not turn into ALLOW.** When the PDP or directory fails, policy must define how to deny or restrict access, especially for administrative permissions.

## 14. Reconciliation: Desired Permissions vs. Actual Access

**Desired permissions** are those IAM/IGA and authoritative owners determine an account should hold. **Actual permissions** are those observed across directories, apps, roles, groups, ACLs, or authorization runtimes.

### 14.1. Items to Reconcile

1. Is identity/account status still valid?
2. Which role assignments originate from birthright, approval, project, and PAM?
3. Do role–permission mappings match the approved catalog?
4. Does role hierarchy introduce unintended inherited permissions?
5. Were direct grants issued by the app outside IAM?
6. Are scopes/tenants accurate?
7. Is SoD violated by any permission combination?
8. Do tokens/sessions retain old roles after Mover/Leaver?
9. Are SCIM/directory groups and app-local entitlements synced properly?
10. Were expired grants actually revoked?

### 14.2. Discrepancy Matrix

| Desired State | Actual State | Discrepancy | Action |
|---|---|---|---|
| Has `invoice.read` | Lacks permission | **MISSING_PERMISSION** | Check eligibility, approval, and provisioning |
| Lacks `invoice.export` | App still grants export | **EXCESS_PERMISSION** | Prioritize revocation and assess exported data |
| Leaver account has no access | API still returns ALLOW | **RESIDUAL_ACCESS** | Block/revoke, investigate tokens/sessions |
| Role no longer assigned | Old token still contains role | **STALE_TOKEN_CLAIM** | Invalidate or check current permissions |
| JIT grant expired | App retains admin permission | **EXPIRED_GRANT_ACTIVE** | Revoke and review PAM |
| Group correct | App role wrong | **MAPPING_DRIFT** | Inspect group-to-role mapping |
| Scope only Branch A | API allows reading Branch B | **SCOPE_VIOLATION** | Fix backend policy, assess incident |
| Reviewer cannot self-approve | Created and approved same record | **SOD_VIOLATION** | Block transaction, fix workflow |
| App inventory incomplete | Permissions unknown | **INVENTORY_UNKNOWN** | Fix connector/reconciliation; do not declare safe |

**Do not treat "permission not visible on an admin screen" as conclusive proof the backend denies it** if access could come from another role, nested group, or ACL.

### 14.3. Reconciliation Workflow

```mermaid
flowchart TD
    A["HR / IGA / Approval<br/>desired roles & permissions"]
    B["Map identity–account and tenant"]
    C["Read directory / app roles / ACL"]
    D{"Complete snapshot<br/>and trusted correlation?"}
    E["Compute effective permissions"]
    F["Compare desired vs actual"]
    G{"Drift / SoD violation?"}
    H["Create case with severity and owner"]
    I["Controlled revoke / provision / policy fix"]
    J["Readback + runtime check"]
    K["Audit + VERIFIED or exception"]
    X["UNKNOWN / manual review"]
    A --> B
    B --> C
    C --> D
    D -->|"No"| X
    D -->|"Yes"| E
    E --> F
    F --> G
    G -->|"No"| K
    G -->|"Yes"| H
    H --> I
    I --> J
    J --> K
```

### 14.4. Idempotency and Late Events

An old Joiner event must not re-add roles after Leaver. A Mover retry must not restore a previous department's permissions if a newer source version exists.

Pseudocode:

```text
function reconcileIdentityPermissions(identityId, target):
    lifecycle = loadLatestAuthoritativeLifecycle(identityId)

    desired = computeApprovedPermissions(identityId, target, lifecycle)
    actual = readCompleteTargetAssignments(identityId, target)

    if actual.status == UNKNOWN or actual.mappingAmbiguous:
        return OPEN_REVIEW_CASE

    if lifecycle.versionChangedSinceEvaluation:
        return REEVALUATE_FROM_SOURCE

    missing = desired - actual
    excess  = actual - desired

    for grant in missing:
        if lifecycle.isActiveAndGrantIsApproved(grant):
            planIdempotentProvision(grant)

    for grant in excess:
        if grantOwnedByThisPolicy(grant):
            planAuthorizedRevoke(grant)
        else:
            openOwnershipAndRiskReview(grant)

    applyApprovedChangesWithVersionGuards()
    readBackAssignmentsAndEffectiveAccess()
    auditResultOrEscalateExceptions()
```

Pseudocode does not express every nesting/SoD/runtime case and does not guarantee atomicity by itself. Before removing permissions, verify **grant provenance**, especially when the same permission comes from multiple valid sources.

## 15. Auditing and Permission Governance

### 15.1. Events That Should Be Audited

- Creating, editing, deprecating, or retiring permissions.
- Role–permission mapping changes.
- Assigning/removing roles for accounts.
- Scope, expiry, and approval changes.
- JIT/PAM privilege grants.
- SoD conflicts and exceptions.
- Mover/Leaver-driven revocations.
- Permission-related token/session invalidations.
- ALLOW/DENY decisions for particularly sensitive operations at appropriate logging detail.
- Readback, drift, and remediation outcomes.

Illustrative audit event example:

```json
{
  "eventType": "ROLE_PERMISSION_REVOKED",
  "identityId": "IDN-2048",
  "accountId": "INVOICE-U-872",
  "roleId": "InvoiceApprover",
  "permissionId": "invoice.approve",
  "targetApplication": "INVOICE_SERVICE",
  "sourceEventId": "HR-MOVER-7502",
  "sourceVersion": 42,
  "policyVersion": "permission-catalog-v5",
  "reason": "MOVER_ROLE_CHANGED",
  "requestedBy": "IAM-JML-WORKFLOW",
  "requestState": "APPLIED",
  "readbackState": "VERIFIED",
  "runtimeAccessReview": "PENDING",
  "correlationId": "IAM-RBAC-22018"
}
```

This is an **illustrative** internal schema, not a standard structure from RBAC, SAML, OIDC, or SCIM.

### 15.2. Distinguishing Verification States

| State | Evidence |
|---|---|
| `REQUESTED` | IAM issued a grant/revoke request |
| `APPLIED` | Target system reported processing complete |
| `ROLE_ASSIGNMENT_VERIFIED` | Role assignment read back accurately |
| `PERMISSION_MAPPING_VERIFIED` | Role–permission mapping verified |
| `EFFECTIVE_ACCESS_VERIFIED` | Backend/runtime enforces the right decision within tested scope |
| `SESSION_REVOCATION_PENDING` | Tokens/sessions may still contain old permissions |
| `EXCEPTION_OPEN` | Remediation incomplete; has owner/SLA |
| `CLOSED_WITH_EVIDENCE` | All verification requirements in scope met |

An API returning HTTP 2xx does not prove `EFFECTIVE_ACCESS_VERIFIED`, especially when authorization involves caching, tokens, or delayed group sync.

### 15.3. Protecting Audit Data

Permission logs often contain identities, resources, transaction figures, or sensitive details. You should:

- Store only necessary, purpose-bound metadata.
- Never log passwords, API tokens, cookies, or private keys.
- Protect logs against unauthorized modification/deletion.
- Separate system admin rights from log-deletion rights when needed for SoD.
- Use correlation IDs instead of repeating full personal data.
- Define retention, role-based log access, and monitoring of log views.

## 16. Operational Metrics and Alerts

| Metric | Meaning |
|---|---|
| **Permission inventory coverage** | How many apps have a permission catalog and enforcement mapping |
| **Permission ownership coverage** | Percentage of permissions with business/technical owners |
| **Role-permission drift count** | Actual mappings diverging from approved definitions |
| **Excess permission count** | Number of accounts holding access beyond desired state |
| **Missing permission count** | Number of eligible accounts lacking needed permissions |
| **Privileged permission exposure** | Number of principals/grants holding high-risk permissions |
| **SoD violation count** | Conflicting permission assignments or action executions |
| **Mover permission revocation latency** | Time from role change to actual revocation of old access |
| **Leaver residual access count** | Accounts/tokens/APIs still able to operate after Leaver |
| **Time-bound grant overrun** | JIT permissions still active past expiry |
| **Authorization denial anomalies** | Spikes in DENY errors or unauthorized access attempts |
| **Reconciliation exception age** | Duration discrepancies remain open |
| **Access review completion rate** | Percentage of roles/permissions recertified on time |

Metrics should report **denominator, permission source, system, snapshot time, scope, and VERIFIED criteria**. Low permission counts do not prove least privilege: a single `all.admin` permission can be more dangerous than dozens of granular permissions.

### 16.1. High-Priority Alerts

- A general role newly receives `iam.role.assign` or `data.export_all`.
- A nested group is added to a privileged role.
- A Leaver still has effective permission to call sensitive APIs.
- A service account suddenly gains human admin rights.
- A Mover had a role removed yet app tokens still permit old operations.
- A deprecated catalog permission still has active grants in an app.
- 403/deny rates spike sharply after deploy due to broken policy mappings.
- An admin self-assigns roles across scope or bypasses approval/SoD.
- A JIT grant fails to expire on schedule.

Alerts must have severity, an owner, remediation deadlines, and evidence; do not assume every DENY is an attack, as it can reflect Joiner sync lag or misconfiguration.

## 17. Pre-Deployment Permission Testing

### 17.1. Test Matrix

| Case | Expected Result |
|---|---|
| Active account with `invoice.read`, reading in-scope invoice | ALLOW |
| Active account without `invoice.approve`, calling approve API | DENY |
| Has `invoice.read` but tries reading another branch | DENY |
| Has role without completing mandatory proofing/activation | DENY |
| Leaver account still has permission in database | DENY |
| Mover role removed, calls with old token | DENY per defined revocation/reevaluation mechanism |
| Creator attempts to self-approve own invoice | DENY per SoD |
| Nested group grants unexpected admin rights | Drift detected and DENY or revoke per policy |
| Role assigned but JIT grant expired | DENY |
| Backend PDP unavailable for sensitive transaction | Fail closed per policy |
| UI hides approve button yet API called directly | API still returns DENY |
| User alters `invoiceId` in URL to another user's resource | DENY per scope/ownership |
| Service account attempts to call `iam.role.assign` | DENY unless specially authorized |
| App receives SCIM group yet fails to grant corresponding role | Log provisioning/reconciliation exception |
| Role mapping changed while old tokens/sessions remain | Stale-permission control and audit present |

### 17.2. Positive and Negative Tests

**Positive tests** prove authorized people can do their work within scope. **Negative tests** prove people lacking permissions, out of scope, terminated, or in SoD conflict are denied.

A system tested only for "admin can do it" without testing "regular user cannot" will struggle to catch authorization bugs.

### 17.3. Multi-Tenant Testing

In multi-tenant systems, permissions must bind to the right tenant. `InvoiceViewer` in tenant A must not allow reading tenant B's invoices. Verify:

- Tenant tokens/claims are issued and verified by a trusted issuer.
- Resources obtain their tenant from the database.
- Scope is computed for the current account/tenant.
- Caches do not mix roles across tenants.
- Tenant A admins cannot assign admin roles in tenant B.

Using only `roleId` in a cache key without tenant context can cause a **cross-tenant authorization leak**.

## 18. Practical Scenario: Access Remaining Active After Role Change

**Context:** A company uses IdP SSO for an invoicing application. App permissions come from directory groups and app-local roles. Employee Binh was previously an approver in Branch A, holding `InvoiceApprover` with `invoice.approve`.

On December 15, Binh moves to a data analyst role. HR emits a Mover event and IAM removes `grp-invoice-approvers`. However:

- The app still retains `InvoiceApprover` in its local table.
- A JWT issued at 08:00 contains the old role claim and has not expired.
- The approval API checks only `role=InvoiceApprover`, ignoring branch.
- A service account running report exports has `invoice.export`, yet uses a secret previously managed by Binh.
- Employee Lan in the same department holds both `invoice.create` and `invoice.approve` and can self-approve invoices.
- At the end of the day, HR emits a Leaver event for Binh, yet another app session stays active.

### 18.1. Analysis Questions

1. How does the `invoice.approve` permission differ from the `InvoiceApprover` role?
2. Does removing the directory group prove Binh lost approval rights?
3. What risk does the JWT with old roles pose and how to mitigate it?
4. Why is checking only the role without branch insufficient in the API?
5. With Lan holding both `invoice.create` and `invoice.approve`, where should SoD be enforced?
6. When Binh leaves, can you simply wait for tokens to expire?
7. Should the report-export service account be deleted alongside Binh?
8. What evidence is needed before closing the IAM case?

### 18.2. Solution Guidance

**Step 1 — Distinguish the model.** A permission is an allowed action on a resource; a role is a bundle of permissions; a group is a collection/delivery mechanism for roles. Changing one group-to-role path does not guarantee app-local grants disappeared.

**Step 2 — Handle local permissions.** Reconcile `InvoiceApprover` inside the application, revoke per policy, verify IdP/directory/SCIM mappings, and check effective backend permissions. Do not conclude based solely on a group-removal log.

**Step 3 — Reduce stale authorization.** Old JWTs can carry roles until `exp`. For sensitive approval rights, the backend needs revocation/reevaluation or current checks on account status, roles, and policy.

**Step 4 — Enforce scope and SoD.** The API must read the invoice's branch from the database, verify Binh's branch permissions, check invoice status, and enforce other rules. For Lan, enforce SoD to block self-approval of Lan-created invoices where policy forbids it.

**Step 5 — Complete Leaver.** Disable IdP and app-local accounts, handle sessions/tokens/API keys, privileged accounts, and roles/groups. Data may require retention, but valid access paths must not remain.

**Step 6 — Separate workload handling.** The service account is a non-human identity; assign a new owner, rotate secrets, and check minimum permissions rather than deleting a needed job simply because its maintainer left.

**Step 7 — Readback and audit.** Prove the account and actual app permissions were revoked, sessions/tokens addressed, role mappings accurate, and SoD plus tenant/scope enforced; any open exceptions have owners and deadlines.

### 18.3. True/False Exercise

1. "A permission in RBAC is a right to perform an operation on a resource, typically assigned via a role."
2. "A user who logs in via SSO successfully automatically holds all application permissions."
3. "Role and Department are always equivalent concepts."
4. "An `invoice.read` permission may still require ownership or branch scope checks."
5. "Hiding a button in the UI is enough to prevent calling the API in the backend."
6. "Role hierarchy can create inherited permissions, so effective permissions must be checked."
7. "SoD can apply to both role assignments and specific transactions."
8. "SCIM `Group.members` automatically defines every application permission."
9. "A JWT with a valid signature can still carry old roles after a Mover."
10. "Leaver only requires removing one directory group to be completely deprovisioned."
11. "A role-management permission must also check which target roles/accounts the admin is allowed to modify."
12. "Direct grants outside RBAC can cause group-only inventories to miss permissions."
13. "Service accounts should use workload-appropriate credentials and permissions with a dedicated owner."
14. "JIT-granted permissions should have expiry and verified revocation."
15. "A 2xx API response on role removal proves all tokens and sessions lose access immediately."
16. "On rehire, desired permissions should be recomputed for the new role instead of restoring the old snapshot."
17. "A permission catalog needs owners and clear definitions of action, resource, and scope."
18. "ABAC can add object-level and contextual checks to RBAC-granted permissions."

**Answers:** 1 True; 2 False; 3 False; 4 True; 5 False; 6 True; 7 True; 8 False; 9 True; 10 False; 11 True; 12 True; 13 True; 14 True; 15 False; 16 True; 17 True; 18 True.

## 19. Key Principles to Remember

1. **Permissions describe allowed operations on resources; roles group permissions; identities/accounts receive roles per policy.**
2. **Groups, roles, permissions, and entitlements are distinct**; never assume a directory group equals actual in-app permissions.
3. **Authorization must check action, resource, scope, lifecycle, and context**, not merely whether a token or session is valid.
4. **RBAC and ABAC complement each other**: RBAC governs stable duties, while ABAC/policies constrain objects and dynamic conditions.
5. **Least privilege, SoD, role hierarchy, and direct-grant controls** prevent over-provisioning and business conflicts.
6. **Permission catalogs need stable IDs, owners, risk classes, approvals, versions, and enforcement mappings** for review/auditability.
7. **Joiner grants right baseline and approved access; Mover removes old and grants new access; Leaver blocks accounts and every permission execution path.**
8. **IdP/SSO and SCIM have distinct roles**; claims/groups/tokens can go stale and app-local roles require reconciliation.
9. **The backend must enforce permissions at every critical entry point**, including APIs, services, batches, resource instances, and multi-tenant scopes.
10. **Service accounts have separate permissions and lifecycles**, needing owners, credential management, and scoped permissions.
11. **State readback and effective-access checks are the proof**, whereas API success is just one step.
12. **Reconciliation and event versioning reduce residual access**, preventing stale events from re-adding roles after Mover/Leaver and managing discrepancies cleanly.

A sound **Permission design in RBAC** not only clarifies who holds which right, but also ensures permissions are exercised with the right **action, resource, scope, timing, and context**. When integrated with HRIS, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, and **Joiner–Mover–Leaver** workflows, organizations can grant access based on real need, revoke it on time, maintain auditability, and reduce residual access.
