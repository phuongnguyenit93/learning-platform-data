# What Is RBAC in IAM Identity Lifecycle Management?

## 1. What Is RBAC?

**Role-Based Access Control (RBAC)** is an authorization model in which **permissions to perform actions on resources are attached to roles**, and users or identities are **assigned appropriate roles**. When access to a resource is needed, the system determines whether the user has a role permitted to perform that action.

Instead of individually granting every employee `report:read`, `invoice:create`, or `customer:export`, an organization can create business roles such as `report_viewer`, `invoice_creator`, or `finance_analyst` and attach the necessary permissions to the corresponding role. Users are assigned roles after **their employment relationship, duty scope, and approvals** are valid.

For example, an employee who is a `project_report_viewer` can **read** reports of an assigned project, but cannot **delete** reports or **approve** payments. If they move to another job, IAM revokes roles no longer needed and only grants the newly permitted roles.

**Core point:** RBAC determines permissions based on **roles**, not merely based on whether a user has logged in successfully.

### 1.1. What Problem Does RBAC Solve?

Suppose a company has 1,000 employees and 40 operation permissions. If administrators grant permissions directly per individual, it becomes difficult to know:

- Who has permission to view, edit, delete, or approve data?
- Are people with the same duties granted consistent permissions?
- When someone changes departments, how are old permissions removed?
- Does anyone both **create** and **approve** a payment?
- When an employee leaves, what residual access remains across applications?

RBAC groups permissions into **meaningful roles**, provides a consistent grant/revocation mechanism, and supports auditing—provided that **roles are designed properly** and changes outside RBAC are also controlled.

### 1.2. RBAC in the Identity Lifecycle

In the **Joiner–Mover–Leaver (JML)** model:

- **Joiner:** verify the identity, confirm the start date, and assign approved minimum roles.
- **Mover:** recalculate roles for the new job, **revoke old roles**, and check for conflicts.
- **Leaver:** block login and revoke roles, groups, entitlements, and any remaining access paths.
- **Reconciliation:** compare the roles/permissions an identity should have against the actual permissions on each account and application.

RBAC is part of a broader **Identity and Access Management (IAM)** system, alongside IdP, SSO, SCIM, MFA, service account management, and auditing.

## 2. Components of the RBAC Model

RBAC is commonly explained in terms of **users, roles, permissions, role-activation sessions**, and the relationships among them.

| Component | Meaning | Example |
|---|---|---|
| **User / subject** | Identity or subject whose access is evaluated | `identity-1042`, employee account Linh |
| **Role** | Collection of responsibilities or functions recognized by the organization | `finance_reader` |
| **Permission** | Capability to perform an **operation** on an **object/resource** | `report:read` on reports |
| **Resource / object** | Something being protected | Report, invoice, project, API |
| **Operation / action** | Requested action | `read`, `create`, `approve`, `delete` |
| **User–Role Assignment (UA)** | Relationship assigning a role to an identity | Linh → `finance_reader` |
| **Permission–Role Assignment (PA)** | Relationship defining which permissions a role has | `finance_reader` → `report:read` |
| **Role hierarchy (RH)** | Inheritance relationship between roles, if any | A senior role inherits certain permissions from a junior role |
| **Role constraints** | Conditions restricting role assignment or activation | Cannot simultaneously hold creator and approver roles in the same scope |
| **RBAC session** | Set of roles activated in a context under the model | Activate `analyst` without activating `approver` |

**Note:** A `session` in the RBAC model is **a role-activation context for permission decisions**. It does not necessarily match a browser session cookie, an IdP session, or a JWT. In implementation, systems may map these two concepts in various ways.

### 2.1. Permissions Are Not Just Screen Names

Permissions should describe **real actions on real resources**, for example:

- `report:read` — read a report.
- `report:export` — export data.
- `invoice:create` — create an invoice.
- `invoice:approve` — approve an invoice.
- `user:disable` — disable an account.
- `role:assign` — assign roles to others.

An `Export` button hidden in the UI **is not an authorization mechanism**. The API/backend must still check whether the requester has `report:export` over the right data scope.

## 3. How RBAC Works: From Identity to Permission

Basic mechanism:

1. IAM identifies the user and their valid **role assignments**.
2. Access governance defines the **permission set** for each role.
3. The user logs in or calls an API.
4. The system authenticates the user (AuthN) via mechanisms such as an IdP/MFA.
5. When an access request arrives, the **authorization checker** evaluates the roles allowed in the current context.
6. The operation is allowed only if the required permission exists **and all other constraints are satisfied**.

```mermaid
flowchart LR
    HR["HRIS / contract / assignment"] --> IAM["IAM / IGA: role assignment"]
    POLICY["Role catalog + Permission mapping + SoD"] --> IAM
    IAM --> ASSIGN["User assigned role"]
    ASSIGN --> AUTH["IdP / MFA: authentication"]
    AUTH --> REQ["Operation request at application"]
    REQ --> CHECK{"RBAC + status + scope + deny policy"}
    CHECK -->|Sufficient permissions| ALLOW["ALLOW: execute"]
    CHECK -->|Insufficient permissions / violation| DENY["DENY: do not execute"]
    CHECK --> AUD["Audit / evidence"]
    ALLOW --> AUD
    DENY --> AUD
```

**The default rule should be deny:** if the appropriate role, permission, account status, or scope cannot be proven, the system must deny rather than guessing to allow.

### 3.1. Three-User Example

| User | Assigned Role | Illustrative Permissions |
|---|---|---|
| Linh | `report_viewer` | `report:read` |
| An | `report_editor` | `report:read`, `report:update` |
| Minh | `report_admin` | `report:read`, `report:update`, `report:delete` |

If Linh calls `DELETE /reports/42`, the backend must deny it because `report_viewer` does not have `report:delete`. If An changes roles and `report_editor` is revoked, tokens or caches containing the old role **must not become a bypass around the revocation policy**.

## 4. Representing RBAC with Sets and Relations

A basic RBAC model can be expressed with:

- `U` — set of users or subjects.
- `R` — set of roles.
- `P` — set of permissions.
- `UA ⊆ U × R` — user-to-role assignment relation.
- `PA ⊆ P × R` — permission-to-role assignment relation.

Using `AssignedRoles(u)` to obtain the roles assigned to `u`, and `Permissions(r)` to obtain the permissions of `r`, before considering hierarchies and constraints, the candidate permissions of a user are the union of the permissions of their assigned roles:

```text
AssignedRoles(u) = { r | (u, r) ∈ UA }

Permissions(r) = { p | (p, r) ∈ PA }

CandidatePermissions(u) =
    UNION(Permissions(r) for r in AssignedRoles(u))
```

This is an **illustrative model**, not a sufficient formula to allow access in every system. Real-world decisions also involve **account status, project/tenant scope, role hierarchy, role activation, deny policies, and SoD**.

### 4.1. Set Example

```text
Permissions(report_viewer) = {
    report:read
}

Permissions(report_editor) = {
    report:read,
    report:update
}

AssignedRoles(Linh) = { report_viewer }
AssignedRoles(An)   = { report_editor }

Can(Linh, report:update) = false
Can(An, report:update)   = true
```

To protect reports belonging to **project P1** while disallowing viewing project P2, a global `report:read` permission alone is typically **not enough**. You need a scoped role (`project-p1-report-viewer`) or a combination with ABAC to check `project_id`.

## 5. RBAC0, RBAC1, RBAC2, and RBAC3

RBAC variants are commonly described according to the **NIST RBAC** family of models:

| Model | Core Content | Typical Question |
|---|---|---|
| **RBAC0 — Core RBAC** | Users, roles, permissions, assignments, and activation sessions | Who is assigned which role and what permissions does the role grant? |
| **RBAC1 — Hierarchical RBAC** | Adds **role hierarchy** | Does a manager role inherit employee role permissions? |
| **RBAC2 — Constrained RBAC** | Adds **constraints** such as Separation of Duties | Can two conflicting roles be assigned simultaneously? |
| **RBAC3 — Consolidated RBAC** | Combines hierarchy and constraints | How does the organization manage both inheritance and SoD? |

### 5.1. Core RBAC Does Not Mean Assigned Roles Are Always Active

In the formal model, a user may **be assigned multiple roles** while only **activating a subset** in a session or context according to policy.

For example, An is assigned `analyst` and `temporary_approver`, yet a specific transaction only permits activating one role. This supports **Dynamic Separation of Duties** when the platform can enforce it.

Many modern applications **do not implement role activation as in the standard model**; they simply check the set of assigned roles. In that case, you should not claim an application supports DSD merely because it has a user–role table.

## 6. Role Hierarchy

A **role hierarchy** allows one role to inherit permissions from another role according to designed rules. Typically, a **senior role** can inherit permissions from a **junior role**.

Illustrative example:

```mermaid
flowchart TB
    VIEW["report_viewer: read"]
    EDIT["report_editor: update"]
    ADM["report_admin: delete + admin"]
    ADM -->|"inherits permissions"| EDIT
    EDIT -->|"inherits permissions"| VIEW
```

If `report_editor` inherits `report_viewer`, the editor's permissions can include both `report:read` and `report:update`. However:

- **Permission hierarchy does not have to match the HR org chart.**
- A "Department Head" does not automatically need every granular employee permission.
- Improper inheritance can create **excessive privileges beyond need**.
- An application may not support hierarchies; mappings must be configured accurately per product.

### 6.1. When Is a Hierarchy Useful?

When multiple roles share a stable set of permissions, inheritance helps reduce configuration duplication. However, for sensitive roles—especially **requester/approver** roles—inheritance can cause SoD conflicts. Review the role graph rather than creating inheritance chains solely because of organizational structure.

### 6.2. Do Not Confuse Hierarchy with Nested Groups

A **nested group** is a group nested inside another in a directory/IdP, whereas a **role hierarchy** is a permission inheritance relation in an RBAC model. They can be mapped to one another, but they are not automatically identical. A SaaS app might only sync flat groups via SCIM without understanding nested groups or role hierarchies.

## 7. RBAC and Groups: Related but Different

In many enterprises, roles are implemented through **security groups**, yet **a group is not always a role**.

| Concept | Example | Scope of Meaning |
|---|---|---|
| **Business role** | `finance_analyst` | Business function/responsibility |
| **Application role** | `billing_read_only` | Role within an application |
| **Security group** | `grp-finance-readers` | Set of members in an IdP/directory |
| **Permission / entitlement** | `report:export` | Specific operation permission |
| **Assignment** | `identity-1042` assigned `finance_analyst` | Relationship between an identity and a role |
| **Mapping** | `finance_analyst` → `grp-finance-readers` | Rule translating a business role into technical configuration |

A group might exist solely for email or collaboration and carry no permissions. An application role might be granted **directly** and not appear in any IdP group. IAM must understand the specific mapping for each target.

### 7.1. Proper Mapping Flow

```text
HRIS confirms: department=FIN, assignment=reporting
        |
        v
IGA determines: business_role=finance_analyst
        |
        v
Policy + approval + SoD: allowed
        |
        v
Technical mapping:
    - IdP group = grp-finance-readers
    - SaaS B role = report_viewer
    - Scope = tenant-company / finance-reporting
        |
        v
SCIM/API provisioning + readback
```

**Do not automatically grant roles based solely on a department name string** if policy requires approval or additional checks.

## 8. RBAC, ABAC, ACL, DAC, and Other Models

RBAC excels when permissions tie closely to **stable functions and responsibilities**. Other models answer different questions.

| Mechanism | Decision Basis | Example |
|---|---|---|
| **RBAC** | Assigned roles and role permissions | `report_viewer` has permission to read reports |
| **ABAC** | Subject, resource, action, and context attributes | Only read reports with matching `project_id` and active account |
| **ACL** | Permission list attached to a resource or object | Document 42 grants user/group X read access |
| **DAC** | Owner can decide to grant access per system policy | File owner shares with a colleague |
| **MAC** | Classification labels and mandatory policy | Only subjects with sufficient clearance access classified documents |
| **ReBAC** | Relationships between subjects and resources | Only designated project members view project documents |

Modern systems typically **combine RBAC and ABAC**, rather than picking one and discarding all others.

### 8.1. Example Combining RBAC + ABAC

```text
allow(user, "read", report) when
    user.account_status == "ACTIVE"
    and "report_viewer" in user.effective_roles
    and user.tenant_id == report.tenant_id
    and user.project_id == report.project_id
    and report.classification != "restricted"
```

In this example, RBAC checks the **operation type** via the role, while ABAC restricts the **resource scope and status**. Having a role with `report:read` does not mean reading reports of every tenant.

### 8.2. When Is Pure RBAC Insufficient?

- Access depends on the owner of each individual document.
- Policy depends on location, device, time, or risk level.
- Users may only operate on assigned records.
- One role has varying tenant/project scopes.
- A workflow requires checking that "the approver is not the transaction creator."

RBAC can serve as the **coarse-grained layer**, while ABAC/ReBAC and business checks enforce fine-grained conditions.

## 9. Role Engineering: Designing Meaningful Roles

**Role engineering** is the process of surveying business operations and actual permissions to build a sensible role catalog with owners, scopes, and grant/revocation rules.

Two complementary approaches:

- **Top-down:** start from functions, workflows, responsibilities, and policies; determine the minimum permissions required.
- **Bottom-up:** analyze users' actual entitlement sets to discover common permission groupings and anomalies.

Do not use **current permissions** alone as the template, because that data may contain privileges accumulated over many years.

### 9.1. Design Process

1. Enumerate **resources and operations** to protect.
2. Interview business owners and data owners.
3. Distinguish **business roles**, **technical roles**, and actual permissions.
4. Build roles around job needs, not individual people.
5. Define `tenant/project/environment` scopes.
6. Check **least privilege**, SoD, privilege risk, and approval conditions.
7. Assign an owner, description, version, and renewal/revocation rules.
8. Test with a representative set of accounts; observe actual permissions at the API.
9. Review periodically and adjust roles as business needs change.

### 9.2. Example Role Catalog

| Role | Purpose | Permissions | Owner | Grant Condition |
|---|---|---|---|---|
| `employee_basic` | Access foundational tools | `portal:read` | IT Operations | Active workforce member |
| `project_report_viewer` | View project reports | `report:read` | Project Owner | Has project assignment |
| `report_exporter` | Export data | `report:export` | Data Owner | Special approval, time-bound |
| `invoice_creator` | Create invoices | `invoice:create` | Finance Ops | Accounting function |
| `invoice_approver` | Approve invoices | `invoice:approve` | Finance Controller | Approval authority and SoD |
| `production_admin` | Administer production systems | `production:admin` | Security + Platform | PAM/JIT, strong MFA, audit |

This is an **illustrative catalog**, not a standard role set applicable to every enterprise.

## 10. Granularity: Too Broad or Too Fine?

**Granularity** determines how many permissions a role holds and what scope it applies to.

| Design Approach | Advantage | Issue |
|---|---|---|
| One `all_employee_access` role containing everything | Easy to create initially | Overprivilege; hard to audit and enforce SoD |
| One role per individual | Can match each request | **Role explosion**; harder to govern than direct grants |
| One role per project–permission–tenant | Exact scoping | Number of roles grows very rapidly |
| Business role + scope/ABAC | Balances reuse and precision | Requires policy engine and trusted attribute data |
| Baseline role + time-bound exception | Fits common workflows and special cases | Must track expiry, owner, and exception revocation |

### 10.1. Role Explosion

If every combination of department, project, environment, and permission level becomes a role, the role catalog can grow by the product of those dimensions. For example, 20 projects × 5 actions × 3 environments already yields **300 combinations** before even accounting for tenants and exceptions.

Do not solve this by creating an `admin-all` role. You should **separate functional roles, resource scopes, and additional conditions** architecturally.

### 10.2. Minimum Roles and Time-Bound Exceptions

Grant access according to **least privilege**: users only hold the permissions needed to complete their duties. If temporary access is needed, use an approved request with:

- Purpose and subject needing access.
- Owner/approver.
- Start and end times.
- Resource limits.
- SoD and risk checks.
- Automatic revocation and post-expiry reconciliation.

## 11. Separation of Duties (SoD) in RBAC

**Separation of Duties (SoD)** prevents one person from being able to unilaterally complete sensitive steps that require independent control.

For example, an organization does not want one person to both **create** and **approve** a payment within a regulated scope.

### 11.1. Static Separation of Duties (SSD)

**SSD** restricts **simultaneous assignment** of conflicting roles to the same subject within a policy scope.

Example:

```text
forbidden_role_pair = {
    invoice_creator,
    invoice_approver
}

if user is assigned BOTH in same protected scope:
    deny_assignment_or_require_policy_resolution()
```

This is appropriate when the organization wants to prevent conflicts **at role assignment time**, even before the user executes any transaction.

### 11.2. Dynamic Separation of Duties (DSD)

**DSD** may allow one person to **be assigned** multiple roles while forbidding them from **simultaneously activating** conflicting roles within the same governed session/context.

For example, a support staff member may act as `operator` or `reviewer` in separate sessions, but not activate both at once when policy forbids it.

**DSD is only feasible if the system actually manages role activation.** If an application always uses the union of all assigned roles, you cannot simply write a DSD rule on paper.

### 11.3. Transaction-Level SoD Needs More Context

Even when a user does not activate two roles simultaneously, a workflow may still require:

> The invoice approver **must not be the person who created that exact invoice**.

This is a constraint **by object/transaction and action history**. Pure RBAC knowing only roles may not enforce it adequately; attribute checks such as `invoice.created_by != current_user.id` and business auditing are needed.

### 11.4. Other Constraints

- **Cardinality:** at most N people hold `security_super_admin`.
- **Prerequisite role:** must hold a baseline role or complete training before being eligible for another role.
- **Time constraints:** role is only valid within an allowed time window.
- **Scope constraints:** role is only valid in a specific tenant, application, project, or environment.
- **Approval constraints:** requires an independent approver for sensitive permissions.

Not every constraint is supported directly by a single RBAC product; IGA, workflows, and a policy engine may be needed.

## 12. Backend Access Decision Flow

A secure system must check permissions **at the enforcement point** (backend/API), not merely in UI menus.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant App as Application / API
    participant IdP as IdP / Token verifier
    participant PDP as Authorization Policy
    participant Data as Resource
    U->>App: GET /projects/P1/reports/42
    App->>IdP: Verify AuthN evidence / session
    IdP-->>App: Authenticated subject
    App->>PDP: subject + action=report:read + resource + context
    PDP->>PDP: Status, effective roles, SoD, tenant, project, deny
    alt Allowed
        PDP-->>App: ALLOW
        App->>Data: Read report 42
        Data-->>App: Authorized data
        App-->>U: HTTP 200
    else Not eligible
        PDP-->>App: DENY
        App-->>U: HTTP 403 or appropriate response
    end
    App->>App: Write audit without secrets
```

Depending on the architecture, the IdP does not need to be called directly on every request: the application may verify tokens locally or maintain server-side sessions. What matters is **valid AuthN evidence** and **an AuthZ decision reflecting current state under policy**.

### 12.1. Distinguishing 401 and 403

- **401 Unauthorized** generally concerns a request **lacking valid authentication credentials** under the HTTP contract.
- **403 Forbidden** is generally used when the system understands the request but **refuses to authorize access**.

An API may intentionally return `404` to reduce leakage of resource existence per policy; differences in HTTP status must not become an authorization bypass.

## 13. RBAC in the Joiner Lifecycle

During the **Joiner** stage, the goal is to grant exactly the roles **sufficient to begin work**, not to grant roles for administrator convenience.

### 13.1. Recommended Flow

1. **HRIS/HCM** or contract source confirms the new person, identity ID, and effective date.
2. **Identity proofing** verifies the right person/partner before linking accounts.
3. IAM creates or links the identity and IdP account using a stable ID.
4. IGA determines **business roles** from approved functions/assignments.
5. Policy checks **least privilege, SoD, scope, and approvals**.
6. Translate business roles into groups/technical roles in the directory, IdP, or SaaS apps.
7. SCIM/API provisions users, groups, and entitlements according to target capabilities.
8. The user enrolls MFA/SSO per policy, but **MFA does not automatically grant roles**.
9. Only activate permissions when **the business relationship and effective time** are valid.
10. Perform readback at the application to verify permissions were granted **accurately**, not overly broadly.

### 13.2. Pre-Provisioning and Actual Permissions

To prepare devices, an enterprise may create accounts **before the start date**, but that does not mean activating business roles immediately. Separate **account exists**, **can authenticate**, and **entitlement active**.

### 13.3. Joiner Example

New employee Linh has an assignment to project P1. IGA computes `project_report_viewer` with scope `P1`. After approval, the connector assigns the exact role in the application. When Linh logs in via SSO, the backend checks both the role **and** the scope before allowing P1 reports to be viewed. If Linh calls the API for project P2, the request must be denied.

## 14. RBAC in the Mover Lifecycle

**Mover** is a change in role, department, project, organization, or responsibility. This is the stage most prone to **privilege creep** if the system only adds new roles.

### 14.1. Computing Desired Permissions and Comparing

Suppose An moves from Sales to Finance:

```text
AssignedRoles before:
    employee_basic
    sales_report_reader
    sales_exporter

DesiredRoles after:
    employee_basic
    finance_report_reader

RolesToRevoke:
    sales_report_reader
    sales_exporter

RolesToGrant:
    finance_report_reader
```

New Finance permissions may require approval and SoD checks; do not auto-grant solely based on department name.

### 14.2. Safe Steps

1. Receive the Mover event with `effective_at`, `source_version`, and changed assignments.
2. Identify relationships/assignments that **remain valid**, including concurrent contracts.
3. Compute **desired roles** and new permission scopes.
4. Identify old roles **no longer justified**, including directly assigned roles and expired exceptions.
5. Check SoD, approvals, and risk for the new roles.
6. Execute revokes/grants in an order that limits risk; control any overlap window.
7. Update IdP/directory groups and SaaS roles via SCIM/API.
8. Check sessions, access tokens, or caches holding old roles.
9. Reconcile effective permissions across all critical targets.

### 14.3. Time-Bound Handover Access

Someone may need to view the Sales system for a few days for handover. This requires a **time-bound exception with an owner, scope, and approval**. Do not leave old roles indefinitely under the excuse "just in case they still need them."

## 15. RBAC in the Leaver Lifecycle

**Leaver** is when an employee, contractor, or access relationship is no longer valid. Revoking roles is **necessary**, but not sufficient by itself.

### 15.1. Process

1. Receive the termination event from a verified HRIS/VMS/sponsor.
2. Identify the exact identity and accounts in the IdP, SaaS, and on-prem systems.
3. **Block login** or disable accounts according to effective time and risk level.
4. Revoke **role assignments** that are no longer justified.
5. Remove **group memberships** mapped to roles, avoiding deletion of shared groups.
6. Revoke **direct** permissions/grants outside RBAC if present.
7. Disable/deprovision target accounts via SCIM/API or an owner-tracked manual process.
8. Revoke sessions and credentials that could allow continued access: refresh tokens, PATs, SSH keys, app sessions, PAM privileges.
9. Read back **actual permissions** at the application, rather than trusting connector responses alone.
10. Record per-target evidence; lingering errors must trigger alerts with a remediation owner.

### 15.2. Why Deleting a Role May Not Block Access

- An application may honor **a session issued prior to revocation**.
- A JWT may still carry old `roles` claims until expiration.
- A SaaS account may hold directly assigned roles not managed from the IdP.
- An API key or machine credential may still be valid.
- The user may still have an access path via a nested group or external tenant.

**Do not declare offboarding complete merely because IAM's UA records are empty.** Verify every critical access path within control scope.

### 15.3. One Person with Multiple Valid Relationships

If an employee ends assignment P1 while still holding contract P2, do not automatically disable the **shared identity** if policy allows P2 to continue. Compute permissions across all current relationship sources and revoke only roles no longer justified.

## 16. RBAC, IdP, MFA, and SSO

**Authentication** proves a user controls an authenticator; **authorization** decides whether an action is permitted.

| Component | Responsibility | What It Does Not Automatically Prove |
|---|---|---|
| **IdP** | Authentication, MFA, identity and SSO session management | All SaaS roles are up to date |
| **MFA** | Increases assurance during authentication | User is allowed to view sensitive data |
| **SAML/OIDC SSO** | Transmits sign-in results to relying applications | User holds all application permissions |
| **Directory groups** | Membership lists and technical source for role grants | Application has actually revoked the role |
| **RBAC** | Maps roles to permissions and checks access | Passwords or tokens are still valid |
| **ABAC** | Restricts permissions by scope, attributes/context | Subject has completed identity proofing |
| **IGA** | Governs approvals, SoD, reviews, and JML | Every old token has been invalidated |

### 16.1. Role Claims in Tokens

An IdP may issue OIDC/SAML claims containing groups or roles. Receiving applications must verify **issuer, audience, signature, expiration, and trusted mapping**, never trusting a self-asserted `role=admin` claim from a client.

**Issued claims are a point-in-time snapshot** and do not update themselves when Mover/Leaver changes roles. For sensitive resources, consider appropriate token lifetimes, introspection, revocation, or request-time authorization checks depending on architecture.

### 16.2. Step-Up MFA Does Not Replace Role Approval

Someone with phishing-resistant MFA may still **not be approved** for the `invoice_approver` role. MFA is an additional authentication condition; it does not replace role assignment, approval, or SoD.

## 17. RBAC and SCIM Provisioning

**SCIM (System for Cross-domain Identity Management)** is commonly used to manage users and groups between an IAM/IdP and applications. In practice, an application may map **SCIM group → application role**, but **SCIM does not prescribe one complete RBAC model shared across all products**.

### 17.1. From Role Assignment to Membership

A typical chain:

```text
IGA:
  user I-1042 has role project_report_viewer
  scope project P1

Technical mapping:
  target SaaS = reports-saas
  group = project-p1-readers
  target user ID = target-user-1042

SCIM:
  PATCH /Groups/group-project-p1
  add member target-user-1042

Target application:
  group maps to permission report:read for P1
```

### 17.2. SCIM PATCH Example Removing a Role via Group

If Leaver/Mover removes the basis for P1 access:

```http
PATCH /scim/v2/Groups/group-project-p1 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted-token>
Content-Type: application/scim+json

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

This is an illustrative example. The provider must support `Groups`, PATCH, and the corresponding membership filter. You must **read back the group and application role**, rather than assuming HTTP success means all sessions/tokens have lost access.

### 17.3. When SCIM Does Not Manage All Roles

Some applications have:

- Roles assigned manually in local permission tables.
- Dynamic entitlements from ABAC policies.
- Dynamic or nested groups computed by the provider.
- Privileged roles managed only via separate APIs.
- Credentials independent of the user account.

These permissions require separate APIs/connectors/processes to reconcile and revoke.

## 18. Application-Level RBAC Architecture: PEP, PDP, and Policy Data

A system can separate **decision-making** and **enforcement** into:

- **Policy Administration Point (PAP):** where roles, permissions, rules, versions, and change approvals are defined.
- **Policy Decision Point (PDP):** evaluates whether a request is allowed.
- **Policy Enforcement Point (PEP):** blocks or allows requests to proceed at the API/service.
- **Policy Information Point (PIP):** supplies roles, identity attributes, and resource attributes needed for decisions.

Component names may differ by architecture; deploying four independent services is not mandatory.

### 18.1. Secure Decisions in the Backend

Any request to `/reports/{id}` must:

1. Identify the authenticated subject.
2. Read or verify **effective roles** within a trusted scope.
3. Determine the **action** the endpoint actually performs.
4. Load the **resource** and related tenant/project/owner.
5. Apply deny rules, role permissions, scope, and constraints.
6. Only retrieve/write data after **ALLOW**; write audits per policy.

**Do not rely on a user role in the request body or self-asserted headers**; those are not trusted sources.

## 19. Pseudocode for RBAC + Scope Permission Checks

Example of an API protecting a report export operation:

```text
function can_export_report(authenticated_subject, report_id):
    if authenticated_subject is null:
        return DENY

    identity = identity_store.find(authenticated_subject.identity_id)
    if identity is null or identity.status != ACTIVE:
        return DENY

    report = report_store.get(report_id)
    if report is null:
        return DENY

    if identity.tenant_id != report.tenant_id:
        return DENY

    effective_roles = role_service.get_current_roles(
        identity.id,
        report.tenant_id,
        report.project_id
    )

    if not permission_catalog.has_permission(
        effective_roles,
        "report:export"
    ):
        return DENY

    if violates_sod_or_deny_rules(identity, report, "report:export"):
        return DENY

    if not satisfies_resource_policy(identity, report):
        return DENY

    return ALLOW
```

This is **pseudocode**, not a complete authorization library. Real implementations must control **authoritative data sources, session snapshots, local permissions, concurrency, tenant boundaries, role freshness, and auditing**.

### 19.1. Preventing IDOR/BOLA

If an API only checks that a user has `report:read` without checking whether the report belongs to an **authorized tenant/project**, an attacker can change the ID in the URL to read someone else's report. This is **Broken Object Level Authorization (BOLA)**.

RBAC checking only the permission type is **insufficient** when access is object-scoped. Always verify ownership, tenant, project, or resource relationship at the enforcement point.

## 20. Managing Roles Across Their Own Lifecycle

**Roles also have a lifecycle**, not only users.

1. **Proposal:** business identifies the need for a new role.
2. **Design:** declare purpose, permissions, scope, owner, and SoD.
3. **Approval:** Security/Data Owner/IGA evaluates privilege level.
4. **Deployment:** create the role and mappings to groups/applications.
5. **Assignment:** users request/receive it via workflow.
6. **Operation:** monitor drift, direct permissions, and exceptions.
7. **Review:** check that holders still need the role and the role still needs its permissions.
8. **Change:** version, test impact, and migrate valid assignments.
9. **Retirement:** revoke assignments, remove mappings, and clean up the role once no resources depend on it.

### 20.1. Role Owner and Permission Owner

The **role owner** is responsible for the role's meaning and scope. The **resource/data owner** decides which actions are allowed on their resources; these two governance roles may belong to different departments.

If a role owner leaves, **transfer ownership** rather than blindly deleting a role serving many people.

### 20.2. Impact Analysis When Modifying a Role

Changing `report_viewer` to add `report:export` can **elevate permissions for hundreds of people at once**. This is a **PA (permission-role assignment)** change, not merely a single user's UA change. You must review the list of affected users, data classification, approvals, and an appropriate rollback plan.

## 21. Managing Privileged Access with RBAC, PAM, and JIT

Roles such as `production_admin`, `database_owner`, or `identity_super_admin` carry high impact. Use RBAC as a layer defining **who is eligible to request access**, combined with additional controls.

- **Privileged Access Management (PAM):** orchestrates and monitors privileged sessions/credentials.
- **Just-in-Time (JIT) access:** grants or activates access for a short window when an approved need exists.
- **Step-up authentication:** requires stronger authentication for administrative actions.
- **Approval and SoD:** someone authorized to grant privileged roles should not self-approve when policy forbids it.
- **Session recording/audit:** records evidence consistent with policy and privacy.
- **Automated expiry:** revokes roles/entitlements on time and reconciles.

### 21.1. Break-Glass

Emergency (`break-glass`) accounts may need special privileges to recover systems when the IdP or normal workflows fail. They must be **independently governed by policy**, with protected credentials, usage checks, auditing, alerting, and post-incident recovery.

Do not automatically delete or apply an employee's Leaver policy to a shared break-glass account **just because its current owner leaves**; first transfer the owner and review emergency governance sources.

## 22. RBAC for Contractors, Guests, and Multiple Engagements

RBAC does not apply solely to full-time employees.

| Subject | Valid Source | Points to Check |
|---|---|---|
| Employee | HRIS/HCM | Job-based roles, effective dates, and department changes |
| Contractor | VMS, contract, or sponsor | Contract expiration, project scope, sponsor |
| Partner guest | Sponsor and federation agreement | Application tenant, local roles, expiration, and revocation |
| Employee with multiple assignments | Multiple engagements recorded by trusted sources | Avoid removing justified access or retaining expired access |
| Separate admin account | Privileged identity and workflow | Do not conflate admin roles with regular daily accounts |
| Bot/workload | Service catalog or CMDB | Owner, purpose, environment, credentials, and dependencies |

### 22.1. Contract End Differs from Full Leaver

A contractor has two projects, P1 and P2. When P1 ends, IAM must remove P1 roles, but **need not disable all accounts** if P2 remains valid under policy.

The desired-access formula must evaluate **all valid relationships**, overlaid with denies and constraints. Do not treat a single project-end event as if the entire identity had left.

## 23. RBAC for Service Accounts and Workload Identities

Service accounts, CI/CD runners, and workload identities also need **least privilege**, yet do not necessarily map to a human department role.

### 23.1. Appropriate Model

For example, service `svc-report-sync` needs to:

- Read authorized source data.
- Write to a dedicated reporting data area.
- Never receive `identity:admin`, `invoice:approve`, or `production:*`.

A technical role might look like:

```text
role: report_sync_service
permissions:
  - source_report:read
  - report_sink:write
scope:
  environment: production
  tenant: tenant-company
owner: data-platform-team
```

The authoritative source is typically a **service catalog/CMDB or deployment platform**, not HRIS. Manage owners, credential rotation, expiration, access reviews, and decommissioning.

### 23.2. When the Owner Leaves

Do not automatically disable an active workload merely because its **technical owner** leaves. Instead:

1. Identify accounts/workloads managed by that person.
2. Transfer ownership with approval.
3. Revoke the Leaver's personal administrative permissions.
4. Assess whether secrets or keys need rotation.
5. Review workload roles for least privilege.
6. Only decommission the workload upon an authoritative service-retirement event.

Humans administering workloads should use appropriate MFA/PAM; machine-to-machine communication typically uses **workload identity, mTLS, short-lived tokens, or managed credentials**, not shared personal TOTPs.

## 24. Role Access Review and Recertification

**Access review** is the process by which owners or reviewers evaluate **who still needs which role and why**. It is a safeguard against privilege accumulation over time.

### 24.1. Data to Present During Review

- Identity/account and **relationship status**.
- Assigned role, scope, and effective permissions produced by that role.
- Grant source: automatic policy, ticket, approval, or direct admin action.
- Most recent usage if collecting such data is permitted and meaningful.
- Expiration date or active exceptions.
- SoD conflicts, privileged permissions, and overlapping permissions.
- Which applications/groups materialize the role.
- Review timestamp, approver, and decision.

**Do not simply ask "Keep role?" without showing reviewers which permissions the role grants.**

### 24.2. Recertification Does Not Replace Leaver Revocation

If HRIS confirms a Leaver is already effective, IAM must not wait until next quarter's access review to revoke roles. Periodic review is a complementary measure to catch **drift or unhandled access**, not a substitute for JML events.

## 25. Reconciliation: Comparing Actual vs. Permitted Access

An IAM system must distinguish:

- **Desired roles/permissions:** roles and permissions allowed by current sources, policies, and exceptions.
- **Assigned roles:** roles IAM has recorded as assigned to the identity.
- **Provisioned roles:** roles/groups sent to target applications.
- **Observed effective access:** permissions the application actually permits, potentially including direct grants, nested groups, and sessions/tokens.

### 25.1. Discrepancy Example

```text
DesiredRoles(identity-1042) = {
  employee_basic,
  finance_report_viewer
}

AssignedRolesInIGA = {
  employee_basic,
  finance_report_viewer
}

ObservedAtTarget = {
  employee_basic,
  finance_report_viewer,
  sales_exporter
}

UnexpectedRole = {
  sales_exporter
}
```

A `sales_exporter` permission remaining in SaaS even though IGA no longer assigns it is **role drift**. IAM must determine the grant source, whether a valid approval exists, and revoke via the right channel.

### 25.2. Do Not Blindly Delete Every Difference

A special role might be **validly approved in another source**; an account without an HR record might be a service account. Before auto-remediation, verify:

- Correct identity–account–tenant mapping.
- Complete authoritative sources.
- Clear entitlement ownership.
- Approval evidence and expiration.
- Impact on shared systems.
- Readback and error-handling plan.

For Leavers or privileged roles clearly violating policy, prioritize risk reduction, yet **never skip verifying the exact subject**.

## 26. Race Conditions, Stale Events, and Residual Access

A dangerous issue is **an old role-grant command executing after a newer revocation event**.

### 26.1. Example: Joiner Arriving After Leaver

1. Joiner version 10 requests assigning `project_report_viewer`.
2. The role-provisioning connector times out and queues a retry.
3. HRIS emits Leaver version 11.
4. IAM revokes permissions and disables the account.
5. The retry worker re-runs version 10, accidentally **re-assigning the role**.

Mitigation:

- Store `source_event_id`, `identity_id`, `source_version`, and `effective_at`.
- Before any grant retry, load the **latest authoritative state**.
- If policy has changed, mark the old task `SUPERSEDED`.
- Compute **desired roles** and apply the minimal diff.
- Reconcile after processing stabilizes; inspect target accounts/sessions.

### 26.2. Stale Role Tokens and Caches

Roles can be embedded in a JWT or session at login time. When Mover/Leaver revokes a role:

- Already-issued JWTs **do not rewrite themselves**.
- Application sessions may cache permissions.
- A SaaS app may not have synced SCIM yet.
- API keys or PATs may be independent of SSO tokens.

Mechanisms such as **short token lifetimes, introspection/revocation, server-side permission checks, cache invalidation, and reconciliation** are needed according to system capabilities and risk level. Do not treat "removed from IdP group" as proof that all access paths have ended.

## 27. Auditing, Logging, and RBAC Metrics

RBAC directly affects data access, so every **role change and sensitive authorization decision** must leave an appropriate trail.

### 27.1. Suggested Audit Fields

| Field | Purpose |
|---|---|
| `event_id` / `operation_id` | Correlate grant/revoke operations |
| `identity_id` / `target_account_id` | Exact subject and target account |
| `role_id` / `permission_id` | Affected role/permission |
| `scope` / `tenant_id` / `project_id` | Resource boundary |
| `assignment_source` | HR policy, approved request, group, or admin |
| `source_version` / `policy_version` | Basis for permission calculation |
| `requested_by` / `approved_by` | Requester and approver |
| `effective_at` / `expires_at` | When access becomes active and expires |
| `target_system` / `operation_result` | Provisioning destination and execution status |
| `verified_at` / `observed_state` | Evidence that permissions updated |
| `exception_id` / `owner` | Track incomplete cases |

Never store **bearer tokens, session cookies, passwords, secrets**, or full sensitive HR records in audit logs. For API decisions, log policy codes, subject IDs, actions, resource references, and outcomes as necessary; do not log business data beyond purpose.

### 27.2. Key KPIs

- **Excess-role count:** number of roles without justification.
- **Mover role-revocation latency:** time from job change until old roles are verified revoked.
- **Leaver residual entitlement age:** duration permissions remain active after relationship termination.
- **Role assignment approval coverage:** share of roles requiring approval that have evidence.
- **SoD conflict rate:** count/rate of conflicts detected/blocked.
- **Privileged-role exposure:** number of identities holding privileges and duration of use.
- **Role catalog health:** duplicate roles, missing owners, stale unreviewed roles.
- **Direct-grant drift:** permissions granted directly outside the RBAC catalog.
- **Reconciliation verified rate:** percentage of target permissions successfully reconciled.
- **Break-glass usage:** number of emergency activations and review evidence.

Do not optimize by "minimizing the number of roles at all costs" if it forces overly broad roles.

## 28. End-to-End Example: Accountant Changes Roles Then Leaves

Suppose a company uses:

- **HRIS** as the source of workforce status.
- **IGA** to manage the role catalog, approvals, and SoD.
- **IdP** for MFA-protected SSO login.
- **SCIM** to sync groups/accounts into accounting SaaS.
- **Accounting API** to enforce permissions in the backend.

Employee **Mai** has `worker_id=W-1042` and `identity_id=I-1042`.

### 28.1. Joiner

Mai starts as an invoice clerk. HRIS confirms the engagement and effective date; Mai completes identity proofing and enrolls MFA.

IGA assigns `invoice_creator`, including `invoice:create` and `invoice:read` within the assigned tenant. SCIM/API provisions the needed account, group, and role. Mai does **not** have `invoice:approve`.

### 28.2. An Invoice Approval Request

Mai attempts to call `POST /invoices/123/approve`. The IdP authenticates Mai, but the backend checks RBAC and sees `invoice:approve` is missing; the API denies the call. **Successful login does not allow privilege bypass.**

### 28.3. Mover to a Control Function

Mai moves to an approver role. HRIS sends the effective event; IGA checks approvals and SoD.

- Remove `invoice_creator` per policy and scope.
- Grant `invoice_approver` after approval.
- Verify no old role or direct grant invalidates SoD.
- Read back roles in SaaS, and check sessions/tokens given the sensitive role change.

### 28.4. Leaver

Mai leaves the company. IAM disables the IdP account, revokes SaaS roles, terminates sessions/tokens according to system capability, and reconciles permissions. An `invoice_creator` role previously granted manually by an app admin still remains: reconciliation detects the **direct grant** and triggers separate revocation. Leaver **is not considered fully complete** until critical access paths are verified or managed as explicit exceptions.

### 28.5. Audit Example After Reconciliation

```json
{
  "event_id": "role-revoke-2026-0156",
  "identity_id": "I-1042",
  "target_system": "accounting-saas",
  "target_account_id": "saas-user-1042",
  "role_id": "invoice_approver",
  "action": "REVOKE_ROLE",
  "source": "HRIS_LEAVER",
  "source_version": 54,
  "policy_version": "RBAC-ACCOUNTING-V4",
  "scope": {
    "tenant_id": "tenant-company"
  },
  "result": "VERIFIED",
  "verified_at": "2026-11-23T09:15:00Z"
}
```

`VERIFIED` here describes only that the role scope in the accounting application was checked; **it does not prove that every session/token across other systems has been revoked**.

## 29. Required RBAC Test Scenarios

| Scenario | Expected Result |
|---|---|
| User lacks required role | Backend denies, even if the UI shows a button |
| User with `report_viewer` requests `report:read` on right project | Allowed if all other conditions remain valid |
| User with read role requests export or delete | Denied |
| Role allows reading P1 but request targets P2 | Denied per scope/ABAC |
| Token with tenant A role used on tenant B | Denied |
| Client sends self-asserted `role=admin` header | Header is not trusted to elevate privileges |
| IdP account disabled while app retains role | Block new access via appropriate controls; monitor old sessions |
| Assigning `invoice_creator` and `invoice_approver` violates SSD | Conflicting assignment is rejected |
| Two conflicting roles assigned but cannot be active simultaneously under DSD | Enforce activation constraint if supported by system |
| Invoice creator attempts to approve their own invoice | Denied by transaction-level policy |
| Role hierarchy changes | Recalculate effective permissions without improper inheritance |
| Sensitive permission added to a role | Impact review and approval required prior to deployment |
| Joiner before effective date | Business permissions are not activated early |
| Joiner retries account/role creation after timeout | No duplicate grants or mismatched accounts |
| Mover Sales → Finance | Remove unneeded Sales access, grant approved Finance access |
| Mover has two valid assignments | Do not revoke roles that remain justified |
| Leaver becomes effective | Revoke permissions, block login, handle sessions/tokens, and verify |
| Stale role-grant task runs after Leaver | Marked `SUPERSEDED`, not re-granted |
| User belongs to another nested group still granting access | Reconcile effective permissions, do not stop at one membership |
| SaaS has direct role outside SCIM | Drift is detected and remediated |
| Privileged role JIT expires | Role revoked and privileged session checked |
| Break-glass is used | Used strictly per policy, with alerts/audit and review |
| Service account lacks HR record | Check CMDB/service catalog, do not auto-delete |
| Unable to read actual permissions from an application | Mark `UNVERIFIED` and open an exception |
| IdP logout completed while app session stays alive | Do not declare all access invalidated |
| Reviewer revokes role but connector fails | Retry/escalation occurs; do not falsely mark VERIFIED |
| User–role table changes concurrently with sensitive request | Decision uses current state/policy and prevents stale cache |

## 30. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Widespread direct permission grants per individual | Hard to audit; roles become nominal | Role catalog and time-bound exception process |
| Creating a `super-user` role for everyone | Overprivilege | Least privilege, split roles, and proper scoping |
| Roles mirror org chart without examining duties | Over- or under-provisioning | Role engineering from business workflows |
| Uncontrolled per-person/project/tenant roles | Role explosion | Functional roles + scope/ABAC |
| Only adding roles on Mover without removing old ones | Privilege creep | Desired-state reconciliation and revocation |
| Treating IdP groups as all app permissions | Misses local roles/direct grants | Reconcile each target and mapping |
| Authorizing APIs based only on frontend-supplied roles | Privilege escalation | Server-side checks against trusted sources |
| Checking role while ignoring tenant/object scope | BOLA/IDOR and data leakage | RBAC + ABAC/resource constraints |
| Pairing creator and approver roles without SoD | Fraud or uncontrolled operations | SSD/DSD and transaction constraints |
| Arbitrary role hierarchy inheriting admin | Unintended privilege elevation | Review inheritance and effective permissions |
| Indefinitely trusting tokens containing old roles | Residual access after Mover/Leaver | Token/session controls and current permission checks |
| Assuming MFA automatically grants sensitive privileges | Confuses authentication with authorization | Separate role approvals and policies |
| Deleting a group when one user leaves | Breaks access for valid members | Remove only the subject's membership |
| Automatically deleting bots when owner leaves | Workload outage | Transfer owner and manage machine lifecycle |
| Treating "PATCH/SCIM 200" as permission revoked | Misses local access, tokens, and sync lag | Readback, auditing, and VERIFIED status |
| Not versioning roles/policies | Difficult to trace why access was granted | Versioning, owners, approvals, and history |
| Retrying stale role grants after Leaver | Unauthorized re-provisioning | Source versions, stale-job detection |

## 31. Key Principles to Remember

**RBAC authorizes by assigning users to roles and attaching permissions to roles**, rather than manually managing every permission per individual. This model succeeds when roles fit responsibilities and are governed across the identity lifecycle.

Key principles:

1. **Separate AuthN and AuthZ:** successful IdP/SSO login does not grant permissions by itself.
2. **Understand user–role–permission:** role assignment and permission assignment are two distinct relations; updating PA can affect everyone holding the role.
3. **Use least privilege and default deny:** permit only operations with valid justification.
4. **Design roles from business operations:** define owners, purpose, scope, permissions, and reviews; avoid role explosion.
5. **Apply hierarchies and constraints purposefully:** especially SSD, DSD, transaction-level SoD, and privilege controls.
6. **Combine with ABAC/resource scope when needed:** a role with read access does not imply reading every object/tenant.
7. **Tie role assignments to JML:** Joiner grants access on time; Mover both grants and revokes; Leaver blocks and removes all unjustified access.
8. **Coordinate IdP, SSO, SCIM, and applications:** groups are only an implementation vehicle; actual permissions may reside in SaaS or separate credentials.
9. **Manage privileged access and workloads independently:** PAM/JIT, strong MFA, owners, rotation, and emergency procedures.
10. **Reconcile effective permissions:** inspect direct grants, nested groups, stale tokens/sessions, and failed syncs.
11. **Prevent granting from stale data:** every retry must check current HR/policy state so access is not re-granted after Leaver.
12. **Maintain audit trails and periodic recertification:** every critical grant/revocation needs justification, duration, and verified results.

**Conclusion:** RBAC is not merely "putting users into groups"; it is a **responsibility-based authorization governance model with clear control boundaries**. When combined with **Identity Lifecycle, IdP, MFA, SSO, SCIM, RBAC/ABAC, SoD, access reviews, and reconciliation**, RBAC helps grant the right access to the right person for the right job at the right time while reducing **residual access** when users change roles or leave the organization.
